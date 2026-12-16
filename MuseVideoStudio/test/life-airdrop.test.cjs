// Thả dù tiếp tế và lính dù: Muse chỉ được dựng khi nguồn có ghi, đúng loại máy bay và năm.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { dropSourceIssues } = require('../src/life-airdrop.cjs');
const { checkNativeScene } = require('../src/life-native-validate.js');

const FIX = JSON.parse(fs.readFileSync(path.join(__dirname, 'fixtures', 'plei-airdrop-scene.json'), 'utf8'));
const clone = () => JSON.parse(JSON.stringify(FIX.nativeStage));
const ev = () => FIX.nativeStage.battle.events.find(e => e.kind === 'airdrop');

test('nguồn có thả dù thì airdrop hợp lệ, không có thì bị bỏ', () => {
  const events = [{ kind: 'airdrop' }];
  assert.deepEqual(dropSourceIssues('Máy bay Caribou thả các kiện hàng tiếp tế bằng dù xuống trại.', events), []);
  assert.deepEqual(dropSourceIssues('The camp was resupplied by airdrops from Caribous.', events), []);
  assert.equal(dropSourceIssues('Trại bị bao vây, pháo kích suốt đêm.', events).length, 1);
});

test('lính dù chỉ khi nguồn nói có nhảy dù; tiếp viện bằng trực thăng thì không', () => {
  const events = [{ kind: 'paradrop', side: 'a' }];
  assert.deepEqual(dropSourceIssues('Một đại đội lính dù nhảy xuống cánh đồng phía nam.', events), []);
  assert.deepEqual(dropSourceIssues('Paratroopers jumped over the drop zone at dawn.', events), []);
  const heli = dropSourceIssues('Quân tiếp viện được trực thăng chở tới, đổ xuống cách trại 5 km.', events);
  assert.equal(heli.length, 1);
  assert.match(heli[0], /trực thăng/);
});

test('cảnh Plei Me có thả hàng từ Caribou qua được kiểm tra', () => {
  assert.doesNotThrow(() => checkNativeScene(clone(), FIX.actors));
  assert.equal(ev().aircraft, 'cv2');
});

test('máy bay phải có trong period và không sớm hơn năm ra đời', () => {
  const a = clone(); a.battle.events.find(e => e.kind === 'airdrop').aircraft = 'c130';
  assert.throws(() => checkNativeScene(a, FIX.actors), /c130|period|máy bay/i);
  const b = clone(); b.period.year = 1958;
  assert.throws(() => checkNativeScene(b, FIX.actors));
});

test('độ cao và thời điểm thả phải hợp lý', () => {
  const a = clone(); a.battle.events.find(e => e.kind === 'airdrop').altitude = 900;
  assert.throws(() => checkNativeScene(a, FIX.actors));
  const b = clone(); b.battle.events.find(e => e.kind === 'airdrop').p = 99;
  assert.throws(() => checkNativeScene(b, FIX.actors));
  const c = clone(); c.battle.events.find(e => e.kind === 'airdrop').side = 'a';
  assert.throws(() => checkNativeScene(c, FIX.actors));
});

test('prompt trận đánh dặn chỉ thả dù khi nguồn ghi', () => {
  const src = fs.readFileSync(path.join(__dirname, '..', 'src', 'life-plan.js'), 'utf8');
  assert.match(src, /THẢ DÙ chỉ khi lời kể hoặc nguồn ghi rõ/);
  assert.match(src, /kind:"paradrop"/);
  assert.match(src, /cameraMode:"film"/);
});

test('lời kể có bao cát thì phải dựng tường bao cát, không khối trơn', () => {
  const { sandbagIssues } = require('../src/life-war-detail.cjs');
  const plain = [{ kind: 'beam', id: 'bao_cat', mat: Object.keys(FIX.nativeStage.materials)[0], from: [-13, .45, -5], to: [13, .45, -5], width: .7, thick: .9 }];
  assert.equal(sandbagIssues('Lính giữ trại nấp sau hàng bao cát.', plain).length, 1);
  assert.deepEqual(sandbagIssues('Lính giữ trại nấp sau hàng bao cát.', [{ ...plain[0], style: 'sandbags' }]), []);
  assert.deepEqual(sandbagIssues('Trời mưa suốt đêm.', plain), []);
  const ns = clone(); ns.objects.push({ ...plain[0], id: 'tuong_cat', style: 'sandbags' });
  assert.doesNotThrow(() => checkNativeScene(ns, FIX.actors));
  ns.objects[ns.objects.length - 1].style = 'brick';
  assert.throws(() => checkNativeScene(ns, FIX.actors), /sandbags/);
});
