'use strict';
// Ảnh bìa tab «Chiến tranh 2D»: chọn khoảnh khắc và dựng dòng thời gian một khung cho bộ vẽ 2D (cận mặt người chính, nét mặt mạnh, không thẻ chữ).
// Khung này là ảnh tham chiếu kiểu vẽ gửi Muse, và là ảnh bìa dự phòng khi Muse không vẽ được.

const FACES = ['shout', 'scared', 'angry'];
const SIDES = ['right', 'left', 'right'];
const AIM = [0.62, 0.35, 0.85];   // gần cao trào trước, rồi đầu truyện, rồi đoạn kết

// Cảnh dùng được: có người dẫn truyện (ưu tiên «me»), không phải cảnh trong khoang xe hay bổ dọc.
function usable(sc) {
  const actors = Array.isArray(sc && sc.actors) ? sc.actors : [];
  if (!actors.length || !(sc.t1 > sc.t0) || /inside|cutaway/.test(String(sc.view || ''))) return null;
  const who = actors.find(a => a.id === 'me') || actors[0];
  return who && who.id ? who.id : null;
}

function pick(timeline, n = 3) {
  const scenes = Array.isArray(timeline && timeline.scenes) ? timeline.scenes : [];
  const all = scenes.map((sc, i) => ({ i, who: usable(sc) })).filter(x => x.who), mine = all.filter(x => x.who === 'me');
  const ok = mine.length >= Math.min(n, 2) ? mine : all;   // ảnh bìa là người chính của truyện; chỉ thiếu cảnh có người chính mới lấy người khác
  const out = [], used = new Set();
  for (let k = 0; k < n && ok.length; k++) {
    const want = AIM[k % AIM.length] * Math.max(1, scenes.length - 1);
    const free = ok.filter(x => !used.has(x.i)), list = free.length ? free : ok;
    const best = list.reduce((b, x) => Math.abs(x.i - want) < Math.abs(b.i - want) ? x : b, list[0]);
    used.add(best.i);
    out.push({ scene: best.i, who: best.who, face: FACES[k % FACES.length], side: SIDES[k % SIDES.length] });
  }
  return out;
}

function stillTimeline(timeline, p) {
  const fps = timeline.fps || 30, sc = timeline.scenes[p.scene];
  const frame = Math.max(0, Math.round(((sc.t0 + sc.t1) / 2) * fps));
  const scenes = timeline.scenes.map((s, i) => i === p.scene ? { ...s, explain: [], thumb: { who: p.who, face: p.face } } : s);
  return { ...timeline, look: 'toon', W: 1920, H: 1080, fps, scenes, frames: [frame], total: 0.5 / fps };
}

// Lời nhờ Muse vẽ TRỌN ảnh bìa (cảnh lẫn nhân vật) đúng kiểu hoạt hình 2D của video; ảnh tham chiếu là khung cận mặt người chính ở trên.
// App chỉ viết chữ ngắn lên trên, nên dặn chừa một bên và mép dưới trống, không có chữ.
const flat = v => String(v == null ? '' : v).replace(/[\r\n"]+/g, ' ').replace(/\s+/g, ' ').trim();
const ERA_TEXT = { vietnam: 'the Vietnam War, 1960s', ww2: 'World War II, 1940s', ww1: 'World War I, 1910s', korea: 'the Korean War, 1950s' };
const MOOD = { scared: 'wide-eyed fear and shock', shout: 'shouting with the mouth wide open, urgent and desperate', angry: 'fierce, furious determination', worry: 'deep worry and strain', grim: 'grim, exhausted resolve' };
const SAFE = 'Every character is an anonymous, generic cartoon soldier, not a likeness of any real person. No logos, brand names or trademarks.';
function coverPrompt({ title = '', hook = '', era = '', narration = '', subjects = [], face = 'shout', side = 'right' } = {}) {
  const about = flat(title).slice(0, 110), line = flat(hook).slice(0, 200), when = ERA_TEXT[era] || '', scene = flat(narration).slice(0, 220);
  const list = (Array.isArray(subjects) ? subjects : []).map(v => flat(v).slice(0, 40)).filter(Boolean).slice(0, 4).join(', ');
  const other = side === 'right' ? 'left' : 'right';
  return [
    'A YouTube thumbnail, horizontal 16:9 (1920x1080), drawn in EXACTLY the same flat 2D cartoon style as the reference image: soldiers with big round heads and small bodies, thick dark outlines, flat colors with simple soft shading, the same helmet, uniform, face and eye style. A 2D cartoon illustration, not a 3D render, not a photograph, not anime.',
    about ? `The video is "${about}".` : '',
    line ? `The story: ${line}` : '',
    when && `Period: ${when}.`,
    scene && `The moment: ${scene}`,
    `Foreground: the soldier from the reference image in an extreme close-up, head and shoulders, very large (his face fills about half the height of the picture), on the ${side} half of the frame, with an exaggerated, readable expression of ${MOOD[face] || MOOD.shout}. Keep his helmet markings and uniform as in the reference.`,
    `Background: a dramatic, simple cartoon battlefield of this story${list ? ` (${list})` : ''} with smoke, fire glow and strong light behind him, slightly blurred so he stands out. Bold, saturated colors, high contrast.`,
    `Keep the ${other} third and the bottom quarter simple and uncluttered (a short title is added there later).`,
    'No text, no letters, no numbers, no logos, no watermark. No gore, no blood.', SAFE
  ].filter(Boolean).join('\n');
}

module.exports = { pick, stillTimeline, coverPrompt, FACES };
