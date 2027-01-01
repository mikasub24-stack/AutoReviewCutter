const test = require('node:test');
const assert = require('node:assert/strict');
const Plan = require('../src/life-plan.js');
const Memory = require('../src/life-memory.cjs');

test('Lệnh vẽ: chỉ nhận tên có trong bảng, đồ vật tối đa 3 món', () => {
  assert.deepEqual(Plan.cleanLook({ season: 'Autumn', wall: 'sage', floor: 'gold', outfits: { me: 'blue', ghost: 'red' } }, ['me']), { season: 'autumn', wall: 'sage', outfits: { me: 'blue' } });
  assert.equal(Plan.cleanLook({ wall: 'neon' }), null);
  assert.deepEqual(Plan.cleanProps(['Letters', 'watering can', 'dragon', 'cake', 'radio']), ['letters', 'watering_can', 'cake']);
});

test('Lệnh vẽ đi từ kịch bản tới timeline của bộ vẽ', () => {
  const look = { season: 'spring', wall: 'peach', outfits: { me: 'green' } };
  const { script } = Plan.normalizeScript({ title: 'The Blue Teapot', look, cast: [{ id: 'me', role: 'elder_man' }], scenes: [{ place: 'kitchen', tod: 'morning', props: ['letters', 'radio'], narration: 'I set the old radio beside the letters and wait for the kettle.', actors: [{ id: 'me', beats: [{ s: 0, pose: 'sit' }] }] }] });
  assert.deepEqual(script.look, look);
  assert.deepEqual(script.scenes[0].props, ['letters', 'radio']);
  const tl = Plan.compile(script);
  assert.deepEqual(tl.look, look);
  assert.deepEqual(tl.scenes[0].props, ['letters', 'radio']);
});

test('Bộ cảnh: 60 video liền không trùng bộ nhà, hai video kề nhau khác màu tường, sàn, rèm, áo', () => {
  let ledger = [];
  const seen = new Set();
  let last = null;
  for (let i = 0; i < 60; i++) {
    const history = Memory.pastStories({}, ledger, 'now');
    const look = Memory.freshLook({ wall: 'sage', curtain: 'rust', outfits: { me: 'blue' } }, history, 'video ' + i, ['me', 'ruth']);
    const key = [look.wall, look.paper, look.floor, look.curtain].join('/');
    assert.ok(!seen.has(key), 'trùng bộ nhà ở video ' + i);
    seen.add(key);
    assert.notEqual(look.outfits.me, look.outfits.ruth);
    if (last) for (const f of ['wall', 'floor', 'curtain', 'paper']) assert.notEqual(look[f], last[f], f + ' lặp ở video ' + i);
    if (last) assert.notEqual(look.outfits.me, last.outfits.me);
    last = look;
    ledger = Memory.remember(ledger, Memory.entryOf('r' + i, { createdAt: i + 1 }, { title: 'Story number ' + i, look, scenes: [{ narration: 'I open the door. I wait.' }] }));
  }
});

test('Sổ nhớ: truyện đã xóa vẫn còn để truyện mới không lặp', () => {
  const ledger = Memory.remember([], Memory.entryOf('old', { createdAt: 5, storySignature: { premise: 'A widower repairs the garden gate before his daughter visits', turn: 'The hinge breaks in the rain' } },
    { title: 'The Garden Gate', scenes: [{ narration: 'The gate stuck again. I fetched oil.' }, { narration: 'She closed it softly.' }] }));
  const history = Memory.pastStories({}, ledger, 'new');
  assert.equal(history.length, 1);
  assert.equal(history[0].title, 'The Garden Gate');
  assert.equal(history[0].first, 'The gate stuck again.');
  assert.equal(history[0].last, 'She closed it softly.');
  // truyện còn trong danh sách thì không tính hai lần, truyện đang viết không tính
  assert.equal(Memory.pastStories({ old: { title: 'The Garden Gate', createdAt: 5 } }, ledger, 'new').length, 1);
  assert.equal(Memory.pastStories({}, ledger, 'old').length, 0);
});

test('Lời dặn Muse: có lệnh vẽ và danh sách tập đã làm', () => {
  const config = Plan.options({ minutes: 8, storyRecipe: Plan.selectRecipe({}).id, history: [{ title: 'The Garden Gate', premise: 'A widower repairs the gate', look: { wall: 'sage', season: 'autumn' } }] });
  const text = Plan.buildOutlineInstruction(config, { marker: 'x' });
  assert.match(text, /LỆNH VẼ/);
  assert.match(text, /The Garden Gate/);
  assert.match(text, /đã vẽ: autumn, tường sage/);
  assert.match(text, /không quá 3 cảnh liền nhau/);
});
