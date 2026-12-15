const assert=require('node:assert/strict');
const fs=require('node:fs');
(async()=>{
 const src=fs.readFileSync('live3d-bin/resources/app/web/auto-film.js','utf8');
 const m=await import('data:text/javascript;base64,'+Buffer.from(src).toString('base64'));
 const one=(o,title='Resupply Camp')=>({era:'vietnam',eras:[{title}],scenes:[{t0:0,t1:10,place:'sky',war:{battle:'air',vehicles:['helicopter']},actors:[{id:'n',keys:[{f:0,pose:'stand'}]}],...o}]});
 const scene=t=>m.prepareAutomaticTimeline(t).scenes[0];
 const calm=scene(one({captions:[{text:'The crew brought supplies to the camp.'}]}));
 assert(calm.quietStage);assert.equal(calm.war.enemy,'none');assert.deepEqual(calm.war.vehicles,['helicopter']);
 assert(!scene(one({fx:'shelling'})).quietStage);
 assert(!scene(one({captions:[{text:'Shots rang in the distance.'}]})).quietStage);
 assert.equal(scene(one({place:'fortress',captions:[{text:'The camp waited.'}]},'Opening')).shotPlan[0].type,'close');
 assert.equal(scene(one({place:'warcamp',shotPlan:[{p:0,type:'wide'}]})).shotPlan[0].type,'wide');
 const battle=fs.readFileSync('live3d-bin/resources/app/web/battle.js','utf8');
 assert(battle.includes('if (this.S.autoFilm && this.sc.quietStage) return;'));
 assert(battle.includes('if (!(this.S.autoFilm && this.sc.quietStage)) this.tickOrders();'));
 console.log('Narrative rhythm tests passed with staged Live3D');
})().catch(e=>{console.error(e);process.exit(1)});
