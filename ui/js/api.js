// API connection (UI v2 on API v1.3.0; see docs/ui_integration_notes.md).
// Every page loads this file, then calls boot([...scripts]). boot() reads what the page needs from the API into
// CACHE, then loads the page scripts in order, so the page scripts can stay synchronous.

// Where the API runs. Change it with localStorage.setItem('rs_api', 'http://localhost:8001') if needed.
const API_BASE = localStorage.getItem('rs_api') || 'http://localhost:8000';

const CACHE = { me: null, list: [], full: {}, history: {}, personas: [] };

class ApiError extends Error {
  constructor(status, detail) {
    super(typeof detail === 'string' ? detail : JSON.stringify(detail));
    this.status = status;
  }
}

async function api(method, path, body) {
  const headers = body === undefined ? {} : { 'Content-Type': 'application/json' };
  if ((await authConfig()).mode === 'supabase') {
    const t = await authToken();
    if (t) headers.Authorization = 'Bearer ' + t;   // AUTH_MODE=supabase: the API checks this on every call
  }
  const res = await fetch(API_BASE + path, {
    method: method,
    credentials: 'include',                       // the session cookie (AUTH_MODE=personas)
    headers: headers,
    body: body === undefined ? undefined : JSON.stringify(body)
  });
  let j = null;
  try { j = await res.json(); } catch (e) { /* empty body */ }
  if (!res.ok) {
    const code = j && j.detail && j.detail.code;
    if (code === 'access_pending' || code === 'access_revoked') location.replace('pending.html');
    throw new ApiError(res.status, j && j.detail !== undefined ? (j.detail.message || j.detail) : res.statusText);
  }
  return j;
}

// ---------- Sign-in mode (GET /auth/config) and Supabase Auth (AUTH_MODE=supabase) ----------
// The browser talks to Supabase Auth with the anon key only (plain REST calls, no library). The session
// (access and refresh token, and the user's own e-mail) is kept in this browser under rs_auth.
let AUTH_CFG = null;
async function authConfig() {
  if (AUTH_CFG) return AUTH_CFG;
  const cached = sessionStorage.getItem('rs_auth_cfg');
  if (cached) return (AUTH_CFG = JSON.parse(cached));
  const res = await fetch(API_BASE + '/auth/config');
  AUTH_CFG = res.ok ? await res.json() : { mode: 'personas' };
  sessionStorage.setItem('rs_auth_cfg', JSON.stringify(AUTH_CFG));
  return AUTH_CFG;
}

async function sbFetch(path, body, token) {
  const cfg = await authConfig();
  const headers = { apikey: cfg.anon_key, 'Content-Type': 'application/json' };
  if (token) headers.Authorization = 'Bearer ' + token;
  const res = await fetch(cfg.supabase_url + '/auth/v1' + path, {
    method: body === undefined ? 'GET' : (path === '/user' ? 'PUT' : 'POST'), headers: headers,
    body: body === undefined ? undefined : JSON.stringify(body)
  });
  let j = null;
  try { j = await res.json(); } catch (e) { /* empty body */ }
  if (!res.ok) throw new ApiError(res.status, (j && (j.msg || j.error_description || j.message)) || res.statusText);
  return j;
}

function saveAuth(j) {
  localStorage.setItem('rs_auth', JSON.stringify({ access_token: j.access_token, refresh_token: j.refresh_token,
    expires_at: j.expires_at || Math.floor(Date.now() / 1000) + (j.expires_in || 3600),
    email: j.user ? j.user.email : undefined }));
}

async function authToken() {
  const a = JSON.parse(localStorage.getItem('rs_auth') || 'null');
  if (!a) return null;
  if (a.expires_at - 60 > Date.now() / 1000) return a.access_token;
  try {                                            // refresh shortly before it expires
    saveAuth(await sbFetch('/token?grant_type=refresh_token', { refresh_token: a.refresh_token }));
    return JSON.parse(localStorage.getItem('rs_auth')).access_token;
  } catch (e) {
    localStorage.removeItem('rs_auth');
    return null;
  }
}

async function sbSignIn(email, password) {
  saveAuth(await sbFetch('/token?grant_type=password', { email: email, password: password }));
}

async function sbSignUp(email, password) {
  const cfg = await authConfig();
  return sbFetch('/signup?redirect_to=' + encodeURIComponent(cfg.confirm_url), { email: email, password: password });
}

async function sbRecover(email) {
  const cfg = await authConfig();
  return sbFetch('/recover?redirect_to=' + encodeURIComponent(cfg.reset_url), { email: email });
}

async function sbSignOut() {
  const t = await authToken();
  localStorage.removeItem('rs_auth');
  localStorage.removeItem('rs_user');
  if (t) { try { await sbFetch('/logout', {}, t); } catch (e) { /* already signed out */ } }
}

// Show an API error on the page (top of <main>), in plain words.
function showApiError(err) {
  console.error(err);
  let box = document.getElementById('api-error');
  if (!box) {
    box = document.createElement('p');
    box.id = 'api-error';
    box.className = 'lock-msg api-error';
    (document.querySelector('main') || document.body).prepend(box);
  }
  box.textContent = err instanceof ApiError
    ? 'The API said no (' + err.status + '): ' + err.message
    : 'Cannot reach the API at ' + API_BASE + '. Is it running?';
}

const ROLE_OF = { hiring_manager: 'HM', hr: 'HR', ta: 'TA', admin: 'ADMIN', employee: 'EMP' };
const HOME_OF = { HM: 'hm.html', HR: 'hr.html', EMP: 'employee.html', TA: 'ta.html', ADMIN: 'admin.html' };

// The signed-in user in Priyanka's shape ({name, role, title, email, personId}): her demo user (js/data.js USERS)
// for the API persona, so her names and mail addresses stay. An API persona with no demo user keeps its API name.
// Her employees (Amara, Hannah) share one read-only API persona (u-emp), so the one signed in here is kept.
function uiUser(me) {
  if (AUTH_CFG && AUTH_CFG.mode === 'supabase') return accountUser(me);
  const local = JSON.parse(localStorage.getItem('rs_user') || 'null');
  const u = (local && USERS.find((x) => x.email === local.email && x.apiUser === me.user_id)) ||
    USERS.find((x) => x.apiUser === me.user_id);
  const role = u ? u.role : ROLE_OF[me.roles.find((r) => ROLE_OF[r])] || 'HM';
  return { name: u ? u.name : me.display_name, role: role, title: u ? u.title : me.display_name,
           email: u ? u.email : '', personId: u ? u.personId : undefined, user_id: me.user_id };
}

// AUTH_MODE=supabase: a real account. Her demo names (js/data.js USERS) are a sample layer: an employee is her
// sample person (person_id from the admin's approval); a demo account whose e-mail name matches her user's first
// name (maya@example.com -> Maya Chen) gets that user's name. Anyone else is shown by their own e-mail name.
function accountUser(me) {
  const role = ROLE_OF[me.roles.find((r) => ROLE_OF[r])] || 'EMP';
  const email = (JSON.parse(localStorage.getItem('rs_auth') || '{}').email || '').toLowerCase();
  const local = email.split('@')[0];
  const u = role === 'EMP' ? USERS.find((x) => x.personId && x.personId === me.person_id)
    : USERS.find((x) => x.role === role && x.email.split('@')[0].split('.')[0] === local);
  const name = u ? u.name : (local ? local.charAt(0).toUpperCase() + local.slice(1) : me.display_name);
  return { name: name, role: role, title: u ? u.title : me.display_name, email: u ? u.email : email,
           personId: me.person_id || undefined, user_id: me.user_id };
}

function loadScripts(list) {
  return list.reduce((p, src) => p.then(() => new Promise((ok, fail) => {
    const s = document.createElement('script');
    s.src = src;
    s.onload = ok;
    s.onerror = () => fail(new Error('cannot load ' + src));
    document.body.appendChild(s);
  })), Promise.resolve());
}

// opts.public: the page also works without a session (front page, sign-in).
// opts.allItems: load the items of every listed role (employee openings, mail), not only the ?id= one.
async function boot(scripts, opts) {
  opts = opts || {};
  try {
    const cfg = await authConfig();
    if (cfg.mode === 'supabase') {                 // no session: sign in; pending or revoked: the waiting page
      if (!(await authToken())) {
        localStorage.removeItem('rs_user');
        if (!opts.public) { location.replace('signin.html'); return; }
        await loadScripts(scripts);
        return;
      }
      const who = await api('GET', '/auth/me');
      if (who.status !== 'approved') { location.replace('pending.html'); return; }
    }
    try {
      CACHE.me = (await api('GET', '/users/me')).data;
    } catch (e) {
      if (!(e instanceof ApiError && e.status === 401)) throw e;
      CACHE.me = null;
    }
    if (CACHE.me) {
      const role = uiUser(CACHE.me).role;
      localStorage.setItem('rs_user', JSON.stringify(uiUser(CACHE.me)));
      // API names -> her demo names (store.js); persona sign-in (and this list) exists only in AUTH_MODE=personas
      CACHE.personas = cfg.mode === 'personas' ? (await api('GET', '/personas')).data : [];
      if (role === 'ADMIN' && !opts.admin) { location.replace('admin.html'); return; }
      if (role !== 'ADMIN') {
        CACHE.list = (await api('GET', '/requisitions')).data;
        // owner and HR's note come from the status history (TA gets it without names or notes; the employee
        // persona gets none: posted roles only, 403)
        if (role !== 'EMP') {
          await Promise.all(CACHE.list.map(async (r) => {
            CACHE.history[r.req_id] = (await api('GET', '/requisitions/' + r.req_id + '/history')).data;
          }));
        }
      }
      const id = new URLSearchParams(location.search).get('id');
      const want = opts.allItems ? CACHE.list.map((r) => r.req_id) : CACHE.list.some((r) => r.req_id === id) ? [id] : [];
      await Promise.all(want.map(async (rid) => {
        CACHE.full[rid] = (await api('GET', '/requisitions/' + rid)).data;
      }));
    } else {
      localStorage.removeItem('rs_user');
      if (!opts.public) { location.replace('signin.html'); return; }
    }
  } catch (e) {
    showApiError(e);
    if (!opts.public) return;
  }
  await loadScripts(scripts);
}
