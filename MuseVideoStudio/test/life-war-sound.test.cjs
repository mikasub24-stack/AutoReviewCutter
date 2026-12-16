// Tiếng động truyện chiến tranh: khớp giờ bắn / giờ pháo nổ với bộ vẽ Blender, nền theo thời tiết, WAV hợp lệ.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const W = require('../src/life-war-sound.cjs');

const timeline = () => ({
  visualSeed: 12345, total: 14, fps: 6, era: 'ww2', weather: 'light rain at dusk',
  scenes: [
    { t0: 0, t1: 8, place: 'trench', tod: 'evening', fx: 'shelling', actors: [
      { id: 'a', role: 'soldier', keys: [{ f: 0, at: 'stand1', pose: 'hold_rifle' }, { f: .5, at: 'stand3', pose: 'walk_rifle' }] },
      { id: 'd', role: 'soldier', keys: [{ f: 0, at: 'stand2', pose: 'fire_rifle' }] }] },
    { t0: 8, t1: 14, place: 'jungle', tod: 'night', fx: 'gunfire', actors: [{ id: 'a', role: 'soldier', keys: [{ f: 0, at: 'stand1', pose: 'hold_rifle' }] }] },
  ],
});

test('assignWarFx ghi fireShift cho từng người và giờ pháo nổ cho cảnh pháo kích, ổn định theo hạt giống', () => {
  const a = W.assignWarFx(timeline()), b = W.assignWarFx(timeline());
  assert.deepEqual(a, b);
  assert.ok(a.scenes[0].actors.every(x => x.fireShift >= 0 && x.fireShift < 1.9));
  const n = Math.max(2, Math.min(5, Math.floor(8 / 3.2)));
  assert.equal(a.scenes[0].fxTimes.length, n);
  assert.ok(a.scenes[0].fxTimes.every(t => t > 0 && t < 8) && a.scenes[0].fxTimes.every((t, i, l) => !i || t > l[i - 1]));
  assert.equal(a.scenes[1].fxTimes, undefined);
});

test('lượt bắn khớp công thức fire_clock: (thời gian + fireShift) % 1.9 rơi đúng vào 0, 0.2, 0.4', () => {
  const t = W.assignWarFx(timeline()), cues = W.warCues(t).filter(c => c.kind === 'rifle');
  assert.ok(cues.length >= 12, 'người bắn suốt 8 giây phải có nhiều lượt');
  const shift = t.scenes[0].actors[1].fireShift;
  for (const c of cues) {
    const phase = (c.t + shift) % W.FIRE_PERIOD;
    assert.ok(W.FIRE_SHOTS.some(s => Math.abs(phase - s) < 1e-6 || Math.abs(phase - s - W.FIRE_PERIOD) < 1e-6), `lượt bắn lệch pha ở ${c.t}`);
    assert.ok(c.t >= 0 && c.t < 8);
  }
});

test('pháo nổ: tiếng hú đến trước giờ nổ đúng độ dài hú; súng xa chỉ ở cảnh gunfire; nền có mưa khi thời tiết mưa', () => {
  const t = W.assignWarFx(timeline()), cues = W.warCues(t);
  const shells = cues.filter(c => c.kind === 'shell');
  assert.equal(shells.length, t.scenes[0].fxTimes.length);
  shells.forEach((c, i) => assert.ok(Math.abs(c.t - Math.max(0, t.scenes[0].fxTimes[i] - W.SHELL_LEAD)) < 1e-9));
  const far = cues.filter(c => c.kind === 'farGun');
  assert.ok(far.length >= 3 && far.every(c => c.t >= 8 && c.t < 14));
  const beds = cues.filter(c => c.kind === 'warbed');
  assert.equal(beds.length, 2);
  assert.ok(beds.every(c => c.rain === true));
  assert.equal(W.warCues({ ...t, weather: 'clear and dry' }).find(c => c.kind === 'warbed').rain, false);
  assert.ok(cues.some(c => c.kind === 'steps'), 'đi bộ thì có bước chân');
});

test('warSound trả về WAV hợp lệ, dài bằng video, không im lặng và không vỡ tiếng', () => {
  const t = W.assignWarFx(timeline()), wav = W.warSound(t, 16000);
  assert.equal(wav.toString('latin1', 0, 4), 'RIFF');
  assert.equal(wav.readUInt32LE(24), 16000);
  const frames = (wav.length - 44) / 4;
  assert.equal(frames, Math.ceil(14 * 16000));
  let peak = 0, sum = 0;
  for (let i = 0; i < frames; i += 7) { const v = Math.abs(wav.readInt16LE(44 + i * 4)); peak = Math.max(peak, v); sum += v; }
  assert.ok(peak > 3000 && peak <= 32767, 'có tiếng');
  assert.ok(sum / (frames / 7) > 30, 'không im lặng');
});

test('ba bản nhạc căng thẳng có sẵn trong assets/audio và truyện chiến tranh tự dùng khi không chọn file nhạc', () => {
  for (const n of [1, 2, 3]) assert.ok(fs.statSync(path.join(__dirname, '..', 'assets', 'audio', `war_tension_${n}.mp3`)).size > 500000);
  const svc = fs.readFileSync(path.join(__dirname, '..', 'src', 'life-service.cjs'), 'utf8');
  assert.match(svc, /builtinWarMusic\(timeline\)/);
  const pkg = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'package.json'), 'utf8'));
  assert.ok((pkg.build.extraResources || []).some(r => r.to === 'life-assets/audio' && r.from === 'assets/audio'));
});

test('Live3D: cảnh có sự kiện âm thanh dùng sự kiện đúng giờ; cảnh không có giữ công thức; mưa giông có sấm', () => {
  const WS = require('../src/life-war-sound.cjs');
  const tl = { visualSeed: 3, total: 20, weather: '', scenes: [
    { t0: 0, t1: 10, tod: 'day', place: 'forest', fx: 'gunfire', war: { weather: 'storm' }, actors: [] },
    { t0: 10, t1: 20, tod: 'day', place: 'forest', fx: 'gunfire', war: {}, actors: [] } ] };
  const ev = [{ t: 1, kind: 'engine', seconds: 1.25, pan: .2, gain: .5 }, { t: 2.5, kind: 'cannon', gain: 9 }, { t: 3, kind: 'nonsense' }];
  const c = WS.liveCues(tl, ev);
  assert.ok(c.some(x => x.kind === 'engine' && x.t === 1));
  assert.ok(c.find(x => x.kind === 'cannon').gain <= 2);
  assert.ok(!c.some(x => x.kind === 'nonsense'));
  assert.ok(c.some(x => x.kind === 'thunder' && x.t < 10));
  assert.ok(!c.some(x => x.kind === 'thunder' && x.t >= 10));
  assert.ok(c.some(x => x.kind === 'farGun' && x.t >= 10));        // cảnh 2 không có sự kiện Live3D: vẫn có tiếng súng xa theo công thức
  assert.ok(!c.some(x => x.kind === 'farGun' && x.t < 10));          // cảnh 1 dùng sự kiện Live3D, không chồng tiếng đoán
  assert.ok(c.some(x => x.kind === 'warbed' && x.t < 10 && x.rain)); // mưa theo thời tiết của từng cảnh
  assert.ok(c.filter(x => x.kind === 'warbed' && x.t >= 10).every(x => !x.rain));
  assert.ok(WS.warSound(tl, 8000, { events: ev }).length > 44);
});

test('Live3D: cảnh Live3D đã vẽ mà im tiếng (cảnh lặng) không bị chèn tiếng súng đoán; tiếng nền dưới lời kể nhỏ đi', () => {
  const WS = require('../src/life-war-sound.cjs');
  const tl = { visualSeed: 5, total: 20, weather: '', scenes: [
    { t0: 0, t1: 10, tod: 'day', place: 'warcamp', fx: 'gunfire', war: {}, actors: [], captions: [{ t0: 2, t1: 6, text: 'x' }] },
    { t0: 10, t1: 20, tod: 'day', place: 'warcamp', fx: 'gunfire', war: {}, actors: [] } ] };
  const c = WS.liveCues(tl, [{ t: 3, kind: 'farGun', gain: 1 }, { t: 3, kind: 'farGun', gain: 1 }], [0, 1]);
  assert.ok(!c.some(x => x.kind === 'farGun' && x.t >= 10));      // cảnh 2 Live3D vẽ không có tiếng súng: không đoán thêm
  const fg = c.filter(x => x.kind === 'farGun' && x.t < 10);
  assert.equal(fg.length, 1);                                       // sự kiện trùng (hai lô vẽ cùng cảnh) chỉ tính một
  assert.equal(fg[0].gain, .5);                                     // tiếng nền trùng lời kể nhỏ đi một nửa
});
