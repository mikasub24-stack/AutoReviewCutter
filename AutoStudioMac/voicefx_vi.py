# -*- coding: utf-8 -*-
"""TEN TIENG VIET cho hieu ung giong CapCut + phan loai 'Giong doc' / 'Bo loc giong'.
 - Thu vien pycapcut dat ten hieu ung bang tieng Anh / tieng Trung; CapCut ban tieng Viet tu dich ten khi hien thi (ten KHONG nam trong file project), nen o day co bang dich rieng.
 - Cac ten da doi chieu voi chu CapCut tieng Viet hien tren man hinh: Giong nam kho tinh, Yeu tinh, Dua tre, Tu tinh, Soc chuot, Phat thanh vien, Heli, Thieu nien, Tieng vang, Mic bi vo, Giong noi day dan, Giong noi sac net...
   Cac ten con lai la ban dich cua Auto Studio nen co the khac chu CapCut mot chut; hieu ung ap vao project van la dung hieu ung (theo ma so, khong theo ten).
 - DA KIEM CHUNG bang project that cua CapCut: «Ngot ngao» (Bo loc giong noi) co ma tai nguyen 7320193577613529602 = hieu ung 小甜甜 trong pycapcut (loai scene).
 - Khoa cua bang = TEN GOC trong pycapcut. Ten chua co trong bang thi hien nguyen ten goc (ban pycapcut moi them hieu ung van chon duoc).
 - VOICE = cac hieu ung la 'giong nhan vat' (nam / nu / tre em / phu thuy / robot...), xep vao o 'Giong doc'; phan con lai la 'Bo loc giong' (vang phong, mic, dien thoai, radio...).
Khong import gi o day (chi du lieu)."""

VI = {
    # ---- ten Latin, hieu ung mien phi
    "Bibble": "Bibble", "Big House": "Căn nhà lớn", "Cranky Kitten": "Mèo con gắt gỏng", "Dramarama": "Dramarama", "Elfy": "Yêu tinh",
    "Fussy Male": "Giọng nam khó tính", "Good Guy": "Chàng trai tốt bụng", "Lois": "Lois", "Pierce G": "Pierce G", "Psychic": "Nhà ngoại cảm",
    "Roba": "Roba", "Santa": "Ông già Noel", "Spill the Tea": "Buôn chuyện", "Squirrel": "Sóc", "Witch": "Phù thủy", "bestie": "Bạn thân",
    "energetic": "Tràn đầy năng lượng",
    # ---- ten Trung, mien phi
    "亚裔美甲师": "Thợ làm móng gốc Á", "低保真": "Lo-fi", "低声尖叫的人": "Người hét thì thầm", "变戏法的人": "Nhà ảo thuật", "合成器": "Bộ tổng hợp (synth)",
    "回音": "Tiếng vang", "大叔": "Giọng chú (đại thúc)", "女王": "Nữ hoàng", "女生": "Giọng nữ", "小甜甜": "Ngọt ngào", "怪物": "Quái vật",
    "扩音器": "Loa phóng thanh", "杰茜": "Jessie", "没电了": "Hết pin", "电音": "Giọng điện tử", "男生": "Giọng nam", "花栗鼠": "Sóc chuột",
    "萝莉": "Loli (bé gái)", "颤音": "Rung giọng (vibrato)", "麦霸": "Vua micro", "黑胶": "Đĩa than",
    # ---- ten Latin, can CapCut Pro
    "ASMR": "ASMR", "Alien Distortion": "Người ngoài hành tinh méo tiếng", "Ambitious Guy": "Anh chàng tham vọng", "Auditorium": "Giảng đường",
    "Autotune": "Autotune", "B&W TV": "TV đen trắng", "Bahh": "Bahh (tiếng cừu)", "Bandpass Reverb": "Vang lọc băng tần", "Bar Performance": "Biểu diễn ở quán bar",
    "Bathroom": "Phòng tắm", "Bianca": "Bianca", "Booming": "Vang rền", "Botilda": "Botilda", "Broadway 1": "Broadway 1", "Broadway 2": "Broadway 2",
    "Cassette Tape": "Băng cassette", "Cat Translator": "Máy dịch tiếng mèo", "Comedy Gil": "Gil hài hước", "Commuting": "Trên đường đi làm",
    "Crystal Clear": "Giọng rõ", "Daniel": "Daniel", "David": "David", "Desert": "Sa mạc", "Distorted Mic": "Mic méo tiếng", "Distrorted Electron": "Điện tử méo tiếng",
    "Divina": "Divina", "Doll": "Búp bê", "Double Trouble": "Rắc rối kép", "Drip Vocals": "Giọng sành điệu", "Drowned Out": "Bị át tiếng", "E·T": "E.T. (người ngoài hành tinh)",
    "Echo II": "Tiếng vang 2", "Echo Plus": "Tiếng vang Plus", "Ecko": "Ecko", "Ethereal": "Thanh thoát", "Ethereal II": "Thanh thoát 2",
    "Excited Female": "Giọng nữ hào hứng", "Excited Male": "Giọng nam hào hứng", "Female Sales": "Nữ nhân viên bán hàng", "Flirty Female": "Giọng nữ nũng nịu",
    "Flute Converter": "Chuyển thành tiếng sáo", "Full Stack": "Full Stack", "Full Voice": "Giọng nói đầy đặn", "Fuller Voice": "Giọng nói đầy đặn hơn",
    "Giant": "Người khổng lồ", "GingerBread": "Bánh gừng", "Gloria": "Gloria", "Gloria 2": "Gloria 2", "Granny": "Bà lão", "Gravelly Alien": "Người ngoài hành tinh giọng khàn",
    "Greek Guy": "Anh chàng Hy Lạp", "Guitar Delay": "Trễ tiếng guitar", "Hell": "Địa ngục", "Homer": "Homer", "Ice Cave": "Hang băng", "In The Rain": "Trong mưa",
    "In The Wind": "Trong gió", "In Womb": "Trong bụng mẹ", "Indoor Voice": "Giọng trong nhà", "Intercom": "Bộ đàm", "Interference": "Nhiễu", "John": "John",
    "Kiddo": "Đứa trẻ", "Leo": "Leo", "Live House": "Live House", "Live Music": "Nhạc sống", "Live broadcast": "Phát sóng trực tiếp", "Losing Sanity": "Mất trí",
    "Market Broadcast": "Loa chợ", "Mermaid": "Nàng tiên cá", "Mic Malfunction": "Mic trục trặc", "Movie Announcer": "Giọng đọc trailer phim", "Muffler": "Giọng ù ù",
    "Music Enhancer": "Tăng cường âm nhạc", "Naive Girl": "Cô bé ngây thơ", "No Bass": "Cắt bass", "Office": "Văn phòng", "Old Hollywood": "Hollywood xưa",
    "Opposite Duo": "Cặp đôi đối lập", "Parking Lot": "Bãi đỗ xe", "Phone Call": "Cuộc gọi điện thoại", "Playful": "Tinh nghịch", "Podcast": "Podcast",
    "Police officer": "Cảnh sát", "PsyElectro": "Psy Electro", "Radiant Echo": "Vang rực rỡ", "Radio Announer": "Phát thanh viên", "Rap Attitude": "Chất rap",
    "Retro Vibe": "Chất hoài cổ", "Rick": "Rick", "Simon": "Simon", "Singer Focus": "Nổi bật giọng hát", "Sound Widener": "Mở rộng âm thanh", "Space Robot": "Robot không gian",
    "Street Anthem": "Nhạc đường phố", "Super Echo": "Siêu tiếng vang", "The Voice": "The Voice", "Tube TV": "TV ống đèn", "Valley": "Thung lũng", "Valley Girl": "Valley Girl",
    "Voice Crisper": "Giọng nói sắc nét", "Voice Focus": "Tập trung giọng nói", "Werewolf": "Người sói", "Wispy": "Giọng ma mị", "Zombie": "Zombie",
    "1950s Announcer": "Phát thanh viên thập niên 1950", "3D Surround Sound": "Âm thanh vòm 3D", "8-bit": "8-bit", "teenager": "Thiếu niên",
    # ---- ten Trung, can CapCut Pro
    "IP动画人物": "Nhân vật hoạt hình IP", "一群花栗鼠": "Một bầy sóc chuột", "人声增强": "Tăng cường giọng nói", "低保真扩音器": "Loa lo-fi", "低音增强": "Tăng âm trầm",
    "便宜麦克风": "Mic rẻ tiền", "信号不好": "Sóng yếu", "军事广播": "Phát thanh quân sự", "冥想": "Thiền định", "合唱": "Hợp xướng", "听力受损": "Nghe kém",
    "和声2": "Hòa âm 2", "和声": "Hòa âm", "回忆人声": "Giọng hồi tưởng", "坏掉的麦克风": "Mic bị vỡ", "声码器": "Vocoder", "复古电影": "Phim cổ điển",
    "外星电波": "Sóng ngoài hành tinh", "失落灵魂": "Linh hồn lạc lối", "守卫娃娃": "Búp bê hộ vệ", "宽立体声": "Stereo rộng", "小喇叭": "Kèn nhỏ", "小黄人": "Người vàng nhỏ",
    "山洞cave": "Hang động", "房间": "Trong phòng", "打电话中": "Đang gọi điện", "拳击播报员": "Bình luận viên quyền anh", "教堂": "Nhà thờ", "教室": "Lớp học",
    "无限回声": "Vang vô hạn", "时光扭曲": "Méo thời gian", "机上广播aircraft broadcast": "Thông báo trên máy bay", "机器人": "Robot", "氦气": "Heli", "水下": "Dưới nước",
    "波浪": "Sóng nước", "浴室": "Nhà tắm", "深邃人声": "Giọng trầm sâu", "演唱会": "Buổi hòa nhạc", "电话": "Điện thoại", "电音转换": "Chuyển giọng điện tử",
    "留声机": "Máy hát đĩa", "破坏声": "Âm thanh hỏng", "磁性": "Từ tính", "管道": "Trong ống", "综艺真人秀主角": "Nhân vật chính gameshow", "老式家庭录像": "Video gia đình xưa",
    "老式电话": "Điện thoại xưa", "蚊子": "Muỗi", "超级混响": "Siêu vang (reverb)", "超重低音": "Siêu trầm", "跑调": "Lạc tông", "迷幻": "Huyền ảo", "遥远呼唤": "Tiếng gọi từ xa",
    "重噪点电音扩音器": "Loa điện tử nhiễu nặng", "金属管道": "Ống kim loại", "震撼全景音": "Âm thanh vòm chấn động", "音乐厅": "Phòng hòa nhạc", "风扇": "Quạt", "风琴": "Đàn organ",
    "高解析人声": "Giọng độ nét cao", "高音增强": "Tăng âm cao", "鬼故事": "Chuyện ma", "鸟叫": "Tiếng chim hót", "麦克风2": "Micro 2", "鼓掌": "Vỗ tay",
}

# Hieu ung la 'giong nhan vat' -> o "Giong doc" (khop tab "Giong doc" cua CapCut). Con lai -> "Bo loc giong".
VOICE = frozenset("""
Bibble|Cranky Kitten|Dramarama|Elfy|Fussy Male|Good Guy|Lois|Pierce G|Psychic|Roba|Santa|Spill the Tea|Squirrel|Witch|bestie|energetic
亚裔美甲师|低声尖叫的人|变戏法的人|大叔|女王|女生|怪物|杰茜|男生|花栗鼠|萝莉
Ambitious Guy|Bahh|Bianca|Botilda|Cat Translator|Comedy Gil|Daniel|David|Divina|Doll|Double Trouble|E·T|Ecko|Excited Female|Excited Male|Female Sales|Flirty Female
Giant|GingerBread|Gloria|Gloria 2|Granny|Gravelly Alien|Greek Guy|Homer|John|Kiddo|Leo|Mermaid|Movie Announcer|Naive Girl|Opposite Duo|Playful|Police officer
Radio Announer|Rick|Simon|Space Robot|Valley Girl|Werewolf|Zombie
IP动画人物|一群花栗鼠|守卫娃娃|小黄人|拳击播报员|机器人|磁性|综艺真人秀主角|蚊子
""".replace("\n", "|").split("|")) - {""}
