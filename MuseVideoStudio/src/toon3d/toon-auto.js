// Dựng cảnh «hoạt hình 3D phẳng» tự động từ một cảnh của dòng thời gian Muse (cùng kịch bản tab Truyện đời thường / chiến tranh):
// nơi chốn (place), giờ (tod), thời tiết, địa hình, quân số, hai phe (bộ quần áo từ nativeStage.period.items), nhân vật có tên với dáng / nét mặt theo từng mốc.
// Không dựng gì giả làm thật: chỉ là tranh minh họa đơn giản theo đúng phe, thời kỳ, nơi chốn mà kịch bản đã ghi.
import * as THREE from 'three';
import { rng, ground, rock, cliffRange, pine, wall, snowfall, chibi, dropOn, KITS, tank, truck, plane, bomb, strafe, blast, fxSprite } from './toon3d.js';
import { jet, fighter, hangar, tower, interior, tank2, cutOpen, birch, izba, ju87, glider } from './toon-look.js';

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
    modern: fallback.modern, hat: /ushanka/.test(ht) ? 'ushanka' : /pilotka|side|garrison|forage/.test(ht) ? 'pilotka' : /tanker|tankist|padded|leather/.test(ht) ? 'tanker' : null,
    star: h.badge || (/star/.test(String(h.insignia || '')) ? '#c8352b' : null), glove: fallback.modern ? '#f6f2ec' : fallback.skin, pants: t.trousers || null, strap: /strap|harness|sam browne/.test(String(t.type || '') + JSON.stringify(parts.belt || '')),
  };
}
function shade(hex, k) { const c = new THREE.Color(hex); return '#' + c.multiplyScalar(1 + k).getHexString(); }
const SKIN = { fair: '#fbe9d6', light: '#fbe9d6', olive: '#f0d6b8', tan: '#e9c7a0', brown: '#d6a77c', dark: '#b98559' };

// Hai phe: bộ đồ của lính thường từ các «kit», người có tên lấy theo phe; không có kit thì màu theo phe a / b.
function sidesOf(sc, timeline) {
  const items = sc.nativeStage?.period?.items || [], kits = items.filter(i => i.kind === 'kit' && i.parts), units = sc.nativeStage?.battle?.units || [];
  const kitOf = side => { const u = units.find(u => u.side === side && kits.some(k => k.unit === u.id)); if (u) return kits.find(k => k.unit === u.id); const used = new Set(units.map(x => x.id)); const free = kits.filter(k => !used.has(k.unit)); return (side === 'a' ? free[0] || kits[0] : free[1] || kits[1]) || null; };   /* đơn vị không khớp kit: kit thứ nhất là phe a, thứ hai là phe b */
  const modern = (sc.nativeStage?.period?.year || -1e4) > 1700 || /ww1|ww2|modern|vietnam|korea|cold/.test(String(timeline?.era || ''));
  const uni = (timeline?.sides || []).map(x => x && x.uniform && '#' + String(x.uniform[0]).replace('#', ''));
  const A = kitFrom(kitOf('a')?.parts, { ...KITS.per, ...(modern ? { shield: null, spear: 0, rifle: true, helmet: 'helmet', helmetCol: '#5d6b45' } : {}), modern, beard: !modern, skin: modern ? '#f7ebe0' : '#f3dcc3', tunic: uni[0] || KITS.per.tunic, tunic2: shade(uni[0] || KITS.per.tunic, -.25), helmet: modern ? 'helmet' : 'hair' }), B = kitFrom(kitOf('b')?.parts, { ...KITS.mac, ...(modern ? { shield: null, spear: 0, rifle: true, helmet: 'helmet', helmetCol: '#5b5f5a' } : {}), modern, beard: KITS.mac.beard && !modern, skin: modern ? '#f7ebe0' : KITS.mac.skin, tunic: uni[1] || KITS.mac.tunic, tunic2: shade(uni[1] || KITS.mac.tunic, -.25), helmet: modern ? 'helmet' : 'hair' });
  const count = side => units.filter(u => u.side === side).reduce((n, u) => n + (Number(u.count) || 0), 0);
  const moving = side => units.some(u => u.side === side && (u.keys || []).some(k => /advance|attack|charge|move|assault|march/.test(k.do || '')));
  const back = side => units.some(u => u.side === side && (u.keys || []).some(k => /retreat|flee|withdraw/.test(k.do || '')));
  return { a: A, b: B, nA: count('a'), nB: count('b'), moveA: moving('a'), moveB: moving('b'), backA: back('a'), backB: back('b') };
}

// Nơi chốn → nền cảnh.
// Truyện ở vùng nhiệt đới (Thái Bình Dương, Đông Nam Á): không nhà gỗ kiểu Nga, không bạch dương, không tuyết. Đọc tên nơi trong tựa, tên chương và lời đọc của cả truyện.
const TROPIC = /okinawa|iwo ?jima|guadalcanal|saipan|peleliu|tarawa|tinian|guam|leyte|luzon|philippin|bataan|corregidor|burma|imphal|kohima|malaya|singapore|new guinea|kokoda|solomon|bougainville|midway|pearl harbor|hawaii|vietnam|viet nam|indochina|dien bien|khe sanh|ia drang|plei me|jungle|tropic|pacific/i;
function tropicOf(t) { if (!t) return false; if (t.__tropic == null) { const caps = (t.scenes || []).flatMap(q => (q.captions || []).map(c => c.text || '')).join(' '); t.__tropic = TROPIC.test([t.title, ...(t.eras || []).map(e => e.title), caps].join(' ')) && !/snow|winter|blizzard|frozen|chosin/i.test(caps + (t.title || '')); } return t.__tropic; }
function landscape(S, sc, R, tropic = false) {
  const { scene } = S, w = sc.war || {}, ter = sc.nativeStage?.terrain || {}, weather = String(w.weather || sc.weather || '');
  const snowy = !tropic && (/snow|blizzard|winter/.test(weather) || (ter.snow || 0) > .3 || /snow|winter/.test(sc.place || ''));
  const desert = /desert|sand|dune/.test((sc.place || '') + (w.terrain || '') + (ter.texture || ''));
  const place = String(sc.place || 'battlefield'), path = z => Math.sin(z * .05) * 2;
  const col = snowy ? '#f2f5f9' : desert ? '#e4cfa0' : /jungle|forest|hamlet|river|airfield/.test(place) ? '#9cbf6b' : '#c9b98f';
  const pathCol = snowy ? '#d9dde3' : desert ? '#d2b884' : '#bfa57a';
  const river = /river|canal|bridge/.test(place) || /riverbank/.test(String(w.terrain || '')) || !!w.cross || /bridge/.test(String(w.demolish || '')), wz = -21, ww = 9;   // kênh nằm sau lưng nhân vật chính, làm phông cho các cú máy
  const ease = k => k <= 0 ? 0 : k >= 1 ? 1 : k * k * (3 - 2 * k), channel = river ? (x, z) => -1.9 * (1 - ease((Math.abs(z - wz) - (ww / 2 - 1)) / 2)) : null;   // lòng kênh thấp hơn mặt đất
  scene.add(ground({ snow: snowy, col, pathCol, path, seed: 3 + (sc.nativeStage?.seed || 0), height: channel }));
  const ridge = /ridge|pass|gorge|valley/.test(String(ter.landform || '') + JSON.stringify(ter.features || [])) || /mountain/.test(place);
  if (ridge) { scene.add(cliffRange({ x0: -15, z0: -70, z1: 40, side: -1, seed: 3, h: 18, col: '#a59b8f', snowy })); scene.add(cliffRange({ x0: 15, z0: -70, z1: 40, side: 1, seed: 7, h: 18, col: '#9d9387', snowy })); }
  else if (/hills|rolling|ridge/.test(String(w.terrain || ''))) for (let i = 0; i < 7; i++) { const m = rock({ r: 14 + R() * 10, sy: .35, seed: 50 + i, col: snowy ? '#e9eef4' : '#9fb07a', snowUp: snowy ? .3 : 2, detail: 2 }); m.position.set(-80 + i * 27 + R() * 8, -6, -70 - R() * 30); scene.add(m); }
  // Phông xa: chỉ vẽ núi đá khi nơi đó thật có núi; còn lại là hàng thông nối nhau chạy ngang như tranh của phim mẫu.
  if (!(ridge || /mountain|hill|pass|valley|desert/.test(place + String(w.terrain || '')))) { for (let i = 0; i < 90; i++) { const x = -150 + i * 3.4 + R() * 1.5, z = -70 - R() * 14; const t = pine({ h: 6 + R() * 4, seed: 300 + i, snow: snowy, col: '#2f6a4d' }); dropOn(scene, t, x, z, -.3); scene.add(t); } }
  else for (const [x, z, s] of [[-40, -120, 3], [0, -135, 3.6], [40, -122, 3.2], [80, -100, 2.6], [-80, -105, 2.8]]) { const m = rock({ r: 10 * s, sy: 1.2, seed: x * 7 + z, col: desert ? '#c9a777' : '#8f8a9e', snowUp: snowy ? .45 : 2, detail: 2 }); m.position.set(x, -4, z); scene.add(m); }
  const trees = /forest|jungle|hamlet|river|warcamp/.test(place + JSON.stringify(w.cover || [])) ? 60 : desert ? 0 : 22;
  const birchy = !tropic && !/jungle|desert/.test(place) && (sc.year || 1941) >= 1900 ? .3 + R() * .25 : 0;   // trộn bạch dương với thông, tỉ lệ đổi theo cảnh
  for (let i = 0; i < trees; i++) { const side = i % 2 ? 1 : -1, x = side * (14 + R() * 50), z = -90 + R() * 130; const t = R() < birchy ? birch({ h: 6 + R() * 3, seed: i, snow: snowy }) : pine({ h: 4 + R() * 4, seed: i + 11, snow: snowy, col: /jungle/.test(place) ? '#2f7a3d' : '#2f6a4d' }); dropOn(scene, t, x, z, -.3); scene.add(t); }
  // Làng / trại: nhà gỗ, hàng rào, đống củi; chiến trường: hàng rào gãy, cột điện, ụ tuyết — mỗi cảnh đặt khác nhau.
  if (!desert && !tropic && !/jungle|airfield/.test(place)) { const nH = /warcamp|camp|village|hamlet|town/.test(place) ? 3 : 1;
    for (let i = 0; i < nH; i++) { const side = (i + Math.floor(R() * 2)) % 2 ? 1 : -1, hx = side * (18 + R() * 14), hz = -30 - i * 12 - R() * 10; const hs = izba({ snow: snowy, w: 5 + R() * 2 }); dropOn(scene, hs, hx, hz); hs.rotation.y = (R() - .5) * .8; scene.add(hs); }
    const fz = -12 - R() * 10; for (let i = 0; i < 9; i++) { if (R() < .2 || river) continue; const px = (R() < .5 ? -1 : 1) * (10 + i * 2.4), post = new THREE.Mesh(new THREE.BoxGeometry(.18, 1.3, .18), new THREE.MeshLambertMaterial({ color: '#6b4a33' })); dropOn(scene, post, px, fz + (R() - .5) * .6, .55); post.rotation.z = (R() - .5) * .25; scene.add(post);
      const rail = new THREE.Mesh(new THREE.BoxGeometry(2.4, .12, .1), new THREE.MeshLambertMaterial({ color: '#7a5a3e' })); rail.position.set(px + 1.2, post.position.y + .3, post.position.z); rail.rotation.z = (R() - .5) * .2; scene.add(rail); }
    if (!/warcamp|camp/.test(place)) for (let i = 0; i < 7; i++) { const pole = new THREE.Mesh(new THREE.CylinderGeometry(.1, .13, 6, 6), new THREE.MeshLambertMaterial({ color: '#5a4636' })); dropOn(scene, pole, -60 + i * 18, -45 - R() * 4, 3); scene.add(pole); const bar = new THREE.Mesh(new THREE.BoxGeometry(1.4, .1, .1), new THREE.MeshLambertMaterial({ color: '#5a4636' })); bar.position.set(pole.position.x, pole.position.y + 2.6, pole.position.z); scene.add(bar); }
    if (snowy) for (let i = 0; i < 10; i++) { const m = new THREE.Mesh(new THREE.SphereGeometry(1, 12, 8), new THREE.MeshLambertMaterial({ color: '#f4f7fb' })); m.scale.set(2 + R() * 3, .5 + R() * .5, 1.5 + R() * 2); dropOn(scene, m, (R() - .5) * 70, -50 + R() * 40, -.3); scene.add(m); } }

  // Bờ sông / kênh: dải nước chạy ngang khung và một cây cầu thép bắc qua (cảnh «river», «riverbank», qua sông, phá cầu).
  if (river) {
    const wat = new THREE.Mesh(new THREE.PlaneGeometry(400, ww), new THREE.MeshLambertMaterial({ color: snowy ? '#9fb6c6' : '#5f8fb0' })); wat.rotation.x = -Math.PI / 2; wat.position.set(0, -.55, wz); wat.receiveShadow = true; scene.add(wat);
    for (const sd of [-1, 1]) { const bank = new THREE.Mesh(new THREE.BoxGeometry(400, .35, .7), new THREE.MeshLambertMaterial({ color: snowy ? '#cfd6de' : '#8a7a5c' })); bank.position.set(0, -.2, wz + sd * (ww / 2 + .1)); scene.add(bank); }
    for (let i = 0; i < 14; i++) { const r = new THREE.Mesh(new THREE.PlaneGeometry(2 + R() * 3, .12), new THREE.MeshBasicMaterial({ color: '#d7e6ef', transparent: true, opacity: .7 })); r.rotation.x = -Math.PI / 2; r.position.set(-60 + R() * 120, -.52, wz + (R() - .5) * (ww - 2)); r.userData.noInk = true; scene.add(r); }
    if (!/bridge/.test(String(w.demolish || '')) || true) { const B = new THREE.Group(), steel = new THREE.MeshLambertMaterial({ color: '#5d6266' }), deck = new THREE.MeshLambertMaterial({ color: '#7a7268' }), L2 = ww + 4;
      const dk = new THREE.Mesh(new THREE.BoxGeometry(4.2, .4, L2), deck); dk.position.y = 1.0; B.add(dk);
      for (const sd of [-1, 1]) { const g = new THREE.Mesh(new THREE.BoxGeometry(.3, 1.6, L2), steel); g.position.set(sd * 2.25, 1.9, 0); B.add(g); for (let k = 0; k < 7; k++) { const v = new THREE.Mesh(new THREE.BoxGeometry(.18, 1.6, .18), steel); v.position.set(sd * 2.25, 1.9, -L2 / 2 + .6 + k * (L2 - 1.2) / 6); v.rotation.x = k % 2 ? .5 : -.5; B.add(v); } }
      for (const sd of [-1, 1]) { const pier = new THREE.Mesh(new THREE.BoxGeometry(4.6, 1.2, 1.2), new THREE.MeshLambertMaterial({ color: '#9a9184' })); pier.position.set(0, .5, sd * (ww / 2 + .2)); B.add(pier); }
      B.traverse(q => { if (q.isMesh) q.castShadow = q.receiveShadow = true; }); B.position.set(4, 0, wz); scene.add(B); }
  }
  if (/fortress|siege|wall|gate/.test(place + (w.battle || ''))) scene.add(wall({ x: 0, z: -18, w: ridge ? 32 : 44, h: 5.5, d: 3, seed: 21, snowTop: snowy }));
  if (/warcamp|camp/.test(place)) for (let i = 0; i < 6; i++) { const tent = new THREE.Mesh(new THREE.ConeGeometry(2.2, 2.6, 4), new THREE.MeshLambertMaterial({ color: '#d9c9a3', flatShading: true })); tent.castShadow = true; dropOn(scene, tent, (i % 2 ? 1 : -1) * (13 + (i >> 1) * 4 + R() * 2), -4 - (i >> 1) * 7, 1.3); tent.rotation.y = .78; scene.add(tent); }
  if (snowy || /rain/.test(weather)) scene.add(S.snow = snowfall(snowy ? 1600 : 2200, 80));
  return { snowy, desert, ridge, path, river, wall: /fortress|siege/.test(place + (w.battle || '')) };
}

// Máy bay theo thời kỳ: sau 1950 là phản lực mũi nhọn, 1930–1950 là tiêm kích cánh quạt mũi nhọn; dấu hiệu là vòng tròn màu của phe (không vẽ cờ thật).
const MARK = { a: '#3c6fc4', b: '#c0392b' };
// Màu xe tăng theo nước (sáng, phẳng như tranh phim mẫu): xanh Liên Xô, xám Đức, ô liu Mỹ / Anh.
const TANK_COL = { su: '#56693a', ru: '#56693a', de: '#7c8075', us: '#6e7444', gb: '#7d7a52', fr: '#6f7a55', jp: '#8a7d55', vn: '#5f8a42', cn: '#5f8a42', it: '#a89a6a', pl: '#677049', fi: '#6a7a5a' };
export function aircraft(sc, timeline, side, o = {}) {
  o = { nation: (timeline?.sides || [])[side === 'b' ? 1 : 0]?.id || '', ...o };
  const yr = sc.nativeStage?.period?.year || (/ww2/.test(String(timeline?.era || '')) ? 1942 : /modern|cold|vietnam|korea/.test(String(timeline?.era || '')) ? 1967 : 1940);
  if (yr >= 1950) return jet({ mark: MARK[side] || MARK.a, col: '#f3f1ec', ...o });
  if (o.glider && yr >= 1939 && yr < 1950) return glider(o);   // tàu lượn chở quân: không động cơ
  if (o.dive && yr >= 1936 && yr < 1950 && (o.nation === 'de' || !o.nation)) return ju87(o);   // Stuka thật: cánh gãy ngược, càng ốp, buồng kính dài
  if (yr >= 1930) return fighter({ mark: MARK[side] || MARK.a, col: side === 'b' ? '#7b8279' : '#6f7d55', ...o });
  return plane({ col: '#a7a58b' });
}
// Sân bay: đường băng và bãi đỗ màu cát hồng, vạch sơn, hàng máy bay đỗ, nhà chứa mái vòm, tháp chỉ huy, hàng cây xa.
function airfield(S, sc, R, timeline) {
  const { scene } = S, apron = new THREE.Mesh(new THREE.PlaneGeometry(600, 600, 60, 60), new THREE.MeshLambertMaterial({ vertexColors: true })), pos = apron.geometry.attributes.position, cols = [];
  const c0 = new THREE.Color('#dcbca6'), c1 = new THREE.Color('#ceaa95');
  for (let i = 0; i < pos.count; i++) { const x = pos.getX(i), y = pos.getY(i), k = (Math.sin(x * .05) * Math.cos(y * .07) + Math.sin(x * .013 + y * .02)) * .5 + .5; const c = c0.clone().lerp(c1, k * .8); cols.push(c.r, c.g, c.b); }
  apron.geometry.setAttribute('color', new THREE.Float32BufferAttribute(cols, 3)); apron.rotation.x = -Math.PI / 2; apron.receiveShadow = true; scene.add(apron);
  const line = (x, z, w, d, ry = 0) => { const m = new THREE.Mesh(new THREE.PlaneGeometry(w, d), new THREE.MeshBasicMaterial({ color: '#a98d80', transparent: true, opacity: .7, depthWrite: false })); m.rotation.x = -Math.PI / 2; m.rotation.z = ry; m.position.set(x, .03, z); m.userData.noInk = true; scene.add(m); };
  for (let i = -6; i <= 6; i++) line(i * 13, -40, .25, 150); for (let j = 0; j < 8; j++) line(0, 18 - j * 14, 180, .25);
  line(-14, 40, 300, .35, .55);
  const parked = [], rows = 9, cols2 = 11;
  for (let r = 0; r < rows; r++) for (let c = 0; c < cols2; c++) { if (r === 0 && (c === 5 || c === 6)) continue; const p = aircraft(sc, timeline, 'a', { gear: true }); p.position.set((c - 5) * 12.5 + (R() - .5) * .8, p.userData.lift, 12 - r * 13.5 + (R() - .5)); p.rotation.y = .5 + (R() - .5) * .08; p.scale.set(1, 1, 1.12); scene.add(p); parked.push(p); }
  for (let i = 0; i < 9; i++) { const h = hangar({ r: 6.5, L: 16 }); h.position.set(-110 + i * 26, 0, -122); scene.add(h); }
  const tw = tower(); tw.position.set(-62, 0, -112); scene.add(tw);
  for (let i = 0; i < 70; i++) { const t = new THREE.Mesh(new THREE.SphereGeometry(2.4 + R() * 1.6, 8, 6), new THREE.MeshLambertMaterial({ color: '#7a6068' })); t.scale.y = .75; t.position.set(-170 + i * 5 + R() * 2, 1.4, -140 - R() * 8); scene.add(t); }
  for (let i = 0; i < 5; i++) { const pole = new THREE.Mesh(new THREE.CylinderGeometry(.08, .1, 9, 6), new THREE.MeshLambertMaterial({ color: '#6d6266' })); pole.position.set(-30 + i * 22, 4.5, -98); scene.add(pole); }
  S.parked = parked;
  return { airfield: true, path: () => 0 };
}

// Bàn họp / lều chỉ huy: phông tối, đèn ấm trên bàn (kiểu cận cảnh của phim giải thích).
function warroom(S) {
  const { scene } = S; scene.background = new THREE.Color('#1e1a18'); scene.fog = new THREE.Fog('#1e1a18', 12, 40);
  const table = new THREE.Mesh(new THREE.BoxGeometry(3.6, .25, 2.2), new THREE.MeshLambertMaterial({ color: '#7a5432' })); table.position.set(0, .75, -.9); table.receiveShadow = table.castShadow = true; scene.add(table);
  const map = new THREE.Mesh(new THREE.PlaneGeometry(3, 1.7), new THREE.MeshLambertMaterial({ color: '#e8dcb8' })); map.rotation.x = -Math.PI / 2; map.position.set(0, .89, -.9); scene.add(map);
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(60, 60), new THREE.MeshLambertMaterial({ color: '#3a2f28' })); floor.rotation.x = -Math.PI / 2; floor.receiveShadow = true; scene.add(floor);
  const lamp = new THREE.PointLight('#ffcf8a', 12, 18, 1.6); lamp.position.set(0, 4, -1); scene.add(lamp);
  return { indoor: true };
}

// Đồ vật quanh chỗ người đứng: lửa trại, thùng, cờ, đá — để khung hình đầy và có việc để làm.
function campfire(scene, x, z, R) {
  const G = new THREE.Group();
  for (let i = 0; i < 5; i++) { const l = new THREE.Mesh(new THREE.CylinderGeometry(.09, .09, 1.1, 6), new THREE.MeshLambertMaterial({ color: '#6b4a2c' })); l.rotation.z = Math.PI / 2; l.rotation.y = i * 1.25; l.position.y = .12; G.add(l); }
  const fl = new THREE.Mesh(new THREE.ConeGeometry(.38, 1, 7), new THREE.MeshBasicMaterial({ color: '#ffb040' })); fl.position.y = .6; G.add(fl);
  const fl2 = new THREE.Mesh(new THREE.ConeGeometry(.2, .6, 7), new THREE.MeshBasicMaterial({ color: '#fff0a0' })); fl2.position.y = .5; G.add(fl2);
  const L = new THREE.PointLight('#ffb070', 9, 14, 1.6); L.position.y = 1.2; G.add(L);
  G.userData.flick = T => { const k = .85 + .15 * Math.sin(T * 13 + x) * Math.sin(T * 7.1); fl.scale.set(1, k, 1); L.intensity = 9 * k; };
  dropOn(scene, G, x, z); scene.add(G); return G;
}
function crate(scene, x, z, R) { const m = new THREE.Mesh(new THREE.BoxGeometry(.9, .7, .7), new THREE.MeshLambertMaterial({ color: '#9a7046' })); m.castShadow = true; m.rotation.y = R() * 3; dropOn(scene, m, x, z, .35); scene.add(m); }
function banner(scene, x, z, col) {
  const G = new THREE.Group(), pole = new THREE.Mesh(new THREE.CylinderGeometry(.05, .05, 4.2, 6), new THREE.MeshLambertMaterial({ color: '#6b4a2c' })); pole.position.y = 2.1; G.add(pole);
  const cloth = new THREE.Mesh(new THREE.PlaneGeometry(1.4, .9, 6, 1), new THREE.MeshLambertMaterial({ color: col, side: THREE.DoubleSide })); cloth.position.set(.72, 3.6, 0); G.add(cloth);
  G.userData.flick = T => { const p = cloth.geometry.attributes.position; for (let i = 0; i < p.count; i++) { const u = (p.getX(i) + .7) / 1.4; p.setZ(i, Math.sin(T * 4 + u * 5) * .12 * u); } p.needsUpdate = true; };
  dropOn(scene, G, x, z); scene.add(G); return G;
}

export function buildAuto(S, timeline) {
  const sc = S.sc, R = rng((sc.nativeStage?.seed || 7) + Math.round(sc.t0 * 10)), w = sc.war || {}, SD = sidesOf(sc, timeline), { a, b } = SD;
  const snowyIn = /snow|blizzard|winter/.test(String(sc.war?.weather || '')) || (sc.nativeStage?.terrain?.snow || 0) > .3;
  const L = sc.view === 'inside' ? (interior(S.scene, { snowy: snowyIn, sleeve: SD.a.tunic }), { indoor: true, inside: true }) : /warroom|tent|office|bunker|hq|museum|home|classroom|library|clinic|kitchen|bedroom|cafe/.test(sc.place || '') ? warroom(S) : /airfield|airbase|airport|runway|sân bay/.test(sc.place || '') ? airfield(S, sc, R, timeline) : landscape(S, sc, R, tropicOf(timeline)); S.indoor = !!L.indoor;
  const { scene } = S, crowd = [], dur = Math.max(.5, sc.t1 - sc.t0), anim = [];
  const peace = !sc.war && !/battle|trench|ruins|fortress|camp|jungle|sea|landing|desert|snow|river|mountain|sky|airfield/.test(String(sc.place || ''));   // hậu phương (công viên, phố, nhà…): không thêm đám lính, không tiếng súng
  const action = String(w.action || ''), many = /many|lots|huge|army/.test(w.troops || '') ? 1 : /few|some/.test(w.troops || '') ? .45 : .25;
  const quiet = /quiet|wait|rest|camp/.test(action + (w.battle || '')) || /evening|night/.test(sc.tod || ''), fight = /attack|assault|charge|defend|siege|fight|hold/.test(action + (w.battle || ''));
  const walkB = SD.nA || SD.nB ? SD.moveB : /march|advance|attack|assault|charge/.test(action + (w.battle || ''));
  const combat = !peace && (fight || walkB || SD.moveA || (SD.nA > 0 && SD.nB > 0) || /advance|attack|assault|charge|raid|ambush|fire|shell|bomb|tank/.test(action + (w.battle || '') + JSON.stringify(sc.nativeStage?.battle?.units || []))) && !/rest|camp/.test(action);   // đang đánh (kể cả ban đêm): không cười, không ngồi, mắt nhìn về phía địch chứ không nhìn ống kính
  const eyeC = () => combat ? [4 + R() * 2.5, (R() - .5) * 2] : undefined;
  const kitSide = s => (s === 'b' ? b : a);
  const add = (ac, arr = crowd) => { scene.add(ac); arr.push(ac); return ac; };
  // Phe a giữ chỗ phía xa (trên tường nếu có), phe b là khối chính ở giữa khung, đi lên khi được lệnh tiến.
  if (!L.indoor && !L.airfield && !peace) {
    const known = SD.nA || SD.nB, nA = Math.min(26, known ? SD.nA : Math.round(6 + 16 * many)), nB = Math.min(30, known ? SD.nB : Math.round(8 + 20 * many));
    for (let i = 0; i < nA; i++) { const onWall = L.wall && i < 12, x = onWall ? -13 + (i % 12) * 2.4 : (R() - .5) * 26, z = onWall ? -18.9 : -24 - R() * 8;
      const ac = chibi({ kitDef: a, face: (combat ? ['grim', 'shout', 'angry', 'grim', 'worry'] : ['grim', 'shout', 'angry', 'calm', 'smile'])[i % 5], eye: eyeC(), pose: fight ? ['throw', 'stand', 'guard', 'point', 'aim', 'cheer'][i % 6] : ['stand', 'point', 'stand', 'sit'][i % 4], phase: R() * 3, tilt: (R() - .5) * .25, h: 1.55 + R() * .25, mus: R() < .3, musCol: R() < .5 ? '#3a2a20' : '#6b4a2c' });
      if (onWall) ac.position.set(x, 6.7, z); else dropOn(scene, ac, x, z); add(ac); }
    for (let i = 0; i < nB; i++) { const r = Math.floor(i / 5), c = i % 5, z = 2 + r * 2.3 + R() * .6, dx = -4 + c * 2 + (r % 2) * .7 + (R() - .5) * .6;
      const pose = walkB ? (/charge|assault/.test(action) ? 'run' : 'walk') : /retreat/.test(action) ? 'run' : quiet && !combat ? ['stand', 'sit', 'point', 'stand', 'cheer'][i % 5] : ['stand', 'guard', 'aim', 'point'][i % 4];
      const ac = chibi({ kitDef: b, face: (combat ? ['worry', 'grim', 'scared', 'grim', 'angry', 'shout'] : ['worry', 'calm', 'scared', 'grim', 'angry', 'smile'])[(r * 4 + c * 3) % 6], eye: eyeC(), pose, look: R() < .5 ? 1 : -1, phase: R() * 3, tilt: (R() - .5) * .3, h: 1.6 + R() * .25, mus: R() < .3, musCol: R() < .5 ? '#3a2a20' : '#6b4a2c' });
      ac.userData.z0 = z; ac.userData.dx = dx; dropOn(scene, ac, L.path(z) + dx, z); add(ac); }
  }
  // Người có tên: đứng thành nhóm cùng phe, quay vào nhau khi có hai người, có lính đi kèm và đồ vật quanh (lửa trại khi nghỉ, cờ, thùng).
  const leads = [], groups = { a: [], b: [] };
  if (!L.inside) (sc.actors || []).slice(0, 4).forEach(x => groups[x.side === 'b' ? 'b' : 'a'].push(x));
  const spots = L.indoor ? { a: [-1.2, .9], b: [1.2, .9] } : { a: [L.wall ? 6 : -6, L.wall ? -11 : -15], b: [L.wall ? -5 : 7, 15] };
  for (const side of ['a', 'b']) {
    const list = groups[side]; if (!list.length) continue;
    const [gx, gz] = spots[side], kitS = kitSide(side);
    list.forEach((x, i) => {
      const kit = { ...kitS, skin: SKIN[x.skin] || kitS.skin, beard: /beard/.test(x.facial || '') || kitS.beard, cape: !kitS.modern && /officer|general|king|leader|commander/.test(x.role || '') ? '#3d2a68' : null, strap: kitS.strap || (kitS.modern && /officer|sergeant|commander|leader|captain|lieutenant/.test(x.role || '')), ...(/medic|nurse|corpsman|doctor/.test(x.role || '') ? { rifle: false, spear: 0, shield: null, medic: true } : {}) };   // quân y không cầm vũ khí
      const keys = (x.keys || x.beats || []).map(k => ({ f: k.f ?? (k.s != null ? k.s / Math.max(1, dur) : 0), pose: poseOf(k.pose), face: faceOf(k.face), look: k.look }));
      const ac = chibi({ kitDef: kit, pose: keys[0]?.pose || 'stand', face: keys[0]?.face || 'calm', h: 1.95, phase: i * 1.3, mus: /mustache|moustache/.test(String(x.facial || '') + (x.look || '')) || (!x.facial && (x.id || '').length % 3 === 1) });
      const off = list.length > 1 ? (i - (list.length - 1) / 2) * 1.7 : 0;
      if (L.indoor) ac.position.set(gx + off, 0, gz); else dropOn(scene, ac, gx + off, gz + (i % 2) * .4);
      ac.userData.keys = keys; ac.userData.o.look = list.length > 1 ? (i === 0 ? 1 : -1) : (gx < 0 ? 1 : -1); ac.userData.id = x.id; ac.userData.side = side; scene.add(ac); leads.push(ac);
    });
    if (!L.indoor && !peace) {
      for (let k = 0; k < 5; k++) { const ang = (k / 5) * Math.PI * 2 + R(), rr = 2.6 + R() * 2.2, cx = gx + Math.cos(ang) * rr, cz = gz - Math.abs(Math.sin(ang)) * rr - .5;
        const ac = chibi({ kitDef: kitS, face: (combat ? ['grim', 'worry', 'grim', 'shout', 'scared'] : ['calm', 'worry', 'grim', 'smile', 'scared'])[k], eye: eyeC(), pose: quiet && !combat ? ['sit', 'stand', 'sit', 'point', 'stand'][k] : ['stand', 'point', 'guard', 'stand', 'aim'][k], look: cx < gx ? 1 : -1, phase: R() * 3, mus: R() < .35, h: 1.6 + R() * .2 });
        dropOn(scene, ac, cx, cz); add(ac); }
      if (quiet && !L.wall && !L.river && (/camp|snow/.test(String(sc.place || '')) || /rest/.test(action))) anim.push(campfire(scene, gx + (gx < 0 ? 2.4 : -2.4), gz - 2.8, R));
      anim.push(banner(scene, gx + (gx < 0 ? -2.6 : 2.6), gz - 2.4, kitS.tunic));
      for (let k = 0; k < 2; k++) crate(scene, gx + (R() - .5) * 5, gz - 2 - R() * 2, R);
    }
  }
  // Xe theo đơn vị của trận (tank / truck / plane…), hoặc theo «vehicles» của cảnh: màu theo phe; đặt gần khối quân để thấy trong khung.
  const vehicles = [];
  if (!L.indoor) {
    const units = sc.nativeStage?.battle?.units || [], vlist = [];
    for (const u of units) { const k = String(u.kind || ''); if (/tank|halftrack|assault|spg/.test(k)) vlist.push(['tank', u.side, Math.min(5, Number(u.count) || 2)]); else if (/truck|jeep/.test(k)) vlist.push(['truck', u.side, Math.min(4, Number(u.count) || 2)]); else if (/plane|aircraft|fighter|bomber/.test(k)) vlist.push(['plane', u.side, Math.min(4, Number(u.count) || 2)]); }
    if (!vlist.length && !units.length) for (const v of (w.vehicles || [])) vlist.push([/plane|air/.test(v) ? 'plane' : /truck|jeep/.test(v) ? 'truck' : 'tank', 'b', 2]);
    let lane = 0;
    for (const [kind, side, n] of vlist) { const kit = kitSide(side), col = kit.helmet === 'helmet' && kit.helmetCol ? kit.helmetCol : kit.tunic;
      for (let i = 0; i < n; i++) { const nat = (timeline?.sides || [])[side === 'b' ? 1 : 0]?.id || '', v = kind === 'tank' ? tank({ col: TANK_COL[nat] || col, nation: nat }) : kind === 'truck' ? truck({ col }) : aircraft(sc, timeline, side, { gear: false, bombs: /bomb/.test(JSON.stringify(units)), dive: units.some(u => u.side === side && /stuka|dive|ju.?87|sbd|dauntless|val\b/i.test(String(u.id || '') + ' ' + String(u.kind || '') + ' ' + String(u.type || ''))), glider: units.some(u => u.side === side && /glider|horsa|hamilcar|waco|gotha/i.test(String(u.id || '') + ' ' + String(u.kind || '') + ' ' + String(u.type || ''))) }); const x = (lane % 2 ? 1 : -1) * (6.5 + (lane >> 1) * 4.5) + (i % 2 ? 4.2 : -1.2) + (R() - .5) * 1.6, z = (side === 'b' ? 0 : -24) + i * 9.5 + (R() - .5) * 2.4;
        if (kind === 'plane') { v.position.set((i - (n - 1) / 2) * 13, 17 + i * 2.5, 48 + i * 10); /* đội hình bậc thang, cánh không chạm nhau */ v.rotation.y = Math.PI; v.userData.fly = -11; v.userData.side = side; v.userData.i = i; v.scale.setScalar(1.15); } else { dropOn(scene, v, x, z); v.rotation.y = Math.PI + (R() - .5) * .35; v.userData.side = side; v.userData.drive = (side === 'b' ? walkB : SD.moveA) ? -1.1 : 0; }
        if (kind !== 'plane') { const bl = new THREE.Mesh(new THREE.CircleGeometry(1, 24), new THREE.MeshBasicMaterial({ color: '#3a3833', transparent: true, opacity: .28, depthWrite: false })); bl.rotation.x = -Math.PI / 2; bl.scale.set(kind === 'tank' ? 2.3 : 1.6, kind === 'tank' ? 4 : 3, 1); bl.position.y = .05; bl.userData.noInk = true; v.add(bl); }   // bóng tiếp đất dưới xe
        v.userData.z0 = v.position.z; scene.add(v); vehicles.push(v); }
      lane++; }
  }
  for (const v of vehicles) if (!v.userData.fly) (scene.userData.near ||= []).push([v, 4.2]);
  for (const c of crowd) (scene.userData.near ||= []).push([c, 2.6]);   // lính phụ chạy sát ống kính thì bỏ khỏi khung, không để mép khung cắt ngang người   // xe khác đứng sát máy quay thì bỏ khỏi khung
  // Không cho người đứng lọt vào xe: ai ở trong khung xe (rộng 3,6 × dài 7,4, theo hướng xe) thì đẩy ra ngoài hông xe gần nhất.
  { const people = []; scene.traverse(q => { if (q.userData && q.userData.cv && !(q.parent && q.parent.userData && q.parent.userData.turret) && q.parent === scene) people.push(q); });
    for (const v of vehicles) { if (v.userData.fly || v.visible === false) continue; const ca = Math.cos(v.rotation.y), sa = Math.sin(v.rotation.y), hw = v.userData.turret ? 2.3 : 1.7, hl = v.userData.turret ? 4.1 : 3.4;
      for (const ac of people) { const dx = ac.position.x - v.position.x, dz = ac.position.z - v.position.z, lx = dx * ca - dz * sa, lz = dx * sa + dz * ca; if (Math.abs(lx) < hw + .6 && Math.abs(lz) < hl + .6) {
        const nx = (lx < 0 ? -1 : 1) * (hw + 1.1), wx = nx * ca + lz * sa, wz = -nx * sa + lz * ca; const ox = ac.position.x; dropOn(scene, ac, v.position.x + wx, v.position.z + wz); if (ac.userData.dx != null) ac.userData.dx += ac.position.x - ox; if (ac.userData.z0 != null) ac.userData.z0 = ac.position.z; } } } }
  // Kênh / sông: không ai đứng trên mặt nước; ai lọt vào lòng kênh (trừ trên cầu) thì đưa lên bờ gần nhất.
  if (L.river) { const items = []; scene.traverse(q => { if (q.parent === scene && ((q.userData && q.userData.cv) || (vehicles.includes(q) && !q.userData.fly))) items.push(q); });
    for (const ac of items) { const onBridge = Math.abs(ac.position.x - 4) < 2.0 && !vehicles.includes(ac), dz = ac.position.z - (-21); if (!onBridge && Math.abs(dz) < 6.2) { const ox = ac.position.x, nz = -21 + (dz < 0 ? -1 : 1) * (6.6 + (Math.abs(Math.sin(ac.position.x * 12.9898)) % 1) * 1.5); dropOn(scene, ac, ac.position.x, nz); if (ac.userData.z0 != null) ac.userData.z0 = ac.position.z; if (ac.userData.dx != null) ac.userData.dx += ac.position.x - ox; } } }
  // Máy bay trên đầu: bóng trên mặt đất; kịch bản nói ném bom / bắn phá thì bom rơi, đạn quét, nổ tung đất quanh phe bị đánh (không trúng người).
  const planes = vehicles.filter(v => v.userData.fly), airWhat = JSON.stringify(sc.nativeStage?.battle?.units || []) + ' ' + (w.battle || '') + ' ' + action + ' ' + (sc.fx || '');
  if (planes.length && planes.length === vehicles.length && !/bomb|air|raid|strafe|gun|attack/.test(airWhat)) for (const p of planes) p.userData.fly = -Math.min(11, 85 / Math.max(1, dur));   // chỉ bay qua (không ném bom): bay chậm hơn để cả cảnh đội hình vẫn ở trên vùng đất có cảnh, không bay ra mép thế giới
  for (const p of planes) { const sh = new THREE.Mesh(new THREE.PlaneGeometry(9, 5), new THREE.MeshBasicMaterial({ color: '#000', transparent: true, opacity: .16, depthWrite: false })); sh.rotation.x = -Math.PI / 2; sh.visible = false; scene.add(sh); p.userData.shadow = sh;
    const foes = vehicles.filter(v => !v.userData.fly && v.userData.side && v.userData.side !== p.userData.side), fc = foes.length ? foes.reduce((m, v) => m.add(v.position), new THREE.Vector3()).multiplyScalar(1 / foes.length) : null;
    const target = fc ? { x: fc.x, z: fc.z } : p.userData.side === 'b' ? { x: 0, z: -24 } : { x: 0, z: 10 };
    const tHit = (p.position.z - target.z) / 11;
    if (/bomb|air|raid/.test(airWhat)) for (let k = 0; k < 3; k++) { const pi = p.userData.i || 0, tz = target.z + (k - 1) * 8 + (R() - .5) * 3, tx = target.x + p.position.x * .6 + (R() - .5) * 10, t0 = Math.max(.2, tHit - 1.6 + pi * 1.1 + k * .7); const pos = new THREE.Vector3(p.position.x, p.position.y - .8, p.position.z - 11 * t0); const g = new THREE.Vector3(tx, 0, tz); dropOn(scene, { position: g }, tx, tz); anim.push(...bomb(scene, pos, g, t0, t0 + 1.1)); }
    if (/strafe|gun|attack/.test(airWhat)) { const a0 = new THREE.Vector3(p.position.x * .5 - 4, 0, target.z + 8), b0 = new THREE.Vector3(p.position.x * .5 + 4, 0, target.z - 4); dropOn(scene, { position: a0 }, a0.x, a0.z); dropOn(scene, { position: b0 }, b0.x, b0.z); anim.push(...strafe(scene, a0, b0, Math.max(.2, tHit - .6))); } }
  S.planes = planes;
  // Khói xả sau xe tăng / xe tải đang nổ máy (cụm tròn xám đậm bay lên, tan dần, như phim mẫu).
  for (const v of vehicles.filter(q => !q.userData.fly && q.visible !== false && (q.userData.turret || q.userData.drive)).slice(0, 6)) {
    const pool = Array.from({ length: 4 }, (_, i) => { const m = fxSprite(v.userData.drive ? 'dark' : 'exhaust'); m.material.rotation = i; m.visible = false; scene.add(m); (scene.userData.near ||= []).push([m, 4.5]); return m; });   // khói xả vẽ tay có viền
    const big = v.userData.drive ? 1 : .55;
    const per = 1.8, off = (v.position.x * 7.3) % per;
    anim.push({ userData: { flick: T => { v.updateMatrixWorld(true); pool.forEach((m, i) => { const k = ((T + off + i * per / pool.length) % per) / per; const src = v.localToWorld(new THREE.Vector3(i % 2 ? .55 : -.55, 1.45, -3.35)); m.visible = true;
      m.position.set(src.x + k * 1.2, src.y + k * 2.6, src.z - k * 1.6 * (v.userData.drive ? -1 : 1)); m.scale.setScalar((.9 + k * 2.2) * big); m.material.opacity = k < .85 ? 1 : Math.max(0, 1 - (k - .85) / .15); /* cụm khói vẽ đặc, chỉ tan ở cuối */ }); } } });
  }
  // Lửa đầu nòng (sprite vàng, không viền mực) dùng chung cho pháo xe tăng và súng trường.
  const flashMat = (() => { const cv = document.createElement('canvas'); cv.width = cv.height = 128; const c = cv.getContext('2d'); c.translate(64, 64); c.fillStyle = '#ffd36b'; c.strokeStyle = '#2a2420'; c.lineWidth = 5; c.beginPath(); for (let i = 0; i < 16; i++) { const r = i % 2 ? 22 : 58, a = i * Math.PI / 8; c.lineTo(Math.cos(a) * r, Math.sin(a) * r); } c.closePath(); c.fill(); c.stroke(); c.fillStyle = '#fff6d8'; c.beginPath(); c.arc(0, 0, 16, 0, 7); c.fill(); const t = new THREE.CanvasTexture(cv); t.colorSpace = THREE.SRGBColorSpace; return new THREE.SpriteMaterial({ map: t, depthWrite: false }); })();
  const sounds2 = [], RF = rng(911 + Math.round(dur * 37) + crowd.length);
  const battleish = !L.indoor && !L.airfield && !peace && !quiet && sc.view !== 'cutaway';
  // Xe tăng bắn pháo: lửa đầu nòng, nòng giật lùi, khói nhỏ, đạn nổ ở xa phía trước, tiếng pháo thật.
  if (battleish) for (const v of vehicles.filter(q => q.userData.turret && !q.userData.fly && q.visible !== false).slice(0, 3)) {
    const tur = v.userData.turret, fl = new THREE.Sprite(flashMat.clone()); fl.scale.setScalar(2.2); fl.visible = false; scene.add(fl);
    const shots = []; for (let t = 1 + RF() * 2; t < dur - .6; t += 3.2 + RF() * 2.4) shots.push(t);
    for (const t of shots) { sounds2.push({ kind: 'cannon', t, pan: Math.max(-1, Math.min(1, v.position.x / 20)), gain: .9 });
      v.updateMatrixWorld(true); const dir = new THREE.Vector3(0, 0, 1).transformDirection(tur.matrixWorld), hit = v.position.clone().addScaledVector(dir, 34 + RF() * 10); hit.x += (RF() - .5) * 8; dropOn(scene, { position: hit }, hit.x, hit.z); anim.push(blast(scene, hit.x, hit.y, hit.z, t + .55, .7)); }
    anim.push({ userData: { flick: T => { const d = shots.map(t => T - t).filter(x => x >= 0 && x < .5), k = d.length ? Math.min(...d) : 9; const br = tur.children.find(m => m.geometry && m.geometry.parameters && m.geometry.parameters.height === 3.3);
      if (br) br.position.z = 2.85 - (k < .5 ? .45 * (1 - k / .5) : 0);
      fl.visible = k < .1; if (fl.visible) { tur.updateMatrixWorld(true); fl.position.copy(tur.localToWorld(new THREE.Vector3(0, 2.22, 4.9))); fl.material.rotation = T * 9; } } } });
  }
  // Lính bắn súng: lửa đầu nòng nhỏ ở tay người ngắm / đứng gác, tiếng súng trường thật, lệch trái phải theo chỗ đứng.
  if (battleish) { const gunners = crowd.filter(ac => /aim|guard|stand/.test(ac.userData.o && ac.userData.o.pose || '')).slice(0, 10);
    for (const ac of gunners) { const fl = new THREE.Sprite(flashMat.clone()), hh = (ac.userData.o && ac.userData.o.h) || 1.6; fl.scale.setScalar(.6); fl.visible = false; scene.add(fl);
      const shots = []; for (let t = .4 + RF() * 3; t < dur - .2; t += 1.6 + RF() * 3.2) shots.push(t);
      for (const t of shots) sounds2.push({ kind: 'rifle', t, pan: Math.max(-1, Math.min(1, ac.position.x / 14)), gain: .45 + RF() * .3, nat: ((timeline?.sides || [])[ac.userData.side === 'b' ? 1 : 0]?.id || '') });
      const side = ac.userData.o && ac.userData.o.look === -1 ? -1 : 1;
      anim.push({ userData: { flick: T => { const k = shots.some(t => T - t >= 0 && T - t < .08); fl.visible = k; if (k) fl.position.set(ac.position.x + side * hh * .42, ac.position.y + hh * .56, ac.position.z + .2); } } }); } }
  // Bước chân khi lính đi / chạy, tiếng hô khi xung phong
  if (!L.indoor) { const walkers = crowd.filter(ac => /walk|run/.test(ac.userData.o && ac.userData.o.pose || '')); if (walkers.length) { const run = walkers.some(ac => ac.userData.o.pose === 'run'); for (let t = .2; t < dur; t += run ? .32 : .5) sounds2.push({ kind: 'steps', t, pan: (RF() - .5) * .6, gain: Math.min(1.2, .5 + walkers.length * .04) }); if (run) for (let t = .6 + RF(); t < dur - .5; t += 3 + RF() * 3) sounds2.push({ kind: 'shout', t, pan: (RF() - .5), gain: 1 }); } }
  // Tiếng nền của cảnh (bản thu thật trong Muse): máy bay bay qua, động cơ xe tăng; trong khoang lái thì động cơ to, gần.
  { const snd = [], ground = vehicles.filter(v => !v.userData.fly && v.visible !== false), Rs = rng(7331 + Math.round(dur * 100) + (sc.place || '').length);
    if (planes.length && planes.every(p => p.userData.glider)) snd.push({ kind: 'warbed', t: 0, seconds: dur, pan: 0, gain: .5 });   // tàu lượn: chỉ tiếng gió, không tiếng máy
    else if (planes.length) { const pass = Math.max(.5, Math.min(dur, (planes[0].position.z + 20) / 11)); snd.push({ kind: 'plane', t: 0, seconds: Math.min(dur, pass + 1.8), pan: 0, gain: 1.6 + .15 * Math.min(3, planes.length) }); }
    if (ground.length) snd.push({ kind: 'engine', t: 0, seconds: dur, pan: 0, gain: ground.some(v => v.userData.drive) ? 1.0 : .25 });
    if (ground.some(v => v.userData.drive)) snd.push({ kind: 'tracks', t: 0, seconds: dur, pan: 0, gain: .9 });   // tiếng xích khi xe chạy
    const divers = /stuka|dive|ju.?87|dauntless|sbd/i.test(JSON.stringify(sc.nativeStage?.battle?.units || [])) ? planes : [];   // máy bay bổ nhào: tiếng rít trước lúc thả bom
    if (divers.length) { const p0 = divers[0], tDive = Math.max(0, (p0.position.z - 0) / 11 - 5.5); snd.push({ kind: 'dive', t: tDive, pan: 0, gain: 1.1 }); if (divers.length > 2) snd.push({ kind: 'dive', t: tDive + 1.6, pan: .4, gain: .8 }); }
    if (/radio|wireless/i.test(JSON.stringify(sc.captions || []) + (sc.narration || ''))) snd.push({ kind: 'radio', t: 1 + Rs() * 2, pan: -.2, gain: .9 });
    if (L.airfield && !planes.length) snd.push({ kind: 'plane', t: 0, seconds: dur, pan: .3, gain: .5 });
    if (!L.indoor) snd.push({ kind: 'warbed', t: 0, seconds: dur, pan: 0, gain: 1.0 });
    // Súng xa nổ lẻ tẻ ở trận / trại tiền tuyến (không phải phòng họp, sân bay yên)
    if (!L.indoor && !L.airfield && !peace) for (let t = .8 + Rs() * 1.5; t < dur - .4; t += 1.8 + Rs() * 2.6) snd.push({ kind: Rs() < .3 ? 'mg' : 'rifle', t, pan: (Rs() - .5) * 1.6, gain: .29 });   // < .3: bản thu tiếng súng ở xa
    // Sau khi bom nổ: lửa cháy tiếp đến hết cảnh
    const big = (S.scene.userData.sounds || []).filter(e => e.kind === 'boom'), firstBoom = big.length ? Math.min(...big.map(e => e.t)) : null;
    if (firstBoom != null && firstBoom < dur - 1) snd.push({ kind: 'fire', t: firstBoom + .4, seconds: dur - firstBoom - .4, pan: 0, gain: 1.4 });
    S.sounds = [...snd, ...sounds2]; }
  const convo = (() => { const g = { a: leads.filter(q => q.userData.side !== 'b'), b: leads.filter(q => q.userData.side === 'b') }; return g.a.length > 1 ? g.a : g.b.length > 1 ? g.b : leads.length > 1 ? leads : []; })();
  S.onStep = T => {
    for (const p of planes) if (p.userData.shadow) { p.userData.shadow.position.set(p.position.x + 2, .06, p.position.z - 1); }
    for (const ac of crowd) { const p = ac.userData.o && ac.userData.o.pose; if ((p === 'walk' || p === 'run') && ac.userData.z0 != null) { const v = p === 'run' ? 2.2 : .8; ac.position.z = ac.userData.z0 - T * v; ac.position.x = L.path(ac.position.z) + ac.userData.dx; } }
    for (const v of vehicles) { if (v.userData.drive) v.position.z = v.userData.z0 + v.userData.drive * T; if (v.userData.fly) { v.position.z = v.userData.z0 + v.userData.fly * T; if (v.userData.prop) v.userData.prop.rotation.z = T * 40; } }
    for (const g of anim) g.userData.flick && g.userData.flick(T);
    for (const ac of leads) { const f = T / dur, ks = ac.userData.keys; let k = ks[0]; for (const q of ks) if (q.f <= f + 1e-6) k = q; if (k) { ac.userData.o.pose = k.pose; ac.userData.o.face = sc.thumb && sc.thumb.face && (sc.thumb.who ? ac.userData.id === sc.thumb.who : true) ? sc.thumb.face : combat && (k.face === 'smile' || k.face === 'calm') && k.pose !== 'cheer' ? 'grim' : k.face; if (sc.thumb && /stand|talk|reach|give|sit/.test(k.pose)) ac.userData.o.pose = sc.thumb.pose || 'stand'; if (combat && !ac.userData.o.eye) ac.userData.o.eye = [3.5, 0]; if (k.look === 'left') ac.userData.o.look = -1; else if (k.look === 'right') ac.userData.o.look = 1; else if (k.look) { const o = leads.find(q => q.userData.id === k.look); if (o) ac.userData.o.look = o.position.x > ac.position.x ? 1 : -1; } } }

    // Hai người cùng nhóm thì nói qua lại (miệng mấp máy, tay ra hiệu), người nghe gật / nhìn; thỉnh thoảng đưa tay về phía nhau.
    // Miệng chỉ mấp máy khi đang có lời đọc (theo giờ câu của phụ đề / giọng); lúc ngắt câu thì ngậm lại.
    const now = sc.t0 + T, caps = sc.captions || [], saying = !caps.length || caps.some(q => now >= q.t0 && now < q.t1 - .05);
    const quoting = (sc.explain || []).find(x => x.kind === 'quote' && x.who && T / dur >= x.f0 && T / dur < x.f1);
    for (const ac of leads) if (!convo.includes(ac)) ac.userData.o.talking = !!quoting && quoting.who === ac.userData.id && saying;
    const shotNow = (S.shots || []).find(q => T / dur >= q.a && T / dur < q.b), solo = shotNow && shotNow.focus && shotNow.focus.length === 1 ? convo.indexOf(shotNow.focus[0]) : -1;   // cận một người thì người đó là người nói
    if (convo.length > 1) { const turn = solo >= 0 ? solo : Math.floor(T / 2.6) % convo.length; convo.forEach((ac, i) => { const o = ac.userData.o, base = o.pose; o.talking = saying && (quoting ? quoting.who === ac.userData.id : i === turn) && !/fall|run|aim/.test(base);
      if (o.talking && (base === 'stand' || base === 'talk')) o.pose = (Math.floor(T / 2.6) % 3 === 2) ? 'reach' : 'talk'; else if (!o.talking && (base === 'talk' || base === 'reach' || base === 'stand' || base === 'give')) o.pose = Math.floor(T / 2.6) % 4 === 3 ? 'give' : 'stand';   // người nghe thỉnh thoảng đưa đồ / chìa tay (tương tác như phim mẫu)
      o.tilt = o.talking ? Math.sin(T * 3.1 + i) * .06 : Math.sin(T * 1.3 + i) * .03 - .04; }); }
    if (sc.thumb && sc.thumb.face) for (const ac of leads) if (!sc.thumb.who || ac.userData.id === sc.thumb.who) Object.assign(ac.userData.o, { face: sc.thumb.face, talking: false, noBlink: true, tilt: 0 });   // ảnh bìa: nét mặt mạnh, mắt mở, không mấp máy
  };
  S.leads = leads; S.kitA = a; S.kitB = b;
  S.kitOf = id => { const x = (sc.actors || []).find(q => q.id === id); return x ? kitSide(x.side) : a; };
  const idx = (timeline?.scenes || []).indexOf(sc), prev = idx > 0 ? timeline.scenes[idx - 1] : null;
  scene.userData.figs = [...leads, ...crowd]; scene.userData.gveh = vehicles.filter(v => !v.userData.fly);   // người to bị mép khung cắt (đầu nhô lên từ mép dưới, mặt nửa ở mép bên) thì bỏ khỏi cú máy đó
  S.shots = shotsFor(sc, L, leads, R, { people: [...leads, ...crowd], walkers: crowd.filter(q => /walk|run/.test(q.userData.o?.pose || '')), far: crowd.filter(q => q.position.z < -15), walking: walkB && crowd.length > 0, vehicles, wallSide: L.wall, rhythm: timeline?.rhythm, opener: !prev || prev.place !== sc.place || R() < .3 });
  if (L.inside) S.sounds = [{ kind: 'engine', t: 0, seconds: dur, pan: 0, gain: 2 }, { kind: 'tracks', t: 0, seconds: dur, pan: 0, gain: 1.2 }];
  if (L.inside) {   // khoang lái: góc nhìn người lái, cận khe nhìn, cận đồng hồ, cận tay kéo cần — đổi góc mỗi ~2 giây như phim mẫu
    const A = [
      { p0: [0, 1.55, 1.35], p1: [0, 1.5, 1.2], l0: [-.2, 1.45, -2.5], l1: [-.1, 1.4, -2.5], fov: 62, posFn: k => new THREE.Vector3(Math.sin(k * 20) * .012, 1.52 + Math.sin(k * 33) * .01, 1.3 - k * .12) },
      { p0: [0, 2.45, -.7], p1: [0, 2.48, -1.05], l0: [0, 2.6, -2.43], l1: [0, 2.6, -2.43], fov: 40 },
      { p0: [-1.0, 1.35, -.9], p1: [-.95, 1.32, -1.15], l0: [-1.05, 1.2, -2.55], l1: [-1.0, 1.2, -2.55], fov: 40 },
      { p0: [.95, 1.35, .15], p1: [.85, 1.3, 0], l0: [0, 1.0, -1.25], l1: [0, 1.0, -1.3], fov: 46 },
      { p0: [1.0, 1.35, -.9], p1: [.95, 1.32, -1.15], l0: [1.0, 1.2, -2.55], l1: [.95, 1.2, -2.55], fov: 40 }];
    const rq = timeline?.rhythm && Array.isArray(timeline.rhythm.q) && timeline.rhythm.q.length > 2 ? timeline.rhythm.q : null;   // có video mẫu: góc trong khoang xe cũng đổi theo nhịp mẫu
    if (rq) { const lens = rhythmLens(rq, dur, R); let acc = 0; S.shots = lens.map((l, i) => { const a = acc / dur; acc += l; return { a, b: i === lens.length - 1 ? 1 : acc / dur, ...A[i % A.length], move: 'drift' }; }); }
    else { const n = Math.max(2, Math.min(6, Math.round(dur / 2.2))); S.shots = Array.from({ length: n }, (_, i) => ({ a: i / n, b: (i + 1) / n, ...A[i % A.length], move: 'drift' })); } }
  if (sc.view === 'cutaway' && !L.inside) {
    let tk = vehicles.find(v => v.userData.turret); if (!tk) { tk = tank2({ col: TANK_COL[(timeline?.sides || [])[0]?.id || ''] || (SD.a.helmetCol && SD.a.helmet === 'helmet' ? SD.a.helmetCol : '#5f7d3a'), nation: (timeline?.sides || [])[0]?.id || '' }); dropOn(scene, tk, 0, 4); tk.rotation.y = Math.PI / 2; scene.add(tk); vehicles.push(tk); const bl = new THREE.Mesh(new THREE.CircleGeometry(1, 24), new THREE.MeshBasicMaterial({ color: '#3a3833', transparent: true, opacity: .28, depthWrite: false })); bl.rotation.x = -Math.PI / 2; bl.scale.set(2.3, 4, 1); bl.position.y = .05; bl.userData.noInk = true; tk.add(bl); }
    tk.traverse(q => { if (q.isMesh) q.castShadow = false; }); { const bl2 = tk.children.find(q => q.geometry && q.geometry.type === 'CircleGeometry'); if (bl2) { bl2.material.opacity = .5; bl2.scale.set(.85, 3.7, 1); bl2.position.x = -.1 * Math.sign(bl2.position.x || 1); } }   // bổ dọc: bóng sát dưới xe, không bóng đổ xa nên không trông như lơ lửng
    tk.userData.drive = 0;
    for (const v of vehicles) if (v !== tk && !v.userData.fly && v.position.distanceTo(tk.position) < 14) v.visible = false;   // xe khác không che cảnh bổ dọc
    const P = tk.position;
    tk.updateMatrixWorld(true); const W = (x, y, z) => { const v = tk.localToWorld(new THREE.Vector3(x, y, z)); return [v.x, v.y, v.z]; };   // máy quay đứng ngang hông xe (trục x của xe), nhìn vào chỗ bổ
    const far = cutOpen(tk, new THREE.Vector3(...W(7, 2.4, 0)));
    [[-.1, .78, 2.0, 'calm'], [.35, .9, .35, 'grim'], [0, 1.66, -.4, 'worry'], [0, .78, -1.2, 'calm']].forEach(([x, y, z, face], i) => { const c = chibi({ kitDef: SD.a, face, pose: 'sit', h: 1.15, phase: i, mus: i === 1 }); c.position.set(far * .35 + x * .3, y, z); tk.add(c); });
    sc.explain = (sc.explain || []).filter(x => x.kind !== 'xray');
    S.sounds = [{ kind: 'engine', t: 0, seconds: dur, pan: 0, gain: 1.4 }, { kind: 'warbed', t: 0, seconds: dur, pan: 0, gain: 1.3 }, ...(/radio|wireless/i.test(JSON.stringify(sc.captions || []) + (sc.narration || '')) ? [{ kind: 'radio', t: Math.min(dur - 2, 2.5), pan: -.3, gain: .9 }] : [])];
    const crewZ = [2.0, .35, -.4, -1.2], crewY = [1.3, 1.45, 2.2, 1.3], m = Math.max(3, Math.min(7, Math.round(dur / 2.1)));   // toàn cảnh rồi cận từng người trong kíp, đổi góc mỗi ~2 giây
    S.shots = Array.from({ length: m }, (_, i) => { if (i === 0 || i === m - 1) return { a: i / m, b: (i + 1) / m, p0: W(-far * 8.4, 2.6, 1.4), p1: W(-far * 7.4, 2.4, .6), l0: W(far * .2, 1.25, .3), l1: W(far * .2, 1.25, 0), fov: 38, move: 'drift' };
      const c = (i - 1) % 4, z = crewZ[c], y = crewY[c]; return { a: i / m, b: (i + 1) / m, p0: W(-far * 2.6, y + .25, z + .5), p1: W(-far * 2.2, y + .2, z + .2), l0: W(far * .3, y, z), l1: W(far * .3, y, z), fov: 34, move: 'drift' }; });
  }
  if (L.airfield && !leads.length && !planes.length) { const V = (x, y, z) => [x, y, z], n = Math.max(2, Math.min(5, Math.round(dur / 4)));
    const kinds = ['row', 'low', 'high', 'row', 'low'];
    S.shots = kinds.slice(0, n).map((k, i) => { const a = i / n, b = (i + 1) / n;
      if (k === 'row') return { a, b, p0: V(-1.5, 5.2, 15.5), p1: V(-2.6, 5, 14.6), l0: V(-14, .4, 9), l1: V(-14.5, .4, 8.6), fov: 48, move: 'drift' };
      if (k === 'low') return { a, b, p0: V(-10, 1.2, 21), p1: V(-6, 1.3, 20), l0: V(2, 1.6, 8), l1: V(4, 1.6, 8), fov: 46, move: 'drift' };
      return { a, b, p0: V(30, 22, 40), p1: V(22, 20, 34), l0: V(0, 0, -20), l1: V(0, 0, -22), fov: 42, move: 'reveal' }; }); }
}

// Độ dài các cú máy của một cảnh theo nhịp video mẫu (rq: 21 mốc phân vị độ dài cú, xem toon-rhythm.cjs); cú cuối nhận phần còn lại, không để mẩu quá ngắn.
function rhythmLens(rq, dur, R) {
  const pickLen = u => { const x = Math.min(.9999, Math.max(0, u)) * (rq.length - 1), i = Math.floor(x); return rq[i] + (rq[i + 1] - rq[i]) * (x - i); }, lens = [];
  for (let t = 0; t < dur - .01 && lens.length < 24;) { let l = pickLen(R()); if (dur - t - l < Math.max(.9, rq[2])) l = dur - t; lens.push(l); t += l; }
  return lens.length ? lens : [dur];
}

// Góc máy kiểu phim giải thích: cú máy ~4 giây, đổi liên tục giữa toàn cảnh, nhóm người, cận (hậu cảnh mờ), qua vai, góc thấp, nhìn sang phe kia, đi theo đoàn quân, cận xe.
function shotsFor(sc, L, leads, R, ctx) {
  const thumb = !!(sc.thumb && leads.length), star = thumb ? (leads.find(q => q.userData.id === sc.thumb.who) || leads.find(q => q.userData.id === 'me') || leads[0]) : null;   // ảnh bìa: MỘT cú cận người chính suốt cảnh
  // Nhịp cắt theo video mẫu (toon-rhythm.cjs): độ dài từng cú lấy từ phân bố của video mẫu, dài ngắn xen kẽ; không có mẫu thì ~2,3 giây một cú như cũ.
  const rq = !thumb && ctx.rhythm && Array.isArray(ctx.rhythm.q) && ctx.rhythm.q.length > 2 ? ctx.rhythm.q : null, dur0 = Math.max(.5, sc.t1 - sc.t0), lens = [];
  if (rq) lens.push(...rhythmLens(rq, dur0, R));
  const dur = dur0, n = thumb ? 1 : rq ? Math.max(1, lens.length) : Math.max(2, Math.min(8, Math.round(dur / 2.3))), out = [], V = (x, y, z) => [x, y, z], sky = ctx.vehicles.filter(v => v.userData.fly);
  const kinds = thumb ? ['close'] : sky.length ? ['sky', 'chase', ...(ctx.vehicles.some(q => !q.userData.fly) ? ['vehicle'] : [])] : [ctx.opener ? 'wide' : 'group'];
  const pool = sky.length ? ['sky', 'chase', ...(ctx.vehicles.some(q => !q.userData.fly) ? ['vehicle', 'vehicle'] : []), ...(leads.length ? ['group', 'close', 'low'] : ctx.walking ? ['track', 'chase'] : ['chase', 'sky'])]   /* cảnh trên trời không có ai dưới đất: máy luôn thấy đội hình bay, không quay mặt đất trống */ : !leads.length ? ['wide', ...(ctx.walking ? ['track', 'track'] : []), 'enemy', ...(ctx.vehicles.length ? ['vehicle', 'vehicle'] : [])] : L.indoor ? ['group', 'close', 'ots', 'close', ...(leads.length > 1 ? ['two', 'two'] : [])] : ['group', 'close', 'close', 'close', ...(leads.length > 1 ? ['two', 'two', 'two', 'ots'] : ['group']), 'low', ...(ctx.walking ? ['track'] : []), ...(ctx.wallSide ? ['enemy'] : []), ...(ctx.vehicles.length ? ['vehicle', 'vehicle'] : [])];
  let last = kinds[kinds.length - 1]; for (let i = kinds.length; i < n; i++) { let k; do { k = pool[Math.floor(R() * pool.length)]; } while (k === last && pool.length > 1); kinds.push(k); last = k; }
  if (rq && kinds.length > n) kinds.length = n;   // cảnh ngắn theo nhịp mẫu: không nhiều cú hơn số chỗ cắt
  if (L.indoor) kinds[0] = 'group';
  if (sky.length && ctx.vehicles.some(q => !q.userData.fly)) kinds[kinds.length - 1] = 'vehicle';   // cảnh không kích kết bằng xe tăng đang bị đánh, không bỏ trống khung
  // Cắt đúng lúc câu mới bắt đầu (như phim mẫu): mỗi chỗ cắt dời về đầu câu gần nhất (lệch không quá 12% cảnh).
  const capF = (sc.captions || []).map(q => (q.t0 - sc.t0) / dur).filter(x => x > .08 && x < .92), edges = [0];
  const tol = rq ? Math.min(.12, .6 / dur) : .12;   // theo mẫu: dời chỗ cắt về đầu câu nhưng không lệch quá 0,6 giây, giữ nhịp mẫu
  for (let i = 1, acc = 0; i < n; i++) { acc += lens[i - 1] || 0; const want = rq ? acc / dur : i / n, near = capF.reduce((b, x) => Math.abs(x - want) < Math.abs(b - want) ? x : b, want); edges.push(Math.abs(near - want) < tol && near > edges[edges.length - 1] + .08 ? near : want); }
  edges.push(1);
  kinds.forEach((kind, i) => {
    if (kind === 'enemy' && !ctx.wallSide && !(ctx.far || []).length) kind = 'wide';   // không có ai ở phía kia thì không quay khoảng đất trống
    if ((kind === 'two' || kind === 'ots') && leads.length > 1 && leads[0].position.distanceTo(leads[1].position) > 6) kind = 'close';   // hai người đứng xa nhau: cú máy giữa hai người chỉ thấy đất trống   // không có ai ở phía kia thì không quay khoảng đất trống
    const who = star || (leads.length ? leads[Math.floor(R() * leads.length)] : null), t = who ? who.position.clone() : new THREE.Vector3(0, 0, 10), h = t.y - (who && who.userData.o.pose === 'sit' ? .6 : 0);   // người đang ngồi: hạ máy theo, không để đầu tụt xuống mép dưới khung
    // xe đứng sát máy quay hoặc chắn giữa máy và người được quay thì quay từ phía bên kia (không để thân xe che kín khung)
    const gnd = ctx.vehicles.filter(q => !q.userData.fly), blocked = (cx, cz) => gnd.some(v => { const px = v.position.x - cx, pz = v.position.z - cz, dx = t.x - cx, dz = t.z - cz, L2 = dx * dx + dz * dz || 1, k = Math.max(0, Math.min(1, (px * dx + pz * dz) / L2)); return Math.hypot(px, pz) < 6 || Math.hypot(px - k * dx, pz - k * dz) < 3; });
    let s = R() < .5 ? -1 : 1, flipC = 1; if (who && gnd.length && /group|low|close/.test(kind)) { const off = kind === 'group' ? [4.4, 6.8] : kind === 'low' ? [2, 4.2] : [1.1, 3.3], lk0 = who.userData.o.look || 1; if (kind === 'close') { if (blocked(t.x + lk0 * off[0], t.z + off[1]) && !blocked(t.x - lk0 * off[0], t.z + off[1])) flipC = -1; } else if (blocked(t.x + s * off[0], t.z + off[1])) s = -s; }
    let p0, p1, l0, l1, fov = 36, dof = 0, focus = null;
    if (kind === 'wide' && leads.length && !L.indoor) { const c = leads.reduce((m, q) => m.add(q.position), new THREE.Vector3()).multiplyScalar(1 / leads.length), sx = (R() - .5) * 6; p0 = V(c.x + sx, c.y + 4.2, c.z + 12); p1 = V(c.x + sx * .7, c.y + 3.6, c.z + 10); l0 = V(c.x, c.y + 1, c.z - 2); l1 = V(c.x, c.y + 1, c.z - 2); fov = 40; }
    else if (kind === 'wide') { const lz = L.indoor ? 0 : ctx.wallSide ? -8 : 2, sx = (R() - .5) * 10; p0 = V(sx, L.indoor ? 3.2 : (leads.length ? 5.2 : 7.5), lz + (L.indoor ? 6.5 : leads.length ? 15 : 24)); p1 = V(sx * .6, L.indoor ? 2.9 : (leads.length ? 4.6 : 6.5), lz + (L.indoor ? 5.8 : leads.length ? 12 : 19)); l0 = V(0, 1.5, lz - 2); l1 = V(0, 2, lz - 4); }
    else if (kind === 'group' && who) { const k = L.indoor ? .55 : 1; p0 = V(t.x + s * 4.4 * k, h + 2.3 * k + .4, t.z + 6.8 * k); p1 = V(t.x + s * 3.8 * k, h + 2.1 * k + .4, t.z + 6 * k); l0 = V(t.x, h + 1.1, t.z - 1); l1 = V(t.x, h + 1.2, t.z - 1); fov = 34; }
    else if (kind === 'two' && leads.length > 1) { const A = leads[0].position, B = leads[1].position, m = A.clone().add(B).multiplyScalar(.5), d = new THREE.Vector3().subVectors(B, A).setY(0), w = Math.max(1.2, d.length()), nrm = new THREE.Vector3(-d.z, 0, d.x).normalize(); if (nrm.z < 0) nrm.negate(); const dist = Math.max(3.4, 1.8 + w * .9);   // đủ xa để thấy hai người tới ngực, không còn hai cái đầu to bị mép dưới cắt
      p0 = V(m.x + nrm.x * dist, m.y + 1.75, m.z + nrm.z * dist); p1 = V(m.x + nrm.x * (dist - .8) - nrm.z * .9, m.y + 1.68, m.z + nrm.z * (dist - .8) + nrm.x * .9); l0 = V(m.x, m.y + 1.3, m.z); l1 = V(m.x, m.y + 1.32, m.z); fov = 36; dof = 6; focus = [leads[0], leads[1]]; }
    else if (kind === 'close' && who) { const lk = (who.userData.o.look || 1) * flipC; p0 = V(t.x + lk * 1.4, h + 1.6, t.z + 3.6); p1 = V(t.x + lk * .6, h + 1.5, t.z + 2.8);   /* trôi rõ hơn: cận người đứng yên vẫn thấy máy chuyển động */ l0 = V(t.x, h + 1.35, t.z); l1 = V(t.x, h + 1.38, t.z); fov = 30; dof = 7; focus = [who];
      if (thumb) { who.updateMatrixWorld(true); const bb = new THREE.Box3().setFromObject(who), tall = Math.max(.8, bb.max.y - bb.min.y), fy = bb.max.y - tall * .3, d = tall * 1.25;   /* đo người thật (to nhỏ, đứng trên mỏm đá) để mặt luôn nằm giữa khung */
        p0 = V(t.x + lk * d * .42, fy + tall * .03, t.z + d); p1 = V(t.x + lk * d * .4, fy + tall * .03, t.z + d * .98); l0 = l1 = V(t.x - lk * tall * .24, fy - tall * .04, t.z); fov = 32; dof = 9; } }   /* ảnh bìa: mặt to lệch một bên, nửa kia chừa cho chữ */
    else if (kind === 'ots' && leads.length > 1) { const A = leads[0].position, B = leads[1].position, d = new THREE.Vector3().subVectors(A, B).setY(0).normalize(); p0 = V(B.x - d.x * 3 + 1.8, B.y + 2.5, B.z - d.z * 3 + 4.2); p1 = V(B.x - d.x * 2.8 + 1.6, B.y + 2.4, B.z - d.z * 2.8 + 3.9);   /* qua vai từ cao và xa hơn: vai người trước chỉ ở góc khung */ l0 = V(A.x, A.y + 1.3, A.z); l1 = V(A.x, A.y + 1.3, A.z); fov = 32; dof = 6; focus = [leads[0], leads[1]]; }
    else if (kind === 'low' && who) { p0 = V(t.x + s * 2, h + .35, t.z + 4.2); p1 = V(t.x + s * 1.6, h + .4, t.z + 3.6); l0 = V(t.x, h + 1.7, t.z); l1 = V(t.x, h + 1.8, t.z); fov = 38; dof = 4; focus = [who]; }
    else if (kind === 'track' && (ctx.walkers || []).length) {
      // Đi theo đoàn quân đang tiến: máy bám theo tâm đoàn từ bên hông, không quay chỗ đất đoàn đã đi qua.
      const wk = ctx.walkers, mid = () => { const m = new THREE.Vector3(); for (const q of wk) m.add(q.position); return m.multiplyScalar(1 / wk.length); }, m0 = mid();
      const shot = { a: edges[i], b: edges[i + 1], p0: V(m0.x + s * 7, 1.8, m0.z + 3), p1: V(m0.x + s * 7, 1.8, m0.z + 1), l0: V(m0.x, 1.2, m0.z - 1), l1: V(m0.x, 1.2, m0.z - 1), fov: 34, kind };
      shot.posFn = k => { const m = mid(); return new THREE.Vector3(m.x + s * (7.5 - k * 1.5), 1.8, m.z + 3.5 - k * 2.5); }; shot.lookFn = () => { const m = mid(); return new THREE.Vector3(m.x, 1.2, m.z - 1); };
      out.push(shot); return; }
    else if (kind === 'track') { const z = 8 + R() * 6; p0 = V(-8, 1.8, z + 2); p1 = V(-8, 1.8, z - 4); l0 = V(0, 1.2, z - 2); l1 = V(0, 1.2, z - 8); fov = 34; }
    else if (kind === 'enemy' && !ctx.wallSide) { const f = ctx.far, c = f.reduce((m, q) => m.add(q.position), new THREE.Vector3()).multiplyScalar(1 / f.length); p0 = V(c.x + s * 3.5, 2, c.z + 13); p1 = V(c.x + s * 2.5, 2.2, c.z + 10); l0 = V(c.x, 1.3, c.z); l1 = V(c.x, 1.4, c.z - 1); fov = 34; }
    else if (kind === 'enemy') { const z = ctx.wallSide ? -18 : -26; p0 = V(s * 3, 1.6, z + 16); p1 = V(s * 2.2, 1.9, z + 13); l0 = V(0, ctx.wallSide ? 6 : 1.6, z); l1 = V(0, ctx.wallSide ? 6.5 : 1.8, z); fov = 34; }
    else if (kind === 'vehicle' && ctx.vehicles.length) { const gnd = ctx.vehicles.filter(q => !q.userData.fly), pickV = gnd.length ? gnd : ctx.vehicles, vv = pickV[Math.floor(R() * pickV.length)], v = vv.position.clone(), up = ctx.vehicles.find(q => q.userData.fly) ? 0 : 0;
      /* phía máy quay có ít người đứng gần hơn; người vẫn sát ống kính thì lùi máy ra, không để người bị mép khung cắt ngang */
      const gap = (sx, back) => { const cx = v.x + sx * 6, cz = v.z + 6 + back, dx = v.x - cx, dz = v.z - cz, L2 = dx * dx + dz * dz; let m = 99;
        for (const q of ctx.people || []) { const px = q.position.x - cx, pz = q.position.z - cz, k = Math.max(0, Math.min(1, (px * dx + pz * dz) / L2)), d = Math.hypot(px - k * dx, pz - k * dz), along = Math.sqrt(L2) * k;   /* người đứng giữa máy quay và xe, gần máy */
          m = Math.min(m, Math.hypot(px, pz) < 6.5 ? Math.hypot(px, pz) : along < 7 && d < 2.2 ? d + 3 : 99); } return m; };
      let ss = gap(s, 0) >= gap(-s, 0) ? s : -s, back = 0; while (back < 12 && gap(ss, back) < 6.5) back += 2;
      p0 = V(v.x + ss * 7, Math.max(2.4, v.y - 1) + back * .2, v.z + 8 + back); p1 = V(v.x + ss * 6, Math.max(2.2, v.y - 1.2) + back * .2, v.z + 6 + back); l0 = V(v.x, v.y + 1.2 + up, v.z - 1); l1 = V(v.x, v.y + 1.2, v.z - 2); fov = 34;
      if (vv.userData.drive) { /* xe đang chạy: máy giữ khoảng cách với xe, không để xe chạy tới che kín khung */ const o0 = new THREE.Vector3(...p0).sub(v), o1 = new THREE.Vector3(...p1).sub(v), shot = { a: edges[i], b: edges[i + 1], p0, p1, l0, l1, fov, kind };
        shot.posFn = k => vv.position.clone().add(o0.clone().lerp(o1, k)); shot.lookFn = k => vv.position.clone().add(new THREE.Vector3(0, 1.2, -1 - k)); out.push(shot); return; } }
    else if ((kind === 'sky' || kind === 'chase') && sky.length) {
      // Máy quay bám theo đội hình máy bay: «sky» đứng dưới đất ngước lên, «chase» bay phía sau trên cao nhìn xuống thấy cả lính dưới đất.
      const mid = () => { const m = new THREE.Vector3(); for (const v of sky) m.add(v.position); return m.multiplyScalar(1 / sky.length); }, gx = s * 16;
      p0 = V(gx, 1.6, 0); p1 = p0; l0 = V(0, 12, 0); l1 = l0; fov = 42;
      const shot = { a: edges[i], b: edges[i + 1], p0, p1, l0, l1, fov, kind };
      const chaseAt = (m, k) => new THREE.Vector3(m.x + 4 + s * 2.5 * k, m.y + 4.5 - 2 * k, m.z + 48 - 12 * k), chaseLook = m => new THREE.Vector3(m.x + 3, m.y - 2, m.z - 6);   /* bay theo sau, dần áp lại: không bay cùng tốc độ đội hình nên khung không đứng yên */
      const z0 = mid().z + (sky[0].userData.fly || 0) * edges[i] * dur, back = 12 + 5 * (sky.length - 1), far = m => Math.abs(m.z - back) > 45;   // đội hình bay quá xa chỗ máy đứng dưới đất: chuyển sang bay theo sau, không để máy bay chỉ còn chấm nhỏ ở chân trời
      if (kind === 'sky') { shot.posFn = k => { const m = mid(); return far(m) ? chaseAt(m, k) : new THREE.Vector3(gx, 1.6, z0 + (m.z - z0) * .45 - back); };   /* máy dưới đất chỉ dời theo một nửa: đội hình bay ngang qua khung */ shot.lookFn = () => { const m = mid(); return far(m) ? chaseLook(m) : m; }; }
      else { shot.posFn = k => chaseAt(mid(), k);   shot.lookFn = () => chaseLook(mid()); shot.fov = 44; }   // bay theo sau gần ngang tầm: thấy đường chân trời, máy bay rõ là đang bay
      out.push(shot); return; }
    else { p0 = V(4, 10, 32); p1 = V(3, 9, 27); l0 = V(0, 1.5, 0); l1 = V(0, 2, -2); }
    const move = kind === 'wide' || kind === 'enemy' ? (R() < .6 ? 'reveal' : 'drift') : kind === 'group' || kind === 'vehicle' ? (R() < .5 ? 'orbit' : 'reveal') : kind === 'ots' ? 'drift' : R() < .35 ? 'reveal' : 'drift';
    out.push({ a: edges[i], b: edges[i + 1], p0, p1, l0, l1, fov, dof, focus, who: kind === 'group' || kind === 'close' || kind === 'low' ? who : null, kind, move, orbit: .4 + R() * .4 });
  });
  return out;
}
