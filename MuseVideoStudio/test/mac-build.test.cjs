const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const root = path.join(__dirname, '..');
const pkg = require('../package.json');
const read = file => fs.readFileSync(path.join(root, file), 'utf8');

test('cấu hình đóng gói macOS: dmg + zip cho chip M và Intel, ffmpeg đi kèm theo kiến trúc, không ký bằng Apple ID', () => {
  const mac = pkg.build.mac;
  const targets = Object.fromEntries(mac.target.map(t => [t.target, t.arch]));
  assert.deepEqual(targets.dmg.sort(), ['arm64', 'x64']);
  assert.deepEqual(targets.zip.sort(), ['arm64', 'x64']);
  assert.equal(mac.identity, null, 'không có chứng chỉ Apple: ký ad-hoc trong afterPack');
  assert.match(mac.artifactName, /\$\{version\}-Mac-\$\{arch\}\.\$\{ext\}$/);
  assert.ok(mac.extraResources.some(r => r.from === 'build/ffmpeg/${arch}' && r.to === 'ffmpeg' && r.filter.includes('ffmpeg') && r.filter.includes('ffprobe')));
  assert.ok(fs.existsSync(path.join(root, mac.icon)));
  assert.equal(pkg.build.afterPack, 'tools/mac-after-pack.cjs');
  assert.equal(pkg.build.win.target, 'nsis', 'bản Windows là bộ cài nsis (đã đổi từ portable)');
  assert.match(pkg.scripts['dist:mac'], /--mac dmg zip --arm64 --x64/);
  assert.ok(pkg.build.files.includes('src/**/*'));
});

test('afterPack macOS: ký ad-hoc ffmpeg/ffprobe trước rồi cả app, rồi kiểm tra; nền khác thì không làm gì', async () => {
  const hook = require('../tools/mac-after-pack.cjs');
  const calls = [];
  const n = hook.signApp('/o/Muse Video Studio.app', { run: (f, a) => calls.push([f, ...a]), exists: f => !/ffprobe$/.test(f), chmod: () => {} });
  assert.equal(n, 1);
  assert.deepEqual(calls.map(c => c.slice(0, 4).join(' ')), ['codesign --force --sign -', 'codesign --force --deep --sign', 'codesign --verify --deep --strict']);
  assert.ok(calls[0].at(-1).replace(/\\/g, '/').endsWith('Resources/ffmpeg/ffmpeg'));
  assert.ok(calls[1].at(-1).endsWith('.app'));
  await hook.default({ electronPlatformName: 'win32', appOutDir: '/x', packager: { appInfo: { productFilename: 'X' } } });
});

test('tải ffmpeg cho Mac: kiểm SHA-256 từng tệp, cả hai kiến trúc; workflow dựng, chạy thử app và đăng lên cùng bản phát hành', () => {
  const fetch = read('tools/fetch-mac-ffmpeg.sh');
  for (const key of ['ffmpeg-arm64', 'ffprobe-arm64', 'ffmpeg-x64', 'ffprobe-x64']) assert.match(fetch, new RegExp(`${key}\\) echo [0-9a-f]{64} ;;`));
  assert.equal(/declare -A/.test(fetch), false, 'macOS dùng bash 3.2, không có mảng kết hợp');
  assert.match(fetch, /set -euo pipefail/);
  const flow = fs.readFileSync(path.join(root, '..', '.github', 'workflows', 'muse-mac.yml'), 'utf8');
  assert.match(flow, /runs-on: macos-/);
  assert.match(flow, /fetch-mac-ffmpeg\.sh/);
  assert.match(flow, /npm run dist:mac/);
  assert.match(flow, /test-mac-app\.cjs/);
  assert.match(flow, /muse-studio-v\$version/);
  assert.match(flow, /gh release upload/);
});

test('main.cjs: PATH Homebrew, menu macOS, ffmpeg mặc định và chữ hướng dẫn không còn «.exe»', () => {
  const main = read('src/main.cjs');
  assert.match(main, /hostPlatform==='darwin'\)process\.env\.PATH=macSupport\.augmentPath\(process\.env\.PATH,hostPlatform\)/);
  assert.match(main, /Menu\.setApplicationMenu\(hostPlatform==='darwin'\?Menu\.buildFromTemplate\(macSupport\.menuTemplate\(/);
  assert.match(main, /macSupport\.defaultFfmpeg\(\{platform:hostPlatform,resourcesPath:process\.resourcesPath\}\)/);
  assert.equal(/ffmpeg\.exe/.test(main), false);
  assert.equal(/ffmpeg\.exe/.test(read('src/index.html')), false);
});

test('window-all-closed: Windows thoát hẳn; trên Mac app vẫn thoát khi đóng cửa sổ cuối (giữ hành vi, không để tiến trình ngầm)', () => {
  assert.match(read('src/main.cjs'), /app\.on\('window-all-closed',\s*\(\)\s*=>\s*app\.quit\(\)\)/);
});
