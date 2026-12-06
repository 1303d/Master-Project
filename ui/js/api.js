// API connection (added for the demo, API v1.1.2; see docs/ui_integration_notes.md).
// Every page loads this file, then calls boot([...scripts]). boot() reads what the page needs from the API into
// CACHE, then loads the page scripts in order, so the page scripts can stay synchronous.

// Where the API runs. Change it with localStorage.setItem('rs_api', 'http://localhost:8001') if needed.
const API_BASE = localStorage.getItem('rs_api') || 'http://localhost:8000';

const CACHE = { me: null, list: [], full: {}, history: {} };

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
const HOME_OF = { HM: 'hm.html', HR: 'hr.html', TA: 'ta.html', ADMIN: 'admin.html' };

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
    try {
      CACHE.me = (await api('GET', '/users/me')).data;
    } catch (e) {
      if (!(e instanceof ApiError && e.status === 401)) throw e;
      CACHE.me = null;
    }
    if (CACHE.me) {
      const role = ROLE_OF[CACHE.me.roles.find((r) => ROLE_OF[r])] || 'HM';
      const prev = JSON.parse(localStorage.getItem('rs_user') || 'null');
      localStorage.setItem('rs_user', JSON.stringify({
        name: CACHE.me.display_name, role: role, user_id: CACHE.me.user_id,
        title: prev && prev.user_id === CACHE.me.user_id ? prev.title : CACHE.me.display_name
      }));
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
