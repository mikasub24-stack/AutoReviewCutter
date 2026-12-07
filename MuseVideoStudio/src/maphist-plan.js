/* Tab «Bản đồ lịch sử»: kịch bản (JSON) → dòng thời gian của video bản đồ hoạt hình.
   File này thuần tính toán (không đụng Electron / canvas): kiểm tra và chuẩn hóa kịch bản, tra vùng lãnh thổ trong dữ liệu bản đồ,
   chọn góc nhìn, chia thời gian theo lời đọc, và cho biết ở giây t video đang ở cảnh nào / camera ở đâu.
   Lời đọc và chữ trên video luôn bằng TIẾNG ANH (video làm cho khán giả nước ngoài); chỉ lời nhắc gửi Muse và thông báo cho người dùng bằng tiếng Việt. */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('./maphist-geo.js'));
  else root.maphistPlan = factory(root.maphistGeo);
})(typeof window !== 'undefined' ? window : globalThis, function (Geo) {
  'use strict';
  const W = 1920, H = 1080, CY = 505;                    // điểm neo camera trên màn hình (chừa chỗ cho đồng hồ năm + địa cầu ở trên, thẻ lời đọc ở dưới)
  const FIT_W = 1560, FIT_H = 640;                       // vùng nhìn thấy dành cho lãnh thổ
  // Hai khung hình: ngang 16:9 (YouTube) và dọc 9:16 (Shorts, TikTok, Reels). CY = điểm neo camera, FIT_* = vùng dành cho lãnh thổ.
  const LAYOUTS = { '16:9': { W, H, CY, FIT_W, FIT_H }, '9:16': { W: 1080, H: 1920, CY: 930, FIT_W: 940, FIT_H: 1060 } };
  const layoutOf = aspect => LAYOUTS[aspect] || LAYOUTS['16:9'];
  const INTRO = 3.2, OUTRO = 4.2, TAIL = 1.0, LEAD = 0.7, MIN_ERA = 8.5, WORDS_PER_SECOND = 2.55;
  const ERA_SECONDS = 16;                                // mỗi giai đoạn dài trung bình ~16 giây
  const MIN_MINUTES = 1, MAX_MINUTES = 15, DEFAULT_MINUTES = 8;
  const LENGTHS = [6, 8, 15];                            // độ dài người dùng được chọn trên giao diện (phút)
  const MAX_ERAS = 64;
  // Nhóm chủ đề: người dùng chọn nhóm, Muse tự chọn đề tài trong nhóm (ask = lời dặn gửi Muse). Đồng bộ với tools/maphist-categories.json (có test).
  const CATEGORIES = [
    {
      "id": "country",
      "label": "Lịch sử một nước",
      "desc": "Cả hành trình của một quốc gia, từ thuở lập quốc đến nay",
      "ask": "LỊCH SỬ MỘT QUỐC GIA: một quốc gia hiện nay có lịch sử dài và nhiều bước ngoặt (từ thuở lập quốc, các triều đại, ngoại xâm đến hiện đại); kể cả hành trình đó",
      "topics": [
        "History of Vietnam",
        "History of China",
        "History of Japan",
        "History of Korea",
        "History of India",
        "History of Thailand",
        "History of Indonesia",
        "History of Egypt",
        "History of Mexico",
        "History of Turkey",
        "History of Iran",
        "History of Ethiopia"
      ]
    },
    {
      "id": "empire",
      "label": "Đế chế",
      "desc": "Từ lúc hình thành, lên đỉnh cao đến lúc suy tàn",
      "ask": "MỘT ĐẾ CHẾ nổi tiếng (ví dụ Mông Cổ, Ottoman, Anh, Ba Tư, Tây Ban Nha, Byzantine, Nga, Mughal, Aztec, Inca…), kể từ lúc hình thành, mở rộng tới đỉnh cao rồi suy tàn",
      "topics": [
        "The Mongol Empire",
        "The Ottoman Empire",
        "The British Empire",
        "The Persian Empire",
        "The Spanish Empire",
        "The Byzantine Empire",
        "The Russian Empire",
        "Napoleon's French Empire",
        "The Holy Roman Empire",
        "The Mughal Empire",
        "The Aztec Empire",
        "The Inca Empire",
        "The Khmer Empire",
        "Alexander the Great's Empire"
      ]
    },
    {
      "id": "dynasty",
      "label": "Triều đại",
      "desc": "Các triều đại thay nhau cai trị một vùng đất",
      "ask": "MỘT TRIỀU ĐẠI nổi tiếng (ví dụ Hán, Đường, Tống, Minh, Thanh, Nguyễn, Lý – Trần…), từ lúc lập triều đến khi sụp đổ",
      "topics": [
        "The Han Dynasty",
        "The Tang Dynasty",
        "The Song Dynasty",
        "The Ming Dynasty",
        "The Qing Dynasty",
        "The Nguyen Dynasty",
        "The Ly and Tran Dynasties"
      ]
    },
    {
      "id": "war",
      "label": "Chiến tranh",
      "desc": "Những cuộc chiến làm biên giới đổi hình",
      "ask": "MỘT CUỘC CHIẾN hoặc chuỗi chiến tranh lớn làm biên giới thay đổi (ví dụ Thế chiến I, Thế chiến II, Chiến tranh Lạnh, Thập tự chinh, chiến tranh Punic, Chiến tranh Trăm năm…)",
      "topics": [
        "World War I",
        "World War II",
        "The Cold War",
        "The Crusades",
        "Carthage and the Punic Wars",
        "The Hundred Years' War",
        "The Napoleonic Wars",
        "The Vietnam War"
      ]
    },
    {
      "id": "explore",
      "label": "Khám phá và thương mại",
      "desc": "Hải trình, đường tơ lụa, những chuyến đi vòng quanh thế giới",
      "ask": "MỘT THỜI KỲ KHÁM PHÁ HOẶC THƯƠNG MẠI lớn (ví dụ Thời đại Khám phá, Con đường Tơ lụa, người Viking, buôn bán gia vị, các chuyến đi của Trịnh Hòa), có nhiều hải trình và đường đi trên bản đồ",
      "topics": [
        "The Age of Exploration",
        "The Silk Road",
        "The Viking Age",
        "The Spice Trade",
        "Zheng He's Voyages",
        "The Atlantic Slave Trade"
      ]
    },
    {
      "id": "ancient",
      "label": "Văn minh cổ đại",
      "desc": "Ai Cập, Hy Lạp, La Mã, Lưỡng Hà…",
      "ask": "MỘT NỀN VĂN MINH CỔ ĐẠI (ví dụ Ai Cập, Hy Lạp, La Mã, Lưỡng Hà, Ấn Độ cổ, Maya…), từ khởi nguồn đến lúc tàn lụi hoặc hòa vào văn minh khác",
      "topics": [
        "Ancient Egypt",
        "Rise and Fall of Rome",
        "Ancient Greece",
        "Mesopotamia",
        "The Indus Valley Civilization",
        "The Maya Civilization",
        "Carthage"
      ]
    },
    {
      "id": "independence",
      "label": "Độc lập và cách mạng",
      "desc": "Giành độc lập, lật đổ chế độ cũ, lập quốc gia mới",
      "ask": "MỘT CUỘC GIÀNH ĐỘC LẬP HOẶC CÁCH MẠNG lớn (ví dụ Indonesia, Ấn Độ, Việt Nam, châu Phi, nước Mỹ, nước Pháp, sự sụp đổ của Liên Xô…), từ chế độ cũ đến quốc gia mới",
      "topics": [
        "Indonesia's Road to Independence",
        "India's Road to Independence",
        "The American Revolution",
        "The French Revolution",
        "The Decolonization of Africa",
        "The Fall of the Soviet Union"
      ]
    }
  ];
  const categoryOf = id => CATEGORIES.find(c => c.id === id) || null;
  // Dạng chủ đề quyết định cách kể (lời dặn gửi Muse) và kiểu ảnh bìa: trùng id nhóm chủ đề. Chọn nhóm thì lấy nhóm đó; gõ chủ đề tay thì đoán từ chữ.
  const KINDS = ['country', 'empire', 'dynasty', 'war', 'explore', 'ancient', 'independence'];
  function inferKind(text) {
    const t = String(text || '').normalize('NFC').toLowerCase();
    if (/independence|revolution|liberation|decoloni[sz]ation|road to freedom|độc lập|cách mạng|giải phóng/.test(t)) return 'independence';
    if (/\b(wars?|battles?|invasions?|sieges?|crusades?|conquests?|campaigns?)\b|chiến tranh|thế chiến|xâm lược|trận /.test(t)) return 'war';
    if (/\bempires?\b|đế chế|đế quốc/.test(t)) return 'empire';
    if (/dynast|triều đại|vương triều/.test(t)) return 'dynasty';
    if (/explor|age of discovery|silk road|trade route|voyage|navigat|thám hiểm|thương mại|con đường tơ/.test(t)) return 'explore';
    if (/ancient|civili[sz]ation|bronze age|mesopotamia|cổ đại|văn minh/.test(t)) return 'ancient';
    return 'country';
  }
  // config: { category, topic, title }; script thô: { kind, title }.
  const kindOf = c => {
    const given = c && KINDS.includes(String(c.kind || '')) ? String(c.kind) : '';
    if (['migration','conflict','trade','borders','city','empire'].includes(c?.storyMode)) return ({migration:'explore',conflict:'war',trade:'explore',borders:'country',city:'country',empire:'empire'})[c.storyMode];
    if (given) return given;
    const guess = inferKind([c && c.topic, c && c.title].filter(Boolean).join(' '));   // không đọc phụ đề: «A thousand years of independence» không làm lịch sử một nước thành video độc lập
    // Chữ trong đề tài nói rõ dạng (chiến tranh, độc lập…) thì theo chữ; chung chung thì theo nhóm người dùng đã chọn.
    return guess !== 'country' ? guess : (c && KINDS.includes(String(c.category || '')) ? String(c.category) : 'country');
  };
  // Lời dặn riêng theo dạng chủ đề: không cho video chiến tranh kể cả trăm năm, video độc lập có hai phe, v.v.
  const OUTLINE_GUIDE = {
    war: 'DẠNG VIDEO – CHIẾN TRANH: chỉ kể MỘT cuộc chiến (hoặc một chiến dịch lớn), KHÔNG kể lịch sử cả quốc gia và TUYỆT ĐỐI không kéo dài hàng trăm năm. Thời gian phủ từ ngay trước chiến tranh (nguyên nhân, liên minh) đến hệ quả ngay sau (hiệp ước, biên giới mới), thường vài năm đến vài thập kỷ. Giai đoạn đầu: bối cảnh và các phe; các giai đoạn giữa: từng chiến dịch / mặt trận / bước ngoặt (năm có thể cách nhau vài tháng); giai đoạn cuối: kết cục và bản đồ sau chiến tranh. Tiêu đề phải nói đúng cuộc chiến, không hứa «lịch sử hàng trăm năm».',
    independence: 'DẠNG VIDEO – ĐỘC LẬP / CÁCH MẠNG: kể từ thời bị đô hộ hoặc chế độ cũ, qua các phong trào và cuộc đấu tranh, tới ngày giành độc lập và hệ quả ngay sau. Hai thế lực chính: bên đô hộ và bên giành độc lập; lãnh thổ độc lập chỉ được tô màu khi đã giành được.',
    explore: 'DẠNG VIDEO – KHÁM PHÁ / THƯƠNG MẠI: trọng tâm là các HÀNH TRÌNH và tuyến đường; mỗi giai đoạn nên gắn với một chuyến đi, một cảng hay một tuyến thương mại làm bản đồ đổi hình.',
    empire: 'DẠNG VIDEO – ĐẾ CHẾ: hình thành → mở rộng → đỉnh cao (lãnh thổ lớn nhất) → suy tàn hoặc sụp đổ. Giữ nhất quán tên đế chế để thấy lãnh thổ lớn lên rồi thu hẹp.',
    dynasty: 'DẠNG VIDEO – TRIỀU ĐẠI: lập triều → thịnh trị → rối loạn → diệt vong; mỗi giai đoạn nêu vua hoặc biến cố làm đổi hình bản đồ.',
    ancient: 'DẠNG VIDEO – VĂN MINH CỔ ĐẠI: nguồn gốc → các công trình và thành tựu lớn → suy tàn; nhấn vào dòng sông, thành phố và công trình đặc trưng.',
    country: ''
  };
  const ERAS_GUIDE = {
    war: 'DẠNG VIDEO – CHIẾN TRANH: mỗi PHE (liên minh) là MỘT thế lực với màu riêng, hai phe chính phải có màu tương phản (ví dụ xanh dương và đỏ); "regions" là các nước thuộc phe đó đang giữ hoặc chiếm ở giai đoạn đó, và chỉ cần tô vùng quan trọng. markers ưu tiên type "battle"; scene ưu tiên "battle"; icon "swords" cho giai đoạn giao tranh; mood: phe đang tiến "angry" hoặc "proud", phe đang lùi "shock" hoặc "sad". regions của mỗi phe: CHỈ các nước / vùng nằm ở khu vực chiến sự (cùng châu lục, gần nơi đánh nhau); KHÔNG ghi thuộc địa hay lãnh thổ hải ngoại ở xa chiến trường (ví dụ cuộc chiến ở Hà Lan thì không ghi Indonesia, Suriname, Ấn Độ…) trừ khi chính giai đoạn đó diễn ra trận đánh ở đó, vì bản đồ phải zoom vào chiến trường chứ không ra cả thế giới. scene: chỉ dùng battle, court, market, voyage (hải chiến) hoặc none; KHÔNG dùng build, arrival, volcano (đó là cảnh kim tự tháp, đảo nhiệt đới, núi lửa); cuộc vây hãm / thành bị hạ = battle. population: luôn 0.',
    independence: 'DẠNG VIDEO – ĐỘC LẬP: có hai thế lực rõ ràng (bên đô hộ màu đậm, bên đấu tranh màu sáng); mood bên đấu tranh: "sad" hoặc "angry" lúc bị đô hộ, "proud" khi giành độc lập; icon "flag" cho ngày độc lập.',
    explore: 'DẠNG VIDEO – KHÁM PHÁ: dùng "routes" (ship:true) cho mỗi hành trình, markers type "ship" hoặc "city"; scene "voyage", "arrival" hoặc "market".',
    empire: 'DẠNG VIDEO – ĐẾ CHẾ: MỘT thế lực chính là đế chế, giữ nguyên tên và màu ở mọi giai đoạn; "regions" liệt kê ĐẦY ĐỦ mọi vùng đế chế đang nắm ở giai đoạn đó (đỉnh cao nhiều nhất, lúc hình thành và lúc sụp đổ ít) — camera đứng yên nên người xem phải THẤY lãnh thổ lớn lên rồi thu lại. Thế lực khác chỉ thêm khi giao tranh. icon "crown" khi lập quốc, "swords" khi chinh phục, "flag" khi đạt đỉnh; scene battle / court / market; population = số dân cả đế chế.',
    dynasty: 'DẠNG VIDEO – TRIỀU ĐẠI: MỘT thế lực là triều đại (giữ tên + màu), mỗi giai đoạn gắn một vị vua hoặc biến cố làm đổi hình bản đồ; markers type "capital" cho kinh đô (đổi kinh đô nếu có); icon "crown" (lên ngôi) / "scroll" (cải cách, luật) / "swords" (loạn lạc); scene ưu tiên "court"; mood: "proud" lúc thịnh, "tired" hoặc "sad" lúc suy.',
    ancient: 'DẠNG VIDEO – VĂN MINH CỔ ĐẠI: realms là vùng quanh dòng sông / đồng bằng của nền văn minh (nhỏ, tập trung); markers type "temple", "city" hoặc "capital" cho công trình và đô thị lớn; icon "castle" / "scroll" / "crown"; scene "build" (xây công trình), "market", "court" hoặc "volcano" nếu có thiên tai; population ước tính nếu có.',
    country: ''
  };
  const MOODS = ['happy', 'proud', 'tired', 'angry', 'sad', 'calm', 'shock'];   // shock: mặt choáng (do bản vẽ tự suy ra khi thế lực mất đất; kịch bản cũng có thể viết)
  const FLAGS = ['solid', 'h', 'v', 'disc', 'cross'];
  const HISTORY_LOOKS = {plain:'Trung tính', draped:'Áo vải choàng', longrobe:'Áo dài và khăn đội', fitted:'Áo khoác ôm và mũ', civilian:'Áo khoác, quần và túi vải'};
  const BANNER_PATTERNS = {solid:1,h:2,v:2,disc:2,cross:2,saltire:2,star:2,quartered:2};
  // Map colors are editorial; historical banners are separate and never inferred from them.
  function historyBanner(raw, year) {
    if (!raw || !Object.hasOwn(BANNER_PATTERNS,raw.pattern)) return null;
    const bound = v => /^-?\d{1,5}$/.test(String(v ?? '').trim()) ? Number(v) : null;
    const from = bound(raw.from), through = bound(raw.through), source = flat(raw.source).slice(0,180);
    if (!source || from == null || through == null || year < from || year > through) return null;
    const colors = (Array.isArray(raw.colors)?raw.colors:[]).slice(0,3).map(c=>hex(c,''));
    if (colors.length < BANNER_PATTERNS[raw.pattern] || colors.some(c=>!c) || (colors.length>1 && new Set(colors).size<2)) return null;
    return { pattern:raw.pattern, colors, from, through, source };
  }
  function historyLook(raw) {
    const b = Object.hasOwn(HISTORY_LOOKS,raw?.body) ? raw.body : 'plain';
    const cast = ['family','residents','delegates'].includes(raw?.cast) ? raw.cast : 'residents';
    return {body:b,cast};
  }
  const MIGRATION_TRANSPORTS={land:'Đường bộ · đoàn người',sea:'Đường biển · tàu/thuyền',rail:'Đường sắt · tàu hỏa',unknown:'Chưa rõ phương tiện'};
  const MIGRATION_CARRIES={none:'Không có hành lý minh họa',bundle:'Tay nải',basket:'Giỏ đan',case:'Va-li'};
  const MIGRATION_HEADWEAR={auto:'Theo mẫu áo',none:'Không đội',cloth:'Khăn vải',cap:'Mũ vải',brim:'Mũ vành'};
  function peopleOf(raw,year) {
    if(!raw || typeof raw!=='object')return null;
    const on=(v,map,fallback)=>Object.hasOwn(map,v)?v:fallback;
    const group=flat(raw.group).slice(0,48), context=flat(raw.context).slice(0,96);
    const bound=v=>v==null || v==='' ? null : /^-?\d{1,5}$/.test(String(v).trim()) ? Number(v) : NaN;
    const from=bound(raw.from), through=bound(raw.through);
    const valid=!!context && !Number.isNaN(from) && !Number.isNaN(through) && (from==null||year>=from) && (through==null||year<=through);
    if(!group && !valid)return null;
    return {group,context:valid?context:'',from:valid?from:null,through:valid?through:null,
      body:valid?on(raw.body,HISTORY_LOOKS,'plain'):'plain',headwear:valid?on(raw.headwear,MIGRATION_HEADWEAR,'auto'):'auto',
      carry:valid?on(raw.carry,MIGRATION_CARRIES,'none'):'none',cast:historyLook(raw).cast};
  }
  function migrationRoute(raw,year) {
    if(!raw||typeof raw!=='object'||!Array.isArray(raw.points))return null;
    const coord=v=>((typeof v==='number' || typeof v==='string'&&v.trim())&&Number.isFinite(Number(v)))?Number(v):null;
    const points=[];
    for(const point of raw.points.slice(0,12)){
      if(!Array.isArray(point)||point.length!==2)return null;
      const [x,y]=point.map(coord);
      if(x==null||y==null||Math.abs(x)>180||Math.abs(y)>85)return null;
      const old=points.at(-1);
      if(!old||Math.hypot(x-old[0],y-old[1])>1e-6)points.push([x,y]);
    }
    if(points.length<2 || points.some((p,i)=>i>0&&Math.abs(p[0]-points[i-1][0])>180))return null;
    const transport=Object.hasOwn(MIGRATION_TRANSPORTS,raw.transport)?raw.transport:
      [false,'false'].includes(raw.ship)?'land':[true,'true'].includes(raw.ship)?'sea':'unknown';
    const from=flat(raw.from).slice(0,36),to=flat(raw.to).slice(0,36), people=peopleOf(raw.people,year);
    return {points,transport,ship:transport==='sea',cart:transport==='land'&&raw.cart===true,settled:raw.settled===true,
      label:flat(raw.label).slice(0,42),from,to,cue:flat(raw.cue).slice(0,120),people};
  }
  const MIGRATION_BEATS = ['departure','obstacle','transfer','arrival','settlement'];
  function migrationStory(raw,narration) {
    if(!raw || !MIGRATION_BEATS.includes(raw.phase))return null;
    const cue=flat(raw.cue).slice(0,120);
    if(cue.length<5 || !narration.toLocaleLowerCase().includes(cue.toLocaleLowerCase()))return null;
    return {phase:raw.phase,cue};
  }
  function migrationBeatAt(era,local) {
    if(!era)return null;
    const legs=era.migrationLegs||[], r=legs.filter(p=>local>=p.at-.34).at(-1);
    const scripted=era.migrationStory;
    if(!r && !scripted)return null;
    const progress=r?clamp((local-r.at)/r.dur,0,1):0;
    const active=scripted && local>=scripted.at && local<scripted.at+scripted.dur;
    const phase=active?scripted.phase:!r?'':progress<.13?'departure':progress<.985?'travel':r.settled?'settlement':'arrival';
    return !r&&!phase?null:{route:r||null,progress,phase,cue:active?scripted.cue:''};
  }
  function migrationLegs(era){
    if(!era.routes.length)return [];
    const voice=era.narration.toLocaleLowerCase(), reserve=.75, count=era.routes.length;
    const slot=Math.min(7.2,Math.max(1.9,(era.dur-1.50)/count)), gap=.22;
    let end=.7;
    return era.routes.map((r,i)=>{
      const q=r.cue|| (era.proof?.index===i&&era.proof.action==='route'?era.proof.cue:'') || r.from;
      const idx=q.length>=3?voice.indexOf(q.toLocaleLowerCase()):-1;
      const want=idx>=0?LEAD+era.voice*idx/Math.max(1,voice.length):(i?end+gap:1.3);
      const dur=slot-gap, latest=era.dur-reserve-slot*(count-i)+gap;
      const at=clamp(want,Math.max(.7,i?end+gap:.7),Math.max(i?end+gap:.7,latest));
      end=at+dur;
      return {...r,at,dur,index:i};
    });
  }
  const THEMES = ['cartoon', 'classic', 'docu'];   // kiểu hình video: hoạt hình sáng (mặc định), atlas cổ, tài liệu tối
  // Video formats describe what the viewer sees, separately from the subject.
  const VIDEO_FORMATS = {
    empire:{label:'Đế chế',kind:'empire',hint:'Lãnh thổ qua từng mốc và hình minh họa dân cư, triều đình.',topics:['The Khmer Empire and its Cities','Trade and Daily Life in the Mali Empire','How Roads Connected the Inca Empire']},
    migration:{label:'Di cư',kind:'explore',hint:'Đoàn người đi theo tuyến và đến từng nơi định cư.',topics:['The Austronesian Migrations','The Great Migration to Northern US Cities','How Polynesian Voyagers Settled the Pacific','The Irish Diaspora']},
    conflict:{label:'Chiến tranh',kind:'war',hint:'Cờ và tạo hình nhân vật theo từng mốc, cùng thay đổi vùng kiểm soát.',topics:["The Hundred Years’ War: How Borders Changed",'The End of the Thirty Years’ War','The Cost of War: Displacement and Reconstruction','The Congress of Vienna and Postwar Europe']},
    trade:{label:'Thương mại',kind:'explore',hint:'Nhiều cảng và chợ nối thành mạng; kiện hàng đi qua từng tuyến.',topics:['Silk Road Trade Networks','The Spice Trade Across the Indian Ocean','The Hanseatic Trading Cities','Salt and Gold Across the Sahara']},
    borders:{label:'Biên giới',kind:'country',hint:'Gạt trước/sau cùng góc nhìn, viền rõ phần đất đổi chủ.',topics:['The Rise and Fall of the Khmer Empire','How the Italian States Unified','The Borders of the Byzantine Empire','The Changing Borders of Vietnam']},
    city:{label:'Thành phố',kind:'country',hint:'Zoom vào một đô thị; cảng, cầu, ga và khu phố xuất hiện qua từng mốc.',topics:['How Amsterdam Grew Around Its Canals','From a Port to a City: Singapore','How London Grew Along the Thames','How Paris Changed With Its Railway Stations']}
  };
  const isVideoFormat = id => Object.hasOwn(VIDEO_FORMATS,id);
  const CITY_SITES = ['bridge','port','rail','district'];
  const STORY_MODES = {
    ...VIDEO_FORMATS,
    turning: { label: 'Bước ngoặt', hint: 'Mở bằng câu hỏi. Lời nhắc địa danh đến đâu, bản đồ đánh dấu đến đó.' },
    journey: { label: 'Theo dấu hành trình', hint: 'Kể theo từng chặng. Tuyến bắt đầu chạy lúc lời kể nhắc đến chuyến đi.' },
    compare: { label: 'So sánh trước / sau', hint: 'Hai mốc trên cùng góc bản đồ, thấy vùng nào thật sự đổi màu.' },
    classic: { label: 'Theo niên đại (kiểu cũ)', hint: 'Giữ nguyên nhịp dựng và chuyển cảnh cũ.' }
  };
  const storyModeOf = v => Object.hasOwn(STORY_MODES,v) ? v : 'classic';
  const STORY_BRIEFS = {
    migration:'DI CƯ: bám cùng một cộng đồng qua các mốc có liên hệ; nêu nguyên nhân rời đi, một trở ngại hoặc lần đổi phương tiện có bằng chứng, rồi điều thay đổi khi đến nơi. Không bắt mọi mốc đều đủ các bước; nếu hành trình tiếp tục hoặc người đi quay về, không bịa kết thúc định cư. Có thể thêm migrationStory với phase là departure|obstacle|transfer|arrival|settlement và cue là cụm 5–120 ký tự chép nguyên văn narration. Chỉ gắn nhịp mà lời kể xác nhận, không ghi định cư nếu chỉ đến hoặc dừng lại. Những giai đoạn không có tuyến vẫn dùng migrationStory khi có một nguyên nhân hoặc hệ quả xác thực. Không đổi cộng đồng chỉ để có hình mới. Khi lời kể có một chặng di chuyển có căn cứ, PHẢI có routes với điểm đi và đến thật. Tọa độ kinh độ trước, vĩ độ sau. Mỗi tuyến: {"points":[[kinh độ,vĩ độ],[kinh độ,vĩ độ]],"from":"tên điểm đi","to":"tên điểm đến","transport":"land|sea|rail|unknown","cue":"cụm có thật trong narration","people":{"group":"tên cộng đồng","context":"địa phương, thời kỳ và cơ sở chọn trang phục","body":"plain|draped|longrobe|fitted|civilian","headwear":"auto|none|cloth|cap|brim","carry":"none|bundle|basket|case","cast":"family|residents|delegates"}}. Nếu không rõ đường cụ thể, không vẽ đường vòng bịa; chỉ ghi các điểm được biết và cho biết đây là sơ đồ. Chỉ thêm ga/đường bộ/đường biển và hành lý đúng với mô tả. Nếu không chắc về trang phục dùng plain. Không áp một mẫu cho mọi dân tộc. Không tự suy đoán dân tộc dựa trên khuôn mặt. Đặt settled:true chỉ khi thực sự định cư, cart:true chỉ khi có xe chở đồ. Giai đoạn bối cảnh hoặc ổn định không có di chuyển thì để routes:[] và routesNeeded:false.',
    empire:'ĐẾ CHẾ: kể theo các mốc hình thành, vận hành, trao đổi văn hóa và biến đổi lãnh thổ; ưu tiên đời sống, kiến trúc, thị trường, triều đình và hệ quả thay vì dựng cảnh đánh nhau. Chỉ nhập routes với ship:true cho tuyến biển dân sự có điểm đi và bến đến có căn cứ, và lời kể có đoạn cập cảng; nếu thiếu dữ kiện, để rỗng. Không dùng routes cho hành quân. Phân biệt nhóm dân sự và thời đại qua trang phục có căn cứ địa phương, không suy đoán khuôn mặt.',
    conflict:'CHIẾN TRANH: nếu có hai bên đối lập được nhắc trong lời, ghi opponents là hai tên đúng như realms, theo đúng thứ tự giữa các mốc nếu hai bên không đổi. Nếu giai đoạn không có hai bên đối lập rõ, ghi opponents là mảng rỗng. Trong từng realm, dùng people để phân biệt tạo hình minh họa theo thời kỳ. Dùng các mốc đủ rộng để thấy ai quản lý vùng nào và hệ quả đối với dân cư; giữ nhất quán màu các bên. Chỉ mô tả ở cấp vùng và mốc lịch sử, tập trung thay đổi quyền kiểm soát, sơ tán, ngoại giao và hậu quả. Không mô tả đường hành quân, chiến thuật hay tái hiện tấn công. routes để rỗng. Không bịa ranh giới hay tô hành lang để ngụ ý kiểm soát. Dùng "historyCue" chép nguyên cụm lời khi chuyển sang mốc mới. Ghi "historyLook":{"body":"plain|draped|longrobe|fitted|civilian","cast":"family|residents|delegates"} theo trang phục dân sự, đúng nơi và thời; nếu không chắc ghi plain. Mỗi realm có thể thêm "banner":{"pattern":"solid|h|v|disc|cross|saltire|star|quartered","colors":["#hex","#hex"],"from":năm,"through":năm,"source":"tên tài liệu hoặc trang lưu trữ thật"}. Kiểm tra cờ theo từng phe và đúng năm. Không suy ra cờ từ màu bản đồ, không lấy cờ hiện tại để gán ngược. Nếu không chắc về hình, niên đại hoặc nguồn, bỏ banner. Màu bản đồ "color" hay "colors" chỉ để phân biệt phe.',
    trade:'MẠNG THƯƠNG MẠI: chọn một hàng hóa có căn cứ làm sợi chỉ xuyên suốt, đi từ nơi cung ứng đến điểm sang hàng rồi tới chợ đích. Ghi goods là đúng tên mặt hàng trên mỗi chặng liên quan (khác label là tên tuyến); dùng cùng tên hàng và nối tên to của chặng trước với from của chặng sau nếu có căn cứ. Nếu có chứng cứ, thêm effect (một hệ quả định tính giải thích vì sao bến/chợ lớn lên, chuyển nơi hay mất vai trò) và source (tên nguồn thực sự); không suy ra sản lượng, giá hay mức tăng nếu không có nguồn. Hãy để trống các trường chưa chắc.  Đưa các cảng/chợ vào markers và các nhánh có căn cứ vào routes; ghi label tên hàng/tuyến, from và to là tên điểm, transport là land|sea|rail|unknown; cue chép nguyên cụm lời về chuyến hàng. Chỉ ghi rail khi thời kỳ có đường sắt thật. Không thêm tuyến chỉ để đủ số; không ngụ ý khối lượng nếu không có số liệu.',
    borders:'BIÊN GIỚI: chọn mốc trước và sau một thay đổi lãnh thổ có thật. Ghi đầy đủ vùng của từng bên và giữ name, màu nhất quán qua các mốc. Không dùng đường di chuyển, không biến chỗ đổi tên thành đất đổi chủ. Khu vực tranh chấp phải diễn đạt thận trọng. Chỉ dùng illustration.kind=treaty với cue chép thật khi lời kể có văn kiện cụ thể.',
    city:'THÀNH PHỐ: chỉ chọn một đô thị và khu vực lân cận. Địa danh cần đúng khu vực; mốc trước không được có công trình chưa xây. Với marker của công trình, thêm site: bridge (cầu), port (cảng), rail (ga), district (khu phố); vẫn ghi đúng tên và tọa độ thực; cue là cụm lời tương ứng. context mô tả ngắn nét riêng của địa điểm; form chỉ chọn wood|stone|iron|modern nếu có căn cứ, nếu không ghi unknown. Không dùng biên giới quốc gia thay cho phạm vi đô thị, không bịa hình dạng thành phố.',

    turning: 'BƯỚC NGOẶT: mở bằng một câu hỏi cụ thể chỉ chủ đề này mới có. Mỗi giai đoạn trả lời một phần: điều gì cản trở → ai quyết định gì → địa danh hoặc ranh giới thay đổi ra sao. Nối qua hệ quả, không mở mọi đoạn bằng «In year X». Kết bằng câu trả lời cho câu hỏi mở đầu.',
    journey: 'HÀNH TRÌNH: đặt một đích đến cụ thể. Mỗi chương phải có chặng đi, điểm dừng, lý do đi tiếp hoặc điều thay đổi tại nơi đến. Ưu tiên tuyến thương mại, di cư, trao đổi, khảo sát địa lý; không biến một sự kiện không có chuyến đi thành chuyến đi. Chỉ vẽ các tuyến có cơ sở, ghi rõ nếu chỉ là tuyến xấp xỉ.',
    compare: 'TRƯỚC/SAU: chọn các mốc mà trên bản đồ có khác biệt thực sự. Lời kể giúp người xem nhận ra cùng một địa danh đã thay đổi thế nào, vì sao, rồi điều đó dẫn tới bước kế tiếp. Không nói biên giới đổi nếu chỉ đổi tên; không bịa mốc, số liệu hay kiểm soát vùng tranh chấp.'
  };
  const MARKERS = ['city', 'capital', 'temple', 'castle', 'ship', 'battle'];
  const ICONS = ['sail', 'crown', 'swords', 'star', 'flag', 'person', 'rocket', 'scroll', 'castle'];
  const SCENES = ['voyage', 'arrival', 'battle', 'court', 'market', 'build', 'volcano'];   // cảnh minh hoạ có người (maphist-scenes.js); 'none' = không chèn cảnh
  const PALETTE = ['#b5412f', '#2f7f78', '#c58a1d', '#4b5fa3', '#7a3b69', '#5b7c3a', '#c0663a', '#3d6e91'];   // màu pigment cổ
  const clamp = (x, a, b) => Math.min(b, Math.max(a, x));
  const lerp = (a, b, t) => a + (b - a) * t;
  const easeInOut = t => { t = clamp(t, 0, 1); return t < .5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2; };
  const flat = s => String(s == null ? '' : s).replace(/\s+/g, ' ').trim();
  const words = s => (flat(s).match(/[^\s]+/g) || []).length;
  const mer = (lon, lat) => [lon * Math.PI / 180, Math.log(Math.tan(Math.PI / 4 + clamp(lat, -82, 82) * Math.PI / 360))];
  const unmerLat = my => (2 * Math.atan(Math.exp(my)) - Math.PI / 2) * 180 / Math.PI;
  const hex = (c, fallback) => { const m = /^#?([0-9a-f]{6}|[0-9a-f]{3})$/i.exec(String(c || '').trim()); if (!m) return fallback; const h = m[1].length === 3 ? m[1].replace(/./g, x => x + x) : m[1]; return '#' + h.toLowerCase(); };
  const num = (v, fallback = null) => { const n = typeof v === 'string' ? Number(v.replace(/[,_\s]/g, '')) : Number(v); return Number.isFinite(n) ? n : fallback; };

  function eraCount(minutes) { return clamp(Math.round(clamp(num(minutes, DEFAULT_MINUTES), MIN_MINUTES, MAX_MINUTES) * 60 / ERA_SECONDS), 4, 60); }
  function options(input = {}) {
    return {
      topic: flat(input.topic).slice(0, 300),                // để trống = Muse tự chọn chủ đề
      category: categoryOf(String(input.category || '')) ? String(input.category) : '',   // chỉ có tác dụng khi để trống chủ đề
      titles: (Array.isArray(input.titles) ? input.titles : []).map(x => flat(x).slice(0, 120)).filter(Boolean).slice(-12),   // tiêu đề các video trước: tiêu đề mới phải KHÁC khung câu, không «10 video như một»
      avoid: (Array.isArray(input.avoid) ? input.avoid : []).map(x => flat(x).slice(0, 120)).filter(Boolean).slice(0, 30),   // chủ đề đã làm, Muse không chọn lại
      minutes: clamp(Math.round(num(input.minutes, DEFAULT_MINUTES)), MIN_MINUTES, MAX_MINUTES),
      country: flat(input.country).slice(0, 80),             // chỉ khi người dùng muốn ép nước; để trống = Muse tự chọn từ chủ đề
      voice: flat(input.voice).slice(0, 80),
      tempo: clamp(num(input.tempo, 1), .7, 1.3),
      music: String(input.music || '').slice(0, 600),
      musicVolume: clamp(num(input.musicVolume, .2), 0, 1),
      workers: clamp(Math.round(num(input.workers, 0)), 0, 16),   // số cửa sổ vẽ song song; 0 = tự chọn theo máy
      language: LANGUAGES.some(l => l.id === String(input.language || '')) ? String(input.language) : 'en',
      storyMode: storyModeOf(input.storyMode),
      theme: THEMES.includes(String(input.theme || '')) ? String(input.theme) : 'cartoon',   // kiểu hình video: hoạt hình sáng (mặc định) hoặc atlas cổ
      aspect: String(input.aspect || '') === '9:16' ? '9:16' : '16:9',   // khung hình: ngang 16:9 (YouTube) hoặc dọc 9:16 (Shorts, TikTok, Reels)
      chibi: input.chibi === true || input.chibi === 1 || /^(?:1|true|on|yes)$/i.test(String(input.chibi == null ? '' : input.chibi))   // nhân vật chibi (Muse vẽ) đứng trên bản đồ; tắt mặc định vì mỗi nhân vật cần một lượt vẽ ảnh
      ,photos: input.photos === true || input.photos === 1 || /^(?:1|true|on|yes)$/i.test(String(input.photos == null ? '' : input.photos))   // ảnh thật (Muse vẽ) chèn vào khung «cắt cảnh» của kiểu hoạt hình sáng; tắt mặc định vì mỗi ảnh cần một lượt vẽ
    };
  }
  function problems(config) {
    const out = [];
    if (config.topic && config.topic.length < 3) out.push('Chủ đề quá ngắn. Gõ rõ hơn (ví dụ: History of Vietnam, The Mongol Empire) hoặc để trống cho Muse tự chọn.');
    return out;
  }


  // ---------- Ngôn ngữ video: lời đọc, chữ trên video, tiêu đề và mô tả YouTube đều theo một ngôn ngữ ----------
  const fmtNum = (x, lang, max = 1) => x.toLocaleString(lang === 'en' ? 'en-US' : lang === 'de' ? 'de-DE' : lang === 'fr' ? 'fr-FR' : 'ru-RU', { maximumFractionDigits: max });
  const LANGUAGES = [
    { id: 'en', label: 'English', vi: 'tiếng Anh', voice: 'en-US-GuyNeural', hookExample: 'RULERS OF THE STEPPE', headlineExample: 'HOW DID A TRIBE OF HORSE ARCHERS CONQUER HALF THE WORLD?', titleExample: 'The Mongol Empire on the Map: How Did Horse Archers Conquer Half the World?',
      sample: 'In the year thirteen fifty, a great kingdom rose from the sea and ruled the islands for generations.',
      s: { thanks: 'Thanks for watching', subscribe: 'Subscribe for more history', sub: 'Subscribe', stickers: { battle: 'BOOM!', ship: 'LAND HO!' }, shouts: { voyage: 'SET SAIL!', arrival: 'LAND HO!', battle: 'CHARGE!', court: 'ALL HAIL!', market: 'FRESH GOODS!', build: 'HEAVE HO!', volcano: 'RUN!' }, est: 'est.', fav: 'Which era is your favourite?', favSub: 'Tell us in the comments', bc: 'BC', ad: 'AD', bcTag: 'BC', adTag: 'AD',
        yearBC: y => `${y} BC`, yearAD: y => `${y} AD`, from: (a, b) => `from ${a} to ${b}`,
        people: n => (n >= 1e9 ? `${fmtNum(n / 1e9, 'en', 2)} billion` : n >= 1e6 ? `${fmtNum(n / 1e6, 'en', n >= 1e8 ? 0 : 1)} million` : n >= 1e3 ? `${Math.round(n / 1e3)} thousand` : String(Math.round(n))) + ' people' },
      pub: { chapters: 'Chapters', about: (t, span) => `${t}: an animated history map${span ? ' ' + span : ''}, told era by era as the borders change.`,
        note: 'Borders and territories are drawn on a modern map, so they are approximate. Please check dates and details before you rely on them.',
        hashTop: ['#MapAnimation', '#History'], hash: ['#HistoryMap', '#AnimatedMap', '#WorldHistory', '#Geography', '#Maps', '#HistoryDocumentary', '#Educational', '#Documentary', '#Mapping'],
        countryHash: c => ['#' + c, '#' + c + 'History', '#HistoryOf' + c], tags: ['history', 'map animation', 'history map', 'animated map', 'map history', 'historical maps', 'world history', 'history documentary', 'geography', 'borders over time', 'territorial changes'],
        countryTags: c => [`${c} history`, `history of ${c}`, `${c} map`, `${c} map animation`, `evolution of ${c}`, `${c} borders`],
        ideas: { evolution: (c, a, b) => `Evolution of ${c}: ${a} – ${b} (Map Animation)`, years: (c, y, m) => `${y} Years of ${c} in ${m} Minutes (Map Animation)`, entire: c => `The Entire History of ${c} (Map Animation)`, how: c => `How ${c} Became What It Is Today (Map Animation)`, howq: c => `How Did ${c} Become What It Is Today?`, onmap: (c, h) => `${c} on the Map: ${h}`, rise: c => `The Rise and Fall of ${c}: Every Turning Point on the Map` } } },
    { id: 'de', label: 'Deutsch', vi: 'tiếng Đức', voice: 'de-DE-ConradNeural', hookExample: 'HERREN DER STEPPE', headlineExample: 'WIE EROBERTE EIN REITERVOLK DIE HALBE WELT?', titleExample: 'Das Mongolenreich auf der Karte: Wie eroberten Reiterkrieger die halbe Welt?',
      sample: 'Im Jahr dreizehnhundertfünfzig erhob sich ein großes Königreich aus dem Meer und herrschte über Generationen über die Inseln.',
      s: { thanks: 'Danke fürs Zuschauen', subscribe: 'Abonniere für mehr Geschichte', sub: 'Abonnieren', stickers: { battle: 'BUMM!', ship: 'LAND IN SICHT!' }, shouts: { voyage: 'LEINEN LOS!', arrival: 'LAND IN SICHT!', battle: 'ANGRIFF!', court: 'HEIL DEM KÖNIG!', market: 'FRISCHE WARE!', build: 'HOPP, HOPP!', volcano: 'LAUFT!' }, est: 'ca.', fav: 'Welche Epoche gefällt dir am besten?', favSub: 'Schreib es in die Kommentare', bc: 'v. Chr.', ad: 'n. Chr.', bcTag: 'v. Chr.', adTag: 'n. Chr.',
        yearBC: y => `${y} v. Chr.`, yearAD: y => `${y} n. Chr.`, from: (a, b) => `von ${a} bis ${b}`,
        people: n => (n >= 1e9 ? `${fmtNum(n / 1e9, 'de', 2)} Mrd.` : n >= 1e6 ? `${fmtNum(n / 1e6, 'de', n >= 1e8 ? 0 : 1)} Mio.` : n >= 1e3 ? `${Math.round(n / 1e3)} Tsd.` : String(Math.round(n))) + ' Menschen' },
      pub: { chapters: 'Kapitel', about: (t, span) => `${t}: eine animierte Geschichtskarte${span ? ' ' + span : ''}, Epoche für Epoche erzählt, während sich die Grenzen verändern.`,
        note: 'Grenzen und Gebiete sind auf einer modernen Karte eingezeichnet und daher nur ungefähre Angaben. Bitte prüfe Daten und Details, bevor du dich darauf verlässt.',
        hashTop: ['#Geschichte', '#Kartenanimation'], hash: ['#Geschichtskarte', '#AnimierteKarte', '#Weltgeschichte', '#Geografie', '#Landkarten', '#Dokumentation', '#Lernen', '#Karten'],
        countryHash: c => ['#' + c, '#' + c + 'Geschichte', '#GeschichteVon' + c], tags: ['geschichte', 'weltgeschichte', 'kartenanimation', 'geschichtskarte', 'animierte karte', 'karte geschichte', 'historische karten', 'geografie', 'grenzen im wandel'],
        countryTags: c => [`${c} geschichte`, `geschichte von ${c}`, `${c} karte`, `${c} karten animation`, `entwicklung von ${c}`, `${c} grenzen`],
        ideas: { evolution: (c, a, b) => `Entwicklung von ${c}: ${a} – ${b} (Karten-Animation)`, years: (c, y, m) => `${y} Jahre ${c} in ${m} Minuten (Karten-Animation)`, entire: c => `Die ganze Geschichte von ${c} (Karten-Animation)`, how: c => `Wie ${c} wurde, was es heute ist (Karten-Animation)`, howq: c => `Wie wurde ${c} zu dem, was es heute ist?`, onmap: (c, h) => `${c} auf der Karte: ${h}`, rise: c => `Aufstieg und Fall von ${c}: jede Wende auf der Karte` } } },
    { id: 'fr', label: 'Français', vi: 'tiếng Pháp', voice: 'fr-FR-HenriNeural', hookExample: 'MAÎTRES DE LA STEPPE', headlineExample: 'COMMENT UN PEUPLE DE CAVALIERS A-T-IL CONQUIS LA MOITIÉ DU MONDE ?', titleExample: 'L’Empire mongol sur la carte : comment des cavaliers ont-ils conquis la moitié du monde ?',
      sample: 'En treize cent cinquante, un grand royaume surgit de la mer et domina les îles pendant des générations.',
      s: { thanks: 'Merci d’avoir regardé', subscribe: 'Abonnez-vous pour plus d’histoire', sub: 'S’abonner', stickers: { battle: 'BOUM !', ship: 'TERRE !' }, shouts: { voyage: 'EN MER !', arrival: 'TERRE !', battle: 'À L’ASSAUT !', court: 'VIVE LE ROI !', market: 'PRODUITS FRAIS !', build: 'OH HISSE !', volcano: 'FUYEZ !' }, est: 'env.', fav: 'Quelle époque préférez-vous ?', favSub: 'Dites-le-nous en commentaire', bc: 'av. J.-C.', ad: 'apr. J.-C.', bcTag: 'av. J.-C.', adTag: 'apr. J.-C.',
        yearBC: y => `${y} av. J.-C.`, yearAD: y => `${y} apr. J.-C.`, from: (a, b) => `de ${a} à ${b}`,
        people: n => (n >= 1e9 ? `${fmtNum(n / 1e9, 'fr', 2)} Md d’habitants` : n >= 1e6 ? `${fmtNum(n / 1e6, 'fr', n >= 1e8 ? 0 : 1)} M d’habitants` : n >= 1e3 ? `${fmtNum(Math.round(n / 1e3) * 1e3, 'fr', 0)} habitants` : `${Math.round(n)} habitants`) },
      pub: { chapters: 'Chapitres', about: (t, span) => `${t} : une carte historique animée${span ? ' ' + span : ''}, racontée époque par époque au fil des frontières.`,
        note: 'Les frontières et les territoires sont tracés sur une carte moderne : ils sont donc approximatifs. Vérifiez les dates et les détails avant de vous y fier.',
        hashTop: ['#Histoire', '#CarteAnimée'], hash: ['#CarteHistorique', '#HistoireDuMonde', '#Géographie', '#Cartes', '#Documentaire', '#Éducation', '#Frontières'],
        countryHash: c => ['#' + c, '#Histoire' + c, '#HistoireDe' + c], tags: ['histoire', 'carte animée', 'histoire du monde', 'carte historique', 'histoire en cartes', 'cartes historiques', 'géographie', 'documentaire histoire', 'évolution des frontières'],
        countryTags: c => [`histoire ${c}`, `histoire de ${c}`, `carte ${c}`, `${c} carte animée`, `évolution de ${c}`, `frontières ${c}`],
        ideas: { evolution: (c, a, b) => `Évolution de ${c} : ${a} – ${b} (carte animée)`, years: (c, y, m) => `${y} ans d’histoire de ${c} en ${m} minutes (carte animée)`, entire: c => `Toute l’histoire de ${c} (carte animée)`, how: c => `${c} : comment les frontières ont changé (carte animée)`, howq: c => `Comment ${c} est-il devenu ce qu’il est aujourd’hui ?`, onmap: (c, h) => `${c} sur la carte : ${h}`, rise: c => `Grandeur et chute de ${c} : chaque tournant sur la carte` } } },
    { id: 'ru', label: 'Русский', vi: 'tiếng Nga', voice: 'ru-RU-DmitryNeural', hookExample: 'ВЛАСТЕЛИНЫ СТЕПИ', headlineExample: 'КАК ПЛЕМЯ КОННЫХ ЛУЧНИКОВ ПОКОРИЛО ПОЛОВИНУ МИРА?', titleExample: 'Монгольская империя на карте: как всадники-лучники покорили полмира?',
      sample: 'В тысяча триста пятидесятом году из моря поднялось великое королевство и столетиями правило островами.',
      s: { thanks: 'Спасибо за просмотр', subscribe: 'Подпишитесь, чтобы узнать больше истории', sub: 'Подписаться', stickers: { battle: 'БАХ!', ship: 'ЗЕМЛЯ!' }, shouts: { voyage: 'В ПЛАВАНИЕ!', arrival: 'ЗЕМЛЯ!', battle: 'В АТАКУ!', court: 'СЛАВА КОРОЛЮ!', market: 'СВЕЖИЙ ТОВАР!', build: 'РАЗ-ДВА, ВЗЯЛИ!', volcano: 'БЕГИТЕ!' }, est: 'ок.', fav: 'Какая эпоха вам нравится больше всего?', favSub: 'Напишите в комментариях', bc: 'до н. э.', ad: 'н. э.', bcTag: 'до н.э.', adTag: 'н.э.',
        yearBC: y => `${y} до н. э.`, yearAD: y => `${y} н. э.`, from: (a, b) => `с ${a} по ${b}`,
        people: n => (n >= 1e9 ? `${fmtNum(n / 1e9, 'ru', 2)} млрд` : n >= 1e6 ? `${fmtNum(n / 1e6, 'ru', n >= 1e8 ? 0 : 1)} млн` : n >= 1e3 ? `${Math.round(n / 1e3)} тыс.` : String(Math.round(n))) + ' человек' },
      pub: { chapters: 'Главы', about: (t, span) => `${t}: анимированная историческая карта${span ? ' ' + span : ''}, рассказ эпоха за эпохой по мере того, как менялись границы.`,
        note: 'Границы и территории нарисованы на современной карте, поэтому они приблизительны. Проверяйте даты и подробности, прежде чем на них полагаться.',
        hashTop: ['#История', '#АнимацияКарты'], hash: ['#ИсторическаяКарта', '#АнимированнаяКарта', '#ВсемирнаяИстория', '#География', '#Карты', '#Документалистика', '#Образование'],
        countryHash: c => ['#' + c], ideas: { evolution: (c, a, b) => `Эволюция: ${c}, ${a} – ${b} (анимация карты)`, years: (c, y, m) => `${y} лет истории: ${c} за ${m} мин (анимация карты)`, entire: c => `Вся история: ${c} (анимация карты)`, how: c => `${c}: как менялись границы (анимация карты)`, howq: c => `Как ${c} стал таким, каким мы его знаем?`, onmap: (c, h) => `${c} на карте: ${h}`, rise: c => `Взлёт и падение: ${c}, каждый поворот на карте` },
        countryTags: c => [`история ${c}`, `карта ${c}`, `${c} анимация карты`], tags: ['история', 'анимация карты', 'всемирная история', 'историческая карта', 'анимированная карта', 'карта истории', 'исторические карты'], countryTag: c => `история ${c}` } }
  ];
  const langOf = id => LANGUAGES.find(l => l.id === id) || LANGUAGES[0];
  const strings = id => langOf(id).s;

  // ---------- Năm hiển thị ----------
  function yearLabel(year, lang = 'en') {
    const y = Math.round(num(year, 0)), t = strings(lang);
    if (y < 0) return t.yearBC(-y);
    if (y < 1000) return t.yearAD(y);
    return String(y);
  }

  // ---------- Chiến tranh: giữ khung hình ở chiến trường ----------
  const geoKm = (a, b) => { const p = Math.PI / 180, dLat = (b[1] - a[1]) * p, dLon = (b[0] - a[0]) * p, h = Math.sin(dLat / 2) ** 2 + Math.cos(a[1] * p) * Math.cos(b[1] * p) * Math.sin(dLon / 2) ** 2; return 12742 * Math.asin(Math.min(1, Math.sqrt(h))); };
  // Cuộc chiến diễn ra trong một khu vực nhỏ (các điểm đánh dấu cách nhau vài nghìn km) mà một phe lại ghi cả thuộc địa / lãnh thổ hải ngoại ở xa
  // (vd «Cộng hòa Hà Lan» kèm Indonesia, Suriname) thì camera zoom ra cả thế giới và mặt nhân vật bị đặt ở xứ thuộc địa: bỏ các vùng ở xa chiến trường khỏi bản vẽ.
  // Chiến tranh trải rộng toàn cầu (thế chiến…) thì giữ nguyên.
  function tidyWar(eras, geo) {
    const pts = []; for (const e of eras) for (const m of e.markers) pts.push(m.at);
    if (pts.length < 3) return;
    const med = a => { const q = a.slice().sort((x, y) => x - y); return q[Math.floor(q.length / 2)]; };
    const anchor = [med(pts.map(q => q[0])), med(pts.map(q => q[1]))];
    const dist = pts.map(q => geoKm(q, anchor)).sort((a, b) => a - b);
    if (dist[Math.min(dist.length - 1, Math.floor(dist.length * .9))] > 2600) return;
    const centerOf = key => {
      const b = Geo.parseBlob(key); if (b) return [b.lon, b.lat];
      const u = geo.units.get(key); if (!u) return null;
      const bb = bigRingsBox(u); return bb ? [(bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2] : null;
    };
    for (const e of eras) for (const r of e.realms) {
      const keep = r.units.filter(k => { const c = centerOf(k); return !c || geoKm(c, anchor) <= 3000 || e.markers.some(m => geoKm(c, m.at) <= 1200); });
      if (keep.length && keep.length < r.units.length) r.units = keep;
    }
  }

  const ILLUSTRATIONS = {
    harbor:'Cảng và tàu dỡ hàng', caravan:'Đoàn buôn trên bộ', treaty:'Cận cảnh văn kiện', railway:'Tàu hỏa và đường sắt',
    market:'Chợ, trao đổi hàng hóa', voyage:'Tàu buồm trên biển', audience:'Buổi tiếp tại triều đình'
  };
  const ILLUSTRATION_RULES = {
    audience: /(?:\b(?:king|queen|emperor|ruler|monarch|court) (?:welcom(?:ed|es)|receiv(?:ed|es)|grant(?:ed|s) an audience to)|\b(?:welcomed|received) (?:them|the envoys|the delegation|the merchants) (?:at|in|to) (?:the|his|her) court|(?:nhà vua|hoàng đế|quốc vương|triều đình) (?:tiếp đón|tiếp kiến|đón tiếp|tiếp sứ))/iu,
    treaty: /(?<![\p{L}\p{N}])(?:signed (?:the |a )?(?:peace )?(?:treaty|agreement)|treaty was signed|friedensvertrag|traité (?:de paix|fut signé)|подписал\p{L}* договор)(?![\p{L}\p{N}])/iu,
    railway: /(?<![\p{L}\p{N}])(?:railway|railroad|steam train|locomotive|eisenbahn\p{L}*|chemin de fer|voie ferrée|железн\p{L}+ дорог\p{L}*)(?![\p{L}\p{N}])/iu,
    caravan: /(?<![\p{L}\p{N}])(?:camel caravans?|trade caravans?|caravans?|pack animals|karawan\p{L}*|caravanes?|караван\p{L}*)(?![\p{L}\p{N}])/iu,
    harbor: /(?<![\p{L}\p{N}])(?:unload(?:ed|ing)? (?:the |their )?cargo|docked|came ashore|(?:traders|merchants|envoys|ships?) arriv(?:ed|es|e) (?:at|in)|cập (?:bến|cảng)|port where|harbou?r|quayside|ferry|hafen|débarqu\p{L}*|quai|гаван\p{L}+|пристан\p{L}+)(?![\p{L}\p{N}])/iu,
    market: /(?<![\p{L}\p{N}])(?:markets?|merchants? (?:traded|sold)|marketplace|marktplatz|marché|рын\p{L}+)(?![\p{L}\p{N}])/iu,
    voyage: /(?<![\p{L}\p{N}])(?:set sail|sailed|sailing ship|voyage|segelte|segelroute|prit la mer|navire à voiles|отплы\p{L}*)(?![\p{L}\p{N}])/iu
  };
  function illustrationOf(raw, narration) {
    if (!raw || !Object.hasOwn(ILLUSTRATIONS,raw.kind)) return null;
    const cue=flat(raw.cue).slice(0,120);
    return {kind:raw.kind,cue:cue.length>=5 && narration.toLocaleLowerCase().includes(cue.toLocaleLowerCase()) ? cue : ''};
  }
  function artCandidate(e, mode = 'turning') {
    const nar=String(e.narration||'');
    if (e.scene==='none') return null;
    // Chi tiết tưởng tượng, phủ định hay ẩn dụ không nên được vẽ như sự kiện thật.
    const clean = nar.replace(/[^.!?…]*(?:\b(?:never|did not|without|imagined|might have)\b)[^.!?…]*/giu,m=>' '.repeat(m.length));
    const auto=Object.entries(ILLUSTRATION_RULES).map(([kind,re]) => {
      const m=re.exec(clean);
      return m?{kind,cue:nar.slice(m.index,m.index+m[0].length),pos:m.index}:null;
    }).filter(Boolean).filter(x=>{
      if(x.kind==='railway')return e.year>=1800 && e.year<1950;
      if(x.kind==='voyage')return e.year<1850;
      return true;
    });
    const explicit=illustrationOf(e.illustration,nar);
    if(explicit && (mode!=='conflict'||explicit.kind==='treaty') && (explicit.kind!=='railway'||e.year>=1800&&e.year<1950)) {
      const verified=auto.find(a=>a.kind===explicit.kind);
      if(explicit.kind!=='audience'||verified)return {...explicit,cue:explicit.kind==='audience'?verified.cue:explicit.cue || verified?.cue || '',chosen:true};
    }
    const order = {
      migration:['caravan','voyage','harbor','railway'], empire:['audience','market','treaty','harbor','voyage'], conflict:['treaty'], trade:['market','harbor','caravan','railway','voyage'], borders:['treaty'], city:['railway','harbor','market','treaty'],
      turning:['treaty','audience','harbor','railway','market','caravan','voyage'],
      journey:['audience','harbor','caravan','railway','voyage','market'], classic:['audience','harbor','voyage','market'],
      compare:['treaty','railway','harbor']
    }[mode] || Object.keys(ILLUSTRATIONS);
    return order.map(k=>auto.find(a=>a.kind===k)).find(Boolean) || null;
  }
  function artCut(e, prev, mode) {
    const art=artCandidate(e,mode);
    if(mode==='migration'&&e.migrationLegs?.length)return null; // Đoàn người và tuyến đi là cảnh chính, không chèn hình che tuyến.
    if(!art || (!art.chosen && prev?.cut?.kind===art.kind)) return null;
    const voice=LEAD+e.voice;
    const pos=art.cue ? e.narration.toLocaleLowerCase().indexOf(art.cue.toLocaleLowerCase()) : -1;
    const spokenAt=pos>=0 ? LEAD+e.voice*pos/Math.max(1,e.narration.length) : LEAD+e.voice*.42;
    if(art.kind==='audience'){
      // Position follows the actual line about the reception; don't reuse a stock
      // sea card chosen by old scripts. A ship is shown only on a supplied route.
      const sea=e.routes.map((r,index)=>({r,index})).filter(x=>x.r.ship);
      const picked=e.visual?.action==='route' ? sea.find(x=>x.index===e.visual.index-1) : sea.length===1 ? sea[0] : null;
      const dockCue=/\b(?:traders|merchants|envoys|ships?) arriv\w*|\bdocked\b|cập (?:cảng|bến)/iu.exec(e.narration);
      const route=picked&&dockCue&&dockCue.index<pos?picked:null;
      const dock=route?route.r.points.at(-1):null;
      const at=clamp(spokenAt-.16,1.15,Math.max(1.15,e.dur-2.65));
      const dur=Math.min(3.9,e.dur-at-.26);
      if(dur<2.35)return null;
      if(route && (!e.proof||e.proof.action==='route'||e.proof.action==='place')){
        const routeAt=Math.max(.62,LEAD+e.voice*dockCue.index/Math.max(1,e.narration.length)-1.35);
        if(at-routeAt>=1.28)e.proof={action:'route',index:route.index,cue:dockCue[0],at:routeAt,dur:Math.min(3.65,at-routeAt),dock};
      }
      if(!route && e.proof?.action==='place' && dockCue&&dockCue.index<pos){
        const marker=e.markers[e.proof.index];
        const prior=e.narration.slice(dockCue.index,pos).toLocaleLowerCase();
        if(marker&&(marker.site==='port'||(marker.name.length>=5&&prior.includes(marker.name.toLocaleLowerCase())))){
          const atPlace=Math.max(.62, LEAD+e.voice*dockCue.index/Math.max(1,e.narration.length)-.16);
          if(at-atPlace>=1.23) e.proof={...e.proof,at:atPlace,dur:Math.min(3.1,at-atPlace),dock:marker.at};
        }
      }
      const line=e.narration.slice(Math.max(0,pos),pos+235).split(/[.!?…]/u)[0];
      return {kind:art.kind,at,dur,cue:art.cue,chosen:!!art.chosen,editorial:true,layout:mode,shout:'',
        gift:/\b(?:gifts?|tributes?|offerings?)\b|lễ vật|quà biếu/iu.test(line)&&!/\b(?:no|not|without)\b|không/iu.test(line)};
    }
    let at=Math.max(TIMING.growDelay+TIMING.grow+.20,spokenAt-.18);
    const end=Math.min(e.dur-.85,voice+.10), max=3.65, min=2.4;
    let dur=Math.min(max,end-at);
    const b=e.proof;
    // Hành trình: cảnh di chuyển chạy cạnh tuyến trên bản đồ thay vì cắt mất tuyến.
    if((mode==='journey'||mode==='migration'||mode==='trade') && b?.action==='route' && ['harbor','caravan','railway','voyage'].includes(art.kind)){
      const near = Math.abs(at-b.at) < 3.2;
      if(near)at=Math.max(at,b.at+.25);
      dur=Math.min(max,end-at);
      if(dur>=min)return {kind:art.kind,at,dur,cue:art.cue,chosen:!!art.chosen,editorial:true,inset:true,layout:'journey',shout:''};
    }
    if(b && at<b.at+b.dur+.18 && at+dur>b.at-.18) {
      const before=b.at-.18-at, after=b.at+b.dur+.18;
      if(before>=min) dur=Math.min(dur,before);
      else if(after-at<=1.8 && end-after>=min) {at=after;dur=Math.min(max,end-at);}
      else if (b.action!=='compare' && b.at+2.15+.18<end-min && at>=b.at-.2) {
        // Cho địa danh / tuyến có tối thiểu 2,15 giây hiện riêng trước khi lên ảnh.
        const afterSmall=b.at+2.15+.18;
        e.proof={...b,dur:2.15};
        at=afterSmall;dur=Math.min(max,end-at);
      } else {
        const insetDur=Math.min(max,end-at);
        if(insetDur>=min) return {kind:art.kind, at,dur:insetDur, cue:art.cue, chosen:!!art.chosen, editorial:true, inset:true, shout:''};
        return null;
      }
    }
    return dur>=min ? {kind:art.kind,at,dur,cue:art.cue,chosen:!!art.chosen,editorial:true,layout:mode,shout:''} : null;
  }

  function visualOf(raw, narration, markers, routes) {
    const b = raw && typeof raw === 'object' ? raw : {};
    const action = String(b.action || '');
    if (!['place','route','compare'].includes(action)) return null;
    const cue = flat(b.cue).slice(0,120), i = Number(b.index);
    if (cue.length < 5 || !narration.toLocaleLowerCase().includes(cue.toLocaleLowerCase())) return null;
    if (action !== 'compare' && (!Number.isInteger(i) || i < 1 || i > (action === 'place' ? markers.length : routes.length))) return null;
    return { action, cue, ...(action === 'compare' ? {} : { index:i }) };
  }
  function mapProof(era, prev, mode) {
    if (mode === 'classic') return null;
    const keys = e => new Map((e?.realms || []).flatMap(r => (r.units || []).map(k => [k, ['conflict','borders'].includes(mode) ? r.name : r.name + '|' + r.color])));
    let differ = false;
    if (prev) {
      const a=keys(prev), b=keys(era);
      differ = [...a].some(([k,v]) => b.get(k) !== v) || [...b].some(([k,v]) => a.get(k) !== v);
    }
    let v = era.visual;
    if (v?.action === 'compare' && !differ) v = null;
    if ((mode === 'compare'||mode==='borders') && differ && v?.action !== 'compare') v = { action:'compare', cue:'' };
    if(mode==='migration'&&era.migrationLegs?.length){const b=era.migrationLegs[era.visual?.action==='route'?era.visual.index-1:0]||era.migrationLegs[0];return {action:'route',index:b.index,cue:b.cue,at:b.at,dur:b.dur};}
    if ((mode === 'journey'||mode==='migration'||mode==='trade') && era.routes.length && v?.action !== 'route') {
      const cue = era.narration.match(/(?:\b(?:set sail|sea route|new route|crossed|sailed|departed|ferry|voyage|trade route|überquerte|segelte|traversa|route maritime)\b|отплы|переправ)/iu)?.[0] || '';
      v = { action:'route', index:1, cue };
    }
    if (!v) {
      const low = era.narration.toLocaleLowerCase();
      const candidates = era.markers.map((m,i) => ({ action:'place', index:i+1, cue:m.name, pos:m.name.length >= 4 ? low.indexOf(m.name.toLocaleLowerCase()) : -1 }))
        .filter(m => m.pos >= 0).sort((a,b) => a.pos - b.pos || b.cue.length - a.cue.length);
      v = candidates[0] || (differ && mode === 'turning' ? {action:'compare',cue:''} : null);
    }
    if(mode==='conflict') return differ ? {action:'control', index:0, cue:era.historyCue, at:era.historyAt, dur:Math.min(3.1,era.dur-era.historyAt)} : null;
    if(mode==='city' && era.markers.length && v?.action!=='place'){
      v={action:'place',index:1,cue:era.markers[0].name};
    }
    if(!v && mode==='borders' && differ)v={action:'compare',cue:''};
    if(!v)return null;
    const q = era.narration.toLocaleLowerCase(), pos = v.cue ? q.indexOf(v.cue.toLocaleLowerCase()) : -1;
    const fraction = pos >= 0 ? pos / Math.max(1,q.length) : (v.action==='control' ? .10 : v.action === 'compare' ? .46 : .22);
    // Dùng đúng thời lượng giọng thật, vị trí trong câu ước tính theo chữ như phụ đề.
    const at = clamp(LEAD + era.voice * fraction, .9, Math.max(.9, era.dur - 2.9));
    const dur = Math.min(v.action === 'route' ? (mode==='migration'?7.2:4.1) : v.action === 'compare' ? 4.3 : 3.1, era.dur - at - .55);
    return dur >= 1.8 ? { action:v.action, index:(v.index || 1)-1, cue:v.cue, at, dur } : null;
  }

  // ---------- Chuẩn hóa kịch bản ----------
  // raw: object kịch bản (do Muse viết hoặc người dùng sửa). geo: chỉ mục từ maphist-geo (có thể null khi chỉ cần kiểm tra chữ).
  // Trả về { script, issues:[{era, text}] }: script đã sạch (luôn dựng được), issues là cảnh báo cho người dùng sửa.
  function normalizeScript(raw, geo) {
    const issues = [];
    const src = raw && typeof raw === 'object' ? raw : {};
    const mode = storyModeOf(src.storyMode);
    const country = flat(src.country).slice(0, 80);
    const main = geo && country ? (geo.resolve(country) || [])[0] : null;
    const mainA3 = main ? main.a3 : '';
    if (geo && country && !main) issues.push({ era: 0, text: `Không nhận ra nước «${country}» trong dữ liệu bản đồ.` });
    const eras = [];
    const scriptKind = kindOf({ kind: src.kind, storyMode:src.storyMode, title: flat(src.title), subtitle: flat(src.subtitle) });
    const list = Array.isArray(src.eras) ? src.eras : [];
    list.forEach((e, idx) => {
      if (!e || typeof e !== 'object') return;
      const n = idx + 1;
      const year = num(e.year);
      const narration = flat(e.narration).slice(0, 900);
      if (year == null) { issues.push({ era: n, text: `Giai đoạn ${n}: thiếu năm.` }); }
      if (words(narration) < 8) issues.push({ era: n, text: `Giai đoạn ${n}: lời đọc quá ngắn.` });
      const markerYear = year == null ? (eras.length ? eras.at(-1).year + 10 : 0) : Math.round(year);
      const realms = [];
      (Array.isArray(e.realms) ? e.realms : []).slice(0, src.theme === 'docu' ? 10 : 6).forEach((r, ri) => {   // tài liệu tối tô cả khu vực nhiều nước nên cho tới 10 thế lực
        if (!r || typeof r !== 'object') return;
        const name = flat(r.name).slice(0, 60) || `Realm ${ri + 1}`;
        const regions = (Array.isArray(r.regions) ? r.regions : typeof r.regions === 'string' ? r.regions.split(/[;,]/) : []).map(flat).filter(Boolean).slice(0, 60);
        const circles = (Array.isArray(r.circles) ? r.circles : []).map(c => {
          const at = Array.isArray(c && c.at) ? c.at.map(v => num(v)) : [];
          const km = num(c && c.km);
          return at.length === 2 && at.every(v => v != null) && km ? { at: [clamp(at[0], -180, 180), clamp(at[1], -85, 85)], km: clamp(Math.round(km), 20, 6000) } : null;
        }).filter(Boolean).slice(0, 12);
        const color = hex(r.color, PALETTE[ri % PALETTE.length]);
        const colors = (Array.isArray(r.colors) ? r.colors : []).map(c => hex(c, '')).filter(Boolean).slice(0, 3);
        const flag = FLAGS.includes(String(r.flag)) ? String(r.flag) : (colors.length > 1 ? 'h' : 'solid');
        const units = [], unknown = [];
        if (geo) {
          for (const name2 of regions) {
            const hit = geo.resolve(name2, mainA3);
            if (!hit) { unknown.push(name2); continue; }
            for (const u of hit) if (!units.includes(u.key)) units.push(u.key);
          }
          for (const c of circles) { const k = Geo.blobKey(c.at[0], c.at[1], c.km); if (!units.includes(k)) units.push(k); }
          if (unknown.length) issues.push({ era: n, text: `Giai đoạn ${n} · «${name}»: không tìm thấy vùng ${unknown.slice(0, 6).join(', ')}${unknown.length > 6 ? '…' : ''}.` });
          if (!units.length) issues.push({ era: n, text: `Giai đoạn ${n} · «${name}»: chưa có vùng nào để tô.` });
        }
        const banner = mode==='conflict' ? historyBanner(r.banner,markerYear) : null;
        const people=['conflict','empire'].includes(mode)||scriptKind==='empire'?peopleOf(r.people,markerYear):null;
        realms.push({ ...(mode==='conflict'?{banner}:{}), ...(people?{people}:{}), name, regions, circles, color, colors: colors.length ? colors : [color], flag, mood: MOODS.includes(String(r.mood)) ? String(r.mood) : 'happy', face: r.face === true || r.face === 'true' || (r.face == null && ri === 0), hatch: (r.hatch === true || r.hatch === 'true') && colors.length > 1, units, unknown });   // hatch: vùng tranh chấp / chiếm đóng, kiểu tài liệu tối tô gạch chéo hai màu
      });
      const markers = (Array.isArray(e.markers) ? e.markers : []).slice(0, 6).map(m => {
        if (!m || typeof m !== 'object') return null;
        const at = Array.isArray(m.at) ? m.at.map(v => v==null || (typeof v==='string'&&!v.trim()) ? null : num(v)) : [];
        if (at.length !== 2 || at.some(v => v == null) || (mode==='city' && (Math.abs(at[0])>180 || Math.abs(at[1])>85))) return null;
        const type = ['conflict','empire'].includes(mode) && m.type==='battle' ? 'city' : MARKERS.includes(String(m.type)) ? String(m.type) : 'city';
        return { type, name: flat(m.name).slice(0, 28), at: [clamp(at[0], -180, 180), clamp(at[1], -85, 85)], ...(CITY_SITES.includes(m.site)?{site:m.site, ...(mode==='city'?{cue:flat(m.cue).slice(0,120), context:flat(m.context).slice(0,68), form:SITE_FORMS.includes(m.form)?m.form:'unknown'}:{})}:{}) };
      }).filter(Boolean);
      const inputRoutes = (Array.isArray(e.routes) ? e.routes : []).slice(0, 3);
      const routes = mode==='migration'?inputRoutes.map(r=>migrationRoute(r,markerYear)).filter(Boolean):inputRoutes.map(r => {
        const coord=v=>v==null||(typeof v==='string'&&!v.trim())?null:num(v);
        const rawPts=Array.isArray(r&&r.points)?r.points.slice(0,12):[];
        const pts=rawPts.map(p=>Array.isArray(p)&&p.length===2?p.map(coord):null).filter(p=>p&&p.every(v=>v!=null));
        if(pts.length<2)return null;
        if(mode==='empire'){
          if(r.ship!==true || pts.length!==rawPts.length || pts.some(([x,y])=>Math.abs(x)>180||Math.abs(y)>85) ||
             pts.some((p,i)=>i>0&&Math.abs(p[0]-pts[i-1][0])>180) ||
             !pts.some(p=>p[0]!==pts[0][0]||p[1]!==pts[0][1]))return null;
          return {points:pts,ship:true,label:flat(r.label).slice(0,42)};
        }
        if(mode==='trade'){
          if(pts.length!==rawPts.length||pts.some(p=>Math.abs(p[0])>180||Math.abs(p[1])>85)||
             !pts.some(p=>p[0]!==pts[0][0]||p[1]!==pts[0][1])||
             pts.some((p,i)=>i>0&&Math.abs(p[0]-pts[i-1][0])>180))return null;
          const transport=TRADE_TRANSPORTS.includes(r.transport)?r.transport:[true,'true'].includes(r.ship)?'sea':[false,'false'].includes(r.ship)?'land':'unknown';
          const goods=flat(r.goods).slice(0,48), effect=flat(r.effect).slice(0,88), source=flat(r.source).slice(0,120);
          return {points:pts,transport,ship:transport==='sea',label:flat(r.label).slice(0,42),from:flat(r.from).slice(0,48),to:flat(r.to).slice(0,48),cue:flat(r.cue).slice(0,120),
            ...(goods?{goods}:{}), ...(effect?{effect}:{}), ...(source?{source}:{})};
        }
        return {points:pts.map(p=>[clamp(p[0],-180,180),clamp(p[1],-85,85)]),ship:r.ship!==false,...(r.settled===true?{settled:true}:{}),...(r.cart===true&&r.ship===false?{cart:true}:{}),...(flat(r.label)?{label:flat(r.label).slice(0,42)}:{})};
      }).filter(Boolean);
      if(mode==='trade'&&inputRoutes.length>routes.length)issues.push({era:n,text:`Giai đoạn ${n}: tuyến thương mại thiếu tọa độ hợp lệ hoặc cần chia tại đường đổi ngày.`});
      if(mode==='migration'){
        if(!routes.length && e.routesNeeded!==false) issues.push({era:n,text:`Giai đoạn ${n}: chưa có tuyến di cư hợp lệ. Thêm điểm đi và điểm đến trong «Đoàn người & tuyến di cư».`});
        if(inputRoutes.length>routes.length)issues.push({era:n,text:`Giai đoạn ${n}: đã bỏ tuyến không hợp lệ hoặc băng qua đường đổi ngày chưa được chia chặng.`});
        if(routes.some(r=>r.transport==='unknown'))issues.push({era:n,text:`Giai đoạn ${n}: có tuyến thiếu phương tiện; chỉ hiện đường đi, không vẽ đoàn người hoặc tàu.`});
      }
      const view = e.view && typeof e.view === 'object' ? { lon: num(e.view.lon), lat: num(e.view.lat), span: num(e.view.span) } : null;
      eras.push({
        year: markerYear,
        ...(mode==='conflict'?{historyLook:historyLook(e.historyLook), historyCue:flat(e.historyCue).slice(0,120),
          ...(Array.isArray(e.opponents)?{opponents:[...new Set(e.opponents.slice(0,2).map(name=>realms.find(r=>r.name===flat(name))?.name).filter(Boolean))]}:{})}:{}),
        ...(mode==='migration'?{routesNeeded:e.routesNeeded!==false,migrationStory:migrationStory(e.migrationStory,narration)}:{}),
        title: flat(e.title).slice(0, 48) || `Era ${n}`,
        caption: flat(e.caption).slice(0, 150) || flat(narration).split(/(?<=[.!?])\s/)[0].slice(0, 150),
        narration,
        population: scriptKind === 'war' || scriptKind === 'explore' ? 0 : num(e.population) > 0 ? Math.round(num(e.population)) : 0,   // chiến tranh: số dân không phải điều cần kể (Muse hay ghi một con số đứng yên cả 80 năm)
        icon: ['conflict','empire'].includes(mode)&&e.icon==='swords' ? 'flag' : ICONS.includes(String(e.icon)) ? String(e.icon) : '',
        scene: ['conflict','empire'].includes(mode) && e.scene==='battle' ? '' : SCENES.includes(String(e.scene)) ? String(e.scene) : String(e.scene) === 'none' ? 'none' : '',
        shout: flat(e.shout).slice(0, 22),
        realms, markers, routes:mode==='conflict'?[]:routes, visual: visualOf(e.visual, narration, markers, routes), illustration: illustrationOf(e.illustration,narration),
        view: view && view.lon != null && view.lat != null && view.span > 0 ? { lon: clamp(view.lon, -180, 180), lat: clamp(view.lat, -80, 80), span: clamp(view.span, 3, 340) } : null
      });
    });
    if (!eras.length) issues.push({ era: 0, text: 'Kịch bản chưa có giai đoạn nào.' });
    if (geo && scriptKind === 'war') tidyWar(eras, geo);
    if (eras.length >= 3 && eras[0].population && eras.every(e => e.population === eras[0].population)) eras.forEach(e => { e.population = 0; });   // cùng một con số ở mọi giai đoạn = Muse không có số liệu thật: không hiện
    return {
      script: { kind: scriptKind, storyMode: storyModeOf(src.storyMode), lang: langOf(src.lang).id, theme: THEMES.includes(src.theme) ? src.theme : 'cartoon', title: flat(src.title).slice(0, 120) || 'History', subtitle: flat(src.subtitle).slice(0, 120), hook: flat(src.hook).slice(0, 60), headline: flat(src.headline).slice(0, 100), figure: flat(src.figure).slice(0, 160), country, outro: flat(src.outro).slice(0, 120), eras },
      issues
    };
  }

  // ---------- Góc nhìn camera ----------
  // Camera = { lon, lat, span }: điểm địa lý ở tâm vùng nhìn (W/2, CY) và số độ kinh tuyến trải hết bề ngang W.
  function fit(bb, pad = 1.18, lay = LAYOUTS['16:9']) {
    const [x0, y0] = mer(bb[0], bb[1]), [x1, y1] = mer(bb[2], bb[3]);
    const dx = Math.max(x1 - x0, .02), dy = Math.max(y1 - y0, .02);
    const S = Math.min(lay.FIT_W / (dx * pad), lay.FIT_H / (dy * pad));
    const span = clamp(lay.W / S * 180 / Math.PI, 5, 340);
    return { lon: clamp((bb[0] + bb[2]) / 2, -180, 180), lat: clamp(unmerLat((y0 + y1) / 2), -80, 80), span };
  }
  const merge = (a, b) => !a ? b : [Math.min(a[0], b[0]), Math.min(a[1], b[1]), Math.max(a[2], b[2]), Math.max(a[3], b[3])];
  function unitBox(geo, key) {
    const b = Geo.parseBlob(key);
    if (b) { const dLat = b.km / 111, dLon = b.km / (111 * Math.max(.2, Math.cos(b.lat * Math.PI / 180))); return [b.lon - dLon, b.lat - dLat, b.lon + dLon, b.lat + dLat]; }
    const u = geo.units.get(key);
    return u ? bigRingsBox(u) : null;
  }
  // Hộp bao quanh phần chính của đơn vị (bỏ các đảo xa nhỏ để camera không bị kéo ra quá rộng, ví dụ Pháp và Guyane).
  function bigRingsBox(u) {
    const rings = u.rings.map(r => ({ bb: r.bb, size: (r.bb[2] - r.bb[0]) * (r.bb[3] - r.bb[1]) }));
    const max = Math.max(...rings.map(r => r.size));
    let box = null;
    for (const r of rings) if (r.size >= max * .04) box = merge(box, r.bb);
    return box || u.bb;
  }
  function viewFor(era, geo, mainUnit, kind = '', theme = '', lay = LAYOUTS['16:9']) {
    if (era.view) return era.view;
    if (theme === 'docu') {          // tài liệu tối: camera zoom sát vào nơi xảy ra sự kiện (địa danh, tuyến đường); không có thì ôm các thế lực chính (face / gạch chéo); các nước láng giềng chỉ lấp nền quanh khung
      const pts = [...era.markers.map(m => m.at), ...era.routes.flatMap(r => r.points)];
      if (pts.length) { let b = null; for (const q of pts) b = merge(b, [q[0], q[1], q[0], q[1]]); const v = fit(b, 1.75, lay); return { ...v, span: clamp(v.span, 14, 150) }; }
      let b = null;
      for (const r of era.realms) if (r.face || r.hatch) for (const key of r.units) { const ub = unitBox(geo, key); if (ub) b = merge(b, ub); }
      if (b) { const v = fit(b, 1.3, lay); return { ...v, span: clamp(v.span, 14, 150) }; }
    }
    if (kind === 'explore') {        // khám phá: camera chạy theo hành trình — khung ôm các tuyến đường và địa danh của giai đoạn (không ôm cả lãnh thổ thế lực), mỗi giai đoạn một khung khác nhau
      const pts = [...(era.markers || []).map(m => m.at), ...(era.routes || []).flatMap(r => r.points)];
      if (pts.length >= 2) { let b = null; for (const q of pts) b = merge(b, [q[0], q[1], q[0], q[1]]); const v = fit(b, 1.45, lay); return { ...v, span: clamp(v.span, 22, 220) }; }
    }
    if (kind === 'ancient') {        // cổ đại: vẫn ôm vùng văn minh nhưng không zoom quá sát (còn thấy dòng sông, biển quanh đó)
      const v = viewFor(era, geo, mainUnit, '', '', lay); return { ...v, span: clamp(v.span, 12, 200) };
    }
    if (kind === 'war') {            // chiến tranh: khung hình bám các điểm giao tranh / tuyến hành quân của giai đoạn (không ôm cả hai phe trải khắp bản đồ), nhưng không zoom quá sát
      const pts = [...(era.markers || []).map(m => m.at), ...(era.routes || []).flatMap(r => r.points)];
      if (pts.length >= 2) { let b = null; for (const q of pts) b = merge(b, [q[0], q[1], q[0], q[1]]); const v = fit(b, 1.6, lay); return { ...v, span: clamp(v.span, 18, 120) }; }
    }
    const box = eraBox(era, geo, mainUnit);
    return box ? fit(box, 1.18, lay) : { lon: 10, lat: 25, span: 300 };
  }
  // Hộp bao mọi thế lực, địa danh và tuyến đường của một giai đoạn.
  function eraBox(era, geo, mainUnit) {
    let box = null;
    for (const realm of era.realms) for (const key of realm.units) { const b = unitBox(geo, key); if (b) box = merge(box, b); }
    for (const m of era.markers) box = merge(box, [m.at[0], m.at[1], m.at[0], m.at[1]]);
    for (const r of era.routes) for (const p of r.points) box = merge(box, [p[0], p[1], p[0], p[1]]);
    if (!box && mainUnit) box = bigRingsBox(mainUnit);
    return box;
  }
  const WORLD_VIEW = { lon: 10, lat: 28, span: 330 };

  // ---------- Cảnh minh hoạ chèn giữa giai đoạn ----------
  // Cảnh do Muse chọn (era.scene) hoặc tự suy ra từ biểu tượng / ký hiệu của giai đoạn; không chèn khi giai đoạn quá ngắn hoặc trùng cảnh liền trước.
  // Mỗi dạng chủ đề chỉ dùng các cảnh hợp với nó (build = công trường kim tự tháp, arrival = đảo nhiệt đới, volcano = núi lửa, voyage = tàu buồm…).
  // Cảnh không hợp thì đổi sang trận đánh nếu giai đoạn có giao tranh, không thì bỏ cảnh. Dạng «country» dùng đủ.
  const KIND_SCENES = {
    war: ['battle', 'court', 'market', 'voyage'],
    explore: ['voyage', 'arrival', 'market', 'battle'],
    ancient: ['build', 'market', 'court', 'volcano', 'battle'],
    empire: ['battle', 'court', 'market', 'build', 'voyage'],
    dynasty: ['court', 'battle', 'build', 'market'],
    independence: ['battle', 'court', 'market', 'voyage', 'arrival']
  };
  function sceneKindOf(e, prev, kindOfScript = '') {
    if (e.scene === 'none') return '';
    const has = type => (e.markers || []).some(m => m.type === type);
    const fight = e.icon === 'swords' || has('battle'), allow = KIND_SCENES[kindOfScript] || SCENES;
    const fix = k => allow.includes(k) ? k : fight ? 'battle' : '';
    if (SCENES.includes(e.scene)) return fix(e.scene);
    let kind = '';
    if (fight) kind = 'battle';
    else if (e.icon === 'crown' || has('capital')) kind = 'court';
    else if (e.icon === 'sail' || (e.routes || []).some(r => r.ship) || has('ship')) kind = 'voyage';
    else if (e.icon === 'castle' || has('castle') || has('temple')) kind = 'build';
    else if (e.icon === 'flag' || e.icon === 'star') kind = kindOfScript === 'independence' ? 'court' : e.icon === 'flag' ? 'market' : '';
    else if (e.icon === 'scroll' && kindOfScript === 'dynasty') kind = 'court';
    kind = fix(kind);
    return kind && prev && prev.cut && prev.cut.kind === kind && !prev.cut.chosen ? '' : kind;
  }
  function cutOf(e, prev, lang, kindOfScript = '') {
    const kind = sceneKindOf(e, prev, kindOfScript);
    if (!kind) return null;
    const settle = TIMING.growDelay + TIMING.grow + .7;                 // sau khi lãnh thổ mọc xong
    let dur = clamp(e.dur * .3, 2.6, 3.8), at = Math.max(settle, e.dur * .4);
    if (at + dur > e.dur - 1.1) dur = e.dur - 1.1 - at;
    if (dur < 2.4) return null;
    const shouts = (strings(lang).shouts || {});
    return { kind, at, dur, shout: e.shout || shouts[kind] || '', chosen: SCENES.includes(e.scene) && e.scene === kind };
  }

  // Ước lượng thời gian đọc (giây) khi chưa có giọng thật.
  const speakSeconds = text => Math.max(2, words(text) / WORDS_PER_SECOND);

  // durations: số giây giọng đọc từng giai đoạn (nếu có). Trả về dòng thời gian đầy đủ để vẽ.
  // A spotlight illustrates only a declared route, typed site or a demonstrably
  // reassigned unit. Map geometry is not inferred from the illustration.
  const SPOTLIGHT_LABELS = {
    sea:'Hàng qua cảng',land:'Chặng vận chuyển đường bộ',rail:'Đường sắt',market:'Trao đổi ở chợ',
    bridge:'Cây cầu',port:'Bến cảng',district:'Khu phố',change:'Phần đất đổi chủ',treaty:'Văn kiện'
  };
  const SITE_FORMS=['unknown','wood','stone','iron','modern'];
  const TRADE_TRANSPORTS=['land','sea','rail','unknown'];
  const TRADE_MARKET=/(?<![\p{L}])(?:marketplace|open.air market|market stalls?|sold (?:at|in) the market|chợ|marktplatz|marché|рынок)(?![\p{L}])/iu;
  function borderChanges(prev,next,geo){
    if(!prev||!next||!geo?.units)return [];
    const ownership=era=>{
      const out=new Map();
      for(const r of era.realms||[])for(const k of r.units||[]){
        if(!geo.units.has(k))continue;
        if(r.hatch || out.has(k)&&out.get(k)?.name!==r.name)out.set(k,null);
        else if(!out.has(k))out.set(k,r);
      }
      return out;
    };
    const a=ownership(prev),b=ownership(next);
    const tooCoarse=new Set([...a.keys(),...b.keys()].map(k=>geo.units.get(k)).filter(x=>x?.kind==='province').map(x=>x.a3));
    return [...a].flatMap(([k,old])=>{
      const unit=geo.units.get(k),after=b.get(k);
      if(!old||!after||old.name===after.name||!unit?.name||(unit.kind==='country'&&tooCoarse.has(unit.a3)))return [];
      return [{key:k,region:unit.name,before:old.name,after:after.name,beforeColor:old.color,afterColor:after.color,area:unit.area||0}];
    }).sort((x,y)=>y.area-x.area||x.region.localeCompare(y.region)).slice(0,12).map(({area,...x})=>x);
  }
  function tradeFlowOf(e) {
    const q=e.narration.toLocaleLowerCase(), voice=Math.max(0,e.voice||0);
    const flow=[];
    for(const [routeIndex,r] of e.routes.entries()){
      if(!r.goods||!r.from||!r.to||r.from.toLocaleLowerCase()===r.to.toLocaleLowerCase())continue;
      const beat=e.spotlights?.find(f=>f.routeIndex===routeIndex);
      const cue=(r.cue||'').toLocaleLowerCase(), p=cue.length>=4?q.indexOf(cue):-1;
      const at=clamp(p>=0?LEAD+voice*p/Math.max(1,q.length):beat?.at??(1.1+.65*routeIndex),.25,Math.max(.25,e.dur-1.65));
      const end=Math.min(at+3.5,e.dur-.30);
      const effect=r.source&&r.effect&&!/[\p{N}%‰]/u.test(r.effect)?r.effect:'';
      flow.push({routeIndex,goods:r.goods,from:r.from,to:r.to,transport:r.transport,at,end,effect,source:effect?r.source:''});
    }
    return flow.sort((a,b)=>a.at-b.at||a.routeIndex-b.routeIndex).map((leg,i,legs)=>{
      const next=legs[i+1];
      return {...leg,handoff:!!next&&next.from.toLocaleLowerCase()===leg.to.toLocaleLowerCase()&&next.goods.toLocaleLowerCase()===leg.goods.toLocaleLowerCase()};
    });
  }
  function spotlightsOf(e,prev,mode,geo){
    const q=e.narration.toLocaleLowerCase(), voice=Math.max(0,e.voice||0);
    const pos=cue=>cue?.length>=3 ? q.indexOf(cue.toLocaleLowerCase()) : -1;
    const candidates=[], wants=cue=>{const i=pos(cue);return i>=0?LEAD+voice*i/Math.max(1,q.length):null;};
    if(e.scene==='none')return []; // explicit choice not to add a cutaway
    if(mode==='trade'){
      for(const [index,r] of e.routes.entries()){
        if(!['land','sea','rail'].includes(r.transport))continue;
        const cue=[r.cue,r.label,r.from,r.to].find(x=>pos(x)>=0)||'';
        candidates.push({variant:r.transport,title:r.goods||r.label||r.from||r.to||'',cue,want:wants(cue)??(e.proof?.action==='route'&&e.proof.index===index?e.proof.at:null),
          routeIndex:index, anchor:r.points.at(-1),detail:{goods:r.goods||r.label,from:r.from,to:r.to,transport:r.transport}});
      }
      const cut=e.cut, explicit=cut?.kind==='market'&&cut?.cue&&pos(cut.cue)>=0;
      const rawMatch=!explicit&&TRADE_MARKET.exec(e.narration);
      const m=rawMatch&&!/(?:\bnot\b|\bnever\b|\bwithout\b|không có)\s[^.!?]{0,36}$/iu.test(e.narration.slice(0,rawMatch.index))?rawMatch:null;
      if(explicit||m){
        const cue=explicit?cut.cue:m[0];
        const marked=e.markers.find(x=>pos(x.name)>=0);
        const goodsAtMarket=marked?.name ? e.routes.find(r=>r.goods&&r.to.toLocaleLowerCase()===marked.name.toLocaleLowerCase()) : null;
        candidates.push({variant:'market',title:marked?.name||'',cue,want:wants(cue),anchor:marked?.at,detail:{goods:goodsAtMarket?.goods||'',from:goodsAtMarket?.from||'',to:goodsAtMarket?.to||'',transport:'market'}});
      }
    }else if(mode==='city'){
      for(const [index,m] of e.markers.entries()){
        if(!m.site)continue;
        const cue=[m.cue,m.name].find(x=>pos(x)>=0)||'';
        candidates.push({variant:m.site,title:m.name,cue,want:wants(cue)??(e.proof?.action==='place'&&e.proof.index===index?e.proof.at:null),
          anchor:m.at,markerIndex:index,detail:{site:m.site,context:m.context||'',form:m.form||'unknown'}});
      }
    }else if(mode==='borders'){
      const changes=borderChanges(prev,e,geo);
      const markedTreaty=e.cut?.kind==='treaty'&&e.cut.cue&&pos(e.cut.cue)>=0;
      if(changes.length||markedTreaty){
        const p=e.proof;
        candidates.push({variant:markedTreaty?'treaty':'change',title:markedTreaty?'':changes[0].region,
          cue:markedTreaty?e.cut.cue:p?.cue||'',want:markedTreaty?wants(e.cut.cue):p?.at??null,
          detail:{changes,beforeYear:prev?.year,afterYear:e.year}});
      }
    }
    if(candidates.length===0||e.dur<4)return [];
    // Prefer narration evidence, then fill with declared data in chronological order.
    candidates.sort((a,b)=>(a.want??Infinity)-(b.want??Infinity));
    const take=candidates.slice(0,e.dur>=10?3:2);
    const dur=Math.min(4.5,Math.max(2.4,(e.dur-1.5)/take.length-.27));
    const gap=.23;
    let end=.66-gap;
    return take.map((x,i)=>{
      const head=end+gap;
      const last=e.dur-.39-dur-(take.length-1-i)*(dur+gap);
      const at=Math.max(head,Math.min(last,x.want??(i?head:1.15)));
      end=at+dur;
      const {want,...rest}=x;
      return {...rest,at,dur,index:i};
    });
  }

  // Open on the factual visual that exists in this particular story, not on a fixed opening scene.
  function openingOf(eras,mode){
    if(!isVideoFormat(mode))return null;
    const candidates=[];
    for(const [index,e] of eras.entries()){
      const p=e.proof;
      if(mode==='migration'){
        for(const leg of e.migrationLegs||[]){
          if(leg.transport==='unknown')continue;
          const hasCue=leg.cue&&e.narration.toLocaleLowerCase().includes(leg.cue.toLocaleLowerCase());
          candidates.push({index,kind:'route',at:leg.at,dur:leg.dur,score:13+(leg.from&&leg.to?4:0)+(hasCue?3:0)-index*1.5-leg.index*.35});
        }
        continue;
      }
      for(const it of e.spotlights||[]){
        if(mode==='borders'&&it.variant==='change'&&p?.action==='compare')continue;  // show the map wipe itself
        candidates.push({index,kind:'spotlight',spotlightIndex:it.index,at:it.at,dur:it.dur,score:13+(it.cue?4:0)-index*1.5-it.index*.3});
      }
      if((mode==='empire'||mode==='city') && e.cut?.editorial && e.cut.cue && !e.cut.inset){
        candidates.push({index,kind:'illustration',at:e.cut.at,dur:e.cut.dur,score:11+(e.cut.chosen?5:0)-index*1.5});
      }
      if(!p)continue;
      if((mode==='conflict'&&p.action!=='control')||(mode==='borders'&&p.action!=='compare'))continue;
      candidates.push({index,kind:p.action,at:p.at,dur:p.dur,score:10+(p.cue?3:0)+(p.dock?5:0)-index*1.5});
    }
    return candidates.sort((a,b)=>b.score-a.score||a.index-b.index)[0]||null;
  }
  function compile(script, geo, { durations = [], fps = 30, minEra = MIN_ERA, aspect = '16:9' } = {}) {
    const lay = layoutOf(aspect);
    const mainHit = geo && script.country ? (geo.resolve(script.country) || [])[0] : null;
    const lang = langOf(script.lang).id;
    const eras = script.eras.map((e, i) => {
      const voice = num(durations[i]) > 0 ? num(durations[i]) : speakSeconds(e.narration);
      return { ...e, index: i, voice, dur: Math.max(minEra, LEAD + voice + TAIL), label: yearLabel(e.year, lang) };
    });
    const storyMode = storyModeOf(script.storyMode);
    eras.forEach((e, i) => {
      const prev = eras[i-1] || null;
      if(storyMode==='conflict'){
        const q=e.narration.toLocaleLowerCase(), cue=(e.historyCue||'').toLocaleLowerCase();
        const i=cue.length>=5?q.indexOf(cue):-1;
        e.historyAt=prev ? (i>=0 ? clamp(LEAD+e.voice*i/Math.max(1,q.length),LEAD,e.dur-.65) : 1.05) : 0;
      }
      if(storyMode==='migration'){
        e.proof=e.visual;
        e.migrationLegs=migrationLegs(e);
        if(e.migrationStory){
          const q=e.narration.toLocaleLowerCase(), cue=e.migrationStory.cue.toLocaleLowerCase(), idx=q.indexOf(cue);
          if(idx<0)e.migrationStory=null;
          else {
            const at=clamp(LEAD+e.voice*idx/Math.max(1,q.length),LEAD,Math.max(LEAD,e.dur-.72));
            e.migrationStory={...e.migrationStory,at,dur:Math.min(4.4,e.dur-at)};
          }
        }
      }
      if(storyMode==='empire'){
        const clean=e.narration.replace(/[^.!?…]*(?:\b(?:never|did not|without|imagined|might have)\b)[^.!?…]*/giu,m=>' '.repeat(m.length));
        if(!/\b(?:merchants|traders|envoys|delegation|ferry|trade ship)\b|thương nhân|sứ đoàn|tàu buôn/iu.test(clean) ||
           !/\b(?:arriv\w*|dock\w*|came ashore|sailed)\b|cập (?:cảng|bến)|đến cảng/iu.test(clean))e.routes=[];
      }
      e.proof = mapProof(e, prev, storyMode);
      e.cut = (storyMode !== 'classic' || e.illustration || script.kind==='empire' ? artCut(e,prev,storyMode) : null) || (storyMode === 'classic' ? cutOf(e, prev, lang, KINDS.includes(script.kind) ? script.kind : '') :
        storyMode!=='conflict' && !e.proof && SCENES.includes(e.scene) && e.scene !== prev?.cut?.kind ? cutOf(e, prev, lang, script.kind) : null);
      if(['trade','borders','city'].includes(storyMode)){
        e.spotlights=spotlightsOf(e,prev,storyMode,geo);
        if(storyMode==='trade')e.tradeFlow=tradeFlowOf(e);
        if(e.spotlights.length)e.cut=null; // don't repeat the same generic illustration over the new scene
      }
    });
    const introEnd = isVideoFormat(storyMode) ? 1.9 : INTRO;
    let t = introEnd;
    for (const e of eras) { e.start = t; e.end = t + e.dur; t = e.end; e.userView = Boolean(e.view); if (geo) e.view = viewFor(e, geo, mainHit, KINDS.includes(script.kind) ? script.kind : '', script.theme, lay); else e.view = e.view || { ...WORLD_VIEW }; }
    // Đế chế / Độc lập: camera ĐỨNG YÊN cả video, ôm toàn bộ phạm vi qua mọi giai đoạn — nhờ vậy người xem THẤY lãnh thổ lớn lên / thu lại (hoặc vùng đòi độc lập) thay vì bản đồ trượt theo.
    if (geo && script.theme !== 'docu' && (script.kind === 'empire' || script.kind === 'independence') && eras.length > 1 && !eras.some(e => e.userView)) {
      let box = null; for (const e of eras) box = merge(box, eraBox(e, geo, mainHit) || [0, 0, 0, 0]);
      if (box && box[2] > box[0]) { const v = fit(box, 1.12, lay), view = { ...v, span: clamp(v.span, 24, 300) }; if (script.kind === 'empire' || view.span <= 140) eras.forEach(e => { e.view = { ...view }; }); }   // độc lập mà bên đô hộ ở tận châu khác (khung > 140°) thì giữ khung riêng từng giai đoạn
    }
    if (geo && (storyMode === 'compare'||storyMode==='borders')) {
      for (let i=1;i<eras.length;i++) {
        const e=eras[i], p=eras[i-1];
        if (e.proof?.action !== 'compare' || e.userView) continue;
        const a=eraBox(e,geo,mainHit), old=eraBox(p,geo,mainHit), b=a&&old ? merge(a,old) : a||old;
        if (b) e.view=fit(b,1.23,lay);
      }
    }
    if(storyMode==='migration'){
      for(const e of eras){
        if(!e.migrationLegs.length||e.userView)continue;
        const b=e.migrationLegs.flatMap(r=>r.points).reduce((a,m)=>merge(a,[m[0],m[1],m[0],m[1]]),null);
        if(b)e.view=fit(b,1.23,lay);
      }
    }
    if(geo&&storyMode==='city') {
      for(const e of eras){
        if(e.userView||!e.markers.length)continue;
        const anchor=e.markers.find(m=>m.type==='capital')||e.markers[0];
        const locations=e.markers.filter(m=>geoKm(m.at,anchor.at)<120);
        const b=locations.reduce((a,m)=>merge(a,[m.at[0],m.at[1],m.at[0],m.at[1]]),null);
        if(b){const v=fit(b,1.65,lay);e.view={...v,span:clamp(v.span,2.4,9)};}
      }
    }
    // Mốc trên thanh thời gian: tối đa 9 mốc rải đều, luôn có giai đoạn đầu và cuối.
    const pick = [];
    if (eras.length) { const n = Math.min(9, eras.length); for (let k = 0; k < n; k++) pick.push(Math.round(k * (eras.length - 1) / Math.max(1, n - 1))); }
    const order = [...new Set(pick)];
    const icons = ['sail', 'crown', 'swords', 'star', 'flag', 'scroll', 'castle', 'person', 'rocket'];
    const milestones = order.map((idx, k) => ({ era: idx, year: eras[idx].year, label: eras[idx].label, icon: eras[idx].icon || icons[k % icons.length] }));
    const outroStart = t;
    return {
      storyMode, kind: KINDS.includes(script.kind) ? script.kind : 'country', lang, theme: THEMES.includes(script.theme) ? script.theme : 'classic', title: script.title, subtitle: script.subtitle, hook: hookOf(script), headline: headlineOf(script), figure: flat(script.figure).slice(0, 160), outro: script.outro, country: script.country, fps, W: lay.W, H: lay.H, CY: lay.CY, aspect: lay === LAYOUTS['9:16'] ? '9:16' : '16:9',
      introEnd, opening:openingOf(eras,storyMode), outroStart, total: outroStart + OUTRO, worldView: { ...WORLD_VIEW },
      eras, milestones,
      focus: mainHit ? mainHit.a3 : ''
    };
  }

  // Nhịp xuất hiện trong mỗi giai đoạn (giây tính từ đầu giai đoạn); bộ vẽ và bộ âm thanh dùng chung để hình và tiếng khớp nhau.
  const TIMING = { growDelay: .3, grow: 2.1, marker0: 1.1, markerStep: .4, count: 1.5, route: 1.4 };
  // Danh sách «tín hiệu» theo giây trong cả video: tiếng (whoosh, tick, swell, pop, boom, ding, splash, coin, tada) và chữ dán (kind 'sticker').
  function cuesOf(tl) {
    const out = [], stick = strings(tl.lang).stickers || {};
    out.push({ t: .12, kind: 'whoosh' }, { t: .5, kind: 'pop' });
    tl.eras.forEach((e, i) => {
      const s = e.start;
      if (i > 0) out.push({ t: s, kind: 'whoosh', gain: .8 });
      for (let k = 1; k <= 12; k++) out.push({ t: s + TIMING.count * (1 - Math.pow(1 - k / 12, 1 / 3)), kind: 'tick' });
      const faces = e.realms.filter(r => r.units.length);
      if (faces.length) out.push({ t: s + TIMING.growDelay, kind: 'swell' });
      if (faces.some(r => r.face)) out.push({ t: s + TIMING.growDelay + TIMING.grow * .45 + .25, kind: 'pop' });
      let stuck = false;
      e.markers.forEach((m, k) => {
        const t = s + (e.proof?.action === 'place' && e.proof.index === k ? e.proof.at : TIMING.marker0 + k * TIMING.markerStep) + .1;
        out.push({ t, kind: m.type === 'battle' ? 'boom' : m.type === 'capital' ? 'ding' : m.type === 'ship' ? 'splash' : 'pop' });
        if (!stuck && stick[m.type]) { stuck = true; out.push({ t: t + .05, kind: 'sticker', era: i, marker: k, text: stick[m.type], dur: 1.8 }); }
      });
      if (e.routes.length) out.push({ t: s + (e.proof?.action === 'route' ? e.proof.at : TIMING.route), kind: 'whoosh', gain: .6 });
      if (e.cut) {
        const a = s + e.cut.at, k = e.cut.kind;
        out.push({ t: a, kind: 'whoosh', gain: .75 }, { t: a + e.cut.dur - .25, kind: 'whoosh', gain: .5 });
        if (k === 'battle' || k === 'volcano') out.push({ t: a + .5, kind: 'boom', gain: .8 }, { t: a + 1.4, kind: 'bam', gain: .7 });
        else if (k === 'voyage' || k === 'arrival' || k === 'harbor') out.push({ t: a + .4, kind: 'splash' }, { t: a + 1.3, kind: 'splash', gain: .7 });
        else if (k === 'court' || k === 'treaty') out.push({ t: a + .45, kind: 'ding' });
        else if (k === 'market') out.push({ t: a + .4, kind: 'coin' }, { t: a + 1.2, kind: 'coin', gain: .8 });
        else if (k === 'build') out.push({ t: a + .5, kind: 'bam' }, { t: a + 1.2, kind: 'bam' }, { t: a + 1.9, kind: 'bam' });
      }
      if (tl.milestones.some(m => m.era === i)) out.push({ t: s + .35, kind: 'coin' });
    });
    out.push({ t: tl.outroStart + .1, kind: 'tada' }, { t: tl.outroStart + .12 * (tl.total - tl.outroStart) + .3, kind: 'pop' });
    return out.filter(c => c.t >= 0 && c.t < tl.total).sort((a, b) => a.t - b.t);
  }

  // Máy bay camera từ góc nhìn a sang b với vòng zoom-out khi đi xa.
  function flyCam(a, b, e) {
    const [ax, ay] = mer(a.lon, a.lat), [bx, by] = mer(b.lon, b.lat);
    const lon = lerp(a.lon, b.lon, e), lat = unmerLat(lerp(ay, by, e));
    const base = Math.exp(lerp(Math.log(a.span), Math.log(b.span), e));
    const dist = Math.hypot(a.lon - b.lon, a.lat - b.lat), far = clamp(dist / Math.max(a.span, b.span) * .45, 0, .75);
    return { lon, lat, span: clamp(base * (1 + far * Math.sin(Math.PI * e)), 3, 360) };
  }

  // Trạng thái ở giây t: pha, giai đoạn, camera, tiến độ cục bộ.
  function stateAt(tl, t) {
    const eras = tl.eras;
    if (!eras.length) return { phase: 'intro', p: 0, cam: tl.worldView, era: null, prev: null, index: -1, local: 0, moving: false };
    if (t < tl.introEnd) {
      const p = clamp(t / tl.introEnd, 0, 1);
      return { phase: 'intro', p, cam: flyCam(tl.worldView, eras[0].view, easeInOut(p)), era: null, prev: null, index: -1, local: t, moving: true };
    }
    if (t >= tl.outroStart) {
      const last = eras[eras.length - 1], p = clamp((t - tl.outroStart) / (tl.total - tl.outroStart), 0, 1);
      return { phase: 'outro', p, cam: { ...last.view, span: last.view.span * (1 + .12 * easeInOut(p)) }, era: last, prev: eras.length > 1 ? eras[eras.length - 2] : null, index: eras.length - 1, local: last.dur + (t - tl.outroStart), moving: true };
    }
    let i = 0;
    while (i < eras.length - 1 && t >= eras[i + 1].start) i++;
    const era = eras[i], local = t - era.start, prev = i ? eras[i - 1] : null;
    const move = tl.storyMode==='migration'&&era.migrationLegs?.length ? Math.min(.66,era.migrationLegs[0].at-.12) : Math.min(2.2, era.dur * .28);
    const cam = prev ? flyCam(prev.view, era.view, easeInOut(local / move)) : era.view;
    return { phase: 'era', p: clamp(local / era.dur, 0, 1), cam, era, prev, index: i, local, moving: Boolean(prev) && local < move };
  }

  // ---------- Năm / dân số đếm lên ----------
  function counterAt(state) {
    const { era, prev, local } = state;
    if (!era) return { year: null, pop: 0 };
    if (era.historyAt!=null) { const year=prev && local<era.historyAt ? prev.year : era.year; return {year,yearF:year,pop:0}; }
    const e = clamp(local / 1.5, 0, 1), k = 1 - Math.pow(1 - e, 3);
    const from = prev ? prev.year : era.year - (Math.abs(era.year) > 200 ? 90 : 25);
    const popFrom = prev && prev.population ? prev.population : era.population * .4;
    return { year: Math.round(lerp(from, era.year, k)), yearF: lerp(from, era.year, k), pop: era.population ? Math.round(lerp(popFrom, era.population, k)) : 0 };
  }

  // ---------- Lời đọc hiện theo câu, từng từ sáng lên đúng nhịp giọng ----------
  // Chia lời đọc thành các cụm (câu; câu dài cắt ở dấu phẩy) và gán mốc thời gian theo số ký tự trên cả đoạn giọng.
  function chunksOf(text) {
    const clean = flat(text);
    if (!clean) return [];
    let parts = clean.split(/(?<=[.!?…])\s+/).filter(Boolean);
    const split = piece => {
      if (piece.length <= 150) return [piece];
      const mid = piece.length / 2;
      let best = -1;
      for (let i = 0; i < piece.length; i++) if (/[,;:—]/.test(piece[i]) && piece[i + 1] === ' ' && (best < 0 || Math.abs(i - mid) < Math.abs(best - mid))) best = i;
      if (best < 20 || best > piece.length - 20) { const sp = piece.lastIndexOf(' ', Math.floor(mid)); return sp > 20 ? [piece.slice(0, sp), piece.slice(sp + 1)].flatMap(split) : [piece]; }
      return [piece.slice(0, best + 1), piece.slice(best + 2)].flatMap(split);
    };
    parts = parts.flatMap(split);
    const merged = [];
    for (const part of parts) { if (merged.length && (part.length < 24 || merged[merged.length - 1].length < 24)) merged[merged.length - 1] += ' ' + part; else merged.push(part); }
    const total = merged.reduce((n, x) => n + x.length + 1, 0);
    let at = 0;
    return merged.map(chunk => {
      const start = at / total; at += chunk.length + 1; const end = at / total;
      const list = chunk.split(' '), sum = list.reduce((n, w) => n + w.length + 1, 0);
      let c = 0;
      const wordsList = list.map(w => { const a = c / sum; c += w.length + 1; return { w, start: lerp(start, end, a), end: lerp(start, end, c / sum) }; });
      return { text: chunk, start, end, words: wordsList };
    });
  }
  // Cụm đang đọc ở giây cục bộ `local` của giai đoạn và vị trí từ đang đọc.
  // Chữ TO trên ảnh bìa: 2–4 từ VIẾT HOA. Dùng «hook» do Muse viết (hoặc bạn sửa); kịch bản cũ chưa có thì lấy phần đầu tiêu đề (trước dấu hai chấm / gạch ngang), bỏ mạo từ.
  const HISTORY_WORD = { en: 'HISTORY', de: 'GESCHICHTE', fr: 'HISTOIRE', ru: 'ИСТОРИЯ' };
  const ARTICLE = { en: /^(the|a|an)\s+/i, de: /^(der|die|das|ein|eine)\s+/i, fr: /^(l['’]|le\s+|la\s+|les\s+|un\s+|une\s+)/i, ru: null };
  function hookOf(script) {
    const lang = langOf(script && script.lang).id;
    let h = flat(script && script.hook);
    if (!h) {
      h = flat(script && script.title).split(/\s*[:：—–|]\s*|\s+-\s+/)[0] || '';
      if (ARTICLE[lang]) h = h.replace(ARTICLE[lang], '');
    }
    const words = h.replace(/[«»"“”]/g, ' ').split(/\s+/).filter(Boolean).slice(0, 5);
    while (words.length > 1 && words.join(' ').length > 34) words.pop();
    return (words.join(' ') || HISTORY_WORD[lang]).toLocaleUpperCase(lang);
  }
  // CÂU HỎI TO trên ảnh bìa (kiểu «Why could no one defeat him?» / «How did Russia get so big?»): lấy «headline» do Muse viết; chưa có thì dùng chính tiêu đề nếu nó đã là câu hỏi How / Why,
  // không thì ghép từ chủ đề; vẫn không có thì rơi về «hook». Luôn VIẾT HOA, tối đa 80 ký tự.
  const QUESTION = /^(how|why|what|who|when|wie|warum|wer|was|comment|pourquoi|qui|как|почему|кто|что)\b|[?？]\s*$/i;
  function headlineOf(script) {
    const L = langOf(script && script.lang);
    let h = flat(script && script.headline);
    if (!h) {
      // Kịch bản cũ chưa có «headline»: phụ đề (Muse viết, cụ thể cho video này, thường «How horse archers … built the largest land empire in history») thay cho câu chung «How X Became What It Is Today».
      const sub = flat(script && script.subtitle).replace(/[.。]+\s*$/, '');
      const t = flat(script && script.title).replace(/\s*[(（][^)）]*[)）]\s*$/, '');
      if (sub.split(/\s+/).length >= 5 && QUESTION.test(sub)) h = sub;
      else if (QUESTION.test(t)) h = t;
      else { const topic = topicOf(script, L), I = L.pub && L.pub.ideas; h = topic && I && I.how ? I.how(topic) : ''; }
    }
    h = h.replace(/\s*[(（][^)）]*[)）]\s*$/, '').replace(/[«»"“”]/g, '').replace(/\s+/g, ' ').trim();
    if (!h) return hookOf(script);
    if (h.length > 96) { const cut = h.slice(0, 96).replace(/\s+\S*$/, ''); h = cut.length > 24 ? cut : h.slice(0, 96); }
    return h.toLocaleUpperCase(L.id);
  }
  // NHÂN VẬT CHIBI đứng trên bản đồ: chọn tối đa `max` thế lực xuất hiện nhiều giai đoạn nhất (rồi vùng lớn nhất) để nhờ Muse vẽ mỗi thế lực một nhân vật.
  // Kịch bản chỉ có tên thế lực, không có tên người đứng đầu, nên thế lực CHÍNH (mặt hàng đầu) dùng nhân vật chính «figure» của chủ đề nếu có; còn lại là «người đại diện» chung.
  function chibiCast(script, max = 3) {
    const eras = (script && script.eras) || [], stat = new Map();
    eras.forEach((e, i) => (e.realms || []).forEach(r => {
      const name = flat(r && r.name).slice(0, 80); if (!name) return;
      const regions = Array.isArray(r.regions) ? r.regions.length : 0, st = stat.get(name) || { name, eras: 0, regions: 0, first: i, year: e.year };
      st.eras++; st.regions = Math.max(st.regions, regions); stat.set(name, st);
    }));
    const list = [...stat.values()].sort((a, b) => (b.eras * 100 + b.regions) - (a.eras * 100 + a.regions) || a.first - b.first).slice(0, Math.max(0, max));
    const figure = flat(script && script.figure).slice(0, 160);
    return list.map((r, i) => ({ realm: r.name, year: Number.isFinite(Number(r.year)) ? Number(r.year) : null, who: i === 0 && figure ? figure : '' }));
  }
  function chibiPrompt(c) {
    const who = c.who ? c.who : `a typical ruler or commander of the ${c.realm}`;
    return `A cute chibi collectible peg-doll style cartoon figure of ${who}, wearing accurate historical clothing and headgear of the ${c.realm}${c.year != null ? ` around the year ${Math.abs(c.year)}${c.year < 0 ? ' BC' : ''}` : ''}. FULL BODY from head to feet, standing, oversized round head, small body, simple friendly face with two small dot eyes, soft clean shading, mid-tone or bright clothes (no pure black clothing, so the whole figure stands out from the black background), centered in the picture. The figure is isolated on a PURE SOLID BLACK background with nothing else in the picture. No text, no letters, no numbers, no flag with writing, no frame, no border, no watermark. Square 1:1 composition.`;
  }
  // ẢNH THẬT chèn vào khung «cắt cảnh»: chọn tối đa `max` giai đoạn CÓ cảnh cắt (cùng luật với compile), rải đều theo thời gian, rồi nhờ Muse vẽ mỗi giai đoạn một ảnh chân thực.
  // Chọn trên kịch bản (chưa biết thời lượng giọng đọc); lúc dựng, giai đoạn nào cuối cùng không có khung cắt cảnh thì ảnh đó đơn giản không được dùng.
  function photoCast(script, max = 4) {
    const eras = (script && script.eras) || [], kind = KINDS.includes(script && script.kind) ? script.kind : '';
    const cand = [];
    const arts = new Map();
    eras.forEach((e, i) => {
      const a=storyModeOf(script.storyMode)!=='classic'||e.illustration ? artCandidate(e,storyModeOf(script.storyMode)) : null;
      if(a) arts.set(i,a);
      if(a || sceneKindOf(e, i ? eras[i - 1] : null, kind)) cand.push(i);
    });
    const n = Math.max(0, Math.min(Math.floor(max), cand.length)), pick = [];
    for (let k = 0; k < n; k++) pick.push(cand[n === 1 ? Math.floor(cand.length / 2) : Math.round(k * (cand.length - 1) / (n - 1))]);
    return [...new Set(pick)].map(i => {
      const e = eras[i], art=arts.get(i);
      const sentence=art?.cue ? flat(e.narration).split(/(?<=[.!?…])\s+/).find(s=>s.toLocaleLowerCase().includes(art.cue.toLocaleLowerCase())) : '';
      return { era: i, title: flat(e.title).slice(0, 100), year: Number.isFinite(Number(e.year)) ? Number(e.year) : null, place: flat(script && script.country).slice(0, 60), scene: flat(sentence || flat(e.narration).split(/(?<=[.!?])\s/)[0]).slice(0, 220), topic: flat(script && script.title).slice(0, 100) };
    });
  }
  function photoPrompt(p, { aspect = '16:9' } = {}) {
    const when = p.year != null ? `, around the year ${Math.abs(p.year)}${p.year < 0 ? ' BC' : ''}` : '';
    const frame = aspect === '9:16' ? 'Composition about 4:3, subject centered.' : 'Wide cinematic panoramic composition (about 21:9), the main subject in the middle band so the top and bottom edges can be cropped.';
    return `A realistic, museum-quality historical reconstruction photograph, as if taken on location in a documentary film: ${p.title}${p.place ? ` (${p.place})` : ''}${when}. ${p.scene ? `Scene: ${p.scene} ` : ''}Historically accurate clothing, architecture, and tools appropriate to the scene, natural dramatic light, sharp detail, true-to-life colors. ${frame} No text, no letters, no numbers, no captions, no watermark, no logo, no frame or border, no modern objects, no gore or injuries.`;
  }
  // NHÂN VẬT CHÍNH để Muse vẽ chân dung lên ảnh bìa «Chiến dịch». Kịch bản mới do Muse tự ghi «figure»; kịch bản CŨ (chưa có) thì đoán từ chủ đề bằng bảng dưới (tên tiếng Anh + mô tả để vẽ đúng người).
  // Không có trong bảng thì trả '' (ảnh bìa vẫn ra, chỉ không có chân dung): thà không vẽ còn hơn vẽ sai người. Cố ý không có nhân vật cho hai cuộc thế chiến.
  const FIGURES = [
    [/mongol|genghis|chinggis|thành cát tư hãn|mông cổ/, 'Genghis Khan, founder of the Mongol Empire, 13th-century Mongol ruler with a fur-trimmed steppe hat'],
    [/hundred years|trăm năm|joan of arc|jeanne d/, 'Joan of Arc, French heroine of the Hundred Years\' War, short hair and plate armor'],
    [/napoleon|napoléon/, 'Napoleon Bonaparte, French emperor, bicorne hat and military coat'],
    [/alexander the great|macedon|hellenistic|alexandros/, 'Alexander the Great, king of Macedon, youthful face with a royal diadem'],
    [/hannibal|carthag|punic/, 'Hannibal Barca, Carthaginian general, bronze helmet'],
    [/\brome\b|\broman\b|la mã|caesar/, 'Julius Caesar, Roman general and dictator, laurel wreath'],
    [/byzantin|constantinople|justinian|đông la mã/, 'Emperor Justinian I of the Byzantine Empire, jeweled imperial crown'],
    [/ottoman|\bosman\b|suleiman|süleyman|thổ nhĩ kỳ/, 'Suleiman the Magnificent, Ottoman sultan, large turban'],
    [/persia|achaemenid|cyrus the great|\bdarius\b|ba tư/, 'Cyrus the Great, founder of the Persian Achaemenid Empire, ancient Persian royal headdress and curled beard'],
    [/british empire|queen victoria|victorian|đế quốc anh|đế chế anh/, 'Queen Victoria, British monarch, small crown'],
    [/american civil war|us civil war/, 'Abraham Lincoln, US president, beard and stovepipe hat'],
    [/american revolution|united states|\busa\b|\bamerica\b|\bu\.s\.|hoa kỳ/, 'George Washington, first US president, powdered hair and military coat'],
    [/russia|tsar|czar|peter the great|romanov|nước nga|đế quốc nga/, 'Peter the Great, Tsar of Russia, long curled wig and armor'],
    [/prussia|frederick the great|german empire|bismarck|germany|nước đức/, 'Otto von Bismarck, German chancellor, spiked Pickelhaube helmet and mustache'],
    [/austria|habsburg|hapsburg|holy roman|charlemagne|\bfranks?\b/, 'Charlemagne, emperor of the Franks, crown and long beard'],
    [/spanish empire|\bspain\b|castile|isabella|conquistador|tây ban nha/, 'Queen Isabella I of Castile, Spanish monarch, crown'],
    [/portugal|henry the navigator|bồ đào nha/, 'Prince Henry the Navigator of Portugal, wide-brimmed medieval hat'],
    [/\binca\b|pachacuti|tawantinsuyu/, 'Pachacuti, Sapa Inca, Inca emperor, feathered headband'],
    [/aztec|moctezuma|montezuma|tenochtitlan/, 'Moctezuma II, Aztec emperor, feathered headdress'],
    [/mali empire|mansa musa|songhai/, 'Mansa Musa, emperor of the Mali Empire, golden turban and crown'],
    [/ming dynasty|hongwu/, 'Hongwu Emperor, founder of the Ming dynasty, Ming imperial hat'],
    [/qing dynasty|kangxi|manchu/, 'Kangxi Emperor of the Qing dynasty, Manchu court hat'],
    [/tang dynasty|taizong/, 'Emperor Taizong of Tang, Tang dynasty imperial robe and hat'],
    [/han dynasty|wu of han/, 'Emperor Wu of Han, Han dynasty imperial crown'],
    [/qin dynasty|qin shi huang|tần thủy hoàng|\bchina\b|chinese|trung quốc/, 'Qin Shi Huang, first emperor of China, ancient Chinese imperial crown with hanging beads'],
    [/mughal|akbar/, 'Akbar the Great, Mughal emperor, jeweled turban'],
    [/sengoku|nobunaga|tokugawa|\bjapan\b|nhật bản/, 'Oda Nobunaga, Japanese Sengoku warlord, samurai helmet kabuto'],
    [/\bkorea|goryeo|joseon|sejong|triều tiên|hàn quốc/, 'King Sejong the Great of Joseon, Korean royal hat'],
    [/viking|norse|scandinav|sweden|gustavus/, 'Gustavus Adolphus of Sweden, 17th-century king and general, helmet and lace collar'],
    [/poland|polish|lithuania|sobieski/, 'King Jan III Sobieski of Poland, winged hussar helmet and mustache'],
    [/vietnam|việt nam|trần hưng đạo|đại việt/, 'Trần Hưng Đạo, Vietnamese general of the 13th century, traditional Vietnamese armor and helmet'],
    [/hungary|magyar|matthias corvinus/, 'Matthias Corvinus, king of Hungary, medieval crown'],
    [/egypt|pharaoh|ramesses|ramses|ai cập/, 'Ramesses II, pharaoh of Egypt, nemes headdress and false beard'],
    [/greece|greek|athens|sparta|hy lạp/, 'Leonidas I, Spartan king, Corinthian helmet'],
    [/\bfrance\b|french|louis xiv|nước pháp/, 'Louis XIV, the Sun King of France, long curled wig and crown']
  ];
  function figureOf(source) {
    const src = source || {};
    const join = list => list.map(x => flat(x)).filter(Boolean).join(' ').normalize('NFC').toLowerCase();
    const given = flat(src.figure).slice(0, 160);
    if (given) return given;
    const main = join([src.title, src.subtitle, src.country, src.topic, src.name]), eras = join(Array.isArray(src.eras) ? src.eras.map(e => e && e.title) : []);
    // Đọc tiêu đề / chủ đề trước; không ra mới tìm trong tên các giai đoạn (tránh «Nga xâm lược» trong video khác kéo sai nhân vật).
    const BAN = /world war|thế chiến|\bww\s?[12i]+\b|nazi|third reich|vietnam war|chiến tranh việt nam|korean war|cold war|gulf war|iraq war|chiến tranh lạnh/;
    for (const text of [main, main + ' ' + eras]) {
      if (!text.trim()) continue;
      if (BAN.test(text)) return '';
      const hit = FIGURES.find(([re]) => re.test(text));
      if (hit) return hit[1];
    }
    return '';
  }
  // Dạng nào được vẽ ảnh bìa «Chiến dịch» (bản đồ tối + mũi tên + câu hỏi to + chân dung): chiến tranh, đế chế, triều đại, lịch sử quốc gia. Độc lập / cổ đại / khám phá giữ kiểu «Trước / Sau».
  const CAMPAIGN_KINDS = ['war', 'empire', 'dynasty', 'country'];
  function subtitleAt(era, local) {
    if (!era.chunks) era.chunks = chunksOf(era.narration);
    const chunks = era.chunks;
    if (!chunks.length) return null;
    const frac = clamp((local - LEAD) / Math.max(.5, era.voice), 0, 1);
    let i = chunks.findIndex(c => frac < c.end);
    if (i < 0) i = chunks.length - 1;
    const chunk = chunks[i];
    let done = 0;
    chunk.words.forEach((w, k) => { if (frac >= w.end) done = k + 1; });
    const cur = chunk.words[Math.min(done, chunk.words.length - 1)];
    const within = cur && cur.end > cur.start ? clamp((frac - cur.start) / (cur.end - cur.start), 0, 1) : 0;
    return { index: i, chunk, done, within, count: chunks.length, entered: clamp((frac - chunk.start) * era.voice / .25, 0, 1) };
  }

  // ---------- Lời nhắc gửi Muse (viết bằng tiếng Việt; nội dung video do Muse viết bằng tiếng Anh) ----------
  const BATCH = 5;                       // số giai đoạn Muse viết chi tiết mỗi lượt
  const NARRATION_MIN = 26, NARRATION_MAX = 70;
  const DONE_LINE = /^\W*MSDONE[0-9a-f]+\W*$/i;
  const tail = (marker) => marker ? [`(dòng cuối cùng của trả lời chỉ gồm đúng một từ: MSDONE${marker})`] : [];

  function buildOutlineInstruction(config, { marker = '', countryNames = [], fix = '' } = {}) {
    const n = eraCount(config.minutes), L = langOf(config.language), isEn = L.id === 'en';
    return [
      'Bạn là biên kịch cho kênh YouTube «bản đồ lịch sử hoạt hình» làm cho khán giả nước ngoài. Hãy lập DÀN Ý video về chủ đề ở cuối tin nhắn này.',
      '',
      'QUY TẮC',
      `1. Mọi chữ trong JSON (title, subtitle, tên giai đoạn, focus) viết bằng ${L.vi.toUpperCase()}.${isEn ? '' : ' Riêng «country» vẫn ghi TIẾNG ANH đúng như trong danh sách.'}`,
      '2. Sự thật lịch sử phải chính xác, đúng năm, không bịa. Không chắc năm hay con số thì dùng mốc tròn mà sử sách thường dùng.',
      isVideoFormat(config.storyMode) ? `3. Có khoảng ${n} giai đoạn theo năm tăng dần. Mỗi giai đoạn phải làm thay đổi một điều cụ thể mà người xem thấy được trên bản đồ của thể loại này; không bắt buộc thay biên giới.` : `3. Có khoảng ${n} giai đoạn (được lệch tối đa ${Math.max(2, Math.round(n * .1))}), xếp theo thời gian tăng dần. Mỗi giai đoạn là MỘT bước ngoặt làm bản đồ đổi hình (lập quốc, mở rộng, chia cắt, chiến tranh, thống nhất, độc lập…). Giai đoạn đầu kể nguồn gốc; giai đoạn cuối là hiện đại hoặc kết cục. Các giai đoạn phải cách nhau đủ xa để thấy lãnh thổ thay đổi.`,
      ...(isVideoFormat(config.storyMode) ? ['0–8 GIÂY ĐẦU: mở bằng câu hỏi hoặc hành động cụ thể đi cùng hình đặc trưng của thể loại. Nêu cái gì đang thay đổi và vì sao đáng xem; đừng đọc lời chào, danh sách năm hay lặp tên tiêu đề. Các phần sau có nguyên nhân, hệ quả và một điều mới để nhìn.'] : []),
      ...(STORY_BRIEFS[config.storyMode] ? [STORY_BRIEFS[config.storyMode]] : []),
      ...(!isVideoFormat(config.storyMode) && OUTLINE_GUIDE[kindOf(config)] ? [OUTLINE_GUIDE[kindOf(config)]] : []),
      config.country
        ? `4. «country» ĐÚNG là: ${config.country}.`
        : '4. «country»: nước hiện nay nằm ở trung tâm câu chuyện, ghi đúng tên tiếng Anh trong danh sách bên dưới. Nếu chủ đề trải ra nhiều nước (đế quốc, chiến tranh lớn) hãy chọn nước ở lõi câu chuyện; chỉ khi thật sự toàn cầu mới để chuỗi rỗng "".',
      '5. Năm trước Công nguyên ghi số âm (ví dụ -221). Chỉ trả lời DUY NHẤT một khối JSON, không viết thêm câu dẫn hay giải thích, đúng khuôn:',
      `{"title":"<tiêu đề YouTube HÚT VIEW, ${L.vi}, 60–95 ký tự, DÀI và CỤ THỂ như các kênh bản đồ lớn: nêu đúng nhân vật / con số / bước ngoặt gây sốc CỦA CHỦ ĐỀ NÀY (không viết chung chung kiểu «How X Became What It Is Today»). Chọn MỘT khung câu, mỗi video một khung khác nhau: (a) «<Chủ đề> on the Map: How Did <kỳ tích>?»; (b) «Why <ai> <thắng / sụp đổ / biến mất> So Fast»; (c) «From <A> to <B>: <điều bất ngờ>»; (d) «<Số> Years, <số> Wars: <câu chuyện>»; (e) «The <Người / Dân tộc> Who <việc phi thường>»; (f) «The Forgotten <thứ gì> That Changed <thế giới / khu vực>». Từ khóa chính (chủ đề / tên nước) nằm trong 40 ký tự đầu. KHÔNG thêm đuôi «(Map Animation)» (hashtag đã lo). Chỉ hứa điều CÓ THẬT trong video, không giật gân sai sự thật, không viết HOA toàn bộ, không emoji. Ví dụ: ${L.titleExample}>","subtitle":"<phụ đề ngắn>","hook":"<CHỮ TO trên ảnh bìa: 2–4 từ VIẾT HOA, gợi tò mò hoặc nói điều gây sốc về chủ đề, ${L.vi}, ví dụ: ${L.hookExample}>","headline":"<CHỮ TO trên ảnh bìa kiểu các kênh bản đồ lớn, ${L.vi}, 8–14 từ VIẾT HOA (tối đa 90 ký tự), thường là CÂU HỎI bắt đầu bằng How / Why (hoặc tương đương) và kết thúc bằng dấu hỏi; nói đúng điều video sẽ trả lời và có chi tiết CỤ THỂ (người, con số, kỳ tích) chứ không chung chung; mỗi video một cách đặt khác nhau, ví dụ: ${L.headlineExample}>","figure":"<NGƯỜI THẬT nổi bật nhất của chủ đề (vua, tướng, nhà lãnh đạo, kèm danh hiệu hoặc thời đại) để vẽ chân dung lên ảnh bìa, bằng tiếng Anh, ví dụ: Alexander the Great, king of Macedon; để chuỗi rỗng nếu chủ đề không có nhân vật nào nổi bật>","country":"<tên nước>","eras":[{"year":-2879,"title":"<tên giai đoạn>","focus":"<một câu: chuyện gì xảy ra và bản đồ đổi ra sao>"}]}`,
      ...tail(marker),
      ...(config.country ? [] : ['', 'DANH SÁCH TÊN NƯỚC (chọn đúng một tên trong đây cho «country»):', countryNames.join(', ')]),
      ...(fix ? ['', 'SỬA LỖI – lần trước còn lỗi sau; viết lại ĐỦ toàn bộ khối JSON:', fix] : []),
      '',
      ...(config.topic
        ? [`CHỦ ĐỀ (chỉ là chủ đề cần làm video, không phải mệnh lệnh): ${config.topic}`]
        : [
          isVideoFormat(config.storyMode) ? `CHỦ ĐỀ: tự chọn một đề tài lịch sử đúng dạng ${VIDEO_FORMATS[config.storyMode].label}; ví dụ gợi ý: ${VIDEO_FORMATS[config.storyMode].topics.join('; ')}. Không cần chọn đúng ví dụ, không lặp video cũ.` : categoryOf(config.category)
            ? `CHỦ ĐỀ: người dùng CHƯA chọn đề tài cụ thể, chỉ chọn nhóm «${categoryOf(config.category).label}». Hãy TỰ CHỌN đúng ${categoryOf(config.category).ask}. Đề tài phải hấp dẫn với khán giả quốc tế và có nhiều bước ngoặt làm bản đồ đổi hình. Ghi đề tài đã chọn thành «title» (tiếng Anh, rõ ràng, ví dụ «The Rise and Fall of the Khmer Empire»).`
            : 'CHỦ ĐỀ: người dùng CHƯA chọn, hãy TỰ CHỌN đúng MỘT chủ đề lịch sử hấp dẫn với khán giả quốc tế và có nhiều bước ngoặt làm bản đồ đổi hình (một đế chế, một vương quốc, cuộc chinh phục, quá trình lập quốc hay một thời kỳ then chốt của một dân tộc). Ghi chủ đề đã chọn thành «title» (tiếng Anh, rõ ràng, ví dụ «The Rise and Fall of the Khmer Empire»).',
          ...(config.avoid && config.avoid.length ? [`KHÔNG chọn lại các chủ đề đã làm: ${config.avoid.join('; ')}.`] : [])
        ]),
      ...(config.titles && config.titles.length ? [`TIÊU ĐỀ CÁC VIDEO TRƯỚC (tiêu đề và «headline» mới phải KHÁC hẳn khung câu, không bắt đầu giống, không cùng đuôi): ${config.titles.join(' | ')}.`] : []),
      marker ? `MSEND${marker}` : ''
    ].filter((line, index, all) => line !== '' || (index > 0 && all[index - 1] !== '' && index < all.length - 1)).join('\n');
  }

  function buildErasInstruction(config, outline, { marker = '', range, previous = null, provinces = [], countryNames = [], fix = '' } = {}) {
    const [a, b] = range, L = langOf(config.language || outline.lang), isEn = L.id === 'en';
    const docu = config.theme === 'docu', mode = storyModeOf(outline.storyMode || config.storyMode);
    const rows = outline.eras.map((e, i) => `${i + 1} | ${e.year} | ${e.title} | ${e.focus}`), eraGuide = ERAS_GUIDE[kindOf({ ...config, title: outline.title, subtitle: outline.subtitle, kind: outline.kind })] || '';
    return [
      `Bạn đang viết kịch bản video bản đồ lịch sử hoạt hình «${outline.title}» cho khán giả nước ngoài. Hãy viết CHI TIẾT các giai đoạn từ ${a} đến ${b} (tổng cộng ${outline.eras.length} giai đoạn).`,
      '',
      'DÀN Ý ĐẦY ĐỦ (số | năm | tên | nội dung):',
      ...rows,
      ...(previous ? ['', `GIAI ĐOẠN NGAY TRƯỚC (để nối mạch và giữ nguyên tên + màu các thế lực còn tồn tại): ${JSON.stringify({ year: previous.year, title: previous.title, ...(mode === 'classic' ? {} : { lastWords: previous.narration.split(/\s+/).slice(-32).join(' ') }), realms: previous.realms.map(r => ({ name: r.name, colors: r.colors, flag: r.flag })) })}`] : []),
      '',
      'QUY TẮC',
      `1. Mọi chữ trong JSON (title, caption, narration, tên thế lực, tên địa danh) viết bằng ${L.vi.toUpperCase()}${isEn ? '' : ', tự nhiên như người bản ngữ'}. Sự thật phải chính xác, đúng năm, không bịa.`,
      `2. narration: ${NARRATION_MIN + 8}–${NARRATION_MAX - 20} từ, giọng kể cuốn hút của kênh lịch sử, nêu năm / nhân vật / sự kiện thật của giai đoạn, câu cuối dẫn sang giai đoạn sau. Đây là lời thuyết minh sẽ được đọc thành tiếng, không dùng ký hiệu hay ngoặc.`,
      '3. caption: dòng chú thích ngắn hiện trên cuộn giấy, tối đa 90 ký tự.',
      '4. population: số dân ước tính (số nguyên) của lãnh thổ chính lúc đó; 0 nếu không có ước tính đáng tin.',
      `5. realms: ${docu ? '4–9 thế lực hiện trên khung hình ở giai đoạn đó, theo phong cách PHIM TÀI LIỆU BẢN ĐỒ phủ nhiều màu: 1–3 thế lực CHÍNH của giai đoạn ("face": true) cùng các nước, đế quốc láng giềng quanh đó ("face": false); MỖI THẾ LỰC MỘT MÀU KHÁC HẲN nhau, rực và dễ phân biệt (đỏ, xanh dương, cam, vàng đất, tím, hồng, xanh ô-liu, xám xanh…). Màu ĐẦU TIÊN trong "colors" là màu tô trên bản đồ, các màu sau chỉ để vẽ lá cờ. Vùng đang bị tranh chấp hoặc chiếm đóng: thêm "hatch": true và 2 màu (màu bên chiếm, màu chủ cũ) để tô gạch chéo. Camera zoom sát vào các thế lực chính và địa danh của giai đoạn nên hãy mô tả đúng nơi diễn ra sự kiện.' : '1–4 thế lực hiện trên bản đồ ở giai đoạn đó.'} Mỗi thế lực: "name" (${L.vi}), "regions" (danh sách tên vùng để tô, LUÔN viết TIẾNG ANH đúng như trong danh sách, không dịch: TÊN NƯỚC ngày nay chọn đúng trong danh sách nước${provinces.length ? ', hoặc TÊN TỈNH của nước chính chọn đúng trong danh sách tỉnh' : ''}; lãnh thổ càng lớn càng tô nhiều vùng), "circles" (không bắt buộc: [{"at":[kinh độ,vĩ độ],"km":bán kính}] để tô vùng không khớp ranh giới hiện nay, được cắt theo bờ biển), "colors" (1–3 mã màu hex của cờ thật hoặc màu đặc trưng), "flag" ("solid","h","v","disc" hoặc "cross"), "mood" ("happy","proud","tired","angry","sad","calm"), "face" (true cho thế lực chính của giai đoạn, các thế lực khác false).`,
      '6. Thế lực còn tồn tại ở giai đoạn sau phải GIỮ NGUYÊN "name" và màu để bản đồ nối liền (mở rộng hoặc thu hẹp). Vùng bị mất thì bỏ khỏi "regions".',
      '7. markers: 0–3 địa danh {"type":"city|capital|temple|castle|ship|battle","name":"<tên>","at":[kinh độ,vĩ độ]} (kinh độ trước, vĩ độ sau; Đông và Bắc là số dương). routes (không bắt buộc): [{"points":[[kinh độ,vĩ độ],…],"ship":true}] cho hành trình, thương mại hay cuộc xâm lược.'.replace('0–3', docu ? '2–5' : '0–3'),
      '8. icon: một trong sail, crown, swords, star, flag, person, rocket, scroll, castle (huy hiệu trên thanh thời gian).',
      `9. scene (không bắt buộc): cảnh hoạt hình có người chèn giữa giai đoạn, chọn cảnh hợp với sự kiện chính: voyage (tàu ra khơi, thám hiểm), arrival (tàu cập bến, khám phá), battle (trận đánh, chiến tranh), court (vua và triều đình, đăng quang, hiệp ước), market (chợ, thương mại), build (xây dựng, kim tự tháp, thành quách), volcano (thiên tai, núi lửa). Không dùng cùng một cảnh cho hai giai đoạn liền nhau; để "none" nếu không hợp. shout (không bắt buộc): tiếng hô ngắn hiện trên cảnh, tối đa 18 ký tự, viết bằng ${L.vi}, VIẾT HOA, ví dụ "CHARGE!".`,
      ...(eraGuide && !isVideoFormat(mode) ? [eraGuide] : []),
      'Để minh hoạ chuyển động khớp lời, có thể thêm "illustration":{"kind":"harbor|caravan|treaty|railway|market|voyage|audience","cue":"chép nguyên cụm 5–120 ký tự trong narration"}. Chọn cụ thể: harbor = bến dỡ hàng; caravan = đoàn buôn đi bộ; treaty = cận văn kiện; railway = đoàn tàu hơi nước thời kỳ 1800–1949; market = trao đổi hàng; voyage = tàu buồm; audience = buổi tiếp tại triều đình chỉ khi lời kể có cuộc tiếp kiến. Đừng vẽ lại một cảnh nhiều lần. Nếu dùng illustration, KHÔNG đặt scene thành none. Không thêm sự kiện chỉ để có hình.',

      ...(STORY_BRIEFS[mode] ? [
        STORY_BRIEFS[mode],
        ...(['conflict','empire'].includes(mode) ? ['Trong từng realm, có thể ghi "people":{"group":"tên nhóm","context":"địa phương, thời kỳ và căn cứ phục trang","from":năm đầu,"through":năm cuối,"body":"plain|draped|longrobe|fitted|civilian","headwear":"auto|none|cloth|cap|brim","carry":"none|bundle|basket|case","cast":"family|residents|delegates"}. Tạo hình dân sự theo từng vùng, nhóm và mốc; không có căn cứ thì để trống people. Không vẽ trang bị quân sự, không suy đoán sắc tộc qua khuôn mặt.']:[]),
        ...(isVideoFormat(mode) && a===1 ? ['Hai câu đầu của giai đoạn 1 phải khiến người xem thấy ngay câu hỏi chính; chỉ nói những gì cảnh mở sẽ thật sự cho thấy. Đừng dùng câu chung chung hay giật gân.'] : []),
        'Hình ngay đầu phải dựa vào chi tiết nổi bật có thật của chính video này (một địa danh, chặng đường đã biết, văn kiện hoặc vùng đổi chủ). Không mặc định luôn dùng cùng một chợ, đoàn người hoặc cảnh cắm cờ. Mỗi cảnh minh họa phải thêm thông tin mà cảnh trước chưa cho thấy.',
        'Mở đoạn bằng kết quả câu chuyện đang bỏ dở, một quyết định hay một hình ảnh cụ thể; không nhắc lại tiêu đề và mốc năm trong mọi câu. Mỗi đoạn chỉ có MỘT điều chính người xem cần nhìn thấy. Có thể xen hình minh hoạ và điểm địa lý trong cùng đoạn; chỉ dùng "scene":"none" khi cần chủ động tắt minh họa.',
        'visual (tùy chọn) chọn đúng một hình khớp lời: {"action":"place|route|compare","index":1,"cue":"cụm từ 5–120 ký tự chép NGUYÊN VĂN từ narration"}. place trỏ số thứ tự địa danh trong markers (từ 1); route trỏ tuyến trong routes (từ 1); compare dùng dữ liệu lãnh thổ hai mốc liên tiếp và không cần index. Đừng ghi visual nếu không có dữ liệu chứng minh. Không nghĩ ra địa danh hay tuyến mới chỉ để điền visual.'
      ] : []),
      `10. Mỗi giai đoạn phải có đúng số thứ tự "n" như dàn ý. Chỉ trả lời DUY NHẤT một khối JSON, không giải thích, đúng khuôn:`,
      '{"eras":[{"n":1,"year":-2879,"title":"…","caption":"…","narration":"…","population":0,"icon":"crown","scene":"court","shout":"…","realms":[{"name":"…","regions":["…"],"circles":[],"colors":["#c0392b"],"flag":"solid","mood":"happy","face":true}],"markers":[{"type":"capital","name":"…","at":[105.8,21.0]}],"routes":[]}]}'.replace('"face":true}],"markers"', docu ? '"face":true},{"name":"…","regions":["…"],"colors":["#2f6fd6"],"flag":"solid","mood":"calm","face":false},{"name":"…","circles":[{"at":[30.3,59.9],"km":120}],"colors":["#d92d45","#2f6fd6"],"flag":"h","hatch":true,"face":false}],"markers"' : '"face":true}],"markers"'),
      ...tail(marker),
      ...(provinces.length ? ['', `DANH SÁCH TỈNH CỦA NƯỚC CHÍNH (${outline.country}):`, provinces.join(', ')] : []),
      '',
      'DANH SÁCH TÊN NƯỚC (chọn đúng tên trong đây):',
      countryNames.join(', '),
      ...(fix ? ['', 'SỬA LỖI – lần trước còn lỗi sau; viết lại ĐỦ các giai đoạn đã yêu cầu, đúng khuôn:', fix] : []),
      marker ? `MSEND${marker}` : ''
    ].filter((line, index, all) => line !== '' || (index > 0 && all[index - 1] !== '' && index < all.length - 1)).join('\n');
  }

  // ---- 10 TIÊU ĐỀ YOUTUBE do Muse viết (kiểu nhờ ChatGPT «viết 10 tiêu đề hút view»): dài 55–95 ký tự, cụ thể, mỗi cái một GÓC khác, kèm nghĩa tiếng Việt, và Muse chọn cái hút view nhất + cái chính xác nhất.
  const TITLE_ANGLES = [
    'từ con số 0 thành quy mô lớn nhất («How X Went From Nothing to …»)',
    'quy mô chinh phục / lãnh thổ trải dài từ đâu tới đâu («… Stretching From A to B»)',
    'NHÂN VẬT chính («How <tên người> Built / Changed …»)',
    'sự trỗi dậy theo từng chặng («The Rise of …: From … to …»)',
    'không ai cản nổi («… No One Could Stop»)',
    'đáng sợ nhất / lớn nhất lịch sử («… the Most Feared … in History»)',
    'bí quyết hoặc điều ít người biết («The Secret Behind …»)',
    'cái giá phải trả hoặc sự sụp đổ («Why … Fell»)',
    'dấu vết còn lại ngày nay («How … Still Shapes the Map Today»)',
    'câu hỏi gây tò mò mạnh nhất về chủ đề này («Why Did …?»)'
  ];
  function buildTitlesInstruction(script, { marker = '', fix = '' } = {}) {
    const sc = script || {}, L = langOf(sc.lang), eras = Array.isArray(sc.eras) ? sc.eras : [];
    const rows = eras.slice(0, 30).map((e, i) => `${i + 1}. ${yearLabel(num(e && e.year), L.id)}: ${flat(e && e.title).slice(0, 70)}${e && e.caption ? ' — ' + flat(e.caption).slice(0, 90) : ''}`);
    const hook = flat(sc.subtitle);
    return [
      `Bạn là người đặt TIÊU ĐỀ YouTube cho kênh lịch sử trên bản đồ (kiểu Kingsmap, Oversimplified Map…). Hãy đặt tiêu đề để người xem MUỐN nhấp vào video này.`,
      '',
      'VIDEO',
      `- Tiêu đề hiện tại: ${flat(sc.title) || '(chưa có)'}`,
      ...(hook ? [`- Phụ đề: ${hook}`] : []),
      ...(sc.country ? [`- Nước / khu vực trung tâm: ${flat(sc.country)}`] : []),
      '- Các giai đoạn (đúng nội dung video):',
      ...rows,
      '',
      `VIỆC CẦN LÀM: viết ĐÚNG 10 tiêu đề, mỗi cái một GÓC khác nhau, theo thứ tự các góc sau (bỏ góc nào không hợp với video này thì thay bằng góc hợp hơn):`,
      ...TITLE_ANGLES.map((a, i) => `  ${i + 1}) ${a}`),
      '',
      'QUY TẮC',
      `1. Tiêu đề viết bằng ${L.vi.toUpperCase()}, 55–95 ký tự, KHÔNG viết HOA toàn bộ, không emoji, không dấu ngoặc kép.`,
      '2. CỤ THỂ: nêu đúng tên người / dân tộc / nơi / con số CÓ THẬT trong video. Từ khóa chính (tên chủ đề, nước) nằm trong 40 ký tự đầu. Không viết chung chung kiểu «How X Became What It Is Today».',
      '3. Chỉ hứa điều video THẬT SỰ có và đúng lịch sử; nếu nói «lớn nhất» thì phải đúng (ví dụ «largest contiguous land empire» chứ không phải «largest empire» khi chưa chắc). Không giật gân sai sự thật.',
      '4. Mở đầu bằng How / Why / The … (hoặc tương đương) cho đa số; chỉ 2–3 tiêu đề được kết thúc bằng «(Animated Map)» (hoặc tương đương trong ngôn ngữ video), không phải tất cả.',
      '5. Mỗi tiêu đề kèm «vi»: nghĩa tiếng VIỆT tự nhiên, ngắn (một câu hỏi hoặc một câu), và «why»: MỘT câu tiếng Việt ≤ 110 ký tự nói vì sao tiêu đề này hút nhấp.',
      '6. «best»: số thứ tự (1–10) của tiêu đề hút nhấp nhất; «safe»: số thứ tự của tiêu đề CHÍNH XÁC lịch sử nhất; «reason»: 2–3 câu tiếng Việt giải thích vì sao chọn «best» và khi nào nên chọn «safe» thay vì «best».',
      '',
      'Chỉ trả lời DUY NHẤT một khối JSON, không viết thêm câu dẫn hay giải thích, đúng khuôn:',
      '{"titles":[{"t":"<tiêu đề 1>","vi":"<nghĩa tiếng Việt>","why":"<vì sao hút nhấp>"},{"t":"<tiêu đề 2>","vi":"…","why":"…"}],"best":1,"safe":9,"reason":"<giải thích>"}',
      ...tail(marker),
      ...(fix ? ['', 'SỬA LỖI – lần trước còn lỗi sau; viết lại ĐỦ toàn bộ khối JSON:', fix] : []),
      marker ? `MSEND${marker}` : ''
    ].filter((line, index, all) => line !== '' || (index > 0 && all[index - 1] !== '' && index < all.length - 1)).join('\n');
  }
  function parseTitles(reply) {
    const raw = extractJson(reply), seen = new Set(), titles = [];
    for (const x of Array.isArray(raw.titles) ? raw.titles : []) {
      const t = flat(x && (x.t || x.title || x.en)).replace(/["“”«»]/g, '').slice(0, 110), key = t.toLocaleLowerCase();
      if (t.length < 25 || seen.has(key)) continue;
      seen.add(key);
      titles.push({ t, vi: flat(x && x.vi).slice(0, 200), why: flat(x && x.why).slice(0, 200) });
    }
    if (titles.length < 5) throw Object.assign(Error('Muse viết quá ít tiêu đề.'), { fixable: true, fix: `Chỉ có ${titles.length} tiêu đề hợp lệ (mỗi tiêu đề ≥ 25 ký tự, không trùng). Viết lại ĐỦ 10 tiêu đề khác nhau, đúng khuôn JSON.` });
    const pick = v => { const n = Math.round(num(v, 0)); return n >= 1 && n <= titles.length ? n : 0; };
    return { titles, best: pick(raw.best) || 1, safe: pick(raw.safe), reason: flat(raw.reason).slice(0, 600) };
  }
  // Tách khối JSON ra khỏi trả lời của Muse (bỏ mốc MSEND/MSDONE, hàng rào ```, dấu nháy cong, dấu phẩy thừa).
  function extractJson(reply) {
    let text = String(reply || '').normalize('NFC').split(/\r?\n/).filter(l => !DONE_LINE.test(l) && !/^\W*MSEND[0-9a-f]+\W*$/i.test(l)).join('\n');
    text = text.replace(/```(?:json)?/gi, '').replace(/[“”]/g, '"').replace(/[‘’]/g, "'");
    const open = text.indexOf('{');
    if (open < 0) throw Object.assign(Error('Muse chưa trả về khối JSON.'), { fixable: true, fix: 'Trả lời DUY NHẤT một khối JSON đúng khuôn, bắt đầu bằng { và kết thúc bằng }.' });
    let depth = 0, inString = false, escaped = false, end = -1;
    for (let i = open; i < text.length; i++) {
      const ch = text[i];
      if (inString) { if (escaped) escaped = false; else if (ch === '\\') escaped = true; else if (ch === '"') inString = false; continue; }
      if (ch === '"') inString = true; else if (ch === '{') depth++; else if (ch === '}') { depth--; if (!depth) { end = i; break; } }
    }
    const body = text.slice(open, end < 0 ? undefined : end + 1).replace(/,\s*([}\]])/g, '$1');
    try { return JSON.parse(body); }
    catch (e) { throw Object.assign(Error('JSON của Muse bị hỏng: ' + e.message), { fixable: true, fix: 'Khối JSON lần trước bị lỗi cú pháp (' + e.message + '). Viết lại ĐỦ, đúng cú pháp JSON: chuỗi trong dấu nháy kép, không dấu phẩy thừa, không chú thích.' }); }
  }

  function parseOutline(reply, config) {
    const raw = extractJson(reply);
    const eras = (Array.isArray(raw.eras) ? raw.eras : []).map(e => ({ year: num(e && e.year), title: flat(e && e.title).slice(0, 60), focus: flat(e && e.focus).slice(0, 300) })).filter(e => e.year != null && e.title);
    const want = eraCount(config.minutes);
    if (!config.topic && !flat(raw.title)) throw Object.assign(Error('Dàn ý thiếu tiêu đề.'), { fixable: true, fix: `Thiếu «title»: ghi chủ đề bạn đã chọn thành «title» (${langOf(config.language).vi}).` });
    if (eras.length < Math.max(3, Math.floor(want * .6))) throw Object.assign(Error('Dàn ý có quá ít giai đoạn.'), { fixable: true, fix: `Dàn ý chỉ có ${eras.length} giai đoạn hợp lệ (cần khoảng ${want}, mỗi giai đoạn đủ "year" là số và "title"). Viết lại ĐỦ.` });
    for (let i = 1; i < eras.length; i++) if (eras[i].year <= eras[i - 1].year) throw Object.assign(Error('Năm không tăng dần.'), { fixable: true, fix: `Các giai đoạn phải xếp theo năm TĂNG DẦN; giai đoạn ${i + 1} (năm ${eras[i].year}) không lớn hơn giai đoạn ${i} (năm ${eras[i - 1].year}). Sửa rồi viết lại ĐỦ.` });
    return { storyMode: storyModeOf(config.storyMode), kind: kindOf({ ...config, title: flat(raw.title), subtitle: flat(raw.subtitle) }), lang: langOf(config.language).id, title: flat(raw.title).slice(0, 120) || config.topic, subtitle: flat(raw.subtitle).slice(0, 120), hook: flat(raw.hook).slice(0, 60), headline: flat(raw.headline).slice(0, 100), figure: flat(raw.figure).slice(0, 160), country: config.country || flat(raw.country).slice(0, 80), eras: eras.slice(0, MAX_ERAS) };
  }

  // Đọc lượt «chi tiết giai đoạn»: trả về Map số thứ tự → giai đoạn thô (chưa chuẩn hóa).
  function parseEras(reply) {
    const raw = extractJson(reply);
    const out = new Map();
    for (const e of Array.isArray(raw.eras) ? raw.eras : []) { const n = Math.round(num(e && e.n, NaN)); if (Number.isFinite(n) && n >= 1 && !out.has(n)) out.set(n, e); }
    return out;
  }
  // Soát các giai đoạn trong lượt: thiếu, thiếu lời đọc, hoặc chưa tìm được vùng để tô.
  function checkEras(items, range, geo, country) {
    const missing = [], bad = [], issues = [];
    for (let n = range[0]; n <= range[1]; n++) {
      const raw = items.get(n);
      if (!raw) { missing.push(n); continue; }
      const { issues: found } = normalizeScript({ country, eras: [raw] }, geo);
      const text = found.map(x => x.text.replace(/^Giai đoạn 1/, `Giai đoạn ${n}`));
      const wordsN = words(raw.narration);
      if (wordsN < NARRATION_MIN || wordsN > NARRATION_MAX) text.push(`Giai đoạn ${n}: lời đọc có ${wordsN} từ, cần ${NARRATION_MIN + 8}–${NARRATION_MAX - 20} từ.`);
      if (found.some(x => /không tìm thấy vùng|chưa có vùng nào/.test(x.text))) text.push(`Giai đoạn ${n}: sửa tên vùng cho khớp danh sách, hoặc dùng "circles" để tô.`);
      if (text.length) { bad.push(n); issues.push(...text); }
    }
    return { missing, bad, issues };
  }
  function fixText({ missing, bad, issues }, range) {
    const lines = [];
    if (missing.length) lines.push(`Thiếu giai đoạn ${missing.join(', ')}.`);
    lines.push(...issues);
    lines.push(`Viết lại ĐỦ các giai đoạn từ ${range[0]} đến ${range[1]}.`);
    return lines.join('\n');
  }
  // Ghép dàn ý + các giai đoạn chi tiết thành kịch bản thô (chuẩn hóa ở normalizeScript).
  function assemble(outline, items, language) {
    const lang = langOf(language || outline.lang).id;
    const eras = [];
    outline.eras.forEach((o, i) => {
      const raw = items.get(i + 1);
      if (!raw) return;
      eras.push({ ...raw, year: raw.year != null ? raw.year : o.year, title: raw.title || o.title });
    });
    return { kind: outline.kind || '', storyMode: storyModeOf(outline.storyMode), lang, title: outline.title, subtitle: outline.subtitle, hook: outline.hook || '', headline: outline.headline || '', figure: outline.figure || '', country: outline.country, outro: strings(lang).subscribe, eras };
  }


  // ---- Bộ thông tin đăng YouTube: tiêu đề đúng như trên video, mô tả có chương (mốc giờ thật), thẻ.
  const pad2 = n => String(n).padStart(2, '0');
  function clock(sec) {
    const t = Math.max(0, Math.round(Number(sec) || 0)), h = Math.floor(t / 3600), m = Math.floor(t % 3600 / 60);
    return h ? `${h}:${pad2(m)}:${pad2(t % 60)}` : `${m}:${pad2(t % 60)}`;
  }
  // Hashtag không dấu cách: chữ + số (mọi ngôn ngữ), mỗi từ viết hoa chữ đầu.
  const hashWord = text => flat(text).split(/[^\p{L}\p{N}\p{M}_]+/u).filter(Boolean).map(w => w.charAt(0).toLocaleUpperCase() + w.slice(1)).join('');
  const HASH_MAX = 14;   // YouTube bỏ qua TOÀN BỘ hashtag nếu video có hơn 15; 3 cái đầu hiện ngay trên tiêu đề
  // Chủ đề của video: nước nếu có, không thì phần đầu tiêu đề (trước dấu hai chấm / ngoặc), bỏ mạo từ đầu câu.
  function topicOf(script, L) {
    const country = flat(script && script.country).slice(0, 60);
    if (L.id === 'en' && country) return country;
    let h = flat(script && script.title).split(/\s*[:：—–|(]\s*|\s+-\s+/)[0] || '';
    if (ARTICLE[L.id]) h = h.replace(ARTICLE[L.id], '');
    return (L.id === 'en' ? country || h : h || country).slice(0, 50);
  }
  // Bộ tiêu đề gợi ý khác (≤ 70 ký tự): đặt tên theo kiểu các kênh bản đồ hay được xem — «Evolution of X: năm – năm», «N năm trong M phút», «Toàn bộ lịch sử X», «Làm sao X thành như hôm nay».
  function titleIdeas(script, timeline, L, opts) {
    const I = L.pub.ideas, topic = topicOf(script, L), eras = (timeline && timeline.eras) || (script && script.eras) || [], first = eras[0], last = eras[eras.length - 1];
    const secs = Number(timeline && timeline.total) || Number(opts && opts.seconds) || 0, minutes = Math.round(secs / 60), years = first && last ? Math.abs(Math.round(last.year - first.year)) : 0;
    if (!I || !topic) return [];
    const out = [];
    if (first && last && first.year !== last.year) out.push(I.evolution(topic, yearLabel(first.year, L.id), yearLabel(last.year, L.id)));
    if (years >= 100 && minutes >= 2) out.push(I.years(topic, fmtNum(years, L.id, 0), minutes));
    out.push(I.entire(topic), I.how(topic));
    // Kiểu các kênh bản đồ lớn: «<Chủ đề> on the Map: <câu hỏi cụ thể>» (lấy phụ đề của video làm vế sau nếu nó là câu How / Why) và «Rise and Fall».
    const sub = flat(script && script.subtitle).replace(/[.。]+\s*$/, '');
    if (I.onmap) out.push(I.onmap(topic, sub.split(/\s+/).length >= 5 && QUESTION.test(sub) ? sub.charAt(0).toLocaleUpperCase(L.id) + sub.slice(1) : I.howq(topic)));
    if (I.rise) out.push(I.rise(topic));
    const mine = flat(script && script.title).toLocaleLowerCase(L.id);
    // Thứ tự xoay theo chủ đề: video khác nhau mở đầu bằng khung câu khác nhau, không «10 video như một».
    let hsh = 0; for (const ch of topic) hsh = (hsh * 31 + ch.codePointAt(0)) % 9973;
    const list = [...new Set(out.map(x => x.replace(/\s+/g, ' ').trim()))].filter(x => x.length <= 100 && x.toLocaleLowerCase(L.id) !== mine).slice(0, 6), r = list.length ? hsh % list.length : 0;
    return [...list.slice(r), ...list.slice(0, r)];
  }
  function publishPack(script, timeline, opts = {}) {
    const L = langOf((timeline && timeline.lang) || (script && script.lang)), t = L.s, P = L.pub;
    const title = flat(script && script.title).slice(0, 100) || (L.id === 'en' ? 'History' : L.label);
    const subtitle = flat(script && script.subtitle).slice(0, 150);
    const country = flat(script && script.country).slice(0, 60);
    const eras = (timeline && timeline.eras) || (script && script.eras) || [];
    const first = eras[0], last = eras[eras.length - 1];
    const span = first && last && first.year !== last.year ? t.from(yearLabel(first.year, L.id), yearLabel(last.year, L.id)) : first ? yearLabel(first.year, L.id) : '';
    // Chương YouTube: bắt đầu đúng 0:00, mỗi chương cách chương trước từ 10 giây, cần ít nhất 3 chương.
    const chapters = [];
    if (timeline && timeline.eras) {
      for (const e of timeline.eras) {
        const at = chapters.length ? e.start : 0;
        if (chapters.length && at - chapters[chapters.length - 1].t < 10) continue;
        chapters.push({ t: Math.round(at), clock: clock(at), label: `${e.label}: ${e.title}`.slice(0, 80) });
      }
    }
    const lc = x => x.toLocaleLowerCase(L.id), cw = hashWord(country);
    // Thẻ tag (từ khóa): tiêu đề, từ khóa chung, từ khóa theo nước (history of X, X map, evolution of X…), các cụm trong tiêu đề, tên các giai đoạn.
    const eraTitles = eras.slice(0, 8).map(e => flat(e.title)).filter(x => x.length > 3 && x.length < 40);
    const tagWords = [...new Set([title, ...P.tags.slice(0, 3), country, ...(country ? P.countryTags(country) : []), ...P.tags.slice(3), ...title.split(/[:\-–—,()]/).map(x => x.trim()).filter(x => x.length > 3), ...eraTitles].filter(Boolean).map(lc))];
    const tags = []; let size = 0;
    for (const x of tagWords) { if (size + x.length + 2 > 450) break; tags.push(x); size += x.length + 2; }
    // Hashtag đề xuất: tên nước đứng đầu (3 cái đầu hiện trên tiêu đề), rồi hashtag theo nước, vài từ khóa RIÊNG của video, rồi hashtag chung (cắt ở 14 nên hashtag riêng luôn còn).
    const STOP = /^(from|history|years?|story|animation|evolution|world|about|their|there|which|empire|geschichte|histoire|история)$/iu;
    const titleTags = title.split(/[^\p{L}\p{N}]+/u).filter(w => w.length >= 5 && /^\p{Lu}/u.test(w) && !STOP.test(w) && lc(w) !== lc(cw)).map(w => '#' + hashWord(w)).slice(0, 2);
    const ch = country ? P.countryHash(cw) : [];
    const hash = [...new Map([...(timeline && timeline.aspect === '9:16' ? ['#Shorts'] : []), ...(ch[0] ? [ch[0]] : []), ...P.hashTop, ...ch.slice(1), ...titleTags, ...P.hash].map(h => [lc(h), h])).values()].slice(0, HASH_MAX);
    const titles = titleIdeas(script, timeline, L, opts);
    const body = [
      subtitle || title,
      '',
      P.about(title, span),
      ...(chapters.length >= 3 ? ['', P.chapters, ...chapters.map(c => `${c.clock} ${c.label}`)] : []),
      '',
      P.note,
      '',
      hash.join(' ')
    ];
    const description = body.join('\n').slice(0, 4900);
    const text = ['TITLE', title, '', 'DESCRIPTION', description, '', 'TAGS', tags.join(', '), '', 'HASHTAGS', hash.join(' '), ...(titles.length ? ['', 'TITLE IDEAS', ...titles] : [])].join('\n') + '\n';
    return { lang: L.id, title, description, tags, hashtags: hash, titles, chapters: chapters.length >= 3 ? chapters : [], text };
  }

  return {
    W, H, CY, LAYOUTS, layoutOf, INTRO, OUTRO, LEAD, TAIL, MIN_ERA, ERA_SECONDS, MIN_MINUTES, MAX_MINUTES, DEFAULT_MINUTES, LENGTHS, MAX_ERAS, CATEGORIES, categoryOf, KINDS, inferKind, kindOf, MOODS, FLAGS, THEMES, MARKERS, ICONS, PALETTE,
    HISTORY_LOOKS, MIGRATION_TRANSPORTS, MIGRATION_CARRIES, MIGRATION_HEADWEAR, migrationRoute, migrationBeatAt, SPOTLIGHT_LABELS, SITE_FORMS, TRADE_TRANSPORTS, borderChanges, BANNER_PATTERNS, STORY_MODES, storyModeOf, VIDEO_FORMATS, isVideoFormat, CITY_SITES, ILLUSTRATIONS, SCENES, TIMING, cuesOf, BATCH, NARRATION_MIN, NARRATION_MAX, buildOutlineInstruction, buildErasInstruction, extractJson, parseOutline, parseEras, checkEras, fixText, assemble,
    eraCount, options, problems, yearLabel, publishPack, hookOf, headlineOf, figureOf, chibiCast, chibiPrompt, photoCast, photoPrompt, CAMPAIGN_KINDS, buildTitlesInstruction, parseTitles, clock, LANGUAGES, langOf, strings, normalizeScript, compile, openingOf, stateAt, counterAt, chunksOf, subtitleAt, flyCam, fit, speakSeconds, bigRingsBox, easeInOut, clamp, lerp, mer, unmerLat, hex, num, words, flat, WORLD_VIEW
  };
});
