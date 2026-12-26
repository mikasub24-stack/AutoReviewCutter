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
