# Muse Video Studio 1.26.83

Sửa lỗi «Dựng cảnh 3D: đối tượng 2.rim…» làm dừng cả truyện (truyện Wood Shut Down Both Engines to Rescue Six Airmen at Wewak, cảnh 1: Muse viết thiếu hoặc sai cảnh, «Viết tiếp» vẫn dính lỗi cũ).

- **Nguyên nhân**: vật loft (thân cong tròn như bình, thân máy bay, ca nô) bắt buộc mọi tiết diện `rim` LỒI, thứ tự NGƯỢC kim đồng hồ trên mặt x/z, cùng số đỉnh 3–18 và cùng đỉnh bắt đầu. AI hay viết thuận kim đồng hồ, lệch số đỉnh giữa các tiết diện hoặc có một đỉnh lõm; mỗi lần viết lại lại sai kiểu khác nên cả cảnh bị trả về.
- **Muse tự sửa** (`src/life-layout-repair.cjs`: `repairLofts`, `fixLoft`), gọi ở `life-write.cjs` ngay trước khi soát cảnh:
  - rim lồi nhưng thuận kim đồng hồ → đảo chiều, giữ nguyên đỉnh đầu (các tiết diện vẫn nối đúng đỉnh);
  - lệch số đỉnh hoặc có đỉnh lõm / cạnh cắt nhau → lấy bao lồi từng tiết diện, chọn cùng số đỉnh cách đều, bắt đầu gần đỉnh đầu AI đã ghi;
  - `wall` dày hơn lòng vật, ngoài 0,005–0,10 hoặc không đủ chỗ cho đáy → giảm cho vừa; lòng quá hẹp thì bỏ wall (vật đặc);
  - tiết diện hỏng hẳn (dưới 3 điểm khác nhau) thì để nguyên cho bộ soát báo như cũ. Tìm loft ở `nativeStage.objects` và mọi node bố cục.
- **Truyện đã lưu** có loft sai: `enrichNativeStages` (`life-native-preflight.cjs`) cũng chỉnh trước khi vẽ, khỏi viết lại cảnh.
- Không sửa `native-validate.js` / `native-layout.js` (hai bản sao phải giống hệt nhau); luật Live3D giữ nguyên.
- Kiểm: `test/life-layout-repair.test.cjs` thêm 8 bài (rim hợp lệ không đụng; thuận kim đồng hồ; lệch số đỉnh; đỉnh lõm / xáo trộn; wall dày, wall ngoài khoảng, lòng hẹp; tiết diện hỏng hẳn; stage.objects; truyện đã lưu). Mỗi bài đều kiểm bộ soát Live3D báo lỗi TRƯỚC khi sửa và dựng được SAU khi sửa. Mọi `test/life-*.test.cjs` chạy riêng đều qua.
- Hạn chế: không biết chắc lỗi của Tâm là rim nào (nhật ký cắt ở «đối tượng 2.rim»), nên sửa cả ba kiểu; chưa chạy được truyện Wewak thật trong sandbox. Hình sau khi lấy bao lồi có thể mất vài đỉnh chi tiết so với ý AI.
