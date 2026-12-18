const test = require('node:test');
const assert = require('node:assert/strict');
const { checkNativeScene } = require('../src/life-native-validate.js');
const { repairBattle } = require('../src/life-battle-repair.cjs');
const plan = require('../src/life-plan.js');
const { createLifeWriter } = require('../src/life-write.cjs');

// Lỗi thật (Hengyang, cảnh 29): «battle.artillery: mốc p=0 là move nhưng không đi đâu». Pháo (howitzer) không di chuyển được,
// Muse AI vẫn ghi «move» đứng yên; viết lại lượt nào cũng lặp lại nên cả truyện dừng.
const base = () => ({
  version: 1, seed: 3, terrain: { size: [120, 120], height: 0, relief: 0, mat: 'dat' },
  materials: { dat: { finish: 'ground', color: '#6b5b45' } },
  objects: [{ id: 'city_ground', kind: 'box', mat: 'dat', at: [0, -0.05, 0], size: [10, 0.1, 10] }],
  light: { sky: '#8d969c', key: '#d9d4c8', fill: '#a8b4bd', sun: [-4, 8, 6], strength: 1.4 },
  cameras: [{ p: 0, eye: [0, 12, 30], target: [0, 0, 0], fov: 50 }], blocking: {},
  battle: { seconds: 30, units: [
    { id: 'artillery', side: 'a', kind: 'howitzer', count: 2, keys: [{ p: 0, at: [-20, 10], do: 'move' }, { p: 100, at: [-20, 10], do: 'fire', target: 'foe' }] },
    { id: 'foe', side: 'b', kind: 'infantry', count: 6, keys: [{ p: 0, at: [20, 10], do: 'hold' }, { p: 100, at: [20, 10], do: 'hold' }] },
  ], events: [] },
});
const said = s => { try { checkNativeScene(s, []); return ''; } catch (e) { return e.message; } };

test('đúng lỗi thật: pháo «move» đứng yên bị bộ soát chặn, sau khi tự sửa thì hợp lệ', () => {
  const s = base();
  assert.match(said(s), /battle\.artillery: mốc p=0 là move nhưng không đi đâu/);
  const notes = repairBattle(s.battle);
  assert.ok(notes.length >= 1, notes.join('|'));
  assert.equal(s.battle.units[0].keys[0].do, 'hold');
  assert.equal(said(s), '');
});

test('pháo ghi đi sang chỗ khác: pháo không di chuyển nên ở nguyên vị trí đầu, vẫn bắn', () => {
  const s = base(); s.battle.units[0].keys[1].at = [-5, 10];
  assert.match(said(s), /nhanh quá sức|không đi đâu/);
  repairBattle(s.battle);
  assert.deepEqual(s.battle.units[0].keys.map(k => k.at), [[-20, 10], [-20, 10]]);
  assert.equal(s.battle.units[0].keys[1].do, 'fire');
  assert.equal(said(s), '');
});

test('bộ binh «tiến» mà không đi đâu thành đứng yên; «đứng» mà mốc sau ở chỗ khác thành đi', () => {
  const s = base();
  s.battle.units[1].keys = [{ p: 0, at: [20, 10], do: 'advance', target: 'artillery' }, { p: 50, at: [20.4, 10], do: 'hold' }, { p: 100, at: [10, 10], do: 'hold' }];
  assert.match(said(s), /không đi đâu|đứng tại chỗ/);
  const notes = repairBattle(s.battle);
  assert.equal(notes.filter(n => n.startsWith('foe')).length, 2);
  assert.deepEqual(s.battle.units[1].keys.map(k => k.do), ['hold', 'move', 'hold']);
  assert.equal(said(s), '');
});

test('lỗi khác không bị che: bắn thiếu mục tiêu, đi nhanh quá sức, mốc sai kiểu vẫn do bộ soát báo', () => {
  const noTarget = base(); delete noTarget.battle.units[0].keys[1].target; repairBattle(noTarget.battle);
  assert.match(said(noTarget), /bắn cần target/);
  const fast = base(); fast.battle.units[1].keys = [{ p: 0, at: [20, 10], do: 'move' }, { p: 10, at: [60, 10], do: 'hold' }, { p: 100, at: [60, 10], do: 'hold' }];
  repairBattle(fast.battle);
  assert.match(said(fast), /nhanh quá sức/);
  assert.doesNotThrow(() => repairBattle({ units: [null, { keys: 5 }, { id: 'x', keys: [{ at: 'sai', do: 1 }] }] }));
  assert.deepEqual(repairBattle(undefined), []);
});

// Cả quy trình viết truyện (Muse giả): cảnh nào cũng có pháo «move» đứng yên ở mọi lượt → vẫn viết xong, không bắt bấm «Viết tiếp».
test('viết truyện với Muse giả: pháo «move» đứng yên được tự sửa, truyện không dừng ở lỗi này', async () => {
  const cfg = plan.options({ topic: 'Ga Hành Dương', nativeStage: true, mode: 'story' });
  const outlineRaw = { title: 'The Station at Hengyang', hook: 'The guns kept firing.', cast: [{ id: 'me', role: 'elder_man', note: 'a clerk' }, { id: 'yo', role: 'young_man', note: 'a soldier' }, { id: 'cl', role: 'woman', note: 'a nurse' }],
    scenes: Array.from({ length: 33 }, (_, i) => ({ n: i + 1, place: 'street', tod: 'day', title: 'Ga Hành Dương', summary: 'Nền thành phố.' })) };
  const brief = { briefs: [{ n: 1, notes: 'Toàn cảnh thành phố.', features: [{ id: 'city_ground', source: 'Nền thành phố', detail: 'mặt đất phố xá', form: 'terrain' }] }] };
  const sentences = ['It was an ordinary morning at the station.', 'The rails ran across the old city like two thin lines.', 'Nobody on the platform spoke for a long moment.', 'Then the whistle sounded far away, and everyone looked up.', 'And I remember thinking that nothing would be the same.'];
  const scene = n => ({ n, narration: 'Scene ' + n + ': ' + sentences.join(' '), cam: 'push', mood: 'warm', extras: 0, actors: [{ id: 'me', at: plan.PLACES.street.stands[0], beats: [{ s: 0, pose: 'stand', face: 'neutral' }] }],
    nativeStage: { ...base(), blocking: { me: [{ p: 0, at: [0, 0, 6], pose: 'stand' }] } }, drawingLinks: { city_ground: ['@terrain'] } });
  const asked = [];
  const writer = createLifeWriter({ delay: async () => {}, notify: () => {}, ask: async (_, q, marker) => {
    let body;
    if (q.includes('lập DÀN Ý')) body = outlineRaw;
    else if (q.includes('BƯỚC 1/2')) { const nums = JSON.parse(q.split('\n').find(l => l.startsWith('[{"n":'))).map(x => x.n); body = { briefs: nums.map(n => ({ ...brief.briefs[0], n })) }; }
    else if (q.includes('CÁC CẢNH CẦN VIẾT BÂY GIỜ')) { const [a, b] = /CÁC CẢNH CẦN VIẾT BÂY GIỜ: (\d+)–(\d+)/.exec(q).slice(1).map(Number); for (let n = a; n <= b; n++) asked.push(n); body = { scenes: Array.from({ length: b - a + 1 }, (_, i) => scene(a + i)) }; }
    else throw Error('yêu cầu lạ');
    return '```json\n' + JSON.stringify(body) + '\n```\nMSDONE' + marker;
  } });
  const out = await writer.write({ options: cfg, onDraft: () => {} });
  assert.equal(out.script.scenes.length, 33);
  assert.equal(asked.length, 33, 'mỗi cảnh chỉ hỏi một lần, không phải hỏi lại vì lỗi pháo: ' + asked.join(','));
});
