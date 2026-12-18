const test=require('node:test'),assert=require('node:assert');
const {expandKit,expandBattleKits}=require('../src/life-period-kits.cjs');
test('kỵ binh có bộ trang phục: giáo ngắn, không khiên',()=>{
  const tl={era:'ancient',sides:[{id:'macedon'},{id:'persia'}],scenes:[{nativeStage:{period:{year:-330,regions:['persis'],items:[]},battle:{units:[{id:'hetairoi',side:'a',kind:'cavalry'},{id:'horse_archers',side:'b',kind:'cavalry'}]}}}]};
  assert.deepEqual(expandBattleKits(tl),[]);
  const it=tl.scenes[0].nativeStage.period.items; assert.equal(it.length,2);
  assert.equal(it[0].parts.weapon.type,'spear'); assert.equal(it[0].parts.shield.type,'none');
  assert.equal(it[1].parts.weapon.type,'bow');
});
