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

  localStorage.setItem('rs_user', JSON.stringify({ name: user.name, role: user.role, title: user.title }));
  window.location.href = user.home;
});