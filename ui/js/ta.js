// Talent acquisition, connected to the API: the TA persona sees requisitions in "Sent to TA" or "Posted"
// (GET /requisitions), marks them Posted (Sent to TA -> Posted), and sees the short status history (no names, no
// notes). TA never gets recognition, candidate, intro or engagement data.
const roleId = new URLSearchParams(location.search).get('id');
const role = roleId ? getRole(roleId) : null;
const box = document.getElementById('posting');
const isTA = user && user.role === 'TA';

function esc(text) {
  return String(text == null ? '' : text).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
}

function list(items) {
  return '<ul class="sum-list">' + items.map((it) => `<li>${esc(it.label)}</li>`).join('') + '</ul>';
}

function historyBox(id) {
  const h = CACHE.history[id] || [];
  return `<section class="panel-box"><h2 class="sec-label">Status history</h2>
    <ul class="sum-list">${h.map((x) => `<li>${esc(x.from)} → ${esc(x.to)} · ${day(x.at)}</li>`).join('')}</ul></section>`;
}

box.addEventListener('click', async (event) => {
  const id = event.target.dataset.post;
  if (!id) return;
  try {
    await moveRole(id, 'Posted');
    location.reload();
  } catch (e) {
    showApiError(e);
  }
});

if (!roleId) {
  const live = loadRoles().filter((r) => r.status === 'Sent to TA' || r.status === 'Posted');
  box.innerHTML = `
    <span class="step-tag">Talent acquisition</span>
    <h1>Roles to post</h1>
    <p class="page-sub">${live.length} ${live.length === 1 ? 'role' : 'roles'}</p>
    ${live.length ? live.map((r) => `
      <div class="job-card">
        <a href="ta.html?id=${r.id}"><b>${esc(r.title)}</b><span class="muted-s">${shortId(r.id)}${r.offer ? ' · ' + esc(r.offer.loc) + ' · ' + esc(r.offer.type) : ''}</span></a>
        <span class="status s-${r.status.toLowerCase().replace(/ /g, '-')}">${r.status}</span>
        ${isTA && r.status === 'Sent to TA' ? `<button type="button" class="btn-forge small" data-post="${r.id}">Mark posted</button>` : ''}
      </div>`).join('') : '<p class="muted-s">Nothing to post right now.</p>'}`;
} else if (!role) {
  box.innerHTML = '<h1>This posting is not available</h1><a class="back" href="ta.html">← All roles</a>';
} else {
  const items = getItems(role);
  const tasks = items.filter((it) => it.kind === 'task');
  const skills = items.filter((it) => it.kind === 'skill');
  box.innerHTML = `
    <a class="back" href="ta.html">← All roles</a>
    <span class="step-tag">Job posting · ${shortId(role.id)} · <span class="status s-${role.status.toLowerCase().replace(/ /g, '-')}">${role.status}</span></span>
    <h1>${esc(role.title)}</h1>
    <p class="page-sub">${role.experience ? esc(role.experience) : ''}${role.education ? ' · ' + esc(role.education) : ''}</p>
    ${role.offer ? `<p class="offer-line">${esc(role.offer.loc)} · ${esc(role.offer.type)}${role.offer.min ? ' · ' + esc(role.offer.min) + ' – ' + esc(role.offer.max) + ' per year' : ''}</p>` : ''}
    ${tasks.length ? `<section class="panel-box"><h2 class="sec-label">What you will do</h2>${list(tasks)}</section>` : ''}
    ${skills.length ? `<section class="panel-box"><h2 class="sec-label">What you bring</h2>${list(skills)}</section>` : ''}
    ${historyBox(role.id)}
    <div class="actions">${isTA && role.status === 'Sent to TA'
      ? `<button class="btn-forge" data-post="${role.id}">Mark posted</button>`
      : '<button class="btn-forge" disabled title="Demo only">Apply</button><span class="muted-s">Demo posting · applications are not collected.</span>'}</div>`;
}
