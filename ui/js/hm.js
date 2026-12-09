requireRole('HM');

const TITLE_OK = /^[A-Za-z][A-Za-z .&\/-]*$/;
const tbody = document.getElementById('roles-body');
const newForm = document.getElementById('new-role');
const newTitle = document.getElementById('new-title');
const newMsg = document.getElementById('new-msg');

function statusClass(status) {
  return 'status s-' + status.toLowerCase().replace(/ /g, '-');
}

function render() {
  // Newest first, so the role worked on last is on top.
  const mine = loadRoles().filter((r) => r.ownedByMe)
    .sort((a, b) => String(b.updatedAt).localeCompare(String(a.updatedAt)));
  tbody.innerHTML = mine.map((r) => `
    <tr>
      <td><a href="${r.status === 'Draft' || r.status === 'Changes requested' ? 'hm-requirements' : 'hm-send'}.html?id=${r.id}">${shortId(r.id)} · ${r.title}</a></td>
      <td><span class="${statusClass(r.status)}">${r.status}</span>${isNew(r) ? ` <span class="new-chip">New</span> <button type="button" class="link-mini" data-read="${r.id}">Mark read</button>` : ''}</td>
      <td>${timeCell(r.updatedAt, r.updated)}</td>
    </tr>`).join('');
}

function renderNew() {
  const n = newCount(user.name);
  document.getElementById('new-note').textContent = n ? n + (n === 1 ? ' role has' : ' roles have') + ' an update from HR.' : '';
  document.getElementById('mark-read').hidden = !n;
}

document.getElementById('mark-read').addEventListener('click', () => {
  markAllSeen(user.name);
  location.reload(); // simplest way to refresh the table and the header count together
});

tbody.addEventListener('click', (event) => {
  const id = event.target.dataset.read;
  if (id) {
    markSeen(id);
    location.reload();
  }
});

// New draft (API 1.2.0): the HM always picks the role family. A title search shows the candidates (never auto-picks);
// a title the API marks covered = false shows its sentence and all roles. Both offer "None of these".
const pick = document.getElementById('pick');
let ALL_ROLES = [];

function esc(t) {
  return String(t).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
}

function showPicker(title, heading, roles, withNone) {
  pick.hidden = false;
  const attr = withNone ? 'data-candidate-role' : 'data-any-role';   // candidates vs the full list
  pick.innerHTML = `<p class="pick-head">${heading}</p>
    <div class="pick-list">${roles.map((r) =>
      `<button type="button" class="btn-ghost pick-role" data-role="${r.role_id}" ${attr}>${esc(r.role_group)}</button>`).join('')}</div>
    ${withNone ? '<button type="button" class="link-mini" id="pick-none">None of these, choose from all roles</button>' : ''}`;
  pick.querySelectorAll('.pick-role').forEach((b) => b.addEventListener('click', () => create(title, b.dataset.role)));
  const none = document.getElementById('pick-none');
  if (none) none.addEventListener('click', () => showPicker(title, 'Choose the role family from all roles:', ALL_ROLES, false));
}

async function create(title, family) {
  try {
    const id = await createRole(title, family);
    window.location.href = 'hm-requirements.html?id=' + id;
  } catch (e) {
    showApiError(e);
  }
}

async function start(title) {
  const family = document.getElementById('new-family').value;
  if (family) return create(title, family);          // the HM chose it in the list: an explicit pick
  await rolesLoaded;
  try {
    const m = await matchRole(title);
    const safe = esc(title);
    if (m.covered === false) {
      showPicker(title, esc(m.reason), ALL_ROLES, false);   // the full list is already "all roles"
    } else {
      showPicker(title, `Pick the role family for “${safe}”:`, m.data, true);
    }
  } catch (e) {
    showApiError(e);
  }
}

const rolesLoaded = api('GET', '/roles').then((j) => {
  ALL_ROLES = j.data;
  document.getElementById('new-family').innerHTML += j.data.map((r) =>
    `<option value="${r.role_id}">${r.role_group}</option>`).join('');
}).catch(showApiError);

newForm.addEventListener('submit', (event) => {
  event.preventDefault();
  const title = newTitle.value.trim();
  if (!TITLE_OK.test(title)) {
    newMsg.textContent = 'Letters only. Add experience like "7+ years" on the next page.';
    return;
  }
  start(title);
});

const pending = localStorage.getItem('rs_title');
if (pending) {
  localStorage.removeItem('rs_title');
  newTitle.value = pending;
  start(pending);
}
render();
renderNew();