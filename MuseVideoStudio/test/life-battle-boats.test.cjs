'use strict';
// Trận thời súng đạn trên biển: lính đi xuồng (không đứng trên «khối đá»), không tự bước, không chồng lên nhau.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs'), path = require('node:path'), url = require('node:url');
const WEB = path.join(__dirname, '..', 'live3d-overlay', 'web');

test('đội bộ binh giữa biển được xếp lên xuồng, đi theo xuồng, không dựng bến đá', async t => {
  let THREE; try { THREE = await import('three'); } catch { return t.skip('không có gói three'); }
  const { unitAt } = await import(url.pathToFileURL(path.join(WEB, 'native-battle-plan.js')));
  const { separate } = await import(url.pathToFileURL(path.join(WEB, 'native-move.js')));
  const src = fs.readFileSync(path.join(WEB, 'native-battle.js'), 'utf8').replace(/^(import|export \{).*$/gm, '').replace(/^export /gm, '');
  const Cls = new Function('THREE', 'Battle', 'unitAt', 'separate', src + '\nreturn NativeBattle;')(THREE, class {}, unitAt, separate);
  const b = Object.create(Cls.prototype), scene = new THREE.Scene(), land = new THREE.Object3D();
  land.name = 'native_terrain'; land.userData.water = true; scene.add(land);
  const def = { id: 'aus', side: 'a', kind: 'infantry', count: 14, keys: [{ p: 0, at: [0, 0], do: 'move' }, { p: 100, at: [40, 0], do: 'hold' }] };
  Object.assign(b, { scene, S: { env: { hgt: () => 0 }, dur: 20 }, plan: { units: [def] }, era: 'ww2', boats: [], t: 0 });
  b.heading = () => Math.PI / 2; b.pNow = () => 50;
  b.afloat = b.findAfloat();
  assert.deepEqual([...b.afloat], ['aus']);
  assert.equal(b.makeQuay(), null);
  const unit = { def, fy: Math.PI / 2, men: Array.from({ length: 14 }, () => ({ pos: new THREE.Vector3(), root: new THREE.Object3D(), mixer: { update() {} }, doom: 1e9 })) };
  b.board(unit); b.stepBoats(50);
  assert.equal(b.boats.length, 2);
  b.unmod = () => {}; const poses = []; b.setAct = (a, p) => poses.push(p[0]);
  for (const a of unit.men) b.stepAboard(a, unit, {}, false, null, .033);
  for (let i = 0; i < 14; i++) for (let j = i + 1; j < 14; j++) assert.ok(Math.hypot(unit.men[i].pos.x - unit.men[j].pos.x, unit.men[i].pz - unit.men[j].pz) > .7, `người ${i} và ${j} đè nhau`);
  assert.ok(unit.men.every(a => Number.isFinite(a.pos.x) && a.hy > .2), 'ngồi trên sàn xuồng, trên mặt nước');
  assert.ok(poses.every(p => !/walk|run|fire/.test(p)), 'không đi, không bắn');
  b.era = 'ancient'; assert.equal(b.findAfloat().size, 0);
});
