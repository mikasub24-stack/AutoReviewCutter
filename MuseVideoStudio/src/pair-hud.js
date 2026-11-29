// Tab «So sánh song song»: vẽ lớp chữ / đồ họa phủ lên video bằng canvas (chạy trong cửa sổ ẩn hoặc trình duyệt kiểm thử).
// Mỗi lớp là một PNG trong suốt, ffmpeg phủ lên hai clip: nền chung (nhãn hai bên, đường chia), huy hiệu mốc + tiến độ,
// phụ đề, thanh pin của từng bên (chuỗi khung để pin tụt dần), thẻ mở đầu và thẻ bài học.
// `geometry(layout)` dùng chung với bộ dựng (Node) để đặt đúng vị trí từng lớp.
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.PairHud = factory();
})(typeof window !== 'undefined' ? window : globalThis, function () {
  'use strict';
  // Baloo 2 (đi kèm app) vẽ chữ Latinh, tiếng Việt và Devanagari; các chữ khác (Nga, Hy Lạp, Ả Rập, Thái, Nhật, Hàn, Trung) lấy font có sẵn của hệ điều hành.
  const FALLBACK = '"Segoe UI", "Leelawadee UI", "Nirmala UI", "Microsoft YaHei UI", "Yu Gothic UI", "Malgun Gothic", "Noto Sans", "Noto Sans CJK SC", "Noto Sans Thai", "Noto Sans Arabic", system-ui, sans-serif';
  const FONT = `"PairRound", "Baloo 2", ${FALLBACK}`;
  // Chế độ khí tài dùng Inter (đi kèm app, giấy phép OFL): nét thẳng, số rõ, đủ chữ Việt / Latinh / Cyrillic / Hy Lạp.
  const FONT_GEAR = `"PairSpec", "Inter", ${FALLBACK}`;
  const SIDE_LIFE = {
    L: { a: '#ffb347', b: '#ff4d6d', glow: 'rgba(255,110,70,.65)', soft: 'rgba(255,120,80,.18)' },
    R: { a: '#37e8cf', b: '#3b8dff', glow: 'rgba(60,200,255,.6)', soft: 'rgba(60,200,255,.16)' }
  };
  // Chế độ khí tài: bảng thông số phẳng (không bóng sáng, không chuyển màu): hổ phách (trái) và xanh thép (phải) trên nền than chì.
  const SIDE_GEAR = {
    L: { a: '#e8a53a', b: '#b9741a', glow: 'rgba(0,0,0,0)', soft: 'rgba(232,165,58,.16)' },
    R: { a: '#5aa9e8', b: '#2b6cb0', glow: 'rgba(0,0,0,0)', soft: 'rgba(90,169,232,.16)' }
  };
  const INK = { panel: 'rgba(10,14,20,', line: 'rgba(255,255,255,.18)', text: '#f3f5f8', dim: '#a2adbb', mute: '#78838f', track: 'rgba(255,255,255,.14)', lose: '#7b8793' };
  const SIDE = { L: { ...SIDE_LIFE.L }, R: { ...SIDE_LIFE.R } };   // đối tượng này được xuất ra ngoài nên chỉ sửa tại chỗ, không thay mới
  let gear = false;
  function setTheme(mode) {
    gear = mode === 'gear';
    for (const k of ['L', 'R']) Object.assign(SIDE[k], (gear ? SIDE_GEAR : SIDE_LIFE)[k]);
  }
  const METER_FPS = 10, METER_HOLD = 4, METER_MOVE = 20;   // 0,4 giây đứng yên rồi 2 giây chạy
  const METER_FRAMES = METER_HOLD + METER_MOVE;
  const clamp = (n, lo, hi) => Math.min(hi, Math.max(lo, n));

  function geometry(layout) {
    if (layout === 'stack') {
      return {
        layout: 'stack', W: 1080, H: 1920,
        half: { L: { x: 0, y: 0, w: 1080, h: 960 }, R: { x: 0, y: 960, w: 1080, h: 960 } },
        label: { L: { cx: 540, cy: 62, maxW: 940 }, R: { cx: 540, cy: 1040, maxW: 940 } },
        meter: { L: { x: 24, y: 806, w: 1032, h: 132 }, R: { x: 24, y: 1632, w: 1032, h: 132 } },
        caption: { x: 34, y: 1762, w: 1012, h: 156 },
        tag: { x: 0, y: 900, w: 1080, h: 120 }
      };
    }
    return {
      layout: 'side', W: 1920, H: 1080,
      half: { L: { x: 0, y: 0, w: 960, h: 1080 }, R: { x: 960, y: 0, w: 960, h: 1080 } },
      label: { L: { cx: 480, cy: 62, maxW: 640 }, R: { cx: 1440, cy: 62, maxW: 640 } },
      meter: { L: { x: 32, y: 774, w: 896, h: 136 }, R: { x: 992, y: 774, w: 896, h: 136 } },
      caption: { x: 94, y: 904, w: 1732, h: 156 },
      tag: { x: 800, y: 0, w: 320, h: 1080 }
    };
  }

  // ---------- Công cụ vẽ ----------
  let geo = geometry('side'), spec = { title: '', left: '', right: '', meter: '', verdict: '', total: 1, lang: 'en', tagline: 'ONE PERSON · TWO PATHS', lessonsTitle: 'WHAT TO TAKE AWAY', tally: null, wonLabel: '' };
  function canvas(w, h) {
    const c = document.createElement('canvas');
    c.width = w; c.height = h;
    const ctx = c.getContext('2d');
    ctx.textBaseline = 'alphabetic'; ctx.lineJoin = 'round'; ctx.lineCap = 'round';
    return { c, ctx };
  }
  const png = c => c.toDataURL('image/png');
  const rr = (ctx, x, y, w, h, r) => { ctx.beginPath(); ctx.roundRect(x, y, w, h, Math.min(r, w / 2, h / 2)); };
  const plate = (ctx, x, y, w, h, r) => { if (gear) rr(ctx, x, y, w, h, 3); else rr(ctx, x, y, w, h, r); };
  // Khí tài chỉ nhúng 3 độ đậm (500 / 700 / 800): các độ đậm khác quy về độ gần nhất.
  const gearWeight = w => w >= 800 ? 800 : w >= 600 ? 700 : 500;
  const font = (weight, size) => gear ? `${gearWeight(weight)} ${Math.round(size)}px ${FONT_GEAR}` : `${weight} ${Math.round(size)}px ${FONT}`;
  // Chữ in hoa giãn chữ (chỉ khí tài); trả lại về 0 sau khi vẽ.
  const tracked = (ctx, px, fn) => { const had = 'letterSpacing' in ctx; if (had) ctx.letterSpacing = px + 'px'; try { return fn(); } finally { if (had) ctx.letterSpacing = '0px'; } };
  const lerp = (a, b, t) => a + (b - a) * t;
  const ease = t => 1 - Math.pow(1 - clamp(t, 0, 1), 3);

  function fitSize(ctx, text, weight, size, maxW, min = 16) {
    let s = size;
    ctx.font = font(weight, s);
    while (s > min && ctx.measureText(text).width > maxW) { s -= 2; ctx.font = font(weight, s); }
    return s;
  }
  // Chữ tượng hình / chữ Thái không có dấu cách giữa các từ: tách theo từng ký tự; chữ có dấu cách thì tách theo từ (từ quá dài cũng tách theo ký tự).
  const NO_SPACE = /[\u0e00-\u0e7f\u3000-\u30ff\u3400-\u9fff\uac00-\ud7af\uff00-\uffef]/;
  function tokensOf(ctx, text, maxW) {
    const out = [];
    String(text).split(/\s+/).filter(Boolean).forEach((w, i) => {
      if (NO_SPACE.test(w) || ctx.measureText(w).width > maxW * .8) Array.from(w).forEach((ch, k) => out.push({ t: ch, sp: k === 0 && i > 0 }));
      else out.push({ t: w, sp: i > 0 });
    });
    return out;
  }
  // Chia chữ thành tối đa maxLines dòng, thu nhỏ cỡ chữ đến khi vừa; dòng cuối quá ngắn thì chia lại cho đều.
  function wrapText(ctx, text, weight, size, maxW, maxLines, min = 20) {
    const full = String(text).replace(/\s+/g, ' ').trim();
    const greedy = limit => {
      const lines = [];
      let line = '';
      for (const tok of tokensOf(ctx, full, maxW)) {
        const next = line ? line + (tok.sp ? ' ' : '') + tok.t : tok.t;
        if (line && ctx.measureText(next).width > limit) { lines.push(line); line = tok.t; } else line = next;
      }
      if (line) lines.push(line);
      return lines;
    };
    const fits = lines => lines.every(l => ctx.measureText(l).width <= maxW + 1);
    for (let s = size; s >= min; s -= 2) {
      ctx.font = font(weight, s);
      let lines = greedy(maxW);
      if (lines.length > maxLines || !fits(lines)) continue;
      if (lines.length > 1) {
        const total = ctx.measureText(full).width;
        for (let k = 1; k <= 6; k++) {
          const balanced = greedy(Math.min(maxW, total / lines.length * (1 + k * .04)));
          if (balanced.length <= lines.length && fits(balanced)) { lines = balanced; break; }
        }
      }
      return { lines, size: s };
    }
    ctx.font = font(weight, min);
    const lines = greedy(maxW);
    while (lines.length > maxLines) { const last = lines.pop(); lines[lines.length - 1] += ' ' + last; }
    return { lines, size: min };
  }
  const PAD = 16;   // lề trong của dải meter / phụ đề để bóng đổ không bị cắt
  // Khí tài: tấm phẳng màu than chì, viền mảnh, không chuyển màu, không vệt sáng.
  const flatPanel = (ctx, x, y, w, h, { alpha = .86, edge = INK.line, lineWidth = 1.5 } = {}) => {
    ctx.save();
    ctx.shadowColor = 'rgba(0,0,0,.35)'; ctx.shadowBlur = 10; ctx.shadowOffsetY = 3;
    plate(ctx, x, y, w, h, 3); ctx.fillStyle = `${INK.panel}${alpha})`; ctx.fill();
    ctx.restore();
    ctx.save(); plate(ctx, x + lineWidth / 2, y + lineWidth / 2, w - lineWidth, h - lineWidth, 3); ctx.strokeStyle = edge; ctx.lineWidth = lineWidth; ctx.stroke(); ctx.restore();
  };
  const glass = (ctx, x, y, w, h, r, { alpha = .6, edge = .16, blur = 28, drop = 8 } = {}) => {
    if (gear) { flatPanel(ctx, x, y, w, h, { alpha: Math.min(.94, alpha + .26) }); return; }
    ctx.save();
    ctx.shadowColor = 'rgba(0,0,0,.45)'; ctx.shadowBlur = blur; ctx.shadowOffsetY = drop;
    plate(ctx, x, y, w, h, r);
    const g = ctx.createLinearGradient(0, y, 0, y + h);
    g.addColorStop(0, `rgba(22,28,46,${alpha})`); g.addColorStop(1, `rgba(8,11,22,${Math.min(.92, alpha + .14)})`);
    ctx.fillStyle = g; ctx.fill();
    ctx.restore();
    ctx.save();
    plate(ctx, x + .75, y + .75, w - 1.5, h - 1.5, r);
    ctx.strokeStyle = `rgba(255,255,255,${edge})`; ctx.lineWidth = 1.5; ctx.stroke();
    // vệt sáng mảnh ở mép trên cho cảm giác kính
    const shine = ctx.createLinearGradient(x, y, x + w, y);
    shine.addColorStop(0, 'rgba(255,255,255,0)'); shine.addColorStop(.5, 'rgba(255,255,255,.28)'); shine.addColorStop(1, 'rgba(255,255,255,0)');
    ctx.beginPath(); ctx.moveTo(x + r, y + 1.2); ctx.lineTo(x + w - r, y + 1.2); ctx.strokeStyle = shine; ctx.lineWidth = 2; ctx.stroke();
    ctx.restore();
  };
  const textShadow = (ctx, blur = 10, a = .55) => { ctx.shadowColor = `rgba(0,0,0,${a})`; ctx.shadowBlur = blur; ctx.shadowOffsetY = 2; };

  // Chữ trong viên thuốc có nền gradient của một bên.
  // Khí tài: bảng tên phẳng: nền than chì, vạch màu của bên ở mép trái, chữ trắng in hoa giãn nhẹ.
  function nameplate(ctx, text, { cx, cy, maxW, side, size = 34, height = 64, weight = 800 }) {
    const bar = Math.max(8, Math.round(height * .12)), pad = Math.round(height * .46), track = Math.max(1, size * .04);
    return tracked(ctx, track, () => {
      const s = fitSize(ctx, text, weight, size * .94, maxW - pad * 2 - bar, 18);
      const w = Math.min(maxW, ctx.measureText(text).width + pad * 2 + bar), x = cx - w / 2, y = cy - height / 2;
      flatPanel(ctx, x, y, w, height, { alpha: .88 });
      ctx.fillStyle = SIDE[side].a; ctx.fillRect(x, y, bar, height);
      ctx.font = font(weight, s); ctx.fillStyle = INK.text; ctx.textAlign = 'center';
      ctx.fillText(text, x + bar + (w - bar) / 2, cy + s * .35);
      return { x, y, w, h: height };
    });
  }
  function capsule(ctx, text, o) {
    if (gear) return nameplate(ctx, text, o);
    const { cx, cy, maxW, side, size = 34, height = 64, weight = 800 } = o;
    const s = fitSize(ctx, text, weight, size, maxW - 70, 18);
    const w = Math.min(maxW, ctx.measureText(text).width + 70), x = cx - w / 2, y = cy - height / 2, col = SIDE[side];
    ctx.save();
    ctx.shadowColor = col.glow; ctx.shadowBlur = 26;
    plate(ctx, x, y, w, height, height / 2);
    const g = ctx.createLinearGradient(x, y, x + w, y + height);
    g.addColorStop(0, col.a); g.addColorStop(1, col.b);
    ctx.fillStyle = g; ctx.fill();
    ctx.restore();
    ctx.save();
    rr(ctx, x + 1, y + 1, w - 2, height / 2, height / 2); ctx.fillStyle = 'rgba(255,255,255,.16)'; ctx.fill();   // phản chiếu nửa trên
    ctx.font = font(weight, s); ctx.fillStyle = '#fff'; ctx.textAlign = 'center'; textShadow(ctx, 8, .45);
    ctx.fillText(text, cx, cy + s * .34);
    ctx.restore();
    return { x, y, w, h: height };
  }

  // Dấu ✓ xanh (bên đúng / nên) hoặc ✗ đỏ (bên sai / không nên): vòng tròn viền trắng, dấu vẽ bằng nét nên không phụ thuộc font.
  function verdictBadge(ctx, cx, cy, r, good) {
    const c1 = good ? '#5cf7b4' : '#ff6b7d', c2 = good ? '#0f9d62' : '#c9102c', glow = good ? 'rgba(40,230,150,.85)' : 'rgba(255,50,80,.85)';
    ctx.save();
    ctx.shadowColor = glow; ctx.shadowBlur = r * .55;
    const g = ctx.createLinearGradient(cx, cy - r, cx, cy + r); g.addColorStop(0, c1); g.addColorStop(1, c2);
    ctx.fillStyle = g; ctx.beginPath(); ctx.arc(cx, cy, r, 0, Math.PI * 2); ctx.fill();
    ctx.shadowBlur = 0; ctx.lineWidth = Math.max(3, r * .09); ctx.strokeStyle = '#fff'; ctx.stroke();
    ctx.lineWidth = r * .24; ctx.lineCap = 'round'; ctx.lineJoin = 'round';
    ctx.shadowColor = 'rgba(0,0,0,.35)'; ctx.shadowBlur = r * .1; ctx.shadowOffsetY = r * .04;
    ctx.beginPath();
    if (good) { ctx.moveTo(cx - r * .42, cy + r * .02); ctx.lineTo(cx - r * .1, cy + r * .34); ctx.lineTo(cx + r * .46, cy - r * .3); }
    else { const d = r * .34; ctx.moveTo(cx - d, cy - d); ctx.lineTo(cx + d, cy + d); ctx.moveTo(cx + d, cy - d); ctx.lineTo(cx - d, cy + d); }
    ctx.stroke();
    ctx.restore();
  }

  // ---------- Nền chung ----------
  function drawBase() {
    const { W, H } = geo, { c, ctx } = canvas(W, H);
    const top = ctx.createLinearGradient(0, 0, 0, geo.layout === 'stack' ? 240 : 230);
    top.addColorStop(0, gear ? 'rgba(0,0,0,.5)' : 'rgba(0,0,0,.62)'); top.addColorStop(1, 'rgba(0,0,0,0)');
    ctx.fillStyle = top; ctx.fillRect(0, 0, W, geo.layout === 'stack' ? 240 : 230);
    const bottomH = geo.layout === 'stack' ? 420 : 400;
    const bot = ctx.createLinearGradient(0, H - bottomH, 0, H);
    bot.addColorStop(0, 'rgba(0,0,0,0)'); bot.addColorStop(1, 'rgba(0,0,0,.68)');
    ctx.fillStyle = bot; ctx.fillRect(0, H - bottomH, W, bottomH);
    if (geo.layout === 'stack') {
      const mid = ctx.createLinearGradient(0, 940, 0, 980);
      mid.addColorStop(0, 'rgba(0,0,0,0)'); mid.addColorStop(.5, 'rgba(0,0,0,.45)'); mid.addColorStop(1, 'rgba(0,0,0,0)');
      ctx.fillStyle = mid; ctx.fillRect(0, 930, W, 60);
    }
    // đường chia mờ (phần sáng lên theo tiến độ nằm ở lớp huy hiệu)
    ctx.save();
    if (gear) ctx.strokeStyle = 'rgba(255,255,255,.55)', ctx.lineWidth = 2;   // vạch chia phẳng, không quầng sáng
    else ctx.strokeStyle = 'rgba(255,255,255,.5)', ctx.lineWidth = 3, ctx.shadowColor = 'rgba(255,255,255,.45)', ctx.shadowBlur = 18;
    ctx.beginPath();
    if (geo.layout === 'stack') { ctx.moveTo(0, 960); ctx.lineTo(W, 960); } else { ctx.moveTo(W / 2, 0); ctx.lineTo(W / 2, H); }
    ctx.stroke();
    ctx.restore();
    for (const side of ['L', 'R']) {
      const o = geo.label[side], text = side === 'L' ? spec.left : spec.right;
      if (!spec.verdict) { capsule(ctx, text, { ...o, side }); continue; }
      // có kết luận: nhãn + dấu ✓ / ✗ đứng cạnh nhau, cả nhóm căn giữa như nhãn cũ
      const r = 34, gap = 14, maxW = o.maxW - 2 * r - gap;
      fitSize(ctx, text, 800, 34, maxW - 70, 18);
      const w = Math.min(maxW, ctx.measureText(text).width + 70), cx = o.cx - (w + gap + 2 * r) / 2 + w / 2;
      capsule(ctx, text, { cx, cy: o.cy, maxW, side });
      verdictBadge(ctx, cx + w / 2 + gap + r, o.cy, r, spec.verdict === side);
    }
    return png(c);
  }

  // ---------- Huy hiệu mốc + tiến độ (dải đặt trên đường chia) ----------
  // Khí tài: vạch tiến độ trắng phẳng, thẻ mốc chữ nhật viền trắng, bộ đếm «02 / 08».
  function drawTagGear(number, label) {
    const { w, h } = geo.tag, { c, ctx } = canvas(w, h), frac = clamp(number / Math.max(1, spec.total), 0, 1), stack = geo.layout === 'stack';
    ctx.save(); ctx.strokeStyle = '#fff'; ctx.lineWidth = 4; ctx.lineCap = 'butt';
    ctx.beginPath();
    if (stack) { ctx.moveTo(0, h / 2); ctx.lineTo(w * frac, h / 2); } else { ctx.moveTo(w / 2, 0); ctx.lineTo(w / 2, h * frac); }
    ctx.stroke(); ctx.restore();
    const cx = w / 2, cy = stack ? h / 2 : 62, bh = 58;
    const bw = tracked(ctx, 1.6, () => {
      const s = fitSize(ctx, label, 800, 30, w - 120, 18), bw = Math.min(w - 40, Math.max(150, ctx.measureText(label).width + 60));
      flatPanel(ctx, cx - bw / 2, cy - bh / 2, bw, bh, { alpha: .94, edge: 'rgba(255,255,255,.6)', lineWidth: 2 });
      ctx.font = font(800, s); ctx.fillStyle = INK.text; ctx.textAlign = 'center';
      ctx.fillText(label, cx, cy + s * .35);
      return bw;
    });
    const counter = `${String(number).padStart(2, '0')} / ${String(spec.total).padStart(2, '0')}`;
    ctx.save(); ctx.font = font(700, 22);
    const pw = Math.ceil(ctx.measureText(counter).width) + 26, px = stack ? cx + bw / 2 + 8 : cx - pw / 2, py = stack ? cy - 16 : cy + bh / 2 + 6;
    flatPanel(ctx, px, py, pw, 34, { alpha: .9 });
    ctx.fillStyle = INK.text; ctx.textAlign = 'center'; ctx.fillText(counter, px + pw / 2, py + 24);
    ctx.restore();
    return png(c);
  }
  function drawTag(number, label) {
    if (gear) return drawTagGear(number, label);
    const { w, h } = geo.tag, { c, ctx } = canvas(w, h), frac = clamp(number / Math.max(1, spec.total), 0, 1);
    const stack = geo.layout === 'stack';
    // phần đường chia đã đi qua: sáng và có ánh
    ctx.save();
    ctx.lineWidth = 6; ctx.shadowColor = 'rgba(255,214,102,.9)'; ctx.shadowBlur = 16;
    const grad = stack ? ctx.createLinearGradient(0, 0, w, 0) : ctx.createLinearGradient(0, 0, 0, h);
    grad.addColorStop(0, '#ffd166'); grad.addColorStop(1, '#ff9f1c');
    ctx.strokeStyle = grad;
    ctx.beginPath();
    if (stack) { ctx.moveTo(0, h / 2); ctx.lineTo(w * frac, h / 2); } else { ctx.moveTo(w / 2, 0); ctx.lineTo(w / 2, h * frac); }
    ctx.stroke();
    ctx.restore();
    // huy hiệu
    const cx = stack ? w / 2 : w / 2, cy = stack ? h / 2 : 62, bh = 62;
    const s = fitSize(ctx, label, 800, 32, w - 120, 18), bw = Math.min(w - 40, Math.max(150, ctx.measureText(label).width + 64));
    ctx.save();
    ctx.shadowColor = 'rgba(255,170,40,.85)'; ctx.shadowBlur = 28;
    plate(ctx, cx - bw / 2, cy - bh / 2, bw, bh, bh / 2);
    const g = ctx.createLinearGradient(0, cy - bh / 2, 0, cy + bh / 2);
    g.addColorStop(0, '#ffe08a'); g.addColorStop(1, '#ff9f1c');
    ctx.fillStyle = g; ctx.fill();
    ctx.restore();
    ctx.save();
    ctx.font = font(800, s); ctx.textAlign = 'center'; ctx.fillStyle = '#3a2200';
    ctx.fillText(label, cx, cy + s * .34);
    ctx.restore();
    // đếm mốc nhỏ: dưới huy hiệu (hai cột) hoặc bên phải huy hiệu (hai tầng, dưới huy hiệu là nhãn bên dưới)
    ctx.save();
    ctx.font = font(700, 22);
    ctx.fillStyle = 'rgba(255,255,255,.92)'; textShadow(ctx, 8, .8);
    if (stack) { ctx.textAlign = 'left'; ctx.fillText(`${number}/${spec.total}`, cx + bw / 2 + 18, cy + 8); }
    else { ctx.textAlign = 'center'; ctx.fillText(`${number}/${spec.total}`, cx, cy + bh / 2 + 28); }
    ctx.restore();
    return png(c);
  }

  // ---------- Phụ đề ----------
  function drawCaption(text) {
    const W0 = geo.caption.w, H0 = geo.caption.h, { c, ctx } = canvas(W0, H0), w = W0 - 2 * PAD, h = H0 - 2 * PAD;
    ctx.translate(PAD, PAD);
    glass(ctx, 0, 0, w, h, 36, { alpha: .62, blur: 14, drop: 4 });
    const { lines, size } = wrapText(ctx, String(text || ''), 800, geo.layout === 'stack' ? 40 : 44, w - 130, 2, 24);
    ctx.save();
    ctx.font = font(gear ? 700 : 800, size); ctx.textAlign = 'center'; ctx.fillStyle = gear ? INK.text : '#fff'; if (!gear) textShadow(ctx, 6, .5);
    const lh = size * 1.12, y0 = h / 2 - ((lines.length - 1) * lh) / 2 + size * .33;
    lines.forEach((l, i) => ctx.fillText(l, w / 2, y0 + i * lh));
    ctx.restore();
    // hai dấu màu hai bên ở mép phụ đề (khí tài: ô vuông nhỏ phẳng)
    for (const [side, x] of [['L', 44], ['R', w - 44]]) {
      ctx.save(); ctx.fillStyle = SIDE[side].a;
      if (gear) ctx.fillRect(x - 6, h / 2 - 6, 12, 12);
      else { ctx.shadowColor = SIDE[side].glow; ctx.shadowBlur = 14; ctx.beginPath(); ctx.arc(x, h / 2, 9, 0, Math.PI * 2); ctx.fill(); }
      ctx.restore();
    }
    return png(c);
  }

  // ---------- Thanh pin ----------
  const levelColor = v => v >= 60 ? ['#7dffc8', '#18c98a'] : v >= 35 ? ['#ffe27a', '#ffae1a'] : ['#ff8f9b', '#ff3b52'];
  function drawMeter(side, value, previous, other, target) {
    const W0 = geo.meter[side].w, H0 = geo.meter[side].h, { c, ctx } = canvas(W0, H0), w = W0 - 2 * PAD, h = H0 - 2 * PAD, v = clamp(value, 0, 100), col = SIDE[side];
    ctx.translate(PAD, PAD);
    glass(ctx, 0, 0, w, h, 30, { alpha: .6, blur: 14, drop: 4 });
    // vạch màu của bên ở mép trái panel
    ctx.save(); rr(ctx, 0, 0, 12, h, 6); const eg = ctx.createLinearGradient(0, 0, 0, h); eg.addColorStop(0, col.a); eg.addColorStop(1, col.b); ctx.fillStyle = eg; ctx.fill(); ctx.restore();
    ctx.save();
    ctx.font = font(700, 25); ctx.fillStyle = 'rgba(255,255,255,.82)'; ctx.textAlign = 'left'; textShadow(ctx, 6, .5);
    const name = spec.meter || '';
    ctx.fillText(name, 40, 36);
    ctx.restore();
    // pin
    const bx = 40, by = 50, bw = w - 40 - 190, bh = 36;
    ctx.save();
    rr(ctx, bx, by, bw, bh, 12); ctx.fillStyle = 'rgba(255,255,255,.1)'; ctx.fill();
    ctx.strokeStyle = 'rgba(255,255,255,.7)'; ctx.lineWidth = 3; ctx.stroke();
    rr(ctx, bx + bw + 4, by + 9, 9, bh - 18, 4); ctx.fillStyle = 'rgba(255,255,255,.7)'; ctx.fill();
    ctx.restore();
    const fillW = Math.max(0, (bw - 10) * v / 100), [c1, c2] = levelColor(v);
    if (fillW > 1) {
      ctx.save();
      rr(ctx, bx + 5, by + 5, bw - 10, bh - 10, 8); ctx.clip();
      ctx.shadowColor = c2; ctx.shadowBlur = 18;
      const g = ctx.createLinearGradient(0, by, 0, by + bh); g.addColorStop(0, c1); g.addColorStop(1, c2);
      ctx.fillStyle = g; rr(ctx, bx + 5, by + 5, Math.max(8, fillW), bh - 10, 8); ctx.fill();
      ctx.shadowBlur = 0;
      ctx.fillStyle = 'rgba(255,255,255,.28)'; ctx.fillRect(bx + 5, by + 5, Math.max(8, fillW), (bh - 10) * .4);
      ctx.restore();
    }
    // vạch chia mỗi 10%
    ctx.save(); ctx.strokeStyle = 'rgba(0,0,0,.28)'; ctx.lineWidth = 2;
    for (let i = 1; i < 10; i++) { const x = bx + 5 + (bw - 10) * i / 10; ctx.beginPath(); ctx.moveTo(x, by + 8); ctx.lineTo(x, by + bh - 8); ctx.stroke(); }
    ctx.restore();
    // số %
    ctx.save();
    ctx.font = font(800, 62); ctx.textAlign = 'right'; ctx.fillStyle = c2; ctx.shadowColor = c2; ctx.shadowBlur = 16;
    const label = `${Math.round(v)}%`;
    ctx.fillText(label, w - 28, h - 22);
    const labelW = ctx.measureText(label).width;
    ctx.restore();
    // mũi tên chiều thay đổi, nằm ngay trước số %
    if (Number.isFinite(previous) && Math.round(previous) !== Math.round(v)) {
      const up = v > previous;
      ctx.save();
      ctx.fillStyle = up ? '#7dffc8' : '#ff6b7d'; ctx.shadowColor = ctx.fillStyle; ctx.shadowBlur = 10;
      const ax = w - 28 - labelW - 24, ay = h - 50;
      ctx.beginPath();
      if (up) { ctx.moveTo(ax, ay - 14); ctx.lineTo(ax - 14, ay + 8); ctx.lineTo(ax + 14, ay + 8); } else { ctx.moveTo(ax, ay + 14); ctx.lineTo(ax - 14, ay - 8); ctx.lineTo(ax + 14, ay - 8); }
      ctx.closePath(); ctx.fill();
      ctx.restore();
    }
    return png(c);
  }
  // Chuỗi khung pin: đứng yên rồi chạy từ `from` đến `to` (làm chậm dần cuối). from == to → một khung.
  function meterSeq(side, from, to, other) {
    if (Math.round(from) === Math.round(to)) return [drawMeter(side, to, undefined, other, to)];
    const out = [];
    for (let i = 0; i < METER_FRAMES; i++) {
      const t = i < METER_HOLD ? 0 : (i - METER_HOLD + 1) / METER_MOVE;
      out.push(drawMeter(side, lerp(from, to, ease(t)), from, other, to));
    }
    return out;
  }

  // ---------- Khí tài: bảng thông số của một bên ----------
  // Tên hạng mục (nhỏ, in hoa) · giá trị to + đơn vị · thanh so sánh mảnh (dài theo giá trị, bên hơn tô màu của bên đó, bên kia xám).
  // row: { label, leftValue, rightValue, winner: L | R | = | -, bars: [l, r] (0–100) | null }.
  const sideInfo = (side, row) => {
    const w = row && row.winner, mine = side === 'L' ? row.leftValue : row.rightValue, bars = row && row.bars;
    return { label: String((row && row.label) || ''), value: String(mine || ''), ratio: bars ? clamp((side === 'L' ? bars[0] : bars[1]) / 100, 0, 1) : null, state: w === 'L' || w === 'R' ? (w === side ? 'win' : 'lose') : w === '=' ? 'tie' : 'none' };
  };
  // Tách «Mach 1,6», «2.470 km/h», «1.800–2.200 km» thành phần trước (nhỏ), số (to), phần đơn vị (nhỏ).
  function splitValue(text) {
    const m = /^(\D*?)(\d[\d.,\s]*\d(?:\s*[–—~-]\s*\d[\d.,\s]*\d)?|\d(?:\s*[–—~-]\s*\d)?)(.*)$/.exec(String(text).trim());
    return m ? { pre: m[1].trim(), num: m[2].trim(), suf: m[3].trim() } : { pre: '', num: String(text).trim(), suf: '' };
  }
  function drawSpec(side, row, t) {
    const W0 = geo.meter[side].w, H0 = geo.meter[side].h, { c, ctx } = canvas(W0, H0), w = W0 - 2 * PAD, h = H0 - 2 * PAD, col = SIDE[side], info = sideInfo(side, row), win = info.state === 'win';
    ctx.translate(PAD, PAD);
    flatPanel(ctx, 0, 0, w, h, { alpha: .88, edge: win ? col.a : INK.line, lineWidth: win ? 2.5 : 1.5 });
    ctx.fillStyle = col.a; ctx.fillRect(0, 0, 8, h);
    const x0 = 34, right = w - 28;
    // tên hạng mục
    tracked(ctx, 2.4, () => {
      const s = fitSize(ctx, info.label, 700, 18, right - x0 - 60, 13);
      ctx.font = font(700, s); ctx.fillStyle = INK.dim; ctx.textAlign = 'left'; ctx.fillText(info.label, x0, 27);
    });
    // dấu bên hơn (▲) hoặc ngang nhau (=)
    ctx.fillStyle = col.a; ctx.strokeStyle = col.a;
    if (win) { ctx.beginPath(); ctx.moveTo(right - 8, 12); ctx.lineTo(right - 18, 28); ctx.lineTo(right + 2, 28); ctx.closePath(); ctx.fill(); }
    else if (info.state === 'tie') { ctx.lineWidth = 3; ctx.lineCap = 'butt'; ctx.beginPath(); ctx.moveTo(right - 18, 15); ctx.lineTo(right + 2, 15); ctx.moveTo(right - 18, 23); ctx.lineTo(right + 2, 23); ctx.stroke(); }
    // giá trị: số to, đơn vị nhỏ
    const hasBar = info.ratio != null, base = hasBar ? h - 30 : h - 22, v = splitValue(info.value), avail = right - x0;
    let size = 46;
    const widthAt = n => { ctx.font = font(800, n); const a = ctx.measureText(v.num).width; ctx.font = font(700, n * .5); return a + (v.pre ? ctx.measureText(v.pre).width + n * .2 : 0) + (v.suf ? ctx.measureText(v.suf).width + n * .2 : 0); };
    while (size > 22 && widthAt(size) > avail) size -= 2;
    let x = x0;
    ctx.textAlign = 'left';
    if (v.pre) { ctx.font = font(700, size * .5); ctx.fillStyle = INK.dim; ctx.fillText(v.pre, x, base); x += ctx.measureText(v.pre).width + size * .2; }
    ctx.font = font(800, size); ctx.fillStyle = info.state === 'lose' ? '#b5bfcb' : INK.text; ctx.fillText(v.num, x, base); x += ctx.measureText(v.num).width + size * .2;
    if (v.suf) { ctx.font = font(700, size * .5); ctx.fillStyle = INK.dim; ctx.fillText(v.suf, x, base); }
    // thanh so sánh
    if (hasBar) {
      const by = h - 22, bh = 8, bw = right - x0;
      ctx.fillStyle = INK.track; ctx.fillRect(x0, by, bw, bh);
      const fw = Math.max(0, Math.round(bw * info.ratio * clamp(t, 0, 1)));
      if (fw > 0) { ctx.fillStyle = info.state === 'lose' ? INK.lose : col.a; ctx.fillRect(x0, by, fw, bh); }
    }
    return png(c);
  }
  // Chuỗi khung của bảng thông số: thanh dài dần từ 0 đến giá trị (làm chậm dần cuối). Không có thanh → một khung.
  function specSeq(side, row) {
    if (!row || !row.bars) return [drawSpec(side, row, 1)];
    const out = [];
    for (let i = 0; i < METER_FRAMES; i++) out.push(drawSpec(side, row, i < METER_HOLD ? 0 : ease((i - METER_HOLD + 1) / METER_MOVE)));
    return out;
  }

  // ---------- Thẻ mở đầu / bài học ----------
  const tagline = () => spec.tagline;
  // Khí tài: tấm phẳng, vạch hai màu (trái / phải) ở mép trên, tiêu đề trắng, hai bảng tên và «VS» nhỏ.
  function drawIntroGear() {
    const { W, H } = geo, { c, ctx } = canvas(W, H), stack = geo.layout === 'stack';
    const cw = stack ? W - 100 : 1500, ch = stack ? 760 : 540, cx = (W - cw) / 2, cy = (H - ch) / 2 - (stack ? 40 : 10);
    flatPanel(ctx, cx, cy, cw, ch, { alpha: .9 });
    ctx.fillStyle = SIDE.L.a; ctx.fillRect(cx, cy, cw / 2, 8); ctx.fillStyle = SIDE.R.a; ctx.fillRect(cx + cw / 2, cy, cw / 2, 8);
    tracked(ctx, 3.2, () => { ctx.font = font(700, stack ? 28 : 30); ctx.textAlign = 'center'; ctx.fillStyle = INK.dim; ctx.fillText(tagline(), W / 2, cy + 84); });
    ctx.fillStyle = INK.line; ctx.fillRect(cx + 70, cy + 112, cw - 140, 2);
    const { lines, size } = wrapText(ctx, spec.title, 800, stack ? 84 : 92, cw - 140, 3, 40);
    ctx.save();
    ctx.font = font(800, size); ctx.textAlign = 'center'; ctx.fillStyle = INK.text;
    const lh = size * 1.12, y0 = cy + 112 + (ch - 112 - 150) / 2 - ((lines.length - 1) * lh) / 2 + size * .34;
    lines.forEach((l, i) => ctx.fillText(l, W / 2, y0 + i * lh));
    ctx.restore();
    const my = cy + ch - 84;
    if (stack) {
      nameplate(ctx, spec.left, { cx: W / 2, cy: my - 42, maxW: cw - 120, side: 'L', size: 34, height: 66 });
      nameplate(ctx, spec.right, { cx: W / 2, cy: my + 42, maxW: cw - 120, side: 'R', size: 34, height: 66 });
    } else {
      nameplate(ctx, spec.left, { cx: W / 2 - 360, cy: my, maxW: 620, side: 'L', size: 36, height: 70 });
      nameplate(ctx, spec.right, { cx: W / 2 + 360, cy: my, maxW: 620, side: 'R', size: 36, height: 70 });
      tracked(ctx, 2, () => { ctx.font = font(800, 30); ctx.textAlign = 'center'; ctx.fillStyle = INK.mute; ctx.fillText('VS', W / 2 + 1, my + 11); });
    }
    return png(c);
  }
  function drawIntro() {
    if (gear) return drawIntroGear();
    const { W, H } = geo, { c, ctx } = canvas(W, H), stack = geo.layout === 'stack';
    const cw = stack ? W - 100 : 1500, ch = stack ? 760 : 560, cx = (W - cw) / 2, cy = (H - ch) / 2 - (stack ? 40 : 10);
    glass(ctx, cx, cy, cw, ch, 48, { alpha: .66, edge: .22 });
    ctx.save();
    ctx.font = font(700, stack ? 30 : 32); ctx.textAlign = 'center'; ctx.fillStyle = 'rgba(255,214,102,.95)'; textShadow(ctx, 8, .5);
    ctx.fillText(tagline(), W / 2, cy + 82);
    ctx.restore();
    const { lines, size } = wrapText(ctx, spec.title, 800, stack ? 88 : 96, cw - 140, 3, 40);
    ctx.save();
    ctx.font = font(800, size); ctx.textAlign = 'center'; ctx.fillStyle = '#fff'; textShadow(ctx, 14, .6);
    const lh = size * 1.1, y0 = cy + ch * .44 - ((lines.length - 1) * lh) / 2 + size * .3;
    lines.forEach((l, i) => ctx.fillText(l, W / 2, y0 + i * lh));
    ctx.restore();
    const my = cy + ch - 92;
    if (stack) {
      capsule(ctx, spec.left, { cx: W / 2, cy: my - 40, maxW: cw - 120, side: 'L', size: 34, height: 66 });
      capsule(ctx, spec.right, { cx: W / 2, cy: my + 46, maxW: cw - 120, side: 'R', size: 34, height: 66 });
    } else {
      capsule(ctx, spec.left, { cx: W / 2 - 360, cy: my, maxW: 640, side: 'L', size: 36, height: 70 });
      capsule(ctx, spec.right, { cx: W / 2 + 360, cy: my, maxW: 640, side: 'R', size: 36, height: 70 });
      ctx.save();
      ctx.font = font(800, 34); ctx.textAlign = 'center'; ctx.fillStyle = '#fff'; textShadow(ctx, 8, .6);
      ctx.fillText('VS', W / 2, my + 12);
      ctx.restore();
    }
    return png(c);
  }
  function check(ctx, x, y, r, color) {
    ctx.save();
    ctx.fillStyle = color; ctx.shadowColor = color; ctx.shadowBlur = 14;
    ctx.beginPath(); ctx.arc(x, y, r, 0, Math.PI * 2); ctx.fill();
    ctx.shadowBlur = 0; ctx.strokeStyle = '#08121c'; ctx.lineWidth = r * .24;
    ctx.beginPath(); ctx.moveTo(x - r * .42, y + r * .02); ctx.lineTo(x - r * .1, y + r * .34); ctx.lineTo(x + r * .46, y - r * .32); ctx.stroke();
    ctx.restore();
  }
  // Các lớp của thẻ bài học: [khung nền + tiêu đề, từng bài học…, câu cuối]; mỗi lớp là ảnh đủ khung hình.
  // Khí tài: thẻ kết = tiêu đề, bảng tỉ số hạng mục thắng (nếu có), các dòng kết luận có ô vuông màu, câu cuối trắng.
  function drawOutroGear(lessons, closing) {
    const { W, H } = geo, stack = geo.layout === 'stack', out = [], t = spec.tally, showTally = t && t.rounds > 0;
    const cw = stack ? W - 100 : 1500, rows = Math.max(1, lessons.length), rowH = stack ? 100 : 82;
    const board = showTally ? (stack ? 230 : 200) : 0, top = 120 + board + (showTally ? 24 : 6);
    const ch = top + rows * rowH + (closing ? (stack ? 190 : 140) : 30), cx = (W - cw) / 2, cy = (H - ch) / 2;
    {
      const { c, ctx } = canvas(W, H);
      flatPanel(ctx, cx, cy, cw, ch, { alpha: .92 });
      ctx.fillStyle = SIDE.L.a; ctx.fillRect(cx, cy, cw / 2, 8); ctx.fillStyle = SIDE.R.a; ctx.fillRect(cx + cw / 2, cy, cw / 2, 8);
      tracked(ctx, 3, () => { ctx.font = font(800, 48); ctx.textAlign = 'center'; ctx.fillStyle = INK.text; ctx.fillText(spec.lessonsTitle, W / 2, cy + 86); });
      if (showTally) {
        const by = cy + 120, off = stack ? 190 : 250;
        for (const [side, x, n, name] of [['L', W / 2 - off, t.left, spec.left], ['R', W / 2 + off, t.right, spec.right]]) {
          ctx.save(); ctx.textAlign = 'center';
          ctx.font = font(800, 104); ctx.fillStyle = n >= (side === 'L' ? t.right : t.left) ? SIDE[side].a : INK.lose; ctx.fillText(String(n), x, by + 92);
          tracked(ctx, 1.2, () => { const s = fitSize(ctx, name, 700, 32, stack ? 380 : 440, 18); ctx.font = font(700, s); ctx.fillStyle = INK.text; ctx.fillText(name, x, by + 140); });
          ctx.restore();
        }
        ctx.fillStyle = INK.mute; ctx.fillRect(W / 2 - 14, by + 62, 28, 4);
        tracked(ctx, 2.6, () => { const s = fitSize(ctx, spec.wonLabel, 700, 20, cw - 160, 12); ctx.font = font(700, s); ctx.textAlign = 'center'; ctx.fillStyle = INK.dim; ctx.fillText(spec.wonLabel, W / 2, by + (stack ? 196 : 178)); });
        ctx.fillStyle = INK.line; ctx.fillRect(cx + 70, cy + top - 14, cw - 140, 2);
      }
      out.push(png(c));
    }
    lessons.forEach((text, i) => {
      const { c, ctx } = canvas(W, H), y = cy + top + i * rowH + rowH / 2, side = i % 2 ? 'R' : 'L';
      ctx.fillStyle = SIDE[side].a; ctx.fillRect(cx + 78, y - 8, 16, 16);
      const { lines, size } = wrapText(ctx, text, 700, stack ? 42 : 46, cw - 260, 2, 24);
      ctx.font = font(700, size); ctx.textAlign = 'left'; ctx.fillStyle = INK.text;
      const lh = size * 1.12, y0 = y - ((lines.length - 1) * lh) / 2 + size * .34;
      lines.forEach((l, k) => ctx.fillText(l, cx + 130, y0 + k * lh));
      out.push(png(c));
    });
    if (closing) {
      const { c, ctx } = canvas(W, H), y = cy + top + rows * rowH + (stack ? 108 : 72);
      ctx.fillStyle = INK.line; ctx.fillRect(cx + 70, y - (stack ? 84 : 58), cw - 140, 2);
      const { lines, size } = wrapText(ctx, closing, 700, stack ? 50 : 54, cw - 180, 2, 26);
      ctx.font = font(700, size); ctx.textAlign = 'center'; ctx.fillStyle = INK.text;
      const lh = size * 1.14, y0 = y - ((lines.length - 1) * lh) / 2 + size * .3;
      lines.forEach((l, i) => ctx.fillText(l, W / 2, y0 + i * lh));
      out.push(png(c));
    }
    return out;
  }
  function drawOutro(lessons, closing) {
    if (gear) return drawOutroGear(lessons, closing);
    const { W, H } = geo, stack = geo.layout === 'stack', out = [];
    const cw = stack ? W - 100 : 1500, rows = Math.max(1, lessons.length), rowH = stack ? 104 : 92;
    const ch = 220 + rows * rowH + (closing ? (stack ? 190 : 150) : 30), cx = (W - cw) / 2, cy = (H - ch) / 2;
    {
      const { c, ctx } = canvas(W, H);
      glass(ctx, cx, cy, cw, ch, 48, { alpha: .68, edge: .22 });
      ctx.save();
      ctx.font = font(800, 62); ctx.textAlign = 'center'; ctx.fillStyle = '#ffd166'; textShadow(ctx, 12, .55);
      ctx.fillText(spec.lessonsTitle, W / 2, cy + 108);
      ctx.restore();
      out.push(png(c));
    }
    lessons.forEach((text, i) => {
      const { c, ctx } = canvas(W, H), y = cy + 190 + i * rowH + rowH / 2;
      const side = i % 2 ? 'R' : 'L';
      check(ctx, cx + 92, y, 26, SIDE[side].a);
      const { lines, size } = wrapText(ctx, text, 800, stack ? 44 : 50, cw - 260, 2, 26);
      ctx.save();
      ctx.font = font(800, size); ctx.textAlign = 'left'; ctx.fillStyle = '#fff'; textShadow(ctx, 8, .5);
      const lh = size * 1.1, y0 = y - ((lines.length - 1) * lh) / 2 + size * .33;
      lines.forEach((l, k) => ctx.fillText(l, cx + 150, y0 + k * lh));
      ctx.restore();
      out.push(png(c));
    });
    if (closing) {
      const { c, ctx } = canvas(W, H), y = cy + 190 + rows * rowH + (stack ? 110 : 76);
      const { lines, size } = wrapText(ctx, closing, 800, stack ? 54 : 58, cw - 180, 2, 28);
      ctx.save();
      const g = ctx.createLinearGradient(cx, 0, cx + cw, 0); g.addColorStop(0, SIDE.L.a); g.addColorStop(1, SIDE.R.a);
      ctx.fillStyle = g; ctx.font = font(800, size); ctx.textAlign = 'center'; ctx.shadowColor = 'rgba(0,0,0,.6)'; ctx.shadowBlur = 10;
      const lh = size * 1.12, y0 = y - ((lines.length - 1) * lh) / 2 + size * .3;
      lines.forEach((l, i) => ctx.fillText(l, W / 2, y0 + i * lh));
      ctx.restore();
      out.push(png(c));
    }
    return out;
  }

  // ---------- Thumbnail 16:9 (ảnh bìa YouTube) ----------
  // Ghép khung hình của clip trái và clip phải + chữ RẤT TO bằng canvas, xuất JPEG 1920×1080 ≤ 1,9 MB (giới hạn của YouTube là 2 MB).
  // 4 kiểu xoay vòng: 0 «Đối đầu» (hai nửa, tiêu đề dưới, huy hiệu VS) · 1 «Điểm cuối» (số % pin của hai bên thật to) ·
  // 2 «Tiêu đề to» (chữ khổng lồ chạy ngang cả hai nửa) · 3 «Chéo» (đường chia nghiêng, VS ở giữa).
  const THUMB = { W: 1920, H: 1080, STYLES: 4, MAX_BYTES: 1.9e6 };
  const THUMB_QUALITY = [.92, .86, .8, .72, .64, .5];
  function loadImage(src) {
    return new Promise((resolve, reject) => {
      const img = new Image();
      img.onload = () => resolve(img);
      img.onerror = () => reject(Error('Không đọc được khung hình để làm thumbnail.'));
      img.src = String(src || '');
    });
  }
  // Khí tài: ảnh vuông có cả hai khí tài đứng hai bên; mỗi nửa thumbnail chỉ lấy 60% ngang phía bên mình (giống khi dựng video).
  function focusCrop(img, side) {
    const cw = Math.round(img.width * .6), c = document.createElement('canvas');
    c.width = cw; c.height = img.height;
    c.getContext('2d').drawImage(img, side === 'R' ? img.width - cw : 0, 0, cw, img.height, 0, 0, cw, img.height);
    return c;
  }
  // Vẽ ảnh phủ kín ô (cắt giữa); `filter` chỉnh màu (bão hòa / tương phản / sáng) cho nổi trên danh sách video.
  const PUNCH = 'saturate(1.3) contrast(1.1) brightness(1.04)';
  function drawCover(ctx, img, x, y, w, h, filter = PUNCH) {
    const s = Math.max(w / img.width, h / img.height), sw = w / s, sh = h / s;
    ctx.save();
    ctx.filter = filter;
    ctx.drawImage(img, (img.width - sw) / 2, (img.height - sh) / 2, sw, sh, x, y, w, h);
    ctx.restore();
  }
  // Tiêu đề ngắn gọn cho thumbnail: lấy vế đầu (trước dấu : – — |) nếu vừa đủ ngắn, không thì giữ nguyên (chữ tự thu nhỏ).
  function hookOf(title, max = 38) {
    const full = String(title || '').replace(/\s+/g, ' ').trim();
    const first = full.split(/\s*[:|–—]\s*/)[0].trim();
    return first.length >= 10 && first.length <= max && first.length < full.length ? first : full;
  }
  const upper = (text, lang) => { try { return String(text).toLocaleUpperCase(lang || 'en'); } catch { return String(text).toUpperCase(); } };
  // Chữ to có viền đen dày + bóng đổ; fill là màu hoặc gradient.
  function bigText(ctx, lines, size, cx, y0, lh, fill) {
    ctx.save();
    ctx.font = font(900, size); ctx.textAlign = 'center'; ctx.lineJoin = 'round'; ctx.miterLimit = 2;
    lines.forEach((l, i) => {
      const y = y0 + i * lh;
      ctx.shadowColor = 'rgba(0,0,0,.75)'; ctx.shadowBlur = gear ? 14 : 30; ctx.shadowOffsetY = gear ? 4 : 8;
      ctx.lineWidth = Math.max(8, size * (gear ? .12 : .15)); ctx.strokeStyle = '#0a0a12'; ctx.strokeText(l, cx, y);
      ctx.shadowColor = 'transparent'; ctx.shadowBlur = 0; ctx.shadowOffsetY = 0;
      ctx.fillStyle = fill || '#fff'; ctx.fillText(l, cx, y);
    });
    ctx.restore();
  }
  function vsBadge(ctx, cx, cy, r) {
    if (gear) {   // khí tài: vòng chia đôi hai màu, ruột than chì, chữ VS trắng, không quầng sáng
      ctx.save();
      ctx.lineWidth = r * .16; ctx.lineCap = 'butt';
      ctx.strokeStyle = SIDE.L.a; ctx.beginPath(); ctx.arc(cx, cy, r * 1.12, Math.PI / 2, Math.PI * 1.5); ctx.stroke();
      ctx.strokeStyle = SIDE.R.a; ctx.beginPath(); ctx.arc(cx, cy, r * 1.12, -Math.PI / 2, Math.PI / 2); ctx.stroke();
      ctx.fillStyle = 'rgba(10,14,20,.96)'; ctx.beginPath(); ctx.arc(cx, cy, r, 0, Math.PI * 2); ctx.fill();
      tracked(ctx, r * .04, () => { ctx.font = font(800, r * .86); ctx.textAlign = 'center'; ctx.fillStyle = INK.text; ctx.fillText('VS', cx + r * .02, cy + r * .3); });
      ctx.restore();
      return;
    }
    ctx.save();
    // vòng ngoài chia đôi: nửa trái màu bên trái, nửa phải màu bên phải
    ctx.lineWidth = r * .16; ctx.shadowBlur = 36;
    ctx.shadowColor = SIDE.L.glow; ctx.strokeStyle = SIDE.L.a; ctx.beginPath(); ctx.arc(cx, cy, r * 1.16, Math.PI / 2, Math.PI * 1.5); ctx.stroke();
    ctx.shadowColor = SIDE.R.glow; ctx.strokeStyle = SIDE.R.a; ctx.beginPath(); ctx.arc(cx, cy, r * 1.16, -Math.PI / 2, Math.PI / 2); ctx.stroke();
    ctx.shadowColor = 'rgba(255,190,60,.95)'; ctx.shadowBlur = 44;
    const g = ctx.createLinearGradient(cx, cy - r, cx, cy + r); g.addColorStop(0, '#fff4b0'); g.addColorStop(1, '#ff9f1c');
    ctx.fillStyle = g; ctx.beginPath(); ctx.arc(cx, cy, r, 0, Math.PI * 2); ctx.fill();
    ctx.shadowBlur = 0; ctx.lineWidth = r * .09; ctx.strokeStyle = '#fff'; ctx.stroke();
    ctx.font = font(900, r * .96); ctx.textAlign = 'center'; ctx.fillStyle = '#2a1500'; ctx.fillText('VS', cx, cy + r * .33);
    ctx.restore();
  }
  // Ánh sáng lan nhẹ (vẽ lại chính ảnh đã làm mờ, chế độ screen) cho màu rực và liền khối.
  function bloom(ctx) {
    if (gear) return;
    ctx.save();
    ctx.globalCompositeOperation = 'screen'; ctx.globalAlpha = .26; ctx.filter = 'blur(30px) saturate(1.4) brightness(1.08)';
    ctx.drawImage(ctx.canvas, 0, 0);
    ctx.restore();
  }
  function vignette(ctx) {
    const W = THUMB.W, H = THUMB.H, g = ctx.createRadialGradient(W / 2, H / 2, H * .38, W / 2, H / 2, W * .62);
    g.addColorStop(0, 'rgba(0,0,0,0)'); g.addColorStop(1, 'rgba(0,0,0,.55)');
    ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
  }
  // Viền sáng dọc hai mép ngoài: cam bên trái, xanh bên phải.
  function edgeGlow(ctx) {
    if (gear) return;
    const W = THUMB.W, H = THUMB.H;
    for (const [x, dir, col] of [[0, 1, SIDE.L.b], [W, -1, SIDE.R.b]]) {
      const g = ctx.createLinearGradient(x, 0, x + dir * 90, 0); g.addColorStop(0, col); g.addColorStop(1, 'rgba(0,0,0,0)');
      ctx.save(); ctx.globalAlpha = .55; ctx.fillStyle = g; ctx.fillRect(dir > 0 ? 0 : W - 90, 0, 90, H); ctx.restore();
    }
  }
  // Viên kính nhỏ: mũi tên + số % của một bên (đỏ ▼ nếu thấp hơn bên kia, xanh ▲ nếu cao hơn).
  function scoreChip(ctx, cx, cy, score, other) {
    const label = `${Math.round(score)}%`, [c1, c2] = levelColor(score);
    ctx.save();
    ctx.font = font(900, 64);
    const tw = ctx.measureText(label).width, arrow = Math.round(score) !== Math.round(other), w = tw + 70 + (arrow ? 56 : 0), h = 92, x = cx - w / 2, y = cy - h / 2;
    glass(ctx, x, y, w, h, h / 2, { alpha: .66, edge: .3, blur: 22, drop: 6 });
    let tx = cx + (arrow ? 26 : 0);
    if (arrow) {
      const up = score > other, ax = x + 52, ay = cy, col = up ? '#7dffc8' : '#ff6b7d';
      ctx.fillStyle = col; ctx.shadowColor = col; ctx.shadowBlur = 14;
      ctx.beginPath();
      if (up) { ctx.moveTo(ax, ay - 20); ctx.lineTo(ax - 20, ay + 14); ctx.lineTo(ax + 20, ay + 14); } else { ctx.moveTo(ax, ay + 20); ctx.lineTo(ax - 20, ay - 14); ctx.lineTo(ax + 20, ay - 14); }
      ctx.closePath(); ctx.fill();
    }
    ctx.font = font(900, 64); ctx.textAlign = 'center'; ctx.shadowColor = c2; ctx.shadowBlur = 18;
    const g = ctx.createLinearGradient(0, cy - 30, 0, cy + 30); g.addColorStop(0, c1); g.addColorStop(1, c2);
    ctx.fillStyle = g; ctx.fillText(label, tx, cy + 22);
    ctx.restore();
  }
  // Khí tài: ô giá trị của một bên (số to + đơn vị), bên hơn có viền màu của bên đó; nhãn hạng mục đứng giữa hai ô.
  function specChip(ctx, cx, cy, text, side, win) {
    const v = splitValue(text), h = 96, pre = 30, big = 66;
    ctx.save();
    ctx.font = font(700, pre); const pw = v.pre ? ctx.measureText(v.pre).width + 12 : 0, sw = v.suf ? ctx.measureText(v.suf).width + 12 : 0;
    ctx.font = font(800, big); const nw = ctx.measureText(v.num).width, w = Math.min(700, nw + pw + sw + 74), x = cx - w / 2, y = cy - h / 2;
    flatPanel(ctx, x, y, w, h, { alpha: .9, edge: win ? SIDE[side].a : INK.line, lineWidth: win ? 3 : 1.5 });
    ctx.fillStyle = SIDE[side].a; ctx.fillRect(x, y, 10, h);
    let tx = x + 36; ctx.textAlign = 'left';
    if (v.pre) { ctx.font = font(700, pre); ctx.fillStyle = INK.dim; ctx.fillText(v.pre, tx, cy + 24); tx += pw; }
    ctx.font = font(800, big); ctx.fillStyle = win ? INK.text : '#b5bfcb'; ctx.fillText(v.num, tx, cy + 24); tx += nw + 12;
    if (v.suf) { ctx.font = font(700, pre); ctx.fillStyle = INK.dim; ctx.fillText(v.suf, tx, cy + 24); }
    ctx.restore();
  }
  function specLabel(ctx, cx, cy, text) {
    tracked(ctx, 3, () => {
      const s = fitSize(ctx, text, 700, 28, 360, 16), w = ctx.measureText(text).width + 56;
      flatPanel(ctx, cx - w / 2, cy - 28, w, 56, { alpha: .92, edge: 'rgba(255,255,255,.5)', lineWidth: 2 });
      ctx.font = font(700, s); ctx.fillStyle = INK.text; ctx.textAlign = 'center'; ctx.fillText(text, cx, cy + s * .35);
    });
  }
  function shade(ctx, y0, y1, a0, a1) {
    const g = ctx.createLinearGradient(0, y0, 0, y1);
    g.addColorStop(0, `rgba(0,0,0,${a0})`); g.addColorStop(1, `rgba(0,0,0,${a1})`);
    ctx.fillStyle = g; ctx.fillRect(0, Math.min(y0, y1), THUMB.W, Math.abs(y1 - y0));
  }
  // Số % pin thật to + thanh pin của một bên (kiểu «Điểm cuối»).
  function scoreBlock(ctx, side, cx, score, meterName, display) {
    const [c1, c2] = gear ? [SIDE[side].a, SIDE[side].a] : levelColor(score), label = display != null ? String(display) : `${Math.round(score)}%`;
    ctx.save();
    if (meterName) {
      const s = fitSize(ctx, meterName, 800, 54, 760, 28);
      ctx.font = font(800, s); ctx.textAlign = 'center'; ctx.fillStyle = 'rgba(255,255,255,.92)'; textShadow(ctx, 12, .8);
      ctx.fillText(meterName, cx, 330);
    }
    const size = fitSize(ctx, label, 900, 340, 740, 120);
    const g = ctx.createLinearGradient(0, 400, 0, 400 + size * .8); g.addColorStop(0, c1); g.addColorStop(1, c2);
    bigText(ctx, [label], size, cx, 360 + size * .78, 0, g);
    const bx = cx - 340, by = 360 + size * .78 + 52, bw = 680, bh = 64;
    if (gear) {   // khí tài: thanh phẳng, không viền trắng, không quầng sáng
      ctx.fillStyle = 'rgba(10,14,20,.85)'; ctx.fillRect(bx, by + 18, bw, 28);
      ctx.fillStyle = c1; ctx.fillRect(bx, by + 18, Math.max(14, bw * clamp(score, 0, 100) / 100), 28);
      ctx.restore();
      return;
    }
    rr(ctx, bx, by, bw, bh, 20); ctx.fillStyle = 'rgba(0,0,0,.55)'; ctx.fill(); ctx.strokeStyle = 'rgba(255,255,255,.85)'; ctx.lineWidth = 5; ctx.stroke();
    const fw = Math.max(18, (bw - 14) * clamp(score, 0, 100) / 100);
    ctx.save(); rr(ctx, bx + 7, by + 7, bw - 14, bh - 14, 14); ctx.clip();
    const f = ctx.createLinearGradient(0, by, 0, by + bh); f.addColorStop(0, c1); f.addColorStop(1, c2);
    ctx.shadowColor = c2; ctx.shadowBlur = 24; ctx.fillStyle = f; ctx.fillRect(bx + 7, by + 7, fw, bh - 14);
    ctx.restore();
    ctx.restore();
  }
  // Màu theo «tâm trạng»: bên điểm thấp hơn hẳn thì ảm đạm (bớt màu, tối), bên cao hơn thì rực (đậm màu, sáng).
  const MOOD_GAP = 12;
  const moodFilter = (side, scoreL, scoreR, hasScores) => {
    const gap = hasScores ? scoreR - scoreL : 0;
    if (Math.abs(gap) < MOOD_GAP) return PUNCH;
    return (side === 'R') === (gap > 0) ? 'saturate(1.5) contrast(1.12) brightness(1.1)' : 'saturate(.72) contrast(1.15) brightness(.88)';
  };
  // opts: { variant, leftImage, rightImage (data URL), title, left, right, meter, leftScore, rightScore, lang }
  // Trả về JPEG (data URL) nhỏ hơn MAX_BYTES; ảnh khung hình hỏng thì báo lỗi rõ ràng.
  async function drawThumbnail(opts = {}) {
    const W = THUMB.W, H = THUMB.H, style = ((Math.round(Number(opts.variant)) || 0) % THUMB.STYLES + THUMB.STYLES) % THUMB.STYLES;
    const lang = String(opts.lang || 'en'), left = String(opts.left || ''), right = String(opts.right || '');
    setTheme(opts.mode);
    const [rawL, rawR] = await Promise.all([loadImage(opts.leftImage), loadImage(opts.rightImage)]);
    const imgL = gear ? focusCrop(rawL, 'L') : rawL, imgR = gear ? focusCrop(rawR, 'R') : rawR;
    const { c, ctx } = canvas(W, H);
    ctx.fillStyle = '#0b0f1a'; ctx.fillRect(0, 0, W, H);
    const title = upper(hookOf(opts.title), lang);
    const scoreL = clamp(Number(opts.leftScore), 0, 100), scoreR = clamp(Number(opts.rightScore), 0, 100), hasScores = !gear && Number.isFinite(scoreL) && Number.isFinite(scoreR);
    const tally = gear && opts.tally && Number.isFinite(Number(opts.tally.left)) && Number.isFinite(Number(opts.tally.right)) ? { left: Number(opts.tally.left), right: Number(opts.tally.right), rounds: Math.max(0, Number(opts.tally.rounds) || 0) } : null;
    const sp = gear && opts.spec && opts.spec.leftValue && opts.spec.rightValue ? opts.spec : null;
    const L = SIDE.L, R = SIDE.R, fL = moodFilter('L', scoreL, scoreR, hasScores), fR = moodFilter('R', scoreL, scoreR, hasScores);
    const loserTint = (x, w, side) => {   // bên thấp điểm phủ thêm sắc đỏ sẫm
      if (!hasScores || Math.abs(scoreR - scoreL) < MOOD_GAP || (side === 'R') === (scoreR > scoreL)) return;
      ctx.save(); ctx.globalAlpha = .2; ctx.fillStyle = '#7a1024'; ctx.fillRect(x, 0, w, H); ctx.restore();
    };
    const sideLight = (x, w, col, dir) => { const g = ctx.createLinearGradient(x, 0, x + dir * w, 0); g.addColorStop(0, col); g.addColorStop(1, 'rgba(0,0,0,0)'); return g; };
    const titleFill = (y0, y1) => { if (gear) return '#ffffff'; const g = ctx.createLinearGradient(0, y0, 0, y1); g.addColorStop(0, '#ffffff'); g.addColorStop(1, '#ffe08a'); return g; };
    const bottomTitle = (maxSize, minSize, maxLines = 2) => {
      const t = wrapText(ctx, title, 900, maxSize, 1740, maxLines, minSize), lh = t.size * 1.08, y0 = H - 66 - (t.lines.length - 1) * lh;
      bigText(ctx, t.lines, t.size, W / 2, y0, lh, titleFill(y0 - t.size, y0 + (t.lines.length - 1) * lh));
    };
    const verdict = opts.verdict === 'L' || opts.verdict === 'R' ? opts.verdict : '';
    // Hàng trên chung cho mọi kiểu, đối xứng qua giữa khung: dấu ✗ / ✓ lớn ở hai góc ngoài, nhãn hai bên, số % (nếu kiểu đó cần).
    const topRow = withChips => {
      capsule(ctx, left, { cx: 570, cy: 104, maxW: 680, side: 'L', size: 56, height: 100 });
      capsule(ctx, right, { cx: 1350, cy: 104, maxW: 680, side: 'R', size: 56, height: 100 });
      if (verdict) { verdictBadge(ctx, 118, 128, 96, verdict === 'L'); verdictBadge(ctx, W - 118, 128, 96, verdict === 'R'); }
      if (withChips && hasScores) { scoreChip(ctx, 570, 226, scoreL, scoreR); scoreChip(ctx, 1350, 226, scoreR, scoreL); }
      if (withChips && sp) { specChip(ctx, 570, 226, sp.leftValue, 'L', sp.winner === 'L'); specChip(ctx, 1350, 226, sp.rightValue, 'R', sp.winner === 'R'); specLabel(ctx, W / 2, 226, String(sp.label || '')); }
    };
    if (style === 3) {
      // Chéo: đường chia nghiêng từ (1180,0) xuống (740,1080); mỗi ảnh phủ rộng hơn nửa khung để thấy nhiều cảnh hơn.
      ctx.save(); ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(1180, 0); ctx.lineTo(740, H); ctx.lineTo(0, H); ctx.closePath(); ctx.clip();
      drawCover(ctx, imgL, 0, 0, 1180, H, fL); loserTint(0, 1180, 'L'); ctx.restore();
      ctx.save(); ctx.beginPath(); ctx.moveTo(1180, 0); ctx.lineTo(W, 0); ctx.lineTo(W, H); ctx.lineTo(740, H); ctx.closePath(); ctx.clip();
      drawCover(ctx, imgR, 740, 0, 1180, H, fR); loserTint(740, 1180, 'R'); ctx.restore();
      bloom(ctx); vignette(ctx); edgeGlow(ctx);
      shade(ctx, 0, 330, .62, 0); shade(ctx, H - 480, H, 0, .88);
      ctx.save(); ctx.lineWidth = gear ? 10 : 18; ctx.strokeStyle = '#fff'; if (!gear) { ctx.shadowColor = 'rgba(255,190,60,.95)'; ctx.shadowBlur = 40; }
      ctx.beginPath(); ctx.moveTo(1180, 0); ctx.lineTo(740, H); ctx.stroke(); ctx.restore();
      topRow(true);
      vsBadge(ctx, 1180 - 440 * 520 / H, 520, 118);   // nằm đúng trên đường chia nghiêng
      bottomTitle(128, 56);
    } else if (style === 0) {
      // Đối đầu: hai nửa SÁNG và đối xứng (không vignette, không bloom, không chữ to che cảnh); bên ✓ rực màu, bên ✗ hơi nhạt.
      // Khung xanh / đỏ ôm từng nửa, tiêu đề thu vào một dải mỏng dưới đáy, VS nhỏ nằm trên mép dải đó.
      const vivid = 'saturate(1.35) contrast(1.1) brightness(1.06)', calm = 'saturate(.8) contrast(1.08) brightness(.96)';
      const fl = verdict ? (verdict === 'L' ? vivid : calm) : PUNCH, fr = verdict ? (verdict === 'R' ? vivid : calm) : PUNCH;
      drawCover(ctx, imgL, 0, 0, W / 2, H, fl); drawCover(ctx, imgR, W / 2, 0, W / 2, H, fr);
      let t = wrapText(ctx, title, 900, 104, 1740, 1, 76);
      if (t.lines.length > 1 || ctx.measureText(t.lines[0]).width > 1741) t = wrapText(ctx, title, 900, 92, 1740, 2, 54);
      const lh = t.size * 1.08, y0 = H - 54 - (t.lines.length - 1) * lh, bandTop = y0 - t.size - 40;
      shade(ctx, 0, 300, .5, 0); shade(ctx, bandTop - 50, H, 0, .9);
      for (const [x, side] of [[0, 'L'], [W / 2, 'R']]) {
        const good = verdict ? verdict === side : null, col = good == null ? SIDE[side].b : good ? '#2df0a0' : '#ff3b52';
        ctx.save(); ctx.lineWidth = gear ? 10 : 16; ctx.strokeStyle = gear ? SIDE[side].a : col; if (!gear) { ctx.shadowColor = col; ctx.shadowBlur = 26; }
        ctx.strokeRect(x + (gear ? 5 : 8), gear ? 5 : 8, W / 2 - (gear ? 10 : 16), H - (gear ? 10 : 16)); ctx.restore();
      }
      topRow(true);
      bigText(ctx, t.lines, t.size, W / 2, y0, lh, titleFill(y0 - t.size, y0 + (t.lines.length - 1) * lh));
      vsBadge(ctx, W / 2, bandTop - 6, 60);
    } else {
      drawCover(ctx, imgL, 0, 0, W / 2, H, fL); drawCover(ctx, imgR, W / 2, 0, W / 2, H, fR);
      loserTint(0, W / 2, 'L'); loserTint(W / 2, W / 2, 'R');
      if (style === 1) { ctx.fillStyle = 'rgba(4,6,14,.46)'; ctx.fillRect(0, 0, W, H); }
      else if (style === 2) { ctx.fillStyle = 'rgba(4,6,14,.4)'; ctx.fillRect(0, 0, W, H); }
      bloom(ctx); vignette(ctx); edgeGlow(ctx);
      shade(ctx, 0, 330, .62, 0); shade(ctx, H - (style === 2 ? 700 : 520), H, 0, .88);
      ctx.save(); ctx.lineWidth = gear ? 8 : 12; ctx.strokeStyle = 'rgba(255,255,255,.95)'; if (!gear) { ctx.shadowColor = 'rgba(255,190,60,.95)'; ctx.shadowBlur = 34; }
      ctx.beginPath(); ctx.moveTo(W / 2, 0); ctx.lineTo(W / 2, H); ctx.stroke(); ctx.restore();
      if (style === 2) {
        const t = wrapText(ctx, title, 900, 210, 1760, 3, 80);
        const g = gear ? '#ffffff' : ctx.createLinearGradient(100, 0, W - 100, 0); if (!gear) { g.addColorStop(0, L.a); g.addColorStop(.5, '#ffffff'); g.addColorStop(1, R.a); }
        bigText(ctx, t.lines, t.size, W / 2, 470 - (t.lines.length - 1) * t.size * .55 + t.size * .35, t.size * 1.1, g);
        if (verdict) { verdictBadge(ctx, 118, 128, 96, verdict === 'L'); verdictBadge(ctx, W - 118, 128, 96, verdict === 'R'); }
        capsule(ctx, left, { cx: 480, cy: 930, maxW: gear ? 780 : 880, side: 'L', size: 60, height: 104 });
        capsule(ctx, right, { cx: 1440, cy: 930, maxW: gear ? 780 : 880, side: 'R', size: 60, height: 104 });
        vsBadge(ctx, W / 2, 930, 62);
      } else {
        topRow(false);
        if (tally && tally.rounds > 0) {   // khí tài: số hạng mục thắng của mỗi bên
          const share = n => tally.rounds ? n / tally.rounds * 100 : 0;
          scoreBlock(ctx, 'L', 480, share(tally.left), String(opts.wonLabel || ''), tally.left);
          scoreBlock(ctx, 'R', 1440, share(tally.right), String(opts.wonLabel || ''), tally.right);
          vsBadge(ctx, W / 2, 540, 74);
          bottomTitle(96, 48);
        } else if (hasScores) {
          scoreBlock(ctx, 'L', 480, scoreL, String(opts.meter || ''));
          scoreBlock(ctx, 'R', 1440, scoreR, String(opts.meter || ''));
          vsBadge(ctx, W / 2, 540, 74);
          bottomTitle(96, 48);
        } else { vsBadge(ctx, W / 2, 520, 118); bottomTitle(136, 56); }   // kiểu «Điểm cuối» thiếu điểm: bố cục đơn giản
      }
    }
    // JPEG ≤ MAX_BYTES: giảm dần chất lượng.
    let url = '';
    for (const q of THUMB_QUALITY) {
      url = c.toDataURL('image/jpeg', q);
      if ((url.length - url.indexOf(',') - 1) * .75 <= THUMB.MAX_BYTES) break;
    }
    return url;
  }

  // ---------- Giao diện gọi từ bộ dựng ----------
  function init(options = {}) {
    setTheme(options.mode);
    geo = geometry(options.layout);
    spec = { title: String(options.title || ''), left: String(options.left || ''), right: String(options.right || ''), meter: String(options.meter || ''), verdict: options.verdict === 'L' || options.verdict === 'R' ? options.verdict : '', total: Math.max(1, Number(options.total) || 1), lang: String(options.lang || 'en'), tagline: String(options.tagline || 'ONE PERSON · TWO PATHS'), lessonsTitle: String(options.lessonsTitle || 'WHAT TO TAKE AWAY'),
      tally: options.tally && Number.isFinite(Number(options.tally.left)) && Number.isFinite(Number(options.tally.right)) ? { left: Number(options.tally.left), right: Number(options.tally.right), rounds: Math.max(0, Number(options.tally.rounds) || 0) } : null, wonLabel: String(options.wonLabel || '') };
    return { W: geo.W, H: geo.H };
  }
  async function ready() {
    if (typeof document === 'undefined') return false;
    if (document.fonts && document.fonts.load) await Promise.all(['800 40px PairRound', '700 40px PairRound', '800 40px PairSpec', '700 40px PairSpec', '500 40px PairSpec'].map(f => document.fonts.load(f, 'ĂÂÊÔƠƯĐ ăâêôơưđ ạảấầẩẫậắằẳẵặ')));
    return true;
  }

  return {
    METER_FPS, METER_HOLD, METER_FRAMES, SIDE, THUMB, geometry, hookOf, init, ready,
    base: drawBase, tag: drawTag, caption: drawCaption, meter: drawMeter, meterSeq, spec: drawSpec, specSeq, intro: drawIntro, outro: drawOutro, thumb: drawThumbnail
  };
});
