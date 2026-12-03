const a=require('node:assert/strict'),{test}=require('node:test');
const P=require('../src/pair-plan.js'),R=require('../src/pair-render.cjs'),S=require('../src/maphist-sfx.cjs');
const beat={leftScore:35,rightScore:95,caption:'Two choices',left:'He flips paper and slams the door.',right:'The phone buzzes.',foleyL:[{kind:'paper',t:5}],foleyR:[{kind:'notify',t:6}]};
test('life editing cues ignore old Foley and age labels; no generated prop sounds',()=>{
 const cmp={left:75,right:89}, primary=R.cuesFor(beat,cmp,8);
 a.deepEqual(primary,R.cuesFor({...beat,label:'AGE 16',left:'',right:'',foleyL:[],foleyR:[]},cmp,8));
 a.deepEqual(primary.map(e=>e.kind),['splitReveal','captionTap','meterPulse','meterPulse','meterDrop']);
 a.equal(primary.at(-1).t,R.FX_TIMING.settle);
 a.equal(R.cuesFor(beat,cmp,8,null,{index:1})[0].kind,'sceneSwipe');
 a.equal(R.cuesFor({leftScore:25,rightScore:85},{left:25,right:40},8).at(-1).kind,'meterRise');
 const parsed=P.parseBeats('MỐC:\n1 | AT WORK | Contrast | Said once. | The window looks out over a wide courtyard. | The person folds a page and waits. | The person puts down a phone and pauses. | 40 | 90 | paper@2.2 | -',{mode:'life',minutes:1})[0];
 a.equal(parsed.foleyL,undefined);
 a.doesNotMatch(P.clipPrompt(P.options(),{cast:''},{...parsed,foleyL:beat.foleyL},'L'),/TIME VISIBLE ACTIONS/);
});
test('spec graphics produce a separate sound, distinctly panned winner or centered tie',()=>{
 const cmp={left:40,right:90}, right=R.cuesFor(beat,cmp,8,{bars:[66,100],winner:'R'});
 a.deepEqual(right.map(c=>c.kind),['specOpen','scanTick','scanTick','scanTick','scanTick','specConfirm']);
 a.equal(right.at(-1).t,R.FX_TIMING.settle);a.ok(right.at(-1).pan>.6);
 const tie=R.cuesFor(beat,cmp,8,{bars:[100,100],winner:'='});
 a.equal(tie.at(-1).kind,'equalChime');a.equal(tie.at(-1).pan,0);
 a.equal(R.cuesFor(beat,cmp,8,{bars:null,winner:'-'}).length,1);
 a.ok(Math.abs(R.cuesFor(beat,cmp,8,{bars:[1,2],winner:'R'},{layout:'stack'}).at(-1).pan)<.3);
});
test('rendered UI effects really produce stereo energy at the settle frame',()=>{
 const b=R.cuesFor(beat,{left:80,right:90},5,{bars:[30,100],winner:'R'});
 const wav=S.synth(b,5),rate=wav.readUInt32LE(24);
 const power=(t,d,k)=>{let l=0;for(let i=Math.ceil(t*rate);i<Math.floor((t+d)*rate);i++)l+=wav.readInt16LE(44+i*4+2*k)**2;return l;};
 a.ok(power(2.32,.45,1)>power(2.32,.45,0)*4);
 a.equal(power(4,.5,0)+power(4,.5,1),0);
});
