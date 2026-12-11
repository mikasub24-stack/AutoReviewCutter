// Mức GPU hiện ngay trong app: đọc bộ đếm Windows, tách phần Blender / ứng dụng khác, không chạy chồng, không làm hỏng việc vẽ.
const test = require('node:test');
const assert = require('node:assert/strict');
const G = require('../src/gpu-meter.cjs');

const L = 'luid_0x00000000_0x0000AB12';
// Blender (pid 4000) dùng 3D 15%; AutoStudio (pid 5000) dùng 3D 62% và mã hóa video 80% trên cùng engine.
const SAMPLE = [
  `E|pid_4000_${L}_phys_0_eng_0_engtype_3D|15`, `E|pid_5000_${L}_phys_0_eng_0_engtype_3D|62`, `E|pid_6000_${L}_phys_0_eng_0_engtype_3D|0`,
  `E|pid_5000_${L}_phys_0_eng_5_engtype_VideoEncode|80`, `E|pid_4000_${L}_phys_0_eng_2_engtype_Copy|4`,
  `M|${L}_phys_0|5368709120`, 'rác không phải dòng đo'
].join('\r\n');

test('parse đọc từng engine và bộ nhớ, bỏ qua dòng lạ', () => {
  const p = G.parse(SAMPLE);
  assert.equal(p.engines.length, 5);
  assert.deepEqual(p.engines[0], { pid: 4000, luid: '0x00000000_0x0000AB12', eng: 0, type: '3D', pct: 15 });
  assert.equal(p.mem[0].bytes, 5368709120);
  assert.deepEqual(G.parse(''), { engines: [], mem: [] });
});

test('summarize: tổng 3D, phần Blender, phần ứng dụng khác, mã hóa video và VRAM', () => {
  const s = G.summarize(G.parse(SAMPLE), [4000]);
  assert.equal(s.total3d, 77); assert.equal(s.blender3d, 15); assert.equal(s.other3d, 62);
  assert.equal(s.otherTop.pid, 5000); assert.equal(s.encode, 80); assert.equal(s.encodeTop.pid, 5000);
  assert.equal(s.vramGb, 5); assert.ok(s.seen);
  const idle = G.summarize(G.parse(`E|pid_4000_${L}_phys_0_eng_0_engtype_3D|0`), [4000]);
  assert.equal(idle.total3d, 0); assert.equal(idle.other3d, 0);
  const over = G.summarize(G.parse(`E|pid_1_${L}_phys_0_eng_0_engtype_3D|70\nE|pid_2_${L}_phys_0_eng_0_engtype_3D|70`), []);
  assert.equal(over.total3d, 100, 'không vượt 100%');
});

test('format: nêu rõ ai đang chiếm GPU; máy không có bộ đếm thì không hiện gì', () => {
  const s = G.summarize(G.parse(SAMPLE), [4000]);
  const text = G.format(s, pid => (pid === 5000 ? 'Auto Studio' : ''));
  assert.equal(text, 'GPU 3D 77%: Blender 15%, ứng dụng khác 62% (Auto Studio) · mã hóa video 80% (Auto Studio) · VRAM 5 GB');
  assert.equal(G.format(G.summarize(G.parse(`E|pid_4000_${L}_phys_0_eng_0_engtype_3D|90`), [4000])), 'GPU 3D 90%: Blender 90%');
  assert.equal(G.format(G.summarize(G.parse(''), [])), '');
  assert.equal(G.format(null), '');
});

test('start: lấy mẫu định kỳ, tra tên tiến trình đang chiếm, dừng được, không chạy ở hệ điều hành khác Windows', async () => {
  const calls = [];
  const exec = (file, args, opts, cb) => {
    calls.push(file);
    if (file === 'tasklist') return cb(null, '"Auto Studio.exe","5000","Console","1","300,000 K"\r\n');
    cb(null, SAMPLE);
  };
  const got = [];
  const m = G.start({ pids: () => [4000], onSample: t => got.push(t), intervalMs: 20, firstMs: 5, exec, platform: 'win32' });
  await new Promise(r => setTimeout(r, 120));
  m.stop();
  const n = got.length;
  assert.ok(n >= 2, 'nhiều mẫu: ' + n);
  assert.match(got[0], /Blender 15%, ứng dụng khác 62% \(Auto Studio\)/);
  assert.equal(calls.filter(c => c === 'tasklist').length, 1, 'tên tiến trình chỉ tra một lần');
  await new Promise(r => setTimeout(r, 80));
  assert.equal(got.length, n, 'sau stop không còn mẫu');
  const none = []; const calls2 = [];
  G.start({ onSample: t => none.push(t), firstMs: 1, exec: (...a) => calls2.push(a), platform: 'linux' });
  await new Promise(r => setTimeout(r, 40));
  assert.equal(none.length + calls2.length, 0);
});

test('lỗi đọc bộ đếm: bỏ cuộc sau 3 lần, không ném lỗi', async () => {
  let n = 0;
  const m = G.start({ onSample: () => assert.fail('không có mẫu'), intervalMs: 5, firstMs: 1, exec: (f, a, o, cb) => { n++; cb(new Error('không có lớp WMI')); }, platform: 'win32' });
  await new Promise(r => setTimeout(r, 120));
  m.stop();
  assert.equal(n, 3);
});

test('trên Windows thật: lấy mẫu một lần không treo và không ném lỗi (máy không có GPU / bộ đếm thì trả null)', { skip: process.platform !== 'win32' && 'chỉ chạy trên Windows' }, async () => {
  const r = await G.sample();
  assert.ok(r === null || Array.isArray(r.engines));
});
