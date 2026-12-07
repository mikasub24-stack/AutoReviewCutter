const path=require('node:path'),fs=require('node:fs/promises'),http=require('node:http'),z=require('node:zlib'),A=require('node:assert/strict');
const {chromium}=require('playwright-core');
const src=path.resolve(__dirname,'../src');
const rawPromise=fs.readFile(path.resolve(src,'assets/maphist/world.json.gz')).then(x=>JSON.parse(z.gunzipSync(x)));
const base={title:'Đoàn người qua hai thời kỳ · Minh họa',lang:'vi',country:'Portugal',theme:'docu',storyMode:'migration',
  eras:[
    {year:1250,title:'Chuyến đi của nhóm A',migrationStory:{phase:'departure',cue:'rời bờ sông'},narration:'Ở đây chỉ mô phỏng một đoàn người. Họ rời bờ sông, đi dọc các điểm đã nhập và đến một thị trấn trên cao.',scene:'none',routes:[{transport:'land',points:[[-8.85,40.25],[-8.2,40.56],[-7.25,40.91]],from:'Bờ sông',to:'Thị trấn trên cao',settled:true,people:{group:'Nhóm A',context:'Mẫu minh họa hư cấu',body:'draped',headwear:'cloth',carry:'basket',cast:'family'}}]},
    {year:1900,title:'Chuyến đi của nhóm B',narration:'Ví dụ thứ hai mô phỏng một đoàn khác. Họ rời thị trấn với áo khoác và va li, rồi hướng về một điểm đến ở xa hơn.',scene:'none',routes:[{transport:'land',points:[[-7.3,40.66],[-8.14,40.35],[-9.09,39.51]],from:'Thị trấn A',to:'Thị trấn B',people:{group:'Nhóm B',context:'Mẫu minh họa hư cấu',body:'fitted',headwear:'brim',carry:'case',cast:'residents'}}]},
    {year:1910,title:'Thử chặng qua biển',narration:'Ví dụ giả lập thứ ba minh họa một tuyến đường biển. Trên biển có biểu tượng tàu, không có người đi bộ.',scene:'none',routes:[{transport:'sea',points:[[-9.3,38.66],[-9.68,38.94],[-9.53,39.55]],from:'Bến A',to:'Bến B',people:{group:'Tuyến biển mẫu'}}]}
  ]};
(async()=>{
  const server=http.createServer(async(req,res)=>{
    try{const name=decodeURIComponent(req.url.split('?')[0]).replace(/^\//,'')||'maphist-render.html', f=path.resolve(src,name);
      if(!f.startsWith(src+'/')||!/^(maphist-[a-z-]+\.(js|html)|assets\/maphist\/fonts\/[\w.-]+\.(ttf|otf))$/.test(name)){res.writeHead(404);return res.end();}
      res.setHeader('Content-Type',name.endsWith('.js')?'application/javascript':name.endsWith('.html')?'text/html':'application/octet-stream');res.end(await fs.readFile(f));
    }catch{res.writeHead(404);res.end();}
  });
  await new Promise(r=>server.listen(0,'127.0.0.1',r));
  const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH||'/tmp/chromium',headless:true,args:['--no-sandbox']});
  try{
    const page=await browser.newPage(), errors=[];page.on('pageerror',e=>errors.push(e.message));
    await page.goto('http://127.0.0.1:'+server.address().port);
    await page.waitForFunction('window.__mapRenderReady===true');
    const raw=await rawPromise, out=process.env.MIGRATION_SAMPLE_DIR;
    const meta=await page.evaluate(async({raw,base})=>{
      const geo=maphistGeo.build(raw),{script,issues}=maphistPlan.normalizeScript(base,geo),timeline=maphistPlan.compile(script,geo,{durations:[12,12,10]});
      await MapRender.init({raw,timeline});window.timeline=timeline;
      const cv=new OffscreenCanvas(960,540),cx=cv.getContext('2d');
      window.paint=async(i,f,decorate=false)=>{
        const e=timeline.eras[i],r=e.migrationLegs[0];const t=e.start+r.at+f*r.dur;
        const b=await MapRender.frame(t,.86);
        cx.drawImage(await createImageBitmap(new Blob([b],{type:'image/jpeg'})),0,0,960,540);
        if(decorate){
          cx.fillStyle='#10252c';cx.beginPath();cx.roundRect(710,12,233,34,9);cx.fill();
          cx.fillStyle='#f7dd9d';cx.font='700 15px system-ui';cx.fillText('DỮ LIỆU MINH HỌA HƯ CẤU',724,34);
        }
        return [cv,cx];
      };
      const hit=async(i,f)=>{
        const [,c]=await paint(i,f),d=c.getImageData(0,0,960,540).data;let n=0,xs=0;
        // Centroid of the people halo / vessel highlight, sampled in the middle band only.
        for(let y=182;y<421;y++)for(let x=80;x<880;x++){
          const j=(y*960+x)*4;if(d[j]>=145&&d[j]<=170&&d[j+1]>=231&&d[j+2]>=189&&d[j+2]<=221){n++;xs+=x;}
        }
        return {x:xs/n,n};
      };
      const labels=[], original=CanvasRenderingContext2D.prototype.fillText;
      CanvasRenderingContext2D.prototype.fillText=function(label,...args){labels.push(label);return original.call(this,label,...args);};
      try{
        const era=timeline.eras[0];await MapRender.frame(era.start+era.migrationStory.at+.2);
        await MapRender.frame(era.start+era.dur-.4);
      }finally{CanvasRenderingContext2D.prototype.fillText=original;}
      return {issues,labels,era:timeline.eras.map(e=>({body:e.routes[0]?.people?.body,transport:e.routes[0].transport,at:e.proof?.at})),a:await hit(0,.24),b:await hit(0,.77),c:await hit(1,.24),d:await hit(1,.77),boat:await hit(2,.51)};
    },{raw,base});
    A.equal(meta.issues.length,0);A.ok(meta.labels.includes('Bờ sông → Thị trấn trên cao'));A.ok(meta.labels.some(s=>['Rời đi · Đường bộ','Departure · Overland'].includes(s)),JSON.stringify(meta.labels));A.ok(meta.labels.some(s=>['Định cư · Đường bộ','Settlement · Overland'].includes(s)),JSON.stringify(meta.labels));A.deepEqual(meta.era.map(e=>e.transport),['land','land','sea']);
    A.deepEqual(meta.era.slice(0,2).map(e=>e.body),['draped','fitted']);
    A.ok(meta.a.n>18&&meta.b.n>18&&meta.b.x-meta.a.x>60,JSON.stringify(meta));
    A.ok(meta.d.n>18,JSON.stringify(meta));
    A.ok(meta.boat.n>18,JSON.stringify(meta));A.deepEqual(errors,[]);
    if(out){
      await fs.mkdir(out,{recursive:true});
      for(const i of [0,1,2])for(let k=0;k<32;k++){
        const encoded=await page.evaluate(async({i,k})=>{
          const [cv]=await paint(i,-.022+k/31*1.078,true),b=new Uint8Array(await (await cv.convertToBlob({type:'image/jpeg',quality:.86})).arrayBuffer());
          let s='';for(let j=0;j<b.length;j+=4096)s+=String.fromCharCode(...b.subarray(j,j+4096));return btoa(s);
        },{i,k});
        await fs.writeFile(path.join(out,'frame-'+String(i*32+k).padStart(3,'0')+'.jpg'),Buffer.from(encoded,'base64'));
      }
    }
    console.log('maphist-migration smoke OK',JSON.stringify(meta));
  }finally{await browser.close();server.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
