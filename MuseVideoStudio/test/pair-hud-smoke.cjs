// Bộ vẽ chữ canvas thật (Chromium): kích thước ảnh theo bố cục, pin chạy đủ khung, nhiều ngôn ngữ, dữ liệu lạ không làm hỏng trang.
const pw = (() => { try { return require('playwright-core'); } catch { return require('playwright'); } })();
const http = require('http'), fs = require('fs/promises'), path = require('path'), assert = require('assert/strict'), crypto = require('crypto');
(async () => {
  const src = path.join(__dirname, '../src');
  const server = http.createServer(async (req, res) => {
    const f = path.join(src, decodeURIComponent(req.url.split('?')[0]).replace(/^\//, '') || 'pair-hud.html');
    if (!f.startsWith(src)) { res.writeHead(403); return res.end(); }
    try { const b = await fs.readFile(f); res.setHeader('Content-Type', f.endsWith('.ttf') ? 'font/ttf' : f.endsWith('.js') ? 'application/javascript' : 'text/html'); res.end(b); } catch { res.writeHead(404); res.end(); }
  });
  await new Promise(r => server.listen(0, '127.0.0.1', r));
  const browser = await pw.chromium.launch({ executablePath: process.env.CHROMIUM_PATH || undefined, headless: true, args: ['--no-sandbox'] });
  try {
    const page = await browser.newPage(), errors = [];
    page.on('pageerror', e => errors.push(e.message));
    await page.goto(`http://127.0.0.1:${server.address().port}/pair-hud.html`);
    assert.equal(await page.evaluate(() => PairHud.ready()), true);
    const rect = r => [r.w, r.h];
    const size = url => { assert.match(url, /^data:image\/png;base64,/); const b = Buffer.from(url.split(',')[1], 'base64'); return [b.readUInt32BE(16), b.readUInt32BE(20)]; };
    const hash = url => crypto.createHash('sha1').update(url).digest('hex');
    const init = (o) => page.evaluate(o => PairHud.init(o), o);
    const base = { title: 'Raised with yelling and raised with listening', left: 'RAISED WITH YELLING', right: 'RAISED WITH LISTENING', meter: 'CONFIDENCE', total: 66, lang: 'en', tagline: 'SAME CHILD, TWO PATHS', lessonsTitle: 'WHAT WE LEARNED' };
    for (const [layout, dims] of [['side', [1920, 1080]], ['stack', [1080, 1920]]]) {
      await init({ ...base, layout });
      const geo = require('../src/pair-hud.js').geometry(layout), rect = r => [r.w, r.h];
      for (const [name, call, want] of [['base', () => PairHud.base(), dims], ['tag', () => PairHud.tag(7, 'AGE 12'), rect(geo.tag)], ['caption', () => PairHud.caption('He stops raising his hand in class.'), rect(geo.caption)], ['intro', () => PairHud.intro(), dims]]) {
        const url = await page.evaluate(call);
        assert.deepEqual(size(url), want, `${layout}/${name}`);
      }
      const seq = await page.evaluate(() => PairHud.meterSeq('L', 100, 60));
      assert.equal(seq.length, 24, 'pin chạy: 4 khung đứng yên + 20 khung chạy');
      assert.ok(seq.every(u => size(u).join() === rect(geo.meter.L).join()), 'pin trái đúng kích thước khung');
      assert.deepEqual(size((await page.evaluate(() => PairHud.meterSeq('R', 100, 90)))[0]), rect(geo.meter.R));
      assert.notEqual(hash(seq[0]), hash(seq[23]), 'đầu và cuối khác nhau');
      assert.equal(hash(seq[0]), hash(seq[3]), '4 khung đầu đứng yên');
      assert.equal((await page.evaluate(() => PairHud.meterSeq('R', 98, 98))).length, 1, 'không đổi thì chỉ một khung');
      const outro = await page.evaluate(() => PairHud.outro(['Stay calm before you speak', 'Ask before you judge', 'Praise the effort'], 'Every child is shaped by the voices they hear.'));
      assert.ok(outro.length >= 3 && outro.every(u => size(u).join() === dims.join()), `${layout} outro ${outro.length} lớp`);
      assert.equal(new Set(outro.map(hash)).size, outro.length, 'mỗi lớp khác nhau (bài học hiện dần)');
    }
    // nhiều ngôn ngữ (chữ Latinh, Cyrillic, Hán, Ả Rập, Devanagari, Thái, Nhật, Hàn): vẽ không lỗi và ra ảnh khác nhau
    const samples = { en: 'He stops raising his hand.', vi: 'Cậu bé thôi giơ tay phát biểu.', ru: 'Он перестаёт поднимать руку.', zh: '他不再举手发言。', ar: 'يتوقف عن رفع يده في الصف.', hi: 'वह कक्षा में हाथ उठाना बंद कर देता है।', th: 'เขาเลิกยกมือในห้องเรียน', ja: '彼は授業で手を挙げなくなる。', ko: '그는 수업 중에 손을 들지 않는다.' };
    const hashes = new Set();
    for (const [lang, text] of Object.entries(samples)) {
      await init({ ...base, layout: 'side', lang, title: text, left: text.slice(0, 14), right: text.slice(0, 12) });
      const url = await page.evaluate(t => PairHud.caption(t), text);
      assert.deepEqual(size(url), rect(require('../src/pair-hud.js').geometry('side').caption));
      hashes.add(hash(url));
    }
    assert.equal(hashes.size, Object.keys(samples).length, 'mỗi ngôn ngữ ra hình khác nhau');
    // dữ liệu lạ (rất dài, thẻ HTML, ký tự điều khiển, chuỗi rỗng) không làm hỏng trang
    await init({ ...base, layout: 'side', title: '<img src=x onerror="window.pwned=1">'.repeat(20), left: '', right: 'x'.repeat(300) });
    for (const text of ['', '<b>x</b>'.repeat(50), 'A'.repeat(600), '\u0000‮\n\t' + 'مرحبا']) assert.deepEqual(size(await page.evaluate(t => PairHud.caption(t), text)), rect(require('../src/pair-hud.js').geometry('side').caption));
    await page.evaluate(() => PairHud.intro());
    assert.equal(await page.evaluate(() => window.pwned), undefined, 'không chạy mã trong dữ liệu');
    // ---- Thumbnail 16:9: 5 kiểu, JPEG 1920×1080 ≤ 1,9 MB (kể cả khung hình nhiễu nặng), nhiều ngôn ngữ, dữ liệu lạ, ảnh hỏng
    const Hud = require('../src/pair-hud.js');
    const jpegSize = url => {
      assert.match(url, /^data:image\/jpeg;base64,/);
      const b = Buffer.from(url.split(',')[1], 'base64');
      assert.deepEqual([b[0], b[1]], [0xff, 0xd8]);
      for (let i = 2; i < b.length - 9;) {
        if (b[i] !== 0xff) { i++; continue; }
        const m = b[i + 1];
        if (m >= 0xc0 && m <= 0xcf && ![0xc4, 0xc8, 0xcc].includes(m)) return { w: b.readUInt16BE(i + 7), h: b.readUInt16BE(i + 5), bytes: b.length };
        i += 2 + b.readUInt16BE(i + 2);
      }
      throw Error('không thấy SOF');
    };
    const frames = await page.evaluate(() => {
      const make = (w, h, hue, noise) => {
        const c = document.createElement('canvas'); c.width = w; c.height = h; const x = c.getContext('2d');
        const g = x.createLinearGradient(0, 0, w, h); g.addColorStop(0, `hsl(${hue},70%,55%)`); g.addColorStop(1, `hsl(${hue + 60},60%,25%)`); x.fillStyle = g; x.fillRect(0, 0, w, h);
        x.fillStyle = '#fff'; x.beginPath(); x.arc(w * .5, h * .45, h * .18, 0, 7); x.fill();
        if (noise) { const d = x.getImageData(0, 0, w, h); for (let i = 0; i < d.data.length; i += 4) { d.data[i] = Math.random() * 255; d.data[i + 1] = Math.random() * 255; d.data[i + 2] = Math.random() * 255; } x.putImageData(d, 0, 0); }
        return c.toDataURL('image/jpeg', .95);
      };
      return { l: make(1280, 1280, 20, false), r: make(1280, 720, 190, false), noisyL: make(1280, 1280, 0, true), noisyR: make(1280, 1280, 0, true) };
    });
    const thumbOpts = (extra = {}) => ({ variant: 0, leftImage: frames.l, rightImage: frames.r, title: 'The Same Child, Two Fathers: Yelling vs Listening', left: 'RAISED WITH YELLING', right: 'RAISED WITH LISTENING', meter: 'CONFIDENCE', leftScore: 22, rightScore: 90, lang: 'en', ...extra });
    const thumb = o => page.evaluate(o => PairHud.thumb(o), o);
    assert.deepEqual([Hud.THUMB.W, Hud.THUMB.H, Hud.THUMB.STYLES], [1920, 1080, 5]);
    assert.equal(Hud.thumbCount('gear'),4);
    assert.equal(Hud.thumbCount('life'),5);
    assert.deepEqual(Hud.featuredLabels('Raised with yelling','Raised with listening','en'),['YELLING','LISTENING']);
    assert.equal(Hud.featuredHook('The Same Kid','Age 13',['YELLING','LISTENING'],'en'),'AGE 13');
    const styleHashes = new Set();
    for (let v = 0; v < Hud.THUMB.STYLES; v++) {
      const url = await thumb(thumbOpts({ variant: v }));
      const info = jpegSize(url);
      assert.deepEqual([info.w, info.h], [1920, 1080], `kiểu ${v}`);
      assert.ok(info.bytes <= Hud.THUMB.MAX_BYTES, `kiểu ${v} nặng ${info.bytes}`);
      styleHashes.add(hash(url));
      if (process.env.THUMB_OUT) await fs.writeFile(path.join(process.env.THUMB_OUT, `thumb-${v}.jpg`), Buffer.from(url.split(',')[1], 'base64'));
    }
    assert.equal(styleHashes.size, 5, '5 kiểu cho 5 hình khác nhau');
    assert.equal(hash(await thumb(thumbOpts({ variant: 0 }))), hash(await thumb(thumbOpts({ variant: 5 }))), 'kiểu 6 vòng lại kiểu 1');
    assert.equal(hash(await thumb(thumbOpts({ variant: 1 }))), hash(await thumb(thumbOpts({ variant: -4 }))), 'số âm vẫn về đúng kiểu');
    for (let v = 0; v < Hud.THUMB.STYLES; v++) {
      const info = jpegSize(await thumb(thumbOpts({ variant: v, leftImage: frames.noisyL, rightImage: frames.noisyR })));
      assert.ok(info.bytes <= Hud.THUMB.MAX_BYTES, `nhiễu nặng kiểu ${v}: ${info.bytes} byte`);
      assert.deepEqual([info.w, info.h], [1920, 1080]);
    }
    const langs = { ar: 'من الطفل نفسه إلى أبوين مختلفين', zh: '同一个孩子，两种父亲', th: 'เด็กคนเดียวกัน พ่อสองแบบ', ja: '同じ子ども、二人の父親', ru: 'Один ребёнок, два отца', hi: 'एक ही बच्चा, दो पिता', ko: '같은 아이, 두 아버지', vi: 'Cùng một đứa trẻ, hai người cha' };
    const langHashes = new Set();
    for (const [lang, text] of Object.entries(langs)) for (let v = 0; v < 4; v++) {
      const url = await thumb(thumbOpts({ variant: v, lang, title: text, left: text.slice(0, 10), right: text.slice(-9) }));
      assert.deepEqual([jpegSize(url).w, jpegSize(url).h], [1920, 1080], `${lang}/${v}`);
      if (v === 0) langHashes.add(hash(url));
    }
    assert.equal(langHashes.size, Object.keys(langs).length, 'mỗi ngôn ngữ ra hình khác nhau');
    for (let v = 0; v < 4; v++) for (const extra of [
      { title: 'A'.repeat(300), left: 'x'.repeat(300), right: '' },
      { title: '', left: '', right: '' },
      { title: '<img src=x onerror="window.pwned=2">'.repeat(10), left: '<b>x</b>', right: '\u0000‮\n\t' },
      { leftScore: NaN, rightScore: undefined },
      { leftScore: 250, rightScore: -40 },
      { meter: '' }
    ]) assert.deepEqual([jpegSize(await thumb(thumbOpts({ variant: v, ...extra }))).w], [1920], `dữ liệu lạ kiểu ${v}`);
    assert.equal(await page.evaluate(() => window.pwned), undefined, 'thumbnail không chạy mã trong dữ liệu');
    await assert.rejects(thumb(thumbOpts({ leftImage: 'data:image/jpeg;base64,AAAA' })), /Không đọc được khung hình/);
    await assert.rejects(thumb(thumbOpts({ rightImage: '' })), /Không đọc được khung hình/);
    // Dấu ✓ xanh (bên đúng) / ✗ đỏ (bên sai): có trên thumbnail mọi kiểu và trên lớp nền video; đo màu thật ở viền ô vuông của huy hiệu ở hai góc.
    const pixel = (url, x, y) => page.evaluate(async ({ url, x, y }) => { const img = new Image(); img.src = url; await img.decode(); const c = document.createElement('canvas'); c.width = img.width; c.height = img.height; const g = c.getContext('2d'); g.drawImage(img, 0, 0); return Array.from(g.getImageData(x, y, 1, 1).data); }, { url, x, y });
    const isRed = ([r, g, b]) => r > 150 && r > g + 70 && r > b + 60, isGreen = ([r, g, b]) => g > 110 && g > r + 60 && g > b + 20;
    for (let v = 0; v < Hud.THUMB.STYLES; v++) {
      const right = await thumb(thumbOpts({ variant: v, verdict: 'R' })), left = await thumb(thumbOpts({ variant: v, verdict: 'L' })), none = await thumb(thumbOpts({ variant: v })), junk = await thumb(thumbOpts({ variant: v, verdict: 'X' }));
      if (v===Hud.THUMB.FEATURED) {
        assert.equal(hash(right),hash(left),'thumbnail nổi bật để khuôn mặt kể chuyện thay cho chấm ✓ ✗');
        assert.notEqual(hash(await thumb(thumbOpts({variant:v,beatLabel:'AGE 13'}))), hash(none),'mốc tuổi xuất hiện khi có dữ liệu');
        continue;
      }
      assert.equal(new Set([hash(right), hash(left), hash(none)]).size, 3, `kiểu ${v}: có dấu, đổi bên, không dấu đều khác nhau`);
      assert.equal(hash(junk), hash(none), `kiểu ${v}: kết luận lạ bị bỏ qua`);
      assert.ok(isRed(await pixel(right, 118, 37)) && isGreen(await pixel(right, 1920 - 118, 37)), `kiểu ${v}: bên phải đúng thì ✗ đỏ ở góc trái, ✓ xanh ở góc phải`);
      assert.ok(isGreen(await pixel(left, 118, 37)) && isRed(await pixel(left, 1920 - 118, 37)), `kiểu ${v}: bên trái đúng thì ✓ xanh ở góc trái, ✗ đỏ ở góc phải`);
    }
    for (const layout of ['side', 'stack']) {
      await init({ ...base, layout });
      const plain = await page.evaluate(() => PairHud.base());
      await init({ ...base, layout, verdict: 'R' });
      const marked = await page.evaluate(() => PairHud.base());
      assert.deepEqual(size(marked), size(plain), `${layout}: kích thước lớp nền không đổi`);
      assert.notEqual(hash(marked), hash(plain), `${layout}: lớp nền có thêm dấu ✓ ✗`);
      await init({ ...base, layout, verdict: 'L' });
      assert.notEqual(hash(await page.evaluate(() => PairHud.base())), hash(marked), `${layout}: đổi bên thì dấu đổi`);
      await init({ ...base, layout, verdict: 'X' });
      assert.equal(hash(await page.evaluate(() => PairHud.base())), hash(plain), `${layout}: kết luận lạ bị bỏ qua`);
    }
    assert.equal(Hud.hookOf('The Same Child, Two Fathers: Yelling vs Listening'), 'The Same Child, Two Fathers');
    assert.equal(Hud.hookOf('Short'), 'Short');
    assert.equal(Hud.hookOf('A: B'), 'A: B', 'vế đầu quá ngắn: giữ nguyên');
    assert.equal(Hud.hookOf('Why one calm word beats ten loud ones in every home'), 'Why one calm word beats ten loud ones in every home', 'không có dấu tách: giữ nguyên');
    assert.equal(Hud.hookOf('x'.repeat(60) + ': y'), 'x'.repeat(60) + ': y', 'vế đầu quá dài: giữ nguyên');
    assert.equal(Hud.hookOf(null), '');
    // ---- Chế độ khí tài: bảng thông số phẳng (giá trị + đơn vị + thanh so sánh), màu riêng từng bên, bên hơn viền màu, KHÔNG còn %, mũi tên hay quầng sáng.
    const census = url => page.evaluate(async url => {
      const img = new Image(); img.src = url; await img.decode();
      const c = document.createElement('canvas'); c.width = img.width; c.height = img.height; const g = c.getContext('2d'); g.drawImage(img, 0, 0);
      const d = g.getImageData(0, 0, c.width, c.height).data, n = { amber: 0, steel: 0, grey: 0, white: 0, light: 0, mint: 0, translucent: 0 };
      for (let i = 0; i < d.length; i += 4) {
        const [r, gg, b, a] = [d[i], d[i + 1], d[i + 2], d[i + 3]]; if (a < 240) { n.translucent++; continue; }
        if (Math.abs(r - 232) < 10 && Math.abs(gg - 165) < 10 && Math.abs(b - 58) < 14) n.amber++;
        if (Math.abs(r - 90) < 10 && Math.abs(gg - 169) < 10 && Math.abs(b - 232) < 10) n.steel++;
        if (Math.abs(r - 123) < 8 && Math.abs(gg - 135) < 8 && Math.abs(b - 147) < 8) n.grey++;
        if (r > 235 && gg > 235 && b > 235) n.white++;
        if (r > 170 && gg > 170 && b > 170) n.light++;
        if (gg > 180 && r < 170 && b > 110 && b < 230 && gg > r + 40) n.mint++;
      }
      return n;
    }, url);
    for (const layout of ['side', 'stack']) {
      await init({ ...base, layout, mode: 'gear', total: 7, tally: { left: 3, right: 2, rounds: 5 }, wonLabel: 'CATEGORIES WON' });
      const geo = Hud.geometry(layout), seqOf = (side, row) => page.evaluate(([s, r]) => PairHud.specSeq(s, r), [side, row]);
      const row = { label: 'RANGE', leftValue: '3.700 km', rightValue: '2.900 km', winner: 'L', bars: [100, 78] };
      const L = await seqOf('L', row), R = await seqOf('R', row);
      assert.equal(L.length, 24, `${layout}: thanh thông số chạy 4 khung đứng yên + 20 khung chạy`);
      assert.ok(L.every(u => size(u).join() === rect(geo.meter.L).join()) && R.every(u => size(u).join() === rect(geo.meter.R).join()), `${layout}: bảng thông số đúng kích thước khung`);
      assert.equal(hash(L[0]), hash(L[3]), `${layout}: 4 khung đầu đứng yên`); assert.notEqual(hash(L[3]), hash(L[23]), `${layout}: thanh dài ra`);
      const [l0, l1, r1] = [await census(L[0]), await census(L.at(-1)), await census(R.at(-1))];
      assert.ok(l1.amber - l0.amber > 4000, `${layout}: thanh bên hơn tô màu hổ phách của bên trái (${l0.amber} → ${l1.amber})`);
      assert.ok(l1.steel < 60 && l1.grey < 400, `${layout}: bên trái không lẫn màu bên phải / thanh xám của bên thua (${l1.steel}/${l1.grey})`);
      assert.ok(r1.grey > 3000, `${layout}: bên thua (thanh 78%) tô xám (${r1.grey})`);
      assert.ok(r1.steel < 1500 && r1.amber < 60, `${layout}: bên thua chỉ còn vạch màu mép trái, không viền tô màu (${r1.steel}/${r1.amber})`);
      assert.ok(l1.white > 300 && r1.light > 300, `${layout}: có số + đơn vị (bên hơn trắng, bên thua xám nhạt) (${l1.white}/${r1.light})`);
      assert.ok(l1.white > r1.white, `${layout}: số của bên hơn sáng hơn bên thua`);
      assert.equal(l1.mint + r1.mint + l1.translucent * 0, 0, `${layout}: không còn thanh xanh mint của chế độ Cuộc sống`);
      // bên thắng viền màu: bên phải thắng thì viền xanh thép nhiều hẳn lên
      const flip = await census((await seqOf('R', { ...row, winner: 'R' })).at(-1));
      assert.ok(flip.steel - r1.steel > 800, `${layout}: bên hơn có viền màu (${r1.steel} → ${flip.steel})`);
      // không thanh (giới thiệu «-» hoặc giá trị chữ): một khung; ngang nhau (=) vẫn có thanh
      assert.equal((await seqOf('L', { label: 'YEAR IN SERVICE', leftValue: '2015', rightValue: '2020', winner: '-', bars: null })).length, 1, `${layout}: không so hơn kém → một khung`);
      assert.equal((await seqOf('R', { label: 'CREW', leftValue: '1', rightValue: '1', winner: '=', bars: [100, 100] })).length, 24);
      // giá trị dài, có tiền tố, khoảng và chữ Việt / Nga vẫn vẽ được, kích thước đúng
      for (const v of ['Mach 1,6', '1.800–2.200 km', '110 triệu USD/chiếc', 'Мах. 2 495 км/ч', 'x'.repeat(60), '']) assert.deepEqual(size((await seqOf('L', { ...row, label: 'TẦM BAY TỐI ĐA CỦA KHÍ TÀI', leftValue: v })).at(-1)), rect(geo.meter.L));
      // thẻ kết có bảng tỉ số hạng mục thắng; không có tỉ số thì gọn hơn nhưng vẫn đủ lớp
      const outro = await page.evaluate(() => PairHud.outro(['Each jet fits a different mission', 'Price matters as much as speed'], 'Which would you pick?'));
      assert.ok(outro.length === 4 && outro.every(u => size(u).join() === (layout === 'side' ? [1920, 1080] : [1080, 1920]).join()), `${layout}: thẻ kết khí tài ${outro.length} lớp`);
      assert.equal(new Set(outro.map(hash)).size, outro.length);
      await init({ ...base, layout, mode: 'gear', total: 7 });
      assert.notEqual(hash((await page.evaluate(() => PairHud.outro(['A line', 'B line'], 'Closing')))[0]), hash(outro[0]), `${layout}: có tỉ số thì lớp nền thẻ kết khác`);
      const intro = await page.evaluate(() => PairHud.intro());
      assert.deepEqual(size(intro), layout === 'side' ? [1920, 1080] : [1080, 1920]);
      // chế độ Cuộc sống (cùng trang, đổi lại): cùng giao diện phẳng, thanh pin đầy dần theo mức, KHÔNG còn số %
      await init({ ...base, layout });
      const lifeAt = (a, b) => page.evaluate(([a, b]) => PairHud.meterSeq('L', a, b), [a, b]).then(q => q.at(-1));
      const [lowBar, highBar, fullBar] = [await census(await lifeAt(60, 35)), await census(await lifeAt(60, 88)), await lifeAt(60, 100)];
      assert.ok(highBar.mint - lowBar.mint > 3000, `${layout}: mức 88 dài hơn mức 35 (mint ${lowBar.mint} → ${highBar.mint})`);
      const mw = geo.meter.L.w - 32, mh = geo.meter.L.h - 32, byy = 48, bhh = mh - byy - 20;
      assert.ok(isGreen(await pixel(fullBar, 16 + mw - 28 - 4, 16 + byy + bhh / 2)), `${layout}: mức 100 đầy tới sát mép phải, không chừa chỗ cho số %`);
      assert.ok(isRed(await pixel(await lifeAt(60, 20), 16 + 34 + 10, 16 + byy + bhh / 2)), `${layout}: mức thấp tô đỏ`);
      await init({ ...base, layout, mode: 'gear' });
      // hai chế độ dùng chung nền phẳng (nhãn, vạch chia)
      const gearBase = await page.evaluate(() => PairHud.base());
      await init({ ...base, layout });
      const lifeBase = await page.evaluate(() => PairHud.base());
      assert.deepEqual(size(gearBase), size(lifeBase));
      assert.equal(hash(gearBase), hash(lifeBase), `${layout}: lớp nền cùng giao diện phẳng ở cả hai chế độ`);
    }
    {   // bộ đếm có nền tối: điểm ảnh ngay dưới huy hiệu tối, không còn đường chia sáng cắt qua chữ
      await init({ ...base, layout: 'side', mode: 'gear', total: 66 });
      const tag = await page.evaluate(() => PairHud.tag(29, 'URBAN OPS'));
      const [r, g, b] = await pixel(tag, 160 - 44, 62 + 29 + 6 + 17);
      assert.ok(r < 60 && g < 70 && b < 80, `nền tối sau bộ đếm: ${r},${g},${b}`);
    }
    // thumbnail khí tài: mỗi nửa chỉ lấy 60% ngang phía bên mình
    {
      const sideImages = await page.evaluate(() => {
        const make = (left, right) => { const c = document.createElement('canvas'); c.width = 1000; c.height = 1000; const x = c.getContext('2d'); x.fillStyle = left; x.fillRect(0, 0, 500, 1000); x.fillStyle = right; x.fillRect(500, 0, 500, 1000); return c.toDataURL('image/jpeg', .95); };
        return { both: make('#e02020', '#2020e0') };
      });
      for (const v of [0, 2, 3]) {
        const gearUrl = await thumb(thumbOpts({ variant: v, mode: 'gear', leftImage: sideImages.both, rightImage: sideImages.both }));
        const lifeUrl = await thumb(thumbOpts({ variant: v, leftImage: sideImages.both, rightImage: sideImages.both }));
        assert.notEqual(hash(gearUrl), hash(lifeUrl), `kiểu ${v}: thumbnail khí tài cắt theo bên`);
        const info = jpegSize(gearUrl);
        assert.deepEqual([info.w, info.h], [1920, 1080]);
        const [lr, , lb] = await pixel(gearUrl, 300, 600), [rr_, , rb] = await pixel(gearUrl, 1620, 600);
        assert.ok(lr > lb, `kiểu ${v}: nửa trái thấy phần đỏ của bên trái (${lr},${lb})`);
        assert.ok(rb > rr_, `kiểu ${v}: nửa phải thấy phần xanh của bên phải (${rr_},${rb})`);
        const withSpec = await thumb(thumbOpts({ variant: v, mode: 'gear', leftImage: sideImages.both, rightImage: sideImages.both, spec: { label: 'RANGE', leftValue: '3.700 km', rightValue: '2.900 km', winner: 'L' }, tally: { left: 3, right: 2, rounds: 5 }, wonLabel: 'CATEGORIES WON' }));
        assert.ok(jpegSize(withSpec).bytes <= Hud.THUMB.MAX_BYTES + 5e4, `kiểu ${v}: ảnh bìa khí tài có số liệu nhẹ hơn 2 MB`);
        if (v === 0 || v === 3) assert.notEqual(hash(withSpec), hash(gearUrl), `kiểu ${v}: có ô giá trị hai bên khi có số liệu`);
      }
      {   // kiểu «Điểm cuối»: số hạng mục thắng thay cho số %
        const noTally = await thumb(thumbOpts({ variant: 1, mode: 'gear', leftImage: sideImages.both, rightImage: sideImages.both }));
        const tallied = await thumb(thumbOpts({ variant: 1, mode: 'gear', leftImage: sideImages.both, rightImage: sideImages.both, tally: { left: 3, right: 2, rounds: 5 }, wonLabel: 'CATEGORIES WON' }));
        assert.notEqual(hash(noTally), hash(tallied)); assert.deepEqual([jpegSize(tallied).w, jpegSize(tallied).h], [1920, 1080]);
      }
      {   // kiểu «Điểm cuối» chế độ Cuộc sống: mũi tên lớn ▼ đỏ (bên thấp) / ▲ xanh (bên cao) + thanh pin to, KHÔNG số %
        const mk = (l, r) => thumb(thumbOpts({ variant: 1, leftImage: frames.l, rightImage: frames.r, leftScore: l, rightScore: r }));
        const a = await mk(38, 97), b = await mk(97, 38), eq = await mk(60, 60);
        assert.ok(isRed(await pixel(a, 480, 450)) && isGreen(await pixel(a, 1440, 550)), 'bên thấp ▼ đỏ, bên cao ▲ xanh');
        assert.ok(isGreen(await pixel(b, 480, 550)) && isRed(await pixel(b, 1440, 450)), 'đổi bên thì đổi mũi tên');
        assert.equal(new Set([hash(a), hash(b), hash(eq)]).size, 3, 'bằng nhau: dấu =, khác hai ảnh kia');
        assert.ok(isGreen(await pixel(a, 1440 - 340 + 600, 692)), 'thanh bên cao (97) đầy gần hết, bên thấp (38) tô vàng');
        const [yr, yg, yb] = await pixel(a, 480 - 340 + 100, 692);
        assert.ok(yr > 180 && yg > 130 && yb < 110, `thanh bên thấp (38) màu vàng (${yr},${yg},${yb})`);
      }
    }
    assert.equal(errors.length, 0, errors.join('\n'));
    console.log('pair hud smoke ok');
  } finally { await browser.close(); server.close(); }
})().catch(e => { console.error(e); process.exit(1); });
