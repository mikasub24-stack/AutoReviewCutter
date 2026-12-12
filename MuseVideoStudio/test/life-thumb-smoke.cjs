// Giao diện thật (Chromium) của tab «Truyện đời thường»: nút «Tạo 3 ảnh bìa» lấy 3 ảnh JPEG 1920×1080 qua IPC Blender và phủ chữ, gửi từng ảnh qua IPC giả,
// hiện thư viện ảnh, «Vẽ lại chữ» đổi chữ, «Lưu…» gọi lệnh lưu. Không gọi Muse, không chạy FFmpeg.
const pw = (() => { try { return require('playwright-core'); } catch { return require('playwright'); } })();
const http = require('http'), fs = require('fs/promises'), path = require('path'), assert = require('assert/strict');
const Plan = require('../src/life-plan.js');

// Truyện thử 8 cảnh có nét mặt mạnh ở nhiều cảnh để chọn được 3 khoảnh khắc khác nhau.
function sampleScript() {
  const places = ['train', 'cafe', 'home', 'office', 'museum', 'street', 'park', 'home'];
  const faces = [['worried', 'smile'], ['stiff', 'sad'], ['surprise', 'worried'], ['sad', 'sad'], ['laugh', 'smile'], ['sad', 'think'], ['surprise', 'grin'], ['smile', 'smile']];
  const sentence = 'It happened on an ordinary Tuesday morning, on an ordinary train. I was holding the rail a little tighter than before. “Why did you never tell me?” she asked.';
  const outline = Plan.parseOutline(JSON.stringify({ title: 'The Letter I Carried For Forty Years', hook: 'I waited forty years for an answer.', cast: [{ id: 'me', role: 'elder_man' }, { id: 'anna', role: 'elder_woman' }], scenes: Array.from({ length: 12 }, (_, i) => ({ n: i + 1, place: places[i % 8], tod: ['morning', 'day', 'evening', 'night'][i % 4], title: 'Moment ' + (i + 1), summary: 's' + i })) }), Plan.options({ minutes: 6 }));
  const items = new Map();
  for (let n = 1; n <= 12; n++) {
    const P = Plan.PLACES[places[(n - 1) % 8]], f = faces[(n - 1) % 8];
    items.set(n, { n, narration: `Scene ${n}: ${sentence}`, cam: 'push', mood: 'warm', extras: 2, actors: [
      { id: 'me', at: P.stands[0], beats: [{ s: 0, pose: 'stand', face: 'neutral' }, { s: 1, pose: 'stand', face: f[0], fx: n % 2 ? 'exclaim' : undefined }] },
      { id: 'anna', at: P.stands[1], beats: [{ s: 0, pose: 'stand', face: 'smile', look: 'me' }, { s: 2, pose: 'stand', face: f[1], look: 'me' }] }] });
  }
  const script = Plan.assemble(outline, items);      // dạng thô như file kich-ban.json (có beats): giao diện tự chuẩn hóa khi dựng ảnh bìa
  script.scenes = script.scenes.slice(0, 8);
  return script;
}

(async () => {
  const root = path.join(__dirname, '../src');
  const types = { '.js': 'application/javascript', '.css': 'text/css', '.html': 'text/html', '.svg': 'image/svg+xml', '.jpg': 'image/jpeg', '.otf': 'font/otf', '.ttf': 'font/ttf' };
  const server = http.createServer(async (req, res) => {
    const rel = decodeURIComponent(req.url.split('?')[0]).replace(/^\/+/, '') || 'index.html', file = path.resolve(root, rel);
    if (!file.startsWith(root + path.sep)) { res.writeHead(403); return res.end(); }
    try { const data = await fs.readFile(file); res.setHeader('Content-Type', types[path.extname(file)] || 'application/octet-stream'); res.end(data); } catch { res.writeHead(404); res.end(); }
  });
  await new Promise(r => server.listen(0, '127.0.0.1', r));
  const browser = await pw.chromium.launch({ executablePath: process.env.CHROMIUM_PATH || undefined, headless: true, args: ['--no-sandbox'] });
  const script = sampleScript();
  const openPage = async lang => {
    const page = await browser.newPage({ viewport: { width: 1450, height: 2400 } }), errors = [];
    page.errors = errors;
    page.on('pageerror', e => errors.push(e.message)); page.on('console', m => { if (m.type() === 'error' && !/Not allowed to load local resource/.test(m.text())) errors.push('console: ' + m.text()); }); page.on('dialog', d => d.accept());
    await page.addInitScript(({ script, lang }) => {
      localStorage.setItem('museStudio.language', lang); localStorage.setItem('museStudio.mode', 'life');
      const s = {
        version: '1.26.1', active: false, paused: true, jobs: [],
        license: { status: 'active', plan: 'lifetime', longTerm: true, paid: true, device: 'T', expiresAt: Date.now() + 86400000 * 365, message: 'Đã kích hoạt key (gói Năm).' },
        story: { busy: false, progress: '', error: '', output: '', srt: '', notes: [], voice: { setupBusy: false, setupMessage: '', setupError: '', ready: { edge: true, clone: false }, platform: 'win32', edgeVoices: [{ id: 'en-US-GuyNeural', lang: 'en', language: 'Tiếng Anh', name: 'Guy (nam) · en-US' }], clones: [] } },
        restore: { busy: false, stories: {} }, wild: { busy: false, stories: {}, write: {}, build: {} }, pair: { busy: false, stories: {}, write: {} }, maphist: { runs: {} }, flow: { open: false, opening: false },
        life: { busy: false, phase: '', progress: '', error: '', runId: '', write: {}, build: {}, runs: { story1: {
          name: 'The Letter I Carried For Forty Years', title: 'The Letter I Carried For Forty Years', status: 'done', style: 'flat', scenes: 8, seconds: 120, createdAt: 1, output: 'C:\\Videos\\TruyenDoiThuong\\story1\\v.mp4',
          titleList: { titles: [{ t: 'The Letter I Carried For Forty Years Before I Dared Open It' }], best: 1, safe: 1, reason: '', thumbs: ['SHE NEVER CALLED', 'WHO WAS HE?', 'I WAS WRONG'], at: 5 } } } },
        settings: { browserChoice: 'builtin', browserPath: '', output: 'C:\\Videos', ffmpeg: 'ffmpeg', accountCount: 1, composer: 'textarea', fileInput: 'input[type=file]', submit: 'button[type=submit]' }
      };
      window.calls = []; window.s = s; window.thumbs = {}; let listener, n = 0;
      window.push = () => listener(structuredClone(s));
      const b64 = bytes => { let t = ''; for (let i = 0; i < bytes.length; i += 8192) t += String.fromCharCode(...bytes.subarray(i, i + 8192)); return btoa(t); };
      window.studio = {
        onUpdate: fn => listener = fn,
        invoke: async (name, data) => {
          window.calls.push({ name, data: name === 'lifeThumbSet' ? { ...data, image: undefined, bytes: data.image.length } : JSON.parse(JSON.stringify(data ?? null)) });
          if (name === 'lifeMake') {
            s.life.runs.fresh = { name: 'My Family Tried to Sell The House', storyRecipe: 'house', mode:data.mode, minutes:data.minutes, status: 'script', createdAt: 2, scenes: 12 };
            setTimeout(window.push, 0);
            return { runId: 'fresh' };
          }
          if (name === 'lifeScript') return { script, issues: [], meta: s.life.runs[data.runId] };
          if (name === 'lifeChooseBlender') return {path:'C:/Blender/blender.exe'};
          if (name === 'lifeBlenderThumb') {
            const c=document.createElement('canvas');c.width=640;c.height=360;
            const g=c.getContext('2d'), n=Number(data.index||data.scene||0);
            const grad=g.createLinearGradient(0,0,640,360);
            grad.addColorStop(0,['#abb882','#826781','#648fad'][n%3]);grad.addColorStop(1,'#1f284d');
            g.fillStyle=grad;g.fillRect(0,0,640,360);g.fillStyle='#eedeba';
            g.fillRect(Number(data.seconds||1)*45,n*40+30,200,141);
            return {image:new Uint8Array(await (await new Promise(r=>c.toBlob(r,'image/jpeg'))).arrayBuffer())};
          }
          if (name === 'lifeThumbSet') {
            window.thumbs[data.index] = b64(data.image);
            const run = s.life.runs[data.runId]; run.thumbs = run.thumbs || [null, null, null];
            run.thumbs[data.index] = { file: 'C:\\Videos\\TruyenDoiThuong\\' + data.runId + '\\anh-bia\\anh-bia-' + (data.index + 1) + '.jpg', text: String(data.text).trim(), spec: data.spec, at: ++n };
            setTimeout(window.push, 0);
            return { file: run.thumbs[data.index].file };
          }
          if (name === 'lifeThumbSave') return { file: 'C:\\Users\\me\\Downloads\\t.jpg' };
          return structuredClone(s);
        }
      };
    }, { script, lang });
    await page.goto(`http://127.0.0.1:${server.address().port}/`);
    await page.waitForSelector('#navLife');
    await page.evaluate(() => window.push());      // IPC giả trả ngay nên lần vẽ đầu chạy trước khi life-ui.js nạp xong; app thật có độ trễ IPC nên không gặp
    return page;
  };
  try {
    const page = await openPage('vi');
    const calls = name => page.evaluate(n => window.calls.filter(c => c.name === n), name);
    await page.waitForSelector('#lifeRuns .restoreRun');
    assert.equal(await page.locator('#lifePanel').isVisible(), true);
    assert.equal(await page.locator('#lifeWorkers').getAttribute('type'),'hidden');
    await page.locator('#lifeBlender').click();
    assert.equal((await calls('lifeChooseBlender')).length,1);
    await page.locator('#lifeMusicVol').evaluate(el => { el.value = '0'; el.dispatchEvent(new Event('input', { bubbles: true })); });
    await page.locator('#lifeRuns button:has-text("Dựng lại")').click();
    assert.equal((await calls('lifeRender')).at(-1).data.workers,0);
    assert.equal((await calls('lifeRender')).at(-1).data.style,'clear');
    assert.equal((await calls('lifeRender')).at(-1).data.musicVolume, 0, '0% phải tắt nhạc, không quay về 18%');
    assert.equal(await page.evaluate(() => JSON.parse(localStorage.getItem('museStudio.life')).musicVolume), 0, 'lưu đúng 0% cho lần mở app sau');

    assert.equal(await page.locator('#lifeRuns .lifeThumbs').count(), 0, 'chưa vẽ thì chưa có thư viện ảnh bìa');
    const make = page.locator('#lifeRuns button:has-text("Tạo 3 ảnh bìa")');
    assert.equal(await make.count(), 1, 'có nút tạo ảnh bìa trên thẻ truyện');

    // 1) Bấm nút → 3 ảnh JPEG đúng cỡ gửi về, mỗi ảnh một khoảnh khắc, chữ lấy từ Muse.
    await make.click();
    await page.waitForFunction(() => window.calls.filter(c => c.name === 'lifeThumbSet').length === 3, null, { timeout: 60000 });
    const sets = await calls('lifeThumbSet');
    assert.deepEqual((await calls('lifeBlenderThumb')).map(c=>c.data.index),[0,1,2]);
    assert.deepEqual(sets.map(c => c.data.index), [0, 1, 2]);
    assert.deepEqual(sets.map(c => c.data.text), ['SHE NEVER CALLED', 'WHO WAS HE?', 'I WAS WRONG'], 'chữ do Muse viết');
    assert.deepEqual(sets.map(c => c.data.spec.type), ['close', 'two', 'close']);
    assert.equal(new Set(sets.map(c => c.data.spec.scene)).size, 3, 'mỗi ảnh một cảnh');
    for (const c of sets) assert.ok(c.data.bytes > 2000 && c.data.bytes <= 1900000, 'dung lượng ảnh: ' + c.data.bytes);
    for (let i = 0; i < 3; i++) {
      const buf = Buffer.from(await page.evaluate(k => window.thumbs[k], i), 'base64');
      assert.equal(buf[0], 0xff); assert.equal(buf[1], 0xd8, 'là JPEG');
      let w = 0, h = 0;
      for (let p = 2; p + 9 < buf.length;) { if (buf[p] !== 0xff) { p++; continue; } const m = buf[p + 1]; if (m >= 0xc0 && m <= 0xc2) { h = buf.readUInt16BE(p + 5); w = buf.readUInt16BE(p + 7); break; } p += 2 + buf.readUInt16BE(p + 2); }
      assert.deepEqual([w, h], [1920, 1080], 'ảnh bìa 1920×1080');
      if (process.env.THUMB_OUT) await fs.writeFile(path.join(process.env.THUMB_OUT, `ui-thumb-${i + 1}.jpg`), buf);
    }
    await page.waitForFunction(() => document.querySelectorAll('#lifeRuns .lifeThumb').length === 3);
    assert.equal(await page.locator('#lifeRuns .lifeThumb').count(), 3, 'thư viện có 3 ảnh');
    assert.deepEqual(await page.locator('#lifeRuns .lifeThumb input').evaluateAll(l => l.map(i => i.value)), ['SHE NEVER CALLED', 'WHO WAS HE?', 'I WAS WRONG']);
    assert.match(await page.locator('#lifeRuns .lifeThumb img').first().getAttribute('src'), /anh-bia-1\.jpg\?v=\d+$/);
    assert.equal(await page.locator('#lifeRuns button:has-text("Vẽ lại 3 ảnh bìa")').count(), 1, 'nút đổi thành «Vẽ lại 3 ảnh bìa»');
    assert.equal(await page.locator('#lifeRuns button:has-text("Tạo 3 ảnh bìa")').count(), 0);

    // 2) Sửa chữ ảnh 2 rồi «Vẽ lại chữ»: chỉ ảnh đó được vẽ lại, giữ nguyên khoảnh khắc.
    const firstSpec = sets[1].data.spec;
    await page.locator('#lifeRuns .lifeThumb').nth(1).locator('input').fill('NEW TEXT HERE');
    await page.locator('#lifeRuns .lifeThumb').nth(1).locator('button:has-text("Vẽ lại chữ")').click();
    await page.waitForFunction(() => window.calls.filter(c => c.name === 'lifeThumbSet').length === 4, null, { timeout: 30000 });
    const again = (await calls('lifeThumbSet'))[3];
    assert.equal(again.data.index, 1); assert.equal(again.data.text, 'NEW TEXT HERE'); assert.deepEqual(again.data.spec, firstSpec, 'cùng cảnh, cùng giây, cùng nhân vật');
    await page.waitForFunction(() => document.querySelectorAll('#lifeRuns .lifeThumb input')[1].value === 'NEW TEXT HERE');

    // 3) «Lưu…» ảnh 1 gọi lệnh lưu đúng số thứ tự.
    await page.locator('#lifeRuns .lifeThumb').nth(0).locator('button:has-text("Lưu…")').click();
    await page.waitForFunction(() => window.calls.some(c => c.name === 'lifeThumbSave'));
    assert.deepEqual((await calls('lifeThumbSave'))[0].data, { runId: 'story1', index: 0 });
    assert.deepEqual(page.errors, [], 'không lỗi trong trang: ' + page.errors.join(' | '));

    // 4) Chưa có chữ do Muse (truyện cũ): vẫn vẽ đủ 3 ảnh với chữ lấy từ truyện / tiêu đề.
    await page.evaluate(() => { const r = window.s.life.runs.story1; delete r.titleList; delete r.thumbs; window.calls.length = 0; window.push(); });
    await page.waitForSelector('#lifeRuns button:has-text("Tạo 3 ảnh bìa")');
    await page.click('#lifeRuns button:has-text("Tạo 3 ảnh bìa")');
    await page.waitForFunction(() => window.calls.filter(c => c.name === 'lifeThumbSet').length === 3, null, { timeout: 60000 });
    const old = await calls('lifeThumbSet');
    assert.ok(old.every(c => c.data.text && c.data.text.split(' ').length <= 5), 'chữ dự phòng ngắn: ' + old.map(c => c.data.text).join(' | '));
    assert.ok(old.some(c => /Why did you never tell me|Letter/i.test(c.data.text)), 'lấy từ câu thoại hoặc tiêu đề: ' + old.map(c => c.data.text).join(' | '));
    await page.close();

    // Browser contract: preview goes through Blender IPC, including unsaved settings and seek.
    const pv = await openPage('vi');
    await pv.locator('#lifeRuns button').filter({ hasText: /Xem.*sửa/i }).first().click();
    await pv.waitForSelector('#lifeEditor[open]');
    const card = pv.locator('#lifeScenes details').first();
    await card.locator('summary').click();
    await card.locator('select').nth(0).selectOption('garden');
    await card.getByRole('button',{name:'Xem thử hình'}).click();
    await pv.waitForFunction(()=>document.getElementById('lifePreview').naturalWidth===640);
    const first=await pv.locator('#lifePreview').getAttribute('src');
    const slider=pv.locator('#lifePreviewTime');
    await slider.evaluate(e=>{e.value='2.25';e.dispatchEvent(new Event('change'));});
    await pv.waitForFunction(old=>document.getElementById('lifePreview').getAttribute('src')!==old,first);
    const prior=await pv.evaluate(()=>window.calls.filter(c=>c.name==='lifeBlenderThumb').at(-1).data);
    assert.equal(prior.preview,true);assert.equal(prior.scene,0);assert.equal(prior.seconds,2.25);
    assert.equal(prior.script.scenes[0].place,'garden');
    assert.deepEqual(pv.errors,[]);
    await pv.close();

    const auto = await openPage('vi');
    assert.equal(await auto.locator('#lifeTopic').inputValue(), '');
    assert.equal(await auto.locator('#lifeAuto').isChecked(), true);
    await auto.locator('#lifeCreate').click();
    await auto.locator('#lifeRuns').getByText('Kiểu kể: Gia đình: ai được quyền quyết định?', { exact: true }).waitFor();
    const autoData = await auto.evaluate(() => window.calls.find(x => x.name === 'lifeMake').data);
    assert.equal(autoData.topic, ''); assert.equal(autoData.category, ''); assert.equal(autoData.auto, true);
    if (!(await auto.locator('#lifeForm').evaluate(el=>el.open))) await auto.locator('#lifeForm > summary').click();
    await auto.locator('#lifeMode').selectOption('film2d');
    assert.deepEqual(await auto.locator('#lifeMinutes option').evaluateAll(x=>x.map(o=>o.value)),['15','20']);
    await auto.locator('#lifeMinutes').selectOption('20');
    await auto.locator('#lifeCreate').click();
    const filmData = await auto.evaluate(() => window.calls.filter(x=>x.name==='lifeMake').at(-1).data);
    assert.equal(filmData.mode,'film2d'); assert.equal(filmData.minutes,20);
    await auto.locator('#lifeRuns').getByText('Phim 3D · 20 phút', { exact:true }).waitFor();
    assert.deepEqual(auto.errors, []);
    await auto.close();

    // 5) Bản tiếng Anh.
    const en = await openPage('en');
    await en.waitForSelector('#lifeRuns .restoreRun');
    assert.equal(await en.locator('#lifeRuns button:has-text("Create 3 thumbnails")').count(), 1, 'nút có bản tiếng Anh');
    await en.click('#lifeRuns button:has-text("Create 3 thumbnails")');
    await en.waitForFunction(() => document.querySelectorAll('#lifeRuns .lifeThumb').length === 3, null, { timeout: 60000 });
    assert.equal(await en.locator('#lifeRuns button:has-text("Redraw text")').count(), 3);
    assert.equal(await en.locator('#lifeRuns button:has-text("Save…")').count(), 3);
    assert.equal(await en.locator('#lifeRuns button:has-text("Redraw the 3 thumbnails")').count(), 1);
    assert.deepEqual(en.errors, []);
    console.log('life-thumb-smoke: ok');
  } finally { await browser.close(); server.close(); }
})().catch(e => { console.error(e); process.exit(1); });
