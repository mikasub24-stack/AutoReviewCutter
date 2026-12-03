const {test}=require('node:test'),a=require('node:assert/strict');
const P=require('../src/maphist-plan.js');
const banner=(pattern,from,through)=>({pattern,colors:['#b63c3c','#f1d683'],from,through,source:'Synthetic test fixture'});
const cue='The new charter took effect';
const era=(year,b,body)=>({year,title:'Test milestone',narration:'At first things stayed much the same for the residents. '+cue+' and the community changed.',historyCue:cue,
  historyLook:{body,cast:'family'},realms:[{name:'Same State',color:'#617055',regions:[],banner:b}], routes:[{points:[[0,0],[4,5]]}],scene:'battle'});
test('conflict flags use their own date range and never inherit editorial map colors',()=>{
 const raw={storyMode:'conflict',eras:[
  era(1490,banner('quartered',1420,1500),'longrobe'),
  era(1550,banner('cross',1501,1600),'fitted'),
  era(1750,banner('cross',1501,1600),'civilian'),
  era(1800,{...banner('h',1790,1812),source:''},'__proto__'),
  era(1850,{...banner('h',1840,1855),colors:['#abc','invalid']},'draped')
 ]};
 const {script}=P.normalizeScript(raw);
 a.deepEqual(script.eras.map(e=>e.realms[0].banner?.pattern),['quartered','cross',undefined,undefined,undefined]);
 a.deepEqual(script.eras.map(e=>e.historyLook.body),['longrobe','fitted','civilian','plain','draped']);
 a.equal(script.eras[0].realms[0].color,'#617055');
 a.ok(script.eras.every(e=>!e.routes.length && e.scene!=='battle'));
 const tl=P.compile(script,null,{durations:[12,12,12,12,12]});
 const e=tl.eras[1], at=e.start+e.historyAt;
 a.ok(e.historyAt>5);
 a.equal(P.counterAt(P.stateAt(tl,at-.01)).year,1490);
 a.equal(P.counterAt(P.stateAt(tl,at+.01)).year,1550);
 a.equal(e.proof,null); // flag-only change does not imply changed territory
 const twice=P.normalizeScript(JSON.parse(JSON.stringify(script))).script;
 a.deepEqual(twice.eras.map(e=>e.historyLook),script.eras.map(e=>e.historyLook));
 a.deepEqual(twice.eras.map(e=>e.realms[0].banner),script.eras.map(e=>e.realms[0].banner));
});
