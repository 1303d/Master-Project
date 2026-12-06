// Step 4 · Send to HR: summary, then Send. While it is with HR the HM can only Recall.
if (user && user.role !== 'HM') window.location.replace(HOME_OF[user.role]);

const roleId = new URLSearchParams(location.search).get('id');
let role = getRole(roleId);

function esc(text) {
  return String(text).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
}

function missing() {
  const out = [];
  if (!getItems(role).some((it) => it.kind === 'task')) out.push('at least one task group (step 1)');
  if (!role.route) out.push('a hiring route (step 3)');
  return out;
}

function renderState() {
  const box = document.getElementById('state');
  if (role.status === 'With HR') {
    box.innerHTML = `<p class="lock-msg">${lockBanner(role)}</p>`;
  } else if (role.status === 'Approved') {
    box.innerHTML = `<p class="lock-msg ok">Approved by HR. HR is now sending it out.</p>`;
  } else if (role.status === 'Sent to TA') {
    box.innerHTML = `<p class="lock-msg ok">Sent to talent acquisition on ${role.postedOn}. They post it.</p>`;
  } else if (isLive(role)) {
    box.innerHTML = `<p class="lock-msg ok">Posted on ${role.postedOn}. <a href="ta.html?id=${roleId}">View job posting →</a></p>`;
  } else if (role.status === 'Filled internally') {
    box.innerHTML = `<p class="lock-msg ok">Filled internally. Nothing went outside.</p>`;
  } else if (role.status === 'Changes requested') {
    box.innerHTML = `<div class="hr-note"><b>HR asked for changes</b><p>${esc(role.hrNote || 'No note given.')}</p><span class="muted-s">Make the changes, then come back here and send again.</span>
      <div class="note-actions"><a class="btn-forge small link-btn" href="hm-requirements.html?id=${roleId}">Edit requirements</a><a class="btn-ghost" href="hm-route.html?id=${roleId}">Edit hiring route</a></div></div>`;
  } else {
    box.innerHTML = '';
  }
}

function renderSummary() {
  const items = getItems(role);
  const core = coreItems(items);
  const covered = core.filter((it) => evidenceFor(it.id).people > 0).length;
  const reqs = role.reqs || {};
  const intros = introsFor();
  document.getElementById('summary').innerHTML = `
    <section class="panel-box summary">
      <div class="sum-row"><span>Experience</span><b>${esc(reqs.experience || 'Not specified')}</b></div>
      <div class="sum-row"><span>Education</span><b>${esc(reqs.education || 'Not specified')}</b></div>
      <div class="sum-row"><span>Requirements</span><b>${items.filter((it) => it.kind === 'task').length} task groups · ${items.filter((it) => it.kind === 'skill').length} skills</b></div>
      <div class="sum-row"><span>Recognised inside</span><b>${covered} of ${core.length} requirements <span class="sample-chip">Sample data</span></b></div>
      <div class="sum-row"><span>Hiring route</span><b>${role.route || '<span class="muted-s">Not chosen</span>'}</b></div>
      <div class="sum-row"><span>Intro requests</span><b>${intros.length ? intros.map((x) => x.candidate_label + ': ' + esc(introText(x).text)).join('<br>') : 'None'}</b></div>
    </section>
    ${Object.keys(SECTION_LABEL).map((sec) => {
      const list = items.filter((it) => it.kind === 'skill' && it.section === sec);
      return list.length ? `<section class="panel-box"><h2 class="sec-label">${SECTION_LABEL[sec]}</h2>
        <ul class="sum-list">${list.map((it) => `<li>${esc(it.label)}<br><span class="reason">${esc(it.reason)}</span></li>`).join('')}</ul></section>` : '';
    }).join('')}
    <section class="panel-box">
      <h2 class="sec-label">Task groups</h2>
      <ul class="sum-list">${items.filter((it) => it.kind === 'task').map((it) => `<li>${esc(it.label)}</li>`).join('') || '<li class="muted-s">None yet</li>'}</ul>
    </section>
    ${role.status === 'Draft' || role.status === 'Changes requested' ? `
    <section class="panel-box">
      <label class="sec-label" for="note">Note for HR (optional)</label>
      <textarea id="note" class="note" rows="3" maxlength="400" placeholder="Anything HR should know, e.g. budget or start date">${esc(role.hmNote || '')}</textarea>
    </section>` : ''}`;
}

function renderActions() {
  const back = `<a class="btn-ghost" href="hm-route.html?id=${roleId}">← Back</a>`;
  let main = '';
  if (role.status === 'Draft' || role.status === 'Changes requested') {
    const gaps = missing();
    main = gaps.length
      ? `<span class="form-msg err">Still needed: ${gaps.join(', ')}.</span><button class="btn-forge" disabled>Send to HR</button>`
      : `<button class="btn-forge" id="send">${role.status === 'Draft' ? 'Send to HR' : 'Send again'}</button>`;
  } else if (role.status === 'With HR') {
    main = '<span class="muted-s">Waiting for HR. (Recall is not in the API yet: HR can send it back.)</span>';
  } else {
    main = '<a class="btn-forge link-btn" href="hm.html">Back to My roles</a>';
  }
  document.getElementById('send-actions').innerHTML = back + main;
}

function render() {
  renderState();
  renderSummary();
  renderActions();
}

document.getElementById('board').addEventListener('click', async (event) => {
  if (event.target.id === 'send') {
    const note = document.getElementById('note').value.trim();
    try {
      updateRole(roleId, { hmNote: note });
      await moveRole(roleId, 'With HR', note || undefined);
      location.reload();
    } catch (e) {
      showApiError(e);
    }
  }
});

if (!role) {
  window.location.replace('hm.html');
} else {
  document.getElementById('role-title').textContent = shortId(role.id) + ' · ' + role.title;
  loadEvidence(roleId).then(render);
}
