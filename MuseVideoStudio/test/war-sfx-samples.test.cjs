// Tiếng động chiến tranh bằng bản thu thật: đặt đúng giờ, nối tiếng máy liền mạch, loại chưa có bản thu thì im (không tổng hợp).
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const S = require('../src/war-sfx-samples.cjs');

function wav(file, rate, secs, fn) {
  const n = Math.round(rate * secs), b = Buffer.alloc(44 + n * 2);
  b.write('RIFF', 0); b.writeUInt32LE(36 + n * 2, 4); b.write('WAVEfmt ', 8); b.writeUInt32LE(16, 16); b.writeUInt16LE(1, 20); b.writeUInt16LE(1, 22);
  b.writeUInt32LE(rate, 24); b.writeUInt32LE(rate * 2, 28); b.writeUInt16LE(2, 32); b.writeUInt16LE(16, 34); b.write('data', 36); b.writeUInt32LE(n * 2, 40);
  for (let i = 0; i < n; i++) b.writeInt16LE(Math.round(fn(i / rate) * 30000), 44 + i * 2);
  fs.mkdirSync(path.dirname(file), { recursive: true }); fs.writeFileSync(file, b);
}
function bank() {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'sfx-'));
  wav(path.join(dir, 'rifle', 'a.wav'), 22050, .4, t => Math.exp(-t * 20) * Math.sin(t * 9000));
  wav(path.join(dir, 'rifle', 'b.wav'), 22050, .4, t => Math.exp(-t * 25) * Math.sin(t * 7000));
  wav(path.join(dir, 'engine', 'a.wav'), 22050, 2, t => .5 * Math.sin(t * 2 * Math.PI * 40));
  return dir;
}
const rms = (b, rate, t0, t1) => { let s = 0, c = 0; for (let i = Math.floor(t0 * rate); i < Math.floor(t1 * rate); i++, c++) { const v = b.readInt16LE(44 + i * 4) / 32768; s += v * v; } return Math.sqrt(s / Math.max(1, c)); };

test('đọc được WAV 16-bit mono', () => {
  const dir = bank(), w = S.parseWav(fs.readFileSync(path.join(dir, 'rifle', 'a.wav')));
  assert.equal(w.rate, 22050); assert.ok(Math.abs(w.dur - .4) < .01);
});

test('súng nổ đúng giờ sự kiện, ngoài giờ thì im; loại chưa có bản thu (pháo hú) thì không tự tạo tiếng', () => {
  const dir = bank(), rate = 16000;
  const out = S.render([{ t: 1, kind: 'rifle', gain: 1 }, { t: 3, kind: 'thunder', gain: 1 }], 5, { rate, dir });
  assert.equal(out.toString('latin1', 0, 4), 'RIFF');
  assert.equal((out.length - 44) / 4, 5 * rate);
  assert.ok(rms(out, rate, 1, 1.15) > .05, 'có tiếng súng ở giây 1');
  assert.ok(rms(out, rate, 0, .95) < 1e-4, 'trước giây 1 im');
  assert.ok(rms(out, rate, 2.9, 4.9) < 1e-4, 'không có bản thu sấm thì im');
});

test('tiếng máy xe tăng gửi từng giây được nối thành một vệt liền', () => {
  const dir = bank(), rate = 16000, ev = [];
  for (let t = 0; t < 6; t++) ev.push({ t, kind: 'engine', seconds: 1.25, gain: 1, pan: .1 });
  assert.equal(S.spans(ev).length, 1);
  const out = S.render(ev, 8, { rate, dir });
  for (let t = .5; t < 5.8; t += .25) assert.ok(rms(out, rate, t, t + .2) > .05, `liền mạch ở ${t}s`);
  assert.ok(rms(out, rate, 7.5, 8) < 1e-4);
});

test('không có thư mục bản thu thì trả về null', () => {
  assert.equal(S.render([{ t: 0, kind: 'rifle' }], 2, { dir: path.join(os.tmpdir(), 'khong-co-sfx-' + Date.now()) }), null);
});

test('súng chọn đúng bộ tiếng theo loại súng, nước và khoảng cách', () => {
  assert.deepEqual(S.candidates({ kind: 'rifle', gun: 'smg_stick', nat: 'su', gain: 1 }).slice(0, 2), ['smg-su', 'smg']);
  assert.equal(S.candidates({ kind: 'rifle', gun: 'bolt', nat: 'jp', gain: .1 })[0], 'rifle-jp-far');
  assert.deepEqual(S.candidates({ kind: 'rifle', gun: 'panzerschreck' }), ['rocket']);
  assert.equal(S.candidates({ kind: 'warbed', rain: true })[0], 'warbed-rain');
});

test('bộ tiếng đóng gói kèm Muse: có súng, nổ, bước chạy, xe, đủ nguồn và giấy phép CC0', () => {
  const bank = S.loadBank();
  for (const k of ['rifle', 'smg', 'mg', 'cannon', 'boom', 'steps', 'engine', 'truck', 'plane', 'warbed-rain', 'thunder']) assert.ok(bank[k] && bank[k].length, k);
  const list = JSON.parse(fs.readFileSync(path.join(S.DEFAULT_DIR, 'NGUON-VA-GIAY-PHEP.json'), 'utf8'));
  assert.ok(list.length > 50 && list.every(x => /CC0/.test(x.license) && /^https:\/\//.test(x.page)));
});

test('tiếng tự tổng hợp cho chiến tranh đã bị bỏ khỏi bộ tổng hợp', () => {
  const Sfx = require('../src/maphist-sfx.cjs');
  const wav = Sfx.synth([{ t: 0, kind: 'rifle' }, { t: 0, kind: 'engine', seconds: 1 }, { t: 0, kind: 'steps' }], 1, { rate: 8000 });
  for (let i = 44; i < wav.length; i += 2) assert.equal(wav.readInt16LE(i), 0);
});
