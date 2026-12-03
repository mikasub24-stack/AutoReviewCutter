// Ảnh thật chèn vào khung «cắt cảnh» vẽ bằng trình duyệt thật: có ảnh cho giai đoạn thì khung đúng lúc cắt cảnh lấy màu của ảnh (ngang và dọc),
// không có ảnh / ảnh hỏng thì ra y như cảnh vẽ tay, kiểu Atlas cổ và Tài liệu tối không có khung cắt cảnh nên không đổi.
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
    // kind: none (cảnh vẽ tay) | photo (ảnh đỏ tươi thật to) | broken (data URL hỏng) | other (ảnh cho giai đoạn không có cắt cảnh)
    const shoot = (theme, aspect, kind) => page.evaluate(async ({ raw, script, theme, aspect, kind }) => {
      const geo = maphistGeo.build(raw), n = maphistPlan.normalizeScript({ ...script, theme }, geo);
      const tl = maphistPlan.compile(n.script, geo, { durations: n.script.eras.map(() => 30), fps: 30, aspect });
      const idx = tl.eras.findIndex(e => e.cut);
      const red = async () => { const oc = new OffscreenCanvas(640, 360), g = oc.getContext('2d'); g.fillStyle = '#ff0033'; g.fillRect(0, 0, 640, 360); const b = await oc.convertToBlob({ type: 'image/png' }); return await new Promise(r => { const fr = new FileReader(); fr.onload = () => r(fr.result); fr.readAsDataURL(b); }); };
      let photos = null;
      if (kind === 'photo') photos = { [idx]: await red() };
      else if (kind === 'broken') photos = { [idx]: 'data:image/png;base64,AAAA' };
      else if (kind === 'other') photos = { [tl.eras.length + 3]: await red() };
      await MapRender.init({ raw, timeline: tl, photos });
      const e = tl.eras[idx], bytes = await MapRender.frame(e.start + e.cut.at + e.cut.dur * .5, .85);
      const bmp = await createImageBitmap(new Blob([bytes], { type: 'image/jpeg' })), W = bmp.width, H = bmp.height, g = new OffscreenCanvas(64, 64).getContext('2d'); g.drawImage(bmp, 0, 0, 64, 64);
      const c = new OffscreenCanvas(W, H).getContext('2d'); c.drawImage(bmp, 0, 0);
      const mid = c.getImageData(Math.round(W / 2) - 20, Math.round(H * (H > W ? .5 : .572)) - 20, 40, 40).data; let r = 0, gg = 0, b = 0; for (let i = 0; i < mid.length; i += 4) { r += mid[i]; gg += mid[i + 1]; b += mid[i + 2]; }
      const px = mid.length / 4;
      return { w: W, h: H, idx, mid: [r / px, gg / px, b / px], sig: Array.from(g.getImageData(0, 0, 64, 64).data) };
    }, { raw: rawWorld, script, theme, aspect, kind });
    const diff = (a, b) => { let t = 0; for (let i = 0; i < a.length; i++) t += Math.abs(a[i] - b[i]); return t / a.length; };
    for (const aspect of ['9:16', '16:9']) {
      const none = await shoot('cartoon', aspect, 'none'), none2 = await shoot('cartoon', aspect, 'none'), photo = await shoot('cartoon', aspect, 'photo'), broken = await shoot('cartoon', aspect, 'broken'), other = await shoot('cartoon', aspect, 'other');
      assert.ok(none.idx >= 0, 'phải có giai đoạn có cắt cảnh');
      assert.ok(photo.mid[0] > 190 && photo.mid[1] < 90 && photo.mid[2] < 110, `${aspect}: giữa khung cắt cảnh phải là màu ảnh (${photo.mid.map(Math.round)})`);
      assert.ok(!(none.mid[0] > 190 && none.mid[1] < 90), `${aspect}: cảnh vẽ tay không được đỏ tươi như ảnh thử (${none.mid.map(Math.round)})`);
      assert.ok(diff(none.sig, photo.sig) > 4, `${aspect}: có ảnh thì khung hình khác hẳn (khác ${diff(none.sig, photo.sig).toFixed(2)})`);
      assert.ok(diff(none.sig, broken.sig) <= diff(none.sig, none2.sig) + .02, `${aspect}: ảnh hỏng thì bỏ qua, vẽ tay như cũ`);
      assert.ok(diff(none.sig, other.sig) <= diff(none.sig, none2.sig) + .02, `${aspect}: ảnh của giai đoạn khác không ảnh hưởng giai đoạn này`);
    }
    for (const theme of ['classic', 'docu']) {
      const a = await shoot(theme, '16:9', 'none'), b = await shoot(theme, '16:9', 'photo'), a2 = await shoot(theme, '16:9', 'none');
      assert.ok(diff(a.sig, b.sig) <= diff(a.sig, a2.sig) + .02, `${theme}: kiểu này không có khung cắt cảnh nên ảnh thật không đổi gì`);
    }
    assert.deepEqual(errors, [], errors.join('|'));
    console.log('maphist-photo-smoke ok');
  } finally { await browser.close(); server.close(); }
})().catch(e => { console.error(e); process.exit(1); });
