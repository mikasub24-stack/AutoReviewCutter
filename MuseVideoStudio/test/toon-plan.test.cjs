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
  assert.equal(result.bible.cast.length, 2);
  assert.equal(result.bible.chapters.length, 8);
  const lowChapter = result.bible.chapters.find(c => c.arc === 'ĐÁY');
  const quiet = s => s.number >= lowChapter.from && s.number <= lowChapter.to;
  assert.ok(result.scenes.every(s => s.narration === '' && Array.isArray(s.fx) && (quiet(s) || s.fx.length >= 3)), 'không lời; mỗi cảnh có điểm hiệu ứng (trừ chương ĐÁY lặng)');
  assert.ok(result.scenes.some(s => s.fx.some(e => e.tag === 'laugh')));
  let run = 0, best = 0;
  for (const s of result.scenes) { run = s.join === 'CONTINUE' ? run + 1 : 0; best = Math.max(best, run); }
  assert.ok(best <= T.MAX_CHAIN - 1, 'chuỗi nối tối đa ' + (T.MAX_CHAIN - 1));
  assert.ok(result.scenes.filter(s => wide(s.number)).every(s => s.join === 'NEW' && s.noCast));
  assert.ok(fake.log.chapter.every(([a, b]) => b - a + 1 <= T.PART_SCENES));
  assert.equal(drafts.at(-1), 60);
  assert.ok(fake.log.instructions.some(x => /KHÔNG LỜI/.test(x)), 'lời nhắc nói rõ không lời');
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
  assert.match(notes, /Vịt con và ếch tinh nghịch/);
  assert.match(notes, /nội dung bị thay đổi hoặc tổng hợp/i);
});

test('thiếu cảnh: hỏi lại đúng phần thiếu như phim tài liệu', async () => {
  const fake = fakeToonMuse({ drop: (n, attempt) => attempt === 1 && n === 12 });
  const result = await writer(fake).write({ options: { topic: 'x', genre: 'toon', minutes: 8 } });
  assert.equal(result.scenes.length, 60);
  assert.ok(fake.log.instructions.some(x => /Thiếu cảnh: 12/.test(x)));
});

test('để trống ý tưởng: lời nhắc bảo Muse tự nghĩ, có ý tưởng thì đưa ý tưởng làm dữ liệu', () => {
  const blank = T.buildBibleInstruction({ topic: '', minutes: 8 }, { marker: 'abc' });
  assert.match(blank, /KHÔNG ĐƯA Ý TƯỞNG/);
  assert.doesNotMatch(blank, /Ý TƯỞNG \/ NHÂN VẬT CỦA NGƯỜI LÀM PHIM/);
  const given = T.buildBibleInstruction({ topic: 'Mèo và chuột', minutes: 8 }, { marker: 'abc' });
  assert.match(given, /Ý TƯỞNG \/ NHÂN VẬT CỦA NGƯỜI LÀM PHIM[^\n]*Mèo và chuột/);
  assert.doesNotMatch(given, /KHÔNG ĐƯA Ý TƯỞNG/);
  assert.match(P.storyIdBase(P.options({ topic: '', genre: 'toon' })), /^HH-phim$/);
  assert.throws(() => P.buildBibleInstruction(P.options({ topic: '' }), {}), 'phim tài liệu vẫn bắt buộc có chủ đề');
});

// ---------- Sườn truyện: phim không lời phải kể được một câu chuyện có ý nghĩa ----------
test('tuỳ chọn kiểu truyện: hợp lệ thì giữ, lạ thì về «auto»; lời nhắc nêu đúng kiểu và đòi sườn truyện', () => {
  assert.equal(T.options({ story: 'heart' }).story, 'heart');
  assert.equal(T.options({ story: 'bậy' }).story, 'auto');
  assert.equal(T.options({}).story, 'auto');
  const satire = T.buildBibleInstruction({ story: 'satire', minutes: 8 }, { marker: 'a1' });
  assert.match(satire, /CÀ KHỊA – RƯỢT ĐUỔI \(công thức phim viral/);
  assert.match(satire, /QUẢ BÁO/);
  const auto = T.buildBibleInstruction({ minutes: 8 }, { marker: 'a1' });
  assert.match(auto, /tự CHỌN MỘT kiểu/);
  for (const need of ['KIỂU TRUYỆN:', 'KHÁT VỌNG:', 'ĐIỂM YẾU:', 'VẬT BIỂU TƯỢNG:', 'THÔNG ĐIỆP:', 'GIEO-GẶT:', 'vai trò: MỞ | LEO THANG | ĐẢO CHIỀU | ĐÁY | GẶT | KẾT']) assert.ok(auto.includes(need), 'khuôn trả lời thiếu ' + need);
  assert.match(auto, /TẮT TIẾNG/);
  assert.match(auto, /ít nhất 3 cặp GIEO–GẶT/);
});

test('hồ sơ phim: đọc đủ khát vọng, điểm yếu, vật biểu tượng, thông điệp, gieo-gặt và vai trò từng chương (có đáy lặng và gặt)', async () => {
  const fake = fakeToonMuse();
  const { bible } = await writer(fake).write({ options: { topic: 'x', genre: 'toon', minutes: 8, story: 'satire' } });
  assert.equal(bible.storyKind, 'satire');
  assert.match(bible.want, /bánh sinh nhật/);
  assert.match(bible.symbol, /cherry/);
  assert.match(bible.moral, /Chia nhau/);
  assert.equal(bible.payoffs.length, 3);
  assert.deepEqual(bible.chapters.map(c => c.arc), ['MỞ', 'LEO THANG', 'LEO THANG', 'ĐẢO CHIỀU', 'LEO THANG', 'ĐÁY', 'GẶT', 'KẾT']);
});

test('Muse không ghi vai trò chương: tool tự gán MỞ … ĐÁY, GẶT, KẾT; ép chương đầu là MỞ, cuối là KẾT', async () => {
  const fake = fakeToonMuse({ bible: { arcs: false } });
  const { bible } = await writer(fake).write({ options: { topic: 'x', genre: 'toon', minutes: 8 } });
  assert.deepEqual(bible.chapters.map(c => c.arc), T.arcDefaults(8));
  assert.ok(bible.chapters.some(c => c.arc === 'ĐÁY') && bible.chapters.some(c => c.arc === 'GẶT'));
  const wrong = T.parseBible(require('./fixtures/toon-fake-muse.cjs').bibleText(60, 8, { arcs: true }).replace('| MỞ', '| LEO THANG').replace(/\| ĐÁY/, '| LEO THANG').replace(/\| GẶT/, '| LEO THANG'), { minutes: 8 });
  assert.equal(wrong.chapters[0].arc, 'MỞ');
  assert.ok(wrong.chapters.some(c => c.arc === 'ĐÁY') && wrong.chapters.some(c => c.arc === 'GẶT'), 'thiếu đáy / gặt thì tool tự đặt');
});

test('hồ sơ thiếu sườn truyện: báo lỗi sửa được, nêu đúng phần thiếu để Muse viết lại', () => {
  const { bibleText } = require('./fixtures/toon-fake-muse.cjs');
  try { T.parseBible(bibleText(60, 8, { spine: false }), { minutes: 8 }); assert.fail('phải báo lỗi'); } catch (e) {
    assert.equal(e.fixable, true);
    for (const m of ['KHÁT VỌNG', 'ĐIỂM YẾU', 'VẬT BIỂU TƯỢNG', 'THÔNG ĐIỆP', 'GIEO-GẶT']) assert.match(e.fix, new RegExp(m));
  }
});

test('lời nhắc từng chương: có sườn truyện, vai trò chương, kiểu truyện, dòng Ý; chương ĐÁY cấm gag và tiếng cười; chương cuối phản chiếu cảnh mở', async () => {
  const fake = fakeToonMuse();
  const { bible, config } = await writer(fake).write({ options: { topic: 'x', genre: 'toon', minutes: 8, story: 'satire' } });
  const ask = (n, ctx = {}) => T.buildChapterInstruction(config, bible, { marker: 'z', chapter: bible.chapters[n - 1], range: [bible.chapters[n - 1].from, bible.chapters[n - 1].to], previous: [], ...ctx });
  const first = ask(1), low = ask(6), last = ask(8, { opening: { frame: 'Wide shot of the garden at dawn, duckling asleep by the cake' } });
  for (const text of [first, low, last]) {
    assert.match(text, /KHÁT VỌNG của nhân vật chính/);
    assert.match(text, /VẬT BIỂU TƯỢNG/);
    assert.match(text, /GIEO-GẶT:\n1 > 7/);
    assert.match(text, /\nÝ: <một câu tiếng Việt/);
    assert.match(text, /VAI TRÒ CỦA CHƯƠNG NÀY TRONG TRUYỆN:/);
    assert.match(text, /Với kiểu CÀ KHỊA – RƯỢT ĐUỔI/);
  }
  assert.match(first, /MỞ ĐẦU: trong 3 cảnh đầu/);
  assert.match(low, /ĐIỂM THẤP NHẤT \(khoảnh khắc lặng\): KHÔNG gag/);
  assert.match(low, /CHƯƠNG ĐÁY \(lặng\): mục HIỆU ỨNG chỉ được dùng các thẻ drip, sparkle, whoosh, plop, aww/);
  assert.doesNotMatch(first, /CHƯƠNG ĐÁY \(lặng\)/);
  assert.match(last, /KẾT: một cú chốt/);
  assert.match(last, /phản chiếu cảnh mở phim[^\n]*duckling asleep by the cake/);
  assert.match(first, /6 \| Chương 6 \| ĐÁY/, 'dàn ý ghi vai trò từng chương');
});

test('cảnh có dòng Ý được đọc và đưa vào bối cảnh các cảnh trước; chương ĐÁY chỉ giữ tiếng nhẹ, không còn cười', async () => {
  const fake = fakeToonMuse();
  const result = await writer(fake).write({ options: { topic: 'x', genre: 'toon', minutes: 8 } });
  assert.ok(result.scenes.every(s => /vịt và ếch lại hơn thua/.test(s.point)));
  const low = result.bible.chapters.find(c => c.arc === 'ĐÁY'), good = result.bible.chapters.find(c => c.arc === 'LEO THANG');
  assert.ok(low && good);
  const shot = T.assemble(result.bible, result.scenes);
  const inLow = shot.filter(s => s.number >= low.from && s.number <= low.to), inGood = shot.filter(s => s.number >= good.from && s.number <= good.to);
  assert.ok(inLow.every(s => s.fx.every(e => T.QUIET_FX.includes(e.tag))), 'chương ĐÁY không còn laugh / giggle / boing');
  assert.ok(inGood.some(s => s.fx.some(e => e.tag === 'laugh')), 'chương thường vẫn có tiếng cười');
  const text = T.buildChapterInstruction(result.config, result.bible, { marker: 'z', chapter: result.bible.chapters[1], range: [9, 16], previous: result.scenes.slice(5, 8) });
  assert.match(text, /\| ý: Cảnh 8: vịt và ếch/);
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
  assert.match(notes, /Điều người xem mang về: Chia nhau/);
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
  const { bible, config } = await writer(fake).write({ options: { topic: 'x', genre: 'toon', pace: 'fast', minutes: 8, story: 'satire' } });
  assert.equal(config.seconds, 4);
  const text = T.buildChapterInstruction(config, bible, { marker: 'z', chapter: bible.chapters[1], range: [bible.chapters[1].from, bible.chapters[1].to], previous: [] });
  assert.match(text, /MỘT cú máy liền 4 giây/);
  assert.match(text, /0–1\.5 s thiết lập, 1\.5–2\.5 s cú chốt[^\n]*2\.5–4 s phản ứng/);
  assert.match(text, /1–3 điểm mỗi cảnh/);
  assert.match(text, /NHỊP NHANH \(mỗi cảnh chỉ 4 giây/);
  assert.doesNotMatch(T.buildChapterInstruction(T.options({ minutes: 8 }), bible, { marker: 'z', chapter: bible.chapters[1], range: [9, 16], previous: [] }), /NHỊP NHANH/);
  assert.match(fake.log.instructions[0], /nhịp NHANH kiểu video viral/);
  assert.match(fake.log.instructions[0], /Dàn ý có 13 chương/, 'nhịp nhanh 8 phút: khoảng 9 cảnh mỗi chương');
  assert.equal(bible.total, 120);
  const jobs = P.buildJobs(config, bible, (await writer(fakeToonMuse({ total: 120, chapters: 13 })).write({ options: { topic: 'x', genre: 'toon', pace: 'fast', minutes: 8 } })).scenes, { storyId: 'HH-x' });
  assert.ok(jobs.filter(j => j.phase === 'clip').every(j => j.durationSeconds === 4 && /Create a 4-second/.test(j.prompt)));
  assert.deepEqual(T.parseFx('1:boing, 3.9:bonk, 6:laugh', 4).map(e => e.tag), ['boing', 'bonk', 'laugh']);
  assert.ok(T.parseFx('1:boing, 3.9:bonk, 6:laugh', 4).every(e => e.t <= 3.85), 'giây bị kẹp trong cảnh 4 giây');
});

test('công thức cà khịa – rượt đuổi của video mẫu: chọc → nổi giận → rượt → mẹo thoát → quả báo, mỗi chương một loài, có bạn đồng hành', () => {
  const text = T.buildBibleInstruction({ story: 'satire', pace: 'fast', minutes: 8 }, { marker: 'z' });
  for (const part of ['CHỌC', 'NỔI GIẬN', 'RƯỢT ĐUỔI', 'MẸO THOÁT', 'QUẢ BÁO', 'MỖI CHƯƠNG MỘT LOÀI MỚI', 'BẠN ĐỒNG HÀNH', 'ĐẶC ĐIỂM LẠ']) assert.ok(text.includes(part), 'thiếu ' + part);
  assert.match(text, /KHÔNG chữ trên hình/);
  assert.ok(T.MAX_CAST >= 8, 'mỗi loài bị chọc là một nhân vật phụ có ảnh riêng');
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
  assert.ok(fake.log.instructions[1].includes('KHÁT VỌNG'), 'lượt 2 nói rõ phần thiếu');
  assert.equal(result.scenes.length, 60);
  const text = T.buildChapterInstruction(result.config, result.bible, { marker: 'z', chapter: result.bible.chapters[0], range: [1, 8], previous: [] });
  assert.doesNotMatch(text, /KHÁT VỌNG của nhân vật chính/, 'không có thì không in dòng rỗng');
});
