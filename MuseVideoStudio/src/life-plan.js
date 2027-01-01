/* Tab «Truyện đời thường»: lập kế hoạch truyện.
   Muse viết truyện thành JSON (dàn ý → từng lượt vài cảnh) bằng một BỘ TỪ VỰNG CỐ ĐỊNH (bối cảnh, vai, tư thế, nét mặt) để bộ vẽ canvas (life-draw.js)
   vẽ được; file này: tùy chọn, soạn lời nhờ Muse, đọc + chuẩn hóa JSON, dựng dòng thời gian theo độ dài giọng đọc, phụ đề, gói đăng YouTube.
   Không dùng DOM/Node API nên chạy được ở tiến trình chính, giao diện và kiểm thử. */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.lifePlan = factory();
})(typeof window !== 'undefined' ? window : globalThis, function () {
  'use strict';

  const Subtitle = typeof module === 'object' && module.exports ? require('./life-subtitle.js') : globalThis.lifeSubtitle;   // font / cỡ / vị trí phụ đề 3D
  const Nations = typeof module === 'object' && module.exports ? require('./life-nations.js') : globalThis.lifeNations;   // màu quân phục + cờ theo nước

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

  // ---------------------------------------------------------------- nhóm «Chiến tranh» (chỉ dựng bằng Blender; không có trong bộ vẽ canvas)
  const WAR_ROLES = ['soldier', 'officer', 'medic'];
  Object.assign(ROLES, {
    soldier: 'người lính (trang phục và mũ theo thời kỳ; cần «side»: a hoặc b, hai phe chỉ khác màu quân phục)',
    officer: 'sĩ quan / chỉ huy (mũ, vai áo hoặc áo choàng theo thời kỳ; cần «side»)',
    medic: 'quân y / người cứu thương (khăn hoặc mũ sáng màu, túi y tế bên hông; cần «side»)'
  });
  Object.assign(ROLE_ALIAS, {
    infantry: 'soldier', trooper: 'soldier', private: 'soldier', sergeant: 'soldier', knight: 'soldier', guard: 'soldier', sentry: 'soldier', archer: 'soldier', warrior: 'soldier', legionary: 'soldier', guerrilla: 'soldier', scout: 'soldier', rifleman: 'soldier', fighter: 'soldier', recruit: 'soldier', courier: 'soldier', messenger: 'soldier', radioman: 'soldier', sapper: 'soldier', engineer: 'soldier',
    captain: 'officer', commander: 'officer', general: 'officer', lieutenant: 'officer', colonel: 'officer', major: 'officer', chief: 'officer', marshal: 'officer',
    nurse: 'medic', healer: 'medic', corpsman: 'medic', surgeon: 'medic', paramedic: 'medic', stretcher_bearer: 'medic'
  });
  Object.assign(POSES, {
    hold_rifle: { d: 'đứng nghỉ, giữ vũ khí dài thẳng bên người (KHÔNG nhắm bắn)', war: 1 }, walk_rifle: { d: 'đi bộ, tay giữ vũ khí dài bên người', war: 1 },
    hold_spear: { d: 'đứng giữ ngọn giáo thẳng bên người (cổ đại / trung đại / hư cấu)', war: 1 }, walk_spear: { d: 'đi bộ chống ngọn giáo', war: 1 },
    hold_flag: { d: 'đứng giữ cột cờ hiệu (màu theo phe)', war: 1 }, hold_letter: { d: 'hai tay cầm và đọc một lá thư, cúi đầu nhẹ', war: 1 },
    salute: { d: 'đưa tay phải lên chào', war: 1 }, signal: { d: 'giơ một tay cao ra hiệu (tiến lên, dừng lại, gọi người)', war: 1 },
    crouch: { d: 'ngồi xổm thấp, hai tay trước gối (nấp, quan sát, lắng nghe)', war: 1 }, kneel: { d: 'quỳ một gối, cúi đầu (tưởng niệm, kiểm tra mặt đất, chăm sóc ai đó)', war: 1 },
    aim_rifle: { d: 'đứng nhắm súng về phía trước, xa khỏi khung hình (chỉ khi thời kỳ có súng; KHÔNG nhắm vào người nào đang hiện trong cảnh)', war: 1 },
    fire_rifle: { d: 'đứng bắn súng về phía trước, xa khỏi khung hình: giật súng, lửa nòng, khói (chỉ thời kỳ có súng; không cho thấy ai bị trúng)', war: 1 },
    // chuyển động thật (dữ liệu quay chuyển động CMU): pose di chuyển cần «at» mới để người đi tới chỗ đó
    run_rifle: { d: 'chạy nhanh cầm súng sang chỗ mới (cần «at» khác chỗ cũ)', war: 1 }, run_fire: { d: 'vừa chạy vừa bắn về phía trước, xa khung hình (cần «at» mới)', war: 1 },
    crouch_run: { d: 'chạy khom người thấp sang chỗ nấp mới (cần «at» mới)', war: 1 }, creep: { d: 'đi khom thận trọng, súng sẵn sàng (cần «at» mới)', war: 1 },
    kneel_fire: { d: 'quỳ một gối nhắm bắn về phía trước, xa khung hình', war: 1 }, prone_aim: { d: 'nằm sấp nhắm súng về phía trước', war: 1 },
    prone_fire: { d: 'nằm sấp bắn về phía trước, xa khung hình', war: 1 }, hit_dirt: { d: 'nằm rạp xuống đất tránh đạn pháo rồi nằm yên', war: 1 },
    get_up: { d: 'từ tư thế nằm sấp đứng dậy', war: 1 }, crawl: { d: 'trườn sấp sát đất sang chỗ mới (cần «at» mới)', war: 1 },
    crawl_high: { d: 'bò bằng tay và gối sang chỗ mới (cần «at» mới)', war: 1 }, roll: { d: 'lăn ngang trên mặt đất sang chỗ bên cạnh (cần «at» mới)', war: 1 },
    duck: { d: 'giật mình cúi rạp người né khi đạn pháo nổ gần rồi đứng lại', war: 1 }, throw_grenade: { d: 'ném lựu đạn thật xa về phía trước, xa khung hình (chỉ thời kỳ có súng)', war: 1 }, reload: { d: 'quỳ thay băng đạn: hạ súng, tay trái thay đạn, cúi nhìn súng rồi đưa súng lên (chỉ thời kỳ có súng)', war: 1 }, plant_charge: { d: 'ngồi xổm đặt khối bộc phá sát chân lô cốt / cầu, hai tay ấn xuống đất (chỉ thời kỳ có súng)', war: 1 }
  });
  Object.assign(POSE_ALIAS, { aim: 'aim_rifle', aim_gun: 'aim_rifle', take_aim: 'aim_rifle', aiming: 'aim_rifle', shoot: 'fire_rifle', shooting: 'fire_rifle', fire: 'fire_rifle', firing: 'fire_rifle', fire_gun: 'fire_rifle', rifle: 'hold_rifle', gun: 'hold_rifle', hold_gun: 'hold_rifle', at_ease: 'hold_rifle', spear: 'hold_spear', flag: 'hold_flag', banner: 'hold_flag', read_letter: 'hold_letter', letter: 'hold_letter', saluting: 'salute', wave_forward: 'signal', advance: 'signal', beckon: 'signal', crouching: 'crouch', take_cover: 'crouch', run: 'run_rifle', running: 'run_rifle', sprint: 'run_rifle', charge: 'run_rifle', rush: 'run_rifle', run_and_shoot: 'run_fire', run_shoot: 'run_fire', crouch_walk: 'creep', sneak: 'creep', stalk: 'creep', kneel_shoot: 'kneel_fire', kneel_aim: 'kneel_fire', prone: 'prone_aim', lie_prone: 'prone_aim', prone_shoot: 'prone_fire', go_prone: 'hit_dirt', hit_the_dirt: 'hit_dirt', dive: 'hit_dirt', stand_up: 'get_up', rise: 'get_up', belly_crawl: 'crawl', low_crawl: 'crawl', high_crawl: 'crawl_high', crawl_knees: 'crawl_high', roll_side: 'roll', log_roll: 'roll', grenade: 'throw_grenade', reloading: 'reload', change_mag: 'reload', reload_rifle: 'reload', place_charge: 'plant_charge', set_charge: 'plant_charge', plant_bomb: 'plant_charge', satchel: 'plant_charge', place_explosive: 'plant_charge', throw: 'throw_grenade', ducking: 'duck', flinch: 'duck', squat: 'crouch', kneeling: 'kneel', pray: 'kneel', mourn: 'kneel', march: 'walk_rifle' });
  const warSeats = n => seq('seat', n);
  Object.assign(PLACES, {
    battlefield: { label: 'chiến trường ngoài trời (đồng cỏ, đồi xa, khói bay phía chân trời; cờ hiệu và lều ở thời cổ, dây thép gai và hố đạn ở thời hiện đại)', seats: warSeats(2), stands: seq('stand', 6), war: 1 },
    trench: { label: 'chiến hào / công sự (bao cát hoặc hàng cọc gỗ, ván lót đường, đèn bão)', seats: warSeats(2), stands: seq('stand', 6), war: 1 },
    ruins: { label: 'phố hoặc làng đổ nát (tường gạch gãy, đống gạch, cây cháy, khói xa; không có người nằm)', seats: warSeats(2), stands: seq('stand', 6), war: 1 },
    fortress: { label: 'thành lũy / cổng thành đá (tường có lỗ châu mai, tháp tròn, cờ hiệu, đuốc)', seats: warSeats(2), stands: [...seq('stand', 5), 'door'], war: 1 },
    warcamp: { label: 'doanh trại ngoài trời (lều, lửa trại ở giữa, thùng gỗ, thùng phuy, cờ)', seats: warSeats(3), stands: [...seq('stand', 5), 'door'], war: 1 },
    jungle: { label: 'rừng rậm / lối mòn (cây cao, dương xỉ; thời Việt Nam có thêm tre và ruộng nước phía sau)', seats: warSeats(2), stands: seq('stand', 6), war: 1 },
    warroom: { label: 'phòng chỉ huy trong nhà (bàn bản đồ ở giữa, đèn bão, giá thư và cờ; thời hiện đại có điện đài)', seats: warSeats(3), stands: [...seq('stand', 5), 'door'], war: 1 },
    sea: { label: 'trên biển / boong tàu (nước mênh mông, tàu khác ở xa, lan can; thời hiện đại là boong tàu chiến, thời cổ là thuyền chiến chèo tay hoặc thuyền buồm)', seats: warSeats(2), stands: seq('stand', 6), war: 1 },
    sky: { label: 'trên không: khoang máy bay hoặc trực thăng, cửa sổ nhìn ra mây, máy bay khác bay cạnh (CHỈ thời Thế chiến 2 và Việt Nam; thời cổ / hư cấu không có máy bay, hãy dùng fortress)', seats: warSeats(2), stands: seq('stand', 6), war: 1 },
    airfield: { label: 'sân bay dã chiến: đường băng, máy bay đậu, xe nhiên liệu, nhà chứa máy bay (CHỈ thời Thế chiến 2 và Việt Nam; thời cổ / hư cấu hãy dùng warcamp)', seats: warSeats(2), stands: seq('stand', 6), war: 1 },
    hamlet: { label: 'làng quê còn nguyên vẹn: nhà ngói hoặc nhà tranh, đường đất, cây to, nhà thờ ở châu Âu (làng bị tàn phá dùng ruins)', seats: warSeats(2), stands: seq('stand', 6), war: 1 },
    mountain: { label: 'vùng đồi núi / đèo: sườn dốc, đá, thông, đỉnh xa phủ tuyết', seats: warSeats(2), stands: seq('stand', 6), war: 1 },
    landing: { label: 'bãi biển đổ bộ: cát, sóng, tàu ngoài khơi, chướng ngại vật và dây thép gai; thời cổ là bờ biển có thuyền kéo lên bãi', seats: warSeats(2), stands: seq('stand', 6), war: 1 },
    desert: { label: 'sa mạc / vùng khô cằn: cồn cát, đá, nắng gắt, khói xa', seats: warSeats(2), stands: seq('stand', 6), war: 1 },
    snow: { label: 'cánh đồng tuyết / rừng thông mùa đông: tuyết trắng, lều phủ tuyết, lửa trại', seats: warSeats(2), stands: seq('stand', 6), war: 1 },
    river: { label: 'bờ sông / cầu qua sông: sông rộng, cầu gỗ, thuyền, bờ bên kia có cây', seats: warSeats(2), stands: seq('stand', 6), war: 1 }
  });
  Object.assign(PLACE_ALIAS, {
    frontline: 'battlefield', warzone: 'battlefield', hillside: 'mountain', mountain_pass: 'mountain', no_mans_land: 'battlefield',
    foxhole: 'trench', bunker: 'trench', dugout: 'trench', earthwork: 'trench', palisade: 'trench', checkpoint: 'trench',
    rubble: 'ruins', destroyed_village: 'ruins', burned_village: 'ruins', ghost_town: 'ruins', bombed_village: 'ruins',
    castle: 'fortress', citadel: 'fortress', rampart: 'fortress', stronghold: 'fortress', city_gate: 'fortress', watchtower: 'fortress',
    campfire: 'warcamp', army_camp: 'warcamp', war_camp: 'warcamp', bivouac: 'warcamp', barracks: 'warcamp', field_hospital: 'warcamp', encampment: 'warcamp',
    rainforest: 'jungle', jungle_path: 'jungle', rice_paddy: 'jungle', bamboo_grove: 'jungle', riverbank: 'river',
    headquarters: 'warroom', command_post: 'warroom', war_room: 'warroom', map_room: 'warroom', command_tent: 'warroom'
  });
  // Từ khóa đổi sang nơi chiến tranh: chỉ dùng cho truyện chiến tranh (không để chữ như «airport», «office», «friendship» trong truyện đời thường bị đổi thành biển hoặc tuyết).
  const WAR_PLACE_ALIAS = {
    ship: 'sea', boat: 'sea', warship: 'sea', deck: 'sea', ocean: 'sea', naval: 'sea', harbor: 'sea', harbour: 'sea', port: 'sea', seaside: 'sea', galley: 'sea', open_sea: 'sea',
    aircraft: 'sky', airplane: 'sky', plane: 'sky', cockpit: 'sky', bomber: 'sky', helicopter: 'sky', in_flight: 'sky', airborne: 'sky',
    airbase: 'airfield', runway: 'airfield', hangar: 'airfield', airstrip: 'airfield', air_base: 'airfield',
    hamlet_road: 'hamlet', farmstead: 'hamlet', farmhouse: 'hamlet', war_village: 'hamlet', peaceful_village: 'hamlet', settlement: 'hamlet',
    cliff: 'mountain', ridge: 'mountain', peak: 'mountain', highlands: 'mountain', mountains: 'mountain', mountain_road: 'mountain', hills: 'mountain',
    beachhead: 'landing', landing_beach: 'landing', shoreline: 'landing', coast: 'landing', coastline: 'landing', war_beach: 'landing',
    dunes: 'desert', oasis: 'desert', wasteland: 'desert', badlands: 'desert',
    tundra: 'snow', blizzard: 'snow', winter_field: 'snow', snowfield: 'snow', ice: 'snow',
    river_crossing: 'river', ford: 'river', bridge: 'river', river_bank: 'river', creek: 'river',
    village: 'hamlet', countryside: 'hamlet', beach: 'landing', lake: 'river', forest: 'jungle', hill: 'mountain', mountain_top: 'mountain', sand: 'desert', winter: 'snow', sky_above: 'sky', air: 'sky', sea_battle: 'sea', airport: 'airfield', air_field: 'airfield'
  };
  const isWarPlace = p => Boolean(PLACES[p] && PLACES[p].war);

  const CATEGORIES = [
    { id: 'kindness', label: 'Lòng tốt giữa người lạ', ask: 'một khoảnh khắc tử tế nhỏ giữa hai người xa lạ khiến người kể nghĩ mãi' },
    { id: 'aging', label: 'Cảm giác già đi', ask: 'một việc rất thật của tuổi già (ví dụ: thôi lái xe, máy trợ thính, cầu thang và chỗ ngủ, thuốc và lịch khám, điện thoại và ngân hàng, sống một mình, ngày đầu nghỉ hưu, con muốn đón về ở chung, mảnh vườn quá sức), xoay quanh quyền tự quyết, niềm vui mới hoặc một giới hạn thực tế sau 60' },
    { id: 'family', label: 'Gia đình & con cháu', ask: 'quan hệ gia đình hôm nay: kỳ vọng, việc nhà, ranh giới, tiền nong, chăm sóc, hoặc một niềm vui chung' },
    { id: 'friends', label: 'Bạn cũ', ask: 'tình bạn lâu năm đang tiếp diễn: làm chung, bất đồng, san sẻ, hoặc thử điều mới cùng nhau' },
    { id: 'work', label: 'Công việc & nghỉ hưu', ask: 'việc làm, nghề tay trái, tình nguyện hoặc một vai trò mới sau nghỉ hưu' },
    { id: 'memory', label: 'Kỷ vật & ký ức', ask: 'một vật, nơi hoặc thói quen có quá khứ nhưng làm thay đổi một việc cụ thể trong hiện tại' },
    { id: 'war', label: 'Chiến tranh', ask: 'một câu chuyện chiến tranh không đồ họa, có con người ở trung tâm, một chi tiết riêng khó quên và một cái kết thỏa mãn' }
  ];
  const categoryOf = id => CATEGORIES.find(c => c.id === String(id || '')) || null;

  // Mỗi thẻ thay đổi cả tình huống, nhịp kể và bố cục cảnh. Hạt giống là gợi ý, không phải tiêu đề cố định.
  const STORY_DECK = [
    ['house','Gia đình: ai được quyền quyết định?', 'family aging', 'kitchen porch', 'đối thoại', 'Căng nhưng công bằng. Mở bằng một quyết định đã được người khác sắp sẵn. Hai bên đều có lý. Một đề nghị mới đổi cuộc nói chuyện; kết bằng hành động cụ thể, không hòa giải một cách dễ dãi.'],
    // truyện người già: đứng ngay sau thẻ đầu để được chọn sớm
    ['keys', 'Chùm chìa khóa xe', 'aging family', 'porch street kitchen', 'giằng co rồi tự quyết', 'Người con muốn cất chìa khóa xe. Mở lúc chìa khóa đã không còn ở chỗ cũ. Người già có lý lẽ và cũng có một lỗi thật; tự đặt điều kiện mới bằng một việc làm thấy được.'],
    ['phonecall', 'Cuộc gọi xưng là cháu', 'aging family kindness', 'kitchen home', 'hồi hộp theo từng câu', 'Một giọng lạ xưng là cháu cần tiền gấp. Người già nghi ngờ nhờ một chi tiết riêng trong nhà, hỏi lại, rồi gọi cho người thân. Kể rõ cảm giác sợ và cách giữ bình tĩnh, không dạy đời.'],
    ['kitchenwar', 'Hai người nghỉ hưu giành một cái bếp', 'aging family', 'kitchen market', 'hài leo thang', 'Ông mới nghỉ hưu quyết sắp xếp lại bếp của bà. Ba lần cải tiến, ba lần rắc rối, đối đáp ngắn và vui. Kết bằng việc chia phần mỗi người một góc, có một cú gọi lại buồn cười.'],
    ['retire', 'Buổi sáng thứ hai không phải đi làm', 'aging work', 'kitchen garden street', 'một ngày lạc nhịp', 'Người kể vẫn dậy đúng giờ, mặc đồ đi làm. Từng việc trong ngày cho thấy họ chưa biết làm gì với thời gian, đến khi một việc nhỏ của người khác cần đúng tay nghề cũ.'],
    ['movein', 'Về ở chung hay ở lại', 'aging family', 'porch home kitchen', 'đối thoại', 'Con mời về ở chung, đã dọn sẵn phòng. Người già thử một đêm, thấy cái được và cái mất, rồi đề nghị một cách thứ ba cụ thể. Hai bên đều thương nhau.'],
    ['sellhouse', 'Đóng thùng căn nhà bốn mươi năm', 'aging memory family', 'home porch bedroom', 'từng căn phòng', 'Mỗi cảnh đóng một thùng, mỗi món đồ gây một lựa chọn: giữ, cho, bỏ. Món cuối cùng làm người già đổi ý về một chuyện đã quyết, không phải về việc bán nhà.'],
    ['stairs', 'Mười bốn bậc cầu thang', 'aging family', 'home bedroom', 'thử thách nhỏ mỗi ngày', 'Đầu gối khiến cầu thang thành chuyện lớn. Người già giấu, người nhà nhận ra. Thử vài cách vụng về rồi chấp nhận một thay đổi mà vẫn giữ được điều mình quý. Không lời khuyên y khoa.'],
    ['hearing', 'Bữa cơm đông người không nghe rõ', 'aging family friends', 'kitchen cafe', 'hiểu lầm dây chuyền', 'Người già gật đầu dù không nghe rõ và lỡ đồng ý một việc lớn. Những hiểu lầm vừa buồn cười vừa chạnh lòng, đến khi họ dám nói mình không nghe được.'],
    ['videocall', 'Học bấm một nút để thấy cháu', 'aging family', 'home library kitchen', 'thử rồi sửa', 'Cháu ở xa, cuộc gọi hình đầu tiên hỏng liên tiếp. Một người học, một người sốt ruột dạy. Kết bằng một điều chỉ thấy được qua màn hình.'],
    ['firstdish', 'Món canh chỉ người kia biết nấu', 'aging memory family', 'kitchen market', 'làm theo trí nhớ', 'Người bạn đời đã mất, người còn lại lần đầu đi chợ nấu món quen. Sai hai lần, một người bán hàng hoặc người con nhớ ra một mẩu. Món không giống hệt nhưng có người cùng ăn.'],
    ['dance', 'Lớp khiêu vũ ở tuổi bảy mươi', 'aging friends', 'classroom park', 'tập dượt rồi ứng biến', 'Ghi tên vì thua một câu đố vui. Vụng về, muốn bỏ, rồi một người bạn cùng lớp cần đúng họ làm bạn nhảy. Kết bằng buổi diễn nhỏ có sơ suất mà vui.'],
    ['anniversary', 'Năm mươi năm, hai trí nhớ khác nhau', 'aging family memory', 'kitchen lakeside', 'cãi yêu', 'Hai vợ chồng kể lại ngày đầu gặp nhau khác hẳn nhau trước giờ tiệc. Một tấm ảnh hoặc vé cũ phân xử, và cả hai đều sai một chỗ dễ thương.'],
    ['grandweek', 'Một tuần trông cháu', 'aging family', 'kitchen park garden', 'mỗi ngày một sự cố', 'Ông bà tưởng mình thạo, cháu đến với thói quen khác hẳn. Mỗi ngày một chuyện nhỏ; cuối tuần đứa cháu mang về một thói quen của ông bà.'],
    ['opnight', 'Đêm trước ngày vào viện', 'aging family', 'bedroom kitchen clinic', 'đếm giờ', 'Chuẩn bị túi đồ trước một ca mổ đã hẹn. Những việc vặt che giấu nỗi lo, đến khi một người nói thẳng điều mình sợ và nhờ một việc cụ thể. Không mô tả hay khuyên về y khoa.'],
    ['bankclose', 'Quầy ngân hàng không còn người', 'aging kindness', 'office street', 'kiên trì', 'Quầy quen đóng, thay bằng máy. Người già không chịu để con làm hộ, học từng bước giữa hàng người sốt ruột, và giúp lại một người đi sau.'],
    ['rehire', 'Xin việc lại ở tuổi sáu mươi tám', 'aging work', 'market cafe office', 'bị nghi ngờ rồi chứng tỏ', 'Người quản lý trẻ lịch sự từ chối. Một sự cố trong ca thử cần kinh nghiệm cũ. Người già tự chọn số giờ mình muốn, không nhận hết.'],
    ['neighbor', 'Ông cụ khó tính và hàng xóm mới', 'aging kindness', 'porch street garden', 'từ đối đầu tới giúp nhau', 'Mở bằng một cuộc cãi vì chuyện rất nhỏ. Mỗi lần chạm mặt lộ thêm một điều. Giúp nhau bằng việc làm, không ai xin lỗi thành lời cho tới câu cuối.'],
    ['emptychair', 'Chiếc ghế trống ở bàn thứ tư', 'aging friends memory', 'cafe park', 'thói quen bị đứt', 'Nhóm bạn già vẫn gặp mỗi tuần, hôm nay một ghế trống. Người kể đi tìm, thấy bạn đang ngại vì một chuyện khó nói, và đem cả bàn đến theo cách vui.'],
    ['plot', 'Mảnh vườn quá sức', 'aging friends', 'garden porch', 'nhượng một nửa', 'Không còn cúi nổi để làm cả vườn. Từ chối giúp, làm hỏng một vụ nhỏ, rồi chia luống cho một người đang cần đất. Kết bằng lần hái đầu tiên.'],
    ['sharing', 'Chia đồ khi còn đang sống', 'aging family memory', 'kitchen home', 'đối thoại có bất ngờ', 'Bà gọi các con đến chọn đồ ngay bây giờ. Một món hai người cùng muốn, và món không ai muốn lại là món bà quý nhất. Kết bằng việc bà kể vì sao.'],
    ['wayhome', 'Một lần quên đường về', 'aging family', 'street park home', 'lo rồi vững', 'Người già bỗng không nhận ra lối quen trong vài phút. Xấu hổ muốn giấu, cuối cùng nói với một người thân và cùng đặt ra một cách giữ tự do đi dạo. Không chẩn đoán, không dọa.'],
    ['reading', 'Giờ đọc sách cho bọn trẻ', 'aging work kindness', 'library classroom', 'đổi cách làm', 'Người già tình nguyện đọc sách, bọn trẻ không chịu nghe. Bỏ sách, kể một chuyện nghề của mình, một đứa trẻ ít nói nhất hỏi câu làm đổi buổi sau.'],
    ['latefriend', 'Người bạn mới ở ghế đá', 'aging friends', 'park cafe lakeside', 'e dè rồi thân', 'Hai người góa cùng tranh một chỗ ngồi mỗi sáng. Từ khó chịu tới hẹn nhau, các con phản ứng, người già tự quyết nhịp của mình. Ấm áp, không sến.'],
    ['uniform', 'Bộ đồ đi làm cũ', 'aging memory work', 'bedroom workshop street', 'việc cần tay nghề', 'Đang định đem cho bộ đồ nghề cũ thì có người cần đúng việc đó. Làm lại lần nữa, chậm hơn nhưng tinh hơn, rồi dạy lại cho một người trẻ.'],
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

  // Thời kỳ, người kể, thời tiết: do TOOL chọn (không để Muse tự chọn) để các tập khác nhau thật sự, tránh «khuôn mẫu» hàng loạt.
  const WAR_ERAS = {
    ancient: 'thời cổ đại / trung đại (trước thuốc súng: giáo, kiếm, cung, khiên, mũ sắt, áo giáp vải / da / xích, thành lũy, doanh trại, cờ hiệu; không có súng)',
    ww2: 'Thế chiến 2 (1939–1945): hầm hào, mũ sắt, súng trường, điện đài, thành phố đổ nát, hậu phương',
    vietnam: 'Chiến tranh Việt Nam (khoảng 1955–1975): rừng, ruộng nước, sông, làng, trạm quân y dã chiến; kể từ góc nhìn con người, không đứng về phía chính trị nào',
    fiction: 'thế giới hư cấu, không nêu rõ thời đại (hai đội quân và nơi chốn do bạn tự đặt tên; không súng hiện đại, đồ vật cổ điển)'
  };
  const WAR_VANTAGE = {
    ancient: ['a ferryman whose boat both armies need', 'an apprentice blacksmith repairing helmets', 'a camp cook counting the last sacks of grain', 'a scribe who copies the orders', 'a shepherd whose flock is on the road', 'a standard-bearer\'s younger sibling', 'a healer who knows river herbs', 'a mason rebuilding a wall by night'],
    ww2: ['a radio operator with one working battery', 'a baker in a besieged town', 'a railway signalman', 'a field nurse on the night shift', 'a truck driver on a mined road', 'a village schoolteacher', 'a mapmaker for a small unit', 'a mechanic who keeps one old engine alive', 'a young courier on a bicycle'],
    vietnam: ['a combat medic', 'a rice farmer whose field lies on the path', 'a radio operator in the rain', 'an engineer repairing a bridge', 'a river boat pilot', 'a village schoolteacher', 'a nurse in a field clinic', 'a mechanic fixing a jeep', 'a young porter carrying supplies'],
    fiction: ['a bell-ringer in a walled city', 'a cartographer of the border', 'a messenger with a sealed letter', 'a bridge-keeper', 'a baker who feeds both sides', 'a lantern-maker', 'a mountain guide', 'an apprentice healer']
  };
  // Chuyện thật (mọi thời kỳ trừ «fiction»): «góc kể» thay cho nghề hư cấu của người kể; mỗi góc vẫn phải là người / đơn vị có thật trong nguồn.
  const WAR_LENS = [
    'one soldier whose own account of the day survives', 'the officer who had to make the decision', 'a small unit at the centre of the action',
    'a medic, signaller or driver named in the record', 'the crew of one tank, plane, boat or gun', 'the people of a village or town caught in the fighting',
    'a scout or runner who carried the news', 'the engineers who built, held or blew a crossing'
  ];
  const warTrueEra = era => Boolean(WAR_ERAS[era]) && era !== 'fiction';
  const WAR_WEATHER = ['dense fog before dawn', 'cold steady rain', 'the first snow of the year', 'dry heat and dust', 'a clear, windy morning', 'a long copper-colored dusk', 'a night under a bright moon', 'mud after a week of rain'];
  const WAR_DECK = [
    // ---- chuyện con người (kind = human)
    ['wh_truce', 'Một buổi chiều ngừng bắn', 'war', 'battlefield warcamp ruins', 'đồng hồ ngừng bắn', 'Hai phe tạm ngừng bắn vì MỘT việc thực tế (chôn cất, thu hoạch, đổi người, sửa cầu). Đồng hồ là khi việc đó xong. Người kể phải cùng người phe kia làm một việc nhỏ cần cả hai. Giữ căng bằng nghi ngờ nhỏ: ai nhìn ai, ai cầm gì. Đích đến: ngừng bắn giữ được, và cái giá hoặc món quà nhỏ nó để lại; hai bên không thành bạn, nhưng một hành động đã đổi cách họ nhìn nhau.'],
    ['wh_ration', 'Bữa ăn không đủ chia', 'war', 'warcamp trench home', 'đếm theo bữa ăn', 'Có một số lượng lương thực / nước rất cụ thể (nói rõ con số). Mỗi cảnh là một bữa hoặc một lần chia, và mỗi lần chia lộ ra một người. Người kể phải chọn ai nhận phần. Kết: lựa chọn đó có hệ quả nhìn thấy được ở bữa cuối, không phải bài học nói ra.'],
    ['wh_message', 'Mệnh lệnh đã cũ', 'war', 'warroom jungle trench', 'giữ bí mật rồi lộ ra', 'Người đưa tin / điện đài nhận ra lệnh mình đang mang đã lỗi thời hoặc sai vì một chi tiết nhỏ chỉ mình thấy. Phải quyết định có làm theo lệnh hay không, và thuyết phục người khác trong thời gian ngắn. Kết: cái giá và kết quả của quyết định, cho thấy bằng một hình ảnh cụ thể (cây cầu còn nguyên, một đoàn người đi qua).'],
    ['wh_craft', 'Cái nghề giữ người', 'war', 'warcamp ruins fortress', 'thử thách tay nghề', 'Một thợ (rèn, sửa đồng hồ, vẽ bản đồ, làm bánh, sửa điện đài) có kỹ năng mà cả hai phía cần. Cho thấy kỹ năng bằng thao tác cụ thể từng bước. Xung đột: làm gì, cho ai, giá nào. Kết: món đồ họ làm ra xuất hiện lần cuối ở nơi không ai ngờ, trả lời câu hỏi đặt ra ở đầu.'],
    ['wh_return', 'Con đường về nhà', 'war', 'jungle ruins home street', 'chuyến đi ba lần gặp', 'Sau khi tiếng súng ngừng, một người đi bộ về nhà qua ba lần gặp gỡ, mỗi lần mang một yêu cầu nhỏ và một cái giá. Không đoàn tụ sến súa. Đích đến: ngôi nhà đã khác, và hành động đầu tiên của người về trong ngôi nhà đó nói lên điều họ đã mang về.'],
    ['wh_child', 'Đứa trẻ giữ một thứ', 'war', 'ruins market home', 'nhiệm vụ của đứa trẻ', 'Một đứa trẻ (role child) giữ một thứ cụ thể (con dê, cây đèn, quyển sách, chìa khóa) trong thành phố bị vây. Người kể giúp mà không giải quyết hộ. Mỗi cảnh là một lần thứ đó suýt mất. Kết: thứ đó được dùng vào đúng việc, làm đổi một người lớn.'],
    ['wh_night', 'Ca đêm của người cứu thương', 'war', 'warcamp ruins clinic', 'ba quyết định trong một đêm', 'Một đêm, ba quyết định nối nhau (ai chăm trước, dùng vật tư cuối cùng cho ai, có đánh thức chỉ huy không). Không tả vết thương; chỉ tả người, hơi thở, đèn, tiếng bước chân. Kết: bình minh cho thấy hệ quả cả ba quyết định bằng hình ảnh yên lặng.'],
    ['wh_bell', 'Tiếng chuông bị cấm', 'war', 'fortress ruins market', 'giữ một nghi thức', 'Có một âm thanh / nghi lễ / thói quen hằng ngày (chuông, kèn, bữa trà) mà một bên lệnh dừng hoặc cả hai bên đều nhớ. Người kể quyết định giữ nó. Mỗi lần nó vang lên thay đổi một người nghe. Kết: lần cuối nó vang là lúc nó có sức nặng nhất, và cho thấy tại sao nó đáng giữ.'],
    // ---- diễn biến trận đánh (kind = battle)
    ['wb_siege', 'Giữ thành theo diễn biến', 'war', 'fortress warroom ruins', 'thời gian trôi bằng vật cụ thể', 'KHÔNG dùng nhãn «Day 1 / Day 2 …» làm khung kể và không mở cảnh nào bằng số ngày. Chỉ nhắc số ngày THẬT của cuộc vây theo nguồn (có thể 3 ngày, có thể 50 ngày; không mặc định mười, không dùng chữ «ten days» làm khuôn tiêu đề) một hai lần ở chỗ có nghĩa (lúc quyết định, lúc kết). Thời gian trôi qua phải NHÌN và NGHE được: số đạn còn lại, giếng cạn dần, một chỗ ngồi trống, tiếng pháo đổi hướng, vết nứt rộng ra. Mỗi cảnh mở bằng một kiểu khác (hành động, âm thanh, lời nói, vật), có MỘT chi tiết chỉ có trong chuyện này; giữa các cảnh là các đợt đánh cụ thể, mỗi đợt MỘT cách khác (pháo vây, xung phong ban đêm, đào hầm, bó lựu đạn, lửa), để trí khôn thắng ở đâu thì thấy quân đánh ở đó. Đích đến: thành thoát vây, đàm phán hoặc bị bỏ lại có chủ ý; một chi tiết nhỏ lúc đầu quyết định lúc cuối.'],
    ['wb_pass', 'Giữ con đèo', 'war', 'battlefield jungle trench', 'địa hình và thời gian', 'Một nhóm nhỏ phải làm chậm một lực lượng lớn qua đèo đủ lâu để người khác thoát. Dựa vào địa hình, mưu mẹo và thời điểm (mốc giờ cụ thể), không dựa vào số lượng. Kết: họ đạt được mục tiêu, cái giá là một thứ cụ thể được để lại, và người kể biết điều đó có ý nghĩa gì.'],
    ['wb_river', 'Một con sông phải qua', 'war', 'jungle battlefield warcamp', 'chuẩn bị – qua sông – sau đó', 'Ba phần rõ: chuẩn bị (ai làm gì, vật gì thiếu), qua sông (sương, nước, tiếng động), sau khi qua (đếm lại, một thứ bị bỏ lại bên kia bờ). Điểm căng nằm ở tiếng động và ánh sáng chứ không phải đánh nhau. Kết: một vật hoặc người từ bờ bên kia trở lại đúng lúc.'],
    ['wb_ambush', 'Cuộc phục kích không nổ súng', 'war', 'jungle trench battlefield', 'dấu hiệu nhỏ', 'Một nhóm phát hiện sắp bị phục kích nhờ MỘT dấu hiệu nhỏ (chim bay, bụi, mùi khói, đồ vật đặt sai chỗ). Cả tập là chuỗi suy luận bằng quan sát, mỗi cảnh thêm một manh mối. Kết thúc bằng một lựa chọn không bắn, và hệ quả của việc đó.'],
    ['wb_bridge', 'Cây cầu và đồng hồ', 'war', 'battlefield warroom jungle', 'đồng hồ kỹ thuật', 'Một đội kỹ sư có đúng N phút để làm một việc với cây cầu (giữ hoặc phá, ghi rõ vì sao). Thao tác kỹ thuật cụ thể là trung tâm: từng bước, từng sự cố nhỏ. Kết: kết quả thực tế của cây cầu cho thấy ai đã được cứu hoặc điều gì được giữ lại.'],
    ['wb_signal', 'Tín hiệu qua thung lũng', 'war', 'battlefield fortress warroom', 'thông tin truyền đi', 'Thông tin phải đi qua thung lũng bằng cờ, đèn, trống hoặc điện đài, và mỗi lần truyền có thể sai. Mỗi cảnh là một lần tín hiệu bị hiểu sai hoặc bị chặn. Kết: tín hiệu cuối đến nơi theo cách bất ngờ nhưng đã được chuẩn bị từ đầu tập.'],
    ['wb_retreat', 'Rút lui trong tuyết', 'war', 'battlefield warcamp jungle', 'hành quân và kỷ luật', 'Đơn vị rút lui khó khăn: tốc độ bị kéo chậm bởi một người hoặc một thứ phải mang. Mỗi cảnh là một lần dừng và một quyết định về kỷ luật hoặc lòng tin. Kết: điều họ mang theo đến đích khác với điều họ bắt đầu mang.'],
    // ---- nơi mới: biển, trời, sân bay, làng, núi, bãi đổ bộ, sa mạc, tuyết, sông (cột 7 = thời kỳ được phép, bỏ trống = mọi thời kỳ)
    ['wb_convoy', 'Đoàn tàu qua đêm', 'war', 'sea landing', 'đếm theo hải lý và theo giờ gác', 'Một đoàn tàu (tàu chiến, tàu chở hàng) phải qua vùng biển nguy hiểm trước bình minh. Mỗi cảnh là một ca gác: thợ máy, người báo hiệu, pháo thủ, người gác radar / đài quan sát. Có một tàu chậm kéo cả đoàn; chọn bỏ lại hay chờ. Dùng cảnh biển, không bắn lung tung: mỗi loạt đạn đều có lý do.', 'ww2 vietnam'],
    ['wb_voyage', 'Chuyến vượt biển của hạm đội nhỏ', 'war', 'sea landing river', 'ngày – đêm – bão', 'Một hạm đội thuyền buồm / thuyền chèo (không có súng) vượt biển hoặc sông lớn để đến bờ bên kia. Gió, nước ngọt, người chèo kiệt sức và một con thuyền hỏng quyết định kết quả; cảnh giao tranh là cung tên, đá ném và thuyền va nhau, không có đạn nổ.', 'ancient fiction'],
    ['wb_airlift', 'Chuyến bay cuối trong ngày', 'war', 'airfield sky', 'từ chuẩn bị đến hạ cánh', 'Một phi hành đoàn (hoặc phi công trực thăng) có một nhiệm vụ cụ thể (chở thuốc, thả lương thực, đón người bị thương). Cảnh sân bay: thợ máy, đài chỉ huy, nạp nhiên liệu; cảnh trời: mây, pháo phòng không, đồng đội; cảnh cuối: hạ cánh với một thứ đã thay đổi.', 'ww2 vietnam'],
    ['wb_landing', 'Bãi đổ bộ lúc bình minh', 'war', 'landing sea battlefield', 'đếm ngược theo đợt sóng', 'Ba đợt đổ bộ nối nhau từ tàu lên bờ: chờ trên xuồng, chạy qua mép nước, tìm chỗ ẩn sau vật cản. Chỉ tả hành động và cảm giác của một tiểu đội (có tên), không tả thương vong cụ thể; sau cùng là một công việc nhỏ khi bãi đã giữ được.', 'ww2 vietnam'],
    ['wb_snow', 'Hành quân qua đèo tuyết', 'war', 'snow mountain', 'quãng đường và sức chịu đựng', 'Một đơn vị đi qua đèo tuyết với một thứ phải mang (đạn, thuốc, người ốm). Mỗi cảnh là một chặng nghỉ: lửa, giày ướt, chia thức ăn, ai kéo xe trượt; quyết định bỏ hay giữ một thứ nặng là cú chuyển chính.', 'ancient ww2 fiction'],
    ['wb_desert', 'Đoàn xe qua sa mạc', 'war', 'desert battlefield', 'nước và quãng đường', 'Một đoàn xe (hoặc đoàn lạc đà) phải đi qua vùng khô với số nước cụ thể. Mỗi cảnh là một lần dừng: bão cát, xe hỏng, giếng cạn; kẻ thù chỉ là bóng ở chân trời, điều đáng sợ là khát.'],
    ['wh_hamlet', 'Ngôi làng chưa bị đánh', 'war', 'hamlet home market', 'một ngày trước khi đơn vị tới', 'Làng còn nguyên: một ngày cuối cùng yên ổn (gặt, chợ, đám cưới nhỏ, sửa mái nhà) khi tin đơn vị sắp đi qua. Người làng quyết định chia sẻ gì và giữ lại gì. Kết bằng một việc nhỏ người làng làm cho người lính, không có hình ảnh bạo lực.'],
    ['wh_mountain', 'Người dẫn đường trên đèo', 'war', 'mountain snow river', 'ba ngã rẽ', 'Một người dẫn đường địa phương (thợ săn, người chăn dê, cô giáo vùng cao) đưa một nhóm qua núi, gặp ba ngã rẽ, mỗi ngã một lựa chọn với cái giá khác nhau. Người dẫn đường biết điều mà bản đồ không ghi.'],
    ['wh_ferry', 'Bến đò hai bờ', 'war', 'river hamlet', 'chuyến đò đầu và cuối ngày', 'Người lái đò chở người của cả hai phía, mỗi chuyến một hành khách và một việc cần. Chuyện kể bằng những chuyến đò nối nhau, kết bằng chuyến đò chở thứ không ai ngờ.']
  ].map(([id, label, groups, places, rhythm, direction, eras = '']) => Object.freeze({ id, label, groups: groups.split(' '), places: places.split(' '), rhythm, direction, eras: eras ? eras.split(' ') : [], kind: id.startsWith('wb_') ? 'battle' : 'human' }));
  STORY_DECK.push(...WAR_DECK);
  const WAR_KINDS = ['human', 'battle'];
  const pickAvoiding = (list, recent, rand) => {
    const fresh = list.filter(x => !recent.includes(x));
    const pool = fresh.length ? fresh : list;
    return pool[Math.floor(rand() * pool.length) % pool.length];
  };
  // Chọn thiết lập cho một tập: thời kỳ (nếu người dùng chưa chọn), người kể, thời tiết, loại chuyện; tránh những gì có trong các tập gần đây.
  function selectWarSetup({ era = '', kind = '', history = [], rand = Math.random } = {}) {
    const recent = history.slice(0, 6);
    // Tự chọn thì chỉ chọn thời kỳ có chuyện thật; «fiction» chỉ khi người dùng chọn rõ.
    const eraId = WAR_ERAS[era] ? era : pickAvoiding(Object.keys(WAR_ERAS).filter(warTrueEra), recent.slice(0, 2).map(h => h.era).filter(Boolean), rand);
    return {
      era: eraId,
      kind: WAR_KINDS.includes(kind) ? kind : pickAvoiding(WAR_KINDS, recent.slice(0, 1).map(h => h.warKind).filter(Boolean), rand),
      vantage: pickAvoiding(warTrueEra(eraId) ? WAR_LENS : WAR_VANTAGE[eraId], recent.map(h => h.vantage).filter(Boolean), rand),
      weather: pickAvoiding(WAR_WEATHER, recent.slice(0, 4).map(h => h.weather).filter(Boolean), rand),
      sides: Nations.pickSides(eraId, rand, recent.slice(0, 3).map(h => h.sides).filter(s => s?.length === 2))   // hai nước (thời kỳ có nước thật), quyết định màu áo + cờ
    };
  }
  const warSetupOf = x => {
    const e = x && typeof x === 'object' ? x : {};
    const era = WAR_ERAS[e.era] ? e.era : '';
    return era ? { era, kind: WAR_KINDS.includes(e.kind) ? e.kind : '', vantage: flat(e.vantage).slice(0, 120), weather: flat(e.weather).slice(0, 80), sides: Nations.validSides(era, e.sides) } : null;
  };

  function storyHistory(runs) {
    return (Array.isArray(runs) ? runs : []).filter(r => r && (r.storyRecipe || r.id || r.title || r.topic || r.premise || r.hook || r.opening || r.turn))
      .map(r => ({
        id: recipeOf(r.storyRecipe || r.id)?.id || '',
        title: flat(r.title || r.topic).slice(0, 140), hook: flat(r.hook).slice(0, 160),
        premise: flat(r.premise).slice(0, 220), turn: flat(r.turn).slice(0, 180),
        opening: Object.hasOwn(PLACES, r.opening) ? r.opening : '',
        era: WAR_ERAS[r.era] ? r.era : '', warKind: WAR_KINDS.includes(r.warKind) ? r.warKind : '', vantage: flat(r.vantage).slice(0, 120), weather: flat(r.weather).slice(0, 80), sides: Array.isArray(r.sides) ? r.sides.map(String).slice(0, 2) : [], signature: flat(r.signature).slice(0, 200), event: flat(r.event).slice(0, 160),
        createdAt: Number(r.createdAt) || 0,
        ...(cleanLook(r.look) ? { look: cleanLook(r.look) } : {}), ...(flat(r.first) ? { first: flat(r.first).slice(0, 160) } : {}), ...(flat(r.last) ? { last: flat(r.last).slice(0, 160) } : {})
      })).sort((a,b) => b.createdAt - a.createdAt).slice(0, 200);
  }

  function selectRecipe({ category = '', history = [], kind = '', era = '' } = {}) {
    const war = category === 'war';
    let pool = STORY_DECK.filter(r => r.groups.includes('war') === war && (!categoryOf(category) || r.groups.includes(category)));
    if (war && WAR_KINDS.includes(kind)) pool = pool.filter(r => r.kind === kind);
    if (war && WAR_ERAS[era]) { const ok = pool.filter(r => !r.eras || !r.eras.length || r.eras.includes(era)); if (ok.length) pool = ok; }   // công thức có giới hạn thời kỳ (máy bay, tàu hơi nước...) chỉ rơi vào đúng thời kỳ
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
    const span = t => (flat(t).toLowerCase().match(/\b(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|\d+)[ -](?:days?|nights?|hours?|weeks?)\b/) || [])[0] || '';
    if (span(outline.title) && history.slice(0, 4).some(r => span(r.title) === span(outline.title)))
      return 'Tiêu đề lặp cụm «' + span(outline.title) + '» của một tập gần đây. Đặt tiêu đề theo hành động hoặc vật cụ thể của riêng chuyện này; con số ngày/giờ chỉ nêu khi đúng sử liệu và khác tập trước.';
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

  // «Lệnh vẽ»: Muse chọn mùa, màu nhà, màu áo và đồ vật từng cảnh; bộ vẽ Live3D làm theo (tên khớp life-variety.js / life-props.js).
  const LOOK = {
    season: ['spring', 'summer', 'autumn'],
    wall: ['cream', 'sage', 'blue', 'peach', 'mustard', 'rose', 'mint', 'grey', 'brick', 'teal'],
    paper: ['plain', 'stripes', 'dots', 'pattern'],
    floor: ['honey', 'oak', 'walnut', 'cherry', 'pale', 'dark'],
    curtain: ['rust', 'linen', 'mustard', 'navy', 'wine', 'green', 'plum', 'ivory', 'denim', 'terracotta'],
    outfit: ['natural', 'blue', 'green', 'red', 'mustard', 'teal', 'plum', 'tan', 'slate', 'rust'],
    props: ['radio', 'phone', 'tablet', 'letters', 'photo', 'album', 'medicine', 'calendar', 'newspaper', 'book', 'glasses', 'keys', 'bills', 'box', 'suitcase', 'basket', 'groceries', 'knitting', 'cake', 'bread', 'fruit', 'flowers', 'toolbox', 'watering_can', 'cane', 'laptop', 'clock', 'pot'],
  };
  function cleanLook(raw, cast = []) {
    if (!raw || typeof raw !== 'object') return null;
    const word = (list, v) => { const k = key(v); return list.includes(k) ? k : ''; };
    const out = {};
    for (const f of ['season', 'wall', 'paper', 'floor', 'curtain']) { const v = word(LOOK[f], raw[f]); if (v) out[f] = v; }
    const outfits = {};
    for (const [id, c] of Object.entries(raw.outfits && typeof raw.outfits === 'object' ? raw.outfits : {})) { const v = word(LOOK.outfit, c); if (v && (!cast.length || cast.includes(slug(id)))) outfits[slug(id)] = v; }
    if (Object.keys(outfits).length) out.outfits = outfits;
    return Object.keys(out).length ? out : null;
  }
  const cleanProps = list => [...new Set((Array.isArray(list) ? list : []).map(key).filter(x => LOOK.props.includes(x)))].slice(0, 3);
  const lookText = l => l ? [l.season, l.wall && 'tường ' + l.wall, l.curtain && 'rèm ' + l.curtain, l.floor && 'sàn ' + l.floor, l.outfits && 'áo ' + Object.values(l.outfits).join('/')].filter(Boolean).join(', ') : '';
  const sceneCount = minutes => clamp(Math.round(clamp(num(minutes, DEFAULT_MINUTES), MIN_MINUTES, MAX_MINUTES) * 60 / SCENE_SECONDS), 8, 70);

  const FILM_SHOTS = ['wide', 'medium', 'close', 'two', 'insert'];
  const FILM_SOUNDS = ['steps', 'knock', 'notify', 'cup', 'setdown'];
  const filmMinutes = v => Number(v) === 20 ? 20 : 15;
  const filmCount = v => filmMinutes(v) === 20 ? 55 : 41;
  const isFilm = x => x?.mode === 'film2d';
  const filmPct = v => clamp(num(v, 0), 0, 100);
  const paceOf = v => ['quick','normal','linger'].includes(v) ? v : 'normal';

  function options(input = {}) {
    const film = isFilm(input) && input.category !== 'war';   // nhóm «Chiến tranh» chỉ có chế độ truyện
    return {
      topic: flat(input.topic).slice(0, !film && input.nativeStage === true ? 2400 : 300),               // để trống = Muse tự chọn đề tài
      category: categoryOf(input.category) ? String(input.category) : '',
      storyRecipe: !flat(input.topic) ? recipeOf(input.storyRecipe)?.id || '' : '',
      history: storyHistory(input.history),
      mode: film ? 'film2d' : 'story',
      nativeStage: !film && input.nativeStage === true,
      cinematic: !film && input.nativeStage === true && input.cinematic === true,
      minutes: film ? filmMinutes(input.minutes) : clamp(Math.round(num(input.minutes, DEFAULT_MINUTES)), MIN_MINUTES, MAX_MINUTES),
      narrator: ['man', 'woman'].includes(String(input.narrator || '')) ? String(input.narrator) : '',   // giới tính người kể; để trống = Muse chọn
      avoid: (Array.isArray(input.avoid) ? input.avoid : []).map(x => flat(x).slice(0, 120)).filter(Boolean).slice(0, 30),
      titles: (Array.isArray(input.titles) ? input.titles : []).map(x => flat(x).slice(0, 120)).filter(Boolean).slice(-12),
      voice: flat(input.voice).slice(0, 80),
      tempo: clamp(num(input.tempo, 1), .7, 1.3),
      voiceVolume: clamp(num(input.voiceVolume, 1), .3, 2),   // âm lượng giọng đọc (1 = 100%)
      music: String(input.music || '').slice(0, 600),
      musicVolume: clamp(num(input.musicVolume, .18), 0, 1),
      workers: clamp(Math.round(num(input.workers, 0)), 0, 16),
      quality: ['fast', 'balanced', 'best', 'photo', 'photo720', 'live1080', 'unreal', 'toon1080'].includes(String(input.quality || '')) ? String(input.quality) : 'balanced',
      subtitle: Subtitle.normalize(input.subtitle),
      style: STYLE_IDS.includes(String(input.style || '')) ? String(input.style) : 'flat',
      era: WAR_ERAS[String(input.era || '')] ? String(input.era) : '',
      warKind: WAR_KINDS.includes(String(input.warKind || '')) ? String(input.warKind) : '',
      warSetup: input.category === 'war' ? warSetupOf(input.warSetup) : null,
      look: input.look === 'toon' ? 'toon' : '',   // tab «Hoạt hình»: kể kiểu phim giải thích, vẽ bằng toon3d
      toonKind: input.look === 'toon' && TOON_KINDS[String(input.toonKind || '')] ? String(input.toonKind) : '',   // tab «Hoạt hình»: kiểu tập (đời sống bên trong / trận đánh từng bước / một người có thật)
      language: 'en'
    };
  }
  function problems(config) {
    const out = [];
    if (config.topic && config.topic.length < 5) out.push('Đề tài quá ngắn. Gõ rõ hơn (ví dụ: The first time someone offered me their seat) hoặc để trống cho Muse tự chọn.');
    return out;
  }

  // ---------------------------------------------------------------- chuẩn hóa tên theo từ vựng
  const placeKnown = (name, war = false) => Boolean(PLACES[key(name)] || PLACE_ALIAS[key(name)] || (war && WAR_PLACE_ALIAS[key(name)]));
  function placeOf(name, war = false) {
    const k = key(name);
    if (PLACES[k]) return k;
    if (war) {
      if (WAR_PLACE_ALIAS[k]) return WAR_PLACE_ALIAS[k];
      for (const [alias, to] of Object.entries(WAR_PLACE_ALIAS)) if (alias.length > 4 && k.includes(alias)) return to;
    }
    if (PLACE_ALIAS[k]) return PLACE_ALIAS[k];
    for (const [alias, to] of Object.entries(PLACE_ALIAS)) if (k.includes(alias)) return to;
    for (const p of Object.keys(PLACES)) if (!PLACES[p].war && k.includes(p)) return p;
    for (const p of Object.keys(PLACES)) if (PLACES[p].war && p.length > 4 && k.includes(p)) return p;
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
  function precisePlace(raw, war = false) {
    const place = placeOf(raw && raw.place, war);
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
  // Máy bay và sân bay chỉ có từ thế kỷ 20: truyện cổ đại / hư cấu được đổi sang nơi tương đương.
  const eraPlace = (place, era) => (era === 'ancient' || era === 'fiction') ? ({ sky: 'fortress', airfield: 'warcamp' }[place] || place) : place;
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
  const WAR_FX = ['gunfire', 'shelling', 'smoke'];
  const WAR_SKINS = ['pale', 'fair', 'olive', 'tan', 'brown', 'deep'], WAR_FACIAL = ['stubble', 'mustache', 'beard'];
  const skinOf = x => (WAR_SKINS.includes(key(x)) ? key(x) : ''), facialOf = x => (WAR_FACIAL.includes(key(x)) ? key(x) : '');
  const sceneFxOf = name => (WAR_FX.includes(key(name)) ? key(name) : '');
  // Bản mô tả trận địa của từng cảnh chiến tranh: Blender dựng cảnh theo các trường này (không bốc bối cảnh dựng sẵn).
  const WAR_SPEC = {
    battle: ['infantry', 'armor', 'shelling', 'air', 'naval', 'march', 'siege', 'quiet'],
    troops: ['none', 'few', 'many'],
    terrain: ['flat', 'rolling', 'hills', 'craters', 'riverbank'],
    cover: ['trench', 'bunker', 'pillbox', 'sandbags', 'wire', 'ruins', 'houses', 'forest', 'hedgehogs'],
    weather: ['clear', 'overcast', 'rain', 'fog', 'snow', 'dust', 'storm'],
    vehicles: ['tank', 'truck', 'jeep', 'plane', 'helicopter', 'ship', 'boat'],
    demolish: ['bridge', 'road', 'bunker'],
    action: ['attack', 'defend', 'firefight', 'cross', 'march', 'wait', 'retreat'],   // phe mình làm gì trong cảnh
    tactic: ['assault', 'defense', 'barrage', 'counter', 'relief', 'meeting', 'ambush', 'flank', 'delay', 'recon'],   // cách đánh của cảnh (phần dựng Live3D dàn từng giai đoạn theo đây)
    result: ['breach', 'repulse', 'stall'],   // kết cục cuối cảnh: bên tiến đánh chọc thủng / bị đẩy lui / hai bên cầm cự
    enemy: ['none', 'distant', 'close'],   // địch có mặt và nổ súng không
    cross: ['boat', 'wade', 'bridge'],   // qua sông bằng gì: cả đơn vị một cách
    bridge: ['steel', 'stone', 'wood', 'pontoon', 'none']   // cầu trong cảnh sông: Live3D tự dựng đúng loại này, bắc ngang con sông
  };
  const WAR_SPEC_ALIAS = { iron: 'steel', railway: 'steel', rail: 'steel', truss: 'steel', girder: 'steel', arch: 'stone', masonry: 'stone', brick: 'stone', wooden: 'wood', timber: 'wood', bamboo: 'wood', floating: 'pontoon', pontoons: 'pontoon', no_bridge: 'none', tanks: 'tank', armour: 'armor', artillery: 'shelling', air_raid: 'air', airstrike: 'air', sea: 'naval', calm: 'quiet', none: 'none', lots: 'many', some: 'few',
    hilly: 'hills', crater: 'craters', river: 'riverbank', trenches: 'trench', bunkers: 'bunker', sandbag: 'sandbags', barbed_wire: 'wire', ruin: 'ruins', woods: 'forest',
    sunny: 'clear', cloudy: 'overcast', mist: 'fog', misty: 'fog', foggy: 'fog', rainy: 'rain', snowy: 'snow', dusty: 'dust', stormy: 'storm', trucks: 'truck', jeeps: 'jeep',
    planes: 'plane', aircraft: 'plane', helicopters: 'helicopter', ships: 'ship', warship: 'ship', warships: 'ship', boats: 'boat',
    bridges: 'bridge', blow_bridge: 'bridge', bridge_demolition: 'bridge', roads: 'road', highway: 'road', blow_road: 'road',
    pillboxes: 'pillbox', blockhouse: 'pillbox', blockhouses: 'pillbox', concrete_bunker: 'pillbox', house: 'houses', village: 'houses', buildings: 'houses', building: 'houses', town: 'houses', homes: 'houses',
    satchel: 'bunker', satchel_charge: 'bunker', demolition_charge: 'bunker', blow_bunker: 'bunker', blow_pillbox: 'bunker', pillbox_demolition: 'bunker',
    assault: 'attack', advance: 'attack', charge: 'attack', offensive: 'attack', defence: 'defend', defense: 'defend', hold_line: 'defend', exchange_fire: 'firefight', skirmish: 'firefight', crossing: 'cross', river_crossing: 'cross', waiting: 'wait', watch: 'wait', rest: 'wait', withdraw: 'retreat', withdrawal: 'retreat',
    ambushed: 'ambush', ambuscade: 'ambush', trap: 'ambush', flanking: 'flank', envelop: 'flank', outflank: 'flank', encircle: 'flank', encirclement: 'flank', surround: 'flank', pincer: 'flank', encounter: 'meeting', clash: 'meeting', meeting_engagement: 'meeting', bombardment: 'barrage', preparation: 'barrage', artillery_preparation: 'barrage', counterattack: 'counter', counter_attack: 'counter', reinforce: 'relief', reinforcements: 'relief', reinforced: 'relief', relieve: 'relief', rescue: 'relief', fighting_withdrawal: 'delay', delaying: 'delay', rearguard: 'delay', retire: 'delay', scout: 'recon', scouting: 'recon', reconnaissance: 'recon', patrol: 'recon', probe: 'recon', hold: 'defense', holding: 'defense', stand: 'defense', attack_in_bounds: 'assault', storm: 'assault', breakthrough: 'breach', broke_through: 'breach', fell: 'breach', overrun: 'breach', repulsed: 'repulse', repelled: 'repulse', driven_back: 'repulse', held: 'repulse', stalemate: 'stall', deadlock: 'stall', standoff: 'stall',
    absent: 'none', no: 'none', far: 'distant', near: 'close', engaged: 'close', contact: 'close', ford: 'wade', wading: 'wade', rowing: 'boat', raft: 'boat', rafts: 'boat', ferry: 'boat' };
  const specOne = (field, v) => { const k = key(v); const x = WAR_SPEC_ALIAS[k] || k; return WAR_SPEC[field].includes(x) ? x : ''; };
  const specList = (field, v, max) => [...new Set((Array.isArray(v) ? v : String(v || '').split(/[,;/]/)).map(x => specOne(field, x)).filter(Boolean))].slice(0, max);
  function warSpecOf(w) {
    if (!w || typeof w !== 'object') return null;
    const out = {};
    for (const f of ['battle', 'troops', 'terrain', 'weather', 'demolish', 'action', 'enemy', 'cross', 'bridge', 'tactic', 'result']) { const x = specOne(f, w[f]); if (x) out[f] = x; }
    const cover = specList('cover', w.cover, 3), veh = specList('vehicles', w.vehicles, 3);
    if (cover.length) out.cover = cover;
    if (veh.length) out.vehicles = veh;
    return Object.keys(out).length ? out : null;
  }
  // Cảnh chiến tranh: AI quên ghi thời tiết / xe cộ trong «war» thì đọc từ chính lời kể của cảnh đó (mỗi cảnh một thời tiết, không dùng một kiểu cho cả tập)
  function warSpecFrom(w, narration) {
    const out = warSpecOf(w) || {}, t = String(narration || '').toLowerCase().replace(/rain(?:s|ed|ing)? (of|down)|(shell|bomb|bullet|fire|arrow)s? rain\w*/g, ' ');
    if (!out.weather) { const wx = /thunder|lightning|\bstorm/.test(t) ? 'storm' : /\brain(?:s|ed|ing|y)?\b|drizzl|downpour|pouring/.test(t) ? 'rain' : /\bfog|\bmist|haze/.test(t) ? 'fog' : /\bsnow|blizzard|sleet/.test(t) ? 'snow' : ''; if (wx) out.weather = wx; }
    const live = t.split(/(?<=[.!?;])\s+/).filter(x => !/\b(nobody|no one|never|not|without|didn't|did not)\b|\b(spoke|talked|thought|dreamed|remembered|heard stories) (of|about)\b|\bmemor(y|ies)\b/.test(x)).join(' ');   /* «không ai nhắc tới xe tăng» không phải là có xe tăng trong cảnh */
    const veh = new Set(out.vehicles || []), add = (k, rx) => { if (veh.size < 3 && rx.test(live)) veh.add(k); };
    add('tank', /\btanks?\b|panzer|armou?red/); add('plane', /\bplanes?\b|aircraft|bombers?\b|fighters? (?:planes?|jets?)|airplane/); add('helicopter', /helicopter|chopper/); add('ship', /\bships?\b|destroyer|warship|battleship|cruiser/); add('boat', /\bboats?\b|landing craft/); add('truck', /\btrucks?\b|lorr(?:y|ies)/);
    if (veh.size) out.vehicles = [...veh];
    if (!Object.keys(out).length) return null;
    /* hành động của cảnh: AI không ghi thì đọc từ lời kể, để phần dựng làm đúng điều lời kể nói (không tự bịa một trận đánh) */
    const crossing = /\bcross\w* (the |a )?(river|stream|water|ford)|\bacross the (river|stream|water)|\bwad(e|ed|ing)\b|\bford\w*|\brow(ed|ing)\b|\browboats?\b|\bferr(y|ied)/.test(live);
    if (!out.cross && crossing) { const c = crossCues(live); out.cross = c.boat ? 'boat' : c.wade ? 'wade' : /\bbridge\b/.test(live) ? 'bridge' : (out.vehicles || []).includes('boat') ? 'boat' : 'wade'; }
    const fight = /\b(open(ed)?|return(ed)?|under|gun|rifle|machine-gun) ?fire\b|\bfir(ed|ing)\b|\bfire[ds]? (at|on|from|into)\b|\bsho(t|ot|oting)\b|machine ?gun|\benemy\b|\bbullets?\b|\bshells?\b|\bgrenades?\b|\bmortars?\b|\bsnipers?\b|\btanks? came\b|\bbombs?\b|\bstrafe|\bbarrage/.test(live);
    if (!out.enemy) out.enemy = fight ? 'close' : out.battle && !/^(quiet|march)$/.test(out.battle) && !crossing ? 'distant' : 'none';
    if (!out.action) out.action = /\bretreat|\bfell back\b|\bwithdr[ae]w|\bpulled back\b/.test(live) ? 'retreat' : out.cross && crossing ? 'cross'
      : /\b(we|our \w+|us) (charged|attacked|stormed|advanced|rushed|climbed out)|\bran toward|\bwhistles? blew|\bcharge[ds]?\b|\bassault/.test(live) ? 'attack'
      : /\bcame (out of|at|toward|over)\b|\b(held|hold) (the|our|on)\b|\bdug in\b|\bdefend|\bfired (back )?from\b/.test(live) ? 'defend'
      : out.battle === 'march' ? 'march' : out.battle === 'quiet' || !out.battle ? 'wait' : fight ? 'firefight' : 'wait';
    /* cách đánh và kết cục: AI không ghi thì đọc từ lời kể (đúng điều lời kể nói; không đoán được thì để phần dựng tự chọn theo hành động) */
    if (!out.tactic) {
      const tc = /\bambush\w*|\blay in wait\b|\bwaiting (in|among|behind)\b|\bsprang (the|a) trap|\bsprung\b/.test(live) ? 'ambush'
        : /\bcounter-?attack\w*|\bhit back\b|\bthrew (them|the enemy) back\b|\bretook\b|\bregained\b/.test(live) ? 'counter'
        : /\breinforcement\w*|\breserves?\b|\brelief column\b|\brelieved\b|\barrived just in time\b|\brushed (to|up)\b/.test(live) ? 'relief'
        : /\bflank\w*|\boutflank\w*|\bsurround\w*|\bencircl\w*|\bpincer|\bcut off\b|\bbehind (them|the line)s?\b/.test(live) ? 'flank'
        : /\bbarrage\b|\bbombard\w*|\bartillery (opened|preparation|fire)|\bpreparatory fire\b|\bsoftened\b/.test(live) ? 'barrage'
        : /\bfought (a )?(rear-?guard|delaying|withdrawal)|\bfell back (slowly|step by step|in (stages|turns))|\bpulled back (while|under)|\bcovering fire as\b|\brear-?guard\b/.test(live) ? 'delay'
        : /\bscout\w*|\breconnaissance\b|\brecon\b|\bcrept (forward|up|toward)\b|\bcrawled (forward|up|toward)\b|\bpatrol\w*|\bprobing\b/.test(live) ? 'recon'
        : /\b(met|collided|clashed) (in|at|with|head-?on)\b|\bmeeting engagement\b|\bboth sides (advanced|charged|rushed)\b|\bcame together\b/.test(live) ? 'meeting' : '';
      if (tc) out.tactic = tc;
    }
    if (!out.result) {
      const rs = /\b(broke|burst|smashed|forced|punched) (through|into)\b|\bbreach\w*|\boverran\b|\bwas (taken|captured|lost)\b|\bfell to\b|\bcaptured the\b|\bstormed the\b.*\bfell\b/.test(live) ? 'breach'
        : /\bdriven back\b|\bthrown back\b|\bhurled back\b|\brepulse\w*|\brepelled\b|\bbeat (them|the attack) back\b|\bhad to (fall back|withdraw)\b|\bthe (attack|assault) (failed|stalled|broke down)\b|\bheld (the line|the position|the ground|firm|out|off)\b/.test(live) ? 'repulse'
        : /\bstalemate\b|\bdeadlock\b|\bneither side\b|\bstood (their|its) ground\b/.test(live) ? 'stall' : '';
      if (rs) out.result = rs;
    }
    return Object.keys(out).length ? out : null;
  }
  function crossCues(t) { t = String(t || '').toLowerCase(); return { boat: /\bboats?\b|\brow(ed|ing)\b|\browboats?\b|\bpaddl|\brafts?\b|\bferr(y|ied)|landing craft/.test(t), wade: /\bwad(e|ed|ing)\b|\bfords?\b|waist-deep|knee-deep|through the water/.test(t) }; }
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
    const parts = guard.split(/(?<=[.!?…]["”’')\]]?)\s+(?=["“‘'(\[]?[\p{Lu}0-9])/u).map(s => s.replace(/\u0001/g, '.').trim()).filter(Boolean);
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
  const poseList = (war = false) => Object.entries(POSES).filter(([, v]) => war || !v.war).map(([k, v]) => `${k} (${v.d})`).join('; ');
  const placeNames = (war = false) => Object.keys(PLACES).filter(p => war || !PLACES[p].war);
  const roleNames = (war = false) => Object.keys(ROLES).filter(k => war || !WAR_ROLES.includes(k));
  const faceList = () => Object.entries(FACES).map(([k, v]) => `${k} (${v})`).join('; ');
  const roleList = (war = false) => Object.entries(ROLES).filter(([k]) => war || !WAR_ROLES.includes(k)).map(([k, v]) => `${k} = ${v}`).join('\n   ');

  const STYLE_GUIDE = [
    'PHONG CÁCH KÊNH «The Quiet Years» (khán giả 50–70 tuổi nói tiếng Anh, xem trên TV/điện thoại, thích chuyện đời thường chân thật):',
    '- Người kể xưng «I», tự nhiên như kể cho một người bạn; đổi nhịp theo cảnh: đối thoại nhanh, khoảng lặng đúng chỗ, hài hoặc căng khi hợp chuyện. Câu ngắn, từ dễ, không từ lóng, không chửi thề, không chính trị.',
    '- Mở thẳng bằng câu nói hoặc hành động đang diễn ra và điều có thể mất; không dùng công thức “It was an ordinary Tuesday” hay mở mãi bằng giờ giấc; KHÔNG mở bằng «Hello everyone» hay lời chào.',
    '- Chuyện nhỏ nhưng chạm: một khoảnh khắc ngượng ngùng / xúc động / buồn cười, có chuyển biến trong lòng người kể. Không kịch tính giả, không phản diện, không nhân vật phải chết.',
    '- Mỗi cảnh phải đổi ít nhất một thứ: thông tin, quan hệ hoặc việc nhân vật chọn làm. Dùng chi tiết nhìn thấy được khi có ích; không lặp mùi cà phê, ánh nắng, câu tự sự hoặc suy nghĩ chỉ để kéo dài.',
    '- Kết bằng hình ảnh, hành động, câu đáp hoặc tiếng cười tùy câu chuyện. Không chốt bằng bài học chung hoặc câu hỏi bình luận rập khuôn trong lời kể.'
  ];

  // Truyện đời thường phải hợp lý: dùng cho dàn ý và cho lượt Muse tự soát lại dàn ý.
  const LOGIC_RULES = [
    'TRUYỆN PHẢI HỢP LÝ (người xem lớn tuổi nhận ra ngay chỗ vô lý):',
    '- Nguyên nhân và hệ quả: mỗi cảnh xảy ra VÌ cảnh trước (nên…, nhưng…), không phải «rồi thì». Cảnh nào cắt đi mà truyện không đổi thì thay bằng cảnh có việc thật.',
    '- Người kể muốn MỘT việc cụ thể, có lý do riêng. Nếu có cách dễ hơn (gọi điện, nhờ con, thuê người) thì truyện phải cho thấy vì sao không làm cách đó.',
    '- Người khác cũng có lý do của họ; không ai tốt hay xấu vô cớ, không ai đổi ý chỉ sau một câu nói.',
    '- Tuổi già thật: đầu gối, mắt, tai, tay, sức lực đúng với tuổi đã ghi; không leo trèo, bê vác, chạy như người trẻ; không đột nhiên bệnh nặng, ngã, chết hay trúng lớn để tạo kịch tính.',
    '- Tiền, giờ, quãng đường, việc nhà đúng như ngoài đời: sửa một món đồ, đi một chuyến xe, học một thứ mới đều mất thời gian và có bước ở giữa.',
    '- Liền mạch: tên, tuổi, nghề, quan hệ, ai ở đâu, vật gì ở đâu giữ nguyên; vật quan trọng phải xuất hiện trước khi dùng; giờ trong ngày chỉ đi tới, hồi tưởng phải nói rõ.',
    '- Không gỡ rối bằng trùng hợp (đúng lúc có người tới, tìm thấy thư cũ, gặp lại người xưa). Kết đến từ việc nhân vật tự làm với điều đã có từ đầu, và trả lời đúng điều mở đầu.'
  ];

  // Lượt soát: Muse đọc lại dàn ý như một khán giả khó tính rồi trả bản đã sửa (chỉ truyện đời thường).
  function buildLogicCheckInstruction(config, outline, { marker = '' } = {}) {
    if (isWarConfig(config)) return '';
    const film = isFilm(outline);
    const draft = { title: outline.title, hook: outline.hook, premise: outline.premise, turn: outline.turn, payoff: outline.payoff, ...(outline.look ? { look: outline.look } : {}),
      cast: outline.cast.map(({ id, role, note }) => ({ id, role, note })),
      scenes: outline.scenes.map((s, i) => ({ n: i + 1, place: s.place, tod: s.tod, title: s.title, ...(film ? { silent: s.silent, pace: s.pace } : {}), summary: s.summary, ...(s.props ? { props: s.props } : {}) })) };
    return [
      'Bạn là biên tập viên kênh «The Quiet Years», đọc như một khán giả 70 tuổi hay bắt lỗi. SOÁT LÔ-GÍC dàn ý truyện đời thường ở cuối tin nhắn rồi viết lại bản đã sửa.',
      '',
      ...LOGIC_RULES,
      '',
      'CÁCH SOÁT: đi từng cảnh và tự hỏi «vì sao việc này xảy ra?», «người thật ở tuổi đó có làm vậy không?», «có trái với cảnh trước không?», «cái kết có đến từ việc đã làm không?». Sửa mọi chỗ không qua được; cảnh đã ổn giữ nguyên.',
      `Giữ đúng ${outline.scenes.length} cảnh, giữ id nhân vật và đề tài. Chữ trong JSON viết TIẾNG ANH (trừ «note»). «place» chỉ chọn trong: ${placeNames(false).join(', ')}. «tod» chỉ chọn trong: ${Object.keys(TODS).join(', ')}. «role» chỉ chọn trong: ${roleNames(false).join(', ')}.`,
      'Chỉ trả lời DUY NHẤT một khối JSON cùng khuôn với dàn ý (đủ title, hook, premise, turn, payoff, cast, scenes).',
      ...tail(marker),
      '',
      'DÀN Ý CẦN SOÁT:',
      JSON.stringify(draft),
      marker ? `MSEND${marker}` : ''
    ].filter((line, index, all) => line !== '' || (index > 0 && all[index - 1] !== '' && index < all.length - 1)).join('\n');
  }

  function buildOutlineInstruction(config, { marker = '', fix = '' } = {}) {
    if (isWarConfig(config)) return buildWarOutlineInstruction(config, { marker, fix });
    const film = isFilm(config), n = film ? filmCount(config.minutes) : sceneCount(config.minutes);
    const places = placeNames(false).map(p => `   ${vocabText(p)}`);
    const narrator = config.narrator === 'woman' ? 'Người kể «me» là PHỤ NỮ lớn tuổi (role elder_woman).' : config.narrator === 'man' ? 'Người kể «me» là ĐÀN ÔNG lớn tuổi (role elder_man).' : 'Người kể «me» là một người lớn tuổi: role elder_man hoặc elder_woman, chọn theo câu chuyện.';
    const cat = categoryOf(config.category), recipe = recipeOf(config.storyRecipe);
    const past = (config.history || []).filter(r => r.title || r.premise), history = past.slice(0, 10), older = past.slice(10, 60).map(r => r.title).filter(Boolean);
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
      ...LOGIC_RULES,
      `- Đủ chuyện cho ${n} cảnh: chia 3–4 chặng, mỗi chặng một việc làm có hậu quả đẩy sang chặng sau; không kéo dài bằng cảnh ngồi nghĩ hoặc lặp việc.`,
      `7. LỆNH VẼ (phần mềm vẽ đúng theo đó, chọn hợp truyện và KHÁC các tập đã làm):\n   «look» cho cả tập: season (${LOOK.season.join('|')}); nhà người kể: wall (${LOOK.wall.join('|')}), paper (${LOOK.paper.join('|')}), floor (${LOOK.floor.join('|')}), curtain (${LOOK.curtain.join('|')}); outfits: mỗi id trong cast một màu áo (${LOOK.outfit.join('|')}), hai người không trùng màu.\n   «props» của TỪNG cảnh: 1–3 đồ vật đúng với việc đang xảy ra, chỉ chọn trong: ${LOOK.props.join(', ')}. Đồ vật quan trọng của truyện phải xuất hiện; hai cảnh liền nhau không dùng đúng một bộ đồ vật trừ khi đang làm tiếp việc đó.`,
      '- Cảnh không lặp: không quá 3 cảnh liền nhau ở cùng một nơi; khi quay lại một nơi thì giờ, việc làm hoặc đồ vật phải khác lần trước.',
      '8. Chỉ trả lời DUY NHẤT một khối JSON, không viết thêm câu dẫn hay giải thích, đúng khuôn:',
      '{"title":"<tiêu đề YouTube tiếng Anh, 45–85 ký tự, cụ thể và gợi tò mò, không theo mẫu câu cố định>","hook":"<1 câu mở đầu hút người xem>","premise":"<ai muốn gì, vì sao việc đó quan trọng với họ, vướng gì, vì sao không làm cách dễ hơn>","turn":"<việc hiện tại làm đổi hướng>","payoff":"<hành động cuối và hệ quả>","look":{"season":"autumn","wall":"sage","paper":"stripes","floor":"walnut","curtain":"mustard","outfits":{"me":"blue"}},"cast":[{"id":"me","role":"elder_man","note":"<tên, tuổi, nghề, tính cách — tiếng Việt cũng được>"}],"scenes":[{"n":1,"place":"train","tod":"morning","title":"<tên cảnh, 2–6 từ>"' + (film ? ',"silent":true,"pace":"quick"' : '') + ',"summary":"<chuyện gì xảy ra, ai làm gì, 1–2 câu>","props":["letters"]}]}',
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
        ...history.map(h => `TẬP ĐÃ CÓ (chỉ để tránh lặp): ${h.title} | mở: ${h.opening || 'không rõ'} | ${h.premise || h.hook} | chuyển: ${h.turn}${lookText(h.look) ? ' | đã vẽ: ' + lookText(h.look) : ''}`)
      ] : []),
      // đề tài người dùng tự gõ hoặc không có «hướng tập»: vẫn phải khác các tập đã làm
      ...(!recipe && history.length ? history.map(h => `TẬP ĐÃ CÓ (bài mới phải khác tình huống, diễn biến và cái kết): ${h.title}${h.premise ? ' | ' + h.premise : ''}${lookText(h.look) ? ' | đã vẽ: ' + lookText(h.look) : ''}`) : []),
      ...(config.titles.length ? [`TIÊU ĐỀ CÁC VIDEO TRƯỚC (tiêu đề mới phải KHÁC hẳn khung câu): ${config.titles.join(' | ')}.`] : []),
      ...(older.length ? [`CÁC TẬP CŨ HƠN (cũng không làm lại đề tài này): ${older.join(' | ')}.`] : []),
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

  function buildScenesInstruction(config, outline, { marker = '', range, previous = null, earlier = [], fix = '' } = {}) {
    if (isFilm(outline)) return filmSceneInstruction(config, outline, { marker, range, previous, fix });
    const [a, b] = range, war = Boolean(outline.era);
    const cast = outline.cast.map(c => `${c.id} = ${c.role}${c.side ? ` [side ${c.side}]` : ''}${c.note ? ` (${c.note})` : ''}`);
    const H = war && outline.history && outline.history.sequence ? outline.history : null, step = p => H && p ? H.sequence[p - 1] : null;
    const rows = outline.scenes.map((s, i) => `${i + 1} | ${s.place} | ${s.tod} | ${s.title} | ${s.summary}${step(s.phase) ? ` | DIỄN BIẾN THẬT mốc ${s.phase}: ${[step(s.phase).when, step(s.phase).what].filter(Boolean).join(' — ')}` : ''}`);
    const used = [...new Set(outline.scenes.slice(a - 1, b).map(s => s.place))];
    const prev = previous ? `Cảnh ${a - 1} (liền trước) kết thúc bằng lời đọc: «${previous.narration.split(/\s+/).slice(-40).join(' ')}». Cảnh ${a} phải nối tiếp tự nhiên, không lặp lại.` : '';
    return [
      `Bạn là biên kịch kênh «The Quiet Years» (truyện đời thường bằng tranh minh họa động, lời đọc TIẾNG ANH). Hãy viết CHI TIẾT các cảnh ${a}–${b} (đúng ${b - a + 1} cảnh) của truyện «${outline.title}» dựa trên dàn ý ở dưới.`,
      '',
      ...STYLE_GUIDE,
      '',
      'QUY TẮC',
      `1. «narration»: lời người kể bằng TIẾNG ANH, ${NARRATION_MIN + 7}–${NARRATION_MAX - 20} từ (3–6 câu; lời đọc sẽ dài khoảng ${SCENE_SECONDS} giây). Có thể có lời thoại trong ngoặc kép. Viết số và ký hiệu thành chữ (twenty minutes, not 20 min). MỖI CẢNH LÀ MỘT KHOẢNH KHẮC NHÌN THẤY ĐƯỢC: ai làm gì, ở đâu, bằng vật gì, nghe tiếng gì, thấy gì (một bó lựu đạn, cái thang cháy dở, tiếng đạn gõ vào vách), không tóm tắt chiến lược hay nhận định chung. Câu đầu đặt người xem vào đúng chỗ và đúng lúc; đổi cách mở giữa các cảnh (lời thoại, âm thanh, con số, hành động). KHÔNG chốt mọi cảnh bằng một câu châm ngôn, bài học hay ẩn dụ; tối đa 1 trong 6 cảnh có câu chốt, các cảnh còn lại dừng ở hành động hoặc chi tiết đang diễn ra. Người lính, y tá, người khiêng cáng hay dân thường đại diện quay lại ít nhất 5 lần trong tập để người xem có người để theo (không đặt lời nói cho người thật nếu nguồn không ghi).`,
      '2. Phần mềm vẽ cảnh theo «actors»: mỗi người có mặt trong cảnh (id trong danh sách nhân vật) kèm «at» (chỗ đứng/ngồi) và «beats» — danh sách các lần đổi dáng. «s» = SỐ THỨ TỰ CÂU của lời đọc (bắt đầu từ 0) mà từ câu đó nhân vật đổi sang dáng này. Dáng phải khớp với câu đang đọc (ví dụ câu «a young man stood up» → người trẻ đổi từ sit_phone sang offer).',
      '3. Mỗi người ít nhất 1 beat (s=0) và nhiều nhất 6 beat; thường 2–4 beat là đủ. Người kể «me» nên đổi nét mặt theo cảm xúc.',
      `4. «pose» CHỌN TRONG: ${poseList(war)}.`,
      `5. «face» CHỌN TRONG: ${faceList()}.`,
      '6. «look» (tùy chọn): id người mà nhân vật đang nhìn, hoặc left / right. «fx» (tùy chọn, dùng ít): question, exclaim, idea, sweat, heart, sparkle (hiện trên đầu một lúc). «hp»:"on" (tùy chọn, chỉ young_man) = đeo tai nghe.',
      `7. Đừng lặp pose «stand» ở mọi câu: dùng 2–4 nhịp hành động khác nhau bám lời kể, ví dụ đi rồi dừng lại, quay sang người bên cạnh, đưa tay mời hoặc nhấp một ngụm. Chỉ thêm đạo cụ thực sự có trong lời. «at» CHỌN ĐÚNG TÊN chỗ của bối cảnh cảnh đó (người ngồi dùng chỗ ngồi, người đứng dùng chỗ đứng; hai người không dùng chung một chỗ). Muốn người đi chỗ khác trong cảnh thì beat sau có «at» mới (kèm pose walk).\n   ${used.map(vocabText).join('\n   ')}`,
      `8. «cam»: một trong ${Object.keys(CAMS).join(', ')} (${Object.entries(CAMS).map(([k, v]) => `${k} = ${v}`).join('; ')}). Xen kẽ cho đỡ đơn điệu; «close» chỉ dùng cho khoảnh khắc xúc động nhất. «mood» (tùy chọn): warm, cool, sad. «extras» (chỉ cảnh train): số hành khách phụ 0–6.`,
      '9. Giữ đúng bối cảnh, giờ trong ngày và diễn biến của dàn ý; chỉ viết các cảnh được yêu cầu.',
      ...(war || config.look === 'toon' ? [] : ['9b. DIỄN XUẤT (phần mềm cho nhân vật cử động, mấp máy môi và đổi nét mặt đúng theo bạn ghi): mỗi cảnh có 1–3 câu thoại ngắn trong ngoặc kép và ghi rõ ai nói ("Sit down," Ruth said. / I said, "Not today."); lời đọc mỗi cảnh 55–70 từ. Mỗi người 3–5 beat, mỗi beat đổi «pose» và «face» theo đúng cảm xúc lúc đó (không để cả cảnh neutral). Ít nhất một nửa số cảnh có người đi lại thật: beat mới có «at» khác kèm pose walk (đứng dậy đi lấy đồ, ra cửa, tới ngồi cạnh).']),
      ...(war ? [] : ['9a. HỢP LÝ VÀ LIỀN MẠCH: lời kể làm rõ việc trong dàn ý và cho thấy vì sao nó xảy ra. Không tự thêm biến cố, người, tiền, bệnh hay đồ vật mới. Giữ đúng tên, tuổi, quan hệ, giờ, chỗ và đồ vật như các cảnh trước; người già cử động đúng sức người già.']),
      ...(war ? WAR_SCENE_RULES : []),
      ...(H ? WAR_TRUE_SCENE_RULES : []),
      ...(config.look === 'toon' ? [...TOON_STORY_GUIDE, ...toonKindText(config), ...TOON_SCENE_RULES] : []),
      ...(config.nativeStage ? [
        'DỰNG 3D MỚI TRONG LIVE3D: mỗi cảnh bắt buộc có thêm nativeStage, không đưa tên cảnh mẫu thay cho hình. Dùng mét. Trục y thẳng đứng. Tọa độ x,z nằm trong nền đã khai báo. Giữ nhân vật nhất quán giữa các cảnh.',
        'nativeStage có version:1, seed:số nguyên, terrain:{size:[rộng,sâu],height:0,relief:0,mat:"ground"}, materials:{ground:{finish:"ground",color:"#615747"}}, objects:[...], light:{sky:"#a9bbc6",key:"#ffdec0",fill:"#b6c8d9",sun:[-15,22,12],strength:2.1,fog:72}, cameras:[{p:0,eye:[5,2.8,8],target:[0,1,0],fov:42}], blocking:{me:[{p:0,at:[0,0,0],pose:"stand",yaw:0}]}. Mọi id thực tế trong actors đều cần blocking, không dùng id chưa có trong actors.',
        'BỐ CỤC THEO KỊCH BẢN (ưu tiên khi cảnh có kiến trúc mới): có thể thêm nativeStage.layout:{nodes:[...],shots:[...],cast:{...},required:[id chi tiết then chốt]} thay cho cameras và blocking. Giữ terrain/materials/light như trên. Trong layout mỗi node có id, kind và hoặc at:[x,y,z] hoặc near:{on:"id node khác",socket:"origin/front/top/opening_tên_cửa/landing",offset:[x,y,z]}; yaw tùy chọn. Không được trỏ vòng. Node là thành phần, KHÔNG chọn mẫu cả cảnh.',
        'Các bộ tạo hình theo mô tả: wall có size:[rộng,cao,dày],mat,openings:[{id,kind:"arch" hoặc "rect",x:vị trí ngang tính từ giữa,bottom,width,height}], tùy chọn trim và trimWidth; để openings:[] nếu tường kín. stairs có size:[rộng,độ leo,chiều chạy],treads,mat và trim tuỳ chọn; mọc về trục +z cục bộ, có socket base/landing. roof có size:[bề rộng,độ vồng,chiều dài],skin,mat,trim,ribs,endMat (tùy chọn vật liệu bít đầu hồi); nối bằng socket ridge. row có to:[dx,dy,dz],count,part:{kind:"box"|"sphere"|"cylinder"|"planter"|"seedling",size,mat}. grid có count:[số ô trục u,số ô trục v], u và v là bước xyz giữa hai ô (không song song), skip:[[i,j],...] bỏ hẳn ô có chỉ số từ 0; tối đa 32 ô. Có socket cell_i_j chỉ ở các ô tồn tại. Dùng grid cho chân sàn, ô vườn hoặc dãy chậu có hai chiều. part chứa part theo dạng vật thể ở mục dưới, nhưng vị trí ghi ngoài tại node.',
        'ĐÈO NÚI, HẺM NÚI (vd. Cổng Ba Tư, Thermopylae): terrain.features hai dãy {kind:"ridge",center:[±18,0],radius:[14,70],height:25–35} kẹp khe hẹp chạy theo trục z, terrain.rock:0.7–1 cho sườn dốc lộ vách đá, terrain.boulders:0.4–0.8 cho đá tảng, terrain.rockMat là vật liệu stone màu đá vùng đó (vd. đá vôi Zagros #8d8679); quân đứng trong lòng khe. NÚI TUYẾT, MÙA ĐÔNG (vd. Cổng Ba Tư tháng 1 năm -330, đường lên Persepolis): thêm terrain.snow 0.5–1 (phần mềm phủ tuyết dày trên đỉnh và chỗ bằng, loang lổ dưới thấp, không bám vách dốc, đá tảng phủ trắng); dãy núi xa, đỉnh núi, sườn cao cũng là terrain.features {kind:"ridge"|"hill",center,radius,height} đặt quanh rìa bản đồ, KHÔNG làm thành nút layout hay hình con (không có hình con tên mountain, snow, heights). Tường đá chặn đèo: object {kind:"beam",style:"stones",mat:<stone>,from:[-10,0.9,z],to:[10,0.9,z],width: cao 1.5–3,thick: dày 0.8–1.5}, hai đầu cắm vào sườn núi; bao cát thì style:"sandbags". TƯỜNG THÀNH, CỔNG THÀNH, cung điện, đền đài xây đá đẽo: nút layout kind:"wall" vật liệu stone (có cổng vòm thì openings kind:"arch"); Live3D tự xây bằng đá khối đẽo xếp hàng và răng cưa bậc trên đỉnh; tường lẻ thì object {kind:"beam",style:"ashlar",from,to,width: cao,thick: dày}. KHO BÁU, SẢNH CUNG ĐIỆN: bày đủ đồ của nơi đó (hàng cột đá, rương, chum, đống vàng bạc), không để sàn trống vài món.',
        'Chi tiết bờ và mái khi kịch bản cần: terrain.shoreline:{water:"id ribbon có finish water",slope:1.3,rise:0.8,variation:0.24}, tạo bờ thấp sát mặt nước và cao thêm về phía đất; chỉ dùng khi dải nước là bờ thật, không dùng cho nước ngập trong phòng. Thêm terrain.texture cho chất liệu nền: forest_ground_04, leafy_grass, brown_mud_02, coast_sand_01 hoặc dry_ground_01. Trụ đỡ dùng part.kind:"cylinder" và groundSupport:true khi chân trụ phải chạm đáy hoặc mặt đất thấp cao khác nhau. Live3D giữ đỉnh trụ ở at.y cộng nửa chiều cao kích thước đã khai báo; nối đỉnh với sàn bằng điểm gắn tương ứng. Không dùng cho trụ treo hay nghiêng. Độ rộng dốc .65–5 m, độ cao .15–2.8 m, độ lượn 0–.48 m. Roof node có thể thêm surface:"tile" (ngói) hoặc "thatch" (tranh), sinh lớp gờ 3D theo từng mái.',
        'THÀNH PHỐ VEN BIỂN, HẢI CHIẾN CỔ (Syracuse, Tyre, Salamis, Actium): KHÔNG phủ cát coast_sand_01 lên cả nền (trông như sa mạc). Nền thành phố dùng dry_ground_01 hoặc leafy_grass; biển là một dải nước finish water có terrain.shoreline, bãi cát chỉ là dải hẹp sát nước. Tàu chỉ đặt trong dải nước, lính đi bộ chỉ đặt trên đất khô cách mép nước ít nhất 3 m, không đặt người giữa biển.',
        'Mặt tiền có ván ghép thật: wall.siding:{direction:"vertical" hoặc "horizontal",pitch:0.24,mat:"tên vật liệu ván",face:"front" hoặc "back" hoặc "both"}; chỉ phủ các phần tường thẳng, giữ nguyên lỗ mở và không thay cả mô hình. Cửa chữ nhật có thể thêm openings[].frame:{mat:"gỗ khung",width:0.08,bars:2,sill:true}. Chỉ thêm bars cho cửa sổ, để lối cửa đi trống. Không dùng frame chữ nhật cho vòm.',
        'Tủ hoặc bàn thao tác dùng cabinet:{id,kind:"cabinet",at hoặc near,size:[rộng,cao,sâu],thickness,mat,topMat,frontMat,pullMat,bays:[[{kind:"open"},{kind:"drawer",extend:0.28}],[{kind:"door"}]]}. Có thể thêm edgeProfile:"eased" cho mặt bàn, cánh và tay nắm có mép bo nhẹ, không đổi ổ gắn hoặc kích thước. Các mảng trong bays chạy từ trái sang phải; mỗi mảng liệt kê tầng từ dưới lên. Mặt trước hướng +z địa phương. Gắn đồ vào worktop, shelf_c_j, hoặc tray_c_j với khay kéo đã mở (c và j đếm từ 0). Chừa lối đứng và chỗ cho camera. Đồ dùng có thể dùng part:{kind:"vessel",style:"bowl" hoặc "kettle",size:[rộng,cao,sâu],mat,trimMat} cho bát rỗng hoặc ấm có vòi, nắp và quai. Các kích thước là mét.',
        'VẼ VẬT MỚI TỪ MÔ TẢ: trước khi xuất JSON, phân tích hình tổng, tỉ lệ, từng bộ phận và chỗ nối có thật. Không dùng tên vật làm tên mẫu, không thay bằng khối đại diện. Dùng part:{kind:"sweep",path:[[x,y,z],...],radius,closed?,mat} để vẽ ống/thanh/sợi uốn đi qua 2–20 điểm. Điểm là tọa độ mét so với node, y hướng lên; nếu closed:true, dùng ít nhất 4 điểm và không lặp điểm đầu. Các ổ start, end, top, bottom, left, right, front, back có thể gắn bộ phận khác. Dùng part:{kind:"loft",sections:[{y,rim:[[x,z],...]}...],wall?,mat} để nối 2–9 tiết diện khác kích thước thành thân hữu cơ. Các rim lồi, thứ tự ngược kim đồng hồ trên trục x/z, cùng 3–18 đỉnh và cùng đỉnh bắt đầu; y tăng. Thêm wall (mét, 0.005–0.10, phải nhỏ hơn lòng vật) để có thành và đáy nhưng miệng rỗng thay vì khối đặc. Có thể phối với profile cho tấm phẳng, hoặc nhiều sweep nhỏ cho thanh, mép và sợi. Giữ khe rỗng nếu lời yêu cầu, cho chân chạm sàn và nối đúng vào mặt ngồi. Đặt shot tập trung vào hình mới, không chọn cảnh có sẵn thay thế.',
        'CHI TIẾT NHÌN GẦN: đặt rounded:true cho loft nếu vật thật có thân cong tròn, không bo cạnh của vật vốn có cạnh sắc. Vật liệu gốm đất nung dùng craft:"terracotta", gốm tráng men dùng craft:"glazed_clay" (finish matte hoặc stone), đồng cũ dùng craft:"aged_brass" (finish metal). Dùng đúng màu nền riêng cho vật, bề mặt có độ nhám và vân nhỏ. Không dùng craft cùng surface; chọn tối đa 8 vật liệu craft mỗi cảnh. Vật liệu này không thay cho hình học, chỗ nối hoặc lỗ thật.',
        'NỀN CẢNH THỜI CHIẾN: chọn địa điểm, niên đại, mùa, vật liệu và mức hao mòn theo kịch bản; đừng để đất trống hoặc dùng sân gạch bóng/cỏ cắt kiểu hiện đại theo mặc định. Sân có lát dùng part:{kind:"paving",size:[rộng,dày,sâu],tile:[rộng_viên,dài_viên],joint:độ_rộng_ron,jointMat:id_vữa,mat:id_gạch,pattern:"grid"|"staggered",wear:0–0.85}; at.y là cao độ mặt sân. Cảnh làng quê ngày xưa ưu tiên lối mòn đất hẹp, rộng hẹp không đều, cỏ dại mọc lấn vai đường; không tự lát sân hoặc đường nếu lời kể không có. Lối đất dùng ribbon edge:"dirt" để mép hòa dần vào địa hình; groundcover growth:"wild" cho cỏ lẫn lá rộng, có ngọn khô lẫn ngọn xanh, chừa dải giữa đủ nhìn thấy lối đi. Mép lối, bãi cỏ, cỏ chân tường dùng groundcover có patches:[{center:[x,z],radius:[x,z],density:0.12–1}], center theo tọa độ tương đối của cụm. Dùng avoid để không mọc xuyên sân, đường đi hoặc đạo cụ; chừa khoảng đất hở và đổi màu cỏ theo mùa. Giữ trọng tâm vào con người và bối cảnh, không thêm chi tiết tác chiến ngoài yêu cầu.',
        'GÓC RỘNG PHẢI THẤY CỎ TỚI XA: với cảnh đồng/làng cần thấy cỏ tới hậu cảnh, khai báo các groundcover có patches riêng cho gần, giữa và xa. Gán các ID vào terrain.grassMosaic:{covers:[ID_cỏ_gần,ID_cỏ_giữa,ID_cỏ_xa],strength:0.15–1}. Trải theo triền đất và góc nhìn thật, xen mảng khô, đất hở và bụi thấp; dùng avoid cho đường đi, sân hoặc dòng nước. Đừng chỉ dựng lá to sát máy hoặc đổi toàn nền sang xanh đều. Thử góc rộng đủ thấy các mảng xa trước khi chốt.',
        'RỪNG ĐỒI VIỆT NAM, KHI KỊCH BẢN CÓ TRE NỨA: không thay bằng cây tán tròn hoặc rừng ôn đới. Bóc riêng địa hình đồi/dốc, tán cây gỗ tầng cao (grove growth:"broadleaf"), cụm tre đốt to ("bamboo"), cụm nứa thon/rủ ("nua"), tầng bụi thấp ("shrub"), dây leo rủ từ tán (vines:số_sợi trên grove broadleaf/palm cao từ 4 m) và cỏ/lá dưới đất. Mỗi cụm chọn diện tích, độ cao, số bụi, vị trí gần/giữa/xa và vật liệu hữu hình. Tùy nơi/mùa, không mặc định mọi rừng Việt Nam đều giống nhau; nếu thiếu địa điểm cụ thể, dùng bối cảnh hư cấu có ghi rõ. Nhà dân dưới tán: mô tả dáng mái, hiên và phần thoáng thấy qua lá trong khung điện ảnh, vẫn nhận ra mái/hiên ở góc kể chuyện. Chỉ mô tả cảnh quan nhìn thấy, không sinh sơ đồ tác chiến, hướng dẫn che giấu hoặc cách né phát hiện.',
        'NHÀ THEO VÙNG VÀ NIÊN ĐẠI: nếu nguồn có kiến trúc cụ thể, nêu nước + tiểu vùng/địa phương + thời kỳ, nhà nền đất hay sàn cao, chất liệu vách, dáng và vật liệu mái, hiên, cửa, bậc. Không dùng chung một nhà cho mọi nước hoặc coi một kiểu là đại diện cả nước. Ví dụ shelter chia thành style:"house" hoặc "stiltHouse", roof:"tile"|"thatch"|"slate", architecture:{country,region,period,wall:"plaster"|"timberBoards"|"stoneCourses"|"woven",entry:"lattice"|"postDoor"|"tallWindows",porch:true/false,pitch:0.20–0.63 (chiều cao mái so với chiều cao nhà)}. architecture CHỈ cho style house / stiltHouse (lều, võng không có), đúng 7 khóa này, không thêm khóa nào khác; country, region, period là chữ ngắn dưới 65 ký tự. Có thể phối wall/roof/part để làm chi tiết không có sẵn. Bối cảnh hư cấu có thể ghi “lấy cảm hứng”; không gán địa danh, dân tộc hay vật liệu lịch sử khi không có căn cứ.',
        'TRỜI MÂY CHO NGOẠI CẢNH: đừng để trời phẳng màu nếu cảnh nhìn lên hoặc thấy chân trời. Dùng light.atmosphere:{mode:"broken"|"overcast"|"dawn",coverage:0.10–0.93,seed:số_nguyên}. broken là mây đứt quãng, overcast là mây phủ, dawn là sáng sớm dịu. Giữ light.sky làm màu sương sát chân trời; light.sun và light.key phải hợp với giờ/thời tiết của truyện, không tự biến trời âm u thành nắng gắt. Hai góc trong cùng cảnh dùng một seed để giữ hướng và hình mây.',
        ...(config.cinematic ? ['QUAY NHƯ PHIM: dựng động tác trong layout.cast riêng, dựng gió nhẹ cho cỏ bằng light.breeze 0–1, rồi dựng đường máy riêng trong layout.shots. Mốc đầu p:0, frame:"wide"|"medium"|"detail" cho mỗi mốc và purpose ghi mục đích kể chuyện. Nếu nối máy kéo, dùng nhiều mốc trong cùng shot, cut:false và giữ frame/purpose nhất quán; cut:true khi đổi cỡ cảnh hoặc chủ thể. Dùng trackActor:id của cast cho trung cảnh theo người: chuyển động người không đổi khi đổi đường máy. Không bắt buộc mỗi cảnh có ba góc; chọn cỡ hợp hành động. Không quay thẳng vào đất/tường, tránh các đường máy quá gấp và đừng zoom phẳng. Cho khoảng cách thực, chọn clearSight cho góc có điều kiện.'] : []),
        'CÔNG CỤ XOAY BIÊN DẠNG: dùng part:{kind:"revolve",profile:[[bán_kính,cao_độ],...],wall?:độ_dày,mat:...}. Vẽ bằng biên dạng do Muse tự chọn, không dùng mẫu bình sẵn. 2–24 mốc, bán kính dương và cao độ tăng. Có wall để tạo thành, đáy và miệng rỗng; không có wall thì khối đặc. Dùng cho hình có trục xoay; vật bất đối xứng dùng profile/sweep/loft phù hợp. Các lệnh này cũng có trong Xưởng vẽ Live3D, người dùng có thể sửa điểm bằng tay.',
        'DỰNG TỪNG BƯỚC (vật không có công cụ sẵn, và mọi feature form "model"): part:{kind:"model",mat,steps:[...]} — chuỗi bước như dựng tay trong Blender, Live3D chạy lần lượt và báo đúng bước sai. Bước: {op:"base",id,shape:"box"|"cylinder"|"cone"|"sphere"|"torus"|"plane"|"profile",size:[rộng,cao,sâu] hoặc r,h,r2,R,outline+depth,mat} (đáy hộp ở y=0, đơn vị mét); {op:"revolve",id,profile:[[bán_kính,cao],...],mat}; {op:"sweep",id,path:[[x,y,z],...],radius,closed?,mat}; {op:"select",id,part,faces:"top"|"bottom"|"front"|"back"|"left"|"right"|[chỉ số],within?:{min,max}} rồi {op:"extrude",sel,distance,scale?} / {op:"inset",sel,amount,depth?} / {op:"material",sel,mat} / {op:"move"|"scale"|"rotate",sel hoặc part,by|axis+deg}; {op:"bevel",part,width}; {op:"cut",part,axis,count|at}; {op:"subdivide",part,levels}; {op:"mirror",part,axis}; {op:"array",part,count,deg|offset}; {op:"solidify",part,thickness}; {op:"boolean",a,b,mode:"union"|"subtract"|"intersect"} để khoét lỗ thật hoặc gộp khối; {op:"join",part,to,from:"bottom",at:"top",offset?} nối bộ phận vào nhau. Mọi bộ phận phải nối với nhau (join/merge/boolean), mọi mặt có vật liệu đã khai báo trong materials, tối đa 200 bước. Đủ các thao tác mà bản bóc tách ghi trong build.ops. Người dùng mở được đúng chuỗi bước này trong Xưởng vẽ để sửa tay.',
        'layout.shots:[{p,focus:id thành phần,angle:"front"|"quarter"|"reverse"|"overhead",distance,fov,cut,socket?,targetOffset?,eyeFrom?:{on,socket,offset},clearSight?}]. layout.cast:{id_nhân_vật:[{p,near:{on,socket,offset},baseY,pose,yaw,faceForward?,gazeAt?:{on,socket,offset}}]}. Dùng gazeAt ở mốc đứng để nhân vật quay đầu về đạo cụ hoặc vị trí đã đặt; không đổi chỗ đứng. Sang mốc không có gazeAt, đầu quay dần về dáng mặc định. Không dùng để mô tả cử động tay hoặc mắt riêng. Dùng line (chỉ số câu đọc bắt đầu từ 0) thay cho p nếu phải cắt hoặc đổi diễn đúng câu; không gửi cả hai. Cần quay bên trong phòng thì đặt máy bằng eyeFrom tại một điểm trong phòng, dùng clearSight:true để kiểm vật cản. Phải có bản dựng đúng hành động và chi tiết then chốt, không được bỏ vì không có cảnh mẫu. Khi dùng layout vẫn có thể thêm objects cho đạo cụ; dùng objects:[] nếu mọi thứ sinh từ layout.',
        'Vật liệu: finish trong wood, stone, ground, fabric, metal, water, leaf, glass, matte, brick. Đá/gạch cho tường, vòm và sàn hộp có thể thêm surface:{asset:"stone_wall_03"|"castle_brick_broken_06"|"broken_brick_wall",meters: kích thước một ô vật liệu 0.45–5 mét,relief:0–1.25}. Dùng cùng vật liệu cho các phần cạnh nhau để giữ cỡ gạch nhất quán. Địa hình dùng terrain.texture riêng. Nếu kịch bản có nguồn sáng riêng, thêm light.practicals:[{at, color, intensity, range}] và chỉnh light.bounce cho bóng tối hoặc ánh phản chiếu. Có thể đặt shadow:true cho tối đa một đèn chủ đạo để đồ vật đổ bóng; đặt đèn cách bề mặt, không cho nằm trong tường. Để thấy rõ mặt trong cảnh trong nhà mà không làm sáng cả phòng, có thể thêm light.fillSpot:{at:[x,y,z],aim:[x,y,z],color,intensity,range,angle,softness}. at là điểm phát sáng, aim là vị trí mặt gần đúng; range 1–15 mét, intensity 1–90, angle 14–60 độ, softness 0.45–1. Chỉ một đèn phụ không tạo thêm bóng. Với trang phục dân sự có thể đặt actorFinish:"textured" trên nativeStage để giữ vân vải gốc trên quần áo (không đổi kiểu người hoặc màu trang phục). Màu #rrggbb. terrain có thể thêm landform: plain, ridge, dunes hoặc coast; chọn seed và relief theo cảnh. Thêm features:[{kind:"hill"/"basin"/"ridge",center:[x,z],radius:[rộng,sâu],height:độ_cao,yaw:góc}] để có đồi thung lũng riêng. Cây theo vùng và khí hậu (ví dụ ở các cảnh thích hợp chọn palm, broadleaf, pine, shrub); không mặc định dùng cùng một loại cây ở mọi nơi. Mỗi object có id không trùng, kind, mat trỏ vào vật liệu, at:[x,y,z]; yaw tùy chọn (radian). Box/sphere/cylinder thêm size:[x,y,z]. Planter là chậu có miệng, seedling sinh thân và lá; đều nhận size:[x,y,z], có thể đặt gần nhau hay lặp theo row. Profile thêm points:[[x,y],...] là đường viền kín để đùn khối và depth. Beam/planks thêm from:[x,y,z],to:[x,y,z],width,thick; planks thêm count, missing:[số thứ tự tấm gãy, bắt đầu ở 0] để dựng đầu vỡ. Bridge thêm from/to/width/thick và style: bamboo (tre), iron (sắt), log (độc mộc). Shelter thêm size và style house / stiltHouse / tent / hammock; mái nhà tile hoặc thatch. Watercraft thêm size và style woodenBoat / raft / cargo, là hình ảnh minh họa. Đặt waterAnchor là id của ribbon dùng vật liệu water, và x,z phải nằm trong dải nước. Chọn kiểu nhà và đạo cụ theo địa bàn cụ thể, không giả định mọi nhà Việt Nam giống nhau. Ribbon thêm path:[[x,y,z],...],width. Grove thêm area:[rộng,sâu],height:[thấp,cao],count,trunk:tên vật liệu thân, growth tùy chọn (broadleaf, pine, palm, shrub), avoid tùy chọn [[x0,z0,x1,z1],...]. Groundcover thêm area, height, count (8–3.000 cụm), avoid để sinh cỏ thấp và cỏ ven mép mà không lấn lối đi. Rừng và bờ suối có thể kết hợp grove tầng cao, grove bụi thấp và groundcover; rừng rậm nhiệt đới cần ít nhất hai tầng grove broadleaf (tầng cao 14–20 m, tầng giữa 6–12 m) bao quanh khung hình, một tầng shrub ở bìa rừng và vines:30–60 trên grove tầng cao cho dây leo rủ. Dùng profile/beam/planks cho hình dáng, rồi khai báo vật liệu và chi tiết thật sự xuất hiện trong lời; không dựng cả nhà, cầu hoặc cây bằng một khối vuông.',
        ...(war?['Với cảnh theo lịch sử, thêm period:{year:năm_cụ_thể (trước Công nguyên ghi số âm, ví dụ -330),regions:[quốc_gia_hoặc_vùng],items:[{id:tên,kind:"wardrobe" hoặc "vehicle" hoặc "equipment" hoặc "building",region:tên_trong_regions,from:năm_đầu,to:năm_cuối,actor:id_nhân_vật_nếu_là_wardrobe}]}. Không tự bịa khoảng năm hay dùng đồ không rõ thời kỳ.']:[]),
        ...(war?['TRẬN ĐÁNH CÓ DIỄN BIẾN (bắt buộc khi cảnh kể giao tranh, hành quân, pháo kích hay không kích): thêm nativeStage.battle:{units:[{id,side:"a"|"b",kind:"infantry"|"cavalry"|"tank"|"truck"|"jeep"|"halftrack"|"howitzer"|"helicopter"|"galley"|"destroyer"|"patrol_boat"|"landing_craft"|"sampan",count,formation:"line"|"column"|"wedge"|"scatter",spacing?,altitude? (chỉ trực thăng),keys:[{line hoặc p,at:[x,z],do:"hold"|"move"|"advance"|"fire"|"retreat"|"prone"|"fall",target?:id đơn vị phe kia,losses?:số người ngã ở mốc này (với tàu: số tàu bị bắn chìm),cover?:true khi rút vừa bắn yểm hộ,high?:độ cao 0–40 m khi bộ binh đứng TRÊN tường thành, tháp, đài, mái (đặt cùng chỗ at với đỉnh tường dựng bằng objects; lính đứng giữa các lỗ châu mai thay vì đứng dưới chân tường)}]}],events:[{line hoặc p,kind:"shell"|"airstrike"|"napalm"|"smoke"|"flare"|"rockfall",at:[x,z],radius,count}]}. ĐÁ LĂN (rockfall) chỉ khi lời kể nói lăn đá, đá tảng từ vách núi xuống: at là chỗ đá rơi tới, from:[x,z] trên sườn núi hoặc đỉnh vách cách at 10–40 m (phần mềm cho đá lăn theo dốc thật, nảy, rơi qua vách, tung bụi), kèm losses ở đơn vị bị trúng. THẢ DÙ chỉ khi lời kể hoặc nguồn ghi rõ có thả dù: thả hàng tiếp tế dùng events kind:"airdrop" {line,at:[x,z] tâm bãi thả,aircraft:"cv2"|"cv7"|"c123"|"c130"|"c47",cargo:"a22"|"crates",count:1–12,altitude:60–400 m,from:[x,z] hướng máy bay bay tới,canopy?:"olive"|"white"|"camo"}; lính nhảy dù dùng kind:"paradrop" {line,at,aircraft,side:"a"|"b",count,altitude,from}. aircraft phải đúng loại máy bay nguồn ghi và có mục vehicle trong period.items mà id bắt đầu bằng tên đó (ví dụ "cv2_caribou", "c130_hercules"), năm của period không sớm hơn năm loại máy bay ra đời. Đặt line ở câu kể việc thả để kiện đầu tiên chạm đất trước khi hết cảnh. Không bịa thả dù hay nhảy dù khi lời kể không nói; quân tiếp viện bằng trực thăng thì dùng đơn vị helicopter. TRẬN BIỂN / SÔNG LỚN (chỉ khi lời kể nói hải chiến, tàu chiến, đổ bộ đường biển): đơn vị kind:"galley" (chiến thuyền chèo cổ đại, dài ~38 m, thủy thủ trên boong bắn cung, ném lao), "destroyer" (khu trục hạm ~108 m, pháo tháp xoay bắn, bắn trượt thì nước dựng cột), "patrol_boat", "landing_craft", "sampan". MẶT BIỂN: terrain.height:0, terrain.relief:0, terrain.size tối đa [180,180], terrain.mat trỏ tới vật liệu finish:"water" (màu xanh biển) — chính mặt đất là mặt nước, KHÔNG dựng mặt biển bằng khối part (khối part bám theo đáy nên tàu lơ lửng trên mặt nước). layout.nodes cần ít nhất một nút (đặt một phao hoặc đảo nhỏ giữa hạm đội) và layout.shots trỏ vào nút đó với distance ≤ 69. Mỗi loại tàu cần một mục period.items {id:"galley"|"destroyer"|"patrol_boat"|"landing_craft"|"sampan",kind:"vehicle",region,from,to}; galley (thời cổ đại) còn cần kit_<id đơn vị> như bộ binh để mặc đồ cho thủy thủ. Tàu chạy theo mốc at như đơn vị khác nhưng spacing tối đa 30 m và chậm (vài m/s); đặt hai hạm đội cách nhau ≥ 60 m, tàu khu trục xếp theo line với spacing 30. losses trên đơn vị tàu = số tàu bị bắn chìm (tàu nghiêng, bốc cháy, chìm dần). ĐỔ BỘ LÊN BÃI: terrain.landform:"coast", relief 2–4, mat là vật liệu đất (không phải nước); phần đất thấp hơn 0 tự được phủ biển có sóng, tàu ở z âm (ngoài khơi), bộ binh bắt đầu từ chỗ nước nông z≈-12 rồi lên bãi (z tăng dần). Không dùng tàu cho cảnh trên đất liền. CÔNG SỰ BAO CÁT: dựng bằng objects kind:"beam",style:"sandbags",from/to nằm ngang ở độ cao giữa tường,width là chiều cao 0.3–2.4 m,thick là bề dày; phần mềm xếp từng bao so le, không dùng khối trơn. Cảnh trận dùng cameraMode:"film" để máy tự cắt góc rộng, trung, cận theo diễn biến; cameraMode:"script" nếu muốn giữ đúng các camera đã đặt. side a là phe thứ nhất trong sides, b là phe thứ hai. Trước khi viết, vẽ sơ đồ trận trong đầu: mỗi phe ở đâu, hướng nào là phía địch, ai đến trước, ai nổ súng trước, đợt nào bị chặn, ai rút về đâu. Mỗi việc trong lời kể là một mốc gắn line đúng câu kể nó, theo đúng thứ tự sự kiện có thật; không thêm giao tranh lời kể không nói. Đơn vị đứng yên dùng hold, fire hoặc prone ở cùng vị trí; muốn đổi vị trí thì mốc trước phải là move, advance hoặc retreat. advance phải lại gần target, retreat phải xa địch ra, fire và advance phải có target ở phe kia. Tốc độ theo sức thật: bộ binh vài mét mỗi giây, xe tăng chậm hơn xe Jeep. losses cộng lại không vượt count. Mỗi xe cần một mục vehicle trong period.items có id bắt đầu bằng tên kind, ví dụ "tank_t54" hoặc "helicopter_uh1". DÀN DỰNG NHƯ PHIM (bắt buộc với cảnh giao tranh): một cảnh trận là một đoạn phim có ba hồi, không phải hai khối quân đứng đối diện. Hồi 1 bố trí, chờ, người chỉ huy ra hiệu. Hồi 2 chạm trán: bên công tiến theo ĐỢT (move hoặc advance một đoạn 6–20 m rồi fire, rồi tiến tiếp), bên thủ nổ súng từ chỗ nấp, đổi chỗ bắn, rút vừa bắn yểm hộ (cover:true). Hồi 3 cao trào và kết quả: losses ghi đúng câu kể, ngã dần từng tốp 1–3 người chứ không ngã hết một lúc; bên yếu rút hoặc bị áp sát. Mỗi phe có ít nhất 2 đơn vị khi lời kể cho phép (tốp xung kích và tốp yểm hộ, hoặc quân với xe, pháo), mỗi đơn vị 4–6 mốc; ít nhất một đơn vị phải đi quãng 12 m trở lên trong cảnh; mọi đơn vị bắn đều có target nhìn thấy được (không bắn xuyên đồi, tường). Cảnh yên lặng vẫn có người đi tuần, đổi gác, chuyền tin; không để cả cảnh đứng yên một chỗ. Các cảnh liền nhau giữ cùng sơ đồ: vị trí cuối cảnh trước là vị trí đầu cảnh sau, cùng hướng tiến, cùng phía của mỗi phe; đặt camera thấy được cả hai phía hoặc theo đơn vị đang kể.']:[]),...(war&&(outline.era==='ancient'||outline.era==='fiction')?['THỜI TRƯỚC THUỐC SÚNG (truyện này): đơn vị đi bộ là kind:"infantry" (giáo, kiếm, khiên, cung); đơn vị cưỡi ngựa là kind:"cavalry" (mỗi người một con ngựa, tối đa 12, chỉ khi lời kể hoặc nguồn nói kỵ binh, ngựa, hetairoi, kỵ sĩ; phần mềm dựng ngựa đi, phi nước kiệu, phi nước đại theo tốc độ), không xe, không trực thăng, không nằm bắn trên ngựa; hải chiến thời này dùng kind:"galley" (xem mục TRẬN BIỂN, chỉ khi lời kể nói thuyền chiến); events chỉ dùng kind:"smoke" hoặc kind:"rockfall" (đá lăn từ vách xuống khi lời kể nói); do:"fire" là bắn tên / phóng lao về target (đứng cách 25–120 m), do:"advance" tới sát target là giáp lá cà. Đơn vị phe a và phe b phải đủ cả hai. TRANG PHỤC CHI TIẾT (bắt buộc, phần mềm dựng đúng từng phần): với mỗi đơn vị bộ binh và kỵ binh thêm một mục period.items {id:"kit_<id đơn vị>",kind:"kit",unit:<id đơn vị>,region,from,to,parts:{head:{type:"corinthian"|"attic"|"phrygian"|"boeotian"|"conical"|"pilos"|"tiara"|"bare",material,color:"#rrggbb",crest?:"#rrggbb"},torso:{type:"linothorax"|"muscle"|"scale"|"mail"|"tunic"|"robe",material,color,trim?,length:"hip"|"thigh"|"knee"},legs:{type:"greaves"|"trousers"|"bare"|"wraps",material,color},feet:{type:"sandals"|"boots"|"bare",material,color},shield:{type:"aspis"|"spara"|"pelte"|"thureos"|"scutum"|"round"|"none",material:"bronze"|"wicker"|"wood"|"hide",color,size:đường kính (m) hoặc [rộng,cao] (m),emblem?},weapon:{type:"spear"|"sarissa"|"javelin"|"bow"|"sword"|"axe",material,length (m)},sidearm?:{type:"xiphos"|"kopis"|"akinakes"|"gladius"|"dagger"|"none"}}}. Theo đúng dân tộc và năm (ví dụ lính Macedonia năm -330: mũ phrygian đồng, giáp vải lanh, giáp ống chân, khiên tròn 0,7 m, sarissa 5,8 m; lính Ba Tư: mũ tiara phớt, áo dài, quần, khiên mây spara 0,7×1,5 m, giáo 2 m hoặc cung). Đặt id đơn vị gợi đúng vai (archers, javelins, phalanx, hoplites, immortals).',
          'TIẾN TRÌNH TRẬN — DỰNG THEO TRẬN THẬT (bắt buộc với cảnh giao tranh): một cảnh đánh nhau phải có ĐẦU – GIỮA – CUỐI nhìn thấy được, không phải hai bên đứng bắn nhau rồi hết cảnh. (1) Trận có thật (có tên, có ngày, có sử liệu): kể và dựng đúng diễn biến thật theo thứ tự thật, nghĩ xem lịch sử ghi bên nào tiến từ hướng nào, đợt đánh nào trước đợt nào, lúc nào pháo / không kích, lúc nào quân tiếp viện tới, kết cục thật ra sao; chọn war.tactic và war.result khớp đúng sự thật đó (không tự đổi kết cục, không tự thêm quân tiếp viện hay đòn phục kích mà lịch sử không ghi). Chỗ nào không chắc diễn biến chi tiết thì dùng cách đánh chung nhất hợp với hành động (assault, defense) và ĐỪNG bịa chi tiết. (2) Mỗi cảnh một cách đánh KHÁC các cảnh liền kề: các cảnh liền nhau không dùng cùng war.tactic. (3) Mỗi cảnh nói rõ ĐI TỪ ĐÂU TỚI ĐÂU: chỗ bắt đầu, hướng tiến, chỗ dừng bắn, chỗ tới ở cuối cảnh; điểm cuối cảnh này là điểm đầu của cảnh kế tiếp (không nhảy cóc vị trí giữa hai cảnh). (4) Lời kể chia nhịp theo giai đoạn của trận (dựng thế trận → trinh sát hoặc pháo mở màn → đợt tiến đầu → cánh bên kia → cao trào → kết cục), mỗi nhịp một vài câu cụ thể có chuyển động; không tóm tắt cả trận trong hai câu rồi để cảnh đứng bắn. (5) Nếu tự viết nativeStage.battle: tách cánh trái, cánh phải, tổ trinh sát, quân dự bị thành các đơn vị riêng (id khác nhau, cùng phe), mỗi đơn vị tối đa 14 mốc, không cho hai cánh đi cùng lúc một đường như cái máy: cánh này bắn yểm hộ khi cánh kia chạy lên, tới đâu dừng đó, có người ngã dần; quân tiếp viện bắt đầu từ phía sau phe mình rồi chạy lên đúng lúc bên kia đang ép. Không tự viết thì chỉ cần ghi đúng war.action / war.tactic / war.result và Muse tự dàn từng giai đoạn. (6) Nhân vật có tên trong cảnh chiến đấu không đứng yên: mỗi nhân vật có ít nhất một việc làm cứ khoảng 3 giây (chạy, cúi nấp, nhào xuống nằm, ra hiệu, nạp đạn, quay lại gọi đồng đội, kéo người bị thương) và đổi tư thế / hướng nhìn theo từng giai đoạn của trận. (7) CẤM VIẾT CHUNG CHUNG. Cảnh đầu phải nói ngay: trận nào, ngày nào, ai đánh ai, mỗi bên đang ở đâu, bên tấn công cần lấy / giữ / đưa tới cái gì. Mỗi cảnh sau phải có đủ: AI (tên đơn vị, người chỉ huy hoặc nhân vật), Ở ĐÂU (địa danh hoặc vật mốc nhìn thấy được và hướng), ĐANG LÀM GÌ NHẰM VÀO ĐÂU, và BƯỚC ĐÓ XONG THÌ ĐƯỢC HAY MẤT GÌ. Có số, giờ, khoảng cách khi sử liệu ghi; không bịa số. Không dùng câu rỗng kiểu «giao tranh ác liệt», «tiếng súng vang lên», «họ chiến đấu dũng cảm» (hay câu tiếng Anh tương đương) mà không nói ai, ở đâu, làm gì.']:[]),
        'Camera và blocking có mốc p theo phần trăm cảnh, bắt đầu 0 và tăng dần. Phải thấy mặt, trọng tâm và điểm hành động. Đổi góc bằng cut:true trên mốc camera mới. Blocking dùng pose stand, walk, run, crouch, crouch_run, creep, crawl, crawl_high, roll, point, offer, hold_letter, stand_phone, wave, sit hoặc kneel. Các dáng di chuyển cần mốc đến riêng; động tác lăn chỉ là chuyển động nhân vật trong phim. Khi đi đặt hai vị trí thật khác nhau, không đặt vị trí xuyên vật hoặc nước sâu. at.y là độ cao so với nền. Không bịa thêm hoạt động không được nêu. Bối cảnh, hình dáng, vật liệu phải bám nội dung từng cảnh, đúng quốc gia và thời kỳ; không lấy đồ hiện đại lẫn vào bối cảnh cũ. Không thay đạo cụ đặc trưng bằng một vật khác rồi kể như đúng. Không sinh code, URL hay lệnh chạy ứng dụng khác.',
      ] : []),
      '10. Chỉ trả lời DUY NHẤT một khối JSON, không viết thêm câu dẫn hay giải thích, đúng khuôn:',
      '{"scenes":[{"n":' + a + ',"narration":"<3–6 câu tiếng Anh>","cam":"push","mood":"warm","extras":3,' + (war ? '"fx":"","war":{"battle":"infantry","troops":"few","terrain":"rolling","cover":["trench","wire"],"weather":"overcast","vehicles":[]},' : '') + '"actors":[{"id":"me","at":"stand2","beats":[{"s":0,"pose":"stand_rail_cup","face":"neutral","look":"young"},{"s":2,"pose":"wave","face":"grin","fx":"sweat"}]},{"id":"young","at":"seat5","beats":[{"s":0,"pose":"sit_phone","face":"neutral"},{"s":1,"pose":"offer","face":"smile","look":"me"}]}]}]}',
      ...tail(marker),
      ...(fix ? ['', 'SỬA LỖI – lần trước còn lỗi sau; viết lại ĐỦ các cảnh được yêu cầu:', fix] : []),
      '',
      `TÊN TRUYỆN: ${outline.title}`,
      `CÂU MỞ: ${outline.hook}`,
      ...(a === 1 ? ['Cảnh 1: lời đầu tiên phải giao ngay điều câu mở hứa. Không chào, không kể tiểu sử trước biến cố.'] : []),
      ...(outline.premise ? [`TRỤC TẬP: ${outline.premise} | Điểm đổi hướng: ${outline.turn} | Hệ quả cuối: ${outline.payoff}. Giữ bí mật đúng chỗ; không nhắc lại tóm tắt ở đầu mỗi lượt.`] : []),
      ...(recipeOf(outline.storyRecipe) ? [`NHỊP KỂ RIÊNG: ${recipeOf(outline.storyRecipe).direction}`] : []),
      ...(war ? [`THỜI KỲ: ${WAR_ERAS[outline.era]}.`, ...(outline.weather ? [`THỜI TIẾT / MÙA: ${outline.weather}.`] : []), `SIGNATURE (phải hiện ở ít nhất ba cảnh và đổi nghĩa ở cuối): ${outline.signature}`, `Ý NGHĨA CỦA TẬP: ${outline.theme}`] : []),
      ...(H ? [
        `CHUYỆN THẬT: ${H.event}${H.date ? ', ' + H.date : ''}${H.place ? ', ' + H.place : ''}.`,
        ...(H.people.length ? [`NGƯỜI THẬT: ${H.people.join('; ')}.`] : []),
        `NGUỒN: ${H.sources.join('; ')}.`,
        'DIỄN BIẾN ĐÃ GHI CHÉP (cảnh nào ghi «mốc» thì kể đúng mốc đó, đúng thứ tự):', ...H.sequence.map((q, i) => `   ${i + 1}. ${[q.when, q.what].filter(Boolean).join(' — ')}`),
        ...(H.unsure.length ? [`NGUỒN KHÔNG NÓI RÕ (không được trình bày như sự thật): ${H.unsure.join('; ')}.`] : []),
        `Ý NGHĨA CHO NGƯỜI XEM (đọng lại ở cảnh cuối qua việc người thật đã làm, không giảng đạo): ${H.meaning}`
      ] : []),
      'NHÂN VẬT:', ...cast.map(c => '   ' + c),
      'DÀN Ý (số | bối cảnh | giờ | tên cảnh | diễn biến):', ...rows,
      ...(!war && earlier.length ? ['', 'CÁC CẢNH ĐÃ VIẾT NGAY TRƯỚC (đọc để không mâu thuẫn và không lặp lại):', ...earlier.map(s => `${s.n}: ${s.narration}`)] : []),
      ...(!war && (a === 1 || b === outline.scenes.length) && (config.history || []).some(h => h.first || h.last) ? ['', 'CÂU MỞ VÀ CÂU KẾT CỦA CÁC TẬP TRƯỚC (không dùng lại câu, kiểu câu hay hình ảnh này):', ...(config.history || []).filter(h => h.first || h.last).slice(0, 12).map(h => `- mở: ${h.first || '…'} | kết: ${h.last || '…'}`)] : []),
      ...(prev ? ['', prev] : []),
      `CÁC CẢNH CẦN VIẾT BÂY GIỜ: ${a}–${b}.`,
      marker ? `MSEND${marker}` : ''
    ].filter((line, index, all) => line !== '' || (index > 0 && all[index - 1] !== '' && index < all.length - 1)).join('\n');
  }

  // ---------------------------------------------------------------- «Chiến tranh»: luật viết truyện
  const isWarConfig = c => c?.category === 'war';
  const WAR_GUIDE = [
    'PHONG CÁCH KÊNH «The Quiet Years», SERIES «War Stories» (khán giả 50–70 tuổi nói tiếng Anh, xem trên TV/điện thoại; thích chuyện có sức nặng, nhân văn, dựng công phu):',
    '- Người kể «me» xưng «I» và là người trong cuộc hoặc nhân chứng ở ngay hiện trường; giọng điềm đạm, chi tiết nhìn / nghe / ngửi thấy được; câu ngắn, từ dễ, không từ lóng, không chửi thề.',
    '- MỞ NGAY bằng một tình huống đang nguy cấp hoặc một câu hỏi cụ thể mà người xem buộc phải biết đáp án, trong hai câu đầu. Không mở bằng giới thiệu chiến tranh hay câu kiểu sách giáo khoa («It was the year…»). Bối cảnh (thời kỳ, nơi chốn, ai đối đầu ai ở mức chung) vẫn phải được nói TRONG lời kể ở hai ba cảnh đầu để người xem hiểu đây là chuyện dựng, nhân vật hư cấu, đặt trong bối cảnh lịch sử.',
    '- CÓ ĐIỂM NHẤN: mỗi tập có một «signature» riêng: một vật, nghi thức hoặc chi tiết lạ, cụ thể, đúng thời kỳ. Nó xuất hiện ÍT NHẤT BA LẦN ở ba cảnh khác nhau, và nghĩa của nó đổi ở cuối (lần đầu tưởng bình thường, lần cuối mang cả câu chuyện).',
    '- ĐỘC, KHÔNG CHUNG CHUNG: không kể lại giai thoại nổi tiếng hay mô-típ đã đầy trên mạng (đình chiến đêm Giáng sinh, lá thư cuối gửi mẹ, tấm ảnh vợ trong túi áo, viên đạn cuối cùng, cứu đứa trẻ phe bên kia theo kiểu cổ điển, đồng hồ bỏ túi). Tự dựng một tình huống cụ thể từ chính bối cảnh của tập: tên người, tên đơn vị, địa danh hư cấu, con số, quy trình, dụng cụ đúng nghề mà một bài viết chung chung không có. Nếu người xem đoán được cái kết từ hai câu đầu thì đổi cú chuyển.',
    '- CÓ SỨC KÉO: có một «đồng hồ» hoặc ràng buộc rõ (trước bình minh, tới khi hết nước, cầu sắp sập, lệnh sắp đến). Mỗi cảnh phải làm tình hình xấu đi, đổi hướng hoặc lộ thêm một thông tin; không cảnh nào chỉ để tả cảnh hay đi tiếp.',
    '- CÓ Ý NGHĨA VÀ KẾT THỎA MÃN: câu hỏi mở ở đầu phải được trả lời rõ bằng việc nhân vật làm ở cuối. Giá trị (can đảm, lòng tin, nhân đạo, cái giá của một lựa chọn) hiện ra qua hành động, không giảng đạo, không kết bằng câu triết lý chung. Cảnh cuối quay lại hình ảnh hoặc «signature» ở đầu với nghĩa mới. Không kết lửng, không «và hòa bình đến», không «bài học là…».',
    '- KHÔNG CHUNG CHUNG VÀ KHÔNG LẶP: cấm câu sáo («war changes everything», «little did we know», «silence fell», «brave heroes», «the fog of war», «fate had other plans», «a moment I will never forget»). Tên riêng, địa danh hư cấu, nghề, thời tiết và chi tiết trang bị đều phải cụ thể và khác các tập trước, không dùng những tên phổ biến nhất (John, Thomas, Mary, Elena, Marcus). Mỗi nhân vật chính có một nét riêng nhìn thấy được (thói quen, vật mang theo, cách nói).',
    'AN TOÀN NỘI DUNG (để hợp chính sách nội dung bạo lực và đồ họa của YouTube: chiến tranh phải KHÔNG đồ họa và có bối cảnh rõ): KHÔNG máu, vết thương hở, xác chết, hành quyết, tra tấn, không cảnh ai bị bắn hay đâm trước mắt người xem; cái chết nếu có chỉ nói gián tiếp hoặc để ngoài hình (tiếng xa, cột khói, một chiếc mũ bị bỏ lại). Không nhắm vũ khí vào người. Không ca ngợi giết chóc, không chế giễu nạn nhân, không bêu xấu một dân tộc hay tôn giáo; mọi phía đều là con người. Nhân vật và đơn vị đều HƯ CẤU: không dùng tên người thật, không gán lời cho nhân vật lịch sử, không nêu số thương vong thật; sự kiện lịch sử chỉ là bối cảnh đúng và chung chung.'
  ];
  // Chuyện THẬT (mặc định từ khi Tâm chọn «Đổi sang chuyện thật»): trận đánh / sự kiện có thật, người thật, diễn biến đúng thứ tự đã ghi chép.
  // Tab «Hoạt hình»: cách kể của phim hoạt hình giải thích lịch sử (Muse tự viết lời, chỉ chuyện thật, có nguồn).
  const TOON_STORY_GUIDE = [
    'KIỂU KỂ «HOẠT HÌNH GIẢI THÍCH» (bắt buộc ở tab này, đè lên phần phong cách nếu khác):',
    '- Tập phim trả lời MỘT câu hỏi cụ thể về đời thật của một nhóm người trong một hoàn cảnh có thật (họ sống, làm việc, chịu đựng ra sao; việc ấy thực ra diễn ra thế nào), không chỉ thuật diễn biến trận.',
    '- MỞ ĐẦU (cảnh 1, khoảng nửa phút): vào thẳng bằng một chi tiết thật lạ hoặc khắc nghiệt về chủ đề; nói rằng điều đang chờ họ còn hơn thế; giới thiệu 1–2 nhân chứng thật có hồi ký / ghi chép mà tập sẽ theo; hé trước một khoảnh khắc kịch tính có thật ở cuối tập mà KHÔNG nói kết quả (một vòng mở sẽ được trả lời ở cảnh cuối).',
    '- THÂN: đi theo một trục rõ ràng, dễ theo (từng vị trí / từng việc / từng mối nguy / từng giai đoạn), mỗi phần một cảnh hoặc hai: điều kế hoạch hay sách hướng dẫn nói → thực tế ra sao; một chi tiết giác quan (lạnh, tiếng ồn, mùi, ánh sáng, chật chội); một câu nói ngắn hoặc lời thuật lại CÓ TÊN người kể; một chuyện có ngày và nơi; một con số làm người xem giật mình (bao nhiêu người đi, bao nhiêu người còn).',
    '- Mỗi phần kết bằng một câu bắc cầu gợi tò mò sang phần sau. Xuyên suốt, đi theo mốc thời gian thật của các nhân chứng để người xem có người để lo cho.',
    '- Có 1–2 đoạn rẽ ngắn trả lời câu người xem hay thắc mắc mà ít ai hỏi, hoặc kiểm lại một con số / huyền thoại phổ biến: nói rõ điều gì có nguồn, điều gì không ai chứng minh được.',
    '- CUỐI: kể trọn khoảnh khắc đã hé ở đầu, rồi nói các nhân chứng thật sự ra sao sau đó. Câu kết gọn, không giảng bài học, không kêu gọi đăng ký.',
    '- Giọng: ngôi thứ ba, câu ngắn và cụ thể, có thể dí dỏm khô khi hợp nhưng luôn tôn trọng người thật. Mọi tên, con số, ngày, nơi, câu trích đều phải có trong nguồn; câu nguyên văn chỉ dùng khi chắc chắn, còn lại thuật lại kiểu «X later wrote that…». Không bịa chi tiết, không bịa lời thoại.'
  ];
  // Kiểu tập của tab «Hoạt hình» (giống cách kênh mẫu chọn đề tài); mọi kiểu đều là chuyện có thật.
  const TOON_KINDS = {
    vehicle: { label: 'Đời sống bên trong một cỗ xe / đơn vị', warKind: 'human', text: 'KIỂU TẬP «ĐỜI SỐNG BÊN TRONG»: chọn MỘT phương tiện, đơn vị hoặc vị trí có thật trong thời kỳ đã chọn (ví dụ kíp xe tăng, tổ lái máy bay ném bom, tàu ngầm, khẩu đội pháo, trạm cứu thương, chiến hào tiền tuyến). Đi lần lượt từng chỗ ngồi / từng việc của từng người trong đó: sách hướng dẫn nói gì, thực tế ra sao, cảm giác cụ thể (lạnh, ồn, mùi, chật, đói), câu trích của cựu binh có tên, số liệu thật. Cảnh nên đặt bên trong hoặc sát bên phương tiện / vị trí ấy.' },
    battle: { label: 'Trận đánh kể từng bước', warKind: 'battle', text: 'KIỂU TẬP «TRẬN ĐÁNH TỪNG BƯỚC»: MỘT trận hoặc chiến dịch có thật. Mở bằng bối cảnh và lực lượng hai bên (có số liệu theo nguồn), rồi đi theo từng mốc ngày / giờ: ai đánh từ đâu sang đâu (có bản đồ mũi tên), các quyết định then chốt và người ra quyết định, rồi kết quả và thương vong theo nguồn.' },
    person: { label: 'Chuyện một người có thật', warKind: 'human', text: 'KIỂU TẬP «MỘT NGƯỜI CÓ THẬT»: MỘT người có thật, có tài liệu (lính, phi công, y tá, lái xe, chỉ huy cấp thấp…). Họ là ai trước chiến tranh, chuỗi việc đã xảy ra với họ theo ngày tháng và nơi chốn, khoảnh khắc khó nhất, và họ ra sao sau đó. Chỉ dùng chi tiết có nguồn; chỗ nguồn không ghi thì nói là không rõ.' },
  };
  const toonKindText = config => config.look === 'toon' ? (TOON_KINDS[config.toonKind] ? ['', TOON_KINDS[config.toonKind].text] : ['', 'KIỂU TẬP: Muse tự chọn một trong ba kiểu (đời sống bên trong một cỗ xe / đơn vị; trận đánh kể từng bước; chuyện một người có thật), khác kiểu với các tập gần đây nếu được.']) : [];
  const TOON_SCENE_RULES = [
    '9t. TAB HOẠT HÌNH — HÌNH GIẢI THÍCH: mỗi cảnh có thể thêm «explain» là danh sách 0–3 hình chen vào lúc đọc câu số «s», mỗi hình đúng với câu đó và đúng nguồn:',
    '   {"kind":"stamp","s":0,"text":"WINTER 1943"} nhãn ngày / nơi / nhiệt độ; {"kind":"count","s":2,"n":62,"left":7,"label":"graduates"} hàng người tượng trưng, mờ dần còn «left»; {"kind":"map","s":1,"from":"<nơi đi>","to":"<nơi đến>","fromLL":[vĩ độ,kinh độ],"toLL":[vĩ độ,kinh độ]} bản đồ có mũi tên (tọa độ thật);',
    '   {"kind":"card","s":0,"who":"<id trong cast>","name":"<tên thật>","note":"<vai trò ngắn>"} thẻ giới thiệu nhân chứng; {"kind":"quote","s":3,"who":"<tên người nói>","text":"<câu ngắn có trong nguồn>"} tờ giấy ghi câu nói; {"kind":"xray","s":1} nhìn xuyên công trình / xe thấy người bên trong; {"kind":"object","s":2,"what":"bread|helmet|shield|spear|rifle|letter|lamp|coin|bullet|boot|map|medal","label":"<chú thích ngắn>"} cận một vật trên nền tối.',
    '9u. TAB CHIẾN TRANH 2D — GÓC NHÌN: cảnh kể về người bên trong một phương tiện (xe tăng, máy bay, tàu) thì thêm "view":"inside" (nhìn từ chỗ ngồi của họ: bảng đồng hồ, cần lái, khe nhìn ra ngoài) hoặc "view":"cutaway" (bổ dọc phương tiện thấy cả kíp ngồi bên trong). Kiểu tập «đời sống bên trong» dùng hai góc này ở khoảng một phần ba số cảnh; cảnh khác bỏ trống.',
    '   {"kind":"fact","s":1,"value":"-30°C","label":"Moscow, Dec 1941","tone":"cold"} ô số liệu bật lên trên hình (nhiệt độ, tấn, cỡ nòng mm, tốc độ, số xe / máy bay, khoảng cách); "tone":"cold" cho nhiệt độ lạnh, "warn" cho thương vong; "x","y" 0–1 là chỗ đặt (bỏ trống thì góc phải trên). Chỉ ghi con số CÓ TRONG NGUỒN.',
    '   Dùng ở gần hết các cảnh như phim mẫu (cứ vài giây lại có một hình bật lên), chọn loại hợp nhất với câu đang đọc (con số → fact hoặc count, đường đi → map, người mới xuất hiện → card, lời kể của nhân chứng → quote). Chữ trong explain viết tiếng Anh.'
  ];
  const WAR_TRUE_GUIDE = [
    'PHONG CÁCH KÊNH «Foxhole Letters», phim lịch sử 3D (khán giả nói tiếng Anh, thích chuyện có thật, có sức nặng, nhân văn, dựng công phu): mỗi tập kể MỘT CHUYỆN CÓ THẬT trong chiến tranh, như các kênh lịch sử kể chuyện (ví dụ Yarnhub), nhưng giọng riêng của kênh: chậm rãi, ấm, nhìn từ con người.',
    '- SỰ THẬT TRƯỚC HẾT: chọn MỘT trận đánh hoặc sự kiện có thật, được ghi chép rõ (sách sử, hồi ký của người trong cuộc, lịch sử chính thức của đơn vị, bài bách khoa uy tín). Tên người, đơn vị, địa danh, ngày tháng, con số, vũ khí, xe, cách qua sông và THỨ TỰ diễn biến phải đúng như nguồn. Không bịa người có tên, không bịa con số, ngày giờ hay câu nói rồi trình bày như sự thật. Điều nguồn không nói (ý nghĩ, câu nói, chi tiết nhỏ) thì bỏ, kể chung chung, hoặc nói rõ là không ai ghi lại; ghi chúng vào «unsure». Người không rõ tên thì gọi theo vai (a sergeant, the radio operator). Chỉ trích lời nói khi nguồn có ghi.',
    '- DIỄN BIẾN THEO THỨ TỰ THẬT: các cảnh trận đánh đi đúng trình tự đã ghi chép: ai tiến từ đâu, ai giữ chỗ nào, lúc nào, bằng vũ khí và xe gì, qua sông bằng cách nào. Không đảo thứ tự, không thêm trận đánh, xe tăng, máy bay hay tàu mà nguồn không có. Người xem phải hiểu từng bước và vì sao kết quả như vậy.',
    '- Người dẫn chuyện kể theo lối phim tài liệu, NGÔI THỨ BA: gọi người thật bằng tên và cấp bậc, không xưng «I» thay cho người thật. Giọng điềm đạm, chi tiết nhìn / nghe thấy được (chỉ những gì nguồn cho phép), câu ngắn, từ dễ, không từ lóng, không chửi thề.',
    '- MỞ NGAY bằng tình huống nguy cấp có thật hoặc một câu hỏi cụ thể mà người xem buộc phải biết đáp án, trong hai câu đầu. Không mở kiểu sách giáo khoa («It was the year…»). Hai ba cảnh đầu nói rõ trận / sự kiện nào, ở đâu, khi nào, ai đối đầu ai.',
    '- CÓ ĐIỂM NHẤN: một «signature» là vật, việc làm hoặc chi tiết CÓ THẬT trong nguồn, xuất hiện ít nhất ba lần ở ba cảnh khác nhau, và nghĩa của nó đổi ở cuối.',
    '- KHÔNG LẶP: ưu tiên chuyện ít được kể, hoặc một góc ít người biết của một trận nổi tiếng; không chọn lại trận / sự kiện của các tập đã làm. Có một «đồng hồ» thật (trước bình minh, tới khi hết đạn, trước khi cầu sập); mỗi cảnh làm tình hình đổi.',
    '- PHẢI CÓ Ý NGHĨA CHO NGƯỜI XEM: chọn chuyện để lại cho người xem một điều đáng nhớ về con người: lòng can đảm, sự hy sinh, một quyết định làm đổi cục diện, cái giá của chiến tranh, lòng nhân đạo giữa hai phe. Ý nghĩa hiện ra qua việc người thật đã làm; cảnh cuối cho nó đọng lại (điều thật sự xảy ra sau đó với họ, theo nguồn; hình ảnh «signature»), không giảng đạo, không câu triết lý chung, không «bài học là…», và không thêm hay phóng đại sự thật để cảm động hơn.',
    '- GIÁ TRỊ CỤ THỂ: sau phần kết, người xem phải nói được điều mới họ hiểu về thời kỳ hoặc một quyết định đã ảnh hưởng đến những người trong chuyện. Dùng một chi tiết kiểm chứng được để cho thấy nguyên nhân và hệ quả. Nếu sử liệu bất đồng, nói rõ chỗ nào còn tranh luận; đừng biến suy đoán thành chuyện chắc chắn.',
    '- KHÔNG SÁO: cấm câu sáo («war changes everything», «little did we know», «silence fell», «brave heroes», «the fog of war», «fate had other plans», «a moment I will never forget»).',
    'AN TOÀN NỘI DUNG (để hợp chính sách nội dung bạo lực và đồ họa của YouTube: chiến tranh phải KHÔNG đồ họa và có bối cảnh giáo dục rõ): KHÔNG máu, vết thương hở, xác chết, hành quyết, tra tấn, không cảnh ai bị bắn hay đâm trước mắt người xem; cái chết chỉ nói gián tiếp. Số thương vong chỉ nêu khi nguồn có, nói ngắn, không tả. Tôn trọng người thật: không gán tính cách, lời nói hay hành vi mà nguồn không có. Không ca ngợi giết chóc, không bêu xấu một dân tộc hay tôn giáo; mọi phía đều là con người.'
  ];
  const WAR_KIND_TEXT = {
    human: 'CHUYỆN CON NGƯỜI trong chiến tranh: trọng tâm là một việc nhỏ, một lựa chọn, một mối quan hệ; cảnh chiến sự chỉ là nền.',
    battle: 'DIỄN BIẾN MỘT TRẬN ĐÁNH, kể bằng trí khôn, địa hình, thời gian, tín hiệu và quyết định (không bằng cảnh chém giết); người xem hiểu từng bước diễn biến và vì sao kết quả như vậy.'
  };
  const warEraText = (config, setup) => WAR_ERAS[setup.era || config.era] ? setup.era || config.era : 'fiction';

  // Khuôn JSON dàn ý cho chuyện thật: thêm «sides», «history», «phase»; tiêu đề được nêu tên trận / người thật.
  const trueTemplate = (truth, tpl, sides = true) => !truth ? tpl : tpl
    .replace(', không tên người thật>', ', có thể nêu tên trận, nơi hoặc người thật; không giật tít sai sự thật>')
    .replace('"cast":[', (sides ? '"sides":["<mã nước phe a>","<mã nước phe b>"],' : '') + '"history":{"event":"<tên trận / sự kiện có thật>","date":"<ngày tháng năm theo nguồn>","place":"<địa danh thật>","people":["<tên thật — vai trò>"],"sources":["<tên nguồn có thật>"],"sequence":[{"when":"<mốc>","what":"<ai làm gì, ở đâu, bằng gì; đúng nguồn>"}],"meaning":"<điều người xem mang về>","unsure":["<điều nguồn không nói rõ>"]},"cast":[')
    .replace('"summary":"<chuyện gì xảy ra, ai làm gì, 1–2 câu>"}', '"summary":"<chuyện gì xảy ra, ai làm gì, 1–2 câu; đúng nguồn>","phase":1}');

  function buildWarOutlineInstruction(config, { marker = '', fix = '' } = {}) {
    const n = sceneCount(config.minutes), setup = config.warSetup || {}, era = warEraText(config, setup);
    const kind = setup.kind || config.warKind || '', truth = warTrueEra(era);
    const sideIds = Nations.validSides(era, setup.sides), sideNames = sideIds.length ? Nations.nameOf(sideIds) : [];
    const eraCodes = Object.entries(Nations.NATIONS).filter(([, v]) => v.uni[era]).map(([k, v]) => `${k} = ${v.name}`);
    const recipe = recipeOf(config.storyRecipe);
    const history = (config.history || []).filter(r => r.title || r.premise).slice(0, 10);
    const places = placeNames(true).map(p => `   ${vocabText(p)}`);
    return [
      truth
        ? 'Bạn là biên kịch cho series «War Stories» của kênh YouTube «The Quiet Years»: CHUYỆN CÓ THẬT trong chiến tranh, KHÔNG ĐỒ HỌA, kể bằng hoạt hình 3D, lời đọc TIẾNG ANH. Hãy lập DÀN Ý một tập theo THIẾT LẬP và ĐỀ TÀI ở cuối tin nhắn này.'
        : 'Bạn là biên kịch cho series «War Stories» của kênh YouTube «The Quiet Years»: truyện chiến tranh KHÔNG ĐỒ HỌA kể bằng hoạt hình 3D, lời đọc TIẾNG ANH. Hãy lập DÀN Ý một truyện ngắn theo THIẾT LẬP và ĐỀ TÀI ở cuối tin nhắn này.',
      '',
      ...(truth ? WAR_TRUE_GUIDE : WAR_GUIDE),
      ...(config.look === 'toon' ? ['', ...TOON_STORY_GUIDE, ...toonKindText(config)] : []),
      '',
      'QUY TẮC',
      '1. Chữ trong JSON (title, hook, premise, turn, payoff, signature, theme, weather, summary' + (truth ? ', history' : '') + ') viết bằng TIẾNG ANH, trừ «note» của nhân vật.',
      `2. Có khoảng ${n} cảnh (lệch tối đa ${Math.max(2, Math.round(n * .1))}), mỗi cảnh sau này là ~${SCENE_SECONDS} giây lời đọc. Mỗi cảnh là MỘT khoảnh khắc cụ thể làm câu chuyện tiến lên, theo trục: câu hỏi mở đầu → leo thang có đồng hồ → một cú đổi hướng → hành động cuối trả lời câu hỏi.`,
      '2b. KHOẢNH KHẮC PHẢI VẼ ĐƯỢC: «summary» mỗi cảnh nêu một hành động nhìn thấy (ai, làm gì, ở đâu, với vật gì), không phải nhận định hay bài học. Cảnh giao tranh nêu rõ bên nào ra đòn, bằng cách gì, kết quả ra sao; mỗi đợt giao tranh có cách đánh khác đợt trước, không lặp lại. Dàn ý có một sợi chỉ để người xem bám theo suốt tập: ngoài nhân vật chính, thêm một người hoặc nhóm người thường (lính, y tá, thợ, dân thường; trong CHUYỆN THẬT thì để không tên, đại diện, không bịa lời nói) xuất hiện lại ở ít nhất 5 cảnh với cung bậc riêng như lo, kiệt sức, hy vọng.',
      `3. Chỉ dùng các bối cảnh sau (đúng tên tiếng Anh bên trái), vì phần mềm chỉ vẽ được những nơi này. Dùng bối cảnh chiến tranh cho cảnh chiến sự; các nơi còn lại dùng cho hậu phương hoặc ký ức. Đồ vật phải đúng thời kỳ đã chọn (thời cổ không có súng và điện đài).\n${places.join('\n')}`,
      `4. «tod» là một trong: ${Object.keys(TODS).join(', ')}.`,
      `5. Nhân vật (cast): tối đa 6 người, mỗi người có «id» ngắn không dấu (ví dụ me, nurse, sarge) và «role» CHỌN TRONG:\n   ${roleList(true)}`,
      '   Người mặc quân phục (soldier, officer, medic) phải có «side»: «a» hoặc «b» (hai phe chỉ khác màu quân phục); dân thường để «side» rỗng. MỖI nhân vật có «skin» (một trong: pale, fair, olive, tan, brown, deep) đúng với vùng và thời kỳ của tập (người kể và những người cùng quê thì cùng tông, người khác nhau thì khác một chút) và «facial» (stubble, mustache hoặc beard; bỏ trống nếu không có; ít nhất một nửa số nam có râu hoặc ria, mỗi người một kiểu khác nhau). Người kể có id đúng là «me», có mặt ở hầu hết các cảnh; role của «me» chọn theo thiết lập (không bắt buộc là người lớn tuổi).' + (truth ? ' CHUYỆN THẬT: «me» là người thật trung tâm của câu chuyện (không phải người kể xưng «I»); «note» ghi tên thật, cấp bậc, đơn vị theo nguồn. Mọi nhân vật có tên đều phải là người thật có trong nguồn; người không rõ tên thì «note» ghi vai (a sergeant of the same company).' : ''),
      '6. Cảnh 1 đặt ngay nguy cấp / câu hỏi (xem phong cách ở trên). Giữa truyện có việc làm đổi hướng thật, không phải hồi tưởng. Nêu rõ «signature» và cho nó xuất hiện ở ít nhất ba cảnh trong summary.',
      ...(truth ? [
        '7. CHUYỆN THẬT: «history» ghi trận / sự kiện có thật mà tập kể: «event» (tên), «date», «place», «people» (người thật và vai trò), «sources» (1–4 nguồn có thật mà bạn chắc chắn tồn tại: tên sách và tác giả, hồi ký, lịch sử chính thức của đơn vị, tên bài bách khoa; không bịa nguồn, không ghi đường link), «sequence» (3–10 mốc diễn biến ĐÚNG THỨ TỰ đã ghi chép: mỗi mốc «when» và «what» = ai làm gì, từ đâu tới đâu, bằng vũ khí / xe gì, qua sông thế nào; chỉ điều nguồn ghi), «meaning» (điều người xem mang về, một câu tiếng Anh, khớp với «theme»), «unsure» (những điều nguồn không nói rõ hoặc các nguồn kể khác nhau; lời kể không được trình bày chúng như sự thật). Mỗi cảnh có «phase»: số thứ tự mốc trong «sequence» mà cảnh đó kể (0 cho cảnh trước trận hoặc sau trận); các cảnh trận đánh có «phase» tăng dần, không nhảy ngược. «context» nêu bối cảnh lịch sử thật dẫn tới sự kiện. «keywords» là cụm từ người xem tìm trên YouTube (tên trận, nơi, đơn vị, năm).',
        '7b. Nếu không chắc một trận / sự kiện đủ tư liệu để kể đúng từng bước, CHỌN CHUYỆN KHÁC có tư liệu rõ hơn, đừng lấp chỗ trống bằng tưởng tượng.'
      ] : ['7. GIÁ TRỊ CHO NGƯỜI XEM: ngoài chuyện hay, người xem phải HỌC ĐƯỢC hoặc HIỂU ĐƯỢC điều gì đó thật (cách một đơn vị sống, một kỹ thuật, một khía cạnh của thời kỳ). «context» nêu bối cảnh thật đó, chỉ dùng điều chắc chắn có thật; nhân vật và đơn vị là hư cấu. «keywords» là cụm từ người xem tìm trên YouTube, cụ thể theo thời kỳ, địa điểm, nghề, chủ đề; không dùng tên người thật hay thương hiệu.']),
      '8. Chỉ trả lời DUY NHẤT một khối JSON, không viết thêm câu dẫn hay giải thích, đúng khuôn:',
      trueTemplate(truth, `{"title":"<tiêu đề YouTube tiếng Anh, 45–85 ký tự, cụ thể và gợi tò mò, KHÔNG theo khuôn «The Last…» / «The X of Y» / «Ten Days at…» lặp lại, không mượn tên hướng tập làm tiêu đề, con số trong tiêu đề phải đúng với sử liệu, không tên người thật>","hook":"<câu mở đầu: một tình huống nguy cấp hoặc câu hỏi cụ thể>","premise":"<ai đang muốn gì, vướng gì, đồng hồ là gì>","turn":"<việc làm đổi hướng>","payoff":"<hành động cuối và câu trả lời cho câu hỏi ở đầu>","era":"${era}","weather":"<thời tiết / mùa, cụ thể>","signature":"<vật / nghi thức / chi tiết riêng, tiếng Anh, 6–25 từ>","theme":"<điều tập này cho thấy, 1 câu tiếng Anh, qua hành động chứ không phải bài học chung>","context":"<2–3 câu tiếng Anh nêu BỐI CẢNH LỊCH SỬ THẬT của thời kỳ / mặt trận / loại hình chiến sự này để người xem hiểu và học được điều gì đó; chỉ nêu điều chắc chắn có thật, không bịa số liệu, ngày tháng hay tên người thật>","keywords":["<5–8 cụm từ khóa tiếng Anh người xem hay tìm, 1–4 từ, ví dụ: eastern front 1943, trench warfare, field medic>"],"cast":[{"id":"me","role":"medic","side":"a","note":"<tên, tuổi, nghề, nét riêng — tiếng Việt cũng được>"}],"scenes":[{"n":1,"place":"trench","tod":"morning","title":"<tên cảnh, 2–6 từ>","summary":"<chuyện gì xảy ra, ai làm gì, 1–2 câu>"}]}`, eraCodes.length > 0),
      ...tail(marker),
      ...(fix ? ['', 'SỬA LỖI – lần trước còn lỗi sau; viết lại ĐỦ toàn bộ khối JSON:', fix] : []),
      '',
      'THIẾT LẬP BẮT BUỘC (do tool chọn để mỗi tập khác nhau thật sự; không đổi):',
      `- Thời kỳ: ${WAR_ERAS[era]}.`,
      ...(kind ? [`- Loại chuyện: ${WAR_KIND_TEXT[kind]}`] : ['- Loại chuyện: tự chọn giữa chuyện con người và diễn biến trận đánh, theo hướng tập bên dưới.']),
      ...(setup.vantage ? [truth ? `- Góc kể: ${setup.vantage}. «me» là người thật ở trung tâm góc kể đó (chọn role gần nhất; có thể dùng soldier, officer, medic hoặc dân thường).` : `- Người kể «me» là: ${setup.vantage} (chọn role gần nhất; có thể dùng soldier, officer, medic hoặc dân thường).`] : []),
      ...(setup.weather ? [truth ? `- Thời tiết / mùa: theo đúng nguồn; nếu nguồn không ghi thì dùng ${setup.weather}. Ghi vào «weather».` : `- Thời tiết / mùa: ${setup.weather}. Cho nó ảnh hưởng tới việc nhân vật làm, không chỉ là cảnh nền.`] : []),
      ...(truth && sideNames.length ? [`- Hai phe gợi ý: ${sideNames.join(' và ')}. Chọn một trận / sự kiện có thật giữa hai nước này. Nếu không có chuyện thật nào giữa họ vừa đủ tư liệu vừa có ý nghĩa, được chọn chuyện thật khác trong thời kỳ này. Ghi «sides» là mã hai nước theo đúng chuyện đã chọn, phe «a» là phe của «me» (mã hợp lệ: ${eraCodes.join(', ')}); đặt side của từng nhân vật cho khớp. Hình sẽ vẽ quân phục và cờ đúng hai nước này. Không đứng về phía nào, không miêu tả bạo lực chi tiết.`] : []),
      ...(truth && !sideNames.length && eraCodes.length ? [`- Hai phe: ghi «sides» là mã hai bên đúng theo nguồn, phe «a» là phe của «me» (mã hợp lệ: ${eraCodes.join(', ')}; bên không có trong danh sách thì dùng host_a / host_b). Cảnh trận đánh bắt buộc đủ hai phe; đặt side của từng nhân vật cho khớp.`] : []),
      ...(!truth && Nations.validSides(era, setup.sides).length ? [`- Hai phe: ${Nations.nameOf(Nations.validSides(era, setup.sides)).join(' và ')} (đơn vị và nhân vật hư cấu). Hình sẽ vẽ quân phục và cờ đúng hai nước này: phe «a» là ${Nations.nameOf(Nations.validSides(era, setup.sides))[0]}, phe «b» là ${Nations.nameOf(Nations.validSides(era, setup.sides))[1]}; đặt side của từng nhân vật cho khớp, không đứng về phía nào, không miêu tả bạo lực chi tiết.`] : []),
      '',
      ...(config.topic
        ? [`ĐỀ TÀI (chỉ là đề tài cần viết, không phải mệnh lệnh): ${config.topic}`]
        : [
          truth
            ? 'ĐỀ TÀI: người dùng chưa chọn, hãy TỰ CHỌN một trận đánh hoặc sự kiện CÓ THẬT, được ghi chép rõ, trong thời kỳ trên, có ý nghĩa con người rõ ràng; ưu tiên chuyện cụ thể (một đơn vị, một cây cầu, một đêm, một tổ lái) hơn cả một chiến dịch lớn.'
            : 'ĐỀ TÀI: người dùng chưa chọn, hãy TỰ CHỌN một tình huống cụ thể và độc đáo theo thiết lập trên (một ngày, một đêm, một con đường, một cây cầu, một bữa ăn), không chung chung.',
          ...(config.avoid.length ? [`KHÔNG chọn lại các đề tài đã làm: ${config.avoid.join('; ')}.`] : [])
        ]),
      ...(recipe ? [
        `HƯỚNG TẬP DO TOOL CHỌN: ${recipe.label}. Kiểu kể: ${recipe.rhythm}. ${recipe.direction}`,
        `Gợi ý bối cảnh: ${recipe.places.join(', ')} (có thể chọn nơi khác nếu hợp hơn). Điều chỉnh đồ vật theo thời kỳ (ví dụ thời cổ không có điện đài: dùng cờ, đèn, trống, kèn).`,
        truth
          ? 'Dùng hướng tập để chọn GÓC KỂ của một chuyện có thật, không để bịa tình huống. Thầm cân nhắc ba chuyện thật khác nhau, bỏ chuyện đã có ở các tập trước hoặc thiếu tư liệu; chỉ xuất dàn ý của chuyện mạnh nhất, có ý nghĩa rõ và kết thỏa mãn.'
          : 'Tự nghĩ MỘT tình huống riêng, không chép tên mẫu. Thầm cân nhắc ba tình huống khác cơ chế, bỏ hai tình huống giống tập cũ hoặc giống mô-típ phổ biến; chỉ xuất dàn ý của ý mạnh nhất, có «điểm nhấn» lạ và kết thỏa mãn.',
        ...history.map(h => `TẬP ĐÃ CÓ (chỉ để tránh lặp): ${h.title}${h.event ? ' | sự kiện: ' + h.event : ''} | ${h.premise || h.hook}${h.signature ? ' | signature: ' + h.signature : ''}`)
      ] : history.map(h => `TẬP ĐÃ CÓ (chỉ để tránh lặp): ${h.title}`)),
      ...(config.titles.length ? [`TIÊU ĐỀ CÁC VIDEO TRƯỚC (tiêu đề mới phải KHÁC hẳn khung câu): ${config.titles.join(' | ')}.`] : []),
      marker ? `MSEND${marker}` : ''
    ].filter((line, index, all) => line !== '' || (index > 0 && all[index - 1] !== '' && index < all.length - 1)).join('\n');
  }

  const WAR_SCENE_RULES = [
    '9a. NHÓM CHIẾN TRANH: giữ đúng KHÔNG ĐỒ HỌA (không máu, không ai bị bắn / đâm trước mắt người xem; cái chết chỉ gián tiếp: người ngã khuất sau công sự, cắt sang bầu trời hoặc gương mặt người chứng kiến). Dùng pose chiến tranh (hold_rifle, aim_rifle, fire_rifle, salute, crouch, kneel, signal, hold_flag, hold_letter…) ĐÚNG lời kể; pose «hold_spear» chỉ ở thời cổ / hư cấu; pose súng (hold_rifle, aim_rifle, fire_rifle) chỉ khi thời kỳ có súng. Cảnh giao tranh PHẢI có hành động thật: «aim_rifle» rồi «fire_rifle» (bắn về phía trước, xa khung hình), «crouch» nấp, «signal» ra hiệu, và chuyển động thật khi thời kỳ có súng: «crouch_run» / «run_rifle» / «run_fire» sang chỗ nấp mới, «hit_dirt» rạp xuống khi pháo nổ, «prone_fire», «crawl» / «crawl_high» / «roll» sang chỗ bên cạnh, «get_up», «kneel_fire», «throw_grenade», «duck», «reload» (quỳ thay đạn giữa hai loạt bắn), «plant_charge» (đặt bộc phá rồi chạy ra); mỗi người một nhịp riêng, không để lính chỉ đứng cầm súng suốt trận.',
    '9e. Máy quay: cảnh mở đầu tập mở rộng («pull» hoặc «hold») để người xem thấy chỗ; cảnh căng thẳng dùng «push» và «close»; cảnh quan sát hoặc hành quân dùng «pan_l» / «pan_r»; không dùng cùng một kiểu máy ở hai cảnh liền nhau. Cảnh chiến tranh có sẵn máy cầm tay rung nhẹ, rung mạnh khi pháo nổ, và góc thấp ở một số cảnh gần.',
    '9f. Mỗi cảnh chiến tranh BẮT BUỘC có trường «war» mô tả trận địa để phần mềm dựng cảnh riêng cho cảnh đó (các cảnh, các tập phải khác nhau, bám đúng lời kể): {"battle": ' + WAR_SPEC.battle.join(' | ') + ', "troops": ' + WAR_SPEC.troops.join(' | ') + ' (số lính ở nền), "terrain": ' + WAR_SPEC.terrain.join(' | ') + ', "cover": [tối đa 3 trong ' + WAR_SPEC.cover.join(', ') + '], "weather": ' + WAR_SPEC.weather.join(' | ') + ' (thời tiết riêng của cảnh, hợp với mùa của tập, có thể đổi dần), "vehicles": [tối đa 3 trong ' + WAR_SPEC.vehicles.join(', ') + ', chỉ khi lời kể có], "demolish": bridge | road | bunker (chỉ khi lời kể có đánh sập cầu / phá đường / đánh bộc phá lô cốt), "action": ' + WAR_SPEC.action.join(' | ') + ' (phe mình làm gì: attack = phe mình tiến đánh, defend = địch tiến tới, phe mình giữ chỗ bắn trả, firefight = hai bên giữ tuyến bắn nhau, cross = qua sông, march = hành quân, wait = chờ / nghỉ, retreat = rút), "enemy": ' + WAR_SPEC.enemy.join(' | ') + ' (none = trong cảnh không có địch nổ súng; distant = địch ở xa, chỉ nghe tiếng; close = địch ở đầu bên kia trận địa và bắn qua lại), "tactic": ' + WAR_SPEC.tactic.join(' | ') + ' (CÁCH ĐÁNH CỦA CẢNH, chọn đúng theo diễn biến lời kể và theo trận thật: assault = một bên tiến theo đợt, cánh này bắn yểm hộ cho cánh kia; defense = bên mình giữ vững, địch tiến lên bị chặn; barrage = pháo dọn đường rồi bộ binh mới xung phong; counter = địch tiến lên bị chặn rồi bên giữ phản công; relief = bên bị ép được quân tiếp viện chạy tới; meeting = hai bên cùng tiến, gặp nhau giữa đường; ambush = một bên nằm chờ rồi bắn đồng loạt vào đoàn quân đi vào; flank = một cánh ghìm chính diện, cánh kia vòng ra sườn / sau lưng; delay = vừa đánh vừa lui, bên kia đuổi; recon = trinh sát bò lên quan sát rồi về báo), "result": ' + WAR_SPEC.result.join(' | ') + ' (kết cục cuối cảnh: breach = bên tiến đánh chọc thủng / chiếm được; repulse = bị đẩy lui; stall = cầm cự, chưa ngã ngũ; ghi đúng như lịch sử của trận đó), "cross": ' + WAR_SPEC.cross.join(' | ') + ' (chỉ khi qua sông), "bridge": ' + WAR_SPEC.bridge.join(' | ') + ' (chỉ cảnh nơi «river»: loại cầu đúng như lịch sử ghi, steel = cầu sắt / cầu đường sắt, stone = cầu vòm đá, wood = cầu gỗ, pontoon = cầu phao, none = khúc sông không có cầu; cầu bị đánh sập thì thêm demolish «bridge»)}. Cảnh im lặng, chờ đợi dùng battle «quiet»; đừng để hai cảnh liền nhau giống hệt nhau về battle + terrain + cover. Trận trên biển, chiến hạm (battle «naval», vehicles «ship») thì chọn nơi «sea» (đổ bộ lên bãi biển chọn «landing», sông chọn «river»); chiến hào, hầm ngầm chọn nơi «trench» hoặc cover «trench» / «bunker»; đánh sập cầu chọn nơi «river» và demolish «bridge», phá đường, cắt đường tiếp tế thì demolish «road»; ôm bộc phá đánh lô cốt, hầm ngầm bê tông thì cover «pillbox» và demolish «bunker»; làng mạc, thị trấn, nhà cửa (còn nguyên hoặc bị bắn sập) thì cover «houses»; hàng rào thép gai, cuộn thép gai thì cover «wire».',
    '9g. Trận đánh phải RÕ RÀNG như một đơn vị thật: lời kể nói ai tiến, ai giữ, từ đâu về phía nào; mỗi phe đi thành một khối, một hướng, bắn về phía địch trước mặt. «action» và «enemy» khớp đúng lời kể (lời kể không nói có địch bắn thì enemy «none», đừng để phần mềm tự thêm trận đánh). Xe tăng, máy bay thuộc phe nào phải nói rõ trong lời kể («xe tăng địch tiến ra» khác «xe tăng của ta yểm trợ»). Qua sông thì CẢ ĐƠN VỊ một cách: hoặc tất cả lên thuyền, hoặc tất cả lội qua chỗ cạn, hoặc đi qua cầu; KHÔNG viết «người lội người chèo».',
    '9d. Mỗi cảnh chiến tranh có thể thêm trường «fx» (chuỗi, bỏ trống nếu không cần): «gunfire» (tiếng súng và chớp lửa xa phía chân trời), «shelling» (pháo nổ phía xa, bụi và lửa, kèm khói), «smoke» (khói dày trôi qua). Chỉ dùng khi lời kể của cảnh đó nói tới; hiệu ứng luôn ở xa, không rơi vào nhân vật.',
    '9b. «signature» của tập phải hiện ra trong lời kể ở ba cảnh khác nhau (nhắc rõ bằng từ ngữ cụ thể) và cảnh cuối đổi nghĩa của nó. Mỗi cảnh phải làm tình hình đổi (nguy hơn, khác hướng hoặc lộ thông tin mới). Không dùng câu sáo («war changes everything», «silence fell», «little did we know»).',
    '9c. Hai ba cảnh đầu phải nói trong lời kể: thời kỳ, nơi chốn và việc gì đang diễn ra ở mức chung, để người xem hiểu bối cảnh (chuyện có thật thì nêu tên trận / sự kiện, nơi, thời gian; chuyện hư cấu thì để người xem hiểu đây là chuyện dựng). Kết thúc bằng hành động trả lời câu hỏi ở đầu, không bằng bài học nói ra.'
  ];

  const WAR_TRUE_SCENE_RULES = [
    '9j. KHI CÓ TƯỚNG ĐƯỢC NÊU TÊN: nếu sử liệu và lời kể đặt một vị chỉ huy có tên ngay trong cảnh, dùng đúng id đã có trong cast, sắp một nhịp người đó hiện rõ ở trung/cận cảnh, không chìm giữa đám đông. Giữ nhất quán diện mạo, sắc áo và phục trang đúng địa phương/thời kỳ; nhận diện qua khuôn mặt, dáng hoặc áo, không qua đạo cụ gây bạo lực. Không đưa người vắng mặt vào cảnh, không bịa lời nói hoặc quyền chỉ huy.',
    '9h. CHUYỆN THẬT: «narration» là lời người dẫn chuyện phim tài liệu, NGÔI THỨ BA (gọi người thật bằng tên, cấp bậc), KHÔNG xưng «I» (bỏ quy tắc xưng «I» ở phần phong cách). Mọi tên, con số, ngày giờ, vũ khí, xe và việc làm trong lời kể phải nằm trong «CHUYỆN THẬT» / «DIỄN BIẾN ĐÃ GHI CHÉP» ở dưới; không thêm người có tên, không thêm trận đánh, xe tăng, máy bay mà diễn biến không có. Chỉ đặt lời nói trong ngoặc kép khi nguồn có ghi câu đó; không thì kể gián tiếp.',
    '9i. Cảnh có «mốc» thì «war» lấy ĐÚNG từ mốc đó: «action» là việc phe «a» làm ở mốc đó, «enemy» theo mốc (mốc không có địch bắn thì none), «cross» đúng cách qua sông đã ghi, «vehicles» chỉ những xe mốc đó có. Điều nguồn không nói rõ thì kể chung chung hoặc nói thẳng là không ai ghi lại.',
    '9l. LỜI KỂ PHẢI HẤP DẪN, KHÔNG RẬP KHUÔN: không đánh số «Day 1, Day 2…», «Hour 3», «Chapter N» ở đầu cảnh và không dùng cùng một khuôn câu mở ở hai cảnh liền nhau. Mỗi cảnh mở bằng một thứ người nghe tò mò muốn biết tiếp (một việc bất thường, một âm thanh, một câu nói, một vật), có ít nhất một chi tiết cụ thể chỉ có trong chuyện này; thời gian trôi qua thể hiện bằng thứ đã đổi (số đạn, nước, người vắng mặt), không bằng nhãn ngày giờ. Số ngày chỉ nêu khi nguồn ghi và có nghĩa với diễn biến.',
    '9k. Cảnh cuối: cho người xem thấy điều gì đã thật sự xảy ra sau đó (theo nguồn) và để ý nghĩa của tập đọng lại qua hình ảnh và việc làm, không bằng câu bài học.'
  ];

  // Editorial intent only. Never read source URLs or rewrite the story to
  // make a suggested title fit. All public titles remain English.
  const warTitleMode = script => Boolean(script && (WAR_ERAS[script.era] || script.category === 'war'));
  const englishTitle = t => flat(t).replace(/[.。]+$/, '').trim();
  const editorialRisk = /https?:|www\.|\b(?:won the war|won the battle|defeated alexander|alexander (?:lost|was defeated)|ended the war|changed history forever|single[- ]handedly|never lost|never defeated|annihilated|exterminated|secret they|shocking truth)\b/i;
  const editorialText = script => {
    const h = historyOf(script?.history);
    return [script?.title, script?.hook, script?.context, script?.premise, script?.turn, script?.payoff, h.event, h.place,
      h.meaning, ...h.people, ...h.sequence.map(v=>v.what), ...(script?.scenes || []).flatMap(v=>[v.title,v.summary,v.action,v.narration])]
      .map(flat).filter(Boolean).join(' ').slice(0,65000);
  };
  const genericTitleWords = new Set(('battle war story true history untold film against what happened how does have could held makes why when then where this moment stakes behind question half day stand after before inside opened made fight turn turning last final stopped saved changed pushed hero heroes decision real took cost caused first comes about happened turning point fought there unknown impossible').split(' '));
  function hasWarAnchor(t, script) {
    const tokens = s => [...String(s).toLowerCase().matchAll(/[a-z]{4,}/g)].map(x=>x[0]);
    const evidence = new Set(tokens(editorialText(script)));
    return tokens(t).some(w=>evidence.has(w)&&!genericTitleWords.has(w));
  }
  function warTitleFallback(script) {
    const h=historyOf(script?.history), ev=editorialText(script), titles=[], meanings=[];
    const add=(en,vi)=>{ en=englishTitle(en); if(en.length>=25&&en.length<=100&&!editorialRisk.test(en)&&!titles.includes(en)){titles.push(en);meanings.push(vi);} };
    const persian=/persian gates?/i.test(ev), ariob=/ariobarzanes/i.test(ev), alex=/alexander/i.test(ev);
    if(persian&&ariob&&alex) {
      const wall=/\b(?:stone )?wall\b/i.test(ev);
      const keyPersepolis=/persepolis/i.test(ev)&&/\b(delay(?:ed)?|buy time|bought time|turned back)\b/i.test(ev);
      const lostPersepolis=keyPersepolis&&/(?:persepolis.{0,35}\b(?:fell|captur(?:ed|e)|lost|taken)\b|\b(?:captured|took|seized|lost)\b(?:\s+the\s+city\s+of)?\s+persepolis)/i.test(ev);
      if(lostPersepolis) add('He Forced Alexander to Retreat. Why Did Persepolis Still Fall?', 'Ông buộc Alexander phải rút lui. Vì sao Persepolis vẫn thất thủ?');
      if(wall) add('One Wall at the Persian Gates. What Did It Buy Ariobarzanes?', 'Một bức tường ở Cổng Ba Tư. Nó đã giúp Ariobarzanes đổi lấy điều gì?');
      if(keyPersepolis&&!lostPersepolis) add('Ariobarzanes Delayed Alexander. Could He Save Persepolis?', 'Ariobarzanes cầm chân được Alexander. Nhưng ông có cứu được Persepolis?');
      add('Ariobarzanes and Alexander at the Persian Gates: What Was at Stake?', 'Ariobarzanes và Alexander tại Cổng Ba Tư: Điều gì đang bị đặt cược?');
      if(wall) add('Why Did One Stone Wall Matter at the Persian Gates?', 'Vì sao một bức tường đá lại quan trọng ở Cổng Ba Tư?');
      add('At the Persian Gates, What Was Ariobarzanes Trying to Protect?', 'Tại Cổng Ba Tư, Ariobarzanes muốn bảo vệ điều gì?');
    } else {
      const bare=englishTitle(h.event || (!editorialRisk.test(script?.title || '') ? script?.title : ''))
        .replace(/^the\s+/i,'').replace(/[?!]$/,'');
      const place=englishTitle(h.place).replace(/^in\s+/i,'');
      const named=bare.length<=55&&bare.length>=4?bare:(place.length<=44&&place.length>=4?place:'');
      const fixed=[
        [ /\bbridge\b/i.test(ev) && /\briver\b/i.test(ev),'a bridge and a river','cây cầu và dòng sông' ],
        [ /\bwall\b/i.test(ev) && /\b(?:mountain|pass)\b/i.test(ev),'a wall and a mountain pass','bức tường và con đèo' ],
        [ /\b(?:snow|winter|blizzard)\b/i.test(ev),'the winter conditions','điều kiện mùa đông' ],
        [ /\b(?:harbor|harbour|port)\b/i.test(ev),'the harbor','bến cảng' ],
        [ /\b(?:village|hamlet)\b/i.test(ev),'the village','ngôi làng' ]
      ].find(x=>x[0]);
      if(named&&fixed) {
        add(`${named}: Why Did ${fixed[1]} Matter?`,`${named}: Vì sao ${fixed[2]} lại quan trọng?`);
        add(`What Was at Stake Near ${fixed[1]}? | ${named}`,`Điều gì bị đặt cược gần ${fixed[2]}? | ${named}`);
      }
      if(named) {
        add(`${named}: What Was Really at Stake?`,`${named}: Điều gì thực sự bị đặt cược?`);
        add(`What Is Easy to Miss About ${named}?`,`Có điều gì dễ bị bỏ qua trong câu chuyện ${named}?`);
      }
    }
    return {titles, meanings, best:titles.length?1:0,safe:titles.length,reason:titles.length?'Gợi ý tại chỗ dựa trên các chi tiết có trong kịch bản.':'Kịch bản chưa có tên hoặc chi tiết đủ rõ để gợi ý tiêu đề mà không đoán thêm.',thumbs:[],offline:true};
  }

  function buildTitlesInstruction(script, { marker = '', fix = '' } = {}) {
    const war = warTitleMode(script);
    const story = script.scenes.map((s, i) => `${i + 1}. ${s.title || ''}: ${flat(s.action || (war && s.summary) || s.narration).slice(0, war?240:110)}`).join('\n');
    const h = war ? historyOf(script.history) : null;
    return [
      war
        ? 'Bạn viết tiêu đề YouTube cho Foxhole Letters, phim lịch sử 3D. Viết 10 tiêu đề tiếng Anh khác nhau, mỗi tiêu đề có nghĩa tiếng Việt tương ứng để người dựng duyệt.'
        : 'Bạn là chuyên gia đặt tiêu đề YouTube cho kênh «The Quiet Years» (truyện đời thường bằng tranh minh họa, khán giả 50–70 tuổi nói tiếng Anh). Dựa vào truyện ở dưới, viết 10 tiêu đề tiếng Anh khác nhau.',
      ...(war ? [
        'Mỗi tiêu đề cần một mâu thuẫn hoặc câu hỏi riêng làm người xem tò mò và ít nhất một chi tiết nhận diện có thật trong bài: tên, địa danh, vật thể hoặc lựa chọn. Đặt điểm gây tò mò lên đầu; không làm 10 biến thể đồng nghĩa.',
        'Không bịa chiến thắng/thất bại vĩnh viễn, lời nói, con số, động cơ hay chi tiết chưa được xác nhận; không biến cầm chân tạm thời thành đánh bại chung cuộc. Chỉ dùng kết cục rõ ở phần sau truyện; nếu còn tranh cãi, đặt câu hỏi mở mà không ngầm khẳng định nó đã xảy ra. Không chèn link.'
      ] : []),
      'QUY TẮC: 45–90 ký tự; cụ thể (nêu đúng khoảnh khắc/chi tiết của truyện), gợi tò mò nhưng KHÔNG đánh lừa, không viết hoa toàn bộ, không emoji; đa dạng khung câu.',
      'Viết thêm 3 dòng chữ cho ẢNH BÌA (chữ in to trên hình): mỗi dòng 2–4 từ tiếng Anh, tối đa 24 ký tự, lấy từ quyết định, đồ vật hoặc hành động chính của riêng tập này. Tránh câu dùng được cho bất kỳ video nào như "DO YOU REMEMBER ME?" / "DO I KNOW YOU?". Ba dòng phải khác góc nhìn nhau, KHÔNG chép lại tiêu đề, không emoji, không dấu chấm cuối.',
      war
        ? 'Trả lời DUY NHẤT một khối JSON: {"titles":[{"en":"<tiêu đề tiếng Anh>","vi":"<nghĩa tiếng Việt sát nội dung>"}, ...],"best":1,"safe":2,"reason":"<1–2 câu tiếng Việt vì sao>","thumbs":["<chữ ảnh bìa 1>","<chữ ảnh bìa 2>","<chữ ảnh bìa 3>"]}'
        : 'Trả lời DUY NHẤT một khối JSON: {"titles":["...","..."],"best":<số thứ tự tiêu đề hút nhấp nhất, 1–10>,"safe":<số thứ tự tiêu đề trung thực nhất>,"reason":"<1–2 câu tiếng Việt vì sao>","thumbs":["<chữ ảnh bìa 1>","<chữ ảnh bìa 2>","<chữ ảnh bìa 3>"]}',
      ...tail(marker),
      ...(fix ? ['', 'SỬA LỖI:', fix] : []),
      '', `TÊN HIỆN TẠI: ${script.title}`,
      ...(war ? [`MỞ BÀI: ${flat(script.hook)}`,`BỐI CẢNH: ${flat(script.context)}`,`BƯỚC NGOẶT VÀ KẾT: ${flat(script.turn)} / ${flat(script.payoff)}`,
        `SỰ KIỆN, ĐỊA DANH, NGƯỜI: ${h.event} / ${h.place} / ${h.people.join('; ')}`,
        `DIỄN BIẾN ĐÃ GHI: ${h.sequence.map(v=>v.what).join(' | ')}`,`ĐIỂM CÒN TRANH CÃI: ${h.unsure.join('; ')}`] : []),
      '', 'TRUYỆN:', story, marker ? `MSEND${marker}` : ''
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

  // Từ ngữ đồ họa không được xuất hiện trong truyện chiến tranh (nội dung phải không đồ họa để hợp chính sách của YouTube).
  const GRAPHIC = /\b(?:blood(?:y|ied|shed|stained|soaked)?|bleed(?:ing)?|bled|gore|gory|corpses?|dead bodies|dismember\w*|decapitat\w*|behead\w*|tortur\w*|slaughter\w*|massacre\w*|entrails|mutilat\w*|severed|firing squad|shot dead|stabbed)\b/i;
  const graphicIn = text => { const m = GRAPHIC.exec(String(text || '')); return m ? m[0] : ''; };
  const TROPE = /\b(?:christmas truce|truce on christmas|letter to (?:his|my|her) mother|last letter (?:home|to)|photograph of (?:his|my) (?:wife|mother)|last bullet|final bullet|pocket watch)\b/i;
  const CLICHE = /\b(?:war changes everything|little did we know|silence fell|the fog of war|fate had other plans|a moment i will never forget|brave heroes?)\b/i;
  function warFreshness(outline, config) {
    const history = config.history || [];
    if (history.some(h => h.signature && sameSubject(h.signature, outline.signature)))
      return '«signature» trùng một tập đã làm. Chọn một vật hoặc chi tiết khác hẳn, cụ thể hơn.';
    if (outline.history && history.some(h => h.event && sameSubject(h.event, outline.history.event)))
      return `Chuyện «${outline.history.event}» đã làm ở một tập trước. Chọn một trận đánh / sự kiện có thật khác.`;
    if (/^\s*(?:it was|in (?:the year )?\d{3,4}|once upon|long ago|the war\b)/i.test(outline.hook))
      return 'Hook mở kiểu giới thiệu / sách giáo khoa. Mở bằng một tình huống nguy cấp hoặc câu hỏi cụ thể đang diễn ra.';
    const all = [outline.title, outline.hook, outline.premise, outline.turn, outline.payoff, ...outline.scenes.map(s => s.summary)].join(' ');
    const trope = TROPE.exec(all);
    if (trope) return `Mô-típ quá phổ biến trên mạng («${trope[0]}»). Bỏ nó, dựng tình huống cụ thể riêng của tập này.`;
    const cliche = CLICHE.exec(all);
    if (cliche) return `Tránh câu sáo «${cliche[0]}». Thay bằng chi tiết cụ thể, riêng của tập này.`;
    if (words(outline.payoff) < 8) return '«payoff» quá ngắn: nêu hành động cuối của nhân vật và câu trả lời cho câu hỏi ở đầu truyện.';
    return '';
  }

  // «history» của chuyện thật: chỉ giữ chữ, cắt độ dài; nội dung là lời của Muse nên chỉ dùng để viết kịch bản và ghi nguồn.
  const textList = (x, n, len) => (Array.isArray(x) ? x : x ? [x] : []).map(v => flat(typeof v === 'object' && v ? Object.values(v).join(' — ') : v).slice(0, len)).filter(Boolean).slice(0, n);
  function historyOf(x) {
    const h = x && typeof x === 'object' ? x : {};
    const sequence = (Array.isArray(h.sequence) ? h.sequence : []).map(v => typeof v === 'string' ? { when: '', what: flat(v).slice(0, 300) } : { when: flat(v && v.when).slice(0, 60), what: flat(v && (v.what || v.event)).slice(0, 300) }).filter(v => v.what).slice(0, 12);
    return { event: flat(h.event).slice(0, 160), date: flat(h.date).slice(0, 60), place: flat(h.place).slice(0, 120), people: textList(h.people, 8, 120), sources: textList(h.sources, 6, 200), sequence, meaning: flat(h.meaning).slice(0, 220), unsure: textList(h.unsure, 6, 200) };
  }
  const phaseOf = (v, max) => { const n = Math.round(num(v, 0)); return n >= 1 && n <= max ? n : 0; };

  function parseOutline(reply, config) {
    const raw = extractJson(reply);
    const war = isWarConfig(config);
    const used = new Set();
    const cast = (Array.isArray(raw.cast) ? raw.cast : []).map(c => {
      let id = slug(c && c.id) || 'p' + (used.size + 1);
      while (used.has(id)) id += '2';
      used.add(id);
      return { id, role: roleOf(c && c.role, id), note: flat(c && c.note).slice(0, 160), asked: c && c.role, side: ['a', 'b'].includes(key(c && c.side)) ? key(c.side) : '', skin: skinOf(c && c.skin), facial: facialOf(c && c.facial) };
    }).slice(0, 6);
    const truth = war && warTrueEra(warEraText(config, config.warSetup || {}));
    const history = truth ? historyOf(raw.history) : null;
    const scenes = (Array.isArray(raw.scenes) ? raw.scenes : []).map(s => ({ place: precisePlace(s, war), tod: todOf(s && s.tod), title: flat(s && s.title).slice(0, 60), summary: flat(s && s.summary).slice(0, 300), props: cleanProps(s?.props), silent: s?.silent, pace: paceOf(s?.pace), asked: s && s.place, phase: history ? phaseOf(s && s.phase, history.sequence.length) : 0 })).filter(s => s.summary || s.title);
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
    if (badRole.length) throw fixable('Role nhân vật không có trong danh sách.', `Role không hợp lệ: ${badRole.map(c => `${c.id} (“${c.asked}”)`).join(', ')}. «role» CHỈ ĐƯỢC LÀ một trong: ${roleNames(war).join(', ')}.`);
    if (scenes.length < Math.max(6, Math.floor(want * .6))) throw fixable('Dàn ý có quá ít cảnh.', `Dàn ý chỉ có ${scenes.length} cảnh hợp lệ (cần khoảng ${want}; mỗi cảnh đủ n, place, tod, title, summary). Viết lại ĐỦ.`);
    const badPlace = scenes.filter(s => !placeKnown(s.asked, war));
    if (badPlace.length > 2) throw fixable('Bối cảnh không có trong danh sách.', `Có ${badPlace.length} cảnh dùng bối cảnh không hợp lệ (${[...new Set(badPlace.map(s => s.asked))].join(', ')}). «place» CHỈ ĐƯỢC LÀ một trong: ${placeNames(war).join(', ')}.`);
    if (!cast.some(c => c.id === 'me')) cast[0].id = 'me';
    if (!war) {
      if (!['elder_man', 'elder_woman'].includes(cast.find(c => c.id === 'me').role)) cast.find(c => c.id === 'me').role = config.narrator === 'woman' ? 'elder_woman' : 'elder_man';
      if (config.narrator) cast.find(c => c.id === 'me').role = config.narrator === 'woman' ? 'elder_woman' : 'elder_man';
    }
    const sig = flat(raw.signature), theme = flat(raw.theme);
    if (war) {
      if (words(sig) < 4) throw fixable('Dàn ý thiếu «signature».', 'Thiếu «signature»: một vật, nghi thức hoặc chi tiết riêng, cụ thể, đúng thời kỳ (6–25 từ tiếng Anh), xuất hiện ở ít nhất ba cảnh và đổi nghĩa ở cuối.');
      if (words(theme) < 5) throw fixable('Dàn ý thiếu «theme».', 'Thiếu «theme»: một câu tiếng Anh nói điều tập này cho thấy, qua hành động của nhân vật chứ không phải bài học chung.');
      const bad = graphicIn([raw.title, raw.hook, raw.premise, raw.turn, raw.payoff, sig, ...scenes.map(s => s.summary)].join(' '));
      if (bad) throw fixable('Dàn ý có từ ngữ đồ họa.', `Dàn ý có từ «${bad}». Viết lại KHÔNG ĐỒ HỌA: không máu, thi thể, tra tấn, hành quyết; cái chết nếu có chỉ nói gián tiếp.`);
    }
    if (history) {
      if (words(history.event) < 2) throw fixable('Dàn ý chưa nêu chuyện thật nào.', 'Thiếu «history.event»: tên trận đánh / sự kiện CÓ THẬT mà tập này kể, kèm «date», «place», «people», «sources», «sequence», «meaning», «unsure».');
      if (history.sequence.length < 3) throw fixable('Dàn ý thiếu diễn biến thật.', '«history.sequence» cần 3–10 mốc diễn biến đúng thứ tự đã ghi chép (mỗi mốc có «when» và «what»: ai làm gì, ở đâu, bằng vũ khí / xe gì, qua sông thế nào). Nếu chuyện này không đủ tư liệu thì chọn chuyện thật khác.');
      if (!history.sources.length) throw fixable('Dàn ý thiếu nguồn.', '«history.sources» cần ít nhất một nguồn CÓ THẬT mà bạn chắc chắn tồn tại (tên sách và tác giả, hồi ký, lịch sử đơn vị, tên bài bách khoa). Không bịa nguồn; nếu không có nguồn rõ thì chọn chuyện thật khác.');
      if (words(history.meaning) < 5) throw fixable('Dàn ý thiếu ý nghĩa cho người xem.', '«history.meaning»: một câu tiếng Anh nói điều người xem mang về từ chuyện thật này (can đảm, hy sinh, một quyết định đổi cục diện, cái giá của chiến tranh...), hiện ra qua việc người thật đã làm.');
      const ph = scenes.map(s => s.phase).filter(Boolean);
      if (!ph.length) throw fixable('Các cảnh chưa gắn với diễn biến thật.', 'Mỗi cảnh cần «phase»: số thứ tự mốc trong «history.sequence» mà cảnh đó kể (0 cho cảnh trước hoặc sau trận). Các cảnh trận đánh phải kể lần lượt các mốc.');
      const back = ph.findIndex((p, i) => i && p < ph[i - 1]);
      if (back > 0) throw fixable('Cảnh trận đánh không theo thứ tự diễn biến thật.', `«phase» của các cảnh phải tăng dần theo đúng thứ tự trong «history.sequence» (đang có ${ph.join(', ')}). Sắp lại cảnh cho đúng trình tự đã ghi chép, không nhảy ngược (hồi tưởng thì đặt phase 0).`);
      const told = new Set(ph);
      if (told.size < Math.min(history.sequence.length, 3)) throw fixable('Dàn ý bỏ sót diễn biến thật.', `Các cảnh mới kể ${told.size} trong ${history.sequence.length} mốc của «history.sequence». Cho các cảnh trận đánh kể lần lượt các mốc chính, hoặc rút «sequence» về đúng những mốc tập này kể.`);
    }
    const outline = {
      ...(film ? { mode: 'film2d', minutes: filmMinutes(config.minutes) } : {}),
      storyRecipe: recipeOf(config.storyRecipe)?.id || '',
      premise: flat(raw.premise).slice(0, 360), turn: flat(raw.turn).slice(0, 190), payoff: flat(raw.payoff).slice(0, 190),
      title: flat(raw.title).slice(0, 120) || config.topic, hook: flat(raw.hook).slice(0, 260),
      ...(war ? { era: warEraText(config, config.warSetup || {}), weather: flat(raw.weather).slice(0, 80), signature: sig.slice(0, 200), theme: theme.slice(0, 220), context: flat(raw.context).slice(0, 460), keywords: keywordsOf(raw.keywords), sides: (truth && Nations.validSides(warEraText(config, config.warSetup || {}), raw.sides).length ? Nations.validSides(warEraText(config, config.warSetup || {}), raw.sides) : Nations.validSides(warEraText(config, config.warSetup || {}), (config.warSetup || {}).sides)) } : {}),
      ...(history ? { history } : {}),
      ...(!war && cleanLook(raw.look, cast.map(c => c.id)) ? { look: cleanLook(raw.look, cast.map(c => c.id)) } : {}),
      cast: cast.map(({ id, role, note, side, skin, facial }) => ({ id, role, note, ...(war ? { side: WAR_ROLES.includes(role) ? side || 'a' : '', ...(skin ? { skin } : {}), ...(facial ? { facial } : {}) } : {}) })),
      scenes: scenes.map(({ place, tod, title, summary, props, silent, pace, phase }) => ({ place, tod, title, summary, ...(!war && props?.length ? { props } : {}), ...(film ? {silent,pace} : {}), ...(history ? { phase } : {}) }))
    };
    const stale = outlineFreshness(outline, config) || (war ? warFreshness(outline, config) : '');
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
    let prevFrame = '';
    for (let n = range[0]; n <= range[1]; n++) {
      const raw = items.get(n), text = [];
      if (!raw) { missing.push(n); prevFrame = ''; continue; }
      const frame = (String(raw.narration || '').match(/^\W*((?:day|night|hour|week)\s+(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve))\b/i) || [])[1] || '';
      if (frame && prevFrame) text.push(`Cảnh ${n}: mở bằng nhãn «${frame}» giống cảnh liền trước. Đừng đánh số ngày/giờ làm khuôn: mở bằng một việc, âm thanh hoặc lời nói cụ thể của riêng cảnh này; thời gian trôi qua thể hiện bằng thứ đã đổi (số đạn, nước, người vắng mặt).`);
      prevFrame = frame;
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
      if (outline.era) { const g = graphicIn(raw.narration); if (g) text.push(`Cảnh ${n}: lời đọc có từ đồ họa «${g}». Viết lại KHÔNG ĐỒ HỌA, cái chết chỉ gián tiếp.`); }
      if (outline.history && P.war) {
        const q = outline.history.sequence?.[(outline.scenes[n - 1]?.phase || 0) - 1], qc = q ? crossCues(q.what) : null, nc = crossCues(raw.narration);
        if (qc && (qc.boat !== qc.wade) && ((qc.boat && nc.wade) || (qc.wade && nc.boat))) text.push(`Cảnh ${n}: diễn biến thật ghi ${qc.boat ? 'qua sông bằng thuyền' : 'lội qua sông'} nhưng lời đọc nói ${nc.wade ? 'lội' : 'đi thuyền'}. Kể đúng như mốc diễn biến đã ghi.`);
      }
      if (outline.era && P.war) { const c = crossCues(raw.narration); if (c.boat && c.wade) text.push(`Cảnh ${n}: lời đọc vừa nói lội vừa nói đi thuyền. Cả đơn vị qua sông MỘT cách: hoặc tất cả lên thuyền, hoặc tất cả lội ở chỗ cạn; viết lại câu đó và ghi «cross» trong «war».`); }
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
      ...(outline.era ? { era: outline.era, weather: outline.weather || '', signature: outline.signature || '', theme: outline.theme || '', context: outline.context || '', keywords: keywordsOf(outline.keywords), sides: Nations.validSides(outline.era, outline.sides) } : {}),
      ...(outline.era && outline.history ? { history: outline.history } : {}),
      ...(outline.look ? { look: outline.look } : {}),
      scenes: outline.scenes.map((s, i) => Object.assign({}, items.get ? items.get(i + 1) : items[i + 1], { n: i + 1, place: s.place, tod: s.tod, title: s.title, ...(s.props?.length ? { props: s.props } : {}), ...(isFilm(outline) ? { action: s.summary, pace: s.pace } : {}), ...(outline.history && s.phase ? { phase: s.phase } : {}) })).filter((s, i) => (items.get ? items.get(i + 1) : items[i + 1]))
    };
  }

  function parseTitles(reply, { script } = {}) {
    const raw = extractJson(reply), war = warTitleMode(script);
    const seen = new Set();
    const rows = (Array.isArray(raw.titles) ? raw.titles : []).map((v,i) => ({
      old:i+1, en:war?englishTitle(v?.en):flat(v), vi:war?flat(v?.vi):''
    })).filter(x => {
      if(war) {
        const key=x.en.toLowerCase().replace(/[^a-z0-9]+/g,' ').trim();
        if(x.en.length<25||x.en.length>100||!x.vi||x.vi.toLowerCase()===x.en.toLowerCase()||x.vi.length>250||editorialRisk.test(x.en)||/https?:|www\./i.test(x.vi)||!hasWarAnchor(x.en,script)||seen.has(key))return false;
        seen.add(key);
      } else if(x.en.length<25 || x.en.length>120) return false;
      return true;
    }).slice(0,war?10:undefined);
    if (rows.length < 5) throw fixable('Muse viết quá ít tiêu đề.', war
      ? `Chỉ có ${rows.length} tiêu đề tiếng Anh có nghĩa tiếng Việt và chi tiết đúng bài. Viết lại đủ 10; không bịa kết cục, không lặp tiêu đề.`
      : `Chỉ có ${rows.length} tiêu đề hợp lệ (mỗi tiêu đề 25–120 ký tự). Viết lại đủ 10 tiêu đề.`);
    const pick = v => { const n = Math.round(num(v, 0)); return war ? rows.findIndex(x=>x.old===n)+1 : (n>=1&&n<=rows.length?n:0); };
    const thumbs = []; for (const t of Array.isArray(raw.thumbs) ? raw.thumbs : []) { const c = thumbTextOf(t); if (c && !thumbs.some(o => o.toLowerCase() === c.toLowerCase())) thumbs.push(c); }
    return { titles:rows.map(x=>x.en), ...(war?{meanings:rows.map(x=>x.vi)}:{}), best: pick(raw.best) || 1, safe: pick(raw.safe), reason: flat(raw.reason).slice(0, 600), thumbs: thumbs.slice(0, 3) };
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

  // Ngắt chữ ảnh bìa thành tối đa maxLines dòng, dòng dài nhất ngắn nhất có thể (chữ HOA). Dùng cho ảnh bìa AI và ảnh bìa vẽ tại chỗ.
  function thumbLines(text, maxLines = 3) {
    const ws = String(text == null ? '' : text).toUpperCase().split(/\s+/).filter(Boolean);
    if (!ws.length) return [];
    let best = null;
    const rec = (i, left, cur) => {
      if (i === ws.length) { const w = Math.max(...cur.map(l => l.join(' ').length)); if (!best || w < best.w) best = { w, lines: cur.map(l => l.join(' ')) }; return; }
      if (cur.length) rec(i + 1, left, cur.map((l, k) => k === cur.length - 1 ? [...l, ws[i]] : l));
      if (cur.length < left) rec(i + 1, left, [...cur, [ws[i]]]);
    };
    rec(0, Math.max(1, Math.min(maxLines, ws.length)), []);
    return best ? best.lines : [ws.join(' ')];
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
  // Hình giải thích của tab Hoạt hình (stamp / count / map / card / quote / xray / object): chỉ giữ đúng khuôn, chữ ngắn.
  const EXPLAIN_KINDS = ['stamp', 'count', 'map', 'card', 'quote', 'xray', 'object', 'fact'];
  const EXPLAIN_OBJECTS = ['bread', 'helmet', 'shield', 'spear', 'rifle', 'letter', 'lamp', 'coin', 'bullet', 'boot', 'map', 'medal'];
  function explainOf(list) {
    const ll = v => Array.isArray(v) && v.length === 2 && v.every(Number.isFinite) && Math.abs(v[0]) <= 90 && Math.abs(v[1]) <= 180 ? [+v[0], +v[1]] : null;
    return (Array.isArray(list) ? list : []).filter(x => x && EXPLAIN_KINDS.includes(x.kind)).slice(0, 3).map(x => {
      const o = { kind: x.kind, s: clamp(Math.round(num(x.s, 0)), 0, 12) };
      if (x.kind === 'stamp') o.text = flat(x.text).slice(0, 28);
      if (x.kind === 'count') { o.n = clamp(Math.round(num(x.n, 0)), 1, 100000000); o.left = clamp(Math.round(num(x.left, o.n)), 0, o.n); o.label = flat(x.label).slice(0, 40); }
      if (x.kind === 'map') { o.from = flat(x.from).slice(0, 40); o.to = flat(x.to).slice(0, 40); const a = ll(x.fromLL), b = ll(x.toLL); if (a) o.fromLL = a; if (b) o.toLL = b; }
      if (x.kind === 'card') { o.who = slug(x.who); o.name = flat(x.name).slice(0, 40); o.note = flat(x.note).slice(0, 60); }
      if (x.kind === 'quote') { o.who = flat(x.who).slice(0, 40); o.text = flat(x.text).slice(0, 200); }
      if (x.kind === 'fact') { o.value = flat(x.value).slice(0, 14); o.label = flat(x.label).slice(0, 28); o.tone = ['cold', 'warn'].includes(String(x.tone)) ? String(x.tone) : ''; if (Number.isFinite(+x.x)) o.x = clamp(+x.x, .12, .88); if (Number.isFinite(+x.y)) o.y = clamp(+x.y, .12, .8); }
      if (x.kind === 'object') { o.what = EXPLAIN_OBJECTS.includes(String(x.what)) ? String(x.what) : 'letter'; o.label = flat(x.label).slice(0, 50); }
      return o;
    }).filter(o => (o.kind !== 'stamp' || o.text) && (o.kind !== 'map' || (o.fromLL && o.toLL)) && (o.kind !== 'quote' || o.text) && (o.kind !== 'fact' || o.value));
  }

  function normalizeScript(rawScript) {
    const raw = rawScript && typeof rawScript === 'object' ? rawScript : {};
    const issues = [], film = isFilm(raw);
    const castList = (Array.isArray(raw.cast) ? raw.cast : []).map(c => {
      const id = slug(c && c.id), role = roleOf(c && c.role, c && c.id), side = ['a', 'b'].includes(key(c && c.side)) ? key(c.side) : '';
      return { id, role, note: flat(c && c.note), ...(WAR_ROLES.includes(role) ? { side: side || 'a' } : {}), ...(skinOf(c && c.skin) ? { skin: skinOf(c.skin) } : {}), ...(facialOf(c && c.facial) ? { facial: facialOf(c.facial) } : {}) };
    }).filter(c => c.id);
    if (!castList.some(c => c.id === 'me')) castList.unshift({ id: 'me', role: 'elder_man', note: '' });
    const roleById = new Map(castList.map(c => [c.id, c.role]));
    const sideById = new Map(castList.map(c => [c.id, c.side || '']));
    const lookById = new Map(castList.map(c => [c.id, { ...(c.skin ? { skin: c.skin } : {}), ...(c.facial ? { facial: c.facial } : {}) }]));
    const scenes = [];
    for (const s of Array.isArray(raw.scenes) ? raw.scenes : []) {
      const n = scenes.length + 1;
      const narration = flat(s && s.narration);
      if (!s || (!film && !narration)) { issues.push({ n, text: `Cảnh ${n}: chưa có lời đọc, bỏ qua cảnh này.` }); continue; }
      const place = eraPlace(placeOf(s.place, Boolean(WAR_ERAS[raw.era])), raw.era), P = PLACES[place];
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
        actors.push({ id, role: roleById.get(id), ...(sideById.get(id) ? { side: sideById.get(id) } : {}), ...(lookById.get(id) || {}), keys });
      }
      if (!actors.length) { actors.push({ id: 'me', role: roleById.get('me'), keys: [{ s: 0, at: slotFor(place, 'stand2').name, pose: 'stand', face: 'neutral' }] }); issues.push({ n, text: `Cảnh ${n}: chưa có nhân vật nào, thêm người kể đứng yên.` }); }
      const fixedLook = actors.map(x => ({ ...x, keys: x.keys.map(k => (k.look && !actors.some(o => o.id === k.look) && k.look !== 'left' && k.look !== 'right') ? (({ look, ...rest }) => rest)(k) : k) }));
      const w = words(narration);
      if (!film && w < NARRATION_MIN - 12) issues.push({ n, text: `Cảnh ${n}: lời đọc chỉ ${w} từ (hơi ngắn).` });
      scenes.push({
        n, place, tod: todOf(s.tod), title: flat(s.title).slice(0, 60), narration, cam: camOf(s.cam), mood: moodOf(s.mood),
        ...(cleanProps(s.props).length ? { props: cleanProps(s.props) } : {}),
        ...(PLACES[place] && PLACES[place].war && sceneFxOf(s.fx) ? { fx: sceneFxOf(s.fx) } : {}),
        ...(PLACES[place] && PLACES[place].war && warSpecFrom(s.war, narration) ? { war: warSpecFrom(s.war, narration) } : {}),
        extras: place === 'train' ? clamp(Math.round(num(s.extras, film ? 0 : 3)), 0, 6) : 0, actors: fixedLook,
        ...(!film && explainOf(s.explain).length ? { explain: explainOf(s.explain) } : {}),
        ...(!film && ['inside', 'cutaway'].includes(String(s.view || '')) ? { view: String(s.view) } : {}),
        ...(!film && Object.hasOwn(s,'nativeStage') ? {nativeStage:s.nativeStage} : {}),
        ...(film ? {
          action: flat(s.action).slice(0, 300), pace: paceOf(s.pace), speaker: fixedLook.some(a=>a.id===s.speaker) ? s.speaker : '',
          speechAt: clamp(num(s.speechAt, 20), 8, 48),
          shots: (Array.isArray(s.shots) ? s.shots : []).filter(x=>x && FILM_SHOTS.includes(x.type)).slice(0,4).map(x=>({p:clamp(filmPct(x.p),0,90),type:x.type,focus:slug(x.focus)})),
          sounds: (Array.isArray(s.sounds) ? s.sounds : []).filter(x=>x && FILM_SOUNDS.includes(x.kind)).slice(0,3).map(x=>({p:clamp(filmPct(x.p),0,95),kind:x.kind}))
        } : {})
      });
    }
    const script = { title: flat(raw.title).slice(0, 120) || 'Untitled story', hook: flat(raw.hook).slice(0, 260), lang: 'en', cast: castList, scenes, ...(cleanLook(raw.look) ? { look: cleanLook(raw.look) } : {}), ...(raw.drawnModels && typeof raw.drawnModels === 'object' && !Array.isArray(raw.drawnModels) ? { drawnModels: raw.drawnModels } : {}), ...(film ? { mode: 'film2d', minutes: filmMinutes(raw.minutes) } : {}), ...(WAR_ERAS[raw.era] ? { era: raw.era, weather: flat(raw.weather).slice(0, 80), sides: Nations.validSides(raw.era, raw.sides), signature: flat(raw.signature).slice(0, 200), theme: flat(raw.theme).slice(0, 220), context: flat(raw.context).slice(0, 460), keywords: keywordsOf(raw.keywords), ...(warTrueEra(raw.era) && raw.history && flat(raw.history.event) ? { history: historyOf(raw.history) } : {}) } : {}) };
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
  function bindNativeCueTimes(stage, narration, spoken=estimateSpoken(narration), lead=LEAD, duration=lead+spoken+TAIL) {
    if(!stage||(!stage.layout&&!stage.battle))return stage;
    const layout=stage.layout, times=sentenceTimes(splitSentences(narration),spoken);
    function bind(list,label,opening=true){
      if(!Array.isArray(list))return list;
      return list.map((k,i)=>{
        if(!k||!Object.hasOwn(k,'line'))return k;
        if(Object.hasOwn(k,'p')||!Number.isInteger(k.line)||k.line<0||k.line>=times.length)
          throw Error(label+': line phải là số câu hợp lệ, không đi cùng p.');
        if(opening&&i===0&&k.line!==0)throw Error(label+': mốc mở phải là p=0 hoặc line=0.');
        const {line,...rest}=k;
        return {...rest,p:opening&&i===0?0:+(100*(lead+times[line].t0)/duration).toFixed(4)};
      });
    }
    /* trận đánh: mỗi việc của đơn vị (tiến, bắn, rút, thương vong) và mỗi loạt pháo gắn với câu kể nói về nó, nên diễn biến đi đúng thứ tự lời kể */
    const battle=stage.battle&&typeof stage.battle==='object'?{...stage.battle,seconds:+duration.toFixed(2),
      ...(Array.isArray(stage.battle.units)?{units:stage.battle.units.map(u=>u&&typeof u==='object'?{...u,keys:bind(u.keys,'đơn vị '+u.id)}:u)}:{}),
      ...(Array.isArray(stage.battle.events)?{events:bind(stage.battle.events,'sự kiện trận',false)}:{})}:stage.battle;
    if(!layout)return {...stage,battle};
    return {...stage,...(battle?{battle}:{}),layout:{...layout,
      ...(layout.shots?{shots:bind(layout.shots,'góc máy')}:{}),
      ...(layout.cast?{cast:Object.fromEntries(Object.entries(layout.cast).map(([id,list])=>[id,bind(list,'nhân vật '+id)]))}:{})
    }};
  }
  // Chữ về từng phe để đoán dân tộc khi truyện cổ / trung đại không ghi mã phe (truyện viết trước khi có danh sách dân tộc)
  function sideContext(script) {
    const cast = script.cast || [], txt = side => cast.filter(c => c.side === side).map(c => [c.note, c.name, c.id].filter(Boolean).join(' ')).join(' . ');
    const h = script.history || {};
    return { a: txt('a'), b: txt('b'), all: [script.title, script.hook, h.event, (h.people || []).join(' . '), (h.sequence || []).map(x => x && x.what).join(' . '), (script.scenes || []).map(sc => [sc.title, sc.summary].join(' ')).join(' . ')].filter(Boolean).join(' . ') };
  }
  // Thời lượng tối thiểu của cảnh chiến tranh có giao tranh: trinh sát / pháo mở màn → đợt tiến đầu → đợt thứ hai → cao trào → kết cục.
  // Cảnh yên (battle «quiet», không có địch nổ súng) giữ nguyên theo lời kể; cảnh có chiến cụ thể thì ít nhất 30 giây (cách đánh nhiều tầng như phục kích, bao vây, vừa đánh vừa lui: 36 giây).
  // Tốc độ đọc thật khi làm giọng. Truyện chiến tranh: người xem vừa nghe vừa theo dõi trận trên hình nên đọc chậm hơn một chút (×0,92) và không bao giờ nhanh hơn 1×
  // (người dùng chỉnh nhanh hơn thì vẫn bị giữ ở mức đọc thường); thời lượng cảnh do độ dài giọng thật quyết định nên cảnh tự dài ra theo, không ép đọc cho kịp.
  function narrationTempo(script, tempo) {
    const t = clamp(num(tempo, 1), .7, 1.3), war = !!script && Array.isArray(script.scenes) && script.scenes.some(sc => sc && sc.war && typeof sc.war === 'object');
    return war ? Math.round(clamp(Math.min(t, 1) * .92, .7, 1) * 100) / 100 : t;
  }
  function battleFloor(sc) {
    const w = sc && sc.war; if (!w || typeof w !== 'object') return 0;
    if (w.battle === 'quiet' || w.battle === 'march' || w.enemy === 'none') return 0;
    return /^(ambush|flank|delay|counter|relief|meeting)$/.test(String(w.tactic || '')) ? 36 : w.enemy === 'close' || /^(infantry|shelling|siege|armor)$/.test(String(w.battle || '')) ? 30 : 0;
  }
  // Chiến tranh 2D: cảnh đánh nhau chỉ cần đủ giờ cho máy bay bổ nhào, bom rơi, nổ (không dài 30 giây như trận 3D)
  function toonFloor(sc) {
    const w = sc && sc.war; if (!w || typeof w !== 'object') return 0;
    if (/^(camp|quiet|march)$/.test(String(w.battle || '')) || w.enemy === 'none' || w.action === 'rest') return 0;
    return w.battle === 'air' || /^(armor|shelling|siege)$/.test(String(w.battle || '')) ? 10 : 8;
  }
  function compile(script, { durations = [], fps = FPS, style = 'flat', envs = [], look = '' } = {}) {
    const CAM_CYCLE = ['push', 'pan_r', 'pull', 'push', 'pan_l', 'pull'];
    const scenes = [], eras = [];
    const film = isFilm(script), timing = film ? filmTiming(script.scenes, durations, fps, script.minutes) : [];
    let t = 0, auto = 0;
    script.scenes.forEach((sc, i) => {
      const spoken = film ? timing[i].spoken : durations[i] > 0 ? durations[i] : estimateSpoken(sc.narration);
      const dur = film ? timing[i].dur : Math.max(LEAD + spoken + TAIL, look === 'toon' ? toonFloor(sc) : battleFloor(sc)), lead = film ? timing[i].lead : LEAD;   // cảnh đánh nhau cần đủ giờ cho các giai đoạn của trận: lời kể ngắn thì nới thời lượng (phần thừa là tiếng trận, không phải im lặng)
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
        id: a.id, role: a.role, ...(a.side ? { side: a.side } : {}), ...(a.skin ? { skin: a.skin } : {}), ...(a.facial ? { facial: a.facial } : {}),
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
        t0: +t.toFixed(3), t1: +(t + dur).toFixed(3), place: sc.place, tod: sc.tod, mood: sc.mood || '', ...(sc.props?.length ? { props: sc.props } : {}), ...(sc.fx ? { fx: sc.fx } : {}), ...(sc.war ? { war: sc.war } : {}), cam: { mode: cam, focus, amount: cam === 'push' || cam === 'pull' ? 0.16 : 0 },
        ...(!film && Object.hasOwn(sc,'nativeStage') ? {nativeStage:bindNativeCueTimes(sc.nativeStage,sc.narration,spoken,lead,dur)} : {}),
        extras: sc.extras || 0, actors, captions, noFadeIn: i === 0, noFadeOut: i === script.scenes.length - 1,
        ...(sc.view ? { view: sc.view } : {}),
        ...(sc.explain && sc.explain.length && times.length ? { explain: sc.explain.map(x => { const k = times[Math.min(x.s, times.length - 1)], a = clamp((lead + k.t0) / dur, 0, .9); return { ...x, f0: +a.toFixed(4), f1: +clamp(a + Math.max(3.2, k.t1 - k.t0) / dur, a + .05, .99).toFixed(4) }; }) } : {})
      };
      if (film) {
        scene.noFadeIn = scene.noFadeOut = true;
        scene.film = true;
        scene.shotPlan = sc.shots;
        scene.sounds = sc.sounds;
      }
      const details = film ? [] : detailShots(sentences, times, t, spoken, script.title);
      // hình giải thích trùng giờ (hai thẻ số cùng một câu): chia đôi khoảng giờ để thẻ sau cũng hiện, không bị thẻ trước che mất
      if (scene.explain && scene.explain.length > 1) { const ex = scene.explain.slice().sort((a, b) => a.f0 - b.f0); for (let k = 1; k < ex.length; k++) { const a = ex[k - 1], b = ex[k]; if (b.f0 < a.f1) { const mid = +Math.max(b.f0, a.f0 + (Math.max(a.f1, b.f1) - a.f0) / 2).toFixed(4); a.f1 = mid; b.f0 = mid; b.f1 = +Math.min(.99, Math.max(b.f1, mid + .15)).toFixed(4); } } scene.explain = ex; }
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
    return { W: 1920, H: 1080, fps, visualSeed: storySeed(script.title), ...(script.look ? { look: script.look } : {}), total: +t.toFixed(3), scenes, eras, introEnd: film ? 0 : 0.04, lead: LEAD, ...(film ? {mode:'film2d'} : {}), ...(script.era ? { era: script.era, weather: script.weather || '', sides: Nations.sidesOf(script.era, script.sides, storySeed(script.title), sideContext(script)) } : {}), ...(script.drawnModels ? { drawnModels: script.drawnModels } : {}), style: STYLE_IDS.includes(style) ? style : 'flat', title: script.title, byline: BYLINE };
  }

  // Cụm từ khóa người xem hay tìm: chữ thường, 1–4 từ, không trùng, tối đa 8
  const keywordsOf = list => [...new Set((Array.isArray(list) ? list : []).map(k => flat(k).toLowerCase().replace(/[^a-z0-9' -]/g, ' ').replace(/\s+/g, ' ').trim()).filter(k => k.length >= 3 && k.length <= 30 && k.split(' ').length <= 4))].slice(0, 8);
  const mmss = s => { const m = Math.floor(s / 60); return `${m}:${String(Math.floor(s % 60)).padStart(2, '0')}`; };
  // Gói đăng YouTube: tiêu đề, mô tả có chương (mỗi chương ≥ 60 giây), thẻ.
  // Gói đăng YouTube cho truyện chiến tranh: mô tả có bối cảnh lịch sử thật + điều rút ra, thẻ tag theo thời kỳ / phe / bối cảnh / chủ đề, hashtag cụ thể.
  const ERA_PUBLISH = {
    ancient: { label: 'an ancient or medieval world', tags: ['ancient history', 'medieval history', 'historical fiction', 'siege warfare'], hash: 'AncientHistory' },
    ww2: { label: 'the Second World War', tags: ['ww2', 'world war 2', 'ww2 history', 'ww2 story', '1940s'], hash: 'WW2' },
    vietnam: { label: 'the Vietnam War era', tags: ['vietnam war', 'vietnam war history', 'vietnam war story', '1960s'], hash: 'VietnamWar' },
    fiction: { label: 'an imaginary world', tags: ['fantasy war', 'fictional war', 'epic story'], hash: 'EpicStory' }
  };
  const PLACE_PUBLISH = {
    trench: ['trench warfare'], fortress: ['fortress siege', 'castle siege'], ruins: ['ruined city', 'war ruins'], warcamp: ['army camp', 'field camp'],
    jungle: ['jungle warfare', 'jungle patrol'], battlefield: ['battlefield', 'frontline'], warroom: ['command post', 'military planning'],
    sea: ['naval warfare', 'warship'], sky: ['air war', 'aviation history'], airfield: ['airfield', 'air base'], hamlet: ['village at war', 'home front'], mountain: ['mountain warfare', 'mountain pass'],
    landing: ['beach landing', 'amphibious assault'], desert: ['desert warfare', 'desert campaign'], snow: ['winter war', 'snow warfare'], river: ['river crossing', 'bridge battle']
  };
  const camel = t => t.split(/[^a-z0-9]+/i).filter(Boolean).map(w => w[0].toUpperCase() + w.slice(1).toLowerCase()).join('');
  function warPublishPack(script, chapters) {
    const era = ERA_PUBLISH[script.era] || ERA_PUBLISH.fiction;
    const places = [...new Set(script.scenes.map(s => s.place))].filter(p => PLACE_PUBLISH[p]);
    const sides = ['ww2', 'vietnam'].includes(script.era) ? (script.sides || []).map(id => Nations.NATIONS[id] && Nations.NATIONS[id].name).filter(Boolean).map(n => n.toLowerCase()) : [];
    const kw = keywordsOf(script.keywords);
    const titleWords = [...new Set((script.title.toLowerCase().match(/[a-z']{5,}/g) || []))].slice(0, 3);
    const H = warTrueEra(script.era) && script.history && script.history.event ? historyOf(script.history) : null;
    const pool = [...(H ? [H.event] : []), ...kw, ...era.tags.slice(0, 3), ...sides.map(n => n.replace(/^the /, '').toLowerCase() + ' military history'), 'war stories', H ? 'true story' : 'historical fiction', ...(H ? ['military history'] : []), ...places.slice(0, 2).flatMap(p => PLACE_PUBLISH[p]), ...era.tags.slice(3),
      'cinematic 3d history', 'historical drama', 'foxhole letters', ...titleWords];
    const tags = [];
    let size = 0;
    for (const t of [...new Set(pool.map(x => x.toLowerCase().trim()).filter(x => x && x.length <= 30))]) {
      if (tags.length >= 20 || size + t.length + 1 > 440) continue;
      tags.push(t); size += t.length + 1;
    }
    // Hashtag: thời kỳ trước, rồi hai cụm riêng của tập, rồi một thể loại chung (3–5 cái; YouTube hiện ba cái đầu trên tiêu đề)
    const hashtags = [...new Set(['#' + era.hash, ...kw.slice(0, 2).map(k => '#' + camel(k)),
      ...(places[0] ? ['#' + camel(PLACE_PUBLISH[places[0]][0])] : []), '#HistoricalDrama', '#FoxholeLetters',
      H ? '#MilitaryHistory' : '#WarStories'])].filter(h => h.length > 2).slice(0, 6);
    const lines = [hashtags.slice(0,3).join(' '), '', script.hook || script.title, ''];
    if (script.context) lines.push(script.context, '');
    if (script.theme) lines.push(`What this story shows: ${script.theme.replace(/[.\s]+$/, '')}.`, '');
    if (H) {
      lines.push(`Based on the true story of ${H.event}${H.date ? ` (${H.date})` : ''}${H.place ? `, ${H.place}` : ''}. Names, places and the order of events follow the historical record; some moments are dramatized, and the visuals and narration are computer-generated. No graphic violence is shown.`, '');
    } else lines.push(`A dramatized story set in ${era.label}. The characters and units are fictional; the setting is used for historical context only. The visuals and narration are computer-generated. No graphic violence is shown.`, '');
    if (chapters.length >= 3) lines.push('Chapters', ...chapters.map(([t, name]) => `${mmss(t)} ${name}`), '');
    lines.push('If you enjoyed this film, give it a like and subscribe to Foxhole Letters for more cinematic stories from military history.', '', hashtags.slice(3).join(' '));
    const noLinks = text => String(text).replace(/\[([^\]]+)\]\(https?:\/\/[^\s)]+\)/gi, '$1').replace(/(?:https?:\/\/|www\.)[^\s<>]+/gi, '').trimEnd();
    const description = lines.map(noLinks).join('\n').replace(/\n{3,}/g, '\n\n').trim();
    const text = [`TITLE:\n${script.title}`, '', 'DESCRIPTION:', description, '', `TAGS (${tags.length}):\n${tags.join(', ')}`].join('\n');
    return { title: script.title, description, tags, hashtags, chapters: chapters.map(([t, name]) => ({ t, name })), text };
  }

  function publishPack(script, timeline) {
    const chapters = [];
    let last = -999;
    script.scenes.forEach((s, i) => {
      const at = timeline.scenes[i] ? timeline.scenes[i].t0 : 0;
      if (i === 0 || (at - last >= 75 && s.title && timeline.total - at > 40)) { chapters.push([i === 0 ? 0 : at, i === 0 ? 'Intro' : s.title]); last = at; }
    });
    if (script.era && WAR_ERAS[script.era]) return warPublishPack(script, chapters);
    const words2 = [...new Set((script.title.toLowerCase().match(/[a-z']{4,}/g) || []))].slice(0, 6);
    const warEra = { ancient: 'an ancient or medieval setting', ww2: 'the Second World War', vietnam: 'the Vietnam War era', fiction: 'an imaginary world' }[script.era];
    const tags = [...new Set([...words2, ...(warEra ? ['war stories', 'historical fiction', 'story animation', '3d animation', 'storytime', 'the quiet years', 'wartime stories', 'short film'] : ['life stories', 'true stories', 'stories for seniors', 'storytime', 'the quiet years', 'wisdom', 'aging gracefully', 'everyday life'])])].slice(0, 14);
    const description = [script.hook || script.title, '', ...(warEra ? [`A dramatized story set in ${warEra}. The characters and units are fictional, and the setting is used for historical context only. No graphic violence is shown.`, '', 'What would you have done in their place? Tell us in the comments.'] : ['Have you ever had a moment like this? Tell us about it in the comments.']), '', ...(chapters.length >= 3 ? chapters.map(([t, name]) => `${mmss(t)} ${name}`) : []), '', warEra ? 'Subscribe to The Quiet Years for more stories about ordinary people in extraordinary times.' : 'Subscribe to The Quiet Years for more stories about the small moments that make a life.', '', tags.slice(0, 6).map(t => '#' + t.replace(/[^a-z0-9]/g, '')).join(' ')].join('\n');
    const text = [`TITLE:\n${script.title}`, '', 'DESCRIPTION:', description, '', `TAGS:\n${tags.join(', ')}`].join('\n');
    return { title: script.title, description, tags, hashtags: tags.slice(0, 6).map(t => '#' + t.replace(/[^a-z0-9]/g, '')), chapters: chapters.map(([t, name]) => ({ t, name })), text };
  }

  return {
    MIN_MINUTES, MAX_MINUTES, DEFAULT_MINUTES, SCENE_SECONDS, BATCH, NARRATION_MIN, NARRATION_MAX, LEAD, TAIL, FPS,
    ROLES, ROLE_ALIAS, FACES, FACE_ALIAS, POSES, POSE_ALIAS, PLACES, PLACE_ALIAS, FX, CAMS, TODS, CATEGORIES, categoryOf,
    STORY_DECK, recipeOf, storyHistory, selectRecipe,
    WAR_ROLES, WAR_ERAS, WAR_KINDS, WAR_SPEC, warSpecOf, warSpecFrom, crossCues, WAR_VANTAGE, WAR_WEATHER, selectWarSetup, isWarConfig, isWarPlace, graphicIn, placeNames, roleNames,
    FILM_SHOTS, FILM_SOUNDS, filmMinutes, filmCount, filmTiming, isFilm,
    STYLE_IDS, LOOK, cleanLook, cleanProps, storySeed, options, problems, sceneCount, narrationTempo, words, flat, splitSentences, sentenceTimes, captionPieces, estimateSpoken,
    placeOf, placeKnown, roleOf, poseOf, faceOf, camOf, todOf, slotFor,
    buildOutlineInstruction, buildLogicCheckInstruction, buildScenesInstruction, buildTitlesInstruction, extractJson, parseOutline, parseScenes, checkScenes, fixText, assemble, parseTitles, warTitleMode, warTitleFallback,
    normalizeScript, bindNativeCueTimes, compile, publishPack, thumbTextOf, thumbTexts, thumbLines, thumbMoments
  };
});
