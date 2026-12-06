// Step 3 · Hiring route: Internal, External or Both. Saved as role.route.
if (user && user.role !== 'HM') window.location.replace('hr.html');

const roleId = new URLSearchParams(location.search).get('id');
const role = getRole(roleId);

const ROUTES = [
  { key: 'Internal', title: 'Internal', text: 'Look inside first. HR contacts the people you asked about and arranges intros.' },
  { key: 'External', title: 'External', text: 'Post the role. Once HR approves, the job posting goes live for applicants.' },
  { key: 'Both', title: 'Both', text: 'Talk to internal people and post the role at the same time.' }
];

let choice = role ? role.route || '' : '';

function renderRoutes() {
  const cands = candidatesFor(getItems(role)).length;
  document.getElementById('routes').innerHTML = ROUTES.map((r) => `
    <button type="button" class="route ${choice === r.key ? 'on' : ''}" data-route="${r.key}" ${isLocked(role) ? 'disabled' : ''}>
      <b>${r.title}</b>
      <span>${r.text}</span>
      ${r.key !== 'External' ? `<small>${cands} internal candidate${cands === 1 ? '' : 's'} found in Look inside</small>` : ''}
    </button>`).join('');
}

function renderIntros() {
  const intros = role.intros || [];
  document.getElementById('intro-box').innerHTML = `
    <h2 class="sec-label">Intro requests</h2>
    ${intros.length
      ? intros.map((x) => `<div class="extra"><span>${x.label} <span class="muted-s">· asked ${x.when}</span></span><span class="status ${introText(x).cls}">${introText(x).text}</span></div>`).join('')
      : '<p class="muted-s">None yet. You can ask HR for an intro from step 2, People who show it.</p>'}`;
}

document.getElementById('routes').addEventListener('click', (event) => {
  const btn = event.target.closest('[data-route]');
  if (!btn || isLocked(role)) return;
  choice = btn.dataset.route;
  updateRole(roleId, { route: choice });
  document.getElementById('route-msg').textContent = '';
  renderRoutes();
});

document.getElementById('next').addEventListener('click', () => {
  if (!choice) {
    document.getElementById('route-msg').textContent = 'Pick a route first.';
    return;
  }
  window.location.href = 'hm-send.html?id=' + roleId;
});

if (!role) {
  window.location.replace('hm.html');
} else {
  document.getElementById('role-title').textContent = role.id + ' · ' + role.title;
  document.getElementById('back').href = 'hm-evidence.html?id=' + roleId;
  if (isLocked(role)) {
    document.getElementById('lock-msg').textContent = lockBanner(role);
    document.getElementById('lock-msg').hidden = false;
  }
  renderRoutes();
  renderIntros();
}
