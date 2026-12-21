'use strict';
// AI hay ghi loại hình ở NGAY node bố cục (kind:"shelter", "box", "model"…) thay vì bọc trong node part:
//   sai:  {id:"broken_aqueduct", kind:"shelter", at:[0,0,5], size:[..], mat:".."}
//   đúng: {id:"broken_aqueduct", kind:"part",    at:[0,0,5], part:{kind:"shelter", size:[..], mat:".."}}
// Bố cục Live3D chỉ có node part/wall/stairs/roof/row/grid/cabinet nên cảnh bị trả lại mãi với «chưa có cách dựng …».
// Muse tự bọc lại: không đoán thêm gì, chỉ chuyển các khóa vào đúng chỗ (id, at, near, yaw ở node; còn lại vào part).
const LAYOUT_KINDS = new Set(['part', 'wall', 'stairs', 'roof', 'row', 'grid', 'cabinet']);
const PART_KINDS = new Set(['box', 'sphere', 'cylinder', 'profile', 'beam', 'ribbon', 'groundcover', 'grove', 'shelter', 'watercraft', 'bridge', 'planks', 'planter', 'seedling', 'vessel', 'sweep', 'loft', 'paving', 'revolve', 'terraces', 'model']);
const NODE_KEYS = new Set(['id', 'at', 'near', 'yaw']);

function repairLayoutKinds(stage) {
  const notes = [], nodes = stage && stage.layout && stage.layout.nodes;
  if (!Array.isArray(nodes)) return notes;
  nodes.forEach((n, i) => {
    if (!n || typeof n !== 'object' || Array.isArray(n) || typeof n.kind !== 'string') return;
    if (LAYOUT_KINDS.has(n.kind) || !PART_KINDS.has(n.kind) || (n.part && typeof n.part === 'object')) return;
    const out = { kind: 'part' }, part = { kind: n.kind };
    for (const [k, v] of Object.entries(n)) { if (k === 'kind' || k === 'part') continue; (NODE_KEYS.has(k) ? out : part)[k] = v; }
    out.part = part;
    nodes[i] = out;
    notes.push(`${n.id || '#' + i}: kind «${n.kind}» bọc vào node part`);
  });
  return notes;
}

// Lỗi thật (Binh Ba, cảnh 1): nhà shelter có «architecture» sai dạng nên cả cảnh bị trả lại 3 lần («đối tượng 1.architecture») và dừng cả truyện.
// architecture chỉ hợp lệ khi style là house/stiltHouse, đúng 7 khóa country, region, period, wall, entry, porch, pitch. AI hay thêm khóa lạ
// (roof, floors, details…), ghi sai tên chất liệu / kiểu cửa, hoặc gắn cho lều, võng. Muse sửa nhẹ tay: bỏ khóa lạ, đưa giá trị về danh sách cho phép
// theo từ khóa; thiếu nước / vùng / thời kỳ thì bỏ hẳn architecture (trường tùy chọn, không bịa địa danh); lều và võng không có architecture.
const ARCH_KEYS = ['country', 'region', 'period', 'wall', 'entry', 'porch', 'pitch'];
const pick = (v, rules, fallback) => { const t = String(v == null ? '' : v); for (const [re, out] of rules) if (re.test(t)) return out; return fallback; };
const WALL_RULES = [[/timber|wood|board|plank|g[oỗ]|v[aá]n/i, 'timberBoards'], [/stone|brick|masonry|course|[dđ][aá]|g[aạ]ch/i, 'stoneCourses'], [/woven|bamboo|thatch|wattle|reed|mat|tre|n[uứ]a|l[aá]|ph[eê]n/i, 'woven'], [/plaster|stucco|mud|adobe|clay|v[oô]i|[dđ][aấ]t/i, 'plaster']];
const ENTRY_RULES = [[/lattice|screen|slat|louver|c[uử]a [dđ]i|song/i, 'lattice'], [/window|shutter|c[uử]a s[oổ]/i, 'tallWindows'], [/post|door|gate|c[uử]a/i, 'postDoor']];

function fixArchitecture(o) {
  if (!o || typeof o !== 'object' || o.kind !== 'shelter' || o.architecture === undefined) return '';
  const drop = why => { delete o.architecture; return why; };
  const q = o.architecture;
  if (!['house', 'stiltHouse'].includes(o.style)) return drop(`style «${o.style}» không có architecture: bỏ`);
  if (!q || typeof q !== 'object' || Array.isArray(q)) return drop('architecture không phải object: bỏ');
  const out = {};
  for (const k of ['country', 'region', 'period']) {
    const t = typeof q[k] === 'string' ? q[k].trim().replace(/\s+/g, ' ') : '';
    if (!t) return drop(`thiếu ${k}: bỏ architecture`);
    out[k] = t.length > 65 ? t.slice(0, 65).replace(/[\s,;:·-]+\S*$/, '').trim() || t.slice(0, 65) : t;
  }
  out.wall = ['plaster', 'timberBoards', 'stoneCourses', 'woven'].includes(q.wall) ? q.wall : pick(q.wall, WALL_RULES, 'plaster');
  out.entry = ['lattice', 'postDoor', 'tallWindows'].includes(q.entry) ? q.entry : pick(q.entry, ENTRY_RULES, 'postDoor');
  out.porch = typeof q.porch === 'boolean' ? q.porch : /^(true|yes|c[oó]|1)$/i.test(String(q.porch).trim());
  let pitch = typeof q.pitch === 'number' && Number.isFinite(q.pitch) ? q.pitch : parseFloat(q.pitch);
  if (!Number.isFinite(pitch)) pitch = .42;
  if (pitch > 1 && pitch <= 100) pitch /= 100;   // «45» hay «45%» nghĩa là 0,45
  out.pitch = Math.min(o.style === 'stiltHouse' ? .53 : .63, Math.max(.2, pitch));
  const extra = Object.keys(q).filter(k => !ARCH_KEYS.includes(k));
  const same = JSON.stringify(Object.keys(q).sort()) === JSON.stringify([...ARCH_KEYS].sort()) && ARCH_KEYS.every(k => q[k] === out[k]);
  if (same) return '';
  o.architecture = out;
  return `architecture đã chỉnh${extra.length ? ' (bỏ khóa ' + extra.join(', ') + ')' : ''}`;
}

function repairArchitecture(stage) {
  const notes = [];
  const note = (o, label) => { const m = fixArchitecture(o); if (m) notes.push(`${label}: ${m}`); };
  if (!stage || typeof stage !== 'object') return notes;
  (Array.isArray(stage.objects) ? stage.objects : []).forEach((o, i) => note(o, (o && o.id) || '#' + i));
  const nodes = stage.layout && Array.isArray(stage.layout.nodes) ? stage.layout.nodes : [];
  nodes.forEach((n, i) => { if (n && typeof n === 'object') note(n.part, n.id || '#' + i); });
  return notes;
}

// Lỗi thật (Wewak, cảnh 1): «Dựng cảnh 3D: đối tượng 2.rim…» lặp lại, cả truyện dừng. Vật loft cần mọi tiết diện (rim) LỒI, thứ tự NGƯỢC kim đồng hồ trên mặt x/z,
// cùng số đỉnh 3–18 và cùng đỉnh bắt đầu. AI hay viết thuận kim đồng hồ, lệch số đỉnh giữa các tiết diện, hoặc có một đỉnh lõm. Muse sửa nhẹ tay:
//  1) rim lồi nhưng thuận kim đồng hồ → đảo chiều, giữ đỉnh đầu (các tiết diện vẫn nối đúng đỉnh với nhau);
//  2) còn lệch số đỉnh hoặc có đỉnh lõm → lấy bao lồi từng tiết diện, chọn cùng số đỉnh cách đều, bắt đầu gần đỉnh đầu mà AI đã ghi;
//  3) wall dày hơn lòng vật → giảm cho vừa (quá mỏng thì bỏ wall, vật đặc).
// Tiết diện hỏng hẳn (không đủ 3 điểm khác nhau) thì để nguyên: bộ soát báo như cũ.
const LOFT_EPS = 1e-7, LOFT_LIM = 12;
const lcross = (a, b, c) => (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]);
const fin = v => typeof v === 'number' && Number.isFinite(v);

function cleanRim(rim) {
  if (!Array.isArray(rim)) return null;
  const out = [];
  for (const q of rim) {
    if (!Array.isArray(q) || q.length < 2) return null;
    const x = Number(q[0]), z = Number(q[1]);
    if (!Number.isFinite(x) || !Number.isFinite(z)) return null;
    const pt = [Math.max(-LOFT_LIM, Math.min(LOFT_LIM, x)), Math.max(-LOFT_LIM, Math.min(LOFT_LIM, z))];
    if (out.length && Math.hypot(pt[0] - out.at(-1)[0], pt[1] - out.at(-1)[1]) < .004) continue;
    out.push(pt);
  }
  if (out.length > 1 && Math.hypot(out[0][0] - out.at(-1)[0], out[0][1] - out.at(-1)[1]) < .004) out.pop();
  return out;
}
// mọi đỉnh khác nằm cùng một phía của từng cạnh (dir = 1: ngược kim đồng hồ, -1: thuận), đúng ngưỡng của bộ soát
function convexDir(pts, dir) {
  const n = pts.length;
  if (n < 3) return false;
  for (let j = 0; j < n; j++) {
    const a = pts[j], b = pts[(j + 1) % n];
    for (let m = 0; m < n; m++) if (m !== j && m !== (j + 1) % n && dir * lcross(a, b, pts[m]) < LOFT_EPS) return false;
  }
  return true;
}
// bao lồi (Andrew), ngược kim đồng hồ; bỏ đỉnh gần thẳng hàng đến khi qua ngưỡng của bộ soát
function hullOf(pts) {
  const p = [...pts].sort((a, b) => a[0] - b[0] || a[1] - b[1]);
  if (p.length < 3) return null;
  const half = list => { const h = []; for (const q of list) { while (h.length >= 2 && lcross(h.at(-2), h.at(-1), q) <= 1e-6) h.pop(); h.push(q); } h.pop(); return h; };
  let h = [...half(p), ...half([...p].reverse())];
  while (h.length >= 3 && !convexDir(h, 1)) {
    let worst = 0, best = Infinity;
    h.forEach((v, i) => { const t = lcross(h[(i + h.length - 1) % h.length], v, h[(i + 1) % h.length]); if (t < best) { best = t; worst = i; } });
    h = h.filter((_, i) => i !== worst);
  }
  return h.length >= 3 ? h : null;
}
const centroid = pts => [0, 1].map(k => pts.reduce((s, q) => s + q[k], 0) / pts.length);
// chọn n đỉnh cách đều của bao lồi, bắt đầu từ đỉnh gần góc của đỉnh đầu mà AI đã viết
function pickCommon(hull, n, first) {
  const c = centroid(hull), ang = q => Math.atan2(q[1] - c[1], q[0] - c[0]);
  const want = ang(first), diff = q => { let d = Math.abs(ang(q) - want) % (2 * Math.PI); return d > Math.PI ? 2 * Math.PI - d : d; };
  let s = 0; hull.forEach((q, i) => { if (diff(q) < diff(hull[s])) s = i; });
  const rot = [...hull.slice(s), ...hull.slice(0, s)];
  return Array.from({ length: n }, (_, k) => rot[Math.floor(k * rot.length / n)]);
}

function fixLoft(o) {
  if (!o || o.kind !== 'loft' || !Array.isArray(o.sections) || o.sections.length < 2 || o.sections.length > 9) return '';
  const secs = o.sections;
  if (secs.some(s => !s || typeof s !== 'object' || Array.isArray(s) || !Array.isArray(s.rim))) return '';
  const before = JSON.stringify(secs.map(s => s.rim)), wallBefore = o.wall;
  const first = secs.map(s => (Array.isArray(s.rim[0]) ? [Number(s.rim[0][0]), Number(s.rim[0][1])] : [NaN, NaN]));
  let rims = secs.map(s => cleanRim(s.rim));
  if (rims.some(r => !r || r.length < 3)) return '';
  const steps = [];
  rims = rims.map(r => (!convexDir(r, 1) && convexDir(r, -1) ? [r[0], ...r.slice(1).reverse()] : r));
  const n0 = rims[0].length;
  if (!(n0 <= 18 && rims.every(r => r.length === n0 && convexDir(r, 1)))) {
    const hulls = rims.map(hullOf);
    if (hulls.some(h => !h)) return '';
    const n = Math.min(18, ...hulls.map(h => h.length));
    rims = hulls.map((h, i) => pickCommon(h, n, Number.isFinite(first[i][0]) ? first[i] : h[0]));
    if (!rims.every(r => convexDir(r, 1))) return '';
    steps.push(`tiết diện lấy bao lồi, cùng ${n} đỉnh`);
  } else if (JSON.stringify(rims) !== before) steps.push('rim đảo về ngược kim đồng hồ');
  secs.forEach((s, i) => { s.rim = rims[i]; });
  // wall: phải nhỏ hơn 0,65 khoảng cách từ tâm tới cạnh gần nhất và vừa chỗ cho đáy (mốc thứ hai)
  if (o.wall !== undefined) {
    let w = Number(o.wall), room = Infinity;
    for (const r of rims) {
      const c = centroid(r);
      r.forEach((a, j) => { const b = r[(j + 1) % r.length]; room = Math.min(room, lcross(a, b, c) / Math.hypot(b[0] - a[0], b[1] - a[1])); });
    }
    if (!fin(w)) w = NaN;
    else {
      if (w >= room * .65) w = room * .6;
      if (secs[1] && fin(Number(secs[1].y)) && fin(Number(secs[0].y)) && Number(secs[1].y) - Number(secs[0].y) < w * .5) w = (Number(secs[1].y) - Number(secs[0].y)) * .45;
      w = Math.min(.1, w);
    }
    if (!(w >= .005)) { delete o.wall; steps.push('bỏ wall (lòng vật quá hẹp)'); }
    else if (w !== wallBefore) { o.wall = Math.round(w * 1e4) / 1e4; steps.push(`wall ${wallBefore} → ${o.wall}`); }
  }
  return steps.length ? 'loft đã chỉnh: ' + steps.join('; ') : '';
}

function repairLofts(stage) {
  const notes = [], seen = new Set();
  const walk = (v, label, depth) => {
    if (!v || typeof v !== 'object' || depth > 9 || seen.has(v)) return;
    seen.add(v);
    const here = !Array.isArray(v) && typeof v.id === 'string' ? v.id : label;
    if (!Array.isArray(v) && v.kind === 'loft') { const m = fixLoft(v); if (m) notes.push(`${here}: ${m}`); }
    for (const c of Object.values(v)) walk(c, here, depth + 1);
  };
  if (stage && typeof stage === 'object') { walk(stage.objects, '#objects', 0); walk(stage.layout, '#layout', 0); }
  return notes;
}

module.exports = { repairLayoutKinds, repairArchitecture, fixArchitecture, repairLofts, fixLoft, LAYOUT_KINDS, PART_KINDS };
