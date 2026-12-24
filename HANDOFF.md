# HANDOFF — Muse + Live3D (cập nhật mỗi lần đẩy)

Ghi chú để người/trợ lý khác (Codex…) làm tiếp từ repo. Cập nhật: 2026-12-23.

## Thử nghiệm: kiểu «Hoạt hình 2D giải thích» (2026-12-24, nhánh `muse-ve-paint`, chưa gắn giao diện, chưa build)
- Tâm gửi video mẫu (Drive, «videoplayback.mp4», 47:51, Chiến tranh Sáu ngày của kênh Mr Sticky): thật ra là tranh hoạt hình 2D phẳng gọn đẹp
  (viền đen, màu phẳng bóng nhẹ, trời chuyển màu, người đầu to, dấu ngày đậm ở góc, cảnh gần đứng yên + khói / lính đi + máy lia, zoom chậm), không phải Paint thô.
- `src/flat-draw.js`: canvas 2D 1920x1080: trời 5 kiểu, mây, núi hai mặt sáng tối + tuyết, đất, người hoạt hình (Macedonia / Ba Tư / người dẫn đường,
  giáo, khiên, giơ khiên, đuốc, đi bộ), tường đá, khói, bản đồ giấy có đường hành quân, dấu chữ Anton; máy quay zoom / lia theo cảnh, tối nhẹ chỗ nối.
- Mẫu: `examples/flat-persian-gate.json` (5 cảnh mẫu trong SCENES, 27,5 giây). Chưa có: Muse tự viết cảnh kiểu này từ kịch bản, đọc lời, ghép tiếng, giao diện.

## Thử nghiệm: kiểu «Vẽ Paint giải thích» (2026-12-24, nhánh `muse-ve-paint`, chưa gắn vào giao diện, chưa build)
- Tâm muốn làm video kiểu kênh Mr Sticky (@TeloPintoFacil: hình vẽ tay thô trong Paint, người que, hài nhẹ) ở Muse. Thêm kiểu mới, không thay kiểu cũ;
  nhân vật và hình vẽ của riêng Muse («Bé Mũ Sắt»: người que mũ sắt xanh, kính tròn), không lấy hình của kênh đó.
- `src/paint-draw.js`: hàm vẽ canvas 2D thuần (khung 640x360, phóng nearest lên 1080p): nét run tay hiện dần + con trỏ bút chì, đổ màu phẳng,
  làm tròn về bảng 16 màu (nét răng cưa kiểu Paint), chữ viết tay Patrick Hand (OFL, `assets/fonts/patrickhand.ttf`). Hình: người que (mũ, khiên, giáo,
  vẫy tay, đi bộ, mặt cười / lo / hốt, mồ hôi), núi tuyết, tường gạch, mũi tên, thành, đường chấm, khoanh đỏ, mưa tên, đá rơi.
- Mẫu: `examples/paint-persian-gate.json` (5 cảnh, 27,5 giây, chỉ ghi điều có trong kịch bản Ario thật). Chưa có: Muse viết kịch bản kiểu này, đọc lời, ghép tiếng.
## Muse 1.26.95 — sửa hàng đợi Kể chuyện
- Nền 1.26.94 tại 0619c1b (muse-tu-dung / muse-unreal-thu), giữ Tự dựng, phụ đề, Live3D và thao tác tải của bản 94.
- Nhận phản hồi không hỗ trợ video hai lần, tạm bỏ TK đó cho clip trong lượt chạy. Khi thêm clip tay, chỉ nhả tạm dừng do lỗi cảnh đã được thay, giữ lệnh dừng của người dùng.
- Nếu menu tải không thành công, chỉ đọc clip gắn với đúng prompt, không dùng ảnh bìa. Khi đã có clip mà chưa lưu được, dùng Tìm / tải video đã tạo.
- Nhánh muse-v12695-queue tạo artifact Windows riêng, giữ nguyên bản phát hành cũ.

## Muse 1.26.94 (2026-12-23) — ✨ Tự dựng theo nhịp lời khi render phim chiến tranh (nhánh `muse-tu-dung`)
- Tâm chọn «Đưa vào Muse» (23/12) sau khi thấy nút «✨ Tự dựng» của AutoStudio 2.6.30 dựng clip Live3D đẹp
  (nhánh `autostudio-v2630-tu-dung`, `AutoStudioMac/HANDOFF_TU_DUNG.md`). Nhánh này tách từ `muse-unreal-thu` 1.26.93; đẩy lên đây không build.
  Muốn build: gộp vào `muse-unreal-thu` + tăng version (hỏi Tâm trước, build tốn tín dụng).
- `src/life-autoedit.cjs` (mới, không giao diện): `inspect` xem từng đoạn cảnh đã vẽ (3 khung/giây, 64x36 xám: độ sáng, chuyển động, tâm chủ thể),
  `plan`: chia mỗi cảnh thành cú máy ~2,9 giây theo nhịp lời (`cutsOf`: cắt ở đầu từng câu phụ đề, câu dài / đoạn tiếng trận chia đều),
  cú máy kề nhau đổi khung rộng (phóng vào .07) / khung chặt (zb .12 về chủ thể, thu ra .05, giật .08) — «cú cắt» trên cùng hình Live3D;
  (công thức AutoStudio `motion_for`/`add_beats`/`lay_clips`) giật zoom .11 đầu cảnh lẻ hoặc đổi nơi, .14 khi câu có số / «!» mở cú máy,
  giật .1 lúc đọc câu có số hoặc «!», phóng về chủ thể (giới hạn .3–.7), lia ±.7 trên khung phóng 12 % khi máy Live3D gần đứng yên,
  chớp trắng khi đổi nơi / chớp đen khi đổi giờ cách nhau ≥3 cảnh, cân sáng theo giờ trong ngày ±.07 — đêm vẫn tối),
  `videoFilter` = scale eval=frame + crop (thay bước phóng 720p→1080p) → framerate → WAR_LOOK → eq (cân sáng + chớp) → ass.
- Theo giọng thật (scene.env): `onsetNear` dời chỗ cắt về lúc người kể cất tiếng (±0,5 giây); phụ đề `karaTimes` chia chữ trên thời gian CÓ TIẾNG,
  cụm chữ theo dấu câu khớp từng đoạn nói khi số cụm = số đoạn.
- Zoom đúng phe: `live3d-overlay/web/aim-sample.js` (gọi trong `storymain.js` sau mỗi khung) ghi sự kiện `aim` mỗi 0,5 giây: chỗ từng phe trên khung
  (x, y 0..1, số người thấy). `plan(…, { aims })`: cú chặt có câu nhắc phe (`sideTerms`: tên phe, mã phe, chữ trong mã đơn vị; bỏ tên địa danh
  kiểu «Persian Gate») thì phóng 20 % và kéo phe đó về giữa hết mức crop cho phép. Phe ở sát mép khung thì chỉ dịch được một phần.
- `life-subtitle.js`: `sub.edit` (mặc định bật) → phụ đề `\k` tô vàng chữ đang đọc (mốc chữ chia theo độ dài trong khoảng đọc của dòng).
- `life-service.cjs`: xem cảnh + lập kế hoạch trước khi xuất, ghi `tu-dung.json` cạnh video; bộ lọc dài ≥7000 ký tự ghi ra tệp
  (`-/vf` ffmpeg 7.1+, không thì `-filter_script:v`); bộ lọc Tự dựng lỗi thì xuất lại như cũ. Khung Live3D đã vẽ dùng lại (không đổi resumeKey).
- Không có bước / ô «Tự dựng» riêng (Tâm 23/12: "xong render chứ tự dựng gì nữa"): phim chiến tranh luôn dựng theo nhịp ngay trong lần render;
  `subtitle.edit === false` chỉ để kiểm thử / tắt từ mã.
- Không mang sang: đổi tốc độ cảnh 0,7×/1,35× (lệch tiếng súng Live3D và lời kể), đổi cảnh lặp/rung (cảnh Live3D không lặp), khung dọc / nền mờ
  (Muse xuất 16:9). Nhạc nhỏ khi có giọng và màu đồng bộ Muse đã có sẵn. Chuyện có thật: chỉ chuyển động khung và ánh sáng, không thêm chữ/hình.
- Lỗi đã sửa trước khi phát hành: crop sau scale eval=frame không được dùng iw/ih (crop chỉ đọc kích thước lúc khởi tạo → luôn cắt góc trên trái);
  dùng lại công thức kích thước của scale. Bộ lọc `motion_filter` của AutoStudio 2.6.30 (`crop=…:'(iw-w)*px'`) có thể dính đúng lỗi này.
- Đo: phim 13,5 phút → 273 cú máy, bộ lọc ~30k ký tự (đi qua tệp). Zoom theo khung làm lượt xuất chậm thêm ~5–11 % (chuỗi thật 720p15 → 1080p30 + WAR_LOOK). Test: `test/life-autoedit.test.cjs` (chạy ffmpeg thật).

## Muse 1.26.93 (2026-12-22) — video chỉ hiện ảnh bìa nên không tải
- Nguyên nhân thật của «không tự tải» (file chẩn đoán TK5): Muse không gắn `<video>` vào tin nhắn đã xong, chỉ có ảnh bìa trong
  `[data-hatch-video-wrapper]`. `muse-tracker.cjs` coi khung đó là clip (`wrapSource` lấy địa chỉ poster/src/img); loại video avatar.
- DOM Muse không có `data-role`; bong bóng class `hatch-chat-groupable-bubble`. Giá trị các thuộc tính `data-hatch-video-*` chưa biết
  (chẩn đoán bản mới sẽ ghi). Test: scene 17 trong `test/download-menu-smoke.cjs`.

## Muse 1.26.92 (2026-12-22) — tải video khi Muse đổi menu
- Menu «…» của Muse nay ghi «Lưu»; menu chuột phải vẫn «Tải xuống» (người dùng gửi ảnh chụp).
- `download-trigger.cjs`: chuột phải (giả, rồi thật) đi trước, «…» dự phòng. `muse-tracker.cjs`: `exactSave` chỉ tính khi menu có «Trả lời»;
  phase `press` bấm lại bằng script khi chuột thật không ăn (menu còn mở + `started()` false).
- Chưa thử trên Muse thật (không có DOM thật). Nếu vẫn không tải: xin ảnh dòng trạng thái của cảnh ở tab Câu chuyện.

## 1.26.91 — sửa đoạn cuối trận một màu; chụp khung Live3D thật trong sandbox
- Cách chụp: lấy live3d/ từ nhánh live3d-engine, chép đè live3d-overlay/web, mở story.html bằng Chrome (swiftshader) với window.live3d={spec,frame}, gọi __startScene(0), story.step rồi __frame(0) + __cap().
- Xem MuseVideoStudio/docs/muse-1.26.91-notes.md.

## 1.26.90 — phim chiến tranh: mũi tên + tên phe, máy quay nhanh hơn, lính đổi tư thế, kịch bản cấm chung chung
- Xem MuseVideoStudio/docs/muse-1.26.90-notes.md. Chưa xem thử trong Live3D thật; chờ người dùng thử.

## 1.26.89 — chọn tài khoản viết kịch bản
Xem MuseVideoStudio/docs/muse-1.26.89-notes.md.

## 1.26.88 — phim chiến tranh (máy quay, xuồng, trượt/đè/bắn loạn)
Xem MuseVideoStudio/docs/muse-1.26.88-notes.md. Chưa kiểm bằng mắt trong Live3D; chờ người dùng dựng lại cảnh Wewak.

## Cập nhật 22/12: bản 1.26.87 (Zoom khoa học tự chọn ngôn ngữ chữ)
- `#zoomLang` mặc định `auto` → `zoom-ui.js` quy đổi theo `document.documentElement.lang` (do `ui-i18n.js` ghi); `MutationObserver` dựng lại ô chú thích khi đổi ngôn ngữ app. Cấu hình lưu giá trị gốc (`auto`/`vi`/`en`), lệnh `zoomMake` luôn nhận `vi`/`en`. Test: `zoom-tab-smoke.cjs` bước 7.

## Cập nhật 22/12: bản 1.26.86 (tab mới «Zoom khoa học»)
- Video phóng to liên tục rừng → lá → tế bào → lục lạp → phân tử cho Shorts / Reels, **vẽ bằng shader WebGL trong cửa sổ ẩn** (không AI, không ảnh / video có sẵn, không âm thanh tổng hợp). Mã: `zoom-plan.js` (kế hoạch + thước tỉ lệ, dùng cả ở trang vẽ lẫn tiến trình chính), `zoom-shader.js` (8 tầng GLSL), `zoom-render.html/.js` (+ `zoom-render-preload.cjs`, kênh `zoom:frame`, API `ZoomRender`), `zoom-service.cjs` (ffmpeg, nhạc nền tùy chọn), `zoom-ui.js` (+ nút `navZoom`, panel `zoomPanel`, chế độ `zoom` trong `renderer.js`, lệnh `zoomMake/zoomCancel/zoomReveal`, `snapshot().zoom`).
- Dùng lại `createWindowFrames` của `maphist-frames.cjs` và `run/videoArgs/writeChunk` của `maphist-service.cjs`. `main.cjs` thêm `enable-unsafe-swiftshader` (WebGL phần mềm cho máy không card).
- Test: `zoom.test.cjs` (16) trong `run.cjs`, `zoom-tab-smoke.cjs` (chạy tay với `CHROMIUM_PATH`). Chưa chạy trong Electron thật; chỉ có một chủ đề (quang hợp), thêm chủ đề = thêm mục vào `TOPICS` trong `zoom-plan.js` + hàm tầng trong `zoom-shader.js` (test «shader khớp kế hoạch» đếm số hàm).

## Cập nhật 21/12: bản 1.26.85 (vẫn mở TK1 chưa đăng nhập khi vừa mở app)
- `account-pick.cjs`: `preferredAccounts({good,saved,jobs})` (vừa dùng được → `settings.museGoodAccounts` → lịch sử việc hoàn tất của hàng đợi), `pickAccount({prefer})` không còn đòi cửa sổ mở / file phiên. `main.cjs`: `preferredMuseAccounts`, `rememberMuseAccount` (lưu khi `lease.good()`, xóa khi `fail()` / đăng xuất).
- Muse chưa dò được «cửa sổ đã đăng nhập chưa» (đã cân nhắc cửa sổ ẩn dò ô chat, bỏ vì không thử được ở sandbox và có thể làm mọi tài khoản trông như chưa đăng nhập). Test: `account-lease.test.cjs` (+2).

## Cập nhật 21/12: bản 1.26.84 (viết truyện nhảy sang tài khoản Muse chưa đăng nhập)
- Lỗi: «Viết tiếp» từ bản nháp treo ở cửa sổ TK1 chưa đăng nhập (chỉ bước dàn ý mới đổi tài khoản). `life-write.cjs`: `onAccount` / `swapAccount` bọc dàn ý, từng lượt viết cảnh, `drawGaps`, tiêu đề; `askOnce` không thử lại tại chỗ khi `noComposer`. `main.cjs`: `goodMuseAccounts` + `lease.good()`; `account-pick.cjs`: `pickAccount({ prefer })`; bỏ qua tài khoản lỗi 10 phút.
- Test: `life.test.cjs` (+1, sửa 1), `account-lease.test.cjs` (+1). Chưa thử trên app thật (sandbox không có cửa sổ Muse). Muse chưa dò được «đã đăng nhập chưa» của cửa sổ; chỉ nhớ tài khoản từng vào được chat.

## Cập nhật 21/12: bản 1.26.83 (tự sửa vật loft: «đối tượng 2.rim»)
- Lỗi Wewak cảnh 1: loft có rim thuận kim đồng hồ / lệch số đỉnh / đỉnh lõm → cả cảnh bị trả lại lặp lại. `life-layout-repair.cjs` thêm `repairLofts` / `fixLoft` (đảo chiều, bao lồi cùng số đỉnh, chỉnh wall), gọi ở `life-write.cjs` (`explainNativeStage`) và `life-native-preflight.cjs` (`enrichNativeStages`, truyện đã lưu).
- KHÔNG sửa `native-validate.js` / `native-layout.js` (hai bản sao). Test: `test/life-layout-repair.test.cjs` (+8). Chưa thử trên truyện Wewak thật; nhật ký người dùng chỉ có «đối tượng 2.rim» (bị cắt), nên không biết chắc kiểu sai nào.

## Cập nhật 21/12: bản 1.26.82 (ảnh bìa truyện chiến tranh: nhân vật 3D của Muse tách nền + dải chữ đỏ)
- Thay nhân vật 2D của 1.26.81 bằng nhân vật 3D lấy từ Live3D: `src/life-cutout.cjs` (mới: `pickCast`, `cutoutTimeline` dựng cảnh A/B cùng góc máy, nhân vật có / không có), IPC `lifeThumbCut` ở `life-main.cjs` (hai lần `renderStill` mỗi vai, lưu `anh-bia/cat-<vai>-a|b.jpg`), `life-thumb-text.js` (`diffMatte`, `makeCutout`, `drawBanner`, `composeCut`, `CUT_LAYOUTS`), `life-ui.js` (`loadCuts`, `drawAiThumb`). Muse chỉ còn vẽ nền (`lifeThumbArt` bỏ nhân vật 2D, `castPrompt` đã xóa). `preload.cjs` thêm `lifeThumbCut`. Bài kiểm: `test/life-cutout.test.cjs` (10), `life-ai-thumb.test.cjs` cập nhật (7). Chi tiết ở `docs/muse-1.26.82-notes.md`.
- CHƯA xem được nhân vật 3D thật (sandbox không chạy Live3D): nếu ảnh thật hỏng thì xem `anh-bia/cat-*-a|b.jpg` trước (hai ảnh phải cùng góc máy, B không có nhân vật), rồi `diffMatte`.

## Cập nhật 21/12: bản 1.26.81 (ảnh bìa truyện chiến tranh: phối ảnh, nhân vật 2D tách nền, chữ ít)
- Thay cách làm của 1.26.80 (ảnh AI nguyên khối có khung 3D tham chiếu). `life-war-thumb.cjs` (`castPrompt` nhân vật 2D nền đen, `backdropPrompt` nền minh họa không người, `artCandidates`), `life-main.cjs` (IPC `lifeThumbArt`: nv-a, nv-b dùng chung, nen-N mỗi ảnh; tham số `museImage`), `main.cjs` (`museImageFile`: việc kind image vào hàng đợi Muse, chờ ≤ 8 phút), `life-thumb-text.js` (mới: `cutBlack`, `makeSticker`, `compose`, `drawHook`), `life-plan.js` (`thumbLines`), `life-ui.js` (`drawAiThumb`), `preload.cjs`, `index.html`, `ui-i18n.js`. Ảnh lưu `anh-bia/` để «Vẽ lại chữ» không tốn lượt vẽ. Bài kiểm `test/life-ai-thumb.test.cjs`. Chi tiết `docs/muse-1.26.81-notes.md`. (1.26.80 đã đẩy với cách ảnh AI nguyên khối; notes `docs/muse-1.26.80-notes.md` giữ làm lịch sử.)

## Cập nhật 21/12: bản 1.26.79 (Binh Ba: xe tăng đứng im, lính bắn loạn xạ, máy quay quá nhanh)
- `live3d-overlay/web/native-fire.js` (mới, thuần): `pickFoe`, `pickCar`, `supportTarget`; nối ở `native-battle.js` (`_firingNow/_firingPrev`, vòng đơn vị, `stepMan`). Bài kiểm `test/life-fire.test.cjs`. Chi tiết `docs/muse-1.26.79-notes.md`.
- `live3d-overlay/web/native-film.js`: máy quay chậm và êm (MIN_SHOT 5,5 / MAX_SHOT 10 giây, cảnh yên cắt /9, còn 5 kiểu cú máy, bám mượt hơn, rung giảm một nửa, gộp nhịp sát nhau). `test/life-battle-film.test.cjs` đổi ngưỡng theo nhịp mới (cần `npm i three --no-save` mới chạy, không có thì skip).

## Cập nhật 21/12: bản 1.26.78 (Binh Ba: «đối tượng 1.architecture» làm dừng truyện)
- `src/life-layout-repair.cjs` thêm `repairArchitecture` (gọi ở `life-write.cjs` `explainNativeStage` sau `repairLayoutKinds`); `src/life-plan.js` nhắc rõ luật architecture. Bài kiểm mới trong `test/life-layout-repair.test.cjs`. Chi tiết: `docs/muse-1.26.78-notes.md`.

## Cập nhật 20/12: bản 1.26.77 (Syracuse: bỏ thuyền khi chìm, hết lội nước tới gối, cảnh biển không phủ cát sa mạc)
- `native-battle.js` thêm `abandonShip`; `native-move.js` thêm `newOverboard/stepOverboard/dryGround`; `native-cover.js` `looksDesert(sc,col,coast)` theo lời kể/ven biển, không theo màu đất; `native-stage.js` đổi `coast_sand_01` → `dry_ground_01` khi không có bờ nước; `src/life-plan.js` thêm lời dặn cảnh ven biển. Bài kiểm mới `life-ship-crew`. Chi tiết: `docs/muse-1.26.77-notes.md`.
- Cảnh biển có bộ binh giữa nước: `native-quay-plan.js` (thuần) + `native-quay.js` dựng bến đá; `native-stage.js` mặc định `dry_ground_01` cho nền `ground` trong cảnh có trận đánh. Chưa xem bằng video thật; còn mở: lính chưa đứng trên boong tàu tĩnh (đứng trên bến cạnh tàu).

## Cập nhật 20/12: bản 1.26.76 (đánh trận không còn quay vòng, có công sự và đồi cát)
- Mới trong `MuseVideoStudio/live3d-overlay/web`: `native-move.js` (bước đi lính, lái xe, hướng đội hình; thuần), `native-field.js` (bố trí công sự + gò đất; thuần), `native-cover.js` (dựng hình bằng THREE, bọc `S.env.hgt` để gò đất tính vào độ cao). `native-battle.js` nối cả ba; `native-crowd.js` có tường (`setWalls`). Chi tiết: `docs/muse-1.26.76-notes.md`.
- Bài kiểm mới `life-move`, `life-field` đã đăng ký trong `test/run.cjs`. Chạy từng file `node --test test/life-*.test.cjs` (cả bộ `run.cjs` mất > 5 phút).
- Chưa kiểm bằng video thật: xem trên máy người dùng (xe tăng, nấp sau tường, đồi cát trên mặt đất có kết cấu).

## Cập nhật 18/12 tối: bản 1.26.60
- 1.26.59 đã build (ce1553b, 14:52 giờ VN). Bản 1.26.60 gộp: lính đứng trên tường (`high`), hải chiến (galley, khu trục hạm, xuồng, biển có sóng), mặt đất kéo dài ngoài mép bản đồ, âm thanh thật mới (dây cung, vó ngựa, hò hét, rên), nhạc nền ghi nguồn. Chi tiết: `MuseVideoStudio/docs/muse-1.26.60-notes.md`. Cảnh 18 Bến Hét hết nền xám.

## Cập nhật 18/12 (nền Muse 1.26.58)
- `muse-live3d-work` giờ gồm bản 1.26.58 (`muse-v1.26.58-source`, 55bdccf) cộng các commit Muse mới. Bản 1.26.58 chưa nâng số; build tiếp theo là 1.26.59.
- **Quan trọng:** `tools/build-installer.cjs` chép mọi file `.js` trong `MuseVideoStudio/live3d-overlay/web` đè lên Live3D lấy từ nhánh `live3d-engine`. Overlay hiện mang **toàn bộ file Live3D đã sửa** so với bản dựng `live3d-engine` 0261d79: native-layout, native-stage, story, storymain, stage-named-portrait, stage-picture-guard (Scenic) cùng native-film, native-battle, native-battle-plan, native-validate, kit-spec, auto-film, horse. Vì vậy **một lần build Muse là đủ, không cần dựng lại Live3D riêng** (bản dựng `live3d-engine` cũ vẫn là nền). Đã chạy thử đúng cách ghép này (engine cũ + overlay) trong trình duyệt: cảnh nạp và vẽ bình thường.
- Sửa nào ở `live3d/*.js` muốn tới bộ cài Muse thì chép thêm vào overlay (file đã có trong overlay thì gộp 3 chiều, giữ phần Scenic). Riêng `live3d-app/main.cjs` (Electron) không nằm trong overlay: muốn đổi phải dựng lại Live3D qua `live3d-engine`.
- `src/life-native-layout.js`, `life-native-validate.js`, `life-kit-spec.js` = file cùng tên trong `live3d-overlay/web` = `live3d/` ở `live3d-fixes`.
- Đã gộp vào overlay: máy quay dọn lá chắn ống kính (`cutFoliage`), thùng lơ lửng rơi xuống đất, cờ hai phe, tường đá khối. `native-film.js` (máy quay tránh vách lều, gò đồi, cột cờ) ở `live3d-fixes`.
- Còn dở: cảnh có lính đứng sát mép bản đồ nhỏ (vd. cảnh 18 truyện Bến Hét, bản đồ 48×56) máy có thể lộ khoảng xám ngoài mép; nên để Muse không đặt đội hình sát mép.

## Nhánh và việc của từng nhánh

| Nhánh | Nội dung | Đẩy lên có tự build không |
|---|---|---|
| `muse-live3d-work` | Muse mới nhất (mọi sửa đợt này). Làm việc và đẩy ở đây. | **Không** (không workflow nào bắt nhánh này) |
| `muse-unreal-thu` | Nhánh phát hành Muse. Workflow `.github/workflows/muse-unreal-thu.yml` build bộ cài Windows (kèm Live3D) và đăng pre-release `muse-studio-unreal-thu`. | **Có, tốn tín dụng** — chỉ đẩy khi chủ repo bảo build |
| `live3d-fixes` | Live3D mới nhất (thư mục `live3d/`, `live3d-app/`). Làm việc và đẩy ở đây. | Không |
| `live3d-engine` | Nhánh phát hành Live3D. Workflow `live3d-exe.yml` build Live3D.exe. Gộp bằng fast-forward từ `live3d-fixes`. | **Có** |
| `muse-v12644-photo720` | Bản cũ đã phát hành. Không đụng. | Có |

Live3D và Muse là hai lịch sử riêng trong cùng repo (Live3D: gốc là `live3d/`, `live3d-app/`; Muse: `MuseVideoStudio/`).

## Quy tắc
- Không commit `MuseVideoStudio/tools/humans/build_characters.py` (sửa dở, để ngoài). Stage từng tệp, không `git commit -a`.
- `src/payment.cjs` có thông tin ngân hàng: không sửa, không chép đi đâu.
- Trước khi đẩy: fetch và gộp phần người khác đã đẩy; không force-push.
- Không âm thanh tổng hợp (chỉ dùng mẫu WAV trong `assets/sfx/<loại>/`); không mẫu 3D tạo bằng AI (dựng bằng code trong Live3D).
- Muse giữ bản sao y hệt của Live3D: `src/life-native-validate.js` = `live3d/native-validate.js`, `src/life-native-layout.js` = `live3d/native-layout.js`, `src/life-mesh-kit.js` = `live3d/mesh-kit.js`. Sửa bên Live3D thì chép sang.

## Đã xong (đợt 17/12)
- Gộp nhánh chẩn đoán của Codex (`muse-live3d-diagnostics-source`, 36a70dd) vào `muse-live3d-work`, giữ cả hai bên. Hồ sơ lỗi: `MuseVideoStudio/docs/live3d-handoff-2026-12-17.md`.
- Lỗi chặn cảnh 1 «trận đánh cần hai phe trong tl.sides» (Ariobarzanes, thời cổ): gốc là thời cổ không có dữ liệu dân tộc nên `tl.sides` rỗng. `src/life-nations.js` thêm các dân tộc cổ/trung đại (Ba Tư, Macedonia, Hy Lạp, La Mã…) và đoán phe từ lời kể; không bao giờ trả rỗng cho thời cổ/giả tưởng.
- Kiểm trước khi gửi Live3D: `src/life-native-preflight.cjs` (gọi trong `life-service.cjs` ngay sau `Plan.compile`) báo lỗi rõ «Live3D không thể nạp cảnh: …» nếu thiếu phe, đơn vị một phe, xe/pháo hoặc sự kiện thuốc súng ở thời cổ, thiếu `period`.
- Năm trước Công nguyên ghi số âm (-330); lời nhắc cho AI và bộ kiểm cùng sửa (bộ kiểm cũ chặn năm < 1000).
- Phần Live3D (giáo, khiên, lao, tên; máy quay tránh tán cây; bao cát; dáng đi thẳng): nhánh `live3d-fixes`.
- Phiên bản Muse nâng lên 1.26.55 cho lần build ngày 17/12 (bản Tâm đang cài là 1.26.54).

- Bộ trang phục chi tiết bắt buộc cho trận thời trước thuốc súng: `src/life-period-kits.cjs` soạn `period.items` kind `kit` cho từng đơn vị bộ binh (thư viện Ba Tư, Macedonia, Hy Lạp, La Mã; theo vai cung thủ, lính lao, phalanx, hoplite, immortals; đổi tên mơ hồ như hoplon, pike về loại dựng được), kiểm bằng `src/life-kit-spec.js` (= Live3D `kit-spec.js`), gọi trong `life-native-preflight.cjs`. Lời nhắc AI trong `life-plan.js` mô tả đủ trường. Kiểm thử: `test/life-period-kits.test.cjs`.
- Đèo núi và tường đá: `src/life-plan.js` hướng dẫn AI dựng đèo (hai dãy ridge, `terrain.rock`, `terrain.boulders`, `terrain.rockMat`) và tường đá khan (`beam` `style:"stones"`); `src/life-war-detail.cjs passIssues` chặn lời kể có đèo/tường đá mà dựng bãi phẳng hoặc khối trơn (gọi trong `life-write.cjs`). Bộ kiểm `src/life-native-validate.js` y hệt bản Live3D. Kiểm thử: `test/life-pass-detail.test.cjs`.
- Live3D cùng đợt (nhánh `live3d-fixes`, e8491ff): vách đá, đá tảng, tường đá khan; áo vải cổ màu trầm; chân trần dưới váy; màu phim không cắt vùng tối; máy quay không đứng sát bụi.

## Việc tiếp theo
- Thời hiện đại vẫn dùng hệ quân phục cũ (màu theo phe, mũ, súng); chưa áp bộ trang phục chi tiết.
- Chân trần thời cổ còn là ống trơn theo xương (Live3D), nhìn gần hơi giống ma-nơ-canh.

## Đã xong (đợt 16/12)
- Xưởng vẽ Live3D (`live3d/draw-workshop.*`): chọn đỉnh/cạnh/mặt, kéo, khoá theo trục X/Y/Z (chọn ô hoặc bấm phím khi đang kéo), đùn/vát/cắt/chia mịn, lưu mẫu; vật liệu mới **Sơn trên gỗ** (`finish:"paint"`: sơn bạc màu, tróc mép lộ gỗ).
- Muse viết lệnh vẽ chi tiết cho Live3D (`src/life-drawing-brief.cjs`, `src/life-plan.js`): rừng rậm phải ≥2 tầng tán broadleaf + tầng bụi, dây leo (`vines`), tre/nứa, nhà theo vùng, cỏ mọc tới xa.
- Live3D: dây leo (`nature.js lianas`), bụi lá không còn đen, gỗ có vân và bớt rực, người đứng thẳng gối (`native-rig.js straightenStandingLegs`), sửa nhận xương `mixamorigSpine/Hips`.

## Đang làm (thứ tự)
1. **Thả dù** — phần lớn đã xong:
   - Live3D `live3d/airdrop.js` + `aircraft.js makeTransport`: sự kiện trận `kind:"airdrop"` (bao A-22 hoặc thùng gỗ trên đế, dù hàng G-12) và `kind:"paradrop"` (lính dù, dù tròn T-10, tay nắm dây dù, chạm đất lăn rồi đứng dậy). Máy bay `cv2` Caribou, `cv7` Buffalo, `c123` Provider, `c130` Hercules, `c47` Dakota; dốc sau hạ khi thả. Đã nối `native-battle.js`, validator (`BATTLE_EV`, khoá `aircraft,cargo,canopy,from,altitude,side`, máy bay phải có trong `period.items`, năm không sớm hơn năm máy bay ra đời, kiện đầu phải chạm đất trong cảnh).
   - Muse: prompt trận đánh (`src/life-plan.js`) dặn chỉ thả dù khi nguồn ghi; `src/life-airdrop.cjs` chặn airdrop/paradrop nếu lời kể không nói có thả dù/nhảy dù (gọi trong `life-write.cjs explainNativeStage`). Kiểm thử `test/life-airdrop.test.cjs`.
   - Đã rà bản render Plei Me cảnh 3: máy bay, dù rơi, dù hàng chạm đất nằm xẹp trên đất (không dựng đứng), máy quay đứng vuông góc đường bay và tự né lều/bụi để thấy lính ra nhặt hàng. Lính dù (paradrop) mới thử riêng, chưa có cảnh lịch sử nào dùng.
   - Nguồn Plei Me (19–25/10/1965): tiếp tế bằng dù từ CV-2 Caribou (Đại đội Không vận 92), CV-7 Buffalo, C-123 thả đêm; có kiện rơi ngoài đồn và một kiện đè chết hai người. Quân tiếp viện (Biệt động quân) đến bằng **trực thăng**, đổ quân cách đồn ~5 km về phía đông bắc, không nhảy dù.
2. **Tường bao cát** (`live3d/native-stage.js sandbagWall`): `kind:"beam",style:"sandbags"` xếp từng bao so le, không còn khối trơn; Muse chặn cảnh có «bao cát» mà dựng khối trơn (`src/life-war-detail.cjs`).
3. **Máy quay kiểu phim** (`live3d/native-film.js`, bật trong `story.js`): cảnh trận có `cameraMode:"film"` (hoặc chỉ có 1 camera) thì máy tự cắt toàn/trung/cận theo diễn biến (đơn vị di chuyển, bắn, ngã, nổ, thả dù), giữ trục 180°, tránh lùm cây, làm mượt. Cỏ lá lay theo gió mặc định (`native-stage.js sway`, `light.breeze` mặc định .45).
4. (Đang làm) Render clip vài cảnh Plei Me liên tiếp (`/root/l3e2e/plei/sim3.cjs` trên máy dựng), rà cỏ lá lay, áo, dáng đi, diễn biến trận, không khối trơn, nhà theo vùng; sửa chỗ chưa đạt.
5. (Đang làm) Build (chủ repo đã đồng ý cho cuối đợt; `live3d-engine` đã lên bbae1ee): đẩy `live3d-fixes` → fast-forward `live3d-engine` (build Live3D.exe, icon mẫu 3 "người mẫu" đã có trong nguồn), rồi gộp `muse-live3d-work` → `muse-unreal-thu` và đẩy (build bộ cài Muse kèm Live3D). Tải tệp cài từ release `muse-studio-unreal-thu`.

## Còn dở / nên làm tiếp
- Thỉnh thoảng một cành cây lọt vào khung khi quay ngước lên (cảnh thả dù).
- Quần áo và dáng đi mới rà sơ qua ở khung hình rộng, chưa soi cận.
- Bao cát hơi nhạt màu.

## Cập nhật 18/12 tối muộn: bản 1.26.61
- 1.26.60 build lần đầu lỗi EBUSY ngẫu nhiên (Windows khoá file lúc electron-builder chép): `tools/build-installer.cjs` giờ tự dựng lại tối đa 4 lần khi gặp EBUSY/EPERM, workflow loại thư mục khỏi Defender và báo lỗi nếu thiếu file Setup.
- Lỗi thật khi viết truyện (Hengyang): `src/life-drawing-brief.cjs` đòi `ground.edge:"dirt"` cho đường ray và sông (Live3D cấm edge trên nước/kim loại → AI không thể làm đúng, bấm «Viết tiếp» vẫn lặp lỗi), và AI nối chi tiết nền vào tên khối bố cục thay vì `@terrain`. Sửa: Muse tự nối terrain/light vào `nativeStage.terrain/light`; chỉ đòi mép đất khi vật liệu là finish `ground`; prompt bước 1 nói rõ edge chỉ cho lối đất. Thêm: lượt viết cuối (ATTEMPTS-1) trong `life-write.cjs` nhận cảnh có hình hợp lệ nhưng lệch chi tiết bản bóc tách (ghi vào log), thay vì dừng cả truyện. Test: `test/life-drawing-autolink.test.cjs`.

## Cập nhật 18/12 đêm: bản 1.26.62
- Hengyang lần 2: `life-drawing-brief.cjs verify` cho nhiều chi tiết cùng nối `@terrain`/`@light` (nền, ánh sáng chỉ có một); `life-native-validate.js` (và bản sao trong `live3d-overlay/web/native-validate.js`, giữ y hệt) báo rõ đối tượng sai vì id / trùng / dạng nào; id chi tiết bản bóc tách tối đa 36 ký tự như id đối tượng. Bản `live3d/native-validate.js` ở `live3d-fixes` chưa chép (chỉ đổi câu báo lỗi, chưa đẩy để khỏi kích build Live3D); chép sang khi sửa Live3D lần tới.
- Test mới trong `test/life-drawing-autolink.test.cjs`. Sandbox không có `qrcode` / `playwright-core` nên 64 test license / Flow / main không chạy được ở đây (không liên quan thay đổi này).

## Cập nhật 18/12 khuya: bản 1.26.63
- Hengyang cảnh 29: `src/life-battle-repair.cjs` (`repairBattle`) tự sửa lỗi nhỏ trong `nativeStage.battle` trước khi soát (pháo howitzer không đi được → đứng yên và đứng bắn; move/advance/retreat không đi đâu → hold; hold mà mốc sau ở chỗ khác → move). Gọi trong `explainNativeStage` của `src/life-write.cjs`, sửa thẳng vào bản nháp nên cảnh lưu cũng đã sạch. Nếu thêm loại đơn vị tốc độ 0 mới trong `BATTLE_KINDS` của `life-native-validate.js` thì thêm vào `IMMOBILE` ở file này.
- Test mới `test/life-battle-repair.test.cjs` (5 test, gồm cả quy trình viết truyện với Muse giả). `node --test test/life-*.test.cjs` 196/196.

## Cập nhật 18/12 đêm: bản 1.26.64
- Thiếu mẫu xe / pháo của nước đó (Hengyang cảnh 29: pháo jp): `src/life-model-gap.cjs` (bảng `VEH_NAT/VEH_ALIAS` PHẢI khớp `live3d-overlay/web/auto-film.js`, có test so sánh; `collect/buildRequest/parseModel/applyDrawn/complete`), `src/life-model-seeds.cjs` (mẫu vẽ sẵn dự phòng, hiện chỉ pháo), `src/life-model-library.cjs` (thư viện trên máy).
- Luồng: `life-write.cjs` `drawGaps` (cuối `write()` và `heal({script})`) → `script.drawnModels` (giữ qua `normalizeScript` + `compile` trong `life-plan.js`) → `life-native-preflight.cjs` `enrichNativeStages` gọi `applyDrawn` (đổi đơn vị thiếu mẫu thành object `kind:'model'` có `motion`, thêm kíp lính nếu cần, thêm đạn nổ) → `assertNativeStages` báo chỗ còn thiếu. `life-main.cjs` `runBuild` gọi `writer.heal` cho truyện cũ.
- Không dùng mô hình 3D do AI sinh ra lưới: Muse chỉ viết *danh sách bước* của bộ dựng hình Live3D (`life-mesh-kit.js`), kiểm bằng chính bộ dựng đó.
- Test mới `test/life-model-gap.test.cjs` (12 test). `node --test test/life-*.test.cjs` 208/208. Chưa thử với ChatMuse thật và Live3D thật; vật tự vẽ chưa có bánh quay / nòng giật.

## Cập nhật 19/12: bản 1.26.65
- Lệnh vẽ mẫu (`life-model-gap.cjs` `buildRequest`) thiếu dòng `MSEND<marker>` cuối → `muse-ask.cjs` không thấy «echo» → lỗi «Không thấy yêu cầu hiện trong chat Muse». Mọi lệnh gửi qua `ask()` PHẢI kết thúc bằng MSDONE-dặn + `MSEND<marker>`. Test mới dùng `readChatReply` thật. `node --test test/life-*.test.cjs` 209/209.

## Cập nhật 19/12: bản 1.26.66
- `life-model-gap.cjs` `looseShells` + kiểm trong `parseModel`: lưới chia thành khối liền nhau (chung đỉnh), khối cách cụm thân > 6 cm là lơ lửng → lỗi `fixable` kèm hướng dẫn pivot / array. Mẫu thật của ChatMuse lưu ở `test/fixtures/muse-howitzer-reply.json` (nòng lơ lửng, bu-lông rơi). `merge` của mesh-kit chỉ nối đồ thị, KHÔNG kiểm hình học. `node --test test/life-*.test.cjs` 210/210.

## Cập nhật 19/12: bản 1.26.67
- Lính đi xuyên người ngã: thêm `live3d-overlay/web/native-crowd.js` (module thuần, lưới ô 3 m): `Crowd.begin/addDead/addStill/clearTarget/move`. `native-battle.js` dựng bản đồ xác mỗi khung (`update`), `stepMan` dời đích đứng ra khỏi xác, bước đi lách (thử hướng lệch dần, không bao giờ bước vào vùng cấm `BODY_R` .85 m) và quay mặt theo bước thật. Kẹt ≥ 1 s gần như đứng yên thì `_ghost` 1,5 s đi thẳng (tường xác kín). Chưa áp cho `stepRider` (kỵ binh) và xe. `node --test test/life-crowd.test.cjs` 11 test; `test/life-*.test.cjs` 221/221. Chưa dựng thử bằng GPU thật trong sandbox.

## Cập nhật 19/12: bản 1.26.68
- Video chiến trận không có tiếng súng, tiếng nổ: Live3D ghi mọi sự kiện âm thanh (`window.__ev`) theo `story.T`, nhưng `T` chỉ cộng dần từ 0 khi mở trang, không đặt về giờ đầu cảnh. Vẽ theo lô (`only`, nhiều cửa sổ, tiếp tục dựng) hoặc cảnh đầu không bắt đầu từ 0 thì giờ lệch, `keepEvents` (life-service) lọc theo `sc.t0..sc.t1` nên bỏ hết; cảnh `covered` mà rỗng thì `liveCues` không dùng công thức dự phòng → im lặng. Sửa: `story.js` `startScene` đặt `this.T = sc.t0`. Test `test/life-event-clock.test.cjs`. Cảnh đã vẽ bằng bản cũ giữ sự kiện sai trong `tieng-dong-live3d.json`: phải dựng lại (không tiếp tục) mới có tiếng.

## Cập nhật 19/12: bản 1.26.69
- Video chiến trận ra hình đen ở 1.26.67/1.26.68: `native-battle.js` gán `this.crowd = new Crowd()` ghi đè `this.crowd` là MẢNG lính của `Battle` (engine: `push`, `filter`, `for...of`) → `this.crowd.push is not a function (battle.js:48)` → storymain vẽ giản lược rồi khung đen. Đổi bản đồ né xác thành `this.walk`. Test `life-crowd.test.cjs` có chốt không gán lại `this.crowd`.
- Cách dựng thử Live3D không GPU trong sandbox (bắt được lỗi trên): `git archive github/live3d-engine live3d live3d-app`, `node live3d-app/sync-web.cjs`, chép `live3d-overlay/web/*.js` đè lên `live3d-app/web`, rồi `LIVE3D_SOFT=1 LIVE3D_NOSANDBOX=1 xvfb-run -a electron --no-sandbox . -- spec.json outdir` (spec = timeline có `only:[i]`, `W,H` nhỏ, `fps` thấp, cảnh cắt ngắn). Đọc lỗi trong log (`Live3D: cảnh N lỗi khi dựng`) và `events.json`.

## Cập nhật 19/12: bản 1.26.70
- Cảnh chiến trận chỉ thấy vách đồi (Hengyang cảnh 45/46): kịch bản (kich-ban.json) dựng `southern_hills` là khối `loft` đá 24x16x10 m ở [0,0,-18] đúng chỗ `battle.units` (tiến công về [0,-16], [0,-24]) nên lính lọt vào khối, đạn ghim vào vách. `live3d-overlay/web/native-sight.js`: `flattenFightHills` (terrain.features kind hill cao > 2,2 m mà có mốc lính trong vòng thì hạ còn 2,2 m), `moveBlockersOffFight` (env.solids cao >= 3 m, rộng >= 5 m, diện tích >= 60 m2 mà đè lên mốc lính thì dời ra sau bên tiến công, tối đa 28 m; mốc `high` bỏ qua), `blockedByGround` (native-battle: mục tiêu khuất sau đồi thì chỉ phát tiếng `rifle` gain .38, không tia lửa/đạn). Gọi trong story.js (ngay trước và sau buildNativeScene). Test `life-sight.test.cjs`.
- Mốc battle trong kich-ban.json dùng `line` (số dòng lời kể), Live3D nhận `p` (phần trăm 0-100): khi dựng thử một cảnh lấy từ kich-ban phải đổi line/maxLine*100 và bỏ đơn vị `howitzer` (cần mẫu vẽ riêng).
- Thời tiết `warSetup.weather` «dry heat and dust» làm nền đất cằn (Hồ Nam thật thì xanh): chưa có luật tự chọn nền theo nơi và mùa của truyện.

## Cập nhật 19/12: bản 1.26.71
- Cảnh đánh đứng yên (kịch bản AI nghèo): `live3d-overlay/web/native-motion.js` (`enrichBattleMotion(plan, secs)`, hàm thuần, trả bản sao) được gọi trong `NativeBattle.initOrders`; chỉ đụng đơn vị bộ binh có đường đi dưới 10 m, không có `cover`/`high`. Xử lý bên thủ trước, bên công sau, rồi soát lại toàn bộ bằng luật giống `checkBattle` (tiến công phải lại gần mục tiêu THEO CHỖ MỤC TIÊU Ở LÚC ĐÓ); đơn vị nào sai luật thì trả về mốc gốc. `__motion` là thuộc tính không liệt kê (bộ soát cấm thuộc tính lạ). Test: `test/life-battle-motion.test.cjs` (đừng nhầm với `life-motion.test.cjs` có sẵn của bộ vẽ người).
- Lính bắn nhắm đúng một người địch (`native-battle.js`, `a.slot*5 + fireN`), không rải ±3 m quanh tâm.
- Tiếng súng "pẹt pẹt": `spreadImpulses` trong `src/life-war-sound.cjs` (rải giờ trong một khung + trần mật độ rifle 16/mg 10/farGun 8 mỗi giây), `warSound` nhận `fps` từ `life-service.cjs` (`Q.fps`). Chỉ áp cho đường có sự kiện Live3D, `liveCues` vẫn giữ giờ gốc. Test: `test/life-war-sound-jitter.test.cjs`.
- Lời dặn viết kịch bản (`src/life-plan.js`, mục TRẬN ĐÁNH CÓ DIỄN BIẾN) thêm đoạn "DÀN DỰNG NHƯ PHIM".
- Chưa kiểm được bằng tai: chỉ đo phổ bao hình; vẽ thử cảnh 45 bằng Electron vẽ mềm cho thấy lính chạy tiến, nằm bắn, ngã, không lỗi.

## Cập nhật 19/12: bản 1.26.72
- Ô chất lượng tab Truyện đời thường có 3 mức: `photo720` (mặc định), `live1080` (mới: 1920×1080 thật, 15 khung/giây nội suy lên 30, 12 mẫu, fastHaze), `unreal`. Thêm ở `life-quality.cjs` (PRESETS), `index.html`, `life-ui.js` (bảng ước tính + danh sách mức đã lưu), `life-plan.js` (options), `ui-i18n.js`; `test/life-quality.test.cjs` cập nhật (trước đó ghim «chỉ còn 2 mức»).
- Đã dựng thử một khung 1920×1080 bằng Live3D vẽ mềm trong sandbox: ra đúng 1920×1080. Chưa đo thời gian trên GPU thật.

## Cập nhật 19/12: bản 1.26.73
- Chất lượng kịch bản (kich-ban.json Hengyang: 55 cảnh x ~45 chữ, văn tóm tắt, không có người để theo, mỗi cảnh chốt bằng câu châm ngôn; công thức `wb_siege` còn dặn «không bằng cảnh chém giết» nên cảnh trận đứng yên). Sửa lời dặn trong `src/life-plan.js`: `wb_siege` (xen đợt tấn công cụ thể), quy tắc dàn ý 2b (khoảnh khắc vẽ được + sợi chỉ người thường), quy tắc 1 của bước viết cảnh (một khoảnh khắc nhìn thấy, đổi cách mở, tối đa 1/6 cảnh có câu chốt). Kịch bản đã viết không đổi: phải viết lại trong app.
- Bản 1.26.72 (mức 1080p) bị hủy build và gộp vào 1.26.73.

## Cập nhật 19/12: bản 1.26.74
- Truyện Constantinople kẹt ở cảnh 53/54: AI ghi `kind:"shelter"` ngay node `layout.nodes` (chỉ có part/wall/stairs/roof/row/grid/cabinet) và vật form «model» (broken_aqueduct, icon) không phải `part.kind:"model"`. `src/life-layout-repair.cjs` (`repairLayoutKinds`) bọc node sai vào node part, gọi trong `explainNativeStage` (life-write.cjs). `life-drawing-brief.cjs` (verify): lời báo cho form model nêu cách viết đúng + bộ phận + thao tác. Test `test/life-layout-repair.test.cjs`.
- `wb_siege` đổi nhãn «Giữ thành theo ngày» (nhãn cũ «Mười ngày giữ thành» lọt vào lời dặn nên AI kể 10 ngày dù sử khác); thêm kiểm tiêu đề trùng 2 chữ đầu với 4 tập gần nhất (`outlineFreshness`).
- Chưa thử với dữ liệu thật của truyện Constantinople (thư mục Tu-chon-3 chưa kết nối); đã dựng lại lỗi bằng tình huống mô phỏng.

## Cập nhật 20/12: bản 1.26.75
- Cảnh đánh trận 3D viết lại theo «tiến trình trận»: `live3d-overlay/web/native-motion.js` (mười cách đánh: assault, defense, barrage, counter, relief, meeting, ambush, flank, delay, recon; tách cánh/trinh sát/dự bị bằng `carve`, đường đi dựng bằng `Route`, mọi khóa qua `repair()` nên luôn hợp luật `checkBattle`). Gọi từ `NativeBattle.initOrders` với gợi ý `{war, pre}`; nhóm tách ra có thuộc tính ẩn `parent` để tra bộ trang phục (`it.unit === (u.parent || u.id)`).
- `src/life-plan.js`: `WAR_SPEC.tactic` / `WAR_SPEC.result`, đoán từ lời kể khi AI bỏ trống, đoạn lời dặn «TIẾN TRÌNH TRẬN», `battleFloor()` đặt sàn thời lượng cảnh đánh. Hai tệp gương `src/life-native-validate.js` / `src/life-native-layout.js` không đổi.
- `native-film.js`: thêm kiểu cú máy chase/low/crane/push/sweep, lướt máy giữa hai nhóm xa nhau, máy giật khi pháo nổ, `away()` giữ máy cách lính ≥ 2,3 m. `native-battle.js`: mỗi người một nhịp trễ/tốc độ/lệch chỗ riêng.
- Kiểm thử mới: `test/life-battle-tactics.test.cjs`, `test/life-battle-film.test.cjs` (đã đăng ký trong `test/run.cjs`). Chưa xem được hình dựng thật (không có GPU trong sandbox): cần xem một đoạn thật sau khi cài bản này.

## Chạy kiểm thử
- Muse: `cd MuseVideoStudio && for t in life life-war life-live3d-errors life-quality life-film life-war-sound life-model-steps life-forest life-places life-nations life-motion life-assets life-airdrop; do node --test test/$t.test.cjs; done`
- Live3D: `cd live3d && node --test tests/shape.test.mjs`
- Vẽ thử không màn hình (Linux): chạy Live3D bằng Electron trong `xvfb-run`, đưa timeline JSON và thư mục ra; ảnh khung ra dạng `0000001.jpg` kèm `events.json` (tiếng động theo giờ).

## Tab «Hoạt hình» (toon3d) — 24/12/2026, nhánh muse-ve-paint
- Anh Tâm: làm kiểu kênh Mr Sticky (video T-34), "không đụng vẽ 3d cũ", tab riêng cạnh «Truyện đời thường".
- Bộ vẽ riêng trong Muse: `MuseVideoStudio/src/toon3d/toon3d.js` (cảnh 3D màu trơn: đất, đá nhiều mặt có tuyết, thông, tường đá, tuyết rơi; nhân vật 2D vẽ canvas có viền, quay về máy, dáng + nét mặt + chớp mắt), `toon-auto.js` (dựng cảnh từ cảnh của dòng thời gian Muse: place/tod/war/nativeStage.period kit theo phe của battle.units, quân số theo unit.count, người có tên theo actors[].keys, nhiều cú máy). three.js (MIT) ở `src/toon3d/vendor`.
- Trang ẩn `toon-render.html/.js` + `toon-render-preload.cjs`, chạy qua `createWindowFrames` (maphist-frames.cjs) với kênh `toon:frame`. main.cjs: `toonFrames` (bỏ cảnh đã vẽ theo frameRanges, khung 0-based) và `renderFrames` của lifeService chọn toon khi `timeline.look==='toon'`.
- life-main: truyện tạo ở tab Hoạt hình có `meta.look='toon'`, không cần Blender/Live3D; life-service đặt `timeline.look`, bỏ kiểm tra nativeStage của Live3D, khóa dựng tiếp ghi renderer 'toon3d'.
- Giao diện: nút `navToon` (index.html), cờ `lifeLook` trong renderer.js (dùng chung bảng lifePanel, mỗi tab chỉ thấy truyện của nó), life-ui gửi `look` khi tạo truyện. CSS ẩn phần Blender/Unreal/Studio ở tab này.
- Chưa có: xe tăng, máy bay, tàu, pháo kiểu hoạt hình; cảnh bản đồ phẳng mũi tên; cảnh vật trong suốt. Vẽ phần mềm ~0,7 s/khung 720p mỗi cửa sổ (card đồ họa thật nhanh hơn nhiều).
- Thử: /root/toone2e (2 cảnh ae10, 6 khung/giây, 2 cửa sổ) chạy đủ 230 khung.
