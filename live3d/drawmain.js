import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { makePost } from './post.js';
import { makeDraw } from './draw_api.js';
import { fixWorldMats } from './battle.js';
import { Story } from './story.js';

const Q = new URLSearchParams(location.search), W = +Q.get('w') || innerWidth, H = +Q.get('h') || innerHeight, LIVE = !!Q.get('play');
const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true }); renderer.setSize(W, H); renderer.setPixelRatio(1);
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFShadowMap; renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1; renderer.outputColorSpace = THREE.SRGBColorSpace;
document.body.appendChild(renderer.domElement);
const scene = new THREE.Scene(), cam = new THREE.PerspectiveCamera(38, W / H, .05, 800), root = new THREE.Group(); scene.add(root);
const { comp, grade, bokeh } = makePost(renderer, scene, cam, W, H);
const hud = document.getElementById('hud'), say = s => { if (hud) hud.textContent = s; window.live3d && window.live3d.log(s); };

const D = await makeDraw({ scene, renderer, cam, root, base: './' }); D.W = W; D.H = H;
const world = await new GLTFLoader().parseAsync(await (await fetch('./assets/world.glb')).arrayBuffer(), './');
try { const w2 = await new GLTFLoader().parseAsync(await (await fetch('./assets/world2.glb')).arrayBuffer(), './'); for (const c of [...w2.scene.children]) world.scene.add(c); } catch (e) { }
D._setWorld(world); D._fixMats = fixWorldMats;

let story = null, orbit = null, userT = 0;
async function loadScript(url) {
  const mod = await import(url + (url.includes('?') ? '&' : '?') + 'v=' + Date.now());
  await mod.default(D);
  await D.ready();
  if (D.persons.length) {
    const POSES = await (await fetch('./poses_web.json')).json(), kits = await (await fetch('./kits.json')).json();
    const gltf = await new GLTFLoader().parseAsync(await (await fetch('./assets/h01.glb')).arrayBuffer(), './');
    const gear = await new GLTFLoader().parseAsync(await (await fetch('./assets/gear.glb')).arrayBuffer(), './'), guns = await new GLTFLoader().parseAsync(await (await fetch('./assets/guns.glb')).arrayBuffer(), './');
    const used = [...new Set(D.persons.map(p => p.side))], sides = used.map(id => ({ id, ...D.nations[id] })); if (sides.length < 2) sides.push({ id: '_x', ...D.nations.de });
    const tl = { W, H, fps: 30, total: D.duration, era: D.era || 'ww2', weather: '', sides, scenes: [{ place: 'void', noenv: true, tod: 'day', t0: 0, t1: D.duration, war: null, actors: D.persons, shotPlan: [{ p: 0, type: 'wide', focus: null }], fx: false }] };
    const keep = [...scene.children];
    story = new Story({ scene, renderer, cam, gltf, POSES, gear, guns, kits, world, hdri: () => null, mtex: () => ({}), groundTex: () => null });
    story.load(tl); story.startScene(0);
    for (const o of keep) if (!scene.children.includes(o)) scene.add(o);
    // đổ bóng cho người
    story.actors.forEach(a => a.root && a.root.traverse(q => { if (q.isMesh) { q.castShadow = true; q.receiveShadow = true; } }));
  }
}
function applyCam(t) {
  const c = D.camState.fn ? D.camState.fn(t) : { pos: new THREE.Vector3(0, 2.2, 8), look: new THREE.Vector3(0, 1, 0), fov: 38 };
  cam.position.copy(c.pos); cam.lookAt(c.look); if (cam.fov !== c.fov) { cam.fov = c.fov; cam.updateProjectionMatrix(); }
  bokeh.uniforms.focus.value = c.pos.distanceTo(c.look); return c;
}
let T = 0;
function frame(t, dt) {
  T = t;
  if (story) { const p = cam.position.clone(), q = cam.quaternion.clone(); story.step(dt); cam.position.copy(p); cam.quaternion.copy(q); }
  for (const f of D.anims) f(t, dt);
  if (!orbit) applyCam(t);
  grade.uniforms.uT.value = t % 7; comp.render();
}
window.__drawStill = t => { let c = 0; const dt = 1 / 30; if (story) while (c + dt <= t + 1e-6) { frame(c, dt); c += dt; } for (const f of D.anims) f(t, 0); frame(t, 0); return renderer.domElement.toDataURL('image/png').split(',')[1]; };
window.__drawRun = async (fps, secs) => { const n = Math.round(secs * fps); for (let i = 0; i < n; i++) { frame(i / fps, 1 / fps); await window.live3d.frame(i + 1, renderer.domElement.toDataURL('image/jpeg', .93).split(',')[1]); } };
window.__cap = () => renderer.domElement.toDataURL('image/png').split(',')[1];

const url = Q.get('s'); if (url) { try { await loadScript(url); say('đã vẽ xong'); } catch (e) { console.error('Lỗi script vẽ:', e && e.stack || e); say('Lỗi: ' + e.message); } }
window.__drawReady = true;

if (LIVE) {
  orbit = new OrbitControls(cam, renderer.domElement); const c0 = applyCam(0); orbit.target.copy(c0.look); orbit.enableDamping = true; orbit.update();
  let last = performance.now(), fr = 0, acc = 0, playing = true, t = 0, userDrag = false;
  orbit.addEventListener('start', () => userDrag = true);
  window.__toggle = () => playing = !playing; window.__snap = () => renderer.domElement.toDataURL('image/png');
  addEventListener('keydown', e => { if (e.code === 'Space') playing = !playing; if (e.key === 'r') t = 0; if (e.key === 'o') orbit = orbit ? null : orbit; });
  const loop = now => { const dt = Math.min(.1, (now - last) / 1000); last = now; if (playing) t += dt; if (t > D.duration) t = 0; orbit.update(); frame(t, playing ? dt : 0); fr++; acc += dt; if (acc > .5) { hud.textContent = Math.round(fr / acc) + ' khung/giây   Cách dùng: chuột trái xoay, lăn chuột phóng to, Space dừng/chạy, R về đầu'; fr = 0; acc = 0; } requestAnimationFrame(loop); };
  requestAnimationFrame(loop);
}
