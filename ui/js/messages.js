// Mail: an Outlook-style mailbox shared by every signed-in user (HM, HR, and later employees).
// Folders in the navy sidebar, mail list in the middle, reading pane on the right.
// Demo only: kept in this browser (rs_msgs, see store.js). Nothing is emailed. Names are fictional.
// From Look inside: messages.html?to=<personId>&id=<roleId> opens a filled-in new message.

if (!user) window.location.replace('signin.html');

const params = new URLSearchParams(location.search);
const me = USERS.find((u) => u.name === user.name) || {};
const myEmail = me.email || '';
const roleId = params.get('id');

let folder = 'inbox';
let openThread = params.get('thread');
let composing = !!params.get('to');
let search = '';
// Extras for the message being written.
let extras = { roleCard: composing && roleId ? roleId : '', slots: [], showSlots: composing && !!roleId };

function esc(text) {
  return String(text).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
}

function initials(name) {
  return name.split(' ').map((w) => w[0]).join('').slice(0, 2);
}

// Anyone in the workspace: the demo users and employees.
// Department leads come from the HR dashboard data, when that file is loaded.
function leads() {
  return typeof DEPARTMENTS === 'undefined' ? [] : DEPARTMENTS.map((d) => d.lead);
}

function person(email) {
  const u = USERS.find((x) => x.email === email);
  if (u) return { name: u.name, email: u.email, sub: u.title };
  const l = leads().find((x) => x.email === email);
  if (l) return { name: l.name, email: l.email, sub: l.title };
  const p = PEOPLE.find((x) => x.email === email);
  return p ? { name: p.name, email: p.email, sub: p.team } : { name: email, email: email, sub: '' };
}

// Who can be written to. Employees appear only while they are open to internal moves;
// anyone who opted out is never listed (they can still write to others themselves).
function recipients() {
  const seen = new Set([myEmail]);
  const hidden = new Set(PEOPLE.filter((p) => !p.optIn).map((p) => p.email));
  return USERS.concat(leads()).concat(PEOPLE.filter((p) => p.optIn))
    .filter((u) => !hidden.has(u.email) && !seen.has(u.email) && seen.add(u.email))
    .map((u) => ({ email: u.email, name: u.name }));
}

// Threads in a folder, newest first. Inbox: anything sent to me. Sent: anything I sent.
function threadsIn(which) {
  const byId = {};
  loadMsgs().forEach((m) => {
    const mine = which === 'inbox' ? m.to === myEmail : m.from === myEmail;
    if (mine) (byId[m.thread] = byId[m.thread] || []).push(m);
  });
  return Object.values(byId).sort((a, b) => b[b.length - 1].at - a[a.length - 1].at);
}

// ---------- templates (only when writing from a role) ----------
const TEMPLATES = {
  intro: { label: 'Intro chat', subject: (r) => `${r.title} · internal opening`,
    body: (f, r) => `Hi ${f},\n\nI'm hiring a ${r.title} on my team, and you've said you're open to internal moves. I've attached the role so you can see what it involves.\n\nWould you be up for a 20-minute chat? I've suggested a few times below.` },
  interview: { label: 'Invite to interview', subject: (r) => `${r.title} · next step`,
    body: (f, r) => `Hi ${f},\n\nThanks for the chat. I'd like to invite you to a short interview for the ${r.title} role with me and one person from the team.\n\nPlease pick a time that works for you.` },
  followup: { label: 'Follow up', subject: (r) => `${r.title} · following up`,
    body: (f, r) => `Hi ${f},\n\nJust following up on my last message about the ${r.title} role. No pressure at all; let me know either way.` },
  decline: { label: 'Not this time', subject: (r) => `${r.title} · thank you`,
    body: (f, r) => `Hi ${f},\n\nThank you for your interest in the ${r.title} role. We've decided to go another way this time, but I'd be glad to keep you in mind for future openings.` }
};

function signature() {
  return `\n\nThanks,\n${user.name}${user.title ? '\n' + user.title : ''}`;
}

function draft(toEmail, key) {
  const role = roleId ? getRole(roleId) : null;
  const first = toEmail ? person(toEmail).name.split(' ')[0] : '';
  if (!role || !key) return { subject: '', body: (first ? `Hi ${first},\n\n` : '') + signature() };
  const t = TEMPLATES[key];
  return { subject: t.subject(role), body: t.body(first, role) + signature() };
}

// Next three working days, two slots each (workSlots is in store.js).
function slotOptions() {
  return workSlots(6);
}

// ---------- pieces inside a message ----------
function roleCardHtml(id) {
  const r = getRole(id);
  if (!r) return '';
  const core = coreItems(getItems(r));
  return `<div class="att-role">
      <span class="att-kind">Role</span>
      <b>${esc(r.title)}</b><span class="muted-s">${esc(r.owner)}'s team</span>
      <ul>${core.slice(0, 3).map((it) => `<li>${esc(it.label)}</li>`).join('')}${core.length > 3 ? `<li class="muted-s">+${core.length - 3} more</li>` : ''}</ul>
      <span class="muted-s">${esc((r.reqs || {}).experience || 'Experience not specified')}</span>
    </div>`;
}

// Suggested times in a message. The receiver picks one with a click; that sends the reply.
function slotsHtml(m, mine, otherName) {
  const slots = m.slots;
  if (!slots || !slots.length) return '';
  const other = esc(otherName.split(' ')[0]);
  if (m.chosen) {
    return `<div class="att-slots">
      <span class="att-kind">Time agreed</span>
      <div><span class="slot on">✓ ${esc(m.chosen)}</span></div>
      <span class="muted-s">${mine ? `${other} picked this time.` : 'You picked this time.'}</span>
    </div>`;
  }
  return `<div class="att-slots">
      <span class="att-kind">Suggested times</span>
      <div>${slots.map((s) => mine ? `<span class="slot">${esc(s)}</span>`
        : `<button type="button" class="slot pick" data-pick="${esc(s)}" data-at="${m.at}">${esc(s)}</button>`).join('')}</div>
      <span class="muted-s">${mine ? `Waiting for ${other} to pick one.` : 'Click a time to accept it. A reply is sent for you.'}</span>
    </div>`;
}

const ICON_ROLE = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="7" width="18" height="13" rx="2"/><path d="M9 7V5a2 2 0 0 1 2-2h2a2 2 0 0 1 2 2v2"/></svg>';
const ICON_CAL = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/></svg>';

function toolbar() {
  return `<div class="msg-tools">
      ${roleId && composing ? `<button type="button" class="tool ${extras.roleCard ? 'on' : ''}" data-tool="role">${ICON_ROLE} Role card</button>` : ''}
      <button type="button" class="tool ${extras.showSlots || extras.slots.length ? 'on' : ''}" data-tool="slots">${ICON_CAL} Suggest times${extras.slots.length ? ' · ' + extras.slots.length : ''}</button>
    </div>
    ${extras.showSlots ? `<div class="slot-pick">${slotOptions().map((s) => `<button type="button" class="slot ${extras.slots.includes(s) ? 'on' : ''}" data-slot="${esc(s)}">${esc(s)}</button>`).join('')}</div>` : ''}
    ${composing && extras.roleCard ? `<div class="msg-atts">${roleCardHtml(extras.roleCard)}</div>` : ''}`;
}

// ---------- sidebar + list ----------
function renderFolders() {
  document.querySelectorAll('[data-folder]').forEach((a) => a.classList.toggle('on', a.dataset.folder === folder && !composing));
  const n = unreadMail(myEmail);
  document.getElementById('count-inbox').innerHTML = n ? `<span class="badge inline">${n}</span>` : '';
  document.getElementById('folder-title').textContent = folder === 'inbox' ? 'Inbox' : 'Sent';
}

function renderList() {
  const q = search.toLowerCase();
  const list = threadsIn(folder).filter((t) => {
    const last = t[t.length - 1];
    const who = person(folder === 'inbox' ? last.from : last.to).name;
    return !q || who.toLowerCase().includes(q) || last.subject.toLowerCase().includes(q) || last.body.toLowerCase().includes(q);
  });
  document.getElementById('thread-list').innerHTML = list.map((t) => {
    const last = t[t.length - 1];
    const who = person(folder === 'inbox' ? last.from : last.to);
    const unread = folder === 'inbox' && t.some((m) => !m.read);
    const preview = last.body.split('\n').find((l) => l.trim() && !/^hi\b/i.test(l)) || '';
    return `<button type="button" class="msg-item ${openThread === last.thread && !composing ? 'on' : ''} ${unread ? 'unread' : ''}" data-thread="${last.thread}">
      <span class="mi-av">${initials(who.name)}</span>
      <span class="mi-body">
        <span class="mi-top"><b>${folder === 'sent' ? 'To: ' : ''}${esc(who.name)}</b><span class="msg-when">${last.when}</span></span>
        <span class="msg-subj">${esc(last.subject)}</span>
        <span class="mi-snip">${esc(preview)}</span>
      </span>
    </button>`;
  }).join('') || `<p class="muted-s msg-none">${q ? 'No mail matches.' : folder === 'inbox' ? 'Your inbox is empty.' : 'Nothing sent yet.'}</p>`;
}

// ---------- reading pane ----------
function composeView() {
  const toParam = params.get('to') || '';
  const toEmail = toParam.includes('@') ? toParam : (PEOPLE.find((p) => p.id === toParam) || {}).email || '';
  const d = params.get('subject')
    ? { subject: params.get('subject'), body: params.get('body') || '' }
    : draft(toEmail, toEmail && roleId ? 'intro' : '');
  return `<form id="compose" class="msg-form">
      <div class="msg-scroll">
        <div class="pane-head"><h2 class="cc-title">New message</h2><button type="button" class="btn-ghost small-ghost" data-act="discard">Discard</button></div>
        <div class="mail-field"><span>From</span><b>${esc(user.name)}</b><span class="muted-s">${esc(myEmail)}</span></div>
        <label class="mail-field"><span>To</span>
          <select id="m-to">
            ${toEmail ? '' : '<option value="">Choose a person</option>'}
            ${recipients().map((x) => `<option value="${esc(x.email)}" ${x.email === toEmail ? 'selected' : ''}>${esc(x.name)} · ${esc(x.email)}</option>`).join('')}
          </select>
        </label>
        <label class="mail-field"><span>Subject</span><input type="text" id="m-subject" maxlength="120" placeholder="Add a subject" value="${esc(d.subject)}"></label>
        ${roleId && toEmail ? `<div class="tpl-row"><span class="att-kind">Template</span>${Object.entries(TEMPLATES).map(([k, t]) => `<button type="button" class="tpl ${k === 'intro' ? 'on' : ''}" data-tpl="${k}">${t.label}</button>`).join('')}</div>` : ''}
        <textarea id="m-body" class="mail-body" rows="12" maxlength="2000" aria-label="Message">${esc(d.body)}</textarea>
        <div class="tools-slot">${toolbar()}</div>
      </div>
      <div class="msg-reply">
        <span class="form-msg err" id="m-err"></span>
        <button type="submit" class="btn-forge small">Send</button>
      </div>
    </form>`;
}

function threadView(id) {
  const t = loadMsgs().filter((m) => m.thread === id);
  if (!t.length) {
    return `<div class="msg-empty"><svg width="40" height="40" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 7l9 6 9-6"/></svg><p>Select a message to read it.</p></div>`;
  }
  const last = t[t.length - 1];
  const other = person(last.from === myEmail ? last.to : last.from);
  return `<div class="msg-scroll">
      <h2 class="mail-subject">${esc(t[0].subject)}</h2>
      ${t.map((m) => {
        const from = person(m.from);
        const mine = m.from === myEmail;
        return `<article class="mail-card ${mine ? 'me' : ''}">
          <div class="mail-head">
            <span class="ct-avatar">${initials(from.name)}</span>
            <div class="cc-who"><b>${esc(from.name)}</b><span>To: ${esc(person(m.to).name)}</span></div>
            <span class="msg-when">${m.when}</span>
          </div>
          <p>${esc(m.body).replace(/\n/g, '<br>')}</p>
          ${m.roleCard ? `<div class="msg-atts">${roleCardHtml(m.roleCard)}</div>` : ''}
          ${slotsHtml(m, mine, other.name)}
        </article>`;
      }).join('')}
    </div>
    <form id="reply" class="msg-form msg-reply reply-grid">
      <textarea id="r-body" rows="3" maxlength="2000" aria-label="Reply" placeholder="Reply to ${esc(other.name.split(' ')[0])}…"></textarea>
      <div class="tools-slot">${toolbar()}</div>
      <button type="submit" class="btn-forge small">Send</button>
    </form>`;
}

function markRead(id) {
  if (!id) return;
  const list = loadMsgs();
  let changed = false;
  list.forEach((m) => { if (m.thread === id && m.to === myEmail && !m.read) { m.read = true; changed = true; } });
  if (changed) saveMsgs(list);
}

function renderMain() {
  const main = document.getElementById('msg-main');
  if (composing) {
    main.innerHTML = composeView();
    return;
  }
  if (!openThread) {
    const first = threadsIn(folder)[0];
    if (first) openThread = first[0].thread;
  }
  markRead(openThread);
  main.innerHTML = threadView(openThread);
  const sc = main.querySelector('.msg-scroll');
  if (sc) sc.scrollTop = sc.scrollHeight;   // newest message in view
}

function renderTools() {
  const slot = document.querySelector('#msg-main .tools-slot');
  if (slot) slot.innerHTML = toolbar();
}

function render() {
  renderMain();
  renderFolders();
  renderList();
}

function resetExtras() {
  extras = { roleCard: '', slots: [], showSlots: false };
}

function send(to, subject, body, thread) {
  const list = loadMsgs();
  const id = thread || 't' + Date.now();
  list.push({ thread: id, from: myEmail, to: to, subject: subject, body: body, when: today(), at: Date.now(),
              read: false, roleCard: extras.roleCard, slots: extras.slots });
  saveMsgs(list);
  resetExtras();
  composing = false;
  if (!thread) folder = 'sent';
  openThread = id;
  history.replaceState(null, '', 'messages.html');
  render();
}

// ---------- events ----------
document.getElementById('mail-new').addEventListener('click', () => {
  composing = true;
  resetExtras();
  params.delete('to'); params.delete('subject'); params.delete('body');
  render();
});

document.getElementById('folders').addEventListener('click', (event) => {
  const a = event.target.closest('[data-folder]');
  if (!a) return;
  event.preventDefault();
  folder = a.dataset.folder;
  composing = false;
  openThread = null;
  resetExtras();
  params.delete('to'); params.delete('subject'); params.delete('body');
  render();
});

document.getElementById('thread-list').addEventListener('click', (event) => {
  const b = event.target.closest('[data-thread]');
  if (!b) return;
  openThread = b.dataset.thread;
  composing = false;
  resetExtras();
  params.delete('to'); params.delete('subject'); params.delete('body');
  render();
});

document.getElementById('m-search').addEventListener('input', (event) => {
  search = event.target.value;
  renderList();
});

document.getElementById('msg-main').addEventListener('click', (event) => {
  const t = event.target.closest('button');
  if (!t) return;
  if (t.dataset.act === 'discard') {
    composing = false;
    resetExtras();
    params.delete('to'); params.delete('subject'); params.delete('body');
    render();
  }
  if (t.dataset.tpl) {
    const d = draft(document.getElementById('m-to').value, t.dataset.tpl);
    document.getElementById('m-subject').value = d.subject;
    document.getElementById('m-body').value = d.body;
    document.querySelectorAll('.tpl').forEach((b) => b.classList.toggle('on', b === t));
    if (t.dataset.tpl === 'decline') { extras.slots = []; extras.showSlots = false; }
    if (t.dataset.tpl === 'interview') extras.showSlots = true;
    renderTools();
  }
  if (t.dataset.pick) {
    const list = loadMsgs();
    const m = list.find((x) => x.thread === openThread && String(x.at) === t.dataset.at);
    if (!m) return;
    m.chosen = t.dataset.pick;
    saveMsgs(list);
    resetExtras();
    send(m.from, m.subject, `${t.dataset.pick} works for me. See you then.\n\nThanks,\n${user.name.split(' ')[0]}`, openThread);
    return;
  }
  if (t.dataset.tool === 'role') {
    extras.roleCard = extras.roleCard ? '' : roleId;
    renderTools();
  }
  if (t.dataset.tool === 'slots') {
    extras.showSlots = !extras.showSlots;
    renderTools();
  }
  if (t.dataset.slot) {
    const s = t.dataset.slot;
    extras.slots = extras.slots.includes(s) ? extras.slots.filter((x) => x !== s) : extras.slots.concat(s).slice(0, 4);
    renderTools();
  }
});

document.getElementById('msg-main').addEventListener('submit', (event) => {
  event.preventDefault();
  if (event.target.id === 'compose') {
    const to = document.getElementById('m-to').value;
    const subject = document.getElementById('m-subject').value.trim();
    const body = document.getElementById('m-body').value.trim();
    if (!to || !subject || !body) {
      document.getElementById('m-err').textContent = 'Choose a person, and add a subject and a message.';
      return;
    }
    send(to, subject, body, null);
  }
  if (event.target.id === 'reply') {
    const body = document.getElementById('r-body').value.trim();
    if (!body) return;
    const t = loadMsgs().filter((m) => m.thread === openThread);
    const last = t[t.length - 1];
    send(last.from === myEmail ? last.to : last.from, t[0].subject, body, openThread);
  }
});

// Sidebar home link for each kind of user.
if (user.role === 'HR') {
  const home = document.getElementById('side-home');
  home.href = 'hr.html';
  home.textContent = '← My reviews';
}
if (user.role === 'EMP') {
  const home = document.getElementById('side-home');
  home.href = 'employee.html';
  home.textContent = '← Home';
}
if (composing && roleId) extras.slots = slotOptions().slice(0, 3);
render();
