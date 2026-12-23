// Phụ đề trong video 3D (truyện chiến tranh): font, cỡ chữ, vị trí. Bảng dùng chung cho giao diện, bộ dựng và Blender.
// Font: tệp TTF trong assets/fonts (OFL, xem assets/fonts/CREDITS.md). «Mặc định» = chữ có sẵn của Blender như các bản trước.
// Vị trí = chỗ đặt DÒNG CUỐI của phụ đề, tính theo phần trăm chiều cao khung từ trên xuống (90 = sát đáy). Cỡ chữ: 1 = như cũ.
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.lifeSubtitle = factory();
})(typeof window !== 'undefined' ? window : globalThis, function () {
  'use strict';
  // [id, tên hiển thị, tệp, có đủ dấu tiếng Việt, tên font trong tệp (name ID 1; ASS tìm font theo tên này), 1 = chữ mảnh nên in đậm thêm, độ rộng trung bình một ký tự (tỉ lệ so với cỡ chữ)]
  const FONTS = [
    ['', 'Mặc định · Montserrat Bold', '', true, '', 0, 0.508],
    ['oswald', 'Oswald Bold · chữ hẹp, kiểu phóng sự', 'oswald.ttf', true, 'Oswald Bold', 0, 0.395],
    ['robotocondensed', 'Roboto Condensed Bold', 'robotocondensed.ttf', true, 'Roboto Condensed', 0, 0.386],
    ['anton', 'Anton · chữ đậm', 'anton.ttf', true, 'Anton', 0, 0.386],
    ['bebas', 'Bebas Neue · chữ hoa', 'bebas.ttf', false, 'Bebas Neue', 0, 0.319],
    ['barlow', 'Barlow', 'barlow.ttf', true, 'Barlow', 1, 0.407],
    ['lato', 'Lato', 'lato.ttf', true, 'Lato', 1, 0.424],
    ['opensans', 'Open Sans', 'opensans.ttf', true, 'Open Sans', 1, 0.448],
    ['montserrat', 'Montserrat Bold', 'montserrat.ttf', true, 'Montserrat Bold', 0, 0.508],
    ['montserratxb', 'Montserrat ExtraBold', 'montserratxb.ttf', true, 'Montserrat ExtraBold', 0, 0.518],
    ['bevietnam', 'Be Vietnam Pro', 'bevietnam.ttf', true, 'Be Vietnam Pro', 1, 0.464],
    ['lexend', 'Lexend', 'lexend.ttf', true, 'Lexend', 1, 0.47],
    ['nunito', 'Nunito', 'nunito.ttf', true, 'Nunito', 1, 0.432],
    ['lora', 'Lora · chữ có chân', 'lora.ttf', true, 'Lora', 1, 0.449],
    ['playfair', 'Playfair Display Bold · chữ có chân, sang', 'playfair.ttf', true, 'Playfair Display', 0, 0.444],
    ['cinzel', 'Cinzel Bold · kiểu cổ điển', 'cinzel.ttf', false, 'Cinzel', 0, 0.538],
    ['specialelite', 'Special Elite · máy đánh chữ', 'specialelite.ttf', false, 'Special Elite', 0, 0.506],
    ['courierprime', 'Courier Prime Bold · máy đánh chữ', 'courierprime.ttf', false, 'Courier Prime', 0, 0.6],
    ['bangers', 'Bangers · truyện tranh', 'bangers.ttf', true, 'Bangers', 0, 0.348]
  ].map(([id, label, file, vi, family, bold, cw]) => Object.freeze({ id, label, file, vi, family, bold: !!bold, cw }));
  const SIZE = Object.freeze({ min: .6, max: 1.8, def: 1 });
  const POS = Object.freeze({ min: .5, max: .95, def: .898 });      // .898 = vị trí cũ (dòng cuối ở ~90% chiều cao)
  const num = (v, d) => { const n = typeof v === 'string' ? Number(v.replace(',', '.')) : Number(v); return Number.isFinite(n) ? n : d; };
  const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
  const byId = id => FONTS.find(f => f.id === id) || FONTS[0];
  function normalize(input) {
    const s = input && typeof input === 'object' ? input : {};
    // edit: «✨ Tự dựng» (life-autoedit.cjs) bật sẵn: phóng / chớp chuyển cảnh / cân sáng khi xuất và phụ đề tô vàng chữ đang đọc
    return { font: byId(String(s.font || '')).id, size: +clamp(num(s.size, SIZE.def), SIZE.min, SIZE.max).toFixed(2), pos: +clamp(num(s.pos, POS.def), POS.min, POS.max).toFixed(3), cards: s.cards !== false, edit: s.edit !== false };
  }
  // Số dòng chữ tối đa mỗi hàng khi chữ to lên (chữ to thì ít ký tự hơn trên một hàng)
  const rowChars = size => Math.max(18, Math.round(52 / clamp(num(size, 1), SIZE.min, SIZE.max)));
  // Chỗ đặt TÂM khối chữ trong không gian máy quay (đơn vị Blender, máy quay chuẩn 39 mm, cách 1,8 m: khung cao 0,9346). rows = số dòng.
  // Dòng cuối giữ nguyên chỗ, khối chữ mọc lên phía trên.
  const FRAME_H = .9346;
  function centreY(sub, rows) {
    const s = normalize(sub), k = s.size;
    return (.5 - s.pos) * FRAME_H + (Math.max(1, Math.min(3, rows)) - 1) * .025 * k;
  }
  // Chữ in lên video sau cùng (ASS, ffmpeg): luôn nằm trên mọi vật 3D, nét chữ vẽ ở 1080p. «Mặc định» dùng Montserrat Bold.
  const DEFAULT_ID = 'montserrat';
  const fontOf = sub => { const f = byId(normalize(sub).font); return f.file ? f : byId(DEFAULT_ID); };
  const BASE_PX = 64;                    // cỡ chữ ở 100 % trên khung 1080 (khoảng 6 % chiều cao, như chữ 3D cũ)
  const wrapRows = (text, width) => {
    const rows = [''];
    for (const w of String(text || '').split(/\s+/).filter(Boolean)) {
      if (rows[rows.length - 1] && rows[rows.length - 1].length + w.length > width) rows.push('');
      rows[rows.length - 1] += (rows[rows.length - 1] ? ' ' : '') + w;
    }
    return rows;
  };
  // Số ký tự một hàng vừa khung: bề ngang tối đa 84 % khung chia cho độ rộng một ký tự của font (font rộng như Courier thì ít chữ hơn)
  const fitChars = (font, px, W) => Math.max(12, Math.floor(W * .84 / (px * (font.cw || .55) * 1.04)));
  const assTime = t => { const c = Math.max(0, Math.round(t * 100)); return `${Math.floor(c / 360000)}:${String(Math.floor(c / 6000) % 60).padStart(2, '0')}:${String(Math.floor(c / 100) % 60).padStart(2, '0')}.${String(c % 100).padStart(2, '0')}`; };
  // Danh sách phụ đề [{t0, t1, text}] của cả truyện (thời gian tuyệt đối)
  const captionsOf = timeline => (timeline && Array.isArray(timeline.scenes) ? timeline.scenes : []).flatMap(sc => (Array.isArray(sc.captions) ? sc.captions : []))
    .filter(q => q && Number.isFinite(q.t0) && Number.isFinite(q.t1) && q.t1 > q.t0 && String(q.text || '').trim()).sort((a, b) => a.t0 - b.t0);
  // Thẻ chữ kiểu phim tài liệu (bật sẵn, sub.cards === false thì tắt): nơi chốn + thời kỳ + giờ ở góc trái khi đổi nơi;
  // tên hai phe kèm ô màu phe khi trận đánh đầu tiên bắt đầu, để người xem biết ai đánh ai. Ngôn ngữ theo truyện (timeline.lang, hoặc đoán từ phụ đề).
  const CARD_TXT = {
    en: { place: { battlefield: 'The battlefield', trench: 'The trench line', ruins: 'A ruined town', fortress: 'The fortress', warcamp: 'The army camp', jungle: 'The jungle trail', warroom: 'Command post', sea: 'At sea', sky: 'In the air', airfield: 'The airfield', hamlet: 'The village', river: 'The river crossing', beach: 'The beach', mountain: 'The mountain pass' },
      era: { ww1: 'World War I', ww2: 'World War II', vietnam: 'The Vietnam War', korea: 'The Korean War' }, tod: { morning: 'Dawn', day: 'Day', evening: 'Dusk', night: 'Night' }, vs: 'vs',
      nat: {} },
    vi: { place: { battlefield: 'Chiến trường', trench: 'Chiến hào', ruins: 'Thị trấn đổ nát', fortress: 'Pháo đài', warcamp: 'Doanh trại', jungle: 'Đường rừng', warroom: 'Sở chỉ huy', sea: 'Trên biển', sky: 'Trên không', airfield: 'Sân bay', hamlet: 'Ngôi làng', river: 'Bến sông', beach: 'Bãi biển', mountain: 'Đèo núi' },
      era: { ww1: 'Thế chiến thứ nhất', ww2: 'Thế chiến thứ hai', vietnam: 'Chiến tranh Việt Nam', korea: 'Chiến tranh Triều Tiên' }, tod: { morning: 'Rạng sáng', day: 'Ban ngày', evening: 'Chạng vạng', night: 'Ban đêm' }, vs: 'đối đầu',
      nat: { us: 'Mỹ', gb: 'Anh', fr: 'Pháp', su: 'Liên Xô', de: 'Đức', pl: 'Ba Lan', jp: 'Nhật Bản', it: 'Ý', au: 'Úc', ca: 'Canada', nl: 'Hà Lan', gr: 'Hy Lạp', fi: 'Phần Lan', cn: 'Trung Hoa Dân Quốc', vn: 'Quân đội Bắc Việt', sv: 'Việt Nam Cộng hòa', kr: 'Hàn Quốc', nz: 'New Zealand' } }
  };
  const BATTLE = /^(battlefield|trench|ruins|fortress|jungle|river|beach|sea|sky|hamlet|mountain)$/;
  const langOf = timeline => { const l = String(timeline && timeline.lang || '').toLowerCase(); if (CARD_TXT[l]) return l; const txt = captionsOf(timeline).slice(0, 8).map(q => q.text).join(' '); return /[ăâđêôơưạảấầẩẫậắằẳẵặẹẻẽếềểễệỉịọỏốồổỗộớờởỡợụủứừửữựỳỵỷỹ]/i.test(txt) ? 'vi' : 'en'; };
  const sideName = (sd, L) => { const n = (CARD_TXT[L].nat[sd.id]) || String(sd.name || sd.id || '').replace(/^the\s+/i, ''); return n.charAt(0).toUpperCase() + n.slice(1); };
  // [{ t0, t1, kind: 'place' | 'sides', lines: [...], cols?: [...] }]
  function cardsOf(timeline, subInput) {
    const sub = normalize(subInput); if (!sub.cards || !timeline || !Array.isArray(timeline.scenes) || !timeline.era) return [];
    const L = langOf(timeline), T = CARD_TXT[L], out = []; let sidesShown = false;
    timeline.scenes.forEach((sc, i) => {
      const prev = i ? timeline.scenes[i - 1] : null, t0 = Number(sc.t0) || 0, dur = (Number(sc.t1) || 0) - t0; if (dur < 1.5) return;
      if (!prev || prev.place !== sc.place || prev.tod !== sc.tod) {
        const l1 = T.place[sc.place] || '', l2 = [T.era[timeline.era] || '', T.tod[sc.tod] || ''].filter(Boolean).join(' · ');
        if (l1 || l2) out.push({ t0: t0 + .35, t1: t0 + Math.min(3.4, dur - .2), kind: 'place', lines: [l1, l2].filter(Boolean) });
      }
      const sides = Array.isArray(timeline.sides) ? timeline.sides : [];
      if (!sidesShown && sides.length === 2 && BATTLE.test(String(sc.place || ''))) {
        const s0 = t0 + 1.0; if (dur < 3) return; sidesShown = true;   /* ở giữa phía trên, thẻ nơi chốn ở góc trái: hai thẻ không đè nhau */
        out.push({ t0: s0, t1: Math.min(s0 + 3.8, t0 + dur - .1), kind: 'sides', lines: [sideName(sides[0], L), T.vs, sideName(sides[1], L)], cols: [sides[0].banner, sides[1].banner] });
      }
    });
    return out;
  }
  // Phụ đề tô vàng chữ đang đọc (như «✨ Tự dựng» của AutoStudio): mốc từng chữ chia theo độ dài chữ trong khoảng đọc của dòng
  // (dòng kéo dài thêm sau lời cuối câu nên phần đuôi không tính). Chữ chưa đọc màu trắng, đọc tới thì sang vàng; giữ nguyên ngắt dòng.
  const KARA = '&H0052D7FF&';   // #ffd752
  // env = đường lớn-nhỏ của giọng đọc thật của cảnh ({ t0, fps, v }, life-plan compile): có thì chữ chỉ chạy khi giọng đang phát ra
  // (khoảng ngừng giữa câu chữ đứng yên), mốc chữ chia theo độ dài chữ trên thời gian CÓ TIẾNG; không có thì chia đều như cũ.
  function voicedSpans(env, a, b) {
    if (!env || !Array.isArray(env.v) || !(env.fps > 0)) return null;
    const k0 = Math.max(0, Math.floor((a - env.t0) * env.fps)), k1 = Math.min(env.v.length, Math.ceil((b - env.t0) * env.fps));
    if (k1 - k0 < 3) return null;
    let peak = 0; for (let k = k0; k < k1; k++) peak = Math.max(peak, Number(env.v[k]) || 0);
    if (peak < .02) return null;
    const thr = Math.max(.02, peak * .18), out = [];
    for (let k = k0; k < k1; k++) if ((Number(env.v[k]) || 0) >= thr) { const t = env.t0 + k / env.fps; const last = out[out.length - 1]; if (last && t - last[1] <= 1.5 / env.fps) last[1] = t + 1 / env.fps; else out.push([t, t + 1 / env.fps]); }
    const total = out.reduce((s, [x, y]) => s + y - x, 0);
    return total >= .25 ? { out, total } : null;
  }
  function karaTimes(words, q, env) {
    const span = Math.max(.1, q.t1 - q.t0), speak = Math.max(.1, span - Math.min(.45, span * .15));
    const wts = words.map(w => 2 + w.length), tot = wts.reduce((a, b) => a + b, 0) || 1;
    const vs = voicedSpans(env, q.t0, q.t1);
    if (vs) {                                                    // câu có dấu phẩy / chấm và giọng có đúng ngần ấy đoạn ngừng: mỗi cụm chữ nằm trọn trong một đoạn nói
      const groups = []; let cur = [];
      words.forEach((w, i) => { cur.push(i); if (/[.,;:!?…]$/.test(w) || i === words.length - 1) { groups.push(cur); cur = []; } });
      const phr = []; for (const sp of vs.out) { const l = phr[phr.length - 1]; if (l && sp[0] - l[1] < .25) l[1] = sp[1]; else phr.push([sp[0], sp[1]]); }
      if (groups.length > 1 && groups.length === phr.length) {
        const res = [];
        groups.forEach((g, gi) => { const [x, y] = phr[gi], gw = g.reduce((s2, i) => s2 + wts[i], 0) || 1; let acc = 0; for (const i of g) { const a = x + (y - x) * acc / gw; acc += wts[i]; res[i] = [Math.max(0, a - q.t0), x + (y - x) * acc / gw - q.t0]; } });
        return res;
      }
    }
    if (vs) {                                                    // vị trí trên thời gian có tiếng → giây tính từ đầu dòng
      const at = f => { let need = f * vs.total; for (const [x, y] of vs.out) { if (need <= y - x) return x + need - q.t0; need -= y - x; } return vs.out[vs.out.length - 1][1] - q.t0; };
      let acc = 0; return wts.map(w => { const a = at(acc / tot); acc += w; return [Math.max(0, a), Math.max(a + .01, at(acc / tot))]; });
    }
    let acc = 0; return wts.map(w => { const a = speak * acc / tot; acc += w; return [a, speak * acc / tot]; });
  }
  const envAt = (timeline, t) => { for (const sc of (timeline && timeline.scenes) || []) if (sc && sc.env && t >= sc.t0 - .01 && t < sc.t1) return sc.env; return null; };
  function karaText(rows, q, env) {
    const words = rows.flatMap(r => r.split(' ').filter(Boolean)), times = karaTimes(words, q, env);
    // \\k: chữ đổi màu ngay lúc bắt đầu đoạn của nó; đoạn của mỗi chữ kéo tới lúc chữ sau bắt đầu (khoảng giọng ngừng nằm ở chữ trước)
    const starts = times.map(t => t[0]), first = starts.length ? starts[0] : 0; let k = 0;
    const lead = first > .005 ? `{\\k${Math.round(first * 100)}}` : '';
    const body = rows.map(r => r.split(' ').filter(Boolean).map(w => { const i = k++, end = i + 1 < times.length ? starts[i + 1] : times[i][1]; return `{\\k${Math.max(1, Math.round((end - starts[i]) * 100))}}${w}`; }).join(' ')).join('\\N');
    return `{\\1c${KARA}\\2c&H00FFFFFF&}` + lead + body;
  }
  const assCol = hex => { const h = String(hex || '').replace(/[^0-9a-f]/gi, '').padStart(6, '0').slice(-6); return `&H${h.slice(4, 6)}${h.slice(2, 4)}${h.slice(0, 2)}&`; };
  // Nội dung tệp ASS cho khung W x H (mặc định 1920 x 1080). Dòng cuối của phụ đề nằm ở sub.pos chiều cao; nhiều dòng thì mọc lên trên.
  function ass(timeline, subInput, W = 1920, H = 1080) {
    const sub = normalize(subInput), font = fontOf(sub), px = Math.round(BASE_PX * sub.size * H / 1080), outline = Math.max(2, Math.round(px * .075)), shadow = Math.max(1, Math.round(px * .03));
    const bottom = Math.round(sub.pos * H + px * .55);     // mép dưới khối chữ (dòng cuối nằm quanh sub.pos)
    const head = ['[Script Info]', 'ScriptType: v4.00+', `PlayResX: ${W}`, `PlayResY: ${H}`, 'WrapStyle: 2', 'ScaledBorderAndShadow: yes', '',
      '[V4+ Styles]', 'Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding',
      `Style: Sub,${font.family},${px},&H00FFFFFF,&H00FFFFFF,&H00000000,&H78000000,${font.bold ? -1 : 0},0,0,0,100,100,0,0,1,${outline},${shadow},2,40,40,${Math.max(0, H - bottom)},1`, '',
      '[Events]', 'Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text'];
    const clean = t => String(t).replace(/[{}\\]/g, '').replace(/\s+/g, ' ').trim();
    const lines = captionsOf(timeline).map(q => {
      const rows = wrapRows(clean(q.text), fitChars(font, px, W));
      const text = sub.edit ? karaText(rows, q, envAt(timeline, q.t0)) : rows.join('\\N');
      return `Dialogue: 0,${assTime(q.t0)},${assTime(q.t1)},Sub,,0,0,0,,{\\an2\\pos(${Math.round(W / 2)},${bottom})\\fad(120,120)}${text}`;
    });
    const cpx = Math.round(px * .9), cpx2 = Math.round(px * .62), spx = Math.round(px * 1.12), m = Math.round(W * .045);
    const cards = cardsOf(timeline, sub).map(c => {
      if (c.kind === 'place') return `Dialogue: 1,${assTime(c.t0)},${assTime(c.t1)},Sub,,0,0,0,,{\\an7\\pos(${m},${Math.round(H * .07)})\\fad(300,400)\\fs${cpx}\\bord${Math.max(2, outline - 1)}}${clean(c.lines[0] || '')}${c.lines[1] ? `\\N{\\fs${cpx2}\\b0\\c&HD8E6EE&}${clean(c.lines[1])}` : ''}`;
      const box = col => `{\\c${assCol(col)}\\3c&HFFFFFF&\\bord${Math.max(2, Math.round(outline * .6))}}■{\\3c&H000000&\\bord${outline}\\c&HFFFFFF&}`;   /* ô màu phe viền trắng: màu tối (Đức) vẫn thấy rõ */
      return `Dialogue: 1,${assTime(c.t0)},${assTime(c.t1)},Sub,,0,0,0,,{\\an8\\pos(${Math.round(W / 2)},${Math.round(H * .08)})\\fad(300,400)\\fs${spx}}${box(c.cols[0])} ${clean(c.lines[0])}  {\\fs${cpx2}\\b0}${clean(c.lines[1])}{\\fs${spx}\\b1}  ${clean(c.lines[2])} ${box(c.cols[1])}`;
    });
    return [...head, ...lines, ...cards, ''].join('\n');
  }
  return { FONTS, SIZE, POS, byId, normalize, karaText, karaTimes, voicedSpans, rowChars, centreY, FRAME_H, fontOf, wrapRows, fitChars, captionsOf, cardsOf, ass, BASE_PX };
});
