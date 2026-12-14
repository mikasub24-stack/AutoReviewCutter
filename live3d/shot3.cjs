const { chromium } = require('/tmp/nm46/node_modules/playwright-core');
(async () => {
  const b = await chromium.launch({ executablePath: '/usr/bin/google-chrome', args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--no-sandbox'] });
  const p = await b.newPage({ viewport: { width: 1280, height: 720 } });
  p.on('console', m => { const t = m.text(); if (!/GPU stall|Clock|deprecated|Driver Message/.test(t)) console.log('console', t.slice(0, 300)); }); p.on('pageerror', e => console.log('ERR', e.message.slice(0, 500)));
  await p.goto(`http://localhost:8766/draw.html?w=1280&h=720&s=${process.argv[2]}${process.argv[5] || ""}`);
  await p.waitForFunction('window.__drawReady', null, { timeout: 240000 });
  const d = await p.evaluate(t => window.__drawStill(t), +process.argv[3] || 0);
  require('fs').writeFileSync(process.argv[4], Buffer.from(d, 'base64')); await b.close();
})();
