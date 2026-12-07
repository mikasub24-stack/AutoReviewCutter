// Giao diện thật (Chromium) của tab «Dọn nhà · Sinh tồn» với IPC giả; không gọi Muse, không chạy FFmpeg.
const pw = (() => { try { return require('playwright-core'); } catch { return require('playwright'); } })();
const http = require('http'), fs = require('fs/promises'), path = require('path'), assert = require('assert/strict');
(async () => {
  const files = { '/assets/muse-studio.svg': 'assets/muse-studio.svg', '/assets/zalo-qr.jpg': 'assets/zalo-qr.jpg', '/': 'index.html', '/style.css': 'style.css', '/renderer.js': 'renderer.js', '/ui-i18n.js': 'ui-i18n.js', '/script-planner.js': 'script-planner.js', '/prompt-import.js': 'prompt-import.js', '/reference-map.js': 'reference-map.js', '/story-plan.js': 'story-plan.js', '/story-ui.js': 'story-ui.js', '/restore-plan.js': 'restore-plan.js', '/restore-ui.js': 'restore-ui.js', '/toon-plan.js': 'toon-plan.js', '/wild-plan.js': 'wild-plan.js', '/wild-ui.js': 'wild-ui.js' };
  const server = http.createServer(async (req, res) => {
    const name = files[req.url];
    if (!name) { res.writeHead(404); return res.end(); }
    res.setHeader('Content-Type', name.endsWith('.jpg') ? 'image/jpeg' : name.endsWith('.svg') ? 'image/svg+xml' : name.endsWith('.js') ? 'application/javascript' : name.endsWith('.css') ? 'text/css' : 'text/html');
    res.end(await fs.readFile(path.join(__dirname, '../src', name)));
  });
  await new Promise(r => server.listen(0, '127.0.0.1', r));
  const browser = await pw.chromium.launch({ executablePath: process.env.CHROMIUM_PATH || undefined, headless: true, args: ['--no-sandbox'] });
  try {
    const page = await browser.newPage({ viewport: { width: 1450, height: 1500 } }), errors = [];
    page.on('pageerror', e => errors.push(e.message)); page.on('dialog', d => d.accept());
    await page.addInitScript(() => {
      localStorage.setItem('museStudio.language', localStorage.getItem('testLang') || 'vi');
      const s = {
        version: '1.9.3', active: false, paused: true, jobs: [],
        license: { status: 'active', plan: 'short', longTerm: false, device: 'TESTDEVICE', expiresAt: Date.now() + 86400000 * 30, message: 'Đã kích hoạt key.' },
        story: { busy: false, progress: '', error: '', output: '', srt: '', notes: [], voice: { setupBusy: false, setupMessage: '', setupError: '', ready: { edge: false, clone: false }, platform: 'win32', edgeVoices: [], clones: [] } },
        restore: { busy: false, progress: '', error: '', storyId: '', stories: {} },
        flow: { open: false, opening: false },
        settings: { browserChoice: 'builtin', browserPath: '', output: 'C:\\Videos', autoMerge: false, autoPackage: false, ffmpeg: 'ffmpeg', accountCount: 1, flowProjectUrl: '', flowModel: 'lite', flowParallel: 3, composer: 'textarea', fileInput: 'input[type=file]', submit: 'button[type=submit]' }
      };
      window.calls = []; window.s = s; let listener, id = 100;
      window.push = () => listener(structuredClone(s));
      window.studio = {
        onUpdate: fn => listener = fn,
        invoke: async (name, data) => {
          window.calls.push({ name, data: JSON.parse(JSON.stringify(data ?? null)) });
          if (name === 'restoreCreate') {
            const storyId = 'Don-nha-1';
            s.jobs.push(...data.jobs.map((j, i) => ({ ...j, storyId, id: String(++id), status: 'pending', stage: 'pending', order: i + 1 })));
            s.restore.stories[storyId] = { ...data.meta };
            return { storyId, count: data.jobs.length };
          }
          if (name === 'flowSettings') { Object.assign(s.settings, data); setTimeout(window.push, 0); return structuredClone(s); }
          if (name === 'flowOpen') { s.flow.open = true; setTimeout(window.push, 0); return structuredClone(s); }
          if (name === 'images') return ['C:\\Refs\\nha.jpg'];
          if (name === 'chooseMusic') return 'C:\\Music\\nen.mp3';
          return structuredClone(s);
        }
      };
    });
    await page.goto(`http://127.0.0.1:${server.address().port}/`);
    await page.waitForSelector('#navRestore');
    const calls = name => page.evaluate(n => window.calls.filter(c => c.name === n), name);

    // 1) Gói 30 ngày: có tab nhưng bị khóa, không có ô tạo cảnh.
    await page.click('#navRestore');
    assert.equal(await page.locator('#restorePanel').isVisible(), true);
    assert.equal(await page.locator('#restoreLock').isVisible(), true, 'gói 30 ngày thấy khóa');
    assert.equal(await page.locator('#restoreBody').isVisible(), false);
    assert.match(await page.locator('#restoreLockText').textContent(), /gói Năm hoặc Vĩnh viễn/);

    // 2) Gói Năm: mở khóa.
    await page.evaluate(() => { window.s.license = { status: 'active', plan: 'year', longTerm: true, device: 'T', expiresAt: Date.now() + 86400000 * 365, message: 'Đã kích hoạt key (gói Năm).' }; window.push(); });
    await page.waitForSelector('#restoreBody', { state: 'visible' });
    assert.equal(await page.locator('#restoreLock').isVisible(), false);

    // Chủ đề: «cả ngôi nhà» đứng đầu và được chọn sẵn; có đủ 16 chủ đề (5 kiểu xây bếp rồi 2 kiểu mukbang nằm trước «Chủ đề khác»).
    const chips = await page.$$eval('#restoreTheme .chip', els => els.map(e => [e.dataset.theme, e.getAttribute('aria-pressed')]));
    assert.equal(chips.length, 16);
    assert.deepEqual(chips.map(c => c[0]).slice(-8), ['stove_clay', 'stove_brick', 'stove_ring', 'stove_oven', 'stove_stone', 'mukbang_one', 'mukbang_feast', 'custom']);
    assert.deepEqual(chips[0], ['house_full', 'true']);
    assert.match(await page.locator('#restoreHint').textContent(), /TOÀN CẢNH/);
    // Nhà đi từ ngoài vào trong: không cho cố định một góc.
    await page.evaluate(() => { document.getElementById('restoreMore').open = true; });
    assert.equal(await page.locator('#restoreCamera').isDisabled(), true);
    assert.equal(await page.locator('#restoreCamera').inputValue(), 'varied');
    // Mặc định: có người, có mặt, một cảnh dài 8 giây, ngang 16:9.
    assert.equal(await page.locator('#restorePerson').isChecked(), true);
    assert.equal(await page.locator('#restoreFaceless').isChecked(), false);
    assert.equal(await page.locator('#restoreAspect').inputValue(), '16:9');

    // Số phút → số cảnh.
    const minutes = await page.$$eval('#restoreMinutes option', els => els.map(e => e.value));
    assert.deepEqual(minutes, ['1', '2', '3', '5', '8', '10', '15', '20', '30', '40', '45', '50', '60', '90', '120']);
    await page.selectOption('#restoreMinutes', '5');
    assert.match(await page.locator('#restoreCount').textContent(), /38 cảnh × 8 giây ≈ 5,1 phút|38 cảnh × 8 giây ≈ 5\.1 phút/);
    await page.selectOption('#restoreMinutes', '30');
    assert.equal(await page.locator('#restoreSecs').inputValue(), '10');
    assert.equal(await page.locator('#restoreSecs').isDisabled(), true, 'từ 20 phút ép 10 giây');
    assert.match(await page.locator('#restoreCount').textContent(), /180 cảnh × 10 giây ≈ 30 phút/);
    await page.selectOption('#restoreMinutes', '45');
    assert.match(await page.locator('#restoreCount').textContent(), /270 cảnh × 10 giây ≈ 45 phút/);
    await page.selectOption('#restoreMinutes', '120');
    const long = await page.locator('#restoreCount').textContent();
    assert.match(long, /720 cảnh × 10 giây ≈ 120 phút/);
    assert.match(long, /720 cảnh nối tiếp là rất nhiều/);
    assert.match(long, /GB ổ đĩa/);

    // Chạy song song: ô chọn mặc định «Tự động»; một tài khoản thì 1 chuỗi, nhiều tài khoản (chế độ song song) thì chia đoạn.
    assert.deepEqual(await page.$$eval('#restoreParallel option', els => els.map(e => e.value)), ['auto', '1', '2', '3', '4', '5', '6', '8', '10']);
    assert.equal(await page.locator('#restoreParallel').inputValue(), 'auto');
    await page.selectOption('#restoreMinutes', '30');
    assert.doesNotMatch(await page.locator('#restoreCount').textContent(), /Chạy song song/);
    await page.evaluate(() => { window.s.settings.dispatchMode = 'parallel'; window.s.settings.accountCount = 3; window.push(); });
    await page.waitForFunction(() => /Chạy song song 3 đoạn trên 3 tài khoản/.test(document.getElementById('restoreCount').textContent));
    await page.selectOption('#restoreParallel', '1');
    assert.match(await page.locator('#restoreCount').textContent(), /Đang chạy 1 chuỗi/);
    await page.selectOption('#restoreParallel', 'auto');
    await page.evaluate(() => { window.s.settings.dispatchMode = 'sequential'; window.s.settings.accountCount = 1; window.push(); });
    await page.waitForFunction(() => !/Chạy song song/.test(document.getElementById('restoreCount').textContent));
    await page.selectOption('#restoreMinutes', '120');

    // Chủ đề sinh tồn: người luôn có, không tắt được; chủ đề khác cho cố định góc quay.
    await page.click('#restoreTheme [data-theme="cabin"]');
    assert.equal(await page.locator('#restorePerson').isChecked(), true);
    assert.equal(await page.locator('#restorePerson').isDisabled(), true);
    assert.equal(await page.locator('#restoreCamera').isDisabled(), false);
    // Chủ đề xây bếp: chọn là tự đặt 8 phút; đổi sang kiểu bếp khác cũng 8 phút; bấm lại đúng chủ đề đang chọn thì giữ số phút đã đổi.
    await page.click('#restoreTheme [data-theme="stove_clay"]');
    assert.equal(await page.locator('#restoreMinutes').inputValue(), '8', 'chọn bếp đất sét: 8 phút');
    assert.equal(await page.locator('#restorePerson').isDisabled(), true, 'bếp: luôn có người làm');
    assert.equal(await page.locator('#restoreCamera').inputValue(), 'fixed', 'bếp: mặc định cố định một góc quay');
    assert.equal(await page.locator('#restoreCamera').isDisabled(), false, 'vẫn đổi lại được');
    assert.match(await page.locator('#restoreHint').textContent(), /flat open ground|khoảng đất phẳng/);
    await page.selectOption('#restoreMinutes', '10');
    await page.click('#restoreTheme [data-theme="stove_clay"]');
    assert.equal(await page.locator('#restoreMinutes').inputValue(), '10', 'bấm lại đúng chủ đề: giữ 10 phút');
    await page.click('#restoreTheme [data-theme="stove_stone"]');
    assert.equal(await page.locator('#restoreMinutes').inputValue(), '8', 'đổi sang bếp đá: về 8 phút');
    assert.match(await page.locator('#restoreCount').textContent(), /60/, '8 phút = 60 cảnh');
    await page.selectOption('#restoreMinutes', '120');
    await page.click('#restoreTheme [data-theme="house_full"]');
    assert.equal(await page.locator('#restorePerson').isDisabled(), false);

    // Chặn tên người nổi tiếng / nhân vật: cảnh báo ngay khi gõ, và không tạo cảnh.
    await page.fill('#restorePlace', 'phòng khách có poster Spider-Man và Trump');
    assert.match(await page.locator('#restoreCount').textContent(), /người nổi tiếng hoặc nhân vật có bản quyền/);
    await page.selectOption('#restoreMinutes', '2');
    await page.click('#restoreCreate');
    assert.equal((await calls('restoreCreate')).length, 0, 'bị chặn, chưa gọi restoreCreate');
    await page.fill('#restorePlace', 'căn nhà gạch hai tầng trên đồi, cỏ cao quá đầu');
    assert.doesNotMatch(await page.locator('#restoreCount').textContent(), /người nổi tiếng/);

    // Người trong video: ô chọn hiện ngay ở màn hình chính, mặc định NỮ; chọn Nam / Giống ảnh gốc đổi mô tả; «giống ảnh» mà chưa có ảnh thì không tạo.
    assert.equal(await page.locator('#restoreWho').isVisible(), true, 'ô chọn người nằm ở màn hình chính, không giấu trong Tùy chọn thêm');
    assert.equal(await page.locator('#restoreWho').inputValue(), 'female');
    assert.deepEqual(await page.$$eval('#restoreWho option', els => els.map(e => e.value)), ['female', 'male', 'photo']);
    assert.match(await page.locator('#restorePersonDesc').getAttribute('placeholder'), /woman/);
    await page.selectOption('#restoreWho', 'male');
    assert.match(await page.locator('#restorePersonDesc').getAttribute('placeholder'), /\bman\b/);
    await page.selectOption('#restoreWho', 'photo');
    assert.match(await page.locator('#restorePersonDesc').getAttribute('placeholder'), /attached reference photo/);
    await page.click('#restoreCreate');
    await page.waitForTimeout(200);
    assert.equal((await calls('restoreCreate')).length, 0, 'giống người trong ảnh mà chưa chọn ảnh thì bị chặn');
    await page.selectOption('#restoreWho', 'female');
    await page.evaluate(() => { document.getElementById('restorePerson').checked = false; document.getElementById('restorePerson').dispatchEvent(new Event('change')); });
    assert.equal(await page.locator('#restoreWho').isVisible(), false, 'tắt «có người» thì ẩn ô chọn người');
    await page.evaluate(() => { document.getElementById('restorePerson').checked = true; document.getElementById('restorePerson').dispatchEvent(new Event('change')); });
    assert.equal(await page.locator('#restoreWho').isVisible(), true);

    // Ảnh gốc + nhạc nền.
    await page.click('#restorePhoto');
    await page.waitForFunction(() => /nha\.jpg/.test(document.getElementById('restorePhotoName').textContent));
    await page.click('#restoreMusic');
    await page.waitForFunction(() => /nen\.mp3/.test(document.getElementById('restoreMusicName').textContent));

    // Tạo cảnh: đúng 15 cảnh, cảnh 1 từ ảnh, cảnh sau lấy khung cuối cảnh trước, meta đúng.
    await page.selectOption('#restoreAspect', '9:16');
    await page.fill('#restoreName', 'Nhà ma thành biệt thự');
    await page.click('#restoreCreate');
    await page.waitForFunction(() => window.calls.some(c => c.name === 'restoreCreate'));
    const [create] = await calls('restoreCreate');
    assert.equal(create.data.jobs.length, 15);
    assert.ok(create.data.jobs.every(j => j.kind === 'restore' && j.phase === 'clip' && j.prompt.includes('căn nhà gạch hai tầng') && j.prompt.includes('LOCKED')), 'mọi cảnh có sổ cảnh giống nhau');
    assert.deepEqual(create.data.jobs[0].refList, [{ file: 'C:\\Refs\\nha.jpg' }]);
    assert.deepEqual(create.data.jobs[1].refList, [{ phase: 'clip', number: 1, part: 'lastFrame' }]);
    assert.equal(create.data.meta.aspect, '9:16');
    assert.ok(create.data.jobs.every(j => /woman/.test(j.prompt)), 'mặc định người nữ ở mọi cảnh');
    assert.equal(create.data.meta.name, 'Nhà ma thành biệt thự');
    assert.match(create.data.idBase, /^Nha-ma-thanh-biet-thu/);
    assert.equal(await page.locator('#restoreName').inputValue(), '', 'ô tên được xóa sau khi tạo');
    assert.equal(create.data.meta.music, 'C:\\Music\\nen.mp3');
    assert.equal(create.data.meta.auto, true);
    assert.match(create.data.jobs[0].prompt, /aspect ratio 9:16/);
    assert.match(create.data.jobs[3].prompt, /căn nhà gạch hai tầng/);

    // Nút chung như tab Truyện: «Chạy hàng đợi / Tiếp tục» và «Dừng» vẫn có ở tab này, gửi kind=restore.
    await page.evaluate(() => window.push());
    assert.equal(await page.locator('#start').isVisible(), true);
    assert.equal(await page.locator('#pause').isVisible(), true);
    await page.click('#start');
    await page.waitForFunction(() => window.calls.some(c => c.name === 'start'));
    assert.equal((await calls('start')).at(-1).data.kind, 'restore');
    await page.evaluate(() => { window.s.active = true; window.s.paused = false; window.push(); });
    await page.waitForSelector('#restoreRuns button:has-text("Dừng")');
    assert.equal(await page.locator('#restoreForm').evaluate(e => e.open), false, 'bắt đầu chạy thì khung nhập tự thu gọn, nút Dừng ở phần tiến độ vẫn thấy');
    await page.click('#restoreRuns button:has-text("Dừng")');
    await page.waitForFunction(() => window.calls.some(c => c.name === 'stop'));
    await page.evaluate(() => { window.s.active = false; window.s.paused = true; window.s.jobs[0].status = 'failed'; window.s.jobs[0].startedAt = new Date().toISOString(); window.push(); });
    await page.waitForSelector('#restoreRuns button:has-text("Tạo tiếp")');
    await page.click('#restoreRuns button:has-text("Tạo tiếp")');
    await page.waitForFunction(() => window.calls.filter(c => c.name === 'start').length >= 2);
    assert.equal((await calls('start')).at(-1).data.kind, 'restore');
    await page.evaluate(() => { window.s.jobs[0].status = 'pending'; window.push(); });
    await page.evaluate(() => { document.getElementById('restoreForm').open = true; });

    // Thẻ chạy: tiến độ, nút dựng video khi đủ cảnh.
    await page.evaluate(() => { for (const j of window.s.jobs) { j.status = 'completed'; j.output = 'C:\\Videos\\DonNha\\Don-nha-1\\' + j.number + '.mp4'; } window.push(); });
    await page.waitForSelector('#restoreRuns .restoreRun');
    assert.match(await page.locator('#restoreRuns .restoreRun').first().textContent(), /15\/15 cảnh/);
    assert.match(await page.locator('#restoreRuns').textContent(), /Dựng video/);
    // Sau khi dựng xong: nút «Lưu video…» mở hộp lưu (IPC restoreSave) và báo nơi đã lưu.
    await page.evaluate(() => { window.s.restore.stories['Don-nha-1'].output = 'C:\\Videos\\DonNha\\Don-nha-1\\Nha ma.mp4'; window.push(); });
    await page.waitForSelector('#restoreRuns button:has-text("Lưu video…")');
    await page.evaluate(() => { const original = window.studio.invoke; window.studio.invoke = async (n, d) => n === 'restoreSave' ? (window.calls.push({ name: n, data: d }), { file: 'D:\\Video của tôi\\Nhà mới.mp4' }) : original(n, d); });
    await page.click('#restoreRuns button:has-text("Lưu video…")');
    await page.waitForFunction(() => window.calls.some(c => c.name === 'restoreSave'));
    assert.equal((await calls('restoreSave'))[0].data.storyId, 'Don-nha-1');
    await page.waitForFunction(() => /Nhà mới\.mp4/.test(document.body.textContent));
    // Cảnh bị loại khỏi video (sai đồ vật / hành động): ghi rõ cảnh nào; video đã dựng chưa phản ánh thay đổi thì nhắc dựng lại.
    const sigOf = skip => page.evaluate(skipList => window.s.jobs.filter(j => j.phase === 'clip' && !skipList.includes(j.number)).sort((a, b) => a.number - b.number).map(j => j.output).join('|'), skip);
    await page.evaluate(sig => { const m = window.s.restore.stories['Don-nha-1']; m.clipSig = sig; m.excluded = [3]; window.push(); }, await sigOf([]));
    await page.waitForFunction(() => /Đang bỏ khỏi video: cảnh 3\./.test(document.getElementById('restoreRuns').textContent));
    assert.match(await page.locator('#restoreRuns').textContent(), /Bấm «Dựng lại video» để áp dụng thay đổi/);
    await page.evaluate(sig => { window.s.restore.stories['Don-nha-1'].clipSig = sig; window.push(); }, await sigOf([3]));
    await page.waitForFunction(() => !/Bấm «Dựng lại video» để áp dụng/.test(document.getElementById('restoreRuns').textContent));
    assert.match(await page.locator('#restoreRuns').textContent(), /Đang bỏ khỏi video: cảnh 3\./, 'đã dựng lại: vẫn ghi cảnh đang bỏ');
    await page.evaluate(sig => { const m = window.s.restore.stories['Don-nha-1']; m.excluded = []; m.clipSig = sig; window.push(); }, await sigOf([]));
    await page.waitForFunction(() => !/Đang bỏ khỏi video/.test(document.getElementById('restoreRuns').textContent));
    // Video xong: có khung xem thử, nút «Tạo thumbnail 16:9» (IPC restoreThumb); thumbnail xong thì hiện ảnh + «Lưu thumbnail…» (IPC restoreThumbSave); việc thumbnail không tính vào số cảnh.
    assert.equal(await page.locator('#restoreRuns video.restoreVideo').count(), 1, 'khung xem thử video đã dựng');
    assert.match(await page.locator('#restoreRuns video.restoreVideo').getAttribute('src'), /^file:\/\/\/C:\/Videos\/DonNha\/Don-nha-1\/Nh/);
    await page.waitForSelector('#restoreRuns button:has-text("Tạo thumbnail 16:9")');
    await page.evaluate(() => { const original = window.studio.invoke; window.studio.invoke = async (n, d) => { if (n === 'restoreThumb') { window.calls.push({ name: n, data: d }); window.s.jobs.push({ kind: 'restore', storyId: d.storyId, phase: 'image', number: 900, title: 'Thumbnail 16:9', id: 't900', status: 'running', stage: 'waiting', order: 99, prompt: 'x' }); return structuredClone(window.s); } if (n === 'restoreThumbSave') { window.calls.push({ name: n, data: d }); return { file: 'D:\\Ảnh\\bìa.png' }; } return original(n, d); }; });
    await page.click('#restoreRuns button:has-text("Tạo thumbnail 16:9")');
    await page.waitForFunction(() => window.calls.some(c => c.name === 'restoreThumb'));
    assert.equal((await calls('restoreThumb'))[0].data.storyId, 'Don-nha-1');
    await page.waitForFunction(() => /Đang nhờ Muse vẽ thumbnail/.test(document.getElementById('restoreRuns').textContent));
    assert.match(await page.locator('#restoreRuns .restoreRun').first().textContent(), /15\/15 cảnh/, 'thumbnail không làm đổi số cảnh');
    await page.evaluate(() => { const j = window.s.jobs.find(x => x.number === 900); j.status = 'completed'; j.output = 'C:\\Videos\\DonNha\\Don-nha-1\\anh\\900.png'; window.s.active = false; window.push(); });
    await page.waitForSelector('#restoreRuns .restoreThumb img');
    await page.click('#restoreRuns button:has-text("Lưu thumbnail…")');
    await page.waitForFunction(() => window.calls.some(c => c.name === 'restoreThumbSave'));
    await page.waitForFunction(() => /bìa\.png/.test(document.body.textContent));
    assert.equal(await page.locator('#restoreRuns button:has-text("Tạo lại thumbnail")').count(), 1);
    await page.evaluate(() => { window.s.jobs = window.s.jobs.filter(x => x.number !== 900); window.push(); });
    await page.evaluate(() => { delete window.s.restore.stories['Don-nha-1'].output; window.push(); });
    await page.click('#restoreRuns button:has-text("Dựng video")');
    await page.waitForFunction(() => window.calls.some(c => c.name === 'restoreBuild'));
    assert.equal((await calls('restoreBuild'))[0].data.storyId, 'Don-nha-1');

    // «Xóa» video: dùng hộp xóa chung; ô «xóa luôn file đã lưu» mặc định KHÔNG tick, Hủy thì không xóa gì, tick thì gửi deleteFiles:true (file vào Thùng rác ở phía máy).
    await page.evaluate(() => { window.s.active = false; if (window.s.restore) window.s.restore.busy = false; window.push(); });
    const del = () => page.locator('#restoreRuns .restoreRun').first().locator('button:has-text("Xóa")');
    await del().click();
    assert.equal(await page.locator('#deleteFiles').isChecked(), false, 'Dọn nhà: không tick sẵn, tránh xóa file ngoài ý muốn');
    assert.match(await page.locator('.deleteDialog').textContent(), /DonNha\/Don-nha-1/);
    await page.locator('#deleteCancel').click();
    assert.equal((await calls('restoreRemove')).length, 0, 'Hủy thì không gọi xóa');
    await del().click(); await page.locator('#deleteOk').click();
    await page.waitForFunction(() => window.calls.some(c => c.name === 'restoreRemove'));
    assert.deepEqual((await calls('restoreRemove')).at(-1).data, { storyId: 'Don-nha-1', deleteFiles: false }, 'không tick: chỉ bỏ khỏi danh sách');
    await del().click(); await page.locator('#deleteFiles').check(); await page.locator('#deleteOk').click();
    await page.waitForFunction(() => window.calls.filter(c => c.name === 'restoreRemove').length === 2);
    assert.deepEqual((await calls('restoreRemove')).at(-1).data, { storyId: 'Don-nha-1', deleteFiles: true });

    // Tạo khi có 3 tài khoản chạy song song: chia đoạn, có ảnh mốc, meta.seams đúng, mọi cảnh gắn cùng sổ cảnh.
    await page.evaluate(() => { window.s.jobs.length = 0; window.s.settings.dispatchMode = 'parallel'; window.s.settings.accountCount = 3; window.push(); });
    await page.selectOption('#restoreMinutes', '10');
    await page.waitForFunction(() => /Chạy song song 3 đoạn/.test(document.getElementById('restoreCount').textContent));
    await page.click('#restoreCreate');
    await page.waitForFunction(() => window.calls.filter(c => c.name === 'restoreCreate').length >= 2);
    const par = (await calls('restoreCreate')).at(-1).data;
    assert.equal(par.meta.seams.length, 2, 'ba đoạn thì có hai chỗ nối');
    assert.equal(par.jobs.filter(j => j.phase === 'image').length, 2, 'hai ảnh mốc cho hai đoạn sau (ảnh gốc có sẵn nên không tạo ảnh nền)');
    assert.equal(par.jobs.filter(j => j.phase === 'clip').length, 75);
    assert.ok(par.jobs.every(j => j.kind === 'restore'));
    const firstOfSegment = par.jobs.find(j => j.phase === 'clip' && j.number === par.meta.seams[0] + 1);
    assert.ok(firstOfSegment.needs.some(n => n.phase === 'image'), 'đầu đoạn 2 chờ ảnh mốc, không chờ khung cuối của clip trước');
    assert.ok(!firstOfSegment.needs.some(n => n.phase === 'clip'));

    // Google Flow: ô chọn nhà cung cấp, ô dự án, ép 8 giây, chặn tạo khi chưa có đường dẫn, tạo đủ job gắn provider.
    await page.evaluate(() => { window.s.jobs.length = 0; window.s.settings.dispatchMode = 'sequential'; window.s.settings.accountCount = 1; window.push(); });
    assert.equal(await page.locator('#restoreProvider').inputValue(), 'muse', 'mặc định Muse');
    assert.equal(await page.locator('#restoreFlowBox').isVisible(), false, 'Muse: ẩn phần Flow');
    await page.selectOption('#restoreProvider', 'flow');
    assert.equal(await page.locator('#restoreFlowBox').isVisible(), true);
    assert.equal(await page.locator('#restoreSecs').inputValue(), '8');
    assert.equal(await page.locator('#restoreSecs').isDisabled(), true, 'Flow luôn clip 8 giây');
    await page.selectOption('#restoreMinutes', '10');
    const flowText = await page.locator('#restoreCount').textContent();
    assert.match(flowText, /75 clip × 8 giây ≈ 10 phút/);
    assert.match(flowText, /375 tín dụng Flow/, 'Lite: 5 tín dụng mỗi clip');
    assert.match(flowText, /Chạy 3 clip cùng lúc/);
    assert.match(await page.locator('#flowHint').textContent(), /Bước 1/);
    const before = (await calls('restoreCreate')).length;
    await page.click('#restoreCreate');
    await page.waitForFunction(() => /Dán đường dẫn dự án Flow/.test(document.body.textContent));
    assert.equal((await calls('restoreCreate')).length, before, 'chưa có đường dẫn dự án thì không tạo');
    await page.fill('#flowProject', 'https://example.com/x');
    assert.match(await page.locator('#flowHint').textContent(), /phải dạng/);
    assert.equal(await page.locator('#flowOpen').isDisabled(), true);
    await page.fill('#flowProject', 'https://flow.google.com/project/abc-123');
    await page.locator('#flowProject').blur();
    await page.waitForFunction(() => window.calls.some(c => c.name === 'flowSettings' && c.data.flowProjectUrl === 'https://flow.google.com/project/abc-123' && c.data.flowModel === 'lite' && c.data.flowParallel === 3));
    await page.waitForFunction(() => /Bước 2/.test(document.getElementById('flowHint').textContent));
    await page.selectOption('#flowModel', 'fast');
    await page.waitForFunction(() => /750 tín dụng Flow/.test(document.getElementById('restoreCount').textContent));
    await page.selectOption('#flowParallel', '2');
    await page.waitForFunction(() => /Chạy song song 2 đoạn trên 2 luồng Flow/.test(document.getElementById('restoreCount').textContent));
    await page.click('#flowOpen');
    await page.waitForFunction(() => window.calls.some(c => c.name === 'flowOpen'));
    await page.waitForFunction(() => /Cửa sổ Flow đang mở/.test(document.getElementById('flowHint').textContent));
    await page.selectOption('#restoreAspect', '9:16');
    await page.click('#restoreCreate');
    await page.waitForFunction(() => window.calls.filter(c => c.name === 'restoreCreate').length > 0 && window.calls.filter(c => c.name === 'restoreCreate').at(-1).data.meta.provider === 'flow');
    const fl = (await calls('restoreCreate')).at(-1).data;
    assert.ok(fl.jobs.length > 75 && fl.jobs.every(j => j.provider === 'flow' && j.aspect === '9:16'), 'mọi cảnh gắn provider và tỉ lệ');
    assert.equal(fl.jobs.filter(j => j.phase === 'clip').length, 75);
    assert.equal(fl.meta.seams.length, 1, '2 clip cùng lúc = 2 đoạn = 1 chỗ nối');
    assert.ok(fl.jobs.filter(j => j.phase === 'clip').every(j => j.durationSeconds === 8), 'mọi clip Flow dài 8 giây');
    assert.equal(await page.evaluate(() => JSON.parse(localStorage.getItem('museStudio.restore')).provider), 'flow', 'nhớ lựa chọn nhà cung cấp');
    await page.selectOption('#restoreProvider', 'muse');
    assert.equal(await page.locator('#restoreFlowBox').isVisible(), false);
    assert.equal(await page.locator('#restoreSecs').isDisabled(), false, 'về Muse thì mở lại ô giây');
    await page.selectOption('#restoreAspect', '16:9');
    await page.selectOption('#restoreMinutes', '10');

    // Mukbang: chọn là tự đặt 5 phút (bàn tiệc 8 phút), người luôn có, mặc định cố định một góc; nhãn góc quay và nhãn mô tả đổi theo bữa ăn.
    await page.evaluate(() => { document.getElementById('restoreMore').open = true; });
    await page.click('#restoreTheme [data-theme="mukbang_one"]');
    assert.equal(await page.locator('#restoreMinutes').inputValue(), '5', 'mukbang một món: 5 phút');
    assert.equal(await page.locator('#restorePhotoClear').isVisible(), false, 'không mang ảnh nhà sang Mukbang');
    assert.equal(await page.locator('#restorePlace').inputValue(), '', 'không mang mô tả căn nhà sang bữa ăn');
    assert.equal(await page.locator('#restorePerson').isChecked(), true);
    assert.equal(await page.locator('#restorePerson').isDisabled(), true, 'mukbang: luôn có người ăn');
    assert.equal(await page.locator('#restoreCamera').inputValue(), 'fixed', 'mukbang: mặc định cố định một góc');
    assert.equal(await page.locator('#restoreCamera').isDisabled(), false);
    assert.deepEqual(await page.$$eval('#restoreCamera option', els => els.map(e => e.textContent)), ['Xen kẽ trung cảnh và cận miếng ăn (cứ 3 cảnh cắt một lần)', 'Cố định một góc trung cảnh (khuyên dùng, giống nhau nhất)']);
    assert.match(await page.locator('#restorePlaceLabel').textContent(), /Mô tả bàn ăn và món ăn/);
    assert.match(await page.locator('#restoreHint').textContent(), /ngồi vào bàn → miếng đầu tiên .* đĩa sạch bóng/);
    assert.match(await page.locator('#restoreHint').textContent(), /tiếng nhai, tiếng đũa/);
    assert.match(await page.locator('#restorePlace').getAttribute('placeholder'), /tô mì cay/);
    assert.match(await page.locator('#restoreCount').textContent(), /38 cảnh × 8 giây/);
    assert.match(await page.locator('#restorePersonDesc').getAttribute('placeholder'), /woman .* cream-colored top/);
    await page.click('#restoreTheme [data-theme="mukbang_feast"]');
    assert.equal(await page.locator('#restoreMinutes').inputValue(), '8', 'bàn tiệc: 8 phút');
    assert.match(await page.locator('#restoreCount').textContent(), /60 cảnh × 8 giây/);
    await page.click('#restoreTheme [data-theme="mukbang_one"]');
    await page.selectOption('#restoreMinutes', '2');
    await page.fill('#restorePlace', 'bàn gỗ sáng, tô phở bò, đũa tre');
    await page.fill('#restoreName', 'Ăn phở bò');
    await page.click('#restoreCreate');
    await page.waitForFunction(() => window.calls.filter(c => c.name === 'restoreCreate').at(-1).data.meta.theme === 'mukbang_one');
    const mk = (await calls('restoreCreate')).at(-1).data;
    const mkClips = mk.jobs.filter(j => j.phase === 'clip');
    assert.equal(mkClips.length, 15, '2 phút = 15 cảnh, mỗi bước một cảnh');
    assert.ok(mkClips.every(j => /^MEAL SCENE \(identical in every clip\): bàn gỗ sáng, tô phở bò, đũa tre\.$/m.test(j.prompt) && /sounds of eating/.test(j.prompt) && !/hard hat|time-lapse/.test(j.prompt)), 'mọi cảnh là cảnh ăn');
    assert.ok(mkClips.every(j => /woman/.test(j.prompt)), 'mặc định người nữ');
    assert.equal(mk.meta.name, 'Ăn phở bò');
    assert.match(mk.idBase, /^An-pho-bo/);
    assert.equal(mk.meta.theme, 'mukbang_one');
    await page.click('#restorePhoto');
    await page.waitForFunction(() => /Ảnh đã chọn là mẫu chính/.test(document.getElementById('restoreCount').textContent));
    await page.selectOption('#restoreParallel', 'auto');
    const beforeMealRef = (await calls('restoreCreate')).length;
    await page.click('#restoreCreate');
    await page.waitForFunction(n => window.calls.filter(c => c.name === 'restoreCreate').length > n, beforeMealRef);
    const mr = (await calls('restoreCreate')).at(-1).data;
    assert.equal(mr.meta.parallel, 1, 'ảnh tham chiếu + tự động khóa thành một chuỗi; main không tách');
    assert.deepEqual(mr.meta.seams, []);
    assert.equal(mr.jobs[0].phase, 'clip');
    assert.match(mr.jobs[0].prompt, /^SOURCE MEAL LOCK:/m);
    assert.deepEqual(mr.jobs[0].refList, [{ file: 'C:\\Refs\\nha.jpg' }]);
    assert.deepEqual(mr.jobs[1].refList, [{ phase: 'clip', number: 1, part: 'lastFrame' }, { file: 'C:\\Refs\\nha.jpg' }]);
    await page.click('#restorePhotoClear');
    await page.evaluate(() => { window.s.jobs.length = 0; window.s.restore.stories = {}; window.push(); });
    await page.click('#restoreTheme [data-theme="house_full"]');
    await page.selectOption('#restoreMinutes', '10');
    assert.equal(await page.locator('#restoreCamera').isDisabled(), true, 'về nhà: lại ép xen kẽ góc');
    assert.deepEqual(await page.$$eval('#restoreCamera option', els => els.map(e => e.textContent)), ['Đổi góc theo công việc (khuyên dùng)', 'Cố định một góc (giống nhau nhất)'], 'nhãn góc quay trả về như cũ');
    assert.match(await page.locator('#restorePlaceLabel').textContent(), /Mô tả nơi chốn/);
    assert.match(await page.locator('#restorePhotoName').textContent(), /nha\.jpg/, 'về nhà khôi phục ảnh nhà');
    assert.match(await page.locator('#restorePlace').inputValue(), /căn nhà gạch/, 'về nhà khôi phục mô tả');
    await page.evaluate(() => { const original = window.studio.invoke; window.studio.invoke = async (n,d) => n === 'images' ? ['C:\\Refs\\portrait.jpg'] : original(n,d); });
    await page.click('#restorePortrait');
    await page.waitForFunction(() => /portrait\.jpg/.test(document.getElementById('restorePortraitHint').textContent));
    assert.match(await page.locator('#restorePhotoName').textContent(), /nha\.jpg/, 'chọn ảnh mặt không thay ảnh bối cảnh');
    assert.equal(await page.locator('#restoreFaceless').isChecked(), false);
    await page.click('#restorePortraitClear');
    assert.equal(await page.locator('#restorePortraitClear').isVisible(), false);


    // Bố cục gọn: các ô chọn nằm cùng hàng (không mỗi ô một hàng dài), và khung nhập tự thu gọn khi bắt đầu chạy.
    const box = id => page.locator(id).evaluate(e => { const r = e.closest('label').getBoundingClientRect(); return { y: Math.round(r.top), w: Math.round(r.width) }; });
    const [bMin, bProv, bWho] = [await box('#restoreMinutes'), await box('#restoreProvider'), await box('#restoreWho')];
    assert.ok(Math.abs(bMin.y - bProv.y) <= 4 && Math.abs(bMin.y - bWho.y) <= 4, 'độ dài, nhà cung cấp, người trong video cùng một hàng: ' + JSON.stringify([bMin, bProv, bWho]));
    assert.ok(bProv.w < 420 && bWho.w < 420, 'ô chọn không kéo dài hết chiều ngang');
    assert.equal(await page.locator('#restoreForm').evaluate(e => e.open), true, 'chưa chạy thì khung nhập mở');
    await page.evaluate(() => { window.s.jobs.length = 0; window.s.active = false; window.push(); });
    await page.waitForFunction(() => document.getElementById('restoreRunHint').hidden === true);
    assert.equal(await page.locator('#restoreRunHint').isVisible(), false);
    if (process.env.SHOT) { await page.locator('#restorePanel').scrollIntoViewIfNeeded(); await page.screenshot({ path: process.env.SHOT + '-form.png' }); }
    await page.evaluate(() => {
      window.s.active = true;
      window.s.jobs = [1, 2, 3, 4].map(n => ({ id: 'z' + n, kind: 'restore', storyId: 'Z1', phase: 'clip', number: n, title: 'c' + n, prompt: 'p', status: n < 3 ? 'completed' : n === 3 ? 'running' : 'pending', stage: 'pending' }));
      window.s.settings.restoreStories = { Z1: {} }; window.s.restore.stories = { Z1: { name: 'Thử' } };
      window.push();
    });
    await page.waitForFunction(() => document.getElementById('restoreForm').open === false);
    assert.equal(await page.locator('#restoreRuns').isVisible(), true, 'phần tiến độ vẫn hiện khi thu gọn khung nhập');
    assert.match(await page.locator('#restoreRunHint').textContent(), /Đang chạy · 2\/4 cảnh · 50%/);
    assert.equal(await page.locator('#restoreIdleHint').isVisible(), false);
    await page.evaluate(() => { window.s.active = false; window.s.jobs = []; window.s.restore.stories = {}; window.push(); });
    if (process.env.SHOT) await page.screenshot({ path: process.env.SHOT + '-running.png' });
    await page.waitForFunction(() => document.getElementById('restoreRunHint').hidden === true);
    await page.evaluate(() => { document.getElementById('restoreForm').open = true; });

    // Tiếng Anh: chữ động đổi theo ngôn ngữ.
    await page.evaluate(() => { localStorage.setItem('testLang', 'en'); });
    await page.reload();
    await page.waitForSelector('#navRestore');
    await page.click('#navRestore');
    await page.waitForSelector('#restoreTheme .chip');
    assert.match(await page.locator('#restoreTheme .chip').first().textContent(), /^Abandoned house · the whole house/);
    assert.match(await page.locator('#restoreHint').textContent(), /WIDE view/);
    assert.match(await page.locator('#navRestore').textContent(), /House cleanup · Survival/);
    assert.match(await page.locator('#restoreCount').textContent(), /\d+ scenes × \d+ s/);
    assert.match(await page.locator('#restoreCreate').textContent(), /Create and run automatically/);
    assert.match(await page.locator('#restoreFacelessLine').textContent(), /Hide the face/);
    assert.match(await page.locator('#navRestore').textContent(), /Mukbang/);
    await page.click('#restoreTheme [data-theme="mukbang_feast"]');
    assert.match(await page.locator('#restoreTheme [data-theme="mukbang_feast"]').textContent(), /^Mukbang · feast table/);
    assert.match(await page.locator('#restoreHint').textContent(), /sounds of chewing and chopsticks are kept/);
    assert.match(await page.locator('#restorePlaceLabel').textContent(), /Describe the table and the food/);
    assert.deepEqual(await page.$$eval('#restoreCamera option', els => els.map(e => e.textContent)), ['Alternate medium shot and close-up of the bite (a cut every 3 scenes)', 'One fixed medium shot (recommended, most consistent)']);
    assert.match(await page.locator('#restoreCount').textContent(), /60 scenes × 8 s/);
    assert.equal(errors.length, 0, errors.join('\n'));
    console.log('restore tab smoke ok');
  } finally { await browser.close(); server.close(); }
})().catch(e => { console.error(e); process.exit(1); });
