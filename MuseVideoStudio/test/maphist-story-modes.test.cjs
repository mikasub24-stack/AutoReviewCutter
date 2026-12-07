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

test('hai phe trong video dùng đúng cờ và tạo hình theo năm hiển thị; không dựng thêm phe thiếu dữ liệu',()=>{
  const {conflictDisplay}=require('../src/maphist-draw.js');
  const realm=(name,body,pattern,units=['demo'])=>({name,units,color:'#667788',banner:{pattern,colors:['#557788','#ffeeaa']},people:{body}});
  const prev={year:1000,realms:[realm('Shore A','draped','disc'),realm('Shore B','longrobe','h')]};
  const era={year:1300,historyAt:2,realms:[realm('Shore A','fitted','v'),realm('Shore B','civilian','cross')]};
  const before=conflictDisplay({prev,era,local:1.99},1920,1080);
  const change=conflictDisplay({prev,era,local:2},1920,1080);
  const done=conflictDisplay({prev,era,local:4},1920,1080);
  assert.deepEqual([before.year,change.year],[1000,1300]);
  assert.deepEqual(before.sides.map(side=>[side.look.body,side.banner.pattern]),[['draped','disc'],['longrobe','h']]);
  assert.deepEqual(change.sides.map(side=>[side.look.body,side.banner.pattern]),[['fitted','v'],['civilian','cross']]);
  assert.ok(change.sides[0].x<done.sides[0].x&&change.sides[1].x>done.sides[1].x,'hai ký hiệu chuyển động, không cắt sang ảnh bìa');
  const portrait=conflictDisplay({prev,era,local:4},1080,1920);
  assert.ok(portrait.sides.every(s=>s.x>0&&s.x<1080&&s.x!==portrait.center));
  const unknown=realm('Shore B','civilian','cross');delete unknown.banner;
  assert.equal(conflictDisplay({era:{...era,realms:[era.realms[0],unknown]},local:4},1920,1080).sides[1].banner,undefined);
  assert.equal(conflictDisplay({era:{...era,realms:[era.realms[0]]},local:4},1920,1080),null);
  const selected={...era,realms:[realm('Neighbour','civilian','h'),...era.realms],opponents:['Shore B','Shore A']};
  assert.deepEqual(conflictDisplay({era:selected,local:4},1920,1080).sides.map(r=>r.name),['Shore B','Shore A']);
  assert.equal(conflictDisplay({era:{...selected,opponents:[]},local:4},1920,1080),null);
  const example=structuredClone(fixture);example.storyMode='conflict';
  example.eras[0].realms.push({name:'Shore B',regions:['Morocco']});
  example.eras[0].opponents=['Shore B','Amber federation'];
  assert.deepEqual(Plan.normalizeScript(example,geo).script.eras[0].opponents,['Shore B','Amber federation']);
});
