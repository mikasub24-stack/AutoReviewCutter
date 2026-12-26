// Lớp chữ 2D: số mẹo, bước, đồ cần dùng, số đo, thẻ «WASTE», dấu tích xanh. Không có thanh chạy.
const FONT = 'TipsFont,"Segoe UI",Roboto,Arial,sans-serif';
const ease = k => { const x = Math.max(0, Math.min(1, k)); return x * x * (3 - 2 * x); };
const back = k => { const x = Math.max(0, Math.min(1, k)) - 1; return 1 + x * x * (2.7 * x + 1.7); };

function round(ctx, x, y, w, h, r, fill) { ctx.beginPath(); ctx.roundRect(x, y, w, h, r); ctx.fillStyle = fill; ctx.fill(); }
function lines(ctx, str, max) {
  const out = []; let line = '';
  for (const word of String(str).split(/\s+/)) {
    const next = line ? line + ' ' + word : word;
    if (ctx.measureText(next).width > max && line) { out.push(line); line = word; } else line = next;
  }
  if (line) out.push(line);
  return out;
}
function chipRow(ctx, items, cx, y, size, maxW, s, t) {
  ctx.font = `600 ${size}px ${FONT}`;
  const pad = 20 * s, gap = 12 * s, h = size * 2.1, rows = [[]]; let w = 0;
  items.forEach((text, i) => {
    const iw = ctx.measureText(text).width + pad * 2;
    if (w + iw > maxW && rows[rows.length - 1].length) { rows.push([]); w = 0; }
    rows[rows.length - 1].push({ text, w: iw, i }); w += iw + gap;
  });
  rows.forEach((row, r) => {
    let x = cx - (row.reduce((a, c) => a + c.w + gap, -gap)) / 2;
    for (const chip of row) {
      const k = ease((t - 0.45 - chip.i * 0.18) / 0.3);
      ctx.globalAlpha = k;
      const yy = y + r * (h + gap) + (1 - k) * 18 * s;
      round(ctx, x, yy, chip.w, h, 12 * s, chip.i === 0 && chip.head ? '#f4b41a' : 'rgba(255,252,245,.96)');
      ctx.fillStyle = '#23201c'; ctx.textBaseline = 'middle'; ctx.textAlign = 'center'; ctx.fillText(chip.text, x + chip.w / 2, yy + h / 2 + 1);
      x += chip.w + gap;
    }
  });
  ctx.globalAlpha = 1;
}

export function drawOverlay(ctx, W, H, o) {
  const vertical = H > W, s = Math.min(W, H) / 1080, t = o.local;
  const top = vertical ? 150 * s : 44 * s, left = 44 * s;
  ctx.save();

  // tối nhẹ ở mép để chữ nổi
  const vg = ctx.createRadialGradient(W / 2, H / 2, Math.min(W, H) * 0.42, W / 2, H / 2, Math.max(W, H) * 0.72);
  vg.addColorStop(0, 'rgba(20,10,4,0)'); vg.addColorStop(1, 'rgba(20,10,4,.34)');
  ctx.fillStyle = vg; ctx.fillRect(0, 0, W, H);

  if (o.kind === 'intro' || o.kind === 'outro') {
    const k = back((t - 0.2) / 0.55), size = (vertical ? 84 : 92) * s;
    ctx.globalAlpha = ease((t - 0.15) / 0.3);
    ctx.font = `800 ${size}px ${FONT}`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    const rows = lines(ctx, o.kind === 'intro' ? o.title : o.outroTitle, W * 0.82), h = size * 1.18;
    const boxW = Math.max(...rows.map(r => ctx.measureText(r).width)) + 90 * s, boxH = rows.length * h + 56 * s;
    const cy = vertical ? H * 0.24 : H * 0.22;
    ctx.translate(W / 2, cy); ctx.scale(0.9 + 0.1 * k, 0.9 + 0.1 * k);
    round(ctx, -boxW / 2, -boxH / 2, boxW, boxH, 24 * s, 'rgba(22,18,14,.9)');
    ctx.fillStyle = '#fff'; rows.forEach((r, i) => ctx.fillText(r, 0, -(rows.length - 1) * h / 2 + i * h + 2));
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    if (o.kind === 'outro') chipRow(ctx, ['Subscribe for more woodworking tricks'], W / 2, cy + boxH / 2 + 26 * s, 34 * s, W * 0.9, s, t);
    ctx.restore();
    return;
  }

  // thẻ số mẹo (góc trên trái; lúc mở mẹo thì to ở giữa rồi bay về góc)
  if (o.number) {
    const big = o.kind === 'card' ? 1 - ease((t - 1.9) / 0.6) : 0;
    const k = o.kind === 'card' ? back(t / 0.45) : 1;
    const scale = (1 + big * (vertical ? 0.55 : 0.75)) * s;
    ctx.font = `800 ${34 * s}px ${FONT}`;
    const titleRows = (() => { ctx.font = `800 34px ${FONT}`; return lines(ctx, o.tipTitle, vertical ? 560 : 640); })();
    ctx.font = `800 34px ${FONT}`;
    const tw = Math.max(...titleRows.map(r => ctx.measureText(r).width), 170);
    const w = 92 + tw + 26, h = 40 + titleRows.length * 40 + 6;
    const x = left + (W / 2 - w * scale / 2 - left) * big, y = top + (H * (vertical ? 0.2 : 0.14) - top) * big;
    ctx.save(); ctx.translate(x + w * scale / 2, y + h * scale / 2); ctx.scale(scale * (0.85 + 0.15 * k), scale * (0.85 + 0.15 * k)); ctx.translate(-w / 2, -h / 2);
    round(ctx, 0, 0, w, h, 16, 'rgba(22,18,14,.92)');
    round(ctx, 10, (h - 66) / 2, 66, 66, 12, '#f4b41a');
    ctx.fillStyle = '#1c1710'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.font = `900 44px ${FONT}`; ctx.fillText(String(o.number), 43, h / 2 + 2);
    ctx.textAlign = 'left'; ctx.fillStyle = '#f4b41a'; ctx.font = `700 19px ${FONT}`; ctx.fillText(o.of > 1 ? `TRICK ${o.number} OF ${o.of}` : 'WOODWORKING TRICK', 92, 24);
    ctx.fillStyle = '#fff'; ctx.font = `800 34px ${FONT}`; titleRows.forEach((r, i) => ctx.fillText(r, 92, 55 + i * 40));
    ctx.restore();
  }

  if (o.kind === 'card' && o.need.length) chipRow(ctx, ['YOU NEED', ...o.need], W / 2, H * (vertical ? 0.74 : 0.86), 30 * s, W * 0.9, s, t);

  // nhãn bước
  if (o.kind === 'step' || o.kind === 'why') {
    const k = ease((t - 0.1) / 0.35), size = (vertical ? 44 : 38) * s;
    const tag = o.kind === 'why' ? 'WHY IT WORKS' : o.op === 'check' ? (o.ok ? 'RESULT' : 'AVOID') : `STEP ${o.step}`;
    ctx.font = `800 ${size * 0.66}px ${FONT}`;
    const tagW = ctx.measureText(tag).width + 30 * s;
    ctx.font = `700 ${size}px ${FONT}`;
    const rows = o.label ? lines(ctx, o.label, W * (vertical ? 0.86 : 0.6) - tagW) : [];
    const textW = rows.length ? Math.max(...rows.map(r => ctx.measureText(r).width)) + 34 * s : 0;
    const h = Math.max(1, rows.length) * size * 1.25 + 26 * s;
    const x = vertical ? (W - tagW - textW - 12 * s) / 2 : left, y = H * (vertical ? 0.77 : 1) - (vertical ? 0 : h + 44 * s);
    ctx.globalAlpha = k;
    ctx.translate((1 - k) * -30 * s, 0);
    round(ctx, x, y, tagW + textW + 12 * s, h, 16 * s, 'rgba(22,18,14,.92)');
    round(ctx, x + 8 * s, y + (h - size * 1.3) / 2, tagW, size * 1.3, 10 * s, o.kind === 'step' && o.op === 'check' ? (o.ok ? '#2fae5d' : '#d93a2b') : '#f4b41a');
    ctx.textBaseline = 'middle'; ctx.textAlign = 'center'; ctx.fillStyle = o.op === 'check' ? '#fff' : '#1c1710'; ctx.font = `800 ${size * 0.66}px ${FONT}`; ctx.fillText(tag, x + 8 * s + tagW / 2, y + h / 2 + 1);
    ctx.textAlign = 'left'; ctx.fillStyle = '#fff'; ctx.font = `700 ${size}px ${FONT}`;
    rows.forEach((r, i) => ctx.fillText(r, x + tagW + 26 * s, y + h / 2 - (rows.length - 1) * size * 0.62 + i * size * 1.25 + 1));
    ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.globalAlpha = 1;
  }

  // số đo / thẻ gắn vào vật
  for (const pill of o.pills || []) {
    const k = back(pill.k / 0.4), size = 31 * s * (vertical ? 1.15 : 1);
    if (pill.k <= 0) continue;
    ctx.save(); ctx.translate(pill.x, pill.y); ctx.scale(k, k);
    ctx.font = `800 ${size}px ${FONT}`;
    const w = ctx.measureText(pill.text).width + 32 * s, h = size * 1.7, lift = 56 * s;
    ctx.strokeStyle = pill.bad ? '#d93a2b' : '#f4b41a'; ctx.lineWidth = 4 * s; ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(0, -lift); ctx.stroke();
    ctx.beginPath(); ctx.arc(0, 0, 6 * s, 0, 7); ctx.fillStyle = pill.bad ? '#d93a2b' : '#f4b41a'; ctx.fill();
    round(ctx, -w / 2, -lift - h, w, h, h / 2, pill.bad ? '#d93a2b' : '#f4b41a');
    ctx.fillStyle = pill.bad ? '#fff' : '#1c1710'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillText(pill.text, 0, -lift - h / 2 + 1);
    ctx.restore();
  }

  // dấu tích xanh / gạch đỏ
  if (o.kind === 'step' && o.op === 'check') {
    const k = back((t - 0.5) / 0.45), r = 92 * s;
    if (t > 0.5) {
      const x = W * (vertical ? 0.5 : 0.82), y = H * (vertical ? 0.2 : 0.26);
      ctx.save(); ctx.translate(x, y);
      const ring = (t - 0.55) / 0.6;
      if (ring > 0 && ring < 1) { ctx.beginPath(); ctx.arc(0, 0, r * (1 + ring), 0, 7); ctx.strokeStyle = (o.ok ? 'rgba(47,174,93,' : 'rgba(217,58,43,') + (1 - ring) + ')'; ctx.lineWidth = 12 * s * (1 - ring) + 2; ctx.stroke(); }
      ctx.scale(k, k);
      ctx.beginPath(); ctx.arc(0, 0, r, 0, 7); ctx.fillStyle = o.ok ? '#2fae5d' : '#d93a2b'; ctx.shadowColor = 'rgba(0,0,0,.4)'; ctx.shadowBlur = 30 * s; ctx.fill(); ctx.shadowBlur = 0;
      ctx.strokeStyle = '#fff'; ctx.lineWidth = 22 * s; ctx.lineCap = 'round'; ctx.lineJoin = 'round'; ctx.beginPath();
      if (o.ok) { ctx.moveTo(-r * 0.45, r * 0.02); ctx.lineTo(-r * 0.1, r * 0.36); ctx.lineTo(r * 0.5, -r * 0.3); }
      else { ctx.moveTo(-r * 0.36, -r * 0.36); ctx.lineTo(r * 0.36, r * 0.36); ctx.moveTo(r * 0.36, -r * 0.36); ctx.lineTo(-r * 0.36, r * 0.36); }
      ctx.stroke(); ctx.restore();
    }
  }
  ctx.restore();
}
