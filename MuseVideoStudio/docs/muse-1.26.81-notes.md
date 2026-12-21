# Muse Video Studio 1.26.81

Ảnh bìa YouTube của truyện chiến tranh (Binh Ba, Syracuse…): trước đây chỉ là một khung hình 3D phẳng, nhạt, chữ Georgia mỏng nằm sát đáy; bản 1.26.80 thử một ảnh AI nguyên khối nhưng vẫn không phối ảnh, nhân vật không phải 2D. Bản này **phối ảnh**: Muse vẽ các mảnh, app ghép lại.

- **Muse vẽ 2 nhân vật 2D** (`life-war-thumb.cjs` `castPrompt`): lính phe ta và lính phe địch (tên nước lấy từ `script.sides` qua `life-nations.js`, thời kỳ từ `script.era`), kiểu chibi cartoon 2D toàn thân trên NỀN ĐEN đặc, giống nhân vật chibi của tab Bản đồ. Dùng chung cho cả 3 ảnh.
- **Muse vẽ 1 nền minh họa 2D cho mỗi ảnh** (`backdropPrompt`): tranh rộng 16:9 KHÔNG có người, kể bối cảnh truyện (tiêu đề, hook, từ khóa, đoạn kể của cảnh), chừa vùng trái trầm cho tiêu đề. Không còn dùng khung 3D làm ảnh tham chiếu.
- **App ghép** (`life-thumb-text.js`): nền làm mờ nhẹ cho có chiều sâu; nhân vật được TÁCH NỀN đen (`cutBlack`: chỉ bỏ vùng tối nối liền mép ảnh, mắt/bóng áo bên trong vẫn đục), thêm viền trắng kiểu sticker và bóng đổ (`makeSticker`), đặt ở nửa phải: phe ta to ở tiền cảnh, phe địch nhỏ hơn phía sau và lật hướng; ba bố cục khác nhau cho 3 ảnh (`LAYOUTS`).
- **Chữ ít**: tối đa 2 dòng, cỡ ≤ 20% chiều cao khung, viền đen dày, dòng cuối màu nhấn; nằm nửa trái.
- Ảnh Muse vẽ lưu ở `anh-bia/nv-a`, `nv-b`, `nen-N`: «Vẽ lại chữ» dùng lại, không tốn thêm lượt vẽ. «Tạo 3 ảnh bìa» vẽ lại nhân vật ở ảnh 1 (khoảng 5–8 phút: 2 nhân vật + 1 nền), ảnh 2 và 3 chỉ vẽ nền (1–3 phút mỗi ảnh). Hàng đợi Muse đang chạy thì báo lỗi rõ ràng.
- Chỉ áp dụng cho truyện có `era` (truyện chiến tranh Live3D); truyện hoạt hình giữ cách vẽ cũ.
- Kiểm: `test/life-ai-thumb.test.cjs` (7 bài). Đã xem thử khâu ghép (tách nền, viền sticker, bố cục, chữ) trên Chrome không đầu với nhân vật giả; ảnh thật do Muse vẽ chưa xem được trong sandbox nên chất lượng nhân vật và nền phụ thuộc Muse.

> Thay bằng 1.26.82: nhân vật 2D (Muse vẽ trên nền đen) được thay bằng nhân vật 3D của Muse tách nền từ Live3D; Muse chỉ còn vẽ nền. Bản 1.26.81 chưa được dựng thành công.
