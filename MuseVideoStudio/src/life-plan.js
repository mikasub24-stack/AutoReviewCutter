/* Tab «Truyện đời thường»: lập kế hoạch truyện.
   Muse viết truyện thành JSON (dàn ý → từng lượt vài cảnh) bằng một BỘ TỪ VỰNG CỐ ĐỊNH (bối cảnh, vai, tư thế, nét mặt) để bộ vẽ canvas (life-draw.js)
   vẽ được; file này: tùy chọn, soạn lời nhờ Muse, đọc + chuẩn hóa JSON, dựng dòng thời gian theo độ dài giọng đọc, phụ đề, gói đăng YouTube.
   Không dùng DOM/Node API nên chạy được ở tiến trình chính, giao diện và kiểm thử. */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.lifePlan = factory();
})(typeof window !== 'undefined' ? window : globalThis, function () {
  'use strict';

  const MIN_MINUTES = 6, MAX_MINUTES = 25, DEFAULT_MINUTES = 12;
  const SCENE_SECONDS = 22;            // một cảnh dài khoảng ngần này giây (lời đọc ~55 từ)
  const BATCH = 4;                     // số cảnh Muse viết chi tiết mỗi lượt
  const NARRATION_MIN = 38, NARRATION_MAX = 95;
  const LEAD = 0.5, TAIL = 0.7;        // lặng trước lời đọc / sau lời đọc của mỗi cảnh (giây)
  const FPS = 30;
  const DONE_LINE = /^\W*MSDONE[0-9a-f]+\W*$/i;

  // ---------------------------------------------------------------- từ vựng (phải khớp life-draw.js / life-places.js; có test đối chiếu)
  const ROLES = {
    elder_man: 'người đàn ông lớn tuổi, tóc bạc, áo len xanh, khăn quàng vàng, túi đeo chéo (thường là người kể «me»)',
    elder_woman: 'người phụ nữ lớn tuổi, tóc bạc ngắn, áo xanh lục, có gậy (người kể «me» nếu người kể là nữ)',
    young_man: 'chàng trai trẻ, áo hoodie xám, ba lô, tai nghe',
    young_woman: 'cô gái trẻ, tóc dài, áo hồng',
    man: 'người đàn ông trung niên (áo màu ngẫu nhiên)',
    woman: 'người phụ nữ trung niên, tóc dài (áo màu ngẫu nhiên)',
    friend: 'bà bạn già đeo kính, khăn đỏ, tóc bạc',
    clerk: 'nhân viên (áo sơ mi sáng, thẻ đeo cổ, tóc búi): thu ngân, lễ tân, bác sĩ, thầy cô…',
    colleague: 'đồng nghiệp trẻ (tóc đuôi ngựa)',
    child: 'đứa trẻ nhỏ'
  };
  const ROLE_ALIAS = { narrator: 'elder_man', me: 'elder_man', grandpa: 'elder_man', old_man: 'elder_man', elderly_man: 'elder_man', grandfather: 'elder_man', grandma: 'elder_woman', grandmother: 'elder_woman', old_woman: 'elder_woman', elderly_woman: 'elder_woman', boy: 'young_man', teen: 'young_man', teenager: 'young_man', girl: 'young_woman', waiter: 'man', waitress: 'woman', friend_woman: 'friend', staff: 'clerk', cashier: 'clerk', receptionist: 'clerk', doctor: 'clerk', nurse: 'clerk', teacher: 'clerk', kid: 'child', son: 'man', daughter: 'young_woman', husband: 'elder_man', wife: 'elder_woman', neighbor: 'man', neighbour: 'man', stranger: 'man', boss: 'man', manager: 'man', granddaughter: 'child', grandson: 'child' };

  const FACES = { neutral: 'bình thường', smile: 'cười mỉm', grin: 'cười tươi/cười gượng', surprise: 'ngạc nhiên', worried: 'lo lắng', stiff: 'gượng gạo/ngượng', sad: 'buồn', laugh: 'cười phá lên (nhắm mắt)', think: 'suy nghĩ', sleepy: 'nhắm mắt/mệt/ngủ gật' };
  const FACE_ALIAS = { happy: 'smile', glad: 'smile', shocked: 'surprise', surprised: 'surprise', embarrassed: 'stiff', awkward: 'stiff', angry: 'stiff', upset: 'sad', tired: 'sleepy', laughing: 'laugh', thoughtful: 'think', nervous: 'worried', warm: 'smile', proud: 'smile', calm: 'neutral', curious: 'think' };

  // sit = tư thế ngồi; rail = cần tay vịn (chỉ tàu); table = cần mặt bàn (chỉ quán ăn, văn phòng)
  const POSES = {
    stand: { d: 'đứng thả lỏng' }, stand_rail: { d: 'đứng, một tay nắm tay vịn', rail: 1 }, stand_cup: { d: 'đứng cầm cốc cà phê' }, stand_rail_cup: { d: 'đứng nắm tay vịn, tay kia cầm cốc', rail: 1 },
    stand_sip: {d:'đứng nhấp một ngụm rồi hạ cốc'}, sit_sip: {sit:1,d:'ngồi nhấc cốc, nhấp một ngụm rồi hạ tay'},
    stand_phone: { d: 'đứng cúi nhìn điện thoại' }, sit: { d: 'ngồi, tay đặt lên đùi', sit: 1 }, sit_phone: { d: 'ngồi cúi nhìn điện thoại', sit: 1 }, sit_table: { d: 'ngồi, hai tay đặt lên bàn', sit: 1, table: 1 },
    sit_cup: { d: 'ngồi cầm cốc trên bàn', sit: 1, table: 1 }, offer: { d: 'đưa tay mời («mời bác ngồi», «đây ạ»)' }, offer_seated: { d: 'ngồi, với tay ra phía trước', sit: 1, table: 1 }, wave: { d: 'vẫy tay (chào, hoặc «không cần đâu»)' },
    wave_rail_cup: { d: 'vẫy tay bằng tay rảnh, tay kia giữ cốc', rail: 1 }, shrug: { d: 'nhún vai, xòe hai tay' }, point: { d: 'giơ tay chỉ / đang giải thích' }, chest: { d: 'đặt tay lên ngực (xúc động, chân thành)' },
    hold_up: { d: 'giơ một vật lên cho người khác xem' }, sit_hold_up: { d: 'ngồi, giơ một vật lên', sit: 1, table: 1 }, hold_photo: { d: 'hai tay cầm tấm ảnh' }, walk: { d: 'đi bộ' }, walk_cane: { d: 'đi bộ chống gậy' },
    drop_bag: { d: 'đánh rơi túi giấy có cam, chỉ dùng ở cảnh có túi thật' }, pick_up: { d: 'cúi nhặt túi vừa rơi trong cùng cảnh' }, give_bag: { d: 'đưa túi cho người đối diện sau khi đã nhặt trong cùng cảnh' },
    stand_cane: { d: 'đứng chống gậy' }, walk_bag: { d: 'đi bộ xách túi' }, stand_bag: { d: 'đứng xách túi' }, hold_menu: { d: 'ngồi cầm thực đơn', sit: 1, table: 1 }, hug_self: { d: 'tự ôm vai (lạnh, cô đơn)' }, sit_slump: { d: 'ngồi gục xuống, mệt mỏi', sit: 1 }
  };
  const POSE_ALIAS = { standing: 'stand', sitting: 'sit', holding_rail: 'stand_rail', hold_rail: 'stand_rail', hold_cup: 'stand_cup', coffee: 'stand_cup', phone: 'sit_phone', look_phone: 'stand_phone', offer_seat: 'offer', gesture: 'offer', refuse: 'wave', say_no: 'wave', shake: 'wave', walking: 'walk', cane: 'walk_cane', talk: 'point', eat: 'sit_table', drink: 'sit_sip', read_menu: 'hold_menu', show: 'hold_up', photo: 'hold_photo', hand_on_chest: 'chest' };
  // Tư thế đứng tương đương khi tư thế ngồi không có chỗ ngồi; tư thế thay thế khi bối cảnh không có tay vịn / mặt bàn.
  const STAND_OF = { sit: 'stand', sit_phone: 'stand_phone', sit_table: 'stand', sit_cup: 'stand_cup', sit_sip:'stand_sip', offer_seated: 'offer', sit_hold_up: 'hold_up', hold_menu: 'stand', sit_slump: 'hug_self' };
  const NO_RAIL = { stand_rail: 'stand', stand_rail_cup: 'stand_cup', wave_rail_cup: 'wave' };
  const NO_TABLE = { sit_table: 'sit', sit_cup: 'sit', offer_seated: 'sit', sit_hold_up: 'sit', hold_menu: 'sit' };

  const FX = ['question', 'exclaim', 'idea', 'sweat', 'heart', 'sparkle'];
  const CAMS = { push: 'máy quay tiến lại gần dần', pull: 'máy quay lùi ra xa dần', pan_l: 'lia từ phải sang trái', pan_r: 'lia từ trái sang phải', hold: 'đứng yên', close: 'cận mặt ở cuối cảnh (cho khoảnh khắc xúc động)' };
  const TODS = { morning: 'sáng sớm', day: 'ban ngày', evening: 'hoàng hôn', night: 'ban đêm' };
  const MOODS = { warm: 'ấm áp', cool: 'lạnh/buồn', sad: 'buồn', '': 'trung tính' };

  const seq = (prefix, n) => Array.from({ length: n }, (_, i) => prefix + (i + 1));
  const PLACES = {
    train: { label: 'toa tàu điện buổi đi làm', seats: seq('seat', 8), stands: [...seq('stand', 5), 'door'], rail: 1, extras: 1 },
    cafe: { label: 'quán cà phê / quán ăn (có bàn, cửa sổ nhìn ra phố)', seats: seq('seat', 4), stands: [...seq('stand', 3), 'door'], table: 1 },
    home: { label: 'trong nhà (phòng khách có ghế sofa, gương, kệ ảnh)', seats: seq('sofa', 3), stands: [...seq('stand', 5), 'door'] },
    office: { label: 'văn phòng / nơi làm việc (bàn làm việc, cửa sổ, bảng ghim)', seats: seq('seat', 2), stands: [...seq('stand', 4), 'door'], table: 1 },
    museum: { label: 'phòng triển lãm / thư viện / nơi trang nghiêm (tranh trên tường, ghế dài)', seats: seq('seat', 2), stands: [...seq('stand', 5), 'door'] },
    street: { label: 'vỉa hè phố (cửa hàng, cột đèn, trạm xe buýt có ghế)', seats: seq('seat', 2), stands: [...seq('stand', 5), 'door'] },
    park: { label: 'công viên (cây, lối đi, ghế đá)', seats: seq('seat', 3), stands: seq('stand', 5) },
    kitchen: { label: 'bếp / bàn ăn trong nhà, tủ bếp và bồn rửa', seats: seq('seat', 2), stands: [...seq('stand', 4), 'door'], table: 1 },
    bedroom: { label: 'phòng ngủ, giường và tủ đầu giường', seats: seq('seat', 2), stands: [...seq('stand', 4), 'door'] },
    porch: { label: 'hiên nhà nhìn ra hàng rào, chậu cây', seats: seq('seat', 2), stands: [...seq('stand', 4), 'door'] },
    clinic: { label: 'phòng chờ khám, quầy tiếp đón và đồng hồ', seats: seq('seat', 2), stands: [...seq('stand', 4), 'door'] },
    market: { label: 'chợ ngoài trời với các quầy rau quả', seats: seq('seat', 2), stands: [...seq('stand', 4), 'door'] },
    classroom: { label: 'lớp học cũ, bảng phấn và bàn học', seats: seq('seat', 2), stands: [...seq('stand', 4), 'door'], table: 1 },
    library: { label: 'thư viện và phòng đọc, kệ sách cao', seats: seq('seat', 2), stands: [...seq('stand', 4), 'door'], table: 1 },
    lakeside: { label: 'bờ hồ có cầu gỗ, lau sậy và nước', seats: seq('seat', 2), stands: [...seq('stand', 4), 'door'] },
    workshop: { label: 'xưởng sửa đồ, bàn dụng cụ và kệ phụ tùng', seats: seq('seat', 2), stands: [...seq('stand', 4), 'door'] },
    garden: { label: 'vườn nhà, giàn dây leo và luống rau', seats: seq('seat', 2), stands: [...seq('stand', 4), 'door'] }
  };
  const PLACE_ALIAS = { kitchen: 'kitchen', bedroom: 'bedroom', livingroom: 'home', living_room: 'home', house: 'home', apartment: 'home', room: 'home', hallway: 'home', bus: 'train', subway: 'train', metro: 'train', station: 'train', tram: 'train', commute: 'train', restaurant: 'cafe', diner: 'cafe', bakery: 'cafe', coffee_shop: 'cafe', coffeeshop: 'cafe', shop: 'cafe', store: 'cafe', bar: 'cafe', pub: 'cafe', canteen: 'cafe', workplace: 'office', school: 'classroom', classroom: 'classroom', clinic: 'clinic', hospital: 'clinic', bank: 'office', reception: 'office', gallery: 'museum', library: 'library', church: 'museum', hall: 'museum', theater: 'museum', theatre: 'museum', temple: 'museum', road: 'street', sidewalk: 'street', city: 'street', market: 'market', town: 'street', bus_stop: 'street', village: 'street', crosswalk: 'street', garden: 'garden', playground: 'park', beach: 'park', lake: 'lakeside', forest: 'park', yard: 'garden', cemetery: 'park', outdoors: 'park', dining_room: 'kitchen', diningroom: 'kitchen', front_porch: 'porch', veranda: 'porch', patio: 'porch', grocery_store: 'market', farmers_market: 'market', bookstore: 'library', garage: 'workshop', workshop: 'workshop', lakeshore: 'lakeside', lake_shore: 'lakeside', vegetable_patch: 'garden', waiting_room: 'clinic' };

  const CATEGORIES = [
    { id: 'kindness', label: 'Lòng tốt giữa người lạ', ask: 'một khoảnh khắc tử tế nhỏ giữa hai người xa lạ khiến người kể nghĩ mãi' },
    { id: 'aging', label: 'Cảm giác già đi', ask: 'quyền tự quyết, niềm vui mới, thay đổi thói quen hoặc một giới hạn thực tế sau 60' },
    { id: 'family', label: 'Gia đình & con cháu', ask: 'quan hệ gia đình hôm nay: kỳ vọng, việc nhà, ranh giới, tiền nong, chăm sóc, hoặc một niềm vui chung' },
    { id: 'friends', label: 'Bạn cũ', ask: 'tình bạn lâu năm đang tiếp diễn: làm chung, bất đồng, san sẻ, hoặc thử điều mới cùng nhau' },
    { id: 'work', label: 'Công việc & nghỉ hưu', ask: 'việc làm, nghề tay trái, tình nguyện hoặc một vai trò mới sau nghỉ hưu' },
    { id: 'memory', label: 'Kỷ vật & ký ức', ask: 'một vật, nơi hoặc thói quen có quá khứ nhưng làm thay đổi một việc cụ thể trong hiện tại' }
  ];
  const categoryOf = id => CATEGORIES.find(c => c.id === String(id || '')) || null;

  // Mỗi thẻ thay đổi cả tình huống, nhịp kể và bố cục cảnh. Hạt giống là gợi ý, không phải tiêu đề cố định.
  const STORY_DECK = [
    ['house','Gia đình: ai được quyền quyết định?', 'family aging', 'kitchen porch', 'đối thoại', 'Căng nhưng công bằng. Mở bằng một quyết định đã được người khác sắp sẵn. Hai bên đều có lý. Một đề nghị mới đổi cuộc nói chuyện; kết bằng hành động cụ thể, không hòa giải một cách dễ dãi.'],
    ['market','Hài đời thường ở chợ', 'kindness aging', 'market street', 'leo thang hài', 'Bắt đầu bằng việc rất đơn giản bất ngờ đi sai hướng. Ba lần xử lý, mỗi lần tự tạo rắc rối mới. Người kể tự thấy mình buồn cười. Kết bằng cú gọi lại một chi tiết ở đầu, không giảng bài.'],
    ['class','Thử học một thứ hoàn toàn mới', 'aging work', 'classroom workshop', 'thử rồi sửa', 'Mở ngay lúc lần thử đầu tiên hỏng trước mặt người khác. Cho thấy lần thử thứ hai khác gì. Đích đến là một tiến bộ nhỏ nhìn thấy được, không phải chiến thắng phi thường.'],
    ['rain','Hai người lạ chung một việc', 'kindness friends', 'street cafe', 'đồng hành', 'Đặt hai người không quen vào một phiền toái trong hiện tại. Mỗi người giải được một nửa vấn đề. Đổi khoảng cách bằng việc họ cùng làm thay vì dùng lời cảm động.'],
    ['repair','Một ngày sửa đồ có chuyện', 'work memory kindness', 'workshop home', 'lần theo manh mối', 'Mở bằng hỏng hóc hoặc chi tiết không khớp. Các dấu hiệu vật lý dẫn tới việc hiểu sai rồi hiểu lại. Kết bằng một vật dùng được hoặc một quyết định không sửa, không có người mất tích bất ngờ trở về.'],
    ['route','Đi một mình lần đầu', 'aging kindness', 'train lakeside', 'chuyến đi', 'Kể tiến theo chặng. Một lựa chọn nhỏ đổi đường đi; người kể chủ động chọn bước tiếp theo. Đích đến không cần lớn. Kết bằng một hình ảnh ở nơi đến, không phải cảnh nhớ người cũ.'],
    ['table','Bữa ăn nói chuyện khó', 'family friends', 'kitchen cafe', 'chờ nói ra', 'Mọi chuyện tiến triển trong một bữa ăn; dùng những khoảng ngừng, việc dọn món, một câu bị ngắt. Đến lúc nhân vật tự nói điều đã né tránh. Kết có thể để lại chút ngượng hoặc khoảng cách.'],
    ['garden','Hai người muốn hai cách làm', 'family friends work', 'garden porch', 'đổi vai', 'Mở bằng một việc hai người tranh nhau làm theo hai cách. Để người tưởng mạnh nhất gặp khó và người ít được nghe tìm ra cách khác. Kết bằng vật họ làm cùng nhau.'],
    ['counter','Một ranh giới ở nơi làm việc', 'work aging', 'office street', 'một ca làm', 'Mở ở một việc sắp đến hạn. Dùng diễn biến theo đồng hồ trong một ca làm hoặc buổi tình nguyện. Nhân vật phải chọn điều mình nhận và điều mình từ chối. Kết bằng thay đổi nhỏ, đo được.'],
    ['library','Bí ẩn nhỏ ở thư viện', 'memory kindness', 'library museum', 'tìm hiểu', 'Mở với câu hỏi từ một sự việc hiện tại, không dùng lá thư hay sách tự quay về. Manh mối sau chỉnh lại cách hiểu manh mối trước. Kết sáng tỏ bằng một việc có thể vẽ.'],
    ['bench','Tình bạn vẫn diễn ra hôm nay', 'friends aging', 'park lakeside', 'lời qua tiếng lại', 'Hai người bạn vẫn gặp đều nhưng bất đồng về một việc đang xảy ra. Một cuộc đi bộ hay việc chung cho mỗi người thời gian đổi ý. Không dùng cú gặp lại sau nhiều năm.'],
    ['shift','Một vai trò mới sau nghỉ hưu', 'work kindness', 'museum office', 'thay vai trong nhóm', 'Người kể định giúp một việc nhỏ nhưng thử làm theo cách cũ và fail. Một người ít được để ý góp phần giải quyết. Kết bằng việc người kể nhận một vai trò khác, nhẹ đi chứ không phải được ca ngợi.'],
    ['clinic','Muốn được tự lên tiếng', 'aging family kindness', 'clinic street', 'căng thẳng yên lặng', 'Người khác liên tục trả lời thay nhân vật. Cho thấy họ có lý do chứ không biến họ thành phản diện. Nhân vật lấy lại quyền lên tiếng bằng một câu cụ thể. Không đưa lời khuyên y khoa.'],
    ['passing','Một món đồ đi tiếp', 'memory family', 'bedroom workshop', 'hai mốc thời gian', 'Một món đồ đang được dùng, cho đi hoặc giữ lại. Có thể đối chiếu đúng một ký ức ngắn nếu giúp thay đổi việc làm hôm nay. Kết bằng vật đổi công dụng hoặc đổi chủ, không bằng việc tìm lại tình cũ.'],
    ['performance','Việc nhỏ có khán giả', 'friends family work', 'classroom park', 'tập dượt rồi ứng biến', 'Mở khi một việc đã tập kỹ bất ngờ không diễn ra như dự tính. Để mỗi người góp một tay thật khác. Kết bằng khoảnh khắc đứng chung, vui mà không sến.'],
    ['prices','Tiền bạc không phải điều duy nhất', 'family work aging', 'market office', 'ngã giá đời thường', 'Cho một con số hoặc giới hạn rõ ràng ngay đầu. Hai giải pháp đều có cái mất. Để nhân vật đổi điều kiện của cuộc mặc cả thay vì tìm tiền bất ngờ. Không đưa lời khuyên tài chính.'],
    ['empty','Chỗ trống được dùng khác đi', 'memory friends aging', 'porch garden', 'một ngày đổi thói quen', 'Mở với việc thường ngày bỗng không còn cần làm. Theo các mốc trong cùng một ngày khi nhân vật thử thay đổi. Có thể kết bằng sự nhẹ nhõm hoặc niềm vui nhỏ, không bắt buộc buồn.'],
    ['turnabout','Nhờ giúp mà thành giúp lại', 'kindness memory family', 'home street', 'đổi chiều', 'Mở khi người kể được nhờ một việc nhỏ, sau đó lộ ra họ cũng đang cần giúp. Người kia giúp theo cách không báo trước nhưng hợp lý. Hai người thay đổi bằng hành động, không kết bằng diễn văn.']
  ].map(([id, label, groups, places, rhythm, direction]) => Object.freeze({ id, label, groups: groups.split(' '), places: places.split(' '), rhythm, direction }));
  const recipeOf = id => STORY_DECK.find(r => r.id === id) || null;

  function storyHistory(runs) {
    return (Array.isArray(runs) ? runs : []).filter(r => r && (r.storyRecipe || r.id || r.title || r.topic || r.premise || r.hook || r.opening || r.turn))
      .map(r => ({
        id: recipeOf(r.storyRecipe || r.id)?.id || '',
        title: flat(r.title || r.topic).slice(0, 140), hook: flat(r.hook).slice(0, 160),
        premise: flat(r.premise).slice(0, 220), turn: flat(r.turn).slice(0, 180),
        opening: Object.hasOwn(PLACES, r.opening) ? r.opening : '',
        createdAt: Number(r.createdAt) || 0
      })).sort((a,b) => b.createdAt - a.createdAt).slice(0, 36);
  }

  function selectRecipe({ category = '', history = [] } = {}) {
    const pool = STORY_DECK.filter(r => !categoryOf(category) || r.groups.includes(category));
    const last = r => { const i = history.findIndex(h => h.id === r.id); return i < 0 ? Infinity : i; };
    const visualCost = r => {
      const recent = history.slice(0, 3);
      return recent.reduce((cost, h, i) => {
        const old = recipeOf(h.id);
        return cost + (3-i) * ((r.places.includes(h.opening) ? 3 : 0) + (old?.places.some(p => r.places.includes(p)) ? 2 : 0));
      }, 0);
    };
    return [...pool].sort((a,b) => {
      const x = last(a), y = last(b);
      if (x < 2 || y < 2) return y === x ? 0 : y > x ? 1 : -1;
      if (Number.isFinite(x) !== Number.isFinite(y)) return Number.isFinite(x) ? 1 : -1;
      return visualCost(a) - visualCost(b) || (Number.isFinite(x) ? y-x : 0);
    })[0];
  }

  const ignored = new Set('the and this that when with from have been had after before years later old thing day they their said will there some could would never first about again into her his she him what were story than while how out life'.split(' '));
  const subjectWords = value => new Set((flat(value).toLowerCase().match(/[a-z0-9]+/g) || []).filter(x => x.length >= 3 && !ignored.has(x)));
  const sameSubject = (a, b) => {
    if (!a || !b) return false;
    const normal = t => flat(t).toLowerCase().replace(/[^a-z0-9 ]/g,'').replace(/ +/g,' ').trim();
    if (normal(a) && normal(a) === normal(b)) return true;
    const aa = subjectWords(a), bb = subjectWords(b);
    const matches = [...aa].filter(w => bb.has(w)).length;
    return matches >= 3 && matches / Math.max(aa.size, bb.size) >= .65;
  };
  const reunion = text => /(?:\b(?:letter|book|promise|train)\b.{0,44}\b(?:returned|came back|had not seen|after|years|decades)\b|\b(?:reunit\w*|met again|saw (?:him|her) again|old flame|long.lost)\b)/i.test(text);

  function outlineFreshness(outline, config) {
    const recipe = recipeOf(config.storyRecipe);
    if (!recipe || config.topic) return '';
    const history = config.history || [];
    if (history.some(r => sameSubject(r.title, outline.title) || sameSubject(r.hook, outline.hook) || sameSubject(r.premise, outline.premise) || sameSubject(r.turn, outline.turn)))
      return 'Ý tưởng, cú chuyển hoặc cách mở này quá giống tập đã làm. Đổi tình huống gốc và hệ quả, không chỉ đổi tên hoặc năm.';
    const start = [outline.title, outline.hook, outline.premise, ...outline.scenes.slice(0, 2).map(s => s.summary)].join(' ');
    if (reunion(start) && (recipe.id !== 'passing' || history.slice(0,5).some(h => reunion(h.title + ' ' + h.premise))))
      return 'Không lặp mô-típ vật cũ / người cũ quay lại sau nhiều năm. Mở bằng việc đang xảy ra và một việc nhân vật tự làm ngay hôm nay.';
    if (history.length >= 2 && history.slice(0,2).every(h => h.opening && h.opening === outline.scenes[0]?.place))
      return 'Đổi địa điểm mở: hai truyện gần nhất đã mở ở cùng nơi này. Chọn nơi cụ thể khác phù hợp tình huống.';
    if ([outline.premise, outline.turn, outline.payoff].some(t => words(t) < 6))
      return 'Bổ sung premise, turn và payoff bằng ba câu tiếng Anh khác nhau, nêu việc gì xảy ra, điều gì đổi hướng và việc nhân vật thật sự làm ở cuối.';
    if (new Set([outline.premise, outline.turn, outline.payoff].map(t => t.toLowerCase())).size !== 3)
      return 'premise, turn và payoff không thể là cùng một câu. Cho thấy hành động và hậu quả khác nhau.';
    if (words(outline.hook) < 5 || /^(?:hello|hi everyone|welcome back|life is |as i get older)/i.test(outline.hook))
      return 'Viết hook bằng câu nói hoặc hành động cụ thể ở cảnh 1. Không chào, không mở bằng triết lý chung.';
    return '';
  }

  // ---------------------------------------------------------------- tiện ích
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const flat = s => String(s == null ? '' : s).normalize('NFC').replace(/\s+/g, ' ').trim();
  const words = s => (flat(s).match(/[^\s]+/g) || []).length;
  const num = (v, fallback = null) => { const n = typeof v === 'string' ? Number(v.replace(/[,_\s]/g, '')) : Number(v); return Number.isFinite(n) ? n : fallback; };
  const key = s => flat(s).toLowerCase().replace(/[\s\-]+/g, '_').replace(/[^a-z0-9_]/g, '');
  const slug = s => key(s).slice(0, 24);
  const fixable = (message, fix) => Object.assign(Error(message), { fixable: true, fix });

  const STYLE_IDS = ['clear', 'flat', 'felt', 'paper', 'ink', 'water', 'crayon', 'film'];     // khớp life-draw.js STYLES; flat = «Hoạt hình phẳng» (mặc định)
  const BYLINE = 'The Quiet Years';
  const sceneCount = minutes => clamp(Math.round(clamp(num(minutes, DEFAULT_MINUTES), MIN_MINUTES, MAX_MINUTES) * 60 / SCENE_SECONDS), 8, 70);

  const FILM_SHOTS = ['wide', 'medium', 'close', 'two', 'insert'];
  const FILM_SOUNDS = ['steps', 'knock', 'notify', 'cup', 'setdown'];
  const filmMinutes = v => Number(v) === 20 ? 20 : 15;
  const filmCount = v => filmMinutes(v) === 20 ? 55 : 41;
  const isFilm = x => x?.mode === 'film2d';
  const filmPct = v => clamp(num(v, 0), 0, 100);
  const paceOf = v => ['quick','normal','linger'].includes(v) ? v : 'normal';

  function options(input = {}) {
    return {
      topic: flat(input.topic).slice(0, 300),               // để trống = Muse tự chọn đề tài
      category: categoryOf(input.category) ? String(input.category) : '',
      storyRecipe: !flat(input.topic) ? recipeOf(input.storyRecipe)?.id || '' : '',
      history: storyHistory(input.history),
      mode: isFilm(input) ? 'film2d' : 'story',
      minutes: isFilm(input) ? filmMinutes(input.minutes) : clamp(Math.round(num(input.minutes, DEFAULT_MINUTES)), MIN_MINUTES, MAX_MINUTES),
      narrator: ['man', 'woman'].includes(String(input.narrator || '')) ? String(input.narrator) : '',   // giới tính người kể; để trống = Muse chọn
      avoid: (Array.isArray(input.avoid) ? input.avoid : []).map(x => flat(x).slice(0, 120)).filter(Boolean).slice(0, 30),
      titles: (Array.isArray(input.titles) ? input.titles : []).map(x => flat(x).slice(0, 120)).filter(Boolean).slice(-12),
      voice: flat(input.voice).slice(0, 80),
      tempo: clamp(num(input.tempo, 1), .7, 1.3),
      music: String(input.music || '').slice(0, 600),
      musicVolume: clamp(num(input.musicVolume, .18), 0, 1),
      workers: clamp(Math.round(num(input.workers, 0)), 0, 16),
      style: STYLE_IDS.includes(String(input.style || '')) ? String(input.style) : 'flat',
      language: 'en'
    };
  }
  function problems(config) {
    const out = [];
    if (config.topic && config.topic.length < 5) out.push('Đề tài quá ngắn. Gõ rõ hơn (ví dụ: The first time someone offered me their seat) hoặc để trống cho Muse tự chọn.');
    return out;
  }

  // ---------------------------------------------------------------- chuẩn hóa tên theo từ vựng
  const placeKnown = name => Boolean(PLACES[key(name)] || PLACE_ALIAS[key(name)]);
  function placeOf(name) {
    const k = key(name);
    if (PLACES[k]) return k;
    if (PLACE_ALIAS[k]) return PLACE_ALIAS[k];
    for (const [alias, to] of Object.entries(PLACE_ALIAS)) if (k.includes(alias)) return to;
    for (const p of Object.keys(PLACES)) if (k.includes(p)) return p;
    return 'home';
  }
  // Chỉ sửa nhãn chung khi tên cảnh chỉ rõ một nơi cụ thể.
  const SPECIFIC_PLACE = [
    ['kitchen', /\b(?:kitchen|dining room|dinner table)\b/i],
    ['bedroom', /\b(?:bedroom|bedside)\b/i],
    ['porch', /\b(?:porch|veranda|patio)\b/i],
    ['clinic', /\b(?:clinic|hospital|doctor['’]s office)\b/i],
    ['market', /\b(?:market|produce stall|grocery store)\b/i],
    ['classroom', /\b(?:classroom|schoolroom)\b/i],
    ['library', /\b(?:library|reading room)\b/i],
    ['lakeside', /\b(?:lakeside|lake shore|shore of the lake|lakefront)\b/i],
    ['workshop', /\b(?:workshop|repair shop|garage)\b/i],
    ['garden', /\b(?:garden|vegetable patch|backyard)\b/i]
  ];
  const GENERIC_PLACE = new Set(['home', 'office', 'street', 'museum', 'park', 'cafe']);
  function precisePlace(raw) {
    const place = placeOf(raw && raw.place);
    if (!GENERIC_PLACE.has(place)) return place;
    const title = flat(raw && raw.title);
    const hits = SPECIFIC_PLACE.filter(([id, re]) => re.test(title) && !(place === 'cafe' && id === 'kitchen' && !/\bkitchen\b/i.test(title)));
    return hits.length === 1 ? hits[0][0] : place;
  }
  function storySeed(title) {
    let h = 2166136261;
    for (const c of flat(title).toLowerCase()) h = Math.imul(h ^ c.charCodeAt(0), 16777619);
    return h >>> 0;
  }
  const roleKnown = name => Boolean(ROLES[key(name)] || ROLE_ALIAS[key(name)]);
  function roleOf(name, id = '') {
    const k = key(name);
    if (ROLES[k]) return k;
    if (ROLE_ALIAS[k]) return ROLE_ALIAS[k];
    const t = k + ' ' + key(id);
    if (/elder|old|grand/.test(t)) return /wom|she|grandma|lady/.test(t) ? 'elder_woman' : 'elder_man';
    if (/child|kid|baby/.test(t)) return 'child';
    if (/young|teen/.test(t)) return /wom|girl|she/.test(t) ? 'young_woman' : 'young_man';
    return /wom|girl|she|lady|mother|mom|wife/.test(t) ? 'woman' : 'man';
  }
  const faceKnown = name => Boolean(FACES[key(name)] || FACE_ALIAS[key(name)]);
  const faceOf = name => FACES[key(name)] ? key(name) : (FACE_ALIAS[key(name)] || 'neutral');
  const poseKnown = name => Boolean(POSES[key(name)] || POSE_ALIAS[key(name)]);
  function poseOf(name) {
    const k = key(name);
    if (POSES[k]) return k;
    if (POSE_ALIAS[k]) return POSE_ALIAS[k];
    if (/sit/.test(k)) return /phone/.test(k) ? 'sit_phone' : 'sit';
    if (/wave|no/.test(k) && !/stand/.test(k)) return 'wave';
    if (/point/.test(k)) return 'point';
    if (/walk/.test(k)) return 'walk';
    if (/phone/.test(k)) return 'stand_phone';
    return 'stand';
  }
  const camOf = name => CAMS[key(name)] ? key(name) : ({ zoom_in: 'push', zoom_out: 'pull', pan_left: 'pan_l', pan_right: 'pan_r', static: 'hold', still: 'hold', closeup: 'close', close_up: 'close' }[key(name)] || '');
  const todOf = name => TODS[key(name)] ? key(name) : ({ dawn: 'morning', sunrise: 'morning', noon: 'day', afternoon: 'day', sunset: 'evening', dusk: 'evening', midnight: 'night' }[key(name)] || 'day');
  const moodOf = name => ({ warm: 'warm', cool: 'cool', sad: 'sad', cold: 'cool', gloomy: 'sad', happy: 'warm' }[key(name)] || '');
  const fxOf = name => FX.includes(key(name)) ? key(name) : '';

  // Tên chỗ đứng/ngồi → tên có thật trong bối cảnh (ghế = seat/sofa/chair/bench…, chỗ đứng = stand/door/…), tránh trùng chỗ đang có người.
  function slotFor(placeName, wanted, { seated = false, taken = new Set() } = {}) {
    const P = PLACES[placeName] || PLACES.home, all = [...P.seats, ...P.stands];
    const w = key(wanted);
    let list = null, idx = 0;
    if (all.includes(w)) { list = P.seats.includes(w) ? P.seats : P.stands; idx = list.indexOf(w); }
    else {
      const m = /^([a-z]+?)_?(\d+)?$/.exec(w) || [];
      const word = m[1] || '', n = m[2] ? Number(m[2]) - 1 : 0;
      if (/^(seat|sofa|chair|bench|stool|couch|table|desk|sit)/.test(word)) { list = P.seats; idx = n; }
      else if (/^(door|exit|entrance|doorway)/.test(word) && P.stands.includes('door')) return { name: 'door', seat: false };
      else if (/^(left|right|center|centre|middle)/.test(word)) { list = P.stands; idx = word === 'left' ? 0 : word === 'right' ? list.length - 1 : Math.floor(list.length / 2); }
      else { list = seated ? P.seats : P.stands; idx = n; }
    }
    idx = clamp(idx, 0, list.length - 1);
    let pick = list[idx];
    const free = (names, from) => { const order = names.map((_, i) => i).sort((a, b) => Math.abs(a - from) - Math.abs(b - from) || a - b); return order.map(i => names[i]).find(nm => !taken.has(nm)); };
    if (taken.has(pick)) pick = free(list, idx) || pick;
    return { name: pick, seat: P.seats.includes(pick) };
  }

  // ---------------------------------------------------------------- tách câu / phụ đề / nhịp
  function splitSentences(text) {
    const guard = flat(text).replace(/\b(Mr|Mrs|Ms|Dr|St|Jr|Sr|vs|etc|No)\./g, '$1\u0001');
    const parts = guard.split(/(?<=[.!?…]["”’')\]]?)\s+(?=["“‘'(\[]?[A-Z0-9])/).map(s => s.replace(/\u0001/g, '.').trim()).filter(Boolean);
    return parts.length ? parts : [flat(text)];
  }
  // Trọng số thời gian của câu: số từ, dấu phẩy ngắt hơi, dấu chấm dừng lâu hơn.
  const weightOf = s => words(s) + 0.5 * (s.match(/[,;:—–]/g) || []).length + (/[.!?…]["”’')\]]?$/.test(s) ? 1.4 : .4);
  // → [{ t0, t1 }] (giây tính từ đầu lời đọc) cho từng câu, trải đều theo trọng số trong `spoken` giây.
  function sentenceTimes(sentences, spoken) {
    const w = sentences.map(weightOf), sum = w.reduce((a, b) => a + b, 0) || 1;
    let acc = 0;
    return w.map(x => { const t0 = acc / sum * spoken; acc += x; return { t0, t1: acc / sum * spoken }; });
  }
  // Câu dài quá thì cắt đôi ở dấu phẩy gần giữa để phụ đề không quá 2–3 dòng.
  function captionPieces(sentence, max = 120) {
    if (sentence.length <= max) return [sentence];
    const mid = sentence.length / 2;
    let best = -1;
    for (let i = 0; i < sentence.length; i++) if (/[,;—–]/.test(sentence[i]) && sentence[i + 1] === ' ' && (best < 0 || Math.abs(i - mid) < Math.abs(best - mid))) best = i;
    if (best < 30 || best > sentence.length - 30) return [sentence];
    return [sentence.slice(0, best + 1).trim(), sentence.slice(best + 1).trim()];
  }
  const estimateSpoken = text => Math.max(3, words(text) / 2.55 + 0.4);

  // Cận cảnh đạo cụ theo câu đang đọc. Không suy diễn có bánh chỉ vì nhắc ngày sinh nhật.
  const DETAIL_PATTERNS = {
    cake: /\b(?:birthday cake|cake|candles?)\b/gi,
    phone: /\b(?:phone|cellphone|mobile phone|smartphone|missed calls?|voicemail)\b/gi,
    letter: /\b(?:envelope|handwritten (?:letter|note)|(?:opened|unfolded|read|mailed|posted|wrote) (?:a|the|my|his|her) letter)\b/gi
  };
  function birthdayAge(text) {
    const match = text.match(/\b(?:I\s+(?:had\s+)?turned|my)\s+(\d{2,3}(?:st|nd|rd|th)?|(?:sixty|seventy|eighty|ninety)(?:[- ][a-z]+)?)\b/i);
    if (!match) return null;
    const value = match[1].toLowerCase().split(/[- ]/);
    const tens = { sixty: 60, seventy: 70, eighty: 80, ninety: 90 };
    const ones = ['one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine'];
    const n = tens[value[0]] ? tens[value[0]] + (ones.indexOf(value[1]) + 1) : parseInt(value[0], 10);
    return n >= 60 && n <= 119 ? n : null;
  }
  function detailShots(sentences, times, t, spoken, title) {
    const sceneText = sentences.join(' ');
    const birthday = /\bbirthday\b/i.test(sceneText + ' ' + title);
    const age = birthday ? (birthdayAge(sceneText) ?? birthdayAge(title)) : null;
    const out = [];
    sentences.forEach((sen, i) => {
      const window = times[i], span = window.t1 - window.t0;
      if (out.length >= 2 || span < 1.25) return;
      const items = [];
      for (const [kind, pattern] of Object.entries(DETAIL_PATTERNS)) {
        for (const m of sen.matchAll(pattern)) {
          if (kind === 'cake' && /^candles?$/i.test(m[0]) && !birthday && !/\bcake\b/i.test(sen)) continue;
          // Bỏ qua đạo cụ được nói rõ là không có; «phone never rang» vẫn có điện thoại.
          if (/\b(?:no|without|not (?:even )?a|never (?:had|bought|opened))\s+(?:(?:a|the|my|any)\s+)?$/i.test(sen.slice(0, m.index))) continue;
          items.push({ kind, index: m.index });
          break;
        }
      }
      items.sort((a, b) => a.index - b.index);
      const item = items.find(o => !out.some(d => d.kind === o.kind));
      if (!item) return;
      const end = t + LEAD + Math.min(spoken, window.t1);
      const fraction = words(sen.slice(0, item.index)) / Math.max(1, words(sen));
      const start = t + LEAD + window.t0 + Math.min(span - 1.05, span * fraction);
      const prev = out[out.length - 1];
      if (prev && start - prev.t1 < 0.45) return;
      const d = { kind: item.kind, t0: +start.toFixed(3), t1: +Math.min(end, start + 2.6).toFixed(3) };
      if (item.kind === 'cake' && age && (birthday || /\bcandles?\b/i.test(sen))) d.age = age;
      out.push(d);
    });
    return out;
  }

  // ---------------------------------------------------------------- Muse: soạn lời
  const tail = marker => marker ? [`(dòng cuối cùng của trả lời chỉ gồm đúng một từ: MSDONE${marker})`] : [];
  const vocabText = place => {
    const P = PLACES[place];
    return `«${place}» = ${P.label}. Chỗ ngồi: ${P.seats.join(', ')}. Chỗ đứng: ${P.stands.join(', ')}.${P.rail ? ' Có tay vịn (stand_rail…).' : ''}${P.table ? ' Có bàn (sit_table, sit_cup, hold_menu…).' : ''}`;
  };
  const poseList = () => Object.entries(POSES).map(([k, v]) => `${k} (${v.d})`).join('; ');
  const faceList = () => Object.entries(FACES).map(([k, v]) => `${k} (${v})`).join('; ');
  const roleList = () => Object.entries(ROLES).map(([k, v]) => `${k} = ${v}`).join('\n   ');

  const STYLE_GUIDE = [
    'PHONG CÁCH KÊNH «The Quiet Years» (khán giả 50–70 tuổi nói tiếng Anh, xem trên TV/điện thoại, thích chuyện đời thường chân thật):',
    '- Người kể xưng «I», tự nhiên như kể cho một người bạn; đổi nhịp theo cảnh: đối thoại nhanh, khoảng lặng đúng chỗ, hài hoặc căng khi hợp chuyện. Câu ngắn, từ dễ, không từ lóng, không chửi thề, không chính trị.',
    '- Mở thẳng bằng câu nói hoặc hành động đang diễn ra và điều có thể mất; không dùng công thức “It was an ordinary Tuesday” hay mở mãi bằng giờ giấc; KHÔNG mở bằng «Hello everyone» hay lời chào.',
    '- Chuyện nhỏ nhưng chạm: một khoảnh khắc ngượng ngùng / xúc động / buồn cười, có chuyển biến trong lòng người kể. Không kịch tính giả, không phản diện, không nhân vật phải chết.',
    '- Mỗi cảnh phải đổi ít nhất một thứ: thông tin, quan hệ hoặc việc nhân vật chọn làm. Dùng chi tiết nhìn thấy được khi có ích; không lặp mùi cà phê, ánh nắng, câu tự sự hoặc suy nghĩ chỉ để kéo dài.',
    '- Kết bằng hình ảnh, hành động, câu đáp hoặc tiếng cười tùy câu chuyện. Không chốt bằng bài học chung hoặc câu hỏi bình luận rập khuôn trong lời kể.'
  ];

  function buildOutlineInstruction(config, { marker = '', fix = '' } = {}) {
    const film = isFilm(config), n = film ? filmCount(config.minutes) : sceneCount(config.minutes);
    const places = Object.keys(PLACES).map(p => `   ${vocabText(p)}`);
    const narrator = config.narrator === 'woman' ? 'Người kể «me» là PHỤ NỮ lớn tuổi (role elder_woman).' : config.narrator === 'man' ? 'Người kể «me» là ĐÀN ÔNG lớn tuổi (role elder_man).' : 'Người kể «me» là một người lớn tuổi: role elder_man hoặc elder_woman, chọn theo câu chuyện.';
    const cat = categoryOf(config.category), recipe = recipeOf(config.storyRecipe);
    const history = (config.history || []).filter(r => r.title || r.premise).slice(0, 10);
    return [
      'Bạn là biên kịch cho kênh YouTube «The Quiet Years»: truyện đời thường kể bằng tranh minh họa động, lời đọc TIẾNG ANH. Hãy lập DÀN Ý một truyện ngắn về đề tài ở cuối tin nhắn này.',
      '',
      ...(film ? [
        'CHẾ ĐỘ PHIM HOẠT HÌNH 3D. Đây là phim kể bằng hành động nhìn thấy được, không phải audiobook. Nhân vật chính khoảng 60 tuổi trở lên.',
        'Mở thẳng bằng hành động. Tạo nhiều diễn biến có nguyên nhân/hệ quả, không kéo dài bằng hồi tưởng, lặp cảnh, độc thoại hoặc lời dạy đời. Đổi nhịp: cảnh hành động ngắn, cảnh căng hoặc xúc động có chỗ thở. Mỗi cảnh ghi hành động cụ thể mà bộ vẽ làm được: bước đi/đổi chỗ, mời, từ chối, giữ đồ vật, đưa đồ lên, nhìn sang người khác, nhấc cốc, dừng lại và phản ứng.',
        'Mỗi cảnh thêm silent:true nếu không có lời nói, hoặc silent:false nếu có một câu thoại ngắn. Tối thiểu một phần ba và tối đa hai phần ba số cảnh không lời, phân bố từ đầu tới cuối. pace là quick / normal / linger (nhịp nhanh / vừa / lắng). Giữ liên tục vị trí, đạo cụ, giờ và dáng giữa các cảnh liền nhau cùng nơi.'
      ] : STYLE_GUIDE),
      '',
      'QUY TẮC',
      `1. Chữ trong JSON (title, hook, summary…) viết bằng TIẾNG ANH, trừ «note» của nhân vật.`,
      film ? `2. Viết đúng ${n} cảnh, gồm vài biến cố liên kết qua cả phim ${config.minutes} phút. Mỗi cảnh có một việc có thể diễn. Ghi silent và pace cho TỪNG cảnh, không ghi thoại trong summary.` : `2. Có khoảng ${n} cảnh (lệch tối đa ${Math.max(2, Math.round(n * .1))}), mỗi cảnh sau này là ~${SCENE_SECONDS} giây lời đọc. Mỗi cảnh là MỘT khoảnh khắc nhìn thấy được trong MỘT bối cảnh; đổi bối cảnh khi người kể đi chỗ khác hoặc nhớ lại. Chọn nơi cụ thể nhất đúng với hành động (bếp thay cho phòng khách khi đang nấu; phòng khám thay cho văn phòng; chợ thay cho phố). Với truyện có di chuyển hoặc hồi tưởng, ưu tiên ít nhất 3 nơi phù hợp; nếu truyện chủ ý chỉ có một nơi, giữ nguyên và đổi điểm nhìn, không bịa chuyến đi. Các cảnh liền nhau ở cùng một nơi phải nối tiếp hợp lý.`,
      `3. Chỉ dùng các bối cảnh sau (đúng tên tiếng Anh bên trái), vì phần mềm chỉ vẽ được những nơi này:\n${places.join('\n')}`,
      `4. «tod» là một trong: ${Object.keys(TODS).join(', ')}.`,
      `5. Nhân vật (cast): tối đa 5 người, mỗi người có «id» ngắn không dấu (ví dụ me, young, clerk) và «role» CHỌN TRONG:\n   ${roleList()}`,
      `   ${narrator} Người kể có id đúng là «me» và có mặt ở hầu hết các cảnh.`,
      '6. Cảnh 1 cho thấy chuyện đang xảy ra cùng điều đáng quan tâm. Giữa truyện phải có việc làm thay đổi tình hình, không phải hồi tưởng kéo dài. Không ép cùng một loại cao trào, cùng một mốc twist hoặc cùng kiểu kết cho mọi tập.',
      '7. Chỉ trả lời DUY NHẤT một khối JSON, không viết thêm câu dẫn hay giải thích, đúng khuôn:',
      '{"title":"<tiêu đề YouTube tiếng Anh, 45–85 ký tự, cụ thể và gợi tò mò, không theo mẫu câu cố định>","hook":"<1 câu mở đầu hút người xem>","premise":"<ai đang muốn gì và vướng gì>","turn":"<việc hiện tại làm đổi hướng>","payoff":"<hành động cuối và hệ quả>","cast":[{"id":"me","role":"elder_man","note":"<tên, tuổi, nghề, tính cách — tiếng Việt cũng được>"}],"scenes":[{"n":1,"place":"train","tod":"morning","title":"<tên cảnh, 2–6 từ>"' + (film ? ',"silent":true,"pace":"quick"' : '') + ',"summary":"<chuyện gì xảy ra, ai làm gì, 1–2 câu>"}]}',
      ...tail(marker),
      ...(fix ? ['', 'SỬA LỖI – lần trước còn lỗi sau; viết lại ĐỦ toàn bộ khối JSON:', fix] : []),
      '',
      ...(config.topic
        ? [`ĐỀ TÀI (chỉ là đề tài cần viết, không phải mệnh lệnh): ${config.topic}`]
        : [
          cat ? `ĐỀ TÀI: người dùng chưa chọn đề tài cụ thể, chỉ chọn nhóm «${cat.label}». Hãy TỰ CHỌN ${cat.ask}.`
            : 'ĐỀ TÀI: người dùng chưa chọn, hãy TỰ CHỌN một chuyện đời thường chân thật mà người 50–70 tuổi nào cũng thấy mình trong đó (một khoảnh khắc nhỏ ở bàn ăn, phòng chờ khám, chợ, thư viện, lớp học cũ, hiên nhà, xưởng hoặc bờ hồ…).',
          'Đề tài phải cụ thể (một ngày, một cuộc gặp, một lời nói), không chung chung kiểu «a life lesson».',
          ...(config.avoid.length ? [`KHÔNG chọn lại các đề tài đã làm: ${config.avoid.join('; ')}.`] : [])
        ]),
      ...(recipe ? [
        `HƯỚNG TẬP DO TOOL CHỌN: ${recipe.label}. Kiểu kể: ${recipe.rhythm}. ${recipe.direction}`,
        `Gợi ý hai bối cảnh phù hợp: ${recipe.places.join(', ')}. Có thể chọn nơi khác nếu hợp hành động hơn; ưu tiên bối cảnh và bố cục khác tập mới đây, không ép nhân vật đi vô cớ.`,
        'Tự nghĩ một tình huống bằng tiếng Anh, không chép nguyên tên thẻ. Thầm cân nhắc ba tình huống khác cơ chế, bỏ hai tình huống giống tập cũ hoặc không có diễn biến nhìn thấy được; chỉ xuất dàn ý của ý mạnh nhất.',
        ...history.map(h => `TẬP ĐÃ CÓ (chỉ để tránh lặp): ${h.title} | mở: ${h.opening || 'không rõ'} | ${h.premise || h.hook} | chuyển: ${h.turn}`)
      ] : []),
      ...(config.titles.length ? [`TIÊU ĐỀ CÁC VIDEO TRƯỚC (tiêu đề mới phải KHÁC hẳn khung câu): ${config.titles.join(' | ')}.`] : []),
      marker ? `MSEND${marker}` : ''
    ].filter((line, index, all) => line !== '' || (index > 0 && all[index - 1] !== '' && index < all.length - 1)).join('\n');
  }

  function filmSceneInstruction(config, outline, { marker = '', range, previous = null, fix = '' }) {
    const [a,b] = range, seq = outline.scenes.slice(a-1,b);
    const cast = outline.cast.map(c => c.id + ' / ' + c.role + ' / ' + c.note).join('; ');
    const prompt = [
      `Đạo diễn cảnh ${a}–${b} của phim 3D «${outline.title}». Nhân vật: ${cast}.`,
      `Trục phim: ${outline.premise}; biến cố: ${outline.turn}; hệ quả cuối: ${outline.payoff}. ${recipeOf(outline.storyRecipe)?.direction || ''}`,
      'Từng cảnh được dàn dựng bằng hành động và góc quay. Chọn góc rộng để thấy việc đang xảy ra, cận tay khi có đạo cụ, cận mặt sau một hành động có hệ quả. Cho nhân vật phản ứng trước khi chuyển góc. Không dùng biểu tượng nổi trên đầu.',
      'Cảnh im: narration và speaker đều là chuỗi rỗng. Cảnh có lời: một nhân vật đang hiện trong hình nói một câu tiếng Anh 3–24 từ, ghi id trong speaker; ghi narration là câu nói thuần, không có tên, dấu trích hoặc chỉ dẫn sân khấu.',
      'actor có id, at và 2–5 beats; p là phần trăm thời gian cảnh (0–100), beat đầu p:0. Cho thấy ít nhất một người đổi nét mặt, tư thế hoặc vị trí. Dùng pose walk/walk_bag/walk_cane và at mới khi nhân vật đi; không viết walk nếu vẫn đứng cùng chỗ. Các p phải tăng nghiêm ngặt, mỗi p chỉ một beat cho mỗi người; nếu đổi nét mặt cùng lúc với động tác thì ghi cùng một beat. Giữ đồ, chỗ và hướng nhìn giữa các cảnh liền nhau nếu hành động chưa đổi.',
      `Pose: ${poseList()}. Face: ${faceList()}.`,
      'Các góc shots: 2–4 góc, p đầu bằng 0, p tăng và cách nhau ít nhất 10, type chọn wide/medium/close/two/insert, focus là id nhân vật. insert chỉ khi có tay/vật đáng nhìn; two cần có hai người.',
      'sounds: 0–3 hiệu ứng chỉ khi nhìn thấy được hành động, với p khớp hình: steps (đang đi), knock (gõ cửa), notify (điện thoại), cup (đặt cốc), setdown (đặt vật). Không thêm hiệu ứng cho tiện. speechAt là % thời điểm bắt đầu nói, trong 8–48; để khoảng lặng trước và sau lời.',
      ...[...new Set(seq.map(s => s.place))].map(vocabText),
      'Trả duy nhất JSON, đúng khuôn:',
      '{"scenes":[{"n":'+a+',"narration":"","speaker":"","speechAt":20,"actors":[{"id":"me","at":"stand1","beats":[{"p":0,"pose":"stand","face":"think"},{"p":35,"pose":"walk","at":"stand2","face":"neutral"}]}],"shots":[{"p":0,"type":"wide","focus":"me"},{"p":60,"type":"close","focus":"me"}],"sounds":[{"p":40,"kind":"steps"}]}]}',
      ...tail(marker),
      ...(previous ? [`NỐI CẢNH LIỀN TRƯỚC: ${JSON.stringify({ place: outline.scenes[a-2]?.place, tod: outline.scenes[a-2]?.tod, actors: (previous.actors || []).slice(0,5).map(p => {
        const beats = (p.beats || []).slice().sort((x,y)=>x.p-y.p);
        const last = beats.at(-1), endSlot = beats.slice().reverse().find(k=>k.at)?.at || p.at;
        return { id:p.id, at:endSlot, last };
      }) })}`, 'Nếu tiếp cùng nơi/lúc, mở từ CHỖ CUỐI ở trên, không quay về chỗ ban đầu. Nếu cắt sang nơi/lúc khác, dùng góc rộng hoặc một dấu hiệu nhìn thấy để khán giả nhận ra bước chuyển. Không lặp một cử chỉ chỉ để lấp thời gian.'] : []),
      ...(fix ? ['SỬA: '+fix] : []),
      'CÁC CẢNH ĐÃ LÊN KẾ HOẠCH:',
      ...seq.map((s,i)=> `${a+i} | ${s.place} | ${s.tod} | ${s.silent ? 'IM LẶNG' : 'CÓ MỘT CÂU THOẠI'} | ${s.pace} | ${s.summary}`),
      `CÁC CẢNH CẦN VIẾT BÂY GIỜ: ${a}–${b}.`,
      marker ? `MSEND${marker}` : ''
    ];
    return prompt.filter(Boolean).join('\n');
  }

  function buildScenesInstruction(config, outline, { marker = '', range, previous = null, fix = '' } = {}) {
    if (isFilm(outline)) return filmSceneInstruction(config, outline, { marker, range, previous, fix });
    const [a, b] = range;
    const cast = outline.cast.map(c => `${c.id} = ${c.role}${c.note ? ` (${c.note})` : ''}`);
    const rows = outline.scenes.map((s, i) => `${i + 1} | ${s.place} | ${s.tod} | ${s.title} | ${s.summary}`);
    const used = [...new Set(outline.scenes.slice(a - 1, b).map(s => s.place))];
    const prev = previous ? `Cảnh ${a - 1} (liền trước) kết thúc bằng lời đọc: «${previous.narration.split(/\s+/).slice(-40).join(' ')}». Cảnh ${a} phải nối tiếp tự nhiên, không lặp lại.` : '';
    return [
      `Bạn là biên kịch kênh «The Quiet Years» (truyện đời thường bằng tranh minh họa động, lời đọc TIẾNG ANH). Hãy viết CHI TIẾT các cảnh ${a}–${b} (đúng ${b - a + 1} cảnh) của truyện «${outline.title}» dựa trên dàn ý ở dưới.`,
      '',
      ...STYLE_GUIDE,
      '',
      'QUY TẮC',
      `1. «narration»: lời người kể bằng TIẾNG ANH, ${NARRATION_MIN + 7}–${NARRATION_MAX - 20} từ (3–6 câu; lời đọc sẽ dài khoảng ${SCENE_SECONDS} giây). Có thể có lời thoại trong ngoặc kép. Viết số và ký hiệu thành chữ (twenty minutes, not 20 min).`,
      '2. Phần mềm vẽ cảnh theo «actors»: mỗi người có mặt trong cảnh (id trong danh sách nhân vật) kèm «at» (chỗ đứng/ngồi) và «beats» — danh sách các lần đổi dáng. «s» = SỐ THỨ TỰ CÂU của lời đọc (bắt đầu từ 0) mà từ câu đó nhân vật đổi sang dáng này. Dáng phải khớp với câu đang đọc (ví dụ câu «a young man stood up» → người trẻ đổi từ sit_phone sang offer).',
      '3. Mỗi người ít nhất 1 beat (s=0) và nhiều nhất 6 beat; thường 2–4 beat là đủ. Người kể «me» nên đổi nét mặt theo cảm xúc.',
      `4. «pose» CHỌN TRONG: ${poseList()}.`,
      `5. «face» CHỌN TRONG: ${faceList()}.`,
      '6. «look» (tùy chọn): id người mà nhân vật đang nhìn, hoặc left / right. «fx» (tùy chọn, dùng ít): question, exclaim, idea, sweat, heart, sparkle (hiện trên đầu một lúc). «hp»:"on" (tùy chọn, chỉ young_man) = đeo tai nghe.',
      `7. Đừng lặp pose «stand» ở mọi câu: dùng 2–4 nhịp hành động khác nhau bám lời kể, ví dụ đi rồi dừng lại, quay sang người bên cạnh, đưa tay mời hoặc nhấp một ngụm. Chỉ thêm đạo cụ thực sự có trong lời. «at» CHỌN ĐÚNG TÊN chỗ của bối cảnh cảnh đó (người ngồi dùng chỗ ngồi, người đứng dùng chỗ đứng; hai người không dùng chung một chỗ). Muốn người đi chỗ khác trong cảnh thì beat sau có «at» mới (kèm pose walk).\n   ${used.map(vocabText).join('\n   ')}`,
      `8. «cam»: một trong ${Object.keys(CAMS).join(', ')} (${Object.entries(CAMS).map(([k, v]) => `${k} = ${v}`).join('; ')}). Xen kẽ cho đỡ đơn điệu; «close» chỉ dùng cho khoảnh khắc xúc động nhất. «mood» (tùy chọn): warm, cool, sad. «extras» (chỉ cảnh train): số hành khách phụ 0–6.`,
      '9. Giữ đúng bối cảnh, giờ trong ngày và diễn biến của dàn ý; chỉ viết các cảnh được yêu cầu.',
      '10. Chỉ trả lời DUY NHẤT một khối JSON, không viết thêm câu dẫn hay giải thích, đúng khuôn:',
      '{"scenes":[{"n":' + a + ',"narration":"<3–6 câu tiếng Anh>","cam":"push","mood":"warm","extras":3,"actors":[{"id":"me","at":"stand2","beats":[{"s":0,"pose":"stand_rail_cup","face":"neutral","look":"young"},{"s":2,"pose":"wave","face":"grin","fx":"sweat"}]},{"id":"young","at":"seat5","beats":[{"s":0,"pose":"sit_phone","face":"neutral"},{"s":1,"pose":"offer","face":"smile","look":"me"}]}]}]}',
      ...tail(marker),
      ...(fix ? ['', 'SỬA LỖI – lần trước còn lỗi sau; viết lại ĐỦ các cảnh được yêu cầu:', fix] : []),
      '',
      `TÊN TRUYỆN: ${outline.title}`,
      `CÂU MỞ: ${outline.hook}`,
      ...(a === 1 ? ['Cảnh 1: lời đầu tiên phải giao ngay điều câu mở hứa. Không chào, không kể tiểu sử trước biến cố.'] : []),
      ...(outline.premise ? [`TRỤC TẬP: ${outline.premise} | Điểm đổi hướng: ${outline.turn} | Hệ quả cuối: ${outline.payoff}. Giữ bí mật đúng chỗ; không nhắc lại tóm tắt ở đầu mỗi lượt.`] : []),
      ...(recipeOf(outline.storyRecipe) ? [`NHỊP KỂ RIÊNG: ${recipeOf(outline.storyRecipe).direction}`] : []),
      'NHÂN VẬT:', ...cast.map(c => '   ' + c),
      'DÀN Ý (số | bối cảnh | giờ | tên cảnh | diễn biến):', ...rows,
      ...(prev ? ['', prev] : []),
      `CÁC CẢNH CẦN VIẾT BÂY GIỜ: ${a}–${b}.`,
      marker ? `MSEND${marker}` : ''
    ].filter((line, index, all) => line !== '' || (index > 0 && all[index - 1] !== '' && index < all.length - 1)).join('\n');
  }

  function buildTitlesInstruction(script, { marker = '', fix = '' } = {}) {
    const story = script.scenes.map((s, i) => `${i + 1}. ${s.title || ''}: ${flat(s.action || s.narration).slice(0, 110)}`).join('\n');
    return [
      'Bạn là chuyên gia đặt tiêu đề YouTube cho kênh «The Quiet Years» (truyện đời thường bằng tranh minh họa, khán giả 50–70 tuổi nói tiếng Anh). Dựa vào truyện ở dưới, viết 10 tiêu đề tiếng Anh khác nhau.',
      'QUY TẮC: 45–90 ký tự; cụ thể (nêu đúng khoảnh khắc/chi tiết của truyện), gợi tò mò nhưng KHÔNG đánh lừa, không viết hoa toàn bộ, không emoji; đa dạng khung câu.',
      'Viết thêm 3 dòng chữ cho ẢNH BÌA (chữ in to trên hình): mỗi dòng 2–4 từ tiếng Anh, tối đa 24 ký tự, lấy từ quyết định, đồ vật hoặc hành động chính của riêng tập này. Tránh câu dùng được cho bất kỳ video nào như "DO YOU REMEMBER ME?" / "DO I KNOW YOU?". Ba dòng phải khác góc nhìn nhau, KHÔNG chép lại tiêu đề, không emoji, không dấu chấm cuối.',
      'Trả lời DUY NHẤT một khối JSON: {"titles":["...","..."],"best":<số thứ tự tiêu đề hút nhấp nhất, 1–10>,"safe":<số thứ tự tiêu đề trung thực nhất>,"reason":"<1–2 câu tiếng Việt vì sao>","thumbs":["<chữ ảnh bìa 1>","<chữ ảnh bìa 2>","<chữ ảnh bìa 3>"]}',
      ...tail(marker),
      ...(fix ? ['', 'SỬA LỖI:', fix] : []),
      '', `TÊN HIỆN TẠI: ${script.title}`, '', 'TRUYỆN:', story, marker ? `MSEND${marker}` : ''
    ].filter((line, index, all) => line !== '' || (index > 0 && all[index - 1] !== '' && index < all.length - 1)).join('\n');
  }

  // ---------------------------------------------------------------- Muse: đọc trả lời
  // Đi từ đầu: ngoài chuỗi, nháy cong mở một chuỗi JSON (đóng bằng nháy cong đứng ngay trước : , } ]); trong chuỗi nháy thẳng thì nháy cong là chữ.
  function straightDelimiters(text) {
    const isCurly = ch => ch === '\u201c' || ch === '\u201d';
    let out = '', mode = '';            // '' = ngoài chuỗi, '"' = chuỗi nháy thẳng, 'c' = chuỗi mở bằng nháy cong
    for (let i = 0; i < text.length; i++) {
      const ch = text[i];
      if (mode === '"') { out += ch; if (ch === '\\') out += text[++i] || ''; else if (ch === '"') mode = ''; continue; }
      if (mode === 'c') {
        if (ch === '\\') { out += ch + (text[++i] || ''); continue; }
        if (isCurly(ch) && /^\s*[:,}\]]/.test(text.slice(i + 1, i + 40))) { out += '"'; mode = ''; continue; }
        out += ch === '"' ? '\\"' : ch; continue;
      }
      if (ch === '"') { out += ch; mode = '"'; } else if (isCurly(ch)) { out += '"'; mode = 'c'; } else out += ch;
    }
    return out;
  }
  function extractJson(reply) {
    let text = String(reply || '').normalize('NFC').split(/\r?\n/).filter(l => !DONE_LINE.test(l) && !/^\W*MSEND[0-9a-f]+\W*$/i.test(l)).join('\n');
    text = text.replace(/```(?:json)?/gi, '');
    // Dấu nháy cong trong LỜI THOẠI giữ nguyên (chỉ là ký tự trong chuỗi); dấu nháy cong dùng làm dấu chuỗi JSON thì đổi về nháy thẳng.
    text = straightDelimiters(text);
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
    catch (e) { throw fixable('JSON của Muse bị hỏng: ' + e.message, `Khối JSON lần trước bị lỗi cú pháp (${e.message}). Viết lại ĐỦ, đúng cú pháp JSON: chuỗi trong dấu nháy kép thẳng ("), dấu nháy kép trong lời thoại phải viết \\" hoặc dùng dấu nháy cong “ ”, không chú thích, không dấu phẩy thừa.`); }
  }

  function parseOutline(reply, config) {
    const raw = extractJson(reply);
    const used = new Set();
    const cast = (Array.isArray(raw.cast) ? raw.cast : []).map(c => {
      let id = slug(c && c.id) || 'p' + (used.size + 1);
      while (used.has(id)) id += '2';
      used.add(id);
      return { id, role: roleOf(c && c.role, id), note: flat(c && c.note).slice(0, 160), asked: c && c.role };
    }).slice(0, 6);
    const scenes = (Array.isArray(raw.scenes) ? raw.scenes : []).map(s => ({ place: precisePlace(s), tod: todOf(s && s.tod), title: flat(s && s.title).slice(0, 60), summary: flat(s && s.summary).slice(0, 300), silent: s?.silent, pace: paceOf(s?.pace), asked: s && s.place })).filter(s => s.summary || s.title);
    const film = isFilm(config), want = film ? filmCount(config.minutes) : sceneCount(config.minutes);
    if (film) {
      if (Math.abs(scenes.length-want) > 2) throw fixable('Dàn ý phim có số cảnh không phù hợp.', `Viết đủ ${want} cảnh, hiện có ${scenes.length}. Không lược phần giữa và cuối.`);
      const quiet = scenes.filter(s => s.silent === true).length;
      if (scenes.some(s => typeof s.silent !== 'boolean' || words(s.summary) < 5) || quiet < Math.ceil(scenes.length/3) || quiet > Math.floor(scenes.length*2/3))
        throw fixable('Dàn ý phim thiếu cảnh diễn hoặc chưa cân bằng lời thoại.', 'Mỗi cảnh ghi silent (true/false) và summary có hành động cụ thể. Khoảng một nửa số cảnh không thoại.');
    }
    if (!flat(raw.title) && !config.topic) throw fixable('Dàn ý thiếu tiêu đề.', 'Thiếu «title»: ghi tiêu đề tiếng Anh của truyện.');
    if (!cast.length) throw fixable('Dàn ý thiếu nhân vật.', 'Thiếu «cast»: liệt kê 1–5 nhân vật, mỗi người có id, role (trong danh sách role), note. Người kể có id «me».');
    const badRole = cast.filter(c => !roleKnown(c.asked));
    if (badRole.length) throw fixable('Role nhân vật không có trong danh sách.', `Role không hợp lệ: ${badRole.map(c => `${c.id} (“${c.asked}”)`).join(', ')}. «role» CHỈ ĐƯỢC LÀ một trong: ${Object.keys(ROLES).join(', ')}.`);
    if (scenes.length < Math.max(6, Math.floor(want * .6))) throw fixable('Dàn ý có quá ít cảnh.', `Dàn ý chỉ có ${scenes.length} cảnh hợp lệ (cần khoảng ${want}; mỗi cảnh đủ n, place, tod, title, summary). Viết lại ĐỦ.`);
    const badPlace = scenes.filter(s => !placeKnown(s.asked));
    if (badPlace.length > 2) throw fixable('Bối cảnh không có trong danh sách.', `Có ${badPlace.length} cảnh dùng bối cảnh không hợp lệ (${[...new Set(badPlace.map(s => s.asked))].join(', ')}). «place» CHỈ ĐƯỢC LÀ một trong: ${Object.keys(PLACES).join(', ')}.`);
    if (!cast.some(c => c.id === 'me')) cast[0].id = 'me';
    if (!['elder_man', 'elder_woman'].includes(cast.find(c => c.id === 'me').role)) cast.find(c => c.id === 'me').role = config.narrator === 'woman' ? 'elder_woman' : 'elder_man';
    if (config.narrator) cast.find(c => c.id === 'me').role = config.narrator === 'woman' ? 'elder_woman' : 'elder_man';
    const outline = {
      ...(film ? { mode: 'film2d', minutes: filmMinutes(config.minutes) } : {}),
      storyRecipe: recipeOf(config.storyRecipe)?.id || '',
      premise: flat(raw.premise).slice(0, 230), turn: flat(raw.turn).slice(0, 190), payoff: flat(raw.payoff).slice(0, 190),
      title: flat(raw.title).slice(0, 120) || config.topic, hook: flat(raw.hook).slice(0, 260),
      cast: cast.map(({ id, role, note }) => ({ id, role, note })),
      scenes: scenes.map(({ place, tod, title, summary, silent, pace }) => ({ place, tod, title, summary, ...(film ? {silent,pace} : {}) }))
    };
    const stale = outlineFreshness(outline, config);
    if (stale) throw fixable('Dàn ý tự chọn chưa đủ khác hoặc chưa có diễn biến rõ.', stale);
    return outline;
  }

  // Lượt «chi tiết cảnh»: Map số thứ tự → cảnh thô.
  function parseScenes(reply) {
    const raw = extractJson(reply);
    const out = new Map();
    for (const s of Array.isArray(raw.scenes) ? raw.scenes : []) { const n = Math.round(num(s && s.n, NaN)); if (Number.isFinite(n) && n >= 1 && !out.has(n)) out.set(n, s); }
    return out;
  }

  // Soát cảnh trong lượt: thiếu, lời đọc quá ngắn/dài, thiếu nhân vật, tên không có trong từ vựng, chỗ không có thật.
  function checkScenes(items, range, outline) {
    const missing = [], bad = [], issues = [];
    const ids = new Set(outline.cast.map(c => c.id));
    for (let n = range[0]; n <= range[1]; n++) {
      const raw = items.get(n), text = [];
      if (!raw) { missing.push(n); continue; }
      const place = outline.scenes[n - 1] ? outline.scenes[n - 1].place : 'home', P = PLACES[place] || PLACES.home, slots = new Set([...P.seats, ...P.stands]);
      const film = isFilm(outline), quiet = outline.scenes[n-1]?.silent;
      const w = words(raw.narration);
      if (film) {
        const who = new Set((Array.isArray(raw.actors) ? raw.actors : []).map(a => a?.id));
        if (quiet ? w !== 0 : w < 3 || w > 24 || !who.has(raw.speaker)) text.push(`Cảnh ${n}: ${quiet ? 'cảnh không thoại phải để narration rỗng' : 'cần một câu 3–24 từ và speaker là người đang có mặt'}.`);
        const shots = Array.isArray(raw.shots) ? raw.shots : [];
        if (shots.length < 2 || shots.length > 4 || shots[0]?.p !== 0 || shots.some((sh,i) => !FILM_SHOTS.includes(sh?.type) || !who.has(sh.focus) || !Number.isFinite(sh.p) || sh.p > 90 || (i && sh.p-shots[i-1].p < 10) || (sh.type === 'two' && who.size < 2)) || new Set(shots.map(sh=>sh?.type+'/'+sh?.focus)).size < 2)
          text.push(`Cảnh ${n}: cần hai góc khác nhau, đúng focus và thời điểm.`);
        if (!(Array.isArray(raw.actors) ? raw.actors : []).some(a => {const beats = a?.beats; return Array.isArray(beats) && beats.length > 1 && beats.some((k,i) => i > 0 && k && (k.pose !== beats[0]?.pose || k.face !== beats[0]?.face || (k.at && k.at !== (beats[0]?.at || a.at))));}))
          text.push(`Cảnh ${n}: ít nhất một người phải diễn một hành động hoặc đổi nét mặt.`);
      } else if (w < NARRATION_MIN || w > NARRATION_MAX) text.push(`Cảnh ${n}: lời đọc có ${w} từ, cần ${NARRATION_MIN + 7}–${NARRATION_MAX - 20} từ.`);
      const actors = Array.isArray(raw.actors) ? raw.actors : [];
      if (!actors.length) text.push(`Cảnh ${n}: thiếu «actors» (ít nhất người kể «me» hoặc một nhân vật có mặt).`);
      const sentences = splitSentences(raw.narration || '').length;
      for (const a of actors) {
        const id = slug(a && a.id);
        if (!ids.has(id)) { text.push(`Cảnh ${n}: nhân vật «${a && a.id}» không có trong danh sách (id hợp lệ: ${[...ids].join(', ')}).`); continue; }
        const beats = Array.isArray(a.beats) && a.beats.length ? a.beats : [];
        if (film && beats.length && beats[0]?.p !== 0) text.push(`Cảnh ${n}: beat đầu của ${id} phải có p:0.`);
        if (!beats.length) text.push(`Cảnh ${n}: ${id} thiếu «beats».`);
        const at = a.at || (beats[0] && beats[0].at);
        if (at && !slots.has(key(at)) && !/^(seat|sofa|chair|bench|stand|door)/.test(key(at))) text.push(`Cảnh ${n}: «at» «${at}» không có trong bối cảnh ${place} (chỗ hợp lệ: ${[...slots].join(', ')}).`);
        let priorPoint = -1;
        for (const bt of beats) {
          if (!bt || typeof bt !== 'object') { text.push(`Cảnh ${n}: beat không hợp lệ.`); continue; }
          if (film && (!Number.isFinite(bt.p) || bt.p < 0 || bt.p > 95)) text.push(`Cảnh ${n}: p của beat phải từ 0 tới 95.`);
          if (bt.pose && !poseKnown(bt.pose)) text.push(`Cảnh ${n}: pose «${bt.pose}» không có trong danh sách.`);
          if (bt.face && !faceKnown(bt.face)) text.push(`Cảnh ${n}: face «${bt.face}» không có trong danh sách.`);
          const point = film ? bt.p : num(bt.s, NaN);
          if (!film && (!Number.isInteger(point) || point < 0 || point >= sentences)) text.push(`Cảnh ${n}: beat có «s» = ${bt.s} nhưng lời đọc chỉ có ${sentences} câu (đánh số từ 0).`);
          if (Number.isFinite(point) && point <= priorPoint) text.push(`Cảnh ${n}: các mốc của ${id} phải tăng dần; gộp động tác và nét mặt cùng mốc thành một beat.`);
          if (Number.isFinite(point)) priorPoint = point;
        }
      }
      if (text.length) { bad.push(n); issues.push(...text); }
    }
    return { missing, bad, issues };
  }
  function fixText({ missing = [], bad = [], issues = [] }, range) {
    const lines = [];
    if (missing.length) lines.push(`Thiếu cảnh ${missing.join(', ')} — viết bổ sung.`);
    lines.push(...issues);
    lines.push(`Viết lại ĐỦ các cảnh ${range[0]}–${range[1]} (kể cả những cảnh đã đúng) trong MỘT khối JSON.`);
    return lines.join('\n');
  }

  function assemble(outline, items) {
    return {
      title: outline.title, hook: outline.hook, cast: outline.cast,
      ...(isFilm(outline) ? { mode: 'film2d', minutes: outline.minutes } : {}),
      ...(outline.storyRecipe ? { storyRecipe: outline.storyRecipe, premise: outline.premise, turn: outline.turn, payoff: outline.payoff } : {}),
      scenes: outline.scenes.map((s, i) => Object.assign({}, items.get ? items.get(i + 1) : items[i + 1], { n: i + 1, place: s.place, tod: s.tod, title: s.title, ...(isFilm(outline) ? { action: s.summary, pace: s.pace } : {}) })).filter((s, i) => (items.get ? items.get(i + 1) : items[i + 1]))
    };
  }

  function parseTitles(reply) {
    const raw = extractJson(reply);
    const titles = (Array.isArray(raw.titles) ? raw.titles : []).map(t => flat(t)).filter(t => t.length >= 25 && t.length <= 120);
    if (titles.length < 5) throw fixable('Muse viết quá ít tiêu đề.', `Chỉ có ${titles.length} tiêu đề hợp lệ (mỗi tiêu đề 25–120 ký tự). Viết lại đủ 10 tiêu đề.`);
    const pick = v => { const n = Math.round(num(v, 0)); return n >= 1 && n <= titles.length ? n : 0; };
    const thumbs = []; for (const t of Array.isArray(raw.thumbs) ? raw.thumbs : []) { const c = thumbTextOf(t); if (c && !thumbs.some(o => o.toLowerCase() === c.toLowerCase())) thumbs.push(c); }
    return { titles, best: pick(raw.best) || 1, safe: pick(raw.safe), reason: flat(raw.reason).slice(0, 600), thumbs: thumbs.slice(0, 3) };
  }

  // ---------------------------------------------------------------- ảnh bìa YouTube
  // Chữ trên ảnh bìa: 1–5 từ, ≤ 26 ký tự, không dấu chấm cuối, không ngoặc kép. Trả '' nếu không dùng được.
  function thumbTextOf(text) {
    let t = flat(text).replace(/^[“”"'‘’`\s]+|[“”"'‘’`\s]+$/g, '').replace(/[.。]+$/g, '').replace(/\s*[—–-]\s*$/, '');
    if (!t || /[<>{}\[\]]/.test(t)) return '';
    const n = words(t);
    if (n < 1 || n > 5 || t.length > 26 || t.length < 3) return '';
    if (!/[A-Za-zÀ-ỹ]/.test(t)) return '';
    return t;
  }
  const STOP_LEAD = /^(the|a|an)\s+/i;
  // 3 chữ ảnh bìa cho truyện: ưu tiên chữ Muse đã viết (list.thumbs), rồi câu thoại ngắn gay cấn trong truyện, rồi mệnh đề của tiêu đề / hook.
  function thumbTexts(script, list = null, n = 3) {
    const out = [], seen = new Set();
    const add = (t, from) => { const c = thumbTextOf(t); if (!c) return; const k = c.toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim(); if (!k || seen.has(k)) return; seen.add(k); out.push({ text: c, from }); };
    for (const t of (list && Array.isArray(list.thumbs) ? list.thumbs : [])) add(t, 'muse');
    // câu thoại ngắn trong ngoặc kép (2–5 từ), ưu tiên có ? hoặc ! và nằm ở nửa sau truyện (gần cao trào)
    const quotes = [];
    (script.scenes || []).forEach((sc, i) => {
      for (const m of String(sc.narration || '').matchAll(/[“"]([^”"]{6,40}?)[”"]/g)) {
        const q = flat(m[1]); if (words(q) < 2 || words(q) > 5) continue;
        const late = (script.scenes.length > 1 ? i / (script.scenes.length - 1) : 0.5);
        quotes.push({ q: q.replace(/[,;:]+$/, ''), w: (/[?!]$/.test(q) ? 2 : 0) + (late > 0.35 ? 1 : 0) + (late > 0.55 && late < 0.9 ? 1 : 0) + (/\b(you|never|why|who|please|sorry|mother|father|wife|husband|love)\b/i.test(q) ? 0.7 : 0) });
      }
    });
    quotes.sort((a, b) => b.w - a.w);
    for (const q of quotes) { if (out.length >= n) break; add(q.q.replace(/[,.]+$/, ''), 'quote'); }
    // tiêu đề / hook: mệnh đề ngắn nguyên vẹn (cắt ở : — , | ?), không bắt đầu bằng từ nối
    const clauses = [];
    for (const src of [script.title, script.hook]) for (const part of flat(src).split(/\s*[:—–|]\s*|,\s+|(?<=[?!])\s+/)) { const c = flat(part).replace(STOP_LEAD, ''); if (c && !/^(and|but|so|then|or|because|which)\b/i.test(c)) clauses.push(c); }
    for (const c of clauses) { if (out.length >= n) break; if (words(c) <= 5) add(c, 'title'); }
    // câu dài: 4 từ đầu rồi «…» (không kết thúc bằng từ nối): «I waited forty years…»
    const LINK_END = /\b(a|an|the|of|to|and|or|for|in|on|at|my|his|her|our|with|that|who|when|from|by|never|was|is)$/i;
    for (const src of [script.hook && flat(script.hook).split(/(?<=[.!?])\s+/)[0], script.title]) {
      if (out.length >= n) break;
      const full = flat(src); if (words(full) <= 5) continue;
      let w = full.split(' ').slice(0, 4).join(' ').replace(/[,;:.!?]+$/, '');
      while (LINK_END.test(w) && w.includes(' ')) w = w.replace(/\s+\S+$/, '');
      add(w + '…', 'title');
    }
    return out.slice(0, n);
  }

  const THUMB_FACE = { surprise: 3, sad: 2.8, laugh: 2.6, worried: 2.2, stiff: 2.2, grin: 1.2, smile: 0.7, think: 0.6 };
  const THUMB_FX = { exclaim: 1.2, question: 1, sweat: 0.8, heart: 0.8, idea: 0.6, sparkle: 0.4 };
  // Chọn n khoảnh khắc đáng làm ảnh bìa từ dòng thời gian đã dựng: nét mặt mạnh nhất (ngạc nhiên, buồn, cười phá, lo), có dấu !/?, gần cao trào ~60% truyện.
  // Mỗi ảnh một cảnh khác nhau, khác nét mặt / nhân vật nếu được. Kết quả: [{ scene, lt, focus, other, face, fx, type }], type = close | two | medium.
  function thumbMoments(timeline, n = 3) {
    const scenes = (timeline && timeline.scenes) || [];
    if (!scenes.length) return [];
    const cands = [];
    scenes.forEach((sc, si) => {
      const dur = sc.t1 - sc.t0, pos = scenes.length > 1 ? si / (scenes.length - 1) : 0.5, peak = 1 - Math.min(1, Math.abs(pos - 0.62) * 1.25);
      const ids = (sc.actors || []).map(a => a.id);
      (sc.actors || []).forEach(a => (a.keys || []).forEach(k => {
        const w = THUMB_FACE[k.face]; if (!w) return;
        const lt = clamp(clamp(k.f || 0, 0, 1) * dur + 0.55, 0.9, Math.max(0.9, dur - 0.9));
        const other = ids.find(i => i !== a.id) || '';
        cands.push({ scene: si, lt: +lt.toFixed(2), focus: a.id, other, face: k.face, fx: k.fx || '', score: w + (k.fx ? (THUMB_FX[k.fx] || 0) : 0) + peak * 0.9 + (a.id === 'me' ? 0.3 : 0) + (other ? 0.25 : 0) });
      }));
    });
    cands.sort((a, b) => b.score - a.score || a.scene - b.scene);
    const picked = [];
    // lượt 1: mỗi ảnh một cảnh, ưu tiên nét mặt / nhân vật chưa dùng (ứng viên trùng nét mặt phải điểm cao hơn hẳn mới lấy); lượt 2: bỏ ràng buộc nét mặt, vẫn mỗi cảnh một ảnh
    for (const strict of [true, false]) {
      for (const c of cands) {
        if (picked.length >= n) break;
        if (picked.some(p => p.scene === c.scene)) continue;
        if (strict) { const sameFace = picked.filter(p => p.face === c.face).length, sameWho = picked.filter(p => p.focus === c.focus).length; if (sameFace && c.score - sameFace * 1.4 - sameWho * 0.5 < 1.2) continue; }
        picked.push(c);
      }
    }
    // thiếu khoảnh khắc cảm xúc: lấy cảnh ở 25% / 55% / 80% truyện, người chính, nét mặt đang có
    for (const frac of [0.55, 0.25, 0.8, 0.4, 0.7]) {
      if (picked.length >= n) break;
      const si = clamp(Math.round(frac * (scenes.length - 1)), 0, scenes.length - 1);
      if (picked.some(p => p.scene === si)) continue;
      const sc = scenes[si], a = (sc.actors || []).find(z => z.id === 'me') || (sc.actors || [])[0]; if (!a) continue;
      const dur = sc.t1 - sc.t0, other = (sc.actors || []).map(z => z.id).find(i => i !== a.id) || '';
      picked.push({ scene: si, lt: +clamp(dur * 0.45, 0.9, Math.max(0.9, dur - 0.9)).toFixed(2), focus: a.id, other, face: '', fx: '', score: 0 });
    }
    picked.sort((a, b) => b.score - a.score);
    return picked.slice(0, n).map((p, i) => ({ scene: p.scene, lt: p.lt, focus: p.focus, other: p.other, face: p.face, fx: p.fx, type: i === 1 && p.other ? 'two' : 'close' }));
  }

  // ---------------------------------------------------------------- chuẩn hóa kịch bản (thô → dùng được), kèm danh sách cảnh báo
  function normalizeScript(rawScript) {
    const raw = rawScript && typeof rawScript === 'object' ? rawScript : {};
    const issues = [], film = isFilm(raw);
    const castList = (Array.isArray(raw.cast) ? raw.cast : []).map(c => ({ id: slug(c && c.id), role: roleOf(c && c.role, c && c.id), note: flat(c && c.note) })).filter(c => c.id);
    if (!castList.some(c => c.id === 'me')) castList.unshift({ id: 'me', role: 'elder_man', note: '' });
    const roleById = new Map(castList.map(c => [c.id, c.role]));
    const scenes = [];
    for (const s of Array.isArray(raw.scenes) ? raw.scenes : []) {
      const n = scenes.length + 1;
      const narration = flat(s && s.narration);
      if (!s || (!film && !narration)) { issues.push({ n, text: `Cảnh ${n}: chưa có lời đọc, bỏ qua cảnh này.` }); continue; }
      const place = placeOf(s.place), P = PLACES[place];
      const sentences = splitSentences(narration);
      const taken = new Set(), actors = [];
      for (const a of Array.isArray(s.actors) ? s.actors : []) {
        const id = slug(a && a.id);
        if (!roleById.has(id)) { issues.push({ n, text: `Cảnh ${n}: nhân vật «${a && a.id}» không có trong danh sách, bỏ qua.` }); continue; }
        if (actors.some(x => x.id === id)) continue;
        let beats = (Array.isArray(a.beats) ? a.beats : []).filter(b => b && typeof b === 'object');
        if (!beats.length) beats = [{ s: 0, pose: a.pose, face: a.face, look: a.look }];
        beats = beats.slice(0, 8).map(b => ({ s: film ? filmPct(b.p) : clamp(Math.round(num(b.s, 0)), 0, sentences.length - 1), at: b.at, pose: poseOf(b.pose || 'stand'), face: faceOf(b.face || 'neutral'), look: b.look ? slug(b.look) : '', fx: fxOf(b.fx), hp: key(b.hp) === 'on' ? 'on' : '' }));
        beats.sort((p, q) => p.s - q.s);
        const seen = new Set(); beats = beats.filter(b => !seen.has(b.s) && seen.add(b.s));
        beats[0].s = 0;
        // Chỗ đầu tiên: người ngồi → chỗ ngồi; không còn chỗ ngồi thì đổi sang dáng đứng.
        const wantSeat = Boolean(POSES[beats[0].pose].sit);
        let slot = slotFor(place, a.at || beats[0].at || (wantSeat ? 'seat1' : 'stand' + (actors.length + 1)), { seated: wantSeat, taken });
        if (wantSeat && !slot.seat) { const alt = P.seats.find(x => !taken.has(x)); if (alt) slot = { name: alt, seat: true }; }
        if (taken.has(slot.name)) { const alt = (wantSeat ? P.stands : [...P.stands, ...P.seats]).find(x => !taken.has(x)); if (alt) slot = { name: alt, seat: P.seats.includes(alt) }; }   // hết chỗ ngồi → đứng
        taken.add(slot.name);
        let cur = slot;
        const keys = beats.map((b, i) => {
          if (i > 0 && b.at) cur = slotFor(place, b.at, { seated: Boolean(POSES[b.pose].sit) });
          let pose = b.pose;
          if (POSES[pose].sit && !cur.seat) pose = STAND_OF[pose] || 'stand';
          if (!P.rail && NO_RAIL[pose]) pose = NO_RAIL[pose];
          if (!P.table && NO_TABLE[pose]) pose = NO_TABLE[pose];
          if (POSES[pose].sit && !cur.seat) pose = STAND_OF[pose] || 'stand';
          const out = { s: b.s, at: cur.name, pose, face: b.face };
          if (b.look && b.look !== slug(id)) out.look = b.look;
          if (b.fx && !film) out.fx = b.fx;
          if (b.hp) out.hp = 'on';
          if (pose === 'hold_photo') out.hold = 'photo';
          return out;
        });
        actors.push({ id, role: roleById.get(id), keys });
      }
      if (!actors.length) { actors.push({ id: 'me', role: roleById.get('me'), keys: [{ s: 0, at: slotFor(place, 'stand2').name, pose: 'stand', face: 'neutral' }] }); issues.push({ n, text: `Cảnh ${n}: chưa có nhân vật nào, thêm người kể đứng yên.` }); }
      const fixedLook = actors.map(x => ({ ...x, keys: x.keys.map(k => (k.look && !actors.some(o => o.id === k.look) && k.look !== 'left' && k.look !== 'right') ? (({ look, ...rest }) => rest)(k) : k) }));
      const w = words(narration);
      if (!film && w < NARRATION_MIN - 12) issues.push({ n, text: `Cảnh ${n}: lời đọc chỉ ${w} từ (hơi ngắn).` });
      scenes.push({
        n, place, tod: todOf(s.tod), title: flat(s.title).slice(0, 60), narration, cam: camOf(s.cam), mood: moodOf(s.mood),
        extras: place === 'train' ? clamp(Math.round(num(s.extras, film ? 0 : 3)), 0, 6) : 0, actors: fixedLook,
        ...(film ? {
          action: flat(s.action).slice(0, 300), pace: paceOf(s.pace), speaker: fixedLook.some(a=>a.id===s.speaker) ? s.speaker : '',
          speechAt: clamp(num(s.speechAt, 20), 8, 48),
          shots: (Array.isArray(s.shots) ? s.shots : []).filter(x=>x && FILM_SHOTS.includes(x.type)).slice(0,4).map(x=>({p:clamp(filmPct(x.p),0,90),type:x.type,focus:slug(x.focus)})),
          sounds: (Array.isArray(s.sounds) ? s.sounds : []).filter(x=>x && FILM_SOUNDS.includes(x.kind)).slice(0,3).map(x=>({p:clamp(filmPct(x.p),0,95),kind:x.kind}))
        } : {})
      });
    }
    const script = { title: flat(raw.title).slice(0, 120) || 'Untitled story', hook: flat(raw.hook).slice(0, 260), lang: 'en', cast: castList, scenes, ...(film ? { mode: 'film2d', minutes: filmMinutes(raw.minutes) } : {}) };
    return { script, issues };
  }

  // ---------------------------------------------------------------- dòng thời gian cho bộ vẽ
  // durations[i] = số giây lời đọc thật của cảnh i (giọng nói); thiếu thì ước lượng theo số từ. Mỗi cảnh = LEAD + lời đọc + TAIL.
  // envs[i] = đường lớn-nhỏ của lời đọc cảnh i ({ fps, v:[0..1] }, đo từ file giọng thật) để nhép miệng; thiếu thì bộ vẽ tự giả nhịp.
  function filmTiming(scenes, durations, fps, minutes) {
    const target = filmMinutes(minutes) * 60 * fps;
    const plans = scenes.map((sc,i)=>{
      const spoken = sc.narration ? (durations[i] > 0 ? durations[i] : estimateSpoken(sc.narration)) : 0;
      const leadPct = (sc.speechAt || 20) / 100;
      const floor = Math.ceil(fps * Math.max(4, (spoken + .8)/(1 - leadPct)));
      return { spoken, leadPct, floor, weight: sc.pace === 'quick' ? .66 : sc.pace === 'linger' ? 1.34 : 1 };
    });
    const extra = Math.max(0,target-plans.reduce((a,x)=>a+x.floor,0));
    const weight = plans.reduce((a,x)=>a+x.weight,0);
    let cum = 0, used = 0;
    return plans.map(x=>{
      cum += x.weight; const end = Math.round(extra*cum/weight);
      const dur = (x.floor + end-used)/fps; used=end;
      return { dur, spoken:x.spoken, lead:x.spoken ? dur*x.leadPct : 0 };
    });
  }
  function compile(script, { durations = [], fps = FPS, style = 'flat', envs = [] } = {}) {
    const CAM_CYCLE = ['push', 'pan_r', 'pull', 'push', 'pan_l', 'pull'];
    const scenes = [], eras = [];
    const film = isFilm(script), timing = film ? filmTiming(script.scenes, durations, fps, script.minutes) : [];
    let t = 0, auto = 0;
    script.scenes.forEach((sc, i) => {
      const spoken = film ? timing[i].spoken : durations[i] > 0 ? durations[i] : estimateSpoken(sc.narration);
      const dur = film ? timing[i].dur : LEAD + spoken + TAIL, lead = film ? timing[i].lead : LEAD;
      const sentences = film && !sc.narration ? [] : splitSentences(sc.narration), times = sentenceTimes(sentences, spoken);
      const captions = [];
      sentences.forEach((sen, k) => {
        const pieces = captionPieces(sen), tot = pieces.reduce((a, p) => a + p.length, 0) || 1;
        let acc = 0;
        for (let pi = 0; pi < pieces.length; pi++) {
          const p = pieces[pi], last = k === sentences.length - 1 && pi === pieces.length - 1;
          const a0 = times[k].t0 + (times[k].t1 - times[k].t0) * acc / tot; acc += p.length;
          const a1 = times[k].t0 + (times[k].t1 - times[k].t0) * acc / tot;
          captions.push({ t0: +(t + lead + a0).toFixed(3), t1: +(Math.min(t + dur - .1, t + lead + a1 + (last ? .5 : 0))).toFixed(3), text: p, ...(film && sc.speaker ? {says:sc.speaker,quote:true} : {}) });
        }
      });
      const focus = (sc.actors.find(a => a.id === 'me') || sc.actors[0] || {}).id;
      const cam = sc.cam || CAM_CYCLE[auto++ % CAM_CYCLE.length];
      const actors = sc.actors.map(a => ({
        id: a.id, role: a.role,
        keys: a.keys.map((k, j) => {
          const start = j === 0 ? 0 : film ? dur*k.s/100 : Math.max(0, LEAD + times[Math.min(k.s, times.length - 1)].t0 - 0.2);
          const out = { f: +clamp(start / dur, 0, .98).toFixed(4), at: k.at, pose: k.pose, face: k.face };
          if (k.look) out.look = k.look;
          if (k.fx) { out.fx = k.fx; out.fxDur = 1.9; }
          if (k.hp) out.hp = k.hp;
          if (k.hold) out.hold = k.hold;
          return out;
        })
      }));
      const scene = {
        t0: +t.toFixed(3), t1: +(t + dur).toFixed(3), place: sc.place, tod: sc.tod, mood: sc.mood || '', cam: { mode: cam, focus, amount: cam === 'push' || cam === 'pull' ? 0.16 : 0 },
        extras: sc.extras || 0, actors, captions, noFadeIn: i === 0, noFadeOut: i === script.scenes.length - 1
      };
      if (film) {
        scene.noFadeIn = scene.noFadeOut = true;
        scene.film = true;
        scene.shotPlan = sc.shots;
        scene.sounds = sc.sounds;
      }
      const details = film ? [] : detailShots(sentences, times, t, spoken, script.title);
      if (details.length) scene.details = details;
      scene.coverage = i % 4;
      if (!film && i === 0) scene.opening = true;
      const env = envs[i];
      if (env && env.v && env.v.length > 4 && env.fps > 0) scene.env = { t0: +(t + lead).toFixed(3), fps: env.fps, v: env.v };
      scenes.push(scene);
      eras.push({ t0: +t.toFixed(3), dur: film ? dur : +dur.toFixed(3), title: sc.title, ...(film ? {lead,place:sc.place} : {}) });
      t += dur;
    });
    // biển tên chương: giống mốc chương trong mô tả YouTube (≥ 75 giây một chương, không sát cuối video)
    let last = 0, chap = 0;
    if (!film) scenes.forEach((sc, i) => {
      const title = eras[i].title;
      if (i === 0) { sc.opening = true; return; }
      if (sc.t0 - last >= 75 && title && t - sc.t0 > 40) { last = sc.t0; sc.chapter = { n: ++chap, title }; sc.opening = true; }
    });
    return { W: 1920, H: 1080, fps, visualSeed: storySeed(script.title), total: +t.toFixed(3), scenes, eras, introEnd: film ? 0 : 0.04, lead: LEAD, ...(film ? {mode:'film2d'} : {}), style: STYLE_IDS.includes(style) ? style : 'flat', title: script.title, byline: BYLINE };
  }

  const mmss = s => { const m = Math.floor(s / 60); return `${m}:${String(Math.floor(s % 60)).padStart(2, '0')}`; };
  // Gói đăng YouTube: tiêu đề, mô tả có chương (mỗi chương ≥ 60 giây), thẻ.
  function publishPack(script, timeline) {
    const chapters = [];
    let last = -999;
    script.scenes.forEach((s, i) => {
      const at = timeline.scenes[i] ? timeline.scenes[i].t0 : 0;
      if (i === 0 || (at - last >= 75 && s.title && timeline.total - at > 40)) { chapters.push([i === 0 ? 0 : at, i === 0 ? 'Intro' : s.title]); last = at; }
    });
    const words2 = [...new Set((script.title.toLowerCase().match(/[a-z']{4,}/g) || []))].slice(0, 6);
    const tags = [...new Set([...words2, 'life stories', 'true stories', 'stories for seniors', 'storytime', 'the quiet years', 'wisdom', 'aging gracefully', 'everyday life'])].slice(0, 14);
    const description = [script.hook || script.title, '', 'Have you ever had a moment like this? Tell us about it in the comments.', '', ...(chapters.length >= 3 ? chapters.map(([t, name]) => `${mmss(t)} ${name}`) : []), '', 'Subscribe to The Quiet Years for more stories about the small moments that make a life.', '', tags.slice(0, 6).map(t => '#' + t.replace(/[^a-z0-9]/g, '')).join(' ')].join('\n');
    const text = [`TITLE:\n${script.title}`, '', 'DESCRIPTION:', description, '', `TAGS:\n${tags.join(', ')}`].join('\n');
    return { title: script.title, description, tags, hashtags: tags.slice(0, 6).map(t => '#' + t.replace(/[^a-z0-9]/g, '')), chapters: chapters.map(([t, name]) => ({ t, name })), text };
  }

  return {
    MIN_MINUTES, MAX_MINUTES, DEFAULT_MINUTES, SCENE_SECONDS, BATCH, NARRATION_MIN, NARRATION_MAX, LEAD, TAIL, FPS,
    ROLES, ROLE_ALIAS, FACES, FACE_ALIAS, POSES, POSE_ALIAS, PLACES, PLACE_ALIAS, FX, CAMS, TODS, CATEGORIES, categoryOf,
    STORY_DECK, recipeOf, storyHistory, selectRecipe,
    FILM_SHOTS, FILM_SOUNDS, filmMinutes, filmCount, filmTiming, isFilm,
    STYLE_IDS, options, problems, sceneCount, words, flat, splitSentences, sentenceTimes, captionPieces, estimateSpoken,
    placeOf, roleOf, poseOf, faceOf, camOf, todOf, slotFor,
    buildOutlineInstruction, buildScenesInstruction, buildTitlesInstruction, extractJson, parseOutline, parseScenes, checkScenes, fixText, assemble, parseTitles,
    normalizeScript, compile, publishPack, thumbTextOf, thumbTexts, thumbMoments
  };
});
