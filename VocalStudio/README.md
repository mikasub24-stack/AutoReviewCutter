# Vocal Studio

Ứng dụng Windows x64 để hát trên beat, thu micro qua sound card và mix vocal tại máy. Dự án nằm trong `VocalStudio/`, nhánh `vocal-studio`, không sửa Chùa Việt Online.

## 1.6.1 · HÁT LIVE: cửa sổ Auto-Tune theo tone và theo giọng như V3
- Cửa sổ plugin mở từ PJ là một bản thứ hai của plugin. Trước đây bản này không nhận tiếng và không nhận Key dò được nên đứng im. Nay nó được cấp bản sao tiếng mic (tiếng ra bỏ đi) nên kim và đồng hồ chạy, và Key/Scale dò được hiện luôn trên cửa sổ Auto-Tune.
- Gửi lại tone sau khi nạp PJ và sau khi áp rack đã lưu, để Key cũ trong rack không đè Key của bài.
- Rack đã lưu được áp từng plugin một (trước đây gửi dồn, chỉ cấu hình cuối chắc chắn tới nơi).
- Chỉ thay đổi do người dùng làm trong cửa sổ mới được đẩy ngược vào PJ.
- NHẠC, VERB, PLATE, ECHO có đồng hồ mức riêng.

## 1.6.0 · Bàn làm việc: thêm, xóa, tắt/bật, kéo đổi thứ tự insert như Cubase
- Nút **Bàn làm việc: insert và mixer** (trang HÁT LIVE, khi PJ đang chạy) mở một cửa sổ riêng: danh sách 6 track (MIC, NHẠC, VERB, PLATE, ECHO, MASTER), insert của track đang chọn ở giữa, mixer dọc nằm dưới.
- Mỗi insert: nút tròn bật/tắt (bypass), **nhấp đúp hoặc nút Mở** để mở bảng plugin (luôn nổi trên cùng), mũi tên lên/xuống hoặc **kéo dòng** để đổi thứ tự, ✕ để xóa. Nút tròn ở đầu cột bật/tắt cả track.
- **Thêm plugin**: nút "+ Thêm plugin…" lấy từ danh sách plugin VST3 đã quét trong máy; chọn xong plugin được nạp ngay vào PJ đang chạy (tiến trình PJ làm, app không bị đứng) và tự mở bảng chỉnh.
- **Quét plugin trong máy** chạy ở một tiến trình riêng (`VocalStudio.exe --scan-plugins=…`), kết quả lưu ở `%APPDATA%\VocalStudio\Rack\plugins.xml`. Plugin nào sập lúc quét bị đưa vào danh sách đen và quét tiếp, không kéo app theo.
- **Rack của bạn được giữ**: sau mỗi thay đổi (thêm, xóa, tắt/bật, đổi thứ tự, chỉnh trong bảng plugin) app tự lưu vào `%APPDATA%\VocalStudio\Rack\<tên PJ>.rack.xml` và tự áp lại lên PJ ở lần nạp sau. Nút "Xóa rack đã lưu" đưa lần nạp sau về đúng file PJ gốc.
- Mixer: fader MIC (mức giọng) và NHẠC (mức beat) chỉnh được ngay, nối với hai thanh trượt của trang chính; mỗi track có đồng hồ mức. Ba đường FX dùng chung một đồng hồ vì PJ chỉ báo mức FX gộp.
- Giới hạn: tối đa 31 insert (20 của PJ + 11 thêm); ô VST2 cũ (ArtsAcousticReverb) bật/tắt, xóa, đổi thứ tự được nhưng không lưu trạng thái riêng; plugin thêm vào phải là VST3 hiệu ứng, độ trễ dưới 0,25 giây.

## 1.5.35 · Plugin sập khi mở bảng hoặc khi xử lý âm không còn làm PJ chết
- Log thật của 1.5.34: mở bảng FabFilter chỉ làm xám ô đó, nhưng mở bảng SuperTap (Waves) thì Waves sập 0,25 giây sau, **ngoài** vùng bảo vệ, và PJ chết.
- Hai chỗ chạy mã plugin còn hở đã được bọc: (1) vòng nhận thông điệp cửa sổ (vẽ, timer, chuột của bảng plugin); (2) `processBlock` trên luồng âm thanh. Plugin sập ở (1): cửa sổ bị ẩn và bỏ lại, nút ô đó xám. Plugin sập ở (2): bị bỏ qua từ đó, khối âm đi tiếp nguyên như lúc vào, PJ vẫn chạy.
- Luồng do chính plugin tự tạo (timer, vẽ) sập mà không bắt được thì luồng đó bị treo lại thay vì giết cả PJ.
- Nhật ký ghi rõ luồng nào sập (`thread=ui`, `audio`, hoặc `plug-in own thread`) và dòng `AUDIO FAULT`, `UI FAULT`, `slot N switched off`.
- **Bấm ô nào mở đúng bảng plugin đó**: bảng plugin không còn mở trong tiến trình PJ (nơi FabFilter, Waves, Antares cứ sập). App chính nạp một bản plugin thứ hai với đúng cấu hình đang chạy trong PJ, hiện cửa sổ như trong DAW, và chỉnh gì ở đó thì khoảng một phần tư giây sau khi ngừng chỉnh được áp ngược vào plugin đang phát tiếng. Ô VST2 hoặc ô không lấy được cấu hình thì mở bảng trong PJ như cũ.
- **Một plugin trục trặc không còn giết PJ**: ô VST2 (ArtsAcousticReverb chạy qua tiến trình 32 bit) chậm hoặc bận lúc mở cửa sổ thì chỉ mất vài khối vang, không còn ngắt PJ; plugin trả âm hỏng hoặc dừng trả lời thì bị bỏ qua, âm đi tiếp nguyên. Cửa sổ của ô VST2 32 bit và cửa sổ plugin mở ở app chính luôn nổi lên trên, không chìm xuống sau cửa sổ khác.
- Giới hạn: bản thứ hai chỉ để chỉnh nên không nhận âm thanh: bảng hiện đúng núm và đường cong nhưng đồng hồ/phổ tín hiệu có thể đứng yên. Chặn hậu quả ở dưới là lớp dự phòng.
- Đây là chặn hậu quả. Nguyên nhân plugin sập khi mở bảng nằm trong DLL của hãng; nếu plugin vẫn sập thì ô đó bị tắt chứ chưa mở được bảng.

## 1.5.34 · Hết trễ giọng, nút Mở Antares, mở bảng plugin không làm PJ chết
- HÁT LIVE: giọng không còn bị giữ lại để khớp với đường nhạc. Log thật cho thấy SoundShifter ở đường BEAT báo trễ 6946 mẫu (~157 ms) và PJ làm trễ cả giọng theo nó (máy báo ~196 ms). Nay giọng nghe ngay; chỉ đường nhạc nhanh hơn giọng mới bị làm trễ cho khớp.
- Thêm nút **Mở Antares** ngay dưới "Mở plugin HÁT LIVE" khi PJ đang chạy.
- Mở bảng chỉnh plugin: tạm dừng xử lý âm vài khối trong lúc cửa sổ plugin mở/đóng (không để plugin vừa xử lý vừa dựng giao diện), bọc lệnh mở trong khối bắt lỗi; nếu plugin vẫn tự sập thì PJ vẫn chạy, ô đó chuyển xám và log ghi `EDITOR FAULT`. Log thật lần trước: `0xC0000005 in Auto-Tune Pro.vst3+0x10A560 read of 0x10` khi mở bảng Auto-Tune.

## 1.5.33 · CLA-2A nhận đúng, giữ plugin khi đổi V3 ↔ HÁT LIVE
**CLA-2A (MIC 7):** 1.5.32 nạp 19/20. Nhật ký cho thấy plugin đã mang đúng cài đặt của project; hai bản chỉ khác tên preset «Start Me Up» (24 byte), làm lệch mọi byte phía sau nên phép so từng byte chỉ ra 67% và app báo «không nhận preset». Nay app so riêng phần cài đặt XML của Waves và bỏ qua tên preset: giống thì nhận, khác một thông số thì vẫn không nhận (đã thử trên đúng 3 file `slot16.*.bin` của máy; nhật ký có thêm `sameSettings=`).

**Không nạp lại mỗi lần:** đổi sang V3/V4 không đóng tiến trình plugin nữa mà giữ nguyên 20 plugin đã nạp; bấm HÁT LIVE lại là chạy ngay. Nếu tiến trình đã tắt hoặc đổi sound card/độ trễ thì app tự nạp lại như cũ. Chọn «Nạp project» mới thì bỏ bản đang giữ.

## 1.5.32 · 18/20 → 20/20 ô, có icon app
**Giao diện (1.5.32):** bỏ màu hồng (nút «Giọng thợ» đổi sang xanh dương đậm); nút có bóng và dải sáng nên nổi lên; thẻ trạng thái PJ có vạch màu bên trái (xanh ngọc = sẵn sàng, xanh dương = đang nạp, hổ phách = cần xem); 20 ô plugin hiện thành 20 thẻ nổi, mỗi thẻ có chấm màu và nhãn Đã nạp / Lỗi / Chưa thử, cuộn được. Mã ở `Source/StudioCards.h`, nút ở `StudioLook::drawButtonBackground`.

**Nạp project HÁT LIVE 2024 (1.5.32):** bản 1.5.31 nạp được 18/20 (Waves đều khớp project 99,6–100%). Hai ô còn lại: **CLA-2A** giữ nguyên trạng thái mặc định sau khi nạp (project dùng preset «Start Me Up» của Waves) nên nay app cho plugin chạy xong các thông điệp của nó (0,8 giây), kích hoạt plugin rồi nạp lại và đọc lại trạng thái; nếu vẫn không đổi thì ghi 3 file `HAT-LIVE-2024.slotNN.project/before/after.bin` cạnh file nhật ký để so sánh. **T-RackS CS** (VST2) trả lại đúng độ dài 5984 byte nhưng khác vài byte nên bị loại; nay nhận khi cùng độ dài và giống ít nhất 97% (nhật ký ghi số byte khác và vị trí), tránh nhận nhầm khi plugin bỏ qua dữ liệu vì nhật ký cũng ghi trạng thái ban đầu.
**Icon app:** micro và sóng âm trên nền xanh đen của app, gắn vào `VocalStudio.exe` (Explorer, thanh tác vụ, lối tắt), vào bộ cài và vào cửa sổ. Hộp công cụ `tools/SetExeIcon.cpp` ghi icon vào file exe khi dựng; bước kiểm tra trong workflow in màu điểm ảnh của icon trích từ exe.
**Tên hiển thị:** bỏ «2024» khỏi nút, tiêu đề cửa sổ và các thông báo («HÁT LIVE»). Tên file project đã lưu (`HAT-LIVE-2024.cpr`) và nhật ký giữ nguyên để project cũ vẫn dùng được; thông báo yêu cầu chọn đúng file vẫn ghi tên file «HÁT LIVE 2024.cpr».
**Chỉnh plugin:** nút «Mở plugin HÁT LIVE» (màn Hát) mở danh sách 20 ô, bấm ô nào mở bảng chỉnh của plugin đó; chỉ dùng được khi PJ đã bật (đủ 20/20).

## 1.5.31 · Nạp được plugin Waves của project HÁT LIVE 2024
**Nạp project HÁT LIVE 2024 (1.5.31):** bản 1.5.30 nạp được 10/20 ô; toàn bộ plugin Waves (RVerb, SuperTap, SoundShifter, NS1, RVox, CLA-2A, RDeEsser, C4, L2) bị từ chối vì hàm nạp preset VST3 "nghiêm" coi bước đồng bộ phụ của bộ điều khiển Waves là lỗi dù phần xử lý âm thanh đã nhận preset. Nay khi hàm nghiêm bị từ chối, app nạp trạng thái theo đường JUCE dùng cho DAW (bỏ qua mã lỗi phụ, vẫn đồng bộ bộ điều khiển) rồi **đọc lại trạng thái để kiểm tra**: chỉ nhận khi plugin trả đúng dữ liệu của project hoặc trạng thái đã đổi khỏi mặc định; nếu trạng thái không đổi thì vẫn để tắt để khỏi sai màu. T-RackS CS (VST2) nay ghi rõ lý do từng bước vào `HAT-LIVE-2024.trace.log` (lỗi LoadLibrary, mã plugin, trạng thái nạp) và thử thêm điểm vào `main` của VST2 đời cũ. Chưa kiểm thử được trong môi trường dựng (không có Waves/T-RackS thật): cần chạy thử trên máy có các plugin.

## 1.5.30 · Nạp project HÁT LIVE 2024 không sập cả project
**Nạp project HÁT LIVE 2024 (1.5.30):** mỗi plugin được nạp trong vùng bắt lỗi riêng; plugin sập (ví dụ 0xc0000005) chỉ làm hỏng đúng ô đó, không kéo cả project. Plugin lỗi giữa chừng không bị huỷ để WaveShell không bị gỡ/nạp lại. App ghi từng bước vào `%APPDATA%\VocalStudio\Presets\HAT-LIVE-2024.trace.log` (tên plugin, lý do từng ô lỗi, module gây sập) và hiện tóm tắt trong bảng PJ.

## Bản sửa đang kiểm thử · Màu giọng và Giọng thợ khi hát

- Màn hình Hát có phần **Màu giọng**, nghe ngay qua kiểm âm: **Trầm** (dưới 120 Hz, kéo âm để bớt ù), **Dày / ấm** (quanh 250 Hz, kéo lên thêm ấm và hơi dày), **Nổi** (rộng quanh 1,7 kHz, đẩy giọng lên trên nhạc), **Trong** (từ 6 kHz, có thêm bộ tạo âm cao cho mic tối), **Ngọt** (chỉ dịu vùng 2,5–5 kHz khi nó gắt lên, thêm độ mịn ở trên cao), **Mượt** (nén cho chữ to nhỏ đều) và **Giọng đôi** (hai lớp giọng lệch nhẹ hai bên cho giọng dày, rộng). Dùng chung cho V3 và V4, app nhớ trên máy. Bấm đúp một thanh để về 0, **Màu gốc** trả cả bảy thanh về 0.
- Tất cả ở 0 thì giọng giữ nguyên như trước. Khi chỉnh, app giữ âm lượng giọng trong tai nghe gần như cũ và tự dịu âm xì khi đẩy Nổi/Trong.
- **Giọng thợ · như video mẫu** chọn V4, đặt Màu giọng (Trầm −6, Dày +1,5, Nổi +9, Trong +8 dB, Ngọt 70%, Mượt 85%, Giọng đôi 55%) và vang V4 ướt hơn khi hát (vang dài 30%, đuôi 2,4 s, echo 6% · 280 ms). Các mức được chỉnh bằng cách cho bản thu giọng mộc qua đường V4, trộn trên beat thử, rồi so cân bằng dải tần, độ rộng stereo và độ đều âm lượng với hai clip mẫu.
- Cảm giác "đã qua xử lý" như clip mẫu phần lớn đến từ Auto-Tune. Nút này không đổi Antares: để bám nốt như clip mẫu, đặt Retune nhanh (khoảng 5–20 ms), Humanize thấp, Flex-Tune 0 trong Antares.
- Chỉ nằm trên đường kiểm âm. WAV vẫn là mic gốc. Chưa nghe thử trên máy thật.
## 1.5.14 · Live Level VST3 khi hát

- V3 và V4 đều dùng **VocalStudio Live Level** đi kèm bộ cài. Plugin cân chữ nhỏ và nốt mạnh, giảm ù trầm và dịu âm xì. Dòng trạng thái dưới nút Mic cho biết plugin đã nạp hay đang xử lý. Nếu thiếu plugin, ứng dụng dùng cùng bộ xử lý nội bộ.
- Giữ Mic bật để nghe qua tai nghe. Auto-Tune chạy riêng trước Live Level nếu đã sẵn sàng. Lúc đang dò tông vẫn có xử lý giọng, vang và echo.
- Chọn V4 để nghe phòng rộng và rõ khi ngân. V3 có ít vang hơn. Có thể đặt lại vang riêng từng kiểu trong phần chỉnh thêm. Giữ nguyên âm lượng đầu vào khi so sánh.
- Hiệu ứng chỉ nằm trên đường kiểm âm. Tệp WAV vẫn chứa mic gốc. Ứng dụng không nạp chuỗi hiệu ứng Studio vào chế độ Hát.

## 1.5.13 · Chọn V3 Live hoặc V4 Live

Trên màn hình Hát, chọn **V3 Live** hoặc **V4 Live**. Nút sáng là giọng đang nghe. Khi cài đè từ 1.5.12, app giữ V3 và các mức vang cũ. Những lần sau app mở lại giọng đã chọn.

V4 giữ nguyên đầu vào Auto-Tune, cân nhẹ âm lượng từng chữ, làm rõ nguyên âm, giảm độ gắt và mở rộng phần vang khi ngắt câu. Vang dài mặc định 26,5%, đuôi 2,05 giây, Echo 3,5%. Mỗi lựa chọn có phần vang riêng. Nút đặt lại chỉ tác động tới vang của giọng đang chọn. Cả hai dùng chung thiết bị, gain mic, âm lượng nhạc, kiểm âm và Auto-Tune. WAV vẫn thu giọng gốc.

## 1.5.12 · V3 Live

Khi bật mic, giọng đi qua một đường V3 duy nhất. Bộ xử lý tự cân âm lượng từng âm tiết, giảm hơi lấy vào kéo dài và làm rõ nguyên âm. Tùy chỉnh vang dài, đuôi và echo trực tiếp trên màn hình hát. Trong Vang V3, nút Đặt lại vang V3 đưa hiệu ứng phòng về mức ban đầu.

Bản này dùng phần nén, lọc xì và màu giọng tích hợp. App không tự nạp thêm FabFilter, không áp dụng EQ, lọc ồn, mức tổng hay vang từ phiên Studio cũ. Khi cài đè, app tạo phiên V3 riêng và giữ gain mic hợp lệ cùng trạng thái Antares Auto-Tune nhận diện được. Phần chỉnh tông và thiết bị nằm trong mục Micro, tông và Auto-Tune. Tắt Direct Out trên sound card để tránh nghe lẫn giọng mộc khi kiểm âm qua app.

Thư mục thu cho phép tìm WAV mic gốc. Ứng dụng không sửa WAV cũ. Khi hát trực tiếp, V3 không căn lại thời điểm từng chữ như trong bản hậu kỳ.

## Lịch sử phiên bản

## 1.5.11 · Chỉ dùng V3 Live khi hát

- Mở **Hát với YouTube**, bật mic để nghe V3 qua tai nghe. Nếu dùng kiểm âm qua app, tắt Direct Out trên sound card để tránh nghe lẫn giọng mộc.
- **Vang V3** cho phép chỉnh vang dài, đuôi, vang ngắn, echo, độ rộng và các thông số phòng. App nhớ riêng các mức này. **Đặt lại vang V3** chỉ khôi phục phần vang.
- Màu V3, nén, giảm xì và nâng giọng tự chạy kể cả khi phiên thu cũ lưu FX tắt. Các thay đổi của Studio không thay được màu giọng khi hát với YouTube. Antares, gain đầu vào và âm lượng tai nghe vẫn độc lập.
- Phiên Studio mới dùng V3. Các phiên thu cũ giữ bản mix đã lưu. WAV mic vẫn là bản gốc.

## 1.5.8 · V3 và chuyển tông khi hát live

- Trong **Hát với YouTube**, bấm **V3 · Giọng nổi** một lần để đặt EQ, nén, giảm xì, vang ngắn 8%, vang dài 15%, đuôi 1,4 giây, trễ trước vang 52 ms và echo 4%. Preset dùng bộ vang tích hợp, giữ gain mic, âm lượng nhạc và thiết lập Antares. Phiên cũ chỉ đổi hiệu ứng khi bạn chọn preset hoặc chỉnh thanh.
- **Màu V3** bắt đầu ở 80% sau khi chọn preset. Kéo về 60–70% để giữ thêm màu giọng gốc. 0% bỏ riêng phần tạo màu. **Nổi trên nhạc** so mức giọng với nhạc đã căn trễ. Ở 80%, giọng có thể tăng tối đa khoảng 5 dB. Nhạc không bị hạ. Khi không có nhạc, xuất giọng riêng sẽ không có phần nâng theo nhạc. WAV mic thu gốc vẫn giữ nguyên.
- **Tự theo chuyển tông trong bài** mặc định bật cùng chế độ tự dò. Ứng dụng nghe nhạc trước khi dịch cung, cộng mức dịch đúng một lần và gửi Key/Scale khi đủ bằng chứng qua nhiều lần đo. Khi nghi ngờ chuyển tông rõ, app có thể tạm nhả Auto-Tune rồi tự nối lại. Một hợp âm riêng lẻ chưa đủ để đổi. Tắt tùy chọn này nếu muốn khóa tông đầu. Thay đổi có thể trễ vài giây, đặc biệt khi đoạn đầu có ít nốt. Phải nạp và ghép Key/Scale với Antares, bật tự gửi và tắt kiểm âm ít trễ để nghe plugin.
- V3 xử lý trực tiếp sau plugin, không chỉnh nốt hoặc căn thời gian thủ công như khi hậu kỳ. Bản này không kèm plugin thương mại, bản thu hay dữ liệu cá nhân.

## 1.5.7 · Sáng vocal và không gian phòng

- **Sáng / Air** tăng độ thoáng của giọng chính; giảm phần nâng khi có âm xì. **Bớt đục** giảm trung trầm riêng, không giảm cả giọng.
- **Vang quyện** lọc bớt vùng đục ở tiếng vang, hạ vang trong câu hát rồi để đuôi hồi lại. **Rộng phòng** chỉ mở phần stereo của vang, không kéo giọng chính sang hai bên. **Độ xa** lùi nhẹ giọng trực tiếp và tăng tỷ lệ tiếng phòng.
- Cả năm thanh bắt đầu về 0 cho phiên cũ. Phiên không áp lại preset, không thay tone, beat, mic gốc hay mức vang đã lưu. Tất cả các thanh được lưu riêng trong phiên. Muốn nghe theo bảng cũ, trả các thanh mới về 0.

## 1.5.6 · Mix phòng thu khi hát

**Phòng thu** bật EQ cắt sẵn, cân câu, nén, giảm xì, vang ngắn/dài và echo. Nút **EQ cắt sẵn** nghe A/B mà không ghi đè EQ riêng. Lo-fi là một thanh riêng, bắt đầu ở 0 cho phiên mới. Nút **Vang Room / Studio mới** dùng Signalsmith Basics (hai đường wet riêng; bản cũ giữ cấu hình đã lưu). Phần tiếng mic trực tiếp tiếp tục nghe khi không dùng reverb.

**Tự nạp FX đã cài** chỉ tìm FabFilter Pro-C 2 / Pro-DS trong thư mục VST3 chuẩn. Tắt mic nghe và dừng thu/phát trước khi nạp. App dùng bộ xử lý có sẵn nếu không nạp được hoặc không xác minh đúng Threshold, kênh stereo và độ trễ 0 mẫu trên plugin. Không đóng gói FabFilter; chưa hỗ trợ quét mọi WaveShell hay chuyển toàn bộ chuỗi Cubase. EQ, vang và echo dùng xử lý trong app; preset không thay đổi Auto-Tune. Hai plugin ngoài là phiên chạy hiện tại, không tự nạp lại sau khởi động.

## 1.5.6 · Fix méo = gửi đúng tone

Trên màn hình hát, app dò tone từ nhạc, giữ kết quả đã đủ tin cậy cho bài YouTube đang hát và cộng mức nâng/hạ cung trước khi gửi Key/Scale. Khi tắt theo chuyển tông, ứng dụng giữ tông đầu. Trong quảng cáo, ứng dụng ngừng gửi tone. **Dò lại** bỏ tone đã giữ để phân tích lại; có thể chọn đúng Key/Scale bằng tay nếu cần. **Fix méo · Gửi tone** gửi lại tone đã xác nhận, không chỉnh Retune, Humanize, Flex-Tune hay Formant. Trong Studio phiên thu vẫn lưu tone và trạng thái plugin. Không tự khôi phục tham số đã thay trên bản cũ vì không có giá trị gốc đáng tin.

## 1.5.5 · Preset Phòng thu và tín hiệu FX

Preset **Phòng thu** bật hai lớp reverb và echo trên mic, không sửa Antares, EQ hay gain đầu vào. Đuôi reverb dài được làm dày hơn; mức trả hiệu ứng được nâng nhưng không đổi đường tiếng trực tiếp. Các thanh Vang ngắn/Vang dài/Echo khi kéo lên sẽ bỏ tắt FX. Dòng **Tín hiệu hiệu ứng** chỉ đo vang và echo từ engine, trước âm lượng kiểm âm và master; không phải mic peak hay phép đo ở thiết bị phần cứng.

## 1.5.4 · Hai lớp vang trộn đồng thời

**Vang ngắn** là một phòng nhỏ khoảng 0,44 giây cho thân giọng. **Vang dài** để ngân cuối câu; thanh **Đuôi vang dài** chỉnh riêng thời gian của lớp này. **Echo** vẫn là tiếng lặp riêng. Hai lớp vang chạy đồng thời trên vocal sau Auto-Tune, không thêm độ trễ vào giọng trực tiếp. Bản cũ giữ mức vang đã lưu ở Vang dài; Vang ngắn mặc định 0. Hai mức được lưu riêng trong phiên. Preset Vang ẩn / Vang rõ phối cả hai lớp mà không đổi Antares hay WAV mic gốc.

## 1.5.3 · FX ngay trên màn hình hát

Kéo **Vang**, **Đuôi vang**, **Echo**, **Màu ấm**, **Dịu gắt** và **Lọc ồn** ngay tại màn hình hát. Không cần nạp plugin để có các hiệu ứng này. Auto-Tune tiếp tục dùng riêng trên đường mic; beat và WAV micro gốc không bị chỉnh. Các giá trị dùng chung với FX khi xuất vocal, và được lưu trong phiên thu. Giọng tai nghe chỉ chỉnh mức nghe tại tai nghe, không đổi bản xuất.

Vang stereo thêm phản xạ sớm và lọc phần đuôi; Echo có lọc riêng để tiếng lặp không lấn lời. Đây là FX có sẵn của Vocal Studio, không đóng gói TDR, Kilohearts hay FabFilter. Giữ nguyên thông số Auto-Tune và các giá trị đã lưu khi cài đè. Để so nhanh, thử Vang rõ, sau đó kéo lượng vang/đuôi vang theo ý thích.

## 1.5.2 · Tách âm lượng giọng kiểm âm

Màn hình hát có **FX: BẬT/TẮT** để đổi thật (tách khỏi nút Mở menu FX) và **Vang rõ** để nghe được khác biệt. Vang rõ đặt reverb 34%/đuôi 1,8 giây và bật FX tích hợp, không đổi EQ, Auto-Tune hoặc echo. Đổi sang Vang ẩn để nghe nhẹ hơn. Thử bằng cách dừng nhạc, ngân một chữ rồi ngắt; Direct Out phần cứng nếu bật có thể che tiếng đã xử lý.

Khi hát với YouTube, dùng núm **Giọng tai nghe** ngay dưới nút Mic. Nó nâng/hạ riêng giọng nghe lại sau Auto-Tune, EQ và vang; không đổi âm lượng nhạc, gain micro, file WAV mộc hoặc bản xuất. Mặc định 0 dB, ghi nhớ trên máy. Thử +3 đến +6 dB rồi nghe tai nghe; nếu cả bản mix chạm limiter, hạ nhạc trước khi tăng tiếp. Chỉ số **Mic** vẫn là đầu vào, **Giọng kiểm âm sau FX** là mức trước master. Không thay đổi dự án hay cấp phép Antares.

## Bản sửa đang kiểm thử · chỉnh EQ riêng

**Hát 1 bài → Cân EQ**: lấy đề xuất từ bản thu mộc hoặc bấm **Chỉnh EQ tay**. Cột A hiện giá trị ban đầu; các thanh B chỉnh lọc ù, thân giọng 240 Hz, độ rõ 3,2 kHz, dịu gắt và giảm xì. Với núm dB: âm là cắt, dương là nâng. Kéo thanh để nghe B, bấm A để so, **Lưu B làm EQ riêng** mới ghi vào phiên và preset. Không tự đổi gain mic, Antares, compressor hay vang. B chỉnh tay không tự tính lại bù mức; cân nhắc khi nghe đối chiếu. Đóng cửa sổ bỏ bản nghe thử, không ghi đè bản đã lưu.

## Bản sửa đang kiểm thử · Ấm dày phòng thu

Trong **Vocal studio · Mượt giọng**, bấm **Bật Ấm dày phòng thu** rồi chỉnh **Màu ấm dày · nghe A/B**. Màu xử lý sau Auto-Tune, trước vang: nâng thân giọng, giảm vùng dễ nghe chua và thêm màu nhẹ ở trung trầm. Bật/tắt riêng, không thay EQ/Antares đã đặt. Preset thêm đuôi vang có lọc nhẹ: lùi khi đang hát và mở ra sau câu. Không tăng núm reverb/echo đang có, không chèn bản sao giọng hoặc tạo rung. Không thêm lookahead, không sửa WAV micro. Dự án cũ không có thiết lập này mặc định 0%; bản xuất có FX dùng cùng màu khi bật. Chất giọng thật và độ trễ trên UPod Pro vẫn cần thử A/B.

## Bản sửa đang kiểm thử · kiểm âm ít trễ

Ở màn hình hát: **Tắt micro** (chỉ tắt đường nghe), dừng thu nếu đang thu rồi chọn **Kiểm âm ít trễ (không nghe Auto-Tune)**. Bật micro và phát lại nhạc. Chế độ này giữ EQ, nén, giảm âm xì, vang và delay tích hợp nhưng bỏ VST3 khỏi đường nghe karaoke và bỏ đoạn bù trễ VST của beat. Không tự bật ở lần mở ứng dụng sau. Nó không tháo hoặc thay tham số plugin và không tắt tự dò/gửi Key/Scale đã ghép. Bỏ chọn để nghe Antares lại. Không sửa WAV gốc, không dời track cũ; xuất offline vẫn dùng thiết lập plugin như trước.

Dòng **Kiểm âm ~… ms** là phép tính từ độ trễ driver báo và độ trễ xử lý app biết, không thay cho đo loopback và không tính trễ Bluetooth. Dùng tai nghe có dây; khi nghe phần mềm, tắt Direct Out trên UPod để không nghe hai giọng. Nếu vẫn trễ, chọn Windows Audio/WASAPI + UPod Pro ở 48 kHz và thử buffer 128 hoặc 256 nếu driver có và không rè. Không tự ép buffer. Muốn nghe Auto-Tune lúc hát thì dùng chế độ thường, và thử chế độ Live/Low Latency trên bản Antares nếu plugin đó có. Chưa đo trên UPod thật.

## Bản sửa đang kiểm thử · kiểm âm mượt hơn

- Khi màn hình hát tự bỏ/lấy lại Auto-Tune theo tone bài, chuyển qua lại trong khoảng 25 ms. Đường giọng không qua Antares và nhạc dùng cùng độ trễ trong lúc tự chuyển. Không can thiệp Retune, Key/Scale hay màu giọng ở phần chuyển này. Gain đầu vào, gain bù, lượng echo và reverb thay đổi dần khi chỉnh, không nhảy mức ngay.
- Nút **Giữ chỉnh tay, bỏ hoàn tác cũ** không sửa tham số Antares; chỉ bỏ trạng thái cũ để có thể áp dụng Fix méo lại. **Lưu/Ctrl+S** chỉ báo thành công nếu thực sự ghi được dự án. Cảnh báo **MIC CLIP** giữ khoảng một giây sau lần quá tải gần nhất rồi tự tắt nếu tín hiệu an toàn.
- Không thay đổi WAV micro gốc, chuỗi xuất offline, hay preset đã lưu. Không phải sửa méo do gain phần cứng. Đã kiểm DSP bằng tín hiệu tổng hợp; vẫn cần nghe A/B trên Windows với UPod Pro và Antares có giấy phép trước khi coi là đã hết khựng trên máy thật.

## 1.5 · Fix méo Auto-Tune

Nút **Fix méo Auto-Tune** ngay màn hình hát mở bảng có **Áp dụng · Kéo nhẹ hơn**, **Hoàn tác Fix méo**, **Mở Antares** và báo cáo từng tham số. Đây là giảm kiểu kéo nốt quá gắt, không phải phục hồi clipping và không bảo đảm hết mọi méo. Dừng thu/phát/nghe bản thu trước khi áp dụng. Nạp Antares VST3 có giấy phép, ghép Key/Scale và chờ dò/chọn tone đúng trước. Khi nâng/hạ nhạc trong YouTube, Key/Scale theo tone đầu ra như trước; nếu dò nhầm Major/Minor hoặc bài chuyển giọng thì chọn tay/kiểm tra lại. Không tự bật plugin bạn đã bypass.

Tool gửi/đọc lại Key/Scale hiện tại, rồi chỉ chỉnh các tham số có tên và nhãn/đơn vị rõ: Retune Speed tối thiểu 35 ms (không tăng tốc nếu đã chậm hơn), Humanize tối thiểu 50%, Flex-Tune tối thiểu 20%, Formant On nếu có nhãn bật/tắt rõ. Đây là thiết lập khởi đầu để nghe thử, không phải preset chuẩn cho mọi giọng. Không đổi Input Type/quãng giọng, Transpose hay Formant Shift. Nếu không xác minh được Retune theo ms, không đổi nhóm tham số kéo giọng; tùy chọn không có thì giữ nguyên và ghi rõ trong báo cáo. Có thể mở Antares để chỉnh tay. Không đoán normalized value từ tên núm.

Nếu plugin không đọc lại đúng giá trị, trả về trạng thái trước khi chỉnh nhóm tham số. Hoàn tác chỉ giữ trong phiên hiện tại, không ghi đè nếu bạn đã đổi các tham số đó trong Antares; thay/nạp lại plugin hay dự án sẽ bỏ lịch sử hoàn tác. Trạng thái plugin đã áp dụng được lưu bằng cơ chế lưu dự án hiện có. Không sửa file thu. Chỉ một tuner realtime trên vocal; guard chặn chỉnh phô offline khi Antares hoạt động đã có, nhưng không thể tự phát hiện/loại Auto-Tune đã in vào một file nhập sẵn — dùng WAV micro gốc.

Mã nguồn tool nằm riêng trong `VocalStudio/` của repo hiện có và có ZIP Source độc lập trong release, không cần mở dự án game để chạy app. Cài Antares trên máy không tự nạp vào app: bấm **Chọn Antares VST3** một lần. Chưa kiểm chứng bản Antares có giấy phép trên máy người dùng; có kiểm thử VST3 fixture thật về ánh xạ đơn vị phi tuyến, readback, giữ tone, hoàn tác, guard và các đường thu/xuất trước đó.

## 1.4.1 · Sửa tầng khuếch tán reverb

Sửa hồi tiếp all-pass trong hai tầng khuếch tán: tầng này chỉ trải pha/đuôi vang, không tự tăng mức theo tần số. Bản trước dùng mẫu trễ thay cho đầu ra all-pass trong nhánh hồi tiếp nên có thể nhuộm màu/tăng mức vang ngoài ý muốn. Giữ núm Reverb/Delay, preset, EQ riêng và đường Antares; màu/mức reverb có thể thay đổi do sửa lỗi. Không thêm latency. Kiểm thử đáp ứng xung bảo toàn năng lượng, biên độ ổn định ở 73–8000 Hz tại 44,1/48/96 kHz và reset sạch đuôi, cùng các kiểm thử thu/xuất hiện có. Đây là sửa thuật toán, chưa thay thế nghe thử trên mic/phòng thật.

## 1.4 · Vocal studio và xuất riêng giọng có FX

Bấm **Vocal studio · Mượt giọng → Áp dụng preset Studio**. Preset giữ EQ riêng/input gain và thiết lập Antares, chọn compressor vừa, reverb nhẹ có pre-delay, delay nhỏ và bật ba bước mới chỉ trên vocal:

- **Cân câu nhỏ/to:** bộ cân mức chậm trước compressor; ở 100% giới hạn +4/−6 dB, ngừng nâng mức dưới ngưỡng detector −40 dBFS. Giúp câu nhỏ rõ hơn, không đổi nốt/quãng giọng; không phải bộ khử ồn và không sửa clip analog.
- **Dịu gắt động:** giảm có điều kiện dải quanh 3,5 kHz khi nổi lên, giữ vùng thấp. Khác với việc cắt tối toàn bộ giọng liên tục; giảm lượng nếu thấy mất độ rõ.
- **Vang né giọng:** hạ return reverb/delay khi hát, trả đuôi vang khi ngắt câu. Reverb/delay vẫn đặt sau Antares. Ba bước không thêm lookahead; độ trễ vẫn phụ thuộc driver/plugin.

Các thanh chỉnh độc lập từ 0–100%. **Bật/Tắt ba bước mới** dùng để so sánh chính ba bước; EQ, compressor, vang và Antares hiện tại vẫn giữ. Preset Studio có chỉnh compressor/vang nên đọc thông tin trước khi áp dụng. Dự án cũ mặc định ba lượng mới bằng 0; không tự đổi tiếng khi mở lại. Thiết lập được lưu trong dự án.

**Xuất WAV vocal có FX:** thu micro hoặc chọn một track vocal trong Studio, dừng thu, rồi xuất. Chức năng lấy WAV micro gốc (kể cả khi track đã qua chỉnh pitch), áp dụng EQ/dynamics/Antares/reverb/delay hiện tại, bù latency và giữ đuôi vang, lưu PCM WAV stereo 24-bit. Không có nhạc YouTube/track khác, không chịu mute/solo timeline, không sửa WAV gốc. Nếu muốn xuất mix với beat của bạn hoặc giữ bản pitch offline đang chọn, dùng Xuất WAV trong Studio như trước. Bài đổi key hoặc đã đổi thiết lập Antares trong lúc thu cần kiểm tra/chia đoạn trước khi render; xuất dùng trạng thái plugin hiện tại, không tái tạo lịch sử automation chưa được ghi. Có hủy và bảo vệ file nguồn/đích cũ.

Bản này cải thiện bộ xử lý và thêm đường xuất thành phẩm vocal để nghe đối chiếu. Chưa nghe thử giọng người dùng/UPod Pro/Antares có giấy phép; kiểm thử tín hiệu và phần mềm không chứng minh thành phẩm tương đương clip tham chiếu. Không tự sao chép chất giọng từ TikTok, không đảm bảo một preset tạo ngay chất lượng phát hành. Hát thử, nghe A/B và chỉnh theo mic, cách hát, phòng và bài cụ thể.

## 1.3 · Hát một bài → Cân EQ riêng

Màn hình hát có **Hát 1 bài → Cân EQ**. Mở bài YouTube như bình thường, vào bảng này và bấm **Thu bài để cân EQ**. Hát vài câu có cả trầm/cao/mạnh (nên từ 10 giây; có thể hát cả bài), rồi bấm **Dừng thu → Phân tích**. Bản micro gốc được giữ nguyên và đặt tên riêng, mute trong timeline để không phát lẫn. Có thể chọn một track vocal của chính bạn ở Studio rồi bấm **Phân tích vocal đang chọn**. Nếu track đã xử lý, phân tích/nghe A/B dùng WAV gốc theo lịch sử track.

Tool lấy tối đa 12 đoạn 5 giây trải đều bài, chỉ đo quanh các đoạn giọng rõ: gợi ý low-cut theo nốt thấp, low-shelf giảm ù/giữ độ dày, presence và làm dịu gắt, de-esser. Mức chỉnh được giới hạn nhẹ; không học một “EQ chuẩn phát hành”, không sao chép màu giọng ca sĩ, không tách được beat/phòng/DSP đã trộn sẵn. Cần WAV micro khô: UPod Pro **Mixing OFF**, **Mic with DSP OFF**, dùng tai nghe. Mẫu quá ngắn, ít giọng rõ, nhiễu không có giọng hoặc clip nhiều sẽ không tạo đề xuất. Bản thân giọng, nguyên âm, khoảng cách micro và phòng ảnh hưởng kết quả; nghe đối chiếu và đo lại khi điều kiện thay đổi.

Bấm **Nghe bản thu A/B** để phát riêng WAV micro gốc qua FX hiện tại; YouTube được tạm dừng và tiếng micro trực tiếp tạm bỏ khỏi đường nghe, không thay mute/solo của dự án. Bấm **A · EQ trước** / **B · EQ đề xuất** trong lúc nghe, hoặc hát lại qua micro để thử. Chỉ EQ/de-esser và gain bù mức ước tính thay đổi; compressor, vang, Antares và tone bài giữ nguyên. Bù mức tối đa ±3 dB giúp giảm thiên lệch vì bản B to hơn, không phải đo LUFS chuẩn. Nếu bật Bypass vocal FX, hãy tắt bypass để nghe tác dụng EQ.

**Lưu B làm EQ riêng** mới xác nhận B và lưu preset ở máy, đồng thời lưu EQ vào phiên. **Dùng EQ đã lưu** nạp cho phiên khác. Đóng bảng hoặc **Về EQ đang lưu** bỏ nghe thử chưa lưu. Autosave vẫn lưu EQ đã xác nhận, không biến một lần nghe B thành preset sau khi mở lại. Không sửa WAV, không tự đổi tone hoặc nâng nốt thấp lên cao; chỉnh cao độ vẫn thuộc Antares/công cụ pitch. Không phục hồi hoàn toàn clipping/overload analog. Đây là gợi ý ban đầu cần nghe thử, không cam kết âm thanh đạt chất lượng phát hành sau một lần hát.

## 1.2 · Mở YouTube, bấm nửa cung rồi hát

Màn hình mặc định có YouTube ngay trong tool. Dán link hoặc tìm tên bài, mở video karaoke, bật micro rồi hát. **−½ cung / +½ cung** đổi **một bán âm mỗi lần** (±1 semitone); giữ nguyên tốc độ, giới hạn ±12 bán âm. **Về tone gốc** trả về 0. Không bắt đo quãng giọng, nhập beat hay chọn vocal mẫu. Mức chuyển do bạn chọn bằng tai cho vừa giọng, không tự đoán quãng hát từ beat.

Nhạc trình duyệt được đưa riêng qua bộ đổi tone; micro đi qua vocal FX/Antares. Không cần cáp âm thanh ảo hoặc tiện ích Chrome. Chỉ nhạc YouTube mở **trong ứng dụng** được đổi tone; tab Chrome/Edge bên ngoài không đi qua tool. Trình duyệt Chromium đi kèm, có sandbox. Xem video cần mạng; YouTube có thể yêu cầu đồng ý cookie, đăng nhập hoặc xác minh. App không tải/tách stream, vượt xác minh hoặc loại quảng cáo. Nội dung cần DRM/codec không có trong CEF có thể không phát được.

**iCON UPod Pro:** USB 16-bit/48 kHz, plug-and-play; không bắt cài driver ASIO không có của hãng. Chọn Windows Audio/WASAPI, UPod Pro input/output, 48 kHz và ngõ micro trong **Sound card** lần đầu. Chọn buffer thấp ổn định mà thiết bị thật hỗ trợ. App lưu thiết bị và phiên Antares để mở lần sau. Trên phần cứng: **Mic with DSP OFF**, **Mixing OFF**; tắt **Direct Out/Direct Out+DSP** khi nghe FX bằng phần mềm để tránh hai tiếng. Không bật loopback Mixing. Những nút vật lý này app không điều khiển được. WAV 24-bit là định dạng lưu, không nâng độ phân giải ADC 16-bit của UPod.

**Vang ẩn** là preset reverb/delay nhẹ. Micro qua EQ/compressor/de-esser rồi Antares; reverb/delay đặt sau Antares để vang không làm rối bộ dò nốt. Có thanh Reverb/Delay và menu FX chi tiết; không bật DSP phần cứng cùng lúc nếu không muốn chồng vang. Cảnh báo MIC CLIP nhắc giảm gain vật lý; không thể phục hồi hoàn toàn giọng méo đã quá tải ở đầu vào.

**Tự dò tone → Antares** nghe nhạc gốc trước khi chuyển, chờ vài giây có nhiều nốt rõ và hai cửa sổ phân tích đồng ý; cộng mức ± bán âm rồi gửi Key/Scale cho VST3 đã ghép. Không cộng dồn tone qua mỗi lần bấm. Đổi video làm bỏ key cũ, quảng cáo tạm ngừng gửi; chờ dò lại hoặc tắt tự dò để chọn Key/Scale gốc bằng tay. Cập nhật tham số trực tiếp không dừng thiết bị âm thanh. Dò tone có thể nhầm Major/Minor tương đối hoặc không theo kịp bài chuyển giọng; luôn nghe đối chiếu. Chưa thử với Antares có giấy phép và UPod Pro thật của bạn. Nếu plugin không công khai/không xác nhận Key/Scale, app báo lỗi và giữ bypass để tránh kéo sai nốt. Antares và giấy phép phải có sẵn trên máy; app không kèm plugin thương mại.

**Thu giọng** lưu WAV micro gốc, không ghi nhạc YouTube hay hiệu ứng vào WAV này. **Studio nâng cao** giữ toàn bộ timeline/nhập beat/mix/xuất WAV và quy trình đo quãng giọng cũ là tùy chọn. Nhạc YouTube bị tạm dừng khi vào Studio.

## Quy trình thu trong Studio nâng cao

1. Cài driver chính hãng của sound card. Mở **Sound card**, chọn ASIO, sample rate 48 kHz và buffer 128 hoặc 256 samples nếu thiết bị hỗ trợ.
2. Chọn đúng input micro trong bảng bên phải. Chỉnh gain trên sound card để giọng lớn nhất thường quanh −12 đến −6 dBFS, không chạm CLIP.
3. **Nhập beat** hoặc kéo WAV/MP3/FLAC vào timeline. File được sao chép vào thư mục Audio của phiên.
4. Nếu dùng Direct Monitor trên sound card, giữ **Kiểm âm FX** tắt. Nếu muốn nghe vocal qua hiệu ứng, dùng tai nghe, tắt Direct Monitor rồi bật Kiểm âm FX.
5. Bấm **THU** hoặc R. Giọng gốc được lưu WAV mono 24-bit, hiệu ứng không ghi đè vào file gốc. Bấm Dừng để hoàn tất và kiểm tra bản thu.
6. V3 là mặc định khi hát. Dùng Vang V3 để chỉnh tiếng vang, đuôi và echo. Trong Studio, nút Đặt lại V3 áp dụng màu V3 cho phiên thu.
7. Dừng phát và **Xuất WAV** để render mix stereo 24-bit. Export bù độ trễ plugin và limiter, thêm tail hiệu ứng; file nguồn được giữ nguyên.

## Chỉnh sửa và VST3

- Space: phát/dừng. R: thu/dừng thu. Ctrl+S: lưu. Ctrl+Z / Ctrl+Shift+Z: hoàn tác/làm lại thao tác di chuyển/cắt clip.
- Kéo thân clip để dời vị trí, kéo mép để trim. Chỉnh clip khi dừng; gain/pan/mute/solo có thể chỉnh khi đang nghe.
- **Nạp VST3**: chọn file hoặc bundle `.vst3`. Slot hỗ trợ audio effect stereo, không nhận nhạc cụ MIDI. **Mở FX** mở giao diện plugin. Dừng phát/thu trước khi đổi plugin.
- Plugin được xử lý trên vocal bus, có bù trễ so với beat; trạng thái được lưu cùng dự án.

## 1.1 · Theo giọng tôi → đổi beat → Antares

### Đo quãng giọng của bạn

Mở **Vang / Tone / Chỉnh phô → Theo giọng tôi**. Bấm **Thu mẫu giọng 20 giây** và hát ngân từ thấp đến cao trong vùng bạn thấy thoải mái. Ứng dụng lấy WAV micro gốc, tạm bỏ qua beat, vang và Antares trong đường kiểm âm; không sửa trạng thái mute của dự án. Bấm Dừng được kết thúc sớm. Track mẫu đo được đặt tên riêng và mute mặc định để không phát lẫn vào bản nhạc, kể cả khi khôi phục sau gián đoạn; WAV vẫn giữ để bạn nghe đối chiếu. Mẫu phải có ít nhất 2 giây có giọng rõ và nhiều nốt cách nhau tối thiểu 4 bán âm; mẫu nhiễu/vỡ nhiều hoặc chỉ một nốt không đủ để đo quãng. Có thể chọn một track vocal của chính bạn và bấm **Dùng vocal tôi đã chọn**, hoặc tự đặt nốt thấp/cao rồi lưu. Hồ sơ chỉ lưu trên máy và trong dự án, không gửi lên mạng.

### Nâng/hạ bài theo quãng giọng, không theo nốt bass

Chọn **beat** và **vocal mẫu riêng/humming đúng giai điệu và tone gốc của bài (được hát khác quãng tám)**. Không dùng mẫu đo quãng ngẫu nhiên làm giai điệu bài; không dùng giọng ca sĩ khác làm hồ sơ giọng cá nhân. App so quãng giai điệu với vùng thoải mái và xét cả quãng tám khi hát. Ví dụ có thể đề xuất hạ beat 2 bán âm và hát thấp hơn bản mẫu 1 quãng tám; không cần hạ cả beat 14 bán âm gây đổi màu quá nhiều.

Bấm **Tính tone theo giọng tôi**, xem mức bán âm, quãng tám và vùng nốt sau chuyển. **Đổi beat theo đề xuất** giữ tempo và số mẫu, có thể đổi đồng thời các beat/stem chưa mute, mute vocal mẫu và giữ mọi WAV gốc. Nếu không tìm được phương án trong vùng đo, app báo chưa khớp; bạn có thể đo lại/chỉnh vùng thoải mái hoặc dùng chuyển tone bằng tay. Quãng giọng ước lượng phụ thuộc cách hát mẫu, không bảo đảm mọi nốt hoặc mọi ngày đều thoải mái. Hãy nghe thử trước khi thu.

Không suy ra đáng tin cậy quãng giai điệu hát chỉ từ một beat đa âm hoặc một nốt bạn nói. Vì vậy cần vocal mẫu/humming hoặc bạn tự chọn mức chuyển. Bài chuyển giọng vẫn cần kiểm tra/chia đoạn bằng tay.

### Gửi Key / Scale sang Antares VST3

Mở tab **Antares Key/Scale**, nạp bản Antares VST3 hợp pháp bạn đang dùng. Host thử bus stereo, mono→stereo và mono theo khả năng plugin; plugin mono được trộn vocal về mono và đưa lại ra hai loa, không yêu cầu phải có bản stereo riêng. App không kèm Auto-Tune hoặc giấy phép Antares. **Tự nhận diện** đọc nhãn tham số Key và Scale, ánh xạ đủ 12 nốt cùng Major/Natural Minor; không giả định nốt C là giá trị đầu, không chọn đại tham số hay thang âm khác. Key/Scale được đổi một lần khi transport dừng; không bắt buộc plugin cho vẽ automation liên tục nếu hai điều khiển vẫn được công khai và xác nhận đọc lại được. Khi nhận diện đủ, bật **Tự gửi sau dò / đổi tone bài**. Nhập beat mới, bấm dò beat, đổi tone beat hoặc áp dụng đề xuất theo giọng sẽ cập nhật Key/Scale đầu ra và đọc lại giá trị plugin để xác nhận. Nếu dò tone không rõ hoặc plugin không xác nhận được Key/Scale, app tạm bypass và không dùng lại tone bài trước. Tone mới xác nhận sẽ chỉ tự bật lại nếu bypass do cơ chế giữ này; bypass bạn tự chọn vẫn được giữ. Có thể dùng Key/Scale chọn tay và **Gửi Key/Scale**.

Nếu phiên bản plugin chỉ công khai tham số với nhãn khó nhận diện: chọn đúng tham số Key/Scale, mở Antares, lần lượt đặt C…B trong plugin và học mỗi Key, rồi đặt/học Major và Minor. Mapping được lưu bằng ID tham số và định danh/phiên bản plugin, không dựa vào index dễ thay đổi. Mapping thiếu, trùng giá trị, sai phiên bản hoặc không xác nhận được sẽ không được gửi. Khi plugin không công khai Key/Scale cho host, app báo rõ; không có cách automation chuẩn để cưỡng ép điều khiển một tham số bị ẩn.

Antares chạy **trực tiếp trên vocal bus/micro khi bật Kiểm âm FX**, với độ trễ do plugin và driver báo. Dò tone bài được thực hiện khi nhập/dò/chuyển bài và transport dừng; đây không phải bản sao giao thức riêng của Auto-Key, không đo Key liên tục trong lúc bạn đang hát. Chọn Input Type/Retune phù hợp trong giao diện Antares của bạn. Mã đã kiểm thử cầu nối trên VST3 fixture thật với thứ tự nốt/thang âm xáo trộn và kiểm tra đọc lại; chưa kiểm thử bản Antares có giấy phép trên máy bạn.

### Giảm méo / tránh chỉnh hai lần

Giữ formant khi đổi giọng dùng cao độ đo được của chính clip, thay vì luôn giả định giọng 180 Hz. Khi Antares đang hoạt động, app chặn chỉnh phô ngoại tuyến tích hợp để tránh hai bộ cùng kéo nốt. Dùng **Bypass plugin** để đối chiếu hoặc chuyển sang bộ tích hợp; host bỏ cả hiệu ứng và trễ plugin khi bypass. WAV micro gốc không bao giờ bị ghi Auto-Tune/vang đè lên. Sửa clip nhẹ vẫn là nội suy các đoạn chạm đỉnh ngắn; không thể tái tạo hoàn toàn âm đã mất do vỡ nặng hay overload analog. Giảm gain sound card nếu micro clip, nghe A/B và quay về bản gốc khi cần.

## Menu Vang / Tone / Chỉnh phô

Chọn một track, mở **Vang / Tone / Chỉnh phô** ở cột bên phải.

- **Vang / Vocal FX**: 16 núm gồm high-pass, warmth, presence, làm dịu gắt, compressor, de-esser, reverb mix/decay/pre-delay/damping/stereo width, delay mix/time/feedback. FX dùng khi nghe và xuất mix; file thu gốc không bị ghi hiệu ứng. Tail vang/echo khi xuất được tính theo thiết lập, tối đa 30 giây.
- **Dò tone / nốt**: vocal đơn có đường cao độ, nốt giữa và tần số; beat nhiều nhạc cụ có biểu đồ chroma và gợi ý giọng trưởng/thứ. Chuẩn tham chiếu A4 = 440 Hz. Điểm phù hợp là thước đo thuật toán, **không phải xác suất hoặc cam kết đúng 100%**. Có thể nhầm giọng tương đối (C major/A minor), bài chuyển giọng, bè hoặc bản thu nhiễu; hãy đối chiếu bằng tai và chọn lại tone nếu cần.
- **Nâng / hạ tone**: −12 đến +12 semitone và ±50 cent, giữ nguyên tempo, số mẫu và độ dài clip. Đây là thay đổi tương đối với bản đang chọn; không đổi tốc độ phát. Giữ formant giúp giảm đổi màu giọng khi nâng/hạ, nhưng mức chuyển lớn vẫn có thể có artefact.
- **Chỉnh phô giọng đơn**: bật ô này, chọn thang âm đầu ra hoặc Chromatic. Tự động ưu tiên tone từ beat chưa mute; nếu beat không rõ thì dùng gợi ý từ vocal. Khi độ phù hợp thấp, app yêu cầu chọn bằng tay. Mức chỉnh 60–80%, tốc độ 60–120 ms và vùng bỏ qua 10–20 cent thường giữ rung giọng tốt hơn; chỉnh mạnh/nhanh dễ nghe thành hiệu ứng.
- Nếu hạ/nâng cả beat và vocal, hãy xử lý beat trước. Chỉnh phô sẽ nhắm thang âm **đầu ra** sau bước nâng/hạ semitone. Fine cent áp dụng sau chỉnh phô để khớp nhạc không đúng A440.
- **Làm dịu clip nhẹ** thử nội suy các đoạn PCM chạm đỉnh ngắn (tối đa khoảng 4 ms). Nó không phục hồi hoàn toàn âm thanh đã mất, clip dài, overload analog hay méo do phòng/micro. Có thể tạo artefact; nghe đối chiếu và dùng **Về bản gốc** khi cần. Giảm gain vật lý vẫn là cách xử lý chính để tránh clip.

Phân tích, nâng/hạ tone và chỉnh phô chạy **sau thu**, trên worker khi dừng transport. Reverb/EQ/compressor/echo và VST3 vẫn dùng để kiểm âm lúc hát. Bấm **Áp dụng bản sao** tạo WAV 24-bit mới, thay clip đang chọn và giữ đường dẫn bản gốc trong dự án. **Về bản gốc** khôi phục audio gốc cả sau khi mở lại dự án. Nếu kết quả có peak vượt −0,18 dBFS, app giảm mức đồng đều để tránh clip khi ghi PCM; không tăng âm lượng tự động. Có nút hủy, bản đang dùng chỉ thay khi xử lý và ghi file thành công.

Giới hạn hiện tại: F0 khoảng 55–1000 Hz, chỉnh phô dành cho **một giọng rõ**, không phải bè hoặc toàn bộ beat. Xử lý tone dùng thêm RAM, giới hạn khoảng 256 MB audio giải mã mỗi clip. Đây là bộ công cụ thu/mix vocal cá nhân; chưa thay toàn bộ chức năng của Cubase.

## Lưu và an toàn dữ liệu

Phiên thu nằm trong Documents / Vocal Studio Sessions. Dự án `.vocalstudio` dùng đường dẫn tương đối tới audio, autosave khoảng 5 giây và ghi file thay thế theo kiểu tạm rồi đổi tên. Bản thu dùng FIFO và luồng ghi đĩa riêng. Khi buffer đầy, thiết bị mất kết nối hoặc số mẫu trên đĩa không đủ, app giữ bản `.partial.wav` và báo gián đoạn.

Ứng dụng tự mở lại phiên thu gần nhất. Nếu bị tắt đột ngột trong lúc thu, khi mở phiên có dấu khôi phục, ứng dụng tạo một WAV mới từ phần PCM đã ghi ra đĩa và giữ nguyên file gián đoạn. Phần âm thanh còn trong buffer tại thời điểm mất điện có thể không khôi phục được.

Không xóa file trong thư mục Audio chỉ vì bỏ clip khỏi timeline. Gỡ ứng dụng không xóa thư mục phiên thu trong Documents. Phiên bản hiện tại giới hạn 24 track và dùng audio trong RAM; dự án rất dài/nhiều track cần RAM tương ứng. VST3 chạy cùng tiến trình, vì vậy plugin lỗi có thể làm host lỗi.

## Chất lượng và kiểm chứng

- Nội bộ float; ghi gốc và xuất PCM WAV 24-bit. Chuyển sample rate ở bước nhập bằng resampler sinc 64 tap/2048 phase với lọc chống alias.
- Vocal chain: high-pass, shelf, presence EQ, compressor soft knee, de-esser tách dải, reverb/delay; limiter dự phòng có lookahead 1 ms, ceiling −1 dBFS. Đây là sample-peak limiter, không phải bộ đo LUFS/true-peak chuẩn phát sóng.
- Độ trễ hiển thị lấy từ driver cộng pipeline phần mềm; chất lượng và độ trễ thực tế cần kiểm tra với sound card/micro của bạn.
- Không kèm giọng hát thương mại hay plugin trả phí. Chế độ `--demo` dùng sóng tổng hợp có ghi nhãn kiểm thử.
- CI kiểm thử DSP, dò cao độ/tone, nâng/hạ giữ tempo, chỉnh phô, clip nhẹ và engine thật: WAV gốc, save/load dự án, export/cancel, khôi phục WAV có header chưa cập nhật, VST3 fixture có độ trễ 64 samples và trạng thái plugin. Không thay thế kiểm tra phần cứng thật.

## Build

Windows: Visual Studio 2022 C++ workload, CMake 3.24+, Windows SDK.

```powershell
cmake -S VocalStudio -B build/vocal -A x64 -DVOCAL_BUILD_TESTS=ON
cmake --build build/vocal --config Release --parallel 2
ctest --test-dir build/vocal -C Release --output-on-failure
```

CMake lấy JUCE và ASIO SDK ở commit cố định. Source ứng dụng AGPL-3.0-or-later; xem LICENSE.txt và THIRD_PARTY.md. Micro và bản thu lưu trên máy; trình duyệt YouTube kết nối tới YouTube như trình duyệt thông thường và không được cấp quyền micro/camera. CEF Windows x64 stable 156.0.15 được ghim version và checksum trong cmake/Browser.cmake.

## 1.5.1 · Kiểm âm Antares và lọc nền nhẹ

Màn hình hát hiện chữ **BẬT/TẮT** cho mic, FX, vang, echo, lọc ồn, tự dò tone và chế độ ít trễ. Auto-Tune có trạng thái riêng cho chưa nạp, bypass, chờ tone hoặc không nghe do chọn ít trễ. Bảng Mượt giọng cho thấy từng FX đang bật hay bị bypass chung; bảng EQ đánh dấu đang nghe A hay B.

Để vẫn nghe Antares, giữ kiểm âm thường. Chọn Live / Low Latency trong phiên bản Antares có hỗ trợ, tắt kiểm âm và dừng thu/phát rồi bấm **Cập nhật trễ Antares**. App đọc lại số mẫu trễ do plugin báo, không tự đổi Key/Scale hoặc tham số Antares. Chưa đo với UPod Pro và plugin thương mại của người dùng.

**Lọc ồn nhẹ** mặc định 0%, giảm nền mềm giữa các câu trước compressor/Auto-Tune và không thêm lookahead. Nó không tách người nói hoặc tiếng quạt trộn trong lúc hát. WAV gốc không bị sửa; bản xuất có FX dùng thiết lập lọc hiện tại. Bộ cài giữ cùng AppId và thư mục thiết lập, nên thoát app trước khi cài đè.
