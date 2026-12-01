// Launch the packaged macOS app (CI, Apple Silicon runner) and check that it really starts: bundled ffmpeg/ffprobe run,
// the main window loads through the DevTools endpoint, the menu/PATH code did not crash, and `say` voices are listed.
const { spawn, spawnSync } = require('node:child_process');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const http = require('node:http');

const dist = path.join(__dirname, '..', 'dist');
const app = process.argv[2] || path.join(dist, 'mac-arm64', 'Muse Video Studio.app');
const resources = path.join(app, 'Contents', 'Resources');
const fail = message => { console.error('FAIL: ' + message); process.exit(1); };

for (const tool of ['ffmpeg', 'ffprobe']) {
  const file = path.join(resources, 'ffmpeg', tool);
  if (!fs.existsSync(file)) fail(`missing bundled ${tool}: ${file}`);
  const r = spawnSync(file, ['-version'], { encoding: 'utf8', timeout: 30000 });
  if (r.status !== 0) fail(`bundled ${tool} does not run (status ${r.status}, signal ${r.signal}): ${r.stderr || r.error}`);
  console.log(`bundled ${tool}: ${String(r.stdout).split('\n')[0]}`);
}
const sign = spawnSync('codesign', ['--verify', '--deep', '--strict', app], { encoding: 'utf8' });
if (sign.status !== 0) fail('codesign verify: ' + sign.stderr);
const say = spawnSync('say', ['-v', '?'], { encoding: 'utf8', timeout: 30000 });
console.log(`say voices: ${say.status === 0 ? String(say.stdout).split('\n').filter(Boolean).length : 'say failed (' + say.status + ')'}`);

// Real `say` voice through the app's own voice service, converted with the bundled ffmpeg (informational: audio is not played).
(async () => {
  try {
    const { createVoiceService } = require('../src/story-voice.cjs');
    const dataDir = fs.mkdtempSync(path.join(os.tmpdir(), 'muse-say-'));
    const svc = createVoiceService({ dataDir, platform: 'darwin', getFfmpeg: () => path.join(resources, 'ffmpeg', 'ffmpeg') });
    const voices = await svc.listWindowsVoices();
    const out = await svc.synth({ engine: 'windows', voice: '', items: [{ id: '1', text: 'Hello. This is a test of the system voice.' }], dir: path.join(dataDir, 'out') });
    console.log(`SAY-SMOKE: ok, ${voices.length} voices, ${out[0].seconds.toFixed(2)}s of speech`);
  } catch (error) { console.log('SAY-SMOKE: FAILED (informational): ' + error.message); }
})().then(() => launch());

function launch() {
const userData = fs.mkdtempSync(path.join(os.tmpdir(), 'muse-mac-smoke-'));
const port = 9333 + Math.floor(Math.random() * 300);
const child = spawn(path.join(app, 'Contents', 'MacOS', 'Muse Video Studio'), [`--remote-debugging-port=${port}`, `--user-data-dir=${userData}`], { stdio: ['ignore', 'pipe', 'pipe'] });
let log = '';
child.stdout.on('data', d => { log += d; }); child.stderr.on('data', d => { log += d; });
let exited = null; child.on('exit', (code, signal) => { exited = `code ${code} signal ${signal}`; });
const getJson = () => new Promise(resolve => {
  const req = http.get({ host: '127.0.0.1', port, path: '/json', timeout: 2000 }, res => { let body = ''; res.on('data', d => { body += d; }); res.on('end', () => { try { resolve(JSON.parse(body)); } catch { resolve(null); } }); });
  req.on('error', () => resolve(null)); req.on('timeout', () => { req.destroy(); resolve(null); });
});
(async () => {
  const deadline = Date.now() + 90000;
  let page = null;
  while (Date.now() < deadline && !exited) {
    const list = await getJson();
    page = (list || []).find(p => p.type === 'page' && /index\.html/.test(p.url || ''));
    if (page) break;
    await new Promise(r => setTimeout(r, 1000));
  }
  child.kill('SIGTERM');
  if (exited && !page) fail(`app exited early (${exited}). Log:\n${log.slice(-3000)}`);
  if (!page) fail('main window did not load within 90s. Log:\n' + log.slice(-3000));
  if (/Uncaught|TypeError|ReferenceError/.test(log)) console.log('WARNING: errors in app log:\n' + log.slice(-2000));
  console.log(`PASS: packaged app started and loaded "${page.title}" (${page.url.slice(-40)})`);
  process.exit(0);
})();
}
