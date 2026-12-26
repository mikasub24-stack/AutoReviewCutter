'use strict';
const test = require('node:test'), assert = require('node:assert/strict'), fs = require('node:fs'), path = require('node:path'), os = require('node:os');
const { execFileSync } = require('node:child_process');
const B = require('../src/toon-black.cjs');
const ffmpegOk = (() => { try { execFileSync('ffmpeg', ['-version'], { stdio: 'ignore' }); return true; } catch { return false; } })();

test('soát khung đen: đọc các đoạn đen từ blackdetect', () => {
  const r = B.parseBlack('[blackdetect @ 0x1] black_start:1.5 black_end:3 black_duration:1.5\n[blackdetect @ 0x1] black_start:10 black_end:10.6 black_duration:0.6');
  assert.equal(r.total, 2.1); assert.equal(r.runs.length, 2);
  assert.equal(B.parseBlack('').total, 0);
});

test('soát khung đen: khung đen còn mỗi thẻ chữ thì bắt được, cảnh tối có hình thì không báo nhầm', { skip: !ffmpegOk }, async () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'blk-'));
  const black = path.join(dir, 'black.mp4'), night = path.join(dir, 'night.mp4');
  execFileSync('ffmpeg', ['-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=black:s=640x360:d=2', '-vf', 'drawbox=x=20:y=20:w=200:h=30:color=white:t=fill,drawbox=x=380:y=110:w=150:h=50:color=white:t=fill', '-pix_fmt', 'yuv420p', black]);
  execFileSync('ffmpeg', ['-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=0x161c34:s=640x360:d=2', '-vf', 'drawbox=x=200:y=150:w=120:h=160:color=0x4a5a30:t=fill', '-pix_fmt', 'yuv420p', night]);
  assert.ok((await B.blackSeconds('ffmpeg', black)).total > 1.5);
  assert.equal((await B.blackSeconds('ffmpeg', night)).total, 0);
});

test('nối dây: bộ vẽ 2D dọn cảnh cũ khỏi card, báo mất ngữ cảnh, xóa nền mỗi khung; dựng xong thì soát và vẽ lại cảnh đen', () => {
  const src = f => fs.readFileSync(path.join(__dirname, '../src', f), 'utf8');
  const t3 = src('toon3d/toon3d.js'), page = src('toon-render.js'), svc = src('life-service.cjs'), frames = src('maphist-frames.cjs');
  assert.match(t3, /if \(S && S\.scene\) freeScene\(S\.scene\);/); assert.match(t3, /o\.geometry\.dispose\(\)/); assert.match(t3, /shadow\.map\.dispose\(\)/);
  assert.match(page, /TOON_GL_LOST/); assert.match(page, /octx\.fillRect\(0, 0, tl\.W, tl\.H\)/);
  assert.match(frames, /TOON_GL_LOST.*recoverable\(error\)/);
  assert.match(svc, /ToonBlack\.blackSeconds/); assert.match(svc, /resume\.drop\(i\)/); assert.match(svc, /blackRetry/);
});
