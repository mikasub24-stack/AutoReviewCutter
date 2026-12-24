// Dựng cảnh «hoạt hình 3D phẳng» tự động từ một cảnh của dòng thời gian Muse (cùng kịch bản tab Truyện đời thường / chiến tranh):
// nơi chốn (place), giờ (tod), thời tiết, địa hình, quân số, hai phe (bộ quần áo từ nativeStage.period.items), nhân vật có tên với dáng / nét mặt theo từng mốc.
// Không dựng gì giả làm thật: chỉ là tranh minh họa đơn giản theo đúng phe, thời kỳ, nơi chốn mà kịch bản đã ghi.
import * as THREE from 'three';
import { rng, ground, rock, cliffRange, pine, wall, snowfall, chibi, dropOn, KITS, tank, truck, plane } from './toon3d.js';

const ease = k => k < 0 ? 0 : k > 1 ? 1 : k * k * (3 - 2 * k);
const POSE = { signal: 'point', point: 'point', wave: 'point', hold_spear: 'stand', stand: 'stand', march: 'walk', walk: 'walk', run: 'run', charge: 'run', advance: 'walk', retreat: 'run', flee: 'run',
  aim: 'aim', fire: 'aim', shoot: 'aim', throw: 'throw', cheer: 'cheer', celebrate: 'cheer', salute: 'point', crouch: 'guard', kneel: 'guard', cover: 'guard', defend: 'guard', block: 'guard',
  fall: 'fall', dead: 'fall', die: 'fall', wounded: 'fall', lie: 'fall', prone: 'fall', sit: 'sit', rest: 'sit' };
const FACE = { neutral: 'calm', stiff: 'calm', calm: 'calm', think: 'grim', grim: 'grim', serious: 'grim', determined: 'grim', worried: 'worry', worry: 'worry', sad: 'worry', tired: 'worry',
  angry: 'angry', rage: 'angry', shout: 'shout', yell: 'shout', command: 'shout', scared: 'scared', fear: 'scared', afraid: 'scared', shock: 'scared', surprised: 'scared',
  grin: 'smile', smile: 'smile', happy: 'smile', proud: 'smile', pain: 'ouch', hurt: 'ouch' };
const poseOf = p => POSE[String(p || '').toLowerCase()] || (/run|charge|flee/.test(p) ? 'run' : /walk|march/.test(p) ? 'walk' : /aim|fire|shoot|rifle/.test(p) ? 'aim' : /fall|dead|wound/.test(p) ? 'fall' : 'stand');
const faceOf = f => FACE[String(f || '').toLowerCase()] || 'calm';

// Bộ quần áo 2D từ «kit» của Live3D (đầu / thân / khiên / vũ khí) — chỉ lấy loại và màu.
function kitFrom(parts, fallback) {
  if (!parts) return fallback;
  const h = parts.head || {}, t = parts.torso || {}, sh = parts.shield || {}, w = parts.weapon || {};
  const ht = String(h.type || '');
  const helmet = /tiara|turban|hood|cloth|felt/.test(ht) ? 'tiara' : /phrygian|corinth|attic|bronze|chalcid|thrac|boeot|crest/.test(ht + h.material) ? 'bronze' : /cap|beret|kepi|side|garrison|ushanka|forage|peak/.test(ht) ? 'cap' : /helmet|stahl|m1|ssh|brodie|adrian|kabuto|pith/.test(ht) ? 'helmet' : ht ? 'helmet' : 'hair';
  const wt = String(w.type || ''), rifle = /rifle|carbine|musket|smg|gun|mosin|kar|garand|enfield|mp40|ppsh|ak/.test(wt);
  return {
    tunic: t.color || fallback.tunic, tunic2: shade(t.color || fallback.tunic, -.25), helmet, helmetCol: h.color || '#5d6b45', capCol: h.color || '#efe3c8', crest: h.crest || '#c9302a',
    shield: /round|aspis|hoplon|clipeus|buckler/.test(sh.type || '') ? 'round' : /spara|wicker|rect|tower|scutum|kite/.test(sh.type || '') ? 'spara' : null, shieldCol: sh.color || '#c99a3e',
    spear: !rifle && /spear|sarissa|pike|lance|dory|javelin|halberd|kontos/.test(wt) ? Math.min(1.4, .9 + (Number(w.length) || 2) / 12) : 0, rifle,
    skin: fallback.skin, beard: fallback.beard, cape: fallback.cape,
  };
}
function shade(hex, k) { const c = new THREE.Color(hex); return '#' + c.multiplyScalar(1 + k).getHexString(); }
const SKIN = { fair: '#fbe9d6', light: '#fbe9d6', olive: '#f0d6b8', tan: '#e9c7a0', brown: '#d6a77c', dark: '#b98559' };

// Hai phe: bộ đồ của lính thường từ các «kit», người có tên lấy theo phe; không có kit thì màu theo phe a / b.
function sidesOf(sc, timeline) {
  const items = sc.nativeStage?.period?.items || [], kits = items.filter(i => i.kind === 'kit' && i.parts), units = sc.nativeStage?.battle?.units || [];
  const kitOf = side => { const u = units.find(u => u.side === side && kits.some(k => k.unit === u.id)); return u ? kits.find(k => k.unit === u.id) : null; };
  const uni = (timeline?.sides || []).map(x => x && x.uniform && '#' + String(x.uniform[0]).replace('#', ''));
  const A = kitFrom(kitOf('a')?.parts, { ...KITS.per, skin: '#f3dcc3', tunic: uni[0] || KITS.per.tunic, tunic2: shade(uni[0] || KITS.per.tunic, -.25), helmet: 'hair' }), B = kitFrom(kitOf('b')?.parts, { ...KITS.mac, tunic: uni[1] || KITS.mac.tunic, tunic2: shade(uni[1] || KITS.mac.tunic, -.25), helmet: 'hair' });
  const count = side => units.filter(u => u.side === side).reduce((n, u) => n + (Number(u.count) || 0), 0);
  const moving = side => units.some(u => u.side === side && (u.keys || []).some(k => /advance|attack|charge|move|assault|march/.test(k.do || '')));
  const back = side => units.some(u => u.side === side && (u.keys || []).some(k => /retreat|flee|withdraw/.test(k.do || '')));
  return { a: A, b: B, nA: count('a'), nB: count('b'), moveA: moving('a'), moveB: moving('b'), backA: back('a'), backB: back('b') };
}

// Nơi chốn → nền cảnh.
function landscape(S, sc, R) {
  const { scene } = S, w = sc.war || {}, ter = sc.nativeStage?.terrain || {}, weather = String(w.weather || sc.weather || '');
  const snowy = /snow|blizzard|winter/.test(weather) || (ter.snow || 0) > .3 || /snow|winter/.test(sc.place || '');
  const desert = /desert|sand|dune/.test((sc.place || '') + (w.terrain || '') + (ter.texture || ''));
  const place = String(sc.place || 'battlefield'), path = z => Math.sin(z * .05) * 2;
  const col = snowy ? '#f2f5f9' : desert ? '#e4cfa0' : /jungle|forest|hamlet|river|airfield/.test(place) ? '#9cbf6b' : '#c9b98f';
  const pathCol = snowy ? '#d9dde3' : desert ? '#d2b884' : '#bfa57a';
  scene.add(ground({ snow: snowy, col, pathCol, path, seed: 3 + (sc.nativeStage?.seed || 0) }));
  const ridge = /ridge|pass|gorge|valley/.test(String(ter.landform || '') + JSON.stringify(ter.features || [])) || /mountain/.test(place);
  if (ridge) { scene.add(cliffRange({ x0: -15, z0: -70, z1: 40, side: -1, seed: 3, h: 18, col: '#a59b8f' })); scene.add(cliffRange({ x0: 15, z0: -70, z1: 40, side: 1, seed: 7, h: 18, col: '#9d9387' })); }
  else if (/hills|rolling|ridge/.test(String(w.terrain || ''))) for (let i = 0; i < 7; i++) { const m = rock({ r: 14 + R() * 10, sy: .35, seed: 50 + i, col: snowy ? '#e9eef4' : '#9fb07a', snowUp: snowy ? .3 : 2, detail: 2 }); m.position.set(-80 + i * 27 + R() * 8, -6, -70 - R() * 30); scene.add(m); }
  for (const [x, z, s] of [[-40, -120, 3], [0, -135, 3.6], [40, -122, 3.2], [80, -100, 2.6], [-80, -105, 2.8]]) { const m = rock({ r: 10 * s, sy: 1.2, seed: x * 7 + z, col: desert ? '#c9a777' : '#8f8a9e', snowUp: snowy ? .45 : 2, detail: 2 }); m.position.set(x, -4, z); scene.add(m); }
  const trees = /forest|jungle|hamlet|river|warcamp/.test(place + JSON.stringify(w.cover || [])) ? 60 : desert ? 0 : 22;
  for (let i = 0; i < trees; i++) { const side = i % 2 ? 1 : -1, x = side * (14 + R() * 50), z = -90 + R() * 130; const t = pine({ h: 4 + R() * 4, seed: i + 11, snow: snowy, col: /jungle/.test(place) ? '#2f7a3d' : '#2f6a4d' }); dropOn(scene, t, x, z, -.3); scene.add(t); }
  if (/fortress|siege|wall|gate/.test(place + (w.battle || ''))) scene.add(wall({ x: 0, z: -18, w: ridge ? 32 : 44, h: 5.5, d: 3, seed: 21, snowTop: snowy }));
  if (/warcamp|camp/.test(place)) for (let i = 0; i < 6; i++) { const tent = new THREE.Mesh(new THREE.ConeGeometry(2.2, 2.6, 4), new THREE.MeshLambertMaterial({ color: '#d9c9a3', flatShading: true })); tent.castShadow = true; dropOn(scene, tent, -12 + i * 5 + R() * 2, -8 - (i % 2) * 6, 1.3); tent.rotation.y = .78; scene.add(tent); }
  if (snowy || /rain/.test(weather)) scene.add(S.snow = snowfall(snowy ? 1600 : 2200, 80));
  return { snowy, desert, ridge, path, wall: /fortress|siege/.test(place + (w.battle || '')) };
}

// Bàn họp / lều chỉ huy: phông tối, đèn ấm trên bàn (kiểu cận cảnh của phim giải thích).
function warroom(S) {
  const { scene } = S; scene.background = new THREE.Color('#1e1a18'); scene.fog = new THREE.Fog('#1e1a18', 12, 40);
  const table = new THREE.Mesh(new THREE.BoxGeometry(6, .3, 3.5), new THREE.MeshLambertMaterial({ color: '#7a5432' })); table.position.set(0, .75, -1.6); table.receiveShadow = table.castShadow = true; scene.add(table);
  const map = new THREE.Mesh(new THREE.PlaneGeometry(4.5, 2.6), new THREE.MeshLambertMaterial({ color: '#e8dcb8' })); map.rotation.x = -Math.PI / 2; map.position.set(0, .91, -1.6); scene.add(map);
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(60, 60), new THREE.MeshLambertMaterial({ color: '#3a2f28' })); floor.rotation.x = -Math.PI / 2; floor.receiveShadow = true; scene.add(floor);
  const lamp = new THREE.PointLight('#ffcf8a', 12, 18, 1.6); lamp.position.set(0, 4, -1); scene.add(lamp);
  return { indoor: true };
}

export function buildAuto(S, timeline) {
  const sc = S.sc, R = rng((sc.nativeStage?.seed || 7) + Math.round(sc.t0 * 10)), w = sc.war || {}, SD = sidesOf(sc, timeline), { a, b } = SD;
  const L = /warroom|tent|office|bunker|hq/.test(sc.place || '') ? warroom(S) : landscape(S, sc, R);
  const { scene } = S, actors = [], dur = Math.max(.5, sc.t1 - sc.t0);
  const enemyClose = /close|contact|near/.test(w.enemy || ''), action = String(w.action || ''), many = /many|lots|huge|army/.test(w.troops || '') ? 1 : /few|some/.test(w.troops || '') ? .45 : .25;
  // Quân hai phe (khi ngoài trời): phe a giữ tường / vị trí phía xa, phe b tiến lên lối mòn; tấn công thì ngược lại.
  if (!L.indoor) {
    const walk = SD.nB || SD.nA ? SD.moveB : /march|advance|attack|assault|charge/.test(action + (w.battle || '')), back = SD.moveA && !SD.moveB ? 'b' : 'a';
    const nA = Math.min(26, SD.nA || Math.round(6 + 16 * many)), nB = Math.min(32, SD.nB || Math.round(8 + 20 * many));
    for (let i = 0; i < nA; i++) { const onWall = L.wall && i < 12, x = onWall ? -13 + (i % 12) * 2.4 : (R() - .5) * 26, z = onWall ? -18.9 : -24 - R() * 10;
      const ac = chibi({ kitDef: back === 'a' ? a : b, face: ['grim', 'shout', 'angry', 'calm'][i % 4], pose: /defend|siege|hold/.test(action) ? ['stand', 'throw', 'guard', 'point', 'aim'][i % 5] : 'stand', phase: R() * 3, tilt: (R() - .5) * .2, h: 1.55 + R() * .25 });
      if (onWall) ac.position.set(x, 6.7, z); else dropOn(scene, ac, x, z); scene.add(ac); actors.push(ac); }
    for (let i = 0; i < nB; i++) { const r = Math.floor(i / 4), c = i % 4, z = (enemyClose ? -4 : 6) + r * 2.6, dx = -2.7 + c * 1.8 + (r % 2) * .5;
      const ac = chibi({ kitDef: back === 'a' ? b : a, face: ['worry', 'calm', 'scared', 'grim', 'angry'][(r * 4 + c * 3) % 5], pose: walk ? (/charge|assault/.test(action) ? 'run' : 'walk') : /retreat/.test(action) ? 'run' : ['stand', 'guard', 'aim', 'stand'][i % 4], look: /retreat/.test(action) ? -1 : 1, phase: R() * 3, tilt: (R() - .5) * .25, h: 1.6 + R() * .25 });
      ac.userData.z0 = z; ac.userData.dx = dx; dropOn(scene, ac, L.path(z) + dx, z); scene.add(ac); actors.push(ac); }
    S.onStep = T => { for (const ac of actors) { const p = ac.userData.o && ac.userData.o.pose; if (p === 'walk' || p === 'run') { const v = (p === 'run' ? 2.4 : .9) * (ac.userData.o.look === -1 ? -1 : 1); ac.position.z = ac.userData.z0 - T * v; ac.position.x = L.path(ac.position.z) + ac.userData.dx; } } };
  }
  // Xe theo đơn vị của trận (tank / truck / plane…), hoặc theo «vehicles» của cảnh: màu theo phe.
  if (!L.indoor) {
    const units = sc.nativeStage?.battle?.units || [], vlist = [];
    for (const u of units) { const k = String(u.kind || ''); if (/tank|halftrack|assault|spg/.test(k)) vlist.push(['tank', u.side, Math.min(6, Number(u.count) || 2)]); else if (/truck|jeep/.test(k)) vlist.push(['truck', u.side, Math.min(4, Number(u.count) || 2)]); else if (/plane|aircraft|fighter|bomber/.test(k)) vlist.push(['plane', u.side, Math.min(4, Number(u.count) || 2)]); }
    if (!vlist.length) for (const v of (w.vehicles || [])) vlist.push([/plane|air/.test(v) ? 'plane' : /truck|jeep/.test(v) ? 'truck' : 'tank', 'b', 2]);
    let lane = 0;
    for (const [kind, side, n] of vlist) { const kit = side === 'b' ? b : a, col = kit.helmetCol && kit.helmet === 'helmet' ? kit.helmetCol : kit.tunic;
      for (let i = 0; i < n; i++) { const v = kind === 'tank' ? tank({ col }) : kind === 'truck' ? truck({ col }) : plane({ col }); const x = (lane % 2 ? 1 : -1) * (7 + (lane >> 1) * 5), z = (side === 'b' ? 4 : -26) + i * 8;
        if (kind === 'plane') { v.position.set(x, 18 + i * 2, z); v.rotation.y = side === 'b' ? Math.PI : 0; v.userData.fly = side === 'b' ? -14 : 14; } else { dropOn(scene, v, x, z); v.rotation.y = side === 'b' ? Math.PI : 0; v.userData.drive = /advance|attack|march|move/.test(action + (w.battle || '')) || (side === 'b' ? SD.moveB : SD.moveA) ? (side === 'b' ? -1.2 : 1.2) : 0; }
        v.userData.z0 = v.position.z; scene.add(v); actors.push(v); }
      lane++; }
    const prevV = S.onStep; S.onStep = T => { prevV && prevV(T); for (const v of actors) { if (v.userData.drive) v.position.z = v.userData.z0 + v.userData.drive * T; if (v.userData.fly) { v.position.z = v.userData.z0 + v.userData.fly * T; if (v.userData.prop) v.userData.prop.rotation.z = T * 40; } } };
  }
  // Người có tên (actors của cảnh): đứng gần máy quay, đổi dáng / nét mặt theo từng mốc (keys.f = tỉ lệ thời gian trong cảnh).
  const leads = [];
  (sc.actors || []).slice(0, 4).forEach((x, i) => {
    const side = x.side === 'b' ? b : a, kit = { ...side, skin: SKIN[x.skin] || side.skin, beard: /beard/.test(x.facial || '') || side.beard, cape: /officer|general|king|leader|commander/.test(x.role || '') ? '#3d2a68' : null };
    const keys = (x.keys || x.beats || []).map(k => ({ f: k.f ?? (k.s != null ? k.s / Math.max(1, dur) : 0), pose: poseOf(k.pose), face: faceOf(k.face), look: k.look }));
    const ac = chibi({ kitDef: kit, pose: keys[0]?.pose || 'stand', face: keys[0]?.face || 'calm', h: 1.9, phase: i });
    const x0 = L.indoor ? (i % 2 ? 1.6 : -1.6) : (i % 2 ? 2.2 : -2.2) + (i > 1 ? (i % 2 ? 2 : -2) : 0), z0 = L.indoor ? 1.4 : 27 + (i > 1 ? 1.5 : 0);
    if (L.indoor) ac.position.set(x0, 0, z0); else dropOn(scene, ac, x0, z0);
    ac.userData.keys = keys; ac.userData.o.look = i % 2 ? -1 : 1; scene.add(ac); leads.push(ac);
  });
  const prevStep = S.onStep;
  S.onStep = T => { prevStep && prevStep(T); for (const ac of leads) { const f = T / dur, ks = ac.userData.keys; let k = ks[0]; for (const q of ks) if (q.f <= f + 1e-6) k = q; if (k) { ac.userData.o.pose = k.pose; ac.userData.o.face = k.face; if (k.look === 'left') ac.userData.o.look = -1; else if (k.look === 'right') ac.userData.o.look = 1; } } };
  S.leads = leads; S.kitA = a; S.kitB = b;
  S.kitOf = id => { const x = (sc.actors || []).find(q => q.id === id); return x ? (x.side === 'b' ? b : a) : a; };
  // Góc máy: chia cảnh thành vài cú máy (rộng → nhân vật chính → người kia / quân), máy luôn trôi nhẹ như mẫu.
  S.shots = shotsFor(sc, L, leads, R);
}

function shotsFor(sc, L, leads, R) {
  const dur = Math.max(.5, sc.t1 - sc.t0), n = Math.max(1, Math.min(5, Math.round(dur / 5))), out = [], mode = String(sc.cam?.mode || 'push');
  for (let i = 0; i < n; i++) {
    const kind = L.indoor ? (i % 2 ? 'close' : 'medium') : i === 0 ? 'wide' : leads.length ? (i % 2 ? 'close' : (i % 3 ? 'medium' : 'wide')) : (i % 2 ? 'medium' : 'wide');
    const who = leads.length ? leads[(i >> 1) % leads.length] : null, t = who ? who.position : new THREE.Vector3(0, 0, 0), sideX = (R() - .5) * 6;
    let p0, p1, l0, l1, fov = 36;
    if (kind === 'wide') { const lz = L.wall ? -10 : 2; p0 = [sideX, 12, lz + 34]; p1 = [sideX * .6, 10, lz + 27]; l0 = [0, 2, lz]; l1 = [0, 2.5, lz - 2]; if (mode === 'pull') [p0, p1] = [p1, p0]; }
    else if (kind === 'medium') { const h = t.y; p0 = [t.x + 4, h + 3.2, t.z + 9]; p1 = [t.x + 2.8, h + 2.8, t.z + 8]; l0 = [t.x, h + 1.4, t.z - 2]; l1 = [t.x, h + 1.5, t.z - 2]; fov = 32; }
    else { const h = t.y, s = who && who.userData.o.look === -1 ? -1 : 1; p0 = [t.x + s * 1.3, h + 1.7, t.z + 4.6]; p1 = [t.x + s * .9, h + 1.65, t.z + 4]; l0 = [t.x, h + 1.25, t.z]; l1 = [t.x, h + 1.25, t.z]; fov = 30; }
    out.push({ a: i / n, b: (i + 1) / n, p0, p1, l0, l1, fov });
  }
  return out;
}
