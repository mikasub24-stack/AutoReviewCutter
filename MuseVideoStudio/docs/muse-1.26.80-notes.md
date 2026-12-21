# Muse Video Studio 1.26.80

> Cách làm này (ảnh AI nguyên khối kèm khung 3D tham chiếu) đã được thay bằng cách phối ảnh nhân vật 2D ở bản 1.26.81, xem `muse-1.26.81-notes.md`.

Ảnh bìa YouTube của truyện chiến tranh (Binh Ba, Syracuse…) trước đây chỉ là một khung hình 3D phẳng, nhạt, chữ Georgia mỏng nằm sát đáy. Bản này để **Muse vẽ ảnh bìa bằng AI**.

- **Muse vẽ nền** (`life-war-thumb.cjs` `aiThumbPrompt`, `main.cjs` `museImageFile`, `life-main.cjs` `lifeAiThumb`): mỗi ảnh gửi MỘT việc vẽ ảnh (kind image, 16:9) vào hàng đợi Muse, kèm khung Live3D của đúng cảnh làm ảnh tham chiếu. Lời nhắc kể câu chuyện của video chỉ qua một cái nhìn: tiêu đề, câu hook, các từ khóa chủ thể (xe tăng, trung đoàn, làng…), khoảnh khắc của cảnh. Bố cục kiểu ảnh bìa phóng sự hút khách: phối cảnh sâu, góc rộng, nhân vật/xe rất to ở tiền cảnh TÁCH khỏi nền bằng viền sáng và quầng sáng, lực lượng đối đầu ở giữa, bối cảnh xa mờ trong khói và ánh nổ, màu rực, chừa vùng trái trầm cho tiêu đề; KHÔNG chữ, không máu, nhân vật vô danh. Mỗi ảnh khoảng 1–3 phút, tối đa 8 phút. Hàng đợi Muse đang chạy thì báo lỗi rõ ràng, không đè.
- **Chữ do app vẽ** (`life-thumb-text.js` `drawHook`, `Plan.thumbLines`): chữ HOA tối đa 2 dòng (cỡ ≤ 20% chiều cao khung), dày, viền đen, bóng, hơi nghiêng, nằm nửa trái trên lớp tối nhẹ; dòng cuối màu nhấn (vàng / cam). Chữ ít để hình kể chuyện. Màu nền được đẩy đậm nhẹ (saturate, contrast).
- **Nền lưu lại** ở `anh-bia/nen-ai-N.png`: «Vẽ lại chữ» dùng lại nền, không tốn thêm lượt vẽ của Muse; thẻ cũ chưa có nền AI thì «Vẽ lại chữ» vẫn dùng khung Live3D như trước.
- Chỉ áp dụng cho truyện có `era` (truyện chiến tranh Live3D); truyện hoạt hình giữ cách vẽ cũ.
- Kiểm: `test/life-ai-thumb.test.cjs` (6 bài: lời nhắc, ngắt chữ, vẽ chữ, nối IPC/hàng đợi/giao diện), `test/life.test.cjs` thêm tên lệnh `lifeAiThumb`. Đã xem thử kiểu chữ trên Chrome không đầu; ảnh nền do Muse vẽ thì chưa xem được trong sandbox.
- Dùng: bản mới → «Tạo 3 ảnh bìa» (hoặc «Vẽ lại 3 ảnh bìa»); không chạy hàng đợi Muse khác lúc đang vẽ.
