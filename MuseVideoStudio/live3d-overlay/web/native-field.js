// Bố trí chiến trường: công sự (bao cát, hào, lô cốt, rào thép gai, chông sắt, hàng cọc thời cổ) và đồi cát / gò đất.
// Module thuần (không THREE): chạy được trong bài kiểm và trong Live3D. Phần dựng hình nằm ở native-cover.js.
//
// Nguyên tắc (theo góp ý «chiến trường trơ trụi, phẳng lì, không có công sự, lính đứng giữa bãi trống»):
// - Mỗi bên có công sự đặt ĐÚNG chỗ lính đứng bắn của bên đó (không phải một bức tường giữa bãi): bên giữ có tuyến bao cát + hào (+ lô cốt, rào thép gai);
//   bên tiến công có công sự chớp nhoáng tại các chỗ dừng bắn.
// - Công sự tránh làn xe (xe tăng không phải lái xuyên tường) và không chồng lên nhau.
// - Địa hình có gò đất / đồi cát quanh bãi và vài gờ thấp trong bãi (không nằm trên đường đi), còn đường đi của lính và xe vẫn thoáng.
// - Lính nấp sau tường: shelterSpot() trả chỗ đứng sau tường, chia đều dọc tường theo số thứ tự (không dồn một chỗ).
import { unitAt, slot } from './native-battle-plan.js';
import { formationRadius } from './native-move.js';

const hash = s => { let h = 2166136261 >>> 0; for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619) >>> 0; } return h; };
const rngOf = seed => { let a = seed >>> 0; return () => { a = (a + 0x6D2B79F5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; };
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const GROUND_UNITS = new Set(['infantry', 'cavalry', 'tank', 'truck', 'jeep', 'halftrack', 'howitzer']);
const VEHICLES = new Set(['tank', 'truck', 'jeep', 'halftrack', 'howitzer']);

// khoảng cách từ điểm tới đoạn thẳng; trả cả điểm gần nhất
export function segDist(px, pz, ax, az, bx, bz) {
  const dx = bx - ax, dz = bz - az, L2 = dx * dx + dz * dz, t = L2 < 1e-9 ? 0 : clamp(((px - ax) * dx + (pz - az) * dz) / L2, 0, 1), x = ax + dx * t, z = az + dz * t;
  return { d: Math.hypot(px - x, pz - z), x, z, t };
}
// đẩy điểm (x,z) bán kính r ra khỏi các tường dạng «viên thuốc» {ax,az,bx,bz,r}; trả [x,z]
export function pushOutOfWalls(walls, x, z, r = 0) {
  for (let pass = 0; pass < 2; pass++) {
    let moved = false;
    for (const w of walls) {
      const q = segDist(x, z, w.ax, w.az, w.bx, w.bz), need = w.r + r;
      if (q.d >= need) continue;
      let nx = x - q.x, nz = z - q.z; const d = Math.hypot(nx, nz);
      if (d < 1e-4) { const ux = w.bx - w.ax, uz = w.bz - w.az, L = Math.hypot(ux, uz) || 1; nx = -uz / L; nz = ux / L; } else { nx /= d; nz /= d; }
      x = q.x + nx * (need + .01); z = q.z + nz * (need + .01); moved = true;
    }
    if (!moved) break;
  }
  return [x, z];
}

// các điểm đi qua của một đơn vị theo thời gian (mét), để tránh làn đi và tìm chỗ đứng bắn
function pathPoints(u, steps = 24) { const out = []; for (let i = 0; i <= steps; i++) { const s = unitAt(u, i / steps * 100); out.push([s.x, s.z]); } return out; }
const pathLen = pts => { let L = 0; for (let i = 1; i < pts.length; i++) L += Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]); return L; };
const nearPath = (x, z, paths, r) => paths.some(P => { for (let i = 1; i < P.length; i++) if (segDist(x, z, P[i - 1][0], P[i - 1][1], P[i][0], P[i][1]).d < r) return true; return P.length === 1 && Math.hypot(x - P[0][0], z - P[0][1]) < r; });

export const COVER_ALIAS = { trench: 'trench', bunker: 'bunker', pillbox: 'bunker', sandbags: 'sandbags', wire: 'wire', hedgehogs: 'hedgehogs' };

// plan: kế hoạch trận đã dàn (units với keys); war: trường war của cảnh; opts: { pre, seed, sea, desert, bounds }
export function layoutField(plan, war = {}, opts = {}) {
  const units = (plan && plan.units) || [], pre = !!opts.pre, seed = (opts.seed ?? 0) >>> 0 ^ hash(units.map(u => u.id).join('|'));
  const rnd = rngOf(seed), out = { works: [], walls: [], mounds: [], units: new Map(), pre, desert: !!opts.desert };
  const ground = units.filter(u => GROUND_UNITS.has(u.kind));
  if (opts.sea || !ground.length) { out.moundH = () => 0; return out; }
  const paths = new Map(ground.map(u => [u.id, pathPoints(u)]));
  const lanes = ground.filter(u => VEHICLES.has(u.kind)).map(u => paths.get(u.id));          // làn xe: công sự tránh ra
  const walkers = ground.filter(u => u.kind === 'infantry' || u.kind === 'cavalry');
  const want = new Set(((war && war.cover) || []).map(c => COVER_ALIAS[c]).filter(Boolean));
  const dugIn = [], bunkerSide = new Set();
  // bao quanh bãi
  let minX = 1e9, maxX = -1e9, minZ = 1e9, maxZ = -1e9;
  for (const P of paths.values()) for (const [x, z] of P) { minX = Math.min(minX, x); maxX = Math.max(maxX, x); minZ = Math.min(minZ, z); maxZ = Math.max(maxZ, z); }
  out.box = { minX, maxX, minZ, maxZ };
  const foesOf = u => ground.filter(o => o.side !== u.side);
  const centre = (u, p) => { const s = unitAt(u, p); return [s.x, s.z]; };
  const dirTo = (u, x, z) => { const f = foesOf(u); if (!f.length) return [0, 1]; let best = null, bd = 1e9; for (const o of f) { const c = centre(o, 0), d = Math.hypot(c[0] - x, c[1] - z); if (d < bd) { bd = d; best = c; } } const d = Math.hypot(best[0] - x, best[1] - z) || 1; return [(best[0] - x) / d, (best[1] - z) / d]; };
  const place = (w, clearance) => {
    // không chồng lên làn xe và công sự khác
    const pts = [[w.ax, w.az], [(w.ax + w.bx) / 2, (w.az + w.bz) / 2], [w.bx, w.bz]];
    if (pts.some(([x, z]) => nearPath(x, z, lanes, clearance))) return false;
    for (const o of out.works) if (o.kind !== 'wire' && w.kind !== 'wire') for (const [x, z] of pts) if (segDist(x, z, o.ax, o.az, o.bx, o.bz).d < (o.r || .4) + (w.r || .4) + .6) return false;
    out.works.push(w);
    if (w.solid !== false) out.walls.push({ ax: w.ax, az: w.az, bx: w.bx, bz: w.bz, r: w.r });
    return true;
  };
  const seg = (kind, cx, cz, dir, len, r, extra = {}) => { const px = -dir[1], pz = dir[0], h = len / 2; return { kind, ax: cx - px * h, az: cz - pz * h, bx: cx + px * h, bz: cz + pz * h, r, dir: [dir[0], dir[1]], ...extra }; };

  for (const u of walkers) {
    const P = paths.get(u.id), L = pathLen(P), pre = opts.pre;
    // chỗ đứng chính: trung bình các mốc đứng yên (hold / fire / prone), có trọng số theo thời gian
    let sx = 0, sz = 0, sw = 0; const ks = u.keys;
    for (let i = 0; i < ks.length - 1; i++) { const k = ks[i], nx = ks[i + 1], still = ['hold', 'fire', 'prone', 'fall'].includes(k.do) && Math.hypot(nx.at[0] - k.at[0], nx.at[1] - k.at[1]) < 1.5; if (!still) continue; const w = nx.p - k.p; sx += k.at[0] * w; sz += k.at[1] * w; sw += w; }
    if (!sw) continue;
    const cx = sx / sw, cz = sz / sw, dir = dirTo(u, cx, cz), R = formationRadius(u, u.count, slot);
    const width = clamp(R * 2 * .85, 6, 26);
    const advancing = ks.some(k => k.do === 'advance' || k.do === 'retreat'), isStatic = L < 12 && !advancing;   // bên giữ trận địa: đứng yên, không tiến không lùi
    const mine = { id: u.id, segs: [], dugIn: isStatic };
    out.units.set(u.id, mine);
    if (isStatic) {   // bên giữ trận địa: tuyến công sự đầy đủ
      dugIn.push(u);
      const fx = cx + dir[0] * 1.7, fz = cz + dir[1] * 1.7;
      const parts = width > 14 ? 2 : 1, each = (width - (parts - 1) * 3) / parts;
      for (let i = 0; i < parts; i++) {
        const off = (i - (parts - 1) / 2) * (each + 3), px = -dir[1], pz = dir[0];
        const c = [fx + px * off, fz + pz * off];
        const w = pre ? seg('palisade', c[0], c[1], dir, each, .25, { h: 1.9 }) : seg('sandbags', c[0], c[1], dir, each, .4, { h: 1.15 });
        if (place(w, 5)) mine.segs.push(w);
        else {   // trượt dọc tuyến để né làn xe
          for (const sh of [-6, 6, -11, 11]) { const c2 = [c[0] + px * sh, c[1] + pz * sh], w2 = pre ? seg('palisade', c2[0], c2[1], dir, each * .8, .25, { h: 1.9 }) : seg('sandbags', c2[0], c2[1], dir, each * .8, .4, { h: 1.15 }); if (place(w2, 5)) { mine.segs.push(w2); break; } }
        }
      }
      if (!pre && u.count >= 6 && (want.has('trench') || !want.size || war.action === 'defend')) {   // hào sau tường bao cát + bờ đất
        const hz = [cx - dir[0] * 1.2, cz - dir[1] * 1.2], w = seg('trench', hz[0], hz[1], dir, width * .95, 1.0, { solid: false, w: 1.5 });
        if (!nearPath(hz[0], hz[1], lanes, 4)) out.works.push(w);
      }
      if (!pre && u.count >= 6 && (want.has('wire') || war.action === 'defend') && width >= 8) {   // rào thép gai cách tuyến 9–11 m về phía địch
        const wz = [cx + dir[0] * (9 + rnd() * 2), cz + dir[1] * (9 + rnd() * 2)], w = seg('wire', wz[0], wz[1], dir, width * 1.1, .3, { solid: false });
        if (!nearPath(wz[0], wz[1], lanes, 4)) out.works.push(w);
      }
      if (!pre && u.count >= 6 && want.has('bunker') && !bunkerSide.has(u.side)) {   // mỗi bên tối đa một lô cốt   // lô cốt bên cánh tuyến
        const px = -dir[1], pz = dir[0], side = rnd() < .5 ? -1 : 1, bx = fx + px * side * (width / 2 + 4.5), bz = fz + pz * side * (width / 2 + 4.5);
        const w = { kind: 'bunker', ax: bx - px * 1.4, az: bz - pz * 1.4, bx: bx + px * 1.4, bz: bz + pz * 1.4, r: 1.9, dir: [dir[0], dir[1]], h: 1.9 };
        if (place(w, 6)) bunkerSide.add(u.side);
      }
      if (!pre && want.has('hedgehogs')) {
        for (let i = 0; i < 4; i++) { const px = -dir[1], pz = dir[0], o = (i - 1.5) * 4.2 + (rnd() - .5), x = cx + dir[0] * 6 + px * o, z = cz + dir[1] * 6 + pz * o; place({ kind: 'hedgehog', ax: x, az: z, bx: x, bz: z, r: .75, dir: [dir[0], dir[1]], yaw: rnd() * 3 }, 4); }
      }
    } else {   // bên đang tiến: công sự chớp nhoáng tại các chỗ dừng bắn (cách chỗ xuất phát > 6 m)
      let n = 0;
      for (let i = 1; i < ks.length - 1 && n < 3; i++) {
        const k = ks[i], pv = ks[i - 1]; if (k.do !== 'fire' && k.do !== 'prone') continue;
        if (Math.hypot(k.at[0] - pv.at[0], k.at[1] - pv.at[1]) < 1.5 && !['advance', 'move', 'retreat'].includes(pv.do)) continue;   // phải là chỗ dừng sau khi đi
        if (Math.hypot(k.at[0] - ks[0].at[0], k.at[1] - ks[0].at[1]) < 6) continue;
        const d = dirTo(u, k.at[0], k.at[1]), len = clamp(R * 1.4, 4, 9), c = [k.at[0] + d[0] * 1.6, k.at[1] + d[1] * 1.6];
        const w = pre ? seg('rampart', c[0], c[1], d, len, .9, { h: .8 }) : seg('sandbags', c[0], c[1], d, len, .4, { h: .85, hasty: true });
        if (place(w, 4.5)) { mine.segs.push(w); n++; }
      }
    }
  }

  // ---- gò đất / đồi cát: lớn quanh bãi, thấp trong bãi (không nằm trên đường đi và công sự)
  const M = 22, cxm = (minX + maxX) / 2, czm = (minZ + maxZ) / 2, hx = (maxX - minX) / 2 + M, hz = (maxZ - minZ) / 2 + M;
  const allPaths = [...paths.values()];
  const blocked = (x, z, r, pad) => nearPath(x, z, allPaths, r + pad) || out.works.some(w => segDist(x, z, w.ax, w.az, w.bx, w.bz).d < r + (w.r || .4) + pad);
  const dune = out.desert ? 1 : .55;
  const nBig = Math.round((out.desert ? 8 : 5) + rnd() * 3), nSmall = Math.round((out.desert ? 6 : 3) + rnd() * 3);
  for (let i = 0, tries = 0; i < nBig && tries < 120; tries++) {   // vòng ngoài
    const a = rnd() * Math.PI * 2, rr = 1 + rnd() * .5, x = cxm + Math.cos(a) * hx * rr, z = czm + Math.sin(a) * hz * rr, r = 8 + rnd() * 10, h = (1.1 + rnd() * 1.8) * (out.desert ? 1.2 : .8);
    if (blocked(x, z, r * .6, 3) || out.mounds.some(m => Math.hypot(m.x - x, m.z - z) < .75 * (m.r + r))) continue;
    out.mounds.push({ x, z, r, h, sx: 1 + rnd() * .7, yaw: rnd() * Math.PI, ridge: out.desert }); i++;
  }
  for (let i = 0, tries = 0; i < nSmall && tries < 240; tries++) {   // trong bãi: gờ thấp làm chỗ nấp tự nhiên
    const x = minX - 12 + rnd() * (maxX - minX + 24), z = minZ - 12 + rnd() * (maxZ - minZ + 24), r = 3.2 + rnd() * 3.6, h = (.5 + rnd() * .45) * dune * 1.4;
    if (blocked(x, z, r * .7, 5.5)) continue;
    if (out.mounds.some(m => Math.hypot(m.x - x, m.z - z) < m.r * .8 + r)) continue;
    out.mounds.push({ x, z, r, h, sx: 1 + rnd() * .8, yaw: rnd() * Math.PI, ridge: false }); i++;
  }
  // độ cao cộng thêm tại (x,z): chồng các gò «hình chuông» mượt, kéo dài theo hướng yaw
  out.moundH = (x, z) => {
    let y = 0;
    for (const m of out.mounds) {
      const dx = x - m.x, dz = z - m.z; if (Math.abs(dx) > m.r * m.sx + 1 || Math.abs(dz) > m.r * m.sx + 1) continue;
      const c = Math.cos(m.yaw), s = Math.sin(m.yaw), u = (dx * c + dz * s) / (m.r * m.sx), v = (-dx * s + dz * c) / m.r, q = u * u + v * v;
      if (q >= 1) continue; const f = 1 - q; y += m.h * f * f;
    }
    return y;
  };
  return out;
}

// Chỗ nấp cho người số j (trong n người của đơn vị uid) khi đứng bắn: sau tường bao cát / cọc gần nhất quay mặt về phía địch (ex,ez).
// Trả [x,z] hoặc null (không có tường hợp lý trong 16 m). Mỗi người một chỗ dọc tường (hai hàng nếu tường ngắn) nên không dồn vào một điểm.
export function shelterSpot(field, uid, j, n, cx, cz, ex, ez) {
  const own = field.units.get(uid); let segs = own && own.segs.length ? own.segs : null;
  if (!segs) { segs = field.works.filter(w => (w.kind === 'sandbags' || w.kind === 'palisade' || w.kind === 'rampart') && segDist(cx, cz, w.ax, w.az, w.bx, w.bz).d < 16); if (!segs.length) return null; }
  // chọn tường gần nhất mà mặt trước hướng về địch
  let best = null, bd = 1e9;
  for (const w of segs) {
    const mx = (w.ax + w.bx) / 2, mz = (w.az + w.bz) / 2, d = Math.hypot(mx - cx, mz - cz);
    const fx = ex - mx, fz = ez - mz, fl = Math.hypot(fx, fz) || 1, dot = (fx * w.dir[0] + fz * w.dir[1]) / fl;
    if (dot < .2 || d > 20) continue; if (d < bd) { bd = d; best = w; }
  }
  if (!best) return null;
  const w = best, L = Math.hypot(w.bx - w.ax, w.bz - w.az), perRow = Math.max(1, Math.floor(L / .95)), rows = Math.ceil(n / perRow), row = j % rows, idx = Math.floor(j / rows), cnt = Math.ceil(n / rows);
  const t = cnt <= 1 ? .5 : .04 + .92 * (idx + (row % 2 ? .5 : 0)) / (cnt - 1 + (rows > 1 ? .5 : 0));
  const ux = (w.bx - w.ax) / (L || 1), uz = (w.bz - w.az) / (L || 1), back = .75 + w.r + row * .95;
  return [w.ax + ux * L * clamp(t, 0, 1) - w.dir[0] * back, w.az + uz * L * clamp(t, 0, 1) - w.dir[1] * back];
}
