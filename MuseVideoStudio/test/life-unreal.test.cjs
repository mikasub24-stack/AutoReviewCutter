// Bản thử «Unreal (thử)»: tìm Unreal, dựng dự án, ba bước Blender xuất → Unreal dựng → Unreal vẽ, ảnh trả về đúng thứ tự.
// Không cần Unreal thật: thay ba tiến trình bằng tiến trình giả viết đúng các file mà bước thật viết.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {EventEmitter} = require('node:events');
const {PassThrough} = require('node:stream');
const {findUnreal, createUnrealFrames, ensureProject, isWholeJpeg} = require('../src/life-unreal.cjs');
const Q = require('../src/life-quality.cjs');

const jpeg = n => Buffer.concat([Buffer.from([255, 216]), Buffer.alloc(20, n), Buffer.from([255, 217])]);

test('tìm Unreal: chọn bản 5.x mới nhất có UnrealEditor-Cmd.exe (nhận mọi bản 5)', async () => {
  const base = path.join('C:\\Program Files', 'Epic Games');
  const exe = v => path.join(base, 'UE_' + v, 'Engine', 'Binaries', 'Win64', 'UnrealEditor-Cmd.exe');
  const have = new Set([exe('5.3'), exe('5.4'), exe('5.6')]);
  const got = await findUnreal('', {env: {ProgramFiles: 'C:\\Program Files'}, exists: p => have.has(p), readdir: async d => (d === base ? ['UE_5.3', 'UE_5.4', 'UE_5.6', 'UE_5.10x', 'Launcher'] : [])});
  assert.equal(got.exe, exe('5.6'));
  assert.equal(got.version, '5.6');
  await assert.rejects(findUnreal('', {env: {}, drives: [], exists: () => false, readdir: async () => [], reg: async () => ''}), /Chưa có Unreal Engine 5/);
  assert.equal((await findUnreal('', {env: {ProgramFiles: 'C:\\Program Files'}, drives: [], reg: async () => '', exists: p => p === exe('5.3'), readdir: async d => (d === base ? ['UE_5.3'] : [])})).version, '5.3');
});

test('dự án Unreal: bật Python, Movie Render Queue, Lumen', async () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'ue-proj-'));
  try {
    const up = await ensureProject(dir, '5.6');
    const d = JSON.parse(fs.readFileSync(up, 'utf8'));
    assert.equal(d.EngineAssociation, '5.6');
    for (const p of ['PythonScriptPlugin', 'MovieRenderPipeline', 'SequencerScripting', 'EditorScriptingUtilities']) assert.ok(d.Plugins.some(x => x.Name === p && x.Enabled), p);
    const ini = fs.readFileSync(path.join(dir, 'Config', 'DefaultEngine.ini'), 'utf8');
    assert.match(ini, /r\.DynamicGlobalIlluminationMethod=1/);
    assert.match(ini, /DX12/);
  } finally { fs.rmSync(dir, {recursive: true, force: true}); }
});

test('chất lượng «Unreal (thử)» có trong danh sách, dịch vụ chọn bộ vẽ Unreal theo engine', () => {
  assert.equal(Q.PRESETS.unreal.engine, 'UNREAL');
  const main = fs.readFileSync(path.join(__dirname, '..', 'src', 'main.cjs'), 'utf8');
  assert.match(main, /opts\.engine==='UNREAL'\?unrealFrames\(opts\):blenderFrames\(opts\)/);
  const py = fs.readFileSync(path.join(__dirname, '..', 'src', 'life-blender.py'), 'utf8');
  assert.match(py, /if T\.get\('unrealExport'\):/);
  assert.ok(isWholeJpeg(jpeg(1)) && !isWholeJpeg(jpeg(1).subarray(0, 10)));
});

test('ba bước Blender → Unreal dựng → Unreal vẽ: ảnh từng khung trả về đúng thứ tự, bỏ cảnh đã xong', async () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'ue-run-'));
  const proj = path.join(dir, 'proj');
  const timeline = {total: 2, W: 1280, H: 720, scenes: [{t0: 0, t1: 1}, {t0: 1, t1: 2}]};
  const calls = [];
  const launch = (exe, args, opts) => {
    const child = new EventEmitter();
    child.stdout = new PassThrough(); child.stderr = new PassThrough();
    child.pid = 100 + calls.length; child.exitCode = null; child.signalCode = null; child.kill = () => {};
    calls.push({exe, args, env: opts.env});
    const finish = code => setImmediate(() => {child.stdout.end(); child.stderr.end(); child.exitCode = code; child.emit('close', code);});
    if (exe === 'blender') {
      const T = JSON.parse(fs.readFileSync(args[args.indexOf('--') + 1], 'utf8'));
      assert.deepEqual(T.only, [1]);
      for (const i of T.only) {
        const s = path.join(T.unrealExport, 's' + String(i).padStart(3, '0'));
        fs.mkdirSync(s, {recursive: true});
        fs.writeFileSync(path.join(s, 'shot.json'), '{}');
      }
      finish(0);
    } else if (args.includes('-run=pythonscript')) {
      const job = JSON.parse(fs.readFileSync(opts.env.MUSE_UE_JOB, 'utf8'));
      calls.jobs = [...(calls.jobs || []), job.no_queue ? 'nhom' : 'hangdoi'];
      if (job.no_queue) {   // mỗi nhóm cảnh một tiến trình Unreal, chỉ dựng cảnh
        assert.equal(job.scenes.length, 1);
        fs.writeFileSync(job.result, JSON.stringify({ok: true, scenes: [{name: 'S001', scene: 1, frames: 3, fps: 3, W: 1280, H: 720, map: '/Game/MuseRun/S001/Map'}]}));
      } else {   // tiến trình cuối: chỉ ghi hàng đợi vẽ từ các cảnh đã dựng
        assert.deepEqual(job.queue.map(q => q.name), ['S001']);
        fs.writeFileSync(job.result, JSON.stringify({ok: true, manifest: 'C:/m.utxt', scenes: job.queue}));
      }
      job.out && (child.out = job.out);
      calls.out = job.out;
      finish(0);
    } else {
      assert.ok(args.includes('-game') && args.some(a => a.startsWith('-MoviePipelineConfig=')));
      const out = path.join(calls.out, 'S001');
      fs.mkdirSync(out, {recursive: true});
      let k = 0;
      const tick = () => {
        k++;
        fs.writeFileSync(path.join(out, String(k).padStart(7, '0') + '.jpg'), jpeg(k));
        if (k < 3) setTimeout(tick, 50); else finish(0);
      };
      setTimeout(tick, 50);
    }
    return child;
  };
  try {
    const got = [];
    const frames = createUnrealFrames(() => ({lifeUnrealProject: proj}), {resolveBlender: async () => 'blender', resolveUnreal: async () => ({exe: 'ue', version: '5.6'}), launch});
    const stages = [], logFiles = [], pcts = [];
    await frames({timeline, fps: 3, dir, skip: [0], onInfo: i => { if (i.stage) { stages.push(i.stage); pcts.push(i.pct); } if (i.log) logFiles.push(path.basename(i.log)); }, onFrame: async (b, f) => { got.push([b[3], f]); }});
    assert.deepEqual(got, [[1, 4], [2, 5], [3, 6]]);
    assert.deepEqual([...new Set(stages.map(t => /bước (\d)\/3/.exec(t)?.[1]))], ['1', '2', '3']);   // dòng tiến độ trước khung đầu
    assert.deepEqual(pcts, [...pcts].sort((x, y) => x - y)); assert.equal(pcts[0], 0); assert.equal(pcts.at(-1), .97);   // thanh tiến độ trước khung đầu chỉ tăng
    assert.deepEqual(logFiles.map(f => f.replace(/^R\w+-/, '')), ['blender.log', 'buoc1.log', 'buoc1-hangdoi.log', 'buoc2.log']);
    assert.equal(calls.length, 4);
    assert.deepEqual(calls.jobs, ['nhom', 'hangdoi']);
    assert.ok(fs.existsSync(path.join(proj, 'MuseUnreal.uproject')));
    assert.ok(fs.existsSync(path.join(proj, 'Scripts', 'life-unreal-ue.py')));
  } finally { fs.rmSync(dir, {recursive: true, force: true}); }
});

test('Unreal nhập theo nhóm cảnh; hỏng giữa chừng thì lần sau làm tiếp: không xuất lại Blender, không nhập lại cảnh đã có', async () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'ue-resume-'));
  const proj = path.join(dir, 'proj');
  const timeline = {total: 3, W: 1280, H: 720, scenes: [{t0: 0, t1: 1}, {t0: 1, t1: 2}, {t0: 2, t1: 3}]};
  const log = [];
  let failScene = 's001', queue = [];
  const launch = (exe, args, opts) => {
    const child = new EventEmitter();
    child.stdout = new PassThrough(); child.stderr = new PassThrough();
    child.pid = 500 + log.length; child.exitCode = null; child.signalCode = null; child.kill = () => {};
    const finish = code => setImmediate(() => {child.stdout.end(); child.stderr.end(); child.exitCode = code; child.emit('close', code);});
    if (exe === 'blender') {
      const T = JSON.parse(fs.readFileSync(args[args.indexOf('--') + 1], 'utf8'));
      log.push('blender ' + T.only.join(','));
      for (const i of T.only) {
        const sd = path.join(T.unrealExport, 's' + String(i).padStart(3, '0'));
        fs.mkdirSync(sd, {recursive: true}); fs.writeFileSync(path.join(sd, 'shot.json'), '{}');
      }
      finish(0);
    } else if (args.includes('-run=pythonscript')) {
      const job = JSON.parse(fs.readFileSync(opts.env.MUSE_UE_JOB, 'utf8'));
      if (job.no_queue) {
        const names = job.scenes.map(x => path.basename(x));
        log.push('nhap ' + names.join(','));
        if (names.includes(failScene)) { failScene = ''; finish(3); return child; }   // Unreal hết bộ nhớ
        const built = names.map(n => { const i = Number(n.slice(1)), name = 'S' + String(i).padStart(3, '0'); fs.mkdirSync(path.join(proj, 'Content', 'MuseRun', name), {recursive: true}); return {name, scene: i, frames: 3, fps: 3, W: 1280, H: 720, map: '/Game/MuseRun/' + name + '/Map'}; });
        fs.writeFileSync(job.result, JSON.stringify({ok: true, scenes: built}));
      } else {
        log.push('hangdoi ' + job.queue.map(q => q.name).join(','));
        queue = job.queue; queue.out = job.out;
        fs.writeFileSync(job.result, JSON.stringify({ok: true, manifest: 'C:/m.utxt', scenes: job.queue}));
      }
      finish(0);
    } else {
      log.push('ve');
      for (const q of queue) { const o = path.join(queue.out, q.name); fs.mkdirSync(o, {recursive: true}); for (let k = 1; k <= 3; k++) fs.writeFileSync(path.join(o, String(k).padStart(7, '0') + '.jpeg'), jpeg(k)); }
      finish(0);
    }
    return child;
  };
  try {
    const frames = createUnrealFrames(() => ({lifeUnrealProject: proj, lifeUnrealBatch: 1}), {resolveBlender: async () => 'blender', resolveUnreal: async () => ({exe: 'ue', version: '5.9'}), launch});
    await assert.rejects(frames({timeline, fps: 3, dir, onFrame: async () => {}}), /Unreal chưa dựng được cảnh/);
    assert.deepEqual(log, ['blender 0,1,2', 'nhap s000', 'nhap s001']);
    log.length = 0;
    const got = [];
    await frames({timeline, fps: 3, dir, onFrame: async (b, f) => { got.push(f); }});
    assert.deepEqual(log, ['nhap s001', 'nhap s002', 'hangdoi S000,S001,S002', 've']);   // không gọi Blender, S000 giữ lại
    assert.equal(got.length, 9);
    assert.ok(!fs.existsSync(path.join(proj, 'Saved', 'MuseCache')));   // vẽ xong thì bỏ phần giữ
    const {explainUe} = require('../src/life-unreal.cjs');
    assert.match(explainUe({tail: 'LogMeshUtilities: Error: Embree error: out of memory Code=4\nFatal error: Ran out of memory', code: 3}), /^Unreal hết bộ nhớ/);
  } finally { fs.rmSync(dir, {recursive: true, force: true}); }
});

test('tìm Unreal cài ở ổ khác qua danh sách của Epic Games Launcher; báo dung lượng trống từng ổ', async () => {
  const {listUnreal, driveSpace} = require('../src/life-unreal.cjs');
  const root = path.join('D:\\', 'Games', 'UE_5.6');
  const exe = path.join(root, 'Engine', 'Binaries', 'Win64', 'UnrealEditor-Cmd.exe');
  const dat = path.join('C:\\ProgramData', 'Epic', 'UnrealEngineLauncher', 'LauncherInstalled.dat');
  const got = await listUnreal({env: {ProgramData: 'C:\\ProgramData'}, drives: [], exists: p => p === exe, readdir: async () => [],
    readFile: async f => { assert.equal(f, dat); return JSON.stringify({InstallationList: [{InstallLocation: root, AppName: 'UE_5.6'}, {InstallLocation: 'E:\\x', AppName: 'Fortnite'}]}); }});
  assert.deepEqual(got.map(g => [g.exe, g.version]), [[exe, '5.6']]);
  const space = await driveSpace({drives: ['C:\\', 'D:\\', 'Q:\\'], statfs: async d => { if (d === 'Q:\\') throw Error('no'); return {bavail: d === 'C:\\' ? 20 * 2 ** 18 : 300 * 2 ** 18, bsize: 4096}; }});
  assert.deepEqual(space, [{drive: 'C:\\', freeGb: 20}, {drive: 'D:\\', freeGb: 300}]);
});

test('cài đặt trong app: báo chưa có Unreal, mở Launcher hoặc trang tải của Epic, nút và lệnh có trong giao diện', async () => {
  const {createUnrealSetup, EPIC_DOWNLOAD, EPIC_UE} = require('../src/life-unreal-setup.cjs');
  const opened = [];
  let hasLauncher = false;
  const setup = createUnrealSetup({getSettings: () => ({}), save: async () => {}, notify: () => {}, shell: {openExternal: async u => { opened.push(u); }}, dialog: {}, getMain: () => null,
    deps: {env: {}, drives: [], exists: p => hasLauncher && /EpicGamesLauncher\.exe$/.test(p), readdir: async () => [], readFile: async () => { throw Error('none'); }, statfs: async () => ({bavail: 0, bsize: 0})}});
  const c = await setup.handlers.lifeUnrealCheck();
  assert.equal(c.use, null); assert.equal(c.found.length, 0); assert.equal(c.launcher, false); assert.equal(c.need, 100);
  await setup.handlers.lifeUnrealOpenEpic();
  hasLauncher = true;
  await setup.handlers.lifeUnrealOpenEpic();
  assert.deepEqual(opened, [EPIC_DOWNLOAD, EPIC_UE]);
  await assert.rejects(setup.handlers.lifeUnrealPrepare(), /Unreal Engine 5/);
  const rd = f => fs.readFileSync(path.join(__dirname, '..', 'src', f), 'utf8').replace(/\r\n/g, '\n');   // Windows CI lấy mã với xuống dòng CRLF
  for (const id of ['lifeUnrealBox', 'lifeUnrealLogBox', 'lifeUnrealLog', 'lifeUnrealEpic', 'lifeUnrealRecheck', 'lifeUnrealChoose', 'lifeUnrealPrepare', 'lifeUnrealStop']) assert.match(rd('index.html'), new RegExp(`id="${id}"`));
  for (const name of ['lifeUnrealCheck', 'lifeUnrealOpenEpic', 'lifeUnrealChoose', 'lifeUnrealPrepare', 'lifeUnrealStop']) assert.match(rd('preload.cjs'), new RegExp(`'${name}'`));
  assert.match(rd('main.cjs'), /\.\.\.unrealSetup\.handlers/);
  assert.match(rd('life-unreal-ue.py'), /built = \[build_warm\(\)\] if JOB\.get\('warm'\) else \[\]/);
});

test('tìm Unreal 5.9 đã cài xong, bỏ qua 5.8 cài dở; nhận cả thư mục ở gốc ổ, registry, Build.version; chọn thư mục thủ công', async () => {
  const {scanUnreal, findUnreal, unrealFromFolder} = require('../src/life-unreal.cjs');
  const exeOf = r => path.join(r, 'Engine', 'Binaries', 'Win64', 'UnrealEditor-Cmd.exe');
  const pf = path.join('C:\\Program Files', 'Epic Games');
  const ue59 = path.join(pf, 'UE_5.9'), ue58 = path.join(pf, 'UE_5.8'), odd = path.join('E:\\', 'Tools', 'MyUnreal'), root57 = path.join('D:\\', 'UE_5.7');
  const files = new Set([exeOf(ue59), exeOf(odd), exeOf(root57)]);
  const dirs = {[pf]: ['UE_5.8', 'UE_5.9', 'Launcher'], ['D:\\']: ['UE_5.7', 'Games'], [path.join('D:\\', 'Games')]: ['Steam']};
  const manifests = path.join('C:\\ProgramData', 'Epic', 'EpicGamesLauncher', 'Data', 'Manifests');
  dirs[manifests] = ['A1.item'];
  const deps = {env: {ProgramData: 'C:\\ProgramData', ProgramFiles: 'C:\\Program Files'}, drives: ['D:\\'], exists: p => files.has(p) || p === odd || p === ue58,
    readdir: async d => { if (dirs[d]) return dirs[d]; throw Error('no'); },
    readFile: async f => {
      if (f === path.join(manifests, 'A1.item')) return JSON.stringify({AppName: 'UE_5.8', InstallLocation: ue58, bIsIncompleteInstall: true});
      if (f === path.join(odd, 'Engine', 'Build', 'Build.version')) return JSON.stringify({MajorVersion: 5, MinorVersion: 5});
      throw Error('none');
    },
    reg: async () => `\r\nHKEY_LOCAL_MACHINE\\SOFTWARE\\EpicGames\\Unreal Engine\\5.5\r\n    InstalledDirectory    REG_SZ    ${odd}\r\n`};
  const s = await scanUnreal(deps);
  assert.deepEqual(s.installed.map(i => i.version), ['5.9', '5.7', '5.5']);
  assert.deepEqual(s.pending.map(p => [p.root, p.version]), [[ue58, '5.8']]);
  assert.equal((await findUnreal('', deps)).version, '5.9');
  assert.equal((await findUnreal('C:\\gone\\UnrealEditor-Cmd.exe', deps)).version, '5.9', 'đường dẫn cũ đã mất thì tự tìm lại');
  const only58 = {...deps, exists: p => p === ue58, reg: async () => ''};
  await assert.rejects(findUnreal('', only58), /đang tải dở/);
  assert.equal((await unrealFromFolder(path.join(ue59, 'Engine'), deps)).exe, exeOf(ue59));
  assert.equal((await unrealFromFolder(pf, deps)).exe, exeOf(ue59));
  await assert.rejects(unrealFromFolder(ue58, deps), /đang tải dở/);
  assert.equal((await unrealFromFolder(path.join(ue59, 'Engine', 'Binaries', 'Win64'), deps)).exe, exeOf(ue59), 'chọn thư mục Win64');
  assert.equal((await unrealFromFolder(exeOf(ue59), deps)).exe, exeOf(ue59), 'chọn thẳng tệp exe');
  assert.ok(s.log.some(l => /Dùng được: Unreal 5\.9/.test(l)) && s.log.some(l => /Chưa cài xong: .*UE_5\.8/.test(l)) && s.log.some(l => /Registry: Unreal 5\.5/.test(l)), s.log.join('\n'));
  // chỉ có UnrealEditor.exe (không có -Cmd): vẫn dùng được
  const ed = path.join(ue59, 'Engine', 'Binaries', 'Win64', 'UnrealEditor.exe');
  const s2 = await scanUnreal({...deps, exists: p => p === ed, reg: async () => ''});
  assert.deepEqual(s2.installed.map(i => [i.exe, i.version]), [[ed, '5.9']]);
});

test('chuẩn bị Unreal: đọc log ra số shader còn lại, khung mẫu đã vẽ và dòng đang làm', () => {
  const {ueProgress} = require('../src/life-unreal.cjs');
  const p = {};
  ueProgress('[2026.12.13-12.00.01:000][  0]LogInit: Display: Engine is initialized. Leaving FEngineLoop::Init()', p);
  assert.equal(p.started, true);
  ueProgress('[2026.12.13-12.00.02:000][  0]LogShaderCompilers: Display: Shaders left to compile 2,400', p);
  ueProgress('LogShaderCompilers: Display: Waiting for 600 shaders to finish...', p);
  assert.equal(p.left, 600); assert.equal(p.most, 2400);
  ueProgress('LogMovieRenderPipeline: Display: [MuseWarm] Frame 3/8 rendered', p);
  assert.equal(p.frame, 3); assert.equal(p.frames, 8);
  assert.match(p.last, /^LogMovieRenderPipeline: Display/);
  const fs2 = require('node:fs'), rd = f => fs2.readFileSync(path.join(__dirname, '..', 'src', f), 'utf8').replace(/\r\n/g, '\n');
  assert.match(rd('index.html'), /id="lifeUnrealProgress"/); assert.match(rd('index.html'), /id="lifeUnrealLast"/);
  assert.doesNotMatch(rd('index.html').match(/<div id="lifeUnrealBox"[\s\S]*?<\/div>/)[0], /style="/, 'CSP không cho style nội dòng');
});

test('Unreal thoát sớm: báo dòng lỗi thật (bỏ dòng tắt Python), mã thoát, lệnh và chỗ lưu log', () => {
  const {explainUe} = require('../src/life-unreal.cjs');
  const tail = ['[2026.12.13-12.16.29:000][ 50]LogMovieRenderPipeline: Error: Could not load manifest file',
    ...Array.from({length: 12}, (_, i) => `[2026.12.13-12.16.30:177][ 58]LogPython: Python Content Module 'M${i}' unloading (interpreter shutdown)`)].join('\n');
  const msg = explainUe({code: 1, tail}, {exe: 'C:\\UE\\UnrealEditor-Cmd.exe', args: ['C:\\P\\MuseUnreal.uproject', '-game'], logFile: 'C:\\P\\Saved\\x.log'});
  assert.match(msg, /^LogMovieRenderPipeline: Error: Could not load manifest file/);
  assert.doesNotMatch(msg, /unloading/);
  assert.match(msg, /Mã thoát của Unreal: 1/); assert.match(msg, /Lệnh: C:\\UE\\UnrealEditor-Cmd\.exe/); assert.match(msg, /Log đầy đủ: C:\\P\\Saved\\x\.log/);
});

test('Movie Render Queue ghi ảnh đuôi .jpeg: Muse nhận cả .jpg và .jpeg; app hiện số bản build', () => {
  const src = fs.readFileSync(path.join(__dirname, '..', 'src', 'life-unreal.cjs'), 'utf8');
  assert.match(src, /const FRAME_EXT = \['\.jpg', '\.jpeg'\]/);
  assert.match(src, /\/\\\.jpe\?g\$\/i\.test\(f\)/);
  assert.match(fs.readFileSync(path.join(__dirname, '..', 'src', 'index.html'), 'utf8'), /id="lifeUnrealBuild"/);
});

test('lỗi Unreal: nút sao chép lỗi kèm toàn bộ log và mở thư mục log', async () => {
  const {createUnrealSetup} = require('../src/life-unreal-setup.cjs');
  let copied = '', opened = '';
  const setup = createUnrealSetup({getSettings: () => ({}), save: async () => {}, notify: () => {}, clipboard: {writeText: t => { copied = t; }},
    shell: {showItemInFolder: () => {}, openPath: async p => { opened = p; return ''; }}, dialog: {}, getMain: () => null, deps: {}});
  const r = await setup.handlers.lifeUnrealCopyLog();
  assert.equal(r.file, ''); assert.match(copied, /^Muse - log Unreal/);
  await setup.handlers.lifeUnrealOpenLog();
  assert.match(opened, /MuseUnreal.Saved$/);
  const rd = f => fs.readFileSync(path.join(__dirname, '..', 'src', f), 'utf8').replace(/\r\n/g, '\n');   // Windows CI lấy mã với xuống dòng CRLF
  for (const name of ['lifeUnrealCopyLog', 'lifeUnrealOpenLog']) assert.match(rd('preload.cjs'), new RegExp(`'${name}'`));
  for (const id of ['lifeUnrealCopyLog', 'lifeUnrealOpenLog']) assert.match(rd('index.html'), new RegExp(`id="${id}"`));
  assert.match(rd('life-unreal-setup.cjs'), /Log đầy đủ: \(\.\+\?\)/);
  assert.match(rd('main.cjs'), /createUnrealSetup\(\{[^}]*clipboard/);
});

test('Unreal: ô Số luồng vẽ khoá và ghi rõ 1 luồng', () => {
  const ui = require('fs').readFileSync(require('path').join(__dirname, '..', 'src', 'life-ui.js'), 'utf8');
  const html = require('fs').readFileSync(require('path').join(__dirname, '..', 'src', 'index.html'), 'utf8');
  assert.match(ui, /\$\('lifeWorkers'\)\.disabled = on/);
  assert.match(html, /id="lifeWorkersNote"[^>]*hidden>Unreal luôn vẽ 1 luồng/);
});

test('ô video đang dựng bằng Unreal: tệp log từng bước, nút Sao chép log / Mở thư mục log chỉ nhận log trong dự án', async () => {
  const {createUnrealSetup} = require('../src/life-unreal-setup.cjs');
  const os = require('node:os');
  const proj = fs.mkdtempSync(path.join(os.tmpdir(), 'muse-ue-log-'));
  const logs = path.join(proj, 'Saved', 'MuseLogs');
  fs.mkdirSync(logs, {recursive: true});
  const file = path.join(logs, 'R1-buoc1.log');
  fs.writeFileSync(file, 'dong log unreal\n');
  const outside = path.join(proj, 'bi-mat.log');
  fs.writeFileSync(outside, 'khong duoc doc\n');
  let copied = '';
  const shown = [];
  const setup = createUnrealSetup({getSettings: () => ({lifeUnrealProject: proj}), save: async () => {}, notify: () => {}, clipboard: {writeText: t => { copied = t; }},
    shell: {showItemInFolder: f => shown.push(f), openPath: async f => { shown.push(f); }}, dialog: {}, getMain: () => null, deps: {}});
  try {
    const r = await setup.handlers.lifeUnrealCopyLog({file, note: 'Unreal bước 2/3'});
    assert.equal(r.file, file);
    assert.match(copied, /Unreal bước 2\/3/); assert.match(copied, /dong log unreal/);
    await setup.handlers.lifeUnrealCopyLog({file: outside});
    assert.doesNotMatch(copied, /khong duoc doc/);
    await setup.handlers.lifeUnrealCopyLog({file: path.join(logs, '..', '..', 'bi-mat.log')});
    assert.doesNotMatch(copied, /khong duoc doc/);
    await setup.handlers.lifeUnrealOpenLog({file});
    assert.deepEqual(shown, [file]);
  } finally { fs.rmSync(proj, {recursive: true, force: true}); }
  const rd = f => fs.readFileSync(path.join(__dirname, '..', 'src', f), 'utf8').replace(/\r\n/g, '\n');   // Windows CI lấy mã với xuống dòng CRLF
  assert.match(rd('life-service.cjs'), /info\.log\) \{ state\.ueLog = info\.log/);
  assert.match(rd('life-ui.js'), /const ueLog = mine && build\.ueLog;/);
  assert.match(rd('life-ui.js'), /call\('lifeUnrealCopyLog', \{ file: ueLog/);
  assert.match(rd('life-unreal.cjs'), /có thể đang treo/);
  assert.ok(rd('life-unreal.cjs').includes('xong ${sceneDone}/${sceneAll} cảnh'));
  assert.ok(rd('life-unreal.cjs').includes('Unreal nhập cảnh ${ueScene}/${sceneAll}'));
  assert.match(rd('life-ui.js'), /!build\.done && Number\.isFinite\(build\.stagePct\)/);
});

test('người phải có khung xương: Blender báo nhân vật không xương thì dừng hẳn, không chạy Unreal; mọi vai dùng người MakeHuman khi xuất Unreal', async () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'ue-bone-'));
  const proj = path.join(dir, 'proj');
  const timeline = {total: 1, W: 1280, H: 720, scenes: [{t0: 0, t1: 1}]};
  const ran = [];
  const launch = (exe, args) => {
    const child = new EventEmitter();
    child.stdout = new PassThrough(); child.stderr = new PassThrough();
    child.pid = 900; child.exitCode = null; child.signalCode = null; child.kill = () => {};
    ran.push(exe);
    setImmediate(() => {
      child.stdout.write('HUM_FAIL thiếu bộ người\nRuntimeError: UE_NO_SKELETON cảnh 0: nhân vật bero không có khung xương (người khối).\n');
      child.stdout.end(); child.stderr.end(); child.exitCode = 1; child.emit('close', 1);
    });
    return child;
  };
  try {
    const frames = createUnrealFrames(() => ({lifeUnrealProject: proj}), {resolveBlender: async () => 'blender', resolveUnreal: async () => ({exe: 'ue', version: '5.9'}), launch});
    await assert.rejects(frames({timeline, fps: 3, dir, onFrame: async () => {}}), /không có khung xương, Muse dừng trước khi đưa sang Unreal\. cảnh 0: nhân vật bero/);
    assert.deepEqual(ran, ['blender']);
  } finally { fs.rmSync(dir, {recursive: true, force: true}); }
  const rd = f => fs.readFileSync(path.join(__dirname, '..', 'src', f), 'utf8').replace(/\r\n/g, '\n');   // Windows CI lấy mã với xuống dòng CRLF
  // Python: xuất Unreal mà có người không xương thì báo lỗi; người MakeHuman cho mọi vai khi xuất Unreal (không chỉ lính)
  assert.match(rd('life-unreal.py'), /bare = \[getattr\(o, 'id', '\?'\) for o in actors if o not in hum\]\n    if bare:\n        raise RuntimeError\('UE_NO_SKELETON/);
  assert.match(rd('life-blender.py'), /if HUM_OK and sc\['actors'\] and \(T\.get\('unrealExport'\) or \(ENV_OK and FIN\)\):/);
  assert.doesNotMatch(rd('life-blender.py'), /all\(r\.get\('role'\)[^\n]*WAR_ROLES[^\n]*\n\s*a=\[HumanActor/);
  // vật liệu: nướng ảnh vân, ảnh theo toạ độ thế giới đổi sang UV hộp, không còn làm phẳng thành màu trắng
  assert.match(rd('life-unreal.py'), /def prep_materials\(objs\):/);
  assert.match(rd('life-unreal.py'), /prep_materials\(env\)/);
  assert.match(rd('life-unreal.py'), /box_uv\(me\)/);
  assert.doesNotMatch(rd('life-unreal.py'), /_flatten_materials\(/);
  // đồ cầm tay chưa từng hiện thì không đưa sang Unreal
  assert.match(rd('life-unreal.py'), /if p\.name not in seen:/);
});

test('Unreal: lính nền có khung xương và cử động, xe/chim chuyển động, lửa khói nổ; mỗi góc máy một máy quay; hậu kỳ không nhoè, không viền tối', () => {
  const rd = f => fs.readFileSync(path.join(__dirname, '..', 'src', f), 'utf8').replace(/\r\n/g, '\n');   // Windows CI lấy mã với xuống dòng CRLF
  const py = rd('life-unreal.py'), ue = rd('life-unreal-ue.py'), bat = rd('life-battle.py');
  // Blender: lính nền ghi động tác từng khung, dựng người mẫu có khung xương, vật chuyển động và hiệu ứng tách khỏi cảnh tĩnh
  assert.match(bat, /s\.ckey = \(side, era, vi, group\)/);
  assert.match(bat, /s\.ckey = \(side, era, vi, 'sapper'\)/);
  assert.match(py, /def _crowd_template\(key, clips\):/);
  assert.match(py, /def _crowd_segs\(samples, offs\):/);
  assert.match(py, /'crowd': crowd_out, 'movers': movers_out, 'fx': fx_out, 'flash': flash/);
  assert.match(py, /def _moving\(root, track, tpos, frames, skip, shown\):/);
  assert.match(py, /_nudge\(me, /);
  // Unreal: nhập người mẫu một lần, đoạn hoạt ảnh theo shot.json; vật chuyển động; khối hiệu ứng; đèn chớp nổ
  assert.match(ue, /for c in shot\.get\('crowd'\) or \(\):/);
  assert.match(ue, /setp\(p, 'start_frame_offset', unreal\.FrameNumber/);
  assert.match(ue, /for mv_ in shot\.get\('movers'\) or \(\):/);
  assert.match(ue, /for e in shot\.get\('fx'\) or \(\):/);
  assert.match(ue, /if shot\.get\('flash'\):/);
  // máy quay: cắt cảnh theo góc máy, mỗi góc một máy quay; hậu kỳ
  assert.match(ue, /starts = shot_cuts\(cams\) if shot\.get\('W'\) else \[0\]/);
  for (const k of ['motion_blur_amount', 'vignette_intensity', 'auto_exposure_speed_up']) assert.ok(ue.includes(`('${k}', `), k);
  assert.match(ue, /fog_density', max\(\.004, min\(\.04/);
  assert.match(ue, /BLEND_MASKED/);
  // máy quay qua vai lùi xa hơn (không nằm trong vai)
  assert.match(rd('life-blender.py'), /pov_cam=\(e-dv\*1\.05\+sd/);
});

test('mũ không che mặt: bỏ thanh che mũi, không dùng mũ Corinth kín mặt hay mũ trụ', () => {
  const rd = f => fs.readFileSync(path.join(__dirname, '..', 'src', f), 'utf8').replace(/\r\n/g, '\n');   // Windows CI lấy mã với xuống dòng CRLF
  const hum = rd('life-human.py'), gear = rd('life-gear.py');
  // mũ hiệp sĩ có sẵn: thanh che mũi dồn lên vành mũ
  assert.match(hum, /def _open_face\(o, eyes\):/);
  assert.match(hum, /if part == 'helmet_medieval' and eyes_o is not None:\s*\n\s*_open_face\(o, eyes_o\)/);
  assert.doesNotMatch(hum, /helmet = 'helmet_ancient'/);
  assert.doesNotMatch(hum, /'ancient': 'helmet_ancient'/);
  // mũ dựng riêng: không còn thanh dọc giữa mặt, không bộ nào chọn mũ trụ kín mặt
  const body = s => gear.slice(gear.indexOf(`style == '${s}'`), gear.indexOf('elif style', gear.indexOf(`style == '${s}'`) + 10));
  for (const s of ['corinthian', 'nasal']) assert.doesNotMatch(body(s), /_obox\(bm, \(0, c\[1\]/, s);
  assert.doesNotMatch(gear, /\('greathelm', '8A8E92'/);
});

test('blender.exe tự chọn (vd Live3D.exe) được chờ lâu hơn khi hỏi phiên bản', () => {
  const src = fs.readFileSync(path.join(__dirname, '..', 'src', 'life-blender.cjs'), 'utf8');
  assert.match(src, /\['--version'\],\{timeout:configured\?30000:6500/);
});
