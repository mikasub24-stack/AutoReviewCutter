# Muse Video Studio 1.26.68

Sửa video chiến trận không có tiếng súng và tiếng nổ.

- Nguyên nhân: Live3D ghi giờ của từng tiếng động theo một đồng hồ chạy từ 0 khi mở cửa sổ vẽ, không đặt về giờ thật của cảnh. Vẽ nhiều cửa sổ, vẽ tiếp sau khi dừng, hoặc cảnh đầu không bắt đầu từ giây 0 thì giờ lệch, Muse coi là ngoài cảnh và bỏ hết súng, nổ, bước chân. Cảnh rỗng như vậy cũng không dùng tiếng dự phòng nên video im lặng.
- Nay: mỗi cảnh bắt đầu, đồng hồ được đặt đúng giờ của cảnh trên cả video, tiếng súng và nổ nằm đúng chỗ.
- Cài 1.26.68 và dựng lại cảnh chiến trận từ đầu, không bấm tiếp tục: cảnh đã vẽ bằng bản cũ giữ danh sách tiếng động sai.
- Chưa kiểm bằng video thật có card đồ họa trong môi trường thử; đã kiểm bằng test mô phỏng đường đi sự kiện Live3D → Muse → trộn tiếng.
