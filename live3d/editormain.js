import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { Story } from './story.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { BokehPass } from 'three/addons/postprocessing/BokehPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { ShaderPass } from 'three/addons/postprocessing/ShaderPass.js';
import { RGBELoader } from 'three/addons/loaders/RGBELoader.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
const Q = new URLSearchParams(location.search), VIEW = document.getElementById('view'); let W = VIEW.clientWidth, H = VIEW.clientHeight;
const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true }); renderer.setSize(W, H); renderer.setPixelRatio(1);
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFShadowMap; renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1; renderer.outputColorSpace = THREE.SRGBColorSpace;
VIEW.appendChild(renderer.domElement);
const scene = new THREE.Scene(), cam = new THREE.PerspectiveCamera(38, W / H, .05, 600);
async function glb() { try { const r = await fetch('./assets/h01.glb'); if (r.ok) return await new GLTFLoader().parseAsync(await r.arrayBuffer(), './'); } catch (e) { } const m = await import('./glb_data.js'); const b = Uint8Array.from(atob(m.default), c => c.charCodeAt(0)); return new GLTFLoader().parseAsync(b.buffer, './'); }
const gltf = await glb(); const POSES = await (await fetch('./poses_web.json')).json();
const tl = JSON.parse(localStorage.getItem('muse3d_scene') || 'null') || await (await fetch('./editor_default.json')).json();
const gear = await new GLTFLoader().parseAsync(await (await fetch('./assets/gear.glb')).arrayBuffer(), './'), guns = await new GLTFLoader().parseAsync(await (await fetch('./assets/guns.glb')).arrayBuffer(), './'), kits = await (await fetch('./kits.json')).json(), world = await new GLTFLoader().parseAsync(await (await fetch('./assets/world.glb')).arrayBuffer(), './'); { const w2 = await new GLTFLoader().parseAsync(await (await fetch('./assets/world2.glb')).arrayBuffer(), './'); for (const c of [...w2.scene.children]) world.scene.add(c); }
const HD = { morning: 'kloofendal_misty_morning_puresky', day: 'kloofendal_48d_partly_cloudy_puresky', evening: 'belfast_sunset_puresky', night: 'moonlit_golf', overcast: 'kloofendal_overcast_puresky', rain: 'kloofendal_overcast_puresky' };
console.log('stage gltf ok'); const hmeta = await (await fetch('./assets/env/hdri/hdri.json')).json(), hcache = {}; const rl = new RGBELoader();
for (const n of new Set(Object.values(HD))) hcache[n] = { tex: await rl.loadAsync(`./assets/env/hdri/${n}.hdr`), meta: hmeta[n] };
console.log('stage hdri ok'); const tcache = {}, tl_ = new THREE.TextureLoader(); const GRD = { battlefield: 'brown_mud_02', trench: 'mud_forest', ruins: 'dry_ground_01', fortress: 'dry_ground_01', warcamp: 'forest_ground_04', jungle: 'forest_ground_04', hamlet: 'leafy_grass', mountain: 'forest_ground_04', river: 'leafy_grass', desert: 'coast_sand_01', landing: 'coast_sand_01', snow: 'dry_ground_01', airfield: 'leafy_grass' };
for (const n of new Set([...Object.values(GRD), 'forest_ground_04', 'broken_brick_wall', 'castle_brick_broken_06', 'stone_wall_03', 'rock_boulder_cracked'])) { const L = f => tl_.loadAsync(`./assets/env/textures/${n}/${n}_${f}.jpg`); const [d, nr, rg] = await Promise.all([L('diff'), L('nor'), L('rough')]); d.colorSpace = THREE.SRGBColorSpace; tcache[n] = { diff: d, nor: nr, rough: rg }; }
console.log('stage tex ok'); const story = new Story({ scene, renderer, cam, gltf, POSES, gear, guns, kits, world, mtexF: 1, hdri: (tod, weather) => { const h = hcache[weather === 'rain' ? HD.rain : HD[tod] || HD.day]; return h; }, mtex: n => { const c = tcache[n]; const r = {}; for (const [k, v] of Object.entries(c)) { const x = v.clone(); x.needsUpdate = true; x.wrapS = x.wrapT = THREE.RepeatWrapping; x.anisotropy = 16; r[k] = x; } return r; }, groundTex: place => { const c = tcache[GRD[place] || 'forest_ground_04']; return { diff: c.diff.clone(), nor: c.nor.clone(), rough: c.rough.clone() }; } }); story.load(tl);
// hậu kỳ phim: xóa phông, vầng sáng, chỉnh màu (đổ bóng xanh, sáng ấm), hạt phim, tối góc, lệch màu nhẹ ở rìa
const comp = new EffectComposer(renderer, new THREE.WebGLRenderTarget(W, H, { samples: 4, type: THREE.HalfFloatType })); comp.setSize(W, H); comp.addPass(new RenderPass(scene, cam));
const bokeh = new BokehPass(scene, cam, { focus: 6, aperture: .00005, maxblur: .006 }); comp.addPass(bokeh);
comp.addPass(new UnrealBloomPass(new THREE.Vector2(W, H), .05, .4, .98));
const grade = new ShaderPass({ uniforms: { tDiffuse: { value: null }, uT: { value: 0 }, uAsp: { value: W / H } }, vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }',
  fragmentShader: `uniform sampler2D tDiffuse; uniform float uT; uniform float uAsp; varying vec2 vUv;
  float h(vec2 p){ return fract(sin(dot(p, vec2(12.9898, 78.233)) + uT * 37.7) * 43758.5453); }
  void main(){ vec2 c = vUv - .5; float r = dot(c * vec2(uAsp, 1.), c * vec2(uAsp, 1.)); vec2 o = c * 0.;
    vec2 px = vec2(1. / 1280., 1. / 720.); vec3 col = vec3(texture2D(tDiffuse, vUv + o).r, texture2D(tDiffuse, vUv).g, texture2D(tDiffuse, vUv - o).b); vec3 bl = (texture2D(tDiffuse, vUv + px * vec2(1., 0.)).rgb + texture2D(tDiffuse, vUv - px * vec2(1., 0.)).rgb + texture2D(tDiffuse, vUv + px * vec2(0., 1.)).rgb + texture2D(tDiffuse, vUv - px * vec2(0., 1.)).rgb) * .25; col += (col - bl) * .55;
    float l = dot(col, vec3(.2126, .7152, .0722));
    col = mix(vec3(l), col, .92);
    col = mix(col * vec3(.92, 1.0, 1.06), col * vec3(1.06, 1.0, .92), smoothstep(.1, .8, l));
    col = (col - .5) * 1.08 + .5 + .01;
    col *= 1. - .5 * smoothstep(.15, .85, r * 1.5);
    
    gl_FragColor = vec4(max(col, 0.), 1.); }` }); comp.addPass(grade); comp.addPass(new OutputPass());
window.ED = { THREE, scene, cam, renderer, comp, bokeh, grade, story, tl, get W() { return W; }, get H() { return H; },
  resize() { W = VIEW.clientWidth; H = VIEW.clientHeight; renderer.setSize(W, H); comp.setSize(W, H); cam.aspect = W / H; cam.updateProjectionMatrix(); bokeh.uniforms.aspect.value = W / H; grade.uniforms.uAsp.value = W / H; },
  render(dt) { for (const f of story.flick || []) { const [L, fl, base] = f; const k = .85 + .15 * Math.sin(story.T * 17 + L.position.x) * Math.sin(story.T * 7.3); L.intensity = base * k; if (fl) fl.scale.setScalar(k); } bokeh.uniforms.focus.value = story.camState ? cam.position.distanceTo(story.camState.la) : 6; grade.uniforms.uT.value = story.T % 7; comp.render(); } };
window.ED.ready = true; document.dispatchEvent(new Event('ed-ready'));
