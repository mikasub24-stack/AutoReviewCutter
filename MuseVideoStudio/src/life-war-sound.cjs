// Tiếng động cho truyện chiến tranh, ĐỒNG BỘ với hình: lượt bắn của từng người lính, đạn pháo nổ, tiếng súng xa, gió / côn trùng / mưa, bước chân.
// Hai thứ cần khớp với bộ vẽ Blender được tính ở đây rồi ghi vào dòng thời gian: fireShift của từng người lính (độ lệch chu kỳ bắn) và fxTimes (giờ pháo nổ).
// Tiếng phát ra là BẢN THU THẬT trong assets/sfx (war-sfx-samples.cjs). Không còn tiếng tự tổng hợp nào cho truyện chiến tranh.
const Samples = require('./war-sfx-samples.cjs');

const hash = s => { let h = 2166136261; for (const c of String(s)) h = Math.imul(h ^ c.charCodeAt(0), 16777619); return h >>> 0; };
const rngOf = seed => { let s = seed >>> 0 || 1; return () => (s = (Math.imul(s, 1664525) + 1013904223) >>> 0) / 4294967296; };
const rainy = w => /rain|drizzle|storm|downpour|monsoon|shower|wet/i.test(String(w || ''));
const FIRE_PERIOD = 1.9, FIRE_SHOTS = [0, .2, .4];   // giống HumanActor.fire_clock trong life-human.py
const FIRE_POSES = ['fire_rifle', 'kneel_fire', 'prone_fire', 'run_fire'];   // các tư thế bắn (FIRES trong life-blender.py)
const STEP_POSES = ['run_rifle', 'run_fire', 'crouch_run', 'creep'];   // chạy, đi khom: có tiếng bước chân như đi bộ
const SHELL_LEAD = .85;                              // tiếng hú trước khi nổ (giống voice «shell» trong maphist-sfx.cjs)

const fireShiftOf = (timeline, id) => (hash(`${timeline.visualSeed}|${id}`) % 11) * .17;

// Ghi vào dòng thời gian những giá trị bộ vẽ cần để khớp tiếng: gọi trước khi chạy Blender.
function assignWarFx(timeline) {
  timeline.scenes.forEach((sc, i) => {
    for (const a of sc.actors || []) a.fireShift = fireShiftOf(timeline, a.id);
    if (sc.fx === 'shelling') {
      const dur = sc.t1 - sc.t0, n = Math.max(2, Math.min(5, Math.floor(dur / 3.2))), rnd = rngOf(hash(`${timeline.visualSeed}|shell|${i}`));
      sc.fxTimes = Array.from({ length: n }, (_, b) => +((b + .15 + rnd() * .65) / n * dur * .93).toFixed(3));
    }
  });
  return timeline;
}

function warCues(timeline) {
  const cues = [];
  timeline.scenes.forEach((sc, i) => {
    const dur = sc.t1 - sc.t0, rnd = rngOf(hash(`${timeline.visualSeed}|snd|${i}`));
    // nền: gió (+ côn trùng ban đêm / trong rừng, mưa), mỗi đoạn ≤ 38 giây, chồng nhẹ để không đứt
    for (let t = 0, k = 0; t < dur; t += 37.5, k++) cues.push({ t: sc.t0 + t, kind: 'warbed', seconds: Math.min(38, dur - t + .6), tod: sc.tod, place: sc.place, rain: rainy(sc.war?.weather || timeline.weather), storm: /storm/i.test(String(sc.war?.weather || '')), phase: rnd() * 6.28, gain: 1 });
    // lượt bắn của từng người lính (cùng công thức với fire_clock)
    for (const a of sc.actors || []) {
      const shift = a.fireShift ?? fireShiftOf(timeline, a.id), pan = ((hash(a.id) % 7) - 3) / 8;
      a.keys.forEach((k, j) => {
        if (!FIRE_POSES.includes(k.pose)) return;
        const start = k.f * dur, end = (a.keys[j + 1]?.f ?? 1) * dur;
        for (let c = Math.floor((start + shift) / FIRE_PERIOD) - 1; c * FIRE_PERIOD - shift < end; c++)
          for (const s of FIRE_SHOTS) { const ts = c * FIRE_PERIOD - shift + s; if (ts >= start && ts < end) cues.push({ t: sc.t0 + ts, kind: 'rifle', pan, gain: .85 + .15 * ((c + Math.round(s * 5)) % 3 === 0 ? 1 : 0) }); }
      });
      // bước chân khi đi sang chỗ khác
      a.keys.forEach((k, j) => {
        if (!j || !(/^walk/.test(k.pose) || STEP_POSES.includes(k.pose)) || k.at === a.keys[j - 1].at) return;
        const start = k.f * dur, end = Math.min((a.keys[j + 1]?.f ?? 1) * dur, start + 3.5);
        for (let t = start; t < end - .3; t += 1.44) cues.push({ t: sc.t0 + t, kind: 'steps', gain: .42, pan });
      });
    }
    if (sc.fx === 'shelling') for (const tb of sc.fxTimes || []) cues.push({ t: Math.max(0, sc.t0 + tb - SHELL_LEAD), kind: 'shell', gain: 1, pan: (rnd() - .5) * .8 });
    if (sc.fx === 'gunfire') {
      for (let t = 1 + rnd() * 2; t < dur - .5; t += 2.4 + rnd() * 3.4) {
        const n = 2 + Math.floor(rnd() * 4), pan = (rnd() - .5) * 1.6;
        for (let q = 0; q < n; q++) cues.push({ t: sc.t0 + t + q * (.14 + rnd() * .22), kind: 'farGun', pan, gain: .6 + rnd() * .6 });
      }
    }
  });
  return cues;
}

// Live3D gửi kèm danh sách sự kiện âm thanh đúng giờ trên hình (súng, súng máy, pháo xe tăng, nổ, bước chân, động cơ xe tăng / xe tải / máy bay / xuồng, chèo, nền gió-mưa-sóng).
// Cảnh nào có sự kiện Live3D thì dùng sự kiện đó thay cho công thức đoán (công thức viết cho Blender); cảnh không có thì giữ công thức. Mưa giông thêm tiếng sấm.
const LIVE_KINDS = new Set(['rifle', 'mg', 'cannon', 'boom', 'shell', 'farGun', 'steps', 'thud', 'hit', 'warbed', 'engine', 'truck', 'plane', 'boat', 'oars', 'thunder', 'bomb', 'dive', 'tracks', 'radio', 'arrow', 'javelin', 'hoof', 'shout', 'grunt', 'clash', 'swish', 'arrowhit', 'spearhit', 'fire']);
function liveCues(timeline, events, coveredScenes = []) {
  const covered = new Set(coveredScenes);
  const background = new Set(['farGun', 'shell', 'warbed', 'engine', 'truck', 'plane', 'boat', 'thunder']);
  const ev = (events || []).filter(e => e && LIVE_KINDS.has(e.kind) && e.t >= 0 && e.t < timeline.total);
  if (!ev.length && !covered.size) return warCues(timeline);
  const inScene = (sc, t) => t >= sc.t0 - .01 && t < sc.t1;
  const formula = warCues(timeline), cues = [];
  timeline.scenes.forEach((sc, i) => {
    const mine = ev.filter(e => inScene(sc, e.t));
    if (!mine.length) { if (!covered.has(i)) cues.push(...formula.filter(c => inScene(sc, c.t))); return; }
    const seen = new Set();
    for (const e of mine) {
      const key = JSON.stringify([e.kind, e.t, e.pan]);
      if (covered.has(i) && seen.has(key)) continue;
      seen.add(key);
      const pan = Math.max(-1, Math.min(1, Number(e.pan) || 0));
      let gain = Math.max(0, Math.min(2, e.gain == null ? 1 : Number(e.gain) || 0));
      // Keep the timestamp of recorded visual cues. Only lower the background
      // where it would mask narration; do not move or synthesize foreground cues.
      if (covered.has(i) && background.has(e.kind) && (sc.captions || []).some(c => e.t < c.t1 && e.t + Math.max(.25, Number(e.seconds)||0) >= c.t0)) gain *= .5;
      cues.push({ ...e, pan, gain });
    }
    if (!mine.some(e => e.kind === 'warbed')) cues.push(...formula.filter(c => c.kind === 'warbed' && inScene(sc, c.t)));
    if (/storm/i.test(String(sc.war?.weather || ''))) { const rnd = rngOf(hash(`${timeline.visualSeed}|thunder|${i}`)); for (let t = 1 + rnd() * 3; t < sc.t1 - sc.t0 - 1; t += 6 + rnd() * 7) cues.push({ t: sc.t0 + t, kind: 'thunder', pan: (rnd() - .5) * 1.2, gain: .6 + rnd() * .5 }); }
  });
  return cues.sort((a, b) => a.t - b.t);
}

// Live3D ghi giờ sự kiện theo KHUNG HÌNH (15 khung/giây = lưới 66,7 ms): nhiều lính bắn trong cùng một khung thì cùng một giờ, cả loạt dội vào một điểm rồi im tới khung sau — nghe thành tiếng "pẹt pẹt" nhịp 15 Hz thay vì tiếng súng.
// Gỡ lưới đó (rải mỗi phát lệch ngẫu nhiên-nhưng-cố-định trong đúng một khung, không bao giờ lùi trước giờ thật) và giới hạn mật độ: tai chỉ phân biệt được cỡ mười mấy phát một giây, hơn nữa chỉ thành tiếng ù đặc.
const IMPULSE = new Set(['rifle', 'mg', 'cannon', 'boom', 'hit', 'thud', 'steps', 'clash', 'arrowhit', 'spearhit', 'bomb', 'farGun', 'arrow', 'javelin']);
const SHOT_CAP = { rifle: 16, mg: 10, farGun: 8 };   // số phát tối đa trong mọi khoảng 1 giây, theo loại
function spreadImpulses(cues, { fps = 15, seed = 1, cap = SHOT_CAP } = {}) {
  const frame = 1 / Math.max(1, Number(fps) || 15), nth = new Map(), out = [];
  for (const c of cues) {
    if (!IMPULSE.has(c.kind)) { out.push(c); continue; }
    const k = c.kind + '|' + c.t, n = nth.get(k) || 0; nth.set(k, n + 1);
    const u = (hash(`${seed}|${k}|${c.pan}|${n}`) % 100000) / 100000;   // 0..1, cố định cho cùng một sự kiện
    out.push({ ...c, t: c.t + u * frame });
  }
  out.sort((a, b) => a.t - b.t);
  const window = {}, drop = new Set();
  out.forEach((c, i) => {
    const lim = cap[c.kind]; if (!lim) return;
    const w = (window[c.kind] = (window[c.kind] || []).filter(j => out[j].t > c.t - 1));
    if (w.length < lim) { w.push(i); return; }
    let q = w[0]; for (const j of w) if ((out[j].gain ?? 1) < (out[q].gain ?? 1)) q = j;   // đầy: phát nhỏ nhất trong khoảng giây này nhường chỗ cho phát to hơn rõ rệt
    if ((c.gain ?? 1) > (out[q].gain ?? 1) * 1.25) { drop.add(q); w.splice(w.indexOf(q), 1, i); } else drop.add(i);
  });
  return out.filter((_, i) => !drop.has(i));
}

// Tiếng động chiến tranh: bản thu thật trong assets/sfx đặt đúng giờ từng sự kiện. Không có bộ bản thu thì trả về null (video không có lớp tiếng động), không tổng hợp.
function warSound(timeline, rate = 24000, { events, coveredScenes, dir, sceneAmbience, fps } = {}) {
  const live = !!(events?.length || coveredScenes?.length);
  let cues = live ? liveCues(timeline, events, coveredScenes) : warCues(timeline);
  if (live) cues = spreadImpulses(cues, { fps, seed: hash(String(timeline.visualSeed || 1)) });
  return Samples.render(cues, timeline.total, { rate, dir, seed: hash(String(timeline.visualSeed || 1)), sceneAmbience });
}

module.exports = { Samples, assignWarFx, warCues, liveCues, spreadImpulses, warSound, fireShiftOf, rainy, FIRE_PERIOD, FIRE_SHOTS, SHELL_LEAD, FIRE_POSES, STEP_POSES };
