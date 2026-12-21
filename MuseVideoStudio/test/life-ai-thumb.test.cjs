'use strict';
// Ảnh bìa AI của truyện chiến tranh: lời nhắc gửi Muse, ngắt chữ, nối IPC, nối vào hàng đợi Muse, vẽ chữ trong giao diện.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const Plan = require('../src/life-plan.js');
const Thumb = require('../src/life-war-thumb.cjs');
const Text = require('../src/life-thumb-text.js');
const read = f => fs.readFileSync(path.join(__dirname, '..', 'src', f), 'utf8');

test('lời nhắc ảnh bìa AI: kể được câu chuyện, tiền cảnh tách nền phối cảnh sâu, không chữ, có khung 3D làm tham chiếu', () => {
  const p = Thumb.aiThumbPrompt({ title: 'At Binh Ba, Australians Fought Through Homes Still Occupied', hook: 'A tank column drove into a village that was already full of enemy troops.', subjects: ['battle of binh ba', 'australian centurion tanks', '33rd nva regiment', 'phuoc tuy province'], era: 'vietnam', narration: 'An Australian Centurion tank was travelling near Binh Ba when fire struck from the village.', hasFrame: true });
  assert.match(p, /16:9/);
  assert.match(p, /tells the story/);
  assert.match(p, /At Binh Ba, Australians Fought/);
  assert.match(p, /A tank column drove into a village/);
  assert.match(p, /australian centurion tanks, 33rd nva regiment/);
  assert.match(p, /attached picture is a frame of a 3D reconstruction/);
  assert.match(p, /strong depth and perspective/);
  assert.match(p, /cut out clearly from the background by a thin bright rim light/);
  assert.match(p, /No text, no letters/);
  assert.match(p, /No gore, no blood/);
  assert.match(p, /area on the left for a short title/);
  assert.match(p, /anonymous, generic, fictional/);
  assert.ok(p.length < 2600, 'lời nhắc gọn: ' + p.length);
  const none = Thumb.aiThumbPrompt({ title: 'X', hasFrame: false });
  assert.doesNotMatch(none, /attached picture/);
  assert.match(Thumb.aiThumbPrompt({ title: 'He said "hi"\nnow' }), /Video title: "He said hi now"\./, 'bỏ ngoặc kép và xuống dòng trong tiêu đề');
});

test('lời nhắc: cắt đoạn kể dài, tiêu đề dài và danh sách chủ thể', () => {
  const p = Thumb.aiThumbPrompt({ title: 'T'.repeat(400), hook: 'h'.repeat(700), narration: 'n'.repeat(900), era: 'e'.repeat(500), subjects: Array.from({ length: 12 }, (_, i) => 's' + i + 'x'.repeat(100)) });
  assert.ok(p.length < 2600, 'dài ' + p.length);
  assert.ok(!/T{111}/.test(p) && !/n{221}/.test(p) && !/e{91}/.test(p) && !/h{241}/.test(p));
  assert.ok(!/s5x/.test(p), 'chỉ lấy 5 chủ thể đầu');
});

test('ngắt chữ ảnh bìa: HOA, tối đa 3 dòng, cân đối', () => {
  assert.deepEqual(Plan.thumbLines('Homes still occupied', 3), ['HOMES', 'STILL', 'OCCUPIED']);
  assert.deepEqual(Plan.thumbLines('Last round loaded', 2), ['LAST ROUND', 'LOADED']);
  assert.ok(Plan.thumbLines('Homes still occupied', 2).length <= 2);
  assert.deepEqual(Plan.thumbLines('Bunker', 3), ['BUNKER']);
  assert.deepEqual(Plan.thumbLines('', 3), []);
  assert.ok(Plan.thumbLines('one two three four five', 3).length <= 3);
});

test('vẽ chữ ảnh bìa: cỡ chữ lớn, vừa khung, dòng cuối màu nhấn, không chữ thì không vẽ lớp tối trái', () => {
  const calls = [];
  const g = new Proxy({ canvasCalls: calls }, {
    get(t, k) {
      if (k in t) return t[k];
      if (k === 'measureText') return s => ({ width: s.length * 68 * (parseFloat((g._font || '').replace(/^900 (\d+(\.\d+)?)px.*/, '$1')) || 100) / 100 });
      if (['createLinearGradient', 'createRadialGradient'].includes(k)) return () => ({ addColorStop() {} });
      return (...a) => { calls.push([k, ...a]); };
    },
    set(t, k, v) { if (k === 'font') t._font = v; t[k] = v; if (k === 'fillStyle') calls.push(['fillStyle', v]); return true; }
  });
  const r = Text.drawHook(g, ['HOMES', 'STILL', 'OCCUPIED'], { theme: 0 });
  assert.ok(r.font >= 100 && r.font <= 1080 * 0.2, 'cỡ chữ ' + r.font + ' (chữ ít, không chiếm hết khung)');
  assert.ok(r.box.x1 <= 1920 * 0.5, 'chữ nằm nửa trái');
  const fills = calls.filter(c => c[0] === 'fillText').map(c => c[1]);
  assert.deepEqual(fills, ['HOMES', 'STILL', 'OCCUPIED']);
  const colors = calls.filter(c => c[0] === 'fillStyle' && typeof c[1] === 'string' && c[1][0] === '#').map(c => c[1]);
  assert.equal(colors.at(-1), Text.THEMES[0].accent, 'dòng cuối màu nhấn');
  assert.equal(colors[0], Text.THEMES[0].fill);
  const empty = Text.drawHook(new Proxy({}, { get: (t, k) => (k === 'createLinearGradient' || k === 'createRadialGradient' ? () => ({ addColorStop() {} }) : () => {}), set: () => true }), [], {});
  assert.equal(empty.font, 0);
});

test('nối dây: IPC lifeAiThumb, nền lưu cạnh video, hàng đợi Muse, giao diện', () => {
  const main = read('main.cjs'), life = read('life-main.cjs'), ui = read('life-ui.js'), html = read('index.html'), pre = read('preload.cjs');
  assert.match(pre, /'lifeAiThumb'/);
  assert.match(main, /async function museImageFile\(/);
  assert.match(main, /createLifeFeature\(\{museImage:museImageFile,/);
  assert.match(main, /kind:'image',prompt,references:refs,image:refs\[0\]\|\|'',aspect:'16:9'/);
  assert.match(life, /lifeAiThumb: async data =>/);
  assert.match(life, /thumbBaseCandidates\(dirOf\(id\),index\)/);
  assert.match(life, /museImage\(\{prompt,references:hasFrame\?\[frame\]:\[\],dir,name:`nen-ai-\$\{index\+1\}`\}\)/);
  assert.match(life, /data\?\.reuse===true/);
  assert.match(ui, /drawAiThumb\(ctx,id,i,text,false\)/, 'tạo mới: Muse vẽ nền');
  assert.match(ui, /drawAiThumb\(ctx,id,index,text,true\)/, 'vẽ lại chữ: dùng lại nền');
  assert.match(ui, /lifeThumbText\.drawHook\(/);
  assert.ok(html.indexOf('life-thumb-text.js') > 0 && html.indexOf('life-thumb-text.js') < html.indexOf('life-ui.js'), 'nạp life-thumb-text.js trước life-ui.js');
});

test('thumbBaseCandidates: đường dẫn nền theo số thứ tự', () => {
  const c = Thumb.thumbBaseCandidates('/x/Truyen', 1);
  assert.equal(c.length, 4);
  assert.ok(c[0].replace(/\\/g, '/').endsWith('/Truyen/anh-bia/nen-ai-2.png'));
});
