// Bản vẽ hình của Live3D: một hình là danh sách bộ phận, mỗi bộ phận có kiểu tạo hình, số đo (mét), vị trí, góc xoay, vật liệu, số lượng.
// Tệp này không cần three.js: Muse (node) và Live3D (trình duyệt) dùng chung để soát bản vẽ TRƯỚC khi dựng.
// Không có mẫu có sẵn nào được lấy thay: bản vẽ thiếu gì thì báo đúng chỗ thiếu để người viết (Muse hoặc người dùng) sửa.

export const KINDS = {
  box: { vi: 'khối bo cạnh', need: ['w', 'h', 'd'] },
  cylinder: { vi: 'ống trụ', need: ['r', 'h'] },
  cone: { vi: 'nón', need: ['r', 'h'] },
  sphere: { vi: 'cầu', need: ['r'] },
  torus: { vi: 'vòng', need: ['R', 'r'] },
  lathe: { vi: 'thân tiện tròn', need: ['profile'] },
  tube: { vi: 'thanh uốn', need: ['path', 'r'] },
  extrude: { vi: 'tấm cắt theo đường viền', need: ['outline', 'depth'] },
  plane: { vi: 'tấm mỏng', need: ['w', 'd'] },
};
export const MATERIALS = {
  wood: { vi: 'gỗ', color: '#7a5a3a', rough: .8, metal: 0 }, bamboo: { vi: 'tre', color: '#b59a5a', rough: .6, metal: 0 },
  thatch: { vi: 'tranh, lá lợp', color: '#9a8450', rough: .95, metal: 0 }, leaf: { vi: 'lá', color: '#3f6a2e', rough: .7, metal: 0 },
  metal: { vi: 'sắt thép', color: '#5c6166', rough: .45, metal: .85 }, bronze: { vi: 'đồng', color: '#8c6a3a', rough: .38, metal: .9 },
  brass: { vi: 'đồng thau', color: '#b08d48', rough: .32, metal: .9 }, ceramic: { vi: 'gốm', color: '#a7744f', rough: .55, metal: 0 },
  glaze: { vi: 'men gốm', color: '#5f7d7a', rough: .2, metal: 0 }, stone: { vi: 'đá', color: '#8a877f', rough: .9, metal: 0 },
  brick: { vi: 'gạch', color: '#8e5a44', rough: .9, metal: 0 }, earth: { vi: 'đất', color: '#7b6549', rough: 1, metal: 0 },
  plaster: { vi: 'vữa', color: '#c9bfa8', rough: .9, metal: 0 }, cloth: { vi: 'vải', color: '#6b6a4a', rough: .95, metal: 0 },
  canvas: { vi: 'vải bạt', color: '#7d7656', rough: .95, metal: 0 }, rope: { vi: 'dây thừng', color: '#9c8a66', rough: 1, metal: 0 },
  rattan: { vi: 'mây', color: '#b8955c', rough: .7, metal: 0 }, glass: { vi: 'kính', color: '#cfe3e8', rough: .05, metal: 0, glass: true },
  paint: { vi: 'sơn', color: '#4c5a3a', rough: .5, metal: 0 }, rubber: { vi: 'cao su', color: '#222222', rough: .85, metal: 0 },
  paper: { vi: 'giấy', color: '#e8e0c8', rough: .9, metal: 0 },
};
const num = x => typeof x === 'number' && Number.isFinite(x);
const vec = (a, d = 0) => Array.isArray(a) && a.length === 3 && a.every(num) ? a.slice() : [d, d, d];
const pts2 = a => Array.isArray(a) && a.length >= 2 && a.every(p => Array.isArray(p) && p.length === 2 && p.every(num));
const pts3 = a => Array.isArray(a) && a.length >= 2 && a.every(p => Array.isArray(p) && p.length === 3 && p.every(num));
const MAX = 400;   // m: đủ cho cầu, tàu; lớn hơn là viết sai đơn vị

// Chuẩn hóa: điền mặc định, giữ nguyên ý người viết. Trả về { spec, problems }.
export function normalizeShape(raw) {
  const problems = [], parts = [];
  if (!raw || typeof raw !== 'object') return { spec: null, problems: ['Bản vẽ trống.'] };
  const name = String(raw.name || '').trim() || 'Hình mới';
  const list = Array.isArray(raw.parts) ? raw.parts : [];
  if (!list.length) problems.push(`«${name}» chưa có bộ phận nào.`);
  const ids = new Set();
  list.forEach((p, i) => {
    const label = String(p && (p.name || p.id) || `bộ phận ${i + 1}`);
    if (!p || typeof p !== 'object') { problems.push(`Bộ phận ${i + 1} không đọc được.`); return; }
    const k = KINDS[p.kind];
    if (!k) { problems.push(`«${label}»: kiểu «${p.kind}» không có; dùng một trong: ${Object.keys(KINDS).join(', ')}.`); return; }
    for (const f of k.need) {
      const v = p[f];
      const ok = f === 'profile' || f === 'outline' ? pts2(v) : f === 'path' ? pts3(v) : num(v) && v > 0 && v < MAX;
      if (!ok) problems.push(`«${label}» (${k.vi}): thiếu hoặc sai số đo «${f}».`);
    }
    const id = String(p.id || p.name || `p${i + 1}`);
    if (ids.has(id)) problems.push(`Hai bộ phận cùng tên «${id}»: đặt tên khác nhau để soát và nối được.`);
    ids.add(id);
    const mat = typeof p.mat === 'string' ? { type: p.mat } : (p.mat && typeof p.mat === 'object' ? { ...p.mat } : { type: 'wood' });
    if (!MATERIALS[mat.type]) { problems.push(`«${label}»: vật liệu «${mat.type}» không có; dùng một trong: ${Object.keys(MATERIALS).join(', ')}.`); mat.type = 'wood'; }
    const rep = p.repeat && typeof p.repeat === 'object' ? { n: Math.max(1, Math.min(400, Math.round(+p.repeat.n || 1))), mode: ['line', 'ring', 'grid'].includes(p.repeat.mode) ? p.repeat.mode : 'line', step: vec(p.repeat.step, 0), radius: num(p.repeat.radius) ? p.repeat.radius : 0, cols: Math.max(1, Math.round(+p.repeat.cols || 1)), axis: ['x', 'y', 'z'].includes(p.repeat.axis) ? p.repeat.axis : 'y', jitter: num(p.repeat.jitter) ? p.repeat.jitter : 0 } : null;
    const scl = Array.isArray(p.scl) ? vec(p.scl, 1) : num(p.scl) ? [p.scl, p.scl, p.scl] : [1, 1, 1];
    parts.push({ ...p, id, name: String(p.name || id), mat, pos: vec(p.pos, 0), rot: vec(p.rot, 0), scl, repeat: rep, wall: num(p.wall) && p.wall > 0 ? p.wall : 0, attach: p.attach ? String(p.attach) : '' });
  });
  for (const p of parts) if (p.attach && !ids.has(p.attach)) problems.push(`«${p.name}» gắn vào «${p.attach}» nhưng không có bộ phận đó.`);
  const spec = { v: 1, name, about: String(raw.about || ''), place: raw.place ? String(raw.place) : '', era: raw.era ? String(raw.era) : '', parts, expect: Array.isArray(raw.expect) ? raw.expect : [] };
  return { spec, problems };
}

// Số lượng thật của một bộ phận (tính cả lặp)
export const countOf = p => p.repeat ? p.repeat.n : 1;
const matchPart = (p, q) => { const re = q instanceof RegExp ? q : new RegExp(String(q).replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'i'); return re.test(p.id) || re.test(p.name) || (p.tags || []).some(t => re.test(t)); };

// Soát bản vẽ theo yêu cầu: expect = [{ part: 'ghế', count: 2, hollow: true, mat: 'wood', kind: 'tube', min: {r:..}, max: {w:..} }]
// Trả về danh sách lỗi tiếng Việt, mỗi lỗi nói đúng bộ phận nào sai và sai gì.
export function checkShape(spec, expect = spec?.expect || []) {
  const out = [];
  if (!spec) return ['Bản vẽ trống.'];
  for (const e of expect) {
    if (!e || !e.part) continue;
    const hit = spec.parts.filter(p => matchPart(p, e.part)), n = hit.reduce((s, p) => s + countOf(p), 0), lab = e.label || e.part;
    if (!hit.length) { out.push(`Thiếu «${lab}».`); continue; }
    if (num(e.count) && n !== e.count) out.push(`«${lab}» cần ${e.count}, bản vẽ có ${n}.`);
    if (num(e.minCount) && n < e.minCount) out.push(`«${lab}» cần ít nhất ${e.minCount}, bản vẽ có ${n}.`);
    for (const p of hit) {
      if (e.hollow === true && !isHollow(p)) out.push(`«${p.name}» phải rỗng (có thành dày «wall»), bản vẽ đang đặc.`);
      if (e.hollow === false && isHollow(p)) out.push(`«${p.name}» phải đặc, bản vẽ đang rỗng.`);
      if (e.kind && p.kind !== e.kind) out.push(`«${p.name}» phải là ${KINDS[e.kind]?.vi || e.kind}, bản vẽ dùng ${KINDS[p.kind]?.vi || p.kind}.`);
      if (e.mat && p.mat.type !== e.mat) out.push(`«${p.name}» phải bằng ${MATERIALS[e.mat]?.vi || e.mat}, bản vẽ dùng ${MATERIALS[p.mat.type]?.vi}.`);
      if (e.curved && p.kind !== 'tube' && p.kind !== 'torus' && p.kind !== 'lathe') out.push(`«${p.name}» phải cong (thanh uốn, vòng hoặc thân tiện), bản vẽ đang thẳng.`);
      if (e.closed && p.kind === 'torus' && num(p.arc) && p.arc < 360) out.push(`«${p.name}» phải là vòng kín, bản vẽ chỉ có ${p.arc}°.`);
      for (const [k, v] of Object.entries(e.min || {})) { const x = dimOf(p, k); if (num(x) && x < v) out.push(`«${p.name}»: ${k} = ${x} m, cần ít nhất ${v} m.`); }
      for (const [k, v] of Object.entries(e.max || {})) { const x = dimOf(p, k); if (num(x) && x > v) out.push(`«${p.name}»: ${k} = ${x} m, cần nhiều nhất ${v} m.`); }
    }
  }
  return out;
}
const isHollow = p => p.wall > 0 && ['cylinder', 'cone', 'sphere', 'lathe', 'box'].includes(p.kind) || p.kind === 'tube' && p.hollow === true;
function dimOf(p, k) { const b = localBox(p); if (k === 'width') return +(b.max[0] - b.min[0]).toFixed(3); if (k === 'height') return +(b.max[1] - b.min[1]).toFixed(3); if (k === 'depth') return +(b.max[2] - b.min[2]).toFixed(3); return p[k]; }

// Hộp bao của một bộ phận trong hệ tọa độ riêng (chưa xoay, chưa lặp), tính bằng số đo: dùng để soát chỗ nối mà không cần dựng.
export function localBox(p) {
  const s = p.scl || [1, 1, 1]; let mn = [0, 0, 0], mx = [0, 0, 0];
  switch (p.kind) {
    case 'box': mn = [-p.w / 2, -p.h / 2, -p.d / 2]; mx = [p.w / 2, p.h / 2, p.d / 2]; break;
    case 'cylinder': case 'cone': { const r = Math.max(p.r, p.rTop ?? p.r); mn = [-r, -p.h / 2, -r]; mx = [r, p.h / 2, r]; break; }
    case 'sphere': mn = [-p.r, -p.r, -p.r]; mx = [p.r, p.r, p.r]; break;
    case 'torus': { const R = p.R + p.r; mn = [-R, -R, -p.r]; mx = [R, R, p.r]; break; }
    case 'lathe': { const xs = p.profile.map(q => Math.abs(q[0])), ys = p.profile.map(q => q[1]), r = Math.max(...xs); mn = [-r, Math.min(...ys), -r]; mx = [r, Math.max(...ys), r]; break; }
    case 'tube': { for (let a = 0; a < 3; a++) { mn[a] = Math.min(...p.path.map(q => q[a])) - p.r; mx[a] = Math.max(...p.path.map(q => q[a])) + p.r; } break; }
    case 'extrude': { const xs = p.outline.map(q => q[0]), ys = p.outline.map(q => q[1]); mn = [Math.min(...xs), Math.min(...ys), 0]; mx = [Math.max(...xs), Math.max(...ys), p.depth]; break; }
    case 'plane': mn = [-p.w / 2, 0, -p.d / 2]; mx = [p.w / 2, .002, p.d / 2]; break;
  }
  return { min: mn.map((v, i) => v * s[i]), max: mx.map((v, i) => v * s[i]) };
}

// Ma trận xoay (độ, thứ tự XYZ như three.js) áp lên một điểm
function rotXYZ(v, r) {
  const [ax, ay, az] = r.map(d => d * Math.PI / 180), [cx, sx, cy, sy, cz, sz] = [Math.cos(ax), Math.sin(ax), Math.cos(ay), Math.sin(ay), Math.cos(az), Math.sin(az)];
  // three.js Euler XYZ: M = Rx * Ry * Rz
  let [x, y, z] = v;
  [x, y] = [x * cz - y * sz, x * sz + y * cz];
  [x, z] = [x * cy + z * sy, -x * sy + z * cy];
  [y, z] = [y * cx - z * sx, y * sx + z * cx];
  return [x, y, z];
}
// Vị trí từng bản sao của một bộ phận lặp (cùng công thức với lúc dựng)
export function copiesOf(p) {
  const r = p.repeat; if (!r || r.n <= 1) return [{ pos: [0, 0, 0], rot: [0, 0, 0] }];
  const out = [];
  for (let i = 0; i < r.n; i++) {
    if (r.mode === 'ring') { const a = i / r.n * Math.PI * 2, deg = i / r.n * 360; out.push(r.axis === 'y' ? { pos: [Math.sin(a) * r.radius, 0, Math.cos(a) * r.radius], rot: [0, deg, 0] } : r.axis === 'x' ? { pos: [0, Math.sin(a) * r.radius, Math.cos(a) * r.radius], rot: [deg, 0, 0] } : { pos: [Math.cos(a) * r.radius, Math.sin(a) * r.radius, 0], rot: [0, 0, deg] }); }
    else if (r.mode === 'grid') { const c = i % r.cols, w = Math.floor(i / r.cols); out.push({ pos: [c * r.step[0], 0, w * r.step[2]], rot: [0, 0, 0] }); }
    else out.push({ pos: r.step.map(s => s * i), rot: [0, 0, 0] });
  }
  return out;
}
// Hộp bao trong hệ tọa độ của cả hình (có xoay, có gắn vào bộ phận cha, có lặp)
export function worldBoxes(spec) {
  const byId = new Map(spec.parts.map(p => [p.id, p])), base = new Map();
  const origin = (p, seen = new Set()) => { if (base.has(p.id)) return base.get(p.id); let o = p.pos.slice(); if (p.attach && byId.has(p.attach) && !seen.has(p.id)) { seen.add(p.id); const q = origin(byId.get(p.attach), seen); o = o.map((v, i) => v + q[i]); } base.set(p.id, o); return o; };
  const out = [];
  for (const p of spec.parts) {
    const lb = localBox(p), o = origin(p), corners = [];
    for (const x of [lb.min[0], lb.max[0]]) for (const y of [lb.min[1], lb.max[1]]) for (const z of [lb.min[2], lb.max[2]]) corners.push([x, y, z]);
    for (const c of copiesOf(p)) {
      const mn = [Infinity, Infinity, Infinity], mx = [-Infinity, -Infinity, -Infinity];
      for (const k of corners) { const v = rotXYZ(rotXYZ(k, p.rot), c.rot).map((q, i) => q + c.pos[i] + o[i]); for (let a = 0; a < 3; a++) { mn[a] = Math.min(mn[a], v[a]); mx[a] = Math.max(mx[a], v[a]); } }
      out.push({ id: p.id, name: p.name, min: mn, max: mx, free: !!p.free });
    }
  }
  return out;
}
// Chỗ nối: mọi bộ phận phải chạm ít nhất một bộ phận khác (trừ khi ghi free: true, ví dụ vật rời đặt cạnh). Khe hở > tol thì báo.
export function checkJoins(spec, tol = .02) {
  const bx = worldBoxes(spec), out = [], gap = (a, b) => Math.max(0, ...[0, 1, 2].map(i => Math.max(a.min[i] - b.max[i], b.min[i] - a.max[i])));
  if (bx.length < 2) return out;
  const byPart = new Map(); for (const b of bx) (byPart.get(b.id) || byPart.set(b.id, []).get(b.id)).push(b);
  for (const [id, mine] of byPart) {
    if (mine[0].free) continue;
    const others = bx.filter(b => b.id !== id);
    if (!others.length) continue;
    const g = Math.min(...mine.map(a => Math.min(...others.map(b => gap(a, b)))));
    if (g > tol) out.push(`«${mine[0].name}» không nối vào bộ phận nào (hở ${g.toFixed(2)} m): dời lại hoặc ghi rõ «attach».`);
  }
  return out;
}
// Soát toàn bộ: số đo, yêu cầu, chỗ nối. Muse dùng để trả lời lại cho người viết bản vẽ trước khi gửi Live3D.
export function reviewShape(raw, expect) {
  const { spec, problems } = normalizeShape(raw);
  if (!spec) return { ok: false, spec, problems };
  const bad = problems.length ? problems : [...checkShape(spec, expect || spec.expect), ...checkJoins(spec)];
  return { ok: !bad.length, spec, problems: bad };
}
