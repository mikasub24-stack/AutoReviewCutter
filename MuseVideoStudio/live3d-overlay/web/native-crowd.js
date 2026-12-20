// Đám đông trên chiến trường: lính còn sống đi vòng người đã ngã, không giẫm xuyên qua xác; lính đang đi cũng né người đứng yên chắn đường.
// Module thuần (không cần THREE) để chạy được trong bài kiểm và trong render Live3D.
import { pushOutOfWalls } from './native-field.js';
export const BODY_R = .85;      // m: bán kính vùng cấm cứng quanh người nằm (nửa thân dài ~.9 m); hàng người nằm cách nhau 2,2 m vẫn còn khe ≥ .5 m để lách qua
export const MAN_R = .6;        // m: né người đứng yên khi đang đi (chỉ lách, không đẩy cứng)
const REACH = 1.8;              // m: bắt đầu lách khi xác còn cách thế này phía trước
const CELL = 3;

const key = (ix, iz) => ix * 100003 + iz;

export class Crowd {
  constructor() { this.dead = new Map(); this.still = new Map(); this.nDead = 0; this.walls = []; }
  // tường công sự (bao cát, cọc, lô cốt…) dạng viên thuốc {ax,az,bx,bz,r}: người đi không xuyên qua, gặp thì trượt dọc tường
  setWalls(list) { this.walls = Array.isArray(list) ? list : []; }
  begin() { this.dead.clear(); this.still.clear(); this.nDead = 0; }
  _put(map, x, z, ref) {
    const k = key(Math.floor(x / CELL), Math.floor(z / CELL));
    let c = map.get(k); if (!c) map.set(k, c = []);
    c.push({ x, z, ref });
  }
  addDead(x, z, ref) { this._put(this.dead, x, z, ref); this.nDead++; }
  addStill(x, z, ref) { this._put(this.still, x, z, ref); }
  _each(map, x, z, r, fn) {
    const i0 = Math.floor((x - r) / CELL), i1 = Math.floor((x + r) / CELL), j0 = Math.floor((z - r) / CELL), j1 = Math.floor((z + r) / CELL);
    for (let i = i0; i <= i1; i++) for (let j = j0; j <= j1; j++) { const c = map.get(key(i, j)); if (c) for (const q of c) fn(q); }
  }
  // Chỗ đích nằm trong vùng cấm của một xác thì dời ra sát mép vùng đó (vẫn gần chỗ cũ nhất).
  clearTarget(x, z, salt = 0) {
    if (this.walls.length) [x, z] = pushOutOfWalls(this.walls, x, z, .4);
    if (!this.nDead) return [x, z];
    for (let pass = 0; pass < 3; pass++) {
      let moved = false;
      this._each(this.dead, x, z, BODY_R + .2, b => {
        let vx = x - b.x, vz = z - b.z; const d = Math.hypot(vx, vz);
        if (d >= BODY_R + .1) return;
        if (d < 1e-4) { const a = salt * 2.399963; vx = Math.cos(a); vz = Math.sin(a); } else { vx /= d; vz /= d; }
        x = b.x + vx * (BODY_R + .15); z = b.z + vz * (BODY_R + .15); moved = true;
      });
      if (!moved) break;
    }
    return [x, z];
  }
  // Bước đi từ (px,pz) về hướng (dx,dz) (dist = độ dài vector đó, step = quãng đi được lần này) có né xác và người đứng yên.
  // Trả [x, z] mới. `salt` chọn bên lách khi xác nằm đúng giữa đường.
  // st (tuỳ chọn) = đối tượng giữ trạng thái của người đó; now = giờ (giây); vmax = tốc độ tối đa m/s: nếu cả giây qua gần như không nhúc nhích được (kẹt giữa xác) thì
  // trong 1,5 s tới bỏ qua việc né để đi thẳng — thà chân chạm xác một chút còn hơn đứng im giậm chân tại chỗ.
  move(px, pz, dx, dz, dist, step, salt = 0, st = null, now = 0, vmax = 0) {
    const q = this._move(px, pz, dx, dz, dist, step, salt, st, now, vmax);
    return this.walls.length ? pushOutOfWalls(this.walls, q[0], q[1], .35) : q;
  }
  _move(px, pz, dx, dz, dist, step, salt = 0, st = null, now = 0, vmax = 0) {
    if (dist < 1e-9 || step <= 0) return [px, pz];
    if (st) {
      if ((st._ghost || 0) > now) return [px + dx / dist * step, pz + dz / dist * step];
      const w = st._cw;
      if (!w || now < w.t) st._cw = { x: px, z: pz, t: now };
      else if (now - w.t >= 1) {
        st._cw = { x: px, z: pz, t: now };
        if (dist > .8 && vmax > 0 && Math.hypot(px - w.x, pz - w.z) < .3 * vmax) { st._ghost = now + 1.5; return [px + dx / dist * step, pz + dz / dist * step]; }
      }
    }
    const ux = dx / dist, uz = dz / dist, nx = -uz, nz = ux;       // hướng đi và pháp tuyến trái
    let sx = 0, sz = 0;
    const lateral = (b, R) => {
      const bx = b.x - px, bz = b.z - pz, along = bx * ux + bz * uz;
      if (along < -.3 || along > REACH + R) return;
      const lat = bx * nx + bz * nz, need = R + .25;
      if (Math.abs(lat) >= need) return;
      const side = Math.abs(lat) < .08 ? (salt & 1 ? 1 : -1) : (lat > 0 ? -1 : 1);       // lách sang phía bên kia xác
      const w = (need - Math.abs(lat)) / need * (1 - Math.max(0, along) / (REACH + R));
      sx += side * nx * w; sz += side * nz * w;
    };
    if (this.nDead) this._each(this.dead, px, pz, REACH + BODY_R + 1, b => lateral(b, BODY_R));
    this._each(this.still, px, pz, REACH + MAN_R + 1, b => { if (b.ref !== salt && Math.hypot(b.x - px, b.z - pz) > .05) lateral(b, MAN_R); });
    const mx = ux + sx * 2.2, mz = uz + sz * 2.2, th = Math.atan2(mz, mx);
    // thử hướng đã lách, rồi lệch dần hai bên; hướng nào bước vào vùng cấm của xác (hoặc vào sâu thêm) thì bỏ. Không có hướng nào thì đứng lại đợi.
    const first = salt & 1 ? 1 : -1;
    for (const off of OFFS) for (const sg of off ? [first, -first] : [1]) {
      const a = th + sg * off, x = px + Math.cos(a) * step, z = pz + Math.sin(a) * step;
      if (!this._enters(x, z, px, pz)) return [x, z];
    }
    return [px, pz];
  }
  // Điểm (x,z) có đi vào / đi sâu thêm trong vùng cấm của một xác nào không (so với chỗ cũ px,pz)? Đang đứng sẵn trong vùng cấm thì bước ra là được.
  _enters(x, z, px, pz) {
    if (!this.nDead) return false;
    let bad = false;
    this._each(this.dead, x, z, BODY_R + .2, b => {
      if (bad) return;
      const d = Math.hypot(x - b.x, z - b.z);
      if (d < BODY_R && d < Math.hypot(px - b.x, pz - b.z) - 1e-6) bad = true;
    });
    return bad;
  }
}
const OFFS = [0, .35, .7, 1.05, 1.4, 1.9, 2.4, 2.9];
const side0 = salt => (salt & 1 ? 1 : -1);
