# Muse Video Studio 1.26.60

Bản 1.26.59 đã build ngày 18/12 (14:52); bản này gộp thêm các sửa Live3D (nhánh live3d-fixes) dưới đây. Mọi file Live3D đổi đều nằm trong `live3d-overlay/web`, nên một lần build Muse là đủ, không cần build lại Live3D.

- Camera phim: kiểm tra vật che (lưới tia 5x3), khoảng cách tới cột cờ, nới điều kiện khi hẻm núi hẹp.
- Cờ Ba Tư (đĩa mặt trời có cánh) và Macedon (mặt trời 16 tia) có huy hiệu; tướng (người đầu mỗi đơn vị cổ đại) mặc áo choàng và mào lông theo màu cờ.
- Âm thanh: tiếng bước hành quân theo đơn vị, đá lăn nảy, thêm sự kiện `arrow`, `javelin`, `hoof`. Ba loại sau chưa có bản thu CC0 nên im; thả WAV vào `assets/sfx/<loại>` là tự phát. Không tổng hợp âm thanh.
- Cận chiến thời cổ: lính trong tầm 3,4 m của địch quay mặt vào địch và đâm giáo theo nhịp (xoay xương tay/thân, mũi giáo chĩa đúng địch), phát sự kiện `clash` mượn bản thu `hit`. Chỉ là động tác đâm; chưa có chém kiếm, chưa tự gây thương vong (người ngã vẫn theo mốc kịch bản).
- Camera bỏ chỗ đứng sát vách dốc (tia trong 5 m đầu đã đâm vào sườn cao hơn máy).
- Chém kiếm/rìu thời cổ (giơ cao rồi bổ chéo); quân đứng yên có chuyển động sống (thở, đổi chân, đảo mắt).
- Âm thanh thật mới (Kenney CC0, ghi nguồn): `clash` kim loại va, `swish` kiếm vút gió, `arrowhit`/`spearhit` gỗ/mây trúng. Tên và lao bay dùng lại tiếng vút gió thật (nhỏ). Dây cung, vó ngựa, tiếng hô vẫn im.
- Giao chiến: nhát đâm/chém/tên trúng có xác suất làm địch ngã (tối đa 35% mỗi đơn vị, luôn còn ≥ nửa, cờ/chỉ huy chỉ ngã theo mốc kịch bản); kỵ binh đâm giáo khi lao vào địch.
- Trung cổ: áo giáp xích có vạt xích tới gối (không còn váy trắng Hy Lạp), mũ chóp không còn mào lông ngựa thừa từ thư viện.
- Camera: chọn góc phải thấy rõ đơn vị (đủ lớn, không bị đồi che), ngắm vào đơn vị khi không có địch đích.
- Lính đứng trên tường thành/tháp: khóa `high` (0–40 m) ở mốc của đơn vị bộ binh; lính đứng giữa các lỗ châu mai, đi lên/xuống theo mốc, chỉ giao chiến với địch cùng tầng (chênh quá 2,2 m thì không đâm chém được nhau, chỉ bắn tên/lao).
- Trận biển: đơn vị `galley` (chiến thuyền chèo cổ đại: mõ đồng, mái chèo khua, thủy thủ bắn tên), `destroyer`, `patrol_boat`, `landing_craft`, `sampan`. Tàu chạy theo mốc, chòng chành, khu trục hạm xoay tháp pháo bắn (nổ trúng hoặc cột nước), `losses` làm tàu nghiêng, cháy rồi chìm. Mặt biển = terrain.height 0, relief 0, mat finish `water` (KHÔNG dựng bằng khối part vì khối part bám đáy). Camera tự nhân khoảng cách theo cỡ tàu và không chui vào thân tàu. Tiếng mái chèo/máy tàu dùng sự kiện `oars`, `boat` có sẵn bản thu thật.
- Biển có sóng thật (ocean.js, sóng ±0,5 m): cảnh có đơn vị tàu tự thay mặt nước phẳng bằng biển nhấp nhô, tàu nhấp nhô theo sóng.
- Mặt đất kéo dài ra ngoài mép bản đồ (thoải dần, ngả màu sương trời) nên camera nhìn lệch mép không còn thấy khoảng xám trống (Ben Het cảnh 18); cảnh có bãi biển + tàu giữ nguyên bãi, biển phủ phần đất thấp hơn 0.
- Âm thanh thật mới (CC0, ghi nguồn): `arrow` tiếng bật dây cung (MedicineStorm), `hoof` vó ngựa đi nước kiệu/nhanh (EZduzziteh, phát liền mạch như tiếng máy xe), `shout` tiếng hò xông trận và `grunt` tiếng rên khi ngã (HaelDB). Live3D gửi `shout` khi đơn vị xông (advance) tới địch gần ≤ 45 m, `grunt` mỗi người ngã. Chú ý: các file này lấy từ bản sao CC0 của zuujis-cc0 trên GitHub (trang OpenGameArt gốc không truy cập được từ máy dựng), nên ghi nguồn gốc nhưng chưa đối chiếu giấy phép trên trang gốc; tôi chỉ kiểm bằng sóng âm, chưa nghe bằng tai.
- Giới hạn đã biết: nhạc nền `war_tension_1..3.mp3` do Muse tự tổng hợp bằng mã (`tools/audio/make_war_music.py`, xem `assets/audio/NGUON-NHAC.md`), không dùng nhạc của ai ; đã thử cảnh tự dựng: Ba Tư (kịch bản thật 41 cảnh), công thành trung cổ, hải chiến cổ đại và Thế chiến 2, đổ bộ, xe tăng Xô-Đức, Ben Het; chưa nghe âm thanh bằng tai, chưa thử Thế chiến 1 hào chiến, máy bay.
