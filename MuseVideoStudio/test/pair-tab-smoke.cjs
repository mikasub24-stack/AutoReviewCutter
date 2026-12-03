// Giao diện thật (Chromium) của tab «So sánh song song» với IPC giả; không gọi Muse, không chạy FFmpeg.
const pw = (() => { try { return require('playwright-core'); } catch { return require('playwright'); } })();
const http = require('http'), fs = require('fs/promises'), path = require('path'), assert = require('assert/strict');
(async () => {
  const files = { '/assets/muse-studio.svg': 'assets/muse-studio.svg', '/assets/zalo-qr.jpg': 'assets/zalo-qr.jpg', '/': 'index.html', '/style.css': 'style.css', '/renderer.js': 'renderer.js', '/ui-i18n.js': 'ui-i18n.js', '/script-planner.js': 'script-planner.js', '/prompt-import.js': 'prompt-import.js', '/reference-map.js': 'reference-map.js', '/story-plan.js': 'story-plan.js', '/story-ui.js': 'story-ui.js', '/restore-plan.js': 'restore-plan.js', '/restore-ui.js': 'restore-ui.js', '/toon-plan.js': 'toon-plan.js', '/wild-plan.js': 'wild-plan.js', '/wild-ui.js': 'wild-ui.js', '/pair-plan.js': 'pair-plan.js', '/pair-ui.js': 'pair-ui.js', '/tasks-ui.js': 'tasks-ui.js' };
  const server = http.createServer(async (req, res) => {
    const name = files[req.url];
    if (!name) { res.writeHead(404); return res.end(); }
    res.setHeader('Content-Type', name.endsWith('.jpg') ? 'image/jpeg' : name.endsWith('.svg') ? 'image/svg+xml' : name.endsWith('.js') ? 'application/javascript' : name.endsWith('.css') ? 'text/css' : 'text/html');
    res.end(await fs.readFile(path.join(__dirname, '../src', name)));
  });
  await new Promise(r => server.listen(0, '127.0.0.1', r));
  const browser = await pw.chromium.launch({ executablePath: process.env.CHROMIUM_PATH || undefined, headless: true, args: ['--no-sandbox'] });
  try {
    const page = await browser.newPage({ viewport: { width: 1450, height: 1900 } }), errors = [];
    page.on('pageerror', e => errors.push(e.message)); page.on('dialog', d => d.accept());
    await page.addInitScript(() => {
      if (!sessionStorage.getItem('fresh')) { localStorage.removeItem('museStudio.pair'); sessionStorage.setItem('fresh', '1'); }
      localStorage.setItem('museStudio.language', localStorage.getItem('testLang') || 'vi');
      const voices = [
        { id: 'vi-VN-HoaiMyNeural', lang: 'vi', language: 'Tiếng Việt', name: 'Hoài My (nữ)' },
        { id: 'en-US-JennyNeural', lang: 'en', language: 'Tiếng Anh', name: 'Jenny (nữ) · en-US' }, { id: 'en-US-GuyNeural', lang: 'en', language: 'Tiếng Anh', name: 'Guy (nam) · en-US' },
        { id: 'ja-JP-NanamiNeural', lang: 'ja', language: 'Tiếng Nhật', name: 'Nanami (nữ)' },
        { id: 'en-US-AndrewMultilingualNeural', lang: '*', language: 'Đa ngôn ngữ', name: 'Andrew (nam) · đa ngôn ngữ' }
      ];
      const s = {
        version: '1.15.4', active: false, paused: true, jobs: [],
        license: { status: 'active', plan: 'trial', longTerm: false, paid: false, device: 'TESTDEVICE', expiresAt: Date.now() + 86400000, message: 'Đang dùng thử 24 giờ.' },
        story: { busy: false, progress: '', error: '', output: '', srt: '', notes: [], voice: { setupBusy: false, setupMessage: '', setupError: '', ready: { edge: true, clone: false }, platform: 'win32', edgeVoices: voices, clones: [] } },
        restore: { busy: false, progress: '', error: '', storyId: '', stories: {} },
        wild: { busy: false, phase: '', progress: '', error: '', storyId: '', stories: {}, write: {}, build: {} },
        pair: { busy: false, phase: '', progress: '', error: '', storyId: '', stories: {}, write: {} },
        flow: { open: false, opening: false },
        settings: { browserChoice: 'builtin', browserPath: '', output: 'C:\\Videos', autoMerge: false, autoPackage: false, ffmpeg: 'ffmpeg', accountCount: 1, flowProjectUrl: '', flowModel: 'lite', flowParallel: 3, composer: 'textarea', fileInput: 'input[type=file]', submit: 'button[type=submit]' }
      };
      window.calls = []; window.s = s; let listener;
      window.push = () => listener(structuredClone(s));
      window.studio = {
        onUpdate: fn => listener = fn,
        invoke: async (name, data) => {
          window.calls.push({ name, data: JSON.parse(JSON.stringify(data ?? null)) });
          if (name === 'pairMake') {
            const storyId = data.resumeId || 'SS-Raised-with-Yelling';
            s.pair.stories[storyId] = s.pair.stories[storyId] || { topic: data.topic, name: data.topic, status: 'writing', minutes: data.minutes, lang: data.lang, createdAt: 1 };
            Object.assign(s.pair, { busy: true, phase: 'write', storyId, progress: 'Muse đang lập kịch bản…', error: '' });
            s.pair.write = { busy: true, progress: 'Viết kịch bản 2/9 (mốc 17–24) · Muse đang viết…', done: 16, total: 66 };
            setTimeout(window.push, 0);
            return { storyId };
          }
          if (name === 'pairCancel') { Object.assign(s.pair, { busy: false, phase: '', error: 'Đã dừng viết kịch bản. Bấm «Viết tiếp» để làm tiếp từ chỗ dở.' }); s.pair.write = { busy: false }; setTimeout(window.push, 0); return structuredClone(s); }
          if (name === 'pairRetitle') {
            const m = s.pair.stories[data.storyId], title = String(data.title).replace(/\s+/g, ' ').trim();
            m.videoTitle = m.videoTitle || m.name; Object.assign(m, { name: title, title }); m.publish = { ...m.publish, title };
            setTimeout(window.push, 0);
            return { title, publish: m.publish };
          }
          if (name === 'pairPublish') {
            const publish = { title: 'The Same Child, Two Fathers: Yelling vs Listening', description: 'The Same Child\n\nChapters:\n0:00 Intro\n1:07 AGE 3\n2:07 AGE 6\n\n#TwoPaths #LifeLessons', hashtags: ['#TwoPaths', '#LifeLessons'], titles: ['Right vs Wrong: The Same Child, Two Fathers', 'The Same Child, Two Fathers: Do This, Not That'], tags: ['the same child', 'life lessons'], chapters: [{}, {}, {}], partial: false };
            Object.assign(s.pair.stories[data.storyId], { publish, publishFile: 'C:\\Videos\\SoSanh\\x\\tieu-de-youtube.txt' });
            setTimeout(window.push, 0);
            return { publish };
          }
          if (name === 'pairThumb') {
            if(data.featured){
              const file = 'C:\\Videos\\SoSanh\\' + data.storyId + '\\thumbnail-5.jpg';
              Object.assign(s.pair.stories[data.storyId], { thumb: file, thumbAt: 5 });
              window.push();
              return { file, variant: 5, count: 5, featured: true };
            }
            window.thumbN = (window.thumbN || 0) + 1;
            const file = 'C:\\Videos\\SoSanh\\' + data.storyId + '\\thumbnail-' + window.thumbN + '.jpg';
            Object.assign(s.pair.stories[data.storyId], { thumb: file, thumbAt: window.thumbN });
            setTimeout(window.push, 0);
            return { file, variant: window.thumbN, count: 4 };
          }
          if (name === 'storyListen') return 'C:\\Temp\\nghe-thu.mp3';
          return structuredClone(s);
        }
      };
    });
    await page.goto(`http://127.0.0.1:${server.address().port}/`);
    await page.waitForSelector('#navPair');
    const calls = name => page.evaluate(n => window.calls.filter(c => c.name === n), name);
    const flush = () => page.evaluate(() => new Promise(r => setTimeout(r, 120)));

    // 1) Nút tab nằm ngay dưới «Động vật hoang dã»; bản dùng thử 24 giờ thấy khóa.
    const order = await page.evaluate(() => [...document.querySelectorAll('aside nav button')].map(b => b.id));
    assert.ok(order.indexOf('navPair') === order.indexOf('navWild') + 1, 'tab So sánh nằm ngay dưới Động vật: ' + order.join(','));
    assert.match(await page.locator('#navPair').textContent(), /So sánh song song/);
    await page.click('#navPair');
    assert.equal(await page.locator('#pairPanel').isVisible(), true);
    for (const id of ['restorePanel', 'wildPanel', 'storyPanel']) assert.equal(await page.locator('#' + id).isVisible(), false, 'không dính panel ' + id);
    assert.equal(await page.locator('#pairLock').isVisible(), true, 'bản dùng thử thấy khóa');
    assert.match(await page.locator('#pairLock').textContent(), /Cần key đã mua[\s\S]*Khí tài đối đầu/);
    assert.equal(await page.locator('#pairBody').isVisible(), false);
    assert.match(await page.locator('#headingText').textContent(), /video so sánh song song/);
    assert.match(await page.locator('#folderPath').textContent(), /SoSanh$/);

    // 1b) Gói 30 ngày (key đã mua): mở khóa nhưng chỉ dùng được «Khí tài đối đầu»; chế độ Cuộc sống bị khóa.
    await page.evaluate(() => { window.s.license = { status: 'active', plan: 'short', longTerm: false, paid: true, device: 'T', expiresAt: Date.now() + 86400000 * 30, message: 'Đã kích hoạt key.' }; window.push(); });
    await page.waitForSelector('#pairBody', { state: 'visible' });
    assert.equal(await page.locator('#pairLock').isVisible(), false, 'gói 30 ngày không còn khóa');
    assert.equal(await page.locator('#pairMode').inputValue(), 'gear', 'tự chuyển sang Khí tài đối đầu');
    assert.equal(await page.locator('#pairMode option[value=life]').evaluate(o => o.disabled), true, 'chế độ Cuộc sống bị khóa với gói 30 ngày');
    assert.equal(await page.locator('#pairModeHint').isVisible(), true);
    assert.match(await page.locator('#pairIntro').textContent(), /Khí tài đối đầu: màn hình chia đôi/);
    assert.match(await page.locator('#pairTopic').getAttribute('placeholder'), /cặp khí tài/);
    const gearChips = await page.locator('#pairTopics .topicChip').allTextContents();
    assert.ok(gearChips.length >= 12 && gearChips.some(t => /F-35/.test(t)), 'có gợi ý cặp khí tài: ' + gearChips.join(' | '));
    await page.click('#pairTopics .topicChip:has-text("F-35")');
    assert.match(await page.locator('#pairLeft').inputValue(), /F-35/i);
    assert.match(await page.locator('#pairRight').inputValue(), /SU-57/i);
    await page.click('#pairCreate');
    await page.waitForSelector('#pairRuns .restoreRun');
    const gearMade = await calls('pairMake');
    assert.equal(gearMade.length, 1);
    assert.equal(gearMade[0].data.mode, 'gear', 'lệnh pairMake mang mode khí tài');
    assert.match(gearMade[0].data.topic, /F-35/i);
    await page.evaluate(() => { window.calls.length = 0; window.s.pair = { busy: false, phase: '', progress: '', error: '', storyId: '', stories: {}, write: {} }; window.push(); });
    await page.waitForSelector('#pairCreate:not([disabled])', { state: 'attached' });
    await page.evaluate(() => { document.getElementById('pairForm').open = true; });

    // 2) Gói Năm: mở khóa, mặc định là tiếng Anh, 9 phút, chia đôi ngang; đủ 15 ngôn ngữ.
    await page.evaluate(() => { window.s.license = { status: 'active', plan: 'year', longTerm: true, device: 'T', expiresAt: Date.now() + 86400000 * 365, message: 'Đã kích hoạt key (gói Năm).' }; window.push(); });
    await page.waitForSelector('#pairBody', { state: 'visible' });
    assert.equal(await page.locator('#pairMode option[value=life]').evaluate(o => o.disabled), false, 'gói Năm mở lại chế độ Cuộc sống');
    assert.equal(await page.locator('#pairModeHint').isVisible(), false);
    await page.selectOption('#pairMode', 'life');
    assert.match(await page.locator('#pairIntro').textContent(), /cùng một nhân vật người que 3D/, 'đổi lại chế độ Cuộc sống: chữ giới thiệu cũ');
    await page.fill('#pairTopic', ''); await page.fill('#pairLeft', ''); await page.fill('#pairRight', '');
    assert.deepEqual(await page.locator('#pairMinutes option').allTextContents(), ['1 phút (chạy thử, ít clip)', '3 phút (chạy thử, ít clip)', '5 phút (chạy thử, ít clip)', '8 phút', '9 phút', '10 phút']);
    assert.equal(await page.locator('#pairMinutes').inputValue(), '9');
    assert.equal(await page.locator('#pairLang option').count(), 15, 'đủ 15 ngôn ngữ');
    assert.equal(await page.locator('#pairLang').inputValue(), 'en', 'mặc định tiếng Anh');
    assert.equal(await page.locator('#pairLayout').inputValue(), 'side');
    assert.match(await page.locator('#pairCount').textContent(), /khoảng 9 phút = 66 mốc → 66 ảnh nền chung \+ 132 clip/);
    await page.selectOption('#pairMinutes', '1');
    assert.match(await page.locator('#pairCount').textContent(), /khoảng 1 phút = 7 mốc → 7 ảnh nền chung \+ 14 clip/);
    await page.selectOption('#pairMinutes', '9');

    // 3) Chủ đề trống = Muse tự chọn; có chip gợi ý theo ngôn ngữ video; nút tạo đổi nhãn.
    assert.equal(await page.locator('#pairTopic').inputValue(), '');
    assert.match(await page.locator('#pairCreate').textContent(), /Muse tự chọn chủ đề và làm video/);
    assert.equal(await page.locator('#pairTopics .topicChip.active').count(), 1);
    assert.match(await page.locator('#pairTopics .topicChip.active').textContent(), /Để Muse tự chọn/);
    const chips = await page.locator('#pairTopics .topicChip').allTextContents();
    assert.equal(chips.length, 15, '1 chip tự chọn + 14 gợi ý');
    assert.ok(chips.some(c => /father who yells and a father who listens/.test(c)), 'gợi ý bằng tiếng Anh khi video tiếng Anh');
    await page.click('#pairTopics .topicChip[data-topic="yell"]');
    assert.equal(await page.locator('#pairTopic').inputValue(), 'The same child: a father who yells and a father who listens');
    assert.equal(await page.locator('#pairLeft').inputValue(), 'RAISED WITH YELLING');
    assert.equal(await page.locator('#pairRight').inputValue(), 'RAISED WITH LISTENING');
    assert.match(await page.locator('#pairCreate').textContent(), /Làm video tự động/);
    // đổi ngôn ngữ sang tiếng Việt: chủ đề và nhãn (chưa sửa) đổi theo bản tiếng Việt
    await page.selectOption('#pairLang', 'vi');
    assert.match(await page.locator('#pairTopic').inputValue(), /cha hay quát|bố hay quát|la mắng|quát/i, 'chủ đề gợi ý đổi sang tiếng Việt: ' + await page.locator('#pairTopic').inputValue());
    assert.notEqual(await page.locator('#pairLeft').inputValue(), 'RAISED WITH YELLING');
    // đổi lại tiếng Anh; nhãn đã sửa tay thì giữ nguyên
    await page.selectOption('#pairLang', 'en');
    assert.equal(await page.locator('#pairLeft').inputValue(), 'RAISED WITH YELLING');
    await page.fill('#pairLeft', 'RAISED WITH SHOUTS');
    await page.selectOption('#pairLang', 'vi');
    assert.equal(await page.locator('#pairLeft').inputValue(), 'RAISED WITH SHOUTS', 'nhãn đã sửa tay không bị đổi');
    await page.selectOption('#pairLang', 'en');

    // 4) Giọng: giọng đúng ngôn ngữ đứng đầu (✓), thêm giọng đa ngôn ngữ; nghe thử đúng câu của ngôn ngữ.
    assert.deepEqual(await page.locator('#pairVoice option').allTextContents(), ['Jenny (nữ) · en-US ✓', 'Guy (nam) · en-US ✓', 'Andrew (nam) · đa ngôn ngữ']);
    assert.equal(await page.locator('#pairVoice').inputValue(), 'en-US-GuyNeural', 'giọng mặc định của tiếng Anh (người dẫn chuyện nam)');
    await page.selectOption('#pairLang', 'ja');
    assert.deepEqual(await page.locator('#pairVoice option').allTextContents(), ['Nanami (nữ) ✓', 'Andrew (nam) · đa ngôn ngữ']);
    await page.click('#pairListen');
    await flush();
    const listen = await calls('storyListen');
    assert.equal(listen.length, 1);
    assert.equal(listen[0].data.engine, 'edge');
    assert.equal(listen[0].data.voice, 'ja-JP-NanamiNeural');
    assert.match(listen[0].data.text, /同じ部屋/);
    await page.selectOption('#pairLang', 'es');
    assert.deepEqual(await page.locator('#pairVoice option').allTextContents(), ['Andrew (nam) · đa ngôn ngữ'], 'chỉ còn giọng đa ngôn ngữ cho ngôn ngữ chưa có giọng riêng');
    await page.selectOption('#pairLang', 'en');
    await page.selectOption('#pairVoice', 'en-US-JennyNeural');
    await page.selectOption('#pairLang', 'ja'); await page.selectOption('#pairLang', 'en');
    assert.equal(await page.locator('#pairVoice').inputValue(), 'en-US-JennyNeural', 'nhớ giọng đã chọn cho từng ngôn ngữ');

    // 5) Tạo video với chủ đề: một lệnh duy nhất với đủ lựa chọn; tiến độ viết kịch bản hiện ngay, có nút Dừng viết.
    await page.fill('#pairTempo', '1.1');
    assert.equal(await page.locator('#pairVoiceVolOut').textContent(), '100%', 'thanh âm lượng giọng đọc mặc định 100%');
    assert.equal(await page.locator('#pairMusicVolOut').textContent(), '15%', 'thanh âm lượng nhạc hiện số %');
    await page.fill('#pairVoiceVol', '1.2');
    assert.equal(await page.locator('#pairVoiceVolOut').textContent(), '120%');
    await page.selectOption('#pairLayout', 'stack');
    await page.click('#pairCreate');
    await page.waitForSelector('#pairRuns .restoreRun');
    const made = await calls('pairMake');
    assert.equal(made.length, 1);
    assert.deepEqual(made[0].data, { mode: 'life', topic: 'The same child: a father who yells and a father who listens', left: 'RAISED WITH SHOUTS', right: 'RAISED WITH LISTENING', minutes: 9, lang: 'en', layout: 'stack', voice: { voice: 'en-US-JennyNeural', tempo: 1.1, volume: 1.2 }, music: '', musicVolume: 0.15 });
    assert.match(await page.locator('#pairRuns .restoreRunText').first().textContent(), /Viết kịch bản 2\/9/);
    assert.match(await page.locator('#pairRunHint').textContent(), /Đang viết kịch bản · 16\/66 mốc/);
    assert.equal(await page.locator('#pairCreate').isDisabled(), true, 'đang làm video thì không tạo thêm');
    assert.equal(await page.locator('#pairForm').evaluate(el => el.open), false, 'thu gọn phần nhập để thấy tiến độ');
    assert.equal(await page.locator('#pairRuns button', { hasText: 'Dừng viết' }).count(), 1);

    // 6) Dừng giữa chừng: báo rõ và cho «Viết tiếp»; Viết tiếp gửi đúng mã.
    await page.click('#pairRuns button:has-text("Dừng viết")');
    await page.waitForSelector('#pairRuns button:has-text("Viết tiếp")');
    assert.equal((await calls('pairCancel')).length, 1);
    assert.match(await page.locator('#pairRuns .restoreRunText').first().textContent(), /Đã dừng viết kịch bản/);
    await page.click('#pairRuns button:has-text("Viết tiếp")');
    await flush();
    const made2 = await calls('pairMake');
    assert.equal(made2.length, 2);
    assert.deepEqual(made2[1].data, { resumeId: 'SS-Raised-with-Yelling' });
    await page.evaluate(() => { Object.assign(window.s.pair, { busy: false, phase: '', error: '' }); window.s.pair.write = {}; window.push(); });

    // 7) Đã viết xong: ảnh mốc và hai clip mỗi mốc trong hàng đợi riêng; thanh tiến độ; nút chạy.
    await page.evaluate(() => {
      const jobs = []; let n = 0;
      const add = (phase, number, status) => jobs.push({ id: String(++n), kind: 'pair', storyId: 'SS-Raised-with-Yelling', phase, number, title: `${phase} ${number}`, prompt: 'p', status, stage: status, order: n, references: [], needs: [], refList: [] });
      add('image', 901, 'completed'); add('image', 902, 'completed');
      for (let i = 1; i <= 4; i++) add('clip', i, i <= 2 ? 'completed' : 'pending');
      window.s.jobs = jobs; window.s.pair.stories['SS-Raised-with-Yelling'].status = 'queued'; window.s.pair.stories['SS-Raised-with-Yelling'].name = 'Raised with Yelling vs Listening';
      window.push();
    });
    await page.waitForFunction(() => /2\/4 clip/.test(document.querySelector('#pairRuns .restoreRunTop')?.textContent || ''));
    assert.match(await page.locator('#pairRuns .restoreRunTop').first().textContent(), /Raised with Yelling vs Listening/);
    assert.equal(await page.locator('#navPairCount').textContent(), '6', 'đếm cả ảnh nền và clip của tab này');
    assert.equal(await page.locator('#navWildCount').textContent(), '0', 'không lẫn vào tab Động vật');
    assert.equal(await page.locator('#navCount').textContent(), '0', 'không lẫn vào tab Tạo video');
    assert.equal(await page.locator('#pairRuns button', { hasText: 'Tạo tiếp' }).count(), 1);
    assert.equal(await page.locator('#pairRuns button', { hasText: 'Dựng video' }).count(), 0, 'chưa đủ clip thì chưa dựng');
    await page.click('#pairRuns button:has-text("Tạo tiếp")');
    await flush();
    assert.deepEqual((await calls('start')).at(-1).data, { kind: 'pair' });
    assert.equal(await page.locator('#total').textContent(), '6', 'hàng đợi chung chỉ hiện việc của tab này');

    // 8) Có clip lỗi: báo rõ cách xử lý.
    await page.evaluate(() => { window.s.jobs[3].status = 'failed'; window.s.jobs[3].stage = 'failed'; window.push(); });
    await page.waitForFunction(() => /dở hoặc lỗi/.test(document.querySelector('#pairRuns .restoreRunText')?.textContent || ''));
    assert.match(await page.locator('#pairRuns .restoreRunText').first().textContent(), /tự thử lại vài lần/);

    // 9) Đủ clip: nút Dựng video gửi đúng mã, giọng, nhạc; dựng xong có video, ảnh bìa và nút lưu / mở.
    await page.evaluate(() => { window.s.jobs.forEach(j => { j.status = 'completed'; j.stage = 'completed'; }); window.push(); });
    await page.waitForSelector('#pairRuns button:has-text("Dựng video")');
    // Thông tin đăng YouTube: tự lập khi đủ clip; tiêu đề, mô tả, hashtag, thẻ tag đều hiện sẵn kèm nút sao chép.
    await page.context().grantPermissions(['clipboard-read', 'clipboard-write'], { origin: 'http://127.0.0.1:' + server.address().port });
    await page.waitForSelector('#pairRuns .publishBox textarea.publishDesc');
    assert.equal((await calls('pairPublish')).length, 1, 'tự nhờ máy lập gói đăng đúng một lần');
    assert.deepEqual((await calls('pairPublish'))[0].data, { storyId: 'SS-Raised-with-Yelling' });
    assert.equal(await page.locator('#pairRuns .publishBox input.publishTitle').inputValue(), 'The Same Child, Two Fathers: Yelling vs Listening');
    assert.match(await page.locator('#pairRuns .publishBox textarea.publishDesc').inputValue(), /Chapters:\n0:00 Intro/);
    // Hashtag đã nằm cuối mô tả nên không còn ô hashtag riêng.
    assert.match(await page.locator('#pairRuns .publishBox textarea.publishDesc').inputValue(), /#TwoPaths #LifeLessons$/);
    assert.equal(await page.locator('#pairRuns .publishBox textarea[aria-label^="Hashtag"]').count(), 0, 'không còn ô hashtag thừa');
    assert.equal(await page.locator('#pairRuns .publishBox button', { hasText: 'Sao chép hashtag' }).count(), 0);
    // Tiêu đề gợi ý khác (khung đúng / sai): mỗi gợi ý một ô kèm nút «Sao chép».
    assert.deepEqual(await page.locator('#pairRuns .publishBox .publishIdeas input.publishIdea').evaluateAll(a => a.map(x => x.value)), ['Right vs Wrong: The Same Child, Two Fathers', 'The Same Child, Two Fathers: Do This, Not That'], 'hiện các tiêu đề gợi ý');
    assert.equal(await page.locator('#pairRuns .publishBox textarea[aria-label^="Thẻ tag"]').inputValue(), 'the same child, life lessons');
    for (const [btn, want] of [['Sao chép tiêu đề', 'The Same Child, Two Fathers: Yelling vs Listening'], ['Sao chép thẻ tag', 'the same child, life lessons']]) {
      await page.click(`#pairRuns .publishBox button:has-text("${btn}")`);
      assert.equal(await page.evaluate(async () => (await navigator.clipboard.readText()).replace(/\r\n/g, '\n')), want, btn);
    }
    await page.click('#pairRuns .publishBox button:has-text("Sao chép mô tả")');
    assert.match(await page.evaluate(async () => (await navigator.clipboard.readText()).replace(/\r\n/g, '\n')), /^The Same Child\n\nChapters:/);
    assert.match(await page.locator('#toast').textContent(), /Đã sao chép mô tả/);
    // Mở / đóng từng phần (Tiêu đề, Mô tả, Thẻ tag) và cả khung; lựa chọn được nhớ khi danh sách vẽ lại.
    const shown = sel => page.locator(sel).isVisible();
    // Vẽ lại THẬT danh sách: khóa vẽ lại có tiêu đề nên mỗi lần thêm / bớt một dấu cách ở cuối tiêu đề thì thẻ video được dựng lại.
    const redraw = () => page.evaluate(() => { const p = window.s.pair.stories['SS-Raised-with-Yelling']; p.publish = { ...p.publish, title: p.publish.title.endsWith(' ') ? p.publish.title.trim() : p.publish.title + ' ' }; window.push(); });
    for (const [name, sel] of [['Tiêu đề', '#pairRuns .publishBox input.publishTitle'], ['Mô tả', '#pairRuns .publishBox textarea.publishDesc'], ['Thẻ tag', '#pairRuns .publishBox textarea.publishTags']]) {
      assert.equal(await shown(sel), true, name + ' mở sẵn');
      await page.click(`#pairRuns .publishBox details.publishSec > summary:text-is("${name}"), #pairRuns .publishBox details.publishSec > summary:text-matches("^${name}")`);
      assert.equal(await shown(sel), false, name + ' đóng được');
      await redraw();
      await page.waitForTimeout(150);
      assert.equal(await shown(sel), false, name + ' vẫn đóng sau khi vẽ lại');
      await page.click(`#pairRuns .publishBox details.publishSec > summary:text-matches("^${name}")`);
      assert.equal(await shown(sel), true, name + ' mở lại được');
    }
    // Bấm đóng rồi vẽ lại NGAY trong cùng một nhịp (sự kiện toggle của trình duyệt chưa kịp chạy): lựa chọn vẫn được giữ.
    const stillClosed = await page.evaluate(() => {
      const sec = () => document.querySelector('#pairRuns .publishBox details.publishSec');
      sec().querySelector('summary').click();
      const p = window.s.pair.stories['SS-Raised-with-Yelling'];
      p.publish = { ...p.publish, title: p.publish.title.endsWith(' ') ? p.publish.title.trim() : p.publish.title + ' ' };
      window.push();
      return sec().open === false;
    });
    assert.equal(stillClosed, true, 'vẽ lại ngay sau khi bấm đóng không làm mở lại phần vừa đóng');
    await page.click('#pairRuns .publishBox details.publishSec > summary:text-matches("^Tiêu đề")');
    assert.equal(await shown('#pairRuns .publishBox input.publishTitle'), true, 'mở lại phần Tiêu đề');
    await page.click('#pairRuns .publishBox details.publishWhole > summary');
    assert.equal(await shown('#pairRuns .publishBox input.publishTitle'), false, 'đóng cả khung');
    assert.equal(await page.locator('#pairRuns .publishBox details.publishWhole > summary').isVisible(), true, 'dòng tiêu đề khung vẫn còn để mở lại');
    await page.click('#pairRuns .publishBox details.publishWhole > summary');
    assert.equal(await shown('#pairRuns .publishBox input.publishTitle'), true, 'mở lại cả khung');
    if ((await page.locator('#pairRuns .publishBox input.publishTitle').inputValue()).endsWith(' ')) await redraw();
    assert.equal(await page.locator('#pairRuns .publishBox input.publishTitle').inputValue(), 'The Same Child, Two Fathers: Yelling vs Listening', 'tiêu đề trở lại như cũ');
    // Dữ liệu lạ làm hỏng một thẻ: thẻ đó thành thẻ tối thiểu kèm lý do, không làm mất danh sách; sửa dữ liệu thì thẻ đầy đủ trở lại.
    const goodPublish = await page.evaluate(() => window.s.pair.stories['SS-Raised-with-Yelling'].publish);
    await page.evaluate(() => { window.s.pair.stories['SS-Raised-with-Yelling'].publish = { title: 'x', tags: 'không phải mảng' }; window.push(); });
    await page.waitForSelector('#pairRuns .restoreRun.error .restoreRunText.warn:has-text("Không hiển thị đầy đủ được thẻ video này")');
    assert.equal(await page.locator('#pairRuns .restoreRun').count(), 1);
    assert.equal(await page.locator('#pairRuns button', { hasText: 'Tạo thumbnail 16:9' }).count(), 1, 'thẻ tối thiểu vẫn tạo thumbnail được');
    await page.evaluate(g => { window.s.pair.stories['SS-Raised-with-Yelling'].publish = g; window.push(); }, goodPublish);
    await page.waitForSelector('#pairRuns .publishBox textarea.publishDesc');
    assert.equal(await page.locator('#pairRuns .restoreRun.error').count(), 0);
    // Tiêu đề sửa được: chưa sửa thì «Lưu tiêu đề» tắt; gõ dở không mất khi danh sách vẽ lại (cả con trỏ); «Sao chép» lấy chữ đang gõ; lưu thì gọi pairRetitle.
    const box = page.locator('#pairRuns .publishBox input.publishTitle'), saveBtn = page.locator('#pairRuns .publishBox button:has-text("Lưu tiêu đề")');
    const newTitle = 'From the First Cry to Forgiveness: Yelling vs Listening (Age 0–30)';
    assert.equal(await box.isEditable(), true);
    assert.equal(await saveBtn.isDisabled(), true, 'chưa sửa thì chưa lưu được');
    assert.equal(await page.locator('#pairRuns .publishBox textarea.publishDesc').evaluate(e => e.readOnly), true, 'mô tả vẫn chỉ để sao chép');
    await box.fill('   ');
    assert.equal(await saveBtn.isDisabled(), true, 'tiêu đề trống không lưu được');
    await box.fill(newTitle.slice(0, 20));
    await box.pressSequentially('XYZ');   // gõ dở: con trỏ ở cuối
    await page.evaluate(() => { window.s.pair.progress = 'Có cập nhật khác'; window.push(); });
    await page.waitForFunction(() => document.querySelector('#pairRuns input.publishTitle') && document.activeElement === document.querySelector('#pairRuns input.publishTitle'));
    assert.equal(await box.inputValue(), newTitle.slice(0, 20) + 'XYZ', 'gõ dở vẫn còn sau khi vẽ lại');
    await page.keyboard.type('!');
    assert.equal(await box.inputValue(), newTitle.slice(0, 20) + 'XYZ!', 'con trỏ vẫn ở cuối sau khi vẽ lại');
    await box.fill(newTitle);
    assert.equal(await saveBtn.isDisabled(), false);
    await page.click('#pairRuns .publishBox button:has-text("Sao chép tiêu đề")');
    assert.equal(await page.evaluate(async () => (await navigator.clipboard.readText()).replace(/\r\n/g, '\n')), newTitle, 'sao chép đúng chữ đang gõ');
    await page.evaluate(() => { const m = window.s.pair.stories['SS-Raised-with-Yelling']; m.output = 'C:\\Videos\\SoSanh\\x\\a.mp4'; m.videoTitle = 'Tên cũ'; });
    await saveBtn.click();
    await page.waitForSelector('#pairRuns .publishBox small:has-text("Thẻ mở đầu trong video vẫn hiện tên cũ")');
    assert.deepEqual((await calls('pairRetitle')).map(c => c.data), [{ storyId: 'SS-Raised-with-Yelling', title: newTitle }]);
    assert.equal(await box.inputValue(), newTitle);
    assert.equal(await saveBtn.isDisabled(), true, 'lưu xong thì nút tắt lại');
    assert.match(await page.locator('#toast').textContent(), /Đã đổi tiêu đề/);
    await page.evaluate(g => { const m = window.s.pair.stories['SS-Raised-with-Yelling']; delete m.output; delete m.videoTitle; Object.assign(m, { name: 'Raised with Yelling vs Listening', title: 'Raised with Yelling vs Listening' }); m.publish = g; window.s.pair.progress = ''; window.push(); }, goodPublish);
    await page.waitForFunction(() => document.querySelector('#pairRuns input.publishTitle')?.value.startsWith('The Same Child'));
    // Thumbnail: nút hiện ngay khi đủ clip (chưa cần dựng video); chưa có ảnh thì chưa có nút lưu / mở.
    assert.equal(await page.locator('#pairRuns button', { hasText: 'Tạo thumbnail 16:9' }).count(), 1);
    assert.equal(await page.locator('#pairRuns button', { hasText: 'Lưu thumbnail…' }).count(), 0);
    assert.equal(await page.locator('#pairRuns img.restoreThumb').count(), 0);
    await page.click('#pairRuns button:has-text("Tạo thumbnail 16:9")');
    await page.waitForSelector('#pairRuns img.restoreThumb', { state: 'attached' });
    assert.deepEqual((await calls('pairThumb')).map(c => c.data), [{ storyId: 'SS-Raised-with-Yelling' }]);
    assert.match(await page.locator('#toast').textContent(), /Đã tạo thumbnail 1920×1080 \(ảnh 1\/4\)\. Bấm lại để đổi sang kiểu khác\./);
    assert.match(await page.locator('#pairRuns img.restoreThumb').getAttribute('src'), /thumbnail-1\.jpg\?v=1$/);
    assert.equal(await page.locator('#pairRuns button', { hasText: 'Tạo thumbnail khác' }).count(), 1, 'đã có ảnh thì nút đổi thành «Tạo thumbnail khác»');
    await page.click('#pairRuns button:has-text("Tạo thumbnail khác")');
    await page.waitForFunction(() => /thumbnail-2\.jpg/.test(document.querySelector('#pairRuns img.restoreThumb')?.getAttribute('src') || ''));
    assert.equal((await calls('pairThumb')).length, 2);
    await page.click('#pairRuns button:has-text("Thumbnail nổi bật")');
    await page.waitForFunction(() => /thumbnail-5\.jpg/.test(document.querySelector('#pairRuns img.restoreThumb')?.getAttribute('src') || ''));
    assert.deepEqual((await calls('pairThumb')).at(-1).data, { storyId:'SS-Raised-with-Yelling', featured:true });
    assert.match(await page.locator('#toast').textContent(), /Đã tạo thumbnail Nổi bật/);
    await page.click('#pairRuns button:has-text("Lưu thumbnail…")');
    await flush();
    assert.deepEqual((await calls('pairSave')).at(-1).data, { storyId: 'SS-Raised-with-Yelling', thumb: true });
    await page.click('#pairRuns button:has-text("Mở thumbnail")');
    await flush();
    assert.deepEqual((await calls('pairReveal')).at(-1).data, { storyId: 'SS-Raised-with-Yelling', thumb: true });
    await page.evaluate(() => { Object.assign(window.s.pair, { busy: true, phase: 'thumb', storyId: 'SS-Raised-with-Yelling', progress: 'Đang tạo thumbnail…' }); window.push(); });
    await page.waitForFunction(() => document.querySelector('#pairRunHint')?.textContent === 'Đang tạo thumbnail');
    assert.equal(await page.locator('#pairRuns button', { hasText: 'Tạo thumbnail khác' }).isDisabled(), true, 'đang bận thì khóa nút');
    assert.equal(await page.locator('#pairRuns button', { hasText: 'Dựng video' }).isDisabled(), true);
    await page.evaluate(() => { Object.assign(window.s.pair, { busy: false, phase: '', progress: '' }); window.push(); });
    await page.waitForFunction(() => !document.querySelector('#pairRuns button')?.closest('.restoreRun')?.querySelector('.restoreRunActions button:disabled'));
    await page.click('#pairRuns button:has-text("Dựng video")');
    await flush();
    const built = await calls('pairBuild');
    assert.equal(built.length, 1);
    assert.deepEqual(built[0].data, { storyId: 'SS-Raised-with-Yelling', voice: { voice: 'en-US-JennyNeural', tempo: 1.1, volume: 1.2 }, music: '', musicVolume: 0.15 });
    await page.evaluate(() => { Object.assign(window.s.pair, { busy: true, phase: 'build', storyId: 'SS-Raised-with-Yelling', progress: 'Đang dựng mốc 12/66…' }); window.push(); });
    await page.waitForFunction(() => /Đang dựng mốc 12\/66/.test(document.querySelector('#pairRuns .restoreRunText')?.textContent || ''));
    assert.equal(await page.locator('#pairRuns button', { hasText: 'Dừng dựng' }).count(), 1);
    await page.evaluate(() => {
      Object.assign(window.s.pair, { busy: false, phase: 'done', progress: '' });
      Object.assign(window.s.pair.stories['SS-Raised-with-Yelling'], { output: 'C:\\Videos\\SoSanh\\SS-Raised-with-Yelling\\Raised with Yelling.mp4', cover: 'C:\\Videos\\SoSanh\\SS-Raised-with-Yelling\\cover.jpg', seconds: 543, builtAt: 5, sceneAudio:{total:4,present:3,missing:1,silent:0,unknown:0,needsAudio:[{beat:2,side:'L'}]} });
      window.push();
    });
    await page.waitForSelector('#pairRuns video');
    assert.match((await page.locator('#pairRuns .restoreRunText').allTextContents()).join(' '), /Tiếng cảnh Muse: 3\/4 clip.*mốc 2 trái/);
    assert.match(await page.locator('#pairRuns .restoreRunText').first().textContent(), /Video hoàn chỉnh \(9 phút 3 giây\): Raised with Yelling\.mp4.*ghi-chu-dang-video\.txt/);
    await page.click('#pairRuns button:has-text("Lưu video…")');
    await flush();
    assert.deepEqual((await calls('pairSave')).find(c => !c.data.thumb).data, { storyId: 'SS-Raised-with-Yelling' });
    await page.click('#pairRuns button:has-text("Mở video")');
    await flush();
    assert.deepEqual((await calls('pairReveal')).find(c => !c.data.thumb).data, { storyId: 'SS-Raised-with-Yelling' });
    await page.click('#pairRuns button:has-text("Mở thư mục")');
    await flush();
    assert.deepEqual((await calls('openOutput')).at(-1).data, { kind: 'pair' });
    assert.equal(await page.locator('#pairRuns button', { hasText: 'Dựng lại video' }).count(), 1, 'có video rồi vẫn dựng lại được (đổi giọng, nhạc)');

    // 10) Nhạc nền: chọn / bỏ; chưa cài giọng thì báo rõ, nghe thử khóa, cài giọng gọi bộ cài dùng chung.
    await page.click('#pairForm > summary');
    assert.equal(await page.locator('#pairForm').evaluate(el => el.open), true);
    await page.evaluate(() => { const o = window.studio.invoke; window.studio.invoke = async (n, d) => n === 'chooseMusic' ? 'C:\\Music\\piano.mp3' : o(n, d); });
    await page.click('#pairMusic');
    await page.waitForFunction(() => /piano\.mp3/.test(document.querySelector('#pairMusicName').textContent));
    assert.equal(await page.locator('#pairMusicClear').isHidden(), false);
    await page.click('#pairMusicClear');
    assert.match(await page.locator('#pairMusicName').textContent(), /Nhạc nền tự động \(miễn bản quyền/);
    assert.equal(await page.locator('#pairMusicClear').isHidden(), true, 'đang dùng nhạc tự động thì không có nút «Về nhạc tự động»');
    await page.evaluate(() => { window.s.story.voice.ready.edge = false; window.push(); });
    await page.waitForFunction(() => document.querySelector('#pairListen').disabled);
    assert.match(await page.locator('#pairVoiceInfo').textContent(), /Chưa cài giọng Microsoft/);
    await page.click('#pairSetup');
    await flush();
    assert.equal((await calls('storySetupVoice')).length, 1);

    // 11) Tab riêng: các tab khác không hiện panel này; lựa chọn được nhớ khi mở lại.
    await page.click('#navRestore');
    assert.equal(await page.locator('#pairPanel').isVisible(), false);
    await page.click('#navWild');
    assert.equal(await page.locator('#pairPanel').isVisible(), false);
    await page.click('#navPair');
    assert.equal(await page.locator('#pairTopic').inputValue(), 'The same child: a father who yells and a father who listens');
    assert.equal(await page.locator('#pairLeft').inputValue(), 'RAISED WITH SHOUTS');
    assert.equal(await page.locator('#pairLang').inputValue(), 'en');
    assert.equal(await page.locator('#pairLayout').inputValue(), 'stack');

    // 12) Tạo không chủ đề: gửi topic rỗng để Muse tự chọn.
    await page.evaluate(() => { window.s.pair.stories = {}; window.s.jobs = []; window.s.pair.write = {}; window.s.story.voice.ready.edge = true; window.push(); });
    await flush();
    await page.click('#pairTopics .topicChip:has-text("Để Muse tự chọn")');
    assert.equal(await page.locator('#pairTopic').inputValue(), '');
    assert.equal(await page.locator('#pairLeft').inputValue(), '');
    await page.click('#pairCreate');
    await flush();
    const made3 = await calls('pairMake');
    assert.equal(made3.at(-1).data.topic, '');
    assert.equal(made3.at(-1).data.lang, 'en');
    assert.equal(made3.at(-1).data.left, '');

    // 13) Giao diện tiếng Anh: nhãn tĩnh được dịch, không còn chữ tiếng Việt trong panel.
    await page.evaluate(() => localStorage.setItem('testLang', 'en'));
    await page.reload();
    await page.waitForSelector('#navPair');
    await page.click('#navPair');
    assert.match(await page.locator('#navPair').textContent(), /Side-by-side/);
    assert.match(await page.locator('#pairCreate').textContent(), /Let Muse choose the topic and make the video|Make the video automatically/);
    const vi = await page.evaluate(() => {
      const out = [], w = document.createTreeWalker(document.getElementById('pairPanel'), NodeFilter.SHOW_TEXT);
      for (let n; n = w.nextNode();) if (/[ăâđêôơưáàảãạấầẩẫậắằẳẵặéèẻẽẹếềểễệíìỉĩịóòỏõọốồổỗộớờởỡợúùủũụứừửữựýỳỷỹỵ]/i.test(n.nodeValue)) out.push(n.nodeValue.trim());
      for (const e of document.querySelectorAll('#pairPanel [placeholder],#pairPanel [aria-label],#pairPanel [title]')) for (const a of ['placeholder', 'aria-label', 'title']) if (/[ăâđêôơưáàảãạấầẩẫậắằẳẵặ]/i.test(e.getAttribute(a) || '')) out.push(a + ':' + e.getAttribute(a));
      return out;
    });
    assert.deepEqual(vi.filter(t => !/^(Nanami|Jenny|Guy|Andrew|Hoài My|Português)/.test(t) && !/đa ngôn ngữ/.test(t)), [], 'còn chữ tiếng Việt chưa dịch trong tab So sánh song song');

    // Hàng trăm cảnh: tab đang ẩn chỉ vẽ lại thưa (tối đa 2 giây một lần), tab đang xem thì vẽ ngay, bấm sang tab là thấy ngay bản mới nhất.
    await page.click('#navPair');
    const runsText = () => page.locator('#pairRuns .restoreRunTop').first().textContent();
    await page.evaluate(() => {
      window.s.pair.stories = { 'SS-Hidden': { topic: 'x', name: 'Tên khởi đầu', status: 'queued', minutes: 9, lang: 'en', createdAt: 1 } };
      window.s.jobs = [{ id: 'h1', kind: 'pair', storyId: 'SS-Hidden', phase: 'clip', number: 1, title: 'clip 1', prompt: 'p', status: 'pending', stage: 'pending', order: 1, references: [], needs: [], refList: [] }]; window.push();
    });
    const rename = name => page.evaluate(n => { window.s.pair.stories['SS-Hidden'].name = n; window.push(); }, name);
    await rename('Tên A đang xem'); await page.waitForFunction(() => /Tên A đang xem/.test(document.querySelector('#pairRuns .restoreRunTop')?.textContent || ''));
    await page.click('#navQueue');
    await rename('Tên B lần đầu khi ẩn');   // lần vẽ ẩn đầu tiên thì qua
    await rename('Tên C tới dồn dập');      // trong 2 giây: chưa vẽ
    assert.doesNotMatch(await runsText(), /Tên C tới dồn dập/, 'tab ẩn không vẽ lại ngay mỗi lần');
    await page.waitForFunction(() => /Tên C tới dồn dập/.test(document.querySelector('#pairRuns .restoreRunTop')?.textContent || ''), null, { timeout: 4000 });
    await rename('Tên D khi đã ẩn');
    await page.click('#navPair');
    assert.match(await runsText(), /Tên D khi đã ẩn/, 'bấm sang tab thì thấy ngay bản mới nhất');

    assert.equal(errors.length, 0, errors.join('\n'));
    console.log('pair tab smoke ok');
  } finally { await browser.close(); server.close(); }
})().catch(e => { console.error(e); process.exit(1); });
