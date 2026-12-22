// Chỉ đường cho người xem: mũi tên hướng tấn công trên mặt đất và tên từng phe trên đầu quân (người xem bị chê «chả biết từ đâu đến đâu»).
// Hiện ở góc toàn đầu trận và các góc rộng; cú máy gần thì ẩn.
import * as THREE from 'three';
import { unitAt } from './native-battle-plan.js';

const COLORS = [0x2f7dff, 0xff3b30];   // phe a xanh, phe b đỏ
const SEGS = 24, ATTACK = new Set(['advance', 'fire']);
const VI = /[ăâđêôơư\u1EA0-\u1EF9]/i;

// Mỗi phe một mũi tên: ưu tiên đơn vị đang tiến đánh; chỉ bắn tại chỗ thì phe đó là bên giữ.
export function attacksOf(plan) {
  const ground = (plan.units || []).filter(u => u.kind !== 'helicopter' && u.keys?.length);
  const out = [];
  for (const side of ['a', 'b']) {
    const mine = ground.filter(u => (u.side === 'b') === (side === 'b'));
    for (const u of mine) { const k = u.keys.find(q => q.do === 'advance' && q.target); if (k) { out.push({ side, from: u, to: k.target }); break; } }
  }
  if (!out.length) for (const u of ground) { const k = u.keys.find(q => ATTACK.has(q.do) && q.target); if (k) { out.push({ side: u.side, from: u, to: k.target }); break; } }
  return out;
}

function label(text, color) {
  if (typeof document === 'undefined') return null;
  const c = document.createElement('canvas'); c.width = 1024; c.height = 128; const x = c.getContext('2d'); if (!x) return null;
  x.font = 'bold 58px sans-serif'; const w = Math.min(1000, x.measureText(text).width + 56);
  x.fillStyle = 'rgba(10,12,16,.78)'; x.fillRect(512 - w / 2, 16, w, 96);
  x.fillStyle = '#' + color.toString(16).padStart(6, '0'); x.fillRect(512 - w / 2, 16, 14, 96);
  x.fillStyle = '#fff'; x.textAlign = 'center'; x.textBaseline = 'middle'; x.fillText(text, 512, 66, 960);
  const map = new THREE.CanvasTexture(c); map.colorSpace = THREE.SRGBColorSpace;
  const s = new THREE.Sprite(new THREE.SpriteMaterial({ map, depthTest: false, transparent: true, sizeAttenuation: false }));
  s.scale.set(.5, .0625, 1); s.renderOrder = 999; return s;
}

export class BattleMarks {
  constructor(B) {
    this.B = B; const plan = B.plan, S = B.S || {}; this.group = new THREE.Group(); this.group.name = 'native_marks'; this.group.visible = false;
    const names = [B.sideA, B.sideB].map((s, i) => String(s?.name || s?.label || s?.id || (i ? 'B' : 'A')).slice(0, 34));
    const vi = VI.test(String(S.sc?.narration || '') + names.join(' '));
    const list = attacksOf(plan), attacking = new Set(list.map(a => a.side === 'b' ? 'b' : 'a'));
    this.arrows = list.map(a => {
      const to = plan.units.find(u => u.id === a.to); if (!to) return null;
      const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.BufferAttribute(new Float32Array((SEGS + 1) * 2 * 3 + 9), 3));
      const idx = []; for (let i = 0; i < SEGS; i++) { const n = i * 2; idx.push(n, n + 1, n + 2, n + 1, n + 3, n + 2); }
      const h = (SEGS + 1) * 2; idx.push(h, h + 1, h + 2); geo.setIndex(idx);
      const mesh = new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ color: COLORS[a.side === 'b' ? 1 : 0], transparent: true, opacity: .72, depthTest: false, side: THREE.DoubleSide, toneMapped: false }));
      mesh.renderOrder = 998; mesh.frustumCulled = false; this.group.add(mesh); return { mesh, from: a.from, to };
    }).filter(Boolean);
    this.labels = ['a', 'b'].map((side, i) => {
      const units = plan.units.filter(u => u.kind !== 'helicopter' && u.keys?.length && (u.side === 'b') === (side === 'b')); if (!units.length) return null;
      const role = !list.length ? '' : attacking.has(side) ? (vi ? ' · TẤN CÔNG' : ' · ATTACKING') : (vi ? ' · PHÒNG THỦ' : ' · DEFENDING');
      const sprite = label(names[i] + role, COLORS[i]); if (!sprite) return null; this.group.add(sprite); return { sprite, units };
    }).filter(Boolean);
    B.scene?.add(this.group);
  }
  show(visible, p, H) {
    this.group.visible = visible; if (!visible) return;
    for (const L of this.labels) { let x = 0, z = 0; for (const u of L.units) { const s = unitAt(u, p); x += s.x; z += s.z; } x /= L.units.length; z /= L.units.length; L.sprite.position.set(x, H(x, z) + 6, z); }
    for (const a of this.arrows) {
      const s = unitAt(a.from, p), t = unitAt(a.to, p), dx = t.x - s.x, dz = t.z - s.z, d = Math.hypot(dx, dz); a.mesh.visible = d > 9; if (d <= 9) continue;
      const ux = dx / d, uz = dz / d, nx = -uz, nz = ux, w = Math.min(1.4, .5 + d * .015), head = Math.min(7, d * .28), x0 = s.x + ux * 2.5, z0 = s.z + uz * 2.5, len = d - 6.5 - head;
      const pos = a.mesh.geometry.attributes.position;
      const put = (i, x, z) => pos.setXYZ(i, x, H(x, z) + .45, z);
      for (let i = 0; i <= SEGS; i++) { const f = Math.max(0, len) * i / SEGS, x = x0 + ux * f, z = z0 + uz * f; put(i * 2, x + nx * w / 2, z + nz * w / 2); put(i * 2 + 1, x - nx * w / 2, z - nz * w / 2); }
      const bx = x0 + ux * Math.max(0, len), bz = z0 + uz * Math.max(0, len), h = (SEGS + 1) * 2;
      put(h, bx + nx * w * 1.6, bz + nz * w * 1.6); put(h + 1, bx - nx * w * 1.6, bz - nz * w * 1.6); put(h + 2, bx + ux * head, bz + uz * head); pos.needsUpdate = true;
    }
  }
}
