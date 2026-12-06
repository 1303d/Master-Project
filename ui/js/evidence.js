// Step 2 · Look inside, connected to the API: GET /recognition/summary and GET /candidates (sample data, labelled),
// intro requests with POST /intro-requests. The HM never sees a name before the person consents (the consent is
// simulated by the Demo Admin persona in this demo).
if (user && user.role !== 'HM') window.location.replace(HOME_OF[user.role]);

const roleId = new URLSearchParams(location.search).get('id');
const role = getRole(roleId);

let tab = 'role';

function esc(text) {
  return String(text == null ? '' : text).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
}

function label() {
  return `<p class="sample-line"><span class="sample-chip">Sample data</span> ${esc(sampleLabel())}</p>`;
}

function times(n) {
  return n + (n === 1 ? ' time' : ' times');
}

function roleTab() {
  const rows = (CACHE.recog && CACHE.recog.items) || [];
  const covered = rows.filter((x) => x.people > 0);
  const gaps = rows.filter((x) => !x.people);
  return `${label()}
    <section class="panel-box">
      <h2 class="sec-label">Recognised inside</h2>
      ${covered.map((x) => `<div class="extra"><span><b>${esc(x.name)}</b>${x.kind === 'task' ? ' <span class="muted-s">(task group)</span>' : ''}</span>
        <span class="muted-s">recognised ${times(x.recognitions)} across ${x.people} ${x.people === 1 ? 'person' : 'people'}</span></div>`).join('')
        || '<p class="muted-s">No saved requirement is recognised yet. Save requirements in step 1 first.</p>'}
    </section>
    <section class="panel-box">
      <h2 class="sec-label">Gaps · likely hiring or training need</h2>
      ${gaps.length ? '<ul class="sum-list">' + gaps.map((x) => `<li>${esc(x.name)}</li>`).join('') + '</ul>'
        : '<p class="muted-s">No gaps.</p>'}
    </section>`;
}

function peopleTab() {
  const cands = candidatesFor();
  const intros = introsFor();
  if (!cands.length) return label() + '<section class="panel-box"><p>No internal candidate for these requirements yet.</p></section>';
  return label() + cands.map((c) => {
    const intro = intros.filter((x) => x.candidate_label === c.label).pop();
    const open = intro && (intro.status === 'requested' || intro.status === 'consented');
    return `<section class="panel-box cand" data-cand="${c.label}">
      <div class="cand-head">
        <div>
          <h2 class="cand-name">${esc(c.name || c.label)}</h2>
          ${c.name ? `<span class="muted-s">${c.label} · agreed to talk</span>` : ''}
        </div>
        ${intro ? `<span class="status ${introText(intro).cls}">${esc(introText(intro).text)}</span>` : ''}
        ${!open && !isLive(role) && role.status !== 'Filled internally'
          ? `<button type="button" class="btn-forge small" data-intro="${c.label}">Ask for an intro</button>` : ''}
      </div>
      <ul class="cand-list">${(c.reasons || []).map((r) => `<li><span>✓</span>${esc(r)}</li>`).join('')}</ul>
    </section>`;
  }).join('');
}

function render() {
  document.querySelectorAll('[data-tab]').forEach((b) => b.classList.toggle('on', b.dataset.tab === tab));
  document.getElementById('tab-body').innerHTML = tab === 'role' ? roleTab() : peopleTab();
}

document.getElementById('board').addEventListener('click', async (event) => {
  const t = event.target;
  if (t.dataset.tab) {
    tab = t.dataset.tab;
    render();
  }
  if (t.dataset.intro) {
    try {
      await api('POST', '/intro-requests', { req_id: roleId, candidate_label: t.dataset.intro });
      await loadEvidence(roleId);
      render();
    } catch (e) {
      showApiError(e);
    }
  }
});

async function init() {
  document.getElementById('role-title').textContent = shortId(role.id) + ' · ' + role.title;
  document.getElementById('back').href = 'hm-requirements.html?id=' + roleId;
  document.getElementById('next').href = 'hm-route.html?id=' + roleId;
  if (new URLSearchParams(location.search).get('tab') === 'people') tab = 'people';
  await loadEvidence(roleId);
  render();
}

if (!role) {
  window.location.replace('hm.html');
} else {
  init();
}
