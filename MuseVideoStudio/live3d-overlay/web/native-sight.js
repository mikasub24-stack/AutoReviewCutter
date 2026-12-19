// Tầm nhìn qua địa hình (thuần, không cần THREE).
// - flattenFightHills: đồi cao nằm đúng chỗ hai bên đánh nhau thì hạ thành gò thấp, để thấy lính thay vì chỉ thấy vách đồi.
// - blockedByGround: lính không bắn xuyên đồi (tia từ nòng súng tới mục tiêu bị mặt đất che).
// hgt(x, z) là hàm độ cao mặt đất; điểm là {x, y, z}.

export const FIGHT_HILL_MAX = 2.2;   // mét: gò thấp mà lính đứng được và nhìn thấy nhau

// ns là nativeStage của cảnh. Trả về ns nguyên bản nếu không cần đổi, ngược lại một bản sao đã hạ độ cao các đồi
// (terrain.features kind "hill" cao hơn FIGHT_HILL_MAX) mà mốc của một đơn vị trong battle.units nằm trong vòng của đồi.
export function flattenFightHills(ns, maxH = FIGHT_HILL_MAX, grow = 1.25) {
  const t = ns && ns.terrain, feats = t && Array.isArray(t.features) ? t.features : null, units = ns && ns.battle && ns.battle.units;
  if (!feats || !Array.isArray(units)) return ns;
  const pts = [];
  for (const u of units) for (const k of (u && u.keys) || []) if (k && Array.isArray(k.at) && k.at.length >= 2 && Number.isFinite(k.at[0]) && Number.isFinite(k.at[1])) pts.push(k.at);
  if (!pts.length) return ns;
  let changed = false;
  const features = feats.map(f => {
    if (!f || f.kind !== 'hill' || !(f.height > maxH) || !Array.isArray(f.center)) return f;
    const r = Array.isArray(f.radius) ? f.radius : [f.radius, f.radius], rx = Math.max(1, +r[0] || 1), rz = Math.max(1, +r[1] || +r[0] || 1);
    const rot = !!f.yaw;   // đồi xoay thì dùng vòng tròn bao ngoài
    const inside = pts.some(([x, z]) => { const dx = x - f.center[0], dz = z - f.center[1]; return rot ? Math.hypot(dx, dz) <= Math.max(rx, rz) * grow : Math.hypot(dx / rx, dz / rz) <= grow; });
    if (!inside) return f;
    changed = true;
    return { ...f, height: maxH };
  });
  return changed ? { ...ns, terrain: { ...t, features } } : ns;
}

// Mức phải nâng điểm đầu p (mét) để tia p -> a thoát khỏi mặt đất; <= 0 là đã nhìn thấy nhau.
// from/to là đoạn của tia được xét (tránh sát hai đầu, nơi mặt đất là chỗ đứng của chính nó).
export function sightNeed(hgt, p, a, margin = .4, from = .05, to = .93, n = 14) {
  let need = 0;
  for (let i = 0; i <= n; i++) {
    const t = from + (to - from) * i / n;
    const gap = hgt(p.x + (a.x - p.x) * t, p.z + (a.z - p.z) * t) + margin - (p.y + (a.y - p.y) * t);
    if (gap > 0) need = Math.max(need, gap / (1 - t));   // nâng điểm đầu dy thì tia cao thêm dy * (1 - t) tại t
  }
  return need;
}

export function blockedByGround(hgt, p, a, margin = .25) { return sightNeed(hgt, p, a, margin, .05, .95, 10) > 0; }

// Điểm mốc (x, z) của mọi đơn vị trong battle.units, bỏ mốc cố ý đứng trên cao (key.high: trên tường, tháp).
function fightPoints(ns) {
  const units = ns && ns.battle && ns.battle.units, out = [];
  if (!Array.isArray(units)) return out;
  for (const u of units) for (const k of (u && u.keys) || []) {
    if (!k || k.high || !Array.isArray(k.at) || !Number.isFinite(k.at[0]) || !Number.isFinite(k.at[1])) continue;
    out.push({ x: k.at[0], z: k.at[1], side: u.side });
  }
  return out;
}

// Khối cao, rộng (đồi đá, vách, nhà lớn do kịch bản dựng) nằm đúng chỗ lính đứng thì lính chui vào trong khối, đạn ghim vào vách.
// Dời khối ra khỏi chỗ đánh nhau, ưu tiên ra phía sau bên đang tiến (làm phông nền). env.solids: [{id, box: {min, max}, meshes}].
// Trả về danh sách {id, dx, dz} các khối đã dời. Gọi sau khi dựng cảnh.
export function moveBlockersOffFight(env, ns, opt = {}) {
  const solids = env && env.solids, pts = fightPoints(ns), moved = [];
  if (!Array.isArray(solids) || !solids.length || !pts.length) return moved;
  const m = opt.margin ?? .9, maxShift = opt.maxShift ?? 28, minH = opt.minHeight ?? 3, minSpan = opt.minSpan ?? 5, minArea = opt.minArea ?? 60;
  const cen = side => { const q = pts.filter(p => p.side === side); return q.length ? { x: q.reduce((a, p) => a + p.x, 0) / q.length, z: q.reduce((a, p) => a + p.z, 0) / q.length } : null; };
  const ca = cen('a') || cen(pts[0].side), cb = cen('b') || cen(pts[pts.length - 1].side);
  let ax = cb.x - ca.x, az = cb.z - ca.z; const al = Math.hypot(ax, az) || 1; ax /= al; az /= al;   // chiều từ bên a sang bên b
  for (const sd of solids) {
    const b = sd.box; if (!b || !b.min || !b.max) continue;
    const w = b.max.x - b.min.x, d = b.max.z - b.min.z;
    if (b.max.y - b.min.y < minH || Math.min(w, d) < minSpan || w * d < minArea) continue;   // chỉ khối lớn như đồi đá, vách; bunker, cổng, tường, nhà nhỏ giữ nguyên
    const hit = (x0, x1, z0, z1) => pts.some(p => p.x > x0 - m && p.x < x1 + m && p.z > z0 - m && p.z < z1 + m);
    if (!hit(b.min.x, b.max.x, b.min.z, b.max.z)) continue;
    const cands = [];
    for (const [dx, dz] of [[0, -1], [0, 1], [-1, 0], [1, 0]]) {
      for (let k = 1; k <= maxShift; k++) if (!hit(b.min.x + dx * k, b.max.x + dx * k, b.min.z + dz * k, b.max.z + dz * k)) { cands.push({ dx: dx * k, dz: dz * k, k, dot: dx * ax + dz * az }); break; }
    }
    if (!cands.length) continue;
    const behind = cands.filter(c => c.dot > .7 && c.k <= 25).sort((p, q) => p.k - q.k)[0];
    const best = behind || cands.sort((p, q) => p.k - q.k)[0];
    let o = sd.meshes && sd.meshes[0]; while (o && o.name !== sd.id) o = o.parent;
    if (!o || !o.position) continue;
    o.position.x += best.dx; o.position.z += best.dz;
    b.min.x += best.dx; b.max.x += best.dx; b.min.z += best.dz; b.max.z += best.dz;
    if (o.updateMatrixWorld) o.updateMatrixWorld(true);
    moved.push({ id: sd.id, dx: best.dx, dz: best.dz });
  }
  return moved;
}
