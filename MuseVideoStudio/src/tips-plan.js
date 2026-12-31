// Tab «Video mẹo», chế độ «Muse tự nghĩ»: Muse nghĩ các mẹo thợ mộc (tiếng Anh), app dựng thành cảnh 3D.
// Hai bước nhỏ, mỗi bước soát kỹ và hỏi lại nếu lỗi:
//   1. dàn ý: tên video, N mẹo (tiêu đề, chữ to cho Short, ý chính), câu mở đầu, câu kết, chữ đăng YouTube, lệnh vẽ ảnh bìa;
//   2. chi tiết từng lượt 2 mẹo: tấm gỗ (dài, rộng, dày, loại gỗ) và từng bước làm, mỗi bước có lời đọc và các thao tác
//      trong bộ thao tác cố định của bộ vẽ (tipgen.py): đo, kẻ, đánh X, cưa, chấm, khoan, bắt vít, đóng đinh, keo, ráp, kẹp, chà nhám, ghi chú, check xanh.
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.TipsPlan = factory();
}(typeof self !== 'undefined' ? self : this, function () {
  'use strict';
  const BATCH = 2;
  const MIN_TIPS = 6, MAX_TIPS = 10, DEF_TIPS = 10, AVOID_MAX = 200;
  const OPS = ['measure', 'line', 'x', 'cut', 'dot', 'drill', 'screw', 'nail', 'glue', 'join', 'clamp', 'sand', 'note', 'check', 'fitting', 'strip', 'tape', 'paint', 'peel', 'spray', 'sprinkle', 'scrub', 'wipe', 'dig', 'seed', 'cover', 'plant', 'water', 'mulch', 'tighten', 'gauge'];
  const WOODS = ['pine', 'oak', 'walnut', 'maple', 'teak', 'cherry'];
  const NUM = ['zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten'];
  const CAP = s => s.charAt(0).toUpperCase() + s.slice(1);
  const CREDIT = 'Hand model: "Male Hand" by Lassi Kaukonen, CC BY 4.0.';
  const PIPES = ['pvc', 'pvc_grey', 'pvc_blue'];
  const SURFACES = ['counter_white', 'stove_glass', 'stainless', 'tile_white', 'granite_grey'];
  const STAINS = ['grease', 'coffee', 'rust', 'limescale', 'dirt'];
  const PAINTS = ['paint_white', 'paint_navy', 'paint_sage', 'paint_terracotta', 'paint_yellow', 'paint_black'];
  const WIRES = ['wire_red', 'wire_blue', 'wire_black', 'wire_brown', 'wire_green', 'wire_grey'];
  // Mỗi thể loại: chữ trong lời dặn Muse, loại phôi (board = tấm gỗ, pipe = ống tròn) và các thao tác bộ vẽ dựng được.
  const GENRES = {
    woodworking: { label: 'Mộc (woodworking)', en: 'woodworking', noun: 'WOODWORKING', piece: 'board', tag: '#woodworking', ops: null },
    trim: { label: 'Mộc: ốp nẹp góc (trim)', en: 'woodworking', noun: 'WOODWORKING', piece: 'fit', tag: '#woodworking',
      ops: ['measure', 'mark', 'cut', 'fit', 'fix', 'check'] },
    plumbing: { label: 'Nước (plumbing)', en: 'plumbing (PVC pipe)', noun: 'PLUMBING', piece: 'pipe', tag: '#plumbing', cases: ['trap', 'toilet', 'shower', 'tap'],
      ops: ['measure', 'line', 'x', 'cut', 'sand', 'glue', 'fitting', 'join', 'dot', 'note', 'check'] },
    electrical: { label: 'Điện (electrical)', en: 'electrical wiring', noun: 'WIRING', piece: 'cable', tag: '#electrical', cases: ['socket', 'light', 'plug', 'lamp'],
      ops: ['measure', 'line', 'x', 'cut', 'strip', 'fitting', 'dot', 'note', 'check'] },
    painting: { label: 'Sơn (painting)', en: 'painting', noun: 'PAINTING', piece: 'panel', tag: '#painting',
      ops: ['measure', 'line', 'dot', 'sand', 'tape', 'paint', 'peel', 'note', 'check'] },
    cleaning: { label: 'Bếp và dọn nhà (cleaning)', en: 'kitchen cleaning', noun: 'CLEANING', piece: 'surface', tag: '#cleaninghacks',
      ops: ['sprinkle', 'spray', 'scrub', 'wipe', 'dot', 'note', 'check'] },
    gardening: { label: 'Làm vườn (gardening)', en: 'gardening', noun: 'GARDEN', piece: 'bed', tag: '#gardening',
      ops: ['measure', 'line', 'dot', 'dig', 'seed', 'cover', 'plant', 'water', 'mulch', 'note', 'check'] },
    motorbike: { label: 'Xe máy (motorbike)', en: 'motorbike maintenance', noun: 'MOTORBIKE', piece: 'part', tag: '#motorcycle',
      ops: ['measure', 'dot', 'tighten', 'gauge', 'spray', 'scrub', 'wipe', 'note', 'check'] }
  };
  // Ca sửa: bộ vẽ dựng sẵn từng việc từ chỗ hỏng đến khi xong (engine/repairs*.py) nên Muse chỉ viết lời.
  // steps: [chữ trên màn hình, cảnh đang chiếu]; khóa s1, s2… phải khớp repairs.py.
  const REPAIRS = {
    tile: { vi: 'lát lại sàn gạch vỡ', tools: ['Trowel', 'Spacers', 'Mallet', 'Tile cutter', 'Grout'],
      intro: 'sàn cũ nứt vỡ, gạch bong', result: 'sàn mới ca-rô bóng loáng', steps: [
        ['Find the centre', 'kẻ hai đường phấn vuông góc qua giữa phòng, lát từ tâm ra'],
        ['Spread the adhesive', 'bả keo bằng bay răng cưa cho gợn đều'],
        ['Set tiles and spacers', 'đặt từng viên gạch, kê ke chữ thập cho ron đều'],
        ['Tap them level', 'gõ búa cao su cho phẳng, đặt thước thủy kiểm tra'],
        ['Score and snap', 'bàn cắt gạch: rạch một đường rồi bẻ, ghép miếng vào mép'],
        ['Grout the joints', 'bàn chà cao su ép vữa vào mọi mạch, kéo chéo'],
        ['Wipe off the haze', 'mút ẩm lau màng vữa trên mặt gạch']] },
    tap: { vi: 'sửa vòi nước rỉ giọt', tools: ['Screwdriver', 'Wrench', 'New washer', 'Towel'],
      intro: 'vòi đóng rồi mà vẫn rỉ giọt', result: 'mở van, nước chảy mạnh; khóa vòi, không còn giọt nào', steps: [
        ['Shut off the water', 'khóa van đỏ gắn TRÊN TƯỜNG cạnh vòi (lời đọc nói «on the wall», không nói dưới vòi)'],
        ['Pry off the cap', 'cạy nắp đỏ trên tay vặn bằng tua vít dẹt'],
        ['Remove the handle', 'tháo vít, nhấc tay vặn ra'],
        ['Pull the cartridge', 'cờ lê vặn đai ốc, rút lõi van ra'],
        ['Swap the washer', 'cận cảnh gioăng cũ chai nứt, thay gioăng đỏ mới'],
        ['Put it back together', 'ráp lại lõi van, đai ốc, tay vặn, vít và nắp']] },
    light: { vi: 'thay công tắc đèn hỏng', tools: ['Tester', 'Screwdriver', 'Wire stripper', 'New switch'],
      intro: 'phòng tối, công tắc nứt đang tóe lửa', result: 'bật lại cầu dao, bấm công tắc, đèn sáng', steps: [
        ['Breaker off first', 'mở tủ điện, gạt cầu dao nhánh đèn xuống OFF'],
        ['Test: no power', 'bút thử điện kiểm tra công tắc đã mất điện'],
        ['Old switch out', 'tháo vít, kéo công tắc cũ ra'],
        ['Strip the wires', 'tuốt khoảng 1 cm vỏ mỗi dây'],
        ['Connect the wires', 'dây pha vào COM, dây ra đèn vào L1, dây tiếp địa vào chân Earth'],
        ['Fit the new switch', 'ép công tắc mới vào hộp, bắt hai vít']] },
    trap: { vi: 'thông chậu rửa bị tắc (tháo ống xi phông)', tools: ['Bucket', 'Gloves', 'Wire hook', 'Brush', 'New seal'],
      intro: 'chậu rửa đầy nước bẩn không thoát, rác kẹt trong ống xi phông', result: 'mở vòi, nước thoát nhanh, khớp nối không rỉ', steps: [
        ['Bucket underneath', 'đặt xô hứng dưới ống xi phông'],
        ['Loosen the nuts', 'vặn lỏng hai đai ốc nhựa bằng tay'],
        ['Drop the trap', 'tháo đoạn ống chữ U xuống, nước bẩn đổ vào xô'],
        ['Hook out the clog', 'dùng móc dây kéo búi rác ra'],
        ['Brush and new seal', 'chà sạch trong ống, thay gioăng cao su mới'],
        ['Refit hand tight', 'lắp ống lại, siết đai ốc bằng tay, không quá chặt']] },
    shower: { vi: 'thông vòi sen nghẹt cặn vôi', tools: ['White vinegar', 'Bowl', 'Toothbrush', 'Toothpick', 'PTFE tape'],
      intro: 'vòi sen phun yếu, tia xiên lung tung vì cặn vôi bít lỗ', result: 'lắp lại, mở nước, tia phun đều và mạnh', steps: [
        ['Unscrew the head', 'vặn đầu vòi sen ra khỏi cần'],
        ['Soak in vinegar', 'ngâm đầu vòi trong bát giấm trắng 30 đến 60 phút'],
        ['Scrub with a brush', 'lấy bàn chải đánh răng chà mặt lỗ'],
        ['Clear each hole', 'dùng tăm chọc từng lỗ còn bít'],
        ['Tape the thread', 'quấn băng tan quanh ren theo chiều vặn'],
        ['Screw it back on', 'vặn đầu vòi sen lại']] },
    toilet: { vi: 'sửa bồn cầu chảy nước mãi (thay van xả)', tools: ['New flapper', 'Gloves', 'Cloth'],
      intro: 'nước rỉ suốt từ két xuống bồn, tốn nước', result: 'xả thử, két đầy rồi tắt hẳn, không còn tiếng chảy', steps: [
        ['Close the valve', 'khóa van cấp nước dưới két'],
        ['Lift off the lid', 'nhấc nắp két đặt sang một bên'],
        ['Flush it empty', 'nhấn gạt xả cho két cạn'],
        ['Unhook the old flapper', 'tháo nắp đậy đáy két cũ đã nứt khỏi xích'],
        ['Fit the new flapper', 'lắp nắp đậy mới, chừa xích hơi chùng'],
        ['Refill and check', 'mở van lại, chỉnh mức nước thấp hơn ống tràn']] },
    socket: { vi: 'thay ổ cắm bị cháy', tools: ['Tester', 'Screwdriver', 'Wire stripper', 'New socket'],
      intro: 'ổ cắm trên tường cháy đen, nứt, nguy hiểm', result: 'bật lại cầu dao, cắm đèn bàn vào, đèn sáng', steps: [
        ['Breaker off first', 'mở tủ điện, gạt cầu dao nhánh ổ cắm xuống OFF'],
        ['Test: no power', 'bút thử điện kiểm tra ổ cắm đã mất điện'],
        ['Old socket out', 'tháo vít, kéo ổ cắm cháy ra'],
        ['Cut off burnt ends', 'cắt bỏ đầu dây cháy đen rồi tuốt đầu mới'],
        ['L, N and Earth', 'dây nâu vào L, dây xanh dương vào N, dây xanh lá vào tiếp địa; siết chặt'],
        ['Fit the new socket', 'ép ổ cắm mới vào hộp, bắt vít']] },
    plug: { vi: 'thay phích cắm bị vỡ', tools: ['Screwdriver', 'Wire stripper', 'Cutters', 'New plug'],
      intro: 'phích cắm nứt, quấn băng dính, dây lòi ra và tóe lửa', result: 'cắm phích mới, đèn sáng, dây được kẹp chắc', steps: [
        ['Unplug it first', 'rút phích khỏi ổ'],
        ['Cut off the old plug', 'kìm cắt bỏ phích cũ'],
        ['Strip the outer sleeve', 'tuốt lớp vỏ ngoài của dây, không đứt ruột'],
        ['Strip each core', 'tuốt đầu ba lõi nâu, xanh dương, xanh lá'],
        ['Wire the new plug', 'nâu vào L, xanh dương vào N, xanh lá vào tiếp địa; siết vít'],
        ['Clamp and close', 'bắt kẹp giữ dây, đậy nắp phích']] },
    lamp: { vi: 'sửa đèn tường chập chờn (thay đế đèn)', tools: ['Screwdriver', 'Lever connectors', 'New light base'],
      intro: 'đèn tường nhấp nháy vì cầu đấu bên trong bị cháy', result: 'bật lại điện, đèn sáng ổn định', steps: [
        ['Breaker off first', 'gạt cầu dao đèn xuống OFF'],
        ['Shade and bulb off', 'tháo chao đèn và bóng'],
        ['Unscrew the base', 'tháo vít, kéo đế đèn ra khỏi tường'],
        ['Release the old block', 'tháo dây khỏi cầu đấu cũ đã cháy'],
        ['Lever connectors', 'cắm từng dây L, N, tiếp địa vào cút bấm mới, gạt cần xuống'],
        ['Fit the new light', 'bắt đế đèn mới, lắp bóng và chao']] }
  };
  const REPAIR_KEYS = Object.keys(REPAIRS);
  const CASE_SLOTS = [1, 2, 5, 6];   // số mục dành cho ca sửa: trùng đúng lượt viết 2 mẹo (1–2, 5–6)
  // Chỗ lắp ống thật (engine/places.py): mở đầu khớp nối đang rò, cuối cùng lắp xong và mở nước.
  const PLACES = { bathroom: 'nhà vệ sinh (ống cấp nước lên chậu rửa, cạnh bồn cầu)', kitchen: 'gầm bồn rửa bát trong bếp', garden: 'vòi nước ngoài vườn, hứng vào xô' };
  const PLACE_KEYS = Object.keys(PLACES);
  // Mộc kiểu clip mẫu: chỗ vướng thật, bộ vẽ tự tính đường vát và chỗ ráp từng miếng.
  const FIT_SHAPES = {
    niche: 'hốc lõm vào tường (a = rộng miệng hốc, b = sâu): nẹp đi vào hốc và ra, 4 mối vát 45°',
    box: 'hộp ốp ống / cột lồi ra khỏi tường (a = rộng mặt trước, b = nhô ra): nẹp ôm quanh hộp, 4 mối vát 45°',
    step: 'tường lùi một bậc (b = sâu bậc): nẹp rẽ hai lần, 2 mối vát 45°',
    corner_in: 'góc trong vuông của phòng: 1 mối vát 45°',
    corner_out: 'góc ngoài (góc lồi) vuông: 1 mối vát 45°',
    angle: 'góc trong KHÔNG vuông (angle = góc trong phòng, 60–160 độ): mối vát bằng nửa góc rẽ, không cần thước đo góc',
    gap: 'khe hở tam giác ở góc sàn khi lát ván chéo (angle = góc lát ván 25–65 độ, a = khe rộng bao nhiêu từ góc): đặt ván lên, kẻ theo mép tường, cắt, thả vào khe'
  };
  const FIT_WOODS = ['cherry', 'pine', 'oak', 'walnut', 'maple', 'teak'];
  const genreOf = g => (GENRES[g] ? g : 'woodworking');
  const NOT_WOOD = ['tighten', 'gauge', 'fitting', 'strip', 'tape', 'paint', 'peel', 'spray', 'sprinkle', 'scrub', 'wipe', 'dig', 'seed', 'cover', 'plant', 'water', 'mulch'];
  const opsOf = g => GENRES[genreOf(g)].ops || OPS.filter(o => !NOT_WOOD.includes(o));

  const flat = v => String(v == null ? '' : v).replace(/\s+/g, ' ').trim();
  const num = (v, d = 0) => { const n = Number(v); return Number.isFinite(n) ? n : d; };
  const words = s => flat(s).split(' ').filter(Boolean).length;
  const fixable = (message, fix) => Object.assign(Error(message), { fixable: true, fix });
  const clampN = (v, a, b) => Math.min(b, Math.max(a, v));

  function options(input = {}) {
    const genre = GENRES[input.genre] ? input.genre : 'woodworking';
    const count = clampN(Math.round(num(input.count, DEF_TIPS)) || DEF_TIPS, MIN_TIPS, MAX_TIPS);
    return { genre, count, topic: flat(input.topic).slice(0, 200),
      units: input.units === 'in' ? 'in' : 'cm', avoid: texts(input.avoid).slice(-AVOID_MAX),
      usedCases: texts(input.usedCases).filter(k => REPAIRS[k]), past: texts(input.past).slice(-8), round: Math.max(0, Math.round(num(input.round, 0))) };
  }
  const texts = v => (Array.isArray(v) ? v : []).map(flat).filter(Boolean);

  // Mỗi video phải khác video trước (YouTube không trả tiền cho video lặp khuôn):
  // ca sửa dựng sẵn chỉ dùng một lần, mỗi video tối đa 2 ca (đủ một lượt viết mẹo 1–2); hết ca thì toàn mẹo mới.
  function freshCases(config) {
    const left = (GENRES[config.genre].cases || []).filter(k => !config.usedCases.includes(k));
    return left.length >= BATCH ? left.slice(0, BATCH) : [];
  }
  // Hai tên mẹo coi là một chiêu khi chung từ 2 từ gốc trở lên, chiếm ít nhất 2/3 tên ngắn hơn.
  const FILLER = new Set('a an the and or of to for your with on in at is it its how trick tricks tip tips fix fixes'.split(' '));
  const stems = t => new Set((flat(t).toLowerCase().match(/[a-z0-9]+/g) || []).filter(w => !FILLER.has(w)).map(w => w.replace(/s$/, '').slice(0, 5)));
  function sameTrick(a, b) {
    const x = stems(a), y = stems(b);
    if (!x.size || !y.size) return false;
    const shared = [...x].filter(w => y.has(w)).length, small = Math.min(x.size, y.size);
    return (shared === x.size && x.size === y.size) || (shared >= 2 && shared * 3 >= small * 2);
  }
  // Góc nhìn đổi theo từng video cùng thể loại.
  const ANGLES = ['lỗi người mới hay mắc và cách tránh', 'đo và đánh dấu sao cho không bao giờ sai', 'làm một mình không cần người phụ',
    'cứu chữa khi đã lỡ làm sai', 'làm cho bền, vài năm không phải làm lại', 'chỉ dùng đồ có sẵn trong nhà thay dụng cụ đắt tiền',
    'tiết kiệm vật liệu, tận dụng đồ thừa', 'hoàn thiện cho đẹp như thợ lâu năm'];

  const DONE_LINE = /^\W*MSDONE[0-9a-f]+\W*$/i;
  const tail = marker => marker ? ['(dòng cuối cùng của trả lời chỉ gồm đúng một từ: MSDONE' + marker + ')'] : [];
  function extractJson(reply) {
    let text = String(reply || '').normalize('NFC').split(/\r?\n/).filter(l => !DONE_LINE.test(l) && !/^\W*MSEND[0-9a-f]+\W*$/i.test(l)).join('\n');
    text = text.replace(/```(?:json)?/gi, '').replace(/[“”]/g, '"').replace(/[‘’]/g, "'");
    const open = text.indexOf('{');
    if (open < 0) throw fixable('Muse chưa trả về khối JSON.', 'Trả lời DUY NHẤT một khối JSON đúng khuôn, bắt đầu bằng { và kết thúc bằng }.');
    let depth = 0, inString = false, escaped = false, end = -1;
    for (let i = open; i < text.length; i++) {
      const ch = text[i];
      if (inString) { if (escaped) escaped = false; else if (ch === '\\') escaped = true; else if (ch === '"') inString = false; continue; }
      if (ch === '"') inString = true; else if (ch === '{') depth++; else if (ch === '}') { depth--; if (!depth) { end = i; break; } }
    }
    const body = text.slice(open, end < 0 ? undefined : end + 1).replace(/,\s*([}\]])/g, '$1');
    try { return JSON.parse(body); }
    catch (e) { throw fixable('JSON của Muse bị hỏng: ' + e.message, 'Khối JSON lần trước bị lỗi cú pháp (' + e.message + '). Viết lại ĐỦ, đúng cú pháp JSON.'); }
  }

  const finish = lines => lines.filter((line, i, all) => line !== '' || (i > 0 && all[i - 1] !== '' && i < all.length - 1)).join('\n');

  function buildOutlineInstruction(config, { marker = '', fix = '' } = {}) {
    const g = GENRES[config.genre], n = config.count, u = config.units === 'in' ? 'inches' : 'centimeters';
    const extraField = g.piece === 'pipe' ? '"place":"bathroom|kitchen|garden",' : '';
    const cases = freshCases(config);
    return finish([
      ...(g.piece === 'part' ? [
        `Bạn là biên kịch của một kênh YouTube tiếng Anh chuyên video MẸO ${g.noun} dạng 3D (chi tiết xe máy tháo ra đặt trên thảm cao su: đoạn xích, đĩa phanh có bulông, bugi; bàn tay chà bàn chải cước, xịt dầu xích, siết bulông bằng cờ lê và đánh dấu sơn, đo khe bugi bằng thước lá, lau bằng khăn, có check xanh khi xong).`,
        `Hãy nghĩ ${n} mẹo bảo dưỡng xe máy THẬT SỰ HỮU ÍCH, an toàn, người xem làm theo được ngay ở nhà (vệ sinh và tra dầu xích đúng cách, siết bulông đĩa phanh theo hình sao, đánh dấu bulông đã siết, đo và chỉnh khe hở bugi, làm sạch đầu bugi, không để dầu dính đĩa phanh…). Không bịa số liệu: chỉ nói khe hở hay lực siết theo sách hướng dẫn của xe nếu không chắc. Chỉ một thể loại: bảo dưỡng xe máy.`,
        `Mỗi mẹo phải làm được CHỈ với 1–3 chi tiết đặt trên thảm (đoạn xích, đĩa phanh 6 bulông, bugi) và các thao tác: đo, chấm điểm, siết bulông bằng cờ lê, đo khe bugi bằng thước lá, xịt (dầu xích hoặc dung dịch vệ sinh), chà bằng bàn chải cước, lau bằng khăn, ghi chú. Đơn vị đo: ${u}.`] : g.piece === 'bed' ? [
        `Bạn là biên kịch của một kênh YouTube tiếng Anh chuyên video MẸO ${g.noun} dạng 3D (luống đất khung gỗ, bàn tay đo khoảng cách, đào lỗ bằng bay, gieo hạt, trồng cây con, lấp đất, tưới gốc, phủ gốc, có check xanh khi xong).`,
        `Hãy nghĩ ${n} mẹo làm vườn THẬT SỰ HỮU ÍCH, đúng kỹ thuật, người xem làm theo được ngay (khoảng cách trồng, độ sâu gieo hạt, trồng cà chua sâu, tưới gốc không tưới lá, phủ gốc giữ ẩm, gieo hạt theo hàng, trồng củ đúng chiều…). Không bịa số liệu sai. Chỉ một thể loại: làm vườn.`,
        `Mỗi mẹo phải làm được CHỈ với 1–2 luống đất hình chữ nhật có khung gỗ và các thao tác: đo bằng thước dây, kẻ hàng, chấm điểm, đào lỗ, gieo hạt, lấp đất, trồng cây con (cây con, cà chua, hoa, rau thơm, củ), tưới gốc, phủ gốc, ghi chú. Đơn vị đo: ${u}.`] : g.piece === 'surface' ? [
        `Bạn là biên kịch của một kênh YouTube tiếng Anh chuyên video MẸO ${g.noun} dạng 3D (mặt bếp / bếp kính / bồn inox / gạch men có vết bẩn thật, bàn tay rắc baking soda, xịt bình xịt, chà bằng miếng bọt biển, lau bằng khăn, vết bẩn biến mất, có check xanh khi xong).`,
        `Hãy nghĩ ${n} mẹo vệ sinh bếp và nhà THẬT SỰ HỮU ÍCH, an toàn, người xem làm theo được ngay với đồ có sẵn (baking soda, giấm trắng, nước rửa chén, chanh…): dầu mỡ bếp kính, vết cà phê, vết gỉ inox, cặn vôi gạch men, chà mặt nhẹ không trầy… Không trộn hóa chất nguy hiểm (không trộn javel với giấm hay amoniac), không bịa số liệu. Chỉ một thể loại: vệ sinh bếp và nhà.`,
        `Mỗi mẹo phải làm được CHỈ với 1–2 mặt phẳng nằm trên thảm (mặt bếp trắng, bếp kính đen, tấm inox, gạch men trắng, đá granite xám) có sẵn vết bẩn, và các thao tác: rắc bột, xịt dung dịch, chà tròn bằng miếng bọt biển, lau sạch bằng khăn, chấm điểm, ghi chú. Đơn vị đo: ${u}.`] : g.piece === 'panel' ? [
        `Bạn là biên kịch của một kênh YouTube tiếng Anh chuyên video MẸO ${g.noun} dạng 3D (bàn tay cầm bút đo và kẻ vạch, dán băng dính giấy, cầm cọ quét sơn từng đường, bóc băng ra đường ranh sắc nét, có check xanh khi xong).`,
        `Hãy nghĩ ${n} mẹo sơn THẬT SỰ HỮU ÍCH, đúng kỹ thuật, người xem làm theo được ngay (đường ranh hai màu sắc nét, chống sơn lem dưới băng dính, bóc băng lúc sơn còn ướt, chà nhám trước khi sơn, quét theo một chiều, sơn sọc, viền khung, khoảng hở đều…). Không mẹo nguy hiểm, không bịa số liệu sai. Chỉ một thể loại: sơn.`,
        `Mỗi mẹo phải làm được CHỈ với 1–2 tấm ván phẳng (MDF hoặc gỗ) nằm trên thảm cắt và các thao tác: đo bằng thước dây, kẻ vạch, chấm điểm, chà nhám, dán băng dính giấy thẳng, quét sơn một vùng chữ nhật (sơn đè lên băng thì phần dưới băng vẫn sạch), bóc băng, ghi chú. Đơn vị đo: ${u}.`] : g.piece === 'cable' ? [
        `Bạn là biên kịch của một kênh YouTube tiếng Anh chuyên video MẸO ${g.noun} dạng 3D (bàn tay cầm bút đo và đánh dấu trên dây điện, cắt dây, tuốt vỏ thấy lõi đồng, lắp cút nối, có check xanh khi xong).`,
        `Hãy nghĩ ${n} mẹo nối dây điện THẬT SỰ HỮU ÍCH và AN TOÀN, làm trên bàn với dây đã rút khỏi nguồn (đo đúng độ dài tuốt vỏ, không để lộ đồng ngoài cút, cắt dây gọn, chọn cút bấm / chụp xoắn / ống co nhiệt, đánh dấu dây…). Lời đọc luôn nhắc ngắt điện trước khi làm. Không mẹo làm điện đang có điện, không tủ điện, không bịa số liệu. Chỉ một thể loại: nối dây điện.`,
        'Gợi ý kỹ thuật thợ điện thật (chỉ dùng cái chưa làm, nên nghĩ thêm kỹ thuật thật khác): tuốt đúng độ dài ghi trên cút; chọn đúng khấc kìm tuốt theo cỡ dây để không khía đứt lõi; luồn ống co nhiệt vào dây TRƯỚC khi nối; nối xong kéo thử từng sợi; chừa dây dư trong hộp để sau này đấu lại; dán nhãn dây trước khi tháo; so le các mối nối trong cáp nhiều lõi cho khỏi phồng một cục; bấm đầu cốt cho dây nhiều sợi; chừa vòng võng cho nước không theo dây vào hộp; nối dây chờ (pigtail) thay vì nhét hai dây vào một chân.',
        `Mỗi mẹo phải làm được CHỈ với 1–3 đoạn dây điện bọc nhựa nằm trên thảm cắt và các thao tác: đo dọc dây, đánh dấu vòng quanh dây, đánh X phần bỏ, cắt dây, tuốt vỏ ở đầu dây, lắp cút bấm / chụp xoắn / ống co nhiệt vào đầu dây, chấm điểm, ghi chú. Đơn vị đo: ${u}.`] : g.piece === 'pipe' ? [
        `Bạn là biên kịch của một kênh YouTube tiếng Anh chuyên video MẸO ${g.noun} dạng 3D (bàn tay cầm bút đo và vạch quanh ống nhựa, đánh X phần bỏ, cưa ống, chà bavia, quét keo, lắp cút nối, có check xanh khi xong).`,
        `Hãy nghĩ ${n} mẹo ống nước nhựa PVC THẬT SỰ HỮU ÍCH, đúng kỹ thuật, người xem làm theo được ngay (cắt ống vuông, đo độ sâu lồng vào cút, vạch dấu thẳng hàng trước khi dán keo, lót keo đúng cách, chà bavia, nối thẳng, co 90°, tê…). Không mẹo nguy hiểm, không bịa số liệu sai. Chỉ một thể loại: ống nước PVC.`,
        'Gợi ý kỹ thuật thợ ống nước thật (chỉ dùng cái chưa làm, nên nghĩ thêm kỹ thuật thật khác): quấn một tờ giấy quanh ống cho hai mép trùng nhau để kẻ đường cắt vuông; đo cộng cả phần ống lồng vào cút; ráp thử khô rồi kẻ một vạch qua ống và cút để dán đúng hướng; chà bavia cả trong lẫn ngoài đầu ống; quét primer rồi keo cả đầu ống và lòng cút; đẩy vào, xoay một phần tư vòng và giữ khoảng 30 giây cho ống không trôi ra; ráp thử cả cụm trước khi dán; đo tâm đến tâm rồi trừ phần cút; vạch độ lồng lên ống để biết đã đẩy hết cỡ; thay đoạn nứt bằng hai cút nối; thêm nhánh tê; dùng hai co 45° thay một co 90° cho đường thoát; đặt độ dốc đường thoát khoảng 2 cm mỗi mét; chừa đoạn ống đủ dài để sau còn sửa.',
        'MỖI MẸO ỐNG LÀ MỘT CHIÊU KHÁC HẲN NHAU, tên mẹo nói đúng chiêu đó. Không viết hai mẹo cùng một chiêu, không đổi vài chữ để viết lại chiêu đã làm.',
        `Mỗi mẹo phải làm được CHỈ với 1–3 đoạn ống nhựa PVC tròn nằm trên thảm cắt và các thao tác: đo dọc ống bằng thước dây, vạch quanh ống, đánh X phần bỏ, cưa ống vuông, chà bavia, quét lót/keo quanh đầu ống, lắp cút nối thẳng / co 90° / tê vào đầu ống, nối hai ống, chấm điểm, ghi chú. Đơn vị đo: ${u}.`] : g.piece === 'fit' ? [
        `Bạn là biên kịch của một kênh YouTube tiếng Anh chuyên video MẸO ${g.noun} dạng 3D nhìn từ trên xuống: mỗi mẹo mở đầu bằng một CHỖ VƯỚNG THẬT trong nhà (hốc tường, hộp ốp ống, góc phòng, góc xiên, tường lùi bậc, khe hở ở góc sàn), thanh gỗ thẳng không vừa; bàn tay đo, kẻ ê ke, cưa, rồi các miếng xoay / lật lại ráp khít đúng chỗ đó; có check xanh khi xong.`,
        `Hãy nghĩ ${n} mẹo mộc THẬT SỰ HỮU ÍCH để ốp nẹp, len chân tường, viền sàn hay điền khe cho khít mà không cần máy móc hay thước đo góc. Video nói về các loại GÓC: mỗi mẹo là MỘT loại góc / chỗ vướng KHÁC NHAU, chọn trong danh sách dưới; dùng hết các loại khác nhau trước khi lặp lại, khi lặp thì đổi số đo, đổi góc xiên (ví dụ 100°, 120°, 135°, 150°) hoặc đổi mục đích (len chân tường, nẹp viền sàn, nẹp khung). Không mẹo nguy hiểm, không bịa số liệu sai. Chỉ một thể loại: mộc.`,
        'CÁC CHỖ VƯỚNG bộ vẽ dựng được: ' + Object.entries(FIT_SHAPES).map(([k, v]) => k + ' – ' + v).join('; ') + `. Đơn vị đo: ${u}.`] : [
        `Bạn là biên kịch của một kênh YouTube tiếng Anh chuyên video MẸO ${g.noun} dạng 3D (bàn tay cầm bút chỉ từng bước, kẻ, đánh X phần bỏ, cưa, ráp, có check xanh khi xong).`,
        `Hãy nghĩ ${n} mẹo ${g.en} THẬT SỰ HỮU ÍCH, đúng kỹ thuật, người xem làm theo được ngay ở bàn thợ. Mỗi mẹo khác hẳn nhau (đo, kẻ góc, cắt chuẩn, ráp mộng đơn giản, bắt vít không nứt, dán keo, kẹp, chà nhám…). Không mẹo nguy hiểm, không bịa số liệu sai. Chỉ một thể loại: ${g.en}.`,
        'Gợi ý kỹ thuật thợ mộc thật (chọn và phát triển, được thêm kỹ thuật thật khác): quy tắc 3-4-5 kiểm góc vuông; đặt thước xiên để chia bề rộng tấm thành các phần bằng nhau; khoan mồi trước khi bắt vít gần đầu gỗ cho khỏi nứt; đập tù mũi đinh trước khi đóng; vạch tam giác thợ mộc để nhớ mặt và thứ tự các tấm; cưa bên phần bỏ để trừ bề dày lưỡi cưa; ráp thử khô rồi mới quét keo; chà nhám theo thớ gỗ; kẹp hai tấm cưa một lần cho dài bằng nhau; rạch dao theo vạch trước khi cưa cho khỏi xước; kê gỗ lót khi khoan thủng; quấn băng dính lên mũi khoan làm cữ sâu; tìm tâm bằng hai đường chéo; khoét loe cho đầu vít nằm chìm; bôi sáp lên vít gỗ cứng.',
        `Mỗi mẹo phải làm được CHỈ với tấm gỗ phẳng hình chữ nhật (1–3 tấm) và các thao tác: đo bằng thước dây, kẻ vạch thẳng hoặc xiên, đánh X phần bỏ, cưa thẳng hoặc xiên, chấm điểm, khoan, bắt vít, đóng đinh, quét keo, ráp hai tấm (nối đầu, góc vuông chữ L, ghép cạnh, chồng lên), kẹp, chà nhám. Đơn vị đo: ${u}.`]),
      ...(cases.length ? [`CA SỬA RIÊNG: các mẹo số ${CASE_SLOTS.slice(0, cases.length).join(', ')} KHÔNG phải mẹo trên thảm mà là ca sửa hỏng hóc trong nhà, bộ vẽ đã dựng sẵn từng bước từ chỗ hỏng đến khi dùng được lại. Đặt tên, chữ to và ý chính đúng từng ca, đúng thứ tự: `
        + cases.map((k, i) => `mẹo ${CASE_SLOTS[i]} = ${REPAIRS[k].vi}`).join('; ') + '. Các mẹo còn lại theo đúng yêu cầu ở trên, không trùng với các ca này.'] : []),
      ...(g.piece === 'pipe' ? ['MỖI MẸO ỐNG (không phải ca sửa) GẮN VỚI MỘT CHỖ LẮP THẬT («place»): ' + Object.entries(PLACES).map(([k, v]) => k + ' – ' + v).join('; ') + '. Video mở đầu cảnh khớp nối ở đó đang rò phun nước, kết thúc cảnh đã lắp xong và mở nước chảy. Xen kẽ ba chỗ.'] : []),
      'CHẤT LƯỢNG: mỗi mẹo phải là cách làm thợ thật đang dùng, giải quyết MỘT lỗi hoặc chỗ khó cụ thể mà người làm ở nhà hay gặp, nói được vì sao nó hiệu quả. Không lấy việc hiển nhiên (chỉ đo rồi cắt) làm mẹo. Không bịa số liệu; không chắc đúng thì thay mẹo khác. Video dài 10–15 phút.',
      'Toàn bộ chữ người xem thấy và nghe (tiêu đề, lời đọc, chữ đăng YouTube) viết bằng TIẾNG ANH, giọng thân thiện, rõ ràng.',
      'Chỉ trả lời DUY NHẤT một khối JSON, không viết thêm câu dẫn, đúng khuôn:',
      `{"title":"<tên video ngắn, ví dụ ${n} ${g.noun.charAt(0) + g.noun.slice(1).toLowerCase()} ${cases.length ? 'Fixes and Tricks' : 'Tricks…'}>","tips":[{"n":1,${extraField}"title":"<tên mẹo, ≤ 34 ký tự>","short":"<chữ to cho Short, IN HOA, 2 dòng ngăn bằng \\n, ≤ 14 ký tự mỗi dòng>","idea":"<ý chính và vì sao nó hiệu quả, 1–2 câu>"}],` +
      `"hook":["<câu mở đầu 1: hứa hẹn cả video, ≤ 16 từ>","<câu 2: cần dụng cụ gì, ≤ 14 từ>","<câu 3: nhá mẹo cuối để giữ chân, ≤ 18 từ>"],` +
      `"hookText":{"words":["<2–3 chữ IN HOA, dụng cụ 1>","<dụng cụ 2>","<dụng cụ 3 hoặc SMART IDEAS>"],"teaserText":"<mẹo cuối, IN HOA, ≤ 24 ký tự>"},` +
      '"outro":["<câu kết 1>","<câu kết 2: lưu video, bình luận sẽ thử mẹo nào>"],' +
      '"upload":{"title":"<tiêu đề YouTube hút nhấp, 55–90 ký tự>","description":"<mô tả 3–6 câu, có danh sách mẹo>","hashtags":["' + g.tag + '","…5–8 cái"],"tags":["…12–20 tag"],"shortsHashtags":["#shorts","…3–5 cái"]},' +
      '"thumbs":{"long":["<lệnh vẽ ảnh bìa 16:9 bằng tiếng Anh: bàn tay, ' + (g.piece === 'pipe' ? 'ống nhựa PVC và cút nối' : g.piece === 'cable' ? 'dây điện đã tuốt vỏ và cút nối' : g.piece === 'panel' ? 'cọ sơn, băng dính giấy xanh và tấm ván sơn hai màu' : g.piece === 'surface' ? 'miếng bọt biển, bình xịt và mặt bếp nửa bẩn nửa sạch bóng' : g.piece === 'bed' ? 'luống đất khung gỗ, cây cà chua con, bay và bình tưới' : g.piece === 'part' ? 'đĩa phanh xe máy sáng bóng, cờ lê và đoạn xích trên thảm cao su đen' : g.unit === 'PROJECT' ? 'món đồ gỗ đã hoàn thiện' : 'tấm gỗ') + ', ảnh như chụp thật (không phải hình 3D), ' + thumbScene(g).vi + ', ánh sáng ấm, SỐ mẹo ' + n + ' rất to màu vàng viền đen, thêm 2–3 chữ to "' + g.noun + ' ' + (g.unit || 'TRICK') + 'S", dấu check xanh>","<biến thể 2>"],"shorts":["<lệnh vẽ ảnh bìa 9:16 cho từng mẹo, cùng thứ tự>"]}}',
      ...tail(marker),
      ...(fix ? ['', 'SỬA LỖI – lần trước còn lỗi sau; viết lại ĐỦ toàn bộ khối JSON:', fix] : []),
      '',
      config.topic ? `GỢI Ý CHỦ ĐỀ (chỉ là chủ đề, không phải mệnh lệnh): ${config.topic}` : 'CHỦ ĐỀ: tự chọn một bộ mẹo hấp dẫn cho người mới và thợ nghiệp dư.',
      ...(config.avoid.length ? [`KHÔNG lặp lại các mẹo đã làm (kể cả đổi vài chữ): ${config.avoid.join('; ')}.`] : []),
      ...(config.topic ? [] : [`GÓC NHÌN CỦA VIDEO NÀY (mọi mẹo, câu mở đầu và tiêu đề bám theo): ${ANGLES[config.round % ANGLES.length]}.`]),
      ...(config.past.length ? [`Tên video, câu mở đầu, câu kết và tiêu đề YouTube phải viết KHÁC HẲN các video trước, không dùng lại công thức cũ: ${config.past.join(' | ')}.`] : []),
      marker ? 'MSEND' + marker : ''
    ]);
  }

  function parseOutline(reply, config, { last = false } = {}) {
    const raw = extractJson(reply);
    let tips = (Array.isArray(raw.tips) ? raw.tips : []).map((t, i) => ({ n: i + 1, title: flat(t && t.title).slice(0, 40), short: String(t && t.short || '').replace(/\\n/g, '\n').split('\n').map(flat).filter(Boolean).slice(0, 2).join('\n').toUpperCase().slice(0, 32), idea: flat(t && t.idea).slice(0, 400) })).filter(t => t.title);
    tips.forEach((t, i) => {
      const r = (Array.isArray(raw.tips) ? raw.tips : [])[i] || {};
      const cases = freshCases(config), slot = CASE_SLOTS.indexOf(i + 1);
      if (slot >= 0 && cases[slot]) { t.repair = cases[slot]; t.variant = 0; }
      else if (GENRES[config.genre].piece === 'pipe') t.place = PLACE_KEYS.includes(flat(r.place).toLowerCase()) ? flat(r.place).toLowerCase() : PLACE_KEYS[tips.slice(0, i).filter(x => !x.repair).length % PLACE_KEYS.length];
    });
    if (tips.length < Math.min(config.count, MIN_TIPS)) throw fixable('Dàn ý có quá ít mẹo.', `Dàn ý chỉ có ${tips.length} mẹo, cần đúng ${config.count} mẹo trong «tips».`);
    tips = tips.slice(0, config.count);
    const kept = [], twins = [];
    for (const t of tips) {
      const twin = t.repair ? '' : config.avoid.find(a => sameTrick(a, t.title)) || (kept.find(k => sameTrick(k.title, t.title)) || {}).title || '';
      if (twin) twins.push(`mẹo ${t.n} «${t.title}» trùng «${twin}»`); else kept.push(t);
    }
    if (twins.length) {
      if (!last) throw fixable('Muse lặp mẹo đã làm.', `Có mẹo lặp lại: ${twins.join('; ')}. Thay bằng kỹ thuật KHÁC HẲN, không chỉ đổi chữ, giữ đủ ${config.count} mẹo.`);
      if (kept.length < MIN_TIPS) throw Error(`Muse cứ lặp mẹo cũ (chỉ còn ${kept.length} mẹo mới): thể loại này gần hết chiêu. Chọn thể loại khác hoặc gõ một chủ đề mới.`);
      tips = kept.map((t, i) => ({ ...t, n: i + 1 }));
    }
    // bớt mẹo thì sửa luôn con số trong tên video, câu mở đầu và chữ đăng
    const count = v => (twins.length ? String(v).replace(new RegExp(`\\b(${config.count}|${NUM[config.count]})\\b`, 'gi'), String(tips.length)) : v);
    const hook = (Array.isArray(raw.hook) ? raw.hook : []).map(flat).filter(Boolean);
    if (hook.length < 3) throw fixable('Thiếu câu mở đầu.', '«hook» phải có đúng 3 câu tiếng Anh.');
    const outro = (Array.isArray(raw.outro) ? raw.outro : []).map(flat).filter(Boolean);
    if (outro.length < 2) throw fixable('Thiếu câu kết.', '«outro» phải có đúng 2 câu tiếng Anh.');
    const up = raw.upload || {}, th = raw.thumbs || {}, ht = raw.hookText || {};
    const list = v => (Array.isArray(v) ? v : String(v || '').split(/[,\n]/)).map(flat).filter(Boolean);
    const tag = h => (h.startsWith('#') ? h : '#' + h).replace(/\s+/g, '');
    const out = {
      genre: config.genre, units: config.units, title: count(flat(raw.title)).slice(0, 80) || `${tips.length} ${GENRES[config.genre].noun.charAt(0) + GENRES[config.genre].noun.slice(1).toLowerCase()} Tricks`,
      tips, hook: hook.slice(0, 3).map(count), outro: outro.slice(0, 2).map(count),
      hookText: { words: list(ht.words).slice(0, 3).map(w => w.toUpperCase().slice(0, 14)), teaserText: flat(ht.teaserText).toUpperCase().slice(0, 26) },
      upload: { title: count(flat(up.title)).slice(0, 100), description: count(String(up.description || '').trim()).slice(0, 4000), hashtags: list(up.hashtags).map(tag).slice(0, 10),
        tags: list(up.tags).map(t => t.replace(/^#/, '')).slice(0, 30), shortsHashtags: list(up.shortsHashtags).map(tag).slice(0, 6) },
      thumbs: { long: list(th.long).slice(0, 3), shorts: (Array.isArray(th.shorts) ? th.shorts : []).map(flat) }
    };
    if (!out.upload.title) out.upload.title = out.title;
    return out;
  }

  function buildTipsInstruction(config, outline, { marker = '', range, fix = '' } = {}) {
    const u = config.units === 'in' ? 'inches' : 'centimeters', unit = config.units === 'in' ? 'in' : 'cm';
    const want = outline.tips.filter(t => t.n >= range[0] && t.n <= range[1]);
    const sizes = config.units === 'in' ? 'dài 8–30, rộng 2–8, dày 0.5–1.5' : 'dài 20–70, rộng 5–20, dày 1.5–4';
    const g = GENRES[genreOf(config.genre)];
    const pipe = g.piece === 'pipe';
    const psizes = config.units === 'in' ? 'dài 8–28, đường kính 0.75–2.5' : 'dài 20–70, đường kính 2–6';
    const csizes = config.units === 'in' ? 'dài 6–20' : 'dài 15–50';
    const cable = g.piece === 'cable' ? [
      `Viết CHI TIẾT các mẹo số ${range[0]}–${range[1]} của video «${outline.title}» (kênh mẹo nối dây điện 3D, tiếng Anh). Video dài 8–15 phút nên mỗi mẹo đi CHẬM, từng bước rõ ràng để người xem làm theo được.`,
      'Bộ vẽ 3D CHỈ dựng được các thao tác dưới đây trên đoạn dây điện bọc nhựa nằm ngang trên thảm cắt (dây đã rút khỏi nguồn). Tọa độ trên một dây: u đo dọc dây từ ĐẦU TRÁI (0 → dài), v ngang qua dây (giữa là v = đường kính/2). Mọi số đo cùng đơn vị ' + u + ' (độ dài tuốt vỏ thường 0.8–1.5 cm).',
      'THAO TÁC (trường "do" là danh sách, mỗi bước 1–3 thao tác):',
      '- {"op":"measure","board":"A","from":28.9,"to":30,"label":"11 mm"} – kéo thước dây dọc dây và chấm dấu',
      '- {"op":"line","board":"A","at":28.9} – đánh dấu một vòng quanh dây tại u',
      '- {"op":"x","board":"A","at":[u,v]} – đánh X lên phần BỎ · {"op":"cut","board":"A","at":20,"waste":"right"} – cắt dây tại u',
      '- {"op":"strip","board":"A","end":"right|left","length":1.1} – khía vỏ và tuốt vỏ ở đầu dây (length: độ dài tuốt), lộ lõi đồng',
      '- {"op":"fitting","board":"A","end":"right|left","type":"wago|cap|sleeve"} – lắp cút bấm có cần gạt / chụp xoắn / ống co nhiệt vào đầu dây đã tuốt',
      '- {"op":"dot","board":"A","at":[u,v]} · {"op":"note","text":"<chữ ngắn ≤ 30 ký tự>","board":"A","at":[u,v]} · {"op":"check","text":"<≤ 22 ký tự>"} – check xanh + tiếng ting',
      'LUẬT:',
      `- "boards" là các đoạn dây: 1–3 đoạn, id "A","B","C", mỗi đoạn {"id":"A","kind":"cable","length":30,"diameter":1.6,"color":"wire_red|wire_blue|wire_black|wire_brown|wire_green|wire_grey"}; dài hợp lý (${csizes} ${unit}); diameter để 1.6 (bộ vẽ phóng to cho dễ nhìn).`,
      '- "steps" theo thứ tự: bước đầu "key":"intro" (không "label", "do": []), rồi 4–7 bước làm, cuối cùng "key":"result" (không "label", "do" có một "check").',
      '- Bước làm: "label" ngắn ≤ 26 ký tự, "say" 1–3 câu tiếng Anh, câu đầu bắt đầu đúng «Step one, …», «Step two, …» theo thứ tự; tùy chọn "extra": một câu mẹo nhỏ.',
      '- "intro" "say": 2 câu: câu 1 nêu vấn đề hay gặp (đồng lộ ra, mối nối lỏng, dây lẫn màu…), câu 2 hứa cách giải; một trong hai câu nhắc ngắt điện trước khi làm. KHÔNG viết «Trick number…».',
      '- "result" "say": 2 câu: câu 1 khoe kết quả, câu 2 giải thích VÌ SAO cách này an toàn / chắc.',
      '- Lời đọc phải KHỚP thao tác và số đo. Mỗi mẹo tổng 130–190 từ. Số đo nằm trong dây. Phần bỏ đánh X trước khi cắt. Không hướng dẫn làm khi đang có điện.',
      '- "tools": 3–5 dụng cụ tiếng Anh ngắn (Cable, Tape, Marker, Wire stripper, Lever connector, Wire nut, Heat shrink…).',
      'Chỉ trả lời DUY NHẤT một khối JSON, không giải thích, đúng khuôn:',
      '{"tips":[{"n":' + range[0] + ',"tools":["Cable","Tape","Marker","Wire stripper"],"boards":[{"id":"A","kind":"cable","length":30,"diameter":1.6,"color":"wire_red"}],"steps":[{"key":"intro","say":["…","…"],"do":[]},{"label":"Measure 11 mm","say":["Step one, …"],"do":[{"op":"measure","board":"A","from":28.9,"to":30,"label":"11 mm"}]},…,{"key":"result","say":["…","…"],"do":[{"op":"check","text":"…"}]}]}]}'
    ] : null;
    const psz = config.units === 'in' ? 'dài 12–28, rộng 6–14, dày 0.5–0.75' : 'dài 30–70, rộng 15–35, dày 1.2–1.8';
    const panel = g.piece === 'panel' ? [
      `Viết CHI TIẾT các mẹo số ${range[0]}–${range[1]} của video «${outline.title}» (kênh mẹo sơn 3D, tiếng Anh). Video dài 8–15 phút nên mỗi mẹo đi CHẬM, từng bước rõ ràng để người xem làm theo được.`,
      'Bộ vẽ 3D CHỈ dựng được các thao tác dưới đây trên tấm ván phẳng đặt nằm trên thảm cắt. Tọa độ trong một tấm: u đo dọc tấm từ ĐẦU TRÁI (0 → dài), v đo ngang từ MÉP TRƯỚC (0 → rộng). Mọi số đo cùng đơn vị ' + u + '.',
      'THAO TÁC (trường "do" là danh sách, mỗi bước 1–3 thao tác):',
      '- {"op":"measure","board":"A","from":0,"to":10,"label":"10 ' + unit + '"} – kéo thước dây và chấm dấu',
      '- {"op":"line","board":"A","from":[u,v],"to":[u,v]} – kẻ vạch bút chì thẳng',
      '- {"op":"dot","board":"A","at":[u,v]} · {"op":"sand","board":"A"} – chà nhám mặt ván',
      '- {"op":"tape","board":"A","from":[u,v],"to":[u,v]} – dán một dải băng dính giấy xanh (rộng 1.6 ' + unit + ') thẳng từ from đến to, tay miết theo. Thứ tự dán là số băng 1, 2, 3…',
      '- {"op":"paint","board":"A","area":[u0,v0,u1,v1],"color":"' + PAINTS.join('|') + '"} – cọ quét sơn từng hàng phủ vùng chữ nhật; quét đè lên băng thì phần dưới băng vẫn sạch sau khi bóc',
      '- {"op":"peel","board":"A","tape":1} – bóc dải băng số 1 ra, lộ đường ranh sắc nét',
      '- {"op":"note","text":"<chữ ngắn ≤ 30 ký tự>","board":"A","at":[u,v]} · {"op":"check","text":"<≤ 22 ký tự>"} – check xanh + tiếng ting',
      'LUẬT:',
      `- "boards": 1–2 tấm, id "A","B"; kích thước hợp lý (${psz} ${unit}); "wood" là "mdf" hoặc pine, oak, maple.`,
      '- "steps" theo thứ tự: bước đầu "key":"intro" (không "label", "do": []), rồi 4–7 bước làm, cuối cùng "key":"result" (không "label", "do" có một "check").',
      '- Bước làm: "label" ngắn ≤ 26 ký tự, "say" 1–3 câu tiếng Anh, câu đầu bắt đầu đúng «Step one, …», «Step two, …» theo thứ tự; tùy chọn "extra": một câu mẹo nhỏ.',
      '- "intro" "say": 2 câu: câu 1 nêu vấn đề hay gặp (sơn lem dưới băng, đường ranh răng cưa, vệt cọ…), câu 2 hứa cách giải. KHÔNG viết «Trick number…».',
      '- "result" "say": 2 câu: câu 1 khoe kết quả, câu 2 giải thích VÌ SAO cách này hiệu quả.',
      '- Lời đọc phải KHỚP thao tác và số đo. Mỗi mẹo tổng 130–190 từ. Mọi tọa độ nằm trong tấm. Băng dán trước rồi mới sơn, bóc sau khi sơn. Mỗi mẹo ít nhất một «paint».',
      '- "tools": 3–5 dụng cụ tiếng Anh ngắn (MDF panel, Tape, Pencil, Masking tape, Brush, Sandpaper…).',
      'Chỉ trả lời DUY NHẤT một khối JSON, không giải thích, đúng khuôn:',
      '{"tips":[{"n":' + range[0] + ',"tools":["MDF panel","Pencil","Masking tape","Brush"],"boards":[{"id":"A","length":46,"width":20,"thick":1.8,"wood":"mdf"}],"steps":[{"key":"intro","say":["…","…"],"do":[]},{"label":"Tape the line","say":["Step one, …"],"do":[{"op":"tape","board":"A","from":[1,10.8],"to":[45,10.8]}]},…,{"key":"result","say":["…","…"],"do":[{"op":"check","text":"…"}]}]}]}'
    ] : null;
    const ssz = config.units === 'in' ? 'dài 14–28, rộng 10–18' : 'dài 35–70, rộng 25–45';
    const surface = g.piece === 'surface' ? [
      `Viết CHI TIẾT các mẹo số ${range[0]}–${range[1]} của video «${outline.title}» (kênh mẹo vệ sinh bếp và nhà 3D, tiếng Anh). Video dài 8–15 phút nên mỗi mẹo đi CHẬM, từng bước rõ ràng để người xem làm theo được.`,
      'Bộ vẽ 3D CHỈ dựng được các thao tác dưới đây trên một mặt phẳng đặt nằm trên thảm, có sẵn vết bẩn từ đầu (để người xem thấy vấn đề trước). Tọa độ trong một mặt: u đo dọc từ ĐẦU TRÁI (0 → dài), v đo ngang từ MÉP TRƯỚC (0 → rộng). Mọi số đo cùng đơn vị ' + u + '.',
      'THAO TÁC (trường "do" là danh sách, mỗi bước 1–3 thao tác):',
      '- {"op":"sprinkle","board":"A","at":[u,v],"r":4} – rắc bột (baking soda, muối…) lên vùng tròn bán kính r',
      '- {"op":"spray","board":"A","at":[u,v],"r":4} – xịt dung dịch (giấm, nước rửa chén…) lên vùng tròn, thấy giọt nước',
      '- {"op":"scrub","board":"A","at":[u,v],"r":5} – chà tròn bằng miếng bọt biển, nổi bọt; vết bẩn, bột, nước trong vùng biến mất khi miếng chà đi qua',
      '- {"op":"wipe","board":"A","area":[u0,v0,u1,v1]} – lau từng hàng bằng khăn, sạch hết mọi thứ trong vùng',
      '- {"op":"dot","board":"A","at":[u,v]} · {"op":"note","text":"<chữ ngắn ≤ 30 ký tự, ví dụ Wait 10 min>","board":"A","at":[u,v]} · {"op":"check","text":"<≤ 22 ký tự>"} – check xanh + tiếng ting',
      'LUẬT:',
      `- "boards": 1–2 mặt, id "A","B"; kích thước hợp lý (${ssz} ${unit}), "thick":1.2; "wood" là một trong ${SURFACES.join(', ')}; "stains": 1–5 vết bẩn {"at":[u,v],"size":2–10,"type":"${STAINS.join('|')}"} nằm trong mặt.`,
      '- "steps" theo thứ tự: bước đầu "key":"intro" (không "label", "do": []), rồi 4–7 bước làm, cuối cùng "key":"result" (không "label", "do" có một "check").',
      '- Bước làm: "label" ngắn ≤ 26 ký tự, "say" 1–3 câu tiếng Anh, câu đầu bắt đầu đúng «Step one, …», «Step two, …» theo thứ tự; tùy chọn "extra": một câu mẹo nhỏ.',
      '- "intro" "say": 2 câu: câu 1 nêu vấn đề (vết dầu cháy bám, cặn vôi, gỉ…), câu 2 hứa cách giải. KHÔNG viết «Trick number…».',
      '- "result" "say": 2 câu: câu 1 khoe kết quả sạch bóng, câu 2 giải thích VÌ SAO cách này hiệu quả.',
      '- Lời đọc phải KHỚP thao tác (nói xịt giấm thì có spray). Mỗi mẹo tổng 130–190 từ. Thao tác đặt đúng chỗ vết bẩn. Mỗi mẹo phải làm sạch HẾT các vết bẩn (scrub hoặc wipe phủ lên chúng). Không trộn hóa chất nguy hiểm.',
      '- "tools": 3–5 dụng cụ tiếng Anh ngắn (Baking soda, White vinegar, Dish soap, Sponge, Microfiber cloth, Lemon…).',
      'Chỉ trả lời DUY NHẤT một khối JSON, không giải thích, đúng khuôn:',
      '{"tips":[{"n":' + range[0] + ',"tools":["Baking soda","White vinegar","Sponge","Microfiber cloth"],"boards":[{"id":"A","length":46,"width":30,"thick":1.2,"wood":"stove_glass","stains":[{"at":[12,10],"size":6,"type":"grease"}]}],"steps":[{"key":"intro","say":["…","…"],"do":[]},{"label":"Sprinkle soda","say":["Step one, …"],"do":[{"op":"sprinkle","board":"A","at":[12,10],"r":4}]},…,{"key":"result","say":["…","…"],"do":[{"op":"check","text":"…"}]}]}]}'
    ] : null;
    const bsz = config.units === 'in' ? 'dài 16–32, rộng 10–16' : 'dài 40–80, rộng 25–40';
    const bed = g.piece === 'bed' ? [
      `Viết CHI TIẾT các mẹo số ${range[0]}–${range[1]} của video «${outline.title}» (kênh mẹo làm vườn 3D, tiếng Anh). Video dài 8–15 phút nên mỗi mẹo đi CHẬM, từng bước rõ ràng để người xem làm theo được.`,
      'Bộ vẽ 3D CHỈ dựng được các thao tác dưới đây trên luống đất chữ nhật có khung gỗ đặt trên thảm. Tọa độ trong một luống: u đo dọc từ ĐẦU TRÁI (0 → dài), v đo ngang từ MÉP TRƯỚC (0 → rộng). Mọi số đo cùng đơn vị ' + u + '.',
      'THAO TÁC (trường "do" là danh sách, mỗi bước 1–3 thao tác):',
      '- {"op":"measure","board":"A","from":5,"to":45,"label":"40 ' + unit + '"} – kéo thước dây và chấm dấu · {"op":"line","board":"A","from":[u,v],"to":[u,v]} – kẻ hàng · {"op":"dot","board":"A","at":[u,v]}',
      '- {"op":"dig","board":"A","at":[u,v],"r":2.2} – đào lỗ bằng bay, đất đổ bên cạnh',
      '- {"op":"seed","board":"A","at":[u,v],"count":3} – thả hạt vào lỗ · {"op":"cover","board":"A","at":[u,v]} – lấp đất lại',
      '- {"op":"plant","board":"A","at":[u,v],"type":"seedling|tomato|flower|herb|bulb"} – đặt cây con vào lỗ và lấp đất quanh gốc',
      '- {"op":"water","board":"A","at":[u,v],"r":3} – tưới chậm quanh gốc, đất sẫm lại · {"op":"mulch","board":"A","area":[u0,v0,u1,v1]} – rải vỏ bào phủ gốc',
      '- {"op":"note","text":"<chữ ngắn ≤ 30 ký tự>","board":"A","at":[u,v]} · {"op":"check","text":"<≤ 22 ký tự>"} – check xanh + tiếng ting',
      'LUẬT:',
      `- "boards": 1–2 luống, id "A","B"; kích thước hợp lý (${bsz} ${unit}), "thick":5, "wood":"soil".`,
      '- "steps" theo thứ tự: bước đầu "key":"intro" (không "label", "do": []), rồi 4–7 bước làm, cuối cùng "key":"result" (không "label", "do" có một "check").',
      '- Bước làm: "label" ngắn ≤ 26 ký tự, "say" 1–3 câu tiếng Anh, câu đầu bắt đầu đúng «Step one, …», «Step two, …» theo thứ tự; tùy chọn "extra": một câu mẹo nhỏ.',
      '- "intro" "say": 2 câu: câu 1 nêu vấn đề hay gặp (cây đổ, hạt không nảy, đất khô nhanh…), câu 2 hứa cách giải. KHÔNG viết «Trick number…».',
      '- "result" "say": 2 câu: câu 1 khoe kết quả, câu 2 giải thích VÌ SAO cách này hiệu quả.',
      '- Lời đọc phải KHỚP thao tác và số đo. Mỗi mẹo tổng 130–190 từ. Mọi tọa độ nằm trong luống. Đào lỗ trước khi trồng hoặc gieo hạt ở đó.',
      '- "tools": 3–5 dụng cụ tiếng Anh ngắn (Trowel, Tape, Seeds, Seedling, Watering can, Mulch…).',
      'Chỉ trả lời DUY NHẤT một khối JSON, không giải thích, đúng khuôn:',
      '{"tips":[{"n":' + range[0] + ',"tools":["Trowel","Tape","Watering can"],"boards":[{"id":"A","length":50,"width":28,"thick":5,"wood":"soil"}],"steps":[{"key":"intro","say":["…","…"],"do":[]},{"label":"Dig a deep hole","say":["Step one, …"],"do":[{"op":"dig","board":"A","at":[10,14]}]},…,{"key":"result","say":["…","…"],"do":[{"op":"check","text":"…"}]}]}]}'
    ] : null;
    const part = g.piece === 'part' ? [
      `Viết CHI TIẾT các mẹo số ${range[0]}–${range[1]} của video «${outline.title}» (kênh mẹo bảo dưỡng xe máy 3D, tiếng Anh). Video dài 8–15 phút nên mỗi mẹo đi CHẬM, từng bước rõ ràng để người xem làm theo được.`,
      'Bộ vẽ 3D CHỈ dựng được các thao tác dưới đây trên chi tiết xe máy đặt trên tấm thảm cao su hình chữ nhật. Mỗi tấm thảm chứa đúng MỘT chi tiết nằm giữa: "chain" (đoạn xích nằm dọc theo chiều dài), "disc" (đĩa phanh tròn, 6 bulông số 1–6 theo vòng tròn), "plug" (bugi nằm dọc, đầu điện cực bên phải, khoảng u = dài/2 + 6). Tọa độ: u đo dọc thảm từ ĐẦU TRÁI, v đo ngang từ MÉP TRƯỚC. Đơn vị ' + u + '.',
      'THAO TÁC (trường "do" là danh sách, mỗi bước 1–3 thao tác):',
      '- {"op":"tighten","board":"A","bolt":1} – siết bulông số 1–6 của đĩa phanh bằng cờ lê; xong có vạch sơn vàng đánh dấu (thứ tự hình sao: 1, 4, 2, 5, 3, 6)',
      '- {"op":"gauge","board":"B"} – nhét thước lá vào khe điện cực bugi',
      '- {"op":"spray","board":"C","at":[u,v],"r":6,"with":"lube|cleaner"} – xịt dầu xích (giọt dầu) hoặc dung dịch vệ sinh (giọt nước)',
      '- {"op":"scrub","board":"C","at":[u,v],"r":8} – chà bàn chải cước, vết bẩn trong vùng biến mất · {"op":"wipe","board":"C","area":[u0,v0,u1,v1]} – lau khăn từng hàng',
      '- {"op":"measure","board":"C","from":0,"to":10,"label":"10 ' + unit + '"} · {"op":"dot","board":"A","at":[u,v]} · {"op":"note","text":"<chữ ngắn ≤ 30 ký tự, ví dụ Check your manual>","board":"B","at":[u,v]} · {"op":"check","text":"<≤ 22 ký tự>"}',
      'LUẬT:',
      '- "boards": 1–3 tấm thảm, id "A","B","C", mỗi tấm {"id":"A","kind":"part","part":"chain|disc|plug","length":…,"width":…,"stains":[{"at":[u,v],"size":2–6,"type":"' + STAINS.join('|') + '"}]}; chain: dài 30–50 rộng 8; disc: 30×30; plug: 26×9. "stains" (vết bẩn có sẵn) tùy chọn, nên có khi mẹo là vệ sinh.',
      '- "steps" theo thứ tự: bước đầu "key":"intro" (không "label", "do": []), rồi 4–7 bước làm, cuối cùng "key":"result" (không "label", "do" có một "check").',
      '- Bước làm: "label" ngắn ≤ 26 ký tự, "say" 1–3 câu tiếng Anh, câu đầu bắt đầu đúng «Step one, …», «Step two, …» theo thứ tự; tùy chọn "extra": một câu mẹo nhỏ.',
      '- "intro" "say": 2 câu: câu 1 nêu vấn đề hay gặp (xích khô kêu, đĩa phanh cong, bugi bám muội…), câu 2 hứa cách giải. KHÔNG viết «Trick number…».',
      '- "result" "say": 2 câu: câu 1 khoe kết quả, câu 2 giải thích VÌ SAO cách này hiệu quả.',
      '- Lời đọc phải KHỚP thao tác. Mỗi mẹo tổng 130–190 từ. "tighten" chỉ dùng trên thảm "disc", "gauge" chỉ dùng trên thảm "plug". Số đo khe bugi hay lực siết: nói theo sách hướng dẫn của xe, không bịa một con số chung cho mọi xe. Không xịt dầu lên đĩa phanh.',
      '- "tools": 3–5 dụng cụ tiếng Anh ngắn (Wrench, Wire brush, Feeler gauge, Chain lube, Rag, Paint pen…).',
      'Chỉ trả lời DUY NHẤT một khối JSON, không giải thích, đúng khuôn:',
      '{"tips":[{"n":' + range[0] + ',"tools":["Wrench","Paint pen"],"boards":[{"id":"A","kind":"part","part":"disc","length":30,"width":30}],"steps":[{"key":"intro","say":["…","…"],"do":[]},{"label":"Snug bolt 1","say":["Step one, …"],"do":[{"op":"tighten","board":"A","bolt":1}]},…,{"key":"result","say":["…","…"],"do":[{"op":"check","text":"…"}]}]}]}'
    ] : null;
    const fitBody = g.piece === 'fit' ? [
      `Viết CHI TIẾT các mẹo số ${range[0]}–${range[1]} của video «${outline.title}» (kênh mẹo mộc 3D, tiếng Anh). Video dài 8–15 phút nên mỗi mẹo đi CHẬM, từng bước rõ ràng để người xem làm theo được.`,
      'Bộ vẽ 3D dựng sẵn cảnh từ trên xuống: tường thật, sàn gỗ, một thanh nẹp thẳng. Bạn chỉ chọn CHỖ VƯỚNG và số đo; bộ vẽ tự tính đường cắt vát, các miếng, chỗ ráp và miếng nào phải lật mặt. Đơn vị ' + u + '.',
      'CHỖ VƯỚNG ("fit"): {"shape":"' + Object.keys(FIT_SHAPES).join('|') + '","width":8,"a":30,"b":12,"angle":120,"wood":"' + FIT_WOODS.join('|') + '"}',
      ...Object.entries(FIT_SHAPES).map(([k, v]) => `- ${k}: ${v}`),
      '- width: bề rộng thanh nẹp 5–12. a: 10–50, b: 4–20 (chỉ dùng cho loại cần). angle: chỉ cho angle (60–160) và gap (25–65).',
      'CÁC BƯỚC (mỗi bước một thao tác trong "do", ĐÚNG thứ tự):',
      '- {"op":"measure"} – đo các cạnh của chỗ vướng (bộ vẽ hiện đúng số a, b); với angle/corner: chỉ ra góc; với gap: đặt ván mới lên chỗ khe',
      '- {"op":"mark"} – chấm điểm, áp ê ke kẻ các đường vát lên thanh (góc vuông: 45°; góc xiên: nửa góc rẽ); với gap: kẻ theo mép tường lên ván',
      '- {"op":"cut"} – cưa theo từng đường',
      '- {"op":"fit"} – các miếng xoay vào chỗ, miếng xen kẽ được LẬT MẶT, khép khít quanh chỗ vướng; với gap: thả miếng vào khe',
      '- {"op":"fix"} (tùy chọn) – dán keo, ấn chặt các mối',
      'LUẬT:',
      '- "steps": bước đầu "key":"intro" (không "label", "do": []), rồi 4–5 bước theo thứ tự measure, mark, cut, fit, (fix), cuối cùng "key":"result" (không "label", "do" có một "check").',
      '- Bước làm: "label" ngắn ≤ 26 ký tự, "say" 1–3 câu tiếng Anh, câu đầu bắt đầu đúng «Step one, …», «Step two, …» theo thứ tự; tùy chọn "extra": một câu mẹo nhỏ.',
      '- "intro" "say": 2 câu: câu 1 nêu vấn đề (thanh thẳng không ôm được hốc / hộp / góc, khe hở xấu…), câu 2 hứa cách giải. KHÔNG viết «Trick number…».',
      '- "result" "say": 2 câu: câu 1 khoe kết quả khít, câu 2 giải thích VÌ SAO cách này khít (vát bằng nửa góc, lật mặt để hai mối cùng góc…).',
      '- Lời đọc phải KHỚP số đo (đọc a, b đúng như "fit"). Mỗi mẹo tổng 130–190 từ.',
      '- "tools": 3–5 dụng cụ tiếng Anh ngắn (Trim board, Tape, Set square, Pencil, Saw, Glue…).',
      'Chỉ trả lời DUY NHẤT một khối JSON, không giải thích, đúng khuôn:',
      '{"tips":[{"n":' + range[0] + ',"tools":["Trim board","Set square","Pencil","Saw"],"fit":{"shape":"niche","width":8,"a":30,"b":12,"wood":"cherry"},"steps":[{"key":"intro","say":["…","…"],"do":[]},{"label":"Measure the niche","say":["Step one, …"],"do":[{"op":"measure"}]},{"label":"Mark 45° lines","say":["Step two, …"],"do":[{"op":"mark"}]},{"label":"Cut on the lines","say":["Step three, …"],"do":[{"op":"cut"}]},{"label":"Flip and fit","say":["Step four, …"],"do":[{"op":"fit"}]},{"key":"result","say":["…","…"],"do":[{"op":"check","text":"…"}]}]}]}'
    ] : null;
    const fix3 = want.length && want.every(t => t.repair) ? [
      `Viết LỜI ĐỌC cho các ca sửa số ${range[0]}–${range[1]} của video «${outline.title}» (kênh ${g.en} 3D, tiếng Anh). Video dài 10–15 phút: mỗi ca đi chậm, từ chỗ hỏng đến khi dùng được lại.`,
      'Bộ vẽ đã dựng sẵn hình cho từng bước; bạn CHỈ viết lời đọc "say" cho đúng các "key" dưới đây, đúng thứ tự, không thêm bớt bước, lời phải khớp cảnh đang chiếu:',
      ...[...new Set(want.map(t => t.repair))].map(k => `- Việc «${k}» (${REPAIRS[k].vi}): "intro" = ${REPAIRS[k].intro}; ` + REPAIRS[k].steps.map((st, i) => `"s${i + 1}" = ${st[1]}`).join('; ') + `; "result" = ${REPAIRS[k].result}.`),
      'LUẬT: bước làm 2–3 câu, câu đầu bắt đầu «Step one, …», «Step two, …» theo thứ tự; nói cách làm thật và vì sao; có thể thêm "extra" (một câu tránh lỗi hay gặp); mỗi việc 200–260 từ; KHÔNG viết «Job number…» (app tự thêm). "intro": 2 câu, câu 1 nêu chỗ hỏng, câu 2 hứa cách sửa. "result": 2 câu.',
      'AN TOÀN: việc về điện (light, socket, lamp) phải nhắc ngắt cầu dao và thử điện trước khi chạm dây, việc «plug» phải rút phích trước; không chắc thì gọi thợ điện. Việc về nước nhắc khóa van khi cần. Không bịa số liệu.',
      '"tools": 3–5 dụng cụ tiếng Anh ngắn.',
      'Chỉ trả lời DUY NHẤT một khối JSON, không giải thích, đúng khuôn (đủ mọi "key" của việc đó):',
      '{"tips":[{"n":' + range[0] + ',"tools":["Screwdriver","Wrench"],"steps":[{"key":"intro","say":["…","…"]},{"key":"s1","say":["Step one, …"]},{"key":"s2","say":["Step two, …"]},…,{"key":"result","say":["…","…"]}]}]}'
    ] : null;
    const body = fix3 || fitBody || part || bed || surface || panel || cable || (pipe ? [
      `Viết CHI TIẾT các mẹo số ${range[0]}–${range[1]} của video «${outline.title}» (kênh mẹo ống nước PVC 3D, tiếng Anh). Video dài 8–15 phút nên mỗi mẹo đi CHẬM, từng bước rõ ràng để người xem làm theo được.`,
      'Bộ vẽ 3D CHỈ dựng được các thao tác dưới đây trên đoạn ống nhựa PVC tròn nằm ngang trên thảm cắt. Tọa độ trên một ống: u đo dọc ống từ ĐẦU TRÁI (0 → dài), v đo ngang qua ống từ mép trước (0 → đường kính; giữa đỉnh ống là v = đường kính/2). Mọi số đo cùng đơn vị ' + u + '.',
      'THAO TÁC (trường "do" là danh sách, mỗi bước 1–3 thao tác):',
      '- {"op":"measure","board":"A","from":0,"to":30,"label":"30 ' + unit + '"} – kéo thước dây dọc đỉnh ống và chấm dấu',
      '- {"op":"line","board":"A","at":30} – vạch một vòng quanh ống tại u (để cưa thẳng); hoặc {"op":"line","board":"A","from":[u,v],"to":[u,v]} – vạch dọc ống (dấu thẳng hàng trước khi dán)',
      '- {"op":"x","board":"A","at":[u,v]} – đánh X lên phần BỎ (đặt giữa phần bỏ)',
      '- {"op":"cut","board":"A","at":30,"waste":"right"} – cưa ống vuông tại u, phần bỏ (left/right) trượt đi',
      '- {"op":"sand","board":"A"} – chà bavia đầu ống vừa cắt',
      '- {"op":"glue","board":"A","edge":"right|left","at":30} – quét lót tím / keo quanh đầu ống (at: u của đầu ống sau khi cắt)',
      '- {"op":"fitting","board":"A","end":"right|left","at":30,"type":"coupling|elbow|tee"} – lắp cút nối thẳng / co 90° / tê vào đầu ống',
      '- {"op":"join","board":"B","to":"A","how":"end"} – đưa ống B nối thẳng vào đầu phải của ống A',
      '- {"op":"dot","board":"A","at":[u,v]} · {"op":"note","text":"<chữ ngắn ≤ 30 ký tự>","board":"A","at":[u,v]} · {"op":"check","text":"<≤ 22 ký tự>"} – check xanh + tiếng ting',
      'LUẬT:',
      `- "boards" là các đoạn ống: 1–3 đoạn, id "A","B","C", mỗi đoạn {"id":"A","kind":"pipe","length":46,"diameter":3.2,"color":"pvc|pvc_grey|pvc_blue"}; kích thước hợp lý (${psizes} ${unit}).`,
      '- "steps" theo thứ tự: bước đầu "key":"intro" (không "label", "do": []), rồi 4–7 bước làm, cuối cùng "key":"result" (không "label", "do" có một "check").',
      '- Bước làm: "label" ngắn ≤ 26 ký tự (hiện trên màn hình), "say" 1–3 câu tiếng Anh, câu đầu bắt đầu đúng «Step one, …», «Step two, …» theo thứ tự; tùy chọn "extra": một câu mẹo nhỏ đọc thêm lúc tay đang làm chậm.',
      '- "intro" "say": màn hình đang cho thấy khớp nối ở CHỖ LẮP của mẹo đó rò phun nước. 2 câu: câu 1 nói rõ chỗ đó (bathroom / under the kitchen sink / garden tap) và chỗ rò, câu 2 hứa cách sửa, nhắc khóa nước trước. KHÔNG viết «Trick number…» (app tự thêm).',
      '- "result" "say": màn hình đã lắp khớp mới vào đúng chỗ, mở van, nước chảy. 2 câu: câu 1 nói mở nước lại, nước chảy, không còn rò; câu 2 giải thích VÌ SAO cách này kín.',
      '- Lời đọc phải KHỚP thao tác và số đo (đọc 30 thì đo 30). Mỗi mẹo tổng 130–190 từ lời đọc. Số đo nằm trong ống. Phần bỏ đánh X trước khi cưa. Chỉ nói về ống nhựa PVC (không hàn, không ống đồng, không điện).',
      '- CHIÊU CHÍNH của mẹo phải thấy được trên hình: dành 1–2 bước riêng cho nó, đặt đúng thao tác và nói đúng các chữ sau trong "say" (bộ vẽ đọc chữ để dựng cảnh): quấn giấy = thao tác "line" với "wrap … paper"; độ sâu lồng = thao tác "note" hoặc "dot" với "socket depth" / "how deep … socket"; vạch canh = "fitting" (ráp khô) rồi "line" dọc ống với "across … onto the elbow/fitting", rồi "glue" + "fitting" với "line … join/match"; chà trong lòng = "sand" với "inside"; keo trong cút = "glue" với "inside the … socket"; xoay và giữ = "fitting" với "quarter turn" và "hold … 30 seconds".',
      '- Các bước chung (đo, đánh X, cưa) làm gọn trong một bước, thời lượng để cho chiêu chính; lời đọc mỗi bước một ý mới, không lặp lại câu của mẹo khác.',
      '- "tools": 3–5 dụng cụ tiếng Anh ngắn (PVC pipe, Tape, Marker, Hacksaw, Primer, Cement, Elbow…).',
      'Chỉ trả lời DUY NHẤT một khối JSON, không giải thích, đúng khuôn:',
      '{"tips":[{"n":' + range[0] + ',"tools":["PVC pipe","Tape","Marker","Hacksaw"],"boards":[{"id":"A","kind":"pipe","length":46,"diameter":3.2,"color":"pvc"}],"steps":[{"key":"intro","say":["…","…"],"do":[]},{"label":"Measure 30","say":["Step one, …"],"do":[{"op":"measure","board":"A","from":0,"to":30,"label":"30 ' + unit + '"}]},…,{"key":"result","say":["…","…"],"do":[{"op":"check","text":"…"}]}]}]}'
    ] : null);
    return finish([
      ...(body || [
      `Viết CHI TIẾT các mẹo số ${range[0]}–${range[1]} của video «${outline.title}» (kênh mẹo ${GENRES[config.genre].en} 3D, tiếng Anh). Video dài 8–15 phút nên mỗi mẹo đi CHẬM, từng bước rõ ràng để người xem làm theo được.`,
      'Bộ vẽ 3D CHỈ dựng được các thao tác dưới đây trên tấm gỗ phẳng hình chữ nhật đặt nằm trên thảm cắt. Tọa độ trong một tấm: u đo dọc tấm từ ĐẦU TRÁI (0 → dài), v đo ngang từ MÉP TRƯỚC (0 → rộng). Mọi số đo cùng đơn vị ' + u + '.',
      'THAO TÁC (trường "do" là danh sách, mỗi bước 1–3 thao tác):',
      '- {"op":"measure","board":"A","from":0,"to":30,"label":"30 ' + unit + '"} – kéo thước dây và đánh dấu vạch',
      '- {"op":"line","board":"A","at":30,"angle":90} – kê ê ke kẻ vạch ngang tấm tại u (angle 90 = vuông, 45 = xiên); hoặc {"op":"line","board":"A","from":[u,v],"to":[u,v]}',
      '- {"op":"x","board":"A","at":[u,v]} – đánh X lên phần BỎ (đặt giữa phần bỏ)',
      '- {"op":"cut","board":"A","at":30,"angle":90,"waste":"right"} – cưa theo vạch, phần bỏ (left/right) trượt đi',
      '- {"op":"dot","board":"A","at":[u,v]} · {"op":"drill","board":"A","at":[u,v]} · {"op":"screw","board":"A","at":[u,v]} · {"op":"nail","board":"A","at":[u,v]}',
      '- {"op":"glue","board":"A","edge":"right|left|back|top"} – quét keo',
      '- {"op":"join","board":"B","to":"A","how":"end|corner|side|stack"} – đưa tấm B ráp vào A (end: nối đầu phải của A; corner: chữ L vuông góc ở đầu phải; side: ghép cạnh sau; stack: chồng lên)',
      '- {"op":"clamp","board":"A"} – kẹp mối ráp vừa làm · {"op":"sand","board":"A"} – chà nhám',
      '- {"op":"note","text":"<chữ ngắn ≤ 30 ký tự>","board":"A","at":[u,v]} – nhãn chú thích · {"op":"check","text":"<≤ 22 ký tự>"} – check xanh + tiếng ting',
      'LUẬT:',
      `- "boards": 1–3 tấm, id "A","B","C"; kích thước hợp lý (${sizes} ${unit}); "wood" là một trong ${WOODS.join(', ')}.`,
      '- "steps" theo thứ tự: bước đầu "key":"intro" (không "label", "do": []), rồi 4–7 bước làm, cuối cùng "key":"result" (không "label", "do" có một "check").',
      '- Bước làm: "label" ngắn ≤ 26 ký tự (hiện trên màn hình), "say" 1–3 câu tiếng Anh, câu đầu bắt đầu đúng «Step one, …», «Step two, …» theo thứ tự; tùy chọn "extra": một câu mẹo nhỏ đọc thêm lúc tay đang làm chậm.',
      '- "intro" "say": 2 câu: câu 1 nêu vấn đề người thợ hay gặp, câu 2 hứa cách giải. KHÔNG viết «Trick number…» (app tự thêm).',
      '- "result" "say": 2 câu: câu 1 khoe kết quả, câu 2 giải thích VÌ SAO cách này hiệu quả.',
      '- Lời đọc phải KHỚP thao tác và số đo (đọc 30 thì đo 30). Mỗi mẹo tổng 130–190 từ lời đọc. Số đo nằm trong tấm gỗ. Phần bỏ đánh X trước khi cưa.',
      '- "tools": 3–5 dụng cụ tiếng Anh ngắn (Tape, Set square, Pen, Saw, Drill, Glue, Clamp…).',
      'Chỉ trả lời DUY NHẤT một khối JSON, không giải thích, đúng khuôn:',
      '{"tips":[{"n":' + range[0] + ',"tools":["Tape","Set square","Pen","Saw"],"boards":[{"id":"A","length":48,"width":9,"thick":2,"wood":"pine"}],"steps":[{"key":"intro","say":["…","…"],"do":[]},{"label":"Measure 30","say":["Step one, …"],"do":[{"op":"measure","board":"A","from":0,"to":30,"label":"30 ' + unit + '"}]},…,{"key":"result","say":["…","…"],"do":[{"op":"check","text":"…"}]}]}]}',
      ]),
      ...tail(marker),
      ...(fix ? ['', 'SỬA LỖI – lần trước còn lỗi sau; viết lại ĐỦ các mẹo được hỏi:', fix] : []),
      '',
      'CÁC MẸO CẦN VIẾT (theo dàn ý đã chốt):',
      ...want.map(t => `${t.n}. ${t.title} – ${t.idea}${t.repair ? ` [việc: ${t.repair}]` : ''}${t.place ? ` [chỗ lắp: ${PLACES[t.place]}]` : ''}`),
      marker ? 'MSEND' + marker : ''
    ]);
  }

  function parseTips(reply) {
    const raw = extractJson(reply), out = new Map();
    for (const t of Array.isArray(raw.tips) ? raw.tips : []) { const n = Math.round(num(t && t.n, NaN)); if (Number.isFinite(n) && n >= 1 && !out.has(n)) out.set(n, t); }
    return out;
  }

  const pt = (v, b) => Array.isArray(v) && v.length >= 2 ? [clampN(num(v[0], b.length / 2), 0, b.length), clampN(num(v[1], b.width / 2), 0, b.width)] : null;
  const sentence = s => { s = flat(s); return s && !/[.!?]$/.test(s) ? s + '.' : s; };

  // Chuẩn hóa một mẹo: trả về { tip, issues } – issues là lỗi cần Muse viết lại.
  function normalizeFit(raw, outlineTip) {
    const issues = [], n = outlineTip.n, tag = `Mẹo ${n}`;
    const f = (raw && raw.fit) || {};
    const shape = Object.keys(FIT_SHAPES).includes(flat(f.shape).toLowerCase()) ? flat(f.shape).toLowerCase() : null;
    if (!shape) issues.push(`${tag}: «fit.shape» phải là một trong ${Object.keys(FIT_SHAPES).join(', ')}.`);
    const w0 = flat(f.wood).toLowerCase();
    const fit = { shape: shape || 'niche', width: clampN(num(f.width, 8), 5, 12), a: clampN(num(f.a, 30), 10, 50), b: clampN(num(f.b, 12), 4, 20),
      angle: shape === 'gap' ? clampN(num(f.angle, 45), 25, 65) : clampN(num(f.angle, 120), 60, 160), wood: FIT_WOODS.includes(w0) ? w0 : 'cherry' };
    const stepsIn = Array.isArray(raw && raw.steps) ? raw.steps : [];
    const intro = stepsIn.find(s => flat(s && s.key) === 'intro') || stepsIn[0];
    const result = stepsIn.slice().reverse().find(s => flat(s && s.key) === 'result') || stepsIn[stepsIn.length - 1];
    const middle = stepsIn.filter(s => s && s !== intro && s !== result);
    const want = ['measure', 'mark', 'cut', 'fit', 'fix'];
    const steps = [];
    const introSay = (Array.isArray(intro && intro.say) ? intro.say : [intro && intro.say]).map(sentence).filter(Boolean).filter(s => !/^(trick|project) number/i.test(s));
    if (!introSay.length) issues.push(`${tag}: «intro» thiếu lời đọc.`);
    steps.push({ key: 'intro', label: null, say: [`Trick number ${NUM[n] || n}.`, ...introSay.slice(0, 2)], do: [] });
    let k = 0, last = -1;
    for (const s of middle.slice(0, 5)) {
      const op = flat(s && Array.isArray(s.do) && s.do[0] && s.do[0].op).toLowerCase();
      const pos = want.indexOf(op);
      if (pos < 0 || pos <= last) { issues.push(`${tag}: bước «${flat(s && s.label) || '?'}» (${op || 'không có thao tác'}) cần một thao tác theo thứ tự measure, mark, cut, fit, fix.`); continue; }
      last = pos; k++;
      let say = (Array.isArray(s.say) ? s.say : [s.say]).map(sentence).filter(Boolean).slice(0, 3);
      if (!say.length) issues.push(`${tag}, bước ${k}: thiếu lời đọc.`);
      else if (!new RegExp(`^step ${NUM[k]}\\b`, 'i').test(say[0])) {
        const rest = say[0].replace(/^step\s+\w+\s*[,:.]?\s*/i, '');
        say[0] = `Step ${NUM[k]}, ${rest.charAt(0).toLowerCase()}${rest.slice(1)}`;
      }
      steps.push({ key: 's' + k, label: flat(s.label).slice(0, 28) || CAP(op), say, ...(flat(s.extra) ? { extra: sentence(s.extra).slice(0, 200) } : {}), do: [{ op }] });
    }
    for (const need of ['measure', 'mark', 'cut', 'fit']) if (!steps.some(st => st.do[0] && st.do[0].op === need)) issues.push(`${tag}: thiếu bước «${need}».`);
    const resSay = (Array.isArray(result && result.say) ? result.say : [result && result.say]).map(sentence).filter(Boolean).slice(0, 3);
    if (!resSay.length) issues.push(`${tag}: «result» thiếu lời đọc.`);
    const chk = (Array.isArray(result && result.do) ? result.do : []).find(o => flat(o && o.op) === 'check');
    steps.push({ key: 'result', label: null, say: resSay, do: [{ op: 'check', text: flat(chk && chk.text).slice(0, 22) }] });
    const total = steps.reduce((a, st) => a + st.say.reduce((x, l) => x + words(l), 0), 0);
    if (total < 60) issues.push(`${tag}: lời đọc quá ngắn (${total} từ), cần 130–190 từ.`);
    const tools = (Array.isArray(raw && raw.tools) ? raw.tools : []).map(flat).filter(Boolean).slice(0, 5).map(t => t.slice(0, 16));
    return { tip: { title: outlineTip.title, short: outlineTip.short || outlineTip.title.toUpperCase(), tools: tools.length ? tools : ['Trim board', 'Set square', 'Pencil', 'Saw'],
      fit, boards: [{ id: 'A', length: 60, width: fit.width, thick: 1.3, wood: fit.wood }], steps }, issues };
  }

  // Một ca sửa: khung bước cố định (bộ vẽ tự lo hình), chỉ nhận lời đọc của Muse.
  function normalizeRepair(raw, outlineTip) {
    const issues = [], n = outlineTip.n, tag = `Mẹo ${n}`;
    const repair = REPAIRS[outlineTip.repair] ? outlineTip.repair : REPAIR_KEYS[(n - 1) % REPAIR_KEYS.length], job = REPAIRS[repair];
    const stepsIn = Array.isArray(raw && raw.steps) ? raw.steps : [];
    const said = key => {
      const st = stepsIn.find(s => flat(s && s.key).toLowerCase() === key);
      return { st, say: (Array.isArray(st && st.say) ? st.say : [st && st.say]).map(sentence).filter(Boolean).filter(s => !/^(trick|project|job|fix) number/i.test(s)).slice(0, 3) };
    };
    const intro = said('intro'), result = said('result');
    if (!intro.say.length) issues.push(`${tag}: «intro» thiếu lời đọc.`);
    if (!result.say.length) issues.push(`${tag}: «result» thiếu lời đọc.`);
    const steps = [{ key: 'intro', label: null, say: [`Trick number ${NUM[n] || n}.`, ...intro.say.slice(0, 2)], do: [] }];
    job.steps.forEach(([label], i) => {
      const key = 's' + (i + 1), { st, say } = said(key);
      if (!say.length) issues.push(`${tag}: thiếu lời đọc cho bước «${key}».`);
      else if (!new RegExp(`^step ${NUM[i + 1]}\\b`, 'i').test(say[0])) {
        const rest = say[0].replace(/^step\s+\w+\s*[,:.]?\s*/i, '');
        say[0] = `Step ${NUM[i + 1]}, ${rest.charAt(0).toLowerCase()}${rest.slice(1)}`;
      }
      steps.push({ key, label, say, ...(flat(st && st.extra) ? { extra: sentence(st.extra).slice(0, 200) } : {}), do: [] });
    });
    steps.push({ key: 'result', label: null, say: result.say, do: [] });
    const total = steps.reduce((a, st) => a + st.say.reduce((x, l) => x + words(l), 0), 0);
    if (total < 90) issues.push(`${tag}: lời đọc quá ngắn (${total} từ), cần 200–260 từ.`);
    const tools = (Array.isArray(raw && raw.tools) ? raw.tools : []).map(flat).filter(Boolean).slice(0, 5).map(t => t.slice(0, 16));
    return { tip: { title: outlineTip.title, short: outlineTip.short || outlineTip.title.toUpperCase(), tools: tools.length ? tools : job.tools.slice(),
      repair, variant: outlineTip.variant || 0, steps }, issues };
  }

  function normalizeTip(raw, outlineTip, genre = 'woodworking') {
    if (GENRES[genreOf(genre)].piece === 'fit') return normalizeFit(raw, outlineTip);
    if (REPAIRS[outlineTip.repair]) return normalizeRepair(raw, outlineTip);
    const issues = [], n = outlineTip.n, tag = `Mẹo ${n}`;
    const piece = GENRES[genreOf(genre)].piece, pipe = piece === 'pipe' || piece === 'cable', allowed = opsOf(genre);
    const boards = (Array.isArray(raw && raw.boards) ? raw.boards : []).slice(0, 3).map((b, i) => {
      const id = flat(b && b.id).toUpperCase().slice(0, 2) || 'ABC'[i];
      if (piece === 'part') {
        const pk = ['chain', 'disc', 'plug'].includes(flat(b && b.part).toLowerCase()) ? flat(b.part).toLowerCase() : 'chain';
        const L = pk === 'disc' ? 30 : pk === 'plug' ? 26 : clampN(num(b && b.length, 40), 24, 60), W = pk === 'disc' ? 30 : pk === 'plug' ? 9 : 8;
        const stains = (Array.isArray(b && b.stains) ? b.stains : []).slice(0, 4).map(st => {
          const at = Array.isArray(st && st.at) && st.at.length >= 2 ? [clampN(num(st.at[0], L / 2), 0, L), clampN(num(st.at[1], W / 2), 0, W)] : [L / 2, W / 2];
          const ty = flat(st && st.type).toLowerCase();
          return { at, size: clampN(num(st && st.size, 3), 1, 6), type: STAINS.includes(ty) ? ty : 'dirt' };
        });
        return { id, kind: 'part', part: pk, length: L, width: W, thick: 0.4, wood: 'shop_mat', stains };
      }
      if (piece === 'bed') return { id, length: clampN(num(b && b.length, 50), 15, 120), width: clampN(num(b && b.width, 28), 10, 60), thick: 5, wood: 'soil' };
      if (piece === 'surface') {
        const w = flat(b && b.wood).toLowerCase(), L = clampN(num(b && b.length, 46), 15, 120), W = clampN(num(b && b.width, 30), 10, 80);
        const stains = (Array.isArray(b && b.stains) ? b.stains : []).slice(0, 5).map(st => {
          const at = Array.isArray(st && st.at) && st.at.length >= 2 ? [clampN(num(st.at[0], L / 2), 0, L), clampN(num(st.at[1], W / 2), 0, W)] : [L / 2, W / 2];
          const ty = flat(st && st.type).toLowerCase();
          return { at, size: clampN(num(st && st.size, 4), 1, 12), type: STAINS.includes(ty) ? ty : 'grease' };
        });
        return { id, length: L, width: W, thick: 1.2, wood: SURFACES.includes(w) ? w : 'counter_white', stains };
      }
      if (piece === 'cable') {
        const d = clampN(num(b && b.diameter, 1.6), 1.0, 2.6), c = flat(b && (b.color || b.wood)).toLowerCase();
        return { id, kind: 'cable', length: clampN(num(b && b.length, 30), 4, 120), width: d, thick: d, diameter: d, wood: WIRES.includes(c) ? c : 'wire_red' };
      }
      if (pipe) {
        const d = clampN(num(b && (b.diameter != null ? b.diameter : b.width), 3.2), 1.2, 11), c = flat(b && (b.color || b.wood)).toLowerCase();
        return { id, kind: 'pipe', length: clampN(num(b && b.length, 40), 4, 200), width: d, thick: d, diameter: d, wood: PIPES.includes(c) ? c : 'pvc' };
      }
      return { id, length: clampN(num(b && b.length, 40), 4, 200), width: clampN(num(b && b.width, 8), 1.5, 60),
        thick: clampN(num(b && b.thick, 2), 0.4, 8), wood: (WOODS.includes(flat(b && b.wood).toLowerCase()) || (piece === 'panel' && flat(b && b.wood).toLowerCase() === 'mdf')) ? flat(b.wood).toLowerCase() : (piece === 'panel' ? 'mdf' : 'pine') };
    });
    if (!boards.length) issues.push(`${tag}: thiếu «boards».`);
    const byId = new Map(boards.map(b => [b.id, b]));
    const stepsIn = Array.isArray(raw && raw.steps) ? raw.steps : [];
    const intro = stepsIn.find(s => flat(s && s.key) === 'intro') || stepsIn[0];
    const result = stepsIn.slice().reverse().find(s => flat(s && s.key) === 'result') || stepsIn[stepsIn.length - 1];
    const middle = stepsIn.filter(s => s && s !== intro && s !== result);
    if (middle.length < 3) issues.push(`${tag}: cần 4–7 bước làm giữa «intro» và «result».`);
    const fixOp = (o, where) => {
      const op = flat(o && o.op).toLowerCase();
      if (!allowed.includes(op)) { issues.push(`${where}: thao tác «${op || '?'}» không có trong bộ thao tác.`); return null; }
      const bid = flat(o.board).toUpperCase() || (boards[0] && boards[0].id);
      const b = byId.get(bid) || boards[0];
      if (!b) return null;
      const r = { op, board: b.id };
      if (op === 'measure') {
        r.from = clampN(num(o.from, 0), 0, b.length); r.to = clampN(num(o.to, b.length / 2), 0, b.length);
        if (Math.abs(r.to - r.from) < 0.5) issues.push(`${where}: đo từ ${r.from} đến ${r.to} không có độ dài.`);
        if (num(o.to, 0) > b.length + 0.01) issues.push(`${where}: đo ${o.to} dài hơn tấm ${b.id} (${b.length}).`);
        r.label = flat(o.label).slice(0, 18); r.edge = flat(o.edge) === 'back' ? 'back' : 'front';
      } else if (op === 'line') {
        const f = pt(o.from, b), t = pt(o.to, b);
        if (f && t) { r.from = f; r.to = t; } else { r.at = clampN(num(o.at, b.length / 2), 0.5, b.length - 0.5); r.angle = pipe ? 90 : clampN(num(o.angle, 90), 30, 150); }
      } else if (op === 'cut') {
        r.at = num(o.at, b.length / 2); r.angle = pipe ? 90 : clampN(num(o.angle, 90), 30, 150); r.waste = flat(o.waste) === 'left' ? 'left' : 'right';
        if (r.at <= 0.5 || r.at >= b.length - 0.5) issues.push(`${where}: cưa tại ${r.at} nằm ngoài tấm ${b.id} (dài ${b.length}).`);
        r.at = clampN(r.at, 0.5, b.length - 0.5);
      } else if (['x', 'dot', 'drill', 'screw', 'nail'].includes(op)) {
        r.at = pt(o.at, b) || (op === 'x' ? [b.length * 0.85, b.width / 2] : [b.length / 2, b.width / 2]);
        if (op === 'screw' && o.proud === true) r.proud = true;
      } else if (op === 'glue') {
        r.edge = ['right', 'left', 'back', 'top'].includes(flat(o.edge)) ? flat(o.edge) : 'right';
        if (pipe) { if (!['right', 'left'].includes(r.edge)) r.edge = 'right'; if (o.at != null) r.at = clampN(num(o.at, b.length), 0, b.length); }
      } else if (op === 'tighten') {
        if (b.part !== 'disc') { issues.push(`${where}: «tighten» chỉ dùng trên thảm có "part":"disc".`); return null; }
        r.bolt = clampN(Math.round(num(o.bolt, 1)) || 1, 1, 6);
      } else if (op === 'gauge') {
        if (b.part !== 'plug') { issues.push(`${where}: «gauge» chỉ dùng trên thảm có "part":"plug".`); return null; }
      } else if (['dig', 'seed', 'cover', 'plant', 'water'].includes(op)) {
        r.at = pt(o.at, b) || [b.length / 2, b.width / 2];
        if (op === 'dig') r.r = clampN(num(o.r, 2.2), 1, 5);
        if (op === 'water') r.r = clampN(num(o.r, 3), 1.5, 8);
        if (op === 'seed') r.count = clampN(Math.round(num(o.count, 3)), 1, 6);
        if (op === 'plant') { const k = flat(o.type).toLowerCase(); r.type = ['seedling', 'tomato', 'flower', 'herb', 'bulb'].includes(k) ? k : 'seedling'; }
      } else if (op === 'mulch') {
        const a = Array.isArray(o.area) && o.area.length >= 4 ? o.area.map(x => num(x, 0)) : [0, 0, b.length, b.width];
        r.area = [clampN(Math.min(a[0], a[2]), 0, b.length), clampN(Math.min(a[1], a[3]), 0, b.width), clampN(Math.max(a[0], a[2]), 0, b.length), clampN(Math.max(a[1], a[3]), 0, b.width)];
      } else if (['spray', 'sprinkle', 'scrub'].includes(op)) {
        r.at = pt(o.at, b) || [b.length / 2, b.width / 2]; r.r = clampN(num(o.r, op === 'scrub' ? 5 : 4), 1.5, 10);
        if (op === 'spray' && piece === 'part') {
          r.with = flat(o.with).toLowerCase() === 'lube' ? 'lube' : 'cleaner';
          if (r.with === 'lube' && b.part === 'disc') issues.push(`${where}: không xịt dầu lên đĩa phanh.`);
        }
      } else if (op === 'wipe') {
        const a = Array.isArray(o.area) && o.area.length >= 4 ? o.area.map(x => num(x, 0)) : [0, 0, b.length, b.width];
        r.area = [clampN(Math.min(a[0], a[2]), 0, b.length), clampN(Math.min(a[1], a[3]), 0, b.width), clampN(Math.max(a[0], a[2]), 0, b.length), clampN(Math.max(a[1], a[3]), 0, b.width)];
      } else if (op === 'tape') {
        r.from = pt(o.from, b) || [0.5, b.width / 2]; r.to = pt(o.to, b) || [b.length - 0.5, b.width / 2];
        if (Math.hypot(r.to[0] - r.from[0], r.to[1] - r.from[1]) < 1) issues.push(`${where}: băng dính quá ngắn.`);
      } else if (op === 'paint') {
        const a = Array.isArray(o.area) && o.area.length >= 4 ? o.area.map(x => num(x, 0)) : [0, 0, b.length, b.width];
        const u0 = clampN(Math.min(a[0], a[2]), 0, b.length), u1 = clampN(Math.max(a[0], a[2]), 0, b.length);
        const v0 = clampN(Math.min(a[1], a[3]), 0, b.width), v1 = clampN(Math.max(a[1], a[3]), 0, b.width);
        if (u1 - u0 < 1 || v1 - v0 < 1) issues.push(`${where}: vùng sơn quá nhỏ.`);
        r.area = [u0, v0, u1, v1]; const c = flat(o.color).toLowerCase(); r.color = PAINTS.includes(c) ? c : 'paint_white';
      } else if (op === 'peel') {
        r.tape = clampN(Math.round(num(o.tape, 1)) || 1, 1, 9);
      } else if (op === 'strip') {
        r.end = flat(o.end) === 'left' ? 'left' : 'right';
        r.length = clampN(num(o.length, 1.1), 0.4, b.length * 0.4);
        if (o.at != null) r.at = clampN(num(o.at, b.length), 0, b.length);
      } else if (op === 'fitting') {
        r.end = flat(o.end) === 'left' ? 'left' : 'right';
        const types = piece === 'cable' ? ['wago', 'cap', 'sleeve'] : ['coupling', 'elbow', 'tee'];
        r.type = types.includes(flat(o.type).toLowerCase()) ? flat(o.type).toLowerCase() : types[0];
        if (o.at != null) r.at = clampN(num(o.at, b.length), 0, b.length);
      } else if (op === 'join') {
        const to = byId.get(flat(o.to).toUpperCase());
        if (!to || to === b) { issues.push(`${where}: «join» cần «to» là một tấm khác.`); return null; }
        r.to = to.id; r.how = pipe ? 'end' : (['end', 'corner', 'side', 'stack'].includes(flat(o.how)) ? flat(o.how) : 'end');
      } else if (op === 'note' || op === 'check') {
        r.text = flat(o.text).slice(0, op === 'note' ? 30 : 22);
        if (op === 'note' && !r.text) return null;
        const at = pt(o.at, b); if (at) r.at = at;
      }
      return r;
    };
    const steps = [];
    const introSay = (Array.isArray(intro && intro.say) ? intro.say : [intro && intro.say]).map(sentence).filter(Boolean).filter(s => !/^(trick|project) number/i.test(s));
    if (!introSay.length) issues.push(`${tag}: «intro» thiếu lời đọc.`);
    steps.push({ key: 'intro', label: null, say: [`Trick number ${NUM[n] || n}.`, ...introSay.slice(0, 2)], do: [] });
    middle.slice(0, 7).forEach((s, i) => {
      const k = i + 1, where = `${tag}, bước ${k}`;
      let say = (Array.isArray(s.say) ? s.say : [s.say]).map(sentence).filter(Boolean).slice(0, 3);
      if (!say.length) issues.push(`${where}: thiếu lời đọc.`);
      else if (!new RegExp(`^step ${NUM[k]}\\b`, 'i').test(say[0])) {
        const rest = say[0].replace(/^step\s+\w+\s*[,:.]?\s*/i, '');
        say[0] = `Step ${NUM[k]}, ${rest.charAt(0).toLowerCase()}${rest.slice(1)}`;
      }
      const ops = (Array.isArray(s.do) ? s.do : []).slice(0, 3).map(o => fixOp(o, where)).filter(Boolean);
      if (!ops.length) issues.push(`${where}: «do» cần ít nhất một thao tác trong bộ thao tác.`);
      steps.push({ key: 's' + k, label: flat(s.label).slice(0, 28) || CAP(flat(say[0]).replace(/^step \w+,\s*/i, '').split(/[,.]/)[0]).slice(0, 26), say, ...(flat(s.extra) ? { extra: sentence(s.extra).slice(0, 200) } : {}), do: ops });
    });
    const resSay = (Array.isArray(result && result.say) ? result.say : [result && result.say]).map(sentence).filter(Boolean).slice(0, 3);
    if (!resSay.length) issues.push(`${tag}: «result» thiếu lời đọc.`);
    let resDo = (Array.isArray(result && result.do) ? result.do : []).slice(0, 2).map(o => fixOp(o, `${tag}, kết quả`)).filter(Boolean).filter(o => ['check', 'note'].includes(o.op));
    if (!resDo.some(o => o.op === 'check')) resDo = [...resDo, { op: 'check', text: '', board: boards[0] ? boards[0].id : 'A' }];
    steps.push({ key: 'result', label: null, say: resSay, do: resDo });
    const total = steps.reduce((s, st) => s + st.say.reduce((a, l) => a + words(l), 0), 0);
    if (total < 60) issues.push(`${tag}: lời đọc quá ngắn (${total} từ), cần 130–190 từ.`);
    // phần bỏ phải được đánh X trước khi cưa
    const ops = steps.flatMap(s => s.do);
    if (ops.some(o => o.op === 'cut') && !ops.some(o => o.op === 'x')) issues.push(`${tag}: có cưa nhưng chưa đánh X phần bỏ trước khi cưa.`);
    if (piece === 'bed') {
      const holes = ops.filter(o => o.op === 'dig');
      for (const o of ops.filter(o => o.op === 'plant' || o.op === 'seed'))
        if (!holes.some(h => h.board === o.board && Math.hypot(h.at[0] - o.at[0], h.at[1] - o.at[1]) <= 3)) issues.push(`${tag}: «${o.op}» ở [${o.at.join(', ')}] chưa có lỗ đào («dig») ở đó trước.`);
    }
    if (piece === 'surface') {
      if (!ops.some(o => o.op === 'scrub' || o.op === 'wipe')) issues.push(`${tag}: mẹo dọn dẹp cần «scrub» hoặc «wipe» để làm sạch vết bẩn.`);
      if (!boards.some(b => b.stains && b.stains.length)) issues.push(`${tag}: mặt phẳng cần «stains» (vết bẩn có sẵn) để thấy vấn đề trước.`);
      for (const b of boards) for (const st of b.stains || []) {
        const cl = ops.some(o => o.board === b.id && ((o.op === 'wipe' && st.at[0] >= o.area[0] - 1 && st.at[0] <= o.area[2] + 1 && st.at[1] >= o.area[1] - 1 && st.at[1] <= o.area[3] + 1) ||
          (o.op === 'scrub' && Math.hypot(st.at[0] - o.at[0], st.at[1] - o.at[1]) <= o.r + 3)));
        if (!cl) issues.push(`${tag}: vết bẩn ở [${st.at.join(', ')}] trên ${b.id} chưa được chà hoặc lau sạch.`);
      }
    }
    if (piece === 'panel') {
      if (!ops.some(o => o.op === 'paint')) issues.push(`${tag}: mẹo sơn cần ít nhất một «paint».`);
      const nt = ops.filter(o => o.op === 'tape').length;
      if (ops.some(o => o.op === 'peel' && o.tape > nt)) issues.push(`${tag}: «peel» bóc băng chưa dán.`);
    }
    const tools = (Array.isArray(raw && raw.tools) ? raw.tools : []).map(flat).filter(Boolean).slice(0, 5).map(t => t.slice(0, 16));
    return { tip: { ...(piece === 'pipe' ? { place: PLACES[outlineTip.place] ? outlineTip.place : PLACE_KEYS[(n - 1) % PLACE_KEYS.length] } : {}), title: outlineTip.title, short: outlineTip.short || outlineTip.title.toUpperCase(), tools: tools.length ? tools : (piece === 'part' ? ['Wrench', 'Wire brush', 'Rag'] : piece === 'bed' ? ['Trowel', 'Tape', 'Watering can'] : piece === 'surface' ? ['Baking soda', 'Vinegar', 'Sponge', 'Cloth'] : piece === 'panel' ? ['Pencil', 'Masking tape', 'Brush'] : piece === 'cable' ? ['Cable', 'Tape', 'Marker', 'Wire stripper'] : pipe ? ['PVC pipe', 'Tape', 'Marker', 'Hacksaw'] : ['Tape', 'Pen', 'Saw']), boards, steps }, issues };
  }

  function assemble(outline, tips) {
    const n = outline.tips.length, noun = GENRES[genreOf(outline.genre)].noun, unit = GENRES[genreOf(outline.genre)].unit || 'TRICK';
    const words3 = outline.hookText.words.length >= 2 ? outline.hookText.words : ['A PEN', 'A SAW', 'SMART IDEAS'];
    return {
      title: outline.title, units: outline.units, unit,
      hook: outline.hook.map((t, i) => ['h' + (i + 1), sentence(t)]),
      hookText: { big: `${n} ${noun}\n${unit}S`, words: words3, teaser: '#' + n, teaserText: outline.hookText.teaserText || outline.tips[n - 1].title.toUpperCase().slice(0, 24) },
      outro: outline.outro.map((t, i) => ['z' + (i + 1), sentence(t)]),
      outroTitle: `${n} ${noun} ${unit}S`,
      tips: outline.tips.map(t => tips.get(t.n))
    };
  }

  // Mọi câu cần đọc (để làm giọng Chatterbox trước khi dựng).
  function spoken(script) {
    const out = [...script.hook.map(x => x[1])];
    for (const t of script.tips) for (const s of t.steps) { out.push(...s.say); if (s.extra) out.push(s.extra); }
    out.push(...script.outro.map(x => x[1]));
    return [...new Set(out.filter(Boolean))];
  }

  const slug = s => flat(s).toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 48) || 'meo';

  function uploadTexts(outline) {
    const u = outline.upload, chapters = outline.tips.map(t => `${t.n}. ${t.title}`).join('\n');
    const long = [u.title, '', u.description, '', 'Tricks in this video:', chapters, '', u.hashtags.join(' '), '', 'Tags: ' + u.tags.join(', '), '', CREDIT].join('\n');
    const shorts = outline.tips.map(t => [`SHORT ${String(t.n).padStart(2, '0')}`, `${t.title} #shorts`, `${t.idea}`, `Full video: ${u.title}`, [...(u.shortsHashtags.length ? u.shortsHashtags : ['#shorts', GENRES[genreOf(outline.genre)].tag]), ...u.hashtags.slice(0, 3)].join(' '), CREDIT].join('\n')).join('\n\n');
    return { long, shorts };
  }

  // Ảnh bìa: bàn gỗ như ảnh chụp thật với số to được xem gấp đôi nền thảm xanh (số liệu kênh 31/12); gỗ bàn phải sẫm hẳn để miếng gỗ không lẫn vào.
  function thumbScene(g) {
    return g.piece === 'surface' ? { en: 'a bright warm kitchen counter', vi: 'mặt bếp sáng ấm' }
      : g.piece === 'bed' ? { en: 'a sunny garden with rich brown soil', vi: 'vườn nắng ấm, đất nâu' }
        : g.piece === 'part' ? { en: 'a black rubber workshop mat', vi: 'thảm cao su đen trong xưởng' }
          : { en: 'a very dark walnut wooden workbench, the pale pine pieces standing out sharply against it', vi: 'bàn thợ gỗ màu sẫm, miếng gỗ sáng nổi rõ' };
  }

  function thumbPrompts(outline) {
    const g = GENRES[genreOf(outline.genre)], pc = g.piece, scene = thumbScene(g).en;
    const thing = pc === 'fit' ? 'a cherry wood trim wrapped perfectly around a wall niche with tight 45 degree joints' : pc === 'part' ? 'a shiny motorbike brake disc with a wrench on one bolt and a clean chain' : pc === 'bed' ? 'a young tomato plant, a trowel and a green watering can' : pc === 'surface' ? 'a yellow sponge and a spray bottle on a surface that is half greasy, half sparkling clean' : pc === 'panel' ? 'a paint brush and blue masking tape on a two-tone painted panel' : pc === 'pipe' ? 'a white PVC pipe joint spraying a jet of water, a grey coupling and a red hacksaw' : pc === 'cable' ? 'a wire stripper, a stripped red wire with bare copper and a lever connector' : 'a pencil, a steel ruler and a compass on a pine board';
    const kind = g.noun.toLowerCase();
    const style = `Style: photorealistic photo, not a 3D render, ${scene}, warm bright light, real human hands, high contrast. A reference image, if attached, only shows the technique: do not copy its background or rendering style.`;
    const long = outline.thumbs.long.length ? outline.thumbs.long : [`YouTube thumbnail, two hands with ${thing}, a huge yellow number "${outline.tips.length}" with a black outline, big bold text "${g.noun} ${g.unit || 'TRICK'}S", a green check mark`];
    const shorts = outline.tips.map((t, i) => outline.thumbs.shorts[i] || `Vertical 9:16 thumbnail of a ${kind} trick: ${t.title}, a hand holding a pencil or tool, huge bold yellow text "${t.short.replace(/\n/g, ' ')}"`);
    const fmt = list => list.map((p, i) => `PROMPT ${String(i + 1).padStart(2, '0')}\n${String(p).trim().replace(/[.\s]+$/, '')}. ${style}`).join('\n\n') + '\n';
    return { '16x9': fmt(long), '9x16': fmt(shorts) };
  }

  return { BATCH, MIN_TIPS, MAX_TIPS, DEF_TIPS, OPS, WOODS, GENRES, REPAIRS, PLACES, CREDIT, options, sameTrick, freshCases, extractJson, buildOutlineInstruction, parseOutline, buildTipsInstruction, parseTips, normalizeTip, assemble, spoken, slug, uploadTexts, thumbPrompts, words };
}));
