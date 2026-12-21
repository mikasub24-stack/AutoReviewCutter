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

module.exports = { repairLayoutKinds, repairArchitecture, fixArchitecture, LAYOUT_KINDS, PART_KINDS };
