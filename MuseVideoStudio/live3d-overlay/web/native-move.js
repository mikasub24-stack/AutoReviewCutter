// Chuyển động của lính và xe trong trận 3D: hàm thuần (không THREE) để chạy được cả trong bài kiểm lẫn trong Live3D.
// Mục tiêu: không quay vòng tại chỗ, không trượt chân, không quay lưng rồi quay lại, xe không xoay vòng và không xuyên qua nhau.
//
// - formationYaw: hướng đội hình chỉ đổi từ từ và có «vùng chết» khi đứng yên (trước đây hướng nhảy theo từng mốc nên cả đội quay vòng quanh tâm).
// - stepWalker: một người đi tới chỗ của mình: tăng/giảm tốc mượt, dừng hẳn khi đã tới (không lắc), chạy/đi theo tốc độ THẬT đo được
//   (không theo tốc độ mục tiêu nên chân khớp mặt đất), quay mặt theo hướng đang bước, chỉ quay về phía địch khi đứng gần yên.
// - stepVehicle: xe chạy theo hướng mũi xe (không trượt ngang), quay có tốc độ giới hạn, chậm lại khi chưa quay xong.
// - separate: đẩy các vòng tròn chồng nhau ra (xe với xe, xe với người) để không xuyên qua nhau.
export const WALK_REF = 1.35;     // m/s: tốc độ mặt đất mà clip đi bộ được quay cho
export const RUN_REF = 3.8;       // m/s: như trên cho clip chạy
export const WALK_CAP = 2.3;      // m/s: nhanh nhất còn dùng clip đi
export const RUN_CAP = 6;         // m/s: nhanh nhất của người chạy
export const RUN_ON = 2.7, RUN_OFF = 2.1;   // ngưỡng đổi đi ↔ chạy (có trễ để không chớp)

const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
export const wrap = a => Math.atan2(Math.sin(a), Math.cos(a));

// Hướng đội hình. want = hướng mong muốn; moving = đơn vị đang đi; R = bán kính đội hình (m): đầu hàng không được quét nhanh hơn người chạy
// (hàng ngang rộng 30 m mà quay 40°/s thì hai đầu hàng phải chạy 10 m/s: trông như cả đội xoay vòng). Đứng yên: chỉ quay khi lệch quá ~29° và quay chậm.
// sym = hàng ngang: quay 180° chỉ đổi đầu đuôi hàng (mỗi người gần như giữ chỗ), nên lật ngay thay vì xoay cả hàng.
export function formationYaw(cur, want, dt, moving, R = 0, sym = false) {
  if (!Number.isFinite(cur)) return want;
  const err = wrap(want - cur);
  if (sym && Math.abs(err) > 2.5) return wrap(cur + Math.PI);
  if (!moving && Math.abs(err) < .5) return cur;
  const rate = R > 1 ? clamp((moving ? 2.2 : 1) / R, moving ? .12 : .05, moving ? .7 : .3) : (moving ? .7 : .3);
  return cur + clamp(err, -rate * dt, rate * dt);
}
const _rad = new WeakMap();
// Bán kính đội hình: người xa tâm nhất theo bảng chỗ đứng (slotFn(def,j,n,yaw)); nhớ theo (def, n).
export function formationRadius(def, n, slotFn) {
  let m = _rad.get(def); if (m && m.n === n) return m.r;
  let r = 0; for (let j = 0; j < n; j++) { const [x, z] = slotFn(def, j, n, 0); r = Math.max(r, Math.hypot(x, z)); }
  _rad.set(def, { n, r }); return r;
}

export function newWalker(x, z, yaw, slot = 0, seed = 0) {
  const h = (((slot + 1) * 2654435761) ^ ((seed | 0) * 40503)) >>> 0, q = (h % 1000) / 1000;
  return { x, z, yaw, v: 0, vm: 0, gait: 'idle', ts: 1, settle: false, halt: false, mv: false, spd: .9 + q * .2, slot };
}

// c = { tx, tz, moving, uspeed, uyaw, enemyYaw (hoặc null), bound (tiến vừa bắn: luân phiên chạy / dừng bắn), t, move(x,z,dx,dz,d,step) → [x,z] (tránh xác) }
export function stepWalker(w, c, dt) {
  const dx = c.tx - w.x, dz = c.tz - w.z, d = Math.hypot(dx, dz);
  if (c.moving) w.settle = d > .35;
  else { if (!w.settle && d > 1.6) w.settle = true; else if (w.settle && d < .35) w.settle = false; }
  let want = 0;
  if (w.settle) {
    want = c.moving ? Math.max(.9, (c.uspeed || 0) * 1.1 * w.spd) + .8 * Math.max(0, d - 2) : .6 + .75 * d;
    want = Math.min(want, d * 2.4 + .3, RUN_CAP);
    if (d > 1.5 && want > .5) want *= clamp(1.15 - Math.abs(wrap(Math.atan2(dx, dz) - w.yaw)) / 1.9, .12, 1);   // quay mặt về hướng đi trước rồi mới bước
  }
  w.halt = false;
  if (c.bound && c.moving && ((c.t || 0) + (w.slot % 2) * 2.6 + (w.slot % 5) * .09) % 5.2 > 2.9) { want = 0; w.halt = true; }   // nửa đội dừng quỳ bắn, nửa chạy lên
  w.v += clamp(want - w.v, -6 * dt, 3.8 * dt);
  if (w.v < .02 && want === 0) w.v = 0;
  const step = Math.min(d, w.v * dt), ox = w.x, oz = w.z;
  if (step > 1e-6 && d > 1e-6) {
    const q = c.move ? c.move(w.x, w.z, dx, dz, d, step) : [w.x + dx / d * step, w.z + dz / d * step];
    w.x = q[0]; w.z = q[1];
  }
  const disp = Math.hypot(w.x - ox, w.z - oz), inst = dt > 0 ? disp / dt : 0;
  w.vm += (inst - w.vm) * (1 - Math.exp(-dt * 8));
  // dáng đi theo tốc độ đo được, có trễ giữa đi và chạy
  if (w.gait === 'run') w.gait = w.vm > RUN_OFF ? 'run' : w.vm > .12 ? 'walk' : 'idle';
  else if (w.gait === 'walk') w.gait = w.vm > RUN_ON ? 'run' : w.vm > .12 ? 'walk' : 'idle';
  else w.gait = w.vm > .2 ? (w.vm > RUN_ON ? 'run' : 'walk') : 'idle';
  w.ts = w.gait === 'run' ? clamp(w.vm / RUN_REF, .55, 1.7) : w.gait === 'walk' ? clamp(w.vm / WALK_REF, .5, 1.75) : 1;
  // hướng mặt: đang bước thật thì theo hướng bước; gần như đứng yên thì nhìn địch (hoặc hướng đội hình). Có trễ để không quay qua quay lại.
  if (w.mv ? w.vm < .6 : w.vm > 1.3) w.mv = !w.mv;
  let face = w.mv && disp > 1e-7 ? Math.atan2(w.x - ox, w.z - oz) : Number.isFinite(c.enemyYaw) ? c.enemyYaw : c.uyaw;
  if (!Number.isFinite(face)) face = w.yaw;
  const rate = w.mv ? 5 : 3.2;
  w.yaw += clamp(wrap(face - w.yaw), -rate * dt, rate * dt);
  return w;
}

// Xe: h = hướng mũi xe (mũi theo (sin h, cos h)). Model ở Live3D xoay y = h + π.
export function newVehicle(x, z, h, r = 3) { return { x, z, h, v: 0, r }; }
export function stepVehicle(v, c, dt) {
  const dx = c.tx - v.x, dz = c.tz - v.z, d = Math.hypot(dx, dz), vmax = c.vmax || 6;
  const far = d > (v.v > .3 ? 1.2 : 2.2);   // gần chỗ đứng thì ngừng bám (không lắc quanh điểm đích)
  let want = far ? Math.atan2(dx, dz) : (Number.isFinite(c.uyaw) ? c.uyaw : v.h);
  const err = wrap(want - v.h);
  let target = far ? Math.min(vmax, d * .9 + .6) : 0;
  const ae = Math.abs(err);
  if (far) target *= ae > 1.2 ? 0 : Math.pow(Math.max(0, Math.cos(ae)), 2);   // chưa quay xong thì chậm / đứng quay tại chỗ, không trượt ngang
  v.v += clamp(target - v.v, -3.5 * dt, 1.8 * dt);
  if (v.v < .02 && target === 0) v.v = 0;
  const T = far ? .35 + .5 * (1 - Math.min(1, v.v / Math.max(1, vmax))) : .25;
  if (far || ae > .2) v.h += clamp(err, -T * dt, T * dt);   // đứng yên: chỉ chỉnh hướng khi lệch rõ
  v.x += Math.sin(v.h) * v.v * dt; v.z += Math.cos(v.h) * v.v * dt;
  v.step = v.v * dt;
  return v;
}

// Đẩy các vòng tròn {x, z, r, w} chồng nhau ra. w = «độ nhường» (0 = đứng yên không bị đẩy, 1 = nhường hết). Trả số cặp đã đẩy.
export function separate(items, passes = 2) {
  let n = 0;
  for (let p = 0; p < passes; p++) for (let i = 0; i < items.length; i++) for (let j = i + 1; j < items.length; j++) {
    const a = items[i], b = items[j], dx = b.x - a.x, dz = b.z - a.z, min = a.r + b.r, d2 = dx * dx + dz * dz;
    if (d2 >= min * min) continue;
    const d = Math.sqrt(d2) || 1e-4, nx = d < 1e-3 ? 1 : dx / d, nz = d < 1e-3 ? 0 : dz / d, over = min - d, wa = a.w ?? 1, wb = b.w ?? 1, s = wa + wb;
    if (s <= 0) continue;
    a.x -= nx * over * wa / s; a.z -= nz * over * wa / s; b.x += nx * over * wb / s; b.z += nz * over * wb / s; n++;
  }
  return n;
}

// Đạn (đoạn thẳng từ (ax,az) tới (bx,bz)) có xuyên qua người đứng gần (cách đường bắn < r) không? Dùng để không bắn xuyên người mình.
export function lineBlockedBy(ax, az, bx, bz, people, r = 1) {
  const dx = bx - ax, dz = bz - az, L2 = dx * dx + dz * dz; if (L2 < 1e-6) return false;
  for (const m of people) {
    const t = ((m.x - ax) * dx + (m.z - az) * dz) / L2; if (t < .08 || t > .92) continue;
    const px = ax + dx * t - m.x, pz = az + dz * t - m.z; if (px * px + pz * pz < r * r) return true;
  }
  return false;
}

// Đội hình đang dùng cho một đơn vị đi bộ. Đang đi mà đội hình là «rải» thì thành hàng ngang (tiến đánh) hoặc hàng dọc (hành quân),
// giữ nguyên suốt một chặng (st._ef nhớ chặng s.i) nên không đổi qua đổi lại. Trả về đơn vị gốc nếu không đổi.
export function effectiveDef(st, u, s, k) {
  if (u.kind !== 'infantry' && u.kind !== 'cavalry') return u;
  const f = u.formation || 'line';
  if (!s.moving || f === 'column' || f === 'wedge') return u;
  if (st._ef && st._ef.i === s.i) return st._ef.def;
  const len = s.to ? Math.hypot(s.to.at[0] - k.at[0], s.to.at[1] - k.at[1]) : 0, fight = k.do === 'advance' && !!k.target;
  const nf = f === 'scatter' ? (fight ? 'line' : 'column') : (len > 60 && !fight ? 'column' : f);
  const def = nf === f ? u : { ...u, formation: nf };
  st._ef = { i: s.i, def }; return def;
}

// Hướng nhìn của đơn vị (tính từ kế hoạch): có mốc «face» thì theo mốc; đang đi thì theo đường đi, nhưng rút lui thì đội hình vẫn quay mặt về phía địch
// (người rút thì vẫn bước lùi về sau chứ đội hình không lật 180° rồi lật lại); đứng thì nhìn mục tiêu, không có thì nhìn về chặng kế / chặng trước.
export function headingOf(units, u, p, unitAt) {
  const s = unitAt(u, p), k = s.key, tg = k.target && units.find(x => x.id === k.target);
  if (k.face) return Math.atan2(k.face[0] - s.x, k.face[1] - s.z);
  if (s.moving && s.to) {
    const h = Math.atan2(s.to.at[0] - k.at[0], s.to.at[1] - k.at[1]);
    if (k.do === 'retreat' && tg) { const t = unitAt(tg, p), toward = Math.atan2(t.x - s.x, t.z - s.z); if (Math.abs(wrap(toward - h)) > 1.9) return toward; }
    return h;
  }
  if (tg) { const t = unitAt(tg, p); return Math.atan2(t.x - s.x, t.z - s.z); }
  const nx = u.keys[s.i + 1], pv = u.keys[s.i - 1];
  if (nx) return Math.atan2(nx.at[0] - k.at[0], nx.at[1] - k.at[1]) || 0;
  if (pv) return Math.atan2(k.at[0] - pv.at[0], k.at[1] - pv.at[1]) || 0;
  return 0;
}

// Lính trên tàu đang chìm: không đứng yên trên boong nghiêng mà nhảy xuống nước, bơi một lúc rồi chìm hẳn.
// newOverboard(vị trí thế giới, hướng ra ngoài mạn, R): vòng cung ngắn (nhảy ra xa mạn, rơi theo trọng lực).
export function newOverboard(x, y, z, dx, dz, R = Math.random) {
  const l = Math.hypot(dx, dz) || 1, out = 1.4 + R() * 1.8;
  return { x, y, z, vx: dx / l * out, vz: dz / l * out, vy: 2 + R() * 1.6, t: 0, t0: 0, wet: false, splash: false, done: false, yaw: Math.atan2(dx, dz) };
}
// Một bước: bay → chạm nước (splash=true đúng một lần) → nổi 2,6 s (đầu và vai trên mặt nước) → chìm dần 3,2 s → done.
export function stepOverboard(o, dt, waterY = 0) {
  o.t += dt;
  if (!o.wet) {
    o.vy -= 9.8 * dt; o.x += o.vx * dt; o.z += o.vz * dt; o.y += o.vy * dt;
    if (o.y <= waterY && o.vy < 0) { o.wet = true; o.y = waterY - .2; o.t0 = o.t; o.splash = true; }
  } else {
    const s = o.t - o.t0; o.x += o.vx * .1 * dt; o.z += o.vz * .1 * dt;
    o.y = waterY - .9 - Math.max(0, s - 2.6) * .55;
    if (s > 5.8) o.done = true;
  }
  return o;
}

// Lính không lội nước tới gối: nếu chỗ đứng thấp hơn mặt nước (cộng biên sóng) thì dời lên chỗ khô gần nhất.
// Đi ngược dốc trước (cả đội cùng dời về một phía, không tản ra hai bên), rồi mới tìm vòng quanh.
export function dryGround(hgt, x, z, level, reach = 60) {
  if (hgt(x, z) >= level) return [x, z];
  const e = 3, gx = hgt(x + e, z) - hgt(x - e, z), gz = hgt(x, z + e) - hgt(x, z - e), gl = Math.hypot(gx, gz);
  if (gl > 1e-3) for (let r = 2; r <= reach; r += 2) { const px = x + gx / gl * r, pz = z + gz / gl * r; if (hgt(px, pz) >= level) return [px, pz]; }
  for (let r = 2; r <= reach; r += 2) { const n = Math.max(8, Math.round(r * .8)); for (let i = 0; i < n; i++) { const a = i / n * Math.PI * 2, px = x + Math.cos(a) * r, pz = z + Math.sin(a) * r; if (hgt(px, pz) >= level) return [px, pz]; } }
  return [x, z];
}
