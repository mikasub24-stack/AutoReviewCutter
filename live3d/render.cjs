// Dựng video từ trang 3D: bước từng khung hình (không phụ thuộc đồng hồ), chụp canvas, đẩy thẳng vào ffmpeg.
// node render.cjs --url 'http://localhost:8765/index.html?tod=day' --seconds 4 --fps 30 --w 1280 --h 720 --out /tmp/out.mp4
const { chromium } = require(process.env.PW || '/tmp/nm46/node_modules/playwright-core');
const { spawn } = require('child_process');
const a = Object.fromEntries(process.argv.slice(2).reduce((r, v, i, s) => (v.startsWith('--') ? [...r, [v.slice(2), s[i + 1]]] : r), []));
const W = +a.w || 1280, H = +a.h || 720, FPS = +a.fps || 30, SEC = +a.seconds || 4, OUT = a.out || '/tmp/out.mp4';
const VOUT = OUT.replace(/\.mp4$/, '') + '.silent.mp4';
(async () => {
  const b = await chromium.launch({ executablePath: a.chrome || '/usr/bin/google-chrome', args: ['--use-angle=' + (a.gl || 'swiftshader'), '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--no-sandbox'] });
  const p = await b.newPage({ viewport: { width: W, height: H } });
  p.on('pageerror', e => console.log('ERR', e.message.slice(0, 200)));
  const url = a.url + (a.url.includes('?') ? '&' : '?') + `t=0&w=${W}&h=${H}`;
  await p.goto(url); await p.waitForFunction('window.__done', null, { timeout: 180000 });
  const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', String(FPS), '-c:v', 'mjpeg', '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p', VOUT], { stdio: ['pipe', 'inherit', 'inherit'] });
  const N = Math.round(SEC * FPS), t0 = Date.now();
  for (let i = 0; i < N; i++) {
    const d = await p.evaluate(dt => { window.__frame(dt); return window.__cap(); }, 1 / FPS);
    if (!ff.stdin.write(Buffer.from(d, 'base64'))) await new Promise(r => ff.stdin.once('drain', r));
    if (i % 30 === 0) console.log(`khung ${i}/${N}  ${((Date.now() - t0) / (i + 1)).toFixed(0)} ms/khung`);
  }
  ff.stdin.end(); await new Promise(r => ff.on('close', r));
  const ev = await p.evaluate(() => window.__ev || []); await b.close();
  const fs = require('fs'); fs.writeFileSync(OUT + '.cues.json', JSON.stringify(ev));
  const wav = require('./sfx2.cjs').synth(ev, SEC + 1, { rate: 32000 }); fs.writeFileSync(OUT + '.wav', wav);
  await new Promise(res => spawn('ffmpeg', ['-y', '-loglevel', 'error', '-i', VOUT, '-i', OUT + '.wav', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k', '-shortest', OUT]).on('close', res)); console.log('tiếng:', ev.length, 'tín hiệu');
  console.log(`xong ${N} khung trong ${((Date.now() - t0) / 1000).toFixed(1)} giây -> ${OUT}`);
})();
