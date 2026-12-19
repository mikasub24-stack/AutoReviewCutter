# Muse Video Studio 1.26.66

Gộp sửa 1.26.65 (mốc MSEND, app không còn báo «không thấy yêu cầu hiện trong chat Muse») và nâng bộ kiểm mẫu Muse vẽ, dựa trên mẫu pháo ChatMuse thật vừa trả về.

- Mẫu thật của ChatMuse: đúng ý (giáp che, bánh, càng, ống ngắm) nhưng nòng đặt lơ lửng trên cao và bu-lông rơi xuống đất, vì «rotate» không ghi pivot thì quay quanh tâm bộ phận, «array» có deg+axis quay quanh gốc tọa độ.
- Bộ kiểm mới: tách lưới thành các khối liền nhau, khối nào không chạm vào thân (cách ≤ 6 cm) là lơ lửng. Báo Muse: bao nhiêu khối, khối lớn nhất cỡ nào, ở đâu, cách thân bao xa, kèm cách sửa (pivot:[0,0,0] rồi mới move; dựng vật lặp quanh gốc rồi array rồi mới move). Trước đây chỉ báo «cỡ vật sai», không chỉ đúng nguyên nhân.
- Lệnh gửi Muse nói rõ hơn về pivot và array.
- Muse sửa 3 lần vẫn chưa đạt thì dùng mẫu pháo vẽ sẵn của app (đã kiểm không có khối rời).

Cài 1.26.66, mở lại truyện Hengyang, bấm «Dựng video». Nếu còn lỗi, gửi lại log.

Mọi thứ khác như 1.26.64: xem docs/muse-1.26.64-notes.md.
