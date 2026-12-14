// Tab «Bản đồ lịch sử»: hiệu ứng âm thanh kiểu hoạt hình, TỰ TỔNG HỢP bằng mã (không dùng file âm thanh có bản quyền).
//   Nhận danh sách tín hiệu từ Plan.cuesOf (whoosh khi máy quay bay, tick khi số năm lăn, swell khi lãnh thổ mọc, pop khi mắt mở/ký hiệu hiện,
//   boom cho trận đánh, ding cho thủ đô, splash cho tàu, coin ở huy hiệu mới, tada ở màn kết) và trả về một file WAV 16-bit stereo dài bằng cả video.
const RATE = 32000;

function createVoice(rate) {
  let seed = 987654321;
  const rnd = () => (seed = (seed * 1664525 + 1013904223) >>> 0) / 2147483648 - 1;
  const TAU = Math.PI * 2, exp = Math.exp, sin = Math.sin;
  const bandNoise = (u, lo, hi, q = .35, state = { low: 0, band: 0 }) => {
    const fc = lo + (hi - lo) * u, f = 2 * sin(Math.PI * Math.min(fc, rate * .2) / rate), x = rnd();
    const high = x - state.low - q * state.band; state.band += f * high; state.low += f * state.band; return state.band;
  };
  // Mỗi âm: fn(t giây, u 0..1, state) → mẫu mono; dur giây; pan -1..1 (số hoặc hàm của u); gain.
  return {
    whoosh: () => { const st = { low: 0, band: 0 }; return { dur: .95, gain: .24, pan: u => -.6 + 1.2 * u, fn: (t, u) => bandNoise(Math.pow(u, 1.4), 260, 3200, .35, st) * Math.pow(sin(Math.PI * u), 1.6) * 3.2 }; },
    tick: () => ({ dur: .02, gain: .39, pan: 0, fn: t => sin(TAU * 2600 * t) * exp(-t * 650) }),
    swell: () => { const st = { low: 0, band: 0 }; return { dur: .9, gain: .28, pan: 0, fn: (t, u) => bandNoise(u, 500, 1900, .7, st) * Math.pow(u, 2) * (1 - Math.pow(u, 6)) * 3 }; },
    pop: () => ({ dur: .22, gain: .97, pan: 0, fn: t => sin(TAU * 480 * (exp(t * 17) - 1) / 17) * exp(-t * 30) }),
    ding: () => ({ dur: 1.2, gain: .62, pan: 0, fn: t => (sin(TAU * 1318.5 * t) * exp(-t * 4.5) + .45 * sin(TAU * 1975.5 * t) * exp(-t * 6.5) + .2 * sin(TAU * 2637 * t) * exp(-t * 9)) }),
    coin: () => ({ dur: 1, gain: .8, pan: 0, fn: t => (t < .08 ? sin(TAU * 987.8 * t) * exp(-t * 14) : sin(TAU * 1318.5 * (t - .08)) * exp(-(t - .08) * 5) + .35 * sin(TAU * 2637 * (t - .08)) * exp(-(t - .08) * 8)) }),
    boom: () => { const st = { low: 0, band: 0 }; return { dur: 1.5, gain: 1.5, pan: 0, fn: t => sin(TAU * (46 + 120 * exp(-t * 7) * 1) * t) * exp(-t * 3) * .9 + bandNoise(.05 + .1 * exp(-t * 6), 80, 900, .9, st) * exp(-t * 7) * 1.8 }; },
    splash: () => { const st = { low: 0, band: 0 }; return { dur: .6, gain: .14, pan: 0, fn: t => bandNoise(.6, 1800, 6500, .5, st) * exp(-t * 9) * 3 + (t > .1 ? sin(TAU * 640 * (exp((t - .1) * 15) - 1) / 15) * exp(-(t - .1) * 26) * .45 : 0) }; },
    bam: () => { const st = { low: 0, band: 0 }; return { dur: .4, gain: .6, pan: 0, fn: t => sin(TAU * (180 + 520 * exp(-t * 22)) * t) * exp(-t * 11) + bandNoise(.4, 400, 3000, .6, st) * exp(-t * 28) * 1.5 }; },
    // Hiệu ứng theo cảnh của tab «So sánh song song»: gõ cửa, chuông báo điện thoại, chuông ngân (vui), bước chân, gõ phím.
    knock: () => ({ dur: .5, gain: .7, pan: 0, fn: t => { const hit = (x, f) => x < 0 ? 0 : (sin(TAU * f * x) * .8 + sin(TAU * f * 2.1 * x) * .25) * exp(-x * 38) * Math.min(1, x / .002); return hit(t, 170) + hit(t - .17, 160) + .6 * hit(t - .36, 150); } }),
    notify: () => ({ dur: .8, gain: .5, pan: 0, fn: t => { const tone = (x, f) => x < 0 ? 0 : sin(TAU * f * x) * exp(-x * 7) * Math.min(1, x / .004); return tone(t, 880) + .85 * tone(t - .13, 1318.5) + .15 * tone(t, 1760); } }),
    chime: () => ({ dur: 1.6, gain: .55, pan: 0, fn: t => { let v = 0; [[523.25, 0], [659.25, .11], [783.99, .22], [1046.5, .33]].forEach(([f, at]) => { const x = t - at; if (x < 0) return; v += (sin(TAU * f * x) + .3 * sin(TAU * 2 * f * x)) * exp(-x * 3.2) * Math.min(1, x / .004); }); return v * .45; } }),
    steps: () => { const st = { low: 0, band: 0 }; return { dur: 1.5, gain: .6, pan: 0, fn: t => { let v = 0; for (let i = 0; i < 4; i++) { const x = t - i * .36; if (x >= 0) v += (bandNoise(.06, 90, 420, .6, st) * 2.2 + sin(TAU * 78 * x) * .6) * exp(-x * 26) * Math.min(1, x / .003) * (i % 2 ? .8 : 1); } return v; } }; },
    typing: () => ({ dur: 1.3, gain: .45, pan: 0, fn: t => { let v = 0; [0, .13, .21, .38, .47, .55, .74, .83, .98, 1.07].forEach((at, i) => { const x = t - at; if (x >= 0) v += sin(TAU * (1900 + (i % 3) * 260) * x) * exp(-x * 380); }); return v; } }),
    cup: () => ({dur:.24,gain:.30,pan:0,fn:t=>(sin(TAU*753*t)*exp(-30*t)+.48*sin(TAU*1592*t)*exp(-27*t))*Math.min(1,t/.005)}),
    setdown: () => { const st={low:0,band:0}; return {dur:.25,gain:.25,pan:0,fn:t=>(sin(TAU*97*t)*.55+bandNoise(.1,100,650,.65,st))*exp(-t*34)*Math.min(1,t/.004)}; },
    room: cue => {
      const st={low:0,band:0}, loc=cue.place, dur=Math.min(42,Math.max(1,Number(cue.seconds)||1));
      const outside=['porch','park','street','lakeside','garden','market'].includes(loc);
      const busy=['market','street','train'].includes(loc);
      return {dur,gain:outside?.068:.053,pan:0,fn:(t,u)=>{
        const amp=Math.min(1,t/.35,(dur-t)/.42), drift=.84+.16*sin(TAU*.29*t);
        return amp * ((1.2*bandNoise(.3,busy?145:70,outside?680:280,.66,st))*drift + (busy?.096*sin(TAU*(loc==='train'?45:57)*t):0));
      }};
    },
    // Truyện chiến tranh: tiếng súng trường gần, tiếng súng xa, đạn pháo (hú rồi nổ), nền gió / côn trùng / mưa. Tự tổng hợp, không dùng mẫu thu âm.
    rifle: () => { const s1 = { low: 0, band: 0 }, s2 = { low: 0, band: 0 }; return { dur: 1.7, gain: .62, pan: 0, fn: t =>
      bandNoise(.7, 1400, 7600, .5, s1) * exp(-t * 95) * 2.3 + sin(TAU * (55 + 110 * exp(-t * 20)) * t) * exp(-t * 24) * 1.1 + bandNoise(.2, 180, 1500, .7, s2) * exp(-t * 4.2) * .32 * Math.min(1, t / .03) }; },
    farGun: () => { const s1 = { low: 0, band: 0 }, s2 = { low: 0, band: 0 }; return { dur: 2.6, gain: .30, pan: 0, fn: t =>
      bandNoise(.5, 260, 1700, .6, s1) * exp(-t * 30) * 2.2 * Math.min(1, t / .006) + sin(TAU * (48 + 60 * exp(-t * 12)) * t) * exp(-t * 11) * .8 + bandNoise(.1, 90, 700, .8, s2) * exp(-t * 2.2) * .28 * Math.min(1, t / .06) }; },
    shell: () => { const s1 = { low: 0, band: 0 }, s2 = { low: 0, band: 0 }; return { dur: 3.6, gain: .95, pan: 0, fn: t => {
      const w = t < .85 ? sin(TAU * (2400 * t - 1900 * t * t / (2 * .85))) * Math.pow(t / .85, 2.2) * .26 + bandNoise(.6, 1500, 4200, .4, s1) * Math.pow(t / .85, 3) * .45 : 0;
      const x = t - .85, b = x >= 0 ? (sin(TAU * (44 + 130 * exp(-x * 7)) * x) * exp(-x * 2.4) * 1.0 + bandNoise(.1, 70, 1000, .9, s2) * exp(-x * 3.2) * .9) * Math.min(1, x / .004) : 0;
      return w + b; } }; },
    warbed: cue => {
      const st = { low: 0, band: 0 }, s3 = { low: 0, band: 0 }, s4 = { low: 0, band: 0 }, dur = Math.min(42, Math.max(1, Number(cue.seconds) || 1)), ph = Number(cue.phase) || 0;
      const night = cue.tod === 'night', jungle = cue.place === 'jungle', rain = !!cue.rain;
      return { dur, gain: .075, pan: 0, fn: t => {
        const amp = Math.min(1, t / .5, (dur - t) / .6), gust = .55 + .45 * sin(TAU * .11 * t + ph) * sin(TAU * .037 * t + ph * 2);
        let v = 1.25 * bandNoise(.25, 55, 430, .7, st) * gust;
        if (night) v += .05 * sin(TAU * 4300 * t) * (sin(TAU * 31 * t) > 0 ? 1 : 0) * (sin(TAU * .37 * t + ph) > .15 ? 1 : 0);
        if (jungle) v += .035 * sin(TAU * (5200 + 300 * sin(TAU * .5 * t)) * t) * (.5 + .5 * sin(TAU * 8.7 * t));
        if (rain) v += bandNoise(.6, 1700, 7200, .3, s3) * (cue.storm ? .7 : .42);
        if (cue.water) v += 1.1 * bandNoise(.3, 120, 900, .55, s4) * (.35 + .65 * Math.pow(.5 + .5 * sin(TAU * .13 * t + ph), 3));   // sóng vỗ / nước chảy: ồ ồ theo nhịp sóng
        return amp * v; } };
    },
    // Tiếng máy móc và chiến trường thêm cho Live3D (mỗi đoạn ~1,25 s, Live3D gửi mỗi giây một đoạn cho mỗi xe đang hiện: ghép lại thành tiếng chạy liền).
    engine: cue => { const st = { low: 0, band: 0 }, s2 = { low: 0, band: 0 }, dur = Number(cue.seconds) || 1.25; return { dur, gain: .55, pan: 0, fn: t => {   // xe tăng: máy diesel trầm + xích sắt lách cách
      const amp = Math.min(1, t / .15, (dur - t) / .15), f0 = 31 + 3 * sin(TAU * .7 * t);
      const motor = (sin(TAU * f0 * t) + .55 * sin(TAU * f0 * 2 * t + 1) + .3 * sin(TAU * f0 * 3.02 * t)) * (.7 + .3 * (sin(TAU * f0 / 4 * t) > 0 ? 1 : 0));
      const clank = (t * 7.3) % 1 < .07 ? bandNoise(.6, 1800, 5200, .35, s2) * 1.5 : 0;
      return amp * (motor * .55 + bandNoise(.2, 60, 400, .6, st) * .9 + clank * .5); } }; },
    truck: cue => { const st = { low: 0, band: 0 }, dur = Number(cue.seconds) || 1.25; return { dur, gain: .3, pan: 0, fn: t => { const amp = Math.min(1, t / .15, (dur - t) / .15), f0 = 46 + 4 * sin(TAU * .5 * t); return amp * ((sin(TAU * f0 * t) + .4 * sin(TAU * f0 * 2 * t)) * .5 + bandNoise(.25, 90, 700, .6, st) * .8); } }; },
    plane: cue => { const st = { low: 0, band: 0 }, dur = Number(cue.seconds) || 1.25; return { dur, gain: .4, pan: 0, fn: t => {   // máy bay cánh quạt: tiếng ù của động cơ piston + gió
      const amp = Math.min(1, t / .2, (dur - t) / .2), f0 = 88 + 6 * sin(TAU * .3 * t);
      return amp * ((sin(TAU * f0 * t) + .6 * sin(TAU * f0 * 2 * t) + .35 * sin(TAU * f0 * 3 * t)) * (.75 + .25 * sin(TAU * 21 * t)) * .45 + bandNoise(.35, 200, 2400, .5, st) * .7); } }; },
    boat: cue => { const st = { low: 0, band: 0 }, s2 = { low: 0, band: 0 }, dur = Number(cue.seconds) || 1.25; return { dur, gain: .3, pan: 0, fn: t => {   // xuồng máy: máy nổ phành phạch + nước rẽ
      const amp = Math.min(1, t / .15, (dur - t) / .15), f0 = 38; return amp * ((sin(TAU * f0 * t) + .5 * sin(TAU * f0 * 2 * t)) * ((t * 9) % 1 < .45 ? 1 : .4) * .5 + bandNoise(.5, 600, 3200, .4, s2) * .6 + bandNoise(.2, 80, 500, .6, st) * .4); } }; },
    oars: cue => { const st = { low: 0, band: 0 }, dur = Number(cue.seconds) || 1.25; return { dur, gain: .3, pan: 0, fn: t => { const ph = (t * .9) % 1; return Math.min(1, t / .1, (dur - t) / .1) * bandNoise(.55, 500, 3500, .45, st) * (ph < .25 ? Math.sin(Math.PI * ph / .25) * 1.6 : .15); } }; },   // chèo thuyền: tiếng nước khua theo nhịp chèo
    mg: () => { const s1 = { low: 0, band: 0 }; return { dur: .55, gain: .5, pan: 0, fn: t => { let v = 0; for (let i = 0; i < 6; i++) { const x = t - i * .075; if (x >= 0) v += bandNoise(.7, 1200, 6800, .5, s1) * exp(-x * 120) * 2 + sin(TAU * (60 + 90 * exp(-x * 25)) * x) * exp(-x * 30) * .7; } return v; } }; },   // súng máy: loạt 6 phát
    cannon: () => { const s1 = { low: 0, band: 0 }, s2 = { low: 0, band: 0 }; return { dur: 2.4, gain: 1.2, pan: 0, fn: t => bandNoise(.6, 900, 5000, .5, s1) * exp(-t * 60) * 2.5 + sin(TAU * (38 + 140 * exp(-t * 9)) * t) * exp(-t * 3.2) * 1.1 + bandNoise(.08, 60, 600, .85, s2) * exp(-t * 2.6) * .7 * Math.min(1, t / .02) }; },   // pháo xe tăng: nổ đanh + vang dài
    thud: () => { const st = { low: 0, band: 0 }; return { dur: .3, gain: .45, pan: 0, fn: t => (sin(TAU * 70 * t) * .8 + bandNoise(.1, 80, 600, .7, st)) * exp(-t * 22) * Math.min(1, t / .003) }; },
    hit: () => { const st = { low: 0, band: 0 }; return { dur: .2, gain: .35, pan: 0, fn: t => bandNoise(.5, 700, 4000, .5, st) * exp(-t * 45) * 1.6 }; },
    thunder: () => { const s1 = { low: 0, band: 0 }, s2 = { low: 0, band: 0 }; return { dur: 4.5, gain: .9, pan: 0, fn: t => bandNoise(.5, 800, 5000, .5, s1) * exp(-t * 18) * 1.4 * Math.min(1, t / .01) + bandNoise(.05, 30, 260, .9, s2) * exp(-t * .9) * (.6 + .4 * sin(TAU * 2.3 * t) * sin(TAU * .7 * t)) * 1.6 * Math.min(1, t / .25) }; },   // sấm: tiếng nổ giòn rồi ầm ì kéo dài
    // Editing marks for the split-screen UI. Original synth voices, no recorded effects.
    splitReveal: () => { const st={low:0,band:0}; return {dur:.46,gain:.26,pan:u=>(2*u-1)*.48,fn:(t,u)=>bandNoise(u,240,3900,.63,st)*sin(Math.PI*u)**1.6*2.2}; },
    sceneSwipe: () => { const st={low:0,band:0}; return {dur:.31,gain:.23,pan:0,fn:(t,u)=>bandNoise(u,240,2200,.74,st)*sin(Math.PI*u)**1.6*2.0}; },
    captionTap: () => ({dur:.16,gain:.20,pan:0,fn:t=>sin(TAU*(485*t+580*t*t))*exp(-t*45)*Math.min(1,t/.003)}),
    meterPulse: () => ({dur:.13,gain:.21,pan:0,fn:t=>(sin(TAU*600*t)+.24*sin(TAU*1140*t))*exp(-t*47)*Math.min(1,t/.004)}),
    meterRise: () => ({dur:.43,gain:.27,pan:0,fn:t=>{const x=Math.max(0,t-.085);return sin(TAU*520*t)*Math.min(1,t/.005)*exp(-t*14)+.6*sin(TAU*740*x)*Math.min(1,x/.008)*exp(-x*10);}}),
    meterDrop: () => ({dur:.38,gain:.32,pan:0,fn:t=>(sin(TAU*(395*t-250*t*t))+.5*sin(TAU*(160*t-75*t*t)))*exp(-t*8)*Math.min(1,t/.006)}),
    specOpen: () => { const st={low:0,band:0}; return {dur:.34,gain:.27,pan:0,fn:(t,u)=>{const x=Math.max(0,t-.08);return bandNoise(u,370,2900,.66,st)*sin(Math.PI*u)**2*1.65+sin(TAU*845*x)*Math.min(1,x/.008)*exp(-x*14)*.35;}}; },
    scanTick: () => ({dur:.10,gain:.20,pan:0,fn:t=>(sin(TAU*1220*t)+.24*sin(TAU*1810*t))*exp(-t*58)*Math.min(1,t/.0025)}),
    specConfirm: () => ({dur:.57,gain:.29,pan:0,fn:t=>{const x=Math.max(0,t-.09);return (.58*sin(TAU*640*t)*Math.min(1,t/.004)*exp(-t*11)+sin(TAU*1015*x)*Math.min(1,x/.005)*exp(-x*8)*.55);}}),
    equalChime: () => ({dur:.41,gain:.23,pan:0,fn:t=>(sin(TAU*550*t)+.40*sin(TAU*825*t))*Math.min(1,t/.006)*exp(-t*12)*.62}),
    resolveCard: () => ({dur:1.0,gain:.25,pan:0,fn:t=>[349.23,523.25,698.46].reduce((y,f,i)=>{const x=t-i*.1;return x<0?y:y+sin(TAU*f*x)*exp(-x*5.5)*Math.min(1,x/.011)*.36;},0)}),
    tada: () => ({ dur: 1.9, gain: .87, pan: 0, fn: t => {
      let v = 0;
      [[523.25, 0], [659.25, .1], [783.99, .2], [1046.5, .3]].forEach(([f, at], i) => { const x = t - at; if (x < 0) return; const e = exp(-x * (i === 3 ? 1.6 : 4.5)); v += (sin(TAU * f * x) + .5 * sin(TAU * f * 2 * x) + .2 * sin(TAU * f * 3 * x)) * e * .45; });
      return v;
    } })
  };
}

// cues: [{ t, kind, gain? }]; total: giây. Trả về Buffer WAV.
function synth(cues, total, { rate = RATE } = {}) {
  const n = Math.max(1, Math.ceil(total * rate)), L = new Float32Array(n), R = new Float32Array(n), voices = createVoice(rate);
  const kinds = { sticker: 'bam' };
  for (const cue of cues || []) {
    const kind=Object.hasOwn(kinds,cue.kind)?kinds[cue.kind]:cue.kind;
    const make = Object.hasOwn(voices,kind)?voices[kind]:null;
    if (!make || !(cue.t >= 0)) continue;
    const v = make(cue), i0 = Math.floor(cue.t * rate), len = Math.floor(v.dur * rate), gain = v.gain * (cue.gain == null ? 1 : cue.gain);
    for (let i = 0; i < len && i0 + i < n; i++) {
      const u = i / len, s = v.fn(i / rate, u) * gain, p = cue.pan != null ? cue.pan : typeof v.pan === 'function' ? v.pan(u) : v.pan, a = (p + 1) * Math.PI / 4;
      L[i0 + i] += s * Math.cos(a) * 1.414; R[i0 + i] += s * Math.sin(a) * 1.414;
    }
  }
  let peak = 0;
  for (let i = 0; i < n; i++) { const m = Math.max(Math.abs(L[i]), Math.abs(R[i])); if (m > peak) peak = m; }
  const scale = peak > .85 ? .85 / peak : 1, out = Buffer.alloc(44 + n * 4);
  out.write('RIFF', 0); out.writeUInt32LE(36 + n * 4, 4); out.write('WAVEfmt ', 8); out.writeUInt32LE(16, 16); out.writeUInt16LE(1, 20); out.writeUInt16LE(2, 22);
  out.writeUInt32LE(rate, 24); out.writeUInt32LE(rate * 4, 28); out.writeUInt16LE(4, 32); out.writeUInt16LE(16, 34); out.write('data', 36); out.writeUInt32LE(n * 4, 40);
  for (let i = 0; i < n; i++) {
    const l = Math.max(-1, Math.min(1, L[i] * scale)), r = Math.max(-1, Math.min(1, R[i] * scale));
    out.writeInt16LE(Math.round(l * 32767), 44 + i * 4); out.writeInt16LE(Math.round(r * 32767), 46 + i * 4);
  }
  return out;
}

module.exports = { synth, RATE };
