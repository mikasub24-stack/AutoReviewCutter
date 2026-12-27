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
    ['The problem', 'the straight trim strip runs along the floor and crashes into the boxed-in pipe (red cross)'],
    ['Measure the box', 'the ruler measures the box width, then how far it rises above the trim'],
    ['Tick off the lengths', 'along the bottom edge of the strip the ruler measures side, top, side, with a tick at each end (side = rise + trim width, top = box width)'],
    ['Draw four 45° lines', 'a set square draws a 45° line at every tick, the first two leaning one way, the last two the other; then the five parts get numbers 1 to 5'],
    ['Cut every line', 'the saw cuts all four lines; the strip is now five pieces, nothing thrown away'],
    ['Swap pieces 2 and 4', 'the pieces move one by one around the box, pieces 2 and 4 trading places'],
    ['Pin it in place', 'a hammer drives a pin into the top piece'],
    ['Done', 'the trim wraps the box with tight miters; the inlay lines run all the way round']
  ],
  need: ['Trim strip', 'Ruler', 'Set square', 'Pencil', 'Fine saw', 'Pins'],
  example: {
    hook: 'Your trim runs straight into a boxed-in pipe on the wall. Here is how to go around it with four cuts, and no offcuts.',
    say: ['Run it straight, and it crashes right into the box.',
      'First, measure the box. How wide it is, and how far it rises above your trim. Here it is twenty centimeters wide, and rises eight.',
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
    const BH = 70, box = { id: 'BOX', shape: 'board', wood: 'white', length: B, width: Hb, thickness: BH, fixed: true, pose: { cx: 0, cz: Zf - Hb / 2, angle: 0 } };
    const work = { cx: 0, cz: Zf + 150 + W / 2, angle: 0 };   // nẹp nằm trên sàn trước tường để đo, kẻ, cưa (không đè lên ống)
    strip.pose = { cx: -60, cz: Zf - W / 2 + 160, angle: 0 };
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
      [0, { do: 'arrange', on: 'A', lift: 110, moves: [{ piece: 'A', cx: 0, cz: Zf - W / 2, angle: 0, y: BH }] }, { do: 'check', on: 'BOX', ok: false, note: 'Boxed-in pipe', noteAt: [0.5, 0.75] }],
      [1, { do: 'arrange', on: 'A', lift: 110, moves: [{ piece: 'A', ...work, y: 0 }] }, { do: 'measure', on: 'BOX', from: [0, 0.86], to: [1, 0.86], text: cm(B) }, { do: 'measure', on: 'BOX', from: [0.12, W / Hb], to: [0.12, 1], text: cm(R) }],
      [2, { do: 'mark', on: 'A', at: f(t1, W * 0.3) }, { do: 'measure', on: 'A', from: f(t1, W * 0.14), to: f(t2, W * 0.14), text: cm(Hb) }, { do: 'mark', on: 'A', at: f(t2, W * 0.3) },
        { do: 'measure', on: 'A', from: f(t2, W * 0.14), to: f(t3, W * 0.14), text: cm(B) }, { do: 'mark', on: 'A', at: f(t3, W * 0.3) },
        { do: 'measure', on: 'A', from: f(t3, W * 0.14), to: f(t4, W * 0.14), text: cm(Hb) }, { do: 'mark', on: 'A', at: f(t4, W * 0.3) }],
      [3, { do: 'line', on: 'A', from: f(t1, 0), to: f(t1 - W, W) }, { do: 'line', on: 'A', from: f(t2, 0), to: f(t2 - W, W) }, { do: 'line', on: 'A', from: f(t3, 0), to: f(t3 + W, W) }, { do: 'line', on: 'A', from: f(t4, 0), to: f(t4 + W, W) },
        ...[[t1 / 2, '1'], [(t1 + t2) / 2 - W / 2, '2'], [(t2 + t3) / 2, '3'], [(t3 + t4) / 2 + W / 2, '4'], [(t4 + L) / 2, '5']].map(([u, n]) => ({ do: 'write', on: 'A', at: f(u, W * 0.55), text: n }))],
      [4, { do: 'split', on: 'A', into: 'B', from: f(t1, 0), to: f(t1 - W, W) }, { do: 'split', on: 'B', into: 'C', from: f(t2, 0), to: f(t2 - W, W) }, { do: 'split', on: 'C', into: 'D', from: f(t3, 0), to: f(t3 + W, W) }, { do: 'split', on: 'D', into: 'E', from: f(t4, 0), to: f(t4 + W, W) }],
      [5, { do: 'arrange', on: 'A', lift: 110, moves: [poses[0], poses[3], poses[2], poses[1], poses[4]] }],
      [6, { do: 'nail', on: 'C', at: f(t2 + B / 2, W / 2) }],
      [7, { do: 'check', on: 'C', ok: true }]
    ];
    // ống nước đi lên tường từ đỉnh hộp
    return { set: { kind: 'wall', floorZ: Zf, pipes: [{ x1: 0, z1: Zf - Hb + 10, x2: 0, z2: Zf - Hb - 900, r: 16 }] }, pieces: [box, strip], steps };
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

// ---------- 7. nối góc bất kỳ không cần thước đo góc ----------
const anyAngle = {
  id: 'any-angle',
  shows: 'Two trim strips meet at an odd angle, like the floor trim meeting the slope of a staircase. Lay one over the other, mark where their edges cross, join the marks: a perfect miter at any angle, no protractor and no maths.',
  numbers: { slope: [20, 50, 35, 'angle of the slope, degrees'], trim_width: [40, 80, 60, 'width of both strips, mm'] },
  beats: [
    ['First strip past the corner', 'the first strip is laid along the floor and runs past the corner'],
    ['Second strip on top', 'the second strip is laid along the slope, right on top of the first'],
    ['Mark where the edges cross', 'two ticks where their edges cross, one inside, one outside'],
    ['Join the marks', 'the top strip comes off; a line joins the two marks on each strip'],
    ['X the waste', 'a big X on the end of each strip that goes past the line'],
    ['Cut on the lines', 'the saw cuts each strip on its line and the ends fall away'],
    ['Dry fit', 'the two strips go back together at the corner'],
    ['Done', 'a tight miter with the inlay lines meeting dead center']
  ],
  need: ['Two trim strips', 'Pencil', 'Ruler', 'Fine saw'],
  example: {
    hook: 'This corner is not ninety degrees, like the slope under a staircase. You do not need a protractor, or any math.',
    say: ['Lay the first strip along the flat edge, and let it run past the corner.',
      'Lay the second strip along the slope, right on top of the first one.',
      'Mark the two points where their edges cross. One inside, one outside.',
      'Lift them apart, and join the two marks on each strip.',
      'Put a big X on the ends you will throw away, so you never cut on the wrong side.',
      'Saw on the waste side of each line, right up against it.',
      'Dry fit the two pieces at the corner.',
      'A tight joint, with the inlays meeting dead center, whatever the angle.'],
    why: 'Both strips are the same width, so their edges cross exactly on the line that splits the corner in half.'
  },
  build(n) {
    const phi = n.slope * Math.PI / 180, W = n.trim_width, c = Math.cos(phi), sn = Math.sin(phi);
    const Lleft = 260, LA = Lleft + 2 * W, ext = 2 * W, LB = 380, Zf = 60, tan2 = (1 - c) / sn;
    const Ix = W * (c - 1) / sn;
    // tấm A: nằm ngang, mép dưới trên vạch sàn, góc ngoài O ở x = 0
    const A = { id: 'A', shape: 'board', wood: 'cherry', length: LA, width: W, thickness: 14, inlay: [0.3, 0.7] };
    const poseA = { cx: -Lleft + LA / 2, cz: Zf - W / 2, angle: 0 };
    // tấm B: dọc theo dốc, bắt đầu trước góc một đoạn ext (chồng lên A)
    const B = { id: 'B', shape: 'board', wood: 'cherry', length: LB, width: W, thickness: 14, inlay: [0.3, 0.7] };
    const rot = (u, v) => { const lx = u - LB / 2, lz = -(v - W / 2); return [lx * c + lz * sn, -lx * sn + lz * c]; };
    const r0 = rot(ext, 0), poseB = { cx: 0 - r0[0], cz: Zf - r0[1], angle: phi };
    const away = (p, dx, dz, y) => ({ ...p, cx: p.cx + dx, cz: p.cz + dz, ...(y != null ? { y } : {}) });
    const nOff = [-sn * (W + 80), -c * (W + 80)];
    A.pose = away(poseA, 0, -260); B.pose = away(poseB, 120, -340);
    const fa = (u, v) => [u / LA, v / W], fb = (u, v) => [u / LB, v / W];
    const steps = [
      [0, { do: 'arrange', on: 'A', moves: [{ piece: 'A', ...poseA }] }],
      [1, { do: 'arrange', on: 'A', moves: [{ piece: 'B', ...poseB, y: 14 }] }],
      [2, { do: 'mark', on: 'B', at: fb(ext, 0.03 * W) }, { do: 'mark', on: 'B', at: fb(ext + W * tan2, 0.97 * W) }],
      [3, { do: 'arrange', on: 'A', moves: [{ piece: 'B', ...away(poseB, nOff[0], nOff[1]), y: 0 }] }, { do: 'line', on: 'B', from: fb(ext, 0), to: fb(ext + W * tan2, W) }, { do: 'line', on: 'A', from: fa(Lleft, 0), to: fa(Lleft + Ix, W) }],
      [4, { do: 'xwaste', on: 'A', area: [(Lleft + 6) / LA, 0.08, 0.97, 0.92] }, { do: 'xwaste', on: 'B', area: [0.03, 0.08, (ext - 6) / LB, 0.92] }],
      [5, { do: 'saw', on: 'A', from: fa(Lleft, 0), to: fa(Lleft + Ix, W) }, { do: 'saw', on: 'B', from: fb(ext, 0), to: fb(ext + W * tan2, W) }],
      [6, { do: 'arrange', on: 'A', moves: [{ piece: 'B', ...poseB, y: 0 }] }],
      [7, { do: 'check', on: 'A', ok: true }]
    ];
    // cầu thang: thành bậc chạy dọc dốc, ngay trên nẹp B
    const off = W + 115, sx = (ext + LB / 2) * c - sn * off, sy = (ext + LB / 2) * sn + c * off;
    const stair = { x: sx, z: Zf - sy, w: LB + 2 * W, d: 230, h: 90, angle: phi, color: 0xb27a48 };
    return { set: { kind: 'wall', floorZ: Zf, blocks: [stair] }, pieces: [A, B], steps };
  }
};

// ---------- 8. vẽ hình bầu dục bằng sợi dây ----------
const ovalString = {
  id: 'oval-string',
  shows: 'A perfect oval for a tabletop drawn with two pins and a loop of string: measure half the length from the end of the short line onto the long line to find the two pins, then a pencil pulls the loop tight all the way round.',
  numbers: { length: [360, 560, 480, 'length of the oval, mm'], width: [200, 340, 280, 'width of the oval, mm'] },
  beats: [
    ['Draw a cross', 'a long line and a short line cross at the centre: the length and the width of the oval'],
    ['Find the two pins', 'the ruler measures half the length from the end of the short line onto the long line, twice: two ticks'],
    ['Pins and a loop', 'two pins go in at the ticks and a loop of string goes round them and the pencil'],
    ['Trace the oval', 'the pencil keeps the string tight and goes all the way round'],
    ['Done', 'a perfect oval, ready to cut']
  ],
  need: ['Board', 'Ruler', 'Pencil', 'Two pins', 'String'],
  example: {
    hook: 'A round table is easy. A perfect oval looks impossible, until you try this.',
    say: ['Draw a cross: a long line for the length of the oval, and a short line for its width.',
      'Measure half the length, from the end of the short line onto the long line. Tick it, then do the same on the other side.',
      'Push a pin into each tick, and tie a loop of string around both pins and your pencil.',
      'Keep the string tight, and draw all the way around.',
      'A perfect oval, and you never touched a compass.'],
    why: 'Every point you draw keeps the same total distance to the two pins, and that is exactly what an oval is.'
  },
  build(n) {
    const Lx = n.length, Wy = Math.min(n.width, n.length - 60), A = Lx / 2, B = Wy / 2, c = Math.sqrt(A * A - B * B);
    const L = Lx + 120, W = Wy + 110, f = (u, v) => [u / L, v / W], cu = L / 2, cv = W / 2;
    const steps = [
      [0, { do: 'line', on: 'A', from: f(cu - A, cv), to: f(cu + A, cv) }, { do: 'line', on: 'A', from: f(cu, cv - B), to: f(cu, cv + B) }],
      [1, { do: 'measure', on: 'A', from: f(cu, cv + B), to: f(cu - c, cv), text: cm(A) }, { do: 'mark', on: 'A', at: f(cu - c, cv) }, { do: 'measure', on: 'A', from: f(cu, cv + B), to: f(cu + c, cv), text: cm(A) }, { do: 'mark', on: 'A', at: f(cu + c, cv) }],
      [2, { do: 'string', on: 'A', from: f(cu - c, cv), to: f(cu + c, cv) }],
      [3, { do: 'oval', on: 'A', at: f(cu, cv), a: A, b: B }],
      [4, { do: 'check', on: 'A', ok: true }]
    ];
    return { set: { kind: 'mat' }, pieces: [{ id: 'A', shape: 'board', wood: 'plywood', length: L, width: W, thickness: 18, pose: { cx: 0, cz: 0, angle: 0 } }], steps };
  }
};

// ================= LÁT GẠCH =================
// Sàn: tường ở Z = wallZ (phía trên màn hình), hàng gạch đã lát bắt đầu ở Z = rowZ. Gạch 300 mm, ron 3 mm.
const TILE = 300, GROUT = 3, TT = 9;

// ---------- T1. cắt viên gạch cuối sát tường ----------
const lastTile = {
  id: 'last-tile', genre: 'tile',
  shows: 'The last row against the wall needs every tile cut to a different width. A loose tile on the last full tile, a second tile pushed against the wall on top of it, one line along its edge: the part you cut off fits the gap exactly, with no tape measure.',
  numbers: { gap: [80, 240, 150, 'gap between the last full row and the wall, mm'] },
  beats: [
    ['Loose tile on the last tile', 'a loose tile is laid exactly on top of the last full tile next to the gap'],
    ['Second tile against the wall', 'another tile goes on top and slides until it touches the wall'],
    ['Mark along its edge', 'the marker draws a line on the loose tile along the edge of the top tile'],
    ['X the waste', 'the top tile comes off; a big X on the part that was under it'],
    ['Score and snap', 'a tile scorer runs once along a ruler on the line, and the tile snaps clean'],
    ['Drop it in', 'the cut piece drops into the gap, cut edge to the wall'],
    ['Done', 'a perfect fit against the wall, no measuring']
  ],
  need: ['Spare tile', 'Marker', 'Ruler', 'Tile scorer'],
  example: {
    hook: 'The last row against the wall is where most tiling jobs go wrong. Every gap is a different size.',
    say: ['Lay a loose tile exactly on top of the last full tile, right next to the gap.',
      'Put a second tile on top, and slide it until it touches the wall.',
      'Now draw a line on the loose tile, right along the edge of the top tile.',
      'Take the top tile off, and put an X on the part that was under it. That part goes.',
      'Score the line once with a tile scorer, firm and steady, then snap it.',
      'Drop the cut piece into the gap, with the cut edge against the wall.',
      'A perfect fit, and you never touched a tape measure.'],
    why: 'The top tile is exactly one tile wide, so what it leaves uncovered is exactly the size of the gap.'
  },
  build(n) {
    const G = n.gap, Zw = -Math.round((G + TILE) / 2) - 40, rowZ = Zw + G;
    const slot = { cx: 0, cz: rowZ + TILE / 2, angle: 0 };
    const A = { id: 'A', shape: 'board', wood: 'tile', length: TILE, width: TILE, thickness: TT, pose: { cx: 420, cz: rowZ + TILE * 1.5 + GROUT, angle: 0.12 } };
    const B = { id: 'B', shape: 'board', wood: 'tile', length: TILE, width: TILE, thickness: TT, pose: { cx: -430, cz: rowZ + TILE * 1.5 + GROUT, angle: -0.1 } };
    const v = (G - 4) / TILE;   // vạch: cách mép gần 4 mm ít hơn khe (chừa ron sát tường)
    const steps = [
      [0, { do: 'arrange', on: 'A', moves: [{ piece: 'A', ...slot, y: 0 }] }],
      [1, { do: 'arrange', on: 'A', moves: [{ piece: 'B', cx: 0, cz: Zw + 4 + TILE / 2, angle: 0, y: TT }] }],
      [2, { do: 'line', on: 'A', from: [0.02, v], to: [0.98, v] }],
      [3, { do: 'arrange', on: 'A', moves: [{ piece: 'B', ...B.pose, y: 0 }] }, { do: 'xwaste', on: 'A', area: [0.08, v + 0.05, 0.92, 0.95] }],
      [4, { do: 'saw', on: 'A', from: [0, v], to: [1, v], tile: true }],
      [5, { do: 'arrange', on: 'A', moves: [{ piece: 'A', cx: 0, cz: slot.cz - TILE - GROUT, angle: 0, y: 0 }] }],
      [6, { do: 'check', on: 'A', ok: true }]
    ];
    return { set: { kind: 'floor', wallZ: Zw, rowZ, tile: TILE }, pieces: [A, B], steps };
  }
};

// ---------- T2. khoét lỗ quanh ống nước ----------
const pipeHole = {
  id: 'pipe-hole', genre: 'tile',
  shows: 'A pipe comes up out of the floor right where a tile goes. Hold the tile in front of the pipe and beside it to mark its four sides, drill one hole where the lines cross, cut through the hole and slide the two halves round the pipe.',
  numbers: { pipe_size: [20, 50, 32, 'outside diameter of the pipe, mm'], offset: [60, 240, 140, 'how far the pipe is from the left edge of its tile, mm'] },
  beats: [
    ['Mark the sides of the pipe', 'the tile lies in front of its place; two lines continue the left and right sides of the pipe onto it'],
    ['Mark the front and back', 'the tile lies beside its place; two lines continue the front and back of the pipe onto it'],
    ['Draw the hole', 'a circle in the square where the four lines cross'],
    ['Drill it', 'a hole saw drills the hole'],
    ['Cut through the hole', 'one straight cut through the middle of the hole splits the tile in two'],
    ['Slide the halves in', 'the two halves slide in from both sides and close round the pipe'],
    ['Done', 'a tile that hugs the pipe with one neat round hole']
  ],
  need: ['Tile', 'Marker', 'Ruler', 'Hole saw', 'Tile scorer'],
  example: {
    hook: 'A pipe comes up right where your tile goes. Here is how to make the hole in exactly the right spot.',
    say: ['Lay the tile right in front of its place, and draw two lines that continue the sides of the pipe.',
      'Now lay it beside its place, and draw two lines for the front and back of the pipe.',
      'The four lines make a little square. Draw the hole right inside it.',
      'Drill it with a hole saw, slow and steady.',
      'Cut straight through the middle of the hole.',
      'Slide the two halves in from both sides, and they close right around the pipe.',
      'One neat round hole, exactly where the pipe is.'],
    why: 'Each pair of lines copies the pipe in one direction, so where they cross is the only spot the pipe can be.'
  },
  build(n) {
    const D = n.pipe_size, r = D / 2, off = Math.max(r + 25, Math.min(TILE - r - 25, n.offset));
    const Zw = -260, rowZ = Zw + TILE + GROUT, slot = { cx: 0, cz: Zw + TILE / 2 + 1, angle: 0 };
    const pz = Zw + 150 + 12, px = -TILE / 2 + off;
    const front = { ...slot, cz: slot.cz + TILE + GROUT }, beside = { ...slot, cx: slot.cx + TILE + GROUT };
    const u = x => (x - (slot.cx - TILE / 2)) / TILE, vv = z => (TILE / 2 - (z - slot.cz)) / TILE;
    const A = { id: 'A', shape: 'board', wood: 'tile', length: TILE, width: TILE, thickness: TT, pose: { cx: 470, cz: rowZ + TILE * 1.4, angle: 0.15 } };
    const c = [u(px), vv(pz)];
    const steps = [
      [0, { do: 'arrange', on: 'A', moves: [{ piece: 'A', ...front, y: 0 }] }, { do: 'line', on: 'A', from: [u(px - r), 0.04], to: [u(px - r), 0.96] }, { do: 'line', on: 'A', from: [u(px + r), 0.04], to: [u(px + r), 0.96] }],
      [1, { do: 'arrange', on: 'A', moves: [{ piece: 'A', ...beside, y: 0 }] }, { do: 'line', on: 'A', from: [0.04, vv(pz - r)], to: [0.96, vv(pz - r)] }, { do: 'line', on: 'A', from: [0.04, vv(pz + r)], to: [0.96, vv(pz + r)] }],
      [2, { do: 'circle', on: 'A', at: c, r: r + 3 }],
      [3, { do: 'drill', on: 'A', at: c, d: D + 6 }],
      [4, { do: 'split', on: 'A', into: 'B', from: [c[0], 0], to: [c[0], 1], tile: true }],
      [5, { do: 'arrange', on: 'A', moves: [{ piece: 'A', ...slot, y: 0 }, { piece: 'B', ...slot, y: 0 }] }],
      [6, { do: 'check', on: 'A', ok: true }]
    ];
    return { set: { kind: 'floor', wallZ: Zw, rowZ, tile: TILE, fillRow: true, pipe: { x: px, z: pz, r } }, pieces: [A], steps };
  }
};

// ---------- T3. khoét chữ L quanh góc tường lồi ----------
const outsideCorner = {
  id: 'outside-corner', genre: 'tile',
  shows: 'A wall corner sticks out into the last row, so the tile needs an L-shaped cut. The overlap trick gives the depth, a ruler carries the side of the corner across, and the corner piece snaps out.',
  numbers: { depth: [60, 200, 120, 'how far the corner sticks out from the wall, mm'], side: [80, 220, 170, 'where the corner starts, from the left edge of the tile, mm'] },
  beats: [
    ['Tiles stacked in front', 'the tile to cut lies on the tile in front of its place; a second tile slides on top until it touches the face of the corner'],
    ['Line for the depth', 'a line along the edge of the top tile gives how deep the cut goes'],
    ['Carry the side across', 'the top tile comes off; a ruler carries the side of the corner straight onto the tile'],
    ['X the corner', 'a big X on the corner that comes out'],
    ['Score and snap the L', 'the scorer runs along both lines and the corner piece snaps out'],
    ['Drop it in', 'the tile drops into place and wraps the corner'],
    ['Done', 'the tile hugs the corner with an even joint']
  ],
  need: ['Spare tile', 'Marker', 'Ruler', 'Tile scorer'],
  example: {
    hook: 'A wall corner sticks out right into your last row. Here is how to cut the L shape the first time.',
    say: ['Lay the tile you will cut on the tile in front of its place, then slide a second tile on top until it touches the corner.',
      'Draw a line along the edge of the top tile. That is how deep the cut goes.',
      'Take the top tile off, and carry the side of the corner straight across with a ruler.',
      'Put a big X on the corner that has to come out.',
      'Score both lines, then snap the corner piece out.',
      'Drop the tile into place.',
      'It wraps the corner, with the same joint all the way round.'],
    why: 'The top tile is exactly one tile wide, so the strip it leaves uncovered is exactly as deep as the corner sticks out.'
  },
  build(n) {
    const d = n.depth, sideU = Math.max(60, Math.min(TILE - 60, n.side));
    const Zw = -260, rowZ = Zw + TILE + GROUT, slot = { cx: 0, cz: Zw + TILE / 2 + 1, angle: 0 };
    const front = { ...slot, cz: slot.cz + TILE + GROUT }, px = -TILE / 2 + sideU;
    const A = { id: 'A', shape: 'board', wood: 'tile', length: TILE, width: TILE, thickness: TT, pose: { cx: 470, cz: rowZ + TILE * 1.4, angle: 0.15 } };
    const B = { id: 'B', shape: 'board', wood: 'tile', length: TILE, width: TILE, thickness: TT, pose: { cx: -470, cz: rowZ + TILE * 1.4, angle: -0.12 } };
    const v = (304 - d) / TILE, u = (sideU + 3) / TILE;
    const steps = [
      [0, { do: 'arrange', on: 'A', moves: [{ piece: 'A', ...front, y: 0 }, { piece: 'B', cx: front.cx, cz: Zw + d + TILE / 2, angle: 0, y: TT }] }],
      [1, { do: 'line', on: 'A', from: [0.02, v], to: [0.98, v] }],
      [2, { do: 'arrange', on: 'A', moves: [{ piece: 'B', ...B.pose, y: 0 }] }, { do: 'line', on: 'A', from: [u, v], to: [u, 0.99] }],
      [3, { do: 'xwaste', on: 'A', area: [u + 0.03, v + 0.03, 0.97, 0.97] }],
      [4, { do: 'notch', on: 'A', area: [u, v, 1, 1] }],
      [5, { do: 'arrange', on: 'A', moves: [{ piece: 'A', ...slot, y: 0 }] }],
      [6, { do: 'check', on: 'A', ok: true }]
    ];
    return { set: { kind: 'floor', wallZ: Zw, rowZ, tile: TILE, fillRow: true, pillar: { x: px, w: 600, d } }, pieces: [A, B], steps };
  }
};

// ---------- T4. bắt đầu lát từ giữa phòng để hai mép cắt bằng nhau ----------
const centreStart = {
  id: 'centre-start', genre: 'tile',
  shows: 'Start the first row in the middle of the room, not against one wall: measure wall to wall, mark the middle, snap a line, dry lay a row from it, and both walls end up with the same size cut.',
  numbers: { room_width: [900, 1500, 1180, 'width of the room, wall to wall, mm'] },
  beats: [
    ['Measure wall to wall', 'a tape line runs across the bare floor from one wall to the other'],
    ['Mark the middle', 'a tick at exactly half'],
    ['Draw the centre line', 'a long line through the middle tick, square to the walls'],
    ['Dry lay from the line', 'tiles go down one by one from the centre line out to both walls, no glue yet'],
    ['Done', 'the cut tile at each wall is the same size, so the floor looks centred']
  ],
  need: ['Tape measure', 'Marker', 'Long ruler', 'Tiles'],
  example: {
    hook: 'Start tiling against one wall, and you end up with a thin sliver on the other side that everyone sees.',
    say: ['Measure the floor from one wall to the other.',
      'Halve it, and put a tick right in the middle.',
      'Draw a long line through that tick, square to the walls. That is where the first tiles start.',
      'Dry lay a row from the line out to both walls, with no glue yet.',
      'The cut at each wall is the same size, so the whole floor looks centred.'],
    why: 'Starting from the middle splits the leftover evenly, so both walls get the same cut instead of one sliver.'
  },
  build(n) {
    const Rw = n.room_width, half = Rw / 2, P = TILE + GROUT;
    // joint on the line, or a tile centred on it: whichever leaves the bigger cut at the walls
    const k1 = Math.floor((half - 2) / P), c1 = half - 2 - k1 * P;
    const k2 = Math.floor((half - 2 - TILE / 2 - GROUT) / P), c2 = half - 2 - TILE / 2 - GROUT / 2 - k2 * P;
    const centred = c2 > c1, cut = Math.round(centred ? c2 : c1) - GROUT;
    const Zw = -330, depth = 700, floorCz = Zw + depth / 2, rowCz = Zw + 380;
    const screed = { id: 'F', shape: 'board', wood: 'screed', length: Rw, width: depth, thickness: 1, fixed: true, pose: { cx: 0, cz: floorCz, angle: 0 } };
    const xs = [];
    if (centred) { xs.push([0, TILE]); for (let i = 1; i <= k2; i++) { xs.push([i * P, TILE]); xs.push([-i * P, TILE]); } }
    else for (let i = 0; i < k1; i++) { const x = GROUT / 2 + TILE / 2 + i * P; xs.push([x, TILE]); xs.push([-x, TILE]); }
    const edge = (centred ? TILE / 2 + GROUT + k2 * P - GROUT : k1 * P);
    if (cut > 15) { xs.push([edge + cut / 2 + 0, cut]); xs.push([-(edge + cut / 2), cut]); }
    xs.sort((a, b) => Math.abs(a[0]) - Math.abs(b[0]) || a[0] - b[0]);
    const tiles = xs.map(([x, w], i) => ({ id: 'T' + i, shape: 'board', wood: 'tile', length: w, width: TILE, thickness: TT, pose: { cx: half - 160 - (i % 3) * 8, cz: Zw + depth + 120 + i * 0.5, angle: 0.05 * (i % 2) }, target: { cx: x, cz: rowCz, angle: 0 } }));
    tiles.forEach((t, i) => { t.pose = { cx: -half + 220 + (i % 4) * 4, cz: Zw + depth - 60 - Math.floor(i / 4) * 4, angle: 0 }; });
    const f = (u, v) => [u / Rw, v / depth];
    const steps = [
      [0, { do: 'measure', on: 'F', from: f(0, depth * 0.78), to: f(Rw, depth * 0.78), text: cm(Rw) }],
      [1, { do: 'mark', on: 'F', at: f(half, depth * 0.78) }],
      [2, { do: 'line', on: 'F', from: f(half, depth * 0.06), to: f(half, depth * 0.94) }],
      [3, { do: 'arrange', on: 'F', moves: tiles.map(t => ({ piece: t.id, ...t.target, y: 1 })) }],
      [4, { do: 'check', on: 'F', ok: true }]
    ];
    return { set: { kind: 'floor', wallZ: Zw, rowZ: 99999, tile: TILE, sides: [-half, half] }, pieces: [screed, ...tiles.map(({ target, ...t }) => t)], steps, numbers: { cut } };
  }
};

const KITS = [trimBox, circleCentre, crossLap, equalStrips, kerfBend, oneCutCorner, anyAngle, ovalString, lastTile, pipeHole, outsideCorner, centreStart];
for (const k of KITS) k.genre = k.genre || 'wood';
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
  return { kit: kit.id, genre: kit.genre, title, hook: text(raw.hook, 320), why: text(raw.why, 320), need: need.length ? need : kit.need.slice(), set: made.set, pieces: made.pieces, steps, numbers: n };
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

// Thể loại của tab: chỉ những thể loại đã có cảnh vẽ được. tools: đồ có trong cảnh (để Muse không bịa).
const GENRES = {
  wood: { name: 'woodworking', channel: 'clever woodworking bench tricks, filmed as slow 3D close-ups of two hands with a pencil, square, ruler, saw and chisel', tag: '#woodworking', end: 'Follow for more woodworking tricks.', thumb: 'a woodworking tips video', scene: 'photorealistic close-up on a wooden workbench, two hands working on a board', freeform: true },
  tile: { name: 'tiling', channel: 'clever floor tiling tricks for DIY, filmed as slow 3D views of two hands laying and cutting tiles with a marker, ruler, tile scorer and hole saw', tag: '#tiling', end: 'Follow for more tiling tricks.', thumb: 'a floor tiling tips video', scene: 'photorealistic view of a half-tiled floor next to a wall, two hands holding a tile', freeform: false }
};
const genreOf = g => (GENRES[g] ? g : 'wood');
const kitsOf = g => KITS.filter(k => k.genre === genreOf(g));

module.exports = { KITS, GENRES, genreOf, kitsOf, build, describe, poseFor };
