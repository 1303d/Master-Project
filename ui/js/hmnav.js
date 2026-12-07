// Hiring manager app frame: the sidebar on My roles, matching the HR and employee sidebars.
// Put <aside class="side" id="hm-side" data-page="roles"></aside> in the page.
(function () {
  const side = document.getElementById('hm-side');
  if (!side || !user) return;
  const me = USERS.find((u) => u.name === user.name) || {};
  const updates = loadRoles().filter((r) => r.owner === user.name &&
    ['Approved', 'Changes requested', 'Posted internally', 'Posted', 'Filled internally'].includes(r.status) && r.seen !== r.status).length;
  const unread = me.email ? unreadMail(me.email) : 0;
  const page = side.dataset.page;
  const icon = {
    roles: '<rect x="3" y="7" width="18" height="13" rx="2"/><path d="M8 7V5a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/>',
    mail: '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 7l9 6 9-6"/>'
  };
  const link = (key, href, label, count) => `<a href="${href}" class="${page === key ? 'on' : ''}">
      <b><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round">${icon[key]}</svg></b>
      ${label}${count ? ` <span class="badge inline">${count}</span>` : ''}</a>`;
  side.innerHTML = `
    <span class="side-label">Hiring manager</span>
    <nav class="stepper">
      ${link('roles', 'hm.html', 'My roles', updates)}
      ${link('mail', 'messages.html', 'Mail', unread)}
    </nav>`;
})();
