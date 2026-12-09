// API connection (UI v2 on API v1.3.2; see docs/ui_integration_notes.md).
// Every page loads this file, then calls boot([...scripts]). boot() reads what the page needs from the API into
// CACHE, then loads the page scripts in order, so the page scripts can stay synchronous.

// Where the API runs. Change it with localStorage.setItem('rs_api', 'http://localhost:8001') if needed.
// The Netlify build (netlify.toml) replaces the default below with '/api' (Netlify proxies it to the hosted API).
const API_BASE = localStorage.getItem('rs_api') || 'http://localhost:8000';

// Hosted demo: the API wants an access code (header X-Access-Code), kept in this browser.
// An access link (page URL with #access=CODE or ?access=CODE) saves the code, then removes it from the address bar.
// Without a saved code the pop-up asks once; a code the API rejects (401) is cleared.
function getCode() { try { return localStorage.getItem('rs_access'); } catch (e) { return null; } }
function setCode(c) { try { localStorage.setItem('rs_access', c); } catch (e) { /* storage blocked */ } }
function clearCode() { try { localStorage.removeItem('rs_access'); } catch (e) { /* storage blocked */ } }
(function takeAccessLink() {
  const url = new URL(window.location.href);
  const hash = new URLSearchParams(url.hash.slice(1));
  const code = (url.searchParams.get('access') || hash.get('access') || '').trim();
  if (!url.searchParams.has('access') && !hash.has('access')) return;
  if (code) setCode(code);
  url.searchParams.delete('access');
  if (hash.has('access')) { hash.delete('access'); url.hash = hash.toString(); }
  history.replaceState(history.state, '', url.pathname + url.search + url.hash);
})();
function accessHeaders() {
  const code = getCode();
  return code ? { 'X-Access-Code': code } : {};
}
let codeAsked = false;                           // the pop-up shows at most once per page

const CACHE = { me: null, list: [], full: {}, history: {}, personas: [] };

class ApiError extends Error {
  constructor(status, detail) {
    super(typeof detail === 'string' ? detail : JSON.stringify(detail));
    this.status = status;
  }
}

async function api(method, path, body, retried) {
  const sent = getCode();
  const res = await fetch(API_BASE + path, {
    method: method,
    credentials: 'include',                       // the session cookie
    headers: { ...accessHeaders(), ...(body === undefined ? {} : { 'Content-Type': 'application/json' }) },
    body: body === undefined ? undefined : JSON.stringify(body)
  });
  let j = null;
  try { j = await res.json(); } catch (e) { /* empty body */ }
  if (res.status === 401 && j && j.detail === 'access code required') {
    const now = getCode();
    if (now && now !== sent && !retried) return api(method, path, body, true);   // another call got a new code meanwhile
    if (sent && now === sent) clearCode();                                        // the API rejected this code
    if (!retried && !codeAsked) {
      codeAsked = true;
      const code = (window.prompt('Access code for this demo:') || '').trim();
      if (code) { setCode(code); return api(method, path, body, true); }
    }
  }
  if (!res.ok) throw new ApiError(res.status, j && j.detail !== undefined ? j.detail : res.statusText);
  return j;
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
const HOME_OF = { HM: 'hm.html', HR: 'hr.html', EMP: 'employee.html', TA: 'ta.html', ADMIN: 'signin.html' };

// The signed-in user in Priyanka's shape ({name, role, title, email, personId}): her demo user (js/data.js USERS)
// for the API persona, so her names and mail addresses stay. An API persona with no demo user keeps its API name.
// Her employees (Amara, Hannah) share one read-only API persona (u-emp), so the one signed in here is kept.
function uiUser(me) {
  const local = JSON.parse(localStorage.getItem('rs_user') || 'null');
  const u = (local && USERS.find((x) => x.email === local.email && x.apiUser === me.user_id)) ||
    USERS.find((x) => x.apiUser === me.user_id);
  const role = u ? u.role : ROLE_OF[me.roles.find((r) => ROLE_OF[r])] || 'HM';
  return { name: u ? u.name : me.display_name, role: role, title: u ? u.title : me.display_name,
           email: u ? u.email : '', personId: u ? u.personId : undefined, user_id: me.user_id };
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
    try {
      CACHE.me = (await api('GET', '/users/me')).data;
    } catch (e) {
      if (!(e instanceof ApiError && e.status === 401)) throw e;
      CACHE.me = null;
    }
    if (CACHE.me) {
      const role = uiUser(CACHE.me).role;
      localStorage.setItem('rs_user', JSON.stringify(uiUser(CACHE.me)));
      CACHE.personas = (await api('GET', '/personas')).data;   // API names -> her demo names (store.js)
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
  watchForChanges();
}

// Pages read the API once, when they open. When someone else changes a role (HR posts it, the HM sends it),
// a window that was already open would keep showing the old status. So when this tab comes back into view,
// ask for the list again (one call) and reload the page if any role changed. Not while the user is typing.
function listSignature(list) {
  return (list || []).map((r) => r.req_id + ':' + r.status + ':' + r.row_version).sort().join('|');
}
function typing() {
  return [...document.querySelectorAll('textarea, input[type=text], input[type=search], input:not([type])')]
    .some((el) => el.value !== el.defaultValue);
}
let lastCheck = 0;
function watchForChanges() {
  if (!CACHE.me || uiUser(CACHE.me).role === 'ADMIN') return;
  const seen = listSignature(CACHE.list);
  document.addEventListener('visibilitychange', async () => {
    if (document.visibilityState !== 'visible' || Date.now() - lastCheck < 5000) return;
    lastCheck = Date.now();
    try {
      const now = (await api('GET', '/requisitions')).data;
      if (listSignature(now) !== seen && !typing()) location.reload();
    } catch (e) { /* offline or signed out: keep the page as it is */ }
  });
}
