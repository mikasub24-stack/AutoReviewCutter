// Dựng hình từ bản vẽ (shape-spec.js) bằng three.js. Cùng một bộ dựng cho Live3D Studio (người dùng tự tạo, sửa) và cho bài Muse (vẽ tự động).
// Mỗi bộ phận thành một nhóm có tên đúng tên bộ phận, để soát lại sau khi dựng và để người dùng bấm chọn sửa.
import { normalizeShape, MATERIALS, copiesOf } from './shape-spec.js';

export function makeShapeKit(THREE, { texFor = null } = {}) {
  const D2R = Math.PI / 180, matCache = new Map();
  const V2 = (x, y) => new THREE.Vector2(x, y);

  // Vật liệu: màu theo loại, thêm sắc độ loang theo đỉnh (gỗ, đất, gốm không phẳng một màu); tre, gỗ có vân dọc
  function material(m) {
    const base = MATERIALS[m.type] || MATERIALS.wood, color = m.color || base.color, key = m.type + '|' + color + '|' + (m.rough ?? '') + '|' + (m.metal ?? '');
    if (matCache.has(key)) return matCache.get(key);
    const opt = { color: new THREE.Color(color), roughness: m.rough ?? base.rough, metalness: m.metal ?? base.metal, vertexColors: true };
    let mt;
    if (base.glass) mt = new THREE.MeshPhysicalMaterial({ ...opt, vertexColors: false, transmission: .9, transparent: true, opacity: .35, ior: 1.5 });
    else if (m.type === 'glaze') mt = new THREE.MeshPhysicalMaterial({ ...opt, clearcoat: .8, clearcoatRoughness: .15 });
    else mt = new THREE.MeshStandardMaterial(opt);
    if (texFor) { const t = texFor(m.type); if (t) Object.assign(mt, t); }
    mt.name = 'shape_' + m.type; matCache.set(key, mt); return mt;
  }
  // loang màu theo vị trí: nhiễu rẻ, ổn định theo hạt giống của bộ phận
  function tint(g, type, seed) {
    const p = g.attributes.position, n = p.count, c = new Float32Array(n * 3), grain = /wood|bamboo|rattan/.test(type), amp = /metal|bronze|brass|glass|glaze|paint/.test(type) ? .05 : .14;
    const h = (x, y, z) => { const s = Math.sin(x * 12.9898 + y * 78.233 + z * 37.719 + seed) * 43758.5453; return s - Math.floor(s); };
    for (let i = 0; i < n; i++) { const x = p.getX(i), y = p.getY(i), z = p.getZ(i);
      let v = .5 * Math.sin(x * 3.1 + seed) * Math.sin(z * 2.7 - seed) + .5 * (h(Math.round(x * 8), Math.round(y * 8), Math.round(z * 8)) - .5);
      if (grain) v = .6 * Math.sin((x + z) * 40 + Math.sin(y * 3 + seed) * 2) * .5 + .4 * v;
      const k = 1 + v * amp; c[i * 3] = c[i * 3 + 1] = c[i * 3 + 2] = k; }
    g.setAttribute('color', new THREE.BufferAttribute(c, 3)); return g;
  }
  // thân tiện: hồ sơ [[bán kính, cao]...] từ dưới lên; wall > 0 thì có thành trong (rỗng), đáy dày bằng thành, miệng có viền bo
  function latheProfile(profile, wall, { bottom = true } = {}) {
    const outer = profile.map(q => [Math.max(0, q[0]), q[1]]);
    if (!(wall > 0)) { const pts = outer.slice(); if (bottom && pts[0][0] > 1e-4) pts.unshift([0, pts[0][1]]); const L = pts[pts.length - 1]; if (L[0] > 1e-4) pts.push([0, L[1]]); return pts; }
    const inner = [];
    for (let i = 0; i < outer.length; i++) {   // dời vào trong theo pháp tuyến của hồ sơ
      const a = outer[Math.max(0, i - 1)], b = outer[Math.min(outer.length - 1, i + 1)], tx = b[0] - a[0], ty = b[1] - a[1], L = Math.hypot(tx, ty) || 1;
      let nx = ty / L, ny = -tx / L; if (nx > 0) { nx = -nx; ny = -ny; }   // pháp tuyến hướng vào trục
      inner.push([Math.max(0, outer[i][0] + nx * wall), outer[i][1] + ny * wall]);
    }
    if (bottom) inner[0] = [Math.max(0, inner[0][0]), outer[0][1] + wall];
    const top = outer[outer.length - 1], itop = inner[inner.length - 1], rim = [(top[0] + itop[0]) / 2, top[1] + wall * .35];
    const pts = [];
    if (bottom && outer[0][0] > 1e-4) pts.push([0, outer[0][1]]);
    pts.push(...outer, rim, ...inner.reverse());
    if (bottom && pts[pts.length - 1][0] > 1e-4) pts.push([0, pts[pts.length - 1][1]]);
    return pts;
  }
  const lathe = (pts, seg = 64) => { const g = new THREE.LatheGeometry(pts.map(q => V2(q[0], q[1])), seg); g.computeVertexNormals(); return g; };
  function roundedBox(w, h, d, r) {
    r = Math.min(r, w / 2 - 1e-3, h / 2 - 1e-3, d / 2 - 1e-3); if (!(r > 0)) return new THREE.BoxGeometry(w, h, d);
    const seg = 6, g = new THREE.BoxGeometry(w, h, d, seg, seg, seg), p = g.attributes.position, v = new THREE.Vector3(), c = new THREE.Vector3(), n = new THREE.Vector3(), hx = w / 2 - r, hy = h / 2 - r, hz = d / 2 - r;
    for (let i = 0; i < p.count; i++) { v.fromBufferAttribute(p, i); c.set(Math.max(-hx, Math.min(hx, v.x)), Math.max(-hy, Math.min(hy, v.y)), Math.max(-hz, Math.min(hz, v.z))); n.copy(v).sub(c); if (n.lengthSq() > 1e-12) { n.setLength(r); v.copy(c).add(n); p.setXYZ(i, v.x, v.y, v.z); } }
    g.computeVertexNormals(); return g;
  }
  // các khối hình học của một bộ phận (một bộ phận có thể là vài khối: hộp rỗng = đáy + 4 vách)
  function geoms(p) {
    const w = p.wall, seg = p.seg || 48;
    switch (p.kind) {
      case 'box': {
        const r = p.round ?? Math.min(p.w, p.h, p.d) * .08;
        if (!(w > 0)) return [roundedBox(p.w, p.h, p.d, r)];
        const out = [], rr = Math.min(r, w * .45), put = (g, x, y, z) => { g.translate(x, y, z); out.push(g); };
        put(roundedBox(p.w, w, p.d, rr), 0, -p.h / 2 + w / 2, 0);
        put(roundedBox(w, p.h, p.d, rr), -p.w / 2 + w / 2, 0, 0); put(roundedBox(w, p.h, p.d, rr), p.w / 2 - w / 2, 0, 0);
        put(roundedBox(p.w - 2 * w, p.h, w, rr), 0, 0, -p.d / 2 + w / 2); put(roundedBox(p.w - 2 * w, p.h, w, rr), 0, 0, p.d / 2 - w / 2);
        if (p.lid) put(roundedBox(p.w, w, p.d, rr), 0, p.h / 2 - w / 2, 0);
        return out;
      }
      case 'cylinder': case 'cone': {
        const r0 = p.r, r1 = p.kind === 'cone' ? (p.rTop ?? 0) : (p.rTop ?? p.r), h = p.h;
        if (w > 0) return [lathe(latheProfile([[r0, -h / 2], [r1, h / 2]], w, { bottom: !p.open }), seg)];
        const g = new THREE.CylinderGeometry(r1, r0, h, seg, Math.max(1, Math.round(h * 6)), !!p.open); return [g];
      }
      case 'sphere': {
        const cut = Math.min(1, Math.max(.05, p.cut ?? 1)), n = 24, prof = [];   // cut: phần giữ lại tính từ đáy (0,5 = nửa cầu như cái bát)
        for (let i = 0; i <= n; i++) { const a = -Math.PI / 2 + Math.PI * cut * i / n; prof.push([Math.cos(a) * p.r, Math.sin(a) * p.r]); }
        if (w > 0) return [lathe(latheProfile(prof, w, { bottom: false }), seg)];
        if (cut >= 1) return [new THREE.SphereGeometry(p.r, seg, seg / 2)];
        return [lathe(latheProfile(prof, 0, { bottom: false }), seg)];
      }
      case 'torus': return [new THREE.TorusGeometry(p.R, p.r, 16, seg * 2, (p.arc ?? 360) * D2R)];
      case 'lathe': return [lathe(latheProfile(p.profile, w, { bottom: p.bottom !== false }), seg)];
      case 'tube': {
        const curve = new THREE.CatmullRomCurve3(p.path.map(q => new THREE.Vector3(q[0], q[1], q[2])), !!p.closed, 'centripetal'), n = Math.max(24, Math.round(curve.getLength() * 30));
        const segs = Math.min(400, n), g = new THREE.TubeGeometry(curve, segs, p.r, 12, !!p.closed);
        if (p.taper && p.taper !== 1) {   // thuôn dần từ gốc tới ngọn (cành, sừng, quai)
          const pos = g.attributes.position, ring = 13, v = new THREE.Vector3();
          for (let i = 0; i < pos.count; i++) { const k = Math.floor(i / ring) / Math.max(1, segs), s = 1 + (p.taper - 1) * k, c = curve.getPointAt(Math.min(1, k)); v.fromBufferAttribute(pos, i).sub(c).multiplyScalar(s).add(c); pos.setXYZ(i, v.x, v.y, v.z); }
          g.computeVertexNormals();
        }
        if (!p.closed) {   // bịt hai đầu bằng nút tròn, không để lộ lỗ rỗng
          for (const u of [0, 1]) { const c = curve.getPointAt(u), s = new THREE.SphereGeometry(p.r * (u && p.taper ? p.taper : 1), 12, 8); s.translate(c.x, c.y, c.z); g.userData.caps = (g.userData.caps || []).concat(s); }
        }
        return [g, ...(g.userData.caps || [])];
      }
      case 'extrude': {
        const sh = new THREE.Shape(p.outline.map(q => V2(q[0], q[1])));
        for (const hole of p.holes || []) if (Array.isArray(hole) && hole.length > 2) sh.holes.push(new THREE.Path(hole.map(q => V2(q[0], q[1]))));
        const bev = Math.min(p.bevel ?? .01, p.depth / 3);
        return [new THREE.ExtrudeGeometry(sh, { depth: p.depth, bevelEnabled: bev > 0, bevelThickness: bev, bevelSize: bev, bevelSegments: 3, curveSegments: 24 })];
      }
      case 'plane': { const g = new THREE.PlaneGeometry(p.w, p.d, Math.max(1, Math.round(p.w * 4)), Math.max(1, Math.round(p.d * 4))); g.rotateX(-Math.PI / 2); return [g]; }
    }
    return [];
  }
  // Dựng cả hình. Trả về nhóm; mỗi bộ phận là nhóm con tên = id, userData.part = bản vẽ bộ phận đó.
  function buildShape(raw) {
    const { spec, problems } = raw && raw.v === 1 && Array.isArray(raw.parts) && raw.parts.every(p => p.mat && p.pos) ? { spec: raw, problems: [] } : normalizeShape(raw);
    const root = new THREE.Group(); root.name = spec ? spec.name : 'Hình lỗi'; root.userData.shape = spec; root.userData.problems = problems;
    if (!spec) return root;
    const groups = new Map();
    spec.parts.forEach((p, k) => {
      const gs = geoms(p); if (!gs.length) return;
      const mt = material(p.mat), holder = new THREE.Group(); holder.name = p.id; holder.userData.part = p;
      copiesOf(p).forEach((c, ci) => {
        const one = new THREE.Group(); one.name = p.id + (ci ? '#' + ci : '');
        for (const g0 of gs) { const g = g0.clone(); tint(g, p.mat.type, k * 7.13 + ci * 1.7); const m = new THREE.Mesh(g, mt); m.castShadow = m.receiveShadow = true; m.name = p.id; one.add(m); }
        one.scale.set(...p.scl); one.rotation.set(p.rot[0] * D2R, p.rot[1] * D2R, p.rot[2] * D2R);
        const outer = new THREE.Group(); outer.position.set(...c.pos); outer.rotation.set(c.rot[0] * D2R, c.rot[1] * D2R, c.rot[2] * D2R); outer.add(one);
        if (p.repeat && p.repeat.jitter) { const j = p.repeat.jitter, s = Math.sin(ci * 91.7 + k) * 43758.5; const f = s - Math.floor(s); outer.rotation.y += (f - .5) * j; outer.scale.multiplyScalar(1 + (f - .5) * j * .4); }
        holder.add(outer);
      });
      holder.position.set(...p.pos); groups.set(p.id, holder);
    });
    for (const p of spec.parts) { const g = groups.get(p.id); if (!g) continue; const par = p.attach && groups.get(p.attach); (par || root).add(g); }
    return root;
  }
  // Soát lại SAU khi dựng: bộ phận nào không ra hình (khối rỗng, kích thước 0) thì báo
  function auditBuilt(root) {
    const out = [], spec = root.userData.shape; if (!spec) return ['Bản vẽ không đọc được.'];
    for (const p of spec.parts) {
      const g = root.getObjectByName(p.id); if (!g) { out.push(`«${p.name}» không dựng ra được.`); continue; }
      let tri = 0; g.traverse(m => { if (m.isMesh && m.name === p.id) tri += (m.geometry.index ? m.geometry.index.count : m.geometry.attributes.position.count) / 3; });
      const b = new THREE.Box3().setFromObject(g), s = b.getSize(new THREE.Vector3());
      if (!tri || b.isEmpty() || Math.min(s.x, s.y, s.z) < 1e-5 && p.kind !== 'plane') out.push(`«${p.name}» dựng ra không có hình.`);
    }
    return out;
  }
  return { buildShape, auditBuilt, material };
}
