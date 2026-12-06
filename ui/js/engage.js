// HR · Content engagement: pick a posted role by job ID or title, see how it is doing.
if (user && user.role !== 'HR') window.location.replace('hm.html');

function esc(text) {
  return String(text).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
}
function pct(x) { return Math.round(x * 100) + '%'; }
function bar(label, right, share, low) {
  return `<div class="eng-bar"><div class="eng-row"><span>${label}</span><b>${right}</b></div>
    <div class="bar wide"><i style="width:${pct(share)}${low ? ';background:#E5484D' : ''}"></i></div></div>`;
}

// Only roles HR approved and sent: posted (inside or out) or filled after posting.
function sentRoles() {
  return loadRoles().filter((r) => isLive(r) || (r.status === 'Filled internally' && r.postType));
}

function search(text) {
  const q = text.trim().toLowerCase();
  return sentRoles().filter((r) => r.id.toLowerCase().includes(q) || r.title.toLowerCase().includes(q));
}

// ---------- chart pieces (plain SVG / HTML, colors from validated CSS variables) ----------
const W = 640, H = 200, PAD = { l: 34, r: 12, t: 14, b: 26 };

function lineChart(daily) {
  const max = Math.max(...daily);
  const top = Math.ceil(max / 5) * 5 || 5;
  const x = (i) => PAD.l + (i * (W - PAD.l - PAD.r)) / (daily.length - 1);
  const y = (v) => H - PAD.b - (v / top) * (H - PAD.t - PAD.b);
  const pts = daily.map((v, i) => x(i) + ',' + y(v)).join(' ');
  const grid = [0, top / 2, top].map((v) => `<line x1="${PAD.l}" x2="${W - PAD.r}" y1="${y(v)}" y2="${y(v)}" class="grid"/>
    <text x="${PAD.l - 8}" y="${y(v) + 4}" class="axis" text-anchor="end">${v}</text>`).join('');
  const ticks = [0, 6, 13].map((i) => `<text x="${x(i)}" y="${H - 6}" class="axis" text-anchor="middle">Day ${i + 1}</text>`).join('');
  // one invisible hit column per day, wider than the mark, for the hover tooltip
  const step = (W - PAD.l - PAD.r) / (daily.length - 1);
  const hits = daily.map((v, i) => `<rect class="hit" x="${x(i) - step / 2}" y="${PAD.t}" width="${step}" height="${H - PAD.t - PAD.b}"
    data-tip="Day ${i + 1}: &lt;b&gt;${v}&lt;/b&gt; applicant${v === 1 ? '' : 's'}" data-x="${x(i)}" data-y="${y(v)}"/>`).join('');
  return `<svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="Applicants per day over the first 14 days">
    ${grid}${ticks}
    <polygon class="area" points="${x(0)},${y(0)} ${pts} ${x(daily.length - 1)},${y(0)}"/>
    <polyline class="line" points="${pts}"/>
    <line class="cross" id="cross" y1="${PAD.t}" y2="${H - PAD.b}" x1="-10" x2="-10"/>
    <circle class="dot" id="dot" r="5" cx="-10" cy="-10"/>
    ${hits}</svg>`;
}

// Horizontal bars, one hue, sorted. Values on the bar end in text ink, never series color.
function hbars(rows, total, unit) {
  const max = Math.max(...rows.map((r) => r[1])) || 1;
  return `<div class="hbars">${rows.map(([k, v]) => `
    <div class="hbar" data-tip="${k}: &lt;b&gt;${v}&lt;/b&gt;${total ? ' · ' + Math.round((100 * v) / total) + '% of ' + unit : ''}">
      <span class="hbar-k">${k}</span>
      <span class="hbar-track"><i style="width:${(100 * v) / max}%"></i></span>
      <b class="hbar-v">${v}</b>
    </div>`).join('')}</div>`;
}

// Funnel: ordinal blue ramp, light to dark as stages narrow.
function funnel(stages) {
  const top = stages[0][1] || 1;
  return `<div class="hbars">${stages.map(([k, v], i) => `
    <div class="hbar" data-tip="${k}: &lt;b&gt;${v}&lt;/b&gt; · ${Math.round((100 * v) / top)}% of applicants">
      <span class="hbar-k">${k}</span>
      <span class="hbar-track"><i class="f${i}" style="width:${Math.max(2, (100 * v) / top)}%"></i></span>
      <b class="hbar-v">${v}</b>
    </div>`).join('')}</div>`;
}

// One whole split into 4 parts: tall segmented bar, share printed on each block, plus a legend.
function segBar(parts, total) {
  return `<div class="segbar" role="img" aria-label="${parts.map(([k, v]) => k + ' ' + v).join(', ')}">
    ${parts.map(([k, v], i) => v ? `<span class="seg s${i}" style="flex:${v}" data-tip="${k}: &lt;b&gt;${v}&lt;/b&gt; · ${Math.round((100 * v) / total)}%">${(v / total) >= 0.08 ? Math.round((100 * v) / total) + '%' : ''}</span>` : '').join('')}
  </div>
  <div class="legend">${parts.map(([k, v], i) => `<span><i class="s${i}"></i>${k} <b>${v}</b></span>`).join('')}</div>`;
}

// Meter list: each core skill against 100% of applicants. Low ones get the critical color + icon + word.
function meters(skills) {
  return `<div class="hbars">${skills.map((s) => {
    const low = s.share < 0.25;
    return `<div class="hbar" data-tip="${esc(s.label)}: mentioned by &lt;b&gt;${Math.round(s.share * 100)}%&lt;/b&gt; of applicants">
      <span class="hbar-k">${esc(s.label)}</span>
      <span class="hbar-track meter"><i class="${low ? 'crit' : ''}" style="width:${s.share * 100}%"></i></span>
      <b class="hbar-v">${Math.round(s.share * 100)}%${low ? ' <span class="crit-tag">⚠ Low</span>' : ''}</b>
    </div>`;
  }).join('')}</div>`;
}

function tile(k, v, sub) {
  return `<div class="stat"><span class="stat-k">${k}</span><b>${v}</b><span>${sub}</span></div>`;
}

// ---------- internal postings: small numbers, so a summary, not charts ----------
function internalView(role) {
  const e = engagementFor(role);
  const intros = role.intros || [];
  const said = (s) => intros.filter((x) => x.status === s).length;
  return `
    <div class="dash-head"><h2>${role.id} · ${esc(role.title)}</h2><span class="status s-${role.status.toLowerCase().replace(/ /g, '-')}">${role.status}</span></div>
    <p class="lock-msg">Internal posting. Groups this small could identify people, so there are no charts or gender figures. Charts appear once the role goes external.</p>
    <div class="stats">
      ${tile('Internal applicants', e.applicants, 'sample data')}
      ${tile('Intros asked', intros.length, 'by the hiring manager')}
      ${tile('Agreed to talk', said('Agreed'), said('Declined') + ' declined')}
      ${tile('Outcome', role.status === 'Filled internally' ? 'Filled' : 'Open', role.status === 'Filled internally' ? 'inside, nothing went out' : 'still inside only')}
    </div>
    <p class="muted-s">Intro numbers are real: they come from Rolesmith's own intro requests.</p>`;
}

const BACK = '<button type="button" class="back link-back" data-back="1">← All posted roles</button>';

function show(role, fromHistory) {
  if (!fromHistory) history.pushState({ id: role.id }, '', '?id=' + role.id);   // browser Back works too
  document.getElementById('board').classList.add('viewing');   // hide the search while one role is open
  document.getElementById('results').innerHTML = '';
  document.getElementById('q').value = role.id + ' · ' + role.title;
  const dash = document.getElementById('dash');
  if (role.status !== 'Posted') { dash.innerHTML = BACK + internalView(role); return; }

  const e = engagementFor(role);
  const g = e.responded >= GENDER_MIN;
  const low = e.skills.filter((s) => s.share < 0.25);
  dash.innerHTML = BACK + `
    <div class="dash-head"><h2>${role.id} · ${esc(role.title)}</h2><span class="status s-posted">Posted</span><span class="muted-s">since ${role.postedOn}</span></div>
    <div class="notice">Sample data · in production these come from the job board and applicant tracking system.</div>

    <div class="stats">
      ${tile('Total applicants', e.applicants, e.views.toLocaleString('en-US') + ' views')}
      ${tile('Applied after viewing', (100 * e.applicants / e.views).toFixed(1) + '%', 'of people who saw it')}
      ${tile('Withdrawals', e.withdrawals.total, Math.round(100 * e.withdrawals.total / e.applicants) + '% of applicants')}
      ${tile('Reached interview', e.funnel[2][1], Math.round(100 * e.funnel[2][1] / e.applicants) + '% of applicants')}
    </div>

    <section class="panel-box chart-card">
      <h2 class="sec-label">Applicants per day <small>first 14 days</small></h2>
      ${lineChart(e.daily)}
    </section>

    <div class="two-col">
      <section class="panel-box chart-card">
        <h2 class="sec-label">Applicants by gender <small>self-reported · ${e.responded} of ${e.applicants} answered</small></h2>
        ${g ? segBar(e.gender, e.responded) : `<p class="muted-s">Fewer than ${GENDER_MIN} people answered, so no breakdown is shown.</p>`}
        <p class="muted-s">Totals only. Never shown against a person, never used in screening.</p>
      </section>
      <section class="panel-box chart-card">
        <h2 class="sec-label">Hiring funnel</h2>
        ${funnel(e.funnel)}
      </section>
    </div>

    <div class="two-col">
      <section class="panel-box chart-card">
        <h2 class="sec-label">Where applicants come from</h2>
        ${hbars(e.sources.map(([n, s]) => [n, Math.round(e.applicants * s)]), e.applicants, 'applicants')}
      </section>
      <section class="panel-box chart-card">
        <h2 class="sec-label">Why people withdrew <small>${e.withdrawals.total} in total</small></h2>
        ${hbars(e.withdrawals.reasons.slice().sort((a, b) => b[1] - a[1]), e.withdrawals.total, 'withdrawals')}
      </section>
    </div>

    <section class="panel-box chart-card">
      <h2 class="sec-label">Core skills applicants mention</h2>
      ${meters(e.skills)}
      ${low.length ? `<p class="hint-box">Few applicants mention <b>${low.map((s) => esc(s.label)).join(', ')}</b>, which ${low.length > 1 ? 'are' : 'is'} core.
        Ask ${esc(role.owner)} whether ${low.length > 1 ? 'one could be' : 'it could be'} optional, or add “we train for this” to the posting.</p>` : ''}
    </section>

    <details class="panel-box data-table">
      <summary>View the numbers as a table</summary>
      <table class="table flat"><tbody>
        <tr><td>Applicants per day</td><td class="num">${e.daily.join(', ')}</td></tr>
        ${g ? e.gender.map(([k, v]) => `<tr><td>Gender · ${k}</td><td class="num">${v}</td></tr>`).join('') : ''}
        ${e.funnel.map(([k, v]) => `<tr><td>Funnel · ${k}</td><td class="num">${v}</td></tr>`).join('')}
        ${e.sources.map(([k, s]) => `<tr><td>Source · ${k}</td><td class="num">${Math.round(e.applicants * s)}</td></tr>`).join('')}
        ${e.withdrawals.reasons.map(([k, v]) => `<tr><td>Withdrew · ${k}</td><td class="num">${v}</td></tr>`).join('')}
        ${e.skills.map((s) => `<tr><td>Mentions · ${esc(s.label)}</td><td class="num">${Math.round(s.share * 100)}%</td></tr>`).join('')}
      </tbody></table>
    </details>`;
}

// ---------- one shared hover tooltip for every chart ----------
const tip = document.createElement('div');
tip.className = 'tip';
tip.hidden = true;
document.body.appendChild(tip);

document.getElementById('dash').addEventListener('mouseover', (event) => {
  const t = event.target.closest('[data-tip]');
  if (!t) return;
  tip.innerHTML = t.dataset.tip;
  tip.hidden = false;
  if (t.dataset.x) {                       // line chart: move crosshair + dot to the day
    const svg = t.ownerSVGElement;
    svg.querySelector('#cross').setAttribute('x1', t.dataset.x);
    svg.querySelector('#cross').setAttribute('x2', t.dataset.x);
    svg.querySelector('#dot').setAttribute('cx', t.dataset.x);
    svg.querySelector('#dot').setAttribute('cy', t.dataset.y);
  }
});
document.getElementById('dash').addEventListener('mousemove', (event) => {
  tip.style.left = event.pageX + 14 + 'px';
  tip.style.top = event.pageY - 36 + 'px';
});
document.getElementById('dash').addEventListener('mouseout', (event) => {
  if (!event.relatedTarget || !event.relatedTarget.closest || !event.relatedTarget.closest('[data-tip]')) tip.hidden = true;
});

function listResults(roles) {
  document.getElementById('board').classList.remove('viewing');
  document.getElementById('dash').innerHTML = '';
  document.getElementById('q').value = '';
  document.getElementById('results').innerHTML = `<section class="panel-box"><table class="table flat">
    <thead><tr><th>Role</th><th>Status</th><th>Applicants</th><th></th></tr></thead><tbody>
    ${roles.map((r) => `<tr><td>${r.id} · ${esc(r.title)}</td><td><span class="status s-${r.status.toLowerCase().replace(/ /g, '-')}">${r.status}</span></td>
      <td class="num">${engagementFor(r).applicants}</td><td class="right"><button type="button" class="btn-mini" data-show="${r.id}">Show</button></td></tr>`).join('')}
    </tbody></table></section>`;
}

document.getElementById('find').addEventListener('submit', (event) => {
  event.preventDefault();
  const text = document.getElementById('q').value.split('·')[0];
  const msg = document.getElementById('find-msg');
  const hits = search(text);
  msg.textContent = '';
  if (!hits.length) { msg.textContent = 'No posted role matches that. Only roles HR approved and sent appear here.'; return; }
  if (hits.length === 1) show(hits[0]); else listResults(hits);
});

document.getElementById('dash').addEventListener('click', (event) => {
  if (event.target.dataset.back) {
    history.pushState(null, '', 'hr-engage.html');
    listResults(sentRoles());
  }
});

window.addEventListener('popstate', (event) => {
  if (event.state && event.state.id) show(getRole(event.state.id), true);
  else listResults(sentRoles());
});

document.getElementById('results').addEventListener('click', (event) => {
  const id = event.target.dataset.show;
  if (id) show(getRole(id));
});

// Start: the dropdown offers every posted role; ?id= opens one directly.
const all = sentRoles();
document.getElementById('role-list').innerHTML = all.map((r) => `<option value="${r.id} · ${esc(r.title)}">`).join('');
const start = new URLSearchParams(location.search).get('id');
if (start && getRole(start)) show(getRole(start));
else if (all.length) listResults(all);
else document.getElementById('results').innerHTML = '<p class="muted-s">No role has been sent out yet. Approve one and send it from step 2.</p>';
