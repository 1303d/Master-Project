// HR home: roles waiting for review, intro requests, and what was already reviewed.
if (user && user.role !== 'HR') window.location.replace('hm.html');

function esc(text) {
  return String(text).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
}

function statusClass(status) {
  return 'status s-' + status.toLowerCase().replace(/ /g, '-');
}

function render() {
  const roles = loadRoles();
  const q = hrQueue();

  document.getElementById('review-count').textContent = '(' + q.reviews.length + ')';
  document.getElementById('review-body').innerHTML = q.reviews.map((r) => `
    <tr>
      <td>${r.id} · ${esc(r.title)}</td>
      <td>${esc(r.owner)}</td>
      <td>${r.route || '–'}</td>
      <td>${r.sent || r.updated}</td>
      <td class="right">${r.status === 'Approved'
        ? `<a class="btn-mini" href="hr-send.html?id=${r.id}">Send it</a>`
        : `<a class="btn-mini" href="hr-review.html?id=${r.id}">Review</a>`}</td>
    </tr>`).join('') || '<tr><td colspan="5" class="muted-s">Nothing waiting. Roles appear here when a hiring manager sends one.</td></tr>';

  // HR may see names: HR is the one who contacts the person.
  document.getElementById('intro-count').textContent = '(' + q.intros.length + ')';
  document.getElementById('intro-list').innerHTML = q.intros.map((x) => {
    const p = PEOPLE.find((pp) => pp.id === x.personId);
    return `<div class="intro-row">
      <div>
        <b>${esc(p.name)}</b> <span class="muted-s">· ${esc(p.team)} · shown to the manager as ${x.label}</span><br>
        <span class="muted-s">For ${x.role.id} · ${esc(x.role.title)} (${esc(x.role.owner)}) · asked ${x.when}</span>
      </div>
      <div class="intro-actions">
        <button type="button" class="btn-mini ok" data-role="${x.role.id}" data-i="${x.index}" data-answer="Agreed">They agreed</button>
        <button type="button" class="btn-mini" data-role="${x.role.id}" data-i="${x.index}" data-answer="Declined">They declined</button>
      </div>
    </div>`;
  }).join('') || '<p class="muted-s">No open intro requests.</p>';

  const done = roles.filter((r) => ['Changes requested', 'Posted internally', 'Posted', 'Filled internally'].includes(r.status));
  document.getElementById('done-body').innerHTML = done.map((r) => `
    <tr>
      <td><a href="${r.status === 'Changes requested' ? 'hr-review' : 'hr-send'}.html?id=${r.id}">${r.id} · ${esc(r.title)}</a></td>
      <td>${esc(r.owner)}</td>
      <td><span class="${statusClass(r.status)}">${r.status}</span></td>
      <td>${isLive(r) ? `<a href="hr-engage.html?id=${r.id}">${engagementFor(r).applicants} applicants</a>` : '–'}</td>
      <td>${r.updated}</td>
    </tr>`).join('') || '<tr><td colspan="5" class="muted-s">None yet.</td></tr>';
}

document.getElementById('intro-list').addEventListener('click', (event) => {
  const b = event.target;
  if (!b.dataset.answer) return;
  const role = getRole(b.dataset.role);
  const intros = role.intros.slice();
  intros[Number(b.dataset.i)] = { ...intros[Number(b.dataset.i)], status: b.dataset.answer, answered: today(), seen: false };
  updateRole(role.id, { intros: intros });
  render();
});

render();
