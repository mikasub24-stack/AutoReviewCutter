# Muse Video Studio 1.26.85

Muse vẫn mở thẳng «TK1 · Muse» (trang Đăng nhập) khi viết truyện dù tài khoản khác đang hoạt động. 1.26.84 đã biết đổi tài khoản khi không thấy ô chat, nhưng vừa mở app thì chưa nhớ tài khoản nào dùng được nên vẫn lấy TK1 trước.

- **Chọn tài khoản theo bằng chứng** (`account-pick.cjs` `preferredAccounts`, `main.cjs` `preferredMuseAccounts`): thứ tự thử là (1) tài khoản vừa vào được chat trong lần chạy này, (2) danh sách đã lưu giữa các lần mở app (`settings.museGoodAccounts`, mới nhất trước), (3) lần đầu chưa lưu gì: tài khoản của các việc ĐÃ HOÀN TẤT trong hàng đợi (việc mới xong trước). Chỉ khi không có gì mới quay về TK1.
- **Tài khoản ưu tiên tự được mở** nếu cửa sổ đang đóng, không cần cửa sổ mở sẵn hay đã có file phiên (`pickAccount({ prefer })` bỏ điều kiện đó; file phiên có cả ở tài khoản chưa đăng nhập nên không chứng minh gì).
- **Lưu và quên đúng lúc**: vào được chat (viết xong một lượt) → ghi vào `settings.museGoodAccounts`; không thấy ô chat hoặc đăng xuất → xóa khỏi danh sách. Tài khoản lỗi vẫn bị bỏ qua 10 phút.
- Kiểm: `test/account-lease.test.cjs` thêm bài thứ tự ưu tiên (lịch sử hàng đợi, bỏ việc lỗi / chưa xong, danh sách lưu rỗng không quay lại lịch sử, chỉ số lạ) và bài TK1 đang mở nhưng chưa từng chạy được thì tài khoản có lịch sử được chọn trước.
- Hạn chế: Muse vẫn chưa tự dò được một cửa sổ đã đăng nhập hay chưa; chọn dựa vào việc tài khoản từng chạy được. Nếu hàng đợi chưa có việc nào hoàn tất và chưa viết truyện thành công lần nào ở bản này thì vẫn thử TK1 trước (tối đa 45 giây rồi tự chuyển, 1.26.84). Chưa thử trên app thật.
