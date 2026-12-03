const a=require('node:assert/strict'),{test}=require('node:test');
const P=require('../src/pair-plan.js'),R=require('../src/pair-render.cjs'),S=require('../src/maphist-sfx.cjs');
const range={total:8,durL:8,durR:8,index:2,count:5,layout:'side'};
test('life: explicit sound choices and timing survive planner and help prompt the scene',()=>{
  a.deepEqual(P.foleyOf('unknown@1.4, paper@2.2,paper@2.4,notify@0.1,cup@5.5'),[{kind:'paper',t:2.2},{kind:'cup',t:5.5}]);
  const beat=P.parseBeats('MỐC:\n1 | AGE 6 | School | The paper rustles softly. | At the desk the child has a single letter. | He turns a page at the wood desk. | She rests her hands on a green table. | 100 | 97 | paper@2.2 | -',{mode:'life',minutes:1})[0];
  a.deepEqual(beat.foleyL,[{kind:'paper',t:2.2}]);a.deepEqual(beat.foleyR,[]);
  const prompt=P.clipPrompt(P.options(),{cast:'A faceless stick figure.'},beat,'L');
  a.match(prompt,/TIME VISIBLE ACTIONS: paper at 2\.2 seconds/);
  a.match(prompt,/eyebrows/);a.doesNotMatch(prompt,/faceless|NO face/i);
  a.doesNotMatch(P.clipPrompt(P.options(),{cast:''},beat,'R'),/TIME VISIBLE ACTIONS/);
});
test('life: explicit silence, old-project fallback, dates, clip duration and panning',()=>{
  const cues=R.storyCuesFor({label:'AGE 6',left:'He walks across the hall',right:'The phone buzzes while he reads',foleyL:[],foleyR:[{kind:'notify',t:4}]},{label:'AGE 5'},{...range});
  a.equal(cues.length,1);a.equal(cues[0].t,4);a.ok(cues[0].pan>.55);
  a.deepEqual(R.storyCuesFor({left:'A phone lies beside the bag.'},null,range),[]);
  const past=R.storyCuesFor({left:'At the edge of the room, the boy opens the door and walks to his seat.'},null,range);
  a.deepEqual(past.map(x=>x.kind),['door','steps']);a.ok(past[0].t>2 && past[1].t>past[0].t && past[0].pan<-.6);
  a.deepEqual(R.storyCuesFor({foleyR:[{kind:'notify',t:5}]},null,{...range,durR:3}),[]);
  const top=R.storyCuesFor({foleyL:[{kind:'door',t:2}]},null,{...range,layout:'stack'});
  a.ok(Math.abs(top[0].pan)<.4);
});
test('life: synthesized action sounds come from their side and stay quiet between events',()=>{
  const b=R.storyCuesFor({foleyL:[{kind:'paper',t:1.5}],foleyR:[{kind:'notify',t:4.5}]},null,range);
  const wav=S.synth(b,8),rate=wav.readUInt32LE(24);
  const power=(t,d,k)=>{let l=0;for(let i=Math.ceil(t*rate);i<Math.floor((t+d)*rate);i++)l+=wav.readInt16LE(44+i*4+2*k)**2;return l;};
  a.ok(power(1.5,.6,0)>power(1.5,.6,1)*8);
  a.ok(power(4.5,.55,1)>power(4.5,.55,0)*8);
  a.equal(power(3,.6,0)+power(3,.6,1),0);
  const audioArgs=R.audioArgs({voice:'read.wav',sfx:'fx.wav',total:8,out:'mix.wav',storyMix:true}).join(' ');
  a.match(audioArgs,/\[sx\]\[vside\]sidechaincompress/);a.match(audioArgs,/latency=true/);
});
