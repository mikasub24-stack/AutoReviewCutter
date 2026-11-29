// Chế độ «Khí tài đối đầu» của tab So sánh song song: lời nhắc riêng, điểm theo hạng mục, hình thực tế (không người que), an toàn, đăng video.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const P = require('../src/pair-plan.js');
const { createPairWriter } = require('../src/pair-write.cjs');
const { fakeMuse } = require('./fixtures/pair-fake-muse.cjs');
const Render = require('../src/pair-render.cjs');
const Hud = require('../src/pair-hud.js');
const { spawnSync } = require('node:child_process');

const GEAR_CAST = 'LEFT: a grey single-engine stealth fighter jet with a diamond-shaped intake, low-visibility roundels; RIGHT: a twin-engine light-grey stealth fighter with angled tails and large flaps; one jet each.';
// Hạng mục: [nhãn, giá trị trái, giá trị phải, bên hơn]; mốc 1 = giới thiệu, mốc cuối = tổng kết.
const GEAR_ROWS = [['SPEED', '1.910 km/h', '2.430 km/h', 'R'], ['RANGE', '2.200 km', '1.800 km', 'L'], ['CEILING', '15.000 m', '20.000 m', 'R'], ['COST', '$80 million', '$90 million', 'L'], ['CREW', '1', '1', '=']];
function gearArc(total) {
  return Array.from({ length: total }, (_, i) => {
    const n = i + 1;
    if (n === 1) return `${n} | YEAR | Both entered service in the 2010s. | 2015 | 2020 | -`;
    if (n === total) return `${n} | VERDICT | Each jet fits a different mission. | - | - | -`;
    const [label, l, r, w] = GEAR_ROWS[(n - 2) % GEAR_ROWS.length];
    return `${n} | ${label}${n > GEAR_ROWS.length + 1 ? ' ' + n : ''} | Round ${n}: how the two jets differ here. | ${l} | ${r} | ${w}`;
  });
}
function gearBible(total = 7, { topic = 'F-35 vs Su-57' } = {}) {
  return ['TITLE: ' + topic, 'LEFT LABEL: f-35', 'RIGHT LABEL: su-57', 'EQUIPMENT: ' + GEAR_CAST, 'LESSONS:', '- Each jet fits a different mission', '- Price matters as much as speed', 'CLOSING: Which would you pick?', 'ARC:', ...gearArc(total), 'MSDONEabc123'].join('\n');
}

test('khí tài: tùy chọn mặc định là «đời sống», chế độ lạ rơi về mặc định, có 12 cặp gợi ý đủ nhãn', () => {
  assert.equal(P.options({}).mode, 'life');
  assert.equal(P.options({ mode: 'gear' }).mode, 'gear');
  assert.equal(P.options({ mode: 'weird' }).mode, 'life');
  assert.deepEqual(P.MODES, ['life', 'gear']);
  assert.equal(P.GEAR_TOPICS.length, 12);
  for (const t of P.GEAR_TOPICS) for (const l of ['en', 'vi']) {
    const x = P.gearPreset(t.id, l);
    assert.ok(x.topic && x.left && x.right && x.left !== x.right, t.id + l);
    assert.ok(x.left.length <= P.limits('en').label && x.right.length <= P.limits('en').label, 'nhãn trong giới hạn ' + t.id);
  }
  assert.equal(P.gearPreset('f35_su57', 'vi').meter, 'THÔNG SỐ'); assert.equal(P.gearPreset('f35_su57', 'en').meter, 'SPECS'); assert.equal(P.gearPreset('f35_su57', 'de').meter, '', 'ngôn ngữ khác: để Muse tự viết tên cột');
  assert.equal(new Set(P.GEAR_TOPICS.map(t => t.id)).size, 12);
});

test('khí tài: lời nhắc hồ sơ đòi THÔNG SỐ THẬT (giá trị + đơn vị + bên hơn), không còn điểm 0-100 hay %; chế độ đời sống không đổi', () => {
  const gear = P.buildBibleInstruction({ mode: 'gear', topic: 'F-35 vs Su-57', lang: 'en', minutes: 1 }, { marker: 'x1' });
  for (const re of [/KHÍ TÀI ĐỐI ĐẦU/, /CÔNG KHAI/, /HẠNG MỤC/, /không bịa số|KHÔNG bịa số/i, /KHÔNG cảnh chiến sự/, /THÔNG SỐ THẬT, KHÔNG PHẢI ĐIỂM/, /ĐƠN VỊ/, /CÙNG MỘT ĐƠN VỊ/, /giá trị trái \+ đơn vị/, /<L \/ R \/ = \/ ->/, /NĂM TRANG BỊ/, /tự đếm số hạng mục/, /KHÍ TÀI: <ENGLISH/, /F-35 vs Su-57/, /MSENDx1/]) assert.match(gear, re, String(re));
  assert.doesNotMatch(gear, /người que|CONFIDENCE|Mốc 1 cả hai bên đều 100|điểm trái 0-100|CHỈ SỐ|ĐIỂM 0–100/);
  const auto = P.buildBibleInstruction({ mode: 'gear', lang: 'vi', avoid: ['F-35 vs Su-57'] }, {});
  assert.match(auto, /TỰ CHỌN một cặp khí tài/); assert.match(auto, /TRÁNH các cặp/);
  const life = P.buildBibleInstruction({ topic: 'x', lang: 'en' }, {});
  assert.match(life, /cùng một nhân vật, hai con đường/); assert.doesNotMatch(life, /KHÍ TÀI/); assert.match(life, /CHỈ SỐ/);
  const part = P.buildPartInstruction({ mode: 'gear', lang: 'en', minutes: 1 }, { title: 'T', left: 'A', right: 'B', meter: 'SPECS', cast: GEAR_CAST, arc: [{ number: 1, label: 'YEAR', summary: 's', leftValue: '2015', rightValue: '2020', winner: '-' }, { number: 2, label: 'SPEED', summary: 's', leftValue: '1.910 km/h', rightValue: '2.430 km/h', winner: 'R' }] }, { range: [1, 2], marker: 'p1' });
  assert.match(part, /KHÍ TÀI ĐỐI ĐẦU/); assert.match(part, /đứng cạnh nhau/); assert.match(part, /KHÔNG cảnh chiến sự/); assert.match(part, /đủ 2 dòng/);
  assert.match(part, /2 \| SPEED \| s \| 1\.910 km\/h \| 2\.430 km\/h \| R/, 'dàn ý của mốc có giá trị và bên hơn để Muse đọc đúng số');
  assert.match(part, /KHÔNG đổi con số/); assert.match(part, /<số> \| <HẠNG MỤC> \| <PHỤ ĐỀ> \| <LỜI ĐỌC> \| <KHUNG: ENGLISH> \| <TRÁI: ENGLISH> \| <PHẢI: ENGLISH>\n/);
  assert.doesNotMatch(part, /điểm trái|điểm phải/);
});

test('khí tài: đọc hồ sơ — giá trị + bên hơn từng hạng mục, mốc 1 và mốc cuối không so hơn kém, độ dài thanh theo giá trị, nhãn dự phòng đúng chế độ', () => {
  const cfg = { mode: 'gear', topic: 'F-35 vs Su-57', lang: 'en', minutes: 1 };
  const bible = P.parseBible(gearBible(7), cfg);
  assert.equal(bible.mode, 'gear'); assert.equal(bible.left, 'F-35'); assert.equal(bible.right, 'SU-57'); assert.equal(bible.meter, 'SPECS');
  assert.match(bible.cast, /stealth fighter/);
  const [intro, speed, range, , , crew, verdict] = bible.arc;
  assert.deepEqual([intro.leftValue, intro.rightValue, intro.winner], ['2015', '2020', '-']);
  assert.deepEqual([intro.leftScore, intro.rightScore], [50, 50], 'mốc giới thiệu không có thanh');
  assert.deepEqual([speed.leftValue, speed.rightValue, speed.winner], ['1.910 km/h', '2.430 km/h', 'R']);
  assert.deepEqual([speed.leftScore, speed.rightScore], [79, 100], 'bên lớn hơn dài nhất, bên kia theo tỉ lệ');
  assert.deepEqual([range.leftScore, range.rightScore], [100, 82]);
  assert.equal(crew.winner, '='); assert.deepEqual([crew.leftScore, crew.rightScore], [100, 100]);
  assert.equal(verdict.winner, '-');
  const noLabels = P.parseBible(gearBible(7).replace(/^LEFT LABEL.*\n|^RIGHT LABEL.*\n/gm, ''), { mode: 'gear', lang: 'vi', minutes: 1 });
  assert.deepEqual([noLabels.left, noLabels.right, noLabels.meter], ['KHÍ TÀI A', 'KHÍ TÀI B', 'THÔNG SỐ']);
  assert.throws(() => P.parseBible(gearBible(7).replace(/^EQUIPMENT.*\n/m, ''), cfg), /KHÍ TÀI/);
  // Muse viết điểm thay vì giá trị / quên «bên hơn» ở mốc giữa → lỗi có thể sửa, nêu đúng mốc
  const noWinner = gearBible(7).replace('3 | RANGE | Round 3: how the two jets differ here. | 2.200 km | 1.800 km | L', '3 | RANGE | Round 3: how the two jets differ here. | 2.200 km | 1.800 km |');
  assert.throws(() => P.parseBible(noWinner, cfg), e => e.fixable && /mốc 3/.test(e.message) && /KHÔNG dùng điểm/.test(e.fix));
  const noValue = gearBible(7).replace('| 1.910 km/h | 2.430 km/h | R', '| | | R');
  assert.throws(() => P.parseBible(noValue, cfg), e => e.fixable && /mốc 2/.test(e.message));
  // bên hơn viết bằng chữ: TRÁI / PHẢI / tên nhãn / HÒA
  const words = P.parseBible(gearBible(7).replace('| 2.430 km/h | R', '| 2.430 km/h | su-57').replace('| 1.800 km | L', '| 1.800 km | TRÁI').replace('| 1 | 1 | =', '| 1 | 1 | hòa'), cfg);
  assert.deepEqual([words.arc[1].winner, words.arc[2].winner, words.arc[5].winner], ['R', 'L', '=']);
  // chế độ đời sống vẫn ép mốc 1 = 100/100
  const life = P.parseBible(require('./fixtures/pair-fake-muse.cjs').bibleReply(7), { lang: 'en', minutes: 1 });
  assert.deepEqual([life.arc[0].leftScore, life.arc[0].rightScore], [100, 100]); assert.equal(life.mode, 'life'); assert.ok(!('leftValue' in life.arc[0]));
});

test('khí tài: đọc số trong ô giá trị (ngăn nghìn, thập phân, khoảng) và độ dài thanh; nhận ra «bên hơn»', () => {
  const n = P.numberOf;
  assert.equal(n('2.470 km/h'), 2470); assert.equal(n('2,470 km/h'), 2470); assert.equal(n('2 470 km'), 2470); assert.equal(n('Mach 1,6'), 1.6); assert.equal(n('Mach 2.0'), 2);
  assert.equal(n('0,75 tấn'), 0.75); assert.equal(n('68 tấn'), 68); assert.equal(n('1.800–2.200 km'), 2000); assert.equal(n('110 triệu USD'), 110); assert.ok(Number.isNaN(n('Mỹ'))); assert.ok(Number.isNaN(n('')));
  assert.deepEqual(P.barsOf('2.470 km/h', '2.205 km/h', 'L'), [100, 89]);
  assert.deepEqual(P.barsOf('1', '100', 'L'), [8, 100], 'bên quá nhỏ vẫn thấy một đoạn thanh');
  assert.equal(P.barsOf('Mỹ', 'Nga', 'L'), null, 'không có số → không vẽ thanh'); assert.equal(P.barsOf('2015', '2020', '-'), null, '«-» → không so hơn kém');
  for (const [cell, want] of [['L', 'L'], ['trái', 'L'], ['TRÁI', 'L'], ['R', 'R'], ['Phải', 'R'], ['su-57', 'R'], ['F-35', 'L'], ['=', '='], ['hòa', '='], ['-', '-'], ['—', '-'], ['xyz', null], ['', null]]) assert.equal(P.winnerOf(cell, 'F-35', 'SU-57'), want, JSON.stringify(cell));
});

test('khí tài: lắp kịch bản mang giá trị / bên hơn theo dàn ý (không theo bản chi tiết); việc hàng đợi gắn mode; prompt hình thực tế, hai khí tài, không chữ, âm thanh máy', () => {
  const cfg = { mode: 'gear', topic: 'F-35 vs Su-57', lang: 'en', minutes: 1 };
  const bible = P.parseBible(gearBible(7), cfg);
  const beats = bible.arc.map(a => ({ number: a.number, label: a.label, caption: 'Cap ' + a.number, narration: 'Left jet is faster, right jet turns tighter.', frame: 'A wide airfield apron at sunrise with both jets parked side by side, the left jet on the left and the right jet on the right', left: 'The left jet taxis forward slowly and the camera tracks it', right: 'The right jet taxis forward slowly and the camera tracks it', leftValue: 'SAI', rightValue: 'SAI', winner: 'L', leftScore: 1, rightScore: 2 }));
  const script = P.assemble(bible, beats, cfg);
  assert.equal(script.mode, 'gear'); assert.deepEqual([script.beats[0].leftScore, script.beats[0].rightScore], [50, 50]);
  assert.deepEqual([script.beats[1].leftValue, script.beats[1].rightValue, script.beats[1].winner, script.beats[1].leftScore, script.beats[1].rightScore], ['1.910 km/h', '2.430 km/h', 'R', 79, 100], 'số liệu luôn theo dàn ý');
  assert.equal(P.hudScript(script).beats[1].leftValue, '1.910 km/h'); assert.ok(!('leftValue' in P.hudScript({ ...script, mode: 'life' }).beats[1]));
  const jobs = P.buildJobs(cfg, script, { storyId: 'SS-x' });
  assert.equal(jobs.length, 7 * 3); assert.ok(jobs.every(j => j.mode === 'gear'));
  const img = jobs.find(j => j.phase === 'image').prompt, clipL = jobs.find(j => j.side === 'L').prompt, clipR = jobs.find(j => j.side === 'R').prompt;
  for (const t of [img, clipL, clipR]) { assert.match(t, /EQUIPMENT/); assert.match(t, /No text, lettering/); assert.doesNotMatch(t, /stick-figure|stick figure|round white head/i); }
  assert.match(img, /side by side/); assert.match(clipL, /LEFT side of the first frame/); assert.match(clipR, /RIGHT side of the first frame/);
  assert.match(clipL, /engine, turbine, wind or mechanical sounds/); assert.match(clipL, /no explosions|no weapons hitting/i);
  const lifeJobs = P.buildJobs({ lang: 'en', minutes: 1 }, { ...script, mode: 'life', cast: 'x' }, { storyId: 'SS-y' });
  assert.ok(lifeJobs.every(j => !('mode' in j)), 'đời sống: việc không mang mode');
  assert.match(lifeJobs.find(j => j.phase === 'image').prompt, /stick-figure/);
});

test('khí tài: hàng thông số để vẽ — đếm hạng mục mỗi bên hơn (bỏ mốc giới thiệu / tổng kết), mốc cuối do máy điền, kịch bản cũ (chỉ có điểm) vẫn vẽ được', () => {
  const cfg = { mode: 'gear', topic: 'x', lang: 'en', minutes: 1 };
  const bible = P.parseBible(gearBible(7), cfg);
  const script = P.assemble(bible, bible.arc.map(a => ({ number: a.number, label: a.label, caption: 'c', narration: 'n', frame: 'f'.repeat(30), left: 'l'.repeat(30), right: 'r'.repeat(30) })), cfg);
  const { rows, tally, won } = P.specRows(script, 'en');
  assert.deepEqual(tally, { left: 2, right: 2, tie: 1, rounds: 5 }); assert.equal(won, 'CATEGORIES WON');
  assert.equal(rows.length, 7); assert.equal(rows[0].bars, null); assert.deepEqual(rows[1].bars, [79, 100]);
  const last = rows[6];
  assert.deepEqual([last.leftValue, last.rightValue, last.winner, last.summary], ['2 CATEGORIES WON', '2 CATEGORIES WON', '=', true]);
  assert.deepEqual(last.bars, [100, 100]);
  assert.equal(P.specRows(script, 'vi').rows[6].leftValue, '2 HẠNG MỤC THẮNG');
  // một bên thắng hẳn
  const won3 = { ...script, beats: script.beats.map(b => b.number === 6 ? { ...b, winner: 'L' } : b) };
  const r3 = P.specRows(won3, 'vi');
  assert.deepEqual([r3.tally.left, r3.tally.right], [3, 2]); assert.equal(r3.rows[6].winner, 'L'); assert.deepEqual(r3.rows[6].bars, [100, 67]);
  // kịch bản cũ: chỉ có điểm 0–100
  const old = P.specRows({ beats: [{ number: 1, label: 'A', leftScore: 50, rightScore: 50 }, { number: 2, label: 'SPEED', leftScore: 70, rightScore: 60 }, { number: 3, label: 'B', leftScore: 40, rightScore: 65 }] }, 'en');
  assert.deepEqual([old.rows[1].leftValue, old.rows[1].rightValue, old.rows[1].winner], ['70', '60', 'L']); assert.deepEqual(old.rows[1].bars, [70, 60]);
  assert.equal(old.rows[2].summary, false, 'ít mốc: không ghi đè mốc cuối');
});

test('khí tài: cảnh bị Muse chặn được làm dịu theo kiểu khí tài (không bắn, không nổ), không dùng lời đời sống', () => {
  const cfg = { mode: 'gear', lang: 'en', minutes: 1 };
  const bible = P.parseBible(gearBible(7), cfg);
  const script = P.assemble(bible, bible.arc.map(a => ({ number: a.number, label: a.label, caption: 'c', narration: 'n', frame: 'An airfield, both jets parked side by side', left: 'The left jet fires a missile at a target and explodes it in a fireball', right: 'The right jet launches rockets in combat' })), cfg);
  const clip = P.buildJobs(cfg, script, { storyId: 'SS-z' }).find(j => j.side === 'L');
  const one = P.safeRetryPrompt(clip.prompt, 1), two = P.safeRetryPrompt(one, 2);
  assert.doesNotMatch(one.split('\n').find(l => l.startsWith('ACTION')), /fires|missile|explodes|fireball|combat|target/i);
  assert.match(one, /air-show \/ museum-style display/); assert.match(two, /parked side by side at a calm outdoor display/);
  assert.equal(two.split('\n').filter(l => l.startsWith('SAFETY REWRITE:')).length, 1, 'không chồng lời dặn an toàn');
  assert.ok(P.isPolicyError('This content violates our policy'));
});

test('khí tài: chữ cố định đủ 15 ngôn ngữ; không có dấu ✓ / ✗ (đúng / sai) cho khí tài; ghi chú đăng video nhắc kiểm tra nguồn', () => {
  for (const l of P.LANGUAGES) {
    assert.ok(P.taglineOf(l.id, 'gear') && P.taglineOf(l.id, 'gear') !== P.taglineOf(l.id, 'life'), 'tagline ' + l.id);
    assert.ok(P.lessonsTitleOf(l.id, 'gear') && P.meterOf(l.id, 'gear'), l.id);
    assert.ok(P.specRows({ beats: [{ number: 1, leftValue: '1', rightValue: '2', winner: 'R' }, { number: 2, leftValue: '1', rightValue: '2', winner: 'R' }, { number: 3, leftValue: '1', rightValue: '2', winner: 'R' }, { number: 4 }] }, l.id).won, 'chữ «hạng mục thắng» ' + l.id);
  }
  assert.equal(P.taglineOf('vi', 'life'), 'MỘT NHÂN VẬT · HAI CON ĐƯỜNG'); assert.equal(P.taglineOf('vi', 'gear'), 'ĐỐI ĐẦU · SO SÁNH THÔNG SỐ');
  const beats = [{ leftScore: 50, rightScore: 50 }, { leftScore: 90, rightScore: 40 }];
  assert.equal(P.verdictOf(beats), 'L'); assert.equal(P.verdictOf(beats, 'gear'), '', 'khí tài: không có đúng / sai');
  const cfg = { mode: 'gear', topic: 'F-35 vs Su-57', lang: 'vi', minutes: 1 };
  const bible = P.parseBible(gearBible(7), cfg);
  const script = P.assemble(bible, bible.arc.map(a => ({ number: a.number, label: a.label, caption: 'c', narration: 'n', frame: 'f'.repeat(30), left: 'l'.repeat(30), right: 'r'.repeat(30) })), cfg);
  const notes = P.notesText(cfg, script, {});
  assert.match(notes, /kiểm tra lại với nguồn chính thức/); assert.match(notes, /Hạng mục thắng/); assert.doesNotMatch(notes, /nuôi dạy, sức khỏe hay tài chính|Điểm 0–100/);
  const pack = P.publishPack(script, { lang: 'vi', mode: 'gear', timeline: [], outroStart: 0 });
  assert.match(pack.description, /số hạng mục thắng/); assert.doesNotMatch(pack.description, /điểm số/); assert.ok(pack.hashtags.some(h => /KhiTai|DoiDauKhiTai/.test(h)), pack.hashtags.join(' '));
  assert.ok(pack.titles.every(t => !/Đúng|đúng và sai/i.test(t)), pack.titles.join(' | '));
  assert.ok(P.publishPack(script, { lang: 'de', mode: 'gear' }).description.includes('AI-generated'), 'ngôn ngữ khác dùng bản tiếng Anh');
  assert.equal(P.hudScript(script).mode, 'gear');
});

test('khí tài: trình viết kịch bản thật (createPairWriter) chạy trọn chế độ khí tài với Muse giả: hồ sơ, các phần, đủ mốc, mode và số liệu giữ đến cuối', async () => {
  const total = 9, instructions = [];
  const ask = async (muse, instruction) => {
    instructions.push(instruction);
    if (!/Bây giờ viết CHI TIẾT các mốc/.test(instruction)) return gearBible(total);
    const [, a, b] = /các mốc (\d+) đến (\d+)/.exec(instruction).map(Number), out = ['BEATS:'];
    for (let n = a; n <= b; n++) out.push(`${n} | ROUND ${n} | Caption ${n} | The left jet is quicker while the right jet turns tighter at beat ${n}. | A wide airfield apron at sunrise, both jets parked side by side, the left jet on the left half | The left jet taxis forward slowly while the camera tracks it | The right jet taxis forward slowly while the camera tracks it`);
    return out.join('\n') + '\nMSDONEabc123';
  };
  const w = createPairWriter({ ask, delay: async () => {} });
  const drafts = [];
  const result = await w.write({ options: { mode: 'gear', topic: 'F-35 vs Su-57', minutes: 1, lang: 'en' }, onDraft: d => drafts.push(d) });
  assert.equal(result.config.mode, 'gear'); assert.equal(result.config.beats, 7);
  assert.equal(result.script.beats.length, 7); assert.equal(result.script.mode, 'gear');
  assert.deepEqual([result.script.beats[0].leftScore, result.script.beats[0].rightScore], [50, 50]);
  assert.deepEqual([result.script.beats[1].leftValue, result.script.beats[1].rightValue, result.script.beats[1].winner], ['1.910 km/h', '2.430 km/h', 'R']);
  assert.ok(instructions.every(t => /KHÍ TÀI ĐỐI ĐẦU/.test(t)), 'mọi lời nhắc đều ở chế độ khí tài');
  assert.ok(drafts.length >= 2);
  // chế độ đời sống vẫn dùng lời nhắc cũ
  const fake = fakeMuse({ total: 7 });
  await createPairWriter({ ask: fake.ask, delay: async () => {} }).write({ options: { topic: 'x', minutes: 1 } });
  assert.ok(fake.log.instructions.every(t => !/KHÍ TÀI ĐỐI ĐẦU/.test(t)));
});

test('khí tài: lời nhắc bắt hai xe đứng tách hai bên, máy quay đứng yên, mỗi bên một lần, đặc điểm nhận dạng riêng', () => {
  const cfg = P.options({ mode: 'gear', topic: 'M1 Abrams vs T-90M', minutes: 1 }), script = { cast: GEAR_CAST, beats: [] }, beat = { label: 'RANGE', frame: 'A test track, both tanks parked', left: 'The left tank rolls forward', right: 'The right tank rolls forward' };
  const anchor = P.anchorPrompt(cfg, script, beat), clipL = P.clipPrompt(cfg, script, beat, 'L'), clipR = P.clipPrompt(cfg, script, beat, 'R');
  for (const text of [anchor, clipL, clipR]) {
    assert.match(text, /left 40% of the frame/);
    assert.match(text, /right 40%/);
    assert.match(text, /empty gap/);
    assert.match(text, /ONCE, only on its own side/);
    assert.match(text, /no machine of the same type as the other one/);
  }
  for (const text of [clipL, clipR]) assert.match(text, /camera is locked off: no pan, no zoom/);
  const bible = P.buildBibleInstruction({ mode: 'gear', topic: 'x', minutes: 1 }, { marker: 'abc' });
  assert.match(bible, /BỐ CỤC BẮT BUỘC/);
  assert.match(bible, /40% bên trái khung/);
  assert.match(bible, /4–5 đặc điểm nhận dạng RIÊNG/);
  assert.match(P.safeRetryPrompt(P.clipPrompt(cfg, script, beat, 'L'), 2), /camera locked off/);
  // chế độ Cuộc sống không đổi
  const life = P.options({ topic: 'x', minutes: 1 });
  assert.doesNotMatch(P.anchorPrompt(life, { cast: 'c', beats: [] }, beat), /left 40%/);
});

test('khí tài: bộ lọc dựng cắt mỗi nửa màn hình theo bên mình; chế độ khác vẫn cắt giữa', () => {
  const geo = Hud.geometry('side'), filter = focus => {
    const args = Render.beatVideoArgs({ clipL: 'l.mp4', clipR: 'r.mp4', geo: { ...geo, focus }, durL: 5, durR: 5, total: 6, layers: { base: 'b.png', tag: 't.png', caption: 'c.png', meterL: 'ml-%03d.png', meterR: 'mr-%03d.png' }, out: 'o.mp4' });
    return args[args.indexOf('-filter_complex') + 1];
  };
  const gear = filter(true), life = filter(false);
  assert.match(gear, /\[0:v\]crop=w=iw\*0\.6:h=min\(ih\\,iw\*0\.6\/0\.88889\):x=0:y=\(ih-oh\)\*0\.62,scale=960:1080,setsar=1,/);
  assert.match(gear, /\[1:v\]crop=w=iw\*0\.6:h=min\(ih\\,iw\*0\.6\/0\.88889\):x=iw\*0\.4:y=\(ih-oh\)\*0\.62,scale=960:1080,setsar=1,/);
  assert.match(life, /\[0:v\]scale=960:1080:force_original_aspect_ratio=increase,crop=960:1080,setsar=1,/);
  assert.doesNotMatch(life, /iw\*0\.6/);
});

const HAS_FFMPEG = (() => { try { return spawnSync('ffmpeg', ['-version']).status === 0; } catch { return false; } })();
test('khí tài: chạy ffmpeg thật, nửa trái chỉ thấy phần của bên trái, nửa phải chỉ thấy phần của bên phải (hai xe cách nhau 20% ở giữa)', { skip: !HAS_FFMPEG && 'không có ffmpeg' }, () => {
  for (const layout of ['side', 'stack']) {
    const geo = { ...Hud.geometry(layout), focus: true }, plain = { ...Hud.geometry(layout), focus: false };
    const run = (g, side) => {
      // ảnh vuông: xe trái = đỏ (0–40%), khoảng trống = xám (40–60%), xe phải = xanh (60–100%)
      const f = `[0:v][1:v][2:v]hstack=inputs=3,format=rgb24,${Render.fit(g, side)},scale=5:5:flags=neighbor,format=rgb24`;
      const r = spawnSync('ffmpeg', ['-v', 'error', '-f', 'lavfi', '-i', 'color=c=0xe02020:s=432x1080:d=1', '-f', 'lavfi', '-i', 'color=c=0x808080:s=216x1080:d=1', '-f', 'lavfi', '-i', 'color=c=0x2020e0:s=432x1080:d=1', '-filter_complex', f, '-frames:v', '1', '-f', 'rawvideo', '-'], { maxBuffer: 1 << 20 });
      assert.equal(r.status, 0, String(r.stderr));
      const px = []; for (let i = 0; i < r.stdout.length; i += 3) px.push([r.stdout[i], r.stdout[i + 2]]);
      return { red: px.filter(([R, B]) => R > 150 && B < 90).length, blue: px.filter(([R, B]) => B > 150 && R < 90).length, total: px.length };
    };
    const L = run(geo, 'L'), R = run(geo, 'R');
    assert.ok(L.red > 0 && L.blue === 0, `${layout}: nửa trái chỉ có phần của bên trái (${JSON.stringify(L)})`);
    assert.ok(R.blue > 0 && R.red === 0, `${layout}: nửa phải chỉ có phần của bên phải (${JSON.stringify(R)})`);
    assert.equal(L.total, 25);
    const mixed = run(plain, 'L');
    assert.ok(mixed.red > 0 && mixed.blue > 0, `${layout}: cắt giữa thấy cả hai bên (đúng như cũ) ${JSON.stringify(mixed)}`);
  }
});

test('khí tài: âm thanh theo thanh thông số (tích nhẹ khi thanh chạy, «ding» cho bên hơn), mốc không thanh thì yên; chế độ đời sống giữ tiếng pin', () => {
  const beat = { leftScore: 79, rightScore: 100, left: 'a jet taxis', right: 'a jet taxis' };
  const gear = Render.cuesFor(beat, { left: 100, right: 100 }, 8, { bars: [79, 100], winner: 'R' });
  assert.equal(gear.filter(c => c.kind === 'tick').length, 5); assert.ok(gear.some(c => c.kind === 'ding' && c.pan > 0), 'bên phải hơn → ding lệch phải');
  assert.ok(!gear.some(c => c.kind === 'sticker'));
  const quiet = Render.cuesFor(beat, { left: 100, right: 100 }, 8, { bars: null, winner: '-' });
  assert.ok(!quiet.some(c => c.kind === 'tick' || c.kind === 'ding'));
  const life = Render.cuesFor({ leftScore: 40, rightScore: 100 }, { left: 100, right: 100 }, 8);
  assert.ok(life.some(c => c.kind === 'tick') && life.some(c => c.kind === 'sticker'));
});

test('khí tài: ảnh bìa lấy hạng mục có thông số hai bên chênh nhau nhiều nhất (bỏ mốc giới thiệu và tổng kết); kiểu «Điểm cuối» lấy mốc tổng kết', () => {
  const cfg = { mode: 'gear', topic: 'x', lang: 'en', minutes: 1 };
  const bible = P.parseBible(gearBible(7), cfg);
  const script = P.assemble(bible, bible.arc.map(a => ({ number: a.number, label: a.label, caption: 'c', narration: 'n', frame: 'f'.repeat(30), left: 'l'.repeat(30), right: 'r'.repeat(30) })), cfg);
  const pick = style => Render.thumbBeat(script.beats, style, 'gear').number;
  assert.equal(pick(1), 7);
  const gaps = script.beats.map(b => [b.number, Math.abs(b.leftScore - b.rightScore), b.winner]).filter(([n, , w]) => n > 1 && n < 7 && (w === 'L' || w === 'R')).sort((x, y) => y[1] - x[1] || y[0] - x[0]);
  assert.equal(pick(0), gaps[0][0]); assert.ok(pick(0) > 1 && pick(0) < 7); assert.ok(pick(2) > 1 && pick(2) < 7 && pick(3) > 1 && pick(3) < 7);
});
