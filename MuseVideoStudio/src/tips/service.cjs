// Tab «Mẹo vặt»: một nút bấm → Muse tự viết kịch bản → đọc lời (Chatterbox) → vẽ 3D trong cửa sổ ẩn → ghép tiếng, nhạc
// → video dài 16:9 + mỗi mẹo một Shorts 9:16 + tiêu đề / mô tả / thẻ + ảnh bìa Muse vẽ.
// Mỗi video nằm trong một thư mục riêng có meo.json; lỗi giữa chừng thì «Làm tiếp» dùng lại phần đã xong.
const fs = require('node:fs/promises');
const fsSync = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const Plan = require('./plan.js');
const Kits = require('./kits.cjs');
const Sound = require('./sound.cjs');
const { checkTools } = require('../merge.cjs');
const { run, videoArgs, writeChunk, cleanName, num, FPS } = require('../maphist-service.cjs');

const FOLDER = 'MeoVat';
const VOICE = { engine: 'chatterbox', voice: 'original:builtin' };
const HANDS = ['grip-right', 'grip-left', 'pencil-right', 'pencil-left', 'pinch-right', 'pinch-left', 'press-right', 'press-left'];

const assetDir = name => {
  const packed = process.resourcesPath && path.join(process.resourcesPath, 'life-assets', name);
  return packed && fsSync.existsSync(packed) ? packed : path.join(__dirname, '..', '..', 'assets', name);
};

// Tài nguyên cửa sổ vẽ cần (bàn tay, font, tường gỗ) ở dạng base64.
async function loadAssets() {
  const b64 = async file => (await fs.readFile(file)).toString('base64');
  const hands = path.join(__dirname, 'hands'), wall = path.join(assetDir('env'), 'textures', 'wood_plank_wall');
  const models = {};
  for (const name of HANDS) models[name] = await b64(path.join(hands, name + '.glb'));
  return {
    hands: { models, meta: JSON.parse(await fs.readFile(path.join(hands, 'hands.json'), 'utf8')), skin: await b64(path.join(hands, 'skin.jpg')) },
    font: await b64(path.join(assetDir('fonts'), 'lexend.ttf')),
    wall: await b64(path.join(wall, 'wood_plank_wall_diff.jpg')).catch(() => ''),
    wallNormal: await b64(path.join(wall, 'wood_plank_wall_nor.jpg')).catch(() => '')
  };
}

// Khối JSON đầu tiên trọn vẹn trong chuỗi (bỏ phần rác phía sau); null nếu không có.
function firstJson(text) {
  const t = String(text || ''), open = t.indexOf('{');
  if (open < 0) return null;
  let depth = 0, inString = false, escaped = false;
  for (let i = open; i < t.length; i++) {
    const ch = t[i];
    if (inString) { if (escaped) escaped = false; else if (ch === '\\') escaped = true; else if (ch === '"') inString = false; continue; }
    if (ch === '"') inString = true;
    else if (ch === '{') depth++;
    else if (ch === '}' && !--depth) { try { return JSON.parse(t.slice(open, i + 1)); } catch { return null; } }
  }
  return null;
}

// Ghi meo.json lần lượt (mỗi thư mục một hàng chờ), qua file tạm riêng rồi đổi tên.
function createSaver() {
  const queues = new Map();
  let seq = 0;
  return function saveProject(dir, project) {
    const file = path.join(dir, 'meo.json'), text = JSON.stringify(project, null, 1);
    const next = (queues.get(file) || Promise.resolve()).catch(() => {}).then(async () => {
      const tmp = `${file}.${process.pid}-${++seq}.tmp`;
      await fs.writeFile(tmp, text);
      await fs.rename(tmp, file);
    });
    queues.set(file, next);
    return next;
  };
}

// Đọc meo.json; file đã dính đuôi rác (bản cũ) thì lấy khối JSON trọn vẹn ở đầu và ghi lại cho sạch.
async function readProject(dir, missing) {
  const file = path.join(dir, 'meo.json');
  const text = await fs.readFile(file, 'utf8').catch(() => { throw Error(missing); });
  try { return JSON.parse(text); }
  catch {
    const project = firstJson(text);
    if (!project) throw Error('File nháp meo.json của video này bị hỏng. Bấm «Muse tự làm video» để làm lại từ đầu.');
    await fs.writeFile(file, JSON.stringify(project, null, 1)).catch(() => {});
    return project;
  }
}

const clock = s => { s = Math.max(0, Math.floor(s)); const m = Math.floor(s / 60); return `${m}:${String(s % 60).padStart(2, '0')}`; };
const hashtagsOf = (script, extra = []) => [...new Set([...extra, ...script.hashtags])].join(' ');

// Tiêu đề + mô tả có mốc chương + thẻ cho video dài.
function longPack(script, timeline) {
  const chapters = ['0:00 Intro', ...timeline.segments.filter(s => s.kind === 'card').map(s => `${clock(s.start)} ${script.tips[s.tip].title}`)];
  const description = [script.description || script.intro, '', ...chapters, '', hashtagsOf(script)].join('\n').trim();
  return { title: script.title.slice(0, 100), description, tags: script.keywords.join(', ').slice(0, 480) };
}
function shortPack(script, index) {
  const tip = script.tips[index];
  const title = `${tip.title} #shorts`.slice(0, 100);
  const description = [tip.hook, tip.why, '', hashtagsOf(script, ['#shorts'])].filter((l, i) => l || i === 2).join('\n').trim();
  const tags = [tip.title, ...script.keywords].join(', ').slice(0, 480);
  return { title, description, tags };
}
const packText = p => `TIÊU ĐỀ\n${p.title}\n\nMÔ TẢ\n${p.description}\n\nTHẺ (tags)\n${p.tags}\n`;

function thumbPrompt(script, index, aspect) {
  const G = Kits.GENRES[Kits.genreOf(script.genre)];
  const tip = script.tips[index ?? 0];
  const words = index == null ? (script.title.split(/\s+/).slice(0, 4).join(' ')) : tip.title;
  return [
    `Create a ${aspect === '9:16' ? 'vertical 9:16' : 'horizontal 16:9'} YouTube thumbnail for ${G.thumb}.`,
    `Scene: ${G.scene}, showing this trick: "${tip.title}" (${tip.hook}).`,
    'Warm workshop light, shallow depth of field, strong contrast, one clear focal point, a bright green check mark or a red X where it helps.',
    `Large bold readable text: "${words.toUpperCase()}". No other text, no logos, no watermarks, no faces.`
  ].join(' ');
}

function createTipsService({ writer, voice, renderFrames, getSettings = () => ({}), ensureAllowed = async () => {}, notify = () => {}, thumbnail = null, now = () => new Date() }) {
  const state = { busy: false, phase: '', progress: '', done: 0, total: 0, step: 0, steps: 0, error: '', dir: '', outputs: [], preview: '', previewAt: 0, warning: '' };
  let controller = null;
  const say = (progress, extra = {}) => { Object.assign(state, { progress }, extra); notify(); };
  const status = () => ({ ...state, outputs: [...state.outputs], write: writer?.status() || {} });
  const check = signal => { if (signal.aborted) throw Object.assign(Error('Đã dừng.'), { name: 'AbortError' }); };
  const exists = file => fs.stat(file).then(s => s.isFile() && s.size > 1000, () => false);

  // Nháp được lưu lúc Muse đang viết (không chờ) và lúc dựng: ghi lần lượt từng lần, mỗi lần một file tạm riêng.
  // Trước đây hai lần ghi cùng lúc vào một file tạm làm meo.json dính đuôi rác («Unexpected non-whitespace character after JSON»).
  const saveProject = createSaver();

  // Vẽ một dòng thời gian thành video không tiếng.
  async function renderSilent({ tools, script, assets, timeline, out, temp, label, signal, workers, log }) {
    const frames = Math.round(timeline.total * timeline.fps);
    for (const fallback of [false, true]) {
      const started = Date.now();
      let written = 0, windows = 0;
      say(`${label} · vẽ 0/${frames} khung`, { done: 0, total: frames });
      const opts = fallback ? { threads: 1, inputThreads: 1, filterThreads: 1, lowMemory: true, preset: 'ultrafast', crf: 18 } : { threads: Math.max(2, Math.min(8, Math.floor(os.cpus().length / 3))), inputThreads: 1, filterThreads: 1, crf: 19 };
      try {
        await run(tools.ffmpeg, videoArgs({ out, ...opts }), {
          signal,
          feed: async (stdin, inputSignal) => {
            await renderFrames({
              timeline, raw: { script, assets }, fps: FPS, signal: inputSignal, workers: fallback ? 1 : workers,
              onInfo: info => { windows = Number(info?.workers) || 0; },
              onFrame: async buffer => {
                if (inputSignal.aborted || signal.aborted) return { stop: true };
                await writeChunk(stdin, Buffer.from(buffer));
                written++;
                if (written % 30 === 0 || written === frames) {
                  const speed = written / Math.max(1, (Date.now() - started) / 1000), left = Math.max(0, Math.round((frames - written) / Math.max(speed, .1)));
                  const extra = { done: written };
                  try { const file = path.join(temp, `xem-truoc-${Math.floor(written / 30) % 2}.jpg`); await fs.writeFile(file, Buffer.from(buffer)); Object.assign(extra, { preview: file, previewAt: Date.now() }); } catch { /* không có xem trước thì thôi */ }
                  say(`${label} · vẽ ${written}/${frames} khung · ${speed.toFixed(1)} khung/giây${windows > 1 ? ` · ${windows} cửa sổ` : ''} · còn khoảng ${left >= 90 ? Math.round(left / 60) + ' phút' : left + ' giây'}`, extra);
                }
                return { stop: false };
              }
            });
            stdin.end();
          }
        });
        check(signal);
        if (written < frames) throw Error(`Chỉ vẽ được ${written}/${frames} khung hình. Bấm «Làm tiếp».`);
        return;
      } catch (error) {
        if (signal.aborted || error.name === 'AbortError' || !('ffmpegExit' in error)) throw error;
        await fs.appendFile(log, `${new Date().toISOString()} · ${label} · ${written}/${frames} khung · exit=${error.ffmpegExit}\n${error.stderr || error.message}\n\n`, 'utf8').catch(() => {});
        if (fallback) throw Object.assign(error, { message: `Không xuất được H.264 (${written}/${frames} khung). ${error.message}` });
        await fs.rm(out, { force: true });
        say(`${label} · FFmpeg lỗi H.264, thử lại với 1 cửa sổ vẽ…`);
      }
    }
  }

  // Vẽ + ghép tiếng cho một video (long hoặc Shorts của một mẹo).
  async function buildOne({ tools, script, assets, timeline, voices, bank, music, out, temp, label, signal, workers, log, musicVolume }) {
    const silent = path.join(temp, 'hinh.mp4'), wav = path.join(temp, 'tieng.wav'), part = out.replace(/\.mp4$/i, '.dang-dung.mp4');
    await renderSilent({ tools, script, assets, timeline, out: silent, temp, label, signal, workers, log });
    say(`${label} · ghép tiếng và nhạc…`, { phase: 'sound' });
    Sound.mixTo(wav, { total: timeline.total, voice: timeline.voice.map(v => ({ at: v.at, samples: voices.get(v.id) })).filter(v => v.samples), sfx: timeline.sfx, bank, music, musicVolume });
    await run(tools.ffmpeg, ['-hide_banner', '-loglevel', 'error', '-nostdin', '-y', '-i', silent, '-i', wav,
      '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-af', 'loudnorm=I=-15:TP=-1.5:LRA=11', '-ar', '48000', '-c:a', 'aac', '-b:a', '192k', '-t', num(timeline.total), '-movflags', '+faststart', part], { signal });
    await fs.rename(part, out);
    await fs.rm(silent, { force: true });
    await fs.rm(wav, { force: true });
  }

  // Danh sách ảnh bìa của một video mẹo: video dài (nếu có) và từng Shorts (nếu chọn).
  function thumbList(dir, script, opt) {
    const list = [];
    if (opt.long) list.push({ name: cleanName(script.title, 'Meo-vat') + '-anh-bia', folder: dir, index: null, aspect: '16:9' });
    if (opt.shorts && opt.shortThumbs) script.tips.forEach((tip, i) => list.push({ name: `${String(i + 1).padStart(2, '0')}-${cleanName(tip.title, 'Meo')}-anh-bia`, folder: path.join(dir, 'Shorts'), index: i, aspect: '9:16' }));
    return list;
  }
  const filesOf = async w => (await fs.readdir(w.folder).catch(() => [])).filter(f => f.startsWith(w.name + '.'));
  // redraw: vẽ lại cả ảnh đã có.
  async function drawThumbs({ dir, script, opt, signal, redraw = false }) {
    const wanted = thumbList(dir, script, opt), failed = [];
    let done = 0;
    for (const [k, w] of wanted.entries()) {
      check(signal);
      if (!redraw && (await filesOf(w)).length) continue;
      say(`Muse đang vẽ ảnh bìa ${k + 1}/${wanted.length}…`, { phase: 'thumbs' });
      try { await thumbnail({ prompt: thumbPrompt(script, w.index, w.aspect), dir: w.folder, name: w.name, aspect: w.aspect, signal }); done++; }
      catch (e) { if (e.name === 'AbortError') throw e; failed.push(String(e.message)); break; }
    }
    state.warning = failed.length ? 'Video đã xong nhưng chưa vẽ được ảnh bìa: ' + failed[0] + ' · Bấm «Muse vẽ ảnh bìa» để thử lại.' : '';
    return done;
  }

  // Vẽ (hoặc vẽ lại) ảnh bìa cho video đã làm xong.
  async function thumbs({ dir }) {
    if (state.busy) throw Error('Đang làm một video mẹo. Chờ xong hoặc bấm Dừng.');
    if (!thumbnail) throw Error('Chưa nối được Muse vẽ ảnh.');
    const project = await readProject(dir, 'Không thấy video mẹo để vẽ ảnh bìa.');
    if (!project.script) throw Error('Video này chưa có kịch bản. Bấm «Làm tiếp video dang dở».');
    controller = new AbortController();
    const signal = controller.signal;
    Object.assign(state, { busy: true, phase: 'thumbs', progress: 'Muse đang vẽ ảnh bìa…', error: '', warning: '', dir, outputs: [], preview: '', previewAt: 0 });
    notify();
    try {
      await ensureAllowed();
      const wanted = thumbList(dir, project.script, project.options), missing = [];
      for (const w of wanted) if (!(await filesOf(w)).length) missing.push(w);
      const done = await drawThumbs({ dir, script: project.script, opt: project.options, signal, redraw: !missing.length });
      say(state.warning ? 'Chưa vẽ được ảnh bìa.' : `Đã vẽ ${done} ảnh bìa`, { phase: 'done' });
      return { dir, warning: state.warning };
    } catch (error) {
      state.error = error.name === 'AbortError' ? '' : String(error.message);
      state.progress = error.name === 'AbortError' ? 'Đã dừng.' : '';
      throw error;
    } finally {
      state.busy = false; controller = null;
      notify();
    }
  }

  // options: { count, note, long, shorts, thumbs, shortThumbs, musicVolume, workers }. resumeDir: làm tiếp video dang dở.
  async function make({ root, options = {}, resumeDir = '', avoid = [], onProject = () => {} }) {
    if (state.busy) throw Error('Đang làm một video mẹo. Chờ xong hoặc bấm Dừng.');
    controller = new AbortController();
    const signal = controller.signal;
    Object.assign(state, { busy: true, phase: 'prepare', progress: 'Đang chuẩn bị…', done: 0, total: 0, step: 0, steps: 0, error: '', warning: '', dir: resumeDir, outputs: [], preview: '', previewAt: 0 });
    notify();
    let temp = '';
    try {
      await ensureAllowed();
      const settings = getSettings();
      const tools = await checkTools(settings.ffmpeg || 'ffmpeg').catch(() => { throw Error('Cần FFmpeg để dựng video. Chọn file ffmpeg (cùng thư mục với ffprobe) ở «Kết nối & cài đặt».'); });
      // Kiểm giọng đọc TRƯỚC khi tốn lượt Muse.
      if (!voice.status().ready?.chatterbox) throw Error('Chưa cài giọng Chatterbox. Bấm «Cài Chatterbox» rồi bấm lại.');

      let dir = resumeDir, project = null;
      if (dir) project = await readProject(dir, 'Không đọc được video dang dở. Bấm «Muse tự làm video».');
      if (!project) {
        const stamp = now(), two = n => String(n).padStart(2, '0');
        dir = path.join(root, `${stamp.getFullYear()}-${two(stamp.getMonth() + 1)}-${two(stamp.getDate())}-${two(stamp.getHours())}${two(stamp.getMinutes())}${two(stamp.getSeconds())}`);
        project = { options: { genre: options.genre === 'tile' ? 'tile' : 'wood', count: options.count, note: String(options.note || '').slice(0, 300), long: options.long !== false, shorts: options.shorts !== false, thumbs: options.thumbs !== false, shortThumbs: Boolean(options.shortThumbs), musicVolume: Number.isFinite(Number(options.musicVolume)) ? Math.max(0, Math.min(2, Number(options.musicVolume))) : 1, workers: Math.max(0, Math.min(16, Math.round(Number(options.workers)) || 0)) } };
      }
      const opt = project.options;
      if (!opt.long && !opt.shorts) throw Error('Chọn ít nhất một loại: video dài hoặc Shorts.');
      await fs.mkdir(dir, { recursive: true });
      await saveProject(dir, project);
      state.dir = dir;
      await onProject(dir);

      // 1. Kịch bản.
      if (!project.script) {
        say('Muse đang chọn đề tài…', { phase: 'write' });
        const { script } = await writer.write({ options: { genre: opt.genre || 'wood', count: opt.count, note: opt.note, avoid }, resume: project.draft || null, signal,
          onDraft: draft => { project.draft = draft; saveProject(dir, project).catch(() => {}); } });
        project.script = script; delete project.draft;
        await saveProject(dir, project);
      }
      check(signal);
      const script = project.script;

      // 2. Lời đọc (giọng đã đọc rồi được dùng lại).
      say('Đang đọc lời bằng Chatterbox…', { phase: 'voice' });
      const items = Plan.narration(script).filter(n => opt.long || n.id === 'end' || /^t\d/.test(n.id));
      const spoken = await voice.synth({ ...VOICE, items, dir: path.join(dir, 'giong'), signal, onProgress: message => say(`Giọng đọc: ${message}`) });
      check(signal);
      const durations = {}, voices = new Map();
      for (const v of spoken) { durations[v.id] = v.seconds; voices.set(v.id, Sound.levelVoice(await Sound.decode(tools.ffmpeg, v.file, signal))); }

      // 3. Dựng video.
      say('Đang nạp bàn tay, chữ, xưởng…', { phase: 'render' });
      const assets = await loadAssets(), bank = Sound.loadBank(path.join(assetDir('sfx'), 'wood')), music = Sound.makeMusic();
      temp = path.join(dir, '.dang-dung');
      await fs.rm(temp, { recursive: true, force: true });
      await fs.mkdir(temp, { recursive: true });
      const log = path.join(dir, 'loi-ma-hoa.txt');
      const jobs = [];
      if (opt.long) jobs.push({ name: cleanName(script.title, 'Meo-vat'), folder: dir, only: null, aspect: '16:9', label: 'Video dài' });
      if (opt.shorts) script.tips.forEach((tip, i) => jobs.push({ name: `${String(i + 1).padStart(2, '0')}-${cleanName(tip.title, 'Meo')}`, folder: path.join(dir, 'Shorts'), only: i, aspect: '9:16', label: `Shorts ${i + 1}/${script.tips.length}` }));
      state.steps = jobs.length;
      for (const [j, job] of jobs.entries()) {
        check(signal);
        state.step = j + 1;
        await fs.mkdir(job.folder, { recursive: true });
        const out = path.join(job.folder, job.name + '.mp4');
        const timeline = Plan.compile(script, { aspect: job.aspect, only: job.only, durations });
        const pack = job.only == null ? longPack(script, timeline) : shortPack(script, job.only);
        await fs.writeFile(path.join(job.folder, job.name + '.txt'), packText(pack), 'utf8');
        if (!(await exists(out))) await buildOne({ tools, script, assets, timeline, voices, bank, music, out, temp, label: job.label, signal, workers: Number(options.workers) || Number(opt.workers) || Number(settings.tipsWorkers) || 0, log, musicVolume: opt.musicVolume });
        state.outputs.push(out);
        say(`${job.label} đã xong`, { phase: 'render', preview: '', previewAt: 0 });
      }

      // 4. Ảnh bìa (Muse vẽ). Lỗi ảnh bìa không làm hỏng video; bấm «Muse vẽ ảnh bìa» để vẽ sau.
      if (opt.thumbs && thumbnail) await drawThumbs({ dir, script, opt, signal });

      await fs.rm(temp, { recursive: true, force: true });
      project.done = true;
      await saveProject(dir, project);
      say(`Xong ${state.outputs.length} video`, { phase: 'done', preview: '', previewAt: 0 });
      return { dir, outputs: [...state.outputs], titles: script.tips.map(t => t.title), warning: state.warning };
    } catch (error) {
      state.error = error.name === 'AbortError' ? '' : String(error.message);
      Object.assign(state, { preview: '', previewAt: 0, progress: error.name === 'AbortError' ? 'Đã dừng.' : '' });
      if (temp) await fs.rm(temp, { recursive: true, force: true }).catch(() => {});
      throw error;
    } finally {
      state.busy = false; controller = null;
      notify();
    }
  }

  const cancel = () => { controller?.abort(); writer?.cancel(); };
  return { make, thumbs, cancel, status, get busy() { return state.busy; } };
}

module.exports = { createTipsService, firstJson, createSaver, readProject, loadAssets, longPack, shortPack, packText, thumbPrompt, FOLDER, VOICE };
