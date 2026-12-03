const {chromium}=require('playwright-core');
const assert=require('node:assert/strict'), fs=require('fs/promises'), http=require('http'),path=require('path'),z=require('zlib');
const north=[-8.25,42.7],west=[-9.13,38.73],south=[-6.35,36.53],east=[-3.7,40.5];
const route=(points,extra={})=>({points,ship:false,...extra});
const fmt=[
 ['migration','DI CƯ','route'],['trade','THƯƠNG MẠI','route'],['conflict','CHIẾN TRANH','control'],['borders','BIÊN GIỚI','compare'],['city','THÀNH PHỐ','place']
];
const base={title:'The Shores of Alder Bay',country:'Portugal',lang:'en',theme:'docu',eras:[
 {year:1810,title:'The western community',narration:'A community is growing near the sea. Its small port links the towns nearby, but connections with the north are difficult.',scene:'none',
   realms:[{name:'Alder',regions:['Portugal'],color:'#568cad'},{name:'Linden',regions:['Spain'],color:'#a5646d'}],
   markers:[{type:'capital',name:'Old Quay',at:west,site:'port'}]},
 {year:1850,title:'A new connection',narration:'The travellers head inland along a new route. At Harbour of Lume they unload cargo. Two towns establish a connection when the railway opens. Over time the new arrivals build a settlement of their own.',scene:'none',
   realms:[{name:'Alder',regions:['Portugal','Spain'],color:'#568cad'}],
   markers:[{type:'capital',name:'Harbour of Lume',at:west,site:'port'},{type:'city',name:'Northern station',at:[-9.01,38.78],site:'rail'},{type:'city',name:'Stone bridge',at:[-9.23,38.7],site:'bridge'}],
   routes:[route([west,[-8.35,40.9],north],{cart:true,settled:true,label:'Cloth'}),route([west,[-8.2,39.45],east],{label:'Salt'}),route([west,[-7.8,37],south],{ship:true,label:'Grain'})]}
]};
(async()=>{
 const src=path.resolve(__dirname,'../src'), out=process.env.MAP_SAMPLE_DIR;
 const raw=JSON.parse(z.gunzipSync(await fs.readFile(path.join(src,'assets/maphist/world.json.gz'))));
 const server=http.createServer(async(req,res)=>{
   const name=req.url==='/'?'maphist-render.html':req.url.slice(1);
   if(!/^(maphist-[a-z]+\.(js|html)|assets\/maphist\/fonts\/[\w.-]+\.(ttf|otf))$/.test(name)){res.writeHead(404);return res.end();}
   try{res.setHeader('Content-Type',name.endsWith('.js')?'application/javascript':name.endsWith('.html')?'text/html':'application/octet-stream');
     res.end(await fs.readFile(path.join(src,name)));}catch{res.writeHead(404);res.end();}
 });
 await new Promise(r=>server.listen(0,'127.0.0.1',r));
 const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH,headless:true,args:['--no-sandbox']});
 try{
  if(out)await fs.mkdir(out,{recursive:true});
  const page=await browser.newPage(),errors=[];page.on('pageerror',e=>errors.push(e.message));
  await page.goto('http://127.0.0.1:'+server.address().port+'/');await page.waitForFunction('window.__mapRenderReady===true');
  let offset=0;
  const seen=new Set();
  for(const [mode,label,action] of fmt){
    const r=await page.evaluate(async({raw,base,mode,label,exportVideo})=>{
      const g=maphistGeo.build(raw),f=structuredClone(base);f.storyMode=mode;
      if(mode==='conflict'){
        f.eras[0].historyLook={body:'longrobe',cast:'delegates'};
        f.eras[1].historyLook={body:'civilian',cast:'family'};
        f.eras[1].historyCue='Two towns establish a connection';
        for(let i=0;i<2;i++)f.eras[i].realms[0].banner={pattern:i?'v':'cross',colors:i?['#e7c467','#4275af']:['#b43e45','#fce9ad'],from:f.eras[i].year,through:f.eras[i].year,source:'Synthetic test only'};
      }
      if(mode==='migration')f.eras[1].routes=f.eras[1].routes.slice(0,1);
      const {script}=maphistPlan.normalizeScript(f,g);
      const tl=maphistPlan.compile(script,g,{durations:[12,24]});const e=tl.eras[1],b=e.proof;
      if(!b)throw Error('no proof in '+mode);
      await MapRender.init({raw,timeline:tl});
      const canvas=new OffscreenCanvas(960,540), c=canvas.getContext('2d');
      const draw=async at=>{
        const b=await MapRender.frame(at,.82);
        c.drawImage(await createImageBitmap(new Blob([b],{type:'image/jpeg'})),0,0,960,540);
        c.fillStyle='rgba(12,23,35,.92)';c.beginPath();c.roundRect(21,16,376,48,10);c.fill();
        c.fillStyle='#f4d598';c.font='700 22px system-ui';c.fillText(label,36,47);
        const a=new Uint8Array(await (await canvas.convertToBlob({type:'image/jpeg',quality:.85})).arrayBuffer());
        let x='';for(let j=0;j<a.length;j+=8192)x+=String.fromCharCode(...a.subarray(j,j+8192));return btoa(x);
      };
      const cover=await draw(e.start+b.at+b.dur*.46);
      const events=[];
      if(exportVideo)for(let i=0;i<28;i++){
        const at=mode==='city'?e.start+1.05+i/28*5.7:e.start+b.at+.05+i/28*b.dur;
        events.push(await draw(at));
      }
      let before,after,history;
      if(mode==='conflict'){
        before=await draw(e.start+b.at-.5);after=await draw(e.start+b.at+.5);
        const past=maphistPlan.stateAt(tl,e.start+b.at-.02), now=maphistPlan.stateAt(tl,e.start+b.at+.02);
        history=[maphistPlan.counterAt(past).year,maphistPlan.counterAt(now).year,b.cue];
        if(exportVideo){
          for(let i=0;i<48;i++){
            const at=e.start+b.at-1.7+i/8;
            events[i]=await draw(at);
          }
        }
      }
      await MapRender.frame(.91,.8);
      return {proof:b.action,routes:e.routes,city:e.view,mode:tl.storyMode,intro:tl.introEnd,cover,events,before,after,history};
    },{raw,base,mode,label,exportVideo:Boolean(out)});
    assert.equal(r.mode,mode);assert.equal(r.proof,action);assert.ok(r.intro<2);
    if(mode==='migration')assert.equal(r.routes[0].cart,true);
    if(mode==='conflict'){
      assert.equal(r.routes.length,0);
      assert.deepEqual(r.history,[1810,1850,'Two towns establish a connection']);
      assert.notEqual(r.before,r.after);
      if(out)for(const [i,frame] of r.events.entries())await fs.writeFile(path.join(out,'period-'+String(i).padStart(3,'0')+'.jpg'),Buffer.from(frame,'base64'));
    }
    if(mode==='city')assert.ok(r.city.span<10);
    assert.ok(!seen.has(r.cover));seen.add(r.cover);
    if(out){await fs.writeFile(path.join(out,mode+'.jpg'),Buffer.from(r.cover,'base64'));
      for(const b of r.events)await fs.writeFile(path.join(out,`frame-${String(offset++).padStart(3,'0')}.jpg`),Buffer.from(b,'base64'));}
  }
  assert.deepEqual(errors,[]);
  console.log('video formats smoke: five distinct canvas outputs, five teaser openings');
 }finally{await browser.close();server.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
