'use strict';
const test = require('node:test');
const assert = require('node:assert');
const Kits = require('../src/life-period-kits.cjs');
const Spec = require('../src/life-kit-spec.js');

const tl = () => ({ era: 'ancient', sides: [{ id: 'persia', uniform: ['6E3B6B', '4A3A2E', '9A8A60'] }, { id: 'macedon', uniform: ['8E2F25', '5A4636', 'B08D57'] }],
  scenes: [{ nativeStage: { period: { year: -330, regions: ['Ba Tư'], items: [] }, battle: { units: [
    { id: 'immortals', side: 'a', kind: 'infantry' }, { id: 'persian_archers', side: 'a', kind: 'infantry' }, { id: 'phalanx', side: 'b', kind: 'infantry' }] } } }] });

test('Ariobarzanes: mỗi đơn vị có bộ trang phục đúng dân tộc và vai', () => {
  const t = tl(); assert.deepStrictEqual(Kits.expandBattleKits(t), []);
  const items = t.scenes[0].nativeStage.period.items, by = id => items.find(k => k.unit === id).parts;
  assert.strictEqual(by('immortals').head.type, 'tiara');
  assert.strictEqual(by('immortals').torso.type, 'scale');
  assert.strictEqual(by('immortals').shield.type, 'spara');
  assert.strictEqual(by('persian_archers').weapon.type, 'bow');
  assert.strictEqual(by('phalanx').weapon.type, 'sarissa');
  assert.ok(by('phalanx').weapon.length >= 5);
  assert.strictEqual(by('phalanx').legs.type, 'greaves');
  for (const k of items) { assert.strictEqual(k.kind, 'kit'); assert.strictEqual(k.from, -330); Spec.checkKitParts(k.parts, k.id); }
});

test('lời mơ hồ của AI được đổi về loại dựng được, phần thiếu lấy từ thư viện', () => {
  const t = tl(); t.scenes[0].nativeStage.period.items.push({ id: 'kit_phalanx', kind: 'kit', unit: 'phalanx', parts: { shield: { type: 'Hoplon', material: 'Bronze' }, weapon: { type: 'pike' }, head: { type: 'space helmet' } } });
  assert.deepStrictEqual(Kits.expandBattleKits(t), []);
  const p = t.scenes[0].nativeStage.period.items.find(k => k.unit === 'phalanx').parts;
  assert.strictEqual(p.shield.type, 'aspis'); assert.ok(p.shield.size >= .8 && p.shield.size <= 1);
  assert.strictEqual(p.weapon.type, 'sarissa'); assert.strictEqual(p.head.type, 'phrygian');
});

test('thiếu chi tiết thì báo đúng trường, không dựng thay', () => {
  assert.throws(() => Spec.checkBattleKits({ battle: { units: [{ id: 'x', kind: 'infantry' }] }, period: { items: [] } }, 'ancient'), /battle\.x: chưa có bộ trang phục chi tiết/);
  const parts = Kits.expandKit({ id: 'x' }, 'macedon', -330, ['8E2F25'], null);
  const noSize = { ...parts, shield: { ...parts.shield, size: undefined } };
  assert.throws(() => Spec.checkKitParts(noSize, 'k'), /k\.parts\.shield\.size thiếu/);
  const noMat = { ...parts, torso: { ...parts.torso, material: undefined } };
  assert.throws(() => Spec.checkKitParts(noMat, 'k'), /k\.parts\.torso\.material thiếu/);
  const noLen = { ...parts, weapon: { ...parts.weapon, length: 12 } };
  assert.throws(() => Spec.checkKitParts(noLen, 'k'), /k\.parts\.weapon\.length thiếu/);
});

test('thời hiện đại không bị bắt buộc bộ trang phục cổ', () => {
  const t = tl(); t.era = 'vietnam'; assert.deepStrictEqual(Kits.expandBattleKits(t), []); assert.strictEqual(t.scenes[0].nativeStage.period.items.length, 0);
});
