if (user && user.role !== 'HM') window.location.replace(HOME_OF[user.role]);

const TITLE_OK = /^[A-Za-z][A-Za-z .&\/-]*$/;
const tbody = document.getElementById('roles-body');
const newForm = document.getElementById('new-role');
const newTitle = document.getElementById('new-title');
const newMsg = document.getElementById('new-msg');

function statusClass(status) {
  return 'status s-' + status.toLowerCase().replace(/ /g, '-');
}

function render() {
  const mine = loadRoles().filter((r) => r.ownedByMe);
  tbody.innerHTML = mine.map((r) => `
    <tr>
      <td><a href="${r.status === 'Draft' || r.status === 'Changes requested' ? 'hm-requirements' : 'hm-send'}.html?id=${r.id}">${shortId(r.id)} · ${r.title}</a></td>
      <td><span class="${statusClass(r.status)}">${r.status}</span>${isNew(r) ? ` <span class="new-chip">New</span> <button type="button" class="link-mini" data-read="${r.id}">Mark read</button>` : ''}</td>
      <td>${r.updated}</td>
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

// New draft: the role family is the best match for the title (POST /roles/match) unless the HM picks one.
async function start(title) {
  try {
    const family = document.getElementById('new-family').value || (await matchRole(title))[0].role_id;
    const id = await createRole(title, family);
    window.location.href = 'hm-requirements.html?id=' + id;
  } catch (e) {
    showApiError(e);
  }
}

api('GET', '/roles').then((j) => {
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
  start(pending);
} else {
  render();
  renderNew();
}