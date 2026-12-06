// HR home: roles waiting for review, intro requests, and what was already reviewed.
if (user && user.role !== 'HR') window.location.replace(HOME_OF[user.role]);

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
      <td>${shortId(r.id)} · ${esc(r.title)}</td>
      <td>${esc(r.owner)}</td>
      <td>${r.route || '–'}</td>
      <td>${r.sent || r.updated}</td>
      <td class="right">${r.status === 'Approved'
        ? `<a class="btn-mini" href="hr-send.html?id=${r.id}">Send it</a>`
        : `<a class="btn-mini" href="hr-review.html?id=${r.id}">Review</a>`}</td>
    </tr>`).join('') || '<tr><td colspan="5" class="muted-s">Nothing waiting.</td></tr>';

  // Intro requests: in the API the HM asks and the employee answers (simulated by the Demo Admin persona); HR does not
  // handle them.
  document.getElementById('intro-count').textContent = '';
  document.getElementById('intro-list').innerHTML =
    '<p class="muted-s">The employee answers intro requests (in this demo, simulated by the Demo Admin persona).</p>';

  const done = roles.filter((r) => ['Changes requested', 'Sent to TA', 'Posted', 'Filled internally'].includes(r.status));
  document.getElementById('done-body').innerHTML = done.map((r) => `
    <tr>
      <td><a href="${r.status === 'Changes requested' ? 'hr-review' : 'hr-send'}.html?id=${r.id}">${shortId(r.id)} · ${esc(r.title)}</a></td>
      <td>${esc(r.owner)}</td>
      <td><span class="${statusClass(r.status)}">${r.status}</span></td>
      <td>${isLive(r) ? `<a href="hr-engage.html?id=${r.id}">${engagementFor(r).applicants} applicants</a>` : '–'}</td>
      <td>${r.updated}</td>
    </tr>`).join('') || '<tr><td colspan="5" class="muted-s">None yet.</td></tr>';
}

render();
