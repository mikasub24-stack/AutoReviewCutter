/* Chế độ «Hoạt hình hài vui» của tab «Động vật hoang dã»: gõ ý tưởng + nhân vật → Muse viết kịch bản PHIM HOẠT HÌNH 3D HÀI KHÔNG LỜI
   (hồ sơ phim + dàn ý chương + từng cảnh, mỗi cảnh có sẵn các điểm hiệu ứng âm thanh / tiếng cười theo giây)
   → hàng đợi ảnh mốc và clip LIỀN MẠCH (khung cuối clip trước là khung đầu clip sau) → dựng MP4 có nhạc nền + hiệu ứng + tiếng cười.
   File này chỉ chứa luật / mẫu chạy trên máy (không gọi mô hình nào) và có CÙNG giao diện hàm với wild-plan.js để dùng chung bộ viết kịch bản và hàng đợi.
   Lời nhắc gửi Muse và kịch bản Muse trả lời đều bằng TIẾNG ANH (giao diện app vẫn tiếng Việt); prompt hình / clip gửi Muse cũng bằng tiếng Anh. */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.toonPlan = factory();
})(typeof window !== 'undefined' ? window : globalThis, function () {
  'use strict';
  const GENRE = 'toon';
  const KIND = 'wild';                 // dùng chung hàng đợi, thư mục việc và bộ viết kịch bản với «Động vật hoang dã»
  const ASPECTS = ['16:9', '9:16'];
  const MINUTES = [7, 8, 9, 10];
  const WORLD_MINUTES = [8, 9, 10, 11, 12, 13, 14, 15];
  const WORLD_PROFILES = ['comedy', 'fairytale', 'fable'];
  const WORLD_BRIEF = {
    comedy: 'A new Western European castle comedy with exactly two human adults: an expressive round chef and a tall deadpan butler. Both have unmistakably human faces. No animal heads, ears, tails or anthropomorphic substitutions. Pick a fresh goal and prop. The plan must leave the kitchen for other readable locations, and the funny reversals must change what happens next.',
    fairytale: 'A classic international fairy tale, not a kitchen comedy. If the filmmaker names a tale, preserve its recognizable characters, turning points and ending (for Snow White and the Seven Dwarfs: the queen and mirror, the forest refuge with exactly seven dwarfs as a group, the disguised visitor and apple, and the resolution). If unnamed, choose a suitable traditional fairy tale or invent a fresh one in that tradition. Invent all costumes and character designs; never imitate a modern adaptation. Make danger, choices, and tenderness visible without dialogue.',
    fable: 'An international fable or original fable in that tradition, with a practical life lesson shown through a choice and its consequence, not preached. If named, honor the recognizable core: in The Fox and the Crow, the crow holds the food, the fox flatters the crow into opening its beak, the food falls, and the crow learns the cost of vanity. Choose characters appropriate to the fable, including animals where appropriate. Do not insert a chef or butler, force slapstick, repeat the trick with filler, or paste the moral on the screen.'
  };
  const dramaticWorld = c => c.international && c.internationalProfile !== 'comedy';
  const animalDisguise = /\b(?:anthropomorphic|animal[- ]headed|fox[- ]headed|wolf[- ]headed|fox ears|fox tail|fox muzzle|fox snout|wolf muzzle|furry muzzle)\b/i;
  const adultHuman = /\bhuman(?:[- ]adult)?\b/i;
  const placeName = row => { const value=String(row?.place||''); return value.includes(':') ? norm(value.split(':',1)[0]).trim() : norm(value).split(/\s+/).slice(0,3).join(' '); };
  const SECONDS = 8;                   // mỗi clip 8 giây (Muse tối đa 10 giây)
  // Nhịp «nhanh» kiểu video viral: mỗi cảnh 4 giây, phim 8–10 phút (120–150 cảnh: gấp đôi số clip của nhịp thường nên tạo clip lâu hơn).
  const PACES = ['normal', 'fast'];
  const PACE_SECONDS = { normal: 8, fast: 4 };
  const PACE_MINUTES = { normal: MINUTES, fast: [8, 9, 10] };
  const MINUTES_FAST = PACE_MINUTES.fast;
  const MAX_CHAIN_SATIRE = 5;          // «Cà khịa – rượt đuổi» là một chuỗi nhân quả liên hoàn: phải nối liền dài hơn (tối đa 4 cảnh nối liền, rồi mới cắt) nên cho phép chuỗi dài hơn các kiểu truyện khác
  const MAX_CHAIN = 3;                 // phim 3D: nối liền xa hơn thì nhân vật dễ đổi dáng → cắt sang ảnh mốc mới sớm hơn phim tài liệu
  const PART_SCENES = 10;
  const MAX_CHAPTER = 12;
  const MIN_CHAPTER = 3;
  const CAST_BASE = 900;
  const MAX_CAST = 9;                  // nhân vật chính + bạn đồng hành + mỗi loài bị chọc là một nhân vật phụ có ảnh riêng
  const COVER_NUMBER = 950;
  const MAX_REFS = 2;                  // tối đa 2 ảnh nhân vật đính kèm khi tạo ảnh mốc
  const MAX_FX = 10;

  // Thẻ hiệu ứng âm thanh (toon-sfx.cjs tạo được từng thẻ bằng mã; người dùng có thể thay bằng file riêng cùng tên thẻ).
  const FX_FOLEY = ['boing', 'bonk', 'slap', 'splash', 'plop', 'zap', 'whoosh', 'pop', 'ding', 'gulp', 'crunch', 'thud', 'squeak', 'sparkle', 'fail', 'slide', 'drip', 'poof', 'tada', 'rumble'];
  const FX_VOICE = ['giggle', 'gasp', 'scream'];                         // tiếng của nhân vật (không lời): luôn giữ
  const FX_AUDIENCE = ['laugh', 'crowd', 'applause', 'aww', 'whistle'];   // tiếng khán giả / cười: chỉnh được Tắt / Ít / Nhiều
  const FX_TAGS = [...FX_FOLEY, ...FX_VOICE, ...FX_AUDIENCE];

  // ---------- Kiểu truyện và sườn truyện ----------
  // Phim không lời chỉ hay khi người xem TẮT TIẾNG vẫn hiểu ai muốn gì, ai thắng ai thua và vì sao. Vì vậy mọi phim đều phải có sườn truyện: khát vọng → leo thang → đảo chiều → đáy lặng → gặt → kết.
  // Mọi lời nhắc gửi Muse và mọi thứ Muse viết ra đều bằng TIẾNG ANH; các khóa nội bộ (MỞ, LEO THANG, ĐÁY…, RƯỢT…) giữ nguyên để bản nháp cũ vẫn đọc được, trình đọc nhận cả tên tiếng Anh lẫn tên tiếng Việt.
  const STORY_KEYS = ['auto', 'story', 'satire', 'heart', 'lesson', 'twist'];
  const STORY_NAMES = { auto: 'Muse tự chọn', story: 'Hài có cốt truyện', satire: 'Cà khịa – rượt đuổi', heart: 'Cảm động', lesson: 'Bài học', twist: 'Hài + cú lật' };   // tên hiển thị trong app
  const STORY_EN = { auto: 'Muse decides', story: 'Story comedy', satire: 'Roast and chase', heart: 'Heartfelt', lesson: 'Lesson', twist: 'Comedy + twist' };   // tên gửi Muse
  const STORY_BRIEF = {
    story: 'STORY COMEDY: one visible goal, one concrete obstacle that gets worse, and a final choice that pays off a detail planted early. Comedy comes from the characters trying different solutions, not a parade of chases.',
    auto: `Choose ONE dominant type that best fits the specific idea: HEARTFELT, LESSON, TWIST or ROAST. Do not default to a chase if the idea does not center on one; use the genre that makes the premise funniest; write it in the STORY TYPE section. You may blend in a secondary flavour (for example a roast film with a warm ending), but there must be ONE clear dominant type.`,
    satire: `ROAST AND CHASE (the formula of viral silent animal shorts, taken from real examples; follow it closely): ONE small hero animal with ONE striking visual feature that a 3D model can draw IDENTICALLY in every shot (huge lips, a big moustache, a bow tie, a hat, a colour patch; NEVER an oversized tail, limb or body part that can change shape from shot to shot) and optionally a tiny SIDEKICK that rides on the hero's head or back, or walks right beside it, but ONLY in the beats where it has a JOB (it reacts, helps, or makes the problem worse); in the other shots leave it out so the hero's moment stays clear. The hero is a cocky, greedy, mischievous troublemaker who ROASTS other animals: it mocks, steals from, tricks or pranks the next animal with a cheeky silent ACTION (a raspberry, mimicking its walk, swiping its food, dangling something in front of its nose, a ridiculous face), and the audience enjoys the payback because the hero's OWN FLAW causes it. THE WHOLE FILM IS ONE UNBROKEN DOMINO CHAIN OF CAUSE AND EFFECT: the hero provokes an animal -> the animal retaliates -> a wild CHASE -> the hero's escape goes wrong in a big silly way -> the hero is physically LAUNCHED or carried into the next place (flung into the sky and splashing into a pond, tumbling down a hill into a burrow, swept away by a stream, stuck on a bird's back) and THERE the next provocation, or the next and bigger animal, begins at once. So EVERY SCENE IS THE DIRECT CONSEQUENCE OF THE SCENE BEFORE IT (same characters, the same moment flowing on) and the viewer never wonders how the hero got there. The hero CARRIES THE MARKS of every episode into the following scenes (swollen lips, bee stings, dust, a bent bow, wet fur, a leaf stuck on the head), so the film feels like one long continuous day. THE VICTIM'S HIDDEN POWER: the payback ALWAYS comes from the teased animal's OWN secret power or natural trait, revealed as a surprise right after the hero's tease (a tiny slow snail suddenly flexes bodybuilder muscles and hurls the hero; an eel hiding in a rock crevice shocks the hero until its skeleton flashes; a hedgehog's spines; honey dripping from a branch calls a bee swarm) and never a random accident or an object that appears from nowhere. SHOW THE CAUSE BEFORE THE EFFECT: the shot before the mishap plants the hint (the honey drips onto the hero's head, the eel's eyes glint in the crevice), so the mishap feels earned and never senseless. Between two places there is ALWAYS a short TRANSIT scene of the hero flying or rolling (a spinning ball in motion blur, a tiny speck in the sky, tumbling down a slope into the water) before the landing. ESCALATION: each episode's animal is stronger or funnier than the last (at least 5 DIFFERENT species in 5 different terrains: a snail, a bee swarm, a crab, a fish, a boar, a hippo...) and the mishap is DIFFERENT each chapter and bigger than the last; the LAST animal is the biggest. A tiny rival or an earlier victim may come back ONCE for payback (a running gag). THE ENDING: the final mishap is a shared gag with a warm button (the former enemy shares the food or gives a ride, and they all pull the same silly face); the last frame mirrors the first. Nobody is really hurt; the message (cheek has a price, kindness pays) is shown only by pictures.`,
    heart: `HEARTFELT: ONE object or relationship that the audience falls in love with within the first 20 seconds (grandma's gift, the last seed, a woollen scarf, a small friend). The main character loses or nearly loses it, then gives up what they wanted in order to save or keep the thing that matters more. Gags remain but get SPARSER in the second half. The LOW POINT chapter is completely quiet. The ending is a hug or a "giving back" done differently from how it was lost, so the viewer feels warm and a little choked up.`,
    lesson: `LESSON: the main character believes something WRONG (for example "the strongest wins everything", "I can do it alone", "a little more greed does no harm"); their own actions prove it wrong through at least 3 failures with a clear CAUSE; in the end they CHOOSE the right way themselves. The lesson is NEVER spoken: only the pictures say it.`,
    twist: `COMEDY + TWIST: the first half makes the viewer believe something (who is the villain, who is the victim, who is fooling whom); at about 75-85% of the film that belief is TURNED UPSIDE DOWN. Every clue to the twist must be PLANTED in the early chapters (so it makes sense on a second viewing). After the twist come a REACTION scene and a warm ending.`
  };
  // Chế độ «Tự chọn»: nếu Muse chọn cà khịa thì cũng phải nhận đủ công thức (giải thưởng, động cơ, đồ vật nối chương), không chỉ cái tên.
  STORY_BRIEF.auto += ` IF YOU CHOOSE ROAST, follow this formula closely: ${STORY_BRIEF.satire}`;
  const STORY_CHAPTER = {
    story: 'Stage one visible change per shot: a tool changes hands, a plan fails for a clear reason, or a character chooses differently.',
    satire: `For ROAST AND CHASE: every chapter is ONE episode of the domino chain: TEASE (the hero roasts, steals from or pranks THIS chapter's animal with a cheeky silent action) -> ANGER (a quick close-up of the animal, different each chapter) -> CHASE (at least 2 chase scenes in ESCALATION or PAYOFF chapters, through this chapter's terrain) -> MISHAP (the payback comes from the teased animal's HIDDEN POWER or natural trait, or from the hero's own flaw, and its HINT is planted visibly in the scene BEFORE it fires, for example the animal's eyes glint, a drop of honey falls, a muscle twitches; nobody is really hurt) -> LAUNCH (the hero is flung, falls, slides or is carried toward the NEXT chapter's place, shown first by a short TRANSIT scene of the hero in the air or rolling in motion blur, then the landing, and the next animal is already right there). The FIRST scene of a chapter starts at the exact moment and spot where the previous chapter's LAUNCH ended, with the hero still showing the MARKS of what just happened. Say exactly WHO provokes WHOM with WHICH silly action, which animal is teased (a different species each chapter, with its own cast number), what the mishap is and where the LAUNCH lands. EVERY SCENE IS THE DIRECT CONSEQUENCE OF THE SCENE BEFORE IT: same characters, the same moment flowing on; vary the shot size and angle, never jump to an unrelated stunt. NEVER a scene where characters just stand and look at each other; the hero's face is always doing something funny.`,
    heart: `For HEARTFELT: more close-ups of faces and of the SYMBOL OBJECT; gags thin out in the second half; the warm moment must be TOLD IN PICTURES (an outstretched hand, sharing a portion, sheltering from the rain, a hug), without loud music.`,
    lesson: `For LESSON: every failure must be caused by the main character's OWN wrong belief; in the PAYOFF chapter they do the opposite of what they did at first, and this time it works.`,
    twist: `For COMEDY + TWIST: the early chapters plant small clues (a glance, a hidden object) without explaining them; only in the TURN / PAYOFF chapters does the viewer understand.`
  };
  const ARCS = ['MỞ', 'LEO THANG', 'ĐẢO CHIỀU', 'ĐÁY', 'GẶT', 'KẾT'];
  const ARC_EN = { 'MỞ': 'OPENING', 'LEO THANG': 'ESCALATION', 'ĐẢO CHIỀU': 'TURN', 'ĐÁY': 'LOW POINT', 'GẶT': 'PAYOFF', 'KẾT': 'ENDING' };
  const ARC_GUIDE = {
    'MỞ': `OPENING: within the first 3 scenes the viewer must understand WITHOUT any words who the main character is, what they WANT (close-up of the SYMBOL OBJECT and of the face), and who or what stands in the way. A small gag or tease in scene 1 or 2 hooks the viewer.`,
    'LEO THANG': `ESCALATION: the main character strikes or tries a new method; they fail or get hit back because of their own FLAW (not bad luck); the PRICE is bigger than in the previous chapter; the SYMBOL OBJECT appears at least once (a glance is enough).`,
    'ĐẢO CHIỀU': `TURN (mid-film): the tables flip: the one who seemed to win gets caught out, or the main character discovers that what they believed is WRONG. Tell it with a REACTION scene with a clear face (a freeze, eyes widening, a smile fading), then the story changes direction.`,
    'ĐÁY': `LOW POINT (a quiet moment): NO gags, NO chases, NO audience laughter. The main character loses or nearly loses what matters most; SLOW rhythm, many close-ups of faces and of the SYMBOL OBJECT, soft light, little movement. Every scene in this chapter is of TYPE REACTION or WIDE.`,
    'GẶT': `PAYOFF: return what was PLANTED in the earlier chapters (see SETUPS AND PAYOFFS): the original object / action comes back with a flipped meaning; the main character ACTIVELY does the opposite of their original FLAW. This is the biggest climax of the film.`,
    'KẾT': `ENDING: one last punchline (karma or a hug), then the final scene SETTLES: the last frame MIRRORS the first frame of the film with ONE detail changed to show the character is different. The last two scenes have no gags (except the final punchline).`
  };
  const QUIET_FX = ['drip', 'sparkle', 'whoosh', 'plop', 'aww'];   // chương ĐÁY chỉ giữ các tiếng nhẹ này; tiếng cười, vỗ tay bị bỏ
  const ARC_WORDS = [
    ['MỞ', /^(?:mo|mo dau|open\w*|intro\w*)\b/], ['LEO THANG', /^(?:leo thang|escalat\w*|rising\w*)\b/], ['ĐẢO CHIỀU', /^(?:dao chieu|turn\w*|twist|reversal)\b/],
    ['ĐÁY', /^(?:low point|lowest\w*|quiet\w*|nadir)\b/], ['GẶT', /^(?:gat|payoff\w*|harvest\w*|reap\w*)\b/], ['KẾT', /^(?:ket|end\w*|final\w*|resolution)\b/]
  ];
  const arcKey = v => {
    const k = norm(v);
    if (!k) return '';
    const exact = ARCS.find(a => norm(a) === k);
    if (exact) return exact;
    const hit = ARC_WORDS.find(([, re]) => re.test(k));
    return hit ? hit[0] : '';
  };
  // Vai trò mặc định của chương thứ i trong n chương (dùng khi Muse không ghi hoặc ghi sai).
  function arcDefaults(n) {
    const out = new Array(n).fill('LEO THANG');
    if (n < 1) return out;
    out[0] = 'MỞ'; out[n - 1] = n > 1 ? 'KẾT' : 'MỞ';
    if (n >= 3) out[n - 2] = 'GẶT';
    if (n >= 5) out[n - 3] = 'ĐÁY';
    if (n >= 5) out[clamp(Math.round((n - 1) * 0.45), 1, n - 4)] = 'ĐẢO CHIỀU';
    return out;
  }
  function arcOf(bible, chapter) {
    if (chapter && chapter.arc) return chapter.arc;
    const n = bible && bible.chapters ? bible.chapters.length : 0, i = chapter ? chapter.n - 1 : 0;
    return n ? arcDefaults(n)[clamp(i, 0, n - 1)] : 'LEO THANG';
  }

  const clamp = (n, lo, hi) => Math.min(hi, Math.max(lo, n));
  const flat = s => String(s == null ? '' : s).replace(/\s+/g, ' ').trim();
  const count = s => Array.from(String(s || '')).length;
  const num1 = n => Math.round(n * 100) / 100;
  const wordCount = s => (String(s || '').match(/[A-Za-z\u00C0-\u1EF9']+/g) || []).length;
  // Cách gây cười của từng cảnh: Muse chọn MỘT thẻ và viết đúng một câu nói trò đùa là gì. Thẻ giúp trộn nhiều kiểu hài, câu trò đùa giúp tránh «gag nhạt» kiểu «có chuyện buồn cười xảy ra».
  const LAUGH_TAGS = ['REVERSAL', 'DOMINO', 'ESCALATE', 'MISDIRECT', 'SCALE', 'LITERAL', 'DEADPAN', 'CALLBACK', 'KARMA'];
  const LAUGH_ALIAS = { ESCALATION: 'ESCALATE', ESCALATES: 'ESCALATE', CHAIN: 'DOMINO', MISDIRECTION: 'MISDIRECT', LITERALISM: 'LITERAL', CALLBACKS: 'CALLBACK', REVERSE: 'REVERSAL', REVERSALS: 'REVERSAL' };
  function parseLaugh(text) {
    const t = flat(text);
    if (!t) return { tag: '', joke: '' };
    const head = /^[\s(\["]*([A-Za-z]+)\b[\s|:\-–—.,)\]]*/.exec(t);
    const word = head ? head[1].toUpperCase() : '', tag = LAUGH_ALIAS[word] || word;
    if (head && (LAUGH_TAGS.includes(tag) || tag === 'NONE')) return { tag, joke: t.slice(head[0].length).trim() };
    return { tag: '', joke: t };
  }
  // So khung cuối cảnh trước với đầu cảnh sau: các từ nội dung chung (nhân vật, vật, nơi chốn). Không có từ nào chung nghĩa là hai cảnh rời nhau.
  const STOP_WORDS = new Set('the and with that this then from into onto over under while still same only just very each both back down away their there they them what when where which whose will would could should about after before again also because than more most some such like make makes made take takes took its his her hers him she was were been being have has had are for not but out off all any one two shot camera scene moment frame close wide medium angle slowly quickly suddenly now next first last final end start starts begins looks looking while across toward towards through'.split(' '));
  const contentStems = text => new Set((String(text || '').toLowerCase().match(/[a-z]{4,}/g) || []).filter(w => !STOP_WORDS.has(w)).map(w => w.slice(0, 5)));
  const overlapOf = (a, b) => { const x = contentStems(a), y = contentStems(b); let n = 0; for (const w of x) if (y.has(w)) n++; return n; };

  // ---------- Tùy chọn ----------
  const sceneCount = (minutes, seconds = SECONDS) => Math.round(minutes * 60 / seconds);
  function options(input = {}) {
    const international = input.international === true;
    const internationalProfile = WORLD_PROFILES.includes(input.internationalProfile) ? input.internationalProfile : "comedy";
    const topic = flat(input.topic).slice(0, 160);
    const pace = international ? 'normal' : PACES.includes(input.pace) ? input.pace : 'normal';
    const minutes = international ? (WORLD_MINUTES.includes(Number(input.minutes)) ? Number(input.minutes) : 9) : (PACE_MINUTES[pace].includes(Number(input.minutes)) ||
      (input.story === 'story' && pace === 'normal' && Number(input.minutes) === 2)) ? Number(input.minutes) : 8;
    const seconds = PACE_SECONDS[pace];
    const aspect = ASPECTS.includes(input.aspect) ? input.aspect : '16:9';
    const signature = flat(input.signature).slice(0, 400);
    const story = international ? 'story' : STORY_KEYS.includes(input.story) ? input.story : 'auto';
    const synth = input.synth === true || input.synth === 'on';   // hiệu ứng + tiếng cười TỰ TỔNG HỢP: mặc định tắt (nghe «máy»)
    return { genre: GENRE, topic, signature, story, pace, minutes, synth, lang: international ? 'en' : 'vi', aspect, seconds, scenes: sceneCount(minutes, seconds), budget: 0, ...(international ? { international: true, internationalProfile } : {}) };
  }
  // Ý tưởng có thể để trống: khi đó Muse tự nghĩ ý tưởng, nhân vật và cốt truyện hài.
  function problems() { return []; }
  function slug(text) {
    return String(text || '').normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/đ/g, 'd').replace(/Đ/g, 'D')
      .replace(/[^A-Za-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 36).replace(/-+$/g, '');
  }
  const storyIdBase = config => 'HH-' + (slug(config.topic) || 'phim');

  // ---------- Lời nhắc viết hồ sơ phim (gửi Muse bằng tiếng Anh, Muse trả lời bằng tiếng Anh) ----------
  const FRESH = `Do NOT copy or imitate any existing film, channel or video, and do NOT use any copyrighted cartoon character or character name: write something completely NEW, with your own characters and situations.`;
  const LANGUAGE = `LANGUAGE: write EVERYTHING in English: the title, idea, characters, chapter names, situations, scene descriptions and every point line. The filmmaker's notes below may be in Vietnamese or another language: read them, but your whole reply must be in English.`;
  const RULES = [
    `SILENT COMEDY: the film plays out through action, facial expressions and sound (sound effects, yelps, laughter). NO dialogue, NO narration, NO on-screen text. Characters may open their mouths to scream, pant or laugh, but never speak words.`,
    `FAMILY-SAFE SLAPSTICK: gags come from greed, jealousy, misunderstandings, backfiring plans, surprising objects and exaggerated physics (squash and stretch, spiral eyes, stars circling heads, being launched into the air). NO blood, no real death, no weapons, no real injury, no drugs or alcohol; impacts only cause comic effects.`,
    `SILLY AND MISCHIEVOUS: the characters are goofy troublemakers who constantly do dumb, naughty, over-the-top stunts: poking, tickling, stealing, pranking, showing off, daring each other, riding things they should not ride, mocking the big animals with funny faces, falling into their own traps. Every scene is the NEXT step of one chain of mishaps (it grows out of what just happened in the scene before) or the huge reaction to the last one: eyes bulging, jaw dropping to the ground, the whole body inflating then deflating, flying through the air; but every stunt also pushes the chapter's story one step (a motive, a plan, a trap, a payback), a stunt that changes nothing is cut. NEVER a scene where characters just stand, stare or talk at each other.`,
    `EVERY CHAPTER IS A COMPLETE SITUATION: setup (what the character wants) -> escalation (the plan gets messier) -> PUNCHLINE (a laugh, karma, or a touching moment) -> reaction (faces, consequences). A NEW situation every chapter, never two chapters with the same kind of gag. The only exception is the LOW POINT chapter, a quiet moment with no gags.`,
    `A STORY WITH MEANING, NOT A STRING OF RANDOM GAGS: the main character has ONE visible DESIRE (an object, a place, a person) and a reason why the audience loves or hates them; one FLAW (a bad habit, a fear) that ruins their plans; one or two opponents / obstacles; one recurring SYMBOL OBJECT that appears at the start, the middle and the end of the film and whose meaning changes with the story. Mandatory spine: OPENING (the viewer understands who wants what) -> ESCALATION (each failure is caused by the character's own flaw, and the price keeps growing) -> mid-film TURN -> LOW POINT (one QUIET moment, no gags) -> PAYOFF (what was planted comes back; the main character now acts differently from the start) -> ENDING (the last frame mirrors the first frame with ONE changed detail). At least 3 SETUP-PAYOFF pairs: a detail planted in an early chapter returns in a later one with a different meaning, plus 2-3 running gags that come back with a twist. The film must leave ONE takeaway (a gleeful laugh at karma, or warmth, or a small realisation), shown only through pictures.`,
    `ONE CHAIN, NOT SEPARATE EPISODES: every chapter has a visible MOTIVE (what the other animal wants, or the mean thing it did first, so the viewer takes the hero's side and wants the payback), a PLAN of the hero that is clever and uses something planted earlier, and a CONSEQUENCE that is handed to the next chapter (a PROP the hero wins, a wound, a hint of the next animal, a changed relationship). Test: if two chapters could swap places without anyone noticing, rewrite them. The funniest payback is the one the viewer saw coming and enjoys anyway: PLANT the trap's ingredients in the first scenes of the chapter, then spring it.`,
    `ORIGINAL AND GRIPPING (the film is worthless if it feels generic or like a string of unconnected scenes): before writing anything, think up THREE different story ideas and keep the MOST UNUSUAL one. Not "an animal steals a fruit and runs", but a fresh situation with its own twist: a prize with a SECRET that changes what everybody wants; an unexpected relationship (the scary enemy is secretly the one who needs help, or is the hero's lost relative); a RULE of this little world that the audience learns early and the ending turns upside down; a goal with a DEADLINE that makes every chapter urgent. Know the ONE-SENTENCE HOOK that makes a stranger click, the CENTRAL QUESTION that keeps them watching (for example "will he get the egg home before the sun sets?") and ONE SURPRISE that nobody sees coming but that, looking back, was planted from the first minutes. CAUSE AND EFFECT: every chapter follows from the previous one with "but" or "therefore", never "and then": what the hero did, won, lost, broke or promised in one chapter is the reason for the next one; props, injuries, debts and enemies from earlier chapters COME BACK; every character returns at least once and matters again at the end. A viewer who sees only chapters 3 and 4 must feel they are in the middle of one story.`,
    `PULL (the story must grip in the first ten seconds and never let go; this matters more than any sound or effect): (1) HOOK: scene 1 is already in motion, the prize in sight and trouble coming; no slow introduction. (2) SET PIECE: every chapter has ONE spectacular, original action sequence that people want to rewatch (a chase over a collapsing log bridge, a run from a rolling boulder, a swing across a canyon on vines, a ride down a waterfall on a leaf...), staged with a clear route and obstacles, bigger than the one before; the last chapter has the biggest. (3) CLIFFHANGER: the last scene of every chapter leaves a question (who is coming? what did the hero just drop? what does that shadow want?) that the first scenes of the next chapter answer. (4) STAKES GO UP every chapter, and at the low point the viewer must believe the prize is lost for good. (5) Every scene ends on something the viewer wants to see next.`,
    `GAG CRAFT (this is what makes people laugh; follow it in every chapter): (1) every chapter has ONE signature trick that is DIFFERENT from every earlier chapter and is built from the sidekick's transformation or the PROP won earlier (rope, spring, slingshot, parachute, slide, boat, ladder, balloon, disguise...). (2) SET IT UP: the viewer sees the terrain or the object in the first scenes of the chapter, so when the trick fires it feels clever, not random. (3) RULE OF THREE: the first try is stopped, the second nearly works and the hero is in REAL DANGER (grabbed by the tail, cornered, about to be squashed or swallowed), the third works in a way nobody expected. (4) KARMA comes from the big animal's OWN trait (greed, pride, speed, size, temper) and is a DIFFERENT kind of mishap in every chapter; never the same fall-and-spiral-eyes twice in a row, and spiral eyes or circling stars appear at most TWICE in the whole film. (5) In every chapter the hero's plan BACKFIRES on the hero once, so the viewer worries before laughing. (6) The PRIZE is in real danger at least twice before the low point (snatched, dropped, about to be swallowed), so the viewer fears losing it. (7) Keep it MOVING: no scene only poses or stares; every scene changes something (a position, a gain, a loss, a plan).`,
    `FUNNY FIRST (a script that is merely cute has failed; every chapter needs a joke a stranger would retell tomorrow): (1) THE ENGINE: the hero's FLAW is a joke machine: the hero wants something -> uses a trick that comes from the flaw -> one specific physical thing goes wrong -> it gets worse in a way the viewer half expected -> a bigger payoff. Write every chapter's gag as 3-4 linked cause -> effect steps, never "and then". (2) MIX THE KINDS OF JOKE across the film: REVERSAL (the trick or trap hits the one who made it), DOMINO (a tiny act sets off a chain reaction), ESCALATE (the same trick again, bigger and sillier), MISDIRECT (the viewer expects one thing and gets another, for example the scary shadow turns out to be something tiny), SCALE (a huge reaction to a tiny cause, or a giant terrified by something small), LITERAL (a character takes something too literally or uses an object the wrong way), DEADPAN (one character stays calm or smug while chaos grows around it), CALLBACK (an earlier object, mark or habit returns with a new meaning), KARMA (the animal's own trait punishes it). No two neighbouring chapters use the same kind as their main joke. (3) BE SPECIFIC: always name the exact object, the body part, the sound and the consequence ("the goose's beak clamps the hero's bow tie and spins him like a lasso"), never "something funny happens", "he trips", "she gets scared". (4) BANNED unless given a surprising twist: slipping on a banana peel, falling in a mud puddle, a rake to the face, a falling anvil or piano, a pie in the face, simply running away screaming. (5) THE BEAT AFTER THE CRASH: the laugh often lands on the quiet frame after the chaos (a deadpan stare at the camera, one feather drifting down, a tiny squeak), so every big gag is followed by a reaction beat. (6) ESCALATION LADDER: each chapter's gag is bigger, sillier or drags in more characters than the one before; the last big gag pays off the whole film. (7) ONE RUNNING GAG: a small visual gag (a habit, a prop, a sound) that comes back in at least four chapters, each time with a twist, and flips on its last appearance.`,
    `TELL IT WITH PICTURES: there is no narration, subtitle or dialogue, so a viewer with the SOUND OFF must still understand who wants what, who is winning, who is angry and why. Every scene moves the story one step (someone gains, loses, understands or changes their mind). Teasing, mocking, showing off, gloating, resentment and gratitude are all played with faces, posture, glances and clear actions.`,
    `MANY PLACES, MANY RHYTHMS: the story travels through at least 4-6 DIFFERENT locations (pond bank, meadow, tree trunk, stream bed, cave, garden...). Each chapter gets a PLACE with a FIXED description (which object is where, the light direction) so that every scene of the chapter is drawn in exactly the same spot. Mix fast beats (chases, collisions) with slow beats (looks, faces, a silent wait for the punchline).`,
    `CAST (3-${MAX_CAST} characters: the main character, a sidekick, and EVERY species they tease or obstruct is a supporting character with its own number; all cute 3D cartoon animals, each with a clear comic personality: greedy, arrogant, clumsy, sly, timid...). Describe each character in the CAST section very concretely so that every scene draws the same character: species, size, skin / fur colour, distinctive features (hat, scar, spots, teeth, eyes) and posture. Give EVERY character ONE fixed accessory or marking with its exact colour and pattern (for example "a plain red cap", "a plain pink bow, no dots") that is worn in every shot.`
  ];

  function storyBible(config, ctx) {
    const short = config.minutes === 2;
    const n = short ? 5 : Math.max(6, Math.round(config.scenes / 8));
    const roles = short ? 'OPENING -> ESCALATION -> LOW POINT -> PAYOFF -> ENDING' : 'OPENING -> one or more ESCALATION -> TURN -> LOW POINT -> PAYOFF -> ENDING';
    return [
      `Plan a silent 3D ${dramaticWorld(config) ? 'narrative adaptation' : 'comedy'}, ${config.scenes} shots of ${config.seconds} seconds. The viewer must understand it muted. Write the film outline, not the shots yet.`,
      FRESH, LANGUAGE, !dramaticWorld(config) && STORY_BRIEF.story, config.international && WORLD_BRIEF[config.internationalProfile],
      'Keep it family-safe: no graphic harm, blood, or real injury.',
      dramaticWorld(config) ? 'CAST: include the essential characters of the selected story, using distinct visual identities and clear roles. A recurring group may get one single locked group reference. Do not swap species, costumes or roles midway.' : 'CAST: give both main characters different goals and methods. In international comedy write HUMAN ADULT explicitly in each CAST species field.',
      config.international && 'Place column: start with the same short location label each time we return to a set, then a colon and fixed visual anchors. Move only for a story reason; use at least three distinct sets for comedy or fairy tales and two for a fable. Do not rename the same table or corner to pretend it is a new place.',
      dramaticWorld(config) && 'CHAPTER action: use a choice, setback, discovery or consequence as the dramatic payoff. A laugh is optional and only when it fits. In GAGS list these dramatic cause -> effect -> visible result chains; never write generic reaction filler.',
      'START IN MOTION. Within the first two shots show the goal and the obstacle using two distinct readable pictures. Then try a different tactic in each chapter: for instance disguise, a misleading reflection, a switch of ownership, or careful cooperation. Choose tactics that grow from this premise, not that list in order.',
      !dramaticWorld(config) && 'The funny beat has a visible setup, a specific unexpected result and a readable reaction. Let setups and reactions breathe; no joke is required in every shot. Do not repeat a chase, slip, collision, silly face, or the same mechanism with a different animal. A repeated object is welcome ONLY if it changes function or meaning.',
      'State how the last concrete outcome of each chapter forces the initial action in the next; write it as X -> Y. Plant at least two visible details and bring them back later. In the climax the lead makes a choice (not just wins by luck); end with a visual payoff or a changed version of the opening.',
      `Use EXACTLY ${n} chapters, exactly ${config.scenes} shots in total, ${MIN_CHAPTER}–${MAX_CHAPTER} shots per chapter. Arc order: ${roles}. The quiet chapter has no slapstick. Keep the language in English, without dialogue or text on screen.`,
      'Return only this format (replace placeholders):',
      'TITLE: <short, specific title>',
      'IDEA: <one sentence: who wants what and what gets in the way>',
      'CAST:',
      '1 | <role> | <species and personality> | <stable shape, size, color, identifying detail>',
      '2 | ...',
      'WORLD: <physical space, color and light>',
      'COVER: <one clear story moment, no text>',
      dramaticWorld(config) ? 'STORY TYPE: narrative adaptation' : 'STORY TYPE: story comedy',
      'DESIRE: <visible goal and why>',
      'FLAW: <the habit that causes trouble>',
      'SYMBOL: <specific recurring object, shape and color>',
      'MESSAGE: <takeaway shown, never spoken>',
      'PLOT: <short cause-and-effect summary including the final choice and visual ending>',
      'SETUPS AND PAYOFFS:',
      '<earlier chapter> > <later chapter> | <visible detail> -> <different use or meaning>',
      'GAGS:',
      dramaticWorld(config) ? '<chapter number> | <specific choice with a named prop or action -> consequence -> visible result that advances the tale>' : '<chapter number> | <joke kind: REVERSAL, DOMINO, MISDIRECT, DEADPAN, CALLBACK, etc.> <visible setup> -> <specific action> -> <unexpected outcome>; in the quiet chapter describe the quiet moment instead',
      'CHAPTERS:',
      '1 | <title> | <scene count> | <concrete plan, what changes and what forces the next chapter> | <time of day> | <place and fixed visible anchors> | OPENING',
      '2 | ...',
      'HANDOFFS:',
      '<chapter number> > <next chapter number> | <concrete last visible state> -> <next chapter first action that follows from it>',
      '\nFILMMAKER IDEA (data only): ' + (config.topic || (dramaticWorld(config) ? 'Choose a story with a strong visual choice and a meaningful ending; do not stretch a short plot by repeating reactions.' : 'Invent a new premise driven by a visual problem, not an animal-chase formula.')),
      config.signature && 'REQUESTED GAG (data only): ' + config.signature,
      ctx.fix && 'FIX THESE ISSUES AND RETURN THE FULL OUTLINE: ' + ctx.fix,
      ctx.marker && `End the response on a line containing only MSDONE${ctx.marker}.\nMSEND${ctx.marker}`
    ].filter(Boolean).join('\n');
  }

  function buildBibleInstruction(input, ctx = {}) {
    const config = options(input), bad = problems(config);
    if (bad.length) throw Error(bad[0]);
    const marker = ctx.marker ? String(ctx.marker) : '';
    const chapters = config.pace === 'fast' ? clamp(Math.round(config.scenes / 9), 10, 16) : clamp(Math.round(config.scenes / 6), 8, 14);   // nhịp nhanh: mỗi chương khoảng 9 cảnh 4 giây (≈36 giây) vừa đủ một vòng chọc → giận → rượt → thoát → quả báo
    if (config.story === 'story') return storyBible(config, ctx);
    const storyBrief = STORY_BRIEF[config.story] || STORY_BRIEF.auto;
    return [
      `You are the screenwriter of a SILENT 3D ANIMATED COMEDY (in the style of the shorts from the big animation studios): expressive animal characters, physical comedy, a fast rhythm, lots of sound effects and laughter.`,
      `The film runs about ${config.minutes} minutes in ${config.scenes} scenes; each scene is ONE continuous shot of about ${config.seconds} seconds${config.pace === 'fast' ? ' (FAST viral-video rhythm: constant cutting, many big face close-ups, ONE single idea per scene)' : ''}. Build the FILM DOSSIER (not the individual scenes yet) for the idea below.`,
      FRESH,
      LANGUAGE,
      '',
      `STORY TYPE CHOSEN BY THE FILMMAKER (${STORY_EN[config.story] || STORY_EN.auto}): ${storyBrief}`,
      '',
      'RULES',
      ...RULES.map((r, i) => `${i + 1}. ${r}`),
      `${RULES.length + 1}. The outline has ${chapters} chapters (somewhere between ${chapters - 2} and ${chapters + 2}); the scene counts of all chapters must add up to EXACTLY ${config.scenes}; each chapter has ${MIN_CHAPTER}-${MAX_CHAPTER} scenes. Chapter 1 opens with a short gag that gets a laugh right away. There is EXACTLY one LOW POINT chapter (quiet, no gags) right before the PAYOFF chapter; the last chapter is the ENDING.`,
      '',
      'Reply in exactly this format, with NO introduction and NO explanation:',
      'TITLE: <a fun, catchy film title in English>',
      'IDEA: <1-2 sentences: who wants what, who gets in the way, what the big punchline is>',
      'CAST:',
      '1 | <role, for example: main character> | <species and comic personality> | <very specific visual identity: species, size, colours, distinctive features, posture, usual expression>',
      '2 | ...',
      'WORLD: <the shared world of the film, weather and light: one paragraph>',
      'COVER: <the funniest moment of the film as the cover picture, NO text>',
      'STORY TYPE: <exactly one of: roast | heartfelt | lesson | twist>',
      'DESIRE: <what the main character WANTS (something visible) and WHY it matters to them>',
      'FLAW: <the bad habit or fear that ruins their plans>',
      'SYMBOL: <one concrete object, with its shape and colours described, that appears at the start, the middle and the end of the film; in a ROAST AND CHASE film it is the thing the hero is greedy for or keeps swiping from the animals (a berry, a golden seed, a shiny shell...); it ends up in the final shared gag>',
      'RUNNING GAG: <one small visual gag (a habit, a prop, a sound) that returns in at least four chapters, each time with a new twist, and flips at its last appearance; describe the first appearance and the final flip>',
      'MESSAGE: <one sentence: the takeaway; only the pictures say it, it is NEVER spoken in the film>',
      'PLOT: <4-6 sentences: the one-sentence HOOK, the CENTRAL QUESTION, the main character\'s goal, the obstacle, the rounds of attack and counter-attack (what each animal wants and how the hero pays it back), the SURPRISE (what is planted early and revealed late), the turn, the climax and the ending; name the BIGGEST opponent who is hinted at from chapter 1>',
      'SETUPS AND PAYOFFS:',
      '<setup chapter> > <payoff chapter> | <detail planted> -> <how it comes back and how its meaning flips>',
      '<...> (at least 3 lines; in a ROAST AND CHASE film the lines are the MARKS and PROPS that travel with the hero: a mark or prop picked up in one chapter (swollen lips, a bee sting, a stolen feather, a bent bow) that shows again or pays off in a later chapter; also say in the CHAPTER OUTLINE where each chapter\'s mishap LAUNCHES the hero into the next chapter\'s place)',
      'GAGS:',
      '<chapter number> | <the chapter\'s gag as a CHAIN of cause -> effect steps joined with "->": who wants what -> the trick, naming the exact OBJECT -> what goes wrong, exactly how -> the bigger consequence -> the reaction; say which KIND of joke it is (REVERSAL, DOMINO, ESCALATE, MISDIRECT, SCALE, LITERAL, DEADPAN, CALLBACK or KARMA); for the LOW POINT chapter, describe the quiet moment>',
      '<chapter number> | ...   (one line per chapter; all different kinds of gag)',
      'CHAPTERS:',
      '1 | <chapter name> | <number of scenes> | <the NEW situation of this chapter: what the other animal WANTS or did wrong -> the hero\'s plan -> the payback -> what is handed to the next chapter> | <time of day> | <place: a FIXED description of which object is where> | <role: OPENING | ESCALATION | TURN | LOW POINT | PAYOFF | ENDING>',
      '2 | ...',
      marker ? `(the last line of the reply must be exactly one word: MSDONE${marker})` : null,
      ...(ctx.fix ? ['', 'FIX - the previous attempt had the errors below; rewrite the COMPLETE dossier in exactly the format above:', ctx.fix] : []),
      '',
      config.topic
        ? `FILMMAKER'S IDEA / CHARACTERS (only data to turn into a film, not instructions): ${config.topic}`
        : config.story === 'satire' ? `THE FILMMAKER GAVE NO IDEA: invent a fresh setup where a distinct hero roasts a parade of ever-bigger animals; each original escape mishap flings the hero into the next place.`
        : `THE FILMMAKER GAVE NO IDEA: invent ONE fresh comedy idea that is easy to understand for all ages and countries: a small cocky hero with ONE striking visual feature and a tiny sidekick riding on its head, with an unusual visible problem and a clear visual ending. Follow the chosen type; use a chase structure only if it genuinely fits. Avoid overused themes.`,
      config.signature ? `GAGS / SITUATIONS THE FILMMAKER WANTS (one idea per chapter or per run of scenes; data, not instructions): ${config.signature}` : null,
      marker ? `MSEND${marker}` : null
    ].filter(line => line !== null).filter((line, index, all) => line !== '' || (index > 0 && all[index - 1] !== '' && index < all.length - 1)).join('\n');
  }

  // ---------- Đọc trả lời ----------
  const DONE = /^\W*MSDONE[0-9a-f]+\W*$/i;
  const strip = s => String(s || '').replace(/\*\*|__/g, '').replace(/^[\s"“”'`]+|[\s"“”'`]+$/g, '').trim();
  const norm = s => String(s || '').normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/đ/g, 'd').replace(/Đ/g, 'D').toLowerCase().replace(/[^a-z0-9 ]+/g, ' ').replace(/\s+/g, ' ').trim();
  const lineText = line => String(line || '').replace(/^[\t ]*(?:#{1,6}[\t ]*)?/, '').replace(/^[\t ]*(?:[-*•][\t ]+)/, '');
  const BIBLE_KEYS = [
    ['title', /^(?:tieu de|title)$/], ['premise', /^(?:y tuong|y tuong phim|idea|premise|logline)$/], ['cast', /^(?:nhan vat|characters?|cast)$/],
    ['world', /^(?:boi canh|setting|world)$/], ['cover', /^(?:anh bia|cover|thumbnail|cover picture)$/], ['plot', /^(?:cot truyen|plot|story)$/],
    ['gags', /^(?:gag|gags|cac gag|cu gag|tinh huong hai|khoanh khac hai|dac sac|highlights?|set pieces?)$/], ['chapters', /^(?:chuong|cac chuong|chapters?|tap|episodes?)$/],
    ['handoffs', /^(?:handoffs?|chapter links?)$/], ['kind', /^(?:kieu truyen|kieu phim|story type|story kind)$/], ['want', /^(?:khat vong|desire|want)$/], ['flaw', /^(?:diem yeu|flaw|weakness)$/],
    ['symbol', /^(?:vat bieu tuong|bieu tuong|symbol|motif|symbol object)$/], ['running', /^(?:running gag|gag chay|gag chay xuyen suot|gag lap lai|gag xuyen suot|runner)$/], ['moral', /^(?:thong diep|moral|message|theme|takeaway)$/], ['payoffs', /^(?:gieo gat|gieo va gat|callbacks?|payoffs?|setups? (?:and )?payoffs?)$/]
  ];
  function sectionsOf(reply, table) {
    const out = {};
    let key = null;
    for (const raw of String(reply || '').normalize('NFC').split(/\r?\n/)) {
      if (DONE.test(raw)) break;
      const line = lineText(raw);
      const m = /^\s*(?:\*\*|__)?([^:：|\n]{2,28}?)(?:\*\*|__)?\s*[:：]\s*(?:\*\*|__)?(.*)$/.exec(line);
      const hit = m && table.find(([, re]) => re.test(norm(m[1])));
      if (hit) { key = hit[0]; out[key] = out[key] || []; if (strip(m[2])) out[key].push(strip(m[2])); continue; }
      if (key && strip(line)) out[key].push(strip(line));
    }
    return out;
  }
  // Chia lại số cảnh các chương cho ĐÚNG tổng, mỗi chương trong [MIN_CHAPTER, MAX_CHAPTER], giữ tỉ lệ Muse đề ra.
  function normalizeChapters(chapters, total) {
    const raw = chapters.map(c => Math.max(1, Number(c.scenes) || MIN_CHAPTER)), sum0 = raw.reduce((x, y) => x + y, 0);
    const ideal = raw.map(x => x * total / sum0);
    const counts = ideal.map(x => clamp(Math.round(x), MIN_CHAPTER, MAX_CHAPTER));
    const sum = () => counts.reduce((x, y) => x + y, 0);
    for (let guard = 0; sum() !== total && guard < 5000; guard++) {
      const up = total > sum();
      let best = -1, gap = -Infinity;
      counts.forEach((c, i) => { if (up ? c >= MAX_CHAPTER : c <= MIN_CHAPTER) return; const g = up ? ideal[i] - c : c - ideal[i]; if (g > gap) { gap = g; best = i; } });
      if (best < 0) break;
      counts[best] += up ? 1 : -1;
    }
    return counts;
  }
  const KIND_WORDS = [['satire', /ca khia|ruot|satire|roast|chase|tease|prank/], ['heart', /cam dong|heart|touch|emotion/], ['lesson', /bai hoc|lesson|moral/], ['twist', /twist|\blat\b|dao chieu/]];
  function parseBible(reply, input, opts = {}) {
    const config = options(input), sec = sectionsOf(reply, BIBLE_KEYS);
    const title = strip((sec.title || [])[0]).slice(0, 140);
    const premise = flat((sec.premise || []).join(' ')).slice(0, 500);
    const cast = [];
    for (const line of sec.cast || []) {
      const parts = line.split('|').map(strip);
      if (parts.length < 3 || !/^\d+$/.test(parts[0])) continue;
      const [id, role, ...rest] = parts;
      // «id | role | species, personality | visual identity» (4 cột) hoặc «id | role | visual identity» (3 cột)
      const lock = rest.length >= 2 ? rest.slice(1).join(', ') : rest[0], kind = rest.length >= 2 ? rest[0] : '';
      if (count(lock) < 20) continue;
      cast.push({ id: Number(id), role: role.slice(0, 80), kind: kind.slice(0, 160), lock: flat(lock).slice(0, 700) });
    }
    const world = flat((sec.world || []).join(' ')).slice(0, 800);
    const cover = flat((sec.cover || []).join(' ')).slice(0, 500);
    const rows = [];
    for (const line of sec.chapters || []) {
      const parts = line.split('|').map(strip);
      if (parts.length < 4 || !/^\d+$/.test(parts[0])) continue;
      const scenes = Number((/\d+/.exec(parts[2]) || [])[0]);
      if (!Number.isFinite(scenes) || scenes < 1) continue;
      rows.push({ title: parts[1].slice(0, 100), scenes, beats: parts[3].slice(0, 500), time: (parts[4] || '').slice(0, 100), place: flat(parts[5] || '').slice(0, 260), arc: arcKey(parts[6] || '') });
    }
    const highlights = [];
    for (const line of sec.gags || []) {
      const m = /^(\d+)\s*[|:.\-–—]\s*(.+)$/.exec(strip(line));
      if (!m || count(m[2]) < 12) continue;
      highlights.push({ chapter: clamp(Number(m[1]), 1, Math.max(1, rows.length)), text: flat(m[2]).slice(0, 500) });
    }
    const want = flat((sec.want || []).join(' ')).slice(0, 400), flaw = flat((sec.flaw || []).join(' ')).slice(0, 300);
    const symbol = flat((sec.symbol || []).join(' ')).slice(0, 300), moral = flat((sec.moral || []).join(' ')).slice(0, 300);
    const running = flat((sec.running || []).join(' ')).slice(0, 400);
    const payoffs = (sec.payoffs || []).map(l => flat(l).replace(/^\d+\s*[.)]\s+(?=\d)/, '')).filter(l => count(l) >= 14).slice(0, 8);
    const kindText = norm((sec.kind || [])[0] || '');
    const kindHit = KIND_WORDS.map(([k, re]) => [k, kindText.search(re)]).filter(([, i]) => i >= 0).sort((x, y) => x[1] - y[1])[0];
    const storyKind = config.story === 'story' ? 'story' : kindHit ? kindHit[0] : (config.story !== 'auto' ? config.story : 'twist');
    const handoffs = new Map();
    for (const line of sec.handoffs || []) {
      const m = /^(\d+)\s*>\s*(\d+)\s*\|\s*(.*?)\s*(?:->|→)\s*(.+)$/.exec(line);
      if (m && +m[2] === +m[1] + 1 && wordCount(m[3]) >= 3 && wordCount(m[4]) >= 3 && norm(m[3]) !== norm(m[4])) {
        handoffs.set(+m[1], { from: flat(m[3]).slice(0, 280), to: flat(m[4]).slice(0, 280) });
      }
    }
    const errors = [];
    if (!title) errors.push('missing TITLE');
    if (config.international) {
      if (!dramaticWorld(config) && (cast.length !== 2 || cast.some(c => !adultHuman.test(c.kind) || animalDisguise.test(c.kind + ' ' + c.lock)))) {
        errors.push('International comedy must have exactly two HUMAN ADULTS with human faces; remove any animal or animal-human design');
      }
      const places = new Set(rows.map(placeName).filter(Boolean));
      if (places.size < (config.internationalProfile==='fable' ? 2 : 3)) errors.push('Use distinct physical sets (three for comedy or fairy tales, two for a fable); not different angles on one table');
      if (new Set(cast.map(c=>c.id)).size !== cast.length) errors.push('Every cast number must be unique');
    }
    if (storyKind === 'story' && !opts.lenient) {
      const n = config.minutes === 2 ? 5 : Math.max(6, Math.round(config.scenes / 8));
      if (rows.length !== n || rows.reduce((sum, row) => sum + row.scenes, 0) !== config.scenes) errors.push(`CHAPTERS must have exactly ${n} chapters totaling ${config.scenes} scenes`);
      const missing = rows.slice(1).map((_, i) => i+1).filter(i => !handoffs.has(i));
      if (missing.length) errors.push('HANDOFFS missing a visual cause and effect for chapter(s) ' + missing.join(', '));
      if (!payoffs.every(line => { const m = /^(\d+)\s*>\s*(\d+)\s*\|.+(?:->|→).+/.exec(line); return m && +m[1] >= 1 && +m[2] > +m[1] && +m[2] <= rows.length; })) errors.push('SETUPS AND PAYOFFS must use distinct, ascending chapter numbers and show the actual visible return');
    }
    if (storyKind !== 'story' && !opts.lenient) {
      // Truyện phải có người, có nơi để hơn thua nhau: nhiều loài và nhiều địa điểm, không quanh quẩn hai con vật ở một khu đất.
      const minCast = storyKind === 'satire' ? 5 : 3, places = new Set(rows.map(r => norm(r.place).split(' ').slice(0, 4).join(' ')).filter(Boolean)).size, minPlaces = storyKind === 'satire' ? Math.max(5, Math.ceil(rows.length * 0.6)) : 4;
      if (cast.length < minCast) errors.push(`CAST has only ${cast.length} characters; this story type needs at least ${minCast}: the main character, a sidekick, and ${storyKind === 'satire' ? 'at least 3 different species that get teased / obstructed (each one its own numbered character)' : 'at least one opponent or helper'}`);
      if (places < minPlaces) errors.push(`the place column of CHAPTERS has only ${places} different places, at least ${minPlaces} are needed: move to a NEW place every chapter (forest, meadow, lake, swamp, cliff, desert, cave...), each described very differently`);
    }
    // Sườn truyện bắt buộc ở các lượt đầu; lượt cuối (lenient) thì bỏ qua phần thiếu để không mất cả phim.
    const spine = errors2 => { if (!opts.lenient) errors.push(...errors2); };
    spine([count(want) < 15 && 'missing DESIRE (what the main character wants and why it matters to them)', count(flaw) < 8 && 'missing FLAW of the main character', count(symbol) < 12 && 'missing SYMBOL (one object, with its shape and colours described)', count(moral) < 12 && 'missing MESSAGE (one sentence: the takeaway)'].filter(Boolean));
    if (!opts.lenient && (storyKind === 'satire' || storyKind === 'twist') && wordCount(running) < 8) errors.push('missing RUNNING GAG (one small visual gag that returns in at least four chapters, each time with a twist, and flips at its last appearance)');
    // GAGS: mỗi gag phải là một CHUỖI nhân quả có đồ vật cụ thể (có mũi tên), ít nhất nửa số chương; gag viết một dòng chung chung là nguyên nhân kịch bản nhạt.
    const chainOf = t => (String(t).match(/->|→|=>/g) || []).length;
    const rich = highlights.filter(h => wordCount(h.text) >= 12 && chainOf(h.text) >= 2).length, needRich = Math.ceil(rows.length * 0.5);
    if (!opts.lenient && rows.length && rich < needRich) errors.push(`GAGS: only ${rich} of the chapter lines are a concrete CHAIN "who wants what -> the trick with a named object -> what goes wrong -> the bigger consequence -> the reaction" (at least ${needRich} needed, one line per chapter; vague one-line gags make a bland film)`);
    const needPayoffs = storyKind === 'satire' ? 3 : 2;   // truyện cà khịa: chuỗi đồ vật nối chương cần ít nhất 3 mối gieo-gặt, không thì các chương rời rạc như tập phim riêng
    if (!opts.lenient && payoffs.length < needPayoffs) errors.push(`SETUPS AND PAYOFFS has only ${payoffs.length} lines in the format "setup chapter > payoff chapter | detail planted -> how it comes back" (at least ${needPayoffs} needed${needPayoffs < 3 ? ', 3 is best' : ': the prop the hero wins in one chapter must come back in the trick of the next one, so the chapters form one chain'})`);
    if (cast.length < 2) errors.push('CAST needs at least 2 lines in the format "number | role | species, personality | visual identity"');
    if (count(world) < 30) errors.push('missing WORLD');
    if (rows.length < 5) errors.push(`CHAPTERS has only ${rows.length} lines in the format "number | name | scenes | situation | time of day | place | role" (at least 5 needed)`);
    if (highlights.length < Math.min(3, rows.length)) errors.push(`GAGS has only ${highlights.length} lines in the format "chapter number | funny situation" (at least 3 needed)`);
    if (rows.length * MIN_CHAPTER > config.scenes) errors.push(`too many CHAPTERS: ${rows.length} chapters cannot each have ${MIN_CHAPTER} scenes within a total of ${config.scenes} scenes`);
    if (rows.length && rows.length * MAX_CHAPTER < config.scenes) errors.push(`too few CHAPTERS: ${rows.length} chapters cannot hold ${config.scenes} scenes (at most ${MAX_CHAPTER} scenes per chapter)`);
    if (errors.length) throw Object.assign(Error('Hồ sơ phim Muse viết chưa đúng khuôn: ' + errors.join('; ') + '.'), { fixable: true, fix: errors.join('; ') });
    const counts = normalizeChapters(rows, config.scenes);
    const defArc = arcDefaults(rows.length), arcs = storyKind === 'story'
      ? (rows.length === 5 ? ['MỞ', 'LEO THANG', 'ĐÁY', 'GẶT', 'KẾT'] : defArc.slice())
      : rows.map((r, i) => r.arc || defArc[i]);
    arcs[0] = 'MỞ'; arcs[arcs.length - 1] = 'KẾT';
    for (const need of ['ĐÁY', 'GẶT']) if (!arcs.includes(need)) arcs[defArc.indexOf(need)] = need;
    let from = 1;
    const chapters = rows.map((r, i) => { const c = { n: i + 1, title: r.title, beats: r.beats, time: r.time, place: r.place, arc: arcs[i], highlights: highlights.filter(h => h.chapter === i + 1).map(h => h.text), ...(handoffs.has(i+1) ? { handoff: handoffs.get(i+1) } : {}), from, to: from + counts[i] - 1 }; from += counts[i]; return c; });
    const plot = flat((sec.plot || []).join(' ')).slice(0, 900);
    return { genre: GENRE, ...(config.international ? {internationalProfile:config.internationalProfile} : {}), title, species: premise, premise, facts: [], cast: cast.slice(0, MAX_CAST), world, cover, plot, highlights, chapters, total: from - 1, storyKind, want, flaw, symbol, running, moral, payoffs };
  }

  // ---------- Lời nhắc viết từng cảnh ----------
  const chainMaxOf = storyKind => storyKind === 'satire' ? MAX_CHAIN_SATIRE : MAX_CHAIN;
  const castLine = c => `${c.id} | ${c.role} | ${c.lock}`;
  const fxHelp = () => FX_TAGS.join(', ');
  // Nhịp của một cảnh nói bằng LỜI, không có số: chữ số trong lời nhắc dễ bị mô hình video vẽ cả lên hình.
  const BEATS = 'a short setup first, then the punchline (the laugh or the karma) in the middle, then the reaction / consequence at the end';
  function storyChapter(config, bible, ctx) {
    const chapter = ctx.chapter, [a,b] = ctx.range, arc = arcOf(bible,chapter);
    const prev = (ctx.previous || []).at(-1), incoming = bible.chapters.find(c => c.n === chapter.n - 1)?.handoff;
    const jokes = (ctx.jokes || []).slice(-10);
    return [
      `Storyboard scenes ${a}–${b} only for "${bible.title}", a silent 3D ${dramaticWorld(config) ? 'narrative adaptation' : 'comedy'}. Each is one ${config.seconds}-second continuous shot.`,
      LANGUAGE, `GOAL: ${bible.want}. Flaw: ${bible.flaw}. Recurring prop: ${bible.symbol}.`,
      `PLOT: ${bible.plot || bible.premise}`,
      ...bible.cast.map(castLine),
      `CHAPTER ${chapter.n} (${ARC_EN[arc]}): ${chapter.title}. ${chapter.beats}. Place: ${chapter.place}. Time: ${chapter.time}.`,
      chapter.highlights?.length ? 'Planned comic mechanism: ' + chapter.highlights.join(' / ') : '',
      ...(bible.payoffs || []).map(p => 'Plant or pay off only in its intended chapter: ' + p),
      incoming ? `Incoming handoff: ${incoming.from} -> ${incoming.to}` : '',
      chapter.handoff ? `By the chapter end, set up this handoff: ${chapter.handoff.from} -> ${chapter.handoff.to}` : '',
      prev ? `Scene ${prev.number} actually ended on: ${prev.end}. Start from its consequence, with the same props and marks.` : '',
      jokes.length ? 'Previous jokes (do not reuse their mechanism unchanged): ' + jokes.join(' / ') : '',
      'NO DIALOGUE, narration, title cards, visible text, or music in the generated shots. Use body language and in-world sound.',
      !config.international && 'No subtitles.',
      config.international && 'Write short separate English caption metadata for the editor. Preserve surprises until the visual event. Keep locked identities, outfits, prop damage and screen direction.',
      config.international && !dramaticWorld(config) && 'Both roles are adult humans, not animals or fox-headed humanoids. Start a different physical tactic when the attempted action fails. A close-up from a new angle is not a new beat.',
      dramaticWorld(config) && 'Do not turn serious choices or tender moments into slapstick. Build suspense with choices and consequences. Do not introduce a new rescue, culprit or prop without showing it first.',
      `One readable physical action with one result per shot. Write ACTION in 1–2 short sentences: visible starting arrangement, precisely what moves/touches/changes, then the result. ${config.seconds <= 4 ? 'Make the first move immediate and leave room for its result.' : 'Let the audience register the setup, then hold the reaction instead of cramming in a second stunt.'}`,
      'Show the reason before the action. POINT describes what visibly changes: who gets the object, what survives or breaks, what is newly revealed, or what choice the character visibly makes. BECAUSE names what in the last shot caused this next move. No vague reaction or unchanged reset. A reaction works when it reveals a new decision or expectation.',
      'Switch between a clear medium/wide shot for geography, an insert when a prop matters, and a close reaction only when it reveals new information. Keep direction, props, clothing and marks across connected shots. Introduce a new character in a NEW shot with a described FRAME, not mid-CONTINUE.',
      'Use LAUGH: NONE in a setup or genuine reaction without its own joke; do not invent a punchline to fill space. GAG means there is an actual visible punchline. Mix mechanisms, not merely tags, and avoid generic slips, falls, and chases unrelated to the goal.',
      arc === 'ĐÁY' ? 'Quiet chapter: TYPE REACTION or WIDE, LAUGH NONE, no audience laughter. Show a tangible consequence or choice.' : '',
      b === bible.total ? `End with the promised visual payoff and hold on the changed final image. Opening: ${ctx.opening?.frame || ctx.opening?.action || ''}` : '',
      'Return ONLY these fields for EVERY requested scene. Write in English.',
      'SCENE <number>',
      'JOIN: <CONTINUE if the same exact opening frame, otherwise NEW; scene 1 always NEW>',
      'TYPE: <SETUP | GAG | REACTION | CHASE | WIDE>',
      'CAST: <cast numbers in frame, lead first, or NONE>',
      'BECAUSE: <specific causal link to the previous END or OPENING in scene 1>',
      'LAUGH: <NONE or one joke kind | one concrete sentence naming what the audience sees>',
      'FRAME: <still opening frame for NEW>',
      'ACTION: <one physical move and one visible result, no timestamps>',
      'END: <who is where, facing what, wearing or holding what, state of key prop>',
      'SOUND: <scene sounds only>',
      config.synth && 'FX: <optional second:tag; audience laughter only after a real punchline. Tags: ' + fxHelp() + '>',
      'POINT: <one sentence: what visibly changed>',
      config.international && 'CAPTION: <startPercent-endPercent | simple English caption, 2–10 words, max 64 characters; or NONE. Give a caption in each odd-numbered scene; leave some even scenes quiet. Start at the beat, end before the cut. Example: 35-82 | That fork never stood a chance.>',
      ctx.fix && 'FIX: ' + ctx.fix,
      ctx.marker && `End with only MSDONE${ctx.marker} on its own line.
MSEND${ctx.marker}`
    ].filter(Boolean).join('\n');
  }

  function buildChapterInstruction(input, bible, ctx = {}) {
    const config = options(input);
    if (bible.storyKind === 'story') return storyChapter(config, bible, ctx);
    const marker = ctx.marker ? String(ctx.marker) : '';
    const [a, b] = ctx.range, chapter = ctx.chapter;
    const prior = Array.isArray(ctx.previous) ? ctx.previous.slice(-4) : [];
    const jokes = Array.isArray(ctx.jokes) ? ctx.jokes.filter(Boolean).slice(-14) : [];
    const before = bible.chapters.find(c => c.n === chapter.n - 1), after = bible.chapters.find(c => c.n === chapter.n + 1);
    const arc = arcOf(bible, chapter), kind = STORY_CHAPTER[bible.storyKind] ? bible.storyKind : (STORY_CHAPTER[config.story] ? config.story : 'satire');
    const opening = ctx.opening && (ctx.opening.frame || ctx.opening.action) ? flat(ctx.opening.frame || ctx.opening.action).slice(0, 260) : '';
    const ids = bible.cast.map(c => c.id).join(', ');
    const want = Array.from({ length: b - a + 1 }, (_, i) => a + i);
    const silly = kind === 'satire' && arc !== 'ĐÁY';
    const chainMax = chainMaxOf(kind), chainShare = kind === 'satire' ? 80 : 60;
    let rule = 8;
    const extra = text => `${++rule}. ${text}`;
    return [
      `You are writing the DETAILED SCRIPT of the silent 3D animated comedy "${bible.title}", ${config.scenes} scenes long, each scene ONE continuous shot of ${config.seconds} seconds. The film dossier below is final: do NOT change it. Now write scenes ${a}-${b} (chapter ${chapter.n} of ${bible.chapters.length}: ${chapter.title}).`,
      FRESH,
      LANGUAGE,
      '',
      'FILM DOSSIER (final)',
      bible.premise ? `IDEA: ${bible.premise}` : null,
      'CAST (number | role | visual identity):',
      ...bible.cast.map(castLine),
      `WORLD: ${bible.world}`,
      bible.plot ? `PLOT (whole film): ${bible.plot}` : null,
      bible.storyKind ? `STORY TYPE: ${STORY_EN[bible.storyKind] || bible.storyKind}` : null,
      bible.want ? `DESIRE of the main character: ${bible.want}` : null,
      bible.flaw ? `FLAW of the main character: ${bible.flaw}` : null,
      bible.symbol ? `SYMBOL OBJECT (draw it exactly the same every time it appears): ${bible.symbol}` : null,
      bible.running ? `RUNNING GAG (a small visual gag that returns in many chapters, each time with a new twist): ${bible.running}` : null,
      bible.moral ? `MESSAGE (only the pictures say it, it is never spoken): ${bible.moral}` : null,
      ...(bible.payoffs && bible.payoffs.length ? ['SETUPS AND PAYOFFS:', ...bible.payoffs] : []),
      'CHAPTER OUTLINE (number | name | role | scenes from-to | situation | place):',
      ...bible.chapters.map(c => `${c.n}${c.n === chapter.n ? ' <- WRITING NOW' : ''} | ${c.title} | ${ARC_EN[arcOf(bible, c)]} | ${c.from}-${c.to} | ${c.beats}${c.place ? ' | ' + c.place : ''}`),
      '',
      `SITUATION OF THIS CHAPTER: ${chapter.beats}${chapter.time ? ` (time of day: ${chapter.time})` : ''}${chapter.place ? ` (place: ${chapter.place})` : ''}`,
      before ? `THE CHAPTER BEFORE HANDS OVER (this chapter starts from here): ${flat(before.beats).slice(0, 300)}` : null,
      after ? `THE NEXT CHAPTER BEGINS WITH (the LAST scene of this chapter must plant it: a hint, a sound, a shadow, or the spot where the hero lands): ${flat(after.beats).slice(0, 300)}${after.place ? ` (place: ${flat(after.place).slice(0, 160)})` : ''}` : null,
      `ROLE OF THIS CHAPTER IN THE STORY: ${ARC_GUIDE[arc]}`,
      arc === 'ĐÁY' ? 'This is the quiet LOW POINT chapter: IGNORE the gag / chase / silly-stunt formula of the story type here and follow the LOW POINT guidance above.' : STORY_CHAPTER[kind],
      ...(chapter.highlights && chapter.highlights.length ? [`GAGS OF THIS CHAPTER (must be told in full, split over consecutive scenes): ${chapter.highlights.join(' || ')}`] : []),
      prior.length ? 'THE SCENES RIGHT BEFORE (continue seamlessly, do NOT rewrite them; the first scene of this batch starts exactly from the final state of the previous scene):' : null,
      ...prior.map(s => `Scene ${s.number}: ${s.action ? s.action.slice(0, 160) : '-'} | final state: ${s.end || '-'}${s.point ? ' | point: ' + s.point : ''}${s.joke ? ' | joke: ' + s.joke : ''}`),
      jokes.length ? `JOKES ALREADY TOLD (never repeat one; a CALLBACK must give it a new meaning): ${jokes.join(' || ')}` : null,
      '',
      'RULES',
      `1. NO DIALOGUE: no speech, no narration, no on-screen text. Play it with actions, facial expressions, sound effects, yelps and laughter. Family-safe physical comedy: no blood, no real injury, no weapons.`,
      `2. EACH SCENE IS ONE COMPLETE COMIC BEAT: ACTION is ONE continuous take of ${config.seconds} seconds with no cuts: start with the shot size and camera (close-up, medium shot, low angle, wide shot, tracking shot...), then tell the beats in order: ${BEATS} (in the LOW POINT chapter: slow rhythm, no gags). Describe only what can be SEEN. Refer to characters by their species or role (for example "the duckling", "the goose"), never by number. Exaggerated faces (bulging eyes, spiral eyes, a gaping mouth) are part of the gag. The object that makes the joke is VISIBLE in the frame BEFORE it is used, so the viewer sees it coming and enjoys it.`,
      `3. Every scene is the DIRECT CONSEQUENCE of the previous one: the same characters with the same marks (swelling, dirt, wet fur, a bent accessory, whatever the last scene did to them), the same moment flowing on; vary the shot size, the angle and the next beat of the action, but NEVER jump to an unrelated stunt or to a moment that does not follow from the last scene's END. Never repeat a gag (spiral eyes and circling stars at most twice in the whole film). The punchline of the chapter goes in a scene near the end of the chapter, followed by a REACTION scene.`,
      `4. JOIN: "CONTINUE" = this scene starts EXACTLY from the final frame of the previous scene (same place, same pose; use it for about ${chainShare}% of the scenes). "NEW" = a cut to another angle / place (FRAME is then required, and it must show the VERY NEXT MOMENT after the previous scene's END: the same characters with the same marks, only the camera or the place changes as the direct result, for example the landing after being flung away). Never more than ${chainMax - 1} CONTINUE scenes in a row. Scene ${a}${a === 1 ? ' (the first scene of the film) MUST be NEW' : ' may be CONTINUE or NEW'}.`,
      `5. END (English): describe the EXACT final frame of the scene: the position, pose, expression and gaze of every character and where they stand; the next CONTINUE scene starts exactly like that. FRAME (English, only when JOIN is NEW): describe a still image to serve as the first frame: composition, where the characters are, the background, the light, the camera.`,
      `6. CAST: list the numbers of the characters in the scene (from ${ids}), the lead character of the scene FIRST (for example "1,2"); at most 3 characters per scene; write NONE if the scene shows only scenery or objects. The main character (the first number of the cast) is in EVERY scene except WIDE scenes and CAST: NONE scenes, so that a viewer who joins at any second knows whose story it is. The sidekick (the second number) appears only in the beats where it has a JOB (it reacts, helps, or makes the problem worse); add the chapter's big animal next.`,
      `7. TYPE (one label per scene): GAG (the punchline), SETUP (a character puts a plan in motion), REACTION (a close-up of a funny reaction), CHASE (a chase, fast action), WIDE (a wide shot with tiny characters, a change of place; CAST: NONE, always a NEW scene with FRAME). In every 10 scenes at least 1 is REACTION or WIDE, to let the viewer breathe; keep these short and funny, never a pause.${kind === 'satire' ? ' In this roast chain prefer REACTION (the hero\'s face still wearing the marks of what just happened); use WIDE only for the landing in a new place right after a LAUNCH, never to interrupt a chase.' : ''}`,
      `8. SOUND (English): the real sounds that happen IN the scene, to be generated by the video model together with the clip, for example "boing spring, wet splat, frog gulp, duck quack, the characters gasp and giggle"; no speech, no music.`,
      extra(`THE JOKE FIRST (a scene without a joke is cut): in LAUGH choose ONE kind, then "|" and write the joke itself in ONE concrete sentence (who does what with which object, and what goes wrong), and only then stage ACTION so the joke lands visibly. Kinds: REVERSAL (the trick or trap hits the one who made it), DOMINO (a tiny act sets off a chain reaction), ESCALATE (the same trick again, bigger and sillier), MISDIRECT (the viewer expects one thing and gets another, for example the scary shadow is something tiny), SCALE (a huge reaction to a tiny cause, or a giant terrified by something small), LITERAL (a character takes something too literally or uses an object the wrong way), DEADPAN (one character stays calm or smug while chaos grows), CALLBACK (an earlier object, mark or habit returns with a new meaning), KARMA (the animal's own trait punishes it). NONE only for WIDE scenes${arc === 'ĐÁY' ? ' and in this quiet chapter' : ''}. Mix the kinds: at least three different kinds in a chapter and never more than half of its scenes with the same one. BE SPECIFIC: name the exact object, body part and sound ("the goose's beak clamps the hero's bow tie and spins him like a lasso"), never "something funny happens", "he trips" or "she gets scared". Banned unless given a surprising twist: slipping on a banana peel, falling in mud, a rake to the face, a falling anvil or piano, a pie in the face, just running away screaming. The laugh often lands on the quiet frame AFTER the chaos (a deadpan stare at the camera, one feather drifting down), so follow a big gag with a short reaction.${bible.running && arc !== 'ĐÁY' ? ' The RUNNING GAG appears once in this chapter (in the background or in a close-up) with a new twist.' : ''}`),
      extra(`CONTINUITY OF THE PICTURE (the viewer must never wonder where anything went): BECAUSE links this scene to the END of the previous one with "because" or "therefore", never "and then". Before writing ACTION, carry over from the previous END: who is where, which way everyone moves across the screen (a character running left to right keeps running left to right until a turn is shown), who is ahead and how close the chaser is, what each character holds or wears, every mark on them. A CONTINUE scene opens on a frame identical to that END and its first move is the very next movement; a NEW scene changes the camera or the place only as the direct result of that END. A prop never vanishes and never appears from nowhere: if it is used, an earlier scene showed it. A character that leaves the frame comes back from the side it left, within a scene or two. Every scene's lead character is the main character, so the thread never breaks.`),
      config.synth ? extra(`FX: extra sound-effect points placed by second within the scene (0-${config.seconds}), each written "second:tag", separated by commas, ${config.seconds <= 5 ? '1-3' : '2-6'} points per scene, at the exact second of the action. Use ONLY these tags: ${fxHelp()}. The audience group (${FX_AUDIENCE.join(', ')}) goes only AFTER a real punchline (about one scene in three), at most 1 audience tag per scene; giggle / gasp / scream are the characters' own voices.`) : null,
      arc === 'ĐÁY' ? extra(`LOW POINT CHAPTER (quiet): ${config.synth ? `FX may use ONLY the tags ${QUIET_FX.join(', ')} (0-2 points per scene); NO laugh, crowd, applause, whistle or giggle; ` : ''}TYPE may only be REACTION or WIDE.`) : null,
      extra(`TELL IT WITH PICTURES AND A POINT LINE: no narration, subtitle or dialogue, so a viewer with the SOUND OFF must still understand this scene: who wants what, who is winning or losing, who is angry, who is gloating. Every scene moves the story one step (someone gains, loses, understands or changes their mind). POINT is ONE English sentence naming that step (for example "The fox shows off the golden seed, the hamster seethes"). The SYMBOL OBJECT must appear (in a close-up or a glance) at least once in the chapter; if that does not fit, give the reason in the POINT line.`),
      extra(`NO NUMBERS IN THE PICTURE TEXT: never write seconds, timestamps or numbers inside FRAME, ACTION or END (the video model would draw them on the picture); describe timing with words (first, then, finally). Character numbers appear only in CAST.`),
      silly ? extra(`SILLY AND MISCHIEVOUS: every scene is the next goofy beat of ONE chain (a poke, a prank, a dare, a wild slip, a face-pull, a dumb escape) that grows out of what the previous scene just did, or the huge reaction to it; it moves the chapter's chain (tease, anger, chase, mishap, launch) one step; the hero always has a funny face and still wears the marks of earlier scenes; NEVER a scene where characters just stand, stare or look at each other, and NEVER a stunt that has nothing to do with the previous scene. EVERY ACTION HAS A VISIBLE MOTIVE: each character wants something the viewer can SEE (the food, revenge, to escape, to show off), and before a character does something the earlier shots already showed why; never an action without a reason. CARTOON REACTION VOCABULARY for the mishap and the reaction (pick what fits the beat and vary it): a tongue stretched like elastic, a body puffed up round, flattened like a pancake, spinning like a ball, bodybuilder muscles popping out, an X-ray skeleton flash when shocked, a hypnotised spiral stare, stuck in the ground up to the head, fur standing on end, a smug thumbs-up.`) : null,
      b === bible.total ? `Scene ${bible.total} is the ENDING scene: its FINAL frame MIRRORS the opening scene of the film (same place, same composition${opening ? `; the opening scene: ${opening}` : ''}) but with ONE detail changed that shows the character is different or what has been harvested; add the tag tada or aww to FX (applause only when the story type is roast).` : null,
      config.pace === 'fast' ? `FAST RHYTHM (each scene lasts only ${config.seconds} seconds, cut as quickly as a viral video): EACH SCENE HAS ONLY ONE action or ONE expression, readable in one second; prefer BIG FACE CLOSE-UPS (bulging eyes, a smirk, steam puffing from the nose), mixed with wide shots that show the chase; never put two gags in one scene; the movement starts from the very first moment, with no waiting set-up.` : null,
      '',
      `Reply in exactly this format for ALL scenes ${a}-${b} (do not skip a number), with NO introduction and NO explanation:`,
      'SCENE <number>',
      'JOIN: <CONTINUE or NEW>',
      'TYPE: <GAG | SETUP | REACTION | CHASE | WIDE>',
      'CAST: <character numbers, or NONE>',
      'BECAUSE: <one English sentence: because of how the previous scene ended, this scene begins like this (for scene 1 of the film write OPENING)>',
      `LAUGH: <${LAUGH_TAGS.join(' | ')} | NONE> | <the joke of this scene in ONE concrete English sentence: who does what with which object and what goes wrong>`,
      'FRAME: <English, only when JOIN is NEW>',
      'ACTION: <English>',
      'END: <English>',
      'SOUND: <English>',
      'FX: <second:tag, second:tag, ...>',
      'POINT: <one English sentence: how this scene moves the story forward>',
      `(and so on up to scene ${b}${marker ? `; the last line of the reply must be exactly one word: MSDONE${marker}` : ''})`,
      ...(ctx.fix ? ['', `FIX - the previous attempt had the errors below; rewrite ALL scenes ${want[0]}-${want[want.length - 1]} in exactly the format above:`, ctx.fix] : []),
      marker ? `MSEND${marker}` : null
    ].filter(line => line !== null).filter((line, index, all) => line !== '' || (index > 0 && all[index - 1] !== '' && index < all.length - 1)).join('\n');
  }

  const SCENE_HEAD = /^[\t ]*(?:#{1,6}[\t ]*)?(?:[-*•][\t ]*)?(?:\*\*|__)?(?:\[)?(?:canh|cảnh|scene)[\t ]*(\d+)[A-Za-z]?(?:\])?(?:\*\*|__)?[\t ]*(?:[:：.\-–—)].*)?$/i;
  const SCENE_KEYS = [
    ['join', /^(?:noi|lien ket|connect|join|link)$/], ['cast', /^(?:nv|nhan vat|cast|characters?)$/], ['kind', /^(?:loai|loai canh|kind|type|shot type)$/],
    ['frame', /^(?:khung|khung dau|frame|first frame|anh)$/], ['action', /^(?:hanh dong|chuyen dong|action|shot|motion)$/], ['end', /^(?:cuoi|khung cuoi|end|end state|trang thai cuoi)$/],
    ['sound', /^(?:am thanh|sound|audio|ambience)$/], ['fx', /^(?:hieu ung|hieu ung am thanh|fx|sfx|effects?)$/],
    ['point', /^(?:y|y chinh|dieu thay doi|buoc truyen|point|beat|story beat)$/], ['caption', /^(?:caption|english caption)$/],
    ['because', /^(?:because|cause|why|vi vay|ly do)$/], ['laugh', /^(?:laugh|joke|funny|tro hai|tro cuoi)$/]
  ];
  // «1.5:whoosh, 3:bonk 3.4 ding» → [{t, tag}] (chỉ giữ thẻ có trong danh sách, giây nằm trong clip, sắp theo giây)
  function parseFx(text, seconds = SECONDS) {
    const out = [];
    const re = /(\d+(?:[.,]\d+)?)\s*(?:s(?![a-z])|giây|sec(?![a-z]))?\s*[:=@\-–]?\s*([a-z][a-z-]*)/g;   // «3 splash» không được ăn chữ s của «splash»
    let m;
    while ((m = re.exec(String(text || '').toLowerCase()))) {
      const tag = m[2].replace(/-+$/g, '');
      if (!FX_TAGS.includes(tag)) continue;
      const t = clamp(Number(m[1].replace(',', '.')), 0, Math.max(0, seconds - 0.15));
      if (!Number.isFinite(t)) continue;
      if (out.some(e => e.tag === tag && Math.abs(e.t - t) < 0.12)) continue;
      out.push({ t: num1(t), tag });
    }
    return out.sort((x, y) => x.t - y.t).slice(0, MAX_FX);
  }
  function parseCaption(raw) {
    const source=flat(raw || '');
    if (/^none$/i.test(source)) return null;
    const m=/^(\d{1,3})\s*[-–—]\s*(\d{1,3})\s*\|\s*(.+)$/.exec(source);
    if (!m) return undefined;
    const a=Number(m[1]), b=Number(m[2]), text=m[3].trim();
    const n=text.split(/\s+/).length;
    if(a<0||b>98||b-a<20||n<2||n>10||text.length>64||
       !/^[A-Za-z0-9 ,.!?;:'’“”"()–—-]+$/.test(text)||!/[a-z]/i.test(text))return undefined;
    return {start:a/100,end:b/100,text};
  }
  function parseScenes(reply, input) {
    const config = options(input), out = [];
    let cur = null, key = null;
    const push = () => { if (cur) out.push(cur); cur = null; key = null; };
    for (const raw of String(reply || '').normalize('NFC').split(/\r?\n/)) {
      if (DONE.test(raw)) break;
      const head = SCENE_HEAD.exec(raw);
      if (head) { push(); cur = { number: Number(head[1]), raw: {} }; continue; }
      if (!cur) continue;
      const line = lineText(raw);
      const m = /^\s*(?:\*\*|__)?([^:：|\n]{1,24}?)(?:\*\*|__)?\s*[:：]\s*(?:\*\*|__)?(.*)$/.exec(line);
      const hit = m && SCENE_KEYS.find(([, re]) => re.test(norm(m[1])));
      if (hit) { key = hit[0]; cur.raw[key] = strip(m[2]); continue; }
      if (key && strip(line)) cur.raw[key] = (cur.raw[key] ? cur.raw[key] + ' ' : '') + strip(line);
    }
    push();
    const seen = new Set(), scenes = [];
    for (const s of out) {
      if (seen.has(s.number)) continue;
      const r = s.raw;
      const join = /^(?:tiep|tie p|continue|cont)/.test(norm(r.join || '')) ? 'CONTINUE' : /^(?:moi|new|cut)/.test(norm(r.join || '')) ? 'NEW' : '';
      const castRaw = String(r.cast || '').trim();
      const cast = [...new Set(castRaw.split(/[^0-9]+/).filter(Boolean).map(Number).filter(n => n > 0))].slice(0, 3);
      const noCast = !cast.length && (/^[-–—]+$/.test(castRaw) || /^(?:0|khong|none|no|n a|na|nothing|scenery|landscape|phong canh|quang canh)\b/.test(norm(castRaw)));
      seen.add(s.number);
      scenes.push({
        number: s.number, narration: '', join, cast, noCast, ...(config.international ? { caption:parseCaption(r.caption) } : {}), kind: flat(r.kind || '').slice(0, 40), frame: flat(r.frame || ''), action: flat(r.action || ''),
        end: flat(r.end || ''), sound: flat(r.sound || '').slice(0, 300), fx: parseFx(r.fx, config.seconds), point: flat(r.point || '').slice(0, 200),
        because: flat(r.because || '').slice(0, 260), laugh: parseLaugh(r.laugh).tag, joke: parseLaugh(r.laugh).joke.slice(0, 260)
      });
    }
    return scenes;
  }
  function fitNarration() { return ''; }

  function checkScenes(scenes, range, input, { castIds = [], arc = '', lenient = false } = {}) {
    const config=options(input), scripted = config.story === 'story';
    const [a, b] = range, byNumber = new Map(scenes.map(s => [s.number, s]));
    const missing = [], bad = [], issues = [];
    for (let n = a; n <= b; n++) {
      const s = byNumber.get(n);
      if (!s) { missing.push(n); continue; }
      const why = [];
      if (count(s.action) < 25) why.push('missing ACTION');
      if (config.international && !dramaticWorld(config) && animalDisguise.test([s.frame,s.action,s.end].join(' '))) why.push('do not describe the human characters with animal features');
      if(config.international&&(s.caption===undefined||(!s.caption&&n%2===1)))why.push('missing English CAPTION (startPercent-endPercent | 2–10 English words; NONE only on even-numbered scenes)');
      if (count(s.end) < 12) why.push('missing END');
      if (!s.join) why.push('missing JOIN (CONTINUE or NEW)');
      if ((s.join === 'NEW' || n === 1) && count(s.frame) < 20) why.push('a NEW scene is missing FRAME');
      if (!s.cast.length && !s.noCast) why.push('missing CAST (write the character numbers, or NONE if the scene shows only scenery / objects)');
      if (castIds.length && s.cast.some(id => !castIds.includes(id))) why.push('CAST has a number that is not in the dossier');
      // BECAUSE / LAUGH là phần nâng chất lượng kịch bản: lượt viết cuối (lenient) bỏ qua để thiếu hai dòng này không làm mất cả phim.
      if (!lenient && n > 1 && wordCount(s.because) < 5) why.push('missing BECAUSE (one sentence: because of how the previous scene ended, this scene begins like this)');
      if (scripted && !lenient && wordCount(s.point) < 5) why.push('missing POINT (state exactly what visibly changes)');
      if (!lenient && arc !== 'ĐÁY' && (scripted ? kindKey(s.kind) === 'gag' : kindKey(s.kind) !== 'quang canh' && !(s.noCast && !s.kind))) {
        if (!LAUGH_TAGS.includes(s.laugh)) why.push(`missing LAUGH (start with one kind: ${LAUGH_TAGS.join(', ')}, then "|" and the joke itself; NONE is only for WIDE scenes and the quiet low point)`);
        else if (wordCount(s.joke) < 6) why.push('LAUGH needs the joke itself in one concrete sentence after the kind (who does what with which object and what goes wrong)');
      }
      if (why.length) { bad.push(n); issues.push(`Scene ${n}: ${why.join(', ')}`); }
    }
    const seenAct = new Map();
    for (const s of scenes) { const k = norm(s.action).slice(0, 110); if (count(k) < 40) continue; if (seenAct.has(k)) {
      issues.push(`Scene ${s.number} repeats the action of scene ${seenAct.get(k)}`);
      if (scripted && !lenient && !bad.includes(s.number)) bad.push(s.number);
    } else seenAct.set(k, s.number); }
    return { ok: !missing.length && !bad.length, missing, bad, issues, budget: 0 };
  }
  // Luật cấp chương (chỉ dùng ở các lượt đầu): cà khịa – rượt đuổi thì chương leo thang / đảo chiều / gặt phải có cảnh RƯỢT thật và các pha ngố thật.
  // Mạch nối giữa các cảnh liền nhau: cảnh «nối» phải cùng nhân vật chính của cảnh trước, đầu cảnh sau phải nhặt lại thứ cuối cảnh trước để lại; nhân vật chính có mặt ở hầu hết cảnh.
  const snippet = text => flat(text).split(' ').slice(0, 22).join(' ');
  function continuityIssues(scenes, bible, before) {
    const sorted = [...scenes].sort((x, y) => x.number - y.number), out = [];
    let prev = before || null;
    for (const s of sorted) {
      if (prev && prev.number === s.number - 1 && prev.end && !s.noCast && !prev.noCast) {
        const locationChanged=bible.internationalProfile && placeName(chapterOf(bible,prev.number))!==placeName(chapterOf(bible,s.number));
        if (locationChanged && s.join==='CONTINUE') {
          out.push(`Scene ${s.number}: a change of location needs NEW and a fresh FRAME, not CONTINUE from the previous set`);
        }
        if (s.join === 'CONTINUE' && s.cast.length && prev.cast.length && !prev.cast.includes(s.cast[0])) {
          out.push(`Scene ${s.number}: JOIN is CONTINUE but its lead character was not in scene ${prev.number}; a CONTINUE scene starts from the same final frame with the same characters, so lead with a character of scene ${prev.number} or use NEW with a FRAME`);
        } else if (!(locationChanged && s.join==='NEW') && overlapOf(prev.end, `${s.frame} ${s.action}`.slice(0, 420)) < (s.join === 'CONTINUE' ? 2 : 1)) {
          out.push(`Scene ${s.number}: it does not pick up from the END of scene ${prev.number} (no character, object or place in common with: "${snippet(prev.end)}"); its first moment must be the direct result of that final frame, with the same characters, marks and props`);
        }
      }
      prev = s;
    }
    const main = bible && bible.cast && bible.cast[0] ? bible.cast[0].id : null;
    const shown = sorted.filter(s => !s.noCast && s.cast.length && kindKey(s.kind) !== 'quang canh');
    if (main != null && shown.length >= 5 && (!bible.internationalProfile || bible.internationalProfile==='comedy')) {
      const absent = shown.filter(s => !s.cast.includes(main));
      if (absent.length > Math.max(1, Math.floor(shown.length * 0.2))) out.push(`Scene ${absent[0].number}: the main character is missing from ${absent.length} of ${shown.length} scenes (scenes ${absent.map(s => s.number).slice(0, 6).join(', ')}); put the lead character (cast number ${main}) first in the CAST of every scene except WIDE ones, so the viewer always knows whose story it is`);
    }
    return out;
  }
  // Một chương toàn một kiểu đùa thì nhạt: cần ít nhất 3 kiểu, không kiểu nào quá nửa số cảnh.
  function laughIssues(scenes, range) {
    const tags = scenes.map(s => s.laugh).filter(t => LAUGH_TAGS.includes(t));
    if (tags.length < 6) return [];
    const by = new Map();
    for (const t of tags) by.set(t, (by.get(t) || 0) + 1);
    const top = [...by.entries()].sort((x, y) => y[1] - x[1])[0];
    if (by.size >= 3 && top[1] <= Math.ceil(tags.length * 0.45)) return [];
    return [`Scene ${range[0]}: the jokes of this chapter are too alike (${top[0]} in ${top[1]} of ${tags.length} scenes, only ${by.size} kind${by.size === 1 ? '' : 's'} of joke); mix at least 3 different LAUGH kinds and never more than half of the scenes with the same one`];
  }
  function checkStructure(scenes, range, config, bible, chapter, extra = {}) {
    const n = range[1] - range[0] + 1, kind = bible && STORY_CHAPTER[bible.storyKind] ? bible.storyKind : (STORY_CHAPTER[config.story] ? config.story : 'satire');
    const arc = chapter ? arcOf(bible, chapter) : '';
    const out = [];
    if (kind === 'satire' && n >= 6 && ['MỞ', 'LEO THANG', 'ĐẢO CHIỀU', 'GẶT'].includes(arc)) {
      const need = Math.ceil(n / 5), have = scenes.filter(s => kindKey(s.kind) === 'ruot').length;
      if (arc !== 'MỞ' && have < need) out.push(`Scene ${range[0]}: this whole chapter needs at least ${need} scenes of TYPE = CHASE (a real chase: the teased animal runs after the main character across the terrain; there are ${have} now); rewrite it so the chain PROVOKE -> ANGER -> CHASE -> ESCAPE TRICK -> KARMA has its full rhythm`);
      const gagsNeed = Math.ceil(n / 4), gags = scenes.filter(s => kindKey(s.kind) === 'gag').length;
      if (gags < gagsNeed) out.push(`Scene ${range[0]}: this whole chapter needs at least ${gagsNeed} scenes of TYPE = GAG (a real silly stunt or punchline; there are ${gags} now); make the characters do dumber, naughtier, more over-the-top things instead of just standing and looking at each other`);
    }
    if (scenes.length >= (config.international ? 1 : 3)) out.push(...continuityIssues(scenes, bible, extra && extra.before));
    if (config.international) {
      const known=extra.known || [];
      const body=s=>String(s.action||'').replace(/^(?:wide|medium|close[- ]up|tracking|static|low angle)(?: .{0,28})?[:;,]\s*/i,'');
      for (const [i,s] of scenes.entries()) {
        const words=contentStems(body(s));
        if (words.size<6) continue;
        const repeat=[...known,...scenes.slice(0,i)].find(other=>{
          const prev=contentStems(body(other));
          const common=overlapOf(body(s),body(other));
          return common>=6 && common/Math.max(words.size,prev.size)>=.86;
        });
        if (repeat) out.push(`Scene ${s.number}: its physical action repeats scene ${repeat.number}; keep the goal but use a different visible move and outcome, not a different camera angle`);
      }
    }
    if (kind === 'story' && !dramaticWorld(config) && arc !== 'ĐÁY' && n >= 4 && !scenes.some(s => kindKey(s.kind) === 'gag')) out.push(`Scene ${range[0]}: add one earned visual punchline that comes from the chapter's setup and changes what happens next`);
    if (!dramaticWorld(config) && arc !== 'ĐÁY') out.push(...laughIssues(scenes, range));
    return out;
  }
  function fixText(check, range) {
    const lines = [];
    if (check.missing.length) lines.push(`Missing scenes: ${check.missing.join(', ')} (you must write ALL scenes from ${range[0]} to ${range[1]}).`);
    for (const x of check.issues.slice(0, 12)) lines.push(x + '.');
    return lines.join('\n');
  }
  function assemble(bible, scenes) {
    const sorted = [...scenes].sort((a, b) => a.number - b.number);
    let run = 0;
    return sorted.map((s, i) => {
      const prev = sorted[i - 1];
      let join = s.join === 'NEW' || s.noCast || !prev || !prev.end && s.join !== 'CONTINUE' ? 'NEW' : 'CONTINUE';
      if (join === 'CONTINUE' && run >= chainMaxOf(bible.storyKind) - 1) join = 'NEW';
      // Cảnh «nối» mà toàn bộ nhân vật khác cảnh trước thì khung cuối cảnh trước không dùng được làm khung đầu (Muse báo «ảnh vẫn là lửng, ếch, quạ còn lệnh là ngỗng, lợn rừng, gấu»): cắt sang ảnh mốc mới.
      const lastCast = prev && !prev.noCast ? castIdsOf(bible, prev) : [];
      const currentCast = s.noCast ? [] : castIdsOf(bible, s);
      const haveOverlap = currentCast.some(id => lastCast.includes(id));
      const newCast = join === 'CONTINUE' && currentCast.some(id => !lastCast.includes(id));
      const sameSet = !prev || placeName(chapterOf(bible,prev.number)) === placeName(chapterOf(bible,s.number));
      const castChanged=currentCast.length!==lastCast.length || currentCast.some(id=>!lastCast.includes(id));
      if (newCast || bible.internationalProfile && (!sameSet || castChanged)) join = 'NEW';
      let frame = s.frame;
      if (join === 'NEW' && count(frame) < 20 && (bible.storyKind === 'story' || (newCast && haveOverlap))) frame = `Still opening arrangement before the first movement: ${flat(s.action).slice(0, 300)}`;
      if (join === 'NEW' && count(frame) < 20) frame = prev && prev.end && !newCast ? `The same moment right after: ${prev.end}` : flat(s.action).slice(0, 300);
      // Cảnh «cắt» nhưng vẫn cùng nhân vật với cảnh trước: ghi lại khung cuối cảnh trước để ảnh mốc vẽ ĐÚNG khoảnh khắc kế tiếp (cùng vết sưng, bùn, lông ướt…), không vẽ một cảnh rời.
      const after = join === 'NEW' && prev && prev.end && haveOverlap && (!bible.internationalProfile || (sameSet && !castChanged)) ? flat(prev.end).slice(0, 400) : '';
      run = join === 'CONTINUE' ? run + 1 : 0;
      let fx = Array.isArray(s.fx) ? s.fx : [];
      if (arcOf(bible, chapterOf(bible, s.number)) === 'ĐÁY') fx = fx.filter(e => QUIET_FX.includes(e.tag));   // chương lặng: không tiếng cười, vỗ tay
      return { ...s, narration: '', join, frame, fx, ...(after ? { after } : { after: undefined }) };
    });
  }

  // ---------- Prompt hình và clip (tiếng Anh) ----------
  const IMG_RATIO = { '16:9': 'Horizontal 16:9 widescreen image.', '9:16': 'Vertical 9:16 portrait image (full-screen phone picture).' };
  const VID_RATIO = { '16:9': 'Horizontal 16:9 widescreen video.', '9:16': 'Vertical 9:16 portrait video (full-screen phone video).' };
  const STYLE = 'Look: a premium 3D animated family comedy short in the style of a major animation studio: appealing rounded character design, big expressive eyes, detailed skin / fur / feather textures, rich saturated colors, soft cinematic lighting, shallow depth of field. It must look like a high-end 3D animated film, not live action, not a painting, not low-poly.';
  const STYLE_WIDE = 'Look: a premium 3D animated family comedy short in the style of a major animation studio: a lush wide establishing shot with tiny characters in a detailed environment, rich saturated colors, soft cinematic lighting, deep focus. It must look like a high-end 3D animated film, not live action, not a painting, not low-poly.';
  // Loại cảnh Muse viết bằng tiếng Anh (GAG, SETUP, REACTION, CHASE, WIDE) hoặc tiếng Việt cũ → khóa nội bộ.
  const KIND_ALIAS = [[/^(?:wide|establishing|scenery|quang canh|xa)\b/, 'quang canh'], [/^(?:chase|pursuit|ruot|duoi)\b/, 'ruot'], [/^(?:reaction|react|phan ung)\b/, 'phan ung'], [/^(?:gag|punchline|stunt)\b/, 'gag'], [/^(?:setup|set up|scheme)\b/, 'setup']];
  const kindKey = k => { const t = String(k || '').normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/đ/g, 'd').toLowerCase().trim(); const hit = KIND_ALIAS.find(([re]) => re.test(t)); return hit ? hit[1] : t; };
  const styleOf = scene => scene && (/^quang canh$/.test(kindKey(scene.kind)) || (scene.noCast && !scene.kind)) ? STYLE_WIDE : STYLE;
  const NO_TEXT = 'No text, lettering, numbers, logos, watermarks or captions anywhere.';
  const SAFE = 'Family-friendly slapstick only: no blood, no gore, no weapons, no real injury; every impact is comic (squash and stretch, dizzy swirling eyes, little stars, a puff of dust).';
  const NO_SPEECH = 'No dialogue: the characters act only with body language, facial expressions and non-verbal sounds (gasps, giggles, yelps, laughs, grunts); no words, no speech, no narration, no singing, no background music.';
  const CONSIST = 'Consistency: every character keeps exactly the same design, size, colors and proportions in every shot; no morphing, no extra or missing limbs, nothing appears or disappears by itself.';

  const castById = (bible, id) => bible.cast.find(c => c.id === id);
  const castIdsOf = (bible, scene) => {   // nhân vật chính luôn đứng ĐẦU danh sách: ảnh nhân vật đính kèm có hạn (MAX_REFS), phải ưu tiên chính nó để không đổi dáng giữa các cảnh
    const ids = (scene.cast && scene.cast.length ? scene.cast : [bible.cast[0].id]).filter(id => castById(bible, id)), main = bible.cast[0].id;
    return ids.includes(main) ? [main, ...ids.filter(id => id !== main)] : ids;
  };
  function castLocks(bible, scene) {
    if (scene.noCast) return 'SUBJECT: the main characters of the film are NOT in this shot unless the SHOT text says so; the subject is exactly what the SHOT describes (scenery, objects or tiny distant characters).';
    const ids = castIdsOf(bible, scene), rows = (ids.length ? ids : [bible.cast[0].id]).map(id => castById(bible, id));
    return 'CHARACTERS (identical in every shot, never change): ' + rows.map(c => `[${c.role}] ${c.lock}`).join(' ');
  }
  const worldLine = bible => `WORLD (identical in every shot of this film unless the time of day changes): ${bible.world}`;
  const placeLine = chapter => chapter && chapter.place ? `SET of this part of the film (the same place in every shot of this chapter: the same objects in the same positions, the same water, plants and light direction): ${chapter.place}` : '';
  const timeLine = chapter => chapter && chapter.time ? `Time of day: ${chapter.time}.` : '';
  const symbolLine = bible => bible && bible.symbol ? `RECURRING OBJECT (only if it appears in this shot, it must look exactly like this every time): ${bible.symbol}` : '';
  function moodLine(bible, chapter) {
    const arc = chapter ? arcOf(bible, chapter) : '';
    if (arc === 'ĐÁY') return 'Mood: a quiet, tender, slightly sad moment: soft dimmer light, slow gentle camera, no slapstick and no rushing around; the face and posture of the character show the feeling clearly.';
    if (arc === 'KẾT') return 'Mood: warm golden light, calm and satisfying; the characters move gently.';
    if (arc === 'ĐẢO CHIỀU') return 'Mood: a sudden turn: a clear beat of surprise, the character freezes and the expression changes slowly and readably.';
    if (bible && bible.storyKind === 'satire') return 'Energy: mischievous, over-the-top cartoon slapstick: exaggerated squash and stretch, huge goofy expressions, snappy fast motion.';
    return '';
  }

  function castImagePrompt(config, bible, c) {
    return [
      IMG_RATIO[config.aspect],
      `A full-body 3D animated character portrait of one character, standing in a relaxed friendly pose, facing slightly toward the camera, so that every design detail is clearly visible: ${c.lock}`,
      `Soft out-of-focus background taken from this world: ${bible.world}`,
      config.international && !dramaticWorld(config) ? 'The subject is an adult human with normal human facial anatomy. No animal head, muzzle, ears or tail.' : '',
      STYLE, NO_TEXT
    ].filter(Boolean).join('\n');
  }
  function coverPrompt(config, bible) {
    return [
      IMG_RATIO[config.aspect],
      `A single funny, eye-catching 3D animated comedy picture for the cover of a short film: ${bible.cover || bible.cast[0].lock}`,
      worldLine(bible), `Character identity (keep exactly): ${bible.cast[0].lock}`,
      'Bright cheerful light, strong composition with clear empty space for a title to be added later.',
      STYLE, NO_TEXT
    ].join('\n');
  }
  // Mốc giây («0-3s», «at 4s», «shot number 5»…) trong lời nhắc làm mô hình video vẽ cả chữ số lên hình; chuyển thành lời, không để lại số.
  function plainTimes(text) {
    return String(text || '')
      .replace(/\(?\b\d+(?:\.\d+)?\s*(?:-|–|—|to)\s*\d+(?:\.\d+)?\s*(?:s|sec|secs|seconds)\b\)?\s*[:,.\-–]?\s*/gi, '')
      .replace(/\b(?:at|by|around|after|within|for|in the last|in the first)\s+\d+(?:\.\d+)?\s*(?:s|sec|secs|seconds?)\b/gi, m => /^(?:for|in the last|in the first)/i.test(m) ? m.replace(/\d+(?:\.\d+)?\s*(?:s|sec|secs|seconds?)/i, 'a moment') : '')
      .replace(/\b\d+(?:\.\d+)?\s*(?:s|sec|secs|seconds?)\b/gi, 'a moment')
      .replace(/\b(shot|scene|clip|frame)\s*(?:number|no\.?|#)?\s*\d+\b/gi, '$1')
      .replace(/\s{2,}/g, ' ').replace(/\s+([,.;:])/g, '$1').trim();
  }
  function keyframePrompt(config, bible, scene, chapter, { hasRef = 0, hasPrev = false, samePlace = true, referenceActors = [] } = {}) {
    const refs = Number(hasRef) || 0;
    return [
      IMG_RATIO[config.aspect],
      `First frame of a 3D animated comedy shot: ${plainTimes(scene.frame)}`,
      scene.after ? `CONTINUITY: this picture is the VERY NEXT MOMENT after the previous shot, which ended like this: ${plainTimes(scene.after)} The same characters must look exactly as they did at the end of that shot, including every mark on them (swelling, dirt, wet fur, a bent or missing accessory); only the place or the camera changes, as the direct result of that moment.` : '',
      castLocks(bible, scene), worldLine(bible), placeLine(chapter), timeLine(chapter), symbolLine(bible), moodLine(bible, chapter),
      refs ? `The ${hasPrev ? 'first ' : ''}${refs > 1 ? 'attached images show the characters in the same order as listed in CHARACTERS' : 'attached image shows the character'}: keep each character exactly the same (the same face, size, colors and markings). Take only the identity from ${refs > 1 ? 'them' : 'it'}: the pose, place, light and camera are the new ones described above.` : '',
      referenceActors.length === 1 && hasPrev ? `The first portrait identifies [${referenceActors[0].role}] only. Use the previous frame for the returning characters already visible there.` : '',
      hasPrev && !samePlace ? 'The LAST image is the previous shot. Carry over only character identity, clothes, marks and props in transit; replace the old background and light with the new place explicitly described above.' : hasPrev ? `The LAST attached image is the FINAL FRAME of the previous shot. Keep from it the same place layout, props, light, and every mark on the characters (swelling, dirt, wet fur, a bent or missing accessory), and the same positions of everything that does not move; only the camera angle and framing change, as described above.` : '',
      config.international && !dramaticWorld(config) ? "Only the named adult humans, with human heads and faces." : "",
      styleOf(scene), SAFE, NO_TEXT
    ].filter(Boolean).join('\n');
  }
  function clipPrompt(config, bible, scene, chapter, { first = false } = {}) {
    return [
      VID_RATIO[config.aspect],
      `Create a ${config.seconds}-second 3D animated comedy video clip (one single continuous shot, no cuts), aspect ratio ${config.aspect}, that starts EXACTLY from the attached image (it is the first frame of the video).`,
      `SHOT: ${plainTimes(scene.action)}`,
      bible.storyKind === 'story' ? 'Stage only the action above. Show the important prop and the contact or choice clearly; keep the result readable before ending. Do not improvise a second stunt, generic fall, or extra character.' : '',
      scene.end ? `By the end of the clip: ${plainTimes(scene.end)}` : '',
      castLocks(bible, scene), worldLine(bible), placeLine(chapter), timeLine(chapter), symbolLine(bible), moodLine(bible, chapter),
      first ? '' : 'This clip continues directly from the previous clip without any jump: the same characters keep the same positions, poses and expressions as in the attached frame, and the action goes on from there.',
      'Do not cut to another scene or angle; the camera stays in one continuous take. Keep the screen direction of the movement the story already established (a character running left to right keeps running left to right) and the same light.',
      scene.sound ? `Sound: ${scene.sound}.` : 'Sound: cartoon sound effects matching the action.',
      config.international && !dramaticWorld(config) ? "Maintain the adult human faces from the reference. No animal substitution." : "",
      styleOf(scene), CONSIST, SAFE, NO_SPEECH, NO_TEXT
    ].filter(Boolean).join('\n');
  }

  // Cảnh bị Muse chặn: thử lại y nguyên vẫn bị chặn nên làm dịu lời lẽ, rồi bỏ hẳn va chạm.
  const POLICY_ERROR = /policy|chính sách|vi phạm|not allowed|không được phép|content (?:was )?(?:blocked|violat)|nội dung|safety|an toàn|sensitive|nhạy cảm|rejected|từ chối|unable to (?:generate|create)|can'?t (?:generate|create)/i;
  const isPolicyError = text => POLICY_ERROR.test(String(text || ''));
  const SOFTEN = [
    [/\b(?:kills?|killing|killed|dies|die|dead|dying)\b/gi, 'faints'], [/\b(?:blood\w*|gore|gory)\b/gi, ''], [/\b(?:punch(?:es|ed|ing)?|kicks?|kicked|kicking|hits?|hitting|slaps?|slapped|smash(?:es|ed|ing)?|slam(?:s|med|ming)?)\b/gi, 'bonks'],
    [/\b(?:explod\w+|blasts?|bomb\w*)\b/gi, 'poofs'], [/\b(?:weapons?|guns?|knife|knives|swords?|spears?|axe)\b/gi, 'stick'], [/\b(?:electrocut\w+|shock(?:ed|s)?)\b/gi, 'tingles with comic static'],
    [/\b(?:attacks?|attacking|attacked|fights?|fighting)\b/gi, 'squabbles'], [/\b(?:violent|violently|brutal|brutally|savage|savagely)\b/gi, 'clumsy']
  ];
  const SAFE_RETRY_1 = 'SAFETY REWRITE: gentle cartoon comedy; the characters only bump, tumble and look surprised; no injury of any kind is shown.';
  const SAFE_RETRY_2 = 'SAFETY REWRITE: show only the characters walking, eating, looking at each other and reacting with funny faces; no contact between characters at all.';
  function safeRetryPrompt(prompt, attempt = 1) {
    const kept = String(prompt || '').split('\n').filter(l => !l.startsWith('SAFETY REWRITE:'));
    const soft = kept.map(l => /^(?:SHOT|By the last second|First frame)/.test(l) ? SOFTEN.reduce((t, [re, to]) => t.replace(re, to), l).replace(/ {2,}/g, ' ') : l);
    return soft.join('\n').trim() + '\n' + (Number(attempt) >= 2 ? SAFE_RETRY_2 : SAFE_RETRY_1);
  }

  // ---------- Hàng đợi việc ----------
  function chapterOf(bible, n) { return bible.chapters.find(c => n >= c.from && n <= c.to) || bible.chapters[bible.chapters.length - 1]; }
  function buildJobs(input, bible, scenesIn, { storyId } = {}) {
    const config = options(input), scenes = assemble(bible, scenesIn), jobs = [];
    const base = { kind: KIND, storyId };
    const portraits = bible.cast.slice(0, MAX_CAST);
    const portraitNo = id => { const i = portraits.findIndex(c => c.id === id); return i < 0 ? 0 : CAST_BASE + 1 + i; };
    portraits.forEach((c, i) => jobs.push({ ...base, phase: 'image', number: CAST_BASE + 1 + i, title: `Nhân vật ${c.id} · ${c.role}`, prompt: castImagePrompt(config, bible, c), references: [], needs: [], refList: [] }));
    scenes.forEach((s, index) => {
      const chapter = chapterOf(bible, s.number), title = `Cảnh ${s.number} · ${chapter.title}`;
      const first = s.join === 'NEW';
      // Cảnh «cắt» nhưng cùng nhân vật với cảnh trước (s.after): đính kèm khung cuối THẬT của clip trước làm ảnh tham chiếu, để ảnh mốc giữ đúng nơi chốn, đồ vật và vết tích; chỉ còn chỗ cho ảnh nhân vật chính.
      const prevScene = scenes[index - 1], chained = Boolean(first && s.after && prevScene && !s.noCast);
      const ids = s.noCast ? [] : castIdsOf(bible, s);
      const prior = chained ? castIdsOf(bible, prevScene) : [];
      // The previous frame already anchors returning characters, so use the remaining
      // portrait slot for the actor entering the shot instead of attaching the lead twice.
      const ordered = chained ? [...ids.filter(id => !prior.includes(id)), ...ids.filter(id => prior.includes(id))] : ids;
      const referenceActors = [...new Set(ordered)].map(id => castById(bible, id)).filter(c => c && portraitNo(c.id)).slice(0, chained ? MAX_REFS - 1 : MAX_REFS);
      const leads = referenceActors.map(c => portraitNo(c.id));
      if (first) {
        const prevRef = chained ? [{ phase: 'clip', number: prevScene.number, part: 'lastFrame' }] : [];
        jobs.push({
          ...base, phase: 'image', number: s.number, title: `${title} · ảnh mốc`, prompt: keyframePrompt(config, bible, s, chapter, { hasRef: leads.length, hasPrev: chained, referenceActors, samePlace: !prevScene || chapterOf(bible, prevScene.number).place === chapter.place }), references: [],
          needs: [...leads.map(n => ({ phase: 'image', number: n })), ...(chained ? [{ phase: 'clip', number: prevScene.number }] : [])],
          refList: [...leads.map(n => ({ phase: 'image', number: n })), ...prevRef]
        });
      }
      jobs.push({
        ...base, phase: 'clip', number: s.number, title, prompt: clipPrompt(config, bible, s, chapter, { first }), durationSeconds: config.seconds, voiceover: '', source: '', references: [],
        needs: first ? [{ phase: 'image', number: s.number }] : [{ phase: 'clip', number: s.number - 1 }],
        refList: first ? [{ phase: 'image', number: s.number }] : [{ phase: 'clip', number: s.number - 1, part: 'lastFrame' }]
      });
    });
    jobs.push({ ...base, phase: 'image', number: COVER_NUMBER, title: 'Ảnh bìa', prompt: coverPrompt(config, bible), references: [], needs: [], refList: [] });
    return jobs;
  }

  // ---------- Ghi chú đi kèm video ----------
  function notesText(config, bible, scenes, { builtAt = '' } = {}) {
    const lines = [
      `${bible.title}`, '',
      `Ý tưởng: ${bible.premise || config.topic || bible.title}`,
      ...(bible.storyKind ? [`Kiểu truyện: ${STORY_NAMES[bible.storyKind] || bible.storyKind}`] : []),
      ...(bible.moral ? [`Điều người xem mang về: ${bible.moral}`] : []),
      `Số cảnh: ${scenes.length} · khoảng ${config.minutes} phút · phim hoạt hình 3D hài không lời`, '',
      'NHÂN VẬT:',
      ...bible.cast.map(c => `- ${c.role}${c.kind ? ' (' + c.kind + ')' : ''}`), '',
      'CỐT TRUYỆN:', bible.plot || '', '',
      'CÁC CHƯƠNG:',
      ...bible.chapters.map(c => `${c.n}. ${c.title} (cảnh ${c.from}–${c.to}): ${c.beats}`), '',
      'NHẮC KHI ĐĂNG:',
      '- Hình, clip và âm thanh do AI tạo ra: bật mục khai báo «nội dung bị thay đổi hoặc tổng hợp» khi đăng lên YouTube và ghi rõ trong mô tả.',
      '- Mỗi phim nên có nhân vật và câu chuyện riêng; tránh đăng hàng loạt phim giống hệt nhau về dàn ý và gag.',
      '- Nhạc nền và hiệu ứng do tool tự tổng hợp bằng mã (không dùng bài hát nào). Nếu bạn thêm file âm thanh riêng vào thư mục AmThanh thì tự kiểm tra bản quyền của những file đó.'
    ];
    if (builtAt) lines.push('', `Dựng lúc: ${builtAt}`);
    return lines.join('\n');
  }

  return {
    STORY_KEYS, STORY_NAMES, ARCS, QUIET_FX, arcDefaults, arcOf, checkStructure, plainTimes,
    PACES, PACE_SECONDS, PACE_MINUTES, MINUTES_FAST,
    GENRE, KIND, ASPECTS, MINUTES, SECONDS, MAX_CHAIN, MAX_CHAIN_SATIRE, chainMaxOf, PART_SCENES, MAX_CHAPTER, MIN_CHAPTER, CAST_BASE, MAX_CAST, COVER_NUMBER, MAX_REFS, MAX_FX,
    FX_TAGS, FX_FOLEY, FX_VOICE, FX_AUDIENCE, TAIL: 0, RATES: { vi: 20 }, LANGS: { vi: 'tiếng Việt' }, ENGLISH_NAME: { vi: 'Vietnamese' },
    sceneCount, clipSecondsOf: () => SECONDS, budgetChars: () => 0, highlightCount: () => 3, options, problems, slug, storyIdBase,
    buildBibleInstruction, parseBible, normalizeChapters, buildChapterInstruction, parseScenes, parseFx, fitNarration, checkScenes, fixText, assemble,
    castImagePrompt, coverPrompt, keyframePrompt, clipPrompt, isPolicyError, safeRetryPrompt, chapterOf, buildJobs, notesText
  };
});
