// Bến đá cho cảnh trên mặt biển: kịch bản đôi khi đặt bộ binh giữa mặt nước (cả nền là nước, tàu là vật tĩnh).
// Người không thể đứng trên nước, nên dưới mỗi nhóm lính dựng một bến đá nhô lên khỏi sóng. Thuần tính toán, không phụ thuộc THREE.
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const smooth = t => { t = clamp(t, 0, 1); return t * t * (3 - 2 * t); };

export const QUAY_TOP = 1.1;     // mặt bến cao hơn mặt nước (m); sóng ≤ 0,3 m
export const QUAY_RAMP = .9;     // bề rộng mép bến dốc xuống nước (m)
export const QUAY_MARGIN = 3.5;  // bến rộng hơn lính mỗi phía (m), lính không bao giờ đứng trên mép dốc

// gom các điểm đứng thành cụm (các điểm cách nhau ≤ link thì cùng một bến)
export function clusterSpots(spots, link = 9) {
  const n = spots.length, parent = Array.from({ length: n }, (_, i) => i);
  const find = i => { while (parent[i] !== i) { parent[i] = parent[parent[i]]; i = parent[i]; } return i; };
  for (let i = 0; i < n; i++) for (let j = i + 1; j < n; j++) if (Math.hypot(spots[i][0] - spots[j][0], spots[i][1] - spots[j][1]) <= link) parent[find(i)] = find(j);
  const groups = new Map(); for (let i = 0; i < n; i++) { const r = find(i); if (!groups.has(r)) groups.set(r, []); groups.get(r).push(spots[i]); }
  return [...groups.values()];
}

// hộp bao từng cụm + lề; các hộp chạm nhau thì gộp, để bến không thành các mảnh vụn
export function quayRects(spots, opts = {}) {
  const margin = opts.margin ?? QUAY_MARGIN, minSize = opts.minSize ?? 8;
  let rects = clusterSpots(spots, opts.link ?? 9).map(g => {
    let x0 = Infinity, x1 = -Infinity, z0 = Infinity, z1 = -Infinity;
    for (const [x, z] of g) { x0 = Math.min(x0, x); x1 = Math.max(x1, x); z0 = Math.min(z0, z); z1 = Math.max(z1, z); }
    x0 -= margin; x1 += margin; z0 -= margin; z1 += margin;
    const gx = Math.max(0, minSize - (x1 - x0)) / 2, gz = Math.max(0, minSize - (z1 - z0)) / 2;
    return { x0: x0 - gx, x1: x1 + gx, z0: z0 - gz, z1: z1 + gz };
  });
  for (let again = true; again;) {
    again = false;
    outer: for (let i = 0; i < rects.length; i++) for (let j = i + 1; j < rects.length; j++) {
      const a = rects[i], b = rects[j];
      if (a.x0 <= b.x1 + 1 && b.x0 <= a.x1 + 1 && a.z0 <= b.z1 + 1 && b.z0 <= a.z1 + 1) {
        rects[i] = { x0: Math.min(a.x0, b.x0), x1: Math.max(a.x1, b.x1), z0: Math.min(a.z0, b.z0), z1: Math.max(a.z1, b.z1) };
        rects.splice(j, 1); again = true; break outer;
      }
    }
  }
  return rects;
}

// tàu tĩnh trong cảnh (kind watercraft): hộp xoay theo yaw; bến chừa chỗ cho thân tàu, tàu như đang neo cạnh bến
export function boatBoxes(objects) {
  const out = [];
  for (const o of objects || []) {
    if (!o || o.kind !== 'watercraft' || !Array.isArray(o.at) || !Array.isArray(o.size)) continue;
    out.push({ id: o.id, x: +o.at[0] || 0, z: +o.at[2] || 0, hw: Math.max(.5, (+o.size[0] || 3) / 2), hl: Math.max(1, (+o.size[2] || 8) / 2), yaw: +o.yaw || 0 });
  }
  return out;
}
// khoảng cách có dấu từ điểm tới hộp tàu: <0 ở trong thân tàu
function boatDist(b, x, z) {
  const dx = x - b.x, dz = z - b.z, c = Math.cos(b.yaw), s = Math.sin(b.yaw);
  const lx = dx * c - dz * s, lz = dx * s + dz * c;   // về toạ độ của tàu (three: x' = x·cos + z·sin ; ngược lại ở đây)
  const qx = Math.abs(lx) - b.hw, qz = Math.abs(lz) - b.hl;
  return Math.hypot(Math.max(qx, 0), Math.max(qz, 0)) + Math.min(Math.max(qx, qz), 0);
}

// độ cao bến nhô lên so với mặt nước tại (x, z); 0 ngoài bến, QUAY_TOP trên mặt bến, dốc ở mép và quanh thân tàu
export function makeQuay(rects, boats = []) {
  const top = QUAY_TOP;
  const surface = (x, z) => {   // độ cao thật của mặt bến (âm = chìm dưới nước), dùng chung cho lưới hiển thị
    let best = -Infinity;
    for (const r of rects) {
      const d = Math.min(x - r.x0, r.x1 - x, z - r.z0, r.z1 - z);
      if (d <= -QUAY_RAMP) continue;
      const s = smooth((d + .15) / QUAY_RAMP);
      best = Math.max(best, top * s - .5 * (1 - s));
    }
    if (best === -Infinity) return -.5;
    for (const b of boats) { const d = boatDist(b, x, z), s = smooth((d - .3) / QUAY_RAMP); best = best * s - .5 * (1 - s); if (s <= 0) break; }
    return best;
  };
  return { rects, boats, top, surface, raise: (x, z) => Math.max(0, surface(x, z)) };
}

// điểm lính sẽ đứng: mỗi mốc kịch bản × từng người trong đội, cộng điểm giữa hai mốc (đội đang đi)
export function unitSpots(units, headingOf, slotOf) {
  const spots = [];
  for (const u of units || []) {
    if (!u || (u.kind !== 'infantry' && u.kind !== 'cavalry') || !Array.isArray(u.keys)) continue;
    const pts = [];
    u.keys.forEach((k, i) => { if (!k || !Array.isArray(k.at)) return; pts.push({ x: +k.at[0], z: +k.at[1], p: k.p ?? 0 }); const nx = u.keys[i + 1]; if (nx && Array.isArray(nx.at) && (nx.do === 'move' || k.do === 'move' || k.do === 'advance' || k.do === 'retreat')) pts.push({ x: (+k.at[0] + +nx.at[0]) / 2, z: (+k.at[1] + +nx.at[1]) / 2, p: ((k.p ?? 0) + (nx.p ?? 0)) / 2 }); });
    for (const q of pts) { const yaw = headingOf(u, q.p); for (let j = 0; j < u.count; j++) { const [ox, oz] = slotOf(u, j, u.count, yaw); spots.push([q.x + ox, q.z + oz]); } }
  }
  return spots;
}
