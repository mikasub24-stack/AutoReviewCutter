# Muse Video Studio 1.26.63

Sửa lỗi «Muse viết thiếu hoặc sai cảnh 29 … battle.artillery: mốc p=0 là move nhưng không đi đâu» (truyện Hengyang).

- Diễn biến trận (`battle`) do Muse AI viết hay sai các lỗi nhỏ mà viết lại lượt nào cũng lặp lại. Giờ Muse tự sửa trước khi soát, không bắt viết lại cả cảnh:
  - pháo (howitzer) không di chuyển được: giữ ở vị trí ban đầu, các mốc «move / advance / retreat» thành «hold» (đứng bắn);
  - mốc «move / advance / retreat» mà mốc sau cùng chỗ thành «hold» (đứng yên);
  - mốc «hold» mà mốc sau ở chỗ khác thành «move».
- Các lỗi khác vẫn do bộ soát báo cho Muse viết lại: bắn thiếu mục tiêu, đi nhanh quá sức người / xe, tiến công không lại gần, rút lui không ra xa, thương vong vượt quân số…

Chưa chạy lại truyện Hengyang bằng AI thật: cài 1.26.63 rồi bấm «Viết tiếp». Nếu còn lỗi, gửi lại log.

Mọi thứ khác như 1.26.62: xem docs/muse-1.26.62-notes.md.
