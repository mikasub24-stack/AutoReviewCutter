// Kiểu hình «Tài liệu tối» vẽ bằng trình duyệt thật: cùng một kịch bản, kiểu docu phải ra khung TỐI hơn và KHÁC hẳn hoạt hình / atlas cổ,
// có viên năm ở đáy khung (vùng vàng trên nền tối), không lỗi trang; kịch bản nhiều thế lực (gồm vùng gạch chéo) vẽ được.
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
    res.setHeader('Content-Type', type(name));
    res.end(await fs.readFile(path.join(src, name)));
  });
  await new Promise(r => server.listen(0, '127.0.0.1', r));
  const base = `http://127.0.0.1:${server.address().port}`;
  const browser = await pw.chromium.launch({ executablePath: process.env.CHROMIUM_PATH || undefined, headless: true, args: ['--no-sandbox'] });
  try {
    const rawWorld = JSON.parse(world.toString('utf8'));
    const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } });
    const errors = []; page.on('pageerror', e => errors.push(e.message));
    await page.goto(base + '/');
    await page.waitForFunction('window.__mapRenderReady===true');
    const shoot = (script, theme, when) => page.evaluate(async ({ raw, script, theme, when }) => {
      const geo = maphistGeo.build(raw), n = maphistPlan.normalizeScript({ ...script, theme }, geo);
      const tl = maphistPlan.compile(n.script, geo, { durations: n.script.eras.map(() => 30), fps: 30 });
      await MapRender.init({ raw, timeline: tl });
      const e = tl.eras[Math.min(1, tl.eras.length - 1)], bytes = await MapRender.frame(e.start + e.dur * when, .8);
      const bmp = await createImageBitmap(new Blob([bytes], { type: 'image/jpeg' })), g = new OffscreenCanvas(96, 54).getContext('2d'); g.drawImage(bmp, 0, 0, 96, 54);
      const px = g.getImageData(0, 0, 96, 54).data; let lum = 0; for (let i = 0; i < px.length; i += 4) lum += .3 * px[i] + .59 * px[i + 1] + .11 * px[i + 2];
      // viên năm: tìm điểm vàng (đỏ và lục cao hơn xanh dương) ở đáy khung (hàng 46–52 của 54)
      let gold = 0; for (let y = 44; y < 53; y++) for (let x = 30; x < 66; x++) { const k = (y * 96 + x) * 4; if (px[k] > 140 && px[k] > px[k + 2] + 60 && px[k + 1] > px[k + 2] + 30) gold++; }
      return { size: bytes.length, head: [bytes[0], bytes[1]], sig: Array.from(px), lum: lum / (px.length / 4), gold, theme: tl.theme, span: Math.round(tl.eras[1].view.span), issues: n.issues.length };
    }, { raw: rawWorld, script, theme, when });
    const diff = (a, b) => { let t = 0; for (let i = 0; i < a.length; i++) t += Math.abs(a[i] - b[i]); return t / a.length; };
    const script = JSON.parse(JSON.stringify(categories.find(c => c.id === 'empire').sample.script));
    // thêm vùng gạch chéo + nhiều thế lực để kiểm đường vẽ riêng của docu
    for (const e of script.eras) {
      e.realms = e.realms.concat([{ name: 'Neighbour', regions: ['India', 'Iran'], colors: ['#2f6fd6', '#f4c20d'], flag: 'cross', face: false }, { name: 'Disputed', circles: [{ at: [75, 40], km: 400 }], colors: ['#d92d45', '#2f6fd6'], flag: 'h', hatch: true, face: false }]);
      e.markers = (e.markers || []).concat([{ type: 'capital', name: 'Samarkand', at: [66.9, 39.65] }]);
    }
    const docu = await shoot(script, 'docu', .7), cartoon = await shoot(script, 'cartoon', .7), classic = await shoot(script, 'classic', .7);
    assert.deepEqual(docu.head, [0xff, 0xd8], 'phải là JPEG');
    assert.equal(docu.theme, 'docu');
    assert.ok(docu.size > 20000, `khung docu không được trống (${docu.size} byte)`);
    assert.ok(diff(docu.sig, cartoon.sig) > 12, 'docu phải khác hoạt hình sáng');
    assert.ok(diff(docu.sig, classic.sig) > 12, 'docu phải khác atlas cổ');
    assert.ok(docu.lum < classic.lum && docu.lum < cartoon.lum, `docu phải tối hơn (${docu.lum.toFixed(0)} so với ${classic.lum.toFixed(0)} / ${cartoon.lum.toFixed(0)})`);
    assert.ok(docu.gold >= 3, `phải có viên năm vàng ở đáy khung (${docu.gold})`);
    assert.deepEqual(errors, [], errors.join('|'));
    console.log('maphist-docu-smoke ok', `diff-cartoon=${diff(docu.sig, cartoon.sig).toFixed(0)} diff-classic=${diff(docu.sig, classic.sig).toFixed(0)} lum=${docu.lum.toFixed(0)} gold=${docu.gold} span=${docu.span}`);
  } finally { await browser.close(); server.close(); }
})().catch(e => { console.error(e); process.exit(1); });
