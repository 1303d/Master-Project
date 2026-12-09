// Step 3 · Send to HR: summary, then Send. The role goes to HR whether it will be posted inside
// (employees only) or outside (public). While it is with HR the HM can only Recall.
requireRole('HM');

const roleId = new URLSearchParams(location.search).get('id');
let role = getRole(roleId);

function esc(text) {
  return String(text).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
}

function missing() {
  const out = [];
  if (!coreItems(getItems(role)).length) out.push('at least one core requirement (step 1)');
  if (role.route !== 'Internal' && role.route !== 'External') out.push('“Post internally” or “Hire externally” on Look inside (step 2)');
  return out;
}

function renderState() {
  const box = document.getElementById('state');
  if (role.status === 'With HR') {
    box.innerHTML = `<p class="lock-msg">${lockBanner(role)}</p>`;
  } else if (role.status === 'Approved') {
    box.innerHTML = `<p class="lock-msg ok">Approved by HR. HR is now posting it.</p>`;
  } else if (role.status === 'Posted internally') {
    const n = loadApps().filter((a) => a.roleId === roleId).length;
    box.innerHTML = `<p class="lock-msg ok">Posted internally by HR on ${role.postedOn}. Employees can see it in Openings and apply.
      ${n ? `<a href="hm-evidence.html?id=${roleId}">${n} ${n === 1 ? 'employee has' : 'employees have'} applied →</a>` : 'No applications yet.'}</p>`;
  } else if (isLive(role)) {
    box.innerHTML = `<p class="lock-msg ok">${role.status} by HR on ${role.postedOn}. <a href="ta.html?id=${roleId}">View job posting →</a></p>`;
  } else if (role.status === 'Filled internally') {
    box.innerHTML = `<p class="lock-msg ok">Filled internally. Nothing went outside.</p>`;
  } else if (role.status === 'Changes requested') {
    box.innerHTML = `<div class="hr-note"><b>HR asked for changes</b><p>${esc(role.hrNote || 'No note given.')}</p><span class="muted-s">Make the changes, then come back here and send again.</span>
      <div class="note-actions"><a class="btn-forge small link-btn" href="hm-requirements.html?id=${roleId}">Edit</a><a class="btn-ghost" href="hm-evidence.html?id=${roleId}">Look inside</a></div></div>`;
  } else {
    box.innerHTML = '';
  }
}

function renderSummary() {
  const items = getItems(role);
  const core = coreItems(items);
  const covered = core.filter((it) => evidenceFor(it.id).people > 0).length;
  const reqs = role.reqs || {};
  document.getElementById('summary').innerHTML = `
    <section class="panel-box summary">
      <div class="sum-row"><span>Experience</span><b>${esc(reqs.experience || 'Not specified')}</b></div>
      <div class="sum-row"><span>Education</span><b>${esc(reqs.education || 'Not specified')}</b></div>
      <div class="sum-row"><span>Requirements</span><b>${core.length} core · ${items.length - core.length} optional</b></div>
      <div class="sum-row"><span>Recognised inside</span><b>${covered} of ${core.length} core requirements</b></div>
      <div class="sum-row"><span>Posting</span><b>${role.route === 'Internal' ? 'Internal · employees only' : role.route === 'External' ? 'External · public careers page' : '<span class="muted-s">Not chosen yet (step 2)</span>'}</b></div>
    </section>
    <section class="panel-box">
      <h2 class="sec-label">Core requirements</h2>
      <ul class="sum-list">${core.map((it) => `<li>${esc(it.label)}</li>`).join('') || '<li class="muted-s">None yet</li>'}</ul>
    </section>
    ${role.status === 'Draft' || role.status === 'Changes requested' ? `
    <section class="panel-box">
      <label class="sec-label" for="note">Note for HR (optional)</label>
      <textarea id="note" class="note" rows="3" maxlength="400" placeholder="Anything HR should know, e.g. budget or start date">${esc(role.hmNote || '')}</textarea>
    </section>` : ''}`;
}

function renderActions() {
  const back = `<a class="btn-ghost" href="hm-evidence.html?id=${roleId}">← Look inside</a>`;
  let main = '';
  if (role.status === 'Draft' || role.status === 'Changes requested') {
    const gaps = missing();
    main = gaps.length
      ? `<span class="form-msg err">Still needed: ${gaps.join(', ')}.</span><button class="btn-forge" disabled>Send to HR</button>`
      : `<button class="btn-forge" id="send">${role.status === 'Draft' ? 'Send to HR' : 'Send again'}</button>`;
  } else if (role.status === 'With HR') {
    main = '<button class="btn-ghost" id="recall">Recall</button>';
  } else {
    main = '<a class="btn-forge link-btn" href="hm.html">My roles</a>';
  }
  document.getElementById('send-actions').innerHTML = back + main;
}

function render() {
  renderState();
  renderSummary();
  renderActions();
}

// Send and recall are real status moves (POST /requisitions/{id}/transitions).
document.getElementById('board').addEventListener('click', async (event) => {
  try {
    if (event.target.id === 'send') {
      const note = document.getElementById('note').value.trim();
      role = await moveRole(roleId, 'With HR', note);
      render();
    }
    if (event.target.id === 'recall') {
      role = await moveRole(roleId, 'Draft');
      render();
    }
  } catch (e) {
    showApiError(e);
  }
});

if (!role) {
  window.location.replace('hm.html');
} else {
  document.getElementById('role-title').textContent = shortId(role.id) + ' · ' + role.title;
  render();
}
