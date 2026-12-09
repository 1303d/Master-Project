// All reads and writes go through here (Priyanka's function names; ui/README.md sections 5 and 8).
// UI v2 on API v1.3.0 (docs/ui_integration_notes.md): requisitions, items (with Core / Optional), statuses, notes and
// details (experience, education, route, offer) come from the API: CACHE, filled by boot() in api.js before the page
// scripts run, so reads stay synchronous; writes are async API calls. Still in this browser: "seen" marks
// (rs_local), and the sample layer (recognition, candidates, opt-in, mail, applications: sections below).

const LOCAL_KEY = 'rs_local';

function localAll() {
  return JSON.parse(localStorage.getItem(LOCAL_KEY) || '{}');
}

function localFor(id) {
  return localAll()[id] || {};
}

function saveLocal(id, changes) {
  const all = localAll();
  all[id] = { ...(all[id] || {}), ...changes };
  localStorage.setItem(LOCAL_KEY, JSON.stringify(all));
}

function day(iso) {
  return iso ? new Date(iso).toLocaleDateString('en-GB', { day: 'numeric', month: 'short' }) : '';
}

function today() {
  return day(new Date().toISOString());
}

// Short form of a requisition ID for the screen (the full ID stays in links).
// UUIDs -> RS-7024; the seeded sample IDs (S-REQ-3) -> RS-S03, so every list uses one format.
function shortId(id) {
  if (/^[0-9a-f]{8}-/.test(id)) return 'RS-' + id.slice(0, 4).toUpperCase();
  const s = /^S-REQ-(\d+)$/.exec(id || '');
  return s ? 'RS-S' + s[1].padStart(2, '0') : id;
}

// Relative time for lists: just now · 27 min ago · 3 h ago · Yesterday · 4 Dec. iso = API timestamp.
function relTime(iso) {
  if (!iso) return '';
  const t = new Date(iso);
  if (isNaN(t)) return '';
  const mins = Math.floor((Date.now() - t) / 60000);
  if (mins < 1) return 'just now';
  if (mins < 60) return mins + ' min ago';
  if (mins < 24 * 60) return Math.floor(mins / 60) + ' h ago';
  const y = new Date(); y.setDate(y.getDate() - 1);
  if (t.toDateString() === y.toDateString()) return 'Yesterday';
  return day(iso);
}

// Full date and time in the viewer's own time zone, for the hover text: "8 Dec 2026, 14:32".
function fullTime(iso) {
  return iso ? new Date(iso).toLocaleString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' }) : '';
}

// One list cell: relative time, exact time on hover.
function timeCell(iso, fallback) {
  return iso ? `<time datetime="${iso}" title="${fullTime(iso)}">${relTime(iso)}</time>` : (fallback || '');
}

function signedInUser() {
  return JSON.parse(localStorage.getItem('rs_user') || 'null') || {};
}

// An API display name (status history "by") -> her demo user's name (js/data.js USERS.apiUser).
function demoName(apiName) {
  const p = (CACHE.personas || []).find((x) => x.display_name === apiName);
  const u = p && USERS.find((x) => x.apiUser === p.user_id);
  return u ? u.name : apiName;
}

// API requisition (+ its history) -> her role object (ui/README.md section 5.3).
// The employee persona gets no status history (no owner names from the API). The demo workspace has one hiring
// manager (Maya), so the employee's sample layer (team, contact, application mail) names her. Sample layer only.
function demoHiringManager() {
  const hm = USERS.filter((u) => u.role === 'HM');
  return hm.length === 1 ? hm[0].name : 'Hiring manager';
}

function toRole(r) {
  const h = CACHE.history[r.req_id] || [];
  const lastTo = (to) => h.filter((y) => y.to === to).pop();
  const at = (to) => { const x = lastTo(to); return x ? day(x.at) : ''; };
  const atIso = (to) => { const x = lastTo(to); return x ? x.at : ''; };
  const sends = h.filter((x) => x.to === 'With HR');
  const asked = lastTo('Changes requested');
  const d = r.details || {};
  const full = CACHE.full[r.req_id];
  const wentInternal = h.some((x) => x.to === 'Posted internally');
  return {
    ...localFor(r.req_id),
    id: r.req_id, title: r.title, roleId: r.role_id, seniority: r.seniority,
    owner: r.owned_by_me ? signedInUser().name : demoName(sends[0] && sends[0].by) || demoHiringManager(),
    ownedByMe: r.owned_by_me, status: r.status, rowVersion: r.row_version,
    updated: day(r.updated_at), updatedAt: r.updated_at || '', sentAt: atIso('With HR'), sent: at('With HR'), reviewed: at('Approved') || at('Changes requested'),
    // The employee persona gets no history: fall back to the last update, so Openings does not say "Today" for all.
    postedOn: at('Posted') || at('Posted internally') || at('Filled internally') || (h.length ? '' : day(r.updated_at)),
    hrNote: asked ? asked.note : '',
    hmNote: sends.length ? sends[sends.length - 1].note || '' : '',
    route: d.route || '', offer: d.offer,
    postType: r.status === 'Posted internally' ? 'Internal' : r.status === 'Posted' ? (wentInternal ? 'Both' : 'External')
      : r.status === 'Filled internally' && wentInternal ? 'Internal' : undefined,
    reqs: { experience: d.experience || '', education: d.education || '', items: full ? getItems({ id: r.req_id }) : [] }
  };
}

function loadRoles() {
  return CACHE.list.map(toRole);
}

function getRole(id) {
  const r = CACHE.list.find((x) => x.req_id === id);
  return r ? toRole(r) : undefined;
}

// UI-only fields (the "seen" mark). Statuses, items and details have their own API calls below.
function updateRole(id, changes) {
  saveLocal(id, changes);
  return getRole(id);
}

const ACRONYMS = ['AI', 'ML', 'BI', 'IT', 'QA', 'UX', 'UI', 'HR', 'SRE', 'ETL', 'SQL', 'AWS', 'GCP', 'DBA'];

function fixWord(word) {
  const upper = word.toUpperCase();
  if (ACRONYMS.includes(upper)) return upper;
  return word.charAt(0).toUpperCase() + word.slice(1).toLowerCase();
}

function titleCase(text) {
  return text.trim().split(/\s+/)
    .map((word) => word.split('/').map(fixWord).join('/'))
    .join(' ');
}

// ---------- API writes (async). Each one refreshes this requisition in CACHE. ----------

async function refreshRole(id) {
  const [r, h] = await Promise.all([api('GET', '/requisitions/' + id), api('GET', '/requisitions/' + id + '/history')]);
  CACHE.full[id] = r.data;
  CACHE.history[id] = h.data;
  const i = CACHE.list.findIndex((x) => x.req_id === id);
  const { items, ...head } = r.data;
  if (i >= 0) CACHE.list[i] = head; else CACHE.list.unshift(head);
  return getRole(id);
}

// Candidate role families for a job title: POST /roles/match. Returns { data, covered, reason }: data = up to 3
// candidates, best first; covered = false -> reason is the API's sentence (show the full role list).
async function matchRole(title) {
  return api('POST', '/roles/match', { title: title });
}

async function createRole(title, roleId) {
  const r = (await api('POST', '/requisitions', { title: titleCase(title), role_id: roleId, seniority: 'all' })).data;
  await refreshRole(r.req_id);
  return r.req_id;
}

// Writes run one at a time: each one needs the row_version that the previous write's refresh brings back
// (two quick clicks would otherwise send the same version, and the API answers 409).
let writeQueue = Promise.resolve();
function queued(fn) {
  const run = writeQueue.then(fn, fn);
  writeQueue = run.catch(() => null);
  return run;
}

// Status moves (API 1.3.0): HM Draft -> With HR, Changes requested -> With HR, With HR -> Draft (recall);
// HR With HR -> Changes requested (note) / Approved, Approved -> Posted internally / Posted,
// Posted internally -> Posted (both) / Filled internally.
function moveRole(id, to, note) {
  return queued(() => moveRoleNow(id, to, note));
}
async function moveRoleNow(id, to, note) {
  const r = CACHE.list.find((x) => x.req_id === id);
  const body = { to: to, row_version: r.row_version };
  if (note) body.note = note;
  await api('POST', '/requisitions/' + id + '/transitions', body);
  return refreshRole(id);
}

// Details (API 1.3.0): HM experience / education / route; HR offer. null clears a field.
function saveDetails(id, fields) {
  return queued(() => saveDetailsNow(id, fields));
}
async function saveDetailsNow(id, fields) {
  const r = CACHE.list.find((x) => x.req_id === id);
  await api('PATCH', '/requisitions/' + id + '/details', { row_version: r.row_version, ...fields });
  return refreshRole(id);
}

// Replace the draft's items (the API keeps the company standard items; tag = Core / Optional, null = default).
function saveItems(id, items) {
  return queued(() => saveItemsNow(id, items));
}
async function saveItemsNow(id, items) {
  const r = CACHE.list.find((x) => x.req_id === id);
  await api('PUT', '/requisitions/' + id + '/items', { row_version: r.row_version, items: items });
  return refreshRole(id);
}

// ---------- Requirements (shared by every HM and HR page) ----------

const SECTION_LABEL = {
  needed_for_tasks: 'Needed for your tasks', common_for_role: 'Also common for this role',
  company_standard: 'Company standard', added_by_user: 'Added by you'
};

// The saved items of a requisition, in the API's order, in her item shape (+ section and the API's reason).
function getItems(role) {
  const full = CACHE.full[role.id];
  return (full ? full.items : []).map((i) => ({
    id: i.ref_id, kind: i.kind, label: i.name, tag: i.tag, section: i.section,
    source: i.source === 'added_by_user' ? 'manual' : 'market', apiSource: i.source, reason: i.reason,
    user_note: i.user_note
  }));
}

function coreItems(items) {
  return items.filter((it) => it.tag === 'Core');
}

// ---------- Recognition evidence (sample layer: js/evidence-data.js, re-keyed to real ids) ----------

function evidenceFor(reqId) {
  const people = PEOPLE.filter((p) => p.ev[reqId]);
  return { people: people.length, moments: people.reduce((sum, p) => sum + p.ev[reqId][1], 0) };
}

function messagesFor(reqId) {
  const out = [];
  PEOPLE.filter((p) => p.optIn).forEach((p) => {
    ((CAND_MSGS[p.id] || {})[reqId] || []).forEach((m) => out.push({ ...m, personId: p.id }));
  });
  return out;
}

function candidatesFor(items) {
  const core = coreItems(items);
  return PEOPLE
    .filter((p) => p.optIn)
    .map((p) => {
      const shown = core.filter((it) => p.ev[it.id]);
      const tasks = shown.filter((it) => it.kind === 'task').length;
      return { person: p, shown: shown, tasks: tasks, skills: shown.length - tasks,
               moments: shown.reduce((sum, it) => sum + p.ev[it.id][1], 0) };
    })
    // The rule: at least 3 core requirements, with at least one task AND one skill.
    .filter((c) => c.shown.length >= MIN_CORE_FOR_CANDIDATE && c.tasks >= 1 && c.skills >= 1)
    // Breadth first (more core requirements), then moments to break ties.
    .sort((a, b) => b.shown.length - a.shown.length || b.moments - a.moments)
    .map((c, i) => ({ ...c, label: 'Candidate ' + String.fromCharCode(65 + i) }));
}

// After Send to HR the HM's pages are read-only until HR acts or the HM recalls it.
const HR_STATUSES = ['With HR', 'Approved', 'Posted internally', 'Posted', 'Filled internally'];
// Statuses the hiring manager is told about (red count / New chip).
const NEWS_STATUSES = ['Approved', 'Changes requested', 'Posted internally', 'Posted', 'Filled internally'];

function isLocked(role) {
  return HR_STATUSES.includes(role.status);
}

function isLive(role) {
  return role.status === 'Posted' || role.status === 'Posted internally';
}

function lockBanner(role) {
  if (role.status === 'With HR') return 'Sent to HR on ' + role.sent + '. Read-only until HR responds.';
  return role.status + ' by HR. This role can no longer be edited.';
}

// Notifications: a role is "new" when HR has acted on it and its owner has not opened it since.
// `seen` (this browser) remembers the status the HM last saw, so a later HR action makes it new again.
function isNew(role) {
  return NEWS_STATUSES.includes(role.status) && role.seen !== role.status;
}

function markSeen(id) {
  const r = getRole(id);
  if (r && isNew(r)) saveLocal(id, { seen: r.status });   // no date change: looking is not editing
}

function newCount(owner) {
  return loadRoles().filter((r) => r.owner === owner && isNew(r)).length;
}

function markAllSeen(owner) {
  loadRoles().forEach((r) => { if (r.owner === owner && isNew(r)) saveLocal(r.id, { seen: r.status }); });
}

// HR side: what is waiting for HR across all hiring managers.
function hrQueue() {
  const roles = loadRoles();
  return {
    reviews: roles.filter((r) => r.status === 'With HR' || r.status === 'Approved')
  };
}

// ---------- Mail (in-app, demo) ----------
// Kept in this browser under rs_msgs. A message:
// { thread, from, to, subject, body, when, at, read, roleCard, slots }
// `read` is for the receiver. A few sample emails are added the first time so the inbox is not empty.
// Meeting times to suggest: the next working days, 10:00 and 14:00. n = how many.
function workSlots(n) {
  const out = [];
  const d = new Date();
  while (out.length < n) {
    d.setDate(d.getDate() + 1);
    if (d.getDay() === 0 || d.getDay() === 6) continue;
    const day = d.toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short' });
    out.push(day + ' · 10:00');
    if (out.length < n) out.push(day + ' · 14:00');
  }
  return out;
}

const SAMPLE_MAIL = [
  { thread: 's1', from: 'maya@northbeam.io', to: 'ana@northbeam.io', subject: 'Data Analyst · ready for review',
    body: 'Hi Ana,\n\nI\'ve sent the Data Analyst role over. Budget is approved for one hire in Q1, and I\'d like someone in by March.\n\nThanks,\nMaya',
    when: '28 Nov', at: 1, read: true },
  { thread: 's1', from: 'ana@northbeam.io', to: 'maya@northbeam.io', subject: 'Data Analyst · ready for review',
    body: 'Hi Maya,\n\nApproved, and I\'ve added the offer details. I\'ll get it posted this week.\n\nAna',
    when: '2 Dec', at: 3, read: false },
  { thread: 's2', from: 'ana@northbeam.io', to: 'maya@northbeam.io', subject: 'BI Developer · two small changes',
    body: 'Hi Maya,\n\nBefore I approve the BI Developer role: could you pick an experience level, and say whether Power BI is core or optional?\n\nThanks,\nAna',
    when: '1 Dec', at: 2, read: false },
  { thread: 's3', from: 'maya@northbeam.io', to: 'amara.okafor@northbeam.io', subject: 'Data Engineer · internal opening',
    body: 'Hi Amara,\n\nI\'m hiring a Data Engineer on my team, and you\'ve said you\'re open to internal moves. Your recognition for the billing feed and the nightly job rebuild stood out. I\'ve attached the role so you can see what it involves.\n\nWould you be up for a 20-minute chat? I\'ve suggested a few times below.\n\nThanks,\nMaya Chen\nHiring Manager · Data Platform',
    when: '5 Dec', at: 4, read: false, roleCard: 'RS-1033', slots: workSlots(3) }
];

function loadMsgs() {
  const saved = localStorage.getItem('rs_msgs');
  if (saved) {
    // Sample threads added later (like Amara's) are added to older saved mailboxes.
    const list = JSON.parse(saved);
    const extra = SAMPLE_MAIL.filter((m) => !list.some((x) => x.thread === m.thread));
    if (extra.length) saveMsgs(list.concat(extra));
    return list.concat(extra);
  }
  localStorage.setItem('rs_msgs', JSON.stringify(SAMPLE_MAIL));
  return SAMPLE_MAIL.slice();
}

function saveMsgs(list) {
  localStorage.setItem('rs_msgs', JSON.stringify(list));
}

function unreadMail(email) {
  return loadMsgs().filter((m) => m.to === email && !m.read).length;
}

// ---------- Employees (demo) ----------
// "Open to internal moves" is the employee's own choice, kept in this browser under rs_optin
// ({ personId: true/false }) and applied on top of PEOPLE in evidence-data.js.
function loadOptIns() {
  return JSON.parse(localStorage.getItem('rs_optin') || '{}');
}

function setOptIn(personId, on) {
  const o = loadOptIns();
  o[personId] = on;
  localStorage.setItem('rs_optin', JSON.stringify(o));
  const p = PEOPLE.find((x) => x.id === personId);
  if (p) p.optIn = on;
}

if (typeof PEOPLE !== 'undefined') {
  const o = loadOptIns();
  PEOPLE.forEach((p) => { if (p.id in o) p.optIn = o[p.id]; });
}

// Applications to open roles: [{ roleId, personId, on }] under rs_apps.
function loadApps() {
  return JSON.parse(localStorage.getItem('rs_apps') || '[]');
}

function hasApplied(roleId, personId) {
  return loadApps().find((a) => a.roleId === roleId && a.personId === personId);
}

function addApp(roleId, personId) {
  const list = loadApps();
  if (!hasApplied(roleId, personId)) list.push({ roleId: roleId, personId: personId, on: today() });
  localStorage.setItem('rs_apps', JSON.stringify(list));
}
