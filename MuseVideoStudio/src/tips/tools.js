// Dụng cụ mộc dựng bằng code. Mỗi hàm trả một nhóm có khung toạ độ riêng (ghi ở đầu hàm); đơn vị mét.
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';

const std = (color, rough = 0.5, metal = 0, extra = {}) => new THREE.MeshStandardMaterial({ color, roughness: rough, metalness: metal, ...extra });
export const MAT = {
  steel: std(0xc9ccd0, 0.3, 0.95), dark: std(0x4a4d52, 0.45, 0.85), brass: std(0xc9a14a, 0.35, 0.9),
  red: std(0xc0392b, 0.42), yellow: std(0xf2b51d, 0.4), black: std(0x18191b, 0.6), rubber: std(0x25272a, 0.85),
  white: std(0xf1efe8, 0.35), orange: std(0xe8711a, 0.45), teal: std(0x0f7d8c, 0.42), graphite: std(0x2a2b30, 0.3, 0.6),
  lead: std(0x222226, 0.45, 0.35), tip: std(0xd9b17a, 0.7), glue: std(0xf6f1e2, 0.18), string: std(0xd13a2a, 0.6)
};
const mesh = (geo, mat, x = 0, y = 0, z = 0) => { const m = new THREE.Mesh(geo, mat); m.position.set(x, y, z); m.castShadow = true; m.receiveShadow = true; return m; };
const box = (w, h, d, mat, x, y, z, r = 0) => mesh(r ? new RoundedBoxGeometry(w, h, d, 3, Math.min(r, w / 2.2, h / 2.2, d / 2.2)) : new THREE.BoxGeometry(w, h, d), mat, x, y, z);
const cyl = (r1, r2, h, mat, x, y, z, seg = 28) => mesh(new THREE.CylinderGeometry(r1, r2, h, seg), mat, x, y, z);
const lathe = (points, mat, seg = 36) => mesh(new THREE.LatheGeometry(points.map(p => new THREE.Vector2(p[0], p[1])), seg), mat);
const group = (...children) => { const g = new THREE.Group(); g.add(...children.filter(Boolean)); return g; };
const woodHandle = () => std(0x9a5a2c, 0.38);

function canvasTexture(w, h, draw) {
  const c = document.createElement('canvas'); c.width = w; c.height = h; draw(c.getContext('2d'), w, h);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; return t;
}

// Đầu chì ở gốc, thân theo +Y. Bút đánh dấu thân xám bạc như thợ hay dùng.
export function pencil() {
  const g = group(
    mesh(new THREE.ConeGeometry(0.0016, 0.006, 16), MAT.lead, 0, 0.003, 0),
    cyl(0.0034, 0.0016, 0.012, MAT.tip, 0, 0.012, 0, 6),
    cyl(0.0046, 0.0046, 0.125, std(0x8d939a, 0.32, 0.55), 0, 0.0805, 0, 8),
    cyl(0.0049, 0.0049, 0.022, MAT.white, 0, 0.102, 0),
    cyl(0.0048, 0.0048, 0.004, MAT.black, 0, 0.102, 0),
    cyl(0.0049, 0.0049, 0.016, MAT.black, 0, 0.151, 0)
  );
  g.children[0].rotation.x = Math.PI;
  return g;
}

// Dao rạch gạch cầm tay: bánh xe ở gốc (y = 0), cán cam đi lên +Y như cây bút.
export function tileScorer() {
  const g = group(
    cyl(0.0048, 0.0048, 0.0016, MAT.steel, 0, 0.0048, 0, 24),
    box(0.0045, 0.012, 0.009, MAT.dark, 0, 0.012, 0),
    cyl(0.0035, 0.0055, 0.03, MAT.steel, 0, 0.033, 0),
    cyl(0.0078, 0.0078, 0.1, std(0xe8711a, 0.45), 0, 0.098, 0),
    cyl(0.0082, 0.0082, 0.012, MAT.black, 0, 0.142, 0)
  );
  g.children[0].rotation.z = Math.PI / 2;
  return g;
}

// Ống nước nhô lên khỏi sàn: gốc ở mặt sàn, cao h (m).
export function pipe(r = 0.016, h = 0.14) {
  return group(cyl(r, r, h, std(0xf1efe8, 0.4), 0, h / 2, 0, 36), cyl(r * 1.25, r * 1.25, 0.012, std(0xdedbd2, 0.5), 0, h - 0.006, 0, 36));
}

// Êke trong như thợ dùng: cạnh kẻ dọc trục X từ 0 tới len, thân mở về phía +Z; mặt dưới ở y = 0.
export function setSquare(len = 0.19) {
  const shape = new THREE.Shape([new THREE.Vector2(0, 0), new THREE.Vector2(len, 0), new THREE.Vector2(0, -len * 0.82)]);
  const hole = new THREE.Path([new THREE.Vector2(len * 0.14, -len * 0.14), new THREE.Vector2(len * 0.52, -len * 0.14), new THREE.Vector2(len * 0.14, -len * 0.45)]);
  shape.holes.push(hole);
  const geo = new THREE.ExtrudeGeometry(shape, { depth: 0.003, bevelEnabled: false });
  geo.rotateX(-Math.PI / 2);
  const body = mesh(geo, new THREE.MeshPhysicalMaterial({ color: 0xe9f4f8, roughness: 0.08, transmission: 0, transparent: true, opacity: 0.3, depthWrite: false }));
  body.castShadow = false;
  const edge = new THREE.LineSegments(new THREE.EdgesGeometry(geo, 30), new THREE.LineBasicMaterial({ color: 0x6f8791, transparent: true, opacity: 0.85 }));
  const ticks = canvasTexture(1024, 64, (c, w) => {
    c.fillStyle = '#1d2a33';
    for (let i = 0; i <= 190; i++) c.fillRect(8 + i * (w - 16) / 190, 0, 2, i % 10 === 0 ? 30 : i % 5 === 0 ? 22 : 14);
    c.font = 'bold 22px sans-serif'; c.textAlign = 'center';
    for (let i = 0; i <= 19; i++) c.fillText(String(i), 10 + i * (w - 20) / 19, 56);
    c.fillStyle = '#c0392b'; c.fillRect(0, 60, w, 3);
  });
  const strip = mesh(new THREE.PlaneGeometry(len * 0.96, len * 0.06), new THREE.MeshBasicMaterial({ map: ticks, transparent: true, depthWrite: false }), len * 0.49, 0.0032, len * 0.033);
  strip.rotation.x = -Math.PI / 2; strip.castShadow = false;
  return group(body, edge, strip);
}

// Thước thép: nằm dọc trục X từ 0 tới len, rộng 3 cm, mép đo ở z = 0, thân về phía +Z.
export function ruler(len = 0.4, tape = false) {
  const cm = Math.round(len * 100);
  const face = canvasTexture(2048, 160, (c, w, h) => {
    const g = c.createLinearGradient(0, 0, 0, h); if (tape) { g.addColorStop(0, '#f2c514'); g.addColorStop(0.5, '#ffd83a'); g.addColorStop(1, '#e8b70c'); } else { g.addColorStop(0, '#d9dde1'); g.addColorStop(0.5, '#eef1f3'); g.addColorStop(1, '#c3c8cd'); }
    c.fillStyle = g; c.fillRect(0, 0, w, h); c.fillStyle = '#1a1c1f'; c.textAlign = 'center'; c.font = 'bold 38px sans-serif';
    for (let i = 0; i <= cm * 10; i++) c.fillRect(i * w / (cm * 10) - 1, 0, i % 10 === 0 ? 3 : 2, i % 10 === 0 ? 56 : i % 5 === 0 ? 40 : 26);
    const every = cm > 30 ? 5 : cm > 20 ? 2 : 1;   // thước dài thì ghi số thưa, khỏi chồng chữ
    for (let i = every; i < cm; i += every) { c.fillStyle = tape && i % 10 === 0 ? '#c0281c' : '#1a1c1f'; c.fillText(String(i), i * w / cm, 108); }
  });
  const side = MAT.steel;
  const top = std(0xffffff, tape ? 0.5 : 0.34, tape ? 0.05 : 0.45, { map: face });
  const m = new THREE.Mesh(new THREE.BoxGeometry(len, tape ? 0.0008 : 0.0016, 0.03), [side, side, top, side, side, side]);
  m.position.set(len / 2, 0.0008, 0.015); m.castShadow = m.receiveShadow = true;
  return group(m);
}

// Cưa lưng: răng ở y = 0, mũi cưa tại x = 0, tay cầm phía x = +; userData.grip = tâm tay cầm và hướng ngón cái.
export function backSaw() {
  const len = 0.23, teeth = 58, shape = new THREE.Shape();
  shape.moveTo(0, 0.06); shape.lineTo(0, 0.006);
  for (let i = 0; i < teeth; i++) { const x = i * len / teeth; shape.lineTo(x + len / teeth * 0.2, 0); shape.lineTo(x + len / teeth, 0.0055); }
  shape.lineTo(len, 0.06); shape.closePath();
  const blade = mesh(new THREE.ExtrudeGeometry(shape, { depth: 0.0009, bevelEnabled: false }), std(0xd3d7da, 0.24, 0.95), 0, 0, -0.00045);
  const back = box(len * 0.98, 0.012, 0.0055, MAT.brass, len * 0.49, 0.063, 0, 0.0012);
  const h = new THREE.Shape();
  h.moveTo(0, -0.004); h.bezierCurveTo(0.03, -0.018, 0.07, -0.006, 0.098, 0.004); h.bezierCurveTo(0.112, 0.012, 0.094, 0.03, 0.088, 0.05);
  h.bezierCurveTo(0.082, 0.078, 0.098, 0.1, 0.075, 0.108); h.bezierCurveTo(0.04, 0.12, 0.004, 0.096, 0, 0.074); h.closePath();
  const hole = new THREE.Path(); hole.absellipse(0.04, 0.05, 0.019, 0.032, 0, Math.PI * 2, true, -0.28); h.holes.push(hole);
  const handle = mesh(new THREE.ExtrudeGeometry(h, { depth: 0.014, bevelEnabled: true, bevelThickness: 0.006, bevelSize: 0.005, bevelSegments: 4, curveSegments: 24 }), woodHandle(), len - 0.012, 0.004, -0.007);
  const g = group(blade, back, handle, cyl(0.005, 0.005, 0.029, MAT.brass, len + 0.004, 0.045, 0));
  g.children[3].rotation.x = Math.PI / 2;
  g.userData.grip = { point: new THREE.Vector3(len + 0.063, 0.054, 0), dir: new THREE.Vector3(-0.38, 0.92, 0) };
  g.userData.length = len;
  return g;
}

// Búa đinh: mặt đập ở gốc, hướng xuống -Y; cán đi theo +X. userData.grip ở cán.
export function hammer() {
  const head = group(
    cyl(0.0135, 0.0125, 0.03, MAT.dark, 0, 0.015, 0), cyl(0.0138, 0.0138, 0.004, MAT.steel, 0, 0.002, 0),
    box(0.026, 0.028, 0.03, MAT.dark, 0, 0.043, 0, 0.004)
  );
  for (const s of [-1, 1]) {
    const claw = mesh(new THREE.TorusGeometry(0.034, 0.0045, 10, 24, 1.05), MAT.dark, -0.034 * Math.sin(0.02), 0.02, s * 0.007);
    claw.rotation.set(0, Math.PI, 0.4); claw.position.set(0.0245 - 0.034, 0.02, s * 0.007); head.add(claw);
  }
  const handle = lathe([[0, 0], [0.0095, 0.002], [0.0088, 0.09], [0.0108, 0.17], [0.0145, 0.235], [0.0132, 0.262], [0, 0.265]], woodHandle());
  handle.rotation.z = -Math.PI / 2; handle.position.set(0, 0.043, 0);
  const g = group(head, handle);
  g.userData.grip = { point: new THREE.Vector3(0.205, 0.043, 0), dir: new THREE.Vector3(-1, 0, 0) };
  return g;
}

// Đục gỗ: lưỡi chạm ở gốc, thân theo +Y. userData.strike = đỉnh cán.
export function chisel(width = 0.016) {
  const blade = new THREE.BoxGeometry(width, 0.09, 0.0055, 1, 4, 1);
  const p = blade.attributes.position;
  for (let i = 0; i < p.count; i++) if (p.getY(i) < -0.03) p.setZ(i, p.getZ(i) * Math.max(0.08, (p.getY(i) + 0.045) / 0.015));
  blade.computeVertexNormals();
  const handle = lathe([[0, 0], [0.0085, 0.001], [0.011, 0.012], [0.0135, 0.06], [0.0138, 0.09], [0.0115, 0.108], [0, 0.11]], woodHandle());
  handle.position.y = 0.108;
  const g = group(mesh(blade, std(0xbfc4c9, 0.26, 0.95), 0, 0.045, 0), cyl(0.0065, 0.0065, 0.018, MAT.dark, 0, 0.098, 0), cyl(0.0095, 0.0095, 0.012, MAT.brass, 0, 0.113, 0), handle);
  g.userData.grip = { point: new THREE.Vector3(0, 0.165, 0), dir: new THREE.Vector3(0, 1, 0) };
  g.userData.strike = 0.219;
  return g;
}

export function nail(length = 0.04) {
  const tip = mesh(new THREE.ConeGeometry(0.0017, 0.006, 12), MAT.steel, 0, -length, 0); tip.rotation.x = Math.PI;
  return group(cyl(0.0045, 0.0045, 0.0018, MAT.steel, 0, -0.0009, 0), cyl(0.0017, 0.0017, length, MAT.steel, 0, -length / 2, 0, 12), tip);
}

export function screw(length = 0.032) {
  const g = group(cyl(0.0048, 0.0026, 0.0035, MAT.dark, 0, -0.0017, 0), cyl(0.002, 0.0018, length, MAT.dark, 0, -length / 2, 0, 10));
  for (let i = 0; i < 11; i++) { const r = mesh(new THREE.TorusGeometry(0.0024, 0.00055, 6, 14), MAT.dark, 0, -0.006 - i * (length - 0.01) / 11, 0); r.rotation.x = Math.PI / 2 + 0.12; g.add(r); }
  g.add(box(0.0062, 0.0006, 0.0012, MAT.black, 0, 0.0002, 0), box(0.0012, 0.0006, 0.0062, MAT.black, 0, 0.0002, 0));
  return g;
}

// Máy khoan pin: đầu mũi ở gốc, mũi hướng -Y; thân nằm trên, báng súng theo +X. spin.rotation.y làm mũi quay.
export function drill(radius = 0.004, driver = false) {   // driver: mũi bắt vít (thanh lục giác trơn) thay mũi khoan xoắn
  const twist = canvasTexture(64, 256, (c, w, h) => { c.fillStyle = '#c4c9ce'; c.fillRect(0, 0, w, h); c.strokeStyle = '#4b4f55'; c.lineWidth = 9; for (let y = -w; y < h + w; y += 30) { c.beginPath(); c.moveTo(0, y); c.lineTo(w, y - w * 0.7); c.stroke(); } });
  const spin = group(
    cyl(radius, radius, 0.055, std(0xffffff, 0.3, 0.8, { map: twist }), 0, 0.0315, 0, 20),
    mesh(new THREE.ConeGeometry(radius, 0.006, 20), MAT.steel, 0, 0.003, 0),
    cyl(0.011, 0.0065, 0.022, MAT.steel, 0, 0.07, 0), cyl(0.0135, 0.0135, 0.012, MAT.dark, 0, 0.087, 0)
  );
  spin.children[1].rotation.x = Math.PI;
  if (driver) {
    spin.children[0].geometry = new THREE.CylinderGeometry(0.0036, 0.0036, 0.055, 6); spin.children[0].material = MAT.steel;
    spin.children[1].geometry = new THREE.CylinderGeometry(0.0036, 0.0012, 0.006, 6); spin.children[1].rotation.x = 0;
  }
  const body = group(
    cyl(0.029, 0.024, 0.1, MAT.teal, 0, 0.145, 0), cyl(0.03, 0.03, 0.018, MAT.black, 0, 0.11, 0), cyl(0.026, 0.02, 0.014, MAT.black, 0, 0.2, 0),
    box(0.11, 0.032, 0.03, MAT.rubber, 0.072, 0.142, 0, 0.012),
    box(0.04, 0.066, 0.05, MAT.teal, 0.145, 0.142, 0, 0.009), box(0.012, 0.07, 0.054, MAT.black, 0.168, 0.142, 0, 0.004),
    box(0.012, 0.022, 0.012, MAT.red, 0.044, 0.118, 0, 0.003)
  );
  const g = group(spin, body);
  g.userData.spin = spin;
  g.userData.grip = { point: new THREE.Vector3(0.078, 0.142, 0), dir: new THREE.Vector3(-1, 0, 0) };
  return g;
}

// Chai keo: đầu vòi ở gốc, thân theo +Y.
export function glueBottle() {
  const nozzle = lathe([[0.0016, 0], [0.004, 0.006], [0.0055, 0.022], [0.011, 0.03], [0.012, 0.042]], MAT.orange);
  const body = lathe([[0.012, 0.042], [0.029, 0.062], [0.031, 0.075], [0.029, 0.11], [0.031, 0.15], [0.029, 0.168], [0, 0.17]], MAT.white);
  const label = cyl(0.0314, 0.0308, 0.05, std(0xf2b51d, 0.45), 0, 0.118, 0, 36);
  const g = group(nozzle, body, label);
  g.userData.grip = { point: new THREE.Vector3(0, 0.12, 0), dir: new THREE.Vector3(0, 1, 0) };
  g.userData.gripScale = 1.75;
  return g;
}

// Cục chà nhám: đáy giữa ở gốc.
export function sander() {
  const paper = canvasTexture(256, 256, (c, w, h) => { c.fillStyle = '#8a5a36'; c.fillRect(0, 0, w, h); for (let i = 0; i < 6000; i++) { c.fillStyle = 'rgba(' + (i % 2 ? '40,22,10' : '210,170,120') + ',' + Math.random() * 0.5 + ')'; c.fillRect(Math.random() * w, Math.random() * h, 2, 2); } });
  return group(box(0.094, 0.006, 0.062, std(0xffffff, 0.95, 0, { map: paper }), 0, 0.003, 0), box(0.09, 0.03, 0.058, std(0xd8b88a, 0.55), 0, 0.021, 0, 0.008));
}

// Cảo chữ F: đệm ép chạm ở gốc; thanh đứng phía -Z cách đệm `reach`. screw.position.y thay đổi khi siết.
export function clampTool(reach = 0.095) {
  const screwPart = group(cyl(0.012, 0.012, 0.006, MAT.rubber, 0, 0.003, 0), cyl(0.0045, 0.0045, 0.052, MAT.steel, 0, 0.03, 0), lathe([[0, 0.056], [0.01, 0.058], [0.013, 0.085], [0.011, 0.1], [0, 0.102]], MAT.red));
  const g = group(screwPart,
    box(0.02, 0.014, reach + 0.014, MAT.dark, 0, 0.05, -reach / 2, 0.003), box(0.009, 0.1, 0.022, MAT.steel, 0, 0.008, -reach, 0.001),
    box(0.02, 0.012, 0.04, MAT.dark, 0, -0.036, -reach + 0.014, 0.003));
  g.userData.screw = screwPart;
  return g;
}

// Com-pa: mũi kim ở gốc; chân chì cách kim r theo +X. Trả nhóm mới theo bán kính.
export function compass(r = 0.04) {
  const h = 0.11, a = new THREE.Vector3(0, 0, 0), b = new THREE.Vector3(r, 0, 0), top = new THREE.Vector3(r / 2, h, 0);
  const leg = (p, mat) => { const d = top.clone().sub(p), m = cyl(0.003, 0.0016, d.length(), mat, 0, 0, 0, 12); m.position.copy(p).addScaledVector(d, 0.5); m.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), d.normalize()); return m; };
  const g = group(leg(a, MAT.steel), leg(b, MAT.brass), mesh(new THREE.SphereGeometry(0.008, 20, 14), MAT.dark, r / 2, h, 0), cyl(0.0045, 0.0045, 0.022, MAT.dark, r / 2, h + 0.016, 0), cyl(0.0012, 0.0008, 0.012, MAT.lead, r, 0.004, 0, 8));
  g.userData.knob = new THREE.Vector3(r / 2, h + 0.02, 0);
  return g;
}

export function pin() { return group(cyl(0.0012, 0.0004, 0.022, MAT.steel, 0, 0.011, 0, 10), mesh(new THREE.SphereGeometry(0.005, 18, 12), MAT.red, 0, 0.025, 0)); }

// ---------- đồ quanh nhà cho các mẹo xử lý lỗi ----------
// Tăm: đầu nhọn ở gốc, thân theo +Y.
export function toothpick() {
  const wood = std(0xe8cf9a, 0.6);
  const tip = mesh(new THREE.ConeGeometry(0.0012, 0.008, 10), wood, 0, 0.004, 0); tip.rotation.x = Math.PI;
  return group(tip, cyl(0.0012, 0.0012, 0.05, wood, 0, 0.033, 0, 10), cyl(0.0004, 0.0012, 0.007, wood, 0, 0.0615, 0, 10));
}
// Cuộn băng dính xanh nằm đứng, tâm ở gốc.
export function tapeRoll() {
  const ring = mesh(new THREE.TorusGeometry(0.027, 0.009, 16, 40), std(0x2f79c4, 0.75));
  ring.scale.z = 1.35;
  return group(ring, mesh(new THREE.TorusGeometry(0.018, 0.0022, 10, 36), std(0xc7a878, 0.8)));
}
// Dây thun dẹt căng hình bầu, nằm ngang, tâm ở gốc.
export function rubberBand() {   // dây thun bản to (cắt ra) vắt ngang đầu vít, hai đầu rủ xuống mặt gỗ
  const rubber = std(0x2faa62, 0.6);
  const top = box(0.026, 0.0016, 0.012, rubber, 0, 0, 0, 0.0006);
  const end = s => { const b = box(0.02, 0.0016, 0.012, rubber, s * 0.0222, -0.0017, 0, 0.0006); b.rotation.z = -s * 0.19; return b; };
  return group(top, end(1), end(-1));
}
// Kẹp quần áo gỗ: mỏ kẹp ở gốc, thân theo +X.
export function clothespin() {
  const wood = std(0xd9a766, 0.55);
  const jaw = s => { const b = box(0.072, 0.0085, 0.006, wood, 0.034, 0, s * 0.0048, 0.0015); b.rotation.y = -s * 0.07; return b; };
  const spring = mesh(new THREE.TorusGeometry(0.0062, 0.0012, 8, 24), MAT.steel, 0.036, 0.005, 0); spring.rotation.x = Math.PI / 2;
  return group(jaw(1), jaw(-1), spring);
}
// Bánh xà phòng, đáy giữa ở gốc.
export function soapBar() { return group(box(0.066, 0.022, 0.04, std(0xbfe3c4, 0.35), 0, 0.011, 0, 0.01)); }
// Đinh dùng cho mẹo đập tù mũi: đứng ngược, đầu đinh ở gốc, mũi hướng +Y. blunt = đã đập tù.
export function upNail(length = 0.042) {
  const tip = mesh(new THREE.ConeGeometry(0.0021, 0.008, 12), MAT.steel, 0, length + 0.004, 0);
  const flat = cyl(0.0021, 0.0021, 0.002, MAT.steel, 0, length + 0.001, 0, 12);
  const g = group(cyl(0.005, 0.005, 0.0022, MAT.steel, 0, 0.0011, 0), cyl(0.0021, 0.0021, length, MAT.steel, 0, length / 2, 0, 12), tip, flat);
  flat.visible = false; g.userData = { tip, flat, length };
  return g;
}

// Vồ gỗ hoặc dụng cụ bày trên bàn lúc mở đầu.
export function spread() {
  const lay = (obj, x, z, ry, rx = 0, y = 0) => { const w = group(obj); obj.rotation.x = rx; w.position.set(x, y, z); w.rotation.y = ry; return w; };
  const saw = backSaw(); const ham = hammer(); const chi = chisel(); const pen = pencil(); const sq = setSquare(0.16); const rl = ruler(0.3); const gl = glueBottle(); const dr = drill(); const sd = sander();
  return group(
    lay(saw, -0.42, -0.19, 0.22, -Math.PI / 2, 0.008), lay(ham, 0.16, -0.24, -0.35, Math.PI / 2, 0.014), lay(chi, -0.33, 0.1, 0.9, Math.PI / 2 - 0.02, 0.012),
    lay(pen, -0.2, 0.16, -1.1, Math.PI / 2, 0.005), lay(sq, 0.24, 0.02, 0.5, 0, 0.001), lay(rl, -0.14, 0.2, 0.03, 0, 0.001),
    lay(gl, 0.36, -0.14, 0, 0, 0), lay(dr, 0.3, 0.19, 2.4, -Math.PI / 2, 0.03), lay(sd, -0.05, -0.22, 0.5, 0, 0)
  );
}
