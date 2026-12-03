const {chromium}=require('playwright-core');
const assert=require('node:assert/strict'),fs=require('node:fs/promises'),http=require('node:http'),path=require('node:path');
(async()=>{
 const root=path.resolve(__dirname,'../src');
 const types={'.js':'application/javascript','.css':'text/css','.html':'text/html','.svg':'image/svg+xml','.png':'image/png','.jpg':'image/jpeg','.woff2':'font/woff2','.ttf':'font/ttf'};
 const server=http.createServer(async(req,res)=>{
  const rel=decodeURIComponent(req.url.split('?')[0]).replace(/^\/+/, '')||'index.html',file=path.resolve(root,rel);
  if(!file.startsWith(root+path.sep)){res.writeHead(403);return res.end();}
  try{const data=await fs.readFile(file);res.setHeader('Content-Type',types[path.extname(file)]||'application/octet-stream');res.end(data);}catch{res.writeHead(404);res.end();}
 });
 await new Promise(r=>server.listen(0,'127.0.0.1',r));
 const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH,headless:true,args:['--no-sandbox']});
 try{
  const p=await browser.newPage(),errors=[];p.on('pageerror',e=>errors.push(String(e)));
  await p.addInitScript(()=>{
   const state={version:'test',settings:{language:'vi',accountCount:1,output:'C:\\Muse'},jobs:[],accounts:[],life:{},maphist:{},story:{},restore:{},pair:{},wild:{},crewProgram:{phase:'idle'}};
   const calls=[];let listener=()=>{};
   window.calls=calls;
   window.emitProgram=crewProgram=>{state.crewProgram=crewProgram;listener(structuredClone(state));};
   window.studio={onUpdate:fn=>listener=fn,invoke:async(method,data)=>{
    calls.push({method,data});
    if(method==='state')return structuredClone(state);
    if(method==='crewProgramStart'){state.crewProgram={phase:'queue',progress:.06};return structuredClone(state);}
    if(method==='crewProgramOpen')return true;
    return null;
   }};
  });
  await p.goto('http://127.0.0.1:'+server.address().port);
  await p.locator('#navBroadcast').click();assert.equal(await p.locator('#broadcastPanel').isVisible(),true);
  assert.equal(await p.locator('#queueWorkspace').isVisible(),false);
  assert.equal(await p.locator('#broadcastPanel canvas').count(),0);
  await p.locator('#broadcastTitle').fill('Giải biểu diễn');
  await p.locator('#broadcastTeamA').fill('Xanh Lá');
  await p.locator('#broadcastScoreA').fill('10,5');
  assert.equal(await p.locator('#broadcastStart').isDisabled(),true);
  await p.locator('#broadcastScoreA').fill('9,5');await p.locator('#broadcastScoreB').fill('8.25');
  assert.equal(await p.locator('#broadcastPreviewScoreA').textContent(),'9,5');
  assert.equal(await p.locator('#broadcastPanel button:visible').count(),1);
  await p.locator('#broadcastStart').click();
  const calls=await p.evaluate(()=>window.calls.filter(x=>['crewProgramStart','crewProgramOpen','add','start'].includes(x.method)));
  assert.deepEqual(calls,[{method:'crewProgramStart',data:{title:'Giải biểu diễn',teamA:'Xanh Lá',teamB:'',scoreA:'9,5',scoreB:'8.25',note:'',durationMinutes:20,acceptClipBudget:true}}]);
  assert.equal(await p.locator('#broadcastStart').isDisabled(),true);
  await p.evaluate(()=>window.emitProgram({phase:'clips',progress:.4,message:'Đã nhận 2/4 clip'}));
  assert.match(await p.locator('#broadcastStatus').textContent(),/2\/4/);
  await p.evaluate(()=>window.emitProgram({phase:'montage',progress:.93}));
  assert.match(await p.locator('#broadcastStatus').textContent(),/ghép/);
  await p.evaluate(()=>window.emitProgram({phase:'done',progress:1,outputFile:'C:\\Muse\\KetQua.mp4'}));
  assert.equal(await p.locator('#broadcastOutput').textContent(),'C:\\Muse\\KetQua.mp4');
  await p.locator('#broadcastOpen').click();
  assert.equal(await p.evaluate(()=>window.calls.at(-1).method),'crewProgramOpen');
  assert.deepEqual(errors,[]);
  console.log('crew program browser smoke: one creation action, score checks, queue and montage progress, final output');
 }finally{await browser.close();server.close();}
})().catch(e=>{console.error(e);process.exit(1);});
