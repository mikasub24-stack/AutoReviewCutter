# Nguồn nhạc nền `war_tension_1..3.mp3`

Ba bản nhạc này do Muse TỰ SOẠN VÀ TỔNG HỢP bằng mã, không dùng mẫu âm thanh hay bản nhạc của ai nên không có bên thứ ba giữ bản quyền (không dính Content ID do nhạc của người khác).

- Mã tạo: `tools/audio/make_war_music.py` (numpy/scipy; hạt giống ngẫu nhiên cố định 20261211). Chạy `python3 tools/audio/make_war_music.py <thư mục ra>` ra `war_tension_1..3.wav` (150 giây, stereo, 44,1 kHz), mã hóa mp3 128 kbps bằng ffmpeg.
- Đã kiểm lại 2026-12-18: chạy lại mã rồi so phổ trung bình dài hạn với từng file mp3 trong repo, mỗi file khớp bản tái tạo cùng số (tương quan ≥ 0,988) và khác rõ hai bản còn lại (≤ 0,61).
- Nhạc do máy tổng hợp: khi đăng YouTube nên bật mục khai báo nội dung do AI/tổng hợp nếu nền tảng yêu cầu cho video của bạn.
