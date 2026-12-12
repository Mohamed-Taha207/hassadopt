// Sanabil - plain front end: one screen per working feature of the API. No build step.
'use strict';

const S = { token: null, me: null, today: null, screen: null, timer: null, jobDate: null, reqPage: 1, reqFilter: {}, fleet: 'combines' };
const $ = (sel) => document.querySelector(sel);
const CROPS = { durum_wheat: 'Durum wheat', soft_wheat: 'Soft wheat', barley: 'Barley', triticale: 'Triticale', oats: 'Oats' };
const REQUEST_STATUSES = ['', 'submitted', 'predicted', 'scheduled', 'in_progress', 'harvested', 'delivered', 'cancelled'];

// ---------- small helpers ----------
function store(k, v) { try { if (v === null) localStorage.removeItem(k); else localStorage.setItem(k, v); } catch (e) { /* storage unavailable */ } }
function load(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }

function el(tag, attrs, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
    else if (k === 'value') e.value = v;
    else e.setAttribute(k, v === true ? '' : v);
  }
  for (const kid of kids.flat()) {
    if (kid === null || kid === undefined || kid === false) continue;
    e.append(kid instanceof Node ? kid : String(kid));
  }
  return e;
}
function svg(tag, attrs, ...kids) {
  const e = document.createElementNS('http://www.w3.org/2000/svg', tag);
  for (const [k, v] of Object.entries(attrs || {})) e.setAttribute(k, v);
  for (const kid of kids.flat()) if (kid !== null && kid !== undefined) e.append(kid instanceof Node ? kid : String(kid));
  return e;
}
const btn = (label, onclick, cls) => el('button', { type: onclick ? 'button' : 'submit', onclick, class: cls }, label);
const time = (iso) => (iso ? iso.slice(11, 16) : '');
const day = (iso) => (iso ? iso.slice(0, 10) : '');
const show_ = (v) => (v === null || v === undefined || v === '' ? '—' : typeof v === 'object' ? JSON.stringify(v) : String(v));

function msg(text, isError) {
  const m = $('#msg'); m.textContent = text || ''; m.className = isError ? 'err' : 'ok';
  clearTimeout(msg.t); if (text) msg.t = setTimeout(() => { m.textContent = ''; }, isError ? 7000 : 3000);
}

async function api(method, path, body) {
  const opt = { method, headers: {} };
  if (S.token) opt.headers.Authorization = 'Bearer ' + S.token;
  if (body instanceof FormData) opt.body = body;
  else if (body !== undefined) { opt.headers['Content-Type'] = 'application/json'; opt.body = JSON.stringify(body); }
  const r = await fetch(path, opt);
  if (r.status === 204) return null;
  const data = await r.json().catch(() => null);
  if (!r.ok) {
    const e = data && data.error ? data.error : { code: 'HTTP_' + r.status, message: r.statusText };
    if (r.status === 401 && S.token && path !== '/api/auth/login') logout();
    const errs = (e.details && e.details.errors) || [];
    const details = errs.length > 1 || (errs.length === 1 && !errs[0].code) ? ' — ' + errs.map((x) => x.code || x.msg || JSON.stringify(x)).join(', ') : '';
    throw new Error(`${e.code}: ${e.message}${details}`);
  }
  return data;
}
async function run(fn) { try { msg(''); await fn(); } catch (e) { msg(e.message, true); } }

function table(rows, cols) {
  if (!rows || !rows.length) return el('p', { class: 'muted' }, 'Nothing here yet.');
  return el('table', {},
    el('thead', {}, el('tr', {}, cols.map((c) => el('th', {}, c[0])))),
    el('tbody', {}, rows.map((r) => el('tr', {}, cols.map((c) => el('td', {}, c[1](r)))))));
}
function kv(obj) {
  return table(Object.entries(obj || {}), [['Key', (e) => e[0]], ['Value', (e) => show_(e[1])]]);
}
function form(fields, submitLabel, onsubmit) {
  const f = el('form', { class: 'form' });
  for (const d of fields) {
    let input;
    if (d.type === 'select') {
      input = el('select', { name: d.name }, d.options.map((o) => {
        const [v, l] = Array.isArray(o) ? o : [o, o === '' ? '(any)' : o];
        const op = el('option', { value: v }, l);
        if (String(d.value ?? '') === String(v)) op.selected = true;
        return op;
      }));
    } else if (d.type === 'textarea') {
      input = el('textarea', { name: d.name, rows: d.rows || 6 });
      input.value = d.value ?? '';
    } else {
      input = el('input', { name: d.name, type: d.type || 'text', value: d.value ?? '', step: d.step, placeholder: d.placeholder, accept: d.accept });
    }
    f.append(el('label', {}, d.label, input));
  }
  f.append(btn(submitLabel));
  f.addEventListener('submit', (ev) => { ev.preventDefault(); run(() => onsubmit(Object.fromEntries(new FormData(f).entries()), f)); });
  return f;
}
const json = (text) => { try { return JSON.parse(text || '{}'); } catch (e) { throw new Error('INVALID_JSON: ' + e.message); } };

// ---------- screens per role (the fixed set of buttons) ----------
const SCREENS = {
  farmer: [['My fields', farmerFields], ['My requests', farmerRequests], ['Notifications', notifications], ['Contacts', contacts], ['Profile', profile]],
  driver: [['My jobs', driverJobs], ['Report breakdown', breakdown], ['Notifications', notifications], ['Contacts', contacts], ['Profile', profile]],
  admin: [['Plans', adminPlans], ['Proofs', adminProofs], ['Simulator', adminSimulator], ['Requests', adminRequests], ['Fleet', adminFleet],
          ['Registrations', adminRegistrations], ['Events', adminEvents], ['Live map', adminLive], ['Settings', adminSettings],
          ['Contacts', contacts], ['Notifications', notifications], ['Profile', profile]],
};
const group = () => (['admin', 'dispatcher'].includes(S.me.role) ? 'admin' : S.me.role === 'farmer' ? 'farmer' : 'driver');

// ---------- stages: landing → auth → (admin: wheat menu) → app ----------
const ROLE_INFO = {
  farmer: { title: 'Welcome, farmer', sub: 'Log in to follow your fields and your harvest date.', demo: '+213000000002', register: true },
  admin: { title: 'Harvest office', sub: 'Dispatchers and administrators log in here.', demo: '+213000000001' },
  driver: { title: 'Combine operator', sub: 'Log in to see your jobs for the day.', demo: '+213000000152' },
};
function stage(name) { document.body.className = `stage-${name}` + (S.me ? ` role-${group()}` : ''); }

function nav() {
  const g = group();
  const name = (label) => (label === 'Notifications' && S.unread ? `Notifications (${S.unread})` : label);
  if (g === 'admin') {
    $('#nav').replaceChildren(btn('◂ Wheat menu', goMenu, 'menu-btn'), el('span', { class: 'crumb' }, S.screen || ''));
  } else {
    $('#nav').replaceChildren(...SCREENS[g].map(([label]) => btn(name(label), () => show(label), S.screen === label ? 'active' : null)));
  }
  $('#who').replaceChildren(`${S.me.name} · ${S.me.role} · day ${S.today}`,
    ...(g === 'admin' ? [btn('Profile', () => show('Profile'))] : []), btn('Log out', logout), I18N.switcher());
  document.querySelectorAll('#labels .lbl[data-screen="Notifications"]').forEach((t) => { t.textContent = name('Notifications'); });
}
async function show(label) {
  clearTimeout(S.timer);
  S.screen = label;
  stage('app');
  try { S.unread = (await api('GET', '/api/notifications?page_size=1')).unread; } catch (e) { S.unread = 0; }
  nav();
  const entry = SCREENS[group()].find((x) => x[0] === label) || SCREENS[group()][0];
  try { $('#main').replaceChildren(...[].concat(await entry[1]()).filter((x) => x !== null && x !== undefined)); $('#main').scrollTop = 0; } catch (e) { msg(e.message, true); }
}
async function goMenu() {
  clearTimeout(S.timer);
  S.screen = null;
  try { S.unread = (await api('GET', '/api/notifications?page_size=1')).unread; } catch (e) { S.unread = 0; }
  nav();
  const hour = new Date().getHours();
  $('#menuHello').textContent = `${hour < 12 ? 'Good morning' : hour < 18 ? 'Good afternoon' : 'Good evening'}, ${S.me.name}`;
  $('#menuDay').textContent = `Platform day ${S.today || ''}`;
  $('#menuChip').replaceChildren(I18N.switcher(), btn('Profile', () => show('Profile')), btn('Log out', logout));
  stage('menu');
}
function pick(screen) {
  const g = document.querySelector(`#plant .grain[data-screen="${screen}"]`);
  if (g) g.classList.add('picked');
  setTimeout(() => { if (g) g.classList.remove('picked'); show(screen); }, 420);
}
function login(r) {
  S.token = r.token; S.me = r.user; store('hassadopt_token', r.token); chatReset();
  if (!I18N.chosen && r.user.lang) I18N.set(r.user.lang, false);
  msg(`Welcome, ${r.user.name}`);
  if (group() === 'admin') goMenu(); else show(SCREENS[group()][0][0]);
}
function logout() {
  S.token = null; S.me = null; S.screen = null; store('hassadopt_token', null); clearTimeout(S.timer);
  landing();
}
function landing() { S.me = null; chatReset(); stage('landing'); }
const loginScreen = landing;

function authScreen(role, mode) {
  const info = ROLE_INFO[role] || ROLE_INFO.farmer;
  const card = $('#authCard');
  const back = el('button', { type: 'button', class: 'link back', onclick: landing }, '← Back');
  const quick = () => run(async () => {
    let phone = info.demo;
    try { phone = (await api('GET', '/api/demo-accounts'))[role] || phone; } catch (e) { /* keep the default */ }
    login(await api('POST', '/api/auth/login', { phone, password: 'demo1234' }));
  });
  if (mode === 'contacts') {
    card.replaceChildren(back, el('h2', {}, 'Contacts'), el('p', { class: 'sub' }, 'The harvest office and the collection centres.'),
      el('div', { class: 'contacts-box' }, el('p', { class: 'muted' }, 'Loading…')));
    stage('auth');
    run(async () => card.querySelector('.contacts-box').replaceChildren(...await contacts()));
    return;
  }
  if (mode === 'register') {
    card.replaceChildren(back, el('h2', {}, 'Create your account'), el('p', { class: 'sub' }, 'Farmers only. You can register fields right after.'),
      form([{ name: 'name', label: 'Full name' }, { name: 'phone', label: 'Phone', placeholder: '+213…' },
        { name: 'password', label: 'Password (6+ characters)', type: 'password' },
        { name: 'lang', label: 'Language', type: 'select', options: ['ar', 'fr', 'en'] }],
      'Create account', async (d) => { I18N.set(d.lang); login(await api('POST', '/api/auth/register', d)); }),
      el('div', { class: 'row' }, el('button', { type: 'button', class: 'link', onclick: () => authScreen(role) }, 'I already have an account')));
  } else {
    card.replaceChildren(back, el('h2', {}, info.title), el('p', { class: 'sub' }, info.sub),
      form([{ name: 'phone', label: 'Phone', placeholder: '+213…' }, { name: 'password', label: 'Password', type: 'password' }],
        'Log in', async (d) => login(await api('POST', '/api/auth/login', d))),
      el('div', { class: 'row' },
        el('button', { type: 'button', class: 'demo', onclick: quick }, 'Use the demo account'),
        ...(info.register ? [el('button', { type: 'button', class: 'link', onclick: () => authScreen(role, 'register') }, 'Create an account')] : [])));
  }
  stage('auth');
  setTimeout(() => { const i = card.querySelector('input'); if (i) i.focus(); }, 500);
}


// ---------- help assistant ----------
const CHAT_TIPS = {
  field: ['How do I request a harvest?', 'What is a proof and how do I send one?', 'Where do I see my harvest date?'],
  office: ['How do I publish a plan?', 'How do I review proofs?', 'A combine broke down: what do I do?'],
};
const CH = { log: [], status: null, busy: false };
function chatReset() { CH.log = []; CH.status = null; $('#chatLog').replaceChildren(); $('#chat').classList.remove('open'); }
function chatBubble(role, text) {
  const b = el('div', { class: `msg ${role}`, dir: 'auto' }, text);
  $('#chatLog').append(b); $('#chatLog').scrollTop = 1e9; return b;
}
async function chatOpen() {
  $('#chat').classList.add('open');
  if (!CH.status) {
    try { CH.status = await api('GET', '/api/assistant/status'); } catch (e) { CH.status = { enabled: false, version: 'field' }; }
    const office = CH.status.version === 'office';
    $('#chatTitle').textContent = office ? 'Office assistant' : 'Field assistant';
    $('#chatChips').replaceChildren(...CHAT_TIPS[CH.status.version || 'field'].map((t) => el('button', { type: 'button', onclick: (ev) => chatSend(ev.currentTarget.textContent) }, t)));
    if (!CH.status.enabled) $('#chatLog').append(el('div', { class: 'msg note' }, I18N.tr('The assistant is not configured on this server (no AI key). Everything else works.')));
  }
  setTimeout(() => $('#chatInput').focus(), 250);
}
async function chatSend(text) {
  text = (text || '').trim();
  if (!text || CH.busy) return;
  CH.busy = true; $('#chatInput').value = '';
  chatBubble('user', text); CH.log.push({ role: 'user', content: text });
  const out = chatBubble('assistant', ''); out.classList.add('typing');
  try {
    const res = await fetch('/api/assistant/chat', { method: 'POST', headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${S.token}` },
      body: JSON.stringify({ messages: CH.log.slice(-6), screen: S.screen || 'wheat menu', lang: I18N.lang }) });
    if (!res.ok) {
      const e = ((await res.json().catch(() => ({}))).error) || {};
      throw new Error(e.code === 'ASSISTANT_OFF' ? 'The assistant is not configured on this server (no AI key). Everything else works.'
        : e.code === 'ASSISTANT_LIMIT' ? 'You reached the limit of questions for this hour. Try again later.' : (e.message || `Error ${res.status}`));
    }
    const reader = res.body.getReader(), dec = new TextDecoder();
    let full = '';
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      full += dec.decode(value, { stream: true }); out.textContent = full.replace(/\*\*/g, ''); $('#chatLog').scrollTop = 1e9;
    }
    CH.log.push({ role: 'assistant', content: full || '…' });
  } catch (e) {
    out.textContent = I18N.tr(e.message); out.classList.add('note'); CH.log.pop();
  } finally { out.classList.remove('typing'); CH.busy = false; }
}
$('#chatOpen').addEventListener('click', () => ($('#chat').classList.contains('open') ? $('#chat').classList.remove('open') : chatOpen()));
$('#chatClose').addEventListener('click', () => $('#chat').classList.remove('open'));
$('#chatForm').addEventListener('submit', (ev) => { ev.preventDefault(); chatSend($('#chatInput').value); });

$('#langFixed').append(I18N.switcher());
// landing footer: who to contact, filled from the public contacts
(async function landingFooter() {
  try {
    const c = await api('GET', '/api/contacts');
    const o = c.office || {};
    const bits = [o.phone && el('a', { href: `tel:${o.phone.replace(/\s/g, '')}`, dir: 'ltr' }, o.phone),
      o.email && el('a', { href: `mailto:${o.email}` }, o.email)].filter(Boolean);
    $('#landFoot').replaceChildren(
      el('div', { class: 'who' }, el('span', { class: 'label' }, 'Responsible contact'), el('strong', {}, o.name || 'Harvest office'), ...bits),
      el('button', { type: 'button', class: 'link', onclick: () => authScreen('farmer', 'contacts') }, `Collection centres (${(c.centres || []).length})`));
  } catch (e) { /* contacts unavailable: no footer */ }
}());
document.querySelectorAll('[data-role]').forEach((b) => b.addEventListener('click', () => authScreen(b.dataset.role)));
$('#landingContacts').addEventListener('click', () => authScreen('farmer', 'contacts'));
$('#homeBtn').addEventListener('click', () => (S.me && group() === 'admin' ? goMenu() : S.me ? show(SCREENS[group()][0][0]) : landing()));
$('#wheat').addEventListener('click', (e) => {
  const b = document.body.classList;
  const t = e.target.closest('[data-screen]');
  if (b.contains('stage-menu') && t) pick(t.dataset.screen);
  else if (b.contains('stage-app') && S.me && group() === 'admin') goMenu();
});
document.addEventListener('keydown', (e) => {
  if (e.key !== 'Escape') return;
  if (document.body.classList.contains('stage-auth')) landing();
});

// ---------- farmer ----------
async function farmerFields() {
  const data = await api('GET', '/api/fields?page_size=500');
  const detail = el('div');
  const actions = (f) => el('span', {},
    btn('Forecast', () => run(() => forecast(f, detail))), ' ',
    btn('Request harvest', () => detail.replaceChildren(
      el('h3', {}, `Request harvest for ${f.name}`),
      el('p', { class: 'muted' }, 'Optional: the day your field is ready. If it is much earlier than our estimate, you will be asked for proof (GPS video or photo, specialist report, or a visit).'),
      form([{ name: 'claimed_date', label: 'My field is ready from (optional)', type: 'date' }, { name: 'notes', label: 'Notes (optional)' }],
        'Send request', async (d) => {
          const r = await api('POST', '/api/requests', { field_id: f.id, claimed_date: d.claimed_date || undefined, notes: d.notes || undefined });
          detail.replaceChildren();
          msg(r.proof_status === 'required'
            ? `Request ${r.id} created. Your date is ${r.claimed_date}, our estimate ${r.prediction.ready_from}: send a proof before ${r.proof_deadline} (My requests).`
            : `Request ${r.id} created. Ripe date used for planning: ${r.ripe_date_used}.`);
        }))), ' ',
    btn('Delete', () => run(async () => {
      if (!confirm(`Delete ${f.name}?`)) return;
      await api('DELETE', `/api/fields/${f.id}`); msg(`Field ${f.id} deleted`); show(S.screen);
    })));
  return [
    el('h2', {}, `My fields (${data.total})`),
    table(data.items, [['Field', (f) => `${f.name} (${f.id})`], ['Commune', (f) => f.commune], ['Crop', (f) => CROPS[f.crop] || f.crop],
      ['Variety', (f) => show_(f.variety)], ['Area (ha)', (f) => f.area_ha], ['Sown', (f) => f.sowing_date],
      ['Irrigated', (f) => (f.irrigated ? 'yes' : 'no')], ['Registered', (f) => f.registered_at], ['', actions]]),
    detail,
    el('h2', {}, 'Register a field'),
    el('p', { class: 'muted' }, 'The sowing date is mandatory: without it the platform refuses the field. Registration closes on 31 March for the harvest-date promise.'),
    form([{ name: 'name', label: 'Name' }, { name: 'crop', label: 'Crop', type: 'select', options: Object.entries(CROPS) },
      { name: 'variety', label: 'Variety (optional)' }, { name: 'sowing_date', label: 'Sowing date', type: 'date' },
      { name: 'area_ha', label: 'Area (ha)', type: 'number', step: '0.1' },
      { name: 'irrigated', label: 'Irrigated', type: 'select', options: [['', '(choose)'], ['no', 'no'], ['yes', 'yes']] },
      { name: 'lon', label: 'Longitude', type: 'number', step: 'any', value: '5.41' }, { name: 'lat', label: 'Latitude', type: 'number', step: 'any', value: '36.19' }],
    'Register field', async (d) => {
      const body = { name: d.name || undefined, crop: d.crop, variety: d.variety || undefined, sowing_date: d.sowing_date || undefined,
        area_ha: d.area_ha ? Number(d.area_ha) : undefined, irrigated: d.irrigated === '' ? undefined : d.irrigated === 'yes',
        lon: Number(d.lon), lat: Number(d.lat) };
      const f = await api('POST', '/api/fields', body);
      await show(S.screen);
      msg(`Field ${f.id} registered in ${f.commune}.`);
    }),
  ];
}

async function forecast(f, box) {
  const r = await api('GET', `/api/fields/${f.id}/forecast`);
  const p = r.prediction;
  box.replaceChildren(
    el('h3', {}, `Forecast for ${f.name} (as of ${r.as_of})`),
    kv({ 'ripe from': p.ready_from, 'most likely ripe day': p.maturity_date, 'ripe until': p.ready_to,
      'expected yield (t/ha)': p.expected_yield_t_ha, 'expected tonnes': p.expected_tonnes,
      'grain lost per day of waiting': `${(p.loss_rate_per_day * 100).toFixed(1)}%`, confidence: p.confidence,
      'harvestable days': (p.harvestable_days || []).join(', '), drivers: p.drivers }),
    el('h3', {}, 'Next 7 days of weather'),
    table(r.weather_7d, [['Date', (w) => w.date], ['Max °C', (w) => w.tmax], ['Min °C', (w) => w.tmin], ['Rain mm', (w) => w.precip_mm]]));
}

function requestRow(r) {
  const p = r.prediction || {}, a = r.assignment;
  return {
    ripe: p.ready_from ? `${p.ready_from} → ${p.ready_to}` : '—',
    harvest: a ? `${a.date} ${time(a.start)} → ${day(a.end)} ${time(a.end)}` : '—',
    combine: a ? `${a.combine_label}${a.combine_ids.length > 1 ? ` (+${a.combine_ids.length - 1})` : ''}` : '—',
    centre: a && a.centre_name ? `${a.centre_name}${a.first_unloading ? ` · unloading ${day(a.first_unloading)} ${time(a.first_unloading)}` : ''}` : '—',
    proof: r.proof_status === 'none' ? '—' : r.proof_status + (r.proof_status === 'required' ? ` (before ${r.proof_deadline})` : ''),
  };
}
async function farmerRequests() {
  const data = await api('GET', '/api/requests?page_size=500');
  const detail = el('div');
  return [
    el('h2', {}, `My harvest requests (${data.total})`),
    table(data.items, [['Request', (r) => r.id], ['Field', (r) => r.field_name], ['Crop', (r) => CROPS[r.crop] || r.crop], ['Status', (r) => r.status],
      ['Our estimate', (r) => requestRow(r).ripe], ['Your date', (r) => show_(r.claimed_date)], ['Proof', (r) => requestRow(r).proof],
      ['Ripe date used', (r) => show_(r.ripe_date_used)], ['Expected t', (r) => show_(r.prediction && r.prediction.expected_tonnes)],
      ['Harvest slot', (r) => requestRow(r).harvest], ['Combine', (r) => requestRow(r).combine], ['Centre', (r) => requestRow(r).centre],
      ['', (r) => el('span', {},
        btn('Details', () => detail.replaceChildren(el('h3', {}, `Request ${r.id}`),
          kv({ status: r.status, notes: r.notes, 'your date': r.claimed_date, proof: r.proof_status, 'ripe date used': r.ripe_date_used }),
          r.assignment ? el('h3', {}, 'Your slot and who to call') : null,
          r.assignment ? kv({ harvest: requestRow(r).harvest, combine: r.assignment.combine_label, 'combine operator': `${show_(r.assignment.operator_name)} · ${show_(r.assignment.operator_phone)}`,
            centre: requestRow(r).centre, 'centre phone': r.assignment.centre_phone }) : null,
          el('h3', {}, 'Timeline'), table(r.timeline, [['Status', (t) => t.status], ['At', (t) => t.at]]))), ' ',
        ['required', 'rejected'].includes(r.proof_status) ? btn('Send proof', () => run(() => proofPanel(r, detail))) : null, ' ',
        ['required', 'rejected', 'expired'].includes(r.proof_status) ? btn('Ask for a visit', () => run(async () => {
          await api('POST', `/api/requests/${r.id}/visit`); await show(S.screen); msg('Visit requested: the harvest office will contact you.');
        })) : null, ' ',
        ['submitted', 'predicted', 'scheduled'].includes(r.status) ? btn('Cancel', () => run(async () => {
          if (!confirm(`Cancel request ${r.id}?`)) return;
          await api('POST', `/api/requests/${r.id}/cancel`); await show(S.screen); msg(`Request ${r.id} cancelled`);
        })) : null)]]),
    detail,
  ];
}

// ---------- everyone ----------
async function notifications() {
  const data = await api('GET', '/api/notifications?page_size=200');
  return [el('h2', {}, `Notifications (${data.unread} unread of ${data.total})`),
    el('div', { class: 'bar' }, btn('Mark all read', () => run(async () => { await api('POST', '/api/notifications/read-all'); await show(S.screen); }))),
    table(data.items, [['At', (n) => n.at.slice(0, 16).replace('T', ' ')],
      ['Title', (n) => (n.type.includes('urgent') ? el('strong', { style: 'color:#b00' }, '⚠ ' + n.title) : n.read ? n.title : el('strong', {}, n.title))],
      ['Message', (n) => n.body],
      ['', (n) => (n.read ? 'read' : btn('Mark read', () => run(async () => { await api('POST', `/api/notifications/${n.id}/read`); await show(S.screen); })))]])];
}
async function profile() {
  const me = await api('GET', '/api/me');
  return [el('h2', {}, 'Profile'), kv(me),
    form([{ name: 'name', label: 'Name', value: me.name }, { name: 'lang', label: 'Language', type: 'select', options: ['ar', 'fr', 'en'], value: me.lang }],
      'Save', async (d) => { S.me = await api('PATCH', '/api/me', d); await show(S.screen); msg('Profile saved'); })];
}

async function contacts() {
  const c = await api('GET', '/api/contacts');
  const o = c.office || {};
  const out = [el('h2', {}, 'Contacts'), el('h3', {}, o.name || 'Harvest office'),
    kv({ phone: o.phone, whatsapp: o.whatsapp, email: o.email, address: o.address, hours: o.hours, note: o.note }),
    el('h3', {}, 'Collection centres'),
    table(c.centres, [['Centre', (x) => x.name], ['Commune', (x) => show_(x.commune)], ['Phone', (x) => show_(x.phone)],
      ['Email', (x) => show_(x.email)], ['Address', (x) => show_(x.address)], ['Hours', (x) => `${x.open_time}–${x.close_time}`]])];
  if (S.me && group() === 'admin') {
    out.push(el('h3', {}, 'Edit the office contacts (centre contacts: Fleet → Centres → Edit)'),
      form(['name', 'phone', 'whatsapp', 'email', 'address', 'hours', 'note'].map((k) => ({ name: k, label: k, value: o[k] || '' })),
        'Save contacts', async (d) => { await api('PUT', '/api/admin/contacts', d); await show(S.screen); msg('Contacts saved'); }));
  }
  return out;
}

async function proofPanel(r, box) {
  const f = await api('GET', `/api/fields/${r.field_id}`);
  const track = [];
  let watch = null;
  const status = el('span', { class: 'muted' }, ' GPS: not recording');
  const startGps = () => {
    if (!navigator.geolocation) { msg('NO_GPS: this browser cannot read the position (use a phone, over https)', true); return; }
    watch = navigator.geolocation.watchPosition((p) => {
      track.push({ lat: p.coords.latitude, lon: p.coords.longitude, t: new Date().toISOString() });
      status.textContent = ` GPS: ${track.length} points`;
    }, (e) => msg('GPS: ' + e.message, true), { enableHighAccuracy: true });
    status.textContent = ' GPS: recording…';
  };
  const demo = el('input', { type: 'checkbox' });
  const kind = el('select', {}, ['video', 'photo', 'report'].map((k) => el('option', { value: k }, k)));
  const file = el('input', { type: 'file', accept: 'video/*', capture: 'environment' });
  kind.addEventListener('change', () => {
    file.accept = { video: 'video/*', photo: 'image/*', report: 'application/pdf,image/*' }[kind.value];
    if (kind.value === 'report') file.removeAttribute('capture'); else file.setAttribute('capture', 'environment');
  });
  const send = btn('Send proof', () => run(async () => {
    if (!file.files[0]) throw new Error('NO_FILE: film the field or choose the file first');
    if (watch !== null) navigator.geolocation.clearWatch(watch);
    let pts = track;
    if (demo.checked) {
      const [lon, lat] = f.centroid.coordinates;
      pts = [0, 1, 2, 3, 4, 5].map((i) => ({ lat: lat + 0.0003 * Math.sin(i), lon: lon + 0.0003 * Math.cos(i), t: new Date().toISOString() }));
    }
    const fd = new FormData();
    fd.append('kind', kind.value); fd.append('file', file.files[0]);
    fd.append('gps_track', JSON.stringify(pts)); fd.append('captured_at', new Date().toISOString());
    const p = await api('POST', `/api/requests/${r.id}/proofs`, fd);
    await show(S.screen); msg(`Proof ${p.id} sent: the harvest office will review it.`);
  }));
  box.replaceChildren(el('h3', {}, `Proof for ${r.field_name}: your date ${r.claimed_date}, our estimate ${r.prediction.ready_from}`),
    el('ol', {}, el('li', {}, 'Stand in your field and press Start GPS.'),
      el('li', {}, 'Film the crop for about 30 seconds (or take a photo, or attach a specialist report).'),
      el('li', {}, 'Press Send proof, within 48 hours of filming. A video or photo is refused if its GPS points are not on your field.')),
    el('div', { class: 'bar' }, btn('Start GPS', startGps), status),
    el('label', {}, demo, ' Demo only: simulate GPS points at the field (a laptop is not in the field)'),
    el('div', { class: 'form' }, el('label', {}, 'Kind', kind), el('label', {}, 'File', file), send));
}

// ---------- drivers ----------
async function driverJobs() {
  const date = S.jobDate || S.today;
  const j = await api('GET', `/api/my/jobs?date=${date}`);
  const shift = (n) => { const d = new Date(date + 'T12:00:00Z'); d.setUTCDate(d.getUTCDate() + n); S.jobDate = d.toISOString().slice(0, 10); show(S.screen); };
  const setStatus = (s, status) => run(async () => {
    const r = await api('POST', `/api/my/jobs/${s.stop_id}/status`, { status });
    await show(S.screen); msg(`Job ${s.seq} marked ${r.status}${r.request_status ? ` (request now ${r.request_status})` : ''}`);
  });
  const vehicle = j.vehicle ? `${j.vehicle.type} ${j.vehicle.label || j.vehicle.id}` : 'no machine linked';
  return [
    el('h2', {}, `My jobs on ${date}`),
    el('div', { class: 'bar' }, btn('◀ Previous day', () => shift(-1)), btn('Today', () => { S.jobDate = S.today; show(S.screen); }), btn('Next day ▶', () => shift(1))),
    el('p', {}, `Machine: ${vehicle} · published plan: ${j.plan_id || 'none yet'}`),
    j.stops.length ? table(j.stops, [['#', (s) => s.seq], ['Field', (s) => `${s.field_name} (${s.field_id})`], ['Start', (s) => time(s.start)], ['End', (s) => time(s.end)],
      ['Travel (min)', (s) => s.travel_in_minutes], ['ha', (s) => s.ha], ['Expected t', (s) => s.expected_tonnes], ['Status', (s) => s.status],
      ['', (s) => el('span', {}, btn('Start', () => setStatus(s, 'started')), ' ', btn('Done', () => setStatus(s, 'done')), ' ', btn('Issue', () => setStatus(s, 'issue')))]])
      : el('p', { class: 'muted' }, S.me.role === 'combine_operator' ? 'No jobs on this day.' : 'Truck and technician jobs arrive in a later step.'),
  ];
}
async function breakdown() {
  return [el('h2', {}, 'Report a breakdown'),
    el('p', { class: 'muted' }, 'Your combine is marked broken; the next plan the dispatcher runs takes it into account.'),
    form([{ name: 'expected_repair_hours', label: 'Expected repair (hours)', type: 'number', value: '24' }, { name: 'note', label: 'Note' }],
      'Report breakdown', async (d) => {
        const r = await api('POST', '/api/my/breakdown', { expected_repair_hours: d.expected_repair_hours ? Number(d.expected_repair_hours) : undefined, note: d.note || undefined });
        msg(`Breakdown recorded as event ${r.event_id}`);
      })];
}

// ---------- admin: plans ----------
async function adminPlans() {
  const list = await api('GET', '/api/admin/plans?page_size=50');
  if (list.items.some((p) => p.status === 'queued' || p.status === 'running')) {
    S.timer = setTimeout(() => { if (S.screen === 'Plans') show('Plans'); }, 3000);
  }
  const view = el('div');
  const k = (p, key) => (p.kpis ? show_(p.kpis[key]) : '—');
  return [
    el('h2', {}, 'Run a plan'),
    el('p', { class: 'muted' }, 'Optimized: about 2–3 minutes (this page refreshes by itself). Baseline = first-come-first-served, a few seconds. '
      + 'Re-plan: starts from the published plan, keeps tomorrow and changes as few slots as possible (events start one automatically).'),
    el('div', { class: 'bar' }, btn('Re-plan the published plan now', () => run(async () => {
      const r = await api('POST', '/api/admin/plans', { mode: 'optimized', replan: true, reason: 'manual re-plan' });
      await show('Plans'); msg(`Re-plan ${r.plan_id} queued (from ${r.parent_plan_id})`);
    }))),
    form([{ name: 'mode', label: 'Mode', type: 'select', options: ['optimized', 'baseline'] },
      { name: 'time_limit_s', label: 'Solver seconds (optional)', type: 'number' },
      { name: 'date_from', label: 'From (optional)', type: 'date' }, { name: 'date_to', label: 'To (optional)', type: 'date' }],
    'Run plan', async (d) => {
      const body = { mode: d.mode };
      if (d.time_limit_s) body.time_limit_s = Number(d.time_limit_s);
      if (d.date_from) body.date_from = d.date_from;
      if (d.date_to) body.date_to = d.date_to;
      const r = await api('POST', '/api/admin/plans', body);
      await show('Plans'); msg(`Plan ${r.plan_id} queued`);
    }),
    el('h2', {}, 'Plans'),
    table(list.items, [['Plan', (p) => p.id], ['Created', (p) => p.created_at.slice(0, 16).replace('T', ' ')],
      ['Kind', (p) => (p.parent_plan_id ? `re-plan of ${p.parent_plan_id}${p.reason ? ` (${p.reason.slice(0, 60)})` : ''}` : p.mode)],
      ['Status', (p) => p.status + (p.error ? ` — ${p.error}` : '')], ['Missed promise', (p) => k(p, 'fields_over_guarantee')],
      ['Grain lost (t)', (p) => k(p, 'expected_loss_t')], ['Road km', (p) => k(p, 'combine_transfer_km')],
      ['Centre queue (h)', (p) => k(p, 'truck_queue_hours')],
      ['Changes', (p) => (p.diff_summary ? `${p.diff_summary.unchanged} same, ${p.diff_summary.earlier + p.diff_summary.later} moved, ${p.diff_summary.combine_changed} other combine` : '—')],
      ['Published', (p) => (p.published ? 'yes' : 'no')],
      ['', (p) => (p.status !== 'done' ? '' : el('span', {},
        btn('View', () => run(() => viewPlan(p, view))), ' ',
        p.published ? null : btn('Publish', () => run(async () => {
          const r = await api('POST', `/api/admin/plans/${p.id}/publish`);
          await show('Plans'); msg(`Published ${r.plan_id}: ${r.requests_scheduled} requests scheduled, ${r.farmers_notified} farmers notified`);
        }))))]]),
    view,
  ];
}

async function viewPlan(p, view) {
  const body = el('div');
  const tab = (label, fn) => btn(label, () => run(async () => body.replaceChildren(...[].concat(await fn()))));
  view.replaceChildren(el('h2', {}, `Plan ${p.id} (${p.mode})`),
    el('div', { class: 'bar' }, tab('Scorecard', () => [kv(p.kpis), el('h3', {}, 'Solver'), kv(p.solver)]),
      tab('Combine timetable', () => timetable(p)), tab('Field assignments', () => assignments(p)), tab('Combine positions', () => positions(p)),
      tab('Centre slots', () => centreSlots(p)), p.parent_plan_id ? tab('What changed', () => planDiff(p)) : null),
    body);
  body.replaceChildren(kv(p.kpis), el('h3', {}, 'Solver'), kv(p.solver));
}
async function timetable(p) {
  const s = await api('GET', `/api/admin/plans/${p.id}/combine-schedule`);
  const out = el('div');
  const draw = (cid) => {
    const c = s.combines.find((x) => x.combine_id === cid);
    out.replaceChildren(table(c.items, [['Date', (i) => i.date], ['Start', (i) => time(i.start)], ['End', (i) => time(i.end)], ['Field', (i) => i.field_id],
      ['Travel (min)', (i) => i.travel_in_minutes], ['ha', (i) => i.ha], ['Expected t', (i) => i.expected_tonnes], ['Days late', (i) => i.days_late]]));
  };
  const pick = el('select', { onchange: (e) => draw(e.target.value) }, s.combines.map((c) => el('option', { value: c.combine_id }, `${c.label} (${c.items.length} jobs)`)));
  draw(s.combines[0].combine_id);
  return [el('label', {}, 'Combine ', pick), out];
}
async function centreSlots(p, date) {
  const r = await api('GET', `/api/admin/plans/${p.id}/centre-slots${date ? `?date=${date}` : ''}`);
  const all = r.centres.flatMap((c) => c.slots);
  const days = [...new Set(all.map((x) => x.start.slice(0, 10)))].sort();
  const pick = date || days[0];
  const out = el('div');
  const draw = async (d) => {
    const r2 = await api('GET', `/api/admin/plans/${p.id}/centre-slots?date=${d}`);
    out.replaceChildren(...r2.centres.map((c) => el('div', {},
      el('h3', {}, `${c.name}: ${c.loads} loads, ${c.tonnes} t, ${c.bays} bays`),
      table(c.slots, [['Bay', (x) => x.bay], ['Unloading', (x) => `${time(x.start)}–${time(x.end)}`], ['Arrives', (x) => time(x.arrival)],
        ['Wait (min)', (x) => x.wait_minutes], ['Field', (x) => x.field_id], ['Combine', (x) => x.combine_id], ['t', (x) => x.tonnes], ['km', (x) => x.km]]))));
  };
  const sel = el('select', { onchange: (e) => run(() => draw(e.target.value)) }, days.map((d) => el('option', { value: d }, d)));
  if (pick) { sel.value = pick; await draw(pick); }
  return [el('p', { class: 'muted' }, 'Each truckload of grain gets a centre and an unloading appointment (bay, time). Enough trucks are assumed.'),
    el('label', {}, 'Day ', sel), out];
}
async function planDiff(p) {
  const d = await api('GET', `/api/admin/plans/${p.id}/diff`);
  return [el('h3', {}, `Compared with ${d.against}`), kv(d.summary), el('h3', {}, 'Scorecard change (this plan minus the previous)'), kv(d.kpi_delta),
    el('h3', {}, `Fields whose slot changed (${d.changes.length})`),
    table(d.changes, [['Field', (x) => x.field_id], ['Change', (x) => x.change], ['Before', (x) => (x.before ? `${x.before.date} ${time(x.before.start)} ${x.before.combine_id}` : '—')],
      ['After', (x) => (x.after ? `${x.after.date} ${time(x.after.start)} ${x.after.combine_id}` : '—')], ['Days moved', (x) => show_(x.days_moved)]])];
}
async function assignments(p) {
  const a = await api('GET', `/api/admin/plans/${p.id}/field-assignments`);
  const rows = Object.entries(a.fields).sort((x, y) => (x[1].dates[0] || '').localeCompare(y[1].dates[0] || ''));
  return table(rows, [['Field', (r) => r[0]], ['Combines', (r) => r[1].combine_ids.join(', ')], ['Days', (r) => r[1].dates.join(', ')], ['ha', (r) => r[1].ha]]);
}
async function positions(p) {
  const loc = (await api('GET', `/api/admin/plans/${p.id}/combine-locations`)).combines;
  const ids = Object.keys(loc).sort();
  const dates = [...new Set(ids.flatMap((c) => Object.keys(loc[c])))].sort();
  return table(dates, [['Date', (d) => d], ...ids.map((c) => [c, (d) => loc[c][d] || ''])]);
}

// ---------- admin: requests ----------
async function adminRequests() {
  const f = S.reqFilter, size = 50;
  const q = new URLSearchParams({ page: S.reqPage, page_size: size });
  for (const [k, v] of Object.entries(f)) if (v) q.set(k, v);
  const data = await api('GET', `/api/admin/requests?${q}`);
  const pages = Math.max(1, Math.ceil(data.total / size));
  return [
    el('h2', {}, 'All harvest requests'),
    form([{ name: 'status', label: 'Status', type: 'select', options: REQUEST_STATUSES, value: f.status },
      { name: 'crop', label: 'Crop', type: 'select', options: [['', '(any)'], ...Object.entries(CROPS)], value: f.crop },
      { name: 'date_from', label: 'Submitted from', type: 'date', value: f.date_from }, { name: 'date_to', label: 'Submitted to', type: 'date', value: f.date_to }],
    'Filter', async (d) => { S.reqFilter = d; S.reqPage = 1; await show(S.screen); }),
    el('div', { class: 'bar' }, btn('◀ Previous', () => { if (S.reqPage > 1) { S.reqPage -= 1; show(S.screen); } }),
      el('span', {}, ` page ${S.reqPage} / ${pages} · ${data.total} requests `),
      btn('Next ▶', () => { if (S.reqPage < pages) { S.reqPage += 1; show(S.screen); } })),
    table(data.items, [['Request', (r) => r.id], ['Farmer', (r) => r.farmer_id], ['Field', (r) => r.field_name], ['Crop', (r) => CROPS[r.crop] || r.crop],
      ['Submitted', (r) => r.submitted_at.slice(0, 16).replace('T', ' ')], ['Status', (r) => r.status], ['Ripe window', (r) => requestRow(r).ripe],
      ['Expected t', (r) => show_(r.prediction && r.prediction.expected_tonnes)], ['Harvest slot', (r) => requestRow(r).harvest], ['Combine', (r) => requestRow(r).combine]]),
  ];
}

// ---------- admin: fleet ----------
const POINT = { type: 'Point', coordinates: [5.41, 36.19] };
// ---------- plain forms for a non-technical office ----------
const num = (v) => (v === '' || v === null || v === undefined ? undefined : Number(v));
// small map to pick a place: click on the map, the marker moves there
function placePicker(lonlat, near) {
  const box = el('div', { class: 'picker', dir: 'ltr', 'data-noi18n': '' });
  const lon = el('input', { type: 'hidden', name: 'lon', value: lonlat ? lonlat[0] : '' });
  const lat = el('input', { type: 'hidden', name: 'lat', value: lonlat ? lonlat[1] : '' });
  const wrap = el('label', { class: 'picker-wrap' }, 'Place (click on the map)', box, lon, lat);
  setTimeout(() => {
    if (!window.L) return;
    const start = lonlat ? [lonlat[1], lonlat[0]] : near || [36.2, 5.4];
    const m = L.map(box).setView(start, lonlat ? 12 : 9);
    baseLayers(m);
    const mk = L.marker(start, { draggable: true }).addTo(m);
    const set = (ll) => { mk.setLatLng(ll); lon.value = ll.lng.toFixed(5); lat.value = ll.lat.toFixed(5); };
    if (!lonlat) set(L.latLng(start));
    m.on('click', (e) => set(e.latlng)); mk.on('dragend', () => set(mk.getLatLng()));
    setTimeout(() => m.invalidateSize(), 250);
  }, 0);
  return wrap;
}
const NEW_DEFAULTS = { capacity_ha_per_day: 12, grain_tank_t: 6, capacity_t: 20, bays: 2, unload_minutes: 10, open_time: '07:00', close_time: '20:00', storage_capacity_t: 20000 };
const OWNERS = [['oaic', 'OAIC'], ['ccls', 'CCLS'], ['agrodrive', 'AgroDrive'], ['private', 'Private owner']];
const ROLES = [['farmer', 'Farmer'], ['combine_operator', 'Combine operator'], ['dispatcher', 'Dispatcher'], ['admin', 'Administrator'], ['truck_driver', 'Truck driver']];
const LANGS = [['ar', 'العربية'], ['fr', 'Français'], ['en', 'English']];
const label = (list, v) => (list.find((x) => x[0] === v) || [v, v])[1];
const FLEET = {
  combines: { label: 'Combines', new: 'New combine', map: 'position',
    cols: [['Name', (r) => r.label], ['Owner', (r) => label(OWNERS, r.owner_type)], ['Home commune', (r) => show_(r.home_commune)],
      ['Hectares per day', (r) => r.capacity_ha_per_day], ['Status', (r) => r.status]],
    fields: [['label', 'Name', 'text'], ['owner_type', 'Owner', OWNERS], ['home_commune', 'Home commune', 'text'],
      ['capacity_ha_per_day', 'Hectares per day', 'number'], ['grain_tank_t', 'Grain tank (t)', 'number']] },
  trucks: { label: 'Trucks', new: 'New truck', map: 'position',
    cols: [['Plate', (r) => r.plate], ['Owner', (r) => label(OWNERS, r.owner_type)], ['Capacity (t)', (r) => r.capacity_t], ['Status', (r) => r.status]],
    fields: [['plate', 'Plate', 'text'], ['owner_type', 'Owner', OWNERS], ['capacity_t', 'Capacity (t)', 'number']] },
  centres: { label: 'Centres', new: 'New centre', map: 'position',
    cols: [['Name', (r) => r.name], ['Commune', (r) => show_(r.commune)], ['Unloading bays', (r) => r.bays], ['Hours', (r) => `${r.open_time}–${r.close_time}`], ['Phone', (r) => show_(r.phone)]],
    fields: [['name', 'Name', 'text'], ['commune', 'Commune', 'text'], ['bays', 'Unloading bays', 'number'], ['unload_minutes', 'Minutes to unload a truck', 'number'],
      ['open_time', 'Opens at', 'time'], ['close_time', 'Closes at', 'time'], ['storage_capacity_t', 'Storage capacity (t)', 'number'],
      ['phone', 'Phone', 'text'], ['email', 'Email', 'text'], ['address', 'Address', 'text']] },
  users: { label: 'Users', new: 'New user',
    cols: [['Name', (r) => r.name], ['Phone', (r) => r.phone], ['Role', (r) => label(ROLES, r.role)], ['Language', (r) => label(LANGS, r.lang)]],
    fields: [['name', 'Name', 'text'], ['phone', 'Phone', 'text'], ['role', 'Role', ROLES], ['lang', 'Language', LANGS], ['password', 'Password (6+ characters)', 'password']] },
};
function fleetForm(res, item, near) {
  const spec = FLEET[res];
  const fields = spec.fields.filter(([k]) => !(item && k === 'password')).map(([k, l, t]) => (Array.isArray(t)
    ? { name: k, label: l, type: 'select', options: t, value: item ? item[k] : t[0][0] }
    : { name: k, label: l, type: t, value: item ? item[k] ?? '' : (NEW_DEFAULTS[k] ?? ''), step: t === 'number' ? 'any' : undefined }));
  const f = form(fields, item ? 'Save' : 'Add', async (d) => {
    const body = {};
    for (const [k, , t] of spec.fields) {
      if (!(k in d) || (item && d[k] === String(item[k] ?? ''))) continue;
      if (d[k] === '' && item) continue;
      body[k] = t === 'number' ? num(d[k]) : d[k];
    }
    if (spec.map && d.lon && d.lat) {
      const p = { type: 'Point', coordinates: [Number(d.lon), Number(d.lat)] };
      const old = item && item[spec.map];
      if (!old || old.coordinates[0] !== p.coordinates[0] || old.coordinates[1] !== p.coordinates[1]) body[spec.map] = p;
    }
    if (item) { await api('PATCH', `/api/admin/${res}/${item.id}`, body); msg(I18N.tr('Saved')); }
    else { const r = await api('POST', `/api/admin/${res}`, body); msg(`${I18N.tr('Added')}: ${r.id}`); }
    await show(S.screen);
  });
  if (spec.map) f.insertBefore(placePicker(item && item[spec.map] ? item[spec.map].coordinates : null, near), f.lastChild);
  return f;
}
async function adminFleet() {
  if (!FLEET[S.fleet]) S.fleet = 'combines';
  const res = S.fleet, spec = FLEET[res];
  const data = await api('GET', `/api/admin/${res}?page_size=500`);
  const pts = data.items.map((r) => r[spec.map]).filter(Boolean).map((p) => p.coordinates);
  const near = pts.length ? [pts.reduce((a, p) => a + p[1], 0) / pts.length, pts.reduce((a, p) => a + p[0], 0) / pts.length] : null;
  const editor = el('div', { class: 'editor' });
  const open = (item) => { editor.replaceChildren(el('h3', {}, item ? `${I18N.tr('Edit')}: ${item.label || item.name || item.plate}` : spec.new), fleetForm(res, item, near),
    btn('Cancel', () => editor.replaceChildren())); editor.scrollIntoView({ behavior: 'smooth' }); };
  return [
    el('div', { class: 'bar' }, Object.entries(FLEET).map(([k, v]) => btn(v.label, () => { S.fleet = k; show(S.screen); }, k === res ? 'active' : null))),
    el('h2', {}, `${I18N.tr(spec.label)} (${data.total})`),
    el('div', { class: 'bar' }, btn(`+ ${I18N.tr(spec.new)}`, () => open(null), 'primary')),
    editor,
    table(data.items, [...spec.cols, ['', (r) => el('span', {}, btn('Edit', () => open(r)), ' ',
      btn('Delete', () => run(async () => {
        if (!confirm(`${I18N.tr('Delete')} ${r.label || r.name || r.plate}?`)) return;
        await api('DELETE', `/api/admin/${res}/${r.id}`); await show(S.screen); msg(I18N.tr('Deleted'));
      })))]]),
  ];
}

// ---------- admin: registrations (farmers register themselves; the office reads their forms) ----------
async function adminRegistrations() {
  const [fields, users, reqs] = await Promise.all([api('GET', '/api/fields?page_size=1000'), api('GET', '/api/admin/users?page_size=1000'),
    api('GET', '/api/admin/requests?page_size=1000').catch(() => ({ items: [] }))]);
  const who = Object.fromEntries(users.items.map((u) => [u.id, u]));
  const reqOf = Object.fromEntries(reqs.items.map((r) => [r.field_id, r]));
  const deadline = `${(S.today || '2026').slice(0, 4)}-03-31`;
  const rows = fields.items.map((f) => ({ f, u: who[f.owner_id] || {}, r: reqOf[f.id], promise: f.registered_at <= deadline }))
    .sort((a, b) => (b.f.registered_at || '').localeCompare(a.f.registered_at || ''));
  const st = S.reg || (S.reg = { q: '', crop: '', promise: '' });
  const detail = el('div', { class: 'editor' });
  const list = el('div');
  const open = ({ f, u, r, promise }) => {
    const small = f.area_ha <= 10;
    const mapBox = el('div', { class: 'picker', dir: 'ltr', 'data-noi18n': '' });
    detail.replaceChildren(
      el('div', { class: 'formhead' }, el('h3', {}, f.name), btn('Close', () => detail.replaceChildren())),
      el('div', { class: 'formgrid' },
        el('div', {}, el('h4', {}, 'Farmer'), kvList([['Name', u.name], ['Phone', u.phone], ['Language', label(LANGS, u.lang)]])),
        el('div', {}, el('h4', {}, 'Field'), kvList([['Commune', f.commune], ['Crop', I18N.tr(CROPS[f.crop] || f.crop)], ['Variety', f.variety],
          ['Area (ha)', f.area_ha], ['Sowing date', f.sowing_date], ['Irrigated', I18N.tr(f.irrigated ? 'yes' : 'no')]])),
        el('div', {}, el('h4', {}, 'Registration'), kvList([['Registered', f.registered_at],
          ['Harvest-date promise', promise ? `${I18N.tr('yes')} · ${small ? 5 : 10} ${I18N.tr('days after ripe')}` : I18N.tr('no (registered after 31 March)')],
          ['Harvest request', r ? statusWord(r.status) : I18N.tr('not yet')], ['Our estimate', r && r.prediction ? `${r.prediction.ready_from} → ${r.prediction.ready_to}` : '—'],
          ["Farmer's date", r && r.claimed_date]]))),
      el('h4', {}, 'Location'), mapBox);
    setTimeout(() => {
      if (!window.L) return;
      const ll = [f.centroid.coordinates[1], f.centroid.coordinates[0]];
      const m = L.map(mapBox).setView(ll, 13); baseLayers(m);
      L.circleMarker(ll, { radius: 9, color: '#8a5c17', fillColor: '#d9a441', fillOpacity: 0.9 }).addTo(m);
      setTimeout(() => m.invalidateSize(), 250);
    }, 0);
    detail.scrollIntoView({ behavior: 'smooth' });
  };
  const draw = () => {
    const q = st.q.trim().toLowerCase();
    const shown = rows.filter(({ f, u, promise }) => (!st.crop || f.crop === st.crop) && (!st.promise || String(promise) === st.promise)
      && (!q || [u.name, u.phone, f.name, f.commune].some((x) => (x || '').toLowerCase().includes(q))));
    list.replaceChildren(el('p', { class: 'muted' }, `${shown.length} / ${rows.length}`),
      table(shown.slice(0, 300), [['Registered', ({ f }) => f.registered_at], ['Farmer', ({ u }) => el('span', {}, el('strong', {}, u.name || '—'), el('br'), el('small', { class: 'muted', dir: 'ltr' }, u.phone || ''))],
        ['Field', ({ f }) => f.name], ['Commune', ({ f }) => f.commune], ['Crop', ({ f }) => I18N.tr(CROPS[f.crop] || f.crop)], ['Area (ha)', ({ f }) => f.area_ha],
        ['Promise', ({ promise }) => el('span', { class: `delta ${promise ? 'good' : 'bad'}` }, I18N.tr(promise ? 'yes' : 'no'))],
        ['Harvest request', ({ r }) => (r ? statusWord(r.status) : '—')], ['', (x) => btn('View form', () => open(x))]]));
  };
  const search = el('input', { type: 'search', placeholder: 'Search a farmer, phone, field or commune', value: st.q, oninput: (e) => { st.q = e.target.value; draw(); } });
  const crop = el('select', { onchange: (e) => { st.crop = e.target.value; draw(); } }, [['', '(any)'], ...Object.entries(CROPS)].map(([v, l]) => { const o = el('option', { value: v }, l); if (v === st.crop) o.selected = true; return o; }));
  const prom = el('select', { onchange: (e) => { st.promise = e.target.value; draw(); } }, [['', '(any)'], ['true', 'With promise'], ['false', 'Without promise']].map(([v, l]) => { const o = el('option', { value: v }, l); if (v === st.promise) o.selected = true; return o; }));
  draw();
  return [el('h2', {}, 'Registrations'),
    el('p', { class: 'muted' }, 'Farmers register their fields themselves in the app. Here you can read every registration form. Fields registered before 31 March get the harvest-date promise.'),
    el('div', { class: 'form' }, el('label', { class: 'grow' }, 'Search', search), el('label', {}, 'Crop', crop), el('label', {}, 'Harvest-date promise', prom)),
    detail, list];
}
const STATUS_WORDS = { submitted: 'Submitted', predicted: 'Estimated', scheduled: 'Scheduled', in_progress: 'Being harvested', harvested: 'Harvested', cancelled: 'Cancelled' };
const statusWord = (x) => I18N.tr(STATUS_WORDS[x] || x);
function kvList(pairs) {
  return el('dl', { class: 'kvl' }, ...pairs.flatMap(([k, v]) => [el('dt', {}, k), el('dd', {}, v === undefined || v === null || v === '' ? '—' : String(v))]));
}

// ---------- admin: events (plain form) ----------
const EVENT_KINDS = [['storm_forecast', 'Storm or heavy rain'], ['combine_breakdown', 'A combine broke down'], ['combine_repaired', 'A combine is repaired'], ['centre_closed', 'A collection centre is closed']];
const SEVERITY = [['high', 'Strong (no harvest that day)'], ['medium', 'Medium'], ['low', 'Light']];
async function adminEvents() {
  const [list, combines, centres, sets] = await Promise.all([api('GET', '/api/admin/events?page_size=200'), api('GET', '/api/admin/combines?page_size=500'),
    api('GET', '/api/admin/centres?page_size=100'), api('GET', '/api/admin/scenarios').catch(() => [])]);
  const wilaya = ((sets.find((x) => x.current) || {}).params || {}).wilaya_code || S.me.wilaya_code || 19;
  const cName = Object.fromEntries(combines.items.map((c) => [c.id, c.label])), ctrName = Object.fromEntries(centres.items.map((c) => [c.id, c.name]));
  const day = S.today || new Date().toISOString().slice(0, 10);
  const fieldsFor = (t) => ({
    storm_forecast: [{ name: 'date', label: 'Day of the storm', type: 'date', value: day }, { name: 'severity', label: 'Strength', type: 'select', options: SEVERITY }],
    combine_breakdown: [{ name: 'combine_id', label: 'Which combine', type: 'select', options: combines.items.map((c) => [c.id, c.label]) },
      { name: 'date', label: 'From', type: 'date', value: day }, { name: 'repair_days', label: 'Days to repair', type: 'number', value: '2' }],
    combine_repaired: [{ name: 'combine_id', label: 'Which combine', type: 'select', options: combines.items.map((c) => [c.id, c.label]) }],
    centre_closed: [{ name: 'centre_id', label: 'Which centre', type: 'select', options: centres.items.map((c) => [c.id, c.name]) },
      { name: 'date', label: 'Day', type: 'date', value: day }],
  }[t]);
  const box = el('div');
  const kind = el('select', { onchange: () => draw() }, EVENT_KINDS.map(([v, l]) => el('option', { value: v }, l)));
  const draw = () => box.replaceChildren(form(fieldsFor(kind.value), 'Record event', async (d) => {
    const payload = { ...d };
    if (payload.repair_days) payload.repair_days = Number(payload.repair_days);
    if (kind.value === 'storm_forecast') payload.wilaya_codes = [wilaya];
    const r = await api('POST', '/api/admin/events', { type: kind.value, payload });
    await show(S.screen);
    msg(I18N.tr(r.replan_id ? 'Event recorded. A new plan is being prepared: open Plans, check "What changed", then publish it.'
      : 'Event recorded. It will be used by the next plan (publish a plan first to get automatic re-plans).'));
  }));
  draw();
  const what = (e) => {
    const p = e.payload || {};
    if (e.type === 'storm_forecast') return `${I18N.tr('Storm')} · ${p.date} · ${I18N.tr(label(SEVERITY, p.severity || 'high'))}`;
    if (e.type === 'combine_breakdown') return `${cName[p.combine_id] || p.combine_id} · ${I18N.tr('from')} ${p.date} · ${p.repair_days} ${I18N.tr('days')}`;
    if (e.type === 'combine_repaired') return cName[p.combine_id] || p.combine_id;
    if (e.type === 'centre_closed') return `${ctrName[p.centre_id] || p.centre_id} · ${p.date}`;
    return '';
  };
  return [el('h2', {}, 'Record an event'),
    el('p', { class: 'muted' }, 'A storm makes its day too wet to harvest; a breakdown removes the combine for its repair days. Each event re-plans the published plan automatically.'),
    el('div', { class: 'form' }, el('label', {}, 'What happened?', kind)), box,
    el('h2', {}, `Events (${list.total})`),
    table(list.items, [['When', (e) => e.at.slice(0, 16).replace('T', ' ')], ['What happened', (e) => label(EVENT_KINDS, e.type)], ['Details', what],
      ['New plan', (e) => show_(e.replan_id)]])];
}

// ---------- admin: live map ----------
// real map (Leaflet + OpenStreetMap/CARTO tiles; markers still show without internet)
const KIND = { combine: ['#d9480f', 'Combines', 8], truck: ['#1c7ed6', 'Trucks', 4], centre: ['#2f7a4a', 'Centres', 11], field: ['#d9a441', 'Fields', 4] };
// background maps: street map first; if its tiles fail (blocked network or browser), switch to the next one
function baseLayers(map) {
  const mk = (url, attribution, extra) => L.tileLayer(url, { maxZoom: 18, attribution, ...extra });
  const bases = {
    [I18N.tr('Map')]: mk('https://tile.openstreetmap.org/{z}/{x}/{y}.png', '&copy; OpenStreetMap contributors'),
    [I18N.tr('Satellite')]: mk('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}', 'Imagery &copy; Esri'),
    [I18N.tr('Light map')]: mk('https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png', '&copy; OpenStreetMap contributors &copy; CARTO', { subdomains: 'abcd' }),
  };
  const order = Object.values(bases);
  let i = 0, fails = 0;
  const use = (k) => { order[k].addTo(map); order[k].on('tileerror', () => {
    if (++fails >= 4 && i < order.length - 1 && map.hasLayer(order[i])) { map.removeLayer(order[i]); fails = 0; use(++i); } }); };
  use(0);
  return bases;
}
function realMap(box, groups) {
  if (!window.L) { box.textContent = 'Map library not loaded'; return; }
  const map = L.map(box, { zoomControl: true, scrollWheelZoom: true });
  const bases = baseLayers(map);
  const overlays = {}, all = [];
  for (const [kind, items] of Object.entries(groups)) {
    const [color, label, r] = KIND[kind];
    const layer = L.layerGroup(items.map(([lat, lon, html]) => {
      all.push([lat, lon]);
      return L.circleMarker([lat, lon], { radius: r, color: kind === 'field' ? '#8a5c17' : '#fff', weight: kind === 'field' ? 1 : 2,
        fillColor: color, fillOpacity: kind === 'field' ? 0.75 : 0.95 }).bindPopup(html);
    }));
    if (kind !== 'truck') layer.addTo(map);
    overlays[`<span style="color:${color}">●</span> ${I18N.tr(label)} (${items.length})`] = layer;
  }
  L.control.layers(bases, overlays, { collapsed: false }).addTo(map);
  if (all.length) map.fitBounds(all, { padding: [30, 30] }); else map.setView([36.2, 5.4], 9);
  setTimeout(() => map.invalidateSize(), 300);
}
async function adminLive() {
  const [fc, fields] = await Promise.all([api('GET', '/api/admin/live'), api('GET', '/api/fields?page_size=500').catch(() => ({ items: [] }))]);
  const feats = fc.features;
  const esc = (t) => String(t ?? '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const groups = { field: [], centre: [], combine: [], truck: [] };
  for (const f of fields.items || []) {
    const [lon, lat] = f.centroid.coordinates;
    groups.field.push([lat, lon, `<b>${esc(f.name)}</b><br>${esc(I18N.tr(CROPS[f.crop] || f.crop))} · ${esc(f.area_ha)} ha<br>${esc(f.commune)}`]);
  }
  for (const f of feats) {
    const [lon, lat] = f.geometry.coordinates, p = f.properties;
    if (groups[p.kind]) groups[p.kind].push([lat, lon, `<b>${esc(p.label)}</b><br>${esc(p.id)}${p.status ? ' · ' + esc(I18N.tr(p.status)) : ''}`]);
  }
  const box = el('div', { class: 'realmap', dir: 'ltr', 'data-noi18n': '' });
  setTimeout(() => realMap(box, groups), 0);
  return [el('h2', {}, 'Live map (positions as last reported)'),
    el('div', { class: 'bar' }, btn('Refresh', () => show(S.screen))),
    box,
    el('h3', {}, 'Machines and centres'),
    table(feats, [['Kind', (f) => f.properties.kind], ['Id', (f) => f.properties.id], ['Name', (f) => f.properties.label],
      ['Status', (f) => show_(f.properties.status)], ['Position', (f) => f.geometry.coordinates.join(', ')]])];
}

// ---------- admin: proofs ----------
async function adminProofs() {
  const status = S.proofStatus ?? 'pending';
  const data = await api('GET', `/api/admin/proofs?page_size=200${status ? `&status=${status}` : ''}`);
  const viewer = el('div');
  const showFile = (x) => run(async () => {
    const r = await fetch(`/api/admin/proofs/${x.id}/file`, { headers: { Authorization: 'Bearer ' + S.token } });
    if (!r.ok) throw new Error('FILE_NOT_FOUND: no file for this proof');
    const url = URL.createObjectURL(await r.blob());
    const media = (x.content_type || '').startsWith('video/') ? el('video', { src: url, controls: true, width: 480 })
      : (x.content_type || '').startsWith('image/') ? el('img', { src: url, width: 480 }) : el('a', { href: url, target: '_blank' }, 'Open the report');
    viewer.replaceChildren(el('h3', {}, `${x.kind} for ${x.field_name} (farmer ${x.farmer_name}, ${x.farmer_phone})`), media,
      kv({ 'claimed date': x.claimed_date, 'GPS points': x.gps_points, checks: x.checks, captured: x.captured_at }));
  });
  const decide = (x) => form([{ name: 'ripe_date', label: 'Ripe from (accept)', type: 'date', value: x.claimed_date }, { name: 'note', label: 'Note to the farmer' }],
    'Accept', async (d) => { await api('POST', `/api/admin/proofs/${x.id}/decision`, { decision: 'accept', ripe_date: d.ripe_date || undefined, note: d.note || undefined }); await show(S.screen); msg(`Proof ${x.id} accepted`); });
  return [
    el('h2', {}, 'Proofs for claimed dates'),
    el('p', { class: 'muted' }, 'A farmer whose date is much earlier than our estimate sends a GPS video or photo (checked automatically: on the field, recent), a specialist report, or asks for a visit. Accepting replaces the estimate in the next plans.'),
    el('div', { class: 'bar' }, ['pending', 'accepted', 'rejected', ''].map((st) => btn(st || 'all', () => { S.proofStatus = st; show(S.screen); }, st === status ? 'active' : null))),
    table(data.items, [['Proof', (x) => x.id + (x.reason === 'spot_check' ? ' (spot check)' : '')], ['Kind', (x) => x.kind], ['Field', (x) => `${x.field_name} (${x.field_id})`],
      ['Farmer', (x) => `${x.farmer_name} · rejections ${x.farmer_rejections}`], ['Claimed date', (x) => show_(x.claimed_date)],
      ['Checks', (x) => (x.checks && x.checks.gps_points !== undefined ? `GPS ${x.checks.gps_points} pts, ${Math.round(100 * x.checks.inside_share)}% on field, ${show_(x.checks.age_hours)} h old` : '—')],
      ['Status', (x) => x.status + (x.note ? ` — ${x.note}` : '')],
      ['', (x) => el('span', {}, x.has_file ? btn('View file', () => showFile(x)) : null,
        x.status === 'pending' ? decide(x) : null,
        x.status === 'pending' ? btn('Reject', () => run(async () => {
          const note = prompt('Reason for the farmer (optional)') || undefined;
          await api('POST', `/api/admin/proofs/${x.id}/decision`, { decision: 'reject', note }); await show(S.screen); msg(`Proof ${x.id} rejected`);
        })) : null)]]),
    viewer];
}

// ---------- admin: simulator ----------
const SIM_KEYS = ['fields_over_guarantee', 'days_over_guarantee_total', 'expected_loss_t', 'expected_loss_usd', 'avg_wait_small_farm_days',
  'combine_idle_hours', 'combine_transfer_km', 'truck_queue_hours', 'truck_km', 'fields_with_claims', 'replies_not_ripe', 'guess_mean_error_days'];
const MEASURES = [ // key, label, lower is better?
  ['fields_over_guarantee', 'Fields that missed the promise', true], ['days_over_guarantee_total', 'Days late beyond the promise (total)', true],
  ['expected_loss_t', 'Grain lost (t)', true], ['expected_loss_usd', 'Value of grain lost (USD)', true],
  ['avg_wait_small_farm_days', 'Average wait of small farms (days)', true], ['combine_idle_hours', 'Wasted combine hours', true],
  ['combine_transfer_km', 'Combine road km', true], ['truck_queue_hours', 'Truck waiting at centres (h)', true], ['truck_km', 'Truck km', true],
  ['fields_with_claims', 'Fields where the farmer claimed a date', null], ['replies_not_ripe', "Farmers' replies: not ripe yet", null],
  ['guess_mean_error_days', 'Average error of our estimate (days)', null]];
const simName = (x) => `${x.id} · ${x.policy === 'baseline' ? 'first come first served' : x.real_queue ? 'optimized + real queue' : 'optimized (estimates only)'} · seed ${x.seed}`;
function comparison(c) {
  const better = (k, low) => {
    const d = c.delta[k];
    if (low === null || !d) return '';
    return (d < 0) === low ? 'good' : 'bad';
  };
  const pct = (k) => (c.a.kpis[k] ? `${c.delta[k] > 0 ? '+' : ''}${Math.round((100 * c.delta[k]) / c.a.kpis[k])}%` : '');
  return [el('h3', {}, `A = ${simName(c.a)}`), el('h3', {}, `B = ${simName(c.b)}`),
    table(MEASURES.filter(([k]) => k in c.delta), [['Measure', ([, l]) => l], ['A', ([k]) => c.a.kpis[k]], ['B', ([k]) => c.b.kpis[k]],
      ['B − A', ([k, , low]) => el('span', { class: `delta ${better(k, low)}` }, `${c.delta[k] > 0 ? '+' : ''}${c.delta[k]} ${pct(k)}`)]]),
    el('p', { class: 'muted' }, 'Green: B is better. Red: B is worse. Both runs are scored against the same hidden truth when they use the same seed.')];
}
// accumulated impact across every wilaya and season compared (kept when the dataset changes)
async function impactPanel() {
  const im = await api('GET', '/api/admin/impact');
  const box = el('section', { class: 'impact' });
  const fmt = (n, d = 0) => (n === null || n === undefined ? '—' : Number(n).toLocaleString(I18N.lang === 'ar' ? 'ar-DZ' : I18N.lang, { maximumFractionDigits: d }));
  const sign = (n) => (n > 0 ? 'good' : n < 0 ? 'bad' : '');
  const usd = (n) => `${n < 0 ? '-' : ''}$${fmt(Math.abs(n))}`;
  if (!im.seasons) {
    box.append(el('h2', {}, 'Impact across all wilayas'),
      el('p', { class: 'muted' }, 'Run "First come first served vs Sanabil" on one or more wilayas (Settings → Demo datasets): every comparison is added here, even after you switch wilaya.'));
    return box;
  }
  const big = (n, t, cls) => el('div', { class: `stat ${cls || ''}` }, el('strong', {}, n), el('span', {}, t));
  const sv = im.saved;
  const scaleIn = el('input', { type: 'number', value: S.scaleHa || 3000000, step: 10000, min: 0 });
  const proj = el('div', { class: 'stats' });
  const drawProj = () => {
    const ha = Number(scaleIn.value || 0); S.scaleHa = ha;
    const k = ha / 1000, r = im.saved_per_1000_ha;
    proj.replaceChildren(big(fmt(r.expected_loss_t * k), 'Tonnes of grain saved', sign(r.expected_loss_t)),
      big(usd(r.expected_loss_usd * k), 'Value saved (USD)', sign(r.expected_loss_usd)),
      big(fmt(r.days_over_guarantee_total * k), 'Days late avoided', sign(r.days_over_guarantee_total)),
      big(fmt(r.combine_transfer_km * k), 'Combine road km saved', sign(r.combine_transfer_km)));
  };
  scaleIn.addEventListener('input', drawProj); drawProj();
  box.append(el('div', { class: 'formhead' }, el('h2', {}, 'Impact across all wilayas'),
      btn('Clear history', () => run(async () => { if (!confirm(I18N.tr('Clear the impact history?'))) return; await api('DELETE', '/api/admin/impact'); await show(S.screen); }))),
    el('p', { class: 'muted' }, `${im.seasons} ${I18N.tr('seasons compared')} · ${im.wilayas.join(', ')} · ${fmt(im.area_ha)} ha · ${fmt(im.fields)} ${I18N.tr('fields')}`),
    el('div', { class: 'stats' }, big(fmt(sv.expected_loss_t, 1), 'Tonnes of grain saved', sign(sv.expected_loss_t)),
      big(usd(sv.expected_loss_usd), 'Value saved (USD)', sign(sv.expected_loss_usd)),
      big(fmt(sv.fields_over_guarantee), 'More fields harvested on time', sign(sv.fields_over_guarantee)),
      big(fmt(sv.days_over_guarantee_total), 'Days late avoided', sign(sv.days_over_guarantee_total)),
      big(fmt(sv.combine_transfer_km), 'Combine road km saved', sign(sv.combine_transfer_km))),
    el('p', {}, el('strong', {}, `${fmt(im.saved_per_1000_ha.expected_loss_t, 2)} t`), ' ', I18N.tr('of grain saved per 1,000 ha harvested.')),
    el('h3', {}, 'At a larger scale'),
    el('div', { class: 'form' }, el('label', {}, 'Cereal area (ha)', scaleIn),
      el('p', { class: 'muted' }, 'Same savings per hectare as measured above. Put the official cereal area of the region or country.')), proj,
    el('details', { class: 'help' }, el('summary', {}, 'Every comparison'),
      table(im.pairs, [['Wilaya', (x) => x.wilaya], ['Seed', (x) => x.seed], ['Area (ha)', (x) => fmt(x.area_ha)],
        ['Grain lost, first come first served (t)', (x) => x.baseline_kpis.expected_loss_t], ['Grain lost, Sanabil (t)', (x) => x.optimized_kpis.expected_loss_t],
        ['Saved (t)', (x) => el('span', { class: `delta ${sign(x.saved.expected_loss_t)}` }, x.saved.expected_loss_t)],
        ['Missed promise', (x) => `${x.baseline_kpis.fields_over_guarantee} → ${x.optimized_kpis.fields_over_guarantee}`]])));
  return box;
}
async function adminSimulator() {
  const list = await api('GET', '/api/admin/simulations?page_size=50');
  const busy = list.items.some((x) => x.status === 'queued' || x.status === 'running');
  if (busy) S.timer = setTimeout(() => { if (S.screen === 'Simulator') show('Simulator'); }, 4000);
  const out = el('div');
  const done = list.items.filter((x) => x.status === 'done');
  const pick = (sel, x) => { if (x) sel.value = x.id; };
  const opts = () => done.map((x) => el('option', { value: x.id }, simName(x)));
  const a = el('select', {}, opts()), b = el('select', {}, opts());
  // default: the latest baseline (A) against the latest optimized run with the same seed (B)
  const opt = done.find((x) => x.policy === 'optimized');
  pick(a, done.find((x) => x.policy === 'baseline' && (!opt || x.seed === opt.seed)) || done.find((x) => x.policy === 'baseline'));
  pick(b, opt);
  const compare = async (ia, ib) => out.replaceChildren(...comparison(await api('GET', `/api/admin/compare?sim_a=${ia}&sim_b=${ib}`)));
  // a pair started with "Run the comparison": show the result as soon as both are done
  const pair = S.simPair && S.simPair.map((id) => list.items.find((x) => x.id === id));
  if (pair && pair.every((x) => x && x.status === 'done')) { await compare(pair[0].id, pair[1].id); S.simPair = null; }
  const runPair = (d) => run(async () => {
    const seed = Number(d.seed || 1);
    const x = await api('POST', '/api/admin/simulations', { policy: 'baseline', seed });
    const y = await api('POST', '/api/admin/simulations', { policy: 'optimized', real_queue: true, seed });
    S.simPair = [x.sim_id, y.sim_id];
    await show(S.screen); msg(`Simulations ${x.sim_id} and ${y.sim_id} queued`);
  });
  return [
    await impactPanel(),
    el('h2', {}, 'Season simulator'),
    el('p', { class: 'muted' }, 'Replays the season against a hidden truth: each field\'s true ripe day differs from our estimate (it is an approximation). '
      + 'Baseline = first come first served (farmers know their own field). Optimized re-plans every 2 days with what it knows; the real queue adds farmers\' claims, proofs and replies. '
      + 'Use the same seed to compare. Optimized takes about 3 minutes.'),
    el('h3', {}, 'First come first served vs Sanabil'),
    el('p', { class: 'muted' }, 'Runs both on the same season (same seed) and shows the comparison when they finish.'),
    form([{ name: 'seed', label: 'Seed', type: 'number', value: '1' }], 'Run the comparison', (d) => runPair(d)),
    S.simPair && busy ? el('p', {}, el('strong', {}, 'Comparison running… the result appears here by itself.')) : null,
    out,
    el('h3', {}, 'Run one simulation'),
    form([{ name: 'policy', label: 'Policy', type: 'select', options: [['optimized', 'optimized'], ['baseline', 'baseline (first come first served)']] },
      { name: 'real_queue', label: 'Real queue', type: 'select', options: [['yes', 'on (claims, proofs, replies)'], ['no', 'off (estimates only)']] },
      { name: 'seed', label: 'Seed', type: 'number', value: '1' }],
    'Run simulation', async (d) => {
      const r = await api('POST', '/api/admin/simulations', { policy: d.policy, real_queue: d.real_queue === 'yes', seed: Number(d.seed || 1) });
      await show(S.screen); msg(`Simulation ${r.sim_id} queued`);
    }),
    el('h2', {}, 'Simulations'),
    table(list.items, [['Sim', (x) => x.id], ['Dataset', (x) => x.scenario_id], ['Policy', (x) => x.policy + (x.policy === 'optimized' ? (x.real_queue ? ' + real queue' : ' (estimates only)') : '')],
      ['Seed', (x) => x.seed], ['Status', (x) => (x.status === 'running' ? `running ${Math.round(100 * x.progress)}%` : x.status) + (x.error ? ` — ${x.error}` : '')],
      ['Missed promise', (x) => (x.kpis ? x.kpis.fields_over_guarantee : '—')], ['Grain lost (t)', (x) => (x.kpis ? x.kpis.expected_loss_t : '—')],
      ['Wasted combine h', (x) => (x.kpis ? x.kpis.combine_idle_hours : '—')], ['Centre queue (h)', (x) => (x.kpis ? x.kpis.truck_queue_hours : '—')],
      ['', (x) => (x.status === 'done' ? btn('Replay', () => run(() => replay(x, out))) : '')]]),
    done.length > 1 ? el('div', {}, el('h2', {}, 'Compare two simulations'),
      el('div', { class: 'form' }, el('label', {}, 'A', a), el('label', {}, 'B', b), btn('Compare', () => run(async () => {
        if (a.value === b.value) throw new Error(I18N.tr('Pick two different simulations (for example first come first served as A and optimized as B).'));
        await compare(a.value, b.value);
        out.scrollIntoView({ behavior: 'smooth' });
      })))) : null];
}
async function replay(sim, box) {
  const [tl, fields] = await Promise.all([api('GET', `/api/admin/simulations/${sim.id}/timeline`), api('GET', '/api/fields?page_size=500')]);
  const xy = Object.fromEntries(fields.items.map((f) => [f.id, f.centroid.coordinates]));
  const all = [...Object.values(xy), ...tl.frames[0].combines.map((c) => c.coords)];
  const xs = all.map((p) => p[0]), ys = all.map((p) => p[1]);
  const [x0, x1, y0, y1] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
  const W = 760, H = 460, pad = 30;
  const X = (x) => pad + ((x - x0) / (x1 - x0 || 1)) * (W - 2 * pad), Y = (y) => H - pad - ((y - y0) / (y1 - y0 || 1)) * (H - 2 * pad);
  const FC = { growing: '#bbb', ripe_waiting: '#e8590c', harvesting: '#f0c419', harvested: '#2f9e44' };
  const CC = { harvesting: '#1c7ed6', idle: '#868e96', wasted_trip: '#c92a2a', broken: '#000' };
  const map = svg('svg', { width: W, height: H, style: 'border:1px solid #ccc;background:#fafafa' });
  const label = el('strong'), slider = el('input', { type: 'range', min: 0, max: tl.frames.length - 1, value: 0, style: 'width:420px' });
  const draw = (i) => {
    const f = tl.frames[i];
    map.replaceChildren(...f.fields.filter((s) => xy[s.id]).map((s) => svg('circle', { cx: X(xy[s.id][0]), cy: Y(xy[s.id][1]), r: 4, fill: FC[s.status] }, svg('title', {}, `${s.id} ${s.status}`))),
      ...f.combines.map((c, k) => svg('rect', { x: X(c.coords[0]) - 6 + (k % 4) * 4, y: Y(c.coords[1]) - 6 + Math.floor(k / 4) * 4, width: 9, height: 9, fill: CC[c.status] || '#333' },
        svg('title', {}, `${c.id} ${c.status} in ${c.commune}`))));
    label.textContent = `${f.t} · harvested ${f.harvested_t} t · combines: ${f.combines.filter((c) => c.status === 'harvesting').length} harvesting, ${f.combines.filter((c) => c.status === 'wasted_trip').length} wasted trips, ${f.combines.filter((c) => c.status === 'broken').length} broken`;
  };
  slider.addEventListener('input', () => draw(Number(slider.value)));
  let timer = null;
  const play = btn('Play', () => {
    if (timer) { clearInterval(timer); timer = null; play.textContent = 'Play'; return; }
    play.textContent = 'Pause';
    timer = setInterval(() => { const v = (Number(slider.value) + 1) % tl.frames.length; slider.value = v; draw(v); if (S.screen !== 'Simulator') clearInterval(timer); }, 400);
  });
  draw(0);
  box.replaceChildren(el('h3', {}, `Replay of ${sim.id} (${sim.policy}${sim.policy === 'optimized' ? (sim.real_queue ? ' + real queue' : ', estimates only') : ''}, seed ${sim.seed})`),
    el('div', { class: 'bar' }, play, slider), label,
    el('p', {}, ...Object.entries(FC).map(([k, c]) => el('span', { style: `color:${c}` }, ` ● field ${k} `)),
      ...Object.entries(CC).map(([k, c]) => el('span', { style: `color:${c}` }, ` ■ combine ${k} `))),
    map, el('h3', {}, 'Scorecard'), table(MEASURES.filter(([k]) => k in sim.kpis), [['Measure', ([, l]) => l], ['Value', ([k]) => sim.kpis[k]]]));
}

// ---------- admin: settings ----------
async function datasets() {
  const list = await api('GET', '/api/admin/scenarios');
  const load = (x) => run(async () => {
    if (!confirm(I18N.tr('Load this dataset? All current data (plans, requests, proofs...) is replaced.'))) return;
    msg(I18N.tr('Loading…'));
    const r = await api('POST', `/api/admin/scenarios/${x.id}/load`);
    S.me = await api('GET', '/api/me'); chatReset();
    msg(`${I18N.tr('Dataset loaded')}: ${x.wilaya} (${r.counts.fields} · ${r.counts.combines})`);
    goMenu();
  });
  return [el('h2', {}, 'Demo datasets'),
    el('p', { class: 'muted' }, 'Each wilaya has its own communes, centres, fleet, crops and climate. Loading one replaces all data; demo accounts keep the password demo1234.'),
    table(list, [['Wilaya', (x) => el('strong', {}, x.wilaya)], ['About', (x) => x.about], ['Fields', (x) => x.params.fields],
      ['Area (ha)', (x) => x.params.area_ha], ['Combines', (x) => x.params.combines], ['Centres', (x) => x.params.centres],
      ['', (x) => (x.current ? el('span', { class: 'badge' }, 'Loaded') : btn('Load', () => load(x)))]])];
}
const SETTING_GROUPS = [
  ['Harvest promise', [['small_farm_ha', 'A small farm is up to (ha)'], ['guarantee_days_small', 'Small farms are harvested within (days after ripe)'],
    ['guarantee_days', 'Other farms are harvested within (days after ripe)']]],
  ['Working day', [['work_hours_per_day', 'Combine working hours per day'], ['day_start_hour', 'Work starts at (hour)'], ['truck_load_t', 'Grain per truckload (t)']]],
  ['Proofs from farmers', [['proof_threshold_days', 'Ask for a proof when the farmer’s date is earlier than our estimate by more than (days)'],
    ['proof_deadline_days', 'Days the farmer has to send the proof'], ['proof_max_age_hours', 'A video or photo must be recent (hours)'],
    ['visit_after_rejections', 'After this many rejected proofs, only a visit is accepted']]],
  ['Re-planning', [['replan_on_events', 'Re-plan automatically after an event', 'bool'], ['replan_freeze_days', 'Days kept fixed when re-planning']]],
  ['Grain value and planning time', [['price_usd_per_t', 'Price of grain (USD per tonne)'], ['solver_seconds_per_window', 'Planning time per week of season (seconds)']]],
];
async function adminSettings() {
  const s = await api('GET', '/api/admin/settings');
  const cur = s.settings;
  const groups = SETTING_GROUPS.map(([title, items]) => el('fieldset', { class: 'group' }, el('legend', {}, title),
    ...items.map(([k, l, t]) => el('label', { class: 'setting' }, el('span', {}, l), t === 'bool'
      ? el('select', { name: k }, [['true', 'yes'], ['false', 'no']].map(([v, x]) => { const o = el('option', { value: v }, x); if (String(cur[k]) === v) o.selected = true; return o; }))
      : el('input', { name: k, type: 'number', step: 'any', value: cur[k] })))));
  const f = el('form', { class: 'settings' }, ...groups, el('div', { class: 'bar' }, btn('Save changes')));
  f.addEventListener('submit', (ev) => { ev.preventDefault(); run(async () => {
    const d = Object.fromEntries(new FormData(f).entries()), changes = {};
    for (const [k, v] of Object.entries(d)) {
      const val = v === 'true' ? true : v === 'false' ? false : Number(v);
      if (val !== cur[k]) changes[k] = val;
    }
    if (!Object.keys(changes).length) { msg(I18N.tr('Nothing changed')); return; }
    await api('PUT', '/api/admin/settings', changes); await show(S.screen); msg(I18N.tr('Settings saved'));
  }); });
  return [...await datasets(), el('h2', {}, 'Settings'),
    el('p', { class: 'muted' }, 'These rules apply to the estimates and to the next plans.'), f];
}

// ---------- start ----------
(async function start() {
  try { S.today = (await api('GET', '/api/health')).today; } catch (e) { msg('API not reachable: ' + e.message, true); }
  S.token = load('hassadopt_token');
  if (S.token) {
    try { S.me = await api('GET', '/api/me'); if (group() === 'admin') goMenu(); else show(SCREENS[group()][0][0]); return; } catch (e) { S.token = null; store('hassadopt_token', null); }
  }
  loginScreen();
}());
