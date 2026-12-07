// HR step 2 · Post it, the way the hiring manager asked: inside (employees only, shown in
// their Openings) or outside (public careers page). An internal posting can later be marked
// filled internally, or also posted outside.
requireRole('HR');

const roleId = new URLSearchParams(location.search).get('id');
let role = getRole(roleId);

function render() {
  const box = document.getElementById('body');
  const link = `<a href="ta.html?id=${roleId}">View the posting →</a>`;

  if (role.status === 'With HR' || role.status === 'Changes requested' || role.status === 'Draft') {
    box.innerHTML = `<section class="panel-box"><h2 class="sec-label">Approve it first</h2>
      <p class="muted-s">Sending out opens once the role is approved in step 1.</p>
      <a class="btn-ghost" href="hr-review.html?id=${roleId}">← Review</a></section>`;
    return;
  }

  if (role.status === 'Approved') {
    const o = role.offer || {};
    const core = coreItems(getItems(role));
    const inside = role.route === 'Internal';
    box.innerHTML = `
      <section class="panel-box summary">
        <h2 class="sec-label">${inside ? 'Internal posting · employees only' : 'Public job posting'}</h2>
        <div class="sum-row"><span>Role</span><b>${esc(role.title)}</b></div>
        <div class="sum-row"><span>Hiring manager</span><b>${esc(role.owner)}</b></div>
        <div class="sum-row"><span>Location</span><b>${esc(o.loc || 'Not set')}${o.type ? ' · ' + esc(o.type) : ''}</b></div>
        <div class="sum-row"><span>Salary</span><b>${o.min && o.max ? esc(o.min) + ' – ' + esc(o.max) : 'Not shown'}</b></div>
        <div class="sum-row"><span>Core requirements</span><b>${core.length}</b></div>
      </section>
      <div class="actions">
        <a class="btn-ghost" href="hr-review.html?id=${roleId}">← Back</a>
        <button class="btn-forge" id="${inside ? 'post-inside' : 'send-out'}">${inside ? 'Post internally' : 'Post externally'}</button>
      </div>`;
    return;
  }

  if (role.status === 'Posted internally') {
    const n = loadApps().filter((a) => a.roleId === roleId).length;
    box.innerHTML = `<p class="lock-msg ok">Posted internally on ${role.postedOn}. Employees see it in Openings. ${n ? `${n} applied so far.` : 'No applications yet.'}</p>
      <section class="panel-box"><h2 class="sec-label">Filled by someone inside?</h2>
        <div class="actions left">
          <button class="btn-ghost" id="filled">Mark filled</button>
          <button class="btn-forge" id="go-external">Post externally</button>
        </div></section>`;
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
  const t = event.target.closest('#send-out, #post-inside, #filled, #go-external');
  if (!t) return;
  if (t.id === 'send-out') {
    role = updateRole(roleId, { postType: 'External', status: 'Posted', postedOn: today() });
  }
  if (t.id === 'post-inside') {
    role = updateRole(roleId, { postType: 'Internal', status: 'Posted internally', postedOn: today() });
  }
  if (t.id === 'filled') role = updateRole(roleId, { status: 'Filled internally', postedOn: today() });
  if (t.id === 'go-external') role = updateRole(roleId, { postType: 'Both', status: 'Posted', postedOn: today() });
  render();
});

if (!role) window.location.replace('hr.html');
else {
  document.getElementById('role-title').textContent = role.id + ' · ' + role.title;
  render();
}
