'use strict';
// Soát khung đen trong một đoạn video đã vẽ (tab «Chiến tranh 2D»): card đồ họa mất ngữ cảnh vẽ thì khung 3D ra đen, chỉ còn lớp chữ.
// Dùng bộ lọc blackdetect của ffmpeg trên bản thu nhỏ 160x90: khung có ≥85% điểm ảnh gần như đen (dưới 5% độ sáng) liền nhau từ 0,4 giây trở lên.
// Thẻ cận vật / câu nói nền tối của bộ vẽ không đen đến mức đó, nên không báo nhầm.
const { execFile } = require('node:child_process');

const ARGS = 'scale=160:90,blackdetect=d=0.4:pix_th=0.05:pic_th=0.85';

function parseBlack(text) {
  let total = 0; const runs = [];
  for (const m of String(text || '').matchAll(/black_start:([\d.]+)\s+black_end:([\d.]+)\s+black_duration:([\d.]+)/g)) { runs.push({ start: +m[1], end: +m[2] }); total += +m[3]; }
  return { total: +total.toFixed(2), runs };
}

function blackSeconds(ffmpeg, file, { signal } = {}) {
  return new Promise(resolve => {
    execFile(ffmpeg, ['-hide_banner', '-nostats', '-nostdin', '-i', file, '-an', '-sn', '-vf', ARGS, '-f', 'null', '-'],
      { encoding: 'utf8', maxBuffer: 16 * 1024 * 1024, windowsHide: true, timeout: 10 * 60 * 1000, signal },
      (_error, _out, err) => resolve(parseBlack(err)));   // ffmpeg lỗi thì coi như không soát được, không chặn video
  });
}

module.exports = { blackSeconds, parseBlack, ARGS };
