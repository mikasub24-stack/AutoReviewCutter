# HANDOFF: ✨ Tự dựng trong Edit (AutoStudio 2.6.30)

Nhánh làm việc: `autostudio-v2630-tu-dung` (từ `autostudio-v2629-smartcut-light`). Không build khi đẩy.
Build bản cài Windows: đẩy cùng commit lên `autostudio-v2630-tu-dung-build` (workflow `windows-autostudio-v2630-tu-dung.yml`). Hỏi Tâm trước khi build.

## Yêu cầu (lời Tâm, 23/12)
- "làm trình edit video tự động ở đó", "đúng rồi, làm ở trình edit", video mẫu: clip quảng cáo một trình dựng tự xếp clip lên timeline, con trỏ kéo clip.
- "thêm audio tôi tts vào, rồi thêm video gốc tool sẽ tự cắt ghép edit"
- "bạn làm đi edit xịn vào"
- "bỏ phần tiếng chuyển cảnh" → KHÔNG có tiếng chuyển cảnh.
- Phần «✨ Tự dựng» một phiên Claude khác làm trước đó (trên claude.ai) chưa từng được đẩy lên repo; bản này viết lại từ 2.6.29.

## Đã làm
- `edit_autoedit.py` (không giao diện): lấy giọng + video trong Edit, ghép nhiều đoạn giọng thành 1 file, chạy SmartCut `pipeline.Session` (nhịp lời `phrase`, không cắt lặng giọng TTS), dựng: cảnh nối liền khớp giọng (`lay_clips`), lấp đầy khung, `push`/`punch`, phụ đề ngắn theo mốc từng từ (`caption_chunks`, `wrap_width` để không tràn khung dọc, Montserrat ExtraBold, `outline_1080=5`, bật nảy), nhạc nền `smartcut.bgm`.
- `edit_autoedit_ui.py`: hộp chọn (nhớ lựa chọn trong edit_prefs.json, khóa `autoedit`), chạy nền, `Director` trình diễn con trỏ kéo cảnh lên timeline (tối đa ~8 giây, gộp nhóm khi >70 cảnh, «Bỏ qua ▶▶»). Một bước Ctrl+Z về bản trước; bản cũ còn lưu ở edit_backups.
- `edit_render.py`: khóa clip `push` (phóng chậm suốt clip, âm = thu về) và `punch` (giật zoom đầu cảnh, về 100 % trong 0,32 s): `clip_motion`, `has_motion`, `motion_factor`, `motion_filter` (scale eval=frame + crop, tính cả `_t0` khi xuất song song).
- `edit_tab.py`: nút «✨ Tự dựng», `auto_build`, xem trước push/punch trong `draw`, `self._lanes` (vị trí hàng cho con trỏ), hàng đợi `call`, sửa `Image.new` nhận float (Pillow mới).
- `test_edit_autoedit.py` (9 bài) đã thêm vào workflow.

## Đã kiểm tra (Linux, xvfb, Python 3.12)
- Chạy thật trong Edit với giọng espeak tiếng Việt + 3 video Live3D, bộ nghe giả (không tải được mô hình whisper ở máy kiểm tra): 13 cảnh, 41 dòng phụ đề, nhạc nền; xuất MP4 1080x1920 qua `check_output`. Ctrl+Z về bản cũ đúng.
- test_edit_render, test_edit_xform, test_edit_parallel.Pure, test_edit_adjust, test_edit_caption_round, test_edit_integration, test_edit_lanes, test_smartcut_order: qua.

## Chưa làm / còn hở
- Chưa chạy với faster-whisper thật và chưa chạy trên Windows.
- Chưa có nhận diện khuôn mặt để canh giữa khi cắt dọc từ video ngang (đang cắt giữa).
- Kéo clip tách đôi (S) thì push/punch chạy lại từ đầu ở nửa sau.
- Bảng thuộc tính chưa có ô chỉnh push/punch (chỉ chọn mức khi dựng).
