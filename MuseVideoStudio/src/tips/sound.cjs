// Tab «Mẹo vặt»: ghép âm thanh một video = lời đọc + tiếng xưởng mộc (bản thu thật trong assets/sfx/wood) + nhạc nền tự soạn bằng code.
// Ghi thẳng ra WAV 48 kHz stereo theo từng khối 1 giây nên video dài 15 phút cũng tốn rất ít bộ nhớ.
const fs = require('node:fs');
const path = require('node:path');
const { spawn } = require('node:child_process');
const { parseWav, DEFAULT_DIR } = require('../war-sfx-samples.cjs');

const RATE = 48000;
const LOOPED = new Set(['saw', 'sand', 'drill', 'pencil']);
const LEVEL = { ting: 0.55, wrong: 0.7, hammer: 0.55, knock: 0.6, saw: 0.42, drill: 0.3, pencil: 0.55, sand: 0.5 };
const MUSIC_GAIN = 0.16, MUSIC_DUCKED = 0.065;

function floatsOf(data) {
  const out = new Float32Array(data.length >> 1);
  for (let i = 0; i < out.length; i++) out[i] = data.readInt16LE(i * 2) / 32768;
  return out;
}

// { ting: [Float32Array], hammer: [...], ... } từ assets/sfx/wood.
function loadBank(dir = path.join(DEFAULT_DIR, 'wood')) {
  const bank = {};
  let files = [];
  try { files = fs.readdirSync(dir).filter(f => /\.wav$/i.test(f)).sort(); } catch { return bank; }
  for (const f of files) {
    const w = parseWav(fs.readFileSync(path.join(dir, f)));
    if (!w || w.rate !== RATE) continue;
    (bank[f.replace(/(_\d+)?\.wav$/i, '')] ||= []).push(w.L);
  }
  return bank;
}

// Kéo một bản thu ngắn cho đủ `seconds` giây, nối chồng mép để không nghe tiếng ngắt.
function stretch(sample, seconds) {
  const n = Math.max(1, Math.round(seconds * RATE)), out = new Float32Array(n);
  const cross = Math.min(Math.round(0.07 * RATE), sample.length >> 2), step = Math.max(1, sample.length - cross);
  for (let at = 0; at < n; at += step) {
    for (let i = 0; i < sample.length && at + i < n; i++) {
      let g = 1;
      if (at > 0 && i < cross) g = i / cross;
      if (i >= sample.length - cross) g = Math.min(g, (sample.length - i) / cross);
      out[at + i] += sample[i] * g;
    }
  }
  const fade = Math.min(Math.round(0.08 * RATE), n >> 1);
  for (let i = 0; i < fade; i++) { out[i] *= i / fade; out[n - 1 - i] *= i / fade; }
  return out;
}

// Đưa một đoạn lời đọc về cùng độ to (RMS của phần có tiếng ≈ −18 dB), chặn đỉnh.
function levelVoice(samples, target = 0.125) {
  let sum = 0, count = 0, peak = 0;
  for (let i = 0; i < samples.length; i++) { const v = Math.abs(samples[i]); if (v > peak) peak = v; if (v > 0.01) { sum += v * v; count++; } }
  if (!count) return samples;
  const gain = Math.min(target / Math.sqrt(sum / count), 0.97 / Math.max(peak, 1e-6), 8);
  const out = new Float32Array(samples.length);
  for (let i = 0; i < out.length; i++) out[i] = samples[i] * gain;
  return out;
}

// Giải mã file lời đọc (wav / mp3 bất kỳ) thành mono 48 kHz.
function decode(ffmpeg, file, signal) {
  return new Promise((resolve, reject) => {
    const child = spawn(ffmpeg, ['-v', 'error', '-nostdin', '-i', file, '-ac', '1', '-ar', String(RATE), '-f', 's16le', 'pipe:1'], { windowsHide: true, stdio: ['ignore', 'pipe', 'pipe'], signal });
    const chunks = [];
    let err = '';
    child.stdout.on('data', c => chunks.push(c));
    child.stderr.on('data', c => { err = (err + c).slice(-600); });
    child.on('error', reject);
    child.on('close', code => code === 0 ? resolve(floatsOf(Buffer.concat(chunks))) : reject(Error('Không đọc được file giọng ' + path.basename(file) + ': ' + err)));
  });
}

// ---------- nhạc nền: đoạn gảy dây mộc mạc tự soạn (Karplus–Strong), lặp lại ----------
function rngOf(seed) { let s = seed >>> 0 || 1; return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296); }
const hz = midi => 440 * Math.pow(2, (midi - 69) / 12);
function pluck(L, R, at, midi, seconds, gain, pan, rnd, bright = 0.5) {
  const period = Math.max(2, Math.round(RATE / hz(midi))), ring = new Float32Array(period);
  let prev = 0;
  for (let i = 0; i < period; i++) { const v = rnd() * 2 - 1; prev += (v - prev) * (0.25 + bright * 0.6); ring[i] = prev; }
  const n = Math.round(seconds * RATE), gl = gain * Math.cos((pan + 1) * Math.PI / 4), gr = gain * Math.sin((pan + 1) * Math.PI / 4);
  const release = Math.round(0.12 * RATE), attack = 96;
  for (let i = 0, k = 0; i < n && at + i < L.length; i++, k = (k + 1) % period) {
    const v = ring[k];
    ring[k] = (v + ring[(k + 1) % period]) * 0.4982;
    let env = 1;
    if (i < attack) env = i / attack;
    if (i > n - release) env *= (n - i) / release;
    L[at + i] += v * env * gl; R[at + i] += v * env * gr;
  }
}
function makeMusic(seed = 7, bpm = 82) {
  const rnd = rngOf(seed), beat = 60 / bpm, bar = beat * 4;
  // Hai đoạn 8 ô nhịp: A rải hợp âm, B thêm giai điệu.
  const A = [[48, [60, 64, 67, 71]], [45, [57, 60, 64, 67]], [41, [57, 60, 65, 69]], [43, [59, 62, 67, 71]]];
  const bars = 16, len = Math.round(bars * bar * RATE);
  const L = new Float32Array(len), R = new Float32Array(len);
  const at = t => Math.round(t * RATE);
  const pattern = [0, 2, 1, 3, 2, 1, 3, 2];
  const melody = [[0, 76], [1.5, 79], [2.5, 76], [4, 72], [5.5, 76], [8, 77], [9.5, 81], [11, 77], [12, 74], [13.5, 79], [14.5, 74]];
  for (let b = 0; b < bars; b++) {
    const [root, notes] = A[b % 4], t = b * bar;
    pluck(L, R, at(t), root, beat * 2.1, 0.55, -0.1, rnd, 0.2);
    pluck(L, R, at(t + beat * 2), root + (b % 2 ? 7 : 0), beat * 1.9, 0.42, -0.1, rnd, 0.2);
    for (let i = 0; i < 8; i++) {
      const swing = i % 2 ? beat * 0.04 : 0;
      pluck(L, R, at(t + i * beat / 2 + swing), notes[pattern[i]], beat * 1.6, 0.2 + (i % 4 === 0 ? 0.07 : 0) + rnd() * 0.03, i % 2 ? 0.35 : -0.35, rnd, 0.45);
    }
  }
  for (const [beats, note] of melody) pluck(L, R, at(8 * bar + beats * beat), note, beat * 1.8, 0.26, 0.1, rnd, 0.6);
  let peak = 0;
  for (let i = 0; i < len; i++) peak = Math.max(peak, Math.abs(L[i]), Math.abs(R[i]));
  for (let i = 0; i < len; i++) { L[i] /= peak; R[i] /= peak; }
  return { L, R };
}

// events: { total, voice:[{at, samples}], sfx:[{name, at, dur?, gain}] } → ghi WAV ra `file`.
function mixTo(file, { total, voice = [], sfx = [], bank = loadBank(), music = makeMusic(), musicVolume = 1 }) {
  const frames = Math.ceil(total * RATE);
  const events = [];
  let variant = 0;
  for (const s of sfx) {
    const list = bank[s.name];
    if (!list || !list.length) continue;
    const sample = list[variant++ % list.length];
    events.push({ at: Math.round(s.at * RATE), data: LOOPED.has(s.name) && s.dur ? stretch(sample, s.dur) : sample, gain: (s.gain ?? 1) * (LEVEL[s.name] ?? 0.6) });
  }
  const speaking = voice.map(v => [Math.round(v.at * RATE), Math.round(v.at * RATE) + v.samples.length]);
  for (const v of voice) events.push({ at: Math.round(v.at * RATE), data: v.samples, gain: 1 });
  events.sort((a, b) => a.at - b.at);
  speaking.sort((a, b) => a[0] - b[0]);

  const fd = fs.openSync(file, 'w');
  try {
    const head = Buffer.alloc(44);
    head.write('RIFF', 0); head.writeUInt32LE(36 + frames * 4, 4); head.write('WAVEfmt ', 8); head.writeUInt32LE(16, 16); head.writeUInt16LE(1, 20); head.writeUInt16LE(2, 22);
    head.writeUInt32LE(RATE, 24); head.writeUInt32LE(RATE * 4, 28); head.writeUInt16LE(4, 32); head.writeUInt16LE(16, 34); head.write('data', 36); head.writeUInt32LE(frames * 4, 40);
    fs.writeSync(fd, head);
    const BLOCK = RATE, L = new Float32Array(BLOCK), R = new Float32Array(BLOCK), out = Buffer.alloc(BLOCK * 4);
    let first = 0, spoke = 0, duck = MUSIC_GAIN;
    const lead = Math.round(0.3 * RATE), down = 1 - Math.exp(-1 / (0.12 * RATE)), up = 1 - Math.exp(-1 / (0.6 * RATE));
    const fadeIn = 1.5 * RATE, fadeOut = 3 * RATE, ml = music.L.length;
    for (let base = 0; base < frames; base += BLOCK) {
      const n = Math.min(BLOCK, frames - base);
      L.fill(0); R.fill(0);
      for (let i = 0; i < n; i++) {
        const t = base + i;
        while (spoke < speaking.length && speaking[spoke][1] < t) spoke++;
        const talking = spoke < speaking.length && t >= speaking[spoke][0] - lead;
        const target = talking ? MUSIC_DUCKED : MUSIC_GAIN;
        duck += (target - duck) * (target < duck ? down : up);
        const fade = Math.min(1, t / fadeIn, (frames - t) / fadeOut);
        const g = duck * fade * musicVolume;
        L[i] = music.L[t % ml] * g; R[i] = music.R[t % ml] * g;
      }
      while (first < events.length && events[first].at + events[first].data.length <= base) first++;
      for (let e = first; e < events.length && events[e].at < base + n; e++) {
        const { at, data, gain } = events[e];
        for (let i = Math.max(0, at - base), end = Math.min(n, at - base + data.length); i < end; i++) { const v = data[base + i - at] * gain; L[i] += v; R[i] += v; }
      }
      for (let i = 0; i < n; i++) {
        // Nén mềm phần vượt ngưỡng để không vỡ tiếng.
        const soft = v => { const a = Math.abs(v); return a <= 0.8 ? v : Math.sign(v) * (0.8 + 0.19 * Math.tanh((a - 0.8) / 0.19)); };
        out.writeInt16LE(Math.round(soft(L[i]) * 32767), i * 4);
        out.writeInt16LE(Math.round(soft(R[i]) * 32767), i * 4 + 2);
      }
      fs.writeSync(fd, out, 0, n * 4);
    }
  } finally { fs.closeSync(fd); }
  return file;
}

module.exports = { RATE, loadBank, stretch, levelVoice, decode, makeMusic, mixTo };
