const test = require('node:test');
const assert = require('node:assert/strict');
const Drawing = require('../src/life-drawing-brief.cjs');
const plan = require('../src/life-plan.js');

// Lỗi thật (truyện Hengyang): AI nối chi tiết nền vào tên một khối bố cục, và bản bóc tách đòi mép đất cho đường ray/sông (Live3D cấm edge trên nước/kim loại).
const config = plan.options({ topic: 'Thành Hành Dương bị vây, đường ray và sông Tương', nativeStage: true, mode: 'story' });
const outline = { scenes: [{ title: 'Ga Hành Dương', summary: 'Nền thành phố, ga đường ray và sông Tương.', place: 'city', tod: 'day' }] };
const brief = { briefs: [{ n: 1, notes: 'Toàn cảnh thành phố, đường ray ở giữa, sông bên phải.', features: [
  { id: 'city_ground', source: 'Nền thành phố', detail: 'mặt đất phố xá', form: 'terrain' },
  { id: 'railway_junction', source: 'ga đường ray', detail: 'đường ray cắt nhau', form: 'ribbon', ground: { widthM: [3, 6], edge: 'dirt' } },
  { id: 'xiang_river', source: 'sông Tương', detail: 'dòng sông', form: 'ribbon', ground: { widthM: [8, 20], edge: 'dirt' } },
] }] };
const stage = (extra = {}) => ({
  version: 1, seed: 3, terrain: { size: [120, 120], height: 0, relief: 0, mat: 'dat' },
  materials: { dat: { finish: 'ground', color: '#6b5b45' }, ray: { finish: 'metal', color: '#444444' }, nuoc: { finish: 'water', color: '#3a5a6a' } },
  objects: [
    { id: 'city_ground', kind: 'box', mat: 'dat', at: [0, -0.05, 0], size: [10, 0.1, 10] },
    { id: 'railway_junction', kind: 'ribbon', mat: 'ray', width: 4, path: [[-40, 0, 0], [0, 0, 0], [40, 0, 8]] },
    { id: 'xiang_river', kind: 'ribbon', mat: 'nuoc', width: 12, path: [[30, 0, -50], [32, 0, 0], [30, 0, 50]] },
  ],
  light: { sky: '#8d969c', key: '#d9d4c8', fill: '#a8b4bd', sun: [-4, 8, 6], strength: 1.4 },
  cameras: [{ p: 0, eye: [0, 12, 30], target: [0, 0, 0], fov: 50 }], blocking: {}, ...extra,
});

test('nền nối nhầm vào khối bố cục cùng tên: Muse tự nối vào nativeStage.terrain', () => {
  const b = [...Drawing.check(brief, config, outline, [1]).values()][0];
  const errs = Drawing.verify({ nativeStage: stage(), drawingLinks: { city_ground: ['city_ground'], railway_junction: ['railway_junction'], xiang_river: ['xiang_river'] } }, b);
  assert.deepEqual(errs, []);
});

test('đường ray và sông không bị đòi mép đất, nhưng lối đất thật vẫn bị đòi', () => {
  const b = [...Drawing.check(brief, config, outline, [1]).values()][0];
  const st = stage();
  st.objects[1].mat = 'dat';   // đường ray thành lối đất (finish ground) mà thiếu edge → phải báo
  const errs = Drawing.verify({ nativeStage: st, drawingLinks: { city_ground: ['@terrain'], railway_junction: ['railway_junction'], xiang_river: ['xiang_river'] } }, b);
  assert.ok(errs.some(e => /railway_junction.*mép đường đất/.test(e)), errs.join(' | '));
  assert.ok(!errs.some(e => /xiang_river/.test(e)), errs.join(' | '));
});

test('cảnh không có nativeStage.terrain thật: báo rõ phải thêm terrain', () => {
  const b = [...Drawing.check(brief, config, outline, [1]).values()][0];
  const st = stage(); delete st.terrain;
  const errs = Drawing.verify({ nativeStage: st, drawingLinks: { city_ground: ['city_ground'], railway_junction: ['railway_junction'], xiang_river: ['xiang_river'] } }, b);
  assert.ok(errs.some(e => /nativeStage\.terrain/.test(e)), errs.join(' | '));
});

// Cả quy trình viết truyện (Muse giả): cảnh vẽ được nhưng lệch chi tiết ở mọi lượt → lượt cuối nhận, truyện không dừng.
const { createLifeWriter } = require('../src/life-write.cjs');
test('lượt cuối nhận cảnh vẽ được nhưng còn lệch chi tiết, không bắt người dùng bấm «Viết tiếp»', async () => {
  const cfg = plan.options({ topic: 'Ga Hành Dương', nativeStage: true, mode: 'story' });
  const outlineRaw = { title: 'The Station at Hengyang', hook: 'The rails still shone.', cast: [{ id: 'me', role: 'elder_man', note: 'a clerk' }, { id: 'yo', role: 'young_man', note: 'a soldier' }, { id: 'cl', role: 'woman', note: 'a nurse' }],
    scenes: Array.from({ length: 33 }, (_, i) => ({ n: i + 1, place: 'street', tod: 'day', title: 'Ga Hành Dương', summary: 'Nền thành phố, ga đường ray và sông Tương.' })) };
  const sentences = ['It was an ordinary morning at the station.', 'The rails ran across the old city like two thin lines.', 'Nobody on the platform spoke for a long moment.', 'Then the whistle sounded far away, and everyone looked up.', 'And I remember thinking that nothing would be the same.'];
  const st = stage({ blocking: { me: [{ p: 0, at: [0, 0, 6], pose: 'stand' }] } }); st.objects[1].mat = 'dat';   // lối ray thành vật liệu ground nhưng không có edge: vẫn vẽ được, nhưng lệch yêu cầu
  const scene = { n: 1, narration: 'Scene 1: ' + sentences.join(' '), cam: 'push', mood: 'warm', extras: 0, actors: [{ id: 'me', at: plan.PLACES.street.stands[0], beats: [{ s: 0, pose: 'stand', face: 'neutral' }] }], nativeStage: st,
    drawingLinks: { city_ground: ['@terrain'], railway_junction: ['railway_junction'], xiang_river: ['xiang_river'] } };
  let sceneAsks = 0;
  const progress = [];
  const writer = createLifeWriter({ delay: async () => {}, notify: () => {}, ask: async (_, q, marker) => {
    let body;
    if (q.includes('lập DÀN Ý')) body = outlineRaw;
    else if (q.includes('BƯỚC 1/2')) {
      const nums = JSON.parse(q.split('\n').find(l => l.startsWith('[{"n":'))).map(x => x.n);
      body = { briefs: nums.map(n => ({ ...brief.briefs[0], n })) };
    } else if (q.includes('CÁC CẢNH CẦN VIẾT BÂY GIỜ')) {
      sceneAsks++;
      const [a, b] = /CÁC CẢNH CẦN VIẾT BÂY GIỜ: (\d+)–(\d+)/.exec(q).slice(1).map(Number);
      body = { scenes: Array.from({ length: b - a + 1 }, (_, i) => ({ ...scene, n: a + i, narration: 'Scene ' + (a + i) + ': ' + sentences.join(' ') })) };
    }
    else throw Error('yêu cầu lạ');
    return '```json\n' + JSON.stringify(body) + '\n```\nMSDONE' + marker;
  } });
  const out = await writer.write({ options: cfg, onDraft: d => progress.push(d) });
  assert.ok(sceneAsks >= 3, 'phải hỏi đủ 3 lượt rồi mới nhận');
  assert.equal(out.script.scenes.length, 33);
  assert.ok(progress.length > 0);
});
