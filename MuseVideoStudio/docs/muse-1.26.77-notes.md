# Muse Video Studio 1.26.77

Sửa theo góp ý về video «Syracuse»: lính đứng trên thuyền đang chìm, lính lội nước tới gối, cảnh thành phố ven biển lại phủ cát như sa mạc.

- **Bỏ thuyền khi chìm** (`native-battle.js` `abandonShip`, `native-move.js` `newOverboard/stepOverboard`): thuyền cháy thì thủy thủ và lính trên boong lần lượt nhảy xuống nước (trong 45% thời gian chìm), có bọt nước, nổi đầu ~2,6 s rồi mới chìm; không còn đứng trên sàn nghiêng.
- **Lính không lội nước tới gối** (`dryGround`): khi có biển, chỗ đứng thấp hơn mặt nước (đất thấp ven bờ bị biển phủ) được dời lên chỗ khô gần nhất, cả đội dời cùng một phía nên không vỡ hàng. Kỵ binh không bị ảnh hưởng. Hết đất khô trong 60 m thì giữ nguyên.
- **Cảnh biển không thành sa mạc** (`native-cover.js` `looksDesert`): cảnh có tàu hoặc chữ biển/cảng/Syracuse không bị coi là đồi cát nữa; không còn đoán «sa mạc» chỉ vì đất màu cát; chữ «sand/cát» một mình không đủ. `native-stage.js`: nền `coast_sand_01` mà không có bờ nước, không phải đồi cát/ven biển/sa mạc thì dùng `dry_ground_01`.
- **Lính đứng giữa biển** (`native-quay-plan.js` thuần + `native-quay.js` dựng hình, nối ở `native-battle.js` `makeQuay`): trong truyện Syracuse các cảnh «sea» có cả nền là nước, kịch bản đặt hai đội bộ binh giữa biển và tàu chỉ là vật tĩnh, nên lính đứng thẳng trên nền nước phẳng xanh nhạt. Nay dưới chân mỗi nhóm lính dựng một bến đá nhô 1,1 m khỏi sóng (cùng hàm độ cao cho người, xe và máy quay), chừa chỗ cho thân tàu (tàu như neo cạnh bến, lính sát thân tàu được đẩy sang chỗ khô), biển có sóng nhẹ thay mặt nước phẳng. Chỉ chạy khi nền là nước, có bộ binh và không có tàu thật.
- **Nền đất như cát gợn** (`native-stage.js` `groundTexture`): nền «ground» tự vẽ có vân sin lớn, dưới mưa trông như cát gợn sóng. Cảnh có trận đánh mà không nói sa mạc/bãi biển, không có bờ nước thì dùng ảnh đất khô `dry_ground_01`. Cảnh do kịch bản chọn texture riêng thì giữ nguyên.
- **Lời dặn cho người lập cảnh** (`src/life-plan.js`): thành phố ven biển, hải chiến cổ dùng đất khô/cỏ, biển là dải nước có bờ, cát chỉ là dải hẹp; tàu chỉ trong nước, lính chỉ trên đất khô cách mép nước ≥ 3 m.
- Kiểm: `test/life-ship-crew.test.cjs` (mới, 8 bài, có dữ liệu thật cảnh 1, 5, 24 của truyện Syracuse). Các bài `life-*` và `life.test.cjs` đều qua.
- **Chưa xem bằng video thật** (sandbox không dựng được cảnh). Truyện cũ phải «Dựng lại» mới có cảnh mới.
