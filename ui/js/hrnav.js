// HR app frame: the navy sidebar shared by HR's own pages (Reviews, Workforce, Mail).
// Put <aside class="side" id="hr-side" data-page="reviews|workforce"></aside> in the page.
(function () {
  const side = document.getElementById('hr-side');
  if (!side || !user) return;
  const me = USERS.find((u) => u.name === user.name) || {};
  const reviews = hrQueue().reviews.length;
  const unread = me.email ? unreadMail(me.email) : 0;
  const page = side.dataset.page;
  const icon = {
    reviews: '<path d="M9 11l3 3 8-8"/><path d="M20 12v7a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h9"/>',
    workforce: '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
    mail: '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 7l9 6 9-6"/>'
  };
  const link = (key, href, label, count) => `<a href="${href}" class="${page === key ? 'on' : ''}">
      <b><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round">${icon[key]}</svg></b>
      ${label}${count ? ` <span class="badge inline">${count}</span>` : ''}</a>`;
  side.innerHTML = `
    <span class="side-label">HR</span>
    <nav class="stepper">
      ${link('reviews', 'hr.html', 'Reviews', reviews)}
      ${link('workforce', 'hr-dashboard.html', 'Workforce', 0)}
      ${link('mail', 'messages.html', 'Mail', unread)}
    </nav>`;
})();
