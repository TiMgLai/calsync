/* CalSync web console — vanilla JS SPA, no build step, no external dependencies. */
(function () {
  'use strict';

  // ------------------------------------------------------------------ icons
  const ICONS = {
    plus: '<path d="M12 5v14M5 12h14"/>',
    refresh: '<path d="M20 11a8 8 0 0 0-14.9-3M4 4v4h4M4 13a8 8 0 0 0 14.9 3M20 20v-4h-4"/>',
    download: '<path d="M12 3v12M7 10l5 5 5-5M4 19h16"/>',
    trash: '<path d="M4 7h16M9 7V5a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2M6.5 7l.8 12a2 2 0 0 0 2 1.8h5.4a2 2 0 0 0 2-1.8L17.5 7M10 11v6M14 11v6"/>',
    edit: '<path d="M4 20h4L19 9l-4-4L4 16v4zM13.5 6.5l4 4"/>',
    play: '<path d="M7 5l12 7-12 7z"/>',
    check: '<path d="m5 12.5 4.5 4.5L19 7.5"/>',
    alert: '<path d="M12 4 2.8 19.5h18.4L12 4zM12 10v4.5M12 17.2v.3"/>',
    x: '<path d="M6 6l12 12M18 6 6 18"/>',
    search: '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>',
    clock: '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>',
    folder: '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
    shield: '<path d="M12 3 5 6v5c0 4.4 3 8.3 7 9.5 4-1.2 7-5.1 7-9.5V6z"/><path d="m9 12 2 2 4-4"/>',
    server: '<rect x="3" y="4" width="18" height="7" rx="2"/><rect x="3" y="13" width="18" height="7" rx="2"/><path d="M7 7.5h.01M7 16.5h.01M11 7.5h5M11 16.5h5"/>',
    database: '<ellipse cx="12" cy="5.5" rx="8" ry="3"/><path d="M4 5.5v6c0 1.7 3.6 3 8 3s8-1.3 8-3v-6M4 11.5v6c0 1.7 3.6 3 8 3s8-1.3 8-3v-6"/>',
    calendar: '<rect x="3" y="5" width="18" height="16" rx="3"/><path d="M8 3v4M16 3v4M3 10h18"/>',
    users: '<circle cx="9" cy="8" r="3.2"/><path d="M3 20c0-3.2 2.7-5.2 6-5.2s6 2 6 5.2M16 5.2a3 3 0 0 1 0 5.8M17.5 14.6c2.1.5 3.5 2.2 3.5 5.4"/>',
    mapPin: '<path d="M12 21s7-6.2 7-11.5a7 7 0 1 0-14 0C5 14.8 12 21 12 21z"/><circle cx="12" cy="9.5" r="2.4"/>',
    paperclip: '<path d="m20 11.5-8.2 8.2a5 5 0 0 1-7-7l8.5-8.5a3.4 3.4 0 0 1 4.8 4.8l-8.3 8.3a1.8 1.8 0 0 1-2.6-2.6l7.6-7.6"/>',
    info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 7.7v.3"/>',
    chevronDown: '<path d="m6 9 6 6 6-6"/>',
    chevronLeft: '<path d="m14 6-6 6 6 6"/>',
    chevronRight: '<path d="m10 6 6 6-6 6"/>',
    lock: '<rect x="5" y="10" width="14" height="10" rx="2.5"/><path d="M8 10V7.5a4 4 0 0 1 8 0V10"/>',
    fileText: '<path d="M6 3h8l4 4v14H6z"/><path d="M14 3v4h4M9 12h6M9 16h6"/>',
    external: '<path d="M14 4h6v6M20 4l-9 9M18 14v4a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4"/>',
    backup: '<path d="M4 7.5 12 3l8 4.5v9L12 21l-8-4.5z"/><path d="M4 7.5 12 12l8-4.5M12 12v9"/>',
    activity: '<path d="M3 12h4l2.5-7 5 14 2.5-7h4"/>',
    cloud: '<path d="M7 18a4.5 4.5 0 0 1-.5-9 6 6 0 0 1 11.5 1.5A4 4 0 0 1 17.5 18z"/>',
    copy: '<rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V6a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2h2"/>',
    list: '<path d="M8 6h12M8 12h12M8 18h12M4 6h.01M4 12h.01M4 18h.01"/>',
    sliders: '<path d="M4 7h10M18 7h2M4 17h2M10 17h10"/><circle cx="16" cy="7" r="2.2"/><circle cx="8" cy="17" r="2.2"/>',
    wifi: '<path d="M3 9a14 14 0 0 1 18 0M6.5 12.5a9 9 0 0 1 11 0M10 16a4 4 0 0 1 4 0"/><circle cx="12" cy="19" r="1"/>',
    tag: '<path d="M3 12V5a2 2 0 0 1 2-2h7l9 9-9 9z"/><circle cx="8" cy="8" r="1.4"/>'
  };

  function icon(name, size = 18, cls = '') {
    return `<svg class="${cls}" viewBox="0 0 24 24" width="${size}" height="${size}" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICONS[name] || ''}</svg>`;
  }

  // ---------------------------------------------------------------- helpers
  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));
  const ESC_MAP = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };
  const esc = (v) => String(v == null ? '' : v).replace(/[&<>"']/g, (c) => ESC_MAP[c]);
  const pad2 = (n) => String(n).padStart(2, '0');
  const WEEKDAYS = ['周一', '周二', '周三', '周四', '周五', '周六', '周日'];
  const COLOR_PRESETS = ['#0f766e', '#2563eb', '#7c3aed', '#c2410c', '#be123c', '#a16207', '#15803d', '#475569'];

  function parseDate(iso) {
    if (!iso) return null;
    const s = String(iso);
    if (/^\d{4}-\d{2}-\d{2}$/.test(s)) {
      const [y, m, d] = s.split('-').map(Number);
      return new Date(y, m - 1, d);
    }
    const d = new Date(s);
    return isNaN(d.getTime()) ? null : d;
  }
  function fmtDateTime(iso) {
    if (!iso) return '—';
    if (/^\d{4}-\d{2}-\d{2}$/.test(iso)) return iso;
    const d = parseDate(iso);
    if (!d) return String(iso);
    return `${d.getFullYear()}-${pad2(d.getMonth() + 1)}-${pad2(d.getDate())} ${pad2(d.getHours())}:${pad2(d.getMinutes())}`;
  }
  function fmtDateTimeSec(iso) {
    if (!iso) return '—';
    const d = parseDate(iso);
    if (!d) return String(iso);
    return `${fmtDateTime(iso)}:${pad2(d.getSeconds())}`;
  }
  function fmtTime(d) { return `${pad2(d.getHours())}:${pad2(d.getMinutes())}`; }
  function fmtDateShort(d) { return `${pad2(d.getMonth() + 1)}-${pad2(d.getDate())} ${fmtTime(d)}`; }
  function relativeTime(iso) {
    if (!iso) return '—';
    const d = parseDate(iso);
    if (!d) return String(iso);
    const diff = d.getTime() - Date.now();
    const abs = Math.abs(diff);
    if (abs < 45000) return diff >= 0 ? '即将' : '刚刚';
    let text;
    if (abs < 3600000) text = `${Math.max(1, Math.round(abs / 60000))} 分钟`;
    else if (abs < 86400000) text = `${Math.round(abs / 3600000)} 小时`;
    else if (abs < 86400000 * 14) text = `${Math.round(abs / 86400000)} 天`;
    else return fmtDateTime(iso);
    return diff >= 0 ? `${text}后` : `${text}前`;
  }
  function nextRunText(iso, running) {
    if (running) return '执行中';
    if (!iso) return '未安排';
    const d = parseDate(iso);
    if (!d) return String(iso);
    const diff = d.getTime() - Date.now();
    if (diff <= 5000) return '即将执行';
    if (diff < 60000) return '不到 1 分钟后';
    if (diff < 3600000) return `${Math.ceil(diff / 60000)} 分钟后`;
    if (diff < 86400000) {
      const h = Math.floor(diff / 3600000);
      const m = Math.round((diff % 3600000) / 60000);
      return m ? `${h} 小时 ${m} 分钟后` : `${h} 小时后`;
    }
    return `${Math.round(diff / 86400000)} 天后`;
  }
  function formatBytes(n) {
    if (n == null) return '—';
    if (n < 1024) return `${n} B`;
    if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
    return `${(n / 1024 / 1024).toFixed(2)} MB`;
  }
  function formatDuration(ms) {
    if (ms == null) return '—';
    if (ms < 1000) return `${ms} ms`;
    if (ms < 60000) return `${(ms / 1000).toFixed(1)} 秒`;
    return `${Math.floor(ms / 60000)} 分 ${Math.round((ms % 60000) / 1000)} 秒`;
  }
  function humanInterval(minutes) {
    if (minutes % 1440 === 0) return `${minutes / 1440} 天`;
    if (minutes % 60 === 0) return `${minutes / 60} 小时`;
    return `${minutes} 分钟`;
  }
  function scheduleSummary(s) {
    if (!s) return '—';
    if (s.frequency === 'interval') return `每 ${humanInterval(s.interval_minutes)}`;
    if (s.frequency === 'daily') return `每天 ${s.time}`;
    return `每${WEEKDAYS[s.weekday] || '周一'} ${s.time}`;
  }
  function scheduleShort(s) {
    if (!s) return '—';
    if (s.frequency === 'interval') return `间隔 ${humanInterval(s.interval_minutes)}`;
    if (s.frequency === 'daily') return `每天 ${s.time}`;
    return `${WEEKDAYS[s.weekday] || '周一'} ${s.time}`;
  }
  function retentionSummary(r) {
    if (!r) return '—';
    return `保留最近 ${r.keep_last} 份${r.max_age_days > 0 ? `，最长 ${r.max_age_days} 天` : '，不按天数过期'}`;
  }
  function dash(value) {
    return (value === null || value === undefined || value === '') ? '<span class="faint">—</span>' : esc(value);
  }
  function trimText(s, n) {
    s = String(s || '');
    return s.length > n ? s.slice(0, n) + '…' : s;
  }
  function enabledCalendarCount(st) { return st && st.stats ? st.stats.enabled_calendars : 0; }
  function currentRoute() {
    const raw = (location.hash || '').replace(/^#\/?/, '').split('?')[0].trim();
    return ROUTES[raw] ? raw : 'overview';
  }

  // ------------------------------------------------------------------ state
  const state = {
    route: 'overview',
    status: null,
    config: null,
    page: {
      overview: { events: [], logs: [] },
      calendars: { testResults: {}, testing: null },
      events: {
        items: [], total: 0, limit: 20, offset: 0, calendar_id: '', q: '', recurring: '',
        view: 'calendar',
        cal_year: new Date().getFullYear(), cal_month: new Date().getMonth(), selected_date: '',
        day_counts: {}, day_items: [], day_total: 0
      },
      backups: { items: [] },
      logs: { items: [], total: 0, limit: 50, offset: 0, level: '', source: '', q: '', auto: true },
      settings: { dirty: false }
    },
    expandedEvents: new Set(),
    openLogs: new Set(),
    polling: false,
    modalOpen: false,
    modalClose: null,
    pendingOp: null,
    opBaseline: { sync: null, backup: null },
    fastPollUntil: 0,
    lastKeys: { overview: '', calendars: '' },
    lastError: null
  };

  async function api(path, options = {}) {
    const opts = Object.assign({ headers: {} }, options);
    if (opts.body && typeof opts.body !== 'string') {
      opts.headers['Content-Type'] = 'application/json';
      opts.body = JSON.stringify(opts.body);
    }
    let resp;
    try {
      resp = await fetch(path, opts);
    } catch (e) {
      throw new Error('无法连接到 CalSync 服务，请确认后台程序正在运行');
    }
    const text = await resp.text();
    let data = null;
    try { data = text ? JSON.parse(text) : null; } catch (e) { data = null; }
    if (!resp.ok) {
      const detail = data && data.detail ? (typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail)) : `请求失败（HTTP ${resp.status}）`;
      const err = new Error(detail);
      err.status = resp.status;
      throw err;
    }
    return data;
  }

  // ---------------------------------------------------------------- toasts
  function toast(message, type = 'info') {
    const root = $('#toast-root');
    const el = document.createElement('div');
    el.className = `toast ${type}`;
    const iconName = type === 'success' ? 'check' : type === 'error' ? 'alert' : type === 'warning' ? 'alert' : 'info';
    el.innerHTML = `<span class="toast-icon">${icon(iconName, 18)}</span><div class="toast-body">${esc(message)}</div><button class="toast-close" type="button" aria-label="关闭">${icon('x', 14)}</button>`;
    const remove = () => {
      if (!el.parentNode) return;
      el.classList.add('leaving');
      setTimeout(() => el.remove(), 190);
    };
    el.querySelector('.toast-close').addEventListener('click', remove);
    root.appendChild(el);
    setTimeout(remove, type === 'error' ? 7000 : 4500);
  }

  // ----------------------------------------------------------------- modals
  function openModal(html, onClose) {
    const root = $('#modal-root');
    state.modalClose = onClose || null;
    root.innerHTML = `<div class="modal-backdrop" id="modal-backdrop">${html}</div>`;
    state.modalOpen = true;
    document.body.classList.add('modal-open');
    const backdrop = $('#modal-backdrop');
    backdrop.addEventListener('mousedown', (e) => { if (e.target === backdrop) closeModal(); });
    $$('[data-modal-close]', root).forEach((btn) => btn.addEventListener('click', closeModal));
  }
  function closeModal() {
    if (!state.modalOpen) return;
    $('#modal-root').innerHTML = '';
    state.modalOpen = false;
    document.body.classList.remove('modal-open');
    const cb = state.modalClose;
    state.modalClose = null;
    if (cb) cb();
  }
  function confirmDialog({ title, message, confirmText = '确认', cancelText = '取消', danger = true, iconName = 'alert' }) {
    return new Promise((resolve) => {
      let decided = false;
      openModal(`
        <div class="modal" role="dialog" aria-modal="true" aria-label="${esc(title)}">
          <div class="modal-head">
            <div><h2>${esc(title)}</h2></div>
            <button class="modal-close" type="button" data-modal-close aria-label="关闭">${icon('x', 18)}</button>
          </div>
          <div class="modal-body">
            <div class="confirm-body">
              <div class="confirm-icon ${danger ? '' : 'info'}">${icon(iconName, 20)}</div>
              <div class="confirm-text">${message}</div>
            </div>
          </div>
          <div class="modal-foot">
            <button class="btn btn-secondary" type="button" data-modal-close>${esc(cancelText)}</button>
            <button class="btn ${danger ? 'btn-danger' : 'btn-primary'}" type="button" id="confirm-ok">${esc(confirmText)}</button>
          </div>
        </div>`, () => { if (!decided) resolve(false); });
      $('#confirm-ok').addEventListener('click', () => { decided = true; closeModal(); resolve(true); });
    });
  }
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && state.modalOpen) closeModal();
  });

  // ----------------------------------------------------------- status chrome
  function updateChrome() {
    const st = state.status;
    const route = ROUTES[state.route] || ROUTES.overview;
    $('#page-title').textContent = route.title;
    $('#page-subtitle').textContent = route.subtitle;
    $$('#nav .nav-item').forEach((a) => a.classList.toggle('active', a.dataset.route === state.route));
    if (!st) return;

    const syncRunning = !!st.sync.running;
    const backupRunning = !!st.backup.running;
    const busy = syncRunning || backupRunning;
    const enabled = enabledCalendarCount(st) > 0;
    const phase = syncRunning ? (st.sync.phase || '正在同步…') : backupRunning ? (st.backup.phase || '正在备份…') : '';

    const dot = $('#side-dot');
    const title = $('#side-status-title');
    const sub = $('#side-status-sub');
    dot.className = 'pulse-dot';
    if (busy) {
      dot.classList.add('warn');
      title.textContent = syncRunning ? '正在同步日历' : '正在生成备份';
      sub.textContent = phase;
    } else if (!enabled) {
      dot.classList.add('warn');
      title.textContent = '等待配置日历';
      sub.textContent = st.stats.calendars ? '请启用至少一个日历' : '尚未添加账户与日历';
    } else if (st.service.scheduler_running) {
      title.textContent = '后台服务运行中';
      sub.textContent = `自动同步 · ${scheduleShort({ frequency: 'interval', interval_minutes: st.sync.interval_minutes })}`;
    } else {
      title.textContent = '调度器未启动';
      sub.textContent = '仅 Web 控制台可用';
    }
    $('#side-version').textContent = `v${st.service.version} · vdirsyncer ${st.service.vdirsyncer_version}`;

    const pill = $('#global-pill');
    const pillText = $('#global-pill-text');
    pill.className = 'status-pill';
    if (busy) {
      pill.classList.add('busy');
      pillText.textContent = syncRunning ? '正在同步' : '正在备份';
    } else if (!enabled) {
      pill.classList.add('warn');
      pillText.textContent = '等待配置';
    } else if (st.sync.last_status === 'error') {
      pill.classList.add('err');
      pillText.textContent = '同步失败';
    } else if (st.sync.last_status === 'partial' || st.backup.last_status === 'error') {
      pill.classList.add('warn');
      pillText.textContent = '存在异常';
    } else {
      pill.classList.add('ok');
      pillText.textContent = '运行正常';
    }

    const btnSync = $('#btn-sync');
    const btnBackup = $('#btn-backup');
    btnSync.disabled = busy || !enabled;
    btnBackup.disabled = busy || !enabled;
    btnSync.innerHTML = syncRunning
      ? `<span class="spinner"></span><span>同步中…</span>`
      : `${icon('refresh', 17)}<span>立即同步</span>`;
    btnBackup.innerHTML = backupRunning
      ? `<span class="spinner"></span><span>备份中…</span>`
      : `${icon('download', 17)}<span>立即备份</span>`;
    btnSync.title = !enabled ? '请先添加并启用日历' : syncRunning ? (st.sync.phase || '同步进行中') : '立即同步全部已启用的日历';
    btnBackup.title = !enabled ? '请先添加并启用日历' : backupRunning ? (st.backup.phase || '备份进行中') : '立即生成一份 JSON 备份';

    $('#footer-left').textContent = `CalSync v${st.service.version} · vdirsyncer ${st.service.vdirsyncer_version} · 数据目录 ${st.service.data_dir}`;
    $('#footer-right').textContent = `已运行 ${formatDuration(st.service.uptime_seconds * 1000)} · 下次同步 ${nextRunText(st.sync.next_sync_at, syncRunning)}`;
  }

  function renderFatal(message) {
    $('#view').innerHTML = `<div class="card"><div class="empty"><div class="empty-icon">${icon('alert', 24)}</div><div class="empty-title">无法加载控制台</div><div class="empty-text">${esc(message)}</div><button class="btn btn-primary" type="button" data-action="reload-page">${icon('refresh', 16)}重试</button></div></div>`;
  }
  function loadingHtml(text = '正在加载…') {
    return `<div class="page-loading"><span class="spinner spinner-lg"></span><span>${esc(text)}</span></div>`;
  }

  // --------------------------------------------------------------- overview
  async function loadOverview() {
    const [st, cfg, ev, lg] = await Promise.all([
      api('/api/status'), api('/api/config'),
      api('/api/events?limit=5').catch(() => ({ items: [] })),
      api('/api/logs?limit=6').catch(() => ({ items: [] }))
    ]);
    state.status = st;
    state.config = cfg;
    state.page.overview = { events: ev.items || [], logs: lg.items || [] };
  }

  function overviewKey(st) {
    return JSON.stringify({
      stats: st.stats,
      sync: [st.sync.running, st.sync.phase, st.sync.last_status, st.sync.last_sync_at, st.sync.last_error, st.sync.next_sync_at, st.sync.auto_sync, st.sync.interval_minutes],
      backup: [st.backup.running, st.backup.phase, st.backup.last_status, st.backup.last_backup_at, st.backup.last_error, st.backup.next_backup_at, st.backup.last_file, st.backup.schedule, st.backup.retention],
      cals: st.calendars.map((c) => [c.id, c.enabled, c.account_enabled, c.last_status, c.last_sync_at, c.last_error, c.event_count, c.name, c.color])
    });
  }
  function calendarKey(st) {
    return JSON.stringify({
      stats: st.stats,
      cals: st.calendars.map((c) => [c.id, c.enabled, c.account_enabled, c.last_status, c.last_sync_at, c.last_success_at, c.last_error, c.event_count, c.parse_errors, c.name, c.color, c.effective_url]),
      sync: [st.sync.running, st.sync.phase]
    });
  }

  function syncBadge(st, opts = {}) {
    if (opts.running) return `<span class="badge info"><span class="spinner" style="width:11px;height:11px;border-width:1.6px"></span>同步中</span>`;
    const s = st.last_status;
    if (s === 'success') return `<span class="badge ok"><span class="mini-dot"></span>同步成功</span>`;
    if (s === 'partial') return `<span class="badge warn"><span class="mini-dot"></span>部分成功</span>`;
    if (s === 'error') return `<span class="badge err"><span class="mini-dot"></span>同步失败</span>`;
    return `<span class="badge outline">尚未同步</span>`;
  }
  function backupBadge(b) {
    if (b.running) return `<span class="badge info"><span class="spinner" style="width:11px;height:11px;border-width:1.6px"></span>备份中</span>`;
    if (b.last_status === 'success') return `<span class="badge ok"><span class="mini-dot"></span>备份成功</span>`;
    if (b.last_status === 'error') return `<span class="badge err"><span class="mini-dot"></span>备份失败</span>`;
    return `<span class="badge outline">尚未备份</span>`;
  }

  function eventTimeRange(start, end) {
    if (!start && !end) return '时间未提供';
    const isDate = (v) => v && /^\d{4}-\d{2}-\d{2}$/.test(v);
    if (isDate(start)) {
      if (!end) return `${start} 全天`;
      const sd = parseDate(start);
      const ed = parseDate(end);
      if (ed && ed.getTime() - sd.getTime() === 86400000) return `${start} 全天`;
      return `${start} 至 ${end}`;
    }
    if (!start) return `至 ${fmtDateTime(end)}`;
    if (!end) return `${fmtDateTime(start)} 起`;
    const sd = parseDate(start);
    const ed = parseDate(end);
    if (sd && ed && sd.toDateString() === ed.toDateString()) {
      return `${sd.getFullYear()}-${pad2(sd.getMonth() + 1)}-${pad2(sd.getDate())} ${fmtTime(sd)} – ${fmtTime(ed)}`;
    }
    return `${fmtDateTime(start)} 至 ${fmtDateTime(end)}`;
  }

  function levelBadge(level) {
    const lv = String(level || 'INFO').toUpperCase();
    if (lv === 'ERROR' || lv === 'CRITICAL') return `<span class="badge err">${esc(lv)}</span>`;
    if (lv === 'WARNING') return `<span class="badge warn">WARNING</span>`;
    if (lv === 'DEBUG') return `<span class="badge outline">DEBUG</span>`;
    return `<span class="badge info">INFO</span>`;
  }
  function sourceLabel(src) {
    const map = { sync: '同步', backup: '备份', caldav: 'CalDAV', config: '配置', system: '系统', index: '索引', scheduler: '调度', api: '接口' };
    return map[src] || src || '—';
  }

  function renderCalRow(c, opts = {}) {
    const running = opts.running && opts.activeId === c.id;
    const disabledNote = !c.enabled ? '<span class="badge outline">已停用</span>' : (!c.account_enabled ? '<span class="badge outline">账户已停用</span>' : '');
    const status = running ? syncBadge(c, { running: true }) : (c.enabled && c.account_enabled ? syncBadge(c) : '<span class="badge outline">未参与同步</span>');
    let side = '';
    if (c.enabled && c.account_enabled) {
      side = `<div class="cal-side">${status}<span class="time" title="${esc(fmtDateTime(c.last_sync_at))}">${c.last_sync_at ? relativeTime(c.last_sync_at) : '尚未同步'}</span></div>`;
    } else {
      side = `<div class="cal-side">${status}</div>`;
    }
    const parseWarn = c.parse_errors ? `<div class="warn-text">${icon('alert', 13)} ${c.parse_errors} 个本地文件解析失败，已跳过</div>` : '';
    return `
      <div class="cal-row">
        <span class="cal-swatch" style="background:${esc(c.color)}"></span>
        <div class="cal-main">
          <div class="cal-name-line"><span class="cal-name">${esc(c.name)}</span>${disabledNote}${c.parse_errors ? `<span class="badge warn">解析告警 ${c.parse_errors}</span>` : ''}</div>
          <div class="cal-meta">
            <span>${esc(c.account_name)}</span><span class="sep"></span>
            <span class="truncate" style="max-width:320px" title="${esc(c.effective_url)}">${esc(c.effective_url)}</span><span class="sep"></span>
            <span>${c.event_count} 条日程</span>
            ${c.duration_ms != null ? `<span class="sep"></span><span>耗时 ${esc(formatDuration(c.duration_ms))}</span>` : ''}
          </div>
          ${c.last_error ? `<div class="error-text">${icon('alert', 13)} ${esc(c.last_error)}</div>` : ''}
          ${parseWarn}
        </div>
        ${side}
      </div>`;
  }

  function renderCompactLog(l) {
    return `
      <div class="compact-log">
        <span class="level-dot ${esc(String(l.level).toUpperCase())}"></span>
        <div class="log-main">
          <div class="log-head">
            <span class="log-msg">${esc(l.message)}</span>
            <span class="log-time" title="${esc(fmtDateTimeSec(l.ts))}">${esc(relativeTime(l.ts))}</span>
          </div>
        </div>
      </div>`;
  }

  function renderOverview() {
    const st = state.status;
    const ov = state.page.overview || { events: [], logs: [] };
    const enabled = enabledCalendarCount(st) > 0;
    const syncRunning = !!st.sync.running;
    const backupRunning = !!st.backup.running;
    const busy = syncRunning || backupRunning;
    const activePhase = syncRunning ? st.sync.phase : backupRunning ? st.backup.phase : '';

    let eyebrow = '准备就绪', heroTitle = '', heroDesc = '', heroTone = '';
    if (!enabled) {
      eyebrow = '开始使用';
      heroTitle = '连接你的第一个 CalDAV 日历';
      heroDesc = '添加 CalDAV 账户与日历后，CalSync 会按设定周期将日程同步到本地，自动整理关键字段，并生成带校验和的 JSON 备份。';
    } else if (busy) {
      eyebrow = syncRunning ? '正在同步' : '正在备份';
      heroTitle = activePhase || (syncRunning ? '正在同步日历…' : '正在生成 JSON 备份…');
      heroDesc = syncRunning
        ? 'vdirsyncer 正在与远端 CalDAV 服务器交换变更；完成后会自动重建本地日程索引并更新状态。'
        : '正在从本地 .ics 文件重建索引并写入 UTF-8 JSON 备份，完成后将按保留策略清理旧归档。';
    } else if (st.sync.last_status === 'error' || st.sync.last_status === 'partial') {
      eyebrow = '需要关注';
      heroTone = 'warn';
      heroTitle = st.sync.last_status === 'error' ? '上次同步未能完成' : '部分日历同步失败';
      heroDesc = st.sync.last_error ? `最近一次同步报告：${trimText(st.sync.last_error, 180)}` : '请前往“账户与日历”查看每个日历的错误信息，并在修正后手动重试同步。';
    } else if (st.sync.last_status === 'success') {
      eyebrow = '运行正常';
      heroTitle = '日历已同步到本地，备份按计划运行';
      heroDesc = `最近一次同步于 ${fmtDateTime(st.sync.last_sync_at)} 完成（${relativeTime(st.sync.last_sync_at)}），耗时 ${formatDuration(st.sync.duration_ms)}。下次自动同步安排在 ${nextRunText(st.sync.next_sync_at, false)}。`;
    } else {
      eyebrow = '准备就绪';
      heroTitle = '服务已启动，等待首次同步';
      heroDesc = `已启用 ${st.stats.enabled_calendars} 个日历。首次同步将在服务启动后自动开始；你也可以点击右上角“立即同步”马上执行。`;
    }

    const nextSyncLabel = syncRunning ? '同步进行中' : nextRunText(st.sync.next_sync_at, false);
    const nextSyncSub = st.sync.auto_sync ? `每 ${humanInterval(st.sync.interval_minutes)}自动同步` : '自动同步已关闭';
    const ringIcon = syncRunning ? '<span class="spinner spinner-lg" style="color:#7de6d1"></span>' : backupRunning ? icon('backup', 30) : icon(syncToneIcon(st), 30);
    const heroChips = [];
    heroChips.push(`<span class="hero-chip">${icon('clock', 14)}下次同步 <strong>${esc(nextSyncLabel)}</strong></span>`);
    heroChips.push(`<span class="hero-chip">${icon('backup', 14)}下次备份 <strong>${esc(nextRunText(st.backup.next_backup_at, backupRunning))}</strong></span>`);
    if (st.sync.last_sync_at) heroChips.push(`<span class="hero-chip">${icon('check', 14)}上次同步 <strong>${esc(relativeTime(st.sync.last_sync_at))}</strong></span>`);
    if (!enabled) heroChips.push(`<a class="hero-chip" href="#/calendars" style="color:#fff;text-decoration:none;background:rgba(255,255,255,.16)">${icon('plus', 14)}添加账户与日历</a>`);
    if (enabled && (st.sync.last_status === 'error' || st.sync.last_status === 'partial')) heroChips.push(`<span class="hero-chip err">${icon('alert', 14)}${st.sync.last_status === 'error' ? '同步失败' : '部分失败'}</span>`);

    const stats = st.stats;
    const latestBackup = st.backup.last_file || '暂无备份';
    const recentEvents = ov.events.length
      ? `<div class="table-wrap"><table class="table">
          <thead><tr><th>日程主题</th><th>时间</th><th>日历</th><th>标记</th></tr></thead>
          <tbody>${ov.events.map((e) => `
            <tr>
              <td><div class="cell-main">${e.summary ? esc(e.summary) : '<span class="faint">（无主题）</span>'}</div>${e.location ? `<div class="cell-sub truncate" title="${esc(e.location)}">${icon('mapPin', 12)} ${esc(e.location)}</div>` : ''}</td>
              <td class="nowrap">${esc(eventTimeRange(e.start, e.end))}</td>
              <td><span class="badge outline"><span class="mini-dot" style="background:${esc(e.calendar_color)};color:${esc(e.calendar_color)}"></span>${esc(e.calendar_name)}</span></td>
              <td><div class="flex flex-wrap gap-6">${e.is_recurring ? '<span class="badge purple">重复</span>' : ''}${e.attachments && e.attachments.length ? `<span class="badge info">${icon('paperclip', 12)} ${e.attachments.length}</span>` : ''}${e.checkin_required === true ? '<span class="badge warn">需签到</span>' : ''}${!e.is_recurring && !(e.attachments || []).length && e.checkin_required !== true ? '<span class="faint">—</span>' : ''}</div></td>
            </tr>`).join('')}</tbody>
        </table></div>`
      : `<div class="empty"><div class="empty-icon">${icon('calendar', 22)}</div><div class="empty-title">${enabled ? '还没有日程数据' : '尚未配置日历'}</div><div class="empty-text">${enabled ? '点击“立即同步”从 CalDAV 拉取日程，或等待下一次自动同步。' : '添加账户与日历并完成首次同步后，这里会显示最近的日程。'}</div>${enabled ? `<button class="btn btn-primary btn-sm" type="button" data-action="sync-now">${icon('refresh', 14)}立即同步</button>` : `<a class="btn btn-primary btn-sm" href="#/calendars">${icon('plus', 14)}添加账户与日历</a>`}</div>`;

    const calRows = st.calendars.length
      ? st.calendars.map((c) => renderCalRow(c, { running: syncRunning, activeId: null })).join('')
      : `<div class="empty"><div class="empty-icon">${icon('calendar', 22)}</div><div class="empty-title">还没有日历</div><div class="empty-text">先添加一个 CalDAV 账户，再为其添加需要同步的日历集合。</div><a class="btn btn-primary btn-sm" href="#/calendars">${icon('plus', 14)}去添加</a></div>`;

    $('#view').innerHTML = `
      <section class="hero">
        <div class="hero-main">
          <div class="hero-eyebrow"><span class="dot"></span>${esc(eyebrow)}</div>
          <h2>${esc(heroTitle)}</h2>
          <p>${esc(heroDesc)}</p>
          <div class="hero-meta">${heroChips.join('')}</div>
        </div>
        <div class="hero-side">
          <div class="hero-ring ${busy ? 'busy' : ''}"><div class="hero-ring-inner">${ringIcon}</div></div>
          <div>
            <div class="hero-side-label">${syncRunning ? '正在同步' : backupRunning ? '正在备份' : '下次自动同步'}</div>
            <div class="hero-side-value">${esc(syncRunning || backupRunning ? (activePhase || '处理中…') : nextSyncLabel)}</div>
            <div class="hero-side-sub">${esc(busy ? '任务完成后自动刷新' : nextSyncSub)}</div>
          </div>
        </div>
      </section>

      <section class="stat-grid">
        <div class="card stat-card">
          <div class="stat-icon">${icon('calendar', 19)}</div>
          <div><div class="stat-value">${stats.enabled_calendars}<span class="faint" style="font-size:14px;font-weight:600"> / ${stats.calendars}</span></div><div class="stat-label">已启用日历</div><div class="stat-hint">${stats.accounts} 个 CalDAV 账户</div></div>
        </div>
        <div class="card stat-card">
          <div class="stat-icon blue">${icon('list', 19)}</div>
          <div><div class="stat-value">${stats.events}</div><div class="stat-label">已索引日程</div><div class="stat-hint">${stats.attachments} 个附件名称（不含附件内容）</div></div>
        </div>
        <div class="card stat-card">
          <div class="stat-icon purple">${icon('refresh', 19)}</div>
          <div><div class="stat-value">${stats.recurring_events}</div><div class="stat-label">重复日程记录</div><div class="stat-hint">保留 RRULE 与 RECURRENCE-ID 覆盖实例</div></div>
        </div>
        <div class="card stat-card">
          <div class="stat-icon amber">${icon('backup', 19)}</div>
          <div><div class="stat-value">${stats.backups}</div><div class="stat-label">JSON 备份文件</div><div class="stat-hint">${retentionSummary(st.backup.retention)}</div></div>
        </div>
      </section>

      <div class="grid-2">
        <section class="card">
          <div class="card-head">
            <div><h3 class="card-title">${icon('calendar', 17)}日历同步 <span class="count">${stats.enabled_calendars}</span></h3><p class="card-sub">每个日历对应一个独立的本地目录与 vdirsyncer 同步对</p></div>
            <div class="card-actions"><a class="btn btn-ghost btn-sm" href="#/calendars">管理日历 ${icon('chevronRight', 14)}</a></div>
          </div>
          <div class="card-body flush"><div class="cal-list">${calRows}</div></div>
        </section>

        <div class="stack">
          <section class="card">
            <div class="card-head">
              <div><h3 class="card-title">${icon('backup', 17)}备份状态</h3><p class="card-sub">${esc(scheduleSummary(st.backup.schedule))}${st.backup.schedule.enabled ? '' : ' · 自动备份已关闭'}</p></div>
              <div class="card-actions">${backupBadge(st.backup)}</div>
            </div>
            <div class="card-body">
              <dl class="info-list">
                <div><dt>下次自动备份</dt><dd>${esc(nextRunText(st.backup.next_backup_at, backupRunning))}</dd></div>
                <div><dt>上次备份</dt><dd>${st.backup.last_backup_at ? `<span title="${esc(fmtDateTime(st.backup.last_backup_at))}">${esc(relativeTime(st.backup.last_backup_at))}</span>` : '尚未备份'}</dd></div>
                <div><dt>最近文件</dt><dd class="mono" style="font-size:11.5px">${esc(trimText(latestBackup, 34))}</dd></div>
                <div><dt>保留策略</dt><dd>${esc(retentionSummary(st.backup.retention))}</dd></div>
              </dl>
              ${st.backup.last_error ? `<div class="error-text" style="margin-top:12px">${icon('alert', 13)} ${esc(st.backup.last_error)}</div>` : ''}
              <div class="flex mt-12" style="flex-wrap:wrap">
                <button class="btn btn-secondary btn-sm" type="button" data-action="backup-now" ${busy || !enabled ? 'disabled' : ''}>${icon('download', 14)}立即备份</button>
                <a class="btn btn-ghost btn-sm" href="#/backups">查看全部备份 ${icon('chevronRight', 14)}</a>
              </div>
            </div>
          </section>

          <section class="card">
            <div class="card-head">
              <div><h3 class="card-title">${icon('list', 17)}最近日志</h3><p class="card-sub">同步、备份与连接事件</p></div>
              <div class="card-actions"><a class="btn btn-ghost btn-sm" href="#/logs">全部日志 ${icon('chevronRight', 14)}</a></div>
            </div>
            <div class="card-body flush">
              ${ov.logs.length ? ov.logs.map(renderCompactLog).join('') : `<div class="empty" style="padding:24px 16px"><div class="empty-text">暂无日志记录</div></div>`}
            </div>
          </section>
        </div>
      </div>

      <section class="card mt-16">
        <div class="card-head">
          <div><h3 class="card-title">${icon('clock', 17)}近期日程</h3><p class="card-sub">按日期倒序排列（最新日程在前），来自本地已同步的日历数据</p></div>
          <div class="card-actions"><a class="btn btn-ghost btn-sm" href="#/events">全部日程 ${icon('chevronRight', 14)}</a></div>
        </div>
        <div class="card-body flush" style="padding-top:8px">${recentEvents}</div>
      </section>`;
  }

  function syncToneIcon(st) {
    if (!enabledCalendarCount(st)) return 'plus';
    if (st.sync.last_status === 'error' || st.sync.last_status === 'partial') return 'alert';
    return 'activity';
  }

  // -------------------------------------------------------------- calendars
  async function loadCalendars() {
    const [st, cfg] = await Promise.all([api('/api/status'), api('/api/config')]);
    state.status = st;
    state.config = cfg;
  }

  function renderAccountCard(acc, st) {
    const cals = st.calendars.filter((c) => c.account_id === acc.id);
    const test = state.page.calendars.testResults[acc.id];
    const testing = state.page.calendars.testing === acc.id;
    return `
      <div class="card account-card">
        <div class="account-head">
          <div class="account-avatar">${esc((acc.name || '?').slice(0, 1).toUpperCase())}</div>
          <div style="flex:1;min-width:0">
            <div class="account-name">${esc(acc.name)} ${acc.enabled ? '<span class="badge ok">已启用</span>' : '<span class="badge outline">已停用</span>'}</div>
            <div class="account-url" title="${esc(acc.url)}">${esc(acc.url)}</div>
          </div>
        </div>
        <dl class="account-kv">
          <dt>用户名</dt><dd>${acc.username ? esc(acc.username) : '<span class="faint">未填写</span>'}</dd>
          <dt>密码</dt><dd>${acc.has_password ? `${icon('lock', 12)} 已加密保存` : '<span class="faint">未设置</span>'}</dd>
          <dt>CA 证书</dt><dd>${acc.ca_cert ? `<span class="mono" title="${esc(acc.ca_cert_resolved)}">${esc(trimText(acc.ca_cert, 30))}</span>` : '<span class="faint">使用系统信任库</span>'}</dd>
          <dt>关联日历</dt><dd>${cals.length} 个${cals.length ? `（${cals.filter((c) => c.enabled).length} 个启用）` : ''}</dd>
        </dl>
        ${test ? `<div class="test-result ${test.ok ? 'ok' : 'err'}">${icon(test.ok ? 'check' : 'alert', 13)} ${esc(test.message)}${test.latency_ms != null ? ` · ${test.latency_ms} ms` : ''}</div>` : ''}
        <div class="account-actions">
          <button class="btn btn-secondary btn-sm" type="button" data-action="test-account" data-id="${esc(acc.id)}" ${testing ? 'disabled' : ''}>${testing ? '<span class="spinner"></span>测试中…' : `${icon('wifi', 14)}测试连接`}</button>
          <button class="btn btn-ghost btn-sm" type="button" data-action="edit-account" data-id="${esc(acc.id)}">${icon('edit', 14)}编辑</button>
          <span class="spacer"></span>
          <button class="btn btn-danger-soft btn-sm btn-icon" type="button" data-action="delete-account" data-id="${esc(acc.id)}" title="删除账户" aria-label="删除账户 ${esc(acc.name)}">${icon('trash', 15)}</button>
        </div>
      </div>`;
  }

  function renderCalendars() {
    const st = state.status;
    const cfg = state.config;
    const accounts = cfg.accounts || [];
    const calendars = st.calendars || [];
    const running = st.sync.running;
    const accById = Object.fromEntries(accounts.map((a) => [a.id, a]));

    const accountsHtml = accounts.length
      ? `<div class="account-grid">${accounts.map((a) => renderAccountCard(a, st)).join('')}</div>`
      : `<div class="card"><div class="empty"><div class="empty-icon">${icon('server', 23)}</div><div class="empty-title">还没有 CalDAV 账户</div><div class="empty-text">添加账户后即可配置需要同步的日历。支持标准 CalDAV 服务器（如 Radicale、Nextcloud、Baïkal、腾讯企业邮日历等）。</div><button class="btn btn-primary btn-sm" type="button" data-action="add-account">${icon('plus', 15)}添加第一个账户</button></div></div>`;

    const calRows = calendars.map((c) => {
      const acc = accById[c.account_id];
      const statusHtml = c.enabled && c.account_enabled
        ? (running ? syncBadge(c, { running: true }) : syncBadge(c))
        : '<span class="badge outline">未参与同步</span>';
      return `
        <tr>
          <td>
            <div class="flex"><span class="cal-swatch" style="margin-top:0;background:${esc(c.color)}"></span><div><div class="cell-main">${esc(c.name)} ${c.enabled ? '' : '<span class="badge outline">已停用</span>'}</div><div class="cell-sub">本地：<span class="mono" title="${esc(c.local_dir)}">${esc(trimText(c.local_dir, 34))}</span></div></div></div>
          </td>
          <td>${esc(c.account_name)}</td>
          <td><div class="mono truncate" style="max-width:240px" title="${esc(c.effective_url)}">${esc(c.effective_url)}</div></td>
          <td>${statusHtml}<div class="cell-sub" title="${esc(fmtDateTime(c.last_sync_at))}">${c.last_sync_at ? `${relativeTime(c.last_sync_at)}${c.duration_ms != null ? ` · ${formatDuration(c.duration_ms)}` : ''}` : '尚未同步'}</div>${c.last_error ? `<div class="error-text" style="max-width:360px">${esc(trimText(c.last_error, 220))}</div>` : ''}${c.parse_errors ? `<div class="warn-text">${c.parse_errors} 个文件解析失败</div>` : ''}</td>
          <td class="num">${c.event_count}</td>
          <td><div class="cell-actions"><button class="btn btn-ghost btn-sm btn-icon" type="button" data-action="edit-calendar" data-id="${esc(c.id)}" title="编辑日历" aria-label="编辑日历 ${esc(c.name)}">${icon('edit', 15)}</button><button class="btn btn-danger-soft btn-sm btn-icon" type="button" data-action="delete-calendar" data-id="${esc(c.id)}" title="删除日历" aria-label="删除日历 ${esc(c.name)}">${icon('trash', 15)}</button></div></td>
        </tr>`;
    }).join('');

    const calendarsHtml = calendars.length
      ? `<div class="card"><div class="table-wrap"><table class="table">
          <thead><tr><th>日历</th><th>所属账户</th><th>远端集合 URL</th><th>同步状态</th><th class="right">日程数</th><th></th></tr></thead>
          <tbody>${calRows}</tbody></table></div></div>`
      : `<div class="card"><div class="empty"><div class="empty-icon">${icon('calendar', 23)}</div><div class="empty-title">还没有配置日历</div><div class="empty-text">${accounts.length ? '为账户添加一个日历集合，填写远端 CalDAV 日历 URL 后即可开始同步。' : '请先添加 CalDAV 账户，再添加需要同步的日历。'}</div><button class="btn btn-primary btn-sm" type="button" data-action="add-calendar" ${accounts.length ? '' : 'disabled title="请先添加账户"'}>${icon('plus', 15)}添加日历</button></div></div>`;

    $('#view').innerHTML = `
      <div class="section-head">
        <div><h2>${icon('server', 18)}CalDAV 账户 <span class="count" style="font-size:12px;font-weight:600;color:var(--muted);background:var(--surface-3);padding:1px 7px;border-radius:999px">${accounts.length}</span></h2><p>凭据使用 Windows DPAPI（机器范围）加密保存，网页接口不会返回明文密码。</p></div>
        <div class="actions"><button class="btn btn-primary btn-sm" type="button" data-action="add-account">${icon('plus', 15)}添加账户</button></div>
      </div>
      ${accountsHtml}

      <div class="section-head">
        <div><h2>${icon('calendar', 18)}同步日历 <span class="count" style="font-size:12px;font-weight:600;color:var(--muted);background:var(--surface-3);padding:1px 7px;border-radius:999px">${calendars.length}</span></h2><p>每个日历作为一个独立的 vdirsyncer 同步对；远端变更以“远端优先”处理冲突。</p></div>
        <div class="actions"><button class="btn btn-secondary btn-sm" type="button" data-action="add-calendar" ${accounts.length ? '' : 'disabled title="请先添加账户"'}>${icon('plus', 15)}添加日历</button></div>
      </div>
      ${calendarsHtml}`;
  }

  function formError(form, message) {
    const box = form.querySelector('.form-error');
    if (!box) { toast(message, 'error'); return; }
    box.textContent = message;
    box.classList.add('show');
    box.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
  }
  function clearFormError(form) {
    const box = form.querySelector('.form-error');
    if (box) { box.classList.remove('show'); box.textContent = ''; }
  }
  async function withSubmitState(form, fn) {
    const btn = form.querySelector('button[type="submit"]');
    const old = btn ? btn.innerHTML : '';
    if (btn) { btn.disabled = true; btn.innerHTML = '<span class="spinner"></span>保存中…'; }
    try { return await fn(); }
    finally { if (btn) { btn.disabled = false; btn.innerHTML = old; } }
  }

  function openAccountModal(accountId) {
    const acc = accountId ? state.config.accounts.find((a) => a.id === accountId) : null;
    const editing = !!acc;
    openModal(`
      <div class="modal" role="dialog" aria-modal="true" aria-label="${editing ? '编辑账户' : '添加账户'}">
        <div class="modal-head">
          <div><h2>${editing ? '编辑 CalDAV 账户' : '添加 CalDAV 账户'}</h2><p>${editing ? '留空密码表示保持原有密码不变。' : '填写 CalDAV 服务地址与登录凭据，保存后可先测试连接。'}</p></div>
          <button class="modal-close" type="button" data-modal-close aria-label="关闭">${icon('x', 18)}</button>
        </div>
        <form id="account-form" novalidate>
          <div class="modal-body">
            <div class="form-error" role="alert"></div>
            <div class="form-grid">
              <div class="field wide"><label for="acc-name">账户名称 <span class="req">*</span></label><input class="input" id="acc-name" name="name" maxlength="80" required placeholder="例如：公司日历" value="${esc(acc ? acc.name : '')}" autocomplete="off"></div>
              <div class="field wide"><label for="acc-url">CalDAV 服务器地址 <span class="req">*</span></label><input class="input" id="acc-url" name="url" required placeholder="https://cal.example.com/dav/" value="${esc(acc ? acc.url : '')}" autocomplete="off" spellcheck="false"><span class="hint">填写 CalDAV 服务根地址或日历主目录（calendar-home）地址，例如 Nextcloud 的 <span class="inline-code">/remote.php/dav/</span> 或 Radicale 的服务器根地址。</span></div>
              <div class="field"><label for="acc-user">用户名</label><input class="input" id="acc-user" name="username" maxlength="200" placeholder="登录用户名" value="${esc(acc ? acc.username : '')}" autocomplete="off"></div>
              <div class="field"><label for="acc-pass">密码</label><input class="input" id="acc-pass" name="password" type="password" placeholder="${editing ? '留空则保持原密码' : '登录密码或应用专用密码'}" autocomplete="new-password"><span class="hint">${editing ? '仅在需要修改密码时填写。' : '将使用 DPAPI 加密后保存，不会出现在生成的 vdirsyncer 配置中；无需认证的服务器可留空。'}</span></div>
              <div class="field wide"><label for="acc-ca">自定义 CA 证书路径（可选）</label><input class="input" id="acc-ca" name="ca_cert" placeholder="例如：C:\\certs\\caldav-ca.pem" value="${esc(acc ? acc.ca_cert : '')}" autocomplete="off" spellcheck="false"><span class="hint">用于自签名或私有 CA 的 CalDAV 服务器；留空则使用系统信任库。相对路径以数据目录为基准。</span></div>
              <div class="field wide"><label class="check-line"><input type="checkbox" id="acc-enabled" ${!acc || acc.enabled ? 'checked' : ''}> 启用此账户（停用后其下日历不参与同步与备份）</label></div>
            </div>
            <div class="notice mt-12">${icon('shield', 16)}<span>密码在保存时由 Windows DPAPI 以机器范围加密，后台服务重启后仍可解密；若配置文件被复制到另一台计算机，需要重新填写密码。</span></div>
          </div>
          <div class="modal-foot">
            <button class="btn btn-secondary" type="button" data-modal-close>取消</button>
            <button class="btn btn-primary" type="submit">${editing ? '保存修改' : '添加账户'}</button>
          </div>
        </form>
      </div>`);
    const form = $('#account-form');
    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      clearFormError(form);
      const name = $('#acc-name').value.trim();
      const url = $('#acc-url').value.trim();
      const passwordRaw = $('#acc-pass').value;
      if (!name) return formError(form, '请填写账户名称');
      if (!/^https?:\/\/[^\s]+$/i.test(url)) return formError(form, '服务器地址必须以 http:// 或 https:// 开头');
      const payload = {
        name, url,
        username: $('#acc-user').value.trim(),
        password: editing ? (passwordRaw === '' ? null : passwordRaw) : passwordRaw,
        ca_cert: $('#acc-ca').value.trim(),
        enabled: $('#acc-enabled').checked
      };
      await withSubmitState(form, async () => {
        try {
          if (editing) await api(`/api/accounts/${encodeURIComponent(accountId)}`, { method: 'PUT', body: payload });
          else await api('/api/accounts', { method: 'POST', body: payload });
          closeModal();
          toast(editing ? '账户已更新' : '账户已添加', 'success');
          await reloadCore();
          if (state.route === 'calendars') renderCalendars(); else await refreshCurrentRoute();
        } catch (err) { formError(form, err.message); }
      });
    });
    setTimeout(() => $('#acc-name')?.focus(), 30);
  }

  function openCalendarModal(calendarId) {
    const accounts = state.config.accounts || [];
    if (!accounts.length) { toast('请先添加一个 CalDAV 账户', 'warning'); return; }
    const cal = calendarId ? (state.config.calendars.find((c) => c.id === calendarId) || null) : null;
    const editing = !!cal;
    // Restore a draft after the user backed out of the "empty URL" confirmation.
    const draft = state.calDraft && (state.calDraft.calendarId || null) === (calendarId || null) ? state.calDraft : null;
    state.calDraft = null;
    const color = draft ? draft.color : cal ? cal.color : COLOR_PRESETS[0];
    const defaultAccount = draft ? draft.accountId : cal ? cal.account_id : accounts[0].id;
    openModal(`
      <div class="modal wide" role="dialog" aria-modal="true" aria-label="${editing ? '编辑日历' : '添加日历'}">
        <div class="modal-head">
          <div><h2>${editing ? '编辑日历' : '添加同步日历'}</h2><p>每个日历对应一个 CalDAV 集合 URL 和一个本地同步目录。</p></div>
          <button class="modal-close" type="button" data-modal-close aria-label="关闭">${icon('x', 18)}</button>
        </div>
        <form id="calendar-form" novalidate>
          <div class="modal-body">
            <div class="form-error" role="alert"></div>
            <div class="form-grid">
              <div class="field"><label for="cal-account">所属账户 <span class="req">*</span></label><select class="input" id="cal-account" name="account_id">${accounts.map((a) => `<option value="${esc(a.id)}" ${a.id === defaultAccount ? 'selected' : ''}>${esc(a.name)}${a.enabled ? '' : '（已停用）'}</option>`).join('')}</select></div>
              <div class="field"><label for="cal-name">日历名称 <span class="req">*</span></label><input class="input" id="cal-name" name="name" maxlength="80" required placeholder="例如：工作日程" value="${esc(draft ? draft.name : cal ? cal.name : '')}" autocomplete="off"></div>
              <div class="field wide"><label for="cal-url">远端日历集合 URL（可选）</label><input class="input" id="cal-url" name="remote_url" placeholder="https://cal.example.com/dav/calendars/user/work/" value="${esc(draft ? draft.remoteUrl : cal ? cal.remote_url : '')}" autocomplete="off" spellcheck="false"><span class="hint">指向具体日历集合（通常以 <span class="inline-code">/</span> 结尾）。留空则直接使用账户地址——仅当账户地址本身就是某个日历集合时适用。</span></div>
              <div class="field wide">
                <div class="remote-box">
                  <div class="remote-box-head"><span>不知道集合 URL？可从账户读取远端日历列表后点选</span><button class="btn btn-secondary btn-sm" type="button" id="cal-discover">${icon('wifi', 14)}读取远端日历</button></div>
                  <div id="cal-remote-list" class="remote-list"><span class="hint">点击“读取远端日历”向 CalDAV 服务器查询可用的日历集合。</span></div>
                </div>
              </div>
              <div class="field"><span class="field-label">日历颜色</span><div class="color-row"><input type="color" class="color-picker" id="cal-color-picker" value="${esc(color)}" aria-label="选择日历颜色"><div class="swatches" id="cal-swatches">${COLOR_PRESETS.map((c) => `<button class="swatch ${c.toLowerCase() === color.toLowerCase() ? 'selected' : ''}" type="button" style="background:${c}" data-color="${c}" aria-label="颜色 ${c}"></button>`).join('')}</div></div></div>
              <div class="field"><span class="field-label">本地同步目录</span><div class="input-group"><input class="input mono" value="${esc(editing ? cal.local_dir : '保存后自动生成')}" disabled><span class="input-suffix">自动</span></div><span class="hint">位于本地同步目录下，以日历 ID 命名。</span></div>
              <div class="field wide"><label class="check-line"><input type="checkbox" id="cal-enabled" ${draft ? (draft.enabled ? 'checked' : '') : (!cal || cal.enabled ? 'checked' : '')}> 启用此日历（参与自动同步与定时备份）</label></div>
            </div>
          </div>
          <div class="modal-foot">
            <button class="btn btn-secondary" type="button" data-modal-close>取消</button>
            <button class="btn btn-primary" type="submit">${editing ? '保存修改' : '添加日历'}</button>
          </div>
        </form>
      </div>`);
    const form = $('#calendar-form');
    const nameInput = $('#cal-name');
    const urlInput = $('#cal-url');
    const picker = $('#cal-color-picker');
    function selectColor(c) {
      picker.value = c;
      $$('#cal-swatches .swatch').forEach((b) => b.classList.toggle('selected', b.dataset.color.toLowerCase() === c.toLowerCase()));
    }
    $$('#cal-swatches .swatch').forEach((btn) => btn.addEventListener('click', () => selectColor(btn.dataset.color)));
    picker.addEventListener('input', () => selectColor(picker.value));
    const listBox = $('#cal-remote-list');
    $('#cal-discover').addEventListener('click', async () => {
      const accountId = $('#cal-account').value;
      const btn = $('#cal-discover');
      btn.disabled = true; btn.innerHTML = '<span class="spinner"></span>读取中…';
      listBox.innerHTML = '<span class="hint">正在向 CalDAV 服务器查询日历集合…</span>';
      try {
        const data = await api(`/api/accounts/${encodeURIComponent(accountId)}/calendars`);
        if (!data.items.length) {
          listBox.innerHTML = '<span class="hint">服务器未返回日历集合，请手动填写上方 URL。</span>';
        } else {
          listBox.innerHTML = data.items.map((c, i) => `<button class="remote-item" type="button" data-idx="${i}"><span class="remote-color" style="background:${esc(c.color || '#94a3b8')}"></span><span style="flex:1;min-width:0"><span class="remote-name">${esc(c.name)}</span><br><span class="remote-url">${esc(c.url)}</span></span>${icon('chevronRight', 14)}</button>`).join('');
          $$('.remote-item', listBox).forEach((item) => item.addEventListener('click', () => {
            const c = data.items[Number(item.dataset.idx)];
            nameInput.value = c.name;
            urlInput.value = c.url;
            if (c.color) selectColor(c.color);
            toast(`已选择远端日历：${c.name}`, 'success');
          }));
        }
      } catch (err) {
        listBox.innerHTML = `<span class="hint" style="color:var(--danger)">${esc(err.message)}</span>`;
      } finally { btn.disabled = false; btn.innerHTML = `${icon('wifi', 14)}读取远端日历`; }
    });
    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      clearFormError(form);
      const name = nameInput.value.trim();
      const remoteUrl = urlInput.value.trim();
      if (!name) return formError(form, '请填写日历名称');
      if (remoteUrl && !/^https?:\/\/[^\s]+$/i.test(remoteUrl)) return formError(form, '远端日历 URL 必须以 http:// 或 https:// 开头');
      if (!remoteUrl) {
        // Leaving the collection URL blank makes vdirsyncer sync against the
        // account root, which is usually not a calendar and yields no events.
        // Require an explicit confirmation instead of failing silently later.
        const account = accounts.find((a) => a.id === $('#cal-account').value);
        const confirmed = await confirmDialog({
          title: '未填写远端日历集合 URL',
          message: `将直接使用账户地址 <span class="inline-code">${esc(account ? account.url : '')}</span> 作为同步地址。<br><br>除非该地址本身就是某个日历集合，否则同步将读不到任何日程。建议先点击“读取远端日历”并选择具体日历。<br><br>仍要使用账户地址保存吗？`,
          confirmText: '仍然保存', cancelText: '返回修改', danger: true,
        });
        if (!confirmed) {
          state.calDraft = { calendarId, accountId: $('#cal-account').value, name, remoteUrl, color: picker.value.toLowerCase(), enabled: $('#cal-enabled').checked };
          openCalendarModal(calendarId);
          return;
        }
      }
      const payload = { account_id: $('#cal-account').value, name, remote_url: remoteUrl, color: picker.value.toLowerCase(), enabled: $('#cal-enabled').checked };
      await withSubmitState(form, async () => {
        try {
          if (editing) await api(`/api/calendars/${encodeURIComponent(calendarId)}`, { method: 'PUT', body: payload });
          else await api('/api/calendars', { method: 'POST', body: payload });
          closeModal();
          toast(editing ? '日历已更新' : '日历已添加，将在下次同步时拉取日程', 'success');
          await reloadCore();
          if (state.route === 'calendars') renderCalendars(); else await refreshCurrentRoute();
        } catch (err) { formError(form, err.message); }
      });
    });
    setTimeout(() => nameInput.focus(), 30);
  }

  // ----------------------------------------------------------------- events
  function dateKey(d) {
    return `${d.getFullYear()}-${pad2(d.getMonth() + 1)}-${pad2(d.getDate())}`;
  }
  function todayKey() { return dateKey(new Date()); }
  function parseKey(key) {
    const [y, m, d] = String(key || '').split('-').map(Number);
    return new Date(y || 1970, (m || 1) - 1, d || 1);
  }
  function weekdayOfKey(key) {
    return WEEKDAYS[(parseKey(key).getDay() + 6) % 7];
  }
  function monthCells(year, month) {
    const first = new Date(year, month, 1);
    const lead = (first.getDay() + 6) % 7; // Monday-first grid
    const daysInMonth = new Date(year, month + 1, 0).getDate();
    const rows = Math.ceil((lead + daysInMonth) / 7);
    const cells = [];
    for (let i = 0; i < rows * 7; i++) {
      const d = new Date(year, month, 1 - lead + i);
      cells.push({ key: dateKey(d), day: d.getDate(), inMonth: d.getFullYear() === year && d.getMonth() === month });
    }
    return cells;
  }
  function eventsQueryParams(ev) {
    const params = new URLSearchParams();
    if (ev.calendar_id) params.set('calendar_id', ev.calendar_id);
    if (ev.q) params.set('q', ev.q);
    if (ev.recurring !== '') params.set('recurring', ev.recurring);
    return params;
  }

  async function loadEventsData() {
    const ev = state.page.events;
    if (ev.view === 'calendar') return loadEventsCalendarData(ev);
    const params = eventsQueryParams(ev);
    params.set('limit', String(ev.limit));
    params.set('offset', String(ev.offset));
    params.set('order', 'desc');
    const [st, cfg, data] = await Promise.all([api('/api/status'), api('/api/config'), api(`/api/events?${params.toString()}`)]);
    state.status = st; state.config = cfg;
    ev.items = data.items || [];
    ev.total = data.total || 0;
  }

  function pickDefaultDay(year, month, counts) {
    const prefix = `${year}-${pad2(month + 1)}-`;
    const today = todayKey();
    // Default cursor always rests on today whenever the shown month contains it.
    if (today.startsWith(prefix)) return today;
    let latest = '';
    Object.keys(counts).forEach((k) => {
      if (k.startsWith(prefix) && counts[k] > 0 && k > latest) latest = k;
    });
    if (latest) return latest;
    return `${prefix}01`;
  }

  // Put keyboard focus on the selected (default: today's) heatmap cell so the
  // cursor rests there when the page opens and after explicit day navigation.
  function focusSelectedDay() {
    if (state.page.events.view !== 'calendar') return;
    const el = document.querySelector('.heat-cell.selected') || document.querySelector('.heat-cell.today');
    if (el && typeof el.focus === 'function') el.focus({ preventScroll: true });
  }

  async function loadEventsCalendarData(ev, opts = {}) {
    const cells = monthCells(ev.cal_year, ev.cal_month);
    const dayParams = eventsQueryParams(ev);
    dayParams.set('start', cells[0].key);
    dayParams.set('end', cells[cells.length - 1].key);
    const [st, cfg, days] = await Promise.all([
      api('/api/status'), api('/api/config'), api(`/api/events/days?${dayParams.toString()}`)
    ]);
    state.status = st; state.config = cfg;
    const counts = {};
    (days.items || []).forEach((x) => { counts[x.date] = x.count; });
    ev.day_counts = counts;
    if (opts.autoPick || !ev.selected_date) ev.selected_date = pickDefaultDay(ev.cal_year, ev.cal_month, counts);
    ev.day_items = [];
    ev.day_total = 0;
    const p = eventsQueryParams(ev);
    p.set('date', ev.selected_date);
    p.set('order', 'asc');
    p.set('limit', '200');
    const data = await api(`/api/events?${p.toString()}`);
    ev.day_items = data.items || [];
    ev.day_total = data.total || 0;
  }

  function renderEventsShell() {
    const ev = state.page.events;
    const cals = state.config.calendars || [];
    $('#view').innerHTML = `
      <div class="toolbar">
        <div class="search-box">${icon('search', 16)}<input id="event-search" type="search" placeholder="搜索主题、描述、参与者、地点、附件名…" value="${esc(ev.q)}" autocomplete="off"></div>
        <select class="input" id="event-calendar" aria-label="按日历筛选"><option value="">全部日历</option>${cals.map((c) => `<option value="${esc(c.id)}" ${ev.calendar_id === c.id ? 'selected' : ''}>${esc(c.name)}</option>`).join('')}</select>
        <select class="input" id="event-recurring" aria-label="按重复性筛选"><option value="" ${ev.recurring === '' ? 'selected' : ''}>全部类型</option><option value="true" ${ev.recurring === 'true' ? 'selected' : ''}>仅重复日程</option><option value="false" ${ev.recurring === 'false' ? 'selected' : ''}>仅单次日程</option></select>
        <div class="segmented view-switch" role="group" aria-label="视图切换">
          <button type="button" class="${ev.view === 'list' ? 'active' : ''}" data-action="events-view" data-view="list" aria-pressed="${ev.view === 'list'}">${icon('list', 14)}列表</button>
          <button type="button" class="${ev.view === 'calendar' ? 'active' : ''}" data-action="events-view" data-view="calendar" aria-pressed="${ev.view === 'calendar'}">${icon('calendar', 14)}日历</button>
        </div>
        <span class="spacer"></span>
        <button class="btn btn-secondary btn-sm" type="button" data-action="events-refresh">${icon('refresh', 14)}刷新</button>
      </div>
      <div id="events-body"></div>`;
    let timer = null;
    $('#event-search').addEventListener('input', (e) => {
      ev.q = e.target.value.trim();
      clearTimeout(timer);
      timer = setTimeout(async () => { ev.offset = 0; await reloadEvents(); }, 320);
    });
    $('#event-calendar').addEventListener('change', async (e) => { ev.calendar_id = e.target.value; ev.offset = 0; await reloadEvents(); });
    $('#event-recurring').addEventListener('change', async (e) => { ev.recurring = e.target.value; ev.offset = 0; await reloadEvents(); });
  }
  async function reloadEvents() {
    try { await loadEventsData(); renderEventsBody(); }
    catch (err) { toast(err.message, 'error'); }
  }
  function renderEventsBody() {
    if (state.page.events.view === 'calendar') renderEventsCalendar();
    else renderEventsList();
  }

  async function switchEventsView(view) {
    const ev = state.page.events;
    if ((view !== 'list' && view !== 'calendar') || ev.view === view) return;
    ev.view = view;
    $$('.view-switch button').forEach((b) => {
      const active = b.dataset.view === view;
      b.classList.toggle('active', active);
      b.setAttribute('aria-pressed', String(active));
    });
    try {
      if (view === 'list') ev.offset = 0;
      await loadEventsData();
      renderEventsBody();
      focusSelectedDay();
    } catch (err) { toast(err.message, 'error'); }
  }

  async function shiftEventsMonth(delta) {
    const ev = state.page.events;
    let m = ev.cal_month + delta;
    const y = ev.cal_year + Math.floor(m / 12);
    m = ((m % 12) + 12) % 12;
    ev.cal_year = y; ev.cal_month = m;
    ev.selected_date = '';
    try { await loadEventsData(); renderEventsBody(); focusSelectedDay(); } catch (err) { toast(err.message, 'error'); }
  }

  async function gotoEventsToday() {
    const ev = state.page.events;
    const now = new Date();
    ev.cal_year = now.getFullYear(); ev.cal_month = now.getMonth();
    ev.selected_date = todayKey();
    try { await loadEventsData(); renderEventsBody(); focusSelectedDay(); } catch (err) { toast(err.message, 'error'); }
  }

  async function selectEventsDay(date) {
    const ev = state.page.events;
    if (!date) return;
    const d = parseKey(date);
    ev.cal_year = d.getFullYear(); ev.cal_month = d.getMonth();
    ev.selected_date = date;
    try { await loadEventsData(); renderEventsBody(); focusSelectedDay(); } catch (err) { toast(err.message, 'error'); }
  }

  function chipsHtml(items, cls = '') {
    if (!items || !items.length) return '<span class="faint">—</span>';
    return `<div class="chips">${items.map((x) => `<span class="chip ${cls}">${x}</span>`).join('')}</div>`;
  }

  function renderEventCard(e) {
    const open = state.expandedEvents.has(e.event_id);
    const organizer = e.organizer ? e.organizer.display || e.organizer.name || e.organizer.email : '';
    const attendeesHtml = (e.attendees || []).length
      ? chipsHtml(e.attendees.map((a) => {
          const label = a.name || a.email || '未知参与者';
          const bits = [];
          if (a.name && a.email) bits.push(a.email);
          if (a.status) bits.push(a.status);
          if (a.role) bits.push(a.role);
          return `${esc(label)}${bits.length ? ` <span class="chip-sub">${esc(bits.join(' · '))}</span>` : ''}`;
        }))
      : '<span class="faint">—</span>';
    const attachmentsHtml = (e.attachments || []).length
      ? `<div class="chips">${e.attachments.map((name) => `<span class="chip file">${icon('paperclip', 12)}${esc(name)}</span>`).join('')}</div>`
      : '<span class="faint">—</span>';
    const checkinText = e.checkin_required === true ? '需要签到' : e.checkin_required === false ? '无需签到' : null;
    const checkinHtml = checkinText ? `<span class="badge ${e.checkin_required ? 'warn' : 'outline'}">${esc(checkinText)}</span>` : '<span class="faint">—</span>';
    const recurrenceBits = [];
    if (e.recurrence_rule) recurrenceBits.push(e.recurrence_rule);
    if (e.recurrence_id) recurrenceBits.push(`覆盖实例 RECURRENCE-ID：${e.recurrence_id}`);
    if (e.is_recurring && !recurrenceBits.length) recurrenceBits.push('重复日程（RDATE）');
    const badges = [];
    if (e.is_recurring) badges.push(`<span class="badge purple">${icon('refresh', 11)}重复</span>`);
    if (e.checkin_required === true) badges.push('<span class="badge warn">需签到</span>');
    if (e.checkin_required === false) badges.push('<span class="badge outline">无需签到</span>');
    if ((e.attendees || []).length) badges.push(`<span class="badge outline">${icon('users', 11)} ${e.attendees.length}</span>`);
    if ((e.attachments || []).length) badges.push(`<span class="badge info">${icon('paperclip', 11)} ${e.attachments.length}</span>`);
    return `
      <div class="event-card ${open ? 'open' : ''}" data-event-id="${esc(e.event_id)}">
        <div class="event-summary-row" role="button" tabindex="0" aria-expanded="${open}" data-action="toggle-event" data-id="${esc(e.event_id)}">
          <span class="event-color" style="background:${esc(e.calendar_color)}"></span>
          <div class="event-main">
            <div class="event-title">${e.summary ? esc(e.summary) : '<span class="faint">（无主题）</span>'}</div>
            <div class="event-meta">
              <span>${icon('clock', 12)} ${esc(eventTimeRange(e.start, e.end))}</span>
              <span class="dot-sep"></span>
              <span><span class="mini-dot" style="display:inline-block;width:6px;height:6px;border-radius:2px;background:${esc(e.calendar_color)};margin-right:4px"></span>${esc(e.calendar_name)}</span>
              ${organizer ? `<span class="dot-sep"></span><span class="truncate" style="max-width:240px">${esc(organizer)}</span>` : ''}
            </div>
          </div>
          <div class="event-badges">${badges.join('')}</div>
          <span class="event-chevron">${icon('chevronDown', 17)}</span>
        </div>
        ${open ? `
        <div class="event-detail">
          <div class="detail-grid">
            <div class="detail-item"><div class="detail-label">日程主题</div><div class="detail-value">${dash(e.summary)}</div></div>
            <div class="detail-item"><div class="detail-label">时间</div><div class="detail-value">${esc(eventTimeRange(e.start, e.end))}</div></div>
            <div class="detail-item"><div class="detail-label">组织者</div><div class="detail-value">${dash(organizer)}</div></div>
            <div class="detail-item"><div class="detail-label">会议室</div><div class="detail-value">${e.meeting_room ? `<span class="chip room">${icon('mapPin', 12)}${esc(e.meeting_room)}</span>` : '<span class="faint">—</span>'}</div></div>
            <div class="detail-item"><div class="detail-label">地点</div><div class="detail-value">${dash(e.location)}</div></div>
            <div class="detail-item"><div class="detail-label">签到要求 / 签到时间</div><div class="detail-value"><div class="flex flex-wrap">${checkinHtml}<span>${e.checkin_time ? esc(fmtDateTime(e.checkin_time)) : '<span class="faint">签到时间：—</span>'}</span></div></div></div>
            <div class="detail-item wide"><div class="detail-label">参与者（${(e.attendees || []).length}）</div><div class="detail-value">${attendeesHtml}</div></div>
            <div class="detail-item wide"><div class="detail-label">重复性</div><div class="detail-value">${e.is_recurring ? `<span class="badge purple">重复日程</span> ${recurrenceBits.length ? `<span class="mono" style="font-size:12px">${esc(recurrenceBits.join(' ｜ '))}</span>` : ''}` : '单次日程（非重复）'}</div></div>
            <div class="detail-item wide"><div class="detail-label">附件（仅记录文件名，共 ${(e.attachments || []).length} 个，不保存附件内容）</div><div class="detail-value">${attachmentsHtml}</div></div>
            <div class="detail-item wide"><div class="detail-label">描述</div><div class="detail-value">${e.description ? `<pre class="desc-pre">${esc(e.description)}</pre>` : '<span class="faint">—</span>'}</div></div>
            <div class="detail-item wide"><div class="detail-label">来源标识</div><div class="detail-value mono faint" style="font-size:11.5px">UID: ${esc(e.uid || '—')}${e.recurrence_id ? ` · RECURRENCE-ID: ${esc(e.recurrence_id)}` : ''} · 文件: ${esc(e.source_file || '—')}</div></div>
          </div>
        </div>` : ''}
      </div>`;
  }

  function heatLevel(count, max) {
    if (!count) return 0;
    if (max <= 0) return 1;
    return Math.max(1, Math.min(4, Math.ceil((count / max) * 4)));
  }

  function eventsEmptyHtml(scope) {
    const ev = state.page.events;
    const hasFilter = ev.q || ev.calendar_id || ev.recurring !== '';
    if (scope === 'day') {
      return `<div class="empty day-empty"><div class="empty-icon">${icon('calendar', 22)}</div><div class="empty-title">${hasFilter ? '这一天没有符合条件的日程' : '这一天没有日程'}</div><div class="empty-text">${hasFilter ? '当前筛选条件下该日期没有匹配结果，可调整关键词或筛选条件。' : '点击日历中颜色较深的日期查看当天日程，或切换到“列表”查看全部日程。'}</div></div>`;
    }
    return `<div class="empty"><div class="empty-icon">${icon('search', 22)}</div><div class="empty-title">${hasFilter ? '没有符合条件的日程' : '还没有日程数据'}</div><div class="empty-text">${hasFilter ? '尝试更换关键词或筛选条件。' : '完成一次同步后，已同步的日程会显示在这里。'}</div>${hasFilter ? '<button class="btn btn-secondary btn-sm" type="button" data-action="events-reset">清除筛选</button>' : `<a class="btn btn-primary btn-sm" href="#/calendars">${icon('plus', 14)}去配置日历</a>`}</div>`;
  }

  function renderEventsList() {
    const ev = state.page.events;
    const body = $('#events-body');
    if (!body) return;
    if (!ev.items.length) {
      body.innerHTML = `<div class="card"><div class="card-body flush">${eventsEmptyHtml('list')}</div></div>`;
      return;
    }
    const from = ev.offset + 1;
    const to = Math.min(ev.offset + ev.items.length, ev.total);
    const hasPrev = ev.offset > 0;
    const hasNext = ev.offset + ev.limit < ev.total;
    const pager = `<div class="pagination"><span>共 ${ev.total} 条日程 · 按日期倒序排列 · 当前显示第 ${from}–${to} 条</span><div class="pages"><button class="btn btn-secondary btn-sm" type="button" data-action="events-prev" ${hasPrev ? '' : 'disabled'}>${icon('chevronLeft', 14)}上一页</button><button class="btn btn-secondary btn-sm" type="button" data-action="events-next" ${hasNext ? '' : 'disabled'}>下一页${icon('chevronRight', 14)}</button></div></div>`;
    body.innerHTML = `<div class="card"><div class="card-body flush" id="events-list">${ev.items.map(renderEventCard).join('')}</div></div>${pager}`;
  }

  function renderEventsCalendar() {
    const ev = state.page.events;
    const body = $('#events-body');
    if (!body) return;
    const cells = monthCells(ev.cal_year, ev.cal_month);
    const counts = ev.day_counts || {};
    const monthPrefix = `${ev.cal_year}-${pad2(ev.cal_month + 1)}-`;
    let monthTotal = 0;
    let monthMax = 0;
    let activeDays = 0;
    cells.forEach((c) => {
      if (!c.inMonth) return;
      const n = counts[c.key] || 0;
      if (n > 0) { activeDays += 1; monthTotal += n; if (n > monthMax) monthMax = n; }
    });
    const today = todayKey();
    const cellHtml = cells.map((c) => {
      const n = counts[c.key] || 0;
      const level = heatLevel(n, monthMax);
      const cls = ['heat-cell', `lvl-${level}`];
      if (!c.inMonth) cls.push('out');
      if (c.key === ev.selected_date) cls.push('selected');
      if (c.key === today) cls.push('today');
      return `<button type="button" class="${cls.join(' ')}" data-action="events-day" data-date="${c.key}" aria-pressed="${c.key === ev.selected_date}" aria-label="${c.key}，${n} 条日程" title="${c.key} · ${n} 条日程"><span class="heat-day">${c.day}</span>${n ? `<span class="heat-count">${n}</span>` : ''}</button>`;
    }).join('');
    const legend = [1, 2, 3, 4].map((i) => `<i class="heat-sw lvl-${i}"></i>`).join('');

    const sel = ev.selected_date;
    const selDate = parseKey(sel);
    const dayTitle = `${selDate.getFullYear()}年${selDate.getMonth() + 1}月${selDate.getDate()}日 ${weekdayOfKey(sel)}`;
    const dayList = ev.day_items.length
      ? `<div class="card"><div class="card-body flush" id="events-day-list">${ev.day_items.map(renderEventCard).join('')}</div></div>${ev.day_total > ev.day_items.length ? `<div class="pagination"><span>当天共 ${ev.day_total} 条日程，仅显示前 ${ev.day_items.length} 条。</span></div>` : ''}`
      : `<div class="card"><div class="card-body flush">${eventsEmptyHtml('day')}</div></div>`;

    body.innerHTML = `
      <div class="card heat-card">
        <div class="heat-head">
          <div class="heat-nav">
            <button class="btn btn-secondary btn-sm btn-icon" type="button" data-action="events-month-prev" aria-label="上个月" title="上个月">${icon('chevronLeft', 15)}</button>
            <h3 class="heat-month">${ev.cal_year}年${ev.cal_month + 1}月</h3>
            <button class="btn btn-secondary btn-sm btn-icon" type="button" data-action="events-month-next" aria-label="下个月" title="下个月">${icon('chevronRight', 15)}</button>
            <button class="btn btn-ghost btn-sm" type="button" data-action="events-today">回到今天</button>
          </div>
          <div class="heat-legend" aria-label="颜色越深表示当天日程越多"><span>日程较少</span>${legend}<span>日程较多</span></div>
        </div>
        <div class="heat-weekdays" aria-hidden="true">${WEEKDAYS.map((w) => `<span>${w}</span>`).join('')}</div>
        <div class="heat-grid" role="group" aria-label="${ev.cal_year}年${ev.cal_month + 1}月日程热力日历">${cellHtml}</div>
        <div class="heat-foot">${icon('info', 14)}<span>本月共 <strong>${monthTotal}</strong> 条日程，分布在 <strong>${activeDays}</strong> 天，单日最多 <strong>${monthMax}</strong> 条。颜色越深表示当天日程越多；点击任意一天在下方查看当天日程。</span></div>
      </div>
      <div class="section-head" style="margin-top:20px">
        <div><h2>${icon('clock', 18)}${esc(dayTitle)}</h2><p>当天日程按时间先后排列${ev.day_total ? `，共 ${ev.day_total} 条` : ''}；点击日程可展开完整字段。</p></div>
      </div>
      <div id="events-day-panel">${dayList}</div>`;
  }

  // ---------------------------------------------------------------- backups
  async function loadBackups() {
    const [st, cfg, data] = await Promise.all([api('/api/status'), api('/api/config'), api('/api/backups')]);
    state.status = st; state.config = cfg;
    state.page.backups.items = data.items || [];
  }

  function renderBackups() {
    const st = state.status;
    const items = state.page.backups.items || [];
    const totalSize = items.reduce((s, b) => s + (b.size_bytes || 0), 0);
    const busy = st.sync.running || st.backup.running;
    const rows = items.map((b) => `
      <tr>
        <td><div class="flex"><span class="stat-icon amber" style="width:32px;height:32px;border-radius:9px">${icon('fileText', 16)}</span><div style="min-width:0"><div class="cell-main mono" style="font-size:12px">${esc(b.filename)}</div><div class="cell-sub">${b.trigger_label || esc(b.trigger)}备份${b.duration_ms != null ? ` · 耗时 ${esc(formatDuration(b.duration_ms))}` : ''}</div></div></div></td>
        <td class="nowrap"><div>${esc(fmtDateTime(b.created_at))}</div><div class="cell-sub">${esc(relativeTime(b.created_at))}</div></td>
        <td><div class="kv-inline"><span>${b.calendar_count} 个日历</span><span class="dot-sep"></span><span>${b.event_count} 条日程</span></div><div class="cell-sub">重复 ${b.recurring_count} 条 · 附件名 ${b.attachment_count} 个</div></td>
        <td class="num nowrap">${esc(formatBytes(b.size_bytes))}</td>
        <td><div class="flex gap-6"><span class="mono faint" title="SHA-256: ${esc(b.sha256 || '')}">${esc((b.sha256 || '').slice(0, 12))}…</span><button class="btn btn-ghost btn-sm btn-icon" type="button" data-action="copy-sha" data-sha="${esc(b.sha256 || '')}" title="复制完整 SHA-256" aria-label="复制 SHA-256">${icon('copy', 13)}</button></div></td>
        <td><div class="cell-actions"><a class="btn btn-secondary btn-sm" href="/api/backups/${b.id}/download" title="下载 JSON 备份">${icon('download', 14)}下载</a><button class="btn btn-danger-soft btn-sm btn-icon" type="button" data-action="delete-backup" data-id="${b.id}" title="删除此备份" aria-label="删除备份 ${esc(b.filename)}">${icon('trash', 14)}</button></div></td>
      </tr>`).join('');

    const content = items.length
      ? `<div class="table-wrap"><table class="table">
          <thead><tr><th>备份文件</th><th>生成时间</th><th>内容</th><th class="right">大小</th><th>SHA-256</th><th></th></tr></thead>
          <tbody>${rows}</tbody></table></div>`
      : `<div class="empty"><div class="empty-icon">${icon('backup', 23)}</div><div class="empty-title">还没有备份文件</div><div class="empty-text">点击“立即备份”生成第一份 JSON 备份，之后会按设定的备份频率自动执行并按保留策略清理。</div><button class="btn btn-primary btn-sm" type="button" data-action="backup-now" ${busy || enabledCalendarCount(st) === 0 ? 'disabled' : ''}>${icon('download', 15)}立即备份</button></div>`;

    $('#view').innerHTML = `
      <div class="stat-grid" style="margin-top:0">
        <div class="card stat-card"><div class="stat-icon amber">${icon('backup', 19)}</div><div><div class="stat-value">${items.length}</div><div class="stat-label">备份文件</div><div class="stat-hint">最近：${st.backup.last_backup_at ? esc(relativeTime(st.backup.last_backup_at)) : '尚未备份'}</div></div></div>
        <div class="card stat-card"><div class="stat-icon">${icon('database', 19)}</div><div><div class="stat-value" style="font-size:20px">${esc(formatBytes(totalSize))}</div><div class="stat-label">占用空间</div><div class="stat-hint">JSON 为 UTF-8 明文，可读可校验</div></div></div>
        <div class="card stat-card"><div class="stat-icon blue">${icon('clock', 19)}</div><div><div class="stat-value" style="font-size:18px">${esc(scheduleSummary(st.backup.schedule))}</div><div class="stat-label">自动备份频率${st.backup.schedule.enabled ? '' : '（已关闭）'}</div><div class="stat-hint">下次：${esc(nextRunText(st.backup.next_backup_at, st.backup.running))}</div></div></div>
        <div class="card stat-card"><div class="stat-icon purple">${icon('shield', 19)}</div><div><div class="stat-value" style="font-size:18px">保留 ${st.backup.retention.keep_last} 份</div><div class="stat-label">保留策略</div><div class="stat-hint">${st.backup.retention.max_age_days > 0 ? `且不超过 ${st.backup.retention.max_age_days} 天` : '不按天数过期'}</div></div></div>
      </div>
      <div class="section-head" style="margin-top:22px">
        <div><h2>${icon('backup', 18)}备份归档</h2><p>备份包含日历、账户与日程结构化字段；附件仅保存文件名。每次备份写入后立即应用保留策略。</p></div>
        <div class="actions"><button class="btn btn-secondary btn-sm" type="button" data-action="refresh-route">${icon('refresh', 14)}刷新</button><button class="btn btn-primary btn-sm" type="button" data-action="backup-now" ${busy || enabledCalendarCount(st) === 0 ? 'disabled' : ''}>${st.backup.running ? '<span class="spinner"></span>备份中…' : `${icon('download', 15)}立即备份`}</button></div>
      </div>
      <div class="notice" style="margin-bottom:14px">${icon('info', 16)}<span><strong>为什么选择 JSON：</strong>日程包含多参与者、多附件名等嵌套/重复字段，以及明确的空值；JSON 原生支持数组、对象、<span class="inline-code">null</span> 与 UTF-8，避免 CSV 对列表字段的二次转义与列结构丢失。备份中的附件只记录文件名称，不包含附件内容。</span></div>
      <div class="card">${content}</div>`;
  }

  // ------------------------------------------------------------------- logs
  async function loadLogsData({ append = false } = {}) {
    const lg = state.page.logs;
    const params = new URLSearchParams();
    if (lg.level) params.set('level', lg.level);
    if (lg.source) params.set('source', lg.source);
    if (lg.q) params.set('q', lg.q);
    params.set('limit', String(lg.limit));
    params.set('offset', String(append ? lg.items.length : 0));
    const [st, data] = await Promise.all([api('/api/status'), api(`/api/logs?${params.toString()}`)]);
    state.status = st;
    if (append) {
      const seen = new Set(lg.items.map((x) => x.id));
      lg.items = lg.items.concat((data.items || []).filter((x) => !seen.has(x.id)));
    } else {
      lg.items = data.items || [];
    }
    lg.total = data.total || 0;
  }

  function renderLogsShell() {
    const lg = state.page.logs;
    const sources = [['', '全部来源'], ['sync', '同步'], ['backup', '备份'], ['caldav', 'CalDAV'], ['config', '配置'], ['system', '系统'], ['index', '索引'], ['scheduler', '调度'], ['api', '接口']];
    $('#view').innerHTML = `
      <div class="toolbar">
        <div class="search-box">${icon('search', 16)}<input id="log-search" type="search" placeholder="搜索日志消息或详情…" value="${esc(lg.q)}" autocomplete="off"></div>
        <select class="input" id="log-level" aria-label="按级别筛选"><option value="">全部级别</option>${['INFO', 'WARNING', 'ERROR', 'DEBUG'].map((l) => `<option value="${l}" ${lg.level === l ? 'selected' : ''}>${l}</option>`).join('')}</select>
        <select class="input" id="log-source" aria-label="按来源筛选">${sources.map(([v, label]) => `<option value="${v}" ${lg.source === v ? 'selected' : ''}>${label}</option>`).join('')}</select>
        <label class="check-line" style="margin-left:4px"><input type="checkbox" id="log-auto" ${lg.auto ? 'checked' : ''}> 自动刷新</label>
        <span class="spacer"></span>
        <button class="btn btn-secondary btn-sm" type="button" data-action="logs-refresh">${icon('refresh', 14)}刷新</button>
        <button class="btn btn-danger-soft btn-sm" type="button" data-action="logs-clear">${icon('trash', 14)}清空日志</button>
      </div>
      <div class="card"><div class="card-body flush" id="logs-list"></div></div>
      <div id="logs-pagination"></div>`;
    let timer = null;
    $('#log-search').addEventListener('input', (e) => {
      lg.q = e.target.value.trim();
      clearTimeout(timer);
      timer = setTimeout(async () => { await refreshLogs(false); }, 320);
    });
    $('#log-level').addEventListener('change', async (e) => { lg.level = e.target.value; await refreshLogs(false); });
    $('#log-source').addEventListener('change', async (e) => { lg.source = e.target.value; await refreshLogs(false); });
    $('#log-auto').addEventListener('change', (e) => { lg.auto = e.target.checked; });
  }
  async function refreshLogs(append = false) {
    try { await loadLogsData({ append }); renderLogsList(); updateChrome(); }
    catch (err) { if (!append) toast(err.message, 'error'); }
  }

  function renderLogsList() {
    const lg = state.page.logs;
    const list = $('#logs-list');
    const pager = $('#logs-pagination');
    if (!list) return;
    if (!lg.items.length) {
      const hasFilter = lg.q || lg.level || lg.source;
      list.innerHTML = `<div class="empty"><div class="empty-icon">${icon('list', 22)}</div><div class="empty-title">${hasFilter ? '没有符合条件的日志' : '暂无运行日志'}</div><div class="empty-text">${hasFilter ? '尝试调整级别、来源或搜索关键词。' : '同步、备份、账户连接测试等操作都会记录在这里。'}</div></div>`;
      pager.innerHTML = '';
      return;
    }
    list.innerHTML = `<div class="log-list">${lg.items.map((l) => {
      const open = state.openLogs.has(l.id);
      return `
        <div class="log-item">
          <div class="log-level">${levelBadge(l.level)}</div>
          <div class="log-main">
            <div class="log-head">
              <span class="log-msg">${esc(l.message)}</span>
              <span class="badge outline">${esc(sourceLabel(l.source))}</span>
              <span class="log-time" title="${esc(fmtDateTimeSec(l.ts))}">${esc(fmtDateTimeSec(l.ts))}</span>
            </div>
            ${l.detail ? `<div class="log-detail ${open ? '' : 'collapsed'}" data-action="log-toggle" data-id="${l.id}" title="${open ? '点击收起' : '点击展开详情'}">${esc(l.detail)}</div><button class="btn-link log-toggle" type="button" data-action="log-toggle" data-id="${l.id}">${open ? '收起详情' : '展开详情'}</button>` : ''}
          </div>
        </div>`;
    }).join('')}</div>`;
    pager.innerHTML = `<div class="pagination"><span>共 ${lg.total} 条日志 · 已加载 ${lg.items.length} 条${lg.auto ? ' · 自动刷新已开启' : ''}</span><div class="pages"><button class="btn btn-secondary btn-sm" type="button" data-action="logs-more" ${lg.items.length < lg.total ? '' : 'disabled'}>加载更多</button></div></div>`;
  }

  // --------------------------------------------------------------- settings
  async function loadSettings() {
    const [st, cfg] = await Promise.all([api('/api/status'), api('/api/config')]);
    state.status = st; state.config = cfg;
  }

  function nextRunCardHtml() {
    const st = state.status;
    return `
      <dl class="info-list">
        <div><dt>下次同步</dt><dd>${esc(nextRunText(st.sync.next_sync_at, st.sync.running))}</dd></div>
        <div><dt>同步周期</dt><dd>${st.sync.auto_sync ? `每 ${humanInterval(st.sync.interval_minutes)}` : '自动同步已关闭'}</dd></div>
        <div><dt>下次备份</dt><dd>${esc(nextRunText(st.backup.next_backup_at, st.backup.running))}</dd></div>
        <div><dt>备份计划</dt><dd>${st.backup.schedule.enabled ? esc(scheduleSummary(st.backup.schedule)) : '自动备份已关闭'}</dd></div>
        <div><dt>保留策略</dt><dd>${esc(retentionSummary(st.backup.retention))}</dd></div>
      </dl>`;
  }
  function updateNextRunCard() {
    const el = $('#next-run-info');
    if (el) el.innerHTML = nextRunCardHtml();
  }

  function renderSettings() {
    const st = state.status;
    const cfg = state.config;
    const s = cfg.sync, stg = cfg.storage, b = cfg.backup_schedule, r = cfg.retention;
    const svc = st.service;
    $('#view').innerHTML = `
      <form id="settings-form" novalidate>
        <div class="form-error" role="alert" style="margin-bottom:14px"></div>
        <div class="settings-layout">
          <div class="card">
            <section class="settings-section">
              <div class="settings-section-head">
                <div class="settings-icon">${icon('refresh', 18)}</div>
                <div><h3>同步设置</h3><p>控制 vdirsyncer 自动同步的开关与周期；手动同步不受周期限制。</p></div>
              </div>
              <div class="switch-row"><div class="switch-info"><strong>自动同步</strong><small>按周期自动运行全部已启用的日历</small></div><label class="switch"><input type="checkbox" id="set-auto-sync" ${s.auto_sync ? 'checked' : ''}><span></span></label></div>
              <div class="form-grid mt-12">
                <div class="field">
                  <label for="set-sync-interval">同步周期 <span class="req">*</span></label>
                  <div class="input-group"><input class="input" id="set-sync-interval" type="number" min="1" max="10080" step="1" value="${s.interval_minutes}" required><span class="input-suffix">分钟</span></div>
                  <div class="preset-row" id="sync-presets">${[[5, '5 分钟'], [15, '15 分钟'], [30, '30 分钟'], [60, '1 小时'], [360, '6 小时'], [1440, '每天']].map(([v, l]) => `<button class="preset-chip" type="button" data-preset-target="set-sync-interval" data-preset-value="${v}">${l}</button>`).join('')}</div>
                  <span class="hint">可设置 1–10080 分钟。保存后下次同步时间会按新周期重新计算。</span>
                </div>
              </div>
            </section>

            <section class="settings-section">
              <div class="settings-section-head">
                <div class="settings-icon" style="background:var(--amber-soft);color:var(--amber)">${icon('backup', 18)}</div>
                <div><h3>定时备份</h3><p>按间隔、每天或每周生成 JSON 备份；错过的计划会在服务恢复后尽快补跑一次。</p></div>
              </div>
              <div class="switch-row"><div class="switch-info"><strong>启用定时备份</strong><small>关闭后仍可通过“立即备份”手动生成</small></div><label class="switch"><input type="checkbox" id="set-backup-enabled" ${b.enabled ? 'checked' : ''}><span></span></label></div>
              <div class="form-grid mt-12">
                <div class="field wide">
                  <span class="field-label">备份频率</span>
                  <div class="segmented" id="backup-freq-group">
                    <label><input type="radio" name="backup-freq" value="interval" ${b.frequency === 'interval' ? 'checked' : ''}><span>${icon('clock', 13)}按间隔</span></label>
                    <label><input type="radio" name="backup-freq" value="daily" ${b.frequency === 'daily' ? 'checked' : ''}><span>${icon('calendar', 13)}每天</span></label>
                    <label><input type="radio" name="backup-freq" value="weekly" ${b.frequency === 'weekly' ? 'checked' : ''}><span>${icon('calendar', 13)}每周</span></label>
                  </div>
                </div>
                <div class="field" id="freq-interval-fields">
                  <label for="set-backup-interval">备份间隔 <span class="req">*</span></label>
                  <div class="input-group"><input class="input" id="set-backup-interval" type="number" min="1" max="525600" step="1" value="${b.interval_minutes}" required><span class="input-suffix">分钟</span></div>
                  <div class="preset-row" id="backup-presets">${[[60, '1 小时'], [360, '6 小时'], [720, '12 小时'], [1440, '每天'], [10080, '每周']].map(([v, l]) => `<button class="preset-chip" type="button" data-preset-target="set-backup-interval" data-preset-value="${v}">${l}</button>`).join('')}</div>
                  <span class="hint">上次备份（或首次保存设置）后每隔 N 分钟执行一次。</span>
                </div>
                <div class="field" id="freq-time-field">
                  <label for="set-backup-time">执行时间 <span class="req">*</span></label>
                  <input class="input" id="set-backup-time" type="time" value="${esc(b.time)}" required>
                  <span class="hint">使用本机系统时区（${esc(Intl.DateTimeFormat().resolvedOptions().timeZone || '本地时间')}）。</span>
                </div>
                <div class="field" id="freq-weekday-field">
                  <label for="set-backup-weekday">星期</label>
                  <select class="input" id="set-backup-weekday">${WEEKDAYS.map((w, i) => `<option value="${i}" ${b.weekday === i ? 'selected' : ''}>每${w}</option>`).join('')}</select>
                  <span class="hint">仅在“每周”频率下生效。</span>
                </div>
              </div>
            </section>

            <section class="settings-section">
              <div class="settings-section-head">
                <div class="settings-icon" style="background:var(--purple-soft);color:var(--purple)">${icon('shield', 18)}</div>
                <div><h3>保留策略</h3><p>每次新备份写入后立即清理旧备份；手动与自动备份统一计数。</p></div>
              </div>
              <div class="form-grid">
                <div class="field"><label for="set-keep-last">保留最近备份份数 <span class="req">*</span></label><div class="input-group"><input class="input" id="set-keep-last" type="number" min="1" max="10000" step="1" value="${r.keep_last}" required><span class="input-suffix">份</span></div><span class="hint">至少保留最近 1 份。</span></div>
                <div class="field"><label for="set-max-age">最长保留天数</label><div class="input-group"><input class="input" id="set-max-age" type="number" min="0" max="3650" step="1" value="${r.max_age_days}" required><span class="input-suffix">天</span></div><span class="hint">填写 0 表示不按天数过期，只受份数限制。</span></div>
              </div>
              <div class="notice mt-12">${icon('info', 16)}<span>一份备份会同时满足两个条件才会保留：位于最近 <strong>${r.keep_last}</strong> 份之内，且未超过 <strong>${r.max_age_days > 0 ? r.max_age_days + ' 天' : '天数限制（不限）'}</strong>。本次新生成的备份始终保留。</span></div>
            </section>

            <section class="settings-section">
              <div class="settings-section-head">
                <div class="settings-icon" style="background:var(--info-soft);color:var(--info)">${icon('folder', 18)}</div>
                <div><h3>本地目录</h3><p>修改目录不会移动已有文件；保存后将在新目录下建立同步与备份。</p></div>
              </div>
              <div class="form-grid">
                <div class="field wide"><label for="set-local-dir">本地同步目录 <span class="req">*</span></label><input class="input mono" id="set-local-dir" value="${esc(stg.local_sync_dir)}" required spellcheck="false"><span class="hint">当前解析路径：<span class="mono">${esc(stg.local_sync_dir_resolved)}</span>。相对路径以数据目录 <span class="mono">${esc(svc.data_dir)}</span> 为基准；每个日历使用其下的独立子目录。</span></div>
                <div class="field wide"><label for="set-backup-dir">备份目录 <span class="req">*</span></label><input class="input mono" id="set-backup-dir" value="${esc(stg.backup_dir)}" required spellcheck="false"><span class="hint">当前解析路径：<span class="mono">${esc(stg.backup_dir_resolved)}</span>。不能与本地同步目录相同或互相包含。</span></div>
              </div>
            </section>
          </div>

          <div class="stack side-stack">
            <div class="card info-card next-run-card">
              <h3>${icon('clock', 16)} 运行计划</h3>
              <div id="next-run-info">${nextRunCardHtml()}</div>
              <p class="hint">保存设置后，调度器会立即按新配置重新计算下次执行时间。</p>
            </div>
            <div class="card info-card">
              <h3>${icon('info', 16)} 服务信息</h3>
              <dl class="info-list">
                <div><dt>CalSync 版本</dt><dd>v${esc(svc.version)}</dd></div>
                <div><dt>vdirsyncer</dt><dd>${esc(svc.vdirsyncer_version)}</dd></div>
                <div><dt>Python</dt><dd>${esc(svc.python_version)}</dd></div>
                <div><dt>调度器</dt><dd>${svc.scheduler_running ? '运行中' : '未启动'}</dd></div>
                <div><dt>凭据保护</dt><dd>${svc.credential_protection === 'windows-dpapi-machine' ? 'Windows DPAPI（机器范围）' : esc(svc.credential_protection)}</dd></div>
                <div><dt>数据目录</dt><dd class="mono" style="font-size:11.5px">${esc(svc.data_dir)}</dd></div>
              </dl>
            </div>
            <div class="card info-card">
              <h3>${icon('shield', 16)} 安全提示</h3>
              <p class="muted small" style="margin:0;line-height:1.65">Web 控制台默认只监听 <span class="inline-code">127.0.0.1</span>，且未内置登录认证。若需跨设备访问，请通过反向代理增加身份验证并限制来源网络，不要直接暴露到公网。</p>
            </div>
          </div>
        </div>
        <div class="save-bar">
          <span class="note">${state.page.settings.dirty ? '有尚未保存的更改。' : '修改后请点击“保存设置”，新配置会立即生效。'}</span>
          <div class="actions"><button class="btn btn-secondary" type="button" id="settings-reset">还原</button><button class="btn btn-primary" type="submit">${icon('check', 16)}保存设置</button></div>
        </div>
      </form>`;

    const form = $('#settings-form');
    const freqRadios = $$('input[name="backup-freq"]', form);
    function syncFreqVisibility() {
      const val = (freqRadios.find((r) => r.checked) || {}).value || 'daily';
      $('#freq-interval-fields').hidden = val !== 'interval';
      $('#freq-time-field').hidden = val === 'interval';
      $('#freq-weekday-field').hidden = val !== 'weekly';
    }
    freqRadios.forEach((r) => r.addEventListener('change', () => { syncFreqVisibility(); markDirty(); }));
    syncFreqVisibility();
    function markDirty() { state.page.settings.dirty = true; const note = form.querySelector('.save-bar .note'); if (note) note.textContent = '有尚未保存的更改。'; }
    form.addEventListener('input', markDirty);
    form.addEventListener('change', markDirty);
    $$('.preset-chip', form).forEach((chip) => chip.addEventListener('click', () => {
      const target = $(`#${chip.dataset.presetTarget}`);
      if (target) { target.value = chip.dataset.presetValue; markDirty(); }
    }));
    $('#settings-reset').addEventListener('click', async () => {
      try { await loadSettings(); state.page.settings.dirty = false; renderSettings(); updateChrome(); toast('已还原为当前生效的设置', 'info'); }
      catch (err) { toast(err.message, 'error'); }
    });
    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      clearFormError(form);
      const intVal = (id) => { const v = Number($(id).value); return Number.isFinite(v) ? v : NaN; };
      const payload = {
        sync: { auto_sync: $('#set-auto-sync').checked, interval_minutes: intVal('#set-sync-interval') },
        storage: { local_sync_dir: $('#set-local-dir').value.trim(), backup_dir: $('#set-backup-dir').value.trim() },
        backup_schedule: {
          enabled: $('#set-backup-enabled').checked,
          frequency: (freqRadios.find((r) => r.checked) || {}).value || 'daily',
          interval_minutes: intVal('#set-backup-interval'),
          time: $('#set-backup-time').value || '02:00',
          weekday: Number($('#set-backup-weekday').value)
        },
        retention: { keep_last: intVal('#set-keep-last'), max_age_days: intVal('#set-max-age') }
      };
      if (!Number.isInteger(payload.sync.interval_minutes) || payload.sync.interval_minutes < 1 || payload.sync.interval_minutes > 10080) return formError(form, '同步周期必须是 1–10080 之间的整数（分钟）');
      if (!payload.storage.local_sync_dir) return formError(form, '本地同步目录不能为空');
      if (!payload.storage.backup_dir) return formError(form, '备份目录不能为空');
      if (payload.backup_schedule.frequency === 'interval' && (!Number.isInteger(payload.backup_schedule.interval_minutes) || payload.backup_schedule.interval_minutes < 1)) return formError(form, '备份间隔必须是不小于 1 的整数（分钟）');
      if (payload.backup_schedule.frequency !== 'interval' && !/^([01]\d|2[0-3]):[0-5]\d$/.test(payload.backup_schedule.time)) return formError(form, '请填写有效的备份执行时间（HH:MM）');
      if (!Number.isInteger(payload.retention.keep_last) || payload.retention.keep_last < 1) return formError(form, '保留份数必须是不小于 1 的整数');
      if (!Number.isInteger(payload.retention.max_age_days) || payload.retention.max_age_days < 0) return formError(form, '最长保留天数必须是不小于 0 的整数（0 表示不限）');
      await withSubmitState(form, async () => {
        try {
          const cfg = await api('/api/settings', { method: 'PUT', body: payload });
          state.config = cfg;
          state.page.settings.dirty = false;
          const st = await api('/api/status');
          state.status = st;
          state.lastKeys.overview = overviewKey(st);
          state.lastKeys.calendars = calendarKey(st);
          updateChrome();
          if (state.route === 'settings') {
            state.page.settings.dirty = false;
            renderSettings();
            updateChrome();
          }
          toast('设置已保存并生效', 'success');
        } catch (err) { formError(form, err.message); }
      });
    });
  }

  // ------------------------------------------------------------- operations
  function setPendingOp(kind) {
    state.pendingOp = kind;
    state.opBaseline[kind] = kind === 'sync' ? (state.status?.sync.last_sync_at || null) : (state.status?.backup.last_backup_at || null);
    state.fastPollUntil = Date.now() + 20000;
  }
  async function triggerOperation(kind) {
    if (state.pendingOp) { toast('已有操作正在处理中，请稍候', 'info'); return; }
    setPendingOp(kind);
    try {
      const data = await api(kind === 'sync' ? '/api/sync' : '/api/backup', { method: 'POST' });
      toast(data.message || (kind === 'sync' ? '同步任务已启动' : '备份任务已启动'), 'info');
      await pollStatus();
    } catch (err) {
      state.pendingOp = null;
      toast(err.message, 'error');
    }
  }
  function notifySyncDone(st) {
    state.pendingOp = null;
    const s = st.sync;
    if (s.last_status === 'success') {
      const ok = st.calendars.filter((c) => c.enabled && c.account_enabled).length;
      toast(`同步完成：${ok} 个日历已更新，共 ${st.stats.events} 条日程`, 'success');
    } else if (s.last_status === 'partial') {
      toast(`同步部分完成：${trimText(s.last_error || '部分日历同步失败', 220)}`, 'warning');
    } else {
      toast(`同步失败：${trimText(s.last_error || '请查看运行日志', 220)}`, 'error');
    }
  }
  function notifyBackupDone(st) {
    state.pendingOp = null;
    const b = st.backup;
    if (b.last_status === 'success') toast(`备份完成：已生成 ${b.last_file || '新的 JSON 备份'}`, 'success');
    else toast(`备份失败：${trimText(b.last_error || '请查看运行日志', 220)}`, 'error');
  }

  async function reloadCore() {
    const [st, cfg] = await Promise.all([api('/api/status'), api('/api/config')]);
    state.status = st;
    state.config = cfg;
    updateChrome();
  }
  async function refreshCurrentRoute() {
    try {
      const route = state.route;
      if (route === 'overview') {
        const [ev, lg] = await Promise.all([api('/api/events?limit=5').catch(() => ({ items: [] })), api('/api/logs?limit=6').catch(() => ({ items: [] }))]);
        state.page.overview = { events: ev.items || [], logs: lg.items || [] };
        state.lastKeys.overview = overviewKey(state.status);
        renderOverview();
      } else if (route === 'calendars') {
        await reloadCore();
        state.lastKeys.calendars = calendarKey(state.status);
        renderCalendars();
      } else if (route === 'events') {
        await reloadEvents();
      } else if (route === 'backups') {
        await loadBackups();
        renderBackups();
      } else if (route === 'logs') {
        await refreshLogs(false);
      } else if (route === 'settings') {
        // Do not overwrite unsaved form edits on background polls; only refresh status-derived cards.
        const st = await api('/api/status');
        state.status = st;
        updateChrome();
        if (!state.page.settings.dirty) updateNextRunCard();
      }
    } catch (err) { /* keep the current view; next poll will retry */ }
  }

  async function pollStatus() {
    if (state.polling) return;
    state.polling = true;
    try {
      const prev = state.status;
      const st = await api('/api/status');
      state.status = st;
      state.lastError = null;
      let refreshNeeded = false;

      if (prev) {
        if (prev.sync.running && !st.sync.running) { notifySyncDone(st); refreshNeeded = true; }
        if (prev.backup.running && !st.backup.running) { notifyBackupDone(st); refreshNeeded = true; }
      }
      if (state.pendingOp === 'sync' && !st.sync.running && st.sync.last_sync_at && st.sync.last_sync_at !== state.opBaseline.sync) {
        notifySyncDone(st); refreshNeeded = true;
      }
      if (state.pendingOp === 'backup' && !st.backup.running && st.backup.last_backup_at && st.backup.last_backup_at !== state.opBaseline.backup) {
        notifyBackupDone(st); refreshNeeded = true;
      }
      if (state.pendingOp && Date.now() > state.fastPollUntil && !st.sync.running && !st.backup.running) {
        state.pendingOp = null;
      }
      updateChrome();

      const route = state.route;
      if (route === 'overview') {
        if (refreshNeeded) {
          const [ev, lg] = await Promise.all([api('/api/events?limit=5').catch(() => ({ items: [] })), api('/api/logs?limit=6').catch(() => ({ items: [] }))]);
          state.page.overview = { events: ev.items || [], logs: lg.items || [] };
        }
        const key = overviewKey(st);
        if (refreshNeeded || key !== state.lastKeys.overview) {
          state.lastKeys.overview = key;
          if (!state.modalOpen) renderOverview();
        }
      } else if (route === 'calendars') {
        const key = calendarKey(st);
        if (key !== state.lastKeys.calendars && !state.modalOpen) {
          state.lastKeys.calendars = key;
          renderCalendars();
        }
      } else if (route === 'backups') {
        if (refreshNeeded) { await loadBackups(); renderBackups(); }
      } else if (route === 'events') {
        if (refreshNeeded) await reloadEvents();
      } else if (route === 'logs') {
        if (state.page.logs.auto && !state.modalOpen) await refreshLogs(false);
      }
    } catch (err) {
      state.lastError = err.message;
    } finally {
      state.polling = false;
    }
  }
  async function pollLoop() {
    await pollStatus();
    const fast = Date.now() < state.fastPollUntil || !!(state.status && (state.status.sync.running || state.status.backup.running)) || !!state.pendingOp;
    setTimeout(pollLoop, fast ? 700 : 3000);
  }

  // --------------------------------------------------------------- routing
  const ROUTES = {
    overview: { title: '总览', subtitle: '同步与备份运行状态', load: loadOverview, render: renderOverview },
    calendars: { title: '账户与日历', subtitle: '管理 CalDAV 账户、日历集合与同步凭据', load: loadCalendars, render: renderCalendars },
    events: { title: '日程数据', subtitle: '查看已同步日程的结构化字段，缺失字段以空值展示', load: loadEventsData, render: () => { renderEventsShell(); renderEventsBody(); } },
    backups: { title: '备份归档', subtitle: 'JSON 备份历史、下载与保留策略', load: loadBackups, render: renderBackups },
    logs: { title: '运行日志', subtitle: '同步、备份与连接操作的可检索日志', load: async () => { await refreshLogs(false); }, render: () => { renderLogsShell(); renderLogsList(); } },
    settings: { title: '运行设置', subtitle: '同步周期、目录、定时备份与保留策略', load: loadSettings, render: renderSettings }
  };

  async function enterRoute(route) {
    state.route = route;
    state.page.settings.dirty = false;
    updateChrome();
    $('#view').innerHTML = loadingHtml();
    try {
      await ROUTES[route].load();
      if (state.route !== route) return;
      if (route === 'overview') state.lastKeys.overview = overviewKey(state.status);
      if (route === 'calendars') state.lastKeys.calendars = calendarKey(state.status);
      ROUTES[route].render();
      if (route === 'events') focusSelectedDay();
      updateChrome();
    } catch (err) {
      if (state.route === route) renderFatal(err.message);
    }
  }

  // ------------------------------------------------------ delegated actions
  async function onActionClick(e) {
    const el = e.target.closest('[data-action]');
    if (!el) return;
    const action = el.dataset.action;
    const id = el.dataset.id;
    if (action === 'toggle-event') {
      const eid = el.dataset.id;
      if (state.expandedEvents.has(eid)) state.expandedEvents.delete(eid); else state.expandedEvents.add(eid);
      renderEventsBody();
      return;
    }
    if (action === 'reload-page') { location.reload(); return; }
    if (action === 'sync-now') { triggerOperation('sync'); return; }
    if (action === 'backup-now') { triggerOperation('backup'); return; }
    if (action === 'refresh-route') { await refreshCurrentRoute(); return; }
    if (action === 'add-account') { openAccountModal(null); return; }
    if (action === 'edit-account') { openAccountModal(id); return; }
    if (action === 'test-account') {
      state.page.calendars.testing = id;
      state.page.calendars.testResults[id] = null;
      renderCalendars();
      try {
        const res = await api(`/api/accounts/${encodeURIComponent(id)}/test`, { method: 'POST' });
        state.page.calendars.testResults[id] = res;
        if (res.ok) toast('连接测试成功：服务器支持 CalDAV 访问', 'success'); else toast(`连接测试失败：${res.message}`, 'error');
      } catch (err) {
        state.page.calendars.testResults[id] = { ok: false, message: err.message, latency_ms: null };
        toast(`连接测试失败：${err.message}`, 'error');
      } finally {
        state.page.calendars.testing = null;
        if (state.route === 'calendars' && !state.modalOpen) renderCalendars();
      }
      return;
    }
    if (action === 'delete-account') {
      const acc = state.config.accounts.find((a) => a.id === id);
      if (!acc) return;
      const cals = state.config.calendars.filter((c) => c.account_id === id);
      const extra = cals.length ? `<br><br><strong>注意：</strong>该账户下仍有 ${cals.length} 个日历，需先删除这些日历后才能删除账户。` : '';
      const ok = await confirmDialog({ title: '删除 CalDAV 账户', message: `确定要删除账户“<strong>${esc(acc.name)}</strong>”吗？其加密保存的凭据与连接配置将被移除。${extra}`, confirmText: '删除账户' });
      if (!ok) return;
      try { await api(`/api/accounts/${encodeURIComponent(id)}`, { method: 'DELETE' }); toast('账户已删除', 'success'); await reloadCore(); if (state.route === 'calendars') { state.lastKeys.calendars = calendarKey(state.status); renderCalendars(); } }
      catch (err) { toast(err.message, 'error'); }
      return;
    }
    if (action === 'add-calendar') { openCalendarModal(null); return; }
    if (action === 'edit-calendar') { openCalendarModal(id); return; }
    if (action === 'delete-calendar') {
      const cal = state.config.calendars.find((c) => c.id === id);
      if (!cal) return;
      const ok = await confirmDialog({ title: '删除日历', message: `确定要删除日历“<strong>${esc(cal.name)}</strong>”吗？<br><br>将移除同步配置与本地日程索引，但<strong>不会删除</strong>本地已下载的 .ics 文件；历史备份文件保持不变。`, confirmText: '删除日历' });
      if (!ok) return;
      try { await api(`/api/calendars/${encodeURIComponent(id)}`, { method: 'DELETE' }); toast('日历已删除，本地 .ics 文件已保留', 'success'); await reloadCore(); if (state.route === 'calendars') { state.lastKeys.calendars = calendarKey(state.status); renderCalendars(); } }
      catch (err) { toast(err.message, 'error'); }
      return;
    }
    if (action === 'delete-backup') {
      const b = state.page.backups.items.find((x) => String(x.id) === String(id));
      if (!b) return;
      const ok = await confirmDialog({ title: '删除备份文件', message: `确定要永久删除备份 <strong>${esc(b.filename)}</strong> 吗？该文件包含 ${b.event_count} 条日程，删除后无法从 CalSync 恢复。`, confirmText: '删除备份' });
      if (!ok) return;
      try { await api(`/api/backups/${id}`, { method: 'DELETE' }); toast('备份已删除', 'success'); await reloadCore(); await loadBackups(); renderBackups(); }
      catch (err) { toast(err.message, 'error'); }
      return;
    }
    if (action === 'copy-sha') {
      const sha = el.dataset.sha || '';
      try { await navigator.clipboard.writeText(sha); toast('已复制完整 SHA-256 校验值', 'success'); }
      catch (err) { toast(`复制失败，请手动选择：${sha}`, 'warning'); }
      return;
    }
    if (action === 'events-refresh') { await reloadEvents(); return; }
    if (action === 'events-view') { await switchEventsView(el.dataset.view); return; }
    if (action === 'events-month-prev') { await shiftEventsMonth(-1); return; }
    if (action === 'events-month-next') { await shiftEventsMonth(1); return; }
    if (action === 'events-today') { await gotoEventsToday(); return; }
    if (action === 'events-day') { await selectEventsDay(el.dataset.date); return; }
    if (action === 'events-reset') {
      state.page.events.q = ''; state.page.events.calendar_id = ''; state.page.events.recurring = ''; state.page.events.offset = 0;
      await loadEventsData(); renderEventsShell(); renderEventsBody(); focusSelectedDay(); return;
    }
    if (action === 'events-prev') {
      const ev = state.page.events; ev.offset = Math.max(0, ev.offset - ev.limit);
      await reloadEvents(); $('#view')?.scrollIntoView({ block: 'start', behavior: 'smooth' }); return;
    }
    if (action === 'events-next') {
      const ev = state.page.events; ev.offset = ev.offset + ev.limit;
      await reloadEvents(); $('#view')?.scrollIntoView({ block: 'start', behavior: 'smooth' }); return;
    }
    if (action === 'logs-refresh') { await refreshLogs(false); return; }
    if (action === 'logs-clear') {
      const ok = await confirmDialog({ title: '清空运行日志', message: '确定要清空控制台中的全部历史日志吗？此操作不会影响同步、备份和磁盘上的滚动日志文件。', confirmText: '清空日志' });
      if (!ok) return;
      try { await api('/api/logs', { method: 'DELETE' }); state.openLogs.clear(); state.page.logs.auto = true; await refreshLogs(false); toast('日志已清空', 'success'); }
      catch (err) { toast(err.message, 'error'); }
      return;
    }
    if (action === 'logs-more') {
      state.page.logs.auto = false;
      const cb = $('#log-auto'); if (cb) cb.checked = false;
      await refreshLogs(true); return;
    }
    if (action === 'log-toggle') {
      const n = Number(id);
      if (state.openLogs.has(n)) state.openLogs.delete(n); else state.openLogs.add(n);
      renderLogsList(); return;
    }
  }

  // ------------------------------------------------------------- bootstrap
  function bindGlobalEvents() {
    document.addEventListener('click', (e) => {
      const target = e.target.closest('[data-action]');
      if (!target) return;
      const action = target.dataset.action;
      // Only handle actions owned by the global router (modal-internal actions are bound directly).
      if (action === 'log-toggle') { /* handled below too */ }
      if (state.modalOpen) {
        // Allow clicks inside modals to use their own listeners only.
        if (target.closest('#modal-root')) return;
      }
      if (action === 'toggle-event' && e.target.closest('.event-summary-row') === null) return;
      e.preventDefault();
      onActionClick(e).catch((err) => toast(err.message || '操作失败', 'error'));
    });
    document.addEventListener('keydown', (e) => {
      if ((e.key === 'Enter' || e.key === ' ') && e.target.matches && e.target.matches('.event-summary-row[data-action="toggle-event"]')) {
        e.preventDefault();
        e.target.click();
      }
    });
    $('#btn-sync').addEventListener('click', () => triggerOperation('sync'));
    $('#btn-backup').addEventListener('click', () => triggerOperation('backup'));
    window.addEventListener('hashchange', async () => {
      if (state.modalOpen) closeModal();
      const route = currentRoute();
      if (route === state.route && state.status) { return; }
      await enterRoute(route);
    });
  }

  async function init() {
    bindGlobalEvents();
    $('#view').innerHTML = loadingHtml('正在连接 CalSync 后台…');
    try {
      await reloadCore();
    } catch (err) {
      renderFatal(err.message);
      setTimeout(initRetry, 2500);
      return;
    }
    let route = (location.hash || '').replace(/^#\/?/, '').split('?')[0].trim();
    if (!ROUTES[route]) route = 'overview';
    if (!location.hash) history.replaceState(null, '', '#/overview');
    await enterRoute(route);
    pollLoop();
  }
  async function initRetry() {
    try { await reloadCore(); const route = currentRoute(); await enterRoute(route); pollLoop(); }
    catch (err) { setTimeout(initRetry, 3000); }
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
