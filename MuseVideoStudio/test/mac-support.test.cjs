const { test } = require('node:test');
const assert = require('node:assert/strict');
const mac = require('../src/mac-support.cjs');

test('PATH: app mở từ Finder thêm Homebrew và Python.org, không trùng lặp; hệ điều hành khác giữ nguyên', () => {
  const got = mac.augmentPath('/usr/bin:/bin', 'darwin').split(':');
  assert.deepEqual(got.slice(0, 5), mac.MAC_PATHS);
  assert.ok(got.includes('/usr/bin') && got.includes('/bin'));
  assert.equal(new Set(got).size, got.length);
  assert.equal(mac.augmentPath('/opt/homebrew/bin:/usr/bin', 'darwin').split(':').filter(x => x === '/opt/homebrew/bin').length, 1);
  assert.equal(mac.augmentPath('', 'darwin').split(':').includes('/usr/bin'), true, 'PATH rỗng vẫn có thư mục hệ thống');
  assert.equal(mac.augmentPath('C:\\a;C:\\b', 'win32'), 'C:\\a;C:\\b'.split(':').join(':'));
  assert.equal(mac.augmentPath('/usr/bin:/bin', 'linux'), '/usr/bin:/bin');
});

test('FFmpeg mặc định: bản đi kèm app trước, rồi Homebrew; cần cả ffprobe cùng thư mục; ngoài macOS thì bỏ qua', () => {
  const files = new Set(['/App/Resources/ffmpeg/ffmpeg', '/App/Resources/ffmpeg/ffprobe', '/opt/homebrew/bin/ffmpeg', '/opt/homebrew/bin/ffprobe']);
  const exists = f => files.has(f);
  assert.equal(mac.defaultFfmpeg({ platform: 'darwin', resourcesPath: '/App/Resources', exists }), '/App/Resources/ffmpeg/ffmpeg');
  files.delete('/App/Resources/ffmpeg/ffprobe');
  assert.equal(mac.defaultFfmpeg({ platform: 'darwin', resourcesPath: '/App/Resources', exists }), '/opt/homebrew/bin/ffmpeg', 'thiếu ffprobe thì không dùng bản đi kèm');
  files.delete('/opt/homebrew/bin/ffprobe'); files.add('/usr/local/bin/ffmpeg'); files.add('/usr/local/bin/ffprobe');
  assert.equal(mac.defaultFfmpeg({ platform: 'darwin', resourcesPath: '', exists }), '/usr/local/bin/ffmpeg');
  files.clear();
  assert.equal(mac.defaultFfmpeg({ platform: 'darwin', resourcesPath: '/App/Resources', exists }), '');
  assert.equal(mac.defaultFfmpeg({ platform: 'win32', resourcesPath: '/x', exists: () => true }), '');
});

test('menu macOS có Cmd+C / V / A / Z (vai trò Edit) và Quit; tên app lấy từ tham số', () => {
  const menu = mac.menuTemplate('Muse Video Studio');
  assert.equal(menu[0].label, 'Muse Video Studio');
  const roles = menu.flatMap(m => m.submenu.map(i => i.role)).filter(Boolean);
  for (const role of ['cut', 'copy', 'paste', 'selectAll', 'undo', 'redo', 'quit', 'minimize']) assert.ok(roles.includes(role), role);
});

test('danh sách giọng `say -v ?`: tên có khoảng trắng và ngoặc, bỏ dòng hỏng', () => {
  const text = [
    'Albert              en_US    # Hello! My name is Albert.',
    'Eddy (English (US)) en_US    # Hello! My name is Eddy.',
    'Linh                vi_VN    # Xin chào, tên tôi là Linh.',
    'Grandma (Spanish (Spain)) es_ES    # Hola',
    'dòng không đúng',
    ''
  ].join('\n');
  const got = mac.parseSayVoices(text);
  assert.deepEqual(got.map(v => v.name), ['Albert', 'Eddy (English (US))', 'Linh', 'Grandma (Spanish (Spain))']);
  assert.deepEqual(got.map(v => v.culture), ['en-US', 'en-US', 'vi-VN', 'es-ES']);
  assert.deepEqual(mac.parseSayVoices(''), []);
});
