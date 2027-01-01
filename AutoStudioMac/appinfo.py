# -*- coding: utf-8 -*-
"""Ten + phien ban chuong trinh o DUNG MOT CHO. Doi ten / len ban chi sua file nay (build.bat, README, tieu de cua so, thu muc du lieu... deu doc tu day)."""

import os, sys

NAME = "Auto Studio"
SLUG = "AutoStudio"                           # ten tep / thu muc / exe (khong dau cach)
TAGLINE = "Dịch · Lồng tiếng · Khớp hình"
SUBTITLE = "Giọng CapCut theo tệp SRT, chèn thẳng vào project, tự căn chỉnh video theo lời đọc"
VERSION = "2.6.51"
OLD_NAMES = ("CapCutTTS",)                    # ten cu: thu muc du lieu cu duoc chuyen sang ten moi lan dau chay
TRACK = "TTS_CapCut"                          # ten track audio trong CapCut (giu nguyen de project cu van nhan ra)
BAK_TAG = ".bak_autostudio_"                     # duoi ban sao luu draft_content.json
TMP_TAG = ".tmp_autostudio"
DATA_DIR = SLUG + "Data"                      # ~/AutoStudioData
CONTACT = ""                                  # cach lien he de mua / gia han key (vd "Zalo 09xx xxx xxx") - hien o tab Ban quyen; de trong = khong hien
PRICE_TEXT = ""                               # bang gia hien o tab Ban quyen (vd "Tháng 99.000đ · Năm 799.000đ · Vĩnh viễn 1.499.000đ"); de trong = khong hien
UPDATE_URL = "" if sys.platform == "darwin" else "https://pub-d42e62095b934ba6901a857b1b96e6f4.r2.dev/autostudio/update.json"     # tep update.json tren Cloudflare R2 (tu cap nhat). De trong = tat; nguoi dung van tu dat duoc trong tab 'Cap nhat phan mem'.
UPDATE_REQUIRE_SIG = True                     # update.json PHAI co chu ky Ed25519 cua tac gia (ky bang ky_update.py trong KeyTool) - khong co / sai chu ky thi app tu choi cap nhat

# Dang chay tu ma nguon (python app.py), tu PyInstaller (sys.frozen) hay tu ban bien dich Nuitka (__compiled__)? -> APP_DIR = thu muc chua chuong trinh
COMPILED = "__compiled__" in globals()
FROZEN = bool(getattr(sys, "frozen", False)) or COMPILED
if getattr(sys, "frozen", False):
    APP_DIR = os.path.dirname(os.path.abspath(sys.executable))
elif COMPILED:
    APP_DIR = os.path.dirname(os.path.abspath(sys.argv[0] or sys.executable))
else:
    APP_DIR = os.path.dirname(os.path.abspath(__file__))

def self_cmd(args=()):
    """Lenh chay lai CHINH chuong trinh nay (khoi dong lai, tien trinh con tai du lieu): exe canh nhau khi da dong goi, python app.py khi chay tu ma nguon."""
    if FROZEN:
        exe = os.path.join(APP_DIR, SLUG + (".exe" if os.name == "nt" else ""))
        if not os.path.isfile(exe):
            exe = os.path.abspath(sys.argv[0] or sys.executable)
        return [exe] + list(args)
    return [sys.executable, os.path.join(APP_DIR, "app.py")] + list(args)


# Lich su phien ban (moi nhat truoc). Hien trong hop thoai 'Có gì mới' va ghi vao README.
CHANGELOG = [
    ("2.6.51", [
        "Tải dữ liệu card đồ họa, cài giọng và tải model: thanh tiến trình hiện phần trăm và số MB; lúc giải nén hay đọc thử thì thanh chạy kèm thời gian đã trôi.",
        "Bật card lại không tải lại PyTorch nếu máy đã có bản chạy được card.",
    ]),
    ("2.6.50", [
        "«Nữ Bắc Ấm» và «Nữ Thuyết Minh» nằm sẵn trong danh sách giọng ở bản cài có kèm gói giọng: chọn là đọc, không cần thêm giọng clone.",
        "Giọng clone đã thêm từ cùng bản ghi ở 2.6.49 được ẩn đi (không xoá), để mỗi giọng chỉ hiện một lần.",
    ]),
    ("2.6.49", [
        "Giọng mới «Nữ Bắc Ấm» và «Nữ Thuyết Minh» (kiểu thuyết minh phim): ở «Trình đọc văn bản» bấm «Thêm giọng clone», chọn file mẫu của giọng là có cả hai; dùng được ở Lồng tiếng và Edit.",
        "Hai giọng mới đọc bằng card đồ họa như các giọng khác khi bật «⚡ Dùng card đồ họa»: NVIDIA đọc gộp nhiều đoạn cùng lúc, AMD / Intel chạy qua DirectML.",
        "SmartCut / Tự dựng: loại cả tấm bìa ghép nhiều ảnh có tiêu đề rất to.",
    ]),
    ("2.6.48", [
        "Giọng ★ clone / giọng VieNeu: đọc nhiều dòng thì tự chạy nhiều luồng cùng lúc (tab Tự động, Lồng tiếng SRT, Edit), số luồng theo CPU và RAM của máy.",
        "Nút «⚡ Dùng card đồ họa» ở tab «Trình đọc văn bản»: NVIDIA đọc gộp trên card, AMD / Intel chạy qua DirectML. App đọc thử trên chính máy đó, card nhanh hơn mới dùng.",
        "Đọc nhiều dòng mà bấm Dừng hoặc lỗi giữa chừng: chạy lại không phải đọc lại các đoạn đã xong.",
    ]),
    ("2.6.47", [
        "Trang Edit: đang phát vẫn kéo được thanh cuộn ngang dưới timeline, video không dừng; kéo thanh tua dưới trình phát thì phát tiếp từ chỗ thả.",
        "Xuất riêng âm thanh MP3 / AAC / WAV (chọn ở ô «Định dạng» trong hộp Xuất), kể cả khi chưa có video.",
        "Chỉ có âm thanh (chưa có video) vẫn bấm ▶ nghe được.",
    ]),
    ("2.6.46", [
        "Giao diện mới: màu xám than và xanh ngọc như tab Edit; ô chọn, ô số, ô nhập bo tròn nổi lên; viền hồng giữ nguyên. Màu bạn tự chọn ở tab Giao diện vẫn được giữ.",
        "Tạo video tự động: dùng được giọng VieNeu và giọng ★ clone; thêm nút «Nghe thử» (chọn giọng cũng nghe được ngay) và «Thêm giọng clone».",
        "Tạo video tự động: khung xem hiện việc đang làm (lấy sub, dịch, đọc tiếng, xuất video). Lấy sub bằng nhận giọng nói thì hiện theo từng đoạn đã xong.",
        "Giọng đọc ghi rõ «Nam · / Nữ ·» và có ô lọc Nam/Nữ riêng; tab Lồng tiếng có thêm nút «Thêm giọng clone».",
    ]),
    ("2.6.45", [
        "SmartCut / Tự dựng: loại cảnh chỉ có nền và chữ trên mọi màu nền (màu, chuyển màu, ảnh mờ), không chỉ nền đen / trắng; phụ đề trên cảnh phim vẫn giữ. Tự dựng kéo cảnh cho kín lời cũng không lấn sang đoạn bị loại, và không cảnh nào quá 4 giây (lời dài hơn thì chèn thêm cảnh khác).",
        "SmartCut / Tự dựng: sửa lỗi cắt theo nhịp lời chỉ có khoảng 1 phần 8 số câu được so với hình; giờ câu nào cũng được so để chọn cảnh khớp lời.",
        "Lồng tiếng: thêm hơn 150 giọng CapCut đọc tiếng Việt (tổng 180 giọng).",
        "Lồng tiếng: giọng ★ (clone) và giọng VieNeu (đọc trên máy, không cần mạng) chọn thẳng ở ô «Giọng», dùng cho cả lồng tiếng theo SRT và đọc văn bản.",
        "Lồng tiếng: chọn một giọng là nghe thử ngay; file nghe thử tự xóa khi đóng app.",
    ]),
    ("2.6.44", [
        "Ảnh khung hình, video xuất, phụ đề đặt tên ngắn theo bài thay vì theo giờ: bài n1, n2, n3… không lặp; ảnh trong bài là n1_01, n1_02…; ảnh khung nhớ thư mục lần trước.",
        "Edit: «Mẫu» — 12 mẫu dựng sẵn (mẹo hay, review, du lịch, tin nhanh, điện ảnh…): bấm là áp màu, chuyển cảnh, hiệu ứng, chữ mở đầu / kết thúc; lưu được mẫu của riêng bạn.",
        "Edit: HSL 8 màu và đường cong màu, khung xem và bản xuất giống nhau.",
        "Edit: «Dò nhịp nhạc» tự đánh mốc theo nhịp (mỗi nhịp, mỗi 2 hoặc 4 nhịp).",
        "Edit: xuất thêm ảnh GIF.",
        "Edit: chống rung thấy ngay ở khung xem (app tự tạo bản xem đã ổn định).",
        "Giọng mới «Chatterbox» (tiếng Anh, chạy trên máy): giọng gốc và bắt chước giọng ★ của bạn; lần đầu dùng tự tải mô hình khoảng 730 MB.",
    ]),
    ("2.6.43", [
        "Edit: «Phụ đề tự động» có ô «Ngôn ngữ người nói»: để «Tự nhận diện» hoặc chọn hẳn tiếng Việt, Anh, Trung, Nhật, Hàn… (nhớ lần chọn trước); làm xong báo đã nhận ra tiếng gì.",
    ]),
    ("2.6.42", [
        "Edit: kéo khung dòng thời gian xuống không còn bị nhảy lên; thêm bao nhiêu hàng cũng không đẩy khung, hàng video chính nằm cố định ở đáy như CapCut, các hàng khác cuộn phía sau.",
        "Edit: bỏ giới hạn 3 hàng cho các lớp đè nhau (tối đa 40 hàng mỗi loại).",
        "Edit: bỏ dòng chữ «Đưa vạch phát vào clip này để kéo / co giãn hình» trên khung xem.",
        "Edit: «Bố cục» › «Chụp riêng được hình video»: cửa sổ chụp giờ chỉ gồm đúng phần hình video, không kèm khung đen quanh hình, thanh tiêu đề và thanh phát (các nút vẫn nằm trong app).",
    ]),
    ("2.6.41", [
        "Edit: quét chọn nhiều đoạn video thì bảng bên phải hiện ra; chỉnh thu phóng, tốc độ, âm lượng, mờ dần, màu, bộ lọc, hiệu ứng… một lần là áp cho cả cụm (Ctrl+Z một lần trả lại cả).",
        "Edit: đoạn trên timeline bo góc nhẹ ở kẽ hở như CapCut.",
        "Edit: hình thu nhỏ trên timeline hiện nhanh hơn nhiều (đoạn đang xem nạp trước, hình tạm hiện ngay rồi thay bằng hình đúng), video 10 bit không còn trơn màu.",
        "Edit: «Bố cục» › «Chụp riêng được trình phát»: trình phát vẫn nằm đúng chỗ nhưng là một cửa sổ riêng, để Công cụ cắt của Windows chọn được riêng khung đó (bấm lại để tắt).",
    ]),
    ("2.6.40", [
        "Edit: ô hiệu ứng, chuyển cảnh, bộ lọc hiện người mẫu như CapCut (4 gương mặt do AI tạo, giấy phép CC0; rê chuột vào là chạy).",
        "Edit: bộ lọc có thêm thanh «Cường độ lọc»; chọn hiệu ứng / chuyển cảnh / bộ lọc là thanh cường độ, tốc độ, thời lượng hiện ngay bên phải.",
        "Tự dựng: đầu video và cứ khoảng 70 giây chèn một cảnh rõ mặt nhân vật chính; còn lại vẫn chọn cảnh đẹp khớp lời.",
        "Edit: dòng thời gian làm lại kiểu CapCut: hàng video cao hơn, đoạn bo góc, kề nhau có khe, đoạn đang chọn có tay nắm hai đầu.",
        "Edit: sóng âm kiểu CapCut (cột mảnh, chỗ to có đỉnh cam đỏ, vạch âm lượng); đoạn giọng đọc ghi câu đọc và tên giọng.",
        "Edit: phóng timeline mỗi nấc gấp đôi, phóng tối đa tới từng khung hình; giữ chuột kéo cột đầu hàng để cuộn các hàng.",
        "Bo góc các khung cho đồng bộ; nút Xuất là mũi tên chỉ lên.",
        "Edit: tách giọng / nhạc không còn giới hạn độ dài tệp 4 GB (video rất dài cần ổ đĩa còn trống nhiều, khoảng 1,3 GB mỗi giờ).",
        "Edit: khung hình chính (◆) có thêm độ mờ, xoay (ảnh, video chồng, chữ) và âm lượng (line nhạc / giọng, clip, video chồng).",
        "Edit: giữ chuột kéo để cuộn: hàng tab kho tư liệu kéo ngang; lưới bộ lọc / hiệu ứng, bảng thuộc tính, kho giọng, kho tư liệu, nhãn dán, bảng font kéo lên xuống (bấm vẫn chọn như cũ).",
        "Edit: tab «Làm mịn» có Trắng da, Hồng hào và nút làm đẹp nhanh; chỉ đổi vùng da; «Áp cho mọi clip».",
        "Edit: clip hàng Video «Xóa nền» được: chọn nền đen, nền mờ, màu hoặc ảnh; bấm lần nữa để dừng; có «Lấy lại nền gốc».",
        "Edit: bấm chỗ các lớp chồng nhau trên khung xem sẽ chọn lớp nhỏ hơn; bấm thêm lần nữa để chọn lớp nằm dưới.",
        "Edit: tách giọng / nhạc có nút dừng (bấm lại lần nữa), dừng giữa chừng không để lại tệp dở trên ổ đĩa.",
        "Giọng clone: file giọng mẫu được lọc ồn và bỏ khoảng lặng đầu trước khi lưu.",
        "Edit: «Bám theo vật» — chữ, nhãn dán, ảnh, video chồng và khung che mờ tự chạy theo vật bạn khoanh trên khung xem (kiểu CapCut).",
        "Edit: ảnh / video chồng có thanh «Xoay»; độ mờ kéo được về 0 %.",
        "Edit: nút 📷 (cạnh ô tỉ lệ khung) lưu khung hình đang xem thành ảnh PNG / JPG đủ độ phân giải, có chữ và lớp chồng.",
        "Edit: thanh phát và thanh giãn timeline thu mảnh lại như CapCut.",
        "Edit: ảnh / video chồng có «Hòa trộn»: Làm tối, Nhân, Cháy màu, Làm sáng, Màn hình, Né sáng, Phủ, Ánh sáng mềm / gắt, Khác biệt.",
        "Edit: giao diện làm theo CapCut / CatCut: nền xám tối, bộ biểu tượng mới, kho tư liệu là hàng tab ngang (biểu tượng trên, tên dưới), timeline gọn hơn.",
        "Edit: thanh công cụ timeline xếp «Cắt trái · Cắt đôi · Cắt phải» cạnh nhau.",
        "Edit: hàng «Dòng thời gian» chỉ hiện khi có từ 2 bản dựng; thêm bản mới ở nút «⋯» trên thanh công cụ.",
        "Edit: bảng chữ chia 3 mục «Cơ bản | Bong bóng | Hiệu ứng», bong bóng chọn bằng hình.",
        "Edit: trình phát: giờ bên trái, nút phát ở giữa, tỉ lệ khung bên phải.",
        "Edit: thanh kéo kiểu CapCut: núm trắng, ô số bấm vào để gõ, nhãn nằm trên thanh.",
        "Edit: chữ có ô Phông chữ và Cỡ chữ nằm ngay dưới Nội dung.",
        "Edit: tab «Đọc» là lưới giọng ô tròn như CapCut, nút «Chuyển thành giọng nói» ghim dưới.",
        "Edit: thêm 25 giọng Việt VieNeu đọc offline (cần cài gói giọng một lần như giọng ★).",
        "Edit: sửa lỗi bấm giọng CapCut / Microsoft trong lưới mà vẫn đọc bằng giọng cũ.",
        "Edit: nút «👁 Xem gốc»: giữ chuột để xem hình gốc, thả ra về hình đã chỉnh.",
        "Edit: tab Âm thanh của clip có «Chuẩn hóa độ lớn» (-14 LUFS), nghe ở bản xuất.",
        "Edit: tab Âm thanh của clip có nút «Tách giọng / nhạc».",
        "Edit: chữ có B / I / U, IN HOA / thường / Hoa đầu từ, Giãn chữ, Giãn dòng và Uốn cong (chữ cong).",
        "Edit: chữ trong khung xem giờ to đúng bằng chữ trong video xuất (trước đây khung xem to hơn khoảng 1,5 lần).",
        "Edit: bấm một giọng trong lưới là nghe thử ngay (bấm lại để dừng); câu mẫu được giữ lại để lần sau phát liền.",
        "Edit: thanh công cụ timeline kiểu CapCut chỉ còn biểu tượng: chọn (A), dao cắt (B), hoàn tác, cắt trái, cắt đôi, cắt phải, xóa, đánh dấu (M), cắt khung, lật, đóng băng, phụ đề, ghi âm, hút, thu phóng.",
        "Edit: tự cắt khoảng lặng và tiếng ờ, à: chuột phải vào clip hoặc tab Âm thanh; chữ và lớp đè chạy theo, Ctrl+Z hoàn tác.",
    ]),
    ("2.6.39", [
        "Edit: giao diện kiểu CapCut: thanh tab ngang có biểu tượng trên kho tư liệu (Tư liệu, Âm thanh, Văn bản, Nhãn dán, Hiệu ứng, Chuyển cảnh, Bộ lọc, Chú thích, Điều chỉnh, Phím tắt).",
        "Edit: Bộ lọc, Hiệu ứng, Chuyển cảnh có cột nhóm bên trái, ô tìm (gõ không dấu cũng được) và ★ Yêu thích (chuột phải vào ô).",
        "Edit: bảng thuộc tính của clip chia tab Video (Cơ bản | Mặt nạ), Âm thanh, Tốc độ, Điều chỉnh, Hiệu ứng như CapCut.",
        "Edit: Mặt nạ cho clip, ảnh và video chồng: Chia đôi, Dải phim, Hình tròn, Hình chữ nhật, Ngôi sao, Trái tim; vị trí, xoay, rộng cao, làm mờ viền, bo góc, đảo ngược.",
        "Edit: Keyframe (khung hình chính) cho clip, ảnh, video chồng và chữ: ◆ thêm điểm ở vạch phát, ◀ ▶ nhảy giữa các điểm.",
        "Edit: Đường cong tốc độ: 8 kiểu có sẵn (Dựng phim, Anh hùng, Đạn bắn...) và tự vẽ 6 điểm, ở tab Tốc độ.",
        "Edit: 👤 Xóa nền người cho ảnh và video chồng (mô hình U²-Net, chạy card nếu có), bấm «Bỏ» để lấy lại nền.",
        "Edit: 🎙 Ghi âm giọng: chọn micro, bấm Ghi / Dừng, giọng chèn vào vạch phát.",
        "Edit: chữ có Màu chữ, Tô viền, Phông nền, Rực sáng, Bóng (mỗi cái màu + cỡ), Xoay, Bong bóng chữ, Mẫu văn bản, Lưu làm cài đặt sẵn; nút ✕ xóa và ⟳ xoay ngay trên khung xem.",
        "Edit: kho giọng đọc dạng lưới: nhóm theo ngôn ngữ / nguồn, ô tìm, ★ yêu thích.",
        "Edit: chỉnh thời lượng hoạt ảnh vào / ra (nhanh / chậm).",
        "Edit: xuất phụ đề riêng ra SRT hoặc TXT; Điều chỉnh nhanh 12 kiểu (sáng hơn, tương phản, ấm, lạnh...).",
        "Thanh bên trái: nút thu gọn to hơn, hai mũi tên chạy theo hướng.",
    ]),
    ("2.6.38", [
        "Edit: 🎤 Tách giọng và nhạc (line âm thanh hoặc clip video) thành hai line riêng; máy có card thì chạy card, không có thì CPU, xử lý từng đoạn nhỏ cho nhẹ RAM. Mô hình Spleeter (giấy phép MIT).",
        "Edit: ô hoạt ảnh chữ có hình mẫu, rê chuột vào là chạy thử; mẫu do chính bộ xuất video tạo nên giống bản xuất.",
        "Edit: Tốc độ là một thanh kéo kiểu CapCut (bấm đúp về 1×); mọi thanh kéo phẳng, bỏ đầu nút.",
        "Edit: lưới kiểu chữ có ô «⊘» đầu tiên để bỏ kiểu; «Đen · nền trắng» thành ô Aa như các kiểu khác.",
        "Edit: hiệu ứng video có thêm thanh «Tốc độ hiệu ứng» (0,2× đến 3×); «Cường độ» đổi cả độ dày của tuyết, mưa, sao...",
        "Edit: mọi ô, thanh kéo, lựa chọn tự áp và tự lưu, bỏ nút «Lưu»; tạo dự án mới thì mọi lựa chọn về mặc định.",
        "Edit: bộ lọc, hiệu ứng video, chuyển cảnh thành lưới ô có hình mẫu như CapCut (rê chuột vào là chạy thử), ô đang dùng sáng lên.",
        "Edit: ⏪ Phát ngược clip (hình và tiếng), làm từng khúc nhỏ cho nhẹ RAM; tab «Đọc» có nút «＋ Thêm giọng clone ★».",
        "Thanh bên trái có nút « thu gọn chỉ còn biểu tượng (» để mở lại), app nhớ lựa chọn cho lần sau.",
        "Giữ mọi thay đổi của 2.6.37.",
    ]),
    ("2.6.37", [
        "Edit: 133 font chữ (thêm 84), có font Trung, Nhật, Hàn, Ả Rập, Thái; mọi font đều giấy phép tự do.",
        "Edit: danh sách giọng Microsoft lấy đầy đủ từ dịch vụ trên máy (lưu lại cho lần sau), không còn chỉ vài giọng cố định.",
        "Edit: thêm 5 kiểu chữ chạy: lật từng chữ, nhòe từng từ, tô màu chạy, chạy dọc lên, chạy dọc xuống (25 kiểu chạy từng chữ).",
        "Edit: công cụ clip kiểu CapCut: ✂ Cắt khung (tỷ lệ 9:16, 16:9, 1:1...), ❄ Đóng băng khung hình, ♪ Tách âm thanh, Giảm tiếng ồn, Ổn định hình.",
        "Edit: video chồng có «Xóa nền màu» (phông xanh lá / xanh dương); 🔔 kho 22 hiệu ứng âm thanh tự tạo; 🌐 Dịch phụ đề dùng nguồn dịch đã cài ở trang Dịch phụ đề.",
        "Giữ mọi thay đổi của 2.6.36.",
    ]),
    ("2.6.36", [
        "Edit: «Cao độ» là công tắc bật / tắt ngay dưới Tốc độ ở line giọng như CapCut (bật = đổi tốc độ thì cao độ đổi theo); thanh nửa cung đổi tên «Tông giọng». Bộ lọc, hiệu ứng giọng nằm ngay dưới Âm lượng.",
        "Edit: bảng chữ chia tab kiểu CapCut — «Văn bản» (ô sửa chữ trên cùng, kiểu chữ ngay dưới), «Hoạt ảnh» (ô bấm vào / lặp / ra, ô ⊘ để bỏ, bấm là chạy thử ngay), «Đọc» (chọn giọng rồi đọc).",
        "Edit: 20 hoạt ảnh chữ chạy từng chữ / từng từ (đánh máy, hiện từng chữ, nảy từng chữ, sóng chữ, đổi màu từng chữ, xóa từng chữ...) và chữ chạy ngang trái / phải; khung xem khớp bản xuất.",
        "Edit: nhập TXT (mỗi dòng thành một phụ đề nối tiếp từ vạch phát) cùng chỗ nhập SRT; «Tìm và thay» trong mọi phụ đề (Ctrl+F): tìm tiếp, thay, thay tất cả, hoàn tác được.",
        "Edit: danh sách bộ lọc / hiệu ứng / chuyển cảnh có ô «⊘ Bỏ» đầu tiên.",
        "Giữ mọi thay đổi của 2.6.35.",
    ]),
    ("2.6.35", [
        "Edit: 104 bộ lọc màu (đời thường, món ăn, phim, cổ điển, đêm, phong cảnh, đen trắng, phong cách); 54 hiệu ứng hình (rung, động đất, zoom chậm / giật nhịp, nhịp tim, lóe sáng, nhấp nháy, nhiễu sóng, VHS, tách màu RGB, gương, chia ô, tuyết rơi, mưa, đốm sáng, tim bay, pháo giấy, ánh sáng rò rỉ, sao lấp lánh...); 23 chuyển cảnh vào (phóng, thu, trượt, quét, xoay, rung, mờ, nháy sáng...). Chọn ở mục Hiệu ứng bên trái hoặc bảng thuộc tính; khung xem khớp bản xuất.",
        "Edit: 357 nhãn dán (thêm lời chúc & lễ, bán hàng, bình luận vui, hình màu).",
        "Edit: line giọng TTS có 13 bộ lọc giọng và 23 hiệu ứng giọng (sóc chuột, robot, vang, hang động, loa, điện thoại, radio cũ, lofi, dưới nước, quái vật...) cùng tốc độ, âm lượng, cao độ.",
        "Edit: bấm vào sub là mục «Chuyển văn bản thành giọng nói» hiện trên cùng; chọn 1 dòng đọc 1, quét chọn nhiều dòng đọc hết một lần.",
        "Nút bấm phẳng bo tròn, màu xám tối kiểu CapCut (bo góc nền phụ đề vẫn chỉnh bằng thanh riêng như cũ).",
        "Edit: sửa chữ ở ô bên phải là tự hiện trên khung xem và tự lưu.",
        "Giọng CapCut: không còn đọc «vi», «xi», «li», «mi», «di» thành số La Mã (chỉ đổi chữ gửi đi đọc, phụ đề giữ nguyên; VI, XI viết hoa vẫn là số La Mã).",
        "Edit: giao diện kiểu CapCut PC — thanh trên gọn (Tệp · Bố cục · ✨ Tự dựng · tên dòng thời gian · ⌨ · Xuất), thanh danh mục bên trái (Tư liệu · Âm thanh · Chữ · Nhãn · Hiệu ứng · Phím), nền đen xám, khung tách bằng viền mảnh.",
        "Edit: phím tắt tùy chỉnh — bảng «⌨ Phím tắt» xem và gán lại mọi phím theo thói quen dựng, đặt lại mặc định từng dòng hoặc tất cả; phím mới tự hiện trên mẹo nút, menu chuột phải và bảng tóm tắt. Thêm phím kiểu CapCut: Ctrl+B tách, Ctrl+E xuất, Ctrl+S lưu, Home về đầu.",
        "Edit: menu chuột phải trên timeline và khung xem (tách, cắt, lật, sao chép / dán, xóa, hoàn tác) kèm phím tắt đang gán.",
        "Edit: nhiều dòng thời gian trong một bản dựng — tạo, chuyển, đổi tên (bấm đúp), kéo thả sắp xếp, ghim, nhân bản, đóng nhanh các tab chưa ghim. Mỗi tab có vạch phát, mức phóng và Hoàn tác (Ctrl+Z) riêng; tab ẩn không giữ khung hình hay luồng phát. Tự lưu giữ đủ mọi tab.",
        "Phụ đề tự động: chạy GPU mặc định (card NVIDIA tự tải thư viện GPU một lần, không cần cài CUDA; large-v3 trên GPU), máy không có GPU / GPU lỗi tự chuyển CPU, thanh tiến trình ghi [GPU] / [CPU]. Phụ đề mới trùng giờ phụ đề cũ tự xếp lên rãnh trên, không đè / xóa phụ đề cũ. Mốc vào / ra căn sát theo sóng âm.",
        "Xuất video: bấm Xuất là thanh tiến độ hiện ngay; bấm Hủy phản hồi ngay («Đang hủy…»).",
        "Ảnh / video chồng: chuột phải → «Đưa lên trên phụ đề». Khung xem và bản xuất chồng lớp đúng một thứ tự.",
        "Xóa phụ đề / clip rồi thoát ngay: bản dựng tự lưu sau 0,4 giây nên mở lại không bị hiện lại.",
        "Tự kiểm tra bản cập nhật ngầm mỗi 3 giờ khi đang mở app (không cần khởi động lại); giải nén bản cập nhật xong thì kiểm tra tương thích hệ thống (đủ tệp, Windows 10/11 64-bit) trước khi chuyển.",
        "Windows: mọi tiến trình chạy nền (ffmpeg, PowerShell, nvidia-smi…) chạy ẩn, không bật cửa sổ đen.",
        "Edit: nhiều dự án — tab dự án trên cùng, «＋ Dự án mới» mở ngay cạnh, ✕ xóa dự án (hỏi lại; tệp chuyển vào edit_backups, lấy lại được). Thanh trên ghi «Đã tự lưu» kèm giờ.",
        "Edit: thư viện kiểu CatCut — cột biểu tượng dọc (Tư liệu · Âm thanh · Chữ · Nhãn · Hiệu ứng · Phím), lọc Tất cả / Video / Âm thanh / Lớp, lưới hình thu nhỏ.",
        "Chữ: 102 kiểu chữ (viền, bóng đổ, nền chữ, màu tương phản) và 35 hoạt ảnh chữ vào / lặp / ra mới (lật, nhòe, giãn chữ, rung, phát sáng, đổi màu…); thêm 29 font miễn phí có đủ dấu tiếng Việt (Pacifico, Lobster, Kanit, Bungee, Dancing Script, Playfair Display, Roboto, Inter…).",
        "Giọng đọc trong Edit: chọn thẳng 129 giọng CapCut và 242 giọng Microsoft (nhiều ngôn ngữ) cùng các giọng ★ clone, không phải đổi giọng ở tab Lồng tiếng.",
        "Máy không có card NVIDIA (CUDA): chế độ nhẹ — khung xem video 2K/4K đọc bản xem nhẹ 540p tạo ngầm (bản xuất vẫn dùng tệp gốc), ảnh 4K–16K giải mã nhỏ; máy RAM ≤ 6 GB giữ 12 bước Hoàn tác. Máy có CUDA giữ nguyên.",
    ]),
    ("2.6.34", [
        "Tự dựng: không còn bật hàng loạt cửa sổ đen (console) lúc «Xem kỹ cảnh» — các lệnh ffmpeg đọc khung hình chạy ẩn.",
        "Tự dựng: bị sập / bấm Dừng rồi chạy lại thì CHẠY TIẾP: dùng lại mọi phần đã nghe và phân tích (giọng, tiếng gốc từng video — kể cả nghe bằng mô hình khác, độ nét / cảnh, người, khuôn mặt, hình ảnh), chỉ làm phần còn thiếu. Sập sau khi đã phân tích xong thì chạy lại phần cuối vẫn bằng GPU (không chuyển CPU, không nghe lại).",
    ]),
    ("2.6.33", [
        "Nghe giọng nhanh hơn (dùng chung cho SmartCut và Tự dựng, chỉ phần nghe): trên GPU, tiếng gốc của video và bản dịch tiếng Anh được nghe theo lô 16 đoạn cùng lúc (faster-whisper BatchedInferencePipeline) thay vì từng đoạn, và bằng 'medium' nếu máy đã có (trước đây large-v3: video dài nghe hơn 30 phút). Lời review / giọng TTS vẫn nghe bằng mô hình đã chọn (large-v3), mốc cắt không đổi. Lô lỗi / hết bộ nhớ card thì tự giảm lô rồi nghe tuần tự như cũ.",
        "Tự dựng: zoom chuyển động là tùy chọn, mặc định «Không zoom» (không phải video nào cũng cần zoom). Chọn «Chỉ ở câu nhấn mạnh (nhẹ)» thì chỉ giật zoom nhẹ ở câu có số / dấu chấm than, mỗi cảnh tối đa một lần, cách nhau ít nhất 6 giây. «Vừa» và «Mạnh» vẫn như cũ.",
        "Tự dựng: khung mặc định là Ngang 16:9 (YouTube); vẫn chọn được Dọc 9:16 / Vuông.",
        "Tự dựng chạy bằng GPU: máy có card NVIDIA mà chưa có thư viện GPU (CUDA) thì tự tải ngay trong app (~1 GB, một lần, kèm large-v3 ~3 GB nếu chưa có) có thanh tiến trình trước khi phân tích, thay vì lặng lẽ nghe bằng CPU (lý do 2.6.31 báo còn hơn 1 giờ). Thanh tiến trình luôn ghi [GPU] hay [CPU: lý do]; nhật ký ghi tên card.",
        "Tự dựng: giọng TTS nghe bằng Whisper large-v3 trên GPU (mốc từng từ, cắt chính xác); tiếng gốc của video vẫn được nghe để ghép cảnh theo nghĩa (bằng medium nếu máy đã có, nhanh hơn). CPU chỉ là dự phòng khi GPU lỗi / chế độ an toàn, ghi rõ lý do. SmartCut không đổi.",
        "Tự dựng: giọng và video chọn trong hộp hiện ngay lên timeline, thư viện và khung xem lúc bấm chạy; nghe xong giọng là phụ đề lên hàng Chữ ngay, chọn xong cảnh thì các con trỏ đặt từng cảnh lên timeline.",
        "Tự dựng: tự chậm / nhanh cảnh trong khoảng 0,8–1,25× (trước đây 0,7–1,35×) cho nhìn tự nhiên; cảnh vẫn 2–4 giây theo nhịp lời đọc.",
    ]),
    ("2.6.32", [
        "Tự dựng: nút dừng dễ thấy. Lúc đang chạy, nút «✨ Tự dựng» thành «■ Dừng tự dựng» (đỏ) và thanh tiến trình có «■ Dừng». Dừng lúc đang phân tích: tắt hẳn phần tính (cả ffmpeg chạy ngầm), bản dựng giữ nguyên. Dừng lúc các con trỏ đang đặt: trả Edit về đúng bản trước khi bấm.",
        "Tự dựng / Edit: bản xuất MP4 phóng chậm, giật zoom và lia ngang đúng về phía chủ thể như khung xem, không còn bị lệch về góc trên trái.",
    ]),
    ("2.6.31", [
        "Tự dựng: phần phân tích nặng (nghe giọng, chọn cảnh, xem kỹ cảnh) chạy trong tiến trình riêng. Nếu phần đó bị sập (thư viện AI / card đồ hoạ), AutoStudio không bị đóng nữa mà tự chạy lại một lần ở chế độ an toàn (CPU, bỏ AI chấm hình).",
        "Tự dựng: ghi từng bước vào AutoStudioData\\tu_dung_log.txt (kèm vết lỗi nếu bị sập) để biết dừng ở bước nào.",
    ]),
    ("2.6.30", [
        "Edit: nút «✨ Tự dựng». Thêm giọng TTS và video gốc vào Edit rồi bấm: app nghe giọng, chọn cảnh khớp từng câu (SmartCut «Cắt theo lời review»), xếp cảnh nối liền đúng nhịp lời, thêm phụ đề, nhạc nền và hiệu ứng như một bản dựng thật. Tiếng video gốc tự tắt, không có tiếng chuyển cảnh.",
        "Tự dựng: cắt dọc từ video ngang thì canh theo người / vật đang chuyển động (hoặc khuôn mặt SmartCut đã tìm), hoặc chọn «Giữ nguyên hình trên nền mờ». Màu đồng bộ kiểu điện ảnh và cân sáng từng cảnh.",
        "Tự dựng: zoom chuyển động (phóng chậm vào / ra, giật zoom đầu cảnh và đúng lúc đọc câu có số / dấu chấm than, phóng về phía chủ thể, lia ngang), chớp trắng / chớp đen ở đầu câu mới, tự chậm lại cảnh hành động đẹp và nhanh lên cảnh đứng yên.",
        "Tự dựng: phụ đề ngắn kiểu Shorts tô sáng từng chữ đang đọc (không tràn mép khung dọc), nhạc nền nhỏ đi khi có giọng và to lên ở khoảng lặng, đổi cảnh lặp sát nhau và cảnh rung lắc (chấm thêm độ đẹp bằng AI hình ảnh nếu máy đã tải mô hình).",
        "Tự dựng: 7 con trỏ màu (Cảnh 1, Cảnh 2, Phụ đề, Giọng, Nhạc, Hiệu ứng, Tốc độ) cùng chạy trên timeline, con trỏ «Màu» và ô «Nhật ký dựng» trên khung xem; khoảng 5 giây, «Bỏ qua ▶▶» để xong ngay. Kết quả là bản dựng thường: sửa tay, Ctrl+Z về bản trước, Xuất MP4 như mọi khi.",
    ]),
    ("2.6.29", [
        "SmartCut: không còn lấy cảnh quảng cáo / mockup app điện thoại / infographic nền trắng (thẻ tiền tệ, chữ to trên nền trắng) làm cảnh phim. Dùng số liệu đã phân tích sẵn nên video cũ không phải quét lại; chạy lại SmartCut để dựng lại.",
        "SmartCut: cảnh ứng viên phải đạt điểm hình tối thiểu cao hơn (0,30 thay vì 0,20), bỏ bớt cảnh mờ / tối / cháy sáng để ưu tiên cảnh đẹp và khớp lời.",
    ]),
    ("2.6.28", [
        "Tạo video tự động: bấm Tiếp tục sau khi Gemini / ChatGPT đổi danh sách model thì dùng model đang hiện ở ô Model, không còn báo «Không chọn được model» vì model cũ lưu trong tác vụ dở dang.",
        "Edit: kéo hoặc thu phóng một clip Video trong khung xem thì áp cùng thu phóng và vị trí cho mọi clip Video (công tắc «Áp cho mọi clip» ở bảng thuộc tính, bật sẵn). Quét chọn một cụm clip rồi kéo trong khung xem thì chỉ áp cho cụm đó. Nút «Áp ngay» chép thu phóng và vị trí của clip đang chọn cho các clip còn lại; «Vừa khung» / «Lấp đầy khung» cũng áp cho cả nhóm. Ctrl+Z hoàn tác một lần cho cả nhóm.",
        "Font: thêm Barlow Italic và Barlow Bold Italic (chữ nghiêng, đủ dấu tiếng Việt).",
    ]),
    ("2.6.27", [
        "Vẽ 2D: thêm 12 hình có sẵn (Trái tim, Bong bóng thoại, Mây, Lục giác, Ngũ giác, Hình thoi, Dấu cộng, Tia chớp, Dấu tích, Vòng tròn, Trăng khuyết, Sao 6 cánh), tổng 22 hình.",
        "Tô màu chuyển cho hình: chọn «Màu thứ hai» và «Chuyển màu» (ngang, dọc, chéo, tròn) ở bảng thuộc tính.",
        "Vẽ tay: ＋ Lớp → «Vẽ tay bằng bút…», kéo chuột ngay trên khung xem. Chọn màu và độ dày nét ở thanh bút. Mỗi nét là một lớp riêng: kéo, co giãn, đổi màu / độ dày, đặt thời gian, Ctrl+Z bỏ từng nét. Nét tự được lọc điểm và làm mượt, xuất video nét sắc ở mọi độ phân giải.",
        "Sao chép / dán thuộc tính (Ctrl+Shift+C / V) mang theo cả màu chuyển.",
    ]),
    ("2.6.26", [
        "Edit nâng cao: thanh kéo nhỏ, bo tròn, bóng thay ô gõ số (độ sáng, tương phản, bão hòa, độ ấm, sắc độ, thu phóng, lệch, âm lượng, cao độ, mờ dần). Kéo là thấy ngay trên khung xem; bấm đúp thanh để đặt lại.",
        "Tốc độ clip: nút bấm kiểu CapCut 0.25× · 0.5× · 0.75× · 1× · 1.5× · 2× · 3× · 4×. Dòng âm thanh cũng có nút tốc độ 0.5×–2×, thanh âm lượng, cao độ và mờ dần vào / ra.",
        "Hiệu ứng hình cho clip: làm mờ, sắc nét, viền tối, nhiễu hạt, pixel, áp phích, xoay sắc độ; thêm 12 bộ lọc màu (Phim cũ, Nắng vàng, Hoàng hôn, Mát lạnh, Pastel, Tương phản cao, Kịch tính, Matte, Neon, Xanh rêu, Hồng phấn, Đen trắng cứng). Khung xem và file xuất dùng chung công thức.",
        "Chữ / phụ đề: nút «🔊 Đọc chữ này» và «🔊 Đọc tất cả phụ đề» đọc bằng giọng CapCut đang chọn hoặc giọng ★ clone, thêm clip giọng mới đúng vị trí chữ (không xóa giọng cũ). Đặt trước bộ lọc giọng, cao độ, âm lượng, tốc độ cho clip mới; clip nào cũng chỉnh tiếp được.",
        "Font: thêm Barlow Bold (đủ dấu tiếng Việt).",
    ]),
    ("2.6.18", [
        "Tab Tự động: giữ video nguồn đang chọn trên Windows để không xóa hoặc đổi tên nhầm. Bỏ video, chọn video khác hoặc thoát app để mở khóa.",
    ]),
    ("2.6.17", [
        "SmartCut: loại ảnh giao diện hoặc bảng chữ lớn chèn lên cảnh đang chuyển động; phụ đề thường ở mép dưới không tự động bị loại.",
        "SmartCut: ưu tiên cảnh khớp câu trước, rồi chọn theo chất lượng hình; tự làm mới phân tích cũ để áp dụng bộ lọc.",
    ]),
    ("2.6.16", [
        "Xuất video dài: sửa lỗi hình bị lệch dần so với tiếng và chữ về cuối video (mỗi đoạn hình bị làm tròn lên khoảng nửa khung hình khi ghép; đo thử 35 phút lệch 0,28 giây, nay còn dưới 1 khung). Tốc độ xuất và cách làm tiếng giữ nguyên.",
        "Lấy sub Jianying: thí nghiệm 2.6.15 cho thấy Jianying từ chối mã máy tự tạo (3512) và chấp nhận mã thật của máy, nên nay thử mã thật của Jianying trên máy TRƯỚC; máy không cài Jianying mới dùng mã tự tạo (khả năng cao bị từ chối, nên chọn CapCut hoặc Bilibili).",
    ]),
    ("2.6.15", [
        "BẢN THỬ — Lấy sub Jianying: thử mã máy TỰ TẠO theo khuôn mã thật (16 số, cố định cho mỗi máy) trước; nếu Jianying trả 3512 thì dùng mã thật của Jianying cài trên máy. Nhật ký ghi rõ mã nào được máy chủ chấp nhận. 3512 không còn dừng cả hàng đợi như 2.6.13.",
        "Lấy sub CapCut: gặp 3100 «task rate limit» hoặc HTTP 429 thì nghỉ (6, 10, 15, 25, 40, 60 giây) rồi hỏi lại đúng tác vụ đó, không tải lên lại; hỏi kết quả thưa hơn (2,5–6 giây) và cả tiến trình giữ khoảng cách tối thiểu.",
        "Lấy sub Bilibili: mất kết nối / hết giờ ở bước xin chỗ tải lên thì nghỉ 3, 6, 12 giây rồi thử lại; tải từng phần thử tối đa 3 lần; hỏi kết quả bị ngắt thì nghỉ rồi hỏi lại đúng tác vụ; «nhận dạng thất bại» được gửi lại đoạn đó một lần.",
        "Tạo video tự động: mở lại preset đã lưu giữ đúng kích cỡ logo, kiểu chữ, nền chữ, bo góc, viền chữ (trước đây bị ghi đè thành kiểu «Chữ thường» nền trắng chữ đen và cỡ logo mặc định).",
    ]),
    ("2.6.14", [
        "Tạo video tự động: lưu preset trong lúc đang xử lý, không đổi cấu hình và tiến trình của video đang chạy.",
        "Tạo video tự động: chọn 1–3 luồng lấy sub Bilibili, mặc định 2 và lưu theo preset.",
    ]),
    ("2.6.13", [
        "Lấy phụ đề: báo riêng Bilibili mất kết nối, Jianying 3512 và CapCut 3100; dừng gửi khi máy chủ từ chối, giữ các đoạn nhận dạng đã hoàn tất.",
        "Bilibili: chỉ thử thêm một lần ở bước xin chỗ tải lên khi mất kết nối, không tự gửi lại tác vụ nhận dạng.",
    ]),
    ("2.6.12", [
        "Edit: khôi phục phím Z / X phóng / thu timeline trong cửa sổ thường, không đổi tốc độ clip.",
        "Edit: ô Chữ mới và Nội dung trong Thuộc tính lớp dùng chữ nhỏ hơn, tự ngắt dòng và tự tăng chiều cao cho câu dài.",
    ]),
    ("2.6.11", [
        "Giọng đọc: thêm ô «Nghỉ nhẹ ở dấu phẩy (s)» (mặc định 0,15 giây, 0 = tắt). Câu dài được tách ở dấu phẩy / dấu câu, mỗi vế đọc riêng rồi nối bằng khoảng nghỉ nhẹ; vế quá ngắn không bị tách.",
        "Áp dụng cho Lồng tiếng SRT, Chữ → giọng, nghe thử, giọng ★ (clone) và tab Trình đọc văn bản.",
    ]),
    ("2.6.10", [
        "Edit xuất video: GPU đang bận (vd. SmartCut chạy cùng) thì chờ và thử lại đúng đoạn bị từ chối, không bỏ cả lần xuất sang CPU.",
        "Mỗi lần phải bỏ GPU đều ghi lý do vào SmartCutData\\edit_export_log.txt và báo rõ khi xuất xong.",
        "Tự dọn thư mục tạm .autoedit-* cũ do lần xuất bị tắt giữa chừng bỏ lại.",
    ]),
    ("2.6.9", [
        "Tự động: thông báo Xuất video xong hiện trên mọi tab, có nút Mở thư mục.",
    ]),
    ("2.6.8", [
        "Mọi tab: lăn chuột qua ô chọn đang đóng không làm đổi giá trị.",
        "Edit: kéo hai mép clip Video, Ctrl+C/Ctrl+V tại vạch phát, giữ mốc giọng và phụ đề.",
        "SmartCut: loại màn hình trình duyệt, nền đen chỉ có chữ và ảnh tĩnh; không dùng các cảnh này để bù.",
        "SmartCut: ưu tiên hình khớp lời khi có bằng chứng từ AI; báo thiếu cảnh sạch thay vì chèn màn hình.",
    ]),
    ("2.6.7", [
        "Tự động: chỉ OCR đoạn nghi thiếu mà SRT chưa phủ; không dừng dịch vì khác chữ.",
        "Cỡ chữ phụ đề lưu theo preset, Backspace xóa vùng che, hiện đường dẫn xuất và nút Báo cáo bù.",
        "Tự dọn project sau khi xuất (tắt mặc định) hoặc xóa thủ công; giữ video gốc, MP4 và báo cáo.",
    ]),
    ("2.6.6", [
        "Tab tự động: thêm nguồn Bilibili (Bijian), dùng luồng nhận dạng sẵn có.",
        "Khoanh vùng OCR bằng chuột trong khung xem, có thanh tua và lưu riêng theo preset.",
        "Tab tự động: Bù câu thiếu chỉ dò hình quanh các mốc nghi thiếu tiếng, không quét toàn video.",
        "Giữ nguyên SRT gốc; căn mốc câu bù theo tốc độ đã chọn. Tác vụ dừng có thể dùng lại SRT đã lưu.",
        "Phụ đề: ô Aa đen nền trắng cùng cỡ các kiểu khác, thêm thanh Dày viền chữ.",
    ]),
    ("2.6.5", [
        "Tạo video tự động: chọn độ phân giải, chất lượng, FPS, codec, GPU/CPU và số luồng xuất; lưu cùng preset.",
        "Đồng bộ nút và viền bo góc theo Giao diện; kéo phụ đề, logo và vùng che có vạch căn giữa.",
        "Chọn model AI, prompt dịch và kiểu phụ đề trong cùng tab; nền chữ hỗ trợ đệm hai mép hoặc chiều rộng cố định.",
    ]),
    ("2.6.4", [
        "Edit và Tạo video tự động: làm tiếng ở các dự án dài đọc đúng đoạn của bản trộn, không đọc lại từ đầu.",
        "Tự cân bằng tới 3 tác vụ tiếng khi GPU xuất hình, tăng tới 5 sau khi hình xong nếu CPU đủ nhân. Không thêm nút chỉnh.",
        "Mốc giọng, tốc độ, cao độ, phụ đề, cách tự căn và số tác vụ xuất hình không đổi; vẫn mã hóa AAC một lần.",
    ]),
    ("2.6.3", [
        "Windows: tab Tạo video tự động nối Lấy sub → Dịch → Tạo giọng → Tự căn vào Edit → Xuất MP4. Không mã hóa trung gian.",
        "Lưu riêng preset mỗi kênh: logo kéo chỉnh, vị trí phụ đề, nền bo góc và chiều rộng, vùng che mờ Edit bật/tắt riêng.",
        "Tên video xuất giữ tên gốc, thêm «đã xuất»; tự thêm số nếu trùng tên. Có thể xem/chỉnh Edit trước khi xuất hoặc chạy một nút.",
        "Viền hồng mảnh cho khung chính, giữ nguyên nút và dấu chọn clip.",
        "Giữ nguyên tab làm tay, SRT gốc và cách tự căn hiện có.",
    ]),
    ("2.6.2", [
        "Edit: chọn giọng, phụ đề hoặc lớp phủ trên timeline không làm nhảy vạch phát.",
        "Edit: phụ đề có kiểu Đen · nền trắng và thanh kéo Bo góc nền. Hiệu ứng dùng được cả lúc xem và lúc xuất.",
        "Edit: nút Lật cả video lật ngang cùng lúc toàn bộ các clip trên hàng Video, giữ nguyên chữ, logo và vùng che. F lật đoạn hoặc cụm video đang chọn.",
        "Lấy sub → Bù câu thiếu: giữ nguyên SRT gốc, chỉ thêm một SRT đã bù cạnh video. Báo cáo mới nằm trong thư mục Báo cáo bù phụ đề. Không tự dịch và không thay đổi tab Dịch phụ đề.",
    ]),
    ("2.6.0", [
        "Edit: bấm chọn clip Video không làm nhảy vạch phát. Tách, cắt đầu và cắt đuôi trên bản dựng dài không còn bị chặn ở 100 đoạn.",
        "Hút đoạn chính bật thì khép khoảng trống khi cắt/xóa; tắt thì giữ khoảng trống. Khi Liên kết bật, giọng, phụ đề và lớp phủ phía sau cùng dời theo hình lúc khép. Tự động gắn vẫn chỉ dùng để bám mốc khi kéo.",
        "Nút tím Tạo giọng → Tự căn → Edit dùng cách căn cũ trên timeline, không nối hay mã hóa video trung gian. Nút xanh giữ luồng TTS CapCut.",
    ]),
    ("2.5.98", [
        "Edit: bấm chọn clip Video không làm nhảy vạch phát; cắt được trên bản dựng dài quá 100 đoạn. Hút đoạn chính quyết định khép hay giữ khoảng trống; Liên kết bật thì khi khép, giọng, phụ đề và lớp phủ phía sau cùng dời.",
        "Lồng tiếng: nút tím Tạo giọng → Tự căn → Edit luôn tự căn hình theo lời ngay trên timeline. Không nối hoặc mã hóa video trước khi xuất.",
        "Bản sửa bố cục: tab Lấy sub ghim nút, thanh tiến độ và nhật ký ở đáy; tùy chọn bên trên cuộn được. Bilibili dừng gửi khi máy chủ từ chối, giữ các đoạn đã lưu.",
        "«Lấy sub Bilibili» và «Lấy sub Jianying / CapCut»: ô mới «Quét OCR chữ in trên hình ở các chỗ nghi sót» (mặc định BẬT, dùng cho video có sub cứng). Sau khi lấy sub bằng giọng nói, app chỉ OCR quanh các đoạn «có tiếng mà chưa có chữ» (không quét cả video, vùng chữ tự dò cho từng video): hình KHÔNG có chữ (tiếng động, cảnh đánh nhau, hiệu ứng) thì coi là không thiếu và bỏ khỏi danh sách nghi sót, kể cả đoạn dài; hình có chữ mà SRT chưa có thì bù vào tệp MỚI «… (đã bù).srt» (SRT giọng nói giữ nguyên). Báo cáo «….kiểm tra sub.txt» và hộp thoại kết quả chỉ đếm các đoạn còn nghi ngờ thật sự, kèm dòng ghi đã loại bao nhiêu đoạn tiếng động.",
        "Đoạn có tiếng mà chưa có chữ NGẮN dưới 1 giây (hơi thở, tiếng động ngắn) không còn bị báo là thiếu.",
        "An toàn: nếu OCR báo lỗi, hoặc không thấy chữ in sẵn trên hình / không dò được vùng chữ, app KHÔNG kết luận đoạn nào là tiếng động mà giữ nguyên danh sách nghi sót. OCR hỏng không làm mất SRT giọng nói. Video đã đổi tốc độ thì bỏ qua bước này (dùng tab «Quét hardsub (OCR)» với video đã đổi tốc độ).",
        "Chưa kiểm chứng OCR thật trên video Trung in sẵn: mới thử bằng video giả và OCR giả, nên thời gian chạy thật (nhất là cảnh có hiệu ứng lửa ở vùng chữ) chưa biết.",
    ]),
    ("2.5.97", [
        "«Quét hardsub (OCR)»: thêm ô «BÙ CÂU THIẾU vào SRT có sẵn cạnh video» (mặc định tắt). Dùng sau khi lấy sub bằng giọng nói (Bilibili / Jianying / CapCut): app đọc báo cáo «….kiểm tra sub.txt» nằm cạnh SRT, chỉ OCR chữ in sẵn trên hình quanh các mốc «có tiếng mà không có chữ» và quanh các khoảng trống SRT từ 3 giây (không quét cả video), rồi thêm các câu còn thiếu vào một SRT MỚI «… (đã bù).srt» kèm báo cáo «… - câu bù.txt». SRT gốc giữ nguyên từng chữ và từng dòng mốc; chỗ chữ trên hình khác với SRT chỉ được ĐÁNH DẤU để bạn kiểm tra, không tự ghi đè. Không thấy báo cáo thì quét cả video (chậm hơn).",
        "Chưa kiểm chứng trên video thật có chữ Trung in sẵn: mới thử bằng video giả và OCR giả, nên thời gian chạy và số câu bù được trên video dài vẫn chưa biết.",
    ]),
    ("2.5.96", [
        "«Lấy sub Bilibili»: LƯU TỪNG ĐOẠN ngay khi nhận dạng xong (thư mục asr_cache trong dữ liệu Auto Studio). Bị Bilibili chặn, bấm Dừng, mất mạng hay tắt app giữa chừng thì chạy lại CHỈ gửi các đoạn còn thiếu (nhật ký ghi «Đã có sẵn kết quả của N/M đoạn»); chạy xong trọn vẹn thì tự xóa kết quả tạm. Áp dụng cho cả tab Jianying / CapCut. Khóa theo video (đường dẫn + dung lượng + giờ sửa), máy chủ và vị trí đoạn nên đổi video / máy chủ không dùng nhầm.",
        "Bị Bilibili chặn (HTTP 412) thì nghỉ 1, 2, 4, 8, 15, 15, 15 phút (tổng khoảng 1 giờ) rồi hỏi lại, bấm Dừng là dừng ngay. Các luồng khác cùng nghỉ chung, không gửi thêm trong lúc đó. Thanh tiến độ hiện «⏸ Bilibili đang chặn — nghỉ … rồi hỏi lại kết quả», nhật ký ghi dòng tương ứng (trước đây không hiện nên tưởng bị treo).",
        "Hỏi kết quả thưa hơn: 6, 8, 10, 12 rồi 15 giây/lần (lệch ngẫu nhiên ±20%); khoảng cách tối thiểu giữa hai yêu cầu tới Bilibili tăng lên 1 giây. Chưa kiểm chứng việc này có giảm bị chặn trên máy chủ thật hay không.",
        "Tab Bilibili có ô «Số đoạn gửi cùng lúc» (1–3, mặc định 2; 1 là chậm mà ít bị chặn nhất).",
        "Ô «Dùng cookie đăng nhập Bilibili» nay mặc định TẮT (tài khoản hết lượt nhận dạng miễn phí sẽ báo lỗi code 1500809). Gặp 1500809 khi đang dùng cookie thì app tự bỏ cookie và làm lại đoạn đó không đăng nhập; không dùng cookie mà vẫn gặp thì báo rõ «HẾT LƯỢT nhận dạng miễn phí», không thử đi thử lại.",
    ]),
    ("2.5.95", [
        "«Lấy sub Bilibili»: thêm ô «Dùng cookie đăng nhập Bilibili của tab Tải video» (mặc định bật, dùng chung file cookie với tab Tải — đăng nhập Bilibili trên trình duyệt rồi bấm «Quét cookie» ở tab Tải, không phải dán lại). Ứng dụng Bijian chính thức luôn gửi kèm cookie đăng nhập nên Bilibili ít chặn hơn (HTTP 412). Cookie chỉ gửi tới member.bilibili.com (máy chủ Bijian), KHÔNG gửi lên kho tải âm thanh hay nơi nào khác, không ghi vào nhật ký. Nên dùng tài khoản phụ. Cookie hết hạn thì tự bỏ đi và chạy tiếp như chưa đăng nhập; không có cookie thì chạy y như bản trước. Chưa kiểm chứng trên máy chủ Bilibili thật: nếu vẫn bị chặn 412 thì đổi mạng (hotspot điện thoại) hoặc đợi.",
    ]),
    ("2.5.94", [
        "«Lấy sub Bilibili»: Bilibili chặn riêng bước lấy kết quả (HTTP 412, chống quét tự động) nếu hỏi dày. Nay hỏi thưa dần (4, 5, 6… tối đa 10 giây/lần). Bị chặn giữa chừng thì GIỮ mã tác vụ, nghỉ rồi chỉ hỏi lại kết quả — KHÔNG tải âm thanh lên lại (tác vụ vẫn còn bên Bilibili). Chưa tạo được tác vụ thì tải lại từ đầu như trước.",
    ]),
    ("2.5.93", [
        "«Lấy sub Bilibili»: sửa lỗi «xin tải lên» code -400 (请求错误) xuất hiện ở bản 2.5.92 sau khi Bilibili chặn tạm một lần: bỏ khai báo Content-Type sai khỏi các bộ tiêu đề; gặp mã lỗi kiểu -400 / -412 / -429 / -509 thì tự chờ 3, 6, 12 giây rồi thử lại với bộ tiêu đề khác. Nếu Bilibili vẫn chặn thì NGHỈ 1, 2, 4 phút rồi làm lại chính đoạn đó (hiện «nghỉ … giây» ở thanh tiến độ, bấm Dừng là dừng ngay) thay vì bỏ cả video — video dài nhiều giờ không còn dừng giữa chừng chỉ vì bị chặn vài phút.",
    ]),
    ("2.5.92", [
        "«Lấy sub Bilibili»: khi Bilibili trả HTTP 412 / 429 (chống quét tự động) ở bước lấy kết quả, app tự thử lại với thời gian chờ tăng dần, đổi bộ tiêu đề và giãn nhịp yêu cầu (tối đa 2 luồng). Nếu bị chặn hẳn thì báo rõ bước nào và gợi ý đợi vài phút / đổi mạng / bật tắt VPN.",
        "Xuất video đổi tốc độ (các tab lấy sub): khi phải nén lại hình bằng card đồ hoạ (tăng tốc hoặc chọn FPS), chia thành 3–6 lệnh chạy cùng lúc như xuất của Edit (theo «Tự động theo máy»), tiếng làm riêng rồi ghép lại không nén lại. Card chỉ cho 1 phiên hoặc lỗi thì tự quay về 1 lệnh. Giảm tốc mặc định (giữ nguyên hình) và máy không có card không đổi.",
    ]),
    ("2.5.91", [
        "Edit: có khoảng hở trên/dưới vùng clip và thước tách riêng. Kéo khung từ vùng trống hoặc Ctrl+bấm để chọn nhiều đoạn; Delete xóa một lần, Ctrl+Z khôi phục cả cụm.",
        "Edit: bảng Nhãn dán đóng sau khi chèn thành công. Kéo góc chữ/logo/nhãn dán bớt nhạy. Hai tay nắm ngang của chữ đổi bề rộng và xuống dòng mà không đổi cỡ chữ. Lồng tiếng → Edit hiện đúng tốc độ giọng đã áp; tốc độ video từ Lồng tiếng truyền vào Edit. Tự căn chỉ chạy khi chọn chế độ tự căn; không tạo file video trung gian.",
        "MỚI: tab «Lấy sub Bilibili» (máy chủ nhận dạng Bijian của Bilibili, tự nhận tiếng Trung / tiếng Anh). Có đủ ô đổi tốc độ video, xuất video theo tốc độ và FPS như tab Jianying / CapCut; không tự chuyển sang máy chủ khác. Tab nằm ngay dưới «Lấy sub Jianying / CapCut».",
        "«Lấy sub Jianying / CapCut» trở lại thành MỘT tab có ô chọn máy chủ (Jianying hoặc CapCut, không tự chuyển). Cài đặt của hai tab riêng ở bản trước được gộp lại khi mở lần đầu.",
        "Cửa sổ chính mở ở GIỮA vùng làm việc của màn hình, không còn bị lệch xuống làm tràn mép dưới.",
    ]),
    ("2.5.90", [
        "TTS → Edit: tinh chỉnh Ngọt ngào theo mẫu CapCut ở 1,20×. Nâng tông riêng của bộ lọc nhưng giữ nhịp câu; nút Đổi cao độ vẫn độc lập. Không tự căn hay nối lại video.",
    ]),
    ("2.5.89", [
        "Lồng tiếng → Tạo giọng → Edit: giữ tốc độ, cao độ, âm lượng và bộ lọc Ngọt ngào cục bộ. Đặt giọng theo mốc SRT; không tự căn, nối hay mã hóa lại video. Chèn CapCut không đổi.",
    ]),
    ("2.5.87", [
        "Lồng tiếng: nút MỚI «🗑 Xóa thư mục «… (Auto Studio)»» ở mục 3 (cạnh «Xóa cache giọng + log»). Quét thư mục kết quả, liệt kê các thư mục tạm sau «Tạo giọng, tự căn → Edit» kèm dung lượng rồi hỏi mới xóa. Không đụng tới video gốc, SRT, video đã xuất; thư mục có tệp nguồn của bản dựng bên trong thì bỏ qua; bản dựng đang mở trong Edit được đóng trước khi xóa.",
    ]),
    ("2.5.86", [
        "SmartCut: cắt «Theo nhịp lời» ở nhịp Chậm có ô «Xếp đúng thứ tự video đầu vào (x1 → xn)» (mặc định bật). Mỗi cảnh chỉ lấy trong đúng video đã xếp cho câu đó; hết đoạn thì hạ khoảng cách, thiếu nữa mới mượn video kề bên (dòng tổng kết ghi số cảnh phải mượn). Bỏ tích = như 2.5.85. Nhịp Nhanh / Vừa và kiểu chia đều không đổi.",
        "Lồng tiếng → «Tạo giọng, tự căn → Edit»: không còn mã hóa lại cả video («Video-da-can.mp4») sau khi tạo giọng nên mở bản dựng ngay. Bản dựng ghi các đoạn hình và tốc độ từng đoạn, hình chỉ mã hóa một lần khi bấm Xuất MP4.",
        "Edit: bấm chỗ trống trên các hàng timeline hoặc chỗ trống trên màn xem sẽ bỏ chọn lớp (khung chọn trên màn xem biến mất). Bấm thước thời gian vẫn giữ lớp đang chọn để cắt tại vạch phát.",
    ]),
    ("2.5.85", [
        "Edit: cụm Trình phát có nút Tách cửa sổ. Kéo cạnh hoặc góc để đổi cỡ, kéo thanh tiêu đề để sang màn hình khác; nút Gắn lại hoặc đóng cửa sổ đưa trình phát về Edit. Giữ mốc đang xem, phát/dừng và thanh tua. Vẫn kéo vách khi gắn trong Edit, giữ nguyên timeline và bộ xuất nhanh.",
    ]),
    ("2.5.84", [
        "Edit: hàng ảnh, chữ và lớp phủ nằm trên video chính; các hàng tiếng nằm dưới, sóng âm vẽ dạng cột xanh. Thước hiển thị phút:giây. Thu timeline tới 25% hoặc chọn «Thước → Nhìn rộng (25%)» để có khoảng trống sau bản dựng; «Vừa timeline» trở về chế độ xem vừa. Không đổi clip, tốc độ, vạch phát hay chất lượng xuất.",
    ]),
    ("2.5.83", [
        "MỚI (Lồng tiếng CapCut): ô «Video gốc → Tốc độ» nhập được rồi (0,10 – 4,00, gõ số hoặc bấm ↑ ↓ như bảng CapCut). 1,00 = không đụng tới video. Khác 1,00: «Chèn vào project đã chọn» ĐẶT thẳng tốc độ lên các clip video chính trong project (CapCut hiện đúng «0.80x», tệp nguồn không đổi), chữ / nhãn dán / hiệu ứng / lớp che đi theo hình; «Tự căn → Edit video» đặt tốc độ lên clip trong Edit (nếu phải làm chậm thêm chỗ giọng dài thì tốc độ đã nằm trong hình mới). Mốc SRT GIỮ NGUYÊN: SRT lấy sau khi đã chỉnh tốc độ video (tab Lấy sub / Dịch phụ đề) vốn đã theo video mới, nên chỉ cần nhập đúng tốc độ đó ở đây là giọng đọc và phụ đề khớp hình. Chèn lại nhiều lần không làm chậm thêm (đặt giá trị tuyệt đối, không nhân dồn). Project luôn có bản sao lưu cạnh tệp nội dung (…bak_autostudio_…). Tốc độ này chỉ áp ở hai cách làm trên; «Tạo project mới» và «Chỉ xuất file audio» bỏ qua.",
        "MỚI (Edit): KÉO CLIP TRÊN TIMELINE để đổi chỗ — bấm giữ clip ở hàng Video rồi kéo sang trái / phải, clip đổi chỗ khi tâm của nó qua giữa clip bên cạnh (kéo xa thì vượt nhiều clip một lần). Cả lần kéo là MỘT bước Hoàn tác; kéo ra rồi thả về chỗ cũ thì không để lại bước nào. Bị khóa khi đang xuất và khi hàng Video đang khóa. Chuột phải → «Đưa clip trước / sau» vẫn dùng được. Chữ / nhãn dán / tiếng đọc giữ nguyên mốc thời gian, không đi theo clip.",
        "MỚI (Edit → Xuất MP4): xuất song song TỰ ĐỘNG từ ×3 đến ×6 lệnh: card NVIDIA dưới 16 luồng ×3, 16 luồng ×4, 24 luồng ×5, từ 32 luồng ×6; Intel / AMD ×3. Ô «Lệnh xuất song song» trong hộp Xuất video: Tự động hoặc tự chọn ×3 / ×4 / ×5 / ×6 (bỏ ×2). Nhãn dán GIF / APNG / có hiệu ứng (vào, lặp, ra) và video chồng KHÔNG lấy tiếng không còn làm tụt về 1 lệnh — nhiều bao nhiêu nhãn động cũng vẫn chạy song song; khoảng nào bắt đầu muộn thì tua thẳng tới đúng chỗ thay vì đọc từ đầu. Video từ 1 phút trở lên mới chia (mỗi khoảng ≥ 20 giây). Mỗi khoảng dùng ĐÚNG thông số chất lượng đã chọn (Được đề xuất / Cao nhất / Tùy chỉnh, H.264 / HEVC, mọi bộ mã hóa) rồi ghép không nén lại; card chỉ cho ít phiên mã hóa cùng lúc thì tool tự giảm; lỗi bất kỳ thì tự quay về xuất 1 lệnh. Vẫn dùng 2 bước khi có video chồng CÓ tiếng hoặc phần đuôi kéo dài quá video.",
    ]),
    ("2.5.81", [
        "MỚI (Edit): tốc độ riêng cho TỪNG clip hình (0,1× – 4×) — ô «Tốc độ ×» ở bảng thuộc tính khi chọn clip trên hàng Video. Tiếng của clip đổi nhịp theo mà giữ nguyên cao độ. Xem trước, cắt / tách, timeline, tiếng nghe thử và xuất MP4 (một lệnh, theo khoảng song song, theo cụm clip) đều tính theo tốc độ clip; thanh clip ghi «1,25×» khi khác 1.",
        "SỬA (Edit → «Tự căn audio»): nhanh như Tự căn chỉnh cũ bên CapCut, không dựng lại video nữa. Trước đây tính xong còn phải nén lại cả video thành một tệp mới (video 11 giờ chờ rất lâu). Nay chỉ tính điểm cắt rồi ghi các đoạn kèm tốc độ vào bản dựng (vài giây); đoạn nào cần co / giãn thì đặt tốc độ clip, các đoạn nối liền nhau, hình khớp với giọng như trước. Muốn căn lại thì Hoàn tác (Ctrl+Z) rồi căn lại. Chưa đo trên video 11 giờ thật của bạn: mới thử bằng ffmpeg thật trên video ngắn (khớp từng khung theo bảng tốc độ).",
        "MỚI (Edit): KHÓA CHỈNH SỬA KHI ĐANG XUẤT. Từ lúc bấm Xuất đến khi xong hoặc bấm «Dừng xuất», bản dựng bị khóa: kéo clip / lớp trên timeline, kéo hoặc đổi cỡ trong khung xem, cắt (S/Q/W), xóa, lật, đưa clip trước / sau, thêm chữ / ảnh / nhãn dán / âm thanh / SRT, Hoàn tác / Làm lại, ô thuộc tính, thanh Độ mờ, ẩn / khóa / tắt tiếng hàng, đổi khung hình / FPS, hộp Âm lượng — đều không sửa được (hiện câu «🔒 Đang xuất video — bản dựng bị khóa…»). Chỉ XEM và TUA vẫn dùng được: bấm / kéo trên timeline lúc này chỉ dời vạch phát, nên kéo nhầm cũng không làm hỏng bản dựng. Xuất xong tự mở khóa. (Bản xuất vốn đã dựng từ ảnh chụp bản dựng lúc bấm Xuất; khóa chỉ để bản dựng bạn thấy luôn khớp với video đang xuất.)",
        "MỚI (Edit): nút «Lật ngang» (soi gương) cạnh các nút cắt, phím F: lật clip đang chọn hoặc clip dưới vạch phát, lật cả khi xem trước và khi xuất. Bấm lần nữa để bỏ lật; Ctrl+Z hoàn tác được.",
        "SỬA (Edit → xem video dài 11 giờ vẫn giật): (1) khi phát chỉ dời vạch phát và đồng hồ, không vẽ lại cả timeline hàng chục nghìn thanh mỗi nhịp (trước ~80 ms × 22 lần / giây); (2) hình xem lấy từ MỘT luồng ffmpeg đọc liên tục thay vì gọi ffmpeg riêng cho từng khung (mỗi lần ~60 ms với video 1 giờ, tệp 11 giờ còn lâu hơn), tự mở sẵn clip kế tiếp 2 giây trước khi tới nên chuyển clip không khựng; tua / kéo thì mở lại luồng, luồng lỗi thì quay về cách cũ. Đo trên video 1 giờ: khung đầu 50–80 ms, sau đó đủ 24 khung / giây. CHƯA thử trên video 11 giờ thật và cửa sổ Edit thật.",
        "Giao diện: thanh phát dưới khung xem tròn, bóng như ống thủy tinh, màu xanh nước biển → hồng; thanh zoom timeline, thanh âm lượng trong hộp «Âm lượng» và mọi thanh cuộn dọc (thư viện dựng, bảng thuộc tính, danh sách font, kho nhãn dán, các trang công cụ) cũng bo tròn. Thanh tiến trình xuất giữ nguyên màu ngọc → xanh → tím, thêm vệt sáng chạy ngang để thấy đang chạy liên tục (tắt khi chưa có % hoặc đã 100%).",
        "MỚI (Edit → Xuất MP4): ô «Lệnh xuất song song» trong hộp Xuất video: Tự động theo máy / 2 – 6 lệnh. Tự động chia theo máy có card NVIDIA: 4 nhân ×2, 8 nhân ×3, 16 nhân ×4, 24 luồng trở lên ×5 (trước đây cố định ×3). Muốn chạy hơn 3 lệnh thì tool thử THẬT xem card mở được mấy phiên NVENC cùng lúc rồi lấy số đó; nếu card từ chối giữa chừng thì tự giảm số lệnh và chạy tiếp (trước đây quay về xuất một lệnh, chậm hơn nhiều). Mỗi lần xuất ghi tốc độ từng lệnh và thời gian vào SmartCutData\\edit_export_log.txt để biết nút thắt là CPU, card hay ổ đĩa. CHƯA thử trên card NVENC thật: kiểm tra ở đây chỉ bằng giả lập card chỉ cho 2 phiên.",
        "SỬA (SmartCut → Cắt theo lời review): lấy lại bản cắt theo nhịp lời mới — mỗi cảnh luôn dài 2–4 giây, tìm hình theo từng cụm lời; nhịp «Nhanh» hay ~2,3 giây, «Vừa» ~2,9, «Chậm» ~3,6. TRẦN CỨNG 4 giây / sàn 2 giây cho mọi kiểu cắt, kể cả kiểu «Đều theo thời lượng» (ô «Mỗi cảnh tối đa» chỉ còn 2–4, giá trị 5 giây đã lưu tự về 4): không cảnh nào tới 5 giây. Đổi kiểu cắt hoặc nhịp cắt thì tool bắt phân tích lại. Có 14 test cho phần này (900 ca giọng đọc ngẫu nhiên, không cảnh nào ngoài 2–4 giây).",
    ]),
    ("2.5.80", [
        "MỚI (Dịch phụ đề): nút «📋 Copy TẤT CẢ chỗ còn sót» ở khung «Đoạn chưa dịch» — copy MỘT LẦN mọi dòng chưa dịch xong dù nằm rải rác ở nhiều đoạn xa nhau (kèm prompt nếu bạn tích «Kèm prompt», kèm mốc giờ nếu tích «Kèm số thứ tự + mốc giờ»). Số dòng giữ nguyên số gốc nên dán bản dịch về («Dán bản dịch từ clipboard») vẫn khớp đúng từng dòng. Nhiều hơn «Số câu mỗi lần dịch» thì tool báo; web không nhận hết thì dán phần đã trả về trước rồi bấm Copy TẤT CẢ lần nữa để lấy phần còn lại.",
        "SỬA (Dịch phụ đề → «AI Web Translate»): đọc kết quả từ trang chat chắc hơn. Trước đây chỗ khối code bị đọc nhân đôi, và nếu trang chia dòng khác lạ (mỗi dòng một thẻ, dòng dính liền…) thì tool chỉ nhận được vài dòng hoặc không nhận gì dù AI đã trả lời xong. Nay đọc theo ba cách rồi lấy cách thấy nhiều dòng dịch nhất; nhận ra câu trả lời mới cả khi cuộc trò chuyện dài (trang tự bỏ bớt tin cũ nên số khối không tăng); không còn chờ mãi chỉ vì một nút nào đó trên trang có chữ «Dừng» / «Stop» không liên quan.",
        "Dịch phụ đề → AI Web: chờ hơn 25 giây mà chưa nhận được chữ nào thì ghi vào Nhật ký lý do (trang có mấy khối trả lời, đọc được bao nhiêu ký tự, có đang viết không, có lỗi đọc trang không) và chụp ảnh + lưu mã trang vào thư mục SubVoiceData\\debug để kiểm tra. CHƯA xác nhận được nguyên nhân thật của trường hợp «ChatGPT trả lời rồi mà tool không nhận» trên máy bạn: nếu còn gặp, gửi dòng Nhật ký này và file trong thư mục debug.",
    ]),
    ("2.5.79", [
        "SỬA (Edit → Xuất MP4): KHÔNG CÒN GIỚI HẠN số clip hình. Trước đây bản dựng hơn 100 clip (SmartCut hay ra vài trăm cảnh) báo «Tối đa 100 clip hình và 32 lớp tiếng». Nay tự chia thành các cụm khoảng 30 clip, xuất từng cụm (card đồ họa NVENC / Quick Sync / AMF chạy 2–3 cụm cùng lúc) rồi ghép lại không nén lại hình; tiếng làm riêng từng cụm rồi mã hóa AAC một lần. Bản dựng có video chồng / ảnh động / GIF thì ghép clip thành một tệp trung gian chất lượng cao trước rồi xuất một lệnh như cũ (chậm hơn một chút, đủ mọi lớp). Số lớp tiếng cũng không giới hạn (tự trộn sẵn giọng). Thanh tiến độ ghi «đoạn x/y».",
        "SỬA (SmartCut → Cắt theo lời review): trả nhịp cắt về như bản 2.5.64 — «Nhanh» cảnh 0,8–3,2 giây, hay ~1,8 giây (nhiều cảnh ngắn, cắt đúng chỗ ngắt hơi); «Vừa» 1,2–4 giây; «Chậm» 2–4 giây. Bản 2.5.65 ép mọi cảnh 2–4 giây làm cảnh dài hơn, ít cảnh hơn. Vẫn giữ trần 4 giây: không cảnh nào tới 5 giây. Lựa chọn «Nhịp cắt» đã lưu ở 2.5.65–2.5.78 tự đổi sang nhãn mới. Lần chạy đầu sau khi lên bản này tool có thể hỏi phân tích lại video vì độ dài cửa sổ cảnh đổi.",
        "Edit → ô nhập chữ («Chữ mới», «Tự căn audio», «Âm gốc») nay RỘNG, nền tối theo giao diện app và LUÔN nằm giữa cửa sổ app (không còn hộp nhỏ trôi ra góc màn hình); Enter = OK, Esc = hủy, nhập số sai thì báo ngay trong hộp. Các cửa sổ nhỏ khác của Edit (Khung hình và FPS, Nhạc nền, Âm lượng) cũng mở giữa app.",
        "Edit → chữ thêm mới mặc định là chữ NGUYÊN («Chữ thường»: trắng, không viền, không bóng, không nền); muốn viền / bóng / nền thì chọn kiểu ở bảng thuộc tính.",
        "Edit → chọn font kiểu CapCut: bấm thẳng vào ô «Font chữ» (không còn mũi tên) là hiện danh sách có ô tìm (gõ không dấu cũng tìm được), thẻ lọc Tất cả / Đi kèm / Máy tính, mỗi font hiện bằng chính kiểu chữ của nó, dấu ✓ ở font đang dùng; bấm font nào chọn font đó và áp ngay.",
        "Edit → «Độ mờ» của lớp (chữ / ảnh / video chồng) và của lớp che mờ là THANH KÉO: kéo là thấy ngay trên khung xem, một lần kéo = một bước Ctrl+Z (khỏi gõ số %).",
        "Edit → khung chọn chữ / ảnh trên khung xem kiểu CapCut: viền trắng mảnh + nút tròn ở 4 góc (kéo góc nào cũng đổi cỡ chữ / kích thước quanh tâm); dễ chụp màn hình.",
        "Edit → timeline thoáng như CapCut: lớp chồng nhau tự xếp thành HÀNG RIÊNG cao ~24 px (cả hàng Chữ và Che mờ, không còn thanh mỏng 7 px dính sát), thanh có khe thở trên / dưới, đường viền giữa các clip là khe tối mảnh thay vì vạch sáng, thu nhỏ hết cỡ thì clip hẹp liền thành một dải đặc (không còn sọc dày). Hàng con đủ cao cũng hiện tên / chữ.",
        "Edit → nút «✕ Xóa bản dựng» (cũng có trong menu Tệp → «Bản dựng mới»): bỏ hết bản dựng đang mở để làm bản khác. Hỏi trước, giữ khung hình / FPS, không xóa file nào trên ổ đĩa, Ctrl+Z lấy lại được.",
        "Edit → gửi giọng / cảnh SmartCut sang Edit LẦN THỨ HAI tạo BẢN DỰNG MỚI (không nối vào, không đè lên bản đầu): bản cũ tự lưu vào thư mục Dữ liệu\\edit_backups (giữ 12 bản gần nhất) và Ctrl+Z lấy lại được; chữ / ảnh thêm tay của bản cũ không bị mang sang. Gửi giọng mới vào bản đang có video thì thay giọng + phụ đề cũ, giữ video.",
        "Edit → phím ← / → dịch vạch phát lùi / tới (bấm mỗi mũi tên là nhảy 10 khung hình như CapCut, đổi số khung ở hộp «Khung hình và FPS»; Shift + mũi tên nhích đúng 1 khung; giữ phím thì chạy liên tục), phím C về đầu bản dựng. Không ăn khi đang gõ chữ hoặc kéo thanh trượt / chọn trong ô.",
        "SỬA (Edit → Xuất MP4): KHÔNG GIỚI HẠN ĐỘ DÀI video. Bỏ trần 24 giờ của bản dựng và của lớp chữ / phụ đề, bỏ giới hạn 10 phút khi tách MP3, và giọng trộn sẵn dài hơn ~6 giờ tự ghi dạng RF64 (WAV thường chỉ tới 4 GB). Giới hạn còn lại chỉ là ổ cứng trống và thời gian máy chạy.",
        "SỬA (Edit): thoát app khi chưa kịp xuất hay chưa lưu KHÔNG MẤT BẢN DỰNG. Bản dựng tự lưu ra ổ đĩa (Dữ liệu\\edit_autosave) mỗi 8 giây khi có thay đổi, lúc bắt đầu xuất và lúc thoát; mở app lên là tự nạp lại đúng bản đang làm dở (có thông báo, bấm «✕ Xóa bản dựng» nếu muốn bỏ). Thoát giữa lúc đang xuất chỉ hỏi «dừng việc xuất?», không còn chặn không cho thoát, cũng không còn hỏi «Lưu bản dựng?». Nếu có bản khác vào Edit trước khi nạp lại thì bản tự lưu cũ được cất vào edit_backups. Sửa luôn lỗi mở một bản dựng đã lưu rồi lưu lại / sao lưu bị báo «multiple values for keyword argument 'version'».",
        "Edit → thanh tiến trình xuất video đẹp hơn: bo tròn hai đầu, tô màu chuyển dần ngọc → xanh trời → tím, có vệt sáng; chưa biết % thì vệt màu chạy qua lại.",
        "SỬA (Dịch phụ đề): dịch dở rồi ĐỔI AI hoặc để MAI dịch tiếp thì chỉ dịch phần còn thiếu, KHÔNG dịch lại từ đầu. Bản dịch nay nhớ CHUNG cho mọi nguồn (Gemini / ChatGPT / Claude / DeepSeek…) của cùng một file SRT; bản nhớ riêng từng AI của các bản cũ được gộp vào ở lần mở đầu tiên. Đổi AI thì app báo «giữ N dòng đã dịch, còn M dòng».",
        "Dịch phụ đề: muốn dịch LẠI TỪ ĐẦU (kể cả bằng AI khác) thì bấm «Xóa Log» như cũ — xóa log và bản dịch đã nhớ của file đang mở, kể cả phần các AI khác đã dịch; đổi AI mà KHÔNG xóa log thì dịch tiếp phần còn thiếu.",
        "SỬA (Dịch phụ đề): AI từ chối (Gemini báo «Your request may go against my guidelines») cả lô thì app tự CHIA ĐÔI lô để tìm đúng dòng bị chặn: các dòng còn lại vẫn dịch xong, chỉ những dòng bị chặn được báo riêng («AI từ chối dịch»), rồi đổi sang AI khác bấm «Dịch lại câu còn sót» là chỉ gửi đúng các dòng đó.",
        "MỚI (Dịch phụ đề): nút «Nạp bản dịch dở…» — nạp một file SRT đã dịch một phần (hoặc phần «còn lại» mà AI khác dịch xong) thì dòng nào đã là tiếng Việt được giữ, bấm Bắt Đầu Dịch chỉ dịch các dòng còn chữ Trung. Mở thẳng file đã dịch dở làm file nguồn cũng vậy (dòng đã là tiếng Việt không gửi lại). Khi lưu bản «dịch dở», app ghi thêm file riêng «… còn lại.srt» chỉ chứa các dòng chưa dịch (giữ số thứ tự và mốc giờ gốc), dịch xong thì tự xóa.",
        "Kiểm chứng ở đây: xuất theo cụm clip và xuất hai bước so với xuất một lệnh trên ffmpeg thật (cùng số khung, cùng hình ở nhiều mốc, cùng tiếng); phần giao diện chạy trên Tk giả và thử Tk thật trong CI. CHƯA đo: tốc độ NVENC thật trên card của bạn, cảm giác kéo / gõ bằng tay, gõ tiếng Việt Telex thật trong ô tìm font.",
    ]),
    ("2.5.78", [
        "Edit → xuất video nhanh hơn nhiều với video dài: máy có card NVIDIA (NVENC) / Intel (Quick Sync) / AMD thì bản dựng được chia thành 2–3 đoạn xuất SONG SONG rồi ghép lại không nén lại, trước đây cả video đi qua một lệnh ffmpeg đơn luồng nên card đồ họa phải chờ. Việc trộn hàng nghìn câu giọng và làm tiếng giờ chạy cùng lúc với phần hình thay vì xong rồi mới xuất hình. Thanh tiến độ ghi rõ «NVENC ×3» và bước đang trộn giọng / làm tiếng.",
        "Chỉ chia khi an toàn: video từ 2 phút, máy từ 4 nhân, bản dựng chỉ có chữ / che mờ / ảnh tĩnh (không hiệu ứng động, GIF, video chồng) và còn đủ chỗ ổ đĩa. Khác đi thì tự dùng cách xuất cũ; đang xuất song song mà có lỗi cũng tự quay về cách cũ. Hình, tiếng và phụ đề ở chỗ nối khớp với cách cũ (có test so từng khung hình).",
    ]),
    ("2.5.77", [
        "Edit → sửa lỗi phím Z / X (và S, Q, W, N, P, ~) không ăn trên Windows khi đang bật bộ gõ tiếng Việt Telex: bộ gõ nuốt phím chữ và hiện chuỗi «zzzz» ở góc trên trái màn hình. Giờ app tự tắt bộ gõ khi tiêu điểm ở timeline / khung xem / nút và tự bật lại khi anh gõ chữ vào ô nhập (tìm kiếm, nội dung chữ, tên...), rời trang Edit cũng trả lại bộ gõ. Vẫn dùng được phím = / − (Ctrl+ = / −) để phóng / thu nếu bộ gõ lạ nào đó còn chặn.",
    ]),
    ("2.5.76", [
        "Tải video → Quét bộ Douyin qua API: quét danh sách bộ của kênh hoặc link một bộ bằng cookie Douyin đã nạp. Giữ nguyên thẻ quét bằng tiện ích trình duyệt; nếu gặp xác minh hoặc giới hạn, API dừng và báo rõ.",
        "Edit → dòng hướng dẫn phím tắt ở thư viện được rút gọn, không còn bị cắt chữ (Z / X · Ctrl+lăn, Lăn chuột cuộn hàng, ~ liên kết cả dòng sub).",
    ]),
    ("2.5.75", [
        "Edit → phím Z / X (hoặc + / −, Ctrl + / Ctrl −) phóng / thu timeline ăn ở mọi chỗ trong trang Edit: không còn chết khi tiêu điểm bàn phím nằm ở ô nhập của trang khác đã ẩn hoặc ở ô chọn sẵn (Độ phân giải, FPS); nhận cả ký tự thật nên bộ gõ tiếng Việt không làm lệch. Mỗi lần bấm Z / X ×1,5, mỗi nấc Ctrl+lăn ×1,3.",
        "Edit → cuối timeline có chỗ trống (khoảng 12% độ dài, tối thiểu 2 giây) tối hơn và có vạch ranh giới điểm cuối của bản dựng: vạch phát, lớp và thanh cuộn kéo ra được thoải mái như CapCut, không còn dính mép phải. Lăn chuột = cuộn các hàng lên / xuống như CapCut (không còn trôi ngang như kéo thanh dưới); Ctrl+lăn = phóng / thu; thước thời gian luôn nằm trên cùng.",
        "Edit → nút «Liên kết · ~» (phím ~) như CapCut: bật thì kéo vị trí, kéo đổi cỡ chữ, đổi font / hiệu ứng / kiểu chữ của MỘT dòng phụ đề là cả bài đổi theo (chữ thêm tay vẫn chỉnh riêng); tắt thì chỉnh riêng từng dòng. Kéo chữ trong khung xem hút vào giữa khung và hiện vạch căn giữa màu ngọc lam khi đã cân.",
        "Edit → khung xem hiện đúng hình ở chỗ vừa bấm / kéo trên timeline: không còn bỏ yêu cầu khi đang giải mã (xong là lấy ngay khung của chỗ hiện tại), nhớ 48 khung gần nhất, hiện tạm hình thu nhỏ gần nhất trong lúc chờ. Câu sub đang chọn không còn vẽ đè lên câu đang chạy khi vạch phát nằm ngoài thời gian của nó.",
    ]),
    ("2.5.74", [
        "Edit → timeline giống CapCut hơn: thước thời gian cao hơn, các hàng và ô bấm 👁🔒🔊 lớn hơn; vạch phát chạy suốt từ trên cùng đến sát đáy; phóng to thì có thanh cuộn ngang ở đáy (kéo con trượt hoặc bấm vào dải để lia); thanh trên timeline sát hàng, không còn viền thừa.",
        "Edit → chữ, ảnh / logo, nhãn dán, video chồng kéo tự do trong khung xem như CapCut: kéo ra sát mép và ra ngoài khung (còn lại ≥ 20% trong khung để còn kéo lại), hộp bám sát con trỏ tới tận giới hạn (không còn đoạn «kẹt» ở mép). Phần chữ ra ngoài khung bị cắt ở mép, xuất video cũng đúng vị trí đó (trước đây chữ chỉ kéo tới giữa mép). Che mờ vẫn nằm trọn trong khung.",
        "Edit → khung timeline kiểu CapCut: đầu mỗi hàng (Video, Ảnh/video, Che mờ, Chữ/SRT, Âm thanh) có nút 👁 ẩn, 🔒 khóa, 🔊 tắt tiếng. Ẩn / tắt tiếng áp dụng thật cho khung xem, nghe thử và video xuất (hàng Video ẩn → hình đen, vẫn có tiếng; hàng Âm thanh tắt tiếng → độ dài video không đổi); hàng khóa không chọn / kéo / cắt / xóa được. Lưu cùng bản dựng, hoàn tác được.",
        "Edit → thanh công cụ timeline: Hoàn tác, Làm lại (Ctrl+Y / Ctrl+Shift+Z), Cắt đầu (Q), Tách (S), Cắt đuôi (W), Xóa (Delete) — dùng được cho cả chữ, ảnh, video chồng, che mờ và tiếng (cắt đầu tiếng thì phần còn lại giữ nguyên chỗ). Màu hàng giống CapCut: video xanh ngọc, ảnh / video chồng cam, che mờ tím, chữ đỏ gạch, tiếng xanh dương (giọng đọc xanh ngọc).",
    ]),
    ("2.5.73", [
        "Edit → timeline có hai nút bật / tắt như CapCut: «Tự động gắn · N» (hút vào vạch phát và mép các lớp khác) và «Hút đoạn chính · P» (hút vào ranh giới giữa các đoạn trên hàng Video, đầu và cuối video); phím N / P. Bấm vào chỗ trống trên timeline rồi kéo = lướt xem, vạch phát hút vào ranh giới đoạn.",
        "Edit → timeline kéo như CapCut: kéo mép trái / mép phải / cả thanh của chữ, ảnh, video chồng, che mờ, âm thanh; hút vào vạch phát, mép clip và hết video (vạch cam báo); thanh quá nhỏ vẫn đủ rộng để bấm; con trỏ đổi mũi tên ngang ở mép. Chữ mới mặc định dài 5 giây, kéo mép phải cho dài ra.",
        "Edit → logo / ảnh / video chồng kéo được sát và ra ngoài mép khung (giữ lại ≥ 20% trong khung), xuất ra đúng vị trí đó.",
        "Edit → nút «🎚 Âm lượng»: thanh kéo riêng cho tiếng video gốc, giọng TTS / review, nhạc nền, âm thanh khác (0–200%); đang phát thì nghe ngay.",
        "Edit → nhạc nền: SmartCut «Mở trong Edit» mang theo nhạc nền đã chọn (lặp liền mạch, mỗi đoạn một thanh như CapCut); menu ＋ Lớp → «Thêm nhạc nền tự tạo (miễn bản quyền)…» thêm ngay trong Edit.",
        "Edit → thanh âm thanh màu xanh ngọc như CapCut, ghi câu đọc + tên giọng trên từng thanh (từng câu vẫn một thanh riêng; SmartCut giọng review gộp thì vẫn một thanh).",
        "Edit → xuất video: có thanh tiến trình thật (% + thời gian còn lại, kèm tên bước: trộn giọng, xuất, kiểm tra). Tự căn audio và phụ đề tự động cũng có thanh này.",
        "Edit → xuất bản dựng có hàng nghìn câu giọng (từ «Tạo giọng, tự căn → Edit»): trước đây bị chặn ở 32 lớp tiếng. Giờ trộn sẵn các câu thành một file (qua đúng bộ lọc tốc độ / cao độ / hiệu ứng giọng của từng câu) rồi mới xuất; cần chỗ trống tạm ~700 MB cho mỗi giờ video.",
        "Edit → «🗑 Bản dựng tạm»: xóa thư mục «… (Auto Studio)» (hình đã căn, từng file giọng) sau khi xuất xong (máy tự hỏi), hoặc chọn thư mục cũ khác để xóa. Chỉ xóa thư mục do máy tạo; video đã xuất, video gốc, SRT không bị xóa.",
        "Tạo giọng, tự căn → Edit: chữ trong Edit lấy đúng phông / kiểu chữ / cỡ / vị trí đã chọn ở mục 2 của Lồng tiếng (Edit có 12 kiểu chữ nên chọn kiểu gần nhất; phông chưa có trong Edit thì báo trong log).",
        "Lồng tiếng: nút «🎯 Tạo giọng, tự căn → Edit» không còn đổi luôn ô «Cách làm» (trước đó lần sau bấm ▶ vào project CapCut vẫn bị đòi chọn video). Bấm ảnh bìa project CapCut thì tự về «Chèn vào project đã chọn».",
        "Edit → timeline: thanh kéo phóng to / thu nhỏ mượt, phím Z / X chạy ở mọi chỗ trong trang Edit, Ctrl + lăn chuột phóng đúng chỗ con trỏ; mở bản dựng dài thì tự phóng sẵn ~60 giây để thấy từng câu. Hàng có hàng nghìn câu vẽ gộp khi thu nhỏ, phóng lên thì bấm chọn được từng câu.",
        "Edit → xem thử: bắt đầu phát nhanh hơn (chỉ trộn tiếng đoạn ~90 giây quanh vạch, đoạn kế trộn sẵn nên phát liền mạch) và sửa lỗi bản dựng dài bị kẹt «Đang chuẩn bị tiếng».",
        "Tự căn → dựng lại hình theo lời: máy nhiều nhân chạy song song nhiều đoạn hình và cả phần âm thanh (trước chỉ 2 đoạn hình, âm thanh tuần tự). Kết quả giống hệt chạy tuần tự (đã kiểm từng mẫu âm). Máy ≤ 4 nhân giữ như cũ.",
        "Lấy sub (CapCut / Jianying): máy chủ cắt dòng theo 15–16 ký tự (hợp tiếng Trung) nên tiếng Anh / Việt bị băm thành cụm 1–3 từ, dịch rất rời. Giờ tự gộp các dòng liền nhau thành câu tới ~42 ký tự (giữ chỗ nghỉ giữa câu, không gộp qua dấu chấm, chữ Trung / Nhật / Hàn giữ nguyên). Muốn tắt: regroup=False.",
        "Lấy sub → xuất video đổi tốc độ: khi phải nén lại hình (tăng tốc hoặc chọn số khung/giây) giờ tự thử card đồ họa NVIDIA / Intel / AMD trước rồi mới về CPU, giống tab Edit. Giảm tốc để «Nhanh» vẫn không nén lại. Mac dùng CPU.",
        "Edit → «🎯 Tự căn audio»: căn lại giọng theo hình ngay trong Edit. Giọng dài hơn khung thì hình được làm chậm đúng chỗ, giọng không đè nhau, chữ và các lớp khác dịch theo. Video gốc không bị sửa.",
        "Edit → ＋ Lớp → «Nhập giọng từng câu…»: nạp thư mục kết quả của Lồng tiếng (có placements.json). Bản «Tạo giọng, tự căn → Edit» giờ để mỗi câu một lớp giọng riêng nên căn lại được.",
        "Edit → Nhãn dán → Của tôi: liên kết cả thư mục nhãn dán (chia nhóm theo thư mục con, không chép file) và nút «Tách từ video…» biến video nhãn dán nền đen thành nhãn dán động trong suốt, giữ nguyên chuyển động.",
        "WebP động tự đổi sang APNG khi thêm vào video để xuất ra vẫn chuyển động.",
        "Edit → chữ: thêm ô «Cỡ chữ» (gõ số) và «Độ mờ» (100 = rõ hẳn). Nhãn dán và ảnh cũng chỉnh được độ mờ. Xem trước và xuất MP4 đều ăn theo; kéo ô xanh ở góc để to nhỏ như trước.",
        "Edit → giọng: ô «Cao độ (nửa cung, −12…+12)» đổi cao độ mà không đổi tốc độ; nút «⇉ Áp cho tất cả giọng» áp cao độ, bộ lọc giọng, âm lượng và công tắc «Đổi cao độ theo tốc độ» cho cả loạt câu (tốc độ và mốc thời gian từng câu giữ nguyên).",
        "Edit → ＋ Lớp → «Phụ đề tự động từ lời nói»: nghe lời trong video hoặc trong lớp audio đang chọn rồi thêm thành các lớp chữ (chỉnh được font, cỡ chữ, độ mờ). Cần mô hình nghe giọng (tải lần đầu).",
        "SmartCut: nút «🎞 Mở trong Edit» ở cả hai chế độ. Cắt đều: các cảnh đã chọn vào Edit không cần xuất file, kèm phụ đề tự động nếu bật. Theo lời review: các cảnh cùng giọng review (tắt tiếng video gốc) và phụ đề lấy luôn từ các câu đã nghe.",
        "Font: thêm Montserrat Bold, Montserrat ExtraBold, Oswald Bold, Paytone One, Baloo 2 ExtraBold, Grandstander ExtraBold (đủ dấu tiếng Việt). Sửa Montserrat và Nunito bị ra nét mỏng nhất.",
        "Edit → timeline kiểu CapCut: clip video hiện dải hình thu nhỏ, âm thanh hiện sóng âm, ảnh / nhãn dán hiện hình xem trước, chữ có thẻ «T», vùng che mờ kẻ sọc chéo. Các hàng cao hơn và tự co giãn theo chiều cao timeline (kéo thanh chia để to nhỏ). Hình nạp ngầm nên video dài không làm đơ.",
        "Edit → xem thử có tiếng: nút ▶ / ■ dạng icon dưới khung xem (hoặc phím cách), hiện giờ hiện tại / tổng, thanh kéo tới chỗ bất kỳ. Tiếng clip, giọng và video chồng được trộn và phát cùng lúc với hình; bấm lại để dừng. Nút cắt đầu / tách / cắt cuối cũng là icon.",
        "Edit → xuất xong tự kiểm tra video (đọc được, đúng thời lượng, có hình, có tiếng, tiếng không im lặng) và báo ngay nếu có vấn đề.",
        "Edit → chồng video lên video (hình trong hình): ＋ Lớp → «Thêm video chồng», hoặc ＋ Ảnh / logo chọn nhiều ảnh và video cùng lúc, tất cả vào cùng một chỗ. Có độ mờ, kéo to nhỏ, tiếng mặc định tắt (chỉnh Âm lượng). Các lớp chồng nhau xếp thành nhiều hàng trên timeline.",
        "Edit → phụ đề: chữ SRT / phụ đề tự động tự nằm trên vùng che mờ sub cứng (menu ＋ Lớp → «Đặt chữ phụ đề lên vùng che mờ»). Đổi font hoặc hiệu ứng một dòng phụ đề thì cả các dòng phụ đề khác đổi theo; chữ thêm tay sau đó chỉnh riêng.",
        "Edit: bảng «Thuộc tính lớp» cuộn được khi màn hình thấp (laptop 768px); nút Lưu / Áp cả bài / Thêm luôn hiện ở chân bảng, không còn bị cắt mất.",
    ]),
    ("2.5.72", [
        "Edit: Chọn lớp giọng → Bộ lọc giọng: Ngọt ngào, Ấm áp hoặc Rõ lời. Có Nghe thử và công tắc Không để giữ nguyên tiếng. Hiệu ứng cục bộ, không gọi CapCut, không đổi mốc canh lời.",
    ]),
    ("2.5.71", [
        "Edit → Nhãn dán → Nhãn động: 7 mẫu được dựng lại theo video tham chiếu, nền trong và có thể đặt lên video bất kỳ. Giữ nguyên 249 mẫu đã có.",
    ]),
    ("2.5.70", [
        "2.5.70",
        "MỚI: Chọn SRT + video gốc trong Lồng tiếng. Tạo giọng, tự căn và mở cả video, giọng, phụ đề trong Edit; không cần project CapCut.",
        "Không sửa file gốc. Tốc độ giọng và âm lượng vẫn do bạn chọn.",
        "MỚI (Edit): NHÃN DÁN và HIỆU ỨNG. Nút «✨ Nhãn dán» mở bảng 249 nhãn dán dựng sẵn chia 9 nhóm (Mạng xã hội: Like / Đăng ký / Chuông / Chia sẻ…, Nhấn mạnh, Cảm xúc, Đồ vật, Phim & review, Chỉ trỏ, Khung chữ, Trang trí, Số đếm), có ô tìm kiếm tiếng Việt, nút «＋ Cụm Like · Đăng ký · Chuông» (3 lớp vào lần lượt) và mục «Của tôi» để thêm ảnh/GIF riêng. Mỗi lớp ảnh và lớp chữ có 3 ô hiệu ứng: VÀO (Mờ dần, Bật nảy, Phóng to, Xoay vào, Trượt từ trái/phải/dưới, Rơi từ trên), LẶP (Nhịp đập, Lắc lư, Nảy lên xuống, Bồng bềnh, Xoay chậm, Nhấp nháy) và RA (Mờ dần, Thu nhỏ, Trượt xuống). Ảnh/logo nhận PNG, JPG/JPEG, WEBP, BMP, TIFF, GIF và APNG động.",
        "MỚI (Edit): hộp thoại XUẤT VIDEO kiểu CapCut — tên, thư mục, độ phân giải (480P → 4K), tốc độ bit (thấp / đề xuất / cao / tùy chỉnh Mbps), bộ mã hóa H.264 hoặc HEVC, chọn phần cứng (NVENC / Quick Sync / AMF / chỉ CPU), định dạng MP4 / MOV, 24–60 khung/giây, âm thanh AAC 128/192/320 hoặc không âm thanh, ước tính dung lượng, và tệp đi kèm: ảnh bìa JPG, phụ đề SRT từ các lớp chữ, âm thanh MP3. Nhớ lựa chọn lần trước.",
        "SỬA (Edit): xuất video không còn lỗi «Option not found» với ffmpeg mới. FFmpeg 8 trở lên đã bỏ tùy chọn -filter_complex_script mà Edit đang dùng nên bản ffmpeg mới tải về không xuất được; nay app tự nhận ffmpeg hỗ trợ cách nào (bản cũ 6.x, 7.x hay bản mới 8/9) và dùng đúng tùy chọn. Cũng sửa: «Không âm thanh» làm ffmpeg 7+ báo lỗi, và nhãn dán «Mờ dần» + xoay/phóng bị lỗi trên ffmpeg mới. Đã chạy thử trên ffmpeg 6.1, 7.0 và bản master mới nhất.",
        "TÁCH tab «Lấy sub Jianying / CapCut» thành HAI tab riêng: «Lấy sub Jianying» (máy chủ Jianying) và «Lấy sub CapCut» (máy chủ CapCut quốc tế). Mỗi tab dùng ĐÚNG một máy chủ, không tự chuyển sang máy chủ kia nữa, có cấu hình riêng (tab CapCut có ô chọn ngôn ngữ trong video). Cả hai đều cần bản quyền như trước.",
        "SỬA / TĂNG ĐỘ BỀN (Lấy sub CapCut): gửi âm thanh theo từng khối nhỏ (mạng yếu / VPN không còn «write operation timed out»), tự thử lại khi máy chủ báo lỗi 5xx hoặc rớt mạng, thử máy chủ CapCut dự phòng khi không kết nối được, đọc được cả kết quả CapCut trả về dạng lồng nhau. Khi máy chủ từ chối, thông báo nêu đúng mã và lời của máy chủ, đồng thời ghi tệp chẩn đoán capcut_asr_debug.txt (trong thư mục dữ liệu, đã che khóa / token) để biết chính xác nguyên nhân.",
        "Lưu ý trung thực: (1) phần CapCut / Jianying được thử với máy chủ GIẢ chạy trong máy (đúng các bước tải lên, xin tác vụ, hỏi kết quả, lỗi 403, lỗi mã, thử lại) — CHƯA thử với máy chủ CapCut thật nên chưa chắc đã lấy được sub; nếu vẫn lỗi hãy gửi tệp capcut_asr_debug.txt. (2) Jianying thiếu nhiều câu là do máy chủ nhận dạng, app chỉ bù được bằng các lượt quét lại. (3) Edit: NVENC / Quick Sync / AMF chưa thử trên card thật (không có thì tự chuyển sang CPU); xem trước trong Edit hiện nhãn dán đứng yên, hiệu ứng chỉ thấy khi xuất video.",
    ]),
    ("2.5.69", ["SỬA: Bộ cài Windows không còn dừng lúc mở do thư viện giải nén HTTP được đóng gói thiếu. Giữ nguyên cấu hình, dự án và tab Edit."]),
    ("2.5.68", ["MỚI: Tab Edit dựng video ngay trong Auto Studio, nhận trực tiếp giọng và phụ đề từ Lồng tiếng CapCut.", "Bộ cài cập nhật tại chỗ, giữ thư mục AutoStudioData và thiết lập hiện có."]),
    ("2.5.65", [
        "SỬA (SmartCut «Cắt theo lời review»): MỌI CẢNH lấy từ video gốc dài 2–4 giây, KHÔNG BAO GIỜ tới 5 giây (đoạn liền dài dễ bị quét bản quyền). Cả ba mức «Nhịp cắt» đều nằm trong 2–4 giây: Nhanh hay ~2,4 giây, Vừa ~3 giây, Chậm ~3,6 giây. Trước đây Nhanh 0,8–3,2, Vừa 1,2–4,2, Chậm 2,0–5,0 giây, và đoạn cuối audio có thể bị gộp thành một cảnh dài tới 5,2 giây — nay đoạn cuối được chia lại để vẫn trong 2–4 giây. Chỗ cắt vẫn rơi vào chỗ người đọc ngắt hơi / dấu câu; chỗ không có ngắt hơi thì chia đều.",
        "SỬA (SmartCut, kiểu cũ «Đều theo thời lượng»): ô «Mỗi cảnh tối đa» hạ trần từ 5 xuống 4 giây (file cài đặt cũ đang lưu 5 giây tự hạ về 4).",
        "Cần biết: (1) cảnh ngắn nhất nay là 2 giây nên cùng một audio ra ÍT cảnh hơn kiểu «Nhanh» cũ (trung bình khoảng 2,8 giây một cảnh ở mức Nhanh trên audio thử), đổi lại cần ÍT đoạn video hơn; (2) lần chạy đầu sau khi lên bản này tool hỏi PHÂN TÍCH LẠI video vì độ dài cửa sổ ứng viên đã đổi; (3) audio ngắn hơn 2 giây thì chỉ có một cảnh; (4) 2–4 giây là cách giảm rủi ro, KHÔNG phải bảo đảm: YouTube vẫn có thể nhận ra hình ảnh hoặc âm thanh của đoạn gốc và gắn claim.",
        "Kiểm chứng: 4.500 ca ngẫu nhiên (độ dài audio, chỗ ngắt hơi, khoảng lặng dài, mốc cắt bắt buộc, cả ba mức nhịp) không ca nào có cảnh ngoài 2–4 giây; bài tự kiểm tra mới trong selftest.py. Giao diện Tk, Whisper thật, CapCut thật CHƯA kiểm chứng ở đây.",
    ]),
    ("2.5.64", [
        "MỚI (Lồng tiếng theo SRT): LỒNG TIẾNG HAI NGƯỜI. Gắn thẻ [Nam] hoặc [Nữ] ở ĐẦU dòng SRT (ví dụ «[Nữ] Em về nhà.»; cũng nhận (Nam), {Nữ}, Nam:, [F], [M]) rồi bật ô «Lồng tiếng hai người · giọng ★ clone» ở mục 1: mỗi người một giọng (chọn «Giọng [Nam]», «Giọng [Nữ]»; dòng không gắn thẻ dùng «Giọng chính»). Thẻ được BỎ khỏi chữ đọc và khỏi phụ đề. Mọi câu vẫn nằm đúng mốc SRT; ra một project CapCut như bình thường.",
        "MỚI (Lồng tiếng theo SRT): dùng được GIỌNG ★ CLONE (giọng bạn thêm ở tab «Trình đọc văn bản») làm giọng chính hoặc riêng cho Nam / Nữ. Giọng ★ đọc OFFLINE bằng VieNeu (cần đã bấm «Cài đặt» ở tab Trình đọc văn bản; lần đầu tải model; chậm hơn giọng CapCut; model được nạp thêm vào RAM trong lúc đọc rồi giải phóng khi xong). Tốc độ / cao độ / «Đổi cao độ» áp lên giọng ★ bằng ffmpeg. Có thể trộn giọng CapCut và giọng ★ trong cùng một tệp SRT.",
        "Bản quyền: không phải giọng clone TRONG TÀI KHOẢN CapCut của bạn (Auto Studio gọi máy chủ giọng CapCut bằng mã thiết bị, không đăng nhập tài khoản nên không lấy được các giọng đó). Chỉ dùng giọng ★ khi bạn có quyền sử dụng giọng mẫu.",
        "MỚI (Lấy sub bằng giọng nói + Quét hardsub): ô «Gắn thẻ [Nam] / [Nữ] đầu mỗi dòng theo GIỌNG GỐC» ở mục 3 (mặc định tắt, được nhớ). Sau khi lưu SRT, tool lấy tiếng của video, ĐO CAO ĐỘ GIỌNG đúng đoạn giờ của từng dòng (dưới 160 Hz = Nam, trên = Nữ) rồi ghi [Nam] / [Nữ] vào SRT (giữ nguyên mốc giờ, số thứ tự, CRLF; dòng đã có thẻ giữ nguyên; video đổi tốc độ vẫn đo đúng đoạn vì quy mốc về video gốc). Dòng KHÔNG CHẮC (cao độ 140–185 Hz, dòng quá ngắn, nhạc nền to, không đo được) KHÔNG bị ép đoán bừa: được ghi vào tệp «….nam-nu.txt» cạnh SRT để bạn nghe lại và sửa thẻ; trạng thái video hiện «⚠ N dòng cần nghe lại».",
        "MỚI (Dịch SRT): file có thẻ [Nam]/[Nữ] — thẻ được TÁCH RA trước khi gửi AI (AI không thấy, không dịch, không làm rớt) và GẮN LẠI đúng dòng khi lưu bản dịch (kể cả dòng chưa dịch). Bảng xem tạm vẫn hiện thẻ. Dòng có hai người nói trong một dòng («- [Nam] … / - [Nữ] …») để nguyên. Ra bản dịch có thẻ → đưa thẳng vào «Lồng tiếng theo SRT» (hai người).",
        "Giới hạn (nói thẳng): đoán giới tính theo CAO ĐỘ nên sai ở giọng trẻ em, nữ rất trầm, nam rất cao, người lồng tiếng đổi giọng, hai người nói chồng nhau, nhạc to đè giọng. Tool không phân biệt được nhân vật (hai người nam khác nhau vẫn cùng thẻ Nam). Hãy xem tệp «….nam-nu.txt» trước khi lồng.",
        "Nói thẳng: phần xử lý (tách thẻ, chọn giọng theo người nói, gọi giọng ★, ghép đúng mốc, báo cáo; đo cao độ; gắn thẻ vào SRT; tách/gắn lại thẻ khi dịch) đã chạy thử bằng 15 + 21 bài test với giọng CapCut và giọng ★ GIẢ LẬP, giọng nói TỔNG HỢP (hài hòa + cộng hưởng, không phải giọng người thật) + ffmpeg thật. CHƯA thử: độ chính xác đo Nam/Nữ trên giọng người thật trong phim, giọng ★ đọc câu thật bằng VieNeu thật (chất lượng, tốc độ), giọng CapCut thật trong chế độ hai người, bước dịch với AI thật, và giao diện Tk (vị trí ô chọn, hộp thoại) — môi trường dựng không có màn hình. Gặp lỗi: gửi ảnh chụp + nhật ký.",
    ]),
    ("2.5.63", [
        "SỬA (Tạo giọng, SAMI): log của bạn cho thấy 4 giây cuối có hơn 700 yêu cầu LIÊN TIẾP bị máy chủ từ chối hết (không câu nào thành công): lỗi 40200011 ExceededQPSQuota (vượt hạn mức số yêu cầu mỗi giây) và 50700000 (máy chủ ngắt kết nối khi quá tải). Câu bình thường (trung bình 32 ký tự), nên không phải do câu. Nguyên nhân: tool bắn tới 2000 luồng cố định, bị từ chối thì mỗi câu thử lại ngay 3 lần → càng dồn càng bị từ chối, và 3 lần là hết nên câu bị bỏ sót.",
        "Nay: (1) bắt đầu ở 256 luồng rồi TĂNG NHANH tới mức máy chủ chịu được; (2) máy chủ từ chối (ExceededQPSQuota / ngắt kết nối) thì TẤT CẢ luồng nghỉ chung 1 → 2 → 4 → 8 → 15 giây (nâng dần nếu vẫn bị từ chối, hạ dần khi thành công trở lại) và số luồng tự hạ; (3) câu bị từ chối vì quá nhanh KHÔNG bị tính là lỗi: tự gửi lại sau (tối đa 40 lần hoặc 5 phút mỗi câu); (4) các lượt gửi lại cuối chạy ít luồng hơn (60 → 24 → 8 → 3) và chờ lâu hơn giữa các lượt; (5) lỗi do quá tải không còn bị tính là «SAMI hỏng» (không còn tự chuyển sang đường khác 5 phút). Nhật ký ghi MỘT dòng mỗi lần nghỉ («máy chủ từ chối vì gửi quá nhanh … nghỉ N giây, cổng hạ còn M») thay vì hàng nghìn dòng, và dòng tiến độ 15 giây ghi số lần bị giới hạn.",
        "Đặt biến môi trường AUTOSTUDIO_SAMI_AUTO=0 để quay lại cách cũ (cố định, không tự hạ). Nếu sau mọi lượt vẫn còn câu lỗi, nhật ký có một dòng «SAMI: còn N câu lỗi sau mọi lượt, lý do: …» và thông báo ghi rõ «đợi 1–2 phút rồi bấm Tạo giọng lại»: các câu đã đọc xong được giữ nguyên (từ 2.5.61 bấm lại chỉ đọc nốt câu thiếu, không nhân đôi).",
        "Nói thẳng: mới thử bằng máy chủ SAMI GIẢ LẬP (hạn mức theo giây, tính cả yêu cầu bị từ chối; 2500 câu: bản cũ 12 905 lần bị từ chối, bản mới ~3 300 lần, thời gian tương đương hoặc nhanh hơn), CHƯA thử với máy chủ SAMI thật. Mức nghỉ và tốc độ tăng/giảm là ước lượng; gửi lại log.txt (các dòng «SAMI:») sau lần chạy thật nếu vẫn sót câu.",
    ]),
    ("2.5.62", [
        "NHANH HƠN (SmartCut «Cắt theo lời review» và «Cắt đều»): mỗi video trước đây bị GIẢI MÃ 4 LẦN RIÊNG (độ nét/cảnh, người, khuôn mặt, hiểu hình ảnh) — đó là lý do cả 4 mục cùng đứng ở ~40% và video dài rất lâu. Nay chỉ giải mã MỘT lần: một tiến trình ffmpeg tách ra 4 đầu ra, mỗi đầu ra dùng ĐÚNG bộ lọc cũ của bước đó (crop → fps → scale → định dạng điểm ảnh) nên từng khung hình mỗi bước nhận được KHÔNG ĐỔI so với trước — kết quả phân tích và cách cắt giữ nguyên, chỉ nhanh hơn. Thử với video 1080p dài 150 giây (giả lập): 21,6 giây → 7,1 giây (~3 lần), 4 bộ kết quả giống hệt từng byte. Nhật ký ghi «Giải mã video MỘT lần cho N bước».",
        "An toàn: một bước lỗi / bị dừng thì các bước còn lại vẫn chạy tiếp, không treo; ffmpeg dùng chung không khởi động được (hoặc GPU giải mã lỗi) thì từng bước tự chuyển về giải mã riêng như cũ. Đặt biến môi trường AS_SHARED_DECODE=0 để tắt hẳn và quay lại cách cũ. Mới thử bằng video giả lập trên Linux (CPU), CHƯA thử trên Windows có card NVIDIA / giải mã GPU thật: nếu thấy lỗi lạ ở bước phân tích, gửi lại file log.",
        "MỚI (SmartCut): phần «HIỂU HÌNH ẢNH» (mô hình CLIP, bước nặng nhất trong các bước AI) CHẠY GPU: thư viện ONNX nay chạy qua DirectML (dùng được trên card NVIDIA / AMD / Intel, không cần CUDA) hoặc CUDA nếu có, tự về CPU nếu GPU lỗi. build.bat / build_nuitka.bat tự thay onnxruntime (CPU) bằng onnxruntime-directml; không cài được thì giữ bản CPU và tool vẫn chạy. Phải CHẠY LẠI build.bat một lần thì mới có GPU; đặt AS_ONNX_GPU=0 để ép CPU.",
        "MỚI (SmartCut): HÀNG Ô «Đang dùng:» Ở CHÂN TRANG (ngay trên dòng trạng thái, luôn thấy dù cuộn trang xuống): mỗi phần một ô riêng, XANH = GPU, CAM = CPU — «Nghe giọng», «Hiểu hình ảnh», «Giải mã video», «Phân tích độ nét/cảnh/người/mặt». Dòng nhỏ bên dưới ghi LÝ DO khi một phần chạy CPU (máy không có card NVIDIA / chưa tải thư viện GPU / GPU báo lỗi giữa chừng / bản onnxruntime đang cài chỉ có CPU).",
        "Nói thẳng: độ nét/cảnh (ffmpeg + numpy), nhận diện NGƯỜI (OpenCV HOG) và KHUÔN MẶT (OpenCV) KHÔNG có bản GPU nên vẫn chạy CPU. Ô «Giải mã video: GPU» nghĩa là tool đã yêu cầu ffmpeg giải mã bằng GPU (ffmpeg tự chọn theo codec, lỗi thì tự về CPU và ô đổi sang cam); không đo được % GPU thật. Muốn kiểm: Trình quản lý tác vụ → Hiệu suất → GPU.",
        "Thêm module ortfix.py: ORT bản GPU/DirectML bắt buộc truyền providers khi tạo phiên chạy, nên các chỗ không tự truyền (quét hardsub RapidOCR, mô hình hiểu ý fastembed, lọc im lặng của nghe giọng) được ép mặc định CPU. CHƯA thử trên Windows có card thật: sau khi build hãy kiểm tra thử tab «Quét hardsub (OCR)» và SmartCut; lỗi thì chạy: pip uninstall -y onnxruntime-directml rồi pip install onnxruntime, build lại.",
    ]),
    ("2.5.61", [
        "SỬA (Lồng tiếng / phụ đề SRT → «Chèn vào project đã chọn»): bấm «Tạo giọng cho tệp SRT» lần nữa vào CÙNG project không còn bị ghi 2 lần. Trước đây mỗi lần chèn đều thêm một lớp giọng + phụ đề mới (TTS_CapCut_2, _3…) nên project có audio và text chồng lên nhau. Nay tool tự bỏ track giọng / phụ đề / lớp che sub do lần chèn trước tạo ra rồi chèn bản mới vào (chỉ thay đúng loại đang chèn: chỉ thêm phụ đề thì chỉ thay phụ đề; track giọng của bạn và video không bị đụng tới).",
        "Project đang bị ghi đôi sẵn: chạy lại «Tạo giọng cho tệp SRT» một lần là các lớp cũ bị dọn sạch (câu đã tạo vẫn nằm trong bộ nhớ đệm nên chạy lại rất nhanh), hoặc bấm 🗑 «Xóa text & audio TTS khỏi project» (mục 4) như trước.",
        "Project đã «Tự Căn Chỉnh Audio» thì tool KHÔNG tự thay (xóa sẽ làm lệch video): báo cảnh báo màu cam, hãy bấm 🗑 ở mục 4 trước rồi chạy lại. Muốn giữ cách cũ (mỗi lần chèn thêm một lớp mới) đặt biến môi trường AUTOSTUDIO_KEEP_OLD_TTS=1.",
        "Đã thử bằng project giả (khung track/vật liệu như CapCut, không có pycapcut thật trong máy thử): chèn 3 lần liên tiếp vẫn đúng 1 track giọng + 1 track phụ đề, video giữ nguyên. Chưa thử trên project CapCut thật.",
    ]),
    ("2.5.60", [
        "SỬA (Lồng tiếng CapCut, giọng SAMI): bản 2.5.59 chạy cố định 2000 luồng thì nhanh nhưng máy chủ từ chối bớt khoảng 13% câu (vd 741/5822 câu lỗi). Nay luồng đầu VẪN chạy hết tốc độ, rồi những câu lỗi được TỰ GỬI LẠI theo các lượt ít luồng hơn: khoảng 1/5 số luồng (tối đa 400) → 120 → 40 → 12, cho tới khi xong. Chỉ câu còn lỗi sau lượt cuối mới bị báo lỗi. Nhật ký ghi «SAMI: N câu lỗi ở lượt trước → gửi lại ở M luồng» và «gửi lại xong, còn X/N câu lỗi».",
        "Câu đã tạo xong nằm trong bộ nhớ đệm giọng nên bấm «Tạo giọng cho tệp SRT» lại chỉ gửi những câu còn thiếu (đừng bấm «Xóa cache giọng + log»). Mỗi câu vẫn chỉ được tính một lần trong thanh tiến độ.",
        "Chưa kiểm chứng với máy chủ CapCut thật (chỉ thử với máy chủ giả từ chối khi quá 60 kết nối: 600 câu, lượt đầu lỗi hàng loạt, các lượt gửi lại làm xong cả 600 câu, mỗi câu báo đúng 1 lần).",
    ]),
    ("2.5.59", [
        "SỬA (Lồng tiếng CapCut, giọng SAMI): TOOL KHÔNG CÒN TỰ GIẢM LUỒNG. Trước đây cổng SAMI bắt đầu ở 128 luồng, cứ 24 kết quả mà quá 6% lỗi kết nối là cắt ×0,6 (thấp nhất 4 luồng, tăng lại rất chậm), và sau 2 lỗi kết nối liên tiếp còn bắt TẤT CẢ luồng nghỉ 1,5–20 giây — nên bộ vài nghìn câu đang chạy rất nhanh bị tụt xuống còn 0,2–0,4 câu/giây. Nay chạy CỐ ĐỊNH đúng số luồng đã đặt (mặc định 2000, tối đa 3000), không tự giảm, không tự nghỉ. Mỗi câu lỗi vẫn được thử lại riêng như cũ.",
        "Nếu máy chủ thật sự từ chối bớt thì câu lỗi sẽ được thử lại nhiều lần hơn (chạy chậm đi) chứ tool không tự hạ luồng nữa; muốn hạ thì hạ số luồng ở ô cài đặt, hoặc đặt biến môi trường AUTOSTUDIO_SAMI_AUTO=1 để bật lại cơ chế tự giảm cũ. Nhật ký ghi một dòng «SAMI: chạy CỐ ĐỊNH N luồng…» mỗi lần bắt đầu tạo giọng.",
        "Chưa kiểm chứng với máy chủ CapCut thật (chỉ thử cổng điều tiết: 500 lỗi liên tiếp mà số luồng vẫn giữ nguyên).",
    ]),
    ("2.5.58", [
        "MỚI (SmartCut): GPU lỗi / rơi về CPU giữa chừng thì GIỜ TỰ THỬ LẠI GPU, không còn kẹt ở CPU đến khi tắt app. (1) Bấm Dừng rồi chạy lại «Nghe & ghép câu» = thử lại GPU ngay; phần đã nghe xong (từng đoạn 15 phút) và các video đã phân tích nằm trong bộ nhớ đệm nên không làm lại. (2) Đang chạy mà GPU lỗi ở video này thì sang video kế tiếp tool thử lại GPU (cách nhau tối thiểu 60 giây); GPU lỗi tiếp thì video đó nghe bằng CPU với mô hình 'small' cho nhanh. Nhật ký ghi «Thử lại GPU …» mỗi lần thử.",
        "Không có nút chuyển GPU ngay giữa lúc một video đang nghe dở — đoạn đang nghe phải xong (hoặc Dừng rồi chạy lại). Nếu máy chưa có thư viện CUDA thì vẫn phải tải ở tab «Tải dữ liệu cần thiết» (hoặc bấm Có ở hộp thoại «dùng GPU» lúc bắt đầu phân tích).",
        "Chưa kiểm chứng được trên máy Windows có card NVIDIA thật (chỉ thử với mô hình giả: GPU lỗi → CPU → thử lại → về GPU).",
    ]),
    ("2.5.57", [
        "SỬA (SmartCut «Cắt theo lời review»): bước «Nghe & ghép câu với video» chạy RẤT LÂU với video dài và không biết đang chậm ở đâu. Nay nhật ký (nút «Xem log») cứ ~90 giây ghi một dòng cho video đang xử lý, ví dụ «… Video 5/6, đã chạy 12:30: độ nét/cảnh xong (2:10) · người xong (4:05) · khuôn mặt 63% · tiếng gốc 18% · nghe giọng: CPU 'small'», tức việc nào xong (mất bao lâu), việc nào đang ở bao nhiêu %, và nghe giọng / giải mã video THỰC SỰ đang chạy bằng GPU hay CPU. Đầu mỗi video có thêm dòng «nghe tiếng gốc bằng mô hình … trên GPU/CPU».",
        "SỬA: nghe tiếng gốc của video bằng CPU với mô hình lớn (large-v3 / medium) có thể mất cỡ BẰNG thời lượng video (6 video, tổng gần 5 giờ → hơn 5 giờ). Trước đây chỉ đổi sang mô hình 'small' khi máy đã tải sẵn 'small' và chỉ xét lúc bắt đầu. Nay xét LẠI sau khi nghe xong lời review (GPU có thể đã lỗi giữa chừng và rơi về CPU), và nếu chạy CPU mà chưa có 'small' thì tự tải (~460 MB, một lần). Máy chạy GPU không đổi gì (vẫn dùng đúng mô hình đã chọn). Lời review vẫn nghe bằng mô hình đã chọn.",
        "Giải mã video bằng GPU lỗi → tự chuyển CPU nay được GHI RÕ vào nhật ký (trước đây im lặng, video dài bị chậm mà không biết vì sao).",
        "CHƯA kiểm chứng được trên máy Windows có card NVIDIA thật (chỉ thử giả lập: hàm chọn mô hình, nhật ký tiến độ, chạy trọn bước phân tích trên video mẫu). Nếu máy có RTX mà nhật ký vẫn ghi «nghe giọng: CPU», vào tab «Tải dữ liệu cần thiết» tải «Thư viện GPU NVIDIA (CUDA)» (~1 GB, một lần): nghe giọng sẽ nhanh gấp nhiều lần.",
    ]),
    ("2.5.56", [
        "MỚI (SmartCut «Cắt theo lời review»): NHẠC NỀN TỰ ĐỘNG cho video tin tức / review. Ô «Nhạc nền» + ô «Âm lượng nhạc nền (%)» (mặc định 12 %, nên 10–15 %). Nhạc do tool TỰ TỔNG HỢP bằng mã (không dùng bài hát hay file nhạc nào nên không dính bản quyền), 4 mẫu hợp thể loại tin tức: «Bản tin» (nhịp đều, nghiêm túc), «Điều tra» (trầm, hồi hộp nhẹ), «Thời sự nhẹ» (sáng, nhanh), «Ấm áp» (kể chuyện); hoặc «Tự chọn» (mỗi project một mẫu), hoặc «Không có nhạc nền». Mỗi mẫu lặp liền mạch nên ghép vào video dài bao nhiêu cũng không giật; nhạc nằm ở TRACK AUDIO RIÊNG trong project CapCut (vào nhẹ 1,5 giây, ra dần 3 giây ở cuối) nên bạn muốn chỉnh to nhỏ / xóa / thay nhạc khác trong CapCut rất dễ.",
        "MỚI (tab SmartCut → «Cắt theo lời review»): chế độ CẮT THEO NHỊP LỜI — cho trường hợp đã có sẵn audio review (giọng đọc) + video, muốn cắt/ghép như vlog: cảnh DÀI NGẮN KHÁC NHAU, mỗi lần chuyển cảnh rơi đúng chỗ người đọc ngắt hơi hoặc hết một cụm từ, thay vì cắt đều mỗi cảnh 4 giây như trước. Nghe giọng đọc lấy mốc thời gian từng chữ, chia audio thành các cảnh theo ngắt câu / dấu phẩy / khoảng lặng (chỗ ngắt càng rõ càng ưu tiên), rồi mỗi cảnh chọn đoạn video khớp nhất như cũ (khớp ý câu, tránh trùng cảnh, tránh mặt to…). Ô mới «Kiểu cắt»: «Theo nhịp lời» (mặc định) hoặc «Đều theo thời lượng (kiểu cũ)»; ô «Nhịp cắt»: Nhanh (cảnh ~2 giây, khoảng 0,8–3,2 giây), Vừa (~2,5 giây), Chậm (~3,5 giây). Ô «Giây mỗi cảnh» chỉ còn dùng cho kiểu cũ.",
        "Thử tự động trên audio giả lập 95 giây + 2 video mẫu: Nhanh ra 52 cảnh (trung bình 1,9 giây, ngắn nhất 1,2 – dài nhất 2,8), 84% điểm cắt rơi đúng chỗ ngắt hơi; kiểu cũ ra y như trước (25 cảnh × 4 giây); các cảnh liền nhau không hở. SỬA: dựng project CapCut ở chế độ cắt theo nhịp lời có thể báo «SegmentOverlap» vì cảnh lẻ giây bị cắt tròn lệch 1 micro-giây (phát hiện khi thử bằng pycapcut thật) — đã làm tròn theo ranh giới cảnh. Cần biết: (1) lần chạy đầu sau khi lên bản này, audio review được NGHE LẠI MỘT LẦN (cần mốc từng chữ, bộ nhớ đệm cũ không có); (2) đổi «Kiểu cắt» hoặc «Nhịp cắt» sau khi đã phân tích thì tool hỏi phân tích lại video (đoạn ứng viên tính lại theo độ dài mới); (3) cảnh ngắn hơn nghĩa là cần NHIỀU đoạn video hơn — thiếu thì quy tắc «cách nhau» tự nới ra; (4) việc khớp nội dung vẫn tính theo CÂU (không theo từng cụm), chưa có cảnh chớp dưới ~1,2 giây; (5) giao diện Tk, Whisper thật, CapCut thật CHƯA kiểm chứng ở đây. Nếu cắt chưa đã mắt, chụp màn hình bảng «Kết quả» + nói cảnh nào lệch để chỉnh tiếp.",
    ]),
    ("2.5.55", [
        "SỬA (tab Tải video): tải Bilibili vẫn đứng ở một phần trăm dù đã đặt thời gian chờ ngắn (kết nối yt-dlp tới máy chủ Bilibili bị đứng thật, tự nối lại không giúp). Giờ BILIBILI TẢI BẰNG ARIA2C CHẾ ĐỘ «BỀN» trước (cần aria2c — bản Auto Studio đã kèm sẵn, đầu tab hiện «aria2c ✔»): 4 kết nối song song, kết nối chậm dưới 30 KB/s hoặc im quá 15 giây bị bỏ và nối lại từ chỗ đang dở (tối đa 30 lần), nên một kết nối đứng không làm dừng cả video; ghép tiếng + hình bằng ffmpeg như thường. Nếu aria2c không có hoặc lỗi thì tự quay về yt-dlp thường (kèm các cách thử lại của 2.5.53/2.5.54). Áp dụng cho mọi link bilibili.com / b23.tv, KHÔNG phụ thuộc ô «Tăng tốc».",
        "Sửa hiển thị: «Tổng tốc độ» ở đầu tab không còn giữ mãi tốc độ cũ khi mục đang đứng; aria2c im quá 10 giây hiện «aria2c chờ dữ liệu N giây…». Dòng «Got error… Retrying (k/25)» của yt-dlp thật ra đi qua kênh debug nên 2.5.54 chưa bắt được — giờ bắt được và hiện «↻ Mạng đứt, đang nối lại (lần k/25)…». CHƯA kiểm chứng được với Bilibili thật. Nếu vẫn kẹt, chụp «▸ Nhật ký» (các dòng «aria2c…», «· thử: …») gửi lại.",
    ]),
    ("2.5.54", [
        "SỬA (tab Tải video): tải Bilibili «treo» — phần trăm đứng yên mà dòng vẫn hiện tốc độ cũ (vd «11.41 MB/s · còn 00:39»), không biết đang tải hay đã đứng. Nguyên nhân thường là kết nối tới máy chủ Bilibili bị TREO im (không đứt, không có dữ liệu). Giờ: (1) Bilibili chờ dữ liệu tối đa 12 giây rồi tự NỐI LẠI từ chỗ đang tải dở (trước đây 30 giây hoặc lâu hơn), thử tối đa 25 lần; (2) khi 10 giây liền không có dữ liệu, dòng hiện «Chờ dữ liệu N giây… (tự nối lại nếu đứt)» thay vì tốc độ cũ; khi yt-dlp đang nối lại hiện «↻ Mạng đứt, đang nối lại (lần k/25)…»; (3) các dòng «Got error… Retrying (k/25)» của yt-dlp giờ ghi vào «Nhật ký» (trước đây bị ẩn); (4) hai cách thử cuối của 2.5.53 thêm cơ chế «máy chủ bóp tốc độ»: dưới ~50 KB/s liên tục thì lấy lại link (có thể sang nút CDN khác).",
        "CHƯA kiểm chứng được với Bilibili thật (chỉ test giả lập). Nếu vẫn treo, mở «▸ Nhật ký» ở cuối tab, chụp các dòng «⚠ … Retrying …» / «· thử: …» gửi lại để biết máy chủ đang làm gì.",
    ]),
    ("2.5.53", [
        "SỬA: tải Bilibili báo «[download] Got error: 522077 bytes read, … more expected» (IncompleteRead) rồi dừng. Đây là máy chủ Bilibili CẮT KẾT NỐI giữa chừng (hay gặp ở nút CDN chậm), không phải link hỏng. Giờ khi gặp lỗi kiểu này (cả các trang khác ngoài YouTube/Douyin), sau khi yt-dlp tự thử lại, Auto Studio TỰ THỬ TIẾP bằng 3 cách ổn định hơn, nối tiếp phần đã tải: (1) đoạn nhỏ 1 MB, 1 luồng; (2) ép IPv4 + đoạn 512 KB (một số nút CDN lỗi qua IPv6); (3) ép IPv4, tải liền một mạch. Bilibili cũng được thử lại nhiều lần hơn (25 lần, thời gian chờ 30 giây) ngay từ lần đầu. Nhật ký ghi rõ cách nào đang thử và cách nào tải được.",
        "Nếu thử hết mà vẫn đứt: thông báo lỗi chỉ rõ việc nên làm (đổi «Tăng tốc» sang «Thường», tắt «Dùng cookie khi tải», đổi mạng / bật tắt VPN, hoặc «Thử lại các mục lỗi» sau ít phút — phần đã tải được giữ lại). CHƯA kiểm chứng được với Bilibili thật (chỉ test giả lập), nên nếu vẫn lỗi hãy gửi dòng nhật ký «· thử: …».",
    ]),
    ("2.5.52", [
        "SỬA (tab Tải video): thêm link xong không thấy dòng nào hiện trong danh sách, trong khi số «tổng» vẫn tăng và có mục «đang chờ». Nguyên nhân: ô «Hiện:» đang để «✔ Đã lưu» (hoặc «✘ Lỗi» / «❚❚ Tạm dừng») nên mục mới (trạng thái Chờ) bị bộ lọc ẩn đi. Giờ thêm link bằng «Thêm vào danh sách», «Hàng loạt», «Nhập tệp .txt» hay chuyển từ «Quét bộ Douyin» đều TỰ chuyển ô «Hiện» về «Tất cả» khi bộ lọc đang ẩn mục mới, và cuộn tới dòng vừa thêm. Bộ lọc vẫn giữ nguyên nếu nó vốn đã hiện mục mới (vd «⏳ Đang tải / chờ»).",
        "Lưu ý: thêm link vào danh sách KHÔNG tự tải — mục ở trạng thái «Chờ» sẽ chỉ tải khi bấm «Tải / Tiếp tục tất cả» (hoặc chuột phải → Tải). Bản này gồm cả sửa lỗi YouTube «Requested format is not available» của 2.5.51.",
    ]),
    ("2.5.51", [
        "SỬA: tải YouTube báo «Requested format is not available» (YouTube không trả định dạng nào cho video, thường kèm cảnh báo «Only images are available»). Giờ khi gặp đúng lỗi này Auto Studio TỰ THỬ LẠI trước khi báo lỗi: (1) bỏ cookie (cookie hết hạn / bị YouTube đổi thường làm mất hết định dạng), (2) đổi sang client Android VR + TV (không cần cookie), (3) TV + web_safari có cookie, (4) iOS + web di động. Cách nào lấy được định dạng thì tải luôn bằng cách đó và ghi vào nhật ký. Lỗi khác (video riêng tư, giới hạn tuổi, mất mạng…) vẫn báo ngay, không thử vòng vèo. Bấm «Dừng» là dừng cả chuỗi thử.",
        "Nhật ký tải giờ hiện cả CẢNH BÁO thật của yt-dlp về cookie / JavaScript runtime / PO token / định dạng (trước đây bị ẩn nên không biết vì sao lỗi). Nếu thử hết mà vẫn không được thì thông báo chỉ rõ việc cần làm: bấm «Xóa» rồi «Quét cookie» lại, hoặc cập nhật yt-dlp. CHƯA kiểm chứng được với YouTube thật (chỉ test giả lập); YouTube đổi cách chặn liên tục nên không bảo đảm 100%.",
    ]),
    ("2.5.50", [
        "TẢI VIDEO: ô danh sách tải giờ CAO HƠN NHIỀU (không còn bị khóa ở khoảng 5 dòng). Hai khung «Lưu & chất lượng» và «Cookie» gập lại mặc định thành một dòng tóm tắt («Lưu vào … · chất lượng · tải cùng lúc … · cookie: bật/tắt») nên danh sách chiếm phần chiều cao đó (thêm khoảng 330 px, cửa sổ cao ~900 px hiện được khoảng 17 dòng). Cần đổi thư mục, chất lượng hay cookie thì bấm nút «▸ Thiết lập tải» để mở ra (nhớ trạng thái mở / gập cho lần sau). Cửa sổ thấp thì vẫn còn tối thiểu 8 dòng và cuộn được cả trang.",
    ]),
    ("2.5.49", [
        "MỚI: SmartCut (cả «Cắt đều theo thời lượng» lẫn «Cắt theo lời review») — tạo project CapCut xong mà CapCut đang mở thì không còn phải tự thoát vào lại (CapCut chỉ làm mới danh sách khi khởi động lại hoặc khi vào rồi thoát một project có sẵn — đây là cách của CapCut, không phải lỗi riêng một chế độ): Auto Studio hỏi «Đóng CapCut và mở lại ngay?», nếu đồng ý sẽ đóng CapCut (CapCut tự lưu bản nháp), ghi lại project vào danh sách rồi mở lại CapCut. Có ô «tự đóng/mở lại, không hỏi» trong cài đặt «Cắt đều» (áp dụng cả hai chế độ). Nếu CapCut chưa chịu tắt (đang hỏi lưu) thì hỏi riêng có ép tắt hay không, không tự ép. CapCut chỉ đọc danh sách project lúc khởi động nên cách này mới chắc chắn hiện ngay. CHƯA kiểm chứng được trên CapCut thật (chỉ test giả lập).",
        "TẢI VIDEO: ô danh sách tải giờ tự giãn theo chiều cao cửa sổ và có thanh cuộn riêng — cuộn thẳng trong danh sách, không cần kéo thanh cuộn của cả trang. Ô «Nhật ký» thu gọn thành nút «▸ Nhật ký» ở dưới (bấm để mở).",
    ]),
    ("2.5.48", [
        "SỬA: bộ dài (vd 167 video) chỉ lấy được vài tập và đánh số sai (Douyin chỉ vẽ một phần danh sách trên trang). Auto Studio báo cho tiện ích TỔNG SỐ TẬP của bộ; nếu tiện ích gom được ít hơn 90% thì tự lấy ĐỦ danh sách tập, đúng thứ tự, bằng API «tập của bộ» của Douyin, gọi qua chính trang đang mở (SDK của trang tự ký). Cần tiện ích YT Cookie Exporter 2.5.6.",
        "Nếu vẫn thiếu, thông báo ghi rõ chi tiết (ví dụ lỗi của API) để gửi lại cho tác giả.",
    ]),
    ("2.5.47", [
        "SỬA: bấm Quét mà không thấy cửa sổ nào hiện ra. (1) Tiện ích 2.5.5 trả cửa sổ quét về dạng HIỆN LÊN TRƯỚC như cũ (2.5.2–2.5.4 mở «không giành focus», trên Windows dễ nằm sau Auto Studio nên không thấy). (2) Nếu trình duyệt đã chọn (vd Cốc Cốc) KHÔNG có tiện ích mà trình duyệt khác (vd Chrome) có tiện ích đang chạy, Auto Studio tự chuyển việc sang trình duyệt đó và báo rõ trên dòng trạng thái, thay vì chờ mãi rồi hết hạn.",
        "Cần tiện ích YT Cookie Exporter 2.5.5.",
    ]),
    ("2.5.46", [
        "SỬA LỖI: chọn «Cốc Cốc» (hoặc Brave) mà bấm Quét vẫn báo «Chưa thấy tiện ích trong Cốc Cốc» và không mở gì. Nguyên nhân: Cốc Cốc nay dùng User-Agent giống hệt Chrome nên tiện ích trong Cốc Cốc tự khai là «Chrome». Giờ Auto Studio nhận ra trình duyệt theo TIẾN TRÌNH đang gọi (Windows: netstat + tasklist), không tin User-Agent; nên giao đúng việc cho tiện ích trong Cốc Cốc / Brave / Edge / Chrome đã chọn. Nếu không tra cứu được thì «Chrome» được chấp nhận cho Cốc Cốc / Brave.",
        "Khi không thấy tiện ích trong trình duyệt đã chọn, thông báo cho biết hiện đang thấy tiện ích ở trình duyệt nào khác.",
        "Tiện ích 2.5.4: quét danh sách bộ chỉ bấm tab 合集; có bộ rồi thì dừng, không nhảy sang tab 短剧 / 作品 nữa (chỉ thử 短剧 khi 合集 trống).",
    ]),
    ("2.5.45", [
        "THÊM ô «Thu nhỏ cửa sổ quét xuống thanh tác vụ» ở thẻ «🔎 Quét bộ Douyin»: bật lên thì cửa sổ Douyin do tiện ích mở ra ở dạng thu nhỏ. Cần tiện ích YT Cookie Exporter 2.5.3 trở lên. Chrome có thể làm chậm / dừng trang đang thu nhỏ — nếu quét đứng hình thì tắt ô này. Gặp captcha: cửa sổ tự hiện lại để bạn giải (không tự giải).",
        "Tiện ích 2.5.2+: cửa sổ quét mặc định không giành focus, nhỏ hơn, không che màn hình đang làm việc.",
    ]),
    ("2.5.44", [
        "SỬA: bấm «Quét» khi trình duyệt đã chọn (vd Cốc Cốc) ĐANG MỞ SẴN thì Auto Studio KHÔNG mở thêm cửa sổ trình duyệt nữa, chỉ chờ tiện ích trong chính trình duyệt đó nhận việc. Chỉ mở trình duyệt khi nó chưa chạy. Nút «🌐 Mở trình duyệt» cũng vậy.",
        "Tiến trình tải (Tải x/y • đang tải • chờ • lỗi + thanh %) nằm ngay BÊN CẠNH nút tải của từng bộ.",
        "Sửa lời nhắc: đăng nhập Douyin KHÔNG bắt buộc (trang công khai vẫn quét được); chỉ cần trình duyệt có tiện ích. Đăng nhập chỉ cần khi Douyin yêu cầu / hỏi captcha.",
    ]),
    ("2.5.43", [
        "THÊM ở thẻ «🔎 Quét bộ Douyin» (trong mục Tải video): mỗi bộ hiện ẢNH BÌA + TÊN GỐC ở trên; bên dưới là danh sách video GỌN (mỗi video 1 ô tick nhỏ, xếp lưới để thấy hết, không phải cuộn nhiều). TẬP GỘP có ô tick riêng (mặc định không tick) để đưa / không đưa vào tệp .txt và danh sách tải. Trailer (~20 giây) bị bỏ qua. Chỉ lấy ảnh bìa bộ, không lấy ảnh từng video.",
        "THÊM nút «⬇ Tải bộ này» và «⬇ Tải các bộ đã lấy» ngay tại thẻ Quét: tải luôn, DÙNG CHUNG cấu hình ở thẻ «Tải video» (thư mục lưu, chất lượng, cookie, tốc độ, tải cùng lúc…). Tiến trình (hoàn tất / đang tải / chờ / lỗi) + thanh % hiện ngay BÊN CẠNH nút tải của từng bộ; bấm lại để tạm dừng / tải tiếp. Có «📂 Mở thư mục» và «⚙ Đổi cấu hình tải». Vẫn có «➜ Sang thẻ Tải» nếu chỉ muốn đưa vào danh sách, chưa tải.",
        "THÊM ô «Trình duyệt quét» (Chrome / Edge / Cốc Cốc / Brave hoặc Tự động) + nút «🌐 Mở trình duyệt»: bấm «Quét» là Auto Studio TỰ MỞ trình duyệt đã chọn (nếu chưa chạy) rồi tiện ích quét; việc chỉ giao cho tiện ích trong ĐÚNG trình duyệt đã chọn (mỗi người đăng nhập Douyin ở một trình duyệt khác nhau). Cửa sổ quét tự đóng khi xong, trình duyệt của bạn vẫn mở.",
        "Có thanh tiến trình khi quét danh sách bộ / lấy link, và báo số video của từng bộ (theo Douyin trước khi lấy link, số thật sau khi lấy).",
        "CẦN tiện ích YT Cookie Exporter bản 2.5.1 trở lên (Reload ở chrome://extensions; bấm «Cấp quyền Douyin» một lần để tiện ích đọc được ảnh bìa).",
        "Đã kiểm bằng Chrome thật + trang Douyin giả + cầu nối thật, và chạy giao diện Tk thật (Linux, màn hình ảo) với dữ liệu mô phỏng. CHƯA thử với Douyin thật và CHƯA chạy trên Windows. Nếu gặp lỗi, gửi nội dung thông báo lỗi / ảnh chụp.",
    ]),
    ("2.5.42", [
        "THÊM thẻ «🔎 Quét bộ Douyin» ngay trong mục Tải video, nằm bên PHẢI thẻ «📥 Tải video». Dán link KÊNH (douyin.com/user/…) hoặc BỘ SƯU TẬP (douyin.com/collection/…) → bấm Quét → hiện danh sách các bộ từ trên xuống, mỗi bộ ghi TÊN GỐC (đúng tên Douyin) và số tập. Mỗi bộ có nút «⬇ Lấy link bộ này» và «➜ Sang thẻ Tải»; có thể tick nhiều bộ rồi «Lấy link các bộ đã chọn» (làm lần lượt từng bộ) và «Chuyển các bộ đã lấy sang thẻ Tải».",
        "Việc quét + lấy link tải trực tiếp do tiện ích YT Cookie Exporter (bản 2.5.0 trở lên, trong trình duyệt đã đăng nhập Douyin) làm. Việc TẢI vẫn do Auto Studio làm ở thẻ «Tải video» (tải song song, nối tiếp khi đứt), không tải bằng trình duyệt.",
        "Danh sách bộ chỉ ghi tên gốc; «Tập NN» chỉ ghi khi lấy link: «Tên gốc - Tập 01», «Tập 02»… (lấy số tập của chính Douyin trong bộ, đúng thứ tự dù trang xếp ngược). Dán thẳng link 1 bộ thì tự lấy link luôn.",
        "Mỗi bộ lấy link xong tự lưu 1 tệp .txt (link + tên + link tải trực tiếp) vào «Danh sách quét» trong thư mục lưu video (nút «💾 .txt» lưu lại); dùng lại bằng «Nhập tệp .txt». Link tải trực tiếp sống khoảng 3 giờ.",
        "Nút ⚙ ở thẻ Quét: lấy cả TẬP GỘP (全集 / 完整版 / «1-10集») và/hoặc TRAILER hay không. Mặc định TẮT; tập gộp / trailer bị bỏ qua sẽ được báo số lượng. Tập gộp đặt tên «Tên gốc - Gộp 01-10».",
        "Cầu nối chỉ chạy trong máy (127.0.0.1, cổng 47653), mỗi yêu cầu phải có tiêu đề riêng và đến từ tiện ích trình duyệt — trang web khác không điều khiển được. Chỉ nhận danh sách link + tên, không nhận cookie.",
        "SỬA thẻ Tải video: khung «Danh sách tải» cao theo cửa sổ (trước cố định ~3 video), thẻ video mỏng hơn.",
        "CHƯA thử với Douyin thật và CHƯA chạy giao diện Tk thật ở máy phát triển: đã kiểm bằng Chrome thật + trang Douyin giả + cầu nối thật (liệt kê bộ của kênh / của 1 bộ, lấy link 1 bộ, hủy, tập gộp) và kiểm logic thẻ bằng widget giả. Nếu gặp lỗi, gửi nội dung thông báo lỗi.",
    ]),
    ("2.5.41", [
        "SỬA tab Tải video: dán link máy chủ video của Douyin (dạng https://v3-web.douyinvod.com/...) giờ tải được. Trước đây tool chỉ coi là Douyin khi link có «douyin.com», nên link này bị đem tải như trang web thường và bị máy chủ từ chối.",
        "Link dạng này được tải thẳng bằng đường «link trực tiếp» (có Referer Douyin, tải song song như các tập có link trực tiếp), không hỏi trang Douyin nên không dính captcha. Dòng «video_1: link» trong tệp .txt vẫn lấy «video_1» làm tên; link không kèm tên thì tự đặt tên douyin_xxxx.",
        "Link loại này chỉ sống khoảng 3 giờ kể từ lúc lấy. Hết hạn thì tập báo lỗi 403/mã 22: lấy lại link mới.",
    ]),
    ("2.5.40", [
        "SỬA tab Tải video, Douyin: các tập CÓ link tải trực tiếp (dán từ extension, cột thứ 3 của «Hàng loạt») nay tải tối đa 8 tập cùng lúc thay vì 3. Nguyên nhân «để Không giới hạn mà vẫn tải từng ít tập»: bản 2.5.38 giới hạn cứng Douyin ở 3 tập cùng lúc để khỏi bị chặn hàng loạt.",
        "Tập KHÔNG có link trực tiếp (tool phải hỏi trang Douyin) vẫn giữ 3 tập cùng lúc như cũ, và hai nhóm không giành lượt của nhau. Mỗi tập vẫn 4 kết nối; đứt giữa chừng vẫn tự nối tiếp.",
        "SỬA chế độ «Siêu tốc (aria2c)»: thanh % và tốc độ không nhảy dù file vẫn tải, vì code đọc dòng tiến trình của aria2c đòi «số/số(%)» sát nhau trong khi aria2c luôn in thêm chữ «B» (và Ki/Mi/Gi). Nay đọc được mọi dạng (1048576B/20971520B(5%), 400.0KiB/33MiB(1%)...).",
        "Lỗi aria2c nay kèm lời giải thích tiếng Việt: mã 22 = «máy chủ từ chối (HTTP 403/404): thường do link tải đã hết hạn hoặc bị chặn», ngoài ra mã 2, 3, 6, 9, 16, 17, 19, 24, 29.",
        "CHƯA thử với Douyin thật và CHƯA thử với aria2c thật (máy chủ phát triển không cài được aria2c): đã kiểm bằng aria2c giả in đúng định dạng có chữ B, và giả lập đúng 8 tập cùng lúc, tập có link trực tiếp không bị 3 tập hỏi-trang chiếm lượt. Nếu thấy lỗi ngắt kết nối hàng loạt trở lại thì báo để hạ về 4–5.",
    ]),
    ("2.5.39", [
        "SỬA tab Tải video: tải lại tập đã có file CÙNG TÊN nay THAY file cũ thật sự (tải mới về file tạm, xong mới thay) thay vì báo «Hoàn tất» ngay mà không tải gì. Tải dở / lỗi giữa chừng thì file cũ vẫn còn nguyên.",
        "THÊM công tắc «Ghi đè file trùng tên» (mặc định BẬT) ngay dưới ô Chất lượng / Tăng tốc. TẮT thì gặp file cùng tên sẽ bỏ qua và ghi rõ vào nhật ký. File cũ đang mở ở trình phát video thì báo rõ «đóng trình phát rồi tải lại».",
        "Ghép hình + tiếng / đổi MP3 nay ghi ra file tạm rồi mới thay file cũ (trước đây ffmpeg ghi thẳng đè lên file cũ, lỗi giữa chừng là mất cả file cũ). Chưa thử với Douyin thật; đã kiểm bằng giả lập (16 test).",
    ]),
    ("2.5.38", [
        "SỬA tab Tải video: tải Douyin không còn rớt hàng loạt ở phần cuối danh sách (đã tải xong 102/126 tập thì 24 tập còn lại báo «Fresh cookies»). Cookie mới KHÔNG phải nguyên nhân: Douyin chặn khi dồn nhiều yêu cầu cùng lúc (trước đây mỗi tập mở 16 kết nối, «Tải cùng lúc: Không giới hạn» thì hàng chục tập chạy một lượt) và câu «Fresh cookies» là yt-dlp báo sai.",
        "Tải Douyin nay chỉ chạy tối đa 3 tập cùng lúc, mỗi tập 4 kết nối, các lần lấy thông tin cách nhau ~0,7 giây (dù «Tải cùng lúc» để không giới hạn; YouTube, Bilibili… không bị ảnh hưởng). Tập đến lượt sau sẽ tự chờ.",
        "Đứt giữa chừng thì tự nối tiếp phần đã tải (tối đa 3 lần); trang share bị chặn tạm thời thì thử lại 3 lần, lần cuối dùng ttwid ẩn danh. Link trực tiếp từ extension lỗi thì KHÔNG chuyển sang yt-dlp nữa (yt-dlp không tải được Douyin) mà hiện đúng lý do (ví dụ «HTTP Error 403»); link thường vẫn thử yt-dlp nhưng cột lỗi hiện lý do thật của cách trực tiếp, không còn câu «Fresh cookies».",
        "CHƯA thử với Douyin thật (máy chủ phát triển không vào được Douyin): đã kiểm bằng giả lập giới hạn 3 tập, nối tiếp khi đứt, hiện đúng lý do, hủy khi đang chờ lượt, ttwid ẩn danh. Cách lấy ttwid ẩn danh dựa trên mô tả của người khác, chưa kiểm chứng. Nếu vẫn lỗi, nhật ký (log) ở cuối tab sẽ ghi lý do thật.",
    ]),
    ("2.5.37", [
        "SỬA tab Dịch phụ đề (AI Web Translate): SỐ THỨ TỰ «[10]» không còn nằm trong bản dịch / file SRT / bản đọc TTS. Gemini hay trả «[753] [753] câu gốc ||| [753] bản dịch» (chép cả nhãn ở phần chép lại và ở bản dịch); trước đây nhãn ở bản dịch bị ghi luôn, và nhãn ở phần chép lại làm tool tưởng AI không chép đúng câu gốc (log «AI không chép lại đầu câu gốc…»). Giờ số và mốc giờ CHỈ để khớp đúng dòng, bị gỡ khỏi mọi bản dịch (kể cả dòng «cần xem» còn chữ Trung).",
        "Bản dịch đã lưu bởi bản cũ có dính «[số]» tự được dọn khi mở lại; prompt gửi AI dặn thêm «[số] chỉ viết một lần ở đầu dòng, bản dịch không ghi lại [số] / mốc giờ». Nhãn có chữ như «[Cười]» và «[5]» nằm giữa câu được giữ nguyên.",
        "Thử bằng đúng định dạng Gemini trong ảnh của bạn: bản 2.5.36 ra «[753] Ba vị…» và coi AI «không chép đúng», bản này ra «Ba vị…» và đối chiếu bình thường. CHƯA thử với Gemini thật và trên Windows. Dòng đã có «[số]» sẵn trong bảng của phiên dịch đang chạy: mở lại tệp (hoặc «Dịch lại câu còn sót») để được dọn.",
    ]),
    ("2.5.36", [
        "SỬA danh sách model Gemini ở tab Dịch phụ đề SRT (AI Web Translate): trước đây ô Model hiện TÊN CHẾ ĐỘ tiếng Việt («Trả lời nhanh», «Lập trình & phân tích»…) và làm rơi «4 Hydrogen» (tên «Trợ giúp hằng ngày» bị bộ lọc coi là mục Trợ giúp) nên không chọn được. Giờ tool đọc đúng DÒNG TÊN MODEL trong menu: «3.5 Flash-Lite», «4 Hydrogen», «4 Argon», «4 Carbon» (mục «Cấp độ tư duy» là menu con, không phải model, vẫn bị bỏ).",
        "Danh sách đã lưu bởi bản 2.5.35 (sai tên) tự bị bỏ và đọc lại từ trang; danh sách có sẵn của Gemini chỉ còn 4 model thật (bỏ các nhãn chung Pro / Flash / Nhanh / Tư duy). Model khác thì gõ thẳng tên vào ô Model.",
        "Thử trên trang giả lập có trình duyệt thật (mỗi mục 2 dòng: tên chế độ tiếng Việt + tên model, giống menu Gemini): đọc đúng 4 tên, chọn và xác nhận được cả «4 Hydrogen». CHƯA thử trên trang Gemini thật và trên Windows.",
    ]),
    ("2.5.35", [
        "THANH LOADING lúc mở app: bấm mở là hiện ngay màn hình khởi động có thanh tiến độ DÀY, BO GÓC, MÀU CHUYỂN DẦN (xanh chàm → tím → hồng → cam → xanh ngọc) kèm phần trăm và tên bước đang nạp; nạp xong mới hiện cửa sổ chính (không còn khung trắng trống lúc chờ). Mở tab lần đầu cũng có thanh «Đang tải tab…».",
        "Tab Dịch phụ đề SRT, mục AI Web Translate: danh sách model TỰ CẬP NHẬT theo trang. Tool mở menu chọn model trên trang (bằng session đã đăng nhập), đọc đúng các model trang đang cho chọn rồi nạp vào ô Model; bỏ các mục không phải model (vd «Cấp độ tư duy» của Gemini là menu con). Làm cho cả Gemini, ChatGPT, Claude, Copilot (DeepSeek web không có menu model nên vẫn gõ tay).",
        "Khi nào cập nhật: (1) mở tab Dịch mà danh sách cũ hơn 12 giờ thì tự đọc lại, chạy ngầm, có thanh chờ cạnh ô Model (tắt được bằng ô «Tự cập nhật khi mở tab»; chưa đăng nhập thì bỏ qua, không bật cửa sổ bắt đăng nhập); (2) nút «⟳ Cập nhật model» (trang đang chọn) và «Cả 5 trang»; (3) mỗi lần dịch tool mở menu model thì lưu luôn danh sách thật của trang. Bấm «Bắt đầu dịch» lúc đang tải model thì tool chờ tải xong rồi TỰ dịch.",
        "Gemini mới: có sẵn 4 Hydrogen, 4 Argon, 4 Carbon, 3.5 Flash-Lite (bỏ 3.1 Pro, 3.8 Flash đã hết trên trang). Model đang chọn mà trang không còn thì tool báo rõ «KHÔNG còn trong menu» và liệt kê các model trang đang có; khi dịch không chọn được model cũng ghi rõ menu trang đang có gì (vẫn DỪNG, không dịch nhầm bằng model khác).",
        "Gõ tay tên model: chọn trong menu rồi XÁC NHẬN như cũ; chữ tự gõ không còn bị đưa vào địa chỉ trang (ChatGPT trước đây có thể âm thầm đổi sang model khác khi tên sai).",
        "Thử trên trang giả lập có trình duyệt thật (menu kiểu Gemini / ChatGPT / Claude): đọc đúng danh sách, chọn đúng và xác nhận «4 Carbon», model biến mất thì báo đúng. CHƯA thử trên Gemini / ChatGPT / Claude thật và trên Windows; nếu menu thật khác, gõ tay tên model vào ô Model vẫn dùng được.",
    ]),
    ("2.5.34", [
        "Sửa lỗi tab Dịch: báo «sót» / tô vàng SAI dù Gemini đã dịch hết sang tiếng Việt. Từ nay CHỈ báo sót khi dòng chưa có chữ Việt (AI bỏ dòng, hoặc dòng chỉ có ký tự / tiếng cảm thán AI không trả) hoặc bản dịch còn chữ Trung / còn nguyên câu ngoại ngữ. Dòng đã có bản dịch tiếng Việt thì ghi nhận luôn, không tô vàng, không gửi bù.",
        "Nguyên nhân: tool tự đánh giá «độ hợp lý» của bản dịch (dài ngắn lệch so với câu gốc, MẤT SỐ trong câu gốc). Câu gốc ghi `5,000`, `100`, `200` mà Gemini viết «năm ngàn quan», «một trăm quan», «hai trăm lượng» thì bị coi là mất số → không ghi, báo thiếu rồi gửi bù lặp lại, lần nào Gemini cũng viết thế. Các kiểm tra này nay chỉ còn là ghi chú nội bộ, không còn chặn bản dịch.",
        "Lỗi thứ hai gây «không dịch được» ở những dòng như `啊 1,000贯`: Gemini chép đúng 4 ký tự đầu «啊 1,» nhưng tool bỏ dấu câu và khoảng trắng nên chỉ còn 2 ký tự, bị coi là «chép quá ngắn» → từ chối mãi, dòng nào mở đầu bằng tiếng cảm thán / dấu câu (啊 嗯 哎 唉 …) cũng dính. Nay phần chép chỉ còn ngắn vì dấu câu thì vẫn khớp đúng đầu câu gốc; chép chỉ còn 1 ký tự thì dùng số thứ tự.",
        "Bản dịch tạm (tô vàng) lưu từ các bản cũ: dòng đã có chữ Việt sạch, không còn chữ Trung thì được nhận luôn khi mở lại tệp, không cần dịch lại. Dòng chỉ là tiếng cảm thán (啊 嗯 …) AI không trả cũng được điền bằng từ điển và tính là đã dịch (trước đây tô vàng báo sót).",
        "Lượt gửi bù: AI chép đầu câu gốc lệch chữ (đổi số Hán thành chữ số, gián thể / phồn thể…) nhưng không khớp dòng nào khác thì tin số thứ tự AI ghi, khỏi gửi đi gửi lại. Vẫn giữ: đối chiếu dòng theo đầu câu gốc ở lượt đầu, tự đổi lại cặp dòng liền kề bị đảo rõ ràng, bỏ dòng AI trả thừa / mốc giờ mâu thuẫn.",
        "Thử trên Gemini giả lập (60 dòng, 12 dòng có số, số viết bằng chữ; hoặc bản dịch ngắn hơn câu gốc; hoặc chép sai đầu câu): bản 2.5.33 báo sót 12 đến 60 dòng, bản này nhận đủ 60/60. Trường hợp sót THẬT (AI bỏ dòng, để lại chữ Trung) vẫn được phát hiện: dòng bị bỏ được gửi bù, dòng còn chữ Trung tô vàng. CHƯA thử với Gemini thật.",
        "«Cách đọc» chỉ còn HAI lựa chọn: 1. SAMI và 2. Cách cũ. Bỏ «Tự động» (SAMI trước, hỏng thì lùi về cũ): máy nào bị chặn thì lùi về đường kia vẫn bị chặn, chỉ tốn thêm thời gian chờ. Chọn SAMI là chỉ dùng SAMI, chọn Cách cũ là chỉ dùng đường cũ (gom lô 20 câu, cần mã máy), không tự đổi qua lại. Mặc định là SAMI; cài đặt cũ đang để «Tự động» (hoặc tts_mode.txt / biến AUTOSTUDIO_TTS_MODE ghi auto) được đổi thành SAMI khi mở bản này, đang để «Cũ» thì giữ nguyên.",
        "SmartCut «Cắt đều theo thời lượng» (và cả «cắt theo lời review»): project CapCut nay được dựng ở thư mục TẠM cạnh thư mục project, có draft_id riêng và đường dẫn đích ngay từ đầu, xong hẳn mới ĐỔI TÊN cả thư mục vào thư mục project của CapCut rồi ghi vào danh sách. Trước đây thư mục xuất hiện ngay lúc bắt đầu dựng chỉ với tệp mẫu của pycapcut (cùng một id mẫu cho mọi project, chưa có nội dung) và đầy đủ dần trong lúc dựng — CapCut đang mở có thể nạp nhầm bản dở dang đó rồi bỏ qua project thật (nghi vấn, tạo nhiều đoạn thì lâu hơn nên dễ dính hơn). Thông báo cuối cùng nay nói đúng kết quả ghi danh sách thay vì lúc nào cũng khẳng định «Đã ghi». CHƯA kiểm chứng với CapCut thật: nếu «Cắt đều» vẫn chưa hiện khi CapCut đang mở thì về trang chủ CapCut; vẫn không hiện thì báo lại kèm dòng trạng thái SmartCut hiện ra sau khi tạo.",
    ]),
    ("2.5.33", [
        "SAMI gửi tới 2000 câu cùng lúc (trước 300): bỏ luôn ô «Câu gửi cùng lúc» trên giao diện — mặc định 2000, máy chủ báo bận / treo thì tự giảm (tối đa chỉnh được tới 3000 bằng biến môi trường AUTOSTUDIO_SAMI_PAR). Mỗi luồng dùng ngăn xếp nhỏ 512 KB khi chạy hàng trăm luồng, và đóng bớt kết nối nhàn rỗi sau mỗi đợt để không treo bộ nhớ. Thử trên máy chủ giả lập: 6000 câu (mỗi câu 1 giây) xong trong ~17 giây với 3000 luồng, không lỗi — chưa thử được với máy chủ CapCut thật nên tốc độ thật phụ thuộc máy chủ và mạng của bạn.",
        "«Cách đọc» (Tự động / SAMI / Cũ) dời lên ngay dưới ô trạng thái API CapCut ở góc phải trên cho dễ chọn.",
        "Làm đẹp ô chọn / ô nhập: ô chọn (Ngôn ngữ, Giọng, Cách đọc, Bộ lọc giọng, Định dạng, Phông chữ) và ô nhập bo tròn, viền sáng lên khi trỏ chuột / đang gõ; ô số Tốc độ / Vol (dB) có nút ▲▼ (giữ chuột = lặp, phím ↑ ↓ vẫn dùng được, gõ sai thì trả về số hợp lệ gần nhất). Các ô chọn / ô số ở tab khác: bỏ ô mũi tên xám vuông, mũi tên hòa vào ô, danh sách thả xuống gọn hơn.",
    ]),
    ("2.5.32", [
        "Chọn CÁCH ĐỌC GIỌNG ngay trên giao diện (mục «Giọng đọc»): Tự động (SAMI trước, hỏng thì dùng chế độ cũ) · SAMI (1 câu/kết nối, không cần mã máy, ít bị chặn) · Cũ (gửi theo lô 20 câu qua common_task, nhanh nhưng cần mã máy và hay bị chặn). Lưu cùng cấu hình; đổi là áp dụng ngay cho lần tạo giọng sau.",
        "SAMI mở NHIỀU kết nối hơn hẳn: ô «Câu gửi cùng lúc tối đa (SAMI)» mặc định 300, chỉnh 8–1000. Khởi đầu 128 rồi tăng ×1,4 mỗi 24 câu thành công; khi máy chủ báo bận / kết nối treo thì giảm ×0,6 nhưng chỉ 1 lần mỗi 6 giây (lỗi của một đợt quá tải đến dồn dập sau khi treo, giảm theo từng lỗi sẽ tụt hết cỡ). Thử trên máy chủ giả lập: 1000 câu (mỗi câu 1 giây) xong trong ~6 giây với 300 luồng.",
        "SmartCut (cả «cắt đều» lẫn «cắt theo lời review») và tạo project TTS: ghi project vào DANH SÁCH của CapCut (root_meta_info.json cùng thư mục project, có sao lưu .bak_autostudio_ngày) và điền thông tin còn trống trong draft_meta_info.json, cấp draft_id mới cho từng project (pycapcut dùng chung 1 id mẫu cho mọi project). Mục đích: CapCut đang mở có thể hiện project mới mà không phải thoát vào lại. LƯU Ý: chưa kiểm chứng được CapCut bản nào nạp lại danh sách khi đang chạy — nếu chưa thấy hãy về trang chủ CapCut, chưa thấy nữa thì mở lại CapCut như trước; CapCut tự ghi đè tệp danh sách khi thoát nhưng khi mở lại nó quét thư mục nên project vẫn còn.",
        "Project SmartCut cũng được hạ phiên bản dữ liệu về 110.0.0 như project TTS (trước đây ghi 140.0.0 theo CapCut 6.7 nên CapCut 4.8 báo «project bản mới hơn» và không mở).",
    ]),
    ("2.5.31", [
        "Tạo giọng qua SAMI nhanh hơn nhiều: số câu gửi cùng lúc khởi đầu 32 và tự tăng tới 64 (trước 20–32). «Chế độ cũ» gửi 20 câu/lô × nhiều lô song song (hàng trăm câu cùng lúc) nên nhanh hơn SAMI vốn chỉ 1 câu/kết nối; muốn gần bằng thì phải nhiều kết nối cùng lúc. Số luồng tự giảm nếu máy chủ báo bận / kết nối treo.",
        "Vòng chờ kết quả viết lại: trước đây mỗi lần có 1 câu xong là quét lại TOÀN BỘ danh sách câu chưa xong (hàng nghìn câu) → luồng chính ngốn CPU và tranh GIL với các luồng đang tải; giờ dùng hàng đợi hoàn thành, chi phí không đổi dù kịch bản dài tới đâu.",
        "Thanh tiến độ hiện thêm tốc độ «x câu/giây» (20 giây gần nhất). Nhật ký ghi MỖI 15 GIÂY khi đang chạy một dòng «SAMI tien do» (câu/giây, số luồng, thời gian nối / chờ tiếng đầu / tổng của mỗi câu, kết nối dùng lại) — xem được ngay giữa lúc chạy, không phải chờ xong.",
        "Máy nào chế độ cũ (common_task, gửi theo lô) vẫn chạy tốt và chưa bị chặn: có thể ép dùng bằng cách tạo tệp tts_mode.txt (nội dung common) trong AutoStudioData; xóa tệp = tự động (SAMI trước).",
    ]),
    ("2.5.30", [
        "Thêm nút «🧹 Xóa cache giọng + log» (mục Tạo giọng cho tệp SRT, cạnh «Mở thư mục»): xóa các câu giọng đã đọc trong cache và log.txt để lần Tạo giọng sau gửi lại TOÀN BỘ câu — dùng để đo tốc độ thật hoặc đọc lại từ đầu. Chỉ xóa tệp cache (tên 32 ký tự + đuôi âm thanh) và log; project và file giọng đã chèn vào project không bị đụng tới. Có hỏi xác nhận, không cho xóa khi đang có việc chạy.",
    ]),
    ("2.5.29", [
        "Đính chính 2.5.28: «chậm dần về cuối» là đọc nhầm — phần đầu nhanh vì là câu ĐÃ CÓ TRONG CACHE; thật sự gửi chỉ 1280/6828 câu, mất 402 giây (~3,2 câu/giây), 0 lỗi. Nên hướng tối ưu là tăng thông lượng gửi thật, không phải chống bị chặn.",
        "Nhật ký giờ ghi MỖI LƯỢT tạo giọng một dòng đo từng bước: số kết nối mới / dùng lại, thời gian trung bình mỗi câu chia ra «nối» (TCP+TLS+websocket), «chờ tiếng đầu» (máy chủ bắt đầu trả âm thanh) và «tổng», thời gian chờ cổng (số luồng) và dung lượng. Gửi dòng «synth_many» này là biết chính xác chỗ nghẽn (mạng, máy chủ hay số luồng).",
        "Số luồng SAMI: khởi đầu 20, tự chỉnh 2–32 (2.5.28 khởi đầu 8, trần 16 — quá dè dặt so với 2.5.27 đã chạy 24 luồng không lỗi).",
    ]),
    ("2.5.28", [
        "Tạo giọng hàng nghìn câu không còn chậm dần về cuối: trước đây MỖI CÂU mở 1 kết nối mới tới máy chủ SAMI (TCP + TLS + websocket) — 6000 câu = 6000 lần bắt tay, tới đoạn cuối máy chủ/mạng bắt đầu bỏ lơ bước bắt tay (lỗi «handshake operation timed out»), mỗi lần chờ 15 giây. Giờ XONG câu nào thì GIỮ kết nối đó cho câu sau (nếu máy chủ không cho dùng lại thì tự phát hiện sau 3 lần, quay về cách cũ, KHÔNG tính là lỗi).",
        "Kết nối treo bước bắt tay chỉ chờ 5 giây (trước 15) rồi nối lại ngay, tối đa 3 lần; liên tiếp lỗi thì tất cả luồng nghỉ 1,5 → 20 giây rồi mới nối tiếp để không dội thêm vào máy chủ đang bỏ lơ. Số luồng SAMI tự chỉnh 2–16 (bắt đầu 8; bản 2.5.27 để 24 cố định trần là quá mạnh tay).",
        "Thời gian «còn ~» tính theo tốc độ 20 giây gần nhất (lấy mức chậm hơn giữa gần đây và trung bình) thay vì trung bình cả đợt — trước đây đoạn cuối chậm vẫn hiện «còn 0:20» cả phút.",
        "Nhật ký ghi thêm số kết nối mới / số lần dùng lại sau mỗi lượt tạo giọng. Tắt dùng lại kết nối: tạo tệp sami_reuse.txt (nội dung 0) trong AutoStudioData.",
    ]),
    ("2.5.27", [
        "Đọc giọng NHANH hơn: đường SAMI nâng từ 8 lên 24 kết nối cùng lúc (tự giảm khi máy chủ báo bận), dùng chung 1 ngữ cảnh SSL (không nạp lại bộ chứng chỉ cho từng câu), TCP_NODELAY, nhớ cấu hình proxy 60 giây. Thử giả lập (độ trễ máy chủ 0,8 giây, 96 câu): 9,7 giây → 4,8 giây.",
        "Hết nhảy sang đường bị chặn: 1 câu SAMI trục trặc giờ được thử lại ngay trên SAMI; chỉ chuyển sang đường common_task khi SAMI hỏng 3 lần liên tiếp VÀ đường đó chưa từng bị chặn. Trước đây câu hỏng → gọi common_task → «shark block» → chờ 60 giây trở lên và dừng cả lô.",
        "SAMI không nhận giọng nào mà common_task cũng từng từ chối (vd 2 giọng Microsoft Hoài My / Nam Minh có trong Voice.json nhưng không phải giọng CapCut) hoặc common_task đang bị chặn: báo giọng không dùng được ngay, không gửi thêm lên CapCut. Không còn dính 60 giây nghỉ chỉ vì kiểm tra 2 giọng này.",
        "«Kiểm tra kết nối» qua SAMI chạy 6 giọng song song (trước 3).",
    ]),
    ("2.5.26", [
        "Project CapCut MỚI do tool tạo giờ mở được trên CapCut 4.8 trở lên. Trước đây thư viện pycapcut ghi phiên bản dữ liệu 140.0.0 (theo CapCut 6.7) trong khi CapCut 4.8 chỉ mở được tới 121.0.0 (đọc từ chính CapCut 4.8 trên máy TUF) nên báo «project tạo bằng bản mới hơn» và không mở. Nay tool ghi 110.0.0 (mốc thư viện gốc đã kiểm chứng): bản 4.8 mở được, các bản 5.x–9.x mở được và tự nâng cấp lên bản của mình. Chỉ đổi 3 nhãn phiên bản, không đụng nội dung track.",
        "Chèn vào project CÓ SẴN thì giữ nguyên phiên bản của project đó như cũ (bản nào tạo thì bản đó vẫn mở được).",
    ]),
    ("2.5.25", [
        "Thêm ĐƯỜNG ĐỌC GIỌNG MỚI qua websocket SAMI — chính là đường CapCut 4.x dùng (xin token ẩn danh rồi nối wss://sami-sg1.byteintlapi.com). Đường này KHÔNG cần mã máy và không đi qua cơ chế chặn «shark» (ret=-6) của đường common_task mà CapCut 9.x dùng. Đã kiểm thử đầy đủ trên máy chủ giả; chưa thể thử với CapCut thật từ nơi viết tool, nên nếu có lỗi nhật ký sẽ ghi dòng «SAMI: …».",
        "Mặc định (auto): dùng SAMI trước; nếu SAMI hỏng hoặc giọng đó SAMI không có thì tự lùi về đường common_task cũ (khi máy có mã máy CapCut). Ép một đường: tạo tệp tts_mode.txt trong AutoStudioData ghi sami hoặc common (hoặc auto).",
        "Máy KHÔNG có mã máy CapCut nay vẫn đọc được qua SAMI (trước đó tool dừng hẳn). Khi SAMI hỏng và đường cũ cũng hỏng, thông báo ghi rõ cả hai nguyên nhân.",
        "Đường SAMI tối đa 8 kết nối cùng lúc (từ 2.5.27: 24); câu dài trên 300 ký tự tự cắt theo dấu câu rồi nối lại. Âm thanh trả về dạng WAV 24 kHz.",
        "Trạng thái «bị chặn» của đường common_task chỉ còn giữ khi cùng phiên bản tool (bản mới tự thử lại từ đầu).",
    ]),
    ("2.5.24", [
        "Nhớ thời gian bị CapCut chặn kể cả khi tắt/mở lại tool (tệp block_state.json trong AutoStudioData, theo mã máy). Trước đây mở lại tool hay bấm «Kiểm tra kết nối» là gửi tiếp dù đang bị chặn — log máy TUF ghi hơn 2.600 yêu cầu bị chặn, làm thời gian chặn kéo dài.",
        "Thời gian nghỉ khi bị chặn dài dần: 1 phút, 2 phút, 5 phút, 15 phút, 30 phút, 1 giờ, 2 giờ, tối đa 4 giờ. Trong lúc nghỉ tool KHÔNG gửi gì lên CapCut (bấm lại cũng không gửi). Hết nghỉ chỉ thử 1 yêu cầu; thành công thì xóa trạng thái. Muốn bỏ trạng thái: xóa tệp block_state.json.",
    ]),
    ("2.5.23", [
        "Chẩn đoán mã máy: mỗi lần mở tool ghi tệp chan_doan_ma_may.txt trong AutoStudioData (liệt kê CapCut ghi dữ liệu ở đâu, bản nào, tệp nào có trường mã). KHÔNG chứa mã máy — mọi dãy số dài đều bị che. Khi tool không đọc được mã trên bản CapCut khác, chỉ cần gửi tệp này.",
    ]),
    ("2.5.22", [
        "Sửa lỗi 2.5.21: CapCut trả ret=1014 «system busy» vì chữ ký request vẫn tính theo pf=3 (Mac) trong khi tiêu đề gửi pf=4 (Windows). Giờ chữ ký dùng đúng pf của thiết bị (Mac vẫn như cũ).",
    ]),
    ("2.5.21", [
        "Tìm được mã máy CapCut 9.x: CapCut không còn ghi device_id vào VeDetector mà ghi mã (tdid) trong thư mục ParfaitServer và đặt tên tệp .pftconfig theo mã đó. Tool giờ đọc cả hai nơi này (kiểm thử trên dữ liệu CapCut thật của máy bạn).",
        "Dùng đúng thông số CapCut PC Windows: pf=4, kênh (Config\\channel), vùng (DeviceRegister), phiên bản (thư mục Apps), hệ điều hành, kiểu máy — thay cho thông số máy Mac của mã chung.",
        "Quét thư mục ParfaitServer / Config / Log / MMKV trước nên không bị hết giờ quét.",
    ]),
    ("2.5.20", [
        "Sửa: câu báo «chưa có mã máy» quá dài, lấp hết khung log. Giờ chỉ 1 dòng ngắn + 1 dòng «đã quét những đâu» (🔎) ngay trong khung log; khung log cao hơn, tự xuống dòng; không lặp lại liên tục.",
    ]),
    ("2.5.19", [
        "Bỏ Nuitka: build.bat giờ đóng gói bằng PyInstaller (vài phút thay vì 15–40 phút) và vẫn tạo zip cập nhật + Setup.exe. Chưa thử trên Windows thật: tự kiểm tra ở cuối báo thiếu gì (vẫn tạo Setup để chạy thử). build_nhanh.bat gộp vào build.bat.",
        "Chỉ dùng mã thiết bị CỦA MÁY: KHÔNG còn tự rơi về mã mặc định dùng chung của thư viện (mã đó nhiều người cùng dùng nên CapCut chặn ret=-6). Không có mã máy thì tool dừng ngay, báo rõ, và KHÔNG gửi gì lên CapCut.",
        "Thứ tự lấy mã máy: nhật ký CapCut → quét dữ liệu CapCut → mã đã nhớ (capcut_identity.json) → device.json → mã đã dùng ở lần trước (khóa trong voice_status.json khác mã chung).",
        "Muốn vẫn dùng mã chung (không khuyên dùng): tạo tệp trống dung_ma_chung.txt trong AutoStudioData (hoặc đặt biến AUTOSTUDIO_ALLOW_SHARED=1).",
    ]),
    ("2.5.18", [
        "Mã thiết bị CỦA MÁY (CapCut PC): ngoài nhật ký VeDetector kiểu cũ, tool quét RỘNG thư mục dữ liệu CapCut (Local + Roaming; bỏ bộ nhớ đệm / dự án) tìm device_id / iid / did ở mọi dạng tệp (URL, JSON, key=value, cả tệp nhị phân) và NHỚ lại ở AutoStudioData\\capcut_identity.json để CapCut đổi cách ghi nhật ký cũng không mất. Đọc tối đa 40 tệp nhật ký (trước 12).",
        "Không tìm được thì nhật ký ghi rõ đã quét bao nhiêu tệp, ở thư mục nào, tệp nào có trường mã thiết bị (đã che số) để biết CapCut ghi ở đâu.",
    ]),
    ("2.5.17", [
        "«Kiểm tra kết nối» không còn báo «Kết nối ổn» sai: chỉ báo ổn khi lần thử này CapCut thật sự trả lời. Mọi yêu cầu không tới được CapCut (sai máy chủ, mất mạng...) thì báo lỗi rõ kèm tên máy chủ; số giọng «dùng được» lấy từ bộ nhớ các lần trước không còn bị tính là ổn.",
        "Tên máy chủ không phân giải được (vd editor-api-vn.capcutapi.com — đã thử thực tế: KHÔNG tồn tại) thì báo thẳng và dặn xóa capcut_host.txt.",
        "Nhật ký ghi rõ vì sao không lấy được mã thiết bị của CapCut PC (thư mục nhật ký CapCut có hay không) khi phải dùng mã mặc định dùng chung.",
    ]),
    ("2.5.16", [
        "Build nhanh: thêm build_nhanh.bat (đóng gói bằng PyInstaller, vài phút thay vì 15–40 phút của build.bat/Nuitka), giống AnimStudio. Chỉ để THỬ / dùng riêng; bản phát hành cho khách vẫn dùng build.bat. Chưa thử trên Windows thật: tự kiểm tra ở cuối sẽ cho biết thiếu gì.",
    ]),
    ("2.5.15", [
        "Lồng tiếng CapCut: thử được máy chủ CapCut khác (vd bản VN) mà không sửa mã: tạo tệp capcut_host.txt (một dòng, vd editor-api-vn.capcutapi.com) trong thư mục AutoStudioData hoặc cạnh chương trình rồi chạy lại. Chỉ nhận *.capcutapi.com qua https; xóa tệp để về máy chủ mặc định (sg). Nhật ký ghi rõ máy chủ đang dùng. Tool chưa kiểm chứng được máy chủ nào ngoài sg.",
        "Thông báo CapCut chặn («shark block») ghi thêm máy chủ đang dùng.",
    ]),
    ("2.5.14", [
        "Lồng tiếng CapCut: khi CapCut trả lỗi chặn «ret=-6 shark block only» (chống lạm dụng) tool DỪNG gửi ngay, không thử lại / chia đôi câu / dội thêm nữa (trước đây một lần bị chặn kéo theo hàng nghìn yêu cầu thừa và bị chặn lâu hơn).",
        "Sau khi bị chặn tool nghỉ 1 phút (lần sau gấp đôi, tối đa 15 phút), rồi chỉ thử 1 yêu cầu một lúc; có 1 yêu cầu thành công mới chạy lại bình thường. Câu đã đọc xong được nhớ nên không phải đọc lại.",
        "Thông báo lỗi nói rõ nguyên nhân và nguồn mã thiết bị đang dùng (CapCut thật trên máy / device.json / mã mặc định dùng chung) và cách xử lý.",
        "Số luồng gửi ban đầu giảm (12 luồng, tối đa 48; lô: 4, tối đa 12) để đợt lớn ít bị CapCut chặn hơn; vẫn tự tăng khi CapCut trả lời ổn định.",
    ]),
    ("2.5.13", [
        "🔢 Đọc tiếng Anh bằng giọng VieNeu (kể cả giọng clone): SỐ TỰ ĐỔI SANG CHỮ TIẾNG ANH trước khi đọc, không có nút nào phải bật. Model VieNeu làm cho tiếng Việt nên số trần trong câu tiếng Anh có thể bị đọc sai. Ví dụ: 2024 → «twenty twenty-four» (năm), 1,250 → «one thousand two hundred fifty», 3.5 → «three point five», 50% → «fifty percent», $5 → «five dollars», $3.50 → «three dollars fifty cents», $2 million → «two million dollars», 1st → «first», 3:30 → «three thirty», 1990s → «nineteen nineties», số dài từ 8 chữ số (điện thoại) → đọc từng số.",
        "Chỉ áp dụng cho câu NHÌN RA là tiếng Anh (không có dấu tiếng Việt / chữ Hán, và có đủ từ ngữ pháp tiếng Anh như the, and, is, of…). Câu tiếng Việt, tiếng Trung và nguồn Microsoft / Azure giữ nguyên số. Câu trộn Việt–Anh có dấu tiếng Việt coi là câu tiếng Việt nên không đổi.",
        "Lưu ý trung thực: số có 4 chữ số từ 1100–2099 chỉ đọc như NĂM khi đứng sau in / since / by / from / tên tháng… (hoặc đầu câu và theo sau là was / is…); còn lại đọc như số thường («1500 units» → «one thousand five hundred units»). Tôi CHƯA biết VieNeu có tự đọc số tiếng Anh đúng hay không (chưa chạy được model thật) — bước này là phòng ngừa, nếu model đã đọc đúng thì cũng không hại gì. Chưa nghe thử giọng thật.",
    ]),
    ("2.5.12", [
        "🎙 Giọng clone TỰ chuyển nguồn: thêm giọng clone từ nguồn Microsoft / Azure thì app tự chuyển sang «Ninh Đôn · VieNeu (offline)» và chọn luôn giọng vừa thêm, không hỏi nữa (giọng clone chỉ chạy được bằng nguồn đó). Nếu đang chọn model Nano thì tự chuyển sang Turbo, vì theo trang thư viện VieNeu bản Nano không clone được. Nhật ký ghi rõ app đã tự đổi gì.",
        "📖 Đọc tiếng Anh: chia câu không còn cắt nhầm sau chữ viết tắt Dr. Mr. Mrs. Ms. Prof. Mt. vs. e.g. i.e. (trước đây «Dr. Smith» bị tách thành hai câu, có khoảng nghỉ giữa chừng). Chỉ áp dụng cho các chữ viết tắt này; tiếng Việt / Trung giữ nguyên cách chia. Chữ viết tắt hay đứng cuối câu (etc. No. St. Jr. a.m. p.m.) cố ý KHÔNG đưa vào để không nuốt mất ranh giới câu.",
        "Lưu ý trung thực: chưa nghe thử giọng clone đọc tiếng Anh với VieNeu thật (chất lượng phát âm, giọng có bị «Tây ba lô» hay không chưa kiểm chứng); giao diện Tk vẫn chưa bấm thử.",
    ]),
    ("2.5.11", [
        "🧹 Quét hardsub và Lấy sub Jianying / CapCut: LÀM SẠCH GIỜ TRƯỚC KHI GHI .srt để không còn dòng ĐÈ CHỒNG giờ lên nhau. Trước đây sau các lượt «quét lại kỹ» / «nghe lại» / «lượt 2», dòng mới được thêm vào và vài dòng bị kéo dài mốc giờ mà không xử lý chồng giờ → .srt có nhiều dòng đè lên nhau (công cụ soi lỗi SRT báo «chồng giờ» rất nhiều chỗ). Nay: dòng TRÙNG (cùng chữ, hoặc chữ ngắn nằm trọn trong chữ dài khi giờ chồng nhau) được gộp thành 1 dòng giữ chữ đầy đủ hơn; hai dòng khác chữ mà chồng giờ thì dòng trước được cắt bớt đúng chỗ dòng sau bắt đầu (giữ nguyên giờ BẮT ĐẦU của mỗi dòng); hai dòng bắt đầu gần như cùng lúc thì chia đều khoảng thời gian; mỗi dòng dài tối thiểu 0,3 giây khi còn chỗ trống. Không dòng nào có chữ bị mất vì thao tác này. Nhật ký ghi «Làm sạch giờ sub: gộp N dòng trùng, cắt bớt N dòng…».",
        "Quét hardsub: dòng TÌM THÊM ở lượt quét lại kỹ (trong khoảng có tiếng mà lượt 1 chưa thấy chữ) nay chỉ được nằm ở chỗ CHƯA CÓ dòng nào; phần chồng lên dòng đã có bị cắt bỏ, dòng nằm trọn trên dòng đã có (hay là «dòng ma»: chữ ngoài vùng sub, logo, chữ lặp) bị bỏ. Thứ tự giành chỗ: dòng ít chồng nhất, rồi dòng đọc chắc hơn. Cách quét (đủ mọi đoạn có tiếng, đối chiếu giọng nói, quét lại kỹ chỗ sót) giữ nguyên.",
        "🎙 Trình đọc văn bản: THÊM GIỌNG CLONE và ĐẶT TÊN THEO Ý. Nút «＋ Thêm giọng clone» nay hiện ở mọi nguồn giọng (trước đây chỉ khi chọn nguồn Ninh Đôn · VieNeu): chọn file mẫu 3–8 giây (wav, mp3, m4a, flac, ogg, aac… hoặc cả video — app tự lấy tiếng, đổi sang WAV mono 24 kHz và cắt còn tối đa 12 giây đầu; cần ffmpeg cho định dạng khác wav) → hộp thoại hỏi TÊN giọng (mặc định là tên file, gõ tên khác tuỳ ý, có dấu tiếng Việt) → lưu lại: lần mở sau giọng vẫn còn (ghi trong voices.json + thư mục ref). File mẫu ngắn hơn 2 giây bị từ chối kèm lý do; tên trùng thì hỏi ghi đè; tên trùng giọng có sẵn («Ninh Đôn») thì bắt đặt tên khác. Giọng clone chạy bằng nguồn «Ninh Đôn · VieNeu (offline)» — thêm từ nguồn khác thì app hỏi có chuyển sang nguồn đó ngay không.",
        "Giọng clone của bạn hiện trong danh sách giọng với dấu ★. Chọn một giọng ★ thì có thêm nút «✎ Đổi tên» (đổi cả tên file mẫu cho khớp) và «🗑 Xóa giọng» (xóa giọng + file mẫu, có hỏi xác nhận). Ghi đè file mẫu của một giọng hoặc xóa rồi thêm lại cùng tên: động cơ VieNeu nạp lại mẫu mới (trước đây trong cùng phiên nó giữ mẫu cũ).",
        "Lưu ý trung thực: phần làm sạch giờ đã chạy thử với dữ liệu giả lập (dòng trùng, chồng giờ, dòng ma) và một video thử với OCR giả — CHƯA thử với OCR thật / máy chủ Jianying thật. Phần giọng clone: logic thêm / đổi tên / xóa đã thử với file wav, mp3, m4a thật và các hộp thoại giả; giao diện Tk (vị trí nút, hộp thoại thật) chưa bấm thử vì môi trường dựng bản không có màn hình — nếu nút nào lệch chỗ hoặc báo lỗi, gửi lại nhật ký.",
    ]),
    ("2.5.10", [
        "🎯 Dịch ĐÚNG DÒNG (cả khi dịch nhiều tab cùng lúc) — vẫn giữ HAI kiểu gửi như cũ: (1) «Số + lời thoại» (không gửi mốc giờ) và (2) «Khối SRT đầy đủ» (số + mốc giờ + lời thoại). Tool TỰ đối chiếu và TỰ gửi bù dòng sai, không có ô nào để bật tắt. Kiểu 1: mỗi dòng AI trả về phải chép lại vài chữ đầu của đúng câu gốc (4 chữ với tiếng Trung / Nhật / Hàn, 12 ký tự với chữ Latin — ngắn để trả lời không chậm) («[622] 他说我们明天 ||| bản dịch»); tool khớp phần chép với câu gốc: khớp → ghi; AI ghi sai số nhưng chép đúng câu của dòng khác → tự xếp về ĐÚNG dòng; chép không khớp dòng nào → KHÔNG ghi, tự gửi bù. Kiểu 2: khớp theo SỐ + MỐC GIỜ: số và mốc giờ phải trùng nhau (số nói dòng A mà giờ là của dòng B → bỏ khối đó, không đoán); AI đánh số lại từ 1 hoặc bỏ số mà mốc giờ đúng → xếp theo mốc giờ; AI dịch mốc giờ đi một đoạn không trùng dòng nào thì khớp theo số. File kết quả luôn dùng mốc giờ GỐC của dòng đã xác nhận, không bao giờ ghi mốc giờ do AI trả.",
        "Kiểm tra thêm độ hợp lý của từng bản dịch: dịch quá ngắn / quá dài so với câu gốc (dấu hiệu AI gộp ý, cắt ý, hoặc đảo nội dung hai dòng liền kề), mất số có trong câu gốc (2024, 3500…) → KHÔNG ghi như bản đạt, gửi bù riêng kèm ngữ cảnh. Cặp dòng liền kề bị đảo rõ ràng (độ dài khớp chéo hơn khớp thẳng rất nhiều) thì tự đổi lại. Hết cách thì giữ tạm và tô vàng để bạn xem lại, KHÔNG coi là đã dịch xong. Nhật ký ghi rõ từng việc đã xử lý.",
        "Kiểu gửi «Khối SRT đầy đủ»: khối có SỐ THỨ TỰ nói dòng A nhưng MỐC GIỜ lại khớp dòng B bị bỏ (không đoán). «Dán bản dịch từ clipboard» cũng dùng cùng bộ đối chiếu.",
        "Lưu ý: AI chép lại vài chữ đầu của câu gốc nên câu trả lời dài hơn chút (ước tính khoảng 20–25%, chưa đo trên Gemini thật); nếu bị cắt giữa chừng (nhật ký báo «bị cắt») hãy giảm «Số câu mỗi lần dịch». Việc đối chiếu trên máy rất nhanh (khoảng 20 ms cho một lô 250 dòng). Hai dòng liền kề bị đảo nội dung nhưng dài gần bằng nhau thì không thể phát hiện bằng độ dài — phần chép câu gốc làm giảm khả năng này chứ không loại bỏ hoàn toàn; đã dịch xong nên liếc lại các dòng tô vàng.",
        "🖥 Mã thiết bị CapCut: nay ƯU TIÊN mã thật của CapCut đang cài trên CHÍNH máy này (đọc từ nhật ký CapCut Windows) trước, rồi mới tới device.json, cuối cùng là mã mặc định dùng chung của thư viện. Trước đây device.json (nếu có) được ưu tiên hơn CapCut trên máy. device.json giờ chỉ dùng khi máy chưa có nhật ký CapCut.",
        "Áp dụng cho cả «Lấy sub Jianying / CapCut» (nhận dạng giọng bằng CapCut quốc tế): trước đây phần này không đọc mã CapCut trên máy mà dùng ngay mã mặc định dùng chung (hoặc device.json); nay dùng cùng thứ tự ưu tiên như Lồng tiếng.",
    ]),
    ("2.5.9", [
        "🎧 Lồng tiếng: SỬA LỖI giọng đọc bị đẩy SỚM so với sóng âm và phụ đề (chỗ không có sóng âm vẫn nghe tiếng đọc) ở file giọng DÀI. Nguyên nhân: nút «Chỉ gộp audio» và file ghép khi bỏ tick «Mỗi câu 1 đoạn riêng» ghi ra mp3 VBR; file có nhiều đoạn im lặng nên kích thước không tỉ lệ với thời gian, CapCut tua tới vị trí bằng ước lượng nên rơi sai chỗ hàng giây (sóng âm vẫn đúng vì được giải mã tuần tự từ đầu). Đo thử: tua theo kích thước file lệch −28…+25 giây, theo bảng TOC của mp3 vẫn lệch 2–7 giây.",
        "«Chỉ gộp audio» nay ghi file WAV (PCM, thời gian = số mẫu / tần số nên chính xác tuyệt đối ở mọi trình phát; nặng hơn mp3, ~2,9 MB mỗi phút). Có kiểm tra chỗ trống ổ đĩa trước khi ghi. Dự án đã gộp bằng bản cũ: bấm «Hoàn tác gộp» rồi gộp lại.",
        "Bỏ tick «Mỗi câu 1 đoạn riêng» khi chèn vào CapCut: file ghép nay là WAV. «Chỉ xuất audio» và trang «Đọc văn bản» giữ định dạng bạn chọn nhưng mp3 nay là CBR 128k không có bảng TOC (kích thước tỉ lệ đúng với thời gian); muốn chính xác tuyệt đối khi đưa vào CapCut cùng phụ đề thì chọn wav.",
    ]),
    ("2.5.8", [
        "🌏 Trình đọc văn bản: ĐỌC ĐƯỢC NHIỀU NGÔN NGỮ. Với nguồn Microsoft online và Azure có thêm ô «Ngôn ngữ» (khoảng 75 ngôn ngữ, ~240 giọng): Tiếng Việt, Anh, Trung (Phổ thông / Đài Loan / Quảng Đông Hồng Kông), Nhật, Hàn, Thái, Indonesia, Hindi, Ả Rập, Nga, Pháp, Đức, Tây Ban Nha, Bồ Đào Nha, Ý… Chọn ngôn ngữ rồi chọn giọng; mỗi ngôn ngữ nhớ giọng bạn chọn lần trước. Giọng tiếng Việt / Anh và cài đặt đã lưu giữ nguyên.",
        "Chia câu đúng cho chữ Hán / Nhật / Hàn: trước đây tiếng Trung, Nhật không có dấu cách sau dấu chấm nên cả đoạn bị gộp thành một khối dài, cắt ngang câu. Nay tách ngay sau 。！？ (và dấu ngoặc đóng 」”), nghỉ giữa câu như tiếng Việt, cắt câu dài ở dấu phẩy 、， và không bao giờ cắt ra đoạn 1–2 chữ. Dấu chấm tiếng Việt / Anh (3.5, example.com) vẫn không bị cắt nhầm. Chữ / số toàn chiều (ＡＢＣ１２３, ｶﾀｶﾅ) được chuẩn hóa trước khi gửi.",
        "Nút «🌐 Làm mới danh sách giọng» (nguồn Microsoft): tải danh sách giọng đang chạy thật từ Microsoft (thêm giọng / ngôn ngữ mới, bỏ giọng đã ngưng) và lưu lại. Azure: bấm «Kiểm tra & lưu» nay tải giọng của MỌI ngôn ngữ (trước chỉ Việt + Anh).",
        "Văn bản không hợp giọng thì nhắc: dán tiếng Trung / Nhật / Hàn… mà đang chọn giọng tiếng Việt (hoặc nguồn VieNeu chỉ đọc Việt / Anh) → hỏi «Đổi sang giọng … rồi đọc?» (Có / Không = vẫn đọc / Hủy). Bấm «Nghe thử» khi ô văn bản trống sẽ đọc một câu mẫu đúng ngôn ngữ của giọng để nghe thử giọng. «Thử nhanh Microsoft» thử cả giọng đang chọn.",
        "🔊 Thanh «Âm lượng» (20–200%) trong mục «Đọc & lưu»: áp dụng cho cả ba nguồn giọng và cả «Nghe thử». Trên 100% có nén mềm ở đỉnh sóng để to lên mà không vỡ tiếng. 100% = giữ nguyên từng byte.",
        "✨ Giao diện tab Trình đọc văn bản làm lại cho mềm mại: thẻ, ô nhập, ô chọn, khung văn bản, thanh cuộn, nút (dạng viên thuốc) và thanh chọn nguồn đều bo tròn thật; nhãn ô chọn nằm phía trên; các thanh trượt thẳng hàng. Chỉ đổi tab này, các tab khác giữ nguyên.",
        "🛠 build.bat: sửa lỗi «[WinError 5] Access is denied … cv2.pyd» khi cài thư viện. Nguyên nhân: một tiến trình python đang chạy (Auto Studio bản dev / lần build trước) giữ file cv2.pyd. Nay build.bat tìm các tiến trình đang giữ thư mục OpenCV, hỏi bạn rồi đóng chúng; nếu pip vẫn lỗi thì tự thử lại một lần sau khi giải phóng.",
    ]),
    ("2.5.7", [
        "🌐 Tab Dịch (dịch bằng trang web): mỗi tab GIỮ NGUYÊN cuộc trò chuyện và gửi lô tiếp theo ngay trong cùng cuộc đó — không còn tải lại trang sau mỗi lô như trước. Chỉ khi một tab đã dịch khoảng 2000 dòng thì mới tải lại tab (mở cuộc trò chuyện mới) để cuộc trò chuyện khỏi quá dài.",
        "Ô mới «Tải lại tab sau (dòng)» trong tab Dịch (mặc định 2000; 0 = tải lại sau mỗi lô như bản cũ). Tab bị lỗi / treo thì lô kế tiếp tự mở trang mới.",
        "🧹 Nút «Xóa Log» ở tab Dịch nay xoá CẢ bản dịch đã nhớ của tệp đang mở (không chỉ log): bấm «Bắt đầu dịch» sẽ dịch lại từ đầu. Trước đây bấm Xóa Log rồi Dịch vẫn báo «đã có sẵn» và xong ngay mà không dịch lại. Nếu có dòng bạn đã sửa tay thì hỏi xác nhận trước khi xoá; đang dịch thì chỉ xoá log. Khi mọi dòng đã có bản dịch nhớ, lần Dịch sau ghi rõ lý do và cách dịch lại.",
    ]),
    ("2.5.6", [
        "🪟 Sửa lỗi treo khi đóng từ taskbar: bấm «Đóng cửa sổ» ở biểu tượng Auto Studio dưới taskbar lúc cửa sổ đang thu nhỏ trước đây làm hộp «Thoát hẳn / Thu nhỏ / Ở lại» bị đặt ra ngoài màn hình (Windows báo cửa sổ thu nhỏ ở tọa độ -32000) nên không thấy hộp, cửa sổ không đóng được cũng không mở lại được (phải khởi động lại máy). Nay cửa sổ tự hiện lại và hộp luôn hiện giữa màn hình, nằm trên cùng.",
        "Bấm «Đóng cửa sổ» nhiều lần liên tiếp chỉ kéo hộp đang mở lên trước, không mở chồng nhiều hộp. Nếu hộp lỗi vẫn có hộp thoại hệ thống dự phòng để thoát được.",
        "Hộp hỏi cập nhật và hộp ủng hộ cũng được sửa tương tự (luôn nằm trong màn hình).",
    ]),
    ("2.5.5", [
        "🔌 Lồng tiếng CapCut tự kết nối: mở ứng dụng là tự kiểm tra các giọng CapCut ở nền, không cần bấm «Quét API». Danh sách chỉ hiện những giọng CapCut thật sự nhận; giọng bị từ chối (TTSInvalidSpeaker) tự ẩn và ghi rõ trong nhật ký.",
        "🚫 Không bao giờ tự đổi sang giọng khác. Giọng bị CapCut từ chối thì báo rõ lý do ngay (không thử lại vô ích); chưa có giọng dùng được thì chặn chạy và nói rõ phải làm gì.",
        "🎧 «Nghe thử giọng» dùng đúng giọng đã chọn. Nút «Kiểm tra kết nối» thử lại toàn bộ giọng của ngôn ngữ đang chọn và báo «N/M giọng dùng được».",
        "🖥 Mã thiết bị: tự đọc từ CapCut đang cài trên CHÍNH máy chạy tool (nhật ký của CapCut Windows) thay cho mã mặc định dùng chung. Mỗi máy dùng mã của CapCut trên máy đó; device.json riêng vẫn được ưu tiên hơn. Máy chưa cài / chưa mở CapCut, hoặc không phải Windows, thì dùng mã mặc định như trước và có hướng dẫn trong thông báo.",
    ]),
    ("2.5.4", [
        "🧹 Hộp thoại hỏi cập nhật nay có ô chọn «Xóa bản cũ sau khi chuyển sang bản mới» ngay lúc bạn đồng ý tải (hiện cả ở hộp thoại báo bản mới lúc mở ứng dụng, lúc bấm «Tải và cài bản mới» và lúc bản mới đã tải xong). Bật = bản đang dùng bị xóa khi bản mới mở lên; tắt = giữ bản cũ để quay lại. Dữ liệu, mô hình đã tải và cài đặt dùng chung nên không mất. Lựa chọn được nhớ cho lần sau. Cập nhật bằng Setup.exe (cài đè) thì không có ô này.",
    ]),
    ("2.5.3", [
        "🔄 Tự cập nhật qua Cloudflare R2: địa chỉ cập nhật đã được ghi sẵn trong chương trình. Mỗi lần tác giả đưa bản mới lên, người dùng mở ứng dụng sẽ được báo và cập nhật (tab «Cập nhật phần mềm»); dữ liệu và mô hình đã tải được giữ nguyên.",
        "🔐 Bản cập nhật phải có CHỮ KÝ của tác giả (cùng khóa với key bản quyền). Tệp update.json không có chữ ký, ký sai hoặc bị sửa thì ứng dụng từ chối — nên dù ai chiếm được chỗ đặt tệp cũng không đẩy được bản giả. Tác giả ký bằng ky_update.bat trong bộ KeyTool.",
        "Kiểm tra bản mới luôn hỏi máy chủ bản mới nhất, không dùng bản update.json cũ nằm trong bộ nhớ đệm của CDN / proxy.",
    ]),
    ("2.5.2", [
        "🗣 Trình đọc văn bản · Ninh Đôn VieNeu: danh sách giọng có sẵn (Adam bựa, Trúc Ly, Thiện Minh, Mai Anh, Hải Đăng…) nay hiện ĐẦY ĐỦ ngay khi mở ứng dụng, không cần bấm tải model trước. Danh sách được lưu lại sau lần tải model (giống danh sách giọng Azure); máy chưa có danh sách mà đã cài môi trường thì tự tải model một lần khi mở ứng dụng để lấy đủ giọng.",
        "Sửa lỗi «Voice '⭐ Adam bựa — Nam · Bắc…' not found. Available: […]» khi đọc bằng giọng có sẵn của VieNeu: trước đây gửi nhãn hiển thị cho thư viện, nay gửi đúng ID giọng.",
    ]),
    ("2.5.1", [
        "🗣 Tab «Ninh Đôn TTS» đổi tên thành «Trình đọc văn bản» và có BA NGUỒN GIỌNG (nút chọn ở mục 1): «Ninh Đôn · VieNeu (offline)» = giọng Ninh Đôn của bạn chạy ngay trên máy như trước (vẫn thêm được giọng từ file WAV); «Microsoft online» = giọng Microsoft Edge (Hoài My, Nam Minh, giọng tiếng Anh…) miễn phí, không cần key, cần Internet; «Azure TTS V1» = giọng Azure Speech (nhập key + vùng, bấm «Kiểm tra & lưu» để tải danh sách giọng của tài khoản). Văn bản được chia đoạn, nghỉ giữa câu / khi xuống dòng, thẻ [nghỉ Xs], tốc độ, xuất MP3 và đặt tên file như cũ cho cả ba nguồn. Thẻ cảm xúc [cười] [thở dài] [hắng giọng] chỉ dùng được với VieNeu nên bị ẩn / bỏ khi đọc bằng Microsoft hoặc Azure.",
        "Giọng Microsoft online: luôn dùng ĐÚNG giọng bạn chọn (không tự đổi giọng). Microsoft chập chờn («No audio was received») thì thử lại, thử đọc từng câu ngắn, rồi tự CHỜ 15 / 30 / 60 / 90 giây và làm tiếp đoạn đó — các đoạn đã đọc xong vẫn nằm trong file, không đọc lại; lỗi 403 (Microsoft đổi cách ký) thì tự tải thư viện edge-tts mới nhất từ PyPI (kiểm tra sha256) rồi đọc lại, không cần build lại. Nút «🔬 Thử nhanh Microsoft» thử từng giọng 1 câu; nút «⟳ Cập nhật edge-tts» cập nhật ngay.",
        "Đã BỎ hai giọng mẫu Adam và Tùng Đặng (giữ giọng Ninh Đôn). Giọng bạn tự thêm từ file WAV không bị đụng tới; bản sao Adam / Tùng Đặng cũ trong thư mục dữ liệu được dọn đi.",
        "🧩 2 nút MỚI ở mục 4 (làm SAU khi căn chỉnh và kiểm tra trong CapCut) cho CapCut xuất nhẹ hơn: «🎵 Chỉ gộp audio» = GIỌNG TTS → 1 clip mp3 (nhanh, vài giây–vài phút): trộn hết các câu đúng vị trí / tốc độ / cao độ / âm lượng từng câu bằng ffmpeg rồi thay hàng trăm clip bằng 1 clip, track phụ _L2, _L3 được bỏ; «🧩 Gộp video + audio» = làm thêm VIDEO chính → 1 clip mp4: render lại từng mảnh đã cắt / làm chậm, nối lại, thêm tiếng — khung hình và tiếng khớp đúng khung, chỗ trống giữa các đoạn lấp bằng hình đen, tốc độ + âm lượng từng mảnh được nướng vào file (lâu và tốn ổ đĩa, có kiểm tra chỗ trống trước). Có hộp xác nhận kèm cảnh báo (hiệu ứng giọng CapCut gắn trên từng clip sẽ MẤT, chưa căn chỉnh thì gộp xong không căn chỉnh được nữa, keyframe / chuyển cảnh mất). Luôn sao lưu; nút «↩ Hoàn tác gộp» khôi phục project như trước khi gộp (file đã gộp vẫn còn trên đĩa); huy giữa chừng thì project không bị đụng tới; «Xóa TTS» vẫn dọn được track giọng đã gộp.",
        "Che sub cũ: Blur nay là CLIP HIỆU ỨNG THẬT trên TRACK HIỆU ỨNG của CapCut (mặc định) — không còn bản sao video + mặt nạ nằm ở track video nữa, nên kéo dài / ngắn, đổi độ mờ, đổi hiệu ứng ngay trong CapCut như mọi hiệu ứng khác. Lưu ý: hiệu ứng ở track hiệu ứng làm mờ CẢ khung hình trong đoạn đó (CapCut không có mặt nạ vùng cho track hiệu ứng) — muốn giới hạn vùng thì chỉnh trong CapCut. Hộp «✨ Hiệu ứng mờ…» có mục «0. Đặt hiệu ứng ở đâu» để chọn lại kiểu cũ (clip video + mặt nạ, chỉ mờ dải sub nhưng nằm ở track video). Vẫn MỘT clip liền, căn chỉnh chỉ kéo dài theo timeline mới.",
        "Sửa lỗi dòng «RAM đang dùng» ở góc dưới thanh bên luôn hiện 0 MB trên Windows 64 bit (gọi hàm đo RAM của Windows không khai báo kiểu dữ liệu nên bị hỏng giá trị handle). Nay đọc đúng RAM của chương trình; nếu Windows không trả về thì ẩn dòng thay vì hiện số 0 sai. Nút «Giải phóng RAM» cũng dùng cách gọi đúng.",
    ]),
    ("2.5.0", [
        "📄 Tab Tải video: nút «Nhập tệp .txt» (và «Mở tệp .txt…» trong hộp Hàng loạt) — tệp có sẵn tên và link theo thứ tự. Nhận các kiểu dòng: «1 : link», «t1: link», «Tập 1: link», «Tên | link», «link | Tên», hoặc dòng tên rồi dòng link ngay dưới. Tên video đặt ĐÚNG như trong tệp; nếu mọi dòng đều có STT (1, 2, t3, Tập 4…) mà tệp xếp lộn xộn thì tự xếp lại theo STT tăng dần. Đọc được tệp UTF-8 / UTF-16 / ANSI tiếng Việt.",
        "Lấy sub Jianying/CapCut + Quét hardsub — xuất video đổi tốc độ: thêm ô chọn «Khung/giây video xuất ra» (danh sách có sẵn, không gõ số): Giữ nguyên fps gốc (mặc định; nén lại hình, chậm hơn, độ phân giải vẫn như gốc), Nhanh (không nén lại — kết quả rất nhanh nhưng fps giảm theo tốc độ, vd 30 fps × 0.7 ≈ 21 fps), hoặc 24 / 25 / 30 / 50 / 60 fps.",
        "Nút «▶ Chạy thử tốc độ này» ở mục Tốc độ video: cắt ~15 giây giữa video, đổi đúng tốc độ / cao độ / fps đang chọn rồi mở bằng trình phát để nghe, ưng rồi mới Lấy phụ đề + xuất cả video. Chưa lấy sub, chưa xuất video.",
        "Tab Lồng tiếng CapCut: ô Tốc độ và Vol (dB) (giọng đọc + video gốc) có NÚT mũi tên ▲ ▼ bấm được (vẫn gõ số hoặc dùng phím ↑ ↓ như cũ).",
        "🎯 Tự Căn Chỉnh Audio: bấm là chạy luôn, KHÔNG hỏi gì nữa. Nhanh hơn rất nhiều với video dài 7–8 giờ: chỉ đọc sóng âm QUANH các câu cần cắt (không đọc cả video), chạy song song bằng mọi nhân CPU, các file draft của project dùng chung một lần đọc; bỏ các bước chậm theo bình phương số câu. Vẫn dò điểm cắt ở chỗ yên của sóng âm.",
        "Chèn chữ + che sub cũ: lớp Blur là hiệu ứng làm mờ của CapCut (mặt nạ chữ nhật tại vùng đã chọn), nằm DƯới chữ phụ đề; đã BỎ HẲN thanh nền đen (blur lỗi thì báo rõ lý do, không tự đổi sang thanh đen). Sau căn chỉnh lớp blur được cắt + làm chậm khớp y như video chính; chưa vừa thì kéo dài / ngắn / đổi vị trí tự do trong CapCut. SRT luôn được viết lại sạch trước khi chèn nên phụ đề không còn bị mất cả track vì một dòng lạ.",
        "Che sub cũ: thanh blur là MỘT THANH LIỀN (không cắt theo từng đoạn video nữa) — 🎯 Tự Căn Chỉnh chỉ kéo dài thanh theo timeline mới. LƯU Ý: thanh chạy đều suốt timeline nên sau căn chỉnh, hình bên trong dải mờ có thể lệch vài giây so với cảnh đang chiếu (ít lộ vì đã mờ). Nút MỚI «✨ Hiệu ứng mờ…»: chọn hiệu ứng (Mờ cơ bản, Mất nét, Mờ ảo, Mờ dọc / chéo / chuyển động…) + ĐỘ MỜ 0–100; nút «⬇ Tải» tạo project nhỏ «AutoStudio_TaiMo» để CapCut tự tải hiệu ứng về máy khi mở; nút «🔎 Tìm trong project CapCut của tôi» lấy ĐÚNG hiệu ứng «Mờ» bạn đã tự gắn trong CapCut (mã hiệu ứng đúng máy bạn) để dùng cho thanh che sub.",
        "🎯 Tự Căn Chỉnh: PHỤ ĐỀ nay bắt đầu ĐÚNG lúc giọng đọc của câu đó bắt đầu (trước đây chữ chỉ theo bản đồ thời gian của video nên có câu chạy trước giọng và hình, nhất là chỗ video bị làm chậm nhiều hoặc điểm cắt dời sang chỗ yên của sóng âm); chữ kéo dài tới hết giọng đọc, không đè lên dòng sau. Thông báo xong cũng ghi bao nhiêu điểm cắt khớp sóng âm.",
        "Nút «💾 Lưu cấu hình» ở chân trang (luôn thấy): bấm là ghi NGAY toàn bộ cài đặt (tab Lồng tiếng + Dịch / Lấy sub), nút đổi thành «✓ Đã lưu» và dòng trạng thái ghi giờ lưu.",
        "Cao độ: tick «Đổi cao độ» nay được ghi THẲNG vào project (cờ «Thay đổi cao độ âm thanh» = is_tone_modify của từng clip đổi tốc độ), không phụ thuộc bản pycapcut có nhận tham số change_pitch hay không. Nút «🔍 Kiểm tra» cạnh ô đó đọc lại project đang chọn: đếm clip BẬT / TẮT, và nếu bạn bật tay 1 clip trong CapCut thì in ra các trường khác nhau để đối chiếu.",
        "Soi SRT ngay khi thêm tệp: báo SỐ DÒNG cụ thể của dòng trống chen giữa giờ/chữ (chữ bên dưới được gộp vào câu, không bỏ), hai câu dính nhau (giờ nằm giữa — tự tách), câu không có chữ / chỉ có dấu như «...», giờ hỏng, giờ chồng nhau.",
        "Tab Dịch phụ đề, tick «Chạy nền (thu nhỏ cửa sổ)»: cửa sổ trình duyệt luôn được giữ thu nhỏ xuống taskbar — mỗi lượt tải lại trang, mở tab mới hay tự hiện lại đều bị thu nhỏ lại ngay (riêng lúc cần đăng nhập thì tạm hiện để bạn đăng nhập).",
    ]),
    ("2.2.5", [
        "Tạo giọng theo SRT: mỗi câu được đặt ĐÚNG mốc bắt đầu trong SRT, KHÔNG đẩy lùi nữa. Câu đọc dài hơn khung thì chồng lên câu sau và tự xếp sang track phụ trong CapCut (TTS_CapCut, TTS_CapCut_L2, _L3…) — 2, 3 dòng audio như khi tự kéo trong CapCut. 🎯 Tự Căn Chỉnh và 🗑 Xóa TTS đọc được cả các track phụ này.",
        "Cao độ: bỏ thanh trượt «Cao độ giọng (bán cung)», chỉ còn tick «Đổi cao độ» giống bảng CapCut. Bỏ ô «Cách tối thiểu giữa 2 câu» (không còn đẩy câu).",
    ]),
    ("2.2.4", [
        "🧹 Nút MỚI «Dọn audio TTS (sau khi xuất video xong)» ở tab Lồng tiếng CapCut: xóa các thư mục mp3 nguồn của project đang chọn + thư mục «(Auto Studio) (2), (3)…» rỗng cho nhẹ máy. Có hỏi xác nhận, không đụng vào project; CapCut đang mở thì hỏi lại (mặc định Không). Lần tạo giọng bị hủy/lỗi giữa chừng tự xóa thư mục dở, không còn để lại thư mục rỗng.",
        "SmartCut: sửa lỗi «Không chạy được phần nghe giọng … silero_vad_v6.onnx … File doesn't exist» (bản cài thiếu file dữ liệu của faster-whisper). build.bat đóng gói kèm file đó; nếu bản cài vẫn thiếu thì tự nghe không lọc im lặng thay vì báo lỗi (không còn báo nhầm «GPU lỗi»).",
        "Lấy sub Jianying/CapCut: sửa lỗi gửi file lên bị hết giờ (file được gửi từng khối nhỏ nên mạng upload chậm không còn cắt ngang), tự chia đôi đoạn dài rồi gửi lại khi mạng yếu, tự giảm số luồng gửi khi mạng chập chờn, và dừng sớm kèm lời giải thích khi một đoạn bắt buộc không nhận dạng được.",
        "Lấy sub nhanh hơn: video dài trên 1 giờ mặc định BỎ lượt 2 quét lại cả video (nhanh gấp đôi; đối chiếu tiếng thoại + nghe lại chỗ nghi sót vẫn chạy). Muốn quét kỹ cả video dài: tick «Video dài trên 1 giờ vẫn quét lượt 2». Số luồng gửi song song mặc định 3 → 4.",
        "Quét hardsub (OCR) nhanh hơn: chỉnh cấu hình nhận dạng của RapidOCR, tự tăng số luồng/lát video theo CPU, giải mã video nhanh hơn, và hiện thống kê OCR trực tiếp trên thanh tiến độ.",
        "Chỉ mở được MỘT cửa sổ Auto Studio: bấm mở lần nữa thì đưa cửa sổ đang chạy lên trước (hoặc báo «đang mở rồi»). Khởi động lại sau cập nhật vẫn hoạt động bình thường.",
    ]),
    ("2.2.3", [
        "🎯 Tự Căn Chỉnh Audio — MẶC ĐỊNH KHỚP ĐÚNG, giọng không lệch hình: câu nào giọng TTS đọc lấn sang câu sau thì cắt từ đầu câu đó đến đầu câu liền kề rồi làm chậm video cho dài đúng bằng giọng đã đọc; câu không lấn giữ nguyên. Giọng chỉ lệch hình tối đa vài chục phần nghìn giây.",
        "Mặc định mới: «Cho giọng trễ tối đa» = 0 (trước là 0.8) và «Video chậm nhất» = 0.1 (sàn của CapCut; trước là 0.5). Mỗi câu chỉ chậm vừa đủ khớp giọng (giọng dài hơn khung 10% thì video chỉ còn ~0.91x). Cài đặt cũ còn ở 0.8 / 0.5 tự chuyển sang mức mới; ô trễ vẫn chỉnh được cho video nào muốn ÍT chỗ cắt hơn (chấp nhận giọng lệch tới chừng đó giây).",
        "Tự Căn Chỉnh chỉ chỉnh tốc độ VIDEO: audio TTS (tốc độ, âm lượng, cao độ) và âm lượng video giữ nguyên đúng cấu hình đã chọn lúc tạo giọng.",
        "Che sub cũ: kiểu mặc định là BLUR (làm mờ), đứng đầu danh sách; thanh nền đen xếp sau. Cài đặt cũ đang để thanh nền (khi che sub đang tắt) tự chuyển sang Blur.",
        "Tab «Lấy sub Jianying / CapCut» và «Quét hardsub»: ô «Tốc độ video» làm giống bảng CapCut — ô số có mũi tên ↑ ↓ (nhích 0.1), khoảng 0.1–100× (trước là 0.05–4×), thêm tick «Đổi cao độ» (tắt = giữ cao độ tiếng như trước; bật = tiếng đổi cao độ theo tốc độ). Mặc định vẫn 1.00× (giữ nguyên).",
    ]),
    ("2.2.2", [
        "🎚 Mục «Giọng đọc» làm GIỐNG BẢNG CỦA CAPCUT: hàng «Audio giọng đọc» có Tốc độ + Vol (dB) + «Đổi cao độ», hàng «Video gốc» có Vol (dB). Gõ số hoặc bấm ↑ ↓ trong ô.",
        "SỬA LỖI: Tốc độ và âm lượng giờ được ĐẶT THẲNG lên từng clip audio TTS trong CapCut (clip hiện đúng “1.20x”, âm lượng theo dB, tick «Thay đổi cao độ âm thanh» theo công tắc «Đổi cao độ»). Trước đây tốc độ làm ngầm trong file nên CapCut vẫn hiện 1.0x, còn thanh âm lượng % (120% chỉ là +1.6 dB) nghe gần như không đổi. File giọng giữ nguyên tốc độ gốc nên sửa lại ngay được trong CapCut.",
        "Tốc độ đặt trên clip cần «Mỗi câu 1 đoạn riêng» (mặc định bật) và cách làm «Chèn vào project» / «Tạo project mới». Xuất file audio hoặc tắt tách từng câu thì tốc độ vẫn được áp vào file như trước.",
        "Hai thanh % âm lượng cũ được đổi thành ô dB: cài đặt cũ tự quy đổi (120% → +1.6 dB, 65% → -3.7 dB). Vol video gốc 0 dB = giữ nguyên. Tối đa +15.9 dB như CapCut. Video gốc chỉ đổi âm lượng, KHÔNG đổi tốc độ.",
    ]),
    ("2.2.1", [
        "🎯 Tự Căn Chỉnh Audio — CẮT ÍT HƠN NHIỀU: chỉ làm chậm video ở chỗ giọng TTS đọc LẤN sang câu sau; câu nào vừa khung (hoặc chỉ lấn nhẹ trong mức cho phép) thì giữ nguyên video, không cắt. Các chỗ lấn gần nhau được GOM thành ít đoạn làm chậm đều thay vì cắt từng câu (dự án ~400 câu: từ hơn 500 chỗ cắt xuống còn vài chục hoặc ít hơn). Tổng thời gian kéo thêm không vượt cách cắt từng câu.",
        "Ô mới «Cho giọng trễ tối đa (giây)» (mặc định 0.8) ở mục 4: giọng đọc được bắt đầu trễ tối đa chừng này so với khung hình của câu. Số lớn = ít chỗ cắt hơn; 0 = cắt sát từng câu như bản cũ. Audio TTS vẫn KHÔNG bị sửa (chỉ đổi chỗ).",
        "Tự Căn Chỉnh KHÔNG còn tự đổi âm lượng video gốc: giữ đúng mức đã chọn lúc chèn TTS (thanh «Âm lượng video gốc» chỉ áp khi chèn vào project).",
    ]),
    ("2.2.0", [
        "MỚI tab «🎨 Giao diện» (nhóm HỆ THỐNG): chọn MÀU NHẤN (8 màu có sẵn hoặc màu tùy ý), MÀU NỀN (nền tối: 6 màu có sẵn hoặc tùy ý), ĐỘ BO GÓC nút 0–22 px, CỠ CHỮ 85–120%. Hình xem trước đổi NGAY khi chọn; bấm «Áp dụng và khởi động lại» để dùng, «Về mặc định» để trả lại như cũ. Các màu khung / viền / nút phụ tự tính theo nền và màu nhấn; nền chọn quá sáng hoặc màu nhấn quá tối thì tự chỉnh để chữ vẫn đọc được. Cài đặt lưu ở ~/AutoStudioData/theme.json (xóa tệp = về mặc định). Bo góc áp dụng cho nút bấm và thanh chọn; khung thẻ và ô nhập giữ nguyên.",
        "Bấm X (đóng cửa sổ) nay hiện hộp thoại «Thoát hẳn / Thu nhỏ / Ở lại». «Thoát hẳn» dừng mọi việc, tắt SẠCH các tiến trình con (ffmpeg, trình duyệt riêng, tải xuống…) rồi thoát cứng, có đồng hồ chốt 12 giây — không còn treo hay chạy ẩn trong máy. Hộp thoại liệt kê các việc đang chạy sẽ bị dừng.",
        "Lấy sub Jianying / CapCut NHANH hơn: các đoạn âm thanh (lượt 1, lượt 2, các lượt nghe lại) được gửi SONG SONG (mặc định 3 luồng, chỉnh bằng «workers»), mỗi luồng một kết nối riêng; âm thanh chỉ giải mã MỘT lần rồi dùng chung cho cắt đoạn, tìm khoảng lặng và đối chiếu tiếng thoại; hỏi kết quả thích ứng thay vì chờ cố định. Dừng giữa chừng / lỗi liên tiếp vẫn dừng nhanh.",
        "Quét hardsub (OCR) NHANH hơn: (1) quét NHIỀU ĐOẠN video cùng lúc khi máy từ 6 nhân trở lên (máy 2–4 nhân vẫn quét 1 luồng); (2) khung gần như không có điểm sáng được bỏ qua ngay, khỏi tính viền đen; (3) mỗi dòng chữ chỉ OCR 1 khung nếu đã đọc chắc (độ tin cậy ≥ 0,94), chữ mờ / khó vẫn OCR 3 khung rồi bỏ phiếu như cũ; (4) tùy chọn mới «Đọc kỹ» (luôn bỏ phiếu 3 khung) và «Giải mã bằng card đồ họa» (thử -hwaccel, không được thì tự quay về CPU). Báo cáo thống kê ghi rõ quét song song mấy đoạn.",
        "Trang «Ủng hộ tác giả» chỉ hiện «Tên tài khoản» và «Ngân hàng: BIDV» (bỏ số tài khoản và PGD); nút «Sao chép STK» vẫn còn, mã QR giữ nguyên.",
    ]),
    ("2.1.8", [
        "Tab «Lấy sub Jianying / CapCut» — QUÉT LẠI NHIỀU LƯỢT để không thiếu câu: (1) lượt 1 như cũ; (2) MỚI «lượt 2»: quét lại TOÀN BỘ video bằng các đoạn ngắn ~4 phút, lọc âm thanh khác và cắt lệch mốc, chỉ bổ sung câu lượt 1 bỏ sót (ô tick, mặc định bật); (3) đối chiếu tiếng thoại rồi NGHE LẠI chỗ có tiếng mà chưa có chữ tới 3 lượt với 3 kiểu âm thanh khác nhau: khuếch đại mạnh → âm gốc không lọc → phát chậm 0.8× (mốc giờ tự quy về đúng video). Dừng ngay khi không còn chỗ nghi sót.",
        "Đoạn nghe lại nay có thêm NGỮ CẢNH ~4 giây mỗi bên và dài tối thiểu 16 giây (trước đây chỉ gửi đoạn rất ngắn nên máy chủ hay trả rỗng); bỏ giới hạn 24 đoạn / 4 phút (tới 200 đoạn nghi sót mỗi lượt, ưu tiên đoạn dài nhất, thời gian tự co giãn); đối chiếu nhạy hơn (bắt cả câu ngắn từ 0.5 giây, khoảng trống từ 1 giây). Máy chủ lỗi liên tục thì dừng sớm, vẫn lưu SRT đã có. Báo cáo «.kiểm tra sub.txt» ghi kết quả từng lượt.",
        "ICON MỚI: nền tím than bóng kính, sóng âm gradient cyan → tím → hồng phát sáng và 2 dòng phụ đề; các cỡ nhỏ (16/24/32) dùng bản đơn giản để vẫn rõ trên thanh tác vụ.",
    ]),
    ("2.1.7", [
        "TÁCH RIÊNG thành 2 tab: «🎧 Lấy sub Jianying / CapCut» (nghe giọng nói qua máy chủ Jianying mặc định, tự chuyển CapCut nếu lỗi) và «🎞 Quét hardsub (OCR)» (quét chữ in sẵn trên hình, chạy ngay trên máy). Mỗi tab có cấu hình riêng, không còn nút chọn cách lấy ở giữa tab nữa.",
        "Cả 2 tab đều giữ: ô «Tốc độ video» giảm HOẶC tăng (0.05–4×), SRT lưu NGAY CẠNH video với TÊN VIDEO GỐC, mốc giờ khớp video đã đổi tốc độ, tùy chọn xuất luôn video đã đổi tốc độ. Tab Jianying / CapCut không hiện khung chọn vùng chữ (không cần); tab Quét hardsub không có phần máy chủ / ngôn ngữ.",
        "Tab mới «Lấy sub Jianying / CapCut» cũng nằm trong nhóm cần bản quyền (cùng 7 công cụ). Cấu hình cũ của tab «Lấy sub từ video» vẫn dùng tiếp cho tab «Quét hardsub (OCR)». Không đụng tới tab Lồng tiếng / TTS.",
    ]),
    ("2.1.6", [
        "Tab «Lấy sub từ video» — MỚI: lấy phụ đề bằng cách NGHE GIỌNG NÓI qua máy chủ nhận dạng của Jianying (mặc định) hoặc CapCut (tự chuyển sang máy chủ kia nếu một bên lỗi). Nhanh hơn quét chữ rất nhiều, mốc thời gian theo đúng lời nói. Video dài tự chia đoạn ~15 phút (cắt ở chỗ im lặng). Âm thanh được làm sạch trước khi gửi (kéo giọng nhỏ lên, giảm ồn nền), rồi đối chiếu với tiếng thoại: chỗ có tiếng mà chưa có chữ thì app nghe lại riêng với âm lượng khuếch đại mạnh hơn, chỗ nào vẫn không ra thì ghi vào báo cáo. LƯU Ý: âm thanh được gửi lên máy chủ của ByteDance (app hỏi đồng ý 1 lần), đây là cách không chính thức nên có thể bị đổi/chặn — khi đó dùng chế độ quét chữ trên hình như cũ.",
        "MỚI: ô «Tốc độ video» (giảm HOẶC tăng, gõ số tùy ý 0.05–4, có gợi ý 0.9 → 0.1 và 1.1 → 4). Video gốc nói quá nhanh thì giảm trước (vd 0.8×, 0.5×, 0.1×): mốc giờ trong SRT được quy về video đã đổi tốc độ nên đọc TTS xong khớp luôn. SRT vẫn lưu CẠNH video, ĐÚNG TÊN video gốc; tuỳ chọn xuất luôn video đã đổi tốc độ (<tên>_0.8x.mp4): giảm tốc không nén lại hình nên xong trong vài phút kể cả video 2 giờ, tăng tốc thì nén lại.",
        "Quét chữ trên hình (OCR) nhanh hơn trên video dài / nền nhiễu: chỉ tính điểm sáng đứng yên qua 3 khung liên tiếp (vật sáng chạy qua vùng sub không còn làm vỡ chữ thành hàng trăm đoạn cần OCR), thu nhỏ ảnh 4K trước khi OCR, bước quét lại kỹ chạy song song, hiện «còn khoảng … phút» ngay trên thanh tiến trình và dòng thống kê OCR trong nhật ký/báo cáo. Khi quét lại chỗ thiếu mà thấy cùng câu thì kéo dài mốc giờ của câu đó thay vì bỏ qua (sửa cả trường hợp mất đoạn cuối câu); khoảng ≥ 1,2 giây có tiếng mà không có chữ giữa 2 câu cũng được quét lại.",
        "Không đụng tới tab Lồng tiếng / TTS. (Tab TTS lưu cấu hình TỰ ĐỘNG: 15 giây một lần, khi bấm chạy và khi đóng app.)",
    ]),
    ("2.1.5", [
        "Hiệu ứng giọng: bộ lọc «Ngọt ngào» của CapCut (đối chiếu bằng project thật: mã tài nguyên khớp hiệu ứng 小甜甜 trong pycapcut) nay hiện đúng tên «Ngọt ngào» ở ô «Bộ lọc giọng» (bản 2.1.4 xếp nhầm vào «Giọng đọc» với tên «Cô bé ngọt ngào»).",
    ]),
    ("2.1.4", [
        "Hiệu ứng giọng (áp lên audio ĐÃ ĐỌC XONG, không phải chọn giọng để đọc): tên hiển thị bằng TIẾNG VIỆT (trước đây toàn tiếng Anh / tiếng Trung), gõ không dấu vẫn tìm được; tên giữ khớp chữ CapCut tiếng Việt với các mục đã đối chiếu (Giọng nam khó tính, Yêu tinh, Đứa trẻ, Từ tính, Sóc chuột, Phát thanh viên, Heli, Thiếu niên, Tiếng vang, Mic bị vỡ…), các mục còn lại là bản dịch của Auto Studio nên có thể khác chữ CapCut đôi chút (hiệu ứng áp vào project vẫn đúng theo mã, không theo tên).",
        "Tách 2 ô giống 2 tab của CapCut: «Bộ lọc giọng» (vang phòng, mic, điện thoại, radio…) và «Giọng đọc» (giọng nhân vật: nam / nữ / trẻ em / phù thủy / robot…). Lưu ý: thư viện pycapcut chỉ cho gắn 1 hiệu ứng MỖI LOẠI vào 1 đoạn audio; hầu hết giọng nhân vật cùng loại với bộ lọc nên chọn cả 2 ô thì chỉ gắn được cái ở «Giọng đọc» (có dòng cảnh báo màu cam ngay dưới).",
    ]),
    ("2.1.3", [
        "Lồng tiếng CapCut: «Tạo giọng» CHỈ đọc ra đúng cấu hình ở mục Giọng đọc — KHÔNG còn tự tăng tốc audio nữa (trước đây khi câu dài hơn khung thoại, tool tự tăng tốc audio TTS tới 1,35× nên giọng bị méo; đã bỏ hẳn ô «Tăng tốc tối đa»). Câu nào đọc dài hơn khung thì bấm 🎯 Tự Căn Chỉnh: tool CẮT và LÀM CHẬM VIDEO cho khớp với giọng đọc; audio TTS giữ y nguyên như lúc đọc ra (chỉ dời vị trí), các câu không đè nhau. Bỏ bước tăng tốc cũng làm tạo giọng nhanh hơn (đo trên máy chủ giả: ~13% khi phần lớn câu dài hơn khung).",
        "MỚI: thanh «Âm lượng giọng đọc» và «Âm lượng video gốc» (0–200%, 100% = giữ nguyên) ở mục 3. Giọng đọc áp cho các đoạn audio chèn vào project; video gốc áp khi chèn vào project có sẵn và cả khi bấm 🎯 Tự Căn Chỉnh (đoạn video bị làm chậm kéo theo tiếng gốc chậm / méo nên nên hạ thấp hoặc tắt tiếng gốc). Có sao lưu project trước khi sửa.",
    ]),
    ("2.1.1", [
        "Tab «Lồng tiếng CapCut», mục Giọng đọc: thêm ô «Bộ lọc giọng» và «Nhân vật giọng» (hiệu ứng giọng của CapCut, giống phần giọng nói – bộ lọc trong CapCut). Danh sách được QUÉT từ thư viện pycapcut đang cài (gõ chữ để lọc, ★ = cần CapCut Pro). Hiệu ứng được gắn vào từng đoạn giọng khi chèn vào project / tạo project mới và CapCut tự áp khi mở project (cần mạng lần đầu). Chọn «Không» để giữ giọng gốc. Bản pycapcut chưa có danh sách thì mục này tự ẩn. «Nghe thử» và xuất file audio chưa có hiệu ứng.",
    ]),
    ("2.1.0", [
        "BẢN QUYỀN bằng key: tab MỚI «🔑 Bản quyền» (thanh bên). Dùng thử 3 ngày kể từ lần mở đầu tiên, hết thời gian dùng thử thì 6 công cụ (Lồng tiếng CapCut, Dịch phụ đề, Lấy sub, Ninh Đôn TTS, SmartCut, Tải video) cần key mới mở được; «Tải dữ liệu», «Cập nhật», «Dữ liệu & sao lưu», «Ủng hộ» luôn dùng được.",
        "Key gắn với 1 máy (mã máy 16 ký tự hiện trong tab Bản quyền), có hạn tháng / 3 tháng / năm hoặc vĩnh viễn; gia hạn bằng cách nhập key mới. Kiểm tra OFFLINE bằng chữ ký số Ed25519 — chương trình chỉ chứa khoá công khai nên không ai tự tạo được key. Tác giả cấp key bằng công cụ riêng (AutoStudio_KeyTool: tao_key.bat). Thanh bên hiện thời hạn còn lại; chỉnh đồng hồ máy lùi để kéo dài hạn bị chặn (trừ key vĩnh viễn).",
    ]),
    ("2.0.3", [
        "Thanh bên có mục MỚI «☕ Ủng hộ tác giả»: hiện mã QR VietQR + thông tin tài khoản (TRIEU VAN TINH · 3950588072 · BIDV - PGD Chợ Đồn) để ai muốn ủng hộ thì quét mã; có nút «Sao chép STK» và «Lưu ảnh QR». Hoàn toàn tự nguyện, không ảnh hưởng chức năng nào của chương trình.",
    ]),
    ("2.0.2", [
        "Tab MỚI «Tải video» (thanh bên, nhóm CÔNG CỤ): gắn công cụ YT Downloader vào Auto Studio — cùng cửa sổ, cùng giao diện, dùng chung ffmpeg. Dán link YouTube / Douyin / TikTok / Bilibili… (nhiều link, link playlist tự tách từng video, «Hàng loạt» đánh số tập theo mẫu tên, nhận dòng «link<TAB>tên tập» từ extension), tải bằng yt-dlp: thẻ từng video có tiến độ / tốc độ / thời gian còn lại, tạm dừng – tiếp tục (giữ phần đã tải), tự thử lại tối đa 5 lần, tải song song 1…50 hoặc không giới hạn, bảng «Tổng quan» có bộ lọc + «Thử lại các mục lỗi».",
        "Tăng tốc «Nhanh» / «Tối đa» (tải nhiều mảnh đồng thời) hoặc «Siêu tốc» bằng aria2c 16 kết nối. Cookie: quét từ trình duyệt, dán tay hoặc nạp file cookies.txt. Douyin: tải thẳng từ trang chia sẻ (không cần chữ ký), hoặc dùng link tải trực tiếp từ extension.",
        "Tab «Tải dữ liệu cần thiết» có thêm nhóm «Tải video»: Deno (giải mã link YouTube cho yt-dlp, ~45 MB) và aria2c (~2 MB) — tải một lần, dùng chung, không cần khởi động lại. yt-dlp được biên dịch sẵn vào chương trình; build.bat tự cập nhật yt-dlp bản mới nhất mỗi lần build (YouTube hay đổi cơ chế). Tự kiểm tra (--selftest) tải thử một tệp bằng yt-dlp ngay trong bản build.",
    ]),
    ("2.0.1", [
        "TTS CapCut NHANH hơn rất nhiều: gửi TẤT CẢ câu một lượt (không còn chờ từng câu), hỏi kết quả sau 0,1–0,5 giây (cũ: cố định 0,8 giây), số luồng tự tăng khi CapCut trả lời ổn định và tự giảm khi bị giới hạn. Tự thử gửi NHIỀU CÂU MỖI LẦN; chỉ dùng khi tự kiểm chứng audio trả về đúng thứ tự (sai / không hỗ trợ thì tự quay về gửi từng câu song song). Cùng một câu không bao giờ gửi hai lần.",
        "Bỏ hai ô «Gọi song song» và «Mỗi lần gửi tối đa (ký tự)» — không cần chọn nữa, tool tự chỉnh (giống tool cũ).",
        "Giải mã, tăng tốc và ghi từng câu chạy hàng loạt: một ffmpeg làm cả nhóm file, nhiều tiến trình song song theo số nhân CPU, cắt lặng bằng numpy, ghi file ghép song song với ghi từng câu; lặp lại cũng dùng cache nên đọc lại gần như tức thì. Có đo thời gian trong bao_cao.txt.",
        "Tab Dịch: bỏ nút «Dịch thử 5 dòng đầu»; thêm «Dịch lại câu còn sót» — tự quét các câu còn chữ Trung / chưa có bản dịch / chưa đạt, TỰ TÍCH CHỌN chúng trong bảng rồi gửi dịch lại riêng đúng những câu đó (kèm ngữ cảnh + yêu cầu không để sót chữ Trung), ghép vào bản dịch và tự lưu lại. Không đụng dòng bạn đã sửa tay; lần gửi lại hỏng thì giữ bản cũ.",
    ]),
    ("2.0.0", [
        "GỘP thành MỘT chương trình, thanh bên trái có 5 tab riêng: Lồng tiếng CapCut · Dịch phụ đề SRT · Lấy sub từ video · Ninh Đôn TTS · SmartCut (cùng giao diện, cùng cửa sổ; mỗi tab chỉ nạp khi bấm vào lần đầu nên máy vẫn nhẹ). Muốn thêm công cụ mới (vd tạo video AI) chỉ cần thêm 1 dòng vào tabs.py.",
        "Tab SmartCut (cắt video thông minh): thêm nhiều video → «Cắt đều theo thời lượng» (nhận diện cảnh, chọn khung đẹp, chia đều video dài/ngắn) hoặc «Cắt theo lời review» (nghe giọng review, khớp từng câu với cảnh) → tạo project CapCut hoặc xuất mp4 rời. Dùng chung ffmpeg; dữ liệu AI vẫn ở ~/SmartCutData (tải 1 lần, dùng chung với SmartCut bản riêng).",
        "SmartCut nhanh hơn nhiều: nghe giọng ưu tiên GPU NVIDIA — máy có card mà thiếu thư viện CUDA thì được HỎI TẢI NGAY TRONG APP (máy không có card tự chạy CPU, có ghi rõ đang GPU hay CPU); giải mã video bằng GPU (tự về CPU nếu lỗi); các bước phân tích mỗi video chạy SONG SONG và log ghi thời gian từng bước; nghe giọng lưu từng đoạn nên bấm Dừng rồi chạy lại không mất phần đã nghe. «Cắt đều»: phân tích nhiều video cùng lúc, thiếu cảnh thì tự đổi độ dài mỗi cảnh để đủ đúng thời lượng đích.",
        "Tab Ninh Đôn TTS: đọc văn bản dài không giới hạn bằng giọng nhân bản VieNeu-TTS (Ninh Đôn · Adam · Tùng Đặng · giọng bạn thêm từ file WAV), chạy offline trên máy. Thư viện AI chạy ở tiến trình riêng (môi trường .venv tạo 1 lần ngay trong tab bằng nút «Cài đặt», hoặc «Dùng môi trường có sẵn» của Local TTS cũ); có nút Giải phóng RAM.",
        "Tab Lấy sub từ video: quét chữ cứng (OCR RapidOCR, chạy offline) hoặc tách phụ đề mềm có sẵn → lưu .srt NGAY CẠNH video, tên trùng tên video; đối chiếu với tiếng thoại để phát hiện chỗ sót và tự quét lại kỹ; quét lại thì ghi đè thành 1 bản; xong báo “Đã lấy đủ sub, đã lưu”; có báo cáo kiểm tra.",
        "Tab Dịch phụ đề SRT: dịch qua trang web (Gemini có model mới 4 Argon / 3.1 Pro / 3.8 Flash / 3.5 Flash-Lite, ChatGPT, Claude, DeepSeek, Copilot…) hoặc qua API; model đã chọn trong tool thì trình duyệt PHẢI chọn đúng model đó (không chọn được thì dừng, không dịch nhầm); bản dịch lưu cạnh tệp SRT gốc.",
        "Hai tab Dịch và Lấy sub độc lập: lấy sub xong chỉ lưu .srt, muốn dịch tệp nào thì sang tab Dịch. Chạy cùng lúc được; sang tab khác việc vẫn chạy (thanh bên hiện chấm “đang chạy”).",
        "Tab «Tải dữ liệu cần thiết» (nhóm HỆ THỐNG): bản gửi người khác chỉ chứa phần mềm, nhẹ; người nhận mở chương trình → bấm «Tải tất cả mục còn thiếu» (ffmpeg, mô hình nghe giọng / hiểu ý / hiểu hình ảnh của SmartCut, thư viện GPU NVIDIA, môi trường giọng nói Ninh Đôn — máy chưa có Python thì tự tải Python gọn nhẹ) → «Khởi động lại». Có thanh tiến độ từng mục, nút Dừng dừng được ngay, tải dở được giữ lại; lần đầu mở trên máy chưa có ffmpeg chương trình tự hỏi.",
        "Trình cài đặt Setup.exe: cài như app bình thường (thư mục người dùng, không cần quyền quản trị, có Start Menu / Desktop / gỡ cài đặt). Thanh tiến trình chạy 2 giai đoạn: chép chương trình rồi TỰ TẢI luôn dữ liệu cần thiết (ffmpeg, mô hình AI, thư viện GPU nếu có card NVIDIA, môi trường giọng nói) — xong là mở Auto Studio dùng được ngay. Bỏ chọn / bấm Hủy lúc đang tải thì bỏ qua bước này và tải sau trong tab «Tải dữ liệu cần thiết». Gỡ cài đặt giữ lại cài đặt và mô hình đã tải.",
        "Tab «Cập nhật phần mềm»: chương trình tự kiểm tra bản mới khi mở (tắt được), tải về (tiếp tục được nếu đứt mạng), kiểm mã sha256, tự giải nén vào THƯ MỤC RIÊNG của bản mới (AutoStudio_v<số bản>) ngay cạnh bản cũ — không cài đè nên nhanh và nhẹ máy. Có ô «Xóa bản cũ sau khi chuyển»: bỏ tích thì giữ bản cũ để quay lại khi cần, tích thì xóa. Lối tắt (Desktop / Start Menu) tự trỏ sang bản mới. Bạn chỉ cần đặt AutoStudio_v<số bản>.zip + update.json (do build.bat tạo) lên một chỗ có https và ghi địa chỉ vào UPDATE_URL. Dữ liệu và mô hình đã tải dùng chung nên không bị mất.",
        "Dùng chung 1 lần tải ffmpeg (~/AutoStudioData/tools); dữ liệu Dịch / Lấy sub nằm ở ~/AutoStudioData/subvoice (lần đầu tự chép cấu hình, prompt, danh sách trang, bộ nhớ dịch từ ~/SubVoiceData nếu có).",
        "Cao độ giọng (−6…+6 bán cung) xử lý bằng ffmpeg, độ dài không đổi. Công tắc “Cao độ đổi theo tốc độ”: BẬT thì tốc độ 1.2 → giọng nhanh VÀ cao hơn như CapCut khi bật “Thay đổi cao độ âm thanh” (≈ +3.2 bán cung); TẮT thì chỉ nhanh.",
        "Tab Lồng tiếng CapCut tách thành 2 trang riêng bên nhau: “Lồng tiếng theo SRT” và “Đọc văn bản” (dùng chung giọng đọc).",
        "Phụ đề chèn vào project: chọn phông CapCut (gõ để lọc) + cỡ chữ + DANH SÁCH KIỂU CHỮ dạng ô “Aa” (8 kiểu có sẵn; thêm / sửa / nhân đôi / xóa): màu chữ, đậm / nghiêng / gạch chân, viền, nền bo tròn, bóng đổ, có xem trước. Vị trí phụ đề nhập X / Y theo PIXEL như bảng Vị trí của CapCut ((0, 0) là giữa khung, Y âm là xuống dưới; tính theo khung của project đang chọn) hoặc kéo thả trên khung hình.",
        "Che sub cũ: có ô tích “Bật che sub cũ” + chọn Thanh nền / Blur; thêm lớp phủ lên video để che chữ cứng — thanh nền một màu (chắc chắn chạy) hoặc blur (thử nghiệm, tự lùi về thanh nền nếu không làm được); kéo / co giãn vùng che trên khung xem trước; gỡ bằng nút 🗑 Xóa text & audio TTS.",
        "Mục “Xử lý”: Chữ + giọng / Chỉ giọng / Chỉ chữ (chỉ thêm phụ đề, không đọc giọng, không cần mạng). “Tạo giọng” chỉ THÊM audio / chữ, video giữ NGUYÊN; Tự Căn Chỉnh nằm ở mục riêng và chỉ chạy khi bạn bấm nút. Tự Căn Chỉnh: ô “video chậm nhất (×)” (mặc định 0.5).",
        "Cuộn chuột trên ô chọn giọng / danh sách / ô chữ chỉ cuộn trong ô đó, không cuộn cả trang.",
        "Cài đặt tự lưu mỗi 15 giây / khi bấm chạy / khi đóng chương trình. Sửa nút “Mở .txt”.",
        "Tab Lấy sub từ video: ô «Độ kỹ» gõ được số khung/giây tùy ý (3–30) ngoài 3 mức có sẵn; video dài (nhiều giờ) giữ RAM ổn định thay vì tăng theo số dòng sub.",
    ]),
    ("1.2.0", [
        "Đổi tên chương trình thành Auto Studio, đánh số phiên bản.",
        "Giao diện mới: nút bấm bo góc, màu chữ luôn rõ khi rê chuột (không còn nền trắng), công tắc bật/tắt, thanh tiến độ riêng ngay dưới từng mục.",
        "Nút 🎯 Tự Căn Chỉnh Audio (duy nhất): cắt video theo sóng âm chỗ lời đọc đè nhau rồi làm chậm cho vừa audio.",
        "Nút 🗑 Xóa text & audio TTS khỏi project: dọn track giọng + phụ đề đã chèn (và trả video về trước khi căn chỉnh) để đọc lại không bị đè.",
        "Chặn tạo giọng khi SRT còn chữ Trung, liệt kê từng dòng ra console như tool cũ.",
        "Các công cụ chạy ĐƯỢC CÙNG LÚC: đọc văn bản, lồng tiếng SRT, căn chỉnh/xóa project, nghe thử… mỗi việc một thanh tiến độ + nút Dừng riêng, khay việc đang chạy ở chân trang.",
        "ffmpeg chỉ tải MỘT LẦN, dùng chung cho mọi phiên bản (~/AutoStudioData/tools): tải dở thì tải tiếp, không tải đè, tự dọn tệp thừa và giới hạn dung lượng cache.",
        "Bản phát hành được biên dịch ra mã máy (Nuitka) — không còn mã nguồn trong thư mục cài đặt; có --selftest kiểm tra bản build.",
    ]),
    ("1.1.0", [
        "Chèn giọng TTS vào project CapCut (track riêng, có sao lưu), tạo project mới, hoặc chỉ xuất audio.",
    ]),
]
