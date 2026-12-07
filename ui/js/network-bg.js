// Animated background for the front page and sign-in: people as dots, recognition moments
// pulsing and travelling between them; lines reach toward the cursor. Pauses when off screen,
// draws one still frame for people who turn motion off.
function startNetwork(canvas, opts) {
  if (!canvas) return;
  const o = Object.assign({ accent: '#FF6B4A', density: 11000, area: canvas.parentElement }, opts || {});
  const ctx = canvas.getContext('2d');
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const n = parseInt(o.accent.slice(1), 16), A = [(n >> 16) & 255, (n >> 8) & 255, n & 255];
  const rgba = (a) => `rgba(${A[0]},${A[1]},${A[2]},${a})`;
  const rand = (a, b) => a + Math.random() * (b - a);
  const arc = (x, y, r) => { ctx.beginPath(); ctx.arc(x, y, Math.max(0, r || 0), 0, 7); };
  let dpr = 1, w = 0, h = 0, nodes = [], pulses = [], packets = [], next = 0, mouse = { x: -1e4, y: -1e4 }, visible = true;

  function size() {
    dpr = Math.min(2, devicePixelRatio || 1);
    w = canvas.width = Math.round(canvas.offsetWidth * dpr);
    h = canvas.height = Math.round(canvas.offsetHeight * dpr);
    const count = Math.min(150, Math.round(w * h / (o.density * dpr * dpr)));
    nodes = Array.from({ length: count }, () => ({ x: rand(0, w), y: rand(0, h), vx: rand(-.25, .25) * dpr, vy: rand(-.25, .25) * dpr }));
    pulses = []; packets = [];
  }

  function draw(t) {
    ctx.clearRect(0, 0, w, h);
    const max = 140 * dpr;
    nodes.forEach((p) => { p.x += p.vx; p.y += p.vy; if (p.x < 0 || p.x > w) p.vx *= -1; if (p.y < 0 || p.y > h) p.vy *= -1; });
    ctx.lineWidth = dpr;
    for (let i = 0; i < nodes.length; i++) for (let j = i + 1; j < nodes.length; j++) {
      const d = Math.hypot(nodes[i].x - nodes[j].x, nodes[i].y - nodes[j].y);
      if (d < max) { ctx.strokeStyle = `rgba(255,255,255,${(1 - d / max) * .16})`; ctx.beginPath(); ctx.moveTo(nodes[i].x, nodes[i].y); ctx.lineTo(nodes[j].x, nodes[j].y); ctx.stroke(); }
    }
    nodes.forEach((p) => {
      const d = Math.hypot(p.x - mouse.x, p.y - mouse.y);
      if (d < 180 * dpr) { ctx.strokeStyle = rgba((1 - d / (180 * dpr)) * .6); ctx.beginPath(); ctx.moveTo(p.x, p.y); ctx.lineTo(mouse.x, mouse.y); ctx.stroke(); }
      ctx.fillStyle = 'rgba(255,255,255,.7)'; arc(p.x, p.y, 1.4 * dpr); ctx.fill();
    });
    if (t > next && nodes.length > 1) {
      const a = nodes[Math.floor(rand(0, nodes.length))]; let b = null, bd = 1e9;
      nodes.forEach((q) => { const d = Math.hypot(q.x - a.x, q.y - a.y); if (q !== a && d < bd) { bd = d; b = q; } });
      pulses.push({ p: a, r: 0 }); if (b) packets.push({ a, b, s: 0 });
      next = t + rand(220, 520);
    }
    pulses = pulses.filter((u) => u.r < 1);
    pulses.forEach((u) => {
      u.r += .012; ctx.strokeStyle = rgba((1 - u.r) * .9); ctx.lineWidth = 1.5 * dpr; arc(u.p.x, u.p.y, u.r * 34 * dpr); ctx.stroke();
      ctx.fillStyle = rgba(1 - u.r); arc(u.p.x, u.p.y, 2.6 * dpr); ctx.fill();
    });
    packets = packets.filter((k) => k.s < 1);
    packets.forEach((k) => {
      k.s += .02; const x = k.a.x + (k.b.x - k.a.x) * k.s, y = k.a.y + (k.b.y - k.a.y) * k.s;
      ctx.fillStyle = rgba(.25); arc(x, y, 6 * dpr); ctx.fill();
      ctx.fillStyle = rgba(1); arc(x, y, 2 * dpr); ctx.fill();
    });
    ctx.lineWidth = dpr;
  }

  const area = o.area || canvas;
  area.addEventListener('pointermove', (e) => { const r = canvas.getBoundingClientRect(); mouse = { x: (e.clientX - r.left) * dpr, y: (e.clientY - r.top) * dpr }; });
  area.addEventListener('pointerleave', () => { mouse = { x: -1e4, y: -1e4 }; });
  size(); addEventListener('resize', size);
  if ('IntersectionObserver' in window) new IntersectionObserver(([e]) => { visible = e.isIntersecting; }).observe(canvas);
  const safe = (t) => { try { draw(t); } catch (e) { console.error('network background', e); } };
  if (reduce) { safe(0); return; }
  const loop = (t) => { if (visible) safe(t); requestAnimationFrame(loop); };
  requestAnimationFrame(loop);
}
