# Kiểm tra hồ sơ bàn giao tài sản vận hành theo mẫu CS-FM-1

V0.17.0 kiểm một cơ sở và một lần sửa theo bộ trường dự án tổng hợp. Dùng bảy nhóm thông tin [đã chọn](openbim.md) để đối chiếu trước khi giao dữ liệu vận hành (FM). Đây là tập con phục vụ thực hành theo cấu trúc COBie, không chứng nhận tuân thủ đầy đủ phiên bản COBie nào. Chưa nhập sản phẩm FM của nhà cung cấp.

## Nguồn

Công cụ `bim_handover` nhận model_id và requirements_id là hai mã JSON khác nhau, cùng dự án cục bộ. profile bằng cobie cho bảng quan hệ, fm cho sổ tài sản. Cả hai dùng cùng tiêu chí chặn. Không nhận URL, đường dẫn, gói nhị phân, ghi mô hình hay hệ thống đích. Mọi trường phải hiện diện. Dữ liệu ngoại tuyến không chứng minh người lập hoặc thẩm quyền ký.

- `model` có project_id, source_id, revision, source_sha256, observed_on và tables. source_sha256 là SHA-256 chữ thường của tệp IFC gốc do bên trích khai báo. observed_on là ngày trích. Bảy bảng dưới đây nằm trong tables. Mỗi bảng là danh sách đối tượng có đúng các trường theo thứ tự cột quy ước. Thứ tự khóa JSON không ảnh hưởng kết quả.
- `requirements` có project_id, source_id, revision, source_sha256, effective_on, facility_name, categories, units và expected. effective_on là ngày hiệu lực cần so, không sớm hơn ngày trích. categories và units là danh sách mã hợp lệ. expected là danh sách độc lập có asset_id, fm_id, ifc_guid, type_name, space_name, system_name, capacity và unit cho từng tài sản bắt buộc. Phải khớp cả tập, kể cả dòng thừa.
- Mã ASCII phân biệt hoa thường, bắt đầu bằng chữ hoặc số, tối đa 64 ký tự gồm chữ, số, gạch dưới, gạch ngang và chấm. Không dùng hai dấu chấm liên tiếp. Không nhận hai khóa mã chỉ khác hoa thường. Riêng IFC GUID giữ chính xác cả hoa và thường. GUID theo mẫu nén IFC gồm 22 ký tự, ký tự đầu từ 0 đến 3. Ngày theo YYYY-MM-DD. Công suất hoặc lưu lượng capacity là chuỗi thập phân dương dạng chuẩn, tối đa 12 số phần nguyên và 6 chữ số lẻ, không có số 0 thừa sau dấu chấm. Không tự đổi đơn vị. Chỉ nhận mã đơn vị kW, L/s và m3/h khi có trong yêu cầu.

| Bảng | Các trường | Quan hệ cần kiểm |
|---|---|---|
| Facility | name, description | Một cơ sở đúng tên yêu cầu |
| Level | name, facility_name | Trỏ tới cơ sở |
| Space | name, level_name | Trỏ tới tầng |
| Type | name, category, manufacturer, model_number | Danh mục yêu cầu, hãng và mã sản phẩm |
| Component | name, type_name, space_name, asset_id, fm_id, ifc_guid, serial, installed_on, warranty_until, capacity, unit, verified | Tên thiết bị, loại, phòng, mã chủ đầu tư, mã FM, GUID, số máy và tình trạng kiểm |
| System | name, component_names | Danh sách tên thiết bị không lặp. Mẫu giới hạn mỗi thiết bị thuộc đúng một hệ |
| Document | name, component_name, kind, reference, revision | Dẫn chiếu bằng mã tài liệu, không đi theo liên kết. Mỗi thiết bị cần một manual và một warranty |

Tên là khóa chính trong từng bảng. description và manufacturer là văn bản, verified là boolean, các trường còn lại dùng kiểu mã, ngày, GUID, số đo hoặc danh sách như mô tả. installed_on không sau ngày trích. warranty_until không trước ngày lắp. Nếu đã hết bảo hành, vẫn phải giữ ngày thật và báo riêng. Không tự bổ sung serial, ngày hoặc giấy tờ. Trường thiếu dữ liệu để trống hoặc null để nhận lỗi tương ứng. Thiếu cột hoặc sai cấu trúc bị từ chối. Mỗi bảng tối đa 1.000 dòng, Component tối đa 500.

## Chạy lại năm tình huống

Dùng Python theo [hướng dẫn cài đặt](setup.md). Từ thư mục `construction-skills`, giải nén gói mẫu cùng phiên bản vào thư mục `handover` nằm cạnh thư mục mã nguồn. Mỗi bộ `handover-<tên>-input.json` gồm `model` và `requirements`. Tệp `-output.json` gồm kết quả cả hai chế độ. So theo giá trị JSON. Khi thiếu thư viện IFC hoặc Excel, vẫn có thể đối soát hai JSON và CSV đã cung cấp.

```powershell
& $py -B -m examples.handover.trial
& $py -B -m examples.handover.trial --input ../handover/handover-base-input.json --full
& $py -B -m examples.handover.trial --case missing
& $py -B -m examples.handover.trial --roundtrip
& $py -B -m examples.handover.trial --input ../handover/handover-base-input.json --return-csv ../handover/assets.csv
& $py -B -m examples.handover.source
& $py -B -m examples.handover.workbook
```

Hai lệnh cuối dùng IfcOpenShell và openpyxl để kiểm lại mẫu đã lưu. Bộ trích chỉ dành cho `equipment.ifc`, một IFC4 thử không có hình học, gồm một quạt và hai bơm. Dữ liệu thuộc dự án giả định `demo-vn`, nguồn MEP-DEMO, lần sửa R03. Trích ngày 06/05/2026 và đối chiếu tại 07/05/2026 với [danh sách độc lập](../examples/handover/requirements.json). Ca cơ sở trùng bản trích từ IFC. Các ca còn lại cố tình thay đổi bản trích JSON và giữ tham chiếu nguồn mẫu để kiểm phản ứng. Không dùng các ca này làm bằng chứng về nội dung IFC.

| Ca | Điều kiện thử | Kết quả cho mỗi chế độ |
|---|---|---|
| base | 3 tài sản, 17 dòng trên 7 bảng | 0 lỗi, có nháp |
| keys | Mã vận hành lặp, sai phòng và liên kết hệ | 7 lỗi, giữ chờ |
| missing | Thiếu số máy, ngày hết bảo hành, xác minh và tài liệu hướng dẫn | 4 lỗi, giữ chờ |
| drift | Khác lần sửa, đơn vị và trị số | 3 lỗi, giữ chờ |
| expired | Ngày bảo hành hợp lệ nhưng đã hết hạn | 0 lỗi, 1 cảnh báo cần xử lý, có nháp |

`invalid` đếm lỗi, một thiết bị có thể có nhiều lỗi. Trường `line` tính dòng đầu của dữ liệu là 2 theo cách đánh số CSV có một dòng tiêu đề. Số 0 là thông báo chung hoặc không có dòng tương ứng. Trong bảy bảng chi tiết của `review.xlsx` bản cơ sở, tiêu đề ở hàng 4, dữ liệu bắt đầu từ hàng 5. Cộng 3 vào số dòng dương khi tra cùng bảng, cùng thứ tự, chưa lọc hoặc sắp xếp. Phiếu Excel dùng để đọc, không phải nguồn nhập ngược.

## Đăng ký và đọc biên bản qua Hub

Ví dụ sau dùng kho thử mới trong thư mục tạm. Quyền quản trị cục bộ đăng ký bản sao đầu vào. Lệnh kiểm chỉ đọc nguồn, tạo biên bản và nháp trong kho. Không trỏ vào hồ sơ công trình. Dừng nếu lệnh trước báo lỗi. Tệp đích khi xuất phải chưa tồn tại.

```powershell
$scratch = Join-Path ([IO.Path]::GetTempPath()) ("cs-fm-" + [guid]::NewGuid().ToString("N"))
$hubOptions = @("-B","-m","servers.local","--root",$scratch,"--project","demo-vn","--mode","read_only")
& $py @hubOptions add model examples/handover/model.json
& $py @hubOptions add requirements examples/handover/requirements.json
$result = & $py @hubOptions call bim_handover '@examples/handover/request.json' | ConvertFrom-Json
$read = Join-Path $scratch "read.json"
@{report_id=$result.report_id; cursor=$null; limit=50} | ConvertTo-Json | Set-Content -LiteralPath $read -Encoding utf8
& $py @hubOptions call read_report ("@" + $read)
if ($result.package_id) {
    & $py @hubOptions export $result.package_id (Join-Path $scratch "package.json")
}
```

Với nguồn đúng cấu trúc, đọc hết các trang qua `next_cursor` cho đến khi không còn con trỏ. Lỗi chặn tạo gói trả `package_id` bằng null. Sai cấu trúc, sai dự án hoặc dùng một mã nguồn hai lần thì lệnh từ chối. Muốn nhận bảng quan hệ, dùng bản sao [yêu cầu](../examples/handover/request.json) và đổi `profile` sang `cobie`. Cả hai gói đều có `review_only` bằng true.

Phân biệt ba loại dấu băm. Bản ghi đăng ký giữ SHA-256 của byte JSON đầu vào, còn `source_sha256` chỉ tệp IFC. Trong kết quả, `fingerprints` nhận diện nội dung JSON chuẩn hóa của hai nguồn và `review_sha256` nhận diện nội dung nháp trước khi thêm trường băm này. Đối chiếu với nguồn độc lập được phép. Dấu băm không xác thực người lập, quyền phát hành hoặc nội dung thực sự của tệp gốc bên ngoài.

## Kiểm bản xuất lại của hệ vận hành

Mẫu CSV gồm 28 cột theo đúng thứ tự trong `assets.csv`, UTF-8, dấu phẩy, giữ chuỗi mã và ngày. So toàn bộ trường theo `asset_id`, không dựa vào vị trí dòng. Chênh đơn vị, trùng mã, thêm hoặc thiếu tài sản đều làm `matched` bằng false. Cờ `sent` luôn bằng false. `--roundtrip` chỉ nhập ba tài sản tổng hợp vào SQLite trong bộ nhớ và xuất theo thứ tự ngược. Đã thử cả đổi đơn vị và lặp tài sản làm mất một mã dù số dòng không đổi.

Khi có bản xuất thử được phép, chạy `--input` với gói hai nguồn và `--return-csv` với bản sao CSV, kèm `--project` đúng mã dự án nếu khác mẫu. Mỗi tệp đầu vào CLI tối đa 2 MiB. Không tự động tải tệp, xem nội dung tài liệu dẫn chiếu, nhập vào phần mềm của nhà cung cấp hoặc cấp quyền nghiệm thu.
