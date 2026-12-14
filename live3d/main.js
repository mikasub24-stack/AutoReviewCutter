import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import GLB from './glb_data.js';
import { buildEnv } from './env.js';
import * as SkeletonUtils from 'three/addons/utils/SkeletonUtils.js';

const Q = new URLSearchParams(location.search);
const W = +Q.get('w') || innerWidth, H = +Q.get('h') || innerHeight;
const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
renderer.setSize(W, H); renderer.setPixelRatio(1);
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.05;
renderer.outputColorSpace = THREE.SRGBColorSpace;
document.body.appendChild(renderer.domElement);
const scene = new THREE.Scene();
const cam = new THREE.PerspectiveCamera(38, W / H, .05, 200);

function noiseTex(base, var_, size = 256, repeat = 12) {
  const c = document.createElement('canvas'); c.width = c.height = size; const x = c.getContext('2d');
  x.fillStyle = base; x.fillRect(0, 0, size, size);
  for (let i = 0; i < size * size / 6; i++) { const v = (Math.random() - .5) * var_; x.fillStyle = `rgba(${v > 0 ? 255 : 0},${v > 0 ? 255 : 0},${v > 0 ? 255 : 0},${Math.abs(v) / 255})`; x.fillRect(Math.random() * size, Math.random() * size, 2, 2); }
  const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(repeat, repeat); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4; return t;
}
function bricks(rep) {
  const c = document.createElement('canvas'); c.width = c.height = 512; const x = c.getContext('2d');
  x.fillStyle = '#6f6b66'; x.fillRect(0, 0, 512, 512);
  for (let r = 0; r < 16; r++) for (let k = 0; k < 8; k++) { const o = (r % 2) * 32; const g = 90 + Math.random() * 40 | 0; x.fillStyle = `rgb(${g + 8},${g + 3},${g - 4})`; x.fillRect(k * 64 + o + 2, r * 32 + 2, 60, 28); }
  const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(rep, rep / 2); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4; return t;
}
// đất, tường thành, cổng, đuốc
const ENV = buildEnv(scene, renderer, { tod: Q.get('tod') || 'day', weather: Q.get('weather') || '', terrain: Q.get('terrain') || 'plain', river: Q.get('river') === '1' });
const FORT = (Q.get('place') || 'fortress') === 'fortress';
const wall = new THREE.Mesh(new THREE.BoxGeometry(34, 9, 2.2), new THREE.MeshStandardMaterial({ map: bricks(10), roughness: .95 }));
wall.position.set(0, 4.5, -9); wall.castShadow = wall.receiveShadow = true; if (FORT) scene.add(wall);
for (const sx of [-12, 12]) { const t = new THREE.Mesh(new THREE.CylinderGeometry(2.4, 2.6, 12, 18), new THREE.MeshStandardMaterial({ map: bricks(6), roughness: .95 })); t.position.set(sx, 6, -9); t.castShadow = true; if (FORT) scene.add(t); }
const gate = new THREE.Mesh(new THREE.BoxGeometry(4.2, 5.4, .5), new THREE.MeshStandardMaterial({ color: 0x2c2118, roughness: .8 })); gate.position.set(0, 2.7, -7.8); if (FORT) scene.add(gate);
const torches = [];
for (const sx of [-4.2, 4.2]) {
  const pole = new THREE.Mesh(new THREE.CylinderGeometry(.05, .06, 2.6, 8), new THREE.MeshStandardMaterial({ color: 0x5a4125 })); pole.position.set(sx, 1.3, -7); scene.add(pole);
  const fl = new THREE.Mesh(new THREE.SphereGeometry(.16, 10, 10), new THREE.MeshBasicMaterial({ color: 0xffb04a })); fl.position.set(sx, 2.75, -7); scene.add(fl);
  const L = new THREE.PointLight(0xff9a40, (Q.get('tod') === 'night' ? 40 : 14), 14, 1.5); L.position.set(sx, 2.8, -6.8); scene.add(L); torches.push([L, fl]);
}
// người MakeHuman + mocap đã bake
const _bin = Uint8Array.from(atob(GLB), c => c.charCodeAt(0));
const gltf = await new GLTFLoader().parseAsync(_bin.buffer, './');
const clips = Object.fromEntries(gltf.animations.map(a => [a.name, a]));
const mixers = [], hum = [];
function spawn({ x, z, ry = 0, clip, skin = '#c58d6c', suit, pants = '#4a4638', helmet = null, hair = true, gear = [], t0 = 0, speed = 1, path = null, scale = 1 }) {
  const m = SkeletonUtils.clone(gltf.scene); m.position.set(x, 0, z); m.rotation.y = ry; m.scale.setScalar(scale);
  m.traverse(o => {
    if (!o.isMesh) return; o.castShadow = true; o.receiveShadow = false; o.frustumCulled = false;
    const n = o.name.toLowerCase();
    if (Q.get('hide') && new RegExp(Q.get('hide')).test(n)) { o.visible = false; return; }
    const fix = mt => { mt = mt.clone(); mt.transparent = false; mt.depthWrite = true; mt.side = THREE.FrontSide; mt.alphaTest = 0; mt.metalness = 0; mt.roughness = Math.max(mt.roughness, .6);
      if (/eyebrow|eyelash|short02/.test(n)) { mt.alphaTest = .5; mt.side = THREE.DoubleSide; }
      if (/human\.(body|ears|lips|nipple|fingernails|toenails)/i.test(mt.name) && o.name === 'base') { mt.color = new THREE.Color(skin); }
      return mt; };
    o.material = Array.isArray(o.material) ? o.material.map(fix) : fix(o.material);
    if (/helmet|casco/.test(n)) o.visible = !!helmet && n.includes(helmet); 
    if (n.includes('short02')) o.visible = hair && !helmet;
    if (n.includes('casualsuit')) { o.material.map = null; o.material.roughness = .92; const cT = new THREE.Color(suit), cP = new THREE.Color(pants);
      o.material.onBeforeCompile = sh => { sh.uniforms.cT = { value: cT }; sh.uniforms.cP = { value: cP };
        sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nvarying float vRY;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvRY = position.y;');
        sh.fragmentShader = sh.fragmentShader.replace('#include <common>', '#include <common>\nvarying float vRY; uniform vec3 cT; uniform vec3 cP;').replace('#include <color_fragment>', '#include <color_fragment>\ndiffuseColor.rgb = mix(cP, cT, smoothstep(.90, .95, vRY)) * (.75 + .25 * diffuseColor.r);'); };
      o.material.needsUpdate = true; }
  });
  const B = n => m.getObjectByName('mixamorig' + n);
  const mat = (c, r = .6, mt = 0) => new THREE.MeshStandardMaterial({ color: c, roughness: r, metalness: mt });
  const put = (bone, obj, p, r = [0, 0, 0]) => { obj.position.set(...p); obj.rotation.set(...r); obj.traverse(q => { if (q.isMesh) q.castShadow = true; }); B(bone).add(obj); };
  m.updateMatrixWorld(true);
  const inv = new THREE.Matrix4().copy(m.matrixWorld).invert();
  // đặt đồ theo tọa độ nhân vật ở tư thế T gốc (mặt hướng +Z, đầu +Y), rồi gắn vào xương: không phải đoán trục của xương
  const putW = (bone, obj, p, r = [0, 0, 0]) => { const bm = new THREE.Matrix4().multiplyMatrices(inv, B(bone).matrixWorld); const want = new THREE.Matrix4().compose(new THREE.Vector3(...p), new THREE.Quaternion().setFromEuler(new THREE.Euler(...r)), new THREE.Vector3(1, 1, 1));
    const loc = new THREE.Matrix4().multiplyMatrices(bm.clone().invert(), want); loc.decompose(obj.position, obj.quaternion, obj.scale); obj.traverse(q => { if (q.isMesh) q.castShadow = true; }); B(bone).add(obj); };
  const wpos = bone => new THREE.Vector3().setFromMatrixPosition(new THREE.Matrix4().multiplyMatrices(inv, B(bone).matrixWorld));
  const WR = [[0, 0, 0], [Math.PI / 2, 0, 0], [0, 0, Math.PI / 2], [0, Math.PI / 2, 0]][+(Q.get('wr') || 1)];
  for (const g of gear) {
    if (g === 'spear') { const o = new THREE.Group(); const sh = new THREE.Mesh(new THREE.CylinderGeometry(.018, .022, 2.3, 8), mat(0x6b4a2a, .8)); const tip = new THREE.Mesh(new THREE.ConeGeometry(.045, .26, 8), mat(0xb9bfc4, .35, .9)); tip.position.y = 1.28; o.add(sh, tip); sh.position.y = .35; const p = wpos('RightHand'); putW('RightHand', o, [p.x, p.y, p.z], WR); }
    if (g === 'shield') { const o = new THREE.Group(); const d = new THREE.Mesh(new THREE.CylinderGeometry(.34, .34, .035, 28), mat(0xb03a2e, .6)); d.rotation.x = Math.PI / 2; const rim = new THREE.Mesh(new THREE.TorusGeometry(.34, .02, 8, 28), mat(0xc9a04a, .4, .8)); const bs = new THREE.Mesh(new THREE.SphereGeometry(.07, 12, 8), mat(0xc9a04a, .4, .8)); bs.position.z = .03; o.add(d, rim, bs); const p = wpos('LeftForeArm'); const q = wpos('LeftHand'); putW('LeftForeArm', o, [(p.x + q.x) / 2, (p.y + q.y) / 2, p.z + .09]); }
    if (g === 'rifle') { const o = new THREE.Group(); const b = new THREE.Mesh(new THREE.BoxGeometry(.045, .09, .85), mat(0x5a3d22, .7)); const br = new THREE.Mesh(new THREE.CylinderGeometry(.011, .011, .45, 8), mat(0x2b2b2b, .4, .9)); br.rotation.x = Math.PI / 2; br.position.z = .62; o.add(b, br); o.position.z = -.2; const w = new THREE.Group(); w.add(o); const p = wpos('RightHand'); putW('RightHand', w, [p.x, p.y, p.z], WR); }
    if (g === 'pack') { const o = new THREE.Mesh(new THREE.BoxGeometry(.34, .40, .15), mat(0x4b4a32, .9)); putW('Spine2', o, [0, 1.16, -.15]); }
    if (g === 'belt') { const o = new THREE.Mesh(new THREE.TorusGeometry(.165, .022, 8, 24), mat(0x3a2a1a, .6)); const bk = new THREE.Mesh(new THREE.BoxGeometry(.06, .05, .02), mat(0xc9a04a, .4, .8)); bk.position.set(0, 0, .17); const g2 = new THREE.Group(); o.rotation.x = Math.PI / 2; g2.add(o, bk); putW('Hips', g2, [0, 1.0, .0]); }
    if (g === 'cape') { const o = new THREE.Mesh(new THREE.PlaneGeometry(.5, .95), new THREE.MeshStandardMaterial({ color: 0x2f5f9a, roughness: .9, side: THREE.DoubleSide })); putW('Spine2', o, [0, .88, -.17]); }
  }
  const mx = new THREE.AnimationMixer(m); const a = mx.clipAction(clips[clip]); a.time = t0; a.timeScale = speed; a.play();
  scene.add(m); mixers.push(mx); hum.push({ m, path }); return m;
}
spawn({ x: -1.9, z: 0.4, ry: .5, clip: 'rifle_idle', suit: '#8f3a30', helmet: 'corinthian', gear: ['spear', 'shield', 'belt'] });
spawn({ x: 2.2, z: -.6, ry: -.5, clip: 'rifle_idle', suit: '#8f3a30', helmet: 'casco', t0: .6, gear: ['spear', 'shield', 'belt', 'cape'] });
spawn({ x: .2, z: 2.6, ry: 3.1, clip: 'crouch_aim', suit: '#8f3a30', helmet: 'corinthian', gear: ['rifle', 'belt', 'pack'] });
spawn({ x: -5, z: 3, ry: .9, clip: 'walk_rifle', suit: '#6b6a44', pants: '#55543a', helmet: 'm1', gear: ['rifle', 'pack', 'belt'], path: { dx: 1.2, dz: -.5, len: 5 } });
spawn({ x: 5, z: 6, ry: -2.4, clip: 'run', suit: '#8f3a30', helmet: 'casco', gear: ['spear', 'belt'], path: { dx: -2.4, dz: -1.1, len: 9 } });
spawn({ x: 1.0, z: -2.6, ry: 3.4, clip: 'rifle_idle', suit: '#4f7f9e', hair: true, scale: .72, t0: 1.1 });   // trẻ nhỏ
spawn({ x: -3.4, z: -1.6, ry: .3, clip: 'rifle_idle', suit: '#7a7a80', hair: true, t0: 1.7 });             // người dân

const hud = document.getElementById('hud');
const clock = new THREE.Clock(); let T = 0, frames = 0, acc = 0, shown = '';
const fixed = Q.get('t') !== null ? +Q.get('t') : null;
function frame(dt) {
  T += dt; for (const mx of mixers) mx.update(dt);
  for (const h of hum) if (h.path) { const k = (T * .5) % 1; h.m.position.x = h.m.userData.x0 ??= h.m.position.x; h.m.userData.z0 ??= h.m.position.z; h.m.position.x = h.m.userData.x0 + h.path.dx * ((T * .8) % h.path.len); h.m.position.z = h.m.userData.z0 + h.path.dz * ((T * .8) % h.path.len); }
  for (const [L, fl] of torches) { const f = .85 + .15 * Math.sin(T * 17 + L.position.x) * Math.sin(T * 7.3); L.intensity = (Q.get('tod') === 'night' ? 40 : 14) * f; fl.scale.setScalar(f); }
  if (Q.get('close') !== null) { const h = hum[+Q.get('close')].m; cam.position.set(h.position.x + 1.5, 1.5, h.position.z + 2.4); cam.lookAt(h.position.x, 1.1, h.position.z); }
  else { const a = -.35 + Math.sin(T * .18) * .5; cam.position.set(Math.sin(a) * 9, 1.7, Math.cos(a) * 9); cam.lookAt(0, 1.1, 0); }
  ENV.update(dt, T, cam);
  renderer.render(scene, cam);
}
window.__ready = true; window.__frame = frame; window.__cap = () => renderer.domElement.toDataURL('image/jpeg', .92).split(',')[1];
if (fixed !== null) { for (let i = 0; i < Math.round(fixed * 30); i++) { T += 1 / 30; for (const mx of mixers) mx.update(1 / 30); } frame(0); window.__done = true; }
else renderer.setAnimationLoop(() => {
  const dt = Math.min(.1, clock.getDelta()); frame(dt); frames++; acc += dt;
  if (acc >= 1) { shown = `${(frames / acc).toFixed(1)} khung/giây · ${W}×${H} · ${renderer.info.render.triangles} tam giác`; frames = 0; acc = 0; hud.textContent = shown; window.__fps = shown; }
});
