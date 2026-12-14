const { chromium } = require('/tmp/nm46/node_modules/playwright-core');
(async () => {
  const b = await chromium.launch({ executablePath: '/usr/bin/google-chrome', args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--no-sandbox'] });
  const p = await b.newPage({ viewport: { width: 1280, height: 720 } });
  p.on('console', m => { const t = m.text(); if (!/GPU stall|Clock|deprecated|Driver Message/.test(t)) console.log('console', t.slice(0, 220)); }); p.on('pageerror', e => console.log('ERR', (e.stack||e.message).slice(0, 1800)));
  await p.goto(`http://localhost:8766/story.html?w=1280&h=720&tl=${process.argv[4] || './timeline.json'}&scene=${process.argv[2]}&at=${process.argv[3]}${process.argv[6]||""}`);
  await p.waitForFunction('window.__done', null, { timeout: 180000 }); await p.screenshot({ path: process.argv[5] || '/tmp/story.png' }); await b.close();
})();
