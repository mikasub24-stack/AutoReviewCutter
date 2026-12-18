'use strict';
const test = require('node:test');
const assert = require('node:assert');
const { passIssues } = require('../src/life-war-detail.cjs');

test('lời kể có đèo mà địa hình phẳng thì bị yêu cầu dựng hai dãy núi và vách đá', () => {
  const out = passIssues('Ariobarzanes holds the Persian Gates.', { terrain: { size: [120, 120] }, objects: [] });
  assert.equal(out.length, 2);
});
test('đèo có hai dãy núi, vách đá và tường đá thì đạt', () => {
  const plan = { terrain: { features: [{ kind: 'ridge', height: 30 }, { kind: 'ridge', height: 32 }], rock: .9, boulders: .6 },
    objects: [{ kind: 'beam', style: 'stones' }] };
  assert.deepEqual(passIssues('Ariobarzanes walled the pass with a stone wall.', plan), []);
});
test('có tường đá mà dựng khối hộp thì bị yêu cầu tường đá khan', () => {
  const out = passIssues('Họ xây tường đá chặn lối.', { terrain: {}, objects: [{ kind: 'box' }] });
  assert.equal(out.length, 1);
  assert.match(out[0], /stones/);
});
test('cảnh không có đèo hay tường thì không đòi gì', () => {
  assert.deepEqual(passIssues('Quân tiến qua đồng cỏ.', { terrain: {}, objects: [] }), []);
});
test('lời kể có lăn đá mà trận không có rockfall thì bị yêu cầu thêm', () => {
  const plan = { terrain: {}, objects: [], battle: { events: [{ kind: 'smoke', p: 10, at: [0, 0] }] } };
  const out = passIssues('Quân Ba Tư lăn đá từ vách xuống đầu quân Macedonia.', plan);
  assert.equal(out.length, 1);
  assert.match(out[0], /rockfall/);
  plan.battle.events.push({ kind: 'rockfall', p: 30, at: [0, 8] });
  assert.deepEqual(passIssues('The Persians rolled boulders down onto the Macedonians.', plan), []);
});
test('lời kể có kỵ binh thời cổ mà trận không có cavalry thì bị yêu cầu thêm; thời hiện đại thì không', () => {
  const plan = { period: { year: -330 }, battle: { units: [{ id: 'phalanx', side: 'a', kind: 'infantry' }, { id: 'persians', side: 'b', kind: 'infantry' }] } };
  const out = passIssues('Alexander led the Companion cavalry around the flank.', plan);
  assert.equal(out.length, 1); assert.match(out[0], /cavalry/);
  plan.battle.units.push({ id: 'hetairoi', side: 'a', kind: 'cavalry' });
  assert.equal(passIssues('Alexander led the Companion cavalry around the flank.', plan).length, 0);
  assert.equal(passIssues('The 1st Cavalry Division landed by helicopter.', { period: { year: 1965 }, battle: { units: [] } }).length, 0);
});
