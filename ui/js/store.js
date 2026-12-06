const STORE_KEY = 'rs_roles';

function loadRoles() {
  const saved = localStorage.getItem(STORE_KEY);
  if (!saved) return SAMPLE_ROLES.slice();
  // Fields added to the sample data later (like hrNote) fill in for older saved copies.
  return JSON.parse(saved).map((r) => ({ ...(SAMPLE_ROLES.find((s) => s.id === r.id) || {}), ...r }));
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
  if (role.status === 'With HR') return 'Sent to HR on ' + role.sent + '. Read-only until HR responds. To change something, recall it from step 4.';
  return role.status + ' by HR. This role can no longer be edited.';
}

// Notifications: a role is "new" when HR has acted on it and its owner has not opened it since.
// `seen` remembers the status the HM last saw, so a later HR action makes it new again.
function isNew(role) {
  const statusNews = NEWS_STATUSES.includes(role.status) && role.seen !== role.status;
  return statusNews || answeredUnseen(role);
}

function markSeen(id) {
  const roles = loadRoles();
  const r = roles.find((x) => x.id === id);
  if (r && isNew(r)) {
    r.seen = r.status; // no date change: looking is not editing
    (r.intros || []).forEach((x) => { if (x.status !== 'Requested') x.seen = true; });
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
      (r.intros || []).forEach((x) => { if (x.status !== 'Requested') x.seen = true; });
    }
  });
  saveRoles(roles);
}

// ---------- Intro requests ----------
// Requested (HM asks) -> Agreed or Declined (HR, after asking the person).
// The HM sees a name only when the status is Agreed.
function introText(intro) {
  if (intro.status === 'Agreed') {
    const p = PEOPLE.find((x) => x.id === intro.personId);
    return { cls: 's-approved', text: 'Agreed to talk · ' + p.name + ', ' + p.team };
  }
  if (intro.status === 'Declined') return { cls: 's-draft', text: 'Not available right now' };
  return { cls: 's-with-hr', text: 'Intro requested · with HR' };
}

function answeredUnseen(role) {
  return (role.intros || []).some((x) => x.status !== 'Requested' && !x.seen);
}

// HR side: what is waiting for HR across all hiring managers.
function hrQueue() {
  const roles = loadRoles();
  return {
    reviews: roles.filter((r) => r.status === 'With HR' || r.status === 'Approved'),
    intros: roles.flatMap((r) => (r.intros || []).map((x, i) => ({ ...x, index: i, role: r }))).filter((x) => x.status === 'Requested')
  };
}
