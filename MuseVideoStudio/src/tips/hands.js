// Bàn tay (cắt từ mẫu người CC0 của app, xem tools/tips/make_hands.py) và cách đặt tay đúng vào dụng cụ.
// Khung của bàn tay: gốc ở cổ tay, +X về phía ngón, +Y là mu bàn tay.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

const V = (x, y, z) => new THREE.Vector3(x, y, z);
const bytes = b64 => { const s = atob(b64), out = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) out[i] = s.charCodeAt(i); return out.buffer; };
const load = src => new Promise((resolve, reject) => { const img = new Image(); img.onload = () => resolve(img); img.onerror = () => reject(Error('Không đọc được ảnh da tay.')); img.src = src; });
const GRIP_RADIUS = 0.0165;

function basis(a, b) {
  const A = a.clone().normalize(), B = b.clone().addScaledVector(A, -A.dot(b)).normalize(), C = A.clone().cross(B);
  return new THREE.Matrix4().makeBasis(A, B, C);
}

function sleeve(mesh) {   // tay áo xắn che chỗ cắt ở cẳng tay
  const p = mesh.geometry.attributes.position, far = [], mid = V(0, 0, 0);
  for (let i = 0; i < p.count; i++) { const x = p.getX(i); if (x < -0.158 && x > -0.182) far.push(V(x, p.getY(i), p.getZ(i))); }
  if (!far.length) return null;
  for (const q of far) mid.addScaledVector(q, 1 / far.length);
  const radius = far.reduce((m, q) => Math.max(m, Math.hypot(q.y - mid.y, q.z - mid.z)), 0.03) * 1.1;
  const dir = V(mid.x, mid.y, mid.z).normalize();   // từ cổ tay ra khuỷu
  const cloth = new THREE.MeshStandardMaterial({ color: 0x33475c, roughness: 0.92 });
  const g = new THREE.Group();
  const tube = new THREE.Mesh(new THREE.CylinderGeometry(radius * 1.28, radius * 1.02, 0.36, 40, 1, false), cloth);
  tube.position.copy(mid).addScaledVector(dir, 0.17); tube.quaternion.setFromUnitVectors(V(0, 1, 0), dir);
  const cuff = new THREE.Mesh(new THREE.TorusGeometry(radius * 1.01, 0.0075, 14, 48), cloth);
  cuff.position.copy(mid).addScaledVector(dir, -0.006); cuff.quaternion.setFromUnitVectors(V(0, 0, 1), dir);
  tube.castShadow = cuff.castShadow = true;
  g.add(tube, cuff);
  return g;
}

export async function loadHands({ models, meta, skin }) {
  const image = await load('data:image/jpeg;base64,' + skin);
  const map = new THREE.Texture(image); map.flipY = false; map.colorSpace = THREE.SRGBColorSpace; map.anisotropy = 8; map.needsUpdate = true;
  const flesh = new THREE.MeshStandardMaterial({ map, roughness: 0.52, color: 0xfff2ea, emissive: 0x2c0d06, emissiveIntensity: 0.22 });
  const nail = new THREE.MeshStandardMaterial({ map, roughness: 0.24, color: 0xffe4de, emissive: 0x2c0d06, emissiveIntensity: 0.18 });
  const loader = new GLTFLoader(), hands = {};
  for (const [name, data] of Object.entries(models)) {
    const gltf = await loader.parseAsync(bytes(data), '');
    const holder = new THREE.Group(), found = [];
    gltf.scene.updateMatrixWorld(true);
    gltf.scene.traverse(o => { if (o.isMesh) found.push(o); });
    for (const m of found) {
      m.geometry.applyMatrix4(m.matrixWorld); m.position.set(0, 0, 0); m.quaternion.identity(); m.scale.set(1, 1, 1);
      m.material = /nail/i.test(m.material.name) ? nail : flesh; m.castShadow = true; m.receiveShadow = true;
      holder.add(m);
    }
    const arm = found.length && sleeve(found[0]);
    if (arm) holder.add(arm);
    holder.visible = false;
    hands[name] = holder;
  }

  // Xoay sao cho (srcA, srcB) của bàn tay trùng (dstA, dstB) ngoài bàn, rồi đưa điểm srcPoint tới dstPoint.
  function place(hand, srcA, srcB, srcPoint, dstA, dstB, dstPoint) {
    hand.quaternion.setFromRotationMatrix(basis(dstA, dstB).multiply(basis(srcA, srcB).transpose()));
    hand.position.copy(dstPoint).sub(srcPoint.clone().applyQuaternion(hand.quaternion));
    hand.visible = true;
  }
  const arr = a => V(a[0], a[1], a[2]);
  return {
    all: Object.values(hands),
    hide() { for (const h of Object.values(hands)) h.visible = false; },
    // Nắm cán: point / axis của cán (axis hướng về phía ngón cái), arm = hướng từ tay ra cổ tay.
    grip(side, point, axis, arm, radius = GRIP_RADIUS) {
      const m = meta[side].grip, src = arr(m.axisPoint); src.y -= radius - GRIP_RADIUS;
      place(hands[`grip-${side}`], arr(m.axisDir), V(-1, 0, 0), src, axis, arm, point);
    },
    // Cầm bút: tip = đầu bút, dir = từ đầu bút ra đuôi.
    pencil(side, tip, dir, arm) {
      const m = meta[side].pencil;
      place(hands[`pencil-${side}`], arr(m.dir), V(0, 1, 0), arr(m.tip), dir, V(arm.x * 0.5, 1, arm.z * 0.5), tip);
    },
    pinch(side, point, fingers, back = V(0, 1, 0)) {
      const m = meta[side].pinch;
      place(hands[`pinch-${side}`], V(1, 0, 0), V(0, 1, 0), arr(m.point), fingers, back, point);
    },
    // Đặt lòng bàn tay: điểm đầu ngón giữa chạm vào point, các ngón hướng theo fingers.
    press(side, point, fingers, back = V(0, 1, 0)) {
      const m = meta[side].press, pad = arr(m.pads[1]); pad.y = m.low + 0.004;
      place(hands[`press-${side}`], V(1, 0, 0), V(0, 1, 0), pad, fingers, back, point);
    },
    shift(offset) { for (const h of Object.values(hands)) if (h.visible) h.position.add(offset); }
  };
}
