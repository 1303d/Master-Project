const STORE_KEY = 'rs_roles';

function loadRoles() {
  const saved = localStorage.getItem(STORE_KEY);
  if (!saved) return SAMPLE_ROLES.slice();
  // Fields added to the sample data later (like hrNote) fill in for older saved copies.
  let roles = JSON.parse(saved).map((r) => ({ ...(SAMPLE_ROLES.find((s) => s.id === r.id) || {}), ...r }));
  // Sample roles added later (like the live RS-1033) are added once to older saved copies.
  // rs_seeded remembers which sample ids were already offered, so a deleted one stays deleted.
  const seeded = JSON.parse(localStorage.getItem('rs_seeded') || '[]');
  const add = SAMPLE_ROLES.filter((s) => !seeded.includes(s.id) && !roles.some((r) => r.id === s.id));
  localStorage.setItem('rs_seeded', JSON.stringify(SAMPLE_ROLES.map((s) => s.id).concat(seeded.filter((id) => !SAMPLE_ROLES.some((s) => s.id === id)))));
  if (add.length) {
    roles = roles.concat(add);
    saveRoles(roles);
  }
  return roles;
}

function saveRoles(roles) {
  localStorage.setItem(STORE_KEY, JSON.stringify(roles));
}

function today() {
  return new Date().toLocaleDateString('en-GB', { day: 'numeric', month: 'short' });
}

function createRole(title, owner) {
  const roles = loadRoles();
  const numbers = roles.map((r) => Number(r.id.split('-')[1]));
  const id = 'RS-' + (Math.max(1040, ...numbers) + 1);
  const role = { id: id, title: titleCase(title), owner: owner, status: 'Draft', updated: today() };
  roles.unshift(role);
  saveRoles(roles);
  return role;
}

function getRole(id) {
  return loadRoles().find((r) => r.id === id);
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

function updateRole(id, changes) {
    const roles = loadRoles();
    const i = roles.findIndex((r) => r.id === id);
    roles[i] = { ...roles[i], ...changes, updated: today() };
    saveRoles(roles);
    return roles[i];
  }
  
  function matchRole(title) {
    const norm = title.trim().toLowerCase().replace(/\s+/g, ' ');
    return TITLE_TO_ROLE.find((r) => r.title_norm === norm);
  }
  
  function wilson(k, n) {
    const z = 1.96;
    const p = k / n;
    const denom = 1 + (z * z) / n;
    const centre = (p + (z * z) / (2 * n)) / denom;
    const half = (z * Math.sqrt((p * (1 - p)) / n + (z * z) / (4 * n * n))) / denom;
    return [centre - half, centre + half];
  }

// ---------- Requirements (shared by every HM and HR page) ----------

function defaultItems() {
  const out = [];
  ROLE_TASKS.forEach((t) => {
    out.push({ id: t.task_id, kind: 'task', label: t.task_text, tag: t.score >= 0.7 ? 'Core' : 'Optional', source: 'market', score: t.score });
  });
  ROLE_SKILLS.filter((s) => s.share >= 0.25).forEach((s) => {
    const kind = GENERIC_SKILLS.includes(s.display_label) ? 'soft' : s.kind;
    const tag = kind !== 'soft' && s.share >= 0.5 ? 'Core' : 'Optional';
    out.push({ id: s.canonical_skill_id, kind: kind, label: s.display_label, tag: tag, source: 'market', n: s.n_postings, N: s.n_role_postings });
  });
  return out;
}

function getItems(role) {
  const saved = role.reqs && role.reqs.items && role.reqs.items.length ? role.reqs.items : null;
  return saved || (matchRole(role.title) ? defaultItems() : []);
}

function coreItems(items) {
  return items.filter((it) => it.tag === 'Core');
}

// ---------- Recognition evidence (needs js/evidence-data.js) ----------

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
// Every status from With HR onwards is out of the hiring manager's hands.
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
// `seen` remembers the status the HM last saw, so a later HR action makes it new again.
function isNew(role) {
  const statusNews = NEWS_STATUSES.includes(role.status) && role.seen !== role.status;
  return statusNews;
}

function markSeen(id) {
  const roles = loadRoles();
  const r = roles.find((x) => x.id === id);
  if (r && isNew(r)) {
    r.seen = r.status; // no date change: looking is not editing
    saveRoles(roles);
  }
}

function newCount(owner) {
  return loadRoles().filter((r) => r.owner === owner && isNew(r)).length;
}

function markAllSeen(owner) {
  const roles = loadRoles();
  roles.forEach((r) => {
    if (r.owner === owner && isNew(r)) {
      r.seen = r.status;
    }
  });
  saveRoles(roles);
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
