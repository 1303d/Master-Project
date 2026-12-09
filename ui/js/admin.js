// Demo Admin: SIMULATES the employee's answer to intro requests (GET /intro-requests/pending,
// POST /intro-requests/{id}/respond). In the real product the employee answers in their own app.
if (user && user.role !== 'ADMIN') window.location.replace(HOME_OF[user.role]);

const box = document.getElementById('pending');

function esc(text) {
  return String(text == null ? '' : text).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
}

async function render() {
  try {
    const list = (await api('GET', '/intro-requests/pending')).data;
    box.innerHTML = list.map((x) => `<div class="intro-row" data-intro-row="${x.intro_id}">
      <div><b>${esc(x.req_title)}</b> <span class="muted-s">· sample person ${esc(x.person_ref)} · expires ${day(x.expires_at)}</span>
        ${x.simulated ? '<span class="sample-chip">simulated</span>' : ''}</div>
      <div class="intro-actions">
        <button type="button" class="btn-mini ok" data-id="${x.intro_id}" data-decision="consent">Consent</button>
        <button type="button" class="btn-mini" data-id="${x.intro_id}" data-decision="decline">Decline</button>
      </div></div>`).join('') || '<p class="muted-s">No intro request is waiting.</p>';
  } catch (e) {
    showApiError(e);
  }
}

box.addEventListener('click', async (event) => {
  const b = event.target;
  if (!b.dataset.decision) return;
  try {
    await api('POST', '/intro-requests/' + b.dataset.id + '/respond', { decision: b.dataset.decision });
    document.getElementById('done-msg').textContent =
      b.dataset.decision === 'consent' ? 'Consent recorded (simulated).' : 'Declined (simulated).';
    render();
  } catch (e) {
    showApiError(e);
  }
});

render();
