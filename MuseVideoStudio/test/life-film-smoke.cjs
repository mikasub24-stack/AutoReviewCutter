const {chromium}=require('playwright-core'),a=require('node:assert/strict'),fs=require('fs/promises'),http=require('http'),path=require('path');
const filmShotPlan=[{p:0,type:'wide',focus:'me'},{p:52,type:'close',focus:'anna'}];
const seq=(arr,t0)=>arr.map(([f,pose,at,face,look])=>({f,pose,at,face,look}));
const timeline={W:1920,H:1080,total:14,fps:12,visualSeed:23451,title:'Tea with an old friend',style:'clear',eras:[],scenes:[
 {film:true,shotPlan:filmShotPlan,t0:0,t1:7,place:'park',tod:'evening',mood:'warm',coverage:0,noFadeOut:true,cam:{mode:'hold',focus:'me'},
  captions:[],
  actors:[
   {role:'elder_man',id:'me',keys:seq([[0,'stand','stand2','neutral','right'],[.08,'walk','stand3','smile','anna'],[.56,'stand','stand3','smile','anna'],[.65,'wave','stand3','grin','anna']])},
   {role:'elder_woman',id:'anna',keys:seq([[0,'stand','stand4','think','left'],[.58,'stand','stand4','smile','me']])}]},
 {film:true,shotPlan:[{p:0,type:'two',focus:'anna'},{p:52,type:'insert',focus:'anna'}],t0:7,t1:14,place:'cafe',tod:'morning',mood:'warm',coverage:3,cam:{mode:'close',focus:'anna'},
  captions:[{t0:7,t1:10,text:'At the cafe, Anna took a sip of coffee.'},{t0:10,t1:14,text:'“I am glad you came,” she said.',says:'anna'}],
  actors:[
   {role:'elder_man',id:'me',keys:seq([[0,'sit','seat2','smile','anna'],[.52,'sit','seat2','think','anna']])},
   {role:'elder_woman',id:'anna',keys:seq([[0,'sit_cup','seat3','smile','me'],[.10,'sit_sip','seat3','smile','me'],[.52,'sit_table','seat3','smile','me']])}]}]};
(async()=>{
const root=path.join(__dirname,'../src'),out=process.env.LIFE_SAMPLE_DIR;
const server=http.createServer(async(req,res)=>{
 const rel=req.url==='/'?'life-render.html':req.url.slice(1);
 if(!/^(life-[a-z-]+\.(js|html)|assets\/maphist\/fonts\/[\w.-]+\.ttf)$/.test(rel)){res.writeHead(404);return res.end();}
 try{res.setHeader('Content-Type',rel.endsWith('.js')?'application/javascript':rel.endsWith('.html')?'text/html':'font/ttf');res.end(await fs.readFile(path.join(root,rel)));}catch{res.writeHead(404);res.end();}
});
await new Promise(r=>server.listen(0,'127.0.0.1',r));
const b=await chromium.launch({executablePath:process.env.CHROMIUM_PATH,headless:true,args:['--no-sandbox']});
try{
const p=await b.newPage(),errors=[];p.on('pageerror',e=>errors.push(e.message));await p.goto('http://127.0.0.1:'+server.address().port+'/');
const result=await p.evaluate(async({timeline,want})=>{
 await LifeRender.init({timeline});
 const c=document.getElementById('c'), original=c.toBlob.bind(c);
 let injected=0; c.toBlob=(cb,...args)=>{if(!injected++)queueMicrotask(()=>cb(null));else original(cb,...args);};
 const canvas=new OffscreenCanvas(960,540),cx=canvas.getContext('2d');
 const pull=async(t)=>{
  const src=await LifeRender.frame(t,.90);cx.drawImage(await createImageBitmap(new Blob([src],{type:'image/jpeg'})),0,0,960,540);
  const bytes=new Uint8Array(await (await canvas.convertToBlob({type:'image/jpeg',quality:.92})).arrayBuffer());
  let str='';for(let i=0;i<bytes.length;i+=8192)str+=String.fromCharCode(...bytes.subarray(i,i+8192));return btoa(str);
 };
 const frames={}, x=await pull(1.24);frames.walk=x;frames.wave=await pull(5.6);frames.sip=await pull(8.68);frames.face=await pull(12.7);
 const re=await pull(1.24); frames.cutBefore=await pull(3.60); frames.cutAfter=await pull(3.68);
 const indexes=Array.from({length:16},(_,i)=>LifeRender.framesOf(2077,i,16,24,137)).flat().sort((a,b)=>a-b);
 if(want)for(let i=0;i<168;i++)frames['frame-'+String(i).padStart(3,'0')]=await pull(i/12);
 return {frames, deterministic:re===x,indexes};
},{timeline,want:!!out});
a.deepEqual(errors,[]);a.ok(result.deterministic);a.deepEqual(result.indexes,Array.from({length:2077-137},(_,i)=>137+i));
a.notEqual(result.frames.cutBefore,result.frames.cutAfter);
a.notEqual(result.frames.walk,result.frames.wave);a.notEqual(result.frames.sip,result.frames.face);
if(out){await fs.mkdir(out,{recursive:true});for(const [n,data] of Object.entries(result.frames))await fs.writeFile(path.join(out,n+'.jpg'),Buffer.from(data,'base64'));}
console.log('life film: hard cuts, real canvas, recover a failed JPEG, 16-way frame coverage');
}finally{await b.close();server.close();}
})().catch(e=>{console.error(e);process.exit(1)});
