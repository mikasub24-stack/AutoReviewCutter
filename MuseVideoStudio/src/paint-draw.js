/* Kiểu «Vẽ Paint giải thích» (thử nghiệm): video giải thích bằng hình vẽ tay thô như vẽ bằng chuột trong Paint —
   nền trắng, nét bút tròn hơi run, màu đổ phẳng không chuyển sắc, chữ viết tay, người que. Nét hiện dần như đang được vẽ, có con trỏ bút đi theo.
   Nhân vật dẫn chuyện riêng của Muse: «Bé Mũ Sắt» — người que đầu tròn, đội mũ sắt xanh, kính tròn (không dùng nhân vật của kênh khác).
   Chỉ có hàm vẽ thuần canvas 2D: chạy trong cửa sổ ẩn của Muse/Electron hoặc trình duyệt; không gọi mô hình vẽ ảnh nào.
   Chữ: Patrick Hand (SIL OFL 1.1, assets/fonts/patrickhand.ttf). Khung vẽ 640 x 360 rồi phóng lên 1080p bằng nearest-neighbor để giữ nét răng cưa kiểu Paint. */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.paintDraw = factory();
})(typeof window !== 'undefined' ? window : globalThis, function () {
  'use strict';
  const W = 640, H = 360;
  // Bảng màu 16 màu kiểu Paint cổ điển (màu nào vẽ ra cũng được làm tròn về bảng này: không có viền mờ).
  const PAL = { k: '#000000', w: '#ffffff', g: '#808080', s: '#c0c0c0', r: '#e01010', R: '#800000', y: '#ffe000', Y: '#808000', l: '#20c020', G: '#106010', c: '#20d0e0', C: '#008080', b: '#2040e0', B: '#000080', m: '#d040d0', M: '#800080', o: '#ff8c1a', n: '#8a5a2b', p: '#ffd0a8' };
  const PAL_RGB = Object.values(PAL).map(h => [parseInt(h.slice(1, 3), 16), parseInt(h.slice(3, 5), 16), parseInt(h.slice(5, 7), 16)]);
  const col = c => PAL[c] || c || '#000';
  const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
  const ease = t => 1 - Math.pow(1 - clamp(t, 0, 1), 2);
  // Số ngẫu nhiên cố định theo hạt giống (nét run giống nhau ở mọi khung, không nhấp nháy).
  function rng(seed) { let s = (seed >>> 0) || 1; return () => { s ^= s << 13; s ^= s >>> 17; s ^= s << 5; return ((s >>> 0) % 100000) / 100000; }; }
  const hash = str => { let h = 2166136261; for (const ch of String(str)) { h ^= ch.charCodeAt(0); h = Math.imul(h, 16777619); } return h >>> 0; };

  // Đường run tay: chia nhỏ đoạn thẳng, mỗi điểm lệch một chút vuông góc với hướng nét.
  function wobble(pts, seed, amp = 1.1, step = 7) {
    const R = rng(seed), out = [];
    for (let i = 0; i < pts.length - 1; i++) {
      const [x0, y0] = pts[i], [x1, y1] = pts[i + 1], d = Math.hypot(x1 - x0, y1 - y0), n = Math.max(1, Math.round(d / step));
      const nx = -(y1 - y0) / (d || 1), ny = (x1 - x0) / (d || 1);
      for (let k = 0; k < n; k++) { const u = k / n, j = (R() - .5) * 2 * amp; out.push([x0 + (x1 - x0) * u + nx * j, y0 + (y1 - y0) * u + ny * j]); }
    }
    out.push(pts[pts.length - 1]); return out;
  }
  const lenOf = p => { let L = 0; for (let i = 1; i < p.length; i++) L += Math.hypot(p[i][0] - p[i - 1][0], p[i][1] - p[i - 1][1]); return L; };
  // Phần đầu của đường dài k (0..1) và điểm ngòi bút.
  function partOf(p, k) {
    if (k >= 1) return { pts: p, tip: p[p.length - 1] };
    const want = lenOf(p) * clamp(k, 0, 1), out = [p[0]]; let acc = 0;
    for (let i = 1; i < p.length; i++) {
      const d = Math.hypot(p[i][0] - p[i - 1][0], p[i][1] - p[i - 1][1]);
      if (acc + d >= want) { const u = (want - acc) / (d || 1), q = [p[i - 1][0] + (p[i][0] - p[i - 1][0]) * u, p[i - 1][1] + (p[i][1] - p[i - 1][1]) * u]; out.push(q); return { pts: out, tip: q }; }
      acc += d; out.push(p[i]);
    }
    return { pts: out, tip: p[p.length - 1] };
  }
  function stroke(c, pts, { w = 3, color = 'k', k = 1 } = {}) {
    const { pts: q, tip } = partOf(pts, k); if (q.length < 2) return tip;
    c.strokeStyle = col(color); c.lineWidth = w; c.lineCap = 'round'; c.lineJoin = 'round';
    c.beginPath(); c.moveTo(q[0][0], q[0][1]); for (const p of q.slice(1)) c.lineTo(p[0], p[1]); c.stroke(); return tip;
  }
  const circlePts = (x, y, rx, ry = rx, n = 28, a0 = -Math.PI / 2) => Array.from({ length: n + 1 }, (_, i) => { const a = a0 + i / n * Math.PI * 2; return [x + Math.cos(a) * rx, y + Math.sin(a) * ry]; });
  // Đổ màu kiểu thùng sơn: tô phẳng (vẽ sau nét viền thì nét viền vẫn nằm trên).
  function fill(c, pts, color, k = 1) { if (k <= 0) return; c.save(); c.globalAlpha = 1; c.fillStyle = col(color); c.beginPath(); c.moveTo(pts[0][0], pts[0][1]); for (const p of pts.slice(1)) c.lineTo(p[0], p[1]); c.closePath(); c.fill(); c.restore(); }

  // Chữ viết tay hiện dần từng chữ cái (như đang gõ / viết).
  function text(c, str, x, y, { size = 26, color = 'k', align = 'center', k = 1, font = 'PaintHand' } = {}) {
    const s = String(str), n = Math.ceil(s.length * clamp(k, 0, 1)); if (!n) return null;
    c.save(); c.font = `${size}px "${font}", "Comic Sans MS", "Patrick Hand", sans-serif`; c.fillStyle = col(color); c.textBaseline = 'middle';
    const full = c.measureText(s).width, x0 = align === 'center' ? x - full / 2 : align === 'right' ? x - full : x;
    c.textAlign = 'left'; const part = s.slice(0, n); c.fillText(part, x0, y); const tip = [x0 + c.measureText(part).width, y]; c.restore(); return tip;
  }

  // ---------- Hình vẽ (mỗi hình trả về danh sách nét theo thứ tự vẽ) ----------
  // Người que. o: { x, y (chân), s (cỡ), helmet (màu mũ), glasses, arm ('up'|'point'|'down'|'wave'), walk (pha bước), face ('smile'|'worry'|'shock'), sweat }
  function stickman(o, t = 0) {
    const s = o.s || 1, x = o.x, y = o.y, hr = 9 * s, neck = y - 34 * s, hip = y - 16 * s, hy = neck - hr;
    const ph = o.walk != null ? Math.sin((t + o.walk) * 9) : 0, lg = 7 * s * ph;
    const arm = o.arm || 'down', wave = arm === 'wave' ? Math.sin(t * 8) * 5 * s : 0;
    const L = [];
    L.push({ pts: circlePts(x, hy, hr), w: 2.4 * s, fill: o.head || 'w' });
    L.push({ pts: [[x, neck], [x, hip]], w: 2.6 * s });
    L.push({ pts: [[x, hip], [x - 6 * s + lg, y]], w: 2.6 * s });
    L.push({ pts: [[x, hip], [x + 6 * s - lg, y]], w: 2.6 * s });
    const sh = neck + 5 * s;
    const hand = { up: [[x - 12 * s, sh - 12 * s], [x + 12 * s + wave, sh - 14 * s]], point: [[x - 9 * s, sh + 9 * s], [x + 18 * s, sh - 3 * s]], down: [[x - 9 * s - lg * .4, sh + 11 * s], [x + 9 * s + lg * .4, sh + 11 * s]], wave: [[x - 9 * s, sh + 11 * s], [x + 11 * s + wave, sh - 13 * s]], spear: [[x - 9 * s, sh + 10 * s], [x + 9 * s, sh + 4 * s]] }[arm] || [[x - 9 * s, sh + 11 * s], [x + 9 * s, sh + 11 * s]];
    L.push({ pts: [[x, sh], hand[0]], w: 2.4 * s }); L.push({ pts: [[x, sh], hand[1]], w: 2.4 * s });
    if (arm === 'spear') L.push({ pts: [[hand[1][0], hand[1][1] + 10 * s], [hand[1][0] + 4 * s, hand[1][1] - 24 * s]], w: 1.6 * s, color: 'n' });
    if (o.shield) L.push({ pts: circlePts(x - 9 * s, sh + 8 * s, 5.5 * s), w: 1.8 * s, fill: o.shield });
    if (o.helmet) { const hp = [[x - hr - 2 * s, hy - 1 * s], ...Array.from({ length: 13 }, (_, i) => { const a = Math.PI + i / 12 * Math.PI; return [x + Math.cos(a) * (hr + 1.5 * s), hy - 1 * s + Math.sin(a) * (hr + 2 * s)]; }), [x + hr + 2 * s, hy - 1 * s]]; L.push({ pts: hp, w: 2.2 * s, fill: o.helmet }); }
    const f = o.face || 'smile', ex = 3.4 * s, ey = hy + (o.helmet ? 1.5 : 0) * s;
    if (o.glasses) { L.push({ pts: circlePts(x - ex, ey, 2.6 * s, 2.6 * s, 12), w: 1.4 * s }); L.push({ pts: circlePts(x + ex, ey, 2.6 * s, 2.6 * s, 12), w: 1.4 * s }); }
    L.push({ dot: [x - ex, ey], r: 1.2 * s }); L.push({ dot: [x + ex, ey], r: 1.2 * s });
    const my = hy + 5 * s;
    if (f === 'smile') L.push({ pts: [[x - 4 * s, my - 1 * s], [x - 1.5 * s, my + 1.3 * s], [x + 1.5 * s, my + 1.3 * s], [x + 4 * s, my - 1 * s]], w: 1.6 * s, color: 'r' });
    else if (f === 'worry') L.push({ pts: [[x - 3.5 * s, my + 1.2 * s], [x, my - .5 * s], [x + 3.5 * s, my + 1.2 * s]], w: 1.6 * s });
    else L.push({ pts: circlePts(x, my + .5 * s, 1.9 * s, 2.3 * s, 10), w: 1.5 * s, fill: 'k' });
    if (o.sweat) L.push({ pts: [[x + hr + 3 * s, hy - 4 * s], [x + hr + 1.5 * s, hy], [x + hr + 3 * s, hy + 1.5 * s], [x + hr + 4.5 * s, hy], [x + hr + 3 * s, hy - 4 * s]], w: 1.2 * s, color: 'c', fill: 'c' });
    return L;
  }
  const mountain = (x, y, w, h, snow) => { const P = [[x, y], [x + w * .5, y - h], [x + w, y]], L = [{ pts: P, w: 3, fill: 'n' }]; if (snow) L.push({ pts: [[x + w * .32, y - h * .64], [x + w * .5, y - h], [x + w * .68, y - h * .64], [x + w * .58, y - h * .56], [x + w * .5, y - h * .66], [x + w * .42, y - h * .56], [x + w * .32, y - h * .64]], w: 2, fill: 'w' }); return L; };
  function wall(x, y, w, h) {
    const L = [{ pts: [[x, y], [x, y - h], [x + w, y - h], [x + w, y], [x, y]], w: 3, fill: 's' }];
    for (let r = 1; r < Math.round(h / 9); r++) { const yy = y - r * 9; L.push({ pts: [[x, yy], [x + w, yy]], w: 1.6 }); for (let cx = x + (r % 2 ? 9 : 0) + 18; cx < x + w; cx += 18) L.push({ pts: [[cx, yy], [cx, yy + 9]], w: 1.4 }); }
    return L;
  }
  const arrow = (x0, y0, x1, y1, color = 'r', w = 4) => { const a = Math.atan2(y1 - y0, x1 - x0), hl = 12; return [{ pts: [[x0, y0], [x1, y1]], w, color }, { pts: [[x1 - Math.cos(a - .5) * hl, y1 - Math.sin(a - .5) * hl], [x1, y1], [x1 - Math.cos(a + .5) * hl, y1 - Math.sin(a + .5) * hl]], w, color }]; };
  const castle = (x, y, s = 1) => [{ pts: [[x - 30 * s, y], [x - 30 * s, y - 40 * s], [x - 20 * s, y - 40 * s], [x - 20 * s, y - 32 * s], [x - 8 * s, y - 32 * s], [x - 8 * s, y - 46 * s], [x + 8 * s, y - 46 * s], [x + 8 * s, y - 32 * s], [x + 20 * s, y - 32 * s], [x + 20 * s, y - 40 * s], [x + 30 * s, y - 40 * s], [x + 30 * s, y], [x - 30 * s, y]], w: 3, fill: 'y' }, { pts: [[x - 7 * s, y], [x - 7 * s, y - 14 * s], [x + 7 * s, y - 14 * s], [x + 7 * s, y]], w: 2.4, fill: 'n' }];
  const dashed = (pts, color = 'k', w = 2.4, on = 7, off = 6) => { const out = []; const p = wobble(pts, 7, .6, 3); let acc = 0, cur = []; for (let i = 1; i < p.length; i++) { const d = Math.hypot(p[i][0] - p[i - 1][0], p[i][1] - p[i - 1][1]); acc += d; const drawing = (acc % (on + off)) < on; if (drawing) { if (!cur.length) cur.push(p[i - 1]); cur.push(p[i]); } else if (cur.length) { out.push({ pts: cur, w, color, raw: true }); cur = []; } } if (cur.length) out.push({ pts: cur, w, color, raw: true }); return out; };
  const shapes = { stickman, mountain, wall, arrow, castle, dashed };

  // ---------- Khung hình ----------
  // scene: { t0, t1, sky?, items: [{ at (giây từ đầu cảnh bắt đầu vẽ), dur (giây vẽ), kind, ...thông số }] }
  // kind: 'stickman' | 'mountain' | 'wall' | 'arrow' | 'castle' | 'dashed' | 'text' | 'circle' (khoanh đỏ) | 'rocks' (đá rơi) | 'arrows' (mưa tên)
  function itemStrokes(it, t) {
    switch (it.kind) {
      case 'stickman': { const o = { ...it }; if (it.move) { const u = clamp((t - (it.move.at || 0)) / (it.move.dur || 1), 0, 1); o.x = it.x + (it.move.dx || 0) * u; o.y = it.y + (it.move.dy || 0) * u; if (u > 0 && u < 1 && o.walk == null) o.walk = 0; else if (u >= 1 && !it.walk) o.walk = null; } return stickman(o, t); }
      case 'mountain': return mountain(it.x, it.y, it.w, it.h, it.snow);
      case 'wall': return wall(it.x, it.y, it.w, it.h);
      case 'arrow': return arrow(it.x0, it.y0, it.x1, it.y1, it.color, it.w);
      case 'castle': return castle(it.x, it.y, it.s);
      case 'dashed': return dashed(it.pts, it.color, it.w);
      case 'circle': return [{ pts: circlePts(it.x, it.y, it.rx, it.ry || it.rx * .6, 30, -2.4).map((p, i) => [p[0] + (i > 27 ? 6 : 0), p[1]]), w: it.w || 3, color: it.color || 'r' }];
      case 'line': return [{ pts: it.pts, w: it.w || 3, color: it.color || 'k', fill: it.fill }];
      default: return [];
    }
  }
  function drawScene(c, scene, t, opts = {}) {
    c.save(); c.setTransform(1, 0, 0, 1, 0, 0);
    c.fillStyle = col(scene.bg || 'w'); c.fillRect(0, 0, W, H);
    let tip = null;
    for (const it of scene.items || []) {
      const a = Number(it.at) || 0; if (t < a) continue;
      if (it.until != null && t > it.until) continue;
      const dur = Math.max(.05, Number(it.dur) || .8), k = ease((t - a) / dur);
      if (it.kind === 'text') { const p = text(c, it.text, it.x, it.y, { size: it.size, color: it.color, align: it.align, k: clamp((t - a) / dur, 0, 1) }); if (t - a < dur) tip = p; continue; }
      if (it.kind === 'rocks' || it.kind === 'arrowrain') {          // vật rơi lặp lại (không có máu, không cảnh bị thương)
        const R = rng(hash(it.kind + it.x)), n = it.n || 6;
        for (let i = 0; i < n; i++) { const ph = ((t - a) * (it.speed || .9) + R()) % 1, x = it.x + R() * it.w, y = it.y + ph * it.h;
          if (it.kind === 'rocks') { fill(c, circlePts(x, y, 4 + R() * 3, 3.5 + R() * 2, 7), 'g'); stroke(c, circlePts(x, y, 4 + R() * 3, 3.5 + R() * 2, 7), { w: 1.5 }); }
          else stroke(c, [[x, y], [x + 9, y + 12]], { w: 1.8 }); }
        continue;
      }
      const L = itemStrokes(it, t - a), seed = hash(JSON.stringify([it.kind, it.x, it.y, it.x0, it.pts && it.pts[0]]));
      const total = L.length;
      L.forEach((s, i) => {
        if (s.dot) { if (k * total >= i) { c.fillStyle = col(s.color || 'k'); c.beginPath(); c.arc(s.dot[0], s.dot[1], s.r, 0, Math.PI * 2); c.fill(); } return; }
        const ki = clamp(k * total - i, 0, 1); if (ki <= 0) return;
        const pts = s.raw ? s.pts : wobble(s.pts, seed + i * 31, (it.shake ?? .9) * (s.w > 2 ? 1 : .6));
        if (s.fill && ki >= 1) fill(c, pts, s.fill);
        const p = stroke(c, pts, { w: s.w, color: s.color, k: ki }); if (ki < 1) tip = p;
      });
    }
    if (tip && opts.cursor !== false) {   // ngòi bút đang vẽ: con trỏ bút chì nhỏ
      const [x, y] = tip; c.save(); c.translate(x, y); c.rotate(-.7);
      c.fillStyle = col('y'); c.fillRect(0, -2.5, 16, 5); c.fillStyle = col('p'); c.beginPath(); c.moveTo(0, -2.5); c.lineTo(-5, 0); c.lineTo(0, 2.5); c.fill();
      c.strokeStyle = '#000'; c.lineWidth = 1; c.strokeRect(0, -2.5, 16, 5); c.restore();
    }
    c.restore();
  }
  // Làm tròn mọi điểm ảnh về bảng màu (bỏ viền mờ chống răng cưa): ra nét răng cưa đúng kiểu Paint.
  function posterize(c) {
    const img = c.getImageData(0, 0, W, H), d = img.data;
    const cache = new Map();
    for (let i = 0; i < d.length; i += 4) {
      const key = (d[i] >> 3) << 10 | (d[i + 1] >> 3) << 5 | d[i + 2] >> 3; let best = cache.get(key);
      if (best === undefined) { let bd = 1e9; PAL_RGB.forEach((p, j) => { const e = (p[0] - d[i]) ** 2 * .3 + (p[1] - d[i + 1]) ** 2 * .59 + (p[2] - d[i + 2]) ** 2 * .11; if (e < bd) { bd = e; best = j; } }); cache.set(key, best); }
      const p = PAL_RGB[best]; d[i] = p[0]; d[i + 1] = p[1]; d[i + 2] = p[2]; d[i + 3] = 255;
    }
    c.putImageData(img, 0, 0);
  }
  function sceneAt(story, t) { const s = story.scenes || []; for (let i = s.length - 1; i >= 0; i--) if (t >= s[i].t0) return s[i]; return s[0]; }
  function frame(c, story, t) { const sc = sceneAt(story, t); if (!sc) return; drawScene(c, sc, t - sc.t0); posterize(c); }
  return { W, H, PAL, shapes, stickman, wobble, partOf, drawScene, posterize, frame, sceneAt };
});
