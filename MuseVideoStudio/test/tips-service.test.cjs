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

test('nối dây: tab Video mẹo kiểu hôm qua có nút ở cột trái, bảng riêng, gọi đủ các việc, đóng gói bộ vẽ trong bản cài Windows', () => {
  const src = f => fs.readFileSync(path.join(__dirname, '..', f), 'utf8');
  const html = src('src/index.html'), ui = src('src/vmeo-ui.js'), main = src('src/main.cjs'), pre = src('src/preload.cjs'), r = src('src/renderer.js');
  assert.match(html, /id="navVmeo"/); assert.match(html, /id="vmeoPanel"/); assert.match(html, /<script src="vmeo-ui\.js"><\/script>/);
  for (const id of ['vmeoPack', 'vmeoWorkers', 'vmeoLong', 'vmeoList', 'vmeoStart', 'vmeoStop', 'vmeoOpen', 'vmeoStatus', 'vmeoProgress', 'vmeoThumbs', 'vmeoThumbKind', 'vmeoThumbStatus', 'vmeoOutput', 'vmeoAll', 'vmeoNone', 'vmeoMode', 'vmeoGenre', 'vmeoCount', 'vmeoUnits', 'vmeoTopic', 'vmeoMuseShorts', 'vmeoVoiceSetup', 'vmeoVoiceState', 'vmeoAgain', 'vmeoMuseBox', 'vmeoPackBox'])
    { assert.match(html, new RegExp(`id="${id}"`), id); assert.match(ui, new RegExp(`'${id}'`), id); }
  for (const h of ['vmeoPacks', 'vmeoMake', 'vmeoCancel', 'vmeoReveal', 'vmeoThumbs', 'vmeoMuse', 'vmeoSetupVoice']) { assert.match(main, new RegExp(`${h}: async`), h); assert.match(pre, new RegExp(`'${h}'`), h); }
  assert.match(r, /\['vmeo','vmeoUi'\]/); assert.match(r, /\$\('navVmeo'\)\.onclick=\(\)=>setMode\('vmeo'\)/);
  assert.match(src('tools/build-installer.cjs'), /from:'tips',to:'tips'/);
  assert.match(fs.readFileSync(path.join(__dirname, '..', '..', '.github', 'workflows', 'muse-unreal-thu.yml'), 'utf8'), /render\.dll/);
});
