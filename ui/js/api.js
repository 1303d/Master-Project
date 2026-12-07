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
  const res = await fetch(API_BASE + path, {
    method: method,
    credentials: 'include',                       // the session cookie
    headers: body === undefined ? {} : { 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body)
  });
  let j = null;
  try { j = await res.json(); } catch (e) { /* empty body */ }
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

const ROLE_OF = { hiring_manager: 'HM', hr: 'HR', ta: 'TA', admin: 'ADMIN' };
const HOME_OF = { HM: 'hm.html', HR: 'hr.html', EMP: 'employee.html', TA: 'ta.html', ADMIN: 'signin.html' };

// The signed-in user in Priyanka's shape ({name, role, title, email, personId}): her demo user (js/data.js USERS)
// for the API persona, so her names and mail addresses stay. An API persona with no demo user keeps its API name.
function uiUser(me) {
  const u = USERS.find((x) => x.apiUser === me.user_id);
  const role = u ? u.role : ROLE_OF[me.roles.find((r) => ROLE_OF[r])] || 'HM';
  return { name: u ? u.name : me.display_name, role: role, title: u ? u.title : me.display_name,
           email: u ? u.email : '', user_id: me.user_id };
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
async function boot(scripts, opts) {
  opts = opts || {};
  try {
    const local = JSON.parse(localStorage.getItem('rs_user') || 'null');
    if (local && local.role === 'EMP') {           // employees: browser sample data only (no API persona yet)
      await loadScripts(scripts);
      return;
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
      CACHE.personas = (await api('GET', '/personas')).data;   // API names -> her demo names (store.js)
      if (role !== 'ADMIN') {
        CACHE.list = (await api('GET', '/requisitions')).data;
        // owner and HR's note come from the status history (TA gets it without names or notes)
        await Promise.all(CACHE.list.map(async (r) => {
          CACHE.history[r.req_id] = (await api('GET', '/requisitions/' + r.req_id + '/history')).data;
        }));
      }
      const id = new URLSearchParams(location.search).get('id');
      if (id && CACHE.list.some((r) => r.req_id === id)) {
        CACHE.full[id] = (await api('GET', '/requisitions/' + id)).data;
      }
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
