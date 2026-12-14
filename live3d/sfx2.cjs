// Bộ âm thanh trận mạc v2: tổng hợp nhiều lớp (tiếng giòn + hơi nổ + tiếng trầm + tiếng vọng địa hình) thay cho tiếng đơn giản.
// Giao diện giống sfx.cjs: synth(cues, total, {rate}) -> WAV 16-bit stereo.
const RATE = 32000;
const TAU = Math.PI * 2, exp = Math.exp, sin = Math.sin;

function rng(seed) { let s = seed >>> 0 || 1; return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296); }

// biquad (RBJ) -- lp, hp, bp
function biquad(type, f, q, rate) {
  f = Math.min(f, rate * .45);
  const w = TAU * f / rate, c = Math.cos(w), s = Math.sin(w), a = s / (2 * q);
  let b0, b1, b2, a0 = 1 + a, a1 = -2 * c, a2 = 1 - a;
  if (type === 'lp') { b0 = (1 - c) / 2; b1 = 1 - c; b2 = b0; }
  else if (type === 'hp') { b0 = (1 + c) / 2; b1 = -(1 + c); b2 = b0; }
  else { b0 = a; b1 = 0; b2 = -a; }
  const B0 = b0 / a0, B1 = b1 / a0, B2 = b2 / a0, A1 = a1 / a0, A2 = a2 / a0;
  let x1 = 0, x2 = 0, y1 = 0, y2 = 0;
  return x => { const y = B0 * x + B1 * x1 + B2 * x2 - A1 * y1 - A2 * y2; x2 = x1; x1 = x; y2 = y1; y1 = y; return y; };
}
function filt(buf, type, f, q = .707, rate = RATE) { const b = biquad(type, f, q, rate), o = new Float32Array(buf.length); for (let i = 0; i < buf.length; i++) o[i] = b(buf[i]); return o; }

// ---- các lớp âm ----
function noise(n, R) { const o = new Float32Array(n); for (let i = 0; i < n; i++) o[i] = R() * 2 - 1; return o; }
function env(n, rate, att, dec, pw = 1) { const o = new Float32Array(n); for (let i = 0; i < n; i++) { const t = i / rate; o[i] = Math.min(1, t / Math.max(1e-4, att)) * Math.pow(exp(-t / dec), pw); } return o; }
function mul(a, b) { for (let i = 0; i < a.length; i++) a[i] *= b[i]; return a; }
function addTo(dst, src, g = 1, off = 0) { for (let i = 0; i < src.length && i + off < dst.length; i++) dst[i + off] += src[i] * g; }
function sweepSine(n, rate, f0, f1, k) { const o = new Float32Array(n); let ph = 0; for (let i = 0; i < n; i++) { const t = i / rate, f = f1 + (f0 - f1) * exp(-t * k); ph += TAU * f / rate; o[i] = sin(ph); } return o; }

function rifleShot(rate, R, big = 1) {
  const n = Math.floor(rate * .5), o = new Float32Array(n);
  addTo(o, mul(filt(noise(n, R), 'hp', 1800, .7, rate), env(n, rate, .0004, .012)), 1.5);            // tiếng "tách" đầu nòng
  addTo(o, mul(filt(noise(n, R), 'bp', 900, .6, rate), env(n, rate, .0006, .045)), 1.7 * big);        // hơi nổ
  addTo(o, mul(sweepSine(n, rate, 150, 55, 70), env(n, rate, .001, .06)), 1.2 * big);               // tiếng trầm
  addTo(o, mul(filt(noise(n, R), 'bp', 2600, 1.2, rate), env(n, rate, .002, .16)), .25);              // đuôi
  return o;
}
function mgBurst(rate, R) { return rifleShot(rate, R, .8); }
function cannon(rate, R) {
  const n = Math.floor(rate * 3.2), o = new Float32Array(n);
  addTo(o, mul(filt(noise(n, R), 'hp', 1200, .7, rate), env(n, rate, .0005, .02)), 1.3);
  addTo(o, mul(filt(noise(n, R), 'lp', 1400, .7, rate), env(n, rate, .001, .18)), 2.0);
  addTo(o, mul(sweepSine(n, rate, 95, 32, 9), env(n, rate, .002, .55)), 2.2);
  addTo(o, mul(filt(noise(n, R), 'lp', 220, .8, rate), env(n, rate, .01, .9)), 1.2);
  return o;
}
function explosion(rate, R, big = 1) {
  const n = Math.floor(rate * 4.5), o = new Float32Array(n);
  addTo(o, mul(filt(noise(n, R), 'hp', 2500, .7, rate), env(n, rate, .0004, .03)), 1.6);                         // vỡ đầu
  addTo(o, mul(filt(noise(n, R), 'lp', 2200, .7, rate), env(n, rate, .002, .25)), 2.2 * big);                    // tiếng nổ
  addTo(o, mul(sweepSine(n, rate, 85, 26, 5), env(n, rate, .004, 1.1)), 2.6 * big);                              // sóng trầm
  addTo(o, mul(filt(noise(n, R), 'lp', 300, .8, rate), env(n, rate, .02, 1.5)), 1.6 * big);                      // rền
  // mảnh văng rơi lổn nhổn
  for (let k = 0; k < 26; k++) { const t0 = .15 + R() * 2.3, i0 = Math.floor(t0 * rate), m = Math.floor(rate * .05), c = new Float32Array(m); const f = 400 + R() * 2400; const nn = filt(noise(m, R), 'bp', f, 2, rate); for (let i = 0; i < m; i++) c[i] = nn[i] * exp(-i / rate * 70); addTo(o, c, (.35 + R() * .4) * exp(-t0 * .8) * big, i0); }
  return o;
}
function whistle(rate, R, dur = .9) {
  const n = Math.floor(rate * dur), o = new Float32Array(n), nz = filt(noise(n, R), 'bp', 2600, 2.5, rate);
  let ph = 0;
  for (let i = 0; i < n; i++) { const u = i / n, f = 3100 - 1500 * u * u, a = Math.pow(u, 2.2); ph += TAU * f / rate; o[i] = (sin(ph) * .22 + sin(ph * 1.5) * .06 + nz[i] * .5) * a; }
  return o;
}
function boots(rate, R) {
  const n = Math.floor(rate * .4), o = new Float32Array(n);
  addTo(o, mul(filt(noise(n, R), 'lp', 520, .8, rate), env(n, rate, .003, .05)), 1.5);
  addTo(o, mul(sweepSine(n, rate, 120, 60, 40), env(n, rate, .002, .05)), .7);
  addTo(o, mul(filt(noise(n, R), 'bp', 3200, 1.5, rate), env(n, rate, .004, .03)), .35 * (.5 + R()));      // sỏi
  return o;
}

// ---- hồi âm không gian (Schroeder stereo) ----
function reverb(L, R_, rate, size = 1, mix = .3) {
  const n = L.length;
  const tuning = [1557, 1617, 1491, 1422, 1277, 1356, 1188, 1116], spread = 23;
  const mk = (extra) => tuning.map(t => ({ b: new Float32Array(Math.floor((t + extra) * rate / 44100 * size)), i: 0, s: 0 }));
  const cl = mk(0), cr = mk(spread);
  const ap = (extra) => [556, 441, 341, 225].map(t => ({ b: new Float32Array(Math.floor((t + extra) * rate / 44100)), i: 0 }));
  const al = ap(0), ar = ap(spread);
  const fb = .86 + .06 * Math.min(1.5, size), damp = .35;
  const outL = new Float32Array(n), outR = new Float32Array(n);
  const run = (x, combs, aps) => {
    let acc = 0;
    for (const c of combs) { const y = c.b[c.i]; c.s = y * (1 - damp) + c.s * damp; c.b[c.i] = x * .015 + c.s * fb; if (++c.i >= c.b.length) c.i = 0; acc += y; }
    for (const a of aps) { const y = a.b[a.i], v = acc + y * .5; a.b[a.i] = v; acc = y - acc * .5; if (++a.i >= a.b.length) a.i = 0; }
    return acc;
  };
  for (let i = 0; i < n; i++) { const m = (L[i] + R_[i]) * .5; outL[i] = run(m, cl, al); outR[i] = run(m, cr, ar); }
  for (let i = 0; i < n; i++) { L[i] += outL[i] * mix * 5; R_[i] += outR[i] * mix * 5; }
}

// ---- nền: gió, côn trùng, mưa ----
function ambience(rate, cue, R) {
  const dur = Math.min(42, Math.max(1, Number(cue.seconds) || 1)), n = Math.floor(rate * dur), night = cue.tod === 'night', jungle = cue.place === 'jungle', rain = !!cue.rain, ph = Number(cue.phase) || 0;
  const o = new Float32Array(n), wind = filt(noise(n, R), 'lp', 380, .7, rate), wind2 = filt(noise(n, R), 'bp', 900, .5, rate);
  for (let i = 0; i < n; i++) {
    const t = i / rate, gust = .5 + .5 * sin(TAU * .09 * t + ph) * sin(TAU * .031 * t + ph * 2) + .15 * sin(TAU * .4 * t);
    o[i] = (wind[i] * 1.5 * (.35 + gust) + wind2[i] * .18 * gust) * Math.min(1, t / .8, (dur - t) / .8);
  }
  if (night || jungle) { for (let i = 0; i < n; i++) { const t = i / rate; const chirp = (sin(TAU * 31 * t) > 0 ? 1 : 0) * (sin(TAU * .5 * t + ph) > -.1 ? 1 : 0); o[i] += sin(TAU * (night ? 4300 : 5200) * t) * .03 * chirp; } }
  if (rain) { const r = filt(noise(n, R), 'hp', 1800, .6, rate); for (let i = 0; i < n; i++) o[i] += r[i] * .25; }
  return o;
}

function synth(cues, total, { rate = RATE } = {}) {
  const n = Math.max(1, Math.ceil(total * rate)), L = new Float32Array(n), R = new Float32Array(n), WL = new Float32Array(n), WR = new Float32Array(n);
  const cache = {};
  const seeded = (c, k) => rng(Math.floor((c.t || 0) * 1000) * 31 + k * 7919 + Math.floor((c.pan || 0) * 977));
  let ci = 0;
  for (const cue of cues || []) {
    if (!(cue.t >= 0)) continue;
    ci++;
    const Rn = seeded(cue, ci), g = cue.gain == null ? 1 : cue.gain;
    let buf, send = .0, base = 1, lp = 16000;
    const near = Math.max(0, Math.min(1, g / 1.2));
    lp = 1200 + 14000 * Math.pow(near, .6);               // càng xa càng bị mất âm cao
    switch (cue.kind) {
      case 'rifle': buf = rifleShot(rate, Rn, 1); send = .5; base = .75; break;
      case 'farGun': buf = rifleShot(rate, Rn, .9); lp = Math.min(lp, 3200); send = .9; base = .6; break;
      case 'mg': buf = mgBurst(rate, Rn); send = .5; base = .6; break;
      case 'cannon': buf = cannon(rate, Rn); send = .9; base = .9; break;
      case 'boom': buf = explosion(rate, Rn, 1); send = 1; base = .8; break;
      case 'shell': { const w = whistle(rate, Rn, .85), e = explosion(rate, Rn, 1.1), nn = Math.floor(rate * .85) + e.length, b = new Float32Array(nn); addTo(b, w, .7); addTo(b, e, 1, Math.floor(rate * .85)); buf = b; send = 1; base = .8; break; }
      case 'hit': { const n = Math.floor(rate * .35); buf = new Float32Array(n); addTo(buf, mul(filt(noise(n, Rn), 'lp', 1400, .8, rate), env(n, rate, .001, .06)), 1.1); addTo(buf, mul(sweepSine(n, rate, 190, 70, 40), env(n, rate, .001, .09)), .9); addTo(buf, mul(filt(noise(n, Rn), 'bp', 2600, 1.2, rate), env(n, rate, .001, .02)), .4); send = .35; base = .7; break; }
      case 'thud': { const n = Math.floor(rate * .7); buf = new Float32Array(n); addTo(buf, mul(sweepSine(n, rate, 85, 38, 60), env(n, rate, .003, .22)), 1.4); addTo(buf, mul(filt(noise(n, Rn), 'lp', 600, .7, rate), env(n, rate, .004, .18)), 1.0); addTo(buf, mul(filt(noise(n, Rn), 'bp', 1800, 1, rate), env(n, rate, .01, .12)), .25); send = .3; base = .8; break; }
      case 'steps': { const b = new Float32Array(Math.floor(rate * 1.6)); for (let k = 0; k < 4; k++) addTo(b, boots(rate, Rn), (k % 2 ? .8 : 1) * (.8 + Rn() * .4), Math.floor((k * .36 + (Rn() - .5) * .03) * rate)); buf = b; send = .15; base = .6; break; }
      case 'warbed': buf = ambience(rate, cue, Rn); send = .1; base = .1; break;
      default: continue;
    }
    if (cue.kind !== 'warbed') buf = filt(buf, 'lp', lp, .7, rate);
    const pan = cue.pan == null ? 0 : cue.pan, a = (pan + 1) * Math.PI / 4, i0 = Math.floor(cue.t * rate), gg = g * base;
    const cl = Math.cos(a) * 1.414, cr = Math.sin(a) * 1.414;
    for (let i = 0; i < buf.length && i0 + i < n; i++) {
      const s = buf[i] * gg;
      L[i0 + i] += s * cl; R[i0 + i] += s * cr;
      WL[i0 + i] += s * send; WR[i0 + i] += s * send;
    }
  }
  reverb(WL, WR, rate, 1, 1); // hồi âm
  for (let i = 0; i < n; i++) { L[i] += WL[i] * .55; R[i] += WR[i] * .55; }
  { const hl = biquad('hp', 28, .7, rate), hr = biquad('hp', 28, .7, rate); for (let i = 0; i < n; i++) { L[i] = hl(L[i]); R[i] = hr(R[i]); } }
  // giới hạn mềm
  let peak = 0;
  for (let i = 0; i < n; i++) { const m = Math.max(Math.abs(L[i]), Math.abs(R[i])); if (m > peak) peak = m; }
  const drive = peak > .01 ? 1.0 / Math.max(peak, 1e-3) * .8 : 1;
  const out = Buffer.alloc(44 + n * 4);
  out.write('RIFF', 0); out.writeUInt32LE(36 + n * 4, 4); out.write('WAVEfmt ', 8); out.writeUInt32LE(16, 16); out.writeUInt16LE(1, 20); out.writeUInt16LE(2, 22);
  out.writeUInt32LE(rate, 24); out.writeUInt32LE(rate * 4, 28); out.writeUInt16LE(4, 32); out.writeUInt16LE(16, 34); out.write('data', 36); out.writeUInt32LE(n * 4, 40);
  const sc = Math.min(drive, 2.5);
  for (let i = 0; i < n; i++) {
    const l = Math.tanh(L[i] * sc * 1.1) * .95, r = Math.tanh(R[i] * sc * 1.1) * .95;
    out.writeInt16LE(Math.round(l * 32767), 44 + i * 4); out.writeInt16LE(Math.round(r * 32767), 46 + i * 4);
  }
  return out;
}
module.exports = { synth, RATE };
