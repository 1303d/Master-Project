// Sidebar checklist: every step links to the same role, so the HM can jump back and forth.
(function () {
  const id = new URLSearchParams(location.search).get('id');
  const isHM = user && user.role === 'HM';
  if (id && isHM) markSeen(id);
  const role = id ? getRole(id) : null;
  document.querySelectorAll('#stepper a').forEach((a) => {
    a.href = a.dataset.step + '.html?id=' + id;
  });
  // Show where the role is, under the steps (e.g. "With HR" after sending).
  const home = document.getElementById('side-home');
  const q = !isHM && user ? hrQueue() : null;
  const n = !user ? 0 : isHM ? newCount(user.name) : q.reviews.length;
  if (home && n) home.innerHTML += ` <span class="badge inline">${n}</span>`;

  // Unread mail count on the Messages link.
  const mailLink = document.querySelector('#stepper [data-step="messages"]');
  const meUser = user && USERS.find((u) => u.name === user.name);
  const unread = meUser ? unreadMail(meUser.email) : 0;
  if (mailLink && unread) mailLink.innerHTML += ` <span class="badge inline">${unread}</span>`;

  const nav = document.getElementById('stepper');
  if (role && nav) {
    const box = document.createElement('div');
    box.className = 'side-status';
    box.innerHTML = `<span class="side-label">Status</span><span class="status s-${role.status.toLowerCase().replace(/ /g, '-')}">${role.status}</span>`;
    nav.after(box);
  }
})();
