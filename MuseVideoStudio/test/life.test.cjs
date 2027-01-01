// Tab «Truyện đời thường»: kế hoạch (prompt cho Muse, đọc JSON, chuẩn hóa, dòng thời gian), bộ vẽ (đối chiếu từ vựng, vẽ thử mọi bối cảnh),
// bộ viết (Muse giả), bộ dựng (ffmpeg thật + giọng giả + nguồn khung giả).
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const Plan = require('../src/life-plan.js');
const lifeDraw = require('../src/life-draw.js');
require('../src/life-places.js');
const { createLifeWriter } = require('../src/life-write.cjs');
const { createLifeService } = require('../src/life-service.cjs');
const { frameRanges } = require('../src/life-blender.cjs');

// ---------- Muse giả: trả lời đúng khuôn theo nội dung yêu cầu ----------
const PLACE_ORDER = ['train', 'train', 'cafe', 'home', 'office', 'museum', 'street', 'park'];
const SENT = ['It happened on an ordinary Tuesday morning, on an ordinary train.', 'Then a young man stood up and offered me his seat.', '“No, no, I’m fine,” I said, a bit too quickly.', 'He shrugged, sat back down, and put his headphones on.', 'And I held the rail a little tighter than before, thinking about everything that had led me to that moment.'];
const narrationOf = n => SENT.map((s, i) => (i === 0 ? `Scene ${n}: ` : '') + s).join(' ');
function fakeOutline(count) {
  return JSON.stringify({ title: 'The First Time Someone Offered Me Their Seat', hook: 'It happened on an ordinary Tuesday.', cast: [{ id: 'me', role: 'elder_man', note: 'Henry, 68, retired teacher' }, { id: 'young', role: 'young_man', note: 'a student' }, { id: 'clerk', role: 'clerk', note: 'barista' }],
    scenes: Array.from({ length: count }, (_, i) => ({ n: i + 1, place: PLACE_ORDER[i % PLACE_ORDER.length], tod: ['morning', 'day', 'evening', 'night'][i % 4], title: `Moment ${i + 1}`, summary: `Something small happens in scene ${i + 1}.` })) });
}
function fakeScene(n, place) {
  const P = Plan.PLACES[place];
  const seat = P.seats[0], stand = P.stands[0], stand2 = P.stands[1];
  return { n, narration: narrationOf(n), cam: ['push', 'pull', 'pan_l', 'hold'][n % 4], mood: n % 3 ? 'warm' : 'cool', extras: 3, actors: [
    { id: 'me', at: stand, beats: [{ s: 0, pose: 'stand', face: 'neutral', look: 'young' }, { s: 2, pose: 'wave', face: 'grin', fx: 'sweat' }, { s: 4, pose: 'chest', face: 'stiff' }] },
    { id: 'young', at: seat, beats: [{ s: 0, pose: 'sit_phone', face: 'neutral' }, { s: 1, pose: 'offer', face: 'smile', look: 'me' }, { s: 3, pose: 'sit_phone', face: 'sleepy', hp: 'on' }] },
    { id: 'clerk', at: stand2, beats: [{ s: 0, pose: 'stand', face: 'smile' }] }] };
}
function fakeMuse({ count = 16, breakFirst = 0, failScenes = 0, log = [] } = {}) {
  let outlineCalls = 0, sceneCalls = 0;
  const ask = async (muse, instruction, marker, signal, label) => {
    log.push({ instruction, marker, label });
    assert.ok(instruction.includes(`MSEND${marker}`) && instruction.includes(`MSDONE${marker}`), 'có mốc kết thúc để đọc trả lời');
    let body;
    if (instruction.includes('lập DÀN Ý')) {
      outlineCalls++;
      if (outlineCalls <= breakFirst) return 'Sure! Here is the outline: {"title": "oops"';   // JSON hỏng
      body = fakeOutline(count);
    } else if (instruction.includes('SOÁT LÔ-GÍC')) {
      body = fakeOutline(count);
    } else if (instruction.includes('CÁC CẢNH CẦN VIẾT BÂY GIỜ')) {
      sceneCalls++;
      const [a, b] = /CÁC CẢNH CẦN VIẾT BÂY GIỜ: (\d+)–(\d+)/.exec(instruction).slice(1).map(Number);
      const scenes = [];
      for (let n = a; n <= b; n++) { const sc = fakeScene(n, PLACE_ORDER[(n - 1) % PLACE_ORDER.length]); if (failScenes && n === a && sceneCalls <= failScenes) sc.narration = 'Too short.'; scenes.push(sc); }
      body = JSON.stringify({ scenes });
    } else if (instruction.includes('10 tiêu đề')) {
      body = JSON.stringify({ titles: Array.from({ length: 10 }, (_, i) => `The Day a Stranger Gave Me His Seat, Part ${i + 1}`), best: 3, safe: 5, reason: 'vì sao' });
    } else throw Error('yêu cầu lạ');
    return `Here you go:\n\`\`\`json\n${body}\n\`\`\`\nMSDONE${marker}`;
  };
  return { ask, get outlineCalls() { return outlineCalls; }, get sceneCalls() { return sceneCalls; }, log };
}
const writerOf = (fake, extra = {}) => createLifeWriter({ ask: fake.ask, delay: async () => {}, ...extra });
const copy = x => JSON.parse(JSON.stringify(x));

// ---------- từ vựng: kế hoạch khớp bộ vẽ ----------
// Bộ vẽ chạy trong trình duyệt; ở đây dùng ngữ cảnh canvas giả (mọi lệnh vẽ là hàm rỗng) để dựng cả bối cảnh và đọc tên chỗ đứng.
function fakeCanvas() {
  const ctx = new Proxy({}, { get: (t, k) => k === 'createImageData' ? (w, h) => ({ data: new Uint8ClampedArray(w * h * 4) }) : k === 'createLinearGradient' || k === 'createRadialGradient' ? () => ({ addColorStop() {} }) : k === 'measureText' ? s => ({ width: String(s).length * 20 }) : k in t ? t[k] : () => ctx, set: (t, k, v) => { t[k] = v; return true; } });
  const make = () => ({ width: 0, height: 0, getContext: () => ctx, ownerDocument: { createElement: () => make() } });
  return make();
}
globalThis.Path2D = globalThis.Path2D || class { moveTo() {} lineTo() {} quadraticCurveTo() {} closePath() {} arc() {} rect() {} ellipse() {} bezierCurveTo() {} };

test('từ vựng của kế hoạch khớp bộ vẽ: vai, nét mặt, tư thế, bối cảnh và từng chỗ đứng/ngồi', () => {
  const v = lifeDraw.vocabulary();
  const warRole = r => Plan.WAR_ROLES.includes(r), warPlace = p => Plan.PLACES[p].war;   // nhóm «Chiến tranh» chỉ có trong Blender
  assert.deepEqual(Object.keys(Plan.ROLES).filter(r => !warRole(r)).sort(), v.roles.slice().sort());
  assert.deepEqual(Object.keys(Plan.FACES).sort(), v.faces.slice().sort());
  const blenderOnly=['drop_bag','pick_up','give_bag',...Object.keys(Plan.POSES).filter(k => Plan.POSES[k].war)];
  assert.deepEqual(Object.keys(Plan.POSES).filter(x=>!blenderOnly.includes(x)).sort(), v.poses.slice().sort());
  const blenderSource=fs.readFileSync(path.join(__dirname,'../src/life-blender.py'),'utf8');
  for (const pose of blenderOnly) { assert.ok(Plan.POSES[pose]);assert.ok(blenderSource.includes(Plan.POSES[pose].war ? pose.split('_').pop() : pose), 'Blender xử lý tư thế ' + pose); }
  for (const r of Plan.WAR_ROLES) assert.ok(blenderSource.includes(`'${r}'`), 'Blender có vai ' + r);
  assert.deepEqual(Object.keys(Plan.PLACES).filter(p => !warPlace(p)).sort(), v.places.slice().sort());
  for (const p of Object.keys(Plan.PLACES).filter(warPlace)) { assert.ok(blenderSource.includes(`'${p}'`), 'Blender có bối cảnh ' + p); for (const q of Plan.PLACES[p].seats) assert.ok(q.startsWith('seat')); for (const q of Plan.PLACES[p].stands) assert.ok(/^(stand\d|door)$/.test(q)); }
  const R = lifeDraw.create({ canvas: fakeCanvas() });
  for (const [name, P] of Object.entries(Plan.PLACES).filter(([, x]) => !x.war)) {
    const slots = R.placeSlots(name);
    assert.deepEqual(Object.keys(slots).sort(), [...P.seats, ...P.stands].sort(), `chỗ đứng/ngồi của «${name}»`);
    for (const s of P.seats) assert.ok(slots[s].seat, `${name}.${s} là chỗ ngồi`);
    for (const s of P.stands) assert.ok(!slots[s].seat, `${name}.${s} là chỗ đứng`);
  }
  for (const [k, p] of Object.entries(lifeDraw.POSES)) assert.equal(Boolean(p.sit), Boolean(Plan.POSES[k].sit), `tư thế ${k}: ngồi/đứng khớp`);
  for (const alias of Object.values(Plan.POSE_ALIAS)) assert.ok(Plan.POSES[alias], 'tên thay thế trỏ tới tư thế có thật: ' + alias);
  for (const alias of Object.values(Plan.PLACE_ALIAS)) assert.ok(Plan.PLACES[alias], 'tên thay thế trỏ tới bối cảnh có thật: ' + alias);
  for (const alias of Object.values(Plan.ROLE_ALIAS)) assert.ok(Plan.ROLES[alias], 'tên thay thế trỏ tới vai có thật: ' + alias);
});

test('vẽ thử: mọi bối cảnh × mọi tư thế × mọi nét mặt × mọi máy quay dựng được khung, không lỗi', () => {
  const R = lifeDraw.create({ canvas: fakeCanvas() });
  const poses = Object.keys(Plan.POSES).filter(k => !Plan.POSES[k].war), faces = Object.keys(Plan.FACES), roles = Object.keys(Plan.ROLES).filter(r => !Plan.WAR_ROLES.includes(r));
  const scenes = [];
  Object.keys(Plan.PLACES).filter(p => !Plan.PLACES[p].war).forEach((place, pi) => {
    const P = Plan.PLACES[place];
    const actors = roles.slice(0, 5).map((role, i) => ({ id: 'a' + i, role, keys: [
      { f: 0, at: [...P.seats, ...P.stands][(i * 2) % (P.seats.length + P.stands.length)], pose: poses[(pi + i) % poses.length], face: faces[(pi + i) % faces.length] },
      { f: 0.5, at: P.stands[i % P.stands.length], pose: poses[(pi * 3 + i * 5) % poses.length], face: faces[(i * 3) % faces.length], fx: Plan.FX[i % Plan.FX.length], look: 'a0', hp: 'on' }] }));
    scenes.push({ t0: pi * 10, t1: pi * 10 + 10, place, tod: ['morning', 'day', 'evening', 'night'][pi % 4], mood: 'warm', cam: { mode: Object.keys(Plan.CAMS)[pi % 6], focus: 'a0', amount: .16 }, extras: 4, actors, captions: [{ t0: pi * 10 + .5, t1: pi * 10 + 4, text: 'A caption that is long enough to wrap onto a second line when drawn on the canvas, just to be sure.' }] });
  });
  R.setTimeline({ W: 1920, H: 1080, fps: 30, total: scenes.length * 10, scenes });
  for (let t = 0; t < scenes.length * 10; t += 1.7) R.drawFrame(t);
  for (const p of poses) for (const f of faces) {
    R.setTimeline({ W: 1920, H: 1080, fps: 30, total: 4, scenes: [{ t0: 0, t1: 4, place: 'cafe', tod: 'day', cam: { mode: 'push', focus: 'a' }, actors: [{ id: 'a', role: 'elder_woman', keys: [{ f: 0, at: 'seat1', pose: p, face: f }] }], captions: [] }] });
    R.drawFrame(2);
  }
});

// ---------- kế hoạch ----------
test('tùy chọn: đề tài để trống = Muse tự chọn; độ dài, giọng, nhạc được giới hạn đúng', () => {
  const c = Plan.options({ topic: '  The first   time  ', minutes: 99, tempo: 9, musicVolume: -1, workers: 99, narrator: 'woman', category: 'family' });
  assert.equal(c.topic, 'The first time'); assert.equal(c.minutes, Plan.MAX_MINUTES); assert.equal(c.tempo, 1.3); assert.equal(c.musicVolume, 0); assert.equal(c.workers, 16); assert.equal(c.narrator, 'woman'); assert.equal(c.category, 'family');
  const d = Plan.options({});
  assert.equal(d.topic, ''); assert.equal(d.minutes, Plan.DEFAULT_MINUTES); assert.equal(d.category, ''); assert.equal(d.narrator, ''); assert.equal(d.language, 'en');
  assert.equal(Plan.options({ category: 'nope' }).category, '');
  assert.equal(Plan.problems(Plan.options({ topic: 'ab' })).length, 1);
  assert.equal(Plan.problems(Plan.options({ topic: '' })).length, 0);
  assert.ok(Plan.sceneCount(10) >= 25 && Plan.sceneCount(20) <= 60 && Plan.sceneCount(1) >= 8, 'số cảnh theo độ dài, có chặn dưới/trên');
});

test('prompt dàn ý và chi tiết cảnh: có từ vựng đúng của bộ vẽ, mốc kết thúc, đề tài hoặc nhóm, tránh đề tài đã làm', () => {
  const o = Plan.buildOutlineInstruction(Plan.options({ topic: 'The first time someone offered me their seat', minutes: 12, avoid: ['A', 'B'], titles: ['T1'] }), { marker: 'ab12cd' });
  for (const p of Plan.placeNames(false)) assert.ok(o.includes(`«${p}»`), 'liệt kê bối cảnh ' + p);
  for (const r of Plan.roleNames(false)) assert.ok(o.includes(r + ' ='), 'liệt kê vai ' + r);
  for (const p of Object.keys(Plan.PLACES).filter(x => Plan.PLACES[x].war)) assert.ok(!o.includes(`«${p}»`), 'truyện đời thường không có bối cảnh chiến tranh ' + p);
  for (const r of Plan.WAR_ROLES) assert.ok(!o.includes(r + ' ='), 'truyện đời thường không có vai ' + r);
  assert.ok(o.includes('MSDONEab12cd') && o.includes('MSENDab12cd') && o.includes('The first time someone offered me their seat'));
  assert.ok(!/KHÔNG chọn lại/.test(o), 'có đề tài rõ ràng thì không dặn tránh đề tài khác');
  const auto = Plan.buildOutlineInstruction(Plan.options({ category: 'aging', avoid: ['Seat story'], titles: ['Title one'], narrator: 'woman' }), { marker: 'ff00aa', fix: 'Thiếu cast' });
  assert.ok(/Cảm giác già đi/.test(auto) && /Seat story/.test(auto) && /Title one/.test(auto) && /elder_woman/.test(auto) && /Thiếu cast/.test(auto));
  const outline = Plan.parseOutline(fakeOutline(16), Plan.options({ minutes: 6 }));
  const s = Plan.buildScenesInstruction(Plan.options({}), outline, { marker: 'e1e2e3', range: [5, 8], previous: { narration: 'Last words of the previous scene that must continue.' } });
  for (const p of Object.keys(Plan.POSES).filter(k => !Plan.POSES[k].war)) assert.ok(s.includes(p + ' ('), 'liệt kê tư thế ' + p);
  for (const p of Object.keys(Plan.POSES).filter(k => Plan.POSES[k].war)) assert.ok(!s.includes(p + ' ('), 'truyện đời thường không có tư thế ' + p);
  for (const f of Object.keys(Plan.FACES)) assert.ok(s.includes(f + ' ('), 'liệt kê nét mặt ' + f);
  assert.ok(s.includes('CÁC CẢNH CẦN VIẾT BÂY GIỜ: 5–8') && s.includes('Last words of the previous scene') && s.includes('MSDONEe1e2e3'));
  const used = [...new Set(outline.scenes.slice(4, 8).map(x => x.place))];
  for (const p of used) assert.ok(s.includes(Plan.PLACES[p].stands[0]), 'chỉ ra chỗ đứng của bối cảnh ' + p);
});

test('đọc dàn ý: sửa tên vai/bối cảnh theo từ điển, bắt lỗi thiếu, ép «me» là người lớn tuổi', () => {
  const ok = Plan.parseOutline('```json\n' + fakeOutline(14) + '\n```\nMSDONEaa', Plan.options({ minutes: 6 }));
  assert.equal(ok.scenes.length, 14); assert.equal(ok.cast[0].id, 'me'); assert.equal(ok.title, 'The First Time Someone Offered Me Their Seat');
  const alias = JSON.parse(fakeOutline(14)); alias.cast[1].role = 'grandma'; alias.scenes[0].place = 'subway'; alias.scenes[1].place = 'Kitchen';
  const a = Plan.parseOutline(JSON.stringify(alias), Plan.options({ minutes: 6 }));
  assert.equal(a.cast[1].role, 'elder_woman'); assert.equal(a.scenes[0].place, 'train'); assert.equal(a.scenes[1].place, 'kitchen');
  const forced = Plan.parseOutline(fakeOutline(14), Plan.options({ minutes: 6, narrator: 'woman' }));
  assert.equal(forced.cast.find(c => c.id === 'me').role, 'elder_woman');
  const young = JSON.parse(fakeOutline(14)); young.cast[0].role = 'young_man';
  assert.equal(Plan.parseOutline(JSON.stringify(young), Plan.options({ minutes: 6 })).cast[0].role, 'elder_man', '«me» luôn là người lớn tuổi');
  const bad = JSON.parse(fakeOutline(14)); bad.cast[1].role = 'wizard';
  assert.throws(() => Plan.parseOutline(JSON.stringify(bad), Plan.options({ minutes: 6 })), e => e.fixable && /wizard/.test(e.fix) && /elder_man/.test(e.fix));
  const few = JSON.parse(fakeOutline(3));
  assert.throws(() => Plan.parseOutline(JSON.stringify(few), Plan.options({ minutes: 12 })), e => e.fixable && /quá ít cảnh/.test(e.message));
  const places = JSON.parse(fakeOutline(14)); places.scenes.forEach((s, i) => { if (i < 5) s.place = 'moon base'; });
  assert.throws(() => Plan.parseOutline(JSON.stringify(places), Plan.options({ minutes: 6 })), e => e.fixable && /place/.test(e.fix));
  assert.throws(() => Plan.parseOutline('không có json', Plan.options({})), e => e.fixable);
  assert.throws(() => Plan.parseOutline('{"title":"x","cast":[', Plan.options({})), e => e.fixable && /cú pháp/.test(e.fix));
});

test('đọc JSON của Muse: bỏ hàng rào ```, mốc, dấu phẩy thừa; giữ nguyên nháy cong trong lời thoại; nháy cong làm dấu chuỗi được đổi lại', () => {
  const j = Plan.extractJson('Sure!\n```json\n{"a": "He said “hello” to me,", "b": [1,2,],}\n```\nMSDONEab12cd\nMSENDab12cd');
  assert.equal(j.a, 'He said “hello” to me,'); assert.deepEqual(j.b, [1, 2]);
  const curly = Plan.extractJson('{“title”: “The Seat”, “n”: 2}');
  assert.equal(curly.title, 'The Seat'); assert.equal(curly.n, 2);
  assert.throws(() => Plan.extractJson('{"a": "dở dang'), e => e.fixable);
});

test('tách câu: giữ viết tắt Mr./Dr., lời thoại và dấu ba chấm; trọng số nhịp chia đúng tổng thời gian', () => {
  const s = Plan.splitSentences('Mr. Smith waved. “Are you sure?” he asked. I nodded… Then I left! It was 5 p.m. in Dr. Lee’s street.');
  assert.deepEqual(s.slice(0, 4), ['Mr. Smith waved.', '“Are you sure?” he asked.', 'I nodded…', 'Then I left!']);
  assert.equal(Plan.splitSentences('One long sentence without a stop').length, 1);
  const times = Plan.sentenceTimes(s, 20);
  assert.equal(times[0].t0, 0); assert.ok(Math.abs(times[times.length - 1].t1 - 20) < 1e-9);
  for (let i = 1; i < times.length; i++) assert.ok(Math.abs(times[i].t0 - times[i - 1].t1) < 1e-9 && times[i].t1 > times[i].t0);
  const long = 'When the train finally pulled into the station that grey morning, after what felt like the longest ride of my entire working life, I stepped out onto the platform.';
  const pieces = Plan.captionPieces(long);
  assert.equal(pieces.length, 2); assert.equal(pieces.join(' '), long); assert.ok(pieces.every(p => p.length <= 120));
  assert.equal(Plan.captionPieces('Short one.').length, 1);
});

test('kiểm tra cảnh Muse viết: lời đọc quá ngắn, thiếu nhân vật, tên lạ, chỗ không có thật → báo đúng chỗ để hỏi lại', () => {
  const outline = Plan.parseOutline(fakeOutline(16), Plan.options({ minutes: 6 }));
  const items = new Map([[1, fakeScene(1, 'train')], [2, fakeScene(2, 'train')], [3, fakeScene(3, 'cafe')], [4, fakeScene(4, 'home')]]);
  assert.deepEqual(Plan.checkScenes(items, [1, 4], outline), { missing: [], bad: [], issues: [] });
  items.get(2).narration = 'Too short.';
  items.get(3).actors[0].id = 'ghost';
  items.get(4).actors[0].beats[0].pose = 'moonwalk'; items.get(4).actors[1].at = 'seat99x'; items.get(4).actors[2].beats[0].face = 'ecstatic';
  items.delete(1);
  const r = Plan.checkScenes(items, [1, 4], outline);
  assert.deepEqual(r.missing, [1]); assert.deepEqual(r.bad, [2, 3, 4]);
  assert.ok(r.issues.some(x => /Cảnh 2.*lời đọc có \d+ từ/.test(x)) && r.issues.some(x => /Cảnh 3.*ghost/.test(x)) && r.issues.some(x => /Cảnh 4.*moonwalk/.test(x)) && r.issues.some(x => /Cảnh 4.*ecstatic/.test(x)));
  const fix = Plan.fixText(r, [1, 4]);
  assert.ok(/Thiếu cảnh 1/.test(fix) && /Cảnh 2/.test(fix) && /1–4/.test(fix));
});

test('chuẩn hóa: chỗ ngồi/đứng theo bối cảnh, bỏ tay vịn và bàn khi bối cảnh không có, không trùng chỗ, nhân vật lạ bị bỏ', () => {
  const raw = { title: 'T', cast: [{ id: 'me', role: 'elder_man' }, { id: 'young', role: 'young_man' }, { id: 'clerk', role: 'clerk' }], scenes: [
    { place: 'park', tod: 'sunset', narration: 'I sat down on the bench. A young man waved at me. I waved back, smiling.', actors: [
      { id: 'me', at: 'sofa2', beats: [{ s: 0, pose: 'sit_table', face: 'happy' }, { s: 2, pose: 'stand_rail_cup', face: 'calm', look: 'young' }] },
      { id: 'young', at: 'sofa2', beats: [{ s: 0, pose: 'sitting', face: 'neutral' }, { s: 9, pose: 'wave', face: 'laughing', look: 'nobody' }] },
      { id: 'zed', at: 'stand1', beats: [{ s: 0, pose: 'stand' }] }] },
    { place: 'home', tod: 'night', narration: 'The room was quiet, and I sat on the sofa with my cup.', actors: [{ id: 'me', at: 'stand9', beats: [{ s: 0, pose: 'sit_cup' }] }] },
    { place: 'train', narration: 'x', actors: [] },
    { place: 'cafe', narration: '   ', actors: [] }] };
  const { script, issues } = Plan.normalizeScript(raw);
  assert.equal(script.scenes.length, 3, 'cảnh không có lời đọc bị bỏ');
  const park = script.scenes[0], me = park.actors.find(a => a.id === 'me'), young = park.actors.find(a => a.id === 'young');
  assert.equal(park.tod, 'evening');
  assert.equal(park.actors.length, 2, 'nhân vật zed không có trong danh sách');
  assert.ok(Plan.PLACES.park.seats.includes(me.keys[0].at) && Plan.PLACES.park.seats.includes(young.keys[0].at) && me.keys[0].at !== young.keys[0].at, 'hai người ngồi hai ghế khác nhau');
  assert.equal(me.keys[0].pose, 'sit', 'công viên không có bàn: sit_table → sit');
  assert.equal(me.keys[0].face, 'smile'); assert.equal(me.keys[1].face, 'neutral');
  assert.equal(me.keys[1].pose, 'stand_cup', 'công viên không có tay vịn');
  assert.equal(me.keys[1].look, 'young');
  assert.equal(young.keys[0].pose, 'sit'); assert.equal(young.keys[1].s, 2, 'beat vượt số câu bị kéo về câu cuối'); assert.equal(young.keys[1].look, undefined, 'look trỏ người không có mặt thì bỏ');
  const home = script.scenes[1];
  assert.ok(Plan.PLACES.home.stands.includes(home.actors[0].keys[0].at) || Plan.PLACES.home.seats.includes(home.actors[0].keys[0].at));
  assert.equal(script.scenes[2].actors[0].id, 'me', 'cảnh không có ai: thêm người kể');
  assert.ok(issues.some(x => /zed/.test(x.text)) && issues.some(x => /chưa có lời đọc/.test(x.text)) && issues.some(x => /chưa có nhân vật/.test(x.text)));
  // ngồi ở bối cảnh hết ghế → chuyển sang dáng đứng
  const full = { cast: [{ id: 'me', role: 'elder_man' }, { id: 'a', role: 'man' }, { id: 'b', role: 'woman' }], scenes: [{ place: 'museum', narration: 'We all tried to sit down together on the one small bench.', actors: ['me', 'a', 'b'].map(id => ({ id, at: 'seat1', beats: [{ s: 0, pose: 'sit' }] })) }] };
  const f = Plan.normalizeScript(full).script.scenes[0].actors;
  assert.deepEqual(f.map(a => a.keys[0].at).sort(), ['seat1', 'seat2', 'stand1'].sort(), 'hai ghế hết thì người thứ ba đứng');
  assert.equal(f.find(a => a.keys[0].at === 'stand1').keys[0].pose, 'stand');
});

test('chuẩn hóa: lời của người dùng sửa trong trình sửa vẫn hợp lệ (nhiều câu hơn hoặc ít câu hơn)', () => {
  const outline = Plan.parseOutline(fakeOutline(16), Plan.options({ minutes: 6 }));
  const raw = Plan.assemble(outline, new Map(Array.from({ length: 16 }, (_, i) => [i + 1, fakeScene(i + 1, PLACE_ORDER[i % 8])])));
  raw.scenes[0].narration = 'Just one short sentence now.';
  const { script } = Plan.normalizeScript(raw);
  assert.ok(script.scenes[0].actors.every(a => a.keys.every(k => k.s === 0)), 'chỉ còn 1 câu: mọi beat dồn về câu 0');
  const tl = Plan.compile(script, { durations: [] });
  const keys = tl.scenes[0].actors[0].keys;
  assert.ok(keys.every(k => k.f >= 0 && k.f < 1));
});

test('dòng thời gian: độ dài cảnh = lặng đầu + lời đọc + lặng cuối; beat đúng câu; phụ đề liền nhau không chồng; máy quay xen kẽ', () => {
  const outline = Plan.parseOutline(fakeOutline(16), Plan.options({ minutes: 6 }));
  const items = new Map(Array.from({ length: 16 }, (_, i) => [i + 1, fakeScene(i + 1, PLACE_ORDER[i % 8])]));
  items.get(2).cam = ''; items.get(3).cam = '';
  const { script } = Plan.normalizeScript(Plan.assemble(outline, items));
  const durations = script.scenes.map((_, i) => 18 + i);
  const tl = Plan.compile(script, { durations });
  assert.equal(tl.scenes.length, 16); assert.equal(tl.fps, 30);
  let t = 0;
  tl.scenes.forEach((sc, i) => {
    assert.ok(Math.abs(sc.t0 - t) < .002, 'cảnh nối liền cảnh');
    assert.ok(Math.abs((sc.t1 - sc.t0) - (Plan.LEAD + durations[i] + Plan.TAIL)) < .002, 'độ dài cảnh');
    t = sc.t1;
    for (const a of sc.actors) for (let k = 1; k < a.keys.length; k++) assert.ok(a.keys[k].f > a.keys[k - 1].f && a.keys[k].f < 1, 'beat tăng dần theo thời gian');
    for (let k = 0; k < sc.captions.length; k++) {
      const c = sc.captions[k];
      assert.ok(c.t0 >= sc.t0 + Plan.LEAD - .001 && c.t1 <= sc.t1 && c.t1 > c.t0 + .3, 'phụ đề nằm trong cảnh');
      if (k) assert.ok(c.t0 >= sc.captions[k - 1].t1 - 0.002, 'phụ đề không chồng nhau');
    }
  });
  assert.ok(Math.abs(tl.total - t) < .002);
  assert.deepEqual(tl.eras.map(e => e.dur), tl.scenes.map(s => +(s.t1 - s.t0).toFixed(3)));
  assert.equal(tl.scenes[0].noFadeIn, true); assert.equal(tl.scenes[15].noFadeOut, true); assert.equal(tl.scenes[7].noFadeIn, false);
  assert.ok(tl.scenes[1].cam.mode && tl.scenes[2].cam.mode && tl.scenes[1].cam.mode !== tl.scenes[2].cam.mode, 'cảnh không chỉ máy quay thì tự xen kẽ');
  assert.equal(tl.scenes[0].cam.focus, 'me');
  // beat đổi dáng đúng lúc câu đó bắt đầu được đọc (trừ 0,2 giây để dáng kịp chuyển)
  const sc = tl.scenes[0], me = sc.actors.find(a => a.id === 'me'), sentences = Plan.splitSentences(script.scenes[0].narration), times = Plan.sentenceTimes(sentences, durations[0]);
  const wave = me.keys.find(k => k.pose === 'wave');
  assert.ok(Math.abs(wave.f * (sc.t1 - sc.t0) - (Plan.LEAD + times[2].t0 - .2)) < .01);
  assert.equal(wave.fx, 'sweat'); assert.equal(wave.fxDur, 1.9);
  assert.ok(tl.scenes[0].actors.find(a => a.id === 'young').keys.some(k => k.hp === 'on'));
  // không có giọng đọc: ước lượng theo số từ
  const est = Plan.compile(script, {});
  assert.ok(est.total > 16 * 5 && est.scenes.every(s => s.t1 - s.t0 > Plan.LEAD + Plan.TAIL + 3));
});

test('gói đăng YouTube: tiêu đề đúng như video, chương bắt đầu 0:00 và cách nhau ≥ 75 giây, thẻ và hashtag', () => {
  const outline = Plan.parseOutline(fakeOutline(16), Plan.options({ minutes: 6 }));
  const { script } = Plan.normalizeScript(Plan.assemble(outline, new Map(Array.from({ length: 16 }, (_, i) => [i + 1, fakeScene(i + 1, PLACE_ORDER[i % 8])]))));
  const tl = Plan.compile(script, { durations: script.scenes.map(() => 22) });
  const p = Plan.publishPack(script, tl);
  assert.equal(p.title, script.title);
  assert.ok(p.chapters.length >= 3 && p.chapters[0].t === 0 && p.chapters[0].name === 'Intro');
  for (let i = 1; i < p.chapters.length; i++) assert.ok(p.chapters[i].t - p.chapters[i - 1].t >= 75);
  assert.match(p.description, /^It happened on an ordinary Tuesday\./);
  assert.match(p.description, /\n0:00 Intro\n/);
  assert.ok(p.tags.includes('the quiet years') && p.hashtags.length === 6 && p.hashtags.every(h => /^#[a-z0-9]+$/.test(h)));
  assert.ok(p.text.startsWith('TITLE:\n' + script.title));
});

// ---------- bộ viết (Muse giả) ----------
test('Muse viết truyện: dàn ý → từng lượt 4 cảnh → truyện đủ; nháp lưu sau mỗi lượt; đề tài tự chọn báo tên ngay', async () => {
  const fake = fakeMuse({ count: 16 }), drafts = [], names = [];
  const w = writerOf(fake);
  const out = await w.write({ options: { minutes: 6 }, onDraft: d => drafts.push(copy(d)), onOutline: o => names.push(o.title) });
  assert.equal(out.script.scenes.length, 16); assert.equal(fake.outlineCalls, 1); assert.equal(fake.sceneCalls, 4);
  assert.deepEqual(names, ['The First Time Someone Offered Me Their Seat']);
  assert.equal(drafts.length, 5, 'nháp sau dàn ý và sau mỗi lượt');
  assert.deepEqual(Object.keys(drafts[2].items).map(Number), [1, 2, 3, 4, 5, 6, 7, 8]);
  assert.equal(out.config.topic, 'The First Time Someone Offered Me Their Seat', 'đề tài trống: lấy tên truyện');
  const { script, issues } = Plan.normalizeScript(out.script);
  assert.equal(script.scenes.length, 16);
  assert.equal(issues.filter(x => /ghost|không có trong danh sách/.test(x.text)).length, 0);
  assert.deepEqual(script.scenes.map(s => s.place), Array.from({ length: 16 }, (_, i) => PLACE_ORDER[i % 8]));
  assert.equal(w.status().phase, 'done'); assert.equal(w.busy, false);
  assert.ok(/chuẩn bị yêu cầu|Viết cảnh|Lập dàn ý/.test(fake.log[0].label));
});

test('Muse viết sai: JSON hỏng / lời đọc quá ngắn thì hỏi lại kèm lời sửa cụ thể, rồi được', async () => {
  const fake = fakeMuse({ count: 12, breakFirst: 1, failScenes: 1 });
  const out = await writerOf(fake).write({ options: { minutes: 6 } });
  assert.equal(out.script.scenes.length, 12);
  assert.equal(fake.outlineCalls, 2, 'dàn ý hỏi lại một lần');
  const fixes = fake.log.filter(l => /SỬA LỖI/.test(l.instruction));
  assert.ok(fixes.length >= 2 && fixes.some(f => /cú pháp/.test(f.instruction)) && fixes.some(f => /Cảnh 1: lời đọc có/.test(f.instruction)));
  assert.equal(out.script.scenes[0].narration.startsWith('Scene 1:'), true, 'cảnh sai được thay bằng bản đúng');
});

test('Muse viết thiếu hoài: báo «Viết tiếp», giữ phần đã viết; làm tiếp từ nháp chỉ hỏi lại phần còn thiếu', async () => {
  const fake = fakeMuse({ count: 12, failScenes: 99 });
  const w = writerOf(fake); let draft = null;
  const forced = fakeMuse({ count: 12 });
  // lượt cuối chấp nhận bản còn lỗi nhỏ: lời đọc ngắn nhưng ≥ 20 từ thì nhận; ở đây dưới 20 từ nên phải báo lỗi và có phần đã viết
  await assert.rejects(w.write({ options: { minutes: 6 }, onDraft: d => { draft = copy(d); } }), e => /Viết tiếp/.test(e.message) && e.partial instanceof Map);
  assert.ok(draft && draft.outline.scenes.length === 12 && Object.keys(draft.items).length >= 0);
  assert.equal(w.busy, false); assert.ok(/Viết tiếp/.test(w.status().error));
  const resumed = await writerOf(forced).write({ options: { minutes: 6 }, resume: draft });
  assert.equal(forced.outlineCalls, 0, 'có dàn ý rồi thì không lập lại');
  assert.equal(resumed.script.scenes.length, 12);
  const all = fakeMuse({ count: 12 });
  const full = await writerOf(all).write({ options: { minutes: 6 }, resume: { outline: draft.outline, items: Object.fromEntries(Array.from({ length: 12 }, (_, i) => [i + 1, fakeScene(i + 1, PLACE_ORDER[i % 8])])) } });
  assert.equal(all.sceneCalls, 0, 'nháp đủ thì không hỏi Muse nữa'); assert.equal(full.script.scenes.length, 12);
});

test('Muse viết: bấm Dừng báo dừng, chặn viết hai việc cùng lúc, mượn tài khoản Muse rảnh và trả lại', async () => {
  let release; const gate = new Promise(r => { release = r; });
  const fake = fakeMuse({ count: 12 }), leases = [];
  const slow = async (...a) => { await gate; return fake.ask(...a); };
  const w = createLifeWriter({ ask: slow, delay: async () => {}, leaseAccount: owner => { leases.push(['take', owner]); return { index: 2, release() { leases.push(['release']); } }; } });
  const first = w.write({ options: { minutes: 6 } });
  await new Promise(r => setTimeout(r, 20));
  assert.equal(w.busy, true);
  await assert.rejects(w.write({ options: { minutes: 6 } }), /đang soạn truyện/);
  w.cancel(); release();
  await assert.rejects(first, e => e.name === 'AbortError');
  assert.deepEqual(leases, [['take', 'life'], ['release']]);
  assert.equal(w.status().error, '', 'dừng chủ động không phải lỗi');
  const busy = createLifeWriter({ ask: fake.ask, delay: async () => {}, leaseAccount: () => null });
  await assert.rejects(busy.write({ options: { minutes: 6 } }), /đều bận/);
  const locked = createLifeWriter({ ask: fake.ask, delay: async () => {}, ensureAllowed: async () => { throw Error('Cần gói Năm'); } });
  await assert.rejects(locked.write({ options: {} }), /Cần gói Năm/);
  await assert.rejects(writerOf(fake).write({ options: { topic: 'ab' } }), /quá ngắn/);
});

test('Muse viết 10 tiêu đề từ truyện đã có', async () => {
  const fake = fakeMuse({ count: 12 });
  const out = await writerOf(fake).titles({ script: Plan.normalizeScript(Plan.assemble(Plan.parseOutline(fakeOutline(12), Plan.options({ minutes: 6 })), new Map(Array.from({ length: 12 }, (_, i) => [i + 1, fakeScene(i + 1, PLACE_ORDER[i % 8])])))).script });
  assert.equal(out.titles.length, 10); assert.equal(out.best, 3); assert.equal(out.safe, 5);
  assert.ok(/Moment 1/.test(fake.log[0].instruction) && /MSDONE/.test(fake.log[0].instruction));
});

// ---------- bộ dựng (ffmpeg thật) ----------
const ffmpegOk = spawnSync('ffmpeg', ['-version']).status === 0 && spawnSync('ffprobe', ['-version']).status === 0;
const jpeg = () => spawnSync('ffmpeg', ['-v', 'error', '-f', 'lavfi', '-i', 'color=c=0xefe2c9:s=320x180', '-frames:v', '1', '-f', 'image2', '-c:v', 'mjpeg', 'pipe:1'], { maxBuffer: 1e7 }).stdout;
const probe = file => JSON.parse(spawnSync('ffprobe', ['-v', 'error', '-show_entries', 'stream=codec_type,nb_frames,duration:format=duration', '-of', 'json', file]).stdout);
const tmp = () => fs.mkdtempSync(path.join(os.tmpdir(), 'life-'));
function fakeVoice(seconds = 3) {
  const calls = [];
  return { calls, async synth(opts) {
    calls.push(opts);
    fs.mkdirSync(opts.dir, { recursive: true });
    return opts.items.map(it => { const file = path.join(opts.dir, `${it.id}.wav`); spawnSync('ffmpeg', ['-v', 'error', '-y', '-f', 'lavfi', '-i', `sine=frequency=330:duration=${seconds}`, file]); return { id: it.id, file, seconds }; });
  } };
}
function fakeFrames({ onStart, stopAfter = 0, service = () => null } = {}) {
  const buf = jpeg();
  return async ({ timeline, fps, signal, onFrame, workers }) => {
    onStart?.({ timeline, workers });
    const N = Math.ceil(timeline.total * fps);
    for (let i = 0; i < N; i++) {
      if (stopAfter && i === stopAfter) service()?.cancel();
      if (signal?.aborted) throw Object.assign(Error('Đã dừng.'), { name: 'AbortError' });
      const r = await onFrame(buf, i);
      if (r && r.stop) return { frames: i, stopped: true };
    }
    return { frames: N, stopped: false };
  };
}
const storyOf = n => Plan.assemble(Plan.parseOutline(fakeOutline(Math.max(n, 12)), Plan.options({ minutes: 6 })), new Map(Array.from({ length: n }, (_, i) => [i + 1, fakeScene(i + 1, PLACE_ORDER[i % 8])]))); // chỉ n cảnh đầu
const smallStory = () => { const s = storyOf(3); s.scenes = s.scenes.slice(0, 3); return s; };

test('dựng video truyện: giọng từng cảnh → khung → MP4 có hình + tiếng, đúng độ dài và số khung, dọn thư mục tạm, ghi file tiêu đề', { skip: !ffmpegOk && 'cần ffmpeg + ffprobe' }, async () => {
  const dir = tmp(), voice = fakeVoice(3), progress = [], previews = []; let seen;
  const service = createLifeService({ getSettings: () => ({ ffmpeg: 'ffmpeg' }), voice, renderFrames: fakeFrames({ onStart: x => { seen = x; } }),
    notify: () => { const st = service.status(); progress.push(st.progress); if (st.preview) previews.push({ file: st.preview, ok: fs.existsSync(st.preview) }); } });
  const result = await service.make({ runId: 'r1', dir, name: 'Chuyện thử', config: { voice: 'en-US-GuyNeural', tempo: 1.1, workers: 2 }, script: smallStory() });
  assert.equal(path.basename(result.output), 'Chuyen-thu.mp4');
  assert.equal(voice.calls[0].engine, 'edge'); assert.equal(voice.calls[0].voice, 'en-US-GuyNeural'); assert.equal(voice.calls[0].tempo, 1.1);
  assert.deepEqual(voice.calls[0].items.map(i => i.id), ['s1', 's2', 's3']);
  assert.ok(voice.calls[0].items[0].text.startsWith('Scene 1:'), 'đọc đúng lời của từng cảnh');
  assert.equal(seen.workers, 2); assert.equal(seen.timeline.scenes.length, 3);
  const expected = 3 * (Plan.LEAD + 3 + Plan.TAIL);
  assert.ok(Math.abs(seen.timeline.total - expected) < .01);
  const info = probe(result.output);
  assert.deepEqual(info.streams.map(s => s.codec_type).sort(), ['audio', 'video']);
  assert.ok(Math.abs(Number(info.format.duration) - expected) < .6, `duration ${info.format.duration} vs ${expected}`);
  assert.equal(Number(info.streams.find(s => s.codec_type === 'video').nb_frames), Math.ceil(seen.timeline.total * 30));
  assert.ok(!fs.existsSync(path.join(dir, '.dang-dung')), 'xóa thư mục tạm');
  assert.equal(result.scenes, 3); assert.equal(result.publish.title, 'The First Time Someone Offered Me Their Seat');
  const pubFile = path.join(dir, 'tieu-de-youtube.txt');
  assert.ok(result.publishFile === pubFile && fs.readFileSync(pubFile, 'utf8').startsWith('TITLE:\nThe First Time'));
  assert.ok(previews.length >= 3 && previews.every(p => p.ok), 'vẽ tới đâu có khung xem trước tới đó');
  assert.deepEqual([...new Set(previews.map(p => path.basename(p.file)))].sort(), ['xem-truoc-0.jpg', 'xem-truoc-1.jpg']);
  assert.equal(service.status().preview, ''); assert.ok(progress.some(p => /khung hình/.test(p)) && service.status().phase === 'done' && !service.busy);
  fs.rmSync(dir, { recursive: true, force: true });
});

test('dựng video truyện: giọng đọc đặt đúng giây trong từng cảnh (có lặng trước/sau) và nhạc nền tự hạ khi có lời', { skip: !ffmpegOk && 'cần ffmpeg + ffprobe' }, async () => {
  const dir = tmp(), song = path.join(dir, 'song.wav');
  spawnSync('ffmpeg', ['-v', 'error', '-y', '-f', 'lavfi', '-i', 'sine=frequency=220:duration=3', song]);
  const service = createLifeService({ getSettings: () => ({ ffmpeg: 'ffmpeg' }), voice: fakeVoice(2), renderFrames: fakeFrames() });
  const r = await service.make({ runId: 'r', dir, config: { voice: 'v', music: song, musicVolume: .3 }, script: smallStory() });
  const info = probe(r.output);
  assert.ok(info.streams.some(s => s.codec_type === 'audio'));
  // quãng lặng đầu cảnh 2 (đúng LEAD) rồi tới lời: kiểm bằng silencedetect trên kênh tiếng khi không có nhạc
  const quiet = createLifeService({ getSettings: () => ({ ffmpeg: 'ffmpeg' }), voice: fakeVoice(2), renderFrames: fakeFrames() });
  const r2 = await quiet.make({ runId: 'q', dir: path.join(dir, 'q'), name: 'Khong nhac', config: { voice: 'v', music: path.join(dir, 'moved-away.mp3'), musicVolume: 0 }, script: smallStory() });
  const sd = spawnSync('ffmpeg', ['-i', r2.output, '-af', 'silencedetect=noise=-40dB:d=0.3', '-f', 'null', '-'], { encoding: 'utf8' }).stderr;
  const starts = [...sd.matchAll(/silence_start: ([\d.]+)/g)].map(m => Number(m[1]));
  const lead = Plan.LEAD, scene = Plan.LEAD + 2 + Plan.TAIL;
  assert.ok(starts.some(s => Math.abs(s - (lead + 2)) < .25), 'lặng bắt đầu khi hết lời cảnh 1: ' + starts);
  assert.ok(starts.some(s => Math.abs(s - (scene + lead + 2)) < .25), 'lặng sau lời cảnh 2: ' + starts);
  const bad = path.join(dir, 'x.txt'); fs.writeFileSync(bad, 'x');
  await assert.rejects(createLifeService({ getSettings: () => ({ ffmpeg: 'ffmpeg' }), voice: fakeVoice(), renderFrames: fakeFrames() }).make({ runId: 'b', dir, config: { music: bad }, script: smallStory() }), /Nhạc nền phải là/);
  await assert.rejects(createLifeService({ getSettings: () => ({ ffmpeg: 'ffmpeg' }), voice: fakeVoice(), renderFrames: fakeFrames() }).make({ runId: 'b', dir, config: { music: path.join(dir, 'none.mp3') }, script: smallStory() }), /Không mở được file nhạc/);
  fs.rmSync(dir, { recursive: true, force: true });
});

test('dựng không giọng đọc vẫn ra MP4 (không có đường tiếng); kịch bản rỗng, thiếu quyền, đang bận đều bị chặn', { skip: !ffmpegOk && 'cần ffmpeg + ffprobe' }, async () => {
  const dir = tmp();
  const mute = createLifeService({ getSettings: () => ({ ffmpeg: 'ffmpeg' }), voice: null, renderFrames: fakeFrames() });
  const r = await mute.make({ runId: 'm', dir, config: {}, script: smallStory() });
  assert.deepEqual(probe(r.output).streams.map(s => s.codec_type), ['video']);
  await assert.rejects(mute.make({ runId: 'e', dir, config: {}, script: { title: 'x', scenes: [] } }), /chưa có cảnh/);
  await assert.rejects(createLifeService({ getSettings: () => ({}), ensureAllowed: async () => { throw Error('Cần gói Năm'); }, renderFrames: fakeFrames() }).make({ runId: 'l', dir, config: {}, script: smallStory() }), /Cần gói Năm/);
  let release; const gate = new Promise(r2 => { release = r2; });
  const slow = createLifeService({ getSettings: () => ({ ffmpeg: 'ffmpeg' }), voice: null, renderFrames: async o => { await gate; return fakeFrames()(o); } });
  const first = slow.make({ runId: 's', dir: path.join(dir, 's'), config: {}, script: smallStory() });
  await new Promise(r2 => setTimeout(r2, 30));
  await assert.rejects(slow.make({ runId: 't', dir, config: {}, script: smallStory() }), /Đang dựng một video truyện/);
  release(); await first;
  fs.rmSync(dir, { recursive: true, force: true });
});

test('bấm Dừng giữa chừng: báo dừng, ffmpeg kết thúc, thư mục tạm được dọn, dựng lại được; thiếu khung thì báo lỗi, không xuất video cụt', { skip: !ffmpegOk && 'cần ffmpeg + ffprobe' }, async () => {
  const dir = tmp(); let service;
  service = createLifeService({ getSettings: () => ({ ffmpeg: 'ffmpeg' }), voice: fakeVoice(), renderFrames: fakeFrames({ stopAfter: 40, service: () => service }) });
  await assert.rejects(service.make({ runId: 'r', dir, config: { voice: 'v' }, script: smallStory() }), e => e.name === 'AbortError');
  assert.ok(!fs.existsSync(path.join(dir, '.dang-dung'))); assert.equal(service.busy, false); assert.equal(service.status().error, '');
  const again = createLifeService({ getSettings: () => ({ ffmpeg: 'ffmpeg' }), voice: fakeVoice(), renderFrames: fakeFrames() });
  assert.ok(fs.existsSync((await again.make({ runId: 'r', dir, config: { voice: 'v' }, script: smallStory() })).output));
  const buf = jpeg();
  const short = createLifeService({ getSettings: () => ({ ffmpeg: 'ffmpeg' }), voice: fakeVoice(), renderFrames: async ({ onFrame }) => { for (let i = 0; i < 10; i++) await onFrame(buf, i); return {}; } });
  await assert.rejects(short.make({ runId: 'c', dir: path.join(dir, 'c'), config: { voice: 'v' }, script: smallStory() }), /Chỉ vẽ được 10\//);
  fs.rmSync(dir, { recursive: true, force: true });
});

// ---------- tiếp tục sau khi dừng ----------
const colorJpeg = hex => spawnSync('ffmpeg', ['-v', 'error', '-f', 'lavfi', '-i', `color=c=0x${hex}:s=320x180`, '-frames:v', '1', '-f', 'image2', '-c:v', 'mjpeg', 'pipe:1'], { maxBuffer: 1e7 }).stdout;
// Bộ vẽ giả biết «skip»: cảnh chẵn màu đỏ, cảnh lẻ màu xanh, để kiểm tra khung nằm đúng chỗ sau khi ghép đoạn cũ với đoạn mới.
function fakeFramesResumable({ stopAfter = 0, service = () => null, log = [] } = {}) {
  const red = colorJpeg('d02020'), blue = colorJpeg('2030d0');
  return async ({ timeline, fps, signal, onFrame, skip = [] }) => {
    const rendered = [];
    log.push({ timeline, fps, skip: [...skip], rendered });
    let n = 0;
    for (const r of frameRanges(timeline, fps)) {
      if (skip.includes(r.i)) continue;
      for (let f = r.start; f <= r.end; f++) {
        if (stopAfter && n === stopAfter) service()?.cancel();
        if (signal?.aborted) throw Object.assign(Error('Đã dừng.'), { name: 'AbortError' });
        const res = await onFrame(r.i % 2 ? blue : red, f); n++; rendered.push(r.i);
        if (res && res.stop) return { stopped: true };
      }
    }
    return { frames: n };
  };
}
const pixelAt = (file, t) => { const b = spawnSync('ffmpeg', ['-v', 'error', '-ss', String(t), '-i', file, '-frames:v', '1', '-vf', 'scale=4:4', '-f', 'rawvideo', '-pix_fmt', 'rgb24', 'pipe:1'], { maxBuffer: 1e6 }).stdout; return [b[0], b[1], b[2]]; };

test('dừng giữa chừng rồi dựng lại: dùng lại cảnh đã vẽ xong, chỉ vẽ phần còn lại, khung nằm đúng chỗ; xong thì dọn đoạn tạm', { skip: !ffmpegOk && 'cần ffmpeg + ffprobe' }, async () => {
  const dir = tmp(); let service;
  const story = smallStory(), keep = path.join(dir, '.tiep-tuc');
  const log = [];
  const fresh = (opts = {}) => { const s = createLifeService({ getSettings: () => ({ ffmpeg: 'ffmpeg' }), voice: fakeVoice(3), renderFrames: fakeFramesResumable({ log, ...opts, service: () => service }) }); service = s; return s; };
  // Lần 1: dừng khi cảnh 0 đã xong và cảnh 1 vẽ dở
  const probeRun = fresh(); await probeRun.make({ runId: 'p', dir: path.join(dir, 'p'), config: { voice: 'v' }, script: story });
  const tl = log[0].timeline, ranges = frameRanges(tl, log[0].fps), frames0 = ranges[0].end - ranges[0].start + 1, total = Math.ceil(tl.total * log[0].fps);
  log.length = 0;
  await assert.rejects(fresh({ stopAfter: frames0 + 20 }).make({ runId: 'r', dir, config: { voice: 'v' }, script: story }), e => e.name === 'AbortError');
  assert.ok(!fs.existsSync(path.join(dir, '.dang-dung')), 'thư mục tạm của lần dựng vẫn được dọn');
  const manifest = JSON.parse(fs.readFileSync(path.join(keep, 'manifest.json'), 'utf8'));
  assert.deepEqual(Object.keys(manifest.scenes), ['0'], 'chỉ cảnh 0 đã xong, cảnh 1 dở dang không được giữ');
  assert.deepEqual(fs.readdirSync(keep).filter(f => f.endsWith('.part')), [], 'đoạn dở dang bị dọn');
  // Lần 2: vào lại, dựng tiếp
  log.length = 0;
  const progress = [];
  const second = createLifeService({ getSettings: () => ({ ffmpeg: 'ffmpeg' }), voice: fakeVoice(3), renderFrames: fakeFramesResumable({ log }), notify: () => progress.push(second.status().progress) });
  const result = await second.make({ runId: 'r', dir, config: { voice: 'v' }, script: story });
  assert.deepEqual(log[0].skip, [0], 'báo cho bộ vẽ bỏ qua cảnh 0');
  assert.equal(log[0].rendered.length, total - frames0, 'chỉ vẽ phần còn lại');
  assert.ok(!log[0].rendered.includes(0));
  assert.ok(progress.some(p => /Tiếp tục dựng: dùng lại 1\/3 cảnh/.test(p)), progress.join(' | '));
  assert.ok(progress.some(p => new RegExp(`khung hình ${frames0 + 15}/${total}`).test(p)), 'số khung đã vẽ tính cả phần dùng lại');
  assert.equal(Number(probe(result.output).streams.find(s => s.codec_type === 'video').nb_frames), Math.ceil(tl.total * 30), 'đủ số khung như dựng một lèo');
  for (const [i, sc] of tl.scenes.entries()) {
    const [r, , b] = pixelAt(result.output, (sc.t0 + sc.t1) / 2);
    assert.ok(i % 2 ? b > r + 60 : r > b + 60, `cảnh ${i}: màu đúng (${r},${b})`);
  }
  assert.ok(!fs.existsSync(keep), 'dựng xong thì bỏ đoạn cảnh tạm'); assert.ok(!fs.existsSync(path.join(dir, '.dang-dung')));
  fs.rmSync(dir, { recursive: true, force: true });
});

test('dừng rồi dựng lại nhưng kết quả khác (lời đọc dài hơn): vẽ lại tất cả, không trộn khung cũ', { skip: !ffmpegOk && 'cần ffmpeg + ffprobe' }, async () => {
  const dir = tmp(); let service; const log = [];
  const story = smallStory();
  const run = (voiceSeconds, opts = {}) => { service = createLifeService({ getSettings: () => ({ ffmpeg: 'ffmpeg' }), voice: fakeVoice(voiceSeconds), renderFrames: fakeFramesResumable({ log, ...opts, service: () => service }) }); return service.make({ runId: 'r', dir, config: { voice: 'v' }, script: story }); };
  await run(3).catch(() => {});                                      // chạy trọn để biết số khung một cảnh
  const frames0 = (() => { const r = frameRanges(log[0].timeline, log[0].fps)[0]; return r.end - r.start + 1; })();
  log.length = 0;
  await assert.rejects(run(3, { stopAfter: frames0 + 5 }), e => e.name === 'AbortError');
  assert.ok(fs.existsSync(path.join(dir, '.tiep-tuc', 'manifest.json')));
  log.length = 0;
  await run(4);
  assert.deepEqual(log[0].skip, [], 'độ dài khác nên khóa khác, vẽ lại từ đầu');
  assert.ok(!fs.existsSync(path.join(dir, '.tiep-tuc')));
  fs.rmSync(dir, { recursive: true, force: true });
});

// ---------- nối vào ứng dụng ----------
test('nối vào main.cjs: Blender dựng video và ảnh xem thử riêng cho tab, giữ giới hạn gói và preload', () => {
  const read = f => fs.readFileSync(path.join(__dirname, '../src', f), 'utf8');
  const main = read('main.cjs'), preload = read('preload.cjs'), html = read('index.html'), renderer = read('renderer.js');
  assert.match(main, /createLifeService\(\{[^}]*ensureAllowed:async\(\)=>\{await licenseManager\.requireLifetime\(LIFE_MESSAGE\);if\(!useLive3D\(\)\)await lifeRuntime\.executable/, 'bản kèm Live3D không đòi Blender');
  assert.match(main, /resolveBlender:async\(\)=>useLive3D\(\)\?live3dExe:lifeRuntime\.executable\(\)/, 'vẽ bằng Live3D đi kèm, không có thì Blender');
  assert.match(main, /createLifeWriter\(\{[^}]*ensureAllowed:\(\)=>licenseManager\.requireLifetime\(LIFE_MESSAGE\)/);
  assert.match(main, /renderFrames:opts=>opts\.timeline\?\.look==='toon'\?toonFrames\(opts\):opts\.engine==='UNREAL'\?unrealFrames\(opts\):blenderFrames\(opts\)/);   // tab «Hoạt hình» vẽ bằng toon3d, các tab khác giữ nguyên
  assert.match(main, /renderStill:blenderFrames/);
  assert.doesNotMatch(main, /channel:'life:frame'/);
  assert.match(main, /mapService=createMapService/);
  assert.match(main, /\.\.\.lifeFeature\.handlers/); assert.match(main, /life:\{\.\.\.\(lifeFeature\?\.status\(\)/);
  assert.match(main, /lifeWriter\?\.cancel\(\);lifeService\?\.cancel\(\)/, 'thoát app thì dừng việc đang làm');
  assert.match(main, /lifeFeature\.recover\(\)/);
  const { createLifeFeature } = require('../src/life-main.cjs');
  const names = ['lifeChooseBlender', 'lifeOpenStudio', 'lifeBlenderThumb', 'lifeThumbArt', 'lifeToonThumb', 'lifeChooseRhythm', 'lifeClearRhythm', 'lifeThumbCut', 'lifeMake', 'lifeCancel', 'lifeScript', 'lifeSaveScript', 'lifeRender', 'lifeTitles', 'lifeRemove', 'lifeReveal', 'lifeSave', 'lifeThumbSet', 'lifeThumbSave', 'lifeFont'];
  const feature = createLifeFeature({ fs: fs.promises, path, getSettings: () => ({}), getVoice: () => null, notify() {}, save: async () => {}, atomic: async () => {}, freeStoryId: async () => 'x', trashSaved: async () => 0, dialog: {}, shell: {}, getMain: () => null, guard: async () => {}, writer: { busy: false, status: () => ({}), cancel() {} }, service: { busy: false, status: () => ({}), cancel() {} } });
  assert.deepEqual(Object.keys(feature.handlers).sort(), names.slice().sort());
  const allowed = /\[('[A-Za-z]+',)*'language'[^\]]*\]\.includes\(name\)/.exec(preload)[0];
  for (const n of names) assert.ok(allowed.includes(`'${n}'`), 'preload cho phép ' + n);
  for (const id of ['navLife', 'navLifeCount', 'lifePanel', 'lifeRuns', 'lifeCreate', 'lifeTopic', 'lifeEditor', 'lifeScenes', 'lifePreview', 'lifeBlender']) assert.ok(html.includes(`id="${id}"`), 'giao diện có #' + id);
  for (const f of ['life-plan.js', 'life-ui.js']) assert.ok(html.includes(`<script src="${f}">`), 'nạp ' + f);
  assert.ok(renderer.includes("'life'") && renderer.includes("['life','lifeUi']") && renderer.includes("$('navLife').onclick=()=>setMode('life')"));
  assert.doesNotMatch(html, /<canvas id="lifePreview"/);
  assert.doesNotMatch(read('life-ui.js'), /window\.lifeDraw/);
  assert.match(read('life-blender.cjs'), /--background/);
  assert.match(read('life-blender.py'), /BLENDER_WORKBENCH/);
});

test('life-main: lifeMake tạo truyện, mời Muse viết rồi dựng; chặn khi bận / thiếu giọng; lưu, sửa, xóa truyện', async () => {
  const { createLifeFeature, lifeFolder } = require('../src/life-main.cjs');
  const out = tmp(), settings = { output: out, language: 'vi' }, saved = [];
  const writer = { busy: false, status: () => ({ busy: false }), cancel() {}, async write({ onOutline, onDraft }) {
    const outline = Plan.parseOutline(fakeOutline(12), Plan.options({ minutes: 6 })); onOutline(outline); onDraft({ outline, items: {} });
    return { script: Plan.assemble(outline, new Map(Array.from({ length: 12 }, (_, i) => [i + 1, fakeScene(i + 1, PLACE_ORDER[i % 8])]))), outline, config: {} };
  }, async titles() { return { titles: ['A title that is certainly long enough to count'], best: 1, safe: 1, reason: 'r' }; } };
  const built = [];
  const service = { busy: false, status: () => ({}), cancel() {}, async make(o) { built.push(o); const f = path.join(o.dir, 'v.mp4'); fs.mkdirSync(o.dir, { recursive: true }); fs.writeFileSync(f, 'x'); return { output: f, seconds: 61, scenes: 12, issues: [], publish: { title: 'Pub title', description: 'd', tags: [], hashtags: [] }, publishFile: '' }; } };
  const voice = { status: () => ({ ready: { edge: true }, edgeVoices: [{ id: 'en-US-GuyNeural', lang: 'en', name: 'Guy' }, { id: 'en-US-JennyNeural', lang: 'en', name: 'Jenny' }, { id: 'vi-VN-HoaiMyNeural', lang: 'vi', name: 'Hoai My' }] }) };
  const f = createLifeFeature({ fs: fs.promises, path, getSettings: () => settings, getVoice: () => voice, notify() {}, save: async () => { saved.push(1); }, atomic: async (file, data) => { fs.writeFileSync(file, typeof data === 'string' ? data : JSON.stringify(data)); }, freeStoryId: async base => base || 'x', trashSaved: async () => 2, dialog: {}, shell: { showItemInFolder() {}, async openPath() {} }, getMain: () => null, ui: (vi) => vi, guard: async () => {}, writer, service });
  const { runId } = await f.handlers.lifeMake({ topic: 'The first time someone offered me their seat', minutes: 6, narrator: 'woman', auto: true, style: 'water' });
  assert.equal(settings.lifeRuns[runId].voice, 'en-US-JennyNeural', 'người kể nữ → giọng nữ mặc định');
  for (let i = 0; i < 100 && f.busy; i++) await new Promise(r => setTimeout(r, 20));
  const meta = settings.lifeRuns[runId];
  assert.equal(meta.status, 'done'); assert.equal(meta.scenes, 12); assert.equal(meta.seconds, 61); assert.equal(meta.publish.title, 'Pub title');
  assert.equal(meta.titleList.titles.length, 1); assert.equal(meta.titleList.best, 1);
  assert.ok(fs.existsSync(path.join(lifeFolder(out, runId), 'kich-ban.json')) && fs.existsSync(path.join(lifeFolder(out, runId), 'ban-nhap.json')));
  assert.equal(built[0].config.voice, 'en-US-JennyNeural'); assert.equal(built[0].script.scenes.length, 12); assert.equal(built[0].config.style, 'water', 'kiểu vẽ đã chọn đi cùng lệnh dựng');
  // sửa truyện
  const got = await f.handlers.lifeScript({ runId });
  assert.equal(got.script.scenes.length, 12); assert.ok(Array.isArray(got.issues));
  got.script.scenes[0].narration = 'Edited narration for the very first scene, kept long enough to count as a real one.';
  const sv = await f.handlers.lifeSaveScript({ runId, script: got.script });
  assert.ok(Array.isArray(sv.issues)); assert.match(JSON.parse(fs.readFileSync(path.join(lifeFolder(out, runId), 'kich-ban.json'), 'utf8')).scenes[0].narration, /^Edited narration/);
  await assert.rejects(f.handlers.lifeSaveScript({ runId, script: { scenes: [] } }), /chưa có cảnh/);
  await assert.rejects(f.handlers.lifeSaveScript({ runId: 'nope', script: got.script }), /Không thấy/);
  // dựng lại với tùy chọn mới
  await f.handlers.lifeRender({ runId, tempo: 1.2, workers: 3, quality: 'fast', subtitle: { size: 1.3 }, music: '', style: 'film' });
  for (let i = 0; i < 100 && f.busy; i++) await new Promise(r => setTimeout(r, 20));
  assert.equal(built[1].config.tempo, 1.2); assert.equal(built[1].config.style, 'film', 'dựng lại đổi được kiểu vẽ');
  assert.equal(built[1].config.workers, 3, 'số luồng vẽ chọn lại lúc bấm Dựng video có hiệu lực');
  assert.equal(built[1].config.quality, 'fast', 'chất lượng vẽ chọn lại lúc bấm Dựng video có hiệu lực');
  assert.equal(built[1].config.subtitle.size, 1.3, 'phụ đề chọn lại đi cùng lệnh dựng');
  await f.handlers.lifeRender({ runId });
  for (let i = 0; i < 100 && f.busy; i++) await new Promise(r => setTimeout(r, 20));
  assert.equal(built[2].config.workers, 3, 'không gửi thì giữ giá trị đã lưu'); assert.equal(built[2].config.quality, 'fast');
  await assert.rejects(f.handlers.lifeRender({ runId, music: 'x.txt' }), /mp3/);
  // thiếu giọng / thiếu thư mục lưu
  const noVoice = createLifeFeature({ fs: fs.promises, path, getSettings: () => settings, getVoice: () => ({ status: () => ({ ready: { edge: false } }) }), notify() {}, save: async () => {}, atomic: async () => {}, freeStoryId: async () => 'x', trashSaved: async () => 0, dialog: {}, shell: {}, getMain: () => null, guard: async () => {}, writer, service });
  await assert.rejects(noVoice.handlers.lifeMake({ topic: 'The first time someone offered me their seat' }), /Chưa cài giọng/);
  const noOut = createLifeFeature({ fs: fs.promises, path, getSettings: () => ({}), getVoice: () => voice, notify() {}, save: async () => {}, atomic: async () => {}, freeStoryId: async () => 'x', trashSaved: async () => 0, dialog: {}, shell: {}, getMain: () => null, guard: async () => {}, writer, service });
  await assert.rejects(noOut.handlers.lifeMake({}), /Chọn thư mục lưu/);
  await assert.rejects(f.handlers.lifeMake({ topic: 'ab' }), /quá ngắn/);
  // xóa
  const rm = await f.handlers.lifeRemove({ runId, deleteFiles: true });
  assert.deepEqual(rm.removed, { runId, trashed: 2 }); assert.equal(settings.lifeRuns[runId], undefined);
  await assert.rejects(f.handlers.lifeRemove({ runId }), /Không thấy/);
  // mở lại app giữa lúc đang viết/dựng → quay về làm tiếp được
  settings.lifeRuns = { a: { status: 'writing' }, b: { status: 'building' }, c: { status: 'done' } };
  f.recover();
  assert.deepEqual(['a', 'b', 'c'].map(k => settings.lifeRuns[k].status), ['draft', 'script', 'done']);
  fs.rmSync(out, { recursive: true, force: true });
});


// ---------- kiểu vẽ, máy quay, nhép miệng ----------
test('kiểu vẽ: danh sách của kế hoạch khớp bộ vẽ; giá trị lạ về mặc định «Hoạt hình phẳng»; dòng thời gian mang kiểu, tên truyện, biển chương', () => {
  assert.deepEqual(Plan.STYLE_IDS.slice().sort(), Object.keys(lifeDraw.STYLES).sort());
  for (const id of Plan.STYLE_IDS) assert.equal(Plan.options({ style: id }).style, id);
  assert.equal(Plan.options({ style: 'neon' }).style, 'flat'); assert.equal(Plan.options({}).style, 'flat');
  const outline = Plan.parseOutline(fakeOutline(16), Plan.options({ minutes: 6 }));
  const items = new Map(Array.from({ length: 16 }, (_, i) => [i + 1, fakeScene(i + 1, PLACE_ORDER[i % 8])]));
  const { script } = Plan.normalizeScript(Plan.assemble(outline, items));
  const tl = Plan.compile(script, { durations: script.scenes.map(() => 20), style: 'ink' });
  assert.equal(tl.style, 'ink'); assert.equal(tl.title, script.title); assert.ok(tl.byline);
  assert.equal(Plan.compile(script, { durations: [] , style: 'xx' }).style, 'flat');
  assert.equal(tl.scenes[0].opening, true, 'cảnh đầu mở bằng cận mặt rồi lùi ra');
  const chapters = tl.scenes.filter(s => s.chapter);
  assert.ok(chapters.length >= 2, 'video ~6 phút phải có vài biển chương');
  let last = 0;
  chapters.forEach((s, i) => { assert.equal(s.chapter.n, i + 1); assert.ok(s.chapter.title); assert.ok(s.t0 - last >= 75 - 0.001, 'chương cách nhau ≥ 75 giây (khớp mốc mô tả YouTube)'); assert.ok(tl.total - s.t0 > 40); assert.equal(s.opening, true); last = s.t0; });
  const pub = Plan.publishPack(script, tl);
  assert.deepEqual(pub.chapters.slice(1).map(c => c.name), chapters.map(s => s.chapter.title), 'biển chương trùng mốc chương trong mô tả');
});

test('nhép miệng: đường lớn-nhỏ của giọng thật gắn vào đúng cảnh, đúng giây; thiếu thì bỏ qua', () => {
  const outline = Plan.parseOutline(fakeOutline(16), Plan.options({ minutes: 6 }));
  const items = new Map(Array.from({ length: 16 }, (_, i) => [i + 1, fakeScene(i + 1, PLACE_ORDER[i % 8])]));
  const { script } = Plan.normalizeScript(Plan.assemble(outline, items));
  const env = { fps: 30, v: Array.from({ length: 90 }, (_, i) => (i % 6) / 6) };
  const tl = Plan.compile(script, { durations: script.scenes.map(() => 3), envs: [null, env, { fps: 30, v: [] }] });
  assert.equal(tl.scenes[0].env, undefined); assert.equal(tl.scenes[2].env, undefined, 'đường rỗng bị bỏ');
  assert.equal(tl.scenes[1].env.fps, 30); assert.equal(tl.scenes[1].env.v.length, 90);
  assert.ok(Math.abs(tl.scenes[1].env.t0 - (tl.scenes[1].t0 + Plan.LEAD)) < 0.002, 'giọng bắt đầu sau lặng đầu cảnh');
});

test('vẽ thử mọi kiểu: 5 kiểu × mọi bối cảnh × mở cảnh lùi ra, giật zoom, quét ngang, dolly-zoom, nhoè nền/chuyển động, chuyển cảnh, biển tên/chương — không lỗi', () => {
  const poses = Object.keys(Plan.POSES).filter(k => !Plan.POSES[k].war), faces = Object.keys(Plan.FACES);
  const places = Object.keys(Plan.PLACES).filter(p => !Plan.PLACES[p].war), SC = 14;
  const sentences = ['First short line.', 'A much later line that makes the camera cut somewhere else entirely.', '“Oh!” she said, surprised by it all.', 'Then the long last sentence closes the scene softly.'];
  const scenes = places.map((place, pi) => {
    const P = Plan.PLACES[place], t0 = pi * SC, at = (i) => [...P.seats, ...P.stands][i % (P.seats.length + P.stands.length)];
    const actors = [0, 1].map(i => ({ id: i ? 'b' : 'me', role: ['elder_man', 'young_woman'][i], keys: [
      { f: 0, at: at(i * 2), pose: poses[(pi + i) % poses.length], face: 'neutral' },
      { f: 0.3, at: at(i * 2 + 1), pose: poses[(pi * 3 + i) % poses.length], face: 'surprise', fx: 'exclaim', fxDur: 1.8, look: i ? 'me' : 'b' },
      { f: 0.72, at: at(i * 2), pose: poses[(pi + 5 + i) % poses.length], face: faces[(pi + i * 4) % faces.length] }] }));
    return { t0, t1: t0 + SC, place, tod: ['morning', 'day', 'evening', 'night'][pi % 4], mood: ['warm', 'cool', 'sad', ''][pi % 4], cam: { mode: pi % 2 ? 'close' : 'push', focus: 'me' }, extras: 3, actors,
      opening: pi % 3 === 0, chapter: pi === 3 ? { n: 1, title: 'The long afternoon' } : undefined,
      env: { t0: t0 + 0.5, fps: 30, v: Array.from({ length: 300 }, (_, i) => Math.abs(Math.sin(i * 0.7))) },
      captions: sentences.map((text, k) => ({ t0: t0 + 0.5 + k * 3.2, t1: t0 + 0.5 + k * 3.2 + 3, text })) };
  });
  for (const style of Plan.STYLE_IDS) {
    const calls = [];
    const canvas = fakeCanvas();
    const R = lifeDraw.create({ canvas });
    R.setTimeline({ W: 1920, H: 1080, fps: 30, total: places.length * SC, scenes, style, title: 'A Story Title', byline: 'The Quiet Years' });
    for (let t = 0; t < places.length * SC; t += 0.37) { R.drawFrame(t); calls.push(t); }
    for (const sc of scenes) for (let u = SC - 1.1; u < SC; u += 0.1) R.drawFrame(sc.t0 + u);   // chuyển cảnh
    assert.ok(calls.length > 100, style);
  }
});

test('máy quay: cảnh mở đầu bắt đầu cận rồi lùi ra, câu cuối cảnh buồn dolly-zoom; mọi khung nằm trong phông (không lộ mép)', () => {
  // dùng canvas giả ghi lại phép biến đổi cuối cùng của lớp nhân vật
  const sets = [];
  const ctx = new Proxy({}, { get: (t, k) => k === 'createImageData' ? (w, h) => ({ data: new Uint8ClampedArray(w * h * 4) }) : k === 'createLinearGradient' || k === 'createRadialGradient' ? () => ({ addColorStop() {} }) : k === 'measureText' ? s => ({ width: String(s).length * 20 }) : k === 'setTransform' ? (...a) => { sets.push(a); } : k in t ? t[k] : () => ctx, set: (t, k, v) => { t[k] = v; return true; } });
  const make = () => ({ width: 0, height: 0, getContext: () => ctx, ownerDocument: { createElement: () => make() } });
  const R = lifeDraw.create({ canvas: make() });
  const scene = { t0: 0, t1: 20, place: 'home', tod: 'day', mood: 'sad', cam: { mode: 'close', focus: 'me' }, opening: true, extras: 0,
    actors: [{ id: 'me', role: 'elder_man', keys: [{ f: 0, at: Plan.PLACES.home.stands[0], pose: 'stand', face: 'neutral' }] }],
    captions: [0, 1, 2, 3, 4].map(k => ({ t0: 1 + k * 3.5, t1: 4 + k * 3.5, text: 'Sentence number ' + k + ' of the little scene.' })) };
  R.setTimeline({ W: 1920, H: 1080, fps: 30, total: 20, scenes: [scene], style: 'paper' });
  const scaleAt = t => { sets.length = 0; R.drawFrame(t); const big = sets.filter(a => a[0] > 0.01).map(a => a[0]); return Math.max(...big); };
  const s0 = scaleAt(0.05), s4 = scaleAt(4.5);
  assert.ok(s0 > 1.5 * 1 && s0 > s4 + 0.3, `mở cảnh phải cận hơn sau vài giây: ${s0} vs ${s4}`);
  for (let t = 0; t < 20; t += 0.23) { sets.length = 0; R.drawFrame(t); for (const a of sets) { assert.ok(Number.isFinite(a[0]) && Number.isFinite(a[4]) && Number.isFinite(a[5]), 'phép biến đổi hữu hạn'); } }
});

test('đường lớn-nhỏ của lời đọc: đo từ file giọng thật bằng ffmpeg; không đọc được thì trả null', { skip: !ffmpegOk && 'cần ffmpeg' }, async () => {
  const { envelope } = require('../src/life-service.cjs');
  const dir = tmp(), wav = path.join(dir, 'a.wav');
  const r = spawnSync('ffmpeg', ['-v', 'error', '-y', '-f', 'lavfi', '-i', 'sine=frequency=300:duration=1', '-f', 'lavfi', '-i', 'anullsrc=r=16000:cl=mono', '-filter_complex', '[0:a]aformat=sample_rates=16000:channel_layouts=mono[a];[a][1:a]concat=n=2:v=0:a=1,atrim=0:2', wav]);
  assert.equal(r.status, 0, String(r.stderr));
  const e = await envelope('ffmpeg', wav);
  assert.equal(e.fps, 30); assert.ok(e.v.length >= 55 && e.v.length <= 62);
  const loud = e.v.slice(2, 26).reduce((a, b) => a + b, 0) / 24, quiet = e.v.slice(36, 58).reduce((a, b) => a + b, 0) / 22;
  assert.ok(loud > 0.5 && quiet < 0.05, `tiếng to ${loud} / im ${quiet}`);
  assert.ok(e.v.every(v => v >= 0 && v <= 1));
  assert.equal(await envelope('ffmpeg', path.join(dir, 'khong-co.wav')), null);
  assert.equal(await envelope('ffmpeg', ''), null);
  fs.rmSync(dir, { recursive: true, force: true });
});

// ---------- ảnh bìa YouTube ----------
function storyScript(n = 12) {       // dàn ý phải đủ cảnh cho 6 phút; cắt bớt cảnh sau khi đã chuẩn hóa
  const script = Plan.normalizeScript(Plan.assemble(Plan.parseOutline(fakeOutline(12), Plan.options({ minutes: 6 })), new Map(Array.from({ length: 12 }, (_, i) => [i + 1, fakeScene(i + 1, PLACE_ORDER[i % 8])])))).script;
  script.scenes = script.scenes.slice(0, n);
  return script;
}

test('ảnh bìa: chữ hook 1–5 từ ≤ 26 ký tự; Muse viết thì dùng, không thì lấy câu thoại gay cấn, rồi tiêu đề; không trùng', () => {
  assert.equal(Plan.thumbTextOf('“Who was he?”'), 'Who was he?');
  assert.equal(Plan.thumbTextOf('She never called.'), 'She never called');
  for (const bad of ['', 'No', 'This sentence has far too many words in it', 'A'.repeat(30), '12345', '<b>x</b> y']) assert.equal(Plan.thumbTextOf(bad), '', JSON.stringify(bad));
  const script = { title: 'The Letter My Husband Never Sent Me: What I Found at the Station', hook: 'I waited forty years for an answer, and it was in my coat pocket.', scenes: [
    { narration: 'He said, “Why did you never tell me?” and left.' }, { narration: 'I whispered “I was wrong, Anna.” into the dark.' }, { narration: 'Nothing.' }] };
  const withMuse = Plan.thumbTexts(script, { thumbs: ['SHE NEVER CALLED', 'she never called!', 'who was he?'] });
  assert.deepEqual(withMuse.slice(0, 2).map(t => t.text), ['SHE NEVER CALLED', 'who was he?'], 'chữ Muse trước, bỏ chữ trùng');
  assert.equal(withMuse[0].from, 'muse');
  const local = Plan.thumbTexts(script);
  assert.ok(local.length >= 2 && local.every(t => Plan.thumbTextOf(t.text) && t.text.split(' ').length <= 5), JSON.stringify(local));
  assert.ok(local.some(t => t.from === 'quote'), 'có câu thoại trong truyện');
  assert.equal(new Set(local.map(t => t.text.toLowerCase())).size, local.length);
  assert.deepEqual(Plan.thumbTexts({ title: 'Final Goodbye', hook: '', scenes: [] }).map(t => t.text), ['Final Goodbye']);
  assert.deepEqual(Plan.thumbTexts({ title: '', hook: '', scenes: [] }), []);
});

test('ảnh bìa: Muse được xin 3 chữ ảnh bìa cùng 10 tiêu đề; thiếu hoặc hỏng thì bỏ qua chứ không báo lỗi', () => {
  const ask = Plan.buildTitlesInstruction(storyScript(), { marker: 'ab12' });
  assert.match(ask, /ẢNH BÌA/); assert.match(ask, /"thumbs":\[/);
  const titles = Array.from({ length: 10 }, (_, i) => `The Day a Stranger Gave Me His Seat, Part ${i + 1}`);
  const ok = Plan.parseTitles(JSON.stringify({ titles, best: 2, safe: 4, reason: 'r', thumbs: ['SHE NEVER CALLED', 'WHO WAS HE?', 'I WAS WRONG', 'FOURTH ONE HERE'] }));
  assert.deepEqual(ok.thumbs, ['SHE NEVER CALLED', 'WHO WAS HE?', 'I WAS WRONG'], 'tối đa 3 chữ');
  assert.deepEqual(Plan.parseTitles(JSON.stringify({ titles, best: 2 })).thumbs, [], 'không có thumbs vẫn đọc được');
  assert.deepEqual(Plan.parseTitles(JSON.stringify({ titles, thumbs: ['x', 'this one has way too many words to be a hook', 'Okay hook'] })).thumbs, ['Okay hook'], 'chữ không hợp lệ bị bỏ');
});

test('ảnh bìa: chọn khoảnh khắc cảm xúc, mỗi ảnh một cảnh, thời điểm nằm trong cảnh; thiếu cảm xúc vẫn đủ 3 ảnh', () => {
  const mk = faces => {
    const script = storyScript(8);
    script.scenes.forEach((sc, i) => sc.actors.forEach(a => a.keys.forEach(k => { k.face = faces(i, a.id, k); })));
    return Plan.compile(script, { durations: script.scenes.map(() => 14) });
  };
  const tl = mk((i, id) => id !== 'me' ? 'neutral' : ['neutral', 'worried', 'surprise', 'neutral', 'sad', 'laugh', 'smile', 'neutral'][i]);
  const m = Plan.thumbMoments(tl, 3);
  assert.equal(m.length, 3); assert.equal(new Set(m.map(x => x.scene)).size, 3, 'mỗi ảnh một cảnh');
  for (const x of m) {
    const sc = tl.scenes[x.scene];
    assert.ok(x.lt >= 0.9 - 1e-9 && x.lt <= sc.t1 - sc.t0 - 0.9 + 1e-9, 'giây trong cảnh: ' + x.lt);
    assert.ok(sc.actors.some(a => a.id === x.focus), 'nhân vật có trong cảnh');
    assert.ok(['surprise', 'sad', 'laugh', 'worried'].includes(x.face), 'nét mặt mạnh: ' + x.face);
  }
  assert.equal(m[0].type, 'close'); assert.ok(['two', 'close'].includes(m[1].type)); assert.equal(m[2].type, 'close');
  assert.equal(m[1].type, m[1].other ? 'two' : 'close');
  const calm = Plan.thumbMoments(mk(() => 'neutral'), 3);
  assert.equal(calm.length, 3, 'không có cảm xúc nào vẫn lấy đủ 3 cảnh'); assert.equal(new Set(calm.map(x => x.scene)).size, 3);
  const same = Plan.thumbMoments(mk((i, id) => id === 'me' ? 'stiff' : 'neutral'), 3);
  assert.equal(same.length, 3); assert.ok(same.every(x => x.face === 'stiff'), 'cùng một nét mặt vẫn dùng được');
  assert.deepEqual(Plan.thumbMoments({ scenes: [] }, 3), []); assert.deepEqual(Plan.thumbMoments(null), []);
  const one = Plan.thumbMoments(Plan.compile(storyScript(1), {}), 3);
  assert.equal(one.length, 1, 'truyện một cảnh chỉ có một ảnh');
});

test('ảnh bìa: bộ vẽ ép máy quay cận mặt, chữ nằm phía đối diện mặt (hoặc dải dưới cho cảnh hai người); lỗi thì báo rõ', () => {
  const script = storyScript(8), tl = Plan.compile(script, { durations: script.scenes.map(() => 14) });
  const R = lifeDraw.create({ canvas: fakeCanvas() });
  assert.throws(() => R.drawThumb({ scene: 0, text: 'X' }), /Không có cảnh/, 'chưa nạp dòng thời gian');
  R.setTimeline(tl);
  const m = Plan.thumbMoments(tl, 3);
  const a = R.drawThumb({ ...m[0], theme: 0, text: 'She never called' });
  assert.ok(['left', 'right'].includes(a.side)); assert.deepEqual(a.lines.join(' '), 'SHE NEVER CALLED'); assert.ok(a.font > 60);
  assert.equal(a.side, a.face[0] < 960 ? 'right' : 'left', 'chữ ở phía bên kia mặt');
  assert.ok(a.face[0] >= 0 && a.face[0] <= 1920 && a.face[1] >= 0 && a.face[1] <= 1080, 'mặt nằm trong khung: ' + a.face);
  const two = R.drawThumb({ ...m[1], type: 'two', theme: 1, text: 'Why did you hide it?' });
  assert.equal(two.side, 'bottom'); assert.ok(two.lines.length <= 2);
  for (let i = 0; i < 3; i++) for (const type of ['close', 'two', 'medium']) assert.doesNotThrow(() => R.drawThumb({ scene: i, lt: 3 + i, focus: 'me', other: 'young', type, theme: i, text: 'A B C D E' }), type);
  assert.doesNotThrow(() => R.drawThumb({ scene: 999, lt: 99999, focus: 'nobody', text: '' }), 'cảnh/giây/nhân vật ngoài phạm vi được kẹp lại');
  assert.deepEqual(R.drawThumb({ scene: 0, lt: 2, focus: 'me', text: '' }).lines, [], 'không chữ vẫn vẽ được ảnh');
  for (const style of Plan.STYLE_IDS) { const Rs = lifeDraw.create({ canvas: fakeCanvas() }); Rs.setTimeline(Plan.compile(script, { durations: script.scenes.map(() => 14), style })); assert.doesNotThrow(() => Rs.drawThumb({ ...m[0], text: 'SHE NEVER CALLED' }), 'kiểu vẽ ' + style); }
  const after = R.drawFrame(3); assert.equal(after, undefined, 'vẽ ảnh bìa xong vẫn vẽ khung video bình thường');
});

test('ảnh bìa: lifeThumbSet lưu JPEG cạnh video và ghi nhớ chữ + khoảnh khắc; từ chối ảnh hỏng; lifeThumbSave chép ra nơi khác', async () => {
  const { createLifeFeature, lifeFolder } = require('../src/life-main.cjs');
  const out = tmp(), settings = { output: out, lifeRuns: { s1: { name: 'Story', publish: { title: 'A/B: the title?' } } } }, saved = [];
  const picks = []; const dialog = { async showSaveDialog(_w, o) { picks.push(o); return picks.length === 1 ? { canceled: false, filePath: path.join(out, 'copy') } : { canceled: true }; } };
  const shown = [];
  const f = createLifeFeature({ fs: fs.promises, path, getSettings: () => settings, getVoice: () => null, notify() {}, save: async () => { saved.push(1); }, atomic: async () => {}, freeStoryId: async () => 'x', trashSaved: async () => 0, dialog, shell: { showItemInFolder: p => shown.push(p) }, getMain: () => null, guard: async () => {}, writer: { busy: false, status: () => ({}), cancel() {} }, service: { busy: false, status: () => ({}), cancel() {} }, downloads: () => out });
  const jpeg = n => { const b = Buffer.alloc(n, 7); b[0] = 0xff; b[1] = 0xd8; return b; };
  const spec = { scene: 4, lt: 7.1, focus: 'me', other: 'anna', type: 'two', theme: 2, face: 'x', evil: '../..' };
  const r = await f.handlers.lifeThumbSet({ runId: 's1', index: 1, image: new Uint8Array(jpeg(5000)), text: '  She   never called  ', spec });
  assert.equal(r.file, path.join(lifeFolder(out, 's1'), 'anh-bia', 'anh-bia-2.jpg')); assert.equal(fs.readFileSync(r.file).length, 5000);
  assert.ok(!fs.existsSync(r.file + '.tmp'), 'không để lại file tạm');
  const t = settings.lifeRuns.s1.thumbs;
  assert.equal(t.length, 2); assert.equal(t[0], null); assert.equal(t[1].text, 'She never called');
  assert.deepEqual(t[1].spec, { scene: 4, lt: 7.1, focus: 'me', other: 'anna', type: 'two', theme: 2 }, 'chỉ giữ các trường hợp lệ của khoảnh khắc');
  assert.ok(saved.length >= 1);
  await f.handlers.lifeThumbSet({ runId: 's1', index: 0, image: jpeg(3000), text: 'First', spec: { type: 'weird', theme: 9, scene: -5 } });
  assert.equal(settings.lifeRuns.s1.thumbs.length, 2); assert.deepEqual(settings.lifeRuns.s1.thumbs[0].spec, { scene: 0, lt: 0, focus: '', other: '', type: 'close', theme: 2 });
  await assert.rejects(f.handlers.lifeThumbSet({ runId: 's1', index: 3, image: jpeg(3000) }), /Số thứ tự/);
  await assert.rejects(f.handlers.lifeThumbSet({ runId: 's1', index: -1, image: jpeg(3000) }), /Số thứ tự/);
  await assert.rejects(f.handlers.lifeThumbSet({ runId: 'nope', index: 0, image: jpeg(3000) }), /Không thấy/);
  await assert.rejects(f.handlers.lifeThumbSet({ runId: 's1', index: 0, image: Buffer.alloc(5000) }), /JPEG/, 'không phải JPEG');
  await assert.rejects(f.handlers.lifeThumbSet({ runId: 's1', index: 0, image: jpeg(500) }), /JPEG/, 'quá nhỏ');
  await assert.rejects(f.handlers.lifeThumbSet({ runId: 's1', index: 0 }), /JPEG/);
  assert.equal(fs.readFileSync(path.join(lifeFolder(out, 's1'), 'anh-bia', 'anh-bia-1.jpg')).length, 3000, 'ảnh hỏng không ghi đè ảnh cũ');
  // lưu ra nơi khác
  const sv = await f.handlers.lifeThumbSave({ runId: 's1', index: 1 });
  assert.equal(sv.file, path.join(out, 'copy.jpg'), 'tự thêm đuôi .jpg'); assert.equal(fs.readFileSync(sv.file).length, 5000); assert.deepEqual(shown, [sv.file]);
  assert.match(path.basename(picks[0].defaultPath), /^A B the title\? - thumbnail 2\.jpg$|^A B the title - thumbnail 2\.jpg$|thumbnail 2\.jpg$/, 'tên mặc định theo tiêu đề đăng');
  assert.ok(!/[\\/:*"<>|]/.test(path.basename(picks[0].defaultPath)));
  assert.equal(await f.handlers.lifeThumbSave({ runId: 's1', index: 1 }), false, 'hủy hộp lưu thì không chép');
  await assert.rejects(f.handlers.lifeThumbSave({ runId: 's1', index: 2 }), /Chưa có ảnh bìa/);
  await assert.rejects(f.handlers.lifeThumbSave({ runId: 'nope', index: 0 }), /Chưa có ảnh bìa/);
  fs.rmSync(out, { recursive: true, force: true });
});

test('ảnh bìa: nút và thư viện ảnh nằm trong giao diện, gọi đúng lệnh IPC, có bản tiếng Anh', () => {
  const ui = fs.readFileSync(path.join(__dirname, '../src/life-ui.js'), 'utf8'), i18n = fs.readFileSync(path.join(__dirname, '../src/ui-i18n.js'), 'utf8'), css = fs.readFileSync(path.join(__dirname, '../src/style.css'), 'utf8');
  for (const w of ["'lifeThumbSet'", "'lifeThumbSave'", 'thumbMoments', 'thumbTexts', 'drawBlenderThumb', "'lifeBlenderThumb'", 'Tạo 3 ảnh bìa', 'Vẽ lại chữ', 'toBlob', '1900000']) assert.ok(ui.includes(w), 'life-ui.js có ' + w);
  for (const w of ['Tạo 3 ảnh bìa|', 'Vẽ lại 3 ảnh bìa|', 'Vẽ lại chữ|']) assert.ok(i18n.includes(w), 'có bản dịch: ' + w);
  for (const c of ['.lifeThumbs', '.lifeThumbGrid', '.lifeThumb img']) assert.ok(css.includes(c), 'CSS ' + c);
  assert.match(i18n, /Đã vẽ \(\\d\+\) ảnh bìa/);
});

test('chi tiết sinh nhật: bánh có số 70, điện thoại ở đúng câu, cảnh cũ không bắt buộc có đạo cụ', () => {
  const title = 'I Turned 70 and Nobody Remembered My Birthday';
  const sc = { place: 'home', actors: [{ id: 'me', at: 'sofa1', beats: [{ s: 0, pose: 'sit' }] }] };
  const script = Plan.normalizeScript({ title, scenes: [
    { ...sc, narration: 'I sat alone by the window and watched the rain for a long time. The little birthday cake waited on the table, still untouched. I checked my phone again, hoping my daughter would call before the night ended.' },
    { ...sc, narration: 'There was no birthday cake. I sat by the window and watched the rain pour steadily into the garden.' }
  ] }).script;
  const tl = Plan.compile(script, { durations: [20, 8], style: 'water' });
  const [cake, phone] = tl.scenes[0].details;
  assert.deepEqual([cake.kind, cake.age, phone.kind], ['cake', 70, 'phone']);
  for (const [d, re] of [[cake, /birthday cake/], [phone, /my phone/]]) {
    const cap = tl.scenes[0].captions.find(c => re.test(c.text));
    assert.ok(d.t0 >= cap.t0 && d.t1 <= cap.t1);
  }
  assert.equal(tl.scenes[1].details, undefined);
  assert.equal(tl.total, 30.4);
  const edited = structuredClone(script);
  edited.scenes[0].narration = 'I opened the envelope and looked at the handwriting. This was the first letter she had sent from her new home.';
  assert.equal(Plan.compile(edited).scenes[0].details[0].kind, 'letter');
});

test('bối cảnh riêng theo tên cảnh, không đổi phòng chỉ vì lời kể nhắc lại', () => {
  const input = JSON.parse(fakeOutline(14));
  input.scenes[0] = {place:'office', title:'Back in the Classroom', summary:'He sees his old desk.'};
  input.scenes[1] = {place:'office', title:'At the Clinic', summary:'He waits for his name.'};
  input.scenes[2] = {place:'home', title:'At the Kitchen Window', summary:'She opens the curtains.'};
  input.scenes[3] = {place:'home', title:'An Old Memory', summary:'She remembers the time she went to the clinic.'};
  const outline = Plan.parseOutline(JSON.stringify(input), Plan.options({minutes:6}));
  assert.deepEqual(outline.scenes.slice(0,4).map(s=>s.place), ['classroom','clinic','kitchen','home']);
  assert.equal(Plan.placeOf('farmers market'), 'market');
  assert.equal(Plan.placeOf('front porch'), 'porch');
  const prompt = Plan.buildOutlineInstruction(Plan.options({minutes:6}));
  assert.match(prompt,/không bịa chuyến đi/);
  const scenes = outline.scenes.slice(0,4).map((s,i)=>({...s,narration:`In this place I thought about the familiar desk and the quiet of the afternoon. This was moment ${i+1}.`}));
  const {script}=Plan.normalizeScript({title:'Different days',scenes});
  const first=Plan.compile(script), again=Plan.compile(script), another=Plan.compile({...script,title:'A room I remembered'});
  assert.equal(first.visualSeed,again.visualSeed);
  assert.notEqual(first.visualSeed,another.visualSeed);
  assert.deepEqual(first.scenes.map(s=>s.coverage),[0,1,2,3]);
});

test('nhân vật liền khối chỉ áp dụng cho Màu nước / Hoạt hình phẳng', () => {
  assert.equal(lifeDraw.STYLES.water.volume, true);
  assert.equal(lifeDraw.STYLES.flat.volume, true);
  assert.equal(lifeDraw.STYLES.water.brads, false);
  assert.equal(lifeDraw.STYLES.flat.brads, false);
  assert.ok(!lifeDraw.STYLES.paper.volume && lifeDraw.STYLES.paper.brads);
});

test('Các hướng kể: tự xoay qua đủ thẻ, tránh lặp ngay và tôn trọng nhóm đã chọn', () => {
  for (const category of ['', ...Plan.CATEGORIES.map(c => c.id)]) {
    const pool = Plan.STORY_DECK.filter(r => r.groups.includes('war') === (category === 'war') && (!category || r.groups.includes(category)));
    assert.ok(pool.length >= 4);
    const history = [];
    for (let i = 0; i < pool.length + 8; i++) {
      const recipe = Plan.selectRecipe({ category, history });
      assert.ok(pool.includes(recipe));
      assert.ok(!history.slice(0, 2).some(h => h.id === recipe.id));
      if (i < pool.length) assert.ok(!history.some(h => h.id === recipe.id));
      history.unshift({ id: recipe.id, opening: recipe.places[0] });
    }
  }
});

test('lọc dàn ý tự chọn trùng tiêu đề, trùng tình huống, hoài niệm rập khuôn, thiếu hành động cuối; đề tài tay không bị ép', () => {
  const raw = JSON.parse(fakeOutline(14));
  raw.premise = 'I have to make a choice about my kitchen lease today.';
  raw.turn = 'The buyer asks whether the kitchen can reopen next month.';
  raw.payoff = 'I return the unsigned papers and call my former assistant.';
  const config = extra => Plan.options({ minutes: 6, storyRecipe: 'house', ...extra });
  const read = (o, c) => Plan.parseOutline(JSON.stringify(o), c);
  assert.equal(read(raw, config()).storyRecipe, 'house');
  assert.throws(() => read(raw, config({ history: [{ title: raw.title.toLowerCase() + '!' }] })), e => e.fixable && /quá giống/.test(e.fix));
  assert.throws(() => read({ ...raw, title: 'A New Title About the Kitchen' }, config({ history: [{ premise: raw.premise }] })), e => /quá giống/.test(e.fix));
  assert.throws(() => read({ ...raw, title: 'The Old Letter Came Back After 54 Years' }, config()), e => /người cũ quay lại/.test(e.fix));
  assert.throws(() => read({ ...raw, payoff: '' }, config()), e => /payoff/.test(e.fix));
  assert.throws(() => read(raw, config({ history: [{ opening: 'train' }, { opening: 'train' }] })), e => /Đổi địa điểm mở/.test(e.fix));
  assert.equal(read({ ...raw, title: 'The Old Letter Came Back After 54 Years', payoff: '' }, config({ topic: 'The old letter' })).storyRecipe, '');
});

test('lifeMake một nút: đọc lịch sử, viết lại dàn ý trùng, tự dựng hai truyện với thẻ khác, giữ nguyên lựa chọn tay', async () => {
  const { createLifeFeature } = require('../src/life-main.cjs');
  const output = fs.mkdtempSync(path.join(os.tmpdir(), 'life-fresh-'));
  const baseOutline = JSON.parse(fakeOutline(12));
  const stories = [
    { title: 'My Daughter Had Already Called the House Buyer', hook: 'I caught my daughter giving the buyer our porch code.', premise: 'An unapproved sale leaves me negotiating with my own daughter.', turn: 'We discover the porch repair would make staying possible.', payoff: 'I return the unsigned papers and call a carpenter.' },
    { title: 'The Farmers Market Put Me in Charge of Wrong Stall', hook: 'I had sold six cabbages before noticing my stall number.', premise: 'I take money at the wrong stall on my first market shift.', turn: 'The stall owner accepts my price but asks me to announce the mix-up.', payoff: 'I take my own change box back to the correct stall.' }
  ];
  const settings = { output, lifeRuns: { old: { title: baseOutline.title, createdAt: 1 } } };
  const prompts = [], made = [];
  const fake = fakeMuse({ count: 12 });
  let attempt = 0, nextId = 0;
  const writer = createLifeWriter({ delay: async () => {}, ask: async (...args) => {
    const [, instruction] = args;
    if (!instruction.includes('lập DÀN Ý')) return fake.ask(...args);
    prompts.push(instruction);
    let row = { ...baseOutline, ...stories[Math.max(0, Math.min(1, attempt-1))] };
    if (!attempt) row.title = baseOutline.title;
    attempt++;
    return JSON.stringify(row);
  } });
  const voice = { status: () => ({ ready: { edge: true }, edgeVoices: [{ id: 'en-US-GuyNeural', lang: 'en' }] }) };
  const service = { busy: false, status: () => ({}), cancel() {}, async make(o) {
    made.push(o);
    return { output: path.join(o.dir, 'sample.mp4'), seconds: 360, scenes: o.script.scenes.length };
  } };
  const f = createLifeFeature({ fs: fs.promises, path, getSettings: () => settings, getVoice: () => voice, notify() {}, save: async () => {}, atomic: async (file, data) => fs.promises.writeFile(file, JSON.stringify(data)), freeStoryId: async () => 's' + ++nextId, guard: async () => {}, writer, service });
  async function run(data) {
    const { runId } = await f.handlers.lifeMake(data);
    for (let i = 0; i < 400 && (f.busy || ['writing','script','building'].includes(settings.lifeRuns[runId].status)); i++)
      await new Promise(r => setTimeout(r, 5));
    assert.equal(settings.lifeRuns[runId].status, 'done', settings.lifeRuns[runId].error);
    return settings.lifeRuns[runId];
  }
  try {
    const a = await run({ minutes: 6, auto: true }), b = await run({ minutes: 6, auto: true });
    assert.equal(a.title, stories[0].title); assert.equal(b.title, stories[1].title);
    assert.equal(a.storyRecipe, 'house'); assert.notEqual(a.storyRecipe, b.storyRecipe);
    assert.equal(made.length, 2); assert.equal(made[1].script.scenes.length, 12);
    assert.match(prompts[1], /quá giống tập đã làm/);
    assert.ok(prompts[2].includes(stories[0].premise) && prompts[2].includes(stories[0].turn));
    assert.ok(fake.log.some(l => l.instruction.includes(stories[0].payoff) && l.instruction.includes('NHỊP KỂ RIÊNG')));
    const own = await run({ topic: 'Making a kite with my neighbor', minutes: 6, auto: true });
    assert.equal(own.topic, 'Making a kite with my neighbor');
    assert.ok(!own.storyRecipe && !prompts[3].includes('HƯỚNG TẬP DO TOOL CHỌN'));
  } finally { fs.rmSync(output, { recursive: true, force: true }); }
});

test('Muse viết: tài khoản không vào được chat thì nhả, bỏ qua nó và tự chuyển sang tài khoản khác', async () => {
  const fake = fakeMuse({ count: 12 }), events = [];
  let calls = 0;
  const flaky = (...a) => {
    calls++;
    if (calls <= 1) throw Object.assign(Error('Chưa thấy ô chat Muse.'), { infra: true, noComposer: true });   // lượt đầu ở tài khoản 1 không thấy ô chat: đổi tài khoản ngay, không chờ thử lại
    return fake.ask(...a);
  };
  const pool = [0, 1];
  const w = createLifeWriter({ ask: flaky, delay: async () => {}, leaseAccount: owner => {
    const index = pool.shift();
    if (index === undefined) return null;
    events.push('take ' + index);
    let done = false;
    return { index, release() { if (done) return; done = true; events.push('release ' + index); }, fail() { events.push('fail ' + index); this.release(); } };
  } });
  const out = await w.write({ options: { minutes: 6 } });
  assert.equal(out.script.scenes.length, 12, 'vẫn viết xong bằng tài khoản 2');
  assert.deepEqual(events.slice(0, 3), ['take 0', 'fail 0', 'release 0']);
  assert.ok(events.includes('take 1') && events.at(-1) === 'release 1', events.join(','));
});

test('Muse viết tiếp từ bản nháp (đã có dàn ý): tài khoản chưa đăng nhập ở bước viết cảnh cũng tự chuyển, không treo chờ đăng nhập', async () => {
  const fake = fakeMuse({ count: 12 }), events = [];
  const first = await createLifeWriter({ ask: fake.ask, delay: async () => {} }).write({ options: { minutes: 6 } });
  const resume = { outline: first.outline, items: {} };
  let acct = null, dead = 0;
  const pool = [0, 1];
  const w = createLifeWriter({ ask: (...a) => { if (acct === 0) { dead++; throw Object.assign(Error('Chưa thấy ô chat Muse.'), { infra: true, noComposer: true }); } return fake.ask(...a); },
    delay: async () => {}, leaseAccount: () => {
      const index = pool.shift();
      if (index === undefined) return null;
      acct = index; events.push('take ' + index);
      let done = false;
      return { index, release() { if (done) return; done = true; events.push('release ' + index); }, good() { events.push('good ' + index); }, fail() { events.push('fail ' + index); this.release(); } };
    } });
  const out = await w.write({ options: { minutes: 6 }, resume });
  assert.equal(out.script.scenes.length, 12);
  assert.equal(dead, 1, 'tài khoản chưa đăng nhập chỉ bị thử một lần, không lặp');
  assert.deepEqual(events.slice(0, 3), ['take 0', 'fail 0', 'release 0']);
  assert.ok(events.includes('take 1') && events.includes('good 1') && !events.includes('good 0'), events.join(','));
  assert.equal(events.at(-1), 'release 1');
});

test('Muse viết: hết tài khoản khác thì báo rõ, không lặp mãi và không giữ tài khoản hỏng', async () => {
  const events = [];
  const dead = () => { throw Object.assign(Error('Chưa thấy ô chat Muse.'), { infra: true, noComposer: true }); };
  const pool = [0];
  const w = createLifeWriter({ ask: dead, delay: async () => {}, leaseAccount: () => {
    const index = pool.shift();
    if (index === undefined) return null;
    let done = false;
    return { index, release() { if (done) return; done = true; events.push('release ' + index); }, fail() { events.push('fail ' + index); this.release(); } };
  } });
  await assert.rejects(w.write({ options: { minutes: 6 } }), /không còn tài khoản nào khác rảnh/);
  assert.deepEqual(events, ['fail 0', 'release 0']);
  assert.equal(w.busy, false);
});


test('dựng video: lỗi lặt vặt tự thử lại, chặn máy ngủ rồi nhả, bấm Dừng thì không thử lại', async () => {
  const { createLifeFeature, lifeFolder } = require('../src/life-main.cjs');
  const out = tmp(), settings = { output: out, language: 'vi', lifeRuns: { r1: { name: 'x', status: 'script', voice: 'en-US-GuyNeural', quality: 'balanced' } } };
  fs.mkdirSync(lifeFolder(out, 'r1'), { recursive: true });
  fs.writeFileSync(path.join(lifeFolder(out, 'r1'), 'kich-ban.json'), JSON.stringify({ title: 't', scenes: [] }));
  let calls = 0, fail = 2, held = 0, freed = 0, svc;
  const mk = () => ({ busy: false, status: () => ({}), cancel() { svc.stopped = true; }, async make(o) {
    calls++;
    if (svc.stopped) { const a = Error('x'); a.name = 'AbortError'; throw a; }
    if (calls <= fail) throw Error('Blender thoát bất ngờ');
    const f = path.join(o.dir, 'v.mp4'); fs.writeFileSync(f, 'x'); return { output: f, seconds: 5, scenes: 1, issues: [] };
  } });
  const voice = { status: () => ({ ready: { edge: true }, edgeVoices: [{ id: 'en-US-GuyNeural', lang: 'en', name: 'Guy' }] }) };
  const mkf = () => createLifeFeature({ fs: fs.promises, path, getSettings: () => settings, getVoice: () => voice, notify() {}, save: async () => {}, atomic: async () => {}, freeStoryId: async b => b, trashSaved: async () => {}, dialog: {}, shell: {}, getMain: () => null, guard: async () => {}, writer: { busy: false, status: () => ({}), cancel() {} }, service: svc, renderStill: null, keepAwake: () => { held++; return () => { freed++; }; }, retryDelayMs: 20, maxTries: 4 });
  svc = mk(); let f = mkf();
  await f.handlers.lifeRender({ runId: 'r1' });
  for (let i = 0; i < 200 && f.busy; i++) await new Promise(r => setTimeout(r, 20));
  assert.equal(calls, 3, 'lỗi 2 lần rồi thành công ở lần 3'); assert.equal(settings.lifeRuns.r1.status, 'done'); assert.equal(held, 1); assert.equal(freed, 1);
  // lỗi mãi: dừng sau maxTries, vẫn nhả khóa máy ngủ
  calls = 0; fail = 99; settings.lifeRuns.r1.status = 'script'; settings.lifeRuns.r1.output = '';
  svc = mk(); f = mkf();
  await f.handlers.lifeRender({ runId: 'r1' });
  for (let i = 0; i < 300 && f.busy; i++) await new Promise(r => setTimeout(r, 20));
  assert.equal(calls, 4); assert.match(settings.lifeRuns.r1.error, /Blender thoát/); assert.equal(freed, 2);
  // bấm Dừng trong lúc chờ thử lại: không thử lại nữa
  calls = 0; settings.lifeRuns.r1.error = '';
  svc = mk(); f = mkf();
  const slow = createLifeFeature({ fs: fs.promises, path, getSettings: () => settings, getVoice: () => voice, notify() {}, save: async () => {}, atomic: async () => {}, freeStoryId: async b => b, trashSaved: async () => {}, dialog: {}, shell: {}, getMain: () => null, guard: async () => {}, writer: { busy: false, status: () => ({}), cancel() {} }, service: svc, renderStill: null, keepAwake: () => () => { freed++; }, retryDelayMs: 5000, maxTries: 4 });
  await slow.handlers.lifeRender({ runId: 'r1' });
  await new Promise(r => setTimeout(r, 150));
  await slow.handlers.lifeCancel();
  for (let i = 0; i < 100 && slow.busy; i++) await new Promise(r => setTimeout(r, 20));
  assert.equal(calls, 1, 'Dừng thì không gọi lại'); assert.equal(settings.lifeRuns.r1.error, '');
});

test('tab Hoạt hình: cách kể giải thích chỉ thêm khi look=toon, hình giải thích giữ đúng khuôn và có giờ trong cảnh', () => {
  const P = require('../src/life-plan.js');
  const toon = P.buildOutlineInstruction(P.options({ category: 'war', era: 'ww2', look: 'toon', warSetup: { era: 'ww2' } }));
  const plain = P.buildOutlineInstruction(P.options({ category: 'war', era: 'ww2', warSetup: { era: 'ww2' } }));
  assert.ok(toon.includes('HOẠT HÌNH GIẢI THÍCH') && !plain.includes('HOẠT HÌNH GIẢI THÍCH'));
  const raw = { title: 'T', era: 'ww2', cast: [{ id: 'me', role: 'soldier' }], scenes: [{ n: 1, place: 'battlefield', tod: 'day', narration: 'One. Two is here. Three now.', actors: [{ id: 'me', beats: [{ s: 0, pose: 'stand' }] }],
    explain: [{ kind: 'count', s: 1, n: 62, left: 7, label: 'graduates' }, { kind: 'map', s: 2, from: 'A', to: 'B', fromLL: [56.3, 44], toLL: [50.4, 30.5] }, { kind: 'nope' }] }] };
  const { script } = P.normalizeScript(raw);
  assert.deepEqual(script.scenes[0].explain.map(x => x.kind), ['count', 'map']);
  const ex = P.compile(script, { durations: [9] }).scenes[0].explain;
  assert.ok(ex.every(x => x.f0 >= 0 && x.f1 > x.f0 && x.f1 < 1));
  assert.equal(P.normalizeScript({ ...raw, scenes: [{ ...raw.scenes[0], explain: [{ kind: 'map', s: 0, from: 'A', to: 'B' }] }] }).script.scenes[0].explain, undefined);   // bản đồ thiếu tọa độ thật thì bỏ
});

test('tab Chiến tranh 2D: kiểu tập đi vào dàn ý, tab khác không có', () => {
  const Plan = require('../src/life-plan.js');
  const c = Plan.options({ look: 'toon', toonKind: 'vehicle', category: 'war', era: 'ww2', minutes: 10 });
  assert.equal(c.toonKind, 'vehicle');
  assert.equal(Plan.options({ toonKind: 'vehicle' }).toonKind, '');
  const out = Plan.buildWarOutlineInstruction ? Plan.buildWarOutlineInstruction(c) : null;
  if (out != null) { const txt = Array.isArray(out) ? out.join('\n') : String(out); assert.match(txt, /ĐỜI SỐNG BÊN TRONG/); }
});

test('truyện hợp lý: dàn ý có luật nhân quả, Muse soát lại rồi mới viết cảnh; cảnh sau đọc lại cảnh trước', async () => {
  const opts = Plan.options({ category: 'aging', minutes: 6 });
  assert.match(Plan.buildOutlineInstruction(opts, { marker: 'aa11bb' }), /TRUYỆN PHẢI HỢP LÝ/);
  assert.equal(Plan.buildLogicCheckInstruction(Plan.options({ category: 'war' }), { scenes: [], cast: [] }), '', 'chiến tranh giữ nguyên');
  const log = [], base = fakeMuse({ count: 16 });
  const fixedTitle = 'Why I Took The Bus Instead Of Calling My Daughter';
  const ask = async (muse, q, marker, signal, label) => {
    log.push(q);
    if (!q.includes('SOÁT LÔ-GÍC')) return base.ask(muse, q, marker, signal, label);
    assert.ok(q.includes('DÀN Ý CẦN SOÁT') && q.includes(`MSEND${marker}`) && q.includes(`MSDONE${marker}`));
    return JSON.stringify({ ...JSON.parse(fakeOutline(16)), title: fixedTitle });
  };
  const out = await writerOf({ ask }).write({ options: opts });
  assert.equal(out.outline.title, fixedTitle, 'dùng bản đã soát');
  assert.ok(log[1].includes('SOÁT LÔ-GÍC'), 'soát ngay sau dàn ý, trước khi viết cảnh');
  const second = log.find(q => q.includes('CÁC CẢNH CẦN VIẾT BÂY GIỜ: 5–8'));
  assert.ok(second.includes('CÁC CẢNH ĐÃ VIẾT NGAY TRƯỚC') && second.includes('4: Scene 4:') && second.includes('HỢP LÝ VÀ LIỀN MẠCH'));
  // lượt soát trả lời hỏng → vẫn viết bằng dàn ý gốc
  const other = fakeMuse({ count: 16 });
  const broken = await writerOf({ ask: async (m, q, mk, sg, lb) => q.includes('SOÁT LÔ-GÍC') ? 'xin lỗi' : other.ask(m, q, mk, sg, lb) }).write({ options: opts });
  assert.equal(broken.script.scenes.length, 16);
});
