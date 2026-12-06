(function () {
    const box = document.getElementById('who');
    if (!box) return;
  
    const me = JSON.parse(localStorage.getItem('rs_user'));
    if (!me) {
      box.innerHTML = '<a class="btn-ghost" href="signin.html">Sign in</a>';
      return;
    }
  
    const initials = me.name.split(' ').map((w) => w[0]).join('').slice(0, 2).toUpperCase();
    const home = HOME_OF[me.role] || 'index.html';
    const homeLabel = { HM: 'My roles', HR: 'My reviews', TA: 'Roles to post', ADMIN: 'Simulated consent' }[me.role] || 'Home';

    // Updates from the API cache (api.js): HM = roles HR acted on and not opened yet; HR = roles waiting for HR.
    let count = 0;
    if (typeof loadRoles === 'function') {
      if (me.role === 'HM') count = loadRoles().filter((r) => r.ownedByMe && isNew(r)).length;
      else if (me.role === 'HR') count = hrQueue().reviews.length;
    }
    // Pages with the role sidebar already have "My roles" (and its count) there, so the
    // header menu then shows only the name and Sign out. Elsewhere My roles lives in the menu.
    const hasSidebar = !!document.getElementById('side-home');
    const badge = count && !hasSidebar ? `<span class="badge" aria-label="${count} updates from HR">${count}</span>` : '';
    const menuHome = hasSidebar ? '' :
      `<a role="menuitem" href="${home}">${homeLabel}${count ? ` <span class="badge inline">${count} new</span>` : ''}</a>`;
  
    box.innerHTML = `
      <button class="avatar" id="avatar" aria-haspopup="menu" aria-expanded="false" title="${me.name}">${initials}${badge}</button>
      <div class="menu" id="menu" role="menu" hidden>
        <div class="menu-head"><b>${me.name}</b><span>${me.title}</span></div>
        ${menuHome}
        ${me.role === 'HR' ? '<a role="menuitem" href="hr-engage.html">Content engagement</a>' : ''}
        <button role="menuitem" id="signout">Sign out</button>
      </div>`;
  
    const avatar = document.getElementById('avatar');
    const menu = document.getElementById('menu');
  
    function setOpen(open) {
      menu.hidden = !open;
      avatar.setAttribute('aria-expanded', String(open));
    }
  
    avatar.addEventListener('click', (event) => {
      event.stopPropagation();
      setOpen(menu.hidden);
    });
    document.addEventListener('click', () => setOpen(false));
    document.addEventListener('keydown', (event) => {
      if (event.key === 'Escape') setOpen(false);
    });
  
    document.getElementById('signout').addEventListener('click', async () => {
      try { await api('DELETE', '/session'); } catch (e) { /* signed out anyway */ }
      localStorage.removeItem('rs_user');
      window.location.href = 'signin.html';
    });
  })();

// Safari keeps a frozen copy of the last page for the Back button. Reload it so counts are fresh.
window.addEventListener('pageshow', (event) => {
  if (event.persisted) location.reload();
});