'use strict';
// Mẫu vẽ dự phòng (chuỗi bước của bộ dựng hình Live3D, viết sẵn bằng tay): chỉ dùng khi ChatMuse viết mẫu chưa đạt sau mấy lần,
// để truyện không dừng. Mẫu do ChatMuse viết đúng mẫu thật của từng nước luôn được ưu tiên.
const PAINT = { jp: '#5d5a3c', us: '#4b5233', de: '#5a5c56', su: '#4d5a38', gb: '#575a40', cn: '#585a44', vn: '#4c5538', fr: '#58593f', it: '#6a6a50' };

// ---- bộ dựng nhỏ: mọi bộ phận dựng quanh gốc rồi quay (quanh gốc) và dời tới chỗ đặt
function builder() {
  const steps = [], ids = new Set();
  const turn = (id, rot) => { for (const [axis, deg] of [['x', rot[0]], ['y', rot[1]], ['z', rot[2]]]) if (deg) steps.push({ op: 'rotate', part: id, axis, deg, pivot: [0, 0, 0] }); };
  const put = (id, at) => { if (at && (at[0] || at[1] || at[2])) steps.push({ op: 'move', part: id, by: at }); };
  const AX = { z: [90, 0, 0], x: [0, 0, -90], y: [0, 0, 0] };
  return {
    steps, ids,
    box(id, size, at, mat, rot = [0, 0, 0], bevel = 0) { ids.add(id); steps.push({ op: 'base', id, shape: 'box', size, at: [0, -size[1] / 2, 0], mat }); if (bevel) steps.push({ op: 'bevel', part: id, width: bevel }); turn(id, rot); put(id, at); },
    cyl(id, r, len, axis, at, mat, seg = 20) { ids.add(id); steps.push({ op: 'base', id, shape: 'cylinder', r, h: len, at: [0, -len / 2, 0], mat, segments: seg }); turn(id, AX[axis]); put(id, at); },
    rev(id, profile, axis, at, mat, seg = 28, rot = null) { ids.add(id); steps.push({ op: 'revolve', id, profile, segments: seg, mat }); turn(id, rot || AX[axis]); put(id, at); },
    torus(id, R, r, axis, at, mat) { ids.add(id); steps.push({ op: 'base', id, shape: 'torus', R, r, at: [0, -r, 0], mat }); turn(id, AX[axis]); put(id, at); },
    prism(id, outline, depth, at, mat, rot = [0, 0, 0]) { ids.add(id); steps.push({ op: 'base', id, shape: 'profile', outline, depth, mat }); turn(id, rot); put(id, at); },
    mirror(id) { steps.push({ op: 'mirror', part: id, axis: 'x' }); },
    array(id, count, offset, deg, axis) { steps.push({ op: 'array', part: id, count, ...(offset ? { offset } : {}), ...(deg ? { deg, axis } : {}) }); },
    op(s) { if (s.op === 'boolean') ids.delete(s.b); steps.push(s); },
    finish(id) { steps.push({ op: 'merge', id, parts: [...ids] }); },
  };
}

// Pháo lựu dã chiến hai càng (cỡ 105 mm): nòng thuôn, khóa nòng, giá nòng, ống đệm giật và hồi lực, giáp che khoét lỗ nòng, trục, hai bánh có lốp / vành / moay-ơ / bu-lông,
// hai càng mở chữ V có cuốc, tay quay nâng và xoay nòng, ống ngắm. Đầu nòng +Z, mặt đất y=0.
function howitzer(nat) {
  const b = builder(), H = 1.02, WX = .86, WR = .58;
  // nòng (revolve theo trục y rồi quay về +z): a = vị trí dọc nòng, từ đuôi (-0.78) tới đầu nòng (2.2)
  b.rev('nong', [[0, -.78], [.11, -.78], [.145, -.7], [.145, -.22], [.125, -.16], [.105, 0], [.094, .45], [.084, 1.25], [.076, 2.0], [.08, 2.06], [.088, 2.14], [.088, 2.22], [.07, 2.22], [0, 2.22]], 'z', [0, H, 0], 'steel', 32);
  b.cyl('mieng_nong', .062, .05, 'z', [0, H, 2.235], 'steel_dark', 20);
  b.box('khoa_nong', [.27, .27, .34], [0, H, -.74], 'steel', [0, 0, 0], .012);
  b.cyl('cho_khoa', .018, .24, 'x', [.2, H + .08, -.84], 'steel_bright', 12);
  b.cyl('tay_khoa', .02, .1, 'y', [.31, H + .13, -.84], 'steel_bright', 12);
  // giá nòng, ống đệm giật (dưới) và ống hồi lực (trên), gối đỡ
  b.box('gia_nong', [.34, .13, 1.4], [0, H - .17, .1], 'steel', [0, 0, 0], .012);
  b.cyl('ong_giat', .058, 1.25, 'z', [0, H - .09, .22], 'steel_bright', 20);
  b.cyl('ong_hoiluc', .072, 1.12, 'z', [0, H + .2, .16], 'steel_bright', 20);
  b.cyl('nap_hoiluc', .082, .05, 'z', [0, H + .2, .74], 'steel_dark', 20);
  b.cyl('nap_hoiluc2', .082, .05, 'z', [0, H + .2, -.4], 'steel_dark', 20);
  b.cyl('truc_nong', .052, .62, 'x', [0, H, .18], 'steel_dark', 18);
  b.cyl('o_truc', .08, .1, 'x', [.31, H, .18], 'steel', 18); b.mirror('o_truc');
  b.cyl('lo_xo', .036, .85, 'z', [.23, .8, .0], 'steel_bright', 12); b.mirror('lo_xo');
  // thân giá: hộp trục, bệ xoay, trục bánh
  b.cyl('truc_banh', .052, 1.96, 'x', [0, WR, -.04], 'steel_dark', 18);
  b.box('hop_truc', [.86, .22, .34], [0, WR + .1, -.04], 'paint', [0, 0, 0], .01);
  b.box('be_xoay', [.58, .26, .56], [0, WR + .3, -.04], 'paint', [0, 0, 0], .012);
  b.cyl('chot_xoay', .14, .2, 'y', [0, WR + .46, .1], 'steel', 24);
  b.box('co_do', [.48, .22, .32], [0, H - .34, .14], 'paint', [0, 0, 0], .01);
  // giáp che: tấm phẳng có khoét lỗ nòng, đinh tán dọc mép trên
  b.prism('giap', [[-.66, .64], [.66, .64], [.66, 1.26], [.54, 1.58], [-.54, 1.58], [-.66, 1.26]], .016, [0, 0, .66], 'paint');
  b.cyl('lo_giap', .17, .3, 'z', [0, H, .66], 'steel', 24);
  b.op({ op: 'boolean', a: 'giap', b: 'lo_giap', mode: 'subtract' });
  b.cyl('dinh_tan', .013, .03, 'z', [-.5, 1.5, .682], 'steel_bright', 8); b.array('dinh_tan', 10, [.111, 0, 0]);
  b.box('gia_giap', [.1, .5, .05], [.34, .82, .6], 'steel', [0, 0, 0], .008); b.mirror('gia_giap');
  b.box('canh_giap', [.3, .62, .012], [.78, 1.02, .6], 'paint', [0, -26, 0]); b.mirror('canh_giap');
  // bánh xe bên phải rồi lấy đối xứng sang trái: lốp cao su, đĩa vành, moay-ơ, bu-lông
  b.torus('lop', .5, .097, 'x', [WX, WR, -.04], 'rubber');
  b.rev('vanh', [[.06, -.075], [.43, -.075], [.43, -.05], [.32, -.05], [.32, .06], [.43, .06], [.43, .085], [.06, .085]], 'x', [WX, WR, -.04], 'paint', 40);
  b.rev('moay_o', [[0, -.13], [.1, -.13], [.125, -.1], [.125, .12], [.1, .14], [.05, .15], [0, .15]], 'x', [WX, WR, -.04], 'steel_bright', 24);
  b.cyl('bu_long', .014, .035, 'x', [.12, .2, 0], 'steel_dark', 8); b.array('bu_long', 8, null, 45, 'x'); b.op({ op: 'move', part: 'bu_long', by: [WX, WR, -.04] });
  for (const id of ['lop', 'vanh', 'moay_o', 'bu_long']) b.mirror(id);
  // hai càng mở chữ V (phải, rồi đối xứng): tấm dẹt thuôn dần, hơi chúc xuống, cuốc cắm đất, tay xách, mắt kéo
  const root = [.2, WR + .22, -.26], L = 2.7, pitch = -13, yaw = -15, rad = d => d * Math.PI / 180;
  b.prism('cang', [[-.12, 0], [.12, 0], [.085, -L], [-.085, -L]], .11, root, 'paint', [90 + pitch, yaw, 0]);
  const end = (() => { const z0 = -L, y1 = -z0 * Math.sin(rad(pitch)), z1 = z0 * Math.cos(rad(pitch)); return [root[0] + z1 * Math.sin(rad(yaw)), root[1] + y1, root[2] + z1 * Math.cos(rad(yaw))]; })();
  b.box('cuoc', [.5, .4, .05], [end[0], Math.max(.2, end[1] - .02), end[2] + .06], 'steel', [-8, yaw, 0], .008);
  b.cyl('tay_cang', .02, .6, 'x', [end[0] - .12, end[1] + .18, end[2] + .5], 'steel_bright', 12, [0, yaw, 0]);
  b.op({ op: 'rotate', part: 'tay_cang', axis: 'y', deg: yaw, pivot: [end[0] - .12, end[1] + .18, end[2] + .5] });
  b.op({ op: 'boolean', a: 'cang', b: 'cuoc', mode: 'union' });
  for (const id of ['cang', 'tay_cang']) b.mirror(id);
  b.box('nep_cang', [.9, .08, .08], [0, WR + .1, -1.1], 'steel', [0, 0, 0], .006);
  // bánh xe quay nâng nòng (trái), quay hướng (phải), ống ngắm có hộp đỡ
  b.rev('banh_nang', [[.012, -.012], [.095, -.012], [.1, 0], [.095, .012], [.012, .012]], 'x', [-.3, .94, -.12], 'steel_bright', 20);
  b.cyl('truc_nang', .02, .24, 'x', [-.27, .94, -.12], 'steel_dark', 12);
  b.cyl('chot_nang', .012, .08, 'y', [-.31, 1.0, -.12], 'steel_bright', 10);
  b.rev('banh_huong', [[.012, -.012], [.09, -.012], [.095, 0], [.09, .012], [.012, .012]], 'x', [.31, .78, -.2], 'steel_bright', 20);
  b.cyl('truc_huong', .02, .24, 'x', [.28, .78, -.2], 'steel_dark', 12);
  b.box('hop_ngam', [.07, .09, .3], [.22, H + .2, -.3], 'steel', [0, 0, 0], .008);
  b.cyl('ong_ngam', .026, .26, 'z', [.22, H + .26, -.52], 'steel_dark', 14);
  b.finish('phao');
  const materials = {
    steel: { finish: 'metal', color: '#3c3e3a' }, steel_dark: { finish: 'metal', color: '#222421' }, steel_bright: { finish: 'metal', color: '#7a7d77' },
    paint: { finish: 'paint', color: PAINT[nat] || '#555a40' }, rubber: { finish: 'matte', color: '#1b1b1a' },
  };
  return { name: 'pháo lựu dã chiến hai càng 105 mm (mẫu dự phòng)', materials, steps: b.steps };
}

const SEEDS = { howitzer };
const seed = (kind, nat) => (SEEDS[kind] ? SEEDS[kind](nat) : null);

module.exports = { seed, PAINT };
