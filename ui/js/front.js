// Front page motion. Runs after app.js (which fills the news and handles the Create box).
(function () {
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;

  // Second news row: same cards, moving the other way.
  const one = document.getElementById('news-track'), two = document.getElementById('news-track-2');
  if (one && two) two.innerHTML = one.innerHTML;

  // Headline: words un-blur one by one, then the rest rises in.
  const h1 = document.getElementById('headline');
  const wrapWords = (node) => [...node.childNodes].forEach((n) => {
    if (n.nodeType === 3) {
      const f = document.createDocumentFragment();
      n.textContent.split(/(\s+)/).forEach((t) => {
        if (!t) return;
        if (/^\s+$/.test(t)) { f.append(t); return; }
        const s = document.createElement('span'); s.className = 'f-w'; s.textContent = t; f.append(s);
      });
      n.replaceWith(f);
    } else wrapWords(n);
  });
  wrapWords(h1);
  h1.querySelectorAll('.f-w').forEach((w, i) => { w.style.transitionDelay = (reduce ? 0 : 150 + i * 90) + 'ms'; });
  requestAnimationFrame(() => setTimeout(() => {
    h1.classList.add('on');
    document.querySelectorAll('.f-seq').forEach((e) => setTimeout(() => e.classList.add('on'), reduce ? 0 : +e.dataset.d));
  }, 60));

  // Scroll: glass nav, hero drifts and fades, Strike · Shape · Send lights up word by word.
  const nav = document.getElementById('nav'), heroIn = document.getElementById('hero-in');
  const steps = document.getElementById('steps'), words = [...document.querySelectorAll('#step-words span')];
  const bar = document.getElementById('step-bar'), count = document.getElementById('step-count');
  const onScroll = () => {
    const y = scrollY;
    nav.classList.toggle('scrolled', y > 24);
    if (!reduce) { heroIn.style.transform = `translateY(${y * .25}px)`; heroIn.style.opacity = Math.max(0, 1 - y / (innerHeight * .7)); }
    const p = Math.min(1, Math.max(0, (y - steps.offsetTop) / (steps.offsetHeight - innerHeight)));
    const idx = Math.min(2, Math.floor(p * 3));
    words.forEach((w, i) => { w.classList.toggle('lit', i < idx); w.classList.toggle('now', i === idx && p > 0); });
    bar.style.width = (p * 100) + '%';
    count.textContent = `0${idx + 1} / 03`;
  };
  addEventListener('scroll', onScroll, { passive: true });
  onScroll();

  // Reveal on scroll.
  const els = document.querySelectorAll('.f-reveal');
  if (reduce || !('IntersectionObserver' in window)) els.forEach((e) => e.classList.add('in'));
  else {
    const io = new IntersectionObserver((list) => list.forEach((x) => { if (x.isIntersecting) { x.target.classList.add('in'); io.unobserve(x.target); } }), { threshold: .2 });
    els.forEach((e, i) => { e.style.transitionDelay = (i % 2) * 120 + 'ms'; io.observe(e); });
  }

  // Cursor spotlight + animated network behind the hero.
  const hero = document.getElementById('hero');
  hero.addEventListener('pointermove', (e) => {
    const r = hero.getBoundingClientRect();
    hero.style.setProperty('--mx', (e.clientX - r.left) + 'px');
    hero.style.setProperty('--my', (e.clientY - r.top) + 'px');
  });
  startNetwork(document.getElementById('bg-net'), { area: hero });

  // Closing Create button: back to the top and into the title box (or HR's link).
  document.getElementById('end-cta').addEventListener('click', (e) => {
    e.preventDefault();
    scrollTo({ top: 0, behavior: reduce ? 'auto' : 'smooth' });
    const input = document.getElementById('job-title');
    setTimeout(() => { if (!document.getElementById('start-form').hidden) input.focus(); }, reduce ? 0 : 700);
  });
})();
