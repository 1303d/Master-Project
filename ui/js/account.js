// Account pages for AUTH_MODE=supabase (branch auth-approval): sign-up, forgot password, set a new password,
// e-mail confirmed, and the waiting page for pending or revoked accounts. The browser uses the anon key only
// (api.js sbFetch). Tokens from e-mail links are read from the URL fragment, used once and removed from the URL.
const page = document.getElementById('account-area').dataset.page;
const msg = document.getElementById('account-msg');
const ok = document.getElementById('account-ok');

function say(text, good) {
  if (msg) msg.textContent = good ? '' : text;
  if (ok) ok.textContent = good ? text : '';
}

function linkParams() {                       // #access_token=...&type=recovery, or #error=...&error_description=...
  const p = new URLSearchParams(location.hash.slice(1));
  if (location.hash) history.replaceState(null, '', location.pathname);   // the token never stays in the address bar
  return p;
}

function samePasswords() {
  const a = document.getElementById('password').value, b = document.getElementById('password2').value;
  if (a !== b) { say('The two passwords are not the same.'); return null; }
  return a;
}

function busy(form, on) { form.querySelector('button[type=submit]').disabled = on; }

const handlers = {
  async signup() {
    const cfg = await authConfig();
    document.querySelectorAll('.pending-days').forEach((x) => { x.textContent = cfg.pending_days || 14; });
    const form = document.getElementById('signup-form');
    form.addEventListener('submit', async (event) => {
      event.preventDefault();
      say('');
      const pwd = samePasswords();
      if (!pwd) return;
      busy(form, true);
      try {
        await sbSignUp(document.getElementById('email').value.trim().toLowerCase(), pwd);
        form.reset();
        say('Check your email: open the link we sent to confirm the account. Then an admin approves your access.', true);
      } catch (err) {
        say(err instanceof ApiError ? 'Sign-up failed: ' + err.message : 'Cannot reach the sign-in service.');
      } finally { busy(form, false); }
    });
  },

  async forgot() {
    const form = document.getElementById('forgot-form');
    form.addEventListener('submit', async (event) => {
      event.preventDefault();
      say('');
      busy(form, true);
      try {
        await sbRecover(document.getElementById('email').value.trim().toLowerCase());
        say('If an account exists for this email, we sent a link to set a new password.', true);
      } catch (err) {
        say(err instanceof ApiError && err.status === 429 ? 'Too many requests. Wait a minute and try again.'
          : err instanceof ApiError ? 'Could not send the link: ' + err.message : 'Cannot reach the sign-in service.');
      } finally { busy(form, false); }
    });
  },

  async 'reset-password'() {
    const p = linkParams(), form = document.getElementById('reset-form');
    const token = p.get('type') === 'recovery' ? p.get('access_token') : null;
    if (!token) {
      busy(form, true);
      say(p.get('error_description') ? 'The link does not work: ' + p.get('error_description') + '. Ask for a new link.'
        : 'Open this page from the link in your email. Ask for a new link on "Forgot password".');
      return;
    }
    form.addEventListener('submit', async (event) => {
      event.preventDefault();
      say('');
      const pwd = samePasswords();
      if (!pwd) return;
      busy(form, true);
      try {
        await sbFetch('/user', { password: pwd }, token);
        try { await sbFetch('/logout', {}, token); } catch (e) { /* the link session ends anyway */ }
        form.reset();
        say('Password saved. Sign in with the new password.', true);
      } catch (err) {
        busy(form, false);
        say(err instanceof ApiError ? 'Could not save: ' + err.message : 'Cannot reach the sign-in service.');
      }
    });
  },

  async 'auth-confirmed'() {
    const p = linkParams();
    if (p.get('error_description')) {
      document.getElementById('confirmed-text').textContent = 'The link does not work.';
      say(p.get('error_description') + '. Sign in, or create the account again.');
    }
  },

  async pending() {                            // no product data: only "who am I" is called
    document.getElementById('pending-signout').addEventListener('click', async () => {
      await sbSignOut();
      location.replace('signin.html');
    });
    const cfg = await authConfig();
    if (cfg.mode !== 'supabase' || !(await authToken())) { location.replace('signin.html'); return; }
    try {
      const who = await api('GET', '/auth/me');
      if (who.status === 'approved') location.replace(HOME_OF[ROLE_OF[who.role]] || 'index.html');
    } catch (e) { /* stay on this page */ }
  },
};

handlers[page]();
