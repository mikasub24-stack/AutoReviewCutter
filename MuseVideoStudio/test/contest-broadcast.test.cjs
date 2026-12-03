const test=require('node:test'),assert=require('node:assert/strict'),B=require('../src/contest-broadcast.js');
test('four fixed video jobs include two distinct crews and defer exact scores to the compositor',()=>{
 const jobs=B.jobs();assert.equal(jobs.length,4);
 assert.ok(jobs.every(x=>x.kind==='video'&&!x.image&&x.references.length===0));
 assert.equal(new Set(jobs.map(x=>x.prompt)).size,4);
 for(const x of jobs){assert.match(x.prompt,/photoreal/);assert.match(x.prompt,/stationary/);assert.match(x.prompt,/No weapons, firing/);assert.match(x.prompt,/score graphics/);}
 assert.match(jobs[1].prompt,/turquoise-blue shoulder accent/);assert.match(jobs[2].prompt,/amber-orange shoulder accent/);assert.match(jobs[3].prompt,/without presenting a winner/);
});
test('judge score normalization accepts local decimal separators, blank is not zero, and SVG is escaped',()=>{
 const p=B.model({teamA:'A<&',teamB:'Tall',scoreA:'9,5',scoreB:'8.25',note:'<script>'});
 assert.deepEqual(p.podium,[9.5,8.25]);assert.equal(p.winner,0);assert.equal(B.model({scoreA:0}).complete,false);assert.equal(B.model({scoreA:'0',scoreB:0}).complete,true);
 assert.throws(()=>B.model({scoreA:11}),/0 đến 10/);
 const svg=B.overlay({teamA:'A<&',scoreA:'9,5',scoreB:'8.25',note:'<script>'});
 assert.match(svg,/width="1920" height="1080"/);assert.match(svg,/A&lt;&amp;/);assert.match(svg,/&lt;script&gt;/);assert.doesNotMatch(svg,/<script>/);
});

test('blank inputs auto-pick a hypothetical pair and 20/25/30 minute targets',()=>{
  const assert=require('node:assert/strict'),B=require('../src/contest-broadcast.js');
  const blank=B.autopick({},2);
  assert.match(blank.title,/giả định/);
  assert.notEqual(blank.teamA,blank.teamB);
  assert.equal(blank.durationMinutes,20);
  assert.equal(B.autopick({durationMinutes:30},1).durationMinutes,30);
  assert.equal(B.model(blank).label,'Chưa công bố kết quả');
  const prompts=Array.from({length:298},(_,i)=>B.numberedShot(i+1).prompt);
  assert.equal(new Set(prompts).size,298);
});

test('20, 25 and 30 minute editing plans use each obtained clip at most once and preserve the closing',()=>{
  const a=require('node:assert/strict'),{fitDuration}=require('../src/crew-program.cjs');
  for(const minutes of [20,25,30]){
    const target=minutes*60;
    const shots=Array.from({length:Math.ceil(target/7.4)+4},(_,i)=>({id:'scene-'+i,actualSeconds:7.4}));
    const ordered=fitDuration(shots,target);
    a.equal(ordered.at(-1),shots.at(-1));
    a.equal(new Set(ordered.map(s=>s.id)).size,ordered.length);
    const total=ordered.reduce((n,s)=>n+(s.trimSeconds||s.actualSeconds),0);
    a.ok(Math.abs(total-target)<.2);
    a.throws(()=>fitDuration(shots.slice(0,6),target),/Chưa đủ footage/);
  }
});
