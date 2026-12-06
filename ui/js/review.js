// HR step 1 · Review and approve. Two tabs (what was asked for / candidates and intros),
// then the offer, then Approve or Request changes. Read and approve live on one page.
if (user && user.role !== 'HR') window.location.replace(HOME_OF[user.role]);

const roleId = new URLSearchParams(location.search).get('id');
let role = getRole(roleId);
let tab = 'asked';

function esc(text) {
  return String(text).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
}

function askedTab() {
  const items = getItems(role);
  const reqs = role.reqs || {};
  const covered = items.filter((it) => evidenceFor(it.id).people > 0).length;
  const tasks = items.filter((it) => it.kind === 'task');
  return `
    ${role.hmNote ? `<div class="hr-note calm"><b>Note from ${esc(role.owner)}</b><p>${esc(role.hmNote)}</p></div>` : ''}
    <section class="panel-box summary">
      <div class="sum-row"><span>Experience</span><b>${esc(role.experience || 'Not specified')}</b></div>
      <div class="sum-row"><span>Education</span><b>${esc(role.education || 'Not specified')}</b></div>
      <div class="sum-row"><span>Hiring route asked for</span><b>${role.route || 'Not chosen'}</b></div>
      <div class="sum-row"><span>Recognised inside</span><b>${covered} of ${items.length} requirements <span class="sample-chip">Sample data</span></b></div>
    </section>
    <section class="panel-box">
      <h2 class="sec-label">Task groups <small>read-only · the hiring manager owns these</small></h2>
      <ul class="sum-list">${tasks.map((it) => `<li>${esc(it.label)}</li>`).join('') || '<li class="muted-s">None.</li>'}</ul>
    </section>
    ${Object.keys(SECTION_LABEL).map((sec) => {
      const list = items.filter((it) => it.kind === 'skill' && it.section === sec);
      return list.length ? `<section class="panel-box"><h2 class="sec-label">${SECTION_LABEL[sec]}</h2>
        ${list.map((it) => {
          const ev = evidenceFor(it.id);
          return `<div class="req-item"><div class="req-line"><span class="req-name">${esc(it.label)}</span>
            <span class="muted-s">${ev.people ? 'recognised inside (sample)' : ''}</span></div>
            <p class="reason">${esc(it.reason)}</p>${it.user_note ? `<p class="user-note">Manager's note: ${esc(it.user_note)}</p>` : ''}</div>`;
        }).join('')}</section>` : '';
    }).join('')}`;
}

// HR sees a name only for people who opted in to HR visibility (API rule); others stay "Candidate X".
function peopleTab() {
  const cands = candidatesFor();
  const label = `<p class="sample-line"><span class="sample-chip">Sample data</span> ${esc(sampleLabel())}</p>`;
  if (!cands.length) return label + '<section class="panel-box"><p>No internal candidate for these requirements.</p></section>';
  return label + cands.map((c) => `<section class="panel-box cand">
      <div class="cand-head"><div>
        <h2 class="cand-name">${esc(c.name || c.label)}</h2>
        <span class="muted-s">${c.label} to the manager${c.name ? '' : ' · not opted in to HR visibility'}</span>
      </div></div>
      <ul class="cand-list">${(c.reasons || []).map((r) => `<li><span>✓</span>${esc(r)}</li>`).join('')}</ul>
    </section>`).join('');
}

function offerBox() {
  const o = role.offer || { loc: '', type: 'Hybrid', min: '', max: '' };
  const edit = role.status === 'With HR';   // the offer is kept in this browser (not in the API yet)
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
    return ['Approved', 'Sent to TA', 'Posted', 'Filled internally'].includes(role.status)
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
  document.getElementById('role-title').textContent = shortId(role.id) + ' · ' + role.title;
  document.getElementById('role-sub').textContent = 'From ' + role.owner + (role.sent ? ' · sent ' + role.sent : '');
  const state = document.getElementById('state');
  if (role.status === 'Changes requested') state.innerHTML = `<p class="lock-msg">Sent back to ${esc(role.owner)}: “${esc(role.hrNote || '')}”</p>`;
  else if (role.status === 'Draft') state.innerHTML = '<p class="lock-msg">This role is a draft. The hiring manager has not sent it.</p>';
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

document.getElementById('board').addEventListener('click', async (event) => {
  const t = event.target;
  if (t.dataset.tab) {
    tab = t.dataset.tab;
    render();
    return;
  }
  if (t.id !== 'approve' && t.id !== 'changes') return;
  const note = document.getElementById('hr-note').value.trim();
  const offer = readOffer();
  const msg = document.getElementById('decide-msg');
  try {
    if (t.id === 'changes') {
      if (!note) { msg.textContent = 'Add a note so the manager knows what to change.'; return; }
      updateRole(roleId, { offer: offer });
      await moveRole(roleId, 'Draft', note);           // API: HR sends it back to Draft, with the note
    } else {
      if (!offer.loc) { msg.textContent = 'Add a location to the offer first.'; return; }
      if (!!offer.min !== !!offer.max) { msg.textContent = 'Give both salary numbers, or leave both empty.'; return; }
      updateRole(roleId, { offer: offer, hrNote: note });
      await moveRole(roleId, 'Approved');
    }
    location.reload();
  } catch (e) {
    showApiError(e);
  }
});

if (!role) window.location.replace('hr.html');
else loadEvidence(roleId).then(render);
