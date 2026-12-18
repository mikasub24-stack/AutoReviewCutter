# Muse Video Studio 1.26.59

Gộp bản 1.26.58 với các sửa Live3D (nhánh live3d-fixes). Mọi file Live3D đổi đều nằm trong `live3d-overlay/web`, nên một lần build Muse là đủ, không cần build lại Live3D.

- Camera phim: kiểm tra vật che (lưới tia 5x3), khoảng cách tới cột cờ, nới điều kiện khi hẻm núi hẹp.
- Cờ Ba Tư (đĩa mặt trời có cánh) và Macedon (mặt trời 16 tia) có huy hiệu; tướng (người đầu mỗi đơn vị cổ đại) mặc áo choàng và mào lông theo màu cờ.
- Âm thanh: tiếng bước hành quân theo đơn vị, đá lăn nảy, thêm sự kiện `arrow`, `javelin`, `hoof`. Ba loại sau chưa có bản thu CC0 nên im; thả WAV vào `assets/sfx/<loại>` là tự phát. Không tổng hợp âm thanh.
- Giới hạn đã biết: chưa có động tác đâm/chém cận chiến thời cổ; chưa thử trên kịch bản Ba Tư thật (chỉ thử bằng cảnh tự dựng); cảnh có lính sát mép bản đồ có thể thấy nền xám.
