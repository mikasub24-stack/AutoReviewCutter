// «Truyện đời thường»: dừng giữa chừng rồi dựng lại thì tiếp tục, không vẽ lại từ đầu.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const { resumeKey, openResume, concatList, segmentArgs, openSegment, segName } = require('../src/life-resume.cjs');

const ffmpegOk = spawnSync('ffmpeg', ['-version']).status === 0 && spawnSync('ffprobe', ['-version']).status === 0;
const tmp = () => { const d = fs.mkdtempSync(path.join(os.tmpdir(), 'life-resume-')); process.on('exit', () => fs.rmSync(d, { recursive: true, force: true })); return d; };
const Q = { id: 'balanced', w: 1280, h: 720, fps: 15, samples: 12, engine: '' };
const TL = { era: 'ww2', total: 9, scenes: [{ t0: 0, t1: 3, place: 'trench' }, { t0: 3, t1: 6, place: 'ruins' }], sub: { font: 'a', size: 5, burn: true } };

test('khóa tiếp tục: giống nhau khi mọi thứ giống nhau, đổi khi khung hình sẽ khác', () => {
  const k = resumeKey({ timeline: TL, quality: Q, app: '1.0' });
  assert.equal(resumeKey({ timeline: JSON.parse(JSON.stringify(TL)), quality: { ...Q }, app: '1.0' }), k);
  assert.notEqual(resumeKey({ timeline: { ...TL, scenes: [TL.scenes[0], { ...TL.scenes[1], place: 'jungle' }] }, quality: Q, app: '1.0' }), k, 'đổi một cảnh');
  assert.notEqual(resumeKey({ timeline: { ...TL, total: 10 }, quality: Q, app: '1.0' }), k, 'đổi độ dài (lời đọc khác)');
  for (const q of [{ ...Q, id: 'fast' }, { ...Q, w: 1920 }, { ...Q, fps: 30 }, { ...Q, samples: 48 }, { ...Q, engine: 'CYCLES' }, { ...Q, fastHaze: true }]) assert.notEqual(resumeKey({ timeline: TL, quality: q, app: '1.0' }), k, JSON.stringify(q));
  assert.notEqual(resumeKey({ timeline: TL, quality: Q, app: '1.1' }), k, 'đổi phiên bản ứng dụng');
});

test('phụ đề in sau bằng ffmpeg (burn): đổi font / cỡ không bắt vẽ lại; phụ đề vẽ trong Blender thì có', () => {
  const burn = s => resumeKey({ timeline: { ...TL, sub: { ...s, burn: true } }, quality: Q });
  assert.equal(burn({ font: 'a', size: 5 }), burn({ font: 'b', size: 9, pos: 20 }));
  const inside = s => resumeKey({ timeline: { ...TL, sub: s }, quality: Q });
  assert.notEqual(inside({ font: 'a', size: 5 }), inside({ font: 'b', size: 5 }));
});

const RANGES = [{ i: 0, start: 1, end: 10 }, { i: 1, start: 11, end: 20 }, { i: 3, start: 21, end: 30 }];
const fakeSeg = async (st, i, bytes = 'x'.repeat(100 + i)) => { fs.writeFileSync(st.partPath(i), bytes); await st.record(i, RANGES.find(r => r.i === i).end - RANGES.find(r => r.i === i).start + 1); };

test('openResume: bảng ghi nhớ cảnh đã xong; khóa khác hoặc đoạn hỏng thì bỏ', async () => {
  const dir = path.join(tmp(), '.tiep-tuc');
  let st = await openResume(dir, 'K1', RANGES);
  assert.equal(st.done.size, 0); assert.equal(st.frames, 0);
  await fakeSeg(st, 0); await fakeSeg(st, 3);
  assert.deepEqual([...st.done.keys()].sort(), [0, 3]); assert.equal(st.frames, 20);
  assert.ok(fs.existsSync(path.join(dir, segName(0)))); assert.ok(!fs.existsSync(st.partPath(0)), '.part đã đổi tên');

  st = await openResume(dir, 'K1', RANGES);                               // dừng rồi vào lại: nhớ lại
  assert.deepEqual([...st.done.keys()].sort(), [0, 3]); assert.equal(st.frames, 20);

  fs.writeFileSync(path.join(dir, 'seg-0001.mp4.part'), 'dở dang');       // đoạn dở dang bị dọn
  fs.writeFileSync(path.join(dir, 'seg-0007.mp4'), 'lạ');                  // đoạn không có trong bảng ghi bị dọn
  fs.appendFileSync(path.join(dir, segName(3)), 'cụt hoặc hỏng');          // cỡ không khớp: bỏ, vẽ lại cảnh này
  st = await openResume(dir, 'K1', RANGES);
  assert.deepEqual([...st.done.keys()], [0]); assert.equal(st.frames, 10);
  assert.deepEqual(fs.readdirSync(dir).sort(), ['manifest.json', segName(0)]);

  st = await openResume(dir, 'K1', [{ i: 0, start: 1, end: 12 }, ...RANGES.slice(1)]);   // cảnh 0 dài khác trước: bỏ
  assert.equal(st.done.size, 0);

  await fakeSeg(await openResume(dir, 'K1', RANGES), 1);
  st = await openResume(dir, 'K2', RANGES);                               // khóa khác: xóa sạch
  assert.equal(st.done.size, 0); assert.deepEqual(fs.readdirSync(dir), ['manifest.json']);
  await st.finish(); assert.ok(!fs.existsSync(dir));
});

test('openResume: bảng ghi hỏng thì bắt đầu lại, không ném lỗi', async () => {
  const dir = path.join(tmp(), '.tiep-tuc');
  fs.mkdirSync(dir, { recursive: true }); fs.writeFileSync(path.join(dir, 'manifest.json'), '{không phải json');
  const st = await openResume(dir, 'K', RANGES);
  assert.equal(st.done.size, 0);
});

test('danh sách ghép: đường dẫn có dấu nháy và gạch chéo ngược vẫn đúng cú pháp concat', () => {
  assert.equal(concatList(['C:\\Users\\a b\\x.mp4', "/tmp/it's/y.mp4"]), "file 'C:/Users/a b/x.mp4'\nfile '/tmp/it'\\''s/y.mp4'\n");
});

test('đoạn cảnh: mã hóa đúng số khung, ghép các đoạn ra đúng tổng số khung', { skip: !ffmpegOk && 'cần ffmpeg + ffprobe' }, async () => {
  const dir = tmp();
  const jpg = path.join(dir, 'f.jpg');
  assert.equal(spawnSync('ffmpeg', ['-v', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc2=s=320x180:d=0.04:r=25', '-frames:v', '1', jpg]).status, 0);
  const buf = fs.readFileSync(jpg), counts = [7, 1, 12];
  const files = [];
  for (const [k, n] of counts.entries()) {
    const out = path.join(dir, `seg${k}.mp4`);
    const seg = openSegment('ffmpeg', segmentArgs({ fps: 15, out }));
    for (let f = 0; f < n; f++) await seg.write(buf);
    await seg.end();
    const probe = JSON.parse(spawnSync('ffprobe', ['-v', 'error', '-count_frames', '-select_streams', 'v:0', '-show_entries', 'stream=nb_read_frames,r_frame_rate', '-of', 'json', out]).stdout).streams[0];
    assert.equal(Number(probe.nb_read_frames), n); assert.equal(probe.r_frame_rate, '15/1');
    files.push(out);
  }
  const list = path.join(dir, 'list.txt'), all = path.join(dir, 'all.mp4');
  fs.writeFileSync(list, concatList(files));
  assert.equal(spawnSync('ffmpeg', ['-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', list, '-c:v', 'libx264', '-pix_fmt', 'yuv420p', all]).status, 0);
  const total = Number(JSON.parse(spawnSync('ffprobe', ['-v', 'error', '-count_frames', '-select_streams', 'v:0', '-show_entries', 'stream=nb_read_frames', '-of', 'json', all]).stdout).streams[0].nb_read_frames);
  assert.equal(total, counts.reduce((a, b) => a + b, 0), 'ghép không mất / thừa khung ở chỗ nối');
});

test('đoạn cảnh: hủy giữa chừng không ném lỗi; ffmpeg lỗi thì báo rõ', { skip: !ffmpegOk && 'cần ffmpeg + ffprobe' }, async () => {
  const dir = tmp();
  const jpg = path.join(dir, 'f.jpg');
  spawnSync('ffmpeg', ['-v', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc2=s=320x180:d=0.04:r=25', '-frames:v', '1', jpg]);
  const buf = fs.readFileSync(jpg);
  const seg = openSegment('ffmpeg', segmentArgs({ fps: 15, out: path.join(dir, 'a.mp4.part') }));
  await seg.write(buf); await seg.write(buf);
  await seg.cancel();
  const bad = openSegment('ffmpeg', ['-hide_banner', '-loglevel', 'error', '-nostdin', '-y', '-f', 'image2pipe', '-i', 'pipe:0', '-c:v', 'no_such_encoder', path.join(dir, 'b.mp4')]);
  await bad.write(buf).catch(() => {});
  await assert.rejects(bad.end(), /ffmpeg thất bại/);
  const missing = openSegment(path.join(dir, 'khong-co-ffmpeg'), segmentArgs({ fps: 15, out: path.join(dir, 'c.mp4') }));
  await missing.write(buf).catch(() => {});
  await assert.rejects(missing.end(), /Không mở được ffmpeg/);
});

test('lính nền nướng sẵn được lưu ra đĩa và dùng lại: đường đi từ dịch vụ → Blender → life-battle.py; khóa không phụ thuộc từng cảnh', () => {
  const rd = f => fs.readFileSync(path.join(__dirname, '..', 'src', f), 'utf8');
  assert.match(rd('life-service.cjs'), /cacheDir: path\.join\(dir, '\.linh-nen'\)/);
  assert.match(rd('life-blender.cjs'), /T\.crowdCache=cacheDir/);
  const py = rd('life-battle.py');
  for (const k of ['def _crowd_save', 'def _crowd_load', 'def _crowd_stamp', "T.get('crowdCache')", 'bpy.data.libraries.write', 'MUSE_CROWD_VERIFY']) assert.ok(py.includes(k), k);
  const skip = py.match(/skip = \{([^}]*)\}/)[1];
  for (const k of ['scenes', 'only', 'W', 'H', 'fps', 'samples', 'engine', 'crowdCache']) assert.ok(skip.includes(`'${k}'`), `khóa lính nền không được phụ thuộc ${k}`);
});
