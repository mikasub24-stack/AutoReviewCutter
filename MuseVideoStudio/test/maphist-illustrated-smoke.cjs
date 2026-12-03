const { chromium }=require('playwright-core');
const assert=require('node:assert/strict'), fs=require('fs/promises'), http=require('http'), path=require('path'), z=require('zlib');
const sample={
  title:'Harbour of Two Shores', country:'Portugal', lang:'en', theme:'docu',
  eras:[
    {year:1800,title:'The western shore',narration:'A market on the western shore serves the nearby settlements. The smaller port beyond the ridge is still outside its reach.',realms:[{name:'Amber federation',regions:['Portugal'],color:'#d0a252'}]},
    {year:1840,title:'The new connection',narration:'On opposite shores, traders wait for a route across the bay. Harbour of Lume gives the ferry a new place to unload cargo. The delegates signed a treaty to open the railway. For the first time the road had a connection on both sides.',realms:[{name:'Amber federation',regions:['Portugal','Spain'],color:'#d0a252'}],
      markers:[{name:'Harbour of Lume',type:'city',at:[-9.2,38.72]}],
      routes:[{points:[[-6.3,36.5],[-8.1,36.56],[-9.35,37.65],[-9.2,38.72]]}]}
  ]
};
(async()=>{
  const src=path.resolve(__dirname,'../src'), out=process.env.MAP_SAMPLE_DIR;
  const raw=JSON.parse(z.gunzipSync(await fs.readFile(path.join(src,'assets/maphist/world.json.gz'))));
  const server=http.createServer(async(req,res)=>{
    const file=req.url==='/'?'maphist-render.html':req.url.slice(1);
    if(!/^(maphist-[a-z-]+\.(js|html)|assets\/maphist\/fonts\/[\w.-]+\.(ttf|otf))$/.test(file)){res.writeHead(404);return res.end();}
    try{res.setHeader('Content-Type',file.endsWith('.js')?'application/javascript':file.endsWith('.html')?'text/html':'application/octet-stream');
      res.end(await fs.readFile(path.join(src,file)));}catch{res.writeHead(404);res.end();}
  });
  await new Promise(r=>server.listen(0,'127.0.0.1',r));
  const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH,headless:true,args:['--no-sandbox']});
  try {
    if(out)await fs.mkdir(out,{recursive:true});
    const page=await browser.newPage(), errors=[];
    page.on('pageerror',e=>errors.push(e.message));
    await page.goto('http://127.0.0.1:'+server.address().port+'/');
    await page.waitForFunction('window.__mapRenderReady===true');
    const modes=[
      {mode:'turning',theme:'docu',kind:'treaty',label:'BƯỚC NGOẶT',n:40},
      {mode:'journey',theme:'classic',kind:'harbor',label:'THEO DẤU HÀNH TRÌNH',n:40},
      {mode:'compare',theme:'docu',kind:'railway',label:'SO SÁNH TRƯỚC / SAU',n:68},
      {mode:'turning',theme:'cartoon',kind:'caravan',label:'ĐOÀN BUÔN TRÊN BỘ',n:0}
    ];
    let index=0;
    for(const m of modes){
      const r=await page.evaluate(async({raw,sample,m,wantFrames})=>{
        const f=structuredClone(sample);
        f.storyMode=m.mode;f.theme=m.theme;
        if(m.kind==='railway') f.eras[1].illustration={kind:'railway',cue:'open the railway'};
        if(m.kind==='caravan'){
          f.eras[1].narration='The traders travel inland from the old market. Their caravan begins its crossing above the valley, carrying sacks towards the new market. The path takes them through a dry, stony landscape.';
          f.eras[1].illustration={kind:'caravan',cue:'caravan begins its crossing'};
        }
        const geo=maphistGeo.build(raw), script=maphistPlan.normalizeScript(f,geo).script;
        const tl=maphistPlan.compile(script,geo,{durations:[18,24]});
        await MapRender.init({raw,timeline:tl});
        const e=tl.eras[1], cut=e.cut;
        if(!cut)throw Error('Missing illustration for '+m.kind);
        const iv=new OffscreenCanvas(960,540), g=iv.getContext('2d');
        const encode=bytes=>{let x='';for(let j=0;j<bytes.length;j+=8192)x+=String.fromCharCode(...bytes.subarray(j,j+8192));return btoa(x);};
        const pull=async at=>{
          const b=await MapRender.frame(e.start+at,.83);
          g.drawImage(await createImageBitmap(new Blob([b],{type:'image/jpeg'})),0,0,960,540);
          g.fillStyle='rgba(15,24,32,.88)';g.beginPath();g.roundRect(23,17,425,45,7);g.fill();
          g.font='700 22px system-ui, sans-serif';g.fillStyle='#f6e4bc';g.fillText(m.label,37,46);
          return encode(new Uint8Array(await (await iv.convertToBlob({type:'image/jpeg',quality:.86})).arrayBuffer()));
        };
        const frames=[];
        if(wantFrames)for(let j=0;j<m.n;j++){
          const at=m.mode==='compare'&&j<32
            ? e.proof.at-.17+j*(e.proof.dur+.34)/32
            : cut.at-.27+(m.mode==='compare'?(j-32)/36:j/40)*(cut.dur+.54);
          frames.push(await pull(at));
        }
        const middle=await pull(cut.at+cut.dur*.55);
        return {cut,proof:e.proof,middle,frames};
      },{raw,sample,m,wantFrames:Boolean(out)});
      assert.equal(r.cut.kind,m.kind);
      assert.equal(r.cut.editorial,true);
      assert.ok(r.cut.dur>=2.4 && r.cut.dur<=3.8);
      if(m.mode==='journey'){assert.equal(r.proof.action,'route');assert.equal(r.cut.inset,true);}
      if(m.mode==='compare')assert.equal(r.proof.action,'compare');
      if(out){
        await fs.writeFile(path.join(out,m.kind+'.jpg'),Buffer.from(r.middle,'base64'));
        for(const b of r.frames)await fs.writeFile(path.join(out,`frame-${String(index++).padStart(3,'0')}.jpg`),Buffer.from(b,'base64'));
      }
    }
    assert.deepEqual(errors,[]);
    console.log('maphist-illustrated smoke: three modes, three themes, four distinct illustration scenes');
  }finally{await browser.close();server.close();}
})().catch(err=>{console.error(err);process.exit(1);});
