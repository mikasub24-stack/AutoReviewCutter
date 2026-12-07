const {test}=require('node:test'),a=require('node:assert/strict'),P=require('../src/maphist-plan.js');
const units=new Map([['C:EAS',{key:'C:EAS',kind:'country',a3:'EAS',name:'East Shore',area:100}],['A:EAS:0',{key:'A:EAS:0',kind:'province',a3:'EAS',name:'River district',area:10}]]);
const geo={units};
const e=(x={})=>({year:1800,narration:'Boats carried cotton to Port A and passed the bridge on the way to the district. The market stalls sold food instead.',routes:[],realms:[],markers:[],...x});
test('trade spotlights use named movement legs and never assume an unspecified vehicle',()=>{
 const r=P.normalizeScript({storyMode:'trade',eras:[e({routes:[
  {points:[[0,0],[2,2]],transport:'land',label:'cotton',from:'Port A',to:'Junction',cue:'carried cotton'},
  {points:[[0,0],[2,3]],label:'Uncertain'},
  {points:[[null,0],[2,2]],transport:'sea'}
 ]})]});
 const z=P.compile(r.script,null,{durations:[18]}).eras[0];
 a.deepEqual(z.spotlights.map(s=>s.variant),['land','market']);a.equal(z.spotlights[0].detail.goods,'cotton');
 a.equal(z.routes[1].transport,'unknown');a.equal(z.routes.length,2);
 a.ok(z.spotlights[0].at+z.spotlights[0].dur<z.spotlights[1].at);
 a.equal(P.normalizeScript(r.script).script.eras[0].routes[0].from,'Port A');
});
test('city site context uses typed site tied to narration, invalid coordinates ignored; none suppresses cutaway',()=>{
 const f=e({markers:[{name:'Port A',at:[-9,39],site:'port',form:'wood',context:'sheltered inlet'},
 {name:'the bridge',at:[-9.1,38.9],site:'bridge',form:'unknown'},
 {name:'district',at:[-9.2,39.1],site:'district'},
 {name:'impossible',at:['',40],site:'rail'}]});
 const norm=P.normalizeScript({storyMode:'city',eras:[f,e({...f,scene:'none'})]}).script;
 const c=P.compile(norm,null,{durations:[19,19]});
 a.deepEqual(c.eras[0].spotlights.map(s=>s.variant),['port','bridge','district']);
 a.equal(c.eras[0].spotlights[0].detail.context,'sheltered inlet');
 a.equal(c.eras[0].markers.length,3);a.equal(c.eras[1].spotlights.length,0);
 a.equal(c.opening.kind,'spotlight');
});
test('territorial dossier refuses recolors, ambiguous ownership, circular shapes and coarse overlaps',()=>{
 const old={name:'Harbor Council', color:'#a33d4a',units:['C:EAS','B:1,1,2']}, fresh={name:'Union',color:'#2a8593',units:old.units};
 const prior={realms:[old]};
 a.equal(P.borderChanges(prior,{realms:[{...old,color:'#000000'}]},geo).length,0);
 a.equal(P.borderChanges(prior,{realms:[old,fresh]},geo).length,0);
 a.equal(P.borderChanges(prior,{realms:[{...fresh,hatch:true}]},geo).length,0);
 a.equal(P.borderChanges(prior,{realms:[{...fresh,units:[...fresh.units,'A:EAS:0']}]},geo).length,0);
 const switches=P.borderChanges(prior,{realms:[fresh]},geo);
 a.equal(switches.length,1);a.equal(switches[0].region,'East Shore');a.equal(switches[0].after,'Union');
});

test('trade follows the named good and reports only attributable qualitative outcomes',()=>{
 const route=(from,to,cue,extra={})=>({points:[[0,0],[2,2]],transport:'sea',label:'Coastal line',goods:'Cotton',from,to,cue,...extra});
 const f=e({narration:'Carried cotton from Origin through Junction. Local merchants forwarded it to the Market. Buyers arrived in the town.',routes:[
  route('Origin','Junction','Carried cotton', {effect:'A new market formed'}),
  route('Junction','Market','Local merchants forwarded', {effect:'Dockside workshops grew',source:'Local port archive'}),
  route('Other','Port','Buyers arrived', {effect:'Sales rose 35%',source:'A register'})
 ]});
 const {script}=P.normalizeScript({storyMode:'trade',eras:[f]});
 const z=P.compile(script,null,{durations:[24]}).eras[0];
 a.deepEqual(z.tradeFlow.map(leg=>[leg.goods,leg.from,leg.to]),[['Cotton','Origin','Junction'],['Cotton','Junction','Market'],['Cotton','Other','Port']]);
 a.deepEqual(z.tradeFlow.map(leg=>[leg.handoff,leg.effect,leg.source]),[[true,'',''],[false,'Dockside workshops grew','Local port archive'],[false,'','']]);
 a.ok(z.tradeFlow.every(leg=>leg.end>leg.at&&leg.end<z.dur));
 a.equal(z.spotlights.find(s=>s.routeIndex===0).detail.goods,'Cotton');
 a.equal(P.normalizeScript(script).script.eras[0].routes[1].source,'Local port archive');
 const old=e({routes:[{points:[[0,0],[2,2]],label:'Old line',transport:'land'}]});
 a.deepEqual(P.compile(P.normalizeScript({storyMode:'trade',eras:[old]}).script,null).eras[0].tradeFlow,[]);
});
