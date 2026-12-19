# Muse Video Studio 1.26.65

Sửa lỗi «Không thấy yêu cầu hiện trong chat Muse. Mở cửa sổ Muse tài khoản 1 xem Muse có nhận tin nhắn không» ở bước Muse vẽ mẫu xe / pháo thiếu (bản 1.26.64).

- Nguyên nhân: lệnh nhờ Muse vẽ mẫu thiếu dòng mốc cuối `MSEND…` nên app không nhận ra tin nhắn đã hiện trong chat Muse (Muse vẫn nhận được tin).
- Đã thêm dòng mốc; test mới đọc chat bằng đúng bộ đọc thật của app (`readChatReply`) để lỗi này không lặp lại.

Cài 1.26.65, mở lại truyện Hengyang, bấm «Dựng video». Nếu còn lỗi, gửi lại log.

Mọi thứ khác như 1.26.64: xem docs/muse-1.26.64-notes.md.
