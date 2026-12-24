/* Kiểu «Hoạt hình 2D giải thích» (thử nghiệm): tranh hoạt hình phẳng kiểu video lịch sử giải thích trên YouTube —
   trời chuyển màu, núi hai mặt sáng / tối, viền đen gọn, màu phẳng có bóng nhẹ, người hoạt hình đầu to mặt đơn giản,
   dấu ngày tháng đậm ở góc, cảnh gần như đứng yên với khói / lính đi / tên bay và máy quay lia, zoom chậm.
   Mọi hình do code này vẽ (canvas 2D), không dùng hình của kênh khác và không gọi mô hình vẽ ảnh. Khung 1920 x 1080.
   Chữ: Anton (SIL OFL 1.1, assets/fonts/anton.ttf). */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.flatDraw = factory();
})(typeof window !== 'undefined' ? window : globalThis, function () {
  'use strict';
  const W = 1920, H = 1080, OUT = '#1d1a18';
  const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
  const lerp = (a, b, t) => a + (b - a) * t;
  const ease = t => { t = clamp(t, 0, 1); return t * t * (3 - 2 * t); };
  function rng(seed) { let s = (seed >>> 0) || 1; return () => { s ^= s << 13; s ^= s >>> 17; s ^= s << 5; return ((s >>> 0) % 100000) / 100000; }; }
  const hex = h => { const m = /^rgb\((\d+),(\d+),(\d+)\)$/.exec(String(h).replace(/\s/g, '')); return m ? [+m[1], +m[2], +m[3]] : [parseInt(h.slice(1, 3), 16), parseInt(h.slice(3, 5), 16), parseInt(h.slice(5, 7), 16)]; };
  const shade = (h, k) => { const c = hex(h); return 'rgb(' + c.map(v => Math.round(k < 0 ? v * (1 + k) : v + (255 - v) * k)).join(',') + ')'; };
  const SKY = {
    dawn: ['#f3a86b', '#f7d39a', '#fbe8c4'], day: ['#8fc6e8', '#bfe0f0', '#e7f3f5'], dusk: ['#5a4a7a', '#d9786a', '#f4b47c'],
    night: ['#0d1630', '#1d2b52', '#36456e'], winter: ['#9fb6c9', '#cdd9e0', '#eef2f2']
  };
  function poly(c, pts, fill, line = 4) { c.beginPath(); c.moveTo(pts[0][0], pts[0][1]); for (const p of pts.slice(1)) c.lineTo(p[0], p[1]); c.closePath(); if (fill) { c.fillStyle = fill; c.fill(); } if (line) { c.lineWidth = line; c.strokeStyle = OUT; c.lineJoin = 'round'; c.stroke(); } }
  function sky(c, kind, t) {
    const s = SKY[kind] || SKY.day, g = c.createLinearGradient(0, 0, 0, H * .7);
    g.addColorStop(0, s[0]); g.addColorStop(.55, s[1]); g.addColorStop(1, s[2]); c.fillStyle = g; c.fillRect(-200, -200, W + 400, H + 400);
    if (kind === 'night') { const R = rng(9); c.fillStyle = '#fff'; for (let i = 0; i < 140; i++) { const x = R() * W, y = R() * H * .55, r = R() * 2.2 + .6, tw = .5 + .5 * Math.sin(t * 2 + i); c.globalAlpha = .4 + .6 * tw; c.beginPath(); c.arc(x, y, r, 0, 7); c.fill(); } c.globalAlpha = 1; c.fillStyle = '#f4f0d8'; c.beginPath(); c.arc(1560, 170, 60, 0, 7); c.fill(); }
    if (kind === 'dawn' || kind === 'dusk') { c.fillStyle = kind === 'dawn' ? '#ffe9a8' : '#ffd08a'; c.beginPath(); c.arc(1450, H * .52, 70, 0, 7); c.fill(); }
  }
  function cloud(c, x, y, s, col = '#fff8ee') {
    c.save(); c.translate(x, y); c.scale(s, s);
    c.fillStyle = shade(col, -.12); c.beginPath(); c.ellipse(0, 18, 130, 26, 0, 0, 7); c.fill();
    c.fillStyle = col; for (const [dx, dy, r] of [[-70, 0, 38], [-20, -22, 52], [40, -10, 44], [90, 6, 30]]) { c.beginPath(); c.arc(dx, dy, r, 0, 7); c.fill(); }
    c.fillRect(-100, 0, 190, 24); c.restore();
  }
  // Núi: mặt trái sáng, mặt phải tối, chóp tuyết tùy chọn.
  function mountain(c, x, y, w, h, col, snow) {
    const top = [x + w * .48, y - h];
    poly(c, [[x, y], top, [x + w, y]], col, 0);
    poly(c, [top, [x + w, y], [x + w * .56, y]], shade(col, -.22), 0);
    if (snow) { const k = .3; poly(c, [top, [lerp(top[0], x, k), lerp(top[1], y, k)], [lerp(top[0], x, k) + w * .06, lerp(top[1], y, k) - h * .04], [top[0], lerp(top[1], y, k * .85)], [lerp(top[0], x + w, k) - w * .03, lerp(top[1], y, k) + h * .02], [lerp(top[0], x + w, k), lerp(top[1], y, k)]], '#f6f8fa', 0); }
    c.lineWidth = 4; c.strokeStyle = OUT; c.lineJoin = 'round'; c.beginPath(); c.moveTo(x, y); c.lineTo(top[0], top[1]); c.lineTo(x + w, y); c.stroke();
  }
  function ground(c, y, col) { c.fillStyle = col; c.fillRect(-200, y, W + 400, H - y + 200); c.fillStyle = shade(col, -.08); const R = rng(4); for (let i = 0; i < 26; i++) { c.beginPath(); c.ellipse(R() * W, y + 30 + R() * (H - y), 40 + R() * 80, 6 + R() * 6, 0, 0, 7); c.fill(); } c.lineWidth = 4; c.strokeStyle = OUT; c.beginPath(); c.moveTo(-200, y); c.lineTo(W + 200, y); c.stroke(); }

  // ---------- Người hoạt hình ----------
  // o: { x, y (chân), s, side ('mac' | 'per' | 'guide'), walk (pha), shield, spear, raise (giơ khiên), look (-1|1), torch }
  const KIT = {
    mac: { tunic: '#b8342c', helm: '#c9a24a', crest: '#8e1f1a', shield: '#c9a24a', skin: '#e8b48a' },
    per: { tunic: '#6b3f8f', helm: '#e6dcc4', crest: null, shield: '#a8793f', skin: '#c98d62' },
    guide: { tunic: '#7d6a4a', helm: null, crest: null, shield: null, skin: '#c98d62' }
  };
  function person(c, o, t) {
    const k = KIT[o.side] || KIT.mac, s = o.s || 1, look = o.look || 1;
    const ph = o.walk != null ? Math.sin((t + o.walk) * 7) : 0;
    c.save(); c.translate(o.x, o.y); c.scale(s * look, s); c.lineJoin = 'round'; c.lineCap = 'round';
    const lw = 3.2;
    // chân
    for (const sg of [-1, 1]) { c.save(); c.translate(sg * 7, -38); c.rotate(sg * ph * .35); c.fillStyle = shade(k.tunic, -.45); c.beginPath(); c.roundRect(-5, 0, 10, 38, 4); c.fill(); c.lineWidth = lw; c.strokeStyle = OUT; c.stroke(); c.fillStyle = '#4a3324'; c.beginPath(); c.ellipse(3, 38, 9, 5, 0, 0, 7); c.fill(); c.stroke(); c.restore(); }
    // thân (áo)
    c.fillStyle = k.tunic; c.beginPath(); c.moveTo(-20, -36); c.lineTo(-15, -86); c.quadraticCurveTo(0, -94, 15, -86); c.lineTo(20, -36); c.quadraticCurveTo(0, -30, -20, -36); c.closePath(); c.fill(); c.lineWidth = lw; c.strokeStyle = OUT; c.stroke();
    c.fillStyle = shade(k.tunic, -.25); c.beginPath(); c.moveTo(4, -88); c.quadraticCurveTo(15, -86, 20, -36); c.lineTo(6, -34); c.closePath(); c.fill();
    c.fillStyle = '#5a3a22'; c.fillRect(-18, -54, 36, 6); c.strokeRect(-18, -54, 36, 6);
    // giáo
    if (o.spear) { const a = o.raise ? -1.25 : -1.45; c.save(); c.translate(14, -60); c.rotate(a); c.fillStyle = '#7a5530'; c.fillRect(-2, -4, 120, 5); c.strokeRect(-2, -4, 120, 5); c.fillStyle = '#c8ccd0'; c.beginPath(); c.moveTo(118, -8); c.lineTo(140, -1.5); c.lineTo(118, 5); c.closePath(); c.fill(); c.stroke(); c.restore(); }
    // tay
    c.fillStyle = k.skin; const ay = o.raise ? -104 : -70;
    c.lineWidth = 9; c.strokeStyle = OUT; c.beginPath(); c.moveTo(12, -80); c.lineTo(18, ay + 6); c.stroke(); c.lineWidth = 5.5; c.strokeStyle = k.tunic; c.stroke();
    if (o.torch) { c.fillStyle = '#6b4a2b'; c.fillRect(14, -118, 6, 46); c.strokeStyle = OUT; c.lineWidth = 2.5; c.strokeRect(14, -118, 6, 46); const fl = 1 + .15 * Math.sin(t * 18); c.fillStyle = '#ff9a2e'; c.beginPath(); c.ellipse(17, -128, 10 * fl, 16 * fl, 0, 0, 7); c.fill(); c.fillStyle = '#ffe07a'; c.beginPath(); c.ellipse(17, -124, 5, 9, 0, 0, 7); c.fill(); }
    // đầu
    c.fillStyle = k.skin; c.beginPath(); c.arc(0, -112, 22, 0, 7); c.fill(); c.lineWidth = lw; c.strokeStyle = OUT; c.stroke();
    c.fillStyle = OUT; c.beginPath(); c.arc(8, -114, 2.6, 0, 7); c.fill(); c.beginPath(); c.arc(-4, -114, 2.6, 0, 7); c.fill();
    c.lineWidth = 2.4; c.beginPath(); c.moveTo(-8, -121); c.lineTo(0, o.worry ? -124 : -122); c.moveTo(4, -122); c.lineTo(13, o.worry ? -125 : -121); c.stroke();
    c.beginPath(); if (o.worry) { c.moveTo(-2, -100); c.quadraticCurveTo(4, -104, 10, -100); } else { c.moveTo(-2, -102); c.quadraticCurveTo(4, -98, 10, -102); } c.stroke();
    if (o.side === 'per' || o.side === 'guide') { c.fillStyle = '#2b1d14'; c.beginPath(); c.moveTo(-14, -100); c.quadraticCurveTo(2, -84, 16, -98); c.quadraticCurveTo(6, -94, -2, -97); c.closePath(); c.fill(); }
    // mũ
    if (k.helm && o.side === 'mac') { c.fillStyle = k.helm; c.beginPath(); c.arc(0, -116, 24, Math.PI, 0); c.lineTo(24, -108); c.lineTo(14, -108); c.lineTo(14, -116); c.lineTo(-24, -116); c.closePath(); c.fill(); c.lineWidth = lw; c.strokeStyle = OUT; c.stroke(); c.fillStyle = k.crest; c.beginPath(); c.moveTo(-14, -138); c.quadraticCurveTo(0, -158, 20, -142); c.quadraticCurveTo(4, -146, -14, -134); c.closePath(); c.fill(); c.stroke(); }
    if (k.helm && o.side === 'per') { c.fillStyle = k.helm; c.beginPath(); c.moveTo(-23, -112); c.quadraticCurveTo(-26, -140, 0, -142); c.quadraticCurveTo(26, -140, 23, -112); c.quadraticCurveTo(0, -124, -23, -112); c.closePath(); c.fill(); c.lineWidth = lw; c.strokeStyle = OUT; c.stroke(); }
    if (o.side === 'guide') { c.fillStyle = '#8a7a5a'; c.beginPath(); c.ellipse(0, -128, 24, 10, 0, Math.PI, 0); c.fill(); c.stroke(); }
    // khiên (trước người)
    if (o.shield && k.shield) { const sy = o.raise ? -128 : -66, sx = o.raise ? 6 : -6; c.fillStyle = k.shield; c.beginPath(); c.arc(sx, sy, 26, 0, 7); c.fill(); c.lineWidth = lw; c.strokeStyle = OUT; c.stroke(); c.fillStyle = shade(k.shield, -.2); c.beginPath(); c.arc(sx, sy, 10, 0, 7); c.fill(); c.stroke(); }
    c.restore();
  }
  function wall(c, x, y, w, h) {
    c.fillStyle = '#a99a84'; c.fillRect(x, y - h, w, h); c.lineWidth = 4; c.strokeStyle = OUT; c.strokeRect(x, y - h, w, h);
    c.lineWidth = 2.2; const bh = 30; for (let r = 0; r * bh < h; r++) { const yy = y - h + r * bh; c.beginPath(); c.moveTo(x, yy); c.lineTo(x + w, yy); c.stroke(); for (let xx = x + (r % 2 ? 30 : 0) + 60; xx < x + w; xx += 60) { c.beginPath(); c.moveTo(xx, yy); c.lineTo(xx, Math.min(y, yy + bh)); c.stroke(); } }
    c.fillStyle = 'rgba(0,0,0,.12)'; c.fillRect(x + w * .6, y - h, w * .4, h);
  }
  function smoke(c, x, y, t, s = 1) { for (let i = 0; i < 6; i++) { const u = ((t * .25 + i / 6) % 1), r = (20 + u * 60) * s; c.globalAlpha = .55 * (1 - u); c.fillStyle = i % 2 ? '#6a6460' : '#857e78'; c.beginPath(); c.arc(x + Math.sin(u * 5 + i) * 20 * s, y - u * 260 * s, r, 0, 7); c.fill(); } c.globalAlpha = 1; }
  function stamp(c, lines, k) {   // dấu ngày tháng / nơi chốn đậm ở góc trên trái
    c.save(); c.globalAlpha = ease(k * 3); c.textBaseline = 'top'; c.lineJoin = 'round';
    lines.forEach((ln, i) => { c.font = `${i ? 40 : 58}px "Anton", Impact, sans-serif`; c.lineWidth = 10; c.strokeStyle = OUT; c.strokeText(ln, 70, 54 + i * 74); c.fillStyle = i ? '#ffd86a' : '#fffaf0'; c.fillText(ln, 70, 54 + i * 74); });
    c.restore();
  }
  function mapPaper(c, t) {
    c.fillStyle = '#e9dcb8'; c.fillRect(-200, -200, W + 400, H + 400);
    const R = rng(3); c.fillStyle = 'rgba(120,90,50,.045)'; for (let i = 0; i < 18; i++) { c.beginPath(); c.ellipse(R() * W, R() * H, 60 + R() * 90, 30 + R() * 40, R() * 3, 0, 7); c.fill(); }
    c.fillStyle = '#9fc3d6'; c.beginPath(); c.moveTo(0, 820); c.bezierCurveTo(400, 760, 700, 900, 1100, 980); c.lineTo(1920, 1000); c.lineTo(1920, 1080); c.lineTo(0, 1080); c.closePath(); c.fill(); c.lineWidth = 4; c.strokeStyle = OUT; c.stroke();
    for (let i = 0; i < 9; i++) mountain(c, 760 + i * 70 + (i % 2) * 20, 640 - i * 30, 140, 90 + (i % 3) * 20, '#b49470', true);
    const dot = (x, y, name, big) => { c.fillStyle = big ? '#b8342c' : OUT; c.beginPath(); c.arc(x, y, big ? 14 : 10, 0, 7); c.fill(); c.font = `${big ? 44 : 36}px "Anton", Impact, sans-serif`; c.fillStyle = OUT; c.fillText(name, x + 22, y + 12); };
    dot(420, 520, 'SUSA', false); dot(1500, 560, 'PERSEPOLIS', true);
    c.font = '34px "Anton", Impact, sans-serif'; c.fillStyle = '#6a5034'; c.save(); c.translate(980, 520); c.rotate(-.22); c.fillText('ZAGROS MOUNTAINS', 0, 0); c.restore();
    const k = ease((t - .8) / 3.2), P = [[450, 545], [700, 570], [980, 600], [1200, 560], [1490, 560]];
    c.lineWidth = 12; c.strokeStyle = '#b8342c'; c.lineCap = 'round'; c.setLineDash([26, 18]); c.beginPath();
    let L = 0; const seg = []; for (let i = 1; i < P.length; i++) { const d = Math.hypot(P[i][0] - P[i - 1][0], P[i][1] - P[i - 1][1]); seg.push(d); L += d; }
    let left = L * k; c.moveTo(P[0][0], P[0][1]); let tip = P[0];
    for (let i = 1; i < P.length && left > 0; i++) { const u = Math.min(1, left / seg[i - 1]); tip = [lerp(P[i - 1][0], P[i][0], u), lerp(P[i - 1][1], P[i][1], u)]; c.lineTo(tip[0], tip[1]); left -= seg[i - 1]; }
    c.stroke(); c.setLineDash([]);
    if (k > .02) { c.save(); c.translate(tip[0], tip[1]); c.fillStyle = '#b8342c'; c.beginPath(); c.arc(0, 0, 18, 0, 7); c.fill(); c.lineWidth = 4; c.strokeStyle = OUT; c.stroke(); c.restore(); }
  }


  // ---------- Bản vẽ kỹ (bản 2): sương xa, sườn núi gồ ghề, đá nhiều mặt, tường xây đá, lính có bóng ----------
  const mix = (a, b, k) => { const x = hex(a), y = hex(b); return 'rgb(' + x.map((v, i) => Math.round(v + (y[i] - v) * k)).join(',') + ')'; };
  const mixHex = (a, b, k) => { const x = hex(a), y = hex(b); return '#' + x.map((v, i) => Math.round(v + (y[i] - v) * k).toString(16).padStart(2, '0')).join(''); };
  // Đường sống núi gồ ghề (chia đôi dịch điểm giữa), trả về [[x,y]...]
  function ridge(x0, x1, y0, y1, amp, seed, depth = 7) {
    const R = rng(seed); let pts = [[x0, y0], [x1, y1]];
    for (let d = 0; d < depth; d++) { const out = [pts[0]]; for (let i = 1; i < pts.length; i++) { const a = pts[i - 1], b = pts[i]; out.push([(a[0] + b[0]) / 2, (a[1] + b[1]) / 2 + (R() - .5) * amp * Math.pow(.55, d)]); out.push(b); } pts = out; }
    return pts;
  }
  function range(c, pts, baseY, col, opts = {}) {
    c.beginPath(); c.moveTo(pts[0][0], baseY); for (const p of pts) c.lineTo(p[0], p[1]); c.lineTo(pts[pts.length - 1][0], baseY); c.closePath();
    const g = c.createLinearGradient(0, Math.min(...pts.map(p => p[1])), 0, baseY); g.addColorStop(0, opts.top || col); g.addColorStop(1, opts.bottom || col); c.fillStyle = g; c.fill();
    if (opts.snow) { c.save(); c.clip(); const R = rng(opts.seed || 5); c.fillStyle = opts.snow; for (const p of pts) if (p[1] < opts.snowLine) { c.beginPath(); c.moveTo(p[0] - 30, p[1] + 2); c.lineTo(p[0], p[1] - 2); c.lineTo(p[0] + 34, p[1] + 4); c.lineTo(p[0] + 10 + R() * 20, p[1] + 26 + R() * 34); c.lineTo(p[0] - 14 - R() * 16, p[1] + 20 + R() * 30); c.closePath(); c.fill(); } c.restore(); }
    if (opts.facets) { c.save(); c.clip(); const R = rng(opts.seed || 3); for (let i = 1; i < pts.length - 1; i += 3) { const p = pts[i]; if (R() < .45) continue; c.fillStyle = opts.facets; c.beginPath(); c.moveTo(p[0], p[1]); c.lineTo(p[0] + 40 + R() * 70, p[1] + 90 + R() * 140); c.lineTo(p[0] + 10 + R() * 20, p[1] + 120 + R() * 160); c.closePath(); c.fill(); } c.restore(); }
    if (opts.line) { c.lineWidth = opts.line; c.strokeStyle = opts.lineCol || OUT; c.lineJoin = 'round'; c.beginPath(); c.moveTo(pts[0][0], pts[0][1]); for (const p of pts.slice(1)) c.lineTo(p[0], p[1]); c.stroke(); }
  }
  function haze(c, y0, y1, col, a) { const g = c.createLinearGradient(0, y0, 0, y1); g.addColorStop(0, `rgba(${hex(col).join(',')},0)`); g.addColorStop(1, `rgba(${hex(col).join(',')},${a})`); c.fillStyle = g; c.fillRect(-200, y0, W + 400, y1 - y0); }
  // Vách đá tiền cảnh: mép gồ ghề, các lớp đá nằm ngang, vết nứt, bụi cây.
  function cliff(c, outline, col, seed, light = 1) {
    c.save(); c.beginPath(); c.moveTo(outline[0][0], outline[0][1]); for (const p of outline) c.lineTo(p[0], p[1]); c.closePath();
    const xs = outline.map(p => p[0]), minX = Math.min(...xs), maxX = Math.max(...xs);
    const g = c.createLinearGradient(light > 0 ? minX : maxX, 0, light > 0 ? maxX : minX, 0); g.addColorStop(0, shade(col, .12)); g.addColorStop(1, shade(col, -.18)); c.fillStyle = g; c.fill();
    c.lineWidth = 3; c.strokeStyle = OUT; c.stroke(); c.clip();
    const R = rng(seed);
    for (let y = 120; y < H; y += 46 + R() * 30) { c.strokeStyle = 'rgba(60,40,30,.28)'; c.lineWidth = 2.5; c.beginPath(); const p = ridge(minX - 20, maxX + 20, y, y + (R() - .5) * 30, 18, seed + y, 5); c.moveTo(p[0][0], p[0][1]); for (const q of p) c.lineTo(q[0], q[1]); c.stroke(); c.fillStyle = 'rgba(255,230,200,.10)'; c.beginPath(); c.moveTo(p[0][0], p[0][1]); for (const q of p) c.lineTo(q[0], q[1] + 8); c.lineTo(maxX + 20, y + 14); c.lineTo(minX - 20, y + 14); c.fill(); }
    for (let i = 0; i < 14; i++) { const x = minX + R() * (maxX - minX), y = 200 + R() * 760; c.strokeStyle = 'rgba(40,25,20,.45)'; c.lineWidth = 2; c.beginPath(); c.moveTo(x, y); c.lineTo(x + (R() - .5) * 30, y + 26 + R() * 40); c.lineTo(x + (R() - .5) * 40, y + 60 + R() * 50); c.stroke(); }
    c.restore();
  }
  function shrub(c, x, y, s, col = '#6f7d3a') {
    c.save(); c.translate(x, y); c.scale(s, s);
    const blobs = [[-26, -10, 22], [0, -24, 28], [26, -8, 22], [8, -4, 24]];
    c.fillStyle = shade(col, -.25); for (const [dx, dy, r] of blobs) { c.beginPath(); c.arc(dx + 3, dy + 4, r, 0, 7); c.fill(); }
    c.fillStyle = col; for (const [dx, dy, r] of blobs) { c.beginPath(); c.arc(dx, dy, r, 0, 7); c.fill(); }
    c.fillStyle = shade(col, .25); for (const [dx, dy, r] of blobs) { c.beginPath(); c.arc(dx - r * .3, dy - r * .35, r * .45, 0, 7); c.fill(); }
    c.lineWidth = 2.5; c.strokeStyle = OUT; for (const [dx, dy, r] of blobs) { c.beginPath(); c.arc(dx, dy, r, Math.PI * .9, Math.PI * 2.1); c.stroke(); }
    c.restore();
  }
  function rock(c, x, y, s, col, seed) {
    const R = rng(seed), n = 7, pts = Array.from({ length: n }, (_, i) => { const a = Math.PI + i / (n - 1) * Math.PI, r = (.7 + R() * .5) * s; return [x + Math.cos(a) * r * 1.4, y + Math.sin(a) * r]; });
    c.fillStyle = 'rgba(40,25,15,.25)'; c.beginPath(); c.ellipse(x + s * .3, y + 3, s * 1.5, s * .25, 0, 0, 7); c.fill();
    poly(c, pts, col, 2.5); c.fillStyle = shade(col, .22); c.beginPath(); c.moveTo(pts[1][0], pts[1][1]); c.lineTo(pts[2][0], pts[2][1]); c.lineTo(pts[3][0], pts[3][1]); c.lineTo(x, y - s * .2); c.closePath(); c.fill();
  }
  // Tường đá xây: từng viên đá to nhỏ khác nhau, mặt trên sáng, chân tường tối, răng cưa trên đỉnh.
  function masonry(c, x, y, w, h, seed, col = '#b3a185') {
    const R = rng(seed); c.save();
    c.fillStyle = '#4b3d30'; c.fillRect(x, y - h, w, h);
    let yy = y; while (yy > y - h + 2) { const rh = 24 + R() * 16; let xx = x - R() * 30; while (xx < x + w) { const bw = 40 + R() * 50, top = Math.max(y - h, yy - rh); const bx0 = Math.max(x, xx + 2), bx1 = Math.min(x + w, xx + bw - 2); if (bx1 - bx0 > 6) { const k = (R() - .5) * .16, base = shade(col, k), g = c.createLinearGradient(0, top, 0, yy); g.addColorStop(0, shade(base, .18)); g.addColorStop(1, shade(base, -.12)); c.fillStyle = g; const r = 6; c.beginPath(); c.roundRect(bx0, top + 2, bx1 - bx0, yy - top - 3, r); c.fill(); c.strokeStyle = 'rgba(30,20,10,.55)'; c.lineWidth = 1.6; c.stroke(); } xx += bw; } yy -= rh; }
    for (let mx = x; mx < x + w; mx += 70) { c.fillStyle = shade(col, -.05); c.fillRect(mx + 8, y - h - 30, 44, 32); c.strokeStyle = OUT; c.lineWidth = 2.5; c.strokeRect(mx + 8, y - h - 30, 44, 32); c.fillStyle = 'rgba(255,240,210,.25)'; c.fillRect(mx + 8, y - h - 30, 44, 7); }
    const g2 = c.createLinearGradient(0, y - 60, 0, y); g2.addColorStop(0, 'rgba(30,20,10,0)'); g2.addColorStop(1, 'rgba(30,20,10,.35)'); c.fillStyle = g2; c.fillRect(x, y - 60, w, 60);
    c.lineWidth = 3; c.strokeStyle = OUT; c.strokeRect(x, y - h, w, h); c.restore();
  }
  // Lính Ba Tư (bản 2): tỉ lệ người thật hơn (đầu ~1/5), áo dài có đổ bóng, khiên mây chữ nhật (spara), giáo, mũ vải, râu; màu áo đổi theo từng người.
  const PER_ROBES = ['#6b3f8f', '#7a3150', '#c08a2e', '#4c5a8a', '#8a4a2a', '#5e3f7a'];
  function soldier2(c, o, t) {
    const s = o.s || 1, R = rng(o.seed || 1), robe = o.robe || PER_ROBES[(o.seed || 0) % PER_ROBES.length], skin = ['#c98d62', '#b77b52', '#d49a70'][(o.seed || 0) % 3];
    c.save(); c.translate(o.x, o.y); c.scale(s * (o.look || 1), s); c.lineJoin = 'round'; c.lineCap = 'round'; const lw = 2.4;
    c.fillStyle = 'rgba(30,20,10,.28)'; c.beginPath(); c.ellipse(4, 0, 26, 6, 0, 0, 7); c.fill();
    // chân, giày
    c.fillStyle = '#3d2a1e'; c.beginPath(); c.roundRect(-11, -30, 9, 30, 3); c.roundRect(3, -30, 9, 30, 3); c.fill(); c.lineWidth = lw; c.strokeStyle = OUT; c.stroke();
    // áo dài
    const g = c.createLinearGradient(-22, 0, 22, 0); g.addColorStop(0, shade(robe, .12)); g.addColorStop(.55, robe); g.addColorStop(1, shade(robe, -.32));
    c.fillStyle = g; c.beginPath(); c.moveTo(-16, -112); c.quadraticCurveTo(0, -120, 16, -112); c.lineTo(22, -26); c.quadraticCurveTo(0, -20, -22, -26); c.closePath(); c.fill(); c.lineWidth = lw; c.strokeStyle = OUT; c.stroke();
    c.strokeStyle = shade(robe, -.4); c.lineWidth = 1.6; for (const dx of [-8, 0, 8]) { c.beginPath(); c.moveTo(dx, -70); c.lineTo(dx * 1.4, -28); c.stroke(); }
    c.fillStyle = '#d9b44a'; c.fillRect(-18, -76, 36, 5); c.strokeStyle = OUT; c.lineWidth = 1.5; c.strokeRect(-18, -76, 36, 5);
    // giáo
    if (o.spear !== false) { c.save(); c.translate(16, -84); c.rotate(-1.48 + (R() - .5) * .08); c.fillStyle = '#6e4b2a'; c.fillRect(-60, -2.5, 190, 5); c.strokeStyle = OUT; c.lineWidth = 1.6; c.strokeRect(-60, -2.5, 190, 5); c.fillStyle = '#cfd3d6'; c.beginPath(); c.moveTo(128, -6); c.lineTo(150, 0); c.lineTo(128, 6); c.closePath(); c.fill(); c.stroke(); c.fillStyle = '#d9b44a'; c.beginPath(); c.arc(-62, 0, 5, 0, 7); c.fill(); c.stroke(); c.restore(); }
    // đầu
    c.fillStyle = skin; c.beginPath(); c.ellipse(0, -132, 14, 16, 0, 0, 7); c.fill(); c.lineWidth = lw; c.strokeStyle = OUT; c.stroke();
    c.fillStyle = shade(skin, -.25); c.beginPath(); c.ellipse(5, -130, 8, 13, 0, -1.2, 1.4); c.fill();
    c.fillStyle = '#2a1c14'; c.beginPath(); c.moveTo(-12, -128); c.quadraticCurveTo(-8, -108, 4, -110); c.quadraticCurveTo(14, -112, 14, -126); c.quadraticCurveTo(4, -120, -12, -128); c.fill();
    c.fillStyle = OUT; c.beginPath(); c.arc(-4, -135, 1.8, 0, 7); c.arc(6, -135, 1.8, 0, 7); c.fill();
    // mũ vải (tiara mềm) che tai, gáy
    c.fillStyle = o.cap || '#e7dcc2'; c.beginPath(); c.moveTo(-16, -132); c.quadraticCurveTo(-20, -158, 0, -158); c.quadraticCurveTo(20, -158, 15, -134); c.lineTo(15, -118); c.quadraticCurveTo(10, -126, 8, -140); c.quadraticCurveTo(-4, -146, -12, -138); c.lineTo(-14, -116); c.closePath(); c.fill(); c.lineWidth = lw; c.strokeStyle = OUT; c.stroke();
    c.fillStyle = 'rgba(0,0,0,.12)'; c.beginPath(); c.moveTo(4, -158); c.quadraticCurveTo(20, -158, 15, -134); c.lineTo(15, -118); c.quadraticCurveTo(12, -130, 8, -144); c.fill();
    // khiên mây chữ nhật (spara) trước người
    if (o.shield !== false) { c.save(); c.translate(-14, -72); c.rotate(-.05); c.fillStyle = '#b8935a'; c.beginPath(); c.roundRect(-14, -36, 28, 74, 5); c.fill(); c.lineWidth = lw; c.strokeStyle = OUT; c.stroke(); c.strokeStyle = 'rgba(80,55,25,.6)'; c.lineWidth = 1.4; for (let yy = -30; yy < 36; yy += 7) { c.beginPath(); c.moveTo(-12, yy); c.lineTo(12, yy); c.stroke(); } c.fillStyle = 'rgba(0,0,0,.15)'; c.fillRect(2, -34, 12, 70); c.restore(); }
    c.restore();
  }
  function grade(c, warm = .08) {   // ánh sáng chung: tối góc + hạt mịn
    const v = c.createRadialGradient(W / 2, H * .45, H * .35, W / 2, H * .5, H * .95); v.addColorStop(0, 'rgba(0,0,0,0)'); v.addColorStop(1, 'rgba(30,12,0,.38)'); c.fillStyle = v; c.fillRect(0, 0, W, H);
    c.fillStyle = `rgba(255,170,90,${warm})`; c.fillRect(0, 0, W, H);
  }

  // ---------- Cảnh mẫu ----------
  const SCENES = {
    // Bản 2 của cảnh «tường chắn đèo»: hoàng hôn, ba lớp núi chìm trong sương, vách đá gồ ghề, tường xây đá, quân Ba Tư đứng trên tường và trên cao.
    pass(c, t) {
      const sky0 = '#e9a37e';
      const g = c.createLinearGradient(0, 0, 0, 700); g.addColorStop(0, '#7f6d9b'); g.addColorStop(.45, '#e39a85'); g.addColorStop(1, '#f6c995'); c.fillStyle = g; c.fillRect(-200, -200, W + 400, H + 400);
      const sun = c.createRadialGradient(1260, 520, 10, 1260, 520, 420); sun.addColorStop(0, 'rgba(255,236,190,.95)'); sun.addColorStop(.12, 'rgba(255,220,160,.8)'); sun.addColorStop(1, 'rgba(255,200,140,0)'); c.fillStyle = sun; c.fillRect(0, 0, W, H);
      for (const [x, y, sc] of [[380, 170, 1.1], [1500, 120, .8], [980, 250, .6]]) { cloud(c, x + t * 6, y, sc, '#f9d6c0'); }
      range(c, ridge(-100, 2020, 520, 500, 260, 11), 900, '', { top: '#b49ab0', bottom: '#d8b3a8', snow: '#f4e9ee', snowLine: 470, seed: 11 });
      haze(c, 380, 760, '#f3c4a2', .55);
      range(c, ridge(-100, 2020, 610, 590, 220, 23), 950, '', { top: '#9c7f8c', bottom: '#c59a8e', snow: '#efe0e3', snowLine: 520, facets: 'rgba(255,230,220,.18)', seed: 23 });
      haze(c, 520, 860, '#f0b896', .45);
      range(c, ridge(-100, 2020, 700, 690, 160, 41), 1000, '', { top: '#8a6a62', bottom: '#a7806e', facets: 'rgba(60,30,30,.16)', seed: 41, line: 2, lineCol: 'rgba(40,20,20,.5)' });
      haze(c, 640, 900, '#eaa98a', .35);
      // đường mòn và nền đèo
      const gg = c.createLinearGradient(0, 860, 0, 1080); gg.addColorStop(0, '#c9a37f'); gg.addColorStop(1, '#a9805e'); c.fillStyle = gg; c.fillRect(-200, 860, W + 400, 400);
      c.fillStyle = '#d8b48c'; c.beginPath(); c.moveTo(860, 900); c.lineTo(1060, 900); c.lineTo(1380, 1080); c.lineTo(560, 1080); c.closePath(); c.fill();
      // tường xây đá chắn đèo
      masonry(c, 640, 905, 660, 250, 7);
      for (let i = 0; i < 9; i++) soldier2(c, { x: 670 + i * 74, y: 655, s: .62, seed: i + 3, look: i < 5 ? 1 : -1 }, t);
      // vách đá hai bên
      const L = ridge(560, 760, 120, 1090, 90, 5, 6).map(p => [p[1] < 600 ? p[0] - (600 - p[1]) * .25 : p[0], p[1]]);
      cliff(c, [[-200, 1200], [-200, 140], [140, 80], [380, 110], ...L, [720, 1200]], '#a17f68', 3, 1);
      const Rr = ridge(1400, 1180, 100, 1090, 90, 9, 6).map(p => [p[1] < 600 ? p[0] + (600 - p[1]) * .25 : p[0], p[1]]);
      cliff(c, [[2120, 1200], [2120, 120], [1820, 70], [1560, 100], ...Rr, [1200, 1200]], '#946f5c', 8, -1);
      for (let i = 0; i < 5; i++) soldier2(c, { x: 150 + i * 52, y: 120 + i * 8, s: .4, seed: 20 + i, look: 1 }, t);
      for (let i = 0; i < 5; i++) soldier2(c, { x: 1620 + i * 52, y: 108 + i * 8, s: .4, seed: 30 + i, look: -1 }, t);
      for (const [x, y, s2] of [[80, 980, 1.1], [420, 1030, .9], [1560, 1000, 1], [1830, 960, 1.2], [300, 640, .6], [1700, 600, .6]]) shrub(c, x, y, s2);
      for (const [x, y, s2, sd] of [[700, 1020, 26, 1], [1240, 1040, 30, 2], [960, 990, 14, 3], [520, 1060, 20, 4], [1420, 1060, 22, 5]]) rock(c, x, y, s2, '#9c8068', sd);
      grade(c, .07);
    },
    map(c, t) { mapPaper(c, t); },
    march(c, t) {
      sky(c, 'dawn', t); cloud(c, 300 + t * 8, 200, 1); cloud(c, 1300 + t * 5, 140, .8);
      mountain(c, -100, 700, 900, 460, '#8d7f96', true); mountain(c, 1100, 700, 1000, 520, '#8d7f96', true); mountain(c, 500, 720, 800, 300, '#a08c8a', true);
      ground(c, 700, '#cdb48a');
      for (let r = 0; r < 4; r++) for (let i = 0; i < 9; i++) { const s = .55 + r * .18, y = 760 + r * 80; person(c, { x: -200 + i * 150 * s + (r % 2) * 60 + t * 90 * s, y, s, side: 'mac', walk: i * .7 + r, spear: true, shield: true }, t); }
    },
    wall(c, t) {
      sky(c, 'dusk', t); cloud(c, 1500, 160, .9, '#f6c9a6');
      poly(c, [[-100, 1080], [-100, 260], [380, 300], [700, 1080]], '#9a8270', 4); poly(c, [[380, 300], [700, 1080], [560, 1080]], '#7f6a5a', 0);
      poly(c, [[2020, 1080], [2020, 240], [1540, 290], [1220, 1080]], '#9a8270', 4); poly(c, [[1540, 290], [1220, 1080], [1380, 1080]], '#7f6a5a', 0);
      ground(c, 900, '#b9a07c'); wall(c, 640, 900, 640, 260);
      for (let i = 0; i < 8; i++) person(c, { x: 680 + i * 80, y: 640, s: .62, side: 'per', spear: true, shield: i % 2 === 0, look: i < 4 ? 1 : -1 }, t);
      for (let i = 0; i < 4; i++) person(c, { x: 120 + i * 70, y: 330 + i * 18, s: .5, side: 'per', look: 1 }, t);
      for (let i = 0; i < 4; i++) person(c, { x: 1600 + i * 70, y: 320 + i * 18, s: .5, side: 'per', look: -1 }, t);
    },
    volley(c, t) {
      sky(c, 'day', t); cloud(c, 500, 150, 1); cloud(c, 1400, 220, .7);
      poly(c, [[-100, 1080], [-100, 200], [460, 240], [760, 1080]], '#9a8270', 4); poly(c, [[460, 240], [760, 1080], [620, 1080]], '#7f6a5a', 0);
      poly(c, [[2020, 1080], [2020, 190], [1460, 230], [1160, 1080]], '#9a8270', 4); poly(c, [[1460, 230], [1160, 1080], [1320, 1080]], '#7f6a5a', 0);
      ground(c, 940, '#c5ab84');
      for (let i = 0; i < 4; i++) person(c, { x: 200 + i * 70, y: 270 + i * 12, s: .5, side: 'per', spear: true, look: 1 }, t);
      for (let i = 0; i < 4; i++) person(c, { x: 1540 + i * 70, y: 260 + i * 12, s: .5, side: 'per', spear: true, look: -1 }, t);
      const R = rng(11);   // tên bay xuống (không có người bị thương)
      for (let i = 0; i < 26; i++) { const u = ((t * .6 + R()) % 1), from = R() < .5 ? [420, 300] : [1500, 290], to = [760 + R() * 420, 820 + R() * 60], x = lerp(from[0], to[0], u), y = lerp(from[1], to[1], u) - Math.sin(u * Math.PI) * 120; const a = Math.atan2(to[1] - from[1] + 60, to[0] - from[0]); c.save(); c.translate(x, y); c.rotate(a); c.strokeStyle = '#3a2a1a'; c.lineWidth = 4; c.beginPath(); c.moveTo(-34, 0); c.lineTo(0, 0); c.stroke(); c.fillStyle = '#ddd'; c.beginPath(); c.moveTo(0, -5); c.lineTo(10, 0); c.lineTo(0, 5); c.fill(); c.restore(); }
      for (let i = 0; i < 7; i++) person(c, { x: 760 + i * 70, y: 960 + (i % 2) * 20, s: .9, side: 'mac', shield: true, raise: true, worry: true }, t);
    },
    night(c, t) {
      sky(c, 'night', t);
      mountain(c, 200, 1000, 1500, 780, '#3d4466', true); mountain(c, -300, 1000, 900, 420, '#4a5278', false); mountain(c, 1300, 1000, 900, 460, '#4a5278', false);
      ground(c, 1000, '#2c3150');
      const P = [[260, 980], [520, 820], [760, 600], [960, 420], [1160, 560], [1420, 760], [1700, 960]];
      c.setLineDash([22, 16]); c.lineWidth = 8; c.strokeStyle = '#ffd86a'; c.beginPath(); c.moveTo(P[0][0], P[0][1]); const k = ease(t / 4.5);
      for (let i = 1; i < P.length; i++) { const u = clamp(k * (P.length - 1) - (i - 1), 0, 1); if (u <= 0) break; c.lineTo(lerp(P[i - 1][0], P[i][0], u), lerp(P[i - 1][1], P[i][1], u)); } c.stroke(); c.setLineDash([]);
      const u = clamp(t / 5, 0, 1), seg = u * 2, i0 = Math.min(P.length - 2, Math.floor(seg)), f = seg - i0, gx = lerp(P[i0][0], P[i0 + 1][0], f), gy = lerp(P[i0][1], P[i0 + 1][1], f);
      person(c, { x: gx, y: gy, s: .55, side: 'guide', torch: true, walk: 0 }, t);
      for (let j = 1; j <= 5; j++) { const v = clamp(seg - j * .18, 0, P.length - 1.001), a = Math.floor(v), b = v - a; person(c, { x: lerp(P[a][0], P[a + 1][0], b), y: lerp(P[a][1], P[a + 1][1], b), s: .5, side: 'mac', spear: true, walk: j }, t); }
    }
  };
  // story: { scenes: [{ t0, t1, draw: tên cảnh mẫu, stamp: [dòng 1, dòng 2], cam: { z0, z1, x0, x1, y0, y1 } }] }
  function frame(c, story, t) {
    const list = story.scenes || []; let sc = list[0]; for (const s of list) if (t >= s.t0) sc = s;
    const lt = t - sc.t0, d = Math.max(.1, (sc.t1 || sc.t0 + 5) - sc.t0), u = ease(lt / d), cam = sc.cam || {};
    const z = lerp(cam.z0 || 1, cam.z1 || 1.06, u), cx = lerp(cam.x0 ?? .5, cam.x1 ?? .5, u), cy = lerp(cam.y0 ?? .5, cam.y1 ?? .5, u);
    c.save(); c.setTransform(1, 0, 0, 1, 0, 0); c.clearRect(0, 0, W, H);
    c.translate(W / 2, H / 2); c.scale(z, z); c.translate(-W * cx, -H * cy);
    (SCENES[sc.draw] || SCENES.map)(c, lt);
    c.restore();
    if (sc.stamp) stamp(c, sc.stamp, lt);
    const fade = Math.min(lt / .25, (d - lt) / .25);    // chuyển cảnh: tối nhẹ ở chỗ nối
    if (fade < 1) { c.fillStyle = `rgba(0,0,0,${(1 - clamp(fade, 0, 1)) * .85})`; c.fillRect(0, 0, W, H); }
  }
  return { W, H, frame, soldier2, masonry, ridge, person, mountain, sky, cloud, wall, smoke, stamp, SCENES };
});
