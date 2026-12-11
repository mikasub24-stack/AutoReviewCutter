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
    return { font: byId(String(s.font || '')).id, size: +clamp(num(s.size, SIZE.def), SIZE.min, SIZE.max).toFixed(2), pos: +clamp(num(s.pos, POS.def), POS.min, POS.max).toFixed(3) };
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
      return `Dialogue: 0,${assTime(q.t0)},${assTime(q.t1)},Sub,,0,0,0,,{\\an2\\pos(${Math.round(W / 2)},${bottom})\\fad(120,120)}${rows.join('\\N')}`;
    });
    return [...head, ...lines, ''].join('\n');
  }
  return { FONTS, SIZE, POS, byId, normalize, rowChars, centreY, FRAME_H, fontOf, wrapRows, fitChars, captionsOf, ass, BASE_PX };
});
