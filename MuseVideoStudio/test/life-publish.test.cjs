// Gói đăng YouTube của truyện chiến tranh: mô tả có bối cảnh thật + điều rút ra, thẻ tag theo thời kỳ / phe / bối cảnh, hashtag cụ thể; truyện đời thường giữ nguyên.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const Plan = require('../src/life-plan.js');

const seeded = seed => { let x = seed >>> 0; return () => ((x = (Math.imul(x, 1664525) + 1013904223) >>> 0) / 4294967296); };
const cfg = () => Plan.options({ category: 'war', era: 'ww2', warKind: 'human', minutes: 6, storyRecipe: Plan.selectRecipe({ category: 'war', kind: 'human', history: [] }).id, warSetup: Plan.selectWarSetup({ era: 'ww2', kind: 'human', rand: seeded(5) }), history: [] });
const places = ['warcamp', 'trench', 'warcamp', 'ruins', 'trench', 'battlefield', 'warroom', 'trench'];
const HIST = { event: 'The Waal crossing at Nijmegen', date: '20 September 1944', place: 'Nijmegen, the Netherlands', people: ['Major Julian Cook, 3rd Battalion, 504th Parachute Infantry Regiment'], sources: ['A Bridge Too Far, Cornelius Ryan'], sequence: [{ when: 'early afternoon', what: 'The battalion waits behind the embankment for the canvas boats to arrive.' }, { when: 'about three o\'clock', what: 'Under a smoke screen every man carries the boats to the water and rows across the Waal.' }, { when: 'late afternoon', what: 'They land on the far bank and attack north toward the railway bridge.' }, { when: 'evening', what: 'The bridges over the Waal are taken.' }], meaning: 'Ordinary men crossed open water in daylight because the whole plan depended on it.', unsure: ['How many boats made the second trip'] };
const phaseAt = i => i < 2 ? 0 : Math.min(4, 1 + Math.floor((i - 2) / 3));
const outlineJson = over => JSON.stringify({
  title: 'Eleven Names Chalked on One Wrist', hook: 'The radio will click once more before dawn, and I still do not know whose wrist I am supposed to find.',
  premise: 'A signals corporal must find the one unit that missed the order to withdraw before the ridge road closes.',
  turn: 'The corporal learns the missing unit has been answering with lamps, not the radio, because its set was buried yesterday.',
  payoff: 'She lights the old trench lamp in the pattern of the missing unit and the eleven walk out before the road closes.',
  signature: 'A trench lamp trimmed by someone unseen every night, its wick pattern the unit’s private signal.',
  theme: 'The corporal trusts a small unglamorous habit over the radio and it saves the unit.', weather: 'thin fog at dawn',
  context: 'Field radios of the early 1940s were bulky, fragile and easily lost, so signal corps units kept lamps and flags as a second way to talk across a ridge.',
  keywords: ['Signal Corps', 'field radio', 'trench lamp', 'ridge road retreat', 'signal corps', 'x', 'a very long keyword that goes on and on forever'],
  cast: [{ id: 'me', role: 'soldier', side: 'a', skin: 'olive', note: 'Anh, signals corporal' }, { id: 'sgt', role: 'officer', side: 'a', skin: 'tan', note: 'the sergeant' }],
  scenes: Array.from({ length: 16 }, (_, i) => ({ n: i + 1, place: places[i % places.length], tod: ['morning', 'day', 'evening', 'night'][i % 4], title: `Moment ${i + 1}`, summary: `The corporal checks the lamp and counts the names again, scene ${i + 1}.`, phase: phaseAt(i) })),
  history: HIST,
  ...over
});
const timelineOf = script => ({ total: 60 * 7, scenes: script.scenes.map((s, i) => ({ t0: i * 26 })) });

test('dàn ý chiến tranh: «context» và «keywords» được yêu cầu trong prompt và giữ lại sạch sẽ', () => {
  const prompt = Plan.buildOutlineInstruction(cfg(), { marker: 'q1' });
  assert.match(prompt, /"context":/); assert.match(prompt, /"keywords":\[/); assert.match(prompt, /Ý NGHĨA CHO NGƯỜI XEM/);
  const o = Plan.parseOutline(outlineJson(), cfg());
  assert.match(o.context, /Field radios/);
  assert.deepEqual(o.keywords, ['signal corps', 'field radio', 'trench lamp', 'ridge road retreat'], 'chữ thường, bỏ trùng, bỏ cụm quá ngắn / quá dài');
  const none = Plan.parseOutline(outlineJson({ context: undefined, keywords: undefined }), cfg());
  assert.equal(none.context, ''); assert.deepEqual(none.keywords, [], 'thiếu thì để trống chứ không làm hỏng dàn ý');
});

test('context và keywords đi từ dàn ý tới kịch bản chuẩn hóa', () => {
  const o = Plan.parseOutline(outlineJson(), cfg()), items = new Map();
  o.scenes.forEach((s, i) => items.set(i + 1, { n: i + 1, narration: 'x '.repeat(70), cam: 'push', mood: 'cool', actors: [{ id: 'me', at: Plan.PLACES[s.place].stands[0], beats: [{ s: 0, pose: 'stand', face: 'stiff' }] }] }));
  const { script } = Plan.normalizeScript(Plan.assemble(o, items));
  assert.match(script.context, /Field radios/); assert.equal(script.keywords[0], 'signal corps');
});

test('gói đăng truyện chiến tranh: mô tả có bối cảnh thật, điều rút ra, ghi rõ chuyện thật và nguồn, chương và hashtag', () => {
  const o = Plan.parseOutline(outlineJson(), cfg()), script = { ...o, lang: 'en', cast: o.cast };
  script.scenes = o.scenes;
  const pack = Plan.publishPack(script, timelineOf(script));
  assert.ok(pack.description.startsWith(pack.hashtags.slice(0, 3).join(' ') + '\n\nThe radio will click once more'), 'ba hashtag đầu bài, rồi tới câu mở');
  assert.ok(pack.description.includes(o.context), 'có bối cảnh lịch sử');
  assert.match(pack.description, /What this story shows: The corporal trusts/);
  assert.match(pack.description, /Based on the true story of The Waal crossing at Nijmegen \(20 September 1944\), Nijmegen, the Netherlands\./); assert.match(pack.description, /computer-generated/);
  assert.ok(!/fictional/.test(pack.description));   // bản 58: mô tả không còn mục Sources
  assert.match(pack.description, /\nChapters\n0:00 Intro\n/);
  assert.equal(pack.chapters[0].t, 0);
  assert.ok(pack.chapters.length >= 3 && pack.chapters.every((c, i, a) => !i || c.t - a[i - 1].t >= 10), 'chương cách nhau ≥ 10 giây như YouTube yêu cầu');
  assert.ok(pack.hashtags.length >= 3 && pack.hashtags.length <= 6, pack.hashtags.join(' '));
  assert.equal(pack.hashtags[0], '#WW2'); assert.ok(pack.hashtags.includes('#SignalCorps') && pack.hashtags.includes('#FoxholeLetters'));
  assert.ok(pack.hashtags.every(h => /^#[A-Za-z0-9]+$/.test(h)), 'hashtag không có dấu cách / ký tự lạ');
  assert.ok(pack.description.trim().endsWith(pack.hashtags.slice(3).join(' ')), 'các hashtag còn lại nằm cuối bài');
});

test('truyện thời kỳ hư cấu vẫn ghi chú hư cấu, không nhận là chuyện thật', () => {
  const pack = Plan.publishPack({ title: 'A Quiet Night At The Wall', hook: 'The torches went out one by one.', era: 'fiction', history: HIST, scenes: [{ place: 'fortress', title: 'Gate' }] }, { total: 90, scenes: [{ t0: 0 }] });
  assert.ok(!/true story/i.test(pack.description));
  const n = Plan.normalizeScript({ title: 'A Quiet Night At The Wall', hook: 'h', era: 'fiction', history: HIST, cast: [{ id: 'me', role: 'soldier', side: 'a' }], scenes: [{ n: 1, place: 'trench', tod: 'day', narration: 'x '.repeat(60), actors: [{ id: 'me', at: Plan.PLACES.trench.stands[0], beats: [{ s: 0, pose: 'stand', face: 'neutral' }] }] }] }).script;
  assert.equal(n.history, undefined, 'chuẩn hóa bỏ history ở thời kỳ hư cấu');
});

test('thẻ tag: 15–20 thẻ cụ thể theo tập, mỗi thẻ ≤ 30 ký tự, tổng ≤ 500, không trùng', () => {
  const o = Plan.parseOutline(outlineJson(), cfg()), pack = Plan.publishPack({ ...o, scenes: o.scenes }, timelineOf(o));
  assert.ok(pack.tags.length >= 15 && pack.tags.length <= 20, String(pack.tags.length));
  assert.ok(pack.tags.every(t => t.length <= 30 && t === t.toLowerCase().trim()));
  assert.equal(new Set(pack.tags).size, pack.tags.length);
  assert.ok(pack.tags.join(',').length <= 500);
  for (const must of ['signal corps', 'ww2', 'world war 2', 'war stories', 'true story', 'the waal crossing at nijmegen', 'trench warfare']) assert.ok(pack.tags.includes(must), 'thiếu thẻ ' + must);
  assert.ok(pack.tags.indexOf('signal corps') < pack.tags.indexOf('war stories'), 'thẻ riêng của tập đứng trước thẻ chung của kênh');
  assert.match(pack.text, new RegExp(`TAGS \\(${pack.tags.length}\\)`));
});

test('thiếu context và keywords vẫn ra gói đăng hợp lệ (không để chuỗi «undefined»)', () => {
  for (const era of ['ancient', 'ww2', 'vietnam', 'fiction']) {
    const pack = Plan.publishPack({ title: 'A Quiet Night At The Wall', hook: 'The torches went out one by one.', era, scenes: [{ place: 'fortress', title: 'Gate' }, { place: 'trench', title: 'Wall' }] }, { total: 90, scenes: [{ t0: 0 }, { t0: 40 }] });
    assert.ok(!/undefined|\[object/.test(pack.text), era);
    assert.ok(pack.tags.length >= 8 && pack.hashtags.length >= 2, era);
    assert.ok(pack.hashtags.every(h => h.startsWith('#')));
  }
});

test('truyện đời thường giữ nguyên gói đăng cũ (không có bối cảnh lịch sử, tối đa 14 thẻ)', () => {
  const pack = Plan.publishPack({ title: 'The Letter I Carried For Forty Years', hook: 'I waited forty years for an answer.', scenes: [{ place: 'home', title: 'Intro' }] }, { total: 100, scenes: [{ t0: 0 }] });
  assert.ok(pack.tags.length <= 14 && pack.tags.includes('life stories'));
  assert.ok(!/fictional|World War/.test(pack.description));
});
