# Muse 1.26.121 — tab «Mẹo mộc 3D»: vẽ nhanh hơn, giờ còn lại đúng hơn

- Bộ vẽ: chỗ tối hẳn không lấy mẫu bóng đổ nữa; đổ bóng góc dùng lại cho điểm kế bên; bỏ hàm toán chậm.
  Đo trên máy thử (Linux, 6 khung): 1,50 → 1,06 giây/khung; hình gần như không đổi.
- Khung đứng hình (hình 3D y hệt khung trước) không vẽ lại.
- Mỗi tiến trình vẽ chỉ dùng 1 luồng tính toán.
- Tiến độ đếm theo từng khung (trước đếm theo khúc 240 khung nên «còn khoảng … phút» bị thổi lên nhiều lần lúc mới chạy).
  Giờ còn lại tính theo 10 phút gần nhất, kèm giờ xong.
- Chưa đo trên Windows thật.
