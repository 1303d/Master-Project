// Sign in = pick a sample persona: GET /personas, then POST /session (the API sets the session cookie).
const signinMsg = document.getElementById('signin-msg');
const box = document.getElementById('personas');
const LABEL = { hiring_manager: 'Hiring manager', hr: 'HR partner', ta: 'Talent acquisition',
                admin: 'Demo admin · simulates the employee' };

async function showPersonas() {
  try {
    const list = (await api('GET', '/personas')).data;
    box.innerHTML = list.map((p) => `<button type="button" class="btn-ghost persona" data-user="${p.user_id}">
      <b>${p.display_name}</b><span>${LABEL[p.role] || p.role}</span></button>`).join('');
  } catch (e) {
    showApiError(e);
  }
}

box.addEventListener('click', async (event) => {
  const b = event.target.closest('[data-user]');
  if (!b) return;
  try {
    await api('POST', '/session', { user_id: b.dataset.user });
    const meNow = (await api('GET', '/users/me')).data;
    const role = ROLE_OF[meNow.roles.find((r) => ROLE_OF[r])] || 'HM';
    localStorage.setItem('rs_user', JSON.stringify({ name: meNow.display_name, role: role, user_id: meNow.user_id,
                                                     title: b.querySelector('span').textContent }));
    window.location.href = HOME_OF[role];
  } catch (e) {
    signinMsg.textContent = 'Sign-in failed: ' + e.message;
  }
});

showPersonas();
