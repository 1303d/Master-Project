// Sign-in page. Two modes, chosen by the API at startup (GET /auth/config):
//   personas  (default) Priyanka's demo sign-in: the password is checked in this browser, and the API persona
//             session (apiUser) is opened. Not security.
//   supabase  a real account (Supabase Auth, e-mail confirmed). Pending or revoked accounts go to pending.html.
const signinForm = document.getElementById('signin-form');
const emailInput = document.getElementById('email');
const pwdInput = document.getElementById('password');
const signinMsg = document.getElementById('signin-msg');

function cannotReach(err) {
  return err instanceof ApiError ? err.message : 'Cannot reach the API at ' + API_BASE + '. Is it running?';
}

authConfig().then((cfg) => {
  if (cfg.mode !== 'supabase') return;
  document.getElementById('demo-note').hidden = true;
  document.getElementById('account-links').hidden = false;
});

async function personaSignIn(email) {
  const user = USERS.find((u) => u.email === email && u.password === pwdInput.value);
  if (!user) {
    signinMsg.textContent = 'Email or password not recognised.';
    return;
  }
  // Demo sign-in, not security: the password is checked in this browser only. The API session is the persona.
  localStorage.setItem('rs_user', JSON.stringify({ name: user.name, role: user.role, title: user.title,
                                                   email: user.email, personId: user.personId }));
  try {
    await api('POST', '/session', { user_id: user.apiUser });
    window.location.href = user.home;
  } catch (err) {
    signinMsg.textContent = err instanceof ApiError ? 'Sign-in failed: ' + err.message : cannotReach(err);
  }
}

async function accountSignIn(email) {
  try {
    await sbSignIn(email, pwdInput.value);
  } catch (err) {
    signinMsg.textContent = err instanceof ApiError
      ? (/confirm/i.test(err.message) ? 'Confirm your email first: open the link we sent you.'
        : 'Email or password not recognised.') : cannotReach(err);
    return;
  }
  try {
    const who = await api('GET', '/auth/me');
    if (who.status !== 'approved') { window.location.href = 'pending.html'; return; }
    window.location.href = HOME_OF[ROLE_OF[who.role]] || 'index.html';
  } catch (err) {
    signinMsg.textContent = cannotReach(err);
  }
}

signinForm.addEventListener('submit', async (event) => {
  event.preventDefault();
  signinMsg.textContent = '';
  const email = emailInput.value.trim().toLowerCase();
  if ((await authConfig()).mode === 'supabase') await accountSignIn(email);
  else await personaSignIn(email);
});
