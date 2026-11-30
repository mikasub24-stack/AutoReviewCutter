// Âm thanh của «Hoạt hình hài vui»: hiệu ứng + tiếng cười tổng hợp, nhạc nền tổng hợp, và bộ dựng thật bằng FFmpeg.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const sfx = require('../src/toon-sfx.cjs');
const plan = require('../src/toon-plan.js');
const music = require('../src/toon-music.cjs');
const R = require('../src/toon-render.cjs');

const peak = a => a.reduce((m, v) => Math.max(m, Math.abs(v)), 0);
const rms = (a, from = 0, to = a.length) => { let s = 0; for (let i = from; i < to; i++) s += a[i] * a[i]; return Math.sqrt(s / Math.max(1, to - from)); };
const hasFfmpeg = spawnSync('ffmpeg', ['-version']).status === 0 && spawnSync('ffprobe', ['-version']).status === 0;

test('mọi thẻ đều tạo ra âm thanh hữu hạn, không vỡ tiếng, có tiếng thật (không lặng), nhiều biến thể khác nhau', () => {
  assert.equal(sfx.FX_TAGS.length, 28);
  for (const tag of sfx.FX_TAGS) {
    for (let v = 0; v < sfx.VARIANTS; v++) {
      const a = sfx.render(tag, v);
      assert.ok(a.length > 1000 && a.length < sfx.RATE * 6, `${tag} dài hợp lý`);
      assert.ok(a.every(Number.isFinite), `${tag} hữu hạn`);
      assert.ok(peak(a) > 0.05 && peak(a) <= 1, `${tag} không lặng, không vỡ (đỉnh ${peak(a).toFixed(2)})`);
    }
    const x = sfx.render(tag, 0), y = sfx.render(tag, 1);
    assert.ok(x.length !== y.length || x.some((v, i) => v !== y[i]), `${tag} có biến thể khác nhau`);
    assert.ok(typeof sfx.BASE_GAIN[tag] === 'number', `${tag} có mức nghe`);
  }
  assert.equal(sfx.render('boing', 0), sfx.render('boing', 0), 'cùng thẻ cùng biến thể → cùng âm (ổn định)');
  assert.throws(() => sfx.render('khong-co'), /không có/);
});

test('mixScene đặt đúng giây; mức khán giả: Tắt bỏ hết tiếng khán giả nhưng GIỮ hiệu ứng và tiếng nhân vật, Ít còn khoảng một nửa và nhỏ hơn', () => {
  const events = [{ t: 1, tag: 'bonk' }, { t: 2, tag: 'laugh' }, { t: 3, tag: 'giggle' }, { t: 4, tag: 'applause' }, { t: 5, tag: 'crowd' }, { t: 6, tag: 'aww' }, { t: 7, tag: 'whistle' }];
  const off = sfx.applyLaughLevel(events, 'off', 3).map(e => e.tag);
  assert.deepEqual(off, ['bonk', 'giggle'], 'giggle là tiếng nhân vật nên luôn giữ');
  const high = sfx.applyLaughLevel(events, 'high', 3);
  assert.equal(high.length, 7);
  const low = sfx.applyLaughLevel(events, 'low', 3);
  assert.ok(low.length < high.length && low.length >= 2);
  assert.ok(low.filter(e => plan.FX_AUDIENCE.includes(e.tag)).every(e => e.gain < 1));
  assert.deepEqual(sfx.applyLaughLevel([{ t: 1, tag: 'nope' }], 'high', 1), [], 'thẻ lạ bị bỏ');
  const { stereo, packed } = sfx.mixScene([{ t: 2, tag: 'bonk' }], 4, { sceneNumber: 5 });
  assert.equal(packed.length, 0);
  const [L] = stereo, at = Math.round(2 * sfx.RATE);
  assert.ok(rms(L, 0, at - 100) < 1e-6, 'trước giây thứ 2 hoàn toàn lặng');
  assert.ok(rms(L, at, at + 4800) > 0.02, 'đúng giây thứ 2 có tiếng');
  assert.equal(L.length, 4 * sfx.RATE);
  assert.equal(sfx.mixScene([], 3).stereo, null, 'không có sự kiện thì không có tiếng');
});

test('thư mục âm thanh riêng: tên file → thẻ, có số thứ tự; mixScene dùng file của người dùng thay bản tổng hợp', async () => {
  const dir = await fs.mkdtemp(path.join(os.tmpdir(), 'toon-pack-'));
  try {
    for (const name of ['laugh.mp3', 'Laugh-2.WAV', 'crowd_3.ogg', 'boing.flac', 'ghi-chu.txt', 'unknown.wav', 'applause 4.m4a']) await fs.writeFile(path.join(dir, name), 'x');
    const pack = await sfx.loadPack(dir);
    assert.deepEqual(Object.keys(pack).sort(), ['applause', 'boing', 'crowd', 'laugh']);
    assert.equal(pack.laugh.length, 2);
    assert.deepEqual(await sfx.loadPack(path.join(dir, 'khong-co')), {});
    const mixed = sfx.mixScene([{ t: 1, tag: 'laugh' }, { t: 2, tag: 'bonk' }], 4, { pack, sceneNumber: 1 });
    assert.equal(mixed.packed.length, 1);
    assert.equal(mixed.packed[0].t, 1);
    assert.ok(mixed.packed[0].file.startsWith(dir) && mixed.packed[0].gain > 0);
    assert.ok(mixed.stereo, 'bonk không có trong thư mục thì vẫn tổng hợp');
    assert.match(sfx.PACK_README, /laugh/);
  } finally { await fs.rm(dir, { recursive: true, force: true }); }
});

test('nhạc nền: ổn định (cùng kết quả), đủ dài, không vỡ, mức vừa; hợp âm đúng; ghi file một lần', async () => {
  assert.deepEqual(music.chordOf('Am').tones, [69, 72, 76]);
  assert.deepEqual(music.chordOf('C').tones, [60, 64, 67]);
  assert.deepEqual(music.chordOf('Bb').tones.slice(0, 1), [70]);
  assert.throws(() => music.chordOf('H'), /Hợp âm/);
  const a = music.render(), b = music.render();
  assert.ok(a.seconds > 120 && a.seconds < 160, 'dài ' + a.seconds);
  assert.ok(a.wav.equals(b.wav), 'cùng kết quả mỗi lần');
  assert.equal(a.wav.toString('ascii', 0, 4), 'RIFF');
  const n = (a.wav.length - 44) / 2;
  let top = 0, sum = 0;
  for (let i = 0; i < n; i++) { const v = a.wav.readInt16LE(44 + i * 2) / 32768; top = Math.max(top, Math.abs(v)); sum += v * v; }
  assert.ok(top < 0.99 && top > 0.3, 'đỉnh ' + top);
  const level = Math.sqrt(sum / n);
  assert.ok(level > 0.05 && level < 0.2, 'mức trung bình ' + level);
  const dir = await fs.mkdtemp(path.join(os.tmpdir(), 'toon-mus-'));
  try {
    const f1 = await music.ensureTrack(dir), t1 = (await fs.stat(f1)).mtimeMs;
    const f2 = await music.ensureTrack(dir);
    assert.equal(f1, f2);
    assert.equal((await fs.stat(f2)).mtimeMs, t1, 'lần sau dùng lại, không ghi lại');
  } finally { await fs.rm(dir, { recursive: true, force: true }); }
});

test('lệnh FFmpeg của một cảnh: đủ đầu vào, có làm mờ đầu/cuối, tiếng clip và hiệu ứng trộn đúng số đường', () => {
  const args = R.sceneAudioArgs({ clip: 'c.mp4', clipGain: 0.5, sfxWav: 'fx.wav', packed: [{ file: 'laugh.mp3', t: 2.5, gain: 0.4 }], total: 8, out: 'a.wav' });
  const text = args.join(' ');
  assert.equal(args.filter(x => x === '-i').length, 3);
  assert.match(text, /amix=inputs=3/);
  assert.match(text, /adelay=2500\|2500/);
  assert.match(text, /volume=0\.5/);
  assert.match(text, /-t 8/);
  const silent = R.sceneAudioArgs({ clip: 'c.mp4', clipGain: 0, sfxWav: '', packed: [], total: 8, out: 'a.wav' }).join(' ');
  assert.match(silent, /anullsrc/);
  const music1 = R.musicMixArgs({ audioList: 'a.txt', musicFile: 'm.wav', musicVolume: 0.35, total: 60, out: 'mix.wav' }).join(' ');
  assert.match(music1, /sidechaincompress/);
  assert.match(music1, /-stream_loop -1/);
  assert.doesNotMatch(R.musicMixArgs({ audioList: 'a.txt', musicFile: '', total: 60, out: 'mix.wav' }).join(' '), /sidechaincompress/);
});

// ---- dựng thật bằng FFmpeg
const sh = (cmd, args) => { const r = spawnSync(cmd, args, { encoding: 'utf8' }); if (r.status !== 0) throw Error(cmd + ' lỗi: ' + r.stderr); return r; };
const level = (file, start, dur) => {
  const r = spawnSync('ffmpeg', ['-hide_banner', '-nostats', '-ss', String(start), '-t', String(dur), '-i', file, '-vn', '-af', 'volumedetect', '-f', 'null', '-'], { encoding: 'utf8' });
  const m = /mean_volume:\s*(-?[\d.]+|-inf)/.exec(r.stderr);
  return m ? (m[1] === '-inf' ? -120 : Number(m[1])) : -120;
};
const info = file => JSON.parse(sh('ffprobe', ['-v', 'error', '-show_streams', '-show_format', '-of', 'json', file]).stdout);

test('dựng thật: hình và tiếng dài bằng nhau; mọi âm thanh Tắt thì im lặng; tiếng cười đúng giây và tràn sang cảnh sau; nhạc có và tự hạ', { skip: !hasFfmpeg && 'cần ffmpeg', timeout: 240000 }, async () => {
  const dir = await fs.mkdtemp(path.join(os.tmpdir(), 'toon-render-'));
  try {
    const clips = [];
    for (let i = 1; i <= 3; i++) {
      const f = path.join(dir, `c${i}.mp4`);
      if (i < 3) sh('ffmpeg', ['-v', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc2=s=320x180:r=24:d=3', '-f', 'lavfi', '-i', 'sine=f=300:d=3', '-shortest', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac', f]);
      else sh('ffmpeg', ['-v', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc2=s=320x180:r=24:d=3', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', f]);   // clip không có tiếng
      clips.push(f);
    }
    const scenes = [
      { clip: clips[0], number: 1, fx: [{ t: 1.0, tag: 'bonk' }, { t: 2.2, tag: 'laugh' }] },
      { clip: clips[1], number: 2, fx: [] },
      { clip: clips[2], number: 3, fx: [{ t: 0.5, tag: 'boing' }] }
    ];
    const progress = [];
    const silent = await R.assembleToon({ scenes, dir: path.join(dir, 'a'), plannedSeconds: 3, name: 'Im lang', aspect: '16:9', clipSound: 'off', laugh: 'off', synth: true, music: 'off', onProgress: m => progress.push(m) });
    assert.ok(silent.effects >= 2, 'hiệu ứng nhân vật vẫn được tính khi tắt tiếng cười: ' + silent.effects);
    const s = info(silent.output), v = s.streams.find(x => x.codec_type === 'video'), a = s.streams.find(x => x.codec_type === 'audio');
    assert.equal(v.width, 1920); assert.equal(v.height, 1080);
    assert.ok(Math.abs(Number(s.format.duration) - 9) < 0.15, 'dài 9 giây: ' + s.format.duration);
    assert.ok(Math.abs(Number(a.duration) - Number(v.duration)) < 0.1, 'hình và tiếng bằng nhau');
    assert.ok(progress.some(m => /Đang dựng \d+\/3 cảnh/.test(m)));
    // Tắt hết (tiếng clip, tiếng cười, nhạc): chỉ còn hiệu ứng bonk ở giây 1 của cảnh 1 và boing ở giây 3,5 của cả phim.
    assert.ok(level(silent.output, 1.0, 0.4) > -60, 'có tiếng bonk');
    assert.ok(level(silent.output, 4.0, 1.5) < -60, 'đoạn không hiệu ứng thì im: ' + level(silent.output, 4.0, 1.5));
    assert.ok(level(silent.output, 2.4, 0.5) < -60, 'tiếng cười Tắt thì giây 2,2 im');

    const laughs = await R.assembleToon({ scenes, dir: path.join(dir, 'b'), plannedSeconds: 3, name: 'Cuoi', clipSound: 'off', laugh: 'high', synth: true, music: 'off' });
    assert.ok(level(laughs.output, 2.3, 0.6) > -50, 'tiếng cười ở giây 2,2');
    assert.ok(level(laughs.output, 3.0, 0.5) > -60, 'đuôi tiếng cười tràn sang cảnh sau (giây 3,0)');
    assert.ok(level(laughs.output, 5.0, 0.9) < -60, 'cuối cảnh 2 im, tiếng cười không kéo dài mãi');

    // Mặc định (không bật hiệu ứng tổng hợp): bonk, boing và tiếng cười tự tạo KHÔNG được trộn vào; chỉ còn tiếng clip + nhạc.
    const plain = await R.assembleToon({ scenes, dir: path.join(dir, 'p'), plannedSeconds: 3, name: 'Khong-tong-hop', clipSound: 'off', laugh: 'high', music: 'off' });
    assert.equal(plain.effects, 0, 'không có hiệu ứng tổng hợp nào: ' + plain.effects);
    assert.ok(level(plain.output, 1.0, 0.4) < -60, 'giây 1 (nơi có bonk) im');
    assert.ok(level(plain.output, 2.3, 0.6) < -60, 'giây 2,2 (nơi có tiếng cười) im');

    const withMusic = await R.assembleToon({ scenes, dir: path.join(dir, 'c'), plannedSeconds: 3, name: 'Nhac', clipSound: 'mid', laugh: 'high', synth: true, music: 'auto', musicVolume: 0.35 });
    assert.equal(withMusic.musicUsed, true);
    assert.ok(Math.abs(withMusic.seconds - 9) < 0.15);
    assert.ok(level(withMusic.output, 7.0, 1.5) > -45, 'cảnh cuối (clip không tiếng) vẫn có nhạc');
    assert.ok(withMusic.mixLufs > -40 && withMusic.mixLufs < -5);
    const loud = spawnSync('ffmpeg', ['-hide_banner', '-nostats', '-i', withMusic.output, '-vn', '-af', 'ebur128=peak=true', '-f', 'null', '-'], { encoding: 'utf8' }).stderr;
    const integrated = Number([...loud.matchAll(/I:\s+(-?[\d.]+) LUFS/g)].pop()[1]);
    assert.ok(integrated > -22 && integrated < -11, 'độ to cả phim ' + integrated);
    const tp = Number([...loud.matchAll(/Peak:\s+(-?[\d.]+) dBFS/g)].pop()[1]);
    assert.ok(tp < -0.3, 'không vỡ tiếng, đỉnh ' + tp);

    // Clip ngắn hơn 8 giây: điểm hiệu ứng được co theo tỉ lệ (cảnh 3 giây, tiếng cười ở giây 7 của kịch bản 8 giây → khoảng giây 2,6 của clip).
    const short = await R.assembleToon({ scenes: [{ clip: clips[0], number: 9, fx: [{ t: 7.0, tag: 'bonk' }] }], dir: path.join(dir, 'h'), name: 'Ngan', clipSound: 'off', laugh: 'high', synth: true, music: 'off' });
    assert.equal(short.effects, 1);
    assert.ok(level(short.output, 2.55, 0.4) > -50, 'điểm giây 7/8 co về khoảng giây 2,6 của clip 3 giây');
    assert.ok(level(short.output, 0, 2.3) < -60, 'trước đó im');

    // File âm thanh riêng thay bản tổng hợp.
    const pack = path.join(dir, 'AmThanh');
    await fs.mkdir(pack);
    sh('ffmpeg', ['-v', 'error', '-y', '-f', 'lavfi', '-i', 'sine=f=1000:d=1', '-af', 'volume=0.5', path.join(pack, 'laugh.wav')]);
    const custom = await R.assembleToon({ scenes: [scenes[0]], dir: path.join(dir, 'd'), plannedSeconds: 3, name: 'Rieng', clipSound: 'off', laugh: 'high', synth: true, music: 'off', packDir: pack });
    assert.deepEqual(custom.packUsed, ['laugh']);
    assert.ok(level(custom.output, 2.3, 0.5) > -40, 'file riêng phát ở giây 2,2');

    // Thiếu file clip → lỗi rõ, không để thư mục tạm.
    await assert.rejects(R.assembleToon({ scenes: [{ clip: path.join(dir, 'khong-co.mp4'), number: 1, fx: [] }], dir: path.join(dir, 'e') }), /ENOENT|no such/i);
    assert.deepEqual((await fs.readdir(path.join(dir, 'e'))).filter(x => x.startsWith('.toon-')), []);
    await assert.rejects(R.assembleToon({ scenes: [], dir: path.join(dir, 'f') }), /Chưa có cảnh/);
    // Bấm Dừng giữa chừng → dừng, không để thư mục tạm.
    const stop = new AbortController(); stop.abort();
    await assert.rejects(R.assembleToon({ scenes, dir: path.join(dir, 'g'), signal: stop.signal }), /Đã dừng/);
    assert.deepEqual((await fs.readdir(path.join(dir, 'g'))).filter(x => x.startsWith('.toon-')), []);
  } finally { await fs.rm(dir, { recursive: true, force: true }); }
});
