// Employee side. Feed (the landing page: company news, new openings, recognition),
// Openings (filters, list, details, Apply), My profile (open to internal moves, what hiring
// managers see, my applications). Demo people: Amara Okafor (p1, open), Hannah Brooks (p7, not open).
// Everything is kept in this browser (store.js). The company and people are fictional.

const meUser = USERS.find((u) => u.name === (user || {}).name) || {};
if (user && meUser.role !== 'EMP') window.location.replace(meUser.home || 'signin.html');

const params = new URLSearchParams(location.search);
const VIEWS = ['feed', 'openings', 'profile'];
const view = VIEWS.includes(params.get('view')) ? params.get('view') : 'feed';
const me = PEOPLE.find((p) => p.id === meUser.personId) || { id: '', name: user ? user.name : '', team: '', ev: {}, optIn: false };
const first = me.name.split(' ')[0];
let selRole = params.get('role');
let flash = '';
const filters = { q: '', dept: '', type: '', who: '', match: false, sort: 'new' };

function esc(text) {
  return String(text).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
}

function initials(name) {
  return name.split(' ').map((w) => w[0]).join('').slice(0, 2).toUpperCase();
}

// "21 Nov" -> days ago (this year, or last year if that date is still ahead).
function daysAgo(text) {
  if (!text) return 0;
  const d = new Date(text + ' ' + new Date().getFullYear());
  if (isNaN(d)) return 0;
  if (d > new Date()) d.setFullYear(d.getFullYear() - 1);
  return Math.max(0, Math.floor((Date.now() - d) / 86400000));
}

function ago(n) {
  return n === 0 ? 'Today' : n === 1 ? 'Yesterday' : n + 'd ago';
}

// ---------- roles ----------
function liveRoles() {
  return loadRoles().filter(isLive);
}

function team(r) {
  if (r.dept) return r.dept;
  const owner = USERS.find((u) => u.name === r.owner);
  return owner ? owner.title.split('·').pop().trim() : r.owner + "'s team";
}

// The hiring manager to write to: a Rolesmith user, or the department lead.
function contact(r) {
  const u = USERS.find((x) => x.name === r.owner);
  if (u) return { name: u.name, email: u.email };
  const l = typeof leadFor === 'function' ? leadFor(r.dept) : null;
  return l ? { name: l.name, email: l.email } : { name: r.owner, email: '' };
}

function internalOnly(r) {
  return r.status === 'Posted internally';
}

// How many of a role's core requirements this person's recognition shows.
function match(r) {
  const core = coreItems(getItems(r));
  return { core: core, shown: core.filter((it) => me.ev[it.id]) };
}

const MATCH_GOOD = 3;

// ---------- sidebar ----------
const ICONS = {
  feed: '<path d="M4 5h16M4 12h16M4 19h10"/>',
  openings: '<rect x="3" y="7" width="18" height="13" rx="2"/><path d="M9 7V5a2 2 0 0 1 2-2h2a2 2 0 0 1 2 2v2"/>',
  profile: '<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>',
  mail: '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 7l9 6 9-6"/>'
};

function renderSide() {
  const unread = unreadMail(meUser.email);
  const link = (key, href, label, extra) => `<a href="${href}" class="${view === key ? 'on' : ''}">
      <b><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round">${ICONS[key]}</svg></b>
      ${label}${extra || ''}</a>`;
  document.getElementById('emp-side').innerHTML = `
    <span class="side-label">${esc(WORKSPACE)}</span>
    <nav class="stepper">
      ${link('feed', 'employee.html', 'Feed')}
      ${link('openings', 'employee.html?view=openings', 'Openings', ` <span class="side-count">${liveRoles().length}</span>`)}
      ${link('profile', 'employee.html?view=profile', 'My profile')}
      ${link('mail', 'messages.html', 'Mail', unread ? ` <span class="badge inline">${unread}</span>` : '')}
    </nav>`;
}

// ---------- Feed ----------
function postCard(p) {
  return `<article class="panel-box feed-post ${p.pinned ? 'pinned' : ''}">
      <div class="fp-head">
        <span class="ct-avatar">${initials(p.by)}</span>
        <div class="cc-who"><b>${esc(p.by)}</b><span>${esc(p.role)} · ${ago(p.daysAgo)}</span></div>
        <span class="fp-tag">${p.pinned ? 'Pinned · ' : ''}${esc(p.tag)}</span>
      </div>
      <h3 class="fp-title">${esc(p.title)}</h3>
      <p class="fp-text">${esc(p.text)}</p>
    </article>`;
}

// One card for the newest openings, so the feed is not a list of jobs.
function openingsCard(roles) {
  const newest = roles.slice().sort((x, y) => daysAgo(x.postedOn) - daysAgo(y.postedOn)).slice(0, 4);
  return `<article class="panel-box feed-post fp-opening">
      <div class="fp-head">
        <span class="em-ico"><svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round">${ICONS.openings}</svg></span>
        <div class="cc-who"><b>New openings inside</b><span>${roles.length} open ${roles.length === 1 ? 'role' : 'roles'} · your match from your recognition</span></div>
        <a class="btn-mini" href="employee.html?view=openings">See all</a>
      </div>
      <div class="fp-roles">${newest.map((r) => {
        const m = match(r);
        return `<a class="fp-role" href="employee.html?view=openings&role=${r.id}">
          <span><b>${esc(r.title)}</b><span>${esc(team(r))}${r.offer ? ' · ' + esc(r.offer.loc) : ''} · ${ago(daysAgo(r.postedOn))}</span></span>
          <span class="fp-tag">${internalOnly(r) ? 'Employees only' : 'Also public'}</span>
          <span class="fp-match ${m.shown.length >= MATCH_GOOD ? 'good' : ''}"><b>${m.shown.length}/${m.core.length}</b> core</span>
        </a>`;
      }).join('')}</div>
    </article>`;
}

// Recognition from people open to internal moves (others are never named or quoted).
function recognitionCards() {
  const out = [];
  PEOPLE.filter((p) => p.optIn).forEach((p) => {
    Object.values(CAND_MSGS[p.id] || {}).forEach((list) => list.forEach((m) => {
      if (m.award === 'Gold' && m.pre) out.push({ p: p, m: m });
    }));
  });
  return out.slice(0, 3).map((x, i) => ({
    t: 2 + i * 3,
    html: `<article class="panel-box feed-post">
      <div class="fp-head">
        <span class="mom-icon mi-gold">✱</span>
        <div class="cc-who"><b>${esc(x.p.name)} received a Gold award</b><span>From a teammate in ${esc(x.m.from)} · ${ago(2 + i * 3)}</span></div>
        <span class="fp-tag">Recognition</span>
      </div>
      <p class="fp-text fp-quote">“${esc(x.m.pre + x.m.hit + (x.m.post || ''))}”</p>
      <span class="muted-s">${esc(x.m.value)} · ${x.m.congrats} congratulations</span>
    </article>` }));
}

function feedView() {
  const items = FEED_POSTS.map((p) => ({ t: p.daysAgo, pinned: p.pinned, html: postCard(p) }))
    .concat(liveRoles().length ? [{ t: Math.min(...liveRoles().map((r) => daysAgo(r.postedOn))), html: openingsCard(liveRoles()) }] : [])
    .concat(recognitionCards())
    .sort((a, b) => (b.pinned ? 1 : 0) - (a.pinned ? 1 : 0) || a.t - b.t);

  const best = liveRoles().map((r) => ({ r: r, m: match(r) })).filter((x) => x.m.shown.length)
    .sort((a, b) => b.m.shown.length / b.m.core.length - a.m.shown.length / a.m.core.length).slice(0, 3);

  return `<div class="em-head"><div><h1>Hi ${esc(first)}</h1><p class="page-sub">What's happening at ${esc(WORKSPACE)}.</p></div><span class="sample-chip">Sample data</span></div>
    <div class="feed-grid">
      <div class="feed-main">${items.map((x) => x.html).join('')}</div>
      <aside class="feed-rail">
        <section class="panel-box rail-me">
          <span class="ct-avatar">${initials(me.name)}</span>
          <div class="cc-who"><b>${esc(me.name)}</b><span>${esc(me.team)}</span></div>
          <p class="rail-state ${me.optIn ? 'on' : ''}"><i></i>${me.optIn ? 'Open to internal moves' : 'Hidden from hiring managers'}</p>
          <a class="rail-link" href="employee.html?view=profile">My profile →</a>
        </section>
        <section class="panel-box">
          <h2 class="rail-title">Best matches for you</h2>
          ${best.map((x) => `<a class="rail-row" href="employee.html?view=openings&role=${x.r.id}">
            <span><b>${esc(x.r.title)}</b><span>${esc(team(x.r))}</span></span><em>${x.m.shown.length}/${x.m.core.length}</em></a>`).join('') || '<p class="muted-s">No matches yet.</p>'}
          <a class="rail-link" href="employee.html?view=openings">All openings →</a>
        </section>
        <section class="panel-box">
          <h2 class="rail-title">From the industry</h2>
          ${NEWS.slice(0, 4).map((n) => `<a class="rail-news" href="${n.url}" target="_blank" rel="noopener"><b>${esc(n.title)}</b><span>${esc(n.note)}</span></a>`).join('')}
        </section>
      </aside>
    </div>`;
}

// ---------- Openings ----------
function filtered() {
  const q = filters.q.trim().toLowerCase();
  return liveRoles().filter((r) => {
    const m = match(r);
    if (filters.dept && team(r) !== filters.dept) return false;
    if (filters.type && (!r.offer || r.offer.type !== filters.type)) return false;
    if (filters.who === 'inside' && !internalOnly(r)) return false;
    if (filters.who === 'public' && internalOnly(r)) return false;
    if (filters.match && m.shown.length < MATCH_GOOD) return false;
    if (q && !(r.title + ' ' + team(r) + ' ' + getItems(r).map((it) => it.label).join(' ')).toLowerCase().includes(q)) return false;
    return true;
  }).sort((a, b) => filters.sort === 'match'
    ? match(b).shown.length - match(a).shown.length
    : daysAgo(a.postedOn) - daysAgo(b.postedOn));
}

function options(values, current, allLabel) {
  return `<option value="">${allLabel}</option>` +
    values.map((v) => `<option value="${esc(v)}" ${v === current ? 'selected' : ''}>${esc(v)}</option>`).join('');
}

function openingsView() {
  const roles = liveRoles();
  const depts = [...new Set(roles.map(team))].sort();
  const types = [...new Set(roles.filter((r) => r.offer).map((r) => r.offer.type))].sort();
  return `<div class="em-head"><div><h1>Openings</h1><p class="page-sub">Roles open inside ${esc(WORKSPACE)}. Your match comes from your recognition, and only you see it.</p></div></div>
    <div class="op-filters" id="op-filters">
      <input type="search" id="f-q" placeholder="Search a role or skill" aria-label="Search openings">
      <select id="f-dept" aria-label="Department">${options(depts, filters.dept, 'All departments')}</select>
      <select id="f-type" aria-label="Work type">${options(types, filters.type, 'Any work type')}</select>
      <select id="f-who" aria-label="Who can apply">
        <option value="">Anyone can apply</option>
        <option value="inside">Employees only</option>
        <option value="public">Also public</option>
      </select>
      <label class="op-check"><input type="checkbox" id="f-match"> Good match (${MATCH_GOOD}+ core)</label>
      <select id="f-sort" aria-label="Sort"><option value="new">Newest first</option><option value="match">Best match first</option></select>
    </div>
    <div class="op-panes">
      <div class="op-list-wrap"><p class="muted-s op-count" id="op-count"></p><div class="op-list" id="op-list"></div></div>
      <section class="panel-box op-detail" id="op-detail"></section>
    </div>`;
}

function listCard(r) {
  const m = match(r);
  const applied = hasApplied(r.id, me.id);
  return `<button type="button" class="op-item ${r.id === selRole ? 'on' : ''}" data-role="${r.id}">
      <span class="op-item-top"><b>${esc(r.title)}</b><span class="msg-when">${ago(daysAgo(r.postedOn))}</span></span>
      <span class="op-meta">${esc(team(r))}${r.offer ? ' · ' + esc(r.offer.loc) + ' · ' + esc(r.offer.type) : ''}</span>
      <span class="op-chips">
        <span class="fp-match ${m.shown.length >= MATCH_GOOD ? 'good' : ''}"><b>${m.shown.length}/${m.core.length}</b> core</span>
        <span class="fp-tag">${internalOnly(r) ? 'Employees only' : 'Also public'}</span>
        ${applied ? '<span class="em-applied">✓ Applied</span>' : ''}
      </span>
    </button>`;
}

function reqList(items) {
  return `<ul class="em-list">${items.map((it) => `<li class="${me.ev[it.id] ? 'yes' : ''}"><i>${me.ev[it.id] ? '✓' : ''}</i>${esc(it.label)}${me.ev[it.id] && it.kind !== 'task' ? `<span>${me.ev[it.id][0]}</span>` : ''}</li>`).join('')}</ul>`;
}

function detailHtml(r) {
  if (!r) return '<div class="msg-empty"><p>No openings match these filters.</p></div>';
  const m = match(r);
  const items = getItems(r);
  const tasks = m.core.filter((it) => it.kind === 'task');
  const skills = m.core.filter((it) => it.kind !== 'task');
  const nice = items.filter((it) => it.tag !== 'Core' && it.kind !== 'soft');
  const applied = hasApplied(r.id, me.id);
  const c = contact(r);
  const o = r.offer || {};
  const reqs = r.reqs || {};
  const pct = m.core.length ? Math.round(m.shown.length / m.core.length * 100) : 0;
  return `${flash ? `<p class="lock-msg ok">${flash}</p>` : ''}
    <div class="op-d-head">
      <div><span class="att-kind">${esc(team(r))}</span><h2 class="op-d-title">${esc(r.title)}</h2>
        <span class="muted-s">${o.loc ? esc(o.loc) + ' · ' + esc(o.type) + ' · ' : ''}posted ${esc(r.postedOn || '')}</span></div>
      <div class="op-d-actions">
        ${c.email ? `<a class="btn-mini" href="messages.html?to=${encodeURIComponent(c.email)}&subject=${encodeURIComponent('Question about the ' + r.title + ' role')}&body=${encodeURIComponent(`Hi ${c.name.split(' ')[0]},\n\nI saw the ${r.title} opening and had a question:\n\n\n\nThanks,\n${me.name}`)}">Ask ${esc(c.name.split(' ')[0])}</a>` : ''}
        ${applied ? `<span class="em-applied">✓ Applied ${esc(applied.on)}</span>` : `<button type="button" class="btn-forge small" data-apply="${r.id}">Apply</button>`}
      </div>
    </div>
    <div class="op-facts">
      <div><span>Hiring manager</span><b>${esc(c.name)}</b></div>
      <div><span>Salary</span><b>${o.min && o.max ? esc(o.min) + ' – ' + esc(o.max) : 'Not shown'}</b></div>
      <div><span>Experience</span><b>${esc(reqs.experience || 'Not specified')}</b></div>
      <div><span>Who can apply</span><b>${internalOnly(r) ? 'Employees only' : 'Employees and public'}</b></div>
    </div>
    <div class="op-match">
      <div class="op-match-num"><b>${m.shown.length}<small> of ${m.core.length}</small></b><span>core requirements your recognition shows</span></div>
      <div class="op-bar"><i style="width:${pct}%"></i></div>
    </div>
    <div class="op-cols">
      ${tasks.length ? `<div><h3 class="em-h3">What you will do</h3>${reqList(tasks)}</div>` : ''}
      ${skills.length ? `<div><h3 class="em-h3">Core skills</h3>${reqList(skills)}</div>` : ''}
    </div>
    ${nice.length ? `<h3 class="em-h3">Nice to have</h3><div class="op-nice">${nice.map((it) => `<span class="${me.ev[it.id] ? 'yes' : ''}">${me.ev[it.id] ? '✓ ' : ''}${esc(it.label)}</span>`).join('')}</div>` : ''}
    <p class="muted-s op-note">✓ = your recognition shows it. Gaps are normal: hiring managers look at the whole picture.${reqs.education ? ' Education: ' + esc(reqs.education) + '.' : ''}</p>`;
}

function renderOpenings() {
  const list = filtered();
  if (!list.some((r) => r.id === selRole)) selRole = list.length ? list[0].id : null;
  document.getElementById('op-count').textContent = `${list.length} of ${liveRoles().length} openings`;
  document.getElementById('op-list').innerHTML = list.map(listCard).join('') || '<p class="muted-s">No openings match. Try clearing a filter.</p>';
  document.getElementById('op-detail').innerHTML = detailHtml(list.find((r) => r.id === selRole));
}

// ---------- My profile ----------
const LABELS = {};
ROLE_TASKS.forEach((t) => { LABELS[t.task_id] = { label: t.task_text, kind: 'Task' }; });
ROLE_SKILLS.forEach((s) => { LABELS[s.canonical_skill_id] = { label: s.display_label, kind: 'Skill' }; });

function optInBox() {
  const on = me.optIn;
  return `<section class="panel-box em-optin ${on ? 'on' : ''}">
      <div>
        <h2 class="cc-title">Open to internal moves</h2>
        <p>${on
          ? 'Hiring managers can find you for roles that fit. They see your name, team and the recognition moments that match their role, and can message you here.'
          : 'You are hidden. Hiring managers still see totals that include you, but never your name, team or recognition messages. You can still browse openings and apply.'}</p>
        <span class="muted-s">You can change this at any time.</span>
      </div>
      <button type="button" class="em-switch" role="switch" aria-checked="${on}" aria-label="Open to internal moves" data-act="optin"><span></span></button>
    </section>`;
}

function profileView() {
  const rows = Object.entries(me.ev).filter(([id]) => LABELS[id]);
  const moments = rows.reduce((sum, [, v]) => sum + v[1], 0);
  const apps = loadApps().filter((a) => a.personId === me.id).map((a) => ({ a: a, r: getRole(a.roleId) })).filter((x) => x.r);
  return `<div class="em-head"><div><h1>My profile</h1><p class="page-sub">What hiring managers can see, and the roles you applied for.</p></div></div>
    ${optInBox()}
    <div class="em-grid">
      <section class="panel-box">
        <div class="wf-head"><h2 class="cc-title">What hiring managers see</h2>
          ${me.optIn ? '<span class="em-state on">Visible</span>' : '<span class="em-state">Hidden</span>'}</div>
        <p class="muted-s wf-note">From recognition you received in the last ${EVIDENCE_MONTHS} months. A moment counts only when the message named the skill or task.</p>
        ${rows.length ? `<table class="table flat cc-table em-table">
          <thead><tr><th>Shown in recognition</th><th>Type</th><th>Level</th><th>Moments</th></tr></thead>
          <tbody>${rows.map(([id, v]) => `<tr><td><b>${esc(LABELS[id].label)}</b></td><td>${LABELS[id].kind}</td><td>${v[0]}</td><td>${v[1]}×</td></tr>`).join('')}</tbody>
        </table><p class="muted-s">${moments} recognition ${moments === 1 ? 'moment' : 'moments'} in total.</p>`
        : '<p class="muted-s">No recognition linked to skills yet.</p>'}
      </section>
      <section class="panel-box">
        <h2 class="cc-title">My applications</h2>
        ${apps.length ? `<table class="table flat em-apps">
          <thead><tr><th>Role</th><th>Applied</th><th>Status</th></tr></thead>
          <tbody>${apps.map((x) => `<tr><td><a href="employee.html?view=openings&role=${x.r.id}"><b>${esc(x.r.title)}</b></a><span class="wf-lead">${esc(team(x.r))}</span></td>
            <td>${esc(x.a.on)}</td><td>${isLive(x.r) ? 'With the hiring manager' : 'Closed'}</td></tr>`).join('')}</tbody>
        </table>` : '<p class="muted-s">You have not applied for anything yet. <a href="employee.html?view=openings">See openings →</a></p>'}
      </section>
    </div>`;
}

// ---------- render + events ----------
function render() {
  renderSide();
  const box = document.getElementById('emp');
  if (view === 'openings') {
    box.innerHTML = openingsView();
    renderOpenings();
  } else {
    box.innerHTML = view === 'profile' ? profileView() : feedView();
  }
}

function apply(id) {
  const r = getRole(id);
  const c = contact(r);
  const m = match(r);
  addApp(r.id, me.id);
  // The hiring manager hears about it in Mail, with the role attached.
  if (c.email) {
    const list = loadMsgs();
    list.push({ thread: 't' + Date.now(), from: meUser.email, to: c.email, subject: `${r.title} · application from ${me.name}`,
      body: `Hi ${c.name.split(' ')[0]},\n\nI've applied for the ${r.title} role. My recognition shows ${m.shown.length} of its ${m.core.length} core requirements. I'd be glad to talk about it whenever suits you.\n\nThanks,\n${me.name}\n${me.team}`,
      when: today(), at: Date.now(), read: false, roleCard: r.id, slots: [] });
    saveMsgs(list);
  }
  flash = `Applied. ${c.email ? esc(c.name) + ' has been told in Mail.' : ''}`;
}

const box = document.getElementById('emp');

box.addEventListener('click', (event) => {
  const b = event.target.closest('button');
  if (!b) return;
  if (b.dataset.act === 'optin') {
    setOptIn(me.id, !me.optIn);
    render();
  }
  if (b.dataset.role) {
    selRole = b.dataset.role;
    flash = '';
    history.replaceState(null, '', 'employee.html?view=openings&role=' + selRole);
    renderOpenings();
  }
  if (b.dataset.apply) {
    apply(b.dataset.apply);
    renderOpenings();
  }
});

box.addEventListener('input', (event) => {
  const t = event.target;
  if (!t.closest('#op-filters')) return;
  filters.q = document.getElementById('f-q').value;
  filters.dept = document.getElementById('f-dept').value;
  filters.type = document.getElementById('f-type').value;
  filters.who = document.getElementById('f-who').value;
  filters.match = document.getElementById('f-match').checked;
  filters.sort = document.getElementById('f-sort').value;
  flash = '';
  renderOpenings();
});

if (user) render();
