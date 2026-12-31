'use strict';
const test = require('node:test'), assert = require('node:assert/strict');
const P = require('../src/tips-plan.js');
const { createTipsWriter } = require('../src/tips-write.cjs');

const outlineReply = n => JSON.stringify({ title: `${n} Woodworking Tricks`, tips: Array.from({ length: n }, (_, i) => ({ n: i + 1, title: `Trick title ${i + 1}`, short: 'BIG\\nTEXT', idea: 'Why it works.' })),
  hook: ['One.', 'Two.', 'Three.'], hookText: { words: ['A PEN', 'A SAW', 'A SQUARE'], teaserText: 'LAST ONE' }, outro: ['Bye.', 'Save it.'],
  upload: { title: 'Great title', description: 'Desc.', hashtags: ['woodworking', '#diy'], tags: ['wood', '#tips'], shortsHashtags: ['#shorts'] }, thumbs: { long: ['thumb a'], shorts: ['s1'] } });
const tip = n => ({ n, tools: ['Trim board', 'Set square', 'Pencil', 'Saw'], fit: { shape: 'niche', width: 8, a: 30, b: 12, wood: 'cherry' }, steps: [
  { key: 'intro', say: ['Trick number one.', 'A straight trim board will never follow a niche in the wall.', 'Here is the fix.'], do: [] },
  { label: 'Measure the niche', say: ['Step one, measure the niche, thirty centimeters wide and twelve deep.'], do: [{ op: 'measure' }] },
  { label: 'Mark 45s', say: ['Hold the set square on the edge and draw a forty five degree line at every corner.'], do: [{ op: 'mark' }] },
  { label: 'Cut', say: ['Step three, saw straight down each line and keep the pieces in order.'], do: [{ op: 'cut' }] },
  { label: 'Flip and fit', say: ['Step four, flip every second piece over and they close around the niche, the saw does the rest.'], do: [{ op: 'fit' }, { op: 'fly' }] },
  { key: 'result', say: ['And that is a trim that wraps the niche with tight corners all the way round.', 'Flipping the pieces makes each joint meet at the same angle.'], do: [] }] });

test('dàn ý: đủ mẹo, chữ to hai dòng, hashtag có dấu #, tag không #', () => {
  const o = P.parseOutline('xx ```json\n' + outlineReply(8) + '\n```\nMSDONEabc123', P.options({ count: 8 }));
  assert.equal(o.tips.length, 8); assert.equal(o.tips[0].short, 'BIG\nTEXT');
  assert.deepEqual(o.upload.hashtags, ['#woodworking', '#diy']); assert.deepEqual(o.upload.tags, ['wood', 'tips']);
  assert.throws(() => P.parseOutline(outlineReply(3), P.options({ count: 8 })), e => e.fixable);
  assert.equal(P.options({ count: 30 }).count, P.MAX_TIPS); assert.equal(P.options({ count: 1 }).count, P.MIN_TIPS);
});

test('chi tiết mẹo mộc: chỗ vướng thật, tự thêm «Trick number N.», đánh số «Step …», đủ đo / kẻ / cắt / ráp, luôn kết bằng check xanh', () => {
  const r = P.normalizeTip(tip(3), { n: 3, title: 'Wrap a niche', short: 'NICHE' }, 'trim');
  const s = r.tip.steps;
  assert.deepEqual(s[0].say.slice(0, 1), ['Trick number three.']); assert.equal(s[0].say.filter(x => /trick number/i.test(x)).length, 1);
  assert.match(s[2].say[0], /^Step two, hold the set square/);
  assert.equal(s.at(-1).key, 'result'); assert.ok(s.at(-1).do.some(o => o.op === 'check'));
  assert.deepEqual(s.map(x => x.key), ['intro', 's1', 's2', 's3', 's4', 'result']);
  assert.deepEqual(r.tip.fit, { shape: 'niche', width: 8, a: 30, b: 12, angle: 120, wood: 'cherry' });
  assert.deepEqual(r.issues, []);
  const odd = P.normalizeTip({ ...tip(1), fit: { shape: 'spiral', a: 999 } }, { n: 1, title: 't' }, 'trim');
  assert.ok(odd.issues.some(x => /fit.shape/.test(x))); assert.equal(odd.tip.fit.a, 50);
  const noCut = P.normalizeTip({ ...tip(1), steps: tip(1).steps.filter(x => x.label !== 'Cut') }, { n: 1, title: 't' }, 'trim');
  assert.ok(noCut.issues.some(x => /thiếu bước «cut»/.test(x)));
  const back = P.normalizeTip({ ...tip(1), steps: [tip(1).steps[0], tip(1).steps[3], tip(1).steps[1], tip(1).steps[2], tip(1).steps[4], tip(1).steps[5]] }, { n: 1, title: 't' }, 'trim');
  assert.ok(back.issues.some(x => /thứ tự/.test(x)));
  const ins = P.buildTipsInstruction(P.options({ genre: 'trim' }), { title: 'x', tips: [{ n: 1, title: 'a', idea: 'b' }] }, { range: [1, 1] });
  assert.match(ins, /"shape":"niche/); assert.match(ins, /CHỖ VƯỚNG/); assert.doesNotMatch(ins, /"op":"drill"/);
  assert.match(P.buildOutlineInstruction(P.options({ genre: 'trim' })), /hốc tường/);
});

const boardTip = n => ({ n, tools: ['Tape', 'Pen', 'Saw'], boards: [{ id: 'A', length: 48, width: 9, thick: 2, wood: 'pine' }], steps: [
  { key: 'intro', say: ['Trick number one.', 'A cut that wanders ruins a project.', 'Here is the fix.'], do: [] },
  { label: 'Measure 30', say: ['Step one, measure thirty centimeters from the end and make a tick.'], do: [{ op: 'measure', board: 'A', from: 0, to: 30, label: '30 cm' }] },
  { label: 'Square a line', say: ['Hold a square on the edge and draw the line across.'], do: [{ op: 'line', board: 'A', at: 30, angle: 90 }] },
  { label: 'X the waste', say: ['Step three, mark the waste side with an X so you know where to cut.'], do: [{ op: 'x', board: 'A', at: [39, 4.5] }] },
  { label: 'Cut', say: ['Step four, saw on the waste side of the line, and let the saw do the work for you.'], do: [{ op: 'cut', board: 'A', at: 30, waste: 'right' }, { op: 'fly' }] },
  { key: 'result', say: ['And that is a clean square end, exactly thirty centimeters long.', 'Cutting beside the line keeps the size exact.'], do: [] }] });

test('mộc tổng hợp (mặc định): tấm gỗ phẳng, tự thêm «Trick number N.», đánh số «Step …», bỏ thao tác lạ nhưng báo lỗi, luôn kết bằng check xanh', () => {
  const r = P.normalizeTip(boardTip(3), { n: 3, title: 'Cut square', short: 'CUT' });
  const s = r.tip.steps;
  assert.deepEqual(s[0].say.slice(0, 1), ['Trick number three.']); assert.equal(s[0].say.filter(x => /trick number/i.test(x)).length, 1);
  assert.match(s[2].say[0], /^Step two, hold a square/);
  assert.equal(s.at(-1).key, 'result'); assert.ok(s.at(-1).do.some(o => o.op === 'check'));
  assert.ok(r.issues.some(x => /fly/.test(x)));
  assert.deepEqual(s.map(x => x.key), ['intro', 's1', 's2', 's3', 's4', 'result']);
  const bad = P.normalizeTip({ ...boardTip(1), steps: boardTip(1).steps.map(x => x.label === 'X the waste' ? { ...x, do: [{ op: 'dot', board: 'A', at: [5, 5] }] } : x) }, { n: 1, title: 't' });
  assert.ok(bad.issues.some(x => /đánh X/.test(x)), 'cưa mà chưa đánh X phần bỏ');
  const out = P.normalizeTip({ ...boardTip(1), steps: boardTip(1).steps.map(x => x.label === 'Cut' ? { ...x, do: [{ op: 'cut', board: 'A', at: 90 }] } : x) }, { n: 1, title: 't' });
  assert.ok(out.issues.some(x => /ngoài tấm/.test(x)));
});

test('nước và điện: mỗi video 2 ca sửa riêng từng bước (mẹo 1, 2), còn lại là mẹo ống / dây', () => {
  assert.equal(P.GENRES.craft, undefined);
  for (const [genre, cases, piece] of [['plumbing', ['trap', 'toilet', 'shower', 'tap'], 'pipe'], ['electrical', ['socket', 'light', 'plug', 'lamp'], 'cable']]) {
    const opts = P.options({ genre, count: 8 });
    assert.equal(opts.count, 8);
    const o = P.parseOutline(outlineReply(8), opts);
    assert.deepEqual(o.tips.map(t => t.repair || ''), [cases[0], cases[1], '', '', '', '', '', '']);
    if (piece === 'pipe') assert.deepEqual(o.tips.map(t => Boolean(t.place)), [false, false, true, true, true, true, true, true]);
    assert.match(P.buildOutlineInstruction(opts), new RegExp('CA SỬA RIÊNG[^\\n]*mẹo 1 = ' + P.REPAIRS[cases[0]].vi.slice(0, 8)));
    const fix = P.buildTipsInstruction(opts, o, { range: [1, 2] });
    assert.match(fix, new RegExp(`Việc «${cases[0]}»`)); assert.match(fix, /ngắt cầu dao/); assert.doesNotMatch(fix, /"boards"|"op":/);
    const plain = P.buildTipsInstruction(opts, o, { range: [3, 4] });
    assert.doesNotMatch(plain, /Viết LỜI ĐỌC cho các ca sửa/); assert.match(plain, /"boards"/);
    const line = 'Hold each part steady and check that it sits flat before you move on to the next one.';
    const raw = { steps: ['intro', 's1', 's2', 's3', 's4', 's5', 's6', 'result'].map(key => ({ key, say: [line] })) };
    for (const t of o.tips.filter(x => x.repair)) {
      const r = P.normalizeTip(raw, t, genre);
      assert.deepEqual(r.issues, []);
      assert.equal(r.tip.repair, t.repair);
      assert.deepEqual(r.tip.steps.map(s => s.key), ['intro', 's1', 's2', 's3', 's4', 's5', 's6', 'result']);
      assert.match(r.tip.steps[0].say[0], /^Trick number /);
      assert.ok(r.tip.steps.slice(1, 7).every(s => s.label.length <= 26), t.repair);
    }
    assert.ok(P.normalizeTip({ steps: [] }, o.tips[0], genre).issues.some(x => /«s6»/.test(x)));
    assert.match(P.uploadTexts({ ...o, genre }).long, /Tricks in this video:/);
  }
});

test('mọi ca sửa trong lời dặn đều được bộ vẽ dựng', () => {
  const dir = require('path').join(__dirname, '..', 'tips', 'woodworking-1', 'engine');
  const src = ['repairs.py', 'repairs_water.py', 'repairs_power.py'].map(f => require('fs').readFileSync(require('path').join(dir, f), 'utf8')).join('\n');
  for (const k of Object.values(P.GENRES).flatMap(g => g.cases || [])) assert.match(src, new RegExp(`"${k}": `), k);
});

test('ống nước: mỗi mẹo có chỗ lắp thật, lời dặn bắt nói chỗ rò và nước chảy lại', () => {
  const opts = P.options({ genre: 'plumbing', count: 6 });
  const o = P.parseOutline(outlineReply(6), opts);
  assert.deepEqual(o.tips.filter(t => !t.repair).map(t => t.place), ['bathroom', 'kitchen', 'garden', 'bathroom']);
  assert.match(P.buildOutlineInstruction(opts), /CHỖ LẮP THẬT/);
  const req = P.buildTipsInstruction(opts, o, { range: [3, 4] });
  assert.match(req, /chỗ lắp: gầm bồn rửa/); assert.match(req, /nước chảy/);
  assert.equal(P.normalizeTip({ boards: [{ id: 'A', length: 40 }], steps: [] }, o.tips[2], 'plumbing').tip.place, 'bathroom');
});

test('thể loại mộc: mặc định là mẹo tổng hợp, «ốp nẹp góc» là mục riêng; ảnh bìa gỗ ấm, số to', () => {
  assert.equal(P.GENRES.woodworking.piece, 'board'); assert.equal(P.GENRES.trim.piece, 'fit');
  const ask = g => P.buildOutlineInstruction(P.options({ genre: g, count: 10 }));
  assert.match(ask('woodworking'), /ở bàn thợ/); assert.doesNotMatch(ask('woodworking'), /CHỖ VƯỚNG/);
  assert.match(ask('trim'), /CHỖ VƯỚNG/);
  assert.doesNotMatch(ask('woodworking'), /nền xanh thảm cắt/);
  const o = P.parseOutline(outlineReply(10), P.options({ count: 10 }));
  const made = P.thumbPrompts({ ...o, genre: 'woodworking', thumbs: { long: [], shorts: [] } });
  assert.match(made['16x9'], /yellow number "10"/); assert.match(made['16x9'], /WOODWORKING TRICKS/);
  assert.match(made['16x9'], /wooden workbench/); assert.doesNotMatch(made['16x9'] + made['9x16'], /green cutting mat/);
  assert.match(P.thumbPrompts({ ...o, genre: 'woodworking' })['16x9'], /thumb a\. Style: photorealistic/);
});

test('ghép kịch bản: câu mở đầu, câu kết, tiêu đề video; lời đọc gồm cả câu đọc thêm; chữ đăng YouTube có công nhận bàn tay', () => {
  const o = P.parseOutline(outlineReply(6), P.options({ count: 6 }));
  const tips = new Map(o.tips.map(t => [t.n, P.normalizeTip(tip(t.n), t).tip]));
  tips.get(1).steps[1].extra = 'Keep your eye on the line.';
  const sc = P.assemble(o, tips);
  assert.equal(sc.tips.length, 6); assert.equal(sc.hook[0][0], 'h1'); assert.equal(sc.outro[1][0], 'z2'); assert.equal(sc.hookText.big, '6 WOODWORKING\nTRICKS');
  assert.ok(P.spoken(sc).includes('Keep your eye on the line.'));
  const t = P.uploadTexts(o);
  assert.match(t.long, /Great title/); assert.match(t.long, /Lassi Kaukonen/); assert.match(t.shorts, /SHORT 06/);
  const th = P.thumbPrompts(o);
  assert.match(th['16x9'], /^PROMPT 01\nthumb a/); assert.equal((th['9x16'].match(/PROMPT \d+/g) || []).length, 6);
  assert.equal(P.slug('10 Woodworking Tricks!'), '10-woodworking-tricks');
});

test('Muse viết: dàn ý rồi từng lượt 2 mẹo, hỏi lại mẹo lỗi, lưu nháp sau mỗi lượt', async () => {
  const asked = [], drafts = [];
  let firstBad = true;
  const ask = async (m, instruction, marker) => {
    asked.push(instruction);
    if (!/Viết CHI TIẾT/.test(instruction)) return outlineReply(6);
    const r = /các mẹo số (\d+)–(\d+)/.exec(instruction), a = +r[1], b = +r[2];
    const clean = n => { const t = tip(n); t.steps[4].do = t.steps[4].do.slice(0, 1); return t; };
    const tips = []; for (let n = a; n <= b; n++) tips.push(n === 3 && firstBad ? { n, fit: {}, steps: [] } : clean(n));
    if (a <= 3 && b >= 3) firstBad = false;
    return JSON.stringify({ tips }) + '\nMSDONE' + marker;
  };
  const w = createTipsWriter({ ask, delay: async () => {}, getSettings: () => ({}) });
  const r = await w.write({ options: { count: 6, genre: 'trim' }, onDraft: d => drafts.push(Object.keys(d.tips).length) });
  assert.equal(r.script.tips.length, 6);
  assert.equal(asked.length, 1 + 3 + 1, 'một lượt hỏi lại cho mẹo 3');
  assert.match(asked[3], /SỬA LỖI/);
  assert.deepEqual(drafts, [0, 2, 4, 6]);
  // làm tiếp từ nháp: không hỏi lại dàn ý và các mẹo đã có
  asked.length = 0;
  const o = r.outline, have = Object.fromEntries(r.script.tips.slice(0, 4).map((t, i) => [i + 1, t]));
  await w.write({ options: { count: 6, genre: 'trim' }, resume: { outline: o, tips: have } });
  assert.equal(asked.length, 1);
});

test('Muse viết: cửa sổ Muse đóng giữa chừng thì đổi tài khoản và viết tiếp từ chỗ dừng', async () => {
  const asked = [], used = [], failed = [];
  let broken = 2;   // hai lần hỏi đầu ở mẹo 3–4 gặp cửa sổ đã đóng
  const ask = async (m, instruction, marker) => {
    asked.push(instruction);
    if (!/Viết CHI TIẾT/.test(instruction)) return outlineReply(6);
    const r = /các mẹo số (\d+)–(\d+)/.exec(instruction), a = +r[1], b = +r[2];
    if (a === 3 && broken > 0) { broken--; throw Object.assign(Error('Cửa sổ Muse đã đóng.'), { infra: true, noComposer: true }); }
    const tips = []; for (let n = a; n <= b; n++) { const t = tip(n); t.steps[4].do = t.steps[4].do.slice(0, 1); tips.push(t); }
    return JSON.stringify({ tips }) + '\nMSDONE' + marker;
  };
  let next = 6;
  const leaseAccount = () => { const index = next++; used.push(index); return { index, release() {}, good() {}, fail() { failed.push(index); } }; };
  const w = createTipsWriter({ ask, delay: async () => {}, getSettings: () => ({}), leaseAccount });
  const r = await w.write({ options: { count: 6, genre: 'trim' } });
  assert.equal(r.script.tips.length, 6);
  assert.deepEqual(used, [6, 7]); assert.deepEqual(failed, [6]);
  assert.equal(asked.filter(i => !/Viết CHI TIẾT/.test(i)).length, 1, 'không hỏi lại dàn ý');
  assert.equal(asked.filter(i => /các mẹo số 1–2/.test(i)).length, 1, 'không viết lại mẹo 1–2');
});

test('Ống nước: Muse viết trên ống PVC tròn, cưa luôn vuông, có thao tác lắp cút; thao tác của mộc bị từ chối', () => {
  assert.equal(P.options({ genre: 'plumbing' }).genre, 'plumbing');
  assert.equal(P.options({ genre: 'xx' }).genre, 'woodworking');
  const ins = P.buildTipsInstruction(P.options({ genre: 'plumbing' }), { title: 'x', tips: [{ n: 1, title: 'a', idea: 'b' }] }, { range: [1, 1] });
  assert.match(ins, /ống nhựa PVC/); assert.match(ins, /"op":"fitting"/); assert.doesNotMatch(ins, /tấm gỗ phẳng/);
  const raw = { boards: [{ id: 'A', length: 50, diameter: 3.2, color: 'pvc_blue' }], steps: [
    { key: 'intro', say: ['Glued at the wrong angle.', 'Here is the fix.'], do: [] },
    { label: 'Measure', say: ['Step one, measure thirty two centimeters and mark it on the top of the pipe.'], do: [{ op: 'measure', board: 'A', from: 0, to: 32 }] },
    { label: 'Mark', say: ['Step two, draw a line all the way around the pipe.'], do: [{ op: 'line', board: 'A', at: 32, angle: 45 }] },
    { label: 'X', say: ['Step three, mark the waste side with an X.'], do: [{ op: 'x', board: 'A', at: [42, 1.6] }, { op: 'screw', board: 'A', at: [4, 1] }] },
    { label: 'Cut', say: ['Step four, cut on the waste side with even strokes.'], do: [{ op: 'cut', board: 'A', at: 32, angle: 60 }] },
    { label: 'Elbow', say: ['Step five, push the elbow on with a quarter turn so the cement spreads.'], do: [{ op: 'fitting', board: 'A', end: 'right', at: 32, type: 'elbow' }] },
    { key: 'result', say: ['The elbow points where you planned and the joint will not leak.', 'Square ends seat fully in the fitting.'], do: [{ op: 'check', text: 'Lined up' }] }] };
  const r = P.normalizeTip(raw, { n: 1, title: 't' }, 'plumbing');
  assert.deepEqual(r.tip.boards[0], { id: 'A', kind: 'pipe', length: 50, width: 3.2, thick: 3.2, diameter: 3.2, wood: 'pvc_blue' });
  const ops = r.tip.steps.flatMap(s => s.do);
  assert.equal(ops.find(o => o.op === 'cut').angle, 90); assert.equal(ops.find(o => o.op === 'line').angle, 90);
  assert.deepEqual(ops.find(o => o.op === 'fitting'), { op: 'fitting', board: 'A', end: 'right', type: 'elbow', at: 32 });
  assert.ok(r.issues.some(x => /screw/.test(x)), 'bắt vít không có ở ống nước');
  assert.ok(P.normalizeTip({ ...raw, steps: raw.steps.map(s => s.label === 'Elbow' ? { ...s, do: [{ op: 'fitting', board: 'A' }] } : s) }, { n: 1, title: 't' }).issues.some(x => /fitting/.test(x)), 'mộc không có lắp cút');
});

test('Điện: dây bọc nhựa, tuốt vỏ, cút nối dây; lời dặn nhắc ngắt điện', () => {
  const c = P.options({ genre: 'electrical' });
  assert.equal(c.genre, 'electrical');
  assert.match(P.buildOutlineInstruction(c), /ngắt điện/);
  const ins = P.buildTipsInstruction(c, { title: 'x', tips: [{ n: 1, title: 'a', idea: 'b' }] }, { range: [1, 1] });
  assert.match(ins, /"op":"strip"/); assert.match(ins, /wago\|cap\|sleeve/);
  const raw = { boards: [{ id: 'A', length: 30, diameter: 9, color: 'wire_blue' }], steps: [
    { key: 'intro', say: ['Bare copper outside a connector is a short waiting to happen.', 'Switch the power off, then try this.'], do: [] },
    { label: 'Measure', say: ['Step one, measure eleven millimeters from the end of the wire and mark it.'], do: [{ op: 'measure', board: 'A', from: 28.9, to: 30 }] },
    { label: 'Mark', say: ['Step two, draw a ring around the jacket at the mark.'], do: [{ op: 'line', board: 'A', at: 28.9 }] },
    { label: 'Strip', say: ['Step three, score the jacket and slide it off the end.'], do: [{ op: 'strip', board: 'A', end: 'right', length: 1.1 }] },
    { label: 'Connect', say: ['Step four, push the copper all the way into the connector.'], do: [{ op: 'fitting', board: 'A', end: 'right', type: 'elbow' }] },
    { key: 'result', say: ['No copper shows outside the connector, so nothing can touch it.', 'The right strip length is what makes the joint tight.'], do: [{ op: 'check', text: 'Safe' }] }] };
  const r = P.normalizeTip(raw, { n: 1, title: 't' }, 'electrical');
  assert.deepEqual(r.tip.boards[0], { id: 'A', kind: 'cable', length: 30, width: 2.6, thick: 2.6, diameter: 2.6, wood: 'wire_blue' });
  const ops = r.tip.steps.flatMap(s => s.do);
  assert.deepEqual(ops.find(o => o.op === 'strip'), { op: 'strip', board: 'A', end: 'right', length: 1.1 });
  assert.equal(ops.find(o => o.op === 'fitting').type, 'wago', 'loại cút lạ thành cút bấm');
  assert.deepEqual(r.issues, []);
});

test('thể loại sơn: băng dính, quét sơn, bóc băng', () => {
  const c = P.options({ genre: 'painting' });
  assert.equal(c.genre, 'painting');
  assert.match(P.buildOutlineInstruction(c), /băng dính/);
  const ins = P.buildTipsInstruction(c, { title: 'x', tips: [{ n: 1, title: 'a', idea: 'b' }] }, { range: [1, 1] });
  assert.match(ins, /"op":"paint"/);
  assert.doesNotMatch(ins, /"op":"cut"/);
  const st = (k, d) => ({ label: 'L' + k, say: ['Step ' + ['one', 'two', 'three', 'four'][k - 1] + ', press the tape down firmly along the pencil line here.'], do: d });
  const raw = { boards: [{ id: 'A', length: 46, width: 20, thick: 1.8, wood: 'mdf' }], steps: [
    { key: 'intro', say: ['Paint always creeps under the tape and ruins the line.', 'Here is the fix that stops it every time.'], do: [] },
    st(1, [{ op: 'measure', board: 'A', from: 0, to: 10 }]), st(2, [{ op: 'tape', board: 'A', from: [1, 10.8], to: [45, 10.8] }]),
    st(3, [{ op: 'paint', board: 'A', area: [0, 0, 99, 11.6], color: 'paint_navy' }, { op: 'cut', board: 'A', at: 5 }]), st(4, [{ op: 'peel', board: 'A', tape: 1 }]),
    { key: 'result', say: ['A razor sharp line between the two colors, with no bleeding at all.', 'Peeling while wet stops the dried paint film from tearing off with the tape.'], do: [{ op: 'check', text: 'Crisp line' }] }] };
  const r = P.normalizeTip(raw, { n: 1, title: 't' }, 'painting');
  assert.equal(r.tip.boards[0].wood, 'mdf');
  const ops = r.tip.steps.flatMap(s => s.do);
  const paint = ops.find(o => o.op === 'paint');
  assert.deepEqual(paint.area, [0, 0, 46, 11.6]);
  assert.equal(paint.color, 'paint_navy');
  assert.ok(r.issues.some(i => /cut/.test(i)));
  assert.ok(!ops.some(o => o.op === 'cut'));
});

test('thể loại bếp và dọn nhà: vết bẩn có sẵn, rắc, xịt, chà, lau', () => {
  const c = P.options({ genre: 'cleaning' });
  assert.equal(c.genre, 'cleaning');
  assert.match(P.buildOutlineInstruction(c), /baking soda/);
  const ins = P.buildTipsInstruction(c, { title: 'x', tips: [{ n: 1, title: 'a', idea: 'b' }] }, { range: [1, 1] });
  assert.match(ins, /"op":"scrub"/);
  const st = (k, d) => ({ label: 'L' + k, say: ['Step ' + ['one', 'two', 'three', 'four'][k - 1] + ', work over the greasy spot slowly and evenly here.'], do: d });
  const raw = { boards: [{ id: 'A', length: 46, width: 30, wood: 'stove_glass', stains: [{ at: [12, 10], size: 6, type: 'grease' }, { at: [40, 25], size: 3, type: 'blood' }] }], steps: [
    { key: 'intro', say: ['Baked on grease will not wipe off a glass stovetop.', 'Here is a gentle fix that never scratches it.'], do: [] },
    st(1, [{ op: 'sprinkle', board: 'A', at: [12, 10] }]), st(2, [{ op: 'spray', board: 'A', at: [12, 10] }]),
    st(3, [{ op: 'scrub', board: 'A', at: [12, 10], r: 4 }, { op: 'cut', board: 'A', at: 5 }]), st(4, [{ op: 'note', board: 'A', text: 'Wait 5 min', at: [12, 10] }]),
    { key: 'result', say: ['A sparkling stovetop with no grease left at all.', 'The soda lifts the grease while the vinegar loosens it, so nothing scratches.'], do: [{ op: 'check', text: 'Grease gone' }] }] };
  const r = P.normalizeTip(raw, { n: 1, title: 't' }, 'cleaning');
  const b = r.tip.boards[0];
  assert.equal(b.wood, 'stove_glass');
  assert.equal(b.stains[1].type, 'grease');
  assert.ok(r.issues.some(i => /cut/.test(i)));
  assert.ok(r.issues.some(i => /40, 25/.test(i)), 'vết bẩn không ai chà phải báo');
  assert.ok(!r.issues.some(i => /12, 10/.test(i)));
});

test('thể loại làm vườn: đào trước rồi mới trồng', () => {
  const c = P.options({ genre: 'gardening' });
  assert.equal(c.genre, 'gardening');
  assert.match(P.buildTipsInstruction(c, { title: 'x', tips: [{ n: 1, title: 'a', idea: 'b' }] }, { range: [1, 1] }), /"op":"dig"/);
  const st = (k, d) => ({ label: 'L' + k, say: ['Step ' + ['one', 'two', 'three', 'four'][k - 1] + ', work slowly around the young plant and keep the roots moist.'], do: d });
  const raw = { boards: [{ id: 'A', length: 50, width: 28, wood: 'oak' }], steps: [
    { key: 'intro', say: ['Tomato seedlings planted too shallow flop over in the first wind.', 'Here is how to plant them so they stand up strong.'], do: [] },
    st(1, [{ op: 'dig', board: 'A', at: [10, 14] }]), st(2, [{ op: 'plant', board: 'A', at: [10, 14], type: 'tomato' }, { op: 'plant', board: 'A', at: [40, 14], type: 'cactus' }]),
    st(3, [{ op: 'water', board: 'A', at: [10, 14] }]), st(4, [{ op: 'mulch', board: 'A', area: [0, 0, 80, 28] }]),
    { key: 'result', say: ['Strong upright plants with deep roots all along the stem.', 'Tomatoes grow extra roots from a buried stem, so they drink and stand better.'], do: [{ op: 'check', text: 'Deep roots' }] }] };
  const r = P.normalizeTip(raw, { n: 1, title: 't' }, 'gardening');
  assert.equal(r.tip.boards[0].wood, 'soil');
  const ops = r.tip.steps.flatMap(s => s.do);
  assert.equal(ops.filter(o => o.op === 'plant')[1].type, 'seedling');
  assert.deepEqual(ops.find(o => o.op === 'mulch').area, [0, 0, 50, 28]);
  assert.ok(r.issues.some(i => /40, 14/.test(i)));
  assert.ok(!r.issues.some(i => /10, 14/.test(i)));
});

test('thể loại xe máy: siết chỉ trên đĩa, đo khe chỉ trên bugi, không xịt dầu lên đĩa', () => {
  const c = P.options({ genre: 'motorbike' });
  assert.equal(c.genre, 'motorbike');
  assert.match(P.buildTipsInstruction(c, { title: 'x', tips: [{ n: 1, title: 'a', idea: 'b' }] }, { range: [1, 1] }), /"op":"tighten"/);
  const st = (k, d) => ({ label: 'L' + k, say: ['Step ' + ['one', 'two', 'three', 'four'][k - 1] + ', snug the next bolt across the disc from the last one you did.'], do: d });
  const raw = { boards: [{ id: 'A', kind: 'part', part: 'disc', length: 99 }, { id: 'B', kind: 'part', part: 'plug' }], steps: [
    { key: 'intro', say: ['Bolts tightened in a circle can pull a brake disc out of true.', 'Here is the pattern mechanics use to keep it flat.'], do: [] },
    st(1, [{ op: 'tighten', board: 'A', bolt: 1 }, { op: 'tighten', board: 'B', bolt: 2 }]), st(2, [{ op: 'tighten', board: 'A', bolt: 9 }]),
    st(3, [{ op: 'gauge', board: 'B' }, { op: 'gauge', board: 'A' }]), st(4, [{ op: 'spray', board: 'A', with: 'lube' }]),
    { key: 'result', say: ['An evenly clamped disc that runs true with no wobble.', 'Working across the circle pulls the disc down evenly, so it never warps.'], do: [{ op: 'check', text: 'Even clamp' }] }] };
  const r = P.normalizeTip(raw, { n: 1, title: 't' }, 'motorbike');
  assert.equal(r.tip.boards[0].length, 30);
  assert.equal(r.tip.boards[1].part, 'plug');
  const ops = r.tip.steps.flatMap(s => s.do);
  assert.equal(ops.filter(o => o.op === 'tighten').length, 2);
  assert.equal(ops.filter(o => o.op === 'tighten')[1].bolt, 6);
  assert.equal(ops.filter(o => o.op === 'gauge').length, 1);
  assert.ok(r.issues.some(i => /dầu lên đĩa/.test(i)));
  assert.ok(r.issues.some(i => /tighten/.test(i)) && r.issues.some(i => /gauge/.test(i)));
});

const named = titles => JSON.stringify({ ...JSON.parse(outlineReply(titles.length)), title: `${titles.length} Plumbing Fixes`, tips: titles.map(title => ({ title, short: 'X', idea: 'Why.' })) });
const DONE = ['Paper Wrap Square Cut', 'Add the Socket Depth', 'Mark Alignment First', 'Deburr Inside and Out', 'Prime and Glue Both', 'Quarter Turn and Hold'];

test('video sau khác video trước: ca sửa đã dùng không lặp, mẹo cũ bị đòi đổi, cuối cùng thì bỏ', () => {
  const next = P.options({ genre: 'plumbing', count: 10, avoid: DONE, usedCases: ['trap', 'toilet'], past: ['10 Plumbing Fixes — One.'], round: 1 });
  assert.deepEqual(P.freshCases(next), ['shower', 'tap']);
  assert.deepEqual(P.freshCases(P.options({ genre: 'plumbing', usedCases: ['trap', 'toilet', 'shower', 'tap'] })), []);
  const ask = P.buildOutlineInstruction(next);
  assert.match(ask, /KHÁC HẲN các video trước/); assert.match(ask, /GÓC NHÌN CỦA VIDEO NÀY/);
  assert.notEqual(ask.match(/GÓC NHÌN[^\n]*/)[0], P.buildOutlineInstruction(P.options({ genre: 'plumbing' })).match(/GÓC NHÌN[^\n]*/)[0]);
  assert.doesNotMatch(P.buildOutlineInstruction(P.options({ genre: 'plumbing', topic: 'x' })), /GÓC NHÌN/);
  assert.doesNotMatch(P.buildOutlineInstruction(P.options({ genre: 'plumbing', usedCases: ['trap', 'toilet', 'shower', 'tap'] })), /CA SỬA RIÊNG/);

  const reply = named(['Case one', 'Case two', 'Paper Wrap, Square Cut', 'Mark Alignment Before Glue', 'Prime and Glue Both Sides', 'Slope the Drain', 'Two Forty Fives', 'Dry Fit Run', 'Add a Tee Branch', 'Couplings Save Cracks']);
  assert.throws(() => P.parseOutline(reply, next), e => e.fixable && /Paper Wrap/.test(e.fix) && /Mark Alignment/.test(e.fix) && /Prime and Glue/.test(e.fix));
  const o = P.parseOutline(reply, next, { last: true });
  assert.equal(o.tips.length, 7); assert.deepEqual(o.tips.map(t => t.n), [1, 2, 3, 4, 5, 6, 7]);
  assert.deepEqual(o.tips.map(t => t.repair || ''), ['shower', 'tap', '', '', '', '', '']);
  assert.equal(o.title, '7 Plumbing Fixes');
  assert.throws(() => P.parseOutline(named(['A one', 'B two', ...DONE]), next, { last: true }), /gần hết chiêu/);
});

test('so tên mẹo: đổi vài chữ vẫn là một chiêu, chiêu khác thì không', () => {
  assert.ok(P.sameTrick('Fix a Running Toilet', 'Stop a Toilet Running'));
  assert.ok(P.sameTrick('Descale a Shower Head', 'Descale a Blocked Shower'));
  assert.ok(!P.sameTrick('Size End Grain First', 'Sand End Grain Finest'));
  assert.ok(!P.sameTrick('Cut Wire Ends Square', 'Label Both Wire Ends'));
  assert.ok(!P.sameTrick('Trick title 1', 'Trick title 2'));
});
