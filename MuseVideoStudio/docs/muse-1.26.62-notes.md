# Muse Video Studio 1.26.62

Sửa tiếp lỗi «Muse viết thiếu hoặc sai cảnh» ở truyện Hengyang sau 1.26.61.

- Nền (terrain) và ánh sáng (light) của một cảnh chỉ có một, nên nhiều chi tiết cùng tả nền (đất thành phố, bờ sông, đường ray...) giờ cùng nối vào `@terrain` / `@light` được. Trước đây Muse tự nối hết vào `@terrain` rồi tự báo «hình @terrain đã dùng cho chi tiết khác», bấm «Viết tiếp» vẫn lặp lại.
- Lỗi «đối tượng N không hợp lệ hoặc dạng hình chưa hỗ trợ» giờ nói rõ sai gì: id sai định dạng (kèm id đó), id trùng, hay dạng hình không có (kèm danh sách dạng được dùng), để Muse tự sửa ở lượt viết sau. Lỗi ID của bản bóc tách chi tiết cũng nói rõ như vậy.
- Id chi tiết trong bản bóc tách giờ tối đa 36 ký tự, bằng giới hạn id đối tượng của Live3D (trước là 40 nên id 37–40 ký tự lọt qua rồi bị Live3D từ chối).

Chưa chạy lại truyện Hengyang bằng AI thật: bạn cài 1.26.62 rồi bấm «Viết tiếp». Nếu còn lỗi, log giờ sẽ nói rõ đối tượng nào sai và vì sao; gửi lại log đó.

Mọi thứ khác như 1.26.61: xem docs/muse-1.26.61-notes.md.
