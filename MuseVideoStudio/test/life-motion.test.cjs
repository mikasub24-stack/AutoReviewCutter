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
