// Quân phục + cờ thật theo nước (Thế chiến 2, Việt Nam): chọn cặp nước, truyền xuống dòng thời gian, ảnh cờ có đủ và đúng giấy phép.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const Plan = require('../src/life-plan.js');
const N = require('../src/life-nations.js');

const root = path.join(__dirname, '..');
const seeded = seed => { let x = seed >>> 0; return () => ((x = (Math.imul(x, 1664525) + 1013904223) >>> 0) / 4294967296); };
const hex = h => [0, 2, 4].map(i => parseInt(h.slice(i, i + 2), 16));
const dist = (a, b) => Math.hypot(...hex(a).map((v, i) => v - hex(b)[i]));

test('mọi cặp nước hợp lệ cho thời kỳ của nó, hai phe khác nhau và nhìn phân biệt được bằng màu áo', () => {
  for (const [era, pairs] of Object.entries(N.PAIRS)) for (const [a, b] of pairs) {
    assert.equal(N.validSides(era, [a, b]).length, 2, `${era} ${a}/${b}`);
    assert.ok(dist(N.NATIONS[a].uni[era][0], N.NATIONS[b].uni[era][0]) >= 24, `áo ${a} và ${b} (${era}) quá giống nhau`);
  }
  assert.deepEqual(N.validSides('ww2', ['vn', 'us']), [], 'Bắc Việt Nam không có trong Thế chiến 2');
  assert.deepEqual(N.validSides('ww2', ['us', 'us']), []);
  assert.deepEqual(N.validSides('ancient', ['us', 'de']), [], 'cổ đại / hư cấu không dùng nước thật');
});

test('selectWarSetup chọn hai nước cho ww2 / vietnam, không có ở cổ đại / hư cấu, tránh lặp cặp gần đây', () => {
  for (const era of ['ww2', 'vietnam']) for (let i = 1; i < 30; i++) {
    const s = Plan.selectWarSetup({ era, rand: seeded(i) });
    assert.equal(N.validSides(era, s.sides).length, 2);
  }
  for (const era of ['ancient', 'fiction']) assert.deepEqual(Plan.selectWarSetup({ era, rand: seeded(3) }).sides, []);
  const seen = new Set(); let hist = [];
  for (let i = 1; i <= 3; i++) { const s = Plan.selectWarSetup({ era: 'ww2', rand: seeded(i * 7), history: hist }); seen.add([...s.sides].sort().join()); hist = [{ era: 'ww2', sides: s.sides }, ...hist]; }
  assert.equal(seen.size, 3, '3 tập liên tiếp dùng 3 cặp khác nhau');
});

test('lời nhờ Muse nêu hai nước; dòng thời gian mang sides (tên, cờ, màu áo) tới Blender; cổ đại vẫn đủ hai phe', () => {
  const cfg = Plan.options({ category: 'war', era: 'ww2', warKind: 'human', minutes: 6, warSetup: { era: 'ww2', kind: 'human', vantage: 'a nurse', weather: 'snow', sides: ['gb', 'de'] }, history: [] });
  assert.deepEqual(cfg.warSetup.sides, ['gb', 'de']);
  const ins = Plan.buildOutlineInstruction(cfg);
  assert.match(ins, /Hai phe gợi ý: Britain và Germany/);
  const script = { title: 'Two Lamps', hook: 'h', era: 'ww2', sides: ['gb', 'de'], cast: [{ id: 'me', role: 'soldier', side: 'a' }], scenes: [{ n: 1, place: 'trench', tod: 'day', narration: 'x '.repeat(60), actors: [{ id: 'me', at: Plan.PLACES.trench.stands[0], beats: [{ s: 0, pose: 'hold_rifle', face: 'neutral' }] }] }] };
  const { script: norm } = Plan.normalizeScript(script);
  const tl = Plan.compile(norm, { durations: [20] });
  assert.deepEqual(tl.sides.map(s => s.id), ['gb', 'de']);
  assert.equal(tl.sides[0].flag, 'gb'); assert.equal(tl.sides[1].flag, 'de_bwr', 'phe Đức: cờ đen-trắng-đỏ có chữ thập sắt, không phải cờ quốc xã');
  assert.ok(tl.sides.every(s => s.uniform.length === 3 && s.uniform.every(c => /^[0-9A-F]{6}$/i.test(c))));
  const anc = Plan.compile(Plan.normalizeScript({ ...script, era: 'ancient', sides: ['gb', 'de'] }).script, { durations: [20] });
  assert.deepEqual(anc.sides.map(s => s.id), ['host_a', 'host_b'], 'cổ đại không dùng nước thời nay; không nhận ra dân tộc thì vẫn đủ hai phe chung');
  const noSides = Plan.compile(Plan.normalizeScript({ ...script, sides: undefined }).script, { durations: [20] });
  assert.equal(N.validSides('ww2', noSides.sides.map(s => s.id)).length, 2, 'thiếu sides thì chọn ổn định theo tên truyện');
});

test('ảnh cờ: đủ cho mọi cờ cần dùng, đúng tỉ lệ 4:3, có ghi giấy phép; không có cờ quốc xã', () => {
  const dir = path.join(root, 'assets', 'env', 'flags');
  for (const id of N.FLAG_IDS) {
    const f = path.join(dir, id + '.png'); assert.ok(fs.existsSync(f), 'thiếu cờ ' + id);
    const b = fs.readFileSync(f); assert.equal(b.toString('latin1', 1, 4), 'PNG');
    assert.equal(b.readUInt32BE(16), 480); assert.equal(b.readUInt32BE(20), 360);
  }
  assert.equal(N.NATIONS.de.flag, 'de_bwr'); assert.ok(!fs.existsSync(path.join(dir, 'de.png')));
  assert.match(fs.readFileSync(path.join(dir, 'CREDITS.md'), 'utf8'), /MIT/);
  const pkg = JSON.parse(fs.readFileSync(path.join(root, 'package.json'), 'utf8'));
  assert.ok(pkg.build.extraResources.some(r => r.from === 'assets/env' && r.to === 'life-assets/env'), 'assets/env (có cờ) được đóng gói');
});

test('bộ vẽ Blender dùng sides: màu áo theo nước, cờ thật ở cột cờ, lính cầm cờ và chiến trường', () => {
  const py = f => fs.readFileSync(path.join(root, 'src', f), 'utf8');
  assert.match(py('life-blender.py'), /SIDES=T\.get\('sides'\)/);
  assert.match(py('life-blender.py'), /def flag_cloth/);
  assert.match(py('life-blender.py'), /flag_reset\(\)/);
  assert.match(py('life-human.py'), /build_flag\(side_col\(self\.side, 0\), self\.side\)/);
  assert.match(py('life-env.py'), /def flag_pole/);
  assert.ok(fs.readFileSync(path.join(root, 'src', 'index.html'), 'utf8').indexOf('life-nations.js') < fs.readFileSync(path.join(root, 'src', 'index.html'), 'utf8').indexOf('life-plan.js'), 'life-nations.js nạp trước life-plan.js');
});

test('truyện cổ đại có trận đánh: Muse nhận ra hai dân tộc từ nguồn (Ariobarzanes giữ Cổng Ba Tư chặn Alexander)', () => {
  const script = { title: 'Ariobarzanes Walled the Pass and Stopped Alexander', hook: 'h', era: 'ancient',
    cast: [{ id: 'me', role: 'soldier', side: 'a', name: 'Ariobarzanes', notes: 'Persian satrap' }, { id: 'alex', role: 'officer', side: 'b', name: 'Alexander', notes: 'king of Macedon' }],
    scenes: [{ n: 1, place: 'battlefield', tod: 'day', narration: 'x '.repeat(60), actors: [{ id: 'me', at: Plan.PLACES.battlefield.stands[0], beats: [{ s: 0, pose: 'stand', face: 'neutral' }] }] }] };
  const tl = Plan.compile(Plan.normalizeScript(script).script, { durations: [20] });
  assert.deepEqual(tl.sides.map(s => s.id), ['persia', 'macedon']);
  assert.ok(tl.sides.every(s => s.uniform.length === 3 && /^[0-9A-F]{6}$/i.test(s.banner) && !s.flag), 'thời cổ: màu áo và màu khiên, không cờ nước');
  assert.ok(N.validSides('ancient', ['persia', 'macedon']).length === 2);
  // chỉ tên truyện cũng đủ nhận ra; truyện không có dân tộc trong danh mục thì hai phe chung, không bao giờ rỗng
  assert.deepEqual(N.sidesOf('ancient', [], 1, { all: 'Ariobarzanes Walled the Pass and Stopped Alexander' }).map(s => s.id), ['persia', 'macedon']);
  assert.deepEqual(N.sidesOf('ancient', [], 1, { all: 'Two kings by the river' }).map(s => s.id), ['host_a', 'host_b']);
  assert.deepEqual(N.sidesOf('fiction', [], 1, {}).map(s => s.id), ['host_a', 'host_b']);
  assert.deepEqual(N.sidesOf('ancient', ['rome', 'carthage'], 1, {}).map(s => s.id), ['rome', 'carthage'], 'Muse ghi sẵn hai dân tộc thì giữ nguyên');
});
