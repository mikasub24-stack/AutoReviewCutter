const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const Gap = require('../src/life-model-gap.cjs');
const Seeds = require('../src/life-model-seeds.cjs');
const MK = require('../src/life-mesh-kit.js');
const plan = require('../src/life-plan.js');
const { checkNativeScene } = require('../src/life-native-validate.js');
const { createLifeWriter } = require('../src/life-write.cjs');
const { createModelLibrary } = require('../src/life-model-library.cjs');
const NativePreflight = require('../src/life-native-preflight.cjs');

// Lỗi thật (Hengyang, cảnh 29): «chưa có mẫu howitzer của phe jp cho thời kỳ này». Muse phải nhận ra «hình này chưa có», nhờ ChatMuse viết
// lệnh vẽ chi tiết, nạp vào Live3D để vẽ có chuyển động; không bỏ đơn vị, không thay bằng khối đơn giản.
const GAP = { kind: 'howitzer', nat: 'jp', era: 'ww2', year: 1944, region: 'Hengyang', scenes: [29] };

const stage = () => ({
  version: 1, seed: 3, terrain: { size: [160, 160], height: 0, relief: 0, mat: 'dat' },
  materials: { dat: { finish: 'ground', color: '#6b5b45' } },
  objects: [{ id: 'city_ground', kind: 'box', mat: 'dat', at: [0, -0.05, 0], size: [10, 0.1, 10] }],
  light: { sky: '#8d969c', key: '#d9d4c8', fill: '#a8b4bd', sun: [-4, 8, 6], strength: 1.4 },
  cameras: [{ p: 0, eye: [0, 12, 30], target: [0, 0, 0], fov: 50 }], blocking: {},
  battle: { seconds: 30, units: [
    { id: 'guns', side: 'b', kind: 'howitzer', count: 2, keys: [{ p: 0, at: [-20, 10], do: 'hold' }, { p: 50, at: [-20, 10], do: 'fire', target: 'foe' }, { p: 100, at: [-20, 10], do: 'hold' }] },
    { id: 'foe', side: 'a', kind: 'infantry', count: 6, keys: [{ p: 0, at: [30, 10], do: 'hold' }, { p: 100, at: [30, 10], do: 'hold' }] },
  ], events: [] },
});
const script = () => ({ era: 'ww2', sides: ['cn', 'jp'], scenes: [{ nativeStage: { period: { year: 1944, regions: ['Hengyang'] }, ...stage() } }] });

test('bảng mẫu có sẵn trong module khớp với bảng thật của Live3D (auto-film.js)', () => {
  const src = fs.readFileSync(path.join(__dirname, '..', 'live3d-overlay', 'web', 'auto-film.js'), 'utf8');
  const grab = name => { const m = new RegExp(name + '\\s*=\\s*(\\{[^}]*\\})').exec(src); assert.ok(m, name); return Function('return ' + m[1])(); };
  assert.deepEqual(grab('VEH_NAT'), Gap.VEH_NAT);
  assert.deepEqual(grab('VEH_ALIAS'), Gap.VEH_ALIAS);
});

test('nhận ra chỗ thiếu mẫu: pháo của Nhật; xe tăng Nhật và pháo Trung Quốc (mượn mẫu) thì không thiếu', () => {
  assert.equal(Gap.hasModel('howitzer', 'jp'), false);
  assert.equal(Gap.hasModel('tank', 'jp'), true);
  assert.equal(Gap.hasModel('howitzer', 'cn'), true);
  const found = Gap.collect(script());
  assert.equal(found.size, 1);
  const g = [...found.values()][0];
  assert.deepEqual([g.kind, g.nat, g.era, g.scenes], ['howitzer', 'jp', 'ww2', [1]]);
  assert.equal(Gap.collect({ scenes: [] }).size, 0);
});

test('mẫu viết sẵn của app (pháo): qua đủ kiểm tra chi tiết, đúng cỡ, chạm đất, một vật liền', () => {
  const m = Seeds.seed('howitzer', 'jp');
  const out = Gap.parseModel(m, GAP);
  assert.ok(out.steps.length >= 100, 'chi tiết: ' + out.steps.length + ' bước');
  const r = MK.run({ steps: m.steps }, { materials: new Set(Object.keys(m.materials)) });
  assert.equal(r.parts.size, 1);
  assert.equal(Seeds.seed('tank', 'jp'), null);
});

test('bộ kiểm chặn mẫu cẩu thả: ít bước, sai cỡ, lơ lửng, không vật liệu', () => {
  const good = Seeds.seed('howitzer', 'jp');
  const bad = mut => { const m = JSON.parse(JSON.stringify(good)); mut(m); return () => Gap.parseModel(m, GAP); };
  assert.throws(bad(m => { m.steps = m.steps.slice(0, 6); }), e => e.fixable && /bước|bộ phận|gốc|liền|rời/.test(e.fix));
  assert.throws(bad(m => { m.steps.push({ op: 'scale', part: m.steps.find(s => s.op === 'merge').id, by: [1, 3, 1] }); }), e => e.fixable && /cỡ|cao/.test(e.fix));
  assert.throws(bad(m => { m.steps.push({ op: 'move', part: m.steps.find(s => s.op === 'merge').id, by: [0, 1.5, 0] }); }), e => e.fixable && /y=0|mặt đất|đáy/.test(e.fix));
  assert.throws(bad(m => { m.materials = {}; }), e => e.fixable && /vật liệu/.test(e.fix));
  assert.throws(() => Gap.parseModel(null, GAP), e => e.fixable);
});

test('lệnh nhờ Muse nêu đúng vật, nước, quy ước, yêu cầu ghép một vật và dòng kết thúc', () => {
  const q = Gap.buildRequest(GAP, { marker: 'abc', fix: 'cao 3.4 m' });
  for (const must of ['howitzer', 'Japan', '+Z', 'y=0', 'MỘT vật duy nhất', 'LẦN TRƯỚC CHƯA ĐẠT: cao 3.4 m', 'MSDONEabc']) assert.ok(q.includes(must), must);
});

// Mẫu pháo do ChatMuse thật trả về (19/12): đúng ý nhưng nòng bị đặt lơ lửng (rotate quanh tâm rồi move) và bu-lông rơi xuống đất (array quanh gốc).
// Bộ kiểm phải bắt đúng chỗ này và chỉ cho Muse cách sửa; không được nhận mẫu hỏng, cũng không được báo sai chuyện «cỡ».
test('mẫu thật của ChatMuse có nòng lơ lửng / bu-lông rơi: bị chặn, nêu khối lớn nhất trước và gợi ý pivot / array', () => {
  const real = JSON.parse(fs.readFileSync(path.join(__dirname, 'fixtures', 'muse-howitzer-reply.json'), 'utf8'));
  assert.throws(() => Gap.parseModel(real, GAP), e => e.fixable && /khối lơ lửng/.test(e.fix) && /2\.88 m/.test(e.fix.split(';')[0]) && /pivot:\[0,0,0\]/.test(e.fix) && /GỐC TỌA ĐỘ/.test(e.fix) && !/cỡ vật sai/.test(e.fix));
  const r = MK.run({ steps: real.steps }, { materials: new Set(Object.keys(real.materials)) });
  assert.ok(Gap.looseShells(r).loose.length >= 5);
  const seed = Seeds.seed('howitzer', 'jp');
  assert.equal(Gap.looseShells(MK.run({ steps: seed.steps }, { materials: new Set(Object.keys(seed.materials)) })).loose.length, 0, 'mẫu vẽ sẵn của app không có khối rời');
});

// Lỗi thật (log 11:54): lệnh thiếu dòng mốc cuối MSEND nên app không thấy tin nhắn trong chat Muse: «Không thấy yêu cầu hiện trong chat Muse».
test('lệnh gửi Muse kết thúc bằng mốc MSEND (để app nhận ra tin đã hiện) và đọc được trả lời qua đúng bộ đọc chat thật', () => {
  const { readChatReply } = require('../src/muse-text.cjs');
  const marker = 'a1b2c3', q = Gap.buildRequest(GAP, { marker });
  assert.ok(q.trimEnd().endsWith('MSEND' + marker), 'dòng cuối phải là MSEND');
  const args = { endMarker: 'MSEND' + marker, doneMarker: 'MSDONE' + marker };
  const old = globalThis.document;
  try {
    globalThis.document = { body: { innerText: 'Bạn\n' + q } };
    assert.equal(readChatReply(args).echo, true, 'sau khi gửi: thấy tin của mình');
    globalThis.document = { body: { innerText: 'Bạn\n' + q + '\nMuse\n{"name":"x"}\nMSDONE' + marker } };
    const r = readChatReply(args);
    assert.equal(r.done, true); assert.deepEqual(plan.extractJson(r.text), { name: 'x' });
  } finally { globalThis.document = old; }
});

const timelineOf = (drawn) => {
  const s = script(); if (drawn) s.drawnModels = drawn;
  const { script: norm } = plan.normalizeScript({ title: 'T', ...s, scenes: [{ narration: 'Một câu khá dài để dựng cảnh này cho đủ chữ trong lời đọc nhé.', ...s.scenes[0] }] });
  return { norm, tl: { era: 'ww2', sides: [{ id: 'cn' }, { id: 'jp' }], drawnModels: s.drawnModels, scenes: [{ nativeStage: s.scenes[0].nativeStage }] } };
};

test('gắn mẫu tự vẽ: bỏ đơn vị thiếu mẫu, thêm vật chi tiết theo số lượng, cùng chuyển động, đạn nổ ở mục tiêu; cảnh vẫn hợp lệ', () => {
  const model = Gap.parseModel(Seeds.seed('howitzer', 'jp'), GAP);
  const { tl } = timelineOf({ [Gap.keyOf('howitzer', 'jp', 'ww2')]: model });
  const r = Gap.applyDrawn(tl);
  assert.deepEqual(r.left, []);
  assert.equal(r.notes.length, 1);
  const ns = tl.scenes[0].nativeStage;
  assert.deepEqual(ns.battle.units.map(u => u.id).sort(), ['foe', 'guns_crew'], 'phe của pháo vẫn còn kíp pháo nên trận đủ hai phe');
  assert.equal(ns.battle.units.find(u => u.id === 'guns_crew').kind, 'infantry');
  assert.ok(ns.battle.units.find(u => u.id === 'foe').keys.every(k => k.target == null || k.target === 'guns_crew'));
  const guns = ns.objects.filter(o => o.kind === 'model');
  assert.equal(guns.length, 2);
  assert.ok(guns[0].steps.length >= 100 && guns[0].id !== guns[1].id);
  assert.ok(Object.keys(ns.materials).some(k => /^dm[0-9a-z]+_/.test(k)));
  assert.ok(ns.battle.events.some(e => e.kind === 'shell' && e.p === 50), JSON.stringify(ns.battle.events));
  assert.ok(guns[0].yaw > 1, 'nòng quay về phía bộ binh (+x): ' + guns[0].yaw);
  const copy = JSON.parse(JSON.stringify(ns)); delete copy.period;   // mốc thời kỳ có bộ kiểm riêng, ở đây chỉ kiểm phần dựng cảnh
  assert.doesNotThrow(() => checkNativeScene(copy, []));
  assert.ok(copy.objects.some(o => o.kind === 'model' && o.steps.length >= 100), 'vật tự vẽ qua được bộ soát cảnh thật của Live3D');
  // đúng đường của Live3D lúc nạp cảnh: biên dịch bố cục (strict) rồi mới soát
  const compiled = require('../src/life-native-layout.js').compileNativeLayout(JSON.parse(JSON.stringify(copy)), { strict: true });
  assert.doesNotThrow(() => checkNativeScene(compiled, []));
  assert.equal(compiled.objects.filter(o => o.kind === 'model').length, 2);
});

test('chưa có mẫu vẽ: báo rõ lỗi ở bước soát trước khi mở Live3D (không im lặng thay hình)', () => {
  const { tl } = timelineOf(null);
  NativePreflight.enrichNativeStages(tl);
  assert.throws(() => NativePreflight.assertNativeStages(tl), e => /Cảnh 1/.test(e.message) && /howitzer/.test(e.message) && /chưa có mẫu vẽ/.test(e.message));
});

test('mẫu tự vẽ đi qua chuẩn hóa truyện và dòng thời gian biên dịch', () => {
  const model = Gap.parseModel(Seeds.seed('howitzer', 'jp'), GAP);
  const { norm } = timelineOf({ k: model });
  assert.ok(norm.drawnModels && norm.drawnModels.k && norm.drawnModels.k.steps.length >= 100);
});

const FAKE_STORY = { title: 'x' };
// Muse giả: lần 1 trả mẫu thiếu chi tiết, có góp ý thì lần sau trả mẫu đạt.
test('heal: Muse viết lỗi lần đầu, nhận góp ý rồi vẽ đạt; mẫu vào truyện + thư viện; có thư viện thì lần sau không hỏi nữa', async () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'muse-lib-'));
  const lib = createModelLibrary(path.join(dir, 'lib.json'));
  const asked = [];
  const good = Seeds.seed('howitzer', 'jp');
  const mk = () => createLifeWriter({ delay: async () => {}, notify: () => {}, modelLibrary: lib, ask: async (_, q, marker) => {
    asked.push(q);
    const body = asked.length === 1 ? { name: 'cái gì đó', materials: { a: { finish: 'metal', color: '#444444' }, b: { finish: 'paint', color: '#556b2f' }, c: { finish: 'matte', color: '#222222' } }, steps: [{ op: 'base', id: 'x', shape: 'box', size: [1, 1, 1], mat: 'a' }] } : { ...good, name: 'Type 91 10 cm howitzer' };
    return JSON.stringify(body) + '\nMSDONE' + marker;
  } });
  const s = script();
  const said = await mk().heal({ script: s });
  assert.equal(asked.length, 2);
  assert.ok(/LẦN TRƯỚC CHƯA ĐẠT/.test(asked[1]), 'lần hai phải kèm góp ý');
  assert.equal(said.length, 1);
  const key = Gap.keyOf('howitzer', 'jp', 'ww2');
  assert.equal(s.drawnModels[key].name, 'Type 91 10 cm howitzer');
  assert.ok(Gap.complete(s));
  assert.equal(lib.get(key).name, 'Type 91 10 cm howitzer');
  // truyện khác cần cùng mẫu: lấy từ thư viện, không nhờ Muse
  const s2 = script(); asked.length = 0;
  await mk().heal({ script: s2 });
  assert.equal(asked.length, 0);
  assert.ok(Gap.complete(s2));
  // thư viện lưu xuống đĩa, mở lại vẫn còn
  assert.equal(createModelLibrary(path.join(dir, 'lib.json')).get(key).name, 'Type 91 10 cm howitzer');
});

test('heal: Muse trả toàn mẫu hỏng cả 3 lần thì dùng mẫu vẽ sẵn của app, vẫn có chi tiết', async () => {
  const w = createLifeWriter({ delay: async () => {}, notify: () => {}, ask: async (_, q, marker) => 'không phải JSON\nMSDONE' + marker });
  const s = script();
  const said = await w.heal({ script: s });
  assert.equal(said.length, 1);
  assert.ok(Gap.complete(s));
  assert.ok(s.drawnModels[Gap.keyOf('howitzer', 'jp', 'ww2')].steps.length >= 100);
});

test('heal: truyện không thiếu mẫu thì không hỏi Muse', async () => {
  let n = 0;
  const w = createLifeWriter({ delay: async () => {}, notify: () => {}, ask: async () => { n++; return ''; } });
  assert.deepEqual(await w.heal({ script: { era: 'ww2', sides: ['cn', 'jp'], scenes: [] } }), []);
  assert.equal(n, 0);
});

// Truyện Hengyang đã viết sẵn (còn pháo Nhật chưa có mẫu): bấm «Dựng video» → Muse vẽ bù trước, lưu vào truyện, rồi mới dựng; không bắt viết lại.
test('dựng video: truyện cũ thiếu mẫu được vẽ bù (lưu lại kich-ban.json) trước khi dựng; dựng nhận mẫu vẽ', async () => {
  const { createLifeFeature, lifeFolder } = require('../src/life-main.cjs');
  const out = fs.mkdtempSync(path.join(os.tmpdir(), 'muse-heal-'));
  const runId = 'Hengyang';
  const dir = lifeFolder(out, runId); fs.mkdirSync(dir, { recursive: true });
  const saved = { title: 'Hengyang', ...script(), scenes: [{ ...script().scenes[0], nativeStage: { period: { year: 1944, regions: ['Hengyang'] }, ...stage() } }] };
  fs.writeFileSync(path.join(dir, 'kich-ban.json'), JSON.stringify(saved));
  const settings = { output: out, lifeRuns: { [runId]: { name: 'Hengyang', status: 'script', nativeStage: true, voice: 'v' } } };
  const healed = [], built = [];
  const writer = { busy: false, status: () => ({}), cancel() {}, heal: async ({ script: s }) => { healed.push(1); s.drawnModels = { [Gap.keyOf('howitzer', 'jp', 'ww2')]: Gap.parseModel(Seeds.seed('howitzer', 'jp'), GAP) }; return ['pháo Nhật']; } };
  const service = { busy: false, status: () => ({}), cancel() {}, make: async o => { built.push(o); return { output: path.join(out, 'x.mp4'), seconds: 5, scenes: 1 }; } };
  const f = createLifeFeature({ fs: fs.promises, path, getSettings: () => settings, getVoice: () => ({ status: () => ({ ready: { edge: true }, edgeVoices: [{ id: 'v', lang: 'en' }] }) }), notify() {}, save: async () => {},
    atomic: async (file, data) => fs.writeFileSync(file, typeof data === 'string' ? data : JSON.stringify(data)), freeStoryId: async () => 'x', trashSaved: async () => 0, dialog: {}, shell: {}, getMain: () => null, guard: async () => {}, writer, service, checkFfmpeg: async () => {}, retryDelayMs: 1, maxTries: 1 });
  await f.handlers.lifeRender({ runId });
  for (let i = 0; i < 200 && f.busy; i++) await new Promise(r => setTimeout(r, 20));
  assert.equal(healed.length, 1, 'Muse vẽ bù đúng một lần');
  assert.equal(built.length, 1);
  assert.ok(Gap.complete(built[0].script), 'bản đưa đi dựng đã có mẫu vẽ');
  assert.ok(Gap.complete(JSON.parse(fs.readFileSync(path.join(dir, 'kich-ban.json'), 'utf8'))), 'mẫu vẽ đã lưu vào truyện');
  assert.equal(settings.lifeRuns[runId].status, 'done');
  // lần dựng sau: đã đủ mẫu thì không nhờ Muse nữa
  healed.length = 0; built.length = 0;
  await f.handlers.lifeRender({ runId });
  for (let i = 0; i < 200 && f.busy; i++) await new Promise(r => setTimeout(r, 20));
  assert.equal(healed.length, 0); assert.equal(built.length, 1);
});
