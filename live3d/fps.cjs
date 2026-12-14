const { chromium } = require('/tmp/nm46/node_modules/playwright-core');
(async () => {
  const b = await chromium.launch({ executablePath: '/usr/bin/google-chrome', args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--no-sandbox'] });
  const p = await b.newPage({ viewport: { width: 1280, height: 720 } });
  await p.goto('http://localhost:8765/index.html?w=1280&h=720'); await p.waitForTimeout(9000);
  console.log(await p.evaluate('window.__fps')); await b.close();
})();
