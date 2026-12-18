# Muse Video Studio 1.26.59

Gộp bản 1.26.58 với các sửa Live3D (nhánh live3d-fixes). Mọi file Live3D đổi đều nằm trong `live3d-overlay/web`, nên một lần build Muse là đủ, không cần build lại Live3D.

- Camera phim: kiểm tra vật che (lưới tia 5x3), khoảng cách tới cột cờ, nới điều kiện khi hẻm núi hẹp.
- Cờ Ba Tư (đĩa mặt trời có cánh) và Macedon (mặt trời 16 tia) có huy hiệu; tướng (người đầu mỗi đơn vị cổ đại) mặc áo choàng và mào lông theo màu cờ.
- Âm thanh: tiếng bước hành quân theo đơn vị, đá lăn nảy, thêm sự kiện `arrow`, `javelin`, `hoof`. Ba loại sau chưa có bản thu CC0 nên im; thả WAV vào `assets/sfx/<loại>` là tự phát. Không tổng hợp âm thanh.
- Cận chiến thời cổ: lính trong tầm 3,4 m của địch quay mặt vào địch và đâm giáo theo nhịp (xoay xương tay/thân, mũi giáo chĩa đúng địch), phát sự kiện `clash` mượn bản thu `hit`. Chỉ là động tác đâm; chưa có chém kiếm, chưa tự gây thương vong (người ngã vẫn theo mốc kịch bản).
- Camera bỏ chỗ đứng sát vách dốc (tia trong 5 m đầu đã đâm vào sườn cao hơn máy).
- Chém kiếm/rìu thời cổ (giơ cao rồi bổ chéo); quân đứng yên có chuyển động sống (thở, đổi chân, đảo mắt).
- Âm thanh thật mới (Kenney CC0, ghi nguồn): `clash` kim loại va, `swish` kiếm vút gió, `arrowhit`/`spearhit` gỗ/mây trúng. Tên rời dây, lao, vó ngựa, tiếng hô vẫn im.
- Camera: chọn góc phải thấy rõ đơn vị (đủ lớn, không bị đồi che), ngắm vào đơn vị khi không có địch đích.
- Giới hạn đã biết: chưa thử trên kịch bản Ba Tư thật (chỉ thử bằng cảnh tự dựng); cảnh có lính sát mép bản đồ có thể thấy nền xám.
