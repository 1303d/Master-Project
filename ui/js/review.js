// HR step 1 · Review and approve. Two tabs (what was asked for / candidates and intros),
// then the offer, then Approve or Request changes. Read and approve live on one page.
if (user && user.role !== 'HR') window.location.replace('hm.html');

const roleId = new URLSearchParams(location.search).get('id');
let role = getRole(roleId);
let tab = 'asked';

function esc(text) {
  return String(text).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
}

function share(it) {
  return it.n ? Math.round((it.n / it.N) * 100) + '%' : 'added by manager';
}

function askedTab() {
  const items = getItems(role);
  const core = coreItems(items);
  const optional = items.filter((it) => it.tag !== 'Core');
  const reqs = role.reqs || {};
  const covered = core.filter((it) => evidenceFor(it.id).people > 0).length;
  return `
    ${role.hmNote ? `<div class="hr-note calm"><b>Note from ${esc(role.owner)}</b><p>${esc(role.hmNote)}</p></div>` : ''}
    <section class="panel-box summary">
      <div class="sum-row"><span>Experience</span><b>${esc(reqs.experience || 'Not specified')}</b></div>
      <div class="sum-row"><span>Education</span><b>${esc(reqs.education || 'Not specified')}</b></div>
      <div class="sum-row"><span>Hiring route asked for</span><b>${role.route || 'Not chosen'}</b></div>
      <div class="sum-row"><span>Recognised inside</span><b>${covered} of ${core.length} core requirements</b></div>
    </section>
    <section class="panel-box">
      <h2 class="sec-label">Core requirements <small>read-only · the hiring manager owns these</small></h2>
      <table class="table flat">
        <thead><tr><th>Requirement</th><th>In postings</th><th>Recognised inside</th></tr></thead>
        <tbody>${core.map((it) => {
          const ev = evidenceFor(it.id);
          return `<tr><td>${esc(it.label)}${it.kind === 'task' ? ' <span class="muted-s">(task)</span>' : ''}</td>
            <td class="num">${it.kind === 'task' ? '–' : share(it)}</td>
            <td class="num">${ev.people ? ev.moments + '× · ' + ev.people + ' people' : '<span class="thin">gap</span>'}</td></tr>`;
        }).join('') || '<tr><td colspan="3">No core requirements.</td></tr>'}</tbody>
      </table>
    </section>
    <section class="panel-box">
      <h2 class="sec-label">Optional</h2>
      <p class="muted-s">${optional.map((it) => esc(it.label)).join(' · ') || 'None'}</p>
    </section>`;
}

// HR may see names (HR is the one who contacts people). Only opted-in people are listed.
function peopleTab() {
  const cands = candidatesFor(getItems(role));
  const intros = role.intros || [];
  if (!cands.length) return '<section class="panel-box"><p>No one who opted in matches this role.</p></section>';
  return cands.map((c) => {
    const i = intros.findIndex((x) => x.personId === c.person.id);
    const intro = intros[i];
    return `<section class="panel-box cand">
      <div class="cand-head">
        <div>
          <h2 class="cand-name">${esc(c.person.name)}</h2>
          <span class="muted-s">${esc(c.person.team)} · ${c.label} to the manager · shows ${c.shown.length} core requirements · ${c.moments} moments</span>
        </div>
        ${!intro ? '<span class="muted-s">No intro asked</span>'
          : intro.status === 'Requested'
            ? `<div class="intro-actions"><span class="status s-with-hr">Intro asked by ${esc(role.owner)}</span>
                <button type="button" class="btn-mini ok" data-i="${i}" data-answer="Agreed">They agreed</button>
                <button type="button" class="btn-mini" data-i="${i}" data-answer="Declined">They declined</button></div>`
            : `<span class="status ${introText(intro).cls}">${intro.status === 'Agreed' ? 'Agreed · manager sees the name' : 'Declined · manager told'}</span>`}
      </div>
      <ul class="cand-list">${c.shown.map((it) => `<li><span>✓</span>${esc(it.label)} <em>${c.person.ev[it.id][0]} · ${c.person.ev[it.id][1]}×</em></li>`).join('')}</ul>
    </section>`;
  }).join('');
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
      : '<a class="btn-ghost" href="hr.html">← Back to My reviews</a>';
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
  document.getElementById('role-title').textContent = role.id + ' · ' + role.title;
  document.getElementById('role-sub').textContent = 'From ' + role.owner + (role.sent ? ' · sent ' + role.sent : '');
  const state = document.getElementById('state');
  if (role.status === 'Changes requested') state.innerHTML = `<p class="lock-msg">Sent back to ${esc(role.owner)}: “${esc(role.hrNote || '')}”</p>`;
  else if (role.status === 'Draft') state.innerHTML = '<p class="lock-msg">The hiring manager recalled this role. It is a draft again.</p>';
  else if (role.status !== 'With HR') state.innerHTML = `<p class="lock-msg ok">You approved this role on ${role.reviewed}.</p>`;
  else state.innerHTML = '';
  document.querySelectorAll('[data-tab]').forEach((b) => b.classList.toggle('on', b.dataset.tab === tab));
  document.getElementById('tab-body').innerHTML = tab === 'asked' ? askedTab() : peopleTab();
  document.getElementById('offer').innerHTML = offerBox();
  document.getElementById('decide').innerHTML = decideBox();
}

function readOffer() {
  const v = (id) => document.getElementById(id).value.trim();
  return { loc: v('o-loc'), type: v('o-type'), min: v('o-min'), max: v('o-max') };
}

document.getElementById('board').addEventListener('click', (event) => {
  const t = event.target;
  if (t.dataset.tab) {
    tab = t.dataset.tab;
    render();
    return;
  }
  if (t.dataset.answer) {
    const intros = role.intros.slice();
    intros[Number(t.dataset.i)] = { ...intros[Number(t.dataset.i)], status: t.dataset.answer, answered: today(), seen: false };
    role = updateRole(roleId, { intros: intros });
    render();
    return;
  }
  if (t.id !== 'approve' && t.id !== 'changes') return;
  const note = document.getElementById('hr-note').value.trim();
  const offer = readOffer();
  const msg = document.getElementById('decide-msg');
  if (t.id === 'changes') {
    if (!note) { msg.textContent = 'Add a note so the manager knows what to change.'; return; }
    role = updateRole(roleId, { status: 'Changes requested', hrNote: note, offer: offer, reviewed: today() });
  } else {
    if (!offer.loc) { msg.textContent = 'Add a location to the offer first.'; return; }
    if (!!offer.min !== !!offer.max) { msg.textContent = 'Give both salary numbers, or leave both empty.'; return; }
    role = updateRole(roleId, { status: 'Approved', hrNote: note, offer: offer, reviewed: today() });
  }
  render();
});

if (!role) window.location.replace('hr.html');
else render();
