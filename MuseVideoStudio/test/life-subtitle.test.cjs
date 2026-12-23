// Phụ đề truyện chiến tranh: chọn font / cỡ / vị trí, in lên video sau cùng (ASS) nên luôn nằm trên người và vật 3D.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const Sub = require('../src/life-subtitle.js');
const Plan = require('../src/life-plan.js');
const Service = require('../src/life-service.cjs');

const root = path.join(__dirname, '..');
const read = f => fs.readFileSync(path.join(root, f), 'utf8');
const tl = (...caps) => ({ scenes: [{ captions: caps.map(([t0, t1, text]) => ({ t0, t1, text })) }] });
const hasFfmpeg = spawnSync('ffmpeg', ['-version']).status === 0;

test('chuẩn hóa lựa chọn phụ đề: font lạ về mặc định, cỡ và vị trí bị chặn trong khoảng cho phép', () => {
  assert.deepEqual(Sub.normalize(undefined), { font: '', size: 1, pos: .898, cards: true, edit: true });
  assert.equal(Sub.normalize({ font: 'khong-co' }).font, '');
  assert.equal(Sub.normalize({ font: 'oswald' }).font, 'oswald');
  assert.equal(Sub.normalize({ size: 99 }).size, Sub.SIZE.max);
  assert.equal(Sub.normalize({ size: '0,2' }).size, Sub.SIZE.min);
  assert.equal(Sub.normalize({ pos: -3 }).pos, Sub.POS.min);
  assert.equal(Sub.normalize({ pos: 5 }).pos, Sub.POS.max);
  assert.equal(Sub.normalize({ size: 'abc', pos: null }).size, 1);
  assert.deepEqual(Plan.options({ subtitle: { font: 'lato', size: 1.3, pos: .8 } }).subtitle, { font: 'lato', size: 1.3, pos: .8, cards: true, edit: true });
  assert.equal(Sub.normalize({ edit: false }).edit, false);
  assert.deepEqual(Plan.options({}).subtitle, Sub.normalize());
});

test('vị trí mặc định của chữ 3D (khi không có phụ đề in sau cùng) trùng vị trí cũ của các bản trước', () => {
  const legacy = [-.372, -.346, -.322];
  for (let rows = 1; rows <= 3; rows++) assert.ok(Math.abs(Sub.centreY({}, rows) - legacy[rows - 1]) < .002, `${rows} dòng: ${Sub.centreY({}, rows)}`);
  assert.ok(Sub.centreY({ pos: .6 }, 1) > Sub.centreY({}, 1), 'kéo vị trí lên thì tâm chữ cao hơn');
});

test('có nhiều font, mỗi font có tệp TTF thật trong assets/fonts và có ghi chú giấy phép', () => {
  assert.ok(Sub.FONTS.length >= 15, 'ít nhất 15 lựa chọn font');
  assert.equal(new Set(Sub.FONTS.map(f => f.id)).size, Sub.FONTS.length, 'id không trùng');
  for (const f of Sub.FONTS.filter(f => f.file)) {
    const b = fs.readFileSync(path.join(root, 'assets', 'fonts', f.file));
    assert.ok([0x00010000, 0x74727565, 0x4f54544f].includes(b.readUInt32BE(0)), `${f.file} không phải tệp font`);
    assert.ok(f.cw > .25 && f.cw < .8, `${f.id}: độ rộng ký tự hợp lý`);
    assert.ok(f.family, `${f.id}: tên font cho ASS`);
  }
  const credits = read('assets/fonts/CREDITS.md');
  for (const f of Sub.FONTS.filter(f => f.file)) assert.ok(credits.includes(f.file), `CREDITS thiếu ${f.file}`);
  assert.equal(Sub.fontOf({ font: '' }).id, 'montserrat', 'mặc định dùng Montserrat Bold');
});

test('ASS: một dòng thoại cho mỗi phụ đề, đúng thời gian, tên font, cỡ chữ và vị trí', () => {
  const out = Sub.ass(tl([1, 3.5, 'Hello there'], [4, 6, 'Second line']), { font: 'oswald', size: 1.5, pos: .8, edit: false });
  const dia = out.split('\n').filter(l => l.startsWith('Dialogue:'));
  assert.equal(dia.length, 2);
  assert.match(dia[0], /^Dialogue: 0,0:00:01\.00,0:00:03\.50,Sub,/);
  assert.match(dia[0], /\\an2\\pos\(960,\d+\)/);
  assert.ok(dia[0].endsWith('Hello there'));
  assert.match(out, /Style: Sub,Oswald Bold,96,/, 'Oswald, cỡ 64 × 1,5 = 96');
  assert.match(out, /PlayResX: 1920\nPlayResY: 1080/);
  const y = line => Number(/\\pos\(960,(\d+)\)/.exec(line)[1]);
  const low = Sub.ass(tl([0, 1, 'x']), { pos: .9 }).split('\n').find(l => l.startsWith('Dialogue:'));
  const high = Sub.ass(tl([0, 1, 'x']), { pos: .6 }).split('\n').find(l => l.startsWith('Dialogue:'));
  assert.ok(y(high) < y(low), 'kéo vị trí lên thì chữ cao hơn');
  assert.ok(y(low) < 1080, 'chữ nằm trong khung');
  assert.equal(Sub.ass(tl(), {}).split('\n').filter(l => l.startsWith('Dialogue:')).length, 0);
});

test('ASS: ký tự điều khiển trong lời thoại bị bỏ để không phá lệnh, không rơi mất chữ', () => {
  const out = Sub.ass(tl([0, 1, 'a {\\an8} b\\Nc']), { edit: false });
  const line = out.split('\n').find(l => l.startsWith('Dialogue:'));
  assert.ok(!/\{\\an8\}/.test(line) && !/b\\Nc/.test(line.split('}').pop()), line);
  assert.ok(/a an8 bNc/.test(line));
  const long = 'word '.repeat(80);
  const rows = Sub.ass(tl([0, 1, long]), { edit: false }).split('\n').find(l => l.startsWith('Dialogue:')).split('\\N');
  assert.ok(rows.length >= 3, 'câu dài thì xuống nhiều dòng, không bị cắt');
  assert.equal(rows.join(' ').replace(/^.*\}/, '').split(/\s+/).filter(Boolean).length, 80);
});

test('font rộng (Courier) ngắt dòng sớm hơn font hẹp (Oswald) để không tràn khung 1920', () => {
  const wide = Sub.fitChars(Sub.fontOf({ font: 'courierprime' }), 64, 1920), narrow = Sub.fitChars(Sub.fontOf({ font: 'oswald' }), 64, 1920);
  assert.ok(wide < narrow);
  for (const f of Sub.FONTS) { const px = 64 * 1.8; assert.ok(Sub.fitChars(Sub.fontOf({ font: f.id }), px, 1920) * px * (Sub.fontOf({ font: f.id }).cw) <= 1920 * .86, f.id); }
});

test('subtitleFor trả về đường dẫn tệp font có thật; font mặc định để Blender dùng chữ có sẵn', () => {
  const a = Service.subtitleFor({ font: 'oswald', size: 1.2, pos: .8 });
  assert.equal(a.font, 'oswald'); assert.equal(a.size, 1.2); assert.ok(fs.existsSync(a.file) && a.file.endsWith('oswald.ttf'));
  assert.equal(Service.subtitleFor({}).file, '');
});

test('in phụ đề thật bằng ffmpeg: có chữ ở dải dưới khung, đúng vị trí, và chữ nằm trên cùng', { skip: !hasFfmpeg }, async () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'muse-sub-'));
  const timeline = { era: 'ww2', total: 3, scenes: [{ captions: [{ t0: 0, t1: 3, text: 'Tôi không biết đại úy sẽ hỏi tôi.' }] }], sub: Service.subtitleFor({ font: 'oswald', size: 1.2, pos: .86 }) };
  const filter = await Service.burnSubtitles(timeline, dir, 'ffmpeg');
  assert.equal(filter, 'ass=subs.ass:fontsdir=fonts');
  assert.equal(timeline.sub.burn, true, 'Blender được báo bỏ chữ 3D');
  assert.ok(fs.existsSync(path.join(dir, 'fonts', 'oswald.ttf')) && fs.existsSync(path.join(dir, 'subs.ass')));
  const frame = (vf, out) => spawnSync('ffmpeg', ['-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=c=0x303030:s=1920x1080:d=2:r=5', '-vf', vf, '-ss', '1', '-frames:v', '1', '-f', 'rawvideo', '-pix_fmt', 'gray', out], { cwd: dir });
  assert.equal(frame(filter, path.join(dir, 'a.raw')).status, 0);
  assert.equal(frame('null', path.join(dir, 'b.raw')).status, 0);
  const a = fs.readFileSync(path.join(dir, 'a.raw')), b = fs.readFileSync(path.join(dir, 'b.raw'));
  const bright = (buf, y0, y1) => { let n = 0; for (let y = y0; y < y1; y++) for (let x = 0; x < 1920; x++) if (buf[y * 1920 + x] > 200) n++; return n; };
  assert.ok(bright(a, 820, 1000) > 1500, 'có chữ trắng ở khoảng 80–92 % chiều cao');
  assert.equal(bright(b, 820, 1000), 0, 'nền không có chữ thì không có điểm trắng');
  assert.equal(bright(a, 0, 700), 0, 'phần trên không bị chữ lọt vào');
  fs.rmSync(dir, { recursive: true, force: true });
});

test('thiếu libass thì không in và Blender vẫn tự vẽ chữ 3D như cũ', async () => {
  assert.equal(await Service.hasAss('/khong/co/ffmpeg'), false);
  const timeline = { era: 'ww2', scenes: [], sub: Service.subtitleFor({}) };
  assert.equal(await Service.burnSubtitles(timeline, os.tmpdir(), '/khong/co/ffmpeg'), '');
  assert.ok(!timeline.sub.burn);
});

test('nối vào giao diện, IPC, bộ dựng và gói cài', () => {
  const html = read('src/index.html');
  assert.ok(html.indexOf('life-subtitle.js') > 0 && html.indexOf('life-subtitle.js') < html.indexOf('life-plan.js'), 'nạp life-subtitle.js trước life-plan.js');
  for (const id of ['lifeSubFont', 'lifeSubSize', 'lifeSubPos', 'lifeSubPreview']) assert.ok(html.includes(`id="${id}"`), id);
  const ui = read('src/life-ui.js');
  assert.equal((ui.match(/subtitle: subtitle\(\)/g) || []).length, 3, 'cả ba lệnh dựng đều gửi phụ đề');
  assert.ok(/'lifeFont'/.test(read('src/preload.cjs')));
  const main = read('src/life-main.cjs');
  assert.ok(main.includes('lifeFont:') && main.includes('subtitle: config.subtitle') && main.includes('meta.subtitle'));
  assert.ok(/SUB\.get\('burn'\)/.test(read('src/life-blender.py')), 'Blender bỏ chữ 3D khi đã in sau cùng');
  const svc = read('src/life-service.cjs');
  assert.ok(svc.includes("[Quality.finishFilter(Q), WAR_LOOK, subFilter]"), 'chữ in SAU màu phim, không bị nhiễu hạt');
  const pkg = JSON.parse(read('package.json'));
  assert.ok(pkg.build.extraResources.some(r => r.from === 'assets/fonts' && r.to === 'life-assets/fonts'));
});

test('thẻ chữ chiến tranh: nơi chốn + thời kỳ khi đổi cảnh, tên hai phe ở trận đầu, đúng ngôn ngữ, tắt được', () => {
  const tl = { era: 'ww2', lang: 'vi', sides: [{ id: 'de', name: 'Germany', banner: '3A3C40' }, { id: 'fr', name: 'France', banner: '2A4C8A' }],
    scenes: [{ t0: 0, t1: 6, place: 'warcamp', tod: 'night', captions: [] }, { t0: 6, t1: 12, place: 'battlefield', tod: 'day', captions: [] }, { t0: 12, t1: 18, place: 'battlefield', tod: 'day', captions: [] }] };
  const c = Sub.cardsOf(tl, {});
  assert.deepEqual(c.filter(x => x.kind === 'place').map(x => x.lines[0]), ['Doanh trại', 'Chiến trường']);
  const sides = c.filter(x => x.kind === 'sides'); assert.equal(sides.length, 1); assert.deepEqual(sides[0].lines, ['Đức', 'đối đầu', 'Pháp']); assert.ok(sides[0].t0 >= 6);
  assert.equal(Sub.cardsOf({ ...tl, lang: 'en' }, {}).find(x => x.kind === 'sides').lines[0], 'Germany');
  assert.equal(Sub.cardsOf(tl, { cards: false }).length, 0);
  assert.match(Sub.ass(tl, {}), /\\an8\\pos\(960,\d+\).*Đức/);
});

test('ASS Tự dựng: chữ đang đọc tô vàng (\\k), mốc chữ nằm trong thời gian dòng, giữ ngắt dòng và không rơi chữ', () => {
  const line = Sub.ass(tl([2, 4, 'Ten thousand men held the gate!']), {}).split('\n').find(l => l.startsWith('Dialogue:'));
  assert.match(line, /\\1c&H0052D7FF&\\2c&H00FFFFFF&/);
  const ks = [...line.matchAll(/\\k(\d+)\}(\S+)/g)];
  assert.deepEqual(ks.map(m => m[2]), ['Ten', 'thousand', 'men', 'held', 'the', 'gate!']);
  const sum = ks.reduce((a, m) => a + Number(m[1]), 0);
  assert.ok(sum <= 200 && sum >= 150, 'tổng mốc chữ nằm trong 2 giây của dòng, chừa đuôi sau lời: ' + sum);
  assert.ok(Number(ks[1][1]) > Number(ks[2][1]), 'chữ dài đọc lâu hơn chữ ngắn');
  const long = 'word '.repeat(80);
  const l2 = Sub.ass(tl([0, 9, long]), {}).split('\n').find(l => l.startsWith('Dialogue:'));
  assert.ok(l2.split('\\N').length >= 3, 'vẫn xuống dòng');
  assert.equal((l2.match(/\\k\d+\}word/g) || []).length, 80);
  const evil = Sub.ass(tl([0, 1, 'a {\\an8} b']), {}).split('\n').find(l => l.startsWith('Dialogue:'));
  assert.ok(!/\{\\an8\}/.test(evil));
});

test('ASS Tự dựng: có giọng thật thì chữ đứng yên lúc giọng ngừng, chữ sau sáng đúng lúc giọng nói tiếp', () => {
  const v = []; for (let k = 0; k < 80; k++) v.push(k < 20 || k >= 40 ? .7 : 0);   // 20 mẫu/giây: nói 0–1 giây, ngừng 1–2 giây, nói tiếp 2–4 giây
  const q = { t0: 10, t1: 14, text: 'Hold. Then advance now' };
  const times = Sub.karaTimes(['Hold.', 'Then', 'advance', 'now'], q, { t0: 10, fps: 20, v });
  assert.ok(times[0][0] < .05 && times[0][1] <= 1.01, 'chữ đầu trong đoạn nói đầu: ' + times[0]);
  assert.ok(times[1][0] >= 1.99, 'chữ sau chỗ ngừng chỉ sáng khi giọng nói tiếp: ' + times[1]);
  const plain = Sub.karaTimes(['Hold.', 'Then', 'advance', 'now'], q, null);
  assert.ok(plain[1][0] < 1.5, 'không có giọng: chia đều như cũ');
  const tl0 = { era: 'ancient', scenes: [{ t0: 10, t1: 14, env: { t0: 10, fps: 20, v }, captions: [q] }] };
  const line = Sub.ass(tl0, {}).split('\n').find(l => l.startsWith('Dialogue:'));
  const ks = [...line.matchAll(/\\k(\d+)\}(\S+)/g)].map(m => [m[2], Number(m[1])]);
  assert.equal(ks[0][0], 'Hold.'); assert.ok(ks[0][1] >= 195, 'chữ đầu giữ màu tới khi giọng nói tiếp: ' + ks[0][1]);
});
