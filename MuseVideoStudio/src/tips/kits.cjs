'use strict';
// Bộ cảnh làm sẵn cho tab «Mẹo mộc 3D»: mỗi bộ là một mẹo thật (như video 10 mẹo hôm 26/12) có bối cảnh,
// các thao tác đã tính đúng hình học và thành phẩm nhìn thấy được. Muse chọn bộ, số đo và viết lời đọc cho từng nhịp;
// app dựng ra các tấm gỗ và bước thao tác mà bộ vẽ hiểu (plan.js).
// Toạ độ: mm. Trên mặt tường / bàn: X sang phải, Z về phía người xem (trên màn hình, -Z là lên trên).

const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const num = (v, d, a, b) => { const n = Number(v); return Number.isFinite(n) ? clamp(Math.round(n), a, b) : d; };
const text = (v, max) => String(v == null ? '' : v).replace(/[*_`#]+/g, '').replace(/\s+/g, ' ').trim().slice(0, max);
const cm = mm => `${Math.round(mm) / 10} cm`.replace('.0 ', ' ');

// Tìm vị trí (cx, cz, góc xoay) để đa giác của tấm (toạ độ u, v trong hệ tấm dài L, rộng W) nằm đúng lên đa giác đích (X, Z).
function poseFor(L, W, poly, target) {
  for (const angle of [0, Math.PI / 2, -Math.PI / 2, Math.PI]) {
    const c = Math.cos(angle), s = Math.sin(angle);
    const rot = ([u, v]) => { const lx = u - L / 2, lz = -(v - W / 2); return [lx * c + lz * s, -lx * s + lz * c]; };
    for (const t0 of target) {
      const r0 = rot(poly[0]), cx = t0[0] - r0[0], cz = t0[1] - r0[1];
      const ok = poly.every(q => { const r = rot(q); return target.some(t => Math.hypot(t[0] - cx - r[0], t[1] - cz - r[1]) < 0.6); });
      if (ok) return { cx, cz, angle };
    }
  }
  throw Error('kit pieces do not fit their place');
}

// ---------- 1. nẹp chạy vòng qua hộp ống (giống clip mẫu) ----------
const trimBox = {
  id: 'trim-box',
  shows: 'A trim strip with inlay lines runs along the wall into a boxed-in pipe. Four 45° cuts turn the same strip into five pieces that wrap around the box, with no offcut.',
  numbers: { box_width: [140, 300, 200, 'width of the box, mm'], box_rise: [50, 160, 80, 'how far the box rises above the top of the trim, mm'], trim_width: [40, 80, 60, 'width of the trim strip, mm'] },
  beats: [
    ['Measure the box', 'the ruler measures the box width, then how far it rises above the trim'],
    ['Tick off the lengths', 'four ticks along the bottom edge of the strip: side, top, side (side = rise + trim width, top = box width)'],
    ['Draw four 45° lines', 'a set square draws a 45° line at every tick, the first two leaning one way, the last two the other'],
    ['Cut every line', 'the saw cuts all four lines; the strip is now five pieces, nothing thrown away'],
    ['Swap pieces 2 and 4', 'the pieces move one by one around the box, pieces 2 and 4 trading places'],
    ['Pin it in place', 'a hammer drives a pin into the top piece'],
    ['Done', 'the trim wraps the box with tight miters; the inlay lines run all the way round']
  ],
  need: ['Trim strip', 'Ruler', 'Set square', 'Pencil', 'Fine saw', 'Pins'],
  example: {
    hook: 'Your trim runs straight into a boxed-in pipe on the wall. Here is how to go around it with four cuts, and no offcuts.',
    say: ['Step one, measure the box. How wide it is, and how far it rises above your trim. Here it is twenty centimeters wide, and rises eight.',
      'Each side piece is the rise plus the width of the trim, so sixteen. Along one edge of the strip, tick off sixteen, twenty, and sixteen.',
      'Now draw a forty-five degree line at every tick. The first two lean one way, and the last two lean the other way.',
      'Saw each line with a fine-toothed saw. Keep the blade upright, and let it do the work.',
      'Here is the clever part. Swap pieces two and four, and every piece drops right into place around the box.',
      'Run a little glue on the back, press each piece home, and pin it.',
      'Look at that. The inlay lines run all the way around, with tight miters.'],
    why: 'Every forty-five degree cut makes two matching faces, so one cut serves two pieces, and nothing goes in the bin.'
  },
  build(n) {
    const B = n.box_width, R = n.box_rise, W = n.trim_width, Hb = R + W, L1 = 150, L5 = 150, L = L1 + 2 * Hb + B + L5;
    const x0 = -B / 2, Zf = Math.round(Hb / 2);
    const strip = { id: 'A', shape: 'board', wood: 'cherry', length: L, width: W, thickness: 14, inlay: [0.3, 0.7], pose: { cx: 0, cz: Zf - Hb - W - 120 - W / 2, angle: 0 } };
    const box = { id: 'BOX', shape: 'board', wood: 'white', length: B, width: Hb, thickness: 46, fixed: true, pose: { cx: 0, cz: Zf - Hb / 2, angle: 0 } };
    const t1 = L1, t2 = L1 + Hb, t3 = L1 + Hb + B, t4 = L1 + 2 * Hb + B;
    const slot = [
      [[0, 0], [t1, 0], [t1 - W, W], [0, W]],
      [[t1 - W, W], [t2 - W, W], [t2, 0], [t1, 0]],
      [[t2, 0], [t3, 0], [t3 + W, W], [t2 - W, W]],
      [[t3, 0], [t4, 0], [t4 + W, W], [t3 + W, W]],
      [[t4, 0], [L, 0], [L, W], [t4 + W, W]]
    ];
    const Z = (x, y) => [x, Zf - y];
    const place = [
      [Z(x0 - L1, 0), Z(x0, 0), Z(x0 - W, W), Z(x0 - L1, W)],
      [Z(x0 + B, 0), Z(x0 + B, Hb), Z(x0 + B + W, Hb + W), Z(x0 + B + W, W)],
      [Z(x0 - W, Hb + W), Z(x0, Hb), Z(x0 + B, Hb), Z(x0 + B + W, Hb + W)],
      [Z(x0, 0), Z(x0, Hb), Z(x0 - W, Hb + W), Z(x0 - W, W)],
      [Z(x0 + B, 0), Z(x0 + B + L5, 0), Z(x0 + B + L5, W), Z(x0 + B + W, W)]
    ];
    const ids = ['A', 'B', 'C', 'D', 'E'];
    const poses = ids.map((id, i) => ({ piece: id, ...poseFor(L, W, slot[i], place[i]) }));
    const f = (u, v) => [u / L, v / W];
    const steps = [
      [0, { do: 'measure', on: 'BOX', from: [0, 0.86], to: [1, 0.86], text: cm(B) }, { do: 'measure', on: 'BOX', from: [0.12, W / Hb], to: [0.12, 1], text: cm(R) }],
      [1, ...[t1, t2, t3, t4].map(u => ({ do: 'mark', on: 'A', at: f(u, W * 0.24) }))],
      [2, { do: 'line', on: 'A', from: f(t1, 0), to: f(t1 - W, W) }, { do: 'line', on: 'A', from: f(t2, 0), to: f(t2 - W, W) }, { do: 'line', on: 'A', from: f(t3, 0), to: f(t3 + W, W) }, { do: 'line', on: 'A', from: f(t4, 0), to: f(t4 + W, W) }],
      [3, { do: 'split', on: 'A', into: 'B', from: f(t1, 0), to: f(t1 - W, W) }, { do: 'split', on: 'B', into: 'C', from: f(t2, 0), to: f(t2 - W, W) }, { do: 'split', on: 'C', into: 'D', from: f(t3, 0), to: f(t3 + W, W) }, { do: 'split', on: 'D', into: 'E', from: f(t4, 0), to: f(t4 + W, W) }],
      [4, { do: 'arrange', on: 'A', moves: [poses[0], poses[3], poses[2], poses[1], poses[4]] }],
      [5, { do: 'nail', on: 'C', at: f(t2 + B / 2, W / 2) }],
      [6, { do: 'check', on: 'C', ok: true }]
    ];
    return { set: { kind: 'wall', floorZ: Zf }, pieces: [box, strip], steps };
  }
};

// ---------- 2. tìm tâm hình tròn bằng góc vuông của êke ----------
const circleCentre = {
  id: 'circle-centre',
  shows: 'A round tabletop on a cutting mat. The corner of a set square on the rim traces a right angle; joining where its edges cross the rim gives a diameter. Two diameters cross at the exact centre.',
  numbers: { diameter: [240, 420, 320, 'diameter of the round top, mm'] },
  beats: [
    ['Square corner on the rim', 'a big set square sits with its corner on the rim; the pencil marks the two points where its edges cross the rim'],
    ['Join the two points', 'a straight line joins the two points: that line is a diameter'],
    ['Repeat somewhere else', 'the set square goes to another spot on the rim, two new marks, and a second line'],
    ['The crossing is the centre', 'a small circle rings the point where the two lines cross'],
    ['Drill the centre', 'a drill makes a small hole right at the centre'],
    ['Done', 'the centre is found, exactly']
  ],
  need: ['Set square', 'Pencil', 'Ruler', 'Drill'],
  example: {
    hook: 'You need the exact center of a round tabletop. Guessing never works, but a two thousand year old bit of geometry does.',
    say: ['Push the corner of a square right onto the rim, and mark the two points where its edges cross the rim.',
      'Join the two points where the edges cross the rim. That line goes straight through the center.',
      'Now do the same thing somewhere else on the rim, and draw a second line.',
      'Where the two lines cross, that is your exact center.',
      'Drill a small pilot hole right on it.',
      'Dead center, first try.'],
    why: 'Any right angle with its corner on a circle has its two edges land on the ends of a diameter. Two diameters can only cross at the center.'
  },
  build(n) {
    const D = n.diameter, r = D / 2, f = deg => { const a = deg * Math.PI / 180; return [(r + Math.cos(a) * r) / D, (r + Math.sin(a) * r) / D]; };
    const sq = (corner, a, b) => ({ k: 'square', corner, a, b });
    const A1 = f(18), B1 = f(198), C1 = f(258), A2 = f(112), B2 = f(292), C2 = f(352), mid = [0.5, 0.5];
    const steps = [
      [0, { do: 'mark', on: 'A', at: A1, prop: sq(C1, A1, B1) }, { do: 'mark', on: 'A', at: B1, prop: sq(C1, A1, B1) }],
      [1, { do: 'line', on: 'A', from: A1, to: B1 }],
      [2, { do: 'mark', on: 'A', at: A2, prop: sq(C2, A2, B2) }, { do: 'mark', on: 'A', at: B2, prop: sq(C2, A2, B2) }, { do: 'line', on: 'A', from: A2, to: B2 }],
      [3, { do: 'circle', on: 'A', at: mid, r: 9 }],
      [4, { do: 'drill', on: 'A', at: mid, d: 5 }],
      [5, { do: 'check', on: 'A', ok: true }]
    ];
    return { set: { kind: 'mat' }, pieces: [{ id: 'A', shape: 'disc', wood: 'pine', length: D, width: D, thickness: 22, pose: { cx: 0, cz: 0, angle: 0 } }], steps };
  }
};

// ---------- 3. khớp chữ thập phẳng mặt (cross half lap) ----------
const crossLap = {
  id: 'cross-lap',
  shows: 'Two boards cross and end up perfectly flush: each board is marked from the other, half its thickness is chopped out of each, and one drops into the other.',
  numbers: { board_width: [45, 90, 70, 'width of both boards, mm'], thickness: [20, 40, 30, 'thickness of both boards, mm'] },
  beats: [
    ['Lay one across the other', 'one board is laid across the middle of the other'],
    ['Mark both edges', 'the pencil traces both edges of the top board onto the bottom one'],
    ['Mark the second board', 'the top board comes off and gets the same two lines in its middle'],
    ['X the waste', 'an X goes between the lines on both boards'],
    ['Chop out half the depth', 'hammer and chisel take out half the thickness between the lines, on both boards'],
    ['Flip and drop it in', 'one board is flipped over and drops into the other'],
    ['Done', 'the two faces sit dead flush']
  ],
  need: ['Two boards', 'Pencil', 'Chisel', 'Hammer'],
  example: {
    hook: 'Two boards crossing each other, and the top is perfectly flat. No measuring tape needed.',
    say: ['Lay one board across the middle of the other, exactly where you want the joint.',
      'Trace both edges of the top board onto the bottom one. The board itself is your ruler.',
      'Lift it off, and mark the second board the same way, right in its middle.',
      'Put an X between the lines on both boards, so you know what comes out.',
      'Now chop out exactly half the thickness between the lines, on both boards. Work down a little at a time.',
      'Flip one board over, and drop it into the other.',
      'Dead flush. You can run your hand across it and not feel the joint.'],
    why: 'Each board loses half its thickness, so together they add up to exactly one board, and the faces line up.'
  },
  build(n) {
    const w = n.board_width, t = n.thickness, L = 420, h = w / 2 / L;
    const A = { id: 'A', shape: 'board', wood: 'oak', length: L, width: w, thickness: t, pose: { cx: 0, cz: 40, angle: 0 } };
    const B = { id: 'B', shape: 'board', wood: 'cherry', length: L, width: w, thickness: t, pose: { cx: 0, cz: 40 - w - 90, angle: 0 } };
    const area = [0.5 - h, 0, 0.5 + h, 1];
    const steps = [
      [0, { do: 'arrange', on: 'A', moves: [{ piece: 'B', cx: 0, cz: 40, angle: Math.PI / 2, y: t }] }],
      [1, { do: 'line', on: 'A', from: [0.5 - h, 0], to: [0.5 - h, 1] }, { do: 'line', on: 'A', from: [0.5 + h, 0], to: [0.5 + h, 1] }],
      [2, { do: 'arrange', on: 'A', moves: [{ piece: 'B', cx: 0, cz: 40 - w - 90, angle: 0, y: 0 }] }, { do: 'line', on: 'B', from: [0.5 - h, 0], to: [0.5 - h, 1] }, { do: 'line', on: 'B', from: [0.5 + h, 0], to: [0.5 + h, 1] }],
      [3, { do: 'xwaste', on: 'A', area }, { do: 'xwaste', on: 'B', area }],
      [4, { do: 'chisel', on: 'A', area, depth: 0.5 }, { do: 'chisel', on: 'B', area, depth: 0.5 }],
      [5, { do: 'flip', on: 'B', piece: 'B' }, { do: 'arrange', on: 'A', moves: [{ piece: 'B', cx: 0, cz: 40, angle: Math.PI / 2, y: 0 }] }],
      [6, { do: 'check', on: 'A', ok: true }]
    ];
    return { set: { kind: 'bench' }, pieces: [A, B], steps };
  }
};

// ---------- 4. chia tấm thành ba dải đều bằng thước đặt nghiêng ----------
const equalStrips = {
  id: 'equal-strips',
  shows: 'A board on a cutting mat is split into three exactly equal strips with no maths: a ruler laid on a slant across the width, so an easy number touches both edges, gives the thirds.',
  numbers: { board_width: [70, 140, 100, 'width of the board, mm'] },
  beats: [
    ['Tilt the ruler', 'a ruler is laid across the board and tilted until zero and an easy number (divisible by 3) touch the two edges'],
    ['Tick the thirds', 'two ticks at one third and two thirds of that number'],
    ['Same tilt further along', 'the ruler moves along the board, same tilt, two more ticks'],
    ['Join the ticks', 'two long pencil lines join the ticks: the three strips are laid out'],
    ['X the strip', 'a big X on the far strip'],
    ['Saw it off', 'the saw cuts along the line and the strip falls away'],
    ['Done', 'exactly one third, and the next line is already waiting']
  ],
  need: ['Ruler', 'Pencil', 'Back saw'],
  example: {
    hook: 'Splitting a board into three equal strips usually means fractions, mistakes and wasted wood.',
    say: ['Lay the ruler across the board and tilt it until zero and one hundred twenty touch the two edges. One twenty divides by three easily.',
      'Tick at forty, and tick at eighty. That is exactly one third and two thirds of the way across, whatever the width really is.',
      'Slide further along the board, tilt the ruler to the same one twenty, and tick at forty and eighty again.',
      'Join the ticks with two long pencil lines. Those are your three strips.',
      'Put a big X on the far strip, so the saw always stays on the right side of the line.',
      'Saw along the line, slowly, letting the saw do the work.',
      'One third, exactly. No fractions, no maths.'],
    why: 'A tilted ruler divides any width evenly, because the slant stretches every mark by the same amount.'
  },
  build(n) {
    const w = n.board_width, L = 420, S = Math.ceil((w + 12) / 30) * 30, dx = Math.sqrt(S * S - w * w) / L;
    const on = (x, k) => [x + dx * k, k];
    const steps = [
      [0, { do: 'measure', on: 'A', from: [0.16, 0], to: [0.16 + dx, 1], text: `${S} mm` }],
      [1, { do: 'mark', on: 'A', at: on(0.16, 1 / 3) }, { do: 'mark', on: 'A', at: on(0.16, 2 / 3) }],
      [2, { do: 'measure', on: 'A', from: [0.66, 0], to: [0.66 + dx, 1], text: `${S} mm` }, { do: 'mark', on: 'A', at: on(0.66, 1 / 3) }, { do: 'mark', on: 'A', at: on(0.66, 2 / 3) }],
      [3, { do: 'line', on: 'A', from: [0.03, 2 / 3], to: [0.97, 2 / 3] }, { do: 'line', on: 'A', from: [0.03, 1 / 3], to: [0.97, 1 / 3] }],
      [4, { do: 'xwaste', on: 'A', area: [0.05, 2 / 3, 0.95, 1] }],
      [5, { do: 'saw', on: 'A', from: [0, 2 / 3], to: [1, 2 / 3] }],
      [6, { do: 'check', on: 'A', ok: true }]
    ];
    return { set: { kind: 'mat' }, pieces: [{ id: 'A', shape: 'board', wood: 'maple', length: L, width: w, thickness: 20, pose: { cx: 0, cz: 0, angle: 0 } }], steps };
  }
};

// ---------- 5. uốn cong gỗ thẳng bằng một hàng rãnh cưa ----------
const kerfBend = {
  id: 'kerf-bend',
  shows: 'A straight board bends around a corner with no steam: a row of saw slots, each stopping just short of the far face, lets it curve smoothly.',
  numbers: { angle: [45, 100, 90, 'how far it bends, degrees'], zone: [90, 200, 140, 'length of the slotted zone, mm'] },
  beats: [
    ['Mark the bend zone', 'the ruler marks where the curve starts and ends'],
    ['Saw a row of slots', 'the saw cuts a row of evenly spaced slots across the zone, each one stopping just short of the far face'],
    ['Bend it', 'the board bends smoothly at the slots'],
    ['Done', 'a smooth curve from one straight board']
  ],
  need: ['Board', 'Ruler', 'Pencil', 'Back saw'],
  example: {
    hook: 'You need a curve, but you only have straight boards and no steamer.',
    say: ['Mark where the curve should start and where it should end. Here that is fourteen centimeters.',
      'Saw a row of slots across that zone, about a centimeter and a half apart. Stop every one just short of the other face.',
      'Now bend it, gently. The slots close up, and the board curves.',
      'One straight board, one smooth curve.'],
    why: 'Each slot takes away wood on the inside of the bend, so the thin skin left on the outside can stretch around the corner.'
  },
  build(n) {
    const L = 420, z = n.zone / L, x1 = 0.5 - z / 2, x2 = 0.5 + z / 2;
    const steps = [
      [0, { do: 'measure', on: 'A', from: [x1, 0.25], to: [x2, 0.25], text: cm(n.zone) }],
      [1, { do: 'kerf', on: 'A', area: [x1, 0, x2, 1] }],
      [2, { do: 'bend', on: 'A', angle: n.angle }],
      [3, { do: 'check', on: 'A', ok: true }]
    ];
    return { set: { kind: 'bench' }, pieces: [{ id: 'A', shape: 'board', wood: 'oak', length: L, width: 90, thickness: 18, pose: { cx: 0, cz: 0, angle: 0 } }], steps };
  }
};

// ---------- 6. góc vuông từ một tấm bằng một nhát cưa 45° ----------
const oneCutCorner = {
  id: 'one-cut-corner',
  shows: 'A perfect 90 degree corner from one straight board with a single 45 degree cut: the offcut flips over and the two cut faces meet exactly.',
  numbers: { board_width: [50, 90, 70, 'width of the board, mm'] },
  beats: [
    ['Draw one 45° line', 'a set square draws a single 45 degree line across the middle of the board'],
    ['Cut and flip', 'one saw cut along the line, then the right half flips over and swings round into a corner'],
    ['Done', 'a tight 90 degree corner with the grain running round it']
  ],
  need: ['Board', 'Set square', 'Pencil', 'Back saw'],
  example: {
    hook: 'Two pieces never quite meet at ninety degrees? Make the corner from one board.',
    say: ['Draw one forty-five degree line right across the middle of the board.',
      'Saw along it once. Then flip the right half over, and swing it round.',
      'A perfect corner, because both faces came from the same cut.'],
    why: 'Flipping the offcut turns one forty-five degree cut into two faces that add up to exactly ninety.'
  },
  build(n) {
    const w = n.board_width, L = Math.max(w * 5, 360), h = w / 2 / L;
    const steps = [
      [0, { do: 'line', on: 'A', from: [0.5 + h, 0], to: [0.5 - h, 1] }],
      [1, { do: 'corner', on: 'A', at: [0.5, 0.5] }],
      [2, { do: 'check', on: 'A', ok: true }]
    ];
    return { set: { kind: 'mat' }, pieces: [{ id: 'A', shape: 'board', wood: 'walnut', length: L, width: w, thickness: 20, pose: { cx: 0, cz: 0, angle: 0 } }], steps };
  }
};

const KITS = [trimBox, circleCentre, crossLap, equalStrips, kerfBend, oneCutCorner];
const byId = new Map(KITS.map(k => [k.id, k]));

// Mẹo Muse viết theo bộ cảnh → mẹo đã soát (cùng dạng normalizeScript trả về).
function build(raw) {
  const kit = byId.get(String(raw.kit).toLowerCase().trim());
  if (!kit) throw Error(`unknown "kit" value "${raw.kit}", use one of: ${KITS.map(k => k.id).join(', ')}`);
  const given = raw.numbers && typeof raw.numbers === 'object' ? raw.numbers : {};
  const n = {};
  for (const [name, [lo, hi, d]] of Object.entries(kit.numbers)) n[name] = num(given[name], d, lo, hi);
  const say = Array.isArray(raw.say) ? raw.say.map(s => text(s, 320)) : [];
  if (say.filter(Boolean).length < Math.ceil(kit.beats.length / 2)) throw Error(`kit "${kit.id}" needs ${kit.beats.length} lines in "say", one per beat`);
  const labels = Array.isArray(raw.labels) ? raw.labels.map(s => text(s, 36)) : [];
  const made = kit.build(n);
  const steps = [];
  made.steps.forEach(([g, ...list]) => list.forEach((s, i) => steps.push({ ...s, g, num: g + 1, label: labels[g] || kit.beats[g][0], say: i ? '' : (say[g] || '') })));
  const title = text(raw.title, 64);
  if (!title) throw Error('"title" is empty');
  const need = (Array.isArray(raw.need) ? raw.need : []).map(x => text(x, 26)).filter(Boolean).slice(0, 6);
  return { kit: kit.id, title, hook: text(raw.hook, 320), why: text(raw.why, 320), need: need.length ? need : kit.need.slice(), set: made.set, pieces: made.pieces, steps, numbers: n };
}

// Phần dặn Muse: danh sách bộ cảnh, số đo, các nhịp, một ví dụ lời đọc.
function describe(ids = null) {
  return KITS.filter(k => !ids || ids.includes(k.id)).map(k => [
    `KIT "${k.id}": ${k.shows}`,
    `  numbers (mm): ${Object.entries(k.numbers).map(([name, [lo, hi, d, what]]) => `${name} ${lo}-${hi} (${what}, default ${d})`).join('; ')}`,
    `  beats, one "say" line each, in this order:`,
    ...k.beats.map(([label, what], i) => `    ${i + 1}. ${label}: ${what}`),
    `  example: ${JSON.stringify({ kit: k.id, title: '…', hook: k.example.hook, say: k.example.say, why: k.example.why })}`
  ].join('\n')).join('\n\n');
}

module.exports = { KITS, build, describe, poseFor };
