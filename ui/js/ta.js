// Static job posting, built from an approved role. Public: no sign-in needed, and no
// internal evidence or names ever appear here.
const roleId = new URLSearchParams(location.search).get('id');
const role = roleId ? getRole(roleId) : null;
const box = document.getElementById('posting');

function esc(text) {
  return String(text).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
}

function list(items) {
  return '<ul class="sum-list">' + items.map((it) => `<li>${esc(it.label)}</li>`).join('') + '</ul>';
}

if (!roleId) {
  // No job ID: show the careers page, every live posting.
  const live = loadRoles().filter(isLive);
  box.innerHTML = `
    <span class="step-tag">Careers</span>
    <h1>Open roles</h1>
    <p class="page-sub">${live.length} open ${live.length === 1 ? 'role' : 'roles'}</p>
    ${live.length ? live.map((r) => `
      <a class="job-card" href="ta.html?id=${r.id}">
        <div><b>${esc(r.title)}</b><span class="muted-s">${r.id}${r.offer ? ' · ' + esc(r.offer.loc) + ' · ' + esc(r.offer.type) : ''}</span></div>
        <span class="job-tag">${r.status === 'Posted internally' ? 'Employees only' : 'Open to all'}</span>
      </a>`).join('') : '<p class="muted-s">No open roles right now. Roles appear here once HR sends them out.</p>'}`;
} else if (!role || !isLive(role)) {
  box.innerHTML = '<h1>This posting is not live</h1><p class="page-sub">It appears here once HR sends the approved role out.</p><a class="back" href="ta.html">← All open roles</a>';
} else {
  const items = getItems(role);
  const reqs = role.reqs || {};
  const owner = USERS.find((u) => u.name === role.owner);
  const team = owner ? owner.title.split('·').pop().trim() : '';
  const tasks = items.filter((it) => it.kind === 'task');
  const must = items.filter((it) => it.kind !== 'task' && it.tag === 'Core');
  const nice = items.filter((it) => it.kind !== 'task' && it.tag !== 'Core');
  box.innerHTML = `
    <a class="back" href="ta.html">← All open roles</a>
    <span class="step-tag">${role.status === 'Posted internally' ? 'Internal posting · employees only' : 'Job posting'} · ${role.id}</span>
    <h1>${esc(role.title)}</h1>
    <p class="page-sub">${esc(team)}${reqs.experience ? ' · ' + esc(reqs.experience) : ''}${reqs.education ? ' · ' + esc(reqs.education) : ''}</p>
    ${role.offer ? `<p class="offer-line">${esc(role.offer.loc)} · ${esc(role.offer.type)}${role.offer.min ? ' · ' + esc(role.offer.min) + ' – ' + esc(role.offer.max) + ' per year' : ''}</p>` : ''}
    ${tasks.length ? `<section class="panel-box"><h2 class="sec-label">What you will do</h2>${list(tasks)}</section>` : ''}
    ${must.length ? `<section class="panel-box"><h2 class="sec-label">What you bring</h2>${list(must)}</section>` : ''}
    ${nice.length ? `<section class="panel-box"><h2 class="sec-label">Nice to have</h2>${list(nice)}</section>` : ''}
    <div class="actions"><button class="btn-forge" disabled title="Demo only">Apply</button><span class="muted-s">Demo posting · applications are not collected.</span></div>`;
}
