const {chromium}=require('playwright-core'),a=require('node:assert/strict'),fs=require('node:fs/promises'),path=require('node:path'),z=require('node:zlib'),http=require('node:http');
(async()=>{
 const src=path.join(__dirname,'../src'), world=z.gunzipSync(await fs.readFile(path.join(src,'assets/maphist/world.json.gz')));
 const server=http.createServer(async(req,res)=>{
  if(req.url==='/world'){res.setHeader('Content-Type','application/json');return res.end(world);}
  const file=req.url==='/'?'maphist-render.html':req.url.slice(1);
  if(!/^(maphist-[a-z-]+\.(?:js|html)|assets\/maphist\/fonts\/[\w.-]+\.(?:ttf|otf))$/.test(file)){res.writeHead(404);return res.end();}
  try{res.setHeader('Content-Type',file.endsWith('.js')?'application/javascript':file.endsWith('.html')?'text/html':'application/octet-stream');res.end(await fs.readFile(path.join(src,file)));}catch{res.writeHead(404);res.end();}
 });
 await new Promise(r=>server.listen(0,'127.0.0.1',r));const browser=await chromium.launch({headless:true,executablePath:process.env.CHROMIUM_PATH,args:['--no-sandbox']});
 try{
 const page=await browser.newPage(),errors=[];page.on('pageerror',e=>errors.push(e.message));await page.goto('http://127.0.0.1:'+server.address().port+'/');
 const v=await page.evaluate(async()=>{
   const raw=await fetch('/world').then(r=>r.json()),geo=window.maphistGeo.build(raw);
   const script={title:'Example geographic atlas',country:'Portugal',storyMode:'city',theme:'docu',lang:'en',eras:Array.from({length:56},(_,i)=>({year:1800+i,title:'Chapter '+(i+1),narration:'The documented example district changes across these years. The harbor is noted on the map.',realms:[{regions:['Portugal'],name:'Example',color:i%2?'#d0a687':'#b6846f'}],markers:[{at:[-9.17,38.7],name:'Example Harbor',site:'port'}]}))};
   const n=window.maphistPlan.normalizeScript(script,geo).script;
   if(n.eras.length!==56)throw Error('Expected a 56-stage timeline');
   const tl=window.maphistPlan.compile(n,geo,{fps:30,durations:n.eras.map(()=>18)});
   await window.MapRender.init({raw,timeline:tl});
   const proto=window.HTMLCanvasElement.prototype,nativeBlob=proto.toBlob;
   const nativeURL=proto.toDataURL;
   let blobs=0, urls=0;
   const drawTime=tl.eras[33].start+4;
   const first=await window.MapRender.frame(drawTime,.89);
   // Both asynchronous encoders can fail. Force null for the source and
   // staging canvas; the preserved Full HD image must reach the same output.
   proto.toBlob=function(cb,...rest){blobs++;queueMicrotask(()=>cb(null));};
   proto.toDataURL=function(...args){urls++;return nativeURL.apply(this,args);};
   const after=await window.MapRender.frame(drawTime,.89);
   const decode=async b=>createImageBitmap(new Blob([b],{type:'image/jpeg'}));
   const imgs=await Promise.all([first,after].map(decode)), dims=imgs.map(im=>[im.width,im.height]);
   const thumb=new OffscreenCanvas(96,54),c=thumb.getContext('2d');
   const pixels=im=>{c.drawImage(im,0,0,96,54);return c.getImageData(0,0,96,54).data;};
   const A=pixels(imgs[0]),B=pixels(imgs[1]);
   const diff=A.reduce((k,x,i)=>k+Math.abs(x-B[i]),0)/A.length;
   proto.toBlob=nativeBlob;proto.toDataURL=nativeURL;
   await window.MapRender.init({raw,timeline:tl,software:true});
   const frame=Math.ceil(tl.eras[55].start*30);
   const replay=await window.MapRender.run({fps:30,from:frame,chunk:1,workers:Math.ceil((tl.total*30)-frame),worker:frame%Math.ceil((tl.total*30)-frame)});
   return {blobs,urls,diff,dims,replay:replay.frames,size:after.length};
 });
 a.equal(v.blobs,2);a.equal(v.urls,1);a.deepEqual(v.dims,[[1920,1080],[1920,1080]]);a.ok(v.diff<1.4,JSON.stringify(v));a.ok(v.size>20000);a.ok(v.replay>0);a.deepEqual(errors,[]);
 console.log('56-stage map: forced JPEG failures, fallback same visual at 1920×1080, late frame via compatible canvas',v);
 }finally{await browser.close();server.close();}
})().catch(e=>{console.error(e);process.exit(1)});
