// Muse giả cho tab «Động vật hoang dã»: trả lời đúng khuôn theo yêu cầu nhận được (dùng ở test viết kịch bản và test main).
const lock = 'adult male banded mongoose, sandy brown fur with darker transverse bands across the back, a small notch in the left ear';
function biblePlain(total, chapters) {
  const per = Math.floor(total / chapters), rest = total - per * chapters;
  return [
    'TIÊU ĐỀ: Cầy mangut', 'LOÀI: Cầy mangut sọc (Mungos mungo), châu Phi', 'SỰ THẬT:',
    ...['Cầy mangut sống thành đàn rất đông.', 'Chúng ăn côn trùng và bò sát nhỏ.', 'Con non được cả đàn bảo vệ.', 'Chúng canh gác hang theo ca luân phiên.', 'Mùa mưa là lúc nhiều con non chào đời.', 'Chúng đào bới đất để tìm thức ăn.'].map(x => '- ' + x),
    'NHÂN VẬT:', `1 | chính | đực trưởng thành | ${lock}`, '2 | rắn | rắn hổ mang | adult cobra with glossy dark olive scales and pale belly, two meters',
    'BỐI CẢNH: African savanna in the dry season, golden grass, acacia trees and termite mounds, low warm sun.',
    'ẢNH BÌA: the lead mongoose on a termite mound at sunrise',
    'CỐT TRUYỆN: Mùa khô kéo dài, đàn cầy mangut phải đi xa tìm thức ăn cho đàn con đói. Họ gặp một con rắn hổ mang chặn đường và bị mất một con non, rồi tìm ra bãi mồi mới và đẩy lui con rắn.',
    'CÂU HỎI: Đàn cầy kiếm thức ăn thế nào khi bãi mồi cũ cạn?', 'KẾT QUẢ: Đàn đào bới ở bãi đất mới và mang mồi về hang.',
    'ĐẶC SẮC:', '2 | Nghi thức tán tỉnh: hai con đực múa đứng thẳng, chuẩn bị, đỉnh điểm, hệ quả', `${Math.min(chapters, 4)} | Cuộc săn rắn: rình, tiếp cận, đớp, kết quả thất bại`, `${Math.min(chapters, 6)} | Chăm con non: dẫn đi, canh chừng, cho ăn, nghỉ`,
    'CHƯƠNG:', ...Array.from({ length: chapters }, (_, i) => `${i + 1} | Chương ${i + 1} | ${per + (i < rest ? 1 : 0)} | tình huống mới ${i + 1} | bình minh | Dry grass clearing ${i + 1}: a termite mound at the left, one acacia tree at the right, low sun from the east | Mở nút ${i + 1} ở dấu vết còn lại | Kết nút ${i + 1} bằng biến đổi mới`),
    'MSDONEabc123'
  ].join('\n');
}
// Cảnh chia hết cho 6 là cảnh QUANG CẢNH không có nhân vật (NV: KHÔNG), luôn là cảnh MỚI.
const scenery = n => n % 6 === 0;
const sceneText = (n, { omit = false, chapterStart = false } = {}) => {
  const cut = chapterStart || n === 1 || n % 4 === 1 || scenery(n) || scenery(n - 1);
  return omit ? '' : [
  `CẢNH ${n}`, n % 5 === 0 ? 'LỜI: —' : `LỜI: Câu thuyết minh riêng của cảnh số ${n}.`, cut ? 'NỐI: MỚI' : 'NỐI: TIẾP',
  `NHỊP: Dấu hiệu của cảnh ${n} dẫn tới diễn biến tiếp theo.`,
  scenery(n) ? 'LOẠI: QUANG CẢNH' : 'LOẠI: CHÍNH', scenery(n) ? 'NV: KHÔNG' : 'NV: 1,2',
  cut ? (scenery(n) ? 'KHUNG: Very wide landscape of the dry savanna at dusk, golden grass moving in the wind, distant acacia trees and a huge orange sky, no animals.' : 'KHUNG: Wide shot at dawn, the mongoose stands on the mound in the centre, golden grass and an acacia tree.') : '',
  `HÀNH ĐỘNG: Telephoto shot number ${n}. 0-3s the mongoose scans the grass; 3-6s it turns left; 6-10s it walks forward slowly.`,
  `CUỐI: End state of scene ${n}: the mongoose walks left through tall grass, head up.`, 'ÂM THANH: wind', ''
].filter(x => x !== '').join('\n');
};

// Muse giả: trả lời đúng khuôn theo yêu cầu nhận được. `drop(n, attempt)` cho phép bỏ cảnh để thử hỏi lại.
function fakeMuse({ total = 130, chapters = 16, drop = () => false } = {}) {
  const log = { bible: 0, chapter: [], instructions: [] };
  const attemptOf = new Map();
  const chapterStarts = new Set();
  for (let i = 0, n = 1; i < chapters; i++) {
    chapterStarts.add(n);
    n += Math.floor(total / chapters) + (i < total % chapters ? 1 : 0);
  }
  const ask = async (muse, instruction) => {
    log.instructions.push(instruction);
    if (!instruction.includes('HỒ SƠ PHIM (đã chốt)')) { log.bible++; return biblePlain(total, chapters); }
    const [, a, b] = /các cảnh (\d+)–(\d+)/.exec(instruction).map(Number);
    log.chapter.push([a, b]);
    const out = [];
    for (let n = a; n <= b; n++) { const attempt = (attemptOf.get(n) || 0) + 1; attemptOf.set(n, attempt); out.push(sceneText(n, { omit: drop(n, attempt), chapterStart: chapterStarts.has(n) })); }
    return out.filter(Boolean).join('\n\n') + '\nMSDONEabc123';
  };
  return { ask, log };
}

module.exports = { biblePlain, sceneText, scenery, fakeMuse };
