// Thư viện mẫu 3D do Muse vẽ bù (xe / pháo mà Live3D chưa có của nước đó): lưu trên máy, truyện sau dùng lại không phải nhờ Muse vẽ lần nữa.
// Một tệp JSON {key: model}; hỏng / thiếu thì coi như trống. Ghi qua tệp tạm rồi đổi tên để mất điện không làm hỏng thư viện.
const nodeFs = require('node:fs');
const MAX = 60;

function createModelLibrary(file, fs = nodeFs) {
  let data = null;
  const load = () => {
    if (data) return data;
    try { const v = JSON.parse(fs.readFileSync(file, 'utf8')); data = v && typeof v === 'object' && !Array.isArray(v) ? v : {}; } catch { data = {}; }
    return data;
  };
  return {
    get(key) { const m = load()[String(key)]; return m && typeof m === 'object' ? m : null; },
    set(key, model) {
      const all = load(); all[String(key)] = model;
      const keys = Object.keys(all); for (let i = 0; i < keys.length - MAX; i++) delete all[keys[i]];
      const tmp = file + '.tmp';
      fs.writeFileSync(tmp, JSON.stringify(all)); fs.renameSync(tmp, file);
    },
  };
}

module.exports = { createModelLibrary };
