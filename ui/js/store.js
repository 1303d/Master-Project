// All reads and writes of roles go through here (same function names as before; see ui/README.md section 5).
// Since the API connection (docs/ui_integration_notes.md): requisitions, items, statuses, notes, recognition,
// candidates and intros come from the API (CACHE, filled by boot() in api.js). Fields the API does not have yet
// (hiring route, offer, experience, education, "seen" marks, skills the HM removed) stay in this browser
// (localStorage 'rs_local', per requisition).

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
function shortId(id) {
  return /^[0-9a-f]{8}-/.test(id) ? 'RS-' + id.slice(0, 4).toUpperCase() : id;
}

function me() {
  return JSON.parse(localStorage.getItem('rs_user') || 'null') || {};
}

// API requisition (+ its history) -> the UI's role object.
function toRole(r) {
  const h = CACHE.history[r.req_id] || [];
  const last = h[h.length - 1];
  const sends = h.filter((x) => x.to === 'With HR');
  const sentBack = r.status === 'Draft' && last && last.from === 'With HR' && last.to === 'Draft';
  const lastTo = (to) => { const x = h.filter((y) => y.to === to).pop(); return x ? day(x.at) : ''; };
  const local = localFor(r.req_id);
  return {
    ...local,
    id: r.req_id, title: r.title, roleId: r.role_id, seniority: r.seniority,
    owner: r.owned_by_me ? me().name : (sends[0] && sends[0].by) || 'Hiring manager',
    ownedByMe: r.owned_by_me,
    status: sentBack ? 'Changes requested' : r.status,   // UI name for "sent back to Draft by HR, with a note"
    apiStatus: r.status, rowVersion: r.row_version,
    updated: day(r.updated_at), sent: lastTo('With HR'), reviewed: lastTo('Approved') || lastTo('Draft'),
    postedOn: lastTo('Posted') || lastTo('Sent to TA') || lastTo('Filled internally'),
    hrNote: sentBack ? last.note : local.hrNote,
    hmNote: sends.length && sends[sends.length - 1].note ? sends[sends.length - 1].note : local.hmNote
  };
}

function loadRoles() {
  return CACHE.list.map(toRole);
}

function getRole(id) {
  const r = CACHE.list.find((x) => x.req_id === id);
  return r ? toRole(r) : undefined;
}

// UI-only fields (route, offer, notes kept locally, seen marks). Statuses and items have their own calls below.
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

// ---------- API writes (async) ----------

// Candidate role families for a job title: POST /roles/match (API 1.2.0). Returns { data, covered, reason }:
// data = up to 3 candidates, best first; covered = false -> reason is the API's sentence (show the full list).
async function matchRole(title) {
  return api('POST', '/roles/match', { title: title });
}

async function createRole(title, roleId) {
  const r = (await api('POST', '/requisitions', { title: titleCase(title), role_id: roleId, seniority: 'all' })).data;
  return r.req_id;
}

// Status moves: Draft -> With HR (HM), With HR -> Draft with a note / Approved / Filled internally (HR),
// Approved -> Sent to TA (HR), Sent to TA -> Posted (TA).
async function moveRole(id, to, note) {
  const r = CACHE.list.find((x) => x.req_id === id);
  const body = { to: to, row_version: r.row_version };
  if (note) body.note = note;
  return (await api('POST', '/requisitions/' + id + '/transitions', body)).data;
}

// Replace the draft's items (the company standard items always stay; the API adds them).
async function saveItems(id, items) {
  const r = CACHE.list.find((x) => x.req_id === id);
  const out = (await api('PUT', '/requisitions/' + id + '/items', { row_version: r.row_version, items: items })).data;
  r.row_version = out.row_version;
  r.updated_at = out.updated_at;
  CACHE.full[id] = out;
  return out;
}

// ---------- Requirements (shared by every HM and HR page) ----------

const SECTION_LABEL = {
  needed_for_tasks: 'Needed for your tasks', common_for_role: 'Also common for this role',
  company_standard: 'Company standard', added_by_user: 'Added by you'
};

// The saved items of a requisition, in the API's order. There is no Core / Optional in the API: every item counts.
function getItems(role) {
  const full = CACHE.full[role.id];
  return (full ? full.items : []).map((i) => ({
    id: i.ref_id, kind: i.kind, label: i.name, section: i.section, source: i.source, reason: i.reason,
    user_note: i.user_note, tag: 'Core'
  }));
}

function coreItems(items) {
  return items.filter((it) => it.tag === 'Core');
}

// ---------- Recognition evidence and candidates (sample data from the API) ----------

async function loadEvidence(id) {
  const tries = [
    api('GET', '/recognition/summary?req=' + encodeURIComponent(id)).then((j) => { CACHE.recog = j.data; }),
    api('GET', '/candidates?req=' + encodeURIComponent(id)).then((j) => { CACHE.cands = j.data; })
  ];
  if (me().role === 'HM') {
    tries.push(api('GET', '/intro-requests?req=' + encodeURIComponent(id)).then((j) => { CACHE.intros = j.data; }));
  }
  await Promise.all(tries.map((p) => p.catch((e) => console.warn(e))));
}

function evidenceFor(reqId) {
  const x = ((CACHE.recog && CACHE.recog.items) || []).find((i) => i.ref_id === reqId);
  return x ? { people: x.people, moments: x.recognitions } : { people: 0, moments: 0 };
}

function candidatesFor() {
  return ((CACHE.cands && CACHE.cands.candidates) || []).map((c) => ({ ...c, label: c.candidate_label }));
}

function sampleLabel() {
  return (CACHE.cands && CACHE.cands.label) || (CACHE.recog && CACHE.recog.label) ||
    'sample data: fictional people and numbers, not measured';
}

// After Send to HR the HM's pages are read-only until HR acts.
const HR_STATUSES = ['With HR', 'Approved', 'Sent to TA', 'Posted', 'Filled internally'];
// Statuses the hiring manager is told about (red count / New chip).
const NEWS_STATUSES = ['Approved', 'Changes requested', 'Sent to TA', 'Posted', 'Filled internally'];

function isLocked(role) {
  return HR_STATUSES.includes(role.status);
}

function isLive(role) {
  return role.status === 'Posted';
}

function lockBanner(role) {
  if (role.status === 'With HR') return 'Sent to HR on ' + role.sent + '. Read-only until HR responds.';
  return role.status + ' by HR. This role can no longer be edited.';
}

// Notifications: a role is "new" when HR has acted on it and its owner has not opened it since.
function isNew(role) {
  return NEWS_STATUSES.includes(role.status) && role.seen !== role.status;
}

function markSeen(id) {
  const r = getRole(id);
  if (r && isNew(r)) saveLocal(id, { seen: r.status });
}

function newCount(owner) {
  return loadRoles().filter((r) => r.owner === owner && isNew(r)).length;
}

function markAllSeen(owner) {
  loadRoles().forEach((r) => { if (r.owner === owner && isNew(r)) saveLocal(r.id, { seen: r.status }); });
}

// ---------- Intro requests (API: the HM asks; the employee consents, simulated by the Demo Admin persona) ----------
function introText(intro) {
  if (intro.status === 'consented') {
    return { cls: 's-approved', text: 'Agreed to talk' + (intro.name ? ' · ' + intro.name : '') };
  }
  if (intro.status === 'declined') return { cls: 's-draft', text: 'Not available right now' };
  if (intro.status === 'expired') return { cls: 's-draft', text: 'Expired' };
  return { cls: 's-with-hr', text: 'Intro requested · waiting for the person' };
}

function introsFor() {
  return CACHE.intros || [];
}

// HR side: what is waiting for HR. Intros are not HR's in the API (the employee answers).
function hrQueue() {
  const roles = loadRoles();
  return { reviews: roles.filter((r) => r.status === 'With HR' || r.status === 'Approved'), intros: [] };
}
