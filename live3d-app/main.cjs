// Live3D: bộ dựng 3D thời gian thực thay Blender cho Muse.
// Giao thức giống Blender mà Muse đang gọi:  Live3D [...] -- <spec.json> <thư mục ra>
//   mỗi khung ghi <thư mục ra>/<7 chữ số>.jpg rồi in "MUSE_FRAME n"; xong in "MUSE_DONE".
// Chạy không tham số: mở cửa sổ xem trực tiếp (Mở kịch bản .json của Muse).
const fs = require('node:fs'), path = require('node:path'), http = require('node:http');
const out = s => { try { fs.writeSync(1, s + '\n'); } catch { } };
const argv = process.argv.slice(1);
if (argv.includes('--version')) { out('Blender 4.5.0 (Live3D thay Blender)'); process.exit(0); }
const dd = argv.indexOf('--');
const spec = dd >= 0 ? argv[dd + 1] : (argv.find(a => a.startsWith('--spec=')) || '').slice(7);
const outDir = dd >= 0 ? argv[dd + 2] : (argv.find(a => a.startsWith('--out=')) || '').slice(6);
const headless = !!(spec && outDir);
const { app, BrowserWindow, ipcMain, dialog } = require('electron');
if (headless) { /* Muse mở 2-4 Live3D cùng lúc: mỗi tiến trình một thư mục dữ liệu riêng, không giành nhau khóa bộ nhớ đệm GPU / ổ đĩa của Chromium */
  try { const os = require('node:os'), ud = path.join(os.tmpdir(), 'live3d-' + process.pid); fs.mkdirSync(ud, { recursive: true }); app.setPath('userData', ud); app.setPath('sessionData', ud); process.on('exit', () => { try { fs.rmSync(ud, { recursive: true, force: true }); } catch { } }); } catch { }
  app.commandLine.appendSwitch('disable-gpu-shader-disk-cache'); }
if (process.env.LIVE3D_SOFT === '1') { app.commandLine.appendSwitch('use-angle', 'swiftshader'); app.commandLine.appendSwitch('enable-unsafe-swiftshader'); }
app.commandLine.appendSwitch('ignore-gpu-blocklist'); app.commandLine.appendSwitch('enable-gpu-rasterization');
if (process.env.LIVE3D_SOFT === '1') { app.commandLine.appendSwitch('in-process-gpu'); app.commandLine.appendSwitch('disable-gpu-watchdog'); }
if (process.env.LIVE3D_NOSANDBOX === '1') app.commandLine.appendSwitch('no-sandbox');
app.disableHardwareAcceleration && process.env.LIVE3D_SOFT === '1' && false;
const WEB = path.join(__dirname, 'web');
const MIME = { '.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.glb': 'model/gltf-binary', '.hdr': 'application/octet-stream', '.jpg': 'image/jpeg', '.png': 'image/png' };
function serve() { return new Promise(res => { const s = http.createServer((q, r) => { const p = path.join(WEB, decodeURIComponent(q.url.split('?')[0]).replace(/\.\./g, '')); fs.readFile(p, (e, d) => { if (e) { r.writeHead(404); r.end(); } else { r.writeHead(200, { 'content-type': MIME[path.extname(p)] || 'application/octet-stream', 'cache-control': 'no-store' }); r.end(d); } }); }); s.listen(0, '127.0.0.1', () => res(s)); }); }
let timeline = null, only = null;
ipcMain.handle('spec', () => timeline);
ipcMain.on('log', (e, s) => { if (process.env.LIVE3D_DEBUG) console.error('[page]', s); });
let writing = Promise.resolve();
ipcMain.handle('frame', (e, n, b64) => { const f = path.join(outDir, String(n).padStart(7, '0') + '.jpg'); fs.writeFileSync(f + '.tmp', Buffer.from(b64, 'base64')); fs.renameSync(f + '.tmp', f); out('MUSE_FRAME ' + n); return true; });
app.whenReady().then(async () => {
  const srv = await serve(), port = srv.address().port; if (process.env.LIVE3D_DEBUG) require('electron').session.defaultSession.webRequest.onCompleted(d => { if (d.statusCode >= 400) console.error('[http]', d.statusCode, d.url); });
  if (headless) {
    const T = JSON.parse(fs.readFileSync(spec, 'utf8')); timeline = T; only = T.only || null; fs.mkdirSync(outDir, { recursive: true });
    const W = Math.max(64, Math.round(T.W || 1280)), H = Math.max(64, Math.round(T.H || 720)), fps = T.fps || 30;
    const win = new BrowserWindow({ show: false, width: W, height: H, useContentSize: true, webPreferences: { preload: path.join(__dirname, 'preload.cjs'), backgroundThrottling: false, contextIsolation: true } });
    const pageErr = []; win.webContents.on('console-message', (e, lv, msg) => { if (lv >= 3) pageErr.push(String(msg).slice(0, 200)); if (lv >= 2 || process.env.LIVE3D_DEBUG) console.error('[page]', msg.slice(0, 300)); });
    win.webContents.on('did-fail-load', (e, code, desc) => { console.error('Live3D: không mở được trang vẽ', code, desc); });
    app.on('child-process-gone', (e, d) => { if (d.type === 'GPU') console.error('Live3D: tiến trình card đồ họa dừng', d.reason, d.exitCode); });
    win.webContents.on('render-process-gone', (e, d) => { console.error('Live3D: trang vẽ bị dừng (' + d.reason + ', mã ' + d.exitCode + ')'); process.exit(3); });
    if (process.env.LIVE3D_SHOT) { win.show(); await win.loadURL(`http://127.0.0.1:${port}/story.html?w=${W}&h=${H}&scene=0&at=0.5`); await win.webContents.executeJavaScript('new Promise(r => { const t = setInterval(() => { if (window.__done) { clearInterval(t); r(); } }, 100); })'); const img = await win.webContents.capturePage(); fs.writeFileSync(process.env.LIVE3D_SHOT + '.page.png', img.toPNG()); const b = await win.webContents.executeJavaScript('window.__cap()'); fs.writeFileSync(process.env.LIVE3D_SHOT + '.cap.jpg', Buffer.from(b, 'base64')); app.exit(0); return; }
    await win.loadURL(`http://127.0.0.1:${port}/story.html?w=${W}&h=${H}${process.env.LIVE3D_QS || ''}`);
    try {
      /* chờ cảnh nạp xong, tối đa 3 phút; quá thì báo lỗi rõ ràng (kèm lỗi trang nếu có) thay vì treo im lặng không ra khung nào */
      const ok = await win.webContents.executeJavaScript('new Promise(r => { const t0 = Date.now(), t = setInterval(() => { if (window.__ready) { clearInterval(t); r(true); } else if (Date.now() - t0 > 180000) { clearInterval(t); r(false); } }, 100); })');
      if (!ok) throw new Error('cảnh chưa nạp xong sau 3 phút' + (pageErr.length ? ': ' + pageErr.slice(-3).join(' | ') : ''));
      if (process.env.LIVE3D_EVAL) await win.webContents.executeJavaScript(process.env.LIVE3D_EVAL);
      await win.webContents.executeJavaScript(`window.__renderRun(${fps}, ${JSON.stringify(only)})`);
      if (process.env.LIVE3D_DEBUG) console.error('[dbg]', await win.webContents.executeJavaScript('JSON.stringify({a: __story.actors.length, place: __story.sc.place, tod: __story.sc.tod, cam: __cam.position.toArray(), n: __story.scene.children.length, bg: !!__story.scene.background, w: innerWidth, h: innerHeight})'));
      try { /* sự kiện âm thanh (súng, nổ, bước chân, động cơ, nền) theo đúng giờ trên hình: Muse đọc để ghép tiếng động */ const evj = await win.webContents.executeJavaScript('JSON.stringify((window.__ev || []).filter(e => e && isFinite(e.t)))'); fs.writeFileSync(path.join(outDir, 'events.json'), evj); } catch (e) { console.error('Live3D: không ghi được events.json', e && e.message); }
      out('MUSE_DONE'); setTimeout(() => app.exit(0), 200);
    } catch (e) { console.error('Live3D lỗi:', e && e.message); app.exit(2); }
  } else {
    /* cửa sổ làm tay: Live3D Studio (dựng cảnh, nhân vật, động tác, máy quay, lưu dự án .l3d có lịch sử sửa) */
    const shot = process.env.LIVE3D_STUDIO_SHOT; if (shot) { const os = require('node:os'), ud = path.join(os.tmpdir(), 'live3d-studio-' + process.pid); fs.mkdirSync(ud, { recursive: true }); app.setPath('userData', ud); }
    const win = new BrowserWindow({ width: 1440, height: 900, show: !shot, backgroundColor: '#111', title: 'Live3D Studio', icon: path.join(__dirname, 'build', 'icon.png'), webPreferences: { preload: path.join(__dirname, 'preload.cjs'), backgroundThrottling: false } });
    win.setMenuBarVisibility(false);
    const pick = async (title, ext) => { const r = await dialog.showOpenDialog(win, { title, filters: [{ name: title, extensions: ext }], properties: ['openFile'] }); return r.canceled ? null : r.filePaths[0]; };
    ipcMain.handle('openMuse', async () => { const f = await pick('Chọn kịch bản Muse (.json)', ['json']); return f ? fs.readFileSync(f, 'utf8') : null; });
    ipcMain.handle('openProject', async () => { const f = await pick('Mở dự án Live3D (.l3d)', ['l3d', 'json']); if (!f) return null; win.setTitle('Live3D Studio - ' + path.basename(f)); return fs.readFileSync(f, 'utf8'); });
    ipcMain.handle('saveProject', async (e, txt, name) => { const r = await dialog.showSaveDialog(win, { title: 'Lưu dự án Live3D', defaultPath: String(name || 'du-an').replace(/[\\/:*?"<>|]/g, '-') + '.l3d', filters: [{ name: 'Dự án Live3D', extensions: ['l3d'] }] }); if (r.canceled) return null; fs.writeFileSync(r.filePath, txt); win.setTitle('Live3D Studio - ' + path.basename(r.filePath)); return r.filePath; });
    const f0 = argv.find(a => /\.json$/i.test(a)); if (f0) timeline = JSON.parse(fs.readFileSync(f0, 'utf8'));
    await win.loadURL(`http://127.0.0.1:${port}/studio.html${shot ? '?noguide' : ''}`);
    if (shot) { win.webContents.on('console-message', (e, lv, msg) => { if (lv >= 2) console.error('[page]', String(msg).slice(0, 300)); });
      const ok = await win.webContents.executeJavaScript('new Promise(r => { const t0 = Date.now(), t = setInterval(() => { if (window.STUDIO && window.STUDIO.ready) { clearInterval(t); r(true); } else if (Date.now() - t0 > 240000) { clearInterval(t); r(false); } }, 200); })');
      if (!ok) { console.error('studio không nạp xong'); app.exit(2); return; }
      const steps = (process.env.LIVE3D_EVAL || '').split('\n#SHOT\n'); for (let i = 0; i < steps.length; i++) { try { await win.webContents.executeJavaScript(`(async () => { ${steps[i]} })()`); } catch (e) { console.error('eval', i, e.message); } await new Promise(r => setTimeout(r, 2500)); const img = await win.webContents.capturePage(); fs.writeFileSync(`${shot}_${i}.png`, img.toPNG()); out('SHOT ' + i); }
      app.exit(0); return; }
    app.on('window-all-closed', () => app.quit());
  }
});
