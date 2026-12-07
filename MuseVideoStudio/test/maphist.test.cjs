const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const zlib = require('node:zlib');
const { spawnSync } = require('node:child_process');
const Geo = require('../src/maphist-geo.js');
const Plan = require('../src/maphist-plan.js');
const { createMapWriter } = require('../src/maphist-write.cjs');
const { createMapService, artFingerprint, matchingArtFile, audioPlan, videoArgs, cleanName, FPS } = require('../src/maphist-service.cjs');
const { fakeMapMuse } = require('./fixtures/maphist-fake-muse.cjs');

const raw = JSON.parse(zlib.gunzipSync(fs.readFileSync(path.join(__dirname, '../src/assets/maphist/world.json.gz'))));
const geo = Geo.build(raw);
const sample = JSON.parse(fs.readFileSync(path.join(__dirname, 'fixtures/maphist-sample.json'), 'utf8'));
const copy = x => JSON.parse(JSON.stringify(x));

// ---------- dữ liệu bản đồ ----------
test('dữ liệu bản đồ: đủ nước + tỉnh, tra tên không phân biệt dấu/hoa thường, ưu tiên tỉnh của nước chính', () => {
  assert.ok(geo.countries.length >= 230);
  assert.equal(geo.resolve('Indonesia')[0].a3, 'IDN');
  assert.equal(geo.resolve('  viet nam ')[0].a3, 'VNM', 'bỏ dấu cách thừa, khớp tên có alias');
  assert.equal(geo.resolve('VIETNAM')[0].a3, 'VNM');
  const barat = geo.resolve('Jawa Barat', 'IDN');
  assert.equal(barat.length, 1);
  assert.equal(barat[0].kind, 'province');
  assert.equal(barat[0].a3, 'IDN');
  assert.ok(!geo.resolve('Atlantis Prime') || geo.resolve('Atlantis Prime').length === 0, 'tên lạ thì không khớp');
  assert.ok(geo.provinceNames.get('IDN').includes('Jawa Barat'));
  for (const u of geo.countries.slice(0, 20)) assert.ok(u.rings.length && u.area >= 0 && u.bb[2] >= u.bb[0]);
});

test('vùng tròn (circles) thành đơn vị B:lon,lat,km và đọc lại đúng', () => {
  const key = Geo.blobKey(35.2, 31.7, 120);
  assert.match(key, /^B:/);
  assert.deepEqual(Geo.parseBlob(key), { lon: 35.2, lat: 31.7, km: 120 });
  assert.equal(Geo.parseBlob('C:IDN'), null);
});

// ---------- kịch bản + dòng thời gian ----------
test('ảnh bìa phóng vào phần lãnh thổ chính: coreBox bỏ đảo xa nhỏ (Nhật không bị kéo ra tận Ogasawara), giữ đủ đảo lớn', () => {
  const jp = geo.byA3.get('JPN'), core = Geo.coreBox(jp);
  assert.ok(jp.bb[2] > 148 || jp.bb[0] < 128 || jp.bb[1] < 26, 'hộp bao đầy đủ của Nhật vươn ra đảo xa: ' + jp.bb);
  assert.ok(core[2] < 147 && core[1] > 29, 'hộp bao phần chính bỏ đảo xa (đông < 147°E, nam > 29°N): ' + core);
  assert.ok(core[0] < 131.5 && core[3] > 45 && core[2] > 144, 'vẫn đủ Kyushu, Hokkaido và Honshu: ' + core);
  const area = b => (b[2] - b[0]) * (b[3] - b[1]);
  assert.ok(area(core) < area(jp.bb) * .55, 'phần chính nhỏ hơn hẳn: ' + area(core).toFixed(0) + ' / ' + area(jp.bb).toFixed(0));
  // Cả nhóm tỉnh (thế lực gồm nhiều tỉnh): đảo xa của MỘT tỉnh lớn (Amami của Kagoshima, Ryukyu của Okinawa) không được kéo hộp bao xuống tận 24°N.
  const prefs = geo.provinceIndex.get('JPN'), groupCore = Geo.coreBoxOf(prefs), perUnit = prefs.map(u => Geo.coreBox(u)).reduce((a, b) => [Math.min(a[0], b[0]), Math.min(a[1], b[1]), Math.max(a[2], b[2]), Math.max(a[3], b[3])]);
  assert.ok(groupCore[1] > 30 && groupCore[2] < 147, 'nhóm 47 tỉnh: hộp bao phần chính bỏ Amami / Ryukyu: ' + groupCore);
  assert.ok(perUnit[1] < 28, 'tính từng tỉnh riêng thì Amami vẫn kéo xuống: ' + perUnit[1] + ' (đây là lý do phải gom cả nhóm)');
  assert.ok(groupCore[0] < 131.5 && groupCore[3] > 45 && groupCore[2] > 144, 'vẫn đủ Kyushu, Hokkaido và Honshu: ' + groupCore);
  const tiny = geo.byA3.get('VAT') || geo.countries.slice().sort((a, b) => a.area - b.area)[0];
  assert.deepEqual(Geo.coreBox(tiny).length, 4);
  for (const u of geo.countries) { const c = Geo.coreBox(u); assert.ok(c[0] >= u.bb[0] - 1e-9 && c[2] <= u.bb[2] + 1e-9 && c[1] >= u.bb[1] - 1e-9 && c[3] <= u.bb[3] + 1e-9 && c[2] >= c[0] && c[3] >= c[1], u.a3 + ' hộp bao phần chính nằm trong hộp bao đủ'); }
});

test('chuẩn hóa kịch bản mẫu: không lỗi, vùng đổi thành đơn vị, nhãn năm đúng', () => {
  const { script, issues } = Plan.normalizeScript(copy(sample), geo);
  assert.deepEqual(issues, []);
  assert.equal(script.eras.length, 3);
  assert.ok(script.eras.every(e => e.realms.every(r => r.units.length > 0)));
  assert.equal(Plan.yearLabel(-44), '44 BC');
  assert.equal(Plan.yearLabel(476), '476 AD');
  assert.equal(Plan.yearLabel(1945), '1945');
});

test('chuẩn hóa: báo vùng không có trong dữ liệu, thiếu lời đọc, năm không tăng', () => {
  const bad = copy(sample);
  bad.eras[0].realms[0].regions.push('Atlantis Prime');
  bad.eras[1].narration = '';
  const { script, issues } = Plan.normalizeScript(bad, geo);
  const text = issues.map(x => x.text).join('\n');
  assert.match(text, /Atlantis Prime/);
  assert.equal(script.eras[0].realms[0].unknown.includes('Atlantis Prime'), true);
  assert.match(text, /lời đọc/i);
});

test('dòng thời gian: intro → các giai đoạn → outro, tổng = intro + Σ giai đoạn + outro, mỗi giai đoạn đủ dài cho lời đọc', () => {
  const { script } = Plan.normalizeScript(copy(sample), geo);
  const tl = Plan.compile(script, geo, { durations: [10, 0, 14] });
  const total = tl.introEnd + tl.eras.reduce((s, e) => s + e.dur, 0) + Plan.OUTRO;
  assert.ok(Math.abs(tl.total - total) < 1e-9);
  assert.ok(tl.eras[0].dur >= 10 + Plan.LEAD, 'đủ lời đọc thật');
  assert.ok(tl.eras[1].dur >= 8.5, 'giai đoạn không có độ dài thật vẫn đủ ngắn nhất');
  assert.equal(tl.eras[0].start, tl.introEnd);
  assert.equal(tl.eras[1].start, tl.eras[0].end);
  assert.equal(Plan.stateAt(tl, 0.5).phase, 'intro');
  const mid = Plan.stateAt(tl, tl.eras[1].start + 4);
  assert.equal(mid.phase, 'era');
  assert.equal(mid.index, 1);
  assert.ok(mid.cam.span > 1 && mid.cam.span <= 360);
  assert.equal(Plan.stateAt(tl, tl.total - 1).phase, 'outro');
  assert.ok(tl.milestones.length <= 9 && tl.milestones[0].era === 0 && tl.milestones.at(-1).era === tl.eras.length - 1);
});

test('bộ đếm năm / dân số chạy tăng dần và dừng đúng số của giai đoạn', () => {
  const { script } = Plan.normalizeScript(copy(sample), geo);
  const tl = Plan.compile(script, geo, { durations: [8, 8, 8] });
  let last = -Infinity;
  for (let t = tl.introEnd; t < tl.outroStart; t += 0.25) {
    const c = Plan.counterAt(Plan.stateAt(tl, t));
    assert.ok(c.yearF >= last - 1e-9, `năm không lùi tại ${t}`);
    last = c.yearF;
  }
  for (const e of tl.eras) {
    const c = Plan.counterAt(Plan.stateAt(tl, e.end - 0.2));
    assert.equal(Math.round(c.yearF), e.year);
    assert.equal(c.pop, e.population);
  }
});

test('phụ đề từng từ: câu chia thành cụm, chỉ số từ đang đọc tăng đều và đọc hết cụm cuối', () => {
  const edited = copy(sample);
  edited.eras[0].narration = 'In 1350, the kingdom of Majapahit rose on Java. It ruled the sea lanes, and its merchants grew rich, until rivals came from far across the ocean.';
  const { script } = Plan.normalizeScript(edited, geo);
  const era = Plan.compile(script, geo, { durations: [12, 12, 12] }).eras[0];
  const chunks = Plan.chunksOf(era.narration);
  assert.ok(chunks.length >= 2, `chia ${chunks.length} cụm`);
  assert.equal(chunks.flatMap(c => c.words).map(w => w.w).join(' '), Plan.flat(era.narration), 'ghép các cụm lại đúng nguyên lời đọc');
  let lastChunk = -1, lastDone = -1;
  for (let local = 0; local <= era.dur; local += 0.1) {
    const s = Plan.subtitleAt(era, local);
    assert.ok(s.index >= lastChunk, 'cụm không lùi');
    if (s.index === lastChunk) assert.ok(s.done >= lastDone, 'từ không lùi trong cụm');
    lastChunk = s.index; lastDone = s.done;
    assert.ok(s.within >= 0 && s.within <= 1);
  }
  assert.equal(lastChunk, chunks.length - 1);
  const first = Plan.subtitleAt(era, 0);
  assert.equal(first.index, 0);
  assert.equal(first.done, 0, 'trước khi giọng bắt đầu chưa từ nào được đọc');
  assert.equal(first.entered, 0);
  const end = Plan.subtitleAt(era, era.dur);
  assert.equal(end.done, end.chunk.words.length, 'đọc hết cụm cuối');
});

test('màu pigment lấy từ cờ: có sắc, không trắng/đen', () => {
  const { pigment } = require('../src/maphist-draw.js');
  for (const realm of [{ colors: ['#ffffff', '#d62839'] }, { colors: ['#000000', '#ffffff', '#21468b'] }, { color: '#fafafa' }, { color: '#010101' }]) {
    const c = pigment(realm), n = parseInt(c.slice(1), 16), r = n >> 16, g = (n >> 8) & 255, b = n & 255, lum = (.3 * r + .59 * g + .11 * b) / 255;
    assert.match(c, /^#[0-9a-f]{6}$/);
    assert.ok(lum > .1 && lum < .66, `${c} lum=${lum}`);
  }
});

// ---------- Muse soạn kịch bản ----------
const writer = (fake, extra = {}) => createMapWriter({ ask: fake.ask, geo, delay: async () => {}, ...extra });

test('Muse soạn: dàn ý rồi các lượt ≤5 giai đoạn, đủ giai đoạn, lưu nháp sau mỗi lượt', async () => {
  const fake = fakeMapMuse({ eras: 12 }), drafts = [];
  const w = writer(fake);
  const result = await w.write({ options: { topic: 'History of Testland', minutes: 3 }, onDraft: d => drafts.push(Object.keys(d.items).length) });
  assert.equal(fake.log.outline, 1);
  assert.deepEqual(fake.log.eras, [[1, 5], [6, 10], [11, 12]]);
  assert.equal(result.script.eras.length, 12);
  assert.equal(result.script.title, 'History of Testland');
  assert.deepEqual(drafts, [0, 5, 10, 12]);
  const { issues } = Plan.normalizeScript(result.script, geo);
  assert.deepEqual(issues, []);
  assert.match(fake.log.instructions[2], /GIAI ĐOẠN NGAY TRƯỚC/, 'lượt sau biết giai đoạn ngay trước để nối màu');
  assert.equal(w.status().busy, false);
  assert.equal(w.status().done, 12);
});

test('Muse bỏ sót giai đoạn: hỏi lại chỉ phần thiếu', async () => {
  const fake = fakeMapMuse({ eras: 12, drop: (n, attempt) => n === 7 && attempt === 1 });
  const result = await writer(fake).write({ options: { topic: 'x y z', minutes: 3 } });
  assert.equal(result.script.eras.length, 12);
  assert.ok(fake.log.eras.some(([a, b]) => a === 7 && b === 7), 'lần hai chỉ xin giai đoạn 7');
  assert.match(fake.log.instructions.find(x => /từ 7 đến 7/.test(x)), /SỬA LỖI/);
});

test('vùng sai tên mãi: lượt cuối vẫn nhận (để người dùng sửa ở bước xem lại) và báo lỗi khi chuẩn hóa', async () => {
  const fake = fakeMapMuse({ eras: 12, badRegion: 4 });
  const result = await writer(fake).write({ options: { topic: 'x y z', minutes: 3 } });
  assert.equal(result.script.eras.length, 12);
  assert.equal(fake.log.eras.filter(([a, b]) => a === 4 && b === 4).length, 2, 'hỏi lại riêng giai đoạn 4 hai lần nữa (tổng 3 lượt)');
  const { issues } = Plan.normalizeScript(result.script, geo);
  assert.ok(issues.some(x => /Atlantis Prime/.test(x.text)));
});

test('Muse thiếu mãi: dừng đúng chỗ, giữ nháp; «Viết tiếp» không hỏi lại dàn ý và các lượt đã xong', async () => {
  let failing = true;
  const fake = fakeMapMuse({ eras: 12, drop: n => failing && n === 8 });
  let saved = null;
  await assert.rejects(writer(fake).write({ options: { topic: 'x y z', minutes: 3 }, onDraft: d => { saved = d; } }), e => /giai đoạn 8/.test(e.message) && /Viết tiếp/.test(e.message));
  assert.ok(saved.outline.eras.length === 12);
  assert.deepEqual(Object.keys(saved.items).map(Number).sort((a, b) => a - b), [1, 2, 3, 4, 5, 6, 7, 9, 10]);
  failing = false;
  const outlineCalls = fake.log.outline, calls = fake.log.eras.length;
  const result = await writer(fake).write({ options: { topic: 'x y z', minutes: 3 }, resume: saved });
  assert.equal(fake.log.outline, outlineCalls, 'không lập lại dàn ý');
  assert.deepEqual(fake.log.eras.slice(calls), [[8, 8], [11, 12]], 'chỉ hỏi lại giai đoạn còn thiếu, không hỏi lại giai đoạn đã đạt');
  assert.equal(result.script.eras.length, 12);
});

test('bấm Dừng khi Muse đang soạn: báo dừng, không lưu lỗi, làm tiếp được từ nháp', async () => {
  let w, saved = null, held = 0;
  const fake = fakeMapMuse({ eras: 12, hold: async (label, signal) => { held++; if (held === 3) { w.cancel(); if (signal.aborted) throw Object.assign(Error('Đã dừng.'), { name: 'AbortError' }); } } });
  w = writer(fake);
  await assert.rejects(w.write({ options: { topic: 'x y z', minutes: 3 }, onDraft: d => { saved = d; } }), e => e.name === 'AbortError');
  assert.equal(w.status().busy, false);
  assert.equal(w.status().error, '', 'dừng chủ động không phải lỗi');
  assert.ok(saved.outline && Object.keys(saved.items).length === 5);
  const result = await writer(fakeMapMuse({ eras: 12 })).write({ options: { topic: 'x y z', minutes: 3 }, resume: saved });
  assert.equal(result.script.eras.length, 12);
});

test('thiếu chủ đề / đang bận / không đủ gói thì không hỏi Muse', async () => {
  const fake = fakeMapMuse();
  await assert.rejects(writer(fake).write({ options: { topic: 'a' } }), /chủ đề/i);
  await assert.rejects(writer(fake, { isBusy: () => true }).write({ options: { topic: 'History of X' } }), /Dừng hàng đợi/);
  // Có hàm chọn tài khoản rảnh: không còn tài khoản nào rảnh thì báo lỗi rõ ràng và không đánh dấu bận.
  const w2 = writer(fake, { leaseAccount: () => null });
  await assert.rejects(w2.write({ options: { topic: 'History of X' } }), /Mọi tài khoản Muse đang mở đều bận/);
  assert.equal(w2.status().busy, false);
  await assert.rejects(writer(fake, { ensureAllowed: async () => { throw Error('Cần gói Năm'); } }).write({ options: { topic: 'History of X' } }), /gói Năm/);
  assert.equal(fake.log.instructions.length, 0);
  let release; const gate = new Promise(r => { release = r; });
  const slow = writer(fakeMapMuse({ hold: () => gate }));
  const first = slow.write({ options: { topic: 'History of X', minutes: 2 } });
  await new Promise(r => setImmediate(r));
  await assert.rejects(slow.write({ options: { topic: 'History of X' } }), /đang soạn/i);
  release(); await first;
});

test('độ dài chọn 6 / 8 / 15 phút: số giai đoạn tăng theo, không vượt trần', () => {
  assert.deepEqual(Plan.LENGTHS, [6, 8, 15]);
  assert.equal(Plan.DEFAULT_MINUTES, 8);
  assert.deepEqual(Plan.LENGTHS.map(m => Plan.eraCount(m)), [23, 30, 56]);
  assert.equal(Plan.options({ minutes: 99 }).minutes, 15, 'không vượt 15 phút');
  assert.equal(Plan.options({}).minutes, 8, 'mặc định 8 phút');
  assert.equal(Plan.options({}).theme, 'cartoon', 'mặc định hoạt hình sáng');
  assert.equal(Plan.options({ theme: 'classic' }).theme, 'classic');
  assert.equal(Plan.options({ theme: 'docu' }).theme, 'docu', 'kiểu tài liệu tối');
  assert.equal(Plan.options({ theme: 'xyz' }).theme, 'cartoon', 'giá trị lạ về mặc định');
  assert.ok(Plan.eraCount(15) <= Plan.MAX_ERAS);
});

test('chủ đề để trống: được phép; chủ đề quá ngắn thì báo; lời nhắc dàn ý bảo Muse tự chọn và tránh chủ đề đã làm', () => {
  assert.deepEqual(Plan.problems(Plan.options({ topic: '' })), []);
  assert.match(Plan.problems(Plan.options({ topic: 'ab' }))[0], /quá ngắn/);
  const auto = Plan.buildOutlineInstruction(Plan.options({ topic: '', minutes: 8, avoid: ['The Mongol Empire', 'Ancient Egypt'] }), { marker: 'abc', countryNames: ['Indonesia'] });
  assert.match(auto, /CHƯA chọn/);
  assert.match(auto, /TỰ CHỌN/);
  assert.match(auto, /KHÔNG chọn lại[^\n]*The Mongol Empire; Ancient Egypt/);
  assert.doesNotMatch(auto, /CHỦ ĐỀ \(chỉ là chủ đề/);
  const given = Plan.buildOutlineInstruction(Plan.options({ topic: 'The Viking Age', minutes: 8 }), { marker: 'abc', countryNames: ['Norway'] });
  assert.match(given, /CHỦ ĐỀ \(chỉ là chủ đề cần làm video[^\n]*: The Viking Age/);
  assert.doesNotMatch(given, /CHƯA chọn/);
  const raw = { country: 'Indonesia', eras: Array.from({ length: 12 }, (_, i) => ({ year: 1000 + i * 50, title: `Age ${i + 1}`, focus: 'x' })) };
  assert.throws(() => Plan.parseOutline(JSON.stringify(raw), Plan.options({ topic: '', minutes: 3 })), e => e.fixable && /title/.test(e.fix), 'chủ đề tự chọn mà thiếu title thì bắt viết lại');
});

test('Muse tự chọn chủ đề: lấy title của dàn ý làm tên video và báo ngay khi có dàn ý', async () => {
  const fake = fakeMapMuse({ eras: 12 }), seen = [];
  const result = await writer(fake).write({ options: { topic: '', minutes: 3, avoid: ['Ancient Egypt'] }, onOutline: o => seen.push(o.title) });
  assert.deepEqual(seen, ['History of Testland']);
  assert.equal(result.config.topic, 'History of Testland');
  assert.equal(result.script.eras.length, 12);
  assert.match(fake.log.instructions[0], /CHƯA chọn/);
  assert.match(fake.log.instructions[0], /Ancient Egypt/);
  assert.doesNotMatch(fake.log.instructions[1], /CHƯA chọn/, 'các lượt chi tiết dùng dàn ý, không hỏi lại chủ đề');
});

test('video 15 phút: dàn ý ~56 giai đoạn được nhận đủ, chia lượt ≤5', async () => {
  const fake = fakeMapMuse({ eras: 56 });
  const result = await writer(fake).write({ options: { topic: 'History of Testland', minutes: 15 } });
  assert.equal(result.script.eras.length, 56);
  assert.equal(fake.log.eras.length, 12);
  assert.deepEqual(fake.log.eras[11], [56, 56]);
  assert.deepEqual(Plan.normalizeScript(result.script, geo).issues, []);
  // Lệnh FFmpeg ghép âm thanh của 56 giai đoạn phải nằm dưới giới hạn dòng lệnh của Windows (32767 ký tự), kể cả đường dẫn dài.
  const long = 'C:\\Users\\Nguoi Dung Ten Rat Dai\\AppData\\Local\\Temp\\muse-map-abc123def\\';
  const voices = Array.from({ length: 56 }, (_, i) => ({ file: `${long}voice-${String(i).padStart(3, '0')}.mp3`, lead: .7, dur: 15.3 }));
  const plan = audioPlan({ voices, music: long + 'nhac-nen.mp3', total: 900, introEnd: 3.2, outroSeconds: 4.2, firstInput: 1 });
  assert.ok(plan.filters.join(';').length + plan.inputs.flat().join(' ').length < 22000, 'dòng lệnh âm thanh đủ ngắn');
});

// ---------- dựng video ----------
const ffmpegOk = spawnSync('ffmpeg', ['-version']).status === 0 && spawnSync('ffprobe', ['-version']).status === 0;
const jpeg = () => spawnSync('ffmpeg', ['-v', 'error', '-f', 'lavfi', '-i', 'color=c=0x335577:s=320x180', '-frames:v', '1', '-f', 'image2', '-c:v', 'mjpeg', 'pipe:1'], { maxBuffer: 1e7 }).stdout;
const probe = file => JSON.parse(spawnSync('ffprobe', ['-v', 'error', '-show_entries', 'stream=codec_type,nb_frames,duration:format=duration', '-of', 'json', file]).stdout);
const tmp = () => fs.mkdtempSync(path.join(os.tmpdir(), 'maphist-'));
const oneEra = () => { const s = copy(sample); s.eras = s.eras.slice(0, 1); return s; };
function fakeVoice(seconds = 2) {
  const calls = [];
  return { calls, async synth(opts) {
    calls.push(opts);
    fs.mkdirSync(opts.dir, { recursive: true });
    return opts.items.map(it => { const file = path.join(opts.dir, `${it.id}.wav`); spawnSync('ffmpeg', ['-v', 'error', '-y', '-f', 'lavfi', '-i', `sine=frequency=330:duration=${seconds}`, file]); return { id: it.id, file, seconds }; });
  } };
}
function fakeFrames({ stopAfter = 0, onStart } = {}) {
  const buf = jpeg();
  return async ({ timeline, fps, signal, onFrame }) => {
    onStart?.(timeline);
    const N = Math.ceil(timeline.total * fps);
    for (let i = 0; i < N; i++) {
      if (signal?.aborted) throw Object.assign(Error('Đã dừng.'), { name: 'AbortError' });
      const r = await onFrame(buf, i);
      if (r && r.stop) return { frames: i, stopped: true };
      if (stopAfter && i + 1 === stopAfter) await new Promise(r2 => setTimeout(r2, 50));
    }
    return { frames: N, stopped: false };
  };
}

test('hiệu ứng âm thanh: tín hiệu theo dòng thời gian, chữ dán theo ngôn ngữ, bộ lọc trộn thêm tiếng hiệu ứng', () => {
  const g = geo;
  const script = copy(sample); script.eras.forEach(e => { e.markers = [{ type: 'battle', name: 'X', at: [110, -7] }, { type: 'ship', name: 'Y', at: [112, -6] }]; e.routes = [{ points: [[100, -2], [110, -7]], ship: true }]; });
  const norm = lang => Plan.normalizeScript({ ...script, lang }, g).script;
  const tl = Plan.compile(norm('en'), g, { durations: script.eras.map(() => 9), fps: 30 });
  const cues = Plan.cuesOf(tl);
  assert.ok(cues.length > 20 && cues.every((c, i) => c.t >= 0 && c.t < tl.total && (i === 0 || c.t >= cues[i - 1].t)), 'đã sắp xếp theo thời gian, nằm trong video');
  const kinds = new Set(cues.map(c => c.kind));
  for (const k of ['whoosh', 'tick', 'swell', 'pop', 'boom', 'splash', 'coin', 'tada', 'sticker']) assert.ok(kinds.has(k), 'có tín hiệu ' + k);
  const stickers = cues.filter(c => c.kind === 'sticker');
  assert.equal(stickers.length, tl.eras.length, 'mỗi giai đoạn tối đa một chữ dán');
  assert.ok(stickers.every(c => c.text === 'BOOM!' && tl.eras[c.era].markers[c.marker].type === 'battle'), 'chữ dán BOOM! đi với trận đánh');
  assert.equal(Plan.cuesOf(Plan.compile(norm('de'), g, { durations: [], fps: 30 })).find(c => c.kind === 'sticker').text, 'BUMM!', 'chữ dán theo ngôn ngữ video');
  assert.ok(cues.some(c => c.kind === 'tada' && c.t >= tl.outroStart), 'nhạc kết ở màn cuối');
  // nhịp hình và tiếng dùng chung một bảng thời gian
  assert.equal(Plan.TIMING.marker0, 1.1);
  const Sfx = require('../src/maphist-sfx.cjs');
  const wav = Sfx.synth(cues, tl.total);
  assert.equal(wav.toString('ascii', 0, 4), 'RIFF'); assert.equal(wav.toString('ascii', 8, 12), 'WAVE');
  assert.equal(wav.readUInt16LE(22), 2); assert.equal(wav.readUInt32LE(24), Sfx.RATE);
  assert.equal(wav.readUInt32LE(40), wav.length - 44);
  assert.ok(Math.abs((wav.length - 44) / 4 / Sfx.RATE - tl.total) < 1, 'dài bằng cả video');
  let peak = 0, loud = 0; const n = (wav.length - 44) / 2;
  for (let i = 0; i < n; i += 7) { const v = Math.abs(wav.readInt16LE(44 + i * 2)) / 32768; if (v > peak) peak = v; if (v > .02) loud++; }
  assert.ok(peak > .3 && peak <= .86, 'đủ lớn nhưng không vỡ tiếng: ' + peak.toFixed(2));
  assert.ok(loud > 200, 'có tiếng thật');
  const silent = Sfx.synth([], 3); let max = 0; for (let i = 44; i < silent.length; i += 2) max = Math.max(max, Math.abs(silent.readInt16LE(i)));
  assert.equal(max, 0, 'không tín hiệu thì im lặng');
  const base = { total: 40, introEnd: 3.2, outroSeconds: 4.2, musicVolume: .2 };
  const only = audioPlan({ ...base, voices: [], music: '', sfx: 'fx.wav', firstInput: 1 });
  assert.ok(only.hasAudio && only.inputs.length === 1 && only.filters[0].startsWith('[1:a]') && only.filters.at(-1).endsWith('[aout]'), 'chỉ có hiệu ứng vẫn có tiếng');
  const full = audioPlan({ ...base, voices: [{ file: 'a.wav', lead: .7, dur: 10 }], music: 'm.mp3', sfx: 'fx.wav', firstInput: 1 });
  assert.ok(full.filters.some(f => /\[amain\]\[sfx\]amix/.test(f)) && full.filters.at(-1).endsWith('[aout]') && /sidechaincompress/.test(full.filters.join(';')), 'hiệu ứng trộn lên trên lời + nhạc đã hạ');
  const labels = new Set(), used = [];
  for (const f of full.filters) { for (const m of f.matchAll(/\]?\[([a-z0-9]+)\]/g)) { /* nhãn */ } }
  const outs = full.filters.map(f => (f.match(/\[([a-z0-9]+)\]$/) || [])[1]).filter(Boolean);
  assert.ok(outs.includes('amain') && outs.includes('sfx') && outs.at(-1) === 'aout', 'chuỗi nhãn đủ: ' + outs.join(','));
  assert.equal(audioPlan({ ...base, voices: [], music: '' }).hasAudio, false, 'không hiệu ứng, không lời, không nhạc thì vẫn im lặng');
});

test('kiểu hoạt hình: mặc định cho kịch bản mới, kịch bản cũ vẫn dùng được, kiểu cổ giữ lại; mọi chuỗi cần cho màn mở/kết có đủ 4 ngôn ngữ', () => {
  const g = geo;
  assert.equal(Plan.normalizeScript(copy(sample), g).script.theme, 'cartoon');
  assert.equal(Plan.normalizeScript({ ...copy(sample), theme: 'classic' }, g).script.theme, 'classic');
  assert.equal(Plan.normalizeScript({ ...copy(sample), theme: 'docu' }, g).script.theme, 'docu');
  assert.equal(Plan.normalizeScript({ ...copy(sample), theme: 'bậy' }, g).script.theme, 'cartoon');
  const tl = theme => Plan.compile(Plan.normalizeScript({ ...copy(sample), theme }, g).script, g, { durations: [], fps: 30 });
  assert.equal(tl('cartoon').theme, 'cartoon'); assert.equal(tl('classic').theme, 'classic'); assert.equal(tl('docu').theme, 'docu');
  for (const id of ['en', 'de', 'fr', 'ru']) {
    const S = Plan.strings(id);
    for (const k of ['sub', 'est', 'fav', 'favSub']) assert.ok(typeof S[k] === 'string' && S[k].length > 1, id + '.' + k);
    assert.ok(S.stickers.battle && S.stickers.ship, id + ' stickers');
  }
  const Cart = require('../src/maphist-cartoon.js');
  assert.equal(Cart.groupDigits(17486000, ','), '17,486,000'); assert.equal(Cart.groupDigits(999, ','), '999');
  assert.deepEqual(['sail', 'crown', 'swords', 'star', 'flag', 'scroll', 'castle', 'person', 'rocket'].filter(i => !Cart.ICON_NAMES.includes(i)), [], 'đủ biểu tượng cho huy hiệu mà Muse có thể chọn');
});

test('bộ lọc âm thanh: chỉ lời / lời + nhạc có hạ nhạc khi có lời / chỉ nhạc / im lặng', () => {
  const base = { total: 40, introEnd: 3.2, outroSeconds: 4.2, musicVolume: .2 };
  const voices = [{ file: 'a.wav', lead: .7, dur: 10 }, { file: 'b.wav', lead: .7, dur: 12 }];
  const v = audioPlan({ ...base, voices, music: '' });
  assert.ok(v.hasAudio && v.filters.at(-1).endsWith('[aout]') && !v.filters.some(f => /sidechain/.test(f)));
  assert.equal(v.inputs.length, 4, 'lặng đầu + 2 lời + lặng cuối');
  assert.ok(v.filters[0].startsWith('[0:a]'), 'chỉ số đầu vào mặc định bắt đầu từ 0');
  const shifted = audioPlan({ ...base, voices, music: 'm.mp3', firstInput: 1 });
  assert.ok(shifted.filters[0].startsWith('[1:a]') && !shifted.filters.some(f => /\[0:a\]/.test(f)), 'đầu vào 0 là video nên âm thanh bắt đầu từ 1');
  const vm = audioPlan({ ...base, voices, music: 'm.mp3' });
  assert.ok(vm.filters.some(f => /sidechaincompress/.test(f)), 'nhạc tự hạ khi có lời');
  assert.ok(vm.inputs.some(i => i.includes('-stream_loop')), 'nhạc lặp cho đủ video');
  const m = audioPlan({ ...base, voices: [], music: 'm.mp3' });
  assert.ok(m.hasAudio && !m.filters.some(f => /sidechain/.test(f)));
  assert.equal(audioPlan({ ...base, voices: [], music: '' }).hasAudio, false);
  assert.ok(videoArgs({ out: 'x.mp4' }).includes('image2pipe'));
  assert.equal(cleanName('Lịch sử Việt Nam: Đại Việt!'), 'Lich-su-Viet-Nam-Dai-Viet');
  assert.equal(cleanName('???'), 'Ban-do-lich-su');
});

test('dựng video: giọng → khung → MP4 có hình + tiếng, đúng độ dài và số khung, dọn thư mục tạm', { skip: !ffmpegOk && 'cần ffmpeg + ffprobe' }, async () => {
  const dir = tmp(), voice = fakeVoice(2), progress = [], previews = [];
  const service = createMapService({ getSettings: () => ({ ffmpeg: 'ffmpeg' }), voice, renderFrames: fakeFrames(), notify: () => { const st = service.status(); progress.push(st.progress); if (st.preview) previews.push({ file: st.preview, ok: fs.existsSync(st.preview) && fs.readFileSync(st.preview)[0] === 0xff }); } });
  const result = await service.make({ runId: 'r1', dir, name: 'Thử nghiệm', config: { voice: 'en-US-GuyNeural', tempo: 1.1 }, script: oneEra() });
  assert.equal(path.basename(result.output), 'Thu-nghiem.mp4');
  assert.equal(voice.calls[0].engine, 'edge');
  assert.equal(voice.calls[0].voice, 'en-US-GuyNeural');
  assert.equal(voice.calls[0].tempo, 1.1);
  assert.equal(voice.calls[0].items[0].text, sample.eras[0].narration);
  const info = probe(result.output), streams = info.streams.map(s => s.codec_type).sort();
  assert.deepEqual(streams, ['audio', 'video']);
  const expected = Plan.INTRO + Math.max(8.5, Plan.LEAD + 2 + 1) + Plan.OUTRO;
  assert.ok(Math.abs(Number(info.format.duration) - expected) < .6, `duration ${info.format.duration} vs ${expected}`);
  assert.equal(Number(info.streams.find(s => s.codec_type === 'video').nb_frames), Math.ceil(expected * FPS));
  assert.ok(!fs.existsSync(path.join(dir, '.dang-dung')), 'xóa thư mục tạm');
  assert.equal(result.publish.title, oneEra().title, 'trả về tiêu đề đăng YouTube đúng như trên video');
  const pubFile = path.join(dir, 'tieu-de-youtube.txt');
  assert.ok(fs.existsSync(pubFile) && result.publishFile === pubFile && fs.readFileSync(pubFile, 'utf8').startsWith('TITLE\n' + oneEra().title + '\n'), 'ghi sẵn file tiêu đề cạnh video');
  assert.ok(previews.length >= 3 && previews.every(p => p.ok), 'vẽ tới đâu có khung xem trước tới đó, file đọc được ngay khi báo');
  assert.deepEqual([...new Set(previews.map(p => path.basename(p.file)))].sort(), ['xem-truoc-0.jpg', 'xem-truoc-1.jpg'], 'ghi luân phiên hai file để khung đang hiện không bị ghi đè');
  assert.equal(service.status().preview, '', 'dựng xong thì bỏ xem trước');
  assert.ok(progress.some(p => /khung hình/.test(p)) && service.status().phase === 'done' && !service.busy);
  fs.rmSync(dir, { recursive: true, force: true });
});

test('giọng đọc bỏ qua một giai đoạn không kéo lời giai đoạn sau về nhầm năm', { skip: !ffmpegOk && 'cần ffmpeg + ffprobe' }, async () => {
  const dir = tmp(), voice = fakeVoice(2);
  const synth = voice.synth.bind(voice);
  voice.synth = opts => synth({ ...opts, items: opts.items.filter(item => item.id !== 'e1') });
  try {
    const script = { ...copy(sample), theme: 'classic', eras: copy(sample.eras).slice(0, 2) };
    const service = createMapService({ getSettings: () => ({ ffmpeg: 'ffmpeg' }), voice, renderFrames: fakeFrames() });
    const result = await service.make({ runId: 'voice-gap', dir, config: { voice: 'v' }, script });
    const tl = Plan.compile(Plan.normalizeScript(script, geo).script, geo, { durations: [0, 2], fps: FPS });
    const peakAt = sec => {
      const r = spawnSync('ffmpeg', ['-hide_banner', '-ss', String(sec), '-i', result.output, '-t', '0.3', '-vn', '-af', 'volumedetect', '-f', 'null', '-']);
      assert.equal(r.status, 0, String(r.stderr));
      return Number(/max_volume:\s*(-?[\d.]+) dB/.exec(String(r.stderr))?.[1]);
    };
    assert.ok(peakAt(tl.introEnd + Plan.LEAD + .3) < -55, 'giai đoạn 1 không có tiếng đọc');
    assert.ok(peakAt(tl.introEnd + tl.eras[0].dur + Plan.LEAD + .3) > -35, 'giai đoạn 2 được nghe đúng mốc');
  } finally { fs.rmSync(dir, { recursive: true, force: true }); }
});

test('dựng video có nhạc nền: kiểm tra định dạng nhạc, tự hạ nhạc, vẫn ra MP4 hợp lệ', { skip: !ffmpegOk && 'cần ffmpeg + ffprobe' }, async () => {
  const dir = tmp(), song = path.join(dir, 'nhac.mp3');
  spawnSync('ffmpeg', ['-v', 'error', '-y', '-f', 'lavfi', '-i', 'sine=frequency=220:duration=3', song]);
  const service = createMapService({ getSettings: () => ({ ffmpeg: 'ffmpeg' }), voice: fakeVoice(2), renderFrames: fakeFrames() });
  await assert.rejects(service.make({ runId: 'r', dir, config: { voice: 'v', music: path.join(dir, 'a.txt') }, script: oneEra() }), /Nhạc nền phải là/);
  await assert.rejects(service.make({ runId: 'r', dir, config: { voice: 'v', music: path.join(dir, 'khong-co.mp3') }, script: oneEra() }), /Không mở được file nhạc/);
  const result = await service.make({ runId: 'r', dir, config: { voice: 'v', music: song, musicVolume: .3 }, script: oneEra() });
  assert.ok(probe(result.output).streams.some(s => s.codec_type === 'audio'));
  fs.rmSync(dir, { recursive: true, force: true });
});

test('dựng không giọng đọc: kiểu hoạt hình có hiệu ứng âm thanh, kiểu cổ và tài liệu tối thì im lặng', { skip: !ffmpegOk && 'cần ffmpeg + ffprobe' }, async () => {
  const dir = tmp();
  const service = createMapService({ getSettings: () => ({ ffmpeg: 'ffmpeg' }), voice: null, renderFrames: fakeFrames() });
  const classic = await service.make({ runId: 'r', dir, config: { music: path.join(dir, 'missing.mp3'), musicVolume: 0 }, script: { ...oneEra(), theme: 'classic' } });
  assert.deepEqual(probe(classic.output).streams.map(s => s.codec_type), ['video']);
  const docu = await service.make({ runId: 'r3', dir, name: 'docu', config: {}, script: { ...oneEra(), theme: 'docu' } });
  assert.deepEqual(probe(docu.output).streams.map(s => s.codec_type), ['video'], 'kiểu tài liệu tối: không hiệu ứng âm thanh kiểu hoạt hình');
  const toon = await service.make({ runId: 'r2', dir, name: 'toon', config: {}, script: oneEra() });
  const streams = probe(toon.output).streams;
  assert.deepEqual(streams.map(s => s.codec_type), ['video', 'audio'], 'kiểu hoạt hình: có tiếng hiệu ứng dù không có giọng đọc và nhạc');
  assert.ok(Math.abs(Number(streams[1].duration) - toon.seconds) < .6, 'tiếng dài bằng video');
  fs.rmSync(dir, { recursive: true, force: true });
});

test('dựng video: kịch bản rỗng / thiếu lời đọc / đang bận / không đủ gói thì báo lỗi rõ và không vẽ', async () => {
  const dir = tmp(); let drawn = 0;
  const frames = async () => { drawn++; return { frames: 0 }; };
  const service = createMapService({ getSettings: () => ({ ffmpeg: 'ffmpeg' }), voice: fakeVoice(), renderFrames: frames });
  await assert.rejects(service.make({ runId: 'r', dir, config: {}, script: { title: 'x', eras: [] } }), /chưa có giai đoạn/);
  const empty = oneEra(); empty.eras[0].narration = '';
  await assert.rejects(service.make({ runId: 'r', dir, config: {}, script: empty }), /chưa có lời đọc/);
  const locked = createMapService({ getSettings: () => ({ ffmpeg: 'ffmpeg' }), ensureAllowed: async () => { throw Error('Cần gói Năm'); }, renderFrames: frames });
  await assert.rejects(locked.make({ runId: 'r', dir, config: {}, script: oneEra() }), /gói Năm/);
  assert.equal(drawn, 0);
  fs.rmSync(dir, { recursive: true, force: true });
});

test('bấm Dừng giữa chừng: báo dừng, ffmpeg kết thúc, thư mục tạm được dọn, dựng lại được', { skip: !ffmpegOk && 'cần ffmpeg + ffprobe' }, async () => {
  const dir = tmp(); let service;
  const buf = jpeg();
  const frames = async ({ timeline, fps, signal, onFrame }) => { for (let i = 0; i < timeline.total * fps; i++) { if (i === 40) service.cancel(); if (signal.aborted) throw Object.assign(Error('Đã dừng.'), { name: 'AbortError' }); const r = await onFrame(buf, i); if (r && r.stop) return { frames: i, stopped: true }; } return {}; };
  service = createMapService({ getSettings: () => ({ ffmpeg: 'ffmpeg' }), voice: fakeVoice(), renderFrames: frames });
  await assert.rejects(service.make({ runId: 'r', dir, config: { voice: 'v' }, script: oneEra() }), e => e.name === 'AbortError');
  assert.ok(!fs.existsSync(path.join(dir, '.dang-dung')));
  assert.equal(service.busy, false);
  assert.equal(service.status().error, '', 'dừng chủ động không phải lỗi');
  const again = createMapService({ getSettings: () => ({ ffmpeg: 'ffmpeg' }), voice: fakeVoice(), renderFrames: fakeFrames() });
  const result = await again.make({ runId: 'r', dir, config: { voice: 'v' }, script: oneEra() });
  assert.ok(fs.existsSync(result.output));
  fs.rmSync(dir, { recursive: true, force: true });
});

test('nguồn khung hình trả thiếu khung: báo lỗi chứ không xuất video cụt', { skip: !ffmpegOk && 'cần ffmpeg + ffprobe' }, async () => {
  const dir = tmp(), buf = jpeg();
  const service = createMapService({ getSettings: () => ({ ffmpeg: 'ffmpeg' }), voice: fakeVoice(), renderFrames: async ({ onFrame }) => { for (let i = 0; i < 10; i++) await onFrame(buf, i); return {}; } });
  await assert.rejects(service.make({ runId: 'r', dir, config: { voice: 'v' }, script: oneEra() }), /Chỉ vẽ được 10\//);
  assert.ok(!fs.existsSync(path.join(dir, '.dang-dung')));
  fs.rmSync(dir, { recursive: true, force: true });
});

// ---------- nối vào app ----------
test('ảnh bìa 16:9: chỉ MỘT kiểu «Trước / Sau», nén xuống ≤ 2 MB, ghi một tệp thumbnail.jpg (bấm lại thì ghi đè)', { skip: !ffmpegOk && 'cần ffmpeg để tạo JPEG mẫu' }, async () => {
  const dir = tmp(), asked = [], small = jpeg();
  const service = createMapService({ getSettings: () => ({}), renderFrames: fakeFrames(), renderStill: async a => { asked.push(a); return a.quality > .8 ? Buffer.alloc(2_100_000, 1) : small; } });
  const a = await service.thumbnail({ dir, name: 'Thử', script: copy(sample), variant: 3 });
  assert.equal(path.basename(a.file), 'thumbnail.jpg');
  assert.ok(fs.existsSync(a.file) && fs.statSync(a.file).size <= 1.9e6, 'JPEG nhỏ hơn 2 MB (YouTube)');
  assert.ok(asked.length >= 2 && asked[0].quality > asked.at(-1).quality, 'quá nặng thì nén thêm');
  assert.equal(asked[0].variant, 3, '«Tạo lại thumbnail» truyền số lần bấm xuống bộ vẽ để mỗi lần ra ảnh khác');
  for (const k of ['hook', 'index', 'count', 'era']) assert.equal(k in asked[0] || k in a, false, 'đã bỏ các kiểu cũ: không còn «' + k + '»');
  assert.equal('title' in asked[0] || 'years' in asked[0], false, 'ảnh bìa không nhận cả tiêu đề');
  assert.equal(asked[0].timeline.W, 1920);
  assert.equal(asked[0].timeline.H, 1080);
  asked.length = 0;
  const again = await service.thumbnail({ dir, name: 'Thử', script: copy(sample) });
  assert.equal(asked[0].variant, 0, 'không truyền thì là ảnh mặc định (lần đầu)');
  assert.equal(again.file, a.file, 'bấm lại ghi đè cùng một tệp');
  assert.deepEqual(fs.readdirSync(dir).filter(f => /thumbnail/.test(f)), ['thumbnail.jpg']);
  assert.equal(fs.readdirSync(dir).filter(f => f.endsWith('.tmp')).length, 0);
});

test('ảnh bìa: đòi đúng gói, không chạy khi đang dựng, báo khi thiếu bộ vẽ hoặc kịch bản rỗng', async () => {
  const dir = tmp();
  const denied = createMapService({ getSettings: () => ({}), renderFrames: fakeFrames(), renderStill: async () => Buffer.from('x'), ensureAllowed: async () => { throw Error('Cần gói Năm'); } });
  await assert.rejects(denied.thumbnail({ dir, script: copy(sample) }), /gói Năm/);
  const none = createMapService({ getSettings: () => ({}), renderFrames: fakeFrames() });
  await assert.rejects(none.thumbnail({ dir, script: copy(sample) }), /bộ vẽ ảnh bìa/);
  const ok = createMapService({ getSettings: () => ({}), renderFrames: fakeFrames(), renderStill: async () => Buffer.from('x') });
  await assert.rejects(ok.thumbnail({ dir, script: { title: 'x', eras: [] } }), /chưa có giai đoạn/i);
});

test('nhóm chủ đề: bảy nhóm, mỗi nhóm có đề tài gợi ý và một khung video mẫu riêng, nhẹ, đúng định dạng', () => {
  const spec = JSON.parse(fs.readFileSync(path.join(__dirname, '../tools/maphist-categories.json'), 'utf8'));
  assert.deepEqual(Plan.CATEGORIES.map(c => c.id), spec.map(c => c.id), 'thứ tự nhóm trong giao diện = trong bộ vẽ hình mẫu');
  assert.equal(Plan.CATEGORIES.length, 7);
  const hashes = new Set(), allTopics = new Set();
  for (const c of Plan.CATEGORIES) {
    const sp = spec.find(x => x.id === c.id);
    assert.deepEqual(c.topics, sp.topics, `${c.id}: đề tài trong giao diện = đề tài khai báo`);
    assert.ok(c.label && c.desc && c.ask, `${c.id}: đủ tên, mô tả, lời dặn Muse`);
    assert.ok(c.topics.length >= 5, `${c.id}: đủ đề tài gợi ý`);
    for (const t of c.topics) { assert.ok(Plan.problems({ topic: t }).length === 0, `${t}: đề tài hợp lệ`); allTopics.add(t); }
    assert.ok(sp.sample && sp.sample.script && sp.sample.script.eras.length >= 2, `${c.id}: có kịch bản mẫu để vẽ hình`);
    const buf = fs.readFileSync(path.join(__dirname, '../src/assets/maphist/categories', c.id + '.jpg'));
    assert.ok(buf.length > 20000 && buf.length < 150000, `${c.id}: cỡ hình ${buf.length}`);
    assert.equal(buf[0], 0xff); assert.equal(buf[1], 0xd8);
    hashes.add(require('node:crypto').createHash('sha1').update(buf).digest('hex'));
  }
  assert.equal(hashes.size, 7, 'không có hai nhóm dùng hình giống hệt nhau');
  assert.ok(allTopics.size >= 40, 'danh sách đề tài đủ dài: ' + allTopics.size);
  assert.equal(Plan.categoryOf('empire').label, 'Đế chế');
  assert.equal(Plan.categoryOf('nope'), null);
  assert.equal(Plan.options({ category: 'war' }).category, 'war');
  assert.equal(Plan.options({ category: 'nope' }).category, '', 'nhóm lạ thì bỏ');
  const ask = Plan.buildOutlineInstruction(Plan.options({ topic: '', category: 'dynasty', minutes: 8 }));
  assert.match(ask, /Triều đại/); assert.match(ask, /TRIỀU ĐẠI/); assert.match(ask, /TỰ CHỌN/);
  const own = Plan.buildOutlineInstruction(Plan.options({ topic: 'The Han Dynasty', category: 'dynasty', minutes: 8 }));
  assert.doesNotMatch(own, /CHƯA chọn đề tài/, 'đã gõ đề tài thì không bảo Muse tự chọn');
});

test('dạng chủ đề: đoán từ đề tài hoặc theo nhóm đã chọn; lời dặn riêng cho chiến tranh / độc lập / khám phá; lưu vào kịch bản và dòng thời gian', () => {
  assert.deepEqual(Plan.KINDS, Plan.CATEGORIES.map(c => c.id), 'mỗi nhóm chủ đề là một dạng');
  assert.equal(Plan.inferKind('World War I'), 'war');
  assert.equal(Plan.inferKind('Chiến tranh Việt Nam'), 'war');
  assert.equal(Plan.inferKind('The Battle of Stalingrad'), 'war');
  assert.equal(Plan.inferKind("Indonesia's Road to Independence"), 'independence');
  assert.equal(Plan.inferKind('Cách mạng tháng Tám'), 'independence');
  assert.equal(Plan.inferKind('The Mongol Empire'), 'empire');
  assert.equal(Plan.inferKind('The Tang Dynasty'), 'dynasty');
  assert.equal(Plan.inferKind('The Age of Exploration'), 'explore');
  assert.equal(Plan.inferKind('Ancient Egypt'), 'ancient');
  assert.equal(Plan.inferKind('History of Vietnam'), 'country');
  assert.equal(Plan.kindOf({ category: 'war', topic: '' }), 'war', 'chọn nhóm, chưa gõ đề tài');
  assert.equal(Plan.kindOf({ category: 'war', topic: 'Vietnam and America' }), 'war', 'đề tài chung chung thì theo nhóm đã chọn');
  assert.equal(Plan.kindOf({ category: 'country', topic: 'World War II' }), 'war', 'chữ trong đề tài nói rõ thì theo chữ');
  assert.equal(Plan.kindOf({ kind: 'explore', title: 'World War II' }), 'explore', 'kịch bản đã ghi dạng thì giữ nguyên');
  assert.equal(Plan.kindOf({ title: 'History of Vietnam', subtitle: 'A thousand years of independence' }), 'country', 'phụ đề không làm đổi dạng');
  assert.equal(Plan.kindOf({}), 'country');
  // lời dặn gửi Muse: chiến tranh KHÔNG kể trăm năm, có hai phe; độc lập có bên đô hộ; nước thường thì không thêm gì
  const war = Plan.buildOutlineInstruction(Plan.options({ topic: 'World War I', minutes: 8 }), { countryNames: ['France'] });
  assert.match(war, /DẠNG VIDEO – CHIẾN TRANH/); assert.match(war, /KHÔNG kể lịch sử cả quốc gia/);
  const ind = Plan.buildOutlineInstruction(Plan.options({ topic: '', category: 'independence', minutes: 8 }), { countryNames: ['Indonesia'] });
  assert.match(ind, /ĐỘC LẬP/); assert.doesNotMatch(ind, /DẠNG VIDEO – CHIẾN TRANH/);
  assert.doesNotMatch(Plan.buildOutlineInstruction(Plan.options({ topic: 'History of Vietnam', minutes: 8 }), { countryNames: ['Vietnam'] }), /DẠNG VIDEO/);
  const outline = { title: 'World War I', country: '', lang: 'vi', kind: 'war', eras: [{ year: 1914, title: 'a', focus: 'f' }, { year: 1918, title: 'b', focus: 'f' }] };
  const eras = Plan.buildErasInstruction(Plan.options({ topic: 'World War I', language: 'vi' }), outline, { range: [1, 2], countryNames: ['France'] });
  assert.match(eras, /MỖI PHE|mỗi PHE/); assert.ok(eras.indexOf('DẠNG VIDEO – CHIẾN TRANH') < eras.indexOf('"eras":[{"n":1'), 'lời dặn nằm trước khuôn JSON');
  assert.doesNotMatch(Plan.buildErasInstruction(Plan.options({ topic: 'History of Vietnam', language: 'vi' }), { ...outline, title: 'History of Vietnam', kind: 'country' }, { range: [1, 2] }), /DẠNG VIDEO/);
  // dạng đi từ dàn ý → kịch bản → dòng thời gian
  const parsed = Plan.parseOutline(JSON.stringify({ title: 'World War I', subtitle: 's', eras: Array.from({ length: Plan.eraCount(6) }, (_, i) => ({ year: 1914 + i, title: 't' + i, focus: 'f' })) }), Plan.options({ topic: 'World War I', minutes: 6 }));
  assert.equal(parsed.kind, 'war');
  const norm = Plan.normalizeScript(copy(sample), geo).script;
  assert.equal(Plan.compile({ ...norm, kind: 'war' }, geo, { durations: [], fps: 30 }).kind, 'war');
  assert.equal(Plan.compile({ ...norm, kind: 'bậy' }, geo, { durations: [], fps: 30 }).kind, 'country', 'dạng lạ thì về chung');
  assert.equal(Plan.normalizeScript({ ...copy(sample), kind: 'independence' }, geo).script.kind, 'independence');
});

test('chiến tranh: bỏ thuộc địa xa chiến trường (camera không zoom ra cả thế giới), cảnh minh họa không có kim tự tháp / đảo nhiệt đới, không hiện dân số đứng yên', () => {
  const words = 'The rebels hold the town against a long siege while the old king sends a new army north through the winter.';
  const era = (year, title, realms, extra = {}) => ({ year, title, caption: title, narration: words, population: 3000000, realms, markers: [{ type: 'battle', name: 'Haarlem', at: [4.64, 52.38] }, { type: 'city', name: 'Antwerp', at: [4.4, 51.2] }, { type: 'city', name: 'Breda', at: [4.78, 51.59] }], routes: [], ...extra });
  const dutch = { name: 'Dutch Republic', regions: ['Netherlands', 'Indonesia', 'Suriname'], colors: ['#2e6bff'] }, spain = { name: 'Spanish Habsburgs', regions: ['Spain', 'Belgium', 'Mexico'], colors: ['#c0392b'] };
  const mk = (title, over = {}) => ({ title, subtitle: 's', country: 'Netherlands', eras: [
    era(1568, 'Revolt', [spain, dutch], { icon: 'swords', scene: 'build' }),
    era(1573, 'Siege', [spain, dutch], { icon: 'castle', scene: 'arrival', markers: [{ type: 'city', name: 'Haarlem', at: [4.64, 52.38] }, { type: 'city', name: 'Antwerp', at: [4.4, 51.2] }, { type: 'city', name: 'Breda', at: [4.78, 51.59] }] }),
    era(1585, 'Fall of Antwerp', [spain, dutch], { icon: 'crown', scene: 'volcano' }),
    era(1648, 'Peace', [spain, dutch], { icon: 'flag' })], ...over });
  const war = Plan.normalizeScript(mk("The Eighty Years' War"), geo).script;
  assert.equal(war.kind, 'war');
  const nl = war.eras[0].realms.find(r => r.name === 'Dutch Republic'), es = war.eras[0].realms.find(r => r.name === 'Spanish Habsburgs');
  assert.ok(nl.units.length && !nl.units.some(k => /IDN|SUR/.test(k)), 'thuộc địa xa chiến trường bị bỏ: ' + nl.units.join(','));
  assert.ok(nl.units.some(k => /NLD/.test(k)), 'giữ Hà Lan');
  assert.ok(!es.units.some(k => /MEX/.test(k)) && es.units.some(k => /ESP/.test(k)), 'Mexico bị bỏ, Tây Ban Nha còn');
  assert.ok(war.eras.every(e => e.population === 0), 'chiến tranh: không hiện dân số');
  const tl = Plan.compile(war, geo, { durations: [30, 30, 30, 30], fps: 30 });
  assert.ok(tl.eras.every(e => e.view.span < 110), 'camera bám chiến trường: ' + tl.eras.map(e => Math.round(e.view.span)).join(','));
  assert.equal(tl.eras[0].cut && tl.eras[0].cut.kind, 'battle', 'cảnh «build» ở giai đoạn có giao tranh → trận đánh');
  assert.equal(tl.eras[1].cut, null, 'cảnh «arrival» không hợp chiến tranh, không có giao tranh → không chèn');
  assert.ok(!tl.eras.some(e => e.cut && ['build', 'arrival', 'volcano'].includes(e.cut.kind)));
  // dạng khác: giữ nguyên thuộc địa, dân số, cảnh do Muse chọn
  const plain = Plan.normalizeScript(mk('History of the Dutch Republic', { country: 'Netherlands' }), geo).script;
  assert.equal(plain.kind, 'country');
  assert.ok(plain.eras[0].realms[1].units.some(k => /IDN/.test(k)), 'dạng nước: giữ thuộc địa');
  assert.equal(plain.eras[0].population, 0, 'cùng một con số ở mọi giai đoạn thì không hiện');
  const varied = mk('History of the Dutch Republic'); varied.eras.forEach((e, i) => { e.population = 1e6 * (i + 1); });
  const keep = Plan.normalizeScript(varied, geo).script; assert.equal(keep.eras[3].population, 4e6, 'dân số thay đổi thì giữ');
  assert.equal(Plan.compile(keep, geo, { durations: [30, 30, 30, 30], fps: 30 }).eras[0].cut.kind, 'build', 'dạng khác: giữ cảnh Muse chọn');
  // chiến tranh trải toàn cầu (điểm đánh dấu xa nhau): không cắt
  const global = mk('World War II'); global.eras.forEach((e, i) => { e.markers = [{ type: 'battle', name: 'A', at: [4.6, 52.4] }, { type: 'battle', name: 'B', at: [139.7, 35.7] }, { type: 'battle', name: 'C', at: [-157.9, 21.3] }, { type: 'battle', name: 'D', at: [37.6, 55.7] }]; });
  assert.ok(Plan.normalizeScript(global, geo).script.eras[0].realms[1].units.some(k => /IDN/.test(k)), 'chiến trường toàn cầu: giữ nguyên');
  // lời dặn cho Muse
  const guide = Plan.buildErasInstruction(Plan.options({ topic: "The Eighty Years' War", language: 'vi' }), { title: "The Eighty Years' War", country: 'Netherlands', lang: 'vi', kind: 'war', eras: [{ year: 1568, title: 'a', focus: 'f' }, { year: 1648, title: 'b', focus: 'f' }] }, { range: [1, 2], countryNames: ['Netherlands'] });
  assert.match(guide, /KHÔNG ghi thuộc địa/); assert.match(guide, /KHÔNG dùng build, arrival, volcano/); assert.match(guide, /population: luôn 0/);
});

test('mỗi dạng chủ đề dựng khác nhau: camera (đế chế / độc lập đứng yên, khám phá bám hành trình), cảnh hợp dạng, dân số khám phá không hiện', () => {
  const words = 'The people gather in the old town while the great leaders argue about what should happen over the coming winter months.';
  const era = (year, realms, extra = {}) => ({ year, title: 'T' + year, caption: 'c', narration: words, population: 1000000 + year, realms, markers: [], routes: [], ...extra });
  const mk = (title, eras) => Plan.normalizeScript({ title, subtitle: 's', country: 'Mongolia', eras }, geo).script;
  const tlOf = sc => Plan.compile(sc, geo, { durations: sc.eras.map(() => 30), fps: 30 });
  const spans = tl => tl.eras.map(e => Math.round(e.view.span));
  // Đế chế: khung đứng yên cả video (thấy lãnh thổ lớn lên), kể cả khi lúc đầu chỉ có một nước nhỏ
  const mon = { name: 'Mongol Empire', regions: ['Mongolia'], colors: ['#c0392b'] }, big = { name: 'Mongol Empire', regions: ['Mongolia', 'China', 'Kazakhstan', 'Iran'], colors: ['#c0392b'] };
  const emp = tlOf(mk('The Mongol Empire', [era(1206, [mon], { icon: 'crown' }), era(1227, [big], { icon: 'swords' }), era(1279, [big], { icon: 'flag' })]));
  assert.equal(emp.kind, 'empire');
  assert.equal(new Set(emp.eras.map(e => JSON.stringify(e.view))).size, 1, 'đế chế: một khung cho mọi giai đoạn: ' + spans(emp));
  const country = tlOf(mk('History of Mongolia', [era(1206, [mon]), era(1227, [big]), era(1279, [big])]));
  assert.ok(new Set(country.eras.map(e => JSON.stringify(e.view))).size > 1, 'dạng nước vẫn đổi khung theo từng giai đoạn');
  // Khám phá: khung bám tuyến đường của từng giai đoạn; không hiện dân số; không chèn cảnh kim tự tháp
  const leg = (a, b) => ({ points: [a, b], ship: true });
  const exp = mk('The Age of Discovery: great voyages', [era(1488, [mon], { icon: 'sail', scene: 'build', routes: [leg([-9, 38], [18, -34])] }), era(1498, [mon], { icon: 'sail', routes: [leg([18, -34], [75, 11])] }), era(1522, [mon], { icon: 'sail', routes: [leg([75, 11], [-70, -55])] })]);
  assert.equal(exp.kind, 'explore'); assert.ok(exp.eras.every(e => e.population === 0), 'khám phá: không hiện dân số');
  const etl = tlOf(exp);
  assert.ok(new Set(etl.eras.map(e => Math.round(e.view.lon))).size === 3, 'khám phá: camera chạy theo hành trình: ' + etl.eras.map(e => Math.round(e.view.lon)));
  assert.ok(etl.eras.every(e => !e.cut || e.cut.kind !== 'build'), 'khám phá: không có cảnh kim tự tháp');
  assert.equal(etl.eras[1].cut && etl.eras[1].cut.kind, 'voyage', 'khám phá: tuyến tàu → cảnh hải trình');
  // Cổ đại: không có cảnh tàu buồm; công trình vẫn có cảnh xây
  const anc = tlOf(mk('Ancient Egypt: the first civilization', [era(-3100, [mon], { icon: 'crown' }), era(-2560, [mon], { icon: 'castle', scene: 'voyage', markers: [{ type: 'temple', name: 'Giza', at: [31.1, 29.9] }] }), era(-1250, [mon], { icon: 'castle', markers: [{ type: 'temple', name: 'Abu', at: [31.6, 22.3] }] })]));
  assert.equal(anc.kind, 'ancient'); assert.ok(!anc.eras.some(e => e.cut && e.cut.kind === 'voyage'), 'cổ đại: bỏ cảnh tàu buồm');
  assert.equal(anc.eras[2].cut && anc.eras[2].cut.kind, 'build', 'cổ đại: công trình → cảnh xây');
  // Triều đại: cuộn giấy (cải cách) → cảnh triều đình
  const dyn = tlOf(mk('The Tang Dynasty: a golden age', [era(618, [mon], { icon: 'scroll' }), era(755, [mon], { icon: 'swords' }), era(907, [mon], { icon: 'crown' })]));
  assert.equal(dyn.kind, 'dynasty'); assert.equal(dyn.eras[0].cut && dyn.eras[0].cut.kind, 'court', 'triều đại: cuộn giấy (cải cách) → triều đình');
  // Độc lập: ngôi sao (ngày độc lập) → cảnh triều đình / tuyên bố, không phải cảnh chợ
  const ind = tlOf(mk('Road to Independence', [era(1900, [mon], { icon: 'scroll' }), era(1945, [mon], { icon: 'star' })]));
  assert.equal(ind.kind, 'independence'); assert.equal(ind.eras[1].cut && ind.eras[1].cut.kind, 'court');
  // lời dặn riêng cho Muse của đế chế / triều đại / cổ đại
  for (const [kind, re] of [['empire', /camera đứng yên/], ['dynasty', /MỘT thế lực là triều đại/], ['ancient', /quanh dòng sông/]]) {
    const g = Plan.buildErasInstruction(Plan.options({ topic: 'X', language: 'vi' }), { title: 'X', country: 'Mongolia', lang: 'vi', kind, eras: [{ year: 1, title: 'a', focus: 'f' }, { year: 2, title: 'b', focus: 'f' }] }, { range: [1, 2], countryNames: ['Mongolia'] });
    assert.match(g, re, kind);
  }
});

test('thông tin đăng YouTube: tiêu đề đúng như trên video, chương có mốc giờ thật, thẻ và mô tả trong giới hạn', () => {
  const era = (year, title) => ({ year, title, caption: 'c', narration: 'One two three four five six seven eight nine ten eleven twelve words here today.', realms: [], markers: [], routes: [] });
  const script = { title: 'The Mongol Empire: From Steppe to Superpower', subtitle: 'How a few tribes ruled half the world', country: 'Mongolia', eras: [era(1206, 'Temujin united'), era(1219, 'Khwarazm falls'), era(1241, 'Europe trembles'), era(1260, 'Empire splits'), era(1368, 'Yuan ends')] };
  const tl = Plan.compile(script, null, { durations: [14, 14, 14, 14, 14], fps: 30 });
  const pack = Plan.publishPack(script, tl);
  assert.equal(pack.title, script.title, 'đúng tiêu đề trên video');
  assert.ok(pack.title.length <= 100);
  assert.equal(pack.chapters.length, 5);
  assert.equal(pack.chapters[0].clock, '0:00', 'chương đầu phải ở 0:00 (YouTube yêu cầu)');
  for (let k = 1; k < pack.chapters.length; k++) assert.ok(pack.chapters[k].t - pack.chapters[k - 1].t >= 10, 'mỗi chương dài từ 10 giây');
  assert.match(pack.description, /Chapters\n0:00 1206: Temujin united\n/);
  // Hashtag: tên nước đứng đầu (3 cái đầu hiện ngay trên tiêu đề YouTube), tổng ≤ 14 (YouTube bỏ qua TẤT CẢ nếu > 15), không trùng, không dấu cách, có cả từ khóa riêng của video.
  assert.match(pack.description, /#Mongolia #MapAnimation #History #MongoliaHistory #HistoryOfMongolia #Mongol #Steppe #HistoryMap/);
  assert.ok(pack.hashtags.length >= 12 && pack.hashtags.length <= 14, 'nhiều hashtag đề xuất nhưng không quá 15: ' + pack.hashtags.length);
  assert.equal(new Set(pack.hashtags.map(h => h.toLowerCase())).size, pack.hashtags.length, 'không trùng');
  assert.ok(pack.hashtags.every(h => /^#[\p{L}\p{N}_]+$/u.test(h)), 'hashtag không có dấu cách / ký tự lạ: ' + pack.hashtags);
  assert.ok(pack.hashtags.includes('#Steppe') || pack.hashtags.includes('#Mongol'), 'có hashtag lấy từ tiêu đề riêng của video: ' + pack.hashtags);
  assert.ok(pack.description.trim().endsWith(pack.hashtags.join(' ')), 'dòng cuối mô tả là toàn bộ hashtag');
  // Tiêu đề gợi ý khác: kiểu «Evolution of X: năm – năm (Map Animation)», ≤ 70 ký tự, khác tiêu đề hiện tại, không trùng nhau.
  assert.ok(pack.titles.length >= 3 && pack.titles.length <= 6, pack.titles.join(' | '));
  assert.ok(pack.titles.includes('Evolution of Mongolia: 1206 AD – 1368 AD (Map Animation)'.replace(/ AD/g, '')), 'năm của giai đoạn đầu và cuối: ' + pack.titles.join(' | '));
  assert.ok(pack.titles.every(x => x.length <= 100 && x !== script.title) && new Set(pack.titles).size === pack.titles.length);
  assert.ok(pack.titles.some(x => /Entire History of Mongolia/.test(x)));
  assert.match(pack.text, /\nHASHTAGS\n#Mongolia #MapAnimation #History[^\n]*\n\nTITLE IDEAS\n[^\n]*Mongolia/);
  const long = Plan.publishPack({ title: 'Egypt', country: 'Egypt', eras: [era(-3000, 'a'), era(-1500, 'b'), era(2000, 'c')] }, Plan.compile({ title: 'Egypt', country: 'Egypt', eras: [era(-3000, 'a'), era(-1500, 'b'), era(2000, 'c')] }, null, { durations: [60, 60, 60], fps: 30 }));
  assert.ok(long.titles.some(x => /^5,000 Years of Egypt in \d+ Minutes \(Map Animation\)$/.test(x)), 'chủ đề trải dài nhiều thế kỷ có kiểu «N năm trong M phút»: ' + long.titles.join(' | '));
  assert.ok(pack.description.length < 5000);
  assert.ok(pack.tags.join(', ').length <= 460 && pack.tags.includes('mongolia history') && pack.tags.includes('the mongol empire'));
  assert.match(pack.text, /^TITLE\nThe Mongol Empire: From Steppe to Superpower\n\nDESCRIPTION\n/);
  assert.match(pack.text, /\nTAGS\nthe mongol empire: from steppe to superpower, /);
  assert.equal(Plan.clock(3725), '1:02:05'); assert.equal(Plan.clock(75), '1:15');
  // Quá ít chương (kịch bản ngắn) thì không in mục Chapters, tránh YouTube bỏ qua cả danh sách.
  const short = Plan.publishPack({ title: 'Tiny', eras: [era(1, 'a')] }, Plan.compile({ title: 'Tiny', eras: [era(1, 'a')] }, null, { durations: [14], fps: 30 }));
  assert.deepEqual(short.chapters, []); assert.doesNotMatch(short.description, /Chapters/);
  assert.equal(Plan.publishPack({ title: '', eras: [] }, null).title, 'History');
});

test('ngôn ngữ video: Anh, Đức, Pháp, Nga — kịch bản, nhãn năm, chữ cố định và gói YouTube đều theo ngôn ngữ', () => {
  assert.deepEqual(Plan.LANGUAGES.map(l => l.id), ['en', 'de', 'fr', 'ru']);
  assert.equal(Plan.options({}).language, 'en', 'mặc định tiếng Anh');
  assert.equal(Plan.options({ language: 'fr' }).language, 'fr');
  assert.equal(Plan.options({ language: 'xx' }).language, 'en', 'ngôn ngữ lạ thì về tiếng Anh');
  assert.equal(Plan.yearLabel(-221, 'de'), '221 v. Chr.'); assert.equal(Plan.yearLabel(300, 'fr'), '300 apr. J.-C.'); assert.equal(Plan.yearLabel(300, 'ru'), '300 н. э.'); assert.equal(Plan.yearLabel(-221), '221 BC');
  for (const l of Plan.LANGUAGES) {
    assert.match(l.voice, new RegExp('^' + l.id + '-[A-Z]{2}-')); assert.ok(l.sample.length > 40 && l.label && l.vi);
    assert.ok(l.s.thanks && l.s.bcTag && l.s.adTag && l.s.people(2500000) && l.s.people(800));
  }
  assert.equal(Plan.strings('ru').thanks, 'Спасибо за просмотр'); assert.equal(Plan.strings('de').people(2500000), '2,5 Mio. Menschen');
  // Lời nhắc gửi Muse nói rõ ngôn ngữ, tên vùng (regions) luôn giữ tiếng Anh để khớp bản đồ.
  for (const [id, name] of [['de', 'TIẾNG ĐỨC'], ['fr', 'TIẾNG PHÁP'], ['ru', 'TIẾNG NGA']]) {
    const c = Plan.options({ topic: 'History of Testland', language: id });
    assert.match(Plan.buildOutlineInstruction(c, ['Mongolia']), new RegExp(name));
    assert.match(Plan.buildErasInstruction(c, { title: 'T', country: 'Mongolia', eras: [{ year: 1, title: 'x', focus: 'f' }] }, { range: [1, 1], countryNames: ['Mongolia'] }), new RegExp(name));
  }
  assert.doesNotMatch(Plan.buildOutlineInstruction(Plan.options({ topic: 'History of Testland' }), ['Mongolia']), /TIẾNG (ĐỨC|PHÁP|NGA)/);
  // Kịch bản mang ngôn ngữ đi suốt: normalizeScript → compile → publishPack.
  const era = (year, title) => ({ year, title, caption: 'c', narration: 'Eins zwei drei vier fünf sechs sieben acht neun zehn elf zwölf Wörter heute hier.', realms: [], markers: [], routes: [] });
  for (const [id, chapters, tag] of [['de', 'Kapitel', /#Geschichte/], ['fr', 'Chapitres', /#Histoire/], ['ru', 'Главы', /#История/]]) {
    const raw = { lang: id, title: 'T', subtitle: 'S', country: 'Mongolia', eras: [era(-221, 'a'), era(300, 'b'), era(1206, 'c'), era(1219, 'd'), era(1241, 'e')] };
    const { script } = Plan.normalizeScript(raw, null);
    assert.equal(script.lang, id);
    const tl = Plan.compile(script, null, { durations: [14, 14, 14, 14, 14], fps: 30 });
    assert.equal(tl.lang, id); assert.equal(tl.eras[0].label, Plan.yearLabel(-221, id));
    const pack = Plan.publishPack(script, tl);
    assert.equal(pack.lang, id); assert.ok(pack.description.includes('\n' + chapters + '\n0:00 ' + Plan.yearLabel(-221, id) + ': a'), pack.description); assert.match(pack.description, tag);
    assert.ok(pack.tags.length >= 5 && pack.tags.join(', ').length <= 460);
  }
  assert.equal(Plan.normalizeScript({ lang: 'zz', title: 'T', eras: [] }, null).script.lang, 'en');
  // assemble ghi ngôn ngữ và lời kêu gọi đăng ký của ngôn ngữ đó.
  const out = Plan.assemble({ title: 'T', subtitle: 'S', country: 'Mongolia', eras: [{ n: 1, year: 1, title: 'x' }] }, new Map(), 'fr');
  assert.equal(out.lang, 'fr'); assert.equal(out.outro, Plan.strings('fr').subscribe);
  // Vẽ khung và dựng video dùng đúng bảng chữ, không còn chữ tiếng Anh cố định.
  const draw = fs.readFileSync(path.join(__dirname, '..', 'src', 'maphist-draw.js'), 'utf8');
  assert.match(draw, /Plan\.strings\(tl\.lang\)\.thanks/); assert.match(draw, /Plan\.strings\(tl\.lang\)\.people\(n\)/); assert.match(draw, /Plan\.strings\(tl\.lang\)\[yearF < 0 \? 'bcTag' : 'adTag'\]/);
  assert.doesNotMatch(draw, /'Thanks for watching'|\$\{people\(n\)\} people/);
  const main = fs.readFileSync(path.join(__dirname, '..', 'src', 'main.cjs'), 'utf8');
  assert.match(main, /function pickMapVoice\(wanted,language\)/); assert.match(main, /language:config\.language,theme:config\.theme,storyMode:config\.storyMode,voice/); assert.match(main, /language:meta\.language,theme:meta\.theme,storyMode:meta\.storyMode,avoid/);
});

test('chữ to trên ảnh bìa (hook): Muse viết hoặc lấy từ tiêu đề, 1–5 từ VIẾT HOA, bỏ mạo từ, theo ngôn ngữ', () => {
  assert.equal(Plan.hookOf({ lang: 'en', title: 'The Aztec Empire: From a Lake Island to the Fall of Tenochtitlan' }), 'AZTEC EMPIRE');
  assert.equal(Plan.hookOf({ lang: 'en', title: 'World War II', hook: 'the war that changed everything' }), 'THE WAR THAT CHANGED EVERYTHING');
  assert.equal(Plan.hookOf({ lang: 'fr', title: 'L’Empire aztèque : d’une île du lac' }), 'EMPIRE AZTÈQUE');
  assert.equal(Plan.hookOf({ lang: 'ru', title: 'Империя ацтеков: от острова на озере' }), 'ИМПЕРИЯ АЦТЕКОВ');
  assert.equal(Plan.hookOf({ lang: 'de', title: 'Das Aztekenreich - Aufstieg und Fall' }), 'AZTEKENREICH');
  assert.equal(Plan.hookOf({ lang: 'ru', title: '' }), 'ИСТОРИЯ'); assert.equal(Plan.hookOf(null), 'HISTORY');
  const long = Plan.hookOf({ lang: 'en', hook: 'one two three four five six seven eight nine' }); assert.ok(long.split(' ').length <= 5 && long.length <= 34, long);
  // Lời nhắc gửi Muse đòi «hook» ngắn bằng đúng ngôn ngữ video; kịch bản giữ lại hook qua chuẩn hóa và biên dịch.
  for (const id of ['en', 'de', 'fr', 'ru']) {
    const p = Plan.buildOutlineInstruction(Plan.options({ topic: 'History of Testland', language: id }), ['Mongolia']);
    assert.ok(p.includes('"hook"') && p.includes(Plan.langOf(id).hookExample), id);
    assert.equal(Plan.langOf(id).hookExample, Plan.langOf(id).hookExample.toLocaleUpperCase(id));
  }
  const { script } = Plan.normalizeScript({ lang: 'de', title: 'T', hook: 'Herren der Steppe', eras: [] }, null);
  assert.equal(script.hook, 'Herren der Steppe'); assert.equal(Plan.compile(script, null, { durations: [], fps: 30 }).hook, 'HERREN DER STEPPE');
  assert.equal(Plan.assemble({ title: 'T', subtitle: 'S', hook: 'Хук', country: 'X', eras: [{ n: 1, year: 1, title: 'x' }] }, new Map(), 'ru').hook, 'Хук');
});

test('tiêu đề mở đầu: tiêu đề dài tự xuống dòng (tối đa 3 dòng) và luôn vừa khung; dải tên giai đoạn không tràn', () => {
  const { titleLayout } = require('../src/maphist-draw.js');
  const ctx = { font: '', measureText(s) { return { width: s.length * Number(/(\d+)px/.exec(this.font)[1]) * .52 }; } };   // giả lập đo chữ: rộng ~0,52 × cỡ chữ mỗi ký tự
  const widest = (r) => Math.max(...r.lines.map(l => { ctx.font = `700 ${r.size}px x`; return ctx.measureText(l).width; }));
  const short = titleLayout(ctx, 'The Mongol Empire', 1560);
  assert.deepEqual(short.lines, ['The Mongol Empire']); assert.equal(short.size, 128, 'tiêu đề ngắn giữ cỡ chữ lớn nhất, một dòng');
  const mid = titleLayout(ctx, 'The Aztec Empire: Rise, Fall and the Making of Modern Mexico', 1560);
  assert.equal(mid.lines.length, 2); assert.ok(mid.size >= 90 && widest(mid) <= 1560, JSON.stringify(mid));
  const long = titleLayout(ctx, 'The Aztec Empire: From a Lake Island to the Fall of Tenochtitlan — and the Mexico It Became', 1560);
  assert.ok(long.lines.length <= 3 && long.size >= 70 && widest(long) <= 1560, JSON.stringify(long));
  assert.equal(long.lines.join(' '), 'The Aztec Empire: From a Lake Island to the Fall of Tenochtitlan — and the Mexico It Became', 'không làm rơi chữ nào');
  const huge = titleLayout(ctx, 'word '.repeat(40).trim(), 1560);
  assert.ok(huge.lines.length <= 3 && huge.size >= 40 && huge.lines.join(' ').split(' ').length === 40);
  assert.deepEqual(titleLayout(ctx, '', 1560).lines, ['']);
  // nguồn: dải tên giai đoạn thu nhỏ chữ khi quá dài (không để tràn ra ngoài khung hình)
  const draw = fs.readFileSync(path.join(__dirname, '../src/maphist-draw.js'), 'utf8');
  assert.match(draw, /MAXW - 90\) \/ textW/);
});

test('nối app: mọi lệnh giao diện gọi đều có trong main.cjs và danh sách cho phép của preload; mọi id đều có trong index.html', () => {
  const read = f => fs.readFileSync(path.join(__dirname, '../src', f), 'utf8');
  const main = read('main.cjs'), preload = read('preload.cjs'), ui = read('maphist-ui.js'), html = read('index.html');
  const handlers = new Set([...main.matchAll(/^\s{4}(map[A-Z]\w*)\s*:/gm)].map(m => m[1]));
  assert.ok(handlers.size >= 9, [...handlers].join(','));
  const called = new Set([...ui.matchAll(/call\('(map[A-Z]\w*)'/g)].map(m => m[1]));
  for (const name of called) assert.ok(handlers.has(name), `main.cjs thiếu lệnh ${name}`);
  for (const name of handlers) assert.ok(preload.includes(`'${name}'`), `preload chưa cho phép ${name}`);
  for (const name of ['storySetupVoice', 'storyListen', 'chooseMusic', 'state']) assert.ok(preload.includes(`'${name}'`) || main.includes(`${name}:`), name);
  const ids = new Set([...ui.matchAll(/\$\('(map\w+)'\)/g)].map(m => m[1]));
  for (const id of ids) assert.ok(html.includes(`id="${id}"`), `index.html thiếu id ${id}`);
  for (const id of ['mapPanel', 'navMap', 'navMapCount', 'mapEditor']) assert.ok(html.includes(`id="${id}"`), id);
  for (const file of ['maphist-geo.js', 'maphist-plan.js', 'maphist-cartoon.js', 'maphist-scenes.js', 'maphist-docu.js', 'maphist-draw.js', 'maphist-ui.js']) assert.ok(html.includes(`src="${file}"`), file);
});

test('nối app: mọi việc tạo video bản đồ đều đòi gói Năm / Vĩnh viễn; xóa chỉ trong thư mục BanDo', () => {
  const main = fs.readFileSync(path.join(__dirname, '../src/main.cjs'), 'utf8');
  const checks = main.slice(main.indexOf('async function mapChecks'), main.indexOf('async function runMapBuild'));
  assert.match(checks, /requireLongTerm\(\)/);
  const block = name => { const i = main.indexOf(`    ${name}:`); return main.slice(i, main.indexOf('\n    },', i)); };
  for (const name of ['mapMake', 'mapRender']) assert.match(block(name), /await mapChecks\(\)/, name);
  assert.match(block('mapSaveScript'), /requireLongTerm\(\)/);
  const save = block('mapSave');
  assert.match(save, /data\?\.thumb/, 'lưu được cả thumbnail');
  assert.match(save, /meta\?\.thumb:meta\?\.output/, 'thumbnail lấy từ ảnh đã tạo, video lấy từ file đã dựng');
  assert.match(save, /extensions:thumb\?\['jpg','jpeg'\]:\['mp4'\]/);
  assert.match(save, /thumbSaveName\(meta\)/, 'thumbnail lưu mặc định theo tên video, không phải «thumbnail.jpg» chung chung');
  assert.match(main, /createMapService\(\{[^}]*ensureAllowed:\(\)=>licenseManager\.requireLongTerm\(\)/);
  assert.match(main, /createMapWriter\(\{[^}]*ensureAllowed:\(\)=>licenseManager\.requireLongTerm\(\)/);
  assert.match(main, /roots=\[path\.join\(out,'DonNha'\),path\.join\(out,'DongVat'\),path\.join\(out,'BanDo'\),path\.join\(out,'SoSanh'\)\]/);
  assert.match(main, /maphist:\{\.\.\.mapState,runs:settings\.mapRuns\|\|\{\},write:mapWriter\?\.status\(\)\|\|\{\},build:mapService\?\.status\(\)\|\|\{\}\}/);
});

test('«Tạo lại thumbnail»: lần bấm thứ hai trở đi vẽ chân dung MỚI, đổi biến thể, lỗi thì dùng lại chân dung cũ', () => {
  const main = fs.readFileSync(path.join(__dirname, '../src/main.cjs'), 'utf8');
  const i = main.indexOf('    mapThumb:'), thumb = main.slice(i, main.indexOf('\n    },', i));
  assert.match(thumb, /const again=Boolean\(meta\.thumb\),variant=again\?\(Number\(meta\.thumbN\)\|\|0\)\+1:0/, 'đã có ảnh thì đây là lần tạo lại, tăng số lần');
  assert.match(thumb, /mapPortrait\(id,figure,again\)/, 'tạo lại thì bắt Muse vẽ chân dung mới');
  assert.match(thumb, /if\(again\)\{const old=await mapPortrait\(id,figure,false\)/, 'Muse lỗi hay hàng đợi bận thì dùng lại chân dung cũ');
  assert.match(thumb, /mapService\.thumbnail\(\{[^}]*\bvariant\b[^}]*\}\)/, 'số lần bấm tới bộ vẽ ảnh bìa');
  assert.match(thumb, /meta\.thumbN=variant/, 'nhớ số lần bấm để lần sau đổi tiếp');
  assert.match(thumb, /newPortrait:/, 'báo cho giao diện biết chân dung có mới không');
  const j = main.indexOf('async function mapPortrait'), portrait = main.slice(j, main.indexOf('mapService=createMapService', j));
  assert.match(portrait, /if\(!fresh&&meta\.portrait&&meta\.portraitFor===figure/, 'fresh bỏ qua chân dung đã lưu');
  assert.match(portrait, /meta\.portraitAt=Date\.now\(\)/, 'đánh dấu thời điểm vẽ chân dung mới');
  assert.match(portrait, /Different artistic take/, 'lời nhắc đổi dáng / ánh sáng để Muse không trả lại đúng bức cũ');
  const copyAt = portrait.indexOf('fs.copyFile(out,dest)'), failAt = portrait.indexOf("throw Error('Muse chưa vẽ được chân dung");
  assert.ok(failAt > 0 && copyAt > failAt, 'chỉ ghi đè chân dung cũ SAU khi Muse vẽ thành công');
});

test('nhân vật chibi: tùy chọn tắt mặc định; chọn tối đa 3 thế lực nhiều giai đoạn nhất; lời nhắc vẽ toàn thân trên nền đen, không chữ', () => {
  assert.equal(Plan.options({}).chibi, false);
  assert.equal(Plan.options({ chibi: true }).chibi, true);
  assert.equal(Plan.options({ chibi: '1' }).chibi, true);
  assert.equal(Plan.options({ chibi: '0' }).chibi, false);
  assert.equal(Plan.options({ chibi: 'abc' }).chibi, false);
  const script = { figure: 'Genghis Khan, Mongol ruler', eras: [
    { year: 1206, realms: [{ name: 'Mongols', regions: ['A'] }] },
    { year: 1227, realms: [{ name: 'Mongols', regions: ['A', 'B'] }, { name: 'Jin', regions: ['C'] }] },
    { year: 1279, realms: [{ name: 'Mongols', regions: ['A', 'B', 'C'] }, { name: 'Song', regions: ['D'] }, { name: 'Jin', regions: ['C'] }, { name: 'Khwarazm', regions: ['E'] }] }
  ] };
  const cast = Plan.chibiCast(script, 3);
  assert.deepEqual(cast.map(c => c.realm), ['Mongols', 'Jin', 'Song'], 'xuất hiện nhiều giai đoạn nhất đứng trước');
  assert.equal(cast[0].who, 'Genghis Khan, Mongol ruler', 'thế lực chính dùng nhân vật chính của chủ đề');
  assert.equal(cast[1].who, '', 'thế lực khác dùng người đại diện chung');
  assert.equal(cast[0].year, 1206);
  assert.equal(Plan.chibiCast(script, 1).length, 1);
  assert.deepEqual(Plan.chibiCast({ eras: [] }), []);
  assert.deepEqual(Plan.chibiCast(null), []);
  const main = Plan.chibiPrompt(cast[0]), other = Plan.chibiPrompt(cast[1]);
  for (const text of [main, other]) for (const part of ['chibi', 'FULL BODY', 'PURE SOLID BLACK background', 'No text']) assert.ok(text.includes(part), part);
  assert.match(main, /Genghis Khan, Mongol ruler/);
  assert.match(other, /typical ruler or commander of the Jin/);
  assert.match(main, /around the year 1206/);
});

test('nhân vật chibi: nối vào app — vẽ qua hàng đợi Muse từng ảnh, dùng lại ảnh đã lưu, bận / lỗi thì bỏ qua, Dừng được, lưu lựa chọn khi dựng lại', () => {
  const main = fs.readFileSync(path.join(__dirname, '../src/main.cjs'), 'utf8');
  const i = main.indexOf('async function mapChibis'), fn = main.slice(i, main.indexOf('async function mapPhotos'));
  assert.match(fn, /mapPlan\.chibiCast\(\{\.\.\.raw,figure\},3\)/, 'tối đa 3 nhân vật, nhân vật chính lấy từ chủ đề');
  assert.match(fn, /cached=matchingArtFile\(have\[c\.realm\],fingerprint\);\s*if\(await good\(cached\)\)\{urls\[c\.realm\]=await dataUrl/, 'ảnh đã vẽ thì dùng lại, không tốn thêm lượt');
  assert.match(fn, /if\(queue\.active\|\|starting\)\{notes\.push/, 'hàng đợi đang bận thì bỏ qua, không chặn việc dựng');
  assert.match(fn, /catch\(e\)\{\s*if\(e\.name==='AbortError'\)throw e;\s*notes\.push/, 'Muse lỗi thì ghi chú rồi làm tiếp ảnh sau');
  assert.match(fn, /signal\?\.aborted/, 'bấm Dừng được giữa lúc chờ Muse vẽ');
  assert.match(fn, /kind:'image'/);
  const copyAt = fn.indexOf('fs.copyFile(out,dest)'), failAt = fn.indexOf("throw Error('Muse chưa vẽ được nhân vật");
  assert.ok(failAt > 0 && copyAt > failAt, 'chỉ chép ảnh về thư mục video sau khi Muse vẽ thành công');
  const build = main.slice(main.indexOf('async function runMapBuild'), main.indexOf('// Muse soạn kịch bản; auto=true'));
  assert.match(build, /if\(meta\.chibi\)\{\s*const made=await mapChibis\(runId,script,mapBuildAbort\.signal/, 'chỉ vẽ chibi khi người dùng chọn');
  assert.match(build, /mapService\.make\(\{runId,chibis,/, 'ảnh chibi đưa xuống bộ dựng');
  assert.match(main, /mapCancel: async\(\)=>\{[^}]*mapBuildAbort\?\.abort\(\)/, 'nút Dừng cũng dừng bước vẽ chibi');
  assert.match(main, /if\(data\?\.chibi!==undefined\)meta\.chibi=mapPlan\.options\(\{chibi:data\.chibi\}\)\.chibi/, 'dựng lại nhận lựa chọn chibi mới');
  assert.match(main, /aspect:config\.aspect,chibi:config\.chibi,/, 'lúc tạo video lưu lựa chọn chibi');
});

test('nhân vật chibi: chạy thật hàm vẽ nhân vật của app với hàng đợi giả — vẽ, dùng lại, bận thì bỏ qua, lỗi thì ghi chú, Dừng thì thoát', async () => {
  const vm = require('node:vm'), main = fs.readFileSync(path.join(__dirname, '../src/main.cjs'), 'utf8');
  const i = main.indexOf('async function mapChibis'), src = main.slice(i, main.indexOf('async function mapPhotos'));
  const out = tmp(), png = Buffer.alloc(4000, 7), saved = [];
  const run = { name: 'Thử', topic: 'Mongols' };
  const make = ({ busy = false, fail = false } = {}) => {
    const jobs = [], asked = [];
    const queue = { jobs, active: busy, async add(list) { for (const j of list) { asked.push(j.prompt); jobs.push({ id: 'j' + asked.length, status: 'pending', ...j }); } }, async remove(id) { const k = jobs.findIndex(j => j.id === id); if (k >= 0) jobs.splice(k, 1); } };
    const handlers = { async start() { for (const j of jobs) { if (fail) Object.assign(j, { status: 'failed', error: 'Muse từ chối' }); else { const f = path.join(out, 'muse-' + j.id + '.png'); fs.writeFileSync(f, png); Object.assign(j, { status: 'completed', output: f }); } } } };
    const ctx = vm.createContext({ fs: fs.promises, path, settings: { output: out }, mapRuns: () => ({ r1: run }), mapFolder: (o, id) => path.join(o, 'BanDo', id), mapPlan: Plan, artFingerprint, matchingArtFile, queue, handlers, starting: false, save: async () => { saved.push(1); }, setTimeout: (fn) => setTimeout(fn, 1), Date, Promise, Error, Object, String, Array });
    vm.runInContext(src + '\nthis.mapChibis = mapChibis;', ctx);
    return { fn: ctx.mapChibis, asked, queue };
  };
  const raw = { title: 'The Mongols', figure: 'Genghis Khan', eras: [{ year: 1206, realms: [{ name: 'Mongols', regions: ['A'] }] }, { year: 1227, realms: [{ name: 'Mongols', regions: ['A', 'B'] }, { name: 'Jin', regions: ['C'] }] }] };
  const progress = [];
  const a = make(); const r1 = await a.fn('r1', raw, undefined, t => progress.push(t));
  assert.deepEqual(Object.keys(r1.urls).sort(), ['Jin', 'Mongols'], 'mỗi thế lực chính một ảnh');
  assert.match(r1.urls.Mongols, /^data:image\/png;base64,/);
  assert.equal(a.asked.length, 2, 'mỗi nhân vật đúng một lượt vẽ');
  assert.match(a.asked[0], /Genghis Khan/);
  for (const prompt of a.asked) assert.ok(fs.existsSync(path.join(out, 'BanDo', 'r1', `chibi-${artFingerprint(prompt)}.png`)), 'ảnh được chép về thư mục video');
  assert.equal(r1.notes.length, 0);
  assert.ok(progress.some(t => /nhân vật chibi 1\/2/.test(t)), 'báo tiến độ từng nhân vật');
  assert.equal(a.queue.jobs.length, 0, 'dọn việc vẽ khỏi hàng đợi sau khi xong');
  // dựng lại: dùng ảnh đã lưu, không tốn thêm lượt vẽ
  const b = make(); const r2 = await b.fn('r1', raw);
  assert.equal(b.asked.length, 0); assert.deepEqual(Object.keys(r2.urls).sort(), ['Jin', 'Mongols']);
  const edited = make();
  await edited.fn('r1', { ...raw, figure: 'Ögedei Khan' });
  assert.equal(edited.asked.length, 1, 'đổi người cùng một thế lực chỉ yêu cầu vẽ lại người tương ứng');
  assert.match(edited.asked[0], /Ögedei Khan/);
  // hàng đợi đang bận: bỏ qua, có ghi chú, không ném lỗi
  delete run.chibis;
  const c = make({ busy: true }); const r3 = await c.fn('r1', raw);
  assert.equal(Object.keys(r3.urls).length, 0); assert.equal(r3.notes.length, 2); assert.match(r3.notes[0], /Hàng đợi Muse đang chạy/);
  // Muse không vẽ được: ghi chú rồi tiếp tục (không làm hỏng video)
  const d = make({ fail: true }); const r4 = await d.fn('r1', raw);
  assert.equal(Object.keys(r4.urls).length, 0); assert.equal(r4.notes.length, 2); assert.match(r4.notes[0], /Muse chưa vẽ được nhân vật/);
  // bấm Dừng trước khi vẽ: thoát bằng AbortError
  const ac = new AbortController(); ac.abort();
  await assert.rejects(make().fn('r1', raw, ac.signal), e => e.name === 'AbortError');
  fs.rmSync(out, { recursive: true, force: true });
});

test('ảnh thật: tùy chọn tắt mặc định; chọn tối đa 4 giai đoạn CÓ cảnh cắt, rải đều; lời nhắc vẽ ảnh chân thực, không chữ, đúng khung', () => {
  assert.equal(Plan.options({}).photos, false);
  assert.equal(Plan.options({ photos: true }).photos, true);
  assert.equal(Plan.options({ photos: '1' }).photos, true);
  assert.equal(Plan.options({ photos: '0' }).photos, false);
  assert.equal(Plan.options({ photos: 'abc' }).photos, false);
  const script = Plan.normalizeScript(copy(sample), geo).script;
  const tl = Plan.compile(script, geo, { durations: script.eras.map(() => 30), fps: 30 });
  const withCut = tl.eras.filter(e => e.cut).map(e => e.index);
  assert.ok(withCut.length >= 2, 'kịch bản mẫu có ít nhất 2 giai đoạn có cảnh cắt');
  const cast = Plan.photoCast(script, 4);
  assert.ok(cast.length >= 1 && cast.length <= 4, 'tối đa 4 ảnh');
  assert.deepEqual(cast.map(c => c.era), [...new Set(cast.map(c => c.era))].sort((a, b) => a - b), 'không trùng, theo thứ tự thời gian');
  for (const c of cast) assert.ok(withCut.includes(c.era), `giai đoạn ${c.era} phải có cảnh cắt (nếu không ảnh vẽ xong cũng không dùng)`);
  assert.equal(Plan.photoCast(script, 1).length, 1);
  assert.deepEqual(Plan.photoCast(script, 0), []);
  assert.deepEqual(Plan.photoCast({ eras: [] }), []);
  assert.deepEqual(Plan.photoCast(null), []);
  // nhiều giai đoạn có cảnh: ảnh rải đều, gồm cả giai đoạn đầu và cuối trong số giai đoạn có cảnh
  const many = { kind: 'war', country: 'Testland', title: 'T', eras: Array.from({ length: 12 }, (_, i) => ({ title: 'Era ' + i, year: 1900 + i, icon: 'swords', markers: [], narration: `Sentence ${i} here. And another one.`, realms: [] })) };
  const spread = Plan.photoCast(many, 4);
  assert.equal(spread.length, 4);
  assert.equal(spread[0].era, 0); assert.equal(spread[3].era, 11);
  assert.ok(spread[1].era > 0 && spread[2].era < 11 && spread[1].era < spread[2].era);
  const wide = Plan.photoPrompt(spread[1]), tall = Plan.photoPrompt(spread[1], { aspect: '9:16' });
  for (const text of [wide, tall]) for (const part of ['realistic', 'No text', 'no watermark', 'no gore', 'Era ' + spread[1].era, 'Sentence ' + spread[1].era + ' here.', 'Testland', 'around the year ' + (1900 + spread[1].era)]) assert.ok(text.includes(part), part);
  assert.match(wide, /21:9/); assert.match(tall, /4:3/);
  assert.match(Plan.photoPrompt({ title: 'Founding', year: -753, place: '', scene: '' }), /around the year 753 BC/);
});

test('ảnh thật: nối vào app — vẽ qua hàng đợi Muse, dùng lại ảnh đã lưu, chỉ kiểu hoạt hình sáng, bận / lỗi thì bỏ qua, Dừng được, lưu lựa chọn', () => {
  const main = fs.readFileSync(path.join(__dirname, '../src/main.cjs'), 'utf8');
  const i = main.indexOf('async function mapPhotos'), fn = main.slice(i, main.indexOf('async function runMapBuild'));
  assert.match(fn, /mapPlan\.photoCast\(script,4\)/, 'tối đa 4 ảnh');
  assert.match(fn, /script\.theme!=='cartoon'\)\{notes\.push/, 'kiểu khác không có khung cắt cảnh nên không tốn lượt vẽ');
  assert.match(fn, /cached=matchingArtFile\(have\[key\],fingerprint\);\s*if\(await good\(cached\)\)/, 'ảnh đã vẽ cho đúng giai đoạn đó thì dùng lại, đổi kịch bản thì vẽ lại');
  assert.match(fn, /if\(queue\.active\|\|starting\)\{notes\.push/, 'hàng đợi đang bận thì bỏ qua, không chặn việc dựng');
  assert.match(fn, /catch\(e\)\{\s*if\(e\.name==='AbortError'\)throw e;\s*notes\.push/, 'Muse lỗi thì ghi chú rồi làm tiếp ảnh sau');
  assert.match(fn, /signal\?\.aborted/);
  const copyAt = fn.indexOf('fs.copyFile(out,dest)'), failAt = fn.indexOf("throw Error('Muse chưa vẽ được ảnh");
  assert.ok(failAt > 0 && copyAt > failAt, 'chỉ chép ảnh về thư mục video sau khi Muse vẽ thành công');
  const build = main.slice(main.indexOf('async function runMapBuild'), main.indexOf('// Muse soạn kịch bản; auto=true'));
  assert.match(build, /if\(meta\.photos\)\{\s*const made=await mapPhotos\(runId,script,mapBuildAbort\.signal/, 'chỉ vẽ ảnh khi người dùng chọn');
  assert.match(build, /mapService\.make\(\{runId,chibis,photos,/, 'ảnh đưa xuống bộ dựng');
  assert.match(main, /if\(data\?\.photos!==undefined\)meta\.photos=mapPlan\.options\(\{photos:data\.photos\}\)\.photos/, 'dựng lại nhận lựa chọn ảnh thật mới');
  assert.match(main, /chibi:config\.chibi,photos:config\.photos,status:'writing'/, 'lúc tạo video lưu lựa chọn ảnh thật');
  const html = fs.readFileSync(path.join(__dirname, '../src/index.html'), 'utf8'), ui = fs.readFileSync(path.join(__dirname, '../src/maphist-ui.js'), 'utf8');
  assert.match(html, /<select id="mapPhotos">/);
  assert.equal((ui.match(/photos: \$\('mapPhotos'\)\.value/g) || []).length, 4, 'cấu hình, hai nút dựng lại và phần nhớ lựa chọn đều mang ảnh thật');
  assert.match(ui, /photos: c\.photos,/, 'tạo video mang lựa chọn ảnh thật');
  assert.match(ui, /\$\('mapPhotos'\)\.onchange = remember/);
});

test('ảnh thật: chạy thật hàm vẽ ảnh của app với hàng đợi giả — vẽ, dùng lại, đổi giai đoạn thì vẽ lại, bận / lỗi thì ghi chú, kiểu khác bỏ qua, Dừng thì thoát', async () => {
  const vm = require('node:vm'), main = fs.readFileSync(path.join(__dirname, '../src/main.cjs'), 'utf8');
  const i = main.indexOf('async function mapPhotos'), src = main.slice(i, main.indexOf('async function runMapBuild'));
  const out = tmp(), png = Buffer.alloc(4000, 9);
  const run = { name: 'Thử', aspect: '16:9' };
  const make = ({ busy = false, fail = false } = {}) => {
    const jobs = [], asked = [];
    const queue = { jobs, active: busy, async add(list) { for (const j of list) { asked.push(j.prompt); jobs.push({ id: 'j' + asked.length, status: 'pending', ...j }); } }, async remove(id) { const k = jobs.findIndex(j => j.id === id); if (k >= 0) jobs.splice(k, 1); } };
    const handlers = { async start() { for (const j of jobs) { if (fail) Object.assign(j, { status: 'failed', error: 'Muse từ chối' }); else { const f = path.join(out, 'muse-' + j.id + '.png'); fs.writeFileSync(f, png); Object.assign(j, { status: 'completed', output: f }); } } } };
    const ctx = vm.createContext({ fs: fs.promises, path, settings: { output: out }, mapRuns: () => ({ r1: run }), mapFolder: (o, id) => path.join(o, 'BanDo', id), mapPlan: Plan, artFingerprint, matchingArtFile, ensureMapGeo: async () => geo, queue, handlers, starting: false, save: async () => {}, setTimeout: (fn) => setTimeout(fn, 1), Date, Promise, Error, Object, String, Array });
    vm.runInContext(src + '\nthis.mapPhotos = mapPhotos;', ctx);
    return { fn: ctx.mapPhotos, asked, queue };
  };
  const script = Plan.normalizeScript(copy(sample), geo).script, want = Plan.photoCast(script, 4);
  const progress = [];
  const a = make(); const r1 = await a.fn('r1', copy(sample), undefined, t => progress.push(t));
  assert.deepEqual(Object.keys(r1.urls).map(Number).sort((x, y) => x - y), want.map(c => c.era), 'mỗi giai đoạn được chọn một ảnh, khóa là số thứ tự giai đoạn');
  assert.match(Object.values(r1.urls)[0], /^data:image\/png;base64,/);
  assert.equal(a.asked.length, want.length, 'mỗi ảnh đúng một lượt vẽ');
  assert.match(a.asked[0], /realistic/); assert.match(a.asked[0], /21:9/, 'video ngang xin khung rộng');
  for (const prompt of a.asked) assert.ok(fs.existsSync(path.join(out, 'BanDo', 'r1', `anh-that-${artFingerprint(prompt)}.png`)), 'ảnh được chép về thư mục video');
  assert.equal(r1.notes.length, 0);
  assert.ok(progress.some(t => new RegExp(`ảnh thật 1/${want.length}`).test(t)), 'báo tiến độ từng ảnh');
  assert.equal(a.queue.jobs.length, 0, 'dọn việc vẽ khỏi hàng đợi sau khi xong');
  // dựng lại: dùng ảnh đã lưu, không tốn thêm lượt vẽ
  const b = make(); const r2 = await b.fn('r1', copy(sample));
  assert.equal(b.asked.length, 0); assert.equal(Object.keys(r2.urls).length, want.length);
  // Đổi mốc trong kịch bản nhưng giữ nguyên tiêu đề: vẽ lại đúng ảnh.
  const changed = copy(sample);
  changed.eras[want[0].era].year += 1;
  const b2 = make(); await b2.fn('r1', changed);
  assert.equal(b2.asked.length, 1, 'chỉ vẽ lại giai đoạn đã đổi');
  // video dọc: lời nhắc xin khung 4:3
  delete run.photoFiles; run.aspect = '9:16';
  const t = make(); await t.fn('r1', copy(sample));
  assert.match(t.asked[0], /4:3/);
  run.aspect = '16:9';
  // hàng đợi đang bận: bỏ qua, có ghi chú, không ném lỗi
  delete run.photoFiles;
  const c = make({ busy: true }); const r3 = await c.fn('r1', copy(sample));
  assert.equal(Object.keys(r3.urls).length, 0); assert.equal(r3.notes.length, want.length); assert.match(r3.notes[0], /Hàng đợi Muse đang chạy/);
  // Muse không vẽ được: ghi chú rồi tiếp tục
  const d = make({ fail: true }); const r4 = await d.fn('r1', copy(sample));
  assert.equal(Object.keys(r4.urls).length, 0); assert.equal(r4.notes.length, want.length); assert.match(r4.notes[0], /Muse chưa vẽ được ảnh/);
  // kiểu khác hoạt hình sáng: không có khung cắt cảnh, không tốn lượt vẽ
  delete run.photoFiles;
  const e = make(); const r5 = await e.fn('r1', { ...copy(sample), theme: 'docu' });
  assert.equal(e.asked.length, 0); assert.equal(Object.keys(r5.urls).length, 0); assert.match(r5.notes[0], /Hoạt hình sáng/);
  // bấm Dừng trước khi vẽ: thoát bằng AbortError
  const ac = new AbortController(); ac.abort();
  await assert.rejects(make().fn('r1', copy(sample), ac.signal), x => x.name === 'AbortError');
  fs.rmSync(out, { recursive: true, force: true });
});

test('viết kịch bản: tài khoản rảnh được thuê và trả lại sau khi xong hoặc khi lỗi', async () => {
  let released = 0;
  const lease = () => ({ index: 2, release: () => { released++; } });
  await writer(fakeMapMuse({ eras: 12 }), { leaseAccount: lease }).write({ options: { topic: 'History of Testland', minutes: 3 } });
  assert.equal(released, 1, 'trả lại sau khi xong');
  await assert.rejects(writer(fakeMapMuse({ eras: 12, drop: n => n === 8 }), { leaseAccount: lease }).write({ options: { topic: 'x y z', minutes: 3 } }), /giai đoạn 8/);
  assert.equal(released, 2, 'trả lại cả khi lỗi');
});

test('chọn tài khoản Muse rảnh: tài khoản 1 bận thì dùng tài khoản đang mở khác; hàng đợi còn việc thì giữ nguyên các tài khoản chạy song song', () => {
  const { takenAccounts, pickAccount } = require('../src/account-pick.cjs');
  const open = set => i => set.includes(i);
  // Không bận gì: dùng tài khoản đang mở đầu tiên (hoặc tài khoản 1 nếu chưa mở gì).
  assert.equal(pickAccount({ taken: takenAccounts({}), isOpen: open([0, 1]) }), 0);
  assert.equal(pickAccount({ taken: takenAccounts({}), isOpen: open([]) }), 0);
  // Tài khoản 1 đang phân tích truyện: dùng tài khoản 2 nếu đang mở, không có thì không còn gì rảnh.
  assert.equal(pickAccount({ taken: takenAccounts({ accountOneBusy: true }), isOpen: open([0, 1]) }), 1);
  assert.equal(pickAccount({ taken: takenAccounts({ accountOneBusy: true }), isOpen: open([0]) }), -1);
  // Hàng đợi đang chạy ba tài khoản và còn việc chờ: chỉ tài khoản thứ 4 (ngoài «Chạy song song») rảnh.
  const jobs = [{ status: 'running', account: 1 }, { status: 'running', account: 2 }, { status: 'pending' }];
  assert.equal(pickAccount({ taken: takenAccounts({ queueActive: true, jobs, accountCount: 3 }), isOpen: open([0, 1, 2]) }), -1);
  assert.equal(pickAccount({ taken: takenAccounts({ queueActive: true, jobs, accountCount: 3 }), isOpen: open([0, 1, 2, 3]) }), 3);
  // Hết việc chờ: tài khoản không chạy việc nào rảnh ngay cả trong «Chạy song song».
  const last = [{ status: 'running', account: 1 }, { status: 'running', account: 2 }, { status: 'completed', account: 3 }];
  assert.equal(pickAccount({ taken: takenAccounts({ queueActive: true, jobs: last, accountCount: 3 }), isOpen: open([0, 1, 2]) }), 2);
  // Việc đang chạy chưa rõ tài khoản: coi mọi tài khoản song song là bận.
  assert.equal(pickAccount({ taken: takenAccounts({ queueActive: true, jobs: [{ status: 'running' }], accountCount: 2 }), isOpen: open([0, 1]) }), -1);
  // Tài khoản đang được thuê (ví dụ đang viết) không được thuê lần nữa.
  assert.equal(pickAccount({ taken: takenAccounts({ leases: [0, 1] }), isOpen: open([0, 1, 2]) }), 2);
  const main = fs.readFileSync(path.join(__dirname, '../src/main.cjs'), 'utf8');
  assert.match(main, /createMapWriter\(\{[^}]*leaseAccount:owner=>leaseMuseAccount\(owner\)/);
});

test('lời nhắc Muse cho kiểu tài liệu tối: nhiều thế lực nhiều màu, gạch chéo, 2–5 địa danh; kiểu khác giữ nguyên 1–4 thế lực', () => {
  const outline = { title: 'The Rise of the Russian Empire', eras: [{ year: 1700, title: 'a', focus: 'b' }] };
  const make = theme => Plan.buildErasInstruction({ theme, language: 'en', kind: 'empire' }, outline, { range: [1, 1], countryNames: ['Russia'] });
  const docu = make('docu'), cartoon = make('cartoon');
  assert.match(docu, /4–9 thế lực/); assert.match(docu, /"hatch"/); assert.match(docu, /markers: 2–5/); assert.match(docu, /MỖI THẾ LỰC MỘT MÀU KHÁC HẲN/);
  assert.match(cartoon, /1–4 thế lực/); assert.doesNotMatch(cartoon, /hatch/); assert.match(cartoon, /markers: 0–3/);
});

test('kiểu tài liệu tối: cho tới 10 thế lực mỗi giai đoạn, giữ cờ gạch chéo, camera bám địa danh chứ không ôm cả nước lớn', () => {
  const src = copy(sample); src.theme = 'docu';
  const realm = (name, region, extra = {}) => ({ name, regions: [region], colors: ['#d92d45'], flag: 'solid', face: false, ...extra });
  src.eras = [{ year: 1700, title: 'x', caption: 'x', narration: 'x y z', realms: ['Russia', 'Sweden', 'Finland', 'Poland', 'Turkey', 'Germany', 'France', 'Italy', 'Spain', 'Norway', 'Denmark'].map((n, i) => realm(n, n, { face: i === 0 })), markers: [{ type: 'capital', name: 'St Petersburg', at: [30.3, 59.9] }], routes: [] }];
  src.eras[0].realms[1].hatch = true; src.eras[0].realms[1].colors = ['#d92d45', '#2f6fd6'];
  const n = Plan.normalizeScript(src, geo), e = n.script.eras[0];
  assert.equal(e.realms.length, 10, 'tài liệu tối nhận tới 10 thế lực');
  assert.equal(e.realms[1].hatch, true); assert.equal(e.realms[0].hatch, false);
  const cartoon = Plan.normalizeScript({ ...copy(src), theme: 'cartoon' }, geo).script.eras[0];
  assert.equal(cartoon.realms.length, 6, 'kiểu khác vẫn tối đa 6');
  const tl = Plan.compile(n.script, geo, { durations: [8], fps: 30 }), v = tl.eras[0].view;
  assert.ok(v.span >= 14 && v.span <= 150, 'zoom sát địa danh: ' + v.span);
  assert.ok(Math.abs(v.lon - 30.3) < 5 && Math.abs(v.lat - 59.9) < 5, 'tâm khung ở St Petersburg: ' + JSON.stringify(v));
});

test('ảnh bìa «Chiến dịch»: Muse viết câu hỏi (headline) và nhân vật (figure); thiếu thì lấy tiêu đề dạng How/Why hoặc ghép từ chủ đề; lời nhắc dàn ý đòi cả hai', () => {
  const ask = Plan.buildOutlineInstruction(Plan.options({ topic: 'Alexander the Great', language: 'en' }), { marker: 'x' });
  for (const part of ['"headline"', '"figure"', 'HOW DID A TRIBE OF HORSE ARCHERS CONQUER HALF THE WORLD?', 'KHÔNG thêm đuôi «(Map Animation)»', 'on the Map: How Did Horse Archers', 'NGƯỜI THẬT nổi bật nhất']) assert.ok(ask.includes(part), 'lời nhắc dàn ý thiếu: ' + part);
  assert.equal(Plan.headlineOf({ lang: 'en', headline: 'why could no one defeat him?' }), 'WHY COULD NO ONE DEFEAT HIM?', 'viết hoa, giữ câu hỏi của Muse');
  assert.equal(Plan.headlineOf({ lang: 'en', title: 'How the Mongols Conquered Half the World (Map Animation)' }), 'HOW THE MONGOLS CONQUERED HALF THE WORLD', 'tiêu đề How/Why dùng luôn, bỏ ngoặc cuối');
  assert.match(Plan.headlineOf({ lang: 'en', title: 'The Roman Empire: Rise and Fall', country: 'Rome' }), /^HOW ROME /, 'tiêu đề thường: ghép câu «How …» từ chủ đề');
  assert.ok(Plan.headlineOf({ lang: 'en', headline: 'WHY '.repeat(40) }).length <= 96, 'cắt tối đa 96 ký tự');
  assert.equal(Plan.headlineOf({ lang: 'ru', headline: 'почему его никто не смог победить?' }), 'ПОЧЕМУ ЕГО НИКТО НЕ СМОГ ПОБЕДИТЬ?');
  // đi qua chuẩn hóa kịch bản và dòng thời gian
  const geo = Geo.build(JSON.parse(zlib.gunzipSync(fs.readFileSync(path.join(__dirname, '../src/assets/maphist/world.json.gz'))).toString('utf8')));
  const cats = JSON.parse(fs.readFileSync(path.join(__dirname, '../tools/maphist-categories.json'), 'utf8'));
  const script = JSON.parse(JSON.stringify(cats.find(c => c.id === 'war').sample.script));
  script.headline = 'How did one small kingdom conquer half the world?'; script.figure = 'Alexander the Great, king of Macedon';
  const n = Plan.normalizeScript(script, geo);
  assert.equal(n.script.figure, 'Alexander the Great, king of Macedon');
  assert.equal(n.script.headline, 'How did one small kingdom conquer half the world?');
  const tl = Plan.compile(n.script, geo, { durations: [], fps: 30 });
  assert.equal(tl.headline, 'HOW DID ONE SMALL KINGDOM CONQUER HALF THE WORLD?');
  assert.equal(tl.figure, 'Alexander the Great, king of Macedon');
});

test('ảnh bìa «Chiến dịch» cho cả video quốc gia / đế chế / triều đại; kịch bản cũ chưa có «figure» thì đoán nhân vật từ chủ đề, thế chiến thì không vẽ chân dung', () => {
  assert.deepEqual(Plan.CAMPAIGN_KINDS, ['war', 'empire', 'dynasty', 'country']);
  assert.match(Plan.figureOf({ title: 'How Mongolia Became What It Is Today (Map Animation)' }), /^Genghis Khan/);
  assert.match(Plan.figureOf({ title: "How the Hundred Years' War Redrew France (Map Animation)" }), /^Joan of Arc/);
  assert.match(Plan.figureOf({ title: 'The Fall of Rome' }), /^Julius Caesar/);
  assert.match(Plan.figureOf({ title: 'The American Civil War' }), /^Abraham Lincoln/, 'nội chiến Mỹ không bị «America» kéo thành Washington');
  assert.equal(Plan.figureOf({ title: 'World War II: How the Allies Won' }), '', 'thế chiến: không chân dung');
  assert.equal(Plan.figureOf({ title: 'The Vietnam War' }), '', 'cuộc chiến hiện đại: không đoán');
  assert.equal(Plan.figureOf({ title: 'A thousand years of independence' }), '', '«thousand» không khớp «usa»');
  assert.equal(Plan.figureOf({ title: 'Frankfurt trade fair' }), '', '«Frankfurt» không khớp «Franks»');
  assert.equal(Plan.figureOf({ title: 'How Mongolia Became', figure: 'Kublai Khan, Mongol emperor' }), 'Kublai Khan, Mongol emperor', 'tên Muse ghi trong kịch bản luôn được ưu tiên');
  assert.match(Plan.figureOf({ title: 'A Short History', eras: [{ title: 'The Ottoman rise' }] }), /^Suleiman/, 'tiêu đề không ra thì tìm trong tên giai đoạn');
});

test('tiêu đề / câu to trên ảnh bìa dài và cụ thể, không «10 video như một»: kịch bản cũ lấy phụ đề làm câu to, gợi ý kiểu «X on the Map», thứ tự xoay theo chủ đề, lời nhắc đòi nhiều khung câu và đưa tiêu đề cũ để tránh lặp', () => {
  const sc = { lang: 'en', title: 'How the Mongols Built the Largest Land Empire (Map Animation)', subtitle: 'How horse archers from the steppe built the largest land empire in history.', country: 'Mongolia', eras: [{ year: 1206, title: 'a' }, { year: 1368, title: 'b' }] };
  assert.equal(Plan.headlineOf(sc), 'HOW HORSE ARCHERS FROM THE STEPPE BUILT THE LARGEST LAND EMPIRE IN HISTORY', 'phụ đề How… cụ thể thay câu chung «How X Became What It Is Today»');
  assert.ok(Plan.headlineOf({ ...sc, subtitle: 'WHY ' + 'x '.repeat(80) }).length <= 96, 'tối đa 96 ký tự');
  assert.equal(Plan.headlineOf({ ...sc, headline: 'Why did nobody stop him?' }), 'WHY DID NOBODY STOP HIM?', 'headline Muse viết luôn được ưu tiên');
  const ideas = Plan.publishPack(sc, null, { seconds: 600 }).titles;
  assert.ok(ideas.some(x => /^Mongolia on the Map: How horse archers/.test(x)) && ideas.some(x => /^The Rise and Fall of Mongolia/.test(x)), ideas.join(' | '));
  const first = new Set(['Mongolia', 'Egypt', 'Rome', 'Japan', 'Peru', 'Russia', 'Spain'].map(c => Plan.publishPack({ ...sc, title: c + ' x', country: c }, null, { seconds: 600 }).titles[0].replace(/Mongolia|Egypt|Rome|Japan|Peru|Russia|Spain/, 'X').replace(/\d+/g, 'N')));
  assert.ok(first.size >= 3, 'các chủ đề khác nhau mở đầu bằng khung câu khác nhau: ' + [...first].join(' | '));
  const ask = Plan.buildOutlineInstruction(Plan.options({ topic: 'Mongol Empire', language: 'en', titles: ['How the Mongols Built the Largest Land Empire (Map Animation)', 'Why Rome Fell'] }), { marker: 'x' });
  assert.ok(ask.includes('TIÊU ĐỀ CÁC VIDEO TRƯỚC') && ask.includes('Why Rome Fell'), 'đưa tiêu đề cũ để Muse đặt khung khác');
  assert.ok(ask.includes('60–95 ký tự') && ask.includes('8–14 từ') && !/45–68/.test(ask), 'tiêu đề dài và cụ thể hơn');
});

test('Muse viết 10 tiêu đề hút nhấp: lời nhắc nêu đúng nội dung video và 10 góc, bộ đọc nhận nghĩa tiếng Việt + tiêu đề hút nhất / chính xác nhất, thiếu thì hỏi lại', async () => {
  const sc = { lang: 'en', title: 'The Mongol Empire', subtitle: 'How horse archers built it.', country: 'Mongolia', eras: [{ year: 1206, title: 'Temujin unites the tribes', caption: 'Genghis Khan' }, { year: 1279, title: 'Yuan dynasty' }] };
  const ask = Plan.buildTitlesInstruction(sc, { marker: 'ab12' });
  for (const part of ['ĐÚNG 10 tiêu đề', 'Temujin unites the tribes', 'Genghis Khan', '55–95 ký tự', 'KHÔNG viết HOA toàn bộ', 'TIẾNG ANH', 'NHÂN VẬT chính', '"best"', '"safe"', 'MSDONEab12', 'MSENDab12']) assert.ok(ask.includes(part), 'lời nhắc thiếu: ' + part);
  const reply = n => '```json\n' + JSON.stringify({ titles: Array.from({ length: n }, (_, i) => ({ t: `How the Mongols Went From Nothing to the World's Largest Land Empire ${i}`, vi: `Người Mông Cổ ${i}`, why: 'gọn' })), best: 3, safe: 99, reason: 'Chọn số 3.' }) + '\n```\nMSDONEab12';
  const out = Plan.parseTitles(reply(10));
  assert.equal(out.titles.length, 10);
  assert.equal(out.best, 3);
  assert.equal(out.safe, 0, 'số «safe» sai thì bỏ');
  assert.equal(out.titles[0].vi, 'Người Mông Cổ 0');
  assert.throws(() => Plan.parseTitles(reply(3)), e => e.fixable && /10 tiêu đề/.test(e.fix), 'ít hơn 5 tiêu đề thì bắt hỏi lại');
  // Qua writer: lượt đầu thiếu, lượt hai đủ → trả về 10 tiêu đề, lời nhắc lượt hai mang chỗ sửa.
  const asked = [];
  const w = createMapWriter({ ask: async (muse, instruction) => { asked.push(instruction); return asked.length === 1 ? reply(2) : reply(10); }, geo, delay: async () => {} });
  const got = await w.titles({ script: sc });
  assert.equal(got.titles.length, 10);
  assert.equal(asked.length, 2);
  assert.match(asked[1], /SỬA LỖI/);
  assert.equal(w.status().busy, false);
});

test('tách nền chân dung: chỉ bỏ nền đen nối liền mép ảnh, giữ phần tối nằm trong nhân vật, ảnh có nền sáng thì không đụng', () => {
  const { cutBackground } = require('../src/maphist-draw.js');
  const N = 240, mk = bg => {
    const d = new Uint8ClampedArray(N * N * 4);
    for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) {
      const i = (y * N + x) * 4, r = Math.hypot(x - 120, y - 120);
      let v = bg(x, y);
      if (r < 80) v = 190;                       // nhân vật sáng
      if (Math.hypot(x - 120, y - 110) < 22) v = 6; // chỗ tối nằm trong nhân vật (tóc / hốc mắt)
      d[i] = d[i + 1] = d[i + 2] = v; d[i + 3] = 255;
    }
    return d;
  };
  const at = (d, x, y) => d[(y * N + x) * 4 + 3];
  // nền đen có quầng sáng nhẹ (đến ~30) như ảnh AI thật
  const d = mk((x, y) => 8 + Math.round(22 * Math.hypot(x - 120, y - 120) / 170));
  assert.equal(cutBackground(d, N, N), true);
  assert.equal(at(d, 3, 3), 0, 'góc nền phải trong suốt');
  assert.equal(at(d, 12, 120), 0, 'nền sát nhân vật cũng trong suốt');
  assert.equal(at(d, 120, 160), 255, 'thân nhân vật đục');
  assert.equal(at(d, 120, 110), 255, 'chỗ tối nằm trong nhân vật vẫn đục (không bị lủng)');
  assert.ok(at(d, 120, 41) > 120, 'mép nhân vật không bị ăn mất');
  // đếm điểm nền còn sót quanh nhân vật: không được có quầng đục
  let halo = 0; for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) if (Math.hypot(x - 120, y - 120) > 84 && at(d, x, y) > 8) halo++;
  assert.equal(halo, 0, 'không còn quầng nền đục quanh nhân vật');
  // quầng sáng mạnh sau đầu (nền gần nhân vật tới ~60, xa thì đen): vẫn tách sạch, chỗ tối trong nhân vật vẫn đục
  const vig = mk((x, y) => Math.round(6 + 54 * Math.max(0, 1 - (Math.hypot(x - 120, y - 120) - 80) / 60)));
  assert.equal(cutBackground(vig, N, N), true);
  assert.equal(at(vig, 120, 36), 0, 'quầng sáng nền sát nhân vật cũng phải trong suốt');
  assert.equal(at(vig, 120, 110), 255, 'chỗ tối trong nhân vật vẫn đục');
  assert.equal(at(vig, 120, 160), 255);
  let halo2 = 0; for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) if (Math.hypot(x - 120, y - 120) > 85 && at(vig, x, y) > 8) halo2++;
  assert.equal(halo2, 0, 'không còn quầng nền đục (nền có quầng sáng)');
  const light = mk(() => 200);   // nền sáng: không tách
  assert.equal(cutBackground(light, N, N), false);
  assert.equal(at(light, 3, 3), 255);
});

test('tách nền chân dung: tượng đá có bóng đen mịn nối ra vùng tối ngoài rìa thì hốc tối bên trong KHÔNG bị lủng (bản đồ không lộ qua mặt)', () => {
  const { cutBackground } = require('../src/maphist-draw.js');
  const N = 320, d = new Uint8ClampedArray(N * N * 4);
  const inside = (x, y) => Math.hypot((x - 170) / 85, (y - 140) / 105) < 1 || (y > 230 && x > 60 && x < 300 + (y - 230) * 0.5);   // đầu + vai
  const pockets = [[200, 78, 20], [205, 125, 11], [195, 170, 14]];   // mũ / hốc mắt / cổ áo: tối đen, kín bên trong
  for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) {
    const i = (y * N + x) * 4; let v = 7 + Math.round(8 * Math.hypot(x - 170, y - 140) / 200);
    if (inside(x, y)) {
      v = 14 + Math.round(206 * Math.min(1, Math.max(0, (x - 85) / 170)));   // sáng bên phải, tối MỊN dần sang trái (không có mép rõ với nền)
      for (const [px, py, pr] of pockets) if (Math.hypot(x - px, y - py) < pr) v = 8;
      if (y > 72 && y < 84 && x >= 105 && x <= 200) v = 8;     // kẽ tối hẹp nối từng hốc ra vùng tối bên trái
      if (y > 120 && y < 130 && x >= 105 && x <= 205) v = 8;
      if (y > 165 && y < 175 && x >= 105 && x <= 195) v = 8;
    }
    d[i] = d[i + 1] = d[i + 2] = v; d[i + 3] = 255;
  }
  const at = (x, y) => d[(y * N + x) * 4 + 3];
  assert.equal(cutBackground(d, N, N, {}), true);
  for (const [x, y] of pockets) assert.equal(at(x, y), 255, `hốc tối (${x},${y}) phải giữ đục, không bị lủng`);
  assert.equal(at(3, 3), 0, 'góc nền trong suốt'); assert.equal(at(310, 20), 0);
  assert.equal(at(100, 140), 0, 'vùng tối ngoài rìa (không phân biệt được với nền) vẫn bị bỏ');
  assert.equal(at(240, 140), 255, 'phần sáng của mặt đục'); assert.equal(at(200, 260), 255, 'vai đục');
  // nền xa nhân vật không còn quầng đục
  let halo = 0; for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) if (!inside(x, y) && Math.hypot(x - 170, y - 140) > 130 && y < 225 && at(x, y) > 8) halo++;
  assert.equal(halo, 0, 'không có quầng nền đục');
});

// ---------- khung dọc 9:16 (Shorts, TikTok, Reels) ----------
test('khung dọc 9:16: tùy chọn, dòng thời gian 1080×1920, camera ôm đúng khung hẹp, hashtag #Shorts', () => {
  assert.equal(Plan.options({}).aspect, '16:9', 'mặc định vẫn là khung ngang');
  assert.equal(Plan.options({ aspect: '9:16' }).aspect, '9:16');
  assert.equal(Plan.options({ aspect: '4:3' }).aspect, '16:9', 'giá trị lạ về khung ngang');
  const { script } = Plan.normalizeScript(copy(sample), geo);
  const wide = Plan.compile(script, geo, { durations: script.eras.map(() => 12), fps: 30 });
  const tall = Plan.compile(script, geo, { durations: script.eras.map(() => 12), fps: 30, aspect: '9:16' });
  assert.deepEqual([wide.W, wide.H, wide.aspect], [1920, 1080, '16:9']);
  assert.deepEqual([tall.W, tall.H, tall.aspect], [1080, 1920, '9:16']);
  assert.ok(tall.CY > wide.CY, 'khung dọc đặt điểm neo camera thấp hơn (đồng hồ năm ở trên, thẻ lời đọc ở dưới)');
  assert.equal(tall.total, wide.total, 'cùng kịch bản thì cùng độ dài');
  // Mẫu là vùng rộng: vùng đất lấp đầy bề ngang, nên khung dọc hẹp hơn thì số điểm ảnh trên mỗi độ kinh tuyến phải nhỏ hơn (W / span)
  const px = tall.eras.map((e, i) => [tall.W / e.view.span, wide.W / wide.eras[i].view.span]);
  assert.ok(px.every(([t, w]) => t <= w + 1e-6), 'khung dọc không được phóng to hơn khung ngang: ' + JSON.stringify(px));
  assert.ok(px.some(([t, w]) => t < w * .95), 'ít nhất một giai đoạn phải thu nhỏ rõ rệt cho vừa khung hẹp');
  const packTall = Plan.publishPack(script, tall), packWide = Plan.publishPack(script, wide);
  assert.equal(packTall.hashtags[0], '#Shorts');
  assert.ok(!packWide.hashtags.includes('#Shorts'));
});

for (const mode of ['recover', 'persistent', 'disk']) {
  test(`lỗi tiến trình libx264: ${mode}, không chồng cửa sổ hoặc xuất MP4 thiếu`, { skip: (!ffmpegOk || process.platform === 'win32') && 'cần FFmpeg + trình bao POSIX' }, async () => {
    const dir = tmp();
    try {
      const ff = path.join(dir, 'ffmpeg');
      fs.writeFileSync(ff, `#!/bin/sh
if [ "$1" != "-version" ]; then
  case " $* " in
    *" -c:v libx264 "*)
      case " $* " in
        *" -tune zerolatency "*) echo fallback >> "${dir}/attempts"; ${mode === 'recover' ? 'exec ffmpeg "$@"' : 'true'} ;;
        *) echo regular >> "${dir}/attempts" ;;
      esac
      dd bs=4096 count=4 of=/dev/null status=none
      >&2 echo '${mode === 'disk' ? 'No space left on device' : '[enc:libx264] Error submitting video frame to the encoder: Generic error in an external library'}'
      exit 1 ;;
  esac
fi
exec ffmpeg "$@"
`, { mode: 0o755 });
      fs.writeFileSync(path.join(dir,'ffprobe'), '#!/bin/sh\nexec ffprobe "$@"\n', { mode: 0o755 });
      const voice = fakeVoice();
      const frame = spawnSync('ffmpeg', ['-v','error','-f','lavfi','-i','color=c=blue:s=1920x1080','-frames:v','1','-c:v','mjpeg','-threads:v','1','-f','image2','pipe:1']).stdout;
      assert.ok(frame.length > 4000);
      const workersSeen = [];
      let active = 0, total = 0;
      const service = createMapService({ getSettings: () => ({ ffmpeg: ff }), voice, renderFrames: async ({ timeline, fps, signal, workers, onFrame }) => {
        assert.equal(++active, 1);
        workersSeen.push(workers);
        total = Math.ceil(timeline.total * fps);
        try { for (let i = 0; i < total && !signal.aborted; i++) { if ((await onFrame(frame)).stop) break; } }
        finally { active--; }
      } });
      const result = service.make({ dir, name: 'Report', config: { voice: 'en-US-GuyNeural', workers: 8 }, script: oneEra() });
      if (mode === 'recover') {
        const { output } = await result;
        const info = JSON.parse(spawnSync('ffprobe', ['-v','error','-select_streams','v:0','-show_entries','stream=codec_name,width,height,nb_frames,r_frame_rate','-of','json',output]).stdout).streams[0];
        assert.deepEqual(info, {codec_name:'h264', width:1920, height:1080, r_frame_rate:'30/1', nb_frames:String(total)});
        assert.equal(probe(output).streams.length, 2);
      } else {
        await assert.rejects(result, /Không xuất được H\.264/);
        assert.equal(fs.existsSync(path.join(dir, 'Report.mp4')), false);
      }
      assert.equal(voice.calls.length, 1);
      assert.deepEqual(workersSeen, mode === 'disk' ? [8] : [8,1]);
      assert.equal(active, 0);
      assert.equal(fs.readFileSync(path.join(dir, 'attempts'), 'utf8'), mode === 'disk' ? 'regular\n' : 'regular\nfallback\n');
      assert.match(fs.readFileSync(path.join(dir,'loi-ma-hoa-ban-do.txt'),'utf8'), mode === 'disk' ? /No space/ : /Error submitting/);
    } finally { fs.rmSync(dir, { recursive: true, force: true }); }
  });
}

test('map artwork reuses only identical visual directions, not an old era image with the same title', () => {
  const { artFingerprint, matchingArtFile } = require('../src/maphist-service.cjs');
  const pointed = { title: 'A port', year: 1200, place: 'Example bay', scene: 'A market opens.' };
  const key = (p, aspect = '16:9') => artFingerprint(Plan.photoPrompt(p, { aspect }));
  const entry = { file: 'anh-that-original.png', fingerprint: key(pointed) };
  assert.equal(matchingArtFile(entry, key({ ...pointed })), entry.file);
  assert.equal(matchingArtFile(entry, key({ ...pointed, year: 1260 })), '');
  assert.equal(matchingArtFile(entry, key({ ...pointed, scene: 'A tidal flood reaches the harbor.' })), '');
  assert.equal(matchingArtFile(entry, key(pointed, '9:16')), '');
  assert.equal(matchingArtFile({ file: entry.file, title: pointed.title }, key(pointed)), '', 'không có bằng chứng ảnh cũ đúng với cảnh hiện tại');
  const chibi = { realm: 'Court', year: 1200, who: 'First sovereign' };
  assert.notEqual(artFingerprint(Plan.chibiPrompt(chibi)), artFingerprint(Plan.chibiPrompt({ ...chibi, who: 'Second sovereign' })));
});
