// Optical smoke: each illustration visibly moves, has deterministic pixels, and stays in bounds.
const assert = require('node:assert/strict');
const path = require('node:path');
const { chromium } = require('playwright-core');

(async () => {
  const browser = await chromium.launch({
    executablePath: process.env.CHROMIUM_PATH || undefined,
    headless: true, args: ['--no-sandbox']
  });
  try {
    const page = await browser.newPage({ viewport: { width: 1280, height: 960 } });
    await page.setContent('<canvas id="gallery" width="1280" height="960" style="display:block"></canvas>');
    await page.addScriptTag({ path: path.join(__dirname, '../src/maphist-trade-art.js') });
    const result = await page.evaluate(() => {
      const variants = ['sea','land','market','rail'];
      const ctx = document.getElementById('gallery').getContext('2d');
      function pix(opts) {
        const cn = document.createElement('canvas'); cn.width = 640; cn.height = 360;
        const c = cn.getContext('2d');
        maphistTradeArt.draw(c, opts);
        return c.getImageData(0, 0, 640, 360).data;
      }
      const changed = (a, b) => {
        let n = 0;
        for (let i = 0; i < a.length; i += 4) {
          if (Math.abs(a[i]-b[i])+Math.abs(a[i+1]-b[i+1])+Math.abs(a[i+2]-b[i+2])>28) n++;
        }
        return n;
      };
      const diffs = variants.map((variant,i) => {
        const detail = { goods:['Spices','Rice','Silk','Citrus'][i] };
        const a = {variant, t:1, u:.17, year:i===0?1640:i===3?1900:1820, detail};
        const b = {...a, t:2.3, u:.83}, here = pix(b);
        for (const [j,opts] of [a,b].entries()) maphistTradeArt.draw(ctx,{...opts,x:j*640,y:i*240,w:640,h:240});
        return {variant, delta:changed(pix(a),here), repeat:changed(here,pix(b)),
          goods:changed(here,pix({...b,detail:{goods:i===2?'Fruit':'Cloth'}}))};
      });
      const outside = ctx.getImageData(0, 0, 1, 1).data[3];
      const invalid = maphistTradeArt.draw(ctx,{variant:'unsupported'});
      const year = changed(pix({variant:'sea',year:1760,u:.55}), pix({variant:'sea',year:2000,u:.55}));
      return { diffs, invalid, outside, year };
    });
    assert.ok(result.diffs.every(x => x.delta > 1200 && x.repeat === 0 && x.goods > 65));
    assert.ok(result.year > 1000);
    assert.equal(result.invalid, false);
    assert.equal(result.outside, 0);
    if (process.env.MAP_TRADE_GALLERY) await page.screenshot({path: process.env.MAP_TRADE_GALLERY});
    console.log('maphist-trade-art smoke OK', result);
  } finally { await browser.close(); }
})().catch(error => {console.error(error); process.exitCode=1;});
