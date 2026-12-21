# Muse Video Studio 1.26.79

Sửa theo góp ý về video Binh Ba (cảnh 4 «Tank Hit on Route Two», phút 1:35): lính bắn loạn xạ, xe tăng đứng im; máy quay kéo loạn xạ, cảnh quá nhanh.

- **Nguyên nhân (đọc kịch bản thật):** Muse ghi xe tăng Centurion chỉ có mốc move rồi hold, không có mục tiêu, nên xe đứng im giữa trận trong khi 12 lính địch bắn vào nó. Cả truyện có 18/23 xe tăng và xe tải không bao giờ nổ súng. Lính địch nhắm vào một chiếc xe nên đạn rải ngẫu nhiên ±3 m quanh tâm xe, trông loạn xạ.
- **Xe tăng yểm trợ** (`native-fire.js` `supportTarget`, nối ở `native-battle.js`): xe tăng đang đứng yên hoặc đang tiến (advance) mà bộ binh đang nổ súng thì tự chọn đơn vị địch gần nhất trong 380 m, xoay nòng và bắn. Xe cháy, đang rút lui hoặc đang hành quân thì không bắn; không có địch trong tầm thì giữ nguyên.
- **Lính bắn có hướng** (`pickFoe`, `pickCar`): nhắm vào nhóm địch gần nhất (4 người gần nhất) thay vì mọi người trong đơn vị địch; địch là xe thì nhắm thân chiếc xe gần nhất. Các đường đạn chụm lại.
- Kiểm: `test/life-fire.test.cjs` (mới, 4 bài). Chưa xem bằng video thật. Truyện Binh Ba phải «Dựng lại» mới có cảnh mới. Xe tải / xe bọc thép M113 chưa bắn (chỉ xe tăng).

## Máy quay chậm và êm (`native-film.js`)
Máy tự đạo diễn cắt góc mỗi 2,6–6,5 giây (cảnh yên ~4,4 giây) với 9 kiểu cú máy và rung tay tới .075, nên người xem không kịp nhìn. Truyện Binh Ba mỗi cảnh chỉ có một khung máy rộng, nên toàn bộ nhịp là do bộ đạo diễn tự cắt.
- Mỗi cú máy giữ lâu hơn: `MIN_SHOT 2,6 → 5,5`, `MAX_SHOT 6,5 → 10` giây; cảnh yên cắt theo `/ 9` (trước `/ 4,4`); góc mở cảnh giữ 7 giây (trước 3,4).
- Bớt kiểu cú máy: còn `medium, push, ots, sweep, crane` (bỏ low, track, reaction, front và các góc sát đất hay cắt nhanh).
- Máy trôi mượt hơn: hằng số bám theo `1,15/.9 → 1,8/1,4` và `.7/.45 → 1,1/.8`; `glideLeft 2,6 → 3,6`; rung tay giảm còn một nửa (.02→.01, chase/low .075→.035, khác .05→.022).
- Khi đẩy nhịp đầu ra sau góc mở cảnh, các nhịp sát nhau được gộp lại để không còn cú máy dưới 5,5 giây.
- Bài kiểm `test/life-battle-film.test.cjs` đổi theo nhịp mới: trong 30 giây chỉ 2–6 lần đổi cú máy, mỗi cú kế hoạch ≥ 5 giây, đường đi 30–260 m, không đâm vào lính. Bài này chạy được khi có gói `three` (`npm i three --no-save`); không có thì bỏ qua.
