const { test } = require('node:test');
const assert = require('node:assert/strict');
const T = require('../src/toon-plan.js');
const { createWildWriter } = require('../src/wild-write.cjs');
const input = { genre:'toon', story:'story', pace:'normal', minutes:2, topic:'Tiệm bánh của nhím và chiếc chuông' };
const outline = `TITLE: The Bakery Bell
IDEA: A prickly hedgehog must get a loaf to the window without ringing a noisy brass bell.
CAST:
1 | baker | hedgehog who refuses to ask for help | small brown hedgehog with cream face, tidy spikes and a red linen apron
2 | delivery helper | frog watching the counter | lime frog with round cheeks, long elastic arms and one violet beret
WORLD: A little bakery with a tiled counter and an open window in warm afternoon light.
COVER: The frog holds a loaf under the hovering bell while the baker stares at his apron string.
STORY TYPE: story comedy
DESIRE: Get the warm loaf to the customer window before the frost cools it.
FLAW: The baker insists on doing it alone.
SYMBOL: A small round brass bell tied above the counter with red thread.
MESSAGE: Sharing the work can fix what rushing alone cannot.
PLOT: The baker knocks the bell with his spikes. He catches the clapper with an apron string, but the loose cord snags the loaf tray. The frog hooks the cord with a spoon, and the baker chooses to share the job. They serve together and turn the troublesome bell into a tiny serving cover.
SETUPS AND PAYOFFS:
1 > 4 | the apron string dangles behind the baker -> the helper catches the loose string and restores the tray to the counter
2 > 5 | the brass bell can come off its mount -> the bell becomes a tiny serving cover
GAGS:
1 | DOMINO the baker bumps the clapper with his spikes -> the little bell jangles -> the frog squishes both ears sideways
2 | MISDIRECT tying the clapper seems to work -> the red thread snags the tray's handle -> the loaf swings silently above the counter
3 | The baker and frog pause over the hanging tray.
4 | REVERSAL the baker lets the frog hook the red thread -> their gently lowered tray settles -> the frog catches the loaf on his foot
5 | CALLBACK the frog lifts the bell as a cover -> the loaf is revealed -> the clapper dings harmlessly against the napkin
CHAPTERS:
1 | Ring at the Counter | 3 | Try to deliver the loaf; the bell flicks toward the frog | afternoon | bakery counter beside the open window | OPENING
2 | The Silent Swing | 3 | Tie the clapper but hook the tray | afternoon | bakery counter beside the open window | ESCALATION
3 | The Pause | 3 | The apron string stretches and the baker admits he needs help | afternoon | bakery counter beside the open window | LOW POINT
4 | The Spoon Trick | 3 | Frog uses the spoon to save the hanging tray | afternoon | bakery counter beside the open window | PAYOFF
5 | Make a Cover | 3 | Bell serves as a cover instead of an alarm | afternoon | bakery counter beside the open window | ENDING
HANDOFFS:
1 > 2 | the bell swings over the baker | -> the baker ties the clapper with his apron string
2 > 3 | the red string suspends the tray -> the baker freezes beside the swaying loaf
3 > 4 | the baker offers the spoon to frog -> frog guides the spoon under the apron string
4 > 5 | the frog catches the loaf -> the baker takes down the brass bell to make a cover`;
const poses = [
 'The hedgehog carries a tray toward the window and his spikes tap the brass bell.',
 'The brass bell swings on its thread while the frog flattens both cheeks with his hands.',
 'The hedgehog drops the tray onto the tiled counter and grasps his dangling apron string.',
 'The hedgehog loops his apron string through the clapper until the brass bell is muted.',
 'The hanging apron string catches the handle of the tray and lifts the tray like a swing.',
 'The frog pushes the counter stool under the hanging tray but stops just short.',
 'The baker holds the hanging tray steady with one finger above the stool.',
 'The hedgehog looks at the tray, then takes his free hand away from the stool to reach the spoon.',
 'The hedgehog offers the spoon handle first to the frog.',
 'The frog guides the spoon under the taut apron string while the baker stabilizes the hanging tray.',
 'The frog turns the spoon sideways; the tray settles but the loaf slides neatly onto his foot.',
 'The frog lifts the loaf up to the tiled counter and the baker unhooks the brass bell.',
 'The baker lowers the brass bell over the loaf with a napkin wedged underneath.',
 'The frog brings the bell and napkin to the window; the customer touches its edge.',
 'The frog lifts the brass bell and the clapper dings against the napkin, revealing the loaf.'
];
function scene(n) {
  const gag = {2:'SCALE',5:'MISDIRECT',11:'REVERSAL',15:'CALLBACK'}[n];
  return [
    'SCENE '+n,'JOIN: NEW','TYPE: '+(gag?'GAG':n>=7&&n<=9?'REACTION':'SETUP'),'CAST: 1,2',
    'BECAUSE: '+(n===1?'OPENING':poses[n-2]),
    'LAUGH: '+(gag?gag+' | '+poses[n-1]:'NONE'),
    'FRAME: '+(n===1?'The hedgehog holds a tray by the counter, with the brass bell above the window.':poses[n-2]),
    'ACTION: '+poses[n-1],'END: '+poses[n-1],
    'POINT: '+poses[n-1],'SOUND: small room tones and an occasional soft creak'
  ].join('\n');
}
test('review-length story comedy produces 15 valid shots with linked chapters, real setups, physical stakes, and no obligatory chase', async () => {
  const calls = [];
  const writer = createWildWriter({delay: async()=>{}, ask:async (_m,prompt)=>{
    calls.push(prompt);
    const m=/Storyboard scenes (\d+)–(\d+)/.exec(prompt);
    return m ? Array.from({length:+m[2]-+m[1]+1},(_,i)=>scene(+m[1]+i)).join('\n') : outline.replace('baker | ->','baker ->');
  }});
  const r=await writer.write({ options:input });
  assert.equal(r.bible.storyKind,'story');
  assert.equal(r.scenes.length,15);
  assert.equal(calls.length,6,'one outline + five scene batches, no repair needed');
  assert.equal(r.bible.chapters[1].handoff.to,'the baker freezes beside the swaying loaf');
  assert.equal(r.scenes.filter(s=>!s.laugh || s.laugh==='NONE').length,11);
  assert.match(calls[2],/Scene 3 actually ended on/);
  assert.doesNotMatch(calls[0],/hero roasts a parade|at least 5 DIFFERENT species/);
  const jobs=T.buildJobs(input,r.bible,r.scenes,{storyId:'HH-the-bakery-bell'});
  const clips=jobs.filter(j=>j.phase==='clip');
  assert.equal(clips.length,15);
  assert.match(clips[10].prompt,/tray settles but the loaf slides neatly onto his foot/);
  assert.match(clips[10].prompt,/Do not improvise a second stunt/);
});
test('validation sends a repetitive shot or missing physical consequence to repair without penalizing a quiet setup', () => {
  const good=T.parseScenes(scene(3),input)[0];
  const result=T.checkScenes([good,{...good, number:4, point:''}],[3,4],input,{castIds:[1,2]});
  assert.deepEqual(result.bad,[4]);
  assert.ok(result.issues.some(x=>x.includes('repeats the action')));
  assert.ok(result.issues.some(x=>x.includes('missing POINT')));
  assert.throws(()=>T.parseBible(outline.replace(/HANDOFFS:[\s\S]+/,''),input),/HANDOFFS/);
});
