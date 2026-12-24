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
  const hex = h => [parseInt(h.slice(1, 3), 16), parseInt(h.slice(3, 5), 16), parseInt(h.slice(5, 7), 16)];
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

  // ---------- Cảnh mẫu ----------
  const SCENES = {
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
  return { W, H, frame, person, mountain, sky, cloud, wall, smoke, stamp, SCENES };
});
