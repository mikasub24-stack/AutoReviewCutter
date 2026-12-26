// Tab «Mẹo vặt»: Muse (chat Muse trong app) tự chọn đề tài và tự viết kịch bản quay, từng bước nhỏ:
//   1. chọn đề tài + tiêu đề / mô tả / thẻ;
//   2. viết kịch bản quay mỗi lượt TIPS_PER_TURN mẹo (JSON), soát bằng chính bộ dựng hình, sai thì hỏi lại đúng mẹo đó.
// Có thể viết tiếp từ bản nháp đã lưu.
const { randomBytes } = require('node:crypto');
const { createMuseAsk, infra } = require('../muse-ask.cjs');
const { extractJson } = require('../life-plan.js');
const Plan = require('./plan.js');

const ATTEMPTS = 3, TIPS_PER_TURN = 2, MAX_SWAPS = 4;
const MIN_TIPS = 4, MAX_TIPS = 16, DEFAULT_TIPS = 11;

const clean = (v, max) => String(v == null ? '' : v).replace(/[*_`#]+/g, '').replace(/\s+/g, ' ').trim().slice(0, max);
const countOf = n => Math.max(MIN_TIPS, Math.min(MAX_TIPS, Math.round(Number(n)) || DEFAULT_TIPS));
const fixable = (message, fix = message) => Object.assign(Error(message), { fixable: true, fix });

const EXAMPLE = {
  n: 1, title: 'Screw Spins Forever? Fix It', hook: 'Your screw just spins and the door keeps sagging. Do not buy a bigger one.',
  why: 'The glued toothpicks put fresh wood back, so the thread has something to bite.', need: ['Toothpicks', 'Wood glue', 'Driver'],
  pieces: [{ id: 'A', wood: 'pine', length: 320, width: 90, thickness: 24 }],
  steps: [
    { do: 'screw', on: 'A', at: [0.5, 0.5], say: 'This screw turns and turns, but it never gets tight.', label: 'It never gets tight' },
    { do: 'check', on: 'A', ok: false, say: 'The thread has chewed the wood away inside the hole.', label: 'Stripped hole' },
    { do: 'unscrew', on: 'A', at: [0.5, 0.5], say: 'Back the screw all the way out of the loose hole.', label: 'Take it out' },
    { do: 'toothpick', on: 'A', at: [0.5, 0.5], say: 'Dip a few toothpicks in glue, push them in, and snap them off flush.', label: 'Pack the hole' },
    { do: 'screw', on: 'A', at: [0.5, 0.5], say: 'Drive the same screw back in and feel it grab hard.', label: 'Drive it again' },
    { do: 'check', on: 'A', ok: true, say: 'Rock solid, with the screw you already had.', label: 'Rock solid' }
  ]
};

const tail = marker => [`End your reply with one more line containing only this word: MSDONE${marker}`, `MSEND${marker}`];

// Kho ý tưởng cho Muse: chỉ những mẹo mà khung hình 3D diễn được và làm được thật.
const IDEAS = [
  'stripped screw head: lay a wide rubber band over it, then back it out (screw, check false, rubberband, unscrew)',
  'screw spins in a stripped hole: glued toothpicks make the thread bite again (screw, check false, unscrew, toothpick, screw)',
  'saw splinters the edge: tape over the cut line first (tape, saw, peel)',
  'glued boards skate around under the clamp: a pinch of salt on the glue (glue, salt, place, clamp)',
  'glue squeeze-out ruins the surface: tape beside the joint, peel it after (tape, glue, place, peel)',
  'hammering your fingers on a tiny nail: hold the nail with a clothes peg (peg, nail)',
  'a nail splits the end of a board: tap the point flat first (nail near the end, crack, check false, then blunt, nail on the other end)',
  'screw is very hard to drive: rub the thread on a bar of soap (soap, screw)',
  'bend a straight board without steam: saw a row of slots halfway and it curves (kerf, bend)',
  'a perfect corner from one board with a single 45 degree cut, then flip the offcut (corner)'
];

function topicsInstruction({ count, avoid = [], note = '', marker, fix = '' }) {
  return [
    'You write an English YouTube channel of clever woodworking tricks. Viewers stay only when a trick solves a real, annoying problem in a way they did NOT expect.',
    `Choose ${count} different tricks. Each one must be: a painful problem (something breaks, splits, slips, hurts or looks ugly), then a surprising cheap fix, then visible proof that it worked.`,
    'Also welcome: satisfying transformations where one simple cut or action makes a shape nobody expects.',
    'BANNED because everyone knows them: measuring or marking tips, drawing a square line, marking the waste side, finding a centre with diagonals, testing a try square, using a compass, basic clamping, sanding with the grain.',
    'Only tricks that really work and are safe. Search the web if you can, especially for tricks carpenters are surprised by.',
    'Order them so the video is hard to leave: the most surprising one first, the most satisfying one last, never two similar tricks in a row.',
    'Each trick is animated as a 3D scene of two hands on a workbench with 1-3 flat boards or discs.',
    'Only these things exist in the scene: pencil, try square, ruler, compass, back saw, chisel and hammer, drill and driver, nails, screws, wood glue, sanding block, clamp, string with two pins, blue masking tape, toothpicks, a rubber band, table salt, a clothes peg, a bar of soap. No power saw, router, lathe, plane, coins, bottles, metal parts, paint or finishes.',
    'Proven ideas you may use and build on (mix them with your own, do not repeat one):',
    ...IDEAS.map(t => `- ${t}`),
    ...(note ? [`The channel owner asks for: ${clean(note, 300)}`] : []),
    ...(avoid.length ? [`Already used in earlier videos, do NOT repeat: ${avoid.slice(-60).join(' | ')}`] : []),
    ...(fix ? [`Your previous reply could not be used: ${fix}`] : []),
    'Reply with ONE JSON object only, no other text:',
    '{"title":"video title that makes people curious, at most 80 characters","intro":"1-2 spoken sentences that hook the viewer with the most painful problem","outro":"1 spoken sentence that asks the viewer a question","description":"3-5 sentences for the YouTube description","hashtags":["#woodworking"],"keywords":["10 to 20 search tags"],"topics":[{"title":"at most 48 characters, names the problem or the surprise","idea":"2 sentences: the problem, then what the hands do to fix it"}]}',
    ...tail(marker)
  ].join('\n');
}

function tipsInstruction({ topics, marker, fix = '' }) {
  return [
    'Write the shooting script for these woodworking tricks of our video:',
    ...topics.map(t => `${t.n}. ${t.title} — ${t.idea}`),
    '',
    'The video is a 3D animation of hands working on a workbench, seen from above at an angle. Every step is animated exactly from your data, so the numbers must be right.',
    'STORY of every trick: first show the problem happening (a few quick steps and a check with "ok": false), then the surprising fix done slowly, then a check with "ok": true that proves it. When there is nothing to break (a satisfying shape), go straight to the action and end with the proof.',
    'COORDINATES: a board is seen flat from above. x = fraction along its length (0 = left end, 1 = right end). y = fraction across its width (0 = edge nearest the viewer, 1 = far edge).',
    'PIECES: 1 to 3 per trick, e.g. {"id":"A","wood":"pine","length":400,"width":110,"thickness":22}. wood: pine, oak, walnut, maple, cherry or plywood. length 150-600 mm, width 40-200 mm, thickness 10-45 mm. A round piece is {"id":"A","shape":"disc","wood":"oak","length":240,"thickness":20}. A is on the bench; B and C wait beside it until a "place" step moves them.',
    'STEPS: 3 to 7 per trick, in real working order. Every step is {"do":...,"on":"A","say":"...","label":"..."} plus these fields:',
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
    '"say": one or two short spoken sentences (10 to 26 words), lively plain English, say what the hands do and why it matters now, no numbering, no emoji. "label": at most 36 characters.',
    'Each trick also has "n" (its number above), "title", "hook" (one spoken sentence that makes the viewer feel the problem), "why" (one short spoken sentence on why it works) and "need" (up to 4 short tool names).',
    'Example of one trick:',
    JSON.stringify(EXAMPLE),
    ...(fix ? ['', `Your previous reply could not be used, fix these problems: ${fix}`] : []),
    'Reply with ONE JSON object only, no other text: {"tips":[ ... ]}',
    ...tail(marker)
  ].join('\n');
}

function parseTopics(reply, { count, avoid = [] }) {
  const raw = extractJson(reply);
  const used = new Set(avoid.map(t => clean(t, 64).toLowerCase()));
  const topics = [];
  for (const t of Array.isArray(raw.topics) ? raw.topics : []) {
    const title = clean(t && t.title, 64), idea = clean(t && t.idea, 320);
    if (!title || !idea || used.has(title.toLowerCase())) continue;
    used.add(title.toLowerCase());
    topics.push({ n: topics.length + 1, title, idea });
    if (topics.length === count) break;
  }
  if (topics.length < Math.min(count, Math.max(MIN_TIPS, count - 2))) throw fixable(`Muse mới đưa ${topics.length}/${count} đề tài.`, `"topics" had only ${topics.length} new usable items, give ${count} new ones, each with "title" and "idea".`);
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
function assemble(outline, tips) {
  const list = outline.topics.map(t => tips.get(t.n)).filter(Boolean);
  if (list.length < MIN_TIPS) throw Error(`Mới viết được ${list.length} mẹo, cần ít nhất ${MIN_TIPS}. Bấm lại để Muse viết tiếp.`);
  const script = {
    title: outline.title || `${list.length} Woodworking Tricks That Actually Work`,
    intro: outline.intro || 'These simple tricks fix the most annoying problems in any workshop.',
    outro: outline.outro || 'Which trick will you try first? Tell us in the comments.',
    description: outline.description, hashtags: outline.hashtags, keywords: outline.keywords, tips: list
  };
  const tags = (script.hashtags || []).map(h => '#' + h.replace(/#/g, '')).filter(h => h.length > 1).slice(0, 8);
  script.hashtags = tags.length ? tags : ['#woodworking', '#diy', '#tips'];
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
    const count = countOf(options.count), avoid = (options.avoid || []).map(String).filter(Boolean);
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
          const reply = await onAccount(h, signal, topicsInstruction({ count, avoid, note: options.note, marker, fix }), marker, 'Muse đang tìm đề tài mẹo');
          try { outline = parseTopics(reply, { count, avoid }); }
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
      const script = assemble(outline, tips);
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
