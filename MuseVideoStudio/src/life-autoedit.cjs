'use strict';
// ✨ Tự dựng cho phim Muse (truyện chiến tranh Live3D), mang từ nút «✨ Tự dựng» của AutoStudio 2.6.30
// (AutoStudioMac/edit_autoedit.py + edit_render.py, xem AutoStudioMac/HANDOFF_TU_DUNG.md trên nhánh autostudio-v2630-tu-dung).
// Chạy ở khâu xuất MP4, một lượt ffmpeg cho cả phim, không đụng tới khung hình Live3D đã vẽ (dựng lại chỉ cần xuất lại):
//  - phóng chậm vào / ra xen kẽ từng cảnh, giật zoom đầu cảnh và đúng lúc đọc câu có số hoặc dấu chấm than, phóng về phía chủ thể,
//    lia ngang ở cảnh máy quay gần như đứng yên (máy quay phim của Live3D đã chạy thì không lia chồng lên);
//  - chớp trắng khi đổi nơi chốn, chớp đen khi đổi giờ trong ngày (tối đa một chỗ mỗi ba cảnh, không có tiếng chuyển cảnh);
//  - cân sáng từng cảnh về cùng mức theo giờ trong ngày (cảnh đêm vẫn tối, không biến đêm thành ngày);
//  - phụ đề tô vàng chữ đang đọc (life-subtitle.js, sub.kara).
// Nhạc nhỏ khi có giọng: Muse đã có (maphist-service audioPlan, sidechaincompress). Màu đồng bộ: WAR_LOOK dùng chung cả phim.
// Không làm: đổi tốc độ cảnh (0,7× / 1,35×) vì tiếng súng, tiếng pháo Live3D đặt đúng giây trên hình và lời kể khớp từng cảnh;
// đổi cảnh lặp / rung vì mỗi cảnh Live3D là một cảnh riêng của câu chuyện.
// Chuyện có thật: hiệu ứng chỉ là chuyển động khung hình và ánh sáng, không thêm chữ, hình, người hay sự kiện nào ngoài kịch bản.
const { execFile } = require('node:child_process');

const PUNCH_LEN = .32;                        // giây: cú giật zoom thu về 100 % (như AutoStudio)
const TRANS_LEN = { flash: .2, black: .14 };   // giây: chớp trắng / chớp đen đầu cảnh
const EMPH = /\d|!/;                           // câu nhấn mạnh: có số hoặc dấu chấm than
const LIGHT = { night: .24, evening: .34, morning: .42, day: .46 };   // độ sáng trung bình nhắm tới theo giờ trong ngày (0..1)
const STILL = 1.2;                             // chuyển động trung bình (mức xám 0..255) dưới mức này: máy quay gần như đứng yên

const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
const n4 = v => String(+Number(v).toFixed(4));
const n3 = v => String(+Number(v).toFixed(3));

function normalize(input) {
  const s = input && typeof input === 'object' ? input : {};
  return { motion: s.motion !== false, trans: s.trans !== false, light: s.light !== false, kara: s.kara !== false };
}

// Xem một đoạn cảnh đã vẽ (mp4): độ sáng trung bình, mức chuyển động, điểm chủ thể (tâm vùng chuyển động + chi tiết).
// Giải mã MỘT lần, 3 khung/giây, 64 x 36 xám. Lỗi thì null (cảnh đó dựng với giá trị mặc định).
const PW = 64, PH = 36;
function inspect(ffmpeg, file, { signal, timeout = 60000 } = {}) {
  return new Promise(resolve => {
    execFile(ffmpeg, ['-v', 'error', '-nostdin', '-i', file, '-an', '-sn', '-vf', `fps=3,scale=${PW}:${PH},format=gray`, '-f', 'rawvideo', '-'],
      { encoding: 'buffer', maxBuffer: 64 * 1024 * 1024, timeout, signal, windowsHide: true }, (err, out) => {
        if (err || !out || out.length < PW * PH) return resolve(null);
        resolve(measure(out));
      });
  });
}
function measure(raw) {
  const N = PW * PH, n = Math.floor(raw.length / N);
  if (!n) return null;
  let sum = 0, mot = 0;
  const heat = new Float64Array(N);
  for (let k = 0; k < n; k++) {
    const o = k * N;
    for (let p = 0; p < N; p++) {
      const v = raw[o + p]; sum += v;
      const x = p % PW;
      if (x > 0 && x < PW - 1) heat[p] += Math.abs(raw[o + p + 1] - raw[o + p - 1]) * .35;   // chi tiết (cạnh ngang)
      if (k) { const d = Math.abs(v - raw[o - N + p]); mot += d; heat[p] += d * 2; }        // chuyển động
    }
  }
  let w = 0, sx = 0, sy = 0;
  for (let p = 0; p < N; p++) { const h = heat[p]; if (h <= 0) continue; const y = Math.floor(p / PW), x = p % PW; const g = h * h; w += g; sx += g * (x + .5) / PW; sy += g * (y + .5) / PH; }
  return { luma: sum / (n * N * 255), motion: n > 1 ? mot / ((n - 1) * N) : 0, fx: w ? sx / w : .5, fy: w ? sy / w : .5 };
}

// Nhịp dựng: mỗi cảnh Live3D (~20 giây) được chia thành nhiều cú máy ngắn ngay chỗ bắt đầu từng câu kể (như «✨ Tự dựng» của AutoStudio
// cắt ở đầu câu). Cú máy kề nhau đổi khung rộng / khung chặt (phóng 12 % về phía chủ thể)
// nên mỗi câu kể là một «cú cắt» trên cùng hình Live3D, không vẽ thêm gì. Câu dài / đoạn chỉ có tiếng trận chia đều ~2,9 giây.
const MIN_SHOT = 1.6, PACE = 2.9, TIGHT = .12, AIM_ZOOM = .2;   // nhịp ~2,9 giây một cú máy như «Vừa» của AutoStudio
// Lúc giọng thật bắt đầu nói lại gần giây t (sau ≥0,15 giây im), tìm trong ±0,5 giây trên đường lớn-nhỏ của giọng (scene.env).
// Mốc câu của Muse chia theo số chữ nên lệch vài phần mười giây; cắt đúng lúc người kể cất tiếng thì nhịp khớp lời hơn.
function onsetNear(env, t, win = .5) {
  if (!env || !Array.isArray(env.v) || !(env.fps > 0)) return t;
  const f = env.fps, k0 = Math.max(1, Math.floor((t - win - env.t0) * f)), k1 = Math.min(env.v.length - 1, Math.ceil((t + win - env.t0) * f));
  if (k1 <= k0) return t;
  let peak = 0; for (let k = Math.max(0, k0 - 2 * f); k < Math.min(env.v.length, k1 + 2 * f); k++) peak = Math.max(peak, Number(env.v[k]) || 0);
  if (peak < .02) return t;
  const thr = peak * .18, quiet = Math.max(1, Math.round(.15 * f));
  let best = t, bd = 1e9;
  for (let k = k0; k <= k1; k++) {
    if ((Number(env.v[k]) || 0) < thr) continue;
    let q = 0; for (let j = k - 1; j >= 0 && j >= k - quiet && (Number(env.v[j]) || 0) < thr; j--) q++;
    if (q < quiet) continue;
    const at = env.t0 + k / f, d = Math.abs(at - t); if (d < bd) { bd = d; best = at; }
  }
  return +best.toFixed(3);
}
function cutsOf(sc, t0, t1) {
  const cuts = [t0];
  const caps = (Array.isArray(sc.captions) ? sc.captions : []).map(c => onsetNear(sc.env, Number(c && c.t0))).filter(Number.isFinite).sort((a, b) => a - b);
  for (const c of caps) if (c - cuts[cuts.length - 1] >= MIN_SHOT && t1 - c >= 1.2) cuts.push(c);
  const all = [...cuts, t1], out = [];
  for (let k = 0; k < all.length - 1; k++) {                       // khoảng dài không lời (tiếng trận): chia đều
    const a = all[k], b = all[k + 1], n = b - a > PACE * 1.5 ? Math.round((b - a) / PACE) : 1;   // câu dài / đoạn tiếng trận dài: chia đều
    out.push(a);
    for (let m = 1; m < n; m++) out.push(+(a + (b - a) * m / n).toFixed(3));
  }
  return out;
}
// Phe được câu kể nhắc tới: tên phe («the Persians» → persi…), mã phe và tên các đơn vị của phe trong lệnh vẽ (persian_troops…).
const GENERIC = /^(the|troops?|columns?|infantry|cavalry|archers?|men|force|forces|soldiers?|guards?|units?|army|armies|group|line|main|rear|front|left|right|reserve|party|camp|remain\w*|remnants?|approach\w*|travell?ers?|picked|advanc\w*|assault\w*|attack\w*|defen\w*|sentr\w*|outposts?|scouts?|baggage|slopes?|heights?|wall|gate|pass|road|path|force|light|heavy|elite|local|guide)$/i;
function sideTerms(timeline) {
  const sides = Array.isArray(timeline && timeline.sides) ? timeline.sides : [], terms = sides.map(() => new Set());
  sides.forEach((sd, k) => { for (const w of [sd.id, ...String(sd.name || '').split(/[^A-Za-z]+/)]) if (w && w.length >= 4 && !GENERIC.test(w)) terms[k].add(w.toLowerCase().slice(0, 5)); });
  for (const sc of (timeline && timeline.scenes) || []) for (const u of (sc && sc.nativeStage && sc.nativeStage.battle && sc.nativeStage.battle.units) || []) {
    const k = u.side === 'a' ? 0 : u.side === 'b' ? 1 : -1; if (k < 0 || !terms[k]) continue;
    for (const w of String(u.id || '').split(/[^A-Za-z]+/)) if (w.length >= 5 && !GENERIC.test(w)) terms[k].add(w.toLowerCase().slice(0, 5));
  }
  return sides.map((sd, k) => ({ id: sd.id, re: terms[k].size ? new RegExp(`\\b(?:${[...terms[k]].join('|')})`, 'i') : null }));
}
// Phe nhắc tới SỚM NHẤT trong câu (nhắc cả hai thì lấy phe đứng trước, thường là chủ ngữ).
// «Persian Gate», «Royal Road», «Persian Empire»: tên phe nằm trong tên địa danh thì không tính.
const PLACE_NOUN = /^\w*\s+(?:Gates?|Road|Empire|Gulf|Sea|Pass|Wall|Mountains?|River|Plain|Plateau|Bay|Strait|Desert|Highway|Line|Front|Bridge|Fort|City|Valley)\b/;
function mentioned(text, terms) {
  const str = String(text || ''); let best = null, at = 1e9;
  for (const s of terms) {
    if (!s.re) continue;
    const re = new RegExp(s.re.source, 'gi'); let m;
    while ((m = re.exec(str))) { if (PLACE_NOUN.test(str.slice(m.index))) continue; if (m.index < at) { at = m.index; best = s.id; } break; }
  }
  return best;
}
// Chỗ phe đứng trên khung (trung bình các mẫu «aim» Live3D trong khoảng [a, b]): [x, y] 0..1 hoặc null.
function aimOf(aims, id, a, b) {
  let x = 0, y = 0, n = 0;
  for (const e of aims) { if (!e || e.t < a || e.t >= b) continue; const p = e.s && e.s[id]; if (!p || !(p[2] > 0)) continue; x += p[0]; y += p[1]; n++; }
  return n ? [x / n, y / n] : null;
}
// Kế hoạch dựng của timeline: danh sách cú máy { i (cảnh), t0, t1, push, punch, beats, fx, fy, pan, zb, tr, br }.
// looks[i] = kết quả inspect của cảnh i (hoặc null).
function plan(timeline, looks = [], input = {}) {
  const o = normalize(input), scenes = Array.isArray(timeline && timeline.scenes) ? timeline.scenes : [];
  const out = []; let lastTr = -9, nTr = 0, panN = 0, g = 0;
  const terms = sideTerms(timeline), aims = (Array.isArray(input.aims) ? input.aims : []).filter(e => e && e.kind === 'aim' && e.s);
  scenes.forEach((sc, i) => {
    const t0 = Number(sc.t0) || 0, t1 = Number(sc.t1) || t0, d = t1 - t0;
    const look = looks[i] || null, prev = i ? scenes[i - 1] : null;
    const blank = (a, b) => ({ i, t0: a, t1: b, push: 0, punch: 0, beats: [], fx: .5, fy: .5, pan: 0, zb: 0, tr: '', br: 0 });
    if (d < .4) { out.push(blank(t0, t1)); return; }
    let tr = '';
    if (o.trans && i > 0 && prev && i - lastTr >= 3) {                       // chớp chuyển cảnh: chỉ ở chỗ chuyện thật sự đổi nơi / đổi giờ
      tr = prev.place !== sc.place ? 'flash' : prev.tod !== sc.tod ? 'black' : sc.chapter && sc.chapter !== prev.chapter ? (nTr % 2 ? 'black' : 'flash') : '';
      if (tr) { lastTr = i; nTr++; }
    }
    let br = 0;
    if (o.light && look) {                                                    // cân sáng về mức của giờ trong ngày
      const target = LIGHT[sc.tod] || LIGHT.day, v = clamp((target - look.luma) * .5, -.07, .07);
      if (Math.abs(v) >= .015) br = +v.toFixed(3);
    }
    const still = !!(look && look.motion < STILL);
    const caps = (Array.isArray(sc.captions) ? sc.captions : []).filter(c => c && Number.isFinite(Number(c.t0)));
    const cuts = o.motion ? cutsOf(sc, t0, t1) : [t0];
    cuts.forEach((a, j) => {
      const b = j + 1 < cuts.length ? cuts[j + 1] : t1, shot = blank(a, b);
      if (j === 0) { shot.tr = tr; }
      shot.br = br;
      if (o.motion) {
        const tight = g % 2 === 1, emph = caps.find(c => Math.abs(Number(c.t0) - a) < .05 && EMPH.test(String(c.text || '')));
        shot.push = tight ? -.05 : .07;                                       // khung rộng phóng chậm vào, khung chặt thu chậm ra
        if (tight) shot.zb = TIGHT;
        if (look) {                                                           // khung chặt nhắm chủ thể, khung rộng chỉ lệch nhẹ
          const k = tight ? .8 : .5;
          shot.fx = +clamp(.5 + (look.fx - .5) * k, .3, .7).toFixed(3);
          shot.fy = +clamp(.5 + (look.fy - .5) * k * .8, .38, .6).toFixed(3);
        }
        const said = caps.find(c => Number(c.t0) <= a + .3 && Number(c.t1) > a + .05) || caps.find(c => Number(c.t0) >= a && Number(c.t0) < b);
        const side = tight && said ? mentioned(said.text, terms) : null, at = side ? aimOf(aims, side, a, b) : null;
        if (at) {                                                             // câu kể nhắc phe nào: khung chặt phóng 20 % và kéo phe đó về giữa (hết cỡ được)
          shot.zb = AIM_ZOOM; const f = 1 + AIM_ZOOM;
          shot.fx = +clamp((at[0] * f - .5) / (f - 1), 0, 1).toFixed(3);
          shot.fy = +clamp((at[1] * f - .5) / (f - 1), 0, 1).toFixed(3);
          shot.aim = side;
        }
        if (still && !tight && b - a >= 2.5) {                                // máy Live3D gần như đứng yên: lia ngang trên khung phóng sẵn 12 %
          shot.pan = panN++ % 2 === 0 ? .7 : -.7; shot.zb = TIGHT; shot.push = 0;
        }
        if (j === 0) { if (i > 0 && (i % 2 === 1 || (prev && prev.place !== sc.place))) shot.punch = .11; }
        else if (tight) shot.punch = .08;                                     // cú cắt sang khung chặt giữa cảnh: giật nhẹ
        if (emph) shot.punch = .14;                                           // câu có số / chấm than mở cú máy: giật mạnh hơn
        if (shot.tr === 'black') shot.punch = 0;
        let last = -9;
        for (const c of caps) {                                               // câu nhấn mạnh rơi giữa cú máy: giật zoom đúng lúc đọc
          const at = Number(c.t0) - a;
          if (!EMPH.test(String(c.text || '')) || !(at >= .35) || at > b - a - .25 || at - last < 2 || shot.beats.length >= 3) continue;
          shot.beats.push([+at.toFixed(3), .1]); last = at;
        }
      }
      out.push(shot); g++;
    });
  });
  return out;
}

const win = (s, last) => last ? `gte(t,${n3(s.t0)})` : `gte(t,${n3(s.t0)})*lt(t,${n3(s.t1)})`;
// Hệ số phóng của cảnh tại giây T (tính từ đầu cảnh), cùng công thức AutoStudio motion_factor (dùng cho kiểm thử / xem trước).
function factorAt(s, T) {
  const d = Math.max(.05, s.t1 - s.t0), u = clamp(T / d, 0, 1);
  let f = (1 + s.zb) * (s.push >= 0 ? 1 + s.push * u : 1 - s.push * (1 - u));
  if (s.punch) { const k = Math.max(0, 1 - T / PUNCH_LEN); f *= 1 + s.punch * k * k; }
  for (const [b, k] of s.beats) if (T >= b) { const q = Math.max(0, 1 - (T - b) / PUNCH_LEN); f *= 1 + k * q * q; }
  return Math.max(1, f);
}
const moves = s => Math.abs(s.push) >= .001 || Math.abs(s.punch) >= .001 || s.zb || s.beats.length || s.pan;
// Bộ lọc phóng / giật zoom / lia ngang cho cả phim (thời gian t của luồng hình = thời gian timeline).
// Thay cho bước phóng 720p → 1080p của «Chất lượng vẽ»: phóng tới W*f x H*f rồi cắt đúng W x H quanh điểm chủ thể (khung luôn kín).
function motionFilter(shots, W = 1920, H = 1080) {
  const act = shots.filter(moves);
  if (!act.length) return '';
  const F = [], X = [], Y = [];
  act.forEach(s => {
    const last = s === shots[shots.length - 1], w = win(s, last), d = Math.max(.05, s.t1 - s.t0), T = `(t-${n3(s.t0)})`, u = `${T}/${n3(d)}`;
    let f = `${n4(1 + s.zb)}*` + (s.push >= 0 ? `(1+${n4(s.push)}*${u})` : `(1+${n4(-s.push)}*(1-${u}))`);
    if (s.punch) f += `*(1+${n4(s.punch)}*pow(max(0,1-${T}/${PUNCH_LEN}),2))`;
    for (const [b, k] of s.beats) f += `*(1+${n4(k)}*gte(${T},${n3(b)})*pow(max(0,1-(${T}-${n3(b)})/${PUNCH_LEN}),2))`;
    F.push(`${w}*(${f}-1)`);
    const px = s.pan ? `${n4(s.fx)}+${n4(s.pan)}*(${u}-0.5)` : n4(s.fx);
    if (s.pan || Math.abs(s.fx - .5) > .001) X.push(`${w}*(${px}-0.5)`);
    if (Math.abs(s.fy - .5) > .001) Y.push(`${w}*${n4(s.fy - .5)}`);
  });
  const fx = `max(0,min(1,0.5${X.map(x => '+' + x).join('')}))`, fy = `max(0,min(1,0.5${Y.map(y => '+' + y).join('')}))`;
  // Kích thước thật của khung sau khi phóng (cùng công thức với scale). Không dùng iw/ih của crop: crop chỉ đọc kích thước lúc khởi tạo
  // (khung đầu phim, chưa phóng) nên iw-W = 0 và khung luôn bị cắt ở góc trên trái thay vì quanh chủ thể.
  const sw = `2*trunc(${W}*max(1,1+${F.join('+')})/2)`, sh = `2*trunc(${sw}*${n4(H / W)}/2)`;
  return `scale=w='${sw}':h='2*trunc(ow*${n4(H / W)}/2)':eval=frame:flags=bicubic,` +
    `crop=${W}:${H}:'(${sw}-${W})*${fx}':'(${sh}-${H})*${fy}':exact=1,setsar=1`;
}
// Ánh sáng: cân sáng từng cảnh + chớp trắng / chớp đen đầu cảnh (eq tính theo từng khung; chớp = sáng hết cỡ và bỏ màu rồi hiện dần).
function lightFilter(shots) {
  const B = [], K = [];
  shots.forEach((s, i) => {
    const w = win(s, i === shots.length - 1);
    if (s.br) B.push(`${w}*${n4(s.br)}`);
    if (s.tr) {
      const L = TRANS_LEN[s.tr], q = `between(t,${n3(s.t0)},${n3(s.t0 + L)})*pow(1-(t-${n3(s.t0)})/${L},2)`;
      B.push(`${s.tr === 'flash' ? '' : '-'}${q}`); K.push(q);
    }
  });
  if (!B.length) return '';
  return `eq=eval=frame:brightness='${B.join('+').replace(/\+-/g, '-')}'` + (K.length ? `:saturation='max(0,1-${K.join('-')})'` : '');
}
// Bộ lọc hình cuối cùng cho khâu xuất: [phóng + cắt] → [nội suy khung] → màu phim → [ánh sáng] → phụ đề.
// finish = bộ lọc của «Chất lượng vẽ» (scale…,framerate…): phần scale được thay bằng phóng theo cảnh.
function videoFilter({ shots, finish = '', look = '', subs = '', W = 1920, H = 1080 }) {
  const parts = String(finish || '').split(',').filter(Boolean);
  const motion = motionFilter(shots || [], W, H);
  const rest = motion ? parts.filter(p => !/^scale=/.test(p)) : parts;
  return [motion, ...rest, look, lightFilter(shots || []), subs].filter(Boolean).join(',');
}
// Dòng tóm tắt cho tiến độ / nhật ký dựng.
function summary(shots) {
  const c = k => shots.filter(k).length;
  return `Tự dựng: ${shots.length} cú máy theo nhịp lời, ${c(s => s.push || s.zb)} cú phóng chậm, ${c(s => s.punch) + shots.reduce((a, s) => a + s.beats.length, 0)} chỗ giật zoom, ${c(s => s.pan)} cú lia ngang, ${c(s => s.aim)} cú zoom vào phe được kể, ${c(s => s.tr)} chỗ chớp chuyển cảnh, ${new Set(shots.filter(s => s.br).map(s => s.i)).size} cảnh cân sáng`;
}

module.exports = { cutsOf, onsetNear, sideTerms, mentioned, aimOf, PUNCH_LEN, TRANS_LEN, LIGHT, normalize, inspect, measure, plan, factorAt, motionFilter, lightFilter, videoFilter, summary };
