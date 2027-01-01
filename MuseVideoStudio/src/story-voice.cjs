// Giọng đọc miễn phí cho tab «Kể chuyện». Không dùng key, không dịch vụ trả phí.
//   windows : giọng có sẵn trong Windows (SAPI), chạy offline
//   edge    : giọng Microsoft Edge (miễn phí, cần mạng), qua Python riêng của app
//   clone   : nhân bản giọng bằng VieNeu (miễn phí, chạy trên máy), qua Python riêng của app
//   chatterbox: Chatterbox của Resemble AI (MIT, chạy trên máy, tiếng Anh, giọng truyền cảm), cài riêng vì nặng (~3 GB mỗi mô hình)
const fs = require('node:fs/promises');
const fsSync = require('node:fs');
const path = require('node:path');
const { spawn } = require('node:child_process');
const { randomUUID, createHash } = require('node:crypto');
const os = require('node:os');
const { command } = require('./merge.cjs');
const { parseSayVoices } = require('./mac-support.cjs');

const ENGINES = ['none', 'windows', 'edge', 'clone', 'preset', 'chatterbox'];
// Giọng gốc đi kèm mô hình Chatterbox (mỗi mô hình có một giọng có sẵn, file conds.pt của Resemble AI). Giọng khác: từ file ghi âm mẫu của người dùng.
const CHATTERBOX_MODELS = {
  original: { name: 'Chatterbox (bản đầy đủ)', desc: 'chỉnh được độ cảm xúc', gb: 3.2 },
  turbo: { name: 'Chatterbox Turbo', desc: 'nhanh hơn, đọc được [laugh] [sigh]', gb: 3.0 }
};
const CHATTERBOX_VOICES = Object.entries(CHATTERBOX_MODELS).map(([model, m]) => ({ id: model + ':builtin', model, name: m.name + ' – giọng gốc', desc: m.desc }));
const EXAGGERATION = { min: 0.25, max: 2, def: 0.5 };
// Chatterbox đọc từng câu một; card đồ họa còn đủ chỗ thì mở thêm một tiến trình nữa để đọc 2 câu cùng lúc.
const CB_SHARE_MIN = 12;            // còn ít câu hơn thế thì nạp thêm mô hình không bõ công
const CB_SPARE = 3 * 1024 ** 3;     // chỗ trống trên card phải dư ngần này so với phần một mô hình đang chiếm
const CB_RAM = 6 * 1024 ** 3;       // RAM máy còn trống tối thiểu để nạp thêm
const normExaggeration = v => { const n = Number(v); return Number.isFinite(n) ? Math.round(Math.min(EXAGGERATION.max, Math.max(EXAGGERATION.min, n)) * 100) / 100 : EXAGGERATION.def; };
// Mã giọng Chatterbox: "<model>:builtin", "<model>:clone:<key>" (giọng từ file mẫu đã thêm ở mục clone)
// hoặc "<model>:cat:<key>" (giọng trong danh mục đi kèm app: assets/voices/catalog, giọng tổng hợp Kokoro Apache 2.0).
function parseChatterbox(id) {
  const m = /^(original|turbo):(builtin|clone:(.+)|cat:([a-z0-9-]+))$/.exec(String(id || ''));
  return m ? { model: m[1], clone: m[3] || '', cat: m[4] || '' } : null;
}
// Thư mục danh mục giọng: bản cài đặt để ở resources/life-assets/voices/catalog, khi chạy mã nguồn thì assets/voices/catalog.
function defaultCatalogDir() {
  const packed = process.resourcesPath && path.join(process.resourcesPath, 'life-assets', 'voices', 'catalog');
  try { if (packed && fsSync.existsSync(path.join(packed, 'catalog.json'))) return packed; } catch { /* không có */ }
  return path.join(__dirname, '..', 'assets', 'voices', 'catalog');
}
const { LANGS, MULTI_LABEL, STATIC, VIENEU_PRESETS } = require('./voice-data.cjs');

// Giọng Microsoft Edge miễn phí (edge-tts), hơn 70 ngôn ngữ (lấy từ AnimStudio). Có danh sách THẬT tải từ Microsoft (ms-voices.json) thì dùng; chưa có thì dùng bản dự phòng bên dưới.
// Mỗi giọng: { id, lang (mã để so với ngôn ngữ kịch bản; '*' = đa ngôn ngữ), language (tên nhóm), name, locale, gender }.
const LANG_NAME = new Map(LANGS);
const LANG_INDEX = new Map(LANGS.map(([code], i) => [code, i]));
const matchCode = code => (code === 'tw' || code === 'hk' ? 'zh' : code);
const VI_NAMES = { 'vi-VN-HoaiMyNeural': 'Hoài My', 'vi-VN-NamMinhNeural': 'Nam Minh' };
function localeCode(locale, id) {
  if (/Multilingual/.test(id)) return '*';
  if (locale === 'zh-TW') return 'tw';
  if (locale === 'zh-HK') return 'hk';
  const c = String(locale || '').split('-')[0].toLowerCase();
  if (c === 'zh' || c === 'wuu' || c === 'yue') return 'zh';
  return LANG_NAME.has(c) ? c : '';
}
function edgeEntry(id, gender, code, locale) {
  const parts = String(id).split('-');
  const loc = locale || parts.slice(0, 2).join('-');
  const base = VI_NAMES[id] || parts.slice(2).join('-').replace(/Neural$/, '').replace(/Multilingual$/, '') || id;
  return {
    id, lang: code === '*' ? '*' : matchCode(code), language: code === '*' ? MULTI_LABEL : (LANG_NAME.get(code) || loc),
    name: `${base} (${gender === 'f' ? 'nữ' : 'nam'})${code === 'vi' ? '' : ' · ' + loc}`, locale: loc, gender
  };
}
const orderOf = code => (code === '*' ? 1e6 : LANG_INDEX.has(code) ? LANG_INDEX.get(code) : 1e5);
function sortVoices(list) { return list.sort((a, b) => a.order - b.order || a.locale.localeCompare(b.locale) || a.id.localeCompare(b.id)).map(({ order, ...rest }) => rest); }
// Bản dự phòng (chưa tải được danh sách thật từ Microsoft).
const EDGE_VOICES = STATIC.map(([id, g, code]) => edgeEntry(id, g, code));
// rows: kết quả edge_tts.list_voices() ({ShortName, Gender, Locale, Status}); trả [] nếu danh sách quá ngắn / sai (không tin).
function buildEdgeVoices(rows) {
  const seen = new Set(), list = [];
  for (const r of Array.isArray(rows) ? rows : []) {
    const id = String(r?.ShortName || '').trim(), g = /^f/i.test(r?.Gender || '') ? 'f' : /^m/i.test(r?.Gender || '') ? 'm' : '';
    if (!id || !g || id.split('-').length < 3 || seen.has(id)) continue;
    if (r.Status && !/^(ga|general availability)$/i.test(String(r.Status))) continue;
    seen.add(id);
    const locale = String(r.Locale || id.split('-').slice(0, 2).join('-'));
    const code = localeCode(locale, id);
    list.push({ ...edgeEntry(id, g, code, locale), order: orderOf(code) });
  }
  return list.length >= 20 ? sortVoices(list) : [];
}
const CATALOG_TTL = 3 * 86400000;
// Giọng Việt có sẵn của VieNeu (25 giọng, chạy offline, không cần file mẫu).
const PRESETS = VIENEU_PRESETS.map(([name, desc, gender, region]) => ({ name, desc, gender, region }));
const TEMPOS = [0.9, 1, 1.15, 1.3];   // mức gợi ý cũ (giữ để tương thích); giờ chỉnh mịn trong TEMPO_MIN…TEMPO_MAX
const TEMPO_MIN = 0.5, TEMPO_MAX = 2, VOLUME_MAX = 2;
const round2 = n => Math.round(n * 100) / 100;
// Tốc độ đọc: 0.5×–2× (atempo chỉ nhận 0.5–2 trong một bước). Giá trị lạ → 1.
const normTempo = v => { const n = Number(v); return Number.isFinite(n) && n > 0 ? round2(Math.min(TEMPO_MAX, Math.max(TEMPO_MIN, n))) : 1; };
// Âm lượng giọng đọc: 0 (câm) – 2 (200%), 1 = giữ nguyên. Giá trị lạ → 1.
const normVolume = v => { const n = v === '' || v === null || v === undefined ? NaN : Number(v); return Number.isFinite(n) ? round2(Math.min(VOLUME_MAX, Math.max(0, n))) : 1; };
const CLONE_SECONDS = { min: 3, max: 15 };
const PY_MIN = [3, 10], PY_MAX = [3, 13];

const SAPI_SCRIPT = `param([string]$Job)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$j = Get-Content -Raw -Encoding UTF8 -LiteralPath $Job | ConvertFrom-Json
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
if ($j.voice) { $s.SelectVoice([string]$j.voice) }
foreach ($it in $j.items) {
  $s.SetOutputToWaveFile([string]$it.out)
  $s.Speak([string]$it.text)
  $s.SetOutputToNull()
  Write-Output ('{"done":"' + $it.id + '"}')
}
Write-Output '{"ok":true}'
`;
const SAPI_LIST = `Add-Type -AssemblyName System.Speech
(New-Object System.Speech.Synthesis.SpeechSynthesizer).GetInstalledVoices() | Where-Object { $_.Enabled } | ForEach-Object { $_.VoiceInfo.Name + '|' + $_.VoiceInfo.Culture.Name + '|' + $_.VoiceInfo.Gender }
`;

const MISSING_PYTHON_MAC = 'Chưa thấy Python 3.10–3.13 trên máy. Cài Python 3.12 (python.org/downloads, bản macOS) hoặc mở Terminal gõ «brew install python@3.12», rồi bấm Cài giọng miễn phí lại. Giọng có sẵn của máy vẫn dùng được không cần Python.';
const MISSING_PYTHON = 'Chưa thấy Python 3.10–3.13 trên máy. Cài Python 3.12 (python.org/downloads), nhớ tick «Add python.exe to PATH», rồi bấm Cài giọng miễn phí lại. Giọng Windows có sẵn vẫn dùng được không cần Python.';

function tail(text, n = 600) { return String(text || '').trim().slice(-n); }

// Chạy một lệnh, đọc từng dòng đầu ra. Dừng được bằng AbortSignal.
function exec(file, args, { timeout = 600000, onLine = () => {}, signal, env, cwd } = {}) {
  return new Promise((resolve, reject) => {
    let child;
    try { child = spawn(file, args, { windowsHide: true, shell: false, env: { ...process.env, ...env }, cwd }); }
    catch (error) { reject(error); return; }
    let out = '', err = '', pending = '', timedOut = false, aborted = false;
    const timer = setTimeout(() => { timedOut = true; child.kill(); }, timeout);
    const abort = () => { aborted = true; child.kill(); };
    if (signal) { if (signal.aborted) abort(); else signal.addEventListener('abort', abort, { once: true }); }
    const feed = chunk => {
      pending += chunk;
      let at;
      while ((at = pending.indexOf('\n')) >= 0) { const line = pending.slice(0, at).replace(/\r$/, ''); pending = pending.slice(at + 1); if (line.trim()) onLine(line); }
    };
    child.stdout.setEncoding('utf8'); child.stderr.setEncoding('utf8');
    child.stdout.on('data', d => { out = (out + d).slice(-200000); feed(d); });
    child.stderr.on('data', d => { err = (err + d).slice(-20000); });
    child.once('error', error => { clearTimeout(timer); signal?.removeEventListener('abort', abort); reject(error); });
    child.once('close', code => {
      clearTimeout(timer); signal?.removeEventListener('abort', abort);
      if (pending.trim()) onLine(pending.trim());
      if (aborted) reject(Object.assign(Error('Đã dừng.'), { name: 'AbortError' }));
      else if (timedOut) reject(Error('Quá thời gian chờ.'));
      else resolve({ code, out, err });
    });
  });
}

function parseVersion(text) {
  const m = /Python\s+(\d+)\.(\d+)\.?(\d*)/i.exec(text || '');
  return m ? [Number(m[1]), Number(m[2])] : null;
}
const inRange = v => v && (v[0] > PY_MIN[0] || (v[0] === PY_MIN[0] && v[1] >= PY_MIN[1])) && (v[0] < PY_MAX[0] || (v[0] === PY_MAX[0] && v[1] <= PY_MAX[1]));

function slug(name) {
  return String(name || '').normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/Đ/g, 'D').replace(/đ/g, 'd').replace(/[^\w-]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 40) || 'giong';
}

function createVoiceService({ dataDir, getFfmpeg = () => 'ffmpeg', platform = process.platform, notify = () => {}, runner = exec, helperSource = path.join(__dirname, 'voice_helper.py'), catalogDir = defaultCatalogDir(), freeRam = os.freemem }) {
  let cbCatalog = [];
  const envDir = path.join(dataDir, 'voice-env');
  const voicesDir = path.join(dataDir, 'voices');
  const helperFile = path.join(dataDir, 'voice_helper.py');
  const readyFile = path.join(dataDir, 'voice-ready.json');
  const catalogFile = path.join(dataDir, 'ms-voices.json');
  const cacheDir = path.join(dataDir, 'voice-cache');
  const win = platform === 'win32', mac = platform === 'darwin';
  const venvPython = win ? path.join(envDir, 'Scripts', 'python.exe') : path.join(envDir, 'bin', 'python');
  const state = { setupBusy: false, setupMessage: '', setupError: '', ready: { edge: false, clone: false, chatterbox: false }, cbSpeed: 0, gpu: '', clones: [], windowsVoices: [], loadedModel: false, catalog: null, catalogBusy: false, catalogError: '' };
  let edgeCache = { source: null, list: EDGE_VOICES };
  let setupController = null;

  const ffprobe = () => {
    const f = getFfmpeg();
    return path.dirname(f) === '.' ? (win ? 'ffprobe.exe' : 'ffprobe') : path.join(path.dirname(f), win ? 'ffprobe.exe' : 'ffprobe');
  };
  async function durationOf(file) {
    const info = JSON.parse(await command(ffprobe(), ['-v', 'error', '-show_format', '-of', 'json', file], 60000));
    const d = Number(info.format?.duration);
    if (!(d > 0)) throw Error('File giọng đọc rỗng.');
    return d;
  }

  async function load() {
    try { const saved = JSON.parse(await fs.readFile(readyFile, 'utf8')); state.ready = { edge: false, clone: false, chatterbox: false, ...(saved.engines || {}) }; state.cbSpeed = Number(saved.cbSpeed) || 0; state.gpu = String(saved.gpu || ''); } catch { state.ready = { edge: false, clone: false, chatterbox: false }; }
    try { state.clones = JSON.parse(await fs.readFile(path.join(voicesDir, 'index.json'), 'utf8')).filter(v => v && v.key && v.name); } catch { state.clones = []; }
    try { const saved = JSON.parse(await fs.readFile(catalogFile, 'utf8')); state.catalog = buildEdgeVoices(saved.rows).length ? { rows: saved.rows, at: Number(saved.at) || 0 } : null; } catch { state.catalog = null; }
    try {
      const rows = JSON.parse(await fs.readFile(path.join(catalogDir, 'catalog.json'), 'utf8'));
      cbCatalog = (Array.isArray(rows) ? rows : []).filter(r => r && /^[a-z0-9-]+$/.test(String(r.key || '')) && r.name)
        .map(r => ({ key: String(r.key), name: String(r.name).slice(0, 40), desc: String(r.desc || '').slice(0, 80), file: path.join(catalogDir, String(r.key) + '.wav') }))
        .filter(r => fsSync.existsSync(r.file));
    } catch { cbCatalog = []; }
    return status();
  }
  // Danh sách giọng Microsoft đang dùng: bản THẬT tải từ Microsoft nếu có, không thì bản dự phòng.
  function edgeList() {
    const source = state.catalog?.rows || null;
    if (edgeCache.source !== source) edgeCache = { source, list: source ? buildEdgeVoices(source) : EDGE_VOICES };
    return edgeCache.list;
  }
  function status() {
    return {
      setupBusy: state.setupBusy, setupMessage: state.setupMessage, setupError: state.setupError,
      ready: { ...state.ready }, platform, edgeVoices: edgeList(), presets: PRESETS,
      catalog: { live: Boolean(state.catalog), count: edgeList().length, at: state.catalog?.at || 0, busy: state.catalogBusy, error: state.catalogError },
      windowsVoices: state.windowsVoices, clones: state.clones.map(({ key, name }) => ({ key, name })),
      chatterbox: { voices: chatterboxVoices(), models: CHATTERBOX_MODELS, speed: state.cbSpeed, gpu: state.gpu, exaggeration: EXAGGERATION }
    };
  }
  const say = message => { state.setupMessage = message; notify(); };
  // Danh sách giọng Chatterbox: giọng gốc của từng mô hình + giọng từ file mẫu của người dùng (đọc bằng mô hình đầy đủ và Turbo).
  function chatterboxVoices() {
    const own = state.clones.flatMap(c => Object.entries(CHATTERBOX_MODELS).map(([model, m]) => ({ id: `${model}:clone:${c.key}`, model, name: `${c.name} – ${m.name}`, desc: 'giọng clone từ file mẫu của bạn', own: true, cloneKey: c.key })));
    const cat = cbCatalog.flatMap(c => Object.entries(CHATTERBOX_MODELS).map(([model, m]) => ({ id: `${model}:cat:${c.key}`, model, name: `${c.name} – ${m.name}`, desc: c.desc, catalog: true })));
    return [...CHATTERBOX_VOICES, ...cat, ...own];
  }
  async function saveReady(extra = {}) {
    let old = {}; try { old = JSON.parse(await fs.readFile(readyFile, 'utf8')); } catch { /* chưa có */ }
    await fs.writeFile(readyFile, JSON.stringify({ ...old, ...extra, engines: { ...(old.engines || {}), ...state.ready }, cbSpeed: state.cbSpeed, gpu: state.gpu, at: new Date().toISOString() }));
  }
  // Bản helper trong thư mục dữ liệu được ghi khi cài giọng; bản app mới có thể thêm kiểu giọng nên chép lại mỗi lần dùng.
  async function ensureHelper() {
    await fs.mkdir(dataDir, { recursive: true });
    await fs.writeFile(helperFile, await fs.readFile(helperSource, 'utf8'), 'utf8');
  }
  // Tải danh sách giọng THẬT từ Microsoft (edge_tts.list_voices): nhiều ngôn ngữ và giọng vùng hơn bản dự phòng. Lưu ms-voices.json, làm mới sau 3 ngày.
  async function refreshCatalog({ force = false } = {}) {
    if (!state.ready.edge) { if (force) throw Error('Chưa cài giọng Microsoft. Bấm «Cài giọng miễn phí» trước.'); return status(); }
    if (state.catalogBusy) return status();
    if (!force && state.catalog && Date.now() - state.catalog.at < CATALOG_TTL) return status();
    state.catalogBusy = true; state.catalogError = ''; notify();
    const out = path.join(dataDir, 'ms-voices.tmp.json'), jobFile = path.join(dataDir, 'ms-voices-job.json');
    try {
      await ensureHelper();
      await fs.writeFile(jobFile, JSON.stringify({ engine: 'list', out }), 'utf8');
      const r = await runner(venvPython, [helperFile, jobFile], { timeout: 120000, env: { PYTHONIOENCODING: 'utf-8', PYTHONUTF8: '1' } });
      let failure = ''; for (const line of String(r.out || '').split(/\r?\n/)) { try { const m = JSON.parse(line); if (m.error) failure = m.error; } catch { /* dòng khác */ } }
      if (failure) throw Error(failure);
      if (r.code !== 0) throw Error(tail(r.err || r.out, 200) || 'mã lỗi ' + r.code);
      const rows = JSON.parse(await fs.readFile(out, 'utf8'));
      if (!buildEdgeVoices(rows).length) throw Error('danh sách tải về rỗng hoặc sai');
      state.catalog = { rows, at: Date.now() };
      await fs.writeFile(catalogFile, JSON.stringify({ at: state.catalog.at, rows }), 'utf8');
    } catch (error) {
      state.catalogError = 'Chưa tải được danh sách giọng Microsoft (' + String(error.message || error).slice(0, 160) + '). Đang dùng danh sách có sẵn.';
      if (force) throw Error(state.catalogError);
    } finally {
      await fs.rm(out, { force: true }).catch(() => {}); await fs.rm(jobFile, { force: true }).catch(() => {});
      state.catalogBusy = false; notify();
    }
    return status();
  }

  async function findPython() {
    const names = win ? [['py', '-3.12'], ['py', '-3.11'], ['py', '-3.10'], ['py', '-3.13'], ['python'], ['python3']] : [['python3.12'], ['python3.11'], ['python3.10'], ['python3.13'], ['python3'], ['python'],
      ...(mac ? ['3.12', '3.11', '3.13', '3.10'].flatMap(v => [['/opt/homebrew/bin/python' + v], ['/usr/local/bin/python' + v], ['/Library/Frameworks/Python.framework/Versions/' + v + '/bin/python3']]) : [])];
    for (const [file, ...extra] of names) {
      try {
        const r = await runner(file, [...extra, '--version'], { timeout: 15000 });
        const v = parseVersion(r.out + ' ' + r.err);
        if (r.code === 0 && inRange(v)) return { file, args: extra, version: v.join('.') };
      } catch { /* thử tên khác */ }
    }
    return null;
  }

  // Tạo môi trường Python riêng và cài thư viện giọng miễn phí. Chạy một lần.
  async function setup() {
    if (state.setupBusy) throw Error('Đang cài giọng, chờ xong đã.');
    state.setupBusy = true; state.setupError = ''; setupController = new AbortController();
    const { signal } = setupController;
    const log = [];
    const onLine = line => { log.push(line); if (/Collecting|Downloading|Installing|Successfully|Building/i.test(line)) say(line.slice(0, 140)); };
    try {
      say('Đang tìm Python…');
      const py = await findPython();
      if (!py) throw Error(mac ? MISSING_PYTHON_MAC : MISSING_PYTHON);
      await fs.mkdir(dataDir, { recursive: true });
      await fs.writeFile(helperFile, await fs.readFile(helperSource, 'utf8'), 'utf8');
      const engines = { edge: false, clone: false };
      try { await fs.access(venvPython); } catch {
        say(`Tạo môi trường giọng (Python ${py.version})…`);
        const r = await runner(py.file, [...py.args, '-m', 'venv', envDir], { timeout: 300000, signal, onLine });
        if (r.code !== 0) throw Error('Không tạo được môi trường Python: ' + tail(r.err || r.out));
      }
      const pip = (packages, timeout) => runner(venvPython, ['-m', 'pip', 'install', '--disable-pip-version-check', '--no-input', '--upgrade', ...packages], { timeout, signal, onLine });
      say('Cài giọng Microsoft (edge-tts)…');
      let r = await pip(['edge-tts'], 600000);
      engines.edge = r.code === 0;
      const problems = [];
      if (!engines.edge) problems.push('edge-tts: ' + tail(r.err || r.out, 300));
      say('Cài giọng clone VieNeu (có thể vài phút)…');
      r = await pip(['vieneu'], 1800000);
      engines.clone = r.code === 0;
      if (!engines.clone) problems.push('vieneu: ' + tail(r.err || r.out, 400));
      if (engines.edge) { const t = await runner(venvPython, ['-c', 'import edge_tts'], { timeout: 60000, signal }); engines.edge = t.code === 0; if (!engines.edge) problems.push('import edge_tts: ' + tail(t.err, 300)); }
      if (engines.clone) { const t = await runner(venvPython, ['-c', 'import vieneu'], { timeout: 180000, signal }); engines.clone = t.code === 0; if (!engines.clone) problems.push('import vieneu: ' + tail(t.err, 400)); }
      state.ready = { ...state.ready, ...engines };
      await saveReady({ python: py.version });
      if (!engines.edge && !engines.clone) throw Error('Cài giọng chưa được. ' + problems.join(' | '));
      say(engines.clone ? 'Đã cài xong giọng miễn phí. Lần nghe/clone đầu sẽ tải mô hình nên lâu hơn.' : 'Đã cài giọng Microsoft; giọng clone chưa cài được (' + problems.join(' | ') + ').');
    } catch (error) {
      state.setupError = error.name === 'AbortError' ? 'Đã dừng cài giọng.' : error.message;
      state.setupMessage = '';
      throw error;
    } finally {
      state.setupBusy = false; setupController = null; notify();
    }
    return status();
  }
  function cancelSetup() { setupController?.abort(); }

  // Cài Chatterbox (nặng: thư viện PyTorch ~1–2,5 GB, mỗi mô hình ~3 GB tải ở lần đọc đầu). Có card NVIDIA thì cài PyTorch bản GPU (nhanh hơn rất nhiều).
  async function setupChatterbox() {
    if (state.setupBusy) throw Error('Đang cài giọng, chờ xong đã.');
    state.setupBusy = true; state.setupError = ''; setupController = new AbortController();
    const { signal } = setupController;
    const onLine = line => { if (/Collecting|Downloading|Installing|Successfully|Building/i.test(line)) say('Chatterbox: ' + line.slice(0, 130)); };
    try {
      say('Đang tìm Python…');
      const py = await findPython();
      if (!py) throw Error(mac ? MISSING_PYTHON_MAC : MISSING_PYTHON);
      await fs.mkdir(dataDir, { recursive: true });
      await ensureHelper();
      try { await fs.access(venvPython); } catch {
        say(`Tạo môi trường giọng (Python ${py.version})…`);
        const r = await runner(py.file, [...py.args, '-m', 'venv', envDir], { timeout: 300000, signal, onLine });
        if (r.code !== 0) throw Error('Không tạo được môi trường Python: ' + tail(r.err || r.out));
      }
      const pip = (args, timeout) => runner(venvPython, ['-m', 'pip', 'install', '--disable-pip-version-check', '--no-input', ...args], { timeout, signal, onLine });
      state.gpu = '';
      if (!mac) {
        const smi = await runner('nvidia-smi', ['--query-gpu=name', '--format=csv,noheader'], { timeout: 20000 }).catch(() => ({ code: 1, out: '' }));
        if (smi.code === 0 && String(smi.out).trim()) state.gpu = String(smi.out).trim().split(/\r?\n/)[0].slice(0, 60);
      }
      if (state.gpu) {
        say(`Có card ${state.gpu}: cài PyTorch bản GPU (~2,5 GB, có thể lâu)…`);
        const r = await pip(['torch==2.6.0', 'torchaudio==2.6.0', '--index-url', 'https://download.pytorch.org/whl/cu124'], 3600000);
        if (r.code !== 0) { state.gpu = ''; say('Không cài được PyTorch GPU, dùng bản CPU…'); }
      }
      say('Cài Chatterbox (PyTorch và thư viện đi kèm, có thể 10–30 phút)…');
      const r = await pip(['chatterbox-tts'], 3600000);
      if (r.code !== 0) throw Error('Cài Chatterbox chưa được: ' + tail(r.err || r.out, 400));
      const t = await runner(venvPython, ['-c', 'import chatterbox, soundfile'], { timeout: 300000, signal });
      if (t.code !== 0) throw Error('Cài xong nhưng chưa nạp được Chatterbox: ' + tail(t.err, 400));
      state.ready = { ...state.ready, chatterbox: true };
      await saveReady();
      say(`Đã cài Chatterbox${state.gpu ? ' (chạy bằng card ' + state.gpu + ')' : ' (chạy bằng CPU, chậm)'}. Lần nghe thử đầu của mỗi mô hình sẽ tải ~3 GB nên lâu.`);
    } catch (error) {
      state.setupError = error.name === 'AbortError' ? 'Đã dừng cài Chatterbox.' : error.message;
      state.setupMessage = '';
      throw error;
    } finally {
      state.setupBusy = false; setupController = null; notify();
    }
    return status();
  }

  async function listWindowsVoices() {
    if (mac) {   // giọng có sẵn của macOS: `say -v ?`
      const r = await runner('say', ['-v', '?'], { timeout: 30000 }).catch(() => ({ code: 1, out: '' }));
      state.windowsVoices = r.code === 0 ? parseSayVoices(r.out) : [];
      notify();
      return state.windowsVoices;
    }
    if (!win) { state.windowsVoices = []; return []; }
    const file = path.join(dataDir, 'sapi-list.ps1');
    await fs.mkdir(dataDir, { recursive: true });
    await fs.writeFile(file, SAPI_LIST, 'utf8');
    const r = await runner('powershell.exe', ['-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', file], { timeout: 30000 });
    state.windowsVoices = r.out.split(/\r?\n/).map(l => l.trim()).filter(Boolean).map(l => { const [name, culture, gender] = l.split('|'); return { name, culture: culture || '', gender: gender || '' }; });
    notify();
    return state.windowsVoices;
  }

  async function addClone({ name, source, consent }) {
    if (consent !== true) throw Error('Tick xác nhận đây là giọng của bạn hoặc của người đã đồng ý cho bạn nhân bản.');
    const label = String(name || '').trim().slice(0, 40);
    if (!label) throw Error('Đặt tên cho giọng clone.');
    if (typeof source !== 'string' || !source) throw Error('Chọn file ghi âm mẫu.');
    await fs.access(source);
    await fs.mkdir(voicesDir, { recursive: true });
    let key = slug(label);
    for (let n = 2; state.clones.some(v => v.key === key); n++) key = slug(label) + '-' + n;
    const file = path.join(voicesDir, key + '.wav');
    const ff = getFfmpeg();
    await command(ff, ['-hide_banner', '-loglevel', 'error', '-nostdin', '-y', '-i', source, '-vn', '-t', String(CLONE_SECONDS.max), '-ac', '1', '-ar', '24000', '-c:a', 'pcm_s16le', file], 120000);
    try {
      const seconds = await durationOf(file);
      if (seconds < CLONE_SECONDS.min) throw Error(`Mẫu quá ngắn (${seconds.toFixed(1)} giây). Cần ít nhất ${CLONE_SECONDS.min} giây tiếng nói rõ, tốt nhất 6–15 giây, một người nói, không nhạc nền.`);
      const probe = await runner(ff, ['-hide_banner', '-nostdin', '-i', file, '-af', 'volumedetect', '-f', 'null', '-'], { timeout: 60000 });
      const peak = /max_volume:\s*(-?[\d.]+|-inf) dB/.exec(probe.err);
      if (!peak || peak[1] === '-inf' || Number(peak[1]) < -45) throw Error('Mẫu gần như im lặng. Chọn đoạn ghi âm có tiếng nói rõ.');
    } catch (error) { await fs.rm(file, { force: true }); throw error; }
    state.clones.push({ key, name: label, file, createdAt: new Date().toISOString() });
    await fs.writeFile(path.join(voicesDir, 'index.json'), JSON.stringify(state.clones, null, 2));
    notify();
    return { key, name: label };
  }
  async function removeClone(key) {
    const found = state.clones.find(v => v.key === key);
    if (!found) throw Error('Không thấy giọng này.');
    await fs.rm(found.file, { force: true });
    state.clones = state.clones.filter(v => v.key !== key);
    await fs.writeFile(path.join(voicesDir, 'index.json'), JSON.stringify(state.clones, null, 2));
    notify();
  }

  // Chỉnh tốc độ (atempo, không đổi cao độ) và âm lượng của lời đọc ngay khi làm giọng: các bước sau (đo độ dài cảnh, phụ đề,
  // chỉnh tiếng động gốc theo độ to của giọng) đều dùng đúng file đã chỉnh. Âm lượng > 100% có chặn đỉnh để không vỡ tiếng.
  async function finish(file, tempo, volume) {
    const filters = [];
    if (Math.abs(tempo - 1) >= 0.005) filters.push(`atempo=${tempo}`);
    if (Math.abs(volume - 1) >= 0.005) { filters.push(`volume=${volume}`); if (volume > 1) filters.push('alimiter=limit=0.95'); }
    if (!filters.length) return file;
    const out = file.replace(/\.[^.]+$/, '') + '-t.wav';
    await command(getFfmpeg(), ['-hide_banner', '-loglevel', 'error', '-nostdin', '-y', '-i', file, '-filter:a', filters.join(','), '-ar', '48000', out], 120000);
    return out;
  }

  // Giữ tối đa 14 ngày và 600 file giọng đã đọc.
  async function pruneCache() {
    try {
      const rows = [];
      for (const name of await fs.readdir(cacheDir)) { const st = await fs.stat(path.join(cacheDir, name)).catch(() => null); if (st?.isFile()) rows.push({ name, time: st.mtimeMs }); }
      rows.sort((a, b) => b.time - a.time);
      const cutoff = Date.now() - 14 * 86400000;
      for (const [i, row] of rows.entries()) if (i >= 600 || row.time < cutoff) await fs.rm(path.join(cacheDir, row.name), { force: true });
    } catch { /* thư mục chưa có */ }
  }

  // items: [{id, text}] → [{id, file, seconds}]
  async function synth({ engine, voice, items, tempo = 1, volume = 1, exaggeration, dir, signal, onProgress = () => {} }) {
    if (!ENGINES.includes(engine) || engine === 'none') throw Error('Chưa chọn giọng đọc.');
    if (!Array.isArray(items) || !items.length) return [];
    tempo = normTempo(tempo); volume = normVolume(volume);
    await fs.mkdir(dir, { recursive: true });
    const extension = engine === 'edge' ? '.mp3' : '.wav';
    const jobs = items.map(item => ({ id: String(item.id), label: item.label == null ? '' : String(item.label).slice(0, 20), text: String(item.text || '').trim(), out: path.join(dir, `${String(item.id).replace(/[^\w-]/g, '')}-${randomUUID().slice(0, 6)}${extension}`) })).filter(j => j.text);
    if (!jobs.length) return [];
    // Giọng đã đọc xong được lưu lại (theo giọng + lời đọc): xuất lại sau khi lỗi chỉ đọc lại cảnh lỗi, không đọc lại cả truyện.
    const cacheable = engine === 'edge' || engine === 'preset' || (engine === 'chatterbox' && !String(voice).includes(':clone:'));
    const ex = normExaggeration(exaggeration);
    const cached = new Set();
    if (cacheable) {
      await fs.mkdir(cacheDir, { recursive: true }).catch(() => {});
      await pruneCache();
      for (const job of jobs) {
        job.cache = path.join(cacheDir, createHash('sha1').update([engine, voice, job.text, ...(engine === 'chatterbox' ? [ex] : [])].join('\u0001')).digest('hex').slice(0, 32) + extension);
        try { if ((await fs.stat(job.cache)).size > 0) { await fs.copyFile(job.cache, job.out); cached.add(job.id); } } catch { /* chưa có thì đọc mới */ }
      }
      if (cached.size) onProgress(`Dùng lại giọng đã đọc ${cached.size}/${jobs.length} cảnh`);
    }
    const todo = jobs.filter(j => !cached.has(j.id));
    const jobFile = path.join(dir, `job-${randomUUID().slice(0, 6)}.json`);
    let run, ref = '', sayRun = false, writeJob = null;
    if (engine === 'windows' && mac) {
      sayRun = true;   // giọng có sẵn của macOS (lệnh say), đọc từng cảnh rồi đổi sang wav bằng FFmpeg
    } else if (engine === 'windows') {
      if (!win) throw Error('Giọng có sẵn của máy chỉ dùng được trên Windows hoặc macOS.');
      await fs.writeFile(jobFile, JSON.stringify({ voice: voice || '', items: jobs }), 'utf8');
      const script = path.join(dataDir, 'sapi-speak.ps1');
      await fs.writeFile(script, SAPI_SCRIPT, 'utf8');
      run = { file: 'powershell.exe', args: ['-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', script, '-Job', jobFile] };
    } else {
      if (engine === 'chatterbox' && !state.ready.chatterbox) throw Error('Chưa cài Chatterbox. Bấm «Cài Chatterbox» trước (nặng, khoảng 4–7 GB kể cả mô hình).');
      if (engine !== 'chatterbox' && !state.ready[engine === 'preset' ? 'clone' : engine]) throw Error(engine === 'clone' ? 'Chưa cài giọng clone. Bấm «Cài giọng miễn phí» trước.' : engine === 'preset' ? 'Chưa cài giọng VieNeu. Bấm «Cài giọng miễn phí» trước.' : 'Chưa cài giọng Microsoft. Bấm «Cài giọng miễn phí» trước.');
      await ensureHelper();
      let extra = {};
      if (engine === 'chatterbox') {
        const cb = parseChatterbox(voice);
        if (!cb) throw Error('Chọn một giọng Chatterbox trong danh sách.');
        if (cb.clone) {
          const found = state.clones.find(v => v.key === cb.clone);
          if (!found) throw Error('Không thấy file giọng mẫu này nữa. Thêm lại ở mục clone giọng.');
          ref = found.file;
        } else if (cb.cat) {
          const found = cbCatalog.find(v => v.key === cb.cat);
          if (!found) throw Error('Không thấy giọng này trong danh mục. Chọn giọng khác.');
          ref = found.file;
        }
        extra = { model: cb.model, exaggeration: ex };
      } else if (engine === 'preset') {
        if (!PRESETS.some(p => p.name === voice)) throw Error('Chọn một giọng Việt có sẵn trong danh sách.');
      } else if (engine === 'clone') {
        const found = state.clones.find(v => v.key === voice);
        if (!found) throw Error('Chưa chọn giọng clone. Thêm file giọng mẫu trước.');
        ref = found.file;
      } else if (!edgeList().some(v => v.id === voice)) throw Error('Chọn một giọng Microsoft trong danh sách.');
      writeJob = (list, claim) => fs.writeFile(jobFile, JSON.stringify({ engine, voice, ref, ...extra, ...(claim ? { claim: true } : {}), items: list }), 'utf8');
      await writeJob(todo, engine === 'chatterbox');
      run = { file: venvPython, args: [helperFile, jobFile] };
    }
    const done = new Set(cached), skipped = new Set();
    let failure = '';
    const saveCache = async () => {
      if (!cacheable) return;
      for (const job of todo) if (done.has(job.id)) await fs.copyFile(job.out, job.cache).catch(() => {});
    };
    const sayJobs = async list => {
      for (const job of list) {
        if (signal?.aborted) throw Object.assign(Error('Đã dừng.'), { name: 'AbortError' });
        if (!/[\p{L}\p{N}]/u.test(job.text)) { skipped.add(job.id); continue; }
        const txt = job.out + '.txt', aiff = job.out + '.aiff';
        await fs.writeFile(txt, job.text, 'utf8');
        const r = await runner('say', [...(voice ? ['-v', String(voice)] : []), '-o', aiff, '-f', txt], { timeout: 300000, signal }).catch(error => { if (error.name === 'AbortError') throw error; throw Error('Không chạy được giọng của máy: ' + error.message); });
        await fs.rm(txt, { force: true });
        if (r.code !== 0) throw Error('Giọng của máy không đọc được (' + r.code + '): ' + tail(r.err || r.out));
        await command(getFfmpeg(), ['-hide_banner', '-loglevel', 'error', '-nostdin', '-y', '-i', aiff, job.out], 120000);
        await fs.rm(aiff, { force: true });
        done.add(job.id); onProgress(`Đã đọc ${done.size}/${jobs.length} cảnh`);
      }
      return { code: 0, out: '', err: '' };
    };
    let second = null, shared = false;
    // extra = tiến trình phụ: lỗi của nó không làm hỏng lượt đọc, câu nào còn thiếu sẽ được đọc nốt.
    const listen = extra => line => {
      let msg; try { msg = JSON.parse(line); } catch { return; }
      if (msg.done !== undefined) { done.add(String(msg.done)); onProgress(`Đã đọc ${done.size}/${jobs.length} cảnh`); }
      else if (msg.skip !== undefined) { skipped.add(String(msg.skip)); onProgress(`Bỏ qua cảnh ${jobs.find(j => j.id === String(msg.skip))?.label || msg.skip}: lời đọc không có chữ để đọc`); }
      else if (extra) { if (msg.event === 'loaded') onProgress('Đã nạp thêm một mô hình: đọc 2 câu cùng lúc.'); }
      else if (msg.error) failure = msg.error;
      else if (msg.event === 'loading') { state.loadedModel = false; onProgress('Đang nạp mô hình giọng (lần đầu phải tải nên lâu, vài phút)…'); }
      else if (msg.event === 'loaded') {
        state.loadedModel = true; onProgress('Đã nạp mô hình giọng' + (msg.device ? ` (${msg.device === 'cuda' ? 'card đồ họa' : msg.device === 'cpu' ? 'CPU' : msg.device})` : '') + '.');
        const left = todo.filter(j => !done.has(j.id) && !skipped.has(j.id)).length;
        if (engine === 'chatterbox' && !second && msg.device === 'cuda' && left >= CB_SHARE_MIN && msg.used > 0 && msg.free >= msg.used + CB_SPARE && freeRam() >= CB_RAM) {
          shared = true;
          second = helper(listen(true)).catch(error => ({ code: 1, out: '', err: error.message }));
        }
      }
      else if (msg.event === 'speed' && msg.ratio > 0) { state.cbSpeed = Number(msg.ratio) / (shared ? 2 : 1); saveReady().catch(() => {}); }
    };
    const helper = onLine => runner(run.file, run.args, {
      timeout: Math.max(3600000, todo.length * 900000), signal,   // máy không card đồ hoạ đọc một cảnh dài có thể mất vài phút: đủ thời gian cho cả bài
      env: { PYTHONIOENCODING: 'utf-8', PYTHONUTF8: '1', HF_HUB_DISABLE_XET: '1', HF_HUB_DISABLE_PROGRESS_BARS: '1', HF_HUB_DISABLE_TELEMETRY: '1', TOKENIZERS_PARALLELISM: 'false' },
      onLine
    });
    const failed = error => { if (error.name === 'AbortError') throw error; throw Error('Không chạy được giọng đọc: ' + error.message); };
    const readAll = async () => {
      const first = await helper(listen(false)).catch(error => ({ error }));
      if (!second) return first.error ? failed(first.error) : first;
      await second;
      if (first.error?.name === 'AbortError' || signal?.aborted) throw Object.assign(Error('Đã dừng.'), { name: 'AbortError' });
      const missing = todo.filter(j => !done.has(j.id) && !skipped.has(j.id));
      failure = ''; shared = false;
      if (!missing.length) return { code: 0, out: '', err: '' };
      // một trong hai tiến trình hỏng giữa chừng (thường do hết bộ nhớ card): đọc nốt câu còn thiếu bằng một mô hình
      onProgress(`Đọc nốt ${missing.length} cảnh bằng một mô hình…`);
      await writeJob(missing, false);
      return helper(listen(false)).catch(failed);
    };
    let result = { code: 0, out: '', err: '' };
    if (todo.length) {
      try { result = sayRun ? await sayJobs(todo) : await readAll(); }
      finally {
        await saveCache();
        if (engine === 'chatterbox') for (const job of todo) await fs.rm(job.out + '.claim', { force: true });
      }
    }
    await fs.rm(jobFile, { force: true });
    if (failure) throw Error(failure);
    if (result.code !== 0) throw Error('Giọng đọc thất bại (' + result.code + '): ' + tail(result.err || result.out));
    const out = [];
    for (const job of jobs) {
      if (skipped.has(job.id)) continue;   // lời đọc chỉ có dấu / emoji / ghi chú trong ngoặc vuông: cảnh đó để im lặng
      if (!done.has(job.id)) throw Error(`Giọng đọc chưa tạo xong cảnh ${job.label || job.id}.`);
      const file = await finish(job.out, tempo, volume);
      out.push({ id: job.id, file, seconds: await durationOf(file) });
    }
    return out;
  }

  // Nghe thử: đọc một câu, trả về đường dẫn file để phát.
  async function preview({ engine, voice, text, tempo, volume, exaggeration, signal }) {
    const dir = path.join(dataDir, 'preview');
    await fs.rm(dir, { recursive: true, force: true }).catch(() => {});
    const clean = String(text || '').replace(/\s+/g, ' ').trim().slice(0, 200) || 'Xin chào, đây là giọng kể chuyện của bạn.';
    const [first] = await synth({ engine, voice, items: [{ id: 'nghe', text: clean }], tempo, volume, exaggeration, dir, signal });
    return first.file;
  }

  return { load, status, setup, setupChatterbox, cancelSetup, refreshCatalog, findPython, listWindowsVoices, addClone, removeClone, synth, preview, venvPython, helperFile };
}

module.exports = { createVoiceService, CHATTERBOX_MODELS, CHATTERBOX_VOICES, parseChatterbox, normExaggeration, EXAGGERATION, exec, parseVersion, inRange, slug, ENGINES, EDGE_VOICES, PRESETS, buildEdgeVoices, localeCode, TEMPOS, TEMPO_MIN, TEMPO_MAX, VOLUME_MAX, normTempo, normVolume, CLONE_SECONDS, MISSING_PYTHON, MISSING_PYTHON_MAC };
