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
