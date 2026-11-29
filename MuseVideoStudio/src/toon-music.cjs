// Chế độ «Hoạt hình hài vui»: nhạc nền VUI NHỘN, MIỄN BẢN QUYỀN, TỰ TỔNG HỢP bằng mã (không dùng bài hát hay file nhạc nào).
//   Hai bản (C trưởng và F trưởng), mỗi bản 32 ô nhịp 112 nhịp/phút, ghép thành một bản dài ~2 phút 17 giây lặp liền mạch: marimba nảy, bass gảy, mõ gỗ, lắc xúc xắc, trống nhẹ, nhịp lắc (swing).
//   Nốt giai điệu chọn ngẫu nhiên có gieo cố định từ các nốt hợp âm nên luôn êm tai; cùng bản nhạc cho mọi lần dựng.
const fs = require('node:fs/promises');
const path = require('node:path');

const RATE = 32000;
const TAU = Math.PI * 2;
const hz = midi => 440 * Math.pow(2, (midi - 69) / 12);
const STYLES = {
  fun: { bpm: 112, seed: 5, bars: 'C G Am F C G F G  F C G Am F G C C  C G Am F C G F G  Dm G C Am Dm G C G' },
  jaunty: { bpm: 112, seed: 9, bars: 'F C Dm Bb F C Bb C  Bb F C Dm Bb C F F  F C Dm Bb F C Bb C  Gm C F Dm Gm C F C' }
};
const NAMES = { C: 0, D: 2, E: 4, F: 5, G: 7, A: 9, B: 11 };
function chordOf(name) {
  const m = /^([A-G])(b|#)?(m)?$/.exec(name);
  if (!m) throw Error('Hợp âm không đọc được: ' + name);
  const pc = (NAMES[m[1]] + (m[2] === 'b' ? -1 : m[2] === '#' ? 1 : 0) + 12) % 12, minor = Boolean(m[3]);
  const root = 60 + pc, third = root + (minor ? 3 : 4), fifth = root + 7;
  return { bass: 36 + pc, tones: [root, third, fifth], pool: [root + 12, third + 12, fifth + 12, root + 14, root + 21 - (minor ? 1 : 0), root + 24] };
}

function renderStyle(kind, rate = RATE) {
  const style = STYLES[kind];
  if (!style) throw Error('Phong cách nhạc nền không có: ' + kind);
  const beat = 60 / style.bpm, bars = style.bars.split(/\s+/), total = bars.length * 4 * beat;
  const n = Math.round(total * rate), L = new Float32Array(n), R = new Float32Array(n);
  let seed = style.seed * 7919;
  const rnd = () => (seed = (seed * 1664525 + 1013904223) >>> 0) / 4294967296;
  const exp = Math.exp, sin = Math.sin;
  const note = (t0, dur, gain, pan, fn) => {
    const i0 = Math.round(t0 * rate), len = Math.round(dur * rate), a = (pan + 1) * Math.PI / 4, gl = gain * Math.cos(a) * 1.414, gr = gain * Math.sin(a) * 1.414;
    for (let k = 0; k < len; k++) { const s = fn(k / rate), i = (i0 + k) % n; L[i] += s * gl; R[i] += s * gr; }
  };
  const marimba = (t0, midi, gain, pan) => { const f = hz(midi); note(t0, .5, gain, pan, t => Math.min(1, t / .002) * exp(-t * 9) * (sin(TAU * f * t) + .5 * sin(TAU * 4 * f * t) * exp(-t * 25) + .15 * sin(TAU * 10 * f * t) * exp(-t * 60))); };
  const pizz = (t0, midi, dur, gain) => { const f = hz(midi); note(t0, dur, gain, 0, t => Math.min(1, t / .004) * exp(-t * 7) * (sin(TAU * f * t) + .4 * sin(TAU * 2 * f * t))); };
  const block = (t0, gain, pan) => note(t0, .09, gain, pan, t => Math.min(1, t / .001) * exp(-t * 55) * sin(TAU * (880 + 300 * exp(-t * 80)) * t));
  const kick = (t0, gain) => note(t0, .25, gain, 0, t => sin(TAU * (50 + 80 * exp(-t * 24)) * t) * exp(-t * 14));
  let lp = 0;
  const shaker = (t0, gain, pan) => note(t0, .05, gain, pan, t => { const x = rnd() * 2 - 1; lp += .5 * (x - lp); return (x - lp) * exp(-t * 90) * Math.min(1, t / .001); });
  const swing = beat / 2 * 1.2;
  // Nhịp điệu giai điệu: 8 ô nửa phách mỗi ô nhịp, 1 = có nốt.
  const RHYTHMS = [[1, 0, 1, 1, 0, 1, 1, 0], [1, 1, 0, 1, 1, 0, 1, 0], [1, 0, 0, 1, 1, 0, 1, 1], [1, 1, 1, 0, 1, 0, 1, 0], [0, 1, 1, 0, 1, 1, 0, 1]];
  bars.forEach((name, b) => {
    const chord = chordOf(name), t0 = b * 4 * beat, at = k => t0 + Math.floor(k / 2) * beat + (k % 2 ? swing : 0);
    pizz(t0, chord.bass, 1.7 * beat, .22); pizz(t0 + 2 * beat, chord.bass + (rnd() < .5 ? 7 : 0), 1.7 * beat, .18);
    if (rnd() < .6) pizz(t0 + 3 * beat + swing, chord.bass + 12, .6 * beat, .1);
    kick(t0, .2); kick(t0 + 2 * beat, .15);
    block(t0 + beat, .09, -.3); block(t0 + 3 * beat, .09, .3);
    for (let k = 0; k < 8; k++) shaker(at(k), k % 2 ? .035 : .05, k % 2 ? .35 : -.35);
    const rhythm = RHYTHMS[Math.floor(rnd() * RHYTHMS.length)];
    let last = chord.pool[Math.floor(rnd() * 3)];
    rhythm.forEach((on, k) => {
      if (!on) return;
      const next = chord.pool[Math.floor(rnd() * chord.pool.length)];
      last = Math.abs(next - last) > 9 ? last : next;
      marimba(at(k), last, .13, ((k % 4) - 1.5) * .3);
    });
    chord.tones.forEach((m, i) => { if (rnd() < .7) marimba(t0 + (i === 0 ? 0 : 2 * beat) + (i === 2 ? beat * .5 : 0), m - 12, .04, (i - 1) * .3); });
  });
  return { L, R, seconds: total };
}

// Hai bản nối nhau, chỉnh về cùng mức nghe, rồi ghi WAV 16-bit.
function render() {
  const parts = Object.keys(STYLES).map(k => renderStyle(k));
  const n = parts.reduce((x, p) => x + p.L.length, 0), L = new Float32Array(n), R = new Float32Array(n);
  let at = 0;
  for (const p of parts) { L.set(p.L, at); R.set(p.R, at); at += p.L.length; }
  let sum = 0;
  for (let i = 0; i < n; i++) sum += L[i] * L[i] + R[i] * R[i];
  const rms = Math.sqrt(sum / (2 * n)) || 1, scale = .13 / rms;
  const wav = Buffer.alloc(44 + n * 4);
  wav.write('RIFF', 0); wav.writeUInt32LE(36 + n * 4, 4); wav.write('WAVEfmt ', 8); wav.writeUInt32LE(16, 16); wav.writeUInt16LE(1, 20); wav.writeUInt16LE(2, 22);
  wav.writeUInt32LE(RATE, 24); wav.writeUInt32LE(RATE * 4, 28); wav.writeUInt16LE(4, 32); wav.writeUInt16LE(16, 34); wav.write('data', 36); wav.writeUInt32LE(n * 4, 40);
  for (let i = 0; i < n; i++) {
    wav.writeInt16LE(Math.round(Math.tanh(L[i] * scale * .9) / .9 * 32767 * .9), 44 + i * 4);
    wav.writeInt16LE(Math.round(Math.tanh(R[i] * scale * .9) / .9 * 32767 * .9), 46 + i * 4);
  }
  return { wav, seconds: n / RATE };
}

// Ghi bản nhạc vào thư mục của phim (một lần; lần sau dùng lại). Trả về đường dẫn file WAV.
async function ensureTrack(dir) {
  const file = path.join(dir, 'nhac-nen-vui-nhon-tu-dong.wav');
  const have = await fs.stat(file).then(s => s.isFile() && s.size > 1e6, () => false);
  if (!have) {
    await fs.mkdir(dir, { recursive: true });
    const temp = file + '.tmp';
    await fs.writeFile(temp, render().wav);
    await fs.rename(temp, file);
  }
  return file;
}

module.exports = { RATE, STYLES, chordOf, render, ensureTrack };
