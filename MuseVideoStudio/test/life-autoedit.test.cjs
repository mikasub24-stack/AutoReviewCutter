'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const { execFileSync } = require('node:child_process');
const AE = require('../src/life-autoedit.cjs');

const tl = scenes => ({ scenes: scenes.map((s, i, a) => ({ t0: s[0], t1: s[1], place: s[2] || 'mountain', tod: s[3] || 'day', captions: s[4] || [] })) });
const look = (luma, motion = 4, fx = .5, fy = .5) => ({ luma, motion, fx, fy });

test('Tự dựng: cắt theo nhịp lời ở đầu từng câu kể, câu dài chia đều ~2,9 giây, khung rộng / chặt xen kẽ', () => {
  const caps = [{ t0: 0.4, t1: 3, text: 'a' }, { t0: 3.2, t1: 5, text: 'b' }, { t0: 5.5, t1: 12, text: 'c' }, { t0: 13, t1: 13.8, text: 'd' }];
  const cuts = AE.cutsOf({ captions: caps }, 0, 14);
  assert.deepEqual(cuts.slice(0, 2), [0, 3.2], 'câu đầu sát đầu cảnh không cắt thêm');
  assert.ok(cuts.includes(5.5), 'đầu câu thành cú cắt');
  assert.ok(!cuts.includes(13), 'câu cuối sát hết cảnh không cắt (còn dưới 1,2 giây)');
  const gaps = cuts.map((c, k) => (cuts[k + 1] || 14) - c);
  assert.ok(gaps.every(g => g >= 1.6 && g <= 4.4), 'mỗi cú máy 1,6–4,4 giây: ' + gaps);
  const shots = AE.plan(tl([[0, 14, 'mountain', 'day', caps], [14, 20, 'mountain']]), []);
  assert.equal(shots.length, cuts.length + 2);
  shots.forEach((s, k) => { assert.equal(s.zb, k % 2 ? .12 : 0); assert.equal(s.push, k % 2 ? -.05 : .07); });
  assert.equal(shots[0].punch, 0, 'cú đầu phim không giật');
  assert.ok(shots.slice(1).every((s, k) => s.punch === ((k + 1) % 2 ? .08 : 0) || s.t0 === 14), 'cú chặt giữa cảnh giật nhẹ, cú rộng không');
  for (let k = 1; k < shots.length; k++) assert.equal(shots[k].t0, shots[k - 1].t1, 'cú máy nối liền');
});

test('Tự dựng: chớp trắng khi đổi nơi, chớp đen khi đổi giờ, cách nhau ít nhất ba cảnh, chỉ ở cú đầu cảnh', () => {
  const shots = AE.plan(tl([[0, 4, 'mountain'], [4, 8, 'fortress'], [8, 12, 'mountain'], [12, 16, 'mountain'], [16, 20, 'mountain', 'night']]), []);
  const first = i => shots.find(s => s.i === i);
  assert.equal(first(1).tr, 'flash');
  assert.equal(first(2).tr, '', 'chỗ đổi nơi sát ngay sau không chớp thêm');
  assert.equal(first(4).tr, 'black');
  assert.equal(first(4).punch, 0, 'chớp đen thì không giật zoom');
  assert.equal(shots.filter(s => s.tr).length, 2);
});

test('Tự dựng: câu có số / chấm than mở cú máy thì giật mạnh; rơi giữa cú máy thì giật đúng lúc đọc', () => {
  const caps = [{ t0: 10.1, t1: 11, text: 'They held.' }, { t0: 12, t1: 13, text: '500 men!' }];
  const shots = AE.plan(tl([[10, 14.2, 'mountain', 'day', caps]]), []);
  assert.equal(shots[1].t0, 12); assert.equal(shots[1].punch, .14);
  const one = AE.plan(tl([[10, 13, 'mountain', 'day', [{ t0: 11.2, t1: 12.5, text: 'At 3 a.m.' }]]]), []);
  assert.equal(one.length, 1, 'còn dưới 1,2 giây sau câu: không cắt');
  assert.deepEqual(one[0].beats, [[1.2, .1]]);
});

test('Tự dựng: khung chặt nhắm chủ thể (có giới hạn), lia ngang chỉ khi máy quay đứng yên', () => {
  const moving = AE.plan(tl([[0, 2.5], [2.5, 5]]), [look(.46, 6, .95, .1), look(.46, 6, .95, .1)]);
  assert.equal(moving[1].fx, .7); assert.equal(moving[1].fy, .38); assert.ok(moving.every(s => !s.pan));
  const still = AE.plan(tl([[0, 2.9]]), [look(.46, .4)]);
  assert.equal(still[0].pan, .7); assert.equal(still[0].zb, .12); assert.equal(still[0].push, 0);
});

test('Tự dựng: cân sáng theo giờ trong ngày, cảnh đêm không bị làm sáng như ban ngày', () => {
  const shots = AE.plan(tl([[0, 4, 'm', 'day'], [4, 8, 'm', 'night'], [8, 12, 'm', 'day']]), [look(.30), look(.22), look(.75)]);
  const br = i => shots.filter(s => s.i === i).map(s => s.br);
  assert.ok(br(0).every(v => v === .07));
  assert.ok(br(1).every(v => v === 0), 'đêm tối sẵn: giữ nguyên');
  assert.ok(br(2).every(v => v < 0));
});

test('Tự dựng tắt từng phần thì bộ lọc trống, khâu xuất như cũ', () => {
  const shots = AE.plan(tl([[0, 5], [5, 10, 'fortress']]), [look(.2), look(.2)], { motion: false, trans: false, light: false });
  assert.equal(AE.motionFilter(shots), '');
  assert.equal(AE.lightFilter(shots), '');
  assert.equal(AE.videoFilter({ shots, finish: 'scale=1920:1080:flags=lanczos,framerate=fps=30', look: 'eq=contrast=1.1' }), 'scale=1920:1080:flags=lanczos,framerate=fps=30,eq=contrast=1.1');
});

test('Tự dựng: bước phóng 720p của «Chất lượng vẽ» được thay bằng phóng theo cảnh, nội suy và màu giữ nguyên thứ tự', () => {
  const shots = AE.plan(tl([[0, 5], [5, 10, 'fortress']]), []);
  const vf = AE.videoFilter({ shots, finish: 'scale=1920:1080:flags=lanczos,framerate=fps=30', look: 'LOOK', subs: 'ass=subs.ass' });
  assert.ok(vf.startsWith("scale=w='2*trunc(1920*"));
  assert.ok(!vf.includes('scale=1920:1080:flags=lanczos'));
  const i = k => vf.indexOf(k);
  assert.ok(i('crop=1920:1080') < i('framerate') && i('framerate') < i('LOOK') && i('LOOK') < i('eq=eval=frame') && i('eq=eval=frame') < i('ass=subs.ass'));
});

test('Tự dựng: hệ số phóng theo đúng công thức AutoStudio (giật zoom thu về sau 0,32 giây)', () => {
  const s = { t0: 0, t1: 4, push: .08, punch: .12, beats: [[2, .1]], zb: 0, pan: 0, fx: .5, fy: .5 };
  assert.ok(Math.abs(AE.factorAt(s, 0) - 1.12) < 1e-9);
  assert.ok(Math.abs(AE.factorAt(s, .32) - 1.0064) < 1e-9);
  assert.ok(Math.abs(AE.factorAt(s, 2) - 1.04 * 1.1) < 1e-9);
  assert.ok(Math.abs(AE.factorAt(s, 4) - 1.08) < 1e-9);
});

let ffmpeg = 'ffmpeg';
try { execFileSync(ffmpeg, ['-version'], { stdio: 'ignore' }); } catch { ffmpeg = ''; }
test('Tự dựng: ffmpeg chạy được bộ lọc thật; chớp trắng đầu cảnh, phóng làm đổi hình', { skip: !ffmpeg && 'không có ffmpeg' }, () => {
  const shots = AE.plan(tl([[0, 1.5, 'mountain'], [1.5, 3, 'fortress', 'day', [{ t0: 2, t1: 3, text: '300 men!' }]]]), [look(.3, 5, .7, .4), look(.5, .5)]);
  const vf = AE.videoFilter({ shots, finish: 'scale=320:180', W: 320, H: 180 });
  const grab = t => execFileSync(ffmpeg, ['-v', 'error', '-f', 'lavfi', '-i', 'testsrc2=s=160x90:r=10:d=3', '-vf', vf + ',format=gray', '-ss', String(t), '-frames:v', '1', '-f', 'rawvideo', '-'], { maxBuffer: 1 << 20 });
  const mean = b => b.reduce((a, v) => a + v, 0) / b.length;
  const flash = grab(1.5), after = grab(1.9), plain = execFileSync(ffmpeg, ['-v', 'error', '-f', 'lavfi', '-i', 'testsrc2=s=160x90:r=10:d=3', '-vf', 'scale=320:180,format=gray', '-ss', '0', '-frames:v', '1', '-f', 'rawvideo', '-']);
  assert.equal(flash.length, 320 * 180);
  assert.ok(mean(flash) > 240, 'khung đầu cảnh sau chớp trắng gần như trắng: ' + mean(flash));
  assert.ok(mean(after) < 200, 'chớp tan sau 0,2 giây');
  const zoomed = grab(0);
  let diff = 0; for (let k = 0; k < zoomed.length; k++) diff += Math.abs(zoomed[k] - plain[k]);
  assert.ok(diff / zoomed.length > 3, 'khung đã phóng khác khung gốc');
});

test('Tự dựng: xem cảnh tính độ sáng, chuyển động, tâm chủ thể', () => {
  const W = 64, H = 36, N = W * H, raw = Buffer.alloc(N * 3, 100);
  for (let k = 1; k < 3; k++) for (let y = 4; y < 10; y++) for (let x = 50; x < 58; x++) raw[k * N + y * W + x] = 100 + 80 * k;
  const m = AE.measure(raw);
  assert.ok(m.luma > .38 && m.luma < .42);
  assert.ok(m.motion > 1);
  assert.ok(m.fx > .7 && m.fy < .35, JSON.stringify(m));
});

test('Tự dựng: cú cắt bắt đúng lúc giọng thật cất tiếng lại sau chỗ ngừng', () => {
  const v = []; for (let k = 0; k < 100; k++) v.push(k >= 40 && k < 47 ? 0 : .6);   // 20 mẫu/giây, giọng ngừng 2,0–2,35 giây
  assert.equal(AE.onsetNear({ t0: 10, fps: 20, v }, 12.2), 12.35);
  assert.equal(AE.onsetNear(null, 12.2), 12.2, 'không có đường giọng: giữ mốc cũ');
  assert.equal(AE.onsetNear({ t0: 10, fps: 20, v }, 14.5), 14.5, 'không có chỗ ngừng gần: giữ mốc cũ');
});

test('Tự dựng: nhận phe được câu kể nhắc tới (tên phe, đơn vị), khung chặt đặt phe đó vào giữa', () => {
  const tl0 = { sides: [{ id: 'persia', name: 'the Persians' }, { id: 'macedon', name: 'the Macedonians' }],
    scenes: [{ t0: 0, t1: 8, place: 'm', tod: 'day', nativeStage: { battle: { units: [{ id: 'alexander_force', side: 'b' }, { id: 'persian_troops', side: 'a' }] } },
      captions: [{ t0: 0, t1: 2.9, text: 'The pass was quiet.' }, { t0: 3, t1: 6, text: 'Alexander led his men forward while the Persians waited.' }, { t0: 6.1, t1: 8, text: 'x' }] }] };
  const T = AE.sideTerms(tl0);
  assert.equal(AE.mentioned('Alexander led his men forward while the Persians waited.', T), 'macedon');
  assert.equal(AE.mentioned('Persian troops held the wall', T), 'persia');
  assert.equal(AE.mentioned('Troops held the wall', T), null, 'chữ chung chung không tính là phe');
  const aims = [{ t: 3.5, kind: 'aim', s: { macedon: [.8, .3, 12], persia: [.2, .5, 5] } }, { t: 4, kind: 'aim', s: { macedon: [.8, .3, 10] } }];
  const shots = AE.plan(tl0, [], { aims });
  const tight = shots.find(s => s.t0 === 3);
  assert.equal(tight.zb, .2); assert.equal(tight.aim, 'macedon');
  assert.equal(tight.fx, 1, 'phe ở bên phải: khung cắt sát mép phải');
  assert.ok(tight.fy < .1, 'phe ở phía trên: khung cắt sát mép trên');
});

test('Tự dựng: khung phóng được cắt đúng quanh điểm chủ thể (không dính góc trên trái)', { skip: !ffmpeg && 'không có ffmpeg' }, () => {
  // khung 160x90: nửa trái đen, nửa phải trắng; cú máy đầu không phóng (khung đầu phim), cú sau phóng 2 lần về góc dưới phải → toàn trắng
  const shots = [{ t0: 0, t1: 1, push: 0, punch: 0, beats: [], fx: .5, fy: .5, pan: 0, zb: 0, tr: '', br: 0 }, { t0: 1, t1: 3, push: 0, punch: 0, beats: [], fx: 1, fy: 1, pan: 0, zb: 1, tr: '', br: 0 }];
  const vf = AE.motionFilter(shots, 160, 90);
  const src = 'color=c=black:s=160x90:r=10:d=3[a];color=c=white:s=80x90:r=10:d=3[b];[a][b]overlay=80:0';
  const grab = t => execFileSync(ffmpeg, ['-v', 'error', '-f', 'lavfi', '-i', src, '-vf', vf + ',format=gray', '-ss', String(t), '-frames:v', '1', '-f', 'rawvideo', '-'], { maxBuffer: 1 << 20 });
  const mean = b => b.reduce((a, v) => a + v, 0) / b.length;
  assert.ok(Math.abs(mean(grab(.5)) - 127) < 20, 'chưa phóng: nửa đen nửa trắng');
  assert.ok(mean(grab(2)) > 230, 'phóng về bên phải: chỉ còn phần trắng, ' + mean(grab(2)));
});
