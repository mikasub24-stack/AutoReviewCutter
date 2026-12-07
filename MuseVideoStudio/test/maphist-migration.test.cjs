const a=require('node:assert/strict'),{test}=require('node:test'),P=require('../src/maphist-plan.js');
const text='The Senna families left the quay behind. After walking inland, they reached the northern town and began finding work there.';
const era=(year,extra={})=>({year,title:'Journey',narration:text,scene:'none',realms:[],markers:[],...extra});
const land={transport:'land',points:[[-9,38],[-8,40]],from:'Old Quay',to:'Hill Town',cue:'walking inland',people:{group:'Senna families',context:'Fictional fixture costume',body:'draped',headwear:'cloth',carry:'basket',cast:'family'}};
test('migration missing route/unknown transport is explicit, no forged route or boat',()=>{
 const r=P.normalizeScript({storyMode:'migration',eras:[era(1820),era(1822,{routesNeeded:false}),era(1830,{routes:[{points:[[0,0],[1,1]]}]}),era(1840,{routes:[{points:[[null,2],[0,3]]}]})]});
 a.equal(r.script.eras[0].routes.length,0);a.equal(r.script.eras[2].routes[0].transport,'unknown');a.equal(r.script.eras[2].routes[0].ship,false);
 a.ok(r.issues.some(x=>x.era===1&&x.text.includes('chưa có tuyến')));
 a.ok(!r.issues.some(x=>x.era===2));a.ok(r.issues.some(x=>x.era===3&&x.text.includes('phương tiện')));
 a.equal(r.script.eras[3].routes.length,0);
});
test('migration schedules every valid land, sea and rail leg before the phase ends',()=>{
 const routes=[land,{...land,transport:'sea',people:null},{...land,transport:'rail',people:null}];
 const script=P.normalizeScript({storyMode:'migration',eras:[era(1820,{routes})]}).script;
 a.deepEqual(script.eras[0].routes.map(x=>x.transport),['land','sea','rail']);
 const timeline=P.compile(script,null,{durations:[6]}),e=timeline.eras[0];
 const arr=e.migrationLegs;
 a.equal(arr.length,3);a.equal(e.proof.action,'route');a.ok(e.view.span<25);
 a.ok(arr.every((r,i)=>r.at>=.7&&r.dur>=1.4&&r.at+r.dur<e.dur&&(!i||r.at>=arr[i-1].at+arr[i-1].dur)));
 a.equal(arr[0].people.body,'draped');a.equal(arr[0].people.carry,'basket');
 a.deepEqual(P.normalizeScript(script).script.eras[0].routes,script.eras[0].routes);
});
test('realm outfits stay per realm and per year for conflict and empire',()=>{
 const body=(context,body,from,through)=>({group:'Residents',context,body,from,through});
 const rs=[{name:'East',people:body('East city cloak records','draped',1180,1220)},{name:'West',people:body('West town museum clothing','fitted',1190,1240)}];
 for(const mode of ['conflict','empire']){
   const normalized=P.normalizeScript({storyMode:mode,eras:[era(1200,{realms:rs}),era(1300,{realms:rs})]}).script;
   a.deepEqual(normalized.eras[0].realms.map(r=>r.people.body),['draped','fitted']);
   a.deepEqual(normalized.eras[1].realms.map(r=>r.people.body),['plain','plain']);
 }
 a.equal(P.kindOf({storyMode:'empire'}),'empire');
 a.equal(P.migrationRoute({...land,people:{body:'draped'}},1200).people,null);
});

test('the opening follows the story evidence, not the first generic marker or unknown transport',()=>{
 const place={proof:{action:'place',cue:'a town',at:2,dur:2.5}};
 const leg=(transport)=>({transport,index:0,from:'Old Quay',to:'Hill Town',cue:'walking inland',at:2,dur:4});
 const stage={narration:text,migrationLegs:[leg('land')],proof:{action:'route',at:2,dur:4}};
 a.equal(P.openingOf([place,stage],'migration').index,1);
 a.equal(P.openingOf([place,{...stage,migrationLegs:[leg('unknown')]}],'migration'),null);
 a.equal(P.openingOf([place,{cut:{editorial:true,chosen:true,cue:'market',at:3,dur:3}}],'empire').kind,'illustration');
 a.equal(P.openingOf([place],'conflict'),null);
 a.equal(P.openingOf([place,{proof:{action:'control',at:2,dur:3}}],'conflict').kind,'control');
});

test('migration story cards are synchronized with verbatim narration, even on an era without a route',()=>{
 const script=P.normalizeScript({storyMode:'migration',eras:[
  era(1820,{routesNeeded:false,migrationStory:{phase:'departure',cue:'left the quay behind'}}),
  era(1830,{routes:[land],migrationStory:{phase:'obstacle',cue:'walking inland'}}),
  era(1840,{routes:[{...land,settled:true}],migrationStory:{phase:'settlement',cue:'an invented cue'}})
 ]}).script;
 a.equal(script.eras[2].migrationStory,null);
 const [first,second,third]=P.compile(script,null,{durations:[8,10,12]}).eras;
 const at=first.migrationStory.at;
 a.equal(P.migrationBeatAt(first,at-.01),null);
 a.deepEqual(P.migrationBeatAt(first,at+.1),{route:null,progress:0,phase:'departure',cue:'left the quay behind'});
 a.equal(P.migrationBeatAt(second,second.migrationStory.at+.1).phase,'obstacle');
 a.equal(P.migrationBeatAt(second,second.dur-.01).phase,'arrival');
 a.equal(P.migrationBeatAt(third,third.dur-.01).phase,'settlement');
 a.equal(P.migrationBeatAt(second,second.dur-.01).cue,'');
});
