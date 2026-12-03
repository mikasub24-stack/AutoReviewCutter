const {test}=require('node:test');
const assert=require('node:assert/strict');
const Plan=require('../src/maphist-plan.js');
const Geo=require('../src/maphist-geo.js');
const fs=require('fs'),z=require('zlib');
const raw=JSON.parse(z.gunzipSync(fs.readFileSync(require.resolve('../src/assets/maphist/world.json.gz'))));
const geo=Geo.build(raw);
const fixture={
  title:'Harbour of Two Shores', country:'Portugal', lang:'en',theme:'docu',
  eras:[
    {year:1800,title:'The western shore',narration:'The market on the western shore serves the nearby settlements. A second port will give traders a choice.',realms:[{name:'Amber federation',regions:['Portugal'],color:'#d0a252'}]},
    {year:1840,title:'A new route across the bay',narration:'At first both ports watch the same open sea from opposite shores. Harbour of Lume gives the ferry a new place to land, and a new route begins across the bay. The old market now has a second connection.',realms:[{name:'Amber federation',regions:['Portugal','Spain'],color:'#d0a252'}],
      markers:[{name:'Harbour of Lume',type:'city',at:[-9.2,38.72]}],
      routes:[{points:[[-6.3,36.5],[-8.1,36.56],[-9.35,37.65],[-9.2,38.72]]}]}
  ]
};
const compile=(mode, visual) => {
  const f=structuredClone(fixture); f.storyMode=mode; f.eras[1].visual=visual;
  return Plan.compile(Plan.normalizeScript(f,geo).script,geo,{durations:[24,24]});
};
test('story modes lead to three different map actions and classic has no new effects',()=>{
  assert.equal(compile('classic').eras[1].proof,null);
  assert.equal(compile('turning').eras[1].proof.action,'place');
  assert.equal(compile('journey').eras[1].proof.action,'route');
  assert.equal(compile('compare').eras[1].proof.action,'compare');
});
test('narration cue, relative timing and audio use actual voice duration and mapped target',()=>{
  const t=compile('journey',{action:'route',index:1,cue:'and a new route begins across the bay'});
  assert.equal(t.eras[1].proof.index,0);
  assert.ok(t.eras[1].proof.at>6);
  assert.ok(Plan.cuesOf(t).some(x=>x.kind==='whoosh'&&x.t===t.eras[1].start+t.eras[1].proof.at));
  assert.equal(compile('journey',{action:'route',index:999,cue:'and a new route begins across the bay'}).eras[1].proof.cue,'ferry');
  assert.doesNotThrow(()=>compile('compare',{action:'compare',cue:'needs exact quoted text'}));
});
test('comparison is skipped when the same regions keep their owner and no map data is invented',()=>{
  const f=structuredClone(fixture); f.storyMode='compare'; f.eras[1].realms=f.eras[0].realms;
  const {script}=Plan.normalizeScript(f,geo);
  assert.equal(Plan.compile(script,geo).eras[1].proof.action,'place');
});
test('mode selected at creation survives Muse outline parsing, assembly and normalized editor round trip',()=>{
  const c=Plan.options({storyMode:'journey',topic:'Harbour',minutes:Plan.MIN_MINUTES});
  const eras=Array.from({length:Plan.eraCount(c.minutes)},(_,i)=>({year:1800+i,title:'Year '+i,focus:'The next stop'}));
  const outline=Plan.parseOutline(JSON.stringify({title:'The sea route',country:'Portugal',eras}),c);
  const prompt=Plan.buildErasInstruction(c,outline,{range:[1,2]});
  assert.match(prompt,/HÀNH TRÌNH/);assert.match(prompt,/chép NGUYÊN VĂN/);
  assert.equal(Plan.normalizeScript(Plan.assemble(outline,new Map([[1,fixture.eras[0]]])),geo).script.storyMode,'journey');
});
module.exports={fixture};
