// Real Blender frames -> FFmpeg; optional EEVEE pass for native video renderer.
const assert=require('node:assert/strict');
const fs=require('node:fs/promises');
const path=require('node:path');
const cp=require('node:child_process');
const {createBlenderFrames}=require('../src/life-blender.cjs');
const {run,videoArgs,writeChunk}=require('../src/maphist-service.cjs');
const testDir=path.resolve(process.argv[2]||'test-blender-temp');
const fps=8,eevee=process.argv.includes('--eevee'),tag=eevee?'eevee':'workbench';
const key=(f,at,pose,face,look)=>({f,at,pose,face,look});
const me=(keys)=>({id:'me',role:'elder_woman',keys});
const child=(keys)=>({id:'sam',role:'child',keys});
const scenes=[
  {t0:0,t1:2,place:'market',tod:'morning',cam:{mode:'push',focus:'me'},actors:[
    me([key(0,'stand1','stand_bag','neutral','sam'),key(.22,'stand1','drop_bag','surprise','sam')]),
    child([key(0,'stand2','stand','neutral','me'),key(.38,'stand5','walk','worried','me'),key(.66,'stand5','pick_up','smile','me')])
  ],shotPlan:[{p:0,type:'wide',focus:'me'},{p:45,type:'insert',focus:'me'}],captions:[{t0:.1,t1:1.47,text:'One small kindness can change your whole morning.',says:'me'}]},
  {t0:2,t1:3.5,place:'cafe',tod:'evening',cam:{mode:'hold',focus:'me'},actors:[
    me([key(0,'seat1','sit_sip','smile','sam')]),child([key(0,'seat2','sit','grin','me')])
  ],shotPlan:[{p:0,type:'two',focus:'me'},{p:60,type:'close',focus:'me'}],
    captions:[{t0:2.05,t1:3.36,text:'She smiled, and sat down for a cup of tea.',says:'me'}]},
  {t0:3.5,t1:4.5,place:'garden',tod:'day',cam:{mode:'pull',focus:'me'},actors:[me([key(0,'stand2','wave','laugh','')])],
    shotPlan:[{p:0,type:'medium',focus:'me'}],captions:[]}
];
(async()=>{
  await fs.mkdir(testDir,{recursive:true});
  let written=0;const images=[];
  const out=path.join(testDir,'Chuyen-doi-thuong-'+tag+'.mp4');
  const timeline={W:640,H:360,total:4.5,visualSeed:37,scenes};  
  await run('ffmpeg',videoArgs({fps,out,threads:2}),{
    feed:async(stdin,signal)=>{
      await createBlenderFrames(()=>({}),{engine:eevee?'BLENDER_EEVEE_NEXT':'BLENDER_WORKBENCH'})({
        timeline,fps,signal,dir:testDir,onFrame:async b=>{
          written++;
          if([2,6,13,22,27,34].includes(written)){
            const name=path.join(testDir,tag+'-'+written+'.jpg');await fs.writeFile(name,b);images.push(b);
          }
          await writeChunk(stdin,b);
        }
      });
      stdin.end();
    }
  });
  const meta=JSON.parse(cp.execFileSync('ffprobe',['-v','error','-show_streams','-of','json',out]));
  assert.equal(written,36);assert.equal(images.length,6);
  assert.equal(new Set(images.map(x=>x.toString('base64'))).size,6);
  assert.equal(meta.streams[0].nb_frames,'36');assert.equal(meta.streams[0].width,640);
  assert.equal((await fs.readdir(testDir)).filter(x=>x.startsWith('blender-')).length,0);
  console.log(out+' · '+written+' frames · 3 distinct sets');
})().catch(e=>{console.error(e);process.exitCode=1;});
