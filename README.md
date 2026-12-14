# Live3D — bộ dựng 3D thời gian thực thay Blender cho Muse

- `live3d/`: engine three.js (cảnh chiến tranh có lính có xương, xe tăng, máy bay, tàu, pháo, nổ; bộ đọc lời kể `orders.js` điều khiển trận đánh theo lời kể có mốc giờ).
- `live3d-app/`: vỏ Electron (`main.cjs`) — Live3D.exe đóng vai `blender.exe` theo giao thức của Muse (`-- spec.json outDir`).
- Thử nhanh một cảnh: `cd live3d && python3 -m http.server 8766` rồi `node shot2.cjs <cảnh> <giây> <timeline.json> <ảnh.png>`.
- Có kèm toàn bộ mô hình/HDRI/texture trong `live3d/assets` và `glb_data.js` để chạy được ngay.

## Dựng Live3D.exe
- `cd live3d-app && npm install && npm run build` — `sync-web.cjs` tự chép engine từ `../live3d` vào `web/` rồi electron-builder đóng gói (Windows).
- Hoặc để GitHub dựng: tab Actions → `live3d-exe` → Run workflow → tải artifact `Live3D-exe`.
