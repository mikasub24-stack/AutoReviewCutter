const {chromium}=require('playwright-core');
const assert=require('node:assert/strict'), fs=require('fs/promises'), http=require('http'), path=require('path'), z=require('zlib');
(async()=>{
 const src=path.resolve(__dirname,'../src'), out=process.env.MAP_SAMPLE_DIR;
 if(out)await fs.mkdir(out,{recursive:true});
 const raw=JSON.parse(z.gunzipSync(await fs.readFile(path.join(src,'assets/maphist/world.json.gz'))));
 const server=http.createServer(async(req,res)=>{
   const file=req.url==='/'?'maphist-render.html':req.url.slice(1);
   if(!/^(maphist-[a-z-]+\.(js|html)|assets\/maphist\/fonts\/[\w.-]+\.(ttf|otf))$/.test(file)){res.writeHead(404);return res.end();}
   try{res.setHeader('Content-Type',file.endsWith('.js')?'application/javascript':file.endsWith('.html')?'text/html':'application/octet-stream');res.end(await fs.readFile(path.join(src,file)));}catch{res.writeHead(404);res.end();}
 });
 await new Promise(r=>server.listen(0,'127.0.0.1',r));
 const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH,args:['--no-sandbox'],headless:true});
 try{
 const page=await browser.newPage(), errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 await page.goto('http://127.0.0.1:'+server.address().port+'/');
 await page.waitForFunction('window.__mapRenderReady===true');
 const s=await page.evaluate(async({raw,want})=>{
   const f={title:'Illustration test only',country:'Portugal',lang:'en',theme:'docu',kind:'empire',storyMode:'empire',eras:[{year:1510,title:'The delegation',narration:'In this fictional example, a delegation crosses the coast to deliver a message. The merchants arrived at the harbor, where they prepared to travel inland. The king welcomes them to his court and receives a gift. The visitors promise to return in the spring.',realms:[{name:'Example realm',regions:['Portugal'],color:'#aa8e58',people:{group:'Court',body:'draped'}}],routes:[{ship:true,points:[[-13.4,35.22],[-10.1,37.01],[-9.2,38.72]]}],markers:[{name:'Example harbor',type:'city',at:[-9.2,38.72]}],scene:'voyage'}]};
   const geo=maphistGeo.build(raw), script=maphistPlan.normalizeScript(f,geo).script;
   const frames={}, results={};
   for(const aspect of ['16:9','9:16']){
    const tl=maphistPlan.compile(script,geo,{aspect,durations:[16]});await MapRender.init({raw,timeline:tl});
    const e=tl.eras[0], cut=e.cut;
    if(cut.kind!=='audience'||!e.proof.dock)throw new Error(JSON.stringify([cut,e.proof]));
    const tall=aspect==='9:16', key=tall?'portrait':'wide';
    const cv=new OffscreenCanvas(tall?540:960,tall?960:540), cc=cv.getContext('2d');
    const pull=async time=>{
      const bytes=await MapRender.frame(time,.88);
      cc.drawImage(await createImageBitmap(new Blob([bytes],{type:'image/jpeg'})),0,0,cv.width,cv.height);
      let str='';const b=new Uint8Array(await (await cv.convertToBlob({type:'image/jpeg',quality:.92})).arrayBuffer());
      for(let i=0;i<b.length;i+=8192)str+=String.fromCharCode(...b.subarray(i,i+8192));
      return btoa(str);
    };
    for(const [name,t] of [['map',e.proof.at+e.proof.dur*.79],['enter',cut.at+cut.dur*.28],['greet',cut.at+cut.dur*.71]])frames[key+'-'+name]=await pull(e.start+t);
    if(want&&!tall){
      const start=e.start+e.proof.at-.18,end=e.start+cut.at+cut.dur+.18,fps=12,N=Math.ceil((end-start)*fps);
      for(let i=0;i<N;i++)frames['frame-'+String(i).padStart(3,'0')]=await pull(start+i/fps);
      results.demoFrames=N;
    }
   }
   return {frames,results};
 },{raw,want:Boolean(out)});
 assert.notEqual(s.frames['wide-map'],s.frames['wide-enter']);
 assert.notEqual(s.frames['wide-enter'],s.frames['wide-greet']);
 assert.notEqual(s.frames['portrait-enter'],s.frames['portrait-greet']);
 assert.deepEqual(errors,[]);
 if(out)for(const [name,b] of Object.entries(s.frames))await fs.writeFile(path.join(out,name+'.jpg'),Buffer.from(b,'base64'));
 console.log('maphist-cast smoke: documented route, arrival zoom, and two court poses in both video aspects',s.results);
 }finally{await browser.close();server.close();}
})().catch(e=>{console.error(e);process.exit(1);});
