// Các địa hình chiến tranh mới (biển, không chiến, sân bay, làng, núi, bãi đổ bộ, sa mạc, tuyết, sông) và trang bị / máy quay theo thời kỳ.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const Plan = require('../src/life-plan.js');
const root = path.join(__dirname, '..');
const NEW = ['sea', 'sky', 'airfield', 'hamlet', 'mountain', 'landing', 'desert', 'snow', 'river'];

test('địa hình mới có trong bộ viết truyện chiến tranh, đủ chỗ ngồi và chỗ đứng, không lọt vào truyện đời thường', () => {
  for (const p of NEW) {
    const P = Plan.PLACES[p];
    assert.ok(P && P.war, `${p} là nơi chiến tranh`);
    assert.ok(P.seats.length >= 2 && P.stands.length >= 6, `${p} đủ chỗ`);
    assert.ok(Plan.placeNames(true).includes(p) && !Plan.placeNames(false).includes(p), `${p} chỉ xuất hiện khi viết truyện chiến tranh`);
  }
});

test('từ khóa đổi đúng nơi trong truyện chiến tranh; truyện đời thường không bị đổi bậy (airport, office, friendship…)', () => {
  const war = { harbor: 'sea', warship: 'sea', cockpit: 'sky', bomber: 'sky', runway: 'airfield', airstrip: 'airfield', war_village: 'hamlet', village: 'hamlet', mountain_pass: 'mountain', hillside: 'mountain', beachhead: 'landing', beach: 'landing', dunes: 'desert', blizzard: 'snow', river_crossing: 'river', riverbank: 'river', trench: 'trench', castle: 'fortress' };
  for (const [k, v] of Object.entries(war)) assert.equal(Plan.placeOf(k, true), v, `${k} → ${v}`);
  for (const k of ['airport', 'office', 'friendship', 'ice cream', 'seat', 'seaside cafe', 'passport office']) assert.ok(!NEW.includes(Plan.placeOf(k)), `đời thường: ${k} → ${Plan.placeOf(k)}`);
  assert.equal(Plan.placeOf('village'), 'street'); assert.equal(Plan.placeOf('beach'), 'park');
  assert.ok(Plan.placeKnown('harbor', true) && !Plan.placeKnown('harbor', false));
});

test('thời cổ đại / hư cấu không có máy bay: sky và airfield được đổi sang thành lũy và doanh trại, thời hiện đại giữ nguyên', () => {
  const build = era => {
    const cast = [{ id: 'me', role: 'soldier', side: 'a', note: 'x' }, { id: 'kai', role: 'officer', side: 'b', note: 'y' }];
    const scenes = ['sky', 'airfield', 'sea', 'river'].map((place, i) => ({ place, tod: 'day', title: `T${i}`, narration: 'We crossed the water before the first light came over the ridge and nobody spoke about it afterwards.', actors: [{ id: 'me', at: 'stand1', beats: [{ s: 0, pose: 'hold_rifle', face: 'neutral' }] }] }));
    return Plan.normalizeScript({ title: 'Places', hook: 'h', cast, scenes, era, sides: era === 'ww2' ? ['us', 'de'] : [], weather: 'clear', signature: 's', theme: 't', context: 'c', keywords: ['k'] }).script;
  };
  assert.deepEqual(build('ancient').scenes.map(s => s.place), ['fortress', 'warcamp', 'sea', 'river']);
  assert.deepEqual(build('fiction').scenes.map(s => s.place), ['fortress', 'warcamp', 'sea', 'river']);
  assert.deepEqual(build('ww2').scenes.map(s => s.place), ['sky', 'airfield', 'sea', 'river']);
  const tl = Plan.compile(build('ww2'), { durations: [20, 20, 20, 20] });
  assert.deepEqual(tl.scenes.map(s => s.place), ['sky', 'airfield', 'sea', 'river']);
});

test('bộ đăng nhận ra địa hình mới', () => {
  const tl = ['sea', 'sky', 'landing'].map(p => Plan.placeOf(p, true));
  assert.deepEqual(tl, ['sea', 'sky', 'landing']);
});

test('Blender: mọi nơi chiến tranh mới đều có bộ dựng, màu nền, thẻ tên nơi và khai báo vòng lặp; bộ dựng nơi cũ có thêm xe cộ theo thời kỳ', () => {
  const py = fs.readFileSync(path.join(root, 'src', 'life-blender.py'), 'utf8');
  const world = fs.readFileSync(path.join(root, 'src', 'life-world.py'), 'utf8');
  for (const p of NEW) {
    assert.ok(new RegExp(`'${p}'\\s*:\\s*\\(`).test(py), `SETS có ${p}`);
    assert.ok(new RegExp(`'${p}'\\s*:\\s*'[^']+'`).test(py.slice(py.indexOf('CARD_PLACE'))), `CARD_PLACE có ${p}`);
    assert.ok(new RegExp(`'${p}'\\s*:\\s*build_`).test(world), `NEW_PLACES có ${p}`);
  }
  assert.ok(/NEW_WAR_PLACES/.test(py) && /ENV_VISIT/.test(py) && /VISITS/.test(py), 'đếm lần ghé để cùng một nơi vẽ khác nhau');
  for (const f of ['tank', 'fighter', 'bomber', 'helicopter', 'destroyer', 'landing_craft', 'galley', 'longship', 'catapult', 'trebuchet']) assert.ok(fs.readFileSync(path.join(root, 'src', 'life-vehicles.py'), 'utf8').includes(`def ${f}(`), `xe / tàu ${f}`);
});

test('máy quay phim tài liệu: nhiều hướng, ống kính, chuyển động; không còn cố định một hướng', () => {
  const py = fs.readFileSync(path.join(root, 'src', 'life-blender.py'), 'utf8');
  for (const k of ['def cam_dir', 'def _az_seq', 'dolly_in', 'crane_up', 'orbit', 'truck', 'def cam_drift']) assert.ok(py.includes(k), k);
  assert.ok(/abs\(v-last\)<14/.test(py), 'hai góc liền kề lệch nhau ít nhất 14 độ');
  assert.ok(/aperture_fstop=5\.0 if look_at else \(7\.1 if mode=='close' else 8\./.test(py), 'độ mờ phông nhẹ hơn');
  const svc = fs.readFileSync(path.join(root, 'src', 'life-service.cjs'), 'utf8');
  assert.ok(/WAR_LOOK = "unsharp=/.test(svc), 'làm nét sau khi phóng ảnh');
});

test('trang bị theo thời kỳ: ancient/fiction có bộ giáp riêng, ww2/vietnam có bộ theo nước', () => {
  const gear = fs.readFileSync(path.join(root, 'src', 'life-gear.py'), 'utf8');
  for (const k of ['def make_kit_ancient', 'def ancient_attach', 'corinthian', 'galea', 'greathelm', 'lorica', 'scutum', 'def build_arm', 'crossbow', 'KITS = {']) assert.ok(gear.includes(k), k);
  const human = fs.readFileSync(path.join(root, 'src', 'life-human.py'), 'utf8');
  assert.ok(/ERA in \('ancient', 'fiction'\)/.test(human) && /make_kit_ancient/.test(human) && /ancient_attach/.test(human));
});

test('xe, tàu, máy bay chi tiết cao và bộ giao chiến chuyển động có mặt, nạp đúng thứ tự', () => {
  const src = f => fs.readFileSync(path.join(root, 'src', f), 'utf8');
  const hd = src('life-vehicles-hd.py'), bat = src('life-battle.py'), blender = src('life-blender.py');
  for (const f of ['_tank_hd', '_truck_hd', '_jeep_hd', '_halftrack_hd', '_howitzer_hd', '_fighter_hd', '_bomber_hd', '_heli_hd', '_destroyer_hd', '_lc_hd', '_patrol_hd', 'hd_paint', '_track_loop']) assert.ok(hd.includes(`def ${f}(`), f);
  for (const k of ['VEH[_k] = _f', "VEH['tank'] = tank", 'WEIGHTED_NORMAL']) assert.ok(hd.includes(k), k);
  for (const f of ['battle_update', 'class Plume', 'class Boom', 'class Tracer', 'class Troop', 'class AnimWater', 'def add_ship', 'def sc_tanks', 'def sc_march', 'def sc_fight', 'def sc_airraid', 'def sc_siege', 'def sc_shell', 'def build_sea', 'def build_sky', 'def _crowd_bank', 'class CloudBank']) assert.ok(bat.includes(f), f);
  assert.ok(blender.indexOf('life-vehicles-hd.py') > blender.indexOf("'life-vehicles.py'") && blender.indexOf('life-vehicles-hd.py') < blender.indexOf("'life-battle.py'"), 'bản chi tiết nạp sau bản khối và trước bộ giao chiến');
  assert.ok(/HAVE_BATTLE/.test(blender) && /battle_update\(local\)/.test(blender), 'nhịp cập nhật mỗi khung hình');
  const cjs = src('life-blender.cjs');
  assert.ok(cjs.includes("'life-battle.py'") && cjs.includes("'life-vehicles-hd.py'"), 'bản cài đặt chép đủ tệp');
});

test('vũ khí tổ lái, súng chống tăng, cây theo loài và mùa, rừng nhiều tầng, mặt đất chi tiết, lửa thật có mặt trong mã', () => {
  const src = f => fs.readFileSync(path.join(root, 'src', f), 'utf8');
  const gear = src('life-gear.py'), hd = src('life-vehicles-hd.py'), bat = src('life-battle.py'), world = src('life-world.py'), blender = src('life-blender.py');
  for (const k of ["'bazooka'", "'panzerschreck'", "'rpg'", "elif kind == 'rpg'"]) assert.ok(gear.includes(k), k);
  for (const k of ['def _mortar_hd(', 'def _hmg_hd(', 'def deck_gun(', "('mortar', _mortar_hd)", "'mortar', 'hmg'}"]) assert.ok(hd.includes(k), k);
  for (const k of ['def crew_weapon(', "crew_weapon(rng, era, 0, 'hmg'", "crew_weapon(rng, era, 0, 'mortar'", 'def fire(x, y, z', '_fire_toy = fire', 'DG = (gx']) assert.ok(bat.includes(k), k);
  for (const k of ['TREE_SP = {', 'SEASON_HSV = {', "'oak'", "'poplar'", "'willow'", "'birch'", "'fruit'", "'jungle'", 'def build_jungle_vn(', 'def ground_detail(', "kind == 'grass'", '_war_env_core = war_env', 'TREE_SEASON']) assert.ok(world.includes(k), k);
  assert.ok(/TREE_SEASON\[0\]=None/.test(blender), 'mùa được đặt lại cho cảnh không phải chiến tranh');
});

test('công thức truyện cho nơi mới có giới hạn thời kỳ: máy bay / tàu hơi nước / bãi đổ bộ chỉ ww2 và Việt Nam', () => {
  const Plan = require('../src/life-plan.js');
  const need = { wb_convoy: ['ww2', 'vietnam'], wb_airlift: ['ww2', 'vietnam'], wb_landing: ['ww2', 'vietnam'], wb_voyage: ['ancient', 'fiction'] };
  for (const [id, eras] of Object.entries(need)) {
    const r = Plan.recipeOf(id);
    assert.ok(r, id);
    assert.deepEqual([...r.eras].sort(), [...eras].sort(), id);
    for (const pl of r.places) assert.ok(Plan.PLACES[pl], `${id}: nơi ${pl} có trong PLACES`);
  }
  for (const id of ['wb_snow', 'wb_desert', 'wh_hamlet', 'wh_mountain', 'wh_ferry']) assert.ok(Plan.recipeOf(id), id);
  for (const era of ['ancient', 'fiction']) {
    const seen = new Set(); const hist = [];
    for (let i = 0; i < 40; i++) { const r = Plan.selectRecipe({ category: 'war', era, history: hist }); seen.add(r.id); hist.unshift({ id: r.id, opening: '' }); }
    for (const bad of ['wb_airlift', 'wb_convoy', 'wb_landing']) assert.ok(!seen.has(bad), `${era} không có ${bad}`);
  }
  for (const era of ['ww2', 'vietnam']) {
    const seen = new Set(); const hist = [];
    for (let i = 0; i < 40; i++) { const r = Plan.selectRecipe({ category: 'war', era, history: hist }); seen.add(r.id); hist.unshift({ id: r.id, opening: '' }); }
    assert.ok(!seen.has('wb_voyage'), `${era} không có wb_voyage`);
    for (const ok of ['wb_airlift', 'wb_convoy']) assert.ok(seen.has(ok), `${era} có ${ok}`);
  }
});

test('lửa cộng sáng chập chờn, lá loang màu, đồi có tán rừng bằng shader, lính khác nhau từng người', () => {
  const read = (f) => fs.readFileSync(path.join(__dirname, '..', 'src', f), 'utf8');
  const bat = read('life-battle.py');
  assert.match(bat, /class Flicker/);
  assert.match(bat, /ShaderNodeAddShader/);
  assert.doesNotMatch(bat, /\b_axis\(/, 'hàm _axis của chiến đấu không được trùng tên với _axis của địa hình');
  assert.doesNotMatch(bat, /CREWDBG/);
  const world = read('life-world.py');
  assert.match(world, /def _canopy\(/);
  assert.match(world, /ShaderNodeTexVoronoi/);
  assert.doesNotMatch(world, /_hill_forest\(rng/);
  const hum = read('life-human.py');
  assert.match(hum, /self\.dirt/);
});
