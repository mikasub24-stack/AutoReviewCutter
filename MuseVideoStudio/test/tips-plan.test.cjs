'use strict';
const test = require('node:test'), assert = require('node:assert/strict');
const P = require('../src/tips-plan.js');
const { createTipsWriter } = require('../src/tips-write.cjs');

const outlineReply = n => JSON.stringify({ title: `${n} Woodworking Tricks`, tips: Array.from({ length: n }, (_, i) => ({ n: i + 1, title: `Trick title ${i + 1}`, short: 'BIG\\nTEXT', idea: 'Why it works.' })),
  hook: ['One.', 'Two.', 'Three.'], hookText: { words: ['A PEN', 'A SAW', 'A SQUARE'], teaserText: 'LAST ONE' }, outro: ['Bye.', 'Save it.'],
  upload: { title: 'Great title', description: 'Desc.', hashtags: ['woodworking', '#diy'], tags: ['wood', '#tips'], shortsHashtags: ['#shorts'] }, thumbs: { long: ['thumb a'], shorts: ['s1'] } });
const tip = n => ({ n, tools: ['Tape', 'Pen', 'Saw'], boards: [{ id: 'A', length: 48, width: 9, thick: 2, wood: 'pine' }], steps: [
  { key: 'intro', say: ['Trick number one.', 'A cut that wanders ruins a project.', 'Here is the fix.'], do: [] },
  { label: 'Measure 30', say: ['Step one, measure thirty centimeters from the end and make a tick.'], do: [{ op: 'measure', board: 'A', from: 0, to: 30, label: '30 cm' }] },
  { label: 'Square a line', say: ['Hold a square on the edge and draw the line across.'], do: [{ op: 'line', board: 'A', at: 30, angle: 90 }] },
  { label: 'X the waste', say: ['Step three, mark the waste side with an X so you know where to cut.'], do: [{ op: 'x', board: 'A', at: [39, 4.5] }] },
  { label: 'Cut', say: ['Step four, saw on the waste side of the line, and let the saw do the work for you.'], do: [{ op: 'cut', board: 'A', at: 30, waste: 'right' }, { op: 'fly' }] },
  { key: 'result', say: ['And that is a clean square end, exactly thirty centimeters long.', 'Cutting beside the line keeps the size exact.'], do: [] }] });

test('dàn ý: đủ mẹo, chữ to hai dòng, hashtag có dấu #, tag không #', () => {
  const o = P.parseOutline('xx ```json\n' + outlineReply(8) + '\n```\nMSDONEabc123', P.options({ count: 8 }));
  assert.equal(o.tips.length, 8); assert.equal(o.tips[0].short, 'BIG\nTEXT');
  assert.deepEqual(o.upload.hashtags, ['#woodworking', '#diy']); assert.deepEqual(o.upload.tags, ['wood', 'tips']);
  assert.throws(() => P.parseOutline(outlineReply(3), P.options({ count: 8 })), e => e.fixable);
  assert.equal(P.options({ count: 30 }).count, P.MAX_TIPS); assert.equal(P.options({ count: 1 }).count, P.MIN_TIPS);
});

test('chi tiết mẹo: tự thêm «Trick number N.», đánh số «Step …», bỏ thao tác lạ nhưng báo lỗi, luôn kết bằng check xanh', () => {
  const r = P.normalizeTip(tip(3), { n: 3, title: 'Cut square', short: 'CUT' });
  const s = r.tip.steps;
  assert.deepEqual(s[0].say.slice(0, 1), ['Trick number three.']); assert.equal(s[0].say.filter(x => /trick number/i.test(x)).length, 1);
  assert.match(s[2].say[0], /^Step two, hold a square/);
  assert.equal(s.at(-1).key, 'result'); assert.ok(s.at(-1).do.some(o => o.op === 'check'));
  assert.ok(r.issues.some(x => /fly/.test(x)));
  assert.deepEqual(s.map(x => x.key), ['intro', 's1', 's2', 's3', 's4', 'result']);
  const bad = P.normalizeTip({ ...tip(1), steps: tip(1).steps.map(x => x.label === 'X the waste' ? { ...x, do: [{ op: 'dot', board: 'A', at: [5, 5] }] } : x) }, { n: 1, title: 't' });
  assert.ok(bad.issues.some(x => /đánh X/.test(x)), 'cưa mà chưa đánh X phần bỏ');
  const out = P.normalizeTip({ ...tip(1), steps: tip(1).steps.map(x => x.label === 'Cut' ? { ...x, do: [{ op: 'cut', board: 'A', at: 90 }] } : x) }, { n: 1, title: 't' });
  assert.ok(out.issues.some(x => /ngoài tấm/.test(x)));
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
    const tips = []; for (let n = a; n <= b; n++) tips.push(n === 3 && firstBad ? { n, boards: [], steps: [] } : clean(n));
    if (a <= 3 && b >= 3) firstBad = false;
    return JSON.stringify({ tips }) + '\nMSDONE' + marker;
  };
  const w = createTipsWriter({ ask, delay: async () => {}, getSettings: () => ({}) });
  const r = await w.write({ options: { count: 6 }, onDraft: d => drafts.push(Object.keys(d.tips).length) });
  assert.equal(r.script.tips.length, 6);
  assert.equal(asked.length, 1 + 3 + 1, 'một lượt hỏi lại cho mẹo 3');
  assert.match(asked[3], /SỬA LỖI/);
  assert.deepEqual(drafts, [0, 2, 4, 6]);
  // làm tiếp từ nháp: không hỏi lại dàn ý và các mẹo đã có
  asked.length = 0;
  const o = r.outline, have = Object.fromEntries(r.script.tips.slice(0, 4).map((t, i) => [i + 1, t]));
  await w.write({ options: { count: 6 }, resume: { outline: o, tips: have } });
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
  const r = await w.write({ options: { count: 6 } });
  assert.equal(r.script.tips.length, 6);
  assert.deepEqual(used, [6, 7]); assert.deepEqual(failed, [6]);
  assert.equal(asked.filter(i => !/Viết CHI TIẾT/.test(i)).length, 1, 'không hỏi lại dàn ý');
  assert.equal(asked.filter(i => /các mẹo số 1–2/.test(i)).length, 1, 'không viết lại mẹo 1–2');
});
