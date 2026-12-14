# Live3D — bộ dựng 3D thời gian thực thay Blender cho Muse

- `live3d/`: engine three.js (cảnh chiến tranh có lính có xương, xe tăng, máy bay, tàu, pháo, nổ; bộ đọc lời kể `orders.js` điều khiển trận đánh theo lời kể có mốc giờ).
- `live3d-app/`: vỏ Electron (`main.cjs`) — Live3D.exe đóng vai `blender.exe` theo giao thức của Muse (`-- spec.json outDir`).
- Không đẩy file mô hình/HDRI (`assets/*.glb`, `glb_data.js`) vì repo công khai; tạo lại bằng các script `live3d/bake_*.py`, `export_glb.py`.
- Thử nhanh một cảnh: `cd live3d && python3 -m http.server 8766` rồi `node shot2.cjs <cảnh> <giây> <timeline.json> <ảnh.png>`.
