# HANDOFF: ✨ Tự dựng trong Edit (AutoStudio 2.6.30)

Nhánh làm việc: `autostudio-v2630-tu-dung` (từ `autostudio-v2629-smartcut-light`). Không build khi đẩy.
Build bản cài Windows: đẩy cùng commit lên `autostudio-v2630-tu-dung-build` (workflow `windows-autostudio-v2630-tu-dung.yml`). Hỏi Tâm trước khi build.

## Yêu cầu (lời Tâm, 23/12)
- "làm trình edit video tự động ở đó", "đúng rồi, làm ở trình edit"; video mẫu: quảng cáo một trình dựng tự xếp clip, nhiều con trỏ chạy cùng lúc.
- "thêm audio tôi tts vào, rồi thêm video gốc tool sẽ tự cắt ghép edit"; "bạn làm đi edit xịn vào"; "bỏ phần tiếng chuyển cảnh" → KHÔNG có tiếng chuyển cảnh.
- Chọn làm cả 9 mục: (1) canh theo người khi cắt dọc, (2) chuyển cảnh bằng hình, (3) phụ đề tô sáng chữ đang đọc, (4) không lặp cảnh sát nhau, (5) nền mờ cho video ngang trong khung dọc, (6) nhạc nhỏ khi có giọng, (7) chấm cảnh đẹp bằng AI / rung lắc, (8) tự tăng giảm tốc, zoom vào chủ thể, lia ngang, giật zoom theo chữ nhấn mạnh, (9) nhiều con trỏ cùng chạy + nhật ký dựng, "rực rỡ", "dựng nhanh", "làm hợp lý chuẩn edit xịn", "không phải chỉ cắt khớp là render".
- Phần «✨ Tự dựng» một phiên Claude khác làm trên claude.ai chưa từng được đẩy lên repo; bản này viết lại từ 2.6.29.

## Cấu trúc
- `edit_autoedit.py` (không giao diện): `find_inputs`, `voice_file`, `session_for` / `analyze` (SmartCut Session, nhịp lời), `refine` (đổi cảnh lặp `repeats`, xem từng cảnh `inspect_clip`: tâm chủ thể, rung, chuyển động, độ sáng, điểm CLIP nếu có `make_judge`; đổi cảnh rung / xấu, giữ cảnh tốt hơn), `lay_clips` (nối liền, lấp đầy + `ox` theo chủ thể hoặc `bg=blur`, push/punch, pan/zb, fx, tr, speed, màu flt/br/sa/fxvig), `add_beats`, `caption_chunks` (kara), `caption_layers` (hl), `duck_bgm`, `build`.
- `edit_autoframe.py`: giải mã cảnh 8 khung/giây rộng 480 một lần; `subject_x` (khuôn mặt SmartCut > HOG người > bản đồ chuyển động + chi tiết), `shake` (phaseCorrelate), `faces_x`.
- `edit_autoedit_ui.py`: hộp chọn (nhớ trong edit_prefs.json khóa `autoedit`), chạy nền, `Director` + `Worker`: 7 con trỏ timeline + con trỏ «Màu» + «Nhật ký dựng» trên khung xem; hàng Video điền sẵn khoảng trống (gap) rồi hai con trỏ Cảnh lấp từ hai đầu.
- `edit_render.py`: `clip_motion`, `clip_beats`, `clip_focus`, `has_motion`, `motion_factor`, `motion_filter` (scale eval=frame + crop theo fx/pan), `trans_of`/`trans_filter`/`trans_alpha` (fade color=white/black), `blur_bg` (split + boxblur + overlay), `kara_times`/`kara_ass` (\k, \1c tô sáng, \2c chữ thường)/`kara_spoken`.
- `edit_tab.py`: nút, `auto_build`, xem trước push/punch/pan/beats/chớp/nền mờ/tô sáng chữ trong `draw`, `self._lanes`, hàng đợi `call`, `Image.new` nhận float (Pillow mới).

## Sửa sau khi Tâm báo «đang dùng tự dựng thì app đóng hẳn» (23/12, bản cài 2.6.30 đầu tiên)
- Chưa biết bước nào làm sập (chưa có log). Nghi nhiều nhất: thư viện tầng dưới (faster-whisper / ctranslate2 khi thiếu cuDNN, onnxruntime GPU của CLIP, OpenCV) làm chết cả tiến trình.
- Phần tính nặng giờ chạy trong tiến trình riêng: `edit_autoedit_job.py`, gọi bằng `appinfo.self_cmd(["--tu-dung-task", vào.json, ra.json])` (app.py chuyển thẳng tới job trước khi mở giao diện). Tiến độ qua tệp `ra.json.prog`.
- Tiến trình chết (không có ra.json) → ghi `tu_dung_log.txt`, tự chạy lại một lần ở chế độ an toàn: `CUDA_VISIBLE_DEVICES=-1` (nghe giọng + hình ảnh bằng CPU), tắt CLIP, 1 luồng. Vẫn chết → báo bước cuối + đường dẫn log; AutoStudio vẫn mở.
- `~/AutoStudioData/tu_dung_log.txt`: từng bước + faulthandler (cả tiến trình chính và tiến trình tính).
- Kiểm thử: `AUTOSTUDIO_TUDUNG_TEST_CRASH=1` làm tiến trình tính os.abort() sau bước nghe; `AUTOSTUDIO_TUDUNG_FAKE_ASR=thư_mục:module:hàm` thay bộ nghe giọng.

## Đã kiểm tra (Linux, xvfb, Python 3.12)
- Chạy thật trong Edit với giọng espeak tiếng Việt + 3 video Live3D, bộ nghe giả (không tải được mô hình whisper ở máy kiểm tra); dựng 13 cảnh, 41 dòng phụ đề; xuất MP4 1080x1920 (lấp đầy và nền mờ) qua `check_output`. Ctrl+Z về bản cũ đúng.
- test_edit_autoedit (14 bài) + test_edit_render, xform, parallel.Pure, adjust, caption_round, integration, lanes, smartcut_order, live_text, fonts; edit_smoke.

## Chưa làm / còn hở
- Chưa chạy với faster-whisper thật, CLIP thật và trên Windows.
- Bản OpenCV ở máy thử không có HOG: tìm người dùng khuôn mặt SmartCut hoặc vùng chuyển động.
- Tách clip (S) thì push/punch/beats chạy lại từ đầu ở nửa sau; bảng thuộc tính chưa có ô chỉnh push/punch/pan/tr.
- Tốc độ là hằng số cho cả cảnh (chưa có tăng giảm dần trong một cảnh).

## 2.6.31
- Chỉ đổi số bản (2.6.30 → 2.6.31) để bản cài đè lên 2.6.30 đã cài; nội dung là bản sửa chống sập ở trên. Workflow vẫn là windows-autostudio-v2630-tu-dung.yml, nhánh build autostudio-v2630-tu-dung-build.

## Sửa zoom lệch góc trên trái (Dec 23)
- Lỗi: motion_filter dùng `scale eval=frame` rồi `crop`; crop giữ kích thước đầu vào lúc khởi tạo nên x/y bị kẹp về 0, bản xuất luôn phóng về góc trên trái (khung xem đúng vì tính bằng Python).
- Sửa: split + scale eval=frame + overlay eval=frame (x='-(w-W)*px', y='-(h-H)*fy') lên chính khung w x h. Nhãn riêng theo clip (mza/mzb/mzz + i).
- Kiểm thử: Motion.test_zoom_aims_at_subject (nguồn nửa đen nửa trắng; code cũ trượt bài này). Chưa build.

## Nút dừng (2.6.32)
- Nút dừng cũ (page.stop_btn, pack side=right ở hàng nút trên cùng) bị đẩy khuất khi hàng nút đầy. Thêm stop_controls(): auto_button thành «■ Dừng tự dựng» kind danger + nút «■ Dừng» trên page.bar. request_stop() đặt token; run_child dùng kill_tree (taskkill /T /F trên Windows, killpg trên posix).
- Dừng lúc Director đang chạy: Director.abort_apply() do_undo về bản trước, bỏ bản dở khỏi redo.
- Kiểm thử: Child.test_stop_kills_whole_tree; thử UI bằng xvfb ở cả hai lúc (phân tích / con trỏ): dừng trong 0,3 s, không còn tiến trình, bản dựng y như trước.

## Zoom tùy chọn (2.6.33, chưa build)
- Tâm (Dec 23): «chả cần zoom», «đâu phải video nào cũng cần zoom», «không cần cắt dọc». MOTIONS mới: off (mặc định) / accent / mid / strong. accent: motion_for trả 0,0; không lia; add_beats(gentle=True) ACCENT_KICK .07, ACCENT_GAP 6 s, ≤1 lần mỗi cảnh.
- FRAMES: Ngang 16:9 đứng đầu. Prefs dùng khóa mới «khung» / «zoom» để mặc định mới có hiệu lực (khóa cũ frame / motion bỏ qua).
- Không làm bám mặt khi cắt dọc (Tâm không cần).

## Nhanh + không trống + large-v3 (2.6.33, chưa build)
- Tâm: «không đụng smartcut». Không sửa gì trong smartcut/; chỉ đổi cấu hình phiên của Tự dựng (session_for: use_src=False).
- Chậm cả giờ là do bước «tiếng gốc» (whisper nghe lại toàn bộ tiếng video gốc trên CPU). Tắt cho Tự dựng. 1 giờ 1080p (máy thử 4 nhân): 1:36.
- stage_inputs(): đặt giọng / video chọn trong hộp lên Edit trước khi phân tích (một checkpoint).
- pick_voice_model() chạy trong tiến trình tính: large-v3 nếu GPU hoặc đã tải; CPU chưa tải -> medium; an toàn -> medium.
- speed_for: 0,8 / 1,25.
- tudung_asr_check.py + workflow windows-autostudio-tu-dung-asr-check.yml: thử whisper thật trên Windows (edge-tts giọng thật).

## Sửa lại (Tâm: «không nghe tiếng gốc sao biết chỗ nào», «máy tao có card mà»)
- use_src=True trở lại. Nguyên nhân chậm khả năng cao: card NVIDIA nhưng chưa có thư viện CUDA (asr.gpu_info = need_cuda) -> SmartCut tab hỏi tải, Tự dựng thì không -> chạy CPU. Nay ensure_cuda() trong luồng nền của Tự dựng tự tải packs.Cuda.
- Tiến trình tính: set_device() gắn [GPU]/[CPU: lý do] trước mỗi dòng tiến độ; trace tên card (nvidia-smi). pick_voice_model: GPU -> large-v3; CPU -> medium + lý do.
- Bọc transcribe (_first_result): lần gọi đầu (giọng TTS) ghi <ra>.part phụ đề -> show_part() đặt sớm lên hàng Chữ (_early); các lần sau (tiếng gốc) large-v3 -> medium nếu đã tải; ghi thời gian nghe từng tệp.

## Nghe nhanh (Tâm cho phép sửa phần nghe của SmartCut, chỉ phần nghe)
- Ảnh SmartCut của Tâm: GPU có dùng; nghe tiếng gốc large-v3 34 phút mới 73%.
- asr._decode(): words=False trên cuda -> BatchedInferencePipeline batch 16 (OOM -> giảm; lỗi khác -> STATE no_batch, tuần tự). Lời review (words=True) giữ tuần tự.
- pipeline.pick_fast_model: GPU + large-v3 + đã có medium -> medium cho tiếng gốc / bản dịch. selftest cập nhật.
- Không đổi OpenCV / độ nét / hình ảnh / cách cắt.

## 2.6.34
- Cửa sổ đen: edit_autoframe.decode/_height và look_frame gọi ffmpeg không có CREATE_NO_WINDOW; tiến trình tính không có console nên mỗi lệnh bật một console. Đã thêm NOWIN.
- Chạy tiếp: _cached_model() trong bọc transcribe dùng lại kết quả nghe đầy đủ đã lưu (bất kỳ mô hình). Chạy lại sau khi sập: LAST pct >= 76 -> safe='light' (giữ GPU, bỏ AI chấm cảnh, 1 luồng); < 76 -> CPU như cũ. Phân tích video (độ nét, người, mặt, hình ảnh) SmartCut vốn đã lưu theo tệp.
- Bài thử Windows tudung_asr_check: chạy giống app (CREATE_NO_WINDOW), đếm cửa sổ console / Tk, dừng ở Video 2/ rồi chạy lại, kiểm tra nghe lại video 1 < 1 giây.
