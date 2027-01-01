const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const {spawnSync} = require('node:child_process');
const p=require('../src/life-plan.js');
const {createLifeWriter}=require('../src/life-write.cjs');
const {createLifeService,filmCues}=require('../src/life-service.cjs');
const {render:synth}=require('../src/war-sfx-samples.cjs');   // tiếng động phim: bản thu thật

function fixture(minutes) {
  const n=p.filmCount(minutes);
  const places=['market','kitchen','workshop','garden'];
  const raw={title:'A Saturday at the Wrong Stall',hook:'I counted my change and saw the wrong name.',cast:[{id:'me',role:'elder_man'},{id:'maya',role:'woman'}],premise:'My first market shift takes an unexpected turn when I sell from the wrong stall.',turn:'The actual owner demands I tell customers what happened.',payoff:'I take my till back and thank her face to face.',scenes:Array.from({length:n},(_,i)=>({ n:i+1,silent:i%2===0,pace:['quick','normal','linger'][i%3],place:places[i%places.length],tod:'day',title:'Work at the Stall '+i,summary:'I move one step over and ask Maya to look at my till.'}))};
  const cfg=p.options({mode:'film2d',minutes,storyRecipe:'market'});
  function details(n) {
    return { n,narration:n%2 ? '' : 'That is not your till, sir.',speaker:n%2?'':'maya',speechAt:20,actors:[{id:'me',at:'stand1',beats:[{p:0,pose:'stand',face:'neutral'},{p:34,pose:'walk',at:'stand3',face:'surprise'}]},{id:'maya',at:'stand2',beats:[{p:0,pose:'stand',face:'neutral'},{p:54,pose:'point',face:'think'}]}],shots:[{p:0,type:'wide',focus:'me'},{p:46,type:'close',focus:'maya'},{p:76,type:'two',focus:'me'}],sounds:[{p:39,kind:'steps'}]};
  }
  const outline=p.parseOutline(JSON.stringify(raw),cfg);
  const rows=new Map(raw.scenes.map((_,i)=>[i+1,details(i+1)]));
  return {raw,cfg,outline,details,assembled:p.assemble(outline,rows)};
}

for(const minutes of [15,20]) {
  test(`lịch phim ${minutes} phút không có khung hụt, cảnh im không sinh phụ đề, góc máy/nhịp hành động riêng`,()=>{
    const x=fixture(minutes);
    assert.equal(x.cfg.minutes,minutes);
    const normalized=p.normalizeScript(x.assembled);
    assert.deepEqual(normalized.issues,[]);
    const tl=p.compile(normalized.script,{durations:x.raw.scenes.map(s=>s.silent ? 0 : 6),style:'clear'});
    assert.equal(tl.total,minutes*60);
    assert.deepEqual([tl.W,tl.H,tl.fps],[1920,1080,30]);
    assert.equal(tl.eras.length,p.filmCount(minutes));
    assert.equal(tl.scenes[0].captions.length,0);
    assert.ok(tl.scenes[1].captions.every(c=>c.says==='maya' && c.quote));
    assert.deepEqual(tl.scenes[0].shotPlan.map(s=>s.type),['wide','close','two']);
    assert.equal(tl.scenes[0].actors[0].keys[1].f,.34);
    assert.ok(tl.eras[0].dur < tl.eras[1].dur && tl.eras[1].dur < tl.eras[2].dur);
    for (let i=1;i<tl.scenes.length;i++) assert.equal(tl.scenes[i-1].t1,tl.scenes[i].t0);
    const cues=filmCues(tl);
    const step=cues.find(x=>x.kind==='steps');assert.ok(Math.abs(step.t-tl.eras[0].dur*.39)<.03);
    assert.equal(cues.filter(c=>c.kind==='room').length,p.filmCount(minutes));
    const stereo=synth(cues.filter(c=>c.kind==='steps').slice(0,2),Math.ceil(tl.eras[0].dur),{rate:16000});
    assert.equal(stereo.subarray(0,4).toString(),'RIFF');
    assert.ok(stereo.subarray(44).some(b=>b!==0));
  });
}

test('Muse giả: dàn ý phim có cảnh im lặng, sửa cảnh thiếu góc máy; giữ dáng nối lượt',async()=>{
  const x=fixture(15); let asks=0, repaired=0, context=false; const progress=[];
  const writer=createLifeWriter({delay:async()=>{},notify:()=>{},ask:async(_,q)=>{
    if(q.includes('SOÁT LÔ-GÍC')) return JSON.stringify(x.raw);
    asks++;
    if(q.includes('lập DÀN Ý')) return JSON.stringify(x.raw);
    const [a,b]=/CÁC CẢNH CẦN VIẾT BÂY GIỜ: (\d+)–(\d+)/.exec(q).slice(1).map(Number);
    const scenes=Array.from({length:b-a+1},(_,i)=>x.details(a+i));
    if(asks===2)scenes[0].shots=[];
    if(q.includes('SỬA:')) repaired++;
    if(q.includes('NỐI CẢNH LIỀN TRƯỚC')&&q.includes('"last":{"p":34')) context=true;
    return JSON.stringify({scenes});
  }});
  const out=await writer.write({options:x.cfg,onDraft:d=>progress.push(d)});
  assert.equal(out.script.scenes.length,41);
  assert.ok(repaired&&context);
  assert.equal(out.script.mode,'film2d');assert.equal(out.script.scenes[0].narration,'');
  assert.equal(progress.at(-1).items[41].sounds[0].kind,'steps');
});

const ff = spawnSync('ffmpeg',['-version']).status === 0;
function pcm(file,start,seconds) {
  const r=spawnSync('ffmpeg',['-v','error','-ss',String(start),'-i',file,'-t',String(seconds),'-vn','-f','s16le','-ac','1','-ar','8000','pipe:1']);
  assert.equal(r.status,0,String(r.stderr));
  let sum=0;for(let n=0;n+1<r.stdout.length;n+=2)sum+=(r.stdout.readInt16LE(n)/32768)**2;
  return Math.sqrt(sum/Math.max(1,r.stdout.length/2));
}
test('xuất phim 15 phút: FFmpeg thật, tiếng thoại sau cảnh im không lệch, tiếng động hiện diện', {skip:!ff,timeout:100000},async()=>{
  const dir=await fs.mkdtemp(path.join(os.tmpdir(),'life-film-test-'));
  try{
    const x=fixture(15);
    const frame=spawnSync('ffmpeg',['-v','error','-f','lavfi','-i','color=c=0x30706e:s=64x36','-frames:v','1','-threads:v','1','-c:v','mjpeg','-f','image2','pipe:1']).stdout;
    assert.ok(frame.length>100);
    let tl=null, calls=[];
    const voice={status:()=>({edgeVoices:[{id:'en-US-JennyNeural',lang:'en'}]}),synth:async({items,voice})=>{
      calls.push([items.map(it=>it.id),voice]); const file=path.join(dir,'sample-tone.wav');
      const r=spawnSync('ffmpeg',['-v','error','-y','-f','lavfi','-i','sine=frequency=440:duration=2',file]);
      assert.equal(r.status,0,String(r.stderr)); return items.map(it=>({id:it.id,file,seconds:2}));
    }};
    const service=createLifeService({voice,renderFrames:async({timeline,fps,onFrame})=>{
      tl=timeline; for(let i=0;i<Math.ceil(tl.total*fps);i++){if((await onFrame(frame)).stop) break;}
    }});
    const {output, seconds}=await service.make({dir,script:x.assembled, config:{voice:'en-US-GuyNeural'}});
    assert.equal(seconds,900);
    assert.equal(calls[0][1],'en-US-JennyNeural'); assert.equal(calls.flatMap(c=>c[0]).length,20);
    const streams=JSON.parse(spawnSync('ffprobe',['-v','error','-show_entries','stream=codec_type,nb_frames,duration','-of','json',output]).stdout).streams;
    assert.equal(streams.find(v=>v.codec_type==='video').nb_frames,'27000');
    assert.ok(Math.abs(Number(streams.find(v=>v.codec_type==='audio').duration)-900)<.08);
    const at=tl.scenes[1].captions[0].t0;
    assert.ok(pcm(output,at+.2,.6)>.04);
    assert.ok(pcm(output,at-2,.5)<.03);
    const step=filmCues(tl).find(c=>c.kind==='steps');
    assert.ok(pcm(output,step.t,1.2)>pcm(output,1,1.2)*1.15);
  } finally { await fs.rm(dir,{force:true,recursive:true}); }
});

test('nối lượt lấy vị trí đã đi tới; tiếng chân không phát khi đứng yên hay tới quá muộn',()=>{
 const x=fixture(15);
 const prompt=p.buildScenesInstruction(x.cfg,x.outline,{ range:[2,4], previous:{actors:[{id:'me',at:'stand1',beats:[{p:0,pose:'stand'},{p:30,pose:'walk',at:'stand3'},{p:70,pose:'stand'}]}]} });
 assert.match(prompt,/"at":"stand3","last":\{"p":70/);
 const cues=filmCues({eras:[{dur:20}],scenes:[{t0:0,place:'park',sounds:[{kind:'steps',p:90}],actors:[{keys:[{f:0,pose:'stand',at:'stand1'},{f:.25,pose:'walk',at:'stand2'},{f:.60,pose:'stand',at:'stand2'}]}]}]});
 assert.equal(cues.find(c=>c.kind==='steps').t,5);
 const stationary=filmCues({eras:[{dur:20}],scenes:[{t0:0,place:'park',sounds:[{kind:'steps',p:20}],actors:[{keys:[{f:0,pose:'stand',at:'stand1'},{f:.25,pose:'walk',at:'stand1'}]}]}]});
 assert.ok(!stationary.some(c=>c.kind==='steps'));
});
