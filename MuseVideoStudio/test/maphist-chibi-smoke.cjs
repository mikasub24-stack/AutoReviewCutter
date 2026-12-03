// Nhân vật chibi vẽ bằng trình duyệt thật: có ảnh chibi (nền đen) thì khung hình khác hẳn khung không có, ở cả 3 kiểu hình và cả hai khung ngang / dọc;
// ảnh trống (toàn đen) hoặc hỏng thì bị bỏ qua, khung ra y như không có chibi và không lỗi trang.
const pw = (() => { try { return require('playwright-core'); } catch { return require('playwright'); } })();
const http = require('http'), fs = require('fs/promises'), zlib = require('zlib'), path = require('path'), assert = require('assert/strict');
(async () => {
  const src = path.join(__dirname, '../src');
  const world = zlib.gunzipSync(await fs.readFile(path.join(src, 'assets/maphist/world.json.gz')));
  const categories = JSON.parse(await fs.readFile(path.join(__dirname, '../tools/maphist-categories.json'), 'utf8'));
  const type = n => n.endsWith('.ttf') ? 'font/ttf' : n.endsWith('.otf') ? 'font/otf' : n.endsWith('.js') ? 'application/javascript' : 'text/html';
  const server = http.createServer(async (req, res) => {
    if (req.url === '/world.json') { res.setHeader('Content-Type', 'application/json'); return res.end(world); }
    const name = req.url === '/' ? 'maphist-render.html' : req.url.slice(1);
    if (!/^(maphist-[a-z-]+\.(js|html)|assets\/maphist\/fonts\/[\w.-]+\.(ttf|otf))$/.test(name)) { res.writeHead(404); return res.end(); }
    res.setHeader('Content-Type', type(name)); res.end(await fs.readFile(path.join(src, name)));
  });
  await new Promise(r => server.listen(0, '127.0.0.1', r));
  const browser = await pw.chromium.launch({ executablePath: process.env.CHROMIUM_PATH || undefined, headless: true, args: ['--no-sandbox'] });
  try {
    const rawWorld = JSON.parse(world.toString('utf8'));
    const page = await browser.newPage({ viewport: { width: 1080, height: 1920 } });
    const errors = []; page.on('pageerror', e => errors.push(e.message));
    await page.goto(`http://127.0.0.1:${server.address().port}/`); await page.waitForFunction('window.__mapRenderReady===true');
    const script = JSON.parse(JSON.stringify(categories.find(c => c.id === 'war').sample.script));
    // kind: none (không chibi) | figure (nhân vật giả trên nền đen) | blank (toàn đen) | broken (data URL hỏng)
    const shoot = (theme, aspect, kind) => page.evaluate(async ({ raw, script, theme, aspect, kind }) => {
      const geo = maphistGeo.build(raw), n = maphistPlan.normalizeScript({ ...script, theme }, geo);
      const tl = maphistPlan.compile(n.script, geo, { durations: n.script.eras.map(() => 30), fps: 30, aspect });
      const url = async draw => { const oc = new OffscreenCanvas(400, 560), g = oc.getContext('2d'); g.fillStyle = '#000'; g.fillRect(0, 0, 400, 560); draw(g); const b = await oc.convertToBlob({ type: 'image/png' }); return new Promise(r => { const f = new FileReader(); f.onload = () => r(f.result); f.readAsDataURL(b); }); };
      const names = [...new Set(n.script.eras.flatMap(e => e.realms.map(r => r.name)))];
      let chibis = null;
      if (kind !== 'none') {
        chibis = {};
        for (const [i, name] of names.slice(0, 3).entries()) chibis[name] = kind === 'figure' ? await url(g => { g.fillStyle = ['#c33', '#36c', '#3a6'][i]; g.beginPath(); g.roundRect(120, 300, 160, 230, 60); g.fill(); g.fillStyle = '#f1d2b0'; g.beginPath(); g.arc(200, 210, 130, 0, 7); g.fill(); g.fillStyle = '#222'; g.beginPath(); g.arc(160, 215, 14, 0, 7); g.arc(240, 215, 14, 0, 7); g.fill(); }) : kind === 'blank' ? await url(() => {}) : 'data:image/png;base64,AAAA';
      }
      await MapRender.init({ raw, timeline: tl, chibis });
      const e = tl.eras[Math.min(1, tl.eras.length - 1)], bytes = await MapRender.frame(e.start + e.dur * .8, .85);
      const bmp = await createImageBitmap(new Blob([bytes], { type: 'image/jpeg' })), g = new OffscreenCanvas(64, 64).getContext('2d'); g.drawImage(bmp, 0, 0, 64, 64);
      return { w: bmp.width, h: bmp.height, sig: Array.from(g.getImageData(0, 0, 64, 64).data) };
    }, { raw: rawWorld, script, theme, aspect, kind });
    const diff = (a, b) => { let t = 0; for (let i = 0; i < a.length; i++) t += Math.abs(a[i] - b[i]); return t / a.length; };
    for (const theme of ['cartoon', 'classic', 'docu']) for (const aspect of ['9:16', '16:9']) {
      const none = await shoot(theme, aspect, 'none'), none2 = await shoot(theme, aspect, 'none'), fig = await shoot(theme, aspect, 'figure'), blank = await shoot(theme, aspect, 'blank'), broken = await shoot(theme, aspect, 'broken');
      assert.deepEqual([none.w, none.h], aspect === '9:16' ? [1080, 1920] : [1920, 1080]);
      assert.ok(diff(none.sig, fig.sig) > 1.2, `${theme} ${aspect}: chibi phải hiện trên bản đồ (khác ${diff(none.sig, fig.sig).toFixed(2)})`);
      assert.ok(diff(none.sig, blank.sig) <= diff(none.sig, none2.sig) + .02, `${theme} ${aspect}: ảnh chibi trống thì bỏ qua (khác ${diff(none.sig, blank.sig).toFixed(3)}, hai lần vẽ không chibi đã khác ${diff(none.sig, none2.sig).toFixed(3)})`);   // một số kiểu hình có hạt ngẫu nhiên: so với độ lệch giữa hai lần vẽ cùng khung
      assert.ok(diff(none.sig, broken.sig) <= diff(none.sig, none2.sig) + .02, `${theme} ${aspect}: ảnh hỏng thì bỏ qua`);
    }
    assert.deepEqual(errors, [], errors.join('|'));
    console.log('maphist-chibi-smoke ok');
  } finally { await browser.close(); server.close(); }
})().catch(e => { console.error(e); process.exit(1); });
