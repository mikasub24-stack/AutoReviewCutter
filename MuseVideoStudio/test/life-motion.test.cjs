const {test}=require('node:test'),a=require('node:assert/strict'),D=require('../src/life-draw.js'),P=require('../src/life-plan.js');
test('step contacts stay planted in either direction and both feet settle',()=>{
 for(const [x,y] of [[130,620],[735,422]]){
  const n=Math.ceil(Math.abs(y-x)/53)+1;
  for(let j=0;j<n;j++){
   const first=D.plantedGait(x,y,(j+.17)/n,1,true), mid=D.plantedGait(x,y,(j+.43)/n,1,true);
   a.equal(first.support,mid.support);
   a.deepEqual(first.feet[first.support],mid.feet[mid.support]);
   a.equal(first.feet[first.support][1],D.FLOOR-4);
   a.ok(mid.feet[1-mid.support][1]<D.FLOOR-4);
  }
  const end=D.plantedGait(x,y,1,1,true);
  a.equal(end.swing,0);a.equal(end.feet[0][0],y-27+Math.sign(y-x)*5);
  a.equal(end.feet[1][1],D.FLOOR-4);
 }
});
test('12/16 renderer choices are accepted and sip poses are shared',()=>{
 for(const workers of [12,16,22])a.equal(P.options({workers}).workers,Math.min(16,workers));
 for(const key of ['sit_sip','stand_sip']){a.ok(P.POSES[key]);a.ok(D.POSES[key].sip)}
});

test('clear preset is Full HD and disables intentional image softening',()=>{
 const style=D.STYLES.clear;
 a.equal(P.options({style:'clear'}).style,'clear');
 a.equal(style.dof,0);a.equal(style.tooth,0);a.equal(style.dust,0);a.equal(style.clear,true);
 const {videoArgs}=require('../src/maphist-service.cjs'),q=videoArgs({out:'sample.mp4',crf:15,preset:'medium'});
 a.equal(q[q.indexOf('-crf')+1],'15');a.equal(q[q.indexOf('-preset')+1],'medium');
});

test('walking is a transition: feet/hands stop on arrival and keep bag or cane',()=>{
 for(const [walk,stand] of [['walk','stand'],['walk_bag','stand_bag'],['walk_cane','stand_cane']]){
   a.equal(D.walkPose(walk,240,.35),D.POSES[walk]);
   a.equal(D.walkPose(walk,240,1),D.POSES[stand]);
   a.equal(D.walkPose(walk,0,.35),D.POSES[stand]);
 }
});

test('planner does not accept skipped sentence or duplicate motion timestamps',()=>{
 const outline={cast:[{id:'me'}],scenes:[{place:'home'}]};
 const actors=[{id:'me',at:'stand1',beats:[{s:0,pose:'stand'},{s:5,pose:'wave'},{s:5,pose:'chest'}]}];
 const narration=('I stopped to watch my friend before I took the old coat down. ').repeat(5);
 const out=P.checkScenes(new Map([[1,{n:1,narration,actors}]]),[1,1],outline);
 a.deepEqual(out.bad,[1]);
 a.ok(out.issues.some(e=>e.includes('«s» = 5')&&e.includes('5 câu')));
 a.ok(out.issues.some(e=>e.includes('phải tăng dần')));
 const film=P.checkScenes(new Map([[1,{n:1,narration:'',actors:[{id:'me',at:'stand1',beats:[{p:0,pose:'stand'},{p:40,pose:'walk',at:'stand2'},{p:40,pose:'wave'}]}],shots:[{p:0,type:'wide',focus:'me'},{p:60,type:'close',focus:'me'}]}]]),[1,1],{...outline,mode:'film2d',scenes:[{place:'home',silent:true}]});
 a.ok(film.issues.some(e=>e.includes('phải tăng dần')));
});

test('supporting cast members do not reuse a single face/wardrobe for a role',()=>{
 const form=x=>[x.top,x.elderStyle,x.profile.face,x.profile.jaw,x.profile.chin];
 for(const role of ['woman','man','child','clerk','young_woman','young_man','colleague']){
   const first=D.portraitPalette(role,'support-one',1357);
   a.deepEqual(first,D.portraitPalette(role,'support-one',1357));
   const faces=new Set(Array.from({length:12},(_,i)=>form(D.portraitPalette(role,'support-'+i,1357)).join('|')));
   a.ok(faces.size>=4,role+' should present more than one face/clothing combination');
   if(role==='clerk')a.ok(first.lanyard);
   if(role==='child')a.equal(first.scale,.72);
 }
});
