(function () {
    const box = document.getElementById('who');
    if (!box) return;
  
    const me = JSON.parse(localStorage.getItem('rs_user'));
    if (!me) {
      box.innerHTML = '<a class="btn-ghost" href="signin.html">Sign in</a>';
      return;
    }
  
    // The logo goes to each person's home; employees never land on the front page.
    const brand = document.querySelector('.brand');
    if (brand && me.role === 'EMP') brand.href = 'employee.html';

    const initials = me.name.split(' ').map((w) => w[0]).join('').slice(0, 2).toUpperCase();
    const home = { HM: 'hm.html', HR: 'hr.html', EMP: 'employee.html' }[me.role] || 'index.html';
    const homeLabel = { HM: 'My roles', HR: 'My reviews', EMP: 'Home' }[me.role] || 'Home';

    // Roles HR approved or sent back that the HM has not opened yet (roles from the API via store.js).
    let count = 0;
    const roles = typeof loadRoles === 'function' ? loadRoles() : [];
    if (me.role === 'HM') {
      count = roles.filter((r) => r.owner === me.name &&
        ['Approved', 'Changes requested', 'Posted internally', 'Posted', 'Filled internally'].includes(r.status) && r.seen !== r.status).length;
    } else if (me.role === 'HR') {
      // HR: roles waiting for review or for sending.
      count = roles.filter((r) => r.status === 'With HR' || r.status === 'Approved').length;
    }
    // Pages with the role sidebar already have "My roles" (and its count) there, so the
    // header menu then shows only the name and Sign out. Elsewhere My roles lives in the menu.
    const hasSidebar = !!document.getElementById('side-home');
    const badge = count && !hasSidebar ? `<span class="badge" aria-label="${count} updates from HR">${count}</span>` : '';
    const menuHome = hasSidebar ? '' :
      `<a role="menuitem" href="${home}">${homeLabel}${count ? ` <span class="badge inline">${count} new</span>` : ''}</a>`;
  
    box.innerHTML = `
      ${typeof WORKSPACE !== 'undefined' ? `<span class="workspace"><b>${WORKSPACE}</b> workspace</span>` : ''}
      <button class="avatar" id="avatar" aria-haspopup="menu" aria-expanded="false" title="${me.name}">${initials}${badge}</button>
      <div class="menu" id="menu" role="menu" hidden>
        <div class="menu-head"><b>${me.name}</b><span>${me.title}</span></div>
        ${menuHome}
        ${me.role === 'HR' ? '<a role="menuitem" href="hr-dashboard.html">Workforce dashboard</a>' : ''}
        <a role="menuitem" href="messages.html">Messages</a>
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
  
    document.getElementById('signout').addEventListener('click', () => {
      localStorage.removeItem('rs_user');
      const account = typeof AUTH_CFG !== 'undefined' && AUTH_CFG && AUTH_CFG.mode === 'supabase';
      const out = account ? sbSignOut()                       // AUTH_MODE=supabase: end the Supabase session
        : typeof api === 'function' ? api('DELETE', '/session').catch(() => null) : Promise.resolve();
      out.then(() => { window.location.href = 'signin.html'; });   // ends the API session too
    });
  })();

// Demo footer: the company and people are fictional; credit the capstone honestly.
(function () {
  const f = document.createElement('footer');
  f.className = 'demo-foot';
  f.textContent = 'Demo workspace · Northbeam Systems is a fictional company and people · ' +
    'Capstone project · Northeastern University × Workhuman';
  document.body.appendChild(f);
})();

// Safari keeps a frozen copy of the last page for the Back button. Reload it so counts are fresh.
window.addEventListener('pageshow', (event) => {
  if (event.persisted) location.reload();
});