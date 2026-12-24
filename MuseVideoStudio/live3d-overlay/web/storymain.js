import * as THREE from 'three';
import { applyToon, toonSky, inkPass, flatPass } from './toon-look.js';
import { makePost, setGrade } from './post.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { Story } from './story.js';
import { prepareFinalPicture } from './stage-picture-guard.js';
import { applyNamedPortrait } from './stage-named-portrait.js';
import { sampleAim } from './aim-sample.js';
import { prepareAutomaticTimeline } from './auto-film.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { BokehPass } from 'three/addons/postprocessing/BokehPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { ShaderPass } from 'three/addons/postprocessing/ShaderPass.js';
import { RGBELoader } from 'three/addons/loaders/RGBELoader.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
const Q = new URLSearchParams(location.search), W = +Q.get('w') || innerWidth, H = +Q.get('h') || innerHeight;
const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true }); renderer.setSize(W, H); renderer.setPixelRatio(1);
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFShadowMap; renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1; renderer.outputColorSpace = THREE.SRGBColorSpace;
document.body.appendChild(renderer.domElement);
const scene = new THREE.Scene(), cam = new THREE.PerspectiveCamera(38, W / H, .05, 600);
async function glb() { try { const r = await fetch('./assets/h01.glb'); if (r.ok) return await new GLTFLoader().parseAsync(await r.arrayBuffer(), './'); } catch (e) { } const m = await import('./glb_data.js'); const b = Uint8Array.from(atob(m.default), c => c.charCodeAt(0)); return new GLTFLoader().parseAsync(b.buffer, './'); }
const gltf = await glb(); const POSES = await (await fetch('./poses_web.json')).json();
const tl = window.live3d ? prepareAutomaticTimeline(await window.live3d.spec()) : await (await fetch(Q.get('tl') || './timeline.json')).json();
const gear = await new GLTFLoader().parseAsync(await (await fetch('./assets/gear.glb')).arrayBuffer(), './'), guns = await new GLTFLoader().parseAsync(await (await fetch('./assets/guns.glb')).arrayBuffer(), './'), kits = await (await fetch('./kits.json')).json(), world = await new GLTFLoader().parseAsync(await (await fetch('./assets/world.glb')).arrayBuffer(), './'); { const w2 = await new GLTFLoader().parseAsync(await (await fetch('./assets/world2.glb')).arrayBuffer(), './'); for (const c of [...w2.scene.children]) world.scene.add(c); } for (const wn of ['war_aa_gun', 'war_pillbox', 'war_pillbox_big', 'war_pillbox_round']) { try { const w3 = await new GLTFLoader().parseAsync(await (await fetch(`./assets/${wn}.glb`)).arrayBuffer(), './'); for (const c of [...w3.scene.children]) world.scene.add(c); } catch (e) { } }
const HD = { morning: 'kloofendal_misty_morning_puresky', day: 'kloofendal_48d_partly_cloudy_puresky', evening: 'belfast_sunset_puresky', night: 'moonlit_golf', overcast: 'kloofendal_overcast_puresky', rain: 'kloofendal_overcast_puresky' };
console.log('stage gltf ok'); const hmeta = await (await fetch('./assets/env/hdri/hdri.json')).json(), hcache = {}; const rl = new RGBELoader();
for (const n of new Set(Object.values(HD))) hcache[n] = { tex: await rl.loadAsync(`./assets/env/hdri/${n}.hdr`), meta: hmeta[n] };
const places = {}; for (const k of ['home','cafe','kitchen','bedroom','office','clinic','classroom','museum','library','workshop','train','street','park','porch','garden','market','lakeside']) { try { places[k] = await new GLTFLoader().parseAsync(await (await fetch(`./assets/place_${k}.glb`)).arrayBuffer(), './'); } catch (e) { } }
for (const k of [...Object.keys(places).map(x => 'seat_' + x), 'seat_train_nb', 'table']) { try { places[k] = await new GLTFLoader().parseAsync(await (await fetch(`./assets/${k}.glb`)).arrayBuffer(), './'); } catch (e) { } }
console.log('stage hdri ok'); const tcache = {}, tl_ = new THREE.TextureLoader(); const GRD = { battlefield: 'brown_mud_02', trench: 'mud_forest', ruins: 'dry_ground_01', fortress: 'dry_ground_01', warcamp: 'forest_ground_04', jungle: 'forest_ground_04', hamlet: 'leafy_grass', mountain: 'forest_ground_04', river: 'leafy_grass', desert: 'coast_sand_01', landing: 'coast_sand_01', snow: 'dry_ground_01', airfield: 'leafy_grass' };
for (const n of new Set([...Object.values(GRD), 'forest_ground_04', 'broken_brick_wall', 'castle_brick_broken_06', 'stone_wall_03', 'rock_boulder_cracked'])) { const L = f => tl_.loadAsync(`./assets/env/textures/${n}/${n}_${f}.jpg`); const [d, nr, rg] = await Promise.all([L('diff'), L('nor'), L('rough')]); d.colorSpace = THREE.SRGBColorSpace; tcache[n] = { diff: d, nor: nr, rough: rg }; }
console.log('stage tex ok'); const story = new Story({ scene, renderer, cam, gltf, POSES, gear, guns, kits, world, places, mtexF: 1, hdri: (tod, weather) => { const h = hcache[/rain|storm|fog|snow|overcast/.test(weather || '') && !/evening|night/.test(tod) ? HD.rain : HD[tod] || HD.day]   /* mưa lúc tối/đêm vẫn là trời tối, không thành ban ngày */; return h; }, mtex: n => { const c = tcache[n]; const r = {}; for (const [k, v] of Object.entries(c)) { const x = v.clone(); x.needsUpdate = true; x.wrapS = x.wrapT = THREE.RepeatWrapping; x.anisotropy = 16; r[k] = x; } return r; }, groundTex: place => { const c = tcache[GRD[place] || 'forest_ground_04']; return { diff: c.diff.clone(), nor: c.nor.clone(), rough: c.rough.clone() }; } }); story.autoFilm = Boolean(window.live3d); story.load(tl);
// hậu kỳ phim: xóa phông, vầng sáng, chỉnh màu (đổ bóng xanh, sáng ấm), hạt phim, tối góc, lệch màu nhẹ ở rìa
const { comp, grade, bokeh } = makePost(renderer, scene, cam, W, H); const TOON = Q.get('toon') === '1' || tl.look === 'toon'; if (TOON) { comp.insertPass(inkPass(W, H), 1); comp.insertPass(flatPass(W, H), 1); }   /* hoạt hình 2,5D: nét mực + gom màu sau lượt vẽ */ { const gk = setGrade(grade, tl.grade || (tl.visualSeed ? (Number(tl.visualSeed) || [...String(tl.visualSeed)].reduce((h, c) => Math.imul(h ^ c.charCodeAt(0), 16777619) >>> 0, 2166136261)) : 'classic')); console.log('GRADE', gk); }
let started = -1;
function ensure(i) { if (started !== i) { story.startScene(i); started = i; } }
window.__scenes = tl.scenes.length; window.__fps = tl.fps || 15;
window.__startScene = i => { started = -1; ensure(i); };
window.__frame = dt => { story.step(dt); if (TOON) { applyToon(scene); toonSky(scene, story.sc && story.sc.tod); } if (Q.get('cam')) { const c = Q.get('cam').split(',').map(Number); cam.position.set(c[0], c[1], c[2]); cam.lookAt(c[3], c[4], c[5]); cam.updateMatrixWorld(); } for (const f of story.flick || []) { const [L, fl, base] = f; const k = .85 + .15 * Math.sin(story.T * 17 + L.position.x) * Math.sin(story.T * 7.3); L.intensity = base * k; if (fl) fl.scale.setScalar(k); } bokeh.uniforms.focus.value = story.camState ? cam.position.distanceTo(story.camState.la) : 6; bokeh.enabled = !!story.dof && !TOON; bokeh.uniforms.aperture.value = story.dof ? .00012 : .00005;   /* cận/vừa: hậu cảnh mờ như ống kính thật */ bokeh.uniforms.aspect.value = W / H; grade.uniforms.uT.value = story.T % 7; const after = prepareFinalPicture(story, cam, Boolean(Q.get('cam'))); try { if(applyNamedPortrait(story, cam, Boolean(Q.get('cam')))) bokeh.enabled=false; comp.render(); } finally { after(); } try { sampleAim(story, cam); } catch (e) { } };
window.__cap = () => renderer.domElement.toDataURL('image/jpeg', .92).split(',')[1];
window.__dur = i => tl.scenes[i].t1 - tl.scenes[i].t0;
window.__ready = true; window.__story = story; window.__cam = cam; window.__renderer = renderer;
if (Q.get('scene') !== null) { ensure(+Q.get('scene')); const s = +Q.get('at') || 0; for (let t = 0; t < s; t += 1 / 15) story.step(1 / 15); window.__frame(0); window.__done = true; }

// ---- chế độ Live3D: dựng khung hình theo giao thức của Muse (cảnh -> khung -> JPEG) và xem trực tiếp
window.__renderRun = async (fps, only) => {
  /* Một cảnh lỗi không được làm hỏng cả bài: lỗi ở cảnh nào thì ghi rõ cảnh đó, vẽ lại cảnh ấy ở chế độ giản lược (không trận đánh nền) từ đúng khung đang dở;
     vẫn lỗi thì giữ nguyên khung đã vẽ cuối cho hết cảnh. Muse luôn nhận đủ khung, đúng thứ tự, và được báo cảnh nào bị vẽ giản lược. */
  const sc = tl.scenes, last = sc.length - 1, nb0 = window.__nb; let lastCap = null;
  const where = e => { const m = String(e && e.stack || '').split('\n').map(x => /\/([a-z0-9_]+\.js):(\d+)/i.exec(x)).find(Boolean); return m ? ` (${m[1]}:${m[2]})` : ''; };
  for (let i = 0; i < sc.length; i++) {
    if (only && !only.includes(i)) continue;
    const start = Math.ceil(sc[i].t0 * fps - 1e-7) + 1, end = Math.ceil((i === last ? tl.total : sc[i].t1) * fps - 1e-7);
    if (end < start) continue;
    let mode = 0, f = start, err = '';
    const begin = upto => { window.__nb = mode ? 1 : nb0; window.__startScene(i); let lt = (upto - 1) / fps - sc[i].t0; if(sc.length===1&&Number.isFinite(tl.thumbLiveAt))lt=Math.min(Math.max(0,sc[i].t1-sc[i].t0-1/fps),Math.max(0,tl.thumbLiveAt)); while (lt > 1e-6) { const d = Math.min(1 / fps, lt); story.step(d); lt -= d; } };
    try { begin(start); } catch (e) { if(tl.thumbLiveStrict)throw e; err = (e && e.message || String(e)) + where(e); console.error(`Live3D: cảnh ${i + 1} lỗi khi dựng: ${err}`); mode = 1; try { begin(start); } catch (e2) { mode = 2; } }
    for (; f <= end; f++) {
      if (mode < 2) { try { window.__frame(f > start ? 1 / fps : 0); lastCap = window.__cap(); }
        catch (e) { if(tl.thumbLiveStrict)throw e; if (!err) err = (e && e.message || String(e)) + where(e); console.error(`Live3D: cảnh ${i + 1} lỗi ở khung ${f}: ${(e && e.message) || e}${where(e)}`);
          if (mode === 0) { mode = 1; try { begin(f); window.__frame(0); lastCap = window.__cap(); } catch (e2) { mode = 2; } } else mode = 2; } }
      if (!lastCap) { try { renderer.setClearColor(0x000000, 1); renderer.clear(); lastCap = window.__cap(); } catch (e) { } }
      await window.live3d.frame(f, lastCap);
    }
    if (err) { (window.__ev = window.__ev || []).push({ t: sc[i].t0 + .01, kind: 'built', gain: 0, what: 'scene', made: 'fallback', err: err.slice(0, 160), mode }); }
    window.__nb = nb0;
  }
};
if (Q.get('play')) {
  let si = 0, lt = 0, last = performance.now(), fr = 0, acc = 0; const hud = document.getElementById('hud'); ensure(0);
  const loop = now => { const dt = Math.min(.1, (now - last) / 1000); last = now; lt += dt; const sc = tl.scenes[si]; if (lt > sc.t1 - sc.t0) { si = (si + 1) % tl.scenes.length; lt = 0; ensure(si); }
    window.__frame(dt); fr++; acc += dt; if (acc > .5) { if (hud) hud.textContent = Math.round(fr / acc) + ' khung/giây  cảnh ' + (si + 1) + '/' + tl.scenes.length; fr = 0; acc = 0; } requestAnimationFrame(loop); };
  requestAnimationFrame(loop);
}
window.__ready = true;
