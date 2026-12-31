'use strict';
// Tab «Video mẹo»: dựng một bộ mẹo đã làm sẵn (tips/<bộ>/: code cảnh 3D, tay cầm bút, lời đọc, chữ, ảnh mẫu bìa) ngay trên máy người dùng.
// Bộ vẽ là code Python + C++ đi kèm app (tips-runtime trên Windows). Các bước, chạy lần lượt, dừng được và dựng tiếp được:
//   1. vẽ video dài 16:9 theo từng khúc (farm.py; khúc đã có thì bỏ qua)   2. tiếng: lời đọc, tiếng thao tác, tiếng ting, nhạc nền (audio.py)
//   3. ghép video dài (assemble.py)   4. vẽ Shorts 9:16 cho các mẹo đã chọn (shorts.py)   5. ghép từng Short với đúng đoạn tiếng của nó
//   6. chép chữ đăng YouTube (tiêu đề, mô tả, hashtag, tag) và lệnh vẽ ảnh bìa cạnh video.
const fsp = require('node:fs/promises');
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const { spawn } = require('node:child_process');
const { createHash } = require('node:crypto');
const Plan = require('./tips-plan.js');

const FOLDER = 'VideoMeo';
const LOOKS = 5;   // số bộ màu trong engine/look.py

const exists = f => fsp.stat(f).then(s => s.isFile() || s.isDirectory(), () => false);

// Bộ vẽ đổi (cập nhật app) thì khúc đã vẽ không còn khớp: bỏ khúc cũ và tiếng cũ, vẽ lại. Lời đọc giữ nguyên.
async function freshChunks(work, engine) {
  const h = createHash('sha1');
  for (const f of (await fsp.readdir(engine)).filter(f => /\.(py|cpp)$/.test(f)).sort()) h.update(f).update(await fsp.readFile(path.join(engine, f)));
  const sig = h.digest('hex'), file = path.join(work, 'engine.sig');
  if (await fsp.readFile(file, 'utf8').catch(() => '') === sig) return false;
  const had = await exists(path.join(work, 'chunks'));
  await Promise.all(['chunks', 'shorts', 'mix.wav'].map(n => fsp.rm(path.join(work, n), { recursive: true, force: true })));
  await fsp.mkdir(work, { recursive: true });
  await fsp.writeFile(file, sig, 'utf8');
  return had;
}
const stopped = () => Object.assign(Error('Đã dừng.'), { name: 'AbortError' });

// Số tiến trình vẽ: mỗi tiến trình một lõi CPU và khoảng 0,7 GB RAM; chừa một lõi cho máy.
// Mỗi tiến trình vẽ dùng khoảng 0,55 GB (đo trên bộ 10 mẹo, 1080p); tính 1 GB cho chắc và chừa 2 GB cho app, Chatterbox, Windows.
const GB = 1024 ** 3, PER_WORKER = 1 * GB, RESERVE = 2 * GB;
function defaultWorkers({ cpus = (os.cpus() || []).length, free = os.freemem() } = {}) {
  const byRam = Math.floor((free - RESERVE) / PER_WORKER);
  return Math.max(1, Math.min(Math.max(1, cpus - 1), byRam, 12));
}
// Lỗi hết RAM của Python/numpy/C++: vẽ lại với ít tiến trình hơn (khúc đã vẽ xong được giữ).
const isOutOfMemory = e => /MemoryError|Unable to allocate|Cannot allocate memory|out of memory|bad_alloc|paging file is too small/i.test(String(e && e.message || e));

// Python đi kèm app (Windows: resources/tips-runtime/python/python.exe), hoặc python của máy khi chạy từ mã nguồn.
function findPython({ resourcesPath = process.resourcesPath, configured = '' } = {}) {
  const list = [configured, resourcesPath && path.join(resourcesPath, 'tips-runtime', 'python', process.platform === 'win32' ? 'python.exe' : 'bin/python3')].filter(Boolean);
  for (const p of list) if (fs.existsSync(p)) return p;
  return process.platform === 'win32' ? 'python' : 'python3';
}

// Thư mục chứa các bộ mẹo: resources/tips khi đã cài, MuseVideoStudio/tips khi chạy từ mã nguồn.
function findPackRoot({ resourcesPath = process.resourcesPath } = {}) {
  const list = [resourcesPath && path.join(resourcesPath, 'tips'), path.join(__dirname, '..', 'tips')].filter(Boolean);
  return list.find(p => fs.existsSync(p)) || list[list.length - 1];
}

async function listPacks(root) {
  const out = [];
  let names = [];
  try { names = await fsp.readdir(root); } catch { return out; }
  for (const name of names.sort()) {
    try { const p = JSON.parse(await fsp.readFile(path.join(root, name, 'pack.json'), 'utf8')); if (p && p.id && Array.isArray(p.tips)) out.push({ ...p, dir: path.join(root, name) }); } catch { /* không phải bộ mẹo */ }
  }
  return out;
}

// Danh sách khung cho tiến độ: dòng in ra của farm.py «(đã/tổng, …)» và shorts.py «chunk tipNN k done».
const farmDone = line => { const m = /\((\d+)\/(\d+),/.exec(line); return m ? { done: +m[1], total: +m[2] } : null; };

// Giờ còn lại tính theo tốc độ trong 10 phút gần nhất. Bỏ qua 15 giây đầu: khi làm tiếp, các khúc đã vẽ được đếm dồn ngay lúc đầu.
function makeEta(now = Date.now) {
  const start = now(), seen = [];
  return (done, total) => {
    const t = now();
    if (t - start < 15000) return '';
    seen.push({ t, done });
    while (seen.length > 2 && t - seen[1].t > 600000) seen.shift();
    const made = done - seen[0].done, took = t - seen[0].t;
    if (made < 30 || took < 30000 || total <= done) return '';
    const ms = (total - done) * took / made, left = Math.round(ms / 1000);
    if (left < 60) return ` · còn khoảng ${left} giây`;
    const at = new Date(t + ms), two = v => String(v).padStart(2, '0');
    return ` · còn khoảng ${Math.round(left / 60)} phút (xong lúc ${two(at.getHours())}:${two(at.getMinutes())})`;
  };
}

function createTipsService({ getSettings, notify = () => {}, resourcesPath = process.resourcesPath, spawnImpl = spawn, ffmpegDir = null, writeTips = null, cancelWrite = null, synth = null, lastMuse = null, rememberMuse = null } = {}) {
  let state = { busy: false, phase: '', progress: '', done: 0, total: 0, error: '', pack: '', output: '' };
  let controller = null, child = null;
  const set = patch => { state = { ...state, ...patch }; notify(); };
  const status = () => ({ ...state });

  // Chạy một bước Python; mỗi dòng in ra được đưa cho onLine. Bấm Dừng thì tắt cả cây tiến trình (cả các tiến trình vẽ con).
  function run(python, args, { cwd, env, signal, onLine = () => {} }) {
    return new Promise((resolve, reject) => {
      if (signal.aborted) return reject(stopped());
      const p = spawnImpl(python, ['-u', '-B', ...args], { cwd, env, windowsHide: true, shell: false, detached: process.platform !== 'win32', stdio: ['ignore', 'pipe', 'pipe'] });
      child = p;
      let tail = '', err = '';
      const feed = b => { const lines = (tail + b.toString('utf8')).split(/\r?\n/); tail = lines.pop(); for (const l of lines) if (l.trim()) onLine(l); };
      p.stdout.on('data', feed);
      p.stderr.on('data', b => { err = (err + b.toString('utf8')).slice(-6000); });
      const kill = () => {
        try {
          if (process.platform === 'win32') spawnImpl('taskkill', ['/pid', String(p.pid), '/T', '/F'], { windowsHide: true, stdio: 'ignore' });
          else process.kill(-p.pid, 'SIGTERM');
        } catch { try { p.kill(); } catch { /* đã thoát */ } }
      };
      signal.addEventListener('abort', kill, { once: true });
      p.once('error', e => { signal.removeEventListener('abort', kill); child = null; reject(Error(`Không chạy được bộ vẽ mẹo (${e.code || e.message}). Cài lại Muse để có đủ bộ vẽ.`)); });
      p.once('close', code => {
        signal.removeEventListener('abort', kill); child = null;
        if (tail.trim()) onLine(tail);
        if (signal.aborted) return reject(stopped());
        if (code !== 0) {
          const lines = err.trim().split(/\r?\n/).filter(Boolean);
          return reject(Error(`Bộ vẽ mẹo báo lỗi ở bước ${path.basename(args[0])}: ${lines.slice(-2).join(' ').slice(0, 400) || 'mã ' + code}`));
        }
        resolve();
      });
    });
  }

  async function make({ pack: packId, long = true, shorts = [], workers = 0 } = {}) {
    if (state.busy) throw Error('Đang dựng một video mẹo. Chờ xong hoặc bấm Dừng.');
    const settings = getSettings();
    if (!settings.output) throw Error('Chọn thư mục lưu video trước.');
    const packs = await listPacks(findPackRoot({ resourcesPath }));
    const pack = packs.find(p => p.id === packId) || packs[0];
    if (!pack) throw Error('Bản này chưa kèm bộ mẹo nào.');
    const picked = pack.tips.filter(t => shorts.includes(t.id));
    if (!long && !picked.length) throw Error('Chọn video dài hoặc ít nhất một Short.');
    controller = new AbortController();
    set({ busy: true, phase: 'prepare', progress: 'Đang chuẩn bị bộ vẽ mẹo…', done: 0, total: 0, error: '', pack: pack.id, output: path.join(settings.output, FOLDER, pack.id), mode: 'pack' });
    try {
      return await renderJob({ pack, out: path.join(settings.output, FOLDER, pack.id), longName: pack.long || `${pack.id}.mp4`, long, picked, workers, env: {}, copyPack: true });
    } catch (error) {
      set({ error: error.name === 'AbortError' ? '' : String(error.message || error), progress: error.name === 'AbortError' ? 'Đã dừng. Các khúc đã vẽ được giữ lại: bấm «Dựng video mẹo» để vẽ tiếp từ chỗ dừng.' : state.progress, phase: error.name === 'AbortError' ? 'stopped' : 'error' });
      throw error;
    } finally { controller = null; set({ busy: false }); }
  }

  // Muse tự nghĩ: Muse viết mẹo (tips-write.cjs) → Chatterbox đọc lời → ảnh mẫu bìa → dựng như bộ làm sẵn.
  // Mọi video mẹo Muse đã nghĩ (kể cả chưa dựng xong): mẹo, ca sửa, tên và câu mở đầu, để video sau không lặp.
  async function history(base, options) {
    const genre = Plan.options(options).genre, found = [];
    for (const e of await fsp.readdir(base, { withFileTypes: true }).catch(() => [])) {
      if (!e.isDirectory()) continue;
      const o = await fsp.readFile(path.join(base, e.name, 'outline.json'), 'utf8').then(JSON.parse, () => null);
      if (o && Array.isArray(o.tips)) found.push({ o, at: (e.name.match(/\d{12}$/) || [''])[0] });
    }
    found.sort((a, b) => a.at.localeCompare(b.at));
    const same = found.filter(v => Plan.options({ genre: v.o.genre }).genre === genre);
    const tips = same.flatMap(v => v.o.tips);
    return { ...options,
      avoid: [...new Set([...(options.avoid || []), ...tips.map(t => t && t.title)].filter(Boolean))],
      usedCases: [...new Set(found.flatMap(v => v.o.tips.map(t => t && t.repair)).filter(Boolean))],
      past: same.slice(-8).map(v => [v.o.upload?.title || v.o.title, (v.o.hook || [])[0]].filter(Boolean).join(' — ')),
      round: same.length,
      // video liền trước dùng bộ màu nào thì video này dùng bộ kế tiếp
      look: found.length ? ((Number(found[found.length - 1].o.look) || 0) + 1) % LOOKS : 0 };
  }

  async function makeMuse({ options = {}, long = true, shorts = true, workers = 0, again = false } = {}) {
    if (state.busy) throw Error('Đang dựng một video mẹo. Chờ xong hoặc bấm Dừng.');
    if (!writeTips) throw Error('Bản này chưa nối Muse nghĩ mẹo.');
    const settings = getSettings();
    if (!settings.output) throw Error('Chọn thư mục lưu video trước.');
    const packs = await listPacks(findPackRoot({ resourcesPath }));
    const pack = packs.find(p => p.id === 'woodworking-1') || packs[0];
    if (!pack) throw Error('Bản này thiếu bộ vẽ mẹo. Cài lại Muse.');
    controller = new AbortController();
    const signal = controller.signal;
    const base = path.join(settings.output, FOLDER), draftFile = path.join(base, '.muse-nhap.json');
    set({ busy: true, phase: 'write', progress: 'Muse đang nghĩ mẹo…', done: 0, total: 0, error: '', pack: 'muse', output: '', mode: 'muse' });
    const started = Date.now();
    try {
      await fsp.mkdir(base, { recursive: true });
      options = await history(base, options);
      // Dựng tiếp video Muse đã nghĩ lần trước (chưa xong) thay vì nghĩ bộ mới.
      let out = again && lastMuse ? lastMuse() : '';
      let script = out ? await fsp.readFile(path.join(out, 'script.json'), 'utf8').then(JSON.parse, () => null) : null;
      let outline = out ? await fsp.readFile(path.join(out, 'outline.json'), 'utf8').then(JSON.parse, () => null) : null;
      if (!script || !outline) {
        const resume = await fsp.readFile(draftFile, 'utf8').then(JSON.parse, () => null);
        const abort = () => cancelWrite && cancelWrite();
        signal.addEventListener('abort', abort, { once: true });
        let r;
        try { r = await writeTips({ options, resume: resume && resume.options && JSON.stringify(resume.options) === JSON.stringify(Plan.options(options)) ? resume.draft : null, onDraft: d => fsp.writeFile(draftFile, JSON.stringify({ options: Plan.options(options), draft: d }), 'utf8').catch(() => {}), onProgress: msg => set({ progress: msg }) }); }
        finally { signal.removeEventListener('abort', abort); }
        if (signal.aborted) throw stopped();
        script = r.script; outline = { ...r.outline, look: options.look };
        const stamp = new Date().toISOString().slice(0, 16).replace(/[-:T]/g, '');
        out = path.join(base, `${Plan.slug(outline.title)}-${stamp}`);
        await fsp.mkdir(out, { recursive: true });
        await fsp.writeFile(path.join(out, 'script.json'), JSON.stringify(script, null, 1), 'utf8');
        await fsp.writeFile(path.join(out, 'outline.json'), JSON.stringify(outline, null, 1), 'utf8');
        await fsp.rm(draftFile, { force: true });
        if (rememberMuse) rememberMuse(out);
      }
      set({ output: out });
      const work = path.join(out, '.dang-dung'), vo = path.join(work, 'vo');
      await fsp.mkdir(vo, { recursive: true });
      // lời đọc: Chatterbox giọng gốc, đặt tên theo câu (sha1) như bộ vẽ tìm
      const lines = Plan.spoken(script), key = t => createHash('sha1').update(t, 'utf8').digest('hex').slice(0, 12) + '.wav';
      const todo = lines.filter(t => !fs.existsSync(path.join(vo, key(t))));
      if (todo.length) {
        if (!synth) throw Error('Bản này chưa nối giọng đọc Chatterbox.');
        set({ phase: 'voice', progress: `Chatterbox đang đọc lời ${lines.length - todo.length}/${lines.length} câu…`, done: lines.length - todo.length, total: lines.length });
        const got = await synth({ items: todo.map((text, i) => ({ id: 'l' + i, label: String(i + 1), text })), dir: path.join(work, 'giong'), signal,
          onProgress: msg => set({ progress: 'Chatterbox: ' + msg }) });
        for (const g of got) { const i = Number(String(g.id).slice(1)); await fsp.copyFile(g.file, path.join(vo, key(todo[i]))); }
      }
      const tips = script.tips.map((t, i) => ({ id: 'tip' + String(i + 1).padStart(2, '0'), name: Plan.slug(t.title).slice(0, 32), title: t.title }));
      const texts = Plan.uploadTexts(outline), prompts = Plan.thumbPrompts(outline);
      const result = await renderJob({ pack, out, longName: Plan.slug(outline.title) + '.mp4', long, picked: shorts ? tips : [], workers, started,
        env: { TIPS_SCRIPT: path.join(out, 'script.json'), VO_DIR: vo, TIPS_LOOK: String(outline.look || 0) }, texts: { 'long-upload-text.txt': texts.long, 'shorts-upload-text.txt': texts.shorts }, prompts });
      return result;
    } catch (error) {
      set({ error: error.name === 'AbortError' ? '' : String(error.message || error), progress: error.name === 'AbortError' ? 'Đã dừng. Bấm «Dựng tiếp video Muse vừa nghĩ» để làm tiếp từ chỗ dừng.' : state.progress, phase: error.name === 'AbortError' ? 'stopped' : 'error' });
      throw error;
    } finally { controller = null; set({ busy: false }); }
  }

  async function renderJob({ pack, out, longName, long, picked, workers, env: extra, copyPack = false, texts = null, prompts = null, started = Date.now() }) {
    const settings = getSettings(), signal = controller.signal;
    const work = path.join(out, '.dang-dung');
    const engine = path.join(pack.dir, 'engine'), python = findPython({ resourcesPath, configured: settings.tipsPython || '' });
    const ffdir = ffmpegDir ? await ffmpegDir() : '';
    const env = { ...process.env, PATH: [ffdir, process.env.PATH || process.env.Path || ''].filter(Boolean).join(path.delimiter), PYTHONIOENCODING: 'utf-8', PYTHONDONTWRITEBYTECODE: '1',
      OPENBLAS_NUM_THREADS: '1', OMP_NUM_THREADS: '1', MKL_NUM_THREADS: '1',   // mỗi tiến trình vẽ một nhân: nhiều tiến trình tự mở thêm luồng sẽ giẫm chân nhau
      VO_DIR: path.join(pack.dir, 'vo'), SCAN_ASSETS: path.join(pack.dir, 'assets', 'scan'), HAND_ASSETS: path.join(pack.dir, 'assets', 'hand'), FONT_DIR: path.join(pack.dir, 'fonts'), ...extra };
    delete env.VERTICAL;
    if (!extra.TIPS_SCRIPT) delete env.TIPS_SCRIPT;
    let n = Math.max(1, Math.min(64, Math.round(Number(workers)) || defaultWorkers()));
    // Chạy farm.py / shorts.py; nếu máy hết RAM thì giảm một nửa số tiến trình và chạy tiếp (khúc nào đã xong thì bỏ qua).
    const pooled = async (make, options) => {
      for (;;) {
        try { return await run(python, make(n), options()); } catch (e) {
          if (!isOutOfMemory(e) || n <= 1 || signal.aborted) throw e;
          n = Math.max(1, Math.floor(n / 2));
          set({ progress: `Máy thiếu RAM, vẽ tiếp với ${n} tiến trình vẽ…` });
        }
      }
    };
    const opt = (onLine = () => {}) => ({ cwd: engine, env, signal, onLine });
    set({ phase: 'prepare', progress: 'Đang chuẩn bị bộ vẽ mẹo…' });
    const result = { dir: out, long: '', shorts: [], texts: [] };
    {
      if (await freshChunks(work, engine)) set({ progress: 'Bộ vẽ đã đổi: vẽ lại video này từ đầu (giữ nguyên lời đọc)…' });
      await fsp.mkdir(path.join(work, 'chunks'), { recursive: true });
      const info = await new Promise((resolve, reject) => { let got = null; run(python, ['info.py', 'long'], opt(l => { try { got = JSON.parse(l); } catch { /* dòng khác */ } })).then(() => got ? resolve(got) : reject(Error('Bộ vẽ mẹo không trả số khung.')), reject); });
      const fps = info.fps, offset = {}; let acc = 0;
      for (const [name, frames] of info.segs) { offset[name] = acc; acc += frames; }
      // 1–3. video dài
      if (long) {
        const eta = makeEta();
        set({ phase: 'render', progress: `Đang vẽ video dài 16:9 (${n} tiến trình vẽ)…`, done: 0, total: acc });
        await pooled(k => ['farm.py', path.join(work, 'chunks'), String(k)], () => opt(l => {
          const d = farmDone(l); if (!d) return;
          set({ done: d.done, total: d.total, progress: `Đang vẽ video dài 16:9: khung ${d.done}/${d.total} (${n} tiến trình vẽ)${eta(d.done, d.total)}` });
        }));
      }
      set({ phase: 'audio', progress: 'Đang làm tiếng: lời đọc, tiếng thao tác, tiếng ting khi xong mẹo, nhạc nền…' });
      const mix = path.join(work, 'mix.wav');
      if (!await exists(mix)) { await run(python, ['audio.py', mix + '.part.wav'], opt()); await fsp.rename(mix + '.part.wav', mix); }
      if (long) {
        set({ phase: 'mux', progress: 'Đang ghép video dài…' });
        const file = path.join(out, longName);
        await run(python, ['assemble.py', path.join(work, 'chunks'), mix, file + '.part.mp4'], opt());
        await fsp.rename(file + '.part.mp4', file);
        await fsp.rm(file + '.part.mp4.txt', { force: true });   // danh sách khúc của assemble.py
        result.long = file;
      }
      // 4–5. Shorts
      if (picked.length) {
        let sinfo = null;
        await run(python, ['info.py', 'short', ...picked.map(t => t.id)], { ...opt(l => { try { sinfo = JSON.parse(l); } catch { /* dòng khác */ } }), env: { ...env, VERTICAL: '1' } });
        if (!sinfo || !sinfo.shorts) throw Error('Bộ vẽ mẹo không trả số khung của Shorts.');
        const total = picked.reduce((s, t) => s + sinfo.shorts[t.id].frames, 0);
        let base = 0; const eta = makeEta();
        await fsp.mkdir(path.join(out, 'shorts'), { recursive: true });
        for (const [k, t] of picked.entries()) {
          const si = sinfo.shorts[t.id], dir = path.join(work, 'shorts'), chunks = Math.ceil(si.frames / info.chunk);
          await fsp.mkdir(dir, { recursive: true });
          await pooled(k => ['shorts.py', dir, String(k), t.id], () => ({ ...opt(l => { const p = farmDone(l); if (!p) return; const d = base + p.done; set({ done: d, total, progress: `Đang vẽ Short ${k + 1}/${picked.length} (${t.title}): khung ${p.done}/${p.total}${eta(d, total)}` }); }), env: { ...env, VERTICAL: '1' } }));
          base += si.frames;
          // ghép khúc hình + đoạn tiếng đúng chỗ của mẹo này trong tiếng video dài (như mkshorts.py)
          const parts = fs.readdirSync(dir).filter(f => f.startsWith(t.id + '_') && f.endsWith('.mp4')).sort().map(f => path.join(dir, f));
          const list = path.join(work, `${t.id}-list.txt`);
          await fsp.writeFile(list, parts.map(p => `file '${p.replace(/\\/g, '/').replace(/'/g, "'\\''")}'\n`).join(''), 'utf8');
          const start = offset[t.id] / fps + si.start, dur = si.frames / fps;
          const file = path.join(out, 'shorts', `short-${t.id.slice(3)}-${t.name}.mp4`);
          set({ phase: 'mux', progress: `Đang ghép Short ${k + 1}/${picked.length}…` });
          await ffmpeg(env, ['-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', list, '-ss', start.toFixed(3), '-t', dur.toFixed(3), '-i', mix, '-map', '0:v', '-map', '1:a', '-c:v', 'copy',
            '-af', `afade=t=in:d=0.08,afade=t=out:st=${(dur - 0.45).toFixed(3)}:d=0.45`, '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', file + '.part.mp4'], signal);
          await fsp.rename(file + '.part.mp4', file);
          result.shorts.push(file);
        }
      }
      // 6. chữ đăng YouTube và lệnh vẽ ảnh bìa cho Muse
      if (copyPack) {
        for (const f of ['long-upload-text.txt', 'shorts-upload-text.txt']) { const src = path.join(pack.dir, 'text', f); if (await exists(src)) { await fsp.copyFile(src, path.join(out, f)); result.texts.push(path.join(out, f)); } }
        for (const kind of ['16x9', '9x16']) { const src = path.join(pack.dir, 'thumbs', kind); if (await exists(src)) await fsp.cp(src, path.join(out, 'anh-bia-lenh-ve', kind), { recursive: true }); }
      }
      for (const [f, text] of Object.entries(texts || {})) { await fsp.writeFile(path.join(out, f), text, 'utf8'); result.texts.push(path.join(out, f)); }
      if (prompts) {
        set({ phase: 'still', progress: 'Đang vẽ ảnh mẫu cho lệnh vẽ ảnh bìa…' });
        for (const kind of ['16x9', '9x16']) {
          const dir = path.join(out, 'anh-bia-lenh-ve', kind);
          await fsp.mkdir(dir, { recursive: true });
          await fsp.writeFile(path.join(dir, 'prompts.txt'), prompts[kind], 'utf8');
          await run(python, ['still.py', dir, kind], { ...opt(), env: kind === '9x16' ? { ...env, VERTICAL: '1' } : env });
        }
      }
      if (await exists(path.join(pack.dir, 'CREDITS.txt'))) await fsp.copyFile(path.join(pack.dir, 'CREDITS.txt'), path.join(out, 'CREDITS.txt'));
      const mins = Math.round((Date.now() - started) / 60000);
      set({ phase: 'done', progress: `Xong sau khoảng ${mins} phút: ${[result.long && 'video dài', result.shorts.length && `${result.shorts.length} Shorts`].filter(Boolean).join(' và ')}, kèm chữ đăng YouTube.`, done: state.total, last: result });
      return result;
    }
  }

  function ffmpeg(env, args, signal) {
    return new Promise((resolve, reject) => {
      const p = spawnImpl('ffmpeg', args, { env, windowsHide: true, shell: false, stdio: ['ignore', 'ignore', 'pipe'] });
      let err = ''; p.stderr.on('data', b => { err = (err + b).slice(-3000); });
      const kill = () => { try { p.kill(); } catch { /* đã thoát */ } };
      signal.addEventListener('abort', kill, { once: true });
      p.once('error', e => reject(Error('Không mở được ffmpeg: ' + e.message)));
      p.once('close', code => { signal.removeEventListener('abort', kill); if (signal.aborted) return reject(stopped()); code === 0 ? resolve() : reject(Error('ffmpeg lỗi khi ghép Short: ' + err.trim().split('\n').slice(-2).join(' '))); });
    });
  }

  const cancel = () => { if (controller) set({ progress: 'Đang dừng…' }); controller?.abort(); };
  return { make, makeMuse, cancel, status, packs: () => listPacks(findPackRoot({ resourcesPath })), get busy() { return state.busy; } };
}

module.exports = { createTipsService, listPacks, findPython, findPackRoot, defaultWorkers, isOutOfMemory, farmDone, makeEta, freshChunks, FOLDER };
