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
  const pad = 13 * s, gap = 8 * s, h = size * 1.75, rows = [[]]; let w = 0;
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
      const yy = y + r * (h + gap) + (1 - k) * 12 * s;
      round(ctx, x, yy, chip.w, h, 8 * s, chip.i === 0 && chip.head ? '#f4b41a' : 'rgba(255,252,245,.88)');
      ctx.fillStyle = '#23201c'; ctx.textBaseline = 'middle'; ctx.textAlign = 'center'; ctx.fillText(chip.text, x + chip.w / 2, yy + h / 2 + 1);
      x += chip.w + gap;
    }
  });
  ctx.globalAlpha = 1;
}

export function drawOverlay(ctx, W, H, o) {
  const vertical = H > W, s = Math.min(W, H) / 1080, t = o.local;
  const top = vertical ? 130 * s : 30 * s, left = 30 * s;
  const back0 = 'rgba(22,18,14,.72)';
  ctx.save();

  // tối rất nhẹ ở mép
  const vg = ctx.createRadialGradient(W / 2, H / 2, Math.min(W, H) * 0.48, W / 2, H / 2, Math.max(W, H) * 0.74);
  vg.addColorStop(0, 'rgba(20,10,4,0)'); vg.addColorStop(1, 'rgba(20,10,4,.24)');
  ctx.fillStyle = vg; ctx.fillRect(0, 0, W, H);

  // mở đầu / kết: tên video nhỏ gọn ở phía trên, không che cảnh
  if (o.kind === 'intro' || o.kind === 'outro') {
    const k = back((t - 0.2) / 0.55), size = (vertical ? 54 : 50) * s;
    ctx.globalAlpha = ease((t - 0.15) / 0.3);
    ctx.font = `800 ${size}px ${FONT}`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    const rows = lines(ctx, o.kind === 'intro' ? o.title : o.outroTitle, W * (vertical ? 0.82 : 0.62)), h = size * 1.14;
    const boxW = Math.max(...rows.map(r => ctx.measureText(r).width)) + 40 * s, boxH = rows.length * h + 20 * s;
    const cy = (vertical ? H * 0.14 : H * 0.05) + boxH / 2;
    ctx.translate(W / 2, cy); ctx.scale(0.94 + 0.06 * k, 0.94 + 0.06 * k);
    round(ctx, -boxW / 2, -boxH / 2, boxW, boxH, 14 * s, back0);
    ctx.fillStyle = '#fff'; rows.forEach((r, i) => ctx.fillText(r, 0, -(rows.length - 1) * h / 2 + i * h + 2));
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    if (o.kind === 'outro') chipRow(ctx, ['Subscribe for more tricks'], W / 2, cy + boxH / 2 + 14 * s, 24 * s, W * 0.9, s, t);
    ctx.restore();
    return;
  }

  // tên mẹo: một thẻ nhỏ góc trên trái
  if (o.number) {
    const k = o.kind === 'card' ? back(t / 0.45) : 1;
    const size = (vertical ? 44 : 42) * s, badge = size * 1.62, pad = 10 * s, small = size * 0.46, head = o.of > 1 ? `TRICK ${o.number} OF ${o.of}` : '';
    ctx.font = `800 ${size}px ${FONT}`;
    const rows = lines(ctx, o.tipTitle, (vertical ? 800 : 620) * s), lh = size * 1.18;
    const tw = Math.max(...rows.map(r => ctx.measureText(r).width));
    const w = badge + tw + pad * 4, h = Math.max(badge, rows.length * lh + (head ? small * 1.3 : 0)) + pad * 2, dy = head ? small * 0.65 : 0;
    const x = vertical ? (W - w) / 2 : left;
    ctx.save(); ctx.translate(x, top); ctx.globalAlpha = o.kind === 'card' ? ease(t / 0.3) : 1; ctx.translate((1 - k) * -24 * s, 0);
    round(ctx, 0, 0, w, h, 12 * s, back0);
    round(ctx, pad, (h - badge) / 2, badge, badge, 8 * s, '#f4b41a');
    ctx.fillStyle = '#1c1710'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.font = `900 ${size}px ${FONT}`; ctx.fillText(String(o.number), pad + badge / 2, h / 2 + 1);
    ctx.textAlign = 'left'; ctx.fillStyle = '#fff'; ctx.font = `800 ${size}px ${FONT}`;
    rows.forEach((r, i) => ctx.fillText(r, badge + pad * 2.5, h / 2 + dy - (rows.length - 1) * lh / 2 + i * lh + 1));
    if (head) { ctx.fillStyle = '#f4b41a'; ctx.font = `800 ${small}px ${FONT}`; ctx.fillText(head, badge + pad * 2.5, h / 2 + dy - (rows.length - 1) * lh / 2 - lh * 0.62); }
    ctx.restore();
  }

  if (o.kind === 'card' && o.need.length) chipRow(ctx, o.need, W / 2, H * (vertical ? 0.79 : 0.91), (vertical ? 32 : 29) * s, W * 0.92, s, t);

  // nhãn bước: một dòng ngắn ở đáy (đoạn giải thích chỉ đọc lời, không in chữ)
  if (o.kind === 'step') {
    const k = ease((t - 0.1) / 0.35), size = (vertical ? 44 : 44) * s;
    const tag = o.op === 'check' ? (o.ok ? 'RESULT' : 'AVOID') : `STEP ${o.step}`;
    ctx.font = `800 ${size * 0.72}px ${FONT}`;
    const tagW = ctx.measureText(tag).width + 18 * s;
    ctx.font = `700 ${size}px ${FONT}`;
    const rows = o.label ? lines(ctx, o.label, W * (vertical ? 0.86 : 0.5) - tagW) : [];
    const textW = rows.length ? Math.max(...rows.map(r => ctx.measureText(r).width)) + 22 * s : 0;
    const h = Math.max(1, rows.length) * size * 1.2 + 14 * s, boxW = tagW + textW + 12 * s;
    const x = vertical ? (W - boxW) / 2 : left, y = vertical ? H * 0.79 : H - h - 30 * s;
    ctx.globalAlpha = k;
    ctx.translate((1 - k) * -24 * s, 0);
    round(ctx, x, y, boxW, h, 10 * s, back0);
    round(ctx, x + 6 * s, y + (h - size * 1.12) / 2, tagW, size * 1.12, 6 * s, o.op === 'check' ? (o.ok ? '#2fae5d' : '#d93a2b') : '#f4b41a');
    ctx.textBaseline = 'middle'; ctx.textAlign = 'center'; ctx.fillStyle = o.op === 'check' ? '#fff' : '#1c1710'; ctx.font = `800 ${size * 0.72}px ${FONT}`; ctx.fillText(tag, x + 6 * s + tagW / 2, y + h / 2 + 1);
    ctx.textAlign = 'left'; ctx.fillStyle = '#fff'; ctx.font = `700 ${size}px ${FONT}`;
    rows.forEach((r, i) => ctx.fillText(r, x + tagW + 18 * s, y + h / 2 - (rows.length - 1) * size * 0.6 + i * size * 1.2 + 1));
    ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.globalAlpha = 1;
  }

  // số đo / thẻ gắn vào vật
  for (const pill of o.pills || []) {
    const k = back(pill.k / 0.4), size = (vertical ? 40 : 38) * s;
    if (pill.k <= 0) continue;
    ctx.save(); ctx.translate(pill.x, pill.y); ctx.scale(k, k);
    ctx.font = `800 ${size}px ${FONT}`;
    const w = ctx.measureText(pill.text).width + 22 * s, h = size * 1.55, lift = 38 * s;
    ctx.strokeStyle = pill.bad ? '#d93a2b' : '#f4b41a'; ctx.lineWidth = 3 * s; ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(0, -lift); ctx.stroke();
    ctx.beginPath(); ctx.arc(0, 0, 4.5 * s, 0, 7); ctx.fillStyle = pill.bad ? '#d93a2b' : '#f4b41a'; ctx.fill();
    round(ctx, -w / 2, -lift - h, w, h, h / 2, pill.bad ? '#d93a2b' : '#f4b41a');
    ctx.fillStyle = pill.bad ? '#fff' : '#1c1710'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillText(pill.text, 0, -lift - h / 2 + 1);
    ctx.restore();
  }

  // dấu tích xanh / gạch đỏ
  if (o.kind === 'step' && o.op === 'check') {
    const k = back((t - 0.5) / 0.45), r = (vertical ? 70 : 58) * s;
    if (t > 0.5) {
      const x = W * (vertical ? 0.5 : 0.86), y = H * (vertical ? 0.24 : 0.2);
      ctx.save(); ctx.translate(x, y);
      const ring = (t - 0.55) / 0.6;
      if (ring > 0 && ring < 1) { ctx.beginPath(); ctx.arc(0, 0, r * (1 + ring), 0, 7); ctx.strokeStyle = (o.ok ? 'rgba(47,174,93,' : 'rgba(217,58,43,') + (1 - ring) + ')'; ctx.lineWidth = 10 * s * (1 - ring) + 2; ctx.stroke(); }
      ctx.scale(k, k);
      ctx.beginPath(); ctx.arc(0, 0, r, 0, 7); ctx.fillStyle = o.ok ? '#2fae5d' : '#d93a2b'; ctx.shadowColor = 'rgba(0,0,0,.4)'; ctx.shadowBlur = 22 * s; ctx.fill(); ctx.shadowBlur = 0;
      ctx.strokeStyle = '#fff'; ctx.lineWidth = r * 0.24; ctx.lineCap = 'round'; ctx.lineJoin = 'round'; ctx.beginPath();
      if (o.ok) { ctx.moveTo(-r * 0.45, r * 0.02); ctx.lineTo(-r * 0.1, r * 0.36); ctx.lineTo(r * 0.5, -r * 0.3); }
      else { ctx.moveTo(-r * 0.36, -r * 0.36); ctx.lineTo(r * 0.36, r * 0.36); ctx.moveTo(r * 0.36, -r * 0.36); ctx.lineTo(-r * 0.36, r * 0.36); }
      ctx.stroke(); ctx.restore();
    }
  }
  ctx.restore();
}
