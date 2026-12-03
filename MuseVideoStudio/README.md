Continue in 1.1.6 resubmits unfinished scenes with new attempt IDs, ignoring tentative send flags and old receipts. Completed files are kept. The sidebar now displays the actual application version.

# Muse Video Studio V1 · 1.3.4 · Windows

## Bản cài đặt Windows

Tải `MuseVideoStudio-1.3.4-Setup.exe`, thoát bản đang chạy rồi mở Setup. Chọn thư mục cài đặt; trình cài tạo lối tắt Desktop và Start menu, có mục gỡ cài đặt trong Windows. Dữ liệu app, hàng chờ và key vẫn dùng cùng hồ sơ với bản portable; gỡ cài đặt không yêu cầu xóa dữ liệu người dùng. Trình cài hỗ trợ English/Tiếng Việt.

Build riêng: `node tools/build-installer.cjs` trên Windows. Workflow installer kiểm thử cài đặt, shortcut, mở app, một cửa sổ chính và gỡ cài đặt trước khi thêm Setup.exe vào release hiện tại.


## Tối đa 10 tài khoản / phiên trình duyệt (1.1.1)

Chọn 1–10 ở mục Parallel browsers / Chạy song song. Mỗi tài khoản dùng phiên đăng nhập và hồ sơ riêng; có thể chạy10 cảnh đồng thời. Khi tài khoản nào lưu xong video, tài khoản đó nhận cảnh chờ tiếp theo. App chính vẫn chỉ có một instance. Ảnh tham chiếu chung được ghi cache một lần an toàn khi nhiều worker cùng nhận cảnh.


## English / Tiếng Việt (1.1.0)

Slogan **FROM IDEAS TO MOTION** bằng tiếng Anh. Chọn English hoặc Tiếng Việt ở đầu cửa sổ; mặc định English, lưu lựa chọn trên máy và đổi trực tiếp. Dịch nhãn, nút, cài đặt, trạng thái tiến trình và hộp hỏi thoát. Prompt, nội dung gốc, tiêu đề cảnh do người dùng nhập, đường dẫn và giá trị trong ô nhập không bị dịch hoặc thay đổi khi chuyển ngôn ngữ. Giữ màu nhận diện xanh ngọc và các sửa vòng đời/tải video của V1.


## Nhận diện mới (1.0.2)

Thay dòng tiếng Anh bằng **XƯỞNG VIDEO SÁNG TẠO**, màu chủ đạo xanh ngọc và nền thanh bên xanh rêu đậm. Bao gồm khóa một app chính, bỏ menu desktop và hỏi Thoát hẳn / Ở lại từ1.0.1.


## Cửa sổ và thoát ứng dụng (1.0.1)

Một instance app chính: mở lại sẽ khôi phục cửa sổ đang thu nhỏ và đưa app đang chạy lên trước. Các cửa sổ app và Muse tích hợp không có thanh File/Edit/View/Window. Bấm X ở app chính hỏi **Thoát hẳn / Ở lại**; mặc định và Esc là Ở lại, hàng chờ tiếp tục hoạt động. Chọn Thoát hẳn mới dừng/lưu hàng chờ và đóng các trình duyệt do app quản lý. Bấm X nhiều lần chỉ mở một hộp hỏi.


Icon Muse Studio riêng (M vàng + Play trắng) được nhúng vào EXE, cửa sổ ứng dụng và logo trong giao diện.

## Tải qua menu ba chấm (V1)

Nhận diện nút ba chấm dạng biểu tượng SVG cạnh đúng video, kể cả hàng thao tác nằm ngoài khung player. Mở menu rồi chọn Tải xuống; chỉ hoàn tất khi tệp video đã lưu và kiểm tra xong.

## Giao diện gọn và câu mở đầu tùy chọn (0.8.2)

**Gửi câu bắt đầu** chỉ gửi “Bắt đầu công việc mới nhé” một lần tới mỗi trình duyệt đã chọn rồi kết thúc. Không chờ tin nhắn echo, không chờ Muse trả lời, không khóa Tạo/Chạy/Tiếp tục. Có thể bấm chạy trực tiếp; app tự mở các trình duyệt cần dùng và chờ ô chat tải xong. Nếu đang gửi câu mở đầu mà bấm chạy, app kết thúc phần này trước khi nhập cảnh để tránh ghi chồng ô chat. Đăng nhập lần đầu vẫn thực hiện trực tiếp trong cửa sổ Muse.

Giao diện dùng bảng điều khiển gọn và chữ dễ đọc hơn; các nút chạy, dừng, thư mục nằm ngay trên một danh sách cảnh. Tiến trình và video ở đúng từng ô, giữ thứ tự; tối đa bốn trình duyệt chạy bốn ô song song. Nhập prompt và xuất/ghép video nằm trong các vùng thu gọn. Các kiểm tra đúng prompt/ảnh và đúng video vẫn áp dụng cho tác vụ tạo video.

## Gửi ảnh + prompt trước khi chờ và tải (0.8.1)

Từ 1.1.6, Tiếp tục luôn gửi lại các cảnh chưa hoàn tất: dùng prompt/ảnh đã khóa, đúng tài khoản và mã lượt gửi mới. Cờ đã gửi tạm, protocol, receipt, ID tin nhắn hay kết quả của lượt cũ không được dùng để tự chuyển sang chờ/tải. Chỉ nút Lấy video đã tạo mới khôi phục kết quả cũ.

Nếu bản nháp đã có đúng prompt nhưng chưa có ảnh, vẫn tải ảnh tham chiếu đã khóa lên. Tự mở nút + / đính kèm và mục tải ảnh khi Muse chưa tạo input chọn tệp; hỗ trợ input ẩn và input tạm thời, cả trình duyệt tích hợp và Chrome/Edge. Tránh đính kèm hai lần và kiểm tra dừng trước khi gắn tệp.

Trạng thái đi theo bằng chứng: nhập prompt/đính kèm → gửi → xác nhận tin nhắn → chờ video đúng phản hồi → tải → lưu xong. Cờ ready thiếu đúng tin nhắn/phản hồi không được phép tải. Kiểm thử tích hợp chạy main với Chromium, ảnh PNG được tải thật và tệp WebM tải thật từ fixture cục bộ, gồm lỗi cũ có acknowledgement sai, clip lịch sử trùng prompt và bản nháp thiếu ảnh. Chưa xác minh bằng tài khoản Muse thật.

## Một danh sách, Test chung mọi trình duyệt (0.8.0)

Một nút **Test tất cả trình duyệt** tự mở 1–10 phiên đã chọn, chỉ gửi “Bắt đầu công việc mới nhé”. Từ 0.8.2, nút này chỉ gửi câu mở đầu và không phải điều kiện mở nút Chạy/Tiếp tục. Test không tạo, không bắt đầu và không tiêu thụ prompt trong hàng chờ. Test chờ ô chat tải xong; có bản nháp/ảnh khác sẽ giữ nguyên và báo rõ. Có thể chạy trực tiếp sau khi mở lại app, không cần Test. Đăng nhập lần đầu vẫn thực hiện trực tiếp trong cửa sổ Muse.

Tất cả cảnh nằm trong danh sách theo thứ tự gốc, không cần đổi tab Đang chạy. Từng ô hiển thị ảnh/gửi/tạo/tải, phần trăm thật khi có, thời gian chờ và tên tệp sau khi lưu thành công. Xong ô nào thì ô đó báo **Đã xong**, tài khoản đó tự nhận cảnh tiếp theo. Chọn 4 trình duyệt chạy được 4 cảnh cùng lúc. Danh sách cuộn riêng và tự theo cảnh mới, có thể tắt tự theo; phần prompt và xuất/ghép được thu gọn.

**Dừng, Chạy/Tiếp tục, Mở thư mục video** nằm cạnh nhau. Khi mở lại app, hàng chờ được giữ; Tiếp tục gửi lại cảnh chưa xong bằng lượt mới. Cảnh đã lưu thành công không chạy lại. Sau khi gửi, chỉ chờ tạo/tải khi quan sát đúng tin nhắn và phản hồi của lượt mới.

## Sửa nhận clip và đặt tên (0.7.1)

Khi Muse thay DOM ID nhưng prompt nguyên vẹn vẫn là duy nhất trong cùng vùng chat còn kết nối, tool gắn lại đúng tin nhắn thay vì đứng ở trạng thái khôi phục cảnh. Giữ alias ID của cùng tin nhắn để nhận phản hồi vẫn trỏ tới ID trước khi render lại. Các cửa sổ Muse tích hợp không bị hạn chế timer/render khi ở nền để cả hai tài khoản cập nhật kết quả. Các tab Chrome/Edge được giữ cố định theo tác vụ; đóng/đổi trang của tab gửi không khiến tool lấy kết quả từ một tab khác.

Thẻ video có nguồn HTTPS/blob có thể tải ngay trong đúng phản hồi mà không chờ player phát hoặc tải metadata; tệp lưu vẫn phải qua kiểm tra MP4/WebM. File tải về được đặt theo số prompt: `001.mp4`, `002.mp4`, …; không phụ thuộc tài khoản nào xong trước. Nếu không có số trong prompt, thứ tự hàng đợi được lưu cố định. Nếu đã có file cùng tên, giữ file cũ và lưu `001 (2).mp4`. WebM giữ đuôi `.webm` đúng định dạng nguồn.

## Khóa cảnh, chờ clip và Dừng / Tiếp tục (0.7.0)

Khi nhận cảnh, tool lưu nguyên prompt và bản sao ảnh theo SHA-256. Ảnh gốc sửa/xóa sau đó không đổi nội dung đã khóa; bản cache bị thay đổi sẽ bị từ chối. Đổi ảnh hàng loạt và đưa về sửa không áp dụng cho cảnh đã khóa. Trước khi bấm Gửi, tool so lại prompt trong ô chat, ảnh preview đã giải mã và đúng DOM token của các ảnh vừa đính kèm. Ảnh thừa/cũ trong vùng soạn thảo ngăn gửi.

Mỗi lần gửi có mã attempt riêng. Tiếp tục tạo mã mới, không tin cờ trạng thái tạm từ lượt cũ. Lấy video đã tạo là thao tác riêng để khôi phục đúng kết quả cũ. Đây là ràng buộc theo phản hồi chat, không tự đánh giá nội dung hình ảnh.

Mốc45 giây xác nhận đã bỏ. Thời gian cấu hình là ngưỡng cảnh báo Muse chậm, không tự hủy tác vụ đang tạo. Timeout tạm thời khi đọc trang được chờ và thử lại. Lỗi tải file giữ nguyên cảnh/kết quả, thử tải lại sau5 giây; không gửi lại prompt và không cấp cảnh kế tiếp cho tài khoản đó trước khi lưu video thành công. Cảnh không xác định được duy nhất vẫn dừng để kiểm tra, không đoán kết quả.

**Dừng** ngắt phần chờ/tải trong tool và tìm nút Stop/Dừng ở vùng soạn thảo của từng tài khoản. Chỉ bấm nút nhận diện được duy nhất; có CSS selector nút dừng riêng. Tool ghi trạng thái: đã quan sát hủy, giao diện đã dừng, clip đã có, đã yêu cầu nhưng chưa xác nhận, hoặc không tìm được nút. Việc nút biến mất chỉ xác nhận giao diện dừng, không hứa máy chủ hủy tuyệt đối.

**Tiếp tục hàng đợi** gửi lại prompt/ảnh đã khóa của tất cả cảnh chưa xong trên đúng tài khoản, kể cả khi lượt cũ chưa xác nhận dừng. Nếu Muse còn đang tạo, chờ ô chat sẵn sàng trước khi gửi. Cảnh đã lưu và các tài khoản, dữ liệu khác được giữ nguyên.

## Sửa luồng chờ và gửi của 0.6.2

Tool bấm nút Gửi trong vùng soạn thảo thay vì giả định Enter gửi được. Selector nút gửi để trống sẽ tự nhận diện nhãn Send/Gửi, nút submit hoặc biểu tượng mũi tên được hỗ trợ; có nhiều nút hoặc không nhận diện được thì báo lỗi, giữ bản nháp. Việc gửi vẫn chờ đúng prompt xuất hiện trong chat, không bấm lại mù.

Nhận player đã tải metadata mà chưa tải khung hình và liên kết MP4/WebM có thumbnail, gắn với đúng phản hồi. Ghép nội dung prompt nhiều đoạn bằng văn bản hiển thị thay vì nối dính các đoạn HTML. Mỗi thao tác đọc/điều khiển trang có hạn chờ20 giây; lỗi hiện trên danh sách ngay cả khi đang lọc Đang chờ. Khi dừng/lỗi, không chờ vô hạn việc dọn tracker.

Giao diện Muse thực chưa truy cập được từ môi trường này. Nếu vẫn không nhận thẻ clip, chọn đúng tài khoản rồi bấm **Xuất thông tin lỗi chat**, lưu JSON và gửi tệp để kiểm tra. Tệp chứa cấu trúc DOM, thuộc tính giao diện đã lọc, trạng thái player và bước lỗi; không chứa cookie, storage, giá trị ô nhập, nội dung prompt hoặc URL có token. Không công khai tệp hỗ trợ lên GitHub. Đây là chẩn đoán cần thiết để xác minh adapter với markup thực, không phải bằng chứng mọi dạng player đã được hỗ trợ.

## Tạo liên tục, đúng prompt và tải về

Mặc định tool chạy song song theo tài khoản và tự chuyển đến hết danh sách. Với2 tài khoản, TK1 gửi cảnh1 và TK2 gửi cảnh2 cùng lúc; tài khoản nào tải xong video trước sẽ nhận cảnh tiếp theo, không phải chờ tài khoản kia. Khi nâng cấp từ0.6.2 trở về trước, app tự chuyển cấu hình cũ sang song song một lần; sau đó giữ lựa chọn bạn lưu trong Cài đặt. Mỗi tài khoản thực hiện: xác nhận đúng prompt trong chat → chờ video trả lời prompt đó → tải và kiểm tra tệp video → chuyển prompt tiếp theo. Mở và đăng nhập đủ tài khoản đã chọn trước khi chạy. Chế độ **Lần lượt** vẫn có trong Cài đặt nếu bạn chủ động chọn. Mỗi tài khoản vẫn chỉ giữ một tác vụ đang xử lý, không gửi thêm trước khi tải xong. Khoảng nghỉ giữa hai lượt của cùng tài khoản mặc định3 giây, điều chỉnh0–120 giây.

Mỗi thẻ hiển thị cảnh/prompt gốc, giai đoạn xử lý, thời gian chờ, tiến độ Muse khi trang thực sự cung cấp và tiến độ tải khi trình duyệt cung cấp số byte. Không tạo phần trăm giả khi Muse không có số liệu. Tệp đã tải phát trực tiếp trong đúng thẻ, giữ nguyên trình phát khi trạng thái cập nhật.

Tool chụp trạng thái trước khi gửi, tìm tin nhắn trùng nguyên prompt rồi gắn video ở phản hồi sau tin nhắn đó. Không lấy bất kỳ URL video mới nào trong toàn trang. Video cũ, phản hồi của prompt khác hoặc nhiều kết quả không rõ ràng không được coi là hoàn tất. Luồng tải ưu tiên nút **Tải xuống/Download** của đúng phản hồi, bắt sự kiện download trước khi bấm và chỉ đánh dấu xong sau khi lưu/kiểm tra tệp. Tên file bắt đầu bằng số cảnh, giữ đúng định dạng MP4/WebM nhận được; file dở không hiển thị là hoàn tất.

Nếu video đã tạo trên Muse nhưng tác vụ lỗi/gián đoạn, mở đúng chat của tài khoản rồi bấm **Tìm / tải video đã tạo** trên thẻ. Thao tác này tìm lại chính xác prompt và tải kết quả mà không gửi prompt mới, không chạy tiếp các tác vụ đang chờ. Nếu chat có nhiều tin nhắn trùng nguyên prompt, tool báo cần kiểm tra thay vì đoán video. **Gửi lại prompt** là thao tác riêng có thể tạo clip trùng và tốn thêm credit.

## Nhập prompt và ảnh

1. Với bộ prompt đã viết sẵn (như `PROMPT 01 — 8 seconds`), chọn mặc định **Tự nhận diện PROMPT / SCENE / CẢNH — giữ nguyên** và dán toàn bộ văn bản.
2. Chọn một ảnh chung cho tất cả prompt, hoặc ảnh theo số thứ tự. Chọn thư mục ảnh `01.png`, `02.png`, … để tự ghép đúng số prompt, không phụ thuộc thứ tự hộp chọn file. Nhiều ảnh cùng số được gắn vào cùng cảnh; ảnh không khớp/cảnh thiếu ảnh được báo rõ.
3. Bấm **Đọc / cập nhật danh sách** để xem/sửa hoặc bấm **Tạo video** để nhập rồi chạy. Có thể dán ảnh ở ô chung hoặc từng dòng. **Áp ảnh cho tất cả prompt đang chờ** cập nhật các tác vụ đã có.
4. Nếu danh sách cũ đã bị tách sai, bấm **Xóa tất cả đang chờ**, dán lại văn bản gốc rồi tạo. Không tự xóa công việc cũ khi nâng cấp.

Mỗi khối prompt hoàn chỉnh được giữ nguyên hành động, nhân vật và camera, không tách câu/đoạn hay thêm mẫu chat. Nếu có nhãn `VIDEO PROMPT` và `ENGLISH VOICEOVER`, chỉ phần video được gửi; lời dẫn được lưu riêng để dựng. Bộ văn bản 100 KB người dùng cung cấp đã được kiểm tra là **60 prompt × 8 giây**, thay vì hàng trăm mảnh. Văn bản đó không được đưa lên GitHub.

Chỉ dùng chế độ **Kịch bản thô → prompt theo mẫu** khi muốn tool thực sự viết thêm mẫu hướng dẫn. Chế độ này dùng quy tắc, không có mô hình AI hoặc dịch tự động. Thời lượng/tỉ lệ trong prompt là yêu cầu gửi Muse, không bảo đảm clip thực tế luôn đúng; muốn nối đúng tổng thời lượng cần kiểm tra kết quả.

## Dừng, xóa và đóng app

- **Dừng ngay** ngắt chờ/tải và thử bấm Stop/Dừng của mỗi tài khoản. Tiếp tục gửi lại cảnh chưa xong bằng lượt mới; lấy lại kết quả cũ chỉ qua nút Lấy video đã tạo.
- **Xóa tất cả đang chờ** chỉ xóa tác vụ chưa gửi. **Xóa toàn bộ danh sách** dừng rồi xóa metadata; giữ file video đã tải.
- Đóng cửa sổ app sẽ dừng hàng đợi, lưu phiên và đóng các trình duyệt do app mở. Chỉ một instance được chạy; mở lần nữa đưa cửa sổ đang chạy lên trước.

## Tài khoản và trình duyệt

Cài đặt cho phép chọn trình duyệt tích hợp, Chrome, Edge hoặc Chromium khác. Mỗi loại trình duyệt và mỗi tài khoản dùng hồ sơ riêng do app tạo; không dùng hồ sơ Chrome/Edge cá nhân. Có thể mở tối đa10 tài khoản. Chế độ song song cho mỗi tài khoản chạy một prompt và nhận việc tiếp theo sau khi đã lưu video.

Nút **Đăng xuất tài khoản này** xác nhận rồi xóa dữ liệu đăng nhập của đúng hồ sơ đang chọn; các tài khoản khác và trình duyệt cá nhân giữ nguyên. Cookie phiên được lưu mã hóa với Electron safeStorage (Windows DPAPI); không đưa vào file xuất hoặc repo. Phiên vẫn có thể bị Muse thu hồi/hết hạn.

**Bản 0.5.1 đã bỏ toàn bộ mục VPN/IP Mỹ và kiểm tra quốc gia.** Muse mở trực tiếp trong trình duyệt đã chọn. Cấu hình IP/VPN cũ tự loại bỏ khi nâng cấp; cookie, trial/key và tác vụ được giữ nguyên.

## Gửi ảnh và giới hạn Muse

Không còn popup xác nhận ảnh mỗi tác vụ. Tool chờ preview ảnh mới, trạng thái tải kết thúc và nút gửi sẵn sàng; hỗ trợ selector ảnh sẵn sàng riêng nếu DOM Muse khác. Không nhận được tín hiệu thì báo lỗi trước khi gửi, không gửi mù. Với giao diện chỉ tạo file input sau dấu +, cần mở phần đính kèm trên Muse trước hoặc hiệu chỉnh adapter.

Chưa có quyền truy cập tài khoản/DOM Muse thực để xác minh end-to-end. Player iframe/MSE, giao diện chưa nhận diện được vùng phản hồi, URL video tái sử dụng hoặc thay đổi HTML có thể cần chỉnh selector/adapter. Có selector vùng phản hồi riêng trong Cài đặt; khi không gắn được chắc chắn thì dừng để kiểm tra. Kiểm thử dùng Chromium/fixture cục bộ và giả lập, không thay thế chạy tài khoản thực. Không tự retry tác vụ lỗi để tránh dùng credit trùng.

## Dùng thử, key và QR

Dùng thử24 giờ tính từ lần mở đầu tiên. Hết hạn chỉ chặn tạo/gửi prompt mới; vẫn xem/xuất clip và nhập key được. Key gắn với mã máy và được ký Ed25519. Xem [hướng dẫn chủ phần mềm](tools/README.md) để cấp key; khóa ký riêng không nằm trong app/GitHub.

QR BIDV theo thông tin người dùng cung cấp: TRIEU VAN TINH, 3950588072, không có PGD/chi nhánh, không gắn số tiền cố định. Chuyển khoản không tự kích hoạt key; chủ phần mềm phải kiểm tra giao dịch và cấp key thủ công. Hệ thống offline cơ bản có thể bị reset/sửa source; bán thương mại cần backend trial/license và xác nhận thanh toán riêng.

## Xuất video

Mặc định giữ clip riêng. Nút **Xuất clip cho CapCut** tạo gói media đánh số đúng thứ tự và lời dẫn riêng; người dùng import vào CapCut rồi kéo lên timeline. Chưa phải native project tự mở timeline.

Nối MP4 tùy chọn cần FFmpeg/ffprobe trên máy (chưa đóng kèm): chọn ffmpeg.exe cùng thư mục ffprobe.exe trong Cài đặt. Chuẩn hóa1920×1080/30fps H.264/AAC, giữ âm thanh hoặc thêm im lặng, giữ file nguồn. Chỉ nối/xuất gói đầy đủ khi mọi cảnh hoàn tất.

## Phát triển và kiểm thử

Node22 trở lên: `npm ci`, `npm test`, `npm run test:ui`, `npm run dist:win`. Các kiểm tra `node test/submit-diagnostics-smoke.cjs`, `node test/cards-smoke.cjs`, `node test/muse-tracker-smoke.cjs`, `node test/download-capture-smoke.cjs` xác minh thẻ video, gắn kết quả theo prompt và tải/cancel tệp video thật từ máy chủ cục bộ; smoke tải cần FFmpeg hoặc MUSE_VIDEO_FIXTURE. Test UI và browser smoke cần Chromium; đặt CHROMIUM_PATH nếu khác /usr/bin/chromium. `node test/attachment-ready-smoke.cjs` kiểm tra readiness ảnh trên DOM fixture thật. FFmpeg smoke riêng: `npm run test:merge`.

Các test đơn vị kiểm tra import60 cảnh, mapping ảnh, hủy job đang chờ, xóa hàng loạt, vòng đời cửa sổ, phiên mã hóa, mở Muse không phụ thuộc IP, trial/key và QR. Test trình duyệt không gọi dịch vụ Muse hoặc ngân hàng. Bản Windows unsigned được build qua GitHub Actions, tải ở Releases.

## Update 1.26.4

- **Truyện đời thường:** hai kiểu Màu nước và Hoạt hình phẳng dùng nhân vật liền khối mới. Một nét bao liên tục từ bắp đến cẳng, vai áo nối thân; mảng sáng, bóng, cổ áo và nếp vải tạo chiều sâu.
- Ông/bà có dáng mặt, kiểu tóc và quần áo riêng. Nhân vật giữ diện mạo trong cùng truyện, với phối đồ khác giữa các truyện. Các kiểu vẽ còn lại và 17 bối cảnh được giữ nguyên.

## Update 1.26.3

- **Truyện đời thường:** 17 bối cảnh Canvas, thêm bếp, phòng ngủ, hiên, phòng chờ khám, chợ, lớp học, thư viện, bờ hồ, xưởng và vườn. Tên cảnh rõ ràng được ưu tiên hơn nhãn chung (ví dụ «Back in the Classroom» không dùng văn phòng).
- Đổi bố cục máy quay giữa các cảnh, và thay phối màu phòng khách/các bối cảnh mới giữa các truyện, nhưng giữ phối màu ổn định trong cùng truyện.
- Trình sửa cho chọn bối cảnh và giờ trong ngày ngay trên từng cảnh. Bản vẽ tích hợp sẵn, không gọi AI ảnh và không dùng thêm lượt tạo ảnh Muse.

## Update 1.26.2

- **Truyện đời thường:** xem thử cảnh giữ đúng kiểu vẽ đã chọn. Có thanh tua để kiểm tra khung hình ở bất kỳ thời điểm nào trong cảnh trước khi xuất.
- Canvas tự chèn các cú cận cảnh bánh sinh nhật, điện thoại và phong thư theo câu kể tiếng Anh. Tuổi chỉ hiện trên nến khi truyện có thông tin. Không đổi thời lượng, lời đọc hay phụ đề.
- Kiểm tra bằng câu chuyện sinh nhật tuổi 70, FFmpeg với dữ liệu mẫu và giao diện Chromium dùng phản hồi Muse mẫu.

## Update 1.26.1

**Tab «Truyện đời thường» có thêm nút «Tạo 3 ảnh bìa»: tool tự vẽ 3 ảnh bìa YouTube 16:9 từ chính truyện (mặt cận ở khoảnh khắc cảm xúc + chữ hook to có viền).**

- **Cách chạy:** bấm «Tạo 3 ảnh bìa» ở thẻ truyện (làm được ngay khi truyện đã viết xong, không cần dựng video). Tool chọn 3 khoảnh khắc ở 3 cảnh khác nhau có nét mặt mạnh nhất (ngạc nhiên, buồn, cười phá, lo lắng, gượng gạo), ưu tiên có dấu !/? và gần cao trào truyện; ảnh 1 và 3 phóng cận mặt, ảnh 2 là cảnh hai người (chữ nằm dải dưới). Mặt nằm về phía nhân vật đang đứng, chữ chiếm phía còn lại; không có chữ phụ đề, miệng nói hay chớp mắt; màu đẩy đậm hơn video một chút để nổi bật khi thu nhỏ.
- **Chữ trên ảnh:** Muse viết 3 dòng 2–4 từ cùng lúc với 10 tiêu đề (truyện mới, hoặc bấm «Viết lại 10 tiêu đề»). Truyện cũ chưa có thì tool lấy câu thoại ngắn gay cấn trong truyện, rồi mệnh đề của tiêu đề / hook. Ô chữ dưới mỗi ảnh sửa được: gõ chữ mới rồi bấm «Vẽ lại chữ» (giữ nguyên khoảnh khắc).
- **Lưu:** ảnh JPEG 1920×1080 (dưới 2 MB, đúng giới hạn YouTube) lưu cạnh video trong `<thư mục truyện>/anh-bia/anh-bia-1.jpg … 3.jpg`; nút «Lưu…» chép ra nơi khác, tên mặc định theo tiêu đề đăng.
- **Kỹ thuật:** vẽ ngay trong giao diện bằng đúng bộ vẽ của video (theo kiểu vẽ đã chọn cho truyện, cả 7 kiểu), không mở cửa sổ ẩn nên bấm là ra sau vài giây.
- **Kiểm chứng:** 6 test đơn vị mới (chọn chữ, chọn khoảnh khắc, bộ vẽ, lưu ảnh và từ chối ảnh hỏng, nối giao diện) + bài thử giao diện thật `life-thumb-smoke` (Chrome/Edge: bấm nút → 3 JPEG 1920×1080 → sửa chữ → lưu, cả bản tiếng Anh); đã xem bằng mắt ảnh mẫu ở cả 7 kiểu vẽ (mỗi ảnh vẽ khoảng 0,1 giây trong Chrome).
- **Chưa kiểm chứng:** ảnh bìa có tăng tỉ lệ nhấp thật không (cần đăng thử và so sánh trong YouTube Studio); Muse thật có trả đúng 3 dòng chữ ảnh bìa không (thiếu thì tool dùng chữ dự phòng, không báo lỗi); ảnh mẫu dùng nhân vật và bối cảnh của bộ vẽ hiện tại, mặt người que nhỏ nên vẫn nên xem lại ảnh trước khi đăng.

## Update 1.26.0

**Ba thay đổi: tab «Truyện đời thường» có chọn kiểu vẽ và nhân vật liền khối; «Hoạt hình hài vui» viết gag cụ thể và nối cảnh chặt hơn; cảnh chờ Muse quá 10 phút tự chuyển sang tài khoản khác.**

- **«Truyện đời thường» · Kiểu vẽ:** ô «Kiểu vẽ» chọn một trong 7 kiểu: Hoạt hình phẳng (mặc định), nỉ, giấy cắt, mực, màu nước, sáp màu, phim cũ. Nhân vật «Hoạt hình phẳng» vẽ liền khối (viền vẽ trước, màu tô sau nên không còn khớp tròn như robot), mặt mềm, bóng đổ nhiều lớp mỏng. Máy quay có đủ kiểu: cận, hai người, chèn chi tiết, lộ cảnh, đẩy vào, lia nhanh, trượt nhẹ, chóng mặt; nền mờ theo độ sâu và nhòe chuyển động khi lia nhanh. Có biển tên truyện và biển chương đầu cảnh. Nhân vật thở, đảo mắt, gật đầu, nhún, cử động tay theo lời; miệng mở theo đường âm lượng của giọng đọc.
- **«Hoạt hình hài vui» · kịch bản bớt nhạt:** mỗi cảnh phải có dòng `LAUGH` (kiểu gag: đảo ngược, domino, leo thang, đánh lạc hướng, cực đoan, hiểu nghĩa đen, mặt lạnh, nhắc lại, quả báo, kèm một câu nói rõ ai làm gì với vật gì và hỏng thế nào). Cấm gag sáo (vỏ chuối, ngã bùn, cào vào mặt…), một chương phải trộn ít nhất 3 kiểu và không kiểu nào quá nửa số cảnh, trò đã kể được đưa vào các chương sau để không lặp. Hồ sơ phim có thêm «gag chạy xuyên suốt» (lặp lại qua nhiều chương, mỗi lần một biến tấu) và gag mỗi chương phải là chuỗi nhân quả có vật cụ thể.
- **«Hoạt hình hài vui» · cảnh nối tiếp nhau:** mỗi cảnh có dòng `BECAUSE` (vì sao nó bắt đầu như vậy sau cảnh trước); lời nhắc bắt giữ hướng chạy trên màn hình, ai ở đâu, ai cầm gì, vết sưng bùn; chương sau nhận «chương trước bàn giao gì» và chương trước phải gieo mầm cho chương sau. Tool kiểm: cảnh «nối» đổi nhân vật chính, cảnh không nhặt lại gì từ khung cuối cảnh trước, nhân vật chính vắng mặt quá nhiều đều bị đòi viết lại kèm lý do (lượt thứ ba chấp nhận để không mất cả phim). Cảnh «cắt» cùng nhân vật dùng khung cuối thật của clip trước làm ảnh tham chiếu cho ảnh mốc, nên giữ đúng nơi chốn và vết tích (đổi lại ảnh mốc đó phải chờ clip trước xong).
- **Tự chuyển tài khoản:** cảnh chờ Muse quá 10 phút mà chưa có kết quả thì tool tự làm như bấm «Thử TK khác»: bấm Dừng trong Muse ở tài khoản kẹt rồi gửi cảnh sang tài khoản khác, thẻ ghi lý do. Chỉ khi chạy song song từ 2 tài khoản; không đụng cảnh đã có kết quả hoặc đang tải; mỗi cảnh chuyển tối đa 5 lần.
- **Kiểm chứng:** test đơn vị mới cho kiểu vẽ, kịch bản hài (Muse giả), kiểm mạch nối, hàng đợi tự chuyển tài khoản; toàn bộ bộ test chạy trên Linux và trên máy dựng Windows của CI.
- **Chưa kiểm chứng:** Muse thật có tuân thủ khuôn mới (`LAUGH`, `BECAUSE`, gag chạy xuyên suốt) hay không, và kịch bản có thật sự hài hơn không (cần tạo thử một phim); cửa sổ ẩn Electron vẽ video dài đầy đủ; miệng nhép theo giọng thật; dáng đi / ngồi trong kiểu phẳng; mốc 10 phút tự chuyển tài khoản chưa thử với Muse thật (mốc cố định, chưa có ô cài đặt).

## Update 1.25.0

**Tab mới «Truyện đời thường»: tool tự chọn đề tài, tự viết truyện, tự vẽ từng cảnh bằng canvas, đọc giọng và xuất MP4 hoàn chỉnh** (kênh «The Quiet Years»: truyện đời thường tiếng Anh, khán giả 50+/60+, 10–20 phút).

- **Cách chạy:** để trống ô đề tài (hoặc chọn nhóm: già đi, gia đình, hàng xóm, bạn cũ…) → Muse lập dàn ý (tên truyện, nhân vật, 25–60 cảnh) rồi viết từng lượt 4 cảnh gồm lời kể và «đạo diễn» (ai đứng/ngồi ở đâu, tư thế, nét mặt, nhìn ai, máy quay) → giọng Microsoft miễn phí đọc từng cảnh → bộ vẽ canvas dựng từng khung hình → ffmpeg ghép hình + tiếng + nhạc nền (tự hạ nhỏ khi có lời) → `.mp4` kèm file tiêu đề, mô tả, chương, thẻ cho YouTube.
- **Bộ vẽ tự làm, không dùng ảnh có sẵn:** nhân vật khớp tay chân (IK), nét mặt, tư thế, máy quay đẩy/kéo/lia, phụ đề theo câu; 7 bối cảnh: tàu điện, quán cà phê, trong nhà, văn phòng, triển lãm, phố, công viên.
- **Sửa được trước khi dựng:** xem và sửa lời từng cảnh, đổi giọng/tốc độ/nhạc/số cửa sổ vẽ, tạo 10 tiêu đề khác nhau, dựng lại không cần viết lại; viết dở thì «Viết tiếp» giữ phần đã có; mở lại app giữa chừng vẫn làm tiếp được.
- **Dùng chung hạ tầng «Bản đồ lịch sử»:** tài khoản Muse rảnh, cửa sổ vẽ ẩn song song, ghép ffmpeg; khóa theo gói giống các tab dài hạn. Truyện lưu ở `<thư mục lưu>/TruyenDoiThuong/<tên>/` (`kich-ban.json`, `ban-nhap.json`, video).
- **Kiểm chứng:** 23 test mới (kế hoạch, từ vựng khớp bộ vẽ, vẽ thử mọi tư thế × nét mặt, bộ viết với Muse giả, dựng thật bằng ffmpeg: độ dài, số khung, giọng đặt đúng giây, dừng giữa chừng), bộ test đầy đủ 634/634 qua trên Linux; trang vẽ dựng 8 bối cảnh thật trong Chrome không lỗi.
- **Chưa kiểm chứng:** Muse thật có luôn trả JSON đúng từ vựng hay không (tool tự hỏi lại kèm lời sửa tối đa 3 lần/lượt, nhưng chưa thử với Muse thật); cửa sổ ẩn Electron vẽ video dài đầy đủ (thời gian dựng video 10–20 phút chưa đo); giao diện tab chưa được người dùng thử. Hình vẽ phẳng, nhân vật đứng còn hơi lùn.

## Update 1.24.0

**Bản chạy trên MacBook (macOS 12 trở lên): file `.dmg` cho chip Apple M1–M4 và cho Mac Intel.** Cùng một app, cùng tính năng; tải ở trang bản phát hành `muse-studio-v1.24.0`.

- **Cài và mở lần đầu:** mở `.dmg`, kéo «Muse Video Studio» vào Applications. App chưa có chữ ký Apple Developer (tốn phí hằng năm) nên macOS chặn lần đầu: vào **Cài đặt hệ thống → Quyền riêng tư & Bảo mật → kéo xuống bấm «Vẫn mở» (Open Anyway)** cho Muse Video Studio, hoặc mở Terminal gõ `xattr -cr "/Applications/Muse Video Studio.app"` rồi mở lại. Chỉ cần làm một lần.
- **FFmpeg đã đi kèm trong app** (bản riêng cho chip M và Intel), tự nhận khi mở lần đầu; nếu máy đã có Homebrew ffmpeg thì cũng nhận. Vẫn chọn tay được ở «Kết nối & cài đặt».
- **Menu và phím tắt macOS:** có menu ứng dụng nên Cmd+C / Cmd+V / Cmd+A / Cmd+Z chạy trong các ô nhập.
- **PATH khi mở từ Dock/Finder** được bổ sung thư mục Homebrew và Python.org, nên «Cài giọng miễn phí» tìm thấy Python 3.10–3.13 dù app không mở từ Terminal. Chưa có Python thì thông báo chỉ cách cài (python.org hoặc `brew install python@3.12`).
- **Giọng đọc có sẵn của Mac** (lệnh `say`, chạy offline) dùng được ở mục giọng «có sẵn của máy», không cần Python. Muốn tiếng Việt thì thêm giọng Linh trong Cài đặt hệ thống → Trợ năng → Nội dung được đọc. Giọng Microsoft (edge-tts), VieNeu và clone vẫn cần Python như bản Windows.
- **Mã máy/giấy phép:** Mac dùng mã phần cứng riêng (IOPlatformUUID), nên key cấp cho máy Windows không dùng chung cho Mac; cần cấp key mới cho Mac.
- Chữ hướng dẫn chọn file ffmpeg/trình duyệt không còn «.exe».
- **Kiểm chứng:** CI chạy trên máy macOS thật của GitHub (Apple Silicon): test mã hỗ trợ Mac, dựng app, ký ad-hoc, mở app đã đóng gói và kiểm tra cửa sổ chính tải được, ffmpeg/ffprobe đi kèm chạy được. **Chưa thử trên MacBook của người dùng** (tạo video thật với Muse, nghe thử giọng, kéo thả file…); gặp lỗi gửi ảnh chụp màn hình kèm nội dung lỗi. Bản Intel chỉ kiểm tra được ở bước đóng gói, chưa chạy thử.

## Update 1.23.1

**«Hoạt hình hài vui» · «Cà khịa – rượt đuổi»: sát video mẫu hơn (ếch – ốc sên – lươn điện – vịt – nhím – rái cá).** Phản hồi: hành động trong phim vô nghĩa. Xem lại từng cảnh của video mẫu và siết công thức:

- **Đòn trả đũa đến từ sức mạnh ẩn của chính con vật bị trêu** (ốc sên lộ cơ bắp quăng ếch, lươn phóng điện, nhím xù gai, mật ong kéo đàn ong), không phải tai nạn ngẫu nhiên hay đồ vật từ đâu chui ra.
- **Nguyên nhân hiện ra trước hậu quả:** cảnh ngay trước tai nạn phải gieo dấu hiệu (giọt mật nhỏ xuống đầu ếch, mắt lươn lấp ló trong khe đá) để tai nạn thấy hợp lý.
- **Cảnh chuyển chỗ:** giữa hai nơi luôn có cảnh ngắn nhân vật bay hoặc lăn mờ chuyển động (cuộn tròn lăn dốc, chấm nhỏ giữa trời) rồi mới đáp xuống chỗ mới.
- **Mọi hành động có lý do nhìn thấy được** (muốn đồ ăn, trả thù, trốn thoát, khoe khoang), kèm bảng biểu cảm hoạt hình để chọn thay vì bịa (lưỡi dãn như thun, phồng tròn, bẹp như bánh, lăn như quả bóng, cơ bắp nổi lên, bóng xương khi bị điện giật, mắt xoáy, cắm đầu xuống đất, lông dựng đứng).
- **Bạn đồng hành không bị nhét vào mọi cảnh**, chỉ xuất hiện khi có việc làm (phản ứng, giúp, hoặc làm rối thêm); như video mẫu, nhân vật chính đi một mình phần lớn phim.
- **Chưa kiểm chứng với Muse thật:** các sửa này nằm ở kịch bản và lời nhắc; chất lượng hình động (nhân vật giữ nguyên dáng, cử động có hồn) vẫn do mô hình video của Muse quyết định.

**«Bản đồ lịch sử»: sửa tách nền chân dung bị lủng (thumbnail «Chiến dịch» và chibi).** Phản hồi: chân dung tượng đá trên thumbnail bị khoét lỗ, bản đồ đỏ/xanh lộ ra qua mặt, mũ và cổ áo.

- **Nguyên nhân:** hàm tách nền cho vùng tối lan từ rìa ảnh vào trong theo bóng đen mịn; tượng đá có bóng đổ tối nối liền ra nền nên các hốc tối bên trong (mũ, hốc mắt, cổ áo) bị coi là nền và thành trong suốt.
- **Cách sửa:** bịt các kẽ hẹp giữa các điểm sáng (≈7% cạnh ngắn của ảnh), cho nền lan lại từ mép nhưng không qua chỗ đã bịt; hốc tối chỉ nối với ngoài bằng kẽ hẹp thì giữ đục. Phần tối nằm hở rộng ra ngoài rìa (không phân biệt được với nền) vẫn bị bỏ như cũ. Test mới dựng lại đúng ca lỗi bằng ảnh giả (bản cũ lủng cả ba hốc, bản mới giữ đục).
- **Lời nhắc vẽ tốt hơn:** chân dung dặn Muse giữ đá luôn xám nhạt kể cả chỗ bóng đổ (không đen) để cả hình người tách khỏi nền đen; chibi dặn không mặc đồ đen tuyền. Chân dung đã vẽ trước đây vẫn dùng được; muốn ảnh sạch hơn thì bấm «Tạo lại thumbnail» để Muse vẽ chân dung mới.

## Update 1.23.0

**«Bản đồ lịch sử»: nhân vật chibi đứng trên bản đồ (bước 2) và ảnh thật chèn vào cảnh cắt (bước 3) của video ngắn kiểu mẫu.** Phản hồi: muốn video bản đồ có nhân vật hoạt hình nhỏ đứng trên lãnh thổ và có ảnh thật xen giữa như video mẫu.

- **Ô «Ảnh thật chèn vào cảnh cắt» mới** (Không / Có), tắt mặc định vì mỗi ảnh cần một lượt Muse vẽ. Chọn «Có» thì trước khi dựng, Muse vẽ tối đa 4 ảnh chân thực (kiểu ảnh tư liệu tái hiện lịch sử, không chữ, không máu) cho các giai đoạn quan trọng có «cảnh cắt», chọn rải đều từ đầu tới cuối video; lời nhắc lấy tên giai đoạn, năm, nước và câu đầu của lời đọc. Ảnh được cắt vừa khung (ngang hoặc dọc theo khung hình đã chọn) và hiện trong chính khung «cắt cảnh» nảy giữa màn hình, thay cho cảnh vẽ tay của giai đoạn đó; các giai đoạn còn lại giữ cảnh vẽ tay.
- **Chỉ kiểu «Hoạt hình sáng»** có khung cắt cảnh, nên kiểu Atlas cổ và Tài liệu tối bỏ qua bước này (không tốn lượt vẽ). Ảnh nào Muse không vẽ được, hàng đợi Muse đang chạy hoặc ảnh hỏng thì bỏ qua ảnh đó và vẫn dựng bình thường (lý do ghi ở `photoNote` của video). Ảnh lưu ở `anh-that-N.png` trong thư mục video và dùng lại cho lần dựng sau; đổi tiêu đề giai đoạn thì chỉ ảnh của giai đoạn đó được vẽ lại.
- **Chưa thử với Muse thật:** ảnh Muse trả về có đúng phong cách / tỉ lệ hay không chỉ biết khi chạy thật (đã thử bằng ảnh giả: hiện đúng khung ở cả ngang và dọc). Test mới: `maphist-photo-smoke.cjs` và các test trong `maphist.test.cjs`.
- **Sửa test giao diện chập chờn** (bước xóa video): bản giả lập không đẩy trạng thái mới sau khi xóa như app thật nên bộ vẽ hoãn vẽ lại trạng thái cũ; app thật không bị.

**Nhân vật chibi đứng trên bản đồ (bước 2).** Phản hồi: muốn video bản đồ có nhân vật hoạt hình nhỏ đứng trên lãnh thổ như video mẫu.

- **Ô «Nhân vật chibi» mới** (Không / Có), tắt mặc định vì mỗi nhân vật cần một lượt Muse vẽ ảnh. Chọn «Có» thì trước khi dựng, Muse vẽ tối đa 3 nhân vật (các thế lực xuất hiện nhiều giai đoạn nhất; thế lực chính dùng nhân vật chính của chủ đề, ví dụ Thành Cát Tư Hãn; thế lực khác là người đại diện mặc trang phục thời đó), mỗi nhân vật khoảng 1–3 phút. Chọn được lúc tạo video và cả lúc bấm «Dựng lại» / «Dựng video» ở cửa sổ kịch bản.
- **Cách vẽ:** ảnh Muse vẽ trên nền đen được tách nền, cắt sát người, thêm viền trắng kiểu sticker và bóng đổ, rồi đứng trên lãnh thổ của thế lực đó ở chỗ thoáng (tránh mặt hoạt hình và ký hiệu địa danh), nhún nhẹ và bật ra khi sang giai đoạn mới; mỗi giai đoạn tối đa hai nhân vật (hai thế lực lớn nhất có ảnh). Dùng cho cả ba kiểu hình và cả khung ngang lẫn dọc.
- **Không làm hỏng việc dựng:** ảnh nào Muse không vẽ được, hàng đợi Muse đang chạy, ảnh trống hay hỏng thì bỏ qua ảnh đó và vẫn dựng bình thường (lý do ghi ở `chibiNote` của video). Ảnh đã vẽ lưu ở `chibi-N.png` trong thư mục video và dùng lại cho các lần dựng sau. Bấm «Dừng dựng» dừng được cả lúc đang chờ Muse vẽ.
- Chưa có (bước 3): ảnh thật chèn theo từng đoạn và đồ vật dán (tiền, vương miện, tàu…).
- Thêm test: chọn nhân vật và lời nhắc; chạy thật hàm vẽ nhân vật với hàng đợi giả (vẽ, dùng lại, bận, lỗi, dừng); `maphist-chibi-smoke` dựng khung thật bằng trình duyệt cho 3 kiểu hình × 2 khung (có ảnh thì khác khung không có; ảnh trống / hỏng thì bỏ qua).

## Update 1.22.1

**«Hoạt hình hài vui · Cà khịa – rượt đuổi»: viết lại theo đúng hai video mẫu (ếch môi to, ếch bắt nạt ốc), các cảnh nối nhau liên hoàn.** Phản hồi: kiểu cà khịa rượt không ra gì, không giống mẫu, các cảnh phải tiếp nối nhau.

- **Phân tích mẫu:** mẫu là MỘT nhân vật chính có nét hài rõ (môi to…) và một bạn nhỏ cưỡi trên đầu; cả phim là chuỗi domino nhân quả: chọc một con vật → nó trả đũa → rượt → cú thoát hỏng to → nhân vật bị văng sang chỗ mới (bay lên trời rồi rơi xuống ao, lăn xuống hang, bị dòng nước cuốn…) và NGAY ĐÓ con vật kế tiếp, to hơn, đã ở đó; vết tích (môi sưng, bị ong đốt, bùn, nơ méo) mang theo qua các cảnh; cuối phim kẻ thù thành bạn, chung một gag. Bản cũ lại là «giải thưởng + đạo cụ + gợi con thú kế» rườm rà và bắt «mỗi cảnh khác hẳn cảnh trước» nên các cảnh rời rạc.
- **Công thức mới** (kiểu «Cà khịa – rượt đuổi» và chế độ «Muse tự chọn» khi chọn cà khịa): CHỌC → NỔI GIẬN (cận mặt) → RƯỢT → SỐ XUI (thoát hỏng) → VĂNG sang chỗ mới; cảnh đầu của chương bắt đầu đúng chỗ và đúng khoảnh khắc cảnh cuối chương trước kết thúc; mỗi chương một loài mới ở địa hình mới, mức nguy hiểm tăng dần, ít nhất 5 loài.
- **Luật nối cảnh:** bỏ luật «mỗi cảnh khác hẳn cảnh trước», thay bằng «mỗi cảnh là hệ quả trực tiếp của cảnh trước»; kiểu cà khịa nối liền khoảng 80% số cảnh và tối đa 4 cảnh liền (kiểu khác vẫn 2 cảnh để nhân vật không trôi dáng); cảnh phải «cắt» thì ảnh mốc phải vẽ đúng khoảnh khắc NGAY SAU cảnh trước (cùng nhân vật, cùng vết tích, chỉ đổi chỗ), tool ghi lại khung cuối cảnh trước và đưa vào lời nhắc vẽ ảnh mốc.
- **Nhãn trong app** bỏ chữ «(giống video mẫu)» (nói quá) và mô tả đúng hành vi: «chọc thú khác, bị rượt, thoát hỏng, bị văng sang chỗ mới; mỗi cảnh nối từ cảnh trước».
- Chưa thử trên Muse thật: cần chạy một phim để xem Muse có giữ nhân vật qua chuỗi nối dài 4 cảnh không; nếu nhân vật trôi dáng thì giảm `MAX_CHAIN_SATIRE` trong `toon-plan.js`.
- Thêm test: công thức domino, luật nối, chuỗi nối tối đa theo kiểu truyện, ảnh mốc của cảnh cắt mang khung cuối cảnh trước.

## Update 1.22.0

**«Bản đồ lịch sử»: làm được video DỌC 9:16 cho Shorts, TikTok, Reels.** Phản hồi: muốn làm thêm short kiểu video bản đồ dọc (bản đồ, nhân vật, phụ đề từng chữ).

- **Ô «Khung hình» mới** (Ngang 16:9 / Dọc 9:16) cạnh ô «Kiểu hình video». Chọn dọc thì cả ba kiểu hình (Hoạt hình sáng, Atlas cổ, Tài liệu tối) dựng ra video 1080×1920; mặc định vẫn là ngang 1920×1080, video cũ không đổi. Lựa chọn được nhớ cho lần sau và lưu theo từng video (dựng lại vẫn đúng khung).
- **Camera tính lại cho khung hẹp:** vùng lãnh thổ được ôm vừa bề ngang 1080 (điểm neo camera đặt thấp hơn: đồng hồ năm, thanh thời gian ở trên, thẻ lời đọc ở dưới).
- **Bố cục dọc:** phụ đề và thẻ lời đọc xuống dòng theo bề ngang hẹp và nâng lên khỏi vùng nút của ứng dụng (khoảng 300 px đáy khung); thanh thời gian của kiểu Atlas cổ chuyển xuống dưới đồng hồ năm; khung cảnh hoạt hình có người (kiểu Hoạt hình sáng) thu vừa chiều ngang; tiêu đề mở đầu và lời cảm ơn cuối ngắt thành nhiều dòng.
- **Xem thử trong «Xem và sửa kịch bản»** vẽ đúng khung đã chọn cho video đó. **Ảnh bìa (thumbnail) luôn 16:9**, kể cả video dọc.
- **Gói đăng:** video dọc có sẵn hashtag #Shorts ở đầu. YouTube Shorts chỉ nhận video tối đa 3 phút nên nên chọn độ dài 1–3 phút (ô chọn có nhắc).
- **Sửa «Tạo lại thumbnail» (bấm mà không thấy gì đổi):** trước đây nút dùng lại đúng chân dung đã lưu và bố cục cố định nên ra ảnh y hệt. Nay mỗi lần bấm: đổi kiểu (Chiến dịch → Đối đầu cho chiến tranh → Trước / Sau), đổi giai đoạn lấy làm nền, đổi bên đặt chân dung (trái / phải, tự lật để nhân vật vẫn nhìn vào bản đồ), đổi tông màu, và nhờ Muse vẽ chân dung MỚI (lời nhắc đổi dáng và ánh sáng). Muse lỗi hay hàng đợi bận thì dùng lại chân dung cũ và nói rõ trong thông báo; ảnh cũ chỉ bị thay khi ảnh mới xong. Thông báo ghi rõ «lần thứ mấy», kiểu nào, chân dung mới hay cũ.
- Chưa có (làm ở các bản sau): nhân vật hoạt hình chibi đứng trên bản đồ, ảnh minh họa chèn theo từng đoạn, đồ vật dán (tiền, biển bán…).
- Thêm test: tùy chọn khung và dòng thời gian dọc, camera, hashtag; ảnh bìa đổi ảnh qua 7 lần tạo lại ở 4 dạng chủ đề (`maphist-thumb-smoke`); `maphist-vertical-smoke` dựng ảnh thật bằng trình duyệt cho cả ba kiểu hình ở cả hai khung.

## Update 1.21.5

**«Hoạt hình hài vui»: truyện độc đáo và cuốn hơn; bỏ hiệu ứng âm thanh và tiếng cười tự tạo.** Phản hồi: nhân vật phải đồng nhất từ đầu đến cuối; cần những pha hay; tiếng «tẹt tẹt» hiệu ứng chán, tiếng cười khán giả cứ vài giây lại nghe, chỉ cần tiếng cười của chính nhân vật; truyện phải đặc sắc, độc đáo, cuốn, không rời rạc.

- **Hiệu ứng âm thanh và tiếng cười khán giả tự tạo mặc định TẮT** (ô «Hiệu ứng âm thanh tổng hợp»; bật lên được nếu muốn). Phim chỉ còn tiếng gốc của clip (tiếng động và tiếng cười của chính nhân vật Muse tạo cùng cảnh) và nhạc nền. Muse cũng không còn bị đòi viết điểm hiệu ứng cho từng cảnh khi tắt, nên lời nhắc gọn hơn.
- **Luật «ORIGINAL AND GRIPPING»:** Muse phải nghĩ ba ý truyện rồi giữ ý lạ nhất (vật quý có bí mật, quan hệ bất ngờ, luật của thế giới nhỏ mà cái kết lật ngược, mục tiêu có hạn chót); nêu câu móc một dòng, câu hỏi trung tâm giữ người xem, và MỘT cú bất ngờ được gài từ đầu; các chương nối nhau bằng «nhưng / vì vậy» chứ không phải «rồi thì»: cái gì nhân vật làm / thắng / mất / hứa ở chương này là lý do của chương sau, đạo cụ, vết thương, món nợ, kẻ thù cũ quay lại, ai cũng quay lại ít nhất một lần.
- **Luật «PULL»:** cảnh 1 đã có chuyện (vật quý trong tầm mắt, rắc rối sắp tới); mỗi chương một pha hành động đặc sắc, to hơn chương trước, chương cuối to nhất; cuối chương treo một câu hỏi, đầu chương sau trả lời; cược tăng dần, đến đáy người xem phải tin vật quý mất hẳn.
- **Luật viết gag («GAG CRAFT»)** như bản 1.21.4: mỗi chương một mánh riêng, đặt bẫy trước, quy tắc ba lần, quả báo đa dạng, mắt xoáy ốc tối đa 2 lần.
- **Nhân vật đồng nhất:** nối liền tối đa 2 cảnh liên tiếp sau ảnh mốc (trước là 3); bạn đồng hành có mặt gần như mọi cảnh; mỗi nhân vật một phụ kiện cố định; nhân vật chính luôn có ảnh tham chiếu (như 1.21.3).
- **Chưa kiểm được trên Muse thật:** đây là thay đổi lời nhắc, đã qua test đơn vị và smoke giao diện; truyện có hay hơn hay không phải xem trên phim thật. Phim đã quay không tự đổi: cần viết lại kịch bản (hoặc tạo phim mới).

## Update 1.21.4

**«Hoạt hình hài vui»: kịch bản viết gag hay hơn, truyện cuốn hơn, nhịp nhanh hơn (độ dài vẫn 7–10 phút).** Phản hồi: nhân vật ổn nhưng nội dung chưa hay: mánh không buồn cười, truyện không cuốn, nhịp chậm. So với video gốc, mánh gây cười nằm ở bạn đồng hành biến hình thành đồ nghề, mỗi chương một mánh khác; bản làm lại thì chương nào cũng một nhịp (chọc → tức → đuổi → con kia tự ngã), mắt xoáy ốc lặp lại ở 4 con vật.

- **Luật viết gag mới («GAG CRAFT»)** gửi cho Muse mọi lần viết kịch bản: mỗi chương MỘT mánh riêng, khác mọi chương trước, làm từ bạn đồng hành biến hình hoặc đạo cụ thắng được ở chương trước; đặt bẫy trước (người xem thấy địa hình / đồ vật ngay đầu chương) để mánh nổ ra thấy thông minh chứ không ngẫu nhiên; quy tắc ba lần (lần 1 bị chặn, lần 2 suýt thành và nhân vật chính gặp nguy thật, lần 3 thành theo cách không ai ngờ); quả báo đến từ chính tính xấu của con vật (tham, kiêu, nhanh, to xác, nóng) và mỗi chương một kiểu khác; mắt xoáy ốc / sao quay quanh đầu tối đa 2 lần cả phim; mỗi chương kế hoạch của nhân vật chính phản chủ một lần để người xem lo trước khi cười; vật quý bị đe dọa thật ít nhất 2 lần trước đoạn đáy; không có cảnh nào chỉ đứng tạo dáng.
- **Nhịp nhanh hơn:** cảnh thở (phản ứng / toàn cảnh) còn tối thiểu 1 trên 10 cảnh (trước là 2) và phải ngắn, vui; cận mặt «tức giận» mỗi chương một kiểu (hơi nước, mắt giật, dậm chân, má phồng), mắt đỏ rực tối đa 2 chương.
- **Giữ nguyên:** độ dài 7–10 phút; nối liền tối đa 3 cảnh (trả lại như cũ sau khi thử 2 cảnh ở 1.21.3); các thay đổi về bạn đồng hành có mặt mọi cảnh, đặc điểm nhận dạng đơn giản, phụ kiện cố định của 1.21.3 vẫn còn.
- **Chưa kiểm được trên Muse thật:** đây là thay đổi lời nhắc, đã qua test đơn vị; có hay hơn hay không phải xem trên phim thật. Phim đã quay không tự đổi: cần viết lại kịch bản (hoặc tạo phim mới) mới dùng luật mới.

## Update 1.21.3

**«Hoạt hình hài vui»: phim bớt đứt gãy, nhân vật bớt đổi dáng.** Phản hồi: phim cầy mangut – xoài rời rạc, nhân vật đổi dáng giữa các cảnh, không theo được chuyện. So với video gốc (chuột + sâu xanh), kịch bản của Muse đúng sườn nhưng hình thể hiện sai: bạn đồng hành chỉ là con bọ rùa tí hon thoáng qua, đuôi sọc phình của nhân vật chính biến thành «vỏ ốc», có con đổi nơ, đổi mũ giữa các clip.

- **Bạn đồng hành có mặt gần như mọi cảnh** (cưỡi trên lưng hoặc đứng ngay cạnh nhân vật chính), mỗi chương làm một việc cứu bạn nhìn thấy được; nhân vật chính và bạn đồng hành có mặt trong mọi cảnh trừ cảnh toàn cảnh.
- **Đặc điểm nhận dạng phải đơn giản:** tai, mũi, mũ, khăn, kính, mảng màu; cấm đuôi / chi to quá cỡ dễ đổi hình. Mỗi nhân vật có đúng MỘT phụ kiện cố định ghi rõ màu và hoa văn (ví dụ «nơ hồng trơn, không chấm bi»).
- **Nhân vật chính luôn đứng đầu danh sách ảnh tham chiếu** của cảnh, nên không bị rớt mất khi cảnh có nhiều nhân vật (ảnh tham chiếu đính kèm tối đa 2).
- **Nối liền tối đa 3 cảnh** (trước là 4), cắt sang ảnh mốc mới sớm hơn để nhân vật bớt trôi dáng. Phim sẽ có thêm một ít ảnh mốc.
- **Chưa kiểm được trên Muse thật:** các thay đổi là lời nhắc và thứ tự ảnh, đã qua test đơn vị; hiệu quả phải xem trên phim thật. Phim đã quay rồi không tự đổi: cần viết lại kịch bản và quay lại.

## Update 1.21.2

**«Bản đồ lịch sử»: sửa lỗi tách nền chân dung trên ảnh bìa «Chiến dịch».** Phản hồi: chân dung (tượng bán thân do Muse vẽ trên nền đen) bị nhòe, nền không tách sạch.

- **Nguyên nhân:** cách cũ lấy độ sáng của từng điểm ảnh làm độ trong suốt cho CẢ ảnh. Ảnh Muse vẽ có quầng sáng mờ sau đầu nên nền đen chỉ trong suốt một phần, để lại một tấm tối quanh nhân vật; ngược lại chỗ tối nằm trong nhân vật (tóc, râu, hốc mắt, bóng áo) cũng bị đục lủng nên mặt nhòe.
- **Cách mới:** chỉ bỏ vùng nền NỐI LIỀN với mép ảnh (nền đen kể cả quầng sáng mờ lan dần); gặp mép nhân vật (sáng vọt) thì dừng. Phần tối nằm bên trong nhân vật giữ nguyên. Sát mép nhân vật chuyển trong suốt mềm vài điểm ảnh, không để quầng đen. Ảnh có nền không tối thì giữ nguyên, không đoán.
- **Hạn chế:** phần nhân vật rất tối chạm sát nền đen (tóc đen, bóng áo cùng độ tối với nền) vẫn có thể bị coi là nền và mờ dần vào bản đồ.
- **Đã thử** trên chân dung mô phỏng (nền đen có quầng sáng nhẹ và mạnh, tóc/râu/mắt tối bên trong) và bằng Chrome thật; chưa thử trên tượng Muse thật của bạn. Muốn làm lại ảnh: «Tạo lại thumbnail» (dùng lại chân dung đã vẽ, không phải vẽ lại).

## Update 1.21.1

**«Bản đồ lịch sử»: dựng video không còn đứng im khi một cửa sổ vẽ bị treo.** Phản hồi: dựng «The Rise and Fall of the British Empire» (16 cửa sổ vẽ song song) đứng ở 6% mãi không chạy.

- **Nguyên nhân có thể:** khung phải ghi đúng thứ tự, nên chỉ cần MỘT cửa sổ vẽ bị treo hoặc bị hệ điều hành tắt (nhiều cửa sổ thì thiếu RAM) là mọi cửa sổ khác dừng chờ nó, mà app trước đây không có cách phát hiện.
- **Bộ canh mới:** 90 giây không có khung nào được ghi (240 giây lúc mới nạp bản đồ) hoặc một cửa sổ vẽ bị tắt → đóng hết cửa sổ, mở lại với MỘT NỬA số cửa sổ và vẽ tiếp từ khung đang dở (không vẽ lại từ đầu), tối đa 3 lần. Thanh tiến trình ghi «đã tự mở lại N lần».
- **Nếu chính ffmpeg không nhận thêm khung** (ổ đĩa đầy, phần mềm diệt virus chặn): báo lỗi rõ về ffmpeg thay vì đứng im, vì mở lại cửa sổ vẽ không giúp được.
- **Mẹo:** máy ít RAM thì chọn «Số cửa sổ vẽ» nhỏ hơn (4–8) trước khi dựng video dài; 16 cửa sổ mỗi cửa sổ ~1 GB RAM.
- **Chưa kiểm được trên máy bạn:** bộ canh đã thử bằng cửa sổ giả (treo, bị tắt, ffmpeg đứng) và vẽ thật bằng Chrome cho cùng một hình; nguyên nhân thật của lần đứng này cần xem log nếu còn lặp lại.

## Update 1.21.0

**«Bản đồ lịch sử»: Muse viết 10 tiêu đề YouTube hút nhấp như khi nhờ ChatGPT.** Phản hồi: tiêu đề do máy ghép / Muse đặt trong lúc dàn ý quá ngắn và sơ sài, không ai muốn nhấp; ChatGPT cho 10 tiêu đề dài, cụ thể, kèm nghĩa tiếng Việt và chỉ ra cái nên chọn.

- **Lượt «Viết 10 tiêu đề» riêng** (sau khi Muse soạn xong kịch bản, tự chạy; lỗi thì bỏ qua): Muse đọc đúng nội dung video (các giai đoạn, nước, phụ đề) rồi viết 10 tiêu đề dài 55–95 ký tự, mỗi cái một góc (từ con số 0 thành lớn nhất, quy mô trải dài, nhân vật chính, trỗi dậy, không ai cản nổi, đáng sợ nhất, bí quyết, cái giá phải trả, dấu vết ngày nay, câu hỏi gây tò mò), chỉ hứa điều có thật và đúng lịch sử.
- **Mỗi tiêu đề kèm nghĩa tiếng Việt và một câu «vì sao hút nhấp»**; thẻ «Đề xuất: hút view nhất» và «Chính xác lịch sử nhất» kèm đoạn giải thích khi nào chọn cái nào. Bấm «Sao chép» ở tiêu đề bạn chọn.
- **Video cũ (như Mongolia):** trong khung «Thông tin đăng YouTube» có nút «Muse viết 10 tiêu đề hút nhấp» (và «Viết lại 10 tiêu đề»); cần một tài khoản Muse rảnh.
- **Chưa kiểm được trên Muse thật:** độ hay của tiêu đề phụ thuộc Muse; đã kiểm lời nhắc, bộ đọc kết quả (tự hỏi lại nếu thiếu), giao diện và việc không làm hỏng luồng viết kịch bản.

## Update 1.20.2

**«Bản đồ lịch sử»: tiêu đề dài, cụ thể và mỗi video một kiểu, không còn «10 video như một».** Phản hồi: tiêu đề kiểu «How the Mongols Built the Largest Land Empire (Map Animation)» ngắn, chung chung và video nào cũng cùng khuôn; kênh lớn đặt dài và cụ thể hơn.

- **Tiêu đề YouTube Muse viết:** 60–95 ký tự, nêu đúng nhân vật / con số / bước ngoặt của chủ đề; mỗi video chọn MỘT khung câu khác nhau («X on the Map: How Did …?», «Why … So Fast», «From A to B: …», «N Years, M Wars: …», «The … Who …», «The Forgotten … That …»). Bỏ đuôi «(Map Animation)» (hashtag #MapAnimation đã lo).
- **Câu to trên ảnh bìa:** 8–14 từ (tối đa ~90 ký tự), cụ thể, ví dụ «HOW DID A TRIBE OF HORSE ARCHERS CONQUER HALF THE WORLD?». Chữ tự thu nhỏ để vừa 3 dòng.
- **Không lặp khuôn:** khi viết kịch bản mới, Muse được xem tiêu đề của các video đã làm và phải đặt khung câu khác.
- **Video cũ (chưa có câu to riêng):** lấy phụ đề cụ thể của video làm câu to thay cho câu chung «HOW X BECAME WHAT IT IS TODAY»; «Tiêu đề gợi ý khác» có thêm «X on the Map: …» và «The Rise and Fall of X…», tối đa 6 gợi ý, dài tới 100 ký tự, thứ tự xoay theo chủ đề.
- **Chưa kiểm được trên Muse thật:** tiêu đề do Muse viết tốt đến đâu phụ thuộc vào Muse; đã kiểm lời nhắc, các hàm dựng tiêu đề và ảnh bìa với câu to dài.

## Update 1.20.1

**«Bản đồ lịch sử»: kiểu thumbnail «Chiến dịch» áp dụng cho MỌI video quốc gia / đế chế / triều đại, không chỉ chiến tranh.** Phản hồi: video «How Mongolia Became What It Is Today» vẫn ra kiểu «1206 → 1279» cũ vì tiêu đề bị nhận là video quốc gia.

- **Bản đồ tối + mũi tên to + câu hỏi How/Why bằng tiếng Anh** cho chiến tranh, đế chế, triều đại và lịch sử quốc gia. Độc lập / cổ đại / khám phá giữ «Trước / Sau». Quốc gia hay triều đại quá nhỏ (lãnh thổ chính trải chưa tới ~600 km, mũi tên chỉ là hai nét chồng lên nhau) cũng tự rơi về «Trước / Sau».
- **Video làm bằng bản cũ (kịch bản chưa có `figure`):** tự đoán nhân vật chính từ chủ đề (Mongolia → Thành Cát Tư Hãn, Chiến tranh Trăm năm → Joan of Arc, La Mã → Caesar, Ottoman → Suleiman, Nga → Peter Đại đế… khoảng 35 chủ đề) rồi nhờ Muse vẽ chân dung. Chủ đề không có trong bảng, hoặc là hai cuộc thế chiến / chiến tranh hiện đại thì KHÔNG vẽ chân dung (thà không có còn hơn sai người). Kịch bản mới do Muse viết vẫn dùng đúng tên nhân vật Muse ghi.
- **Thông báo sau khi tạo thumbnail** ghi rõ ra kiểu nào («Chiến dịch» / «Đối đầu» / «Trước / Sau») và có chân dung ai hay không, hoặc vì sao chưa có.
- **Chưa kiểm được trên Muse thật:** đã chụp thử bằng Chrome thật với chân dung giả; việc Muse vẽ ra ai và tách nền đen có sạch không cần xem trên máy thật.

## Update 1.20.0

**1. «Bản đồ lịch sử»: thumbnail chiến tranh kiểu kênh bản đồ lớn.** Phản hồi: muốn thumbnail như Kingsmap (bản đồ có mũi tên to, nhân vật bên phải, câu hỏi to hai dòng) thay cho kiểu «Đối đầu / VS».

- **Kiểu «Chiến dịch»** cho video chiến tranh (và đế chế có nhân vật chính): bản đồ phóng vào nơi diễn ra, mũi tên trắng viền đen to từ nơi xuất phát tới các đích, CÂU HỎI to ở góc dưới trái (dòng đầu trắng, dòng cuối vàng, viền đen), chân dung nhân vật ghép bên phải với nền đen được cắt sạch và quầng sáng ấm. Chưa có chân dung thì bản đồ nằm giữa khung, không vẽ mặt hoạt hình thay cho nhân vật thật
- **Chân dung ĐÚNG nhân vật của chủ đề, do Muse vẽ:** Muse ghi thêm `figure` (ví dụ «Alexander the Great, king of Macedon») khi viết dàn ý; bấm «Tạo thumbnail 16:9» thì tool gửi MỘT việc tạo ảnh cho Muse (tượng bán thân đá cẩm thạch, nền đen thuần, không chữ), đợi tối đa 8 phút, lưu `portrait.*` cạnh video rồi mới ghép. Tạo lại thumbnail dùng lại chân dung cũ nếu tên nhân vật không đổi. Hàng đợi đang chạy hay Muse không vẽ được thì vẫn ra thumbnail (không chân dung) và báo rõ lý do
- **Câu hỏi kiểu tiêu đề tiếng Anh** («Why could no one defeat him?», «How did Russia get so big?»): Muse viết `headline` 5–9 từ viết hoa, bắt đầu bằng How / Why; thiếu thì lấy chính tiêu đề nếu đã là câu hỏi How / Why (bỏ ngoặc cuối), không thì ghép «How X …» từ chủ đề. Lời nhắc tiêu đề video vẫn đòi kiểu How / Why
- **Chưa kiểm được trên Muse thật.** Đã chụp thử bằng Chrome thật (bản đồ, mũi tên, câu hỏi, ghép chân dung giả); chân dung do Muse vẽ có đẹp và đúng người hay không phụ thuộc Muse. Chỉ áp dụng khi tạo thumbnail mới; kịch bản cũ chưa có `figure` thì ra thumbnail không chân dung

**2. «Hoạt hình hài vui».** Phản hồi: phim «Hoạt hình hài vui» chán, không thành câu chuyện, không có ý nghĩa, không troll ra trò như video mẫu (chuột + sâu xanh + quả táo vàng đi qua lửng, quạ, ếch, ngỗng, lợn rừng). Bản này sửa cách bảo Muse viết kịch bản để các chương nối thành MỘT câu chuyện có lý do.

- **Có «giải thưởng» xuyên suốt:** mọi phim cà khịa đều có một vật quý nhận ra ngay (quả táo vàng, hạt phát sáng…) xuất hiện cận cảnh từ cảnh 1; cả phim xoay quanh ai giữ được nó. Kiểu «Tự chọn» của Muse cũng nhận công thức này (trước đây chỉ nhận cái tên)
- **Mỗi con vật to có động cơ rõ:** hai cảnh đầu mỗi chương cho người xem THẤY nó muốn gì hoặc vừa làm gì xấu (giành giải thưởng, bắt nạt bạn nhỏ, cướp đồ ăn), nên chuột troll là trả đũa thông minh chứ không phải chọc phá vô cớ
- **Chương nối chương bằng đồ vật và manh mối:** mẹo thoát ở chương sau phải dùng món đồ thắng được ở chương trước (cọng lông quạ, lá sen…); cảnh cuối mỗi chương gợi con vật kế tiếp (bóng khổng lồ, mắt đỏ trong bụi). Hồ sơ cà khịa phải có ít nhất 3 mối gieo-gặt (chuỗi đồ vật), thiếu thì Muse bị đòi viết lại
- **Có «con lớn nhất» được gợi từ chương 1,** đáy lặng là lúc mất giải thưởng, gặt là lúc chuột gộp hết đồ vật cũ thành một mẹo lớn, kết thân thiện (chia giải thưởng, cưỡi con lớn nhất về phía hoàng hôn)
- **Cảnh nghịch ngu phải đẩy truyện đi:** mỗi cảnh vẫn là một trò khác nhau nhưng phải làm chương tiến thêm một bước (động cơ → kế → quả báo); cảnh không đổi ai thắng ai thì bị cắt
- **Chưa kiểm được trên Muse thật.** Bộ kiểm thử mới chỉ kiểm lời nhắc gửi đi và cách đọc trả lời; Muse viết hay đến đâu còn tùy nó. Chỉ có hiệu lực với phim mới (hồ sơ phim cũ đã lưu giữ nguyên)

## Update 1.19.1

Sửa lỗi phim hoạt hình hài vui: Muse báo «ảnh vẫn là lửng, ếch, quạ (cảnh 117) còn lệnh là ngỗng, lợn rừng, gấu (cảnh 118)» rồi không tạo được clip.

- **Cảnh «nối» mà cả dàn nhân vật khác cảnh trước thì tự thành cảnh «mới».** Trước đây cảnh 118 vẫn được đánh dấu nối với 117 nên tool đính kèm khung cuối cảnh 117 (nhân vật cũ) cho lời nhắc của nhân vật khác. Nay tool tạo ảnh mốc riêng cho cảnh đó (khung đầu lấy từ chính cảnh mới) rồi mới tạo clip. Cảnh còn chung ít nhất một nhân vật với cảnh trước vẫn nối như cũ.
- **Chưa kiểm được trên Muse thật.** Đã thử bằng bộ kiểm thử (47/47 qua) và một test mới cho đúng trường hợp này. Câu «tính năng tạo video chưa dùng được ở khu vực của tài khoản bạn» là giới hạn phía Muse theo tài khoản, tool không sửa được.

## Update 1.19.0

Phản hồi: video bản đồ của mình «chán» so với video bản đồ lịch sử làm nổ 2 triệu lượt xem. Bản này thêm kiểu hình thứ ba cho tab «Bản đồ lịch sử» làm theo cách của video mẫu đó.

- **Kiểu hình «Tài liệu tối»** (chọn ở ô «Kiểu hình», sửa lại được trong «Xem và sửa kịch bản»): biển đen, đất xám có địa hình nổi, các thế lực tô PHẲNG màu rực viền trắng mảnh ở đường biên, vùng tranh chấp / chiếm đóng gạch chéo hai màu, tên thế lực chữ trắng có huy hiệu lá cờ, địa danh là thẻ trắng chữ đen, ký hiệu tròn (vương miện thủ đô, kiếm chéo trận đánh, kim tự tháp, tháp, tàu), mũi tên đường hành quân, viên năm vàng ở đáy khung, đếm chương «3/12» và phụ đề sáng từng chữ. Không có hiệu ứng âm thanh kiểu hoạt hình.
- **Camera zoom sát nơi xảy ra sự kiện** (địa danh, tuyến đường) thay vì ôm cả đế chế; mỗi giai đoạn một khung khác. Cả khung phủ nhiều nước láng giềng, nên mỗi giai đoạn nhận tới 10 thế lực (kiểu khác vẫn tối đa 6).
- **Muse được dặn viết đúng kiểu này:** 4–9 thế lực mỗi giai đoạn, mỗi thế lực một màu khác hẳn, màu đầu tiên trong «colors» là màu tô, «hatch»: true cho vùng tranh chấp, 2–5 địa danh.
- **Nhãn tên thế lực đặt ở điểm xa bờ nhất** của phần thế lực nằm trong khung (tính một lần cho mỗi giai đoạn nên nhãn đứng yên theo bản đồ khi camera bay), tự né nhãn địa danh và vùng phụ đề.
- Địa hình là vân giả sinh bằng nhiễu (không phải dữ liệu độ cao thật). Ranh giới thế lực vẫn theo nước / tỉnh ngày nay như các kiểu khác. Chưa có ảnh chân dung hay ảnh minh họa chèn như video mẫu.
- Thêm test: lời nhắc Muse, 10 thế lực + camera bám địa danh, dựng không tiếng, khung hình thật bằng trình duyệt (`maphist-docu-smoke`), vẽ song song cho kết quả y hệt một cửa sổ.

## Update 1.18.0

Phản hồi: phim hoạt hình vẫn «chả hay», không bằng video mẫu — nhân vật chỉ đứng quanh một bãi cỏ, lặp một kiểu gag, không có pha nghịch ngu và không rượt đuổi qua nhiều nơi. Bản này bắt Muse làm đúng kiểu video mẫu và chuyển toàn bộ kịch bản sang TIẾNG ANH.

- **Kịch bản và lời nhắc hoàn toàn bằng tiếng Anh.** Lời nhắc gửi Muse, khuôn trả lời (TITLE, CAST, WORLD, STORY TYPE, DESIRE, FLAW, SYMBOL, MESSAGE, SETUPS AND PAYOFFS, GAGS, CHAPTERS; mỗi cảnh SCENE, JOIN, TYPE, CAST, FRAME, ACTION, END, SOUND, FX, POINT) và lời sửa lỗi đều bằng tiếng Anh; tiêu đề phim, tên chương, tên nhân vật cũng ra tiếng Anh (tên file phim và ghi chú tiếng Anh theo). Ô ý tưởng vẫn gõ tiếng Việt được: lời nhắc dặn Muse đọc hiểu rồi viết hết bằng tiếng Anh. Giao diện app, thông báo lỗi và ghi chú «Nhắc khi đăng» vẫn tiếng Việt. Bản nháp cũ và Muse lỡ trả lời tiếng Việt vẫn đọc được (trình đọc nhận cả hai khuôn).
- **Luật «nghịch ngu» như video mẫu:** mỗi cảnh là một pha ngố / tinh nghịch khác nhau hoặc phản ứng cường điệu với nó (chọc, trêu, thách, trượt vỏ chuối, bị bắn lên không…), không còn cảnh nhân vật đứng nhìn nhau. Lời nhắc clip thêm dòng «mischievous, over-the-top cartoon slapstick» cho kiểu cà khịa.
- **Ép đúng công thức rượt đuổi ở cấp chương:** tối thiểu 5 nhân vật (3 loài bị chọc trở lên, mỗi loài một số riêng) và ít nhất 5 địa điểm khác nhau (≥60% số chương); chương leo thang / đảo chiều / gặt phải có đủ cảnh CHASE (1/5 số cảnh) và cảnh GAG (1/4 số cảnh), không thì tool bắt Muse viết lại chương đó (ở lượt cuối chấp nhận để không mất cả phim). Chương ĐÁY lặng không bị công thức rượt đuổi kéo ngược.
- **Hết chữ số trên hình:** lời nhắc cảnh không còn mốc «0-3 s», Muse bị dặn không ghi số giây / số thứ tự trong FRAME, ACTION, END, và tool còn lọc nốt mốc giây còn sót («0-3s», «at 4s», «shot number 5») trước khi gửi clip / ảnh mốc; nhân vật gọi bằng loài («the duckling»), không bằng số.
- **Mặc định mới:** kiểu truyện «Cà khịa – rượt đuổi» và nhịp «Nhanh kiểu video viral» (120 cảnh 4 giây cho 8 phút). Vẫn đổi được trong hai ô; lựa chọn đã lưu được giữ nguyên.
- **Còn hạn chế (chưa thử với Muse thật, Windows hay Electron thật):** Muse có theo đúng các ràng buộc hay không còn tùy cách Muse viết (tool chỉ kiểm tra và bắt viết lại tối đa 2 lần); clip 4 giây dựa vào việc Muse nhận độ dài ngắn trong lời nhắc; không thể bảo đảm 100% mô hình video không vẽ chữ số; tiếng cười, hiệu ứng, nhạc vẫn là bản tổng hợp, chưa được nghe thử; nhịp nhanh gấp đôi số clip nên tạo lâu hơn.
- Test mới: lời nhắc không còn chữ tiếng Việt (trừ ý tưởng người dùng), đọc được khuôn tiếng Việt cũ, lọc mốc giây, kiểm tra nhân vật / địa điểm, luật CHASE / GAG kèm viết lại chương, mặc định mới của giao diện.

## Update 1.17.0

Phản hồi: phim hoạt hình trước đây chỉ là chuỗi gag rời, xem xong không có ý nghĩa. Bản này bắt Muse viết thành MỘT CÂU CHUYỆN có đầu có cuối, kể hoàn toàn bằng hình (không thuyết minh, không phụ đề), và thêm nhịp nhanh kiểu video viral.

- **Ô «Kiểu truyện»** (chỉ hiện ở thể loại hoạt hình): *Tự chọn*, *Cà khịa – rượt đuổi*, *Cảm động*, *Bài học*, *Hài + cú lật*. «Tự chọn» để Muse chọn một kiểu hợp ý tưởng (ưu tiên cà khịa – rượt đuổi).
- **Sườn truyện bắt buộc.** Hồ sơ phim phải có KHÁT VỌNG, ĐIỂM YẾU, VẬT BIỂU TƯỢNG (xuất hiện đầu, giữa, cuối phim), THÔNG ĐIỆP (chỉ để hình ảnh nói) và ít nhất 2–3 cặp GIEO–GẶT; thiếu thì tool bắt Muse viết lại phần thiếu. Mỗi chương có vai trò: MỞ, LEO THANG, ĐẢO CHIỀU, ĐÁY, GẶT, KẾT (Muse không ghi thì tool tự gán). Mỗi cảnh có thêm dòng «Ý» (cảnh này làm truyện tiến lên thế nào), được đưa vào lời nhắc các cảnh sau. Cảnh cuối phản chiếu cảnh mở phim nhưng đổi một chi tiết.
- **Chương ĐÁY là khoảnh khắc lặng:** không gag, không rượt đuổi; tool bỏ hết tiếng cười / vỗ tay khán giả ở chương này (chỉ giữ drip, sparkle, whoosh, plop, aww) và prompt hình / clip có không khí dịu; chương KẾT có ánh sáng ấm. Prompt hình / clip luôn nhắc lại hình dạng của vật biểu tượng để vật không đổi dáng giữa các cảnh.
- **«Cà khịa – rượt đuổi» theo công thức phim viral:** nhân vật chính nhỏ có một đặc điểm lạ và một bạn đồng hành biến hóa hài; mỗi chương một loài mới bị chọc → nổi giận (cận mặt) → rượt đuổi → mẹo thoát → quả báo cho kẻ đuổi; loài cuối là bạn, kết ấm. Mỗi loài bị chọc là một nhân vật phụ có ảnh riêng (tối đa 9 nhân vật).
- **Ô «Nhịp phim»:** *Thường* (mỗi cảnh 8 giây, phim 7–10 phút) hoặc *Nhanh kiểu video viral* (mỗi cảnh 4 giây, phim 8–10 phút = 120–150 cảnh, cắt liên tục, nhiều cận mặt, mỗi cảnh một ý). Nhịp nhanh có gấp đôi số clip nên tạo clip lâu hơn. Tool dựng đã co thời điểm hiệu ứng theo độ dài cảnh đã lên kịch bản.
- **Còn hạn chế (chưa thử với Muse thật, Windows hay Electron thật):** Muse có làm đúng sườn truyện hay không còn tùy cách Muse viết; clip 4 giây dựa vào việc Muse nhận độ dài ngắn trong lời nhắc (chưa kiểm chứng); tiếng cười, hiệu ứng, nhạc vẫn là bản tổng hợp, chưa được nghe thử.
- Test mới: sườn truyện, vai trò chương, chương ĐÁY, dòng Ý, nhịp nhanh 120 cảnh 4 giây (kịch bản, giao diện, vòng đời app).

## Update 1.16.1

- **«Hoạt hình hài vui»: ô ý tưởng có thể để TRỐNG.** Để trống thì Muse tự nghĩ ý tưởng, nhân vật và cốt truyện hài mới (lời nhắc gửi Muse nói rõ «không đưa ý tưởng, tự nghĩ»), phim lấy tên từ tiêu đề Muse nghĩ ra. Gõ ý tưởng vẫn được như cũ. Phim tài liệu động vật vẫn bắt buộc nhập tên con vật / chủ đề.
- Test: thêm kiểm tra ở `toon-plan.test.cjs`, một test vòng đời trong `main-lifecycle.test.cjs` và bước để trống trong `wild-tab-smoke.cjs`.

## Update 1.16.0

- **Thêm thể loại «Hoạt hình hài vui» vào tab «Động vật hoang dã».** Ô «Thể loại phim» ở đầu form: «Phim tài liệu động vật» (như cũ) hoặc «Hoạt hình hài vui». Gõ ý tưởng và nhân vật (ví dụ «Chú vịt vụng về và con ếch tinh nghịch tranh nhau cái bánh»), chọn 7, 8, 9 hoặc 10 phút (53–75 cảnh, mỗi cảnh 8 giây). Muse tự viết kịch bản phim hoạt hình 3D hài KHÔNG LỜI (hồ sơ nhân vật, các chương, mỗi cảnh một pha gây cười có «cú chốt» và cảnh phản ứng), tạo ảnh nhân vật và ảnh mốc, rồi các clip nối tiếp liền mạch bằng khung cuối của clip trước (tối đa 4 clip liền nhau rồi cắt sang ảnh mốc mới để nhân vật không đổi dáng). Phim lưu ở thư mục `HoatHinh/<mã phim>` (mã bắt đầu bằng `HH-`), dùng chung hàng đợi, nút Chạy / Dừng / Tạo tiếp / Viết tiếp và mục «Tác vụ» với tab Động vật.
- **Chỉ dành cho gói Vĩnh viễn.** Gói Năm, gói 30 ngày và bản dùng thử vẫn dùng «Phim tài liệu động vật» như cũ; chọn «Hoạt hình hài vui» sẽ thấy thông báo khóa và nút Nhập key. Máy chủ của app kiểm tra lại ở các bước làm phim mới, viết tiếp, chạy hàng đợi của phim hoạt hình và dựng phim (không chỉ ẩn nút).
- **Tự dựng có âm thanh, không cần giọng đọc, không cần Python.** Mỗi cảnh = clip + tiếng gốc của clip (tự cân về cùng độ to; ô «Tiếng gốc của clip» Tắt / Nhỏ / Vừa / To) + các điểm hiệu ứng theo giây mà Muse ghi trong kịch bản (28 thẻ: boing, bonk, slap, splash, plop, zap, whoosh, pop, ding, gulp, crunch, thud, squeak, sparkle, fail, slide, drip, poof, tada, rumble; tiếng nhân vật giggle, gasp, scream; khán giả laugh, crowd, applause, aww, whistle). Ô «Tiếng cười, vỗ tay của khán giả» Nhiều / Ít / Tắt: «Tắt» bỏ tiếng khán giả nhưng vẫn giữ hiệu ứng và tiếng nhân vật; đuôi tiếng cười được tràn sang cảnh sau cho tự nhiên; clip ngắn hơn 8 giây thì các điểm được co theo độ dài thật. Nhạc nền vui nhộn (marimba, bass gảy, mõ, lắc xúc xắc, nhịp lắc; 2 phút 17 giây lặp liền mạch) TỰ TỔNG HỢP bằng mã nên không có bản quyền bài hát nào; ô «Nhạc nền»: Tự động / Không nhạc / file nhạc của bạn, kèm âm lượng. Nhạc tự hạ xuống khi có tiếng và hiệu ứng, cuối cùng cả phim được cân về khoảng −16 LUFS và chống vỡ tiếng. Hình các cảnh nối không mã hóa lại; tiếng nối liền rồi mã hóa AAC một lần nên không lệch.
- **Muốn tiếng cười, vỗ tay, hiệu ứng thật hơn bản tổng hợp:** bỏ file của bạn (miễn phí bản quyền hoặc tự thu) vào thư mục `HoatHinh/<mã phim>/AmThanh` với tên đúng thẻ (`laugh.mp3`, `laugh-2.wav`, `applause.mp3`, `boing.wav`…; file có số thì xoay vòng) rồi bấm «Dựng lại phim». Tool tạo sẵn file `DOC-TOI.txt` trong thư mục đó, ghi danh sách thẻ.
- Đổi nhạc / mức tiếng cười rồi «Dựng lại phim» không cần làm lại clip. Khi đăng YouTube hãy bật «nội dung bị thay đổi hoặc tổng hợp»; file ghi chú trong thư mục phim nhắc điều này.
- **Còn hạn chế (chưa thử với Muse thật, Windows hay Electron thật):** giữ đúng nhân vật qua nhiều clip vẫn chỉ nhờ lời nhắc và ảnh nhân vật làm tham chiếu (Muse không bảo đảm); Muse có thể từ chối một số cảnh (tool tự viết lại nhẹ hơn và thử lại như các tab khác); tiếng cười / hiệu ứng / nhạc tổng hợp chỉ được kiểm tra bằng số đo và biểu đồ phổ, chưa ai nghe thử, nên nghe còn «máy».
- Sửa lỗi nhỏ đi kèm: tab Tác vụ ghi đúng nhãn «Hoạt hình hài vui» và thư mục `HoatHinh` cho phim thuộc thể loại này; nút «Mở thư mục» của phim hoạt hình mở đúng thư mục phim.
- Test mới: `toon-plan.test.cjs` (Muse giả viết cả phim 8 phút: 60 cảnh, hiệu ứng, chuỗi nối, hàng đợi, thử lại), `toon-audio.test.cjs` (28 thẻ âm thanh, mức tiếng cười, thư mục âm thanh riêng, nhạc, dựng thật bằng FFmpeg: hình và tiếng bằng nhau, đúng giây tiếng cười, tràn sang cảnh sau, tắt hết thì im, độ to, không vỡ tiếng, dừng giữa chừng), thêm một test vòng đời trong `main-lifecycle.test.cjs` và phần Hoạt hình trong `wild-tab-smoke.cjs`.

## Update 1.15.19

- **Chế độ «Cuộc sống» (một nhân vật, hai con đường) đổi sang cùng giao diện phẳng nghiêm túc như Khí tài.** Bỏ nhãn «kẹo» chuyển màu có quầng sáng, bỏ khung kính bóng, bỏ viền phát sáng; thay bằng nền than chì phẳng, viền mảnh, vạch màu của từng bên (hổ phách trái, xanh thép phải), chữ trắng. Dấu ✓ / ✗ cạnh nhãn là ô vuông viền xanh lá / đỏ.
  - **Thanh pin không còn số %.** Mỗi bên chỉ có tên chỉ số (nhỏ, in hoa), một thanh chia mười ô đầy dần theo mức (xanh lá từ 60 trở lên, vàng 35–59, đỏ dưới 35) và mũi tên ▲ / ▼ ở góc khi mức đang tăng / giảm. Thanh dài hết bề ngang ô nên mức cao thấp nhìn thấy ngay. Mức vẫn do Muse viết trong kịch bản; chỉ là không hiện con số.
  - **Font Inter** (đi kèm app) thay Baloo 2 tròn ở mọi chữ trên video: nhãn, huy hiệu mốc («23 / 66»), phụ đề, thẻ mở đầu, thẻ «Điều nên làm». Chữ Nhật, Hàn, Trung, Ả Rập, Thái, Hindi vẫn dùng font hệ thống; chữ Ả Rập, Thái, Hindi không giãn chữ để không bị rời nét.
  - **Thẻ mở đầu và thẻ kết** dùng chung khuôn với Khí tài: tấm phẳng, vạch hai màu ở mép trên, các ý có ô vuông màu, câu cuối trắng (không còn chữ chuyển màu).
  - **Ảnh bìa «Cuộc sống»** (4 kiểu) bỏ quầng sáng, bloom, viền sáng và số %: ô mức nhỏ ở kiểu «Đối đầu» / «Chéo» là mũi tên + thanh pin ngắn; kiểu «Điểm cuối» là mũi tên ▼ đỏ / ▲ xanh thật to (bằng nhau thì dấu «=») cùng thanh pin to; nhãn hai bên và huy hiệu VS cũng phẳng.
- Video đã dựng không tự đổi; chỉ video làm mới mới có giao diện này. Hình ảnh, giọng đọc, nhạc và âm thanh của chế độ Cuộc sống giữ nguyên.
- Test: `pair-hud-smoke` đổi các kiểm tra của chế độ Cuộc sống (thanh dài theo mức, đỏ / vàng / xanh, mức 100 đầy sát mép phải không chừa chỗ cho số, ảnh bìa «Điểm cuối» có mũi tên đúng bên, dấu ✓ ✗ đo ở viền ô vuông); hai chế độ cùng lớp nền.

## Update 1.15.18

- **«Khí tài đối đầu»: so sánh THÔNG SỐ THẬT, bỏ hẳn điểm %.** Mỗi mốc là một hạng mục (tốc độ tối đa, tầm bay, trần bay, giá…) và Muse phải viết **giá trị cụ thể của từng bên kèm đơn vị** (ví dụ «2.495 km/h» và «1.912 km/h», «Mach 1,6», «68 tấn»), cùng một đơn vị cho cả hai bên, và **bên hơn** (L / R / = / -; hạng mục càng nhỏ càng tốt như giá, khối lượng thì giá trị nhỏ hơn là bên hơn). Dàn ý đổi thành `số | HẠNG MỤC | tóm tắt | giá trị trái | giá trị phải | bên hơn`; thiếu giá trị hoặc bên hơn ở mốc giữa thì báo lỗi và Muse viết lại đúng chỗ đó. Mốc 1 là «năm trang bị / xuất xứ» (không so hơn kém); mốc cuối là tổng kết do **máy tự điền bằng số hạng mục mỗi bên hơn**.
  - Số liệu trong video lấy đúng từ dàn ý (bản chi tiết từng mốc chỉ viết lời, phụ đề và cảnh quay, nên lời đọc không thể lệch số với bảng). Lời đọc được dặn nói đúng các giá trị đó, không đổi con số.
  - Độ dài thanh so sánh tính từ chính con số trong ô giá trị (đọc được «2.470», «2,470», «2 470», «1,6», «1.800–2.200»); bên lớn hơn dài nhất, bên kia theo tỉ lệ; ô không có số (xuất xứ, năm) thì không vẽ thanh.
- **Giao diện khí tài vẽ lại, nghiêm túc hơn** (chế độ Cuộc sống giữ nguyên): bỏ quầng sáng, chuyển màu, viền trắng bên trong và nhãn «kẹo». Nền than chì phẳng, viền mảnh, vạch màu của từng bên (cam hổ phách bên trái, xanh thép bên phải).
  - **Bảng thông số hai bên:** tên hạng mục nhỏ in hoa, giá trị là số TO + đơn vị nhỏ, thanh so sánh mảnh dài ra trong 2 giây; bên hơn có viền màu của bên đó và dấu ▲, bên kia xám; ngang nhau thì dấu «=».
  - **Nhãn hai bên** là bảng tên chữ nhật; **thẻ mốc** chữ nhật viền trắng, bộ đếm «02 / 08», vạch tiến độ trắng phẳng; **phụ đề** là dải tối phẳng với hai ô vuông màu; **thẻ mở đầu** có vạch hai màu ở mép trên; **thẻ kết** có bảng tỉ số «3 – 2 hạng mục thắng» (bên nhiều hơn tô màu, bên ít hơn xám) rồi các dòng kết luận.
  - **Font Inter** (giấy phép OFL, nhúng sẵn, đủ chữ Việt, Latinh, Cyrillic, Hy Lạp) thay cho Baloo 2 tròn trịa ở chế độ khí tài; chữ Nhật, Hàn, Trung, Ả Rập, Thái, Hindi vẫn dùng font hệ thống. Chế độ Cuộc sống vẫn dùng Baloo 2.
- **Ảnh bìa khí tài** (4 kiểu) bỏ số % và quầng sáng: kiểu «Đối đầu» và «Chéo» có hai ô giá trị của hạng mục chênh nhau rõ nhất (bên hơn viền màu) và tên hạng mục ở giữa; kiểu «Điểm cuối» hiện **số hạng mục thắng** của hai bên thật to; vòng VS, khung và tiêu đề đều phẳng, không chuyển màu.
- **Âm thanh:** khí tài không còn tiếng «tụt pin»; thanh dài ra có vài tiếng tích nhẹ và bên hơn có «ding» lệch về đúng bên.
- Video khí tài đã dựng không tự đổi. Kịch bản cũ (chỉ có điểm 0–100) dựng lại sẽ hiện điểm như một con số kèm thanh, không có đơn vị; muốn có thông số thật thì tạo lại kịch bản.
- Test: `pair-gear` (đọc số / thanh / bên hơn, dàn ý thiếu giá trị, đếm hạng mục thắng, kịch bản cũ, âm thanh, chọn mốc làm ảnh bìa), `pair-hud-smoke` (bảng thông số bằng canvas thật: màu từng bên, bên hơn có viền, thanh chạy 24 khung, giá trị dài / Nga / Việt, thẻ kết có tỉ số, ảnh bìa cả 4 kiểu), `pair-render` (dựng thật khí tài bằng FFmpeg: hud nhận bảng thông số, không còn thanh pin). Chưa chạy thử với Muse thật và chưa xem trên Windows.

## Update 1.15.17

- **«Khí tài đối đầu»: mỗi nửa màn hình chỉ thấy xe của bên mình.** Trước đây ảnh nền (hình vuông có cả hai khí tài) hiện gần trọn ở CẢ HAI nửa nên nửa nào cũng thấy cả hai xe, có mốc nửa phải toàn xe của bên trái. Giờ khi dựng, nửa trái chỉ lấy 60% ngang phía trái của clip, nửa phải lấy 60% phía phải; thumbnail cũng vậy.
  - **Lời nhắc mới:** khung rộng, máy quay ĐỨNG YÊN (không zoom, không lia); khí tài trái nằm trọn 40% bên trái, khí tài phải 40% bên phải, 20% giữa để trống; mỗi khí tài chỉ xuất hiện một lần, không có xe cùng loại với bên kia ở bên đối diện hay ở nền.
  - **Đặc điểm nhận dạng:** Muse phải nêu 4–5 đặc điểm RIÊNG của từng khí tài (dáng tháp pháo, giáp, màu sơn…) và điều không được vẽ lẫn từ bên kia, để T-90M không còn giống Abrams sơn xanh. Muse vẫn có thể vẽ sai chi tiết; ảnh tham chiếu riêng cho từng bên chưa có.
- **HUD riêng cho khí tài** (chế độ Cuộc sống giữ nguyên): nhãn vát góc phẳng, màu cam hổ phách (trái) và xanh thép (phải) thay cho nhãn bóng kiểu kẹo; thanh điểm lấy màu từng bên thay vì xanh mint chung; bên dẫn điểm có số vàng và gạch vàng; bỏ mũi tên ▲▼ (trước đây so với mốc trước là hạng mục khác nên có lúc bên dẫn điểm hiện ▼ đỏ); bộ đếm mốc có nền tối để vạch chia giữa không cắt ngang chữ; phụ đề dùng chấm hình thoi.
- **Video đã dựng** không tự đổi. Dựng lại từ kịch bản đang có thì áp dụng ngay HUD mới và cách cắt hình, nhưng clip cũ được tạo theo bố cục cũ (xe có thể đứng sát giữa) nên có thể bị cắt lẹm hoặc còn lọt một phần xe bên kia; muốn đúng hẳn thì tạo lại kịch bản và clip.

## Update 1.15.16

- **«So sánh song song» có thêm chế độ «Khí tài đối đầu».** Màn hình chia đôi: mỗi mốc so sánh MỘT hạng mục (tốc độ, tầm bay, hỏa lực, giáp, tàng hình, giá…) giữa hai khí tài (máy bay, xe tăng, tàu, phòng không, UAV). Chọn ở ô «Chế độ video» đầu tab; chế độ «Cuộc sống» (nhân vật người que, hai con đường) vẫn như cũ.
  - **12 cặp gợi ý:** F-35/Su-57, F-22/J-20, Rafale/Typhoon, Abrams/T-90, Leopard 2A7/K2, TB2/Reaper, S-400/Patriot, Apache/Ka-52, Type 055/Burke, Virginia/Yasen, A-10/Su-25, B-2/B-21. Để trống chủ đề thì Muse tự chọn một cặp đáng so sánh; cũng gõ tay được cặp bất kỳ.
  - **Kịch bản & hình:** Muse viết theo thông tin công khai, mỗi mốc có điểm 0–100 cho từng bên (thanh điểm trên video thay cho thanh pin); ảnh nền là cả hai khí tài đứng cạnh nhau, hai clip là cảnh trình diễn (chạy chậm, bay, cơ động), KHÔNG có cảnh chiến sự hay người bị thương; ảnh thật, không dùng người que.
  - **Kết luận & đăng video:** phần chốt nêu mỗi bên mạnh ở đâu thay vì «ai thắng»; tiêu đề, mô tả, thẻ tag, thumbnail và chữ trên video đều theo kiểu khí tài.
  - **Điều kiện dùng:** cần key ĐÃ MUA (gói 30 ngày trở lên); bản dùng thử 24 giờ không dùng được. Chế độ «Cuộc sống» vẫn cần gói Năm hoặc Vĩnh viễn; người dùng gói 30 ngày vào tab thì chỉ thấy chế độ khí tài.
  - Điểm số chỉ là ước lượng minh họa từ thông tin công khai; nên đối chiếu thông số với nguồn chính thức trước khi đăng. Phần giao diện đã có bản tiếng Anh.

## Update 1.15.15

- **«Bản đồ lịch sử»: mỗi dạng chủ đề dựng video KHÁC NHAU, không còn một khuôn cho mọi chủ đề.** Trước đây chỉ thumbnail và lời dặn kịch bản khác nhau, còn video thì cùng một bản đồ hoạt hình, cùng camera, cùng bộ cảnh minh họa (xem «The Eighty Years' War» thấy rõ: khung hình ra cả thế giới vì thuộc địa, cảnh kim tự tháp/núi lửa, dân số đứng yên, mặt nhân vật đè lên thanh thời gian). Giờ mỗi dạng có camera, cảnh, bộ đếm và «không khí» bản đồ riêng:
  - **Chiến tranh:** camera bám chiến trường (các điểm giao tranh + tuyến hành quân), bỏ thuộc địa xa; bản đồ tối viền, biển xám xanh, khói và tàn lửa bay lên (nhiều hơn ở giai đoạn có trận đánh); không hiện dân số; chỉ dùng cảnh trận đánh / triều đình / chợ / hải chiến.
  - **Khám phá:** camera chạy theo từng hành trình (mỗi giai đoạn một khung); lưới kinh vĩ tuyến kiểu hải đồ và la bàn ở góc; tông giấy da; không hiện dân số; cảnh hải trình / cập bến / chợ.
  - **Đế chế:** camera đứng yên cả video, ôm phạm vi lớn nhất để THẤY lãnh thổ lớn lên rồi thu lại; viền tím hoàng gia và sóng lan từ kinh đô mỗi khi sang giai đoạn mới.
  - **Triều đại:** khung vàng hai lớp có mấu ở bốn góc, cánh hoa rơi; cảnh triều đình cho cải cách/lên ngôi.
  - **Cổ đại:** sắc cát nắng, ánh mặt trời ở góc, bụi bay; cảnh xây công trình / chợ / triều đình / thiên tai (bỏ tàu buồm); không zoom quá sát.
  - **Độc lập:** đầu video bản đồ xám, u ám (còn bị đô hộ), rực dần theo từng giai đoạn; giai đoạn cuối có tia sáng và pháo giấy màu cờ; camera đứng yên khi phạm vi vừa phải.
  - Dạng Nước vẫn như cũ.
  - **Mặt hai phe** (mọi dạng): đặt trong phần lãnh thổ đang nhìn thấy (kể cả khi trọng tâm nước đó ra ngoài màn hình), né thanh thời gian, năm, cuộn chữ và địa danh; thu nhỏ vừa lãnh thổ.
  - **Lời dặn gửi Muse** cho Đế chế / Triều đại / Cổ đại / Chiến tranh nói rõ cần viết gì để hợp cách dựng (ví dụ Đế chế: liệt kê ĐỦ mọi vùng giữ ở mỗi giai đoạn; Chiến tranh: chỉ vùng ở chiến trường).
- Video đã dựng không bị viết lại. Camera, hiệu ứng, vị trí mặt áp dụng ngay khi dựng lại video từ kịch bản đang có; phần gọt lãnh thổ chiến tranh, cảnh theo dạng và lời dặn mới cần tạo lại kịch bản (hoặc mở/lưu lại để chuẩn hóa).
- **Chưa kiểm được trên Windows, Electron và Muse thật.** Kiểm bằng kịch bản mẫu của 7 dạng và kịch bản giả «Eighty Years' War» trong Chromium trên máy chủ (đã xem khung hình từng dạng).
- Test: `maphist.test` thêm ca chiến tranh và ca «mỗi dạng dựng khác nhau» (camera đứng yên / bám hành trình, cảnh hợp dạng, dân số khám phá, lời dặn); `maphist-thumb-smoke` / smoke vẽ khung vẫn chạy cho cả 7 dạng.

## Update 1.15.14

- **«Bản đồ lịch sử»: thumbnail và kịch bản theo từng chủ đề, không còn một khuôn cho tất cả.** Mỗi video có «dạng chủ đề» (Lịch sử một nước, Đế chế, Triều đại, Chiến tranh, Khám phá, Văn minh cổ đại, Độc lập): lấy theo nhóm đã chọn, hoặc đoán từ chữ trong đề tài khi tự gõ («World War I», «Chiến tranh Việt Nam», «…Independence»). Kịch bản cũ không ghi dạng thì đoán từ tiêu đề.
  - **Thumbnail Chiến tranh** ra kiểu «Đối đầu»: bản đồ tối, nền lửa khói, phóng vào mặt trận (chỗ hai phe giáp nhau), hai nhân vật giận dữ nhìn nhau (xanh – đỏ), vụ nổ và chữ «VS» ở giữa, khoảng năm của cuộc chiến thật to, tên hai phe ở đáy.
  - **Thumbnail Độc lập** ra kiểu «Trước / Sau» riêng: bên trái xám, ủ rũ, bị đô hộ; bên phải sáng, rực rỡ khi giành độc lập.
  - Các dạng còn lại vẫn là «Trước / Sau» (giai đoạn đầu | giai đoạn cuối) như trước.
  - **Lời dặn kịch bản gửi Muse theo dạng**: Chiến tranh chỉ kể MỘT cuộc chiến (không kể cả trăm năm của cả quốc gia), mỗi phe là một thế lực màu tương phản, ưu tiên cảnh/điểm đánh dấu trận đánh; Độc lập có bên đô hộ và bên đấu tranh; Khám phá xoay quanh các hành trình/tuyến đường. Dạng Nước / Đế chế / Triều đại / Cổ đại giữ nguyên lời dặn cũ.
- **«So sánh song song»: không tạo video trùng chủ đề khi chạy tự động («🎲 Để Muse tự chọn»).** Trước đây app chỉ nhớ 12 video gần nhất còn trong danh sách và quên ngay khi bạn xóa tác vụ / dọn hàng đợi nên chủ đề cũ có thể lặp lại. Giờ có sổ chủ đề lâu dài (80 mục, không mất khi xóa tác vụ), mỗi lần viết kịch bản gửi Muse 30 chủ đề/tiêu đề MỚI nhất để tránh, và tiêu đề mới được so với cả sổ (trùng thì tự thêm ý riêng hoặc số). Thư mục/file mỗi video vẫn luôn riêng, không ghi đè.
- Test `tasks-smoke` chờ danh sách vẽ lại sau khi xóa (trước đây có lúc đếm quá sớm nên báo lỗi giả trên CI).
- Video đã dựng rồi không bị viết lại. Muốn có cấu trúc kể mới thì tạo lại kịch bản; còn thumbnail thì bấm «Tạo thumbnail 16:9» lại là ra kiểu mới.
- Test: `maphist.test` kiểm đoán dạng, lời dặn theo dạng, dạng đi từ dàn ý → kịch bản → dòng thời gian; `maphist-thumb-smoke` vẽ thumbnail thật cho cả 7 nhóm (JPEG hợp lệ, ≤ 1,9 MB), chiến tranh/độc lập phải khác kiểu «Trước / Sau» thường.

## Update 1.15.13

- **«Lưu thumbnail…» lưu theo tên video.** Ở tab «Bản đồ lịch sử», tên gợi ý khi lưu thumbnail là «thumbnail.jpg» chung chung (chỗ đổi tên chỉ khớp tên kiểu «thumbnail-1», còn file thật tên «thumbnail.jpg»). Giờ cả «Bản đồ lịch sử» và «So sánh song song» gợi ý «<tiêu đề video> - thumbnail.jpg», cùng tiêu đề với nút «Lưu video…» (ưu tiên tiêu đề đăng YouTube nếu có). Tab «Dọn nhà · Sinh tồn» vốn đã đặt tên theo video.
- Test: `main-lifecycle` kiểm tên gợi ý của hộp «Lưu thumbnail»; `maphist.test` kiểm nút lưu của Bản đồ dùng cùng cách đặt tên.
- Về đơ khi chạy hai tab nặng cùng lúc (Bản đồ vẽ 16 cửa sổ + hàng đợi Muse): chưa đổi code. Cách giảm đơ: chạy từng tab, và đặt «Số cửa sổ vẽ» về «Tự động».

## Update 1.15.12

- **Mục «Tác vụ» (đầu thanh bên trái): xem lại mọi video đã tạo, xong hay còn dở.** Mỗi video một dòng, ghi giờ tạo, tab nào, trạng thái («Hoàn thành · video đã dựng», «Đủ clip · chưa dựng video», «Dở · 130/132 clip, có cảnh lỗi», «Dở · kịch bản chưa viết xong»…) và thanh tiến độ. Việc dở xếp lên đầu. Có bộ lọc Tất cả / Chưa xong / Hoàn thành. Số bên cạnh tên mục chuyển màu cam khi còn việc chưa xong. Gom từ So sánh song song, Động vật hoang dã, Dọn nhà · Sinh tồn, Kể chuyện, Bản đồ lịch sử và hai hàng đợi Tạo video / Tạo ảnh. Dữ liệu lấy từ file trạng thái đã lưu nên mở lại app vẫn thấy.
- **Nút trên mỗi dòng:** «Tạo tiếp» / «Chạy» (việc dở), «Viết tiếp» (kịch bản chưa xong), «Xem video» (mở trình phát ngay trong app), «Lưu video…», «Mở thư mục», «Mở tab» (nhảy sang tab của video đó để dựng video, đổi tiêu đề, thumbnail…), «Xóa» (hộp xác nhận, mặc định giữ file; tick thì file vào Thùng rác). Mục này không vẽ thẻ cảnh nên nhẹ dù có hàng trăm cảnh.
- **Xóa được video ở tab «So sánh song song» và «Động vật hoang dã».** Trước đây hai tab này chưa có lệnh xóa video (chỉ «Xóa toàn bộ danh sách»), và thư mục SoSanh chưa nằm trong danh sách thư mục được chuyển vào Thùng rác.
- **Sửa nguyên nhân chính gây đơ khi có hàng trăm cảnh đã xong.** Mỗi thẻ cảnh đã xong tạo sẵn một trình phát video và nạp luôn thông tin video; với 264 thẻ clip (hai video 132 clip) Electron phải mở 264 video cùng lúc nên đứng, bấm sang tab khác không được. Giờ chỉ nạp video đang nằm gần vùng nhìn thấy (đệm 500 px), kéo đi xa thì nhả; video đang phát hoặc đã tua dở được giữ. Đứng ở mục «Tác vụ» hoặc tab khác thì mọi video của thẻ cảnh đều được nhả.
- Test mới: `tasks-smoke` (Chromium thật, IPC giả): danh sách, trạng thái từng loại, thứ tự, bộ lọc, các nút (Tạo tiếp, Mở thư mục, Xem video, Lưu video, Xóa, Mở tab), 136 thẻ video chỉ nạp ≤30 video (thử đảo ngược: nạp hết thì test báo lỗi 136/136), thẻ cảnh được gỡ khi sang mục Tác vụ.
- **Chưa kiểm được trên Windows, Electron và Muse thật.** Đo trong Chromium trên máy chủ; chưa đo được mức đơ thật trên máy bạn. Nếu vẫn đơ, mở Task Manager xem tiến trình nào tốn CPU/RAM (Muse Video Studio chính hay một cửa sổ Muse) rồi báo lại.

## Update 1.15.11

- **Giảm đơ khi có hàng trăm cảnh (So sánh song song 396 cảnh + Dọn nhà 119 + Bản đồ).** Mỗi lần một cảnh đổi trạng thái (vài lần mỗi giây khi chạy song song), app trước đây gửi nguyên bản chụp trạng thái (hàng MB) sang giao diện và giao diện vẽ lại TẤT CẢ các tab, kể cả tab đang ẩn; nên cửa sổ đơ, không bấm sang tab khác được. Giờ: app gom các lần báo (tối đa khoảng 4 lần mỗi giây, luôn gửi trạng thái mới nhất), tab đang ẩn chỉ vẽ lại tối đa 2 giây một lần (bấm sang tab là thấy ngay bản mới nhất), tab đang xem vẽ ngay như cũ.
- **Lưu file trạng thái nhẹ hơn.** Trước đây mỗi lần lưu sao chép cả cục dữ liệu rồi mới in đẹp thụt lề; giờ chuyển thẳng sang chuỗi JSON một lần, không thụt lề (file vẫn là JSON hợp lệ, app đọc như cũ).
- Test mới: `notify-gate.test` (gom loạt cập nhật thành một, luôn trạng thái mới nhất, gửi ngay sau khi yên); `pair-tab-smoke` kiểm tab ẩn chỉ vẽ thưa, bấm sang tab là thấy ngay (bỏ giới hạn thì test rớt). Hai bài `main-lifecycle` và `scene-flow-smoke` đặt `MUSE_NOTIFY_MS=0` để thấy mọi bước trung gian.
- **Chưa kiểm được trên Windows, Electron và Muse thật.** Mình đo trong Chromium trên máy chủ với ~515 cảnh giả: vẽ danh sách chỉ ~16 ms nên chưa chắc đây là toàn bộ nguyên nhân đơ trên máy bạn. Đây là chỗ nặng nhất mình tìm được trong mã (bản chụp trạng thái hàng MB gửi vài lần mỗi giây, vẽ lại cả tab ẩn). Nếu vẫn đơ, mở «Trình quản lý tác vụ» của Windows xem tiến trình nào ăn CPU (Muse Video Studio chính, GPU, hay ffmpeg đang dựng video) rồi báo mình.

## Update 1.15.10

- **Nhận ra thêm cách Muse từ chối: «Đây vẫn là prompt gốc, không phải bản đã chỉnh mình vừa gửi… chỉ đổi dòng ACTION… gửi lại kèm ảnh này».** Bản 1.15.9 chưa nhận ra câu này nên cảnh vẫn treo. Giờ nó được xử lý như «prompt vẫn như cũ»: tự gửi lại bản biến thể rồi mới báo lỗi và đổi tài khoản.
- **Biến thể sửa thẳng dòng ACTION.** Muse so sánh dòng ACTION, nên ghi chú `VARIATION n:` giờ nằm ở cuối chính dòng ACTION (prompt không có dòng ACTION thì vẫn thêm một dòng cuối như trước). Ghi chú cũ được thay, không chồng lên nhau.
- **Thẻ cảnh hiện nguyên văn câu Muse vừa nói** khi cảnh đang chờ clip («Đã thấy tin nhắn · chờ Muse phản hồi · Muse vừa nói: «…»»), kể cả khi đó không phải câu từ chối. Chỉ lấy câu ngắn nằm sau prompt của cảnh và chưa có clip theo sau. Chỉ hiện trên thẻ cảnh, không ghi vào file «Xuất thông tin lỗi chat».
- Test mới: thêm hai cách nói (tiếng Việt, tiếng Anh) và câu «Muse vừa nói» vào `muse-tracker-smoke` và `main-lifecycle`; `repeat-prompt.test` kiểm biến thể trên dòng ACTION.
- **Chưa kiểm được trên Windows, Electron và Muse thật.** Chưa biết Muse có chấp nhận biến thể ở dòng ACTION hay không. Muse còn nhắc «bản chỉnh sẵn ở tin nhắn ngay trên»: tool chưa đọc và dùng lại bản Muse tự viết, chỉ tự đổi dòng ACTION theo cách của nó.

## Update 1.15.9

- **Sửa lỗi cảnh treo mãi khi Muse từ chối bằng chữ.** Hai kiểu trả lời Muse đưa ra mà không có clip, và tool trước đây coi là «đang chờ video» nên đứng im vô hạn, không thử lại, không đổi tài khoản:
  - «Prompt này vẫn như cũ nên mình chưa tạo được. Bạn gửi bản đã chỉnh lại…» (cảnh đã gửi cùng prompt trước đó). Giờ tool nhận ra, tự gửi lại prompt có thêm MỘT dòng `VARIATION n:` (giữ nguyên cảnh, nhân vật, khung hình; chỉ khác chi tiết nhỏ), tối đa hai lần trong cùng chat. Vẫn bị từ chối thì cảnh báo lỗi «Muse chưa tạo clip vì prompt giống lần gửi trước», prompt giữ dòng biến thể mới và cảnh tránh tài khoản này để lần thử lại đi tài khoản khác.
  - «Clip mốc 46 bên trái vẫn chưa làm được từ khung hình này. Bạn gửi một khung hình đầu tiên khác… hoặc mình làm mốc khác trước». Giờ cảnh báo lỗi «Muse từ chối làm clip từ khung hình này»; Dọn nhà, Động vật hoang dã và So sánh song song xử lý như khi Muse chặn nội dung: tự viết prompt nhẹ hơn và thử lại ở tài khoản khác (tối đa 3 lần).
  - Chỉ coi là từ chối khi câu đó nằm SAU prompt của cảnh, ngắn, không có clip theo sau và thấy hai lần liên tiếp; câu từ chối của lượt trước, lời trong chính prompt hay câu trả lời bình thường («Done — another take…») không bị nhầm.
- Test mới: `repeat-prompt.test`, ba bài trong `main-lifecycle` (gửi lại biến thể rồi tải clip; vẫn bị từ chối thì dừng sau 3 lần gửi; từ chối khung hình), `muse-tracker-smoke` (tiếng Việt và tiếng Anh, câu bình thường, câu của lượt trước, từ chối rồi có clip).
- **Chưa kiểm được trên Windows, Electron và Muse thật.** Câu nhận diện lấy từ hai ảnh chụp bạn gửi (tiếng Việt) cộng vài cách nói tiếng Anh; nếu Muse đổi cách nói, tool vẫn chờ như cũ và «Xuất thông tin lỗi chat» ghi lại để bổ sung. Từ chối do khung hình thì tool chỉ đổi prompt và tài khoản; nếu khung hình đầu của mốc bị chặn thật thì cần tạo lại ảnh nền của mốc đó.

## Update 1.15.8

- **Sửa lỗi Muse đã làm xong clip nhưng tool không tải về (cảnh đứng ở «waiting»).** Khi trong chat Muse đã có sẵn một hay nhiều tin nhắn giống hệt prompt của cảnh (do bấm Tạo lại / Tiếp tục gửi lại prompt) và Muse dựng lại tin nhắn vừa gửi thành một phần tử mới, tool không biết bản nào là của cảnh đang chờ nên đứng ở «Muse đang dựng lại tin nhắn · chờ khôi phục đúng cảnh gốc» và bỏ qua clip. Giờ tool đếm số bản giống prompt lúc gửi: đúng một bản nhiều hơn thì bản mới nhất là bản vừa gửi, clip sau nó được nhận (kể cả khi Muse gửi lại đúng clip cũ). Nếu có từ hai bản mới trở lên thì vẫn dừng, không đoán. Phản hồi muộn của một bản cũ không bao giờ bị nhận nhầm.
- **«Xuất thông tin lỗi chat» ghi thêm trạng thái bộ theo dõi của từng cảnh** (đã gắn tin nhắn chưa, còn nối với trang không, dấu đánh dấu còn bao nhiêu, có bao nhiêu bản giống prompt lúc gửi, lý do từng clip bị từ chối): chỉ có số đếm, không có prompt hay đường dẫn.
- Test mới: bảy tình huống trong `muse-tracker-smoke` dựng theo đúng cấu trúc chat Muse trong file xuất lỗi (ảnh đính kèm trên bong bóng, clip trong khung riêng, video avatar ở cột bên); gỡ bản sửa thì test rớt. `submit-diagnostics-smoke` kiểm phần trạng thái bộ theo dõi.
- **Cảnh đang kẹt từ bản cũ:** cài bản này rồi bấm «Tạo lại ngay» (Muse sẽ làm một clip mới), hoặc dùng «Tải video lên» với clip đã có trong chat Muse. Bấm «Tiếp tục» trên cảnh kẹt chưa chắc nhận lại được clip vì chat đã có nhiều bản giống nhau.
- **Chưa kiểm được trên Windows, Electron và Muse thật.** Test dùng Chromium với cấu trúc chat dựng lại từ file xuất lỗi; cách Muse thật dựng lại tin nhắn là suy ra từ file đó, chưa quan sát trực tiếp.

## Update 1.15.7

- **Viết kịch bản dùng tài khoản Muse rảnh.** Tab So sánh song song, Động vật hoang dã và Kể chuyện (phân tích truyện, viết lời quảng cáo / mẹo) trước đây luôn dùng tài khoản 1 và báo «Dừng hàng đợi…» khi hàng đợi đang chạy. Giờ app chọn tài khoản Muse đang mở và rảnh; không có thì tự mở tài khoản đã đăng nhập sẵn (đã lưu phiên); chỉ khi mọi tài khoản đều bận mới báo và nói rõ cách xử lý. Tài khoản 1 không còn bị coi là bận chỉ vì có việc đang chạy ở tài khoản khác. Tab Bản đồ vẫn như bản 1.11.1 và cũng tự mở được tài khoản đã đăng nhập sẵn.
- **Dấu ✗ đỏ / ✓ xanh trong video So sánh song song.** Bên có điểm cuối cao hơn (chênh từ 5 điểm) được ✓ xanh, bên kia ✗ đỏ; dấu nằm cạnh nhãn hai bên suốt video. Chênh dưới 5 điểm thì không đánh dấu.
- **Thumbnail So sánh song song vẽ lại.** Kiểu «Đối đầu» giờ hai nửa sáng, đối xứng, có khung đỏ / xanh ôm từng nửa, dấu ✗ ✓ lớn ở hai góc, tiêu đề thu vào một dải mỏng dưới đáy (không còn chữ to che cảnh, không còn lớp tối làm mờ). Ba kiểu còn lại cũng có dấu ✗ ✓. Số % trên ảnh luôn cùng chiều với dấu.
- **Khung «Thông tin đăng YouTube» gọn hơn.** Bỏ ô hashtag riêng (hashtag đã nằm cuối mô tả); cả khung và từng phần Tiêu đề, Mô tả, Thẻ tag mở / đóng được, nhớ lựa chọn theo từng video. Tab Bản đồ cũng bỏ ô hashtag riêng và đóng / mở được cả khung.
- Test mới: `account-lease.test` (chọn tài khoản rảnh, trả tài khoản kể cả khi lỗi), `pair-verdict.test` (kết luận ✓ ✗, chọn mốc thumbnail cùng chiều), `pair-hud-smoke` (đo màu thật của dấu ở hai góc, lớp nền video), smoke hai tab (đóng / mở khung, không còn ô hashtag).
- **Chưa kiểm được trên Windows, Electron và Muse thật.** Ảnh xem thử dựng bằng Chromium với cảnh giả; việc tự mở tài khoản đã đăng nhập sẵn mới được kiểm bằng test, chưa thử với Muse thật.

## Update 1.15.6

- **Thumbnail «Trước / Sau» của tab Bản đồ: phóng bản đồ to thật sự.** Bản 1.15.5 gần như không khác bản cũ khi thế lực gồm nhiều tỉnh (vd Nhật chia 47 tỉnh): đảo xa của MỘT tỉnh (quần đảo Amami của Kagoshima, Ryukyu của Okinawa) vẫn kéo khung xuống tận 24°N nên nước chính nhỏ. Giờ khung gom vòng lớn của CẢ NHÓM tỉnh rồi mới lấy phần phủ 96% diện tích, và khung mỗi nửa ảnh tăng lên ~92% bề rộng / 72% chiều cao nửa ảnh; mặt nhân vật nhỏ lại thêm để không che bản đồ. Đo trên thumbnail Nhật 47 tỉnh: nước nửa phải phủ gấp ~1,5 lần bản 1.15.5.
- Test mới: `maphist.test` (hộp bao phần chính của cả nhóm 47 tỉnh, bỏ Amami / Ryukyu), `maphist-tab-smoke` (vẽ thật: cả thế lực một nước lẫn 47 tỉnh đều phủ > 1,4% ảnh và cao > 62% khung; bản 1.15.5 chỉ ~0,45% ở trường hợp 47 tỉnh nên test này bắt được).
- **Chưa kiểm được trên Windows, Electron và Muse thật.** Ảnh kiểm tra dựng bằng Chromium trên máy chủ, với kịch bản Nhật tự viết giống ảnh bạn gửi; kịch bản thật của bạn có thể chia vùng khác nên nước có thể to hơn hoặc nhỏ hơn một chút.

## Update 1.15.5

- **Tab «Bản đồ lịch sử»: chỉ còn MỘT kiểu thumbnail «Trước / Sau», bản đồ phóng to hẳn lên.** Đã xóa 4 kiểu cũ (đối đầu, nhân vật lớn bên trái / phải, hoảng loạn) và nút đổi kiểu: nút giờ là «Tạo thumbnail 16:9» rồi «Tạo lại thumbnail» (ghi đè tệp `thumbnail.jpg`). Trước đây khung zoom đo cả đảo xa nhỏ xíu (Nhật bị kéo ra tận Ogasawara) nên nước chính nhỏ và lệch, còn nửa trái bị lấy sai vùng khi thế lực xưa chưa có vùng. Giờ khung đo phần lãnh thổ CHÍNH (các vòng lớn phủ 96% diện tích), mỗi nửa ảnh phóng vừa khít khoảng 90% bề rộng / 68% chiều cao, mặt nhân vật nhỏ lại để không che bản đồ; chưa có thế lực xưa thì nửa trái hiện đúng vùng đất đó (đất trống) chứ không phải vùng khác. Ô «chữ TO trên thumbnail» trong màn hình sửa kịch bản không còn tác dụng với thumbnail (kiểu này dùng hai năm đầu / cuối).
- **Tab «Bản đồ lịch sử»: tiêu đề hút view hơn, 4 tiêu đề gợi ý, nhiều hashtag hơn.** Muse được dặn đặt tiêu đề 45–68 ký tự: từ khóa chính ở đầu + một yếu tố tò mò (How… / Evolution of… / số năm, số phút) + (Map Animation), trung thực, không giật gân sai sự thật. Mỗi video có thêm 4 tiêu đề gợi ý (kể cả video cũ): «Evolution of X: năm – năm (Map Animation)», «N Years of X in M Minutes», «The Entire History of X», «How X Became What It Is Today» (4 ngôn ngữ). Hashtag tăng từ 3 lên 14 (tên nước đứng đầu, rồi hashtag theo nước, từ khóa riêng của video, hashtag chung; YouTube bỏ qua TẤT CẢ nếu quá 15 nên dừng ở 14); thẻ tag thêm «history of X», «X map», «evolution of X»…
- **Tab «So sánh song song»: tiêu đề khung đúng / sai.** Lời nhắc dặn Muse đặt tiêu đề hút view, nói rõ cuộc so sánh ĐÚNG / SAI (nên / không nên), 45–68 ký tự, trung thực. Mỗi video có 4 tiêu đề gợi ý (làm / không làm · hai con đường · đúng / sai · cùng một khởi đầu) bằng đủ 15 ngôn ngữ, hashtag tăng lên 14 (hashtag của tiêu đề, #RightVsWrong / #DoAndDont theo ngôn ngữ, #Shorts nếu dọc, hashtag chung của loạt, từ khóa riêng), thẻ tag thêm khung đúng / sai. Video cũ tự lập lại gói đăng khi mở tab.
- Test mới: `maphist.test` (khung phần chính của nước, hashtag/tiêu đề gợi ý), `maphist-tab-smoke` (vẽ thật trên Chromium: nước hiện tại phủ to nửa phải ảnh; bản cũ chỉ ~0,3% ảnh, bản mới ~1,7%), `pair-plan.test` (hashtag ≤ 14 không trùng, tiêu đề gợi ý ≤ 70 ký tự ở 15 ngôn ngữ, lời nhắc tiêu đề).
- **Chưa kiểm được trên Windows, Electron và Muse thật.** Chất lượng tiêu đề Muse viết còn tùy Muse; 4 tiêu đề gợi ý là mẫu ghép từ tên nước, năm và thời lượng, bạn nên đọc lại trước khi đăng. Chưa có dấu ✗ / ✓ trên video so sánh.

## Update 1.15.4

- **Sửa lỗi «gửi đi gửi lại mà không tải video về».** Khi prompt đã từng được làm, Muse hỏi lại «Gửi lại clip vừa tạo» hay «Tạo một clip mới…». Không ai trả lời thì clip không bao giờ về; còn khi lượt chọn hiện thành một tin nhắn mới trong chat thì tool coi nó là «tin nhắn khác» và bỏ luôn clip phía sau. Giờ lượt chọn được nhận ra là một phần của cùng lượt, và tool tự bấm trả lời: cảnh chưa từng tạo chọn «Gửi lại clip vừa tạo» (lấy ngay clip Muse đã làm), cảnh đang «Tạo lại» chọn «Tạo một clip mới». Mỗi câu hỏi chỉ bấm một lần; chỉ bấm khi thấy ĐỦ hai lựa chọn trong cùng một khung, chưa có clip nào đứng sau. Không bấm được thì thẻ cảnh báo rõ «Muse đang hỏi… hãy bấm một lựa chọn» thay vì im lặng chờ.
- **Video «So sánh song song» luôn có giọng đọc.** Trước đây chưa cài giọng thì app vẫn dựng video và âm thầm bỏ phần đọc (video câm, chỉ còn phụ đề). Giờ không chọn giọng thì dùng giọng mặc định của ngôn ngữ video; chưa cài giọng thì báo «Chưa cài giọng Microsoft (miễn phí)…» chứ không dựng video câm.
- **Nhạc nền miễn bản quyền, tự động.** Tool tự tổng hợp nhạc nền bằng mã (không dùng bài hát hay file nhạc nào nên không dính bản quyền): 3 phong cách (ấm áp, trầm lắng, lo-fi nhẹ), lặp liền mạch, tự chọn theo mã video. Không cần chọn gì; muốn dùng nhạc riêng thì bấm «Dùng nhạc của bạn», bấm «Về nhạc tự động» để quay lại. Nhạc nhỏ hơn giọng đọc và hạ xuống mượt khi có lời (hạ chậm, nhả chậm, không bơm lên xuống theo từng câu).
- **Thanh âm lượng:** thêm thanh «Âm lượng giọng đọc» (50–150%); thanh «Âm lượng nhạc» hiện số %. Hai thanh áp dụng cả khi bấm «Dựng lại video».
- **Hiệu ứng âm thanh theo cảnh.** Ngoài tiếng vút/pop/tích tắc cũ, tool đọc mô tả cảnh của từng bên (trái / phải) và chèn tiếng hợp với việc đang xảy ra, đặt lệch về đúng bên: tiền → tiếng xu, cãi vã → tiếng sập, cửa → gõ cửa, điện thoại → chuông báo, vui mừng → chuông ngân, buồn / lo → âm trầm, đi nhanh → bước chân, làm việc → gõ phím, tiết kiệm → «ding». Mỗi bên tối đa 2 tiếng, cảnh không có gì rõ rệt thì không bịa tiếng.
- Test mới: `pair-music` (nhạc hợp lệ, không rè, lặp liền, ổn định), `pair-render` (hiệu ứng theo cảnh, âm lượng giọng đọc đo bằng ffmpeg thật, ducking), `muse-tracker-smoke` (trên Chromium thật: lượt chọn, nút lạ, nút đơn lẻ, tin nhắn khác vẫn chặn, tự bấm đúng một lần, clip gửi lại), `main-lifecycle` (tự trả lời câu hỏi của Muse; dựng video có giọng mặc định + nhạc tự tạo; không dựng video câm), `pair-tab-smoke` (hai thanh âm lượng).
- **Chưa kiểm được trên Windows, Electron và Muse thật.** Cách nhận ra câu hỏi của Muse dựa trên chữ trên hai nút («gửi lại clip», «tạo clip mới») và ảnh chụp bạn gửi; nếu Muse đổi chữ, tool không tự bấm nhưng vẫn nhận lượt bạn bấm tay và cảnh báo trên thẻ. Nhạc và hiệu ứng được kiểm bằng số đo (mức âm, liền mạch, trái/phải), chưa có người nghe thử: nếu nhạc nghe chưa vừa tai, kéo thanh âm lượng nhạc.

## Update 1.15.3

- **Tiêu đề đúng từng video.** Khi viết kịch bản, Muse được dặn đặt tiêu đề KHÁC mọi video đã làm (cả khi bạn tự gõ chủ đề) và nêu điều riêng của kịch bản đó, không chỉ lặp lại chủ đề. Nếu tiêu đề vẫn trùng một video đã có (không phân biệt hoa thường, dấu câu, dấu tiếng Việt), app tự thêm ý riêng lấy từ bài học của chính video («Tên chung: bài học»); hết cách mới đánh số (2), (3).
- **Đổi tiêu đề video đã làm:** ô «Tiêu đề video» trong mục «Thông tin đăng YouTube» giờ gõ sửa được (≤ 100 ký tự). Bấm «Lưu tiêu đề» để cập nhật kịch bản đã lưu, tên video, mô tả, `tieu-de-youtube.txt` và `ghi-chu-dang-video.txt`. «Sao chép tiêu đề» lấy đúng chữ đang gõ; chữ gõ dở và con trỏ được giữ khi danh sách tự cập nhật. Thẻ mở đầu in trong video chỉ đổi khi bấm «Dựng lại video» (dùng lại clip đã có, không gọi Muse); trước đó app nhắc video vẫn đang hiện tên cũ.
- Test mới: `pair-plan` (dặn tránh tiêu đề, `uniqueTitle`), `main-lifecycle` (đổi tiêu đề, kịch bản / gói đăng / file ghi chú, dựng lại in tên mới, khôi phục thẻ giữ tên mới), `pair-tab-smoke` (sửa, lưu, sao chép chữ đang gõ, gõ dở không mất khi vẽ lại).
- Chưa kiểm được trên Windows và Electron thật.

## Update 1.15.2

- **Video hoàn thành không còn «mất tích» khỏi tab «So sánh song song».** Mỗi video luôn có một thẻ: nếu thông tin video bị mất hoặc hỏng nhưng vẫn còn việc trong hàng đợi, kịch bản đã lưu và video dựng sẵn trong thư mục `SoSanh`, Muse tự khôi phục thẻ khi mở ứng dụng (và trước khi tạo thumbnail / dựng / lấy thông tin đăng), lấy lại đúng video dựng mới nhất và ảnh bìa. Danh sách vẽ từng bước riêng: một thẻ lỗi chỉ thành thẻ tối thiểu kèm lý do và nút «Tạo thumbnail 16:9», «Mở thư mục» thay vì làm trống cả danh sách.
- **Mục «Thông tin đăng YouTube» ngay trong thẻ video:** **tiêu đề, mô tả, hashtag, thẻ tag**, mỗi phần có nút sao chép (thẻ tag ≤ 450 ký tự, tiêu đề ≤ 100). Mô tả có bài học, câu kết, **chương theo giờ** (lấy từ mốc giờ thật của từng mốc trong video đã dựng; mở đầu đúng 0:00, các chương cách nhau ≥ 10 giây) và lời nhắc hình ảnh do AI tạo; video xếp dọc tự thêm #Shorts. Chữ cố định (chương, lời nhắc, hashtag, từ khóa) có sẵn cho cả 15 ngôn ngữ. Cả bốn phần cũng được ghi vào `tieu-de-youtube.txt` cạnh video.
- Lập hoàn toàn trên máy từ kịch bản đã lưu, không cần Muse và không cần mạng. Video dựng bằng bản cũ có sẵn tiêu đề / mô tả / hashtag / thẻ tag ngay; muốn có chương theo giờ thì bấm «Dựng lại video» một lần.
- Test mới: `pair-plan` (gói đăng: chương, độ dài, 15 ngôn ngữ, video cũ), `pair-render` (mốc giờ thật bằng FFmpeg), `main-lifecycle` (lưu gói đăng khi dựng, `tieu-de-youtube.txt`, khôi phục thẻ sau khi mất thông tin video) và `pair-tab-smoke` (ô tiêu đề / mô tả / hashtag / thẻ tag, nút sao chép với clipboard thật, thẻ tối thiểu khi dữ liệu lỗi).
- Chưa kiểm được trên Windows và Electron thật; nguyên nhân gốc khiến thẻ biến mất trên máy bạn chưa tái hiện được, nên bản này sửa theo hướng phòng thủ (khôi phục + không để một lỗi làm trống danh sách).

## Update 1.15.1

- **Tab «So sánh song song» có nút «Tạo thumbnail 16:9»** (ảnh bìa 1920×1080, JPEG ≤ 1,9 MB, đúng giới hạn YouTube): ghép khung hình thật của clip bên trái và clip bên phải rồi vẽ chữ RẤT TO bằng canvas. Làm được ngay khi mọi clip đã xong, **không cần chờ dựng video**; dùng cho cả video ngang và video dọc (Shorts), cả 15 ngôn ngữ.
- **4 kiểu, bấm «Tạo thumbnail khác» để đổi** (ảnh `thumbnail-1.jpg` … `thumbnail-4.jpg` nằm cạnh video): ① «Đối đầu» (hai nửa, tiêu đề lớn dưới, huy hiệu VS, mũi tên % của hai bên) ② «Điểm cuối» (số % pin của hai bên thật to, lấy ở mốc cuối) ③ «Tiêu đề to» (chữ khổng lồ chạy ngang hai nửa) ④ «Chéo» (đường chia nghiêng, VS ở giữa). Bên điểm thấp hơn hẳn được làm ảm đạm (bớt màu, sắc đỏ sẫm), bên cao hơn rực lên; thêm ánh sáng lan, viền sáng hai mép và chữ có viền đen dày.
- «Lưu thumbnail…» và «Mở thumbnail» nằm cạnh ảnh xem trước; tiêu đề dài được rút về vế đầu (trước dấu «:») cho gọn.
- Test mới: `pair-render` (chọn mốc theo kiểu, lấy khung hình thật bằng FFmpeg, ghi tệp, dọn tạm, báo lỗi), `pair-hud-smoke` (canvas thật: 4 kiểu, khung hình nhiễu nặng vẫn ≤ 1,9 MB, 8 ngôn ngữ, dữ liệu lạ, ảnh hỏng), `pair-hud-window`, `pair-tab-smoke` và luồng đầy đủ trong `main-lifecycle`.

## Update 1.15.0

- **Tab mới «So sánh song song»** (gói Năm / Vĩnh viễn): kiểu video chia đôi màn hình «cùng một nhân vật người que 3D, hai con đường» (ví dụ lớn lên trong tiếng la mắng và lớn lên được lắng nghe). Chọn chủ đề trong 14 gợi ý, tự gõ, hoặc **để trống để Muse tự chọn chủ đề**, chọn độ dài 8–10 phút (có 1 / 3 / 5 phút để chạy thử), rồi mọi bước sau tự chạy: Muse viết kịch bản (hồ sơ + từng phần ≤ 8 mốc, có thể «Viết tiếp» khi dừng giữa chừng), tạo **một ảnh nền chung cho mỗi mốc** rồi **hai clip 8 giây (trái và phải) cùng xuất phát từ ảnh đó** (video 9 phút = 66 ảnh + 132 clip), lồng tiếng, vẽ chữ, thanh pin % tụt dần và âm thanh rồi dựng thành MP4 (thư mục `SoSanh`, kèm ảnh bìa và file ghi chú đăng video).
- **Mặc định tiếng Anh, 15 ngôn ngữ**: Anh, Việt, Tây Ban Nha, Bồ Đào Nha, Pháp, Đức, Indonesia, Nga, Thổ Nhĩ Kỳ, Hindi, Ả Rập, Thái, Nhật, Hàn, Trung. Lời đọc, chữ trên video và giọng Microsoft (Edge TTS) đổi theo ngôn ngữ; chủ đề gợi ý có bản tiếng Anh và tiếng Việt.
- **Chữ, thanh pin và khung vẽ bằng canvas** (font Inter nhúng sẵn từ 1.15.19, các chữ ngoài Latin dùng font hệ thống): nhãn hai bên, thẻ mốc, phụ đề trượt vào, hai thanh pin chạy từ mức cũ sang mức mới (không hiện số %), thẻ mở đầu và thẻ bài học cuối video. Có hai khung hình: ngang 16:9 (trái | phải) và dọc 9:16 (trên / dưới) cho Shorts, TikTok, Reels.
- **Âm thanh**: giọng đọc, tiếng clip, nhạc nền tùy chọn (tự hạ khi có giọng) và hiệu ứng tự tạo (vút khi sang mốc, pop khi phụ đề hiện, tích tắc khi pin tụt, «bam» khi tụt mạnh, «ding» khi bên phải tăng).
- Clip bị Muse chặn được làm dịu lời lẽ và thử lại; clip dùng khung đầu sai ảnh nền bị tạo lại; dừng, tạo tiếp, tạo lại và dựng lại (đổi giọng / nhạc) dùng chung hàng đợi với các tab khác.
- Test mới: `pair-plan`, `pair-write`, `pair-render` (dựng thật bằng FFmpeg cả hai khung hình), `pair-hud-window`, `node test/pair-tab-smoke.cjs` (giao diện thật, IPC giả) và `node test/pair-hud-smoke.cjs` (canvas thật, nhiều ngôn ngữ). Chưa chạy thử với Muse thật, cửa sổ Electron ẩn và Windows thật: chất lượng chuyển động của clip Muse, font chữ ngoài Latin trên Windows và giọng Edge TTS cần kiểm thêm bằng một video thử ngắn (1 phút).

## Update 1.14.0

- **Thêm kiểu ảnh bìa thứ 5 «Hoảng loạn»** (bấm đổi ảnh để ra): chữ hook **hai màu phẳng** (dòng trên trắng, dòng dưới vàng, viền đen dày + viền xanh lơ, font tròn đậm Baloo 2 giấy phép OFL nhúng kèm app) ở góc trên trái, tự thêm «?!» ở cuối; **bản đồ** bên trái với thế lực chính nổi quầng sáng và **mỗi nước láng giềng một khuôn mặt lo sợ**; **nhân vật quả cầu rất to** bên phải mặt choáng, đổ mồ hôi, có vạch nhấn vàng. Việt Nam có sao vàng trên trán quả cầu.
- Tối đa 5 ảnh bìa mỗi video (tệp `thumbnail-5.jpg` là kiểu mới). Bốn kiểu cũ không đổi.

## Update 1.13.1

- **Ảnh bìa kiểu 4 «Trước / Sau» đẹp hơn, bản đồ NỔI lên:** thế lực ở hai bên đổi sang màu **rực** (xưa **xanh dương**, nay **đỏ**, không còn màu vàng xỉn), có **quầng sáng** và viền dày quanh lãnh thổ; bản đồ **to hơn** (xưa nhỏ thì phóng gần hơn để vẫn nhìn rõ).
- **Mặt nằm ngay trên bản đồ** (bỏ hai quả bóng ở góc dưới): bên trái bình thản, bên phải **choáng**; mặt đặt ở chỗ thoáng nhất của phần bản đồ nhìn thấy nên không bị tràn khỏi khung, kể cả với đế chế rất lớn.
- **Việt Nam có sao vàng** của quốc kỳ trên lãnh thổ đỏ (nhận ra qua tên thế lực: Vietnam / Việt Nam / Đại Việt / Đại Nam ở giai đoạn cuối).
- Ba kiểu ảnh bìa còn lại không đổi.

## Update 1.13.0

- **Mặt lãnh thổ to hơn, biểu cảm hơn** (video kiểu Hoạt hình sáng): mặt to hơn bản cũ (to theo cả vùng chứ không chỉ theo một tỉnh), có má hồng, và có thêm nét **choáng**: mắt tròn xoe, đồng tử nhỏ, lông mày dựng cao, há miệng, đổ mồ hôi và run nhẹ.
- **Biểu cảm đổi theo sự kiện:** thế lực **mất từ 20% vùng** so với giai đoạn trước thì mặt **choáng**; **mở rộng mạnh** (từ 1,3 lần trở lên) thì **cười lớn**; các trường hợp còn lại giữ tâm trạng mà kịch bản đã viết (tự hào, bình thản, giận, buồn, mệt). Kịch bản cũng có thể ghi mood «shock».
- Kiểu Atlas cổ không đổi (khung cờ ở góc dùng mặt buồn thay cho mặt choáng).

## Update 1.12.1

- **Chọn «Kiểu hình video» ngay khi tạo video:** form tạo video bản đồ có thêm ô **Kiểu hình video** (cạnh «Độ dài video» và «Ngôn ngữ video»): **Hoạt hình sáng** (mặc định, có hiệu ứng âm thanh, cảnh minh hoạ có người) hoặc **Atlas cổ** (giấy da, không hiệu ứng âm thanh). Trước đây ô này chỉ nằm trong cửa sổ sửa kịch bản. Lựa chọn được nhớ cho lần sau và vẫn đổi lại được trong cửa sổ sửa kịch bản. Ảnh mẫu ở các nhóm chủ đề chỉ để minh hoạ chủ đề, không đổi theo kiểu hình.

## Update 1.12.0

- **Thumbnail kiểu thứ 4 «Trước / Sau»:** bấm «Tạo thumbnail khác» ở video bản đồ đã dựng xong sẽ ra thêm một kiểu: màn hình chia đôi bằng **vết nứt tia sét**, bên trái là giai đoạn **đầu** (màu nhạt, nhân vật mỉm cười), bên phải là giai đoạn **cuối** (màu rực, nhân vật choáng ngợp đội vương miện), mỗi bên một **năm RẤT TO** (có BC/AD). Hai bên cùng tỉ lệ bản đồ nên thấy rõ lãnh thổ lớn lên. Kịch bản chỉ có một giai đoạn thì kiểu này bỏ qua. Ba kiểu cũ giữ nguyên.
- Quả cầu cờ có thêm hai nét mặt: mỉm cười và há miệng đổ mồ hôi (mặc định vẫn là mặt giận như cũ).

## Update 1.11.2

- **Sửa lỗi video đã tạo xong mà app không lưu, rồi dừng lặp đi lặp lại:** khi một cảnh được gửi lại, Muse có thể trả lời «tôi gửi lại đúng clip đó, không tạo lại». Clip đó có địa chỉ cũ nên app trước đây coi là video cũ và chờ mãi. Giờ app nhận clip Muse gửi lại nếu nó nằm trong tin trả lời mới, ngay dưới bản sao mới nhất của đúng prompt đó. Clip nằm phía trên (hàng cũ bị dựng lại) vẫn không bao giờ được nhận.

## Update 1.11.1

- **Viết kịch bản bản đồ không còn chờ tài khoản 1:** nếu tài khoản Muse 1 đang bận (hàng đợi đang chạy, đang phân tích truyện hay viết kịch bản khác), app tự dùng **một tài khoản Muse khác đang mở và rảnh** để viết. Hàng đợi còn việc chờ thì các tài khoản «Chạy song song» được giữ cho hàng đợi; tài khoản ngoài số đó, hoặc tài khoản đã hết việc, được dùng để viết. Dòng tiến độ ghi rõ tài khoản đang dùng. Muốn có thêm tài khoản rảnh: chọn «Phiên tài khoản» khác rồi bấm «Mở Muse / Đăng nhập».
- Nếu mọi tài khoản đang mở đều bận, app báo rõ thay vì chỉ bảo dừng hàng đợi.

## Update 1.11.0

- **Cảnh minh hoạ có người trong video bản đồ:** mỗi giai đoạn có thể bật ra một khung tranh hoạt hình vẽ tay (phong cách «Hoạt hình sáng») rồi thu lại: **tàu ra khơi, cập bến, trận đánh, vua và triều đình, chợ, xây dựng, núi lửa**. Nhân vật dễ thương, nhiều người, đồ vật, nhiều lớp nền, ánh sáng và máy quay trôi nhẹ; kèm chữ dán lớn («SET SAIL!», «CHARGE!»…) và tiếng động riêng.
- Muse tự viết trường `scene` và `shout` cho từng giai đoạn; nếu để trống, app tự chọn theo biểu tượng và điểm đánh dấu (kiếm → trận đánh, vương miện → triều đình, thuyền → tàu ra khơi…), không lặp liền kề. `scene: none` tắt cảnh cho giai đoạn đó.
- Bảng sửa kịch bản có thêm ô chọn **cảnh** và ô **câu hô** cho từng giai đoạn.
- **Ô «Số cửa sổ vẽ»** (Tự động, 1–6, 8, 10, 12, 16) ngay trong tab Bản đồ. Chế độ Tự động giờ vẽ nhiều cửa sổ hơn trên máy mạnh (khoảng một cửa sổ cho mỗi 2,5 luồng CPU, giới hạn theo RAM). Hình ra luôn giống hệt dù dùng bao nhiêu cửa sổ.

## Update 1.10.2

- **Dựng video bản đồ nhanh hơn:** app vẽ bằng **nhiều cửa sổ ẩn song song** (2–4 cửa sổ tùy số nhân CPU và dung lượng RAM; máy ít RAM vẫn dùng một cửa sổ như trước). Mỗi cửa sổ vẽ từng khối 24 khung liên tiếp, khung được xếp lại đúng thứ tự trước khi đưa vào FFmpeg, nên video ra giống hệt khi vẽ bằng một cửa sổ (đã kiểm tra: so khung từng pixel giữa 1, 2, 3 cửa sổ ở cả hai kiểu hình, và so hai video hoàn chỉnh).
- Dòng tiến độ giờ hiện **tốc độ vẽ (khung/giây)** và số cửa sổ đang vẽ.
- Muốn ép số cửa sổ thì chọn ô «Số cửa sổ vẽ» (từ 1.11.0) hoặc đặt biến môi trường `MUSE_RENDER_WORKERS` trước khi mở app.
- Kiểu «Atlas cổ» vẽ chậm hơn kiểu «Hoạt hình sáng» khoảng 2,3 lần; muốn nhanh nên dùng kiểu hoạt hình.
- Khóa bộ nhớ đệm đất liền dùng tọa độ máy quay chính xác (không làm tròn), để một khung luôn ra cùng một hình dù khung nào được vẽ trước nó.

## Update 1.10.1

- **Đổi màu số, màu chữ và phông chữ cho khác video mẫu:** số năm **hồng kẹo** (chuyển sắc) có vòng trắng và viền chàm; nhãn địa danh màu kem viền chàm; tên giai đoạn xanh chàm đậm trên cuộn giấy, dòng chú thích xanh xám; nút Subscribe vẫn đỏ.
- **Phông mới (giấy phép tự do SIL OFL, kèm sẵn trong app):** Erica One cho tiêu đề mở đầu và chữ dán «BOOM!», «LAND HO!»; Bricolage Grotesque Bold cho số năm, dân số, tên giai đoạn, nhãn; chú thích vẫn là Lora. Chữ Nga tự dùng Inter Black vì hai phông mới không có chữ Cyrillic.
- Màn mở đầu: tiêu đề thu nhỏ khi thoát (không mờ dần nữa nên không lộ lớp viền).

## Update 1.10.0

- **Video bản đồ kiểu «hoạt hình sáng»** (giống video mẫu): biển xanh phẳng có sóng bọt, đất xanh lá có quầng bọt quanh bờ, lãnh thổ tô đúng lá cờ viền đen dày; mỗi thế lực có **đôi mắt to** (chớp mắt, nhìn quanh, nét mặt theo tâm trạng: vui, giận, buồn, mệt, tự hào).
- **Giao diện mới:** số năm vàng rất to viền trắng (nảy khi đổi mốc), dân số ước tính có biểu tượng người, **thanh thời gian có huy hiệu** (thuyền, vương miện, kiếm chéo, sao, cờ, cuộn giấy, lâu đài, người, tên lửa; huy hiệu đã qua sáng vàng, chưa tới màu xám), **cuộn giấy** ở dưới ghi tên giai đoạn + một dòng chú thích kèm cờ. Biển ngả xám xanh ở giai đoạn có trận đánh.
- **Ký hiệu hoạt hình:** huy hiệu kiếm chéo (trận đánh), ghim đỏ (thủ đô), kim tự tháp (đền), pháo đài (thành), thuyền buồm có thủy thủ (đường biển, vạch trắng đứt), mũi tên đỏ (hành quân).
- **Hiệu ứng âm thanh tự tạo bằng mã** (không dính bản quyền): vút khi máy quay bay sang giai đoạn mới, lách tách khi số năm chạy, nổi khi lãnh thổ mọc, bốp khi mắt mở, **bùm** ở trận đánh, đing ở thủ đô, tiếng nước khi tàu đến, đồng xu ở huy hiệu mới, nhạc kết ở màn cuối. Trộn trên cùng, không bị nhạc nền hạ xuống.
- **Chữ dán** «BOOM!» (trận đánh) và «LAND HO!» (tàu đến) bật ra cạnh ký hiệu, theo ngôn ngữ video (Anh, Đức, Pháp, Nga).
- **Màn mở đầu:** tiêu đề chữ dày viền đen bật ra trên bản đồ + dòng phụ trên cuộn giấy. **Màn kết:** cuộn giấy «Which era is your favourite?» (đủ 4 ngôn ngữ) có mũi tên nhấp nhô và nút **Subscribe** đỏ.
- Màn hình sửa kịch bản có ô **Kiểu hình video**: Hoạt hình sáng (mặc định, có hiệu ứng âm thanh) hoặc Atlas cổ (giấy da như trước, không hiệu ứng). Kịch bản cũ dựng lại sẽ dùng kiểu hoạt hình.
- Chưa có trong bản này: các **cảnh hoạt hình có nhân vật người** (thuyền chèo, đánh trận, vua và triều thần…); sẽ làm ở bản sau.

## Update 1.9.19

- **Thumbnail làm lại theo kiểu các kênh bản đồ ăn view:** bản đồ phóng to vào vùng chính, màu rực, vầng sáng và tia sáng; **vài từ rất to** (2–4 từ viết hoa, viền đen, ví dụ «MONGOL EMPIRE») thay vì cả tiêu đề; nhân vật là **quả cầu cờ mặt giận dữ** đội mũ sắt (giai đoạn có trận đánh) hoặc vương miện. Bấm «Tạo thumbnail khác» để đổi giữa 3 kiểu: **đối đầu** (hai thế lực hai bên, vụ nổ ở giữa; chỉ có một thế lực thì nhân vật đứng giữa), **nhân vật lớn bên trái**, **nhân vật lớn bên phải**; mỗi kiểu lấy một giai đoạn nhiều lãnh thổ và địa danh nhất.
- **Chữ to trên thumbnail do Muse nghĩ ra theo bài** (trường mới «hook» trong kịch bản, đúng ngôn ngữ video, 2–4 từ). Muốn đổi, bấm «Xem và sửa kịch bản», sửa ô «Chữ TO trên thumbnail» rồi tạo lại thumbnail. Kịch bản cũ chưa có thì lấy phần đầu tiêu đề (bỏ «The», «Der», «Le»…). Chữ dùng font Inter Black (giấy phép OFL, kèm trong ứng dụng), có đủ dấu tiếng Đức, Pháp và chữ Nga.
- **Ô «Tiêu đề đăng YouTube» luôn là tiêu đề thật của bài:** video dựng bằng bản cũ từng hiện tên dự án (ví dụ «The Aztec Empire») thay vì tiêu đề trong video. Giờ máy tự lập tiêu đề, mô tả và thẻ từ kịch bản đã lưu (chương có giờ thật thì bấm «Dựng lại»). Tiêu đề dài hơn 70 ký tự thì có nhắc rút gọn, và tiêu đề trên video luôn khớp tiêu đề đăng.
- **Xóa được video cũ khi đang dựng video mới:** nút «Xóa» không còn bị khóa (chỉ video đang chạy phải bấm «Dừng» trước).

## Update 1.9.18

- **Làm video bản đồ bằng tiếng Đức, Pháp, Nga (ngoài tiếng Anh):** ở tab «Bản đồ lịch sử» có ô mới **«Ngôn ngữ video»**: English (tiếng Anh), Deutsch (tiếng Đức), Français (tiếng Pháp), Русский (tiếng Nga). Mỗi video một ngôn ngữ. Ngôn ngữ chọn xong quyết định: Muse viết tiêu đề, tên giai đoạn, chữ trên thẻ, lời đọc và tên các thế lực bằng ngôn ngữ đó; giọng đọc (danh sách giọng và giọng mặc định đổi theo ngôn ngữ; nhớ giọng riêng cho từng ngôn ngữ); các chữ cố định trên video («Cảm ơn đã xem», trước/sau Công nguyên, «triệu người»); và gói đăng YouTube (tiêu đề, mô tả có chương, thẻ, hashtag) cũng viết bằng ngôn ngữ đó.
- Tên nước/tỉnh dùng để tô bản đồ vẫn là tiếng Anh (để khớp dữ liệu bản đồ), nhưng không hiện lên video.
- Nên mỗi ngôn ngữ một kênh YouTube riêng để thuật toán đề xuất đúng khán giả. Video cũ không đổi: vẫn là tiếng Anh. Giọng Đức/Pháp/Nga dùng bộ giọng Microsoft miễn phí đã cài ở mục Giọng thuyết minh; nếu chưa thấy giọng, bấm «Cài lại giọng miễn phí».

## Update 1.9.17

- **Sửa chữ tràn khung hình trong video:** tiêu đề ở phần mở đầu quá dài (ví dụ «The Aztec Empire: From a Lake Island to the Fall of Tenochtitlan — and the Mexico It Became») từng bị cắt ở hai mép màn hình. Giờ tiêu đề tự xuống dòng (tối đa 3 dòng, ưu tiên ngắt sau dấu hai chấm hoặc gạch ngang) và chọn cỡ chữ lớn nhất còn vừa khung; phụ đề thu nhỏ khi quá dài; la bàn nhích lên khi tiêu đề có 3 dòng.
- **Dải tên giai đoạn (góc trên bên trái)** không còn bị cắt đầu: tên dài thì dải dài ra (tối đa 860 px) rồi thu nhỏ chữ cho vừa.
- Video đã dựng bằng bản cũ: mở lại và bấm «Dựng lại» để có chữ không bị cắt (kịch bản được giữ nguyên). Muốn tiêu đề trên video khớp tiêu đề YouTube, bấm «Xem và sửa kịch bản» và sửa tiêu đề trước khi dựng lại.

## Update 1.9.16

- **Tiêu đề đăng YouTube ngay dưới video đã dựng xong:** hộp «Tiêu đề đăng YouTube (đúng như trên video)» có nút «Sao chép tiêu đề». Mục «Mô tả (có chương) và thẻ» có sẵn mô tả tiếng Anh với CHƯƠNG theo mốc giờ thật của từng giai đoạn (bắt đầu 0:00, mỗi chương từ 10 giây, đúng chuẩn YouTube), dòng nhắc bản đồ chỉ xấp xỉ, hashtag, và thẻ; mỗi phần có nút sao chép riêng.
- **File `tieu-de-youtube.txt`** cũng được ghi sẵn cạnh video (TITLE, DESCRIPTION, TAGS) để mở lúc nào cũng được. «Lưu video…» đặt tên file mặc định theo chính tiêu đề.
- Muse được dặn đặt tiêu đề hấp dẫn, tiếng Anh, tối đa 60 ký tự, có tên chủ đề (ví dụ «The Mongol Empire: From Steppe to Superpower»). Tiêu đề này cũng là chữ trên video và trên thumbnail.
- Video dựng bằng bản cũ chưa có mô tả và chương: bấm «Dựng lại» để có đủ.

## Update 1.9.15

- **Chủ đề chọn theo NHÓM, mỗi nhóm có khung video mẫu thật:** 7 nhóm: Lịch sử một nước, Đế chế, Triều đại, Chiến tranh, Khám phá và thương mại, Văn minh cổ đại, Độc lập và cách mạng. Mỗi thẻ là một khung hình lấy từ chính bộ vẽ video (bản đồ, cờ, đồng hồ năm, lời chú), nên bạn thấy trước video của nhóm đó trông thế nào. Bấm một thẻ rồi bấm nút tạo: Muse tự chọn một đề tài hay trong nhóm (tránh những đề tài đã làm). Bấm lại thẻ để bỏ chọn.
- **Vẫn gõ được đề tài riêng:** ô «Đề tài cụ thể» không bắt buộc; bên dưới hiện các đề tài gợi ý của nhóm đang chọn (bấm để điền), và ô gõ vẫn xổ danh sách tất cả đề tài. Chọn đề tài của nhóm khác thì đề tài cũ tự bỏ để khỏi nhầm.
- **Nút «Lưu thumbnail…»** cạnh «Lưu video…»: chọn nơi lưu ảnh bìa 16:9 (JPG) như khi lưu video; «Mở thumbnail» vẫn mở thư mục chứa ảnh.
- **Vẽ tới đâu hiện tới đó:** khi đang dựng video, ô tiến độ hiện luôn khung hình bản đồ vừa vẽ xong (làm mới khoảng nửa giây video một lần), nên bạn thấy video thành hình thay vì chỉ thấy thanh phần trăm. Khung xem trước nằm trong thư mục tạm và tự xóa khi dựng xong.
- Thay 32 hình bản đồ theo từng đề tài của bản 1.9.14 (bị nhầm với «cả thế giới»).
- Tạo lại hình mẫu nhóm: `node tools/make-category-samples.cjs` (đọc `tools/maphist-categories.json`, ghi `src/assets/maphist/categories/`).

## Update 1.9.14

- **Nút «Tạo thumbnail 16:9» khi video bản đồ đã dựng xong:** tạo ảnh bìa YouTube 1920×1080 (JPEG dưới 2 MB) từ đúng bản đồ của video: giai đoạn nhiều lãnh thổ nhất, tiêu đề lớn bên trái, khoảng năm, phụ đề vàng. Bấm lại để đổi sang ảnh khác (tối đa 3 ảnh, lưu `thumbnail-1.jpg`…`thumbnail-3.jpg` trong thư mục `BanDo/<tên>`). Có hình xem trước ngay trong thẻ video và nút «Mở thumbnail».
- **Danh sách chủ đề có hình mẫu cạnh bên:** 32 chủ đề, mỗi chủ đề một hình bản đồ riêng (vùng nhìn, địa danh và đường đi khác nhau), vẽ sẵn bằng chính bộ vẽ của video. Bấm thẻ để chọn; thẻ «🎲 Muse tự chọn» (hoặc để trống) cho Muse tự chọn chủ đề.
- Tạo lại hình mẫu: `node tools/make-topic-thumbs.cjs` (đọc `tools/maphist-topics.json`).

## Update 1.9.13

- **Tab «Bản đồ lịch sử» gọn hơn, gần như tự động:**
  - **Độ dài chỉ còn 3 mức: 6, 8 hoặc 15 phút** (mặc định 8). Video 15 phút có khoảng 56 giai đoạn; dựng trên máy lâu hơn tương ứng (hộp gợi ý ghi thời gian ước tính).
  - **Chủ đề chọn sẵn:** danh sách hơn 30 chủ đề ghi sẵn ngay dưới ô chủ đề (bấm là chọn; bấm vào ô cũng xổ danh sách). Muốn gõ tay vẫn được.
  - **Để trống chủ đề (hoặc bấm «🎲 Muse tự chọn») thì Muse tự chọn một chủ đề hay**, tránh các chủ đề bạn đã làm; tên video lấy từ dàn ý Muse lập.
  - Giọng đọc, tốc độ, nhạc nền và «nước làm trung tâm» đã chọn sẵn và gom vào mục thu gọn; chỉ tự mở ra khi chưa cài giọng.

## Update 1.9.12

- **Tab mới «Bản đồ lịch sử» (gói Năm hoặc Vĩnh viễn):** chỉ gõ chủ đề (ví dụ `History of Vietnam`, `The Mongol Empire`), bấm một nút. Muse soạn kịch bản tiếng Anh theo từng giai đoạn (lời đọc, chữ trên thẻ, năm, dân số, thế lực, địa danh), tool vẽ bản đồ động, đọc lời, ghép nhạc và xuất MP4 1920×1080 dài tới khoảng 8 phút. Lời đọc và chữ luôn bằng tiếng Anh (làm cho khán giả nước ngoài).
  - **Phong cách riêng «Atlas sống»:** giấy da mịn và biển xanh, mỗi thế lực nổi khối như mô hình, đồng hồ năm bằng đồng lăn số, lá cờ cắm xuống bản đồ **có mặt và đổi nét mặt theo tâm trạng**, địa cầu nhỏ chỉ vùng đang xem, thẻ lời đọc tô sáng từng từ, la bàn mở và đóng video. Không sao chép kênh nào.
  - **Xem và sửa kịch bản trước khi dựng:** sửa lời đọc, năm, dân số, tên thế lực, vùng; chỗ nào không tìm thấy trên bản đồ được báo rõ; nút «Xem thử hình» vẽ ngay một khung thật của giai đoạn đó.
  - Bỏ tick «Tự động làm hết» để dừng ở kịch bản. Soạn dở thì bấm «Viết tiếp», phần đã soạn được giữ lại.
  - Giọng Microsoft tiếng Anh (mặc định Guy), tốc độ đọc, nhạc nền và âm lượng nhạc (nhạc tự hạ khi có giọng).
  - Dữ liệu bản đồ hiện đại (Natural Earth, phạm vi công cộng) nên ranh giới đế chế xưa chỉ xấp xỉ. Hãy đọc kịch bản để chắc sự kiện, năm tháng đúng trước khi đăng, và bật mục «nội dung bị thay đổi hoặc tổng hợp» trên YouTube.
  - File nằm trong `BanDo/<tên>` (kịch bản, lời đọc, video). Xóa một video bản đồ có hộp hỏi có xóa luôn file hay không; file đi vào **Thùng rác**.

## Update 1.9.11

- **Ảnh tham chiếu giữ nguyên người và quần áo trong ảnh.** Trước đây khi bạn chọn ảnh có người nhưng để «Nữ» / «Nam» mặc định, prompt vẫn ghi sẵn trang phục mặc định (áo khoác xanh lá, mũ len xám, quần túi hộp…) cả ở bước nhờ Muse sửa ảnh lẫn trong từng clip, nên Muse thay quần áo trong ảnh của bạn. Giờ khi có ảnh, người trong ảnh được ưu tiên (mặt, tóc, dáng và đúng bộ quần áo, mũ, găng tay): mô tả mặc định chỉ dùng khi ảnh không có người nào. Bạn tự gõ mô tả người thì app nghe theo mô tả của bạn; chọn «Giống người trong ảnh» thì như cũ.
- Dòng PERSON trong mỗi clip nhấn mạnh trang phục không đổi, không thêm / bớt / đổi món nào.
- Câu tả mồ hôi không còn nhắc «áo thấm mồ hôi» (chỉ mồ hôi ở mặt, cổ, tay) để không làm áo của người trong ảnh bị đổi màu hay ướt.
- Video đã tạo bằng bản cũ vẫn dùng prompt cũ: hãy tạo video mới (hoặc «Thử TK khác» cho ảnh mốc) sau khi cập nhật.

## Update 1.9.10

- **Tab Kể chuyện có danh sách «Truyện đã tạo»: mỗi câu chuyện là MỘT dòng** (không phải từng thẻ cảnh trong hàng đợi), hiện tên truyện, số cảnh xong, trạng thái (đang tạo / đang dừng / đã xuất MP4 / ghép chưa xong) và các nút:
  - **Hoàn thành video**: khi clip đã xong hết mà chưa ghép được video (lỗi giọng đọc, mất mạng, tắt app giữa chừng) thì bấm là ghép lại đúng truyện của dòng đó. Clip không phải tạo lại.
  - **Mở video** (hoặc **Mở thư mục** nếu chưa có video).
  - **Xóa**: hộp hỏi có xóa luôn file đã tự lưu về máy (thư mục `KeChuyen/<truyện>`: clip, ảnh, video ghép) hay không. File được chuyển vào **Thùng rác** (khôi phục được), không bao giờ xóa vĩnh viễn; bản bạn đã «Lưu video…» ra nơi khác không bị đụng. Tab Kể chuyện tick sẵn như trước đây.
  - Truyện đã xuất MP4 vẫn nằm trong danh sách dù hàng đợi đã dọn; bản ghi tự mất nếu bạn tự xóa file video ngoài app.
- **Ghép lại không phải đọc lại cả truyện**: giọng đã đọc xong (Microsoft / VieNeu) được nhớ theo nội dung, nên khi xuất lại sau lỗi chỉ cảnh lỗi bị đọc lại.
- **Nút «Hoàn thành video» cũng nằm ngay trên thanh báo «Ghép video chưa xong»**, kèm dòng «Clip còn nguyên, không phải tạo lại».
- **Mọi tab có tùy chọn «xóa luôn file đã tự lưu»** (chuyển vào Thùng rác): xóa một tác vụ ở tab Video / Ảnh, «Xóa toàn bộ danh sách» ở mọi tab, và «Xóa» video ở tab Dọn nhà. Mặc định KHÔNG tick (riêng Kể chuyện tick sẵn). Chỉ đụng tới file nằm trong thư mục lưu; video bạn tự thêm bằng «Tải video lên» và file ngoài thư mục lưu không bao giờ bị xóa.

## Update 1.9.9

- **Sửa lỗi «Microsoft không trả giọng đọc (No audio was received…)» lúc ghép video.** Lỗi này KHÔNG phải micro: đây là máy chủ giọng đọc miễn phí của Microsoft (Edge TTS) trả về rỗng cho một cảnh. Hay gặp khi gọi dồn dập (bị giới hạn tốc độ), đoạn quá dài, hoặc lời đọc không có chữ nào để đọc (chỉ có «…», emoji, ghi chú trong ngoặc vuông).
  - Làm sạch lời đọc trước khi gửi (bỏ `[ghi chú]`, `*markdown*`, emoji). Cảnh nào sau khi làm sạch không còn chữ thì để im lặng thay vì làm hỏng cả video; tiến độ ghi «Bỏ qua cảnh N».
  - Gọi Microsoft 2 cảnh một lúc (trước là 4); thử lại 4 lần với thời gian chờ tăng dần.
  - Cảnh nào vẫn lỗi thì nghỉ một lúc rồi đọc lại từng câu ngắn và nối lại (đoạn dài hay bị từ chối).
  - Nếu vẫn lỗi, báo đúng số cảnh và cách xử lý (đợi 1–2 phút bấm Xuất lại, hoặc đổi sang «Giọng Việt có sẵn VieNeu» / giọng Windows chạy trên máy) thay vì «kiểm tra đồng hồ Windows».
- Giới hạn: nếu Microsoft chặn cả IP / mạng của bạn thì cách duy nhất là đổi mạng hoặc dùng giọng chạy trên máy.

## Update 1.9.8

- **Sửa theo video bếp rocket 9 phút bạn gửi** (xem lại từng khung hình): hình dáng bếp đổi liên tục giữa các cảnh (tháp gạch bậc thang → ống kim loại + ống khói sắt → 3 cục hình nón → trụ đất nâu → tháp trắng nứt → hộp trắng), gạch tự mọc ra trong 8 giây, nền tự thành tấm bê tông, thêm đống gạch và nồi gang đen lơ lửng, cảnh cắt mất đầu người hoặc zoom sát mặt. Nguyên nhân chính: bếp rocket có lõi bên trong (ống nạp củi, ống thẳng đứng, đổ tro cách nhiệt) không quay thấy được nên Muse tự bịa, chữ «tube / chimney / riser» bị hiểu thành ống kim loại, và lệnh «tua nhanh 4x, tiến triển thật rõ» khiến Muse nhảy cóc công việc.
- **Thay «bếp rocket» bằng «bếp lửa vòng gạch tròn có kiềng gỗ treo nồi»**: mọi bước đều thấy bên ngoài (vẽ vòng, đào rãnh, rải cát, xây 5 vòng gạch, miết mạch, rải sỏi, xếp đá viền, chẻ củi, dựng kiềng ba chân, nhóm lửa, treo nồi). Bản 1.9.7 đã chọn «bếp rocket» thì cần chọn lại chủ đề.
- **Cảnh bếp mặc định cố định một góc quay** (đổi lại được ở Tùy chọn thêm), khung hình luôn có cả cái bếp lẫn toàn thân người, đầu không bị cắt.
- **Mỗi cảnh chỉ làm một lượng việc nhỏ có thật** (ví dụ 3–4 viên gạch, vài bay vữa): phần đã xây giữ nguyên hình dạng, vị trí, chất liệu; đồ vật, xô, đống gạch không tự xuất hiện, biến mất hay nhúc nhích; nền luôn là đất nện (không tự thành tấm bê tông). Nhịp «nhanh» đổi từ «tua 4x» sang «nhịp làm nhanh, lặp lại, vẫn tốc độ phim thường» (nhịp thật và chậm giữ nguyên).
- **Sửa các bước dễ bị hiểu thành vật kim loại hoặc khó quay**: ống khói luôn là gạch / đất / đá đặc «không phải ống kim loại»; bếp gạch bỏ bước «đổ bê tông» (lát cát + gạch nền), mặt bếp có 2 ô vuông thay ô tròn; nồi dùng nồi tráng men, nồi đất, nồi nhôm thay nồi gang.
- Giới hạn: vẫn chưa chắc 100%. Muse vẫn có thể làm sai hình dạng giữa chừng; clip nào sai thì «Tạo lại» riêng clip đó. Sau khi tạo xong nên xem lại các chỗ nối clip.

## Update 1.9.7

- **5 chủ đề xây bếp** trong tab «Dọn nhà · Sinh tồn»: bếp đất sét có ống khói (2 họng), bếp gạch đỏ 2 họng, bếp rocket tiết kiệm củi, lò nướng vòm đất sét (nướng bánh, pizza), bếp đá xếp ngoài trời. Mỗi chủ đề 18 bước đúng thứ tự thợ làm thật (đào đất, trộn vữa, xây từng lớp, chừa cửa lò, làm mặt bếp, ống khói, trát, phơi, đốt lửa sấy, nấu thử). Chọn chủ đề là tự đặt 8 phút (60 cảnh 8 giây; 10 phút = 75 cảnh); bấm lại đúng chủ đề đó thì giữ số phút bạn đã đổi.
- **Sửa các video sinh tồn nhìn giả** (dựng lều, nhà gỗ, hầm và 5 chủ đề bếp):
  - Nhịp xen kẽ theo từng bước: việc nặng lặp đi lặp lại thì tua nhanh khoảng 4x, việc thường chạy tốc độ thật, việc khéo tay (buộc dây, chừa cửa, vuốt nhẵn, nhóm lửa) thì chậm, tỉ mỉ. Trước đây mọi cảnh đều «fast-motion 6x, không bao giờ chậm».
  - Lau mồ hôi rất hiếm: tối đa 1 cảnh trong 15 (không bao giờ trong 7 cảnh đầu), các cảnh khác cấm động tác lau mặt; người làm việc bình tĩnh như thợ thật, bỏ «nhăn nhó, mồ hôi chảy ròng, thở dốc».
  - Khóa chất liệu: từ lúc bếp xuất hiện tới cảnh cuối, mọi cảnh (và ảnh mốc) đều nhắc «bếp đất sét / gạch / đá, không phải kim loại, không phải bếp sắt mua sẵn». Bếp trong nhà gỗ (đá + đất sét) và hầm (đất sét) cũng được khóa; bỏ chữ «chimney pipe» (ống sắt) trong bước xây bếp.
  - Thêm dòng kỹ thuật làm thật (cầm dụng cụ đúng hai tay, tư thế vững, vật liệu phản ứng thật, cấm động tác giả hoặc tay xuyên qua vật) và dùng luật khóa «vật đang xây» thay cho luật «ngôi nhà, số tầng»; chủ đề bếp quay gần hơn (thấy cả bếp lẫn người).
- Giới hạn: chưa thử với Muse thật. Prompt chỉ làm Muse dễ làm đúng hơn, không đảm bảo; nếu một cảnh vẫn ra bếp sắt, dùng «Tạo lại». Đã thử bằng test đơn vị prompt (`test/restore-plan.test.cjs`) và smoke giao diện (`test/restore-tab-smoke.cjs`).

## Update 1.9.6

- **Dải «Đang làm:» liệt kê từng cảnh đang chạy** (số cảnh · tài khoản · thời gian đã chạy) ngay dưới phần «Vừa xong». Hàng đợi có hàng trăm thẻ nên trước đây «2 đang làm» không biết là 2 thẻ nào. Bấm một nút trong dải (hoặc bấm chữ «N đang làm») để nhảy tới đúng thẻ, thẻ nháy sáng vài giây; từ đó dùng «Dừng cảnh này», «Tạo lại ngay» hoặc «Thử TK khác». Cảnh chạy quá «Ngưỡng báo Muse chậm» (Kết nối & cài đặt, mặc định 15 phút) có ⚠ và nút đổi màu đỏ.
- **Chọn tài khoản cho «Thử TK khác» và «Tạo lại».** Thẻ đang chạy có ô «Sang TK: tự chọn / Sang TK n» cạnh nút «Thử TK khác» (không liệt kê TK đang kẹt): chọn TK nào thì cảnh dừng ở TK cũ rồi gửi đúng sang TK đó, thay vì để hàng đợi tự chọn. Thẻ đã xong / lỗi / bị gián đoạn có ô «Chạy ở TK …» cạnh nút «Tạo lại»: mặc định giữ TK cũ, chọn TK khác thì tạo lại bằng tài khoản đó (mở trình duyệt của TK đó nếu cần). Cảnh đang chờ hiện «sẽ chạy ở TK n» trong dòng thông tin. Chỉ có ô chọn khi «Chạy song song» từ 2 trình duyệt trở lên; chỉ chọn được TK trong số trình duyệt đang chạy song song.
- Giới hạn: chọn TK đang «nghỉ vì hết lượt» thì cảnh chờ đến khi TK đó hết nghỉ (ô chọn ghi «đang nghỉ»). Chưa thử với Muse thật; đã thử bằng test hàng đợi, vòng đời ứng dụng và trình duyệt giả (`test/card-account-smoke.cjs`).

## Update 1.9.5

- **Kể chuyện: nhân vật chính / người dẫn chuyện giữ NGUYÊN ở mọi cảnh.** Phát hiện từ 36 clip thật của truyện «Hàng rào điện tử»: ảnh tham chiếu là bảng sticker (lính, xe, máy bay) không có người dẫn chuyện, ô «Nhân vật chính» để trống, nên Muse tự viết lại người dẫn chuyện ở từng cảnh («nam trung niên, áo sơ mi đơn giản») và mỗi cảnh ra một người khác: áo xanh, kem, lam, tóc nâu như người nước ngoài, có cảnh ra người thật. Giờ nếu ô «Nhân vật chính» có chữ, app tự gắn NGUYÊN VĂN mô tả đó thành dòng «NHÂN VẬT CHÍNH (cố định, y hệt ở MỌI cảnh…)» ngay sau dòng kiểu hình ở đầu MỌI prompt (cả cảnh Muse viết lẫn cảnh tự ghép, tiếng Việt lẫn tiếng Anh); câu khóa hình dạng nói rõ nhân vật chính là ngoại lệ, không được đổi áo, tóc, quốc tịch như người phụ.
- **Nút «Gắn khóa kiểu hình + nhân vật chính cho N cảnh»** (mục Giọng, phụ đề & xuất MP4): hàng đợi đã tạo rồi thì nút này gắn dòng nhân vật chính vào các cảnh chưa xong (và cảnh đã xong, để «Tạo lại» gửi prompt mới). Đổi mô tả thì bấm lại: dòng cũ được thay, không nhân đôi.
- Lời dặn Muse lúc chia cảnh: người dẫn chuyện và nhân vật chính không thuộc nhóm «được khác», phải chốt MỘT mô tả cố định (quốc tịch, tuổi, tóc, màu áo); bài tiếng Việt thì mặc định người Việt Nam; không ghi «theo ảnh tham chiếu» cho người không có trong ảnh.
- **Nút «Tạo lại» có ở cả cảnh lỗi / bị gián đoạn, và bấm được lúc cả lô đang chạy.** Trước đây nút chỉ hiện ở cảnh đã xong và bị khóa khi hàng đợi đang chạy, nên cảnh ra sai tham chiếu phải đợi hết lô. Giờ: cảnh đã xong giữ video cũ, cảnh lỗi gửi lại như «Tiếp tục»; nếu lô đang chạy thì cảnh được xếp lại và tab rảnh nhặt ngay (đúng tab tài khoản cũ), không cần dừng lô. Nếu lô đang tạm dừng thì cảnh nằm chờ đến lúc bấm «Tải / Tiếp tục».
- Giới hạn: đây vẫn là câu dặn Muse, không phải bảo đảm. Muse vẫn có thể vẽ lệch ở vài cảnh (đặc biệt cảnh trong phòng ra người thật), cảnh nào lệch dùng «Tạo lại». Mô tả càng cụ thể và càng giống nhân vật trong ảnh tham chiếu (mũ, màu áo, kiểu mặt) thì càng ít lệch. Chưa thử với Muse thật. Chỉ áp dụng cho Kể chuyện thường (không phải quảng cáo, mẹo, cây trồng, lịch sử).

## Update 1.9.4

- **Kể chuyện: app tự nhận kiểu hình của ảnh tham chiếu và ghi thẳng vào ĐẦU mọi prompt.** Phát hiện từ 145 clip thật: ảnh tham chiếu chỉ là ảnh đính kèm, mô hình chỉ dùng nó khi cảnh có thứ khớp với ảnh (rừng, xe tải, lính…); cảnh trong phòng (bàn bản đồ, lịch, kệ sách) không khớp nên bị bỏ qua và ra người thật. Nay ảnh kiểu «hoạt hình 2D phẳng» (nét viền đậm, màu phẳng, như tờ sticker) được nhận ra từ điểm ảnh ngay trên máy (`src/ref-look.cjs`), và mọi prompt có thêm dòng «KIỂU HÌNH (bắt buộc, giống ảnh tham chiếu đính kèm): hoạt hình 2D phẳng… KHÔNG người thật, KHÔNG ảnh chụp… kể cả cảnh trong phòng» đứng ngay sau câu tỉ lệ khung. Câu khóa hình dạng cũng bỏ các ví dụ «là người thật thì…» khi đã biết kiểu. Lời dặn Muse lúc chia cảnh cấm các từ gợi ảnh thật («ánh sáng tự nhiên», «ảnh chụp», «điện ảnh»…). Ô «Hình dạng chuẩn» gõ tay vẫn được ưu tiên hơn kiểu tự nhận. Dòng thông tin dưới nút chọn ảnh hiện «Kiểu ảnh: hoạt hình 2D phẳng».
- **«Tạo lại» giờ gửi được prompt mới.** Trước đây cảnh đã xong giữ prompt đã khóa, nên «Tạo lại» gửi lại đúng prompt cũ dù đã sửa. Nút «Gắn khóa kiểu hình cho N cảnh» (mục Giọng, phụ đề & xuất MP4) nay cũng đổi prompt của cảnh ĐÃ XONG (video đã có giữ nguyên, ảnh tham chiếu đã khóa giữ nguyên); cảnh nào ra sai kiểu thì bấm «Tạo lại».
- Giới hạn: chỉ nhận ra loại 2D phẳng. Ảnh kiểu khác (ảnh chụp, tranh chi tiết, 3D) không bị gắn dòng kiểu hình, câu khóa chung như cũ. Ngưỡng nhận chỉ đo trên một tờ sticker thật. CHƯA thử với Muse thật: không bảo đảm cảnh trong phòng sẽ ra 2D; cảnh lệch thì «Tạo lại».

## Update 1.9.3

- **Kể chuyện: câu «KHÓA HÌNH DẠNG NHÂN VẬT» luôn có trong prompt khi đã gắn ảnh nhân vật.** Trước đây câu khóa chỉ được thêm lúc Muse chia cảnh, theo ảnh đang có khi đó. Ảnh nhân vật gắn hoặc đổi SAU khi chia cảnh (hoặc ô «Hình dạng nhân vật chuẩn» gõ sau) thì ảnh vẫn gửi kèm nhưng prompt không nhắc tới ảnh, nên clip lúc ra 2D lúc ra người thật. Giờ: (1) đổi / bỏ ảnh nhân vật hoặc đổi hình dạng chuẩn thì các cảnh đang soạn tự gắn lại (hoặc gỡ) đúng một dòng khóa, phần bạn đã sửa tay giữ nguyên; (2) lúc bấm «Tạo ảnh + clip» / «Thêm vào hàng đợi» câu khóa được chốt lại một lần nữa.
- **Nút «Gắn khóa ảnh nhân vật cho N cảnh chưa xong» (mục Giọng, phụ đề & xuất MP4).** Dành cho hàng đợi đã thêm từ bản cũ: gắn dòng khóa vào các cảnh CHƯA xong (đang chờ, lỗi, bị gián đoạn) của truyện đang chọn có ảnh nhân vật mà prompt chưa có. Cảnh đã xong, cảnh không có ảnh, cảnh quảng cáo / mẹo / lịch sử không bị đụng tới. Cảnh bị lỗi hoặc gián đoạn cần bấm «Gửi lại prompt» như khi sửa prompt thường. Truyện quảng cáo thêm từ bản cũ chưa có dấu nhận biết: chỉ bấm nút này khi truyện đang chọn là truyện kể chuyện thường.
- **Kể chuyện: chỉ MỘT thanh tiến trình.** Trước đây lúc tạo clip và lúc ghép video, «Làm tự động», khung dưới ô truyện và thanh trong mục «Giọng, phụ đề & xuất MP4» cùng chạy một lúc, chiếm cả màn hình. Giờ chỉ hiện một thanh (ưu tiên «Làm tự động», rồi khung dưới ô truyện); số liệu vẫn cập nhật như cũ.
- **Kể chuyện: xóa tác vụ thì xóa luôn file trong thư mục KeChuyen (vào Thùng rác).** Nút «Xóa» trên cảnh: cảnh đã tải xong thì hỏi rồi chuyển clip của cảnh vào Thùng rác; xóa cảnh CUỐI của truyện thì cả thư mục KeChuyen/<truyện> (clip, ảnh, video ghép) vào Thùng rác. «Xóa danh sách» ở tab Kể chuyện: thư mục của mọi truyện trong danh sách vào Thùng rác. Chuyển vào Thùng rác Windows (khôi phục được), không xóa vĩnh viễn; chỉ đụng thư mục nằm trong KeChuyen, tab khác không đổi. Tự dọn truyện cũ khi thêm truyện mới VẪN giữ file (đó là video thành phẩm). Các thư mục KeChuyen đã mồ côi từ trước (không còn trong danh sách) app không biết nên không tự xóa, bạn xóa tay một lần.
- Đây chỉ là câu dặn Muse (kèm ảnh tham chiếu đã gửi sẵn), không phải bảo đảm: Muse vẫn có thể vẽ lệch ở vài cảnh. Cảnh nào lệch thì dùng «Tạo lại» cho cảnh đó. Chưa thử với Muse thật. Chế độ Lịch sử (kiểu «phim tư liệu» cố ý ra ảnh chụp thật) không đổi.

## Update 1.9.2

- **Động vật hoang dã: phim tài liệu có nhiều «khoảnh khắc đặc sắc», không chỉ tấn công.** Muse phải chọn ít nhất 3 khoảnh khắc KHÁC LOẠI nhau (phim 20 phút; phim dài hơn nhiều hơn, tối đa 12): săn mồi chỉ là một loại, còn tán tỉnh, xây tổ, chăm con, làm khô hoặc chải lông, dùng công cụ, hợp tác, phòng thủ, di cư… Mỗi khoảnh khắc được kể thành CHUỖI 3–5 cảnh nối liền nhau trong cùng một chỗ (chuẩn bị → diễn biến → đỉnh → hệ quả), mỗi cảnh một nhịp ngắn, và gắn vào đúng chương. Hồ sơ phim thiếu phần này bị bắt viết lại. Luật cũ «chuyến đi săn là sợi chỉ chính» đã đổi thành «đi theo nhu cầu lớn nhất của loài, săn mồi chỉ là một trong các khoảnh khắc».
- **Ô «Khoảnh khắc đặc sắc muốn có (không bắt buộc)».** Gõ các tập tính bạn muốn thấy (ví dụ: chim cổ rắn xòe cánh làm bóng dụ cá; điệu múa tán tỉnh). Nhiều ý cách nhau bằng dấu chấm phẩy. Chỉ ghi tập tính CÓ THẬT: tool bảo Muse chỉ giữ ý có thật ở loài đó, ý không có thật thì thay bằng tập tính thật tương tự (và ghi ở mục Sự thật). Tool không tự kiểm chứng, bạn cần xem lại ở file ghi chú đi kèm.
- **Bối cảnh cố định từng chương (để phim dài vẫn đồng nhất).** Mỗi chương có mô tả địa điểm bằng tiếng Anh (khúc gỗ, đá, mặt nước, cây ở đâu, hướng sáng) và mô tả này được gắn vào MỌI prompt ảnh mốc và clip của chương đó, để các cảnh vẽ ra cùng một chỗ. Quay lại một nơi cũ thì Muse phải chép nguyên mô tả. Con vật vẫn được giữ đồng nhất bằng ảnh nhân vật; cảnh nối liền nhau bắt đầu từ khung cuối của cảnh trước (tối đa 6 cảnh một chuỗi, sau đó cắt sang ảnh mốc mới).
- **Sửa giao diện tiếng Anh bị đơ khi có nhiều thẻ cảnh.** Bộ dịch giao diện trước đây đi lại TOÀN BỘ chữ của trang mỗi lần có thay đổi nhỏ; với vài trăm thẻ cảnh, bấm «Tạo ảnh + clip» cho 210 cảnh làm giao diện đứng hơn 20 giây (trên máy yếu quá 30 giây). Nay chỉ dịch phần mới thêm hoặc vừa đổi và nhớ kết quả đã dịch: thao tác đó còn dưới 1 giây. Cũng sửa nút «Tạo phim» ở tab Hoang dã bị bật lại ngay sau khi vừa khóa.
- CHƯA thử với Muse thật: không biết Muse có dựng ra được các pha tập tính phức tạp (đòn nhanh, mồi bay, bắn nước) hay không. Cảnh nào hỏng thì dùng «Tạo lại» cho cảnh đó. Phim cũ giữ kịch bản cũ.

## Update 1.9.1

- **Tab «Dọn nhà · Sinh tồn» có âm thanh:** prompt gửi Muse trước đây ghi «video hoàn toàn im lặng, không âm thanh» (chỉ Google Flow được xin tiếng động), nên clip Muse ra im lặng và video cuối không có tiếng. Giờ Muse cũng được xin tiếng động tự nhiên của công việc (chổi, nước, dụng cụ, bước chân), không lời nói, không nhạc. Phần dựng vẫn giữ tiếng gốc của từng clip như từ 1.8.4. Clip đã tạo từ bản cũ vẫn im lặng: muốn có tiếng thì tạo lại các clip, hoặc chọn «Chọn nhạc nền» rồi «Dựng lại video». Chưa kiểm chứng với Muse thật là Muse có tạo tiếng khi được xin hay không.
- **Giữ đúng số tầng của nhà:** prompt từng clip (và ảnh mốc) khóa thêm «số tầng của ngôi nhà» và chiều cao, nhà 2 tầng không được thành 1 tầng. Chỉ là lời dặn Muse nên không bảo đảm tuyệt đối; clip đã tạo từ bản cũ thì bấm «Tạo lại» ở các cảnh bị lệch.
- **Dọn nhà · Sinh tồn: «Bỏ khỏi video» trên từng cảnh.** Cảnh nào sai đồ vật hoặc hành động rõ ràng thì bấm «Bỏ khỏi video» trên thẻ cảnh (clip không bị xóa), rồi bấm «Dựng lại video»: cảnh đó không được nối vào. Chỗ cắt do bỏ cảnh được xử lý như chỗ nối mới (mờ nhẹ, không bỏ khung) nên không bị khựng. Bấm «Đưa lại vào video» để hoàn tác; «Tạo lại» cảnh đã bỏ thì tự đưa lại vào video. Tool KHÔNG tự phát hiện cảnh sai: bạn xem rồi chọn. Phải giữ ít nhất 1 cảnh.
- **Động vật hoang dã: nút «Lưu video…»** (hộp «Lưu như…» chọn nơi lưu và tên MP4) ngay khi phim dựng xong, giống tab Dọn nhà.
- **Động vật hoang dã: phim có CỐT TRUYỆN thay vì bài giới thiệu loài.** Muse phải viết cốt truyện (nhân vật chính cần gì và vì sao gấp, cản trở, hai bước ngoặt, cao trào, kết), mỗi chương có ĐỊA ĐIỂM riêng (4–6 nơi khác nhau) và một tình huống MỚI, không lặp «rình, đuổi». Nếu loài có săn mồi thì chuyến đi săn là sợi chỉ chính: đói → rời tổ → đánh hơi → rình → đuổi → kết quả (thường thất bại) → nghỉ.
- **Động vật hoang dã: xen cảnh xa, quang cảnh, môi trường, loài khác.** Mỗi cảnh có thêm nhãn LOẠI (CHÍNH, CẬN, XA, QUANG CẢNH, MÔI TRƯỜNG, THÚ PHỤ); trong 10 cảnh phải có ít nhất 3 cảnh không phải thú chính ở giữa khung, không quá 2 cảnh chính liên tiếp. Cảnh quang cảnh / môi trường (NV: KHÔNG) không kéo nhân vật vào khung, luôn là cảnh mới và dùng khung hình rộng, lời bình dẫn chuyện. Đây chỉ là yêu cầu gửi Muse: Muse có thể viết chưa đúng, nếu phim vẫn lặp thì bấm «Viết tiếp» hoặc tạo phim mới với chủ đề cụ thể hơn (nêu rõ mục tiêu của con vật).
- CHƯA thử với Muse thật, clip thật, giọng thật và trên Windows. Phim cũ tạo từ bản trước giữ nguyên kịch bản cũ (không có cốt truyện / cảnh quang cảnh); muốn có thì tạo phim mới.

## Update 1.9.0

- **Tab mới «☘ Động vật hoang dã» (riêng, không dính các tab khác, nằm dưới «Dọn nhà · Sinh tồn»).** Chỉ cần nhập tên chủ đề (vd «Cầy mangut và rắn hổ mang»), chọn độ dài 15 / 20 / 25 phút, ngôn ngữ, tỉ lệ khung, giọng đọc; tool tự làm hết: Muse viết «bộ phim» (tên, loài, sự thật sinh học, dàn nhân vật có mô tả hình dáng cố định, các chương) → viết từng chương theo đoạn ≤ 10 cảnh (mỗi đoạn biết 3 cảnh trước) → tạo ảnh chân dung nhân vật + ảnh mở đầu cảnh mới + từng clip → tự đọc lời thuyết minh bằng giọng Microsoft (edge-tts) → ghép MP4 có tiếng thú / môi trường nền nhỏ dần dưới giọng đọc.
- **Cảnh liền mạch:** cảnh «NỐI TIẾP» bắt đầu từ khung hình CUỐI THẬT của clip trước; cảnh «MỚI» bắt đầu từ ảnh riêng tạo từ chân dung nhân vật; tối đa 5 cảnh nối tiếp liền nhau rồi đổi góc để hình không trôi. Clip 8 giây (phim 15 phút) hoặc 10 giây (20 và 25 phút): 122 / 130 / 163 cảnh.
- **Nội dung đúng tập tính:** săn mồi, bảo vệ con, mùa vụ… viết như phim tài liệu thật, không máu me, không người, không chữ trên hình. Thư mục ra: `output/DongVat/<tên phim>` kèm `kich-ban.json` (kịch bản, viết dở thì «Viết tiếp») và `ghi-chu-dang-video.txt` (tiêu đề, mô tả, nhắc bật khai báo nội dung chỉnh sửa/tổng hợp của YouTube).
- Dùng chung hàng đợi, nhiều tài khoản, tự thử lại và tự chạy tiếp khi hết lượt như tab Dọn nhà. Chỉ gói Năm / Vĩnh viễn.
- **Thẻ cảnh đang CHỜ cũng có nút «Dừng cảnh này»** (trước chỉ cảnh đang chạy mới có): cảnh thành «Đã dừng», hàng đợi bỏ qua nó, các cảnh khác chạy tiếp; sửa prompt rồi bấm «Gửi lại prompt» để tạo lại sau. Với tab chạy chuỗi (Dọn nhà, Động vật hoang dã) các cảnh nối sau cảnh đã dừng sẽ chờ cho tới khi cảnh đó xong.
- **Sửa lỗi nền:** hàm tự chạy tiếp khi hết lượt của tab Dọn nhà trước đây không bao giờ chạy (lỗi «handlers is not defined» bị nuốt im); giờ chạy thật. Đây là thay đổi hành vi: tab Dọn nhà giờ TỰ chạy tiếp khi hết lượt.
- CHƯA thử với Muse thật, clip thật, giọng thật và trên Windows: đã thử bằng Muse giả + ffmpeg thật (ghép 130 cảnh), kiểm thử giao diện bằng Chromium. Phim 20–25 phút cần ~130–163 clip nên chạy nhiều giờ. Video làm bằng AI: nhớ bật khai báo nội dung tổng hợp/chỉnh sửa khi đăng YouTube.

## Update 1.8.6

- **Tab Dọn nhà · Sinh tồn: bớt «lùi trạng thái» giữa các đoạn.** Ảnh mốc đầu mỗi đoạn do Muse vẽ lại từ ảnh gốc nên hay quên việc đã xong (đã sơn rồi mà tường vẫn bong, đã lát sàn mà dây điện vẫn hở, lắp cửa sổ trong căn phòng còn trần trụi). Giờ ảnh mốc dặn rõ trạng thái hiện tại theo các bước đã xong: tường trát phẳng, đã sơn sạch không bong tróc, sàn đã lát mới, cửa mới, dây điện đã giấu và đèn đã bật, bếp đã lắp, nhà đã có nội thất.
- **Giữ đúng MỘT ngôi nhà:** mọi ảnh mốc được dặn giữ nguyên kiến trúc (cùng số tầng, dáng mái, mặt bằng, vị trí cửa), chỉ đổi tình trạng (sạch hơn, sửa xong, sơn mới), không thành nhà khác.
- **Lau mồ hôi lâu lâu mới lau:** trước đây clip nào cũng dặn «dừng lại lau mồ hôi» nên người làm lau liên tục. Giờ chỉ khoảng 1 clip trong 6 mới có một lần lau (không bao giờ ở hai clip liền nhau, không ở clip 1-2); các clip còn lại người làm cứ làm liên tục, mồ hôi chỉ thấy trên mặt và áo.
- Áp dụng cho video tạo MỚI (video đang chạy dở vẫn dùng ảnh mốc và prompt cũ).

## Update 1.8.5

- **Tab Kể chuyện, chế độ «Cây trồng»: cây lớn TỪ TỪ.** Trước đây câu hướng dẫn Muse có sẵn ví dụ cả vòng đời (hạt nứt, mầm nhú, lá, hoa, quả) nên Muse chép cả chuỗi đó vào MỖI clip: cảnh nào cũng nảy mầm rồi ra quả luôn trong vài giây. Giờ mỗi clip chỉ là MỘT bước nhỏ (vài ngày tới một hai tuần: cao thêm vài cm, thêm vài lá, một nụ nở, một quả to thêm), nảy mầm chỉ ở cảnh nảy mầm, hoa chỉ ở cảnh hoa, quả chỉ ở cảnh quả.
- **Giai đoạn của mỗi cảnh theo vị trí trong bài, không theo điều câu đọc nhắc tới:** câu mở đầu «trồng cà chua đến khi ra quả» vẫn vẽ chậu đất trống hoặc hạt, không vẽ cây đã lớn hay quả, không vẽ loài hoa khác; không cảnh nào nhảy lên giai đoạn sau rồi quay lại.
- **Lời đọc do Muse viết cho cây trồng** cũng tiến từng bước nhỏ và không nhắc hoa, quả khi cây mới nảy mầm.
- Chỉ áp dụng cho truyện tạo MỚI: truyện đã tạo thì prompt cũ vẫn giữ, cần tạo lại các cảnh.

## Update 1.8.4
- **Ô rảnh tự «xoay vòng» sang chỗ còn việc:** khi một đoạn đã làm xong mà đoạn khác còn dài (ví dụ chuỗi cuối còn 25 cảnh nối tiếp, 4 ô còn lại ngồi chờ), cứ mỗi 15 giây tool kiểm tra và **chia nốt phần còn lại của đoạn dài** cho các ô rảnh (thêm một ảnh mốc đầu đoạn mới, cập nhật chỗ nối khi dựng). Chỉ chia khi đoạn còn từ 8 cảnh chưa làm trở lên; còn ít hơn thì không chia vì làm ảnh mốc mất thời gian ngang với việc tiết kiệm được và dễ lệch hình. Tối đa 10 ô.
- Giới hạn vật lý: trong một đoạn mỗi cảnh phải đợi khung cuối của cảnh trước, nên mấy cảnh cuối cùng của một đoạn vẫn chạy lần lượt.
- **Sửa lỗi dựng video «ffmpeg thất bại … x264 malloc failed»:** trước đây FFmpeg mở nhiều clip 1080p cùng lúc nên hết RAM. Giờ mỗi clip được xử lý riêng rồi ghép (không mã hóa lại), dùng ít RAM dù video 2 giờ. Clip đã tải vẫn nguyên, chỉ cần bấm «Dựng lại video».
- **Khi dựng video, tool tự đóng hết cửa sổ / tab trình duyệt** (Muse, Chrome/Edge do tool mở, Flow) để nhường RAM; chạy tiếp thì tự mở lại, đăng nhập vẫn được giữ.
- **Giữ tiếng động gốc của từng clip** (tiếng chổi, nước, bước chân…) trong video cuối; clip nào không có tiếng thì thay bằng im lặng đúng độ dài để không lệch. Nhạc nền (nếu chọn) được trộn nhỏ bên dưới, không át tiếng gốc. (Chỉ tab Kể chuyện mới tắt tiếng clip vì dùng giọng đọc.)
- **Đồ cầm trên tay nhất quán:** mỗi cảnh chỉ cầm MỘT dụng cụ đúng việc và giữ nguyên cả clip (không biến thành đồ khác, tay không tự mọc thêm đồ); sang bước mới thì người làm đặt dụng cụ cũ xuống thấy rõ rồi nhặt dụng cụ mới, không đổi tức thì. Áp dụng cho video tạo MỚI (kể cả ảnh mốc đầu đoạn). Tool chưa tự nhận ra được cảnh nào AI vẽ sai đồ: cảnh nào sai thì bấm «Tạo lại» cho riêng cảnh đó, video tự dựng lại.
- **Chủ đề «cả ngôi nhà» có thêm cảnh kết ở bên trong:** làm xong thì người làm bước vào nhà mới, cắt sang một góc cố định trong nhà (nội thất, đèn sáng, sạch bong), rồi cắt ra toàn cảnh bên ngoài nhà mới. Chủ đề này giờ có 21 bước. Áp dụng cho video tạo MỚI.
- **Video dựng xong:** hiện thông báo, cuộn tới video và có khung xem thử ngay trong ô.
- **Nút «Tạo thumbnail 16:9»** (hiện khi video đã dựng xong): tool gửi prompt cho Muse vẽ ảnh thumbnail «trước / sau» từ ảnh gốc và khung cuối của video, kèm tên video. Xong thì hiện ảnh và nút **«Lưu thumbnail…»** (hộp «Lưu như…») để lưu về máy; «Tạo lại thumbnail» để vẽ bản khác. Chữ tiếng Việt do Muse vẽ có thể sai dấu, bấm tạo lại nếu chưa ưng.

## Update 1.8.3
- **Góc quay theo đúng kiểu video làm nhà thật:** máy **đứng yên hoàn toàn** trong mỗi cảnh quay (không lia, zoom, đẩy vào, không cận mặt). **Cảnh ngoài trời: cảnh rộng quay từ xa**; **cảnh trong nhà: giữ một góc cố định** đặt sao cho thấy rõ cả người và việc đang làm. **Đổi góc là một cú cắt sạch, thấy rõ** (vào nhà, ra ngoài, hoặc sang chỗ khác trong phòng), không có chuyển động máy «đi tìm» việc.
- **Người làm có cảm xúc và sức lực:** việc nặng (cắt cỏ, kéo rác, đào, cưa, khiêng) thì gồng người, thở mạnh, mồ hôi chảy, áo ướt, dừng một chút lau mặt lấy hơi; càng về cuối càng mệt và đẫm mồ hôi; việc nhẹ (trang trí, bật đèn) thì bình tĩnh, cuối cùng mệt nhưng mãn nguyện. Biểu cảm thể hiện bằng nét mặt và dáng người trong khung vừa / xa, không quay cận mặt. Chế độ «không lộ mặt» chỉ thể hiện bằng dáng người. Ảnh mốc đầu mỗi đoạn song song cũng vẽ người ra mồ hôi theo tiến độ.
- Video đã tạo dở giữ prompt cũ; chỉ video tạo mới dùng cách này.
- **Giao diện tab Dọn nhà gọn hơn:** các ô chọn (độ dài, chạy song song, tạo bằng, người trong video) nằm chung một hàng thay vì mỗi ô một hàng dài; khi bắt đầu chạy, phần «Tạo video mới» tự thu gọn để thấy ngay tiến độ và hàng đợi (bấm tiêu đề «Tạo video mới» để mở lại), tiến độ hiện luôn trên thanh tiêu đề của khung.

## Update 1.8.2
- **Máy quay ổn định như video làm nhà thật, không còn «kiểu AI»:** bỏ hẳn lệnh đẩy máy vào, lùi ra và **cận mặt** giữa mỗi clip. Chế độ «Ổn định» (mặc định) giữ nguyên khung của khung hình đầu suốt clip, chỉ chỉnh khung **một lần, chậm** ở đầu bước mới khi chỗ làm đổi sang khu vực khác, và luôn đóng khung vào công việc và đôi tay, không bao giờ vào mặt. Muốn y hệt một góc cố định cả video thì chọn «Cố định một góc». Video đã tạo dở giữ nguyên prompt cũ; chỉ video tạo mới dùng cách quay này.

## Update 1.8.1
- **Sửa lỗi nghiêm trọng của 1.8.0:** hàng đợi làm rơi nhãn «Flow» của từng cảnh nên chọn Google Flow vẫn chạy như Muse. Đã sửa và có test. Ai đã cài 1.8.0 hãy cài 1.8.1.
- **Mở 5 (hoặc 10) trình duyệt mà chỉ 1 ô làm việc:** video tạo lúc chọn ít ô hơn chỉ có 1–3 đoạn nên chỉ 1–3 cảnh chạy được cùng lúc (cảnh sau chờ khung cuối cảnh trước). Bây giờ khi bấm **Chạy / Tiếp tục**, tool tự **chia lại phần chưa làm** thành đủ số đoạn bằng số ô đang bật (tối đa 10): thêm ảnh mốc đầu mỗi đoạn mới và cập nhật chỗ nối khi dựng. Cảnh đã xong và cảnh đang chạy giữ nguyên. Nếu bạn chủ động chọn số đoạn cố định (không để «Tự động») thì tool giữ đúng số đó.
- **Cảnh dở gắn với tài khoản đang nghỉ** (hết hạn mức) không còn bị kẹt: tài khoản khác nhận cảnh đó.
- Hiện rõ ở phần «Chạy song song» những tài khoản đang nghỉ vì hết hạn mức và giờ tự thử lại; bấm Tiếp tục để thử lại ngay.

## Update 1.8.0 (bản thử nghiệm)
- **Tab «Dọn nhà · Sinh tồn» có thêm nhà cung cấp «Google Flow (Veo 3.1)»** cho lúc Muse hết hạn mức tạo video. Chọn **Tạo video bằng → Google Flow**, chọn số phút, bấm «Tạo và chạy tự động» như cũ: tool tự gửi từng cảnh vào Flow, chờ, tải video 720p gốc về và dựng thành một video liền mạch. Cần **gói Google AI Ultra** (hoặc gói có đủ tín dụng Flow).
- **Cách chuẩn bị (một lần):** 1) vào flow.google.com, tạo **một dự án trống**, copy địa chỉ trên thanh địa chỉ (dạng `https://flow.google.com/project/…`) rồi dán vào ô «Đường dẫn dự án Flow»; 2) bấm **«Mở Flow để đăng nhập Google»**: tool mở một cửa sổ Chrome/Edge riêng (hồ sơ riêng của tool, không đụng hồ sơ Chrome cá nhân), bạn tự đăng nhập Google một lần, các lần sau không phải đăng nhập lại; 3) quay lại tab, chọn mô hình và bấm tạo. Đừng đóng cửa sổ Flow khi đang chạy.
- **Mỗi clip dài đúng 8 giây** và bắt đầu đúng từ **khung hình cuối của clip trước** (chế độ «Khung hình» của Flow), nên cảnh nối liền. Ảnh gốc và ảnh mốc của các đoạn chạy song song cũng tạo ngay trong Flow (chế độ «Hình ảnh»). Mô hình: Veo 3.1 Lite (5 tín dụng/clip, rẻ nhất), Fast (10), Quality (100). Ô «Clip chạy cùng lúc» (mặc định 3, tối đa 6) chia video thành nhiều đoạn chạy song song trên cùng một tài khoản Google.
- **Tool không gửi lại cảnh đã gửi** (tránh tốn tín dụng): đóng app, bấm Dừng hoặc lỗi tải thì lần chạy sau nối lại cảnh cũ trong Flow.
- **Chưa thử trên Flow thật.** Flow không có API chính thức nên tool điều khiển trang web như người dùng; phần này đã kiểm thử bằng một trang Flow giả dựng theo ảnh chụp giao diện, chưa chạy trên Flow thật. Nếu Google đổi giao diện hoặc có bước lạ, cảnh sẽ báo lỗi kèm ảnh chụp và danh sách nút trong thư mục `flow-debug` (cùng chỗ lưu dữ liệu của app) để sửa nhanh. **Hãy thử 1–2 cảnh trước khi chạy cả video.** Hết tín dụng thì cảnh dừng báo lỗi (chưa tự chuyển sang Muse). Điều khiển Flow bằng tự động hóa có thể trái điều khoản của Google; hãy tự cân nhắc rủi ro với tài khoản của bạn.

## Update 1.7.10
- **Tab «Dọn nhà · Sinh tồn»: chọn giới tính người trong video.** Bản 1.7.9 trở về trước luôn mô tả người làm việc là NAM (nên làm nhân vật nữ vẫn ra nam). Giờ có ô **«Người trong video»** hiện ngay ở màn hình chính: **Nữ trẻ, da trắng, xinh** (mặc định), **Nam**, hoặc **Giống người trong ảnh gốc** (bắt buộc chọn ảnh có người; prompt dặn giữ nguyên mặt, tóc, da, tuổi, giới tính và quần áo của người trong ảnh). Ô «Mô tả người» trong Tùy chọn thêm vẫn thắng nếu bạn tự gõ.
- Người nữ mặc đồ lao động kín đáo (áo sơ mi làm việc, quần jeans, găng tay, ủng, mũ bảo hộ; chủ đề sinh tồn thì áo khoác, quần túi hộp, ủng, mũ len), là người trưởng thành, vô danh.
- Ảnh nền và ảnh mốc của các đoạn chạy song song giờ cũng ghi rõ người (trước đây không nhắc nên Muse tự chọn người, hay ra nam).
- Lưu ý: các cảnh đã tạo trước đó vẫn mang mô tả cũ; muốn đổi người thì «Xóa» rồi tạo lại. Muse vẫn quyết định gương mặt thật sự, tool chỉ dặn càng rõ càng tốt.

## Update 1.7.9
- **Tab «Dọn nhà · Sinh tồn» chạy song song nhiều tài khoản.** Video dài (40–120 phút = vài trăm cảnh) không còn chạy một chuỗi trên một tài khoản. Ô «Chạy song song» mặc định **Tự động**: tool dùng hết số tài khoản bạn đã cài (tối đa 10, chế độ gửi «Song song» trong Cài đặt) và chia video thành từng đoạn liên tục, mỗi đoạn một tài khoản; trong mỗi đoạn các cảnh vẫn nối cảnh bằng khung cuối thật của clip trước. Chọn «1 chuỗi» nếu cần đồng nhất tuyệt đối (chậm).
- **Ảnh mốc:** đầu mỗi đoạn không có khung cuối clip trước để nối, nên tool nhờ Muse tạo một ảnh mốc cho từng đoạn từ ảnh gốc và sổ cảnh (cùng nhà, cùng người, đúng bước công việc của đoạn đó), rồi cảnh đầu đoạn xuất phát từ ảnh mốc đó. Các ảnh mốc làm ngay khi ảnh gốc xong, nên các đoạn khởi động cùng lúc.
- **Chỗ nối đoạn:** dựng mờ ra rồi mờ vào rất nhanh (0,35 giây mỗi bên) để che chỗ nhà / người có thể hơi khác. Các chỗ nối còn lại giữ cắt cứng như cũ.
- **Cảnh không gắn cứng vào một tài khoản:** việc nào xong trước ở tài khoản nào thì tài khoản đó nhận việc kế. Tài khoản báo hết hạn mức tạo video trong ngày thì nghỉ (3 giờ), cảnh đang làm tự chuyển sang tài khoản khác, hàng đợi không dừng và không cần bấm tay; khi mọi tài khoản đều hết hạn mức, hàng đợi tự dừng rồi **tự chạy lại** khi tài khoản đầu tiên hết thời gian nghỉ (bấm «Chạy hàng đợi» hoặc «Tạo tiếp» thủ công thì tool bỏ danh sách nghỉ và thử lại ngay).
- **Nút «Dừng» và «Tạo tiếp / Tiếp tục hàng đợi»** có trên thẻ của từng video, giống tab Truyện.
- **Chưa thử với Muse thật và Windows thật.** Đã kiểm thử tự động bằng hàng đợi giả (3 tài khoản chạy đồng thời thật sự, cảnh chuyển tài khoản khi hết hạn mức), FFmpeg thật (dựng nhiều đoạn, mờ đúng chỗ nối, đủ thời lượng) và giao diện Chromium với IPC giả. Giới hạn: ảnh mốc ở các đoạn trong nhà là do Muse tưởng tượng từ ảnh ngoài nhà (với chủ đề «cả ngôi nhà») nên nội thất giữa các đoạn có thể khác nhau; chỗ nối đoạn có thể thấy khác biệt; câu báo hết hạn mức của Muse chưa kiểm chứng trên Muse thật, nếu không khớp thì cảnh báo lỗi thường sẽ dừng hàng đợi và bạn bấm «Tạo tiếp»; mỗi cảnh khoảng 12 MB ổ đĩa.

## Update 1.7.8
- **Tab mới «Dọn nhà · Sinh tồn»** (tab riêng, không nằm trong Truyện / Video / Ảnh; cảnh lưu ở thư mục `DonNha/<tên video>`). Chỉ dùng được với key **gói Năm hoặc Vĩnh viễn**: bản dùng thử và gói 30 ngày vẫn thấy tab nhưng bị khóa. Gói được suy ra từ thời hạn key (từ 360 ngày là gói Năm, từ 3000 ngày là Vĩnh viễn) nên key cũ vẫn chạy bình thường.
- **Cách dùng:** chọn chủ đề, (tùy chọn) chọn một ảnh gốc toàn cảnh, chọn **số phút** (1, 2, 3, 5, 8, 10, 15, 20, 30, 40, 45, 50, 60, 90 hoặc 120), chọn khung hình ngang 16:9 hoặc dọc 9:16 rồi bấm «Tạo và chạy tự động». Tool tự chia việc thành các cảnh, tự chạy lần lượt trên Muse, tự cắt khung cuối thật của mỗi clip làm ảnh đầu của clip sau (cảnh nối cảnh) và cuối cùng tự dựng thành MỘT video (mờ vào / ra, nhạc nền nếu chọn). Video dài được dựng theo từng đoạn 40 clip rồi ghép, nên 1–2 giờ không làm treo máy.
- **Chủ đề:** «Dọn nhà bỏ hoang · cả ngôi nhà» (toàn cảnh rậm rạp → dọn ngoài → vào dọn trong → sơn sửa → lắp đèn, thiết bị → hoàn thiện như nhà mới; mặc định), dọn bên trong, dọn bên ngoài, sân vườn hoang, phục hồi xe cũ, sinh tồn (lều trú, nhà gỗ, hầm) và chủ đề tự nhập.
- **Đồng nhất nhà / cảnh / người:** mọi prompt lặp nguyên văn «sổ cảnh» (địa điểm, ánh sáng, người với mặt, tóc, quần áo) và danh sách «không được đổi» (hình dạng nhà, số cửa sổ, mái, nền…). Mặc định có người làm việc, có mặt, cảnh xa · vừa · gần xen kẽ và cuối mỗi bước lùi ra cảnh xa; có thể chọn «Không lộ mặt» hoặc «Cố định một góc» để giống nhau hơn. Sau mỗi clip tool so khung đầu với ảnh đã đưa cho Muse: nếu Muse bỏ qua ảnh (dựng nhà / người khác) thì tự tạo lại tối đa 2 lần.
- **Đặt tên và lưu:** ô «Tên video» khi tạo (để trống thì lấy tên chủ đề); video dựng xong có nút «Lưu video…» mở hộp Lưu như… để chọn thư mục và đổi tên tùy ý, bản gốc vẫn nằm trong `DonNha`.
- **Phong cách:** quay tua nhanh (khoảng 6 lần), mọi thay đổi do chính người trong video làm bằng tay và dụng cụ thật.
- **Chặn người nổi tiếng / nhân vật:** chữ bạn gõ có tên người nổi tiếng, chức danh chính trị hoặc nhân vật phim, hoạt hình thì bị chặn ngay (Muse sẽ từ chối và mất lượt). Prompt luôn dặn người trong video là người vô danh, không giống ai. Nếu Muse vẫn chặn một cảnh, tool tự đổi sang prompt an toàn hơn (người nhỏ / sau lưng, rồi bỏ hẳn người) và thử lại, tối đa 3 lần cho mỗi cảnh.
- **Chưa thử với Muse thật và Windows thật.** Đã kiểm thử tự động: lập kế hoạch cảnh và prompt, hàng đợi nối cảnh, cắt khung cuối và dựng video bằng FFmpeg thật, giao diện bằng Chromium với IPC giả. Giới hạn: độ giống thật và đồng nhất phụ thuộc mô hình của Muse, chuỗi càng dài hình càng dễ lệch dần; video 1–2 giờ là hàng trăm cảnh chạy nối tiếp (có thể mất nhiều giờ đến nhiều ngày, mỗi cảnh khoảng 12 MB); tạo lại một cảnh giữa chuỗi thì các cảnh sau vẫn dựng từ khung cuối cũ; cần chọn FFmpeg và ffprobe trong Cài đặt.

## Update 1.7.7
- **Không vẽ nhân vật chính trị theo chức danh nữa.** Muse chặn cảnh có «Tổng thống … tuyên bố từ chức» (báo «dịch vụ video từ chối clip này ở bước kiểm tra nội dung … nhân vật chính trị có thật») dù prompt đã bỏ tên, vì chức danh gắn với một nước hay một mốc thời gian là chỉ ra đúng một người thật. Quy tắc 9 trong lệnh gửi Muse (chế độ Câu chuyện) nay dặn: cảnh có tổng thống, thủ tướng, chủ tịch nước, vua… thì không vẽ người đó và không dùng chức danh đó trong prompt, thay bằng bàn làm việc trống, tập hồ sơ, micro trên bục, đài phát thanh, lá cờ, đám đông nhìn từ phía sau; nhân vật chuẩn phản ứng bằng nét mặt.
- **Cảnh báo trước khi gửi**: cảnh có chức danh chính trị trong prompt hiện dòng ⚠ nói rõ lý do và cách sửa (không cảnh báo nếu cảnh là bàn / ghế trống). Dòng cảnh báo vũ khí của 1.7.3 cũng đã có bản tiếng Anh.
- **Nút «✎ Sửa prompt» ngay cạnh nhãn trạng thái trên mọi thẻ cảnh chưa xong** (kể cả «Đang xử lý»): mở ô sửa ngay trên thẻ. Cảnh chờ chạy: «Lưu» (lần chạy tới gửi prompt mới). Cảnh lỗi / bị gián đoạn: «Lưu» hoặc «Lưu và gửi lại ngay» (về hàng chờ, bấm Tiếp tục để chạy). Cảnh đang chạy: «Lưu và gửi lại ngay» dừng cảnh trong Muse rồi gửi lại đúng prompt mới. Bản prompt đã khóa cũng được đổi theo (ảnh tham chiếu giữ nguyên) và dấu vết gửi prompt cũ bị bỏ, nên «Tìm / tải video đã tạo» không còn tìm theo prompt cũ.
- Cảnh báo ⚠ và quy tắc dặn Muse chỉ áp dụng cho cảnh mới tạo; cảnh đã bị chặn nằm sẵn trong hàng đợi thì dùng nút «Sửa prompt» ở trên (hoặc «Tải video lên»). Chưa thử với Muse thật; chức danh/tên khác Muse vẫn có thể chặn.

## Update 1.7.6
- **Thêm truyện mới thì dọn tác vụ của truyện cũ.** Khi bạn bấm thêm câu chuyện mới vào hàng đợi, các truyện cũ **đã tạo xong hết clip VÀ đã xuất MP4 thành công** được bỏ khỏi danh sách (file clip đã tải vẫn còn trong thư mục, chỉ bỏ dòng trong hàng đợi). Truyện cũ xong clip mà chưa xuất MP4 hoặc còn cảnh dở **được giữ lại** (xóa là mất khả năng ghép trong app), và có thông báo nói rõ truyện nào được giữ.
- **Ô «Truyện» tự chuyển sang truyện vừa thêm**, nên nút «Xuất MP4» và dòng trạng thái luôn nói về truyện bạn vừa dán, không còn nằm ở truyện cũ.
- Mỗi truyện luôn là một nhóm riêng (thư mục và video riêng): truyện mới **không ghi đè và không nối vào** truyện cũ, và khi ghép/xuất chỉ ghép các cảnh của đúng truyện đang chọn.
- Chưa thử trên Windows thật (đã kiểm bằng test hàng đợi và thử giao diện với dữ liệu giả).

## Update 1.7.5
- **Tên video và thư mục truyện lấy theo tiêu đề** thay cho «Truyen-ngàygiờ». Ô «Tên video» có gõ thì dùng đúng tên đó; để trống thì lấy tên chủ đề (chế độ Cây trồng, Mẹo vặt, Lịch sử) hoặc dòng đầu kịch bản (dòng ngắn không kết thúc như một câu), còn không thì cắt gọn câu đầu tiên. Tên file video giữ nguyên dấu tiếng Việt (vd `Cô bé bán diêm.mp4`); thư mục không dấu (`Co-be-ban-diem`), trùng thì thêm -2, -3.
- **Phụ đề: 10 kiểu có sẵn** (Cổ điển, Vàng nổi bật, Truyền hình, Hộp đen, Bản tin, Điện ảnh, Truyện cổ tích, Hoạt hình, Neon, Tối giản), mỗi kiểu có hình xem trước, bấm là áp dụng rồi chỉnh thêm được.
- **Phụ đề: nhiều phông hơn.** Tự dò phông có trên máy trong danh sách gồm gần 50 phông thường gặp (chia nhóm, máy chưa có phông nào thì phông đó không hiện), cộng nút «Chọn file phông» để thêm phông .ttf / .otf / .woff của bạn (lưu lại, lần sau mở app tự có). Thêm: chữ đậm / nghiêng / IN HOA, độ dày viền, đổ bóng nhẹ hoặc phát sáng, màu và độ đậm của nền chữ.
- **Phụ đề: kéo thả vị trí** ngay trên khung xem trước (kéo gần giữa khung thì tự căn giữa, phím mũi tên chỉnh nhẹ, nút «Đặt lại vị trí»). Vị trí được lưu theo tỉ lệ khung hình nên dùng được cho cả video ngang và dọc.
- Chưa thử trên Windows thật: kiểu chữ của từng phông phụ thuộc phông máy bạn có; phông nào thiếu dấu tiếng Việt sẽ tự dùng phông dự phòng cho chữ có dấu.

## Update 1.7.4
- **Nút «Thử TK khác» trên thẻ cảnh đang chạy**: khi một tài khoản hết lượt tạo video, cảnh kẹt ở tài khoản đó, bấm nút này để dừng cảnh ở tài khoản hiện tại và gửi lại prompt sang tài khoản khác (cần chạy song song từ 2 tài khoản). Cảnh nhớ tài khoản vừa hỏng và tránh nó; nếu mọi tài khoản đều đã thử thì thử lại từ đầu. Chạy lần lượt cũng chọn tài khoản kế tiếp không nằm trong danh sách tránh.
- Trình duyệt / tài khoản rảnh không còn tự nghỉ khi tài khoản kia còn đang chạy cảnh. Trước đây, hết cảnh chờ thì tài khoản rảnh thoát, nên «Tạo lại ngay» chỉ gửi lại đúng tài khoản đang kẹt.
- **Nút «Tải video lên» trên thẻ cảnh chưa xong** (kể cả cảnh đang chờ Muse): tự tạo video cảnh đó ở nơi khác (vd đăng nhập tài khoản khác trên web Muse), rồi chọn file MP4 / WebM. Tool sao chép file (file gốc còn nguyên), đặt tên theo số cảnh (vd `039.mp4`) trong thư mục lưu và coi cảnh là đã xong để ghép phim như cảnh thường. Cảnh đang chờ thì được dừng ở Muse trước. File không phải MP4 / WebM đầy đủ bị từ chối.
- Chưa có tự phát hiện «hết lượt»: tool chưa biết Muse báo hết lượt bằng dòng chữ nào nên chưa tự chuyển. Hiện bấm tay nút «Thử TK khác». Chưa thử với Muse thật (đã kiểm bằng test hàng đợi và thử giao diện).

## Update 1.7.3
- **Tránh lời nhắc mà Muse từ chối («blocked by policy»)**: lệnh gửi Muse (chế độ Câu chuyện) có thêm quy tắc 9 «An toàn nội dung». Cảnh nhắc tới người thật thì prompt chỉ mô tả vai trò và ngoại hình chung (tên thật chỉ nằm ở lời đọc). Cảnh nhắc tới súng, đạn thì không cho ai cầm, giơ, ngắm, nạp hay bắn; thay bằng bản vẽ kỹ thuật, sơ đồ so sánh, tủ trưng bày bảo tàng hoặc người dẫn chuyện giới thiệu bằng lời. Cảnh khác viết như bình thường. Chế độ Quảng cáo giữ nguyên.
- Bảng cảnh báo trước khi gửi có thêm dòng khi prompt có vũ khí kèm động từ cầm / ngắm / bắn (súng, đạn, M16, AK, rifle, pistol…); từ «kiếm» không bị tính.
- Chưa thử với Muse thật: quy tắc dựa trên các dòng «blocked by policy» thấy trong nhật ký, Muse có thể còn chặn thêm thứ khác. Cảnh đã chia từ trước vẫn giữ prompt cũ: bấm chia cảnh lại hoặc sửa tay prompt đó.

## Update 1.7.2
- **Chế độ «Cây trồng phát triển» quay time-lapse thật**: mỗi clip cho thấy cây lớn dần ngay trên màn hình (hạt nứt, mầm nhú, thân vươn cao, lá bung, nụ, hoa nở, quả to rồi chín), máy quay cố định như đặt trên chân máy (không đẩy / lia / phóng to để giả vờ cây lớn). Trước đây lệnh gửi Muse cấm cây lớn lên trong clip (chỉ chuyển từ cảnh này sang cảnh sau) nên video chỉ là các cảnh cây to nhỏ khác nhau.
- Cuối clip của bước k phải khớp với ảnh đầu của bước k+1 (cùng chiều cao, số lá, nụ, hoa, quả) để ghép lại thành MỘT cây lớn liên tục. Ảnh đầu mỗi cảnh là hình thái cây ở ĐẦU giai đoạn.
- Chế độ này không còn lựa chọn chuyển động «nhẹ / đầy đủ» (ô lựa chọn ẩn ở chế độ Cây trồng). Mẹo vặt và Lịch sử giữ nguyên.
- Cảnh đã chia bằng luật cũ vẫn giữ prompt cũ: cần bấm chia cảnh lại rồi tạo lại clip.
- Chưa thử với Muse thật: đã kiểm bằng test đơn vị (109 test câu chuyện đạt). AI video có thể làm méo hình khi tua nhanh, nên thử một video ngắn trước.

## Update 1.7.1
- **Thanh % tiến trình luôn hiện** ở tab Kể chuyện, nằm ngoài các mục thu gọn (trước đây nằm trong mục «Giọng, phụ đề & xuất MP4», thu gọn lại là không thấy và bị ẩn khi tắt «Tự xuất MP4»). Tạo clip 0–85%, đọc giọng + edit khớp + nối MP4 85–100%, xong = 100% và ghi tên file video. Khi clip xong hết mà chưa ghép được video thì thanh dừng ở 85% kèm dòng hướng dẫn; ghép lỗi thì hiện lỗi ngay trên thanh.
- Chỉ là thanh báo tiến trình, không thêm nút hay khung nào khác; việc tự đọc giọng, edit khớp và xuất MP4 vẫn chạy như cũ.
- Chưa thử trên Windows thật: đã kiểm bằng giao diện Chromium thật với dữ liệu giả lập.

## Update 1.7.0
- **Chỉnh tốc độ đọc và âm lượng giọng đọc** (khung «Giọng, phụ đề & xuất MP4» → «Giọng kể»):
  - **Tốc độ đọc**: thanh trượt 0.5×–2× (mỗi nấc 0.05×), thay cho 4 mức cố định cũ; đổi tốc độ không đổi cao độ giọng. Giá trị đã lưu trước đây (0.9 / 1 / 1.15 / 1.3) vẫn dùng được.
  - **Âm lượng giọng đọc** (mới): 0–200% (mỗi nấc 5%), 100% = giữ nguyên như trước. Trên 100% có chặn đỉnh nên không vỡ tiếng; 0% là im lặng.
  - Nút **Đặt lại 1× / 100%**. Cả hai áp dụng cho **Nghe thử** và cho **xuất MP4** (kể cả tự xuất khi xong clip), được lưu lại cho lần mở sau.
  - Tiếng động gốc của clip (Nhỏ / Trung bình) tính theo độ to của giọng **sau khi đã chỉnh**, nên kéo âm lượng giọng lên/xuống thì tiếng gốc đi theo đúng mức «dưới giọng bao nhiêu dB».
- Chưa thử trên Windows thật / giọng thật: đã kiểm bằng FFmpeg thật (đo thời lượng và mức âm lượng sau khi chỉnh) và giao diện Chromium thật.

## Update 1.6.11

- **Nút «Tải video»** cạnh «Xuất MP4» / «Mở video» (hiện khi đã xuất xong): mở hộp «Lưu như…» (mặc định thư mục Downloads) để lưu một BẢN SAO video vào nơi bạn chọn, kèm file phụ đề .srt cùng tên nếu có (không ghi đè .srt đã tồn tại). Xong thì mở thư mục chứa bản vừa lưu. File gốc trong thư mục xuất giữ nguyên. «Mở video» vẫn mở thư mục chứa file gốc.

## Update 1.6.10

- **Âm gốc của clip mặc định TẮT.** Ô «Tiếng động gốc của clip» giờ mặc định là «Tắt»: video xuất ra chỉ có giọng kể, không còn tiếng động / nhạc / giọng lẫn trong clip Muse. Lựa chọn «Nhỏ» đã lưu từ bản cũ không còn được giữ (đổi sang khóa lưu mới) nên mọi máy đều về «Tắt»; muốn có lại âm gốc thì chọn «Nhỏ» (thấp hơn giọng kể 20 dB) hoặc «Trung bình» (12 dB). Cảnh không có giọng kể cũng im theo «Tắt».

## Update 1.6.9

- **Âm thanh gốc của clip giờ thật sự nhỏ hơn giọng kể.** Trước 1.6.8: «Nhỏ» chỉ nhân âm gốc với 0,25 so với CHÍNH clip đó; clip Muse to hơn giọng đọc thì vẫn át/ngang lời kể. Giờ khi xuất, app đo độ to (LUFS) của giọng đọc và của âm gốc từng cảnh rồi hạ âm gốc xuống THẤP HƠN giọng kể một mức cố định: **Nhỏ = 20 dB** (gần như chỉ còn nền), **Trung bình = 12 dB**, **Tắt** = không có âm gốc. Không bao giờ khuếch đại clip (clip vốn đã nhỏ hơn mức này thì giữ nguyên). Cảnh không có giọng kể vẫn giữ âm gốc như cũ; không đo được thì dùng tỉ lệ cũ (0,25 / 0,5).
- Đã đo bằng ffmpeg thật trên clip thử: Nhỏ → âm gốc thấp hơn giọng ≈ 19,4 dB, Trung bình ≈ 11,3 dB, Tắt → im (trước đó Nhỏ chỉ thấp hơn 6 dB khi clip to gấp đôi giọng).

## Update 1.6.8

- **Nút «Dừng cảnh này» và «Tạo lại ngay» trên thẻ cảnh ĐANG CHẠY.** Trước đây thẻ đang chờ Muse không có nút nào; một tab kẹt (vd «Đã thấy tin nhắn · chờ Muse phản hồi» hàng chục phút) thì tab đó đứng im, các tab còn lại chạy xong hết rồi vẫn phải chờ. Nay: **Dừng cảnh này** bỏ lượt chờ của riêng cảnh đó (có bấm Dừng trong Muse), cảnh thành «Bị gián đoạn» — sau đó vẫn có «Tìm / tải video đã tạo» (nếu Muse đã làm xong) hoặc «Gửi lại prompt»; **Tạo lại ngay** dừng rồi gửi lại prompt của cảnh đó ngay trên tab rảnh. Chỉ ảnh hưởng đúng cảnh được bấm: hàng đợi KHÔNG tạm dừng, các tab khác (đến 10 trình duyệt) chạy tiếp bình thường. Đợi lệnh dừng trong Muse xong mới nhả chỗ để lượt gửi sau không bấm nhầm vào cảnh mới.
- **Chờ này kéo dài tới khi nào?** Trước 1.6.8: không có giới hạn. Sau «Báo Muse chậm sau (phút)» (mặc định 15) app chỉ ghi «Muse chậm hơn thời gian dự kiến · vẫn giữ cảnh này» rồi chờ tiếp cho tới khi Muse trả kết quả hoặc bạn bấm Dừng (cố ý để không gửi trùng prompt). Từ 1.6.8 dòng đó có thêm gợi ý bấm hai nút trên. **Chưa** tự động dừng / gửi lại khi quá hạn (sẽ tốn thêm lượt tạo nếu Muse thật ra vẫn đang làm).
- Test: 6 test hàng đợi mới (dừng riêng một cảnh không tạm dừng hàng đợi; tạo lại gửi đúng 1 lần nữa; đợi lệnh dừng trong Muse xong mới trả chỗ; 10 trình duyệt song song; «Dừng» cả hàng đợi vẫn tạm dừng như cũ) + smoke giao diện với IPC giả. **Chưa thử với Muse thật** (không bấm nút Dừng thật của Muse được trong môi trường dựng).

## Update 1.6.7

- **Thanh tiến trình % cho mọi lượt tạo (không chỉ «Làm tự động»).** Trong khung «Âm thanh & xuất video» có thanh % và nhãn bước: tạo clip (0–85%), đọc giọng (85–92%), edit khớp + dựng (92–98%), nối MP4 (98–100%), rồi «Xong: tên-file.mp4». Ở khung Hàng đợi, cạnh thanh «N / M clip đã lưu» có thêm số % tổng.
- **Ẩn thao tác thủ công khi chạy tự động.** Khi ô «Tự đọc giọng, edit khớp và xuất MP4…» bật, lúc đang chạy nút «Xuất MP4» và dòng «Chạy hàng đợi cho xong rồi xuất» được ẩn; chỉ hiện lại khi xong (để xuất lại nếu muốn), khi kẹt (lỗi xuất / hàng đợi dừng) hoặc khi bạn bỏ chọn ô tự động. Truyện cũ đã xong từ trước vẫn có nút «Xuất MP4».
- Chưa làm: gộp luôn bước «Muse chia cảnh» và «Tạo clip» thành một nút cho tab Kể chuyện / Lịch sử / Mẹo vặt (hiện còn 2 lần bấm: chia cảnh → Tạo clip; từ lúc bấm «Tạo clip» trở đi mọi thứ tự chạy). Cây trồng đã có «Làm tự động» chạy từ viết bài đến MP4.
- Test: giao diện với IPC giả (thanh %, ẩn/hiện nút, % khớp số clip). **Chưa thử với Muse / giọng đọc thật.**

## Update 1.6.6

- **Chia ÍT cảnh hơn thật sự (sửa nguyên nhân gốc).** Muse Studio tính tiếng Việt đọc **14 ký tự/giây** (~2,9 từ/giây), còn AnimStudio tính **4,6 từ/giây** (~22 ký tự/giây) — chậm hơn ~1,5 lần so với giọng đọc thật. Vì tưởng lời đọc dài hơn thật nên app và Muse chia mỗi cảnh quá ít chữ (clip 10 giây chỉ chứa ~126 ký tự), ra nhiều cảnh thừa. Nay tiếng Việt tính **20 ký tự/giây** (hơi chậm hơn AnimStudio một chút để chừa lề): một clip 10 giây chứa ~180 ký tự. Kịch bản mẫu «10 phút» (`examples/`): trước **140 cảnh**, nay **~88 cảnh** (AnimStudio chia offline ra 82).
- Tốc độ này cũng dùng cho Mẹo vặt / Cây trồng / Lịch sử (độ dài lời đọc mỗi bước tính theo cùng tốc độ), nên lời mỗi bước dài hơn trước ~40% và video ra gần đúng số phút đã chọn thay vì ngắn hơn.
- **Tự đọc giọng, edit khớp và xuất MP4 áp dụng cho cả Cây trồng và Lịch sử** (không cần bật «Làm tự động»): xong hết clip của lượt là tự xuất (ảnh xong mà clip chưa xong thì chưa xuất). Có test riêng cho hai tab này.
- Lưu ý thật: số cảnh vẫn không thể thấp hơn tổng thời lượng lời đọc chia cho ~9 giây vì Muse chỉ tạo clip tối đa 10 giây. Tốc độ 20 ký tự/giây là **ước lượng**, chưa đo với giọng thật của bạn: nếu giọng bạn đọc chậm hơn, cảnh nào lời dài hơn clip sẽ giữ khung cuối (app báo trong ghi chú sau khi xuất) — khi đó báo mình để chỉnh lại tốc độ. Chưa thử với Muse thật.

## Update 1.6.5

- **Tạo xong hết clip là tự đọc giọng, edit khớp và xuất MP4 — giống tab «Vẽ» bên AnimStudio.** Trước đây chỉ chế độ «Làm tự động» (Cây trồng / Mẹo vặt / Lịch sử) mới tự xuất; tab «Kể chuyện» (và quảng cáo) tạo xong clip rồi dừng, phải bấm «Xuất MP4». Nay mọi chế độ: lượt nào đang chạy dở mà **xong hết clip** (kể cả khi bạn tự bấm «Chạy hàng đợi» hoặc «Chạy tiếp») thì app tự đọc giọng bằng giọng/tốc độ đang chọn, vẽ phụ đề, edit khớp (cắt phần thừa, giữ khung cuối khi lời dài hơn clip, âm thanh, tên, .srt) và xuất MP4, đúng tỉ lệ đã chọn lúc bấm tạo.
- Ô **«Tự đọc giọng, edit khớp và xuất MP4 khi tạo xong hết clip»** (trong khung «Giọng, phụ đề & xuất MP4», mặc định BẬT). Bỏ chọn nếu muốn tự bấm «Xuất MP4». Đổi giọng / phụ đề / tốc độ **trước khi** clip cuối xong để áp dụng cho lần tự xuất.
- Không xuất đúp: mỗi lượt chỉ tự xuất một lần. Lượt đã xong sẵn từ trước khi mở app (ví dụ truyện 211 cảnh đã tạo xong) **không** tự xuất — bấm «Xuất MP4» một lần cho lượt đó. Tắt ô rồi bật lại cũng không xuất bù lượt cũ.
- Test: kiểm thử UI với IPC giả (bật → tự gọi đọc giọng + dựng đúng một lần, đúng lượt, đúng thứ tự cảnh; tắt → không xuất; lượt xong sẵn → không xuất). **Chưa thử với Muse / giọng đọc thật trên máy bạn.**

## Update 1.6.4

- **Tab «Kể chuyện»: chia ÍT cảnh hơn, gộp theo ý như bên AnimStudio.** Nguyên nhân: câu lệnh gửi Muse chỉ ghi «tối đa 9 giây/cảnh», không có mục tiêu, lại dặn «tách khi đổi địa điểm», «tối đa 2–3 hành động» và «cảnh ngắn thì video ngắn» nên Muse hay chia mỗi câu / mỗi hành động một cảnh. Nay câu lệnh dặn: **mỗi cảnh nên dài gần 9 giây (ít nhất 6 giây với clip 10 giây)**, cứ gom tiếp câu kế khi còn vừa và cùng địa điểm, cùng thời điểm, cùng mạch ý; câu ngắn gộp với câu kề bên; chỉ kết thúc sớm khi đổi địa điểm, nhảy thời gian rõ rệt hoặc sang ý khác hẳn; thêm một hành động (2–4 mốc thời gian trong cùng clip) hay một câu thoại không phải lý do để tách cảnh.
- **App tự soát lại:** sau khi Muse chia, nếu có các cảnh liền nhau quá ngắn (dưới ~6 giây) mà gộp lại vẫn vừa một clip thì app **nhờ Muse gộp đúng những dải đó** (tối đa 4 lượt hỏi thêm mỗi phần; thanh tiến trình hiện «gộp N cảnh quá ngắn…»). Chỉ nhận bản mới khi **ít cảnh hơn** và đúng khuôn; Muse thấy thật sự đổi địa điểm / thời gian hoặc không chịu gộp thì giữ nguyên, không báo lỗi. Lời đọc vẫn là nguyên văn truyện.
- Không đổi: quảng cáo, Mẹo vặt, Cây trồng, Lịch sử (các chế độ này chia theo bước / theo ý riêng). Gồm cả sửa 1.6.3 (tỉ lệ nằm ở đầu prompt, ô «Tỉ lệ» ở Mẹo vặt…).
- Lưu ý thật: **số cảnh không thể thấp hơn tổng thời lượng lời đọc chia cho 9 giây** vì Muse chỉ tạo clip tối đa 10 giây (truyện đọc 30 phút thì ít nhất ~200 cảnh). Bản này chỉ làm cho cảnh dài gần đủ 9 giây thay vì vụn. Test chạy với trang chat Muse giả; **chưa thử với Muse thật**, nên Muse thật có nghe lời dặn gộp hay không cần bạn thử và báo lại.

## Update 1.6.3

- **Tỉ lệ khung hình nằm ngay ĐẦU prompt gửi Muse.** Trước đây app chỉ thêm một câu tỉ lệ ở CUỐI prompt nên Muse hay bỏ qua và tạo ra khung 3:4. Nay prompt **video** mở đầu bằng dòng tỉ lệ rõ ràng («Video khung DỌC 9:16 (toàn màn hình điện thoại).» / «Vertical 9:16 portrait video…»), prompt **ảnh** (Mẹo vặt, Cây trồng, Lịch sử) giữ động từ «Tạo ảnh…» mở đầu và có câu tỉ lệ ngay sau câu đầu («Ảnh khung DỌC 9:16…» / «Vertical 9:16 portrait image…»); câu tỉ lệ ở cuối vẫn giữ. Truyện tiếng Anh thì toàn bộ câu này bằng tiếng Anh. Gắn lại nhiều lần không bị nhân đôi.
- **Ô «Tỉ lệ» thấy ngay:** ở Mẹo vặt, Cây trồng và Lịch sử, ô «Tỉ lệ» nằm cạnh «Độ dài video» (trước đây nằm sâu bên dưới hoặc giấu trong «Tùy chọn thêm»).
- Lưu ý thật: app chỉ nhập chữ vào khung chat Muse nên **chưa chắc Muse nghe theo** câu tỉ lệ; chưa thử với Muse thật. Clip tạo từ ảnh thì theo khung của ảnh, nên prompt ảnh cũng đã có câu tỉ lệ. Nếu Muse vẫn ra 3:4, cần biết Muse chọn khung bằng nút nào trên giao diện để app bấm giúp.

## Update 1.6.2

- **Sửa lỗi «Làm tự động» bắt đầu lại từ đầu khi đang dừng giữa chừng:** trước đây dừng ở bước tạo ảnh rồi bấm lại thì app viết lại bài, chia lại cảnh và **thêm một lượt nữa vào hàng đợi (việc gấp đôi)**. Nay nút đổi thành **«▶ Chạy tiếp»** và làm tiếp đúng bước đang dừng: dừng ở tạo ảnh/clip thì chỉ chạy lại hàng đợi (các cảnh lỗi hoặc bị dừng chạy lại, cảnh đã xong giữ nguyên) rồi tự xuất MP4; clip xong hết mà chưa xuất thì chỉ xuất lại; dừng ở chia cảnh thì giữ bài đã viết và chỉ chia cảnh (không viết lại). Bấm «Chạy tiếp» nhiều lần cũng **không thêm trùng** việc vào hàng đợi. Bước đang dừng được nhớ cả khi tắt và mở lại app (theo đúng tên cây đang nhập).
- **«Làm lại từ đầu»:** nút riêng, chỉ hiện khi có việc dở; có hỏi lại vì viết bài mới và thêm một lượt mới vào hàng đợi sẽ tốn thêm lượt Muse (lượt dở cũ vẫn nằm trong hàng đợi).
- **Thấy được lý do dừng:** khi dừng, thanh tiến trình hiện thêm một dòng lý do thật (ví dụ Muse báo hết lượt, chia cảnh lỗi, clip lỗi) thay vì chỉ «Đã dừng».
- **Thêm nhiều giọng đọc:** chuyển từ bản Anim sang: **toàn bộ giọng Microsoft miễn phí** (khoảng 200+ giọng, hơn 70 ngôn ngữ; danh sách mới nhất lấy trực tiếp từ Microsoft khi có mạng, lưu 3 ngày, có sẵn bản dự phòng khi không có mạng; nút làm mới danh sách) và **25 giọng Việt có sẵn của VieNeu** (không cần mẫu giọng). Danh sách giọng chia nhóm theo ngôn ngữ. Giọng Azure trả phí của Anim **chưa** chuyển sang.
- Lưu ý thật: test chỉ chạy với trang chat giả, máy chủ cục bộ, Electron giả và ffmpeg thật; **chưa thử với Muse thật, Edge TTS/VieNeu thật hay máy Windows thật.** Việc «chạy tiếp» dựa trên trạng thái hàng đợi của app; nếu Muse trả lỗi lạ thì dòng lý do sẽ hiện nguyên văn để bạn biết.

## Update 1.6.1

- **Cây trồng phát triển chạy hoàn toàn tự động:** gõ tên cây (tiếng Việt hoặc tiếng Anh đều được; lời đọc, phụ đề và prompt mặc định bằng **tiếng Anh**) rồi bấm một nút **«Làm tự động»**. Muse viết bài → chia cảnh → thêm vào hàng đợi → tạo ảnh + clip từng cảnh → khi mọi clip xong, app tự **«Xuất MP4»** (giọng đọc, phụ đề, nối cảnh như nút Xuất MP4). Không còn hộp xác nhận ở giữa. Chỉ hiện **một thanh tiến trình %** gọn; bài, danh sách cảnh và nút phân tích được ẩn (tỉ lệ khung hình và phong cách nằm trong «Tùy chọn thêm»). Bỏ tick «Tự động làm hết» nếu muốn xem lại từng bước như trước.
- **Cảnh vẫn đồng bộ:** mỗi cảnh giữ lời đọc, phụ đề và clip của chính nó; xuất MP4 ghép đúng thứ tự cảnh như cũ. Muse chia cảnh dở dang thì app tự «Phân tích tiếp» tối đa 3 lần. Hàng đợi dừng (lỗi hoặc bạn bấm Dừng) mà còn clip chưa xong thì thanh báo rõ «còn N cảnh» và **không tự xuất**; chạy tiếp hàng đợi rồi bấm Xuất MP4. Đổi sang tab khác giữa chừng thì chạy tự động dừng ở bước đó và báo.
- **Lịch sử minh họa dài đến 180 phút** (kênh 2–3 giờ): chọn 15, 20, 30, 45, 60, 90, 120 hoặc 180 phút; bài dài được Muse viết từng phần (mỗi phần biết mình đang ở đâu trong bài, không tóm tắt vội); lỗi giữa chừng thì giữ lại phần đã viết. Bài dán sẵn dài bao nhiêu cũng được, số cảnh tự theo độ dài bài. Lưu ý: 180 phút ≈ 1350 cảnh = 2700 lượt Muse, có thể chạy nhiều giờ đến nhiều ngày; bấm Dừng rồi chạy tiếp được.
- **«Kiểu hình» cho Lịch sử:** chọn «Tranh hoạt hình phẳng» (mặc định, như 1.6.0) hoặc **«Ảnh phim tư liệu chân thực (màu phục chế)»**: Muse tạo khung phim như phim hoặc ảnh cũ được phục chế màu (hạt phim mịn, màu trầm hợp thời kỳ) rồi cho chuyển động nhẹ. Người trong ảnh là người vô danh đúng thời kỳ; app dặn Muse không dựng chân dung như ảnh thật của nhân vật lịch sử có thật (đây là cảnh dựng lại để minh họa).
- Lưu ý thật: test chỉ chạy với trang chat giả, máy chủ cục bộ và ffmpeg thật; **chưa thử với Muse thật hay máy Windows thật.** Muse vẽ mỗi ảnh riêng nên nhân vật hoặc khuôn mặt giữa các ảnh có thể hơi khác nhau, nhất là kiểu ảnh phim chân thực; cảnh nào lệch thì sửa prompt rồi «Tạo lại».

## Update 1.6.0

- **Chế độ mới thứ 5: «Lịch sử minh họa»** (nút cạnh «Cây trồng phát triển») cho video kể lịch sử hoặc văn hóa bằng **tranh hoạt hình phẳng có chuyển động nhẹ**, kèm giọng đọc và phụ đề. Dùng đúng quy trình của Mẹo vặt: nhập chủ đề (hoặc dán sẵn bài vào ô) → Muse viết bài và chia cảnh → mỗi cảnh Muse vẽ **một tranh hoạt hình phẳng** rồi làm **clip chuyển động nhẹ** từ chính tranh đó → bấm «Xuất MP4» để app tự thêm giọng đọc, phụ đề và nối thành video.
- **Nhân vật dẫn chuyện lặp lại:** ô «Nhân vật dẫn chuyện» (mô tả, và ảnh tham chiếu nếu có) được chốt thành một mô tả cố định và nhắc lại ở khoảng một nửa số cảnh; ảnh tham chiếu được gắn vào các việc ảnh để nhân vật giữ nguyên. Lời dặn Muse riêng cho lịch sử: đúng sử và tôn kính (không bịa chi tiết, không cảnh máu me, không chữ trong tranh), trang phục và kiến trúc đúng thời kỳ, cùng một phong cách vẽ ở mọi cảnh, clip chỉ chuyển động nhỏ, chậm (máy quay đẩy/lia, nhân vật chớp mắt hay đổi tư thế, cờ bay).
- Độ dài chọn 1, 2, 3 (mặc định), 5 hoặc 10 phút; mỗi cảnh tốn 2 lượt Muse (ảnh + clip); số lượt hiện ngay dưới ô chọn. Tiêu đề, độ dài và nhân vật dẫn chuyện được nhớ **riêng** với các chế độ khác.
- **Sửa lỗi các tab chạy chung nhau:** trước đây tiến độ «Phần 2/7 · Muse đang viết…» và nút «Dừng phân tích» hiện ở mọi tab. Nay **mỗi tab độc lập**: có kịch bản, tỉ lệ, nhân vật, phong cách và các cảnh đã chia **riêng**; đổi tab không xóa gì và không hỏi lại. Muse chỉ làm được một việc một lúc (chung một cuộc chat) nên chỉ **tab đang chạy** thấy tiến độ và nút Dừng; các tab khác báo «Muse đang bận ở tab …», và khi xong có thông báo «Muse đã xong ở tab …».
- **Giao diện gọn hơn:** các ô ít dùng nằm trong mục thu gọn **«Tùy chọn thêm»** (số giây mỗi ảnh, ngôn ngữ lời đọc, chuyển động clip, prompt tiếng Anh/Việt) và **«Kiểu chữ phụ đề»** (phông, cỡ, màu, vị trí, xem trước). Mỗi cảnh chỉ hiện **lời đọc**; prompt ảnh và prompt chuyển động nằm trong mục «Prompt ảnh và chuyển động (sửa nếu cần)», tự mở khi cảnh có cảnh báo cần sửa. Cách chạy, số lượt Muse và kết quả không đổi.
- Lưu ý thật: Muse vẽ mỗi ảnh riêng từ chữ mô tả nên nhân vật dẫn chuyện giữa các ảnh có thể **hơi khác nhau**; cảnh nào lệch thì sửa prompt ảnh rồi «Tạo lại». Test chỉ chạy với trang chat giả, máy chủ cục bộ và ffmpeg thật; **chưa thử với Muse thật hay máy Windows thật.**

## Update 1.5.0

- **Chế độ mới thứ 4: «Cây trồng phát triển»** (nút cạnh «Mẹo vặt») cho video 7–10 phút theo dõi MỘT cây trồng trong chậu: **chuẩn bị chậu và đất → gieo hạt → nảy mầm → cây con → chăm sóc → ra hoa → đậu quả → quả chín, thu hoạch**. Dùng đúng quy trình của Mẹo vặt: nhập loại cây hoặc tiêu đề (ví dụ «Trồng cà chua trong chậu từ hạt đến khi ra quả»), Muse viết bài theo từng bước rồi chia cảnh, bạn xem/sửa, mỗi bước tạo một ảnh chụp thật rồi cho ảnh đó chuyển động thành clip, thêm lời đọc, phụ đề và nối thành MP4.
- Độ dài chọn **7, 8, 9 hoặc 10 phút** (mặc định 8 phút, mỗi ảnh 10 giây → 48 cảnh; 10 phút = 60 cảnh). Tối đa 100 cảnh. Mỗi cảnh tốn 2 lượt Muse (ảnh + clip) nên 10 phút là khoảng 120 lượt; số lượt hiện ngay dưới ô chọn. Bài được viết theo lượt ≤ 16 mục nối tiếp như Mẹo vặt.
- **Lời dặn Muse riêng cho cây trồng:** đủ các giai đoạn theo thứ tự thật (chuẩn bị chậu/đất/dụng cụ, gieo hạt, nảy mầm và cây con, chăm sóc, ra hoa và đậu quả, quả lớn/chín/thu hoạch), mỗi bước nêu mốc thời gian từ lúc gieo («Sau mười ngày», «Tuần thứ sáu»…) và hình dạng thấy được của cây; đúng sinh học (lá mầm trước lá thật, hoa trước quả, quả xanh trước khi chín); dùng «khoảng», không bịa năng suất hay hiệu quả, không hứa chắc ra quả; phân bón/thuốc chỉ nói chung chung theo bao bì, không pha trộn hóa chất. Chưa nêu loại cây thì Muse chọn một cây ăn quả trồng chậu dễ trồng (cà chua, ớt, dưa leo…).
- **Ảnh giữ cùng một chậu:** dòng «NHÂN VẬT» chốt một mô tả cố định (loài cây, chậu, đất, chỗ đặt, hướng nắng, góc máy và khoảng cách) và được nhắc lại trong ảnh của mọi cảnh; chỉ cây (và tay) đổi theo giai đoạn. Clip chỉ chuyển động nhẹ (lá đung đưa, ánh nắng dịch chuyển, giọt nước, máy quay đẩy chậm), **không cho cây lớn lên hay nở hoa ngay trong clip** vì video AI dễ méo hình: sự phát triển hiện ra khi chuyển từ cảnh này sang cảnh sau. Ô «Chuyển động clip» và «Prompt gửi Muse» (tiếng Anh mặc định) dùng như Mẹo vặt.
- Tiêu đề, độ dài và số giây của «Cây trồng phát triển» được nhớ **riêng** với «Mẹo vặt». Giao diện tiếng Việt và tiếng Anh đều có.
- Lưu ý thật: mỗi ảnh do Muse vẽ riêng từ chữ mô tả nên chậu và cây giữa các ảnh có thể **hơi khác nhau**; cảnh nào lệch thì sửa prompt ảnh rồi «Tạo lại». Test chỉ chạy với trang chat giả và máy chủ cục bộ; **chưa thử với Muse thật hay máy Windows thật.**

## Update 1.4.6

- **Mẹo vặt: chuyển động clip «nhẹ, ổn định» (mặc định).** Video AI của Muse hay méo hình, giật khi phải vẽ tay hoặc dụng cụ làm thao tác phức tạp (cắt, thái, vắt, đổ, trộn, lau, xoay…). Nay app dặn Muse viết prompt chuyển động chỉ gồm MỘT chuyển động nhỏ, chậm (máy quay đẩy vào chậm hoặc lia nhẹ, hơi nước bay, ánh sáng đổi nhẹ, tay đưa vào khung chậm rãi), cấm thao tác nhanh hay làm đổi vật, giữ đúng hình dạng/màu/số lượng vật, tay đủ năm ngón. Vì clip chuyển động nhẹ, **ảnh** được dặn chọn đúng khoảnh khắc nổi bật của bước (đang làm hoặc vừa làm xong) để chính ảnh thể hiện thao tác; hành động do lời đọc kể.
- Ô mới **«Chuyển động clip»** trong khung Mẹo vặt: «Nhẹ, ổn định (ít méo hình)» (mặc định) hoặc «Theo từng thao tác (dễ méo)» (kiểu cũ của 1.4.x). Số cảnh, số lượt Muse, mốc giờ và thẻ số câu không đổi; app vẫn tự cắt/giữ khung, thêm lời đọc, phụ đề và nối thành MP4 như trước.
- **Prompt gửi Muse bằng tiếng Anh (mặc định).** Ô mới **«Prompt gửi Muse»**: «Tiếng Anh (tối ưu cho Muse)» hoặc «Tiếng Việt». Ở chế độ tiếng Anh, Muse viết **prompt ảnh** («Create a photorealistic photo of…», góc máy, ống kính, ánh sáng, «No text, numbers, logos or watermarks») và **prompt chuyển động** (mốc «0–3 s [line 5]: …») bằng tiếng Anh; mọi câu app tự thêm (ảnh là khung hình đầu, tỉ lệ khung hình, cấm chữ trong ảnh, cấm tiếng) cũng bằng tiếng Anh, không trộn tiếng Việt. Lời đọc, phụ đề và giọng vẫn là tiếng Việt như bạn chọn. Prompt chuyển động luôn kết bằng câu dặn «Realistic, physically plausible motion at natural speed… no extra hands, no morphing, no new objects, no cuts…».
- Chỉ đổi lời dặn Muse nên **không xoá được hết lỗi AI**: Muse vẫn có thể làm méo. Cảnh nào méo thì bấm «Tạo lại» cho cảnh đó. **Chưa thử với Muse thật.**

## Update 1.4.5

- **Sửa nút «Tìm / lưu ảnh đã tạo» (tab Tạo ảnh và ảnh của Mẹo vặt).** Nút này lưu lại ảnh Muse đã tạo mà không gửi lại prompt. Trước đây, nếu chat có **nhiều tin nhắn trùng prompt** (thử lại nhiều lần) và dấu cũ đã mất (tải lại trang, Muse dựng lại tin nhắn), nút báo «Có nhiều tin nhắn trùng prompt nhưng ID cũ đã thay đổi» và không lưu gì. Nay với **ảnh**, app lấy bản **mới nhất** của prompt đó và chỉ lấy ảnh nằm ngay sau nó; không bao giờ lấy ảnh trả lời cho bản cũ hơn. Nếu bản mới nhất chưa có ảnh thì báo chưa thấy ảnh. Việc lưu vẫn chuột phải → «Tải xuống» như 1.4.4. Video giữ nguyên quy tắc chặt cũ.
- Thử bằng trang chat giả trong Chromium thật: 3 bản trùng prompt, mất dấu cũ, bản mới nhất có ảnh / chưa có ảnh. **Chưa thử với Muse thật.**

## Update 1.4.4

- **Lưu ảnh bằng đúng thao tác của bạn: chuột phải vào ảnh → «Tải xuống».** Từ bản 1.4.0 app chỉ đọc ảnh đang hiện trong chat (có thể là bản thu nhỏ). Nay app **bấm chuột phải vào ảnh của đúng cảnh, chọn dòng «Tải xuống»** (menu: emoji, Trả lời, Chia sẻ, Sao chép, Tải xuống) rồi lưu file Muse đưa ra, giống cách tải video. Chỉ bấm đúng dòng có chữ «Tải xuống» nằm trong menu vừa mở; không bấm nút «Tải xuống» nào khác trong trang. Ảnh được kiểm tra bằng byte đầu (PNG/JPG/WEBP/GIF) trước khi lưu; nếu file tải về không phải ảnh thì không lưu. Nếu menu không dùng được, app mới quay lại cách cũ (đọc ảnh đang hiện) và thẻ ghi rõ.
- **Sửa lỗi kẹt «Đã thấy tin nhắn · chờ Muse phản hồi» mà không tải gì.** Khi chat Muse đã có **nhiều tin nhắn trùng prompt** (do thử lại nhiều lần) và Muse **dựng lại các tin nhắn** lúc có ảnh, app không còn nhận ra tin nhắn mình vừa gửi nên đứng chờ mãi, không bao giờ tới bước tải. Nay app đếm số tin nhắn giống prompt **trước khi gửi**, và tin nhắn vừa gửi là bản đứng ngay sau số đó. Nếu vẫn không khôi phục được, thẻ ghi «thấy N tin nhắn giống prompt, lúc gửi có M».
- Thử bằng trang chat giả trong Chromium thật: 1 hoặc 3 prompt trùng trong lịch sử + Muse dựng lại toàn bộ dòng; menu chuột phải kiểu ảnh chụp của bạn (5 dòng), menu 4 dòng, trang chỉ nhận chuột phải thật, câu trả lời có 2 ảnh (tải đúng ảnh thứ hai), dòng «Tải xuống» sai vị trí không bao giờ bị bấm, nút «Tải xuống» khác trong trang không bị đụng; luồng Electron giả: ảnh lưu qua menu, rơi về cách cũ khi menu hỏng hoặc file tải về là trang web.
- **Chưa thử với Muse thật.** Nếu Muse mở ảnh ở tab mới thay vì tải file, hoặc menu khác ảnh chụp, thẻ sẽ ghi lý do rồi dùng cách cũ.

## Update 1.4.3

- **Sửa tiếp lỗi «có ảnh trong chat Muse mà vẫn không tải về».** Bản 1.4.2 chỉ sửa kích thước ảnh. Lần này tìm thêm một nguyên nhân nữa: app bỏ qua ảnh nếu chú thích (alt) hoặc đường dẫn của ảnh có chữ «logo», «icon», «avatar» hay «emoji». Prompt ảnh của Mẹo vặt có câu «không chữ, không số, **không logo**, không hình mờ», nên nếu Muse ghi lại prompt đó làm chú thích thì ảnh bị loại nhầm. Nay các từ đó chỉ dùng để loại ảnh **nhỏ** (dưới 140 px, đúng là biểu tượng hoặc avatar), ảnh cỡ kết quả thì luôn được nhận.
- **Thẻ nói rõ vì sao chưa nhận ảnh**: ví dụ «thấy 1 ảnh nhưng chưa nhận: quá nhỏ (70×70 px, tối thiểu 80)», «giống biểu tượng hoặc avatar», «đang ẩn», «nguồn ảnh lạ». Nếu vẫn kẹt, chụp dòng này gửi lại là biết sửa đúng chỗ.
- Thử bằng một trang chat giả dựng giống ảnh chụp chat Muse của bạn (không có thuộc tính đánh dấu tin nhắn): 3 kiểu bố cục × có/không chú thích «logo» × có tin nhắn cũ trùng prompt, Muse gửi lại prompt hai lần, đường dẫn ảnh có chữ «logo» (18 trường hợp). Bản 1.4.0 và 1.4.1 đều không nhận ảnh nào.
- **Chưa thử với Muse thật.** Nếu vẫn không tải được ảnh, nguyên nhân còn lại nằm ở cách Muse dựng ảnh trong trang mà em chưa thấy; dòng chữ trên thẻ sẽ cho biết.

## Update 1.4.2

- **Sửa lỗi «có ảnh trong chat Muse mà app không tải về».** Muse hiện ảnh vừa tạo dưới dạng **ảnh thu nhỏ rộng khoảng 220 px**, nên ảnh 16:9 chỉ cao khoảng 124 px. App từ trước đến nay chỉ nhận ảnh hiển thị cao và rộng ít nhất 150 px, nên **không bao giờ nhận ra ảnh 16:9** (thẻ cứ ghi «Đã thấy tin nhắn · chờ Muse phản hồi»). Nay mức tối thiểu là 80 px (ảnh thật nhỏ hơn vẫn bị bỏ qua để không nhầm với biểu tượng) và kích thước thật của ảnh tối thiểu 96 px. Lỗi này nằm ở cả «Tạo ảnh» lẫn bước ảnh của «Mẹo vặt».
- Nếu vẫn có ảnh quá nhỏ, thẻ nay ghi rõ lý do, ví dụ «thấy 1 ảnh nhưng quá nhỏ (70×70 px, tối thiểu 80)», thay vì chỉ chờ mãi.
- **Muse hiện cùng một prompt hai lần** (lần đầu báo «Không xác nhận là đã gửi», rồi gửi lại): với **ảnh**, phản hồi sau bản gửi lại vẫn tính là của prompt này (trước đây có thể bị coi là «sau tin nhắn khác»). Tin nhắn khác nội dung vẫn chặn như cũ; video và việc tiếp tục tác vụ cũ vẫn từ chối đoán khi có hai tin trùng.
- **Chưa thử**: chỉ thử với trang chat giả và Chromium thật, chưa với Muse thật. **Chưa biết** ảnh Muse hiển thị trong chat có phải bản đầy đủ hay chỉ bản thu nhỏ: app lưu đúng ảnh Muse đưa ra (ưu tiên đường dẫn ảnh gốc nếu ảnh nằm trong liên kết), nên hãy mở thử một file đã lưu xem kích thước.

## Update 1.4.1

- **Mẹo vặt: chỉ cần nhập TIÊU ĐỀ.** Bản 1.4.0 bắt phải tự dán cả mẹo vào; nay trong chế độ «Mẹo vặt» có ô «Bạn muốn hướng dẫn mẹo gì?» cùng ba ô chọn: **Độ dài video** (1, 2, 3, 5 hoặc 10 phút), **Mỗi ảnh chuyển động** (6, 8 hoặc 10 giây) và **Ngôn ngữ lời đọc** (Tiếng Việt hoặc English). Bấm **«Muse viết mẹo và chia cảnh»**: Muse viết mẹo theo từng bước (1 mở đầu + các bước + 1 kết), mẹo hiện trong ô để bạn sửa, rồi app **tự chia cảnh ngay** (không phải bấm thêm). Xem lại cảnh rồi bấm «Tạo ảnh + clip» như cũ: mỗi bước một ảnh chụp thật, rồi ảnh đó chuyển động thành clip. Ô «Đã có sẵn mẹo? Dán vào đây» vẫn dùng được nếu bạn có mẹo sẵn.
- Số cảnh = độ dài video chia số giây mỗi ảnh (ví dụ 2 phút, 8 giây → 15 cảnh = 1 mở đầu + 13 bước + 1 kết; tối đa 80 cảnh). Dòng dưới ô chọn cho biết số ảnh, số clip và số lượt Muse sẽ dùng.
- **Cách Muse được dặn viết**: mỗi bước là một thao tác nhìn thấy được và chụp được thành một ảnh; độ dài mỗi bước vừa số giây đã chọn; không bịa số liệu, nghiên cứu, thương hiệu hay hiệu quả; không nói chữa bệnh; nhắc an toàn khi có hóa chất, điện, nhiệt, dao kéo; không hướng dẫn trộn chất tẩy rửa. Mẹo dài viết thành nhiều lượt (mỗi lượt ≤ 16 mục), lượt sau được xem phần đã viết để nối tiếp. Mỗi bước bắt đầu bằng «Bước k:» để bước chia cảnh luôn mở cảnh mới ở đó. App soát đủ bước và độ dài; thiếu bước thì hỏi Muse lại một lần, vẫn thiếu thì báo bước nào thiếu; thiếu quá nửa thì báo lỗi.
- **Chưa làm**: bước «soát sự thật» riêng như TipStudio (một lượt Muse thứ hai đọc lại mẹo để sửa câu sai). Hiện chỉ có lời dặn «đúng sự thật, an toàn» trong câu lệnh viết mẹo, nên **bạn nên đọc lại mẹo** trước khi tạo ảnh.
- **Chưa thử**: chỉ thử với Muse giả (trang chat giả, Chromium thật) và giao diện giả lập. **Chưa biết** Muse thật có viết đúng khuôn «Bước k:» và đúng độ dài mỗi bước không, mẹo Muse viết có đúng sự thật không, chia mẹo nhiều lượt có liền mạch không, cũng như mọi điều đã nêu ở bản 1.4.0 (ảnh chụp thật, ảnh → clip). Chưa chạy trên máy Windows thật.

## Update 1.4.0

- **Chế độ mới «Mẹo vặt»** (tab Kể chuyện, nút «Mẹo vặt» cạnh «Kể chuyện» và «Quảng cáo sản phẩm»; làm cho dùng cá nhân). Dán một mẹo vặt, mỗi bước một vài câu ngắn, theo thứ tự. Muse đọc cả mẹo, chia **mỗi bước thành một cảnh**, và viết cho mỗi bước hai prompt: **prompt ảnh** (ảnh chụp thật, khung hình đầu của bước, có tỉ lệ đã chọn và câu cấm chữ trong ảnh) và **prompt chuyển động** (mốc giờ kèm số câu như bản 1.3.5, giữ nguyên bối cảnh và đồ vật của ảnh). Bấm «Tạo ảnh + clip»: tool **tạo hết ảnh trước** (lưu ở `KeChuyen/<truyện>/anh/001.png, 002.png…`), rồi mỗi clip được gửi lên Muse **kèm đúng ảnh của bước đó** (ảnh thành video chuyển động). Sau đó giọng đọc, phụ đề, tự edit và «Xuất MP4» chạy như tab Kể chuyện (chỉ ghép các clip; ảnh không bị ghép). Nếu Muse trả nhiều ảnh cho một prompt ảnh thì ảnh đầu tiên làm khung hình đầu của clip (các ảnh còn lại vẫn được lưu cạnh, đánh số _2, _3…). Chế độ này không dùng nhân vật hay ảnh tham chiếu; các bước giữ đồng nhất nhờ một mô tả cố định về nơi làm và đồ vật chính được nhắc lại trong prompt ảnh của mọi bước.
- **Ảnh trước, clip sau, và dừng sớm nếu ảnh hỏng.** Việc clip chỉ chạy khi ảnh cùng số bước đã lưu xong. Một ảnh lỗi thì hàng đợi dừng ngay, **chưa tốn lượt làm clip nào**; bấm Tiếp tục thì làm lại ảnh đó rồi mới đến clip. Chạy song song nhiều tài khoản: tài khoản rảnh đợi ảnh đang tạo, không bao giờ gửi clip trước khi có ảnh. Nếu tạo lại ảnh của một bước rồi bấm «Tạo lại» ở clip của bước đó thì clip dùng ảnh mới.
- **Mỗi bước tốn 2 lượt Muse** (1 ảnh + 1 clip), nên hộp xác nhận nói rõ số ảnh và số clip. Muse không bị hỏi bước đọc hiểu riêng cho mẹo (đỡ một lượt); nếu Muse quên dòng ẢNH ở một bước thì app hỏi lại đúng bước đó, không tự bịa ảnh thay Muse.
- **Chưa thử**: chưa chạy với Muse thật, nên **chưa biết** Muse có làm đúng khuôn «ẢNH:» và «PROMPT:», ảnh chụp thật có bị méo tay hoặc đồ ăn không, mô hình ảnh→video có giữ đúng ảnh và làm đúng thao tác của bước (cắt, đổ, vắt…) hay chỉ làm hình lay động, và các ảnh của các bước có thật sự cùng một bếp, cùng một cái thớt không (chỉ dựa vào mô tả cố định trong prompt, không có ảnh chung). Chỉ kiểm bằng Muse giả, Chromium thật, và app chính giả lập (Electron giả); chưa chạy trên máy Windows thật ngoài bản build CI.

## Update 1.3.6

- **Truyện tiếng Anh (hoặc ngôn ngữ khác tiếng Việt): prompt gửi video không còn lẫn tiếng Việt.** Muse vốn được dặn viết PROMPT cùng ngôn ngữ với truyện; nhưng câu khóa hình dạng do app tự thêm vào vẫn là tiếng Việt. Nay app viết câu khóa bằng tiếng Anh khi truyện không phải tiếng Việt (truyện tiếng Việt giữ nguyên). Thẻ số câu của bản 1.3.5 nhận thêm «[sentence 5]» / «[line 5]» (Muse hay dịch chữ «câu»), vẫn được kiểm và vẫn bị bỏ trước khi gửi video; Muse cũng được dặn giữ nguyên chữ «câu» trong thẻ.
- **Tỉ lệ khung hình đã chọn (16:9, 9:16 hoặc 1:1) luôn có trong prompt gửi video.** Trước đây tỉ lệ chỉ được nói với Muse, còn prompt Muse viết ra có ghi tỉ lệ hay không tùy Muse. Nay app tự thêm một câu («Tỷ lệ khung hình video: 9:16 (dọc).» hoặc «Video aspect ratio: 9:16 (vertical).») vào mọi prompt Muse viết, trước câu khóa hình dạng và câu cấm tiếng; Muse đã tự ghi tỉ lệ thì không thêm lần nữa. Tỉ lệ này cũng quyết định khung hình khi xuất MP4 (1920×1080, 1080×1920, 1080×1080).
- **Chưa thử**: chưa chạy truyện tiếng Anh với Muse thật; chưa biết mô hình tạo video có theo câu tỉ lệ trong prompt hay chỉ theo ảnh tham chiếu / cài đặt riêng của Muse. Các prompt mẫu do app ghép khi Muse bỏ sót câu vẫn là tiếng Việt.

## Update 1.3.5

- **Kiểm tra chuyển động của từng cảnh có khớp thứ tự lời đọc không.** Muse được dặn ghi số câu ngay sau mỗi mốc giờ, dạng «0–3 giây [câu 5]: …». App tự soát: các mốc có đi đúng thứ tự câu không, mỗi câu của cảnh có ít nhất một mốc không, có mốc nào nhắc câu ngoài cảnh không, mốc giờ có tăng dần và nằm trong độ dài video không, prompt có chia mốc giờ không. Cảnh nào đảo thứ tự, thiếu câu hoặc nhắc câu ngoài cảnh thì app **hỏi lại Muse đúng cảnh đó một lần** (kèm lỗi cụ thể), chỉ nhận bản mới khi không tệ hơn bản cũ; hỏi xong vẫn lệch thì giữ bản cũ và hiện ⚠ ở từng cảnh cùng một dòng ghi chú. Thẻ «[câu N]» hiện trong ô prompt để bạn thấy mốc nào ứng với câu nào, và **được bỏ tự động trước khi gửi tạo video**. Muse không ghi số câu thì không có gì để kiểm, app không hỏi lại thêm (chỉ cảnh báo nhẹ nếu cảnh từ 4 giây mà prompt không chia mốc giờ).
- **Chưa thử**: chỉ kiểm bằng Muse giả (29 kịch bản phân tích, trong đó 3 kịch bản mới cho chuyển động) và Chromium thật. Chưa biết Muse thật có ghi số câu đúng khuôn không. App chỉ kiểm được **thứ tự và độ đủ của các mốc**, không kiểm được việc hình Muse hay mô hình video vẽ ra có đúng nghĩa câu hay không; chuyển động thật trong clip vẫn phải xem bằng mắt.

## Update 1.3.4

- **Khóa hình dạng dùng được cho mọi kiểu nhân vật, không riêng hoạt hình.** Bản 1.3.3 viết câu khóa thiên về hoạt hình (có câu «không giống người thật»), nên sẽ cản nếu ảnh tham chiếu là người thật hoặc con vật. Nay khóa theo đúng kiểu của ảnh: chuẩn là người que thì mọi người là người que; là **người thật** thì mọi người là người thật; là **con vật** hoạt hình thì mọi nhân vật cùng kiểu đó. Chỉ được khác màu và kiểu quần áo, giới tính, kiểu tóc hoặc bộ lông, phụ kiện, chiều cao, và loài nếu truyện nói rõ. Ô «Hình dạng nhân vật chuẩn» nhận mọi mô tả (ví dụ «người thật, ảnh chụp», «mèo hoạt hình 3D», «thú nhân hóa kiểu tranh minh họa»).
- **Chưa thử**: người thật và con vật chưa chạy với Muse thật, cũng chưa biết mô hình tạo video có từ chối ảnh người thật không; mặt người phụ không giữ được y hệt giữa các cảnh (chỉ nhân vật chính có ảnh tham chiếu gắn vào mọi cảnh, người phụ chỉ được dặn «cùng kiểu»).

## Update 1.3.3

- **Khóa hình dạng nhân vật (tab Kể chuyện).** Lỗi trước đó: nhân vật trong ảnh tham chiếu là đầu tròn trắng áo hoodie đen, nhưng người thứ hai trong cảnh lại thành người thật hoặc anime (có clip nhân vật chính còn bị đổi thành đầu trọc). Nay nhân vật trong ảnh tham chiếu (và/hoặc kiểu bạn ghi ở ô mới **«Hình dạng nhân vật chuẩn»**, ví dụ «người que, đầu tròn trắng») là chuẩn của MỌI nhân vật: người khác phải cùng hình dạng, tỉ lệ, kiểu đầu và mặt, kiểu vẽ, chỉ khác màu và kiểu quần áo, giới tính, tóc, phụ kiện, chiều cao. Hai chỗ khóa: (1) lệnh đọc hiểu và lệnh chia cảnh gửi Muse dặn như vậy và cấm tả người thật; (2) **app tự gắn một câu khóa vào cuối MỌI prompt** (trước câu cấm tiếng), kể cả khi Muse quên, nên không phụ thuộc Muse viết gì. Không có ảnh và không ghi hình dạng thì không khóa; chế độ quảng cáo không đổi. Nhân vật chuẩn đóng vai chính của bài (bài nói/châm biếm thì đóng vai kiểu người bài nói tới); gõ vai khác vào ô «Nhân vật chính» nếu muốn.
- **Video im lặng hoàn toàn** (thay mục Âm thanh của 1.3.2): lệnh và câu «Audio» trong prompt dặn không có âm thanh nào (không tiếng người, nhạc, tiếng động). Nhân vật vẫn há miệng, mấp máy như nói, cười, nét mặt rõ để diễn đạt câu nói; giọng đọc do app thêm.
- **Chưa thử với Muse thật**: mô hình tạo video có nghe theo câu khóa và câu im lặng không (đó chỉ là lời dặn). App không nhìn được ảnh tham chiếu nên không tự kiểm hình dạng; vì vậy nếu ảnh tham chiếu lạ, hãy ghi hình dạng vào ô mới. Phần Muse «hiểu bài» có đúng chưa: chưa có cách kiểm ngoài khung «Muse hiểu bài thế này» để bạn tự đọc. Đã kiểm bằng trang chat Muse giả (26 kịch bản), giao diện giả và test đơn vị.

## Update 1.3.2

- **Tab Kể chuyện: Muse đọc hiểu cả bài TRƯỚC khi chia cảnh, và hiểu cả bài nói / bình luận / châm biếm (không chỉ truyện kể).** Lỗi trước đó: lệnh gửi Muse viết cho truyện có nhân vật, nên với bài như «Tại sao có những người sống hai mặt…» (không có nhân vật, toàn ví von và ví dụ) Muse dựng cảnh sai ý. Nay có một lượt «Đọc hiểu» riêng: Muse ghi lại **tóm tắt**, **cách minh họa** (truyện kể hay bài nói/châm biếm, dựng ví dụ và ẩn dụ thế nào), **nhân vật/vai cố định** và **bối cảnh**. Phần này đi kèm MỌI lượt chia cảnh sau, kể cả truyện rất dài (đọc từng phần, phần sau cập nhật phần trước), và hiện ra trong khung **«Muse hiểu bài thế này»** ở mục 2 để bạn thấy ngay chỗ Muse hiểu sai. Làm tiếp («Phân tích tiếp») dùng lại phần đã hiểu. Chế độ quảng cáo giữ nguyên.
- **Luật dựng cảnh mới cho bài nói/châm biếm**: dựng đúng tình huống câu đang nói với 2–3 vai cố định; bối cảnh đúng nơi bài nhắc (ví dụ «trong công ty» thì là văn phòng, không dùng chung một phòng khách); ý đối lập («trước mặt cười, sau lưng nói xấu») cho thấy ngay trong cảnh; ví von/nói quá không dựng theo nghĩa đen; chuyển động phải đổi rõ giữa các mốc thời gian, không đứng yên một dáng.
- **Âm thanh**: lệnh gửi Muse và câu «Audio» trong prompt cấm mọi tiếng người, gồm cả ậm ờ, lẩm bẩm, thì thầm, cười thành tiếng (clip bạn gửi có tiếng ậm ờ). Hình thì vẫn được há miệng, cười, mấp máy như nói chuyện, nét mặt rõ — chỉ im lặng. Chat Muse dùng chung một cuộc trò chuyện nên mọi lệnh đều dặn Muse bỏ qua truyện/yêu cầu cũ phía trên.
- **Chưa thử với Muse thật**: Muse có làm đúng khuôn «Đọc hiểu» không, hình do Muse dựng có đúng hơn không, và video có còn tiếng ậm ờ không (lệnh chỉ là lời dặn, mô hình tạo video có thể vẫn tự thêm tiếng). Nếu còn tiếng, đặt «Tiếng động gốc của clip» ở phần xuất MP4 thành **Tắt**. Đã kiểm bằng trang chat Muse giả (đọc hiểu một lượt/nhiều phần, đọc hiểu hỏng khuôn vẫn chia tiếp bằng Muse, làm tiếp), giao diện giả và test đơn vị.

## Update 1.3.1

- **Tab Kể chuyện: chỉ Muse đọc hiểu truyện rồi mới chia cảnh, không còn «chia nhanh» và không còn giới hạn số cảnh.** Lỗi trước đó: bấm «Phân tích bằng Muse» với truyện dài báo «Kịch bản tạo hơn 100 cảnh…» mà chưa hỏi Muse, vì app chạy thử «chia nhanh» trên máy để đếm cảnh. Đã bỏ bước đó, bỏ nút «Chia nhanh (không dùng Muse)» ở tab này, và bỏ việc app tự chia thay Muse khi Muse trả lời hỏng/ngừng giữa chừng. Muse nhận truyện nguyên văn và được hỏi theo từng lượt nhỏ (khoảng 8 cảnh mỗi lượt). Việc đánh số câu để hỏi Muse vẫn làm trên máy, nhưng không chia cảnh.
- **Muse ngừng giữa chừng thì làm tiếp được**: app giữ các cảnh Muse đã chia, báo dừng ở câu nào, nút đổi thành **Phân tích tiếp** (làm tiếp từ câu đó, giữ nhân vật đã chốt và các cảnh đã có). **Phân tích lại từ đầu** (có hỏi xác nhận) thay hết. Sửa chữ trong ô truyện thì không làm tiếp được nữa. Câu nào Muse bỏ sót, hỏi lại vẫn không được thì dừng tại câu đó chứ không chèn cảnh «prompt mẫu». Nếu Muse trả lời sai khuôn ngay lượt đầu thì báo lỗi và không có cảnh nào.
- **Bỏ giới hạn ở tab Tạo video / Tạo ảnh**: không còn chặn «hơn 100 cảnh» khi chia kịch bản thô thành prompt và không còn chặn «hơn 500 prompt» khi nhập danh sách prompt. «Chia nhanh» kịch bản thô chỉ còn ở hai tab này (khi bạn đã có prompt sẵn).
- **Chưa thử**: Muse thật với truyện rất dài. Mỗi lượt hỏi vẫn gửi kèm cả câu chuyện để Muse hiểu ngữ cảnh, nên truyện càng dài thì tin nhắn gửi vào khung chat Muse càng dài; chưa biết khung chat Muse thật nhận tối đa bao nhiêu chữ. Nếu Muse từ chối hoặc cắt, tool báo lỗi và cho làm tiếp, không tự cắt truyện. Cũng chưa thử hàng trăm cảnh trong hàng đợi, dựng và xuất MP4 trên máy thật. Đã kiểm bằng trang chat Muse giả (truyện 170 câu, hơn 100 cảnh: hỏi đủ từng câu đúng một lần, đúng thứ tự, không chia nhanh trước; dừng giữa chừng và làm tiếp), giao diện giả và test đơn vị.

## Update 1.3.0

- Tab **Kể chuyện** có thêm chế độ **Quảng cáo sản phẩm** (làm video bán hàng / affiliate). Nút chuyển chế độ nằm đầu khung «Câu chuyện & nhân vật»; chế độ Kể chuyện giữ nguyên như 1.2.0.
- **Chỉ cần ảnh sản phẩm**: thả (dán/kéo hoặc chọn) ảnh sản phẩm, các cảnh **hiện ngay** theo một trong 6 **mẫu quảng cáo dựng sẵn** (Giới thiệu sản phẩm, Review sản phẩm, Vấn đề → giải pháp, Khuyến mãi nhanh, Mở hộp nhìn kỹ, Cao cấp tinh tế): mẫu đầu tiên chọn sẵn, đổi mẫu / tỉ lệ / độ dài (15/30/45/60 giây) thì các cảnh **tự cập nhật** ngay (nút **Tạo quảng cáo từ ảnh** / **Tạo lại cảnh** để tạo lại bằng tay). Nếu bạn đã sửa hoặc xóa một cảnh thì tool **không tự ghi đè**: chỉ báo «Đã đổi tùy chọn», bấm **Tạo lại cảnh** mới thay (có hỏi xác nhận); bỏ ảnh thì các cảnh tự tạo chưa sửa cũng biến mất. Không cần viết gì, không cần Muse phân tích: mỗi mẫu có sẵn danh sách cảnh quay (mở đầu thu hút → cận cảnh → cầm xem → bối cảnh → khung đẹp nhất của sản phẩm); độ dài video quyết định số cảnh: 15 giây = 3 cảnh × 5 giây, 30 = 5 × 6, 45 = 5 × 9, 60 = 6 × 10. Chọn mẫu sẽ điền sẵn giọng điệu, độ dài, máy quay và phong cách (vẫn sửa tay được; luôn có một mẫu đang chọn). Tên sản phẩm, máy quay, phong cách và phần lời đọc được cất trong mục **«Tùy chỉnh thêm»** (thu gọn mặc định, để màn hình ít lựa chọn); tên sản phẩm không bắt buộc (có thì đưa vào prompt).
- Các cảnh hiện ra để bạn xem và sửa prompt, rồi bấm **Tạo clip**: ảnh sản phẩm gắn vào mọi cảnh để Muse giữ đúng hình dạng/màu/bao bì. Bản này **không có lời đọc** khi đi đường «chỉ ảnh»: video giữ tiếng động của clip. Muốn có giọng đọc và phụ đề thì mở «Tùy chỉnh thêm» (ô lời quảng cáo cũng hiện ra ở đó): nhập tên sản phẩm, điểm nổi bật (mỗi dòng một ý), người xem, giá/ưu đãi, kêu gọi hành động, giọng điệu rồi bấm **Muse viết lời quảng cáo**: tool mở Muse tài khoản 1, gửi thông tin vào khung chat, chờ Muse viết xong rồi đưa lời vào ô lời quảng cáo cho bạn **sửa tay** (hoặc dán lời có sẵn). Sau đó bấm **Phân tích bằng Muse** để chia lời thành cảnh có giọng đọc, phụ đề và xuất MP4 như chế độ Kể chuyện (giọng và phụ đề đọc đúng nguyên văn lời trong ô).
- Luật gửi Muse khi viết lời: chỉ dùng thông tin bạn nhập; không bịa tính năng, thông số, con số, thành phần, giá, khuyến mãi, chứng nhận, đánh giá; không dùng từ tuyệt đối («số 1», «tốt nhất», «100%»); không nói chữa bệnh, giảm cân, hiệu quả y tế; không so sánh với sản phẩm khác; không nhắc giá nếu bạn không nhập giá. Đây là **lời dặn gửi cho Muse**, không phải bộ lọc: Muse vẫn có thể viết sai, bạn cần đọc lại lời trước khi dùng, và người đăng quảng cáo chịu trách nhiệm về nội dung.
- Ở chế độ này (cả khi Muse chia cảnh lẫn prompt mẫu) prompt hình có thêm luật quảng cáo: sản phẩm hiện rõ ở mọi cảnh và giữ đúng hình dạng/màu/bao bì như **ảnh sản phẩm** (ảnh bạn chọn được gắn vào mọi cảnh, như ảnh nhân vật ở chế độ Kể chuyện); cảnh đầu thu hút, cảnh cuối là khung đẹp nhất của sản phẩm; không cảnh so sánh, «trước/sau» hay minh họa y tế; không vẽ chữ, giá, logo mới lên hình; người trong cảnh không nói.
- **Chuyển động máy quay** chọn sẵn (tối đa 3 trong 9: cận cảnh, tiến sát, lùi xa, xoay quanh, lia ngang, từ trên cao, quay chậm, cầm tay, cố định) và **phong cách quảng cáo** (TVC, điện ảnh, review đời thường, tối giản, tươi sáng, sang trọng); lựa chọn được ghi vào prompt gửi Muse và vào prompt mẫu. Ô «Nhân vật chính» đổi thành «Người mẫu / người dùng» (không bắt buộc).
- **Xem video xuất ngay trong tab Kể chuyện** (cả hai chế độ): xuất MP4 xong thì khung phát hiện ngay dưới dòng trạng thái (phát, tua, âm lượng, toàn màn hình); đang xuất thì khung ẩn và nạp lại file mới khi xong. Nút «Mở video» vẫn mở thư mục chứa file. Từng clip vẫn xem được trong thẻ hàng đợi như trước. Chưa thử phát trên Windows thật (dùng cùng cách phát với thẻ clip sẵn có).
- Mọi ô và lựa chọn của chế độ quảng cáo được nhớ khi mở lại app; có đủ tiếng Việt và tiếng Anh.
- **Chưa có ở bản này**: Muse nhìn ảnh để tự nhận ra sản phẩm (tool không gắn ảnh vào khung chat khi viết lời, nên tên và điểm nổi bật phải do bạn nhập); chữ giá / logo / nút kêu gọi chạy trên video (tool chủ động không vẽ chữ lên hình), nhạc nền riêng, thử đồ lên người mẫu, thư viện sản phẩm. Muốn có chữ hoặc logo thì thêm bằng phần mềm dựng khác sau khi xuất MP4.
- **Chưa thử với Muse thật**, tài khoản thật, điện thoại thật, Windows thật. Đã kiểm bằng: test đơn vị (câu lệnh, đọc lời Muse viết, luật chuẩn hóa), trang chat Muse giả dựng bằng Chromium thật (`test/story-analyze-smoke.cjs`: gửi, chờ viết dần, làm sạch lời, hỏi lại khi trả lời rỗng, thiếu tên sản phẩm, đang bận, hủy) và giao diện giả (`test/story-ad-smoke.cjs`). **Chưa biết**: Muse có làm đúng độ dài clip ghi trong prompt không, Muse nhận tối đa bao nhiêu ảnh sản phẩm mỗi lần tạo, sản phẩm trong video có giống ảnh thật tới đâu, và Muse có tuân thủ các luật «không bịa» trên hay không.

## Update 1.2.0

- Thêm tab **Kể chuyện** (riêng, cạnh Tạo video và Tạo ảnh). Luồng: dán kịch bản + ảnh tham chiếu nhân vật → chia thành cảnh → Muse tạo clip qua hàng đợi sẵn có → giọng đọc → phụ đề → tự dựng → **Xuất MP4**. Chỉ việc của tab này chạy khi bấm Chạy ở tab này.
- **Giây mỗi cảnh tự tính theo lời kể** (không còn ô nhập tay): mỗi cảnh dài bằng thời gian đọc lời của cảnh đó cộng ~10% nghỉ, làm tròn lên, từ 3 đến tối đa 10 giây (Muse chỉ tạo clip tối đa 10 giây). Số giây này hiện ở tên cảnh, ghi vào prompt mẫu («Tạo video dài N giây») và được nhắn cho Muse để chia mốc thời gian trong prompt; sửa lời đọc thì giây tự tính lại. Thời gian đọc là ước lượng theo tốc độ đọc của từng ngôn ngữ; cảnh nào lời dài hơn 10 giây sẽ có cảnh báo. Chưa kiểm tra được Muse thật có tạo đúng độ dài ghi trong prompt hay không; dù Muse tạo dài hơn, bước tự dựng vẫn cắt theo giọng đọc.
- **Chỉ cần dán câu chuyện**, không cần nhãn hay cấu trúc. Toàn bộ văn bản dán vào là lời đọc: giọng đọc và phụ đề luôn dùng **đúng nguyên văn** câu chuyện (chỉ bỏ ký hiệu markdown). Tool tự đánh số từng câu; Muse chỉ quyết định câu nào thành một cảnh và viết prompt hình, nên Muse không thể sửa, bỏ hay thêm lời.
- **Đa ngôn ngữ**: tự nhận ngôn ngữ kịch bản (Việt, Anh, Tây Ban Nha, Pháp, Đức, Bồ Đào Nha, Ý, Indonesia, Nga, Thái, Ả Rập, Hindi, Trung, Nhật, Hàn); tách câu có dấu 。！？; phụ đề chữ Hán/Nhật ngắt theo ký tự; giọng Microsoft 15 ngôn ngữ, giọng hợp ngôn ngữ kịch bản được xếp lên đầu (danh sách giọng chưa thử trực tiếp với dịch vụ). Giọng clone (VieNeu) dành cho tiếng Việt.
- **Phân tích bằng Muse (tự động trong app)**: bấm «Phân tích bằng Muse», tool mở Muse tài khoản 1, gửi câu chuyện (đánh số câu) vào khung chat, chờ Muse viết xong, tự đọc trả lời rồi tách cảnh — không cần sao chép/dán. Truyện dài được hỏi theo từng phần (khoảng 8 cảnh mỗi lượt), mỗi lượt vẫn kèm cả câu chuyện để Muse hiểu ngữ cảnh và nhận lại danh sách nhân vật đã chốt. Quy tắc gửi Muse: đọc hiểu cả truyện trước, mỗi cảnh một khoảnh khắc liên tục trong độ dài video của cảnh (không nhảy thời gian/đổi địa điểm), PROMPT mô tả ai/ở đâu/lúc nào/làm gì theo mốc giây kèm nét mặt, ánh mắt, cử chỉ; mọi nhân vật có mặt trong truyện (kể cả chỉ gọi theo vai như «bà», «đám trẻ») được chốt một mô tả cố định ngắn dùng y nguyên ở mọi cảnh, người chỉ được nhắc đến mà không có mặt thì không vẽ; nhân vật không nói. **Ảnh nhân vật chính và ô «Nhân vật chính (không bắt buộc)» là tùy chọn**: chỉ khi bạn chọn ảnh thì Muse mới được yêu cầu giữ đúng nhân vật chính theo ảnh, chỉ khi bạn nhập mô tả thì mô tả đó mới được đưa vào prompt; để trống thì không có gì về ảnh/mô tả nhân vật chính được thêm vào. Câu Muse bỏ sót, đánh số chồng hoặc gom quá dài sẽ được hỏi lại đúng những câu đó một lần; vẫn sai thì thành cảnh «prompt mẫu» có nhãn để bạn xem. Có thể Dừng phân tích giữa chừng. Muse trả lời kiểu cũ («LỜI: …») thì lời vẫn được căn về nguyên văn truyện. Dán thủ công vẫn còn làm dự phòng.
- **Soát từng cảnh trước khi tạo** (để khỏi tốn lượt tạo): lời quá dài so với 10 giây, có thoại trong ngoặc kép, chuyển mốc thời gian, quá nhiều câu, prompt thiếu/ngắn hoặc thiếu câu «no speech». Chỉ cảnh báo, không chặn.
- Chia nhanh (không dùng Muse) gộp câu theo thời lượng với prompt mẫu (đánh nhãn «prompt mẫu» để bạn biết chưa qua Muse). Nhân vật không nói: mọi prompt cảnh đều có câu tiếng Anh `no speech` (không thoại, không hát, không lời bình), chỉ cho phép tiếng động; cũng dặn không chèn chữ/phụ đề/logo vào hình. «Áp ảnh cho hàng chờ» ở tab Tạo video không còn ghi đè ảnh của cảnh kể chuyện.
- Đúng thứ tự khi chạy nhiều luồng: mỗi cảnh có số riêng, clip lưu `001.mp4`, `002.mp4`… theo số cảnh dù cảnh nào xong trước; khi xuất chỉ ghép theo số cảnh và báo «Còn N cảnh chưa có clip» nếu thiếu. Clip nằm trong `KeChuyen/<mã truyện>/`.
- Giọng đọc miễn phí, có **Nghe thử**: giọng Windows có sẵn (offline, không cần Python); giọng Microsoft Edge (`edge-tts`, cần mạng, đọc tối đa 4 cảnh cùng lúc); **clone giọng miễn phí** (VieNeu, chạy trên máy, mẫu 3–15 giây, phải tick xác nhận có quyền dùng giọng đó). Edge và clone cần Python 3.10–3.13; «Cài giọng» tạo môi trường riêng trong dữ liệu app. Lần clone đầu tải mô hình từ Hugging Face. Tốc độ đọc chỉnh mịn 0,5×–2× và âm lượng giọng 0–200%.
- Phụ đề bật/tắt, chọn font/cỡ/màu/viền/vị trí/nền, xem trước, tùy chọn `.srt`. Phụ đề chia theo câu, thời gian tính theo **độ dài giọng đọc thật** rồi dịch ranh giới về đúng chỗ người đọc nghỉ (phát hiện khoảng lặng trong file giọng); đoạn cuối giữ đến hết cảnh.
- **Dựng nhanh và khớp**: độ dài mỗi cảnh làm tròn đúng số khung hình (1/30 giây); hình và tiếng của từng cảnh dựng riêng, nhiều cảnh chạy song song theo số nhân CPU; tiếng của mọi cảnh nối liền thành một luồng rồi mã hóa AAC đúng một lần (không lệch dần ở chỗ nối); hình giữ nguyên khi nối; chữ phụ đề chỉ phủ vùng chứa chữ. Đo trên máy thử 2 nhân: 6 cảnh 1080p có phụ đề (video 28,8 giây) từ 71 giây còn khoảng 17 giây; hình và tiếng cùng 28,800 giây, lệch 0. Máy nhiều nhân sẽ nhanh hơn nữa.
- Tự dựng: có giọng thì mỗi cảnh dài bằng lời đọc + 0,4 giây (tối thiểu 1,5 giây) và **cắt phần clip thừa**; lời dài hơn clip thì giữ khung cuối (có báo). Không có giọng thì giữ nguyên clip. Âm thanh gốc của clip (tiếng động) hạ nhỏ dưới giọng: Tắt / Nhỏ / Trung bình.
- Chưa thử với tài khoản Muse thật, điện thoại thật, Windows thật, cài Python/VieNeu/edge-tts thật, danh sách giọng Microsoft thật hay chất lượng giọng thật. **Đặc biệt phần «Phân tích bằng Muse» chưa thử với Muse thật**: đã kiểm bằng trang chat giả dựng bằng Chromium thật (gửi, chờ Muse viết dần, đọc trả lời, thiếu câu, nhiều lượt, quên mốc kết thúc, hủy, chưa đăng nhập, ô chat có bản nháp), nhưng cách Muse thật hiển thị tin nhắn/nút Dừng, giới hạn độ dài ô chat và việc Muse có làm đúng khuôn hay không phải thử thực tế; nếu lỗi, dùng «Chia nhanh» hoặc dán thủ công. Cũng chưa biết Muse nhận được mấy ảnh tham chiếu mỗi lượt. Phần ghép, cắt, thứ tự, phụ đề, đối chiếu lời với câu chuyện và giao thức giọng đọc đã kiểm bằng FFmpeg thật, Chromium thật và thư viện giọng giả. Tốc độ đọc theo ngôn ngữ chỉ là ước lượng; độ dài thật lấy từ file giọng.

## Update 1.1.11

- Thêm tab **Tạo ảnh** ở thanh bên, cạnh **Tạo video**. Hai tab dùng chung đăng nhập, danh sách tài khoản và hàng đợi; mỗi tab chỉ hiện và chỉ chạy việc của mình (nút Chạy/Tiếp tục ở tab ảnh không đụng tới cảnh video và ngược lại). Số thứ tự ảnh đánh riêng, không nối tiếp số video.
- Cách chạy một việc ảnh: nhập đúng prompt vào ô chat Muse, gửi, chờ tin nhắn của prompt, rồi chỉ nhận ảnh nằm trong phản hồi của chính prompt đó. Bỏ qua ảnh có sẵn trước khi gửi, ảnh đại diện/biểu tượng, ảnh nhỏ hơn 150px và ảnh tham chiếu nằm trong tin nhắn của bạn. Phản hồi có nhiều ảnh (biến thể) thì lưu tất cả; ảnh nằm ở nhiều khối phản hồi khác nhau thì dừng thay vì đoán.
- Chỉ lưu ảnh khi Muse đã ngừng tạo (không còn nút Dừng), ảnh đã tải xong và không đổi nguồn trong vài giây. Tool nhận dạng PNG/JPG/WEBP/GIF theo nội dung file; trang lỗi hay link hết hạn không bao giờ được lưu thành ảnh.
- Ảnh lưu vào thư mục con **Anh** của thư mục lưu: `001.png`, `002.png`…; nhiều biến thể thì `001_1.png`, `001_2.png`. Không ghi đè file cũ. Nút «Mở thư mục» ở tab ảnh mở thư mục này. Tab ảnh không có phần nối video / xuất CapCut.
- Ô tùy chọn «Thêm vào đầu mỗi prompt ảnh» (ví dụ `Tạo ảnh: `) để Muse hiểu cần ảnh; ô «CSS selector ảnh kết quả» trong Kết nối & cài đặt (mặc định `img`).
- Đã thử trên trang chat giả dựng bằng Chromium thật và giao diện giả; chưa thử trên tài khoản Muse thật. Nếu Muse hiển thị ảnh theo cách khác (ví dụ ảnh nền CSS, hoặc ảnh tải qua lightbox), dùng «Xuất thông tin lỗi chat» để chỉnh bước tiếp theo.

## Update 1.1.10

- Sửa cảnh vẫn kẹt ở «Đã thấy tin nhắn · chờ Muse phản hồi» khi video đã hiện trong chat. Hai nguyên nhân đã sửa: (1) tool coi khối trả lời là «cũ» nếu Muse tạo nó trước khi tin nhắn prompt hiển thị xong chữ; (2) tool chỉ nhận cấu trúc chat theo vài mẫu cố định. Khi không nhận ra cấu trúc, tool dùng cách thứ hai: lấy clip mới xuất hiện sau tin nhắn prompt trong cùng vùng chat (bỏ clip cũ, clip ngoài vùng chat, clip sau tin nhắn khác); có hai clip mới thì vẫn dừng để không tải nhầm.
- Thẻ đang chờ ghi lý do chi tiết hơn trong ngoặc.
- Số điện thoại ở phần Liên hệ: 0397580658.

## Update 1.1.9

- Sửa cảnh kẹt ở «Đã thấy tin nhắn · chờ Muse phản hồi» dù video đã hiện trong chat: Muse đôi khi trả lời bằng nhiều khối (một câu, clip, rồi một ghi chú) và tool chỉ nhìn khối ngay sau prompt. Giờ tool đọc các khối trả lời đến trước prompt kế tiếp, vẫn chỉ nhận đúng một clip của đúng prompt; có hai clip thì vẫn dừng để không tải nhầm. Khôi phục sau khi mở lại app dùng cùng cách, không đọc quá dòng prompt khác trong hàng đợi.
- Khi cảnh còn chờ, thẻ ghi thêm lý do trong ngoặc (đã thấy mấy video mới nhưng chưa gắn được vào prompt, hoặc chưa thấy video mới).
- Thêm nút «Liên hệ» ở cuối thanh bên: bấm để xem mã QR Zalo của chủ phần mềm.
- Đã thử trên trang giả dựng bằng Chromium thật; chưa thử trên tài khoản Muse thật.

## Update 1.1.8

- Ô «Phiên tài khoản» ở thanh bên luôn có đủ Tài khoản 1–10 để đăng nhập, không còn bị giới hạn theo ô «Chạy song song». Mỗi tài khoản là một trình duyệt tích hợp riêng, cookie riêng. Có thể đăng nhập sẵn cả 10 rồi mới chọn «Chạy song song» lên 10; tài khoản nằm ngoài số trình duyệt đang chạy sẽ có dòng nhắc, và hàng đợi vẫn chỉ dùng đúng số trình duyệt đã chọn.
- Mở, đăng xuất và xuất thông tin lỗi chat dùng được cho cả 10 tài khoản.

## Update 1.1.7

- Nút tải video: tool thử bấm «…» cạnh video trước (Tải xuống là dòng thứ 2 của menu). Không có «…» hoặc menu không có lệnh đúng thì tự bấm chuột phải vào video (Tải xuống là dòng thứ 4), cuối cùng bấm chuột phải thật. Nhận «…» theo nhãn, tên class, aria-haspopup hoặc biểu tượng ba chấm; gửi sự kiện rê chuột và chuỗi pointerdown/mouseup/click như người bấm. Dòng ngày giờ ở đầu menu không tính là một dòng. Dòng sai thì không bấm; báo lỗi nói rõ từng cách đã thử và các biểu tượng nhìn thấy gần clip.
- Đã thử trên trang giả dựng lại hai menu của Muse (Chromium thật), chưa thử trên tài khoản Muse thật.

## Update 1.1.6

- Ten account workers upload their locked reference images and submit exact scene prompts independently. External Chrome/Edge sessions keep processing when their windows are in the background.
- Downloads open the three-dot menu belonging to the matched clip and require the second row to be Download / Tải xuống. Direct links and other clips' controls are never used as a fallback. A scene completes only after the downloaded video is validated and saved to its ordered output filename.
- Test sends only `Bắt đầu công việc mới nhé`. Run/Continue remains available, safely cancels unfinished Test work before editing the composer, and does not wait for a Test reply.
- Existing application identity, saved projects, account profiles, licenses, references and output files remain unchanged. The installer continues to preserve application data on uninstall.
- Regression coverage: `npm test`, plus Chromium/Edge fixtures `test/ten-sessions-smoke.cjs`, `test/scene-flow-smoke.cjs`, `test/muse-tracker-smoke.cjs` and `test/ui-smoke.cjs`. Fixtures use local video/image data; live Muse account behavior still needs verification.

Nút **Tạo lại** cạnh Mở vị trí video / Xóa chỉ chạy lại cảnh đã hoàn thành được chọn. Video cũ được giữ và vẫn mở được khi tạo lại lỗi; bản mới lưu bằng tên riêng (ví dụ `001 (2).mp4`). Cảnh khác không chạy lại. Nút tạm khóa khi hàng đợi đang chạy; dừng hoặc chờ xong trước khi chọn tạo lại.

Bộ cài 1.1.6 tạo/khôi phục shortcut Desktop và Start menu khi cài hoặc cài lại. Trang Hoàn tất hiện lựa chọn mở Muse Video Studio và chọn sẵn; bấm Hoàn tất để mở app. Chế độ cài ngầm không tự mở giao diện. Kiểm thử Windows kiểm tra đường dẫn shortcut, xóa shortcut rồi cài lại để xác nhận khôi phục, và thao tác trang Hoàn tất để xác nhận app mở thật.
