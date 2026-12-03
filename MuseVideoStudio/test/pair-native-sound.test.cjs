const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs/promises'),path=require('node:path'),os=require('node:os'),{spawnSync}=require('node:child_process');
const P=require('../src/pair-plan.js'),R=require('../src/pair-render.cjs');
const ff=(...args)=>{const r=spawnSync('ffmpeg',['-hide_banner','-loglevel','error','-y',...args]);assert.equal(r.status,0,String(r.stderr));return r.stdout;};
const ok=spawnSync('ffmpeg',['-version']).status===0;
test('Muse gets nonverbal reactions by side without requesting music, narration or stock sounds',()=>{
 const c=P.options({mode:'life'}),f={cast:'white animated characters with expressions'};
 const b={left:'She lets out a quiet sob as tears fall.',right:'She chuckles softly and smiles.'};
 const l=P.clipPrompt(c,f,b,'L'),r=P.clipPrompt(c,f,b,'R');
 assert.match(l,/quiet, brief sob/);assert.doesNotMatch(l,/soft natural laugh/);
 assert.match(r,/soft natural laugh/);assert.doesNotMatch(r,/brief sob/);
 assert.match(r,/No dialogue, spoken words, voice-over, singing, background music/);
 assert.doesNotMatch(P.clipPrompt(c,f,{right:'She smiles without laughing.'},'R'),/Match the scripted reaction/);
 assert.doesNotMatch(P.clipPrompt(c,f,{right:'She smiles.'},'R'),/Match the scripted reaction/);
 assert.match(P.safeRetryPrompt(l,2),/quiet room tone only/);
 assert.doesNotMatch(P.safeRetryPrompt(l,2),/brief sob/);
 assert.match(P.clipPrompt(P.options({mode:'gear'}),f,b,'L'),/only natural engine/);
 const legacy={kind:'pair',phase:'clip',prompt:'ACTION: She sobs softly.\nAudio: only soft room tone and subtle everyday sounds. No speech, no voices, no singing, no music.'};
 assert.match(P.refreshSceneAudio(legacy),/brief sob/);
 assert.equal(P.refreshSceneAudio({...legacy,mode:'gear'}),legacy.prompt);
 assert.match(P.refreshSceneAudio({...legacy,prompt:legacy.prompt+'\nSAFETY REWRITE: room only'}),/quiet room tone only/);
});
test('silent or missing Muse tracks are measured; active right scene audio survives and ducks under voice', {skip:!ok}, async()=>{
 const d=await fs.mkdtemp(path.join(os.tmpdir(),'pair-native-')),file=n=>path.join(d,n);
 try {
  ff('-f','lavfi','-i','sine=f=440:r=48000:d=4','-af','volume=2',file('right.wav'));
  ff('-f','lavfi','-i','anullsrc=r=48000:cl=mono','-t','4',file('quiet.wav'));
  ff('-f','lavfi','-i','sine=f=1000:r=48000:d=1','-af','volume=5',file('guide.wav'));
  assert.equal(await R.sceneAudioStatus('ffmpeg',file('right.wav'),true),'present');
  assert.equal(await R.sceneAudioStatus('ffmpeg',file('quiet.wav'),true),'silent');
  assert.equal(await R.sceneAudioStatus('ffmpeg',file('nil.wav'),false),'missing');
  const args=R.audioArgs({clipR:file('right.wav'),hasR:true,voice:file('guide.wav'),voiceLead:1.4,ambience:.65,storyMix:true,total:4,out:file('mix.wav')});
  const mix=spawnSync('ffmpeg',args);assert.equal(mix.status,0,String(mix.stderr));
  const pcm=ff('-i',file('mix.wav'),'-f','s16le','-ac','2','-ar','48000','-');
  const tone=(a,b,j,f)=>{let x=0,y=0;for(let i=Math.round(a*48000);i<Math.floor(b*48000);i++){const v=pcm.readInt16LE(i*4+j*2),t=2*Math.PI*f*i/48000;x+=Math.cos(t)*v;y+=Math.sin(t)*v;}return Math.hypot(x,y)/(48000*(b-a));};
  const before=tone(.45,.95,1,440),under=tone(1.65,2.15,1,440),after=tone(3.1,3.6,1,440);
  assert.ok(before>300&&after>300);assert.ok(before>tone(.45,.95,0,440)*2);
  assert.ok(under<before*.8 && after>under*1.3,`Scene must get quieter under speech: ${before}, ${under}, ${after}`);
 }finally{await fs.rm(d,{recursive:true,force:true});}
});
