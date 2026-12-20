# Bàn giao Coordinator · Construction Skills

<!-- CURRENT -->
**v0.36.0 · Sau rà soát vòng 6** · 20/12/2026 · Bản làm việc cục bộ.

- [Vòng 6](COORDINATION.md#review-6) đã sửa hai mục và dừng rà mã theo quyết định chủ repo. Đã kiểm 2.038/2.038 bài Python và 11/11 bộ trình duyệt. Chưa phát hành. Thử ứng dụng thật cần môi trường và tài liệu thử phù hợp. Thử trên hồ sơ công trình vẫn hoãn.
- [Chuyển bảng cũ](docs/tables.md#migrate-quantity) · Kiểm lại chuỗi có số 0 dư đứng đầu. Với bảng bóc tách hoặc BOQ đã có trong kho mà thiếu dấu chuẩn hóa, kể cả `"12.375"` có thể cần xác minh. Chạy lại từ nguồn hoặc đăng ký bản sao đã kiểm bằng mã mới.
- [Báo cáo thiếu dấu](docs/openbim.md) · Tác vụ cũ chỉ có thể chứng minh có phần bị lược. Vẫn đọc được từng trang, nhưng phải lập lại báo cáo để dùng đủ các dòng hoặc tạo BCF. Báo cáo mới có dấu xác nhận riêng cho cả bản ngắn và bản rỗng.
- [Vòng 5](COORDINATION.md#review-5) đã xử lý 3 mục. Kiểm ngoại tuyến đạt 2.032/2.032 bài Python, 11/11 bộ trình duyệt và 8/8 bài Smoke. Chưa phát hành. Việc thử trên hồ sơ công trình vẫn hoãn.
- Ưu tiên dùng mã kết quả trong cùng kho. Khi [nhập lại khối lượng](docs/tables.md), nếu gặp chuỗi mơ hồ, kiểm nguồn trước khi thay khai báo chấm cũ bằng `quantity_number_format`. Trong [JSON thương mại](docs/commercial-inputs.md), `"1.234"` là số thập phân. Muốn ghi một nghìn hai trăm ba mươi tư thì nhập `1234`.
- [Báo cáo cũ](docs/openbim.md) thiếu dấu được đối chiếu với tác vụ còn hạn, cùng chế độ. Nếu thiếu căn cứ, chạy lại trên bản sao trước khi lập BCF. [Cầu nối](docs/native-bridges.md) đã đổi mã nguồn nhưng vẫn ở bản 0.4.0. Khi không tra được biên nhận, chỉ lập đề xuất mới sau khi xác nhận lệnh cũ không thể chạy tiếp và chưa tạo thay đổi.
- [Vòng 4](COORDINATION.md#review-4) đã xử lý 5 mục. Giữ v0.36.0 chưa phát hành. Đã kiểm 2.020/2.020 bài Python, 11/11 bộ trình duyệt và 7/7 bài Smoke cô lập. Gói nhận việc có [bảng nguồn pháp lý](docs/vi-roles.md#gói-quy-định-và-nguồn-cần-đối-chiếu).
- Với [bảng nhập](docs/workbench-input.md), khai đúng kiểu cột số và dấu phân cách. Trong [JSON thương mại](docs/commercial-inputs.md), phân biệt `300000` với `300`. Chuỗi `"300.000"` bị chặn. Dự toán nhập lại phải kiểm dấu trước khi tính. Kho cũ thiếu dấu và không còn bằng chứng bị cắt trả `truncated=null`, kể cả báo cáo ngắn. Không dùng làm báo cáo đầy đủ.
- Mỗi mã xem trước hợp lệ dùng một lần. Nếu phản hồi bị mất, tra [biên nhận](docs/native-bridges.md). Khi chưa có kết luận, đối chiếu trực tiếp trước khi thao tác tiếp.
- [Vòng 3](COORDINATION.md#review-3) · Đọc [hướng dẫn chuyển đổi](docs/release.md#migrate-036) trước khi dùng 0.36.0. Kiểm lại dấu phân cách của đơn giá và khối lượng. Khi đọc báo cáo, so `stored_count` với `report_count` và kiểm `truncated` cả ở trang cuối. Chưa phát hành.
- Kiểm cục bộ vòng 3 đạt 2.006/2.006 bài Python, 11/11 bộ trình duyệt, Ruff 0.14.10 và 5/5 bài Smoke. Xem [số liệu theo môi trường](COORDINATION.md#review-3). Khi kho chạm hạn mức, người quản lý dùng [lệnh giải phóng bản dán](docs/workbench-input.md#release-draft).
- [Vòng 2](COORDINATION.md#review-2) bổ sung 8 vị trí, chuyển 6 nghề thợ thành sổ đội trưởng và thêm 5 tổ. Trong 11 phụ lục tổ thợ, hai tổ giàn giáo và xi nhan cẩu chỉ có hồ sơ và điều kiện dừng. Giữ mã cũ cho thẻ, sổ và đối chứng R05–R10. Xem [cách chọn sổ](docs/work-router.md).
- **Chủ repo cần tự dựng và cài lại add-in 0.4.0** trước khi thử với Hub, giao thức 2. Bản cũ trả `ADDIN_OUTDATED`. Chỉ kiểm bằng Smoke cô lập, chưa chạy trên ứng dụng thật. Không dùng lại PID, ghim hoặc quyền cũ. ETABS chỉ dùng bảng giả định, chưa có phiên bản thật được xác minh.
- Chạy `python -B -m examples.acceptance.coverage --refresh` để làm mới số liệu, `python -B -m examples.acceptance.shifts --build` để dựng 114 phép kiểm giao ca và `python -B -m examples.workbench.assurance --refresh` để dựng sổ đối chứng. Cuối cùng chạy `python -B -m servers.guide` để nhúng ZIP và dữ liệu vào trang. 36 hồ sơ R01–R36 giữ 30 vị trí cũ và sáu sổ tổ. Tám vị trí mới dùng lệnh chuyên môn hiện có với các ca nhận việc riêng.
- Nhập nguyên số tiền VND, không dùng dấu phân nhóm. Đối chiếu giá trị thập phân mơ hồ với người cung cấp. Xem `truncated` trước khi dùng báo cáo IFC. Mỗi cặp nối BBS cần `max_center_distance_mm` do người thiết kế khai.

[Nhật ký của đợt](COORDINATION.md#review-6) · [Lộ trình](ROADMAP.md) · [Hướng dẫn và dữ liệu](docs/workbench.md) · [Trang thực hành](index.html#reviews)

- [Sửa sau rà soát vòng 1](COORDINATION.md#review-1) trên bản Git cục bộ. Dùng `review_table_import` cho bảng nhỏ có quyền sử dụng, `native_receipt` để tra phản hồi muộn. Không gửi lại thao tác khi chưa rõ kết quả. Đối chiếu [phạm vi hiện tại](docs/MASTER-BLUEPRINT.md) trước khi dùng các gói cũ.
- Hub và trang có 38 vị trí, 97 skill và 124 đặc tả. 101 lệnh chỉ đọc nguồn ngoại tuyến, 11 lệnh bổ sung khi bật chế độ lập và duyệt, 12 lệnh phụ thuộc kết nối và 0 đặc tả chưa đăng ký. Không tính tám lệnh tương thích tác vụ nền.
- 48 mẫu chính của 48 lệnh nghiệp vụ có 317 dòng, trong đó 71 dòng cần xử lý theo hồ sơ giả định. Có thêm 8 mẫu dùng hợp đồng gốc và 8 mẫu riêng theo vị trí. Hoàn thành các mốc v0.27.0–v0.35.0 trong phạm vi ngoại tuyến. [Đối chứng](docs/acceptance-35.md) gồm 216 ca gốc và 144 ca bổ sung, 108 câu giao việc, 324 tình huống dừng, sáu tuyến gốc và sáu tuyến biến đổi. Người nhận kiểm lại 23 chỉ tiêu thay đổi và 30 chỉ tiêu giữ nguyên. [Sổ sáu trang](examples/workbench/assurance-results.xlsx) để trống bằng chứng thực tế của cả 36 hồ sơ.
- Gói trước rà soát `dist/v0.35.0/` có bảy ZIP, `index.html` và danh sách tám SHA-256. Chỉ dùng dữ liệu giả định, bản trích đóng kèm và thư mục thử tách riêng. Không đụng phiên Revit của người dùng. Thử trực tiếp, ghi CDE, phát hành và phê duyệt nằm ngoài phạm vi đã kiểm.

- Kết quả trước khi rà soát gồm 1.914 bài kiểm Python. Trang Việt và Anh qua 144 trạng thái hồ sơ, 327 lượt tải theo lần sửa, 329 lượt tải bài tập và 8 lượt tải đối chứng. Mở lại 108 gói JSON từ trình duyệt, giữ nguyên cách ghi số khi kiểm SHA-256. Kiểm thêm 108 tình huống đổi mã dự án trong kho giả lập. Tách phần chưa xác minh vị trí thiết bị khỏi kết quả so tệp IFC. Chi tiết ở [bảng kiểm chín mốc](COORDINATION.md#checks-27-35).

**Việc tiếp theo** · Phát lại bằng `python -B -m examples.workbench.assurance --verify`. Để thử tại đơn vị, sao chép riêng trang **Thử tại đơn vị** trong [sổ đối chứng](examples/workbench/assurance-results.xlsx). Mỗi nghề cần hồ sơ được phép dùng gồm hai lần sửa, một lỗi, đối chứng độc lập và xác nhận của người nhận. Chưa xác nhận trên các ứng dụng đích hoặc công trình thật.
Đợt này đạt 1.972 bài Python, 11 bài trang và 4 bài Smoke trên mẫu tách biệt. Xem [kết quả và giới hạn](COORDINATION.md#review-2). Chờ người rà soát xác nhận 16 mục. Không dùng ZIP trước rà soát để kiểm thay đổi mới.
<!-- /CURRENT -->

**[Trang nhận việc sau v0.35.0](COORDINATION.md#ui-pro) · 19/12/2026**

Mở [index.html](index.html) ở thư mục gốc. Gõ `ky su hien truong` hoặc `quantity surv`, dùng ↑/↓ để chọn nghề rồi nhấn Enter. Escape đóng gợi ý và giữ nội dung đang gõ. Khi chưa chọn gợi ý, nút **Bắt đầu** và Enter dùng quy tắc nhận diện câu giao việc như trước.

Trang nhúng [minh họa công trình](templates/construction-hero-v2.png) do AI tạo. Chạy `python -B -m servers.guide`, `node tests/navigation_page.cjs .venv/Scripts/python.exe` và `node tests/preferences_page.cjs` sau khi sửa nguồn. UI/UX Pro Max chỉ hỗ trợ thiết kế trong Codex. Dựng và mở trang không cần cài skill này. Gói trong `dist/v0.35.0/` giữ giao diện lúc đóng gói.

**[Giao diện trang gốc sau v0.26.0](docs/history/coordination-through-026.md#ui-controls) · 19/12/2026**
Mở [index.html](index.html) tại thư mục gốc để xem các ô chọn, nút **Bắt đầu** và liên kết theo nghề đã căn lại. Bản trong `dist/v0.26.0/` giữ giao diện lúc đóng gói. Sau khi dựng trang, chạy `node tests/navigation_page.cjs .venv/Scripts/python.exe` để kiểm bằng bàn phím và đo khoảng đệm trước và sau khi chọn nghề.

**Cập nhật giao diện cục bộ ngày 19/12/2026**
[Trang gốc](index.html) đã được thiết kế lại sau đợt 0.17.0. Mô tả trong danh mục và hướng dẫn theo nghề đã được biên tập lại. Trang cùng mã nguồn trong `dist/v0.17.0/` giữ nguyên như lúc đóng gói. Khi kiểm tái lập nguồn mới, dùng thư mục đầu ra riêng.

Ở [mục thử cầu nối](index.html#field), hình nhà hai tầng là minh họa AI. Dùng **Ảnh gốc** hoặc **Tải ảnh gốc** theo năm để đối chiếu bản chụp. Không dùng hình minh họa làm bằng chứng đo.

**Tùy chọn giao diện và ngôn ngữ · 19/12/2026**
Lần đầu mở trang, giao diện dùng tiếng Việt và theo chế độ màu của thiết bị. Trình duyệt chỉ lưu hai tùy chọn nếu cho phép lưu cục bộ. Ghi chú và bản nháp vẫn cần lưu bằng thẻ JSON. Ở chế độ English, hộp đọc có phần giới thiệu bằng tiếng Anh và cho mở bản gốc. Giữ mã định danh, hợp đồng JSON, bảng CSV gốc và ảnh chứng cứ theo nguồn.

Đổi kiểu hiển thị tại [preferences.css](templates/preferences.css) và quy tắc dịch tại [guide-i18n.js](templates/guide-i18n.js). Thêm nhãn tương ứng vào các tệp `templates/en-*.json`, kể cả khi sửa chữ trong SVG hoặc mô tả ảnh. Hai minh họa PNG dùng chung vì không chứa chữ. Sau khi dựng trang, chạy `node tests/preferences_page.cjs` với Playwright và Chrome để kiểm cả hai ngôn ngữ, ba chế độ màu, chuyển bước và cách lưu tùy chọn. Mốc 0.17.0 trong bảng dưới giữ số liệu lúc phát hành.

**Thuật ngữ xây dựng trên trang · 19/12/2026**
[Công tác xây tường](index.html#lot) dùng khối lượng, tiến độ và chi phí để giải thích 4D/5D. Phần QA/QC nêu khu vực và phạm vi nghiệm thu. Kho vật tư vẫn dùng mã lô. Giữ mã công cụ, tên trường và cách gọi cũ khi định tuyến. Đối chiếu nội dung trình bày với bản ghi gốc ở các bài mẫu vì câu hiển thị có thể khác văn bản tải xuống.

Đã đồng bộ hướng dẫn theo nghề, mẫu thực hành QS và tên sản phẩm bàn giao. Khi đổi tên sản phẩm, chạy lại `python -m examples.acceptance.shifts --build` để tính lại biên nhận giao ca giả lập từ dữ liệu nguồn. Không sửa tay mã kiểm tra. Kết quả đợt này chỉ đổi trường `source_sha256` trong biên nhận. Xem [nhật ký điều phối](COORDINATION.md) để kiểm lại trang và các tình huống định tuyến.

## Đọc trước khi làm

1. Đọc [quy ước của repo](AGENTS.md), mục mới nhất trong [nhật ký](COORDINATION.md) cùng [lộ trình](ROADMAP.md). Đối chiếu yêu cầu mới nhất với trạng thái trên đĩa. Không cần nhập lại toàn bộ lịch sử hội thoại.
2. Kiểm thư mục dự án, phiên bản tại [Hub](servers/hub.py) và các phiên đang làm việc. Đối chiếu trạng thái và mốc gần nhất bằng `git status --short --branch` và `git log -1 --oneline`. Chỉ commit, đẩy mã hoặc phát hành khi được giao.
3. Chạy kiểm nhanh dưới đây. Báo kết quả có thể tái hiện, giới hạn và việc đầu tiên đề xuất. Khi có yêu cầu mới, kiểm tra không trùng đợt đang chạy rồi mới phân công. Một Coordinator điều hành tại một thời điểm.

## Mốc lịch sử v0.17.0 để đối chiếu

| Mục | Tại v0.17.0 |
|---|---|
| Danh mục | 51 skill, 33 vị trí, 75 đặc tả công cụ trên trang, 6 thông điệp được kiểm. 63 hợp đồng trong `read_tools`. Có đủ thư viện và không đăng ký đích native, Hub liệt kê 57 công cụ ở `read_only`, 65 ở `plan_and_approve`, 8 ở `mock_mode` |
| Giao thức | Hub stdio, phiên bản MCP dự án khai báo `2026-07-28`. Kiểm theo [khóa schema](schemas/protocol.lock.json) và [mô tả giao thức](docs/mcp-wire.md) |
| Kiểm thử bản phát hành | 1.189 bài Python đạt, gồm 36 bài `test_acceptance*.py`, 35 bài `test_handover*.py`, 12 bài kiểm kê và bộ cài, 63 bài CDE, 82 bài 4D/5D, 75 bài Navisworks, 254 bài BBS, 13 bài roles/page và 4 bài phát hành. Hai bài .NET mô phỏng, máy khách Node và kiểm trang ngoại tuyến đạt |
| Tiếp nhận nghề | [33 vị trí](index.html#acceptance) với 66 ca sổ và 99 phép kiểm thêm về minh chứng, lần sửa và giao ca. Đã kiểm 264 thẻ trên Chrome. Chưa có xác nhận nghề tại đơn vị |
| Trao đổi mô hình | [11 ca IFC/IDS](docs/acceptance.md), BCF 2.1 và 3.0 đã đối chiếu bằng thư viện. Chưa xác minh XSD BCF hoặc ứng dụng nhận |
| Bàn giao vận hành | [Năm ca CS-FM-1](docs/handover.md), 2 chế độ trên 7 bảng và 3 thiết bị. Sổ 28 cột đã thử qua SQLite trong bộ nhớ. Chưa chứng nhận COBie hoặc nhập hệ FM thực |
| Môi trường | [Cài đặt ngoại tuyến](docs/setup.md) bằng wheel cục bộ. 39 gói, gồm 13 trực tiếp và 26 bắc cầu. [Bốn gói](docs/dependencies.md) cần kiểm thêm văn bản giấy phép. Không phân phối thư viện |
| CDE | [Tám ca](index.html#cde) và 48 GET trên máy chủ thử cục bộ. Kiểm quyền, tài liệu, lịch sử và biên nhận. Chưa đọc hoặc ghi dịch vụ CDE thực, giữ lệnh đồng bộ tắt |
| 4D/5D | [Bốn ca](index.html#link4d), 4 nguồn, CSV, Excel, hai lần chốt và kiểm độc lập trên mẫu. A 25.860.000 đ, B 31.025.000 đ. Đã kiểm PDF bằng Excel desktop. Chưa có xác nhận thực địa |
| Navisworks | [Ba tình huống](index.html#navis), hai mô hình giả định, hai phép kiểm trùng tên, bốn kết quả, hai trang. Ca khớp có hai nháp Open và ba mã bằng chứng. Hai ca còn lại chặn lập nháp. Xem [hướng dẫn](docs/navis-trial.md) |
| Giới hạn | Đã kiểm 0, 100, 101 và 199 dòng với Hub và đầu kết nối giả lập. Đầu vào tối đa 256 KiB. Quyền đọc tách khỏi chạy lại. Không gọi Autodesk trong đợt này |
| BBS | Các bản trước phát lại dữ liệu ghi ở v0.11.0 từ Revit 2024.3 qua RevitBridge 2.5.2. Bản A có 11 thanh, 32,813 kg. Bản B có 13 thanh, 35,738 kg. D01 thêm hai đai và T01 tăng 150 mm. Ghép theo Mark, ID nội bộ có đổi |
| Phạm vi thử | Mỗi tệp có 7 Mark trên một cột. Bước làm tròn Revit 10 mm mỗi thanh. Nối chồng 400 và 550 mm đã nằm trong chiều dài. Mua toàn bộ cần năm cây mỗi bản theo giả định 11.700 mm và hao 3 mm mỗi thanh. Không phê duyệt gia công |
| Tồn và cắt | [Bốn trang tính mỗi bản](docs/bbs-stock.md), ba tình huống độc lập. A dùng bốn cây tồn và một cây mới, 346.500 đồng. B dùng ba cây tồn và hai cây mới, 471.500 đồng. Thiếu giá mua cần thiết thì giữ trống tổng. Đã kiểm PDF từ Excel desktop. Chưa xác minh giá, sổ kho hoặc thanh thực tế |
| Tình trạng ứng dụng | Lượt đọc mã động trả `unknown`. Đã so từng dòng trước lưu và sau mở lại, hai tệp phụ đã đóng. Tài liệu đang mở của người dùng giữ nguyên. Đây là kết quả lần trước, không cho biết tiến trình hiện tại |

Xem [hồ sơ BBS](docs/revit-bbs.md), [sổ bàn giao QS](docs/bbs-handover.md) và [sơ đồ trên trang](index.html#bbs). Hai bảng tính BBS đường tim có tám trang mỗi tệp và bảy biểu đồ mỗi bản. Đã mở lại bằng openpyxl. Đã xuất PDF bằng Excel desktop trên bản sao, 11 trang mỗi bản sau khi sửa ngắt trang tổng hợp. Chưa in giấy. Chưa xác minh bằng hồ sơ công trình thật, bộ thanh biến thiên hoặc đa mặt phẳng.

## Kiểm lại v0.36.0

Bắt đầu bằng [báo cáo đối chứng](docs/acceptance-35.md), [mã nghề và hồ sơ](docs/assignments.md) và [phạm vi từng lệnh](docs/workbench.md). Có thể dùng Python của repo để kiểm bản giải nén ở một thư mục mới. Chọn đường dẫn kết quả chưa tồn tại. Chỉ dùng dữ liệu giả định.

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py -B -X utf8 -m examples.workbench.assurance --verify --output .qa/doi-chieu-36
& $py -B -m examples.workbench.evidence
& $py -B -m examples.workbench.inbox
& $py -B -m unittest tests.test_assurance tests.test_review_downloads tests.test_role_assignments tests.test_assignment_tables
node tests/assurance_page.cjs
node tests/assignments_page.cjs
```

- `assurance --verify` chạy cả `proof` và `assignments`, so kết quả, thử định tuyến và kiểm bàn giao. Sổ Excel ở thư mục kết quả có sáu trang. Ghi riêng bằng chứng thực tế ngoài mã nguồn. Trước khi kiểm nhận tại đơn vị, cần đủ hai lần sửa, một lỗi, đối chứng, thông tin phần mềm, người kiểm và phản hồi của bên nhận cho từng nghề.
- Chạy riêng [điều hành hai kỳ](docs/period-chain.md), [CSI tới Shopdrawing](docs/design-chain.md), [giao ca](docs/shift-chain.md), [kho tới chi phí](docs/supply-chain.md), [khảo sát tới thiết kế](docs/survey-chain.md) và [bàn giao, giấy phép, vận hành](docs/delivery-chain.md). Mỗi hướng dẫn có lệnh phát lại và giới hạn. [Nhập bảng có bản kê](docs/workbench-manifest.md) có ví dụ R23 trên ba định dạng.
- Nếu thay mẫu có chủ đích, kiểm lại số đối chứng và quyền trước khi tạo tệp công khai. Dùng `examples.workbench.assignments --refresh` cho mẫu ba trạng thái và kết quả trả lại. Dùng `examples.workbench.assurance --refresh` sau khi xác nhận hai bộ kết quả. Chỉ áp dụng cho dữ liệu mẫu của repo. Dựng trang bằng `python -B -m servers.guide` rồi kiểm lại trang và danh sách phát hành.
- Giữ nguyên cách ghi số khi tải JSON. So từng byte với `servers.storage.encode`. Nếu gặp `CHANGED_TABLE`, đối chiếu đúng bản nguồn và lần sửa, không tự đổi dấu. Bộ kiểm trình duyệt dùng trang tĩnh ngoại tuyến, tải tệp vào thư mục thử. Đặt `CS_REVIEW_PACKETS` trỏ tới thư mục trống nếu cần giữ 108 gói tải để kiểm CLI.
- Kiểm nội dung tệp IFC và biên nhận không xác nhận vị trí thiết bị. Với hồ sơ công việc, R31 để trống số thiết bị đổi phòng cho đến khi có đối chứng vị trí riêng. Tách việc dùng kho giả lập của bộ kiểm khỏi thao tác thật trên ứng dụng.

## Kiểm nhanh tại thư mục gốc

Kiểm phần nghiệp vụ mới bằng Python cùng môi trường của repo. Các lệnh dưới chỉ dùng nguồn mẫu. Đối chiếu bản phát hành bằng đúng Python và mã nguồn trong thư mục tương ứng.

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py -B -m examples.workbench.trial
& $py -B -m examples.workbench.extended
& $py -B -m examples.workbench.proof --verify
& $py -B -m unittest tests.test_workbench tests.test_prepare tests.test_extended_workbench tests.test_professional_acceptance
& $py -B -m tests.check_protocol .venv
& $py -B -m servers.release verify
node tests/workbench_page.cjs
```

Để đối chiếu độc lập, thêm `--output` và một đường dẫn mới sau `examples.workbench.proof --verify`. Chạy đầy đủ 36 hồ sơ thì tệp `summary.json` trong thư mục đó có cùng SHA-256 với [báo cáo đóng kèm](examples/workbench/professional-results.json).

Dùng PowerShell và môi trường Python 3.13 của repo. Nếu thiếu môi trường, xem [cài đặt](docs/setup.md) và [quy trình CI](.github/workflows/contracts.yml). Các lệnh này không gọi Autodesk.

```powershell
$env:PYTHONUTF8 = "1"
$env:PYTHONDONTWRITEBYTECODE = "1"
$py = ".\.venv\Scripts\python.exe"
& $py -B -m examples.acceptance.roles
& $py -B -m examples.acceptance.shifts
& $py -B -m examples.acceptance.ifc
& $py -B -m examples.acceptance.bcf_trial --check-client
& $py -B -m examples.handover.source
& $py -B -m examples.handover.workbook
& $py -B -m examples.handover.trial
& $py -B -m examples.handover.trial --roundtrip
& $py -B -m unittest discover -s tests -p "test_acceptance*.py"
& $py -B -m unittest discover -s tests -p "test_handover*.py"
& $py -B -m unittest tests.test_dependency_audit tests.test_install_smoke
& $py -B -m examples.cde.trial --loopback
& $py -B -m unittest discover -s tests -p "test_cde*.py"
& $py -B -m examples.link.trial
& $py -B -m examples.link.trial --tables
& $py -B -m unittest discover -s tests -p "test_link*.py"
& $py -B -m examples.field.navis_trial
& $py -B -m unittest discover -s tests -p "test*navis*.py"
& $py -B -m examples.lots.bbs_trial
& $py -B -m examples.lots.bbs_review
& $py -B -m examples.lots.bbs_stock --revision B --mode stock
& $py -B -m unittest discover -s tests -p "test*bbs*.py"
& $py -B -m unittest tests.test_roles tests.test_page
& $py -B -c "from pathlib import Path; from servers.guide import render; assert Path('index.html').read_bytes() == render().encode('utf-8')"
```

Kiểm lại kết quả sau từng lệnh. Mẫu BBS có 254 bài khi đủ thư viện. Phân biệt bài bỏ qua với bài đạt. Lệnh so trang chỉ đọc và không tạo lại tệp.

## Bộ đối chứng gốc v0.26.0

[Xem hướng dẫn kiểm theo nghề](docs/professional-acceptance.md). Ví dụ dùng `examples.workbench.trial --role vn-site-engineer` cho một mẫu hoặc `examples.workbench.proof --role vn-site-engineer --output .qa/ca-moi` cho sáu tình huống. Chỉ dùng thư mục mới. Lệnh `--verify` so kết quả toàn bộ, gồm phiên bản trả hồ sơ, chữ số từng chỉ tiêu và dấu nguồn. Chỉ tạo lại `professional-results.json` bằng `--refresh` sau khi kiểm độc lập những thay đổi có chủ đích trên mẫu giả định.

Sau khi thay mẫu, kiểm `examples.workbench.extended --build-books` và `examples.workbench.trial --build-books`, rà nội dung công khai, rồi dựng `servers.guide`. Các từ điển `templates/en-qa-*.json` dành cho sáu tình huống và sáu tuyến. Tại v0.35.0, đối chiếu 64 bài trên trang, 36 biên bản theo nghề và sáu tuyến gốc. Các ca mở rộng nằm trong phần kiểm v0.35.0 ở trên. Kho mẫu `.qa/roles-demo` tách biệt với công trình. Không yêu cầu mở kết nối cho các lệnh xem trước.

## Kiểm tích hợp khi thay đổi mã

```powershell
& $py -B -m tests.check_protocol .venv
& $py -B native/Smoke/check.py
& $py -B -W ignore::DeprecationWarning -m unittest discover -s tests
node examples/client.mjs .venv/Scripts/python.exe
```

Bộ kiểm giao thức cần ba tệp schema khóa sẵn trong `.venv`. Nếu thiếu, đối chiếu công việc tải schema trong CI. Bài .NET dùng môi trường Windows và kết nối mô phỏng, không chứng minh thử thành công trên ứng dụng Autodesk.

## Bản đồ mã nguồn

| Khi cần | Nơi bắt đầu |
|---|---|
| Chọn nghề, hướng dẫn nhân viên mới | [Coach](servers/coach.py), [định tuyến](servers/work_router.py), [bộ nhớ dự án](docs/project-memory.md) |
| Đăng ký và gọi công cụ | [Danh mục](servers/catalog.py), [thực thi](servers/runtime.py), [Hub](servers/hub.py) và [kiểm stdio](tests/test_hub.py) |
| Nghiệm thu theo nghề và ứng dụng | [Biên bản](docs/acceptance.md), [sổ](examples/acceptance/roles.py), [giao ca](examples/acceptance/shifts.py), [IFC/IDS](examples/acceptance/ifc.py) và [BCF](examples/acceptance/bcf_trial.py). Chạy `node tests/acceptance_page.cjs .venv/Scripts/python.exe` và `node tests/learning_page.cjs .venv/Scripts/python.exe` với Chrome và Playwright |
| Bàn giao thiết bị | [Hợp đồng](servers/handover_review.py), [trao đổi CSV](servers/fm_exchange.py), [CLI](examples/handover/trial.py) và [kiểm cài](tests/install_smoke.py). Chạy `./tests/print_review.ps1 -Kit handover` để kiểm bản sao khi có Excel desktop |
| CDE | [Bản chụp](servers/cde_capture.py), [biên nhận](servers/cde_receipts.py), [đối soát](servers/cde_review.py), [bài thử](docs/cde-snapshot.md). Chạy `node tests/cde_page.cjs .venv/Scripts/python.exe` với Playwright và Chrome |
| 4D/5D | [Điều kiện nguồn](servers/link_review.py), [chênh lệch](servers/link_delta.py), [đối chứng mẫu](examples/link/control.py), [bài thử](docs/link-4d5d.md). Chạy `node tests/link_page.cjs .venv/Scripts/python.exe` với Playwright và Chrome. Khi có Excel desktop, `./tests/print_review.ps1 -Kit link` chỉ mở bản sao |
| Navisworks | [Thu báo cáo](servers/navis_capture.py), [so bảng kiểm](servers/navis_compare.py), [hợp đồng](servers/navis_reconcile.py), [mẫu thử](examples/field/navis_trial.py), [đọc BCF](examples/field/navis_receiver.py) |
| Kho thép | [Hợp đồng](servers/bbs_stock_review.py), [phân bổ](servers/bbs_stock_cut.py), [kiểm độc lập](servers/bbs_stock_audit.py), [chi phí](servers/bbs_stock_cost.py), [sáu mẫu](examples/lots/bbs_stock.py), [bài tích hợp](tests/test_bbs_stock_review.py) |
| Kiểm thép | [Skill](skills/rebar-bbs/SKILL.md), [hợp đồng](servers/revit_bbs_review.py), các mô-đun `servers/bbs_*.py`, [phát lại hai bản](examples/lots/bbs_trial.py), [ca tích hợp](tests/test_bbs_trial.py) |
| Bê tông, tường và 4D/5D | [Kết cấu](docs/revit-concrete.md), [lô tường](docs/wall-lot.md), [cửa và lỗ mở](docs/revit-openings.md) |
| Trang tra cứu ngoại tuyến | Sửa [mẫu trang](templates/guide.html.in), [giao diện](templates/guide.css) hoặc [điều hướng](templates/guide.js). Chạy `python -B -m servers.guide` để [bộ tạo trang](servers/guide.py) nhúng cả ảnh bìa và dữ liệu. Kiểm bằng `node tests/navigation_page.cjs .venv/Scripts/python.exe` với Chrome và Playwright. Chỉ nhúng tài liệu đã duyệt công khai |
| Lịch sử thử trực tiếp | [Bằng chứng cầu nối](docs/field.md), [kiểm Navisworks](docs/verify-navis.md) và [kiến trúc](docs/MASTER-BLUEPRINT.md) |

Với bcf-client, chạy `python -B -m examples.field.navis_trial --check-client`. Với Chrome và Playwright đã có trên NODE_PATH, chạy `node tests/navis_page.cjs .venv/Scripts/python.exe`. Thêm đối số `.qa` nếu thư mục thử đã tồn tại để giữ tệp tải. Tách các mã phiên thật khỏi mẫu công khai.

Khi thay dữ liệu sổ mẫu, kiểm hai ca mỗi nghề rồi cập nhật biên bản bằng `python -m examples.acceptance.shifts --build`. Khi thay bộ thử IFC, đối chiếu từng thay đổi ở nguồn, phiên bản thư viện và kết quả mong đợi trước khi dùng `python -m examples.acceptance.ifc --build`. Với mẫu bàn giao, giữ yêu cầu độc lập với kết quả trích. Nếu cần tạo lại mẫu tổng hợp, dùng `python -m examples.handover.source --build`, kiểm phạm vi và dấu băm, sau đó chạy `python -m examples.handover.workbook --build`. Cuối cùng dựng trang bằng `python -m servers.guide`. Lần tiếp quản chỉ kiểm thì bỏ các lệnh dựng.

Khi đổi dữ liệu hoặc biểu mẫu BBS, chạy `python -m examples.lots.bbs_trial --build` trong môi trường có openpyxl. Tạo lại hai dòng mẫu bằng `python -m examples.lots.bbs_review --build`. Khi đổi dữ liệu hoặc bảng tính kho, chạy `python -m examples.lots.bbs_stock --build`. Kiểm riêng hai tệp kho bằng `./tests/print_bbs.ps1 -Stock` nếu có Excel desktop. Đối chiếu case skill, manifest, hồ sơ thử và bảng tính trước khi chạy `python -m servers.guide`. Kiểm chọn A/B, từng Mark, tải Excel, CSV, JSON và hiển thị trên màn hình nhỏ. Khi có Playwright và Chrome, chạy `node tests/bbs_page.cjs .venv/Scripts/python.exe` với Playwright trên đường dẫn mô-đun Node. Bài tùy chọn `./tests/print_bbs.ps1` cần Excel desktop, tạo phiên riêng và xuất hai PDF từ bản sao vào thư mục `.qa`. Xem [hướng dẫn nhận cặp bản trích](docs/bbs-handover.md).

## Giữ an toàn khi tiếp quản

- Ưu tiên RevitBridge và AutoCADBridge có sẵn. Không yêu cầu nhập lại mã Hub cho nhánh trực tiếp. Không bỏ qua phê duyệt của nhánh Hub. Chỉ dùng quyền đã được giao cho thao tác cụ thể.
- Không chạm phiên Revit đang chạy thử khác. Trước mọi lượt trực tiếp, kiểm lại danh sách đích, PID, thời điểm khởi động, ID tài liệu, view và phạm vi. Không dùng PID của đợt trước làm mặc định. Nếu chưa xác định được đích, chỉ thử ngoại tuyến.
- AutoCADBridge 2.6.0 đã thử trực tiếp AutoCAD 2024 và 2025. Navisworks mới biên dịch và thử mô phỏng. CDE chưa đồng bộ. Không mở lại các phiên AC–AL hoặc giao lại việc cũ chỉ vì thấy tin nhắn lịch sử.

## Hiện vật lưu từ v0.17.0

Thư mục `dist/v0.17.0/` có ZIP mã nguồn 657 tệp, ZIP BBS 35 tệp, ZIP Navisworks 10 tệp, ZIP 4D/5D 18 tệp, ZIP CDE 18 tệp, ZIP bàn giao 18 tệp, ZIP kiểm trước 1.0 có 114 tệp, trang ngoại tuyến và `SHA256SUMS.txt` đối chiếu tám hiện vật. Dùng [lệnh phát hành](docs/release.md) để tái lập từ nguồn đã duyệt. Chạy `python -B -m servers.release verify` trên đúng phiên bản. Khi đã sửa mã, dùng `build --output` trỏ tới thư mục mới rồi xác minh ở đó. Kiểm tra khi nhận bản cũ bằng nguồn cùng phiên bản đã đối chiếu.

Hai phiếu A4 bổ sung có bảng băm riêng `output/pdf/SHA256SUMS-v0.17.0.txt` trên máy thử. PDF gốc từ Excel ra Letter dù đã thử `-A4` trên bản sao. Bản đã chuyển khổ giữ văn bản nguồn và có thêm dòng ghi chú. Hai bản này không thuộc gói tái lập. Chưa in giấy.

Tệp `dist/SHA256SUMS.txt` ở cấp ngoài là lịch sử v0.11.0. Mục `../index.html` của nó ứng với trang bên trong ZIP nguồn cũ, trang gốc hiện đã chuyển sang v0.17.0. Không trộn hai danh sách.

Hai RVT thử ở `dist/Field-0.11.0/Revit/BBS-A.rvt` và `BBS-B.rvt`. Chỉ so mã băm với [bản ghi công khai](examples/lots/bbs-observations.json) khi nhận ca. Không đưa tệp RVT, biên nhận gốc, mã truy cập, đường dẫn riêng, `.venv`, `.qa` hoặc toàn bộ `dist` lên GitHub.

## Ghi chú tại thời điểm lập kế hoạch 0.17.0

Đối chiếu SHA-256 của đúng gói, đọc [biên bản theo ứng dụng](docs/acceptance.md) và chọn phép kiểm có nguồn đã được giao. Nếu chưa có nguồn mới, giữ nguyên kết quả ngoại tuyến. Khi có môi trường nhận, ưu tiên so một IFC và BCF mẫu cùng hai góc nhìn ở nơi thử riêng, ghi ứng dụng, phiên bản, trạng thái và kết quả. Mọi lần nhập vào hệ ngoài, thay đổi CDE hoặc thao tác Autodesk đều cần đúng phạm vi cho phép.
