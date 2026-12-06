// HR step 2 · Send it. Internal / External / Both, starting from what the HM asked for.
//   Internal -> Posted internally (employees only)
//   External -> Posted (public job posting)
//   Both     -> Posted internally first; then "Filled inside" or "Not filled: post externally"
if (user && user.role !== 'HR') window.location.replace('hm.html');

const roleId = new URLSearchParams(location.search).get('id');
let role = getRole(roleId);
let pick = role ? role.postType || role.route || 'Both' : 'Both';

const HOW = {
  Internal: 'Employees only. Nothing goes outside.',
  External: 'Straight to the market: the job posting goes public.',
  Both: 'Employees first. If nobody inside takes it, you send it outside from here.'
};

function render() {
  const box = document.getElementById('body');
  const link = `<a href="ta.html?id=${roleId}">View the posting →</a> · <a href="hr-engage.html?id=${roleId}">Engagement →</a>`;

  if (role.status === 'With HR' || role.status === 'Changes requested' || role.status === 'Draft') {
    box.innerHTML = `<section class="panel-box"><h2 class="sec-label">Approve it first</h2>
      <p class="muted-s">Sending out opens once the role is approved in step 1.</p>
      <a class="btn-ghost" href="hr-review.html?id=${roleId}">← Review and approve</a></section>`;
    return;
  }

  if (role.status === 'Approved') {
    box.innerHTML = `
      <p class="muted-s">${esc(role.owner)} asked for: <b>${role.route || 'not chosen'}</b></p>
      <div class="route-grid">${['Internal', 'External', 'Both'].map((k) => `
        <button type="button" class="route ${pick === k ? 'on' : ''}" data-pick="${k}"><b>${k}</b><span>${HOW[k]}</span></button>`).join('')}
      </div>
      <div class="actions">
        <a class="btn-ghost" href="hr-review.html?id=${roleId}">← Back</a>
        <button class="btn-forge" id="send-out">Send it</button>
      </div>`;
    return;
  }

  if (role.status === 'Posted internally') {
    box.innerHTML = `<p class="lock-msg ok">Posted internally on ${role.postedOn}. ${link}</p>
      ${role.postType === 'Both' ? `<section class="panel-box"><h2 class="sec-label">Did someone inside take it?</h2>
        <div class="actions left">
          <button class="btn-ghost" id="filled">Yes: mark filled internally</button>
          <button class="btn-forge" id="go-external">No: post externally</button>
        </div></section>` : `<section class="panel-box"><div class="actions left"><button class="btn-ghost" id="filled">Mark filled internally</button></div></section>`}`;
    return;
  }

  if (role.status === 'Posted') {
    box.innerHTML = `<p class="lock-msg ok">Posted externally on ${role.postedOn}${role.postType === 'Both' ? ', after going inside first' : ''}. ${link}</p>`;
    return;
  }

  box.innerHTML = `<p class="lock-msg ok">Filled internally on ${role.postedOn}. Nothing goes outside.</p>`;
}

function esc(text) {
  return String(text).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
}

document.getElementById('board').addEventListener('click', (event) => {
  const t = event.target.closest('[data-pick], #send-out, #filled, #go-external');
  if (!t) return;
  if (t.dataset.pick) { pick = t.dataset.pick; render(); return; }
  if (t.id === 'send-out') {
    role = updateRole(roleId, { postType: pick, status: pick === 'External' ? 'Posted' : 'Posted internally', postedOn: today() });
  }
  if (t.id === 'filled') role = updateRole(roleId, { status: 'Filled internally', postedOn: today() });
  if (t.id === 'go-external') role = updateRole(roleId, { status: 'Posted', postedOn: today() });
  render();
});

if (!role) window.location.replace('hr.html');
else {
  document.getElementById('role-title').textContent = role.id + ' · ' + role.title;
  render();
}
