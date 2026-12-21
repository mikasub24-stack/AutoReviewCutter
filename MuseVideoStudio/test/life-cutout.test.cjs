'use strict';
// Nhân vật 3D của Muse tách nền cho ảnh bìa: chọn vai, dựng hai cảnh A/B cùng góc máy (kiểm bằng bộ luật Live3D), tách nền bằng phần khác nhau, ghép bố cục.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const Cutout = require('../src/life-cutout.cjs');
const Text = require('../src/life-thumb-text.js');
const NativePreflight = require('../src/life-native-preflight.cjs');
const { checkNativeScene } = require('../src/life-native-validate.js');
const read = f => fs.readFileSync(path.join(__dirname, '..', 'src', f), 'utf8');

const unit = (id, side, kind, count, at) => ({ id, side, kind, count, formation: kind === 'infantry' ? 'scatter' : 'column', spacing: 3, keys: [{ p: 0, at, do: 'move' }, { p: 40, at: [at[0] + 6, at[1] + 6], do: 'hold' }] });
const stage = units => ({
  version: 1, seed: 5,
  period: { year: 1969, regions: ['Australia', 'North Vietnam'], items: [
    { id: 'tank_centurion', kind: 'vehicle', region: 'Australia', from: 1946, to: 1975 },
    { id: 'truck_recovery', kind: 'vehicle', region: 'Australia', from: 1950, to: 1975 },
    { id: 'vn_officer_wardrobe', kind: 'wardrobe', region: 'North Vietnam', from: 1960, to: 1975, actor: 'nva_officer' }] },
  terrain: { size: [150, 120], height: 0, relief: 0.3, mat: 'ground', texture: 'leafy_grass' },
  materials: { ground: { finish: 'ground', color: '#6b5f45' }, house_brick: { finish: 'brick', color: '#cbb99a' } },
  objects: [{ id: 'village_house_1', kind: 'shelter', at: [-18, 0, 24], size: [10, 5, 8], style: 'house', roof: 'tile', mat: 'house_brick', architecture: { country: 'Vietnam', region: 'Phuoc Tuy', period: '1969', wall: 'plaster', entry: 'tallWindows', porch: true, pitch: 0.35 } }],
  light: { sky: '#a8b8c0', key: '#f0d8b8', fill: '#8aa0aa', sun: [-22, 16, 10], strength: 1.9, fog: 90, atmosphere: { mode: 'broken', coverage: 0.4, seed: 9104 } },
  cameraMode: 'film', battle: { units, events: [{ kind: 'shell', p: 20, at: [0, 0] }] }
});
const timeline = (era = 'vietnam') => ({
  era, fps: 30, W: 1920, H: 1080, total: 60, sides: [{ id: 'au' }, { id: 'vn' }], eras: [{ title: 'Road' }, { title: 'Village' }],
  scenes: [
    { t0: 0, t1: 20, place: 'battlefield', fx: 'gunfire', cam: { mode: 'pan_l', focus: 'nva_officer' }, nativeStage: stage([unit('d_company', 'a', 'infantry', 12, [0, -20]), unit('opposing_troops', 'b', 'infantry', 12, [0, 18])]), actors: [{ id: 'nva_officer' }] },
    { t0: 20, t1: 40, place: 'battlefield', fx: 'gunfire', nativeStage: stage([unit('d_company', 'a', 'infantry', 16, [0, -20]), unit('centurion_tanks', 'a', 'tank', 4, [-14, -26]), unit('recovery', 'a', 'truck', 2, [8, -30]), unit('opposing_troops', 'b', 'infantry', 16, [0, 18])]), actors: [] }
  ]
});

test('chọn vai: cùng MỘT cảnh có lính ta + quân địch + xe tăng; mỗi vai đúng phe', () => {
  const cast = Cutout.pickCast(timeline());
  assert.deepEqual(cast.map(c => c.role), ['hero', 'ride', 'foe']);
  assert.ok(cast.every(c => c.scene === 1), 'cảnh đủ cả ba vai');
  const by = Object.fromEntries(cast.map(c => [c.role, c]));
  assert.equal(by.hero.side, 'a'); assert.equal(by.hero.kind, 'infantry');
  assert.equal(by.foe.side, 'b'); assert.equal(by.foe.kind, 'infantry');
  assert.equal(by.ride.kind, 'tank', 'xe tăng nổi hơn xe tải');
  assert.equal(by.ride.unit, 'centurion_tanks');
});

test('truyện cổ đại không có xe: chỉ còn lính ta và quân địch; không có cảnh trận đánh thì không vai nào', () => {
  const t = timeline('ancient'); t.scenes = [t.scenes[0]];
  assert.deepEqual(Cutout.pickCast(t).map(c => c.role), ['hero', 'foe']);
  assert.deepEqual(Cutout.pickCast({ scenes: [{ nativeStage: { terrain: {} } }, {}] }), []);
  assert.deepEqual(Cutout.pickCast({}), []);
});

test('cảnh dựng riêng: qua bộ luật Live3D, nhân vật đứng trước máy ở A và ra sau lưng máy ở B, mọi thứ khác y hệt', () => {
  const t = timeline(), cast = Cutout.pickCast(t);
  for (const pick of cast) {
    const A = Cutout.cutoutTimeline(t, pick, 'A'), B = Cutout.cutoutTimeline(t, pick, 'B');
    for (const r of [A, B]) {
      assert.doesNotThrow(() => NativePreflight.assertNativeStages(r.timeline), pick.role);
      const st = r.timeline.scenes[0].nativeStage;
      assert.doesNotThrow(() => checkNativeScene(st, []));
      assert.equal(st.cameraMode, 'script'); assert.equal(st.cameras.length, 1);
      assert.deepEqual(st.battle.events, [], 'không đạn pháo, không khói lửa ngẫu nhiên');
      assert.equal(st.objects.length, 1, 'nền trống, chỉ một vật nhỏ ngoài khung hình');
      assert.equal(st.terrain.relief, 0, 'đất phẳng để máy quay cố định');
      assert.deepEqual(r.timeline.scenes[0].actors, []);
      assert.equal(r.timeline.scenes[0].captions.length, 0);
      assert.ok(!r.timeline.scenes[0].nativeStage.period.items.some(i => i.actor), 'bỏ phục trang gắn nhân vật có tên');
      assert.ok(r.timeline.scenes[0].nativeStage.period.items.some(i => i.id === 'tank_centurion'), 'giữ mẫu xe theo thời kỳ');
    }
    const sa = A.timeline.scenes[0].nativeStage, sb = B.timeline.scenes[0].nativeStage, cam = sa.cameras[0];
    assert.deepEqual(sa.cameras, sb.cameras, 'cùng một góc máy');
    const ua = sa.battle.units.find(u => u.id === pick.unit), ub = sb.battle.units.find(u => u.id === pick.unit);
    assert.deepEqual(ua.keys[0].at, [0, 0]);
    assert.ok(ub.keys[0].at[1] > cam.eye[2] + 20, 'ở B nhân vật nằm sau lưng máy (' + ub.keys[0].at + ')');
    for (const u of sb.battle.units) assert.ok(u.keys[0].at[1] > cam.eye[2] + 20 && Math.abs(u.keys[0].at[0]) <= 135 && u.keys[0].at[1] <= 120, `${u.id} ngoài khung hình, trong khu cảnh`);
    for (const u of sa.battle.units.filter(u => u.id !== pick.unit)) assert.ok(u.keys[0].at[1] > cam.eye[2] + 20, 'đơn vị khác cũng ở sau máy');
    assert.deepEqual(sa.battle.units.filter(u => u.id !== pick.unit), sb.battle.units.filter(u => u.id !== pick.unit), 'đơn vị khác y hệt ở A và B');
    assert.equal(ua.count, ub.count);
    assert.deepEqual(sa.battle.units.map(u => [u.id, u.side, u.kind]), t.scenes[1].nativeStage.battle.units.map(u => [u.id, u.side, u.kind]), 'giữ nguyên id, phe, loại');
    assert.ok(cam.eye[2] > 0 && cam.target[2] === 0 && cam.fov >= 23 && cam.fov <= 64);
    assert.equal(A.liveAt, Cutout.SECONDS); assert.ok(A.seconds > A.liveAt);
  }
  const hero = Cutout.cutoutTimeline(t, cast[0], 'A').timeline.scenes[0].nativeStage.battle.units.find(u => u.id === 'd_company');
  assert.equal(hero.count, 1, 'cận cảnh một người');
  const foe = Cutout.cutoutTimeline(t, cast[2], 'A').timeline.scenes[0].nativeStage.battle.units.find(u => u.id === 'opposing_troops');
  assert.equal(foe.count, 3, 'nhóm địch ba người');
  assert.deepEqual(hero.keys[0].face, [0, 40], 'lính quay mặt về phía máy');
});

test('không sửa dữ liệu gốc; khu cảnh nhỏ vẫn đặt đơn vị trong khu cảnh; thiếu đơn vị thì báo lỗi rõ', () => {
  const t = timeline(), before = JSON.stringify(t), cast = Cutout.pickCast(t);
  Cutout.cutoutTimeline(t, cast[1], 'A'); Cutout.cutoutTimeline(t, cast[1], 'B');
  assert.equal(JSON.stringify(t), before);
  const small = timeline(); small.scenes[1].nativeStage.terrain.size = [20, 20];
  const r = Cutout.cutoutTimeline(small, cast[0], 'B');
  for (const u of r.timeline.scenes[0].nativeStage.battle.units) assert.ok(Math.abs(u.keys[0].at[0]) <= 70 && Math.abs(u.keys[0].at[1]) <= 70, u.id + ' trong khu cảnh nhỏ');
  assert.throws(() => Cutout.cutoutScene(t, { scene: 0, unit: 'khong_co', role: 'hero' }, 'A'), /Không thấy đơn vị/);
  assert.throws(() => Cutout.cutoutScene(t, { scene: 9, unit: 'x', role: 'hero' }, 'A'), /không có trận đánh/);
  assert.equal(Cutout.fileName({ role: 'hero' }, 'A'), 'cat-hero-a.jpg');
  assert.equal(Cutout.fileName({ role: 'ride' }, 'B'), 'cat-ride-b.jpg');
});

// ---- tách nền bằng hiệu hai ảnh ----------------------------------------------------------------------------------------------------------
const W = 480, H = 270;
function rng(seed) { let s = seed; return () => { s = (s * 1664525 + 1013904223) >>> 0; return s / 4294967296; }; }
function pair({ noise = 0, body = [92, 84, 52] } = {}) {
  const r = rng(11), n = W * H, B = new Uint8ClampedArray(n * 4), A = new Uint8ClampedArray(n * 4);
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) { const i = (y * W + x) * 4; B[i] = 60 + y / H * 20; B[i + 1] = 90 + Math.sin(x / 30) * 10 + y / H * 30; B[i + 2] = 45; B[i + 3] = 255; }
  A.set(B);
  if (noise) for (let i = 0; i < n * 4; i++) if (i % 4 !== 3) { A[i] += Math.round((r() - 0.5) * noise); B[i] += Math.round((r() - 0.5) * noise); }
  const set = (x, y, c) => { const i = (y * W + x) * 4; A[i] = c[0]; A[i + 1] = c[1]; A[i + 2] = c[2]; };
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
    const bodyIn = ((x - 225) / 38) ** 2 + ((y - 150) / 82) ** 2 < 1, head = ((x - 225) / 17) ** 2 + ((y - 57) / 20) ** 2 < 1, boots = x > 200 && x < 250 && y > 225 && y < 240;
    const hole = ((x - 225) / 6) ** 2 + ((y - 140) / 6) ** 2 < 1, shadow = x > 250 && x < 325 && y > 220 && y < 240;
    if (hole) continue;
    if (bodyIn || head) set(x, y, body); if (boots) set(x, y, [18, 16, 14]);
    if (shadow && !bodyIn) { const i = (y * W + x) * 4; A[i] = B[i] * 0.55; A[i + 1] = B[i + 1] * 0.55; A[i + 2] = B[i + 2] * 0.55; }
  }
  return { A, B };
}

test('tách nền: giữ thân, đầu, giày tối, lấp lỗ trùng màu nền; bỏ bóng đổ và nền', () => {
  const { A, B } = pair({ noise: 8 }), m = Text.diffMatte(A, B, W, H);
  assert.ok(m, 'tách được');
  const at = (x, y) => m.alpha[y * W + x];
  assert.equal(at(225, 150), 255, 'thân'); assert.equal(at(225, 57), 255, 'đầu'); assert.equal(at(225, 232), 255, 'giày tối');
  assert.equal(at(225, 140), 255, 'lỗ trùng màu nền bên trong người được lấp');
  assert.equal(at(285, 230), 0, 'bóng đổ xuống đất bị loại');
  assert.equal(at(60, 60), 0); assert.equal(at(420, 200), 0);
  assert.ok(m.box[0] >= 180 && m.box[2] <= 270 && m.box[1] >= 30 && m.box[3] <= 245, 'khung bao sát người: ' + m.box);
  assert.ok(m.coverage > 0.05 && m.coverage < 0.2);
});

test('tách nền: hai ảnh giống hệt, khác hết khung, chỉ có nhiễu, đều trả null (không ghép hình hỏng)', () => {
  const { A, B } = pair({ noise: 8 });
  assert.equal(Text.diffMatte(B, B, W, H), null, 'giống hệt');
  assert.equal(Text.diffMatte(new Uint8ClampedArray(W * H * 4).fill(255), B, W, H), null, 'khác hết khung');
  const r = rng(3), A2 = new Uint8ClampedArray(B), B2 = new Uint8ClampedArray(B);
  for (let i = 0; i < A2.length; i++) if (i % 4 !== 3) { A2[i] += Math.round((r() - 0.5) * 8); B2[i] += Math.round((r() - 0.5) * 8); }
  assert.equal(Text.diffMatte(A2, B2, W, H), null, 'chỉ nhiễu');
  assert.equal(Text.diffMatte(new Uint8ClampedArray(10), B, W, H), null);
  assert.equal(Text.diffMatte(A, B, 0, 0), null);
});

test('tách nền: không nhiễu cũng tách đúng; không phụ thuộc vào ngưỡng cố định (ảnh render sạch)', () => {
  const { A, B } = pair({ noise: 0 }), m = Text.diffMatte(A, B, W, H);
  assert.ok(m); assert.equal(m.alpha[150 * W + 225], 255); assert.equal(m.alpha[230 * W + 285], 0);
});

// ---- ghép bố cục ----------------------------------------------------------------------------------------------------------------------
function ctxProxy() {
  const calls = [];
  const g = new Proxy({}, {
    get(t, k) {
      if (k in t) return t[k];
      if (k === 'calls') return calls;
      if (k === 'measureText') return s => ({ width: s.length * 68 * (parseFloat((g._font || '').replace(/^900 (\d+(\.\d+)?)px.*/, '$1')) || 100) / 100 });
      if (['createLinearGradient', 'createRadialGradient'].includes(k)) return () => ({ addColorStop() {} });
      return (...a) => { calls.push([k, ...a]); };
    },
    set(t, k, v) { if (k === 'font') t._font = v; t[k] = v; if (k === 'fillStyle') calls.push(['fillStyle', v]); return true; }
  });
  return g;
}

test('ghép: hero to ở tiền cảnh trái, xe giữa đo theo bề ngang, địch bên phải; dải chữ phủ đáy; mọi nhân vật nằm trong khung', () => {
  const back = { width: 1344, height: 768 }, person = { cv: { id: 1 }, w: 500, h: 800 }, car = { cv: { id: 2 }, w: 900, h: 380 };
  for (let index = 0; index < 3; index++) {
    const g = ctxProxy(), r = Text.composeCut(g, { back, cuts: { hero: person, ride: car, foe: person }, index, lines: ['WHY BLAKE', 'TANKS WITHDREW'] });
    assert.equal(r.placed.length, 3);
    const by = Object.fromEntries(r.placed.map(p => [p.who, p]));
    for (const p of r.placed) { assert.ok(p.x + p.w > 0 && p.x < 1920, `${p.who} nằm trong khung ngang`); assert.ok(p.y < 1080 && p.y + p.h > 0, `${p.who} trong khung dọc`); assert.ok(p.h <= 1080 * 1.25 + 1); }
    assert.ok(by.ride.w <= 1920 * 0.65 && by.ride.w >= 1920 * 0.38, `xe theo bề ngang: ${Math.round(by.ride.w)}`);
    assert.ok(r.text.font >= 70 && r.text.font <= 1080 * 0.13, 'chữ gọn: ' + r.text.font);
    assert.deepEqual(r.text.lines, ['WHY BLAKE', 'TANKS WITHDREW']);
    assert.ok(r.text.box.y1 >= 1080 - 1 && r.text.box.y0 < 1080 * 0.78 && r.text.box.y0 > 1080 * 0.65, 'dải đỏ ở đáy ảnh');
    assert.ok(g.calls.filter(c => c[0] === 'drawImage').length >= 4, 'nền + 3 nhân vật');
    assert.ok(g.calls.some(c => c[0] === 'fillText' && c[1] === 'WHY BLAKE') && g.calls.some(c => c[0] === 'fillText' && c[1] === 'TANKS WITHDREW'));
  }
  const first = Text.composeCut(ctxProxy(), { back, cuts: { hero: person, ride: car, foe: person }, index: 0, lines: ['A', 'B'] });
  const hero = first.placed.find(p => p.who === 'hero'), foe = first.placed.find(p => p.who === 'foe');
  assert.ok(hero.h > foe.h && hero.x < 1920 * 0.3, 'ảnh 1: hero to bên trái');
  assert.equal(first.placed[first.placed.length - 1].who, 'hero', 'nhân vật gần (to) vẽ sau cùng');
});

test('ghép: thiếu vai, thiếu cả nhân vật, một dòng chữ, không chữ đều vẫn ghép được', () => {
  const back = { width: 1344, height: 768 }, person = { cv: { id: 1 }, w: 500, h: 800 };
  const some = Text.composeCut(ctxProxy(), { back, cuts: { foe: person }, index: 1, lines: ['SOLO'] });
  assert.deepEqual(some.placed.map(p => p.who), ['foe']);
  assert.equal(some.text.lines.length, 1);
  assert.ok(some.text.box.y0 > 1080 * 0.78, 'một dòng: dải thấp hơn');
  const none = Text.composeCut(ctxProxy(), { back, cuts: {}, index: 2, lines: [] });
  assert.deepEqual(none.placed, []); assert.equal(none.text.font, 0);
  assert.doesNotThrow(() => Text.composeCut(ctxProxy(), { back, index: 7, lines: ['X'] }));
});

test('nối dây: IPC lifeThumbCut dựng hai lần mỗi vai bằng renderStill của Live3D, nhớ lại để dùng chung 3 ảnh, vai lỗi thì bỏ', () => {
  const life = read('life-main.cjs');
  assert.match(life, /const Cutout = require\('\.\/life-cutout\.cjs'\)/);
  assert.match(life, /Cutout\.pickCast\(timeline\)/);
  assert.match(life, /for\(const variant of \['A','B'\]\)/);
  assert.match(life, /Cutout\.cutoutTimeline\(timeline,pick,variant\)/);
  assert.match(life, /NativePreflight\.assertNativeStages\(built\.timeline\)/);
  assert.match(life, /renderStill\(\{dir:dirOf\(id\),requireLive3D:true,fps:timeline\.fps,timeline:\{\.\.\.built\.timeline,W:1920,H:1080,total:1\/timeline\.fps,thumbPhase:built\.liveAt\/built\.seconds,thumbDur:built\.seconds,thumbLiveAt:built\.liveAt,thumbLiveStrict:true\}/);
  assert.match(life, /Cutout\.fileName\(pick,'A'\)/);
  assert.match(life, /data\?\.force!==true/);
  assert.match(life, /catch\(e\)\{ lastError=/);
  const ui = read('life-ui.js');
  assert.match(ui, /ctx\.cuts !== undefined/, 'dựng một lần cho cả 3 ảnh');
  assert.match(ui, /lifeThumbText\.makeCutout\(a, b\)/);
});
