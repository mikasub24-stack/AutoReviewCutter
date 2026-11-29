// Muse giả cho thể loại «Hoạt hình hài vui»: trả lời đúng khuôn theo yêu cầu nhận được (test viết kịch bản và test main).
const duck = 'a clumsy round yellow duckling with a tiny orange beak, big expressive dark eyes and one curled feather on top of the head, soft 3D fur texture';
const frog = 'a mischievous bright green tree frog with huge golden eyes, a wide grin and small sticky orange toes, glossy 3D skin texture';

function bibleText(total, chapters) {
  const per = Math.floor(total / chapters), rest = total - per * chapters;
  return [
    'TIÊU ĐỀ: Vịt con và ếch tinh nghịch', 'Ý TƯỞNG: Vịt con vụng về và ếch tinh nghịch tranh nhau chiếc bánh khổng lồ giữa sân vườn, mỗi mưu mẹo đều quay lại phá chính họ.',
    'NHÂN VẬT:', `1 | chính | vịt con vụng về, tốt bụng | ${duck}`, `2 | đối thủ | ếch tinh nghịch, láu cá | ${frog}`,
    'BỐI CẢNH: A sunny storybook garden with a wooden fence, a round pond with lily pads, a stone table in the middle and big flowers, warm saturated colors.',
    'ẢNH BÌA: the duckling and the frog pulling a giant cake in opposite directions on the stone table',
    'CỐT TRUYỆN: Hai bạn cùng thấy chiếc bánh. Mỗi lần ếch bày kế, vịt vô tình phá hỏng, rồi đến lượt vịt, cuối cùng chiếc bánh rơi xuống ao và hai bạn chia nhau ăn bánh vụn.',
    'GAG:', '2 | Vịt vấp vỏ chuối rồi trượt dài qua sân, chuẩn bị, đỉnh điểm, hệ quả', `${Math.min(chapters, 4)} | Ếch nhảy bật lò xo bị kẹt trong chiếc bình hoa`, `${Math.min(chapters, 6)} | Cái bánh lăn xuống đồi rượt hai bạn`,
    'CHƯƠNG:', ...Array.from({ length: chapters }, (_, i) => `${i + 1} | Chương ${i + 1} | ${per + (i < rest ? 1 : 0)} | tình huống hài mới ${i + 1} | ban ngày | Sunny garden corner ${i + 1}: a wooden fence at the left, a pond at the right, a stone table in the middle`),
    'MSDONEabc123'
  ].join('\n');
}
// Cảnh chia hết cho 7 là QUANG CẢNH không nhân vật.
const wide = n => n % 7 === 0;
function sceneText(n, { omit = false } = {}) {
  if (omit) return '';
  const fresh = n === 1 || n % 4 === 1 || wide(n);
  return [
    `CẢNH ${n}`, fresh ? 'NỐI: MỚI' : 'NỐI: TIẾP', wide(n) ? 'LOẠI: QUANG CẢNH' : n % 3 === 0 ? 'LOẠI: GAG' : 'LOẠI: SETUP', wide(n) ? 'NV: KHÔNG' : 'NV: 1,2',
    fresh ? 'KHUNG: Wide shot of the sunny garden, the duckling stands near the stone table while the frog hides behind a flower pot, bright warm light.' : '',
    `HÀNH ĐỘNG: Medium tracking shot number ${n}. 0-3s the duckling waddles toward the cake; 3-5s the frog springs out and bonks into a flower pot; 5-8s both slide across the grass in a cloud of petals.`,
    `CUỐI: End state of scene ${n}: the duckling sits dazed on the grass with petals on its head while the frog dangles from the fence, both looking at the camera.`,
    'ÂM THANH: boing spring, flower pot bonk, duck squeak and a frog gulp', `HIỆU ỨNG: 1.5:boing, 3.2:bonk, ${n % 3 === 0 ? '5.5:fail, ' : ''}6.8:laugh, 7.2:giggle`, ''
  ].filter(x => x !== '').join('\n');
}

function fakeToonMuse({ total = 60, chapters = 8, drop = () => false } = {}) {
  const log = { bible: 0, chapter: [], instructions: [] };
  const attemptOf = new Map();
  const ask = async (muse, instruction) => {
    log.instructions.push(instruction);
    if (!instruction.includes('HỒ SƠ PHIM (đã chốt)')) { log.bible++; return bibleText(total, chapters); }
    const [, a, b] = /các cảnh (\d+)–(\d+)/.exec(instruction).map(Number);
    log.chapter.push([a, b]);
    const out = [];
    for (let n = a; n <= b; n++) { const attempt = (attemptOf.get(n) || 0) + 1; attemptOf.set(n, attempt); out.push(sceneText(n, { omit: drop(n, attempt) })); }
    return out.filter(Boolean).join('\n\n') + '\nMSDONEabc123';
  };
  return { ask, log };
}

module.exports = { bibleText, sceneText, wide, fakeToonMuse, duck, frog };
