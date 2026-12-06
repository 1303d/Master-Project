// HR step 2 · Send it. Internal / External / Both, starting from what the HM asked for.
// API: every choice moves Approved -> Sent to TA (the choice is kept in this browser; the API has no hiring route
// yet). TA then marks it Posted. "Filled internally" (Approved -> Filled internally) needs a note.
if (user && user.role !== 'HR') window.location.replace(HOME_OF[user.role]);

const roleId = new URLSearchParams(location.search).get('id');
let role = getRole(roleId);
let pick = role ? role.postType || role.route || 'Both' : 'Both';

const HOW = {
  Internal: 'Employees only.',
  External: 'Public job posting.',
  Both: 'Employees first, then outside.'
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
        <button class="btn-ghost" id="filled">Filled internally</button>
        <button class="btn-forge" id="send-out">Send it to TA</button>
      </div>`;
    return;
  }

  if (role.status === 'Sent to TA') {
    box.innerHTML = `<p class="lock-msg ok">Sent to talent acquisition on ${role.postedOn} (${esc(role.postType || 'route not chosen')}). TA posts it.</p>`;
    return;
  }

  if (role.status === 'Posted') {
    box.innerHTML = `<p class="lock-msg ok">Posted on ${role.postedOn}. ${link}</p>`;
    return;
  }

  box.innerHTML = `<p class="lock-msg ok">Filled internally on ${role.postedOn}. Nothing goes outside.</p>`;
}

function esc(text) {
  return String(text).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
}

document.getElementById('board').addEventListener('click', async (event) => {
  const t = event.target.closest('[data-pick], #send-out, #filled');
  if (!t) return;
  if (t.dataset.pick) { pick = t.dataset.pick; render(); return; }
  try {
    if (t.id === 'send-out') {
      updateRole(roleId, { postType: pick });
      await moveRole(roleId, 'Sent to TA');
    }
    if (t.id === 'filled') await moveRole(roleId, 'Filled internally', 'Filled internally (marked by HR).');
    location.reload();
  } catch (e) {
    showApiError(e);
  }
});

if (!role) window.location.replace('hr.html');
else {
  document.getElementById('role-title').textContent = shortId(role.id) + ' · ' + role.title;
  render();
}
