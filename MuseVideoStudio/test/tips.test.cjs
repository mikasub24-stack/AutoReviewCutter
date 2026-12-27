// Tab «Mẹo mộc 3D»: kịch bản → dòng thời gian, Muse viết bài (giả), trộn tiếng. Phần vẽ 3D thử bằng tools/tips/preview.py.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const Plan = require('../src/tips/plan.js');
const Sound = require('../src/tips/sound.cjs');
const Writer = require('../src/tips/write.cjs');

const read = name => JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'tools', 'tips', name), 'utf8'));
const tips = [...read('sample.json').tips, ...read('sample2.json').tips];

test('mẹo: dòng thời gian cho video dài và Shorts', () => {
  const script = Plan.normalizeScript(read('sample.json'));
  const long = Plan.compile(script, {});
  assert.equal(long.W, 1920);
  assert.ok(long.total > 60, 'làm từng bước, không vội');
  assert.equal(long.segments.filter(s => s.kind === 'card').length, script.tips.length);
  const short = Plan.compile(script, { aspect: '9:16', only: 1 });
  assert.equal(short.H, 1920);
  assert.ok(short.total < long.total);
  const ids = new Set(Plan.narration(script).map(n => n.id));
  for (const v of long.voice) assert.ok(ids.has(v.id), v.id);
  assert.ok(long.sfx.some(s => s.name === 'ting'), 'dấu tích xanh có tiếng ting');
});

test('mẹo: Muse tự chọn đề tài rồi viết từng mẹo', async () => {
  let turns = 0;
  const ask = async (muse, instruction, marker) => {
    turns++;
    if (/Choose \d+ different tricks/.test(instruction)) return 'Sure!\n```json\n' + JSON.stringify({ title: 'T', intro: 'Hi there.', outro: 'Which one?', description: 'D', hashtags: ['wood working', '#diy'], keywords: ['a'], topics: tips.map(t => ({ title: t.title, idea: 'do it' })) }) + '\n```\nMSDONE' + marker;
    const nums = [...instruction.matchAll(/^(\d+)\. /gm)].map(m => Number(m[1]));
    return JSON.stringify({ tips: nums.map(n => ({ n, ...tips[n - 1] })) });
  };
  const writer = Writer.createTipsWriter({ ask, delay: async () => {}, getSettings: () => ({}) });
  const { script } = await writer.write({ options: { count: tips.length }, onDraft: () => {} });
  assert.equal(script.tips.length, tips.length);
  assert.deepEqual(script.hashtags, ['#woodworking', '#diy']);
  assert.ok(turns >= 2);
});

test('mẹo: trộn lời, tiếng xưởng và nhạc ra file WAV', () => {
  const bank = Sound.loadBank();
  for (const name of ['ting', 'wrong', 'saw', 'drill', 'pencil', 'sand']) assert.ok(bank[name]?.[0]?.length > 1000, name);
  const file = path.join(os.tmpdir(), `meo-mix-${process.pid}.wav`);
  Sound.mixTo(file, { total: 3, voice: [{ at: .2, samples: Sound.levelVoice(new Float32Array(48000).fill(.1)) }], sfx: [{ name: 'ting', at: 1 }, { name: 'saw', at: 1.2, dur: 1.5 }], bank });
  assert.equal(fs.statSync(file).size, 44 + 3 * 48000 * 4);
  fs.rmSync(file, { force: true });
});

test('ảnh bìa: chạy đúng một việc trên tài khoản được chọn, không đụng việc đang chờ khác', async () => {
  const { Queue } = require('../src/queue.cjs');
  const seen = [];
  const queue = new Queue({ jobs: [], save: async () => {}, notify: () => {}, accounts: () => 3, run: async (job, slot) => { seen.push([job.prompt, slot]); return '/x/anh.png'; } });
  await queue.add([{ kind: 'image', prompt: 'viec khac' }, { kind: 'image', prompt: 'anh bia' }]);
  const job = queue.jobs[1];
  job.wantAccount = 2;
  await queue.runOne(job.id);
  assert.deepEqual(seen, [['anh bia', 1]]);
  assert.equal(job.status, 'completed');
  assert.equal(queue.jobs[0].status, 'pending');
  assert.equal(queue.active, false);
});

test('ảnh bìa: main chọn tài khoản đăng nhập được, hỏng thì đổi; tab có nút vẽ lại', () => {
  const read = f => require('node:fs').readFileSync(require('node:path').join(__dirname, '..', 'src', f), 'utf8');
  const main = read('main.cjs');
  assert.match(main, /leaseMuseAccount\('cover-image'\)/);
  assert.match(main, /await queue\.runOne\(job\.id\)/);
  assert.match(main, /tipsThumb: async/);
  assert.match(read('preload.cjs'), /'tipsThumb'/);
  assert.match(read('index.html'), /id="meoThumb"/);
});

test('mẹo mới: kịch bản dựng được, góc 45° lật không chồng lên nhau, mẹo mẫu cho Muse đúng', () => {
  const step = (op, extra = {}) => ({ do: op, on: 'A', say: 'x y z', label: op, ...extra });
  const piece = { id: 'A', wood: 'pine', length: 420, width: 80, thickness: 20 };
  const make = (title, steps) => ({ title, why: 'w', pieces: [piece], steps });
  const script = Plan.normalizeScript({ tips: [
    make('góc', [step('line', { from: [0.4, 0], to: [0.6, 1] }), step('corner', { at: [0.5, 0.5] }), step('check')]),
    make('uốn', [step('kerf', { area: [0.35, 0, 0.65, 1] }), step('bend', { angle: 80 }), step('check')]),
    make('băng dính', [step('tape', { from: [0.6, 0], to: [0.6, 1] }), step('saw', { from: [0.6, 0], to: [0.6, 1] }), step('peel'), step('check')]),
    make('vít', [step('screw', { at: [0.5, 0.5] }), step('rubberband'), step('unscrew'), step('toothpick', { at: [0.5, 0.5] }), step('check')]),
    make('đinh', [step('peg', { at: [0.5, 0.5] }), step('nail', { at: [0.5, 0.5] }), step('blunt', { at: [0.3, 0.5] }), step('crack', { at: [0.93, 0.5] }), step('check', { ok: false })]),
    make('keo', [step('soap', { at: [0.3, 0.5] }), step('glue', { area: [0.6, 0.2, 0.9, 0.8] }), step('salt', { area: [0.6, 0.2, 0.9, 0.8] }), step('check')])
  ] });
  assert.deepEqual(script.problems, []);
  // đường chì trước đó được kéo trùng mạch cưa 45°
  const [line, corner] = script.tips[0].steps;
  assert.ok(Math.abs((line.from[0] - line.to[0]) * piece.length - piece.width) < 1e-6);
  const board = Plan.statesOf(script.tips[0])[1].pieces[0];
  const cut = Plan.cornerParts(board, corner);
  const after = Plan.statesOf(script.tips[0])[2].pieces[0];
  const moved = after.blocks.filter(b => b.axis);
  assert.ok(cut.keep.length && moved.length);
  const u0 = corner.at[0] * piece.length, side = q => (q[0] - u0) + (q[1] - piece.width / 2);
  for (const block of cut.keep) for (const q of block.poly) assert.ok(side(q) <= 0.1, 'nửa giữ ở một bên mạch');
  for (const block of moved) for (const q of block.poly) assert.ok(side(q) >= -0.1, 'nửa lật nằm bên kia mạch, không chồng lên nhau');
  for (const t of script.tips) assert.ok(Plan.compile({ ...script, tips: [t] }, {}).total > 10);
  assert.equal(Writer.checkTip(Writer.EXAMPLE).steps.length, 10);
  // mẹo đo, vạch, cắt, ráp khéo như video mẫu (không còn cấm mẹo đo, vạch); vẫn có vài mẹo «lỗi → cách xử lý»
  const topics = Writer.topicsInstruction({ count: 8, marker: 'm' });
  assert.match(topics, /measuring, marking, cutting or joint trick/); assert.match(topics, /toothpicks/); assert.doesNotMatch(topics, /BANNED[^\n]*measuring or marking tips/);
  const tips = Writer.tipsInstruction({ topics: [{ n: 1, title: 'a', idea: 'b' }], marker: 'm' });
  assert.match(tips, /"do":"measure"/); assert.match(tips, /STEPS: 5 to 10/); assert.match(tips, /18 to 30 words/);
  // mẫu 9 bước, lời đọc dài vừa phải: mỗi mẹo khoảng 1 phút rưỡi, 8 mẹo ra video 8–15 phút
  const one = Plan.normalizeScript({ title: 'x', intro: 'Hi there.', outro: 'Bye.', tips: [Writer.EXAMPLE] });
  const durations = Object.fromEntries(Plan.narration(one).map(n => [n.id, n.text.split(/\s+/).length / 2.7]));
  const per = Plan.compile(one, { durations }).total;
  assert.ok(per * 8 > 8 * 60 && per * 8 < 15 * 60, `8 mẹo ra ${(per * 8 / 60).toFixed(1)} phút`);
});

test('nháp meo.json: ghi cùng lúc nhiều lần vẫn ra JSON đúng; file cũ dính đuôi rác thì «Làm tiếp» vẫn đọc được phần Muse đã viết', async () => {
  const fs = require('node:fs/promises'), os = require('node:os'), path = require('node:path');
  const S = require('../src/tips/service.cjs');
  const dir = await fs.mkdtemp(path.join(os.tmpdir(), 'meo-'));
  const save = S.createSaver();
  const big = { draft: { tips: Array.from({ length: 40 }, (_, i) => ({ n: i, say: 'x'.repeat(400) })) } }, small = { draft: { tips: [{ n: 1, say: 'done "quoted" {brace}' }] } };
  await Promise.all([save(dir, big), save(dir, small), save(dir, big), save(dir, small)]);
  assert.deepEqual(JSON.parse(await fs.readFile(path.join(dir, 'meo.json'), 'utf8')), small, 'lần ghi sau cùng thắng, không dính rác');
  assert.deepEqual((await fs.readdir(dir)).filter(f => f.endsWith('.tmp')), []);
  // file hỏng kiểu bản 1.26.105: bản ngắn ghi đè lên đầu bản dài
  const broken = JSON.stringify(small, null, 1) + JSON.stringify(big, null, 1).slice(JSON.stringify(small, null, 1).length);
  await fs.writeFile(path.join(dir, 'meo.json'), broken);
  assert.throws(() => JSON.parse(broken), /after JSON/);
  assert.deepEqual(await S.readProject(dir, 'missing'), small);
  assert.deepEqual(JSON.parse(await fs.readFile(path.join(dir, 'meo.json'), 'utf8')), small, 'ghi lại cho sạch');
  assert.equal(S.firstJson('rác'), null);
  await assert.rejects(S.readProject(path.join(dir, 'khong-co'), 'missing'), /missing/);
  const W = require('../src/tips/write.cjs');
  assert.match(W.tipsInstruction({ topics: [{ n: 1, title: 'a', idea: 'b' }], marker: 'm' }), /Do not ask me to confirm/);
  assert.match(W.topicsInstruction({ count: 8, marker: 'm' }), /Do not ask me to confirm/);
});

test('bộ cảnh làm sẵn: mỗi bộ dựng được từ lời Muse, nhóm thao tác dùng chung một câu đọc, nẹp vòng hộp ống ráp khít', () => {
  const P = require('../src/tips/plan.js'), K = require('../src/tips/kits.cjs'), W = require('../src/tips/write.cjs');
  const tips = K.KITS.map(k => ({ kit: k.id, title: k.id, hook: k.example.hook, say: k.example.say, why: k.example.why, numbers: {} }));
  const s = P.normalizeScript({ title: 't', tips });
  assert.deepEqual(s.problems, []);
  assert.equal(s.tips.length, K.KITS.length);
  for (const tip of s.tips) {
    const k = K.KITS.find(x => x.id === tip.kit);
    assert.equal(new Set(tip.steps.map(st => st.g)).size, k.beats.length, tip.kit);
    assert.equal(tip.steps.at(-1).do, 'check');
    P.statesOf(tip);
  }
  const tl = P.compile(s, { durations: Object.fromEntries(P.narration(s).map(i => [i.id, 3])) });
  const box = s.tips[0], voices = tl.voice.filter(v => v.id.startsWith('t0s')).length;
  assert.equal(voices, K.KITS[0].beats.length, 'một câu đọc cho mỗi nhịp, không phải mỗi thao tác');
  const end = P.statesOf(box).at(-1);
  assert.deepEqual(end.pieces.map(p => p.id).sort(), ['A', 'B', 'BOX', 'C', 'D', 'E']);
  // bốn nhát cắt chia nẹp thành năm phần, tổng diện tích không mất miếng nào
  const total = end.pieces.filter(p => p.id !== 'BOX').reduce((v, p) => v + p.blocks.reduce((x, b) => x + P.area(b.poly), 0), 0);
  const strip = box.pieces.find(p => p.id === 'A');
  assert.ok(Math.abs(total - strip.length * strip.width) < 1);
  // số đo ngoài khoảng thì kéo về khoảng; bộ lạ thì báo để Muse sửa
  const big = P.normalizeScript({ tips: [{ ...tips[0], numbers: { box_width: 9999 } }] });
  assert.equal(big.tips[0].numbers.box_width, 300);
  assert.throws(() => P.normalizeScript({ tips: [{ kit: 'nope', title: 'x', say: ['a'] }] }), /unknown "kit"/);
  // Muse được dặn về các bộ cảnh, và đề tài giữ id bộ
  assert.match(W.topicsInstruction({ count: 8, marker: 'm' }), /READY-MADE SCENES[\s\S]*"trim-box"/);
  const out = W.parseTopics('{"topics":[' + Array.from({ length: 8 }, (_, i) => `{"title":"t${i}","idea":"i","kit":"${i ? 'zzz' : 'trim-box'}"}`).join(',') + ']}', { count: 8 });
  assert.equal(out.topics[0].kit, 'trim-box'); assert.equal(out.topics[1].kit, undefined);
  const ins = W.tipsInstruction({ topics: out.topics.slice(0, 2), marker: 'm' });
  assert.match(ins, /KIT "trim-box"/); assert.doesNotMatch(ins, /KIT "cross-lap"/);
  const parsed = W.parseTips(JSON.stringify({ tips: [{ n: 1, ...tips[0] }] }), [out.topics[0]]);
  assert.equal(parsed.errors.length, 0); assert.equal(parsed.tips.get(1).kit, 'trim-box');
});

test('thể loại lát gạch: chỉ dùng cảnh làm sẵn, dặn Muse đúng thể loại, kết Shorts đúng câu', () => {
  const W = require('../src/tips/write.cjs'), K = require('../src/tips/kits.cjs'), P = require('../src/tips/plan.js');
  const tiles = K.kitsOf('tile');
  assert.ok(tiles.length >= 4);
  const ins = W.topicsInstruction({ count: 8, marker: 'm', genre: 'tile' });
  assert.match(ins, /tiling/); assert.doesNotMatch(ins, /back saw|chisel and hammer/);
  for (const k of tiles) assert.match(ins, new RegExp(`"${k.id}"`));
  const reply = JSON.stringify({ title: 'T', topics: [...tiles.map(k => ({ title: k.id, idea: 'i', kit: k.id })), { title: 'x', idea: 'y' }, { title: 'w', idea: 'z', kit: 'trim-box' }] });
  const out = W.parseTopics(reply, { count: 8, genre: 'tile' });
  assert.equal(out.topics.length, tiles.length, 'chỉ giữ đề tài có cảnh lát gạch');
  assert.ok(out.topics.every(t => K.kitsOf('tile').some(k => k.id === t.kit)));
  const tips = new Map(tiles.map((k, i) => [i + 1, W.checkTip({ kit: k.id, title: k.id, hook: k.example.hook, say: k.example.say, why: k.example.why })]));
  const script = W.assemble(out, tips, 'tile');
  assert.equal(script.genre, 'tile'); assert.equal(script.hashtags[0], '#tiling');
  assert.ok(P.narration(script).some(x => x.id === 'end' && /tiling/.test(x.text)));
  assert.ok(P.compile(script, { only: 0 }).total > 10);
  assert.doesNotMatch(W.tipsInstruction({ topics: out.topics, marker: 'm' }), /TRICKS YOU BUILD YOURSELF/);
});
