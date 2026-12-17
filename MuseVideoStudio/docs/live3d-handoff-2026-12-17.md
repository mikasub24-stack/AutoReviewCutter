# Bàn giao lỗi Muse / Live3D — 17/12/2026

## Nền mã và phạm vi

- Nhánh này checkout được toàn bộ cây mã công khai trên nền tag `muse-studio-v1.26.47`. Đã đưa trực tiếp các thay đổi theo dõi tiến độ, sao chép log và ngừng thử lại khi lỗi dữ liệu vào mã nguồn nhánh.
- **Đây không phải bộ mã nguồn đầy đủ tương ứng chính xác với bộ cài 1.26.54.** Bộ cài có thêm các thay đổi và tài nguyên Live3D chưa có trong tag trên. Giữ nguyên nền render của tag; không ghép lẫn các tệp đóng gói làm một bản “1.26.54” giả.
- [Patch khớp ba tệp nguồn trong bộ cài 1.26.54](https://github.com/mikasub24-stack/AutoReviewCutter/commit/52e4d255186a77105cceb06fc0c83ab1402bf707) dùng trên nền nguồn 1.26.52 phù hợp. Không áp patch đó trực tiếp lên tag 1.26.47.
- Không build installer, không công bố release, không đổi `main`.

## P0 — Cảnh không nạp được và không ra khung

Trên Windows, bài lịch sử 41 cảnh đã viết xong và qua bước lời đọc. Cảnh 1 bị renderer báo thiếu dữ liệu bắt buộc (trường log: `tl.sides`); bộ đếm vẫn **0/10.626**. Bản 1.26.53 lặp lại sau khoảng ba phút mà không có khung. Log 1.26.54 trên máy người dùng cho thấy lỗi tại 14:59:13, sau lúc bắt đầu nạp 14:59:12, và dừng tự thử lại. **Đã sửa vòng lặp, chưa sửa dữ liệu cảnh hoặc xác nhận MP4.** Không kết luận các lô còn lại lỗi cùng nguyên nhân.

Cần kiểm tra hợp đồng dữ liệu giữa phần tạo kịch bản và phần nạp cảnh trên cùng phiên bản, trước khi mở các tiến trình vẽ. Dùng cảnh dựng không giao tranh để kiểm: dữ liệu hợp lệ phải ra khung thật, số khung tăng rồi mới ghép; dữ liệu cố ý thiếu kích thước hoặc vật liệu phải báo đúng cảnh, không tự thử lại. Giữ nguyên cảnh đã hoàn thành và bản gốc; không xóa dự án hay tự thay nội dung. Không chạy lại nguyên bộ phim chỉ để kiểm lỗi này.

## P1 — Các điểm hình ảnh báo riêng, chưa sửa và chưa kiểm lại

| Điểm báo | Tiêu chí kiểm bằng clip ngắn |
|---|---|
| Cành cây lọt ngang khung | So khung đầu và giữa đoạn, không che chủ thể hoặc chui qua camera. |
| Khoảng 1 giây đầu cảnh 1 bị trống | So giây đầu khung theo khung ở 30 fps; hết khoảng trống, không dịch lời đọc. Đây là báo lỗi hình ảnh riêng, chưa chứng minh cùng nguyên nhân P0. |
| Quần áo và dáng đi chưa soi cận | Kiểm cận tay, khuỷu, gối, bàn chân, vai và nếp vải; không xuyên người, không trượt chân hay giật khi lặp. |
| Màu bao cát quá nhạt | So trước/sau trong cùng góc máy và ánh sáng; giữ chất liệu vải, không đổi ánh sáng toàn cảnh để bù màu. |

## Kiểm tra trong nhánh này

`node MuseVideoStudio/test/render-diagnostics-hotfix.cjs`: worker giả lập, kiểm báo nạp → khung đầu và ngắt khi dữ liệu cảnh lỗi. Đây là kiểm thử mã, **không** chứng minh render thật, 30 fps hay xuất MP4 trên Windows.
