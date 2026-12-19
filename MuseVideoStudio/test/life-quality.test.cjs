// «Chất lượng vẽ» cho truyện chiến tranh: ít khung / nhỏ hơn cho Blender, ffmpeg phóng + nội suy về 1080p 30 khung/giây.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const Q = require('../src/life-quality.cjs');
const Plan = require('../src/life-plan.js');
const { videoArgs } = require('../src/maphist-service.cjs');

test('ba mức chất lượng: đẹp nhất giữ nguyên 1080p 30 khung/giây; nhanh và cân bằng giảm số khung nhiều lần', () => {
  assert.deepEqual([Q.PRESETS.best.w, Q.PRESETS.best.h, Q.PRESETS.best.fps, Q.PRESETS.best.samples], [1920, 1080, 30, 24]);
  assert.equal(Q.finishFilter(Q.PRESETS.best), '');
  assert.equal(Q.presetOf('khong-co').id, 'balanced');
  // video 1007,9 giây như ảnh người dùng gửi (30.238 khung ở 30 khung/giây)
  const best = Q.plan('best', 1007.9), fast = Q.plan('fast', 1007.9), bal = Q.plan('balanced', 1007.9);
  assert.equal(best.frames, 30237); assert.equal(best.speedup, 1);
  assert.ok(fast.frames < best.frames / 2.4 && fast.speedup > 5, 'nhanh: ít nhất ~5,6 lần ít việc hơn: ' + fast.speedup);
  assert.ok(bal.frames === Math.ceil(1007.9 * 15) && bal.speedup > 4, 'cân bằng: ' + bal.speedup);
  assert.ok(Q.PRESETS.fast.fps < Q.PRESETS.balanced.fps && Q.PRESETS.balanced.fps < Q.PRESETS.best.fps);
});

test('bộ lọc ffmpeg phóng về 1920x1080 rồi nội suy lên 30 khung/giây, đặt trước màu phim; videoArgs đọc ảnh vào ở số khung đã vẽ', () => {
  const f = Q.finishFilter(Q.PRESETS.fast);
  assert.match(f, /^scale=1920:1080:flags=lanczos,framerate=fps=30:/);
  const args = videoArgs({ out: 'x.mp4', inFps: 12, vf: f + ',eq=contrast=1.1' });
  assert.equal(args[args.indexOf('-framerate') + 1], '12');
  assert.equal(args[args.indexOf('-r') + 1], '30');
  assert.ok(args[args.indexOf('-vf') + 1].startsWith('scale=1920:1080'));
  const plain = videoArgs({ out: 'x.mp4' });
  assert.equal(plain[plain.indexOf('-framerate') + 1], '30', 'không truyền inFps thì như cũ');
});

test('chạy ffmpeg thật: 24 ảnh 1280x720 ở 12 khung/giây ra video 1920x1080, 30 khung/giây, 2 giây', { skip: spawnSync('ffmpeg', ['-version']).status !== 0 && 'không có ffmpeg' }, () => {
  const d = fs.mkdtempSync(path.join(os.tmpdir(), 'muse-q-'));
  try {
    const gen = spawnSync('ffmpeg', ['-loglevel', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc2=size=1280x720:rate=12:duration=2', '-q:v', '3', path.join(d, 'f%03d.jpg')]);
    assert.equal(gen.status, 0, String(gen.stderr));
    const input = Buffer.concat(fs.readdirSync(d).filter(f => f.endsWith('.jpg')).sort().map(f => fs.readFileSync(path.join(d, f))));
    const out = path.join(d, 'o.mp4');
    const r = spawnSync('ffmpeg', videoArgs({ out, inFps: 12, vf: Q.finishFilter(Q.PRESETS.fast) }), { input });
    assert.equal(r.status, 0, String(r.stderr));
    const pr = spawnSync('ffprobe', ['-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height,r_frame_rate,nb_frames', '-of', 'csv=p=0', out]).stdout.toString().trim();
    assert.equal(pr, '1920,1080,30/1,60');
  } finally { fs.rmSync(d, { recursive: true, force: true }); }
});

test('tùy chọn lưu «quality» (mặc định cân bằng); dịch vụ và bộ vẽ dùng nó chỉ cho truyện chiến tranh', () => {
  assert.equal(Plan.options({}).quality, 'balanced');
  assert.equal(Plan.options({ quality: 'fast' }).quality, 'fast');
  assert.equal(Plan.options({ quality: 'ultra' }).quality, 'balanced');
  const rd = f => fs.readFileSync(path.join(__dirname, '..', 'src', f), 'utf8');
  const svc = rd('life-service.cjs');
  assert.match(svc, /const Q = timeline\.era \? Quality\.presetOf\(config\.quality\) : Quality\.PRESETS\.best;/);   // cả chế độ Phim
  assert.match(svc, /fps: Q\.fps, width: Q\.w, height: Q\.h, samples: Q\.samples/);
  assert.match(svc, /inFps: Q\.fps/);
  assert.match(rd('life-blender.cjs'), /W:w2\|\|width\|\|timeline\.W/);
  assert.match(rd('life-blender.py'), /taa_render_samples=max\(4,min\(64,int\(T\.get\('samples'\) or 24\)\)\)/);
  assert.match(rd('index.html'), /id="lifeQuality"/);
  assert.match(rd('life-ui.js'), /quality: \$\('lifeQuality'\)\.value/);
  assert.match(rd('life-main.cjs'), /quality: config\.quality/);
});

test('«Ảnh thật – Cycles» vẽ bằng Cycles trên card đồ họa, khói trong suốt không thành khối đen', () => {
  const rd = f => fs.readFileSync(path.join(__dirname, '..', 'src', f), 'utf8');
  const p = Q.presetOf('photo');
  assert.equal(p.engine, 'CYCLES'); assert.equal(p.w, 1920); assert.equal(Q.presetOf('balanced').engine, undefined);
  assert.equal(Q.plan('photo', 10).frames, 240);
  assert.equal(require('../src/life-plan.js').options({ quality: 'photo' }).quality, 'photo');
  assert.match(rd('index.html'), /<option value="photo">/);
  assert.match(rd('life-service.cjs'), /engine: Q\.engine/);
  assert.match(rd('life-blender.cjs'), /engine:e2\|\|engine/);
  const py = rd('life-blender.py');
  assert.match(py, /def cycles_setup/); assert.match(py, /'OPTIX','CUDA','HIP','ONEAPI','METAL'/); assert.match(py, /transparent_max_bounces=160/);
});

test('«Ảnh thật 720p»: vẫn Cycles nhưng vẽ 720p, 15 khung/giây, ít mẫu hơn «Ảnh thật»; xuất ra vẫn 1080p 30 khung/giây', () => {
  const rd = f => fs.readFileSync(path.join(__dirname, '..', 'src', f), 'utf8');
  const p = Q.presetOf('photo720'), full = Q.presetOf('photo');
  assert.equal(p.id, 'photo720'); assert.equal(p.engine, 'CYCLES');
  assert.equal(p.w, 1280); assert.equal(p.h, 720); assert.equal(p.fps, 15);
  assert.ok(p.samples < full.samples && p.samples >= 8, 'cycles_setup không cho dưới 8 mẫu');
  assert.equal(p.samples, 12, 'bản nhanh: 12 mẫu, khử nhiễu bù lại'); assert.equal(p.fastHaze, true);
  assert.ok(!full.fastHaze, '«Ảnh thật» 1080p giữ sương tán xạ thật');
  const py = rd('life-blender.py'), svc = rd('life-service.cjs'), cjs = rd('life-blender.cjs');
  assert.match(py, /c\.samples=max\(8,min\(256,/);
  assert.match(py, /def fast_haze\(\):/); assert.match(py, /if T\['engine'\]=='CYCLES' and T\.get\('fastHaze'\):fast_haze\(\)/);
  assert.match(svc, /\.\.\.\(Q\.fastHaze \? \{ fastHaze: true \} : \{\}\)/); assert.match(svc, /fastHaze: !!Q\.fastHaze/);
  assert.match(cjs, /\.\.\.\(fastHaze\?\{fastHaze:true\}:\{\}\)/);
  assert.equal(Q.plan('photo720', 10).frames, 150);
  assert.ok(Q.plan('photo720', 1000).speedup > Q.plan('photo', 1000).speedup * 3, 'ít việc hơn «Ảnh thật» ít nhất 3 lần (số khung × số điểm ảnh)');
  assert.ok(Q.isReduced(p), 'phải phóng về 1080p và nội suy lên 30 khung/giây');
  assert.equal(Q.finishFilter(p), Q.finishFilter(Q.presetOf('balanced')), 'cùng bộ lọc hoàn thiện với «Cân bằng»');
  assert.equal(require('../src/life-plan.js').options({ quality: 'photo720' }).quality, 'photo720');
  assert.equal(require('../src/life-plan.js').options({ quality: 'photo7200' }).quality, 'balanced');
  const html = rd('index.html');
  assert.match(html, /<option value="photo720"/); assert.match(html, /<option value="unreal">/);
  assert.match(rd('life-ui.js'), /\['photo720', 'live1080', 'unreal'\]\.includes\(saved\.quality\)/);
  assert.match(rd('ui-i18n.js'), /Ảnh thật 720p – Live3D/);
});

test('mọi mức chất lượng trong ô chọn đều có bản ghi cho ước tính số khung, khớp life-quality.cjs', () => {
  const rd = f => fs.readFileSync(path.join(__dirname, '..', 'src', f), 'utf8');
  const html = rd('index.html'), ui = rd('life-ui.js');
  const sel = html.match(/<select id="lifeQuality">([\s\S]*?)<\/select>/)[1];
  const ids = [...sel.matchAll(/<option value="([^"]+)"/g)].map(m => m[1]);
  assert.deepEqual(ids.sort(), ['live1080', 'photo720', 'unreal'], 'bản thử: ô chọn có 3 mức (Live3D 720p, Live3D 1080p, Unreal)');
  for (const id of ids) assert.ok(Q.PRESETS[id], 'mức trong ô chọn phải có trong life-quality.cjs: ' + id);
  for (const id of ids) {
    const m = ui.match(new RegExp(id + ": \\{ label: '[^']*', fps: (\\d+), res: '(\\d+)p' \\}"));
    assert.ok(m, 'life-ui.js thiếu ước tính cho ' + id);
    assert.equal(Number(m[1]), Q.PRESETS[id].fps, id + ': số khung/giây trong ước tính');
    assert.equal(Number(m[2]), Q.PRESETS[id].h, id + ': độ phân giải trong ước tính');
  }
});

test('«Ảnh thật 1080p – Live3D»: vẽ đúng 1920×1080 (không phóng), 15 khung/giây rồi nội suy lên 30, chọn được và lưu được', () => {
  const p = Q.presetOf('live1080'), q720 = Q.presetOf('photo720');
  assert.equal(p.id, 'live1080'); assert.equal(p.w, 1920); assert.equal(p.h, 1080); assert.equal(p.fps, 15);
  assert.equal(p.samples, q720.samples); assert.equal(p.fastHaze, true);
  assert.equal(Q.finishFilter(p), 'framerate=fps=30:interp_start=0:interp_end=255:scene=8', 'không phóng ảnh, chỉ nội suy khung');
  assert.ok(Math.abs(Q.plan('live1080', 600).speedup * 2.25 - Q.plan('photo720', 600).speedup) < .01 * Q.plan('photo720', 600).speedup, 'nặng gấp 2,25 lần bản 720p');
  assert.equal(require('../src/life-plan.js').options({ quality: 'live1080' }).quality, 'live1080');
});
