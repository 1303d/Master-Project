// HR workforce dashboard: who left (resigned / laid off), attrition rate, the monthly trend,
// what is open, and alerts HR can act on by mailing the department lead.
// Sample data: workforce-data.js, plus Rolesmith's own open roles from store.js.
requireRole('HR');

const COLORS = { resigned: '#257de0', laidOff: '#f47230' };   // validated pair (light surface)
const PERIODS = { 1: '30 days', 3: '90 days', 12: '12 months' };
let period = 3;          // months
let dept = 'all';
let tableView = false;
let showDismissed = false;

function esc(text) {
  return String(text).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
}

// ---------- numbers ----------
function depts() {
  return dept === 'all' ? DEPARTMENTS : DEPARTMENTS.filter((d) => d.dept === dept);
}

// Sum of [resigned, laid off] over `n` months ending `offset` months ago.
function left(d, n, offset) {
  const slice = d.months.slice(12 - n - offset, 12 - offset);
  return slice.reduce((s, m) => [s[0] + m[0], s[1] + m[1]], [0, 0]);
}

function totals(n, offset) {
  return depts().reduce((s, d) => {
    const l = left(d, n, offset);
    return { resigned: s.resigned + l[0], laidOff: s.laidOff + l[1] };
  }, { resigned: 0, laidOff: 0 });
}

function headcount() {
  return depts().reduce((s, d) => s + d.headcount, 0);
}

// "7 Dec" -> days ago (this year, or last year if that date is still ahead).
function daysSince(text) {
  if (!text) return 0;
  const d = new Date(text + ' ' + new Date().getFullYear());
  if (isNaN(d)) return 0;
  if (d > new Date()) d.setFullYear(d.getFullYear() - 1);
  return Math.max(0, Math.floor((Date.now() - d) / 86400000));
}

// Open roles: the sample list plus Rolesmith's own roles that are with HR or posted.
function openRoles() {
  const own = loadRoles()
    .filter((r) => ['With HR', 'Approved', 'Posted internally', 'Posted'].includes(r.status) && (r.dept || OWNER_DEPT[r.owner]))
    .map((r) => ({ title: r.title, dept: r.dept || OWNER_DEPT[r.owner], days: daysSince(r.sent), status: r.status, id: r.id }));
  // A role tracked in Rolesmith replaces the same role in the sample HRIS list.
  const sample = OPEN_ROLES.filter((o) => !own.some((r) => r.title === o.title && r.dept === o.dept));
  return sample.map((r) => ({ ...r, status: 'Posted' })).concat(own)
    .filter((r) => dept === 'all' || r.dept === dept);
}

// ---------- alerts (remembered in this browser: mailed / dismissed) ----------
function alertState() {
  return JSON.parse(localStorage.getItem('rs_alerts') || '{}');
}

function setAlertState(key, value) {
  const s = alertState();
  s[key] = value;
  localStorage.setItem('rs_alerts', JSON.stringify(s));
}

function sign() {
  return `\n\nThanks,\n${user.name}${user.title ? '\n' + user.title : ''}`;
}

function alerts() {
  const out = [];
  openRoles().filter((r) => r.days > LONG_OPEN_DAYS).sort((a, b) => b.days - a.days).forEach((r) => {
    const lead = leadFor(r.dept);
    out.push({ key: 'open:' + r.dept + ':' + r.title, level: 'serious', label: 'Overdue', lead: lead,
      title: `${r.title} open for ${r.days} days`, detail: `${r.dept} · ${lead.name}`,
      subject: `${r.title} · still open after ${r.days} days`,
      body: `Hi ${lead.name.split(' ')[0]},\n\nThe ${r.title} role in ${r.dept} has been open for ${r.days} days. Rolesmith shows people inside who are open to internal moves, so it may be worth a look before we widen the search.\n\nCan we find 15 minutes this week to plan the next step?` + sign() });
  });
  depts().forEach((d) => {
    const l = left(d, 3, 0);
    const n = l[0] + l[1];
    const open = openRoles().filter((r) => r.dept === d.dept).length;
    if (n >= 5 && open <= 1) {
      out.push({ key: 'backfill:' + d.dept, level: 'warning', label: 'Backfill', lead: d.lead,
        title: `${n} people left in 90 days, ${open ? 'only 1 role' : 'no role'} open`, detail: `${d.dept} · ${d.lead.name}`,
        subject: `${d.dept} · backfilling after recent departures`,
        body: `Hi ${d.lead.name.split(' ')[0]},\n\n${n} people have left ${d.dept} in the last 90 days and ${open ? 'only one role is open' : 'there is no open role yet'}. Shall we open more? I can help with the requirements and check who inside could step in.` + sign() });
    }
  });
  return out;
}

const ICON = {
  serious: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4"><circle cx="12" cy="12" r="9"/><path d="M12 7v6M12 16.5v.5"/></svg>',
  warning: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4"><path d="M12 3l10 18H2z"/><path d="M12 10v5M12 18v.5"/></svg>',
  up: '<svg width="10" height="10" viewBox="0 0 10 10"><path d="M5 1l4 6H1z" fill="currentColor"/></svg>',
  down: '<svg width="10" height="10" viewBox="0 0 10 10"><path d="M5 9L1 3h8z" fill="currentColor"/></svg>'
};

// ---------- pieces ----------
function filters() {
  return `<div class="wf-filters">
      <div class="wf-seg-ctl" role="group" aria-label="Period">
        ${Object.entries(PERIODS).map(([k, v]) => `<button type="button" class="${Number(k) === period ? 'on' : ''}" data-period="${k}">${v}</button>`).join('')}
      </div>
      <select id="wf-dept" class="wf-select" aria-label="Department">
        <option value="all">All departments</option>
        ${DEPARTMENTS.map((d) => `<option ${d.dept === dept ? 'selected' : ''}>${esc(d.dept)}</option>`).join('')}
      </select>
      <span class="sample-chip">Sample data</span>
    </div>`;
}

// Change vs the previous period of the same length. More people leaving is bad (red arrow).
function delta(now, before, unit) {
  if (period === 12) return '<span>last 12 months</span>';
  const diff = Math.round((now - before) * 10) / 10;
  if (!diff) return `<span>same as previous ${PERIODS[period]}</span>`;
  const cls = diff > 0 ? 'bad' : 'good';
  return `<span class="wf-delta"><i class="${cls}">${diff > 0 ? ICON.up : ICON.down}</i>${Math.abs(diff)}${unit} vs previous ${PERIODS[period]}</span>`;
}

function tiles() {
  const now = totals(period, 0);
  const before = period === 12 ? now : totals(period, period);
  const hc = headcount();
  const rate = ((now.resigned + now.laidOff) / hc) * 100;
  const ratePrev = ((before.resigned + before.laidOff) / hc) * 100;
  const roles = openRoles();
  const long = roles.filter((r) => r.days > LONG_OPEN_DAYS).length;
  return `<div class="stats wf-tiles">
      <div class="stat"><span class="stat-k">Resigned</span><b>${now.resigned}</b>${delta(now.resigned, before.resigned, '')}</div>
      <div class="stat"><span class="stat-k">Laid off</span><b>${now.laidOff}</b>${delta(now.laidOff, before.laidOff, '')}</div>
      <div class="stat"><span class="stat-k">Attrition rate</span><b>${rate.toFixed(1)}%</b>${delta(rate, ratePrev, ' pts')}</div>
      <div class="stat"><span class="stat-k">Open roles</span><b>${roles.length}</b><span>${long} open over ${LONG_OPEN_DAYS} days</span></div>
    </div>`;
}

function alertBlock() {
  const st = alertState();
  const all = alerts();
  const dismissed = all.filter((a) => st[a.key] && st[a.key].dismissed);
  const list = all.filter((a) => showDismissed || !(st[a.key] && st[a.key].dismissed));
  return `<section class="panel-box">
      <div class="wf-head"><h2 class="cc-title">Needs attention <span class="wf-count">${all.length - dismissed.length}</span></h2>
        ${dismissed.length ? `<button type="button" class="link-quiet" data-act="toggle-dismissed">${showDismissed ? 'Hide' : 'Show'} dismissed (${dismissed.length})</button>` : ''}</div>
      ${list.map((a) => {
        const s = st[a.key] || {};
        const href = `messages.html?to=${encodeURIComponent(a.lead.email)}&subject=${encodeURIComponent(a.subject)}&body=${encodeURIComponent(a.body)}`;
        return `<div class="wf-alert ${a.level} ${s.dismissed ? 'dim' : ''}">
          <span class="wf-ico">${ICON[a.level]}</span>
          <div class="wf-alert-text"><b>${esc(a.title)}</b><span>${esc(a.detail)}</span></div>
          <span class="wf-level">${a.label}</span>
          ${s.mailed ? `<span class="wf-done">✓ Mailed ${s.mailed}</span>` : '<span></span>'}
          <a class="btn-mini" href="${href}" data-mail="${esc(a.key)}">${s.mailed ? 'Mail again' : 'Mail ' + esc(a.lead.name.split(' ')[0])}</a>
          <button type="button" class="wf-x" data-dismiss="${esc(a.key)}" title="${s.dismissed ? 'Restore' : 'Dismiss'}" aria-label="${s.dismissed ? 'Restore' : 'Dismiss'}">${s.dismissed ? '↺' : '×'}</button>
        </div>`;
      }).join('') || '<p class="muted-s">Nothing needs attention right now.</p>'}
    </section>`;
}

// Stacked columns per month (one axis: people). The selected period is solid, the rest faded.
function trendChart() {
  const series = WF_MONTHS.map((m, i) => depts().reduce((s, d) => [s[0] + d.months[i][0], s[1] + d.months[i][1]], [0, 0]));
  const max = Math.max(...series.map((s) => s[0] + s[1]), 1);
  const H = 140;
  return `<section class="panel-box">
      <div class="wf-head"><h2 class="cc-title">People who left, by month</h2>
        <div class="wf-legend"><span><i style="background:${COLORS.resigned}"></i>Resigned</span><span><i style="background:${COLORS.laidOff}"></i>Laid off</span></div></div>
      <div class="wf-cols">
        ${series.map((s, i) => {
          const inPeriod = i >= 12 - period;
          const total = s[0] + s[1];
          return `<div class="wf-col ${inPeriod ? '' : 'faded'}" data-tip="${WF_MONTHS[i]} · Resigned ${s[0]} · Laid off ${s[1]}">
            <div class="wf-col-area" style="height:${H}px">
              <span class="wf-col-val">${total || ''}</span>
              <div class="wf-col-stack" style="height:${(total / max) * (H - 20)}px">
                ${s[1] ? `<span style="flex:${s[1]};background:${COLORS.laidOff}"></span>` : ''}
                ${s[0] ? `<span style="flex:${s[0]};background:${COLORS.resigned}"></span>` : ''}
              </div>
            </div>
            <span class="wf-col-m">${WF_MONTHS[i]}</span>
          </div>`;
        }).join('')}
      </div>
    </section>`;
}

// Per department over the selected period: stacked bars + attrition rate.
function deptChart() {
  const rows = depts().map((d) => {
    const l = left(d, period, 0);
    return { dept: d.dept, resigned: l[0], laidOff: l[1], total: l[0] + l[1], hc: d.headcount };
  }).sort((a, b) => b.total / b.hc - a.total / a.hc);
  const max = Math.max(...rows.map((r) => r.total), 1);
  const body = tableView
    ? `<table class="table flat wf-table"><thead><tr><th>Department</th><th>Resigned</th><th>Laid off</th><th>Headcount</th><th>Rate</th></tr></thead>
        <tbody>${rows.map((r) => `<tr><td>${esc(r.dept)}</td><td>${r.resigned}</td><td>${r.laidOff}</td><td>${r.hc}</td><td><b>${((r.total / r.hc) * 100).toFixed(1)}%</b></td></tr>`).join('')}</tbody></table>`
    : `<div class="wf-bars">
        <div class="wf-row wf-row-head"><span>Department</span><span></span><span>Left</span><span>Rate</span></div>
        ${rows.map((r) => `
        <div class="wf-row">
          <span class="wf-dept">${esc(r.dept)}</span>
          <div class="wf-track">
            <span class="wf-stack" style="width:${(r.total / max) * 100}%">
              ${r.resigned ? `<span class="wf-seg" style="flex:${r.resigned};background:${COLORS.resigned}" data-tip="${esc(r.dept)} · Resigned ${r.resigned}"></span>` : ''}
              ${r.laidOff ? `<span class="wf-seg" style="flex:${r.laidOff};background:${COLORS.laidOff}" data-tip="${esc(r.dept)} · Laid off ${r.laidOff}"></span>` : ''}
            </span>
          </div>
          <span class="wf-num">${r.total}</span>
          <span class="wf-num wf-rate">${((r.total / r.hc) * 100).toFixed(1)}%</span>
        </div>`).join('')}
      </div>`;
  return `<section class="panel-box">
      <div class="wf-head"><h2 class="cc-title">By department</h2>
        <div class="wf-head-r">${tableView ? '' : `<span class="wf-legend"><span><i style="background:${COLORS.resigned}"></i>Resigned</span><span><i style="background:${COLORS.laidOff}"></i>Laid off</span></span>`}
        <button type="button" class="btn-mini" data-act="toggle-view">${tableView ? 'Chart' : 'Table'}</button></div></div>
      <p class="muted-s wf-note">People who left and attrition rate · sorted by rate · last ${PERIODS[period]}</p>
      ${body}
    </section>`;
}

function openRolesBlock() {
  const rows = openRoles().sort((a, b) => b.days - a.days);
  const max = Math.max(...rows.map((r) => r.days), 1);
  return `<section class="panel-box">
      <h2 class="cc-title">Open roles</h2>
      <table class="table flat wf-open">
        <thead><tr><th>Role</th><th>Department</th><th>Lead</th><th>Days open</th><th></th></tr></thead>
        <tbody>${rows.map((r) => {
          const lead = leadFor(r.dept);
          const long = r.days > LONG_OPEN_DAYS;
          return `<tr>
            <td><b>${esc(r.title)}</b>${r.id ? `<span class="wf-lead">${esc(r.status)} in Rolesmith</span>` : ''}</td>
            <td>${esc(r.dept)}</td><td>${esc(lead.name)}</td>
            <td><div class="wf-days"><span class="wf-meter"><i style="width:${Math.max(r.days / max * 100, 4)}%" class="${long ? 'long' : ''}"></i></span><b>${r.days ? r.days + ' days' : 'Today'}</b></div></td>
            <td class="right"><a class="btn-mini" href="messages.html?to=${encodeURIComponent(lead.email)}&subject=${encodeURIComponent(r.title + ' · checking in')}&body=${encodeURIComponent(`Hi ${lead.name.split(' ')[0]},\n\nChecking in on the ${r.title} role. Anything I can help with?` + sign())}">Mail</a></td>
          </tr>`;
        }).join('') || '<tr><td colspan="5" class="muted-s">No open roles.</td></tr>'}</tbody>
      </table>
    </section>`;
}

function render() {
  document.getElementById('dash').innerHTML = filters() + tiles() + alertBlock() + trendChart() +
    (dept === 'all' ? deptChart() : '') + openRolesBlock();
}

// ---------- hover tooltip ----------
const tip = document.createElement('div');
tip.className = 'wf-tip';
tip.hidden = true;
document.body.appendChild(tip);

const dash = document.getElementById('dash');
dash.addEventListener('mousemove', (event) => {
  const el = event.target.closest('[data-tip]');
  if (!el) { tip.hidden = true; return; }
  tip.textContent = el.dataset.tip;
  tip.hidden = false;
  tip.style.left = event.pageX + 12 + 'px';
  tip.style.top = event.pageY - 34 + 'px';
});
dash.addEventListener('mouseleave', () => { tip.hidden = true; });

dash.addEventListener('click', (event) => {
  const t = event.target.closest('button, a');
  if (!t) return;
  if (t.dataset.period) { period = Number(t.dataset.period); render(); }
  if (t.dataset.act === 'toggle-view') { tableView = !tableView; render(); }
  if (t.dataset.act === 'toggle-dismissed') { showDismissed = !showDismissed; render(); }
  if (t.dataset.dismiss) {
    const s = alertState()[t.dataset.dismiss] || {};
    setAlertState(t.dataset.dismiss, { ...s, dismissed: !s.dismissed });
    render();
  }
  if (t.dataset.mail) {
    const s = alertState()[t.dataset.mail] || {};
    setAlertState(t.dataset.mail, { ...s, mailed: today() });   // then the link opens the mail
  }
});

dash.addEventListener('change', (event) => {
  if (event.target.id === 'wf-dept') { dept = event.target.value; render(); }
});

render();
