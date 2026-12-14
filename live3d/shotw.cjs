const { chromium } = require('/tmp/nm46/node_modules/playwright-core');
(async()=>{const b=await chromium.launch({executablePath:'/usr/bin/google-chrome',args:['--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist','--no-sandbox']});const p=await b.newPage({viewport:{width:1600,height:900}});
p.on('pageerror',e=>console.log('ERR',e.message.slice(0,300)));p.on('console',m=>{if(/^veh|tree|palm/.test(m.text()))console.log(m.text().slice(0,400))});
await p.goto(`http://localhost:8765/world.html?n=${encodeURIComponent(process.argv[2])}&c=${process.argv[4]||6}`);await p.waitForFunction('window.__done',null,{timeout:240000});await p.screenshot({path:process.argv[3]});await b.close()})();
