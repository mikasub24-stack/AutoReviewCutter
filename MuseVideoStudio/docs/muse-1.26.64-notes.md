# Muse Video Studio 1.26.64

Sửa lỗi «Live3D không thể nạp cảnh: Cảnh 29: chưa có mẫu howitzer của phe jp cho thời kỳ này; không tự chọn mẫu khác» (truyện Hengyang) và mọi lỗi cùng loại: xe / pháo mà Live3D chưa có mẫu của nước đó.

Cách làm mới: thiếu mẫu thì **Muse viết lệnh vẽ, Live3D tự dựng chi tiết**, không bỏ đơn vị và không thay bằng hình đơn giản hay mẫu nước khác.

- Lúc viết xong truyện, Muse so từng đơn vị xe / pháo / xe tăng / máy bay trực thăng với bảng mẫu thật của Live3D. Chỗ nào chưa có (ví dụ pháo của Nhật), Muse nhờ ChatMuse viết «lệnh vẽ» bằng bộ dựng hình của Live3D: tên mẫu thật, kích thước thật, hàng chục bước (tiện nòng, khoét lỗ, đối xứng, lặp bu-lông…), vật liệu, sơn.
- Mẫu được kiểm bằng chính bộ dựng hình của Live3D (phải chạy được, đúng cỡ, đủ chi tiết, chạm đất, một vật liền). Sai thì gửi lại kèm góp ý chỗ sai, tối đa 3 lần; vẫn chưa đạt thì dùng mẫu vẽ sẵn của app (hiện có pháo), không bỏ qua.
- Mẫu lưu trong truyện và trong thư viện trên máy (`life-model-library.json` ở thư mục dữ liệu app): truyện sau cần cùng mẫu thì dùng lại, không phải nhờ Muse nữa.
- Lúc dựng video, mẫu tự vẽ được gắn vào cảnh thay cho đơn vị đó: đúng số lượng, đi theo đúng đường đi và hướng của đơn vị, quay nòng về phía mục tiêu, pháo / xe tăng bắn thì đạn nổ ở chỗ mục tiêu. Nếu đơn vị đó là phe duy nhất của một bên, thêm một tổ lính đứng ở chỗ pháo (kíp pháo) để trận vẫn đủ hai phe.
- **Truyện đã viết sẵn (như Hengyang) không phải viết lại:** bấm «Dựng video», Muse tự vẽ bù phần còn thiếu rồi dựng. Bản vẽ bù được lưu vào truyện.
- Còn thiếu mẫu vẽ nào thì báo rõ cảnh nào, vật nào ngay trước khi mở Live3D.

Giới hạn: bánh xe quay, nòng giật lùi chưa có cho vật tự vẽ (chỉ di chuyển, quay hướng, đạn nổ). Chưa chạy bằng ChatMuse thật và chưa dựng thử trong Live3D thật: cài 1.26.64, mở lại truyện Hengyang, bấm «Dựng video». Nếu còn lỗi, gửi lại log.

Mọi thứ khác như 1.26.63: xem docs/muse-1.26.63-notes.md.
