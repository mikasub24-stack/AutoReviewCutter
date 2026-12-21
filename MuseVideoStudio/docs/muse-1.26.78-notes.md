# Muse Video Studio 1.26.78

Sửa lỗi dừng cả truyện ở bước viết cảnh (nhật ký truyện Binh Ba: «Cảnh 1: Dựng cảnh 3D: đối tượng 1.architecture», Muse thử 3 lần vẫn sai rồi báo «viết thiếu hoặc sai cảnh 1»).

- **architecture của nhà tự sửa** (`src/life-layout-repair.cjs` `repairArchitecture`, gọi trong `life-write.cjs` `explainNativeStage` ngay sau `repairLayoutKinds`): bộ soát chỉ nhận architecture khi style là house / stiltHouse và đúng 7 khóa (country, region, period, wall, entry, porch, pitch). Nay Muse tự bỏ khóa lạ (roof, floors…), đưa vách / cửa ngoài danh sách về giá trị gần nhất theo từ khóa, porch dạng chữ thành true/false, pitch ghi phần trăm (45) thành 0,45, cắt chữ dài quá 65 ký tự, hạ pitch nhà sàn xuống ≤ 0,53. Architecture gắn cho lều / võng, không phải object, hoặc thiếu nước / vùng / thời kỳ thì bỏ hẳn (trường tùy chọn, không bịa địa danh).
- Lời dặn cho người lập cảnh (`src/life-plan.js`) nói rõ hơn: chỉ nhà house / stiltHouse, đúng 7 khóa.
- Kiểm: `test/life-layout-repair.test.cjs` thêm 3 bài (tái hiện đúng lỗi rồi sửa).
- Truyện đang dừng ở cảnh 1: bấm «Viết tiếp» là Muse viết lại cảnh 1 và tự sửa trường này.
