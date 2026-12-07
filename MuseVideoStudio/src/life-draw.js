/* Tab «Truyện đời thường»: bộ vẽ canvas đọc dòng thời gian (JSON) rồi vẽ từng khung hình.
   Phong cách tranh minh họa phẳng: nét mực hơi lệch, màu loang viền đậm, giấy có hạt. Chạy trong cửa sổ ẩn hoặc trình duyệt thường.
   Dùng:  const R = lifeDraw.create({ canvas }); R.setTimeline(tl); R.drawFrame(t);   (tl: xem life-plan.js, compile) */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.lifeDraw = factory();
})(typeof window !== 'undefined' ? window : globalThis, function () {
  'use strict';
  const FLOOR = 980;
  const TRANS = 0.75;          // giây chuyển giữa hai tư thế liên tiếp
  const FADE = 0.4;            // giây mờ vào/ra giữa hai cảnh

  const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
  const ease = t => { t = clamp(t); return t * t * (3 - 2 * t); };
  const lerp = (a, b, t) => a + (b - a) * t;
  const seg = (t, a, b) => ease((t - a) / (b - a));
  const lerp2 = (p, q, t) => [lerp(p[0], q[0], t), lerp(p[1], q[1], t)];
  // Per-foot contacts based on path progress (not the wall clock). The planted
  // foot stays at the same world coordinate, even when frames render out of order.
  function plantedGait(from,to,progress,scale=1,elder=false){
    const u=clamp(progress), dist=Math.abs(to-from), count=Math.max(2,Math.ceil(dist/((elder?53:66)*scale)));
    const tick=u*(count+1), facing=to<from?-1:1, feet=[];
    let support=-1, swing=0;
    for(let foot=0;foot<2;foot++){
      let p=from, lift=0;
      for(let j=0;j<=count;j++){
        if(j%2!==foot || tick<j)continue;
        // Last step brings the back foot under the hip instead of sliding in.
        const goal=lerp(from,to,Math.min(1,(j+1)/count));
        const k=clamp(tick-j);
        if(k<1){p=lerp(p,goal,ease(k));lift=Math.sin(Math.PI*k)*(elder?18:25)*scale;support=1-foot;swing=lift;}
        else p=goal;
      }
      feet.push([p+(foot?32:-27)*scale+facing*5,FLOOR-4-lift]);
    }
    return {feet, support, swing, facing};
  }
  function rng(s) { return function () { s |= 0; s = s + 0x6D2B79F5 | 0; let t = Math.imul(s ^ s >>> 15, 1 | s); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
  function jit(seed, i) { const v = Math.sin(seed * 127.1 + i * 311.7) * 43758.5453; return (v - Math.floor(v)) * 2 - 1; }
  function hashStr(s) { let h = 2166136261; for (const c of String(s)) { h ^= c.charCodeAt(0); h = Math.imul(h, 16777619); } return (h >>> 0) % 100000; }
  function shade(col, k) {
    col = String(col); let r, g, b;
    if (col[0] === '#') { let h = col.slice(1); if (h.length === 3) h = h[0] + h[0] + h[1] + h[1] + h[2] + h[2]; const n = parseInt(h, 16); r = n >> 16; g = (n >> 8) & 255; b = n & 255; }
    else { const m = col.match(/[\d.]+/g) || []; r = +m[0] || 0; g = +m[1] || 0; b = +m[2] || 0; }
    const f = k >= 0 ? (1 - k) : 1, add = k < 0 ? -k : 0;
    return 'rgb(' + Math.round(r * f + 255 * add) + ',' + Math.round(g * f + 255 * add) + ',' + Math.round(b * f + 255 * add) + ')';
  }

  // ------------------------------------------------------------------ KIỂU VẼ (chọn ở tab; timeline.style)
  // wash: cách tô từng mảnh; boil: số lần/giây nét vẽ «sôi» nhẹ (0 = đứng yên, mượt); brads: đinh khớp; light/dust/tooth: độ đậm ánh sáng, bụi, hạt giấy; sepia: phim cũ.
  const STYLES = {
    clear: { label: 'Nét rõ Full HD', wash: 'flat', boil: 0, brads: false, soft: true, volume: true, light: .12, dust: 0, tooth: 0, dof: 0, clear: true },
    paper: { label: 'Rạp giấy cắt', wash: 'paper', boil: 0, brads: true, light: 1, dust: 1, tooth: 0.9, dof: 1 },
    ink: { label: 'Tranh mực phẳng', wash: 'ink', boil: 0, brads: false, light: 0.65, dust: 0.6, tooth: 0.75, dof: 0 },
    water: { label: 'Màu nước', wash: 'water', boil: 5, brads: false, soft: true, volume: true, light: 0.85, dust: 0.9, tooth: 0.87, dof: 1 },
    crayon: { label: 'Bút sáp', wash: 'crayon', boil: 6, brads: false, light: 0.8, dust: 0.5, tooth: 1.1, dof: 0 },
    flat: { label: 'Hoạt hình phẳng', wash: 'flat', boil: 0, brads: false, soft: true, volume: true, light: 0.4, dust: 0.45, tooth: 0.1, dof: 1 },
    felt: { label: 'Vải nỉ khâu tay', wash: 'felt', boil: 0, brads: false, button: true, light: 0.92, dust: 0.8, tooth: 0.5, dof: 1 },
    film: { label: 'Phim cũ (sepia)', wash: 'paper', boil: 0, brads: true, light: 0.9, dust: 1.3, tooth: 1.2, dof: 1, sepia: 1 }
  };

  // ------------------------------------------------------------------ vai: ngoại hình
  const SKINS = ['#ecc2a0', '#d9a77f', '#c9946f', '#e6b995', '#f0c9a8', '#b9825e'];
  const TOPS = ['#c97f86', '#6a9a97', '#d1a24d', '#8a6a8f', '#7f9bb5', '#a8745a', '#7a8f5a', '#b5646b'];
  const ROLES = {
    elder_man: { top: '#32506f', legs: '#4c4c55', shoe: '#4a3426', skin: '#ecc2a0', hair: '#bdbbb4', brow: '#8d8a84', hairStyle: 'short', old: true, scarf: '#d9a441', satchel: true, hem: 64, armL: [150, 140] },
    elder_woman: { top: '#2f7f86', legs: '#5a5560', shoe: '#3b3238', skin: '#f0c9a8', hair: '#cfcfd2', brow: '#9a9a9e', hairStyle: 'bob', old: true, hem: 40, cane: true },
    young_man: { top: '#5a5d66', legs: '#4f6f9c', shoe: '#e8e2d4', skin: '#d9a77f', hair: '#2b2623', hairStyle: 'messy', backpack: '#2f5d4a', hp: true },
    young_woman: { top: '#c97f86', legs: '#4a4552', shoe: '#e8e2d4', skin: '#f0c9a8', hair: '#4a2f26', hairStyle: 'long' },
    man: { top: '#7a8f5a', legs: '#4a4f5c', shoe: '#3b3238', skin: '#e6b995', hair: '#3a2e28', hairStyle: 'short' },
    woman: { top: '#8a6a8f', legs: '#4a4552', shoe: '#3b3238', skin: '#e2b48f', hair: '#6b4a3a', hairStyle: 'long' },
    friend: { top: '#b5464b', legs: '#4a4552', shoe: '#3b3238', skin: '#f0c9a8', hair: '#c9c6c0', hairStyle: 'bob', old: true, glasses: true, scarf: '#c0392b' },
    clerk: { top: '#f1e8d6', legs: '#4a4f5c', shoe: '#3b3238', skin: '#e2b48f', hair: '#2e2926', hairStyle: 'bun', lanyard: '#3f6fa6' },
    colleague: { top: '#efe5d0', legs: '#4a4f5c', shoe: '#f2f0ea', skin: '#e9bf9c', hair: '#8a4a2c', hairStyle: 'ponytail' },
    child: { top: '#e0a23c', legs: '#4f6f9c', shoe: '#c9564a', skin: '#ecc2a0', hair: '#3a2b24', hairStyle: 'short', scale: 0.72 }
  };
  const ROLE_ALIAS = { narrator: 'elder_man', me: 'elder_man', grandpa: 'elder_man', old_man: 'elder_man', elderly_man: 'elder_man', grandma: 'elder_woman', old_woman: 'elder_woman', elderly_woman: 'elder_woman', boy: 'young_man', teen: 'young_man', girl: 'young_woman', teenager: 'young_man', waiter: 'man', friend_woman: 'friend', staff: 'clerk', kid: 'child' };
  function roleOf(name, id) {
    const key = ROLES[name] ? name : (ROLE_ALIAS[String(name || '').toLowerCase()] || ((/wom|girl|she|lady|mother|mom|wife/i.test(name + ' ' + id)) ? 'woman' : 'man'));
    const base = ROLES[key], h = hashStr(id + key), out = Object.assign({}, base);
    if (!base.fixed && (key === 'man' || key === 'woman')) { out.top = TOPS[h % TOPS.length]; out.skin = SKINS[(h >> 3) % SKINS.length]; }
    return Object.assign({ key }, out);
  }

  // Tạo dáng và phối đồ theo nhân vật; không đổi giữa các cảnh trong cùng truyện.
  const CLOTHES = {
    elder_man: [['#345a60','#51505c','#6b4a36'],['#596479','#4d4e58','#543e38'],['#7b594d','#514a51','#5b422f'],['#566e58','#454e56','#5a4430']],
    elder_woman: [['#885f72','#505361','#674c42'],['#487b75','#5f5b6b','#58443e'],['#a07483','#5d5862','#5d4540'],['#706183','#515867','#5e4744']],
    friend: [['#a45f57','#505865','#5b493f'],['#557772','#665b66','#584137'],['#86697c','#525965','#5a4640']]
  };
  const PROFILE = {
    elder_man:{ face:61,jaw:44,chin:68,shoulder:70,waist:71,hip:73, lapel:0 },
    elder_woman:{ face:56,jaw:38,chin:62,shoulder:63,waist:59,hip:72, lapel:1 },
    friend:{ face:55,jaw:39,chin:63,shoulder:64,waist:61,hip:73, lapel:1 },
    child:{ face:56,jaw:43,chin:58,shoulder:58,waist:63,hip:66, lapel:0 },
    default:{ face:57,jaw:39,chin:65,shoulder:65,waist:62,hip:70, lapel:0 }
  };
  function portraitPalette(role, id, seed) {
    const p = roleOf(role,id), variants = CLOTHES[p.key];
    const h = hashStr(id + '/' + p.key + '/' + seed);
    if (!variants) {
      // Even two supporting characters in the same role need distinguishable
      // silhouettes. Derive the look from character ID and film, not scene number.
      const n=(h>>>4)%4, base=PROFILE[p.key]||PROFILE.default;
      const profile={...base,face:base.face+[-4,0,3,6][n],jaw:base.jaw+[-3,3,5,0][n],
        chin:base.chin+[2,-1,3,-3][n],shoulder:base.shoulder+[0,-2,4,2][n],waist:base.waist+[2,-1,0,3][n]};
      const cuts={short:['crop','crest','temple','sweep'],messy:['crest','sweep','crop','temple'],
        long:['waves','sweepbob','bob','sweep'],bun:['knot','knot','sweepbob','bob'],ponytail:['bob','sweepbob','sweep','crest']};
      const trimTop=p.key==='clerk'?['#f1e8d6','#e2e7ed','#d7e5df','#eadfda'][h%4]:TOPS[h%TOPS.length];
      return {...p,profile,top:trimTop,elderStyle:(cuts[p.hairStyle]||cuts.short)[n],
        eyeColor:['#59423b','#67514b','#58605b','#4a3a36'][(h>>>3)%4]};
    }
    const [top, legs, shoe] = variants[h % variants.length];
    const n=(h>>>4)%4, isMan=p.key==='elder_man';
    const style=isMan?['sweep','crop','crest','temple'][n]:['bob','waves','knot','sweepbob'][n];
    const base=PROFILE[p.key]||PROFILE.default;
    const profile={...base,face:base.face+[-4,2,5,0][n],jaw:base.jaw+[-5,4,1,-2][n],chin:base.chin+[2,-1,4,-2][n],
      shoulder:base.shoulder+[-2,4,0,-1][n],waist:base.waist+[2,4,-2,1][n]};
    return { ...p, top, legs, shoe, profile, elderStyle:style, eyeColor:['#59423b','#67514b','#58605b','#4a3a36'][(h>>>3)%4],
      glasses:p.glasses||n===3, cardigan:n<2||p.key==='friend', satchel:false, scarf: h % 5 === 1 && p.key === 'friend' ? '#c1846b' : '',
      skin: ['#e9bd9c','#d9aa8b','#e1b799','#edc7a8'][h % 4], hair: ['#b9b4ad','#cecbc4','#b5b2b8','#c5bdba'][(h>>2) % 4] || p.hair };
  }

  // ------------------------------------------------------------------ nét mặt
  const FACES = {
    neutral: { mouth: 'flat', brow: 0, eye: 1 }, smile: { mouth: 'smile', brow: 0.15, eye: 1 }, grin: { mouth: 'grin', brow: 0.55, eye: 1.05 },
    surprise: { mouth: 'o', brow: 1, eye: 1.35 }, worried: { mouth: 'flat', brow: 0.1, eye: 1, worry: 1 }, stiff: { mouth: 'stiff', brow: 0.1, eye: 1, worry: 1 },
    sad: { mouth: 'sad', brow: 0.2, eye: 1, worry: 1 }, laugh: { mouth: 'grin', brow: 0.7, eye: 1, shut: true }, think: { mouth: 'flat', brow: 0.5, eye: 1, worry: 0 },
    sleepy: { mouth: 'flat', brow: 0, eye: 1, shut: true }
  };
  const FACE_ALIAS = { happy: 'smile', glad: 'smile', shocked: 'surprise', surprised: 'surprise', embarrassed: 'stiff', awkward: 'stiff', angry: 'stiff', upset: 'sad', tired: 'sleepy', laughing: 'laugh', thoughtful: 'think', nervous: 'worried', warm: 'smile', proud: 'smile', calm: 'neutral', curious: 'think' };
  const faceOf = name => FACES[name] || FACES[FACE_ALIAS[name]] || FACES.neutral;

  // ------------------------------------------------------------------ tư thế (số liệu đã chuẩn hóa)
  // hl/hr: vị trí tay (tính trong handAt); sit: 0 đứng .. 1 ngồi; down: cúi nhìn xuống; walk: bước đi
  const POSES = {
    stand: { sit: 0, hl: 'rest', hr: 'rest' },
    stand_rail: { sit: 0, hl: 'rail', hr: 'rest' },
    stand_cup: { sit: 0, hl: 'rest', hr: 'cup', hold: 'cup' },
    stand_sip: { sit: 0, hl: 'rest', hr: 'sip', hold: 'cup', sip: true },
    sit_sip: { sit: 1, hl: 'lap', hr: 'sip', hold: 'cup', sip: true },
    stand_rail_cup: { sit: 0, hl: 'rail', hr: 'cup', hold: 'cup' },
    stand_phone: { sit: 0, hl: 'phone_s', hr: 'phone_s', down: 1, hold: 'phone' },
    sit: { sit: 1, hl: 'lap', hr: 'lap' },
    sit_phone: { sit: 1, hl: 'phone', hr: 'phone', down: 1, hold: 'phone' },
    sit_table: { sit: 1, hl: 'table', hr: 'table' },
    sit_cup: { sit: 1, hl: 'table', hr: 'cup_t', hold: 'cup' },
    offer: { sit: 0, hl: 'offer', hr: 'rest' },
    offer_seated: { sit: 1, hl: 'reach', hr: 'table' },
    wave: { sit: 0, hl: 'rest', hr: 'wave' },
    wave_rail_cup: { sit: 0, hl: 'carry_cup', hr: 'wave', hold: 'cup', cupLeft: true },
    shrug: { sit: 0, hl: 'shrug', hr: 'shrug', shrug: 1 },
    point: { sit: 0, hl: 'rest', hr: 'point' },
    chest: { sit: 0, hl: 'rest', hr: 'chest' },
    hold_up: { sit: 0, hl: 'rest', hr: 'up' },
    sit_hold_up: { sit: 1, hl: 'table', hr: 'up' },
    hold_photo: { sit: 0, hl: 'up2', hr: 'up' },
    walk: { sit: 0, hl: 'swing', hr: 'swing', walk: 1 },
    walk_cane: { sit: 0, hl: 'rest', hr: 'cane', walk: 1, hold: 'cane' },
    stand_cane: { sit: 0, hl: 'rest', hr: 'cane', hold: 'cane' },
    walk_bag: { sit: 0, hl: 'swing', hr: 'bag', walk: 1, hold: 'bag' },
    stand_bag: { sit: 0, hl: 'rest', hr: 'bag', hold: 'bag' },
    hold_menu: { sit: 1, hl: 'up2', hr: 'up2', hold: 'menu' },
    hug_self: { sit: 0, hl: 'chest', hr: 'chest' },
    sit_slump: { sit: 1, hl: 'lap', hr: 'lap', down: 0.6 }
  };
  const POSE_ALIAS = { standing: 'stand', sitting: 'sit', holding_rail: 'stand_rail', hold_rail: 'stand_rail', hold_cup: 'stand_cup', coffee: 'stand_cup', phone: 'sit_phone', look_phone: 'stand_phone', offer_seat: 'offer', gesture: 'offer', refuse: 'wave', say_no: 'wave', shake: 'wave', walking: 'walk', cane: 'walk_cane', talk: 'point', eat: 'sit_table', drink: 'sit_sip', read_menu: 'hold_menu', show: 'hold_up', photo: 'hold_photo', hand_on_chest: 'chest' };
  const poseOf = name => POSES[name] || POSES[POSE_ALIAS[name]] || POSES.stand;
  const ARRIVED_POSE = { walk: 'stand', walk_cane: 'stand_cane', walk_bag: 'stand_bag' };
  // A walk key describes the journey to the new slot, not an indefinite step
  // cycle once the actor gets there. Retain bags/canes at the final position.
  function walkPose(name, distance, progress) {
    const k = POSE_ALIAS[name] || name;
    return poseOf(distance >= 8 && progress < 1 ? k : ARRIVED_POSE[k] || k);
  }


  // ------------------------------------------------------------------ nguồn bối cảnh (đăng ký ở life-places.js)
  const placeFactories = {};
  function registerPlace(name, factory) { placeFactories[name] = factory; }

  // ------------------------------------------------------------------ bộ vẽ
  function create({ canvas, W = 1920, H = 1080 } = {}) {
    canvas.width = W; canvas.height = H;
    const x = canvas.getContext('2d');
    let tl = null, style = STYLES.flat;
    const places = {};
    const mk = () => { const c = canvas.ownerDocument.createElement('canvas'); return c; };

    // giấy có hạt
    const grain = mk(); grain.width = grain.height = 512;
    { const g = grain.getContext('2d'), im = g.createImageData(512, 512), r = rng(5);
      for (let i = 0; i < 512 * 512; i++) { const v = 226 + r() * 29; im.data[i * 4] = v; im.data[i * 4 + 1] = v - 2; im.data[i * 4 + 2] = v - 7; im.data[i * 4 + 3] = 255; }
      g.putImageData(im, 0, 0); g.globalAlpha = 0.07; g.strokeStyle = '#8a7a66';
      for (let i = 0; i < 260; i++) { const px = r() * 512, py = r() * 512, a = r() * 6.28, l = 6 + r() * 16; g.beginPath(); g.moveTo(px, py); g.lineTo(px + Math.cos(a) * l, py + Math.sin(a) * l); g.stroke(); } }
    const grainPat = x.createPattern(grain, 'repeat');
    // hạt giấy dạng RGBA (vẽ source-over: rẻ hơn nhiều so với nhân cả khung): chấm tối/sáng trong suốt, đổi chỗ ở 12 khung/giây cho hạt «sôi»
    const tooth = mk(); tooth.width = tooth.height = 512;
    { const g = tooth.getContext('2d'), im = g.createImageData(512, 512), r = rng(11);
      for (let i = 0; i < 512 * 512; i++) { const v = r(), a = Math.abs(v - 0.5) * 2, dark = v < 0.5; im.data[i * 4] = dark ? 62 : 255; im.data[i * 4 + 1] = dark ? 40 : 247; im.data[i * 4 + 2] = dark ? 26 : 232; im.data[i * 4 + 3] = Math.round(a * a * a * 70); }
      g.putImageData(im, 0, 0); }
    const toothPat = x.createPattern(tooth, 'repeat');
    const hatch = mk(); hatch.width = hatch.height = 48;
    { const g = hatch.getContext('2d'); g.strokeStyle = 'rgba(70,40,22,.9)'; g.lineWidth = 2.4; g.lineCap = 'round'; for (let i = -48; i <= 96; i += 10) { g.beginPath(); g.moveTo(i, 48); g.lineTo(i + 48, 0); g.stroke(); } }
    const hatchPat = x.createPattern(hatch, 'repeat');
    // sợi nỉ: những sợi ngắn sáng/tối đủ hướng + hạt xù, lát 384px lặp lại (vẽ source-over nên rẻ)
    const fiber = mk(); fiber.width = fiber.height = 384;
    { const g = fiber.getContext('2d'), r = rng(23); g.lineCap = 'round';
      for (let i = 0; i < 3400; i++) { const px = r() * 384, py = r() * 384, a = r() * 6.2832, l = 3 + r() * 9, lite = r() < 0.5;
        g.strokeStyle = lite ? 'rgba(255,248,232,' + (0.10 + r() * 0.22) + ')' : 'rgba(40,24,14,' + (0.07 + r() * 0.16) + ')'; g.lineWidth = 0.7 + r() * 1.1;
        g.beginPath(); g.moveTo(px, py); g.quadraticCurveTo(px + Math.cos(a) * l * 0.5 + r() * 2, py + Math.sin(a) * l * 0.5 + r() * 2, px + Math.cos(a) * l, py + Math.sin(a) * l); g.stroke(); } }
    const fiberPat = x.createPattern(fiber, 'repeat');
    // lớp tối + viền tối cho từng (giờ trong ngày × tâm trạng): chỉ dựng một lần, mỗi khung chỉ một lệnh nhân
    const shadeCache = {};
    function shadeLayer(tod, mood) {
      const key = tod + '|' + mood;
      if (shadeCache[key]) return shadeCache[key];
      const c = mk(); c.width = W; c.height = H; const g = c.getContext('2d');
      g.fillStyle = '#fff'; g.fillRect(0, 0, W, H); g.globalCompositeOperation = 'multiply';
      const L = LIGHT[tod] || LIGHT.day, sh = L.shade; g.fillStyle = 'rgba(' + sh[0] + ',' + sh[1] + ',' + sh[2] + ',' + sh[3] + ')'; g.fillRect(0, 0, W, H);
      const v = g.createRadialGradient(W / 2, H / 2, H * 0.42, W / 2, H / 2, H * 1.12); v.addColorStop(0, 'rgba(255,255,255,0)'); v.addColorStop(1, tod === 'night' ? 'rgba(10,14,40,.62)' : 'rgba(96,66,44,.46)');
      g.fillStyle = v; g.fillRect(0, 0, W, H);
      const tint = mood === 'cool' || mood === 'sad' ? ['rgb(127,147,176)', 0.2] : mood === 'warm' ? ['rgb(240,180,106)', 0.12] : null;
      if (tint) { g.globalAlpha = tint[1]; g.fillStyle = tint[0]; g.fillRect(0, 0, W, H); }
      return (shadeCache[key] = c);
    }

    // ---------- nét vẽ
    function blob(pts, seed, amp, closed = true) {
      const n = pts.length, sd = G.boil ? seed + G.boil * 0.173 : seed, p = pts.map((q, i) => [q[0] + jit(sd, i * 2) * amp, q[1] + jit(sd, i * 2 + 1) * amp]);
      const path = new Path2D(), mid = (a, b) => [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
      if (closed) {
        const m0 = mid(p[n - 1], p[0]); path.moveTo(m0[0], m0[1]);
        for (let i = 0; i < n; i++) { const a = p[i], b = p[(i + 1) % n], m = mid(a, b); path.quadraticCurveTo(a[0], a[1], m[0], m[1]); }
        path.closePath();
      } else {
        path.moveTo(p[0][0], p[0][1]);
        for (let i = 1; i < n - 1; i++) { const a = p[i], b = p[i + 1]; path.quadraticCurveTo(a[0], a[1], (a[0] + b[0]) / 2, (a[1] + b[1]) / 2); }
        path.lineTo(p[n - 1][0], p[n - 1][1]);
      }
      path._src = { pts, seed, amp, closed };
      return path;
    }
    const rectPts = (x0, y0, x1, y1, k = 0.5) => { const mx = (x0 + x1) / 2, my = (y0 + y1) / 2; return [[x0, y0], [mx, y0 - k], [x1, y0], [x1 + k, my], [x1, y1], [mx, y1 + k], [x0, y1], [x0 - k, my]]; };
    const ellPts = (cx, cy, rx, ry, n = 10) => { const a = []; for (let i = 0; i < n; i++) { const t = i / n * 6.2832; a.push([cx + Math.cos(t) * rx, cy + Math.sin(t) * ry]); } return a; };
    function limbPts(a, b, w0, w1) {
      const dx = b[0] - a[0], dy = b[1] - a[1], L = Math.hypot(dx, dy) || 1, ux = dx / L, uy = dy / L, nx = -uy, ny = ux;
      return [[a[0] - ux * w0 * .45, a[1] - uy * w0 * .45], [a[0] + nx * w0 * .5, a[1] + ny * w0 * .5], [b[0] + nx * w1 * .5, b[1] + ny * w1 * .5],
        [b[0] + ux * w1 * .45, b[1] + uy * w1 * .45], [b[0] - nx * w1 * .5, b[1] - ny * w1 * .5], [a[0] - nx * w0 * .5, a[1] - ny * w0 * .5]];
    }
    // «Giấy cắt»: mỗi mảnh là một tờ giấy đặt lên tờ phía sau — đổ bóng xuống mảnh dưới (đèn ở phía trên-trái), mép dày có sáng/tối, nét viền cùng tông màu (không viền mực đen).
    // G.sh = độ đậm bóng của lớp đang vẽ (nền xa nhạt, nhân vật vừa, vật gần máy quay đậm); mảng nền phủ cả khung (ink:false) không đổ bóng.
    function wash(path, col, o = {}) {
      const m = style.wash;
      if (m === 'ink') return washInk(path, col, o);
      if (m === 'water') return washWater(path, col, o);
      if (m === 'crayon') return washCrayon(path, col, o);
      if (m === 'felt') return washFelt(path, col, o);
      if (m === 'flat') return washFlat(path, col, o);
      return washPaper(path, col, o);
    }
    function washInk(path, col, o) {        // tranh minh họa phẳng: nét mực, màu loang viền đậm
      x.save();
      x.globalAlpha = o.a ?? 0.95; x.fillStyle = col; x.fill(path);
      x.clip(path);
      x.globalAlpha = 0.26; x.strokeStyle = shade(col, 0.38); x.lineWidth = o.edge ?? 16; x.lineJoin = 'round'; x.stroke(path);
      x.globalAlpha = 0.13; x.fillStyle = '#fff'; x.translate(-9, -12); x.fill(path);
      x.restore();
      if (o.ink !== false) { x.save(); x.lineJoin = 'round'; x.lineCap = 'round'; x.strokeStyle = o.inkc || 'rgba(58,44,40,.72)'; x.lineWidth = o.lw ?? 2.6; x.stroke(path); x.translate(1.7, 1.3); x.globalAlpha = 0.28; x.stroke(path); x.restore(); }
    }
    function washWater(path, col, o) {      // màu nước: không viền cứng, mép đọng sắc, loang màu
      const k = (o.ink === false || o.shadow === false) ? 0 : G.sh * (o.sh ?? 1);
      x.save();
      if (k > 0) { x.fillStyle = '#4a3a30'; x.globalAlpha = 0.07 * k; x.translate(7 * k, 10 * k); x.fill(path); x.translate(-3 * k, -4 * k); x.globalAlpha = 0.06 * k; x.fill(path); }
      x.restore();
      x.save();
      x.globalAlpha = (o.a ?? 0.9) * 0.9; x.fillStyle = shade(col, -0.07); x.fill(path);
      x.clip(path); x.lineJoin = 'round';
      if ((o.edge ?? 16) > 0) { x.globalAlpha = 0.32; x.strokeStyle = shade(col, 0.34); x.lineWidth = (o.edge ?? 16) + 8; x.stroke(path); }
      x.globalAlpha = 0.11; x.fillStyle = shade(col, 0.3); x.translate(8, 12); x.fill(path);
      x.globalAlpha = 0.10; x.fillStyle = '#fff'; x.translate(-18, -26); x.fill(path);
      x.restore();
      if (o.ink !== false) { x.save(); x.lineJoin = 'round'; x.lineCap = 'round'; x.strokeStyle = shade(col, 0.55); x.globalAlpha = 0.4; x.lineWidth = 1.6; x.stroke(path); x.restore(); }
    }
    // Hoạt hình phẳng: màu sạch, nét viền gọn cùng tông, tô chuyển sắc rất nhẹ từ trên xuống, một lớp bóng đổ mềm — không sợi, không hạt, không viền kép, không dải sáng bóng như nhựa
    const shadowOf = (paths, k) => { if (k <= 0) return; x.save(); x.fillStyle = '#2a1a12'; x.globalAlpha = 0.055; for (let i = 1; i <= 4; i++) for (const p of paths) { x.save(); x.translate(2.2 * i * k, 3.4 * i * k); x.fill(p); x.restore(); } x.restore(); };
    function flatFill(path, col, a, solid) {
      x.save(); x.globalAlpha = a;
      const src = path._src;
      if (!solid && src && src.pts.length > 3) {
        let y0 = 1e9, y1 = -1e9; for (const q of src.pts) { if (q[1] < y0) y0 = q[1]; if (q[1] > y1) y1 = q[1]; }
        if (y1 - y0 > 30) { const g = x.createLinearGradient(0, y0, 0, y1); g.addColorStop(0, shade(col, -0.07)); g.addColorStop(1, shade(col, 0.10)); x.fillStyle = g; } else x.fillStyle = col;
      } else x.fillStyle = col;
      x.fill(path); x.restore();
    }
    function washFlat(path, col, o) {
      const solid = o.ink === false, k = (solid || o.shadow === false) ? 0 : G.sh * (o.sh ?? 1);
      shadowOf([path], k);
      flatFill(path, col, o.a ?? 1, solid);
      if (solid) return;
      x.save(); x.lineJoin = 'round'; x.lineCap = 'round'; x.strokeStyle = o.inkc || shade(col, 0.5); x.globalAlpha = 0.62; x.lineWidth = o.lw ?? 2.4; x.stroke(path); x.restore();
    }
    // Một nét bao suốt bắp/cẳng. Ánh sáng chạy ngang qua cả chi, không đánh bóng riêng từng khớp.
    const unit = (a,b) => { const u=b[0]-a[0], v=b[1]-a[1], l=Math.hypot(u,v)||1; return [u/l,v/l]; };
    const shift = (p,d,r) => [p[0]+d[0]*r,p[1]+d[1]*r];
    function curvedLimb(a,b,c,r0,r1,r2) {
      const u=unit(a,b), v=unit(b,c), n=[-u[1],u[0]], m=[-v[1],v[0]];
      const span=Math.min(23,Math.hypot(b[0]-a[0],b[1]-a[1])*.28,Math.hypot(c[0]-b[0],c[1]-b[1])*.28);
      const before=shift(b,u,-span), after=shift(b,v,span);
      const bis=[(n[0]+m[0])*.73,(n[1]+m[1])*.73];
      const end=shift(c,v,r2*.38), cap=shift(a,u,-r0*.40);
      const edge=q=>[shift(cap,n,q*r0*.76),shift(a,n,q*r0),shift(before,n,q*r1),shift(b,bis,q*r1),
        shift(after,m,q*r1*.90),shift(c,m,q*r2),shift(end,m,q*r2*.70)];
      return blob([...edge(1),shift(end,v,r2*.22),...edge(-1).reverse(),shift(cap,u,-r0*.17)],481,0);
    }
    function volumePaint(path,col,ax,ay,bx,by,{edge=.30,rim=2.2,lift=.24,dark=.32}={}) {
      const g=x.createLinearGradient(ax,ay,bx,by);
      g.addColorStop(0,shade(col,-lift)); g.addColorStop(.28,shade(col,-lift*.38));
      g.addColorStop(.64,col); g.addColorStop(1,shade(col,dark));
      x.save(); x.fillStyle=g; x.fill(path);
      if (rim) { x.globalAlpha=style.clear?Math.min(.93,edge+.31):edge; x.strokeStyle=shade(col,style.clear?.59:.48); x.lineWidth=style.clear?rim+.65:rim; x.lineJoin='round'; x.stroke(path); }
      if (style.wash==='water') { x.clip(path); x.globalAlpha=.14; x.fillStyle=toothPat; x.fill(path); }
      x.restore();
    }
    function sleeve(path,col,a,b,c,r,back=false) {
      const cx=(a[0]+b[0]+c[0])/3, cy=(a[1]+b[1]+c[1])/3, v=unit(a,c);
      let m=[v[1],-v[0]]; if(m[0]<0 || (Math.abs(m[0])<.03 && m[1]<0))m=[-m[0],-m[1]];
      volumePaint(path,back?shade(col,.11):col,cx-m[0]*r*1.9,cy-m[1]*r*1.9,cx+m[0]*r*1.9,cy+m[1]*r*1.9,{edge:.31,rim:2.4,lift:.22,dark:.35});
    }
    // Vải nỉ khâu tay: miếng nỉ dày, mép phồng, sợi vải xù, đường chỉ khâu chạy vòng bên trong mép
    function washFelt(path, col, o) {
      const solid = o.ink === false, k = (solid || o.shadow === false) ? 0 : G.sh * (o.sh ?? 1);
      x.save();
      if (k > 0) { x.fillStyle = '#2a170c'; x.globalAlpha = 0.10 * k; x.translate(10 * k, 14 * k); x.fill(path); x.globalAlpha = 0.14 * k; x.translate(-5 * k, -7 * k); x.fill(path); x.globalAlpha = 0.12 * k; x.translate(-3 * k, -4 * k); x.fill(path); }
      x.restore();
      x.save();
      x.globalAlpha = o.a ?? 1; x.fillStyle = col; x.fill(path);
      x.clip(path); x.lineJoin = 'round';
      if (!solid && (o.edge ?? 16) > 0) {                                   // mép phồng: viền trong sáng ở trên-trái, tối ở dưới-phải
        x.globalAlpha = 0.26; x.strokeStyle = shade(col, 0.34); x.lineWidth = (o.edge ?? 16) + 12; x.stroke(path);
        x.translate(-5, -6); x.globalAlpha = 0.20; x.strokeStyle = '#2a170c'; x.lineWidth = 12; x.stroke(path);
        x.translate(9, 11); x.globalAlpha = 0.30; x.strokeStyle = '#fff6e2'; x.lineWidth = 4; x.stroke(path); x.translate(-4, -5);
      }
      x.globalAlpha = solid ? 0.5 : 0.6; x.fillStyle = fiberPat; x.fill(path);
      x.restore();
      if (solid) return;
      // đường chỉ khâu: thu nhỏ hình quanh tâm cho cách mép ~9px (chỉ với mảnh đủ lớn)
      const src = path._src;
      if (src && src.closed && src.pts.length >= 4) {
        let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
        for (const q of src.pts) { if (q[0] < x0) x0 = q[0]; if (q[0] > x1) x1 = q[0]; if (q[1] < y0) y0 = q[1]; if (q[1] > y1) y1 = q[1]; }
        const hw = (x1 - x0) / 2, hh = (y1 - y0) / 2, r = Math.min(hw, hh);
        if (r > 21) {
          const cx = (x0 + x1) / 2, cy = (y0 + y1) / 2, sx = Math.max(0.5, 1 - 10 / hw), sy = Math.max(0.5, 1 - 10 / hh);
          const seam = blob(src.pts.map(q => [cx + (q[0] - cx) * sx, cy + (q[1] - cy) * sy]), src.seed, src.amp, true);
          const thread = o.thread || shade(col, 0.6);
          x.save(); x.lineCap = 'round'; x.lineJoin = 'round'; x.setLineDash([11, 8]);
          x.strokeStyle = '#2a170c'; x.globalAlpha = 0.28; x.lineWidth = 3.6; x.translate(1.2, 1.8); x.stroke(seam); x.translate(-1.2, -1.8);
          x.strokeStyle = thread; x.globalAlpha = 0.95; x.lineWidth = 3.2; x.stroke(seam);
          x.restore();
        }
      }
    }
    function washCrayon(path, col, o) {     // bút sáp / tranh thiếu nhi: nét sáp dày, đường gạch chéo trong màu
      const k = (o.ink === false || o.shadow === false) ? 0 : G.sh * (o.sh ?? 1);
      x.save();
      if (k > 0) { x.fillStyle = '#3a2214'; x.globalAlpha = 0.12 * k; x.translate(9 * k, 12 * k); x.fill(path); }
      x.restore();
      x.save();
      x.globalAlpha = 0.97; x.fillStyle = col; x.fill(path);
      x.clip(path);
      if (o.ink !== false) { x.globalAlpha = 0.17; x.fillStyle = hatchPat; x.fill(path); }
      x.globalAlpha = 0.18; x.strokeStyle = shade(col, 0.4); x.lineWidth = o.edge ?? 16; x.lineJoin = 'round'; x.stroke(path);
      x.restore();
      if (o.ink !== false) {
        x.save(); x.lineJoin = 'round'; x.lineCap = 'round'; x.strokeStyle = o.inkc || shade(col, 0.74); x.globalAlpha = 0.9; x.lineWidth = (o.lw ?? 2.6) * 1.9; x.stroke(path);
        x.translate(2.4, 1.8); x.globalAlpha = 0.45; x.lineWidth = (o.lw ?? 2.6) * 1.2; x.stroke(path); x.restore();
      }
    }
    function washPaper(path, col, o = {}) {
      const k = (o.ink === false || o.shadow === false) ? 0 : G.sh * (o.sh ?? 1), a = o.a ?? 0.97;
      x.save();
      if (k > 0) {
        x.fillStyle = '#3a2214';
        x.globalAlpha = 0.09 * k; x.translate(11 * k, 15 * k); x.fill(path);
        x.globalAlpha = 0.13 * k; x.translate(-6 * k, -8 * k); x.fill(path);
        x.globalAlpha = 0.16 * k; x.translate(-3 * k, -4 * k); x.fill(path);
      }
      x.restore();
      x.save();
      x.globalAlpha = a; x.fillStyle = col; x.fill(path);
      x.clip(path);
      x.lineJoin = 'round';
      if ((o.edge ?? 16) > 0) { x.globalAlpha = 0.2; x.strokeStyle = shade(col, 0.4); x.lineWidth = o.edge ?? 16; x.stroke(path); }
      if (o.ink !== false) {
        x.translate(-4, -5); x.globalAlpha = 0.2; x.strokeStyle = '#2a1a12'; x.lineWidth = 9; x.stroke(path);            // mép dưới-phải tối
        x.translate(8, 10); x.globalAlpha = 0.42; x.strokeStyle = '#fffaf0'; x.lineWidth = 3.4; x.stroke(path);          // mép trên-trái sáng
      }
      x.restore();
      if (o.ink !== false) {
        x.save(); x.lineJoin = 'round'; x.lineCap = 'round';
        x.strokeStyle = o.inkc || shade(col, 0.62); x.globalAlpha = 0.55; x.lineWidth = o.lw ?? 2.2; x.stroke(path); x.restore();
      }
    }
    function line(pts, col, w, a = 1) { x.save(); x.strokeStyle = col; x.lineWidth = w; x.globalAlpha = a; x.lineCap = 'round'; x.lineJoin = 'round'; x.stroke(blob(pts, 3, 0.6, false)); x.restore(); }
    // đinh bấm đồng ở khớp: nhân vật là con rối giấy cắt ghép bằng đinh
    function brad(p, r = 7) {
      if (style.button) {          // nút áo khâu hai lỗ, chỉ đen bắt chéo
        const R = r * 1.15; x.save();
        x.fillStyle = 'rgba(40,24,12,.30)'; x.beginPath(); x.arc(p[0] + 2.5, p[1] + 3.5, R, 0, 6.2832); x.fill();
        x.fillStyle = '#efe0c2'; x.strokeStyle = 'rgba(96,70,44,.85)'; x.lineWidth = 1.8; x.beginPath(); x.arc(p[0], p[1], R, 0, 6.2832); x.fill(); x.stroke();
        x.strokeStyle = 'rgba(96,70,44,.45)'; x.lineWidth = 1.2; x.beginPath(); x.arc(p[0], p[1], R * 0.74, 0, 6.2832); x.stroke();
        const h = R * 0.3; x.fillStyle = '#3a2a22';
        for (const sx of [-1, 1]) { x.beginPath(); x.arc(p[0] + sx * h, p[1] - h * 0.2, R * 0.13, 0, 6.2832); x.fill(); }
        x.strokeStyle = '#2f3a52'; x.lineWidth = 1.9; x.lineCap = 'round'; x.beginPath(); x.moveTo(p[0] - h, p[1] - h * 0.2 - h * 0.6); x.lineTo(p[0] + h, p[1] - h * 0.2 + h * 0.6); x.moveTo(p[0] + h, p[1] - h * 0.2 - h * 0.6); x.lineTo(p[0] - h, p[1] - h * 0.2 + h * 0.6); x.stroke();
        x.restore(); return;
      }
      if (!style.brads) return;
      x.save(); x.fillStyle = 'rgba(40,24,12,.28)'; x.beginPath(); x.arc(p[0] + 2.5, p[1] + 3.5, r, 0, 6.2832); x.fill();
      x.fillStyle = '#c9a24a'; x.strokeStyle = 'rgba(86,56,22,.75)'; x.lineWidth = 1.6; x.beginPath(); x.arc(p[0], p[1], r, 0, 6.2832); x.fill(); x.stroke();
      x.fillStyle = 'rgba(255,247,206,.85)'; x.beginPath(); x.arc(p[0] - r * 0.3, p[1] - r * 0.32, r * 0.36, 0, 6.2832); x.fill(); x.restore();
    }
    function ik(S, T, L1, L2, score) {
      let dx = T[0] - S[0], dy = T[1] - S[1], d = Math.hypot(dx, dy);
      const mx = L1 + L2 - 1; if (d > mx) { dx *= mx / d; dy *= mx / d; d = mx; }
      d = Math.max(d, 30);
      const a = Math.atan2(dy, dx), A = Math.acos(clamp((L1 * L1 + d * d - L2 * L2) / (2 * L1 * d), -1, 1));
      const c1 = [S[0] + Math.cos(a + A) * L1, S[1] + Math.sin(a + A) * L1], c2 = [S[0] + Math.cos(a - A) * L1, S[1] + Math.sin(a - A) * L1];
      return { e: score(c1) >= score(c2) ? c1 : c2, h: [S[0] + dx, S[1] + dy] };
    }
    const G = { sh: 1, boil: 0, x, W, H, FLOOR, clamp, ease, lerp, seg, lerp2, rng, jit, shade, blob, rectPts, ellPts, limbPts, wash, line, ik, brad, grainPat };

    // ---------- đầu + mặt
    function head(o, hc) {
      const P=o.pal,e=o.expr,turn=style.volume?clamp(o.f,-1,1):0,fx=o.f*(style.volume?11:7),pr=P.profile||PROFILE[P.key]||PROFILE.default;
      x.save(); x.translate(hc[0], hc[1]); x.rotate(o.tilt || 0);
      const hs=P.hairStyle, elder=P.elderStyle;
      const paintD=(d,col,opts,coords=[-58,-69,55,65])=>volumePaint(new Path2D(d),col,...coords,opts);
      const cheek=px=>{
        const g=x.createRadialGradient(px,24,1,px,25,23);
        g.addColorStop(0,'rgba(199,92,77,.35)');g.addColorStop(1,'rgba(199,92,77,0)');
        x.fillStyle=g;x.fillRect(px-23,2,46,46);
      };
      if (style.volume) {
        if(hs==='ponytail') volumePaint(blob([[-57,-34],[-95,-9],[-103,54],[-87,108],[-57,81],[-57,39],[-44,16]],166,0),P.hair,-99,-24,-50,74,{lift:.27});
        if(elder==='knot'){
          paintD('M -31 -50 Q -75 -71 -68 -28 Q -87 -2 -55 17 L -48 -11 Z',P.hair,{lift:.29,dark:.31});
        }else if(hs==='long'||hs==='bob'){
          const end=hs==='long'?141:elder==='waves'?73:elder==='sweepbob'?58:62,h=pr.face+14;
          volumePaint(blob([[-h,-18],[-h+4,-64],[-23,-84],[32,-82],[h-5,-56],[h,10],[h-1,end],[25,end-7],[-22,end-13],[-h+5,end]],163,0),
            P.hair,-67,-57,68,76,{lift:.37,dark:.26});
        }
        for(const side of [-1,1]) {
          if ((hs==='bob'||hs==='long')&&elder!=='knot'&&(side*turn<-.35||Math.abs(turn)<.35)) continue;
          const px=side*(pr.face-2)-(style.volume?turn*6:0);
          volumePaint(blob(ellPts(px,12,11,17,9),193+side,0),shade(P.skin,.10),px-8,1,px+9,27,{rim:1.8});
          line([[px-side*3,9],[px+side*1,13],[px-side*2,19]],shade(P.skin,.37),2.5,.39);
        }
        const j=pr.jaw,h=pr.face,chin=pr.chin;
        volumePaint(blob([[-h,-16],[-h+9,-49],[-30,-66],[14,-69],[h-8,-48],[h,-9],[h-4,25],[j,49],
          [fx+16,chin],[fx-12,chin+2],[-j,51],[-h+6,26]],195,0),P.skin,-47,-37,55,68,{edge:.27,rim:2.5,lift:.25,dark:.28});
        const cut={
          sweep:'M -61 17 C -74 -11 -64 -50 -42 -67 C -26 -81 8 -88 33 -78 C 59 -71 67 -45 61 -18 L 52 9 L 43 -25 C 25 -26 19 -50 1 -52 C -25 -49 -46 -27 -53 -10 Z',
          crop:'M -61 12 Q -68 -28 -55 -49 Q -29 -80 18 -75 Q 59 -76 62 -42 L 60 -8 L 49 -23 Q 46 -46 21 -48 Q -19 -40 -45 -29 L -54 2 Z',
          crest:'M -63 13 Q -72 -23 -54 -54 Q -43 -69 -29 -69 Q -8 -89 17 -77 Q 40 -82 55 -57 Q 68 -43 62 -11 L 53 6 Q 48 -27 37 -32 Q 1 -28 -17 -49 Q -26 -31 -44 -24 L -53 7 Z',
          temple:'M -62 15 Q -73 -32 -53 -54 Q -30 -76 23 -74 Q 61 -65 64 -28 L 54 14 L 47 -10 Q 32 -26 25 -45 Q -8 -40 -31 -49 Q -46 -29 -52 6 Z',
          bob:'M -63 26 C -75 9 -78 -37 -54 -62 Q -21 -88 15 -77 C 57 -82 72 -49 67 -13 L 62 30 Q 52 17 48 -10 L 38 -32 Q 6 -31 -7 -50 Q -19 -18 -52 -14 Q -59 0 -63 26 Z',
          waves:'M -62 31 Q -77 25 -70 9 Q -83 -9 -68 -24 Q -74 -44 -56 -53 Q -51 -73 -27 -72 Q -11 -85 11 -75 Q 38 -83 51 -62 Q 72 -53 65 -31 Q 80 -10 66 8 Q 73 25 62 44 L 52 40 Q 52 4 43 -14 Q 31 -27 17 -28 Q -5 -33 -13 -51 Q -18 -26 -45 -9 Z',
          knot:'M -60 15 Q -70 -37 -43 -63 Q -22 -88 20 -77 Q 64 -72 65 -24 L 57 23 L 49 9 Q 54 -21 35 -36 Q 5 -37 -3 -52 Q -20 -28 -50 -19 Z',
          sweepbob:'M -64 33 Q -76 12 -69 -17 Q -74 -59 -40 -72 Q -13 -88 30 -73 Q 63 -66 68 -33 Q 73 0 64 30 L 53 44 L 48 3 Q 46 -14 35 -29 Q 12 -32 -4 -53 Q -16 -29 -49 -10 L -53 23 Z'
        }[elder]||'M -61 13 Q -69 -32 -53 -54 Q -28 -81 12 -79 Q 46 -81 61 -51 Q 68 -28 55 8 L 45 -27 Q 18 -31 14 -43 Q -28 -22 -47 -17 Z';
        paintD(cut,P.hair,{lift:.34,dark:.26,edge:.38});
        if(P.old){
          x.save();x.clip(new Path2D(cut));
          for(let i=0;i<11;i++){
            const off=i*3.5,dx=i*2.75;
            line([[-61+dx,-12-off],[-41+dx,-44-off*.60],[-8+dx,-59-off*.30],[31+dx*.33,-61+off*.17]],
              i%2?shade(P.hair,-.53):shade(P.hair,.30),i%2?2.15:1.28,i%2?.42:.27);
          }
          x.restore();
        }
      } else {
        if (hs === 'long' || hs === 'bob') { const dn = hs === 'long' ? 138 : 72; for (const sx of [-1, 1]) wash(blob([[sx * 54, -14], [sx * 76, 40], [sx * 74, dn - 10], [sx * 56, dn], [sx * 44, dn - 40], [sx * 46, 10]], o.seed + 1 + sx, 2), P.hair, { edge: 9 }); }
        if (hs === 'ponytail') wash(blob([[-56, -20], [-96, 20], [-92, 100], [-62, 70], [-50, 10]], o.seed + 1, 2), P.hair, { edge: 8 });
        for (const sx of [-1, 1]) wash(blob(ellPts(sx * 60, 8, 11, 14, 6), o.seed + 4 + sx, 1), shade(P.skin, 0.08), { edge: 5, lw: 2 });
        wash(blob(ellPts(0, 0, 58, 66, 10), o.seed + 2, 1.6), P.skin, { edge: 12 });
        wash(blob([[-62, 8], [-60, -36], [-34, -68], [8, -78], [46, -62], [63, -14], [60, 14], [44, -26], [4, -44], [-30, -34], [-46, -8]], o.seed + 3, 2), P.hair, { edge: 10 });
        if (P.old) for (let i = 0; i < 6; i++) line([[-44 + i * 17, -62 + Math.abs(i - 2.5) * 5], [-40 + i * 17, -40], [-36 + i * 17, -14 + (i % 2) * 6]], shade(P.hair, 0.22), 2.4, .55);
      }
      if (hs === 'messy') for (let i = 0; i < 4; i++) wash(blob([[-40 + i * 26, -62], [-34 + i * 26, -92 - (i % 2) * 8], [-24 + i * 26, -60]], o.seed + 9 + i, 1), P.hair, { edge: 4, lw: 2 });
      if (hs === 'bun') wash(blob(ellPts(8, -92, 24, 22, 7), o.seed + 8, 1), P.hair, { edge: 6 });
      const br = clamp(e.brow), es = e.eye, down = o.down;
      for (const sx of [-1, 1]) {
        const bx = sx * (style.volume?22+sx*turn*3:22) + fx, by = -22 - br * 12 - down * 2;
        line([[bx - 13, by + 4 - br * 3 * sx * -1 + (e.worry ? sx * 3 : 0)], [bx, by - 4 - br * 4], [bx + 13, by + 3 + br * 3 * sx * -1 - (e.worry ? sx * 3 : 0)]], P.brow || shade(P.hair, 0.25), style.soft ? 3.1 : 4.6, style.soft ? 0.8 : 0.9);
      }
      const shut = e.shut || (!style.volume&&down>.5) || o.blink;
      for (const sx of [-1, 1]) {
        const ex = sx * 22 + fx + o.look[0] * 3, ey = 4 + o.look[1] * 3 + down * 6;
        if (shut) line([[ex - 9, ey - 1], [ex, ey + (e.shut ? 5 : 3)], [ex + 9, ey - 1]], '#2b2623', 4);
        else if(style.volume){
          const small=1+.24*sx*turn, w=(P.old?9.1:10.1)*small*es, h=(P.old?4.7:5.8)*es*(1-.42*down),
            px=ex+o.look[0]*2.7,py=ey+o.look[1]*1.2;
          const eye=new Path2D();eye.moveTo(ex-w,ey);eye.quadraticCurveTo(ex-1,ey-h*1.48,ex+w,ey-1);eye.quadraticCurveTo(ex+.5,ey+h*.94,ex-w,ey);eye.closePath();
          x.save();x.fillStyle='#fbede1';x.fill(eye);x.clip(eye);
          x.fillStyle=P.eyeColor||'#594641';x.beginPath();x.ellipse(px,py,3.9*small,h*.95,0,0,6.29);x.fill();
          x.fillStyle='#2e2423';x.beginPath();x.ellipse(px,py,2,3.6,0,0,6.29);x.fill();
          x.fillStyle='#fff5e3';x.beginPath();x.arc(px-1.05,py-1.2,1.15,0,6.29);x.fill();x.restore();
          x.strokeStyle='rgba(60,44,41,.86)';x.lineWidth=2.1;x.lineCap='round';x.beginPath();x.moveTo(ex-w,ey);x.quadraticCurveTo(ex-1,ey-h*1.48,ex+w,ey-1);x.stroke();
          if(P.old)line([[ex-w*.80,ey+7],[ex,ey+9],[ex+w*.78,ey+7]],shade(P.skin,.35),1.7,.49);
        }
        else {
          x.fillStyle = '#fffdf6'; x.beginPath(); x.ellipse(ex - o.look[0] * 2, ey, 9 * es, 10 * es, 0, 0, 6.283); x.fill();
          x.fillStyle = '#2b2623'; x.beginPath(); x.ellipse(ex, ey + 1, 5 * es, 6 * es, 0, 0, 6.283); x.fill();
          x.lineWidth = 1.6; x.strokeStyle = 'rgba(58,44,40,.6)'; x.beginPath(); x.ellipse(ex - o.look[0] * 2, ey, 9 * es, 10 * es, 0, 0, 6.283); x.stroke();
        }
      }
      if(style.volume){cheek(-37+fx*.65);cheek(37+fx*.65);}
      if (P.old) {
        for (const sx of [-1, 1]) { line([[sx * 38 + fx, -2], [sx * 46 + fx, -6]], shade(P.skin, 0.39), 1.8, style.volume?.48:.7); line([[sx * 38 + fx, 6], [sx * 47 + fx, 8]], shade(P.skin, 0.39), 1.8, style.volume?.48:.7); line([[sx * 16 + fx, 26], [sx * 24 + fx, 44]], shade(P.skin, 0.4), 2.4, 0.6); }
        line([[-22 + fx, -42], [0 + fx, -46], [22 + fx, -42]], shade(P.skin, 0.4), 2.4, 0.5);
        if (P.key === 'elder_man') { x.globalAlpha = 0.16; x.fillStyle = '#7d7468'; for (let i = 0; i < 26; i++) { x.beginPath(); x.arc(-30 + (i % 9) * 7.5 + fx * 0.4, 38 + Math.floor(i / 9) * 7 + (i % 2) * 2, 1.7, 0, 6.28); x.fill(); } x.globalAlpha = 1; }
      }
      if (P.glasses) { x.save(); x.strokeStyle = '#5a4636'; x.lineWidth = 3.2; for (const sx of [-1, 1]) { x.beginPath(); x.ellipse(sx * 22 + fx, 4, 17, 15, 0, 0, 6.283); x.stroke(); } x.beginPath(); x.moveTo(-5 + fx, 3); x.lineTo(5 + fx, 3); x.stroke(); x.restore(); }
      if (style.soft) line([[fx - 2, 11], [fx + 4, 22], [fx + 1, 29], [fx - 5, 26]], shade(P.skin, 0.36), 2.2, 0.53); else line([[fx + 1, 12], [fx + 7, 26], [fx - 1, 29]], shade(P.skin, 0.4), 3, 0.8);
      if(style.volume){
        line([[fx-2,12+down*3],[fx+turn*3,19],[fx+5+turn*2,27],[fx-2,29]],shade(P.skin,.36),2.3,.55);
      } else if (style.soft) { for (const sx of [-1, 1]) { const cx0 = sx * 37 + fx, g = x.createRadialGradient(cx0, 30, 1, cx0, 30, 18); g.addColorStop(0, 'rgba(238,120,112,.50)'); g.addColorStop(1, 'rgba(238,120,112,0)'); x.fillStyle = g; x.fillRect(cx0 - 20, 10, 40, 40); } }
      else { x.globalAlpha = 0.28; x.fillStyle = '#e48a7e'; for (const sx of [-1, 1]) { x.beginPath(); x.ellipse(sx * 37 + fx, 28, 12, 8, 0, 0, 6.283); x.fill(); } x.globalAlpha = 1; }
      const m = e.mouth, my = (style.volume?42:44) + down * 4;
      x.lineCap = 'round'; x.strokeStyle = '#6b3a34'; x.lineWidth = style.volume ? 3 : 4;
      if (o.talk > 0.06) {                                              // nhép miệng theo giọng: mở theo độ lớn của tiếng, hơi rộng khi cười
        const tk = o.talk, wide = (m === 'smile' || m === 'grin') ? 1.25 : 1;
        x.beginPath(); x.ellipse(fx, my + 3 + tk * 4, (9 + tk * 8) * wide, 3 + tk * (style.volume?8.8:13), 0, 0, 6.2832); x.fillStyle = '#7a2f2c'; x.fill(); x.stroke();
        if (tk > (style.volume?.54:.35)) { x.fillStyle = '#e07b72'; x.beginPath(); x.ellipse(fx, my + 3 + tk * 9, 5 + tk * 3, 2 + tk * 3, 0, 0, 6.2832); x.fill(); }
        if (tk > .5) { x.fillStyle = '#fffdf6'; x.fillRect(fx - 7 * wide, my + 3 - tk * 4, 14 * wide, style.volume?2.5:4); }
      }
      else if (m === 'flat') { x.beginPath(); x.moveTo(fx - 12, my); x.quadraticCurveTo(fx, my + 2, fx + 12, my); x.stroke(); }
      else if (m === 'smile') { x.beginPath(); x.moveTo(fx - 16, my - 5); x.quadraticCurveTo(fx, my + 14, fx + 16, my - 5); x.stroke(); }
      else if (m === 'sad') { x.beginPath(); x.moveTo(fx - 14, my + 4); x.quadraticCurveTo(fx, my - 8, fx + 14, my + 4); x.stroke(); }
      else if (m === 'grin') { x.beginPath(); x.moveTo(fx - 24, my - 8); x.quadraticCurveTo(fx, my + 26, fx + 24, my - 8); x.quadraticCurveTo(fx, my - 2, fx - 24, my - 8); x.fillStyle = '#fffdf6'; x.fill(); x.stroke(); }
      else if (m === 'o') { x.beginPath(); x.ellipse(fx, my + 3, 8, 12, 0, 0, 6.283); x.fillStyle = '#8a4a44'; x.fill(); x.stroke(); }
      else if (m === 'stiff') { x.beginPath(); x.moveTo(fx - 13, my + 1); x.lineTo(fx + 13, my - 1); x.stroke(); }
      x.restore();
    }

    // ---------- vật cầm tay
    function propCup(h, tilt, t) {
      x.save(); x.translate(h[0], h[1] - 4); x.rotate(tilt);
      wash(blob([[-20, -34], [20, -34], [15, 30], [-15, 30]], 71, 1), '#f6efe2', { edge: 6, lw: 2.4 });
      wash(blob([[-18, -8], [18, -8], [16, 12], [-16, 12]], 72, 0.6), '#c28a52', { edge: 4, lw: 2 });
      wash(blob(rectPts(-23, -44, 23, -32, 1), 73, 0.6), '#7a5a43', { edge: 3, lw: 2 });
      x.restore();
      for (let i = 0; i < 3; i++) {
        const ph = (t * 0.7 + i / 3) % 1, sx = h[0] - 9 + i * 9, sy = h[1] - 56 - ph * 54;
        x.save(); x.globalAlpha = 0.45 * Math.sin(ph * 3.14); x.strokeStyle = '#fffaf0'; x.lineWidth = 5; x.lineCap = 'round';
        x.beginPath(); x.moveTo(sx, sy + 20); x.quadraticCurveTo(sx + 9 * Math.sin(t * 3 + i), sy + 8, sx, sy - 6); x.stroke(); x.restore();
      }
    }
    function propPhone(a, b) {
      const m = lerp2(a, b, 0.5);
      x.save(); x.translate(m[0], m[1] - 8); x.rotate(-0.12);
      wash(blob(rectPts(-20, -34, 20, 34, 1), 77, 0.8), '#e9f1f6', { edge: 5, lw: 2.2 });
      x.fillStyle = 'rgba(160,200,235,.8)'; x.fillRect(-14, -27, 28, 52); x.restore();
    }
    function propMenu(a, b) {
      const m = lerp2(a, b, 0.5);
      x.save(); x.translate(m[0], m[1] - 30); x.rotate(-0.05);
      wash(blob(rectPts(-46, -52, 46, 52, 1.5), 79, 1), '#d9c19a', { edge: 7, lw: 2.4 });
      for (let i = 0; i < 5; i++) line([[-30, -32 + i * 16], [30 - (i % 2) * 14, -32 + i * 16]], '#6b5238', 3, 0.6);
      x.restore();
    }
    function propGlasses(h) {
      x.save(); x.translate(h[0], h[1] - 4); x.strokeStyle = '#5a4636'; x.lineWidth = 4;
      for (const sx of [-1, 1]) { x.beginPath(); x.ellipse(sx * 17, 0, 14, 12, 0, 0, 6.283); x.stroke(); }
      x.beginPath(); x.moveTo(-4, -2); x.lineTo(4, -2); x.stroke(); x.restore();
    }
    function propCane(h, f) {
      x.save(); x.strokeStyle = '#6b4a2f'; x.lineWidth = 11; x.lineCap = 'round';
      x.beginPath(); x.moveTo(h[0], h[1] + 4); x.lineTo(h[0] + f * 6, FLOOR - 4); x.stroke();
      x.strokeStyle = '#3d2a1a'; x.lineWidth = 4; x.stroke();
      x.strokeStyle = '#6b4a2f'; x.lineWidth = 12; x.beginPath(); x.arc(h[0] - f * 14, h[1] - 2, 14, Math.PI, Math.PI * 2); x.stroke(); x.restore();
    }
    function propBag(h) {
      x.save(); x.translate(h[0], h[1] + 50);
      wash(blob([[-34, -30], [34, -30], [38, 50], [-38, 50]], 83, 1.5), '#c9a063', { edge: 8, lw: 2.4 });
      line([[-20, -30], [-10, -62], [10, -62], [20, -30]], '#6b4a2f', 5, 0.9); x.restore();
    }
    function propPhoto(h) {
      x.save(); x.translate(h[0], h[1] - 30);
      wash(blob(rectPts(-52, -44, 52, 44, 2), 84, 1), '#8a6240', { edge: 8, lw: 2.6 });
      x.fillStyle = '#e6d8b8'; x.fillRect(-42, -34, 84, 68);
      x.fillStyle = '#7c8fa6'; x.fillRect(-42, -34, 84, 28); x.fillStyle = '#9ab07e'; x.fillRect(-42, -6, 84, 40); x.restore();
    }

    // ---------- một người
    function drawPerson(o) {
      const P=o.pal,f=o.f,X=o.x,hipY=o.hipY,sc=P.scale||1,pr=P.profile||PROFILE[P.key]||PROFILE.default;
      const S = hipY - 210 * sc + (o.slump || 0);
      const lead=style.volume?(o.lean||0):0;
      const hips = [[X - 30 * sc, hipY], [X + 30 * sc, hipY]];
      if (P.backpack) wash(blob(rectPts(X - f * 80 - 44, S - 10, X - f * 80 + 44, S + 200 * sc, 4), o.seed + 30, 3), P.backpack, { edge: 12 });
      const L = o.legs;
      { const fl = (L.f[0][1] + L.f[1][1]) / 2 + 4, fx0 = (L.f[0][0] + L.f[1][0]) / 2; x.save(); x.fillStyle = '#2a170c';
        x.globalAlpha = 0.10; x.beginPath(); x.ellipse(fx0 + 8, fl, 118 * sc, 20 * sc, 0, 0, 6.2832); x.fill();
        x.globalAlpha = 0.16; x.beginPath(); x.ellipse(fx0 + 4, fl - 1, 78 * sc, 12 * sc, 0, 0, 6.2832); x.fill(); x.restore(); }
      for (let i = 0; i < 2; i++) {
        if (style.volume) sleeve(curvedLimb(hips[i],L.k[i],L.f[i],32*sc,26*sc,17*sc),P.legs,hips[i],L.k[i],L.f[i],30*sc,i===0);
        else {
          wash(blob(limbPts(hips[i], L.k[i], 58 * sc, 50 * sc), o.seed + 40 + i, 2), P.legs, { edge: 10 });
          wash(blob(limbPts(L.k[i], L.f[i], 50 * sc, 40 * sc), o.seed + 44 + i, 2), P.legs, { edge: 10 });
        }
        if (style.volume) {
          const [px,py]=L.f[i], e=f*(P.old?39:32)*sc;
          volumePaint(blob([[px-21*sc,py-15*sc],[px+21*sc,py-17*sc],[px+e,py-9*sc],[px+e*1.25,py+2*sc],[px+16*sc,py+9*sc],[px-23*sc,py+7*sc]],220+i,0),
            P.shoe,px-26*sc,py-25*sc,px+28*sc,py+10*sc,{lift:.23,dark:.36});
          line([[px-20*sc,py+5*sc],[px+e*.94,py+4*sc]],shade(P.shoe,.38),3.2*sc,.75);
        } else wash(blob([[L.f[i][0] - 24, L.f[i][1] - 18], [L.f[i][0] + 6 + f * 14, L.f[i][1] - 22], [L.f[i][0] + 12 + f * 30, L.f[i][1] + 2], [L.f[i][0] - 24, L.f[i][1] + 6]], o.seed + 48 + i, 1.2), P.shoe, { edge: 6, lw: 2.2 });
        brad(L.k[i], 8 * sc);
      }
      const hem = (P.hem ?? 20) * sc, sh = o.shrug || 0, br = Math.sin(o.t * 1.9 + o.seed) * 1.6;
      const SW=style.volume ? (pr.shoulder-6) : 62;
      const sL = [X + lead - SW * sc, S + 8 - sh - lead*.22], sR = [X + lead + SW * sc, S + 8 - sh + lead*.22], AL = (style.volume ? (P.old ? [131,116] : [125,112]) : (P.armL || [128,118])).map(v => v * sc), arms = [];
      for (const [side, sp, tgt] of [[-1, sL, o.hl], [1, sR, o.hr]]) {
        const r = ik(sp, tgt, AL[0], AL[1], e => (e[1] - (sp[1] + tgt[1]) / 2) * .95 + side * (e[0] - X) * .3);
        if(style.volume){
          // Forearm foreshortening in a front-facing shot. In a resting/sitting
          // pose this keeps the elbows near the hips, not flared like a puppet.
          const vertical=clamp((tgt[1]-sp[1]-62*sc)/(86*sc));
          const centered=1-clamp((Math.abs(tgt[0]-X)-48*sc)/(88*sc));
          const near=vertical*centered*.80;
          const relaxed=[lerp(sp[0],tgt[0],.35)+side*16*sc,Math.min(tgt[1]-6*sc,sp[1]+106*sc)];
          r.e=lerp2(r.e,relaxed,near);
        }
        arms.push({ sp, r, side });
      }
      const nearArm = f >= 0 ? arms[1] : arms[0], farArm = nearArm===arms[0]?arms[1]:arms[0];
      function fullArm(a,back) {
        const r=a.r;
        sleeve(curvedLimb(a.sp,r.e,r.h,28*sc,22*sc,13.5*sc),P.top,a.sp,r.e,r.h,27*sc,back);
        const v=unit(r.e,r.h), m=[-v[1],v[0]], mid=shift(r.h,v,-7*sc);
        line([shift(mid,m,-11*sc),shift(mid,m,11*sc)],shade(P.top,.38),2.8*sc,.36);
      }
      if (style.volume) {
        const sw=pr.shoulder*sc, wa=pr.waist*sc, hi=pr.hip*sc, bot=hipY+hem;
        const hcX=X+lead+(o.headDx||0), hcY=S-86+(o.headDy||0)+br*.5;
        fullArm(farArm,true);
        fullArm(nearArm,false);
        // Vai áo ôm thân, không để hở tam giác giữa tay và cổ áo khi gập tay.
        for (const a of arms) {
          const edge=X+a.side*(sw+11*sc), inX=X+a.side*21*sc;
          volumePaint(blob([[inX,S-14],[edge,S+4-sh],[edge+a.side*5*sc,S+23-sh],
            [X+a.side*(sw-8*sc),S+43],[inX,S+44]],241+a.side,0),
            P.top,X-sw,S-16,X+sw,S+24,{rim:0,lift:.08,dark:.16});
        }
        volumePaint(blob([[hcX-17*sc,hcY+44],[hcX+22*sc,hcY+43],[X+24*sc,S+19],[X-20*sc,S+20]],245,0),
          shade(P.skin,.10),X-24,S-43,X+23,S+22,{edge:.20,lift:.20});
        const body=blob([[X+lead-25*sc,S-21],[X+lead+24*sc,S-21],[X+lead+sw,S-1-sh],[X+lead*.66+sw+6*sc,S+72*sc],
          [X+wa,S+132*sc],[X+hi,bot-4],[X+12*sc,bot+10],[X-hi,bot],[X-wa,S+130*sc],[X+lead*.66-sw-7*sc,S+71*sc],[X+lead-sw,S-1-sh]],246,0);
        volumePaint(body,P.top,X-sw,S+6,X+sw,bot*.18+S*.82,{edge:.40,rim:2.7,lift:.29,dark:.35});
        const fold=shade(P.top,.37), lite=shade(P.top,-.43);
        if(P.cardigan){
          const jersey=blob([[X+lead-21*sc,S-13],[X+lead+19*sc,S-13],[X+lead+32*sc,S+3],[X+lead*.44+13*sc,S+116*sc],[X+lead*.44-10*sc,S+119*sc],[X+lead-30*sc,S+3]],256,0);
          volumePaint(jersey,'#c7b49f',X+lead-29,S-4,X+lead+27,S+96,{edge:.18,lift:.17,dark:.28});
          line([[X+lead-33*sc,S-4],[X+lead-20*sc,S+29],[X+lead*.48-10*sc,S+109]],fold,3*sc,.46);
        }
        line([[X-29*sc,S-10],[X-5*sc,S+17],[X+27*sc,S-10]],lite,4.7*sc,.52);
        line([[X-27*sc,S-4],[X-5*sc,S+30],[X+27*sc,S-4]],fold,2.5*sc,.48);
        if(P.old) {
          line([[X-5*sc,S+29],[X-2*sc,S+102],[X+4*sc,bot-8]],fold,3.2*sc,.42);
          if (pr.lapel || P.cardigan) {
            for(let i=0;i<3;i++) {
              const yy=S+56*sc+i*40*sc;
              volumePaint(blob(ellPts(X-3*sc,yy,4.6*sc,4.1*sc,7),252+i,0),shade(P.top,-.24),X-9,yy-5,X+3,yy+6,{rim:0});
            }
          } else if (!P.scarf) line([[X-47*sc,S+87],[X-32*sc,S+92],[X-16*sc,S+90]],lite,3.8*sc,.44);
        }
        line([[X-hi*.72,bot-13],[X-hi*.24,bot-6],[X+hi*.48,bot-9]],fold,3*sc,.27);
      } else {
        wash(blob([[X - 66 * sc, S - 6 - sh], [X - 28 * sc, S - 20], [X + 28 * sc, S - 20], [X + 66 * sc, S - 6 - sh], [X + 74 * sc, S + 80 * sc], [X + 70 * sc, hipY + hem], [X, hipY + hem + 6], [X - 70 * sc, hipY + hem], [X - 74 * sc, S + 80 * sc - br]], o.seed + 50, 2.4), P.top, { edge: 18 });
        line([[X, S - 8], [X + 2, hipY + hem - 10]], shade(P.top, 0.35), 3.5, 0.6);
      }
      if (P.lanyard) { line([[X - 20, S - 12], [X, S + 110], [X + 20, S - 12]], P.lanyard, 5, 0.9); wash(blob(rectPts(X - 17, S + 108, X + 17, S + 150, 1), o.seed + 33, 1), '#f4f4f4', { edge: 3, lw: 2 }); }
      if (P.satchel) {
        line([[X + f * 44, S - 14], [X - f * 52, hipY - 6]], '#6b4528', 9, 0.9);
        wash(blob(rectPts(X - f * 52 - 46, hipY - 12, X - f * 52 + 46, hipY + 62, 3), o.seed + 55, 2), '#8c5a35', { edge: 9 });
        line([[X - f * 52 - 38, hipY + 8], [X - f * 52 + 38, hipY + 8]], '#5e3a21', 3.5, 0.8);
      }
      if (P.scarf) {
        wash(blob([[X - 52, S - 16 - sh], [X, S + 10], [X + 52, S - 16 - sh], [X + 42, S - 38], [X - 42, S - 38]], o.seed + 60, 2), P.scarf, { edge: 10 });
        wash(blob([[X + f * 6, S + 4], [X + f * 36, S + 14], [X + f * 30, S + 116], [X - f * 2, S + 104]], o.seed + 61, 2), P.scarf, { edge: 9 });
      }
      const hc = [X + lead + (o.headDx || 0), S - 86 + (o.headDy || 0) + br * 0.5];
      if (style.volume) {
        // Vẽ gốc tay sau thân, chỉ phủ lại phần vươn ra trước. Dải chuyển
        // trong suốt giấu mép tròn ở vai và giữ tay nối với cùng màu áo.
        const a=nearArm, r=a.r, u=unit(a.sp,r.e), root=shift(a.sp,u,14*sc), end=shift(a.sp,u,63*sc);
        if(Math.abs(r.h[0]-X)<(pr.hip+26)*sc || r.h[1]<S+98*sc) {
          const g=x.createLinearGradient(root[0],root[1],end[0],end[1]);
          const c=shade(P.top,.10), rgb=c.slice(4,-1);
          g.addColorStop(0,'rgba('+rgb+',0)'); g.addColorStop(.42,'rgba('+rgb+',.35)');
          g.addColorStop(1,shade(P.top,.10));
          x.save(); x.fillStyle=g; x.fill(curvedLimb(a.sp,r.e,r.h,27*sc,21*sc,13*sc)); x.restore();
        }
      } else {
        wash(blob(limbPts([X,S-8],[hc[0],hc[1]+36],40,36),o.seed+62,1),shade(P.skin,.06),{edge:6,lw:2});
        for (const a of arms) {
          wash(blob(limbPts(a.sp,a.r.e,50*sc,40*sc),o.seed+70+a.side,2),P.top,{edge:10});
          wash(blob(limbPts(a.r.e,a.r.h,40*sc,30*sc),o.seed+72+a.side,2),P.top,{edge:9});
        }
      }
      for (const a of arms) { brad(a.r.e, 7 * sc); brad(a.sp, 8 * sc); }
      head(o, hc);
      if (P.hp) {
        const k = o.hpOn, ear = 62, neck = 46;
        x.save(); x.translate(hc[0], hc[1]); x.rotate(o.tilt || 0);
        const cl = lerp2([-neck, 96], [-ear, 8], k), cr = lerp2([neck, 96], [ear, 8], k), top = lerp(150, -102, k);
        x.strokeStyle = '#3a3036'; x.lineWidth = 10; x.lineCap = 'round'; x.beginPath(); x.moveTo(cl[0], cl[1]); x.quadraticCurveTo(0, top, cr[0], cr[1]); x.stroke();
        wash(blob(ellPts(cl[0], cl[1], 17, 24, 7), 91, 1), '#c9564a', { edge: 7, lw: 2.2 }); wash(blob(ellPts(cr[0], cr[1], 17, 24, 7), 92, 1), '#c9564a', { edge: 7, lw: 2.2 });
        x.restore();
      }
      for (const a of arms) {
        const h=a.r.h;
        if (style.volume) {
          const u=unit(a.r.e,h), m=[-u[1],u[0]], tip=shift(h,u,24*sc), g=shift(h,u,-6*sc);
          const hand=blob([shift(g,m,-11*sc),shift(g,m,10*sc),shift(h,m,17*sc),shift(tip,m,10*sc),
            shift(tip,m,-8*sc),shift(h,m,-13*sc),shift(shift(h,u,-4*sc),m,-16*sc)],261+a.side,0);
          volumePaint(hand,P.skin,h[0]-19*sc,h[1]-18*sc,h[0]+17*sc,h[1]+20*sc,{edge:.30,rim:2.2,lift:.22});
        } else wash(blob(ellPts(h[0],h[1],19*sc,20*sc,7),o.seed+80+a.side,1),P.skin,{edge:6,lw:2.2});
      }
      // vật cầm tay
      const hR = arms[1].r.h, hL = arms[0].r.h;
      if (o.hold === 'cup') propCup(o.cupLeft ? hL : hR, o.cupTilt || 0, o.t);
      else if (o.hold === 'phone') propPhone(hL, hR);
      else if (o.hold === 'menu') propMenu(hL, hR);
      else if (o.hold === 'cane') propCane(hR, f);
      else if (o.hold === 'bag') propBag(hR);
      else if (o.hold === 'glasses') propGlasses(hR);
      if (o.photo) propPhoto(lerp2(hL, hR, 0.5));
      return { hc, arms, S };
    }

    // ---------- chân
    const seatLegs = (X, hipSit, f) => ({ k: [[X - 38, hipSit + 56], [X + 38, hipSit + 56]], f: [[X - 40 + f * 4, FLOOR - 6], [X + 40 + f * 4, FLOOR - 6]] });
    function standLegs(X, hipY, f, walkPh, stride, sc = 1, planted = null) {
      const out = { k: [], f: [] };
      for (let i = 0; i < 2; i++) {
        const hp = [X + (i ? 30 : -30) * sc, hipY], ph = walkPh + i * Math.PI;
        const ft = planted?.[i] || [X + (i ? 34 : -26) * sc + f * 6 + Math.sin(ph) * stride, FLOOR - 4 - Math.max(0, Math.cos(ph)) * stride * 0.45];
        const r = ik(hp, ft, 140 * sc, 132 * sc, e => f * e[0]);
        const natural=lerp2(hp,ft,.51);
        const knee = style.volume ? lerp2([natural[0]+f*5*sc,natural[1]],r.e,clamp(planted?.[i] ? .32 + Math.abs(FLOOR-4-ft[1])/42 : stride/48)) : r.e;
        out.k.push(knee); out.f.push(ft);
      }
      return out;
    }
    const mixLegs = (a, b, s) => ({ k: a.k.map((p, i) => lerp2(p, b.k[i], s)), f: a.f.map((p, i) => lerp2(p, b.f[i], s)) });

    // ---------- bối cảnh
    function placeOf(name) {
      if (!places[name]) {
        const fac = placeFactories[name] || placeFactories.street || placeFactories.home;
        places[name] = fac(G, Number(tl?.visualSeed) >>> 0);
      }
      return places[name];
    }
    function slotOf(place, at, fallbackIdx) {
      if (typeof at === 'number') return { x: at };
      if (place.slots[at]) return place.slots[at];
      const m = /^([a-z]+)(\d+)$/i.exec(String(at || ''));
      if (m) { const list = Object.keys(place.slots).filter(k => k.startsWith(m[1])); if (list.length) return place.slots[list[(Number(m[2]) - 1) % list.length]]; }
      const stand = Object.keys(place.slots).filter(k => !place.slots[k].seat);
      return place.slots[stand[fallbackIdx % stand.length]] || { x: 960 };
    }

    // ---------- vị trí tay theo tên
    function handAt(spec, c, side) {
      const { X, hipY, S, f, place, t } = c;
      switch (spec) {
        case 'rest': return [X + side * 62, hipY + 40];
        case 'lap': return [X + side * 43, hipY - 19];
        case 'phone': return [X + side * 22, hipY - 74];
        case 'phone_s': return [X + side * 24 + f * 20, S + 130];
        case 'table': return [X + f * 36 + side * 40, (place.tableY || 800) - 8];
        case 'rail': return [X - 56 + (side > 0 ? 112 : 0), (place.railY || 240) + 8];
        case 'cup': return [X + f * 78, hipY - 35];
        case 'sip': return [X + f * 44, S + 1];
        case 'carry_cup': return [X - 64, hipY - 40];
        case 'cup_t': return [X + f * 70 + 20, (place.tableY || 800) - 30];
        case 'offer': return [X + f * 157, S + 155];
        case 'reach': return [X + f * 150, (place.tableY || 800) - 30];
        case 'wave': return [X + f * 105 + Math.sin(t * 8.2) * 18 * (c.motion ?? 1), S + 39 + Math.sin(t * 4.1) * 5];
        case 'shrug': return [X + side * 140, hipY - 110];
        case 'point': return [X + f * 190, S + 40];
        case 'chest': return [X + f * 40 + side * (side > 0 ? 0 : 30), S + 118];
        case 'up': return [X + f * 90, S - 20];
        case 'up2': return [X + side * 36 + f * 40, S + 30];
        case 'cane': return [X + f * 70, hipY - 55];
        case 'bag': return [X + side * 80 + f * 10, hipY + 5];
        case 'swing': return [X + side * 62 + Math.sin(t * 7 + (side > 0 ? 0 : Math.PI)) * 34, hipY + 30];
        default: return [X + side * 62, hipY + 40];
      }
    }

    // ---------- trạng thái từng diễn viên theo thời gian
    function actorState(a, scene, tl_, placeObj) {
      const dur = scene.t1 - scene.t0, lt = tl_;
      const keys = a.keys;
      let i = 0; for (let k = 0; k < keys.length; k++) if (keys[k].t <= lt) i = k;
      const cur = keys[i], prev = keys[Math.max(0, i - 1)];
      const ev = key => {
        const pose = poseOf(key.pose), slot = slotOf(placeObj, key.at, a.idx);
        const X0 = slot.x + (key.dx || 0);
        const seat = slot.seat ? 1 : 0;
        return { pose, X: X0, sitK: pose.sit && seat ? 1 : 0, key, slot };
      };
      const A = ev(prev), B = ev(cur);
      const advanced=style.volume, distance=Math.abs(A.X-B.X);
      const relocating=advanced&&distance>=36;
      const remaining=(keys[i+1]?.t??dur)-cur.t;
      const seconds=relocating?Math.min(Math.max(.08,remaining),clamp(distance/(a.pal.old?171:221)+.32,.70,3.5)):(cur.trans??TRANS);
      const progress=i===0?1:clamp((lt-cur.t)/Math.max(.05,seconds)), kk=ease(progress);
      A.pose = walkPose(prev.pose, 0, 1);
      B.pose = walkPose(cur.pose, distance, progress);
      const up=relocating&&A.sitK>B.sitK, sit=relocating&&B.sitK>A.sitK;
      const travel=up?seg(progress,.26,1):sit?seg(progress,0,.76):kk;
      const settleSit=sit?seg(progress,.69,1):up?seg(progress,0,.34):kk;
      const X=lerp(A.X,B.X,travel),sitK=lerp(A.sitK,B.sitK,settleSit);
      // Quay đầu theo bạn diễn hoặc nhìn về phía bước kế tiếp.
      const keyAt=tq=>{let j=0;for(let k=0;k<keys.length;k++)if(keys[k].t<=tq)j=k;return keys[j];};
      let fAcc=0;for(let m=0;m<5;m++){const t2=Math.max(0,lt-m*.07);fAcc+=a.faceSign(t2,keyAt(t2),X);}
      const f=distance>=8&&progress<1&&B.pose.walk ? lerp(fAcc/5,Math.sign(B.X-A.X),seg(progress,0,.24)) : fAcc/5;
      const sc=a.pal.scale||1, hipSit=placeObj.hipSit||846,hipStand=FLOOR-264*sc;
      const gait=relocating?plantedGait(A.X,B.X,travel,sc,a.pal.old):null;
      const walkK=gait?Math.sin(travel*Math.PI):0;
      const swayLean=gait?gait.facing*walkK*9:0;
      const weight=advanced?Math.sin(Math.PI*settleSit)*((up||sit||A.sitK!==B.sitK)?19:0):0;
      const hipY=lerp(hipStand-(gait?.swing||0)*.22,hipSit,sitK);
      const ctx={X,hipY,S:hipY-210*sc,f,place:placeObj,t:scene._t,motion:advanced?seg(progress,0,.42):1};
      const A_hl=handAt(A.pose.hl,ctx,-1),A_hr=handAt(A.pose.hr,ctx,1),B_hl=handAt(B.pose.hl,ctx,-1),B_hr=handAt(B.pose.hr,ctx,1);
      const kkH=advanced?ease(progress):i===0||progress>=1?kk:1+1.7*Math.pow(progress-1,3)+.7*Math.pow(progress-1,2);
      const wrist=(p,q,side)=>{
        const h=lerp2(p,q,kkH);
        if(advanced){
          const separation=Math.hypot(q[0]-p[0],q[1]-p[1]);
          const arc=Math.sin(Math.PI*progress)*Math.min(24,separation*.19);
          h[0]+=side*arc*.26;h[1]-=arc;
          if(gait&&B.pose.walk&&((side<0?B.pose.hl:B.pose.hr)==='swing')){
            h[0]=X+side*61+gait.facing*(gait.feet[side<0?1:0][0]-X)*.37*walkK;
            h[1]=hipY+33-(gait.swing||0)*.36;
          }
        }
        return h;
      };
      const hl=wrist(A_hl,B_hl,-1),hr=wrist(A_hr,B_hr,1);
      // A sip is a complete lift/pause/lower action, not a hand left fixed at
      // the mouth until the next caption. For a very short beat, scale to it.
      const sipTime=clamp(Math.min(remaining,1.85),.35,1.85);
      const q=clamp((lt-cur.t)/sipTime);
      const sip=B.pose.sip?seg(q,0,.32)*(1-seg(q,.66,1)):0;
      if(B.pose.sip){
        const carry=handAt(B.sitK?(placeObj.tableY?'cup_t':'cup'):'cup',ctx,1);
        const h=lerp2(carry,B_hr,sip);hr[0]=h[0];hr[1]=h[1];
      }
      const down=lerp(A.pose.down||0,B.pose.down||0,kk),shrugK=lerp(A.pose.shrug?1:0,B.pose.shrug?1:0,kk);
      const moving=Math.abs(B.X-A.X)>8&&kk<1;
      const stride=gait||!moving?0:(B.pose.walk?42:20)*Math.sin(Math.PI*progress);
      const legsStand=standLegs(X,hipY,f,stride?scene._t*7:0,stride,sc,gait?.feet);
      const seated=seatLegs(X,hipY,f);
      const legs=mixLegs(legsStand,seated,sitK);
      const face = cur.face ? faceOf(cur.face) : FACES.neutral, pface = prev.face ? faceOf(prev.face) : FACES.neutral;
      const expr = { mouth: kk > 0.4 ? face.mouth : pface.mouth, brow: lerp(pface.brow, face.brow, kk), eye: lerp(pface.eye, face.eye, kk), worry: kk > 0.4 ? face.worry : pface.worry, shut: kk > 0.4 ? face.shut : pface.shut };
      const hold = kk > 0.3 ? (B.key.hold || B.pose.hold) : (A.key.hold || A.pose.hold);
      const wave=(B.pose.hr==='wave'?kk:0);
      const active=kk>.30?B:A;
      return { X, hipY, f, legs, hl, hr, down, swayLean, weight, walkK, cupLeft:active.pose.cupLeft, shrug: shrugK * 12, expr, hold, sitK, tilt: (cur.tilt ?? 0) * kk + (prev.tilt ?? 0) * (1 - kk) + (down * 0.16) + Math.sin(scene._t * 13) * 0.05 * wave, cupTilt: B.pose.sip ? -f*sip*.32 : wave * Math.sin(scene._t * 9) * 0.12, hrRest: A.pose.hr === 'rest' && B.pose.hr === 'rest', hlRest: A.pose.hl === 'rest' && B.pose.hl === 'rest', lapL: A.pose.hl === 'lap' && B.pose.hl === 'lap', lapR: A.pose.hr === 'lap' && B.pose.hr === 'lap', photo: B.key.hold === 'photo', hpOn: lerp(A.key.hp === 'on' ? 1 : 0, B.key.hp === 'on' ? 1 : 0, kk), key: cur };
    }

    // ---------- hiệu ứng nhỏ trên đầu (dấu hỏi, mồ hôi…)
    function drawFx(kind, hc, k, t) {
      if (k <= 0.01) return;
      if (kind === 'question' || kind === 'exclaim' || kind === 'idea') {
        const bob = Math.sin(t * 6) * 3;
        x.save(); x.translate(hc[0] + 70, hc[1] - 110 + bob); x.scale(k, k); x.rotate(0.12);
        wash(blob(ellPts(0, 0, 40, 40, 9), 888, 2), kind === 'idea' ? '#fbe9a8' : '#f7efe0', { edge: 8 });
        x.fillStyle = '#7a5a43'; x.font = 'bold 54px "LifeLora", "DejaVu Serif", serif'; x.textAlign = 'center'; x.textBaseline = 'middle'; x.fillText(kind === 'question' ? '?' : kind === 'exclaim' ? '!' : '*', 0, 3); x.restore();
      } else if (kind === 'sweat') {
        x.save(); x.globalAlpha = k; x.translate(hc[0] + 62, hc[1] - 40 + (1 - k) * 14);
        x.beginPath(); x.moveTo(0, -18); x.quadraticCurveTo(14, 4, 0, 14); x.quadraticCurveTo(-14, 4, 0, -18); x.fillStyle = '#9ccbe8'; x.fill(); x.strokeStyle = 'rgba(58,44,40,.6)'; x.lineWidth = 2; x.stroke(); x.restore();
      } else if (kind === 'heart') {
        x.save(); x.translate(hc[0] + 66, hc[1] - 96 - (1 - k) * 12); x.scale(k, k); x.globalAlpha = k;
        x.beginPath(); x.moveTo(0, 14); x.bezierCurveTo(-34, -10, -14, -34, 0, -14); x.bezierCurveTo(14, -34, 34, -10, 0, 14); x.fillStyle = '#d9606b'; x.fill(); x.strokeStyle = 'rgba(58,44,40,.6)'; x.lineWidth = 2; x.stroke(); x.restore();
      } else if (kind === 'sparkle') {
        x.save(); x.translate(hc[0] + 70, hc[1] - 90); x.globalAlpha = k; x.fillStyle = '#f4cf5a';
        for (let i = 0; i < 3; i++) { const a = i * 2.1 + t * 2, r = 22 + i * 6; x.beginPath(); x.arc(Math.cos(a) * r, Math.sin(a) * r * 0.7 - i * 8, 5 - i, 0, 6.28); x.fill(); } x.restore();
      }
    }

    // ---------- khung hình
    function compileScene(sc) {
      if (sc._ok) return sc;
      sc._ok = true;
      const pl = placeOf(sc.place || 'home'); sc._place = pl; sc._opening = !!sc.opening;
      sc.actors.forEach((a, i) => {
        a.idx = i; a.pal = style.volume ? portraitPalette(a.role,a.id,tl?.visualSeed||0) : roleOf(a.role,a.id); a.seed = hashStr(a.id) % 900 + 100;
        a.keys = (a.keys || [{ f: 0, pose: 'stand', face: 'neutral' }]).slice().sort((p, q) => p.f - q.f).map(k => Object.assign({}, k, { t: clamp(k.f) * (sc.t1 - sc.t0) }));
        if (a.keys[0].t > 0) a.keys.unshift(Object.assign({}, a.keys[0], { t: 0, fx: null }));
        let facing = slotOf(pl,a.keys[0].at,a.idx).x < 960 ? 1 : -1;
        for (let j=0;j<a.keys.length;j++) {
          const k=a.keys[j];
          const dx=j ? slotOf(pl,k.at,a.idx).x-slotOf(pl,a.keys[j-1].at,a.idx).x : 0;
          if (k.look==='left'||k.look==='right') facing=k.look==='left'?-1:1;
          else if (Math.abs(dx)>=8 && poseOf(k.pose).walk) facing=Math.sign(dx);
          k.defaultFacing=facing;
        }
        a.faceSign = (lt, cur, X) => {
          const look = cur.look;
          if (look === 'left') return -1; if (look === 'right') return 1;
          if (look) { const o = sc.actors.find(z => z.id === look); if (o && o.keys) { const k2 = o.keys.filter(k => k.t <= lt).pop() || o.keys[0]; const sx = slotOf(pl, k2.at, o.idx).x; if (Math.abs(sx - X) > 4) return sx > X ? 1 : -1; } }
          return cur.f2 ?? cur.defaultFacing;
        };
      });
      return sc;
    }
    function sceneAt(t) { if (!tl) return null; for (const s of tl.scenes) if (t >= s.t0 && t < s.t1) return s; return tl.scenes[tl.scenes.length - 1] || null; }

    // ====================================================================== MÁY QUAY: «cú máy» theo từng câu thoại
    // Mỗi cảnh ~20 giây được cắt thành nhiều cú máy (rộng → trung → cận mặt → cảnh hai người → cận tay/vật) đổi ở đầu các câu; giữa hai cú máy máy quay lướt mượt MOVE giây.
    const MOVE = 0.9;
    const smoother = t => { t = clamp(t); return t * t * t * (t * (t * 6 - 15) + 10); };
    const outCubic = t => 1 - Math.pow(1 - clamp(t), 3);
    const outBack = t => { t = clamp(t); return 1 + 2.2 * Math.pow(t - 1, 3) + 1.2 * Math.pow(t - 1, 2); };
    const inOutCubic = t => { t = clamp(t); return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2; };
    // các kiểu chuyển cú máy: lướt êm · giật zoom (đẩy nhanh, hơi vọt rồi hãm) · quét ngang nhanh · «dolly zoom» (nền co giãn ngược người) cho khoảnh khắc xúc động
    const MOVES = { glide: [0.9, smoother], punch: [0.34, outBack], whip: [0.42, inOutCubic], vertigo: [1.9, smoother] };
    const PROP_POSES = new Set(['stand_sip','sit_sip','hold_up', 'sit_hold_up', 'hold_photo', 'hold_menu', 'stand_cup', 'sit_cup', 'stand_phone', 'sit_phone', 'stand_rail_cup', 'wave_rail_cup']);
    const EMO_FACES = new Set(['surprise', 'sad', 'laugh', 'worried', 'stiff', 'think']);
    // người đang nói câu thoại trong khoảng [a,b] (giây trong cảnh): caption.says nếu dòng thời gian có ghi, không thì đoán: lời trong ngoặc kép → người kể («me») trừ khi có «he/she said».
    const QUOTE_RE = /[“"‘][^”"’]{2,}[”"’]/;
    function quoteSpan(text) {          // phần trăm đoạn chữ nằm trong ngoặc kép: [a,b] (0..1)
      const s = String(text || ''), i = s.search(/[“"]/), j = Math.max(s.lastIndexOf('”'), s.lastIndexOf('"'));
      return i >= 0 && j > i ? [i / s.length, (j + 1) / s.length] : null;
    }
    function speakerOf(sc, cap) {
      if (!cap || !(cap.quote != null ? cap.quote : QUOTE_RE.test(cap.text || ''))) return null;
      const ids = sc.actors.map(a => a.id);
      if (cap.says && ids.includes(cap.says)) return cap.says;
      return ids.includes('me') ? 'me' : ids[0] || null;
    }
    function buildShots(sc) {
      if (sc._shots) return sc._shots;
      const dur = sc.t1 - sc.t0, mode = (sc.cam && sc.cam.mode) || 'push', ids = sc.actors.map(a => a.id);
      const main = (sc.cam && ids.includes(sc.cam.focus)) ? sc.cam.focus : (ids.includes('me') ? 'me' : ids[0]);
      const caps = (sc.captions || []).filter(c => c.t1 > c.t0).map(c => Object.assign({}, c, { a: c.t0 - sc.t0, b: c.t1 - sc.t0 }));
      const others = id => ids.find(i => i !== id) || id;
      if (sc.film) {
        const plan = (Array.isArray(sc.shotPlan) && sc.shotPlan.length >= 2 ? sc.shotPlan : [{p:0,type:'wide',focus:main},{p:52,type:'medium',focus:main}]).slice().sort((a,b)=>a.p-b.p);
        const chosen = plan.map((sh,i) => {
          const focus = ids.includes(sh.focus) ? sh.focus : main;
          return { t:i ? dur*sh.p/100 : 0, type:sh.type === 'two' && ids.length < 2 ? 'medium' : sh.type, focus, other:others(focus), dir:i%2 ? -1 : 1, pan:0, mv:'cut', vz:0 };
        });
        chosen.forEach((sh,i)=>{sh.end=chosen[i+1]?.t ?? dur;});
        return (sc._shots = chosen);
      }
      const opening = sc._opening;      // cảnh mở đầu / đầu chương: bắt đầu bằng cận mặt rồi lùi ra hé lộ cả cảnh (móc giữ người xem)
      const layouts = ['wide', 'medium', 'wide', ids.length > 1 ? 'two' : 'medium'];
      const coverage = (Number(sc.coverage) || 0) & 3;
      const shots = [{ t: 0, type: opening ? 'reveal' : mode === 'close' ? 'medium' : layouts[coverage], focus: main, other: others(main), dir: mode === 'pull' ? -1 : 1, pan: mode === 'pan_l' ? -1 : mode === 'pan_r' ? 1 : 0, mv: 'glide', vz: 0 }];
      const minGap = mode === 'hold' ? 5.2 : 2.5, maxShots = mode === 'hold' ? 3 : 9;
      const cycle = ['medium', 'two', 'wide', 'medium', 'insert'];
      let k = coverage, lastT = opening ? 0.7 : 0;
      const xOf = id => { const ac = sc.actors.find(a => a.id === id); return ac && ac.keys && ac.keys[0] ? (slotOf(sc._place, ac.keys[0].at, ac.idx) || { x: 960 }).x : 960; };
      const emoAt = (a, b) => {
        for (const ac of sc.actors) for (const key of ac.keys || []) { const kt = key.t != null ? key.t : key.f * dur; if (kt >= a - 0.4 && kt <= b) { if (EMO_FACES.has(key.face) && key.face !== 'think') return { id: ac.id, kind: 'close' }; } }
        for (const ac of sc.actors) for (const key of ac.keys || []) { const kt = key.t != null ? key.t : key.f * dur; if (kt >= a - 0.4 && kt <= b && (key.hold || PROP_POSES.has(key.pose) && /hold_|cup|menu/.test(key.pose))) return { id: ac.id, kind: 'insert' }; }
        return null;
      };
      caps.forEach((c, i) => {
        if (i === 0 || shots.length >= maxShots || c.a - lastT < minGap) return;
        const prev = shots[shots.length - 1], sp = speakerOf(sc, c), emo = emoAt(c.a, c.b);
        let type, focus = main;
        const isLast = i === caps.length - 1;
        if (emo && emo.kind === 'close' && prev.type !== 'close') { type = 'close'; focus = emo.id; }
        else if (emo && emo.kind === 'insert' && prev.type !== 'insert') { type = 'insert'; focus = emo.id; }
        else if (isLast && (mode === 'close' || sc.mood === 'sad') && prev.type !== 'close') type = 'close';
        else if (sp && sp !== main && prev.focus !== sp) { type = 'medium'; focus = sp; }
        else { do { type = cycle[k++ % cycle.length]; } while (type === prev.type && type !== 'wide'); if (type === 'insert' && !sc.actors.some(a => (a.keys || []).some(key => key.hold || /hold_|cup|menu|phone/.test(key.pose || '')))) type = 'two'; if (ids.length < 2 && type === 'two') type = 'medium'; }
        if (type === prev.type && focus === prev.focus && type !== 'wide') return;
        let mv = 'glide', vz = 0;
        if (type === 'close' && emo && emo.kind === 'close' && /surprise|laugh/.test(((sc.actors.find(a => a.id === emo.id) || {}).keys || []).map(z => z.face).join(' '))) mv = 'punch';
        else if (Math.abs(xOf(focus) - xOf(prev.focus)) > 650 && type !== 'wide') mv = 'whip';
        if (isLast && type === 'close' && mode === 'close') { mv = 'vertigo'; vz = 1; }
        shots.push({ t: c.a - 0.05, type, focus, other: others(focus), dir: (shots.length % 2) ? -1 : 1, pan: shots.length % 2 ? 1 : -1, mv, vz });
        lastT = c.a;
      });
      shots.forEach((s, i) => { s.end = i + 1 < shots.length ? shots[i + 1].t : dur; });
      return (sc._shots = shots);
    }
    function frameOf(sh, states, lt) {
      const by = id => states.find(s => s.id === id) || states[0];
      const f = by(sh.focus), o = by(sh.other), p = clamp((lt - sh.t) / Math.max(0.5, sh.end - sh.t));
      let S = 1, cx = 960, cy = 540;
      if (!f) return { S, cx, cy };
      if (sh.type === 'reveal') { const k = smoother((lt - sh.t) / 3.0); S = lerp(2.3, 1.0, k); cx = lerp(f.X + f.f * 30, 960, k); cy = lerp(f.hipY - 268, 540, k); return { S, cx: clamp(cx, 960 / S, 1920 - 960 / S), cy: clamp(cy, 540 / S, 1080 - 540 / S) }; }
      if (sh.type === 'medium') { S = 1.62; cx = f.X + f.f * 40; cy = f.hipY - 205; }
      else if (sh.type === 'close') { S = 2.5; cx = f.X + f.f * 30; cy = f.hipY - 268; }
      else if (sh.type === 'two') { const dx = Math.abs(f.X - o.X); S = clamp(1560 / (dx + 560), 1.08, 1.55); cx = (f.X + o.X) / 2; cy = (f.hipY + o.hipY) / 2 - 215; }
      else if (sh.type === 'insert') { const h = f.hr || [f.X, f.hipY - 150]; S = 2.15; cx = (h[0] + f.X) / 2; cy = Math.min(h[1], f.hipY - 150) + 10; }
      else { S = 1.0 + 0.04 * (sh.dir > 0 ? p : 1 - p); cx = 960 + sh.pan * (p - 0.5) * 120; cy = 540; }
      if (sh.type !== 'wide') { S *= 1 + 0.035 * sh.dir * (p - 0.5); cx += sh.pan * (p - 0.5) * 36; }
      cx = clamp(cx, 960 / S, 1920 - 960 / S); cy = clamp(cy, 540 / S, 1080 - 540 / S);
      return { S, cx, cy };
    }
    function cameraOf(sc, lt, dur, states) {
      const shots = buildShots(sc);
      let i = 0; for (let k = 0; k < shots.length; k++) if (shots[k].t <= lt) i = k;
      const cur = shots[i], prev = shots[Math.max(0, i - 1)], B = frameOf(cur, states, lt);
      let cam;
      if (i === 0 || cur.mv === 'cut') cam = { S: B.S, cx: B.cx, cy: B.cy, vz: cur.vz || 0, mv: 'glide', shot:cur.type };
      else {
        const [md, fn] = MOVES[cur.mv] || MOVES.glide, mr = (lt - cur.t) / md, m = fn(mr), A = frameOf(prev, states, lt);
        cam = { S: Math.exp(lerp(Math.log(A.S), Math.log(B.S), m)), cx: lerp(A.cx, B.cx, m), cy: lerp(A.cy, B.cy, m), vz: lerp(prev.vz || 0, cur.vz || 0, smoother(mr)), mv: cur.mv, shot: cur.type };
      }
      // giật zoom phản ứng: khi nhân vật bật hiệu ứng (dấu !, ?, giọt mồ hôi, tim…) máy quay đẩy nhanh vào người đó rồi nhả ra
      for (const a of sc.actors) for (const key of a.keys || []) {
        if (!key.fx) continue;
        const u = lt - (key.t || 0); if (u < -0.02 || u > 1.5) continue;
        const bump = u < 0.2 ? outCubic(u / 0.2) : 1 - smoother((u - 0.2) / 1.3), st = states.find(z => z.id === a.id);
        if (!st) continue;
        cam.S *= 1 + 0.1 * bump; cam.cx = lerp(cam.cx, st.X, 0.34 * bump); cam.cy = lerp(cam.cy, st.hipY - 255, 0.26 * bump);
      }
      cam.cx = clamp(cam.cx, 960 / cam.S, 1920 - 960 / cam.S); cam.cy = clamp(cam.cy, 540 / cam.S, 1080 - 540 / cam.S);
      return cam;
    }

    // ====================================================================== ÁNH SÁNG, BỤI, HẠT PHIM
    const LIGHT = {
      morning: { key: [255, 214, 150, 0.46], shade: [120, 140, 190, 0.10], shaft: [255, 232, 180], shafts: 0.12 },
      day: { key: [255, 238, 200, 0.28], shade: [140, 150, 190, 0.06], shaft: [255, 246, 214], shafts: 0.09 },
      evening: { key: [255, 150, 70, 0.52], shade: [110, 70, 120, 0.20], shaft: [255, 176, 100], shafts: 0.16 },
      night: { key: [255, 190, 110, 0.46], shade: [40, 52, 104, 0.34], shaft: [255, 214, 150], shafts: 0 }
    };
    function drawLight(t, tod, mood, focusPt) {
      const L = LIGHT[tod] || LIGHT.day, flick = tod === 'night' || tod === 'evening' ? 1 + Math.sin(t * 7.1) * 0.015 + Math.sin(t * 2.3) * 0.02 : 1;
      x.save();
      // bóng lạnh + viền tối + tông tâm trạng: một lớp dựng sẵn, nhân một lần
      x.globalCompositeOperation = 'multiply'; x.globalAlpha = Math.min(1, style.light); x.drawImage(shadeLayer(tod, mood), 0, 0); x.globalAlpha = 1;
      // ánh sáng chính: vùng sáng ấm từ trên-trái (hoặc quanh nhân vật chính khi trời tối)
      x.globalCompositeOperation = 'screen';
      const k = L.key, cx = tod === 'night' || tod === 'evening' ? lerp(W * 0.22, focusPt[0], 0.6) : W * 0.2, cy = tod === 'night' ? lerp(H * 0.15, focusPt[1], 0.6) : H * 0.05;
      const g = x.createRadialGradient(cx, cy, 20, cx, cy, tod === 'night' ? H * 0.78 : H * 1.25);
      const ls = Math.min(1, style.light + 0.1); g.addColorStop(0, 'rgba(' + k[0] + ',' + k[1] + ',' + k[2] + ',' + (k[3] * flick * ls) + ')'); g.addColorStop(0.55, 'rgba(' + k[0] + ',' + k[1] + ',' + k[2] + ',' + (k[3] * 0.32 * flick * ls) + ')'); g.addColorStop(1, 'rgba(' + k[0] + ',' + k[1] + ',' + k[2] + ',0)');
      x.fillStyle = g; x.fillRect(0, 0, W, H);
      // tia sáng xiên (sáng/chiều)
      if (L.shafts > 0 && !style.clear) {
        const sw = Math.sin(t * 0.35) * 24;
        for (let i = 0; i < 3; i++) {
          const x0 = W * (0.12 + i * 0.2) + sw * (i + 1) * 0.4, wdt = 120 + i * 46;
          const gg = x.createLinearGradient(x0, 0, x0 + 380, H); gg.addColorStop(0, 'rgba(' + L.shaft.join(',') + ',' + (L.shafts * (1 - i * 0.22)) + ')'); gg.addColorStop(1, 'rgba(' + L.shaft.join(',') + ',0)');
          x.fillStyle = gg; x.beginPath(); x.moveTo(x0, -20); x.lineTo(x0 + wdt, -20); x.lineTo(x0 + wdt + 520, H + 20); x.lineTo(x0 + 520 - wdt * 0.2, H + 20); x.closePath(); x.fill();
        }
      }
      x.restore();
    }
    // bụi + đốm sáng bay trong không khí: hàm THUẦN của t (các cửa sổ dựng song song vẽ khung theo thứ tự bất kỳ nên không được có trạng thái).
    function drawDust(t, tod, cam) {
      const night = tod === 'night', n = Math.round(54 * style.dust);
      x.save(); x.globalCompositeOperation = 'screen';
      for (let i = 0; i < n; i++) {
        const h1 = (Math.sin(i * 12.9898) * 43758.5453) % 1, h2 = (Math.sin(i * 78.233) * 12543.7234) % 1, h3 = (Math.sin(i * 39.346) * 9391.17) % 1;
        const a1 = Math.abs(h1), a2 = Math.abs(h2), a3 = Math.abs(h3), depth = 0.4 + a3 * 1.2;
        const px = (((a1 * (W + 200) + t * (6 + a3 * 16) * (i % 2 ? 1 : -0.6) + Math.sin(t * 0.6 + i) * 22 - (cam.cx - 960) * (depth - 0.8) * 0.9) % (W + 200)) + (W + 200)) % (W + 200) - 100;
        const py = (((a2 * (H + 120) - t * (5 + a3 * 9) + Math.cos(t * 0.5 + i * 1.7) * 14) % (H + 120)) + (H + 120)) % (H + 120) - 60;
        const r = (night ? 1.4 : 1.1) + a3 * 2.6 * depth, tw = 0.35 + 0.65 * Math.abs(Math.sin(t * (0.8 + a1 * 1.6) + i * 2.3));
        const big = i % 9 === 0;
        if (big) { const rr = 20 + a3 * 34, gb = x.createRadialGradient(px, py, 0, px, py, rr); gb.addColorStop(0, 'rgba(255,236,196,' + (0.10 * tw) + ')'); gb.addColorStop(1, 'rgba(255,236,196,0)'); x.fillStyle = gb; x.beginPath(); x.arc(px, py, rr, 0, 6.2832); x.fill(); }
        else { x.globalAlpha = (night ? 0.5 : 0.42) * tw; x.fillStyle = night ? '#ffe6b4' : '#fffaf0'; x.beginPath(); x.arc(px, py, r, 0, 6.2832); x.fill(); }
      }
      x.restore();
    }
    function drawGrade(t) {
      if(!style.tooth && !style.sepia)return;
      const gi = Math.floor(t * 12), ox = Math.abs((Math.sin(gi * 12.9898) * 43758.5) % 512), oy = Math.abs((Math.sin(gi * 78.233) * 12543.7) % 512);
      x.save(); x.globalCompositeOperation = 'source-over'; x.globalAlpha = Math.min(1, style.tooth); x.translate(ox - 512, oy - 512); x.fillStyle = toothPat; x.fillRect(0, 0, W + 512, H + 512); x.restore();
      if (style.sepia) drawSepia(t, gi);
    }
    // phim cũ: bỏ màu sang nâu ố, viền cháy, vệt xước dọc + chớp sáng nhẹ
    function drawSepia(t, gi) {
      x.save(); x.setTransform(1, 0, 0, 1, 0, 0);
      x.globalCompositeOperation = 'saturation'; x.globalAlpha = 0.85; x.fillStyle = '#808080'; x.fillRect(0, 0, W, H);
      x.globalCompositeOperation = 'multiply'; x.globalAlpha = 0.78; x.fillStyle = '#f0d9b0'; x.fillRect(0, 0, W, H);
      x.globalCompositeOperation = 'screen'; x.globalAlpha = 0.16; x.fillStyle = '#c9a26a'; x.fillRect(0, 0, W, H);        // nâng vùng tối cho đỡ bí
      x.globalCompositeOperation = 'source-over';
      const r = n => Math.abs((Math.sin(gi * 12.9898 + n * 78.233) * 43758.5453) % 1), flick = 0.05 + 0.04 * r(1);
      x.globalAlpha = flick; x.fillStyle = '#fff1d0'; x.fillRect(0, 0, W, H);
      x.globalAlpha = 0.5; x.strokeStyle = 'rgba(255,248,230,.55)'; x.lineWidth = 1.4;
      for (let i = 0; i < 3; i++) { if (r(i + 3) < 0.45) continue; const px = r(i + 7) * W; x.beginPath(); x.moveTo(px, 0); x.lineTo(px + (r(i + 9) - 0.5) * 8, H); x.stroke(); }
      const v = x.createRadialGradient(W / 2, H / 2, H * 0.4, W / 2, H / 2, H * 0.98); v.addColorStop(0, 'rgba(40,24,10,0)'); v.addColorStop(1, 'rgba(40,24,10,.42)');
      x.globalAlpha = 1; x.fillStyle = v; x.fillRect(0, 0, W, H);
      x.restore();
    }

    // ====================================================================== CHÚ THÍCH: dải giấy, chữ sáng dần theo lời đọc
    function wrapWords(words, maxW) {
      const lines = []; let cur = [];
      for (const w of words) { const test = cur.concat(w).map(z => z.s).join(' '); if (x.measureText(test).width > maxW && cur.length) { lines.push(cur); cur = [w]; } else cur.push(w); }
      if (cur.length) lines.push(cur);
      return lines.slice(0, 3);
    }
    function drawCaption(c, t) {
      const k = Math.min(seg(t, c.t0, c.t0 + 0.3), 1 - seg(t, c.t1 - 0.25, c.t1));
      if (k <= 0.01 || !c.text) return;
      const sz = Math.round(46 * W / 1920);
      x.save(); x.globalAlpha = k;
      x.font = 'italic 500 ' + sz + 'px "LifeLora", "DejaVu Serif", Georgia, serif'; x.textAlign = 'left'; x.textBaseline = 'middle';
      const words = String(c.text).split(/\s+/).filter(Boolean).map(s => ({ s, n: s.length + 1 })), tot = words.reduce((a, w) => a + w.n, 0) || 1;
      let acc = 0; words.forEach(w => { w.a = acc / tot; acc += w.n; w.b = acc / tot; });
      const lines = wrapWords(words, W * 0.76), lh = sz * 1.32, space = x.measureText(' ').width;
      const widths = lines.map(l => l.reduce((a, w) => a + x.measureText(w.s).width, 0) + space * (l.length - 1)), wmax = Math.max(...widths);
      const bh = lines.length * lh + 34, bw = wmax + 84, bx = W / 2 - bw / 2, by = H - 46 - bh + (1 - k) * 16;
      x.translate(W / 2, by + bh / 2); x.rotate(-0.004); x.translate(-W / 2, -(by + bh / 2));
      // dải giấy kem có bóng
      const strip = blob(rectPts(bx, by, bx + bw, by + bh, 1.4), 7 + (c.t0 * 10 | 0), 1.6);
      x.save(); x.fillStyle = '#2a170c'; x.globalAlpha = 0.18 * k; x.translate(7, 11); x.fill(strip); x.restore();
      x.fillStyle = '#f6ecd4'; x.fill(strip); x.save(); x.clip(strip); x.globalAlpha = 0.5; x.strokeStyle = '#d6c29a'; x.lineWidth = 8; x.stroke(strip); x.restore();
      x.lineWidth = 1.6; x.strokeStyle = 'rgba(120,84,50,.5)'; x.stroke(strip);
      const p = clamp((t - c.t0) / Math.max(0.4, c.t1 - c.t0 - 0.25));
      lines.forEach((l, li) => {
        let px = W / 2 - widths[li] / 2; const py = by + 17 + lh / 2 + li * lh;
        for (const w of l) {
          const lit = clamp((p - w.a) / Math.max(0.02, w.b - w.a));
          x.globalAlpha = k * (0.38 + 0.62 * lit); x.fillStyle = lit > 0.5 ? '#3b2618' : '#6f5a46'; x.fillText(w.s, px, py - lit * 1.5);
          px += x.measureText(w.s).width + space;
        }
      });
      x.restore();
    }
    // biển treo giấy: tên truyện lúc mở đầu, tên chương ở các chương sau
    function drawBanner(kind, text, sub, t, t0) {
      const age = t - t0, dur = kind === 'title' ? 4.2 : 3.4;
      if (age < 0 || age > dur) return;
      const drop = Math.min(1, age / 0.9), out = clamp((age - (dur - 0.7)) / 0.7);
      const bounce = drop < 1 ? 1 - Math.pow(1 - drop, 3) * Math.cos(drop * 9) : 1;
      const big = kind === 'title', bw = big ? 1180 : 760, bh = big ? (sub ? 250 : 200) : 128, cx = big ? W / 2 : 80 + bw / 2, ty = big ? 200 : 118;
      const y = lerp(-bh - 140, ty, clamp(bounce, 0, 1.06)) - out * (bh + 240);
      const sw = Math.sin(age * 2.2) * 0.012 * (1 - drop * 0.6);
      x.save(); x.translate(cx, y - bh / 2 - 26); x.rotate(sw); x.translate(0, bh / 2 + 26);
      x.strokeStyle = '#5b3a24'; x.lineWidth = 4; x.beginPath(); x.moveTo(-bw * 0.36, -bh / 2); x.lineTo(-bw * 0.36, -bh / 2 - 400); x.moveTo(bw * 0.36, -bh / 2); x.lineTo(bw * 0.36, -bh / 2 - 400); x.stroke();
      const prev = G.sh; G.sh = 1.8;
      wash(blob(rectPts(-bw / 2, -bh / 2, bw / 2, bh / 2, 2), 301, 2.2), '#f6ecd4', { edge: 14 });
      wash(blob(rectPts(-bw / 2 + 16, -bh / 2 + 14, bw / 2 - 16, -bh / 2 + 26, 1), 302, 1), big ? '#b5563c' : '#4f8a86', { edge: 3, lw: 1.4, shadow: false });
      G.sh = prev;
      x.fillStyle = '#3b2618'; x.textAlign = 'center'; x.textBaseline = 'middle';
      if (big) {
        x.font = '600 66px "LifeLora", "DejaVu Serif", Georgia, serif';
        const ws = String(text).split(' '), ls = []; let cur = ''; for (const w of ws) { const tt = cur ? cur + ' ' + w : w; if (x.measureText(tt).width > bw - 120 && cur) { ls.push(cur); cur = w; } else cur = tt; } if (cur) ls.push(cur);
        const lines = ls.slice(0, 2), lh = 78, y0 = (sub ? -22 : 6) - (lines.length - 1) * lh / 2;
        lines.forEach((s, i) => x.fillText(s, 0, y0 + i * lh));
        if (sub) { x.font = 'italic 400 34px "LifeLora", "DejaVu Serif", Georgia, serif'; x.fillStyle = '#6f5a46'; x.fillText(sub, 0, bh / 2 - 44); }
      } else {
        x.font = 'italic 400 30px "LifeLora", "DejaVu Serif", Georgia, serif'; x.fillStyle = '#6f5a46'; x.fillText(sub || '', 0, -20);
        x.font = '600 44px "LifeLora", "DejaVu Serif", Georgia, serif'; x.fillStyle = '#3b2618'; x.fillText(text, 0, 22);
      }
      x.restore();
    }

    // ====================================================================== KHUNG HÌNH
    function setCam(cam, kx, ks, sway, roll) {
      const S = 1 + (cam.S - 1) * ks, k = W / 1920;
      let cxl = 960 + (cam.cx - 960) * kx, cyl = cam.cy;
      if (ks < 1) { cxl = clamp(cxl, 960 / S, 1920 - 960 / S); cyl = clamp(cyl, 540 / S, 1080 - 540 / S); }
      x.setTransform(S * k, 0, 0, S * k, W / 2 - S * cxl * k, H / 2 - S * cyl * k);
      if (sway || roll) { x.translate(960 + sway, 540); x.rotate(roll); x.translate(-960, -540); }
    }
    const blinkOf = (seed, t) => { const per = 3.2 + (seed % 7) * 0.31, ph = (t + seed * 0.37) % per; return ph < 0.13; };
    // độ mở miệng 0..1 của người đang nói: theo đường lớn-nhỏ (đo từ giọng đọc thật) nếu dòng thời gian có `env`, không thì nhịp âm tiết giả.
    function talkAmp(sc, t) {
      const e = sc.env;
      if (e && e.v && e.v.length) { const u = (t - e.t0) * e.fps, i = Math.floor(u); if (i < 0 || i >= e.v.length - 1) return 0; return clamp(lerp(e.v[i], e.v[i + 1], u - i)); }
      const s = Math.sin(t * 11.3) * 0.5 + Math.sin(t * 17.9 + 1.3) * 0.35 + Math.sin(t * 5.1 + 0.4) * 0.3;
      return clamp(0.5 + s * 0.7) * (Math.sin(t * 2.7) > -0.55 ? 1 : 0.15);
    }

    let dofA = null, dofB = null;
    function blurBg(amt) {
      if (!dofA) { dofA = mk(); dofA.width = Math.ceil(W / 2); dofA.height = Math.ceil(H / 2); dofB = mk(); dofB.width = dofA.width; dofB.height = dofA.height; }
      const a = dofA.getContext('2d'), b = dofB.getContext('2d'), w2 = dofA.width, h2 = dofA.height;
      x.setTransform(1, 0, 0, 1, 0, 0); x.globalAlpha = 1; x.globalCompositeOperation = 'source-over';
      a.setTransform(1, 0, 0, 1, 0, 0); a.globalAlpha = 1; a.drawImage(canvas, 0, 0, w2, h2);
      b.setTransform(1, 0, 0, 1, 0, 0); b.globalAlpha = 1; b.filter = 'blur(' + (1 + 3.4 * amt).toFixed(2) + 'px)'; b.drawImage(dofA, 0, 0); b.filter = 'none';
      x.drawImage(dofB, 0, 0, W, H);
    }
    // số khung con để nhoè chuyển động (chỉ khi máy quay đang quét/giật nhanh)
    function blurSubframes(sc, lt) {
      const shots = buildShots(sc); let i = 0; for (let k = 0; k < shots.length; k++) if (shots[k].t <= lt) i = k;
      const cur = shots[i]; if (!i) return 0;
      const m = MOVES[cur.mv]; if (!m || (cur.mv !== 'whip' && cur.mv !== 'punch')) return 0;
      const r = (lt - cur.t) / m[0];
      if (cur.mv === 'whip') return r > 0.1 && r < 0.9 ? 5 : 0;
      return r >= 0 && r < 0.5 ? 3 : 0;
    }

    function speakerAtT(sc, t) {
      const cap = (sc.captions || []).find(c => t >= c.t0 && t <= c.t1); if (!cap) return null;
      const sp = speakerOf(sc, cap); if (!sp) return null;
      const q = quoteSpan(cap.text), pr = (t - cap.t0) / Math.max(0.2, cap.t1 - cap.t0);
      return q && (pr < q[0] - 0.03 || pr > q[1] + 0.02) ? null : sp;
    }
    const hashN = n => { const v = Math.sin(n * 12.9898) * 43758.5453; return v - Math.floor(v); };

    function renderScene(t, sc0, lt0) {
      const sc = compileScene(sc0), pl = sc._place, dur = sc.t1 - sc.t0, lt = clamp(lt0 == null ? t - sc.t0 : lt0, 0, dur), tt = sc.t0 + lt;
      sc._t = tt;
      x.setTransform(1, 0, 0, 1, 0, 0); x.globalAlpha = 1; x.globalCompositeOperation = 'source-over'; x.fillStyle = '#efe2c9'; x.fillRect(0, 0, W, H);
      const states = sc.actors.map(a => Object.assign({ id: a.id, a }, actorState(a, sc, lt, pl)));
      const cam = forced ? thumbCam(forced, states) : cameraOf(sc, lt, dur, states);
      view = { cam, states };
      const sway = Math.sin(tt * 2.1) * 2.4 + Math.sin(tt * 5.3) * 0.9, roll = Math.sin(tt * 2.1 + 0.6) * 0.0016;
      const tod = sc.tod || 'day';
      // người nói + độ mở miệng
      const cap = (sc.captions || []).find(c => tt >= c.t0 && tt <= c.t1);
      let speaker = cap && !forced ? speakerOf(sc, cap) : null;
      if (speaker) { const sp = quoteSpan(cap.text), pr = (tt - cap.t0) / Math.max(0.2, cap.t1 - cap.t0); if (sp && (pr < sp[0] - 0.03 || pr > sp[1] + 0.02)) speaker = null; }
      const amp = speaker ? talkAmp(sc, tt) : 0;
      const bf = style.boil ? Math.floor(tt * style.boil) : 0;
      const vz = cam.vz || 0;
      // --- lớp xa (nền): trượt chậm hơn máy quay
      G.sh = 0.55; G.boil = 0;
      setCam(cam, 0.84, 1 - 0.34 * vz, pl.sway === false ? 0 : sway, pl.sway === false ? 0 : roll);
      pl.bg(tt, tod);
      // nhoè nền (độ sâu trường ảnh): cảnh càng cận, nền càng mờ; chỉ làm trên bản thu nhỏ nên rẻ
      const dofAmt = style.dof ? clamp((cam.S - 1.35) / 1.1) : 0;
      if (dofAmt > 0.04) blurBg(dofAmt);
      // --- lớp giữa: người + người đứng thế chỗ
      G.sh = 1; G.boil = bf;
      setCam(cam, 1, 1, pl.sway === false ? 0 : sway, pl.sway === false ? 0 : roll);
      const occupied = new Set(sc.actors.map(a => (slotOf(pl, a.keys[0].at, a.idx) || {}).x));
      if (pl.extras) pl.extras(tt, sc.extras ?? 0, occupied, { drawPerson, standLegs, seatLegs, roleOf, hashStr, ROLES, faceOf });
      const order = states.slice().sort((p, q) => (q.sitK - p.sitK) || (p.X - q.X));
      const fxQueue = [];
      for (const s of order) {
        const a = s.a, talking = speaker === a.id ? amp : 0, ph = a.seed * 0.37, sit = s.sitK;
        // --- sống động: thở, dồn trọng tâm (chân đứng yên, thân đưa qua lại), đầu lệch nhịp theo thân, mắt đảo nhẹ, hơi nghiêng đầu
        let spk = 0; for (let m = 0; m < 6; m++) if (speakerAtT(sc, tt - m * 0.12) === a.id) spk++; spk /= 6;
        const gest = spk * (0.4 + 0.6 * amp), breath = Math.sin(tt * 1.9 + a.seed);
        const sway2 = (Math.sin(tt * 1.15 + ph) * 5.5 + Math.sin(tt * 2.3 + ph * 2) * 1.8) * (1 - sit * 0.55) + s.f * spk * 4;
        const wander = Math.sin(tt * 0.8 + ph) * 0.03 + Math.sin(tt * 1.9 + ph * 3) * 0.012;
        // gật đầu khi bắt đầu mỗi câu (xen kẽ từng người), người đang nói thì không
        let nod = 0; if (cap && !talking) { const u = tt - cap.t0; if (u >= 0 && u < 0.8 && ((sc.captions.indexOf(cap) + a.idx) % 2 === 0)) nod = Math.sin(u / 0.8 * Math.PI); }
        // giật nảy khi có dấu !, ?, mồ hôi, tim… (đệm nhún trước khi bật lên)
        let pop = 0; for (const kq of a.keys) if (kq.fx) { const u = lt - kq.t; if (u >= -0.12 && u < 0.5) pop = Math.max(pop, u < 0 ? -0.35 * Math.sin(-u / 0.12 * 1.5708) : Math.sin(u / 0.5 * Math.PI)); }
        // mắt đảo: mỗi ~0.9 giây liếc sang chỗ khác, chuyển mượt trong 0.15 giây
        const stp = tt * 1.1 + ph, step = Math.floor(stp), sm = Math.min(1, (stp - step) / 0.16), sms = sm * sm * (3 - 2 * sm);
        const sacX = (hashN(step * 7 + a.seed) * (sms) + hashN((step - 1) * 7 + a.seed) * (1 - sms) - 0.5) * 0.9, sacY = (hashN(step * 11 + a.seed + 3) * sms + hashN((step - 1) * 11 + a.seed + 3) * (1 - sms) - 0.5) * 0.5;
        const key = s.key;
        // tay: người đang nói đưa tay lên theo nhịp lời; tay thả thì đung đưa nhẹ; tay cầm đồ vật thì giữ nguyên
        const hand = (pt, side, rest, lap) => {
          if (s.hold || !(rest || lap)) return pt;
          const lift = (rest ? 58 : 26) * spk * (0.55 + 0.45 * amp);
          const ox = Math.sin(tt * 4.1 + ph + side * 1.7) * 22 * gest + Math.sin(tt * 0.9 + ph + side) * 6 * (1 - spk) + s.f * 18 * gest;
          const oy = -lift - Math.abs(Math.sin(tt * 3.1 + ph * 1.3 + side)) * 34 * gest + Math.sin(tt * 1.3 + ph * 2 + side) * 3 * (1 - spk);
          return [pt[0] + ox, pt[1] + oy];
        };
        const o = { x: s.X + sway2, hipY: s.hipY, f: s.f, pal: a.pal, seed: a.seed, legs: s.legs, hl: hand(s.hl, -1, s.hlRest, s.lapL), hr: hand(s.hr, 1, s.hrRest, s.lapR), hold: s.hold, cupLeft:s.cupLeft, lean:(s.swayLean||0)+s.f*(s.weight||0)+spk*s.f*5, down: s.down, expr: s.expr,
          look: [s.f * 0.4 + sacX, (s.down ? 0.9 : 0.1) + sacY], tilt: s.tilt + wander + Math.sin(tt * 9 + a.idx) * 0.03 * talking + nod * 0.04 - Math.max(0, pop) * 0.05, blink: !forced && blinkOf(a.seed, tt) && !s.expr.shut,
          t: tt, shrug: s.shrug, cupTilt: s.cupTilt, slump: s.down * 8 - breath * 1.5+(s.weight||0)*.53, headDy: s.down * 24 + Math.sin(tt * 10 + a.idx) * 3 * talking + nod * 7 - breath * 1.1, headDx: -sway2 * 0.35 + Math.sin(tt * 1.1 + ph) * 2, hpOn: s.hpOn, photo: s.photo, talk: talking };
        o.hl = [o.hl[0] + sway2, o.hl[1]]; o.hr = [o.hr[0] + sway2, o.hr[1]];      // chân giữ nguyên chỗ; chỉ thân + tay đưa theo
        const jump = style.volume ? 0 : Math.max(0, pop) * 15 + Math.min(0, pop) * 6;
        x.save(); x.translate(0, -jump); s.res = drawPerson(o); x.restore();
        if (jump) s.res = Object.assign({}, s.res, { hc: [s.res.hc[0], s.res.hc[1] - jump] });
        if (key.fx) {
          const t0 = key.t, k = Math.min(seg(lt, t0, t0 + 0.3), 1 - seg(lt, t0 + (key.fxDur || 1.8) - 0.4, t0 + (key.fxDur || 1.8)));
          fxQueue.push([key.fx, s.res.hc, k]);
        }
      }
      for (const [kind, hc, k] of fxQueue) drawFx(kind, hc, k, tt);
      // --- lớp gần: vật trước mặt người, trượt nhanh hơn máy quay
      if (pl.fg) { G.sh = 1.5; setCam(cam, 1.2, 1.04, pl.sway === false ? 0 : sway, pl.sway === false ? 0 : roll); pl.fg(tt, tod); }
      G.sh = 1; G.boil = 0;
      x.setTransform(1, 0, 0, 1, 0, 0);
      const fs = states.find(z => z.id === (speaker || (sc.cam && sc.cam.focus))) || states[0];
      const focusPt = fs ? [clamp(((fs.X - cam.cx) * cam.S + 960) * W / 1920, 0, W), clamp(((fs.hipY - 260 - cam.cy) * cam.S + 540) * H / 1080, 0, H)] : [W / 2, H / 2];
      drawLight(tt, tod, sc.mood || '', focusPt);
      drawDust(tt, tod, cam);
      drawGrade(tt);
    }

    // Cú máy cận vật: vẽ cùng chất liệu Canvas, chèn vào khung hình trước lớp phụ đề.
    function drawDetail(detail, t, sc) {
      const u = t - detail.t0, d = detail.t1 - detail.t0;
      const a = Math.min(ease(u / 0.20), ease((d - u) / 0.16));
      if (a <= 0) return;
      x.save();
      x.globalAlpha = a;
      const bg = x.createLinearGradient(0, 0, W, H);
      const night = sc.tod === 'night' || sc.tod === 'evening';
      bg.addColorStop(0, night ? '#82656d' : '#e1bd94');
      bg.addColorStop(0.62, night ? '#b49387' : '#f4dfbc');
      bg.addColorStop(1, night ? '#493e56' : '#b98a6d');
      x.fillStyle = bg; x.fillRect(0, 0, W, H);
      x.translate(W * 0.5, H * 0.46);
      x.scale(W / 1920 * (1 + 0.04 * u / d), H / 1080 * (1 + 0.04 * u / d));
      const old = G.boil, oldSh = G.sh;
      G.boil = 0; G.sh = 0.8;
      const oval = (cx, cy, rx, ry, seed, color) => wash(blob(ellPts(cx, cy, rx, ry, 16), seed, 2), color);
      const box = (x0, y0, x1, y1, seed, color) => wash(blob(rectPts(x0, y0, x1, y1, 2), seed, 2), color);
      oval(30, 205, 350, 56, 1, night ? '#66505a' : '#ba9073');
      if (detail.kind === 'cake') {
        oval(0, 164, 325, 66, 2, '#ece3dd');
        oval(0, 150, 280, 53, 3, '#fff3dd');
        box(-228, -35, 228, 145, 4, '#c38267');
        oval(0, 135, 228, 45, 5, '#ca8d6d');
        box(-228, -35, 228, 46, 6, '#efb6ac');
        oval(0, -32, 230, 68, 7, '#f8d9c8');
        for (let i = 0; i < 9; i++) oval((i - 4) * 51, 42 + Math.sin(i * Math.PI / 8) * 15, 18, 12, 20 + i, '#f5c5ba');
        const digits = detail.age ? String(detail.age).split('') : ['', '', ''];
        digits.forEach((digit, i) => {
          const px = (i - (digits.length - 1) / 2) * 68;
          box(px - 21, -154, px + 21, -47, 40 + i, '#fff0bd');
          if (digit) {
            x.textAlign = 'center'; x.font = 'bold 59px Georgia, serif'; x.fillStyle = '#903047'; x.fillText(digit, px, -82);
          } else line([[px - 15, -121], [px + 16, -106]], '#b65a6e', 6, 1);
          line([[px, -153], [px, -170]], '#6b3d39', 4, 1);
          oval(px + Math.sin(t * 13 + i) * 3, -184, 11, 23 + Math.sin(t * 9 + i) * 3, 50 + i, '#ffbc65');
        });
      } else if (detail.kind === 'phone') {
        x.save(); x.rotate(-0.18);
        box(-116, -240, 116, 231, 61, '#404956');
        box(-97, -215, 97, 189, 62, '#253241');
        box(-85, -188, 85, 178, 63, '#354656');
        line([[-58, -162], [30, -162]], '#8495a3', 8, .55);
        line([[-62, -114], [-25, -114]], '#b2a1ad', 6, .65);
        oval(0, 210, 15, 10, 64, '#798a92');
        x.restore();
      } else if (detail.kind === 'letter') {
        x.save(); x.rotate(-0.12);
        box(-265, -139, 265, 164, 71, '#ecdbb8');
        line([[-251, 147], [-18, -1], [250, 148]], '#b89a74', 7, .9);
        wash(blob([[-261, -136], [261, -136], [0, 45]], 72, 2), '#fff0cc');
        oval(0, 40, 28, 24, 73, '#a5555c');
        x.restore();
      }
      G.boil = old; G.sh = oldSh;
      x.restore();
    }

    const TRANS_SEC = 0.8;
    let snapA = null, snapB = null, mbAcc = null;
    function drawFrame(t) {
      const sc = sceneAt(t);
      x.setTransform(1, 0, 0, 1, 0, 0); x.globalAlpha = 1; x.globalCompositeOperation = 'source-over';
      if (!sc) { x.fillStyle = '#efe2c9'; x.fillRect(0, 0, W, H); return; }
      const idx = tl.scenes.indexOf(sc), nxt = tl.scenes[idx + 1], toEnd = sc.t1 - t;
      if (nxt && toEnd < TRANS_SEC && !sc.noFadeOut) {
        // chuyển cảnh: phông mới trượt / rơi / mở vòng vào trên phông cũ
        const q = ease(1 - toEnd / TRANS_SEC), kind = idx % 3;
        if (!snapA) { snapA = mk(); snapA.width = W; snapA.height = H; snapB = mk(); snapB.width = W; snapB.height = H; }
        renderScene(t, nxt, 0); snapB.getContext('2d').drawImage(canvas, 0, 0);
        renderScene(t, sc);
        snapA.getContext('2d').drawImage(canvas, 0, 0);
        x.setTransform(1, 0, 0, 1, 0, 0); x.globalCompositeOperation = 'source-over'; x.globalAlpha = 1;
        x.drawImage(snapA, -q * W * 0.12, 0);
        x.fillStyle = 'rgba(30,18,10,' + (0.28 * q) + ')'; x.fillRect(0, 0, W, H);
        let ox = 0, oy = 0;
        if (kind === 0) ox = (1 - q) * W; else if (kind === 1) oy = -(1 - q) * H * (1 + 0.04 * Math.sin(q * 3.14));
        x.save();
        if (kind === 2) { x.beginPath(); x.arc(W / 2, H * 0.55, q * Math.hypot(W, H) * 0.62, 0, 6.2832); x.clip(); }
        else { x.shadowColor = 'rgba(30,16,8,.55)'; x.shadowBlur = 40; x.shadowOffsetX = kind === 0 ? -14 : 0; x.shadowOffsetY = kind === 1 ? 14 : 0; }
        x.drawImage(snapB, ox, oy);
        x.restore();
      } else {
        const nb = style.clear ? 0 : blurSubframes(compileScene(sc), clamp(t - sc.t0, 0, sc.t1 - sc.t0));
        if (nb > 1) {
          // nhoè chuyển động: dựng nhiều khung con trong «cửa chập» ~1/2 khung rồi lấy trung bình
          if (!mbAcc) { mbAcc = mk(); mbAcc.width = W; mbAcc.height = H; }
          const ag = mbAcc.getContext('2d'), shutter = 0.6 / 30;
          for (let i = 0; i < nb; i++) {
            renderScene(t + shutter * (i / (nb - 1) - 0.5), sc);
            ag.setTransform(1, 0, 0, 1, 0, 0); ag.globalCompositeOperation = 'source-over'; ag.globalAlpha = i === 0 ? 1 : 1 / (i + 1); ag.drawImage(canvas, 0, 0);
          }
          x.setTransform(1, 0, 0, 1, 0, 0); x.globalCompositeOperation = 'source-over'; x.globalAlpha = 1; x.drawImage(mbAcc, 0, 0);
        } else renderScene(t, sc);
      }
      x.setTransform(1, 0, 0, 1, 0, 0); x.globalAlpha = 1; x.globalCompositeOperation = 'source-over';
      const detail = (sc.details || []).find(d => t >= d.t0 && t < d.t1);
      if (detail && (!nxt || toEnd >= TRANS_SEC)) drawDetail(detail, t, sc);
      // biển treo: tên truyện (đầu video) / tên chương
      if (tl.title && idx === 0) drawBanner('title', tl.title, tl.byline || '', t, 0.35);
      for (const s of tl.scenes) if (s.chapter && t >= s.t0 + 0.3 && t < s.t0 + 4) drawBanner('chapter', s.chapter.title, s.chapter.n ? 'Chapter ' + s.chapter.n : '', t, s.t0 + 0.3);
      for (const c of (sc.captions || [])) drawCaption(c, t);
      if (!nxt) { const fo = seg(t, sc.t1 - 0.5, sc.t1); if (fo > 0.01) { x.save(); x.globalAlpha = fo; x.fillStyle = '#1b120c'; x.fillRect(0, 0, W, H); x.restore(); } }
    }

    // ====================================================================== ẢNH BÌA YOUTUBE (16:9)
    // Một khung hình tĩnh «dừng ở khoảnh khắc cảm xúc»: máy quay ép cận mặt (hoặc cảnh hai người), mặt lệch sang một bên, bên kia để chữ hook thật to có viền tối.
    // Không có chuyển cảnh, chữ phụ đề, miệng nói hay chớp mắt; màu được đẩy đậm hơn video một chút để nổi bật khi thu nhỏ trong danh sách đề xuất.
    let forced = null, view = null;
    const THUMB_FONT = '"MapImpact", "LifeImpact", "Arial Black", "Segoe UI Black", Impact, "DejaVu Sans", sans-serif';
    const THUMB_THEMES = [
      { fill: '#ffffff', accent: '#ffd23f', stroke: '#1c0f08' },
      { fill: '#ffd23f', accent: '#ffffff', stroke: '#1c0f08' },
      { fill: '#ffffff', accent: '#ff6b4a', stroke: '#1c0f08' }
    ];
    function thumbCam(spec, states) {
      const f = states.find(s => s.id === spec.focus) || states[0], o = states.find(s => s.id === spec.other && s.id !== f.id) || states.find(s => s.id !== f.id);
      let S, cx, cy, ty = 0.47;
      const headY = f.hipY - 268;
      if (spec.type === 'two' && o) { const dx = Math.abs(f.X - o.X); S = clamp(1850 / (dx + 430), 1.5, 2.5); cx = (f.X + o.X) / 2; cy = (f.hipY + o.hipY) / 2 - 262; ty = 0.38; }
      else if (spec.type === 'medium') { S = 2.0; cx = f.X; cy = headY; }
      else {
        S = spec.zoom || 3.0;
        const wantX = (f.X > 960 ? 0.70 : 0.30) * 1920;       // mặt nằm phía nó đang đứng; chữ chiếm phía còn lại
        cx = f.X - (wantX - 960) / S; cy = headY;
      }
      cy = cy - (ty * 1080 - 540) / S;      // đưa mặt lên đúng độ cao mong muốn trên màn hình
      cx = clamp(cx, 960 / S, 1920 - 960 / S); cy = clamp(cy, 540 / S, 1080 - 540 / S);
      return { S, cx, cy, vz: 0, mv: 'glide' };
    }
    function thumbLines(text, maxLines) {
      const ws = String(text).toUpperCase().split(/\s+/).filter(Boolean);
      if (!ws.length) return [];
      let best = null;
      const rec = (i, left, cur) => {
        if (i === ws.length) { const w = Math.max(...cur.map(l => l.join(' ').length)); if (!best || w < best.w) best = { w, lines: cur.map(l => l.join(' ')) }; return; }
        if (cur.length && cur[cur.length - 1].length < 99) { const c2 = cur.map((l, k) => k === cur.length - 1 ? [...l, ws[i]] : l); rec(i + 1, left, c2); }
        if (cur.length < left) rec(i + 1, left, [...cur, [ws[i]]]);
      };
      rec(0, Math.min(maxLines, ws.length), []);
      return best ? best.lines : [ws.join(' ')];
    }
    function drawThumb(spec) {
      const sc = tl && tl.scenes[clamp(Math.round(spec.scene || 0), 0, tl.scenes.length - 1)];
      if (!sc) throw Error('Không có cảnh để làm ảnh bìa.');
      const dur = sc.t1 - sc.t0, lt = clamp(spec.lt == null ? dur * 0.45 : spec.lt, 0, dur);
      forced = Object.assign({ type: 'close' }, spec);
      try {
        x.setTransform(1, 0, 0, 1, 0, 0); x.globalAlpha = 1; x.globalCompositeOperation = 'source-over';
        renderScene(sc.t0 + lt, sc, lt);
      } finally { forced = null; }
      x.setTransform(1, 0, 0, 1, 0, 0); x.globalAlpha = 1; x.globalCompositeOperation = 'source-over';
      // đẩy màu và tương phản
      if (!snapA) { snapA = mk(); snapA.width = W; snapA.height = H; }
      const g = snapA.getContext('2d'); g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1; g.globalCompositeOperation = 'source-over'; g.clearRect(0, 0, W, H); g.drawImage(canvas, 0, 0);
      x.save(); x.filter = 'saturate(1.3) contrast(1.1) brightness(1.04)'; x.drawImage(snapA, 0, 0); x.restore();
      // mặt nằm ở đâu trên màn hình → chữ đặt phía còn lại
      const fs = view && view.states.find(z => z.id === (spec.focus)) || (view && view.states[0]);
      const cam = view.cam, sx = W / 1920, sy = H / 1080;
      const face = fs ? [((fs.X - cam.cx) * cam.S + 960) * sx, ((fs.hipY - 268 - cam.cy) * cam.S + 540) * sy] : [W / 2, H / 2];
      const bottom = spec.type === 'two' && view.states.length > 1;
      const side = bottom ? 'bottom' : (face[0] < W / 2 ? 'right' : 'left');
      // viền tối + lớp phủ phía có chữ cho chữ luôn đọc được
      const vg = x.createRadialGradient(W / 2, H / 2, H * 0.5, W / 2, H / 2, H * 1.05); vg.addColorStop(0, 'rgba(20,8,2,0)'); vg.addColorStop(1, 'rgba(20,8,2,.5)');
      x.fillStyle = vg; x.fillRect(0, 0, W, H);
      let box;
      if (bottom) { const gr = x.createLinearGradient(0, H * 0.58, 0, H); gr.addColorStop(0, 'rgba(18,8,3,0)'); gr.addColorStop(0.55, 'rgba(18,8,3,.62)'); gr.addColorStop(1, 'rgba(18,8,3,.8)'); x.fillStyle = gr; x.fillRect(0, H * 0.58, W, H * 0.42); box = { x0: W * 0.05, x1: W * 0.95, y0: H * 0.66, y1: H * 0.96, maxLines: 2 }; }
      else {
        const gr = x.createLinearGradient(side === 'left' ? 0 : W, 0, side === 'left' ? W * 0.62 : W * 0.38, 0); gr.addColorStop(0, 'rgba(18,8,3,.72)'); gr.addColorStop(1, 'rgba(18,8,3,0)'); x.fillStyle = gr; x.fillRect(0, 0, W, H);
        box = side === 'left' ? { x0: W * 0.04, x1: W * 0.52, y0: H * 0.12, y1: H * 0.88, maxLines: 3 } : { x0: W * 0.48, x1: W * 0.96, y0: H * 0.12, y1: H * 0.88, maxLines: 3 };
      }
      const theme = THUMB_THEMES[((spec.theme || 0) % THUMB_THEMES.length + THUMB_THEMES.length) % THUMB_THEMES.length];
      const lines = thumbLines(spec.text || '', box.maxLines);
      let font = 0, lineH = 0;
      if (lines.length) {
        x.save(); x.font = '900 100px ' + THUMB_FONT;
        const wmax = Math.max(...lines.map(l => x.measureText(l).width)); x.restore();
        const bw = box.x1 - box.x0 - 40, bh = box.y1 - box.y0;
        font = Math.floor(Math.min(bw / wmax * 100, bh / (lines.length * 1.04) , side === 'bottom' ? H * 0.2 : H * 0.3));
        lineH = font * 1.04;
        const cx = (box.x0 + box.x1) / 2, cyT = (box.y0 + box.y1) / 2, top = cyT - lines.length * lineH / 2 + lineH / 2;
        x.save(); x.translate(cx, cyT); x.rotate(side === 'bottom' ? -0.012 : (side === 'left' ? -0.035 : 0.035)); x.translate(-cx, -cyT);
        x.font = '900 ' + font + 'px ' + THUMB_FONT; x.textAlign = 'center'; x.textBaseline = 'middle'; x.lineJoin = 'round'; x.miterLimit = 2;
        const lastLine = lines.length - 1;
        lines.forEach((ln, i) => {
          const y = top + i * lineH;
          // chữ cuối của dòng cuối đổi màu nhấn (một từ duy nhất thì cả chữ là màu nhấn)
          const parts = ln.split(' '), accentLast = i === lastLine && (parts.length > 1 || lines.length === 1);
          const tot = x.measureText(ln).width, sp = x.measureText(' ').width;
          x.textAlign = 'left'; let px = cx - tot / 2;
          parts.forEach((w, k) => {
            const ww = x.measureText(w).width, isAcc = accentLast && k === parts.length - 1;
            x.lineWidth = Math.max(10, font * 0.15); x.strokeStyle = theme.stroke; x.shadowColor = 'rgba(0,0,0,.55)'; x.shadowBlur = font * 0.12; x.shadowOffsetY = font * 0.06; x.strokeText(w, px, y);
            x.shadowColor = 'transparent'; x.fillStyle = isAcc ? theme.accent : theme.fill; x.fillText(w, px, y);
            px += ww + sp;
          });
        });
        x.restore();
      }
      return { side, face: face.map(Math.round), font: Math.round(font), lines, scene: sc.n != null ? sc.n : Math.round(spec.scene || 0) };
    }
    function thumbFonts() { const d = canvas.ownerDocument; return d && d.fonts && d.fonts.load ? Promise.all(['900 100px MapImpact', '900 100px LifeImpact'].map(f => d.fonts.load(f).catch(() => null))) : Promise.resolve(); }

    function setTimeline(t) {
      tl = t && { ...t, scenes:t.scenes.map(sc => ({ ...sc, actors:sc.actors.map(a=>({...a})) })) };
      style = STYLES[t && t.style] || STYLES.flat;
      for (const k of Object.keys(places)) delete places[k];
    }
    return { setTimeline, drawFrame, drawThumb, thumbFonts, sceneAt, helpers: G, placeSlots: name => Object.assign({}, placeOf(name).slots) };
  }

  return { create, registerPlace, plantedGait, walkPose, portraitPalette, STYLES, ROLES, FACES, POSES, roleOf, faceOf, poseOf, FLOOR, TRANS, vocabulary: () => ({ roles: Object.keys(ROLES), faces: Object.keys(FACES), poses: Object.keys(POSES), places: Object.keys(placeFactories) }) };
});
