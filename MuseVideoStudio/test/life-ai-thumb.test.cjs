'use strict';
// Ảnh bìa AI kiểu phối ảnh của truyện chiến tranh: lời nhắc gửi Muse (nhân vật 2D nền đen + nền minh họa không người), tách nền, bố cục ghép, chữ ngắn, nối IPC / hàng đợi Muse / giao diện.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const Plan = require('../src/life-plan.js');
const Thumb = require('../src/life-war-thumb.cjs');
const Text = require('../src/life-thumb-text.js');
const read = f => fs.readFileSync(path.join(__dirname, '..', 'src', f), 'utf8');

test('lời nhắc nhân vật: 2D (không 3D), nền đen đặc để tách nền, toàn thân, không chữ, người vô danh', () => {
  const a = Thumb.castPrompt({ nation: 'Australia', era: 'vietnam', subjects: ['battle of binh ba', 'australian centurion tanks'] });
  assert.match(a, /2D cartoon chibi character sticker of a soldier of Australia, in the Vietnam War, 1960s/);
  assert.match(a, /battle of binh ba, australian centurion tanks/);
  assert.match(a, /PURE SOLID BLACK background/);
  assert.match(a, /FULL BODY/);
  assert.match(a, /not 3D, not photorealistic/);
  assert.match(a, /no pure black clothing/);
  assert.match(a, /No text, no letters/);
  assert.match(a, /anonymous, generic, fictional/);
  assert.match(a, /Brave, determined/);
  assert.match(Thumb.castPrompt({ nation: 'North Vietnam', era: 'vietnam', foe: true }), /Fierce, menacing/);
  assert.ok(a.length < 1500, 'gọn: ' + a.length);
  assert.doesNotMatch(Thumb.castPrompt({ nation: 'X' }), /undefined|null/);
});

test('lời nhắc nền: minh họa 2D rộng 16:9, KHÔNG có người, kể bối cảnh, chừa vùng trái, không chữ', () => {
  const p = Thumb.backdropPrompt({ title: 'At Binh Ba, Australians Fought Through Homes Still Occupied', hook: 'A tank column drove into a village already full of enemy troops.', subjects: ['battle of binh ba', 'australian centurion tanks'], era: 'vietnam', narration: 'An Australian Centurion tank was travelling near Binh Ba when fire struck from the village.' });
  assert.match(p, /16:9/);
  assert.match(p, /2D digital illustration/);
  assert.match(p, /not a 3D render and not a photograph/);
  assert.match(p, /NO people, NO characters, NO soldiers/);
  assert.match(p, /At Binh Ba, Australians Fought/);
  assert.match(p, /A tank column drove into a village/);
  assert.match(p, /the Vietnam War, 1960s/);
  assert.match(p, /australian centurion tanks/);
  assert.match(p, /left third calmer and darker/);
  assert.match(p, /No text, no letters/);
  assert.match(p, /No gore, no blood/);
  assert.ok(p.length < 2000, 'gọn: ' + p.length);
  const long = Thumb.backdropPrompt({ title: 'T'.repeat(400), hook: 'h'.repeat(700), narration: 'n'.repeat(900), subjects: Array.from({ length: 12 }, (_, i) => 's' + i + 'x'.repeat(100)) });
  assert.ok(long.length < 2000 && !/T{111}/.test(long) && !/n{221}/.test(long) && !/h{241}/.test(long) && !/s5x/.test(long));
  assert.match(Thumb.backdropPrompt({ title: 'He said "hi"\nnow' }), /The video is "He said hi now"\./);
});

test('đường dẫn ảnh Muse vẽ: nv-a, nv-b, nen-N trong anh-bia, bốn đuôi ảnh', () => {
  const c = Thumb.artCandidates('/x/Truyen/anh-bia', 'nen-2');
  assert.equal(c.length, 4);
  assert.ok(c[0].replace(/\\/g, '/').endsWith('/Truyen/anh-bia/nen-2.png'));
  assert.ok(c[3].replace(/\\/g, '/').endsWith('/nen-2.webp'));
});

test('ngắt chữ ảnh bìa: HOA, tối đa 2–3 dòng, cân đối', () => {
  assert.deepEqual(Plan.thumbLines('Homes still occupied', 3), ['HOMES', 'STILL', 'OCCUPIED']);
  assert.deepEqual(Plan.thumbLines('Last round loaded', 2), ['LAST ROUND', 'LOADED']);
  assert.ok(Plan.thumbLines('Homes still occupied', 2).length <= 2);
  assert.deepEqual(Plan.thumbLines('Bunker', 3), ['BUNKER']);
  assert.deepEqual(Plan.thumbLines('', 3), []);
});

test('tách nền đen: nền nối mép thành trong suốt, điểm tối bên trong nhân vật vẫn đục, nền sáng thì giữ nguyên', () => {
  const w = 64, h = 64, d = new Uint8ClampedArray(w * h * 4);
  for (let i = 0; i < w * h; i++) { d[i * 4 + 3] = 255; }                       // nền đen đặc
  for (let y = 16; y < 48; y++) for (let x = 16; x < 48; x++) { const i = (y * w + x) * 4; d[i] = 200; d[i + 1] = 60; d[i + 2] = 40; }   // thân đỏ
  const eye = (30 * w + 30) * 4; d[eye] = d[eye + 1] = d[eye + 2] = 0;           // mắt đen NẰM TRONG nhân vật
  assert.equal(Text.cutBlack(d, w, h), true);
  assert.equal(d[3], 0, 'góc ảnh trong suốt');
  assert.equal(d[(32 * w + 20) * 4 + 3], 255, 'thân đục');
  assert.equal(d[eye + 3], 255, 'mắt đen bên trong vẫn đục');
  const light = new Uint8ClampedArray(w * h * 4).fill(230);
  assert.equal(Text.cutBlack(light, w, h), false, 'nền sáng: không đoán');
  assert.equal(light[3], 230);
});

test('ghép ảnh bìa: nhân vật ở nửa phải, phe ta to hơn ở tiền cảnh, chữ nửa trái, thiếu nhân vật vẫn ghép được', () => {
  const calls = [];
  const g = new Proxy({}, {
    get(t, k) {
      if (k in t) return t[k];
      if (k === 'measureText') return s => ({ width: s.length * 68 * (parseFloat((g._font || '').replace(/^900 (\d+(\.\d+)?)px.*/, '$1')) || 100) / 100 });
      if (['createLinearGradient', 'createRadialGradient'].includes(k)) return () => ({ addColorStop() {} });
      return (...a) => { calls.push([k, ...a]); };
    },
    set(t, k, v) { if (k === 'font') t._font = v; t[k] = v; if (k === 'fillStyle') calls.push(['fillStyle', v]); return true; }
  });
  const back = { width: 1344, height: 768 }, sticker = { cv: { id: 1 }, w: 500, h: 800 };
  for (let index = 0; index < 3; index++) {
    calls.length = 0;
    const r = Text.compose(g, { back, chars: { hero: sticker, foe: sticker }, index, lines: ['LAST ROUND', 'LOADED'] });
    assert.equal(r.placed.length, 2);
    const hero = r.placed.find(p => p.who === 'hero'), foe = r.placed.find(p => p.who === 'foe');
    for (const p of r.placed) { assert.ok(p.x >= 1920 * 0.4 && p.x + p.w <= 1920 + 40, `ảnh ${index}: nhân vật nằm nửa phải ${Math.round(p.x)}..${Math.round(p.x + p.w)}`); assert.ok(p.y >= 0 && p.y + p.h <= 1080 * 1.02); }
    assert.ok(r.text.font >= 100 && r.text.font <= 216, 'chữ ít: ' + r.text.font);
    assert.ok(r.text.box.x1 <= 1920 * 0.5);
    assert.equal(r.placed[0].who === 'hero' ? hero.h <= foe.h : foe.h <= hero.h, true, 'nhân vật nhỏ (xa) vẽ trước');
    assert.ok(calls.filter(c => c[0] === 'drawImage').length >= 3, 'nền + 2 nhân vật');
  }
  const l0 = Text.LAYOUTS[0]; assert.ok(l0.hero.h > l0.foe.h, 'ảnh 1: phe ta to hơn');
  const none = Text.compose(g, { back, chars: {}, index: 0, lines: [] });
  assert.deepEqual(none.placed, []);
  assert.equal(none.text.font, 0);
});

test('nối dây: IPC lifeThumbArt, nhân vật + nền lưu cạnh video, hàng đợi Muse, giao diện phối ảnh', () => {
  const main = read('main.cjs'), life = read('life-main.cjs'), ui = read('life-ui.js'), html = read('index.html'), pre = read('preload.cjs');
  assert.match(pre, /'lifeThumbArt'/);
  assert.match(main, /async function museImageFile\(/);
  assert.match(main, /createLifeFeature\(\{museImage:museImageFile,/);
  assert.match(main, /kind:'image',prompt,references:refs,image:refs\[0\]\|\|'',aspect:'16:9'/);
  assert.match(life, /lifeThumbArt: async data =>/);
  assert.match(life, /WarThumb\.castPrompt\(\{nation:nameOf\(sides\[0\]\)/);
  assert.match(life, /WarThumb\.castPrompt\(\{nation:nameOf\(sides\[1\]\)[^)]*foe:true/);
  assert.match(life, /draw\(`nen-\$\{index\+1\}`,WarThumb\.backdropPrompt\(/);
  assert.match(life, /museImage\(\{prompt,references:\[\],dir,name\}\)/, 'không gắn khung 3D làm tham chiếu');
  assert.match(life, /data\?\.reuse===true/);
  assert.match(life, /index===0 \|\| !await find\('nv-a'\)/, 'ảnh 1 vẽ lại nhân vật, ảnh 2–3 dùng lại');
  assert.match(ui, /drawAiThumb\(ctx,id,i,text,false\)/, 'tạo mới: Muse vẽ');
  assert.match(ui, /drawAiThumb\(ctx,id,index,text,true\)/, 'vẽ lại chữ: dùng lại ảnh đã vẽ');
  assert.match(ui, /lifeThumbText\.makeSticker\(/);
  assert.match(ui, /lifeThumbText\.compose\(/);
  assert.ok(html.indexOf('life-thumb-text.js') > 0 && html.indexOf('life-thumb-text.js') < html.indexOf('life-ui.js'), 'nạp life-thumb-text.js trước life-ui.js');
});
