const pw = require('playwright-core');
const http=require('http'),fs=require('fs/promises'),path=require('path'),z=require('zlib'),assert=require('node:assert/strict');
const {fixture}=require('./maphist-story-modes.test.cjs');
(async()=>{
  const root=path.resolve(__dirname,'../src'), out=process.env.MAP_SAMPLE_DIR;
  const raw=JSON.parse(z.gunzipSync(await fs.readFile(path.join(root,'assets/maphist/world.json.gz'))));
  const server=http.createServer(async(req,res)=>{
    const name=req.url==='/'?'maphist-render.html':req.url.slice(1);
    if(!/^(maphist-[a-z-]+\.(js|html)|assets\/maphist\/fonts\/[\w.-]+\.(ttf|otf))$/.test(name)){res.writeHead(404);return res.end();}
    try{res.setHeader('Content-Type',name.endsWith('.js')?'application/javascript':name.endsWith('.html')?'text/html':'application/octet-stream');
      res.end(await fs.readFile(path.join(root,name)));}catch{res.writeHead(404);res.end();}
  });
  await new Promise(r=>server.listen(0,'127.0.0.1',r));
  const browser=await pw.chromium.launch({executablePath:process.env.CHROMIUM_PATH,headless:true,args:['--no-sandbox']});
  try{
    const page=await browser.newPage({viewport:{width:1920,height:1080}}),errors=[];
    page.on('pageerror',error=>errors.push(error.message));
    await page.goto('http://127.0.0.1:'+server.address().port+'/');
    await page.waitForFunction('window.__mapRenderReady===true');
    if(out)await fs.mkdir(out,{recursive:true});
    const signatures=[];
    for(const [i,mode] of ['turning','journey','compare'].entries()){
      const item=await page.evaluate(async({raw,f,mode,exportFrames})=>{
        const geo=maphistGeo.build(raw);
        const n=maphistPlan.normalizeScript({...f,storyMode:mode},geo);
        const tl=maphistPlan.compile(n.script,geo,{durations:[24,24]});
        await MapRender.init({raw,timeline:tl});
        const e=tl.eras[1], proof=e.proof, frame=await MapRender.frame(e.start+proof.at+proof.dur*.5,.90);
        const thumb=new OffscreenCanvas(80,45).getContext('2d');
        thumb.drawImage(await createImageBitmap(new Blob([frame],{type:'image/jpeg'})),0,0,80,45);
        const frames=[];
        const small=new OffscreenCanvas(960,540), g=small.getContext('2d');
        const encode=bytes=>{let t=''; for(let j=0;j<bytes.length;j+=8192)t+=String.fromCharCode(...bytes.subarray(j,j+8192)); return btoa(t);};
        if(exportFrames){
          for(let j=0;j<32;j++){
            const b=await MapRender.frame(e.start+proof.at-.25+j*(proof.dur+.5)/32,.78);
            g.drawImage(await createImageBitmap(new Blob([b],{type:'image/jpeg'})),0,0,960,540);
            frames.push(encode(new Uint8Array(await (await small.convertToBlob({type:'image/jpeg',quality:.86})).arrayBuffer())));
          }
        }
        return {kind:proof.action,frame:encode(frame),frames,signature:Array.from(thumb.getImageData(0,0,80,45).data)};
      },{raw,f:fixture,mode,exportFrames:Boolean(out)});
      assert.equal(item.kind,['place','route','compare'][i]);
      signatures.push(item.signature);
      if(out){
        await fs.writeFile(path.join(out,mode+'.jpg'),Buffer.from(item.frame,'base64'));
        for(const [j,b] of item.frames.entries())await fs.writeFile(path.join(out,`frame-${String(i*32+j).padStart(3,'0')}.jpg`),Buffer.from(b,'base64'));
      }
    }
    for(let i=1;i<3;i++) assert.ok(signatures[i].some((v,j)=>Math.abs(v-signatures[i-1][j])>40));
    const labels=await page.evaluate(async({raw,f})=>{
      const g=maphistGeo.build(raw);
      const v=structuredClone(f); v.storyMode='conflict';v.kind='war';
      v.eras[0].realms.push({name:'Shore B',regions:['Morocco'],color:'#3779ce'});
      v.eras[1].realms.push({name:'Shore B',regions:['Morocco'],color:'#3779ce'});
      const tl=maphistPlan.compile(maphistPlan.normalizeScript(v,g).script,g,{durations:[24,24],aspect:'9:16'});
      await MapRender.init({raw,timeline:tl});
      const seen=[], original=CanvasRenderingContext2D.prototype.fillText;
      CanvasRenderingContext2D.prototype.fillText=function(label,...args){seen.push(label);return original.call(this,label,...args)};
      try{const e=tl.eras[1];await MapRender.frame(e.start+e.historyAt+.8);}finally{CanvasRenderingContext2D.prototype.fillText=original;}
      return seen;
    },{raw,f:fixture});
    assert.ok(labels.includes('Opposing sides · illustration'));
    assert.ok(labels.includes('Amber federation')&&labels.includes('Shore B'));
    assert.deepEqual(errors,[]);
    console.log('maphist-story-modes-smoke: three modes rendered and tested');
  }finally{await browser.close();server.close();}
})().catch(e=>{console.error(e);process.exit(1);});
