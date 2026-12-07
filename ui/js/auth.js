const signinForm = document.getElementById('signin-form');
const emailInput = document.getElementById('email');
const pwdInput = document.getElementById('password');
const signinMsg = document.getElementById('signin-msg');


signinForm.addEventListener('submit', (event) => {
  event.preventDefault();
  const email = emailInput.value.trim().toLowerCase();
  const user = USERS.find((u) => u.email === email && u.password === pwdInput.value);

  if (!user) {
    signinMsg.textContent = 'Email or password not recognised.';
    return;
  }

  // Demo sign-in, not security: the password is checked in this browser only. The API session is the persona.
  localStorage.setItem('rs_user', JSON.stringify({ name: user.name, role: user.role, title: user.title,
                                                   email: user.email, personId: user.personId }));
  if (!user.apiUser) {                              // employees: browser sample data only
    window.location.href = user.home;
    return;
  }
  api('POST', '/session', { user_id: user.apiUser })
    .then(() => { window.location.href = user.home; })
    .catch((err) => { signinMsg.textContent = err instanceof ApiError ? 'Sign-in failed: ' + err.message
      : 'Cannot reach the API at ' + API_BASE + '. Is it running?'; });
});