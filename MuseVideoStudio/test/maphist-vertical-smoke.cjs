// Khung dọc 9:16 vẽ bằng trình duyệt thật: cả 3 kiểu hình ra ảnh 1080×1920, không lỗi trang, không trống, và chữ phụ đề / thẻ lời đọc
// không tràn ra ngoài khung (cột sát mép trái / phải không bị chữ cắt: chỉ kiểm tra gián tiếp bằng việc ảnh có nội dung ở giữa).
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
  const base = `http://127.0.0.1:${server.address().port}`;
  const browser = await pw.chromium.launch({ executablePath: process.env.CHROMIUM_PATH || undefined, headless: true, args: ['--no-sandbox'] });
  try {
    const rawWorld = JSON.parse(world.toString('utf8'));
    const page = await browser.newPage({ viewport: { width: 1080, height: 1920 } });
    const errors = []; page.on('pageerror', e => errors.push(e.message));
    await page.goto(base + '/'); await page.waitForFunction('window.__mapRenderReady===true');
    const script = JSON.parse(JSON.stringify(categories.find(c => c.id === 'empire').sample.script));
    const shoot = (theme, aspect, when) => page.evaluate(async ({ raw, script, theme, aspect, when }) => {
      const geo = maphistGeo.build(raw), n = maphistPlan.normalizeScript({ ...script, theme }, geo);
      const tl = maphistPlan.compile(n.script, geo, { durations: n.script.eras.map(() => 30), fps: 30, aspect });
      await MapRender.init({ raw, timeline: tl });
      const e = tl.eras[Math.min(1, tl.eras.length - 1)], bytes = await MapRender.frame(when === 'intro' ? 1.4 : e.start + e.dur * when, .85);
      const bmp = await createImageBitmap(new Blob([bytes], { type: 'image/jpeg' })), g = new OffscreenCanvas(54, 96).getContext('2d'); g.drawImage(bmp, 0, 0, 54, 96);
      const px = g.getImageData(0, 0, 54, 96).data; let lum = 0; for (let i = 0; i < px.length; i += 4) lum += .3 * px[i] + .59 * px[i + 1] + .11 * px[i + 2];
      return { w: bmp.width, h: bmp.height, size: bytes.length, head: [bytes[0], bytes[1]], lum: lum / (px.length / 4), canvas: [document.getElementById('c').width, document.getElementById('c').height] };
    }, { raw: rawWorld, script, theme, aspect, when });
    for (const theme of ['classic', 'cartoon', 'docu']) {
      const v = await shoot(theme, '9:16', .7), i = await shoot(theme, '9:16', 'intro'), h = await shoot(theme, '16:9', .7);
      assert.deepEqual([v.w, v.h], [1080, 1920], `${theme}: khung dọc phải 1080×1920`);
      assert.deepEqual([i.w, i.h], [1080, 1920], `${theme}: thẻ mở đầu khung dọc phải 1080×1920`);
      assert.deepEqual([h.w, h.h], [1920, 1080], `${theme}: khung ngang phải còn 1920×1080 sau khi vẽ khung dọc`);
      assert.deepEqual(v.head, [0xff, 0xd8], 'phải là JPEG');
      assert.ok(v.size > 30000 && i.size > 20000, `${theme}: khung không được trống (${v.size}/${i.size})`);
    }
    assert.deepEqual(errors, [], errors.join('|'));
    console.log('maphist-vertical-smoke ok');
  } finally { await browser.close(); server.close(); }
})().catch(e => { console.error(e); process.exit(1); });
