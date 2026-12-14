// Bản thử: vẽ truyện chiến tranh bằng Unreal Engine thay cho Blender (chất lượng «Unreal (thử)»).
// Ba bước, cùng giao diện với createBlenderFrames (onFrame nhận từng ảnh JPG theo đúng thứ tự khung):
//   1. Blender (như mọi chế độ) dựng cảnh, nhân vật, chuyển động nhưng KHÔNG vẽ: life-unreal.py xuất mỗi cảnh ra env.fbx, <người>.fbx, shot.json.
//   2. UnrealEditor-Cmd -run=pythonscript chạy life-unreal-ue.py: nhập FBX, dựng level + Level Sequence, ghi hàng đợi Movie Render Queue.
//   3. UnrealEditor-Cmd -game vẽ hàng đợi đó (Lumen) ra JPG từng khung; Muse đọc ảnh theo thứ tự rồi xoá.
// Dự án Unreal đặt cố định ở một thư mục (mặc định C:\Users\Public\MuseUnreal) để bộ nhớ đệm shader giữ lại giữa các lần dựng:
// lần đầu Unreal dịch shader rất lâu, các lần sau nhanh hơn nhiều.
const fs = require('node:fs/promises');
const fsSync = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const {spawn} = require('node:child_process');
const {createInterface} = require('node:readline');
const {frameRanges, assetsDir} = require('./life-blender.cjs');

const MIN_MINOR = 0;   // nhận mọi bản Unreal 5 (5.0 trở lên: có Lumen, Nanite, Python, Movie Render Queue); bản mới nhất được ưu tiên

function parseVersion(dir) {
  const m = /UE_(\d+)\.(\d+)/i.exec(path.basename(dir));
  return m ? [+m[1], +m[2]] : null;
}

const DRIVES = 'CDEFGHIJKLMNOPQRSTUVWXYZ'.split('').map(d => d + ':\\');
const cmdOf = root => path.join(root, 'Engine', 'Binaries', 'Win64', 'UnrealEditor-Cmd.exe');
const editorOf = root => path.join(root, 'Engine', 'Binaries', 'Win64', 'UnrealEditor.exe');
// Tệp chạy của một bản Unreal: ưu tiên UnrealEditor-Cmd.exe, không có thì dùng UnrealEditor.exe (cùng tham số -stdout).
const exeIn = (root, exists) => exists(cmdOf(root)) ? cmdOf(root) : exists(editorOf(root)) ? editorOf(root) : '';
const okVersion = v => v && (v[0] > 5 || (v[0] === 5 && v[1] >= MIN_MINOR));

const isUeName = name => /^UE_\d+\.\d+/i.test(name);
const trimDir = d => String(d || '').replace(/[\\/]+$/, '');

async function buildVersion(root, readFile) {   // Engine\Build\Build.version: đúng cả khi thư mục bị đổi tên
  try { const b = JSON.parse(await readFile(path.join(root, 'Engine', 'Build', 'Build.version'))); return Number.isInteger(b.MajorVersion) ? [b.MajorVersion, b.MinorVersion | 0] : null; } catch { return null; }
}

function regQuery() {   // Unreal do Launcher cài ghi vào HKLM\SOFTWARE\EpicGames\Unreal Engine\<bản>\InstalledDirectory
  if (process.platform !== 'win32') return Promise.resolve('');
  return new Promise(resolve => require('node:child_process').execFile('reg', ['query', 'HKLM\\SOFTWARE\\EpicGames\\Unreal Engine', '/s'], {windowsHide: true, timeout: 8000}, (_e, out) => resolve(String(out || ''))));
}

// Tìm Unreal trên máy, cả bản đã cài xong (installed) lẫn bản Epic Games Launcher đang tải dở (pending: có thư mục, chưa có UnrealEditor-Cmd.exe).
// Nguồn: danh sách cài và tệp .item của Launcher (đúng cả khi cài ở ổ khác), registry, các thư mục Epic Games thường gặp,
// và mọi thư mục UE_5.x nằm ngay ở gốc ổ hoặc sâu một cấp (ví dụ D:\UE_5.6, D:\Games\UE_5.6) trên mọi ổ C–Z.
async function scanUnreal({env = process.env, exists = p => fsSync.existsSync(p), readdir = d => fs.readdir(d), readFile = f => fs.readFile(f, 'utf8'), drives = DRIVES, reg = regQuery} = {}) {
  const roots = new Map(), log = [];
  const list = d => Promise.race([readdir(d), new Promise((_, no) => { const t = setTimeout(() => no(Error('timeout')), 5000); t.unref?.(); })]);   // ổ mạng/ổ quang treo thì bỏ qua
  const note = (root, v, from, incomplete = false) => {
    root = trimDir(root);
    if (!root) return;
    const k = root.toLowerCase(), had = roots.get(k);
    if (had) { had.v = had.v || v; had.incomplete = had.incomplete || incomplete; had.from.add(from); } else roots.set(k, {root, v, incomplete, from: new Set([from])});
  };
  const programData = env.ProgramData || 'C:\\ProgramData';
  const dat = path.join(programData, 'Epic', 'UnrealEngineLauncher', 'LauncherInstalled.dat');
  try {
    const items = JSON.parse(await readFile(dat)).InstallationList || [];
    log.push(`Danh sách cài của Launcher (${dat}): ${items.length} mục` + (items.length ? ': ' + items.map(it => `${it.AppName || '?'} → ${it.InstallLocation || '?'}`).join('; ') : ''));
    for (const it of items) {
      const v = parseVersion(String(it.AppName || '')) || parseVersion(String(it.InstallLocation || ''));
      if (it.InstallLocation && (v || /^UE_/i.test(String(it.AppName || '')))) note(String(it.InstallLocation), v, 'danh sách Launcher');
    }
  } catch (e) { log.push(`Danh sách cài của Launcher (${dat}): không đọc được (${e.code || e.message})`); }
  const manifests = path.join(programData, 'Epic', 'EpicGamesLauncher', 'Data', 'Manifests');
  const items = (await list(manifests).catch(() => [])).filter(f => /\.item$/i.test(f));
  const ueItems = [];
  for (const f of items) {
    try {
      const it = JSON.parse(await readFile(path.join(manifests, f)));
      const name = String(it.AppName || ''), loc = String(it.InstallLocation || '');
      if (!loc || !(/^UE_/i.test(name) || isUeName(path.basename(trimDir(loc))))) continue;
      ueItems.push(`${name || '?'} → ${loc}${it.bIsIncompleteInstall ? ' (chưa cài xong)' : ''}`);
      note(loc, parseVersion(name) || parseVersion(loc), 'tệp .item của Launcher', Boolean(it.bIsIncompleteInstall));
    } catch {}
  }
  log.push(`Tệp .item của Launcher (${manifests}): ${items.length} tệp, ${ueItems.length ? 'Unreal: ' + ueItems.join('; ') : 'không có Unreal'}`);
  try {
    let ver = null, n = 0;
    for (const line of String(await reg()).split(/\r?\n/)) {
      const key = /\\Unreal Engine\\(\d+)\.(\d+)\s*$/i.exec(line);
      if (key) { ver = [+key[1], +key[2]]; continue; }
      const val = /^\s*InstalledDirectory\s+REG_\w+\s+(.+?)\s*$/i.exec(line);
      if (val) { note(val[1], ver, 'registry'); n++; log.push(`Registry: Unreal ${ver ? ver.join('.') : '?'} → ${val[1]}`); }
    }
    if (!n) log.push('Registry (HKLM\\SOFTWARE\\EpicGames\\Unreal Engine): không có');
  } catch {}
  const bases = [env.ProgramFiles, env['ProgramFiles(x86)']].filter(Boolean).map(r => path.join(r, 'Epic Games'));
  for (const ini of ['Windows', 'WindowsEditor'].map(w => env.LOCALAPPDATA && path.join(env.LOCALAPPDATA, 'EpicGamesLauncher', 'Saved', 'Config', w, 'GameUserSettings.ini')).filter(Boolean)) {
    try {
      const m = /^\s*DefaultAppInstallLocation\s*=\s*(.+?)\s*$/mi.exec(await readFile(ini));
      if (m) { bases.push(trimDir(m[1])); log.push(`Thư mục cài mặc định của Launcher: ${m[1]}`); }
    } catch {}
  }
  for (const d of drives) bases.push(path.join(d, 'Program Files', 'Epic Games'), path.join(d, 'Epic Games'), path.join(d, 'Unreal'), path.join(d, 'UnrealEngine'), path.join(d, 'Unreal Engine'));
  for (const base of [...new Set(bases)]) {
    const names = await list(base).catch(() => null);
    if (!names) continue;
    log.push(`${base}: ${names.length ? names.join(', ') : '(trống)'}`);
    for (const d of names) if (isUeName(d)) note(path.join(base, d), parseVersion(d), base);
  }
  const SKIP = /^(\$|System Volume Information$|Windows$|Recovery$|PerfLogs$|Config\.Msi$|ProgramData$)/i;
  const scanned = [];
  for (const drive of drives) {
    const top = await list(drive).catch(() => null);
    if (!top) continue;
    scanned.push(drive.replace(/[\\/]+$/, ''));
    for (const d of top) {
      if (SKIP.test(d)) continue;
      const p = path.join(drive, d);
      if (isUeName(d)) { note(p, parseVersion(d), 'gốc ổ'); continue; }
      for (const e of await list(p).catch(() => [])) if (isUeName(e)) note(path.join(p, e), parseVersion(e), 'quét ổ');
    }
  }
  log.push(`Đã quét các ổ: ${scanned.join(' ') || '(không có)'} (gốc ổ và sâu một cấp, tìm thư mục UE_5.x)`);
  const installed = [], pending = [];
  for (const r of roots.values()) {
    const exe = exeIn(r.root, exists);
    const v = r.v || await buildVersion(r.root, readFile);
    const where = `${r.root} (${[...r.from].join(', ')})`;
    if (exe && okVersion(v)) { installed.push({exe, root: r.root, version: v.join('.'), v}); log.push(`Dùng được: Unreal ${v.join('.')} ở ${where}, tệp chạy ${path.basename(exe)}`); }
    else if (exe) log.push(`Bỏ qua: ${where}, không đọc được số bản Unreal 5`);
    else if (!v || okVersion(v)) { pending.push({root: r.root, version: v ? v.join('.') : ''}); log.push(`Chưa cài xong: ${where}, chưa có Engine\\Binaries\\Win64\\UnrealEditor-Cmd.exe`); }
  }
  if (!roots.size) log.push('Không thấy thư mục Unreal (UE_5.x) nào.');
  const byVersion = (a, b) => (b.v?.[0] || 0) - (a.v?.[0] || 0) || (b.v?.[1] || 0) - (a.v?.[1] || 0);
  return {installed: installed.sort(byVersion), pending, log};
}

// Mọi bản Unreal 5 đã cài xong, bản mới nhất trước.
async function listUnreal(deps = {}) { return (await scanUnreal(deps)).installed; }

const NOT_FOUND = 'Chưa có Unreal Engine 5 trên máy. Mở «Cài Unreal» ở mục Chất lượng vẽ «Unreal (thử)» để cài qua Epic Games Launcher.';
const pendingText = p => `Unreal ${p.version || ''} đang tải dở ở ${p.root} (chưa có UnrealEditor-Cmd.exe). Để Epic Games Launcher tải và cài xong (xem thanh tiến độ ở mục Library), Muse sẽ tự nhận ra.`.replace('Unreal  ', 'Unreal ');

// Từ thư mục người dùng chọn (thư mục UE_5.x, thư mục bên trong nó, hoặc thư mục chứa nó) tìm UnrealEditor-Cmd.exe.
async function unrealFromFolder(dir, {exists = p => fsSync.existsSync(p), readdir = d => fs.readdir(d), readFile = f => fs.readFile(f, 'utf8')} = {}) {
  dir = trimDir(dir);
  if (/\.exe$/i.test(dir)) dir = path.dirname(dir);   // chọn thẳng UnrealEditor.exe hoặc UnrealEditor-Cmd.exe
  const ups = [];
  for (let d = dir, i = 0; d && i < 6; i++) { ups.push(d); const parent = path.dirname(d); if (parent === d) break; d = parent; }
  for (const r of ups) if (exeIn(r, exists)) return {exe: exeIn(r, exists), root: r};
  for (const e of await readdir(dir).catch(() => [])) if (isUeName(e) && exeIn(path.join(dir, e), exists)) return {exe: exeIn(path.join(dir, e), exists), root: path.join(dir, e)};
  const ue = ups.find(r => isUeName(path.basename(r)) || exists(path.join(r, 'Engine'))) || '';
  if (ue) {
    const v = parseVersion(path.basename(ue)) || await buildVersion(ue, readFile);
    throw Error(pendingText({root: ue, version: v ? v.join('.') : ''}));
  }
  throw Error('Thư mục này không có Unreal Engine. Chọn thư mục UE_5.x (ví dụ C:\\Program Files\\Epic Games\\UE_5.6), nơi có Engine\\Binaries\\Win64\\UnrealEditor-Cmd.exe.');
}

// UnrealEditor-Cmd.exe để dùng: đường dẫn người dùng chọn, biến môi trường MUSE_UNREAL, hoặc bản mới nhất đã cài.
async function findUnreal(configured, deps = {}) {
  const {env = process.env, exists = p => fsSync.existsSync(p), readFile = f => fs.readFile(f, 'utf8')} = deps;
  if (configured && path.isAbsolute(configured) && exists(configured)) {
    const root = path.resolve(configured, '..', '..', '..', '..');
    const v = parseVersion(root) || await buildVersion(root, readFile);
    return {exe: configured, version: v ? v.join('.') : '5.' + MIN_MINOR};
  }
  if (env.MUSE_UNREAL && exists(env.MUSE_UNREAL)) return {exe: env.MUSE_UNREAL, version: '5.' + MIN_MINOR};
  const {installed, pending} = await scanUnreal(deps);   // đường dẫn đã chọn mà không còn (gỡ, đổi ổ) thì tự tìm lại
  if (installed.length) return {exe: installed[0].exe, version: installed[0].version};
  throw Error(pending.length ? pendingText(pending[0]) : NOT_FOUND);
}

function projectRoot(configured, env = process.env) {
  if (configured) return configured;
  return path.join(env.PUBLIC || 'C:\\Users\\Public', 'MuseUnreal');   // không có dấu cách: Unreal đọc tham số dòng lệnh an toàn
}

// Dự án Unreal tối thiểu: bật Python, Movie Render Queue, Lumen + Nanite, DirectX 12.
async function ensureProject(root, version) {
  await fs.mkdir(path.join(root, 'Config'), {recursive: true});
  await fs.mkdir(path.join(root, 'Content'), {recursive: true});
  const uproject = path.join(root, 'MuseUnreal.uproject');
  const desc = {
    FileVersion: 3, EngineAssociation: version, Category: '', Description: 'Muse Video Studio - Unreal (thử)',
    Plugins: ['PythonScriptPlugin', 'EditorScriptingUtilities', 'SequencerScripting', 'MovieRenderPipeline'].map(Name => ({Name, Enabled: true})),
  };
  await fs.writeFile(uproject, JSON.stringify(desc, null, 2));
  await fs.writeFile(path.join(root, 'Config', 'DefaultEngine.ini'), [
    '[/Script/Engine.RendererSettings]',
    'r.DynamicGlobalIlluminationMethod=1',
    'r.ReflectionMethod=1',
    'r.Shadow.Virtual.Enable=1',
    'r.GenerateMeshDistanceFields=True',
    'r.Lumen.HardwareRayTracing=False',
    'r.AllowStaticLighting=False',
    'r.SkinCache.CompileShaders=True',
    'r.DefaultFeature.AutoExposure.ExtendDefaultLuminanceRange=True',
    'r.VolumetricFog=True',
    '',
    '[/Script/WindowsTargetPlatform.WindowsTargetSettings]',
    'DefaultGraphicsRHI=DefaultGraphicsRHI_DX12',
    '',
    '[/Script/PythonScriptPlugin.PythonScriptPluginSettings]',
    'bDeveloperMode=False',
    '',
  ].join('\r\n'));
  return uproject;
}

// Chạy một tiến trình, đẩy từng dòng log ra note(), dừng nếu quá lâu không có dòng nào.
function run(launch, exe, args, {env, signal, onLine, idleMinutes, children, onPids, logFile}) {
  return new Promise((resolve, reject) => {
    const child = launch(exe, args, {stdio: ['ignore', 'pipe', 'pipe'], windowsHide: true, signal, killSignal: 'SIGKILL', env});
    let out = null;
    if (logFile) { try { fsSync.mkdirSync(path.dirname(logFile), {recursive: true}); out = fsSync.createWriteStream(logFile); out.on('error', () => { out = null; }); out.write('> ' + [exe, ...args].map(a => /\s/.test(a) ? `"${a}"` : a).join(' ') + '\n'); } catch { out = null; } }
    children.add(child);
    onPids?.();
    let tail = '', timer, spawnError = null;
    const note = line => {tail = (tail + line + '\n').slice(-60000); out?.write(line + '\n'); onLine?.(line);};
    const arm = () => {clearTimeout(timer); timer = setTimeout(() => child.kill('SIGKILL'), idleMinutes * 60 * 1000); timer.unref?.();};
    arm();
    child.once('error', e => {spawnError = e;});
    for (const s of [child.stdout, child.stderr]) createInterface({input: s}).on('line', l => {arm(); note(l);});
    child.once('close', code => {
      clearTimeout(timer);
      children.delete(child);
      onPids?.();
      out?.end(`\n< mã thoát ${code}\n`);
      if (spawnError) reject(spawnError); else resolve({code, tail});
    });
  });
}

// Lý do Unreal dừng, đọc từ log: các dòng lỗi thật (bỏ các dòng tắt Python/mô-đun lúc thoát), mã thoát, dòng lệnh và chỗ lưu log đầy đủ.
function explainUe(result, {exe, args, logFile} = {}) {
  const lines = String(result?.tail || '').split('\n').map(l => l.trim()).filter(Boolean);
  const noise = /unloading \(interpreter shutdown\)|Python Content Module|LogExit|LogModuleManager|Shutting down and abandoning|LogSlate|LogUObjectArray/i;
  const key = lines.filter(l => !noise.test(l) && /Error|Fatal|Failed|Could not|Unable|Cannot|MoviePipeline|MovieRender|MUSE_UE|Traceback|Exception|crash/i.test(l));
  const pick = (key.length ? key : lines.filter(l => !noise.test(l))).slice(-10).map(l => l.replace(/^\[[^\]]*\]\[\s*\d+\]\s*/, ''));
  const parts = [pick.join('\n') || 'Unreal không ghi dòng log nào.'];
  if (lines.some(l => /Ran out of memory|out of memory/i.test(l))) parts.unshift('Unreal hết bộ nhớ (RAM). Bấm «Dựng video» lần nữa: Muse làm tiếp từ cảnh còn thiếu. Nên đóng bớt chương trình khác.');
  if (result && result.code !== undefined) parts.push(`Mã thoát của Unreal: ${result.code}.`);
  if (exe) parts.push('Lệnh: ' + [exe, ...(args || [])].map(a => /\s/.test(a) ? `"${a}"` : a).join(' '));
  if (logFile) parts.push('Log đầy đủ: ' + logFile);
  return parts.join('\n');
}

const FRAME_EXT = ['.jpg', '.jpeg'];
// Số cảnh mỗi lần Unreal nhập (mỗi nhóm một tiến trình). Máy Tâm 32 GB RAM hết bộ nhớ ở cảnh 50 khi nhập liền 55 cảnh;
// mỗi cảnh tĩnh cần khoảng 2,2 GB lúc build, 8 cảnh một nhóm còn dư nhiều.
const UE_BATCH = 8;

// Ảnh Unreal ghi ra ở đâu (để báo lỗi khi không thấy khung ở chỗ Muse chờ): tìm sâu 3 cấp.
async function findImages(dir, depth = 3) {
  const out = [];
  for (const e of await fs.readdir(dir, {withFileTypes: true}).catch(() => [])) {
    const p = path.join(dir, e.name);
    if (e.isDirectory() && depth > 0) out.push(...await findImages(p, depth - 1));
    else if (/\.(jpe?g|png|exr|bmp)$/i.test(e.name)) out.push(p);
    if (out.length >= 6) break;
  }
  return out;
}

function isWholeJpeg(b) {
  return b.length > 4 && b[0] === 255 && b[1] === 216 && b[b.length - 2] === 255 && b[b.length - 1] === 217;
}

function createUnrealFrames(getSettings, {resolveBlender, resolveUnreal = () => findUnreal(getSettings().lifeUnreal), launch = spawn} = {}) {
  return async ({timeline, fps, signal, onFrame, onInfo, dir, width, height, cacheDir, skip = []}) => {
    const blender = await resolveBlender();
    const ue = await resolveUnreal();
    if (signal?.aborted) throw signal.reason;
    const fatal = () => Object.assign(Error('Đã dừng.'), {name: 'AbortError'});
    const ctl = new AbortController();
    const onAbort = () => ctl.abort();
    signal?.addEventListener('abort', onAbort, {once: true});
    const children = new Set();
    const onPids = () => onInfo?.({pids: [...children].map(c => c.pid).filter(Boolean)});
    const m = await fs.mkdtemp(path.join(dir, 'unreal-'));
    const root = projectRoot(getSettings().lifeUnrealProject);
    const runId = 'R' + Date.now().toString(36);
    const framesDir = path.join(root, 'Saved', 'MuseFrames', runId);
    let ticker = 0;
    try {
      const uproject = await ensureProject(root, ue.version);
      // Làm tiếp khi lần trước hỏng giữa chừng: cảnh Blender đã xuất và cảnh Unreal đã nhập được giữ theo «dấu» của truyện
      // (cùng các cảnh, cùng cỡ ảnh, cùng tốc độ khung) trong Saved/MuseCache/<dấu>. Truyện khác thì xoá hết như trước
      // (để dự án không phình to). Ảnh khung còn sót luôn xoá.
      const W0 = width || timeline.W, H0 = height || timeline.H;
      const mark = require('node:crypto').createHash('sha1').update(JSON.stringify({timeline: timeline.sub && timeline.sub.burn ? {...timeline, sub: {burn: true}} : timeline, fps, W0, H0, v: 1})).digest('hex').slice(0, 12);   // phụ đề in sau cùng: đổi phụ đề không bắt làm lại
      const cacheRoot = path.join(root, 'Saved', 'MuseCache'), cache = path.join(cacheRoot, mark);
      const builtFile = path.join(cache, 'unreal-built.json');
      if (!fsSync.existsSync(cache)) {
        await fs.rm(path.join(root, 'Content', 'MuseRun'), {recursive: true, force: true});
        await fs.rm(cacheRoot, {recursive: true, force: true});
      }
      await fs.mkdir(cache, {recursive: true});
      await fs.rm(path.join(root, 'Saved', 'MuseFrames'), {recursive: true, force: true});
      await fs.mkdir(framesDir, {recursive: true});
      onInfo?.({workers: 1, engine: 'Unreal'});
      // Dòng tiến độ trước khung đầu (Tâm: «khung đầu mất bao lâu»): bước đang làm, phút đã chạy, số shader còn phải dịch
      const t0 = Date.now();
      let stageText = '', p = {}, lastSay = 0, lastLine = Date.now();
      const STALL_MIN = 5;   // log không đổi quá chừng này phút thì báo có thể treo
      const stage = (text, force) => {
        if (text) { stageText = text; lastLine = Date.now(); }
        if (!force && Date.now() - lastSay < 3000) return;
        lastSay = Date.now();
        const min = Math.floor((Date.now() - t0) / 60000), quiet = Math.floor((Date.now() - lastLine) / 60000);
        const extra = [min ? `đã chạy ${min} phút` : '', p.left ? `còn ${p.left.toLocaleString('vi-VN')} shader cần dịch` : ''].filter(Boolean).join(', ');
        const stall = quiet >= STALL_MIN ? ` · ${quiet} phút nay không có dòng log mới, có thể đang treo: bấm «Sao chép log» để gửi hỗ trợ` : '';
        onInfo?.({stage: stageText + (extra ? ` (${extra})` : '') + stall, pct: pctNow()});
      };
      let sceneDone = 0, sceneAll = 0, ueScene = 0, step = 1;
      // Thanh tiến độ trước khung đầu (Tâm: «thanh tiến trình không hiện gì»): bước 1 theo cảnh Blender đã xuất (0–50%),
      // bước 2 theo cảnh Unreal đã nhập (50–95%), bước 3 khởi động 97%; từ khung đầu thanh chạy theo số khung đã vẽ.
      const pctNow = () => step === 1 ? .5 * sceneDone / Math.max(1, sceneAll) : step === 2 ? .5 + .45 * Math.min(1, ueScene / Math.max(1, sceneAll)) : .97;
      const onLine = line => {
        lastLine = Date.now(); ueProgress(line, p);
        const t = String(line);
        if (step === 1 && /^\s*UE_SCENE\s+\d+/.test(t)) { sceneDone++; stageText = `Unreal bước 1/3: Blender dựng cảnh và xuất sang Unreal, xong ${sceneDone}/${sceneAll} cảnh…`; }
        if (step === 2 && /MUSE_UE canh S\d+/.test(t)) { ueScene++; stageText = `Unreal bước 2/3: Unreal nhập cảnh ${ueScene}/${sceneAll}, dịch shader cho vật liệu mới (lần đầu lâu nhất)…`; }
        stage();
      };
      const logs = {b: path.join(root, 'Saved', 'MuseLogs', runId + '-blender.log'), u1: path.join(root, 'Saved', 'MuseLogs', runId + '-buoc1.log'), u2: path.join(root, 'Saved', 'MuseLogs', runId + '-buoc2.log')};
      await fs.mkdir(path.dirname(logs.b), {recursive: true});
      ticker = setInterval(() => stage('', true), 15000);

      // 1. Blender: xuất cảnh
      const skipSet = new Set(skip || []);
      const ranges = frameRanges(timeline, fps).filter(r => !skipSet.has(r.i));
      sceneAll = ranges.length;
      const exportDir = path.join(cache, 'scenes');
      const sceneDir = i => path.join(exportDir, 's' + String(i).padStart(3, '0'));
      const todo1 = ranges.filter(r => !fsSync.existsSync(path.join(sceneDir(r.i), 'shot.json')));   // shot.json ghi sau cùng: có nó là cảnh đã xuất xong
      for (const r of todo1) await fs.rm(sceneDir(r.i), {recursive: true, force: true});
      sceneDone = ranges.length - todo1.length;
      const T = {...timeline, W: W0, H: H0, fps, engine: 'BLENDER_EEVEE_NEXT', unrealExport: exportDir, only: todo1.map(r => r.i), assets: assetsDir(), ...(cacheDir ? {crowdCache: cacheDir} : {})};
      for (const f of ['life-blender.py', 'life-env.py', 'life-human.py', 'life-gear.py', 'life-world.py', 'life-vehicles.py', 'life-battle.py', 'life-vehicles-hd.py', 'life-unreal.py']) {
        await fs.writeFile(path.join(m, f), await fs.readFile(path.join(__dirname, f)));   // Blender không đọc được file trong ASAR
      }
      const spec = path.join(m, 'scene.json');
      await fs.writeFile(spec, JSON.stringify(T));
      await fs.mkdir(path.join(m, 'unused'), {recursive: true});
      let b = {tail: ''};
      if (todo1.length) {
        onInfo?.({log: logs.b});
        stage(`Unreal bước 1/3: Blender dựng cảnh và xuất sang Unreal, xong ${sceneDone}/${ranges.length} cảnh…`, true);
        b = await run(launch, blender, ['--background', '--factory-startup', '--disable-autoexec', '--python-exit-code', '1', '--python', path.join(m, 'life-blender.py'), '--', spec, path.join(m, 'unused')],
          {signal: ctl.signal, onLine, idleMinutes: 20, children, onPids, logFile: logs.b});
        if (signal?.aborted) throw fatal();
      }
      const scenes = ranges.map(r => sceneDir(r.i));
      // nhân vật không có khung xương thì dừng hẳn, báo rõ (không để Unreal dựng ra tượng đứng im)
      const bare = /UE_NO_SKELETON[^\n]*/.exec(b.tail || '');
      if (bare) throw Error('Nhân vật không có khung xương, Muse dừng trước khi đưa sang Unreal. ' + bare[0].replace(/^UE_NO_SKELETON\s*/, ''));
      for (const s of scenes) if (!fsSync.existsSync(path.join(s, 'shot.json'))) throw Error('Blender chưa xuất xong cảnh cho Unreal: ' + b.tail.trim().split('\n').slice(-7).join('\n'));

      // 2. Unreal: dựng level, Level Sequence, hàng đợi vẽ
      const script = path.join(root, 'Scripts', 'life-unreal-ue.py');
      await fs.mkdir(path.dirname(script), {recursive: true});
      await fs.writeFile(script, await fs.readFile(path.join(__dirname, 'life-unreal-ue.py')));
      const common = ['-unattended', '-nop4', '-nosplash', '-stdout', '-FullStdOutLogOutput'];
      step = 2; p = {}; stage('Unreal bước 2/3: Unreal nhập cảnh, dịch shader cho vật liệu mới (lần đầu lâu nhất)…', true);
      // Mỗi nhóm vài cảnh một tiến trình Unreal: nhập cả 55 cảnh trong một tiến trình làm Unreal hết RAM (máy Tâm, cảnh 50/55,
      // «Ran out of memory»); đóng tiến trình sau mỗi nhóm để trả bộ nhớ. Cuối cùng một tiến trình nhỏ ghi hàng đợi vẽ.
      const batch = Math.max(1, Math.min(20, Number(getSettings().lifeUnrealBatch) || UE_BATCH));
      const ueStep = async (name, body, logFile) => {
        const job = path.join(m, `ue-job-${name}.json`), result = path.join(m, `ue-build-${name}.json`);
        await fs.writeFile(job, JSON.stringify({out: framesDir, root: '/Game/MuseRun', ...body, result}));
        onInfo?.({log: logFile});
        const out = await run(launch, ue.exe, [uproject, '-run=pythonscript', '-script=' + script, ...common],
          {env: {...process.env, MUSE_UE_JOB: job}, signal: ctl.signal, onLine, idleMinutes: 60, children, onPids, logFile});
        if (signal?.aborted) throw fatal();
        let got = null;
        try {got = JSON.parse(await fs.readFile(result, 'utf8'));} catch {}
        if (!got?.ok) throw Error('Unreal chưa dựng được cảnh: ' + (got?.error || explainUe(out, {logFile})));
        return got;
      };
      // cảnh Unreal đã nhập ở lần trước (cùng dấu truyện, level còn trên đĩa) thì bỏ qua
      let had = {};
      try {had = JSON.parse(await fs.readFile(builtFile, 'utf8'));} catch {}
      const ok = i => had[i] && fsSync.existsSync(path.join(root, 'Content', 'MuseRun', had[i].name));
      const todo2 = ranges.filter(r => !ok(r.i));
      ueScene = ranges.length - todo2.length;
      for (let k = 0; k < todo2.length; k += batch) {
        const part = todo2.slice(k, k + batch), n = Math.floor(k / batch) + 1, logFile = k ? logs.u1.replace(/\.log$/, `-nhom${String(n).padStart(2, '0')}.log`) : logs.u1;
        const got = await ueStep('nhom' + n, {scenes: part.map(r => sceneDir(r.i)), no_queue: true}, logFile);
        part.forEach((r, j) => { if (got.scenes?.[j]) had[r.i] = got.scenes[j]; });
        await fs.writeFile(builtFile, JSON.stringify(had));
      }
      const builtScenes = ranges.map(r => had[r.i]);
      if (builtScenes.some(x => !x)) throw Error('Unreal chưa dựng đủ cảnh.');
      stage('Unreal bước 2/3: ghi hàng đợi vẽ…', true);
      const info = await ueStep('hangdoi', {scenes: [], queue: builtScenes}, logs.u1.replace(/\.log$/, '-hangdoi.log'));

      // 3. Unreal: vẽ. Ảnh của từng cảnh nằm trong framesDir/S000...; đọc theo thứ tự khung khi ảnh đã ghi xong.
      const W = String(info.scenes[0]?.W || width || 1280), H = String(info.scenes[0]?.H || height || 720);
      let done = false, failure = null, delivered = 0;
      onInfo?.({log: logs.u2});
      step = 3; p = {}; stage('Unreal bước 3/3: Unreal mở cảnh và vẽ 32 khung khởi động trước khung đầu…', true);
      const render = run(launch, ue.exe, [uproject, info.scenes[0].map, '-game', '-MoviePipelineConfig=' + (getSettings().lifeUnrealManifest !== 'raw' && info.manifest_full ? info.manifest_full : info.manifest), '-windowed', '-resx=' + W, '-resy=' + H, '-RenderOffscreen', '-NoLoadingScreen', '-NoScreenMessages', ...common],
        {signal: ctl.signal, onLine: line => { if (!delivered) onLine(line); }, idleMinutes: 45, children, onPids, logFile: logs.u2}).then(r => {done = true; return r;}, e => {done = true; failure = e; return null;});
      const want = ranges.reduce((n, r) => n + r.end - r.start + 1, 0);
      for (let k = 0; k < ranges.length; k++) {
        const r = ranges[k], sc = info.scenes[k], n = r.end - r.start + 1;
        if (!sc || sc.frames !== n) throw Error(`Unreal dựng sai số khung ở cảnh ${r.i + 1}.`);
        for (let f = 1; f <= n; f++) {
          const stem = path.join(framesDir, sc.name, String(f).padStart(7, '0'));
          for (let tries = 0; ; tries++) {
            if (signal?.aborted) throw fatal();
            let bytes = null, file = '';
            for (const ext of FRAME_EXT) { try {bytes = await fs.readFile(stem + ext); file = stem + ext; break;} catch {} }   // Movie Render Queue ghi đuôi .jpeg
            if (bytes && isWholeJpeg(bytes)) {
              await fs.unlink(file).catch(() => {});
              clearInterval(ticker);
              if ((await onFrame(bytes, r.start + f - 1))?.stop) throw fatal();
              delivered++;
              break;
            }
            if (done) {
              const out = await render;
              throw Error(`Unreal chưa vẽ xong (${delivered}/${want} khung): ` + (failure?.message || explainUe(out, {logFile: path.join(root, 'Saved', 'MuseLogs', runId + '-buoc2.log')})));
            }
            await new Promise(res => setTimeout(res, 400));
          }
        }
      }
      await render;
      if (delivered !== want) throw Error(`Unreal chưa vẽ xong: ${delivered}/${want} khung.`);
      await fs.rm(cacheRoot, {recursive: true, force: true}).catch(() => {});   // vẽ xong: bỏ phần giữ để làm tiếp (cảnh xuất từ Blender khá nặng)
    } finally {
      clearInterval(ticker);
      signal?.removeEventListener('abort', onAbort);
      for (const child of children) if (child.exitCode === null && child.signalCode === null) await new Promise(res => {child.once('close', res); child.kill('SIGKILL');});
      await fs.rm(m, {recursive: true, force: true});
      await fs.rm(framesDir, {recursive: true, force: true}).catch(() => {});
    }
  };
}

// Chuẩn bị lần đầu: tạo dự án, dựng một cảnh mẫu (đất, khối, người nộm, trời, nắng, sương) rồi vẽ vài khung,
// để Unreal dịch sẵn shader của Lumen, trời, sương, bóng đổ và lưu vào bộ nhớ đệm của dự án (lần dựng truyện đầu đỡ chờ).
// Đọc từng dòng log của Unreal khi chuẩn bị: số shader còn phải dịch, khung cảnh mẫu đã vẽ, và dòng đang làm (bỏ dấu thời gian).
function ueProgress(line, p = {}) {
  const text = String(line).replace(/^\[[^\]]*\]\[\s*\d+\]\s*/, '').trim();
  const num = s => Number(String(s).replace(/[,.]/g, ''));
  const m = /Shaders? left to compile\s*:?\s*(\d[\d,.]*)/i.exec(text) || /(\d[\d,.]*)\s+shaders?\s+(?:left|remaining)/i.exec(text) || /Waiting for\s+(\d[\d,.]*)\s+shaders?/i.exec(text) || /Compiling\s+(\d[\d,.]*)\s+shaders?/i.exec(text);
  if (m) { p.left = num(m[1]); p.most = Math.max(p.most || 0, p.left); }
  const f = /Frame[^\d]{0,12}(\d+)\s*\/\s*(\d+)/i.exec(text);
  if (f && /MovieRender|MoviePipeline/i.test(text)) { p.frame = +f[1]; p.frames = +f[2]; }
  if (/Engine is initialized/i.test(text)) p.started = true;
  if (text && !/^\s*$/.test(text) && !/LogTemp: Display: \s*$/.test(text)) p.last = text.slice(0, 160);
  return p;
}

async function prepareUnreal({ue, root, launch = spawn, signal, onLine, onStage = () => {}}) {
  const uproject = await ensureProject(root, ue.version);
  const children = new Set();
  const work = path.join(root, 'Saved', 'MuseWarm');
  await fs.rm(work, {recursive: true, force: true});
  await fs.mkdir(work, {recursive: true});
  await fs.rm(path.join(root, 'Content', 'MuseWarm'), {recursive: true, force: true});
  const script = path.join(root, 'Scripts', 'life-unreal-ue.py');
  await fs.mkdir(path.dirname(script), {recursive: true});
  await fs.writeFile(script, await fs.readFile(path.join(__dirname, 'life-unreal-ue.py')));
  const job = path.join(work, 'job.json'), result = path.join(work, 'build.json');
  await fs.writeFile(job, JSON.stringify({warm: true, scenes: [], out: path.join(work, 'frames'), result, root: '/Game/MuseWarm'}));
  const common = ['-unattended', '-nop4', '-nosplash', '-stdout', '-FullStdOutLogOutput'];
  try {
    onStage(1);
    const buildArgs = [uproject, '-run=pythonscript', '-script=' + script, ...common], buildLog = path.join(work, 'buoc1-dung-canh.log');
    const built = await run(launch, ue.exe, buildArgs, {env: {...process.env, MUSE_UE_JOB: job}, signal, onLine, idleMinutes: 60, children, logFile: buildLog});
    let info = null;
    try {info = JSON.parse(await fs.readFile(result, 'utf8'));} catch {}
    if (!info?.ok) throw Error('Unreal chưa dựng được cảnh mẫu: ' + (info?.error ? info.error + '\nLog đầy đủ: ' + buildLog : explainUe(built, {exe: ue.exe, args: buildArgs, logFile: buildLog})));
    const sc = info.scenes[0];
    onStage(2);
    // Hàng đợi vẽ: đường dẫn tuyệt đối trước (Unreal 5.9 trên máy Tâm không đọc được dạng tương đối «../../..»), không vẽ được khung nào thì thử dạng Unreal trả về.
    const forms = [['full', info.manifest_full], ['raw', info.manifest]].filter(([, m], k, all) => m && all.findIndex(([, x]) => x === m) === k);
    const dir = path.join(work, 'frames', sc.name);
    let files = [], r = null, renderArgs = [], renderLog = '', form = forms[0]?.[0] || 'full';
    for (const [name, manifest] of forms) {
      form = name;
      renderArgs = [uproject, sc.map, '-game', '-MoviePipelineConfig=' + manifest, '-windowed', '-resx=' + sc.W, '-resy=' + sc.H, '-RenderOffscreen', '-NoLoadingScreen', '-NoScreenMessages', ...common];
      renderLog = path.join(work, `buoc2-ve-canh-${name}.log`);
      r = await run(launch, ue.exe, renderArgs, {signal, onLine, idleMinutes: 60, children, logFile: renderLog});
      if (signal?.aborted) throw Object.assign(Error('Đã dừng.'), {name: 'AbortError'});
      files = (await fs.readdir(dir).catch(() => [])).filter(f => /\.jpe?g$/i.test(f));
      if (files.length) break;
    }
    if (files.length < sc.frames) {
      const elsewhere = [...await findImages(path.join(work, 'frames')), ...await findImages(path.join(root, 'Saved', 'MovieRenders'))].slice(0, 6);
      throw Error(`Unreal chưa vẽ được cảnh mẫu (${files.length}/${sc.frames} khung trong ${dir}):\n` + (elsewhere.length ? 'Ảnh Unreal đã ghi ra: ' + elsewhere.join(', ') + '\n' : 'Không thấy ảnh nào Unreal ghi ra.\n') + explainUe(r, {exe: ue.exe, args: renderArgs, logFile: renderLog}));
    }
    return {ok: true, frames: files.length, manifestForm: form};
  } finally {
    for (const child of children) if (child.exitCode === null && child.signalCode === null) child.kill('SIGKILL');
  }
}

// Dung lượng trống từng ổ (GB) để chọn nơi cài Unreal: cần khoảng 100 GB (Unreal ~60 GB + bộ nhớ đệm shader + cảnh).
async function driveSpace({drives = DRIVES, statfs = p => fs.statfs(p)} = {}) {
  const out = [];
  for (const d of drives) {
    try {
      const st = await statfs(d);
      out.push({drive: d, freeGb: Math.round(Number(st.bavail) * Number(st.bsize) / 2 ** 30)});
    } catch {}
  }
  return out;
}

module.exports = {explainUe, ueProgress, findUnreal, listUnreal, scanUnreal, unrealFromFolder, createUnrealFrames, prepareUnreal, driveSpace, projectRoot, ensureProject, isWholeJpeg, NEED_GB: 100};
