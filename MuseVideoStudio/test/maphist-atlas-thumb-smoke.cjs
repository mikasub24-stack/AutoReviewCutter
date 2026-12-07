const pw = (() => { try { return require('playwright-core'); } catch { return require('playwright'); } })();
const output=process.env.ATLAS_SAMPLE_DIR;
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
    // Trả về { kind, size, sig }: sig = ảnh thu nhỏ 48x27 để so khác biệt giữa các kiểu.
    const shoot = (script, kind, portrait = false, variant = 0, atlas = true) => page.evaluate(async ({ raw, script, kind, portrait, variant, atlas }) => {
      const geo = maphistGeo.build(raw), n = maphistPlan.normalizeScript(script, geo);
      if (kind) n.script.kind = kind;
      const tl = maphistPlan.compile(n.script, geo, { durations: [], fps: 30 });
      if (atlas) tl.thumbStyle = typeof atlas==='string' ? atlas : 'atlas';
      let portraitUrl = '';
      if (portrait) {   // chân dung giả (nền đen, đầu sáng) để thử ghép: nền đen phải trong suốt, đầu nằm bên phải
        const oc = new OffscreenCanvas(512, 512), g0 = oc.getContext('2d'); g0.fillStyle = '#000'; g0.fillRect(0, 0, 512, 512); g0.fillStyle = '#d8cdb8'; g0.beginPath(); g0.arc(256, 210, 130, 0, 7); g0.fill(); g0.fillRect(190, 300, 130, 120); g0.beginPath(); g0.arc(256, 560, 260, 0, 7); g0.fill();
        const blob = await oc.convertToBlob({ type: 'image/png' }); portraitUrl = await new Promise(r => { const fr = new FileReader(); fr.onload = () => r(fr.result); fr.readAsDataURL(blob); });
      }
      let pointers=0, guards=0;
      const proto=CanvasRenderingContext2D.prototype, stroke=proto.stroke, ellipse=proto.ellipse;
      proto.stroke=function(...args){ if(this.strokeStyle==='#ffffff' && [1920*.016,1920*.021].some(w=>Math.abs(this.lineWidth-w)<.01))pointers++; return stroke.apply(this,args);};
      proto.ellipse=function(...args){if (args[2]===26&&args[3]===6)guards++;return ellipse.apply(this,args);};
      let b64;
      try { b64=await MapRender.thumbnail({ raw, timeline: tl, quality: .9, portrait: portraitUrl, variant }); }
      finally { proto.stroke=stroke;proto.ellipse=ellipse; }
      const bin = atob(b64), bytes = new Uint8Array(bin.length); for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
      const bmp = await createImageBitmap(new Blob([bytes], { type: 'image/jpeg' })), g = new OffscreenCanvas(48, 27).getContext('2d'); g.drawImage(bmp, 0, 0, 48, 27);
      return { b64,pointers,guards, w:bmp.width,h:bmp.height, kind: tl.kind, style: MapRender.lastStyle, size: bytes.length, head: [bytes[0], bytes[1]], sig: Array.from(g.getImageData(0, 0, 48, 27).data) };
    }, { raw: rawWorld, script, kind, portrait, variant, atlas });
    const diff = (a, b) => { let t = 0; for (let i = 0; i < a.length; i++) t += Math.abs(a[i] - b[i]); return t / a.length; };

    const emp=structuredClone(categories.find(c=>c.id==='empire').sample.script);
    const gotRange=await shoot(emp, 'empire', true);
    const bright=structuredClone(categories.find(c=>c.id==='explore').sample.script);
    bright.storyMode='trade';
    bright.headline='WHERE DID THEY GO?';
    bright.eras[0].routes=[{points:[[-8.73,38.5],[-18,28],[-33,16],[-55,4],[-58,-10]],transport:'sea',from:'Example port',to:'Example market',cue:'crosses the ocean'}];
    const gotTrip=await shoot(bright,undefined,false,1);
    const near=structuredClone(bright);
    near.eras[0].routes=[{points:[[104.90,11.56],[104.88,11.57],[104.86,11.59]],transport:'land',from:'Market gate',to:'Riverside',cue:'walks to the riverside'}];
    const gotNear=await shoot(near,undefined,false,0);
    const khmer={kind:'empire',lang:'en',title:'How Did Angkor Grow?',headline:'HOW DID ANGKOR GROW?',eras:[
      {year:802,title:'Beginning',narration:'A community grows on the plain near the lake.',realms:[{name:'Khmer',color:'#d04039',regions:['Cambodia']}]},
      {year:1181,title:'The city grows',markers:[{type:'capital',name:'Angkor',at:[103.86,13.44]}],narration:'The city and surrounding communities grow over generations.',realms:[{name:'Khmer',color:'#e24e41',regions:['Cambodia','Laos']}]}
    ]};
    const gotCampaign=await shoot(khmer,'empire',true,2,'zoom');
    const noFace=await shoot(khmer,'empire',false,0,'zoom');
    const expansion=structuredClone(khmer);
    expansion.headline='HOW DID THE MAP GROW?';
    expansion.eras[1].realms[0].regions=['Cambodia','Thailand','Laos','Vietnam','Myanmar'];
    const expanding=await shoot(expansion,'empire',true,0,'zoom');
    const mapDetail=await shoot(expansion,'empire',false,0,'zoom');
    const expandingAgain=await shoot(expansion,'empire',true,1,'zoom');
    assert.equal(expandingAgain.style,'zoom');
    assert.ok(diff(expanding.sig,expandingAgain.sig)>5,'zoom regeneration must really change the composition');
    assert.ok(expandingAgain.pointers>=2,'zoom regeneration must keep long distinct pointers with a left portrait');
    assert.ok(expandingAgain.guards>=2,'zoom regeneration must keep the figures visible');
    assert.ok(expanding.pointers>=2, 'the cover with portrait needs at least two separate arrows; got '+expanding.pointers);
    assert.ok(expanding.guards>=2, 'historical figures should be visible');
    assert.equal(noFace.pointers,1);
    assert.equal(expanding.style,'zoom');
    assert.equal(gotCampaign.style,'zoom');
    for(const r of [gotRange,gotTrip,gotNear]){
      assert.equal(r.style,'atlas');
      assert.deepEqual([r.w,r.h],[1920,1080]);assert.deepEqual(r.head,[0xff,0xd8]);assert.ok(r.size>=20000&&r.size<1900000);
    }
    const cover=await shoot(emp,'empire',false);
    assert.ok(diff(cover.sig,gotRange.sig)>7,'The fully mapped fallback differs from the portrait layout');
    assert.ok(diff(gotRange.sig,gotTrip.sig)>12,'Date and civilian-route covers use distinct layouts');
    if(output){ await fs.mkdir(output,{recursive:true});for(const [name,data] of Object.entries({'moc-nam':cover,'tuyen-bien':gotTrip,'tuyen-ngan':gotNear,'angkor-mau':gotCampaign,'angkor-khong-chan-dung':noFace,'mo-rong-thu':expanding,'mo-rong-map':mapDetail})) await fs.writeFile(path.join(output,name+'.jpg'),Buffer.from(data.b64,'base64'));}
    assert.deepEqual(errors,[]);
    console.log('Atlas thumbnail: dated territory change, civilian route, portrait and map-only fallback rendered.');
  } finally { await browser.close(); server.close(); }
})().catch(e=>{console.error(e);process.exit(1);});
