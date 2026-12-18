# Muse Video Studio 1.26.58

Nhánh mã nguồn trên nền commit c435756c870d26002ddc13ba716654787f95f8f7. Không build hoặc tạo release khi đẩy nhánh này.

- Xuất hình ưu tiên H.264 NVIDIA NVENC; nếu không mở được encoder, dùng libx264 4 luồng. Tiến độ xuất hình và ghép âm thanh lấy từ FFmpeg, không lấy % dựng cảnh.
- Khi ghép tiếng giữ nguyên luồng hình, xuất 1080p30; chỉ thay file kết quả sau khi tạo xong MP4.
- Giữ các thay đổi Scenic: tựa Anh–Việt, ảnh bìa từ Live3D, cận cảnh nhân vật được gọi tên, âm môi trường và sửa hình/camera.
- File Muse trong src và sáu file trong live3d-overlay/web đối chiếu với bộ cài đã chuyển cho người dùng (SHA-256 51085292edabd9af08985594a433f4d3f9ec247352a28932c1961c69312805bc). Không đưa bộ cài, nhị phân Live3D/Electron, node_modules hoặc dữ liệu tác vụ lên GitHub.
- Khi được yêu cầu build về sau, dùng thư mục live3d-bin từ artifact Windows của Live3D như trước. tools/build-installer.cjs sẽ chép overlay vào bản dựng Live3D đã staged. Không dùng artifact mới hơn một cách mặc định nếu chưa kiểm tra tương thích.
- Đã thử MP4 1080p30, tiến độ FFmpeg, chuyển sang CPU khi NVENC lỗi và giữ nguyên luồng hình khi ghép tiếng. Chưa đo NVENC trên máy RTX 3060 của người dùng.
