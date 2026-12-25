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


  // ---- Nhân vật 3D của Muse tách nền bằng hai lần dựng cùng góc máy -------------------------------------------------------------------
  // a: ảnh có nhân vật, b: đúng cảnh ấy không có nhân vật (RGBA phẳng, cùng w×h). Chỗ khác nhau của hai ảnh là nhân vật.
  // - ngưỡng tự theo độ nhiễu của chính cặp ảnh (hạt phim, mây, cỏ lay làm hai ảnh lệch nhẹ ở mọi điểm);
  // - bóng đổ của nhân vật xuống đất (tối đều ở cả ba kênh, cùng màu nền) bị loại, người và vũ khí tối màu vẫn giữ;
  // - nối các khe nhỏ, bỏ vết lẻ, lấp lỗ bên trong (áo trùng màu cỏ), thu mép 1 điểm rồi làm mềm.
  // Trả về { alpha: Uint8Array(w*h), coverage, box: [x0,y0,x1,y1] } hoặc null khi hai ảnh giống hệt, khác nhau gần hết khung hoặc không đọc được.
  function diffMatte(a, b, w, h) {
    const n = w * h; if (!(n > 0) || !a || !b || a.length < n * 4 || b.length < n * 4) return null;
    const d = new Uint8Array(n), hist = new Uint32Array(256);
    for (let i = 0, j = 0; i < n; i++, j += 4) {
      const m = Math.min(255, (Math.abs(a[j] - b[j]) + Math.abs(a[j + 1] - b[j + 1]) + Math.abs(a[j + 2] - b[j + 2])) >> 1);   // cộng ba kênh: quân phục xanh trên cỏ xanh vẫn lệch
      d[i] = m; hist[m]++;
    }
    let acc = 0, med = 0; for (let v = 0; v < 256; v++) { acc += hist[v]; if (acc >= n * 0.5) { med = v; break; } }
    const lo = clamp(med * 1.7 + 3, 6, 40);
    let m0 = new Uint8Array(n), strong = 0;
    for (let i = 0, j = 0; i < n; i++, j += 4) {
      if (d[i] < lo) continue;
      const dr = a[j] - b[j], dg = a[j + 1] - b[j + 1], db = a[j + 2] - b[j + 2];
      if (dr <= 0 && dg <= 0 && db <= 0 && b[j] + b[j + 1] + b[j + 2] >= 120) {   // bóng: tối đi theo cùng một tỉ lệ ở cả ba kênh
        const r0 = a[j] / (b[j] + 1), r1 = a[j + 1] / (b[j + 1] + 1), r2 = a[j + 2] / (b[j + 2] + 1), mean = (r0 + r1 + r2) / 3;
        if (mean > 0.4 && Math.max(r0, r1, r2) - Math.min(r0, r1, r2) < 0.11) continue;
      }
      m0[i] = 1; strong++;
    }
    if (strong < n * 0.004) return null;
    m0 = morph(m0, w, h, 2, false); m0 = morph(m0, w, h, 2, true);   // mở: bỏ đốm nhiễu lẻ tẻ (nhỏ hơn 5 điểm)
    m0 = morph(m0, w, h, 3, true); m0 = morph(m0, w, h, 3, false);   // đóng khe: nở rồi co
    // giữ mảng lớn nhất và các mảng không nhỏ hơn 4% của nó (súng, nón rời người)
    const label = new Int32Array(n), queue = new Int32Array(n), sizes = [0];
    let nl = 0;
    for (let s = 0; s < n; s++) {
      if (!m0[s] || label[s]) continue;
      nl++; let qh = 0, qt = 0; queue[qt++] = s; label[s] = nl;
      while (qh < qt) {
        const i = queue[qh++], x = i % w;
        if (x > 0 && m0[i - 1] && !label[i - 1]) { label[i - 1] = nl; queue[qt++] = i - 1; }
        if (x < w - 1 && m0[i + 1] && !label[i + 1]) { label[i + 1] = nl; queue[qt++] = i + 1; }
        if (i >= w && m0[i - w] && !label[i - w]) { label[i - w] = nl; queue[qt++] = i - w; }
        if (i < n - w && m0[i + w] && !label[i + w]) { label[i + w] = nl; queue[qt++] = i + w; }
      }
      sizes[nl] = qt;
    }
    const biggest = Math.max(...sizes), keep = sizes.map(z => z >= Math.max(300, biggest * 0.04));
    if (biggest < n * 0.004) return null;
    const m1 = new Uint8Array(n); for (let i = 0; i < n; i++) if (label[i] && keep[label[i]]) m1[i] = 1;
    // lấp lỗ: vùng 0 không nối được ra mép khung thì nằm trong người
    const out = new Uint8Array(n), q = queue; let qh = 0, qt = 0;
    const seed = i => { if (!m1[i] && !out[i]) { out[i] = 2; q[qt++] = i; } };
    for (let x = 0; x < w; x++) { seed(x); seed((h - 1) * w + x); } for (let y = 0; y < h; y++) { seed(y * w); seed(y * w + w - 1); }
    while (qh < qt) {
      const i = q[qh++], x = i % w;
      if (x > 0) seed(i - 1); if (x < w - 1) seed(i + 1); if (i >= w) seed(i - w); if (i < n - w) seed(i + w);
    }
    let m2 = new Uint8Array(n), cover = 0; for (let i = 0; i < n; i++) if (out[i] !== 2) { m2[i] = 1; cover++; }
    const coverage = cover / n; if (coverage < 0.006 || coverage > 0.62) return null;
    m2 = morph(m2, w, h, 1, false);   // thu mép 1 điểm: bỏ viền lẫn màu nền
    let x0 = w, y0 = h, x1 = -1, y1 = -1;
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) if (m2[y * w + x]) { if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; }
    if (x1 < x0) return null;
    // nhân vật tử tế là một khối đặc: quá rỗng (chỉ còn mảng vụn vì quân phục trùng màu nền) thì bỏ, không ghép hình hỏng
    if (cover / ((x1 - x0 + 1) * (y1 - y0 + 1)) < 0.3 || keep.filter(Boolean).length > 9) return null;
    return { alpha: soften(m2, w, h), coverage, box: [x0, y0, x1, y1] };
  }
  // nở (grow=true) hoặc co (grow=false) mặt nạ nhị phân bán kính r, tách theo hàng rồi cột
  function morph(m, w, h, r, grow) {
    const tmp = new Uint8Array(m.length), out = new Uint8Array(m.length), want = grow ? 1 : 0;
    for (let y = 0; y < h; y++) {
      const row = y * w;
      for (let x = 0; x < w; x++) {
        let hit = !grow;
        const a = Math.max(0, x - r), z = Math.min(w - 1, x + r);
        for (let k = a; k <= z; k++) if (m[row + k] === want) { hit = grow; break; }
        tmp[row + x] = hit ? 1 : 0;
      }
    }
    for (let x = 0; x < w; x++) {
      for (let y = 0; y < h; y++) {
        let hit = !grow;
        const a = Math.max(0, y - r), z = Math.min(h - 1, y + r);
        for (let k = a; k <= z; k++) if (tmp[k * w + x] === want) { hit = grow; break; }
        out[y * w + x] = hit ? 1 : 0;
      }
    }
    return out;
  }
  // mặt nạ nhị phân → độ đục 0..255 với mép mềm khoảng 2 điểm
  function soften(m, w, h) {
    const n = w * h, t = new Uint8Array(n), o = new Uint8Array(n);
    for (let y = 0; y < h; y++) { const row = y * w; for (let x = 0; x < w; x++) { const l = x > 0 ? m[row + x - 1] : 0, c = m[row + x], r = x < w - 1 ? m[row + x + 1] : 0; t[row + x] = (l + c * 2 + r) * 63.75; } }
    for (let x = 0; x < w; x++) for (let y = 0; y < h; y++) { const u = y > 0 ? t[(y - 1) * w + x] : 0, c = t[y * w + x], d = y < h - 1 ? t[(y + 1) * w + x] : 0; o[y * w + x] = (u + c * 2 + d) / 4; }
    return o;
  }

  // Hai ảnh dựng Live3D (có / không có nhân vật) → nhân vật tách nền, cắt sát người, viền sáng mảnh và bóng đổ để rời khỏi nền. { cv, w, h, coverage } hoặc null.
  function makeCutout(imgA, imgB) {
    const w = imgA.width || imgA.naturalWidth, h = imgA.height || imgA.naturalHeight;
    if (!(w > 16 && h > 16) || (imgB.width || imgB.naturalWidth) !== w || (imgB.height || imgB.naturalHeight) !== h) return null;
    const ca = mk(w, h), cb = mk(w, h), ga = ca.getContext('2d'), gb = cb.getContext('2d');
    ga.drawImage(imgA, 0, 0); gb.drawImage(imgB, 0, 0);
    let da, db; try { da = ga.getImageData(0, 0, w, h); db = gb.getImageData(0, 0, w, h); } catch { return null; }
    const mat = diffMatte(da.data, db.data, w, h); if (!mat) return null;
    const px = da.data; for (let i = 0; i < w * h; i++) px[i * 4 + 3] = mat.alpha[i];
    ga.putImageData(da, 0, 0);
    const [x0, y0, x1, y1] = mat.box, cw = x1 - x0 + 1, ch = y1 - y0 + 1, pad = Math.max(8, Math.round(Math.max(cw, ch) * 0.03));
    const out = mk(cw + pad * 2, ch + pad * 2), ox = out.getContext('2d');
    const sil = mk(cw, ch), sx = sil.getContext('2d'); sx.drawImage(ca, x0, y0, cw, ch, 0, 0, cw, ch); sx.globalCompositeOperation = 'source-in'; sx.fillStyle = '#fff4dc'; sx.fillRect(0, 0, cw, ch);
    const rim = Math.max(2, Math.round(Math.max(cw, ch) * 0.0055));
    ox.shadowColor = 'rgba(0,0,0,.5)'; ox.shadowBlur = pad * 0.9; ox.shadowOffsetY = pad * 0.25; ox.drawImage(sil, pad, pad); ox.shadowColor = 'transparent';
    for (let k = 0; k < 16; k++) { const a = k / 16 * Math.PI * 2; ox.drawImage(sil, pad + Math.cos(a) * rim, pad + Math.sin(a) * rim); }
    ox.drawImage(ca, x0, y0, cw, ch, pad, pad, cw, ch);
    return { cv: out, w: out.width, h: out.height, coverage: mat.coverage };
  }

  // Dải cọ đỏ ở đáy ảnh + chữ nghiêng: dòng 1 trắng, dòng 2 vàng. Mép dải lởm chởm như nét cọ khô (ngẫu nhiên cố định theo seed để ảnh không đổi khi vẽ lại).
  function brush(g, x0, y0, x1, y1, seed) {
    let s = (seed * 2654435761 >>> 0) || 1; const rnd = () => { s ^= s << 13; s >>>= 0; s ^= s >>> 17; s ^= s << 5; s >>>= 0; return s / 4294967296; };
    const hgt = y1 - y0, step = Math.max(10, (x1 - x0) / 70), top = [], bot = [];
    for (let x = x0; x <= x1 + step; x += step) { top.push([Math.min(x, x1), y0 + (rnd() - 0.5) * hgt * 0.07 + (x < x0 + (x1 - x0) * 0.05 ? hgt * 0.1 : 0)]); bot.push([Math.min(x, x1), y1 + (rnd() - 0.5) * hgt * 0.06]); }
    g.beginPath(); g.moveTo(top[0][0] + hgt * 0.1, top[0][1]);
    for (const [x, y] of top) g.lineTo(x, y);
    g.lineTo(x1 + hgt * 0.04, (y0 + y1) / 2);
    for (let i = bot.length - 1; i >= 0; i--) g.lineTo(bot[i][0], bot[i][1]);
    g.lineTo(x0 - hgt * 0.03, (y0 + y1) / 2); g.closePath();
    return rnd;
  }
  function drawBanner(g, lines, opts = {}) {
    const W = opts.W || 1920, H = opts.H || 1080, family = opts.font || FONT, has = Array.isArray(lines) && lines.length > 0;
    if (!has) return { font: 0, lines: [], box: null };
    const two = lines.length > 1, bh = H * (two ? 0.27 : 0.17), y1 = H * 1.012, y0 = y1 - bh * 0.985 - H * 0.012, x0 = -W * 0.012, x1 = W * 1.012;
    g.save();
    const rnd = brush(g, x0, y0, x1, y1, (opts.seed || 1) + 7);
    g.shadowColor = 'rgba(0,0,0,.65)'; g.shadowBlur = H * 0.03; g.shadowOffsetY = H * 0.01;
    const fillG = g.createLinearGradient(0, y0, 0, y1); fillG.addColorStop(0, '#e11d22'); fillG.addColorStop(0.55, '#c0141a'); fillG.addColorStop(1, '#8e0b10');
    g.fillStyle = fillG; g.fill(); g.shadowColor = 'transparent';
    g.clip();
    g.globalAlpha = 0.16; g.fillStyle = '#2a0305';
    for (let i = 0; i < 26; i++) { const y = y0 + rnd() * bh, hh = 1 + rnd() * 3; g.fillRect(x0 + rnd() * (x1 - x0) * 0.2, y, (x1 - x0) * (0.4 + rnd() * 0.6), hh); }
    g.globalAlpha = 1; g.restore();
    const boxW = W * 0.9, boxH = bh * 0.8;
    g.save(); g.font = '900 100px ' + family;
    const w100 = Math.max(...lines.map(l => g.measureText(l).width * 1.06)); g.restore();
    const font = Math.floor(Math.min(boxW / Math.max(1, w100) * 100, boxH / (lines.length * 1.06), H * 0.13)), lineH = font * 1.04;
    const cx = W / 2, cy = (y0 + Math.min(y1, H)) / 2, top = cy - lines.length * lineH / 2 + lineH / 2;
    g.save(); g.translate(cx, cy); g.rotate(-0.012); g.translate(-cx, -cy);
    g.font = '900 ' + font + 'px ' + family; g.textBaseline = 'middle'; g.textAlign = 'center'; g.lineJoin = 'round'; g.miterLimit = 2;
    lines.forEach((ln, i) => {
      const y = top + i * lineH; g.save(); g.translate(cx, y); g.transform(1, 0, -0.2, 1, 0, 0);
      g.lineWidth = Math.max(8, font * 0.14); g.strokeStyle = '#1b0505'; g.shadowColor = 'rgba(0,0,0,.55)'; g.shadowBlur = font * 0.1; g.shadowOffsetY = font * 0.05; g.strokeText(ln, 0, 0);
      g.shadowColor = 'transparent'; g.fillStyle = i === lines.length - 1 && two ? '#ffd23f' : '#ffffff'; g.fillText(ln, 0, 0); g.restore();
    });
    g.restore();
    return { font, lines: lines.slice(), box: { x0, y0, x1, y1: Math.min(y1, H) } };
  }

  // Vị trí nhân vật 3D theo từng ảnh (cx: tâm ngang theo bề rộng, h: cao theo khung, base: chân ở đâu theo chiều cao; có thể vượt 1 để cắt chân sau dải chữ).
  // Tay súng ta to ở tiền cảnh bên trái, xe giữa, quân địch phía phải: hệt bố cục ảnh mẫu.
  // Xe đo theo bề ngang (w: theo bề rộng khung) vì thân xe dài; người đo theo chiều cao (h).
  const CUT_LAYOUTS = [
    { hero: { cx: 0.2, h: 1.12, base: 1.16 }, ride: { cx: 0.56, w: 0.4, base: 0.78 }, foe: { cx: 0.87, h: 0.8, base: 1.02 } },
    { ride: { cx: 0.27, w: 0.44, base: 0.78 }, foe: { cx: 0.58, h: 0.5, base: 0.78 }, hero: { cx: 0.83, h: 1.1, base: 1.15 } },
    { ride: { cx: 0.37, w: 0.62, base: 0.9 }, hero: { cx: 0.66, h: 0.5, base: 0.86 }, foe: { cx: 0.86, h: 0.88, base: 1.04 } }
  ];
  // Ghép: nền Muse vẽ (mờ nhẹ) → nhân vật 3D từ xa đến gần (bóng chạm đất, hơi ấm màu) → dải cọ đỏ + chữ. cuts: { hero, ride, foe } = makeCutout hoặc null.
  function composeCut(g, { W = 1920, H = 1080, back, cuts = {}, index = 0, lines = [] } = {}) {
    g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1; g.globalCompositeOperation = 'source-over'; g.clearRect(0, 0, W, H);
    drawCover(g, back, W, H, { blur: 1.6, zoom: 1.05 });
    shade(g, W, H, false);
    const lay = CUT_LAYOUTS[((index || 0) % CUT_LAYOUTS.length + CUT_LAYOUTS.length) % CUT_LAYOUTS.length], placed = [];
    const tall = (who, c) => Math.min(H * 1.25, lay[who].w ? lay[who].w * W * c.h / c.w : lay[who].h * H);
    for (const who of Object.keys(lay).filter(k => cuts[k]).sort((a, b) => tall(a, cuts[a]) - tall(b, cuts[b]))) {
      const c = cuts[who], p = lay[who];
      const hh = tall(who, c), ww = hh * c.w / c.h, x = p.cx * W - ww / 2, y = p.base * H - hh;
      if (p.base < 1) { g.save(); g.filter = 'blur(10px)'; g.fillStyle = 'rgba(0,0,0,.42)'; g.beginPath(); g.ellipse(p.cx * W, p.base * H - hh * 0.02, ww * 0.4, hh * 0.035, 0, 0, Math.PI * 2); g.fill(); g.restore(); }
      g.save(); g.filter = 'saturate(1.08) contrast(1.05)'; g.drawImage(c.cv, x, y, ww, hh); g.restore();
      placed.push({ who, x, y, w: ww, h: hh });
    }
    const text = drawBanner(g, lines, { W, H, seed: (index || 0) + 1 });
    return { placed, text };
  }

  // Ảnh bìa tab «Chiến tranh 2D»: ảnh Muse vẽ trọn (hoặc khung 2D cận cảnh) giữ nguyên nét, không làm mờ; chỉ thêm dải chữ ngắn.
  function composeToon(g, { W = 1920, H = 1080, back, index = 0, lines = [] } = {}) {
    g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1; g.globalCompositeOperation = 'source-over'; g.clearRect(0, 0, W, H);
    drawCover(g, back, W, H, { zoom: 1 });
    const text = drawBanner(g, lines, { W, H, seed: (index || 0) + 1 });
    return { text };
  }

  return { FONT, THEMES, LAYOUTS, CUT_LAYOUTS, drawCover, cutBlack, makeSticker, fitFont, shade, drawHook, compose, diffMatte, makeCutout, drawBanner, composeCut, composeToon, clamp };
});
