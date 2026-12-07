// Draw actual map frames, not a merchandising mock: observable origin and arrival captions.
const assert=require('node:assert/strict'),path=require('node:path'),http=require('node:http'),fs=require('node:fs/promises'),z=require('node:zlib'),{chromium}=require('playwright-core');
(async()=>{
  const dir=path.join(__dirname,'../src'),raw=JSON.parse(z.gunzipSync(await fs.readFile(path.join(dir,'assets/maphist/world.json.gz'))));
  const server=http.createServer(async(req,res)=>{
    const name=req.url==='/'?'maphist-render.html':req.url.slice(1);
    if(!/^(maphist-[a-z-]+\.(?:js|html)|assets\/maphist\/fonts\/[\w.-]+\.(?:ttf|otf))$/.test(name)){res.writeHead(404);return res.end();}
    try{res.setHeader('Content-Type',name.endsWith('.js')?'application/javascript':name.endsWith('.html')?'text/html':'application/octet-stream');res.end(await fs.readFile(path.join(dir,name)));}catch{res.writeHead(404);res.end();}
  });
  await new Promise(r=>server.listen(0,'127.0.0.1',r));
  let b;
  try{
    b=await chromium.launch({executablePath:process.env.CHROMIUM_PATH,headless:true,args:['--no-sandbox']});
    const page=await b.newPage(),errors=[];page.on('pageerror',e=>errors.push(e.message));
    await page.goto('http://127.0.0.1:'+server.address().port+'/');
    await page.waitForFunction('window.__mapRenderReady===true');
    const seen=await page.evaluate(async raw=>{
      const g=maphistGeo.build(raw), result={};
      for(const aspect of ['16:9','9:16']){
        const script={title:'An illustrative cotton journey',country:'Portugal',theme:'docu',lang:'en',storyMode:'trade',eras:[{year:1800,title:'A shoreline',narration:'Cotton travelled from A Shore to B Port. The market grew.',realms:[{name:'A shore',regions:['Portugal']}],routes:[{points:[[-9.5,38.1],[-9.2,38.7]],transport:'sea',goods:'Cotton',from:'A Shore',to:'B Port',cue:'Cotton travelled',effect:'Dockside workshops grew',source:'Fixture archive'}]}]};
        const tl=maphistPlan.compile(maphistPlan.normalizeScript(script,g).script,g,{durations:[24],aspect});
        await MapRender.init({raw,timeline:tl});
        const e=tl.eras[0], leg=e.tradeFlow[0],orig=CanvasRenderingContext2D.prototype.fillText;
        const labels=[];let row=[];
        CanvasRenderingContext2D.prototype.fillText=function(s,...args){row.push(s);return orig.call(this,s,...args);};
        try{
          for(const t of [leg.at+.25,leg.end+.25]){
            row=[];const jpeg=await MapRender.frame(e.start+t);
            labels.push({labels:row,bytes:jpeg.length});
          }
        }finally{CanvasRenderingContext2D.prototype.fillText=orig;}
        result[aspect]=labels;
      }
      return result;
    },raw);
    for(const [start,end] of Object.values(seen)){
      assert.ok(start.bytes>10000&&end.bytes>10000);
      assert.ok(start.labels.includes('COMMODITY JOURNEY')&&start.labels.includes('Cotton'));
      assert.ok(start.labels.includes('A Shore')&&start.labels.includes('B Port'));
      assert.ok(!start.labels.includes('Dockside workshops grew'));
      assert.ok(end.labels.includes('Dockside workshops grew')&&end.labels.includes('Listed source: Fixture archive'));
    }
    assert.deepEqual(errors,[]);console.log('trade flow renders source, movement dossier and sourced effect in both aspects');
  }finally{if(b)await b.close();server.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
