# Muse 1.26.93 — nhận video khi Muse chỉ hiện ảnh bìa

- Từ file «Xuất thông tin lỗi chat» (1.26.92, TK5): video đã xong hiện dưới dạng khung `data-hatch-video-wrapper`
  chỉ có ảnh bìa, chưa có thẻ `<video>`. Tool chỉ tìm `<video>` nên cứ chờ, không tải.
- Nay khung đó được tính là video: chuột phải → «Tải xuống». Video ảnh đại diện động của Muse bị loại.
- File thông tin lỗi ghi thêm trạng thái khung video (không ghi địa chỉ).
- Đã thử trên trang giả dựng theo file đó; chưa thử trên Muse thật.
