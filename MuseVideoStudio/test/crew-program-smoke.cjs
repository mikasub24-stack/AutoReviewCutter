const assert=require('node:assert/strict'),fs=require('node:fs/promises'),path=require('node:path'),os=require('node:os');
const {chromium}=require('playwright-core'),{assembleCrew}=require('../src/crew-program.cjs'),{overlay}=require('../src/contest-broadcast.js'),{Queue}=require('../src/queue.cjs'),{checkTools,command}=require('../src/merge.cjs');
(async()=>{
 const dir=await fs.mkdtemp(path.join(os.tmpdir(),'muse-crew-')),browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH,args:['--no-sandbox']});
 try{
  const t=await checkTools(),jobs=[],runs=[];
  const q=new Queue({save:async()=>{},run:async(j)=>{runs.push(j.title);return jobs.find(x=>x.scene===j.number).output;}});
  await q.add([{kind:'video',prompt:'unrelated ordinary queue work'},{kind:'crew',storyId:'previous',number:1,prompt:'old crew'}]);
  for(let i=1;i<=4;i++){
   const output=path.join(dir,'footage'+i+'.mp4');jobs.push({scene:i,status:'completed',output});
   const color=['#223333','#443344','#223355','#335555'][i-1];
   await command(t.ffmpeg,['-v','error','-y','-f','lavfi','-i','color='+color+':s=640x360:r=30:d=1.15','-c:v','libx264','-threads','2',output]);
  }
  await q.add(jobs.map(j=>({kind:'crew',storyId:'current',number:j.scene,title:'scene'+j.scene,prompt:'synthetic B-roll '+j.scene})));
  q.prepareResume('crew',{storyId:'current'});await q.start('crew',{storyId:'current'});
  assert.deepEqual(runs,['scene1','scene2','scene3','scene4']);assert.deepEqual(q.jobs.slice(0,2).map(j=>j.status),['pending','pending']);
  const page=await browser.newPage({viewport:{width:1920,height:1080}});
  const testForm={title:'Demo broadcast',teamA:'Blue',teamB:'Amber',scoreA:8.12,scoreB:7.05};
  const out=await assembleCrew({jobs:q.jobs.slice(2).map(j=>({...j,actualSeconds:1.166667})),targetSeconds:4.4,title:testForm.title,dir,scoreSvg:overlay(testForm),renderCard:async(svg,png)=>{
   await page.setContent('<style>html,body{margin:0;background:transparent;}svg{display:block;}</style>'+svg);
   assert.match(await page.locator('svg').textContent(),/8,12/);
   await page.screenshot({path:png,omitBackground:true});if(process.env.CREW_SMOKE_PNG)await fs.copyFile(png,process.env.CREW_SMOKE_PNG);
  }});
  const info=JSON.parse(await command(t.ffprobe,['-v','error','-show_streams','-of','json',out]));
  assert.ok(info.streams.some(s=>s.width===1920&&s.height===1080));
  assert.ok(info.streams.some(s=>s.codec_type==='audio'));
  if(process.env.CREW_SMOKE_OUT)await fs.copyFile(out,process.env.CREW_SMOKE_OUT);
  // Check bottom score pixels differ from the clear footage at the same timestamp.
  const color=async y=>command(t.ffmpeg,['-v','error','-i',out,'-ss','3.8','-frames:v','1','-an','-vf','crop=2:2:264:'+y+',format=rgb24','-f','framemd5','-']);
  const ch=async y=>{const rows=(await color(y)).split('\n').filter(l=>/^\s*0,/.test(l));assert.equal(rows.length,1);return rows[0].split(',').at(-1);};
  assert.notEqual(await ch(800),await ch(100));
  if(process.env.CREW_SMOKE_OUT)await fs.copyFile(out,process.env.CREW_SMOKE_OUT);
  console.log('crew-program smoke: queue isolation, exact score card, assembled Full HD MP4 and preserved audio track');
 }finally{await browser.close();await fs.rm(dir,{recursive:true,force:true});}
})().catch(e=>{console.error(e);process.exit(1)});
