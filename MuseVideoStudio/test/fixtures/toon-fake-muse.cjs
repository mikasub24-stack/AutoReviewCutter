// Muse giả cho thể loại «Hoạt hình hài vui»: trả lời đúng khuôn (tiếng Anh; lang: 'vi' = khuôn tiếng Việt cũ) theo yêu cầu nhận được (test viết kịch bản và test main).
const duck = 'a clumsy round yellow duckling with a tiny orange beak, big expressive dark eyes and one curled feather on top of the head, soft 3D fur texture';
const goose = 'a huge grumpy white goose with a bright orange beak and a tall neck, glossy 3D feather texture';
const fox = 'a sly rust-red fox with a bushy white-tipped tail and narrow amber eyes, soft 3D fur texture';
const turtle = 'a slow old green turtle with a mossy round shell and a tiny red backpack, detailed 3D skin texture';
const frog = 'a mischievous bright green tree frog with huge golden eyes, a wide grin and small sticky orange toes, glossy 3D skin texture';

const arcOfIndex = (i, n, lang = 'en') => {
  const key = i === 0 ? 0 : i === n - 1 ? 5 : i === n - 2 ? 4 : i === n - 3 ? 3 : i === Math.round((n - 1) * 0.45) ? 2 : 1;
  return (lang === 'vi' ? ['MỞ', 'LEO THANG', 'ĐẢO CHIỀU', 'ĐÁY', 'GẶT', 'KẾT'] : ['OPENING', 'ESCALATION', 'TURN', 'LOW POINT', 'PAYOFF', 'ENDING'])[key];
};
// Hồ sơ phim đúng khuôn tiếng Anh (khuôn hiện hành); lang: 'vi' trả đúng khuôn tiếng Việt cũ để thử trình đọc còn nhận bản nháp cũ.
function bibleText(total, chapters, { spine = true, arcs = true, kind = 'roast', cast = 5, places = true, lang = 'en' } = {}) {
  const per = Math.floor(total / chapters), rest = total - per * chapters;
  if (lang === 'vi') return bibleTextVi(total, chapters, { spine, arcs, kind: kind === 'roast' ? 'cà khịa' : kind, cast, places });
  return [
    'TITLE: The Duckling and the Mischievous Frog', 'IDEA: A clumsy duckling and a mischievous frog fight over a giant cake in a garden, and every trick they play backfires on themselves.',
    'CAST:', `1 | main character | clumsy, kind duckling | ${duck}`, `2 | rival | mischievous, sly frog | ${frog}`, ...(cast >= 5 ? [`3 | teased animal | huge grumpy goose | ${goose}`, `4 | teased animal | sly fox | ${fox}`, `5 | sidekick | slow old turtle | ${turtle}`] : []),
    'WORLD: A sunny storybook garden with a wooden fence, a round pond with lily pads, a stone table in the middle and big flowers, warm saturated colors.',
    'COVER: the duckling and the frog pulling a giant cake in opposite directions on the stone table',
    ...(spine ? [
      `STORY TYPE: ${kind}`,
      'DESIRE: The duckling wants to keep the last birthday cake to share with her friends, because today is grandma duck\'s birthday.',
      'FLAW: The duckling is always in a hurry and the frog never admits defeat.',
      'SYMBOL: a round cake with pink cream and a single red cherry on top, a small blue candle stuck in the middle',
      'RUNNING GAG: the duckling keeps squeaking a tiny rubber squeak whenever she is nervous, and at the very end the squeak saves the cake from the goose.',
      'MESSAGE: Sharing leaves you with more than grabbing ever wins.'
    ] : []),
    'PLOT: Two friends spot the cake. Each time the frog schemes the duckling accidentally ruins it, then it is the duckling\'s turn, and in the end the cake falls into the pond and they share the crumbs.',
    ...(spine ? ['SETUPS AND PAYOFFS:', '1 > 7 | The frog shows off the red cherry on the cake -> at the end the frog gives that very cherry to the duckling', '2 > 8 | The duckling slips on a banana peel -> the last peel becomes a slide that carries the cake home', '3 > 8 | The blue candle gets bent -> the bent candle lights up the whole yard'] : []),
    'GAGS:', ...Array.from({ length: chapters }, (_, i) => `${i + 1} | The frog wants the cherry -> he ties a garden hose to the stone table -> the hose squirts the goose instead -> the goose chases both friends round the pond -> the duckling squeaks and the goose freezes (variation ${i + 1})`),
    'CHAPTERS:', ...Array.from({ length: chapters }, (_, i) => `${i + 1} | Chapter ${i + 1} | ${per + (i < rest ? 1 : 0)} | a new funny situation ${i + 1} | daytime | Sunny garden corner ${places ? i + 1 : 0}: a wooden fence at the left, a pond at the right, a stone table in the middle${arcs ? ' | ' + arcOfIndex(i, chapters) : ''}`),
    'MSDONEabc123'
  ].join('\n');
}
function bibleTextVi(total, chapters, { spine = true, arcs = true, kind = 'cà khịa', cast = 5, places = true } = {}) {
  const per = Math.floor(total / chapters), rest = total - per * chapters;
  return [
    'TIÊU ĐỀ: Vịt con và ếch tinh nghịch', 'Ý TƯỞNG: Vịt con vụng về và ếch tinh nghịch tranh nhau chiếc bánh khổng lồ giữa sân vườn, mỗi mưu mẹo đều quay lại phá chính họ.',
    'NHÂN VẬT:', `1 | chính | vịt con vụng về, tốt bụng | ${duck}`, `2 | đối thủ | ếch tinh nghịch, láu cá | ${frog}`, ...(cast >= 5 ? [`3 | bị chọc | ngỗng to cáu kỉnh | ${goose}`, `4 | bị chọc | cáo xảo quyệt | ${fox}`, `5 | bạn đồng hành | rùa già chậm chạp | ${turtle}`] : []),
    'BỐI CẢNH: A sunny storybook garden with a wooden fence, a round pond with lily pads, a stone table in the middle and big flowers, warm saturated colors.',
    'ẢNH BÌA: the duckling and the frog pulling a giant cake in opposite directions on the stone table',
    ...(spine ? [
      `KIỂU TRUYỆN: ${kind}`,
      'KHÁT VỌNG: Vịt con muốn giữ chiếc bánh sinh nhật cuối cùng để chia cho các bạn, vì hôm nay là sinh nhật của bà vịt.',
      'ĐIỂM YẾU: Vịt hay vội vàng và ếch thì không chịu thua ai.',
      'VẬT BIỂU TƯỢNG: a round cake with pink cream and a single red cherry on top, a small blue candle stuck in the middle',
      'GAG CHẠY XUYÊN SUỐT: the duckling keeps squeaking a tiny rubber squeak whenever she is nervous, and at the very end the squeak saves the cake from the goose.',
      'THÔNG ĐIỆP: Chia nhau còn lại nhiều hơn giành nhau được.'
    ] : []),
    'CỐT TRUYỆN: Hai bạn cùng thấy chiếc bánh. Mỗi lần ếch bày kế, vịt vô tình phá hỏng, rồi đến lượt vịt, cuối cùng chiếc bánh rơi xuống ao và hai bạn chia nhau ăn bánh vụn.',
    ...(spine ? ['GIEO-GẶT:', '1 > 7 | Ếch khoe quả cherry đỏ trên bánh → ở cuối chính quả cherry đó được ếch nhường lại cho vịt', '2 > 8 | Vịt vấp vỏ chuối → vỏ chuối cuối cùng làm ván trượt đưa bánh về nhà', '3 > 8 | Chiếc nến xanh bị bẻ cong → nến cong thắp sáng cả sân'] : []),
    'GAG:', ...Array.from({ length: chapters }, (_, i) => `${i + 1} | Ếch muốn quả cherry -> buộc vòi nước vào bàn đá -> vòi phun trúng ngỗng -> ngỗng rượt hai bạn quanh ao -> vịt kêu chít và ngỗng đứng khựng lại (biến tấu ${i + 1})`),
    'CHƯƠNG:', ...Array.from({ length: chapters }, (_, i) => `${i + 1} | Chương ${i + 1} | ${per + (i < rest ? 1 : 0)} | tình huống hài mới ${i + 1} | ban ngày | Sunny garden corner ${places ? i + 1 : 0}: a wooden fence at the left, a pond at the right, a stone table in the middle${arcs ? ' | ' + arcOfIndex(i, chapters, 'vi') : ''}`),
    'MSDONEabc123'
  ].join('\n');
}
// Cảnh chia hết cho 7 là QUANG CẢNH không nhân vật.
const wide = n => n % 7 === 0;
const LAUGHS = ['REVERSAL', 'DOMINO', 'ESCALATE', 'MISDIRECT', 'SCALE', 'LITERAL', 'DEADPAN', 'CALLBACK', 'KARMA'];
function sceneText(n, { omit = false, lang = 'en' } = {}) {
  if (omit) return '';
  const fresh = n === 1 || n % 4 === 1 || wide(n);
  const vi = lang === 'vi';
  const kind = wide(n) ? (vi ? 'QUANG CẢNH' : 'WIDE') : n % 3 === 0 ? 'GAG' : n % 2 === 0 ? (vi ? 'RƯỢT' : 'CHASE') : 'SETUP';
  return [
    vi ? `CẢNH ${n}` : `SCENE ${n}`, vi ? (fresh ? 'NỐI: MỚI' : 'NỐI: TIẾP') : (fresh ? 'JOIN: NEW' : 'JOIN: CONTINUE'), `${vi ? 'LOẠI' : 'TYPE'}: ${kind}`, vi ? (wide(n) ? 'NV: KHÔNG' : 'NV: 1,2') : (wide(n) ? 'CAST: NONE' : 'CAST: 1,2'),
    `${vi ? 'LÝ DO' : 'BECAUSE'}: ${n === 1 ? 'OPENING' : `Because the previous scene ended with the duckling dazed on the grass and the frog dangling from the fence, scene ${n} begins right there.`}`,
    `${vi ? 'TRÒ HÀI' : 'LAUGH'}: ${wide(n) ? 'NONE' : `${LAUGHS[n % LAUGHS.length]} | The duckling's squeaky shoe launches the frog into a flower pot while the goose watches with a deadpan stare (joke ${n}).`}`,
    fresh ? `${vi ? 'KHUNG' : 'FRAME'}: Wide shot of the sunny garden, the duckling stands near the stone table while the frog hides behind a flower pot, bright warm light.` : '',
    `${vi ? 'HÀNH ĐỘNG' : 'ACTION'}: Medium tracking shot number ${n}. 0-3s the duckling waddles toward the cake; 3-5s the frog springs out and bonks into a flower pot; 5-8s both slide across the grass in a cloud of petals.`,
    `${vi ? 'CUỐI' : 'END'}: End state of scene ${n}: the duckling sits dazed on the grass with petals on its head while the frog dangles from the fence, both looking at the camera.`,
    `${vi ? 'ÂM THANH' : 'SOUND'}: boing spring, flower pot bonk, duck squeak and a frog gulp`, `${vi ? 'HIỆU ỨNG' : 'FX'}: 1.5:boing, 3.2:bonk, ${n % 3 === 0 ? '5.5:fail, ' : ''}6.8:laugh, 7.2:giggle`,
    vi ? `Ý: Cảnh ${n}: vịt và ếch lại hơn thua nhau một vòng, vịt ấm ức nhưng chưa bỏ cuộc.` : `POINT: Scene ${n}: the duckling and the frog trade another round of pranks, the duckling seethes but does not give up.`, ''
  ].filter(x => x !== '').join('\n');
}

function fakeToonMuse({ total = 60, chapters = 8, drop = () => false, mutate = (n, attempt, text) => text, bible = {}, lang = 'en' } = {}) {
  const log = { bible: 0, chapter: [], instructions: [] };
  const attemptOf = new Map();
  const ask = async (muse, instruction) => {
    log.instructions.push(instruction);
    if (!instruction.includes('FILM DOSSIER (final)')) { log.bible++; return bibleText(total, chapters, { lang, ...bible }); }
    const [, a, b] = /Now write scenes (\d+)-(\d+)/.exec(instruction).map(Number);
    log.chapter.push([a, b]);
    const out = [];
    for (let n = a; n <= b; n++) { const attempt = (attemptOf.get(n) || 0) + 1; attemptOf.set(n, attempt); out.push(mutate(n, attempt, sceneText(n, { omit: drop(n, attempt), lang }))); }
    return out.filter(Boolean).join('\n\n') + '\nMSDONEabc123';
  };
  return { ask, log };
}

module.exports = { bibleText, bibleTextVi, sceneText, wide, fakeToonMuse, duck, frog };
