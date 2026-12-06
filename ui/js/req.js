if (user && user.role !== 'HM') window.location.replace('hr.html');

const roleId = new URLSearchParams(location.search).get('id');
const role = getRole(roleId);

const SECTIONS = [
  { kinds: ['task'], add: 'task', title: 'Tasks', el: 'sec-task' },
  { kinds: ['tool', 'concept', 'skill', 'soft'], add: 'skill', title: 'Skills', el: 'sec-skill' }
];

let items = [];
let openId = null;

function pct(x) {
  return Math.round(x * 100) + '%';
}


function signal(it) {
  if (it.source === 'manual') return '<span class="sig muted">Added by you</span>';
  if (it.kind === 'task') return '<span class="sig muted">From the task list</span>';
  const [lo, hi] = wilson(it.n, it.N);
  return `<span class="sig"><span class="bar"><i style="width:${pct(it.n / it.N)}"></i></span>${pct(it.n / it.N)} <small>${pct(lo)}–${pct(hi)}</small></span>`;
}

function why(it) {
  if (it.source === 'manual') return '<p>Added by the hiring manager. Not in the market data.</p>';
  if (it.kind === 'task') return "<p>Taken from the occupation's task list for this role. How tasks link to skills is still being finalised, so no score is shown yet.</p>";
  const [lo, hi] = wilson(it.n, it.N);
  const quotes = SKILL_EVIDENCE.filter((e) => e.canonical_skill_id === it.id).slice(0, 3)
    .map((e) => `<blockquote>“${e.snippet}”</blockquote>`).join('');
  return `<p>Asked for in ${it.n} of ${it.N} postings for this role (${pct(it.n / it.N)}; 95% interval ${pct(lo)}–${pct(hi)}).</p>${quotes}`;
}

function row(it) {
  return `<div class="req-item">
    <div class="req-line">
      <select class="tag tag-${it.tag.toLowerCase()}" data-tag="${it.id}">
        <option ${it.tag === 'Core' ? 'selected' : ''}>Core</option>
        <option ${it.tag === 'Optional' ? 'selected' : ''}>Optional</option>
      </select>
      <span class="req-name">${it.label}${it.kind === 'soft' ? ' <small class="kind-chip">general</small>' : ''}</span>
      ${signal(it)}
      <button type="button" class="btn-mini" data-why="${it.id}">${openId === it.id ? 'Hide' : 'Details'}</button>
      <button type="button" class="btn-mini danger" data-remove="${it.id}">Remove</button>
    </div>
    ${openId === it.id ? `<div class="why">${why(it)}</div>` : ''}
  </div>`;
}

function addForm(kind) {
  return `<form class="add-row" data-add="${kind}">
    <input type="text" maxlength="80" placeholder="Add another ${kind === 'task' ? 'task' : 'skill'}">
    <select><option>Core</option><option>Optional</option></select>
    <button class="btn-ghost" type="submit">Add</button>
  </form>`;
}

function renderStats() {
  const count = (kinds) => {
    const list = items.filter((i) => (kinds ? kinds.includes(i.kind) : true));
    const core = list.filter((i) => i.tag === 'Core').length;
    return `<b>${list.length}</b><span>${core} core · ${list.length - core} optional</span>`;
  };
  document.getElementById('stats').innerHTML = [
    ['Tasks', ['task']], ['Skills', ['tool', 'concept', 'skill', 'soft']], ['All requirements', null]
  ].map(([label, kind]) => `<div class="stat"><span class="stat-k">${label}</span>${count(kind)}</div>`).join('');
}

function render() {
  SECTIONS.forEach((sec) => {
    const list = items.filter((i) => sec.kinds.includes(i.kind));
    document.getElementById(sec.el).innerHTML =
      `<h2 class="sec-label">${sec.title} <small>(${list.length})</small></h2>` +
      list.map(row).join('') + addForm(sec.add);
  });
  renderStats();
}

function save() {
  if (isLocked(role)) return;
  updateRole(roleId, { reqs: {
    experience: document.getElementById('experience').value,
    education: document.getElementById('education').value,
    items: items
  } });
}

// Leaving through the sidebar keeps the edits too.
document.getElementById('stepper').addEventListener('click', save);

const board = document.getElementById('board');

board.addEventListener('click', (event) => {
  const t = event.target;
  if (t.dataset.why) {
    openId = openId === t.dataset.why ? null : t.dataset.why;
    render();
  }
  if (t.dataset.remove) {
    items = items.filter((i) => i.id !== t.dataset.remove);
    render();
  }
});

board.addEventListener('change', (event) => {
  const id = event.target.dataset.tag;
  if (id) {
    items.find((i) => i.id === id).tag = event.target.value;
    render();
  }
});

board.addEventListener('submit', (event) => {
  event.preventDefault();
  const form = event.target;
  const text = form.querySelector('input').value.trim();
  if (!text) return;
  items.push({ id: 'M' + Date.now(), kind: form.dataset.add, label: text, tag: form.querySelector('select').value, source: 'manual' });
  render();
});

document.getElementById('save').addEventListener('click', () => {
  save();
  document.getElementById('save-msg').textContent = 'Draft saved.';
});

document.getElementById('next').addEventListener('click', () => {
  save();
  window.location.href = 'hm-evidence.html?id=' + roleId;
});

function init() {
  const match = matchRole(role.title);
  document.getElementById('role-title').textContent = role.id + ' · ' + role.title;
  document.getElementById('match').textContent = match
    ? `Tasks and skills taken from ${match.n_postings} ${match.role_group} postings (${match.sector}). Pick the experience, then keep, retag or remove each item.`
    : 'No market data for this title yet. Add the tasks and skills by hand below.';
  document.getElementById('teaser').href = 'hm-evidence.html?id=' + roleId;
  document.getElementById('experience').value = (role.reqs && role.reqs.experience) || '';
  document.getElementById('education').value = (role.reqs && role.reqs.education) || '';
  if (role.status === 'Changes requested') {
    document.getElementById('lock-msg').innerHTML = '<b>HR asked for changes:</b> ' + (role.hrNote || 'no note given') +
      ` · <a href="hm-send.html?id=${roleId}">Send again from step 4 →</a>`;
    document.getElementById('lock-msg').hidden = false;
  }
  if (isLocked(role)) {
    board.classList.add('locked');
    document.getElementById('lock-msg').textContent = lockBanner(role);
    document.getElementById('lock-msg').hidden = false;
    document.getElementById('experience').disabled = true;
    document.getElementById('education').disabled = true;
  }
  items = getItems(role);
  const core = coreItems(items);
  const covered = core.filter((it) => evidenceFor(it.id).people > 0).length;
  if (core.length) {
    document.getElementById('teaser').textContent =
      covered + ' of ' + core.length + ' core requirements are already recognised inside the organisation. Look inside →';
  }
  render();
}

if (!role) {
  window.location.replace('hm.html');
} else {
  init();
}