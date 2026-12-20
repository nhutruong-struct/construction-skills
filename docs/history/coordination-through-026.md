# Điều phối đến v0.26.0

<a id="audit-roles-026"></a>
## 19/12/2026 · Kiểm kê 36 nghề và đề xuất sau v0.26.0

**Phạm vi** · Đã cập nhật [bảng 36 vị trí](../../ROADMAP.md#role-audit), [lộ trình đề xuất](../../ROADMAP.md#next-waves), bốn phụ lục nghề và [phụ lục MS Project, Excel](../project-controls-plan.md#period-audit). Đã nêu riêng hồ sơ và cách đối chứng tại đơn vị cho cả 36 nghề. Chưa triển khai 0.27.0–0.35.0, chưa đổi phiên bản, skill, lệnh hoặc ứng dụng. Giữ nguyên phần điều chỉnh giao diện đã ghi ở [mục tiếp theo](#ui-controls) và gói v0.26.0. Ba phiên hỗ trợ rà riêng hiện trường, quản lý và thiết kế. Coordinator đối chiếu lại với mã, chạy các ca phân biệt và tích hợp tài liệu.

- **Kiểm kê** · Khớp 36 mã nghề của `servers.start.roles()`, danh mục trên trang và hồ sơ [nghiệm thu](../../examples/workbench/professional-results.json). Có 86 skill và 113 tên lệnh, không cộng 8 lệnh tương thích. Trong 36 tệp `skill.json` có 346 lượt gắn, 81 tên riêng biệt. Tính cả 8 bước của `servers.coach.step` có 568 lượt gắn sau khi loại lặp trong mỗi nghề, 97 tên riêng biệt. Dùng `registry("read_only")` cho cột đọc, đối chiếu khai báo ở chế độ lập và duyệt với ba loại host cho cột tổng. Đây là kiểm tĩnh với tên host, không dò tiến trình hay gọi Autodesk.
- **Lệnh hiện có** · Đã chạy 36 bài `trial --role`, 58 tệp đối số từ 187 nguồn mẫu gồm 55 lệnh gọi trong chế độ đọc và 3 bản xem. Đã so công cụ, số dòng và số dòng cần xử lý của 36 bài chính với Hub. Đã chạy `proof --verify` cho 216 ca và 6 tuyến, 72 sổ mẫu qua `servers.ledger` với ngày chốt 07/05/2026 và hai đoạn PowerShell trong lộ trình. Đạt 117 bài kiểm liên quan đến nghề, trang, định tuyến, lệnh, hợp đồng dữ liệu và tiến độ. So riêng đầu ra `trial` và ca `base` của `proof` để ghi các khác biệt do nguồn tại [mục kiểm cách giao việc](../../ROADMAP.md#role-routing).
- **Thử cách giao việc** · Gọi `work_route` cho từng câu với mã nghề, chế độ đọc và danh sách công cụ phía khách rỗng. 36/36 câu chuẩn và 22/36 câu diễn đạt lại chọn đúng lệnh chính. 36 câu thăm dò phần còn thiếu được lưu riêng, không tính là bài kiểm đạt. Hai nhóm câu mới được ghi nguyên văn trong bảng chi tiết từng nghề, kèm kết quả v0.26.0.
- **Tái hiện trước khi sửa** · Chọn `specifications()["vn-…"]["base"][0]` trong [bộ thử](../../examples/workbench/proof.py), sao chép và thay đúng dữ liệu ở [E01–E08](implementation-027-035.md#v0-27). Dùng `invoke` với lệnh của nghề và kho thử riêng. E01–E03 giữ nguyên tệp nguồn và dấu băm. E04 bổ sung chứng cứ khác lô vào cả dữ liệu làm việc và nguồn cùng lượt kiểm. E05–E06 thử trường bổ sung chưa được đối chiếu. E07 chuyển đồng bộ phạm vi chốt sang tuần tiếp theo, chỉ đưa phát sinh mới. E08 giữ nguyên trạng thái mở khi đổi hạn sang tháng trước.
- **Giới hạn** · Chỉ dùng dữ liệu giả định. Không tải tài liệu tiêu chuẩn, mở phần mềm chuyên ngành, cài đặt, ghi CDE, sửa hồ sơ thật, đóng gói phát hành hay công bố. Chưa có xác nhận tại đơn vị. Nếu triển khai, ưu tiên khớp nguồn và xử lý chuyển kỳ trước khi mở rộng.

<a id="ui-controls"></a>
## 19/12/2026 · Chỉnh giao diện trang gốc sau v0.26.0

- Dựng lại [index.html](../../index.html) từ mẫu. Các ô chọn có khoảng trống riêng cho mũi tên và đổi màu viền 1 px khi nhận focus. Chế độ tương phản cao dùng mũi tên hệ thống. Căn đều nút **Bắt đầu**, nhãn, bộ đếm và các trường trong dòng nháp. Tách mũi tên khỏi chữ ở các liên kết bên trái trong cả hai ngôn ngữ.
- Kiểm bằng Chrome ngoại tuyến. Sau khi chọn nghề, nút cách ba mép ngoài của khung 6 px. Đã kiểm bố cục 36 nghề ở 14 độ rộng từ 320 đến 1.440 px bằng tiếng Việt và tiếng Anh. [Bài kiểm điều hướng](../../tests/navigation_page.cjs) kiểm lại khoảng đệm, bàn phím, mũi tên và chế độ tương phản cao. Đã đối chiếu gói ZIP với Python và 262 lượt tải của mục Theo nghề với dữ liệu mẫu.
- Đạt 39 bài Python về trang, nghề và mẫu thực hành. Trang khớp kết quả của `servers.guide.render()`. Dữ liệu `catalog` giống từng byte với trang trong `dist/v0.26.0/`. Giữ nguyên các gói đã đóng và phiên bản Hub.

<a id="check-26"></a>
## 19/12/2026 · v0.26.0 · Nghiệm thu theo nghề và bàn giao liên bộ phận

Đã kiểm [216 ca của 36 vị trí](../professional-acceptance.md) và 6 tuyến bàn giao gồm 37 bước, 76 lượt gọi. Khi rút một nguồn, 11 vị trí còn trả được phần có căn cứ, 25 vị trí dừng và chỉ rõ tài liệu cần bổ sung. Mỗi nghề có ca trả lại đúng dòng, sửa rồi mở lại theo dự án và vai trò. Ví dụ, giảm 1 m³ đã nghiệm thu làm giá trị đề nghị giảm từ 415 xuống 413 triệu đồng. Số đã chi theo chứng từ vẫn là 200 triệu đồng.

- **Tích hợp** · 36 vị trí, 86 skill và 113 đặc tả. Trong đó, 91 lệnh chỉ đọc chạy ngoại tuyến, 11 lệnh chỉ có trong chế độ lập và duyệt, 11 lệnh cần kết nối Autodesk. Ba lệnh xem trước chỉ tạo bản nháp, không được phép thực thi. Không tính tám lệnh tương thích tác vụ nền. 55 bài thực hành gồm 39 mẫu chính, 8 mẫu cho các công cụ chuyên biệt và 8 biến thể theo vị trí. Trong 287 dòng của bộ mẫu chính, 71 dòng cần xử lý theo hồ sơ giả định.
- **Kiểm của Coordinator** · 1.574 bài Python đạt ở thư mục gốc. Đã so 55 bài trên trang với lệnh thực hành, kiểm đăng ký công cụ, chạy giao thức qua stdio, kiểm 86 skill và đối chiếu dữ liệu đầu vào, báo cáo, CSV, Excel. Kết quả 216 ca và 6 tuyến còn khớp khi giả lập thiếu openpyxl và IfcOpenShell. Kiểm chín bộ giao diện ngoại tuyến. Riêng mục Theo nghề đã đối chiếu 262 lượt tải ở năm kích thước và hai ngôn ngữ. Phát lại riêng sổ, giao ca, BBS, IFC, BCF, liên kết 4D/5D, Navisworks và CDE mẫu. Đã kiểm hai máy chủ thử .NET trong bộ nhớ, không kết nối Autodesk.
- **Gói máy cục bộ** · `dist/v0.26.0/` gồm mã nguồn, sáu bộ thực hành và trang ngoại tuyến. Kiểm tám mục bằng `SHA256SUMS.txt`, tái dựng trang từ bản giải nén và chạy lại ca mẫu.
- **Giới hạn** · Dùng dữ liệu tổng hợp hoặc phát lại bản trích được đóng kèm. Không mở phần mềm chuyên ngành, không sửa mô hình, ghi CDE, ký duyệt hay công bố. Chưa xác nhận với người làm nghề và hồ sơ tại đơn vị.

Phạm vi ngoại tuyến từ v0.18.0 đến v0.26.0 đã hoàn tất. Khi có hồ sơ được phép dùng và người kiểm, đối chiếu cùng một công việc ở hai lần sửa theo [các điều kiện tại đơn vị](../../ROADMAP.md#điều-kiện-còn-chờ-trước-khi-kết-luận-tại-đơn-vị).
<a id="kiem-goi-18-26"></a>
### Đối chiếu các gói cục bộ từ v0.18.0 đến v0.26.0

Coordinator tích hợp và kiểm độc lập. Ba phiên hỗ trợ xử lý các nhóm nghiệp vụ và đối chiếu chéo sáu tuyến. Các bộ kiểm kế thừa nhau. Không cộng dồn số bài qua các phiên bản. Cột cuối tính riêng bảy tệp ZIP và trang ngoại tuyến của từng bản. Sáu gói thực hành của mỗi mốc được giữ nguyên khi sửa bản nguồn.

| Mốc | Skill | Đặc tả | Bài Python đạt | SHA-256 khớp |
|---|---:|---:|---:|---:|
| 0.18.0 | 61 | 89 | 1.256 | 8/8 |
| 0.19.0 | 64 | 92 | 1.278 | 8/8 |
| 0.20.0 | 69 | 95 | 1.300 | 8/8 |
| 0.21.0 | 74 | 100 | 1.319 | 8/8 |
| 0.22.0 | 76 | 103 | 1.354 | 8/8 |
| 0.23.0 | 80 | 108 | 1.415 | 8/8 |
| 0.24.0 | 84 | 111 | 1.509 | 8/8 |
| 0.25.0 | 86 | 113 | 1.529 | 8/8 |
| 0.26.0 | 86 | 113 | 1.574 | 8/8 |

- Mỗi mốc dùng bộ kiểm riêng. Với 0.19 và 0.22, hai bài kết nối cục bộ được chạy bù sau khi dựng chương trình thử .NET. Máy chủ này chỉ xử lý dữ liệu mô phỏng trong bộ nhớ.
- Đã kiểm các bản giải nén tách biệt. Từ 0.19 đến 0.23, phân biệt phiếu NCR trong bộ hồ sơ nghiệm thu với yêu cầu kiểm tra lại. Ở 0.22 và 0.23, skill lập kế hoạch ngắn hạn giữ một lệnh, phân tích mạng và rủi ro nằm trong nhóm kiểm soát dự án.
- Ở 0.24 và 0.25, đã đóng kèm nguồn thử hiện trường `examples/workbench/qa_field.py`. Sửa liên kết tài liệu 0.24 trỏ sang phần bảo trì của mốc sau. Bài kiểm 0.25 xác nhận bản xem CDE chỉ hiện đúng chế độ và không được ghi, gửi hay thi hành. Từ 0.26, bước đóng gói kiểm thêm các tệp Python được tham chiếu trong mã và bộ thử.
- Bộ [hồ sơ nghiệp vụ](../../examples/workbench/professional-results.json) được tạo lại từ nguồn giả định sau khi kiểm độc lập mã đối tượng, chứng từ và dấu nguồn ở sáu tuyến. Với `schedule_optimize`, bộ kiểm ghi dấu đầu vào và đầu ra, đồng thời đối chiếu lịch, ràng buộc và mốc ca. Đây không phải biên nhận của MS Project.
- Lệnh `examples.workbench.proof --verify --output` với đường dẫn mới đã tạo 229 tệp CSV, 229 tệp Excel và 561 tệp JSON. Đã mở lại 229 cặp Excel và CSV, đối chiếu 1.382 dòng với JSON và kiểm các mã băm trên trang tính Nguồn. Bản tổng hợp xuất ra và tệp công bố trong gói dùng cùng quy tắc xuống dòng để so sánh từng byte. Bộ thử lưu riêng ngoài gói phân phối. Gói nguồn chứa dữ liệu mẫu và lệnh tái lập. Xem [cách kiểm](../professional-acceptance.md).

<!-- end-check -->

<a id="check-25"></a>
## 19/12/2026 · v0.25.0 · Hồ sơ giấy phép, bảo trì và bản xem CDE

Đơn ghi 4.820 m², KT-01 R03 ghi 4.880 m². Đánh dấu chênh 60 m² và chuyển kiểm tra căn cứ. Có 12 phiếu bảo trì đến hạn, 9 đúng hạn (75%), 1 hoàn tất trễ, 2 còn mở quá hạn. Bản xem CDE so quyền, ETag và nội dung bằng bản chụp. Không có thao tác nộp đơn, đóng phiếu hoặc đồng bộ.

- **Tích hợp** · 36 vị trí, 86 skill và 113 đặc tả. 91 lệnh chỉ đọc ngoại tuyến, 11 lệnh bổ sung khi bật chế độ lập và duyệt, 11 lệnh phụ thuộc kết nối và 0 đặc tả chưa đăng ký. Không tính tám lệnh tương thích tác vụ nền. 39 mẫu chính của 39 lệnh nghiệp vụ có 287 dòng, trong đó 71 dòng cần xử lý theo hồ sơ giả định. Có thêm 8 mẫu dùng hợp đồng gốc và 8 mẫu riêng theo vị trí.
- **Kiểm của Coordinator** · 146 bài kiểm tích hợp, kiểm giao thức, 86 skill và 220 lượt tải trên năm kích thước. Kiểm hai ngôn ngữ, giao diện theo hệ thống, sáng, tối và điều hướng. Đã đăng ký 7/7 lệnh còn thiếu theo chế độ. Ba lệnh xem trước không tạo kế hoạch có thể thi hành. Chưa xác minh yêu cầu pháp lý tại địa phương hoặc sổ bảo trì thật.
- **Gói máy cục bộ** · `dist/v0.25.0/` gồm mã nguồn, sáu bộ thực hành và trang ngoại tuyến. Kiểm tám mục bằng `SHA256SUMS.txt`, tái dựng trang từ bản giải nén và chạy lại ca mẫu.
- **Giới hạn** · Dùng dữ liệu tổng hợp hoặc phát lại bản trích được đóng kèm. Không mở phần mềm chuyên ngành, không sửa mô hình, ghi CDE, ký duyệt hay công bố. Chưa xác nhận với người làm nghề và hồ sơ tại đơn vị.

Tiếp tục 0.26 với 216 ca nghiệp vụ và sáu tuyến bàn giao liên bộ phận.
<!-- end-check -->

<a id="check-24"></a>
## 19/12/2026 · v0.24.0 · Kết cấu, cơ điện, thay đổi mô hình và giao nộp BIM

Bổ sung 3 lệnh mới và mở rộng cde_check_delivery. Kiểm 3/18 cửa mục tiêu và 15 cửa ngoài phiếu, 2 đầu nối AHU-03 cần xử lý, 8 vấn đề chờ mô hình ống và 1/3 gói chưa có kế hoạch nhóm. Mở so sánh phương án kết cấu và 2 bản xem trước cục bộ về liên kết, xuất tờ. Mã bản xem không thể đi qua plan_actions.

- **Tích hợp** · 36 vị trí, 84 skill và 111 đặc tả. 89 lệnh chỉ đọc ngoại tuyến, 10 lệnh bổ sung khi bật chế độ lập và duyệt, 11 lệnh phụ thuộc kết nối và 1 đặc tả chưa đăng ký. Không tính tám lệnh tương thích tác vụ nền. 37 mẫu chính của 37 lệnh nghiệp vụ có 272 dòng, trong đó 67 dòng cần xử lý theo hồ sơ giả định. Có thêm 7 mẫu dùng hợp đồng gốc và 8 mẫu riêng theo vị trí.
- **Kiểm của Coordinator** · 1.508 bài kiểm qua 127 mô-đun. Giữ gói tiến độ ngắn hạn tương thích, kiểm đúng câu xin xuất tờ, hồ sơ nghiệm thu kèm NCR và phủ định theo từng khu. Chặn nhân đôi tiền, khối lượng, chứng từ, kiểm ngày chốt, giờ công và đối chứng dự báo. Đã mở IFC mẫu bằng ifc_index. Làm mới nguồn kèm skill, chặn tờ phụ thuộc RFI và báo cáo yêu cầu BIM thiếu căn cứ. 84 skill, 111 đặc tả. Đã kiểm 208 lượt tải, hai cách gọi CDE, ca nguồn khảo sát trùng chứng cứ, sai lần sửa gói, thiếu dữ liệu hướng gió, biến thể góc xoay và tên tệp xuất. Kết quả chỉ áp dụng cho bản trích. Chưa kiểm mô hình gốc hay khả năng chịu lực.
- **Gói máy cục bộ** · `dist/v0.24.0/` gồm mã nguồn, sáu bộ thực hành và trang ngoại tuyến. Kiểm tám mục bằng `SHA256SUMS.txt`, tái dựng trang từ bản giải nén và chạy lại ca mẫu.
- **Giới hạn** · Dùng dữ liệu tổng hợp hoặc phát lại bản trích được đóng kèm. Không mở phần mềm chuyên ngành, không sửa mô hình, ghi CDE, ký duyệt hay công bố. Chưa xác nhận với người làm nghề và hồ sơ tại đơn vị.

Tiếp tục 0.25 với giấy phép, vận hành và so quyền trên bản chụp CDE.
<!-- end-check -->

<a id="check-23"></a>
## 19/12/2026 · v0.23.0 · Nền khảo sát, thiết kế và trắc đạc hoàn công

Mẫu hoàn công cho P7 lệch +3, −2, +1 mm, P8 thiếu số đo. Mẫu M07 trùng ở hai hố khoan. Tách P301 thành 12 và 18 m² vẫn phát hiện mã cũ. Hồ sơ vật liệu giữ riêng vách chờ duyệt. Hai trong 16 hố cây cần kiểm. Ba phương án mặt bằng đủ điều kiện, một phương án vi phạm ràng buộc bị loại trước khi chấm điểm.

- **Tích hợp** · 36 vị trí, 80 skill và 108 đặc tả. 85 lệnh chỉ đọc ngoại tuyến, 8 lệnh bổ sung khi bật chế độ lập và duyệt, 11 lệnh phụ thuộc kết nối và 4 đặc tả chưa đăng ký. Không tính tám lệnh tương thích tác vụ nền. 33 mẫu chính của 33 lệnh nghiệp vụ có 230 dòng, trong đó 54 dòng cần xử lý theo hồ sơ giả định. Có thêm 4 mẫu dùng hợp đồng gốc và 8 mẫu riêng theo vị trí.
- **Kiểm của Coordinator** · 242 bài kiểm tích hợp đạt. Thêm bộ nhập một bảng CSV, Excel hoặc JSON có xem trước và tệp nguồn đối chiếu. Kiểm chéo bổ sung chặn biên bản trước ngày bắt đầu, phép trừ sai khi dự báo giờ công, phiếu ngoài kỳ, chứng nhận trước chứng cứ, phiếu lặp giữa sổ hoặc lô, ca đổi múi giờ và nguồn tiêu chuẩn thiếu mã hoặc sai ngày tra. Dùng từ 0.23 trở đi để nhận các sửa lỗi này. Kiểm 80 skill, 108 đặc tả, 180 lượt tải, VI/EN, tuỳ chọn màu và các độ rộng màn hình. Xếp hạng chỉ áp dụng cho hình học và các điều kiện do hồ sơ mẫu mô tả. Ca khác hệ cao độ không được ghép nền.
- **Gói máy cục bộ** · `dist/v0.23.0/` gồm mã nguồn, sáu bộ thực hành và trang ngoại tuyến. Kiểm tám mục bằng `SHA256SUMS.txt`, tái dựng trang từ bản giải nén và chạy lại ca mẫu.
- **Giới hạn** · Dùng dữ liệu tổng hợp hoặc phát lại bản trích được đóng kèm. Không mở phần mềm chuyên ngành, không sửa mô hình, ghi CDE, ký duyệt hay công bố. Chưa xác nhận với người làm nghề và hồ sơ tại đơn vị.

Tiếp tục 0.24 với bản sửa kết cấu, kết nối MEP, thay đổi mô hình, điều phối và gói giao nộp.
<!-- end-check -->

<a id="check-22"></a>
## 19/12/2026 · v0.22.0 · Điều hành theo kỳ và phương án tiến độ

Có 3 lệnh quản lý mới và 2 lệnh tiến độ đã có đặc tả. Đường găng A–B–D dài 1.920 phút. C dự trữ 480 phút. Với hạt giống 42, 486/1.000 lượt trễ mốc. Phương án mẫu 5 ca có đỉnh 10 người và chi phí 9,3 triệu đồng. RFI-17 còn mở ở R03. Dự báo 10,5 tỷ, kịch bản thêm phát sinh 10,8 tỷ đồng.

- **Tích hợp** · 36 vị trí, 76 skill và 103 đặc tả. 79 lệnh chỉ đọc ngoại tuyến, 8 lệnh bổ sung khi bật chế độ lập và duyệt, 11 lệnh phụ thuộc kết nối và 5 đặc tả chưa đăng ký. Không tính tám lệnh tương thích tác vụ nền. 28 mẫu chính của 28 lệnh nghiệp vụ có 197 dòng, trong đó 43 dòng cần xử lý theo hồ sơ giả định. Có thêm 3 mẫu dùng hợp đồng gốc và 7 mẫu riêng theo vị trí.
- **Kiểm của Coordinator** · 103 bài tích hợp đạt. 76 skill hợp lệ. Kiểm 152 lượt tải. Nhập bảng CSV rồi đối chiếu mạng CPM, kiểm ca không có phương án, giới hạn tìm kiếm, tính lặp lại P50 và P80. Mỗi lệnh được so qua MCP, CLI và trang. Phương án chỉ có giá trị trên dữ liệu, giới hạn và bước thời gian đã khai báo.
- **Gói máy cục bộ** · `dist/v0.22.0/` gồm mã nguồn, sáu bộ thực hành và trang ngoại tuyến. Kiểm tám mục bằng `SHA256SUMS.txt`, tái dựng trang từ bản giải nén và chạy lại ca mẫu.
- **Giới hạn** · Dùng dữ liệu tổng hợp hoặc phát lại bản trích được đóng kèm. Không mở phần mềm chuyên ngành, không sửa mô hình, ghi CDE, ký duyệt hay công bố. Chưa xác nhận với người làm nghề và hồ sơ tại đơn vị.

Tiếp tục 0.23 với mốc, lỗ khoan, mặt bằng, hoàn thiện, cảnh quan và đo hoàn công.
<!-- end-check -->

<a id="check-21"></a>
## 19/12/2026 · v0.21.0 · Dự thầu, mua hàng, QS, hợp đồng và kế toán

Phụ lục tăng 25 m ống, tương ứng 9,5 triệu đồng. Kho bàn giao 180 m khả dụng, vật tư về đúng hạn 220 m, còn cần mua 600 m. QS tách 16 m³ kỳ này khỏi 4 m³ cần xác minh. Đề nghị 415 triệu, chứng từ thực nhận 200 triệu. TU-08 còn 5 triệu đồng.

- **Tích hợp** · 36 vị trí, 74 skill và 100 đặc tả. 74 lệnh chỉ đọc ngoại tuyến, 8 lệnh bổ sung khi bật chế độ lập và duyệt, 11 lệnh phụ thuộc kết nối và 7 đặc tả chưa đăng ký. Không tính tám lệnh tương thích tác vụ nền. 25 mẫu chính của 25 lệnh nghiệp vụ có 174 dòng, trong đó 33 dòng cần xử lý theo hồ sơ giả định.
- **Kiểm của Coordinator** · 87 bài kiểm đạt. Đã kiểm 5 lệnh trên cùng dữ liệu ở trang, CLI và MCP. Phát lại với tồn kho của 0.20. Khi giảm 1 m³ mà chưa cập nhật đủ hồ sơ hai kỳ, giữ trống đề nghị. Khi khớp lại còn 413 triệu, không thay chứng từ 200 triệu. 74 skill hợp lệ, 128 lượt tải mẫu và kết quả trên Chrome.
- **Gói máy cục bộ** · `dist/v0.21.0/` gồm mã nguồn, sáu bộ thực hành và trang ngoại tuyến. Kiểm tám mục bằng `SHA256SUMS.txt`, tái dựng trang từ bản giải nén và chạy lại ca mẫu.
- **Giới hạn** · Dùng dữ liệu tổng hợp hoặc phát lại bản trích được đóng kèm. Không mở phần mềm chuyên ngành, không sửa mô hình, ghi CDE, ký duyệt hay công bố. Chưa xác nhận với người làm nghề và hồ sơ tại đơn vị.

Tiếp tục 0.22, nối kiểm soát tuần với giao ban, đường găng, rủi ro, lựa chọn phương án, RFI và dự báo chi phí.
<!-- end-check -->

<a id="check-20"></a>
## 19/12/2026 · v0.20.0 · Nhật trình máy, sản lượng tổ nghề và kho

Thêm 5 skill và 3 lệnh, mở rộng 3 lệnh 0.19 cho 7 vị trí. Ca 8 giờ có 5 giờ làm, 2 giờ chờ và 1 giờ bảo trì. Tách 18 chuyến khỏi thể tích chưa biết. Kiểm F2 đủ 40 tấm, M12 mới 21 m², phiếu E2 sai tuyến E3, R12 thiếu một thanh và W18 là mối sửa. Kho xi măng lệch −2 bao. Lô ống có 180 m khả dụng.

- **Tích hợp** · 36 vị trí, 69 skill và 95 đặc tả. 69 lệnh chỉ đọc ngoại tuyến, 8 lệnh bổ sung khi bật chế độ lập và duyệt, 11 lệnh phụ thuộc kết nối và 7 đặc tả chưa đăng ký. Không tính tám lệnh tương thích tác vụ nền. 20 mẫu chính của 20 lệnh nghiệp vụ có 139 dòng, trong đó 25 dòng cần xử lý theo hồ sơ giả định.
- **Kiểm của Coordinator** · 109 bài tích hợp đạt, gồm 22 bài riêng cho ca máy, tổ nghề và kho. 69 skill hợp lệ. Kiểm 27 bộ đầu vào và đầu ra qua mẫu, MCP, kho thử và 108 lượt tải trên Chrome ngoại tuyến, kể cả màn hình nhỏ và VI/EN. Kho thử khớp cả hai đầu phiếu LC-7.
- **Gói máy cục bộ** · `dist/v0.20.0/` gồm mã nguồn, sáu bộ thực hành và trang ngoại tuyến. Kiểm tám mục bằng `SHA256SUMS.txt`, tái dựng trang từ bản giải nén và chạy lại ca mẫu.
- **Giới hạn** · Dùng dữ liệu tổng hợp hoặc phát lại bản trích được đóng kèm. Không mở phần mềm chuyên ngành, không sửa mô hình, ghi CDE, ký duyệt hay công bố. Chưa xác nhận với người làm nghề và hồ sơ tại đơn vị.

Tiếp tục 0.21 với năm vị trí thương mại, kiểm đồng thời luồng chuyển số tồn sang mua hàng.
<!-- end-check -->

<a id="check-19"></a>
## 19/12/2026 · v0.19.0 · Bàn giao tổ đội, nhật ký, QA/QC và HSE

Đội trưởng có 28 m² mới, 4 m² sửa lại và một máy thiếu phiếu. Khu B còn 15 m² chưa làm và 15 m² chờ đối chiếu. Trong 50 m² có biên bản, chỉ 45 m² đã nghiệm thu. QA/QC giữ T02, T03 ở trạng thái chờ. HSE có một việc đủ xác nhận đóng.

- **Tích hợp** · 36 vị trí, 64 skill và 92 đặc tả. 66 lệnh chỉ đọc ngoại tuyến, 8 lệnh bổ sung khi bật chế độ lập và duyệt, 11 lệnh phụ thuộc kết nối và 7 đặc tả chưa đăng ký. Không tính tám lệnh tương thích tác vụ nền. 17 mẫu chính của 17 lệnh nghiệp vụ có 130 dòng, trong đó 22 dòng cần xử lý theo hồ sơ giả định.
- **Kiểm của Coordinator** · 85 bài tích hợp đạt, 42 bài đạt trong lượt kiểm lại sau khi bổ sung lệnh tạo kho mẫu. Lượt sau có kiểm trùng với lượt trước. Kiểm 17 mẫu chính và hai biến thể, 76 lượt tải, 10 mục ở 10 độ rộng và các tuỳ chọn ngôn ngữ, giao diện ở 12 độ rộng. 64 skill hợp lệ. Kho thử có 19 tệp yêu cầu trên 75 nguồn giả định.
- **Gói máy cục bộ** · `dist/v0.19.0/` gồm mã nguồn, sáu bộ thực hành và trang ngoại tuyến. Kiểm tám mục bằng `SHA256SUMS.txt`, tái dựng trang từ bản giải nén và chạy lại ca mẫu.
- **Giới hạn** · Dùng dữ liệu tổng hợp hoặc phát lại bản trích được đóng kèm. Không mở phần mềm chuyên ngành, không sửa mô hình, ghi CDE, ký duyệt hay công bố. Chưa xác nhận với người làm nghề và hồ sơ tại đơn vị.

Tiếp tục 0.20 với nhật trình máy, sản lượng theo nghề, truy vết vật tư và chênh lệch tồn kho.
<!-- end-check -->

<a id="check-18"></a>
## 19/12/2026 · v0.18.0 · Ba vị trí BIM và Shopdrawing, CSI, tiêu chuẩn và kiểm soát dự án

Bổ sung 3 chức danh, 7 quy trình và 14 lệnh. Mẫu báo cáo tuần tách 650 m² kế hoạch, 600 m² đã làm và 540 m² đã nghiệm thu. Mẫu CSI giữ D3 chờ tính lại và truy được C04 lệch 15 kN. Bản vẽ chờ RFI, điều khoản không đủ quyền và yêu cầu BIM sai phiên bản đều có dòng xử lý riêng.

- **Tích hợp** · 36 vị trí, 61 skill và 89 đặc tả. 63 lệnh chỉ đọc ngoại tuyến, 8 lệnh bổ sung khi bật chế độ lập và duyệt, 11 lệnh phụ thuộc kết nối và 7 đặc tả chưa đăng ký. Không tính tám lệnh tương thích tác vụ nền. 14 mẫu chính của 14 lệnh nghiệp vụ có 114 dòng, trong đó 17 dòng cần xử lý theo hồ sơ giả định.
- **Kiểm của Coordinator** · 1.256 bài kiểm đạt, 61 skill hợp lệ. Đối chiếu 14 lệnh qua CLI, MCP và trang, 56 lượt tải nghiệp vụ, 126 lượt tải bộ thử. Kiểm 288 bước, 180 ghi chú, 72 ca sổ và 108 phép kiểm giao ca. Kiểm VI/EN, ba chế độ màu và màn hình nhỏ. Đã sửa lỗi lần gọi MCP đầu tiên trên Windows khi tạo Excel và liên kết từ thẻ nghề.
- **Gói máy cục bộ** · `dist/v0.18.0/` gồm mã nguồn, sáu bộ thực hành và trang ngoại tuyến. Kiểm tám mục bằng `SHA256SUMS.txt`, tái dựng trang từ bản giải nén và chạy lại ca mẫu.
- **Giới hạn** · Dùng dữ liệu tổng hợp hoặc phát lại bản trích được đóng kèm. Không mở phần mềm chuyên ngành, không sửa mô hình, ghi CDE, ký duyệt hay công bố. Chưa xác nhận với người làm nghề và hồ sơ tại đơn vị.

Tiếp tục 0.19 với nhật ký ca, bàn giao thiết bị và hồ sơ chờ kiểm tra ở khu B.
<!-- end-check -->

## Kế hoạch nghiệp vụ cho 36 vị trí · 19/12/2026

Phạm vi đợt này là lập [lộ trình](../../ROADMAP.md#kế-hoạch-từ-33-lên-36-vị-trí). Ba phiên độc lập lập phiếu cho [11 vị trí công trường](../roles-field-plan.md), [12 vị trí quản lý, kinh tế và hỗ trợ](../roles-management-plan.md) và [10 vị trí thiết kế, tư vấn](../roles-design-plan.md). Coordinator bổ sung [ba vị trí mới, CSI, tra cứu tiêu chuẩn](../roles-specialist-plan.md) và [kiểm soát dự án bằng MS Project, Excel](../project-controls-plan.md), đối chiếu các bước giao nhận và giữ danh sách tệp đóng gói. Đã thêm năm phụ lục vào `servers/release-files.txt` cho lần đóng gói sau.

- **Kiểm danh mục.** Hub v0.17.0 có 33 vị trí và 51 skill. Đối chiếu 75 đặc tả trên trang với các chế độ đăng ký được 49 công cụ chỉ đọc ngoại tuyến, 8 công cụ thêm khi bật lập và duyệt, 11 công cụ phụ thuộc kết nối và 7 công cụ chưa đăng ký. Đề xuất thêm 3 skill theo chức danh, 32 skill nghiệp vụ và 38 tên lệnh mới sau khi loại trùng. 216 ca theo nghề và 6 tuyến liên thông là chỉ tiêu dự kiến.
- **Điểm cần sửa ở 0.18.** Hai câu tự giới thiệu kỹ sư quản lý dự án và giám đốc dự án đang cùng nhận `vn-project-manager`. Bổ sung nhánh `project-controls` dựa vào sản phẩm giao. Thêm ca nhận diện ba nghề mới và ca “làm shop MEP từ bản trích Revit” để tránh gợi ý nhầm CAD.
- **Kiểm độc lập.** Đối chiếu 36 mục nghề, 33 liên kết skill cũ, 236 liên kết nội bộ trong lộ trình và năm phụ lục với danh sách nguồn. Đã kiểm cú pháp 56 đoạn PowerShell, đọc 5 khối JSON và đối chiếu 12 mẫu đối số JSON với lược đồ hiện có. `index.html` vẫn khớp `servers.guide.render()`. Lượt cuối đạt 72/72 bài thuộc `test_release`, `test_page`, `test_roles`, `test_trade_integration`, `test_tables`, `test_acceptance_roles`, `test_coach`, `test_extras`, `test_openbim`, `test_routing` và `test_work_router`. Có cảnh báo `ezdxf` dùng một số hàm cũ của `pyparsing`.
- **Dữ liệu mẫu.** Lịch bốn việc có ba việc găng, kết thúc 16 giờ ngày 30/07/2026 UTC+07. Mẫu IFC/IDS có 2 trong 12 tường không đạt. Bảng kê BIM có một vi phạm và một mục chưa phân công. Phát lại ba mẫu Shopdrawing, Revit và BCF, ghi kết quả trong phụ lục. Thử quy tắc số giả định trong bộ nhớ cho một dòng đạt, một không đạt và một chưa xác định.

Không đổi Hub, phiên bản, trang hoặc gói trong `dist`. Chưa có kiểm thử trực tiếp bằng MS Project, Excel desktop, CSI hay Autodesk trong đợt này. Không thao tác phiên Revit, cài plugin, đồng bộ CDE, sửa hồ sơ thật hay công bố ra ngoài.

## Thuật ngữ xây dựng trong hướng dẫn và bài thực hành · 19/12/2026

Ba phiên rà soát độc lập phần thư viện, bài thực hành và hướng dẫn theo nghề. Coordinator biên tập nguồn, đồng bộ các khóa tiếng Anh và dựng lại [trang ngoại tuyến](../../index.html). Mục [Xây tường](../../index.html#lot) có tiêu đề “Đối chiếu khối lượng, tiến độ và chi phí công tác xây tường (4D/5D)”. Dùng phạm vi nghiệm thu cho hồ sơ QA/QC, lô vật tư cho truy xuất nguồn gốc, bảng thống kê cốt thép cho BBS và kế hoạch thi công ngắn hạn cho lookahead.

Đã kiểm tra danh mục 33 vị trí, 51 skill, 75 công cụ và 42 tài liệu kể cả giấy phép. Cập nhật tên sản phẩm của 12 vị trí và mẫu hướng dẫn QS. Chạy lại 99 phép kiểm giao ca giả lập, biên nhận chỉ đổi mã kiểm tra nguồn. Giữ 66 dòng CSV và văn bản đầu vào của các ca thử. Thông báo từ dữ liệu mẫu được diễn đạt lại khi hiển thị. Trang vẫn tải xuống bản ghi gốc.

Ba câu yêu cầu mới ban đầu thiếu dấu hiệu nhận diện tờ bản vẽ Revit, bản xuất Navisworks và dữ liệu tiến độ. Đã bổ sung căn cứ vào câu yêu cầu và kiểm lại cả sáu công cụ. Giữ cách gọi cũ và bổ sung ba bài định tuyến cho công tác xây tường, tường trong Revit và tường có lỗ mở.

Đạt 1.193 kiểm thử Python. Trang khớp từng byte với `servers.guide.render()`. Tám bộ kiểm tra trang trên Chrome ngoại tuyến đều đạt. Đã kiểm riêng cả năm tình huống xây tường ở bảy chiều rộng trong hai ngôn ngữ và đối chiếu 27 tệp tải xuống của hai bài xây tường và bê tông với dữ liệu trước khi sửa. Không gọi Autodesk, ghi dữ liệu CDE hoặc thay đổi gói trong `dist/`.

## Sáng, tối và ngôn ngữ trang · 19/12/2026

Coordinator tích hợp giao diện sáng, tối và theo hệ thống, mặc định tiếng Việt. Ba phiên độc lập dịch phần tĩnh và thư viện, hướng dẫn theo nghề và các bài thực hành. [Trang ngoại tuyến](../../index.html) nhúng dữ liệu từ năm tệp JSON trong `templates/`. Nhãn sơ đồ, số đo và mô tả ảnh đổi theo ngôn ngữ. Hai minh họa không có chữ và các ảnh kiểm chứng AutoCAD vẫn dùng chung. Các tệp mẫu, dữ liệu kỹ thuật và tài liệu gốc giữ nguyên. Phần đọc có bản tóm lược tiếng Anh cho 41 tài liệu và 18 skill chuyên môn. Các skill theo nghề dùng nội dung tiếng Anh của từng bước.

Kiểm trên Chrome ngoại tuyến bằng [bài thử tùy chọn](../../tests/preferences_page.cjs). Đã kiểm thay đổi giao diện khi hệ thống chuyển màu, lưu và chặn lưu cục bộ, giữ nội dung đang nhập, 33 nghề qua 8 bước, nhãn hình và 9 mục ở 12 chiều rộng. Tất cả sáu bộ kiểm nghiệp vụ cũ và bộ kiểm điều hướng đều đạt. Không thao tác Autodesk, CDE hoặc thay đổi gói đã phát hành.

## Minh họa AutoCAD · 19/12/2026

Mục [Từ ứng dụng đến số đo](../../index.html#field) dùng [minh họa AI](../../templates/cad-illustration.png) cho cả hai thẻ AutoCAD. Bản vẽ và nhà có giếng trời là ý tưởng minh họa. Các số đo chỉ áp dụng cho hình chữ nhật trong bản trích. Nút xem và tải ảnh gốc dùng đúng bản chụp năm 2024 hoặc 2025. Kiểm giao diện bằng Chrome ngoại tuyến ở 320, 390, 860, 1.260 và 1.440 px. Giữ nguyên kết quả cũ và gói đã phát hành. Không mở Autodesk.

## Giao diện trang ngoại tuyến · 19/12/2026

Theo yêu cầu chỉnh giao diện sau 0.17.0, Coordinator cập nhật trang gốc và các nguồn trong `templates/`. Trang nhúng toàn bộ kiểu hiển thị, mã điều hướng và ảnh bìa. Người dùng có thể chọn nhanh 8 vị trí, lọc 33 nghề theo 5 nhóm và chuyển giữa 9 mục thực hành. Giữ nguyên danh mục theo byte và các liên kết tới bài cũ. Không thay phiên bản Hub hoặc ghi đè `dist/v0.17.0/`.

Đã kiểm trên Chrome ngoại tuyến. [Bài kiểm điều hướng](../../tests/navigation_page.cjs) mở từng vị trí, kiểm tệp ZIP với Python, menu, phím Escape, liên kết trực tiếp, lịch sử trình duyệt và 9 mục ở 10 chiều rộng từ 320 đến 1.440 px. Sáu bộ kiểm trang hiện có đều đạt, gồm 264 bước học, 33 thẻ lưu và các mẫu nghiệp vụ. Kích thước nhỏ được thử bằng cửa sổ trình duyệt. Chưa thử thiết bị di động thật. Không gọi Autodesk hoặc dịch vụ CDE.

## Đợt 0.17.0 · Rà trước 1.0 · 19/12/2026

Đối chiếu ba dòng còn lại trong ROADMAP của gói v0.14.0. V0.15.0 và v0.16.0 đã dựng lại từ bản giải nén sạch, kiểm lại lần lượt 5 và 6 dấu băm. Đợt cuối có mười phiên triển khai chia theo lượt, tối đa ba phiên cùng lúc bên cạnh một Coordinator. Bốn phiên Sol 6.2 high làm sổ nghề, Excel và hai bộ kiểm trình duyệt. Sáu phiên Astra 6.3 high kiểm IFC/IDS, BCF, hình chiếu, giấy phép và rà độc lập nội dung nghề cùng dữ liệu vận hành. Coordinator giữ hợp đồng và mã kiểm bàn giao, trích nguồn, giao ca, định tuyến, Hub, tích hợp trang, kiểm cài đặt, nghiệm thu và phát hành. Đã nhận kết quả các nhóm, không giao trùng.

| Phần | Kết quả kiểm và sửa |
|---|---|
| Nghề và giao ca | 33 câu giới thiệu, 264 thẻ, 33 sổ đủ trường và 33 sổ CHO có lỗi. Rà 1.074 ô, sửa nội dung 11 ca, gồm ngày hẹn, chênh ngân sách, phạm vi và thẩm quyền. 99 phép kiểm bổ sung gồm thiếu minh chứng, sai lần sửa, lưu và mở lại đúng ghi chú trong kho mô phỏng. Kiểm cả lặp yêu cầu và cách ly dự án. |
| Trang học | 165 ghi chú đối chiếu theo byte, 33 CSV nháp và 33 thẻ đã lưu rồi khôi phục. Đã tách lời giải khỏi bước làm thử và ghi chú tải. Bản đầy đủ cho người kèm vẫn có đáp án. Đổi nghề, mất nguồn và chưa nộp bài đều được thử. |
| IFC và IDS | IfcOpenShell 0.8.5 đọc và ghi lại ba mẫu IFC2X3, IFC4 và IFC4X3_ADD2. Giữ 11, 24 và 11 khóa IfcRoot. 11 ca gồm W01 lỗi 2/12 và bản thử đủ trường 12/12. Đọc IDS với XSD cục bộ, không kết luận về cấp chịu lửa. |
| BCF | bcf-client 0.9.0 đọc hai chủ đề mẫu 2.1 và một chủ đề 3.0. So hai góc nhìn, cặp GUID và 9.600 tia kiểm phần nhìn thấy. Vùng giao hai tường mẫu 0,12 m³. Chưa kiểm bộ XSD BCF hoặc trình xem của bên nhận. |
| COBie và FM | `bim_handover` đọc hai JSON đã đăng ký. Dữ liệu CS-FM-1 gồm 17 dòng thuộc bảy bảng, một quạt và hai bơm. Năm ca × hai chế độ qua stdio. Chặn các ca 7, 4 và 3 lỗi, giữ cảnh báo khi hết bảo hành. Sổ 28 cột đã thử nhập lại bằng SQLite trong bộ nhớ, nhận ra thiếu, lặp và thay giá trị. Lệnh CLI tạo và đọc lại đúng nháp. Đã tách câu hỏi khi cả tài sản và biên nhận CDE cần kiểm. |
| Cài đặt | Cài ngoại tuyến hai mức từ bộ wheel đã kiểm dấu băm vào môi trường tạm. Kiểm lần lượt 6 và 39 gói, mỗi bước có 22 bài lõi. 13 gói chỉ định, 26 gói bắc cầu. Rà 60 tệp thông báo của 35 gói. Bốn gói cần đối chiếu giấy phép thêm. Không kèm wheel, plugin hoặc thư viện trong ZIP. |
| Excel | Thử lại trên bản sao bằng Excel 16.0 build 20625. Phiếu 4D/5D bốn trang, tài sản tám trang. Dù Excel báo mã A4, PDF trực tiếp vẫn là Letter. Hai bản A4 chuyển riêng đã đối chiếu văn bản, nội dung 494 ô và rà đủ 12 ảnh trang. Bảng băm riêng ở `output/pdf/`. Chưa in giấy. |
| Tích hợp | 1.189 bài Python đạt. Chrome ngoại tuyến kiểm 117 tệp ở mục bàn giao và 68 tệp ở năm bộ CDE, 4D/5D, Navisworks, thép tồn và BBS, bảy độ rộng 320–1.280 px. Hai bài .NET giả lập, Node và sáu thông điệp giao thức đạt. 51 skill, 33 nghề, 63 hợp đồng và 75 đặc tả trên trang. |
| Đóng gói | Sửa trùng tên biến giữa ca FM và Navisworks trong bài kiểm phát hành. Kiểm liên kết hướng dẫn trong từng ZIP. Đã thử giải nén cô lập, đối chiếu 66 sổ bằng CLI, 99 phép giao ca, năm cặp bàn giao, IFC/IDS, BCF 2.1 và 3.0, CDE và 4D/5D. ZIP nguồn 657 tệp. Sáu bộ mẫu có 35, 10, 18, 18, 18 và 114 tệp. Kiểm tám SHA-256 và dựng lại cả chín tệp kể cả bảng băm. |

Đã hoàn thành phần có thể nghiệm thu cục bộ trước 1.0. [Biên bản theo ứng dụng](../acceptance.md) và [việc cần môi trường thật](../../ROADMAP.md) phân biệt lượt trực tiếp trước, kiểm thư viện, phát lại và mô phỏng. Chưa nghiệm thu tại công trình hoặc qua hệ thống của bên nhận. Đợt 0.15.0–0.17.0 không gọi Autodesk, không truy cập phiên Revit khác, không ghi CDE, cài plugin, sửa hồ sơ thật hay công bố GitHub.

## Đợt 0.16.0 · Đối soát CDE · 19/12/2026

Đã dựng lại v0.15.0 từ ZIP sạch, sáu tệp giống nhau. Không có đích CDE thật dành cho phép thử. Năm phiên triển khai theo nhóm tối đa ba phiên đồng thời bên cạnh Coordinator. Astra 6.3 high kiểm phạm vi đọc, biên nhận và kiểm toán độc lập. Sol 6.2 high làm máy chủ giả lập và kiểm trang. Coordinator giữ chính sách đối chiếu, quy tắc giao nộp, mẫu, Hub, trang, kiểm tích hợp, tài liệu và đóng gói.

| Phần | Bằng chứng |
|---|---|
| Thu bản chụp | Máy chủ 127.0.0.1 cổng tạm, dữ liệu tổng hợp, không nhận thông tin xác thực. Kiểm 0, 1, 100, 101 và 500 dòng mỗi tập. Chặn 501 dòng, sai phiên, vòng con trỏ, thiếu quyền đọc và đổi tài khoản. Mỗi ca công khai dùng sáu GET gồm cả status trước và sau. |
| Đối soát | Rà giao quyền dự án và tài liệu, mã lần sửa, ETag, SHA-256, BEP và ma trận trách nhiệm. Tám ca gồm đủ điều kiện rà, từ chối, sai phiên bản, thiếu phân công, tìm lại biên nhận, trùng yêu cầu, chưa rõ và chủ đề thay đổi. Phát lại đúng một chủ đề tạo mới trong hai nháp BCF 2.1 của v0.14.0. |
| Kiểm độc lập | 17 bài riêng, gồm 48 tổ hợp chuyển trạng thái. Đã sửa lỗi chấp nhận lịch sử mâu thuẫn, dùng ETag đã bị thay và chủ đề có trước phiên bản tài liệu. Kiểm cả trường hợp thiếu biên nhận trung gian. |
| Tích hợp | 63 bài theo mẫu `test_cde*.py`, thêm Hub stdio trên kho SQLite tách biệt. Chrome ngoại tuyến kiểm tám ca ở bảy độ rộng từ 320 đến 1.280 px và 16 JSON giống từng byte với CLI. Các bài kiểm trang 4D/5D, Navisworks, kho thép và BBS tiếp tục đạt. |
| Tái lập | Lần đầu kiểm từ bản giải nén gặp lỗi Windows giữ tệp SQLite do bài stdio dọn kho trước khi dừng Hub. Đã đổi thứ tự dọn cho cả CDE và 4D/5D, giữ bản chưa đạt ngoài thư mục phát hành. |
| Phát hành | 1.102 bài Python, hai phiên bản .NET giả lập, máy khách Node và sáu thông điệp giao thức. 51 skill, 33 vị trí, 63 hợp đồng trong read_tools và 75 đặc tả trên trang. ZIP nguồn 619 tệp. Các bộ BBS, Navisworks, 4D/5D, CDE có 35, 10, 18 và 18 tệp. Kiểm SHA-256 và dựng lại từ bản giải nén sạch. |

Chỉ đọc mô phỏng và phát lại. Chưa kiểm tài khoản hoặc biên nhận nhà cung cấp, BCF API thật, chống trùng phía máy chủ và đối soát sau giao dịch thật. Không gửi, cài plugin, gọi Autodesk hoặc công bố. Lệnh đồng bộ CDE vẫn tắt. Mốc tiếp theo rà nghề, IFC/IDS, BCF, COBie/FM, cài đặt, giấy phép và kết quả từng ứng dụng trước 1.0.

## Đợt 0.15.0 · Hai lần chốt 4D/5D · 19/12/2026

Người dùng giao Coordinator duy nhất làm liên tục đến hết ROADMAP trước 1.0. Đã xác minh v0.14.0 trước khi bắt đầu. Bảy phiên triển khai theo nhóm tối đa ba phiên đồng thời bên cạnh Coordinator. Bốn phiên Astra 6.3 high cho lịch, phân bổ, tiền và kiểm toán độc lập. Ba phiên Sol 6.2 high cho bảng nhập, bảng tổng hợp và kiểm trang. Coordinator giữ hợp đồng, nguồn, chênh lệch giữa hai lần sửa, báo cáo mẫu, trang, CLI, kiểm tích hợp và phát hành.

| Phần | Kết quả kiểm |
|---|---|
| Nguồn | Bốn JSON, WBS CSV, BOQ XLSX cùng phạm vi DEMO-VN/T02. Kiểm trường lặp, nguồn, lần sửa, mã đo, lịch, quan hệ FS, ngày chốt, vùng và thời hạn giá. Không đọc hồ sơ thật. |
| Liên kết | Hai việc nhận 3 và 9 m³ ở A. Bản B nhận 5,76 và 8,64 m³. Mỗi cơ sở đo phân bổ đúng một lần. Ván khuôn tính m² riêng. Tổng A 25.860.000 đồng, B 31.025.000 đồng. Chênh lệch do lượng và quy tắc đo, giá, phạm vi lần lượt là 4.080.000, 720.000 và 365.000 đồng. Ngày kết thúc dự báo từ 05/05 sang 07/05/2026. |
| Đối chứng | Hai báo cáo mô phỏng cho từng lần sửa. Tính lại mẫu bằng lịch duyệt ngày và phân số. Ca sai mã và tỷ lệ, thiếu giá, lệch báo cáo đều chặn tổng chênh lệch. Chưa có báo cáo và ý kiến của Planning hoặc QS thực tế. |
| Excel | openpyxl mở được nhưng Excel desktop từ chối trang tổng hợp có selection thuộc vùng cố định đã bỏ. Đã giữ hàng tiêu đề cố định, thêm kiểm hồi quy và kiểm lại trên bản sao với Excel 16.0 build 20625. Đủ bốn trang PDF, không tràn số hoặc thừa trang. Workbook đặt A4, PDF máy thử ra Letter. Chưa in giấy. |
| Trang | Chrome ngoại tuyến, bảy kích thước, bốn ca, ba công việc, 12 tệp tải khớp byte với đầu vào đóng gói và bốn kết quả khớp CLI. Kiểm hồi quy Navisworks, BBS và kho. |
| Nghiệm thu | 1.038 bài Python đạt gồm 82 bài theo mẫu `test_link*.py` và một bài Hub stdio mới. Hai bài .NET mô phỏng, Node, sáu thông điệp, 74 đặc tả công cụ, 51 skill và 33 vị trí. Vẫn giữ số hợp đồng do kích hoạt `bim_link_4d5d` sẵn có. |
| Gói cục bộ | `dist/v0.15.0` có ZIP nguồn 607 tệp và ba ZIP BBS 35, Navisworks 10, 4D/5D 18 tệp. Đối chiếu năm mã SHA-256 và dựng sạch. |

Tiếp theo kiểm CDE trong môi trường riêng, chỉ đọc. Không có đích được cấp thì dùng mô phỏng và ghi rõ các phần chưa nghiệm thu. Giữ phần thử trực tiếp v0.14.0 chờ môi trường. Không thay đổi ứng dụng Autodesk, gửi CDE hoặc công bố GitHub.

## Đợt 0.14.0 · Navisworks và BCF ngoại tuyến · 19/12/2026

Người dùng chọn tiếp tục ngoại tuyến và ghi rõ phần chờ thử trực tiếp. Sáu phiên triển khai đã bàn giao theo hai lượt, tối đa ba phiên cùng Coordinator tại một thời điểm. Ba phiên Astra 6.3 high phụ trách thu báo cáo, so bảng kiểm và kiểm toán tích hợp độc lập. Hai phiên Sol 6.2 high kiểm BCF và trang. Một phiên Sol 6.2 medium phụ trách gói phát hành. Coordinator giữ hợp đồng Hub, mẫu, CLI, định tuyến, trang, tích hợp và nghiệm thu.

| Phần | Kết quả kiểm |
|---|---|
| Đọc và phân trang | 11 bài thu, 15 bài so và 9 bài tích hợp với kết nối giả lập. Kiểm phiên đầu và cuối, ba báo cáo, mã trùng, cắt trang, con trỏ có chữ ký và thay đổi lần sửa. Dừng khi mất phản hồi. Ngoại tuyến chỉ kiểm được cấu trúc và độ khớp của trang. |
| Hub | `navis_reconcile_saved` nhận bản trích và bảng kiểm độc lập. Kiểm lô 0, 100, 101 và 199 kết quả. Lô trên 100 vẫn so được trong giới hạn 256 KiB, chặn lập nháp. Đã thử qua MCP stdio, CLI và định tuyến. |
| Mẫu | Hai phép kiểm trùng tên. Bốn kết quả của một nhóm trên hai trang. Ca khớp cho hai nháp Open, ba mã kết quả. Ca lệch phát hiện thiếu, thừa, lệch trạng thái và dấu. Approved và Resolved chặn nháp kể cả khi khớp. Không đóng vấn đề cũ. |
| Đọc BCF | 15 bài riêng. Đã so BCF 2.1 bằng thư viện chuẩn và bcf-client. Mã SHA-256 của tệp mẫu là `597f6abb5fb8aabc63fda3b3c9be92e97a8575d0dc41b99dfcac3faebfbe1948`. Chỉ có văn bản và nhãn. |
| Trang | Chrome ngoại tuyến tại bảy chiều rộng 320–1.280 px. Ba ca, tám tệp tải khớp từng byte với dữ liệu đóng gói và kết quả CLI. Kiểm lại 20 lượt tải kho, 12 lượt tải BBS và 14 sơ đồ. |
| Bộ kiểm | 955 bài Python đạt, trong đó 75 bài theo mẫu `test*navis*.py`. Hai bài .NET mô phỏng và máy khách Node đạt. Kiểm sáu thông điệp, 74 đặc tả, 51 skill và 33 vị trí. Trang khớp bản dựng. |
| Phát hành | [Ba ZIP, trang và bốn mã SHA-256](../release.md) ở `dist/v0.14.0`. Nguồn 580 tệp, BBS 35 tệp và Navisworks 10 tệp. Chưa công bố bên ngoài. |

**Chờ thử trực tiếp.** Chưa có Manage với NWF và phép kiểm được giao, chưa có ứng dụng bên nhận. Cần kiểm phiên, mô hình, lần sửa, phép kiểm, đơn vị, dấu, tập ID, trạng thái, phân trang và kết quả nhập BCF theo [hướng dẫn](../navis-trial.md). Không gọi Autodesk, chạm phiên Revit khác, chạy lại clash hay đồng bộ CDE trong đợt này. Chưa khởi động v0.15.0.

## Đợt 0.13.0 · Cây thép tồn và chi phí cắt · 19/12/2026

Bốn phiên độc lập đã bàn giao. Hai phiên Astra 6.3 high triển khai thuật toán cắt và kiểm toán độc lập. Hai phiên Sol 6.2 high triển khai chi phí và bảng Excel. Coordinator giữ hợp đồng `bbs_stock_review`, điều hướng, dữ liệu mẫu, trang, CSV, CLI, tích hợp, kiểm in và đóng gói. Không mở hoặc gọi Autodesk. Chỉ đối chiếu SHA-256 hai RVT với bản trích đã có.

| Phần | Kết quả kiểm |
|---|---|
| Cắt và tồn | 9 bài, gồm 1.890 ca nhỏ so với vét cạn. Thêm 250 ca ngẫu nhiên do Coordinator thử có thay đổi chiều dài, hao và lượng tồn. Tối thiểu số cây mới rồi tổng chiều dài đầu vào. Ngân sách riêng 100.000 lượt xét vị trí cho bài toán kho. |
| Kiểm toán | 14 bài riêng kiểm số lượng từng Mark, quy cách, lượng tồn, trạng thái và cân chiều dài trước khi tính tiền. Bản B dùng 40.250 mm gồm 36.279 mm cắt, 39 mm hao và 3.932 mm dư. |
| Chi phí | 9 bài riêng. Với kho mẫu, tiền mua mới và phí cắt là 346.500 đồng ở A và 471.500 đồng ở B. Thiếu giá Ø 15,9 mm thì vẫn hiện phí cắt và không tính tổng. |
| Bảng tính | 5 bài riêng. Hai bản Excel, mỗi bản bốn trang tính. Đã xuất PDF bằng Excel 16.0 build 20625 trên bản sao, mỗi bản bốn trang. Chưa in giấy. |
| Tích hợp | 8 bài mới cho kho và 1 bài MCP stdio. Sáu tình huống CLI khớp. Chrome ngoại tuyến kiểm 20 lượt tải kho, 12 lượt tải BBS và bảy chiều rộng 320–1.280 px. Bổ sung dòng hợp đồng thiếu trong tài liệu sau lượt kiểm đầu. |
| Phát hành | 904 bài Python đạt, gồm 254 bài BBS. Hai bài .NET mô phỏng, máy khách Node và 6 thông điệp đạt. Danh mục 73 đặc tả, 51 skill, 33 vị trí. Gói nguồn 568 tệp và gói BBS 35 tệp tại `dist/v0.13.0`. |

Kho và giá đều giả định. Chưa kiểm số dư công trình, hiệu lực báo giá hoặc giá vốn. Các bản là phương án thay thế cùng số dư ban đầu. Không nhập kho, giữ chỗ, phát hành đơn mua hay xác nhận gia công. [Cách kiểm và giới hạn](../bbs-stock.md).

## Đợt 0.12.0 · QS kiểm hai bản BBS · 18–19/12/2026

Ba phiên độc lập đã bàn giao. Hai phiên Astra 6.3 high kiểm nguồn và hình học. Một phiên Sol 6.2 high phụ trách đóng gói. Coordinator tích hợp CLI, bài thực hành QS, bảng tính, trang, kiểm nghiệm và gói cục bộ. Không mở hoặc gọi Autodesk trong đợt này.

| Phần | Kết quả kiểm |
|---|---|
| Nguồn | 14 bài cho cặp bản trích. Chặn thiếu, trùng, khác tầng, chủ hoặc phạm vi. Báo nghi đổi hoặc tái dùng Mark. Giữ số dòng ở danh sách nguồn trước khi sắp xếp. |
| Hình học | 16 bài phát lại độc lập. Tổng Revit trừ đường tim lần lượt 4,316225 và 8,052971 mm. Kiểm móc 90° và 135°, nối 400 và 550 mm, đường tim, vị trí và kg. |
| Thực hành | 7 bài tích hợp mới. T01 ở dòng 1 của A, dòng 6 của B. Hai dòng chờ kỹ sư kiểm trong CSV giả định. D01 tăng 2,691 kg và T01 tăng 0,234 kg. |
| Excel desktop | Mở 2 bản sao chỉ đọc. Sửa lỗi 2 dòng tổng bị đẩy sang trang riêng. Excel 16.0 build 20625 xuất 11 trang PDF mỗi bản, 8 trang tính và 7 hình mỗi bản. Rà lại vùng in, nhãn và 3 ngắt trang hình. |
| Trang | Chrome ngoại tuyến, 14 sơ đồ, 12 lượt tải, 7 chiều rộng từ 320 đến 1.280 px. So JSON với CLI, so CSV mẫu và Excel từng byte. HTML khớp render. |
| Phát hành | 3 bài cho lệnh đóng gói, kiểm hai lần dựng và gói giải nén. Danh sách 553 tệp nguồn và 14 tệp BBS. Đối chiếu SHA-256 riêng cho hai ZIP và trang tại `dist/v0.12.0`. |

Đạt 858 bài Python, gồm 209 bài BBS và 12 bài roles/page. Hai bài .NET trên tiến trình mô phỏng, máy khách Node, 6 thông điệp, 72 đặc tả, 51 skill, 33 vị trí. Chưa kiểm hồ sơ công trình, máy in thực hoặc phiên làm việc với QS thật. Một đường tim đại diện không chứng minh được mọi thành viên trong bộ đều giống nhau. Không có xác nhận gia công hoặc phê duyệt kỹ thuật. Hai RVT nằm ngoài gói, chỉ dùng bản trích thử từ v0.11.0.

## Đợt 0.11.0 · Bóc thép và bảng thống kê BBS

INT kiểm [hai tệp RVT](../revit-bbs.md) qua RevitBridge 2.5.2 trên Revit 2024.3. Chỉ dùng tiến trình đã ghim của CS-Bridge-Test. Hai lượt dò trong tài liệu phụ đã hoàn tác. Đã bỏ lượt có móc vượt biên cột thử. Các giao dịch tạo mẫu chỉ ghi vào hai dự án mới. Đã lưu, đóng và mở lại cả hai tệp, đối chiếu mã băm và bảy Mark mỗi bản. Kết quả lệnh đọc động ghi `unknown`. Đã kiểm độc lập bản ghi trước và sau khi lưu, tài liệu đang mở không đổi và cả hai tệp mẫu đã đóng.

| Phiên | Bài sau tích hợp | Hạng mục |
|---|---:|---|
| AC | 14 | Đường kính, tổng kg theo Mark và nhóm, so hai phiên bản |
| AD | 14 | Cắt riêng theo mác và đường kính, giới hạn tìm kiếm và xác minh số cây |
| AE | 19 | Định tuyến BBS. INT thêm kiểm cấm đọc mô hình và đo thép cấu tạo đã có |
| AF | 11 | Bảng tính BBS, thay đổi, nối chồng và hao cắt |
| AG | 8 | Hình chiếu đường tim và cung tròn |
| AH | 9 | Xuất CSV và chặn dữ liệu có nguy cơ trở thành công thức |
| AI | 16 | Kiểm toán riêng số thanh, khối lượng và bảo toàn chiều dài cắt |
| AJ | 9 | Chênh lệch theo mác và đường kính |
| AK | 13 | ID thanh, loại, hình, móc, chủ và tầng |
| AL | Tài liệu | [Bàn giao QS](../bbs-handover.md) và [sổ sai lệch](../../templates/bbs-handover.csv) |
| Kiểm hình học | 36 | Đường tim phẳng gồm đoạn thẳng và cung, kiểm cặp nối chồng đã khai báo |
| Sơ đồ Excel | 8 | Biểu đồ XY cho từng Mark và nhãn kích thước |
| INT | 16 | Hai lần đọc lại, tệp bàn giao, nội dung biểu đồ, API và MCP stdio |

INT đã kiểm tra bước làm tròn 10 mm từng thanh trong mẫu, xử lý sai lệch ID móc, ID chủ bản mốc và bổ sung phần liên kết biểu đồ khi ghi Excel. Đạt 818 bài Python, hai bài .NET, máy khách Node, 6 thông điệp, 72 đặc tả và 51 skill. Đã thử cả hai bản, 14 hình thanh, 10 tệp tải mới và bảy độ rộng trình duyệt trên [trang BBS](../../index.html#bbs). Đã mở lại cả hai bảng tính bằng openpyxl, chưa xác minh in trên Excel desktop.

Bản A có 11 thanh với 32,813 kg lý thuyết, bản B có 13 thanh với 35,738 kg. T01 tăng 150 mm, D01 thêm hai đai. Cả hai phương án cần 5 cây theo quy cách thử 11.700 mm, hao 3 mm mỗi thanh. Chưa xét tồn kho và biện pháp thi công. Chỉ phát hành dữ liệu đã tách khỏi máy thử, giữ tệp RVT trong thư mục cục bộ.

## Đợt 0.10.0 · Khối lượng kết cấu bê tông cốt thép

INT đã kiểm tra [hai phương án sàn](../../index.html#concrete) trên Revit 2024.3 qua RevitBridge 2.5.2. Chỉ ghim CS-Bridge-Test. Đã loại sàn nhiều lớp và lượt cấu hình sai điều kiện mép sàn, xác minh hoàn tác từng lượt. Lượt cuối dùng hai móng, hai cột, một dầm, một sàn và bốn thanh thép trong C01. Thay bề rộng sàn từ 3.000 thành 3.600 mm. Mỗi trạng thái có sáu cấu kiện bê tông với bảy cặp tiếp xúc.

| Phiên | Bài mới sau tích hợp | Kết quả |
|---|---:|---|
| Y · Hình học | 17 | Kiểm thể tích, mặt tính cốp pha, tiếp xúc và khối chồng lấn |
| Z · Chi phí | 13 | Ghép Mark với WBS, BOQ và lịch, đối chiếu bản cũ và tính tiền |
| AA · Định tuyến | 17 | Phân biệt bản trích với Revit đang mở. INT bổ sung kiểm trường hợp thiếu riêng dữ liệu thép |
| AB · Excel | 11 | Tổng hợp theo tầng, cấu kiện, tiếp xúc, tiến độ và giá, WBS, so bản |
| Kiểm chéo | 34 | Đọc sáu vòng biên, kiểm thanh thẳng và bổ sung trang tính thép |
| INT · Quy trình | 13 | Tích hợp skill, schema, bản ghi, hai phương án, kiểm qua MCP stdio |

Cả 645 bài Python, hai bài .NET, máy khách Node, 6 thông điệp, 71 đặc tả và 50 skill đều đạt. Đã thử chuyển phương án, chọn từng cấu kiện, tải bảng và bản ghi trên trang ngoại tuyến ở bảy độ rộng. Các phiên triển khai chỉ xử lý dữ liệu ngoại tuyến, INT thực hiện phép thử trực tiếp.

Bản B có 7,938 m³ bê tông và 44,97 m² cốp pha, tăng 0,72 m³ và 3,84 m². Khối lượng lý thuyết 17,456 kg chỉ tính bốn thanh đã dựng thử. WBS, lịch và đơn giá là ví dụ, tổng tiền chưa gồm thép. Hai trạng thái dùng chung một mô hình thử, không lưu thành hai tệp. [Xem số đo và điều kiện áp dụng](../revit-concrete.md).

RevitBridge báo `committed` và ghi nhận Create Storage trong tài liệu mẫu phụ đã đóng. Giao dịch trên tài liệu đích trả RolledBack. Dấu kiểm mô hình không đổi. Sau lượt cuối, truy vấn ID trả 0/16 phần tử và một phép đọc độc lập xác nhận cả năm nhóm trở về 0. Đã tách biên nhận nội bộ khỏi bản trích công khai.

## Đợt 0.9.0 · Cửa đi và lỗ mở Revit 4D/5D

INT thử trên Revit 2024.3 qua RevitBridge 2.5.2, chỉ trong tài liệu CS-Bridge-Test riêng. Đã tạo tạm hai tường, một cửa đi và ba lỗ mở. Đã đọc đường biên ô cắt, phần tử chèn, diện tích, thể tích và mã gắn thử. Giao dịch đã hoàn tác. Biên nhận thực thi mã động ghi `outcome=unknown`. Hai truy vấn độc lập xác nhận sáu ID không còn tồn tại và số tường, cửa, lỗ đều trở về 0. Tài liệu giữ nguyên và không lưu. [Phép thử và phạm vi áp dụng](../revit-openings.md) · [Sơ đồ, dữ liệu và bảng tính](../../index.html#lot).

| Phiên | Bài mới | Kết quả |
|---|---:|---|
| U · Đối chiếu cửa và lỗ | 19 | Ghép đúng ID tường chủ, kiểm kích thước, biên và vị trí chồng lấn |
| V · Khối lượng vật lý và BOQ | 17 | So số đo Revit với khối lượng sau khi trừ mọi ô. Tính riêng khối lượng theo từng quy tắc hợp đồng |
| W · Định tuyến | 14 | Phân biệt tường đặc với lô có cửa hoặc lỗ, phân biệt bản trích với phiên Revit đang mở. Kiểm lại 37 bài cũ |
| X · Excel | 8 | Sáu trang tính cho mỗi quy tắc, ghi rõ phần trừ và nguồn số liệu |
| Đọc mặt đứng | 15 | Đo ô cửa ở chân tường và vòng kín bên trong. Kiểm lại theo vị trí cửa và biên lỗ mở |
| INT · Tích hợp | 11 | Mười bài kiểm bản ghi, dữ liệu liên ngành và lỗi nhận dạng. Một bài đầu cuối qua MCP stdio |

Sau kiểm tra chéo, INT chặn nhầm ID với tầng hoặc Type, sai cao độ, tráo loại cửa và lỗ, đồng thời ghi rõ quy tắc BOQ trong Excel. Đạt 540 bài Python, hai bài .NET và kiểm tra máy khách Node. Đã kiểm 70 đặc tả, 49 skill, 6 thông điệp, 23 tệp tải từ trang và bảy độ rộng trình duyệt.

Số đo lấy trực tiếp từ Revit. Mã thử, lịch WBS, hồ sơ QA/QC và đơn giá là giả định. Với cùng bốn ô cắt, tính theo ngưỡng lớn hơn 0,25 m² được 7.111.056 đ, từ 0,25 m² được 7.048.556 đ và trừ mọi ô được 7.000.556 đ. XAY-02 trễ hai ngày làm việc ở cả ba trường hợp. Phạm vi đã kiểm là tường thẳng đứng và ô chữ nhật xuyên tường.

## Đợt 0.8.0 · Kiểm chứng RevitBridge 4D/5D

INT thực hiện thử nghiệm trên một phiên Revit 2024.3 riêng, rvt-mcp 2.5.2. Hai tường tạm được tạo, gán mã, đọc số đo bằng Revit API và hoàn tác. Biên nhận mã động có outcome unknown. Đã kiểm tra sau giao dịch qua hai truy vấn độc lập, cả hai ID đều vắng mặt, số tường về 0 và tài liệu chưa sửa. [Chi tiết phép thử](../revit-lot.md) và [tệp thực hành](../../index.html#lot).

| Phiên | Bài riêng | Kết quả |
|---|---:|---|
| R · Ghép tường | 14 | Kiểm theo ID độc lập thứ tự, nguồn, lần sửa, tầng, Type và từng chiều của dòng QS |
| S · Đối chiếu số đo | 14 | So Area và Volume với số đo tính từ kích thước. Chặn tường có lỗ, dòng trùng và sai số vượt 0,000001 m² hoặc m³ |
| T · Điều phối | 16 | Phân biệt bản trích và mô hình đang mở, ưu tiên RevitBridge khi đọc và dừng khi nguồn chưa rõ |
| INT · Thử tích hợp | 11 | Mười bài về dữ liệu thực nghiệm, bảng tính, mã WBS/BOQ và hai lỗi phát hiện khi kiểm tra độc lập. Một bài thử qua MCP stdio có cả trường hợp sai thể tích |

INT đã bổ sung kiểm tra cùng Type phải cùng bề dày và hộp bao đủ chứa tiết diện tường, kể cả khi trục tường xoay. Cả 456 bài Python, hai bài .NET và máy khách Node đều đạt. Kiểm 69 đặc tả, 49 skill và 6 thông điệp. Thử bốn tình huống, 13 tệp tải từ trang và bảy độ rộng trình duyệt.

Số đo và mã gắn thử được đọc trực tiếp từ Revit. Phần định giá 7.932.000 đồng, hoạt động XAY-02 trễ hai ngày làm việc và các tồn tại QA/QC sử dụng hồ sơ giả định. Chưa kiểm thử hồ sơ công trường, bảng giá thật hay đồng bộ CDE.

## Đợt 0.7.0 · Đối chiếu lô tường 4D/5D

Ba nhóm triển khai song song, một lượt đánh giá độc lập và INT hợp nhất trong phiên điều phối. [Ba tình huống thực hành](../../index.html#lot) dùng hai số đo tường trích từ đợt thử Revit 0.6.0. Mã liên kết, đơn giá, ITP và tiến độ đều là giả định. Chưa nghiệm thu với hồ sơ công trường hoặc đồng bộ CDE.

| Nhóm | Bài kiểm thử | Kết quả |
|---|---:|---|
| O · Giá trị theo BOQ | 13 | Đơn giá VND ghép theo mã và đơn vị. Tách tạm tính khi thiếu giá, xử lý làm tròn từng dòng và kiểm số lượng đã nhân hệ số |
| P · Liên kết công việc | 12 | Khớp mã tường, công việc và WBS. Giữ dòng thiếu liên kết, chỉ đếm một lần khi nhiều tường cùng việc trễ |
| P · Excel | 8 | Bảng đối chiếu, việc còn thiếu và danh mục nguồn. Kiểm lại bằng openpyxl, chưa mở bằng Excel desktop |
| Q · Nguồn hồ sơ | 12 | Bốn nguồn cùng lô và ngày chốt, kiểm riêng mã và lần sửa. Phạm vi và ngày của bảng giá cùng bản đo dựa trên khai báo |
| INT · Tích hợp | 8 | Bảy bài liên ngành và một bài chạy ba bộ đầu vào qua MCP stdio. Đã bổ sung cách hỏi tổng tiền, dự báo và bàn giao do lượt đánh giá độc lập phát hiện |

Tổng cộng 401 bài Python, hai bài .NET và máy khách Node.js đều đạt. Đối chiếu 6 thông điệp, 68 đặc tả trong danh mục và 49 skill. Kiểm giao diện trên bảy độ rộng. Tải và so khớp ba tệp Excel, ba đầu vào và ba kết quả JSON. Xem [hướng dẫn lô](../wall-lot.md) để tái hiện. Đây là phần thử nghiệm liên kết WBS và BOQ trong P3-02, không đại diện cho việc hoàn thành toàn bộ Phase 3.

## Bản sửa 0.6.1 · Năm lỗi từ đợt kiểm tra cầu nối

INT chạy cùng năm yêu cầu với mã nguồn 0.6.0 giải nén riêng và bản tích hợp 0.6.1. Bản cũ tái hiện đủ năm lỗi. Bản mới đạt cả năm ca qua Hub và MCP stdio. [Tải JSON của từng ca](../../index.html#release061) hoặc chạy `python -m examples.field.regressions`.

| Phiên | Bài riêng | Kết quả kiểm tra sau hợp nhất |
|---|---:|---|
| J · Revit | 36/36 | Trục đến X = 4.800 mm nhưng hộp bao dừng ở 100 mm. Bản cũ cho chuyển 2,88 m³ sang QS. Bản mới báo sai biên và chặn chuyển khối lượng |
| K · AutoCADBridge | 9/9 | Cả LINE gốc tám trường và bản rút gọn sáu trường cho 14,4 m² trên từng bản trích 2024 và 2025. Trường lạ bị từ chối |
| L · Đo hình học CAD | 19/19 | Chấp nhận kích thước 4.800,50 mm đúng cận trên, từ chối vượt dung sai ±0,5 mm và đường bao hở |
| M · Navisworks | 25/25 | Ghép GUID khác kiểu chữ, từ chối nhãn trùng, giữ nguyên IFC GlobalId. Mẫu mô phỏng có hai vấn đề BCF mở |
| N · Điều phối | 14/14 | Tách kiểm tham số tường trên bản trích khỏi đo hình học. Yêu cầu đọc hình chữ nhật CAD đang mở ưu tiên AutoCADBridge |

Các bài riêng nằm trong tổng số 348 bài Python đã đạt. Hai bài kiểm tra đường ống .NET và ví dụ máy khách Node cũng đạt. Kiểm tra giao thức bao gồm 6 thông điệp, 67 công cụ và 48 skill. Trang ngoại tuyến đã chạy trên Chrome ở bảy độ rộng từ 320 đến 1.280 px. Đối chiếu cả năm tệp JSON riêng, báo cáo chung và tám đầu vào của nhóm cầu nối.

Bản sửa dùng dữ liệu AutoCAD và Revit đã lưu từ đợt 0.6.0 cùng dữ liệu Navisworks mô phỏng. Đợt này không mở phiên Autodesk hay sửa tài liệu đang làm việc.

## Đợt 0.6.0 · Kiểm tra trên ứng dụng và bản trích

INT giữ quyền chọn phiên trên máy, kiểm ID tài liệu, chạy thử và đọc lại. G, H và I làm việc song song trên ba bộ kiểm tra trong `servers/verify_*.py`, hướng dẫn trong `docs/verify-*.md` và kiểm thử riêng. [Xem kết quả trên trang](../../index.html#field) hoặc [quy trình và giới hạn](../field.md).

| Phiên | Bài riêng | Tình trạng khi bàn giao |
|---|---:|---|
| G · AutoCADBridge | 16/16 | INT đã xác minh trực tiếp hai bản 2024 và 2025 bằng dwg-mcp 2.6.0. Đúng 4 cạnh trên layer CS06_TEST, diện tích 14,4 m². Hai bản thử giữ thay đổi trong bộ nhớ, không lưu DWG. Kiểm lại sau khi kết nối mới vẫn có đủ 6 đối tượng mỗi bản |
| H · RevitBridge | 24/24 | INT thử hai tường trong một giao dịch trên CS-Bridge-Test, rvt-mcp 2.5.2. Sau hoàn tác truy vấn lại cả hai ID trả 0 phần tử, mô hình chưa sửa. Giữ 138,5 mm và 200 mm trong dòng QS, không gán mã BOQ |
| I · Navisworks | 17/17 | Add-in biên dịch với SDK 23.0.0.0. Dữ liệu mô phỏng chia hai trang và BCF mở lại có 2 vấn đề. Chưa tìm thấy bản cài Manage để thử trực tiếp |

Sau bàn giao H, INT đã cập nhật bộ kiểm tường và QS để chấp nhận chiều dày có tối đa ba chữ số thập phân theo mm. Lỗi làm mất số đo do dùng số nguyên được kiểm tra bằng chính bản trích. Ba công cụ kiểm tra mới chỉ đọc bản trích và không có quyền ghi vào ứng dụng.

### Kiểm tra phát hành

- 316 bài Python, hai bài kết nối .NET, một máy khách Node.js, 67 đặc tả và 48 skill. Kiểm thử qua stdio gồm cả sáu đầu vào trong phần cầu nối. Các kiểm thử tự động dùng dữ liệu đã trích hoặc giả định, tách khỏi buổi thử trên ứng dụng.
- Đã kiểm tra trang ở bảy kích thước, bốn lựa chọn ứng dụng, ảnh AutoCAD hai năm, sáu tệp đầu vào, số đo QS, tệp BCF và các hướng dẫn.
- Để đối chiếu trên máy khác, dùng `python -m examples.field.replay` và đọc `docs/field.md`. Tệp công khai đã loại PID, mã tài liệu và đường dẫn riêng.
- Ưu tiên còn lại là chạy trực tiếp với Navisworks Manage 2026 trên bản NWF thử có phép kiểm đã lưu. Đối chiếu kết quả với cửa sổ Clash Detective và người điều phối trước khi dùng cho CDE.

## Đợt 0.5.0 · Sáu phiên A–F đã bàn giao

INT điều phối, giữ các tệp chung và kiểm lại trên mã đã hợp nhất. Mỗi phiên có một tệp `servers/<tên công cụ>.py`, một `tests/test_<tên công cụ>.py` và bộ ba `SKILL.md`, `skill.json`, `examples/case.json` trong thư mục skill. Ví dụ dùng dữ liệu giả định. Xem [hướng dẫn sử dụng](../trades.md) hoặc [tải sản phẩm mẫu](../../index.html#workflows).

| Phiên | Phạm vi | Kiểm thử riêng | Kết quả nghiệm thu của INT |
|---|---|---:|---|
| A | `cad_shopdrawing` | 12/12 | DXF A3 tỷ lệ 1:20, 7 LINE, 7 DIMENSION. Kiểm lại số đo 1:1 theo mm và diện tích 12,24 m² |
| B | `revit_model_package` | 28/28 | Gói hai phần tử và tờ A-501 dừng vì Type dùng chung. Đã bổ sung chặn cửa trùng điểm, tự làm host và mã tạm đụng mã tờ |
| C | `clash_bcf_review` | 11/11 | 4 kết quả, 1 cặp trùng, 2 vấn đề BCF Open. Thử đảo chiều cặp và đổi cách biểu diễn số. Giữ riêng ứng viên đóng |
| D | `qs_wall_boq` | 16/16 | XAY.200 đạt 7,044 m³, tăng 0,144 m³. Tách T04 chưa có mã. Chặn cặp lỗ chắc chắn chồng kể cả khi thiếu tọa độ |
| E | `qa_inspection_dossier` | 17/17 | Chứng từ thiếu, NCR và điểm dừng còn mở. Đã kiểm tra thêm xung đột phiên bản giữa ITP nguồn và chứng từ |
| F | `planning_lookahead` | 12/12 | Từ 04/08 đến 06/08/2026, chậm 2 ngày làm việc. Kiểm lịch nghỉ, dự trữ và nhánh găng song song |

### Kiểm thử tích hợp 0.5.0

- 96 bài riêng A–F, 15 bài xuất DXF, BCF và Excel, 4 bài định tuyến và kiểm tra dữ liệu công khai, 1 bài tích hợp sáu gói qua MCP stdio. Cả bộ có 240 bài Python. Kiểm thêm hai phiên bản .NET, máy khách Node.js và các schema MCP đã khóa. Danh mục gồm 64 đặc tả và 48 skill.
- Bảy cỡ cửa sổ từ 320 đến 1280 px cùng lần mở trên màn hình 1366 px. Thử chọn nghề, mở đúng ví dụ, đọc skill và đặc tả, tải sáu sản phẩm cùng sáu đầu vào JSON. Tệp sản phẩm trùng từng byte với bản mẫu. Sáu đầu vào chạy lại qua CLI cho kết quả khớp.
- Kiểm tra nội dung bằng ezdxf, bcf-client và openpyxl. Không chạy trên Autodesk, Excel desktop hoặc CDE trong đợt này. Không đưa dữ liệu dự án hay đường dẫn cá nhân vào gói tải. Bộ xử lý trả JSON cho bản trích. Các tệp minh họa trên trang được dựng sẵn từ ví dụ công khai.
- Chạy lại bằng `python -m examples.trades.generate` nếu sửa mẫu, rồi `python -m servers.guide`, `python -m tests.check_protocol .venv` với bộ schema đã khóa, `python -m unittest discover -s tests`, `python native/Smoke/check.py` và `node examples/client.mjs .venv/Scripts/python.exe` trên Windows.

### Ưu tiên sau 0.5.0

1. A và B kiểm đối chiếu trên bản trích đã ẩn danh với quy tắc của dự án. Bổ sung thử nghiệm tại máy có giấy phép trên đúng bản sao được giao.
2. C làm rõ bảng mã ghép tầng và hệ trước khi nhập kết quả Navisworks thật. Kiểm tệp BCF trong trình duyệt vấn đề của bên nhận.
3. D, E và F đối chiếu một lô công việc có cùng phạm vi, phiên bản và ngày chốt cùng QS, QA/QC và kỹ sư tiến độ. Không dùng ví dụ giả để ký hoặc thanh toán.

## Đợt 0.4.0

| Mã | Phiên phụ trách | Phạm vi | Điều kiện nghiệm thu |
|---|---|---|---|
| MEM | Bộ nhớ dự án | `servers/project_memory.py` | Khôi phục đúng vai trò qua phiên mới, chống ghi trùng và xung đột, tách dữ liệu giả |
| ROUTE | Điều phối công cụ | `servers/work_router.py` | Đúng nghề và tài liệu, dừng khi mơ hồ, không tự sửa hồ sơ |
| BIM | BIM Modeler | `servers/bim_modeler.py`, `skills/vn-bim-modeler/` | Sáu bước, có đầu vào, người kiểm, sản phẩm, điểm dừng |
| CAD | Kiểm tra layer | `servers/cad_layer_review.py`, hướng dẫn trong `skills/live-autocad/references/` | Chỉ kiểm dữ liệu trích, báo thiếu và sai khác theo quy tắc được giao |
| RVT | Kiểm tra tham số | `servers/revit_parameter_review.py`, hướng dẫn trong `skills/live-revit/references/` | Nhận diện thiếu, trống, sai giá trị, trùng và phạm vi chưa kiểm |
| INT | Điều phối và nghiệm thu | Hub, bộ đăng ký công cụ, trang, gói tải, kiểm thử liên phiên | Tích hợp năm nhánh, kiểm chứng giao thức và kiểm thử ngoại tuyến |

Mỗi phiên phụ trách cả bài kiểm thử riêng và tài liệu của phần mình. MEM, ROUTE, BIM dùng tệp tài liệu riêng trong `docs/`. Khi thay đổi giao diện, báo cho INT và các bên sử dụng trước khi sửa. INT quản lý việc tái tạo `index.html`, chạy kiểm thử chéo và ghi kết quả dưới đây.

## Quy trình giao ca

- Ghi việc, người phụ trách, tệp sở hữu, phụ thuộc và tiêu chí đạt trước khi bắt đầu.
- Khi bàn giao, báo phần đã thực hiện, lệnh kiểm tra, kết quả, lỗi còn mở và phạm vi chưa thử. Phân biệt dữ liệu giả, tệp mẫu và kết nối thật.
- Không đưa đường dẫn riêng, dữ liệu dự án hoặc thông tin xác thực lên trang và gói công khai. Phiên viết kiểm thử dùng thư mục tạm riêng.
- Nếu cần kiểm tra trên Autodesk, chỉ phiên đã được giao tài liệu đó thực hiện thao tác ghi. Đối chiếu phiên, tài liệu, lần sửa và biên nhận. Dừng khi kết quả không rõ.
- Nếu kiểm thử lỗi, trả cho phiên sở hữu kèm ca tái hiện hoặc xử lý trong phiên tích hợp khi nhánh đã bàn giao. Chỉ đánh dấu đạt sau khi chạy lại.

## Nhật ký nghiệm thu

Đã tích hợp năm nhánh vào Hub 0.4.0. Qua 124 bài kiểm thử Python, hai bài thử .NET và một lượt kiểm tra độc lập bằng Node.js. Kiểm tra trang tĩnh trên bảy kích thước cửa sổ. Các phép thử vẽ trực tiếp của đợt trước được giữ riêng trong hướng dẫn Autodesk.

| Mã | Bằng chứng kiểm tra | Giới hạn |
|---|---|---|
| MEM | Ghi ca và mở lại qua hai tiến trình stdio khác nhau. Thử lưu lặp, tranh chấp phiên bản, thu hồi nguồn và phân tách dự án | Một tài khoản cục bộ, không đồng bộ CDE |
| ROUTE | Thử 33 vị trí kèm nhiệm vụ, đổi nghề, nhiều nguồn, thiếu công cụ và yêu cầu tiếp tục | Phiên AI cung cấp danh mục công cụ. Hub chỉ đề xuất đường đi |
| BIM | Kiểm sáu bước, đóng mở thẻ JSON và phủ nhận mã kiểm tra không hợp lệ | 12 điều kiện tự khai cần người phụ trách đối chiếu |
| CAD | Đối chiếu hai bản trích từ các lần thử AutoCAD 2024 và 2025 với quy tắc mẫu, sau đó thay riêng màu kỳ vọng để xác nhận báo sai ACI | Chưa đánh giá DWG công trình |
| RVT | Thử dữ liệu giả gồm thiếu, trống, sai giá trị, trùng ID, tên tham số không duy nhất và nhóm chưa thấy | Chưa thử bộ kiểm tra mới trên dữ liệu trích từ dự án Revit thật |
| INT | Kiểm tra 58 đặc tả trong danh mục và 42 skill, bao gồm hai hướng dẫn QA trong gói di động | Số lệnh thực tế phụ thuộc chế độ, gói cài và kết nối |

### Ưu tiên ghi nhận khi bàn giao 0.4.0

1. RVT và CAD kiểm chứng trên hai bản trích đã ẩn danh có quy tắc nghiệm thu được giao. Chốt chênh lệch với người kiểm trước khi điều chỉnh quy tắc.
2. BIM phối hợp điều phối viên để thử luồng IFC → IDS → danh sách vấn đề. Ghi rõ đầu ra, trạng thái kiểm tra và người nhận.
3. INT chỉ mở đợt kiểm tra trực tiếp Navisworks khi có môi trường và hồ sơ được phép dùng. Các bài mô phỏng được báo cáo riêng.

Khi nhận ca mới, đọc lại phần việc đang mở trước khi giao tệp. Chỉ số trên là kết quả tại thời điểm bàn giao. Chạy lại `python -m servers.guide`, `python -m unittest discover -s tests` và `python native/Smoke/check.py` khi thay đổi phần tương ứng.
