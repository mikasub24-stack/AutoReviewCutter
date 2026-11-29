// Hiệu ứng âm thanh kiểu hoạt hình, TIẾNG CƯỜI và phản ứng khán giả cho chế độ «Hoạt hình hài vui»: TỰ TỔNG HỢP bằng mã (không dùng file âm thanh có sẵn nên không dính bản quyền).
//   - Hiệu ứng vật thể (boing, bốp, tõm, vút, điện giật…): sóng sin / ồn lọc / chuông.
//   - Tiếng người không lời (cười khúc khích, há hốc, la hét, «aww», cười phá lên, đám đông cười): tổng hợp theo khuôn miệng (formant): nguồn thanh quản + bộ cộng hưởng nguyên âm.
//     Nghe vẫn «máy» hơn tiếng thật; muốn tiếng thật hãy bỏ file của bạn vào thư mục AmThanh (xem loadPack): file cùng tên thẻ sẽ được dùng thay bản tổng hợp.
const fs = require('node:fs/promises');
const path = require('node:path');
const { FX_TAGS, FX_AUDIENCE } = require('./toon-plan.js');

const RATE = 48000;
const TAU = Math.PI * 2;
const AUDIO_EXT = new Set(['.wav', '.mp3', '.m4a', '.aac', '.ogg', '.flac']);
const VARIANTS = 3;   // mỗi thẻ có 3 biến thể tổng hợp để các lần lặp không giống hệt nhau

// Số ngẫu nhiên cố định theo (thẻ, biến thể): cùng một phim dựng lại cho ra đúng cùng âm thanh.
function rng(seed) {
  let s = (seed >>> 0) || 1;
  return () => { s = (Math.imul(s, 1664525) + 1013904223) >>> 0; return s / 4294967296; };
}
const hashOf = text => { let h = 2166136261; for (const ch of String(text)) { h ^= ch.charCodeAt(0); h = Math.imul(h, 16777619) >>> 0; } return h; };

const exp = Math.exp, sin = Math.sin, cos = Math.cos, pow = Math.pow, floor = Math.floor;
const len = (sec, rate) => Math.max(1, Math.round(sec * rate));

// ---- khối dựng
function sine(sec, rate, freqAt, ampAt) {
  const n = len(sec, rate), out = new Float32Array(n);
  let ph = 0;
  for (let i = 0; i < n; i++) { const t = i / rate; ph += TAU * freqAt(t) / rate; out[i] = sin(ph) * ampAt(t); }
  return out;
}
function saw(sec, rate, freqAt, ampAt) {
  const n = len(sec, rate), out = new Float32Array(n);
  let ph = 0;
  for (let i = 0; i < n; i++) { const t = i / rate; ph += freqAt(t) / rate; ph -= floor(ph); out[i] = (2 * ph - 1) * ampAt(t); }
  return out;
}
function noise(sec, rate, rand, ampAt) {
  const n = len(sec, rate), out = new Float32Array(n);
  for (let i = 0; i < n; i++) out[i] = (rand() * 2 - 1) * ampAt(i / rate);
  return out;
}
// Bộ lọc dải (cộng hưởng 2 cực) có tần số trung tâm đổi theo thời gian.
function bandpass(x, rate, centerAt, bw) {
  const out = new Float32Array(x.length);
  let y1 = 0, y2 = 0;
  for (let i = 0; i < x.length; i++) {
    const f = Math.min(centerAt(i / rate), rate * 0.45), r = exp(-Math.PI * bw / rate), b1 = 2 * r * cos(TAU * f / rate), b2 = -r * r;
    const y = (1 - r) * x[i] + b1 * y1 + b2 * y2;
    out[i] = y; y2 = y1; y1 = y;
  }
  return out;
}
function lowpass(x, rate, cutoff) {
  const k = 1 - exp(-TAU * cutoff / rate), out = new Float32Array(x.length);
  let y = 0;
  for (let i = 0; i < x.length; i++) { y += k * (x[i] - y); out[i] = y; }
  return out;
}
function highpass(x, rate, cutoff) {
  const lp = lowpass(x, rate, cutoff), out = new Float32Array(x.length);
  for (let i = 0; i < x.length; i++) out[i] = x[i] - lp[i];
  return out;
}
function add(into, src, at = 0, gain = 1) {
  for (let i = 0; i < src.length; i++) { const j = i + at; if (j >= into.length) break; if (j >= 0) into[j] += src[i] * gain; }
}
function fit(x, peak = 0.8) {
  let m = 0;
  for (let i = 0; i < x.length; i++) m = Math.max(m, Math.abs(x[i]));
  const g = m > 1e-9 ? peak / m : 0;
  for (let i = 0; i < x.length; i++) x[i] *= g;
  return x;
}
const decay = (a, k) => t => Math.min(1, t / a) * exp(-t * k);
const bell = (t0, t, dur) => { const u = (t - t0) / dur; return u <= 0 || u >= 1 ? 0 : sin(Math.PI * u) ** 2; };

// ---- tiếng người không lời (formant)
// Nguyên âm: [tần số, độ rộng dải, độ to] của 3 cộng hưởng đầu.
const VOWELS = {
  a: [[800, 90, 1], [1200, 110, .5], [2800, 150, .2]], i: [[300, 60, 1], [2300, 120, .6], [3000, 150, .3]],
  o: [[500, 80, 1], [850, 90, .45], [2700, 150, .15]], u: [[320, 60, 1], [800, 80, .3], [2500, 150, .1]], e: [[550, 80, 1], [1800, 110, .55], [2600, 150, .25]]
};
// f0At(t) và vowelAt(t) → [formants] (có thể nội suy giữa hai nguyên âm); ampAt(t) → độ to; breath: tỉ lệ hơi thở.
function voice(sec, rate, rand, { f0At, vowelAt, ampAt, breath = 0.08, vibrato = 0 }) {
  const n = len(sec, rate), src = new Float32Array(n), out = new Float32Array(n);
  let ph = 0;
  for (let i = 0; i < n; i++) {
    const t = i / rate;
    const f0 = f0At(t) * (1 + vibrato * sin(TAU * 5.5 * t));
    ph += f0 / rate; ph -= floor(ph);
    const harmonics = Math.max(3, Math.min(30, floor(4800 / Math.max(80, f0))));
    let s = 0;
    for (let k = 1; k <= harmonics; k++) s += sin(TAU * k * ph) / k;
    src[i] = (s * 0.5 + (rand() * 2 - 1) * breath) * ampAt(t);
  }
  // Ba cộng hưởng song song; nguyên âm đổi theo thời gian nên chia đoạn 20 ms để đổi hệ số lọc.
  const block = Math.max(32, floor(rate * 0.02));
  const state = [[0, 0], [0, 0], [0, 0]];
  for (let start = 0; start < n; start += block) {
    const fs_ = vowelAt(start / rate), end = Math.min(n, start + block);
    for (let c = 0; c < 3; c++) {
      const [f, bw, g] = fs_[c], r = exp(-Math.PI * bw / rate), b1 = 2 * r * cos(TAU * f / rate), b2 = -r * r;
      let [y1, y2] = state[c];
      for (let i = start; i < end; i++) { const y = (1 - r) * src[i] + b1 * y1 + b2 * y2; out[i] += y * g; y2 = y1; y1 = y; }
      state[c] = [y1, y2];
    }
  }
  return out;
}
const vowelMix = (v1, v2, u) => VOWELS[v1].map((row, i) => row.map((x, j) => x + (VOWELS[v2][i][j] - x) * Math.min(1, Math.max(0, u))));
const vowel = v => () => VOWELS[v];

// Một tiếng «ha»: xung ngắn, giọng hạ dần.
function haPulse(rate, rand, f0, dur, v = 'a') {
  return voice(dur, rate, rand, {
    f0At: t => f0 * (1 - 0.18 * t / dur), vowelAt: () => VOWELS[v], breath: 0.22,
    ampAt: t => Math.min(1, t / 0.012) * Math.min(1, Math.max(0, (dur - t) / 0.04)) * (0.65 + 0.35 * exp(-t * 14))
  });
}
function laughOnce(rate, rand, { f0 = 190, pulses = 6, gap = 0.17, v = 'a' } = {}) {
  const total = pulses * gap + 0.25, out = new Float32Array(len(total, rate));
  for (let k = 0; k < pulses; k++) {
    const g = 1 - k * 0.1, d = 0.1 + rand() * 0.02;
    add(out, haPulse(rate, rand, f0 * (1 - k * 0.025) * (0.97 + rand() * 0.06), d, k % 2 && rand() < 0.3 ? 'e' : v), len(0.02 + k * gap * (0.95 + rand() * 0.1), rate), g);
  }
  return out;
}

// ---- thẻ → hàm tạo âm (mono). rand đã gieo theo (thẻ, biến thể).
const MAKERS = {
  boing: (r, rand, v) => { const f = 190 + v * 25; return fit(sine(0.7, r, t => f * (1 + 1.7 * exp(-5.5 * t) * cos(TAU * (9 + v) * t)), decay(0.004, 3.2))); },
  bonk: (r, rand, v) => { const body = sine(0.28, r, t => 150 - 80 * Math.min(1, t * 9), decay(0.002, 16)), click = bandpass(noise(0.05, r, rand, decay(0.001, 80)), r, () => 1400 + v * 300, 900); const o = new Float32Array(body.length); add(o, body, 0, 1); add(o, click, 0, 5); return fit(o); },
  slap: (r, rand) => { const hit = highpass(noise(0.14, r, rand, decay(0.0005, 38)), r, 900), low = sine(0.1, r, () => 120, decay(0.001, 40)); const o = new Float32Array(hit.length); add(o, hit, 0, 1); add(o, low, 0, 0.4); return fit(o); },
  splash: (r, rand, v) => { const base = bandpass(noise(0.8, r, rand, t => bell(0, t, 0.8) * exp(-t * 2)), r, t => 3200 - 2400 * Math.min(1, t / 0.7), 1800); const o = new Float32Array(base.length); add(o, base, 0, 1); for (let k = 0; k < 7 + v; k++) { const at = rand() * 0.55, f = 500 + rand() * 900; add(o, sine(0.08, r, t => f * (1 + 1.4 * t * 10), decay(0.002, 40)), len(at, r), 0.5); } return fit(o); },
  plop: (r, rand, v) => fit(sine(0.22, r, t => 750 - 520 * Math.min(1, t * 12) + v * 40, decay(0.002, 16))),
  zap: (r, rand, v) => { const n = len(0.55, r), o = new Float32Array(n); let ph = 0; for (let i = 0; i < n; i++) { const t = i / r, f = 900 + 1100 * rand() + 400 * sin(TAU * 38 * t); ph += f / r; o[i] = (sin(TAU * ph) > 0 ? 1 : -1) * 0.5 * (sin(TAU * (22 + v * 3) * t) > -0.2 ? 1 : 0.2) * Math.min(1, t / 0.01) * Math.min(1, (0.55 - t) / 0.08); } const crackle = highpass(noise(0.55, r, rand, t => (rand() < 0.1 ? 1 : 0.1) * Math.min(1, (0.55 - t) / 0.1)), r, 2500); add(o, crackle, 0, 0.5); return fit(o); },
  whoosh: (r, rand, v) => fit(bandpass(noise(0.62, r, rand, t => bell(0, t, 0.62)), r, t => 350 + 2400 * sin(Math.PI * Math.min(1, t / 0.62)) ** 1.2, 900 + v * 150)),
  pop: (r, rand, v) => { const o = sine(0.1, r, t => 1000 - 700 * Math.min(1, t * 22) + v * 60, decay(0.001, 55)); add(o, noise(0.012, r, rand, decay(0.0003, 300)), 0, 0.5); return fit(o); },
  ding: (r, rand, v) => { const f = 1318.5 * [1, 1.122, 0.891][v % 3], o = sine(1.5, r, () => f, decay(0.002, 3.2)); add(o, sine(1.5, r, () => f * 2.01, decay(0.002, 5)), 0, 0.4); add(o, sine(1.5, r, () => f * 3.02, decay(0.002, 8)), 0, 0.2); return fit(o); },
  gulp: (r, rand, v) => { const o = new Float32Array(len(0.55, r)); for (let k = 0; k < 2; k++) add(o, sine(0.2, r, t => (260 - 140 * Math.min(1, t * 6) - k * 30) * [1, 0.85, 1.15][v % 3], t => decay(0.004, 10)(t) * (1 + 0.5 * sin(TAU * 30 * t))), len(0.03 + k * 0.22, r), 1 - k * 0.2); return fit(lowpass(o, r, 900)); },
  crunch: (r, rand) => { const o = new Float32Array(len(0.4, r)); for (let k = 0; k < 5; k++) add(o, highpass(noise(0.06, r, rand, decay(0.0005, 55)), r, 1200), len(k * 0.065 + rand() * 0.02, r), 0.7 + rand() * 0.3); return fit(o); },
  thud: (r, rand) => { const o = sine(0.45, r, t => 75 - 25 * Math.min(1, t * 8), decay(0.003, 9)); add(o, lowpass(noise(0.08, r, rand, decay(0.001, 35)), r, 400), 0, 0.5); return fit(o); },
  squeak: (r, rand, v) => fit(sine(0.22, r, t => 1900 + 700 * Math.min(1, t * 9) + 80 * sin(TAU * 28 * t) + v * 120, t => Math.min(1, t / 0.01) * Math.min(1, (0.22 - t) / 0.04))),
  sparkle: (r, rand, v) => { const o = new Float32Array(len(0.9, r)), base = [2093, 2637, 3136, 3951, 4699, 5274]; for (let k = 0; k < 6; k++) add(o, sine(0.5, r, () => base[k] * (1 + v * 0.02), decay(0.002, 7)), len(0.03 + k * 0.07, r), 0.8 - k * 0.07); return fit(o); },
  fail: (r, rand, v) => { const sh = Math.pow(2, [0, -1, 2][v % 3] / 12), notes = [[0, 0.32, 311.1], [0.34, 0.3, 293.7], [0.66, 0.3, 277.2], [1.0, 0.55, 261.6]], o = new Float32Array(len(1.6, r)); notes.forEach(([at, d, f0], k) => { const f = f0 * sh; const x = saw(d, r, t => f * (k === 3 ? 1 - 0.25 * t / d : 1) * (1 + 0.012 * sin(TAU * 6 * t)), t => Math.min(1, t / 0.03) * Math.min(1, (d - t) / 0.06)); add(o, lowpass(x, r, k === 3 ? 700 : 1100), len(at, r), 1); }); return fit(o); },
  slide: (r, rand, v) => fit(sine(0.85, r, t => 2000 - 1650 * Math.min(1, t / 0.8) + 40 * sin(TAU * 7 * t) + v * 60, t => Math.min(1, t / 0.02) * Math.min(1, (0.85 - t) / 0.12))),
  drip: (r, rand, v) => { const o = sine(0.14, r, t => 1300 - 600 * Math.min(1, t * 14) + v * 80, decay(0.001, 28)); add(o, sine(0.2, r, () => 2400, decay(0.001, 18)), len(0.01, r), 0.15); return fit(o); },
  poof: (r, rand) => fit(lowpass(noise(0.5, r, rand, t => Math.min(1, t / 0.01) * exp(-t * 7)), r, 1400)),
  tada: (r, rand, v) => { const sh = Math.pow(2, [0, -2, 3][v % 3] / 12), notes = [[0, 0.16, 523.3], [0.17, 0.16, 659.3], [0.34, 0.16, 784], [0.52, 0.9, 1046.5]], o = new Float32Array(len(1.5, r)); notes.forEach(([at, d, f0], k) => { const f = f0 * sh; const x = saw(d, r, () => f, t => Math.min(1, t / 0.01) * Math.min(1, (d - t) / (k === 3 ? 0.35 : 0.03))); add(o, lowpass(x, r, 2600), len(at, r), 1 - k * 0.04); add(o, sine(d, r, () => f * 2, t => Math.min(1, t / 0.01) * Math.min(1, (d - t) / 0.05)), len(at, r), 0.2); }); return fit(o); },
  rumble: (r, rand) => fit(lowpass(noise(1.3, r, rand, t => (0.6 + 0.4 * sin(TAU * 11 * t)) * Math.min(1, t / 0.15) * Math.min(1, (1.3 - t) / 0.3)), r, 140)),
  // ---- tiếng người không lời
  giggle: (r, rand, v) => { const o = new Float32Array(len(0.95, r)), f0 = 430 + v * 40; for (let k = 0; k < 5 + (v % 2); k++) add(o, voice(0.085, r, rand, { f0At: t => f0 * (1 + 0.12 * (k % 2)) * (1 - 0.1 * t / 0.085), vowelAt: vowel('i'), breath: 0.25, ampAt: t => Math.min(1, t / 0.008) * Math.min(1, (0.085 - t) / 0.03) }), len(0.02 + k * 0.125, r), 1 - k * 0.05); return fit(o); },
  gasp: (r, rand) => { const n = len(0.55, r), air = bandpass(noise(0.55, r, rand, t => Math.min(1, t / 0.3) * Math.min(1, (0.55 - t) / 0.08)), r, t => 900 + 900 * Math.min(1, t / 0.4), 700), tone = voice(0.55, r, rand, { f0At: t => 300 + 120 * Math.min(1, t / 0.4), vowelAt: vowel('a'), breath: 0.3, ampAt: t => 0.5 * Math.min(1, t / 0.3) * Math.min(1, (0.55 - t) / 0.08) }); const o = new Float32Array(n); add(o, air, 0, 1.2); add(o, tone, 0, 0.7); return fit(o); },
  scream: (r, rand, v) => fit(voice(1.0, r, rand, { f0At: t => 520 + 420 * Math.min(1, t / 0.25) - 130 * Math.max(0, (t - 0.6) / 0.4) + v * 25, vowelAt: t => vowelMix('a', 'e', 0.5 + 0.5 * sin(TAU * 1.5 * t) * 0.5), breath: 0.05, vibrato: 0.03, ampAt: t => Math.min(1, t / 0.02) * Math.min(1, (1.0 - t) / 0.15) })),
  laugh: (r, rand, v) => fit(laughOnce(r, rand, { f0: [185, 215, 160][v % 3], pulses: 6 + (v % 2), gap: 0.17 })),
  crowd: (r, rand, v) => {
    const o = new Float32Array(len(2.3, r)), people = 7 + v;
    for (let k = 0; k < people; k++) add(o, laughOnce(r, rand, { f0: 130 + rand() * 180, pulses: 6 + floor(rand() * 4), gap: 0.15 + rand() * 0.05, v: rand() < 0.3 ? 'o' : 'a' }), len(rand() * 0.45, r), 0.55 + rand() * 0.4);
    const hush = lowpass(noise(2.3, r, rand, t => Math.min(1, t / 0.2) * Math.min(1, (2.3 - t) / 0.6) * 0.25), r, 3000); add(o, hush, 0, 0.3);
    return fit(o, 0.75);
  },
  applause: (r, rand, v) => { const n = len(2.6, r), o = new Float32Array(n); for (let i = 0; i < n; i++) { const t = i / r, env = Math.min(1, t / 0.35) * Math.min(1, (2.6 - t) / 0.9), p = 0.02 + 0.1 * env; if (rand() < p) { const g = 0.4 + rand() * 0.6, w = 18 + floor(rand() * 40); for (let j = 0; j < w && i + j < n; j++) o[i + j] += (rand() * 2 - 1) * g * exp(-j / 12); } } return fit(bandpass(o, r, () => 2600 + v * 300, 4500)); },
  aww: (r, rand, v) => { const o = new Float32Array(len(1.4, r)); for (let k = 0; k < 3; k++) add(o, voice(1.1, r, rand, { f0At: t => (330 + k * 38 + v * 15) * (1.12 - 0.22 * Math.min(1, t / 1.0)), vowelAt: t => vowelMix('o', 'a', t / 0.5), breath: 0.06, vibrato: 0.02, ampAt: t => Math.min(1, t / 0.12) * Math.min(1, (1.1 - t) / 0.35) }), len(rand() * 0.08, r), 0.8); return fit(o); },
  whistle: (r, rand, v) => fit(sine(0.8, r, t => ((t < 0.3 ? 1250 + 1250 * t / 0.3 : 2500 - 700 * (t - 0.3) / 0.5) + 25 * sin(TAU * (8 + 2 * v) * t)) * [1, 0.9, 1.12][v % 3], t => Math.min(1, t / 0.03) * Math.min(1, (0.8 - t) / 0.12)))
};
for (const tag of FX_TAGS) if (!MAKERS[tag]) throw Error('toon-sfx: thiếu bộ tạo âm cho thẻ ' + tag);

const cache = new Map();
// Âm thanh mono của một thẻ (biến thể 0..VARIANTS-1), lưu nhớ trong bộ nhớ. Trả về Float32Array tại tốc độ mẫu `rate`.
function render(tag, variant = 0, rate = RATE) {
  if (!MAKERS[tag]) throw Error('Thẻ hiệu ứng không có: ' + tag);
  const v = ((variant % VARIANTS) + VARIANTS) % VARIANTS, key = `${tag}|${v}|${rate}`;
  if (!cache.has(key)) cache.set(key, MAKERS[tag](rate, rng(hashOf(tag) + v * 7919), v));
  return cache.get(key);
}

// Mức nghe: khán giả (cười, vỗ tay…) theo ô «Tiếng cười khán giả»; hiệu ứng và tiếng nhân vật có mức riêng.
const BASE_GAIN = {
  boing: .7, bonk: .8, slap: .7, splash: .7, plop: .6, zap: .55, whoosh: .5, pop: .6, ding: .5, gulp: .6, crunch: .6, thud: .8, squeak: .5, sparkle: .4, fail: .55, slide: .45, drip: .5, poof: .55, tada: .55, rumble: .6,
  giggle: .5, gasp: .55, scream: .55, laugh: .55, crowd: .6, applause: .45, aww: .5, whistle: .4
};
const LAUGH_LEVELS = { off: 0, low: 0.55, high: 1 };

// Lọc điểm hiệu ứng của một cảnh theo mức tiếng cười khán giả. Mức «ít»: giữ mỗi thẻ khán giả thứ hai (theo số cảnh) với âm lượng nhỏ hơn.
function applyLaughLevel(events, level, sceneNumber = 0) {
  const gain = LAUGH_LEVELS[level] ?? LAUGH_LEVELS.high;
  return (events || []).filter(e => FX_TAGS.includes(e.tag)).flatMap(e => {
    if (!FX_AUDIENCE.includes(e.tag)) return [{ ...e, gain: 1 }];
    if (gain <= 0) return [];
    if (level === 'low' && (Number(sceneNumber) + Math.round(e.t)) % 2) return [];
    return [{ ...e, gain }];
  });
}

// Tiếng của một cảnh: các điểm {t, tag, gain} đặt đúng giây; tag có trong `pack` (file người dùng) thì KHÔNG tổng hợp mà trả về ở `packed` để ghép bằng FFmpeg.
// Trả về { stereo: [L, R] hoặc null, packed: [{file, t, gain}] }.
function mixScene(events, seconds, { rate = RATE, pack = null, sceneNumber = 0 } = {}) {
  const n = len(seconds, rate), L = new Float32Array(n), R = new Float32Array(n), packed = [];
  let used = 0;
  (events || []).forEach((e, i) => {
    if (!FX_TAGS.includes(e.tag) || !(e.t >= 0)) return;
    const files = pack && pack[e.tag];
    if (files && files.length) { packed.push({ file: files[(Number(sceneNumber) + i) % files.length], t: e.t, gain: (BASE_GAIN[e.tag] || .5) * (e.gain ?? 1) }); return; }
    const src = render(e.tag, Number(sceneNumber) + i, rate), at = len(e.t, rate), g = (BASE_GAIN[e.tag] || .5) * (e.gain ?? 1);
    const pan = ((hashOf(e.tag + i + sceneNumber) % 100) / 100 - 0.5) * 0.5, gl = g * cos((pan + 0.5) * Math.PI / 2) * 1.2, gr = g * sin((pan + 0.5) * Math.PI / 2) * 1.2;
    for (let k = 0; k < src.length; k++) { const j = at + k; if (j >= n) break; L[j] += src[k] * gl; R[j] += src[k] * gr; }
    used++;
  });
  for (let i = 0; i < n; i++) { L[i] = Math.tanh(L[i]); R[i] = Math.tanh(R[i]); }
  return { stereo: used ? [L, R] : null, packed };
}

function wavBuffer(L, R, rate = RATE) {
  const n = L.length, wav = Buffer.alloc(44 + n * 4);
  wav.write('RIFF', 0); wav.writeUInt32LE(36 + n * 4, 4); wav.write('WAVEfmt ', 8); wav.writeUInt32LE(16, 16); wav.writeUInt16LE(1, 20); wav.writeUInt16LE(2, 22);
  wav.writeUInt32LE(rate, 24); wav.writeUInt32LE(rate * 4, 28); wav.writeUInt16LE(4, 32); wav.writeUInt16LE(16, 34); wav.write('data', 36); wav.writeUInt32LE(n * 4, 40);
  for (let i = 0; i < n; i++) {
    wav.writeInt16LE(Math.max(-32768, Math.min(32767, Math.round(L[i] * 32767 * 0.95))), 44 + i * 4);
    wav.writeInt16LE(Math.max(-32768, Math.min(32767, Math.round(R[i] * 32767 * 0.95))), 46 + i * 4);
  }
  return wav;
}
async function writeWav(file, L, R, rate = RATE) {
  await fs.mkdir(path.dirname(file), { recursive: true });
  await fs.writeFile(file, wavBuffer(L, R, rate));
  return file;
}

// Thư mục âm thanh riêng: file tên đúng thẻ, có thể thêm số: «laugh.mp3», «laugh-2.wav», «crowd_3.ogg», «applause.mp3»…
async function loadPack(dir) {
  const out = {};
  let names = [];
  try { names = await fs.readdir(dir); } catch { return out; }
  for (const name of names.sort()) {
    const ext = path.extname(name).toLowerCase();
    if (!AUDIO_EXT.has(ext)) continue;
    const m = /^([a-z]+)(?:[-_ ]?\d+)?$/.exec(path.basename(name, path.extname(name)).toLowerCase());
    if (!m || !FX_TAGS.includes(m[1])) continue;
    (out[m[1]] = out[m[1]] || []).push(path.join(dir, name));
  }
  return out;
}
const PACK_README = [
  'THƯ MỤC ÂM THANH RIÊNG (không bắt buộc)',
  '',
  'Bỏ file âm thanh của bạn vào đây để tool dùng THAY cho bản tự tổng hợp (nghe thật hơn, nhất là tiếng cười và vỗ tay).',
  'Đặt tên file đúng tên thẻ, có thể thêm số để có nhiều bản: laugh.mp3, laugh-2.mp3, crowd.wav, applause.mp3, giggle.mp3, boing.wav…',
  'Định dạng: wav, mp3, m4a, aac, ogg, flac. Chỉ dùng file bạn có quyền dùng (miễn phí bản quyền hoặc tự thu).',
  '',
  'Các thẻ: ' + FX_TAGS.join(', '),
  '- Hiệu ứng: ' + FX_TAGS.filter(t => !FX_AUDIENCE.includes(t)).join(', '),
  '- Khán giả (theo ô «Tiếng cười khán giả»): ' + FX_AUDIENCE.join(', '),
  '',
  'Sau khi thêm file, bấm «Dựng lại phim».'
].join('\r\n');

module.exports = { RATE, VARIANTS, FX_TAGS, BASE_GAIN, LAUGH_LEVELS, render, mixScene, applyLaughLevel, wavBuffer, writeWav, loadPack, PACK_README, AUDIO_EXT };
