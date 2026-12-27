// Tab «Mẹo vặt»: kịch bản mẹo mộc → trạng thái từng tấm gỗ sau mỗi bước → dòng thời gian.
// Chỉ có phép tính (không DOM, không 3D) để cả tiến trình chính (require) và cửa sổ vẽ (thẻ script) dùng chung.
// Toạ độ trong kịch bản là phân số của tấm gỗ: x dọc chiều dài (0 = đầu trái), y ngang chiều rộng (0 = cạnh gần người xem).
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.TipsPlan = factory();
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  const FPS = 30;
  const END_LINE = 'Follow for more woodworking tricks.';   // câu kết của bản Shorts một mẹo
  const WOODS = ['pine', 'oak', 'walnut', 'maple', 'cherry', 'plywood'];
  const OPS = ['mark', 'line', 'measure', 'xwaste', 'circle', 'saw', 'chisel', 'drill', 'nail', 'screw', 'glue', 'sand', 'clamp', 'place', 'flip', 'string', 'check',
    'crack', 'tape', 'peel', 'toothpick', 'rubberband', 'unscrew', 'salt', 'peg', 'soap', 'blunt', 'kerf', 'bend', 'corner'];
  // Thời gian tối thiểu của một thao tác (giây): cố ý chậm để người xem kịp làm theo.
  const MIN = { mark: 3.6, line: 4.6, measure: 4.6, xwaste: 4.6, circle: 5, saw: 8, chisel: 8, drill: 6, nail: 6.5, screw: 6, glue: 6, sand: 6, clamp: 5, place: 5, flip: 4, string: 5, check: 3.4,
    crack: 3.6, tape: 5, peel: 4.4, toothpick: 6.5, rubberband: 5, unscrew: 6, salt: 4.6, peg: 4.6, soap: 5, blunt: 4.6, kerf: 9, bend: 6.5, corner: 11, split: 6.5, arrange: 14, oval: 12, notch: 9, write: 2.2 };
  const NEEDS_AT = ['mark', 'drill', 'nail', 'screw', 'clamp', 'circle', 'crack', 'toothpick', 'rubberband', 'unscrew', 'peg', 'soap', 'blunt', 'corner'];
  const NEEDS_LINE = ['line', 'measure', 'saw', 'string', 'tape'];
  const NEEDS_AREA = ['xwaste', 'chisel', 'glue', 'salt', 'kerf'];
  const TOOL_NAME = { mark: 'Pencil', line: 'Square', measure: 'Ruler', xwaste: 'Pencil', circle: 'Compass', saw: 'Back saw', chisel: 'Chisel and hammer', drill: 'Drill', nail: 'Hammer and nails', screw: 'Drill and screws', glue: 'Wood glue', sand: 'Sanding block', clamp: 'Clamp', string: 'String and pins',
    tape: 'Painter\'s tape', toothpick: 'Toothpicks and glue', rubberband: 'Rubber band', salt: 'Pinch of salt', peg: 'Clothespin', soap: 'Bar of soap', kerf: 'Back saw', corner: 'Back saw' };

  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  // bộ cảnh chỉ cần ở tiến trình chính (soát kịch bản); cửa sổ vẽ nhận kịch bản đã dựng xong
  const kitBuild = t => { if (typeof require !== 'function') throw Error('kits are not available here'); return require('./kits.cjs').build(t); };
  const num = (v, d, a, b) => { const n = Number(v); return Number.isFinite(n) ? clamp(n, a, b) : d; };
  const text = (v, max) => String(v == null ? '' : v).replace(/[*_`#]+/g, '').replace(/\s+/g, ' ').trim().slice(0, max);
  const pair = v => (Array.isArray(v) && v.length >= 2 && Number.isFinite(Number(v[0])) && Number.isFinite(Number(v[1]))) ? [clamp(Number(v[0]), 0, 1), clamp(Number(v[1]), 0, 1)] : null;

  // Soát và sửa kịch bản Muse trả về. Lỗi không tự sửa được thì ném lỗi có .fix để hỏi lại Muse.
  function normalizeScript(raw, { minTips = 1 } = {}) {
    const problems = [];
    const tipsIn = Array.isArray(raw && raw.tips) ? raw.tips : [];
    const tips = [];
    tipsIn.slice(0, 16).forEach((t, ti) => {
      const where = `tip ${ti + 1}`;
      if (t && t.kit) {   // mẹo dựng theo bộ cảnh làm sẵn (kits.cjs): Muse chỉ chọn bộ, số đo và lời đọc
        try { tips.push(kitBuild(t)); } catch (e) { problems.push(`${where}: ${e.message}`); }
        return;
      }
      const pieces = [];
      (Array.isArray(t && t.pieces) ? t.pieces : []).slice(0, 3).forEach((p, i) => {
        const shape = String(p && p.shape).toLowerCase() === 'disc' ? 'disc' : 'board';
        const length = num(p && p.length, 360, 80, 700);
        pieces.push({
          id: text(p && p.id, 4).toUpperCase() || 'ABC'[i], shape,
          wood: WOODS.includes(String(p && p.wood).toLowerCase()) ? String(p.wood).toLowerCase() : WOODS[(ti + i) % 4],
          length, width: shape === 'disc' ? length : num(p && p.width, 90, 18, 260), thickness: num(p && p.thickness, 20, 5, 160)
        });
      });
      if (!pieces.length) pieces.push({ id: 'A', shape: 'board', wood: WOODS[ti % 4], length: 360, width: 90, thickness: 20 });
      const ids = new Set(pieces.map(p => p.id));
      const steps = [];
      const flipped = new Set(), screws = new Map(), taped = new Set(), kerfed = new Set(), cornered = new Set();
      (Array.isArray(t && t.steps) ? t.steps : []).slice(0, 10).forEach((s, si) => {
        const op = String(s && s.do).toLowerCase().trim();
        if (!OPS.includes(op)) { problems.push(`${where} step ${si + 1}: unknown "do" value "${s && s.do}"`); return; }
        const step = { do: op, on: ids.has(text(s.on, 4).toUpperCase()) ? text(s.on, 4).toUpperCase() : pieces[0].id, say: text(s.say, 300), label: text(s.label, 42) };
        step.at = pair(s.at); step.from = pair(s.from); step.to = pair(s.to);
        const a = Array.isArray(s.area) && s.area.length === 4 ? s.area.map(v => num(v, NaN, 0, 1)) : null;
        if (a && a.every(Number.isFinite)) step.area = [Math.min(a[0], a[2]), Math.min(a[1], a[3]), Math.max(a[0], a[2]), Math.max(a[1], a[3])];
        if (NEEDS_AT.includes(op) && !step.at) step.at = [0.5, 0.5];
        if (NEEDS_LINE.includes(op)) {
          if (!step.from || !step.to) { problems.push(`${where} step ${si + 1} (${op}): needs "from":[x,y] and "to":[x,y]`); return; }
          if (Math.hypot(step.to[0] - step.from[0], step.to[1] - step.from[1]) < 0.02) { problems.push(`${where} step ${si + 1} (${op}): "from" and "to" are the same point`); return; }
        }
        if (NEEDS_AREA.includes(op)) {
          if (!step.area || step.area[2] - step.area[0] < 0.02 || step.area[3] - step.area[1] < 0.02) { problems.push(`${where} step ${si + 1} (${op}): needs "area":[x1,y1,x2,y2] with a real size`); return; }
        }
        if (op === 'measure') step.text = text(s.text, 16);
        if (op === 'circle') step.r = num(s.r, 30, 8, 200);
        if (op === 'drill') step.d = num(s.d, 8, 3, 40);
        if (op === 'chisel') step.depth = num(s.depth, 0.5, 0.1, 0.9);
        if (op === 'check') step.ok = s.ok !== false;
        const onBoard = pieces.find(p => p.id === step.on);
        // vít đang nằm trên tấm (để gỡ / lót dây thun đúng chỗ)
        if (op === 'screw') screws.set(step.on, step.at);
        if (op === 'rubberband' || op === 'unscrew') {
          const at = screws.get(step.on);
          if (!at) { problems.push(`${where} step ${si + 1} (${op}): there is no screw on this piece yet, add a "screw" step first`); return; }
          step.at = at;
          if (op === 'unscrew') screws.delete(step.on);
        }
        if (op === 'toothpick') screws.delete(step.on);
        if (op === 'tape') taped.add(step.on);
        if (op === 'peel' && !taped.delete(step.on)) { problems.push(`${where} step ${si + 1} (peel): there is no tape on this piece`); return; }
        if (op === 'kerf') {
          if (onBoard.shape === 'disc' || flipped.has(step.on)) { problems.push(`${where} step ${si + 1} (kerf): needs an unflipped board`); return; }
          step.area = [Math.max(0.15, step.area[0]), 0, Math.min(0.85, step.area[2]), 1];
          if ((step.area[2] - step.area[0]) * onBoard.length < 70) { problems.push(`${where} step ${si + 1} (kerf): the kerfed zone must be at least 70 mm long`); return; }
          kerfed.add(step.on);
        }
        if (op === 'bend') {
          if (!kerfed.has(step.on)) { problems.push(`${where} step ${si + 1} (bend): add a "kerf" step on the same board first`); return; }
          step.angle = num(s.angle, 80, 30, 110);
        }
        if (op === 'corner') {
          if (onBoard.shape === 'disc' || flipped.has(step.on) || onBoard.length < onBoard.width * 3) { problems.push(`${where} step ${si + 1} (corner): needs one long unflipped board (length at least 3 times its width)`); return; }
          if (cornered.has(step.on)) { problems.push(`${where} step ${si + 1} (corner): only one corner cut per board`); return; }
          cornered.add(step.on);
          const half = onBoard.width / 2 / onBoard.length;
          step.at = [Math.max(half + 0.25, Math.min(0.75 - half, step.at[0])), 0.5];
          for (const prev of steps) if (prev.do === 'line' && prev.on === step.on) { prev.from = [step.at[0] + half, 0]; prev.to = [step.at[0] - half, 1]; }
        }
        if (op === 'place') {
          const piece = text(s.piece, 4).toUpperCase();
          if (!ids.has(piece) || piece === step.on) { problems.push(`${where} step ${si + 1} (place): "piece" must name another piece that moves onto "on"`); return; }
          step.piece = piece; step.at = step.at || [0.5, 0.5]; step.angle = num(s.angle, 0, -180, 180);
        }
        if (op === 'flip') { step.piece = ids.has(text(s.piece, 4).toUpperCase()) ? text(s.piece, 4).toUpperCase() : step.on; flipped.has(step.piece) ? flipped.delete(step.piece) : flipped.add(step.piece); }
        if ((op === 'saw' || op === 'chisel') && flipped.has(step.on)) { problems.push(`${where} step ${si + 1}: do not ${op} a flipped piece`); return; }
        if (!step.say) { problems.push(`${where} step ${si + 1}: "say" (the narration sentence) is empty`); return; }
        if (!step.label) step.label = step.say.split(/[,.:;]/)[0].slice(0, 36);
        steps.push(step);
      });
      if (steps.length < 2) { problems.push(`${where}: needs at least 3 steps`); return; }
      if (steps[steps.length - 1].do !== 'check') steps.push({ do: 'check', on: pieces[0].id, ok: true, say: '', label: 'Done' });
      const title = text(t.title, 64);
      if (!title) { problems.push(`${where}: "title" is empty`); return; }
      let need = (Array.isArray(t.need) ? t.need : []).map(x => text(x, 26)).filter(Boolean).slice(0, 5);
      if (!need.length) need = [...new Set(steps.map(s => TOOL_NAME[s.do]).filter(Boolean))].slice(0, 5);
      tips.push({ title, hook: text(t.hook, 320), why: text(t.why, 320), need, pieces, steps });
    });
    if (tips.length < minTips) problems.push(`only ${tips.length} usable tips, at least ${minTips} are required`);
    if (problems.length && (tips.length < minTips || !tips.length)) {
      const fix = problems.slice(0, 8).join('; ');
      throw Object.assign(Error('Kịch bản mẹo chưa dùng được: ' + fix), { fixable: true, fix });
    }
    const title = text(raw.title, 90) || `${tips.length} Woodworking Tricks`;
    return { title, genre: raw.genre === 'tile' ? 'tile' : 'wood', endLine: text(raw.endLine, 80) || END_LINE, intro: text(raw.intro, 360), outro: text(raw.outro, 300), description: String(raw.description || '').slice(0, 1600).trim(), hashtags: (Array.isArray(raw.hashtags) ? raw.hashtags : []).map(h => '#' + text(h, 30).replace(/[#\s]+/g, '')).filter(h => h.length > 1).slice(0, 8), keywords: (Array.isArray(raw.keywords) ? raw.keywords : []).map(k => text(k, 40)).filter(Boolean).slice(0, 25), tips, problems };
  }

  // ---------- hình học đa giác (mm trong hệ của tấm gỗ: u dọc chiều dài, v ngang chiều rộng) ----------
  const area = p => { let s = 0; for (let i = 0; i < p.length; i++) { const a = p[i], b = p[(i + 1) % p.length]; s += a[0] * b[1] - b[0] * a[1]; } return Math.abs(s) / 2; };
  const centroid = p => { const c = [0, 0]; for (const q of p) { c[0] += q[0] / p.length; c[1] += q[1] / p.length; } return c; };
  function clipHalf(poly, p, n) {   // giữ phần n·(q−p) >= 0
    const out = [];
    for (let i = 0; i < poly.length; i++) {
      const a = poly[i], b = poly[(i + 1) % poly.length];
      const da = (a[0] - p[0]) * n[0] + (a[1] - p[1]) * n[1], db = (b[0] - p[0]) * n[0] + (b[1] - p[1]) * n[1];
      if (da >= 0) out.push(a);
      if ((da > 0 && db < 0) || (da < 0 && db > 0)) { const t = da / (da - db); out.push([a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t]); }
    }
    return out.filter((q, i) => { const r = out[(i + 1) % out.length]; return Math.hypot(q[0] - r[0], q[1] - r[1]) > 0.05; });
  }
  const splitPoly = (poly, p, n) => [clipHalf(poly, p, n), clipHalf(poly, p, [-n[0], -n[1]])].map(q => (q.length >= 3 && area(q) > 4 ? q : null));
  const inside = (poly, q) => {
    let hit = false;
    for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
      const a = poly[i], b = poly[j];
      if ((a[1] > q[1]) !== (b[1] > q[1]) && q[0] < (b[0] - a[0]) * (q[1] - a[1]) / (b[1] - a[1]) + a[0]) hit = !hit;
    }
    return hit;
  };
  // Kéo đoạn from→to ra tới mép ngoài của tấm gỗ (đường cưa đi hết gỗ).
  function extendLine(blocks, a, b) {
    const d = [b[0] - a[0], b[1] - a[1]], len = Math.hypot(d[0], d[1]) || 1;
    d[0] /= len; d[1] /= len;
    let lo = 0, hi = len;
    for (const blk of blocks) for (let i = 0; i < blk.poly.length; i++) {
      const p = blk.poly[i], q = blk.poly[(i + 1) % blk.poly.length];
      const e = [q[0] - p[0], q[1] - p[1]], den = d[0] * e[1] - d[1] * e[0];
      if (Math.abs(den) < 1e-9) continue;
      const t = ((p[0] - a[0]) * e[1] - (p[1] - a[1]) * e[0]) / den, s = ((p[0] - a[0]) * d[1] - (p[1] - a[1]) * d[0]) / den;
      if (s >= -1e-6 && s <= 1 + 1e-6) { lo = Math.min(lo, t); hi = Math.max(hi, t); }
    }
    return [[a[0] + d[0] * lo, a[1] + d[1] * lo], [a[0] + d[0] * hi, a[1] + d[1] * hi]];
  }

  const uv = (piece, f) => [f[0] * piece.L, f[1] * piece.W];
  const SPLIT_GAP = 10;   // mm giữa hai phần sau nhát cắt tách đôi
  const PENCIL = ['mark', 'line', 'measure', 'x', 'circle'];   // chà nhám hoặc cắt qua thì mất
  const near = (d, u, v) => d.u != null && Math.hypot(d.u - u, d.v - v) < 14;
  // Các rãnh cưa để uốn cong: cách nhau khoảng 13 mm.
  function kerfSlots(u1, u2) {
    const n = Math.max(5, Math.min(18, Math.round((u2 - u1) / 13)));
    return Array.from({ length: n }, (_, i) => u1 + (u2 - u1) * (i + 0.5) / n);
  }
  // Cắt các rãnh (rộng 3,2 mm, chừa lại khoảng 16% bề dày ở đáy).
  function kerfBlocks(blocks, slots, t) {
    let out = blocks;
    for (const at of slots) for (const edge of [at - 1.6, at + 1.6]) out = out.flatMap(b => { const parts = splitPoly(b.poly, [edge, 0], [1, 0]); return parts.every(Boolean) ? parts.map(poly => ({ ...b, poly })) : [b]; });
    return out.map(b => { const c = centroid(b.poly); return slots.some(at => Math.abs(c[0] - at) < 1.6) ? { poly: b.poly, top: Math.max(3, t * 0.16) } : b; });
  }
  // Đối xứng điểm q qua đường thẳng p1→p2.
  function mirror(q, p1, p2) {
    const dx = p2[0] - p1[0], dy = p2[1] - p1[1], k = ((q[0] - p1[0]) * dx + (q[1] - p1[1]) * dy) / (dx * dx + dy * dy || 1);
    return [2 * (p1[0] + dx * k) - q[0], 2 * (p1[1] + dy * k) - q[1]];
  }
  // Nhát cắt chéo 45° tại "at": nửa trái giữ nguyên, nửa phải sẽ lật qua đường cắt thành góc vuông.
  function cornerParts(piece, step) {
    const [u] = uv(piece, step.at), p = [u + piece.W / 2, 0], q = [u - piece.W / 2, piece.W];
    // Lật phần bên phải quanh trục VUÔNG GÓC với mạch cưa (qua giữa mạch): hai mặt cắt úp khít, không chồng lên nhau.
    const axis = [[u - piece.W / 2, 0], [u + piece.W / 2, piece.W]];
    const n = [q[1] - p[1], -(q[0] - p[0])], len = Math.hypot(n[0], n[1]); n[0] /= len; n[1] /= len;
    const keep = [], move = [];
    for (const blk of piece.blocks) splitPoly(blk.poly, p, n).forEach((poly, i) => { if (poly) (i ? keep : move).push({ poly, top: blk.top }); });
    return { p, q, axis, keep, move };
  }
  // Điểm (u, v, cao) sau khi tấm đã uốn (mm trong hệ của tấm, mặt dưới giữ nguyên chiều dài).
  function bent(bend, u, h, k = 1) {
    const theta = bend ? bend.angle * k : 0;
    if (theta < 1e-4 || u <= bend.u1) return [u, h];
    const len = bend.u2 - bend.u1, R = len / theta, phi = theta * Math.min(1, (u - bend.u1) / len), extra = Math.max(0, u - bend.u2);
    return [bend.u1 + (R - h) * Math.sin(phi) + extra * Math.cos(theta), R - (R - h) * Math.cos(phi) + extra * Math.sin(theta)];
  }
  // Các điểm bao quanh tấm (để máy quay đóng khung đúng cả phần lật góc / uốn cong).
  function outline(piece) {
    const out = [];
    for (const blk of piece.blocks) for (const [u, v] of blk.poly) { const [bu, bh] = bent(piece.bend, u, blk.top); out.push(world(piece, bu, v, bh)); }
    return out;
  }
  const areaUv = (piece, a) => [a[0] * piece.L, a[1] * piece.W, a[2] * piece.L, a[3] * piece.W];

  function initialState(tip) {
    let back = 0, first = true;
    const pieces = tip.pieces.map((p) => {
      const L = p.length, W = p.width;
      const poly = p.poly ? p.poly.map(q => [q[0], q[1]]) : p.shape === 'disc'
        ? Array.from({ length: 56 }, (_, k) => [L / 2 + Math.cos(k / 56 * Math.PI * 2) * L / 2, L / 2 + Math.sin(k / 56 * Math.PI * 2) * L / 2])
        : [[0, 0], [L, 0], [L, W], [0, W]];
      let cz = 0, cx = 0, angle = 0;
      if (p.pose) ({ cx, cz, angle = 0 } = p.pose);
      else if (first) { back = -W / 2; first = false; }
      else { cz = back - 55 - W / 2; back = cz - W / 2; }
      const decals = (p.inlay || []).map(v => ({ k: 'inlay', a: [0, v * W], b: [L, v * W] }));
      return { id: p.id, wood: p.wood, shape: p.shape, L, W, t: p.thickness, kerf: null, bend: null, blocks: [{ poly, top: p.thickness }], off: [], cx, cz, y: 0, angle, roll: 0, flipped: false, on: '', decals, under: [], sanded: false, fixed: !!p.fixed };
    });
    return { pieces };
  }

  const pieceOf = (state, id) => state.pieces.find(p => p.id === id) || state.pieces[0];
  // Toạ độ (u, v) luôn là thứ người xem đang thấy; tấm đã lật thì mặt đang ngửa là mặt đáy cũ (phẳng, cao bằng bề dày).
  const heightAt = (piece, q) => { if (piece.flipped) return piece.t; for (const b of piece.blocks) if (inside(b.poly, q)) return b.top; return piece.blocks.length ? Math.max(...piece.blocks.map(b => b.top)) : piece.t; };

  // Điểm (u, v, cao) của tấm gỗ → toạ độ bàn thợ (mm): X sang phải, Z về phía người xem, Y lên.
  function world(piece, u, v, h) {
    const lx = u - piece.L / 2, lz = -(v - piece.W / 2), c = Math.cos(piece.angle), s = Math.sin(piece.angle);
    return [piece.cx + lx * c + lz * s, piece.y + (h == null ? heightAt(piece, [u, v]) : h), piece.cz - lx * s + lz * c];
  }

  // Phần bị cắt bỏ khi cưa theo đường này: phía có dấu X, hoặc phía Muse chỉ, hoặc phía nhỏ hơn.
  function sawParts(piece, step) {
    const a = uv(piece, step.from), b = uv(piece, step.to);
    const [p, q] = extendLine(piece.blocks, a, b);
    const n = [-(q[1] - p[1]), q[0] - p[0]], len = Math.hypot(n[0], n[1]) || 1; n[0] /= len; n[1] /= len;
    const sides = [[], []];
    for (const blk of piece.blocks) {
      const parts = splitPoly(blk.poly, p, n);
      parts.forEach((poly, i) => { if (poly) sides[i].push({ poly, top: blk.top }); });
    }
    if (!sides[0].length || !sides[1].length) return { p, q, keep: piece.blocks, waste: [], n };
    const total = s => s.reduce((v, blk) => v + area(blk.poly), 0);
    const hint = [...piece.decals].reverse().find(d => d.k === 'x');
    let drop = total(sides[0]) <= total(sides[1]) ? 0 : 1;
    if (hint) {
      const c = [(hint.area[0] + hint.area[2]) / 2, (hint.area[1] + hint.area[3]) / 2];
      const side = (c[0] - p[0]) * n[0] + (c[1] - p[1]) * n[1];
      if (Math.abs(side) > 1) drop = side >= 0 ? 0 : 1;
    }
    const away = drop === 0 ? n : [-n[0], -n[1]];
    return { p, q, keep: sides[1 - drop], waste: sides[drop], n: away };
  }

  // Nhát cưa tách đôi: keep = phần đầu tấm (u nhỏ), move = phần cuối tấm.
  function splitParts(piece, step) {
    const [p, q] = extendLine(piece.blocks, uv(piece, step.from), uv(piece, step.to));
    let n = [-(q[1] - p[1]), q[0] - p[0]]; const len = Math.hypot(n[0], n[1]) || 1; n = [n[0] / len, n[1] / len];
    if (n[0] < 0) n = [-n[0], -n[1]];
    const keep = [], move = [];
    for (const blk of piece.blocks) splitPoly(blk.poly, p, n).forEach((poly, i) => { if (poly) (i ? keep : move).push({ poly, top: blk.top }); });
    return { p, q, n, keep, move };
  }

  // Trạng thái sau khi làm xong một bước (không sửa trạng thái cũ).
  function applyStep(state, step) {
    const next = JSON.parse(JSON.stringify(state));
    const piece = pieceOf(next, step.on);
    const centreOf = d => d.area ? [(d.area[0] + d.area[2]) / 2, (d.area[1] + d.area[3]) / 2] : d.a ? [(d.a[0] + d.b[0]) / 2, (d.a[1] + d.b[1]) / 2] : [d.u, d.v];
    switch (step.do) {
      case 'mark': { const [u, v] = uv(piece, step.at); piece.decals.push({ k: 'mark', u, v }); break; }
      case 'line': piece.decals.push({ k: 'line', a: uv(piece, step.from), b: uv(piece, step.to) }); break;
      case 'measure': piece.decals.push({ k: 'measure', a: uv(piece, step.from), b: uv(piece, step.to), text: step.text }); break;
      case 'xwaste': piece.decals.push({ k: 'x', area: areaUv(piece, step.area) }); break;
      case 'circle': { const [u, v] = uv(piece, step.at); piece.decals.push({ k: 'circle', u, v, r: step.r }); break; }
      case 'crack': { const [u, v] = uv(piece, step.at); piece.decals.push({ k: 'crack', u, v, end: u < piece.L / 2 ? 0 : piece.L }); break; }
      case 'tape': piece.decals.push({ k: 'tape', a: uv(piece, step.from), b: uv(piece, step.to) }); break;
      case 'peel': piece.decals = piece.decals.filter(d => d.k !== 'tape'); break;
      case 'toothpick': { const [u, v] = uv(piece, step.at); piece.decals = piece.decals.filter(d => !((d.k === 'screw' || d.k === 'band') && near(d, u, v))); piece.decals.push({ k: 'plug', u, v }); break; }
      case 'rubberband': { const [u, v] = uv(piece, step.at); piece.decals.push({ k: 'band', u, v }); break; }
      case 'unscrew': { const [u, v] = uv(piece, step.at); piece.decals = piece.decals.filter(d => !((d.k === 'screw' || d.k === 'band') && near(d, u, v))); piece.decals.push({ k: 'hole', u, v, d: 5 }); break; }
      case 'salt': piece.decals.push({ k: 'salt', area: areaUv(piece, step.area) }); break;
      case 'peg': { const [u, v] = uv(piece, step.at); piece.decals.push({ k: 'peg', u, v }); break; }
      case 'kerf': {
        const [u1, , u2] = areaUv(piece, step.area);
        piece.blocks = kerfBlocks(piece.blocks, kerfSlots(u1, u2), piece.t);
        piece.kerf = [u1, u2];
        piece.decals = piece.decals.filter(d => !PENCIL.includes(d.k));
        break;
      }
      case 'bend': if (piece.kerf) piece.bend = { u1: piece.kerf[0], u2: piece.kerf[1], angle: step.angle * Math.PI / 180 }; break;
      case 'corner': {
        const cut = cornerParts(piece, step);
        // src + axis: cửa sổ vẽ dựng khối từ hình gốc rồi lật 3D, để vân gỗ xoay theo
        piece.blocks = cut.keep.concat(cut.move.map(b => ({ poly: b.poly.map(q => mirror(q, cut.axis[0], cut.axis[1])).reverse(), top: b.top, src: b.poly, axis: cut.axis })));
        piece.decals = piece.decals.filter(d => !PENCIL.includes(d.k));
        break;
      }
      case 'saw': {
        const cut = sawParts(piece, step);
        if (!cut.waste.length) break;
        const gone = [], stay = [];
        for (const d of piece.decals) (d.k !== 'tape' && cut.waste.some(b => inside(b.poly, centreOf(d))) ? gone : stay).push(d);
        piece.blocks = cut.keep; piece.decals = stay;
        piece.off.push({ blocks: cut.waste, decals: gone.filter(d => d.k !== 'measure'), du: cut.n[0] * 46, dv: cut.n[1] * 46, turn: 0.07 });
        break;
      }
      case 'chisel': {
        const [u1, v1, u2, v2] = areaUv(piece, step.area);
        let blocks = piece.blocks;
        for (const [p, n] of [[[u1, 0], [1, 0]], [[u2, 0], [1, 0]], [[0, v1], [0, 1]], [[0, v2], [0, 1]]]) {
          blocks = blocks.flatMap(b => splitPoly(b.poly, p, n).filter(Boolean).map(poly => ({ poly, top: b.top })));
        }
        for (const b of blocks) { const c = centroid(b.poly); if (c[0] > u1 && c[0] < u2 && c[1] > v1 && c[1] < v2) b.top = Math.max(3, b.top - piece.t * step.depth); }
        piece.blocks = blocks;
        piece.decals = piece.decals.filter(d => { const c = centreOf(d); return !(c[0] > u1 && c[0] < u2 && c[1] > v1 && c[1] < v2) || d.k === 'measure'; });
        break;
      }
      case 'drill': { const [u, v] = uv(piece, step.at); piece.decals.push({ k: 'hole', u, v, d: step.d }); break; }
      case 'nail': { const [u, v] = uv(piece, step.at); piece.decals = piece.decals.filter(d => !(d.k === 'peg' && near(d, u, v))); piece.decals.push({ k: 'nail', u, v }); break; }
      case 'screw': { const [u, v] = uv(piece, step.at); piece.decals.push({ k: 'screw', u, v }); break; }
      case 'glue': piece.decals.push({ k: 'glue', area: areaUv(piece, step.area) }); break;
      case 'sand': piece.sanded = true; piece.decals = piece.decals.filter(d => !PENCIL.includes(d.k)); break;
      case 'clamp': { const [u, v] = uv(piece, step.at); piece.decals.push({ k: 'clamp', u, v }); break; }
      case 'place': {
        const moving = pieceOf(next, step.piece), [u, v] = uv(piece, step.at), at = world(piece, u, v, 0);
        moving.cx = at[0]; moving.cz = at[2]; moving.angle = piece.angle + step.angle * Math.PI / 180;
        const h = heightAt(piece, [u, v]);
        moving.y = piece.y + (h < piece.t - 0.5 ? h : piece.t);
        moving.on = piece.id;
        piece.decals = piece.decals.filter(d => d.k !== 'glue' && d.k !== 'salt');
        break;
      }
      case 'flip': flip(next, pieceOf(next, step.piece)); break;
      case 'string': piece.decals.push({ k: 'string', a: uv(piece, step.from), b: uv(piece, step.to) }); break;
      case 'split': {   // cưa đứt mà giữ cả hai phần: phần phía cuối tấm thành tấm mới (step.into), nằm nguyên chỗ
        const cut = splitParts(piece, step);
        if (!cut.move.length) break;
        const made = JSON.parse(JSON.stringify(piece));
        piece.blocks = cut.keep; made.id = step.into; made.blocks = cut.move;
        // phần mới dịch ra một khe hở thật (mạch cưa), để các bước sau vẫn thấy đã cắt rời
        const o = world(piece, cut.p[0], cut.p[1], 0), q = world(piece, cut.p[0] + cut.n[0] * SPLIT_GAP, cut.p[1] + cut.n[1] * SPLIT_GAP, 0);
        made.cx += q[0] - o[0]; made.cz += q[2] - o[2];
        next.pieces.push(made);
        break;
      }
      case 'notch': {   // bộ cảnh: cắt bỏ hẳn một góc chữ nhật (khoét chữ L)
        const [u1, v1, u2, v2] = areaUv(piece, step.area);
        let blocks = piece.blocks;
        for (const [p, n] of [[[u1, 0], [1, 0]], [[u2, 0], [1, 0]], [[0, v1], [0, 1]], [[0, v2], [0, 1]]]) blocks = blocks.flatMap(b => splitPoly(b.poly, p, n).filter(Boolean).map(poly => ({ poly, top: b.top })));
        const inn = b => { const c = centroid(b.poly); return c[0] > u1 && c[0] < u2 && c[1] > v1 && c[1] < v2; };
        const gone = blocks.filter(inn);
        piece.blocks = blocks.filter(b => !inn(b));
        piece.decals = piece.decals.filter(d => d.k !== 'x');
        if (gone.length) piece.off.push({ blocks: gone, decals: [], du: 30, dv: 46, turn: 0.1 });
        break;
      }
      case 'write': { const [u, v] = uv(piece, step.at); piece.decals.push({ k: 'text', u, v, text: step.text }); break; }   // bút viết số lên tấm
      case 'oval': { const [u, v] = uv(piece, step.at); piece.decals.push({ k: 'oval', u, v, a: step.a, b: step.b }); break; }   // bộ cảnh: dây vòng qua hai đinh, bút vẽ hình bầu dục
      case 'arrange':   // chỉ bộ cảnh dùng: đưa từng tấm về đúng chỗ ráp; nét đo trên vật cố định (hộp ống) được lau đi
        for (const q of next.pieces) if (q.fixed) q.decals = q.decals.filter(d => !PENCIL.includes(d.k));
        for (const m of step.moves) { const q = pieceOf(next, m.piece); q.cx = m.cx; q.cz = m.cz; q.angle = m.angle || 0; if (m.y != null) q.y = m.y; q.on = ''; }
        break;
    }
    return next;
  }

  // Các tấm đang gắn trên tấm này (đi theo khi lật).
  function attachedTo(state, piece) {
    const found = [];
    for (let changed = true; changed;) {
      changed = false;
      for (const q of state.pieces) if (q !== piece && !found.includes(q) && (q.on === piece.id || found.some(f => q.on === f.id))) { found.push(q); changed = true; }
    }
    return found;
  }
  // Lật úp quanh trục dọc của tấm: mặt trên xuống dưới, tấm gắn trên nó xuống theo; cả cụm kê lại xuống mặt bàn.
  function flip(state, piece) {
    const group = attachedTo(state, piece), c = Math.cos(piece.angle), s = Math.sin(piece.angle);
    for (const q of group) {
      const dx = q.cx - piece.cx, dz = q.cz - piece.cz, lx = dx * c - dz * s, lz = -(dx * s + dz * c);
      q.cx = piece.cx + lx * c + lz * s; q.cz = piece.cz - lx * s + lz * c;
      q.angle = 2 * piece.angle - q.angle;
      q.y = piece.y + piece.t - (q.y - piece.y) - q.t;
      turnOver(q);
    }
    const low = Math.min(piece.y, ...group.map(q => q.y));
    for (const q of [piece, ...group]) q.y -= low;
    turnOver(piece);
  }
  function turnOver(piece) {
    piece.roll += Math.PI; piece.flipped = !piece.flipped;
    [piece.decals, piece.under] = [piece.under, piece.decals];
  }

  function statesOf(tip) {
    const list = [initialState(tip)];
    for (const step of tip.steps) list.push(applyStep(list[list.length - 1], step));
    return list;
  }

  // Các điểm (mm, toạ độ bàn) mà bước này tác động vào, để máy quay đóng khung.
  function focusPoints(state, step) {
    const piece = pieceOf(state, step.on);
    const at = f => { const [u, v] = uv(piece, f); return world(piece, u, v); };
    if (step.do === 'place' || step.do === 'flip') {
      const moving = pieceOf(state, step.piece), after = pieceOf(applyStep(state, step), step.piece);
      return [moving, after, piece].flatMap(p => [world(p, 0, p.W / 2, p.t), world(p, p.L, p.W / 2, p.t)]);
    }
    if (step.do === 'corner') return outline(pieceOf(applyStep(state, step), step.on)).concat(outline(piece));
    if (step.do === 'notch') return [[...uv(piece, [step.area[0], step.area[1]])], [...uv(piece, [step.area[2], step.area[3]])]].map(([u, v]) => world(piece, u, v)).concat(outline(piece));
    if (step.do === 'oval') { const [u, v] = uv(piece, step.at); return [world(piece, u - step.a, v - step.b), world(piece, u + step.a, v + step.b)]; }
    if (step.do === 'arrange') { const after = applyStep(state, step); return state.pieces.flatMap(outline).concat(after.pieces.flatMap(outline)); }
    if (step.do === 'bend') return outline(pieceOf(applyStep(state, step), step.on)).concat(outline(piece));
    if (step.area) return [at([step.area[0], step.area[1]]), at([step.area[2], step.area[3]])];
    if (step.from && step.to) return [at(step.from), at(step.to)];
    if (step.at) { const p = at(step.at), r = step.do === 'circle' ? step.r : step.do === 'soap' || step.do === 'crack' ? 45 : 12; return [[p[0] - r, p[1], p[2] - r], [p[0] + r, p[1], p[2] + r]]; }
    return [world(piece, 0, piece.W / 2), world(piece, piece.L, piece.W / 2)];
  }

  // ---------- lời đọc ----------
  function narration(script) {
    const items = [];
    const add = (id, t) => { if (t) items.push({ id, text: t }); };
    add('intro', script.intro);
    script.tips.forEach((tip, ti) => {
      add(`t${ti}card`, tip.hook);
      tip.steps.forEach((s, si) => add(`t${ti}s${si}`, s.say));
      add(`t${ti}why`, tip.why);
    });
    add('outro', script.outro);
    add('end', script.endLine || END_LINE);
    return items;
  }

  // ---------- dòng thời gian ----------
  // durations: { id lời đọc: giây }. only: số mẹo (bản Shorts một mẹo) hoặc null (bản dài).
  function compile(script, { aspect = '16:9', durations = {}, only = null, pace = 1 } = {}) {
    const [W, H] = aspect === '9:16' ? [1080, 1920] : [1920, 1080];
    const segments = [], voice = [], sfx = [];
    let t = 0;
    const push = (seg, id, min, tail) => {
      const said = Number(durations[id]) || 0;
      const dur = Math.round(Math.max(min * pace, said ? said + 0.35 + tail : 0) * FPS) / FPS;
      const s = { ...seg, id, start: t, dur };
      segments.push(s);
      if (said) voice.push({ id, at: t + 0.35 });
      t += dur;
      return s;
    };
    const tips = only == null ? script.tips.map((_, i) => i) : [only];
    if (only == null) push({ kind: 'intro', tip: 0 }, 'intro', 6, 0.8);
    for (const ti of tips) {
      const tip = script.tips[ti];
      push({ kind: 'card', tip: ti }, `t${ti}card`, only == null ? 4.5 : 3.2, 0.5);
      for (let si = 0; si < tip.steps.length;) {
        const step = tip.steps[si];
        let n = 1;
        if (step.g != null) while (si + n < tip.steps.length && tip.steps[si + n].g === step.g) n++;
        if (n === 1) { const seg = push({ kind: 'step', tip: ti, step: si, op: step.do }, `t${ti}s${si}`, MIN[step.do], 0.8); for (const e of sounds(step, seg)) sfx.push(e); }
        else {   // một câu đọc cho cả nhóm thao tác (bộ cảnh): chia thời gian theo độ dài tối thiểu của từng thao tác
          const id = `t${ti}s${si}`, said = Number(durations[id]) || 0, mins = tip.steps.slice(si, si + n).map(q => MIN[q.do] * pace);
          const sum = mins.reduce((x, y) => x + y, 0), total = Math.max(sum, said ? said + 0.35 + 0.8 : 0);
          if (said) voice.push({ id, at: t + 0.35 });
          mins.forEach((m, k) => {
            const dur = Math.round(total * m / sum * FPS) / FPS, seg = { kind: 'step', tip: ti, step: si + k, op: tip.steps[si + k].do, id: `t${ti}s${si + k}`, start: t, dur };
            segments.push(seg); t += dur;
            for (const e of sounds(tip.steps[si + k], seg)) sfx.push(e);
          });
        }
        si += n;
      }
      if (tip.why && only == null) push({ kind: 'why', tip: ti }, `t${ti}why`, 4, 0.9);
    }
    if (only == null) push({ kind: 'outro', tip: tips[tips.length - 1] }, 'outro', 5, 1.2);
    else push({ kind: 'outro', tip: only }, 'end', 2, 0.3);
    return { W, H, aspect, fps: FPS, total: Math.round(t * FPS) / FPS, only, segments, voice, sfx };
  }

  // Khoảng thời gian dụng cụ thực sự làm việc trong một bước (trước đó tay đưa vào, sau đó rút ra).
  const actWindow = seg => [seg.start + 0.8, seg.start + seg.dur - 0.9];
  // Giờ các nhát búa (đóng đinh, đục).
  function strikes(step, seg) {
    const [a, b] = actWindow(seg), span = b - a;
    if (step.do === 'nail') return Array.from({ length: 4 }, (_, i) => a + span * (0.34 + i * 0.18));
    if (step.do === 'chisel') { const n = Math.max(4, Math.floor(span * 0.92 / 0.85)); return Array.from({ length: n }, (_, i) => a + span * 0.06 + i * (span * 0.9 / n)); }
    return [];
  }
  function sounds(step, seg) {
    const [a, b] = actWindow(seg), out = [];
    if (step.do === 'check') out.push({ name: step.ok ? 'ting' : 'wrong', at: seg.start + 0.55, gain: 0.9 });
    if (step.do === 'nail' || step.do === 'chisel') for (const at of strikes(step, seg)) out.push({ name: 'hammer', at, gain: step.do === 'nail' ? 0.85 : 0.7 });
    if (['line', 'mark', 'xwaste', 'circle', 'oval', 'write'].includes(step.do)) out.push({ name: 'pencil', at: a + 0.1, dur: Math.max(1, b - a - 0.2), gain: 0.7 });
    if (step.do === 'arrange') step.moves.forEach((m, i) => out.push({ name: 'knock', at: a + (b - a) * (i + 0.92) / step.moves.length, gain: 0.5 }));
    if (step.do === 'notch') { out.push({ name: 'pencil', at: a + (b - a) * 0.06, dur: (b - a) * 0.6, gain: 0.9 }); out.push({ name: 'knock', at: a + (b - a) * 0.8, gain: 0.9 }); }
    if (step.tile && (step.do === 'saw' || step.do === 'split')) { out.push({ name: 'pencil', at: a + (b - a) * 0.08, dur: (b - a) * 0.56, gain: 0.9 }); out.push({ name: 'knock', at: a + (b - a) * 0.8, gain: 0.9 }); }
    else if (step.do === 'saw' || step.do === 'kerf' || step.do === 'split') out.push({ name: 'saw', at: a, dur: b - a, gain: 0.75 });
    if (step.do === 'corner') { out.push({ name: 'saw', at: a, dur: (b - a) * 0.5, gain: 0.75 }); out.push({ name: 'knock', at: a + (b - a) * 0.93, gain: 0.7 }); }
    if (step.do === 'crack') out.push({ name: 'knock', at: a + 0.2, gain: 0.95 });
    if (step.do === 'blunt') for (const f of [0.35, 0.6]) out.push({ name: 'hammer', at: a + (b - a) * f, gain: 0.55 });
    if (step.do === 'soap') out.push({ name: 'sand', at: a + 0.2, dur: Math.max(1, b - a - 0.6), gain: 0.25 });
    if (step.do === 'unscrew') out.push({ name: 'drill', at: a + (b - a) * 0.15, dur: (b - a) * 0.65, gain: 0.55 });
    if (step.do === 'bend') out.push({ name: 'knock', at: b - 0.2, gain: 0.3 });
    if (step.do === 'sand') out.push({ name: 'sand', at: a, dur: b - a, gain: 0.6 });
    if (step.do === 'drill' || step.do === 'screw') out.push({ name: 'drill', at: a + (b - a) * 0.15, dur: (b - a) * 0.65, gain: 0.55 });
    if (step.do === 'place' || step.do === 'flip') out.push({ name: 'knock', at: b - 0.1, gain: 0.6 });
    if (step.do === 'clamp') out.push({ name: 'knock', at: a + (b - a) * 0.6, gain: 0.45 });
    return out;
  }

  return { FPS, WOODS, OPS, MIN, TOOL_NAME, SPLIT_GAP, normalizeScript, splitParts, initialState, applyStep, attachedTo, statesOf, sawParts, cornerParts, mirror, bent, outline, kerfSlots, kerfBlocks, focusPoints, heightAt, world, pieceOf, narration, compile, actWindow, strikes, splitPoly, extendLine, inside, area, centroid };
});
