const { test } = require('node:test');
const assert = require('node:assert/strict');
const T = require('../src/toon-plan.js');
const P = require('../src/wild-plan.js');
const { createWildWriter } = require('../src/wild-write.cjs');
const { fakeToonMuse, wide } = require('./fixtures/toon-fake-muse.cjs');

const writer = fake => createWildWriter({ ask: fake.ask, delay: async () => {} });

test('tuỳ chọn: 7–10 phút, mỗi cảnh 8 giây, tiếng Việt, tỉ lệ hợp lệ; qua wild-plan cũng đúng thể loại', () => {
  const c = T.options({ topic: '  Vịt   và ếch ', minutes: 10, lang: 'en', aspect: '1:1' });
  assert.equal(c.genre, 'toon'); assert.equal(c.minutes, 10); assert.equal(c.scenes, 75); assert.equal(c.seconds, 8);
  assert.equal(c.lang, 'vi'); assert.equal(c.aspect, '16:9'); assert.equal(c.topic, 'Vịt và ếch');
  assert.equal(T.options({ topic: 'x', minutes: 20 }).minutes, 8, 'số phút ngoài 7–10 thì về 8');
  assert.deepEqual(T.MINUTES, [7, 8, 9, 10]);
  assert.equal(P.options({ topic: 'x', genre: 'toon', minutes: 9 }).scenes, 68);
  assert.equal(P.options({ topic: 'Cầy mangut', minutes: 20 }).genre, undefined, 'mặc định vẫn là phim tài liệu');
  assert.deepEqual(P.GENRES.toon.minutes, [7, 8, 9, 10]);
  assert.deepEqual(P.GENRES.docu.minutes, [15, 20, 25]);
  assert.equal(T.problems(T.options({ topic: '' })).length, 0, 'để trống ý tưởng được: Muse tự nghĩ');
  assert.equal(T.problems(T.options({ topic: 'Vịt con' })).length, 0);
  assert.match(T.storyIdBase(T.options({ topic: 'Vịt con và ếch' })), /^HH-/);
  assert.match(P.storyIdBase(P.options({ topic: 'Vịt con', genre: 'toon' })), /^HH-/);
  assert.doesNotMatch(P.storyIdBase(P.options({ topic: 'Cầy mangut' })), /^HH-/);
});

test('thẻ hiệu ứng «giây:thẻ»: đọc đúng, bỏ thẻ lạ, kẹp giây trong cảnh, không ăn chữ s của splash/slide', () => {
  const fx = T.parseFx('1.5:whoosh, 3 splash, 3.4 ding, 9:boing, 2:xyz, 4s:bonk, 5,5 laugh');
  assert.deepEqual(fx.map(e => e.tag), ['whoosh', 'splash', 'ding', 'bonk', 'laugh', 'boing']);
  assert.ok(fx.every(e => e.t >= 0 && e.t <= 8));
  assert.deepEqual(fx.map(e => e.t), [...fx.map(e => e.t)].sort((a, b) => a - b), 'sắp theo giây');
  assert.deepEqual(T.parseFx('3 slide, 4 squeak, 5 sparkle, 6 slap').map(e => e.tag), ['slide', 'squeak', 'sparkle', 'slap']);
  assert.deepEqual(T.parseFx('').length, 0);
  assert.ok(T.FX_TAGS.length === 28 && T.FX_AUDIENCE.includes('laugh') && T.FX_VOICE.includes('giggle'));
});

test('Muse giả viết cả phim 8 phút: đủ 60 cảnh, hồ sơ đúng, mỗi cảnh có hiệu ứng, chuỗi nối ≤ 4, cảnh quang cảnh luôn MỚI', async () => {
  const fake = fakeToonMuse(), drafts = [];
  const result = await writer(fake).write({ options: { topic: 'Vịt con và ếch', genre: 'toon', minutes: 8 }, onDraft: d => drafts.push(d.scenes.length) });
  assert.equal(result.config.genre, 'toon');
  assert.equal(result.scenes.length, 60);
  assert.deepEqual(result.scenes.map(s => s.number), Array.from({ length: 60 }, (_, i) => i + 1));
  assert.equal(result.bible.genre, 'toon');
  assert.equal(result.bible.cast.length, 5);
  assert.equal(result.bible.chapters.length, 8);
  const lowChapter = result.bible.chapters.find(c => c.arc === 'ĐÁY');
  const quiet = s => s.number >= lowChapter.from && s.number <= lowChapter.to;
  assert.ok(result.scenes.every(s => s.narration === '' && Array.isArray(s.fx) && (quiet(s) || s.fx.length >= 3)), 'không lời; mỗi cảnh có điểm hiệu ứng (trừ chương ĐÁY lặng)');
  assert.ok(result.scenes.some(s => s.fx.some(e => e.tag === 'laugh')));
  let run = 0, best = 0;
  for (const s of result.scenes) { run = s.join === 'CONTINUE' ? run + 1 : 0; best = Math.max(best, run); }
  assert.ok(best <= T.chainMaxOf(result.bible.storyKind) - 1, 'chuỗi nối tối đa ' + (T.chainMaxOf(result.bible.storyKind) - 1));
  assert.ok(result.scenes.filter(s => wide(s.number)).every(s => s.join === 'NEW' && s.noCast));
  assert.ok(fake.log.chapter.every(([a, b]) => b - a + 1 <= T.PART_SCENES));
  assert.equal(drafts.at(-1), 60);
  assert.ok(fake.log.instructions.some(x => /NO DIALOGUE/.test(x)), 'lời nhắc nói rõ không lời');
});

test('hàng đợi hoạt hình: ảnh nhân vật, ảnh mốc và clip 8 giây, clip không có lời đọc, ảnh nhân vật kèm làm ảnh tham chiếu', async () => {
  const fake = fakeToonMuse();
  const result = await writer(fake).write({ options: { topic: 'Vịt con và ếch', genre: 'toon', minutes: 8 } });
  const jobs = P.buildJobs(result.config, result.bible, result.scenes, { storyId: 'HH-Vit-con' });
  const clips = jobs.filter(j => j.phase === 'clip'), images = jobs.filter(j => j.kind === 'wild' && j.phase === 'image');
  assert.equal(clips.length, 60);
  assert.ok(images.length >= result.bible.cast.length + 1, 'có ảnh nhân vật và ảnh bìa');
  assert.ok(jobs.every(j => j.kind === 'wild' && j.storyId === 'HH-Vit-con'));
  assert.ok(clips.every(j => j.voiceover === '' && j.durationSeconds === 8));
  assert.ok(clips.every(j => /no dialogue/i.test(j.prompt) && /3D/i.test(j.prompt)), 'prompt clip có luật không lời và phong cách 3D');
  assert.ok(clips.every(j => !/music/i.test(j.prompt.replace(/no background music/gi, ''))), 'không nhờ Muse tạo nhạc nền');
  assert.equal(P.isPolicyError('Content violates our policy'), true);
  const soft = P.safeRetryPrompt(clips[0].prompt, 1);
  assert.ok(soft && soft !== clips[0].prompt, 'có bản prompt mềm hơn để thử lại');
  const notes = P.notesText(result.config, result.bible, result.scenes, { builtAt: 'x' });
  assert.match(notes, /The Duckling and the Mischievous Frog/);
  assert.match(notes, /nội dung bị thay đổi hoặc tổng hợp/i);
});

test('thiếu cảnh: hỏi lại đúng phần thiếu như phim tài liệu', async () => {
  const fake = fakeToonMuse({ drop: (n, attempt) => attempt === 1 && n === 12 });
  const result = await writer(fake).write({ options: { topic: 'x', genre: 'toon', minutes: 8 } });
  assert.equal(result.scenes.length, 60);
  assert.ok(fake.log.instructions.some(x => /Missing scenes: 12/.test(x)));
});

test('để trống ý tưởng: lời nhắc bảo Muse tự nghĩ, có ý tưởng thì đưa ý tưởng làm dữ liệu', () => {
  const blank = T.buildBibleInstruction({ topic: '', minutes: 8 }, { marker: 'abc' });
  assert.match(blank, /THE FILMMAKER GAVE NO IDEA/);
  assert.doesNotMatch(blank, /FILMMAKER'S IDEA \/ CHARACTERS/);
  const given = T.buildBibleInstruction({ topic: 'Mèo và chuột', minutes: 8 }, { marker: 'abc' });
  assert.match(given, /FILMMAKER'S IDEA \/ CHARACTERS[^\n]*Mèo và chuột/);
  assert.doesNotMatch(given, /THE FILMMAKER GAVE NO IDEA/);
  assert.match(P.storyIdBase(P.options({ topic: '', genre: 'toon' })), /^HH-phim$/);
  assert.throws(() => P.buildBibleInstruction(P.options({ topic: '' }), {}), 'phim tài liệu vẫn bắt buộc có chủ đề');
});

// ---------- Sườn truyện: phim không lời phải kể được một câu chuyện có ý nghĩa ----------
test('tuỳ chọn kiểu truyện: hợp lệ thì giữ, lạ thì về «auto»; lời nhắc nêu đúng kiểu và đòi sườn truyện', () => {
  assert.equal(T.options({ story: 'heart' }).story, 'heart');
  assert.equal(T.options({ story: 'bậy' }).story, 'auto');
  assert.equal(T.options({}).story, 'auto');
  const satire = T.buildBibleInstruction({ story: 'satire', minutes: 8 }, { marker: 'a1' });
  assert.match(satire, /ROAST AND CHASE \(the formula of viral/);
  assert.match(satire, /KARMA/);
  const auto = T.buildBibleInstruction({ minutes: 8 }, { marker: 'a1' });
  assert.match(auto, /Choose ONE dominant type/);
  for (const need of ['STORY TYPE:', 'DESIRE:', 'FLAW:', 'SYMBOL:', 'MESSAGE:', 'SETUPS AND PAYOFFS:', 'role: OPENING | ESCALATION | TURN | LOW POINT | PAYOFF | ENDING']) assert.ok(auto.includes(need), 'khuôn trả lời thiếu ' + need);
  assert.match(auto, /SOUND OFF/);
  assert.match(auto, /At least 3 SETUP-PAYOFF pairs/);
});

test('hồ sơ phim: đọc đủ khát vọng, điểm yếu, vật biểu tượng, thông điệp, gieo-gặt và vai trò từng chương (có đáy lặng và gặt)', async () => {
  const fake = fakeToonMuse();
  const { bible } = await writer(fake).write({ options: { topic: 'x', genre: 'toon', minutes: 8, story: 'satire' } });
  assert.equal(bible.storyKind, 'satire');
  assert.match(bible.want, /birthday cake/);
  assert.match(bible.symbol, /cherry/);
  assert.match(bible.moral, /Sharing/);
  assert.equal(bible.payoffs.length, 3);
  assert.deepEqual(bible.chapters.map(c => c.arc), ['MỞ', 'LEO THANG', 'LEO THANG', 'ĐẢO CHIỀU', 'LEO THANG', 'ĐÁY', 'GẶT', 'KẾT']);
});

test('Muse không ghi vai trò chương: tool tự gán MỞ … ĐÁY, GẶT, KẾT; ép chương đầu là MỞ, cuối là KẾT', async () => {
  const fake = fakeToonMuse({ bible: { arcs: false } });
  const { bible } = await writer(fake).write({ options: { topic: 'x', genre: 'toon', minutes: 8 } });
  assert.deepEqual(bible.chapters.map(c => c.arc), T.arcDefaults(8));
  assert.ok(bible.chapters.some(c => c.arc === 'ĐÁY') && bible.chapters.some(c => c.arc === 'GẶT'));
  const wrong = T.parseBible(require('./fixtures/toon-fake-muse.cjs').bibleText(60, 8, { arcs: true }).replace('| OPENING', '| ESCALATION').replace(/\| LOW POINT/, '| ESCALATION').replace(/\| PAYOFF/, '| ESCALATION'), { minutes: 8 });
  assert.equal(wrong.chapters[0].arc, 'MỞ');
  assert.ok(wrong.chapters.some(c => c.arc === 'ĐÁY') && wrong.chapters.some(c => c.arc === 'GẶT'), 'thiếu đáy / gặt thì tool tự đặt');
});

test('hồ sơ thiếu sườn truyện: báo lỗi sửa được, nêu đúng phần thiếu để Muse viết lại', () => {
  const { bibleText } = require('./fixtures/toon-fake-muse.cjs');
  try { T.parseBible(bibleText(60, 8, { spine: false }), { minutes: 8 }); assert.fail('phải báo lỗi'); } catch (e) {
    assert.equal(e.fixable, true);
    for (const m of ['DESIRE', 'FLAW', 'SYMBOL', 'MESSAGE', 'SETUPS AND PAYOFFS']) assert.match(e.fix, new RegExp(m));
  }
});

test('lời nhắc từng chương: có sườn truyện, vai trò chương, kiểu truyện, dòng Ý; chương ĐÁY cấm gag và tiếng cười; chương cuối phản chiếu cảnh mở', async () => {
  const fake = fakeToonMuse();
  const { bible, config } = await writer(fake).write({ options: { topic: 'x', genre: 'toon', minutes: 8, story: 'satire', synth: true } });
  const ask = (n, ctx = {}) => T.buildChapterInstruction(config, bible, { marker: 'z', chapter: bible.chapters[n - 1], range: [bible.chapters[n - 1].from, bible.chapters[n - 1].to], previous: [], ...ctx });
  const first = ask(1), low = ask(6), last = ask(8, { opening: { frame: 'Wide shot of the garden at dawn, duckling asleep by the cake' } });
  for (const text of [first, low, last]) {
    assert.match(text, /DESIRE of the main character/);
    assert.match(text, /SYMBOL OBJECT/);
    assert.match(text, /SETUPS AND PAYOFFS:\n1 > 7/);
    assert.match(text, /\nPOINT: <one English sentence/);
    assert.match(text, /ROLE OF THIS CHAPTER IN THE STORY:/);
  }
  for (const text of [first, last]) { assert.match(text, /For ROAST AND CHASE/); assert.match(text, /SILLY AND MISCHIEVOUS: every scene is the next goofy beat of ONE chain/); }
  assert.match(first, /OPENING: within the first 3 scenes/);
  assert.match(low, /LOW POINT \(a quiet moment\): NO gags/);
  assert.match(low, /LOW POINT CHAPTER \(quiet\): FX may use ONLY the tags drip, sparkle, whoosh, plop, aww/);
  assert.doesNotMatch(low, /For ROAST AND CHASE|SILLY AND MISCHIEVOUS: every scene/, 'chương lặng không bị công thức rượt đuổi / nghịch ngu kéo ngược');
  assert.match(low, /quiet LOW POINT chapter: IGNORE the gag/);
  assert.doesNotMatch(first, /LOW POINT CHAPTER \(quiet\)/);
  assert.match(last, /ENDING: one last punchline/);
  assert.match(last, /MIRRORS the opening scene of the film[^\n]*duckling asleep by the cake/);
  assert.match(first, /6 \| Chapter 6 \| LOW POINT/, 'dàn ý ghi vai trò từng chương');
});

test('cảnh có dòng Ý được đọc và đưa vào bối cảnh các cảnh trước; chương ĐÁY chỉ giữ tiếng nhẹ, không còn cười', async () => {
  const fake = fakeToonMuse();
  const result = await writer(fake).write({ options: { topic: 'x', genre: 'toon', minutes: 8 } });
  assert.ok(result.scenes.every(s => /the duckling and the frog trade another round/.test(s.point)));
  const low = result.bible.chapters.find(c => c.arc === 'ĐÁY'), good = result.bible.chapters.find(c => c.arc === 'LEO THANG');
  assert.ok(low && good);
  const shot = T.assemble(result.bible, result.scenes);
  const inLow = shot.filter(s => s.number >= low.from && s.number <= low.to), inGood = shot.filter(s => s.number >= good.from && s.number <= good.to);
  assert.ok(inLow.every(s => s.fx.every(e => T.QUIET_FX.includes(e.tag))), 'chương ĐÁY không còn laugh / giggle / boing');
  assert.ok(inGood.some(s => s.fx.some(e => e.tag === 'laugh')), 'chương thường vẫn có tiếng cười');
  const text = T.buildChapterInstruction(result.config, result.bible, { marker: 'z', chapter: result.bible.chapters[1], range: [9, 16], previous: result.scenes.slice(5, 8) });
  assert.match(text, /\| point: Scene 8: the duckling and the frog/);
});

test('prompt hình và clip: chương ĐÁY có không khí lặng, mọi prompt có «vật biểu tượng» giữ nguyên hình dạng, vẫn không nhờ Muse tạo nhạc', async () => {
  const fake = fakeToonMuse();
  const result = await writer(fake).write({ options: { topic: 'x', genre: 'toon', minutes: 8 } });
  const jobs = P.buildJobs(result.config, result.bible, result.scenes, { storyId: 'HH-x' });
  const low = result.bible.chapters.find(c => c.arc === 'ĐÁY'), last = result.bible.chapters.at(-1);
  const clipOf = n => jobs.find(j => j.phase === 'clip' && j.number === n);
  assert.match(clipOf(low.from).prompt, /quiet, tender, slightly sad moment/);
  assert.match(clipOf(last.to).prompt, /warm golden light/);
  assert.doesNotMatch(clipOf(2).prompt, /quiet, tender/);
  assert.ok(jobs.filter(j => j.phase === 'clip').every(j => /RECURRING OBJECT[^\n]*red cherry/.test(j.prompt)));
  assert.ok(jobs.filter(j => j.phase === 'clip').every(j => !/music/i.test(j.prompt.replace(/no background music/gi, ''))));
  const notes = P.notesText(result.config, result.bible, result.scenes, { builtAt: 'x' });
  assert.match(notes, /Kiểu truyện: /);
  assert.match(notes, /Điều người xem mang về: Sharing/);
});

// ---------- Nhịp nhanh kiểu video viral: cảnh 4 giây, phim 3–6 phút ----------
test('nhịp nhanh: cảnh 4 giây, phim 8–10 phút (120–150 cảnh); lệch thì về giá trị hợp lệ', () => {
  const c = T.options({ pace: 'fast', minutes: 8 });
  assert.deepEqual([c.pace, c.seconds, c.minutes, c.scenes], ['fast', 4, 8, 120]);
  assert.equal(T.options({ pace: 'fast', minutes: 10 }).scenes, 150);
  assert.equal(T.options({ pace: 'fast', minutes: 4 }).minutes, 8, 'nhịp nhanh chỉ có 8–10 phút');
  assert.equal(T.options({ pace: 'normal', minutes: 4 }).minutes, 8, 'nhịp thường chỉ có 7–10 phút');
  assert.equal(T.options({ pace: 'lạ', minutes: 9 }).pace, 'normal');
  assert.deepEqual(T.MINUTES_FAST, [8, 9, 10]);
  assert.deepEqual(P.GENRES.toon.minutesFast, [8, 9, 10]);
  assert.deepEqual(T.options({ minutes: 7 }), { ...T.options({ minutes: 7, pace: 'normal' }) }, 'mặc định vẫn là nhịp thường 8 giây');
});

test('nhịp nhanh: lời nhắc nói rõ 4 giây, nhịp theo giây co lại, ít điểm hiệu ứng hơn, mỗi cảnh một ý', async () => {
  const fake = fakeToonMuse({ total: 120, chapters: 13 });
  const { bible, config } = await writer(fake).write({ options: { topic: 'x', genre: 'toon', pace: 'fast', minutes: 8, story: 'satire', synth: true } });
  assert.equal(config.seconds, 4);
  const text = T.buildChapterInstruction(config, bible, { marker: 'z', chapter: bible.chapters[1], range: [bible.chapters[1].from, bible.chapters[1].to], previous: [] });
  assert.match(text, /ONE continuous shot of 4 seconds/);
  assert.match(text, /a short setup first, then the punchline[^\n]*then the reaction/);
  assert.doesNotMatch(text.split('\nRULES\n')[1].split('\nReply in exactly')[0].replace(/FX: extra[^\n]*/, ''), /\b\d+(?:\.\d+)?\s*(?:-|–)\s*\d+(?:\.\d+)?\s*s\b/, 'luật cảnh không còn mốc «0-3 s» (số dễ bị vẽ lên hình)');
  assert.match(text, /1-3 points per scene/);
  assert.match(text, /FAST RHYTHM \(each scene lasts only 4 seconds/);
  assert.doesNotMatch(T.buildChapterInstruction(T.options({ minutes: 8 }), bible, { marker: 'z', chapter: bible.chapters[1], range: [9, 16], previous: [] }), /FAST RHYTHM/);
  assert.match(fake.log.instructions[0], /FAST viral-video rhythm/);
  assert.match(fake.log.instructions[0], /The outline has 13 chapters/, 'nhịp nhanh 8 phút: khoảng 9 cảnh mỗi chương');
  assert.equal(bible.total, 120);
  const jobs = P.buildJobs(config, bible, (await writer(fakeToonMuse({ total: 120, chapters: 13 })).write({ options: { topic: 'x', genre: 'toon', pace: 'fast', minutes: 8 } })).scenes, { storyId: 'HH-x' });
  assert.ok(jobs.filter(j => j.phase === 'clip').every(j => j.durationSeconds === 4 && /Create a 4-second/.test(j.prompt)));
  assert.deepEqual(T.parseFx('1:boing, 3.9:bonk, 6:laugh', 4).map(e => e.tag), ['boing', 'bonk', 'laugh']);
  assert.ok(T.parseFx('1:boing, 3.9:bonk, 6:laugh', 4).every(e => e.t <= 3.85), 'giây bị kẹp trong cảnh 4 giây');
});

test('công thức cà khịa – rượt đuổi (rút từ video mẫu ếch): chuỗi domino chọc → bị rượt → thoát hỏng → bị văng sang chỗ mới, mỗi chương một loài, có bạn đồng hành', () => {
  const text = T.buildBibleInstruction({ story: 'satire', pace: 'fast', minutes: 8 }, { marker: 'z' });
  for (const part of ['DOMINO CHAIN', 'DIRECT CONSEQUENCE OF THE SCENE BEFORE IT', 'LAUNCHED', 'CARRIES THE MARKS', 'ROASTS', 'CHASE', 'SIDEKICK', 'at least 5 DIFFERENT species', 'ESCALATION', 'ONE striking visual feature']) assert.ok(text.includes(part), 'thiếu ' + part);
  for (const gone of ['THE PRIZE', 'TROLL BEAT', 'NEW PROP']) assert.ok(!text.includes(gone), 'bỏ công thức giải thưởng / đạo cụ cũ: ' + gone);
  assert.match(text, /NO on-screen text/);
  assert.ok(T.MAX_CAST >= 8, 'mỗi loài bị chọc là một nhân vật phụ có ảnh riêng');
});

test('cà khịa: đòn trả đũa đến từ sức mạnh ẩn của con vật bị trêu, nguyên nhân hiện trước hậu quả, có cảnh bay/lăn chuyển chỗ, bạn đồng hành chỉ vào cảnh khi có việc làm, hành động nào cũng có lý do nhìn thấy được (rút từ video mẫu ếch – ốc sên – lươn điện)', () => {
  const bible = T.buildBibleInstruction({ story: 'satire', pace: 'fast', minutes: 8 }, { marker: 'z' });
  for (const part of ["VICTIM'S HIDDEN POWER", 'flexes bodybuilder muscles', 'eel hiding in a rock crevice', 'CAUSE BEFORE THE EFFECT', 'TRANSIT scene', 'never a random accident']) assert.ok(bible.includes(part), 'bible thiếu ' + part);
  assert.ok(!/in nearly EVERY scene/.test(bible), 'không còn ép bạn đồng hành vào gần mọi cảnh');
  assert.match(bible, /optionally a tiny SIDEKICK[^.]*ONLY in the beats where it has a JOB/);
  const config = T.options({ topic: 'x', genre: 'toon', minutes: 8, story: 'satire', pace: 'fast' });
  const parsed = T.parseBible(require('./fixtures/toon-fake-muse.cjs').bibleText(120, 8), { minutes: 8, story: 'satire' }, { lenient: true });
  const ch = parsed.chapters[2], txt = T.buildChapterInstruction(config, parsed, { marker: 'z', chapter: ch, range: [ch.from, ch.from + 3], previous: [] });
  for (const part of ['HIDDEN POWER', 'planted visibly in the scene BEFORE it fires', 'TRANSIT scene of the hero in the air or rolling', 'EVERY ACTION HAS A VISIBLE MOTIVE', 'X-ray skeleton flash', 'bodybuilder muscles popping out', 'appears only in the beats where it has a JOB']) assert.ok(txt.includes(part), 'chương thiếu ' + part);
  assert.ok(!/are in EVERY scene except WIDE scenes and CAST: NONE scenes, the sidekick visible ON/.test(txt), 'bạn đồng hành không còn bắt buộc có mặt ở mọi cảnh');
});

test('truyện cà khịa là MỘT chuỗi liên hoàn: cảnh sau là hệ quả của cảnh trước, cuối chương văng hero sang chỗ mới, vết tích mang theo, ảnh mốc của cảnh cắt vẽ đúng khoảnh khắc ngay sau', async () => {
  const bible = T.buildBibleInstruction({ story: 'satire', pace: 'fast', minutes: 8 }, { marker: 'z' });
  for (const part of ['UNBROKEN DOMINO CHAIN', 'the viewer never wonders how the hero got there']) assert.ok(bible.includes(part), 'thiếu ' + part);
  const auto = T.buildBibleInstruction({ minutes: 8 }, { marker: 'z' });
  for (const part of ['IF YOU CHOOSE ROAST', 'DOMINO CHAIN', 'LAUNCHED']) assert.ok(auto.includes(part), 'chế độ tự chọn thiếu công thức: ' + part);
  assert.match(T.buildBibleInstruction({ topic: '', minutes: 8 }, { marker: 'z' }), /roasts a parade of ever-bigger animals[^`]*flings the hero into the next place/, 'để trống ý tưởng vẫn bắt Muse nghĩ ra chuỗi chọc → rượt → văng sang chỗ mới');
  const fake = fakeToonMuse({ total: 120, chapters: 13 });
  const { bible: b, config } = await writer(fake).write({ options: { topic: 'x', genre: 'toon', pace: 'fast', minutes: 8, story: 'satire' } });
  const ask = n => T.buildChapterInstruction(config, b, { marker: 'z', chapter: b.chapters[n - 1], range: [b.chapters[n - 1].from, b.chapters[n - 1].to], previous: [] });
  const mid = ask(2), low = ask(b.chapters.findIndex(c => c.arc === 'ĐÁY') + 1);
  for (const part of ['TEASE (', 'ANGER (', 'MISHAP (', 'LAUNCH (', 'FIRST scene of a chapter starts at the exact moment and spot where the previous chapter\'s LAUNCH ended', 'MARKS of what just happened', 'EVERY SCENE IS THE DIRECT CONSEQUENCE OF THE SCENE BEFORE IT', 'Every scene is the DIRECT CONSEQUENCE of the previous one', 'about 80% of the scenes', 'VERY NEXT MOMENT after the previous scene']) assert.ok(mid.includes(part), 'lời nhắc chương thiếu: ' + part);
  assert.ok(!/Every scene is completely different from the previous one/.test(mid), 'bỏ luật «mỗi cảnh khác hẳn cảnh trước» (chống lại việc nối cảnh)');
  assert.match(mid, /Never more than 4 CONTINUE scenes in a row/, 'kiểu cà khịa được nối liền tới 4 cảnh');
  assert.doesNotMatch(low, /LAUNCH \(the hero is flung|TEASE \(/, 'chương đáy lặng không bị công thức rượt đuổi kéo ngược');
  // Các kiểu truyện khác vẫn nối ngắn (nhân vật không trôi dáng), chỉ cà khịa dài hơn.
  assert.equal(T.chainMaxOf('satire'), 5); assert.equal(T.chainMaxOf('heart'), T.MAX_CHAIN); assert.equal(T.chainMaxOf(undefined), T.MAX_CHAIN);
  // Cảnh «cắt» nhưng cùng nhân vật với cảnh trước: ảnh mốc phải vẽ đúng khoảnh khắc ngay sau (cùng vết sưng, bùn…).
  const bb = { ...b, storyKind: 'satire' };
  const cast = bb.cast.slice(0, 2).map(c => c.id);
  const sc = [
    { number: 1, join: 'NEW', cast, frame: 'x '.repeat(25), action: 'a', end: 'The hero flies through the air with swollen lips, heading for the pond.' },
    { number: 2, join: 'NEW', cast, frame: 'The pond at noon, wide shot, the hero lands with a huge splash and swollen lips, the sidekick on its head.', action: 'b', end: 'The hero surfaces.' }
  ];
  const out = T.assemble(bb, sc);
  assert.equal(out[1].join, 'NEW');
  assert.match(out[1].after, /swollen lips, heading for the pond/, 'ghi lại khung cuối cảnh trước để ảnh mốc vẽ đúng khoảnh khắc kế tiếp');
  assert.equal(out[0].after, undefined, 'cảnh đầu phim không có cảnh trước');
  const prompt = T.keyframePrompt(config, bb, out[1], bb.chapters[0]);
  assert.match(prompt, /CONTINUITY: this picture is the VERY NEXT MOMENT after the previous shot[^\n]*swollen lips, heading for the pond/);
  assert.match(prompt, /every mark on them/);
  assert.doesNotMatch(T.keyframePrompt(config, bb, out[0], bb.chapters[0]), /CONTINUITY/);
  // Chuỗi nối của cà khịa dài hơn các kiểu khác, nhưng vẫn bị cắt sau 4 cảnh nối liền.
  const chain = Array.from({ length: 12 }, (_, k) => ({ number: k + 1, join: k === 0 ? 'NEW' : 'CONTINUE', cast, frame: k === 0 ? 'x '.repeat(25) : '', action: 'a' + k, end: 'e' + k }));
  const joins = T.assemble(bb, chain).map(x => x.join);
  assert.deepEqual(joins.slice(0, 6), ['NEW', 'CONTINUE', 'CONTINUE', 'CONTINUE', 'CONTINUE', 'NEW']);
  assert.deepEqual(T.assemble({ ...bb, storyKind: 'heart' }, chain).map(x => x.join).slice(0, 4), ['NEW', 'CONTINUE', 'CONTINUE', 'NEW']);
  // truyện cà khịa cần ≥ 3 mối gieo-gặt (chuỗi đồ vật nối chương), kiểu khác vẫn chỉ cần 2
  const { bibleText } = require('./fixtures/toon-fake-muse.cjs');
  const two = bibleText(60, 8).replace(/\n3 > 8 \|[^\n]*/, '');
  assert.throws(() => T.parseBible(two, { minutes: 8, story: 'satire' }), e => e.fixable && /at least 3 needed/.test(e.fix) && /prop the hero wins/.test(e.fix));
  assert.equal(T.parseBible(two, { minutes: 8 }, { lenient: true }).payoffs.length, 2);
  assert.equal(T.parseBible(two.replace('STORY TYPE: roast', 'STORY TYPE: heartfelt'), { minutes: 8 }).payoffs.length, 2, 'kiểu cảm động chỉ cần 2');
});

test('hồ sơ thiếu sườn truyện: lượt cuối chấp nhận (không mất cả phim), vẫn có vai trò chương; writer thử lại 2 lần rồi chấp nhận', async () => {
  const { bibleText } = require('./fixtures/toon-fake-muse.cjs');
  const bible = T.parseBible(bibleText(60, 8, { spine: false }), { minutes: 8 }, { lenient: true });
  assert.equal(bible.want, '');
  assert.deepEqual(bible.payoffs, []);
  assert.ok(bible.chapters.some(c => c.arc === 'ĐÁY') && bible.chapters.some(c => c.arc === 'GẶT'));
  const fake = fakeToonMuse({ bible: { spine: false } });
  const result = await writer(fake).write({ options: { topic: 'x', genre: 'toon', minutes: 8 } });
  assert.equal(fake.log.bible, 3, 'hỏi lại 2 lần bằng lỗi sửa được rồi chấp nhận ở lượt thứ 3');
  assert.ok(fake.log.instructions[1].includes('DESIRE'), 'lượt 2 nói rõ phần thiếu');
  assert.equal(result.scenes.length, 60);
  const text = T.buildChapterInstruction(result.config, result.bible, { marker: 'z', chapter: result.bible.chapters[0], range: [1, 8], previous: [] });
  assert.doesNotMatch(text, /DESIRE of the main character/, 'không có thì không in dòng rỗng');
});

// ---------- Kịch bản và lời nhắc hoàn toàn bằng tiếng Anh ----------
const VI_MARKS = /[ạảãàáâấầẩẫậăắằẳẵặẹẻẽèéêếềểễệỉĩịọỏõòóôốồổỗộơớờởỡợụủũùúưứừửữựỳỵỷỹđĐ]/;
test('lời nhắc gửi Muse hoàn toàn bằng tiếng Anh (chỉ ý tưởng của người dùng được giữ nguyên), Muse trả lời tiếng Anh thì đọc đủ', async () => {
  const fake = fakeToonMuse({ total: 120, chapters: 13 });
  const result = await writer(fake).write({ options: { topic: 'Chuột nhắt trêu mèo', signature: 'trượt vỏ chuối', genre: 'toon', pace: 'fast', minutes: 8, story: 'satire' } });
  assert.ok(fake.log.instructions.length > 10);
  for (const text of fake.log.instructions) {
    const rest = text.replace('Chuột nhắt trêu mèo', '').replace('trượt vỏ chuối', '');
    assert.doesNotMatch(rest, VI_MARKS, 'lời nhắc còn chữ tiếng Việt: ' + (VI_MARKS.exec(rest) ? rest.slice(Math.max(0, VI_MARKS.exec(rest).index - 40), VI_MARKS.exec(rest).index + 40) : ''));
    assert.match(text, /write EVERYTHING in English/);
  }
  assert.doesNotMatch(result.bible.title + result.bible.plot + result.bible.chapters.map(c => c.title + c.beats).join(' '), VI_MARKS, 'hồ sơ phim lưu bằng tiếng Anh');
  assert.equal(result.bible.storyKind, 'satire');
  assert.ok(result.bible.cast.every(c => /^[\x20-\x7e]+$/.test(c.role + c.lock)), 'vai và nhận dạng nhân vật là tiếng Anh nên prompt clip không lẫn tiếng Việt');
});

test('khuôn tiếng Việt cũ (bản nháp / Muse lỡ trả lời tiếng Việt) vẫn đọc được: hồ sơ, vai trò chương, loại cảnh RƯỢT / QUANG CẢNH', async () => {
  const { bibleTextVi, sceneText } = require('./fixtures/toon-fake-muse.cjs');
  const bible = T.parseBible(bibleTextVi(60, 8), { minutes: 8 });
  assert.equal(bible.storyKind, 'satire');
  assert.deepEqual(bible.chapters.map(c => c.arc), ['MỞ', 'LEO THANG', 'LEO THANG', 'ĐẢO CHIỀU', 'LEO THANG', 'ĐÁY', 'GẶT', 'KẾT']);
  assert.match(bible.want, /bánh sinh nhật/);
  assert.equal(bible.payoffs.length, 3);
  const scenes = T.parseScenes([sceneText(7, { lang: 'vi' }), sceneText(10, { lang: 'vi' })].join('\n\n'), { minutes: 8 });
  assert.deepEqual(scenes.map(s => [s.number, s.join, s.noCast, s.kind]), [[7, 'NEW', true, 'QUANG CẢNH'], [10, 'CONTINUE', false, 'RƯỢT']]);
  assert.match(scenes[0].point, /vịt và ếch/);
  const full = await writer(fakeToonMuse({ lang: 'vi' })).write({ options: { topic: 'x', genre: 'toon', minutes: 8 } });
  assert.equal(full.scenes.length, 60);
  assert.equal(full.bible.chapters.find(c => c.arc === 'ĐÁY') !== undefined, true);
  // tên vai trò chương và loại cảnh viết bằng tiếng Anh đều nhận
  const eng = T.parseBible(require('./fixtures/toon-fake-muse.cjs').bibleText(60, 8), { minutes: 8 });
  assert.deepEqual(eng.chapters.map(c => c.arc), bible.chapters.map(c => c.arc));
  for (const [text, arc] of [['Opening', 'MỞ'], ['Escalation', 'LEO THANG'], ['Turning point', 'ĐẢO CHIỀU'], ['Low point', 'ĐÁY'], ['Payoff', 'GẶT'], ['Ending', 'KẾT']]) {
    const row = require('./fixtures/toon-fake-muse.cjs').bibleText(60, 8).replace('| OPENING', '| ' + text);
    if (text === 'Opening') assert.equal(T.parseBible(row, { minutes: 8 }).chapters[0].arc, arc);
  }
});

test('mốc giây trong lời nhắc («0-3s», «at 4s», «shot number 5») bị chuyển thành lời để mô hình video không vẽ chữ số lên hình', async () => {
  assert.equal(T.plainTimes('Medium shot number 5. 0-3s the duck waddles; 3-5s it trips; at 4s the frog jumps.'), 'Medium shot. the duck waddles; it trips; the frog jumps.');
  assert.doesNotMatch(T.plainTimes('For 2.5 seconds the goose glares, then 3 s later it charges'), /\d/);
  assert.equal(T.plainTimes('the duck eats 3 cherries'), 'the duck eats 3 cherries', 'số lượng thật không bị đụng');
  const result = await writer(fakeToonMuse()).write({ options: { topic: 'x', genre: 'toon', minutes: 8 } });
  const jobs = P.buildJobs(result.config, result.bible, result.scenes, { storyId: 'HH-x' });
  const shots = jobs.filter(j => j.phase === 'clip').map(j => j.prompt.split('\n').find(l => l.startsWith('SHOT:')));
  assert.ok(shots.length === 60 && shots.every(l => !/\d/.test(l)), 'dòng SHOT không còn chữ số');
});

test('hồ sơ ở các lượt đầu phải đủ nhân vật và đủ địa điểm; lượt cuối chấp nhận để không mất cả phim', () => {
  const { bibleText } = require('./fixtures/toon-fake-muse.cjs');
  const few = bibleText(60, 8, { cast: 2 });
  assert.throws(() => T.parseBible(few, { minutes: 8, story: 'satire' }), e => e.fixable && /CAST has only 2 characters/.test(e.fix));
  const same = bibleText(60, 8, { places: false });
  assert.throws(() => T.parseBible(same, { minutes: 8, story: 'satire' }), e => e.fixable && /only 1 different places/.test(e.fix));
  const ok = T.parseBible(few, { minutes: 8, story: 'satire' }, { lenient: true });
  assert.equal(ok.cast.length, 2);
  assert.equal(T.parseBible(bibleText(60, 8, { kind: 'heartfelt' }), { minutes: 8 }).storyKind, 'heart');
  assert.throws(() => T.parseBible(bibleText(60, 8, { cast: 2, kind: 'heartfelt' }), { minutes: 8 }), e => /needs at least 3/.test(e.fix), 'kiểu cảm động cần ít nhất 3 nhân vật');
});

test('luật cấp chương (cà khịa – rượt đuổi): thiếu cảnh CHASE / GAG thì writer đòi viết lại chương, lần sau đạt thì nhận', async () => {
  const base = fakeToonMuse(), seen = new Set();
  const ask = async (muse, instruction) => {
    const reply = await base.ask(muse, instruction);
    const key = /Now write scenes (\d+-\d+)/.exec(instruction);
    if (key && !seen.has(key[1])) { seen.add(key[1]); return reply.replace(/TYPE: (?:CHASE|GAG)/g, 'TYPE: SETUP'); }
    return reply;
  };
  const result = await writer({ ask }).write({ options: { topic: 'x', genre: 'toon', minutes: 8, story: 'satire' } });
  assert.equal(result.scenes.length, 60);
  const fixes = base.log.instructions.filter(x => /^FIX - /m.test(x) && /TYPE = (?:CHASE|GAG)/.test(x));
  assert.ok(fixes.length >= 3, 'chương leo thang / gặt bị đòi viết lại có nêu rõ thiếu CHASE hoặc GAG: ' + fixes.length);
  assert.ok(fixes.every(x => /silly stunt|CHASE \(a real chase/.test(x)));
  assert.ok(result.scenes.filter(s => /CHASE/.test(s.kind)).length >= 10, 'cảnh RƯỢT thật có mặt trong kết quả');
  // kiểu cảm động / bài học không bị luật rượt đuổi
  const heart = T.checkStructure([], [1, 8], { story: 'heart' }, { storyKind: 'heart', chapters: [], cast: [] }, { n: 2, arc: 'LEO THANG' });
  assert.deepEqual(heart, []);
});

test('cảnh «nối» mà cả dàn nhân vật khác cảnh trước thì cắt sang ảnh mốc mới (không dùng khung cuối cảnh trước)', () => {
  const bible = { cast: [{ id: 'A' }, { id: 'B' }, { id: 'C' }, { id: 'D' }], chapters: [{ from: 1, to: 9, arc: 'MỞ', title: 'x' }] };
  const long = 'the goose honks at the boar while the bear watches from the rock behind them in the warm morning light';
  const scenes = [
    { number: 1, join: 'NEW', cast: ['A', 'B'], frame: long, action: 'one', end: 'A and B stand together on the log' },
    { number: 2, join: 'CONTINUE', cast: ['B', 'A'], frame: '', action: 'two', end: 'they run' },     // cùng dàn → vẫn nối
    { number: 3, join: 'CONTINUE', cast: ['C', 'D'], frame: '', action: long, end: 'C and D hide' },  // khác hẳn dàn → phải là NEW
    { number: 4, join: 'CONTINUE', cast: ['C'], frame: '', action: 'four', end: 'done' }              // cùng dàn với cảnh 3 → nối
  ];
  const out = T.assemble(bible, scenes);
  assert.deepEqual(out.map(s => s.join), ['NEW', 'CONTINUE', 'NEW', 'CONTINUE']);
  assert.equal(out[2].frame, long.slice(0, 300), 'khung đầu lấy từ chính cảnh mới, không phải «khoảnh khắc ngay sau» của cảnh trước');
});

test('luật gag: mỗi chương một mánh khác, đặt bẫy trước, nguy hiểm thật rồi mới thoát, giới hạn mắt xoáy', () => {
  const text = T.buildBibleInstruction({ topic: 'Cầy mangut và quả xoài', minutes: 8 });
  for (const part of ['GAG CRAFT', 'RULE OF THREE', 'SET IT UP', 'at most TWICE in the whole film', 'BACKFIRES', 'PRIZE is in real danger', 'DIFFERENT each chapter', 'ORIGINAL AND GRIPPING', 'THREE different story ideas', 'CAUSE AND EFFECT', 'ONE SURPRISE', 'HOOK:', 'SET PIECE', 'CLIFFHANGER']) assert.ok(text.includes(part), part);
  assert.equal(T.MAX_CHAIN, 3, 'nối liền tối đa 2 cảnh liên tiếp (nhân vật không trôi dáng)');
  assert.deepEqual(T.MINUTES, [7, 8, 9, 10], 'độ dài phim giữ 7–10 phút');
});

test('hiệu ứng và tiếng cười tự tổng hợp mặc định TẮT: lời nhắc không đòi điểm hiệu ứng, bật lên mới có', () => {
  assert.equal(T.options({ topic: 'x' }).synth, false);
  assert.equal(T.options({ topic: 'x', synth: true }).synth, true);
  const off = T.buildBibleInstruction({ topic: 'x', minutes: 8 });
  assert.doesNotMatch(off, /sound-effect points/);
});
