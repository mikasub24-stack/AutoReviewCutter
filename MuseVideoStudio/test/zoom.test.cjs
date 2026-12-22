// Tab «Zoom khoa học»: kế hoạch thời gian, thước tỉ lệ, chia khung cho nhiều cửa sổ, dựng MP4 thật bằng ffmpeg với khung giả, nối dây giao diện / lệnh.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const Plan = require('../src/zoom-plan.js');
const { createZoomService, musicArgs } = require('../src/zoom-service.cjs');

const read = f => fs.readFileSync(path.join(__dirname, '..', 'src', f), 'utf8');
const ffmpegOk = spawnSync('ffmpeg', ['-version']).status === 0 && spawnSync('ffprobe', ['-version']).status === 0;

test('tùy chọn: kẹp thời lượng, khổ hình, ngôn ngữ; giá trị lạ về mặc định', () => {
  assert.equal(Plan.options({}).seconds, Plan.DEFAULT_SECONDS);
  assert.equal(Plan.options({ seconds: 5 }).seconds, Plan.MIN_SECONDS);
  assert.equal(Plan.options({ seconds: 500 }).seconds, Plan.MAX_SECONDS);
  assert.equal(Plan.options({ aspect: '4:3' }).aspect, '9:16');
  assert.equal(Plan.options({ lang: 'fr' }).lang, 'vi');
  assert.equal(Plan.options({ lang: 'en' }).lang, 'en');
  assert.equal(Plan.options({ topic: 'lạ' }).topic, 'photosynthesis');
  assert.equal(Plan.options({ musicVolume: 9 }).musicVolume, 1);
  assert.equal(Plan.options({ workers: 99 }).workers, 8);
  assert.equal(Plan.options({ captions: false }).captions, false);
});

test('dòng thời gian: kích thước theo khổ, tám tầng giảm dần theo thang log, chú thích sửa được', () => {
  const v = Plan.compile({ aspect: '9:16' }), h = Plan.compile({ aspect: '16:9', lang: 'en', seconds: 30 });
  assert.deepEqual([v.W, v.H], [1080, 1920]);
  assert.deepEqual([h.W, h.H, h.total], [1920, 1080, 30]);
  assert.equal(v.levels.length, 8);
  for (let i = 1; i < v.levels.length; i++) assert.ok(v.levels[i].c < v.levels[i - 1].c, 'tầng sau nhỏ hơn tầng trước');
  assert.ok(v.levels[0].c <= v.from && v.levels[7].c >= v.to, 'khoảng zoom bao trọn mọi tầng');
  assert.match(v.levels[0].caption, /rừng/);
  assert.match(h.levels[0].caption, /forest/);
  const edited = Plan.compile({ lines: ['  Dòng riêng  ', '', 'x'.repeat(300)] });
  assert.equal(edited.levels[0].caption, 'Dòng riêng');
  assert.equal(edited.levels[1].caption, v.levels[1].caption, 'dòng trống giữ câu mặc định');
  assert.equal(edited.levels[2].caption.length, 140);
  assert.equal(Plan.compile({ title: ' Tên riêng ' }).title, 'Tên riêng');
  assert.equal(Plan.compile({}).title, Plan.TOPICS.photosynthesis.title.vi);
});

test('zoom trôi một chiều: nghỉ đầu, nghỉ cuối, không nhảy ngược, không vượt khoảng', () => {
  const tl = Plan.compile({ seconds: 48 });
  assert.equal(Plan.logWAt(tl, 0), tl.from);
  assert.equal(Plan.logWAt(tl, tl.holdStart), tl.from);
  assert.equal(Plan.logWAt(tl, tl.total), tl.to);
  assert.equal(Plan.logWAt(tl, tl.total - tl.holdEnd), tl.to);
  let prev = Infinity;
  for (let i = 0; i <= 48 * 30; i++) {
    const w = Plan.logWAt(tl, i / 30);
    assert.ok(w <= prev + 1e-12, 'không đi ngược ở khung ' + i); prev = w;
    assert.ok(w <= tl.from + 1e-9 && w >= tl.to - 1e-9);
  }
});

test('hòa hai tầng: trọng số tổng bằng 1, liên tục, tầng tâm hiện một mình', () => {
  const tl = Plan.compile({});
  let last = null;
  for (let i = 0; i <= 3000; i++) {
    const w = tl.from - (tl.from - tl.to) * i / 3000, b = Plan.blend(tl.levels, w);
    assert.ok(Math.abs(b.w0 + b.w1 - 1) < 1e-9, 'tổng trọng số = 1');
    assert.ok(b.k1 - b.k0 <= 1 && b.k1 >= b.k0, 'chỉ hai tầng liền kề');
    if (last) assert.ok(Math.abs(b.w1 * (b.k1 > b.k0 ? 1 : 0) - last.w1 * (last.k1 > last.k0 ? 1 : 0)) < .05 || b.k0 !== last.k0, 'trọng số đổi êm');
    last = b;
  }
  tl.levels.forEach((l, i) => { const b = Plan.blend(tl.levels, l.c + (i ? .0 : 0)); assert.ok(b.k0 === i || b.k1 === i); });
  const start = Plan.blend(tl.levels, tl.from);
  assert.deepEqual([start.k0, start.w0, start.w1], [0, 1, 0]);
  const end = Plan.blend(tl.levels, tl.to);
  assert.deepEqual([end.k0, end.w0], [7, 1]);
});

test('số đơn vị đặc trưng co dần khi zoom vào, tầng kế phình ra rồi về cỡ danh định', () => {
  const tl = Plan.compile({});
  const l = tl.levels;
  assert.ok(Math.abs(Plan.featuresAcross(l[2], l[2].c) - l[2].feat) < 1e-9);
  assert.ok(Plan.featuresAcross(l[2], l[2].c - 1) < l[2].feat / 9);
  assert.ok(Plan.featuresAcross(l[3], l[2].c) > l[3].feat);
});

test('thước tỉ lệ: độ dài tròn 10^k, chiếm 4%–42% bề ngang, nhãn đúng đơn vị', () => {
  for (let w = 2.6; w >= -9.4; w -= .013) {
    const b = Plan.scaleBar(w);
    assert.ok(b.frac > .0419 && b.frac <= .4201, `frac ${b.frac} ở ${w}`);
    assert.ok(Number.isInteger(b.k));
  }
  const text = (k, lang) => Plan.formatLength(k, lang).text;
  assert.equal(text(2, 'vi'), '100 mét');
  assert.equal(text(0, 'vi'), '1 mét');
  assert.equal(text(-2, 'vi'), '1 xentimét');
  assert.equal(text(-3, 'vi'), '1 milimét');
  assert.equal(text(-4, 'vi'), '100 micrômét');
  assert.equal(text(-6, 'vi'), '1 micrômét');
  assert.equal(text(-8, 'vi'), '10 nanômét');
  assert.equal(text(-9, 'vi'), '1 nanômét');
  assert.equal(text(-10, 'vi'), '0,1 nanômét');
  assert.equal(text(-10, 'en'), '0.1 nanometers');
  assert.equal(text(0, 'en'), '1 meter');
  assert.equal(text(1, 'en'), '10 meters');
});

test('trạng thái từng khung: mờ vào / mờ ra, chú thích chỉ hiện khi một tầng áp đảo, tắt được', () => {
  const tl = Plan.compile({ seconds: 48 });
  assert.equal(Plan.stateAt(tl, 0).fade, 0);
  assert.equal(Plan.stateAt(tl, tl.total).fade, 0);
  assert.equal(Plan.stateAt(tl, 20).fade, 1);
  const idx = new Set();
  for (let t = 0; t <= tl.total; t += .1) {
    const s = Plan.stateAt(tl, t);
    assert.ok(s.caption.alpha >= 0 && s.caption.alpha <= 1);
    if (s.caption.alpha > .99) idx.add(s.caption.index);
  }
  assert.equal(idx.size, 8, 'mỗi tầng có lúc chú thích hiện rõ');
  const off = Plan.compile({ captions: false });
  for (let t = 0; t <= off.total; t += 1) assert.equal(Plan.stateAt(off, t).caption.alpha, 0);
  const mid = Plan.stateAt(tl, 10.0);
  assert.equal(mid.caption.text, tl.levels[mid.caption.index].caption);
});

test('shader: đủ tám hàm tầng, bảng chọn tầng và mọi uniform mà trang vẽ đặt', () => {
  const { FRAGMENT, VERTEX } = require('../src/zoom-shader.js');
  assert.ok(VERTEX.includes('gl_Position'));
  for (const name of ['lvForest', 'lvFloor', 'lvLeaf', 'lvEpidermis', 'lvMesophyll', 'lvChloroplast', 'lvThylakoid', 'lvMolecule']) assert.ok(FRAGMENT.includes(`vec3 ${name}(`), name);
  const levels = Plan.compile({}).levels.length, dispatch = /vec3 level\(int k, vec2 p\)\{([\s\S]*?)\n\}/.exec(FRAGMENT)[1];
  assert.equal((dispatch.match(/lv[A-Z]\w+\(p\)/g) || []).length, levels, 'số tầng trong kế hoạch khớp số hàm trong shader');
  const page = read('zoom-render.js');
  for (const u of /for \(const n of \[([^\]]+)\]\) loc\[n\]/.exec(page)[1].match(/'(\w+)'/g).map(x => x.slice(1, -1))) assert.match(FRAGMENT, new RegExp(`uniform [^;]*\\b${u}\\b`), 'uniform ' + u);
  assert.doesNotMatch(FRAGMENT, /texture2D|sampler2D/, 'không dùng ảnh có sẵn: toàn bộ hình do toán vẽ');
});

test('chia khung cho nhiều cửa sổ vẽ: đủ, không trùng, tiếp được từ giữa chừng', () => {
  const saved = { window: global.window, document: global.document };
  global.window = { zoomPlan: Plan }; global.document = undefined;
  delete require.cache[require.resolve('../src/zoom-render.js')];
  require('../src/zoom-render.js');
  const R = global.window.ZoomRender; global.window = saved.window; global.document = saved.document;
  for (const [N, workers, chunk] of [[1440, 3, 24], [600, 5, 24], [37, 4, 24], [24, 1, 24]]) {
    const all = [];
    for (let w = 0; w < workers; w++) all.push(...R.framesOf(N, w, workers, chunk, 0));
    assert.deepEqual(all.sort((a, b) => a - b), Array.from({ length: N }, (_, i) => i));
    const from = Math.floor(N / 2), rest = [];
    for (let w = 0; w < workers; w++) rest.push(...R.framesOf(N, w, workers, chunk, from));
    assert.deepEqual(rest.sort((a, b) => a - b), Array.from({ length: N - from }, (_, i) => i + from));
  }
});

test('lệnh trộn nhạc: lặp cho đủ, mờ ra 2,5 giây cuối, giữ nguyên hình', () => {
  const args = musicArgs({ silent: 'a.mp4', music: 'm.mp3', volume: .35, total: 48, output: 'o.mp4' });
  const text = args.join(' ');
  assert.match(text, /-stream_loop -1 -i m\.mp3/);
  assert.match(text, /volume=0\.35/);
  assert.match(text, /afade=t=out:st=45\.5:d=2\.5/);
  assert.match(text, /-c:v copy/);
  assert.match(text, /-t 48/);
  assert.equal(args.at(-1), 'o.mp4');
});

// Khung giả: JPEG nhỏ thật (ffmpeg tạo), gửi đúng thứ tự như bộ vẽ thật.
const jpeg = () => spawnSync('ffmpeg', ['-v', 'error', '-f', 'lavfi', '-i', 'color=c=0x335577:s=108x192', '-frames:v', '1', '-f', 'image2', '-c:v', 'mjpeg', 'pipe:1'], { maxBuffer: 1e7 }).stdout;
const fakeFrames = ({ stopAfter = Infinity, seen = [] } = {}) => async ({ timeline, fps, signal, onFrame, workers }) => {
  const total = Math.ceil(timeline.total * fps), pic = jpeg();
  seen.push({ W: timeline.W, H: timeline.H, total, workers });
  for (let i = 0; i < total; i++) {
    if (signal.aborted || i >= stopAfter) return;
    const r = await onFrame(pic, i);
    if (r && r.stop) return;
  }
};
const probe = (file, entries) => JSON.parse(spawnSync('ffprobe', ['-v', 'error', '-show_entries', entries, '-of', 'json', file]).stdout.toString());

test('dựng video: khung → MP4 H.264 đúng độ dài, không tiếng, dọn thư mục tạm, không ghi đè bản cũ', { skip: !ffmpegOk && 'cần ffmpeg + ffprobe' }, async () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'zoom-'));
  const seen = [], progress = [];
  const service = createZoomService({ getSettings: () => ({ ffmpeg: 'ffmpeg' }), renderFrames: fakeFrames({ seen }), notify: () => progress.push(service.status().phase) });
  const a = await service.make({ dir, name: 'Rừng sang phân tử', config: { seconds: 20, aspect: '9:16', workers: 2 } });
  assert.equal(a.frames, 600); assert.equal(a.seconds, 20); assert.equal(a.silent, true);
  assert.deepEqual([seen[0].W, seen[0].H, seen[0].total, seen[0].workers], [1080, 1920, 600, 2]);
  assert.equal(path.basename(a.output), 'Rung-sang-phan-tu.mp4');
  const info = probe(a.output, 'stream=codec_name,codec_type,nb_frames:format=duration');
  assert.deepEqual(info.streams.map(s => s.codec_type), ['video']);
  assert.equal(info.streams[0].codec_name, 'h264');
  assert.equal(Number(info.streams[0].nb_frames), 600);
  assert.ok(Math.abs(Number(info.format.duration) - 20) < .2);
  assert.ok(!fs.existsSync(path.join(dir, '.dang-dung')), 'dọn thư mục tạm');
  assert.ok(progress.includes('render') && progress.includes('done'));
  assert.equal(service.busy, false);
  const b = await service.make({ dir, name: 'Rừng sang phân tử', config: { seconds: 20 } });
  assert.equal(path.basename(b.output), 'Rung-sang-phan-tu-2.mp4', 'bản mới không đè bản cũ');
  assert.ok(fs.existsSync(a.output) && fs.existsSync(b.output));
  fs.rmSync(dir, { recursive: true, force: true });
});

test('dựng video có nhạc nền: có luồng tiếng AAC dài bằng video, nhạc ngắn vẫn lặp đủ', { skip: !ffmpegOk && 'cần ffmpeg + ffprobe' }, async () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'zoom-'));
  const music = path.join(dir, 'nhac.wav');
  spawnSync('ffmpeg', ['-v', 'error', '-y', '-f', 'lavfi', '-i', 'sine=frequency=330:duration=3', music]);
  const service = createZoomService({ getSettings: () => ({ ffmpeg: 'ffmpeg' }), renderFrames: fakeFrames() });
  const r = await service.make({ dir, config: { seconds: 20, aspect: '16:9', music, musicVolume: .5 } });
  assert.equal(r.silent, false);
  const info = probe(r.output, 'stream=codec_name,codec_type:format=duration');
  assert.deepEqual(info.streams.map(s => s.codec_type).sort(), ['audio', 'video']);
  assert.equal(info.streams.find(s => s.codec_type === 'audio').codec_name, 'aac');
  assert.ok(Math.abs(Number(info.format.duration) - 20) < .3);
  await assert.rejects(service.make({ dir, config: { music: path.join(dir, 'khong-co.mp3') } }), /Không mở được file nhạc/);
  await assert.rejects(service.make({ dir, config: { music: path.join(dir, 'x.txt') } }), /Nhạc nền phải là/);
  fs.rmSync(dir, { recursive: true, force: true });
});

test('dừng giữa chừng: không để lại file dở, trạng thái sạch, dựng lại được', { skip: !ffmpegOk && 'cần ffmpeg + ffprobe' }, async () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'zoom-'));
  let service;
  const frames = async args => { let n = 0; const { onFrame } = args; return fakeFrames()({ ...args, onFrame: async (b, i) => { if (++n === 40) service.cancel(); return onFrame(b, i); } }); };
  service = createZoomService({ getSettings: () => ({ ffmpeg: 'ffmpeg' }), renderFrames: frames });
  await assert.rejects(service.make({ dir, config: { seconds: 20 } }), e => e.name === 'AbortError');
  assert.equal(service.busy, false); assert.equal(service.status().error, '');
  assert.ok(!fs.existsSync(path.join(dir, '.dang-dung')));
  assert.deepEqual(fs.readdirSync(dir).filter(f => f.endsWith('.mp4')), []);
  const again = createZoomService({ getSettings: () => ({ ffmpeg: 'ffmpeg' }), renderFrames: fakeFrames() });
  assert.ok(fs.existsSync((await again.make({ dir, config: { seconds: 20 } })).output));
  fs.rmSync(dir, { recursive: true, force: true });
});

test('thiếu khung: báo lỗi rõ, không tạo MP4; đang bận thì từ chối bắt đầu lần hai', { skip: !ffmpegOk && 'cần ffmpeg + ffprobe' }, async () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'zoom-'));
  const service = createZoomService({ getSettings: () => ({ ffmpeg: 'ffmpeg' }), renderFrames: fakeFrames({ stopAfter: 100 }) });
  const first = service.make({ dir, config: { seconds: 20 } });
  await assert.rejects(service.make({ dir, config: { seconds: 20 } }), /Đang dựng một video zoom/);
  await assert.rejects(first, /Chỉ vẽ được 100\/600 khung/);
  assert.match(service.status().error, /100\/600/);
  assert.deepEqual(fs.readdirSync(dir).filter(f => f.endsWith('.mp4')), []);
  fs.rmSync(dir, { recursive: true, force: true });
});

test('nối dây: lệnh, cầu nối, trang vẽ, giao diện và nút trên thanh bên', () => {
  const main = read('main.cjs'), preload = read('preload.cjs'), html = read('index.html'), renderer = read('renderer.js');
  assert.match(main, /zoomService=createZoomService\(/);
  assert.match(main, /page:'zoom-render\.html',preload:'zoom-render-preload\.cjs',channel:'zoom:frame',api:'ZoomRender',ready:'__zoomRenderReady'/);
  assert.match(main, /zoom:\{\.\.\.\(zoomService\?\.status\(\)\|\|\{\}\),last:settings\.zoomLast\|\|null\}/);
  assert.match(main, /zoomService\?\.cancel\(\)/, 'thoát app thì dừng việc đang làm');
  for (const n of ['zoomMake', 'zoomCancel', 'zoomReveal']) {
    assert.match(main, new RegExp(`\\n    ${n}: async`), 'có lệnh ' + n);
    assert.ok(/\[('[A-Za-z]+',)*'language'[^\]]*\]\.includes\(name\)/.exec(preload)[0].includes(`'${n}'`), 'preload cho phép ' + n);
  }
  assert.match(read('zoom-render-preload.cjs'), /exposeInMainWorld\('zoomBridge'.*'zoom:frame'/);
  assert.match(read('zoom-render.html'), /zoom-plan\.js[\s\S]*zoom-shader\.js[\s\S]*zoom-render\.js/);
  assert.ok(fs.existsSync(path.join(__dirname, '..', 'src', 'assets', 'zoom', 'fonts', 'Inter-Medium.otf')));
  for (const id of ['navZoom', 'zoomPanel', 'zoomTopic', 'zoomAspect', 'zoomSeconds', 'zoomLang', 'zoomTitle', 'zoomCaptions', 'zoomLines', 'zoomMusic', 'zoomMusicClear', 'zoomMusicVol', 'zoomMusicVolOut', 'zoomWorkers', 'zoomStart', 'zoomStop', 'zoomOpen', 'zoomStatus', 'zoomProgress', 'zoomLive', 'zoomVideo', 'zoomOutput', 'zoomMusicName']) assert.ok(html.includes(`id="${id}"`), 'giao diện có #' + id);
  for (const f of ['zoom-plan.js', 'zoom-ui.js']) assert.ok(html.includes(`<script src="${f}">`), 'nạp ' + f);
  assert.doesNotMatch(html.slice(html.indexOf('id="zoomPanel"'), html.indexOf('id="editorPanel"')), /\sstyle=/, 'CSP không cho style nội tuyến');
  assert.ok(renderer.includes("$('navZoom').onclick=()=>setMode('zoom')") && renderer.includes("['zoom','zoomUi']") && renderer.includes("saved==='zoom'") && renderer.includes("$('zoomPanel').hidden=!zoom"));
  const ui = read('zoom-ui.js'); const ids = [...ui.matchAll(/\$\('(zoom\w+)'\)/g)].map(m => m[1]);
  for (const id of new Set(ids)) assert.ok(html.includes(`id="${id}"`), 'zoom-ui.js dùng #' + id + ' có trong html');
  for (const k of ['Topic', 'Aspect', 'Seconds', 'Lang', 'Title', 'Captions', 'Music', 'MusicClear', 'MusicVol', 'Workers']) assert.ok(html.includes(`id="zoom${k}"`));
  assert.match(html, /<select id="zoomLang"><option value="auto">/, 'ngôn ngữ chữ mặc định: tự chọn theo app');
  assert.match(ui, /document\.documentElement\.lang === 'vi' \? 'vi' : 'en'/);
});

test('không dùng nguồn hình hay âm thanh có sẵn: không ảnh, không video, không tổng hợp tiếng', () => {
  for (const f of ['zoom-plan.js', 'zoom-shader.js', 'zoom-render.js', 'zoom-service.cjs']) {
    const code = read(f);
    assert.doesNotMatch(code, /new Image\(|createImageBitmap|new Audio\(|AudioContext|OscillatorNode|Sfx|synth\(/, f);
    assert.doesNotMatch(code, /https?:\/\//, f + ' không gọi mạng');
  }
});
