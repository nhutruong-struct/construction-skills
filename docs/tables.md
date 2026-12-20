# Từ bảng tiến độ và khối lượng đến báo cáo kiểm tra

[Ví dụ chạy được](../examples/tables/demo.py) nạp dữ liệu giả vào một dự án SQLite tạm thời, gọi 10 công cụ của [mô-đun bảng tính](../servers/tables.py), in kết quả và đóng dự án. Chạy từ thư mục gốc trong môi trường Python của dự án.

```shell
python -m examples.tables.demo
python -m unittest tests.test_tables -v
```

| Kiểm tra | Kết quả mẫu |
|---|---|
| Tiến độ từ 27/07/2026 | 4 công việc, đường găng A → B → D, kết thúc lúc 16 giờ ngày 30/07/2026 theo UTC+07. C có 480 phút dự trữ. |
| Bóc tách và giá | 12,5 + 7,5 = 20 m², nhân 300.000 VND/m² thành 6.000.000 VND. Nếu giá R01 tăng 10%, chi phí tăng 600.000 VND. |
| Danh mục bản vẽ | 3 dòng, số A02 xuất hiện ở hai phiên bản. Kiểm tra trước phát hành ghi 2 lỗi chặn, 1 cảnh báo và 1 mục thiếu chứng cứ. |
| Hồ sơ bàn giao | Cùng một tệp sai trạng thái sử dụng và thiếu đầu mối. Cần xử lý cả hai phát hiện. |

Bảng tính đầu vào là bản trích xuất tĩnh. Các công cụ chỉ đọc dữ liệu được đăng ký và tạo kết quả riêng trong dự án. Chúng không thay đổi tệp nguồn, cân bằng tài nguyên, phê duyệt dự toán hoặc phát hành lên CDE.

## Dùng dữ liệu của dự án

Mỗi tham số kết thúc bằng `_id` trỏ đến tài liệu đã đăng ký trong cùng dự án, ngoại trừ `material_id` là mã đơn giá dùng khi chạy kịch bản. Dùng ID trả về của từng bước để chạy bước sau. Khi có `report_id`, gọi `read_report` với `cursor` ban đầu bằng `null` và theo `next_cursor` đến hết. [Hợp đồng JSON](../schemas/tools.json) quy định đầy đủ các trường đầu vào và đầu ra.

Ví dụ dưới đây dành cho PowerShell 7.4 trở lên. Thay `ID_TIEN_DO` bằng `schedule_id` nhận từ bước nhập.

```powershell
python -m servers.local --project demo add schedule templates/schedule.csv
python -m servers.local --project demo add columns examples/tables/columns.json
python -m servers.local --project demo add calendar examples/tables/calendar.json
python -m servers.local --project demo call schedule_import '{"source_id":"schedule","format":"csv","mapping_id":"columns"}'
python -m servers.local --project demo call schedule_cpm '{"schedule_id":"ID_TIEN_DO","calendar_id":"calendar","data_date":"2026-07-27"}'
```

### 1. Nhập lịch và tính đường găng

[Tiến độ mẫu](../templates/schedule.csv) dùng một dòng cho mỗi quan hệ tiền nhiệm. D có hai dòng cùng định nghĩa công việc và hai tiền nhiệm khác nhau. Công việc đầu mạng để trống ba trường quan hệ. Dùng [ánh xạ cột](../examples/tables/columns.json) rỗng khi tên cột đã khớp hoặc đặt `{"columns":{"activity_id":"Mã việc"}}` để đổi tên cột nguồn. Có thể thêm cặp ngày `baseline_start` và `baseline_finish` cho từng việc. Ngày gốc chỉ được lưu để tham chiếu.

- `schedule_import` đọc CSV/XLSX. Xuất lịch từ MS Project hoặc P6 ra bảng trước. Tên cột không hỗ trợ, khai báo mâu thuẫn, quan hệ lặp và tiền nhiệm không tồn tại gây lỗi. Quan hệ khác FS, giá trị `constraint` khác rỗng hoặc nhiều lịch tạo cảnh báo và chặn tính CPM.
- `schedule_cpm` dùng [lịch một ca](../examples/tables/calendar.json). `weekdays` đánh số thứ Hai là 1, Chủ nhật là 7. Điền ngày nghỉ dạng YYYY-MM-DD, giờ bắt đầu, thời lượng ca tính bằng phút và độ lệch UTC cố định. `calendar_id` bên trong cấu hình phải khớp với mã lịch trên các dòng. Hỗ trợ quan hệ kết thúc → bắt đầu (FS) và độ trễ bằng số phút làm việc nguyên không âm.
- Giả định toàn bộ thời lượng là phần còn lại tại `data_date`. Chiều thuận lấy mốc kết thúc tiền nhiệm cộng độ trễ lớn nhất. Chiều ngược tính từ điểm cuối toàn mạng. Dự trữ bằng bắt đầu muộn trừ bắt đầu sớm. Báo cáo ghi ES, EF, LS, LF, dự trữ và mọi liên kết găng. `critical_count` đếm công việc có dự trữ bằng 0. Từ chối chu trình và lịch vượt 3.660 ngày dương lịch. Không có hỗ trợ giờ nghỉ giữa ca, đổi múi giờ theo mùa hay tiến độ thực tế xen kẽ.

### 2. Bóc tách, gom BOQ và tính giá

**Đối chiếu cách ghi số trước khi tính tiền.** Trong CSV hoặc ô chữ XLSX, `300.000` và `1.250` chưa đủ để phân biệt hàng nghìn với phần thập phân. Khi không khai cách ghi, lệnh dừng tại ô tương ứng với `TABLE_NUMBER_INVALID` và `AMBIGUOUS_DECIMAL_SEPARATOR`. Nếu đơn giá là ba trăm nghìn đồng, nên ghi `300000`. Ô số XLSX như `12.125` giữ nguyên giá trị đã lưu.

Sau khi xác minh với người lập, có thể dùng [khai báo dấu phân cách](workbench-input.md) cho từng bảng. Ví dụ `{"decimal":",","thousands":"."}` đọc chuỗi `1.250` thành 1250 và chuỗi `12,5` thành 12,5. Không dùng cùng khai báo nếu hai nguồn ghi số khác nhau.

| Nguồn | Nơi khai tùy chọn |
|---|---|
| Bảng trích của `qto_extract` | `number_format` trong tệp `measurement_id` |
| BOQ phẳng của `cost_estimate` | `boq_number_format` trong tệp `policy_id` |
| Đơn giá | `rates_number_format` trong tệp `policy_id` |
| Hệ số | `number_format` trong tệp `norms_id` |

Không khai lại `boq_number_format` khi dùng kết quả JSON `boq-v1` do `qto_map_boq` sinh ra. Dùng trực tiếp `takeoff_id` rồi `boq_id` trong cùng kho để giữ nguyên độ chính xác. Hub ghi dấu chuẩn hóa của `takeoff-v1` và `boq-v1` trong kho theo mã và SHA-256 của từng tệp. Bản xuất rồi nhập lại mất dấu này, kể cả khi giữ nguyên nội dung.

<a id="migrate-quantity"></a>
#### Chuyển bảng khối lượng từ kho cũ sang 0.36.0

**Bảng đã có trong kho cũng có thể thiếu dấu chuẩn hóa.** Khi gặp chuỗi như `"12.375"` hoặc `"300.000"`, `qto_map_boq` với `takeoff-v1` và `cost_estimate` với `boq-v1` sẽ dừng với `AMBIGUOUS_DECIMAL_SEPARATOR`. Bản Hub cũ từng tự điền `"number_format":{"decimal":".","thousands":null}`. Chỉ nhìn nội dung JSON không thể phân biệt khai báo tự điền với khai báo giống hệt do người lập xác nhận.

Giữ nguyên tài sản trong kho. Sau khi kiểm tra cách ghi của toàn bộ cột `quantity` với người lập, chọn một trong hai cách sau.

1. **Còn bảng trích nguồn.** Kiểm `number_format` trong quy tắc đo. Chạy lại `qto_extract`, dùng `takeoff_id` mới cho `qto_map_boq`, rồi dùng `boq_id` mới cho `cost_estimate`.
2. **Còn bản JSON đã đối chiếu.** Tạo bản sao, chẳng hạn `python -m servers.local --project demo export ID_BOQ_CU boq_r2.json` với mã cũ và tên tệp chưa có. Trên bản sao, nếu chưa khai dấu thì thêm `quantity_number_format` ở cấp gốc. Nếu có khai báo chấm mặc định cũ thì thay `number_format` bằng `quantity_number_format`. Đăng ký bản sao bằng mã mới với `python -m servers.local --project demo add boq_r2 boq_r2.json`. Dùng mã mới làm `boq_id` cho `cost_estimate`, hoặc làm `takeoff_id` cho `qto_map_boq` nếu bản sao là bảng bóc tách.

| Khai báo sau khi xác minh | Giá trị của `"300.000"` |
|---|---|
| `"quantity_number_format":{"decimal":".","thousands":null}` | 300 |
| `"quantity_number_format":{"decimal":",","thousands":"."}` | 300000 |

Các cách khai `number_format` khác, như dùng dấu phẩy thập phân và dấu chấm ngăn nghìn, vẫn có hiệu lực. Không khai cả hai trường cùng lúc. Số JSON có kiểu số giữ nguyên giá trị.

Trong hai loại bảng trên, `LEADING_ZERO_QUANTITY` báo số 0 dư ở đầu chuỗi như `"01.250"`, `"012.500"` hoặc `"0300.000"`. Kiểm lại trị số và đơn vị trước khi ghi vào bản mới. Nếu nguồn xác nhận ba trăm nghìn, ghi `300000`. Nếu nguồn xác nhận ba trăm, ghi `300`. Với khai báo chấm thập phân, `"0.250"` và `"1234.560"` vẫn hợp lệ.

#### Đối chiếu nguồn và tính giá

Nếu bảng đơn giá chưa khai cách ghi số, nhập giá VND bằng số nguyên liền chữ số. Bảng tiến độ và khảo sát liên kết bằng `table_id` nhận `number_format` trong hồ sơ trỏ đến bảng. Bảng kết cấu CSI nhận trường này trong ánh xạ `mapping_id`. Với các bảng tiến độ và khảo sát ghi trực tiếp trong `rows` của JSON, chuỗi khối lượng và tọa độ XYZ có ba chữ số sau dấu chấm cũng cần khai dấu.

1. `qto_extract` lấy số lượng đã đo sẵn từ [bảng trích xuất](../templates/boq.csv), chưa đo hình học trực tiếp. Chọn đúng `source_id` trong [phạm vi](../examples/tables/scope.json) và đối chiếu tên phép đo với đơn vị trong [quy tắc đo](../examples/tables/measurement.json). Khóa chống đếm trùng gồm nguồn, phần tử và phép đo. Thiếu giá trị hoặc sai đơn vị được giữ lại trong số mục chưa giải quyết.
2. `qto_map_boq` dùng [bảng ánh xạ](../examples/tables/mapping.csv) để tìm đúng một dòng cho từng cặp phép đo và đơn vị. Gom theo mã BOQ, WBS, mã giá và đơn vị. Mỗi đóng góp vẫn có thể truy lại phần tử nguồn. `unmapped` bao gồm cả phần chưa giải quyết ở bước trước.
3. `cost_estimate` nhận BOQ đã ánh xạ hoặc bảng BOQ phẳng đủ tám cột như mẫu. Chọn [đơn giá](../templates/rates.csv) đúng mã, đơn vị, vùng, tiền tệ và ngày gần nhất không sau ngày chốt. Nhân khối lượng gộp với giá và [hệ số định mức](../examples/tables/norms.json). Dùng số thập phân và làm tròn từng nhóm theo [chính sách](../examples/tables/policy.json) với `ROUND_HALF_UP`. Không tự cộng thuế, dự phòng hoặc chi phí gián tiếp.
4. Nếu còn dòng chưa ánh xạ, thiếu hệ số, thiếu giá hay trùng giá cùng ngày được chọn, kết quả có `total: null`. `unpriced` cộng số đóng góp chưa ánh xạ và số nhóm chưa tính được giá. Bổ sung dữ liệu trước khi chạy hai bước cuối.
5. `cost_sensitivity` dùng `material_id` làm mã `rate_code` để thay đổi toàn bộ đơn giá đúng mã, giữ khối lượng và cách làm tròn. Kịch bản mới độc lập với bản gốc. Chưa tách riêng thành phần vật liệu của đơn giá tổng hợp.
6. `cost_report` xuất CSV UTF-8 có BOM theo [thứ tự cột](../examples/tables/cost-columns.json). Mỗi dòng là một nhóm BOQ đã tính giá. Lấy tổng từ báo cáo và dữ liệu CSV qua `artifact_id`. Đọc mã WBS dưới dạng văn bản để giữ số 0 đầu.

Khi đọc lại dự toán, `cost_sensitivity` và `cost_report` kiểm dấu do Hub lưu cùng kết quả trong kho. Dự toán xuất rồi nhập lại, bản sửa tay và bản từ kho cũ có thể thiếu dấu này. Khi đó các chuỗi `quantity`, `price`, `factor`, `amount` và `total` được kiểm lại trước khi tính. Với giá trị ba chữ số lẻ đã xác minh như `"12.125"`, khai `"number_format":{"decimal":".","thousands":null}` ở cấp gốc tệp `estimate-v1` hoặc chạy lại từ nguồn đã kiểm. Khai báo dùng chung cho mọi trường số trong dự toán. Lệnh vẫn đối chiếu thành tiền và tổng cộng.

Lỗi hệ số ghi rõ khóa, chẳng hạn `factors.R01`. Hãy đối chiếu nguồn trước khi đổi `"1.050"` thành `"1.05"` hoặc `"1050"`. Nếu giá VND chưa khai cách ghi và ô số có phần lẻ, `FRACTIONAL_INTEGER` yêu cầu kiểm lại trị số, không tự làm tròn.

### 3. Kiểm tra bản vẽ và bàn giao

- `docs_build_register` nhận [danh mục](../examples/tables/sheets.csv) và ánh xạ cột như trên. Đếm mã tờ bị lặp một lần cho mỗi mã, không phân biệt hoa thường. Nếu có nhiều revision, ghi `revision_conflict` và giữ tất cả các dòng.
- `docs_preflight` kiểm tra mã, tên, revision, [khung tên](../examples/tables/checklist.json), tình trạng viewport nằm trong vùng in (`yes` hoặc `no`) và số tag thiếu do nguồn khai báo. Thiếu chứng cứ được ghi `skipped`. Công cụ chưa đọc hình học bản vẽ. Các lỗi của một tờ được nhóm theo mức, lỗi trùng mã tính riêng. Chưa có căn cứ phát hành chỉ vì số lỗi chặn bằng 0.
- `cde_check_delivery` kiểm tra [danh sách tệp](../examples/tables/delivery.csv) so với [quy tắc dự án mẫu](../examples/tables/bep.json) và [ma trận trách nhiệm](../examples/tables/matrix.csv). Tên có dạng `tiền_tố-bộ_môn-mã.đuôi`, duy nhất trong lô. Kiểm tra revision, cặp trạng thái và mục đích sử dụng, bên được giao theo bộ môn và mức nhu cầu thông tin (LOIN). `violations` và `unassigned` có thể trùng dòng. Quy tắc ví dụ không chứng minh tuân thủ tiêu chuẩn.

## Giới hạn tệp

CSV dùng UTF-8, dấu phẩy phân cột, mặc định dấu chấm thập phân và một dòng tiêu đề duy nhất. XLSX cần `openpyxl` và `defusedxml`, một trang tính hiện, mã có số 0 đầu lưu dạng văn bản. Chỉ nhập dữ liệu thuần. Bộ đọc từ chối ô công thức, chuỗi bắt đầu bằng `=`, `+`, `-`, `@`, ký tự điều khiển, hàng/cột ẩn, ô gộp, tên đã định nghĩa, liên kết ngoài và gói có thành phần nhị phân.

Giới hạn mỗi bảng là 8 MiB, 32 cột, 10.000 dòng dữ liệu và 512 ký tự mỗi ô. Mã và tiêu đề tối đa 128 ký tự. Kiểm tra trước phát hành giới hạn 5.000 tờ mỗi lượt. XLSX tối đa 128 thành phần, 24 MiB sau giải nén và 600.000 nút XML. Dùng bản trích xuất sạch cho từng phạm vi và đối soát ranh giới các lô trước khi tổng hợp.
