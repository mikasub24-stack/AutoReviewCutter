'use strict';
const test = require('node:test'), assert = require('node:assert/strict'), fs = require('node:fs'), path = require('node:path');
const T = require('../src/tips-service.cjs');
const root = path.join(__dirname, '..', 'tips');

test('Video mẹo: bộ 10 mẹo thợ mộc đi kèm đủ code cảnh, tay, chữ, lời đọc, ảnh mẫu bìa và chữ đăng YouTube', async () => {
  const packs = await T.listPacks(root), p = packs.find(x => x.id === 'woodworking-1');
  assert.ok(p, 'có bộ woodworking-1');
  assert.equal(p.tips.length, 10);
  for (const f of ['engine/farm.py', 'engine/shorts.py', 'engine/audio.py', 'engine/assemble.py', 'engine/info.py', 'engine/renderer.cpp', 'assets/hand/base.obj', 'assets/scan/male_tex_padded.png',
    'fonts/Inter-Bold.otf', 'fonts/InterDisplay-Black.otf', 'thumbs/16x9/prompts.txt', 'thumbs/9x16/prompts.txt', 'text/long-upload-text.txt', 'text/shorts-upload-text.txt', 'CREDITS.txt'])
    assert.ok(fs.existsSync(path.join(p.dir, f)), f);
  assert.ok(fs.readdirSync(path.join(p.dir, 'vo')).filter(f => f.endsWith('.wav')).length >= 100, 'lời đọc có sẵn');
  assert.match(fs.readFileSync(path.join(p.dir, 'text/long-upload-text.txt'), 'utf8'), /Lassi Kaukonen.*CC BY/);
  for (const f of ['engine/tipgen.py', 'engine/still.py', 'fonts/LICENSE.txt']) assert.ok(fs.existsSync(path.join(p.dir, f)), f);
  for (const t of p.tips) assert.ok(fs.existsSync(path.join(p.dir, 'engine', t.id + '.py')), t.id);
});

test('Video mẹo: code cảnh không còn đường dẫn của máy dựng thử, bộ vẽ nạp render.dll trên Windows', () => {
  const dir = path.join(root, 'woodworking-1', 'engine');
  for (const f of fs.readdirSync(dir).filter(f => f.endsWith('.py'))) assert.doesNotMatch(fs.readFileSync(path.join(dir, f), 'utf8'), /\/home\/user|\/mnt\/project-files|\/usr\/share\/fonts/, f);
  assert.match(fs.readFileSync(path.join(dir, 'scene.py'), 'utf8'), /"render\.dll" if os\.name == "nt" else "librender\.so"/);
});

test('Video mẹo: đọc tiến độ của farm.py', () => {
  assert.deepEqual(T.farmDone('chunk tip03 4  240 frames  510s  (1200/27129, 12 min elapsed)'), { done: 1200, total: 27129 });
  assert.equal(T.farmDone('plan tip01 3196 frames'), null);
  assert.ok(T.defaultWorkers() >= 1);
});

test('Video mẹo: giờ còn lại tính theo tốc độ gần đây, không bị thổi lên lúc mới chạy hay khi làm tiếp', () => {
  let t = 0;
  const eta = T.makeEta(() => t);
  t = 5000; assert.equal(eta(3000, 25000), '');           // lúc đầu: khúc cũ được đếm dồn, chưa tính
  t = 20000; assert.equal(eta(3000, 25000), '');
  t = 80000; assert.match(eta(3120, 25000), /còn khoảng 182 phút \(xong lúc \d\d:\d\d\)/);   // 2 khung/giây, còn 21880 khung
  assert.equal(eta(25000, 25000), '');
});

test('nối dây: tab «Mẹo mộc 3D» một nút, Mộc dùng bộ vẽ hôm qua (vmeo*), Lát gạch dùng cảnh 3D, đóng gói bộ vẽ trong bản cài Windows', () => {
  const src = f => fs.readFileSync(path.join(__dirname, '..', f), 'utf8');
  const html = src('src/index.html'), ui = src('src/tips-ui.js'), main = src('src/main.cjs'), pre = src('src/preload.cjs'), r = src('src/renderer.js');
  assert.match(html, /id="navTips"/); assert.doesNotMatch(html, /navVmeo|vmeoPanel|vmeo-ui\.js/); assert.match(html, /<script src="tips-ui\.js"><\/script>/);
  assert.match(html, /<option value="wood" selected>/); assert.match(html, /<option value="tile">/);
  for (const h of ['vmeoMuse', 'vmeoCancel', 'vmeoReveal', 'vmeoThumbs']) { assert.match(main, new RegExp(`${h}: async`), h); assert.match(pre, new RegExp(`'${h}'`), h); assert.match(ui, new RegExp(`'${h}'`), h); }
  assert.match(ui, /call\('tipsMake'/);
  assert.match(r, /saved==='vmeo'\)mode='tips'/);
  assert.match(src('tools/build-installer.cjs'), /from:'tips',to:'tips'/);
  assert.match(fs.readFileSync(path.join(__dirname, '..', '..', '.github', 'workflows', 'muse-unreal-thu.yml'), 'utf8'), /render\.dll/);
});

test('Video mẹo: số tiến trình vẽ theo RAM trống; hết RAM thì vẽ tiếp với một nửa số tiến trình', async () => {
  const GB = 1024 ** 3;
  assert.equal(T.defaultWorkers({ cpus: 32, free: 6 * GB }), 4);
  assert.equal(T.defaultWorkers({ cpus: 32, free: 1 * GB }), 1);
  assert.equal(T.defaultWorkers({ cpus: 4, free: 64 * GB }), 3);
  assert.equal(T.defaultWorkers({ cpus: 64, free: 64 * GB }), 12);
  assert.equal(T.isOutOfMemory(Error('numpy._core._exceptions._ArrayMemoryError: Unable to allocate 5.33 MiB for an array')), true);
  assert.equal(T.isOutOfMemory(Error('mã 1')), false);
  const os = require('node:os'), { EventEmitter } = require('node:events');
  const out = fs.mkdtempSync(path.join(os.tmpdir(), 'vmeo-')), calls = [];
  const spawnImpl = (cmd, args) => {
    const p = new EventEmitter(); p.stdout = new EventEmitter(); p.stderr = new EventEmitter(); p.pid = 1; p.kill = () => {};
    const script = path.basename(args[2]); calls.push([script, ...args.slice(3)]);
    setImmediate(() => {
      let code = 0;
      if (script === 'info.py') p.stdout.emit('data', Buffer.from(JSON.stringify({ fps: 30, chunk: 240, segs: [['hook', 10]] }) + '\n'));
      if (script === 'farm.py' && calls.filter(c => c[0] === 'farm.py').length === 1) { p.stderr.emit('data', Buffer.from('numpy._core._exceptions._ArrayMemoryError: Unable to allocate 5.33 MiB for an array with shape (155232, 3, 3)\n')); code = 1; }
      if (script === 'audio.py') fs.writeFileSync(args[3], '');
      if (script === 'assemble.py') fs.writeFileSync(args[5], '');
      p.emit('close', code);
    });
    return p;
  };
  const svc = T.createTipsService({ getSettings: () => ({ output: out, tipsPython: process.execPath }), spawnImpl });
  const r = await svc.make({ pack: 'woodworking-1', long: true, shorts: [], workers: 8 });
  assert.deepEqual(calls.filter(c => c[0] === 'farm.py').map(c => c[2]), ['8', '4']);
  assert.ok(r.long && fs.existsSync(r.long));
  fs.rmSync(out, { recursive: true, force: true });
});

test('Video mẹo: bộ vẽ đổi thì khúc cũ bị bỏ để vẽ lại, không đổi thì làm tiếp; lời đọc giữ nguyên', async () => {
  const fs = require('node:fs'), path = require('node:path'), os = require('node:os');
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'muse-sig-')), engine = path.join(root, 'engine'), work = path.join(root, 'work');
  fs.mkdirSync(engine); fs.mkdirSync(path.join(work, 'chunks'), { recursive: true }); fs.mkdirSync(path.join(work, 'vo'));
  fs.writeFileSync(path.join(engine, 'a.py'), '1');
  fs.writeFileSync(path.join(work, 'chunks', 'c.mp4'), 'x'); fs.writeFileSync(path.join(work, 'mix.wav'), 'x'); fs.writeFileSync(path.join(work, 'vo', 'v.wav'), 'x');
  assert.equal(await T.freshChunks(work, engine), true);                     // khúc của bản cũ (chưa có dấu bộ vẽ)
  assert.equal(fs.existsSync(path.join(work, 'chunks')), false);
  assert.equal(fs.existsSync(path.join(work, 'mix.wav')), false);
  assert.equal(fs.existsSync(path.join(work, 'vo', 'v.wav')), true);
  fs.mkdirSync(path.join(work, 'chunks')); fs.writeFileSync(path.join(work, 'chunks', 'd.mp4'), 'x');
  assert.equal(await T.freshChunks(work, engine), false);                    // cùng bộ vẽ: giữ khúc đã vẽ
  assert.equal(fs.existsSync(path.join(work, 'chunks', 'd.mp4')), true);
  fs.writeFileSync(path.join(engine, 'a.py'), '2');
  assert.equal(await T.freshChunks(work, engine), true);
  assert.equal(fs.existsSync(path.join(work, 'chunks')), false);
  fs.rmSync(root, { recursive: true, force: true });
});

test('video Muse mới đọc các video đã làm trong thư mục: mẹo, ca sửa, câu mở đầu', async () => {
  const os = require('node:os');
  const output = fs.mkdtempSync(path.join(os.tmpdir(), 'muse-hist-'));
  const dir = path.join(output, 'VideoMeo', '10-fixes-202612310622');
  fs.mkdirSync(dir, { recursive: true });
  fs.writeFileSync(path.join(dir, 'outline.json'), JSON.stringify({ genre: 'plumbing', title: '10 Fixes', hook: ['Stop the leak.'], tips: [{ title: 'Unclog a Sink Trap', repair: 'trap' }, { title: 'Paper Wrap Square Cut' }] }));
  let got;
  const svc = T.createTipsService({ getSettings: () => ({ output }), resourcesPath: path.join(__dirname, '..'), writeTips: async ({ options }) => { got = options; throw Error('dừng ở đây'); } });
  await svc.makeMuse({ options: { genre: 'plumbing', count: 10, avoid: ['Old Title'] } }).catch(() => {});
  assert.deepEqual(got.avoid, ['Old Title', 'Unclog a Sink Trap', 'Paper Wrap Square Cut']);
  assert.deepEqual(got.usedCases, ['trap']);
  assert.deepEqual(got.past, ['10 Fixes — Stop the leak.']);
  assert.equal(got.round, 1);
  assert.equal(got.look, 1);
  const look = fs.readFileSync(path.join(__dirname, '..', 'tips', 'woodworking-1', 'engine', 'look.py'), 'utf8');
  assert.equal((look.match(/dict\(bench=/g) || []).length, 5);
  fs.rmSync(output, { recursive: true, force: true });
});
