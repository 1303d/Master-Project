// Admin: access approval (AUTH_MODE=supabase, branch auth-approval). The API enforces admin-only (app/admin.py);
// this page only shows it. Approve a pending account with one role (and a sample person for employees),
// change a role, revoke, or delete completely. E-mails come from the API (Supabase Auth), never stored here.
if (user && user.role !== 'ADMIN') window.location.replace(HOME_OF[user.role]);

const ROLES = [['hiring_manager', 'Hiring manager'], ['hr', 'HR partner'], ['employee', 'Employee']];
const LABEL = { hiring_manager: 'Hiring manager', hr: 'HR partner', employee: 'Employee', admin: 'Admin' };
const done = document.getElementById('done-msg');

function esc(text) {
  return String(text == null ? '' : text).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
}

function roleSelect(id, current) {
  return `<select data-role-for="${id}" aria-label="Role">` + (current ? '' : '<option value="">Choose a role</option>') +
    ROLES.map(([v, l]) => `<option value="${v}"${v === current ? ' selected' : ''}>${l}</option>`).join('') + '</select>';
}

function personSelect(id, current, role) {
  return `<select data-person-for="${id}" aria-label="Person"${role === 'employee' ? '' : ' hidden'}>` +
    '<option value="">Choose a person</option>' +
    PEOPLE.map((p) => `<option value="${p.id}"${p.id === current ? ' selected' : ''}>${esc(p.name)} (${p.id})</option>`).join('') +
    '</select>';
}

function grantOf(id) {
  const role = document.querySelector(`[data-role-for="${id}"]`).value;
  const person = document.querySelector(`[data-person-for="${id}"]`).value;
  if (!role) throw new Error('Choose a role first.');
  if (role === 'employee' && !person) throw new Error('An employee needs their sample person.');
  return role === 'employee' ? { role: role, person_id: person } : { role: role };
}

async function render() {
  const cfg = await authConfig();
  if (cfg.mode !== 'supabase') { document.getElementById('personas-note').hidden = false; return; }
  document.getElementById('pending-days').textContent = cfg.pending_days || 14;
  document.getElementById('pending-box').hidden = false;
  document.getElementById('users-box').hidden = false;
  const all = (await api('GET', '/admin/users')).data;
  const pending = all.filter((u) => u.status === 'pending');
  const others = all.filter((u) => u.status !== 'pending' && u.role !== 'admin');
  document.getElementById('pending-count').textContent = pending.length ? '(' + pending.length + ')' : '';
  document.getElementById('pending-body').innerHTML = pending.map((u) => `<tr data-user="${u.auth_user_id}">
      <td>${esc(u.email || 'unknown email')}</td><td>${day(u.created_at)}</td>
      <td>${roleSelect(u.auth_user_id, '')}</td><td>${personSelect(u.auth_user_id, '', '')}</td>
      <td class="access-actions">
        <button type="button" class="btn-mini ok" data-act="approve" data-id="${u.auth_user_id}">Approve</button>
        <button type="button" class="btn-mini danger" data-act="delete" data-id="${u.auth_user_id}">Delete</button></td></tr>`)
    .join('') || '<tr><td colspan="5" class="muted-s">No account is waiting.</td></tr>';
  document.getElementById('users-body').innerHTML = others.map((u) => `<tr data-user="${u.auth_user_id}">
      <td>${esc(u.email || 'unknown email')}</td><td><span class="status-pill ${u.status}">${u.status}</span></td>
      <td>${roleSelect(u.auth_user_id, u.role)}</td><td>${personSelect(u.auth_user_id, u.person_id, u.role)}</td>
      <td class="access-actions">
        <button type="button" class="btn-mini" data-act="role" data-id="${u.auth_user_id}">${u.status === 'revoked' ? 'Give access again' : 'Save role'}</button>
        ${u.status === 'approved' ? `<button type="button" class="btn-mini" data-act="revoke" data-id="${u.auth_user_id}">Revoke</button>` : ''}
        <button type="button" class="btn-mini danger" data-act="delete" data-id="${u.auth_user_id}">Delete</button></td></tr>`)
    .join('') || '<tr><td colspan="5" class="muted-s">No other account yet.</td></tr>';
}

document.getElementById('board').addEventListener('change', (event) => {
  const id = event.target.dataset.roleFor;
  if (id) document.querySelector(`[data-person-for="${id}"]`).hidden = event.target.value !== 'employee';
});

document.getElementById('board').addEventListener('click', async (event) => {
  const b = event.target, id = b.dataset.id, act = b.dataset.act;
  if (!act) return;
  done.textContent = '';
  try {
    if (act === 'approve') await api('POST', `/admin/users/${id}/approve`, grantOf(id));
    if (act === 'role') await api('POST', `/admin/users/${id}/role`, grantOf(id));
    if (act === 'revoke') await api('POST', `/admin/users/${id}/revoke`);
    if (act === 'delete') {
      if (!confirm('Delete this account completely (access and sign-in)? This cannot be undone.')) return;
      await api('DELETE', `/admin/users/${id}`);
    }
    done.textContent = { approve: 'Approved.', role: 'Role saved.', revoke: 'Access revoked.', delete: 'Account deleted.' }[act];
    render();
  } catch (e) {
    if (e instanceof ApiError) showApiError(e); else done.textContent = e.message;
  }
});

render().catch(showApiError);
