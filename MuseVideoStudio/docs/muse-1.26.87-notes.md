# Muse Video Studio 1.26.87

Tab «Zoom khoa học»: **Muse tự chọn ngôn ngữ chữ** trong video.

- Ô «Ngôn ngữ chữ» có thêm lựa chọn mặc định **«Tự chọn theo ngôn ngữ của app»**: app đang tiếng Việt → chú thích, thước tỉ lệ và tiêu đề tiếng Việt; app tiếng Anh → toàn bộ chữ tiếng Anh. Đổi ngôn ngữ app thì câu mặc định của các tầng đổi theo ngay; chọn tay «Tiếng Việt» / «English» thì giữ nguyên, không đổi theo app. Lệnh dựng nhận ngôn ngữ đã quy đổi (`vi` / `en`).
- Người đã chọn tay ở 1.26.86 giữ lựa chọn cũ; người chưa chọn sẽ thấy «Tự chọn».
- Kiểm: `test/zoom-tab-smoke.cjs` thêm bước 7 (tự chọn theo app, đổi app, chọn tay không đổi theo app, lệnh nhận `lang` đúng) và `test/zoom.test.cjs` kiểm ô mặc định.
- Video vẫn không có giọng đọc: chỉ chữ trong hình đổi ngôn ngữ.
