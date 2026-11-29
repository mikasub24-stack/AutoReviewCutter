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
  assert.ok(result.scenes.every(s => s.narration === '' && Array.isArray(s.fx) && s.fx.length >= 3), 'không lời; mỗi cảnh có điểm hiệu ứng');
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
