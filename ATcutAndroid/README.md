# ATCut cho Android (bản thử 0.4)

Trình dựng video cho điện thoại (Kotlin, Jetpack Compose, Media3). Không dùng chung mã với bản máy tính.

- Dựng: nhiều video/ảnh, cắt trái/phải, chia đôi, kéo mép, sắp xếp, tốc độ, xoay, lật, đóng băng khung, tách tiếng.
- Hình: 24 bộ lọc, chỉnh màu, hiệu ứng, chuyển động, chuyển cảnh, nền mờ, 6 tỉ lệ khung.
- Xoá nền: tách người (mô hình chạy trên máy) và phông xanh; thay bằng nền mờ, màu hoặc ảnh.
- Chữ: 13 phông, nhãn dán, lớp ảnh, hoạt ảnh chữ.
- Tiếng: nhạc nền, âm thanh, ghi âm, giọng đọc, mờ dần.
- Mẫu: 8 mẫu có sẵn (chọn ảnh/video là ra), lưu dự án làm mẫu riêng.
- Phụ đề tự động và giọng đọc đi qua máy chủ CapCut (API không chính thức: có thể ngừng chạy; chỉ gửi tiếng hoặc chữ, bấm là chạy).
- Xuất 720p đến 4K vào Movies/ATCut; xuất .srt.

Build: GitHub Actions `android-atcut.yml` (đẩy lên nhánh `autostudio-android-v01`).
APK hiện ký bằng khoá thử nghiệm; đưa lên CH Play cần khoá ký riêng và bản AAB.
Phông chữ kèm theo: xem `app/src/main/assets/fonts/LICENSES.txt`.
