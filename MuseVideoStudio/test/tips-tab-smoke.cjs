// Giao diện thật (Chromium) của tab «Mẹo mộc 3D» với IPC giả; không gọi Muse, không chạy FFmpeg.
const pw = (() => { try { return require('playwright-core'); } catch { return require('playwright'); } })();
const http = require('http'), fs = require('fs/promises'), path = require('path'), assert = require('assert/strict');
(async () => {
  const root = path.join(__dirname, '../src');
  const server = http.createServer(async (req, res) => {
    const name = decodeURIComponent(req.url.split('?')[0]).replace(/^\/+/, '') || 'index.html';
    const file = path.join(root, name);
    try {
      const body = await fs.readFile(file);
      res.setHeader('Content-Type', name.endsWith('.jpg') ? 'image/jpeg' : name.endsWith('.svg') ? 'image/svg+xml' : /\.c?js$/.test(name) ? 'application/javascript' : name.endsWith('.css') ? 'text/css' : 'text/html; charset=utf-8');
      res.end(body);
    } catch { res.writeHead(404); res.end(); }
  });
  await new Promise(r => server.listen(0, '127.0.0.1', r));
  const browser = await pw.chromium.launch({ executablePath: process.env.CHROMIUM_PATH || undefined, headless: true, args: ['--no-sandbox'] });
  try {
    const page = await browser.newPage({ viewport: { width: 1450, height: 1500 } }), errors = [];
    page.on('pageerror', e => errors.push(e.message));
    await page.addInitScript(() => {
      localStorage.setItem('museStudio.language', 'vi');
      const s = {
        version: '1.26.102', active: false, paused: true, jobs: [],
        license: { status: 'active', plan: 'year', longTerm: true, paid: true, device: 'TESTDEVICE', expiresAt: Date.now() + 86400000 * 30, message: 'Đã kích hoạt key.' },
        story: { busy: false, progress: '', error: '', output: '', srt: '', notes: [], voice: { setupBusy: false, setupMessage: '', setupError: '', ready: { edge: true, clone: false, chatterbox: false }, platform: 'win32', edgeVoices: [], clones: [] } },
        restore: { busy: false, progress: '', error: '', storyId: '', stories: {} }, flow: { open: false, opening: false },
        tips: { busy: false, outputs: [], last: null }, vmeo: { busy: false },
        settings: { browserChoice: 'builtin', browserPath: '', output: 'C:\\Videos', autoMerge: false, autoPackage: false, ffmpeg: 'ffmpeg', accountCount: 1, flowProjectUrl: '', flowModel: 'lite', flowParallel: 3, composer: 'textarea', fileInput: 'input[type=file]', submit: 'button[type=submit]' }
      };
      window.calls = []; window.s = s; let listener;
      window.push = () => listener(structuredClone(s));
      window.studio = {
        onUpdate: fn => listener = fn,
        invoke: async (name, data) => { window.calls.push({ name, data: JSON.parse(JSON.stringify(data ?? null)) }); return structuredClone(s); }
      };
    });
    await page.goto(`http://127.0.0.1:${server.address().port}/`);
    await page.waitForSelector('#navTips');
    await page.click('#navTips');
    assert.equal(await page.locator('#tipsPanel').isVisible(), true, 'mở được tab');
    assert.equal(await page.locator('#queueWorkspace').isVisible(), false);
    assert.equal(await page.locator('#meoVoiceSetup').isVisible(), true, 'chưa có giọng thì hiện nút cài');
    assert.match(await page.locator('#meoStatus').textContent(), /Chatterbox/);
    await page.evaluate(() => { window.s.story.voice.ready.chatterbox = true; window.push(); });
    await page.waitForSelector('#meoVoiceSetup', { state: 'hidden' });
    assert.equal(await page.locator('#meoMore').evaluate(d => d.open), false, 'tùy chọn thêm gập sẵn');
    await page.locator('#meoMore > summary').click();
    await page.selectOption('#meoCount', '8');
    await page.fill('#meoNote', 'mẹo đóng đinh');
    // Mộc (mặc định): bộ vẽ hôm qua
    await page.click('#meoStart');
    await page.waitForFunction(() => window.calls.some(c => c.name === 'vmeoMuse'));
    const wood = await page.evaluate(() => window.calls.find(c => c.name === 'vmeoMuse').data);
    assert.deepEqual([wood.options.genre, wood.options.count, wood.options.topic, wood.long, wood.shorts, wood.again], ['woodworking', 8, 'mẹo đóng đinh', true, true, false]);
    // Lát gạch: cảnh 3D
    await page.selectOption('#meoGenre', 'tile');
    await page.click('#meoStart');
    await page.waitForFunction(() => window.calls.some(c => c.name === 'tipsMake'));
    const make = await page.evaluate(() => window.calls.find(c => c.name === 'tipsMake').data);
    assert.deepEqual([make.resume, make.options.count, make.options.note, make.options.long, make.options.shorts], [false, 8, 'mẹo đóng đinh', true, true]);
    await page.evaluate(() => { Object.assign(window.s.tips, { busy: true, phase: 'render', progress: 'Video dài · vẽ 30/120 khung', step: 1, steps: 3, done: 30, total: 120 }); window.push(); });
    await page.waitForSelector('#meoStop', { state: 'visible' });
    assert.equal(await page.locator('#meoStart').isDisabled(), true);
    assert.match(await page.locator('#meoStatus').textContent(), /30\/120/);
    await page.click('#meoStop');
    await page.waitForFunction(() => window.calls.some(c => c.name === 'tipsCancel'));
    await page.evaluate(() => { Object.assign(window.s.tips, { busy: false, phase: '', progress: 'Đã dừng.', last: { dir: 'C:\\Videos\\MeoVat\\x', done: false, outputs: [] } }); window.push(); });
    await page.waitForSelector('#meoResume', { state: 'visible' });
    await page.click('#meoResume');
    await page.waitForFunction(() => window.calls.filter(c => c.name === 'tipsMake').length === 2);
    assert.equal(await page.evaluate(() => window.calls.filter(c => c.name === 'tipsMake')[1].data.resume), true);
    // xong rồi: có nút «Muse vẽ ảnh bìa»
    await page.evaluate(() => { Object.assign(window.s.tips, { busy: false, warning: 'Video đã xong nhưng chưa vẽ được ảnh bìa', last: { dir: 'C:\\Videos\\MeoVat\\x', done: true, outputs: [] } }); window.push(); });
    await page.click('#meoThumb');
    await page.waitForFunction(() => window.calls.some(c => c.name === 'tipsThumb'));
    if (process.env.SHOT) await page.screenshot({ path: process.env.SHOT });
    assert.deepEqual(errors, []);
    console.log('tips-tab-smoke: ok');
  } finally { await browser.close(); server.close(); }
})().catch(e => { console.error(e); process.exit(1); });
