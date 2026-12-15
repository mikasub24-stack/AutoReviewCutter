#!/usr/bin/env node
// Apply the tested renderer patch to a copied, unpacked Windows renderer.
// Invoke before Muse tools/build-installer.cjs. Does not publish or change a live installation.
const assert=require('node:assert/strict');
const fs=require('node:fs'), path=require('node:path'), os=require('node:os');
const {execFileSync}=require('node:child_process');
const [bundleArg, patchArg]=process.argv.slice(2);
assert(bundleArg && patchArg,'Usage: node stage-live3d-qa.cjs <MuseVideoStudio/live3d-bin> <Live3D patch>');
const bundle=path.resolve(bundleArg), patch=path.resolve(patchArg);
assert.equal(path.basename(bundle),'live3d-bin','Use only a staging directory named live3d-bin');
assert.ok(fs.existsSync(path.join(bundle,'Live3D.exe')),'Unpacked Windows Live3D was not staged');
const target=path.join(bundle,'resources','app','web'), base=['story.js','storymain.js','battle.js','env.js'], next=[...base,'auto-film.js'];
const scratch=fs.mkdtempSync(path.join(os.tmpdir(),'muse-live3d-overlay-'));
const work=path.join(scratch,'live3d');
try {
  fs.mkdirSync(work);
  for(const name of base){
    const raw=fs.readFileSync(path.join(target,name),'utf8');
    fs.writeFileSync(path.join(work,name),raw.replace(/\r\n/g,'\n'));
  }
  assert(!fs.existsSync(path.join(target,'auto-film.js')),'Already patched: start from the pinned clean Windows artifact');
  // Normalize the patch itself as well as the renderer files. Windows checkout may convert both to CRLF.
  const normalizedPatch=path.join(scratch,'overlay.patch');
  fs.writeFileSync(normalizedPatch,fs.readFileSync(patch,'utf8').replace(/\r\n/g,'\n'));
  execFileSync('git',['-c','core.autocrlf=false','apply','--check',normalizedPatch],{cwd:scratch,stdio:'inherit'});
  execFileSync('git',['-c','core.autocrlf=false','apply',normalizedPatch],{cwd:scratch,stdio:'inherit'});
  const battlePath=path.join(work,'battle.js');
  const battle=fs.readFileSync(battlePath,'utf8');
  const incident='this.t += dt; this.tickOrders(); const fx';
  assert.equal(battle.split(incident).length,2,'Expected exactly one automatic background-order call');
  fs.writeFileSync(battlePath,battle.replace(incident,'this.t += dt; if (!(this.S.autoFilm && this.sc.quietStage)) this.tickOrders(); const fx'));
  fs.writeFileSync(path.join(scratch,'package.json'),'{"type":"module"}\n');
  for(const name of next) execFileSync(process.execPath,['--check',path.join(work,name)],{stdio:'inherit'});
  assert.match(fs.readFileSync(path.join(work,'storymain.js'),'utf8'),/prepareAutomaticTimeline\(await window\.live3d\.spec\(\)\)/);
  for(const name of next) fs.copyFileSync(path.join(work,name),path.join(target,name));
  console.log('Staged patched automatic renderer; '+next.length+' files. Studio files untouched.');
} finally { fs.rmSync(scratch,{recursive:true,force:true}); }
