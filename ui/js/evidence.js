// Step 2 · Look inside: what internal recognition shows about this role's requirements.
// Privacy: the HM never sees a name here. People appear as Candidate A, B, C until HR
// arranges an intro and the person agrees. Opted-out people are counted, never shown.

if (user && user.role !== 'HM') window.location.replace('hr.html');

const roleId = new URLSearchParams(location.search).get('id');
const role = getRole(roleId);

let tab = 'role';
let openReq = null;
let openCand = null;

function esc(text) {
  return String(text).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
}

function shareText(it) {
  return it.n ? Math.round((it.n / it.N) * 100) + '%' : 'added by you';
}

function messageCard(m, who) {
  return `<article class="moment">
    <div class="moment-head">
      <span>${who} · ${m.when} · from a teammate in ${esc(m.from)}</span>
      <span class="award award-${m.award.toLowerCase()}">${m.award}</span>
    </div>
    <p>“…<mark>${esc(m.hit)}</mark>…”</p>
    <span class="moment-foot">${esc(m.value)} · ${m.congrats} congratulations · level shown: ${m.level}</span>
  </article>`;
}

function roleTab(items) {
  const core = coreItems(items);
  const covered = core.filter((it) => evidenceFor(it.id).people > 0);
  const gaps = core.filter((it) => evidenceFor(it.id).people === 0);
  const moments = covered.reduce((sum, it) => sum + evidenceFor(it.id).moments, 0);
  const optionalSeen = items.filter((it) => it.tag !== 'Core' && it.kind !== 'soft' && evidenceFor(it.id).people > 0);

  const coveredRows = covered.map((it) => {
    const ev = evidenceFor(it.id);
    const msgs = messagesFor(it.id);
    const open = openReq === it.id;
    const thin = ev.people <= 2;
    return `<tr>
        <td>${esc(it.label)}${it.kind === 'task' ? ' <span class="muted-s">(task)</span>' : ''}</td>
        <td class="num">${ev.moments}×</td>
        <td class="num ${thin ? 'thin' : ''}">${ev.people}</td>
        <td class="right"><button type="button" class="btn-mini" data-req="${it.id}">${open ? 'Hide' : 'Evidence'}</button></td>
      </tr>
      ${open ? `<tr class="open-row"><td colspan="4">
        ${msgs.map((m, i) => messageCard(m, 'Colleague ' + (i + 1))).join('')}
        <p class="muted-s">${ev.moments - msgs.length
          ? `${msgs.length} messages shown. ${ev.moments - msgs.length} more come from people who opted out of being quoted: counted, never shown.`
          : `All ${msgs.length} messages shown.`} Highlighted: the words that matched this requirement.</p>
      </td></tr>` : ''}`;
  }).join('');

  return `
    <div class="stats stats-3">
      <div class="stat"><span class="stat-k">Core covered</span><b>${covered.length} / ${core.length}</b><span>recognised in the last ${EVIDENCE_MONTHS} months</span></div>
      <div class="stat"><span class="stat-k">Recognition moments</span><b>${moments}</b><span>on core requirements</span></div>
      <div class="stat"><span class="stat-k">Gaps</span><b>${gaps.length}</b><span>core, no evidence inside</span></div>
    </div>

    <section class="panel-box">
      <h2 class="sec-label">Covered · ${covered.length} of ${core.length} core requirements</h2>
      <table class="table flat">
        <thead><tr><th>Requirement</th><th>Moments</th><th>People</th><th></th></tr></thead>
        <tbody>${coveredRows || '<tr><td colspan="4">No core requirement is recognised yet.</td></tr>'}</tbody>
      </table>
      <p class="muted-s">People counts of 2 or fewer are thin: treat them as a signal, not proof.</p>
    </section>

    <section class="panel-box">
      <h2 class="sec-label">Gaps · likely hiring or training need</h2>
      ${gaps.length
        ? `<table class="table flat"><thead><tr><th>Requirement</th><th>In postings</th></tr></thead><tbody>
            ${gaps.map((it) => `<tr><td>${esc(it.label)}</td><td class="num">${shareText(it)}</td></tr>`).join('')}
          </tbody></table>`
        : '<p class="muted-s">No gaps: every core requirement is recognised somewhere inside.</p>'}
    </section>

    <section class="panel-box">
      <h2 class="sec-label">Recognised here, but not core for this role</h2>
      ${optionalSeen.map((it) => {
        const ev = evidenceFor(it.id);
        return `<div class="extra"><span><b>${esc(it.label)}</b> <span class="muted-s">· ${ev.moments}× · ${ev.people} people</span></span><span class="muted-s">Optional here · in ${shareText(it)} of postings</span></div>`;
      }).join('')}
      ${EXTRA_REC.map((x) => `<div class="extra"><span><b>${esc(x.text)}</b> <span class="muted-s">· ${x.rec}× · ${x.ppl} people</span></span><span class="muted-s">${esc(x.why)}</span></div>`).join('')}
    </section>`;
}

function peopleTab(items) {
  const core = coreItems(items);
  const cands = candidatesFor(items);
  const intros = role.intros || [];

  if (!cands.length) {
    return `<section class="panel-box"><p>No one inside shows ${MIN_CORE_FOR_CANDIDATE} or more core requirements, including at least one task and one skill.</p></section>`;
  }

  return cands.map((c) => {
    const missing = core.filter((it) => !c.person.ev[it.id]);
    const intro = intros.find((x) => x.personId === c.person.id);
    const open = openCand === c.person.id;
    const msgs = c.shown.flatMap((it) => ((CAND_MSGS[c.person.id] || {})[it.id] || []));
    return `<section class="panel-box cand">
      <div class="cand-head">
        <div>
          <h2 class="cand-name">${c.label}</h2>
          <span class="muted-s">Shows ${c.shown.length} of ${core.length} core requirements (${c.tasks} task${c.tasks > 1 ? 's' : ''}, ${c.skills} skill${c.skills > 1 ? 's' : ''}) · ${c.moments} moments</span>
        </div>
        ${intro
          ? `<span class="status ${introText(intro).cls}">${introText(intro).text}</span>`
          : `<button type="button" class="btn-forge small" data-intro="${c.person.id}" data-label="${c.label}">Ask HR for an intro</button>`}
      </div>
      <ul class="cand-list">
        ${c.shown.map((it) => `<li><span>✓</span>${esc(it.label)} <em>${c.person.ev[it.id][0]} · ${c.person.ev[it.id][1]}×</em></li>`).join('')}
        ${missing.map((it) => `<li class="miss"><span>–</span>${esc(it.label)} <em>no recognition yet</em></li>`).join('')}
      </ul>
      <button type="button" class="btn-mini" data-cand="${c.person.id}">${open ? 'Hide moments' : 'Read their moments'}</button>
      ${open ? msgs.map((m) => messageCard(m, c.label)).join('') : ''}
    </section>`;
  }).join('') + `<p class="muted-s">Only people who opted in to internal staffing are listed. You learn a name only after HR asks them and they agree to talk.</p>`;
}

function render() {
  const items = getItems(role);
  document.querySelectorAll('[data-tab]').forEach((b) => b.classList.toggle('on', b.dataset.tab === tab));
  document.getElementById('tab-body').innerHTML = tab === 'role' ? roleTab(items) : peopleTab(items);
}

document.getElementById('board').addEventListener('click', (event) => {
  const t = event.target;
  if (t.dataset.tab) {
    tab = t.dataset.tab;
    render();
  }
  if (t.dataset.req) {
    openReq = openReq === t.dataset.req ? null : t.dataset.req;
    render();
  }
  if (t.dataset.cand) {
    openCand = openCand === t.dataset.cand ? null : t.dataset.cand;
    render();
  }
  if (t.dataset.intro) {
    const intros = (role.intros || []).concat({ personId: t.dataset.intro, label: t.dataset.label, status: 'Requested', when: today() });
    Object.assign(role, updateRole(roleId, { intros: intros }));
    render();
  }
});

function init() {
  document.getElementById('role-title').textContent = role.id + ' · ' + role.title;
  document.getElementById('back').href = 'hm-requirements.html?id=' + roleId;
  document.getElementById('next').href = 'hm-route.html?id=' + roleId;
  render();
}

if (!role) {
  window.location.replace('hm.html');
} else {
  init();
}
