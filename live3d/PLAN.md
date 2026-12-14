# Muse Live 3D (app vẽ 3D thời gian thực riêng của người dùng)

Mục tiêu: thay Blender Cycles (0,11 khung/giây trên RTX 3060) bằng bộ vẽ WebGL thời gian thực, giữ nhân vật MakeHuman + mocap.

## Đã có (kiểm tra bằng ảnh/video)
- h01.glb: người MakeHuman + 22 động tác mocap (bake_glb: bake.py), mũ (Hy Lạp/hiệp sĩ/M1), tóc tự ẩn khi đội mũ.
- main.js: dựng cảnh, 7 người, giáo/khiên/súng/ba lô/thắt lưng/áo choàng, áo-quần hai màu.
- env.js: bầu trời + giờ (morning/day/evening/night), địa hình, sông, cây, đá, cỏ gió, mưa.
- render.cjs: bước từng khung, chụp canvas, đẩy vào ffmpeg -> mp4 (đã thử 90 khung, ~0,86 s/khung trên CPU phần mềm).
- Trang xem thử: artifact 5bcab671-0071-44ac-90bf-7aa986aa80f8 (gõ ?tod=night&weather=rain&terrain=mountain&river=1&place=field).

## Còn thiếu (theo thứ tự làm)
1. Đọc timeline của Muse (life-plan.js compile) -> dựng cảnh theo place/tod/weather, diễn viên (role, side, skin, keys: at/pose/face/look), shotPlan, caption.
2. Ánh xạ pose -> mocap + IK tay (hu_spec trong life-human.py), vị trí 'at' (locate() trong life-blender.py).
3. Nhiều thân người (h01..h10), nữ/trẻ em (chưa có thân nữ), da có lỗ chân lông, mặt/biểu cảm (face), nhảy (chưa có clip).
4. Địa điểm: SETS/WAR_SETS (battlefield, trench, ruins, fortress, warcamp, jungle, warroom, ...), đồ đạc, nhà cửa.
5. Hiệu ứng: lửa, khói, tuyết, đám đông (life-battle.py), súng/pháo bắn.
6. Xuất: ghép giọng đọc + nhạc + phụ đề (dùng lại pipeline Muse), vẽ tiếp theo cảnh (life-resume), đóng gói app (Electron).
