const {test}=require('node:test');
const a=require('node:assert/strict');
const fs=require('node:fs/promises');
const os=require('node:os');
const path=require('node:path');
const {spawnSync}=require('node:child_process');
const T=require('../src/toon-plan.js');
const W=require('../src/wild-plan.js');
const R=require('../src/toon-render.cjs');
const S=require('../src/story-render.cjs');
const {captionPlan}=require('../src/toon-caption.cjs');

const o={genre:'toon', international:true, minutes:15};
const sample=n=>`SCENE ${n}
JOIN: NEW
TYPE: REACTION
CAST: 1
BECAUSE: The chef drops the fork on the tray.
LAUGH: NONE
FRAME: The cook looks at the bent fork on the silver tray.
ACTION: The cook lifts the spoon and sees his reflection.
END: The spoon faces the cook.
SOUND: A tiny clink.
POINT: The cook stops trying to cut the crust.`;
test('international preset forces story mode, English and offers 8–15 min without changing existing toon mode',()=>{
  const c=W.options(o);
  a.equal(c.minutes,15);a.equal(c.lang,'en');a.equal(c.story,'story');a.ok(c.international);
  a.equal(W.options({...o,international:false}).minutes,8);
  a.match(T.buildBibleInstruction(o),/Western European castle comedy/);
  for(const n of [8,9,10,11,12,13,14,15])a.equal(W.options({...o,minutes:n}).minutes,n);
});
test('caption scene text uses planning metadata and never leaks into image generation',()=>{
  const input=T.parseScenes(sample(1)+'\nCAPTION: 30-75 | That fork never stood a chance.\n'+sample(2)+'\nCAPTION: NONE',o);
  a.equal(input[0].end,'The spoon faces the cook.');
  a.deepEqual(input[0].caption,{start:.3,end:.75,text:'That fork never stood a chance.'});
  a.equal(input[1].caption,null);
  a.equal(T.checkScenes(input,[1,2],o,{lenient:true}).ok,true);
  const missing=T.parseScenes(sample(1)+'\nCAPTION: NONE',o);
  a.match(T.checkScenes(missing,[1,1],o,{lenient:true}).issues[0],/CAPTION/);
  const original=T.parseScenes(sample(1),{genre:'toon',story:'story'});
  a.equal(T.checkScenes(original,[1,1],{genre:'toon',story:'story'},{lenient:true}).ok,true);
  a.equal('caption' in original[0],false);
});
test('cue timeline uses actual cut lengths, rejects missing cues and mismatched scene order',()=>{
  const c={start:.25,end:.75,text:'That is a hard pie.'};
  const plan=captionPlan([{number:1,caption:c},{number:2,caption:null},{number:3,caption:c}],[2,3.1,1.5]);
  a.equal(plan[2].global.start,164/30);
  a.equal(plan[2].global.end,6.233333333333333);
  a.throws(()=>captionPlan([{number:2,caption:c}],[2]),/thứ tự/);
  a.throws(()=>captionPlan([{number:1,caption:null}],[2]),/phụ đề/);
});
const ff=spawnSync('ffmpeg',['-hide_banner','-filters'],{encoding:'utf8'});
test('uneven real cuts keep visual order and burn captions plus matching SRT without an extra encode', {skip:ff.status!==0,timeout:90000},async()=>{
  const root=await fs.mkdtemp(path.join(os.tmpdir(),'Muse thử EN '));
  try{
    await R.verifyCaptionTools('ffmpeg');
    const scenes=[];
    const colors=['black','blue','black'], lengths=[1.4,2.1,1.2];
    const cues=[{start:.24,end:.85,text:'That fork bent.'},null,{start:.2,end:.8,text:'Dinner is served.'}];
    for(let i=0;i<3;i++){
      const clip=path.join(root,`cảnh ${i+1}.mp4`);
      await S.run('ffmpeg',['-hide_banner','-v','error','-y','-f','lavfi','-i',`color=${colors[i]}:s=320x180:r=30:d=${lengths[i]}`,'-c:v','libx264','-threads','1',clip]);
      scenes.push({number:i+1,clip,caption:cues[i]});
    }
    const result=await R.assembleToon({scenes,dir:root,name:'Royal Pie',ffmpeg:'ffmpeg',music:'off',clipSound:'off',cores:2,englishCaptions:true});
    a.ok(result.seconds>4.6&&result.seconds<4.8);
    const srt=await fs.readFile(result.srt,'utf8');
    a.match(srt,/00:00:00,333 --> 00:00:01,200\s+That fork bent\./);
    a.match(srt,/00:00:03,733 --> 00:00:04,467\s+Dinner is served\./);
    const frame=t=>{
      const r=spawnSync('ffmpeg',['-v','error','-ss',String(t),'-i',result.output,'-frames:v','1','-vf','scale=240:135','-pix_fmt','rgb24','-f','rawvideo','pipe:1']);
      a.equal(r.status,0,r.stderr?.toString());return r.stdout;
    };
    const white=b=>{let n=0;for(let i=0;i<b.length;i+=3)if(b[i]>160&&b[i+1]>160&&b[i+2]>160)n++;return n;};
    a.equal(white(frame(.1)),0);
    a.ok(white(frame(.65))>10,'caption burnt onto first scene');
    const mid=frame(2);
    a.ok(mid[2]>mid[0]+60,'middle blue clip stays in order and without caption');
    a.ok(white(frame(4.1))>5,'caption reappears at the actual third-scene time');
  }finally{await fs.rm(root,{recursive:true,force:true});}
});
test('foreign profiles separate human comedy, fairy-tale canon and fable causes',()=>{
  const snow={...o,internationalProfile:'fairytale',topic:'Bạch Tuyết và bảy chú lùn'};
  const fable={...o,internationalProfile:'fable',topic:'Quạ và cáo'};
  a.equal(W.options(fable).internationalProfile,'fable');
  a.match(T.buildBibleInstruction(snow),/exactly seven dwarfs/);
  a.doesNotMatch(T.buildBibleInstruction(snow),/chef and a tall/);
  a.match(T.buildBibleInstruction(fable),/fox flatters the crow/);
  a.match(T.buildBibleInstruction(o),/exactly two human adults/);
});
test('international scene cuts use fresh portraits after changing location, and detect repeated action in another batch',()=>{
  const opts=W.options({...o,internationalProfile:'fable'});
  const cast=[{id:1,role:'Crow',kind:'adult crow',lock:'A small black crow with a white feather spot above the left wing.'}];
  const chapters=[{n:1,from:1,to:1,place:'Old Oak: carved branch and a bare fence',arc:'MỞ'},
                  {n:2,from:2,to:2,place:'River Bank: a low rock and fast current',arc:'KẾT'}];
  const bible={genre:'toon',storyKind:'story',internationalProfile:'fable',cast,chapters};
  const act='The black crow grabs the dangling brass spoon and knocks three wooden bowls onto the stone floor.';
  const scene=(number,action)=>({number,action,cast:[1],join:'CONTINUE',kind:'SETUP',
    frame:'The black crow holds a dangling brass spoon above wooden bowls.',end:act,
    because:'The brass spoon slipped out of its claws.',point:'The bowls fall onto the floor.'});
  const first=scene(1,'Wide shot: '+act), second=scene(2,'Close-up: '+act);
  const jobs=T.buildJobs(opts,bible,[first,second],{storyId:'foreign-fixture'});
  const frame=jobs.find(j=>j.number===2&&j.phase==='image');
  a.ok(frame);
  a.deepEqual(frame.refList.map(r=>r.phase),['image']);
  a.match(T.checkStructure([second],[2,2],opts,bible,chapters[1],{before:first,known:[first]}).join('\n'),/repeats scene 1/);
  a.match(T.checkStructure([second],[2,2],opts,bible,chapters[1],{before:first}).join('\n'),/change of location/);
});
