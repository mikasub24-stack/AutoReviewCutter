/* Tab «Bản đồ lịch sử»: kiểu hình «Tài liệu tối» (documentary). Các hàm vẽ thuần canvas, không phụ thuộc bản đồ:
   biển đen, đất xám có địa hình (sinh bằng nhiễu, không phải dữ liệu độ cao thật), lãnh thổ tô PHẲNG màu rực viền trắng mảnh,
   nhãn chữ trắng có quầng, thẻ địa danh nền trắng, ký hiệu tròn (vương miện, kiếm chéo, chữ X thua trận, tàu), mũi tên di chuyển,
   viên năm ở đáy khung, đếm chương, phụ đề sáng từng chữ. maphist-draw.js gọi các hàm này khi kịch bản có theme «docu». */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.maphistDocu = factory();
})(typeof window !== 'undefined' ? window : globalThis, function () {
  'use strict';
  const TAU = Math.PI * 2;
  const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
  const lerp = (a, b, k) => a + (b - a) * k;
  const LABEL = '"MapLabel","Bricolage Grotesque","Segoe UI","Arial",sans-serif';
  const IMPACT = '"MapImpact","Impact","Arial Black","Segoe UI Black","Inter","DejaVu Sans",sans-serif';
  const GOLD = '#f0c14b', GOLD_DEEP = '#b98a24', SEA = '#0d1015', LAND = '#8b9097', INK = '#0b0d12';

  // ---------- Màu ----------
  const hexRgb = h => { const m = /^#([0-9a-f]{6})$/i.exec(h || ''); const n = m ? parseInt(m[1], 16) : 0x777777; return [(n >> 16) & 255, (n >> 8) & 255, n & 255]; };
  const rgbHex = a => '#' + a.map(v => clamp(Math.round(v), 0, 255).toString(16).padStart(2, '0')).join('');
  function rgbHsl([r, g, b]) {
    r /= 255; g /= 255; b /= 255;
    const mx = Math.max(r, g, b), mn = Math.min(r, g, b), l = (mx + mn) / 2, d = mx - mn;
    if (!d) return [0, 0, l];
    const s = l > .5 ? d / (2 - mx - mn) : d / (mx + mn);
    const h = mx === r ? (g - b) / d + (g < b ? 6 : 0) : mx === g ? (b - r) / d + 2 : (r - g) / d + 4;
    return [h / 6, s, l];
  }
  function hslRgb([h, s, l]) {
    if (!s) return [l * 255, l * 255, l * 255];
    const q = l < .5 ? l * (1 + s) : l + s - l * s, p = 2 * l - q;
    const f = t => { t = (t + 1) % 1; return t < 1 / 6 ? p + (q - p) * 6 * t : t < .5 ? q : t < 2 / 3 ? p + (q - p) * (2 / 3 - t) * 6 : p; };
    return [f(h + 1 / 3) * 255, f(h) * 255, f(h - 1 / 3) * 255];
  }
  // Màu cờ của kịch bản → màu tô phẳng của phim tài liệu: giữ sắc độ, đẩy độ bão hòa lên, ép độ sáng vào dải dễ đọc trên nền xám.
  const memoColor = new Map();
  function flat(hex) {
    if (memoColor.has(hex)) return memoColor.get(hex);
    const [h, s, l] = rgbHsl(hexRgb(hex));
    const out = rgbHex(hslRgb([h, s < .12 ? s : s < .34 ? s * 1.15 : clamp(Math.max(s, .62), 0, .86), s < .12 ? clamp(l, .3, .6) : clamp(l, .4, .54)]));
    memoColor.set(hex, out); return out;
  }
  // Màu chính của thế lực: màu đầu tiên có sắc (bỏ trắng, đen, xám) trong các màu lá cờ.
  function main(colors) {
    const list = (colors || []).filter(Boolean);
    for (const c of list) { const [, s, l] = rgbHsl(hexRgb(c)); if (s >= .3 && l > .14 && l < .86) return c; }
    return list[0] || '#777777';
  }
  function mix(a, b, k) { const x = hexRgb(a), y = hexRgb(b); return rgbHex(x.map((v, i) => lerp(v, y[i], k))); }

  // ---------- Địa hình giả: nhiễu Perlin tuần hoàn → bóng đổ chiếu từ góc trên trái (không phải dữ liệu độ cao thật) ----------
  function perlin(seed, period) {
    const gx = new Float32Array(period * period), gy = new Float32Array(period * period); let s = seed >>> 0;
    for (let i = 0; i < gx.length; i++) { s = (s * 1664525 + 1013904223) >>> 0; const a = s / 4294967296 * TAU; gx[i] = Math.cos(a); gy[i] = Math.sin(a); }
    const fade = t => t * t * t * (t * (t * 6 - 15) + 10);
    return (x, y) => {
      const xi = Math.floor(x), yi = Math.floor(y), xf = x - xi, yf = y - yi, u = fade(xf), v = fade(yf);
      const x0 = ((xi % period) + period) % period, x1 = (x0 + 1) % period, y0 = ((yi % period) + period) % period, y1 = (y0 + 1) % period;
      const dot = (ix, iy, dx, dy) => gx[iy * period + ix] * dx + gy[iy * period + ix] * dy;
      return lerp(lerp(dot(x0, y0, xf, yf), dot(x1, y0, xf - 1, yf), u), lerp(dot(x0, y1, xf, yf - 1), dot(x1, y1, xf - 1, yf - 1), u), v);   // khoảng -0.7 .. 0.7
    };
  }
  // Ô ảnh xám 128 ở giữa (sáng/tối quanh 128), xếp lát liền mạch. mk(w, h) tạo canvas.
  function reliefTile(mk, N = 640, seed = 7) {
    const h = new Float32Array(N * N), warpX = perlin(seed + 11, 4), warpY = perlin(seed + 29, 4), mask = perlin(seed + 53, 3);
    const octs = [5, 10, 20, 40, 80, 160].map((f, i) => ({ f, a: Math.pow(.52, i), n: perlin(seed + i * 977, f) }));
    for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) {
      const u = x / N, v = y / N, wx = u + warpX(u * 4, v * 4) * .035, wy = v + warpY(u * 4, v * 4) * .035;   // uốn nhẹ để sườn núi cong như thật
      const ridgeK = clamp(.5 + mask(u * 3, v * 3) * 1.4, 0, 1);                                              // chỗ có dãy núi, chỗ đồng bằng
      let t = 0;
      for (let i = 0; i < octs.length; i++) { const o = octs[i], n = o.n(wx * o.f, wy * o.f); t += o.a * lerp(n, (1 - Math.abs(n) * 1.9) * .9, i > 0 ? ridgeK : 0); }
      h[y * N + x] = t;
    }
    const at = (x, y) => h[((y + N) % N) * N + ((x + N) % N)], sh = new Float32Array(N * N);
    let sum = 0, sq = 0;
    for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) {
      const v = (at(x - 1, y - 1) - at(x + 1, y + 1)) + .55 * (at(x - 1, y) - at(x + 1, y));   // sáng ở sườn quay về phía tây bắc
      sh[y * N + x] = v; sum += v; sq += v * v;
    }
    const mean = sum / (N * N), sd = Math.sqrt(Math.max(1e-9, sq / (N * N) - mean * mean));
    const cv = mk(N, N), g = cv.getContext('2d'), img = g.createImageData(N, N), d = img.data;
    for (let i = 0; i < N * N; i++) { const v = clamp(128 + (sh[i] - mean) / sd * 30 + h[i] * 26, 0, 255); d[4 * i] = d[4 * i + 1] = d[4 * i + 2] = v; d[4 * i + 3] = 255; }
    g.putImageData(img, 0, 0);
    return cv;
  }

  // Phủ địa hình lên vùng đang clip. view = { S, ox, oy } (ox, oy: toạ độ màn hình của gốc thế giới), tw: các cấp lát theo đơn vị mercator.
  const TW = [.62, .124, .0248, .00496];
  function paintRelief(c, tile, pattern, view, { alpha = 1, mode = 'overlay', fast = false, box = null } = {}) {
    const N = tile.width, W = c.canvas ? c.canvas.width : 1920, H = c.canvas ? c.canvas.height : 1080;
    const x0 = box ? box.x : 0, y0 = box ? box.y : 0, w = box ? box.w : W, h = box ? box.h : H;
    c.save(); c.globalCompositeOperation = mode;
    const weights = TW.map(tw => { const sc = tw * view.S / N, l = Math.log2(Math.max(1e-6, sc)); return Math.max(0, 1 - Math.abs(l - .6) / 1.7); });
    const sum = weights.reduce((p, q) => p + q, 0) || 1;
    TW.forEach((tw, i) => {
      const wgt = weights[i] / sum;
      if (wgt < .03 || (fast && wgt < .35)) return;
      const sc = tw * view.S / N;
      pattern.setTransform(new DOMMatrix().translate(view.ox, view.oy).scale(sc, sc));
      c.globalAlpha = alpha * wgt; c.fillStyle = pattern; c.fillRect(x0, y0, w, h);
    });
    c.restore();
  }

  // ---------- Nền ----------
  function sea(c, w, h) {
    const g = c.createRadialGradient(w / 2, h * .46, h * .1, w / 2, h / 2, w * .72);
    g.addColorStop(0, '#171b23'); g.addColorStop(1, SEA);
    c.fillStyle = g; c.fillRect(0, 0, w, h);
  }
  // Mép đất ngoài biển: vài dải sáng mờ như thềm lục địa (vẽ trước khi tô đất).
  function shelf(c, all) {
    c.save(); c.lineJoin = 'round';
    for (const [lw, a] of [[64, .035], [38, .05], [20, .07], [8, .09]]) { c.strokeStyle = `rgba(120,160,200,${a})`; c.lineWidth = lw; c.stroke(all); }
    c.restore();
  }

  // ---------- Hoa văn gạch chéo (vùng tranh chấp / chiếm đóng): hai màu xen kẽ ----------
  function hatchPattern(c, mk, a, b, size = 22) {
    const cv = mk(size, size), g = cv.getContext('2d');
    g.fillStyle = a; g.fillRect(0, 0, size, size);
    g.strokeStyle = b; g.lineWidth = size * .38; g.lineCap = 'butt';
    g.beginPath(); for (const o of [-size, 0, size]) { g.moveTo(o - 2, size + 2); g.lineTo(o + size + 2, -2); } g.stroke();
    return c.createPattern(cv, 'repeat');
  }

  // ---------- Chữ ----------
  function setFont(c, size, weight = 700, family = LABEL, spacing = 0) { c.font = `${weight} ${size}px ${family}`; if ('letterSpacing' in c) c.letterSpacing = spacing + 'px'; }
  // Tên thế lực: chữ trắng đậm viết hoa, quầng tối mềm; trả về hộp chữ để tránh nhãn đè nhau.
  function realmLabel(c, str, x, y, size, alpha = 1) {
    str = String(str || '').toUpperCase(); if (!str) return null;
    c.save(); c.globalAlpha *= alpha; setFont(c, size, 800, LABEL, size * .06); c.textAlign = 'center'; c.textBaseline = 'middle'; c.lineJoin = 'round';
    const w = c.measureText(str).width;
    c.shadowColor = 'rgba(0,0,0,.55)'; c.shadowBlur = size * .5; c.shadowOffsetY = size * .08;
    c.strokeStyle = 'rgba(0,0,0,.38)'; c.lineWidth = size * .26; c.strokeText(str, x, y);
    c.shadowColor = 'transparent'; c.fillStyle = '#fff'; c.fillText(str, x, y);
    c.restore();
    return { x: x - w / 2 - 6, y: y - size * .7, w: w + 12, h: size * 1.4 };
  }
  // Thẻ địa danh: ô trắng chữ đen, chấm nhỏ ở điểm.
  function cityTag(c, str, x, y, { size = 17, alpha = 1, below = true, sub = '' } = {}) {
    str = String(str || '').toUpperCase(); if (!str) return null;
    c.save(); c.globalAlpha *= alpha; setFont(c, size, 800, LABEL, .8); c.textAlign = 'center'; c.textBaseline = 'middle';
    const w = c.measureText(str).width + 18, h = size + 11, bx = x - w / 2, by = below ? y + 12 : y - 12 - h;
    c.shadowColor = 'rgba(0,0,0,.5)'; c.shadowBlur = 10; c.shadowOffsetY = 3; c.fillStyle = '#fff'; c.beginPath(); c.roundRect(bx, by, w, h, 3); c.fill(); c.shadowColor = 'transparent';
    c.fillStyle = INK; c.fillText(str, x, by + h / 2 + 1);
    if (sub) { setFont(c, size * .62, 700, LABEL, .4); c.fillStyle = '#5b606a'; c.fillText(sub, x, by + h + size * .5); }
    c.restore();
    return { x: bx - 4, y: by - 4, w: w + 8, h: h + 8 + (sub ? size * .8 : 0) };
  }
  function dot(c, x, y, r = 5.5, s = 1) {
    c.save(); c.translate(x, y); c.scale(s, s);
    c.fillStyle = '#fff'; c.strokeStyle = INK; c.lineWidth = 2.4; c.beginPath(); c.arc(0, 0, r, 0, TAU); c.fill(); c.stroke();
    c.restore();
  }

  // ---------- Ký hiệu tròn ----------
  function medal(c, x, y, r, { fill = '#1a1d25', ring = GOLD, s = 1, t = 0, pulse = false } = {}) {
    c.save(); c.translate(x, y); c.scale(s, s);
    if (pulse) { const k = (t * .9) % 1; c.strokeStyle = `rgba(255,255,255,${.55 * (1 - k)})`; c.lineWidth = 2.5; c.beginPath(); c.arc(0, 0, r * (1.15 + k * 1.1), 0, TAU); c.stroke(); }
    c.shadowColor = 'rgba(0,0,0,.55)'; c.shadowBlur = 12; c.shadowOffsetY = 4;
    c.fillStyle = fill; c.beginPath(); c.arc(0, 0, r, 0, TAU); c.fill(); c.shadowColor = 'transparent';
    c.strokeStyle = ring; c.lineWidth = Math.max(2, r * .13); c.stroke();
    c.restore();
  }
  function crown(c, x, y, r, s = 1) {
    medal(c, x, y, r, { s });
    c.save(); c.translate(x, y); c.scale(s * r / 20, s * r / 20); c.fillStyle = GOLD; c.strokeStyle = '#7a5a12'; c.lineWidth = 1.2; c.lineJoin = 'round';
    c.beginPath(); c.moveTo(-10, 7); c.lineTo(-12, -6); c.lineTo(-5, 0); c.lineTo(0, -10); c.lineTo(5, 0); c.lineTo(12, -6); c.lineTo(10, 7); c.closePath(); c.fill(); c.stroke();
    c.fillRect(-10, 7, 20, 3.2);
    c.restore();
  }
  function swords(c, x, y, r, s = 1, t = 0) {
    medal(c, x, y, r, { s, ring: '#ff5a4d', t, pulse: true });
    c.save(); c.translate(x, y); c.scale(s * r / 20, s * r / 20); c.strokeStyle = '#fff'; c.lineCap = 'round';
    for (const d of [1, -1]) {
      c.lineWidth = 3.6; c.beginPath(); c.moveTo(-10 * d, -10); c.lineTo(10 * d, 10); c.stroke();                       // lưỡi kiếm
      c.lineWidth = 3; c.beginPath(); c.moveTo(5 * d - 4 * d, 5 + 4); c.lineTo(5 * d + 4 * d, 5 - 4); c.stroke();        // chắn tay
    }
    c.restore();
  }
  // Chữ X đỏ: thua trận, bị phá hủy.
  function crossX(c, x, y, r, s = 1) {
    c.save(); c.translate(x, y); c.scale(s * r / 20, s * r / 20); c.lineCap = 'round';
    c.strokeStyle = '#fff'; c.lineWidth = 13; c.beginPath(); c.moveTo(-11, -11); c.lineTo(11, 11); c.moveTo(11, -11); c.lineTo(-11, 11); c.stroke();
    c.strokeStyle = '#e63946'; c.lineWidth = 8; c.stroke();
    c.restore();
  }
  function shipIcon(c, x, y, r, flip = 1, s = 1) {
    medal(c, x, y, r, { s, ring: '#7ec8ff' });
    c.save(); c.translate(x, y + 1); c.scale(flip * s * r / 20, s * r / 20); c.fillStyle = '#fff';
    c.beginPath(); c.moveTo(-11, 3); c.lineTo(11, 3); c.lineTo(7, 9); c.lineTo(-7, 9); c.closePath(); c.fill();
    c.beginPath(); c.moveTo(0, -11); c.lineTo(9, 0); c.lineTo(0, 0); c.closePath(); c.fill();
    c.beginPath(); c.moveTo(-1.5, -9); c.lineTo(-1.5, 1); c.lineTo(-9, 1); c.closePath(); c.fill();
    c.restore();
  }
  function towerIcon(c, x, y, r, s = 1) {
    medal(c, x, y, r, { s, ring: '#cfd3da' });
    c.save(); c.translate(x, y + 1); c.scale(s * r / 20, s * r / 20); c.fillStyle = '#fff';
    c.fillRect(-9, -3, 18, 12); for (const px of [-9, -3, 3]) c.fillRect(px, -9, 6, 6);
    c.fillStyle = '#1a1d25'; c.beginPath(); c.arc(0, 9, 4.2, Math.PI, 0); c.fill();
    c.restore();
  }
  function pyramidIcon(c, x, y, r, s = 1) {
    medal(c, x, y, r, { s, ring: '#e7c27b' });
    c.save(); c.translate(x, y + 2); c.scale(s * r / 20, s * r / 20); c.fillStyle = '#f2d594';
    c.beginPath(); c.moveTo(0, -11); c.lineTo(12, 9); c.lineTo(-12, 9); c.closePath(); c.fill();
    c.fillStyle = 'rgba(0,0,0,.22)'; c.beginPath(); c.moveTo(0, -11); c.lineTo(12, 9); c.lineTo(0, 9); c.closePath(); c.fill();
    c.restore();
  }
  // Huy hiệu thế lực: vòng trắng, ruột là lá cờ (fill(c, box) do bên gọi cung cấp).
  function crest(c, x, y, r, fill, s = 1) {
    c.save(); c.translate(x, y); c.scale(s, s);
    c.shadowColor = 'rgba(0,0,0,.55)'; c.shadowBlur = 14; c.shadowOffsetY = 5; c.fillStyle = '#fff'; c.beginPath(); c.arc(0, 0, r + 4, 0, TAU); c.fill(); c.shadowColor = 'transparent';
    c.save(); c.beginPath(); c.arc(0, 0, r, 0, TAU); c.clip(); fill(c, { x: -r, y: -r, w: r * 2, h: r * 2, cx: 0, cy: 0 });
    const g = c.createLinearGradient(0, -r, 0, r); g.addColorStop(0, 'rgba(255,255,255,.28)'); g.addColorStop(.5, 'rgba(255,255,255,0)'); g.addColorStop(1, 'rgba(0,0,0,.22)'); c.fillStyle = g; c.fillRect(-r, -r, r * 2, r * 2); c.restore();
    c.restore();
  }

  // ---------- Đường di chuyển: dải trắng viền tối, mũi tên chạy đến đầu ----------
  function routeLine(c, path, head, angle, { ship = false, t = 0, color = '#fff' } = {}) {
    c.save(); c.lineCap = 'round'; c.lineJoin = 'round';
    if (ship) {
      c.strokeStyle = 'rgba(0,0,0,.45)'; c.lineWidth = 9; c.stroke(path);
      c.strokeStyle = color; c.lineWidth = 4.5; c.setLineDash([14, 12]); c.lineDashOffset = -t * 30; c.stroke(path); c.setLineDash([]);
    } else {
      c.strokeStyle = 'rgba(0,0,0,.5)'; c.lineWidth = 15; c.stroke(path);
      c.strokeStyle = color; c.lineWidth = 8; c.stroke(path);
      c.strokeStyle = 'rgba(0,0,0,.22)'; c.lineWidth = 3; c.setLineDash([2, 22]); c.lineDashOffset = -t * 34; c.stroke(path); c.setLineDash([]);
      c.translate(head[0], head[1]); c.rotate(angle);
      c.fillStyle = color; c.strokeStyle = 'rgba(0,0,0,.55)'; c.lineWidth = 5;
      c.beginPath(); c.moveTo(30, 0); c.lineTo(-12, -24); c.lineTo(-3, 0); c.lineTo(-12, 24); c.closePath(); c.stroke(); c.fill();
    }
    c.restore();
  }

  // ---------- Giao diện ----------
  // Viên năm ở đáy khung: nền tối, viền vàng, số vàng.
  function yearPill(c, w, h, label, slide = 1, pop = 0) {
    if (slide <= 0) return;
    c.save(); c.globalAlpha *= slide;
    setFont(c, 40, 900, IMPACT, 1.5); c.textAlign = 'center'; c.textBaseline = 'middle';
    const tw = c.measureText(label).width, pw = Math.max(160, tw + 78), ph = 62, x = w / 2, y = h - 52 - (h > w ? 300 : 0) + (1 - slide) * 40, k = 1 + pop * .08;
    c.translate(x, y); c.scale(k, k);
    c.shadowColor = 'rgba(0,0,0,.6)'; c.shadowBlur = 18; c.shadowOffsetY = 5;
    c.fillStyle = 'rgba(12,14,19,.94)'; c.beginPath(); c.roundRect(-pw / 2, -ph / 2, pw, ph, ph / 2); c.fill(); c.shadowColor = 'transparent';
    const g = c.createLinearGradient(0, -ph / 2, 0, ph / 2); g.addColorStop(0, '#f6d77c'); g.addColorStop(1, GOLD_DEEP);
    c.strokeStyle = g; c.lineWidth = 3; c.stroke();
    c.fillStyle = GOLD; c.fillText(label, 0, 2);
    c.restore();
  }
  // Đầu khung: «3/12» + tên giai đoạn.
  function chapterHead(c, k, n, title, slide = 1) {
    if (slide <= 0) return;
    c.save(); c.globalAlpha *= slide; c.translate(0, (1 - slide) * -30);
    const x = 48, y = 52, tag = `${k}/${n}`;
    setFont(c, 24, 800, LABEL, 1); c.textBaseline = 'middle'; c.textAlign = 'left';
    const tw = c.measureText(tag).width + 30;
    c.shadowColor = 'rgba(0,0,0,.5)'; c.shadowBlur = 12; c.shadowOffsetY = 3; c.fillStyle = 'rgba(12,14,19,.92)'; c.beginPath(); c.roundRect(x, y - 22, tw, 44, 22); c.fill(); c.shadowColor = 'transparent';
    c.strokeStyle = GOLD; c.lineWidth = 2.4; c.stroke(); c.fillStyle = GOLD; c.fillText(tag, x + 15, y + 1);
    if (title) {
      setFont(c, 30, 800, LABEL, 2); c.lineJoin = 'round'; const tx = x + tw + 18;
      c.strokeStyle = 'rgba(0,0,0,.6)'; c.lineWidth = 8; c.strokeText(String(title).toUpperCase(), tx, y + 1);
      c.fillStyle = '#fff'; c.fillText(String(title).toUpperCase(), tx, y + 1);
    }
    c.restore();
  }
  // Phụ đề sáng từng chữ theo giọng đọc (sub = Plan.subtitleAt).
  function subtitle(c, w, h, sub, slide = 1) {
    if (!sub || slide <= 0) return;
    c.save(); c.globalAlpha *= slide;
    const tall = h > w, lift = tall ? 300 : 0;   // khung dọc: phụ đề nâng lên khỏi vùng nút của ứng dụng
    const sc = c.createLinearGradient(0, h - 330 - lift, 0, h - lift * .55); sc.addColorStop(0, 'rgba(0,0,0,0)'); sc.addColorStop(1, 'rgba(0,0,0,.62)'); c.fillStyle = sc; c.fillRect(0, h - 330 - lift, w, 330 + lift);
    setFont(c, 35, 700, LABEL, .2); c.textBaseline = 'alphabetic'; c.textAlign = 'left'; c.lineJoin = 'round';
    const words = sub.chunk.words, maxW = tall ? w - 110 : 1560, space = c.measureText(' ').width, lines = []; let line = [], lw = 0;
    words.forEach((wd, i) => { const ww = c.measureText(wd.w).width; if (line.length && lw + space + ww > maxW) { lines.push({ list: line, w: lw }); line = []; lw = 0; } line.push({ ...wd, i, width: ww }); lw += (line.length > 1 ? space : 0) + ww; });
    if (line.length) lines.push({ list: line, w: lw });
    const lh = 50, y0 = h - 128 - lift - (lines.length - 1) * lh, a = clamp(sub.entered, 0, 1);
    lines.forEach((ln, li) => {
      let px = (w - ln.w) / 2; const py = y0 + li * lh;
      for (const wd of ln.list) {
        const spoken = wd.i < sub.done, cur = wd.i === sub.done;
        c.globalAlpha = slide * a * (spoken || cur ? 1 : .55);
        c.strokeStyle = 'rgba(0,0,0,.75)'; c.lineWidth = 9; c.strokeText(wd.w, px, py);
        c.fillStyle = cur ? GOLD : '#fff'; c.fillText(wd.w, px, py - (cur ? 2 * Math.sin(sub.within * Math.PI) : 0));
        px += wd.width + space;
      }
    });
    c.restore();
  }
  // Vệt tối viền + hạt phim: cả khung có chất phim tài liệu.
  function finish(c, w, h, grainPattern) {
    const g = c.createRadialGradient(w / 2, h / 2, h * .45, w / 2, h / 2, h * 1.08); g.addColorStop(0, 'rgba(0,0,0,0)'); g.addColorStop(1, 'rgba(0,0,0,.5)');
    c.fillStyle = g; c.fillRect(0, 0, w, h);
    if (grainPattern) { c.save(); c.globalAlpha = .035; c.globalCompositeOperation = 'overlay'; c.fillStyle = grainPattern; c.fillRect(0, 0, w, h); c.restore(); }
  }

  return { LABEL, IMPACT, GOLD, GOLD_DEEP, SEA, LAND, INK, flat, main, mix, hexRgb, rgbHex, reliefTile, paintRelief, sea, shelf, hatchPattern, setFont, realmLabel, cityTag, dot, medal, crown, swords, crossX, shipIcon, towerIcon, pyramidIcon, crest, routeLine, yearPill, chapterHead, subtitle, finish };
});
