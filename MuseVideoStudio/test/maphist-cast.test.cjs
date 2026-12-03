const {test}=require('node:test'), a=require('node:assert/strict');
const P=require('../src/maphist-plan.js');
function run(e={},mode='empire',voice=24){
 const base={year:1510,title:'The visit',narration:'For months the coast has waited for news. The merchants arrived at the harbor. Later, the king welcomed them at court and received gifts. The visitors spoke about opening the market to more merchants.',routes:[{ship:true,points:[[1,3],[4,7],[5,8]]}],scene:'voyage',...e};
 const s=P.normalizeScript({title:'An illustrative history',kind:'empire',storyMode:mode,eras:[base]}).script;
 return P.compile(s,null,{durations:[voice]}).eras[0];
}
test('old ship insert becomes a court scene timed to the narration, after the map arrival',()=>{
 const e=run();
 a.equal(e.cut.kind,'audience'); a.match(e.cut.cue,/king welcomed/);
 a.equal(e.cut.gift,true);a.equal(e.cut.inset,undefined);
 a.deepEqual(e.proof.dock,[5,8]);a.ok(e.proof.at+e.proof.dur<=e.cut.at);
 a.ok(e.cut.at>7&&e.cut.at<e.dur-2);
});
test('no invented route or gift, and no inferred reception from a negation',()=>{
 const e=run({routes:[],narration:'After the discussions ended, the queen receives the delegation at the court. Several merchants then return to their town.'});
 a.equal(e.cut.kind,'audience');a.equal(e.cut.gift,false);a.equal(e.proof,null);
 a.notEqual(run({narration:'The king never welcomed them at court. A market grew instead.',illustration:{kind:'audience',cue:'welcomed them at court'}}).cut?.kind,'audience');
 a.equal(run({scene:'none'}).cut,null);
 a.equal(run({routes:[{ship:false,points:[[1,3],[4,7]]}]}).proof?.dock,undefined);
});
test('cue in the screenshot works in the empire and legacy editors, illustrations do not turn into a conflict scene',()=>{
 const e={narration:'The Portuguese traders arrive. Silver arrives later in the year, and the king welcomes them to his court. A new world opens.'};
 a.equal(run(e).cut.kind,'audience');a.equal(run(e,'classic').cut.kind,'audience');
 a.notEqual(run(e,'conflict').cut?.kind,'audience');
});
