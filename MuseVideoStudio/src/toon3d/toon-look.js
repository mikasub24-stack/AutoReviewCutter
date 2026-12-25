// Muse «Hoạt hình»: lớp «nét vẽ» cho cảnh 3D — tô 2 tông (cel), viền mực ở mép và nếp gấp, mây vẽ tay, đồi xa.
// Mã tự viết; dùng three.js (MIT).
import * as THREE from 'three';

// Thang sáng 3 nấc: tối / giữa / sáng, cắt gọn như hoạt hình vẽ tay.
const GRAD = (() => { const t = new THREE.DataTexture(new Uint8Array([120, 120, 120, 255, 200, 200, 200, 255, 255, 255, 255, 255]), 3, 1); t.minFilter = t.magFilter = THREE.NearestFilter; t.generateMipmaps = false; t.needsUpdate = true; return t; })();
const done = new WeakSet();
// Đổi vật liệu Lambert sang tô cel (giữ màu, màu đỉnh, độ trong). Gọi mỗi khung: rẻ vì nhớ những gì đã đổi.
// Xe / máy bay: hai bậc sáng gần nhau, trông như tô phẳng của tranh vẽ hơn là khối 3D.
const GRAD_SOFT = (() => { const t = new THREE.DataTexture(new Uint8Array([196, 196, 196, 255, 255, 255, 255, 255]), 2, 1); t.minFilter = t.magFilter = THREE.NearestFilter; t.needsUpdate = true; return t; })();
const softOf = o => { for (let p = o; p; p = p.parent) if (p.userData && p.userData.softTone) return true; return false; };
export function toonify(scene) {
  scene.traverse(o => {
    if (!o.isMesh || done.has(o)) return; done.add(o);
    const m = o.material; if (!m || m.type !== 'MeshLambertMaterial') return;
    const t = new THREE.MeshToonMaterial({ color: m.color, vertexColors: m.vertexColors, gradientMap: softOf(o) ? GRAD_SOFT : GRAD, transparent: m.transparent, opacity: m.opacity, side: m.side, depthWrite: m.depthWrite, map: m.map || null });
    t.flatShading = m.flatShading; if (m.clippingPlanes) t.clippingPlanes = m.clippingPlanes; o.material = t; m.dispose();
  });
}

// Viền mực: vẽ thêm một lượt pháp tuyến + độ sâu, rồi một lớp phủ tìm mép (độ sâu nhảy = viền ngoài, pháp tuyến gãy = nếp).
export function createInk(renderer, W, H) {
  const rt = new THREE.WebGLRenderTarget(W, H, { type: THREE.UnsignedByteType }); rt.depthTexture = new THREE.DepthTexture(W, H); rt.depthTexture.type = THREE.UnsignedIntType;
  const NORM = new THREE.MeshNormalMaterial({ side: THREE.DoubleSide }), NORMF = new THREE.MeshNormalMaterial({ flatShading: true, side: THREE.DoubleSide });
  // Vật một mặt (cây, đá…) giữ một mặt ở lượt viền: máy quay lọt vào trong thì không vẽ mặt trong thành vệt mực chéo màn hình.
  const NORM1 = new THREE.MeshNormalMaterial(), NORMF1 = new THREE.MeshNormalMaterial({ flatShading: true });
  const cardMat = new Map();
  const clipMat = new Map(); const clipNorm = m => { let n = clipMat.get(m); if (!n) { n = new THREE.MeshNormalMaterial({ side: THREE.DoubleSide, flatShading: !!m.flatShading, clippingPlanes: m.clippingPlanes }); clipMat.set(m, n); } return n; };
  const cardNormal = src => { let m = cardMat.get(src); if (m) return m; m = new THREE.ShaderMaterial({ uniforms: { map: { value: src.map } }, side: THREE.DoubleSide,
    vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); }',
    fragmentShader: 'uniform sampler2D map; varying vec2 vUv; void main(){ if (texture2D(map, vUv).a < .5) discard; gl_FragColor = vec4(.5,.5,1.,1.); }' }); cardMat.set(src, m); return m; };
  const quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), new THREE.ShaderMaterial({
    uniforms: { tN: { value: rt.texture }, tD: { value: rt.depthTexture }, px: { value: new THREE.Vector2(1 / W, 1 / H) }, w: { value: Math.max(1, H / 720 * 1.25) }, near: { value: .1 }, far: { value: 600 }, fogA: { value: 40 }, fogB: { value: 220 }, ink: { value: new THREE.Color('#2a2226') } },
    transparent: true, depthTest: false, depthWrite: false,
    vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy,0.,1.); }',
    fragmentShader: `uniform sampler2D tN; uniform sampler2D tD; uniform vec2 px; uniform float w, near, far, fogA, fogB; uniform vec3 ink; varying vec2 vUv;
      float lin(float z){ float n = z * 2. - 1.; return 2. * near * far / (far + near - n * (far - near)); }
      float D(vec2 o){ return lin(texture2D(tD, vUv + o * px * w).r); }
      vec3 N(vec2 o){ return texture2D(tN, vUv + o * px * w).rgb * 2. - 1.; }
      void main(){
        float d = D(vec2(0)), e = 0.; vec3 n = N(vec2(0));
        vec2 k[4]; k[0] = vec2(1,0); k[1] = vec2(-1,0); k[2] = vec2(0,1); k[3] = vec2(0,-1);
        float dmin = d;
        for (int i = 0; i < 4; i++) { float q = D(k[i]); dmin = min(dmin, q); e = max(e, smoothstep(.035, .07, abs(q - d) / max(q, d))); vec3 m = N(k[i]); e = max(e, smoothstep(.32, .55, 1. - dot(n, m)) * step(length(n), 1.9) * step(.2, length(m))); }
        float fog = smoothstep(fogA, fogB * 1.05, dmin);
        float a = e * (1. - fog * .9);
        if (a < .02) discard;
        gl_FragColor = vec4(ink, a * .92);
      }` }));
  const qs = new THREE.Scene(), qc = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1); qs.add(quad);
  return function draw(scene, cam) {
    const swap = [], bg = scene.background, auto = renderer.shadowMap.autoUpdate; let fxOn = false;
    scene.traverse(o => {
      if (o.isSprite && o.userData.occ && o.visible) fxOn = true;
      if (o.isPoints || o.isSprite) { if (o.visible) { swap.push([o, null]); o.visible = false; } return; }
      if (!o.isMesh) return;
      const m = o.material, inParentCard = o.parent && o.parent.userData && o.parent.userData.cv && o.parent.userData.card === o;
      if (!o.visible) return;
      if (o.userData.noInk || (m && m.transparent && !inParentCard && (m.opacity ?? 1) < .55) || (m && m.depthWrite === false)) { swap.push([o, null]); o.visible = false; return; }
      swap.push([o, m]); o.material = inParentCard ? cardNormal(m) : m.clippingPlanes && m.clippingPlanes.length ? clipNorm(m) : m.side === THREE.FrontSide ? (m.flatShading ? NORMF1 : NORM1) : m.flatShading ? NORMF : NORM;
    });
    scene.background = null; renderer.shadowMap.autoUpdate = false;
    const cc = renderer.getClearColor(new THREE.Color()), ca = renderer.getClearAlpha();
    renderer.setRenderTarget(rt); renderer.setClearColor(0x000000, 0); renderer.clear(); renderer.render(scene, cam); renderer.setRenderTarget(null);
    renderer.setClearColor(cc, ca);
    for (const [o, m] of swap) { if (m) o.material = m; else o.visible = true; }
    scene.background = bg; renderer.shadowMap.autoUpdate = auto;
    const u = quad.material.uniforms; u.near.value = cam.near; u.far.value = cam.far; if (scene.fog) { u.fogA.value = scene.fog.near; u.fogB.value = scene.fog.far; }
    const ac = renderer.autoClear; renderer.autoClear = false; renderer.render(qs, qc);
    // khói / lửa vẽ tay vẽ lại một lần trên lớp nét mực (vẫn bị vật đứng trước che), nên nét cây, người, rào phía sau không lộ trong khói
    if (fxOn) { const mask = cam.layers.mask, b2 = scene.background; scene.background = null; renderer.shadowMap.autoUpdate = false; cam.layers.set(5); renderer.render(scene, cam); cam.layers.mask = mask; scene.background = b2; renderer.shadowMap.autoUpdate = auto; }
    renderer.autoClear = ac;
  };
}

// Mây vẽ tay: cụm tròn kem, bụng hồng / xám, viền mực mảnh. Thẻ quay về máy quay.
function cloudTex(top, belly, seed) {
  const cv = document.createElement('canvas'); cv.width = 512; cv.height = 200; const c = cv.getContext('2d');
  let s = seed; const R = () => ((s = (s * 16807) % 2147483647) / 2147483647);
  const bumps = Array.from({ length: 7 }, (_, i) => ({ x: 70 + i * 62 + R() * 20, y: 125 - Math.sin(i / 6 * Math.PI) * 45 - R() * 15, r: 34 + Math.sin(i / 6 * Math.PI) * 32 + R() * 10 }));
  const low = Array.from({ length: 6 }, (_, i) => ({ x: 95 + i * 64, y: 140, r: 24 + (i % 2) * 6 }));
  const shape = () => { c.beginPath(); for (const b of [...bumps, ...low]) { c.moveTo(b.x + b.r, b.y); c.arc(b.x, b.y, b.r, 0, Math.PI * 2); } };
  c.lineWidth = 9; c.strokeStyle = 'rgba(70,50,60,.55)'; shape(); c.stroke();
  c.fillStyle = belly; shape(); c.fill();
  c.save(); c.translate(0, -16); c.fillStyle = top; shape(); c.fill(); c.restore();
  const t = new THREE.CanvasTexture(cv); t.colorSpace = THREE.SRGBColorSpace; return t;
}
export function clouds(scene, sky, n = 7, seed = 3) {
  const night = /night/.test(sky.name || ''); if (night) return;
  const warm = /evening|sunset|morning/.test(sky.name || ''), top = warm ? '#fff1dc' : '#ffffff', belly = warm ? '#f0b8a8' : '#d6e0ea';
  for (let i = 0; i < n; i++) {
    const m = new THREE.Sprite(new THREE.SpriteMaterial({ map: cloudTex(top, belly, seed * 97 + i * 13), fog: false, depthWrite: false, transparent: true, opacity: .96 }));
    const a = -Math.PI / 2 + (i / (n - 1) - .5) * 2.4 + (i === n - 1 ? Math.PI : 0) + (seed % 7) * .05, r = 230 + (i % 3) * 40; m.position.set(Math.cos(a) * r, 85 + (i * 37 % 50), Math.sin(a) * r); const w = 70 + (i * 53 % 50); m.scale.set(w, w * .39, 1); m.renderOrder = -1; scene.add(m);
  }
}
// Dãy đồi xa màu tím hồng mờ (như phông vẽ), một vòng quanh cảnh.
export function farHills(scene, col, seed = 5) {
  let s = seed; const R = () => ((s = (s * 16807) % 2147483647) / 2147483647);
  const g = new THREE.Group();
  for (let i = 0; i < 26; i++) { const a = i / 26 * Math.PI * 2, r = 300 + R() * 40, h = 22 + R() * 30, w = 70 + R() * 60;
    const m = new THREE.Mesh(new THREE.ConeGeometry(w, h, 5, 1), new THREE.MeshBasicMaterial({ color: col, fog: false })); m.position.set(Math.cos(a) * r, h / 2 - 4, Math.sin(a) * r); m.scale.z = .35; m.lookAt(0, h / 2 - 4, 0); m.userData.noInk = true; g.add(m); }
  scene.add(g); return g;
}

// ---------- máy bay vẽ lại: phản lực mũi nhọn và tiêm kích thế chiến mũi nhọn ----------
const tmat = c => new THREE.MeshLambertMaterial({ color: c });
const tmat2 = c => new THREE.MeshLambertMaterial({ color: c, side: THREE.DoubleSide });
const tmatF = c => new THREE.MeshLambertMaterial({ color: c, flatShading: true });
function mesh(g, m, x = 0, y = 0, z = 0) { const o = new THREE.Mesh(g, m); o.position.set(x, y, z); o.castShadow = o.receiveShadow = true; return o; }
function lathe(prof, seg = 20) { const g = new THREE.LatheGeometry(prof.map(([r, y]) => new THREE.Vector2(r, y)), seg); g.rotateX(Math.PI / 2); return g; }
// Cánh / đuôi: hình 2D (x ngang, z dọc thân) ép mỏng.
function slab(pts, t = .12) { const sh = new THREE.Shape(pts.map(([x, z]) => new THREE.Vector2(x, -z))); const g = new THREE.ExtrudeGeometry(sh, { depth: t, bevelEnabled: false }); g.rotateX(-Math.PI / 2); g.translate(0, -t / 2, 0); return g; }
function finGeo(pts, t = .12) { const sh = new THREE.Shape(pts.map(([z, y]) => new THREE.Vector2(z, y))); const g = new THREE.ExtrudeGeometry(sh, { depth: t, bevelEnabled: false }); g.rotateY(-Math.PI / 2); g.translate(t / 2, 0, 0); return g; }
// Dấu hiệu theo nước của phe (thời kỳ thật): chữ thập Đức (không vẽ chữ vạn), sao đỏ Liên Xô, sao trắng Mỹ, vòng tròn Anh / Pháp / Ý…, mặt trời đỏ Nhật; nước khác thì vòng tròn màu phe.
const EMB = {
  de: 'cross', su: 'redstar', vn: 'redstar', us: 'usstar', gb: ['#1f3b7a', '#ffffff', '#b3262f'], au: ['#1f3b7a', '#ffffff', '#b3262f'], ca: ['#1f3b7a', '#ffffff', '#b3262f'], nz: ['#1f3b7a', '#ffffff', '#b3262f'],
  fr: ['#b3262f', '#ffffff', '#1f3b7a'], it: ['#b3262f', '#ffffff', '#2f7a45'], gr: ['#0d5eaf', '#ffffff', '#0d5eaf'], fi: ['#1f4a8c', '#ffffff', '#1f4a8c'], nl: 'orange', pl: 'check', jp: 'sun', cn: 'cnsun', kr: ['#2b4a8c', '#ffffff', '#c8352b'], sv: ['#e0b52e', '#ffffff', '#c8352b'],
};
function emblemTex(col, kind, nation) {
  const cv = document.createElement('canvas'); cv.width = cv.height = 128; const c = cv.getContext('2d'), INK = '#2a2226', e = nation && EMB[nation];
  const disc = (r, f) => { c.beginPath(); c.arc(64, 64, r, 0, 7); c.fillStyle = f; c.fill(); };
  const star = (r, f, ring) => { c.beginPath(); for (let i = 0; i < 10; i++) { const a = -Math.PI / 2 + i * Math.PI / 5, q = i % 2 ? r * .42 : r; c.lineTo(64 + Math.cos(a) * q, 66 + Math.sin(a) * q); } c.closePath(); if (ring) { c.lineWidth = ring; c.strokeStyle = INK; c.stroke(); } c.fillStyle = f; c.fill(); };
  if (kind === 'stripes') { c.fillStyle = '#ffffff'; c.fillRect(0, 0, 128, 128); c.fillStyle = col; for (let i = 0; i < 4; i++) c.fillRect(0, 12 + i * 30, 128, 14); }
  else if (e === 'cross') { const arm = (w, f) => { c.fillStyle = f; c.fillRect(64 - w / 2, 8, w, 112); c.fillRect(8, 64 - w / 2, 112, w); }; arm(44, INK); arm(36, '#ffffff'); arm(18, '#1d1d1f'); }
  else if (e === 'redstar') { star(56, '#ffffff', 0); star(50, '#c8352b', 5); }
  else if (e === 'usstar') { disc(62, INK); disc(58, '#24356b'); star(54, '#ffffff', 0); }
  else if (e === 'sun') { disc(62, '#ffffff'); disc(50, '#c8352b'); }
  else if (e === 'cnsun') { disc(62, '#ffffff'); disc(56, '#1f3b8a'); star(34, '#ffffff', 0); disc(18, '#1f3b8a'); disc(14, '#ffffff'); }
  else if (e === 'orange') { c.beginPath(); c.moveTo(64, 10); c.lineTo(118, 110); c.lineTo(10, 110); c.closePath(); c.fillStyle = INK; c.fill(); c.beginPath(); c.moveTo(64, 22); c.lineTo(106, 102); c.lineTo(22, 102); c.closePath(); c.fillStyle = '#f07c1a'; c.fill(); }
  else if (e === 'check') { c.fillStyle = INK; c.fillRect(10, 10, 108, 108); for (let y = 0; y < 2; y++) for (let x = 0; x < 2; x++) { c.fillStyle = (x + y) % 2 ? '#ffffff' : '#c8352b'; c.fillRect(14 + x * 50, 14 + y * 50, 50, 50); } }
  else if (Array.isArray(e)) { disc(62, INK); disc(58, e[0]); disc(40, e[1]); disc(20, e[2]); }
  else { disc(62, INK); disc(56, '#ffffff'); disc(36, col); }
  const t = new THREE.CanvasTexture(cv); t.colorSpace = THREE.SRGBColorSpace; return t;
}
function decal(tex, w, h, round) { const m = new THREE.Mesh(round ? new THREE.CircleGeometry(w / 2, 28) : new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ map: tex, transparent: true, polygonOffset: true, polygonOffsetFactor: -2 })); m.userData.noInk = true; return m; }
function wheel(x, y, z, r = .3) { const G = new THREE.Group(); const t = mesh(new THREE.CylinderGeometry(r, r, .2, 16), tmat('#2b2a2e'), 0, 0, 0); t.rotation.z = Math.PI / 2; G.add(t); const h = mesh(new THREE.CylinderGeometry(r * .5, r * .5, .22, 12), tmat('#9b9a98')); h.rotation.z = Math.PI / 2; G.add(h); G.position.set(x, y, z); return G; }
function gearLeg(x, z, top, bot) { const G = new THREE.Group(); G.add(mesh(new THREE.CylinderGeometry(.06, .06, top - bot, 8), tmat('#6c6e70'), x, (top + bot) / 2, z)); G.add(wheel(x, bot, z)); return G; }

// Phản lực cánh tam giác: mũi nhọn có cần dò, buồng lái kính xanh, cửa hút khí hai bên, càng và bánh khi đỗ, bom dưới cánh.
export function jet(o = {}) {
  const body = o.col || '#f3f1ec', mark = o.mark || '#3c6fc4', G = new THREE.Group(), mb = tmat(body), dk = tmat('#33363c');
  G.add(mesh(lathe([[0, -3.6], [.42, -3.55], [.5, -2.8], [.6, -1.2], [.62, .6], [.55, 2.2], [.4, 3.2], [.24, 3.9]]), mb));
  G.add(mesh(lathe([[.24, 3.9], [.15, 4.5], [.06, 4.95], [0, 5.1]], 16), dk));
  const probe = mesh(new THREE.CylinderGeometry(.03, .03, 1.3, 6), dk, 0, 0, 5.7); probe.rotation.x = Math.PI / 2; G.add(probe);
  G.add(mesh(lathe([[0, -3.75], [.38, -3.7], [.4, -3.4]]), dk));
  const can = mesh(new THREE.SphereGeometry(.42, 18, 12), new THREE.MeshLambertMaterial({ color: '#2f4f74' }), 0, .42, 2.25); can.scale.set(.85, .8, 2.3); G.add(can);
  for (const s of [-1, 1]) { const ik = mesh(new THREE.CylinderGeometry(.32, .36, 1.5, 14), mb, s * .62, -.02, .9); ik.rotation.x = Math.PI / 2; G.add(ik); const hole = mesh(new THREE.CircleGeometry(.27, 14), dk, s * .62, -.02, 1.66); G.add(hole); }
  const wing = slab([[0, 1.9], [4.1, -2.3], [4.1, -2.85], [0, -3.1]]); const m2 = tmat2(body); G.add(mesh(wing, m2, 0, -.22, 0)); const w2 = wing.clone(); w2.scale(-1, 1, 1); G.add(mesh(w2, m2, 0, -.22, 0));
  G.add(mesh(finGeo([[-3.5, .35], [-1.6, .35], [-3.0, 2.45], [-3.75, 2.45]]), m2));
  const st = emblemTex(mark, 'stripes'); for (const s of [-1, 1]) { const d = decal(st, 1.05, .9); d.position.set(s * .075, 1.3, -2.75); d.rotation.y = s * Math.PI / 2; G.add(d); }
  const rd = emblemTex(mark, 'round', o.nation); for (const s of [-1, 1]) { const d = decal(rd, .95, .95, !EMB[o.nation] || Array.isArray(EMB[o.nation]) || /sun|usstar|cnsun/.test(EMB[o.nation])); d.position.set(s * 2.6, -.15, -1.85); d.rotation.x = -Math.PI / 2; G.add(d); const d2 = decal(rd, .7, .7, true); d2.position.set(s * .56, .05, -1.6); d2.rotation.y = s * Math.PI / 2; G.add(d2); }
  if (o.gear !== false) { G.add(gearLeg(0, 3.0, -.4, -1.35)); G.add(gearLeg(-1.5, -.7, -.3, -1.35)); G.add(gearLeg(1.5, -.7, -.3, -1.35)); }
  if (o.bombs) for (const s of [-1, 1]) { const b = mesh(new THREE.CapsuleGeometry(.2, 1.1, 4, 10), tmat('#6f7d4f'), s * 1.9, -.58, -.4); b.rotation.x = Math.PI / 2; G.add(b); }
  G.userData.lift = o.gear !== false ? 1.65 : 0; return G;
}
// Tiêm kích thế chiến: mũi chóp nhọn có cánh quạt, thân thon, cánh thẳng vuốt đầu, buồng lái giọt nước.
export function fighter(o = {}) {
  const body = o.col || '#6f7d55', belly = o.belly || '#b9c3c4', mark = o.mark || '#c0392b', G = new THREE.Group(), mb = tmat(body), dk = tmat('#33363c');
  G.add(mesh(lathe([[0, -4.0], [.22, -3.8], [.42, -2.4], [.6, -.6], [.66, .8], [.62, 1.9], [.5, 2.5]]), mb));
  G.add(mesh(lathe([[.5, 2.5], [.36, 2.85], [.18, 3.15], [0, 3.35]], 16), tmat('#d9d4c8')));
  const prop = new THREE.Group(); for (let i = 0; i < 3; i++) { const b = mesh(new THREE.BoxGeometry(.16, 1.5, .06), dk, 0, .75, 0); const p = new THREE.Group(); p.add(b); p.rotation.z = i * Math.PI * 2 / 3; prop.add(p); } prop.position.z = 2.95; G.add(prop); G.userData.prop = prop;
  const disc = mesh(new THREE.CircleGeometry(1.55, 28), new THREE.MeshBasicMaterial({ color: '#555', transparent: true, opacity: .16, depthWrite: false }), 0, 0, 2.97); disc.userData.noInk = true; G.add(disc);
  const can = mesh(new THREE.SphereGeometry(.4, 18, 12), new THREE.MeshLambertMaterial({ color: '#3d6488' }), 0, .55, .2); can.scale.set(.8, .85, 2.1); G.add(can);
  const wing = slab([[0, 1.3], [2.6, .65], [4.4, .15], [4.75, -.25], [4.4, -.55], [0, -.95]], .14); const m2 = tmat2(body); G.add(mesh(wing, m2, 0, -.28, .3)); const w2 = wing.clone(); w2.scale(-1, 1, 1); G.add(mesh(w2, m2, 0, -.28, .3));
  const tp = slab([[0, -2.9], [1.6, -3.3], [1.6, -3.7], [0, -3.95]], .1); G.add(mesh(tp, m2, 0, .05, 0)); const tp2 = tp.clone(); tp2.scale(-1, 1, 1); G.add(mesh(tp2, m2, 0, .05, 0));
  G.add(mesh(finGeo([[-4.05, .2], [-2.8, .2], [-3.5, 1.45], [-4.05, 1.45]]), m2));
  const rd = emblemTex(mark, 'round', o.nation); for (const s of [-1, 1]) { const d = decal(rd, .95, .95, !EMB[o.nation] || Array.isArray(EMB[o.nation]) || /sun|usstar|cnsun/.test(EMB[o.nation])); d.position.set(s * 3.1, -.2, -.05); d.rotation.x = -Math.PI / 2; G.add(d); const d2 = decal(rd, .65, .65, true); d2.position.set(s * .5, .05, -2.2); d2.rotation.y = s * Math.PI / 2; G.add(d2); }
  if (o.dive) { const m2b = tmat2(body); for (const sd of [-1, 1]) { const leg = mesh(new THREE.BoxGeometry(.12, 1.0, .5), m2b, sd * 1.25, -.75, .9); G.add(leg); const spat = mesh(new THREE.CapsuleGeometry(.24, .5, 4, 10), m2b, sd * 1.25, -1.25, .9); spat.rotation.x = Math.PI / 2; G.add(spat); }
    for (const sd of [-1, 1]) { const br = mesh(new THREE.BoxGeometry(.06, .5, .9), tmat('#55574f'), sd * 3.2, -.55, .4); G.add(br); } }
  if (o.gear) { G.add(gearLeg(-1.3, .7, -.3, -1.25)); G.add(gearLeg(1.3, .7, -.3, -1.25)); }
  if (o.bombs) { const b = mesh(new THREE.CapsuleGeometry(.24, 1.0, 4, 10), tmat('#3e3f3a'), 0, -.85, .2); b.rotation.x = Math.PI / 2; G.add(b); }
  G.userData.lift = o.gear ? 1.55 : 0; return G;
}

// Nhà chứa máy bay mái vòm, tháp chỉ huy, cột đèn: cho cảnh sân bay.
export function hangar(o = {}) { const G = new THREE.Group(), col = o.col || '#b7b0b2', r = o.r || 6, L = o.L || 14;
  const roof = mesh(new THREE.CylinderGeometry(r, r, L, 24, 1, false, -Math.PI / 2, Math.PI), tmat(col)); roof.rotation.x = Math.PI / 2; roof.rotation.z = Math.PI / 2; roof.rotation.order = 'ZXY'; G.add(roof);
  const end = mesh(new THREE.CircleGeometry(r, 24, 0, Math.PI), tmat(new THREE.Color(col).multiplyScalar(.92)), 0, 0, L / 2); G.add(end);
  const door = mesh(new THREE.PlaneGeometry(r * 1.3, r * .75), tmat('#4b4148'), 0, r * .375, L / 2 + .02); G.add(door); return G; }
export function tower(o = {}) { const G = new THREE.Group(), w = tmat('#e9e2da');
  G.add(mesh(new THREE.CylinderGeometry(1, 1.3, 11, 12), w, 0, 5.5, 0)); G.add(mesh(new THREE.CylinderGeometry(2.1, 1.8, .5, 12), w, 0, 11.2, 0));
  G.add(mesh(new THREE.CylinderGeometry(1.8, 1.8, 1.6, 12), tmat('#45505e'), 0, 12.2, 0)); G.add(mesh(new THREE.CylinderGeometry(2.2, 2.2, .35, 12), tmat('#c44a3c'), 0, 13.1, 0));
  G.add(mesh(new THREE.CylinderGeometry(.06, .06, 2.4, 6), tmat('#555'), 0, 14.4, 0)); return G; }

// Xe tăng vẽ lại: thân vát dốc (mặt trước dài), xích bo tròn, bánh lớn lộ ra, tháp pháo vát cạnh, nòng dài có đầu nòng.
export function tank2(o = {}) {
  const col = o.col || '#5f7d3a', c = new THREE.Color(col), G = new THREE.Group(), mh = tmat2(col), mt = tmat2('#' + c.clone().multiplyScalar(1.08).getHexString()), dk = tmat('#3a3b36');
  const side = new THREE.Shape([[-3.25, .62], [2.55, .62], [3.45, 1.12], [2.25, 1.8], [-2.85, 1.8], [-3.3, 1.25]].map(([z, y]) => new THREE.Vector2(z, y)));
  const hull = new THREE.ExtrudeGeometry(side, { depth: 2.3, bevelEnabled: false }); hull.rotateY(-Math.PI / 2); hull.translate(1.15, 0, 0); G.add(mesh(hull, mh));
  G.add(mesh(new THREE.BoxGeometry(3.25, .1, 6.4), mt, 0, 1.25, .05));
  const tr = new THREE.Shape(); { const L = 3.2, r = .55; tr.moveTo(-L, 0); tr.lineTo(L, 0); tr.absarc(L, r, r, -Math.PI / 2, Math.PI / 2, false); tr.lineTo(-L, 2 * r); tr.absarc(-L, r, r, Math.PI / 2, Math.PI * 1.5, false); }
  for (const s of [-1, 1]) { const g = new THREE.ExtrudeGeometry(tr, { depth: .62, bevelEnabled: false }); g.rotateY(-Math.PI / 2); G.add(mesh(g, dk, s * 1.3 + .31 * (s > 0 ? 1 : 1), .12, 0));
    for (let i = 0; i < 5; i++) { const w = mesh(new THREE.CylinderGeometry(.4, .4, .1, 16), tmat("#7d806f"), s * 1.64, .67, -2.55 + i * 1.27); w.rotation.z = Math.PI / 2; G.add(w); const hub = mesh(new THREE.CylinderGeometry(.16, .16, .12, 10), dk, s * 1.68, .67, -2.55 + i * 1.27); hub.rotation.z = Math.PI / 2; G.add(hub); } }
  // Mắt xích: các khúc nhỏ quanh dải xích (trên, dưới, hai đầu cong) để viền mực vẽ thành từng đốt như phim mẫu.
  { const lk = tmat('#2f302b'), gL = new THREE.BoxGeometry(.66, .09, .26); for (const sx of [-1, 1]) { const x = sx * 1.3; for (let i = 0; i < 22; i++) { const z = -3.2 + i * (6.4 / 21); G.add(mesh(gL, lk, x, .1, z)); G.add(mesh(gL, lk, x, 1.24, z)); }
    for (const e of [1, -1]) for (let k = 1; k < 6; k++) { const a = -Math.PI / 2 + k * Math.PI / 6, m = mesh(gL, lk, x, .67 + Math.sin(a) * .58, e * (3.2 + Math.cos(a) * .58)); m.rotation.x = e * (a + Math.PI / 2) * -1; G.add(m); } } }
  const tur = new THREE.Group(), tg = new THREE.CylinderGeometry(1.0, 1.25, .85, 7); tg.scale(1, 1, 1.25); tur.add(mesh(tg, mt, 0, 2.22, -.35));
  tur.add(mesh(new THREE.CylinderGeometry(.32, .36, .3, 10), mt, .42, 2.78, -.75));
  tur.add(mesh(new THREE.BoxGeometry(.7, .55, .45), mt, 0, 2.2, 1.0));
  const br = mesh(new THREE.CylinderGeometry(.1, .11, 3.3, 10), dk, 0, 2.22, 2.85); br.rotation.x = Math.PI / 2; tur.add(br); const mz = mesh(new THREE.CylinderGeometry(.15, .15, .45, 10), dk, 0, 2.22, 4.45); mz.rotation.x = Math.PI / 2; tur.add(mz);
  if (o.nation && EMB[o.nation]) { const tx = emblemTex(col, 'round', o.nation); for (const sd of [-1, 1]) { const d = decal(tx, .7, .7, false); d.position.set(sd * 1.22, 2.25, -.3); d.rotation.y = sd * Math.PI / 2; tur.add(d); } }
  G.add(tur); G.userData.turret = tur; G.userData.softTone = true; return G;
}

// ---------- bên trong xe (nhìn từ ghế lái): bảng đồng hồ, khe nhìn ra ngoài trôi theo xe chạy, hai tay găng trắng kéo cần lái ----------
function panelTex() {
  const cv = document.createElement('canvas'); cv.width = 1024; cv.height = 512; const c = cv.getContext('2d'), INK = '#2a2420';
  c.fillStyle = '#5d6b45'; c.fillRect(0, 0, 1024, 512); c.lineWidth = 8; c.strokeStyle = INK; c.strokeRect(4, 4, 1016, 504);
  const box = (x, y, w, h) => { c.fillStyle = '#4c5838'; c.fillRect(x, y, w, h); c.lineWidth = 6; c.strokeStyle = INK; c.strokeRect(x, y, w, h); };
  box(40, 150, 430, 300); box(554, 150, 430, 300);
  const gauge = (x, y, r, a) => { c.beginPath(); c.arc(x, y, r, 0, 7); c.fillStyle = '#f4f1e6'; c.fill(); c.lineWidth = 6; c.strokeStyle = INK; c.stroke(); for (let i = 0; i < 9; i++) { const q = Math.PI * (.8 + i * .175); c.beginPath(); c.moveTo(x + Math.cos(q) * r * .75, y + Math.sin(q) * r * .75); c.lineTo(x + Math.cos(q) * r * .9, y + Math.sin(q) * r * .9); c.lineWidth = 3; c.stroke(); } c.beginPath(); c.moveTo(x, y); c.lineTo(x + Math.cos(a) * r * .7, y + Math.sin(a) * r * .7); c.lineWidth = 5; c.strokeStyle = '#c0392b'; c.stroke(); };
  [[110, 240, 46, 4], [220, 240, 46, 3.6], [330, 240, 46, 4.4], [420, 240, 34, 3.9], [140, 360, 34, 4.2], [250, 360, 34, 3.4]].forEach(([x, y, r, a]) => gauge(x, y, r, a));
  for (let i = 0; i < 8; i++) { c.fillStyle = i % 3 ? '#e9e2c9' : '#d9b44a'; c.fillRect(610 + i * 42, 300, 28, 58); c.lineWidth = 4; c.strokeStyle = INK; c.strokeRect(610 + i * 42, 300, 28, 58); }
  for (const [x, col] of [[640, '#e74c3c'], [720, '#2ecc71'], [800, '#2ecc71'], [880, '#e74c3c']]) { c.beginPath(); c.arc(x, 220, 18, 0, 7); c.fillStyle = col; c.fill(); c.lineWidth = 4; c.strokeStyle = INK; c.stroke(); }
  const t = new THREE.CanvasTexture(cv); t.colorSpace = THREE.SRGBColorSpace; return t;
}
function viewTex(snowy) {
  const cv = document.createElement('canvas'); cv.width = 1024; cv.height = 128; const c = cv.getContext('2d');
  const g = c.createLinearGradient(0, 0, 0, 128); g.addColorStop(0, snowy ? '#cfe3f2' : '#9ccbe9'); g.addColorStop(1, '#f2f6fa'); c.fillStyle = g; c.fillRect(0, 0, 1024, 128);
  c.fillStyle = snowy ? '#f4f7fa' : '#a7c07a'; c.fillRect(0, 92, 1024, 36);
  for (let i = 0; i < 26; i++) { const x = i * 40 + (i * 37 % 13), h = 30 + (i * 53 % 25); c.fillStyle = '#2f6a4d'; c.beginPath(); c.moveTo(x, 94); c.lineTo(x + 12, 94 - h); c.lineTo(x + 24, 94); c.fill(); if (snowy) { c.fillStyle = '#fff'; c.beginPath(); c.moveTo(x + 7, 94 - h * .55); c.lineTo(x + 12, 94 - h); c.lineTo(x + 17, 94 - h * .55); c.fill(); } }
  const t = new THREE.CanvasTexture(cv); t.colorSpace = THREE.SRGBColorSpace; t.wrapS = THREE.RepeatWrapping; return t;
}
export function interior(scene, o = {}) {
  const G = new THREE.Group(), wall = tmat2('#d9d1b6'), INK = '#2a2420';
  const room = new THREE.Mesh(new THREE.BoxGeometry(5.2, 3, 4.4), new THREE.MeshLambertMaterial({ color: '#cfc7aa', side: THREE.BackSide })); room.position.set(0, 1.5, -.4); room.receiveShadow = true; G.add(room);
  const panel = new THREE.Mesh(new THREE.PlaneGeometry(4.2, 2.1), new THREE.MeshBasicMaterial({ map: panelTex() })); panel.position.set(0, 1.35, -2.55); G.add(panel);
  const slitFrame = mesh(new THREE.BoxGeometry(2.4, .7, .12), tmat('#4c5838'), 0, 2.6, -2.5); G.add(slitFrame);
  const vt = viewTex(o.snowy !== false); vt.repeat.set(.5, 1); const slit = new THREE.Mesh(new THREE.PlaneGeometry(2.1, .45), new THREE.MeshBasicMaterial({ map: vt })); slit.position.set(0, 2.6, -2.43); slit.userData.noInk = true; G.add(slit);
  for (const [x, y, col, r, h] of [[2.1, 1.6, '#c0392b', .14, .7], [-2.1, 1.3, '#9aa0a4', .16, 1.1], [-1.8, 1.3, '#9aa0a4', .16, 1.1]]) { const m = mesh(new THREE.CylinderGeometry(r, r, h, 14), tmat(col), x, y, -2.3); G.add(m); }
  const levers = [], arms = [];
  for (const s of [-1, 1]) { const lv = new THREE.Group(); lv.add(mesh(new THREE.CylinderGeometry(.04, .04, 1.1, 8), tmat('#2f3133'), 0, .55, 0)); lv.add(mesh(new THREE.SphereGeometry(.09, 10, 8), tmat('#2f3133'), 0, 1.1, 0)); lv.position.set(s * .55, -.15, -1.45); G.add(lv); levers.push(lv);
    const arm = new THREE.Group(), sl = mesh(new THREE.CylinderGeometry(.085, .11, 1.1, 12), tmat(o.sleeve || '#6d7046'), 0, 0, .6); sl.rotation.x = Math.PI / 2; arm.add(sl);
    const W = tmat('#f6f2ec'), gl = new THREE.Group(); const palm = mesh(new THREE.SphereGeometry(.15, 16, 12), W); palm.scale.set(1.15, .9, 1); gl.add(palm);
    for (let f = 0; f < 4; f++) { const fi = mesh(new THREE.CapsuleGeometry(.04, .09, 4, 8), W, -.09 + f * .06, .05, -.12); fi.rotation.x = 1.25; gl.add(fi); }
    const th = mesh(new THREE.CapsuleGeometry(.045, .08, 4, 8), W, -s * .15, .02, -.04); th.rotation.z = s * 1.0; gl.add(th);
    const cuff = mesh(new THREE.CylinderGeometry(.13, .12, .1, 14), W, 0, 0, .16); cuff.rotation.x = Math.PI / 2; gl.add(cuff); arm.add(gl); arm.position.set(s * .55, 1.2, -1.25); G.add(arm); arms.push(arm); }
  G.userData.step = T => { vt.offset.x = (T * .06) % 1; levers.forEach((lv, i) => { const a = Math.sin(T * 1.7 + i * 2.2) * .22; lv.rotation.x = a; const top = new THREE.Vector3(0, 1.1, 0).applyEuler(lv.rotation).add(lv.position); arms[i].position.copy(top); arms[i].lookAt(top.x * 1.5, top.y - 1.6, 1.0); }); };
  const lamp = new THREE.PointLight('#fff1d8', 1.2, 9); lamp.position.set(0, 2.8, 0); G.add(lamp);
  scene.add(G); return G;
}

// Xe tăng bổ dọc thật (như phim mẫu): cắt bỏ nửa thân phía máy quay, thấy vách trong màu kem, sàn, đạn, ghế; kíp ngồi ở nửa còn lại.
// camWorld: chỗ máy quay; trả về far (+1/−1 theo trục x của xe) để đặt người vào nửa còn lại.
export function cutOpen(tank, camWorld) {
  tank.updateMatrixWorld(true);
  const local = tank.worldToLocal(camWorld.clone()), far = local.x > 0 ? -1 : 1;
  const n = new THREE.Vector3(far, 0, 0).transformDirection(tank.matrixWorld), pos = new THREE.Vector3().setFromMatrixPosition(tank.matrixWorld);
  const plane = new THREE.Plane().setFromNormalAndCoplanarPoint(n, pos.clone().addScaledVector(n, -.05));
  if (tank.userData.turret) tank.userData.turret.traverse(o => { if (o.isMesh && o.material && o.material.map) o.visible = false; });   // sao trên tháp: mặt trong nhìn qua chỗ bổ sẽ đè lên người ngồi, nên bỏ
  tank.traverse(o => { if (!o.isMesh || o.userData.noInk) return; o.material = o.material.clone(); o.material.clippingPlanes = [plane]; o.material.side = THREE.DoubleSide;
    const g = o.geometry.parameters; if (g && g.width > 3 && g.height < .2) { o.scale.x = .16; o.position.x = far * 1.42; } });   // tấm chắn bùn: chỉ giữ phần trên xích, không chặn giữa khoang
  const cream = tmat2('#ece3c8'), cream2 = tmat2('#d9cfb1'), dark = tmat('#4a4f3c'), add = (parent, m, x, y, z) => { m.position.set(x, y, z); m.userData.inside = true; m.receiveShadow = true; parent.add(m); return m; };
  const back = add(tank, new THREE.Mesh(new THREE.PlaneGeometry(5.7, 1.1), cream), far * 1.05, 1.22, -.05); back.rotation.y = Math.PI / 2;
  add(tank, new THREE.Mesh(new THREE.BoxGeometry(2.2, .1, 5.9), tmat('#8c8670')), 0, .72, .05);
  const tur = tank.userData.turret; if (tur) { const tw = add(tur, new THREE.Mesh(new THREE.PlaneGeometry(2.1, .72), cream), far * .92, 2.22, -.35); tw.rotation.y = Math.PI / 2; }
  for (let i = 0; i < 7; i++) { const sh = add(tank, new THREE.Mesh(new THREE.CylinderGeometry(.075, .075, .5, 10), tmat('#c9a54a')), far * .85, 1.05, -2.6 + i * .19); sh.rotation.z = Math.PI / 2; }
  const eng = add(tank, new THREE.Mesh(new THREE.BoxGeometry(1.0, .5, .9), tmat('#6e6f63')), far * .45, 1.0, -2.35);
  for (const [z, x] of [[2.0, -.1], [-.1, .35], [-.3, -.35], [-1.55, 0]]) add(tank, new THREE.Mesh(new THREE.BoxGeometry(.55, .12, .55), tmat('#6b4a2c')), far * .35 + x * .3, .86, z);
  // Mặt cắt phần dưới (xích và bụng xe) ở chỗ bổ, để xe vẫn chạm đất, không trông như lơ lửng.
  const skirt = add(tank, new THREE.Mesh(new THREE.BoxGeometry(.08, .62, 6.9), tmat('#3a3b36')), far * .02, .41, 0);
  for (const m of [back, eng]) m.material.clippingPlanes = [];
  return far;
}

// Bạch dương mùa đông: thân trắng có vạch đen, cành trơ, ít lá vàng — trộn với thông cho nền đỡ lặp.
function birchTex() { const cv = document.createElement('canvas'); cv.width = 64; cv.height = 256; const c = cv.getContext('2d'); c.fillStyle = '#f1efe8'; c.fillRect(0, 0, 64, 256); c.fillStyle = '#2a2420';
  let s = 7; const R = () => ((s = (s * 16807) % 2147483647) / 2147483647); for (let i = 0; i < 22; i++) { const y = R() * 256, w = 10 + R() * 26, x = R() * (64 - w); c.fillRect(x, y, w, 2 + R() * 4); }
  const t = new THREE.CanvasTexture(cv); t.colorSpace = THREE.SRGBColorSpace; t.wrapS = t.wrapT = THREE.RepeatWrapping; return t; }
let BIRCH = null;
export function birch(o = {}) { const h = o.h || 7, G = new THREE.Group(); BIRCH ||= new THREE.MeshLambertMaterial({ map: birchTex() });
  const tr = new THREE.Mesh(new THREE.CylinderGeometry(.12, .2, h, 8), BIRCH); tr.position.y = h / 2; tr.castShadow = true; G.add(tr);
  const br = tmat('#5a4a3e'); for (let i = 0; i < 6; i++) { const b = new THREE.Mesh(new THREE.CylinderGeometry(.03, .06, h * .3, 5), br); const a = i * 1.1 + (o.seed || 0); b.position.set(Math.cos(a) * .3, h * (.62 + (i % 3) * .1), Math.sin(a) * .3); b.rotation.set(Math.sin(a) * .45, 0, -Math.cos(a) * .45); G.add(b); }
  { const lf = tmat(o.snow ? '#ebe6de' : (o.leaf || '#d9b44a')), cr = o.snow ? .45 : .9; for (let i = 0; i < (o.snow ? 8 : 5); i++) { const m = new THREE.Mesh(new THREE.IcosahedronGeometry(cr, 0), lf); m.position.set(Math.cos(i * 2.2) * .7, h * .85 + (i % 2) * .5, Math.sin(i * 2.2) * .7); G.add(m); } }
  G.userData.tree = .9; return G; }
// Nhà gỗ (izba) mái dốc phủ tuyết, cửa sổ viền trắng, ống khói — làng / trại tiền tuyến.
function logTex() { const cv = document.createElement('canvas'); cv.width = 256; cv.height = 128; const c = cv.getContext('2d'); c.fillStyle = '#8a5a35'; c.fillRect(0, 0, 256, 128); c.strokeStyle = '#2a2420'; c.lineWidth = 3;
  for (let y = 8; y < 128; y += 14) { c.beginPath(); c.moveTo(0, y); c.lineTo(256, y); c.stroke(); } const t = new THREE.CanvasTexture(cv); t.colorSpace = THREE.SRGBColorSpace; return t; }
let LOG = null;
export function izba(o = {}) { const G = new THREE.Group(), w = o.w || 6, d = o.d || 5, h = 2.8; LOG ||= new THREE.MeshLambertMaterial({ map: logTex() });
  const body = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), LOG); body.position.y = h / 2; body.castShadow = body.receiveShadow = true; G.add(body);
  const roofSh = new THREE.Shape([[-w / 2 - .4, 0], [w / 2 + .4, 0], [0, 2.2]].map(([x, y]) => new THREE.Vector2(x, y))), rg = new THREE.ExtrudeGeometry(roofSh, { depth: d + .6, bevelEnabled: false }); rg.translate(0, h, -d / 2 - .3);
  G.add(mesh(rg, tmat(o.snow ? '#f4f7fb' : '#6b5b4a')));
  for (const sx of [-1, 1]) { const f = mesh(new THREE.BoxGeometry(1.1, 1, .08), tmat('#f1ece0'), sx * w * .25, 1.5, d / 2 + .02); G.add(f); G.add(mesh(new THREE.BoxGeometry(.85, .75, .1), tmat('#3d5a73'), sx * w * .25, 1.5, d / 2 + .04)); }
  G.add(mesh(new THREE.BoxGeometry(.6, 1.4, .6), tmat('#7a6a5e'), w * .25, h + 1.6, -.6)); return G; }

// Ju 87 «Stuka» (máy bay ném bom bổ nhào Đức): cánh gãy kiểu chim mòng ngược, càng cố định có ốp «quần», buồng lái kính dài nhiều khung,
// két nước dưới mũi, phanh bổ nhào dưới cánh ngoài, đuôi ngang có thanh chống. Màu RLM xanh đậm trên, xanh nhạt dưới.
// Tàu lượn chở quân (Horsa / Waco thời Thế chiến 2): thân dài, cánh cao thẳng, KHÔNG động cơ, KHÔNG cánh quạt; sọc đen trắng như đêm D-Day.
export function glider(o = {}) {
  const col = o.col || '#4f5a3c', G = new THREE.Group(), mb = tmat(col), m2 = tmat2(col), dk = tmat('#2f322c'), wt = tmat2('#ece8df'), bk = tmat2('#1f2020');
  const fu = lathe([[0, -5.2], [.25, -4.9], [.55, -3.4], [.8, -1.2], [.86, 1.2], [.82, 2.6], [.62, 3.5], [.3, 4.0], [0, 4.1]]); fu.scale(1, 1.12, 1); G.add(mesh(fu, mb));
  const gl = new THREE.MeshLambertMaterial({ color: '#8fb4cf' }); G.add(mesh(new THREE.BoxGeometry(.9, .5, .9), gl, 0, .45, 3.45));   // mũi kính
  for (let i = 0; i < 3; i++) G.add(mesh(new THREE.BoxGeometry(.95, .55, .05), dk, 0, .45, 3.05 + i * .4));
  const wing = slab([[0, 1.0], [6.0, .55], [6.3, .2], [6.3, -.35], [0, -.85]], .16);
  for (const sd of [-1, 1]) { const g = sd > 0 ? wing : wing.clone().scale(-1, 1, 1); G.add(mesh(g, m2, 0, .95, .8));
    for (let k = 0; k < 5; k++) G.add(mesh(new THREE.BoxGeometry(.32, .03, 1.6), k % 2 ? bk : wt, sd * (1.4 + k * .32), 1.04, .85));   // sọc nhận diện D-Day
    const strut = mesh(new THREE.BoxGeometry(.06, 1.2, .06), dk, sd * 1.4, .25, .9); strut.rotation.z = sd * .55; G.add(strut); }
  for (let k = 0; k < 5; k++) G.add(mesh(new THREE.CylinderGeometry(.9, .9, .3, 16, 1, true), k % 2 ? bk : wt, 0, 0, -2.6 - k * .3)).rotation.x = 0;
  const tp = slab([[0, -4.2], [2.2, -4.4], [2.3, -4.9], [0, -5.1]], .1); G.add(mesh(tp, m2, 0, .35, 0)); const tp2 = tp.clone(); tp2.scale(-1, 1, 1); G.add(mesh(tp2, m2, 0, .35, 0));
  G.add(mesh(finGeo([[-5.2, .3], [-4.0, .5], [-4.5, 2.1], [-5.3, 2.2]]), m2));
  if (o.nation) { const ct = emblemTex('#111', 'round', o.nation); for (const sd of [-1, 1]) { const d = decal(ct, .9, .9, false); d.position.set(sd * .87, .15, -.9); d.rotation.y = sd * Math.PI / 2; G.add(d); } }
  G.userData.softTone = true; G.userData.lift = 0; G.userData.glider = true; return G;
}
export function ju87(o = {}) {
  const top = o.col || '#56603f', top2 = '#4a5437', G = new THREE.Group(), mb = tmat(top), m2 = tmat2(top), dk = tmat('#2f322c'), under = tmat2('#a7b7c2');
  const fu = lathe([[0, -4.7], [.18, -4.5], [.34, -3.2], [.52, -1.4], [.62, .2], [.64, 1.6], [.6, 2.4], [.52, 2.9]]); fu.scale(1, 1.18, 1); G.add(mesh(fu, mb));
  G.add(mesh(lathe([[.52, 2.9], [.4, 3.15], [.22, 3.38], [0, 3.5]], 16), tmat('#3b3f36')));
  G.add(mesh(new THREE.BoxGeometry(.62, .42, 1.1), tmat(top2), 0, -.62, 2.35));   // két nước dưới mũi
  const prop = new THREE.Group(); for (let i = 0; i < 3; i++) { const b = mesh(new THREE.BoxGeometry(.17, 1.6, .06), dk, 0, .8, 0); const p = new THREE.Group(); p.add(b); p.rotation.z = i * Math.PI * 2 / 3; prop.add(p); } prop.position.z = 3.25; G.add(prop); G.userData.prop = prop;
  const disc = mesh(new THREE.CircleGeometry(1.65, 28), new THREE.MeshBasicMaterial({ color: '#555', transparent: true, opacity: .16, depthWrite: false }), 0, 0, 3.27); disc.userData.noInk = true; G.add(disc);
  const gl = new THREE.MeshLambertMaterial({ color: '#8fb4cf' }); G.add(mesh(new THREE.BoxGeometry(.56, .5, 2.7), gl, 0, .74, -.15));   // buồng lái kính dài
  for (let i = 0; i < 6; i++) G.add(mesh(new THREE.BoxGeometry(.6, .54, .05), dk, 0, .75, -1.45 + i * .52));
  const inner = slab([[0, 1.15], [2.1, 1.05], [2.1, -1.0], [0, -1.15]], .16), outer = slab([[0, 1.05], [4.3, .6], [4.85, .2], [4.9, -.25], [4.5, -.55], [0, -1.0]], .14);
  const A = .34, B = .15, rx = .42, ry = -.42, bx = rx + 2.1 * Math.cos(A), by = ry - 2.1 * Math.sin(A);
  for (const sd of [-1, 1]) {
    const gi = sd > 0 ? inner : inner.clone().scale(-1, 1, 1), go = sd > 0 ? outer : outer.clone().scale(-1, 1, 1);
    const wi = mesh(gi, m2, sd * rx, ry, .25); wi.rotation.z = -sd * A; G.add(wi);
    const wo = mesh(go, m2, sd * bx, by, .25); wo.rotation.z = sd * B; G.add(wo);
    // càng cố định ốp «quần» ở chỗ gãy cánh
    const leg = mesh(new THREE.BoxGeometry(.3, 1.05, .62), m2, sd * bx, by - .55, .55); G.add(leg);
    const spat = mesh(new THREE.CapsuleGeometry(.27, .62, 4, 10), m2, sd * bx, by - 1.12, .55); spat.rotation.x = Math.PI / 2; G.add(spat);
    { const wh = mesh(new THREE.CylinderGeometry(.2, .2, .12, 12), dk, sd * bx, by - 1.3, .55); wh.rotation.z = Math.PI / 2; G.add(wh); }
    // phanh bổ nhào (thanh dưới cánh ngoài)
    const br = mesh(new THREE.BoxGeometry(1.6, .06, .14), dk, sd * (bx + 1.4 * Math.cos(B)), by + 1.4 * Math.sin(B) - .28, .15); br.rotation.z = sd * B; G.add(br);
    // dấu chữ thập trên cánh ngoài và hai bên thân
    const ct = emblemTex('#111', 'round', 'de'), d = decal(ct, 1.05, 1.05, false); d.position.set(sd * (bx + 2.9 * Math.cos(B)), by + 2.9 * Math.sin(B) + .09, -.1); d.rotation.x = -Math.PI / 2; d.rotation.y = 0; G.add(d);
    const d2 = decal(ct, .8, .8, false); d2.position.set(sd * .63, .1, -2.0); d2.rotation.y = sd * Math.PI / 2; G.add(d2);
  }
  const tp = slab([[0, -3.5], [2.0, -3.75], [2.1, -4.2], [0, -4.4]], .1); G.add(mesh(tp, m2, 0, .25, 0)); const tp2 = tp.clone(); tp2.scale(-1, 1, 1); G.add(mesh(tp2, m2, 0, .25, 0));
  for (const sd of [-1, 1]) { const st = mesh(new THREE.BoxGeometry(.05, .75, .05), dk, sd * 1.1, -.1, -3.9); st.rotation.z = sd * .5; G.add(st); }
  G.add(mesh(finGeo([[-4.7, .3], [-3.4, .45], [-3.9, 1.75], [-4.65, 1.8]]), m2));
  G.add(mesh(lathe([[0, -1.6], [.25, -1.3], [.27, .5], [.15, .9], [0, 1.0]], 12), tmat('#3e3f3a'), 0, -1.05, .4));   // bom dưới bụng
  G.userData.softTone = true; G.userData.lift = 0; return G;
}
