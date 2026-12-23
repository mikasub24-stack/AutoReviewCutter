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

// Kế hoạch dựng từng cảnh của timeline. looks[i] = kết quả inspect của cảnh i (hoặc null).
function plan(timeline, looks = [], input = {}) {
  const o = normalize(input), scenes = Array.isArray(timeline && timeline.scenes) ? timeline.scenes : [];
  const out = []; let lastTr = -9, nTr = 0, panN = 0;
  scenes.forEach((sc, i) => {
    const t0 = Number(sc.t0) || 0, t1 = Number(sc.t1) || t0, d = t1 - t0;
    const look = looks[i] || null, prev = i ? scenes[i - 1] : null;
    const shot = { i, t0, t1, push: 0, punch: 0, beats: [], fx: .5, fy: .5, pan: 0, zb: 0, tr: '', br: 0 };
    if (d < .4) { out.push(shot); return; }
    if (o.motion) {
      shot.push = i % 2 === 0 ? .085 : -.07;                                  // phóng chậm vào / ra xen kẽ
      if (i > 0 && (i % 2 === 1 || (prev && prev.place !== sc.place))) shot.punch = .11;   // giật zoom đầu cảnh
      if (look) {                                                             // phóng về phía chủ thể, không lệch quá xa giữa khung
        shot.fx = +clamp(.5 + (look.fx - .5) * .6, .3, .7).toFixed(3);
        shot.fy = +clamp(.5 + (look.fy - .5) * .5, .38, .6).toFixed(3);
        if (look.motion < STILL && d >= 2.5) {                                // máy quay gần như đứng yên: lia ngang trên khung phóng sẵn 12 %
          shot.pan = panN++ % 2 === 0 ? .7 : -.7; shot.zb = .12; shot.push = 0;
        }
      }
      let last = -9;
      for (const c of Array.isArray(sc.captions) ? sc.captions : []) {      // giật zoom đúng lúc đọc câu nhấn mạnh
        const a = Number(c && c.t0) - t0;
        if (!EMPH.test(String(c && c.text || '')) || !(a >= .35) || a > d - .25 || a - last < 2 || shot.beats.length >= 3) continue;
        shot.beats.push([+a.toFixed(3), .1]); last = a;
      }
    }
    if (o.trans && i > 0 && prev && i - lastTr >= 3) {                       // chớp chuyển cảnh: chỉ ở chỗ chuyện thật sự đổi nơi / đổi giờ
      const tr = prev.place !== sc.place ? 'flash' : prev.tod !== sc.tod ? 'black' : sc.chapter && sc.chapter !== prev.chapter ? (nTr % 2 ? 'black' : 'flash') : '';
      if (tr) { shot.tr = tr; lastTr = i; nTr++; if (tr === 'black') shot.punch = 0; }
    }
    if (o.light && look) {                                                    // cân sáng về mức của giờ trong ngày
      const target = LIGHT[sc.tod] || LIGHT.day, br = clamp((target - look.luma) * .5, -.07, .07);
      if (Math.abs(br) >= .015) shot.br = +br.toFixed(3);
    }
    out.push(shot);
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
  return `scale=w='2*trunc(${W}*max(1,1+${F.join('+')})/2)':h='2*trunc(ow*${n4(H / W)}/2)':eval=frame:flags=bicubic,` +
    `crop=${W}:${H}:'(iw-${W})*${fx}':'(ih-${H})*${fy}',setsar=1`;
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
  return `Tự dựng: ${c(s => s.push || s.zb)} cảnh phóng chậm, ${c(s => s.punch) + shots.reduce((a, s) => a + s.beats.length, 0)} chỗ giật zoom, ${c(s => s.pan)} cảnh lia ngang, ${c(s => s.tr)} chỗ chớp chuyển cảnh, ${c(s => s.br)} cảnh cân sáng`;
}

module.exports = { PUNCH_LEN, TRANS_LEN, LIGHT, normalize, inspect, measure, plan, factorAt, motionFilter, lightFilter, videoFilter, summary };
