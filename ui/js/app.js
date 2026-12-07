const signedIn = JSON.parse(localStorage.getItem('rs_user'));
// Employees do not use the front page (it is for starting roles): their home is the feed.
if (signedIn && signedIn.role === 'EMP') window.location.replace('employee.html');

const form = document.getElementById('start-form');
const input = document.getElementById('job-title');
const msg = document.getElementById('form-msg');

function show(text, type) {
  msg.textContent = text;
  msg.className = 'form-msg ' + type;
}

form.addEventListener('submit', (event) => {
  event.preventDefault();
  const title = input.value.trim();

  if (title === '') {
    show('Type a job title to start.', 'err');
    return;
  }

  if (!/^[A-Za-z][A-Za-z .&\/-]*$/.test(title)) {
    show('Letters only here. Add details like "7+ years" on the next page.', 'err');
    return;
  }

  if (signedIn && signedIn.role !== 'HM') {
    show('Roles are started by hiring managers.', 'err');
    return;
  }

  localStorage.setItem('rs_title', title);
  window.location.href = signedIn ? 'hm.html' : 'signin.html';
});
const track = document.getElementById('news-track');
const chip = document.getElementById('news-chip');

function newsCard(item) {
  return `<a class="newscard" href="${item.url}" target="_blank" rel="noopener">
    <span class="tag">${item.tag}</span>
    <b>${item.title}</b>
    <span class="src">${item.note}</span>
  </a>`;
}

const cards = NEWS.map(newsCard).join('');
const set = cards + cards;
track.innerHTML = set + set;
chip.textContent =  NEWS_SNAPSHOT_AT;
// HR does not start roles here: the title box becomes a link to what is waiting for HR.
if (signedIn && signedIn.role === 'HR') {
  const saved = localStorage.getItem('rs_roles');
  const roles = saved ? JSON.parse(saved) : (typeof SAMPLE_ROLES !== 'undefined' ? SAMPLE_ROLES : []);
  const waiting = roles.filter((r) => r.status === 'With HR' || r.status === 'Approved').length;
  form.hidden = true;
  const cta = document.getElementById('hr-cta');
  cta.hidden = false;
  cta.href = 'hr.html';
  cta.innerHTML = waiting
    ? `<b>${waiting}</b> work to do <span>Review →</span>`
    : 'No work to do right now <span>My reviews →</span>';
}

