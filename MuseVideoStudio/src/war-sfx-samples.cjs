// Tiếng động chiến tranh bằng TIẾNG THU THẬT (không tổng hợp): đọc các file WAV trong assets/sfx/<loại>/ và đặt vào đúng giờ của từng sự kiện.
//   Mỗi sự kiện { t, kind, pan, gain, seconds } (Live3D gửi, hoặc công thức đoán khi vẽ bằng Blender) chọn ngẫu nhiên một bản thu của loại đó,
//   đổi cao độ / âm lượng một chút cho đỡ lặp, và trộn stereo theo vị trí trái phải. Tiếng kéo dài (máy xe tăng, xe tải, máy bay, xuồng,
//   chèo, gió-mưa nền) được nối các đoạn liền nhau thành một vệt tiếng liên tục, lặp bản thu có nối mềm, không cắt vụn từng giây.
//   Loại nào chưa có bản thu thì im, không thay bằng tiếng tự tạo.
const fs = require('fs');
const path = require('path');
const Ambient = require('./life-ambience.cjs');

// Bản cài: resources/life-assets/sfx (extraResources); chạy từ mã nguồn: assets/sfx.
const DEFAULT_DIR = (() => { try { const p = process.resourcesPath && path.join(process.resourcesPath, 'life-assets', 'sfx'); if (p && fs.existsSync(p)) return p; } catch { } return path.join(__dirname, '..', 'assets', 'sfx'); })();
// Âm lượng gốc từng loại (bản thu đã chuẩn hoá đỉnh ~ -1 dBFS khi đóng gói).
const GAIN = { clash: .55, swish: .4, arrowhit: .4, spearhit: .45, arrow: .35, javelin: .4, hoof: .5, shout: .28, grunt: .25, rifle: .7, mg: .62, cannon: 1, boom: 1, shell: .95, farGun: .32, steps: .5, thud: .45, hit: .35, engine: .55, truck: .4, plane: .45, boat: .4, oars: .35, thunder: .8, warbed: .22, rain: .3, bomb: .8, dive: .7, rocket: .8, tracks: .45, radio: .3, fire: .4 };
const LOOPS = new Set(['engine', 'truck', 'plane', 'boat', 'oars', 'warbed', 'hoof', 'fire', 'tracks']);
// Loại không có thư mục riêng thì mượn thư mục gần nhất.
const SHELL_LEAD = .85;   // sự kiện «shell» tính từ lúc đạn bắt đầu hú; chưa có bản thu tiếng hú thì chỉ phát tiếng nổ, lùi .85 s cho khớp lúc chạm đất
const BORROW = { clash: ['clash', 'hit'], spearhit: ['arrowhit'], arrow: ['arrow', 'swish'], javelin: ['javelin', 'swish'], farGun: ['farGun', 'rifle'], shell: ['shell', 'boom'], thud: ['thud', 'hit'], hit: ['hit', 'thud'], truck: ['truck', 'engine'], boat: ['boat', 'oars'], cannon: ['cannon', 'boom'] };

function parseWav(buf) {
  if (buf.toString('ascii', 0, 4) !== 'RIFF' || buf.toString('ascii', 8, 12) !== 'WAVE') return null;
  let p = 12, fmt = null, data = null;
  while (p + 8 <= buf.length) {
    const id = buf.toString('ascii', p, p + 4), size = buf.readUInt32LE(p + 4), body = p + 8;
    if (id === 'fmt ') fmt = { format: buf.readUInt16LE(body), ch: buf.readUInt16LE(body + 2), rate: buf.readUInt32LE(body + 4), bits: buf.readUInt16LE(body + 14) };
    else if (id === 'data') data = buf.subarray(body, Math.min(buf.length, body + size));
    p = body + size + (size & 1);
  }
  if (!fmt || !data || ![1, 3].includes(fmt.format) || ![16, 24, 32].includes(fmt.bits)) return null;
  const bps = fmt.bits / 8, frames = Math.floor(data.length / (bps * fmt.ch)), L = new Float32Array(frames), R = new Float32Array(frames);
  const read = o => fmt.format === 3 ? data.readFloatLE(o) : fmt.bits === 16 ? data.readInt16LE(o) / 32768 : fmt.bits === 24 ? data.readIntLE(o, 3) / 8388608 : data.readInt32LE(o) / 2147483648;
  for (let i = 0; i < frames; i++) { const o = i * bps * fmt.ch; L[i] = read(o); R[i] = fmt.ch > 1 ? read(o + bps) : L[i]; }
  return { rate: fmt.rate, L, R, dur: frames / fmt.rate };
}

const cache = new Map();
function loadBank(dir = DEFAULT_DIR) {
  if (cache.has(dir)) return cache.get(dir);
  const bank = {};
  let kinds = [];
  try { kinds = fs.readdirSync(dir, { withFileTypes: true }).filter(d => d.isDirectory()).map(d => d.name); } catch { }
  for (const k of kinds) {
    const files = fs.readdirSync(path.join(dir, k)).filter(f => /\.wav$/i.test(f)).sort();
    const list = files.map(f => { try { const w = parseWav(fs.readFileSync(path.join(dir, k, f))); return w && { ...w, name: f }; } catch { return null; } }).filter(Boolean);
    if (list.length) bank[k] = list;
  }
  cache.set(dir, bank);
  return bank;
}
function hasSamples(dir = DEFAULT_DIR) { return Object.keys(loadBank(dir)).length > 0; }

function rngOf(seed) { let s = seed >>> 0 || 1; return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296); }

// Loại súng Live3D gửi kèm (súng trong tay người bắn) → bộ tiếng súng thật tương ứng.
const GUN_CLASS = { bolt: 'rifle', bolt_bayonet: 'rifle', semi: 'semi', carbine: 'carbine', smg_stick: 'smg', smg_side: 'smg', smg_drum: 'smg', smg_fold: 'smg', lmg_top: 'lmg', lmg_pan: 'lmg', lmg_belt: 'lmg', ak: 'ak', m16: 'm16', pistol: 'pistol', bazooka: 'rocket', panzerschreck: 'rocket', rpg: 'rocket' };
const FAR_GAIN = .3;   // sự kiện nhỏ hơn mức này (xa máy quay) dùng bản thu ở khoảng cách trung bình

// Chọn bộ bản thu cho một sự kiện: theo loại súng, nước của người bắn, xa/gần; nền theo thời tiết / nơi chốn / giờ.
function candidates(cue) {
  const far = (cue.gain == null ? 1 : Number(cue.gain)) < FAR_GAIN, nat = String(cue.nat || '').toLowerCase();
  const withFar = list => far ? list.flatMap(k => [k + '-far', k]) : list;
  if (cue.kind === 'rifle') {
    const cls = GUN_CLASS[cue.gun] || 'rifle';
    if (cls === 'rocket') return ['rocket'];
    return withFar([nat && cls + '-' + nat, cls, nat && 'rifle-' + nat, 'rifle'].filter(Boolean));
  }
  if (cue.kind === 'farGun') return ['farGun', 'rifle-far', 'rifle'];
  if (cue.kind === 'mg') return withFar(['mg']);
  if (cue.kind === 'boom') return far ? ['boom-far', 'boom'] : ['boom'];
  if (cue.kind === 'steps') return [cue.rain || cue.mud ? 'steps-mud' : '', 'steps'].filter(Boolean);
  if (cue.kind === 'warbed') return [cue.storm || cue.rain ? 'warbed-rain' : '', cue.water ? 'warbed-water' : '', cue.tod === 'night' ? 'warbed-night' : '', /jungle|forest|woods/.test(cue.place || '') ? 'warbed-forest' : '', 'warbed'].filter(Boolean);
  return BORROW[cue.kind] || [cue.kind];
}
function poolFor(bank, cue) {
  for (const k of candidates(cue)) if (bank[k]) return { kind: k, list: bank[k] };
  return null;
}

// Gộp các đoạn tiếng kéo dài cùng loại nối nhau (Live3D gửi mỗi giây một đoạn ~1,25 s cho mỗi xe) thành một vệt.
function spans(cues) {
  const out = [], open = new Map();
  for (const c of [...cues].sort((a, b) => a.t - b.t)) {
    if (!LOOPS.has(c.kind)) { out.push(c); continue; }
    const dur = Math.max(.2, Number(c.seconds) || 1.25), key = c.kind + '|' + (c.kind === 'warbed' ? [c.rain, c.storm, c.water, c.place, c.tod].join(',') : Math.round(((Number(c.pan) || 0) + 1) * 2));
    const cur = open.get(key);
    if (cur && c.t <= cur.t + cur.seconds + .35) { cur.seconds = Math.max(cur.seconds, c.t + dur - cur.t); cur.gains.push(c.gain == null ? 1 : c.gain); cur.pans.push(Number(c.pan) || 0); continue; }
    const s = { ...c, seconds: dur, gains: [c.gain == null ? 1 : c.gain], pans: [Number(c.pan) || 0], span: true };
    open.set(key, s); out.push(s);
  }
  for (const s of out) if (s.span) { s.gain = s.gains.reduce((a, b) => a + b, 0) / s.gains.length; s.pan = s.pans.reduce((a, b) => a + b, 0) / s.pans.length; delete s.gains; delete s.pans; }
  return out.sort((a, b) => a.t - b.t);
}

// cues → Buffer WAV 16-bit stereo dài `total` giây. Trả về null nếu không có bản thu nào.
function render(cues, total, { rate = 24000, dir = DEFAULT_DIR, seed = 1, sceneAmbience = [] } = {}) {
  const bank = loadBank(dir);
  if (!Object.keys(bank).length && !sceneAmbience.length) return null;
  const clean = sceneAmbience.length ? (cues || []).filter(c => c.kind !== 'warbed') : (cues || []);
  const raw = [];
  for (const c of sceneAmbience) {
    if (c.kind === 'sceneAir' && !c.room) { const b = { ...c, kind:'warbed', gain: c.exposed ? .42 : .30 }; if (poolFor(bank,b)) { clean.push(b); continue; } }
    if (c.kind === 'sceneFoot' && clean.some(e => e.kind === 'steps' && Math.abs(e.t-c.t)<.24 && poolFor(bank,e))) continue;
    raw.push(c);
  }
  const n = Math.max(1, Math.ceil(total * rate)), L = new Float32Array(n), R = new Float32Array(n), rnd = rngOf(seed * 2654435761);
  const last = {};
  let emitted = false;
  for (const cue of raw) emitted = Ambient.renderFallback(cue,L,R,rate) || emitted;
  for (const cue of spans(clean)) {
    if (!(cue.t >= 0) || cue.t >= total) continue;
    const pool = poolFor(bank, cue);
    if (!pool) continue;
    emitted = true;
    let idx = Math.floor(rnd() * pool.list.length);
    if (pool.list.length > 1 && idx === last[pool.kind]) idx = (idx + 1) % pool.list.length;   // không phát cùng một bản hai lần liền
    last[pool.kind] = idx;
    const s = pool.list[idx], loop = LOOPS.has(cue.kind), lead = cue.kind === 'shell' && pool.kind !== 'shell' ? SHELL_LEAD : 0;
    const pitch = loop ? 1 + (rnd() - .5) * .06 : 1 + (rnd() - .5) * .12, step = s.rate / rate * pitch;
    const gain = (GAIN[cue.kind] ?? .5) * Math.max(0, Math.min(2, cue.gain == null ? 1 : Number(cue.gain) || 0)) * (.85 + rnd() * .3);
    const pan = Math.max(-1, Math.min(1, Number(cue.pan) || 0)), a = (pan + 1) * Math.PI / 4, gl = Math.cos(a) * 1.414, gr = Math.sin(a) * 1.414;
    const len = s.L.length, i0 = Math.floor((cue.t + lead) * rate);
    const outLen = loop ? Math.floor(Math.min(cue.seconds, total - cue.t) * rate) : Math.floor(len / step);
    const fadeIn = loop ? Math.floor(.25 * rate) : 0, fadeOut = Math.floor((loop ? .4 : .05) * rate);
    const xf = Math.min(Math.floor(len * .15), Math.floor(.3 * s.rate));   // nối mềm khi lặp
    let pos = loop ? rnd() * Math.max(1, len - xf) : 0;
    for (let i = 0; i < outLen && i0 + i < n; i++, pos += step) {
      let v, w;
      if (loop) {   // chu kỳ P = len - xf; đoạn đầu [0, xf) trộn với đuôi [P, len) nên vòng lặp không có chỗ nối
        const P = Math.max(2, len - xf), q = pos % P, j = Math.floor(q), f = q - j, at = (A, x) => A[Math.min(len - 1, x)];
        v = at(s.L, j) * (1 - f) + at(s.L, j + 1) * f; w = at(s.R, j) * (1 - f) + at(s.R, j + 1) * f;
        if (xf > 0 && q < xf) { const k = q / xf, jj = j + P; v = v * k + at(s.L, jj) * (1 - k); w = w * k + at(s.R, jj) * (1 - k); }
      } else {
        const j = Math.floor(pos), f = pos - j; if (j + 1 >= len) break;
        v = s.L[j] * (1 - f) + s.L[j + 1] * f; w = s.R[j] * (1 - f) + s.R[j + 1] * f;
      }
      let env = 1; if (i < fadeIn) env = i / fadeIn; if (outLen - i < fadeOut) env = Math.min(env, (outLen - i) / fadeOut);
      const m = (v + w) * .5, side = (v - w) * .5;   // giữ độ rộng stereo của bản thu, đặt tâm theo vị trí trên hình
      L[i0 + i] += (m * gl + side) * gain * env; R[i0 + i] += (m * gr - side) * gain * env;
    }
  }
  if (!emitted && sceneAmbience.length) return null;
  let peak = 0;
  for (let i = 0; i < n; i++) peak = Math.max(peak, Math.abs(L[i]), Math.abs(R[i]));
  const scale = peak > .89 ? .89 / peak : 1, out = Buffer.alloc(44 + n * 4);
  out.write('RIFF', 0); out.writeUInt32LE(36 + n * 4, 4); out.write('WAVEfmt ', 8); out.writeUInt32LE(16, 16); out.writeUInt16LE(1, 20); out.writeUInt16LE(2, 22);
  out.writeUInt32LE(rate, 24); out.writeUInt32LE(rate * 4, 28); out.writeUInt16LE(4, 32); out.writeUInt16LE(16, 34); out.write('data', 36); out.writeUInt32LE(n * 4, 40);
  for (let i = 0; i < n; i++) { out.writeInt16LE(Math.round(Math.max(-1, Math.min(1, L[i] * scale)) * 32767), 44 + i * 4); out.writeInt16LE(Math.round(Math.max(-1, Math.min(1, R[i] * scale)) * 32767), 46 + i * 4); }
  return out;
}

module.exports = { GUN_CLASS, candidates, render, loadBank, hasSamples, parseWav, spans, DEFAULT_DIR, GAIN };
