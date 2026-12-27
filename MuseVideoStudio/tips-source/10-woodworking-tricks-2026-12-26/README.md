# Nguồn video «10 Woodworking Tricks» (26/12)

Mã dựng video mẹo mộc dài 15 phút làm ngày 26/12 (Python + bộ vẽ renderer.cpp), đúng như lúc dựng, chưa chỉnh để chạy trong app.
Bản đã đóng gói vào app (tab «Video mẹo», PR #7) nằm ở `MuseVideoStudio/tips/woodworking-1/` trên nhánh `muse-ve-paint`.

- `src/`: kịch bản (script.py), cảnh từng mẹo (scene.py, props.py), bàn tay (hand.py, posefit*.py), tiếng (audio.py, tts.py), ghép (assemble.py, farm.py), Shorts.
- `hand-assets/`, `hand-scan/`: mẫu bàn tay. Không có video, giọng đọc đã thu hay ảnh bìa (quá nặng).
- Chữ đăng YouTube: `long-upload-text.txt`, `shorts-upload-text.txt`.

Ghi công mẫu bàn tay (bắt buộc khi đăng video): 3D hand model "Male Hand" by Lassi Kaukonen (https://sketchfab.com/thesidekick), licensed CC BY 4.0. Changes: rigged, re-posed and colour graded. Chi tiết trong `hand-assets/LICENSE.md` và `hand-scan/CREDITS.txt`.
