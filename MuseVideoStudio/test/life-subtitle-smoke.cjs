// Giao diện thật (Chromium) của phụ đề truyện chiến tranh: chọn font / cỡ / vị trí, khung xem trước đổi theo, nhớ lựa chọn, và gửi đúng sang lệnh dựng video.
// Dùng chung khung thử của life-thumb-smoke (IPC giả, không chạy Blender/FFmpeg).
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
    const rel = decodeURIComponent(req.url.split('?')[0]).replace(/^\/+/, '') || 'index.html', fontRel = rel.startsWith('fonts-test/') ? rel.slice(11) : '', file = fontRel ? path.resolve(root, '../assets/fonts', fontRel) : path.resolve(root, rel);
    if (!file.startsWith(root + path.sep) && !fontRel) { res.writeHead(403); return res.end(); }
    try { const data = await fs.readFile(file); res.setHeader('Content-Type', types[path.extname(file)] || 'application/octet-stream'); res.end(data); } catch { res.writeHead(404); res.end(); }
  });
  await new Promise(r => server.listen(0, '127.0.0.1', r));
  const browser = await pw.chromium.launch({ executablePath: process.env.CHROMIUM_PATH || undefined, headless: true, args: ['--no-sandbox'] });
  const script = sampleScript();
  const openPage = async lang => {
    const page = await browser.newPage({ viewport: { width: 1450, height: 2400 } }), errors = [];
    page.errors = errors;
    await page.exposeFunction('nodeFont', async id => { try { return Array.from(await fs.readFile(path.join(__dirname, '..', 'assets', 'fonts', id + '.ttf'))); } catch { return null; } });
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
          if (name === 'lifeFont') { const arr = await window.nodeFont(data.id || 'montserrat'); return arr ? { id: data.id, bytes: new Uint8Array(arr) } : null; }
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
    const box = () => page.evaluate(() => { const b = document.getElementById('lifeSubPreview'), t = document.getElementById('lifeSubPreviewText'), cs = getComputedStyle(t); return { h: b.clientHeight, fs: parseFloat(cs.fontSize), bottom: parseFloat(cs.bottom), family: cs.fontFamily, weight: cs.fontWeight, text: t.textContent, out: document.getElementById('lifeSubSizeOut').textContent, pout: document.getElementById('lifeSubPosOut').textContent }; });
    const set = (id, v) => page.locator('#' + id).evaluate((el, v) => { el.value = v; el.dispatchEvent(new Event('input', { bubbles: true })); el.dispatchEvent(new Event('change', { bubbles: true })); }, v);

    // 1) Danh sách font đủ, font thiếu dấu tiếng Việt có dấu *
    const opts = await page.locator('#lifeSubFont option').evaluateAll(o => o.map(x => [x.value, x.textContent]));
    assert.ok(opts.length >= 15, 'nhiều font: ' + opts.length);
    assert.equal(opts[0][0], '');
    assert.ok(opts.find(o => o[0] === 'cinzel')[1].endsWith(' *') && !opts.find(o => o[0] === 'oswald')[1].endsWith(' *'));
    const first = await box();
    assert.equal(first.out, '100%'); assert.ok(first.h > 150, 'khung xem trước 16:9: ' + first.h);
    assert.equal(first.fs, Math.round(first.h * 64 / 1080), 'chữ đúng tỉ lệ như video');

    // 2) Đổi font → xem trước đổi sang font thật nạp từ byte (không bị CSP chặn)
    await set('lifeSubFont', 'oswald');
    await page.waitForFunction(() => /MuseSub-oswald/.test(getComputedStyle(document.getElementById('lifeSubPreviewText')).fontFamily));
    assert.ok(await page.evaluate(() => document.fonts.check('16px "MuseSub-oswald"')), 'font đã nạp');
    assert.match((await box()).text, /đại úy/, 'font có dấu tiếng Việt thì xem trước bằng tiếng Việt');
    await set('lifeSubFont', 'cinzel');
    await page.waitForFunction(() => /MuseSub-cinzel/.test(getComputedStyle(document.getElementById('lifeSubPreviewText')).fontFamily));
    assert.match((await box()).text, /captain/, 'font thiếu dấu thì xem trước bằng tiếng Anh');

    // 3) Cỡ và vị trí
    await set('lifeSubSize', '1.5');
    const big = await box();
    assert.equal(big.out, '150%'); assert.equal(big.fs, Math.round(big.h * 64 / 1080 * 1.5));
    const b0 = big.bottom;
    await set('lifeSubPos', '0.7');
    const high = await box();
    assert.equal(high.pout, '70%'); assert.ok(high.bottom > b0, 'kéo vị trí lên thì chữ cao hơn: ' + b0 + ' → ' + high.bottom);

    if (process.env.SUB_SHOT) {
      await page.evaluate(() => { for (let n = document.getElementById('lifeSubFont'); n; n = n.parentElement) if (n.tagName === 'DETAILS') n.open = true; });
      await page.locator('#lifeSubFont').locator('xpath=ancestor::div[1]').screenshot({ path: process.env.SUB_SHOT });
    }
    // 4) Nhớ lựa chọn và gửi sang lệnh dựng
    const saved = await page.evaluate(() => JSON.parse(localStorage.getItem('museStudio.life')));
    assert.deepEqual([saved.subFont, Number(saved.subSize), Number(saved.subPos)], ['cinzel', 1.5, 0.7]);
    await page.locator('#lifeRuns button:has-text("Dựng lại")').click();
    assert.deepEqual((await calls('lifeRender')).at(-1).data.subtitle, { font: 'cinzel', size: 1.5, pos: 0.7, cards: true, edit: true });

    // 5) Mở lại app: lựa chọn còn nguyên
    await page.reload();
    await page.waitForSelector('#lifeSubFont', { state: 'attached' });
    await page.waitForFunction(() => document.querySelectorAll('#lifeSubFont option').length > 10);
    assert.equal(await page.locator('#lifeSubFont').inputValue(), 'cinzel');
    assert.equal(await page.locator('#lifeSubSize').inputValue(), '1.5');
    assert.equal(await page.locator('#lifeSubPos').inputValue(), '0.7');
    assert.deepEqual(page.errors, []);

    // 6) Tiếng Anh
    const en = await openPage('en');
    await en.waitForSelector('#lifeSubFont', { state: 'attached' });
    await en.waitForFunction(() => document.querySelectorAll('#lifeSubFont option').length > 10);
    assert.equal(await en.locator('label:has(#lifeSubFont)').evaluate(l => l.firstChild.textContent.trim()), 'Subtitle font');
    assert.equal(await en.locator('#lifeSubFont option[value="oswald"]').textContent(), 'Oswald Bold · narrow, news style');
    assert.deepEqual(en.errors, []);
    console.log('life-subtitle-smoke: ok');
  } finally { await browser.close(); server.close(); }
})().catch(e => { console.error(e); process.exit(1); });
