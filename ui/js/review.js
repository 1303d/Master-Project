// HR step 1 · Review and approve. HR sees the role the way the job posting will show it (what you will do,
// what you need, nice to have), then the offer, then Approve or Request changes. No people, no recognition
// numbers and no market shares here: HR approves the posting, not the people (decided with Priyanka, 8 Dec).
requireRole('HR');

const roleId = new URLSearchParams(location.search).get('id');
let role = getRole(roleId);

function esc(text) {
  return String(text).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
}

function bullets(items) {
  return '<ul class="sum-list">' + items.map((it) => `<li>${esc(it.label)}</li>`).join('') + '</ul>';
}

// The posting preview: the same three blocks as the job posting (ta.js), built from the hiring manager's items.
function postingPreview() {
  const items = getItems(role);
  const reqs = role.reqs || {};
  const tasks = items.filter((it) => it.kind === 'task');
  const must = items.filter((it) => it.kind !== 'task' && it.tag === 'Core');
  const nice = items.filter((it) => it.kind !== 'task' && it.tag !== 'Core');
  return `
    ${role.hmNote ? `<div class="hr-note calm"><b>Note from ${esc(role.owner)}</b><p>${esc(role.hmNote)}</p></div>` : ''}
    <section class="panel-box summary">
      <div class="sum-row"><span>Posting asked for</span><b>${role.route === 'Internal' ? 'Internal · employees only' : 'External · public careers page'}</b></div>
      <div class="sum-row"><span>Experience</span><b>${esc(reqs.experience || 'Not specified')}</b></div>
      <div class="sum-row"><span>Education</span><b>${esc(reqs.education || 'Not specified')}</b></div>
    </section>
    <section class="panel-box posting-preview">
      <span class="step-tag">Job posting preview</span>
      <h2 class="pp-title">${esc(role.title)}</h2>
      <p class="muted-s">Read-only: the hiring manager owns the requirements. Ask for changes below if something is off.</p>
      ${tasks.length ? `<h3 class="sec-label">What you will do</h3>${bullets(tasks)}` : ''}
      ${must.length ? `<h3 class="sec-label">What you need</h3>${bullets(must)}` : ''}
      ${nice.length ? `<h3 class="sec-label">Nice to have</h3>${bullets(nice)}` : ''}
      ${items.length ? '' : '<p class="muted-s">No requirements saved yet.</p>'}
    </section>`;
}

function offerBox() {
  const o = role.offer || { loc: '', type: 'Hybrid', min: '', max: '' };
  const edit = role.status === 'With HR';
  const dis = edit ? '' : 'disabled';
  return `<h2 class="sec-label">Offer <small>shown in the job posting</small></h2>
    <div class="offer-grid">
      <label>Location<input id="o-loc" class="input" value="${esc(o.loc)}" placeholder="e.g. Boston, MA" ${dis}></label>
      <label>Work type<select id="o-type" class="select" ${dis}>${['On-site', 'Hybrid', 'Remote'].map((t) => `<option ${o.type === t ? 'selected' : ''}>${t}</option>`).join('')}</select></label>
      <label>Salary minimum<input id="o-min" class="input" value="${esc(o.min)}" placeholder="e.g. $110,000" ${dis}></label>
      <label>Salary maximum<input id="o-max" class="input" value="${esc(o.max)}" placeholder="e.g. $140,000" ${dis}></label>
    </div>`;
}

function decideBox() {
  if (role.status !== 'With HR') {
    return role.status === 'Approved' || isLive(role) || role.status === 'Filled internally'
      ? `<a class="btn-forge link-btn" href="hr-send.html?id=${roleId}">Continue →</a>`
      : '<a class="btn-ghost" href="hr.html">← Reviews</a>';
  }
  return `<label class="sec-label" for="hr-note">Your note to ${esc(role.owner)}</label>
    <textarea id="hr-note" class="note" rows="3" maxlength="400" placeholder="Required if you request changes, e.g. which requirement to rethink"></textarea>
    <div class="actions">
      <span class="form-msg err" id="decide-msg"></span>
      <button class="btn-ghost" id="changes">Request changes</button>
      <button class="btn-forge" id="approve">Approve</button>
    </div>`;
}

function render() {
  document.getElementById('role-title').textContent = shortId(role.id) + ' · ' + role.title;
  document.getElementById('role-sub').textContent = 'From ' + role.owner + (role.sent ? ' · sent ' + role.sent : '');
  const state = document.getElementById('state');
  if (role.status === 'Changes requested') state.innerHTML = `<p class="lock-msg">Sent back to ${esc(role.owner)}: “${esc(role.hrNote || '')}”</p>`;
  else if (role.status === 'Draft') state.innerHTML = '<p class="lock-msg">The hiring manager recalled this role. It is a draft again.</p>';
  else if (role.status !== 'With HR') state.innerHTML = `<p class="lock-msg ok">You approved this role on ${role.reviewed}.</p>`;
  else state.innerHTML = '';
  document.getElementById('tab-body').innerHTML = postingPreview();
  document.getElementById('offer').innerHTML = offerBox();
  document.getElementById('decide').innerHTML = decideBox();
}

function readOffer() {
  const v = (id) => document.getElementById(id).value.trim();
  return { loc: v('o-loc'), type: v('o-type'), min: v('o-min'), max: v('o-max') };
}

// "$110,000" -> 110000; empty -> null (the API takes whole numbers, both or neither).
function money(text) {
  const digits = String(text || '').split('.')[0].replace(/[^0-9]/g, '');
  return digits ? Number(digits) : null;
}

document.getElementById('board').addEventListener('click', async (event) => {
  const t = event.target;
  if (t.id !== 'approve' && t.id !== 'changes') return;
  const note = document.getElementById('hr-note').value.trim();
  const offer = readOffer();
  const msg = document.getElementById('decide-msg');
  const apiOffer = { loc: offer.loc, type: offer.type, min: money(offer.min), max: money(offer.max) };
  try {
    if (t.id === 'changes') {
      if (!note) { msg.textContent = 'Add a note so the manager knows what to change.'; return; }
      if (offer.loc) await saveDetails(roleId, { offer: apiOffer });
      role = await moveRole(roleId, 'Changes requested', note);
    } else {
      if (!offer.loc) { msg.textContent = 'Add a location to the offer first.'; return; }
      if ((apiOffer.min === null) !== (apiOffer.max === null)) { msg.textContent = 'Give both salary numbers, or leave both empty.'; return; }
      if (apiOffer.min !== null && apiOffer.max < apiOffer.min) { msg.textContent = 'The maximum is below the minimum.'; return; }
      await saveDetails(roleId, { offer: apiOffer });
      role = await moveRole(roleId, 'Approved', note);
    }
  } catch (e) {
    showApiError(e);
    return;
  }
  render();
});

if (!role) window.location.replace('hr.html');
else render();
