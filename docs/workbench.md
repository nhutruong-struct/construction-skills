# Dùng công cụ theo nghề

[Kết quả v0.36.0](acceptance-35.md) · 360 ca theo nghề, 108 câu giao việc, 324 tình huống phải dừng và 12 tuyến bàn giao. Cả 38 vị trí còn chờ thử tại đơn vị.

[Đối chiếu hồ sơ qua các lần sửa](assignments.md) · Các đầu việc bổ sung, bảng đầu vào, cách xuất và kiểm lại theo vị trí.

[Mở 216 ca và sáu tuyến gốc](professional-acceptance.md). Mỗi nghề có thể chạy trực tiếp bằng `--role`. Kho thực hành chứa 48 mẫu nghiệp vụ chính, 8 biến thể theo nghề và 8 mẫu lệnh chuyên biệt.

[Mở ví dụ trên trang](../index.html#reviews) · [Tra nghề](vi-roles.md) · [Hợp đồng lệnh](MASTER-BLUEPRINT.md)

Chọn nghề, công việc và xem những dòng còn thiếu hoặc sai lệch. Trang chỉ hiển thị kết quả của dữ liệu giả định kèm theo. Mỗi ca có câu giao việc, điều cần kiểm trước, bộ nguồn JSON, bản đối chiếu chi tiết, CSV và Excel. Xem các dòng cùng đơn vị trước khi cộng. Trạng thái cần xử lý đếm dòng có cảnh báo, chưa xác định hoặc sai. Một tờ có thể chứa nhiều dòng.

- [Nhật ký, dụng cụ giao ca, QA/QC và HSE](shift-inputs.md)

## Bảng hiện trường khác mẫu

[Nhiều bảng trong một lần nhập](workbench-manifest.md) · [Đối chiếu nhiều căn cứ](standards-matrix.md) · [Chọn việc theo cách diễn đạt](assignment-routing.md)

Xem [cách ghép cột và nhập CSV, Excel, JSON hoặc một dòng ghi tay](workbench-input.md). Trước khi thay một bảng, kiểm một dòng xem trước, mã gốc, đơn vị và vị trí cột. Tệp nguồn và dự án cũ giữ nguyên. Bản sao mới có tệp chứng cứ riêng.

## Tạo tệp yêu cầu để gọi Hub

Bản v0.36.0 có 48 lệnh chính, tám mẫu khác theo vai trò và tám bài bổ sung dùng các lệnh có sẵn. Kho thử bên dưới còn có ba tệp đối số để lập chỉ mục IFC, nhập tiến độ và lập kế hoạch ngắn hạn. Tổng cộng 67 tệp yêu cầu và 246 nguồn. Bốn ca của từng hồ sơ bổ sung được phát lại riêng bằng [bộ kiểm hồ sơ](assignments.md).

Tại thư mục gốc, chạy lệnh chuẩn bị một lần trong thư mục mới. Lệnh tạo kho thử riêng `.qa/roles-demo`, các nguồn JSON, tệp đối số trong `requests` và danh mục `manifest.json`. Tất cả là số liệu giả định. Dùng thư mục đầu ra khác nếu đã có kho cùng tên. Giữ kho này tách biệt với dữ liệu công trình.

```powershell
$py = '.\.venv\Scripts\python.exe'
& $py -B -m examples.workbench.prepare
$hub = @('--root','.qa/roles-demo','--project','demo-roles','--mode','read_only')
$r = & $py -B -m servers.local @hub call site_output_reconcile '@.qa/roles-demo/requests/vn-site-engineer.json' | ConvertFrom-Json
& $py -B -m servers.local @hub export $r.result_id '.qa/roles-demo/nhat-ky.json'
& $py -B -m servers.local @hub export $r.csv_id '.qa/roles-demo/nhat-ky.csv'
if ($r.workbook_id) { & $py -B -m servers.local @hub export $r.workbook_id '.qa/roles-demo/nhat-ky.xlsx' }
```

Dùng trực tiếp tệp JSON tải về. Trình soạn thảo hoặc bộ chuyển đổi có thể viết lại `1.0` thành `1`, làm thay đổi dấu của bảng dù giá trị số giống nhau. Nếu gặp `CHANGED_TABLE`, đối chiếu với bản nguồn và lần sửa đã đăng ký, giữ nguyên cơ chế kiểm dấu.

Trên trang, **Gọi lệnh Hub với kho mẫu** hiện lệnh PowerShell cho đúng bài đã chọn. Dùng **Sao chép lệnh Hub** sau khi khởi tạo kho. Lệnh đọc tối đa 25 dòng đầu. Để xem tiếp, chuyển giá trị `next_cursor` nhận được vào `cursor` của `read_report` cho cùng `report_id` đến khi không còn con trỏ. Mục **Chạy lại tệp đã tải** dùng một gói độc lập. Nếu không muốn tạo kho mẫu, chỉ cần dùng lệnh này.

Tệp yêu cầu chỉ chứa đối số. Đối với lệnh nhiều bước, mẫu đã có bản trích của từng bước trước để có thể thử độc lập. Khi đổi một nguồn, chạy lại các bước phụ thuộc với mã đầu ra mới. Để làm thử riêng một nghề, dùng `python -B -m examples.workbench.trial --role vn-foreman --output .qa/thu-to-truong`. Đổi thành `vn-hse-engineer` và dùng thư mục mới để xem sổ HSE. Trang [Theo nghề](../index.html#reviews) đổi mẫu theo vai trò.

- [Nhật trình máy, tổ nghề, phiếu vật tư và kho](trade-shift-inputs.md)

- [Dự thầu, mua hàng, QS, hợp đồng và tạm ứng](commercial-inputs.md)

- [Giao ban ca, hồ sơ trình duyệt và dự báo chi phí](management-inputs.md)

- [Đường găng, mô phỏng và so phương án](schedule-options.md)

## Kiểm các hợp đồng đã có trong Hub

Trang có mẫu riêng cho những lệnh trả dữ liệu theo cấu trúc gốc. Sao chép đúng dòng lệnh trên trang. Chạy `python -B -m examples.workbench.extended` để kiểm mẫu bổ sung. Với `--packet` và `--output`, chương trình gọi đúng lệnh trong kho tạm, gom báo cáo và dữ liệu thành bản nháp JSON, CSV và Excel nếu có thư viện. Kết quả MCP giữ nguyên các trường của từng lệnh.

Trong kho thử, gọi `schedule_import` với `@.qa/roles-demo/requests/vn-planning-engineer-import.json`. Đặt mã kết quả vào `schedule_id` của yêu cầu `schedule_cpm` khi đổi dữ liệu. Tệp mẫu CPM đã có mạng công việc trùng nội dung với lần nhập mặc định. Bài `planning_lookahead` gồm lịch và hoạt động độc lập theo mẫu nghề.

- [Khảo sát, địa chất, kiến trúc, nội thất, cảnh quan và trắc đạc](design-inputs.md)

- [Thay đổi mô hình, kết nối cơ điện và phạm vi phối hợp](coordination-inputs.md)

- [Giao nộp BIM theo kế hoạch tổng và nhóm](delivery-inputs.md)

- [Xem trước liên kết, xuất tờ và so gói CDE](advisory-inputs.md). Các lệnh này chỉ có khi bật `plan_and_approve`. Mã bản nháp được lưu riêng để tra cứu, không thể chuyển thành kế hoạch thực thi. Không đọc thư mục đích thực, không thay mô hình hoặc gửi lên hệ ngoài.

- [Hồ sơ pháp lý và phiếu bảo trì](operations-inputs.md)

[Kiểm nguồn và chuyển kỳ](evidence.md) bằng tám hồ sơ có sai lệch.

## Thử một ca

Mở PowerShell từ thư mục gốc. Dùng Python đã có trong môi trường dự án. Ví dụ dưới đây tạo một bộ kết quả mới trong `.qa`. Đổi tên thư mục nếu đã chạy. Cần openpyxl để xuất bảng tính. Khi thiếu thư viện đó vẫn có JSON và CSV cho bộ nguồn JSON.

```powershell
$py = '.\.venv\Scripts\python.exe'
& $py -B -m examples.workbench.trial --case project_controls_report --output .qa/weekly-01
```

Mở `review.xlsx` và xem trang Tổng hợp, Đối chiếu và Nguồn. Với báo cáo tuần mẫu, so đường tích lũy, giờ công từng tổ và lịch từng phương án. Thử kiểm lại khi sản lượng mới là 600 m² trên 480 giờ công. Nếu năng suất giữ nguyên, 400 m² còn lại cần 320 giờ công. Đội 8 người cần 5 ca 8 giờ, đội 10 người cần 4 ca. Kết luận này chỉ xét lịch và điều kiện giả định trên một mũi.

Để thay dữ liệu, sao chép tệp `packet.json` sang tệp thử mới. Kiểm kết quả sau khi sửa một dòng nguồn. Ví dụ dùng gói `progress_quantity_track`, sửa lượng thi công trong một phiếu tại `assets.pc-diary.rows`. Với gói ở bước sau, thay cả kết quả trung gian bằng kết quả tính lại. Các gói mẫu độc lập không tự theo dõi thay đổi trong tệp khác.

```powershell
& $py -B -m examples.workbench.trial --case progress_quantity_track --output .qa/progress-01
& $py -B -m examples.workbench.trial --packet .qa/progress-01/packet.json --output .qa/progress-02
```

Bộ dữ liệu có ba phần. `tool` là tên công cụ kiểm tra, `args` là đối số, `assets` ánh xạ từng mã về nội dung JSON. Mỗi lần phát lại dùng kho tạm tách biệt. Lệnh không truy cập tệp từ đường dẫn trong gói. Với dự án có nhiều công việc hoặc bảng tính gốc, dùng kho theo dự án ở bước dưới.

## Làm việc trong một kho cục bộ

Dùng một mã tài liệu mới cho mỗi lần sửa. Lệnh `add` lưu bản sao. Chỉ nhập hồ sơ được phép dùng. Không trộn tệp thực tế với ví dụ. Đường dẫn chỉ dùng ở CLI, không truyền cho Hub qua đối số công cụ.

```powershell
$hub = @('--root','.qa/work-store','--project','sample-week','--mode','read_only')
& $py -B -m examples.workbench.trial --case project_schedule_import --output .qa/import-01
& $py -B -m servers.local @hub add pc-tasks .qa/import-01/assets/pc-tasks.json
$review = & $py -B -m servers.local @hub call project_schedule_import '@.qa/import-01/request.json' | ConvertFrom-Json
& $py -B -m servers.local @hub export $review.result_id .qa/schedule-01.json
& $py -B -m servers.local @hub export $review.csv_id .qa/schedule-01.csv
if ($review.workbook_id) { & $py -B -m servers.local @hub export $review.workbook_id .qa/schedule-01.xlsx }
```

- `report_id` cho phép đọc từng trang bằng `read_report`. `preview` ưu tiên tối đa năm dòng cần xử lý. `metrics` là các chỉ tiêu tóm tắt. Mở JSON đầy đủ để xem các cột dài, phép tính, số liệu chuyển bước và dấu băm nguồn.
- `result_id` là mã tệp JSON kết quả. Ở bước tiếp theo dùng mã trong cùng dự án. Các tên `schedule_id`, `progress_id`, `labor_id`, `forecast_id`, `analysis_export_id` và `lookup_id` trỏ tới chính kết quả tương ứng. Chọn đúng loại lệnh nhận. Lịch của `project_schedule_import` dùng cho chuỗi kiểm soát dự án. Lệnh `schedule_cpm` dùng lịch FS tạo bởi `schedule_import`.
- `hold` yêu cầu xem dòng vướng. `review_required` vẫn phải chuyển chuyên môn kiểm. Không tự ký hoặc thay đổi nguồn. Dòng không rõ giữ trống hoặc `null`. Giữ kết quả cũ khi có phiên bản mới. Xem mã nguồn, giá trị cũ/mới và đối chiếu lại các dòng phụ thuộc.

## Hướng dẫn theo nghiệp vụ

- [MS Project và Excel](pc-inputs.md) · từ bản xuất lịch đến sản lượng theo kỳ, giờ công và báo cáo.
- [Kết cấu và CSI](csi-inputs.md) · ánh xạ bảng, đổi đơn vị, rà mô hình, phản lực và bảng giao tải.
- [BIM và Shopdrawing](package-inputs.md) · quy tắc, yêu cầu, danh mục tờ và phản hồi.

## Tra tiêu chuẩn từ danh mục được cấp

Thử `--case standard_lookup` và `--case standard_clause_trace`. Dữ liệu DEMO-17 là giả định. Công cụ dùng danh mục cục bộ. Không tự tải tiêu chuẩn, kết luận hiệu lực pháp lý hay quyết định thay người thiết kế.

1. Với `standard_lookup`, truyền `catalog_id` của danh mục, `query` chứa số hiệu hoặc tên, `discipline`, `jurisdiction`, `as_of` và `edition` hoặc `null` nếu cần liệt kê nhiều bản. Chọn theo `candidate_ids`. Mỗi dòng nguồn ghi mã, tên, loại, cơ quan, phiên bản và sửa đổi, ngày ban hành, ngày áp dụng, ngày hết khoảng áp dụng, thay thế, chuyển tiếp, quyền đọc và ngày tra. Điền `null` cho thông tin chưa biết theo mẫu.
2. Với `standard_clause_trace`, đặt `candidate_id` bằng mã bản ghi, không dùng mã kết quả tìm kiếm. Đọc `project_rules_id` để biết danh mục, phạm vi, ngày chốt, bản áp dụng và yêu cầu. Đối chiếu địa bàn, bộ môn, năm, sửa đổi và điều kiện chuyển tiếp. Dùng địa chỉ HTTPS của nguồn được phép đọc hoặc mã danh mục như `register:demo-17-R02`. Nếu ngày kiểm nguồn trước hoặc sau ngày chốt, giữ trạng thái chờ cho tới khi có bản đối chiếu đúng kỳ.
3. Chỉ truyền `licensed_asset_id` khi có chỉ mục được cấp quyền, cùng mã được khai báo tại `allowed_index_id`. Nếu chỉ có thông tin thư mục, để `null`. Mỗi yêu cầu ghép đúng một vị trí, trang, đơn vị, phạm vi và xác nhận ngoại lệ. Không đưa toàn văn, khóa truy cập hoặc đường dẫn riêng vào gói. Mã quyền trong bản trích không tự cấp quyền sử dụng.
4. Giao người kiểm danh sách điểm đang chờ. Sau khi có căn cứ đã xác nhận, mới cân nhắc so quy tắc số bằng `design_check_rules` với đơn vị và phiên bản phù hợp.
