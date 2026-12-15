// Live3D Studio: cửa sổ làm tay — dựng vật, tạo nhân vật, đặt động tác, máy quay, lưu dự án có lịch sử sửa.
// Mọi thứ Muse tự làm cũng mở ra được ở đây để xem, sửa, rồi xuất video.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { RGBELoader } from 'three/addons/loaders/RGBELoader.js';
import { Story } from './story.js';
import { makeHouse, makeVillage, makeBridge, makeBunker, makeFortress, houseStyleFor } from './build.js';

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
const sun = new THREE.DirectionalLight(0xfff1dc, 2.4); sun.position.set(18, 26, 12); sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048); Object.assign(sun.shadow.camera, { left: -40, right: 40, top: 40, bottom: -40, far: 120 }); scene.add(sun, new THREE.HemisphereLight(0xcfe0ff, 0x4a4030, .6));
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
const snap = () => JSON.stringify({ objects: proj.objects, camKeys: proj.camKeys, dur: proj.dur, tod: proj.tod });
function commit(what) { undoS.push(lastSnap); if (undoS.length > 200) undoS.shift(); redoS.length = 0; lastSnap = snap(); proj.history.push({ at: new Date().toISOString(), what }); saveLocal(); refreshProj(); }
let lastSnap = snap();
function restore(s) { const o = JSON.parse(s); Object.assign(proj, o); rebuildAll(); lastSnap = s; select(null); }
function undo() { if (!undoS.length) return; redoS.push(snap()); restore(undoS.pop()); proj.history.push({ at: new Date().toISOString(), what: 'Hoàn tác' }); saveLocal(); }
function redo() { if (!redoS.length) return; undoS.push(snap()); restore(redoS.pop()); proj.history.push({ at: new Date().toISOString(), what: 'Làm lại' }); saveLocal(); }
const saveLocal = () => { try { localStorage.setItem('l3s_autosave', JSON.stringify(proj)); } catch (e) { } };

// ---- dựng từng vật trong dự án thành hình 3D
const PRIM = { box: () => new THREE.BoxGeometry(1, 1, 1), sphere: () => new THREE.SphereGeometry(.5, 32, 20), cylinder: () => new THREE.CylinderGeometry(.5, .5, 1, 32), cone: () => new THREE.ConeGeometry(.5, 1, 32), plane: () => new THREE.BoxGeometry(1, .02, 1), torus: () => new THREE.TorusGeometry(.4, .12, 16, 40), capsule: () => new THREE.CapsuleGeometry(.3, .5, 8, 16),
  wedge: () => { const s = new THREE.Shape(); s.moveTo(-.5, -.5); s.lineTo(.5, -.5); s.lineTo(-.5, .5); s.lineTo(-.5, -.5); const g = new THREE.ExtrudeGeometry(s, { depth: 1, bevelEnabled: false }); g.translate(0, 0, -.5); return g; } };
const PRIM_VI = { box: 'Hộp', sphere: 'Cầu tròn', cylinder: 'Trụ', cone: 'Nón', plane: 'Tấm phẳng', torus: 'Vòng', capsule: 'Viên', wedge: 'Nêm' };
const BUILD_VI = { house: 'Nhà', village: 'Làng', bridge: 'Cầu', bunker: 'Lô cốt', fortress: 'Pháo đài' };
const groundY = (prim) => ({ box: .5, sphere: .5, cylinder: .5, cone: .5, plane: .01, torus: .52, capsule: .55, wedge: .5 }[prim] || 0);
function makeThing(o) {
  if (o.kind === 'prim') { const m = new THREE.MeshStandardMaterial({ color: o.color || '#9a958c', roughness: .85, metalness: o.metal || 0 }); if (o.tex) { const t = mtex(o.tex); if (t) { const r = Math.max(1, Math.max(...o.scl) / 2); for (const x of Object.values(t)) x.repeat.set(r, r); Object.assign(m, { map: t.diff, normalMap: t.nor, roughnessMap: t.rough }); } }
    const mesh = new THREE.Mesh(PRIM[o.prim](), m); mesh.castShadow = mesh.receiveShadow = true; const g = new THREE.Group(); mesh.position.y = 0; g.add(mesh); return { root: g }; }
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
function rebuildAll() { for (const L of live.values()) scene.remove(L.root); live.clear(); story.mixers = []; nextId = 1 + Math.max(0, ...proj.objects.map(o => o.id)); for (const o of proj.objects) build(o); $('#dur').value = proj.dur; $('#pname').textContent = proj.name; refreshChars(); refreshAnim(); drawRuler(); }

// ---- thêm vật
function spot() { const t = orbit.target; return [Math.round(t.x * 2) / 2, 0, Math.round(t.z * 2) / 2]; }
function add(o, what) { const auto = !o.pos; o.id = nextId++; o.rot = o.rot || [0, 0, 0]; o.scl = o.scl || [1, 1, 1]; o.pos = o.pos || spot(); proj.objects.push(o); const L = build(o);
  if (auto) { /* vật mới không chồng lên vật đã có: dời sang bên cho tới chỗ trống */ const others = [...live.values()].filter(x => x !== L).map(x => new THREE.Box3().setFromObject(x.root)); const x0 = o.pos[0], w = new THREE.Box3().setFromObject(L.root).getSize(new THREE.Vector3()).x, stp = Math.max(.9, Math.min(w * .55, 14)); for (let i = 0; i < 40; i++) { const b = new THREE.Box3().setFromObject(L.root).expandByScalar(-.05); if (!others.some(q => q.intersectsBox(b))) break; o.pos[0] = +(x0 + stp * (i % 2 ? -1 : 1) * Math.ceil((i + 1) / 2)).toFixed(2); place(L); } }
  select(o.id); commit(what); }
function update(id, ch) { const L = live.get(id); if (!L) return; Object.assign(L.obj, ch); if ('opts' in ch || 'side' in ch || 'kit' in ch) build(L.obj); else place(L); select(id); commit('Sửa ' + L.obj.name); }
$$('[data-add]').forEach(b => b.onclick = () => { const k = b.dataset.add;
  if (PRIM[k]) { const p = spot(); p[1] = groundY(k); add({ kind: 'prim', prim: k, name: PRIM_VI[k], color: '#9a958c', pos: p }, 'Thêm ' + PRIM_VI[k]); return; }
  const opts = { house: { style: houseStyleFor('de', proj.era), floors: 1, damage: 0, seed: 7 }, village: { style: houseStyleFor('de', proj.era), n: 6, spread: 40, damage: .3, seed: 21 }, bridge: { type: 'stone', span: 20, width: 5.5, broken: false, waterY: -.3, bedY: -2, seed: 3 }, bunker: { kind: 'pillbox', damage: .2, seed: 5 }, fortress: { era: proj.era, damage: .4, seed: 9 } }[k];
  add({ kind: 'build', build: k, name: BUILD_VI[k], opts }, 'Thêm ' + BUILD_VI[k]); });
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
  if (o.kind === 'prim') h += field('Màu', `<input type="color" id="pColor" value="${o.color}">`) + field('Vân bề mặt', `<select id="pTex"><option value="">Màu trơn</option>${opt(TEX, o.tex, TEX_VI)}</select>`) + field('Độ bóng kim loại', `<input type="range" id="pMetal" min="0" max="1" step=".05" value="${o.metal || 0}">`);
  if (o.kind === 'build') { const p = o.opts;
    if (o.build === 'house' || o.build === 'village') h += field('Kiểu nhà', `<select data-o="style">${opt(['euro_brick', 'euro_stone', 'plaster', 'timber', 'viet_tile', 'viet_thatch'], p.style, { euro_brick: 'Nhà gạch châu Âu', euro_stone: 'Nhà đá châu Âu', plaster: 'Nhà trát vữa', timber: 'Nhà khung gỗ', viet_tile: 'Nhà ngói Việt', viet_thatch: 'Nhà tranh Việt' })}</select>`);
    if (o.build === 'house') h += field('Số tầng', `<input type="range" data-o="floors" min="1" max="3" step="1" value="${p.floors}">`);
    if (o.build === 'village') h += field('Số nhà', `<input type="range" data-o="n" min="2" max="16" step="1" value="${p.n}">`);
    if (o.build === 'bridge') h += field('Loại cầu', `<select data-o="type">${opt(['steel', 'stone', 'wood', 'pontoon'], p.type, { steel: 'Cầu sắt', stone: 'Cầu vòm đá', wood: 'Cầu gỗ', pontoon: 'Cầu phao' })}</select>`) + field('Chiều dài (m)', `<input type="range" data-o="span" min="8" max="60" step="1" value="${p.span}">`) + field('Cầu bị đánh sập', `<select data-o="broken">${opt(['false', 'true'], String(p.broken), { false: 'Còn nguyên', true: 'Sập nhịp giữa' })}</select>`);
    if (o.build === 'bunker') h += field('Loại', `<select data-o="kind">${opt(['pillbox', 'casemate', 'dugout'], p.kind, { pillbox: 'Lô cốt tròn', casemate: 'Ụ pháo bê tông', dugout: 'Hầm gỗ đất' })}</select>`);
    if (o.build === 'fortress') h += field('Thời kỳ', `<select data-o="era">${opt(['ww2', 'ww1', 'medieval', 'ancient'], p.era, { ww2: 'Thế chiến 2', ww1: 'Thế chiến 1', medieval: 'Trung cổ', ancient: 'Cổ đại' })}</select>`);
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
  $('#sEra').onchange = e => { proj.era = e.target.value; commit('Đổi thời kỳ'); }; }
function refreshProj() { const P = $('#projPane'); if (!P) return; const h = proj.history.slice(-60).reverse();
  P.innerHTML = `<label class="f">Tên dự án</label><input id="prName" value="${proj.name.replace(/"/g, '&quot;')}"><p class="note">Tạo lúc ${new Date(proj.created).toLocaleString('vi-VN')}. ${proj.history.length} lần sửa đã ghi, ${proj.renders.length} lần xuất video.</p>
  <h4>Lịch sử sửa (bằng chứng tự làm)</h4><div style="font-size:12px;color:#c8c4bc;max-height:340px;overflow:auto">${h.map(x => `<div>${new Date(x.at).toLocaleString('vi-VN')}: ${x.what}</div>`).join('') || 'Chưa có.'}</div>`;
  $('#prName').onchange = e => { proj.name = e.target.value || proj.name; $('#pname').textContent = proj.name; commit('Đổi tên dự án'); }; }

// ---- mở, lưu
const API = window.live3d || {};
$('#bNew').onclick = () => { if (proj.objects.length && !confirm('Bắt đầu dự án mới? Dự án hiện tại nên được lưu trước.')) return; proj = blank(); undoS.length = redoS.length = 0; rebuildAll(); lastSnap = snap(); select(null); proj.history.push({ at: new Date().toISOString(), what: 'Tạo dự án' }); refreshProj(); };
$('#bSave').onclick = async () => { proj.history.push({ at: new Date().toISOString(), what: 'Lưu dự án' }); const txt = JSON.stringify(proj); if (API.saveProject) { const r = await API.saveProject(txt, proj.name); if (r) hint('Đã lưu: ' + r); } else { const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([txt], { type: 'application/json' })); a.download = proj.name + '.l3d'; a.click(); } saveLocal(); refreshProj(); };
$('#bOpen').onclick = async () => { let txt = null; if (API.openProject) txt = await API.openProject(); else txt = await new Promise(res => { const i = document.createElement('input'); i.type = 'file'; i.accept = '.l3d,.json'; i.onchange = async () => res(i.files[0] ? await i.files[0].text() : null); i.click(); }); if (!txt) return; try { const p = JSON.parse(txt); if (p.app !== 'Live3D Studio') throw new Error('không phải tệp dự án Live3D'); proj = Object.assign(blank(), p); undoS.length = redoS.length = 0; rebuildAll(); lastSnap = snap(); proj.history.push({ at: new Date().toISOString(), what: 'Mở dự án' }); refreshProj(); } catch (e) { hint('Không mở được: ' + e.message); } };
$('#bMuse').onclick = async () => { let txt = null; if (API.openMuse) txt = await API.openMuse(); else txt = await new Promise(res => { const i = document.createElement('input'); i.type = 'file'; i.accept = '.json'; i.onchange = async () => res(i.files[0] ? await i.files[0].text() : null); i.click(); }); if (txt) fromMuse(JSON.parse(txt)); };
// bài Muse thành dự án: mỗi người trong cảnh đầu thành nhân vật sửa được, giữ khung khóa động tác theo thời gian
function fromMuse(tl, sceneIx = 0) { const sc = tl.scenes[sceneIx]; if (!sc) return; proj = blank(); proj.name = (tl.title || 'Bài Muse') + ' · cảnh ' + (sceneIx + 1); proj.era = tl.era || 'ww2'; proj.dur = Math.max(1, +(sc.t1 - sc.t0).toFixed(1)); proj.muse = { title: tl.title || '', scene: sceneIx, place: sc.place, captions: sc.captions || [] };
  const sides = (tl.sides || []).map(s => s.id); let id = 1;
  (sc.actors || []).forEach((r, ai) => { const side = r.side === 'a' ? sides[0] : r.side === 'b' ? sides[1] : (r.side || sides[0] || 'de'); const x0 = (ai % 4) * 1.6 - 2.4, z0 = Math.floor(ai / 4) * 1.6;
    proj.objects.push({ id: id++, kind: 'char', name: r.name || r.id || 'Người ' + (ai + 1), side: NAT[side] ? side : 'de', era: proj.era, role: ['soldier', 'officer', 'medic'].includes(r.role) ? r.role : 'soldier', skin: r.skin || 'fair', height: 1.78, build: 1, kit: {}, pos: [x0, 0, z0], rot: [0, 0, 0], scl: [1, 1, 1], keys: (r.keys || [{ f: 0, pose: 'stand' }]).map(k => ({ t: +(k.f * proj.dur).toFixed(2), pose: story.canon(k.pose), x: 0, z: 0, ry: 0 })) }); });
  proj.history.push({ at: new Date().toISOString(), what: `Mở bài Muse «${proj.muse.title}», cảnh ${sceneIx + 1} (${sc.place})` }); undoS.length = redoS.length = 0; rebuildAll(); lastSnap = snap(); refreshProj(); hint(`Đã mở cảnh ${sceneIx + 1}: ${(sc.actors || []).length} người. Bấm vào từng người để sửa.`); }

// ---- tab, chế độ, gợi ý, hướng dẫn lần đầu
$$('[data-tab]').forEach(b => b.onclick = () => { $$('[data-tab]').forEach(x => x.classList.toggle('on', x === b)); $$('.pane').forEach(p => p.classList.toggle('show', p.id === 'p-' + b.dataset.tab)); ({ chars: refreshChars, anim: refreshAnim, camera: refreshCam, scene: refreshScene, proj: refreshProj }[b.dataset.tab] || (() => { }))(); });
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

// ---- vòng vẽ
const clock = new THREE.Clock();
function frame() { const dt = Math.min(.1, clock.getDelta()); if (playing) { T += dt; if (T >= proj.dur) { T = proj.dur; playing = false; $('#bPlay').innerHTML = '<span class="i">▶</span>Xem thử'; } drawRuler(); }
  for (const L of live.values()) if (L.actor) { const o = L.obj, a = L.actor, st = posAt(o, T); const pose = st.moving && story.has('move_' + st.k.pose) ? st.k.pose : st.k.pose; a.fade = st.k.blend ?? .3; const jump = !playing && Math.abs(T - (L.lastT ?? -9)) > .04; L.lastT = T;
    if (jump) { a.cur = null; story.pose(a, pose, st.moving, true); if (a.act) { const d = Math.max(.01, a.act.getClip().duration), lt = Math.max(0, T - st.k.t); a.act.time = a.cur.startsWith('once_') ? Math.min(lt, d - .001) : lt % d; } a.mixer.update(0); } else story.pose(a, pose, st.moving);
    if (!drag || drag.start == null || sel !== o.id) { L.root.position.set(o.pos[0] + st.x, o.pos[1], o.pos[2] + st.z); L.root.rotation.y = (o.rot[1] || 0) + (st.moving ? st.dir : (st.k.ry || 0)); }
    a.mixer.update(playing ? dt : dt * .5); applyBones(a, bonesAt(o, T)); try { story.updateRifle(a, { pose }); } catch (e) { } }
  if (playing) { const c = camAt(T); if (c) { cam.position.copy(c.p); orbit.target.copy(c.la); } }
  if (box) box.update(); orbit.update(); renderer.render(scene, cam); requestAnimationFrame(frame); }
addEventListener('resize', () => { W = VIEW.clientWidth; H = VIEW.clientHeight; renderer.setSize(W, H); cam.aspect = W / H; cam.updateProjectionMatrix(); });
window.STUDIO = { proj: () => proj, add, update, joint: (id, b, v, t) => { const o = live.get(id).obj; if (t != null) T = t; let k = o.keys.find(x => Math.abs(x.t - T) < .05); if (!k) { const st = posAt(o, T); k = { t: +T.toFixed(2), pose: curKey(o).pose, x: st.x, z: st.z, ry: 0 }; o.keys.push(k); o.keys.sort((a, c) => a.t - c.t); } (k.bones = k.bones || {})[b] = v.map(d => d / 57.3); commit('Chỉnh ' + b); refreshAnim(); drawRuler(); }, addChar, select, setKey, applySeq: (id, i) => applySeq(live.get(id).obj, SEQS()[i]), seqs: () => SEQS().map(q => q.name), poseGroups, fromMuse, live, cam, orbit, get T() { return T; }, set T(v) { T = v; drawRuler(); }, play: () => $('#bPlay').click(), tab: n => $(`[data-tab="${n}"]`).click(), ready: true };
frame();
