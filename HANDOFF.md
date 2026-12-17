# HANDOFF — Muse + Live3D (cập nhật mỗi lần đẩy)

Ghi chú để người/trợ lý khác (Codex…) làm tiếp từ repo. Cập nhật: 2026-12-17.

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
- Trận thời cổ (`story.js ancientArms`, `native-battle.js`): giáo gắn vào xương tay phải (dựng đứng), khiên tròn màu phe ở cẳng tay trái, ném lao, loạt tên (`volley`, `missile`), không tiếng súng khi thời kỳ trước thuốc súng. `auto-film.js` báo rõ phe thiếu và đơn vị/sự kiện không hợp thời.
- `native-validate.js`: năm trước Công nguyên ghi số âm (-330); năm 0 hoặc ngoài -3500..2100 bị từ chối. Muse có bản sao y hệt.
- Máy quay (`native-film.js`): cảnh nhìn lên/hạ dù chọn chỗ đặt máy không nằm dưới tán cây (hết cành cây chắn khung); khi cắt sang cảnh theo đơn vị mà lính chưa vào khung thì giữ cảnh trước tối đa 2,5 s (hết khoảng trống đầu cảnh).
- Bao cát (`native-stage.js sandbagWall`): lấy màu vật liệu Muse gửi, nếp và đáy bao sẫm hơn, hàng dưới ngả màu đất; không đổi ánh sáng.
- Dáng đi: lệnh `move` không bắn dùng `move_walk_carry` (chân, lưng theo nhịp đi bộ thẳng người, tay giữ súng), hết dáng khom áp sát.

- Bộ trang phục chi tiết bắt buộc (`kit-spec.js`, Muse có bản sao `src/life-kit-spec.js`): trận thời trước thuốc súng, mỗi đơn vị bộ binh cần `period.items` kind `kit` (mũ, thân, chân, giày dép, khiên, vũ khí: loại, chất liệu, màu, kích thước). `auto-film.js` từ chối và nêu đúng trường thiếu. `kit-build.js` dựng từng phần theo xương: mũ tiara/phrygian/corinthian/attic/boeotian/conical có mào, giáp vải lanh/giáp đồng/vảy/lưới, váy giáp pteruges, vạt áo có nếp, giáp ống chân, quai dép, khiên aspis/round/pelte (cẳng tay), spara/thureos/scutum (dựng thẳng trước người), giáo/sarissa/lao/kiếm/rìu, cung tay trái, bao tên, kiếm đeo hông.

- Đèo núi (`native-stage.js`): `terrain.rock` 0–1 (sườn dốc lộ vách đá: vân đá chiếu ba mặt, màu `terrain.rockMat`, đỉnh đẩy lởm chởm và bậc lớp đá), `terrain.boulders` 0–1 (đá tảng trên sườn); vạt đất chân trời chìm sâu trong khu cảnh để không lòi lên chỗ chân vách. Tường đá khan: `beam` `style:"stones"` (đá hộc xếp so le, chân cắm xuống đất, đỉnh sứt). Muse: hướng dẫn đèo trong `life-plan.js`, chặn lời kể có đèo/tường đá mà dựng bãi phẳng hoặc khối trơn (`life-war-detail.cjs passIssues`).
- Áo vải thời cổ (`kit-build.js dye`): hạ độ bão hoà màu vải (len, lanh, nỉ). Chân trần dưới váy (giáp ống chân hoặc `legs:"bare"`): bỏ phần quần của bộ đồ mẫu, dựng đùi và bắp chân trơn màu da thân người (`story.js uBare`, `kit-build.js bodySkin`).
- Màu phim (`post.js`): tương phản tính quanh xám giữa theo mắt nhìn; trước đây quanh .5 tuyến tính nên vùng tối bị cắt về 0 và màu tối bị đẩy rực (áo tím trong bóng thành tím gắt).
- Máy quay (`native-film.js clear`): bụi thấp cũng được chừa khoảng 1,8 m, máy không đứng sát bụi (hết bụi lá tối che nửa khung cảnh 1 Plei Me).

## Đã xong (17/12 tối, chưa build)
- Chân trần: `kit-build.js bareLegGeometry` làm trơn và thu lưới quần mẫu về dáng chân theo xương (đùi, gối, bắp chân, cổ chân); bỏ ống tròn và `discard`.
- Giày: `footGeometry` hạ mu giày, thu ngang; shader trong `story.js` vẽ đế, quai mu, quai cổ chân, quai gót lên bàn chân; chân đất toàn màu da; ủng tô màu da thuộc.
- Xà cạp quay ra mặt trước ống chân, bắt đầu dưới gối.
- Cầm súng (`story.js rifleHold` + `armIK`): ngắm/bắn báng tì vai, nòng theo hướng nhìn; đứng/đi (cả `walk_carry`) thủ súng thấp; chạy xách chéo ngực; hai tay IK nắm báng cầm và ốp lót tay.

## Còn thô (việc tiếp theo)
- Kiểm thêm ánh sáng ngược nắng trong khe núi hẹp (vách khuất nắng khá tối).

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

## Chạy kiểm thử
- Muse: `cd MuseVideoStudio && for t in life life-war life-live3d-errors life-quality life-film life-war-sound life-model-steps life-forest life-places life-nations life-motion life-assets life-airdrop; do node --test test/$t.test.cjs; done`
- Live3D: `cd live3d && node --test tests/shape.test.mjs`
- Vẽ thử không màn hình (Linux): chạy Live3D bằng Electron trong `xvfb-run`, đưa timeline JSON và thư mục ra; ảnh khung ra dạng `0000001.jpg` kèm `events.json` (tiếng động theo giờ).
