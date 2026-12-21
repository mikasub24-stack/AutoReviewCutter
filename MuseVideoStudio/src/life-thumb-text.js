// Ảnh bìa YouTube của truyện chiến tranh: nền do Muse vẽ (AI), chữ hook do app vẽ lên cho sắc nét: chữ HOA to, dày, viền tối, dòng cuối màu nhấn.
// Dùng chung cho giao diện (life-ui.js) và bài kiểm; chỉ cần một ngữ cảnh canvas 2D, không phụ thuộc Electron.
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
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));

  // Vẽ ảnh phủ kín khung W×H (cắt phần thừa ở giữa), màu đậm hơn một chút để nổi khi thu nhỏ.
  function drawCover(g, img, W, H, grade = true) {
    const iw = img.width || img.naturalWidth, ih = img.height || img.naturalHeight;
    const k = Math.max(W / iw, H / ih), dw = iw * k, dh = ih * k;
    g.save();
    if (grade) g.filter = 'saturate(1.22) contrast(1.1) brightness(1.03)';
    g.drawImage(img, (W - dw) / 2, (H - dh) / 2, dw, dh);
    g.restore();
  }

  // Cỡ chữ lớn nhất vừa khung: theo bề ngang dòng dài nhất, chiều cao cả khối và trần H*0.2 (chữ ít, để hình kể chuyện).
  function fitFont(widthAt100, count, box, H) {
    const bw = box.x1 - box.x0, bh = box.y1 - box.y0;
    return Math.floor(Math.min(bw / Math.max(1, widthAt100) * 100, bh / (Math.max(1, count) * 1.04), H * 0.2));
  }

  // lines: mảng dòng đã ngắt (Plan.thumbLines). Trả về {font, box, lines}.
  function drawHook(g, lines, opts = {}) {
    const W = opts.W || 1920, H = opts.H || 1080, theme = THEMES[((opts.theme || 0) % THEMES.length + THEMES.length) % THEMES.length];
    const family = opts.font || FONT;
    const has = Array.isArray(lines) && lines.length > 0;
    // lớp tối bên trái để chữ luôn đọc được (chỉ khi có chữ), và viền tối quanh khung cho ảnh có chiều sâu
    if (has) {
      const scrim = g.createLinearGradient(0, 0, W * 0.6, 0);
      scrim.addColorStop(0, 'rgba(10,6,3,.55)'); scrim.addColorStop(0.55, 'rgba(10,6,3,.22)'); scrim.addColorStop(1, 'rgba(10,6,3,0)');
      g.fillStyle = scrim; g.fillRect(0, 0, W, H);
    }
    const vg = g.createRadialGradient(W / 2, H / 2, H * 0.45, W / 2, H / 2, H * 1.05);
    vg.addColorStop(0, 'rgba(10,6,3,0)'); vg.addColorStop(1, 'rgba(10,6,3,.45)');
    g.fillStyle = vg; g.fillRect(0, 0, W, H);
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

  return { FONT, THEMES, drawCover, drawHook, fitFont, clamp };
});
