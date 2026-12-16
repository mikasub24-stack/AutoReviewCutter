// Chép engine từ ../live3d vào ./web (thư mục app đọc). Chạy tự động trước khi chạy/đóng gói.
const fs = require('fs'), path = require('path');
const SRC = path.resolve(__dirname, '..', 'live3d'), DST = path.join(__dirname, 'web');
// tệp gốc: hai trang (dựng video, Studio) và dữ liệu đọc bằng fetch; mọi module JS chúng import được tự lần theo (không còn sót như flags.js)
const ROOTS = ['story.html', 'studio.html', 'draw-workshop.html', 'kits.json', 'poses_web.json'];
const FILES = []; { const seen = new Set(), todo = [...ROOTS]; while (todo.length) { const f = todo.shift(); if (seen.has(f)) continue; seen.add(f); FILES.push(f); const p = path.join(SRC, f); if (!fs.existsSync(p) || !/\.(m?js|html)$/.test(f)) continue; const t = fs.readFileSync(p, 'utf8'); for (const m of t.matchAll(/(?:from\s*|import(?:\s*\(\s*|\s+)|src=)['"]\.\/([^'"?]+\.m?js)['"]/g)) todo.push(m[1]); } }
if (!fs.existsSync(SRC)) { console.error('Không thấy thư mục engine: ' + SRC); process.exit(1); }
fs.rmSync(DST, { recursive: true, force: true }); fs.mkdirSync(DST, { recursive: true });
for (const f of FILES) { const s = path.join(SRC, f); if (!fs.existsSync(s)) { console.error('Thiếu ' + f); process.exit(1); } fs.copyFileSync(s, path.join(DST, f)); }
fs.cpSync(path.join(SRC, 'vendor'), path.join(DST, 'vendor'), { recursive: true });
fs.cpSync(path.join(SRC, 'assets'), path.join(DST, 'assets'), { recursive: true });
// kiểm tra mọi import nội bộ đều có mặt
const bad = []; for (const f of fs.readdirSync(DST).filter(x => /\.m?js$/.test(x))) { const t = fs.readFileSync(path.join(DST, f), 'utf8'); for (const m of t.matchAll(/from '(\.\/[^']+)'/g)) if (!fs.existsSync(path.join(DST, m[1]))) bad.push(f + ' -> ' + m[1]); }
if (bad.length) { console.error('Thiếu module:\n' + bad.join('\n')); process.exit(1); }
console.log('sync-web: xong, ' + FILES.length + ' tệp + vendor + assets');
