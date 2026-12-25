'use strict';
// Nhịp cắt của một video mẫu (tab «Chiến tranh 2D»): dò chỗ chuyển cảnh bằng bộ lọc scene của ffmpeg, rồi lấy phân bố độ dài cú máy
// để bộ vẽ 2D cắt theo đúng nhịp đó (dài / ngắn xen kẽ như video mẫu, không chia đều).
// Cách dò theo scripts/reverse_video_probe.py của github.com/zhenbai123/GPT-code-video-skills (MIT): select='gt(scene,ngưỡng)',showinfo, bỏ cú ngắn hơn 0,35 giây.
// Ở đây thu nhỏ về 256x144 trước khi dò để ngưỡng như nhau với mọi cỡ video, và dùng ngưỡng thấp hơn (0,12) để bắt cả cú cắt giữa hai góc máy cùng cảnh vật.
const { spawn } = require('node:child_process');

const THRESHOLD = 0.12, MIN_SHOT = 0.35, MAX_LEN = 600, LO = 0.8, HI = 12;

// Độ dài các cú máy từ danh sách giờ cắt (giây). Bỏ cú quá ngắn (chớp nổ) và cú cuối (thường là màn kết).
function shotsFromCuts(times, duration) {
  const cuts = [];
  for (const t of [...times].map(Number).filter(Number.isFinite).sort((a, b) => a - b)) {
    if (t < MIN_SHOT || (duration > 0 && t > duration - MIN_SHOT)) continue;
    if (!cuts.length || t - cuts[cuts.length - 1] >= MIN_SHOT) cuts.push(t);
  }
  const pts = [0, ...cuts];
  return { cuts, shots: pts.slice(1).map((t, i) => t - pts[i]) };
}

const quant = (sorted, q) => sorted.length ? sorted[Math.min(sorted.length - 1, Math.max(0, Math.round(q * (sorted.length - 1))))] : 0;

// Tóm tắt để lưu và để bộ vẽ dùng: 21 mốc phân vị (0%, 5%, … 100%) của độ dài cú máy, kẹp trong 0,8–12 giây.
function summarize(shots, duration = 0) {
  const s = shots.filter(x => x > 0).map(x => Math.min(HI, Math.max(LO, x))).sort((a, b) => a - b);
  if (s.length < 8) return null;   // ít hơn 8 cú: không đủ để nói là một nhịp
  const q = Array.from({ length: 21 }, (_, i) => +quant(s, i / 20).toFixed(2));
  const mean = s.reduce((a, b) => a + b, 0) / s.length;
  return { shots: s.length, perMinute: +(duration > 0 ? (s.length + 1) / (duration / 60) : 60 / mean).toFixed(1), median: q[10], p25: q[5], p75: q[15], mean: +mean.toFixed(2), q };
}

// Độ dài một cú máy theo nhịp mẫu: u trong [0,1) chọn một chỗ trên phân bố (nội suy giữa hai mốc).
function sampleLength(rhythm, u) {
  const q = rhythm && Array.isArray(rhythm.q) && rhythm.q.length > 1 ? rhythm.q : null;
  if (!q) return 2.3;
  const x = Math.min(.9999, Math.max(0, u)) * (q.length - 1), i = Math.floor(x);
  return q[i] + (q[i + 1] - q[i]) * (x - i);
}

function measure(ffmpeg, file, { signal } = {}) {
  return new Promise((resolve, reject) => {
    const args = ['-hide_banner', '-nostats', '-nostdin', '-i', file, '-an', '-sn', '-vf', `scale=256:144,select='gt(scene,${THRESHOLD})',showinfo`, '-f', 'null', '-'];
    const child = spawn(ffmpeg, args, { windowsHide: true, shell: false, stdio: ['ignore', 'ignore', 'pipe'], signal });
    let tail = '', duration = 0; const times = [];
    child.stderr.on('data', b => {
      const text = tail + b.toString('utf8'), lines = text.split(/\r?\n/); tail = lines.pop();
      for (const l of lines) {
        const m = /pts_time:([\d.]+)/.exec(l); if (m) times.push(Number(m[1]));
        const d = /Duration: (\d+):(\d+):([\d.]+)/.exec(l); if (d && !duration) duration = (+d[1]) * 3600 + (+d[2]) * 60 + (+d[3]);
      }
    });
    child.once('error', e => reject(e.name === 'AbortError' ? e : Error('Không mở được ffmpeg để đo nhịp cắt: ' + e.message)));
    child.once('close', code => {
      if (signal?.aborted) return reject(Object.assign(Error('Đã dừng.'), { name: 'AbortError' }));
      if (code !== 0 && !times.length) return reject(Error('ffmpeg không đọc được video mẫu.'));
      const { shots } = shotsFromCuts(times, duration), sum = summarize(shots.slice(0, MAX_LEN * 4), duration);
      if (!sum) return reject(Error('Video mẫu có quá ít chỗ cắt để đo nhịp (cần ít nhất 8 cú máy).'));
      resolve({ ...sum, seconds: +duration.toFixed(1) });
    });
  });
}

module.exports = { measure, shotsFromCuts, summarize, sampleLength, THRESHOLD, MIN_SHOT };
