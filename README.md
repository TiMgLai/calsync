# CalSync

> **在线样本网站**：<https://timgmlai.github.io/calsync/>
> 由仓库 `docs/` 目录通过 GitHub Pages 发布的纯静态演示站，使用合成示例数据、无需后端，可直接体验全部界面与交互（详见第 8 节）。

基于 [vdirsyncer](https://github.com/pimutils/vdirsyncer)（0.21.0）的 Windows 后台常驻服务：把多个 CalDAV 账户下的日历同步到本地，按计划把日程关键字段导出为带校验和的 JSON 备份，并提供一个类似 Syncthing 的无构建网页管理台。

- 同步引擎：vdirsyncer CLI（通过 `calsync.vdirsyncer_shim` 启动，修复其在 Windows 上覆盖已有文件失败的问题）
- 服务端：FastAPI + uvicorn，默认监听 `127.0.0.1:8765`
- 网页端：原生 HTML/CSS/JS 单页应用，无 Node 构建、无外部 CDN 依赖
- 状态存储：SQLite（WAL）+ `config.json` + 轮转文本日志
- 凭据保护：Windows DPAPI（机器范围）加密后写入 `config.json`；生成的 vdirsyncer 配置中不含密码，由 `password.fetch` 调用 `calsync.secret_cli` 实时解密

---

## 1. 项目结构

```
.
├─ calsync/                      # 应用包
│  ├─ __init__.py                # APP_NAME / __version__
│  ├─ __main__.py                # python -m calsync 入口（uvicorn）
│  ├─ api.py                     # FastAPI 路由、异常映射、静态资源
│  ├─ service.py                 # AppService 门面：配置、任务状态、调度装配
│  ├─ config.py                  # Pydantic 配置模型、ConfigStore（原子写）、路径校验
│  ├─ secret_store.py            # DPAPI 加解密（非 Windows 回退 b64:）
│  ├─ secret_cli.py              # 供 vdirsyncer password.fetch 调用的解密 CLI
│  ├─ vdirsyncer_config.py       # 由配置模型渲染 vdirsyncer 配置文件
│  ├─ vdirsyncer_shim.py         # 以 os.replace 替换 vdirsyncer.utils.atomic_write 后运行 CLI
│  ├─ sync_service.py            # SyncEngine：discover/sync 子进程、错误摘要、索引
│  ├─ caldav_probe.py            # 连接测试（PROPFIND）与远端日历发现
│  ├─ ics_parser.py              # iCalendar → 规范化事件字段
│  ├─ indexer.py                 # 扫描本地 .ics 并原子替换某日历的事件索引
│  ├─ backup_service.py          # BackupEngine：JSON 备份、SHA-256、保留策略
│  ├─ scheduler.py               # 纯函数 next_sync_time / next_backup_time + 调度线程
│  ├─ db.py                      # SQLite 表结构与查询（meta/calendar_state/events/logs/backups）
│  ├─ logstore.py                # SQLite 日志 + 轮转文件 logs/calsync.log
│  ├─ errors.py                  # OperationBusy / OperationError / AccountTestError
│  ├─ winservice.py              # pywin32 服务宿主（CalSyncService）
│  └─ web/                       # 网页端静态资源
│     ├─ index.html              # 应用外壳（侧边栏、顶栏、视图容器）
│     ├─ styles.css              # 设计系统与响应式布局
│     ├─ app.js                  # 路由、页面渲染、接口调用、轮询
│     └─ favicon.svg
├─ scripts/
│  ├─ run.ps1                    # 前台运行（开发/验证）
│  ├─ install-service.ps1        # 安装/更新 Windows 服务并配置失败自动重启
│  ├─ uninstall-service.ps1      # 停止并移除服务（保留数据）
│  ├─ install-task.ps1           # 备选：登录触发的计划任务（pythonw，无窗口）
│  ├─ uninstall-task.ps1
│  ├─ start-calsync.ps1          # 桌面启动器：确保服务运行并打开网页控制台
│  ├─ build-demo.py              # 生成 docs/ 静态样本站（复制 web 资源 + 模拟 API）
│  └─ demo/mock-api.js           # 样本站模拟 API：合成示例数据，拦截 /api/*
├─ docs/                         # GitHub Pages 静态样本站（由 build-demo.py 生成）
├─ tests/
│  ├─ conftest.py                # 夹具与富文本/最小/空白 ICS 样本
│  ├─ test_ics_parser.py         # 字段映射、特殊字符、重复日程、签到、附件
│  ├─ test_config.py             # 配置校验、路径、凭据、vdirsyncer 配置、原子写
│  ├─ test_backup.py             # JSON 备份、字段完整性、保留策略、互斥
│  ├─ test_scheduler.py          # 同步/备份时间计算与调度线程
│  ├─ test_api.py                # 接口、错误码、筛选、下载
│  └─ test_e2e_radicale.py       # 真实 Radicale + vdirsyncer 端到端（标记 e2e）
├─ requirements.txt              # 运行依赖
├─ requirements-dev.txt          # 测试依赖（pytest、radicale）
├─ pyproject.toml                # 包元数据、pytest 配置、calsync 脚本入口
└─ README.md
```

运行时数据目录（默认 `./data`，可用 `--data-dir` 或 `CALSYNC_DATA_DIR` 指定）：

```
data/
├─ config.json                   # 配置（密码为 dpapi-machine:... 密文）
├─ state.db                      # SQLite：事件索引、日历状态、日志、备份台账
├─ logs/
│  ├─ calsync.log                # 操作日志（2 MB × 3 轮转，UTF-8）
│  └─ server.log                 # 仅 Windows 服务模式：uvicorn/启动异常
├─ vdirsyncer/
│  ├─ config                     # 每次同步前生成（纯 ASCII、值均为 JSON 字面量）
│  └─ status/                    # vdirsyncer 自身状态
├─ sync/<calendar_id>/*.ics      # 本地同步目录（默认）
└─ backups/calsync-backup-*.json # 备份目录（默认）
```

---

## 2. 核心模块实现

### 2.1 同步链路

1. `SyncEngine.run()` 先获取与备份共享的 `threading.Lock`（拿不到即抛 `OperationBusy` → HTTP 409）。
2. `vdirsyncer_config.write_vdirsyncer_config()` 按当前配置生成 `vdirsyncer/config`：每个“启用的日历 + 启用的账户”生成一个 `[pair cal_<id>]`、一个 `filesystem` 本地存储、一个 `caldav` 远端存储。值一律用 `json.dumps` 输出（vdirsyncer 0.21 按 JSON 解析每个选项，`collections = null`），非 ASCII 转义保证文件纯 ASCII，避免 Windows 区域编码问题。
3. 以 `sys.executable -m calsync.vdirsyncer_shim -c <config> discover|sync <pair>` 调起子进程（Windows 下 `CREATE_NO_WINDOW`，`PYTHONUTF8=1`，超时 300 秒）。
   - `vdirsyncer_shim` 在导入 vdirsyncer 之前把 `vdirsyncer.utils.atomic_write` 替换为基于 `os.replace` 的实现：上游在 `overwrite=True` 时使用 `os.rename`，Windows 上目标已存在会抛 `WinError 183`，导致“更新已有 `.ics` / 重写状态文件”必然失败。
   - 发现缓存：`meta` 表保存 `vd_cache_hash:<calendar_id>`（pair、本地路径、远端 URL、用户名、密文、CA、状态目录的 SHA-256）。命中时跳过 `discover`；若 `sync` 输出提示需要重新 discover，则自动补跑 `discover` 后重试 `sync`。
4. 无论同步成功与否，都会对本地目录执行 `index_calendar()`：逐个解析 `.ics`，单文件失败记 WARNING 并跳过，随后在单个事务里**原子替换**该日历的事件索引。因此同步失败时已同步的数据仍可在网页与备份中看到。
5. 结果写入 `calendar_state` 与 `meta`（`last_sync_*`），每个日历返回 `status/error/duration_ms/event_count/parse_errors`；整体状态为 `success` / `partial` / `error`。vdirsyncer 输出会去除 ANSI 与已知无害的 Windows 警告，错误摘要取最后几条 `error:` 行（≤800 字符）。

### 2.2 字段提取（`ics_parser.py`）

| 备份字段 | JSON 键 | 来源 | 缺失时 |
| --- | --- | --- | --- |
| 日程主题 | `summary` | `SUMMARY` | `null` |
| 开始时间 | `start` | `DTSTART`（`TZID` 保留时区偏移，UTC 为 `+00:00`，全天为 `YYYY-MM-DD`） | `null` |
| 结束时间 | `end` | `DTEND`；否则 `DTSTART + DURATION` | `null` |
| 是否重复 | `is_recurring` | 存在 `RRULE` / `RDATE` / `RECURRENCE-ID` | `false` |
| 重复规则 | `recurrence_rule` | `RRULE` 规范文本 | `null` |
| 组织者 | `organizer` | `ORGANIZER` → `{name,email,display}` | `null` |
| 参与者 | `attendees` | 所有非 `CUTYPE=ROOM` 的 `ATTENDEE` → `[{name,email,role,status,type}]` | `[]` |
| 会议室 | `meeting_room` | `X-MEETING-ROOM`/`X-ROOM`/`X-CONFERENCE-ROOM`/`X-MEETINGROOM` 优先；否则 `CUTYPE=ROOM` 的参与者名，多个用顿号“、”连接 | `null` |
| 地点 | `location` | `LOCATION` | `null` |
| 是否需要签到 | `checkin_required` | `X-CHECKIN-REQUIRED` / `X-CHECK-IN-REQUIRED` / `X-REQUIRES-CHECKIN` / `X-REQUIRE-CHECKIN`（true/1/yes/是/需要…） | `null` |
| 签到时间 | `checkin_time` | `X-CHECKIN-TIME` / `X-CHECK-IN-TIME`（ISO 或紧凑格式，支持 `TZID`/`Z`；无法解析则保留原文） | `null` |
| 描述 | `description` | `DESCRIPTION`（`\n` 反转义为真实换行，不当作 HTML） | `null` |
| 附件名称 | `attachments` | `ATTACH` 的 `FILENAME`/`X-FILENAME`/`NAME` 参数；否则 URI 末段（URL 解码）；内联 `BINARY/BASE64` 或 `data:` 记为 `未命名附件-{序号}`。**只保留名称，不解码、不保存内容** | `[]` |

补充规则：

- 解析前先做逻辑行展开并修复参数中未转义的原始双引号（RFC 5545 要求写成 `^'`，部分客户端直接写 `"`，严格解析器会整条丢弃该属性）。
- 同一 `UID` 的重复主事件与 `RECURRENCE-ID` 覆盖实例各占一条记录，`event_id = sha256(calendar_id \x1f uid \x1f recurrence_id [\x1f 序号])[:32]`，因此同一文件内的重复实例不会互相覆盖。
- 附件数量单独记录在 `events.attachment_count`，用于统计与筛选。

### 2.3 备份与保留策略（`backup_service.py`）

- 每次备份先重新索引全部启用日历，再在**单文件、单事务**语义下写备份：内容先写入同目录临时文件并 `fsync`，再 `os.replace` 到 `calsync-backup-YYYYMMDD-HHMMSS[-NN].json`（同一秒多次备份追加 `-01`…）。
- 备份文档含 `sha256` 校验值、`summary` 计数与每个日历的 `event_count`；台账写入 `backups` 表，`meta` 更新 `last_backup_*`。
- 保留策略 `prune()`：按 `created_at` 降序，仅保留同时满足“位于最新 `keep_last` 个之内”且“`max_age_days == 0` 或未超龄”的备份；**本次新建的备份始终受保护**。只处理匹配 `calsync-backup-*.json` 的文件，目录中的其他文件不会被删除；数据库记录与磁盘不一致时自动对账（`reconcile_backups`）。
- 失败（如磁盘写入异常）会返回 `status: "error"`、记录 `last_backup_error` 与 ERROR 日志，不会抛出到接口层。

### 2.4 调度器（`scheduler.py`）

- 纯函数 `next_sync_time(now, last_sync, interval_minutes, startup_delay_seconds)`：从未同步过则 `now + startup_delay`，否则 `last_sync + interval`；返回值早于当前时间表示“已错过”，调度线程会立即补跑。
- 纯函数 `next_backup_time(now, last_backup, schedule)`：支持 `interval`（上次或当前 + N 分钟）、`daily`（上次之后的下一个 `HH:MM`）、`weekly`（上次之后的下一个 `weekday + HH:MM`，`0=周一`）；`enabled=false` 返回 `None`。
- `SchedulerService` 为守护线程，用 `Event.wait` 最多等 1 秒并可由 `reschedule()` 立即唤醒；同步与备份计划互相独立，配置变更、任务结束、删除备份都会触发重算。同步与备份共享同一把锁，冲突时退避 2 秒，前置条件不满足退避 60 秒。

### 2.5 网页端（`calsync/web`）

- 哈希路由 `#/overview`、`#/calendars`、`#/events`、`#/backups`、`#/logs`、`#/settings`；刷新页面保持当前页。
- 顶栏显示同步/备份运行状态胶囊与“立即同步 / 立即备份”按钮；任务运行中每 700 ms 轮询 `/api/status`，空闲时 3 s；任务结束时弹出结果提示并刷新当前页。
- 表单与危险操作均有前端校验与确认对话框；所有用户数据经 `esc()` 转义后插入 DOM，不拼接 HTML。
- 响应式断点 1180 / 980 / 820 px，窄屏侧边栏折叠为顶部导航。

| 页面 | 主要能力 |
| --- | --- |
| 总览 | 服务信息（版本、vdirsyncer 版本、运行时长、凭据保护方式）、同步/备份最近状态与下次时间、统计卡片（账户/日历/日程/重复日程/附件名/备份数）、近期日程（按日期倒序，最新在前）、各日历最近结果与错误 |
| 账户与日历 | 账户增删改（名称、URL、用户名、密码、CA 证书、启用）、连接测试、读取远端日历并点选添加；日历增删改（名称、远端地址、颜色、启用）、本地目录展示、最近同步状态与错误 |
| 日程数据 | 按日历、关键字（主题/描述/地点/会议室/组织者/参与者/附件名）、是否重复筛选；两种视图切换：**日历**（默认，月历热力图，某天日程越多颜色越深；默认选中并将光标定位在今天的格子；可切换月份/回到今天，点击某一天在下方按时间先后列出当天日程）与**列表**（按日期倒序分页）；两种视图中点击日程卡片均可展开全部字段、参与者标签、附件名标签与描述原文 |
| 备份归档 | 备份列表（文件名、时间、触发方式、大小、日程数/重复数/附件名数、SHA-256）、下载、复制校验值、删除 |
| 运行日志 | 按级别（多选）、来源、关键字筛选；分页“加载更多”；自动刷新开关；清空日志 |
| 运行设置 | 自动同步开关与周期（预设 + 自定义分钟）、备份计划（启用、间隔/每天/每周、时间、星期）、保留策略（保留份数、最大天数，0 表示不限）、本地同步目录与备份目录（保存前校验不重叠并可创建） |

---

## 3. 配置模型

`config.json`（`AppConfig`，Pydantic v2，`extra="forbid"`，写入前整体校验，原子替换）：

```json
{
  "schema_version": 1,
  "accounts": [
    {
      "id": "a32f05ce61",
      "name": "公司 CalDAV",
      "url": "https://caldav.example.com/",
      "username": "alice",
      "password_enc": "dpapi-machine:AQAAANCM...",
      "ca_cert": "",
      "enabled": true,
      "created_at": "2026-12-28T14:36:27+08:00"
    }
  ],
  "calendars": [
    {
      "id": "76b90b615f",
      "account_id": "a32f05ce61",
      "name": "工作",
      "remote_url": "https://caldav.example.com/alice/work/",
      "color": "#2f7d6d",
      "enabled": true,
      "created_at": "2026-12-28T14:36:27+08:00"
    }
  ],
  "sync": { "auto_sync": true, "interval_minutes": 15 },
  "storage": { "local_sync_dir": "sync", "backup_dir": "backups" },
  "backup_schedule": {
    "enabled": true, "frequency": "daily", "interval_minutes": 720,
    "time": "02:00", "weekday": 0
  },
  "retention": { "keep_last": 30, "max_age_days": 90 }
}
```

校验规则要点：

- `Account.url` 必须是 `http://` 或 `https://` 完整地址；`Calendar.remote_url` 可为空（此时回退到账户 URL）；颜色为 `#RRGGBB`；`time` 为 `HH:MM`；`weekday` 0–6（0=周一）。
- `interval_minutes` 1–10080；备份 `interval_minutes` 1–525600；`keep_last` 1–10000；`max_age_days` 0–3650（0 表示不按时间淘汰）。
- 账户/日历 ID 唯一，日历必须引用存在的账户；删除仍有日历的账户会被拒绝。
- `local_sync_dir` 与 `backup_dir` 支持相对路径（相对数据目录）、绝对路径、`~` 与 `%VAR%` 环境变量；两者不能相同或互相包含，保存时会尝试创建目录。
- 密码：`password_enc` 为空表示无密码；API 更新时省略 `password`（或传 `null`）保持原值，传空串表示清空。接口返回永不包含 `password_enc`，仅返回 `has_password`。
- 运行中（同步/备份任务未结束）修改配置返回 409，避免与子进程读写配置竞争。

---

## 4. 备份格式：选择 JSON 而非 CSV 的理由

**结论：采用 UTF-8 JSON（`calsync-calendar-backup`，`schema_version: 1`）。**

1. **嵌套与重复字段**：参与者是对象列表（姓名/邮箱/角色/参与状态/类型），组织者是对象，附件名称是变长列表。CSV 只能把列表序列化进单元格（如 `张三 <a@b>;李四 <c@d>`），再用自定义分隔符拆回，姓名或文件名本身含分隔符、引号、换行时极易错位；JSON 原生数组/对象无此问题。
2. **缺失值与空值的区分**：需求要求缺失字段“按空值处理”。JSON 用 `null`（未提供）、`[]`（空列表）、`false` 精确区分；CSV 中空单元格无法区分“未提供”“空字符串”“空列表”。
3. **中文与特殊字符**：JSON 以 UTF-8 直接存储中文、emoji、引号、反斜杠、换行（`ensure_ascii=False`），只需标准转义；CSV 需要处理逗号/引号/换行转义，且 Windows 上 Excel 默认按本地代码页打开 UTF-8 CSV 会乱码（除非加 BOM，而 BOM 又会污染首个字段名）。本项目的备份用于程序化归档与恢复，而不是直接用 Excel 编辑。
4. **可校验与可演进**：整份文档可计算 SHA-256 并记录在台账；顶层 `schema_version`、`format`、`summary` 便于后续迁移与完整性检查。
5. **CSV 的优势场景**：若需要人工在表格软件中筛选、透视，CSV 更直接。作为折中，网页端已提供按日历/关键字/重复性筛选的日程视图，备份下载后也可用任意 JSON 工具或脚本转成 CSV；因此不为可读性牺牲结构保真度。

备份文档结构（节选）：

```json
{
  "schema_version": 1,
  "format": "calsync-calendar-backup",
  "generator": "CalSync 1.0.0",
  "generated_at": "2026-12-28T14:50:34+08:00",
  "trigger": "manual",
  "summary": { "calendars": 1, "events": 3, "recurring_events": 1, "attachments": 3 },
  "calendars": [
    {
      "id": "76b90b615f",
      "name": "工作日历",
      "color": "#2f7d6d",
      "account": { "id": "a32f05ce61", "name": "公司 CalDAV" },
      "event_count": 3,
      "events": [
        {
          "uid": "rich-event-001@example.com",
          "recurrence_id": null,
          "summary": "产品评审会，第一版续行：100%_完成",
          "start": "2026-12-29T10:00:00+08:00",
          "end": "2026-12-29T11:30:00+08:00",
          "is_recurring": true,
          "recurrence_rule": "FREQ=WEEKLY;COUNT=6;BYDAY=MO,WE",
          "organizer": { "name": "王芳", "email": "wangfang@example.com", "display": "王芳 <wangfang@example.com>" },
          "attendees": [
            { "name": "张三", "email": "zhangsan@example.com", "role": "REQ-PARTICIPANT", "status": "ACCEPTED", "type": "INDIVIDUAL" },
            { "name": "李四", "email": "lisi@example.com", "role": "OPT-PARTICIPANT", "status": "TENTATIVE", "type": "" }
          ],
          "meeting_room": "上海厅",
          "location": "上海市浦东新区世纪大道 100 号，A 座 8 层",
          "checkin_required": true,
          "checkin_time": "2026-12-29T09:45:00+08:00",
          "description": "第一行：中文、emoji 🚀\n第二行，含逗号; 分号, 反斜杠\\ 与\"双引号\"\n第三行 <b>不是HTML</b> & 符号",
          "attachments": ["议程，终版.pdf", "会议材料（第1版）.docx", "附件 二.xlsx"]
        }
      ]
    }
  ]
}
```

说明：备份中的重复日程保存的是**主事件记录及其 RRULE**，不会展开成每次发生；`RECURRENCE-ID` 覆盖实例会作为独立记录出现并带 `recurrence_id`。附件只记录文件名，文档中不会出现任何附件内容。

---

## 5. 网页端页面与接口

### 5.1 页面路由

`GET /` 返回单页应用，`/static/*` 为静态资源；页面内使用哈希路由（见 2.5 表格）。

### 5.2 HTTP 接口

所有接口返回 JSON；错误统一为 `{"detail": "中文说明"}`。状态码约定：`400` 参数/前置条件错误，`404` 资源不存在，`409` 任务运行中（忙碌），`500` 未处理异常。

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/health` | 健康检查：`{status, name, version}` |
| GET | `/api/status` | 服务、同步、备份、存储、统计、各日历最近状态（网页轮询用） |
| GET | `/api/config` | 公开配置（不含密码密文，附 `has_password`、解析后的目录） |
| PUT | `/api/settings` | 更新同步周期、存储目录、备份计划、保留策略（整体对象） |
| POST | `/api/accounts` | 新建账户（201） |
| PUT | `/api/accounts/{id}` | 更新账户（`password` 省略/null 保持不变，空串清空） |
| DELETE | `/api/accounts/{id}` | 删除账户（仍有日历则 400） |
| POST | `/api/accounts/{id}/test` | CalDAV 连接测试：`{ok, status_code, latency_ms, message}` |
| GET | `/api/accounts/{id}/calendars` | 读取远端日历列表：`{items:[{name,url,color,description}], total}` |
| POST | `/api/calendars` | 新建日历（201） |
| PUT | `/api/calendars/{id}` | 更新日历 |
| DELETE | `/api/calendars/{id}` | 删除日历（保留本地 `.ics` 文件） |
| POST | `/api/sync` | 启动同步：默认 202 异步；`?wait=true` 同步等待并返回结果 |
| POST | `/api/backup` | 启动备份：默认 202 异步；`?wait=true` 同步等待并返回结果 |
| GET | `/api/backups` | 备份列表（按时间倒序，含 `trigger_label`） |
| GET | `/api/backups/{id}/download` | 下载备份文件（`application/json`，附件文件名） |
| DELETE | `/api/backups/{id}` | 删除备份文件与台账，并回写最近备份信息 |
| GET | `/api/logs` | 日志查询：`level`（可逗号分隔多级别）、`source`、`q`、`limit`(1–1000)、`offset` |
| DELETE | `/api/logs` | 清空日志（随后写入一条“日志已清空”审计记录） |
| GET | `/api/events` | 事件索引查询：`calendar_id`、`q`、`recurring`、`limit`(1–500)、`offset`、`date`（`YYYY-MM-DD`，仅该开始日期）、`order`（`desc` 默认，最新在前；`asc` 按时间先后）；返回 `{items,total,limit,offset,order}`，每条附 `calendar_name/calendar_color` |
| GET | `/api/events/days` | 按天聚合日程数量（日历热力图用）：`calendar_id`、`q`、`recurring`、`start`/`end`（`YYYY-MM-DD` 闭区间）；返回 `{items:[{date,count}],total,start,end}`，无开始时间的日程不计入 |
| GET | `/api/openapi.json`、`/api/docs` | 自动生成的 OpenAPI 与 Swagger UI |

`/api/sync?wait=true` 返回示例：

```json
{
  "status": "partial",
  "trigger": "manual",
  "started_at": "2026-12-28T14:50:00+08:00",
  "finished_at": "2026-12-28T14:50:06+08:00",
  "duration_ms": 6120,
  "calendars": [
    { "calendar_id": "76b90b615f", "calendar_name": "工作", "status": "success",
      "error": null, "duration_ms": 5900, "event_count": 2, "parse_errors": 0 }
  ],
  "message": "同步完成：1/1 个日历成功",
  "error": null
}
```

---

## 6. Windows 常驻运行配置

### 6.1 准备环境

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
# 仅运行测试时需要：
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

### 6.2 方式 A：Windows 服务（推荐，开机即运行、无需登录）

以**管理员身份**打开 PowerShell：

```powershell
powershell -ExecutionPolicy Bypass -File scripts\install-service.ps1
# 可选参数：-Port 8765 -HostAddress 127.0.0.1 -DataDir D:\CalSyncData -StartupDelay 3 -NoStart
```

脚本会：检查管理员权限与 Python 解释器 → 写入项目根 `service.json`（`host/port/data_dir/startup_delay`，服务每次启动读取）→ 用 `New-Service` 注册服务 `CalSyncService`（`binPath` 为 `"<venv>\Scripts\python.exe" "<项目>\calsync\winservice.py"`，启动类型自动）→ 通过 `sc.exe failure` 配置崩溃后 5 s / 10 s / 30 s 自动重启（计数每日重置）→ 启动服务；若已存在旧注册会先停止并删除再重建。

- 服务实现：`calsync/winservice.py` 继承 `win32serviceutil.ServiceFramework`，无参数启动时调用 `servicemanager.Initialize() / PrepareToHostSingle() / StartServiceCtrlDispatcher()` 把自己交给服务控制管理器托管；`SvcDoRun` 中创建 `AppService` 与 `create_app()`，在后台线程运行 uvicorn `Server`，主线程每 500 ms 检查停止事件与线程存活；`SvcStop` 设置 `server.should_exit = True` 并等待线程退出。uvicorn 不在 Windows 服务主线程上运行，避免信号处理限制。
- 为何不用 pywin32 的 `PythonService.exe` 托管：它以文件路径把宿主模块当顶层模块导入，包内相对导入会失败（`ImportError: attempted relative import with no known parent package`），导致服务启动即退出；同时该场景下 `sys.executable` 是服务桩而非解释器，子进程（vdirsyncer、密码读取）无法启动。直接由 `python.exe` 托管并让 `winservice.py` 自行修复 `sys.path` 可同时规避这两个问题；`calsync.python_executable()` 仍保留对服务桩的兜底解析。
- 服务日志：`<data_dir>\logs\server.log`（启动/异常）与 `calsync.log`（业务日志）。
- 模块命名注意：服务以 `python.exe <项目>\calsync\winservice.py` 启动时 `sys.path[0]` 是 `calsync\` 包目录，包内模块不得与标准库同名（原 `secrets.py` 曾遮蔽标准库 `secrets`，导致 `fastapi/starlette` 导入报 `ImportError: cannot import name 'token_hex'`，已重命名为 `secret_store.py`）；`winservice.py` 启动时会移除脚本目录并把项目根放到 `sys.path` 首位。
- 桌面启动器：`scripts/start-calsync.ps1`（由桌面 `CalSync.cmd` 以隐藏窗口调用）读取 `service.json` 探测 `http://127.0.0.1:8765/api/status`；服务未运行时先尝试 `Start-Service`，权限不足时自动弹出 UAC 提权，就绪后打开浏览器控制台，仍不可达则弹出提示框。
- 修改参数后重新执行 `install-service.ps1`（会删除旧注册、按新参数重建并重启服务）。
- 卸载：`powershell -ExecutionPolicy Bypass -File scripts\uninstall-service.ps1`（可加 `-RemoveServiceSettings` 删除 `service.json`）；数据目录、配置、日志与备份不会被删除。
- 常用命令：`Get-Service CalSyncService`、`Stop-Service CalSyncService`、`Start-Service CalSyncService`。

### 6.3 方式 B：计划任务（备选，无需管理员）

```powershell
powershell -ExecutionPolicy Bypass -File scripts\install-task.ps1 -Port 8765
powershell -ExecutionPolicy Bypass -File scripts\uninstall-task.ps1
```

注册任务 `CalSync`：登录时触发，运行 `pythonw.exe -m calsync --host ... --port ... --data-dir ...`（无控制台窗口），工作目录为项目根；设置“错过后尽快启动”“失败每分钟重启最多 3 次”“不因使用电池停止”“无执行时限”“不启动新实例”。适用于希望随用户登录启动、或不便安装系统服务的场景；缺点是不登录时不运行。

### 6.4 方式 C：前台运行（开发与快速验证）

```powershell
powershell -ExecutionPolicy Bypass -File scripts\run.ps1
# 等价于：
.\.venv\Scripts\python.exe -m calsync --host 127.0.0.1 --port 8765 --data-dir .\data --startup-delay 3
```

环境变量 `CALSYNC_HOST`、`CALSYNC_PORT`、`CALSYNC_DATA_DIR`、`CALSYNC_STARTUP_DELAY` 可作为默认值。

### 6.5 安全说明

- 控制台**没有内置登录**，默认只监听 `127.0.0.1`。如改为 `0.0.0.0` 或对外地址，请自行通过防火墙/反向代理与认证保护。
- 密码使用 DPAPI 机器范围加密：同一台机器上的本机进程可解密（因此服务与桌面用户都能读取），离开该机器无法解密。若把 `config.json` 拷到另一台机器，需在网页端重新填写密码。`dpapi-machine:` 前缀表明加密方式；非 Windows 平台（仅测试）回退为 `b64:`，只是编码而非加密。
- `calsync/vdirsyncer/config` 不写入密码，只包含 `password.fetch` 命令；`/api/config`、`/api/status` 不返回密文。

---

## 7. 基本验证要点

### 7.1 自动化测试

```powershell
# 单元/接口测试（不访问网络，约 10 秒）
.\.venv\Scripts\python.exe -m pytest -m "not e2e"

# 全部测试（含本地启动 Radicale 的端到端用例，约 1 分钟）
.\.venv\Scripts\python.exe -m pytest
```

覆盖矩阵（共 61 个用例，全部通过）：

| 文件 | 覆盖要点 |
| --- | --- |
| `test_ics_parser.py`（11） | 富事件全字段与中文/emoji/转义/折行；缺失字段为 `null`/`[]`/`false`；重复主事件与 `RECURRENCE-ID` 覆盖；同 UID 去重；`RDATE`；全天/浮动时间/`DURATION`；签到属性别名与格式；会议室优先级（显式属性 > `CUTYPE=ROOM`）；附件名边界（中文、引号、URL 编码、`data:`、BASE64 不出现在名称中）；无 `CN` 组织者；非法/空输入 |
| `test_config.py`（14） | 模型校验（重复 ID、悬空引用、非法 URL/颜色/时间/范围、拒绝未知字段）；存储目录不可相同或互相包含；`ConfigStore` 原子写、失败回滚、损坏文件报错；DPAPI/base64 往返（中文、emoji、空串、长密码）、旧明文兼容、错误密文；`secret_cli` 精确输出与退出码；vdirsyncer 配置内容（纯 ASCII、JSON 值、停用项排除、无密码不输出 `password.fetch`、CA `verify`、密码不落盘）；`atomic_write` 新建/覆盖/独占/异常清理；服务层密码保持/清空、不泄露密文；账户与日历关系；设置校验 |
| `test_backup.py`（10） | JSON 备份全字段与类型、`null` 与 `[]`、中文原文、RRULE 规范化、附件名且无附件载荷；大小与 SHA-256 一致；解析失败文件被跳过并计数；无启用日历报错；同步/备份互斥与运行中禁止改配置；失败状态落库；`keep_last`、`max_age_days`、新备份保护；忽略无关文件、清理失踪文件台账；删除备份回写元数据；文件名格式 |
| `test_scheduler.py`（10） | `parse_iso_dt`；`next_sync_time` 首次延迟与固定周期；`next_backup_time` 的 `interval`/`daily`/`weekly`（当天已过、当天未到、恰好等于、跨周、跨时区、错过后补跑）；`reschedule` 随配置变化；线程启动/停止幂等 |
| `test_api.py`（13） | 健康检查、首页与静态资源、`no-store`；初始状态；账户增删改查与中文校验错误、404/400/409；日历增删改查与 `effective_url` 回退；设置更新与非法值；无日历 400、任务中 409、异步备份 202 与轮询；备份列表/下载（SHA 一致、附件头）/删除/缺失文件 404；事件查询与关键字（主题/描述/地点/会议室/组织者/参与者/附件名）、LIKE 通配符按字面匹配、重复筛选、分页、参数边界；日志级别/来源/关键字/分页/清空 |
| `test_e2e_radicale.py`（2） | 真实 Radicale + vdirsyncer：连接测试 207、远端日历发现；首次 discover+sync 索引 2 条（中文、参与者、会议室、附件名、签到）；vdirsyncer 配置不含密码；远端修改与删除后再次同步正确更新/移除本地事件；备份 JSON 字段与 SHA 一致且无附件载荷；错误密码时同步返回 `error`、状态与日志记录错误、已同步数据保留、连接测试 401；服务不可达时的干净报错 |

### 7.2 手工验收清单

1. 启动服务后打开 `http://127.0.0.1:8765/`，总览显示服务版本、vdirsyncer 版本与空统计。
2. 在“账户与日历”添加 CalDAV 账户 → 点击“测试连接”应显示成功与耗时 → 点击“读取远端日历”并点选一个日历保存。
3. 点击“立即同步”：顶栏状态胶囊显示阶段，完成后总览/日历列表显示最近同步时间、耗时与事件数；总览“近期日程”按日期倒序展示。进入“日程数据”默认显示日历热力图（某天日程越多颜色越深），点击某天在下方按时间顺序列出当天日程；切换“列表”视图按日期倒序分页；点击日程卡片展开可见全部字段（缺失字段显示为空），附件仅显示文件名。
4. 在“运行设置”把同步周期改为 1 分钟并保存，总览“下次同步”应随之更新；等待周期到达观察自动同步。
5. 点击“立即备份”：备份归档出现新文件，大小与 SHA-256 可复制，下载后用任意 JSON 工具打开核对中文、重复日程、多参与者与多附件名。
6. 设置保留策略（如保留 2 份、最大 0 天）后连续备份 3 次，只应保留最新 2 份；将备份目录中手动放入的无关文件不应被清理。
7. 断开网络或填错密码后同步：总览出现红色错误摘要，日历卡片与日志页可看到 vdirsyncer 的错误输出，已有事件仍可查询与备份；恢复密码后再次同步成功。
8. 安装为 Windows 服务并重启计算机：不登录桌面，`Get-Service CalSyncService` 为 Running，浏览器可访问；卸载服务后数据目录保持不变。

### 7.3 已知边界

- vdirsyncer 0.21 官方未声明支持 Windows；本项目通过 `atomic_write` 补丁与 `CREATE_NO_WINDOW` 启动使其在 Windows 上稳定工作，但不排除未来 vdirsyncer 版本改变内部结构后需要调整补丁。
- 同步冲突策略固定为 `b wins`（远端覆盖本地），如需保留本地版本应在同步前手动备份。
- 删除日历时只移除配置与索引，不删除本地 `sync/<calendar_id>/` 下的 `.ics` 文件，避免误删数据；如需彻底清理可手动删除该目录。
- 事件索引保存的是原始组件记录（重复日程保存 RRULE 而非逐次展开），未提供日历客户端式的重复实例展开视图。

### 7.4 常见问题：同步成功但日程为 0 条

最常见原因是**日历未填写远端集合 URL**（`remote_url` 为空）。此时同步实际使用的是账户根地址（如 `https://caldav.example.com`），它通常只是 CalDAV 服务入口而非某个日历集合，vdirsyncer 能完成握手但不包含任何日程，因此表现为“同步成功、0 条日程”。

排查与处理：

1. 在“账户与日历”中编辑该日历，点击“读取远端日历”，从返回的列表中点选具体日历（URL 形如 `https://caldav.example.com/<用户>/<集合ID>/`）后保存；
2. 重新“立即同步”，总览与“日程数据”应出现事件；
3. 系统对该情况有显式防护：新建/编辑日历保存时若 URL 留空会弹出确认提示；同步后仍为 0 条且 URL 为空时，会在“运行日志”写入一条 `WARNING [sync] 未读取到日程` 并给出账户地址与修复建议。

同类问题还包括：账户密码错误（会直接报错而非 0 条）、所选日历集合本身为空、或服务器对同步时间范围有限制（仅返回部分历史日程，需在服务端调整）。

---

## 8. GitHub Pages 在线样本网站

仓库的 `docs/` 目录是一份可直接由 GitHub Pages 托管的**纯静态样本站**：复用真实的网页控制台资源（`calsync/web` 的 `index.html / app.js / styles.css / favicon.svg` 原样复制），在其前面加载 `scripts/demo/mock-api.js`，拦截所有 `/api/*` 请求并用浏览器内存中的**合成示例数据**响应。无需后端、无需数据库，适合作为项目展示页。

- 样本数据：2 个示例账户、4 个日历（3 个启用 + 1 个停用）、28 条日程（含重复日程、RECURRENCE-ID 覆盖实例、会议室、签到、附件名、字段缺失示例）、14 条日志、4 份备份记录；全部为虚构的 `example.com` 数据，页面右下角有“样本网站 · 合成示例数据”角标。
- 可交互能力：总览与日历热力图（默认定位今天）、列表/日历视图切换、搜索与筛选、事件详情展开、账户连接测试、读取远端日历、新建/编辑/删除账户与日历、手动同步与手动备份（约 1 秒后模拟完成并写入日志/备份记录）、备份 JSON 下载（客户端生成）、日志筛选与清空、设置保存，均仅作用于浏览器内存，刷新后恢复初始状态。
- 生成方式（修改 `calsync/web` 或 `scripts/demo/mock-api.js` 后重新执行）：

```powershell
.\.venv\Scripts\python.exe scripts\build-demo.py
```

- 在线地址：**<https://timgmlai.github.io/calsync/>**
- 启用 GitHub Pages（一次性，需仓库管理员在网页端操作）：仓库 **Settings → Pages → Build and deployment → Source 选 “Deploy from a branch” → Branch 选 `main`、目录选 `/docs` → Save**。约 1 分钟后上述地址生效；若访问返回 404，说明尚未启用。
- 说明：`docs/` 为生成产物，已提交到仓库；`.nojekyll` 让 Pages 原样提供静态文件。模拟 API 仅在样本站加载，真实 CalSync 服务不加载 `mock-api.js`。
