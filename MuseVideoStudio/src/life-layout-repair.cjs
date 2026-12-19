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

module.exports = { repairLayoutKinds, LAYOUT_KINDS, PART_KINDS };
