// Hỗ trợ macOS: PATH đầy đủ khi mở từ Finder, FFmpeg đi kèm hoặc của Homebrew, menu có Cmd+C/V, giọng có sẵn của máy (lệnh `say`).
// Các hàm thuần (nhận đường dẫn / hàm kiểm tra tệp qua tham số) nên thử được trên mọi hệ điều hành.
const fs = require('node:fs');
const path = require('node:path');

// Ứng dụng mở từ Finder / Dock chỉ có PATH tối thiểu (/usr/bin:/bin:...), không thấy Homebrew (python3.12, ffmpeg...). Thêm các thư mục thường gặp.
const MAC_PATHS = ['/opt/homebrew/bin', '/opt/homebrew/sbin', '/usr/local/bin', '/usr/local/sbin', '/Library/Frameworks/Python.framework/Versions/Current/bin'];
function augmentPath(current, platform = process.platform) {
  const have = String(current || '').split(':').filter(Boolean);
  if (platform !== 'darwin') return have.join(':');
  const base = have.length ? have : ['/usr/bin', '/bin', '/usr/sbin', '/sbin'];
  return [...new Set([...MAC_PATHS, ...base])].join(':');
}

// FFmpeg: bản đi kèm trong app (Resources/ffmpeg/ffmpeg + ffprobe cùng thư mục) → Homebrew (Apple Silicon, Intel). Trả '' nếu không có (người dùng tự chọn).
function defaultFfmpeg({ platform = process.platform, resourcesPath = '', exists = fs.existsSync } = {}) {
  if (platform !== 'darwin') return '';
  const dirs = [];
  if (resourcesPath) dirs.push(path.posix.join(resourcesPath, 'ffmpeg'));
  dirs.push('/opt/homebrew/bin', '/usr/local/bin');
  for (const dir of dirs) {
    const ffmpeg = path.posix.join(dir, 'ffmpeg');
    if (exists(ffmpeg) && exists(path.posix.join(dir, 'ffprobe'))) return ffmpeg;   // merge.cjs tìm ffprobe cùng thư mục với ffmpeg
  }
  return '';
}

// Menu tối thiểu của macOS. Không có menu thì Cmd+C / Cmd+V / Cmd+A không chạy trong ô nhập.
function menuTemplate(appName = 'Muse Video Studio') {
  return [
    { label: appName, submenu: [{ role: 'about' }, { type: 'separator' }, { role: 'hide' }, { role: 'hideOthers' }, { role: 'unhide' }, { type: 'separator' }, { role: 'quit' }] },
    { label: 'Edit', submenu: [{ role: 'undo' }, { role: 'redo' }, { type: 'separator' }, { role: 'cut' }, { role: 'copy' }, { role: 'paste' }, { role: 'pasteAndMatchStyle' }, { role: 'selectAll' }] },
    { label: 'Window', submenu: [{ role: 'minimize' }, { role: 'zoom' }, { type: 'separator' }, { role: 'front' }, { role: 'close' }] }
  ];
}

// Đọc danh sách giọng của `say -v ?`: «Linh                vi_VN    # Xin chào…». Tên có thể có khoảng trắng và ngoặc («Eddy (English (US))»).
function parseSayVoices(text) {
  const rows = [];
  for (const line of String(text || '').split(/\r?\n/)) {
    const m = /^(.+?)\s+([A-Za-z]{2,3}[_-][A-Za-z0-9]{2,4})\s*(?:#.*)?$/.exec(line.trim());
    if (!m) continue;
    rows.push({ name: m[1].trim(), culture: m[2].replace('_', '-'), gender: '' });
  }
  return rows;
}

module.exports = { augmentPath, defaultFfmpeg, menuTemplate, parseSayVoices, MAC_PATHS };
