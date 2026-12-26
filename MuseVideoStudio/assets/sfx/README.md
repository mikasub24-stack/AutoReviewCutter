# Tiếng động thu thật cho truyện chiến tranh / phim (Live3D, Blender)

Mọi file ở đây được cắt từ bản thu âm thật, giấy phép **CC0 1.0 (public domain)**: dùng thương mại, phân phối lại, không cần ghi nguồn.
Muse không tự tổng hợp tiếng súng, nổ, xe, bước chân hay nền nữa; loại nào chưa có bản thu thì để im.

Nguồn:
- **The Free Firearm Sound Library** (bộ "Prepared"), ghi âm bởi Ben Jaszczak, Brian Nelson, Kevin Heras, Matthew Nanney. CC0. https://opengameart.org/content/the-free-firearm-sound-library
- **BigSoundBank** (Joseph Sardin), mỗi tiếng ghi "License CC0 (public domain): Free and royalty-free". https://bigsoundbank.com
- **Battle at sea** và **Explosion somewhere far** trên OpenGameArt, CC0.
- **War on Water: SNDFX** trên OpenGameArt (làm từ bản thu Freesound), CC0: thêm 4 tiếng máy bay cánh quạt bay ngang.

Danh sách từng file, nguồn và trang gốc: `NGUON-VA-GIAY-PHEP.json`.

Thư mục = loại tiếng (Live3D gửi sự kiện cùng tên): `rifle`, `rifle-su`, `rifle-jp`, `semi`, `carbine`, `smg`, `smg-su`, `lmg`, `ak`, `m16`, `pistol`, `mg`
(đuôi `-far` = nghe từ xa), `cannon`, `boom`, `boom-far`, `hit`, `splash`, `steps`, `steps-mud`, `engine`, `truck`, `plane`, `boat`, `oars`,
`thunder`, `warbed` (gió), `warbed-rain`, `warbed-forest`, `warbed-night`, `warbed-water`, `fire`, `reload`, `shell-case`.
Thêm bản thu: bỏ file WAV vào thư mục tương ứng, Muse tự chọn ngẫu nhiên.

Đã có bản thu thật CC0 từ Freesound (ghi nguồn trong `NGUON-VA-GIAY-PHEP.json`): `bomb` (còi bom rơi, cắt từ phim thời Thế chiến 2, dứt đúng lúc chạm đất),
`dive` (máy bay tiêm kích bổ nhào rít), `rocket` (rốc-két rít), `tracks` (xích xe tăng: T-26 thật ở bảo tàng Parola; phát liền mạch), `radio` (mã Morse, nhiễu bộ đàm).

Trận thời cổ: Live3D gửi thêm `arrow` (tên bay), `javelin` (lao), `hoof` (vó ngựa phi theo đội kỵ binh); đã có bản thu thật (xem dòng cuối).
Bước hành quân (`steps`) và đá lăn nảy xuống sườn (`boom`) dùng bản thu có sẵn. Muốn có tiếng kiếm khiên, tên, vó ngựa: thả WAV CC0 vào thư mục tên trùng (`arrow`, `javelin`, `hoof`) và ghi nguồn vào `NGUON-VA-GIAY-PHEP.json`.
Giáp lá cà thời cổ: Live3D gửi `swish` (kiếm vút gió), `clash` (kim loại va nhau), `spearhit` (mũi giáo đâm khiên gỗ/mây, dùng chung thư mục `arrowhit`), `arrowhit` (tên cắm xuống, cứ ba mũi một tiếng).
Các bản thu này lấy từ gói Kenney Impact Sounds và RPG Audio (CC0 1.0), ghi nguồn trong `NGUON-VA-GIAY-PHEP.json`. Tên và lao bay dùng lại tiếng vút gió thật của dao (`swish`, nhỏ tiếng) vì chưa có bản thu CC0 riêng. Chưa có bản thu CC0 cho tiếng dây cung, vó ngựa (`hoof`) và tiếng hô nên các loại đó vẫn im; thả WAV vào thư mục tên trùng là tự phát.
Hải chiến: tàu gửi `oars` (mái chèo khua nước, mỗi 2–3 giây khi chiến thuyền chèo đang chạy) và `boat` (máy tàu) cùng `cannon`/`boom`/`rifle` khi bắn; dùng lại các thư mục `oars`, `boat`, `cannon`, `boom` có sẵn, không thêm bản thu mới.

Bổ sung: `arrow` (tiếng bật dây cung, MedicineStorm), `hoof` (vó ngựa, EZduzziteh; loại phát liền mạch), `shout` (hò xông trận) và `grunt` (rên khi ngã) (HaelDB). Nguồn: mục OpenGameArt tương ứng (CC0), lấy từ bản sao CC0 của zuujis-cc0 trên GitHub; ghi trong `NGUON-VA-GIAY-PHEP.json`, có test `life-sfx-provenance` kiểm mỗi file đều có nguồn và CC0.

Tab «Mẹo vặt»: thư mục `wood/` (ting, búa, gõ gỗ, cưa, khoan, bút chì, chà) cắt từ bản thu CC0 trên OpenGameArt bằng `tools/tips/make_sfx.py`. Chưa có bản thu chà nhám CC0: `sand.wav` là tiếng tẩy chì chà trên giấy, hạ giọng.
