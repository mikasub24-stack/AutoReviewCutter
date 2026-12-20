'use strict';
// Chiến trường có công sự và địa hình (native-field.js / native-cover.js).
// Góp ý của người dùng: «chiến trường trơ trụi, chả có che chắn», «công sự có đúng 1 cái ngăn giữa», «sa mạc cũng phải có mỏm đồi cát», «xe còn đi xuyên qua người», «có người đi xuyên tường».
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const WEB = path.join(__dirname, '..', 'live3d-overlay', 'web');
let F, N, C, P;
test.before(async () => { F = await import(path.join(WEB, 'native-field.js')); N = await import(path.join(WEB, 'native-motion.js')); C = await import(path.join(WEB, 'native-crowd.js')); P = await import(path.join(WEB, 'native-battle-plan.js')); });
const mk = (D = 40, T = 30) => ({ seconds: T, events: [], units: [
  { id: 'defenders', side: 'a', kind: 'infantry', count: 14, formation: 'line', keys: [{ p: 0, at: [0, -D / 2], do: 'hold' }, { p: 100, at: [0, -D / 2], do: 'fire', target: 'attackers' }] },
  { id: 'attackers', side: 'b', kind: 'infantry', count: 16, formation: 'scatter', keys: [{ p: 0, at: [0, D / 2], do: 'hold' }, { p: 100, at: [0, D / 2], do: 'advance', target: 'defenders' }] },
  { id: 'tanks', side: 'b', kind: 'tank', count: 3, formation: 'line', keys: [{ p: 0, at: [30, 25], do: 'hold' }, { p: 60, at: [20, 0], do: 'move' }, { p: 100, at: [20, 0], do: 'hold' }] }] });
const planOf = (tactic, action = 'attack') => N.enrichBattleMotion(mk(), 30, { war: { tactic, action, enemy: 'close' } });
const centreOf = (plan, id) => { const u = plan.units.find(x => x.id === id), s = P.unitAt(u, 0); return [s.x, s.z]; };
const lanes = plan => plan.units.filter(u => u.kind === 'tank').map(u => { const out = []; for (let i = 0; i <= 24; i++) { const s = P.unitAt(u, i / 24 * 100); out.push([s.x, s.z]); } return out; });
const laneDist = (x, z, L) => { let m = 1e9; for (const P2 of L) for (let i = 1; i < P2.length; i++) m = Math.min(m, F.segDist(x, z, P2[i - 1][0], P2[i - 1][1], P2[i][0], P2[i][1]).d); return m; };

test('nhiều công sự, đặt đúng chỗ bên giữ đứng bắn (không phải một bức tường giữa bãi), có hào, rào thép gai, lô cốt khi cảnh nói vậy', () => {
  for (const tactic of ['assault', 'defense', 'flank', 'delay']) {   // trận «gặp nhau giữa đường» cả hai bên đều đi nên chỉ có công sự chớp nhoáng, kiểm riêng bên dưới
    const plan = planOf(tactic, tactic === 'defense' ? 'defend' : 'attack'), f = F.layoutField(plan, { cover: ['trench', 'wire', 'bunker'], action: 'defend' }, { seed: 3 });
    const sand = f.works.filter(w => w.kind === 'sandbags');
    assert.ok(sand.length >= 3, tactic + ': ít tường bao cát ' + sand.length);
    const kinds = new Set(f.works.map(w => w.kind));
    for (const k of ['trench', 'wire']) assert.ok(kinds.has(k) || tactic === 'delay', tactic + ' thiếu ' + k);
    // mỗi tường nằm gần chỗ một đơn vị bộ binh đứng bắn, chứ không phải ở giữa hai bên
    const posts = plan.units.filter(u => u.kind === 'infantry').flatMap(u => u.keys.map(k => k.at));
    for (const w of sand) { const mx = (w.ax + w.bx) / 2, mz = (w.az + w.bz) / 2; assert.ok(posts.some(p => Math.hypot(p[0] - mx, p[1] - mz) < 12), tactic + ': tường lạc chỗ'); }
    const sides = new Set(); for (const w of sand) { const mz = (w.az + w.bz) / 2; sides.add(mz < 0 ? 'a' : 'b'); }
    assert.ok(tactic === 'delay' || sides.size >= 1);
  }
  const meet = F.layoutField(planOf('meeting'), { cover: ['trench'] }, { seed: 3 });
  assert.ok(meet.works.length >= 1 && meet.mounds.length >= 7, 'trận gặp nhau vẫn phải có chỗ nấp: ' + meet.works.length);
});

test('công sự không nằm trên làn xe tăng và không chồng nhau; địa hình có gò đất, đồi cát cao hơn khi là sa mạc', () => {
  const plan = planOf('assault'), L = lanes(plan);
  for (const desert of [false, true]) {
    const f = F.layoutField(plan, { cover: ['trench', 'bunker', 'wire'] }, { seed: 9, desert });
    for (const w of f.works) for (const [x, z] of [[w.ax, w.az], [(w.ax + w.bx) / 2, (w.az + w.bz) / 2], [w.bx, w.bz]]) assert.ok(laneDist(x, z, L) > 3, 'công sự chắn làn xe');
    assert.ok(f.mounds.length >= (desert ? 12 : 7), 'ít gò: ' + f.mounds.length);
    const top = Math.max(...f.mounds.map(m => f.moundH(m.x, m.z)));
    assert.ok(top >= (desert ? 1.3 : .8) && top < 5, 'độ cao gò ' + top.toFixed(2));
    // đường đi của lính và xe không bị gò chắn: dọc mọi đường đi, gò thêm vào ≤ 0.35 m
    let worst = 0; for (const u of plan.units) for (let i = 0; i <= 60; i++) { const s = P.unitAt(u, i / 60 * 100); worst = Math.max(worst, f.moundH(s.x, s.z)); }
    assert.ok(worst < .4, 'gò chắn đường đi ' + worst.toFixed(2));
  }
});

test('người nấp sau tường: mỗi người một chỗ khác nhau, nằm sau tường (xa địch hơn tường), không dồn một điểm', () => {
  const plan = planOf('defense', 'defend'), f = F.layoutField(plan, { cover: ['trench'] }, { seed: 4 });
  const u = plan.units.find(x => x.id === 'defenders' || x.id.startsWith('defenders')), c = centreOf(plan, u.id), e = centreOf(plan, 'attackers');
  const spots = []; for (let j = 0; j < u.count; j++) { const q = F.shelterSpot(f, u.id, j, u.count, c[0], c[1], e[0], e[1]); assert.ok(q, 'người ' + j + ' không có chỗ nấp'); spots.push(q); }
  let minD = 1e9; for (let i = 0; i < spots.length; i++) for (let j = i + 1; j < spots.length; j++) minD = Math.min(minD, Math.hypot(spots[i][0] - spots[j][0], spots[i][1] - spots[j][1]));
  assert.ok(minD > .45, 'hai người cùng một chỗ: ' + minD.toFixed(2));
  for (const q of spots) assert.ok(Math.hypot(q[0] - e[0], q[1] - e[1]) > Math.min(...f.works.filter(w => w.kind === 'sandbags').map(w => Math.hypot((w.ax + w.bx) / 2 - e[0], (w.az + w.bz) / 2 - e[1]))) - 12, 'chỗ nấp lệch hẳn khỏi tuyến');
});

test('tường chặn thật: người đi thẳng vào tường dài không xuyên qua, xe cũng bị đẩy ra', () => {
  const wall = { ax: -15, az: 0, bx: 15, bz: 0, r: .4 };
  const crowd = new C.Crowd(); crowd.begin(); crowd.setWalls([wall]);
  let x = 0, z = -6; for (let i = 0; i < 400; i++) { const q = crowd.move(x, z, 0, 12 - z, 12 - z, .08, 1, null, i / 30, 3); x = q[0]; z = q[1]; assert.ok(!(z > .1 && Math.abs(x) < 15), 'xuyên tường ở khung ' + i); }
  const [vx, vz] = F.pushOutOfWalls([wall], 3, .5, 2.6); assert.ok(Math.hypot(vx - 3, vz) > 0 && F.segDist(vx, vz, wall.ax, wall.az, wall.bx, wall.bz).d >= 3 - 1e-6, 'xe còn đè tường');
});

test('bố trí xác định theo hạt giống, kế hoạch gốc không bị sửa, thời cổ có cọc và luỹ chứ không bao cát', () => {
  const plan = planOf('assault'), copy = JSON.stringify(plan);
  const a = F.layoutField(plan, {}, { seed: 1 }), b = F.layoutField(plan, {}, { seed: 1 });
  assert.equal(JSON.stringify(a.works), JSON.stringify(b.works)); assert.equal(JSON.stringify(plan), copy);
  const old = F.layoutField(plan, { action: 'defend' }, { seed: 1, pre: true });
  assert.ok(old.works.some(w => w.kind === 'palisade') && !old.works.some(w => w.kind === 'sandbags' || w.kind === 'bunker' || w.kind === 'wire'));
  const naval = F.layoutField({ units: [{ id: 's', side: 'a', kind: 'destroyer', count: 2, keys: [{ p: 0, at: [0, 0], do: 'hold' }, { p: 100, at: [0, 0], do: 'hold' }] }] }, {}, {});
  assert.equal(naval.works.length + naval.mounds.length, 0, 'trận thuỷ chiến không có công sự trên cạn');
});

test('hình dựng công sự dùng khối dựng bằng mã, không nạp mô hình ngoài; native-battle.js nối công sự vào lính, xe và tầm nhìn', () => {
  const cov = fs.readFileSync(path.join(WEB, 'native-cover.js'), 'utf8'), bat = fs.readFileSync(path.join(WEB, 'native-battle.js'), 'utf8'), fld = fs.readFileSync(path.join(WEB, 'native-field.js'), 'utf8');
  assert.doesNotMatch(cov, /GLTFLoader|\.glb|\.fbx|fetch\(/, 'không được nạp mô hình ngoài');
  assert.doesNotMatch(fld, /from 'three'/, 'native-field.js phải thuần');
  assert.match(bat, /buildCover\(this\.scene, S, plan/); assert.match(bat, /this\.walk\.setWalls\(/); assert.match(bat, /this\.cover\.shelter\(/); assert.match(bat, /this\.cover\.pushOut\(/); assert.match(bat, /friendlyInWay\(/);
  assert.match(cov, /S\.env\.hgt = \(x, z\) => base\(x, z\) \+ field\.moundH\(x, z\)/, 'gò cát phải cộng vào độ cao mà người, xe và máy quay đi trên đó');
});
