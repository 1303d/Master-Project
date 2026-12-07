// HR home: roles waiting for review and what was already reviewed.
requireRole('HR');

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
      <td>${r.id} · ${esc(r.title)}<span class="wf-lead">${r.route === 'Internal' ? 'Post internally' : 'Post externally'}</span></td>
      <td>${esc(r.owner)}</td>
      <td>${r.sent || r.updated}</td>
      <td class="right">${r.status === 'Approved'
        ? `<a class="btn-mini" href="hr-send.html?id=${r.id}">Post it</a>`
        : `<a class="btn-mini" href="hr-review.html?id=${r.id}">Review</a>`}</td>
    </tr>`).join('') || '<tr><td colspan="4" class="muted-s">Nothing waiting.</td></tr>';


  const done = roles.filter((r) => ['Changes requested', 'Posted internally', 'Posted', 'Filled internally'].includes(r.status));
  document.getElementById('done-body').innerHTML = done.map((r) => `
    <tr>
      <td><a href="${r.status === 'Changes requested' ? 'hr-review' : 'hr-send'}.html?id=${r.id}">${r.id} · ${esc(r.title)}</a></td>
      <td>${esc(r.owner)}</td>
      <td><span class="${statusClass(r.status)}">${r.status}</span></td>
      <td>${r.updated}</td>
    </tr>`).join('') || '<tr><td colspan="4" class="muted-s">None yet.</td></tr>';
}

render();
