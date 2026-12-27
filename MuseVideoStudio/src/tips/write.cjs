// Tab «Mẹo vặt»: Muse (chat Muse trong app) tự chọn đề tài và tự viết kịch bản quay, từng bước nhỏ:
//   1. chọn đề tài + tiêu đề / mô tả / thẻ;
//   2. viết kịch bản quay mỗi lượt TIPS_PER_TURN mẹo (JSON), soát bằng chính bộ dựng hình, sai thì hỏi lại đúng mẹo đó.
// Có thể viết tiếp từ bản nháp đã lưu.
const { randomBytes } = require('node:crypto');
const { createMuseAsk, infra } = require('../muse-ask.cjs');
const { extractJson } = require('../life-plan.js');
const Plan = require('./plan.js');
const Kits = require('./kits.cjs');

const ATTEMPTS = 3, TIPS_PER_TURN = 2, MAX_SWAPS = 4;
const MIN_TIPS = 4, MAX_TIPS = 12, DEFAULT_TIPS = 8;

const clean = (v, max) => String(v == null ? '' : v).replace(/[*_`#]+/g, '').replace(/\s+/g, ' ').trim().slice(0, max);
const countOf = n => Math.max(MIN_TIPS, Math.min(MAX_TIPS, Math.round(Number(n)) || DEFAULT_TIPS));
const fixable = (message, fix = message) => Object.assign(Error(message), { fixable: true, fix });

const EXAMPLE = {"n": 1, "title": "Equal Strips Without Any Maths", "hook": "Splitting a board into three equal strips usually means fractions, mistakes and wasted wood.", "why": "A tilted ruler divides any width evenly, because the slant scales every mark by the same amount.", "need": ["Ruler", "Pencil", "Back saw"], "pieces": [{"id": "A", "wood": "pine", "length": 400, "width": 100, "thickness": 20}], "steps": [{"do": "measure", "on": "A", "from": [0.15, 0], "to": [0.316, 1], "text": "120 mm", "say": "Lay the ruler across the board and tilt it until zero and one hundred twenty touch the two edges. One twenty divides by three easily.", "label": "Tilt the ruler to 120"}, {"do": "mark", "on": "A", "at": [0.205, 0.333], "say": "Make a small tick at forty millimeters. That is exactly one third of the way across, whatever the width really is.", "label": "Tick at 40"}, {"do": "mark", "on": "A", "at": [0.261, 0.667], "say": "Then another tick at eighty. Now you have two thirds as well, and you never had to divide anything.", "label": "Tick at 80"}, {"do": "measure", "on": "A", "from": [0.65, 0], "to": [0.816, 1], "text": "120 mm", "say": "Slide further along the board and tilt the ruler to the same one hundred twenty again, edge to edge.", "label": "Same tilt further along"}, {"do": "mark", "on": "A", "at": [0.705, 0.333], "say": "Tick at forty once more. Two ticks at the same number give you one perfectly straight line.", "label": "Tick at 40 again"}, {"do": "mark", "on": "A", "at": [0.761, 0.667], "say": "And tick at eighty again, so both lines have a start and an end you can trust.", "label": "Tick at 80 again"}, {"do": "line", "on": "A", "from": [0.03, 0.667], "to": [0.97, 0.667], "say": "Join the eighty ticks with one long pencil line. That is the cut line for the first strip.", "label": "Join the 80 ticks"}, {"do": "xwaste", "on": "A", "area": [0, 0.667, 1, 1], "say": "Put a big X on the strip beyond the line, so the saw always stays on the right side of it.", "label": "X the strip"}, {"do": "saw", "on": "A", "from": [0, 0.667], "to": [1, 0.667], "say": "Saw along the line, slowly, letting the saw do the work. The strip comes away clean.", "label": "Saw off the strip"}, {"do": "check", "on": "A", "ok": true, "say": "One third, exactly, and the other line is already waiting for the next cut. No fractions, no maths.", "label": "Exactly one third"}]};

const tail = marker => [`End your reply with one more line containing only this word: MSDONE${marker}`, `MSEND${marker}`];

// Kho ý tưởng cho Muse: chỉ những mẹo mà khung hình 3D diễn được và làm được thật.
const IDEAS = [
  'find the exact centre of a round top with nothing but a square: corner on the rim, tick where both sides cross the edge, join the ticks, do it again a quarter turn on; the two lines cross dead centre (disc piece: mark, mark, line, mark, mark, line, mark, check)',
  'split a board into equal strips with no maths: tilt the ruler across the width until an easy number touches both edges (120 mm for 3 strips), tick at 40 and 80, repeat further along, join the ticks (measure on a slant, mark, mark, measure, mark, mark, line, line, check)',
  'a 45 degree cut line with no protractor: measure the same distance along the end and along the edge, join the two ticks, X the waste, saw (measure, mark, measure, mark, line, xwaste, saw, check)',
  'is the frame square? 3-4-5: tick 300 along one board, 400 along the other, the diagonal between the ticks must read exactly 500 (place, measure, mark, measure, mark, measure, check)',
  'cut a board to length with no tape at all: lay it where it goes, tick against the end, square a line, X the waste, saw (place, mark, line, xwaste, saw, place, check)',
  'a flush cross lap joint: mark both edges of one board onto the other, X the waste between the lines, chisel it out half the thickness, drop the board in flush (place, line, line, xwaste, chisel, place, check)',
  'stop a crack spreading with a bow-tie key: X the pocket across the crack, chisel it out, glue, set the key in (crack, xwaste, chisel, glue, place, check)',
  'a perfect corner from one board with a single 45 degree cut, then flip the offcut (line, xwaste, corner, glue, check)',
  'bend a straight board without steam: a row of saw slots halfway through and it curves (measure, line, kerf, bend, check)',
  'saw splinters the edge: tape over the cut line first, draw the line on the tape (tape, line, xwaste, saw, peel, check)',
  'screw spins in a stripped hole: glued toothpicks make the thread bite again (screw, check false, unscrew, toothpick, screw, check)'
];

function topicsInstruction({ count, avoid = [], note = '', marker, fix = '', genre = 'wood' }) {
  const g = Kits.genreOf(genre), G = Kits.GENRES[g], kits = Kits.kitsOf(g);
  if (!G.freeform) return [   // thể loại chỉ có cảnh làm sẵn: Muse chọn thứ tự, đặt tên, viết mở bài
    `You write an English YouTube channel of ${G.channel}.`,
    `This video has exactly ${kits.length} tricks, one for each of these ready-made 3D scenes (the app animates each one exactly):`,
    ...kits.map(k => `- "${k.id}": ${k.shows}`),
    'Give each a catchy title in your own words and order them so the video is hard to leave: the most surprising one first, the most satisfying one last.',
    ...(note ? [`The channel owner asks for: ${clean(note, 300)}`] : []),
    ...(avoid.length ? [`Titles of earlier videos, use new wording: ${avoid.slice(-60).join(' | ')}`] : []),
    ...(fix ? [`Your previous reply could not be used: ${fix}`] : []),
    'Do not ask me to confirm anything and do not ask any question: write the whole answer now, in this one reply.',
    'Reply with ONE JSON object only, no other text:',
    `{"title":"video title that makes people curious, at most 80 characters","intro":"1-2 spoken sentences that hook the viewer with the most painful problem","outro":"1 spoken sentence that asks the viewer a question","description":"3-5 sentences for the YouTube description","hashtags":["${G.tag}"],"keywords":["10 to 20 search tags"],"topics":[{"title":"at most 48 characters","idea":"2 sentences: the problem, then the trick","kit":"its scene id"}]}`,
    ...tail(marker)
  ].join('\n');
  return [
    'You write an English YouTube channel of clever woodworking bench tricks, filmed as slow 3D close-ups of two hands with a pencil, square, ruler, saw and chisel.',
    `Choose ${count} different tricks. Each one must be a clever measuring, marking, cutting or joint trick that looks like magic the first time you see it (a geometry shortcut, a layout trick, a one-cut joint, a flush joint), or a surprising cheap fix for an annoying problem. Every trick must be useful at a real bench, and the viewer must be able to copy it step by step.`,
    'Most tricks should be layout and joinery tricks (centre finding, equal spacing, angles without a protractor, checking square, flush joints); at most a third may be problem-and-fix tricks.',
    'BANNED because they are too obvious to be a trick: "measure twice, cut once", sawing on the waste side as the whole trick, sanding with the grain, basic clamping, testing a try square.',
    'Only tricks that really work and are safe. Search the web if you can, especially for tricks carpenters are surprised by.',
    'Order them so the video is hard to leave: the most surprising one first, the most satisfying one last, never two similar tricks in a row.',
    'Each trick is animated as a 3D scene of two hands on a workbench with 1-3 flat boards or discs.',
    'Only these things exist in the scene: pencil, try square, ruler, compass, back saw, chisel and hammer, drill and driver, nails, screws, wood glue, sanding block, clamp, string with two pins, blue masking tape, toothpicks, a rubber band, table salt, a clothes peg, a bar of soap. No power saw, router, lathe, plane, coins, bottles, metal parts, paint or finishes.',
    'READY-MADE SCENES: these tricks have a real setting (a wall with a boxed-in pipe, a green cutting mat) and an exact finished result, so they look best. Use every one that fits this video, once each, and give that topic "kit" with its id:',
    ...kits.map(k => `- "${k.id}": ${k.shows}`),
    'Other proven ideas you may use and build on (mix them with your own, do not repeat one):',
    ...IDEAS.map(t => `- ${t}`),
    ...(note ? [`The channel owner asks for: ${clean(note, 300)}`] : []),
    ...(avoid.length ? [`Already used in earlier videos, do NOT repeat: ${avoid.slice(-60).join(' | ')}`] : []),
    ...(fix ? [`Your previous reply could not be used: ${fix}`] : []),
    'Do not ask me to confirm anything and do not ask any question: write the whole answer now, in this one reply.',
    'Reply with ONE JSON object only, no other text:',
    '{"title":"video title that makes people curious, at most 80 characters","intro":"1-2 spoken sentences that hook the viewer with the most painful problem","outro":"1 spoken sentence that asks the viewer a question","description":"3-5 sentences for the YouTube description","hashtags":["#woodworking"],"keywords":["10 to 20 search tags"],"topics":[{"title":"at most 48 characters, names the problem or the surprise","idea":"2 sentences: the problem, then what the hands do to fix it","kit":"only for a ready-made scene: its id"}]}',
    ...tail(marker)
  ].join('\n');
}

function kitPart(topics) {
  const used = Kits.KITS.filter(k => topics.some(t => t.kit === k.id));
  if (!used.length) return [];
  return [
    'TRICKS WITH A READY-MADE SCENE (' + topics.filter(t => t.kit).map(t => t.n).join(', ') + '): the app builds the scene, the pieces and every hand movement itself. Do NOT write "pieces" or "steps" for them. Write {"n":…,"kit":"id","title":"…","hook":"…","why":"…","need":["…"],"numbers":{…},"say":["…"]}.',
    '"numbers": the sizes in mm, inside the given ranges; change them from the defaults so each video is new, and every number you say must match them (say centimeters or inches, rounded).',
    '"say": exactly one entry per beat, in the beat order below. Each entry is 1 to 3 spoken sentences (15 to 40 words) that say what the hands do in that beat and why, slowly, like showing an apprentice. Do not say "step one" or any step number, the screen shows it. The last entry celebrates the result.',
    '"hook": 1 or 2 spoken sentences that make the viewer feel the problem. "why": one or two sentences on why it works.',
    Kits.describe(used.map(k => k.id)),
    ''
  ];
}

function tipsInstruction({ topics, marker, fix = '' }) {
  const own = topics.filter(t => !t.kit);
  return [
    'Write the shooting script for these tricks of our video:',
    ...topics.map(t => `${t.n}. ${t.title} — ${t.idea}${t.kit ? ` (ready-made scene "${t.kit}")` : ''}`),
    '',
    ...kitPart(topics),
    ...(own.length ? [`TRICKS YOU BUILD YOURSELF (${own.map(t => t.n).join(', ')}):`, ...ownRules()] : []),
    ...(fix ? ['', `Your previous reply could not be used, fix these problems: ${fix}`] : []),
    'Do not ask me to confirm anything and do not ask any question: write the whole answer now, in this one reply.',
    'Reply with ONE JSON object only, no other text: {"tips":[ ... ]}',
    ...tail(marker)
  ].join('\n');
}

function ownRules() {
  return [
    'The video is a 3D animation of hands working on a workbench, seen from above at an angle. Every step is animated exactly from your data, so the numbers must be right.',
    'STORY of every trick: do it slowly, one action per step, the way a carpenter shows an apprentice: the hand ticks with the pencil, draws the lines, puts a big X on every part that will be cut or chiselled away (always before the cut), then cuts or fits, and the last step is a check with "ok": true that proves it worked. Only a problem-and-fix trick first shows the problem (a check with "ok": false). When the trick draws a cut line, finish it in the same trick: X the waste, then saw or chisel it, so the viewer sees the finished result.',
    'COORDINATES: a board is seen flat from above. x = fraction along its length (0 = left end, 1 = right end). y = fraction across its width (0 = edge nearest the viewer, 1 = far edge).',
    'PIECES: 1 to 3 per trick, e.g. {"id":"A","wood":"pine","length":400,"width":110,"thickness":22}. wood: pine, oak, walnut, maple, cherry or plywood. length 150-600 mm, width 40-200 mm, thickness 10-45 mm. A round piece is {"id":"A","shape":"disc","wood":"oak","length":240,"thickness":20}. A is on the bench; B and C wait beside it until a "place" step moves them.',
    'STEPS: 5 to 10 per trick, in real working order. Every step is {"do":...,"on":"A","say":"...","label":"..."} plus these fields:',
    '- screw, nail: "at":[x,y]',
    '- drill: "at", "d": hole size in mm',
    '- saw (cuts along from-to, the part with the X falls away; run the line across the whole piece; put xwaste before it): "from", "to"',
    '- xwaste (big X on the part to throw away, or on wood to remove): "area":[x1,y1,x2,y2]',
    '- tape (lays blue masking tape along a line): "from", "to"',
    '- peel (pulls the tape off again, needs an earlier tape step): no extra field',
    '- rubberband (lays a wide rubber band over the head of the screw at "at", needs that screw first): "at"',
    '- unscrew (backs the screw at "at" out again, needs that screw first): "at"',
    '- toothpick (pushes glued toothpicks into the hole at "at" and snaps them off): "at"',
    '- salt (sprinkles salt on the glue): "area"',
    '- soap (rubs a screw on a bar of soap; follow with "screw" at the same "at"): "at"',
    '- peg (holds a nail upright with a clothes peg; follow with "nail" at the same "at"): "at"',
    '- blunt (stands a nail upside down and taps its point flat; follow with "nail"): "at" (a free spot)',
    '- crack (the wood splits from "at" to the nearest end; use x near 0.9 after a nail or screw there): "at"',
    '- kerf (saws a row of slots part of the way through, so the board can bend; board about 420 x 90 x 20): "area":[x1,0,x2,1], at least 70 mm long, inside x 0.15-0.85',
    '- bend (bends the board at the slots, needs kerf): "angle": 30 to 110 degrees',
    '- corner (ONE 45 degree saw cut at x, then the right part flips over and makes a 90 degree corner; board length at least 4 times its width, no other cut on it): "at":[x,0.5] with x near 0.5',
    '- glue (zigzag): "area"',
    '- clamp: "at"',
    '- place (piece moves onto the piece in "on"): "piece":"B", "at":[x,y] on "on" where the centre of B lands, "angle": degrees against A',
    '- chisel (cuts a pocket): "area", "depth": 0.1 to 0.9 of the thickness',
    '- sand: whole top face, no extra field',
    '- flip (turns "piece" over; never saw or chisel a flipped piece): "piece":"A"',
    '- mark (pencil dot): "at"',
    '- line, measure, string: "from", "to" (measure also "text":"250 mm"; string is stretched between two pins)',
    '- circle (compass): "at", "r": radius in mm',
    '- check (the result): "ok": true for a green tick, false for a red cross on the problem',
    'Every trick ends with a check step. Keep every point inside the wood.',
    '"say": two short spoken sentences (18 to 30 words): first what the hands do, with the numbers, then why it matters; lively plain English, no numbering, no emoji. "label": at most 36 characters.',
    'Each trick also has "n" (its number above), "title", "hook" (one spoken sentence that makes the viewer feel the problem), "why" (one short spoken sentence on why it works) and "need" (up to 4 short tool names).',
    'Example of one trick:',
    JSON.stringify(EXAMPLE)
  ];
}

function parseTopics(reply, { count, avoid = [], genre = 'wood' }) {
  const kitIds = Kits.kitsOf(genre).map(k => k.id), onlyKits = !Kits.GENRES[Kits.genreOf(genre)].freeform;
  if (onlyKits) count = Math.min(count, kitIds.length);
  const raw = extractJson(reply);
  const used = new Set(avoid.map(t => clean(t, 64).toLowerCase()));
  const topics = [];
  for (const t of Array.isArray(raw.topics) ? raw.topics : []) {
    const title = clean(t && t.title, 64), idea = clean(t && t.idea, 320);
    if (!title || !idea || used.has(title.toLowerCase())) continue;
    used.add(title.toLowerCase());
    const kit = kitIds.includes(String(t.kit || '').trim()) && !topics.some(q => q.kit === String(t.kit).trim()) ? String(t.kit).trim() : '';
    if (onlyKits && !kit) continue;
    topics.push({ n: topics.length + 1, title, idea, ...(kit ? { kit } : {}) });
    if (topics.length === count) break;
  }
  if (topics.length < Math.min(count, Math.max(onlyKits ? count : MIN_TIPS, count - 2))) throw fixable(`Muse mới đưa ${topics.length}/${count} đề tài.`, `"topics" had only ${topics.length} new usable items, give ${count} new ones, each with "title" and "idea".`);
  return {
    title: clean(raw.title, 90), intro: clean(raw.intro, 360), outro: clean(raw.outro, 300),
    description: String(raw.description || '').replace(/[*_`]+/g, '').trim().slice(0, 1600),
    hashtags: (Array.isArray(raw.hashtags) ? raw.hashtags : []).map(h => clean(h, 30).replace(/\s+/g, '')).filter(Boolean),
    keywords: (Array.isArray(raw.keywords) ? raw.keywords : []).map(k => clean(k, 40)).filter(Boolean).slice(0, 25),
    topics
  };
}

// Một mẹo thô → mẹo đã soát, hoặc ném lỗi nói rõ sai gì. strict: bước hỏng nào cũng tính là lỗi.
function checkTip(raw, { strict = true } = {}) {
  const script = Plan.normalizeScript({ tips: [raw] });
  const tip = script.tips[0], problems = [...script.problems];
  let states;
  try { states = Plan.statesOf(tip); } catch (e) { throw fixable(`"${tip.title}" could not be built: ${e.message}`); }
  tip.steps.forEach((step, i) => {
    if (step.do !== 'saw') return;
    const before = states[i], after = states[i + 1];
    const off = s => Plan.pieceOf(s, step.on).off.length;
    if (off(after) === off(before)) problems.push(`"${tip.title}": the saw line from ${JSON.stringify(step.from)} to ${JSON.stringify(step.to)} does not cut anything off, run it across the whole piece away from the ends`);
  });
  if (tip.steps.filter(s => s.say).length < 3) problems.push(`"${tip.title}": needs at least 3 steps with "say"`);
  if (problems.length && strict) throw fixable(problems.join('; '));
  return tip;
}

// Trả về { tips: Map(n → mẹo), errors: [chuỗi] } cho các đề tài của lượt này.
function parseTips(reply, topics, { strict = true } = {}) {
  const raw = extractJson(reply);
  const list = Array.isArray(raw.tips) ? raw.tips : [];
  const tips = new Map(), errors = [];
  topics.forEach((topic, i) => {
    const one = list.find(t => Number(t && t.n) === topic.n) || (list.some(t => Number(t && t.n)) ? null : list[i]);
    if (!one) { errors.push(`trick ${topic.n} "${topic.title}" is missing`); return; }
    try { tips.set(topic.n, checkTip(one, { strict })); }
    catch (e) { if (!e.fixable) throw e; errors.push(`trick ${topic.n}: ${e.fix}`); }
  });
  return { tips, errors };
}

// Ghép đề tài + các mẹo đã viết thành kịch bản hoàn chỉnh.
function assemble(outline, tips, genre = 'wood') {
  const G = Kits.GENRES[Kits.genreOf(genre)];
  const list = outline.topics.map(t => tips.get(t.n)).filter(Boolean);
  if (list.length < Math.min(MIN_TIPS, outline.topics.length)) throw Error(`Mới viết được ${list.length} mẹo, cần ít nhất ${MIN_TIPS}. Bấm lại để Muse viết tiếp.`);
  const script = {
    title: outline.title || `${list.length} ${G.name[0].toUpperCase() + G.name.slice(1)} Tricks That Actually Work`, genre: Kits.genreOf(genre), endLine: G.end,
    intro: outline.intro || 'These simple tricks fix the most annoying problems in any workshop.',
    outro: outline.outro || 'Which trick will you try first? Tell us in the comments.',
    description: outline.description, hashtags: outline.hashtags, keywords: outline.keywords, tips: list
  };
  const tags = (script.hashtags || []).map(h => '#' + h.replace(/#/g, '')).filter(h => h.length > 1).slice(0, 8);
  script.hashtags = tags.length ? tags : [G.tag, '#diy', '#tips'];
  return script;
}

function createTipsWriter({ dom, openMuse, getMuse, getSettings, delay, notify = () => {}, isBusy = () => false, leaseAccount = null, ensureAllowed = async () => {}, timing = {}, ask: askOverride = null }) {
  const state = { busy: false, progress: '', error: '', done: 0, total: 0 };
  let controller = null;
  const say = progress => { state.progress = progress; notify(); };
  const status = () => ({ ...state });
  const driver = askOverride ? null : createMuseAsk({ dom, getSettings, delay, say: (...a) => say(...a), timing });
  const ask = askOverride || driver.ask;
  const check = signal => { if (signal.aborted) throw Object.assign(Error('Đã dừng.'), { name: 'AbortError' }); };
  const newMarker = () => randomBytes(3).toString('hex');

  async function openAccount(lease, signal) {
    if (askOverride) return null;
    const account = lease ? lease.index : 0;
    say(account ? `Đang mở Muse (tài khoản ${account + 1})…` : 'Đang mở Muse…');
    await openMuse(account);
    check(signal);
    const muse = getMuse(account);
    if (!muse) throw infra(`Chưa mở được Muse tài khoản ${account + 1}.`);
    return muse;
  }
  // Hỏi Muse trên tài khoản đang thuê; tài khoản không vào được chat thì nhả ra, thuê tài khoản khác rồi hỏi lại.
  async function onAccount(h, signal, instruction, marker, label) {
    for (let swaps = 0, retried = false; ; ) {
      check(signal);
      try {
        if (!h.opened) { h.muse = await openAccount(h.lease, signal); h.opened = true; }
        const reply = await ask(h.muse, instruction, marker, signal, label);
        h.lease?.good?.();
        return reply;
      } catch (e) {
        if (e.noComposer && h.lease?.fail && swaps < MAX_SWAPS) {
          const old = h.lease; old.fail(); h.lease = null; h.opened = false; swaps++;
          h.lease = leaseAccount('tips');
          if (!h.lease) throw infra('Tài khoản Muse vừa dùng không vào được chat và không còn tài khoản nào khác rảnh. Đăng nhập thêm một tài khoản Muse rồi bấm lại.');
          say(`Tài khoản ${old.index + 1} không vào được chat Muse, chuyển sang tài khoản ${h.lease.index + 1}…`);
          continue;
        }
        if (!e.infra || e.noComposer || retried) throw e;
        retried = true;
        await delay(2000);
      }
    }
  }

  // options = { count, note, avoid }; resume = { outline, tips:[[n, tip]] }; onDraft(draft) lưu nháp sau mỗi lượt.
  async function write({ options = {}, resume = null, onDraft = () => {}, signal: outer = null } = {}) {
    if (state.busy) throw Error('Muse đang viết kịch bản mẹo. Chờ xong hoặc bấm Dừng.');
    const genre = Kits.genreOf(options.genre), count = Kits.GENRES[genre].freeform ? countOf(options.count) : Kits.kitsOf(genre).length, avoid = (options.avoid || []).map(String).filter(Boolean);
    controller = new AbortController();
    const signal = controller.signal;
    const stop = () => controller.abort();
    outer?.addEventListener('abort', stop, { once: true });
    Object.assign(state, { busy: true, error: '', done: 0, total: count, progress: 'Đang chuẩn bị Muse…' });
    notify();
    const h = { lease: null, muse: null, opened: false };
    try {
      await ensureAllowed();
      if (leaseAccount) {
        h.lease = leaseAccount('tips');
        if (!h.lease) throw Error('Mọi tài khoản Muse đang mở đều bận. Chờ xong hoặc đăng nhập thêm một tài khoản Muse khác rồi thử lại.');
      } else if (isBusy()) throw Error('Dừng hàng đợi và các thao tác trình duyệt trước khi nhờ Muse viết kịch bản.');

      let outline = resume?.outline?.topics?.length ? resume.outline : null;
      const tips = new Map(outline && Array.isArray(resume.tips) ? resume.tips : []);
      if (!outline) {
        let fix = '', last = null;
        for (let attempt = 0; attempt < ATTEMPTS && !outline; attempt++) {
          const marker = newMarker();
          const reply = await onAccount(h, signal, topicsInstruction({ count, avoid, note: options.note, marker, fix, genre }), marker, 'Muse đang tìm đề tài mẹo');
          try { outline = parseTopics(reply, { count, avoid, genre }); }
          catch (e) { if (!e.fixable) throw e; last = e; fix = e.fix; }
        }
        if (!outline) throw last || Error('Muse chưa chọn được đề tài. Bấm lại.');
        onDraft({ outline, tips: [] });
      }
      state.total = outline.topics.length;
      const draft = () => ({ outline, tips: [...tips.entries()] });
      const batches = [];
      const todo = outline.topics.filter(t => !tips.has(t.n));
      for (let i = 0; i < todo.length; i += TIPS_PER_TURN) batches.push(todo.slice(i, i + TIPS_PER_TURN));
      for (const batch of batches) {
        let want = batch, fix = '';
        for (let attempt = 0; attempt < ATTEMPTS && want.length; attempt++) {
          state.done = tips.size;
          const marker = newMarker();
          const label = `Muse đang viết mẹo ${want.map(t => t.n).join(', ')}/${outline.topics.length}`;
          say(`${label}…`);
          const reply = await onAccount(h, signal, tipsInstruction({ topics: want, marker, fix }), marker, label);
          let result;
          // Lượt cuối: bỏ bước hỏng, giữ mẹo nếu phần còn lại vẫn dựng được.
          try { result = parseTips(reply, want, { strict: attempt < ATTEMPTS - 1 }); }
          catch (e) { if (!e.fixable) throw e; fix = e.fix; continue; }
          for (const [n, tip] of result.tips) tips.set(n, tip);
          want = want.filter(t => !tips.has(t.n));
          fix = result.errors.join(' | ').slice(0, 1500);
          onDraft(draft());
        }
        state.done = tips.size;
        notify();
      }
      const script = assemble(outline, tips, genre);
      say(`Muse đã viết xong ${script.tips.length} mẹo`);
      return { script };
    } catch (error) {
      state.error = error.name === 'AbortError' ? '' : String(error.message);
      if (error.noComposer) h.lease?.fail?.();
      throw error;
    } finally {
      outer?.removeEventListener('abort', stop);
      state.busy = false; controller = null;
      h.lease?.release();
      notify();
    }
  }

  const cancel = () => controller?.abort();
  return { write, cancel, status, get busy() { return state.busy; } };
}

module.exports = { createTipsWriter, EXAMPLE, IDEAS, topicsInstruction, tipsInstruction, parseTopics, parseTips, checkTip, assemble, countOf, DEFAULT_TIPS, MIN_TIPS, MAX_TIPS };
