const{test}=require('node:test'),assert=require('node:assert/strict');const{mapReferences}=require('../src/reference-map.js');
test('one shared character image attaches to all complete scene prompts',()=>{const r=mapReferences(Array.from({length:60},(_,i)=>({number:i+1,prompt:'p'})),['character.png']);assert.ok(r.items.every(j=>j.references[0]==='character.png'));});
test('numbered files map by prompt number rather than file-picker order',()=>{const r=mapReferences([{number:1},{number:2},{number:10}],['10.png','02.png','01.png'],{mode:'numbered'});assert.deepEqual(r.items.map(j=>j.references),[['01.png'],['02.png'],['10.png']]);assert.deepEqual(r.missing,[]);});
test('missing/unmatched images are explicit and no image is silently shifted to another prompt',()=>{const r=mapReferences([{number:1},{number:2},{number:3}],['02.png','random.png','99.png'],{mode:'numbered'});assert.deepEqual(r.missing,[1,3]);assert.deepEqual(r.items[0].references,[]);assert.deepEqual(r.unmatched,['random.png','99.png']);});
test('several files with same leading scene number stay attached to that scene',()=>{const r=mapReferences([{},{}],['01_character.png','01_style.png','02.png'],{mode:'numbered'});assert.equal(r.items[0].references.length,2);assert.deepEqual(r.items[1].references,['02.png']);});

test('manual reference and an explicit empty row survive remapping other numbered photos', ()=>{
 const rows=[{number:1,referenceOverride:true,references:['manual.png']},{number:2,referenceOverride:true,references:[]},{number:3}];
 const result=mapReferences(rows,['01.png','02.png','03.png'],{mode:'numbered'});
 assert.deepEqual(result.items.map(x=>x.references),[['manual.png'],[],['03.png']]);
 assert.deepEqual(result.missing,[]);
 assert.deepEqual(result.unmatched,['01.png','02.png']);
});
