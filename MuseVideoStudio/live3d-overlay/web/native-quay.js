// Dựng bến đá hiển thị (lưới độ cao cùng hàm với độ cao người đứng) cho cảnh biển có bộ binh. Xem native-quay-plan.js.
import * as THREE from 'three';
import { makeQuay, QUAY_RAMP } from './native-quay-plan.js';

export function buildQuay(scene, S, rects, boats) {
  if (!rects.length || !S.env || !S.env.hgt) return null;
  const quay = makeQuay(rects, boats);
  if (!S.env._quayWrapped) { const base = S.env.hgt; S.env.hgt = (x, z) => base(x, z) + quay.raise(x, z); S.env._quayWrapped = true; }
  const group = new THREE.Group(); group.name = 'native_quay'; scene.add(group);
  const stone = new THREE.Color(0x8a8576), wet = new THREE.Color(0x4f5a58);
  const mat = new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: .93, vertexColors: true, polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -1 });
  for (const r of rects) {
    const pad = QUAY_RAMP + .3, x0 = r.x0 - pad, x1 = r.x1 + pad, z0 = r.z0 - pad, z1 = r.z1 + pad;
    let step = .5; while (((x1 - x0) / step + 1) * ((z1 - z0) / step + 1) > 40000) step *= 1.5;
    const nx = Math.max(2, Math.ceil((x1 - x0) / step)), nz = Math.max(2, Math.ceil((z1 - z0) / step)), pos = [], col = [], idx = [];
    for (let j = 0; j <= nz; j++) for (let i = 0; i <= nx; i++) {
      const x = x0 + (x1 - x0) * i / nx, z = z0 + (z1 - z0) * j / nz, y = quay.surface(x, z);
      pos.push(x, y, z);
      // ván lát đá: ô vuông 2 m, tối dần về phía mép sát nước
      const joint = (Math.abs(((x / 2) % 1 + 1) % 1 - .5) > .46 || Math.abs(((z / 2) % 1 + 1) % 1 - .5) > .46) ? .86 : 1, k = joint * (.94 + ((Math.floor(x / 2) * 7 + Math.floor(z / 2) * 13) % 5) * .02), t = THREE.MathUtils.clamp((y + .2) / (quay.top * .7), 0, 1);
      const c = wet.clone().lerp(stone, t).multiplyScalar(k); col.push(c.r, c.g, c.b);
    }
    for (let j = 0; j < nz; j++) for (let i = 0; i < nx; i++) { const a = j * (nx + 1) + i, b = a + 1, d = a + nx + 1, e = d + 1; idx.push(a, d, b, b, d, e); }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('color', new THREE.Float32BufferAttribute(col, 3)); g.setIndex(idx); g.computeVertexNormals();
    const mesh = new THREE.Mesh(g, mat); mesh.receiveShadow = true; mesh.castShadow = true; group.add(mesh);
  }
  return { quay, group };
}
