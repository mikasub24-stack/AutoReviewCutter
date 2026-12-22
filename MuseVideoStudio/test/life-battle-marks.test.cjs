const test = require('node:test'), assert = require('node:assert'), path = require('node:path');
const WEB = path.join(__dirname, '..', 'live3d-overlay', 'web');
test('mũi tên chỉ đúng bên tiến đánh về đúng mục tiêu, có tên hai phe và đúng vai', async t => {
  let THREE, M; try { THREE = await import('three'); M = await import(path.join(WEB, 'native-marks.js')); } catch (e) { return t.skip(e.message); }
  const plan = { units: [
    { id: 'us', side: 'a', kind: 'infantry', count: 8, keys: [{ p: 0, at: [-30, 0], do: 'advance', target: 'them' }, { p: 100, at: [-5, 0], do: 'hold' }] },
    { id: 'them', side: 'b', kind: 'infantry', count: 8, keys: [{ p: 0, at: [30, 0], do: 'fire', target: 'us' }] }] };
  assert.deepEqual(M.attacksOf(plan).map(a => [a.side, a.from.id, a.to]), [['a', 'us', 'them']]);
  const texts = [];
  global.document = { createElement: () => ({ getContext: () => ({ measureText: s => ({ width: s.length * 30 }), fillRect() {}, fillText: s => texts.push(s) }) }) };
  t.after(() => { delete global.document; });
  const marks = new M.BattleMarks({ plan, scene: new THREE.Scene(), sideA: { name: 'British' }, sideB: { name: 'German' }, S: {} });
  marks.show(true, 0, () => 0);
  assert.deepEqual(texts, ['British · ATTACKING', 'German · DEFENDING']);
  const pos = marks.arrows[0].mesh.geometry.attributes.position, tip = pos.count - 1;
  assert.ok(pos.getX(tip) > 15 && pos.getX(tip) < 30, 'đầu mũi tên phải ở phía địch: ' + pos.getX(tip));
  marks.show(false, 0, () => 0); assert.equal(marks.group.visible, false);
});
