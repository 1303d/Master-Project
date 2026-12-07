// Step 2 · Look inside: one view. Three totals for the role, then the people
// who show it, by name, so the HM can contact them directly. Internal hiring ends here.
// Only if no one fits does the HM opt for external, which leads to step 3 (Send to HR).
// Privacy: only people who turned on "Open to internal moves" are named. Everyone else is
// counted in totals only, and any count below 3 reads "fewer than 3".

requireRole('HM');

const roleId = new URLSearchParams(location.search).get('id');
let role = getRole(roleId);

const SMALL_GROUP = 3;
const MAX_MOMENTS = 5;  // moments shown per person; the totals still count all of them
const AWARD_RANK = { Gold: 0, Silver: 1, Bronze: 2, Thanks: 3 };
let selCand = null;   // which candidate tab is open
let momFilter = 'all'; // moments filter: 'all' or a requirement id

function esc(text) {
  return String(text).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
}

// Small-group rule: never show an exact count of 1 or 2 people.
function peopleCount(n) {
  return n < SMALL_GROUP ? 'fewer than 3' : String(n);
}

function messageCard(m, person, it) {
  const first = person.name.split(' ')[0];
  const mark = '<mark>' + esc(m.hit) + '</mark>';
  const text = m.pre ? esc(m.pre) + mark + esc(m.post || '') : '…' + mark + '…';
  return `<article class="mom">
    <div class="mom-head">
      <span class="mom-icon mi-${m.award.toLowerCase()}">✱</span>
      <div class="mom-who"><b>${esc(first)} received ${m.award === 'Thanks' ? 'a thank-you' : 'a ' + m.award + ' award'}</b><span>From a teammate in ${esc(m.from)} · ${m.when}</span></div>
      <div class="mom-chips"><span class="mom-value">${esc(m.value)}</span><span class="award award-${m.award.toLowerCase()}">${m.award}</span></div>
    </div>
    <p class="mom-text">“${text}”</p>
    <div class="mom-foot"><span class="mom-tag" title="${esc(it.label)}">${esc(it.label)} · ${m.level}</span><span>${m.congrats} congratulations</span></div>
  </article>`;
}

function initials(name) {
  return name.split(' ').map((w) => w[0]).join('').slice(0, 2);
}

// Candidates: one tab per person, then that person's numbers, what they show, and the moments behind it.
function candidatesBlock(core) {
  const cands = candidatesFor(getItems(role));
  const hidden = PEOPLE.filter((p) => !p.optIn && core.filter((it) => p.ev[it.id]).length >= MIN_CORE_FOR_CANDIDATE).length;
  const hiddenLine = hidden ? `<p class="muted-s">${peopleCount(hidden)} more would fit but are not open to internal moves.</p>` : '';
  if (!cands.length) {
    return `<h2 class="sec-label sec-out">Candidates · open to internal moves</h2>
      <section class="panel-box"><p>No one open to internal moves fits yet.</p></section>${hiddenLine}`;
  }
  const c = cands.find((x) => x.person.id === selCand) || cands[0];
  const p = c.person;
  const first = p.name.split(' ')[0];
  const all = c.shown.flatMap((it) => ((CAND_MSGS[p.id] || {})[it.id] || []).map((m) => ({ m: m, it: it })));
  // Show at most MAX_MOMENTS per person: strongest award first, then most congratulations.
  const list = (momFilter === 'all' ? all : all.filter((x) => x.it.id === momFilter))
    .slice().sort((x, y) => AWARD_RANK[x.m.award] - AWARD_RANK[y.m.award] || y.m.congrats - x.m.congrats)
    .slice(0, MAX_MOMENTS);
  const notShown = c.moments - list.length;

  return `<h2 class="sec-label sec-out">Candidates · open to internal moves</h2>
    <div class="cand-tabs">${cands.map((x) => `<button type="button" class="${x.person.id === p.id ? 'on' : ''}" data-cand="${x.person.id}">${esc(x.person.name)}</button>`).join('')}</div>

    <section class="panel-box cc-head">
      <span class="ct-avatar">${initials(p.name)}</span>
      <div class="cc-who"><b>${esc(p.name)}${hasApplied(roleId, p.id) ? ' <span class="em-applied">Applied</span>' : ''}</b><span>${esc(p.team)} · ${esc(p.email)}</span></div>
      <div class="cc-nums">
        <div><b>${c.shown.length}<small>/${core.length}</small></b><span>core shown</span></div>
        <div><b>${c.moments}</b><span>moments</span></div>
        <div><b>${core.length - c.shown.length}</b><span>gaps</span></div>
      </div>
      <a class="btn-forge small link-btn" href="messages.html?to=${p.id}&id=${roleId}">Message</a>
    </section>

    <section class="panel-box">
      <h2 class="cc-title">What recognition shows for ${esc(first)}</h2>
      <table class="table flat cc-table">
        <thead><tr><th>Requirement</th><th>Type</th><th>Level shown</th><th>Moments</th></tr></thead>
        <tbody>${c.shown.map((it) => `<tr><td><b>${esc(it.label)}</b></td><td>${it.kind === 'task' ? 'Task' : 'Skill'}</td><td>${p.ev[it.id][0]}</td><td>${p.ev[it.id][1]}×</td></tr>`).join('')}</tbody>
      </table>
    </section>

    <section class="panel-box">
      <div class="cc-row"><h2 class="cc-title">Recognition behind this</h2><span class="muted-s">award, company value and the words that matched</span></div>
      <div class="mom-filter">
        <button type="button" class="${momFilter === 'all' ? 'on' : ''}" data-mf="all">All · ${all.length}</button>
        ${c.shown.map((it) => {
          const n = all.filter((x) => x.it.id === it.id).length;
          return n ? `<button type="button" class="${momFilter === it.id ? 'on' : ''}" data-mf="${it.id}" title="${esc(it.label)}">${esc(it.label)} · ${n}</button>` : '';
        }).join('')}
      </div>
      ${list.map((x) => messageCard(x.m, p, x.it)).join('')}
      ${momFilter === 'all' && notShown > 0 ? `<p class="muted-s">Top ${list.length} shown · ${notShown} more counted.</p>` : ''}
    </section>
    ${hiddenLine}`;
}

// Next step: post the role inside (employees see it and apply) or hire externally.
// Either way it goes to HR in step 3, and HR posts it.
const ROUTES = {
  Internal: { title: 'Post internally', text: 'Every employee can see it in Openings and apply. HR checks it, then posts it inside.' },
  External: { title: 'Hire externally', text: 'HR sets the offer and posts the role on the public careers page.' }
};

// Her headline: how many core requirements recognition covers. The core requirements nobody shows yet go in a
// collapsed list, not in the headline (real roles have many more core skills than her sample).
function gapLine(core, gaps) {
  if (!core.length) return '';
  return `<p class="gap-head"><b>${core.length - gaps.length} of ${core.length}</b> core requirements recognised inside.</p>` +
    (gaps.length ? `<details class="gap-list"><summary>Not seen in recognition yet (${gaps.length})</summary>
      <ul>${gaps.map((it) => `<li>${esc(it.label)} <small>${it.kind === 'task' ? 'task' : 'skill'}</small></li>`).join('')}</ul>
    </details>` : '');
}

function routeBlock(core, gaps) {
  const locked = isLocked(role);
  const chosen = ROUTES[role.route];
  if (chosen) {
    return `<section class="panel-box ext-box on">
        <div><h2 class="sec-label">${chosen.title} chosen</h2>
        <p class="muted-s">${chosen.text} Step 3 sends it to HR.</p></div>
        <div class="ext-actions">
          ${locked ? '' : '<button type="button" class="btn-ghost" id="change-route">Change</button>'}
          <a class="btn-forge link-btn" href="hm-send.html?id=${roleId}">Continue →</a>
        </div>
      </section>`;
  }
  return `<section class="panel-box route-box">
      <h2 class="sec-label">Next step</h2>
      ${gapLine(core, gaps)}
      <p class="muted-s">Message the people above directly, or post the role so more people can find it.</p>
      <div class="route-opts">
        ${Object.entries(ROUTES).map(([k, r]) => `<button type="button" class="route-opt" data-route="${k}" ${locked ? 'disabled' : ''}>
          <b>${r.title} →</b><span>${r.text}</span></button>`).join('')}
      </div>
    </section>`;
}

function render() {
  const core = coreItems(getItems(role));
  const gaps = core.filter((it) => evidenceFor(it.id).people === 0);
  document.getElementById('body').innerHTML =
    candidatesBlock(core) + routeBlock(core, gaps);
}

document.getElementById('board').addEventListener('click', (event) => {
  const t = event.target;
  if (t.dataset.cand) {
    selCand = t.dataset.cand;
    momFilter = 'all';
    render();
  }
  if (t.dataset.mf) {
    momFilter = t.dataset.mf;
    render();
  }
  const opt = t.closest('[data-route]');
  // The route is stored in the draft's details (PATCH /requisitions/{id}/details).
  if (opt && !opt.disabled) {
    saveDetails(roleId, { route: opt.dataset.route })
      .then(() => { window.location.href = 'hm-send.html?id=' + roleId; }).catch(showApiError);
  }
  if (t.id === 'change-route') {
    saveDetails(roleId, { route: null }).then((r) => { role = r; render(); }).catch(showApiError);
  }
});

if (!role) {
  window.location.replace('hm.html');
} else {
  document.getElementById('role-title').textContent = shortId(role.id) + ' · ' + role.title;
  document.getElementById('back').href = 'hm-requirements.html?id=' + roleId;
  render();
}
