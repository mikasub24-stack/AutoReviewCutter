// Ảnh bìa YouTube của truyện chiến tranh, kiểu PHỐI ẢNH: nền minh họa do Muse vẽ (làm mờ nhẹ cho có chiều sâu), nhân vật 2D do Muse vẽ trên nền đen được TÁCH NỀN,
// thêm viền trắng kiểu sticker rồi đặt to ở tiền cảnh; chữ hook ngắn (tối đa 2 dòng) do app vẽ cho sắc nét và sửa được.
// Dùng chung cho giao diện (life-ui.js) và bài kiểm; chỉ cần ngữ cảnh canvas 2D, không phụ thuộc Electron.
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.lifeThumbText = factory();
})(typeof window !== 'undefined' ? window : globalThis, function () {
  'use strict';
  const FONT = '"MapImpact", "LifeImpact", "Arial Black", "Segoe UI Black", Impact, "DejaVu Sans", sans-serif';
  const THEMES = [
    { fill: '#ffffff', accent: '#ffd23f', stroke: '#140b06' },
    { fill: '#ffffff', accent: '#ff7a3d', stroke: '#140b06' },
    { fill: '#fff4d6', accent: '#ffd23f', stroke: '#140b06' }
  ];
  // Vị trí nhân vật cho từng ảnh (cx: tâm ngang theo bề rộng, h: chiều cao theo khung, base: chân đứng ở đâu theo chiều cao, flip: lật ngang). Chữ nằm nửa trái nên nhân vật ở nửa phải.
  const LAYOUTS = [
    { foe: { cx: 0.62, h: 0.58, base: 0.94, flip: true }, hero: { cx: 0.8, h: 0.92, base: 1.0, flip: false } },
    { hero: { cx: 0.64, h: 0.8, base: 0.98, flip: false }, foe: { cx: 0.88, h: 0.66, base: 1.0, flip: true } },
    { foe: { cx: 0.83, h: 0.9, base: 1.0, flip: true }, hero: { cx: 0.6, h: 0.6, base: 0.95, flip: false } }
  ];
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const mk = (w, h) => { const c = document.createElement('canvas'); c.width = w; c.height = h; return c; };

  // Vẽ ảnh phủ kín khung W×H (cắt phần thừa ở giữa), màu đậm hơn một chút để nổi khi thu nhỏ; blur > 0 làm mờ nền cho tiền cảnh tách ra.
  function drawCover(g, img, W, H, opts = {}) {
    const iw = img.width || img.naturalWidth, ih = img.height || img.naturalHeight, zoom = opts.zoom || 1;
    const k = Math.max(W / iw, H / ih) * zoom, dw = iw * k, dh = ih * k;
    g.save();
    g.filter = (opts.blur ? `blur(${opts.blur}px) ` : '') + (opts.grade === false ? '' : 'saturate(1.22) contrast(1.1) brightness(1.03)');
    g.drawImage(img, (W - dw) / 2, (H - dh) / 2, dw, dh);
    g.restore();
  }

  // Tách nền đen đặc của ảnh nhân vật (Muse được dặn vẽ trên nền đen): bỏ vùng tối NỐI LIỀN với bốn mép ảnh, điểm tối bên trong nhân vật (mắt, bóng áo) vẫn đục;
  // sát mép nhân vật chuyển trong suốt mềm để không để quầng đen. data: RGBA phẳng (ImageData.data). Trả về false nếu nền không tối (giữ nguyên ảnh).
  function cutBlack(d, w, h) {
    const n = w * h; if (!(n > 0)) return false;
    const v = new Uint8Array(n); for (let i = 0, j = 0; i < n; i++, j += 4) v[i] = Math.max(d[j], d[j + 1], d[j + 2]);
    const seeds = [];
    for (let x = 0; x < w; x++) { seeds.push(x); seeds.push((h - 1) * w + x); }
    for (let y = 0; y < h; y++) { seeds.push(y * w); seeds.push(y * w + w - 1); }
    const lv = seeds.map(i => v[i]).sort((a, b) => a - b), p85 = lv[Math.floor(lv.length * 0.85)];
    if (p85 > 56) return false;
    const T = clamp(p85 + 16, 26, 64), bg = new Uint8Array(n), q = new Int32Array(n);
    let qh = 0, qt = 0;
    for (const i of seeds) if (v[i] < T && !bg[i]) { bg[i] = 1; q[qt++] = i; }
    while (qh < qt) {
      const i = q[qh++], x = i % w;
      if (x > 0 && !bg[i - 1] && v[i - 1] < T) { bg[i - 1] = 1; q[qt++] = i - 1; }
      if (x < w - 1 && !bg[i + 1] && v[i + 1] < T) { bg[i + 1] = 1; q[qt++] = i + 1; }
      if (i >= w && !bg[i - w] && v[i - w] < T) { bg[i - w] = 1; q[qt++] = i - w; }
      if (i < n - w && !bg[i + w] && v[i + w] < T) { bg[i + w] = 1; q[qt++] = i + w; }
    }
    if (qt < n * 0.08) return false;   // gần như không có nền: không đoán
    for (let i = 0; i < n; i++) {
      const x = i % w;
      if (bg[i]) { d[i * 4 + 3] = 0; continue; }
      const edge = (x > 0 && bg[i - 1]) || (x < w - 1 && bg[i + 1]) || (i >= w && bg[i - w]) || (i < n - w && bg[i + w]);
      if (edge) d[i * 4 + 3] = Math.round(clamp((v[i] - T * 0.5) / (T * 1.2), 0, 1) * 255);
    }
    return true;
  }

  // Ảnh nhân vật → canvas đã tách nền, cắt sát người, thêm viền trắng kiểu sticker và bóng đổ. Trả về { cv, w, h } hoặc null nếu ảnh trống.
  function makeSticker(bmp) {
    const w0 = bmp.width, h0 = bmp.height; if (!(w0 > 8 && h0 > 8)) return null;
    const src = mk(w0, h0), sx = src.getContext('2d'); sx.drawImage(bmp, 0, 0);
    try { const img = sx.getImageData(0, 0, w0, h0); if (cutBlack(img.data, w0, h0)) sx.putImageData(img, 0, 0); } catch { /* không đọc được điểm ảnh: dùng ảnh nguyên */ }
    let x0 = w0, y0 = h0, x1 = -1, y1 = -1;
    try { const d = sx.getImageData(0, 0, w0, h0).data; for (let y = 0; y < h0; y++) for (let x = 0; x < w0; x++) if (d[(y * w0 + x) * 4 + 3] > 24) { if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; } } catch { x0 = 0; y0 = 0; x1 = w0 - 1; y1 = h0 - 1; }
    if (x1 < x0 || y1 < y0) return null;
    const cw = x1 - x0 + 1, ch = y1 - y0 + 1, pad = Math.max(6, Math.round(Math.max(cw, ch) * 0.024)), out = mk(cw + pad * 2, ch + pad * 2), ox = out.getContext('2d');
    const sil = mk(cw, ch), six = sil.getContext('2d'); six.drawImage(src, x0, y0, cw, ch, 0, 0, cw, ch); six.globalCompositeOperation = 'source-in'; six.fillStyle = '#ffffff'; six.fillRect(0, 0, cw, ch);
    for (let k = 0; k < 24; k++) { const a = k / 24 * Math.PI * 2; ox.drawImage(sil, pad + Math.cos(a) * pad * 0.95, pad + Math.sin(a) * pad * 0.95); }
    ox.shadowColor = 'rgba(0,0,0,.4)'; ox.shadowBlur = pad * 1.6; ox.shadowOffsetY = pad * 0.5; ox.drawImage(sil, pad, pad); ox.shadowColor = 'transparent';
    ox.drawImage(src, x0, y0, cw, ch, pad, pad, cw, ch);
    return { cv: out, w: out.width, h: out.height };
  }

  // Cỡ chữ lớn nhất vừa khung: theo bề ngang dòng dài nhất, chiều cao cả khối và trần H*0.2 (chữ ít, để hình kể chuyện).
  function fitFont(widthAt100, count, box, H) {
    const bw = box.x1 - box.x0, bh = box.y1 - box.y0;
    return Math.floor(Math.min(bw / Math.max(1, widthAt100) * 100, bh / (Math.max(1, count) * 1.04), H * 0.2));
  }

  // Lớp tối nhẹ bên trái để chữ đọc được (chỉ khi có chữ) và viền tối quanh khung cho ảnh có chiều sâu.
  function shade(g, W, H, hasText) {
    if (hasText) {
      const scrim = g.createLinearGradient(0, 0, W * 0.6, 0);
      scrim.addColorStop(0, 'rgba(10,6,3,.55)'); scrim.addColorStop(0.55, 'rgba(10,6,3,.22)'); scrim.addColorStop(1, 'rgba(10,6,3,0)');
      g.fillStyle = scrim; g.fillRect(0, 0, W, H);
    }
    const vg = g.createRadialGradient(W / 2, H / 2, H * 0.45, W / 2, H / 2, H * 1.05);
    vg.addColorStop(0, 'rgba(10,6,3,0)'); vg.addColorStop(1, 'rgba(10,6,3,.45)');
    g.fillStyle = vg; g.fillRect(0, 0, W, H);
  }

  // lines: mảng dòng đã ngắt (Plan.thumbLines). opts.shade === false: bỏ qua lớp tối (đã vẽ trước). Trả về {font, box, lines}.
  function drawHook(g, lines, opts = {}) {
    const W = opts.W || 1920, H = opts.H || 1080, theme = THEMES[((opts.theme || 0) % THEMES.length + THEMES.length) % THEMES.length];
    const family = opts.font || FONT, has = Array.isArray(lines) && lines.length > 0;
    if (opts.shade !== false) shade(g, W, H, has);
    if (!has) return { font: 0, lines: [], box: null };
    const box = { x0: W * 0.045, x1: W * 0.5, y0: H * 0.1, y1: H * 0.9 };
    g.save(); g.font = '900 100px ' + family;
    const w100 = Math.max(...lines.map(l => g.measureText(l).width)); g.restore();
    const font = fitFont(w100, lines.length, box, H), lineH = font * 1.02;
    const cx = (box.x0 + box.x1) / 2, cy = (box.y0 + box.y1) / 2, top = cy - lines.length * lineH / 2 + lineH / 2;
    g.save();
    g.translate(cx, cy); g.rotate(-0.03); g.translate(-cx, -cy);
    g.font = '900 ' + font + 'px ' + family; g.textBaseline = 'middle'; g.textAlign = 'left'; g.lineJoin = 'round'; g.miterLimit = 2;
    lines.forEach((ln, i) => {
      const y = top + i * lineH, x = box.x0 + 8;
      g.lineWidth = Math.max(12, font * 0.17); g.strokeStyle = theme.stroke;
      g.shadowColor = 'rgba(0,0,0,.6)'; g.shadowBlur = font * 0.14; g.shadowOffsetY = font * 0.07;
      g.strokeText(ln, x, y);
      g.shadowColor = 'transparent';
      g.fillStyle = i === lines.length - 1 ? theme.accent : theme.fill;
      g.fillText(ln, x, y);
    });
    g.restore();
    return { font, lines: lines.slice(), box };
  }

  // Ghép ảnh bìa: nền (mờ nhẹ) → quầng sáng + nhân vật sticker (phe địch phía sau nhỏ hơn, phe ta to ở tiền cảnh) → lớp tối → chữ.
  // chars: { hero, foe } mỗi cái là kết quả makeSticker hoặc null; thiếu nhân vật thì chỉ có nền + chữ.
  function compose(g, { W = 1920, H = 1080, back, chars = {}, index = 0, lines = [] } = {}) {
    g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1; g.globalCompositeOperation = 'source-over'; g.clearRect(0, 0, W, H);
    drawCover(g, back, W, H, { blur: 2.2, zoom: 1.06 });
    const lay = LAYOUTS[((index || 0) % LAYOUTS.length + LAYOUTS.length) % LAYOUTS.length], placed = [];
    shade(g, W, H, lines.length > 0);
    const order = Object.keys(lay).sort((a, b) => lay[a].h - lay[b].h);   // nhỏ (xa) vẽ trước, to (gần) vẽ sau
    for (const who of order) {
      const c = chars[who], p = lay[who]; if (!c) continue;
      const hh = p.h * H, ww = hh * c.w / c.h, x = p.cx * W - ww / 2, y = p.base * H - hh;
      const glow = g.createRadialGradient(p.cx * W, y + hh * 0.5, hh * 0.1, p.cx * W, y + hh * 0.5, hh * 0.75);
      glow.addColorStop(0, 'rgba(255,214,120,.38)'); glow.addColorStop(1, 'rgba(255,214,120,0)');
      g.fillStyle = glow; g.fillRect(p.cx * W - hh, y - hh * 0.25, hh * 2, hh * 1.5);
      g.save();
      if (p.flip) { g.translate(x + ww, 0); g.scale(-1, 1); g.drawImage(c.cv, 0, y, ww, hh); } else g.drawImage(c.cv, x, y, ww, hh);
      g.restore();
      placed.push({ who, x, y, w: ww, h: hh });
    }
    const r = drawHook(g, lines, { theme: index, W, H, shade: false });
    return { placed, text: r };
  }

  return { FONT, THEMES, LAYOUTS, drawCover, cutBlack, makeSticker, fitFont, shade, drawHook, compose, clamp };
});
