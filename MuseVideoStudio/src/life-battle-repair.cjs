// Tự sửa lỗi nhỏ, chắc chắn hiểu đúng ý trong «battle» do Muse AI viết, trước khi soát hình:
//  - đơn vị không đi được (pháo howitzer): mốc nào cũng ở chỗ đặt ban đầu, việc «move/advance/retreat» thành «hold»;
//  - mốc «move/advance/retreat» mà mốc sau cùng chỗ (đi mà không đi đâu) thành «hold» (đứng yên), mốc sau giữ đúng chỗ đó;
//  - mốc «hold» mà mốc sau ở chỗ khác (đứng tại chỗ nhưng lại di chuyển) thành «move».
// Chỉ sửa đúng các lỗi này; thiếu mục tiêu, đi nhanh quá sức, sai phe… vẫn để bộ soát báo cho Muse viết lại.
const MOVING = ['move', 'advance', 'retreat'];
const IMMOBILE = new Set(['howitzer']);        // khớp BATTLE_KINDS có tốc độ 0 trong life-native-validate.js
const pt = a => Array.isArray(a) && a.length === 2 && a.every(Number.isFinite);
const dist = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);

function repairBattle(battle) {
  const notes = [];
  if (!battle || typeof battle !== 'object' || !Array.isArray(battle.units)) return notes;
  for (const u of battle.units) {
    if (!u || typeof u !== 'object' || !Array.isArray(u.keys) || u.keys.length < 1) continue;
    const k = u.keys;
    if (!k.every(x => x && typeof x === 'object' && pt(x.at) && typeof x.do === 'string')) continue;
    const name = String(u.id || '?');
    if (IMMOBILE.has(u.kind)) {
      let fixed = false;
      for (let i = 0; i < k.length; i++) {
        if (i && dist(k[i].at, k[0].at) > 0) { k[i].at = [...k[0].at]; fixed = true; }
        if (MOVING.includes(k[i].do)) { k[i].do = 'hold'; fixed = true; }
      }
      if (fixed) notes.push(name + ': ' + u.kind + ' không di chuyển nên giữ nguyên vị trí và đứng bắn');
      continue;
    }
    for (let i = 0; i + 1 < k.length; i++) {
      const a = k[i], c = k[i + 1], d = dist(a.at, c.at);
      if (MOVING.includes(a.do) && d < 1) { a.do = 'hold'; c.at = [...a.at]; notes.push(name + ' p=' + a.p + ': đi mà không đi đâu → đứng yên'); }
      else if (a.do === 'hold' && d > .5) { a.do = 'move'; notes.push(name + ' p=' + a.p + ': đứng yên nhưng mốc sau ở chỗ khác → di chuyển'); }
    }
  }
  return notes;
}

module.exports = { repairBattle };
