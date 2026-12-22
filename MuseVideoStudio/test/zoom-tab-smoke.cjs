// Giao diện thật (Chromium) của tab «Zoom khoa học» với IPC giả; không gọi Muse, không chạy FFmpeg.
const pw = (() => { try { return require('playwright-core'); } catch { return require('playwright'); } })();
const http = require('http'), fs = require('fs/promises'), path = require('path'), assert = require('assert/strict');
(async () => {
  const src = path.join(__dirname, '../src');
  const type = n => n.endsWith('.jpg') ? 'image/jpeg' : n.endsWith('.svg') ? 'image/svg+xml' : n.endsWith('.ttf') ? 'font/ttf' : n.endsWith('.otf') ? 'font/otf' : n.endsWith('.js') ? 'application/javascript' : n.endsWith('.css') ? 'text/css' : n.endsWith('.html') ? 'text/html' : 'application/octet-stream';
  const server = http.createServer(async (req, res) => {
    const rel = req.url === '/' ? 'index.html' : decodeURIComponent(req.url.split('?')[0].slice(1));
    const file = path.resolve(src, rel);
    if (!file.startsWith(src + path.sep) || /\.gz$/.test(file)) { res.writeHead(404); return res.end(); }
    try { const body = await fs.readFile(file); res.setHeader('Content-Type', type(file)); res.end(body); } catch { res.writeHead(404); res.end(); }
  });
  await new Promise(r => server.listen(0, '127.0.0.1', r));
  const browser = await pw.chromium.launch({ executablePath: process.env.CHROMIUM_PATH || undefined, headless: true, args: ['--no-sandbox'] });
  try {
    const page = await browser.newPage({ viewport: { width: 1450, height: 1500 } }), errors = [];
    page.on('pageerror', e => errors.push(e.message)); page.on('dialog', d => d.accept());
    page.on('console', m => { if (m.type() === 'error' && !/Failed to load resource|Not allowed to load local resource: file:/.test(m.text())) errors.push(m.text()); });
    await page.addInitScript(() => {
      if (!sessionStorage.getItem('zoomSmokeInit')) { sessionStorage.setItem('zoomSmokeInit', '1'); localStorage.setItem('museStudio.language', 'vi'); }
      const s = {
        version: '1.9.12', active: false, paused: true, jobs: [],
        license: { status: 'active', plan: 'long', longTerm: true, device: 'TESTDEVICE', expiresAt: Date.now() + 86400000 * 30, message: 'Đã kích hoạt key.' },
        story: { busy: false, progress: '', error: '', output: '', srt: '', notes: [], voice: { setupBusy: false, setupMessage: '', setupError: '', ready: { edge: true, clone: false }, platform: 'win32', edgeVoices: [], clones: [] } },
        restore: { busy: false, progress: '', error: '', storyId: '', stories: {} }, wild: { busy: false, phase: '', progress: '', error: '', storyId: '', stories: {}, write: {}, build: {} },
        maphist: { busy: false, phase: '', progress: '', error: '', runId: '', runs: {}, write: {}, build: {} }, zoom: { busy: false, phase: '', progress: '', error: '', done: 0, total: 0, preview: '', previewAt: 0, output: '', last: null },
        flow: { open: false, opening: false },
        settings: { browserChoice: 'builtin', browserPath: '', output: 'C:\\Videos', autoMerge: false, autoPackage: false, ffmpeg: 'ffmpeg', accountCount: 1, flowProjectUrl: '', flowModel: 'lite', flowParallel: 3, composer: 'textarea', language: 'vi' }
      };
      window.calls = []; window.s = s; let listener;
      window.push = () => listener(structuredClone(s));
      window.studio = {
        onUpdate: fn => listener = fn,
        invoke: async (name, data) => {
          window.calls.push({ name, data: JSON.parse(JSON.stringify(data ?? null)) });
          if (name === 'chooseMusic') return 'C:\\Music\\epic.mp3';
          if (name === 'language') s.settings.language = data;
          if (name === 'zoomMake') {
            Object.assign(s.zoom, { busy: true, phase: 'render', progress: 'Đang vẽ khung hình 150/1440… · 12.0 khung/giây', done: 150, total: 1440, error: '' });
            setTimeout(window.push, 0);
            return structuredClone(s);
          }
          if (name === 'zoomCancel') { Object.assign(s.zoom, { busy: false, phase: '', progress: '', error: '' }); setTimeout(window.push, 0); return structuredClone(s); }
          return structuredClone(s);
        }
      };
    });
    await page.goto(`http://127.0.0.1:${server.address().port}/`);
    await page.waitForFunction(() => window.zoomUi && window.studio && document.getElementById('navZoom'));
    const visible = id => page.evaluate(i => !document.getElementById(i).hidden, id);
    const call = name => page.evaluate(n => window.calls.filter(c => c.name === n), name);

    // 1. Mở tab: chỉ panel zoom hiện, hàng đợi ẩn, tiêu đề và nút chọn đúng
    await page.click('#navZoom');
    assert.equal(await visible('zoomPanel'), true);
    assert.equal(await visible('queueWorkspace'), false);
    for (const id of ['mapPanel', 'lifePanel', 'broadcastPanel', 'tasksPanel', 'storyPanel']) assert.equal(await visible(id), false, id + ' ẩn');
    assert.equal(await page.evaluate(() => document.getElementById('navZoom').classList.contains('selected')), true);
    assert.equal(await page.evaluate(() => document.getElementById('navQueue').classList.contains('selected')), false);
    assert.equal(await page.textContent('#headingText'), 'Video zoom khoa học');
    assert.equal(await page.evaluate(() => localStorage.getItem('museStudio.mode')), 'zoom');
    assert.equal(await page.evaluate(() => document.querySelectorAll('#zoomLines input').length), 8, 'tám ô chú thích tầng');
    assert.match(await page.getAttribute('#zoomLines input', 'placeholder'), /rừng/);
    assert.equal(await page.inputValue('#zoomLang'), 'auto', 'mặc định: Muse tự chọn ngôn ngữ chữ');
    assert.equal(await page.evaluate(() => document.getElementById('zoomStart').disabled), false);
    assert.equal(await visible('zoomStop'), false);
    assert.equal(await visible('zoomLive'), false);
    assert.equal(await visible('zoomVideo'), false);
    assert.match(await page.textContent('#zoomStatus'), /^Sẵn sàng\. Video 48 giây khoảng 1\.440 khung hình/);

    // 2. Chỉnh cấu hình, chọn nhạc, dựng: lệnh nhận đúng cấu hình đã kẹp
    await page.selectOption('#zoomAspect', '16:9');
    await page.fill('#zoomSeconds', '200');
    await page.fill('#zoomTitle', 'Từ rừng đến phân tử');
    await page.click('#zoomLinesBox > summary');
    await page.fill('#zoomLines input >> nth=0', 'Câu riêng cho tầng một');
    await page.click('#zoomMusic');
    assert.match(await page.textContent('#zoomMusicName'), /Nhạc nền: epic\.mp3/);
    assert.equal(await visible('zoomMusicClear'), true);
    await page.click('#zoomStart');
    await page.waitForFunction(() => document.getElementById('zoomStop') && !document.getElementById('zoomStop').hidden);
    const made = (await call('zoomMake'));
    assert.equal(made.length, 1);
    const cfg = made[0].data.config;
    assert.deepEqual([cfg.topic, cfg.aspect, cfg.seconds, cfg.lang, cfg.title, cfg.captions, cfg.music, cfg.musicVolume, cfg.workers], ['photosynthesis', '16:9', 90, 'vi', 'Từ rừng đến phân tử', true, 'C:\\Music\\epic.mp3', .35, 0]);
    assert.equal(cfg.lines.length, 8); assert.equal(cfg.lines[0], 'Câu riêng cho tầng một'); assert.equal(cfg.lines[1], '');
    assert.equal(await page.inputValue('#zoomSeconds'), '90', 'thời lượng quá dài được kẹp lại trên ô nhập');

    // 3. Đang dựng: khóa ô nhập, hiện tiến độ, nút Dừng
    assert.equal(await page.evaluate(() => document.getElementById('zoomStart').disabled), true);
    assert.equal(await page.evaluate(() => document.getElementById('zoomAspect').disabled && document.getElementById('zoomMusic').disabled && document.querySelector('#zoomLines input').disabled), true);
    assert.match(await page.textContent('#zoomStatus'), /Đang vẽ khung hình 150\/1440/);
    assert.equal(await visible('zoomProgress'), true);
    const bar = await page.evaluate(() => document.getElementById('zoomProgress').value);
    assert.ok(bar > .09 && bar < .11, 'thanh tiến độ ' + bar);
    await page.click('#zoomStop');
    await page.waitForFunction(() => !document.getElementById('zoomStart').disabled);
    assert.equal((await call('zoomCancel')).length, 1);
    assert.equal(await visible('zoomStop'), false);

    // 4. Xong: hiện đường dẫn, video xem lại, nút mở thư mục
    await page.evaluate(() => { Object.assign(window.s.zoom, { busy: false, phase: 'done', progress: 'Video zoom đã dựng xong', output: 'C:\\Videos\\ZoomKhoaHoc\\Tu-rung-den-phan-tu.mp4', last: { output: 'C:\\Videos\\ZoomKhoaHoc\\Tu-rung-den-phan-tu.mp4', silent: false, aspect: '16:9', seconds: 90 } }); window.push(); });
    await page.waitForFunction(() => !document.getElementById('zoomOutput').hidden);
    assert.match(await page.textContent('#zoomOutput'), /Tu-rung-den-phan-tu\.mp4/);
    assert.doesNotMatch(await page.textContent('#zoomOutput'), /không có tiếng/);
    assert.equal(await visible('zoomVideo'), true);
    assert.match(await page.getAttribute('#zoomVideo', 'src'), /Tu-rung-den-phan-tu\.mp4$/);
    assert.equal(await visible('zoomOpen'), true);
    await page.click('#zoomOpen');
    assert.equal((await call('zoomReveal')).length, 1);

    // 5. Ngôn ngữ chú thích; nhớ cấu hình sau khi tải lại; tab được nhớ
    await page.selectOption('#zoomLang', 'en');
    assert.match(await page.getAttribute('#zoomLines input >> nth=1', 'placeholder'), /ground level/);
    await page.reload();
    await page.waitForFunction(() => window.zoomUi && window.studio);
    assert.equal(await visible('zoomPanel'), true, 'tab zoom được nhớ');
    assert.equal(await page.inputValue('#zoomAspect'), '16:9');
    assert.equal(await page.inputValue('#zoomSeconds'), '90');
    assert.equal(await page.inputValue('#zoomLang'), 'en');
    assert.equal(await page.inputValue('#zoomTitle'), 'Từ rừng đến phân tử');
    assert.equal(await page.inputValue('#zoomLines input >> nth=0'), 'Câu riêng cho tầng một');
    assert.match(await page.textContent('#zoomMusicName'), /epic\.mp3/);

    // 6. Quay về tab hàng đợi: panel zoom ẩn
    await page.click('#navQueue');
    assert.equal(await visible('zoomPanel'), false);
    assert.equal(await visible('queueWorkspace'), true);
    // 7. «Tự chọn»: theo ngôn ngữ của app (vi → tiếng Việt, en → tiếng Anh), đổi app thì câu mặc định đổi theo, lệnh nhận ngôn ngữ đã quy đổi
    await page.click('#navZoom');
    await page.selectOption('#zoomLang', 'auto');
    await page.selectOption('#languagePicker', 'en');
    assert.match(await page.getAttribute('#zoomLines input >> nth=0', 'placeholder'), /pine forest/);
    await page.evaluate(() => { window.calls.length = 0; window.s.zoom.busy = false; window.s.zoom.phase = ''; window.push(); });
    await page.click('#zoomStart');
    assert.equal((await call('zoomMake'))[0].data.config.lang, 'en');
    await page.evaluate(() => { window.s.zoom.busy = false; window.s.zoom.phase = ''; window.push(); });
    await page.waitForFunction(() => !document.getElementById('zoomStart').disabled);
    await page.selectOption('#languagePicker', 'vi');
    assert.match(await page.getAttribute('#zoomLines input >> nth=0', 'placeholder'), /rừng thông/);
    await page.selectOption('#zoomLang', 'en');
    await page.selectOption('#languagePicker', 'en'); await page.selectOption('#languagePicker', 'vi');
    assert.match(await page.getAttribute('#zoomLines input >> nth=0', 'placeholder'), /pine forest/, 'chọn tay English thì không đổi theo app');
    assert.deepEqual(errors, []);
    console.log('zoom-tab-smoke OK');
  } finally { await browser.close(); server.close(); }
})().catch(e => { console.error(e); process.exit(1); });
