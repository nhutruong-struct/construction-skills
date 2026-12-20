# Nhập nhiều bảng và xem lại nguồn thay đổi

Dùng [bản kê nguồn](../servers/workbench_manifest.py) khi cần thay nhiều bảng trong một bản sao gói đối chiếu. Nếu chỉ thay một bảng, có thể dùng [cách nhập một bảng](workbench-input.md). Cả hai chế độ đều chạy cục bộ. Bước nhập không gọi lệnh nghiệp vụ, ghi vào Hub, gửi tệp hay lưu ghi chú dự án.

Các bảng dùng chung [quy tắc dấu thập phân và đơn vị tiền](workbench-input.md). Có thể khai `number_format` cạnh `columns` và `units` riêng ở mỗi bảng. Thay khai báo cần lần sửa nguồn mới, kể cả khi kết quả quy đổi trùng nhau. Ghi tiền VND bằng số nguyên liền chữ số, không dùng hệ số đổi đơn vị khối lượng. Nếu bị chặn do dấu phân cách mơ hồ, xem `table`, `row`, `column`, `cell` và `hint` trong danh sách lỗi, đối chiếu lại nguồn trước khi sửa.

## Thử hai lần nhập trong cùng tuần

Các lệnh PowerShell dưới đây dùng dữ liệu giả định từ [bộ tạo mẫu](../examples/workbench/manifest_demo.py). Chọn thư mục thử mới. Đổi `csv` thành `json` hoặc `xlsx` và chọn thư mục khác để thử định dạng còn lại. Với Excel, cần có sẵn `openpyxl` và `defusedxml`.

```powershell
$py = '.\.venv\Scripts\python.exe'
$dir = '.qa/bo-tuan-30'
& $py -B -X utf8 -m examples.workbench.manifest_demo --output $dir --format csv
$a = @('--packet', "$dir/packet.json", '--manifest', "$dir/manifest.json")
& $py -B -X utf8 -m servers.workbench_input @a
& $py -B -X utf8 -m servers.workbench_input @a --output "$dir/A.json"
```

Không có `--output`, lệnh chỉ kiểm và tóm tắt số dòng. Kiểm `valid`, `errors`, `tables` và `summary` trước khi xuất. Bản A có 4 bảng, 16 dòng. Mã việc `001` giữ nguyên. Phiếu T24 ghi 120.000.000 mm². Theo phép đổi trong bản kê, kết quả là 120 m². Với sổ Excel, xem ô J6 trên trang `Progress`.

```powershell
& $py -B -X utf8 -m examples.workbench.manifest_demo --output $dir --previous "$dir/A.json.sources.json"
$b = @('--packet', "$dir/packet.json", '--manifest', "$dir/manifest-B.json")
& $py -B -X utf8 -m servers.workbench_input @b --output "$dir/B.json"
```

Bản B chỉ sửa T24 từ 120 lên 145 m² gộp, có 5 m² làm lại. **Hai dòng cần kiểm lại** gồm T24 và BB24. Biên bản BB24 có cùng mã việc, mục khối lượng, khu, đơn vị và ngày với T24. Số trên BB24 vẫn giữ nguyên. 14 dòng khác không bị đánh dấu, kể cả khi dấu SHA-256 của toàn bộ sổ Excel thay đổi.

Sau khi rà bản nháp, chạy riêng lệnh nghiệp vụ với hai gói giả định. Hai thư mục kết quả bên dưới đều phải là thư mục mới.

```powershell
& $py -B -X utf8 -m examples.workbench.trial --packet "$dir/A.json" --output "$dir/ket-qua-A"
& $py -B -X utf8 -m examples.workbench.trial --packet "$dir/B.json" --output "$dir/ket-qua-B"
```

| Chỉ tiêu của `progress_quantity_track` | Lần A | Lần B |
|---|---:|---:|
| Kế hoạch | 650 m² | 650 m² |
| Sản lượng mới | 600 m² | 620 m² |
| Nghiệm thu | 540 m² | 540 m² |
| Chờ đối chiếu | 60 m² | 80 m² |
| Còn lại theo khối lượng 1.000 m² | 400 m² | 380 m² |

Số mới của B bằng 4 × 120 + 145 − 5 = 620 m². Lệnh nhập chỉ so các bảng, cần đọc `result.json` của bước nghiệp vụ để biết tổng và các kết luận theo quy tắc dự án.

## Lập bản kê riêng

Dùng thư mục cục bộ chỉ chứa bản sao được phép đọc. Đặt tệp gói, bản kê, các nguồn, tệp đối chiếu lần trước và đầu ra cạnh nhau. Chỉ dùng tên tệp, không dùng đường dẫn con, liên kết hoặc đường dẫn mạng trong bản kê. Không đưa hồ sơ thật vào thư mục mã nguồn, vào trang công khai hoặc vào tệp mẫu của nghề.

Bắt đầu từ bản kê được tạo ở trên. Lấy SHA-256 của **đúng tệp đã lưu** bằng `(Get-FileHash -LiteralPath $tep -Algorithm SHA256).Hash.ToLowerInvariant()`. Chỉ sửa bản sao mới.

| Trường của bản kê | Quy ước |
|---|---|
| `profile`, `tool`, `mode` | Dùng `workbench-manifest-v1`, tên lệnh đọc của gói và `sample` cho bài thử hoặc `project` cho hồ sơ công việc. Nhãn do người lập khai. |
| `project`, `period_start`, `as_of` | Cùng dự án, ngày đầu và ngày chốt theo YYYY-MM-DD. Kiểm với phạm vi có sẵn trên gói. Với tiến độ, giữ nguyên bản kế hoạch đã nhập và đường cơ sở. |
| `revision`, `reason` | Mã lần nhập riêng và lý do. Mỗi lần so tiếp dùng mã mới. |
| `template_sha256` | Dấu của gói ban đầu. Dùng cùng tệp này để so hai lần nhập của cùng kỳ. |
| `required`, `tables` | Danh sách tên bảng bắt buộc và các mô tả nhập. Mọi bảng đã liệt kê đều phải đọc được. Các bảng có `table` và `rows` ở cấp tài sản trực tiếp của gói phải được khai đủ. |
| `previous` | Dùng `null` khi nhập lần đầu. Lần sau dùng đối tượng có `name` là tên tệp `.json.sources.json` liền trước và `sha256` của tệp đó. Giữ cả gói JSON đã xuất của lần trước. |

Mỗi phần tử `tables` cần các trường sau.

- `name`, `asset`, `path` xác định bảng và đích. Ví dụ `Progress`, `pc-diary`, `["rows"]`. Đích phải là mảng có sẵn trong tài sản được đối số lệnh tham chiếu trực tiếp. Hai đường dẫn không được trùng hoặc bao nhau.
- `key` là mảng tên cột đích đủ phân biệt từng dòng. Ví dụ `["Ticket"]` nếu một phiếu chỉ có một dòng. Nếu nhiều dòng, thêm khóa dòng thích hợp. Không dùng số thứ tự trong tệp. Khóa trùng, trống hoặc sai kiểu cần xử lý trước khi nhập. `recipient` ghi người hoặc bộ phận phải đối chiếu.
- `source` gồm `name`, `revision`, `sheet`, `authorized` và `sha256`. Dùng đúng tên trang với Excel, để `null` với CSV và JSON. Chỉ đặt `authorized` bằng `true` khi đã có quyền đọc. Với một sổ, phải khai đủ mọi trang, mỗi trang một lần, cùng dấu tệp. Hai bảng có thể dùng hai lần sửa khác nhau trong cùng sổ.
- `columns` và `units` dùng [quy tắc ghép cột và đơn vị](workbench-input.md). Khai `text` cho mã. Cột số phải có quy tắc đổi hoặc giữ nguyên. Không làm tròn để ép số vào kiểu đích. Với tiến độ, khai `day_field` là `Day` cho bảng có ngày. Với gói khác, dùng `day_field` khi cần kiểm ngày của dòng nằm trong kỳ.
- `depends_on` có thể rỗng. Mỗi đối tượng chỉ rõ bảng nguồn `table` và các cột đích cùng tên để ghép tại `on`. Ví dụ bảng `Accepted` khai `[{"table":"Progress","on":["TaskUID","BOQ","Area","Unit","Day"]}]`. Mỗi cột ghép phải có ở cả hai bảng, giá trị không được trống.

Cách ghép phụ thuộc do người lập khai. Công cụ so cùng khóa dòng qua hai lần, so các giá trị đã đổi và quy tắc cột, rồi tìm các dòng phụ thuộc trực tiếp và gián tiếp theo cả hai bản. Đổi khóa có thể tạo một dòng vắng và một dòng thêm. Đổi thứ tự dòng hoặc chỉ đổi dấu tệp không tự làm thay đổi giá trị. Không dùng chức năng này để chuyển kỳ, thay đường cơ sở hay kết luận một quan hệ nghiệp vụ chưa khai.

## Đọc và giao kết quả

| Tệp xuất khi chọn `B.json` | Nơi kiểm tra |
|---|---|
| `B.json` | Gói mới để người nhận rà và chạy bước nghiệp vụ riêng. |
| `B.json.summary.json` | Dự án, kỳ, lần nhập, số bảng, số dòng và số cần kiểm lại. |
| `B.json.sources.json` | Bản kê, dấu tệp, `records` của lần hiện tại, `changes` cần đối chiếu, `history` dẫn về các lần trước. |
| `B.json.review.csv` | Mỗi dòng có khóa, nguồn, trang, vị trí, dữ liệu gốc, giá trị sau đổi, đơn vị, lý do và người nhận. Khi mở trong Excel, nhập cột mã ở dạng văn bản. |
| `B.json.review.xlsx` | Khi có thư viện xuất Excel, mở ba trang Tổng hợp, Đối chiếu và Nguồn. |

Trong `records`, `source_row` là số dòng tính từ 1. CSV và Excel dành dòng 1 cho tiêu đề. Với JSON, số này là thứ tự đối tượng. `cells` lưu địa chỉ ô Excel hoặc số thứ tự cột từ 1 cho từng tên nguồn. `original` là giá trị đọc được, `mapped` là giá trị sau ghép. Mở `manifest.tables` để tra lại tên trường đích và quy tắc đổi.

Lọc `rule` theo `added`, `removed`, `changed`, `dependent` để rà phần thay đổi. Xem `changed_fields`, `previous`, `previous_source` và `cause` để tìm dòng cũ hoặc một nguyên nhân cần kiểm. Dòng `initial` thuộc lần nhập đầu, dòng `unchanged` không có thay đổi theo các quan hệ đã khai. Bảng kê chỉ giúp truy nguồn, không xác nhận hồ sơ đúng hoặc đủ để phê duyệt. Khi tiếp tục trên Hub, dùng `project_resume` đúng dự án và nghề. Chỉ lưu ghi chú nếu được giao.

## Nhập vào hồ sơ nghề qua `source_id`

Với [36 đầu việc bổ sung](assignments.md), tệp đối số chỉ chứa `source_id`. Tệp đó dẫn tới bản kê nghiệp vụ `review-rXX-v1` rồi mới tới từng bảng. Bản kê nhập `--manifest` mô tả cách đọc cột và truy nguồn. Hai loại bản kê phục vụ hai việc khác nhau. Xem [mẫu R23](../examples/workbench/mapped_role.py) và [các ca chặn](../tests/test_assignment_tables.py).

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py -B -X utf8 -m examples.workbench.mapped_role --format csv  --output .qa/water-csv
& $py -B -X utf8 -m examples.workbench.mapped_role --format json --output .qa/water-json
& $py -B -X utf8 -m examples.workbench.mapped_role --format xlsx --output .qa/water-excel
```

Mỗi lệnh tạo mới `template.json`, hai nhóm tệp nguồn B, C, bản kê nhập, kết quả nhập và lịch sử. Hai bảng phẳng `observations` và `foundation` có tổng tám dòng. Các bảng mốc, đợt đo và đầu ống giữ nguyên. Chuyển độ sâu 1.400 mm thành 1,4 m một lần. Bên móng đối chiếu được 3/4 số đọc ở B, lệch 0,4 m tại một dòng. Bổ sung M02 ở C thì khớp 4/4. Ba định dạng phải cho cùng `packet_sha256` và `result_sha256` ở từng lần nhập. Dấu của chính tệp CSV, JSON và XLSX khác nhau.

Khi chuẩn bị dữ liệu đã được phép sử dụng, lưu tệp riêng và bắt đầu từ hồ sơ của đúng nghề. Chỉ ghép các bảng phẳng có đủ cột. Với dữ liệu lồng nhau, tài liệu PDF hoặc trích đoạn chuyên ngành, dùng JSON đúng cấu trúc trong hướng dẫn của nghề. Không chuyển các nguồn đó thành chữ để ghép cột.

- Đối chiếu `tool`, `profile`, `role_id`, dự án, phạm vi, ngày chốt, chế độ và dấu của từng bảng. Khớp `name` với tên trong `sources`, `asset` với `asset_id`, `path` với `["rows"]`. Cột `id` phải là `text`. Có thể thay một bảng riêng qua `--map` khi đã có gói tham chiếu hợp lệ.
- Mỗi lần thay nội dung bảng đã có dữ liệu cần mã lần sửa bảng mới. Đổi cả mã lần sửa hồ sơ khi bảng thay đổi. Bản nhập tạo mã mới cho bảng thay đổi và bản kê, giữ mã nguồn còn nguyên. Không thay tệp gốc. Dùng cùng tệp mẫu để so hai kỳ qua `previous`. Xem đường dẫn `asset_id` mới trong tệp kết quả trước khi chuyển sang lệnh nghiệp vụ.
- Hàng có cột dự án hoặc phạm vi phải khớp với bảng. Không trộn `project` với `sample`. Một giá trị làm lại tính cùng diện tích thi công phải dùng cùng đơn vị và phép đổi. Tự đổi mã hoặc gắn lại dấu không chứng minh quyền sử dụng.
- Thông tin `review_mode`, `review_project`, `review_scope`, `review_revision`, `review_as_of` đi cùng từng dòng kết quả nghiệp vụ khi xuất CSV hoặc Excel. Dùng mã kho cục bộ tách biệt khi chạy thử. Mã dự án trong hồ sơ là căn cứ đối chiếu nghiệp vụ, không cấp quyền truy cập kho.

## Giới hạn và ca chặn

Tối đa 24 bảng, 3.000 dòng một bảng, 6.000 dòng và 64.000 ô mỗi bộ. Mỗi nguồn tối đa 8 MiB, tổng không quá 32 MiB. Bản kê tối đa 512 KiB. Chỉ đọc CSV và JSON UTF-8 hoặc sổ XLSX có trang hiển thị. Tách thành bản giá trị có đối chứng nếu nguồn có công thức, macro, liên kết ngoài, ô gộp hoặc vùng ẩn. Lệnh không tính công thức hoặc suy giá trị ô.

Khi gặp lỗi, kiểm `errors` theo bảng, dòng, cột, ô nếu có. `SOURCE_CHANGED` báo tệp khác dấu đã khai. `PREVIOUS_CHANGED` và `PREVIOUS_PACKET_CHANGED` yêu cầu đối chiếu lại hồ sơ liền trước. `CHANGED_TABLE_REQUIRES_NEW_REVISION` cần lần sửa mới của bảng. Lịch sử giữ tối đa 64 tham chiếu cũ và kiểm trực tiếp bản liền trước. `OUTPUT_ALREADY_EXISTS` yêu cầu tên đầu ra khác. Không tự đổi dấu hoặc sửa đè bản cũ để bỏ qua lỗi.

```powershell
& .\.venv\Scripts\python.exe -B -m unittest tests.test_workbench_manifest tests.test_workbench_input
```

## Trở lại đúng hồ sơ

Trên [trang Theo nghề](../index.html#reviews), mở **Nhập nhiều bảng và tra căn cứ**. Bộ tải xuống có tệp A và B, từng bảng gốc và biên nhận kèm theo. Sau khi giải nén vào thư mục riêng, chạy lại `--packet packet.json --manifest manifest-B.json --output check.json` từ thư mục đó với tên mô-đun và Python như ví dụ trên, hoặc dùng các đường dẫn cùng thư mục tính từ gốc kho.

Dùng `project_resume` với đúng dự án và vai trò. Kiểm `source_checks`, mã dự án, trạng thái mẫu hay công việc, lần sửa và dấu của tệp `.sources.json` trước khi dùng lại. Ví dụ T24 đã đổi, người phụ trách QA/QC cần xem lại BB24. Nhập bảng và xem báo cáo không tự lưu ghi chú. Nếu được giao lưu, đăng ký biên nhận vào kho riêng và dùng [project_checkpoint](project-memory.md) với tham chiếu và phiên bản vừa đọc. Không lưu nguồn riêng tư vào thư mục công khai.
