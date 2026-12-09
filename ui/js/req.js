// Step 1 · Requirements, Priyanka's layout wired to API 1.3.0. The HM ticks task groups (GET /roles/{id}/tasks); the
// API suggests skills in four sections (POST /requirements/suggest); every change is saved as the draft's items
// (PUT /requisitions/{id}/items) with her Core / Optional tag. Experience and education go to the draft's details
// (PATCH /requisitions/{id}/details). Display rules (docs/frontend_api_guide.md section 4): reasons, no percentages
// or share bars (decision D3), all displayed task groups in the API's order, the empty-state sentence.
requireRole('HM');

const roleId = new URLSearchParams(location.search).get('id');
let role = getRole(roleId);

const SECTIONS = ['needed_for_tasks', 'common_for_role', 'company_standard', 'added_by_user'];
// Default tag per section; the same rule as the API's DEFAULT_TAG.
const DEFAULT_TAG = { task: 'Core', needed_for_tasks: 'Core', added_by_user: 'Core',
  common_for_role: 'Optional', company_standard: 'Optional' };

let groups = [];          // displayed task groups, API order
let ticked = new Set();   // iwa_ids
let sugg = null;          // last /requirements/suggest answer
let added = [];           // [{skill_id, name, user_note}] added by the HM
let dropped = new Set(localFor(roleId).dropped || []);   // suggested skills the HM removed
const tags = {};          // 'task:<id>' / 'skill:<id>' -> 'Core' | 'Optional' (the HM's choice)
let openId = null;
const whyText = {};
let found = [];           // skill search results

function esc(text) {
  return String(text == null ? '' : text).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
}

function locked() {
  return isLocked(role);
}

function tagOf(kind, id, section) {
  return tags[kind + ':' + id] || DEFAULT_TAG[kind === 'task' ? 'task' : section] || 'Optional';
}

function tagSelect(kind, id, section) {
  const t = tagOf(kind, id, section);
  const fixed = locked() || section === 'company_standard';
  return `<select class="tag tag-${t.toLowerCase()}" data-tag="${kind}:${id}" ${fixed ? 'disabled' : ''}
      aria-label="Core or optional">
    <option ${t === 'Core' ? 'selected' : ''}>Core</option>
    <option ${t === 'Optional' ? 'selected' : ''}>Optional</option>
  </select>`;
}

// Skills shown per section: the API's lists in the API's order, one row per skill, minus the ones the HM removed.
function shown(section) {
  if (locked()) {
    return getItems(role).filter((i) => i.kind === 'skill' && i.section === section)
      .map((i) => ({ skill_id: i.id, name: i.label, reason: i.reason, user_note: i.user_note }));
  }
  const seen = new Set();
  return ((sugg && sugg[section]) || []).filter((x) => {
    const removable = section === 'needed_for_tasks' || section === 'common_for_role';
    if (seen.has(x.skill_id) || (removable && dropped.has(x.skill_id))) return false;
    seen.add(x.skill_id);
    return true;
  }).map((x) => ({ ...x, user_note: (added.find((a) => a.skill_id === x.skill_id) || {}).user_note }));
}

// Skill hint: one line from the API (ESCO or the reviewed glossary); no hint -> plain name, nothing made up.
// Shown on hover, keyboard focus (tabindex) and tap (click toggles .tip-open); Escape closes it.
function nameWithHint(x) {
  const chip = x.link_scope === 'all_roles' ? ' <small class="kind-chip">across roles</small>' : '';
  if (!x.short_description) return `<span class="req-name">${esc(x.name)}${chip}</span>`;
  const hid = 'hint-' + x.skill_id;
  return `<span class="req-name has-hint" tabindex="0" data-hint="${x.skill_id}" aria-describedby="${hid}">${esc(x.name)}${chip}</span>` +
    `<span class="tip hint-pop" role="tooltip" id="${hid}">${esc(x.short_description)}</span>`;
}

function skillRow(x, section) {
  const canRemove = !locked() && section !== 'company_standard';
  return `<div class="req-item" data-skill="${x.skill_id}">
    <div class="req-line">
      ${tagSelect('skill', x.skill_id, section)}
      ${nameWithHint(x)}
      <button type="button" class="btn-mini" data-why="${x.skill_id}">${openId === x.skill_id ? 'Hide' : 'Details'}</button>
      ${canRemove ? `<button type="button" class="btn-mini danger" data-remove="${x.skill_id}" data-sec="${section}">Remove</button>` : ''}
    </div>
    <p class="reason">${esc(x.reason)}</p>
    ${x.user_note ? `<p class="user-note">Your note: ${esc(x.user_note)}</p>` : ''}
    ${openId === x.skill_id ? `<div class="why">${whyText[x.skill_id] || '<p>Loading…</p>'}</div>` : ''}
  </div>`;
}

function renderGroups() {
  const box = document.getElementById('sec-groups');
  box.innerHTML = `<h2 class="sec-label">Tasks <small>(${ticked.size} of ${groups.length} ticked)</small></h2>
    <p class="muted-s">Tick the task groups this role does. The skills below follow from them.</p>` +
    groups.map((g) => `<div class="group-row${ticked.has(g.iwa_id) ? ' on' : ''}">
      <input type="checkbox" id="g-${g.iwa_id}" data-group="${g.iwa_id}" ${ticked.has(g.iwa_id) ? 'checked' : ''} ${locked() ? 'disabled' : ''}>
      <label class="group-body" for="g-${g.iwa_id}">
        <span class="req-name">${esc(g.iwa)} <small class="kind-chip">${g.common === true ? 'common' : 'Pending'}</small></span>
        <span class="reason">${esc(g.reason)}</span>
        <span class="rep-tasks">${(g.representative_tasks || []).slice(0, 3).map((t) => `<span class="rep-task">${esc(t.wording)}</span>`).join('')}</span>
      </label>
      ${ticked.has(g.iwa_id) ? tagSelect('task', g.iwa_id) : ''}
    </div>`).join('');
}

function renderSection(section) {
  const box = document.getElementById('sec-' + section);
  const list = shown(section);
  let body = list.map((x) => skillRow(x, section)).join('');
  if (section === 'needed_for_tasks') {
    const empty = locked() ? [] : ((sugg && sugg.needed_for_tasks_empty) || []);
    // the API's sentence in place of a skill list, never a "0 skills" count
    body += empty.map((e) => `<div class="empty-note" data-empty="${e.iwa_id}"><b>${esc(e.iwa)}</b><p>${esc(e.reason)}</p></div>`).join('');
    if (!list.length && !empty.length) body = '<p class="muted-s">Tick a task group above to see the skills it needs.</p>';
  }
  if (section === 'added_by_user' && !locked()) {
    body += `<form class="add-row" id="skill-search">
        <input type="text" id="skill-q" maxlength="80" placeholder="Search a skill to add, e.g. ansible">
        <button class="btn-ghost" type="submit">Search</button>
      </form>
      <div class="found">${found.map((s) => `<div class="req-line"><span class="req-name">${esc(s.name)}</span>
        <button type="button" class="btn-mini" data-add="${s.skill_id}" data-name="${esc(s.name)}">Add</button></div>`).join('')}</div>`;
  }
  if (section === 'company_standard' && list.length) body += '<p class="muted-s">Your company asks for these in every role. They cannot be removed.</p>';
  box.innerHTML = `<h2 class="sec-label">${SECTION_LABEL[section]} <small>(${list.length})</small></h2>` + (body || '<p class="muted-s">None.</p>');
}

// Her stats tiles: count and core / optional split.
function renderStats() {
  const taskTags = [...ticked].map((id) => tagOf('task', id));
  const skillTags = [];
  SECTIONS.forEach((s) => shown(s).forEach((x) => skillTags.push(tagOf('skill', x.skill_id, s))));
  const tile = (label, list) => {
    const core = list.filter((t) => t === 'Core').length;
    return `<div class="stat"><span class="stat-k">${label}</span><b>${list.length}</b><span>${core} core · ${list.length - core} optional</span></div>`;
  };
  document.getElementById('stats').innerHTML =
    tile('Tasks', taskTags) + tile('Skills', skillTags) + tile('All requirements', taskTags.concat(skillTags));
}

function render() {
  renderGroups();
  SECTIONS.forEach(renderSection);
  renderStats();
}

async function suggest() {
  sugg = (await api('POST', '/requirements/suggest', {
    role_id: role.roleId, seniority: role.seniority || 'all', iwa_ids: [...ticked],
    added_by_user: added.map((a) => a.skill_id)
  })).data;
}

// The draft's items = ticked task groups + shown suggested skills + the HM's own skills, each with its tag. The API
// keeps the company standard items itself.
function itemsToSave() {
  const out = groups.filter((g) => ticked.has(g.iwa_id))
    .map((g) => ({ kind: 'task', ref_id: g.iwa_id, source: 'posting_data', tag: tagOf('task', g.iwa_id) }));
  const have = new Set();
  ['needed_for_tasks', 'common_for_role'].forEach((sec) => shown(sec).forEach((x) => {
    if (!have.has(x.skill_id)) {
      have.add(x.skill_id);
      out.push({ kind: 'skill', ref_id: x.skill_id, source: 'posting_data', tag: tagOf('skill', x.skill_id, sec) });
    }
  }));
  shown('added_by_user').forEach((x) => {
    if (!have.has(x.skill_id)) {
      have.add(x.skill_id);
      const a = added.find((y) => y.skill_id === x.skill_id) || {};
      out.push({ kind: 'skill', ref_id: x.skill_id, source: 'added_by_user', user_note: a.user_note || null,
        tag: tagOf('skill', x.skill_id, 'added_by_user') });
    }
  });
  return out;
}

async function save() {
  if (locked()) return;
  updateRole(roleId, { dropped: [...dropped] });
  role = await saveItems(roleId, itemsToSave());
  teaser();
}

async function change(fn) {
  try {
    await fn();
    await suggest();
    render();
    await save();
    document.getElementById('save-msg').textContent = 'Saved.';
  } catch (e) {
    showApiError(e);
  }
}

// Experience and education: stored in the draft's details as soon as they change.
async function saveField(event) {
  if (locked()) return;
  try {
    role = await saveDetails(roleId, { [event.target.id]: event.target.value || null });
    document.getElementById('save-msg').textContent = 'Saved.';
  } catch (e) {
    showApiError(e);
  }
}
document.getElementById('experience').addEventListener('change', saveField);
document.getElementById('education').addEventListener('change', saveField);

const board = document.getElementById('board');

board.addEventListener('change', (event) => {
  const g = event.target.dataset.group;
  if (g) change(async () => { if (event.target.checked) ticked.add(g); else ticked.delete(g); });
  const t = event.target.dataset.tag;
  if (t) {
    tags[t] = event.target.value;
    render();
    save().then(() => { document.getElementById('save-msg').textContent = 'Saved.'; }).catch(showApiError);
  }
});

board.addEventListener('click', async (event) => {
  const t = event.target;
  const h = t.closest && t.closest('[data-hint]');
  board.querySelectorAll('.has-hint.tip-open').forEach((el) => { if (el !== h) el.classList.remove('tip-open'); });
  if (h) h.classList.toggle('tip-open');
  if (t.dataset.why) {
    const id = t.dataset.why;
    openId = openId === id ? null : id;
    render();
    if (openId && !whyText[id]) {
      try {
        const w = (await api('GET', '/skills/' + id + '/why?role=' + encodeURIComponent(role.roleId))).data;
        const src = w.description_source === 'esco' ? 'ESCO, European Commission (CC BY 4.0)' : 'project glossary';
        whyText[id] = (w.description ? `<p class="hint-full">${esc(w.description)} <small class="muted-s">Source: ${src}.</small></p>` : '') +
          `<p>${esc(w.summary || '')}</p>` +
          (w.quote && w.quote !== 'Pending' ? `<blockquote>“${esc(w.quote)}”</blockquote>` : '');
      } catch (e) {
        whyText[id] = '<p class="muted-s">No details for this skill.</p>';
      }
      render();
    }
  }
  if (t.dataset.remove) {
    const id = t.dataset.remove;
    change(async () => {
      if (t.dataset.sec === 'added_by_user') added = added.filter((a) => a.skill_id !== id);
      else dropped.add(id);
    });
  }
  if (t.dataset.add) {
    const id = t.dataset.add;
    change(async () => {
      dropped.delete(id);
      if (!added.some((a) => a.skill_id === id)) added.push({ skill_id: id, name: t.dataset.name, user_note: null });
      found = [];
    });
  }
});

board.addEventListener('submit', async (event) => {
  if (event.target.id !== 'skill-search') return;
  event.preventDefault();
  const q = document.getElementById('skill-q').value.trim();
  if (q.length < 2) return;
  try {
    found = (await api('GET', '/skills?q=' + encodeURIComponent(q) + '&limit=5')).data;
    renderSection('added_by_user');
  } catch (e) {
    showApiError(e);
  }
});

document.getElementById('save').addEventListener('click', async () => {
  try {
    await save();
    document.getElementById('save-msg').textContent = 'Draft saved.';
  } catch (e) {
    showApiError(e);
  }
});

document.getElementById('next').addEventListener('click', async () => {
  try {
    await save();
    window.location.href = 'hm-evidence.html?id=' + roleId;
  } catch (e) {
    showApiError(e);
  }
});

// Her teaser: how many core requirements the sample recognition data covers (sample layer, re-keyed in part C).
function teaser() {
  if (typeof evidenceFor !== 'function') return;
  const core = coreItems(getItems(role));
  const covered = core.filter((it) => evidenceFor(it.id).people > 0).length;
  if (core.length) {
    document.getElementById('teaser').textContent =
      covered + ' of ' + core.length + ' core requirements are already recognised inside the organisation. Look inside →';
  }
}

async function init() {
  document.getElementById('role-title').textContent = shortId(role.id) + ' · ' + role.title;
  document.getElementById('teaser').href = 'hm-evidence.html?id=' + roleId;
  document.getElementById('experience').value = role.reqs.experience || '';
  document.getElementById('education').value = role.reqs.education || '';
  if (role.status === 'Changes requested') {
    document.getElementById('lock-msg').innerHTML = '<b>HR asked for changes:</b> ' + esc(role.hrNote || 'no note given') +
      ` · <a href="hm-send.html?id=${roleId}">Send again from step 3 →</a>`;
    document.getElementById('lock-msg').hidden = false;
  }
  if (locked()) {
    board.classList.add('locked');
    document.getElementById('lock-msg').textContent = lockBanner(role);
    document.getElementById('lock-msg').hidden = false;
    document.getElementById('experience').disabled = true;
    document.getElementById('education').disabled = true;
  }
  const saved = getItems(role);
  saved.forEach((i) => { if (i.tag) tags[i.kind + ':' + i.id] = i.tag; });
  ticked = new Set(saved.filter((i) => i.kind === 'task').map((i) => i.id));
  added = saved.filter((i) => i.apiSource === 'added_by_user').map((i) => ({ skill_id: i.id, name: i.label, user_note: i.user_note }));
  try {
    const [page, roles] = await Promise.all([
      api('GET', '/roles/' + role.roleId + '/tasks?seniority=' + encodeURIComponent(role.seniority || 'all')),
      api('GET', '/roles')
    ]);
    const d = page.data;
    // every displayed group (common, or Pending above the cut-off), API order, nothing re-sorted or cut
    groups = d.groups.filter((g) => g.common === true || (g.common === 'Pending' && g.share >= d.common_share));
    const fam = roles.data.find((r) => r.role_id === role.roleId);
    document.getElementById('match').textContent = fam
      ? `Role family: ${fam.role_group}. Task groups and skills come from its job postings.` : '';
    if (!locked()) await suggest();
    render();
    teaser();
  } catch (e) {
    showApiError(e);
  }
}

if (!role) {
  window.location.replace('hm.html');
} else {
  init();
}

board.addEventListener('keydown', (event) => {
  if (event.key !== 'Escape') return;
  board.querySelectorAll('.has-hint').forEach((el) => { el.classList.remove('tip-open'); el.classList.add('tip-hide'); });
});
board.addEventListener('focusout', (event) => {
  const el = event.target.closest && event.target.closest('.has-hint');
  if (el) el.classList.remove('tip-open', 'tip-hide');
});
