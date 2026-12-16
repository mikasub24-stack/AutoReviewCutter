// Live3D Studio: cửa sổ làm tay — dựng vật, tạo nhân vật, đặt động tác, máy quay, lưu dự án có lịch sử sửa.
// Mọi thứ Muse tự làm cũng mở ra được ở đây để xem, sửa, rồi xuất video.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { RGBELoader } from 'three/addons/loaders/RGBELoader.js';
import { Story } from './story.js';
import { makeHouse, makeVillage, makeBridge, makeBunker, makeFortress, houseStyleFor } from './build.js';
import { makeTank } from './tank.js';
import { makeFighter, makeBomber, makeHelicopter, makeJet } from './aircraft.js';
import { makeDestroyer, makePatrolBoat, makeLandingCraft, makeSampan } from './boats.js';
import { makeAA } from './battle.js';
import * as NATURE from './nature.js';
import { parseScene } from './recipe.js';
import { makeShapeKit } from './shape.js';
import { reviewShape, normalizeShape, KINDS, MATERIALS } from './shape-spec.js';
const SHAPE = makeShapeKit(THREE);

const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const VIEW = $('#view'); let W = VIEW.clientWidth, H = VIEW.clientHeight;
const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true }); renderer.setPixelRatio(Math.min(2, devicePixelRatio || 1)); renderer.setSize(W, H);
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap; renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.outputColorSpace = THREE.SRGBColorSpace;
VIEW.prepend(renderer.domElement);
const scene = new THREE.Scene(), cam = new THREE.PerspectiveCamera(38, W / H, .05, 800); cam.position.set(9, 6, 14);
const orbit = new OrbitControls(cam, renderer.domElement); orbit.target.set(0, 1, 0); orbit.enableDamping = true; orbit.maxPolarAngle = Math.PI * .495; orbit.update();
const hint = s => { $('#hint').textContent = s; };

// ---- tải tài nguyên (giống trang dựng video, để người, súng, mũ, vật liệu y như khi xuất)
hint('Đang tải người, trang bị, vật liệu…');
const gl = new GLTFLoader(), jget = async u => (await fetch(u)).json(), gget = async u => gl.parseAsync(await (await fetch(u)).arrayBuffer(), './');
const [gltf, POSES, gear, guns, kits] = await Promise.all([gget('./assets/h01.glb'), jget('./poses_web.json'), gget('./assets/gear.glb'), gget('./assets/guns.glb'), jget('./kits.json')]);
const TEX = ['stone_wall_03', 'castle_brick_broken_06', 'broken_brick_wall', 'rock_boulder_cracked', 'dry_ground_01', 'brown_mud_02', 'mud_forest', 'leafy_grass', 'coast_sand_01', 'forest_ground_04'];
const TEX_VI = { stone_wall_03: 'Tường đá', castle_brick_broken_06: 'Gạch cũ', broken_brick_wall: 'Gạch vỡ', rock_boulder_cracked: 'Đá tảng', dry_ground_01: 'Đất khô', brown_mud_02: 'Bùn', mud_forest: 'Đất rừng', leafy_grass: 'Cỏ', coast_sand_01: 'Cát', forest_ground_04: 'Đất lá' };
const tcache = {}, tl_ = new THREE.TextureLoader();
await Promise.all(TEX.map(async n => { const L = f => tl_.loadAsync(`./assets/env/textures/${n}/${n}_${f}.jpg`); try { const [d, nr, rg] = await Promise.all([L('diff'), L('nor'), L('rough')]); d.colorSpace = THREE.SRGBColorSpace; tcache[n] = { diff: d, nor: nr, rough: rg }; } catch (e) { } }));
const mtex = n => { const c = tcache[n]; if (!c) return null; const r = {}; for (const [k, v] of Object.entries(c)) { const x = v.clone(); x.needsUpdate = true; x.wrapS = x.wrapT = THREE.RepeatWrapping; x.anisotropy = 8; r[k] = x; } return r; };
try { const hd = await new RGBELoader().loadAsync('./assets/env/hdri/kloofendal_48d_partly_cloudy_puresky.hdr'); hd.mapping = THREE.EquirectangularReflectionMapping; scene.environment = hd; scene.background = hd; scene.backgroundBlurriness = .02; } catch (e) { scene.background = new THREE.Color(0x8aa4bf); }
const sun = new THREE.DirectionalLight(0xfff1dc, 2.4); sun.position.set(18, 26, 12); sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048); Object.assign(sun.shadow.camera, { left: -40, right: 40, top: 40, bottom: -40, far: 120 }); const hemi = new THREE.HemisphereLight(0xcfe0ff, 0x4a4030, .6); scene.add(sun, hemi);
// giờ trong ngày đổi màu, độ sáng, hướng nắng và độ sáng bầu trời (mỗi cảnh một giờ riêng)
const TOD = { day: { c: 0xfff1dc, i: 2.4, p: [18, 26, 12], h: .6, env: 1, exp: 1 }, morning: { c: 0xffd6a8, i: 2.0, p: [34, 13, 14], h: .5, env: .8, exp: 1 }, evening: { c: 0xffa063, i: 1.7, p: [-34, 10, 10], h: .38, env: .55, exp: .95 }, dusk: { c: 0xff8a5a, i: 1.0, p: [-36, 5, 6], h: .3, env: .3, exp: .9 }, night: { c: 0x9fb4e0, i: .5, p: [-12, 30, -14], h: .16, env: .1, exp: 1.1 } };
const TOD_VI = { day: 'Ban ngày', morning: 'Sáng sớm', evening: 'Chiều tà', dusk: 'Hoàng hôn', night: 'Ban đêm' };
function applyTod(t) { const L = TOD[t] || TOD.day; sun.color.setHex(L.c); sun.intensity = L.i; sun.position.fromArray(L.p); hemi.intensity = L.h; scene.environmentIntensity = L.env; scene.backgroundIntensity = L.env; renderer.toneMappingExposure = L.exp; }
const gT = mtex('leafy_grass'); if (gT) for (const t of Object.values(gT)) t.repeat.set(40, 40);
const ground = new THREE.Mesh(new THREE.PlaneGeometry(200, 200), new THREE.MeshStandardMaterial(gT ? { map: gT.diff, normalMap: gT.nor, roughnessMap: gT.rough, roughness: 1 } : { color: 0x6a7048 })); ground.rotation.x = -Math.PI / 2; ground.receiveShadow = true; scene.add(ground);
const grid = new THREE.GridHelper(60, 60, 0x000000, 0x000000); grid.material.opacity = .12; grid.material.transparent = true; grid.position.y = .01; scene.add(grid);

// ---- nước, thời kỳ, quân phục (theo bảng của Muse)
const NAT = { de: ['Đức', '5E6862', '4E5752', '545D57'], us: ['Mỹ', '6A6F4A', '5E6044', '5D6143'], su: ['Liên Xô', '6B6A3E', '4F5A3D', '6A6B48'], gb: ['Anh', '6E6347', '62593F', '666246'], fr: ['Pháp', '7B7253', '6A6249', '6E6650'], jp: ['Nhật', 'A08F4C', '8C7E43', '857B48'], it: ['Ý', '7C8268', '676C58', '6E7462'], pl: ['Ba Lan', '72684A', '5E5840', '6A6D55'], cn: ['Trung Hoa', '76828A', '5D6770', '6B7679'], vn: ['Việt Nam (miền Bắc)', '8C9460', '767E52', '9A9C6C'], sv: ['Việt Nam Cộng hòa', '5C6C46', '4B5A3A', '54633F'], au: ['Úc', '78744A', '646140', '6C6C45'], ca: ['Canada', '746B48', '655D41', '6C6B4A'], fi: ['Phần Lan', '767B6A', '5C6252', '6A7060'], kr: ['Hàn Quốc', '5E6A44', '4C5836', '55603C'] };
const ERA_OF = id => ['vn', 'sv', 'kr'].includes(id) ? 'vietnam' : 'ww2';
const sideOf = id => ({ id, name: (NAT[id] || NAT.de)[0], uniform: (NAT[id] || NAT.de).slice(1) });
const HEAD_VI = { stahl: 'Mũ sắt Đức', m1: 'Mũ sắt Mỹ M1', ssh40: 'Mũ sắt Liên Xô', brodie: 'Mũ sắt Anh', adrian: 'Mũ sắt Pháp', type98: 'Mũ sắt Nhật', pith: 'Mũ cối', boonie: 'Mũ mềm rộng vành', nonla: 'Nón lá', sidecap: 'Mũ ca lô', slouch: 'Mũ vành gập (Úc)', peaked: 'Mũ kê-pi sĩ quan' };
const GUN_VI = { bolt: 'Súng trường', carbine: 'Các-bin', smg_stick: 'Tiểu liên băng thẳng', smg_side: 'Tiểu liên băng ngang', smg_fold: 'Tiểu liên báng gập', smg_drum: 'Tiểu liên băng tròn', lmg_belt: 'Trung liên', ak: 'AK', m16: 'M16', panzerschreck: 'Súng chống tăng' };
const PACK_VI = { field: 'Ba lô dã chiến', bread: 'Túi bánh mì', none: 'Không mang', medic: 'Túi cứu thương' };
const allOf = key => [...new Set(Object.values(kits.KITS).flatMap(e => Object.values(e)).flatMap(k => (k[key] || []).map(x => x[0])))];
const SKIN_VI = { pale: 'Rất trắng', fair: 'Trắng', tan: 'Ngăm nhẹ', olive: 'Bánh mật', brown: 'Nâu', dark: 'Đen' };
const ROLE_VI = { soldier: 'Lính', officer: 'Sĩ quan', medic: 'Y tá chiến trường' };
const PRESETS = [
  { name: 'Lính Đức 1944', side: 'de', role: 'soldier' }, { name: 'Sĩ quan Đức', side: 'de', role: 'officer' },
  { name: 'Lính Mỹ 1944', side: 'us', role: 'soldier' }, { name: 'Lính Liên Xô', side: 'su', role: 'soldier' },
  { name: 'Lính Anh', side: 'gb', role: 'soldier' }, { name: 'Lính Nhật', side: 'jp', role: 'soldier' },
  { name: 'Bộ đội Việt Nam', side: 'vn', role: 'soldier' }, { name: 'Lính Mỹ 1968', side: 'us', role: 'soldier', era: 'vietnam' },
];

// ---- bộ dựng người: dùng đúng hàm tạo người của bản dựng video
const story = new Story({ scene, renderer, cam, gltf, POSES, gear, guns, kits, world: null, places: {}, hdri: () => null, mtex: n => mtex(n) || mtex('stone_wall_03'), groundTex: () => mtex('leafy_grass') });
story.mixers = []; story.sceneIx = 0; story.isWar = true; story.env = null; story.covers = []; story.dur = 10; story.local = 0;
const POSE_LIST = Object.keys(story.clips).filter(n => /^(pose|move|once)_/.test(n)).map(n => n.replace(/^(pose|move|once)_/, '')).filter((v, i, a) => a.indexOf(v) === i).sort();
const POSE_VI = { stand: 'Đứng', hold_rifle: 'Cầm súng đứng', aim_rifle: 'Ngắm bắn', walk: 'Đi bộ', walk_rifle: 'Đi cầm súng', run: 'Chạy', run_rifle: 'Chạy cầm súng', crouch: 'Ngồi xổm', crouch_run: 'Chạy khom', kneel: 'Quỳ', kneel_fire: 'Quỳ bắn', prone: 'Nằm', prone_fire: 'Nằm bắn', crawl: 'Bò', salute: 'Chào', sit: 'Ngồi', die: 'Ngã xuống', fall: 'Ngã', throw: 'Ném lựu đạn', hold_letter: 'Cầm thư đọc', talk: 'Nói chuyện', duck: 'Cúi tránh', row: 'Chèo thuyền', reload: 'Thay đạn', chest: 'Ôm ngực', creep: 'Rón rén', drop_bag: 'Đặt túi xuống', fire_rifle: 'Bắn súng trường', get_up: 'Đứng dậy', give_bag: 'Đưa túi', hit_dirt: 'Lao xuống đất', hold_flag: 'Cầm cờ', hold_menu: 'Cầm thực đơn', hold_photo: 'Cầm ảnh', hold_spear: 'Cầm giáo', hold_up: 'Giơ tay', hug_self: 'Ôm người', offer: 'Đưa cho', offer_seated: 'Ngồi đưa cho', pick_up: 'Nhặt lên', plant_charge: 'Đặt thuốc nổ', point: 'Chỉ tay', prone_aim: 'Nằm ngắm', roll: 'Lăn người', run_fire: 'Vừa chạy vừa bắn', shrug: 'Nhún vai', signal: 'Ra hiệu', sit_cup: 'Ngồi cầm cốc', sit_hold_up: 'Ngồi giơ tay', sit_phone: 'Ngồi nghe điện thoại', sit_sip: 'Ngồi uống', sit_slump: 'Ngồi gục', sit_table: 'Ngồi bên bàn', stand_bag: 'Đứng xách túi', stand_cane: 'Đứng chống gậy', stand_cup: 'Đứng cầm cốc', stand_phone: 'Đứng nghe điện thoại', stand_rail: 'Tựa lan can', stand_rail_cup: 'Tựa lan can cầm cốc', stand_sip: 'Đứng uống', throw_grenade: 'Ném lựu đạn', walk_bag: 'Xách túi đi', walk_cane: 'Chống gậy đi', walk_spear: 'Cầm giáo đi', wave: 'Vẫy tay', wave_rail_cup: 'Vẫy tay bên lan can', crawl_high: 'Bò cao' };
const poseName = p => POSE_VI[p] || p.replace(/_/g, ' ');
const POSE_GROUPS = [['Chiến đấu', /(aim|fire|throw|reload|grenade|duck|charge|hit_dirt|signal)/], ['Di chuyển', /^(walk|run|crawl|creep|roll|get_up|crouch_run|row)/], ['Ngồi, quỳ, nằm', /^(sit|kneel|crouch|prone)/], ['Cầm đồ vật', /(bag|cup|sip|phone|menu|photo|letter|flag|spear|cane|offer|pick_up)/], ['Đứng, cử chỉ', /^(stand|hold|talk|salute|wave|point|shrug|chest|hug)/]];
const poseGroups = () => { const g = POSE_GROUPS.map(([n]) => [n, []]).concat([['Khác', []]]); for (const p of POSE_LIST) { const i = POSE_GROUPS.findIndex(([, re]) => re.test(p)); g[i < 0 ? g.length - 1 : i][1].push(p); } return g.filter(x => x[1].length); };
const pickPose = (...c) => c.find(p => POSE_LIST.includes(p)) || 'stand';
/* chuỗi động tác mẫu: f = mét đi về phía trước mặt, s = mét sang phải, dt = giây kể từ lúc bấm */
const SEQS = () => [
  { name: 'Chạy tới nấp rồi bắn', keys: [{ dt: 0, f: 0, s: 0, pose: pickPose('run_rifle', 'run') }, { dt: 2.6, f: 9, s: 0, pose: pickPose('crouch', 'kneel') }, { dt: 3.3, f: 9, s: 0, pose: pickPose('kneel_fire', 'aim_rifle') }] },
  { name: 'Đi tuần qua lại', keys: [{ dt: 0, f: 0, s: 0, pose: pickPose('walk_rifle', 'walk') }, { dt: 4, f: 5, s: 0, pose: pickPose('walk_rifle', 'walk') }, { dt: 8, f: 0, s: 0, pose: pickPose('hold_rifle', 'stand') }] },
  { name: 'Ném lựu đạn rồi nấp', keys: [{ dt: 0, f: 0, s: 0, pose: pickPose('hold_rifle', 'stand') }, { dt: .6, f: 0, s: 0, pose: pickPose('throw_grenade') }, { dt: 2.2, f: 0, s: 0, pose: pickPose('duck', 'crouch') }] },
  { name: 'Bò lên trước rồi nằm bắn', keys: [{ dt: 0, f: 0, s: 0, pose: pickPose('crawl', 'prone') }, { dt: 5, f: 3, s: 0, pose: pickPose('prone_fire', 'prone') }] },
  { name: 'Trúng đạn, ngã sấp', keys: [{ dt: 0, f: 0, s: 0, pose: pickPose('aim_rifle', 'hold_rifle') }, { dt: 1.4, f: 0, s: 0, pose: pickPose('hit_dirt') }, { dt: 2.4, f: .6, s: 0, pose: pickPose('prone', 'prone_aim') }] },
  { name: 'Đứng nghiêm chào', keys: [{ dt: 0, f: 0, s: 0, pose: pickPose('stand') }, { dt: .5, f: 0, s: 0, pose: pickPose('salute') }, { dt: 2.8, f: 0, s: 0, pose: pickPose('stand') }] },
];
const BLENDS = [[.12, 'Nhanh'], [.3, 'Vừa'], [.8, 'Chậm'], [1.6, 'Rất chậm']];
const myMoves = () => { let m = []; try { m = JSON.parse(localStorage.getItem('l3s_moves') || '[]'); } catch (e) { } for (const q of (proj.moves || [])) if (!m.some(x => x.name === q.name)) m.push(q); return m; };
function applySeq(o, seq) { const st = posAt(o, T), ry = st.moving ? st.dir : (st.k.ry || 0), fx = Math.sin(ry), fz = Math.cos(ry), span = Math.max(...seq.keys.map(k => k.dt));
  o.keys = o.keys.filter(k => k.t < T - .04 || k.t > T + span + .04);
  for (const q of seq.keys) { const k = { t: +(T + q.dt).toFixed(2), pose: q.pose, x: +(st.x + fx * q.f + fz * q.s).toFixed(2), z: +(st.z + fz * q.f - fx * q.s).toFixed(2), ry: +(ry + (q.dry || 0)).toFixed(3) }; if (q.bones) k.bones = JSON.parse(JSON.stringify(q.bones)); if (q.blend != null) k.blend = q.blend; o.keys.push(k); }
  o.keys.sort((a, b) => a.t - b.t); if (T + span > proj.dur) { proj.dur = Math.ceil(T + span + 1); $('#dur').value = proj.dur; }
  commit(`Chuỗi «${seq.name}» lúc ${T.toFixed(1)} giây (${o.name})`); refreshAnim(); drawRuler(); }
function seqOf(o, name) { const k0 = o.keys[0], ry = k0.ry || 0, fx = Math.sin(ry), fz = Math.cos(ry);
  return { name, keys: o.keys.map(k => { const dx = k.x - k0.x, dz = k.z - k0.z, q = { dt: +(k.t - k0.t).toFixed(2), f: +(dx * fx + dz * fz).toFixed(2), s: +(dx * fz - dz * fx).toFixed(2), pose: k.pose, dry: +((k.ry || 0) - ry).toFixed(3) }; if (k.bones) q.bones = k.bones; if (k.blend != null) q.blend = k.blend; return q; }) }; }


// ---- dự án
const blank = () => ({ app: 'Live3D Studio', ver: 1, name: 'Dự án mới', created: new Date().toISOString(), era: 'ww2', dur: 10, tod: 'day', objects: [], camKeys: [], assets: {}, history: [], renders: [] });
let proj = blank(), sel = null, tool = 'select', T = 0, playing = false, nextId = 1, selKey = -1;
const live = new Map();   // id -> { obj, root, actor }
const undoS = [], redoS = [];
const snap = () => JSON.stringify({ objects: proj.objects, camKeys: proj.camKeys, dur: proj.dur, tod: proj.tod, fx: proj.fx || '', sname: proj.sname || '', era: proj.era, steps: proj.steps || [] });
function commit(what) { if (batching) return; undoS.push(lastSnap); if (undoS.length > 200) undoS.shift(); redoS.length = 0; lastSnap = snap(); proj.history.push({ at: new Date().toISOString(), what }); saveLocal(); refreshProj(); }
let lastSnap = snap();
function restore(s) { const o = JSON.parse(s); Object.assign(proj, o); rebuildAll(); lastSnap = s; select(null); }
function undo() { if (!undoS.length) return; redoS.push(snap()); restore(undoS.pop()); proj.history.push({ at: new Date().toISOString(), what: 'Hoàn tác' }); saveLocal(); }
function redo() { if (!redoS.length) return; undoS.push(snap()); restore(redoS.pop()); proj.history.push({ at: new Date().toISOString(), what: 'Làm lại' }); saveLocal(); }
const saveLocal = () => { try { saveCur(); localStorage.setItem('l3s_autosave', JSON.stringify(proj)); } catch (e) { } };

// ---- dựng từng vật trong dự án thành hình 3D
const PRIM = { box: () => new THREE.BoxGeometry(1, 1, 1), sphere: () => new THREE.SphereGeometry(.5, 32, 20), cylinder: () => new THREE.CylinderGeometry(.5, .5, 1, 32), cone: () => new THREE.ConeGeometry(.5, 1, 32), plane: () => new THREE.BoxGeometry(1, .02, 1), torus: () => new THREE.TorusGeometry(.4, .12, 16, 40), capsule: () => new THREE.CapsuleGeometry(.3, .5, 8, 16),
  wedge: () => { const s = new THREE.Shape(); s.moveTo(-.5, -.5); s.lineTo(.5, -.5); s.lineTo(-.5, .5); s.lineTo(-.5, -.5); const g = new THREE.ExtrudeGeometry(s, { depth: 1, bevelEnabled: false }); g.translate(0, 0, -.5); return g; } };
const PRIM_VI = { box: 'Hộp', sphere: 'Cầu tròn', cylinder: 'Trụ', cone: 'Nón', plane: 'Tấm phẳng', torus: 'Vòng', capsule: 'Viên', wedge: 'Nêm' };
const BUILD_VI = { house: 'Nhà', village: 'Làng', bridge: 'Cầu', bunker: 'Lô cốt', fortress: 'Pháo đài', tank: 'Xe tăng', fighter: 'Máy bay chiến đấu', bomber: 'Máy bay ném bom', helicopter: 'Trực thăng', jet: 'Máy bay phản lực', destroyer: 'Tàu chiến', patrol_boat: 'Tàu tuần tra', landing_craft: 'Xuồng đổ bộ', sampan: 'Thuyền gỗ', aa: 'Pháo phòng không', tree: 'Cây', forest: 'Khu rừng', rock: 'Tảng đá', sandbags: 'Ụ bao cát' };
const VEH = { tank: o => makeTank({ nation: o.nation || 'us', dirt: o.dirt ?? 1 }), fighter: o => makeFighter({ nation: o.nation || 'us' }), bomber: o => makeBomber({ nation: o.nation || 'us' }), helicopter: o => makeHelicopter({ nation: o.nation || 'us' }), jet: o => makeJet({ nation: o.nation || 'us' }), destroyer: o => makeDestroyer({ nation: o.nation || 'us' }), patrol_boat: o => makePatrolBoat({ nation: o.nation || 'us' }), landing_craft: o => makeLandingCraft({ nation: o.nation || 'us' }), sampan: o => makeSampan({}), aa: o => makeAA(o.seed || 1) };
const VEH_NAT = { tank: ['us', 'de', 'su', 'jp', 'vn', 'gb'], fighter: ['us', 'gb', 'de', 'su', 'jp'], bomber: ['us', 'gb', 'de', 'su'], helicopter: ['us'], jet: ['us', 'su'], destroyer: ['us', 'de', 'jp'], patrol_boat: ['us'], landing_craft: ['us'] };
const AIR = { fighter: 40, bomber: 60, jet: 50, helicopter: 22 };
const vcMat = () => new THREE.MeshStandardMaterial({ vertexColors: true, roughness: .9 });
const shadowAll = g => { g.traverse(q => { if (q.isMesh) q.castShadow = q.receiveShadow = true; }); return g; };
function natureThing(b, o) { const g = new THREE.Group();
  if (b === 'tree') g.add(new THREE.Mesh({ broad: NATURE.broadleaf, pine: NATURE.pine, palm: NATURE.palm }[o.kind || 'broad'](o.seed || 1), vcMat()));
  else if (b === 'forest') { const R = NATURE.rng(o.seed || 4), f = { broad: NATURE.broadleaf, pine: NATURE.pine, palm: NATURE.palm }[o.kind || 'broad'], geos = [0, 1, 2].map(i => f((o.seed || 4) * 7 + i)), m = vcMat(), sp = o.spread || 30;
    for (let i = 0; i < (o.n || 24); i++) { const a = R() * 6.283, r = Math.sqrt(R()) * sp / 2, t = new THREE.Mesh(geos[i % 3], m); t.position.set(Math.cos(a) * r, 0, Math.sin(a) * r); t.rotation.y = R() * 6.283; t.scale.setScalar(.8 + R() * .5); g.add(t); } }
  else if (b === 'rock') { const m = new THREE.MeshStandardMaterial({ color: '#8c8680', roughness: .95, vertexColors: true }), r = new THREE.Mesh(NATURE.rock(o.seed || 3, 1), m); r.position.y = .3; g.add(r); }
  else if (b === 'sandbags') { const R = NATURE.rng(o.seed || 3), len = o.len || 6, rows = o.rows || 3, per = Math.max(2, Math.round(len / .62)), geo = NATURE.sandbag(o.seed || 3), im = new THREE.InstancedMesh(geo, new THREE.MeshStandardMaterial({ color: '#a8976e', roughness: .95 }), per * rows), M4 = new THREE.Matrix4(), Q = new THREE.Quaternion(), E = new THREE.Euler();
    let k = 0; for (let r = 0; r < rows; r++) for (let i = 0; i < per; i++) { E.set(0, (R() - .5) * .12, (R() - .5) * .06); Q.setFromEuler(E); M4.compose(new THREE.Vector3(-len / 2 + (i + .5 + (r % 2) * .5) * (len / per), .1 + r * .19, (R() - .5) * .05), Q, new THREE.Vector3(1, 1, 1)); im.setMatrixAt(k++, M4); } im.count = k; g.add(im); }
  return shadowAll(g); }
let batching = false;
const groundY = (prim) => ({ box: .5, sphere: .5, cylinder: .5, cone: .5, plane: .01, torus: .52, capsule: .55, wedge: .5 }[prim] || 0);
function makeThing(o) {
  if (o.kind === 'shape') { const w = new THREE.Group(), g = SHAPE.buildShape(o.spec || {}); w.add(g); return { root: w }; }
  if (o.kind === 'prim') { const m = new THREE.MeshStandardMaterial({ color: o.color || '#9a958c', roughness: o.water ? .12 : .85, metalness: o.water ? .3 : (o.metal || 0) }); if (o.tex) { const t = mtex(o.tex); if (t) { const r = Math.max(1, Math.max(...o.scl) / 2); for (const x of Object.values(t)) x.repeat.set(r, r); Object.assign(m, { map: t.diff, normalMap: t.nor, roughnessMap: t.rough }); } }
    const mesh = new THREE.Mesh(PRIM[o.prim](), m); mesh.castShadow = mesh.receiveShadow = true; const g = new THREE.Group(); mesh.position.y = 0; g.add(mesh); return { root: g }; }
  if (o.kind === 'build' && VEH[o.build]) { const w = new THREE.Group(); w.add(shadowAll(VEH[o.build](o.opts || {}))); return { root: w }; }
  if (o.kind === 'build' && ['tree', 'forest', 'rock', 'sandbags'].includes(o.build)) { const w = new THREE.Group(); w.add(natureThing(o.build, o.opts || {})); return { root: w }; }
  if (o.kind === 'build') { const p = { ...o.opts, tex: mtex }; let g;
    if (o.build === 'house') g = makeHouse(p); else if (o.build === 'village') g = makeVillage(p); else if (o.build === 'bridge') g = makeBridge(p); else if (o.build === 'bunker') g = makeBunker(p); else g = makeFortress(p);
    const w = new THREE.Group(); w.add(g); return { root: w }; }
  if (o.kind === 'glb') { const w = new THREE.Group(), b64 = proj.assets[o.asset]; if (b64) { const bin = Uint8Array.from(atob(b64), c => c.charCodeAt(0)); gl.parse(bin.buffer, './', r => { r.scene.traverse(q => { if (q.isMesh) q.castShadow = q.receiveShadow = true; }); w.add(r.scene); }, e => hint('Không đọc được tệp .glb: ' + e.message)); } return { root: w }; }
  if (o.kind === 'char') { story.load({ era: o.era || proj.era, sides: [sideOf(o.side)] }); story.sideIds = [o.side];
    const row = { id: 'c' + o.id, role: o.role || 'soldier', side: o.side, skin: o.skin || 'fair', height: o.height || 1.78, build: o.build ?? 1, kit: { ...(o.kit || {}) }, keys: [{ f: 0, pose: (o.keys && o.keys[0] && o.keys[0].pose) || 'stand', px: 0, pz: 0 }] };
    for (const k of Object.keys(row.kit)) if (!row.kit[k]) delete row.kit[k];
    const a = story.makeActor(row, 0, { captions: [], war: {}, t0: 0, t1: proj.dur, actors: [row] }, { era: o.era || proj.era, sides: [sideOf(o.side)] });
    story.scene.remove(a.root); const w = new THREE.Group(); w.add(a.root); a.root.position.set(0, 0, 0); a.pos.set(0, 0, 0); return { root: w, actor: a }; }
}
function place(L) { const o = L.obj, r = L.root; r.position.fromArray(o.pos); r.rotation.set(0, o.rot[1] || 0, 0); r.rotation.x = o.rot[0] || 0; r.rotation.z = o.rot[2] || 0; r.scale.fromArray(o.kind === 'char' ? [1, 1, 1] : o.scl); if (o.kind === 'prim') r.children[0].position.y = 0; }
function build(o) { const L0 = live.get(o.id); if (L0) { scene.remove(L0.root); if (L0.actor) story.mixers = story.mixers.filter(m => m !== L0.actor.mixer); }
  const t = makeThing(o); t.root.userData.sid = o.id; t.root.traverse(q => { q.userData.sid = o.id; }); const L = { obj: o, root: t.root, actor: t.actor }; live.set(o.id, L); scene.add(t.root); place(L); return L; }
// ---- nhiều cảnh trong một dự án: cảnh đang sửa nằm ngay trong proj (objects, camKeys, dur…), các cảnh khác cất trong proj.scenes
const SCN = ['sname', 'dur', 'tod', 'fx', 'objects', 'camKeys', 'steps', 'muse'];
function sceneOf() { const o = {}; for (const k of SCN) if (proj[k] !== undefined) o[k] = proj[k]; return JSON.parse(JSON.stringify(o)); }
function saveCur() { if (!proj.scenes || !proj.scenes.length) { proj.scenes = [sceneOf()]; proj.cur = 0; } else proj.scenes[proj.cur || 0] = sceneOf(); }
function openScene(i, quiet) { saveCur(); const sc = proj.scenes[i]; if (!sc) return; proj.cur = i; for (const k of SCN) proj[k] = undefined; Object.assign(proj, JSON.parse(JSON.stringify(sc))); proj.objects = proj.objects || []; proj.camKeys = proj.camKeys || []; proj.dur = proj.dur || 10; undoS.length = redoS.length = 0; try { select(null); } catch (e) { } T = 0; rebuildAll(); lastSnap = snap(); if ($('#p-scene').classList.contains('show')) refreshScene(); if (!quiet) hint(`Đang sửa ${sceneLabel(i)}.`); }
const sceneLabel = i => { const sc = (proj.scenes || [])[i] || proj; return `Cảnh ${i + 1}${sc.sname ? ': ' + sc.sname : ''} (${String(sc.dur || 10).replace('.', ',')} giây)`; };
function refreshSceneSel() { const S = $('#sceneSel'); if (!S) return; const n = (proj.scenes || []).length || 1; S.innerHTML = Array.from({ length: n }, (_, i) => `<option value="${i}"${i === (proj.cur || 0) ? ' selected' : ''}>${sceneLabel(i)}</option>`).join('') + '<option value="new">➕ Thêm cảnh mới</option>'; }
function addScene(copy) { saveCur(); const n = proj.scenes.length; proj.scenes.push(copy ? { ...sceneOf(), sname: (proj.sname || 'Cảnh ' + ((proj.cur || 0) + 1)) + ' (bản sao)' } : { sname: '', dur: 10, tod: proj.tod || 'day', fx: '', objects: [], camKeys: [], steps: [] }); proj.history.push({ at: new Date().toISOString(), what: copy ? 'Nhân đôi cảnh' : 'Thêm cảnh ' + (n + 1) }); openScene(n); }
function dropScene() { if (!proj.scenes || proj.scenes.length < 2) return; const i = proj.cur || 0; proj.scenes.splice(i, 1); proj.cur = Math.max(0, i - 1); const sc = proj.scenes[proj.cur]; for (const k of SCN) proj[k] = undefined; Object.assign(proj, JSON.parse(JSON.stringify(sc))); undoS.length = redoS.length = 0; try { select(null); } catch (e) { } rebuildAll(); lastSnap = snap(); proj.history.push({ at: new Date().toISOString(), what: 'Xóa cảnh ' + (i + 1) }); saveLocal(); }
$('#sceneSel').onchange = e => { const v = e.target.value; if (v === 'new') addScene(false); else openScene(+v); if ($('#p-scene').classList.contains('show')) refreshScene(); };
function rebuildAll() { applyTod(proj.tod); refreshSceneSel(); for (const L of live.values()) scene.remove(L.root); live.clear(); story.mixers = []; nextId = 1 + Math.max(0, ...proj.objects.map(o => o.id)); for (const o of proj.objects) build(o); $('#dur').value = proj.dur; $('#pname').textContent = proj.name; refreshChars(); refreshAnim(); drawRuler(); refreshSteps(); refreshRecipes(); }

// ---- thêm vật
function spot() { const t = orbit.target; return [Math.round(t.x * 2) / 2, 0, Math.round(t.z * 2) / 2]; }
function add(o, what) { const auto = !o.pos; o.id = nextId++; o.rot = o.rot || [0, 0, 0]; o.scl = o.scl || [1, 1, 1]; o.pos = o.pos || spot(); proj.objects.push(o); const L = build(o);
  if (auto) { /* vật mới không chồng lên vật đã có: dời sang bên cho tới chỗ trống */ const others = [...live.values()].filter(x => x !== L).map(x => new THREE.Box3().setFromObject(x.root)); const x0 = o.pos[0], w = new THREE.Box3().setFromObject(L.root).getSize(new THREE.Vector3()).x, stp = Math.max(.9, Math.min(w * .55, 14)); for (let i = 0; i < 40; i++) { const b = new THREE.Box3().setFromObject(L.root).expandByScalar(-.05); if (!others.some(q => q.intersectsBox(b))) break; o.pos[0] = +(x0 + stp * (i % 2 ? -1 : 1) * Math.ceil((i + 1) / 2)).toFixed(2); place(L); } }
  select(o.id); commit(what); }
function update(id, ch) { const L = live.get(id); if (!L) return; Object.assign(L.obj, ch); if ('opts' in ch || 'side' in ch || 'kit' in ch) build(L.obj); else place(L); select(id); commit('Sửa ' + L.obj.name); }
$$('[data-add]').forEach(b => b.onclick = () => { const k = b.dataset.add;
  if (PRIM[k]) { const p = spot(); p[1] = groundY(k); add({ kind: 'prim', prim: k, name: PRIM_VI[k], color: '#9a958c', pos: p }, 'Thêm ' + PRIM_VI[k]); return; }
  const opts = { house: { style: houseStyleFor('de', proj.era), floors: 1, damage: 0, seed: 7 }, village: { style: houseStyleFor('de', proj.era), n: 6, spread: 40, damage: .3, seed: 21 }, bridge: { type: 'stone', span: 20, width: 5.5, broken: false, waterY: -.3, bedY: -2, seed: 3 }, bunker: { kind: 'pillbox', damage: .2, seed: 5 }, fortress: { era: proj.era, damage: .4, seed: 9 }, tank: { nation: 'us', dirt: 1 }, fighter: { nation: 'us' }, bomber: { nation: 'us' }, helicopter: { nation: 'us' }, jet: { nation: 'us' }, destroyer: { nation: 'us' }, patrol_boat: { nation: 'us' }, landing_craft: { nation: 'us' }, sampan: {}, aa: { seed: 1 }, tree: { kind: 'broad', seed: 2 }, forest: { kind: 'broad', n: 24, spread: 30, seed: 4 }, rock: { seed: 3 }, sandbags: { len: 6, rows: 3, seed: 3 } }[k];
  if (k === 'river') { const p = spot(); p[1] = .03; add({ kind: 'prim', prim: 'plane', name: 'Dòng sông', color: '#3f5e66', water: true, scl: [90, 1, 14], pos: p }, 'Thêm dòng sông'); return; }
  add({ kind: 'build', build: k, name: BUILD_VI[k], opts }, 'Thêm ' + BUILD_VI[k]); });
// ---- dựng bằng mô tả: mỗi câu thành một bước, mỗi bước là đúng thao tác «Thêm» ở trên nên dựng xong vẫn sửa tay được từng vật
const V1 = new THREE.Vector3(), V2 = new THREE.Vector3();
const boxOf = ids => { const b = new THREE.Box3(); for (const id of ids) { const L = live.get(id); if (L) b.expandByObject(L.root); } return b; };
const deckOf = op => ({ stone: 2.6, steel: 1.3, wood: 1.1, pontoon: .2 }[op && op.type] ?? 1.3);
function runDesc(text) { const P = parseScene(text); if (!P.steps.some(x => x.do !== 'note')) { hint('Chưa nhận ra vật nào trong mô tả. Thử viết như: «3 lính Đức đứng gác cạnh cầu».'); return P; }
  if (P.era) proj.era = P.era; const t0 = orbit.target, base = [Math.round(t0.x), 0, Math.round(t0.z)]; batching = true;
  try { for (const st of P.steps) { st.ids = []; if (st.do === 'note') continue;
    let anchor = null, y = 0; const nb = st.near != null && P.steps[st.near].ids && P.steps[st.near].ids.length ? boxOf(P.steps[st.near].ids) : null;
    const nearBridge = nb && P.steps[st.near].build === 'bridge' && (st.rel === 'beside' || st.rel === 'front');
    if (nearBridge) { const c = nb.getCenter(V1); anchor = [c.x + 4, 0, nb.max.z + 1.5]; }
    else if (nb) { const c = nb.getCenter(V1); anchor = [c.x, 0, c.z]; if (st.rel === 'front') anchor[2] = nb.max.z + 2.5; else if (st.rel === 'behind') anchor[2] = nb.min.z - 1.6; else if (st.rel === 'beside') anchor[0] = nb.max.x + 2.5; else if (st.rel === 'on') y = P.steps[st.near].build === 'bridge' ? deckOf(P.steps[st.near].opts) : nb.max.y; }
    else { const W = { far: [0, -45], left: [-18, 0], right: [18, 0], front: [0, 9], behind: [0, -16], center: [0, 0] }[st.where]; if (W) anchor = [base[0] + W[0], 0, base[2] + W[1]]; }
    if (st.do === 'build' && AIR[st.build]) { y = AIR[st.build]; if (!anchor) anchor = [base[0], 0, base[2] - 10]; }
    const n = Math.max(1, st.n || 1), name = BUILD_VI[st.build] || PRIM_VI[st.prim] || 'Vật';
    for (let i = 0; i < n; i++) { let o;
      if (st.do === 'char') { const p = PRESETS.find(q => q.side === st.side && q.role === st.role) || PRESETS.find(q => q.side === st.side) || PRESETS[2]; const era = st.era || p.era || ERA_OF(st.side);
        o = { kind: 'char', name: `${p.name.replace(/ \d{4}$/, '')}${n > 1 ? ' ' + (i + 1) : ''}`, side: st.side, era, role: st.role, skin: st.side === 'vn' || st.side === 'jp' ? 'olive' : 'fair', height: 1.72 + ((i * 37) % 9) / 100, build: 1, kit: {}, keys: [{ t: 0, pose: st.pose && POSE_LIST.includes(st.pose) ? st.pose : st.role === 'officer' ? 'stand' : 'hold_rifle', x: 0, z: 0, ry: 0 }] }; }
      else if (st.do === 'build') o = { kind: 'build', build: st.build, name: n > 1 ? `${name} ${i + 1}` : name, opts: { ...st.opts, seed: (st.opts.seed || 1) + i } };
      else o = { kind: 'prim', prim: st.prim, name: st.water ? st.say : (n > 1 ? `${name} ${i + 1}` : name), color: st.color, water: !!st.water, scl: st.scl.slice() };
      if (anchor || i > 0) { const a = anchor || st._p, cols = st.do === 'char' ? Math.min(n, 5) : n, sp = st.do === 'char' ? 1.5 : Math.max(4, boxOf(st.ids.slice(0, 1)).getSize(V2).x + 3), c = i % cols, r = Math.floor(i / cols);
        o.pos = [+(a[0] + (c - (cols - 1) / 2) * sp).toFixed(2), y + (st.do === 'prim' ? (st.water ? .03 : groundY(st.prim) * st.scl[1]) : 0), +(a[2] - r * 1.6).toFixed(2)]; }
      else if (st.do === 'prim') { o.pos = spot(); o.pos[1] = st.water ? .03 : groundY(st.prim) * st.scl[1]; }
      add(o, ''); st.ids.push(o.id); if (i === 0 && !anchor) st._p = o.pos.slice(); }
    /* «bên trái», «phía xa»…: đẩy cả nhóm theo hướng đó tới khi không đè lên vật khác; không đứng giữa sông (trừ tàu thuyền). Không nói chỗ thì xếp dần về phía máy quay. */
    const boat = st.do === 'build' && /destroyer|patrol_boat|landing_craft|sampan/.test(st.build), air = st.do === 'build' && AIR[st.build];
    let DIR = { left: [-1, 0], right: [1, 0], far: [0, -1], behind: [0, -1], front: [0, 1] }[st.where] || (st.near == null && !anchor ? [0, 1] : null);
    if (!air && !st.water && !(st.near != null && (st.rel === 'on' || st.rel === 'over')) && (DIR || !boat)) { const mine = new Set(st.ids), flat = b => { b.min.y = -1; b.max.y = 1; return b; };
      const solid = proj.objects.filter(o => !mine.has(o.id) && !o.water && !(o.kind === 'build' && AIR[o.build])).map(o => flat(boxOf([o.id]))), wet = boat ? [] : proj.objects.filter(o => o.water && !mine.has(o.id)).map(o => flat(boxOf([o.id])));
      const move = d => { for (const id of st.ids) { const L = live.get(id); L.obj.pos[0] = +(L.obj.pos[0] + d[0] * 3).toFixed(2); L.obj.pos[2] = +(L.obj.pos[2] + d[1] * 3).toFixed(2); place(L); L.root.updateMatrixWorld(true); } };
      const hit = list => { const b = flat(boxOf(st.ids)); return list.find(q => q.intersectsBox(b)); };
      if (DIR && st.near == null) for (let k = 0; k < 60 && hit(solid); k++) move(DIR);
      for (let k = 0; k < 40; k++) { const w = hit(wet); if (!w) break; const c = boxOf(st.ids).getCenter(V1), wc = w.getCenter(V2), sx = w.max.x - w.min.x, sz = w.max.z - w.min.z; move(sz < sx ? [0, c.z >= wc.z ? 1 : -1] : [c.x >= wc.x ? 1 : -1, 0]); }
      if (DIR && st.near == null) for (let k = 0; k < 60 && hit(solid); k++) move(DIR); }
    if (st.do === 'char' && st.charge) for (const id of st.ids) { const L = live.get(id); if (L) { const T0 = T; T = 0; applySeq(L.obj, SEQS()[0]); T = T0; } } } }
  finally { batching = false; }
  proj.steps = (proj.steps || []).concat([{ text, at: new Date().toISOString(), steps: P.steps.map(x => ({ say: x.say, ids: x.ids || [], note: x.do === 'note' })) }]);
  select(null); refreshChars(); refreshAnim(); drawRuler(); commit(`Dựng theo mô tả: ${text.length > 70 ? text.slice(0, 70) + '…' : text}`); refreshSteps(); hint(`Đã dựng ${P.steps.filter(x => x.do !== 'note').length} bước. Bấm một bước để chọn vật của bước đó, rồi sửa như làm tay.`); return P; }
function refreshSteps() { const B = $('#stepList'); if (!B) return; const ok = id => proj.objects.some(o => o.id === id), runs = (proj.steps || []).slice(-4).reverse();
  B.innerHTML = runs.map((r, ri) => `<div class="run"><div class="note">«${r.text.length > 90 ? r.text.slice(0, 90) + '…' : r.text}»</div>${r.steps.map((x, i) => x.note ? `<div class="stepnote">${x.say}</div>` : `<div class="step"><button data-st="${ri}:${i}" ${x.ids.some(ok) ? '' : 'disabled'}>${i + 1}. ${x.say}</button><button data-sx="${ri}:${i}" data-tip="Xóa vật của bước này">✕</button></div>`).join('')}</div>`).join('');
  const get = v => { const [a, b] = v.split(':').map(Number); return runs[a].steps[b]; };
  $$('#stepList [data-st]').forEach(b => b.onclick = () => { const x = get(b.dataset.st), id = x.ids.find(ok); if (id != null) { select(id); const c = boxOf(x.ids.filter(ok)).getCenter(V1); orbit.target.copy(c); } });
  $$('#stepList [data-sx]').forEach(b => b.onclick = () => { const x = get(b.dataset.sx); for (const id of x.ids) { const L = live.get(id); if (L) { scene.remove(L.root); live.delete(id); } } proj.objects = proj.objects.filter(o => !x.ids.includes(o.id)); select(null); commit('Xóa bước: ' + x.say); refreshSteps(); refreshChars(); }); }
$('#descGo').onclick = () => { const t = $('#descIn').value.trim(); if (!t) return hint('Gõ vài câu mô tả cảnh trước, ví dụ: «Một cây cầu đá bắc qua sông. 3 lính Đức đứng gác cạnh cầu».'); runDesc(t); };

// ---- mẫu: vật làm tay lưu lại thành chuỗi thao tác «Thêm», dùng lại ở chỗ khác hoặc dự án khác
const myRecipes = () => { let m = []; try { m = JSON.parse(localStorage.getItem('l3s_recipes') || '[]'); } catch (e) { } for (const q of (proj.recipes || [])) if (!m.some(x => x.name === q.name)) m.push(q); return m; };
function saveRecipe(name, objs) { if (!objs.length) return hint('Chưa có vật nào để lưu.'); const c = objs.reduce((a, o) => [a[0] + o.pos[0] / objs.length, a[1] + o.pos[2] / objs.length], [0, 0]);
  const r = { name, objs: objs.map(o => { const q = JSON.parse(JSON.stringify(o)); delete q.id; q.pos = [+(o.pos[0] - c[0]).toFixed(2), o.pos[1], +(o.pos[2] - c[1]).toFixed(2)]; return q; }) };
  if (r.objs.some(o => o.kind === 'glb')) r.assets = Object.fromEntries(r.objs.filter(o => o.kind === 'glb').map(o => [o.asset, proj.assets[o.asset]]));
  const m = myRecipes().filter(x => x.name !== name); m.push(r); try { localStorage.setItem('l3s_recipes', JSON.stringify(m)); } catch (e) { hint('Mẫu quá lớn để lưu trong máy, đã lưu vào dự án này.'); } proj.recipes = m; commit(`Lưu mẫu «${name}»`); refreshRecipes(); hint(`Đã lưu mẫu «${name}» (${objs.length} vật).`); }
function useRecipe(r) { const t0 = orbit.target; batching = true; let first = null; try { if (r.assets) Object.assign(proj.assets, r.assets); for (const q of r.objs) { const o = JSON.parse(JSON.stringify(q)); o.pos = [+(t0.x + q.pos[0]).toFixed(2), q.pos[1], +(t0.z + q.pos[2]).toFixed(2)]; add(o, ''); if (first == null) first = o.id; } } finally { batching = false; }
  select(first); commit(`Dùng mẫu «${r.name}»`); refreshChars(); }
function refreshRecipes() { const B = $('#recipeList'); if (!B) return; const m = myRecipes(); B.innerHTML = m.length ? m.map((r, i) => `<button data-rc="${i}" data-tip="Thêm cả mẫu vào chỗ đang nhìn">⭐ ${r.name} (${r.objs.length})</button>`).join('') : '<div class="empty">Chưa có mẫu nào.</div>'; $$('#recipeList [data-rc]').forEach(b => b.onclick = () => useRecipe(myRecipes()[+b.dataset.rc])); }
$('#recSel').onclick = () => { const L = sel != null && live.get(sel); if (!L) return hint('Chọn một vật trước.'); saveRecipe(($('#recName').value || '').trim() || L.obj.name, [L.obj]); };
$('#recAll').onclick = () => saveRecipe(($('#recName').value || '').trim() || proj.name, proj.objects);
for (const p of PRESETS) { const b = document.createElement('button'); b.innerHTML = `<span class="i">🪖</span>${p.name}`; b.dataset.tip = 'Thêm một người theo mẫu này, rồi chỉnh vóc dáng, mặt, quân phục ở cột phải'; b.onclick = () => addChar(p); $('#charPresets').append(b); }
function addChar(p, tpl) { const era = p.era || ERA_OF(p.side); add({ kind: 'char', name: p.name, side: p.side, era, role: p.role || 'soldier', skin: 'fair', height: 1.78, build: 1, kit: {}, keys: [{ t: 0, pose: p.role === 'officer' ? 'stand' : 'hold_rifle', x: 0, z: 0, ry: 0 }], ...(tpl || {}) }, 'Thêm người: ' + p.name); }
$('#bImport').onclick = () => $('#fImport').click();
$('#fImport').onchange = async e => { const f = e.target.files[0]; if (!f) return; const buf = new Uint8Array(await f.arrayBuffer()); let s = ''; for (let i = 0; i < buf.length; i += 32768) s += String.fromCharCode(...buf.subarray(i, i + 32768)); const id = 'a' + Date.now(); proj.assets[id] = btoa(s); add({ kind: 'glb', asset: id, name: f.name.replace(/\.(glb|gltf)$/i, '') }, 'Nhập mô hình ' + f.name); e.target.value = ''; };

// ---- chọn, kéo, xoay, phóng to trong khung hình
const ray = new THREE.Raycaster(), mouse = new THREE.Vector2(); let box = null, drag = null;
function pick(ev) { const r = renderer.domElement.getBoundingClientRect(); mouse.set((ev.clientX - r.left) / r.width * 2 - 1, -(ev.clientY - r.top) / r.height * 2 + 1); ray.setFromCamera(mouse, cam); return ray; }
function select(id) { sel = id; selKey = -1; if (box) { scene.remove(box); box = null; } const L = id != null && live.get(id); if (L) { box = new THREE.BoxHelper(L.root, 0xe0a54a); scene.add(box); } showProps(); drawRuler(); }
renderer.domElement.addEventListener('pointerdown', ev => { if (ev.button !== 0) return; const r = pick(ev), roots = [...live.values()].map(L => L.root), hit = r.intersectObjects(roots, true)[0];
  drag = { x: ev.clientX, y: ev.clientY, hit, moved: false };
  if (hit && tool !== 'select' && hit.object.userData.sid === sel) { orbit.enabled = false; const L = live.get(sel); drag.start = { pos: L.obj.pos.slice(), rot: L.obj.rot.slice(), scl: L.obj.scl.slice() }; drag.plane = new THREE.Plane(new THREE.Vector3(0, 1, 0), -L.obj.pos[1]); drag.p0 = r.ray.intersectPlane(drag.plane, new THREE.Vector3()); } });
addEventListener('pointermove', ev => { if (!drag) return; if (Math.hypot(ev.clientX - drag.x, ev.clientY - drag.y) > 3) drag.moved = true; if (!drag.start) return; const L = live.get(sel), o = L.obj, dx = ev.clientX - drag.x, dy = ev.clientY - drag.y;
  if (tool === 'move') { if (ev.shiftKey) o.pos[1] = Math.max(0, drag.start.pos[1] - dy * .02); else { const p = pick(ev).ray.intersectPlane(drag.plane, new THREE.Vector3()); if (p && drag.p0) { o.pos[0] = +(drag.start.pos[0] + p.x - drag.p0.x).toFixed(2); o.pos[2] = +(drag.start.pos[2] + p.z - drag.p0.z).toFixed(2); } } if (o.kind === 'char' && o.keys[0]) { } }
  else if (tool === 'rotate') o.rot[1] = +(drag.start.rot[1] + dx * .012).toFixed(3);
  else if (tool === 'scale') { const k = Math.max(.05, Math.exp(-dy * .006)); o.scl = drag.start.scl.map(v => +(v * k).toFixed(3)); if (o.kind === 'prim') o.pos[1] = +(groundY(o.prim) * o.scl[1]).toFixed(3); }
  place(L); box && box.update(); showProps(true); });
addEventListener('pointerup', () => { if (!drag) return; const d = drag; drag = null; orbit.enabled = true;
  if (d.start) { if (d.moved) commit({ move: 'Di chuyển', rotate: 'Xoay', scale: 'Đổi cỡ' }[tool] + ' ' + live.get(sel).obj.name); return; }
  if (!d.moved) select(d.hit ? d.hit.object.userData.sid : null); });
$$('[data-tool]').forEach(b => b.onclick = () => { tool = b.dataset.tool; $$('[data-tool]').forEach(x => x.classList.toggle('on', x === b)); hint({ select: 'Bấm để chọn. Kéo nền để xoay góc nhìn, lăn chuột để phóng to.', move: 'Kéo vật đang chọn để dời chỗ. Giữ Shift để nâng lên hạ xuống.', rotate: 'Kéo vật đang chọn sang trái, phải để xoay.', scale: 'Kéo vật đang chọn lên, xuống để phóng to, thu nhỏ.' }[tool]); });
$('#bDup').onclick = () => { const L = sel != null && live.get(sel); if (!L) return hint('Hãy chọn một vật trước.'); const o = JSON.parse(JSON.stringify(L.obj)); o.pos[0] += 1.5; o.name += ' (bản sao)'; delete o.id; add(o, 'Nhân đôi ' + L.obj.name); };
$('#bDel').onclick = () => { const L = sel != null && live.get(sel); if (!L) return hint('Hãy chọn một vật trước.'); scene.remove(L.root); live.delete(sel); proj.objects = proj.objects.filter(o => o.id !== sel); const n = L.obj.name; select(null); commit('Xóa ' + n); refreshChars(); };
$('#bFocus').onclick = () => { const L = sel != null && live.get(sel); if (!L) return; const b = new THREE.Box3().setFromObject(L.root), c = b.getCenter(new THREE.Vector3()), s = b.getSize(new THREE.Vector3()).length(); orbit.target.copy(c); cam.position.copy(c).add(new THREE.Vector3(1, .6, 1.4).normalize().multiplyScalar(Math.max(3, s * 1.3))); };
$('#bUndo').onclick = undo; $('#bRedo').onclick = redo;
addEventListener('keydown', e => { if (/INPUT|SELECT|TEXTAREA/.test(document.activeElement.tagName)) return; if (e.ctrlKey && e.key === 'z') undo(); else if (e.ctrlKey && e.key === 'y') redo(); else if (e.key === 'Delete') $('#bDel').click(); });

// ---- cột phải: thuộc tính của vật đang chọn (cơ bản: thanh kéo, lựa chọn; nâng cao: thêm số chính xác)
const opt = (list, cur, vi = {}) => list.map(v => `<option value="${v}"${v === cur ? ' selected' : ''}>${vi[v] || v}</option>`).join('');
function field(label, html, adv) { return `<div class="${adv ? 'adv' : ''}"><label class="f">${label}</label>${html}</div>`; }
function showProps(onlyNums) {
  const L = sel != null && live.get(sel), P = $('#props'); if (!L) { P.innerHTML = '<div class="empty">Chưa chọn gì. Bấm vào một vật trong khung hình, hoặc thêm vật từ cột bên trái.</div>'; return; }
  const o = L.obj; if (onlyNums) { for (const [k, i] of [['pos', 0], ['pos', 1], ['pos', 2]]) { const e = $(`#n_${k}${i}`); if (e) e.value = o[k][i]; } const r = $('#n_ry'); if (r) r.value = Math.round(o.rot[1] * 57.3); return; }
  let h = `<label class="f">Tên</label><input id="pName" value="${o.name.replace(/"/g, '&quot;')}">`;
  if (o.kind === 'shape') h += `<button id="pShapeEdit" class="wide">🛠 Sửa hình này trong Xưởng vẽ</button>`;
  if (o.kind === 'prim') h += field('Màu', `<input type="color" id="pColor" value="${o.color}">`) + field('Vân bề mặt', `<select id="pTex"><option value="">Màu trơn</option>${opt(TEX, o.tex, TEX_VI)}</select>`) + field('Độ bóng kim loại', `<input type="range" id="pMetal" min="0" max="1" step=".05" value="${o.metal || 0}">`);
  if (o.kind === 'build') { const p = o.opts;
    if (o.build === 'house' || o.build === 'village') h += field('Kiểu nhà', `<select data-o="style">${opt(['euro_brick', 'euro_stone', 'plaster', 'timber', 'viet_tile', 'viet_thatch'], p.style, { euro_brick: 'Nhà gạch châu Âu', euro_stone: 'Nhà đá châu Âu', plaster: 'Nhà trát vữa', timber: 'Nhà khung gỗ', viet_tile: 'Nhà ngói Việt', viet_thatch: 'Nhà tranh Việt' })}</select>`);
    if (o.build === 'house') h += field('Số tầng', `<input type="range" data-o="floors" min="1" max="3" step="1" value="${p.floors}">`);
    if (o.build === 'village') h += field('Số nhà', `<input type="range" data-o="n" min="2" max="16" step="1" value="${p.n}">`);
    if (o.build === 'bridge') h += field('Loại cầu', `<select data-o="type">${opt(['steel', 'stone', 'wood', 'pontoon'], p.type, { steel: 'Cầu sắt', stone: 'Cầu vòm đá', wood: 'Cầu gỗ', pontoon: 'Cầu phao' })}</select>`) + field('Chiều dài (m)', `<input type="range" data-o="span" min="8" max="60" step="1" value="${p.span}">`) + field('Cầu bị đánh sập', `<select data-o="broken">${opt(['false', 'true'], String(p.broken), { false: 'Còn nguyên', true: 'Sập nhịp giữa' })}</select>`);
    if (o.build === 'bunker') h += field('Loại', `<select data-o="kind">${opt(['pillbox', 'casemate', 'dugout'], p.kind, { pillbox: 'Lô cốt tròn', casemate: 'Ụ pháo bê tông', dugout: 'Hầm gỗ đất' })}</select>`);
    if (o.build === 'fortress') h += field('Thời kỳ', `<select data-o="era">${opt(['ww2', 'ww1', 'medieval', 'ancient'], p.era, { ww2: 'Thế chiến 2', ww1: 'Thế chiến 1', medieval: 'Trung cổ', ancient: 'Cổ đại' })}</select>`);
    if (VEH_NAT[o.build]) h += field('Nước', `<select data-o="nation">${opt(VEH_NAT[o.build], p.nation, Object.fromEntries(VEH_NAT[o.build].map(s => [s, (NAT[s] || [s])[0]])))}</select>`);
    if (o.build === 'tree' || o.build === 'forest') h += field('Loại cây', `<select data-o="kind">${opt(['broad', 'pine', 'palm'], p.kind, { broad: 'Cây lá rộng', pine: 'Cây thông', palm: 'Cây dừa, cọ' })}</select>`);
    if (o.build === 'forest') h += field('Số cây', `<input type="range" data-o="n" min="4" max="80" step="1" value="${p.n}">`) + field('Rộng (m)', `<input type="range" data-o="spread" min="8" max="120" step="1" value="${p.spread}">`);
    if (o.build === 'sandbags') h += field('Dài (m)', `<input type="range" data-o="len" min="1" max="20" step=".5" value="${p.len}">`) + field('Số lớp', `<input type="range" data-o="rows" min="1" max="6" step="1" value="${p.rows}">`);
    if ('damage' in p) h += field('Mức hư hại', `<input type="range" data-o="damage" min="0" max="1" step=".05" value="${p.damage}">`);
    h += field('Biến thể (đổi để ra hình khác)', `<input type="range" data-o="seed" min="1" max="99" step="1" value="${p.seed || 1}">`); }
  if (o.kind === 'char') { const sides = Object.keys(NAT), k = o.kit || {};
    h += field('Nước', `<select id="cSide">${opt(sides, o.side, Object.fromEntries(sides.map(s => [s, NAT[s][0]])))}</select>`) + field('Thời kỳ', `<select id="cEra">${opt(['ww2', 'vietnam'], o.era, { ww2: 'Thế chiến 2', vietnam: 'Chiến tranh Việt Nam' })}</select>`) + field('Vai', `<select id="cRole">${opt(['soldier', 'officer', 'medic'], o.role, ROLE_VI)}</select>`)
      + field('Chiều cao: ' + o.height.toFixed(2) + ' m', `<input type="range" id="cH" min="1.55" max="1.95" step=".01" value="${o.height}">`) + field('Vóc người (gầy ↔ to)', `<input type="range" id="cB" min=".85" max="1.2" step=".01" value="${o.build}">`) + field('Màu da', `<select id="cSkin">${opt(Object.keys(SKIN_VI), o.skin, SKIN_VI)}</select>`)
      + field('Mũ', `<select data-k="head"><option value="">Theo nước, thời kỳ</option>${opt([...allOf('heads'), 'peaked'], k.head, HEAD_VI)}</select>`) + field('Súng', `<select data-k="gun"><option value="">Theo nước, thời kỳ</option>${opt(allOf('guns'), k.gun, GUN_VI)}</select>`) + field('Ba lô', `<select data-k="pack"><option value="">Theo nước, thời kỳ</option>${opt(allOf('packs'), k.pack, PACK_VI)}</select>`)
      + `<div style="margin-top:10px"><button id="cSaveLib" data-tip="Lưu người này vào thư viện để dùng cho các tập sau">⭐ Lưu vào thư viện nhân vật</button></div>`; }
  h += `<h4>Vị trí</h4>` + field('', `<div class="xyz">${[0, 1, 2].map(i => `<input type="number" step=".1" id="n_pos${i}" value="${o.pos[i]}">`).join('')}</div>`, true) + field('Hướng (độ)', `<input type="number" step="5" id="n_ry" value="${Math.round(o.rot[1] * 57.3)}">`, true) + `<p class="note">Dùng công cụ Di chuyển, Xoay, To nhỏ ở cột trái để kéo trực tiếp trong khung hình.</p>`;
  P.innerHTML = h;
  const ch = (fn, what, rebuild = true) => e => { fn(e.target.value); if (rebuild) build(o); else place(L); select(o.id); commit(what + ' ' + o.name); };
  $('#pName').onchange = e => { o.name = e.target.value || o.name; commit('Đổi tên'); refreshChars(); };
  if ($('#pShapeEdit')) $('#pShapeEdit').onclick = () => { /* Tạo hình đã gộp vào Xưởng vẽ: hình cũ mở thành chuỗi bước để sửa bằng cùng bộ công cụ */ try { localStorage.setItem('live3d.openShapeInWorkshop', JSON.stringify(o.spec || {})); } catch { } $('#bWorkshop').click(); };
  if (o.kind === 'prim') { $('#pColor').oninput = e => { o.color = e.target.value; L.root.children[0].material.color.set(o.color); }; $('#pColor').onchange = () => commit('Đổi màu ' + o.name); $('#pTex').onchange = ch(v => { o.tex = v || null; if (v) o.color = '#ffffff'; }, 'Đổi vân'); $('#pMetal').onchange = ch(v => { o.metal = +v; }, 'Đổi độ bóng'); }
  $$('#props [data-o]').forEach(e => e.onchange = ch(v => { o.opts[e.dataset.o] = e.dataset.o === 'broken' ? v === 'true' : (isNaN(+v) || e.tagName === 'SELECT' ? v : +v); }, 'Chỉnh'));
  if (o.kind === 'char') { $('#cSide').onchange = ch(v => { o.side = v; o.era = ERA_OF(v); }, 'Đổi nước'); $('#cEra').onchange = ch(v => { o.era = v; }, 'Đổi thời kỳ'); $('#cRole').onchange = ch(v => { o.role = v; }, 'Đổi vai'); $('#cH').onchange = ch(v => { o.height = +v; }, 'Đổi chiều cao'); $('#cB').onchange = ch(v => { o.build = +v; }, 'Đổi vóc người'); $('#cSkin').onchange = ch(v => { o.skin = v; }, 'Đổi màu da');
    $$('#props [data-k]').forEach(e => e.onchange = ch(v => { o.kit = { ...(o.kit || {}), [e.dataset.k]: v }; }, 'Đổi trang bị'));
    $('#cSaveLib').onclick = () => { const lib = JSON.parse(localStorage.getItem('l3s_chars') || '[]'), t = { name: o.name, side: o.side, era: o.era, role: o.role, skin: o.skin, height: o.height, build: o.build, kit: o.kit, savedAt: new Date().toISOString() }; lib.push(t); localStorage.setItem('l3s_chars', JSON.stringify(lib)); proj.history.push({ at: t.savedAt, what: 'Lưu nhân vật vào thư viện: ' + o.name }); refreshChars(); hint('Đã lưu ' + o.name + ' vào thư viện nhân vật.'); }; }
  for (const i of [0, 1, 2]) { const e = $(`#n_pos${i}`); if (e) e.onchange = ch(v => { o.pos[i] = +v; }, 'Dời', false); }
  const ry = $('#n_ry'); if (ry) ry.onchange = ch(v => { o.rot[1] = +v / 57.3; }, 'Xoay', false);
}

// ---- thư viện nhân vật
function refreshChars() { const lib = JSON.parse(localStorage.getItem('l3s_chars') || '[]'), here = proj.objects.filter(o => o.kind === 'char');
  let h = '<h4>Trong cảnh này</h4>' + (here.length ? here.map(o => `<button data-sel="${o.id}">🧍 ${o.name}</button>`).join('') : '<div class="empty">Chưa có người. Thêm từ mục Thêm › Người.</div>');
  h += '<h4>Thư viện của bạn</h4>' + (lib.length ? lib.map((t, i) => `<button data-lib="${i}" data-tip="Thêm người này vào cảnh">⭐ ${t.name}</button>`).join('') : '<div class="empty">Chưa lưu nhân vật nào.</div>');
  $('#charList').innerHTML = h; $$('#charList [data-sel]').forEach(b => b.onclick = () => select(+b.dataset.sel)); $$('#charList [data-lib]').forEach(b => b.onclick = () => { const t = lib[+b.dataset.lib]; addChar({ name: t.name, side: t.side, era: t.era, role: t.role }, { skin: t.skin, height: t.height, build: t.build, kit: t.kit }); }); }

// ---- động tác: khung khóa theo thời gian cho người đang chọn
function charSel() { const L = sel != null && live.get(sel); return L && L.obj.kind === 'char' ? L : null; }
function refreshAnim() { const L = charSel(), P = $('#animPane'); if (!L) { P.innerHTML = '<div class="empty">Chọn một người để đặt động tác.</div>'; return; }
  const o = L.obj; let h = `<h4>${o.name}: động tác</h4><p class="note">Chọn động tác rồi bấm «Đặt khung khóa» ở thời điểm muốn. Người sẽ đi từ chỗ này tới chỗ khung khóa sau.</p>`;
  const ck = curKey(o); h += `<label class="f">Động tác lúc ${T.toFixed(1)} giây: <b>${poseName(ck.pose)}</b></label><p class="note">Bấm một động tác để đặt khung khóa ở thời điểm này.</p>`
    + poseGroups().map(([g, ps]) => `<details class="pg"${g === 'Khác' ? '' : ' open'}><summary>${g} (${ps.length})</summary><div class="poses">${ps.map(p => `<button data-pose="${p}" class="${p === ck.pose ? 'on' : ''}" data-tip="${p}">${poseName(p)}</button>`).join('')}</div></details>`).join('')
    + `<label class="f">Chuyển sang động tác này</label><select id="aBlend">${BLENDS.map(([v, n]) => `<option value="${v}"${Math.abs((ck.blend ?? .3) - v) < .01 ? ' selected' : ''}>${n} (${v} giây)</option>`).join('')}</select>`;
  h += `<h4>Chuỗi động tác có sẵn</h4><p class="note">Đặt cả chuỗi bắt đầu từ ${T.toFixed(1)} giây, đi theo hướng người đang quay mặt.</p><div class="poses">${SEQS().map((q, i) => `<button data-seq="${i}">▶ ${q.name}</button>`).join('')}</div>`
    + (myMoves().length ? `<h4>Chuỗi của bạn</h4><div class="poses">${myMoves().map((q, i) => `<button data-my="${i}">⭐ ${q.name}</button>`).join('')}</div>` : '')
    + `<div class="row2"><input id="aSeqName" placeholder="Tên chuỗi, ví dụ: Xung phong"><button id="aSeqSave" data-tip="Lưu toàn bộ khung khóa của người này thành chuỗi dùng lại cho người khác">Lưu chuỗi</button></div>`;
  h += '<h4>Các khung khóa</h4>' + o.keys.map((k, i) => `<button data-k="${i}" class="${i === selKey ? 'on' : ''}">◆ ${k.t.toFixed(1)} giây: ${poseName(k.pose)}</button>`).join('') + (o.keys.length > 1 ? `<div style="margin-top:6px"><button id="aDelKey">Xóa khung khóa đang chọn</button></div>` : '');
  const kk = o.keys.find(x => Math.abs(x.t - T) < .05), cur = (kk && kk.bones && kk.bones[jointSel]) || bonesAt(o, T)[jointSel] || [0, 0, 0], J = JOINTS.find(j => j[0] === jointSel);
  h += `<h4>Chỉnh từng bộ phận lúc ${T.toFixed(1)} giây</h4><p class="note">Chọn bộ phận rồi kéo thanh. Dáng đã chỉnh được lưu vào khung khóa ở thời điểm này và chuyển mượt sang khung khóa sau.</p><div class="joints">${JOINTS.map(j => `<button data-j="${j[0]}" class="${j[0] === jointSel ? 'on' : ''}">${j[1]}</button>`).join('')}</div>`
    + J[2].map(([ax, lab]) => `<label class="f">${lab}: <b id="jv_${ax}">${Math.round(cur[AX[ax]] * 57.3)}°</b></label><input type="range" data-ax="${ax}" min="-120" max="120" step="1" value="${Math.round(cur[AX[ax]] * 57.3)}">`).join('')
    + `<div style="margin-top:6px"><button id="aZero">Trả bộ phận này về dáng gốc</button></div>`;
  P.innerHTML = `<div class="list">${h}</div>`;
  $$('#animPane [data-j]').forEach(b => b.onclick = () => { jointSel = b.dataset.j; refreshAnim(); });
  const keyHere = () => { let k = o.keys.find(x => Math.abs(x.t - T) < .05); if (!k) { const st = posAt(o, T); k = { t: +T.toFixed(2), pose: curKey(o).pose, x: st.x, z: st.z, ry: curKey(o).ry || 0 }; o.keys.push(k); o.keys.sort((a, b) => a.t - b.t); } k.bones = k.bones || {}; if (!k.bones[jointSel]) k.bones[jointSel] = (bonesAt(o, T)[jointSel] || [0, 0, 0]).slice(); return k; };
  $$('#animPane [data-ax]').forEach(r => { r.oninput = () => { const k = keyHere(), ax = r.dataset.ax; k.bones[jointSel][AX[ax]] = +r.value / 57.3; $('#jv_' + ax).textContent = r.value + '°'; drawRuler(); };
    r.onchange = () => { commit(`Chỉnh ${J[1].toLowerCase()} lúc ${T.toFixed(1)} giây (${o.name})`); }; });
  $('#aZero').onclick = () => { const k = o.keys.find(x => Math.abs(x.t - T) < .05); if (k && k.bones) { k.bones[jointSel] = [0, 0, 0]; commit(`Trả ${J[1].toLowerCase()} về dáng gốc (${o.name})`); refreshAnim(); } };
  $$('#animPane [data-pose]').forEach(b => b.onclick = () => setKey(o, b.dataset.pose));
  $('#aBlend').onchange = e => { let k = o.keys.find(x => Math.abs(x.t - T) < .05) || curKey(o); k.blend = +e.target.value; commit(`Chuyển động tác ${BLENDS.find(b => b[0] === k.blend)[1].toLowerCase()} lúc ${k.t.toFixed(1)} giây (${o.name})`); };
  $$('#animPane [data-seq]').forEach(b => b.onclick = () => applySeq(o, SEQS()[+b.dataset.seq]));
  $$('#animPane [data-my]').forEach(b => b.onclick = () => applySeq(o, myMoves()[+b.dataset.my]));
  $('#aSeqSave').onclick = () => { const n = ($('#aSeqName').value || '').trim() || `Chuỗi của ${o.name}`; const m = myMoves().filter(q => q.name !== n); m.push(seqOf(o, n)); localStorage.setItem('l3s_moves', JSON.stringify(m)); proj.moves = m; commit(`Lưu chuỗi động tác «${n}»`); hint(`Đã lưu chuỗi «${n}». Chọn người khác rồi bấm nó trong «Chuỗi của bạn».`); refreshAnim(); };
  $$('#animPane [data-k]').forEach(b => b.onclick = () => { selKey = +b.dataset.k; T = o.keys[selKey].t; refreshAnim(); drawRuler(); });
  const d = $('#aDelKey'); if (d) d.onclick = () => { if (selKey > 0) { o.keys.splice(selKey, 1); selKey = -1; commit('Xóa khung khóa của ' + o.name); refreshAnim(); drawRuler(); } };
}
// chỉnh từng bộ phận: độ lệch (radian) cộng lên dáng có sẵn, lưu trong khung khóa, chuyển mượt giữa hai khung
const JOINTS = [
  ['Head', 'Đầu', [['x', 'Cúi / ngửa'], ['y', 'Quay trái / phải'], ['z', 'Nghiêng']]],
  ['Neck', 'Cổ', [['x', 'Cúi / ngửa'], ['y', 'Quay']]],
  ['Spine1', 'Thân trên', [['x', 'Gập / ưỡn'], ['y', 'Xoay'], ['z', 'Nghiêng sang bên']]],
  ['Hips', 'Hông', [['x', 'Chúi / ngả'], ['y', 'Xoay']]],
  ['RightArm', 'Cánh tay phải', [['x', 'Đưa trước / sau'], ['z', 'Giơ lên / hạ xuống'], ['y', 'Xoay']]],
  ['RightForeArm', 'Khuỷu tay phải', [['z', 'Gập / duỗi'], ['y', 'Xoay cẳng tay']]],
  ['LeftArm', 'Cánh tay trái', [['x', 'Đưa trước / sau'], ['z', 'Giơ lên / hạ xuống'], ['y', 'Xoay']]],
  ['LeftForeArm', 'Khuỷu tay trái', [['z', 'Gập / duỗi'], ['y', 'Xoay cẳng tay']]],
  ['RightUpLeg', 'Đùi phải', [['x', 'Đá trước / sau'], ['z', 'Dang ra']]],
  ['RightLeg', 'Gối phải', [['x', 'Gập gối']]],
  ['LeftUpLeg', 'Đùi trái', [['x', 'Đá trước / sau'], ['z', 'Dang ra']]],
  ['LeftLeg', 'Gối trái', [['x', 'Gập gối']]],
];
const AX = { x: 0, y: 1, z: 2 };
function bonesAt(o, t) { const ks = o.keys; let i = 0; while (i + 1 < ks.length && t >= ks[i + 1].t) i++; const k = ks[i], n = ks[i + 1], u = n ? Math.max(0, Math.min(1, (t - k.t) / Math.max(.01, n.t - k.t))) : 0, e = u * u * (3 - 2 * u), out = {};
  for (const [b] of JOINTS) { const A = (k.bones || {})[b], B = n && (n.bones || {})[b]; if (!A && !B) continue; const a = A || [0, 0, 0], c = B || [0, 0, 0]; out[b] = n ? a.map((v, j) => v + (c[j] - v) * e) : a; } return out; }
function applyBones(a, bones) { a.bn2 = a.bn2 || {}; for (const [b, v] of Object.entries(bones)) { const bn = a.bn2[b] || (a.bn2[b] = a.m.getObjectByName('mixamorig' + b)); if (!bn) continue; bn.rotation.x += v[0]; bn.rotation.y += v[1]; bn.rotation.z += v[2]; } }
let jointSel = 'RightArm';
const curKey = o => { let k = o.keys[0]; for (const x of o.keys) if (x.t <= T + 1e-6) k = x; return k; };
function setKey(o, pose) { const L = live.get(o.id); let k = o.keys.find(x => Math.abs(x.t - T) < .05); const dx = o.pos[0], dz = o.pos[2];
  if (!k) { k = { t: +T.toFixed(2), pose: pose || curKey(o).pose, x: 0, z: 0, ry: 0 }; o.keys.push(k); o.keys.sort((a, b) => a.t - b.t); }
  if (pose) k.pose = pose; const at = posAt(o, T); if (L && !playing) { k.x = +(L.root.position.x - dx).toFixed(2); k.z = +(L.root.position.z - dz).toFixed(2); }
  selKey = o.keys.indexOf(k); commit(`Khung khóa ${k.t.toFixed(1)} giây: ${poseName(k.pose)} (${o.name})`); refreshAnim(); drawRuler(); }
$('#bKey').onclick = () => { const L = charSel(); if (!L) return hint('Chọn một người trước, rồi đặt khung khóa.'); setKey(L.obj, null); };
function posAt(o, t) { const ks = o.keys; let i = 0; while (i + 1 < ks.length && t >= ks[i + 1].t) i++; const k = ks[i], n = ks[i + 1]; if (!n) return { x: k.x, z: k.z, k, moving: false, ry: k.ry };
  const u = Math.max(0, Math.min(1, (t - k.t) / Math.max(.01, n.t - k.t))), moving = Math.hypot(n.x - k.x, n.z - k.z) > .05; return { x: k.x + (n.x - k.x) * u, z: k.z + (n.z - k.z) * u, k, moving, dir: Math.atan2(n.x - k.x, n.z - k.z) }; }

// ---- dòng thời gian
function drawRuler() { const R = $('#ruler'), d = proj.dur, L = charSel(); let h = '';
  const lanes = proj.objects.filter(o => o.kind === 'char').slice(0, 3); lanes.forEach((o, li) => { h += `<div class="lane" style="top:${li * 22}px"><span>${o.name}</span>${o.keys.map((k, i) => `<div class="key${L && o.id === L.obj.id && i === selKey ? ' sel' : ''}" data-o="${o.id}" data-i="${i}" style="left:${k.t / d * 100}%"></div>`).join('')}</div>`; });
  h += `<div class="lane" style="top:66px"><span>Máy quay</span>${proj.camKeys.map((k, i) => `<div class="key" style="left:${k.t / d * 100}%;background:#4a8fe0"></div>`).join('')}</div>`;
  h += `<div class="head" style="left:${T / d * 100}%"></div>`; R.innerHTML = h; $('#tlabel').textContent = `${T.toFixed(1).replace('.', ',')} / ${d.toFixed(1).replace('.', ',')} giây`;
  $$('#ruler .key[data-o]').forEach(e => e.onclick = ev => { ev.stopPropagation(); select(+e.dataset.o); selKey = +e.dataset.i; T = live.get(+e.dataset.o).obj.keys[selKey].t; refreshAnim(); drawRuler(); }); }
$('#ruler').addEventListener('pointerdown', e => { const r = e.currentTarget.getBoundingClientRect(), mv = ev => { T = Math.max(0, Math.min(proj.dur, (ev.clientX - r.left) / r.width * proj.dur)); drawRuler(); refreshAnim(); }; mv(e); const up = () => { removeEventListener('pointermove', mv); removeEventListener('pointerup', up); }; addEventListener('pointermove', mv); addEventListener('pointerup', up); });
$('#bPlay').onclick = () => { playing = !playing; if (playing && T >= proj.dur - .01) T = 0; $('#bPlay').innerHTML = playing ? '<span class="i">⏸</span>Dừng' : '<span class="i">▶</span>Xem thử'; };
$('#dur').onchange = e => { proj.dur = Math.max(1, +e.target.value || 10); commit('Đổi độ dài cảnh'); drawRuler(); };

// ---- máy quay: chọn kiểu chuyển động, đặt khung khóa góc nhìn
function refreshCam() { const P = $('#camPane'); P.innerHTML = `<div class="list"><p class="note">Đứng ở góc nhìn muốn có (kéo khung hình), dời thanh thời gian, rồi bấm «Ghi góc máy». Khi xuất video, máy quay đi lần lượt qua các góc đã ghi.</p>
  <button id="kCam" class="big">🎥 Ghi góc máy ở ${T.toFixed(1)} giây</button><h4>Mẫu chuyển động máy</h4>
  ${[['push', 'Đẩy vào mặt'], ['pull', 'Kéo lùi, lộ toàn cảnh'], ['truck', 'Trượt ngang theo người'], ['crane', 'Cần cẩu nâng lên'], ['orbit', 'Xoay quanh'], ['drone', 'Bay cao qua trận địa']].map(([k, v]) => `<button data-move="${k}">${v}</button>`).join('')}
  <h4>Các góc đã ghi</h4>${proj.camKeys.map((k, i) => `<button data-ck="${i}">🎥 ${k.t.toFixed(1)} giây</button>`).join('') || '<div class="empty">Chưa có. Không ghi thì máy quay tự chọn cú máy như phim.</div>'}</div>`;
  $('#kCam').onclick = () => { proj.camKeys = proj.camKeys.filter(k => Math.abs(k.t - T) > .05); proj.camKeys.push({ t: +T.toFixed(2), p: cam.position.toArray().map(v => +v.toFixed(2)), la: orbit.target.toArray().map(v => +v.toFixed(2)), fov: cam.fov }); proj.camKeys.sort((a, b) => a.t - b.t); commit('Ghi góc máy ở ' + T.toFixed(1) + ' giây'); refreshCam(); drawRuler(); };
  $$('#camPane [data-ck]').forEach(b => b.onclick = () => { const k = proj.camKeys[+b.dataset.ck]; T = k.t; cam.position.fromArray(k.p); orbit.target.fromArray(k.la); drawRuler(); });
  $$('#camPane [data-move]').forEach(b => b.onclick = () => { const c = orbit.target.clone(), p0 = cam.position.clone(), d = p0.clone().sub(c), t1 = proj.dur, mk = (t, p, la) => ({ t: +t.toFixed(2), p: p.toArray().map(v => +v.toFixed(2)), la: la.toArray().map(v => +v.toFixed(2)), fov: cam.fov }); let a, b2;
    const m = b.dataset.move; if (m === 'push') { a = mk(0, p0, c); b2 = mk(t1, c.clone().add(d.clone().multiplyScalar(.45)), c); } else if (m === 'pull') { a = mk(0, c.clone().add(d.clone().multiplyScalar(.4)), c); b2 = mk(t1, c.clone().add(d.clone().multiplyScalar(1.6)).setY(p0.y + 3), c); }
    else if (m === 'truck') { const s = new THREE.Vector3(-d.z, 0, d.x).normalize().multiplyScalar(d.length() * .5); a = mk(0, p0.clone().sub(s), c.clone().sub(s)); b2 = mk(t1, p0.clone().add(s), c.clone().add(s)); } else if (m === 'crane') { a = mk(0, p0.clone().setY(Math.max(.6, c.y)), c); b2 = mk(t1, p0.clone().setY(p0.y + 6), c); }
    else if (m === 'orbit') { a = mk(0, p0, c); b2 = mk(t1, c.clone().add(d.clone().applyAxisAngle(new THREE.Vector3(0, 1, 0), 1.1)), c); } else { a = mk(0, c.clone().add(d.clone().multiplyScalar(2)).setY(c.y + 14), c); b2 = mk(t1, c.clone().add(d.clone().multiplyScalar(.6)).setY(c.y + 5), c); }
    proj.camKeys = [a, b2]; commit('Máy quay: ' + b.textContent); refreshCam(); drawRuler(); }); }
function camAt(t) { const K = proj.camKeys; if (!K.length) return null; let i = 0; while (i + 1 < K.length && t >= K[i + 1].t) i++; const a = K[i], b = K[i + 1] || a, u = b === a ? 0 : Math.max(0, Math.min(1, (t - a.t) / (b.t - a.t))), e = u * u * (3 - 2 * u); return { p: new THREE.Vector3().fromArray(a.p).lerp(new THREE.Vector3().fromArray(b.p), e), la: new THREE.Vector3().fromArray(a.la).lerp(new THREE.Vector3().fromArray(b.la), e) }; }

// ---- cảnh và dự án
function refreshScene() { $('#scenePane').innerHTML = `<label class="f">Thời kỳ của cả dự án</label><select id="sEra">${opt(['ww2', 'vietnam', 'ww1', 'medieval', 'ancient'], proj.era, { ww2: 'Thế chiến 2', vietnam: 'Chiến tranh Việt Nam', ww1: 'Thế chiến 1', medieval: 'Trung cổ', ancient: 'Cổ đại' })}</select><p class="note">Thời kỳ quyết định kiểu nhà, pháo đài và trang bị mặc định.</p>`;
  const n = (proj.scenes || []).length || 1;
  $('#scenePane').innerHTML += `<h4>Cảnh đang sửa</h4><label class="f">Tên cảnh</label><input id="sName" value="${String(proj.sname || '').replace(/"/g, '&quot;')}" placeholder="Ví dụ: Chiến hào lúc sáng">
    <label class="f">Giờ trong ngày</label><select id="sTod">${opt(Object.keys(TOD), proj.tod || 'day', TOD_VI)}</select>
    <label class="f">Hiệu ứng cả cảnh</label><select id="sFx">${opt(Object.keys(FX_VI), proj.fx || '', FX_VI)}</select>
    ${proj.muse && proj.muse.captions && proj.muse.captions.length ? `<p class="note">Lời kể của cảnh này trong bài Muse: ${proj.muse.captions.map(c => c.text).join(' ').replace(/</g, '&lt;').slice(0, 400)}</p>` : ''}
    <h4>Các cảnh (${n})</h4>${Array.from({ length: n }, (_, i) => `<button data-sc="${i}"${i === (proj.cur || 0) ? ' class="on"' : ''}>${sceneLabel(i)}</button>`).join('')}
    <div class="row2"><button id="sAdd">➕ Cảnh mới</button><button id="sDup">⧉ Nhân đôi cảnh này</button></div>${n > 1 ? '<button id="sDel">🗑 Xóa cảnh này</button>' : ''}
    <p class="note">Khi xuất video, chọn «Cả bài» để nối mọi cảnh theo thứ tự này.</p>`;
  $('#sEra').onchange = e => { proj.era = e.target.value; commit('Đổi thời kỳ'); };
  $('#sName').onchange = e => { proj.sname = e.target.value.trim(); commit('Đổi tên cảnh'); refreshSceneSel(); refreshScene(); };
  $('#sTod').onchange = e => { proj.tod = e.target.value; applyTod(proj.tod); commit('Giờ trong ngày: ' + TOD_VI[proj.tod]); };
  $('#sFx').onchange = e => { proj.fx = e.target.value; commit('Hiệu ứng cảnh: ' + FX_VI[proj.fx]); };
  $$('#scenePane [data-sc]').forEach(b => b.onclick = () => { openScene(+b.dataset.sc); refreshScene(); });
  $('#sAdd').onclick = () => { addScene(false); refreshScene(); }; $('#sDup').onclick = () => { addScene(true); refreshScene(); };
  if ($('#sDel')) $('#sDel').onclick = () => { if (confirm('Xóa ' + sceneLabel(proj.cur || 0) + '?')) { dropScene(); refreshScene(); } }; }
function refreshProj() { const P = $('#projPane'); if (!P) return; const h = proj.history.slice(-60).reverse();
  P.innerHTML = `<label class="f">Tên dự án</label><input id="prName" value="${proj.name.replace(/"/g, '&quot;')}"><p class="note">Tạo lúc ${new Date(proj.created).toLocaleString('vi-VN')}. ${proj.history.length} lần sửa đã ghi, ${proj.renders.length} lần xuất video.</p>
  <h4>Lịch sử sửa (bằng chứng tự làm)</h4><div style="font-size:12px;color:#c8c4bc;max-height:340px;overflow:auto">${h.map(x => `<div>${new Date(x.at).toLocaleString('vi-VN')}: ${x.what}</div>`).join('') || 'Chưa có.'}</div>`;
  $('#prName').onchange = e => { proj.name = e.target.value || proj.name; $('#pname').textContent = proj.name; commit('Đổi tên dự án'); }; }

// ---- mở, lưu
const API = window.live3d || {};
$('#bNew').onclick = () => { if (proj.objects.length && !confirm('Bắt đầu dự án mới? Dự án hiện tại nên được lưu trước.')) return; proj = blank(); undoS.length = redoS.length = 0; rebuildAll(); lastSnap = snap(); select(null); proj.history.push({ at: new Date().toISOString(), what: 'Tạo dự án' }); refreshProj(); };
$('#bSave').onclick = async () => { saveCur(); proj.history.push({ at: new Date().toISOString(), what: 'Lưu dự án' }); const txt = JSON.stringify(proj); if (API.saveProject) { const r = await API.saveProject(txt, proj.name); if (r) hint('Đã lưu: ' + r); } else { const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([txt], { type: 'application/json' })); a.download = proj.name + '.l3d'; a.click(); } saveLocal(); refreshProj(); };
$('#bOpen').onclick = async () => { let txt = null; if (API.openProject) txt = await API.openProject(); else txt = await new Promise(res => { const i = document.createElement('input'); i.type = 'file'; i.accept = '.l3d,.json'; i.onchange = async () => res(i.files[0] ? await i.files[0].text() : null); i.click(); }); if (!txt) return; try { const p = JSON.parse(txt); if (p.app !== 'Live3D Studio') throw new Error('không phải tệp dự án Live3D'); proj = Object.assign(blank(), p); undoS.length = redoS.length = 0; rebuildAll(); lastSnap = snap(); proj.history.push({ at: new Date().toISOString(), what: 'Mở dự án' }); refreshProj(); } catch (e) { hint('Không mở được: ' + e.message); } };
$('#bMuse').onclick = async () => { let txt = null; if (API.openMuse) txt = await API.openMuse(); else txt = await new Promise(res => { const i = document.createElement('input'); i.type = 'file'; i.accept = '.json'; i.onchange = async () => res(i.files[0] ? await i.files[0].text() : null); i.click(); }); if (txt) fromMuse(JSON.parse(txt)); };
// bài Muse thành dự án: mỗi người trong cảnh đầu thành nhân vật sửa được, giữ khung khóa động tác theo thời gian
const PLACE_DESC = { trench: 'Ụ bao cát. Lô cốt phía sau', battlefield: 'Ụ bao cát. Khu rừng phía xa. Tảng đá bên trái', warcamp: 'Làng 4 nhà phía sau', warroom: 'Nhà phía sau', river: 'Sông. Cây cầu bắc qua sông', fortress: 'Pháo đài phía sau', sea: 'Sông. Tàu chiến phía xa', ruins: 'Làng 6 nhà bị phá phía sau', village: 'Làng 8 nhà phía sau', town: 'Làng 10 nhà phía sau', city: 'Làng 10 nhà bị phá phía sau', forest: 'Khu rừng phía sau', jungle: 'Khu rừng phía sau', mountain: 'Tảng đá. Khu rừng phía xa', beach: 'Sông. Xuồng đổ bộ trên sông', sky: '' };
const natWord = id => String((NAT[id] || NAT.us)[0]).replace(/\s*\(.*\)/, '');
function museDesc(sc, tl) { const w = sc.war || {}, cover = [].concat(w.cover || []), veh = [].concat(w.vehicles || []), nat = natWord(((tl.sides || [])[0] || {}).id || 'us'), out = [PLACE_DESC[sc.place] ?? 'Khu rừng phía xa'];
  if (cover.includes('bunker') && !/Lô cốt/.test(out[0])) out.push('Lô cốt phía sau'); if ((cover.includes('sandbags') || cover.includes('trench')) && !/bao cát/.test(out[0])) out.push('Ụ bao cát');
  if (veh.includes('tank')) out.push(`Xe tăng ${nat} bên phải`); if (veh.includes('plane')) out.push(`Máy bay tiêm kích ${nat} trên trời`); if (veh.includes('ship')) out.push(`Tàu chiến ${nat} phía xa`); if (veh.includes('boat')) out.push(/Sông/.test(out.join()) ? 'Thuyền gỗ trên sông' : 'Sông. Thuyền gỗ trên sông');
  return out.filter(Boolean).join('. '); }
function fromMuse(tl) { const scs = (tl.scenes || []).filter(Boolean); if (!scs.length) return; const sides = (tl.sides || []).map(s => s.id);
  proj = blank(); proj.name = tl.title || 'Bài Muse'; proj.era = tl.era || 'ww2'; proj.scenes = []; proj.muse = undefined;
  scs.forEach((sc, si) => { for (const k of SCN) proj[k] = undefined; proj.cur = si; proj.objects = []; proj.camKeys = []; proj.steps = []; proj.dur = Math.max(1, +(sc.t1 - sc.t0).toFixed(1)); proj.tod = TOD[sc.tod] ? sc.tod : 'day'; proj.fx = FX_VI[sc.fx] ? sc.fx : (sc.war && sc.war.battle === 'shelling' ? 'shelling' : ''); proj.sname = String(sc.place || '');
    proj.muse = { title: tl.title || '', scene: si, place: sc.place, captions: sc.captions || [] }; rebuildAll();
    const d = museDesc(sc, tl); if (d) runDesc(d);
    const bags = proj.objects.find(o => o.build === 'sandbags'); let gx = 0, gz = -1.4;
    if (bags) { gx = bags.pos[0]; gz = bags.pos[2] - 1.4; } else { let zf = -99; for (const L of live.values()) { if (L.actor) continue; const b = new THREE.Box3().setFromObject(L.root); if (b.isEmpty() || b.min.y > 6 || b.max.z < -22 || Math.min(Math.abs(b.min.x), Math.abs(b.max.x)) > 14 && b.min.x * b.max.x > 0) continue; zf = Math.max(zf, b.max.z); } gz = zf > -99 ? Math.min(40, zf + 1.6) : 0; }
    batching = true; let ia = 0, ib = 0;
    (sc.actors || []).forEach((r, ai) => { const side = r.side === 'a' ? sides[0] : r.side === 'b' ? sides[1] : (r.side || sides[0] || 'de'), B = r.side === 'b' && sides.length > 1, k = B ? ib++ : ia++;
      const x0 = gx + (k % 5) * 1.6 - 3.2, z0 = B ? gz + 24 + Math.floor(k / 5) * 1.6 : gz - Math.floor(k / 5) * 1.6, mk = q => parseInt(String(q && q.at || '').replace(/\D/g, '') || '0'), m0 = mk((r.keys || [])[0]);
      const o = { id: nextId++, kind: 'char', name: r.name || r.id || 'Người ' + (ai + 1), side: NAT[side] ? side : 'de', era: proj.era, role: ['soldier', 'officer', 'medic'].includes(r.role) ? r.role : 'soldier', skin: r.skin || 'fair', height: 1.78, build: 1, kit: {}, pos: [x0, 0, z0], rot: [0, B ? Math.PI : 0, 0], scl: [1, 1, 1],
        keys: (r.keys || [{ f: 0, pose: 'stand' }]).map(q => ({ t: +((q.f || 0) * proj.dur).toFixed(2), pose: story.canon(q.pose || 'stand'), x: m0 && mk(q) ? (mk(q) - m0) * 1.8 : 0, z: 0, ry: 0 })) };
      proj.objects.push(o); build(o); });
    batching = false;
    proj.camKeys = [{ t: 0, p: [gx + 7.5, 2.5, gz + 10], la: [gx, 1.1, gz], fov: cam.fov }, { t: proj.dur, p: [gx + 5.2, 1.9, gz + 7.6], la: [gx, 1.1, gz], fov: cam.fov }];
    proj.scenes[si] = sceneOf(); });
  proj.cur = 0; const sc0 = proj.scenes[0]; for (const k of SCN) proj[k] = undefined; Object.assign(proj, JSON.parse(JSON.stringify(sc0)));
  proj.history.push({ at: new Date().toISOString(), what: `Mở bài Muse «${tl.title || ''}»: ${scs.length} cảnh, dựng sẵn bối cảnh, người, máy quay` }); undoS.length = redoS.length = 0; rebuildAll(); lastSnap = snap(); refreshProj(); saveLocal();
  hint(`Đã mở ${scs.length} cảnh của bài Muse. Chọn cảnh ở ô trên cùng, sửa như làm tay, rồi «Xuất video» chọn «Cả bài».`); }


// ---- Tạo hình: dựng vật mới từ bộ phận (thân tiện tròn, thanh uốn, khối bo cạnh, ống, vòng, tấm cắt…), mỗi bộ phận có số đo, vị trí, vật liệu, số lượng.
// Cùng một bản vẽ với Muse: hình người dùng tạo lưu vào thư viện; bài Muse gửi bản vẽ thì dựng bằng đúng bộ này. Không lấy mẫu có sẵn thay vào.
const KIND_DEF = { box: { w: .5, h: .5, d: .5 }, cylinder: { r: .15, h: .6 }, cone: { r: .2, h: .5 }, sphere: { r: .2 }, torus: { R: .2, r: .03 }, lathe: { profile: [[.05, 0], [.18, .05], [.2, .25], [.12, .4]] }, tube: { path: [[0, 0, 0], [.1, .3, 0], [0, .6, 0]], r: .02 }, extrude: { outline: [[0, 0], [.6, 0], [.6, .4], [0, .4]], depth: .05 }, plane: { w: 1, d: 1 } };
const DIM_VI = { w: 'Rộng', h: 'Cao', d: 'Sâu', r: 'Bán kính', rTop: 'Bán kính đỉnh', R: 'Bán kính vòng', wall: 'Thành dày (rỗng)', depth: 'Dày', arc: 'Cung (độ)', cut: 'Phần giữ (0,5 = nửa)', taper: 'Thuôn ngọn', round: 'Bo cạnh' };
const DIMS = { box: ['w', 'h', 'd', 'round', 'wall'], cylinder: ['r', 'rTop', 'h', 'wall'], cone: ['r', 'rTop', 'h', 'wall'], sphere: ['r', 'cut', 'wall'], torus: ['R', 'r', 'arc'], lathe: ['wall'], tube: ['r', 'taper'], extrude: ['depth'], plane: ['w', 'd'] };
const PTS = { lathe: ['profile', 'Hồ sơ từ đáy lên: bán kính,cao; …'], tube: ['path', 'Đường đi của thanh: x,y,z; …'], extrude: ['outline', 'Đường viền: x,y; …'] };
const myShapes = () => { let m = []; try { m = JSON.parse(localStorage.getItem('l3s_shapes') || '[]'); } catch (e) { } for (const q of (proj.shapes || [])) if (!m.some(x => x.name === q.name)) m.push(q); return m; };
function saveShapeLib(spec) { const m = myShapes().filter(x => x.name !== spec.name); m.push(spec); try { localStorage.setItem('l3s_shapes', JSON.stringify(m)); } catch (e) { } proj.shapes = (proj.shapes || []).filter(x => x.name !== spec.name).concat([spec]); }
const ptsTxt = a => (a || []).map(q => q.map(v => +(+v).toFixed(3)).join(',')).join('; ');
const txtPts = (t, n) => String(t || '').split(';').map(x => x.split(',').map(v => parseFloat(v.replace(/\s/g, '')))).filter(q => q.length === n && q.every(Number.isFinite));
let shapeEd = null;   // id của vật hình đang sửa
function newShape(name) { const spec = { name: name || 'Hình mới', parts: [{ id: 'than', name: 'thân', kind: 'lathe', ...JSON.parse(JSON.stringify(KIND_DEF.lathe)), wall: .015, mat: { type: 'ceramic' } }] };
  add({ kind: 'shape', name: spec.name, spec }, 'Tạo hình mới «' + spec.name + '»'); shapeEd = sel; refreshShape(); }
function placeShape(spec) { add({ kind: 'shape', name: spec.name, spec: JSON.parse(JSON.stringify(spec)) }, 'Đặt hình «' + spec.name + '» từ thư viện'); shapeEd = sel; refreshShape(); }
function editShapePart(o, i, ch, what) { const p = o.spec.parts[i]; Object.assign(p, ch); for (const k of Object.keys(ch)) if (ch[k] === undefined || ch[k] === '') delete p[k]; build(o); select(o.id); commit(what || 'Sửa bộ phận «' + (p.name || p.id) + '»'); refreshShape(); }
function refreshShape() {
  const P = $('#shapePane'); if (!P) return; const L = shapeEd != null && live.get(shapeEd), lib = myShapes();
  let h = `<button id="shNew" class="wide">➕ Tạo hình mới</button>`;
  if (lib.length) h += `<h4>Thư viện hình (${lib.length})</h4>` + lib.map((q, i) => `<button data-shlib="${i}">${q.name.replace(/</g, '&lt;')} · ${q.parts.length} bộ phận</button>`).join('');
  const here = proj.objects.filter(o => o.kind === 'shape'); if (here.length) h += `<h4>Hình trong cảnh</h4>` + here.map(o => `<button data-shobj="${o.id}"${o.id === shapeEd ? ' class="on"' : ''}>${o.name.replace(/</g, '&lt;')}</button>`).join('');
  if (!L || L.obj.kind !== 'shape') { P.innerHTML = h + `<p class="note">Tạo vật mới bằng cách ghép bộ phận: thân tiện tròn (bình, bát, chum), thanh uốn (quai, khung, cành), khối bo cạnh, ống, vòng, tấm cắt theo đường viền. Mỗi bộ phận có số đo theo mét, vật liệu và số lượng. Lưu vào thư viện để dùng lại.</p>`; bindShape(null); return; }
  const o = L.obj, sp = o.spec, rv = reviewShape(sp), ids = sp.parts.map(q => q.id);
  h += `<h4>Đang sửa: ${o.name.replace(/</g, '&lt;')}</h4><label class="f">Tên hình</label><input id="shName" value="${(sp.name || '').replace(/"/g, '&quot;')}">`;
  h += rv.ok ? `<p class="note">✅ Bản vẽ đủ: ${sp.parts.length} bộ phận, các bộ phận nối với nhau.</p>` : `<p class="note warn">⚠ ${rv.problems.map(x => x.replace(/</g, '&lt;')).join('<br>⚠ ')}</p>`;
  sp.parts.forEach((p, i) => {
    const dims = (DIMS[p.kind] || []).map(k => `<label class="f">${DIM_VI[k] || k}</label><input type="number" step="0.005" data-shd="${i}" data-k="${k}" value="${p[k] ?? ''}" placeholder="${k === 'wall' ? '0 = đặc' : ''}">`).join('');
    const pts = PTS[p.kind] ? `<label class="f">${PTS[p.kind][1]}</label><input data-shp="${i}" data-k="${PTS[p.kind][0]}" data-n="${p.kind === 'tube' ? 3 : 2}" value="${ptsTxt(p[PTS[p.kind][0]])}">` : '';
    const rp = p.repeat || {};
    h += `<details class="part"${i === sp.parts.length - 1 ? ' open' : ''}><summary>${i + 1}. ${(p.name || p.id).replace(/</g, '&lt;')} · ${KINDS[p.kind] ? KINDS[p.kind].vi : p.kind}${rp.n > 1 ? ' × ' + rp.n : ''}</summary>
      <label class="f">Tên bộ phận</label><input data-shn="${i}" value="${(p.name || '').replace(/"/g, '&quot;')}">
      <label class="f">Kiểu tạo hình</label><select data-shk="${i}">${opt(Object.keys(KINDS), p.kind, Object.fromEntries(Object.entries(KINDS).map(([k, v]) => [k, v.vi])))}</select>
      ${dims}${pts}
      <label class="f">Vị trí x, y, z (m)</label><div class="row2">${[0, 1, 2].map(a => `<input type="number" step="0.01" data-shpos="${i}" data-a="${a}" value="${(p.pos || [0, 0, 0])[a]}">`).join('')}</div>
      <label class="f">Xoay x, y, z (độ)</label><div class="row2">${[0, 1, 2].map(a => `<input type="number" step="5" data-shrot="${i}" data-a="${a}" value="${(p.rot || [0, 0, 0])[a]}">`).join('')}</div>
      <label class="f">Co giãn x, y, z</label><div class="row2">${[0, 1, 2].map(a => `<input type="number" step="0.05" data-shscl="${i}" data-a="${a}" value="${(Array.isArray(p.scl) ? p.scl : [1, 1, 1])[a]}">`).join('')}</div>
      <label class="f">Vật liệu</label><select data-shm="${i}">${opt(Object.keys(MATERIALS), (p.mat && p.mat.type) || p.mat || 'wood', Object.fromEntries(Object.entries(MATERIALS).map(([k, v]) => [k, v.vi])))}</select>
      <label class="f">Màu riêng</label><input type="color" data-shc="${i}" value="${(p.mat && p.mat.color) || MATERIALS[(p.mat && p.mat.type) || p.mat || 'wood'].color}">
      <label class="f">Số lượng và cách xếp</label><div class="row2"><input type="number" min="1" max="400" data-shrn="${i}" value="${rp.n || 1}"><select data-shrm="${i}">${opt(['line', 'ring', 'grid'], rp.mode || 'line', { line: 'Thành hàng', ring: 'Quanh trục (vòng)', grid: 'Thành lưới' })}</select></div>
      <div class="row2"><input type="number" step="0.01" data-shrs="${i}" value="${rp.mode === 'ring' ? (rp.radius || 0) : ((rp.step || [0, 0, 0]).find(v => v) || 0)}" title="Khoảng cách giữa các bản (thành hàng) hoặc bán kính vòng"></div>
      <label class="f">Gắn vào</label><select data-sha="${i}"><option value="">(đứng riêng)</option>${opt(ids.filter(x => x !== p.id), p.attach || '')}</select>
      <div class="row2"><button data-shdup="${i}">⧉ Nhân đôi</button><button data-shdel="${i}">🗑 Bỏ</button></div></details>`;
  });
  h += `<label class="f">Thêm bộ phận</label><select id="shAdd"><option value="">Chọn kiểu…</option>${opt(Object.keys(KINDS), '', Object.fromEntries(Object.entries(KINDS).map(([k, v]) => [k, v.vi])))}</select>
    <div class="row2"><button id="shSave">💾 Lưu vào thư viện</button><button id="shCopy">📋 Chép bản vẽ</button></div>`;
  P.innerHTML = h; bindShape(o);
}
function bindShape(o) {
  $('#shNew').onclick = () => newShape(prompt('Tên hình mới?', 'Hình mới') || 'Hình mới');
  $$('#shapePane [data-shlib]').forEach(b => b.onclick = () => placeShape(myShapes()[+b.dataset.shlib]));
  $$('#shapePane [data-shobj]').forEach(b => b.onclick = () => { shapeEd = +b.dataset.shobj; select(shapeEd); refreshShape(); });
  if (!o) return; const sp = o.spec, num = v => v === '' ? undefined : +v;
  $('#shName').onchange = e => { sp.name = o.name = e.target.value.trim() || sp.name; commit('Đổi tên hình'); refreshShape(); };
  $$('#shapePane [data-shd]').forEach(e => e.onchange = () => editShapePart(o, +e.dataset.shd, { [e.dataset.k]: num(e.value) }));
  $$('#shapePane [data-shp]').forEach(e => e.onchange = () => { const v = txtPts(e.value, +e.dataset.n); if (v.length >= 2) editShapePart(o, +e.dataset.shp, { [e.dataset.k]: v }); else hint('Cần ít nhất 2 điểm, mỗi điểm cách nhau dấu chấm phẩy.'); });
  $$('#shapePane [data-shn]').forEach(e => e.onchange = () => editShapePart(o, +e.dataset.shn, { name: e.value.trim() || undefined }));
  $$('#shapePane [data-shk]').forEach(e => e.onchange = () => { const i = +e.dataset.shk, p = sp.parts[i], keep = { id: p.id, name: p.name, pos: p.pos, rot: p.rot, mat: p.mat, repeat: p.repeat, attach: p.attach }; sp.parts[i] = { ...keep, kind: e.value, ...JSON.parse(JSON.stringify(KIND_DEF[e.value])) }; build(o); select(o.id); commit('Đổi kiểu bộ phận'); refreshShape(); });
  for (const [k, key] of [['shpos', 'pos'], ['shrot', 'rot'], ['shscl', 'scl']]) $$(`#shapePane [data-${k}]`).forEach(e => e.onchange = () => { const i = +e.dataset[k], p = sp.parts[i], v = (Array.isArray(p[key]) ? p[key] : key === 'scl' ? [1, 1, 1] : [0, 0, 0]).slice(); v[+e.dataset.a] = +e.value || (key === 'scl' ? 1 : 0); editShapePart(o, i, { [key]: v }); });
  $$('#shapePane [data-shm]').forEach(e => e.onchange = () => editShapePart(o, +e.dataset.shm, { mat: { type: e.value } }));
  $$('#shapePane [data-shc]').forEach(e => e.onchange = () => { const i = +e.dataset.shc, p = sp.parts[i]; editShapePart(o, i, { mat: { type: (p.mat && p.mat.type) || p.mat || 'wood', color: e.value } }); });
  const rep = i => { const n = +$(`[data-shrn="${i}"]`).value || 1, mode = $(`[data-shrm="${i}"]`).value, d = +$(`[data-shrs="${i}"]`).value || 0; return n <= 1 ? { repeat: undefined } : { repeat: mode === 'ring' ? { n, mode, radius: d } : mode === 'grid' ? { n, mode, cols: Math.ceil(Math.sqrt(n)), step: [d || .3, 0, d || .3] } : { n, mode, step: [d || .3, 0, 0] } }; };
  $$('#shapePane [data-shrn],#shapePane [data-shrm],#shapePane [data-shrs]').forEach(e => e.onchange = () => { const i = +(e.dataset.shrn ?? e.dataset.shrm ?? e.dataset.shrs); editShapePart(o, i, rep(i), 'Đổi số lượng'); });
  $$('#shapePane [data-sha]').forEach(e => e.onchange = () => editShapePart(o, +e.dataset.sha, { attach: e.value || undefined }));
  $$('#shapePane [data-shdup]').forEach(b => b.onclick = () => { const p = JSON.parse(JSON.stringify(sp.parts[+b.dataset.shdup])); let n = 2; while (sp.parts.some(q => q.id === p.id + n)) n++; p.id = p.id + n; p.name = (p.name || p.id) + ' ' + n; p.pos = (p.pos || [0, 0, 0]).map((v, a) => a === 0 ? +(v + .3).toFixed(3) : v); sp.parts.push(p); build(o); select(o.id); commit('Nhân đôi bộ phận'); refreshShape(); });
  $$('#shapePane [data-shdel]').forEach(b => b.onclick = () => { if (sp.parts.length < 2) { hint('Hình cần ít nhất một bộ phận.'); return; } const [q] = sp.parts.splice(+b.dataset.shdel, 1); for (const p of sp.parts) if (p.attach === q.id) delete p.attach; build(o); select(o.id); commit('Bỏ bộ phận «' + (q.name || q.id) + '»'); refreshShape(); });
  $('#shAdd').onchange = e => { const k = e.target.value; if (!k) return; let n = sp.parts.length + 1; while (sp.parts.some(q => q.id === 'p' + n)) n++; sp.parts.push({ id: 'p' + n, name: KINDS[k].vi + ' ' + n, kind: k, ...JSON.parse(JSON.stringify(KIND_DEF[k])), pos: [0, 0, 0], mat: { type: 'wood' } }); build(o); select(o.id); commit('Thêm bộ phận ' + KINDS[k].vi); refreshShape(); };
  $('#shSave').onclick = () => { const { spec } = normalizeShape(sp); if (!spec) return; saveShapeLib(JSON.parse(JSON.stringify(sp))); commit('Lưu hình «' + sp.name + '» vào thư viện'); hint('Đã lưu «' + sp.name + '» vào thư viện hình. Bấm tên trong thư viện để đặt thêm vào cảnh khác.'); refreshShape(); };
  $('#shCopy').onclick = () => { const t = JSON.stringify(sp, null, 1); try { navigator.clipboard.writeText(t); hint('Đã chép bản vẽ hình.'); } catch (e) { prompt('Bản vẽ hình', t); } };
}

// ---- tab, chế độ, gợi ý, hướng dẫn lần đầu
$$('[data-tab]').forEach(b => b.onclick = () => { $$('[data-tab]').forEach(x => x.classList.toggle('on', x === b)); $$('.pane').forEach(p => p.classList.toggle('show', p.id === 'p-' + b.dataset.tab)); ({ chars: refreshChars, anim: refreshAnim, camera: refreshCam, scene: refreshScene, proj: refreshProj, shape: refreshShape }[b.dataset.tab] || (() => { }))(); });
$('#bMode').onclick = () => { document.body.classList.toggle('advanced'); $('#bMode').textContent = 'Chế độ: ' + (document.body.classList.contains('advanced') ? 'Nâng cao' : 'Cơ bản'); };
const tipEl = $('#tip'); addEventListener('mouseover', e => { const t = e.target.closest('[data-tip]'); if (!t) { tipEl.style.display = 'none'; return; } tipEl.textContent = t.dataset.tip; tipEl.style.display = 'block'; const r = t.getBoundingClientRect(); tipEl.style.left = Math.min(innerWidth - 270, r.right + 8) + 'px'; tipEl.style.top = r.top + 'px'; });
const GUIDE = [['Chào mừng tới Live3D Studio', 'Ở đây bạn tự tay dựng cảnh, tạo nhân vật, đặt động tác và máy quay. Mọi lần sửa đều được ghi lại kèm ngày giờ.'], ['1. Thêm người và vật', 'Cột trái, mục Thêm: bấm «Lính Đức 1944» hay «Nhà», «Cầu», «Pháo đài». Vật hiện ở giữa khung hình.'], ['2. Chỉnh', 'Bấm vào vật để chọn. Cột phải đổi nước, quân phục, chiều cao, kiểu nhà, mức hư hại. Công cụ bên trái để kéo, xoay, đổi cỡ.'], ['3. Cho chuyển động', 'Chọn người, mở mục Động tác, chọn «Chạy cầm súng», dời thanh thời gian ở dưới, kéo người tới chỗ mới rồi bấm «Đặt khung khóa». Bấm Xem thử để xem.']];
let gi = 0; const showGuide = () => { if (gi >= GUIDE.length) { $('#guide').style.display = 'none'; localStorage.setItem('l3s_guided', '1'); return; } $('#gT').textContent = GUIDE[gi][0]; $('#gP').textContent = GUIDE[gi][1]; $('#gNext').textContent = gi === GUIDE.length - 1 ? 'Bắt đầu' : 'Tiếp'; $('#guide').style.display = 'flex'; };
$('#gNext').onclick = () => { gi++; showGuide(); }; $('#gSkip').onclick = () => { gi = GUIDE.length; showGuide(); }; $('#bHelp').onclick = () => { gi = 0; showGuide(); };
if (!localStorage.getItem('l3s_guided') && !new URLSearchParams(location.search).has('noguide')) showGuide();

// ---- mở lại dự án đang làm dở
try { const a = JSON.parse(localStorage.getItem('l3s_autosave') || 'null'); if (a && a.app === 'Live3D Studio') { proj = Object.assign(blank(), a); rebuildAll(); lastSnap = snap(); } } catch (e) { }
if (!proj.history.length) proj.history.push({ at: new Date().toISOString(), what: 'Tạo dự án' });
refreshChars(); refreshProj(); drawRuler(); hint('Bấm vào vật hoặc người để chọn. Kéo nền để xoay góc nhìn, lăn chuột để phóng to.');

// ---- tiếng súng, lửa đầu nòng, vệt đạn, bước chân: chạy khi Xem thử và khi Xuất video
// Cùng nhịp với Muse: người ở tư thế bắn nổ 3 phát mỗi 1,9 giây, mỗi người lệch nhau một chút theo mã riêng, để không bắn cùng lúc.
const FIRE_P = /^(fire_rifle|kneel_fire|prone_fire|run_fire)$/, STEP_P = /^(walk|run|crouch_run|creep|crawl)/;
const hashS = s => { let h = 2166136261; for (const c of String(s)) h = Math.imul(h ^ c.charCodeAt(0), 16777619); return h >>> 0; };
function handOf(a) { if (a._rh === undefined) { a._rh = null; a.root.traverse(q => { if (!a._rh && q.isBone && /RightHand$/.test(q.name)) a._rh = q; }); } return a._rh; }
function shoot(L, pose) { const a = L.actor, r = L.root, yaw = r.rotation.y, f = new THREE.Vector3(Math.sin(yaw), 0, Math.cos(yaw)), hb = handOf(a), h = /prone/.test(pose) ? .32 : /kneel/.test(pose) ? .95 : 1.38;
  const mp = hb ? hb.getWorldPosition(new THREE.Vector3()).addScaledVector(f, .75) : r.position.clone().add(new THREE.Vector3(0, h, 0)).addScaledVector(f, .9), fx = story.getFX();
  fx.muzzle(mp, f, 1, { gun: (a.kit && a.kit.gun) || (L.obj.kit && L.obj.kit.gun) || undefined, nat: L.obj.side }); fx.tracer(mp, mp.clone().addScaledVector(f, 45).setY(Math.max(.2, mp.y - .35)), 110); }
function liveFx(t0, t1) { if (!(t1 > t0)) return; story.T = t1;
  for (const L of live.values()) if (L.actor) { const o = L.obj, st = posAt(o, t1), pose = st.k.pose;
    if (FIRE_P.test(pose)) { const sh = (hashS(o.id) % 11) * .17; for (let c = Math.floor((t0 + sh) / 1.9) - 1; c * 1.9 - sh <= t1; c++) for (const s of [0, .2, .4]) { const ts = c * 1.9 - sh + s; if (ts > t0 && ts <= t1 && ts >= st.k.t) shoot(L, pose); } }
    if (st.moving && STEP_P.test(pose)) { L.stepT = (L.stepT ?? 0) - (t1 - t0); if (L.stepT <= 0) { L.stepT = /^run|crouch_run/.test(pose) ? .9 : 1.44; story.ev('steps', t1, .42, L.root.position); } } }
  sceneFx(t0, t1); story.getFX().update(t1 - t0); }
const FX_VI = { '': 'Không', shelling: 'Pháo nổ quanh cảnh', gunfire: 'Tiếng súng xa, vệt đạn', smoke: 'Khói chiến trường' };
function sceneFx(t0, t1) { const f = proj.fx, fx = story.getFX(); if (!f) return; const V = (x, y, z) => new THREE.Vector3(x, y, z);
  if (f === 'shelling') { const P = 2.7; for (let c = Math.floor(t0 / P) - 1; c * P <= t1; c++) { const h = hashS('pn' + c), ts = c * P + .8 + (h % 100) / 100 * 1.3; if (ts > t0 && ts <= t1) fx.explosion(V((h % 51) - 25, 0, -9 - ((h >>> 8) % 26)), 1.1); } }
  if (f === 'gunfire') { const P = 1.1; for (let c = Math.floor(t0 / P) - 1; c * P <= t1; c++) { const h = hashS('sx' + c), ts = c * P + (h % 100) / 100 * .9; if (ts > t0 && ts <= t1) { const a = V((h % 41) - 20, 1.2, -26 - (h >>> 9) % 14), b = a.clone().add(V(((h >>> 4) % 21) - 10, -.6, 30)); fx.tracer(a, b, 140); story.ev('farGun', ts, .6, a); } } }
  if (f === 'smoke') { const P = .45; for (let c = Math.floor(t0 / P); c * P <= t1; c++) { const ts = c * P; if (ts > t0 && ts <= t1) { const h = hashS('kh' + (c % 3)); fx.smoke(V((h % 41) - 20, 0, -14 - (h >>> 8) % 16), 2.6, 1.2); } } } }

// ---- đặt mọi người vào đúng tư thế, vị trí ở thời điểm T (dùng chung cho xem trực tiếp và xuất video)
function stepActors(dt, run) {
  for (const L of live.values()) if (L.actor) { const o = L.obj, a = L.actor, st = posAt(o, T); const pose = st.k.pose; a.fade = st.k.blend ?? .3; const jump = !run && Math.abs(T - (L.lastT ?? -9)) > .04 || L.lastT == null; L.lastT = T;
    if (jump) { if (a.act) a.act.stop(); a.act = null; a.cur = null; story.pose(a, pose, st.moving, true); if (a.act) { const d = Math.max(.01, a.act.getClip().duration), lt = Math.max(0, T - st.k.t); a.act.time = a.cur.startsWith('once_') ? Math.min(lt, d - .001) : lt % d; } a.mixer.update(0); } else story.pose(a, pose, st.moving);
    if (!drag || drag.start == null || sel !== o.id) { L.root.position.set(o.pos[0] + st.x, o.pos[1], o.pos[2] + st.z); L.root.rotation.y = (o.rot[1] || 0) + (st.moving ? st.dir : (st.k.ry || 0)); }
    a.mixer.update(run ? dt : dt * .5); applyBones(a, bonesAt(o, T)); try { story.updateRifle(a, { pose }); } catch (e) { } } }

// ---- vòng vẽ
const clock = new THREE.Clock(); let exporting = null;
function frame() { const dt = Math.min(.1, clock.getDelta()); if (exporting) { requestAnimationFrame(frame); return; }
  const T0 = T; if (playing) { T += dt; if (T >= proj.dur) { T = proj.dur; playing = false; $('#bPlay').innerHTML = '<span class="i">▶</span>Xem thử'; } drawRuler(); }
  stepActors(dt, playing); if (playing) liveFx(T0, T);
  if (playing) { const c = camAt(T); if (c) { cam.position.copy(c.p); orbit.target.copy(c.la); } }
  if (box) box.update(); orbit.update(); renderer.render(scene, cam); requestAnimationFrame(frame); }

// ---- xuất video: vẽ từng khung đúng nhịp (không phụ thuộc máy nhanh hay chậm), ghi tiếng động đúng giờ, rồi ghép thành MP4 có tiếng
const EXP_SIZES = { '720': [1280, 720], '1080': [1920, 1080], '480': [854, 480] };
async function exportVideo(opt = {}) {
  if (exporting) return; if (!API.exportBegin) { hint('Bản này chưa xuất video được. Hãy mở Live3D Studio từ Muse (nút «Mở Live3D Studio»).'); return null; }
  saveCur(); const cur0 = proj.cur || 0, list = opt.all && proj.scenes.length > 1 ? proj.scenes.map((_, i) => i) : [cur0];
  const [w, h] = EXP_SIZES[opt.size || '720'] || EXP_SIZES['720'], fps = +opt.fps || 30, ns = list.map(i => Math.max(1, Math.round((proj.scenes[i].dur || 10) * fps))), n = ns.reduce((a, b) => a + b, 0), total = n / fps;
  const job = await API.exportBegin({ name: proj.name + (list.length === 1 && proj.scenes.length > 1 ? ' - canh ' + (cur0 + 1) : ''), w, h, fps, frames: n, dur: total }); if (!job) return null;
  playing = false; $('#bPlay').innerHTML = '<span class="i">▶</span>Xem thử'; if (box) box.visible = false; grid.visible = false;
  exporting = { stop: false }; const pr = renderer.getPixelRatio(), p0 = cam.position.clone(), l0 = orbit.target.clone(), T0 = T, asp = cam.aspect, ui = opt.onProgress || (() => { });
  renderer.setPixelRatio(1); renderer.setSize(w, h, false); cam.aspect = w / h; cam.updateProjectionMatrix();
  window.__ev = []; let res = null, fi = 0, base = 0; const t0 = performance.now();
  try {
    for (let q = 0; q < list.length && !exporting.stop; q++) { if (list.length > 1 || list[q] !== cur0) openScene(list[q], true); const e0 = window.__ev.length, nq = ns[q];
      window.__ev.push({ t: 0, kind: 'warbed', seconds: proj.dur + .6, tod: proj.tod || 'day', place: proj.objects.some(o => o.water) ? 'river' : 'field', rain: false, storm: false, water: proj.objects.some(o => o.water), phase: q, gain: 1 });
      for (const L of live.values()) { L.lastT = null; L.stepT = 0; }
      for (let i = 0; i < nq; i++, fi++) { if (exporting.stop) break; const prevT = T; T = i / fps; stepActors(i ? 1 / fps : 0, true); if (i) liveFx(prevT, T);
        const c = camAt(T); if (c) { cam.position.copy(c.p); orbit.target.copy(c.la); } cam.lookAt(orbit.target); renderer.render(scene, cam);
        const blob = await new Promise(r => renderer.domElement.toBlob(r, 'image/jpeg', .92)); await API.exportFrame(fi, new Uint8Array(await blob.arrayBuffer()));
        if (fi % 5 === 0 || fi === n - 1) { const el = (performance.now() - t0) / 1000, sp = (fi + 1) / Math.max(.001, el); ui({ i: fi + 1, n, left: (n - fi - 1) / sp, speed: sp / fps, scene: list.length > 1 ? `Cảnh ${q + 1}/${list.length}. ` : '' }); await new Promise(r => setTimeout(r, 0)); } }
      for (let j = e0; j < window.__ev.length; j++) { const e = window.__ev[j]; if (e && isFinite(e.t)) e.t = e.t < proj.dur ? e.t + base : NaN; }
      base += nq / fps; }
    ui({ i: n, n, left: 0, stage: 'Đang ghép hình và tiếng thành MP4…' });
    res = await API.exportEnd({ stop: exporting.stop, events: (window.__ev || []).filter(e => e && isFinite(e.t) && e.t >= 0 && e.t < total) });
    if (res) res.secs = (performance.now() - t0) / 1000;
    if (res && res.ok) { proj.renders.push({ at: new Date().toISOString(), file: res.file, w, h, fps, dur: +total.toFixed(2), scenes: list.length, secs: Math.round(res.secs) }); proj.history.push({ at: new Date().toISOString(), what: 'Xuất video ' + w + 'x' + h + ', ' + (list.length > 1 ? list.length + ' cảnh, ' : '') + total.toFixed(1) + ' giây' }); saveLocal(); refreshProj(); }
  } catch (e) { res = { ok: false, error: e.message }; }
  finally { renderer.setPixelRatio(pr); renderer.setSize(W, H); cam.aspect = asp; cam.updateProjectionMatrix(); cam.position.copy(p0); orbit.target.copy(l0); T = T0; if (box) box.visible = true; grid.visible = true; if ((proj.cur || 0) !== cur0) openScene(cur0, true); for (const L of live.values()) L.lastT = null; exporting = null; drawRuler(); }
  return res; }
function exportDialog() { const D = $('#expDlg'); D.style.display = 'flex'; saveCur(); const ns = proj.scenes.length, tot = proj.scenes.reduce((a, c) => a + (+c.dur || 10), 0); $('#exWhat').innerHTML = ns > 1 ? `<option value="all" selected>Cả bài: ${ns} cảnh, ${tot.toFixed(1).replace('.', ',')} giây</option><option value="one">Chỉ ${sceneLabel(proj.cur || 0)}</option>` : `<option value="one">Cảnh này: ${String(proj.dur).replace('.', ',')} giây</option>`; $('#exInfo').textContent = proj.camKeys.length ? `Máy quay đi qua ${proj.camKeys.length} góc đã ghi.` : 'Cảnh này chưa ghi góc máy nào, video giữ đúng góc nhìn đang thấy.'; $('#exBar').style.width = '0'; $('#exMsg').textContent = ''; $('#exGo').disabled = false; $('#exStop').style.display = 'none'; $('#exOpen').style.display = 'none'; }
$('#bExport').onclick = exportDialog; $('#exClose').onclick = () => { if (exporting) exporting.stop = true; $('#expDlg').style.display = 'none'; }; $('#exStop').onclick = () => { if (exporting) exporting.stop = true; };
$('#exGo').onclick = async () => { $('#exGo').disabled = true; $('#exStop').style.display = ''; $('#exMsg').textContent = 'Đang chuẩn bị…';
  const r = await exportVideo({ all: $('#exWhat').value === 'all', size: $('#exSize').value, fps: $('#exFps').value, onProgress: p => { $('#exBar').style.width = (p.i / p.n * 100).toFixed(1) + '%'; $('#exMsg').textContent = p.stage || `${p.scene || ''}Khung ${p.i}/${p.n}. Nhanh gấp ${p.speed.toFixed(1).replace('.', ',')} lần thời gian thật, còn khoảng ${Math.ceil(p.left)} giây.`; } });
  $('#exGo').disabled = false; $('#exStop').style.display = 'none';
  if (!r) { $('#exMsg').textContent = 'Chưa xuất.'; return; }
  if (r.ok) { $('#exMsg').textContent = `Xong trong ${Math.round(r.secs)} giây: ${r.file}${r.sound ? '' : ' (chưa có tiếng động: hãy mở Studio từ Muse để có bộ tiếng thật)'}`; $('#exOpen').style.display = ''; $('#exOpen').onclick = () => API.showFile && API.showFile(r.file); }
  else $('#exMsg').textContent = (r.stopped ? 'Đã dừng. ' : 'Chưa xuất được: ') + (r.error || ''); };
addEventListener('resize', () => { W = VIEW.clientWidth; H = VIEW.clientHeight; renderer.setSize(W, H); cam.aspect = W / H; cam.updateProjectionMatrix(); });
window.STUDIO = { proj: () => proj, view: (p, t) => { cam.position.set(...p); orbit.target.set(...t); orbit.update(); }, clear: () => { for (const L of live.values()) scene.remove(L.root); live.clear(); proj.objects = []; select(null); }, addShape: spec => { placeShape(spec); return sel; }, shapes: myShapes, saveShape: saveShapeLib, reviewShape, editShape: id => { shapeEd = id; refreshShape(); }, add, update, joint: (id, b, v, t) => { const o = live.get(id).obj; if (t != null) T = t; let k = o.keys.find(x => Math.abs(x.t - T) < .05); if (!k) { const st = posAt(o, T); k = { t: +T.toFixed(2), pose: curKey(o).pose, x: st.x, z: st.z, ry: 0 }; o.keys.push(k); o.keys.sort((a, c) => a.t - c.t); } (k.bones = k.bones || {})[b] = v.map(d => d / 57.3); commit('Chỉnh ' + b); refreshAnim(); drawRuler(); }, addChar, select, setKey, runDesc, openScene, addScene, scenes: () => (saveCur(), proj.scenes.length), applyTod, refreshSteps, saveRecipe: (n) => saveRecipe(n, proj.objects), useRecipe: i => useRecipe(myRecipes()[i]), applySeq: (id, i) => applySeq(live.get(id).obj, SEQS()[i]), seqs: () => SEQS().map(q => q.name), poseGroups, fromMuse, live, cam, orbit, get T() { return T; }, set T(v) { T = v; drawRuler(); }, play: () => $('#bPlay').click(), exportVideo, tab: n => $(`[data-tab="${n}"]`).click(), ready: true };
frame();
