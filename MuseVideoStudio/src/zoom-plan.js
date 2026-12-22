// Tab «Zoom khoa học»: kế hoạch dựng video phóng to liên tục xuyên các thang đo (rừng → lá → tế bào → lục lạp → phân tử).
// Toàn bộ hình do code vẽ (WebGL, xem zoom-render.js): không dùng ảnh / video / mô hình 3D do AI tạo, không tổng hợp âm thanh.
// Dùng được cả trong Node (kiểm thử, tiến trình chính) lẫn trang vẽ: UMD, không phụ thuộc gì khác.
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.zoomPlan = factory();
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  const FPS = 30;
  const ASPECTS = { '9:16': { W: 1080, H: 1920 }, '16:9': { W: 1920, H: 1080 } };
  const MIN_SECONDS = 20, MAX_SECONDS = 90, DEFAULT_SECONDS = 48;
  const HOLD_START = 1.2, HOLD_END = 2.4, FADE_IN = .7, FADE_OUT = .9;

  // Mỗi tầng: c = log10 của bề ngang khung nhìn (mét) lúc tầng này rõ nhất, feat = số «đơn vị đặc trưng» (tán cây, tế bào…) trải ngang khung lúc đó.
  // Chú thích có tiếng Việt (vi) và tiếng Anh (en); người dùng sửa được từng dòng trong tab.
  const PHOTOSYNTHESIS = {
    id: 'photosynthesis',
    title: { vi: 'Quang hợp: từ khu rừng đến phân tử', en: 'Photosynthesis: from forest to molecule' },
    from: 2.6, to: -9.4,   // 400 m → 0,4 nm
    levels: [
      { id: 'forest', c: 2.4, feat: 12, vi: 'Từ trên cao: cả một khu rừng thông trải dài hàng trăm mét.', en: 'From above: a pine forest stretching hundreds of metres.' },
      { id: 'floor', c: .3, feat: 5, vi: 'Sát mặt đất, ánh nắng len qua tán cây xuống những tán dương xỉ.', en: 'At ground level, sunlight filters down to the ferns.' },
      { id: 'leaf', c: -1.5, feat: 3, vi: 'Một chiếc lá: gân lá dẫn nước và chất dinh dưỡng đi khắp phiến lá.', en: 'A single leaf: veins carry water and nutrients across the blade.' },
      { id: 'epidermis', c: -3.5, feat: 7, vi: 'Lớp biểu bì phủ kín lá, xen giữa là các khí khổng đóng mở để lấy CO₂.', en: 'The epidermis covers the leaf, with stomata opening to take in CO₂.' },
      { id: 'mesophyll', c: -4.7, feat: 5, vi: 'Bên trong, mỗi tế bào chứa hàng chục lục lạp nhỏ xíu.', en: 'Inside, each cell holds dozens of tiny chloroplasts.' },
      { id: 'chloroplast', c: -5.9, feat: 4.5, vi: 'Lục lạp: nhà máy quang hợp, các chồng màng xếp như chồng đồng xu.', en: 'The chloroplast: a photosynthesis factory with membranes stacked like coins.' },
      { id: 'thylakoid', c: -7.3, feat: 7, vi: 'Trên màng thylakoid, các phức hợp protein bắt lấy từng hạt ánh sáng.', en: 'On the thylakoid membrane, protein complexes catch each photon of light.' },
      { id: 'molecule', c: -9.0, feat: 7, vi: 'Phân tử diệp lục: nguyên tử magiê ở tâm hấp thụ năng lượng ánh sáng.', en: 'Chlorophyll: the magnesium atom at its centre absorbs light energy.' }
    ]
  };
  const TOPICS = { photosynthesis: PHOTOSYNTHESIS };

  const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));
  const smooth = (a, b, x) => { const t = clamp((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };
  const lerp = (a, b, t) => a + (b - a) * t;

  function options(input = {}) {
    const topic = TOPICS[input.topic] ? input.topic : 'photosynthesis';
    const lang = input.lang === 'en' ? 'en' : 'vi';
    const aspect = ASPECTS[input.aspect] ? input.aspect : '9:16';
    const seconds = clamp(Math.round(Number(input.seconds) || DEFAULT_SECONDS), MIN_SECONDS, MAX_SECONDS);
    const captions = input.captions !== false;
    const title = typeof input.title === 'string' && input.title.trim() ? input.title.trim().slice(0, 90) : '';
    const lines = Array.isArray(input.lines) ? input.lines.map(s => String(s == null ? '' : s).trim().slice(0, 140)) : [];
    const musicVolume = clamp(Number(input.musicVolume ?? .35), 0, 1);
    const music = typeof input.music === 'string' ? input.music : '';
    const workers = clamp(Math.round(Number(input.workers) || 0), 0, 8);
    return { topic, lang, aspect, seconds, captions, title, lines, music, musicVolume, workers };
  }

  // Dòng thời gian: tầng đã gắn chú thích (dòng người dùng sửa thay dòng mặc định), thời lượng, kích thước.
  function compile(input = {}) {
    const o = options(input), topic = TOPICS[o.topic], size = ASPECTS[o.aspect];
    const levels = topic.levels.map((l, i) => ({ id: l.id, c: l.c, feat: l.feat, caption: (o.lines[i] || l[o.lang] || '').trim() }));
    return {
      W: size.W, H: size.H, fps: FPS, total: o.seconds, aspect: o.aspect, lang: o.lang, topic: o.topic, captions: o.captions,
      title: o.title || topic.title[o.lang], from: topic.from, to: topic.to, levels,
      holdStart: HOLD_START, holdEnd: HOLD_END, fadeIn: FADE_IN, fadeOut: FADE_OUT
    };
  }

  // log10(bề ngang khung nhìn, mét) tại giây t: nghỉ một nhịp ở đầu, trôi gần đều (hơi chậm ở hai đầu), nghỉ ở cuối.
  function logWAt(tl, t) {
    const span = Math.max(.001, tl.total - tl.holdStart - tl.holdEnd);
    const u = clamp((t - tl.holdStart) / span, 0, 1);
    const e = lerp(u, u * u * (3 - 2 * u), .4);
    return lerp(tl.from, tl.to, e);
  }

  // Hai tầng đang hiện cùng trọng số (tổng = 1): chuyển mượt giữa hai tâm liên tiếp theo log.
  function blend(levels, logW) {
    const n = levels.length;
    if (logW >= levels[0].c) return { k0: 0, w0: 1, k1: 0, w1: 0 };
    if (logW <= levels[n - 1].c) return { k0: n - 1, w0: 1, k1: n - 1, w1: 0 };
    for (let k = 0; k < n - 1; k++) {
      const a = levels[k].c, b = levels[k + 1].c;
      if (logW <= a && logW > b) { const w1 = smooth(.15, .85, (a - logW) / (a - b)); return { k0: k, w0: 1 - w1, k1: k + 1, w1 }; }
    }
    return { k0: n - 1, w0: 1, k1: n - 1, w1: 0 };
  }

  // Số đơn vị đặc trưng trải ngang khung của tầng k lúc bề ngang = 10^logW mét.
  const featuresAcross = (level, logW) => Math.pow(10, logW - level.c) * level.feat;

  // Thanh tỉ lệ: độ dài «tròn» 10^k mét chiếm tối đa ~40% bề ngang khung; k nguyên nên thanh co dần rồi nhảy sang bậc kế như thanh tỉ lệ bản đồ.
  function scaleBar(logW) {
    const k = Math.floor(logW + Math.log10(.42));
    return { k, frac: Math.pow(10, k - logW) };   // frac = độ dài thanh / bề ngang khung
  }
  const NAMES = {
    vi: { m: 'mét', cm: 'xentimét', mm: 'milimét', um: 'micrômét', nm: 'nanômét' },
    en: { m: 'meters', cm: 'centimeters', mm: 'millimeters', um: 'micrometers', nm: 'nanometers' }
  };
  const SINGULAR = { m: 'meter', cm: 'centimeter', mm: 'millimeter', um: 'micrometer', nm: 'nanometer' };
  // 10^k mét → { value, unit, text }: 100 m, 10 cm, 1 mm, 10 µm, 1 nm, 0,1 nm.
  function formatLength(k, lang = 'vi') {
    let unit, e;
    if (k >= 0) { unit = 'm'; e = k; }
    else if (k >= -2) { unit = 'cm'; e = k + 2; }
    else if (k === -3) { unit = 'mm'; e = 0; }
    else if (k >= -6) { unit = 'um'; e = k + 6; }
    else if (k >= -9) { unit = 'nm'; e = k + 9; }
    else { unit = 'nm'; e = k + 9; }   // dưới 1 nm: 0,1 nm
    const value = Math.pow(10, e);
    const num = e >= 0 ? String(Math.round(value)) : (lang === 'vi' ? '0,' : '0.') + '0'.repeat(-e - 1) + '1';
    const name = lang === 'en' ? (value === 1 ? SINGULAR[unit] : NAMES.en[unit]) : NAMES.vi[unit];
    return { value, unit, text: `${num} ${name}` };
  }

  // Trạng thái đầy đủ tại giây t, đủ để vẽ một khung hình (kể cả lớp chữ).
  function stateAt(tl, t) {
    const logW = logWAt(tl, t), b = blend(tl.levels, logW);
    const bar = scaleBar(logW), label = formatLength(bar.k, tl.lang);
    const main = b.w0 >= b.w1 ? b.k0 : b.k1, wMain = Math.max(b.w0, b.w1);
    const fadeIn = tl.fadeIn > 0 ? smooth(0, tl.fadeIn, t) : 1, fadeOut = tl.fadeOut > 0 ? smooth(0, tl.fadeOut, tl.total - t) : 1;
    return {
      t, logW, k0: b.k0, w0: b.w0, k1: b.k1, w1: b.w1,
      s0: featuresAcross(tl.levels[b.k0], logW), s1: featuresAcross(tl.levels[b.k1], logW),
      rot: .05 * (tl.from - logW), driftX: .018 * Math.sin(t * .31), driftY: .012 * Math.cos(t * .23),
      bar: { k: bar.k, frac: bar.frac, label: label.text },
      caption: { index: main, text: tl.levels[main].caption, alpha: tl.captions ? smooth(.55, .9, wMain) : 0 },
      fade: Math.min(fadeIn, fadeOut)
    };
  }

  return { FPS, ASPECTS, MIN_SECONDS, MAX_SECONDS, DEFAULT_SECONDS, TOPICS, options, compile, logWAt, blend, featuresAcross, scaleBar, formatLength, stateAt };
});
