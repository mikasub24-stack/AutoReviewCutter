// Muse giả cho thể loại «Hoạt hình hài vui»: trả lời đúng khuôn theo yêu cầu nhận được (test viết kịch bản và test main).
const duck = 'a clumsy round yellow duckling with a tiny orange beak, big expressive dark eyes and one curled feather on top of the head, soft 3D fur texture';
const frog = 'a mischievous bright green tree frog with huge golden eyes, a wide grin and small sticky orange toes, glossy 3D skin texture';

const arcOfIndex = (i, n) => i === 0 ? 'MỞ' : i === n - 1 ? 'KẾT' : i === n - 2 ? 'GẶT' : i === n - 3 ? 'ĐÁY' : i === Math.round((n - 1) * 0.45) ? 'ĐẢO CHIỀU' : 'LEO THANG';
function bibleText(total, chapters, { spine = true, arcs = true, kind = 'cà khịa' } = {}) {
  const per = Math.floor(total / chapters), rest = total - per * chapters;
  return [
    'TIÊU ĐỀ: Vịt con và ếch tinh nghịch', 'Ý TƯỞNG: Vịt con vụng về và ếch tinh nghịch tranh nhau chiếc bánh khổng lồ giữa sân vườn, mỗi mưu mẹo đều quay lại phá chính họ.',
    'NHÂN VẬT:', `1 | chính | vịt con vụng về, tốt bụng | ${duck}`, `2 | đối thủ | ếch tinh nghịch, láu cá | ${frog}`,
    'BỐI CẢNH: A sunny storybook garden with a wooden fence, a round pond with lily pads, a stone table in the middle and big flowers, warm saturated colors.',
    'ẢNH BÌA: the duckling and the frog pulling a giant cake in opposite directions on the stone table',
    ...(spine ? [
      `KIỂU TRUYỆN: ${kind}`,
      'KHÁT VỌNG: Vịt con muốn giữ chiếc bánh sinh nhật cuối cùng để chia cho các bạn, vì hôm nay là sinh nhật của bà vịt.',
      'ĐIỂM YẾU: Vịt hay vội vàng và ếch thì không chịu thua ai.',
      'VẬT BIỂU TƯỢNG: a round cake with pink cream and a single red cherry on top, a small blue candle stuck in the middle',
      'THÔNG ĐIỆP: Chia nhau còn lại nhiều hơn giành nhau được.'
    ] : []),
    'CỐT TRUYỆN: Hai bạn cùng thấy chiếc bánh. Mỗi lần ếch bày kế, vịt vô tình phá hỏng, rồi đến lượt vịt, cuối cùng chiếc bánh rơi xuống ao và hai bạn chia nhau ăn bánh vụn.',
    ...(spine ? ['GIEO-GẶT:', '1 > 7 | Ếch khoe quả cherry đỏ trên bánh → ở cuối chính quả cherry đó được ếch nhường lại cho vịt', '2 > 8 | Vịt vấp vỏ chuối → vỏ chuối cuối cùng làm ván trượt đưa bánh về nhà', '3 > 8 | Chiếc nến xanh bị bẻ cong → nến cong thắp sáng cả sân'] : []),
    'GAG:', '2 | Vịt vấp vỏ chuối rồi trượt dài qua sân, chuẩn bị, đỉnh điểm, hệ quả', `${Math.min(chapters, 4)} | Ếch nhảy bật lò xo bị kẹt trong chiếc bình hoa`, `${Math.min(chapters, 6)} | Cái bánh lăn xuống đồi rượt hai bạn`,
    'CHƯƠNG:', ...Array.from({ length: chapters }, (_, i) => `${i + 1} | Chương ${i + 1} | ${per + (i < rest ? 1 : 0)} | tình huống hài mới ${i + 1} | ban ngày | Sunny garden corner ${i + 1}: a wooden fence at the left, a pond at the right, a stone table in the middle${arcs ? ' | ' + arcOfIndex(i, chapters) : ''}`),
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
    'ÂM THANH: boing spring, flower pot bonk, duck squeak and a frog gulp', `HIỆU ỨNG: 1.5:boing, 3.2:bonk, ${n % 3 === 0 ? '5.5:fail, ' : ''}6.8:laugh, 7.2:giggle`, `Ý: Cảnh ${n}: vịt và ếch lại hơn thua nhau một vòng, vịt ấm ức nhưng chưa bỏ cuộc.`, ''
  ].filter(x => x !== '').join('\n');
}

function fakeToonMuse({ total = 60, chapters = 8, drop = () => false, bible = {} } = {}) {
  const log = { bible: 0, chapter: [], instructions: [] };
  const attemptOf = new Map();
  const ask = async (muse, instruction) => {
    log.instructions.push(instruction);
    if (!instruction.includes('HỒ SƠ PHIM (đã chốt)')) { log.bible++; return bibleText(total, chapters, bible); }
    const [, a, b] = /các cảnh (\d+)–(\d+)/.exec(instruction).map(Number);
    log.chapter.push([a, b]);
    const out = [];
    for (let n = a; n <= b; n++) { const attempt = (attemptOf.get(n) || 0) + 1; attemptOf.set(n, attempt); out.push(sceneText(n, { omit: drop(n, attempt) })); }
    return out.filter(Boolean).join('\n\n') + '\nMSDONEabc123';
  };
  return { ask, log };
}

module.exports = { bibleText, sceneText, wide, fakeToonMuse, duck, frog };
