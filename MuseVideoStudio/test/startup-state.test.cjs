const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs/promises');
const path=require('node:path');
const os=require('node:os');
const {loadStartupState}=require('../src/startup-state.cjs');

test('fresh launch and existing valid jobs/preferences, including UTF-8 BOM',async t=>{
  const root=await fs.mkdtemp(path.join(os.tmpdir(),'muse-startup-'));
  t.after(()=>fs.rm(root,{recursive:true,force:true}));
  const file=path.join(root,'studio.json'), data={settings:{output:'Videos'},jobs:[{id:'clip-1'}]};
  assert.deepEqual(await loadStartupState(file),{data:{}});
  await fs.writeFile(file,'\uFEFF'+JSON.stringify(data));
  assert.deepEqual(await loadStartupState(file),{data});
});

test('invalid quoted state does not block launch; bytes remain and an intact pending state is reused',async t=>{
  const root=await fs.mkdtemp(path.join(os.tmpdir(),'muse-startup-'));
  t.after(()=>fs.rm(root,{recursive:true,force:true}));
  const file=path.join(root,'studio.json'),bad=Buffer.from("{'jobs': [}");
  await fs.writeFile(file,bad);
  const fresh=await loadStartupState(file);
  assert.deepEqual(fresh.data,{});
  assert.equal(fresh.restored,false);
  assert.deepEqual(await fs.readFile(fresh.backup),bad);
  assert.deepEqual(await fs.readFile(file),bad);
  const pending={jobs:[{id:'last-intact'}]};
  await fs.writeFile(file+'.tmp',JSON.stringify(pending));
  const found=await loadStartupState(file);
  assert.equal(found.restored,true);
  assert.deepEqual(found.data,pending);
  assert.deepEqual(await fs.readFile(found.backup),bad);
});
