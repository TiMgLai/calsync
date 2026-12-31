/* CalSync 静态样本站（GitHub Pages）的模拟 API 层。
 *
 * 该文件在 app.js 之前加载，接管所有同源 /api/* 请求，用内存中的合成示例数据
 * 响应，不依赖任何后端服务；所有数据均为虚构（example.com / 示例人员），刷新页面
 * 即恢复初始状态。真实的 CalSync 程序不加载此文件。
 */
(function () {
  'use strict';

  const realFetch = window.fetch.bind(window);

  // ------------------------------------------------------------------ utils
  const pad2 = (n) => String(n).padStart(2, '0');
  const fmtDate = (d) => `${d.getFullYear()}-${pad2(d.getMonth() + 1)}-${pad2(d.getDate())}`;
  const fmtDateTime = (d) => `${fmtDate(d)}T${pad2(d.getHours())}:${pad2(d.getMinutes())}:${pad2(d.getSeconds())}`;
  const nowISO = () => fmtDateTime(new Date());
  function dayAt(offset, h = 0, m = 0) {
    const d = new Date();
    d.setHours(0, 0, 0, 0);
    d.setDate(d.getDate() + offset);
    d.setHours(h, m, 0, 0);
    return d;
  }
  const dateOnly = (offset) => fmtDate(dayAt(offset));
  const dt = (offset, h, m) => fmtDateTime(dayAt(offset, h, m || 0));
  const minutesAgo = (n) => fmtDateTime(new Date(Date.now() - n * 60000));
  const minutesFromNow = (n) => fmtDateTime(new Date(Date.now() + n * 60000));
  const json = (data, status = 200) => new Response(JSON.stringify(data), {
    status, headers: { 'Content-Type': 'application/json; charset=utf-8' }
  });
  const fail = (status, detail) => json({ detail }, status);
  const newId = (prefix) => `${prefix}-${Math.random().toString(36).slice(2, 8)}`;
  function fakeSha(seed) {
    let h1 = 0x811c9dc5, h2 = 0x1000193;
    const s = String(seed);
    for (let i = 0; i < s.length; i++) {
      h1 = (h1 ^ s.charCodeAt(i)) >>> 0; h1 = Math.imul(h1, 16777619) >>> 0;
      h2 = (h2 + s.charCodeAt(i) * (i + 7)) >>> 0; h2 = Math.imul(h2, 2654435761) >>> 0;
    }
    let out = '';
    let a = h1, b = h2;
    for (let i = 0; i < 8; i++) {
      a = (Math.imul(a, 1664525) + 1013904223) >>> 0;
      b = (Math.imul(b, 22695477) + 1) >>> 0;
      out += a.toString(16).padStart(8, '0').slice(0, 4) + b.toString(16).padStart(8, '0').slice(0, 4);
    }
    return out.slice(0, 64);
  }

  // ------------------------------------------------------------------ state
  const state = {
    accounts: [
      {
        id: 'acc-work', name: '公司日历（示例）', url: 'https://caldav.example.com/dav/',
        username: 'demo.user', has_password: true, ca_cert: '', enabled: true, created_at: dt(-30, 10, 0)
      },
      {
        id: 'acc-home', name: '个人日历（示例）', url: 'https://cloud.example.net/remote.php/dav/',
        username: 'demo', has_password: true, ca_cert: '', enabled: true, created_at: dt(-18, 20, 30)
      }
    ],
    calendars: [
      { id: 'cal-work', account_id: 'acc-work', name: '团队协作', remote_url: 'https://caldav.example.com/dav/calendars/demo/team/', color: '#0f766e', enabled: true, created_at: dt(-30, 10, 5) },
      { id: 'cal-room', account_id: 'acc-work', name: '会议室预订', remote_url: 'https://caldav.example.com/dav/calendars/demo/rooms/', color: '#2563eb', enabled: true, created_at: dt(-30, 10, 6) },
      { id: 'cal-personal', account_id: 'acc-home', name: '个人日程', remote_url: 'https://cloud.example.net/remote.php/dav/calendars/demo/personal/', color: '#7c3aed', enabled: true, created_at: dt(-18, 20, 35) },
      { id: 'cal-sub', account_id: 'acc-home', name: '订阅日历（已停用）', remote_url: 'https://cloud.example.net/remote.php/dav/calendars/demo/holidays/', color: '#c2410c', enabled: false, created_at: dt(-18, 20, 40) }
    ],
    events: [],
    logs: [],
    backups: [],
    settings: {
      sync: { auto_sync: true, interval_minutes: 30 },
      storage: { local_sync_dir: 'sync', backup_dir: 'backups' },
      backup_schedule: { enabled: true, frequency: 'daily', interval_minutes: 720, time: '02:00', weekday: 0 },
      retention: { keep_last: 30, max_age_days: 90 }
    },
    runtime: {
      syncRunning: false, syncPhase: '', syncTrigger: '',
      syncLastAt: minutesAgo(12), syncDuration: 1840,
      backupRunning: false, backupPhase: '', backupTrigger: '',
      backupLastAt: null, backupLastFile: '', backupLastId: null, backupDuration: 86
    },
    seq: { log: 1, backup: 1, event: 0, account: 10, calendar: 10 }
  };

  const DEMO_DATA_DIR = 'C:\\CalSyncDemo\\data';

  // ------------------------------------------------------------------ events
  const org = (name, email) => ({ name, email, display: `${name} <${email}>` });
  const att = (name, email, role = 'REQ-PARTICIPANT', status = 'ACCEPTED', type = 'INDIVIDUAL') => ({ name, email, role, status, type });

  function addEvent(calId, opts) {
    state.seq.event += 1;
    const seq = String(state.seq.event).padStart(3, '0');
    const allDay = !!opts.allDay;
    const start = allDay ? dateOnly(opts.day) : dt(opts.day, opts.sh, opts.sm || 0);
    const end = allDay ? dateOnly(opts.day + (opts.days || 1)) : dt(opts.day, opts.eh, opts.em || 0);
    state.events.push({
      event_id: `${calId}-${seq}`,
      calendar_id: calId,
      uid: opts.uid || `demo-event-${seq}@example.com`,
      recurrence_id: opts.recurrence_id || null,
      summary: opts.summary !== undefined ? opts.summary : '',
      start, end,
      is_recurring: !!opts.rrule,
      recurrence_rule: opts.rrule || null,
      organizer: opts.organizer || null,
      attendees: opts.attendees || [],
      meeting_room: opts.meeting_room || null,
      location: opts.location || null,
      checkin_required: opts.checkin_required === undefined ? null : opts.checkin_required,
      checkin_time: opts.checkin_time || null,
      description: opts.description || null,
      attachments: opts.attachments || [],
      source_file: `${calId}-${seq}.ics`
    });
  }

  function seedEvents() {
    const WF = org('王芳', 'wangfang@example.com');
    const ZS = att('张三', 'zhangsan@example.com');
    const LS = att('李四', 'lisi@example.com', 'OPT-PARTICIPANT', 'TENTATIVE');
    const ZL = att('赵六', 'zhaoliu@example.com');
    const CQ = att('陈七', 'chenqi@example.com');

    // --- 团队协作
    addEvent('cal-work', {
      day: -5, sh: 9, sm: 30, eh: 10, em: 30, summary: '周一项目例会',
      rrule: 'FREQ=WEEKLY;BYDAY=MO', organizer: WF, attendees: [ZS, LS, ZL],
      meeting_room: '上海厅', location: '总部大楼 5F 上海厅',
      checkin_required: true, checkin_time: dt(-5, 9, 15),
      description: '同步本周进展、风险与下周计划。\n请各负责人提前更新任务看板。',
      attachments: ['项目周报-第49周.pdf']
    });
    addEvent('cal-work', {
      day: -3, sh: 14, eh: 15, em: 30, summary: '产品需求评审',
      organizer: WF, attendees: [ZS, ZL, att('孙八', 'sunba@example.com', 'CHAIR', 'ACCEPTED', 'INDIVIDUAL')],
      meeting_room: '杭州厅', location: '总部大楼 5F 杭州厅',
      checkin_required: true, checkin_time: dt(-3, 13, 45),
      description: '评审 2027 年第一季度需求清单与优先级。',
      attachments: ['需求说明-v2.docx', '原型截图.png']
    });
    addEvent('cal-work', {
      day: -1, sh: 10, eh: 11, summary: '客户方案沟通（线上）',
      organizer: org('周九', 'zhoujiu@example.com'),
      attendees: [ZS, att('吴十', 'wushi@example.com', 'REQ-PARTICIPANT', 'NEEDS-ACTION', 'INDIVIDUAL')],
      location: '线上会议', checkin_required: false,
      description: '与客户确认实施方案范围与交付节奏。'
    });
    addEvent('cal-work', {
      day: 0, sh: 9, eh: 9, em: 30, summary: '每日站会',
      rrule: 'FREQ=DAILY;BYDAY=MO,TU,WE,TH,FR', organizer: WF, attendees: [ZS, LS, ZL],
      meeting_room: '小会议室 A', location: '总部大楼 3F',
      checkin_required: false, description: '15 分钟站会：昨天完成、今天计划、阻塞项。'
    });
    addEvent('cal-work', {
      day: 0, sh: 11, eh: 12, summary: '周一项目例会（本周改期）',
      rrule: 'FREQ=WEEKLY;BYDAY=MO', recurrence_id: `${dateOnly(-5)}T093000`,
      organizer: WF, attendees: [ZS, LS, ZL], meeting_room: '上海厅',
      location: '总部大楼 5F 上海厅', checkin_required: true, checkin_time: dt(0, 10, 45),
      description: '因周一下午有客户到访，本周例会调整至 11:00。'
    });
    addEvent('cal-work', {
      day: 0, sh: 13, sm: 30, eh: 14, em: 30, summary: '季度规划讨论',
      organizer: WF, attendees: [ZS, LS, ZL, CQ], meeting_room: '北京厅',
      location: '总部大楼 5F 北京厅', checkin_required: true, checkin_time: dt(0, 13, 15),
      description: '讨论下季度目标、资源投入与关键里程碑。',
      attachments: ['季度目标-草案.xlsx']
    });
    addEvent('cal-work', {
      day: 0, sh: 16, eh: 17, summary: '面试：后端工程师候选人',
      organizer: org('郑十一', 'zhengshiyi@example.com'),
      attendees: [ZS, att('钱十二', 'qianshier@example.com')],
      location: '3F 洽谈室', checkin_required: null,
      description: '技术面：系统设计与编码能力。'
    });
    addEvent('cal-work', {
      day: 1, sh: 10, eh: 12, summary: '架构设计评审',
      rrule: 'FREQ=WEEKLY;BYDAY=TH', organizer: WF, attendees: [ZS, ZL],
      meeting_room: '上海厅', location: '总部大楼 5F 上海厅', checkin_required: true,
      description: '评审同步服务拆分方案与接口契约。'
    });
    addEvent('cal-work', {
      day: 2, sh: 15, eh: 16, summary: '一对一沟通',
      organizer: WF, attendees: [ZS], location: '3F 洽谈室',
      checkin_required: false, description: '双周一对一：进展、成长与支持需求。'
    });
    addEvent('cal-work', {
      day: 4, allDay: true, days: 1, summary: '团队建设日',
      organizer: WF, location: '西郊团建基地', checkin_required: null,
      description: '全天日程示例：日期型（无具体时间）。'
    });
    addEvent('cal-work', {
      day: 6, sh: 11, eh: 12, summary: '供应商评估会',
      organizer: WF, attendees: [ZL, CQ], meeting_room: '广州厅',
      location: '总部大楼 5F 广州厅', checkin_required: true,
      attachments: ['供应商评估表.pdf']
    });
    addEvent('cal-work', {
      day: 8, sh: 14, eh: 17, summary: '年度复盘工作坊',
      organizer: WF, attendees: [ZS, LS, ZL, CQ], meeting_room: '上海厅',
      location: '总部大楼 5F 上海厅', checkin_required: true, checkin_time: dt(8, 13, 45),
      description: '回顾年度目标达成情况，提炼经验与改进项。',
      attachments: ['复盘模板.pptx', '年度数据汇总.xlsx']
    });
    addEvent('cal-work', {
      day: 11, sh: 10, eh: 11, summary: '月度全员会',
      rrule: 'FREQ=MONTHLY;BYMONTHDAY=28', organizer: WF, attendees: [ZS, LS, ZL],
      location: '多功能厅', checkin_required: true, description: '公司月度经营与业务进展通报。'
    });
    addEvent('cal-work', {
      day: 14, sh: 9, sm: 30, eh: 10, summary: '迭代评审',
      organizer: ZS, attendees: [WF, ZL], meeting_room: '杭州厅',
      location: '总部大楼 5F 杭州厅', checkin_required: false
    });

    // --- 会议室预订
    addEvent('cal-room', {
      day: -4, sh: 13, eh: 14, summary: '会议室预订 · 上海厅（下午场）',
      organizer: ZS, meeting_room: '上海厅', location: '总部大楼 5F', checkin_required: true
    });
    addEvent('cal-room', {
      day: 1, sh: 14, eh: 15, summary: '会议室预订 · 北京厅',
      organizer: ZL, meeting_room: '北京厅', location: '总部大楼 5F', checkin_required: true
    });
    addEvent('cal-room', {
      day: 3, sh: 9, eh: 10, summary: '会议室预订 · 杭州厅',
      organizer: CQ, meeting_room: '杭州厅', location: '总部大楼 5F', checkin_required: false
    });
    addEvent('cal-room', {
      day: 7, sh: 15, sm: 30, eh: 17, summary: '会议室预订 · 广州厅',
      organizer: WF, meeting_room: '广州厅', location: '总部大楼 5F', checkin_required: true
    });
    addEvent('cal-room', {
      day: -8, sh: 10, eh: 11, summary: '会议室预订 · 深圳厅',
      organizer: ZS, meeting_room: '深圳厅', location: '总部大楼 5F', checkin_required: true
    });

    // --- 个人日程
    addEvent('cal-personal', {
      day: -2, sh: 19, eh: 20, em: 30, summary: '健身训练',
      organizer: null, location: '社区健身房', checkin_required: null,
      description: '力量训练 45 分钟 + 拉伸。'
    });
    addEvent('cal-personal', {
      day: 0, sh: 20, eh: 21, summary: '阅读时间',
      organizer: null, location: null, checkin_required: null,
      description: '阅读《设计数据密集型应用》第 5 章。'
    });
    addEvent('cal-personal', {
      day: 3, sh: 18, sm: 30, eh: 20, summary: '朋友聚餐',
      organizer: null, attendees: [CQ], location: '滨江餐厅', checkin_required: null,
      description: '提前 10 分钟到店取号。'
    });
    addEvent('cal-personal', {
      day: 5, allDay: true, days: 1, summary: '年假（示例）',
      organizer: null, location: null, checkin_required: null,
      description: '全天日程示例：无时间字段，字段缺失时以空值展示。'
    });
    addEvent('cal-personal', {
      day: 9, sh: 8, eh: 9, summary: '体检预约',
      organizer: null, location: '市中心医院体检中心', checkin_required: true,
      checkin_time: dt(9, 7, 45), description: '空腹前往，携带身份证件。'
    });
    addEvent('cal-personal', {
      day: -10, sh: 10, eh: 11, em: 30, summary: '周末徒步',
      organizer: null, location: '北山公园', checkin_required: null
    });
    addEvent('cal-personal', {
      day: 20, sh: 19, sm: 30, eh: 21, em: 30, summary: '线上课程：系统设计',
      rrule: 'FREQ=WEEKLY;BYDAY=WE', organizer: null, location: '线上',
      checkin_required: null, description: '每周三晚线上课程，共 8 节。'
    });

    // --- 字段缺失示例（主题、组织者、地点、签到、描述、附件均为空）
    addEvent('cal-work', {
      day: -6, sh: 12, eh: 13, summary: '',
      organizer: null, attendees: [], meeting_room: null, location: null,
      checkin_required: null, description: null, attachments: []
    });
  }

  // ------------------------------------------------------------------- logs
  function seedLog(level, source, message, detail, ts) {
    state.logs.push({ id: state.seq.log++, ts: ts || nowISO(), level, source, message, detail: detail || null });
  }

  function seedLogs() {
    seedLog('INFO', 'system', 'CalSync 1.0.0 已启动（演示模式：GitHub Pages 静态样本，数据为合成示例）', '本页面不连接任何后端服务，所有操作仅作用于浏览器内存，刷新后恢复初始状态。', minutesAgo(180));
    seedLog('INFO', 'scheduler', '调度器已启动', '同步周期 每 30 分钟；备份计划 每天 02:00；保留策略 保留最近 30 份，最长 90 天。', minutesAgo(179));
    seedLog('INFO', 'caldav', '账户连接测试成功：公司日历（示例）', 'CalDAV 服务可用（示例响应），耗时 42 ms', minutesAgo(178));
    seedLog('INFO', 'caldav', '已读取账户 公司日历（示例） 的远端日历', '发现 3 个日历：团队协作、会议室预订、项目排期', minutesAgo(176));
    seedLog('INFO', 'config', '已添加账户：公司日历（示例）', '服务器 https://caldav.example.com/dav/，用户名 demo.user', dt(-30, 10, 0));
    seedLog('INFO', 'config', '已添加日历：团队协作', '远端集合 https://caldav.example.com/dav/calendars/demo/team/', dt(-30, 10, 5));
    seedLog('INFO', 'config', '已添加账户：个人日历（示例）', '服务器 https://cloud.example.net/remote.php/dav/，用户名 demo', dt(-18, 20, 30));
    seedLog('INFO', 'sync', '自动同步完成：3 个日历', 'vdirsyncer 同步完成，本地索引已重建；新增 2 条、更新 1 条日程。', minutesAgo(12));
    seedLog('INFO', 'index', '已重建日历索引：团队协作', '解析 15 个 .ics 文件，成功 15 个，失败 0 个。', minutesAgo(12));
    seedLog('INFO', 'index', '已重建日历索引：会议室预订', '解析 5 个 .ics 文件，成功 5 个，失败 0 个。', minutesAgo(12));
    seedLog('INFO', 'index', '已重建日历索引：个人日程', '解析 7 个 .ics 文件，成功 7 个，失败 0 个。', minutesAgo(12));
    seedLog('WARNING', 'index', '部分日程缺少主题或时间字段，已按空值入库', '字段缺失属于正常情况，缺失字段在“日程数据”中以空值展示，不影响备份。', minutesAgo(12));
    seedLog('INFO', 'backup', '自动备份完成：calsync-backup-示例.json', '包含 27 条日程、3 个日历；附件仅记录文件名，不含附件内容。', minutesAgo(125));
    seedLog('INFO', 'scheduler', '下次自动同步已安排', '按同步周期重新计算下次执行时间。', minutesAgo(12));
  }

  // ---------------------------------------------------------------- backups
  function seedBackups() {
    const enabledIds = enabledCalendarIds();
    const evs = state.events.filter((e) => enabledIds.includes(e.calendar_id));
    const total = evs.length;
    const recurring = evs.filter((e) => e.is_recurring).length;
    const attachments = evs.reduce((s, e) => s + (e.attachments || []).length, 0);
    const calCount = enabledIds.length;
    const rows = [
      { offsetMin: 125, trigger: 'auto', label: '自动', size: 48213, dur: 86 },
      { offsetMin: 1580, trigger: 'auto', label: '自动', size: 47960, dur: 79 },
      { offsetMin: 3010, trigger: 'manual', label: '手动', size: 47632, dur: 104 },
      { offsetMin: 4460, trigger: 'auto', label: '自动', size: 47118, dur: 91 }
    ];
    rows.forEach((r, i) => {
      const at = new Date(Date.now() - r.offsetMin * 60000);
      const stamp = `${at.getFullYear()}${pad2(at.getMonth() + 1)}${pad2(at.getDate())}-${pad2(at.getHours())}${pad2(at.getMinutes())}${pad2(at.getSeconds())}`;
      const filename = `calsync-backup-${stamp}.json`;
      state.backups.push({
        id: state.seq.backup++, filename, created_at: fmtDateTime(at), trigger: r.trigger,
        trigger_label: r.label, size_bytes: r.size, sha256: fakeSha(filename + i),
        event_count: total, calendar_count: calCount, attachment_count: attachments,
        recurring_count: recurring, duration_ms: r.dur
      });
    });
    state.backups.sort((a, b) => (a.created_at < b.created_at ? 1 : -1));
    const newest = state.backups[0];
    state.runtime.backupLastAt = newest.created_at;
    state.runtime.backupLastFile = newest.filename;
    state.runtime.backupLastId = newest.id;
  }

  // ------------------------------------------------------------ config/status
  function accountById(id) { return state.accounts.find((a) => a.id === id) || null; }
  function calendarById(id) { return state.calendars.find((c) => c.id === id) || null; }

  function enabledCalendarIds() {
    return state.calendars
      .filter((c) => c.enabled && (accountById(c.account_id) || {}).enabled)
      .map((c) => c.id);
  }

  function publicAccount(a) {
    return {
      id: a.id, name: a.name, url: a.url, username: a.username || '',
      ca_cert: a.ca_cert || '', ca_cert_resolved: '', enabled: !!a.enabled,
      created_at: a.created_at, has_password: !!a.has_password
    };
  }

  function effectiveUrl(c) {
    if (c.remote_url) return c.remote_url;
    const a = accountById(c.account_id);
    return a ? a.url : '';
  }

  function publicCalendar(c) {
    const a = accountById(c.account_id);
    return {
      id: c.id, account_id: c.account_id, account_name: a ? a.name : '（账户已删除）',
      name: c.name, remote_url: c.remote_url || '', effective_url: effectiveUrl(c),
      color: c.color, enabled: !!c.enabled, created_at: c.created_at,
      local_dir: `${DEMO_DATA_DIR}\\sync\\${c.id}`
    };
  }

  function publicConfig() {
    return {
      accounts: state.accounts.map(publicAccount),
      calendars: state.calendars.map(publicCalendar),
      sync: Object.assign({}, state.settings.sync),
      storage: {
        local_sync_dir: state.settings.storage.local_sync_dir,
        backup_dir: state.settings.storage.backup_dir,
        local_sync_dir_resolved: `${DEMO_DATA_DIR}\\${state.settings.storage.local_sync_dir}`,
        backup_dir_resolved: `${DEMO_DATA_DIR}\\${state.settings.storage.backup_dir}`
      },
      backup_schedule: Object.assign({}, state.settings.backup_schedule),
      retention: Object.assign({}, state.settings.retention)
    };
  }

  function withCalendar(e) {
    const cal = calendarById(e.calendar_id);
    return Object.assign({}, e, {
      calendar_name: cal ? cal.name : '已删除的日历',
      calendar_color: cal ? cal.color : '#94a3b8'
    });
  }

  function nextBackupTime() {
    const s = state.settings.backup_schedule;
    if (!s.enabled) return null;
    if (s.frequency === 'interval') return minutesFromNow(s.interval_minutes);
    const [hh, mm] = String(s.time || '02:00').split(':').map(Number);
    const d = new Date();
    d.setHours(hh || 0, mm || 0, 0, 0);
    if (d.getTime() <= Date.now()) d.setDate(d.getDate() + 1);
    if (s.frequency === 'weekly') {
      const target = (s.weekday + 1) % 7; // JS: 0=Sunday, config: 0=Monday
      while (d.getDay() !== target) d.setDate(d.getDate() + 1);
    }
    return fmtDateTime(d);
  }

  function status() {
    const enabledIds = enabledCalendarIds();
    const enabledEvents = state.events.filter((e) => enabledIds.includes(e.calendar_id));
    const calStates = {};
    state.calendars.forEach((c, i) => {
      const acc = accountById(c.account_id);
      const active = c.enabled && acc && acc.enabled;
      calStates[c.id] = {
        last_attempt_at: active ? state.runtime.syncLastAt : null,
        last_sync_at: active ? state.runtime.syncLastAt : null,
        last_success_at: active ? state.runtime.syncLastAt : null,
        last_status: active ? 'success' : 'never',
        last_error: null,
        duration_ms: active ? [640, 520, 410, 380][i % 4] : null,
        event_count: active ? state.events.filter((e) => e.calendar_id === c.id).length : 0,
        parse_errors: 0
      };
    });
    const calendars = state.calendars.map((c) => {
      const acc = accountById(c.account_id);
      const st = calStates[c.id];
      return Object.assign({
        id: c.id, name: c.name, color: c.color, enabled: !!c.enabled,
        account_id: c.account_id, account_name: acc ? acc.name : '（账户已删除）',
        account_enabled: !!(acc && acc.enabled), effective_url: effectiveUrl(c),
        local_dir: `${DEMO_DATA_DIR}\\sync\\${c.id}`
      }, st);
    });
    return {
      service: {
        name: 'CalSync', version: '1.0.0', started_at: minutesAgo(180),
        uptime_seconds: 180 * 60, scheduler_running: true, vdirsyncer_version: '0.21.0',
        python_version: '3.13.14', platform: '静态样本（GitHub Pages 演示）',
        data_dir: DEMO_DATA_DIR, credential_protection: 'windows-dpapi-machine'
      },
      sync: {
        running: state.runtime.syncRunning, phase: state.runtime.syncPhase,
        trigger: state.runtime.syncTrigger, last_sync_at: state.runtime.syncLastAt,
        last_status: 'success', last_error: null, last_trigger: 'auto',
        duration_ms: state.runtime.syncDuration,
        next_sync_at: state.settings.sync.auto_sync ? minutesFromNow(18) : null,
        auto_sync: !!state.settings.sync.auto_sync,
        interval_minutes: state.settings.sync.interval_minutes
      },
      backup: {
        running: state.runtime.backupRunning, phase: state.runtime.backupPhase,
        trigger: state.runtime.backupTrigger, last_backup_at: state.runtime.backupLastAt,
        last_status: state.runtime.backupLastAt ? 'success' : 'never', last_error: null,
        last_trigger: 'auto', last_file: state.runtime.backupLastFile,
        last_backup_id: state.runtime.backupLastId, duration_ms: state.runtime.backupDuration,
        next_backup_at: nextBackupTime(),
        schedule: Object.assign({}, state.settings.backup_schedule),
        retention: Object.assign({}, state.settings.retention)
      },
      storage: {
        local_sync_dir: `${DEMO_DATA_DIR}\\${state.settings.storage.local_sync_dir}`,
        backup_dir: `${DEMO_DATA_DIR}\\${state.settings.storage.backup_dir}`
      },
      stats: {
        accounts: state.accounts.length,
        enabled_accounts: state.accounts.filter((a) => a.enabled).length,
        calendars: state.calendars.length,
        enabled_calendars: enabledIds.length,
        events: enabledEvents.length,
        recurring_events: enabledEvents.filter((e) => e.is_recurring).length,
        attachments: enabledEvents.reduce((s, e) => s + (e.attachments || []).length, 0),
        backups: state.backups.length
      },
      calendars,
      generated_at: nowISO()
    };
  }

  // ----------------------------------------------------------------- filters
  function matchFilters(e, p) {
    if (p.calendar_id && e.calendar_id !== p.calendar_id) return false;
    if (p.recurring === 'true' && !e.is_recurring) return false;
    if (p.recurring === 'false' && e.is_recurring) return false;
    if (p.q) {
      const q = p.q.toLowerCase();
      const o = e.organizer || {};
      const hay = [
        e.summary, e.description, e.location, e.meeting_room, e.uid,
        o.display, o.name, o.email,
        ...(e.attendees || []).flatMap((a) => [a.name, a.email]),
        ...(e.attachments || [])
      ].filter(Boolean).join(' ').toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  }

  function listEvents(p) {
    const order = p.order === 'asc' ? 'asc' : 'desc';
    const date = p.date || '';
    const limit = Math.max(1, Math.min(Number(p.limit) || 100, 500));
    const offset = Math.max(0, Number(p.offset) || 0);
    let items = state.events.filter((e) => matchFilters(e, p));
    if (date) items = items.filter((e) => String(e.start || '').slice(0, 10) === date);
    items.sort((a, b) => {
      const sa = a.start || '', sb = b.start || '';
      if (!sa && sb) return 1;
      if (sa && !sb) return -1;
      if (sa !== sb) return (sa < sb ? -1 : 1) * (order === 'asc' ? 1 : -1);
      return String(a.summary || '').localeCompare(String(b.summary || ''), 'zh-Hans-CN');
    });
    const total = items.length;
    return {
      items: items.slice(offset, offset + limit).map(withCalendar),
      total, limit, offset, order
    };
  }

  function eventDays(p) {
    let items = state.events.filter((e) => matchFilters(e, p) && e.start);
    if (p.start) items = items.filter((e) => e.start.slice(0, 10) >= p.start);
    if (p.end) items = items.filter((e) => e.start.slice(0, 10) <= p.end);
    const map = {};
    items.forEach((e) => {
      const day = e.start.slice(0, 10);
      map[day] = (map[day] || 0) + 1;
    });
    const days = Object.keys(map).sort().map((d) => ({ date: d, count: map[d] }));
    return { items: days, total: days.reduce((s, d) => s + d.count, 0), start: p.start || null, end: p.end || null };
  }

  // -------------------------------------------------------------- operations
  function startSync(trigger) {
    if (state.runtime.syncRunning) return fail(409, '同步任务正在运行，请稍候');
    state.runtime.syncRunning = true;
    state.runtime.syncPhase = '正在与 CalDAV 服务器同步…';
    state.runtime.syncTrigger = trigger || 'manual';
    const dur = 1000 + Math.floor(Math.random() * 500);
    setTimeout(() => {
      state.runtime.syncRunning = false;
      state.runtime.syncPhase = '';
      state.runtime.syncTrigger = '';
      state.runtime.syncLastAt = nowISO();
      state.runtime.syncDuration = dur;
      const ids = enabledCalendarIds();
      const total = state.events.filter((e) => ids.includes(e.calendar_id)).length;
      seedLog('INFO', 'sync', `手动同步完成：${ids.length} 个日历，共 ${total} 条日程`, `耗时 ${(dur / 1000).toFixed(1)} 秒；远端无新增或冲突变更（演示数据）。`);
    }, dur);
    return json({ accepted: true, message: '同步任务已启动（演示模式将自动完成）' }, 202);
  }

  function startBackup(trigger) {
    if (state.runtime.backupRunning) return fail(409, '备份任务正在运行，请稍候');
    state.runtime.backupRunning = true;
    state.runtime.backupPhase = '正在写入 JSON 备份…';
    state.runtime.backupTrigger = trigger || 'manual';
    const dur = 700 + Math.floor(Math.random() * 400);
    setTimeout(() => {
      state.runtime.backupRunning = false;
      state.runtime.backupPhase = '';
      state.runtime.backupTrigger = '';
      const now = new Date();
      const stamp = `${now.getFullYear()}${pad2(now.getMonth() + 1)}${pad2(now.getDate())}-${pad2(now.getHours())}${pad2(now.getMinutes())}${pad2(now.getSeconds())}`;
      const ids = enabledCalendarIds();
      const evs = state.events.filter((e) => ids.includes(e.calendar_id));
      const rec = {
        id: state.seq.backup++, filename: `calsync-backup-${stamp}.json`,
        created_at: fmtDateTime(now), trigger: 'manual', trigger_label: '手动',
        size_bytes: 32000 + evs.length * 620, sha256: fakeSha(stamp + evs.length),
        event_count: evs.length, calendar_count: ids.length,
        attachment_count: evs.reduce((s, e) => s + (e.attachments || []).length, 0),
        recurring_count: evs.filter((e) => e.is_recurring).length, duration_ms: dur
      };
      state.backups.unshift(rec);
      state.runtime.backupLastAt = rec.created_at;
      state.runtime.backupLastFile = rec.filename;
      state.runtime.backupLastId = rec.id;
      state.runtime.backupDuration = dur;
      seedLog('INFO', 'backup', `已生成 JSON 备份：${rec.filename}`, `包含 ${rec.event_count} 条日程、${rec.calendar_count} 个日历；附件名 ${rec.attachment_count} 个；SHA-256 ${rec.sha256.slice(0, 16)}…（演示数据）。`);
    }, dur);
    return json({ accepted: true, message: '备份任务已启动（演示模式将自动完成）' }, 202);
  }

  function backupJson(row) {
    return {
      schema_version: 1,
      generated_at: row.created_at,
      filename: row.filename,
      note: 'CalSync 样本站生成的示例备份（合成数据）',
      summary: {
        calendars: row.calendar_count, events: row.event_count,
        attachments: row.attachment_count, recurring: row.recurring_count
      },
      calendars: state.calendars.map((c) => ({ id: c.id, name: c.name, color: c.color, enabled: !!c.enabled })),
      events: state.events.map((e) => ({
        event_id: e.event_id, calendar_id: e.calendar_id, uid: e.uid,
        recurrence_id: e.recurrence_id, summary: e.summary || null,
        start: e.start, end: e.end, is_recurring: e.is_recurring,
        recurrence_rule: e.recurrence_rule, organizer: e.organizer,
        attendees: e.attendees, meeting_room: e.meeting_room,
        location: e.location, checkin_required: e.checkin_required,
        checkin_time: e.checkin_time, description: e.description,
        attachments: e.attachments
      }))
    };
  }

  function downloadBackup(row) {
    const blob = new Blob([JSON.stringify(backupJson(row), null, 2)], { type: 'application/json;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = row.filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 3000);
  }

  // The download link is a normal <a href="/api/backups/{id}/download">, which
  // would leave the static site; intercept it and produce the file client-side.
  document.addEventListener('click', (e) => {
    const a = e.target && e.target.closest ? e.target.closest('a[href^="/api/backups/"]') : null;
    if (!a) return;
    const m = (a.getAttribute('href') || '').match(/^\/api\/backups\/(\d+)\/download/);
    if (!m) return;
    e.preventDefault();
    e.stopPropagation();
    const row = state.backups.find((b) => String(b.id) === m[1]);
    if (row) downloadBackup(row);
  }, true);

  // ------------------------------------------------------------------ router
  function parseBody(init) {
    try { return init && init.body ? JSON.parse(init.body) : {}; } catch (err) { return {}; }
  }

  async function handle(method, url, init) {
    const path = url.pathname;
    const p = {};
    url.searchParams.forEach((v, k) => { p[k] = v; });
    const body = parseBody(init);
    let m;

    if (method === 'GET' && path === '/api/health') {
      return json({ status: 'ok', name: 'CalSync', version: '1.0.0', demo: true });
    }
    if (method === 'GET' && path === '/api/status') return json(status());
    if (method === 'GET' && path === '/api/config') return json(publicConfig());

    if (method === 'PUT' && path === '/api/settings') {
      if (body.sync) state.settings.sync = Object.assign({}, state.settings.sync, body.sync);
      if (body.storage) state.settings.storage = Object.assign({}, state.settings.storage, body.storage);
      if (body.backup_schedule) state.settings.backup_schedule = Object.assign({}, state.settings.backup_schedule, body.backup_schedule);
      if (body.retention) state.settings.retention = Object.assign({}, state.settings.retention, body.retention);
      seedLog('INFO', 'config', '运行设置已更新', `同步周期 ${state.settings.sync.interval_minutes} 分钟；备份计划 ${state.settings.backup_schedule.enabled ? state.settings.backup_schedule.frequency : '已关闭'}；保留最近 ${state.settings.retention.keep_last} 份。`);
      return json(publicConfig());
    }

    // ---- accounts
    if (method === 'POST' && path === '/api/accounts') {
      if (!body.name || !body.url) return fail(400, '账户名称与服务器地址不能为空');
      const acc = {
        id: newId('acc'), name: String(body.name).trim(), url: String(body.url).trim(),
        username: body.username || '', has_password: !!body.password,
        ca_cert: body.ca_cert || '', enabled: body.enabled !== false, created_at: nowISO()
      };
      state.accounts.push(acc);
      seedLog('INFO', 'config', `已添加账户：${acc.name}`, `服务器 ${acc.url}，用户名 ${acc.username || '（空）'}（演示数据）`);
      return json(publicAccount(acc), 201);
    }
    if ((m = path.match(/^\/api\/accounts\/([^/]+)$/)) && (method === 'PUT' || method === 'DELETE')) {
      const id = decodeURIComponent(m[1]);
      const acc = accountById(id);
      if (!acc) return fail(404, '账户不存在');
      if (method === 'PUT') {
        Object.assign(acc, {
          name: String(body.name || acc.name).trim(), url: String(body.url || acc.url).trim(),
          username: body.username || '', ca_cert: body.ca_cert || '',
          enabled: body.enabled !== false, has_password: body.password ? true : acc.has_password
        });
        seedLog('INFO', 'config', `已更新账户：${acc.name}`, null);
        return json(publicAccount(acc));
      }
      const refs = state.calendars.filter((c) => c.account_id === id);
      if (refs.length) return fail(400, `该账户下仍有 ${refs.length} 个日历，请先删除这些日历`);
      state.accounts = state.accounts.filter((a) => a.id !== id);
      seedLog('INFO', 'config', `已删除账户：${acc.name}`, null);
      return json({ ok: true });
    }
    if ((m = path.match(/^\/api\/accounts\/([^/]+)\/test$/)) && method === 'POST') {
      const acc = accountById(decodeURIComponent(m[1]));
      if (!acc) return fail(404, '账户不存在');
      const latency = 35 + Math.floor(Math.random() * 40);
      seedLog('INFO', 'caldav', `账户连接测试成功：${acc.name}`, `CalDAV 服务可用（示例响应），耗时 ${latency} ms`);
      return json({ ok: true, message: '连接成功：服务器支持 CalDAV 访问（示例响应）', latency_ms: latency });
    }
    if ((m = path.match(/^\/api\/accounts\/([^/]+)\/calendars$/)) && method === 'GET') {
      const acc = accountById(decodeURIComponent(m[1]));
      if (!acc) return fail(404, '账户不存在');
      const base = acc.url.replace(/\/$/, '');
      return json({
        items: [
          { name: '团队协作', url: `${base}/calendars/demo/team/`, color: '#0f766e' },
          { name: '会议室预订', url: `${base}/calendars/demo/rooms/`, color: '#2563eb' },
          { name: '项目排期', url: `${base}/calendars/demo/roadmap/`, color: '#a16207' }
        ],
        total: 3
      });
    }

    // ---- calendars
    if (method === 'POST' && path === '/api/calendars') {
      if (!body.account_id || !accountById(body.account_id)) return fail(400, '所选账户不存在');
      if (!body.name) return fail(400, '日历名称不能为空');
      const cal = {
        id: newId('cal'), account_id: body.account_id, name: String(body.name).trim(),
        remote_url: body.remote_url || '', color: (body.color || '#2f7d6d').toLowerCase(),
        enabled: body.enabled !== false, created_at: nowISO()
      };
      state.calendars.push(cal);
      seedLog('INFO', 'config', `已添加日历：${cal.name}`, `远端集合 ${effectiveUrl(cal) || '（未填写）'}（演示数据）`);
      return json(publicCalendar(cal), 201);
    }
    if ((m = path.match(/^\/api\/calendars\/([^/]+)$/)) && (method === 'PUT' || method === 'DELETE')) {
      const id = decodeURIComponent(m[1]);
      const cal = calendarById(id);
      if (!cal) return fail(404, '日历不存在');
      if (method === 'PUT') {
        if (!body.account_id || !accountById(body.account_id)) return fail(400, '所选账户不存在');
        Object.assign(cal, {
          account_id: body.account_id, name: String(body.name || cal.name).trim(),
          remote_url: body.remote_url || '', color: (body.color || cal.color).toLowerCase(),
          enabled: body.enabled !== false
        });
        seedLog('INFO', 'config', `已更新日历：${cal.name}`, null);
        return json(publicCalendar(cal));
      }
      state.calendars = state.calendars.filter((c) => c.id !== id);
      state.events = state.events.filter((e) => e.calendar_id !== id);
      seedLog('INFO', 'config', `已删除日历：${cal.name}`, '同步配置与本地索引已移除，历史备份保持不变（演示数据）。');
      return json({ ok: true });
    }

    // ---- operations
    if (method === 'POST' && path === '/api/sync') return startSync('manual');
    if (method === 'POST' && path === '/api/backup') return startBackup('manual');

    // ---- backups
    if (method === 'GET' && path === '/api/backups') {
      const items = state.backups.slice().sort((a, b) => (a.created_at < b.created_at ? 1 : -1));
      return json({ items, total: items.length });
    }
    if ((m = path.match(/^\/api\/backups\/(\d+)\/download$/)) && method === 'GET') {
      const row = state.backups.find((b) => String(b.id) === m[1]);
      if (!row) return fail(404, '备份不存在');
      return new Response(JSON.stringify(backupJson(row), null, 2), {
        status: 200, headers: { 'Content-Type': 'application/json; charset=utf-8' }
      });
    }
    if ((m = path.match(/^\/api\/backups\/(\d+)$/)) && method === 'DELETE') {
      const row = state.backups.find((b) => String(b.id) === m[1]);
      if (!row) return fail(404, '备份不存在');
      state.backups = state.backups.filter((b) => String(b.id) !== m[1]);
      const newest = state.backups.slice().sort((a, b) => (a.created_at < b.created_at ? 1 : -1))[0];
      state.runtime.backupLastAt = newest ? newest.created_at : null;
      state.runtime.backupLastFile = newest ? newest.filename : '';
      state.runtime.backupLastId = newest ? newest.id : null;
      seedLog('INFO', 'backup', `已删除备份：${row.filename}`, null);
      return json({ ok: true });
    }

    // ---- logs
    if (method === 'GET' && path === '/api/logs') {
      const limit = Math.max(1, Math.min(Number(p.limit) || 100, 1000));
      const offset = Math.max(0, Number(p.offset) || 0);
      let items = state.logs.slice().sort((a, b) => b.id - a.id);
      if (p.level) items = items.filter((l) => l.level === p.level);
      if (p.source) items = items.filter((l) => l.source === p.source);
      if (p.q) {
        const q = p.q.toLowerCase();
        items = items.filter((l) => `${l.message || ''} ${l.detail || ''}`.toLowerCase().includes(q));
      }
      return json({ items: items.slice(offset, offset + limit), total: items.length, limit, offset });
    }
    if (method === 'DELETE' && path === '/api/logs') {
      state.logs = [];
      seedLog('INFO', 'system', '日志已清空', null);
      return json({ ok: true });
    }

    // ---- events
    if (method === 'GET' && path === '/api/events/days') return json(eventDays(p));
    if (method === 'GET' && path === '/api/events') return json(listEvents(p));

    return fail(404, '接口不存在（样本站仅实现演示所需接口）');
  }

  // ------------------------------------------------------------------- boot
  seedEvents();
  seedLogs();
  seedBackups();

  window.fetch = function (input, init) {
    let url = null;
    if (typeof input === 'string') url = input;
    else if (input && typeof input.url === 'string') url = input.url;
    if (url) {
      let parsed = null;
      try { parsed = new URL(url, window.location.href); } catch (err) { parsed = null; }
      if (parsed && parsed.origin === window.location.origin && parsed.pathname.indexOf('/api/') === 0) {
        const method = String((init && init.method) || (input && input.method) || 'GET').toUpperCase();
        return handle(method, parsed, init || {});
      }
    }
    return realFetch(input, init);
  };
})();
