const { chromium } = require('/tmp/nm46/node_modules/playwright-core');
(async () => {
  const b = await chromium.launch({ executablePath: '/usr/bin/google-chrome', args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--no-sandbox'] });
  const p = await b.newPage({ viewport: { width: 1280, height: 720 } });
  p.on('console', m => console.log('console', m.text().slice(0, 200))); p.on('pageerror', e => console.log('ERR', e.message.slice(0, 300)));
  const t = process.argv[2] || '2';
  await p.goto(`http://localhost:8765/index.html?t=${t}&w=1280&h=720${process.argv[4]||''}`);
  await p.waitForFunction('window.__done', null, { timeout: 120000 });
  await p.screenshot({ path: process.argv[3] || '/tmp/live3d_a.png' });
  await b.close();
})();
