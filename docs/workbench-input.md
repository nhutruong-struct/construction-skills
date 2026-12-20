# Đưa một bảng khác mẫu vào gói đối chiếu

Nếu có nhiều trang tính, một bộ CSV tách tệp hoặc nhiều bảng JSON, xem [nhập theo bản kê](workbench-manifest.md).

[Bộ nhập liệu](../servers/workbench_input.py) đọc một nguồn cục bộ, kiểm cách ghép cột và thay **toàn bộ một bảng** trong bản sao gói JSON. Có thể nhập một dòng viết tay, nhiều dòng JSON, CSV hoặc Excel. Mặc định lệnh chỉ hiện một dòng xem trước và các lỗi. Lệnh không mở Excel, gọi công cụ nghiệp vụ, cập nhật hồ sơ gốc hay gửi thông tin đi.

## Nhập bảng qua hội thoại

Trong Hub cục bộ, dùng `review_table_import` khi đã có quyền đưa bản trích vào hội thoại và kho của dự án. Trường `authorized` là lời khai của bên gọi. Hub không xác minh quyền này. Ngay cả ở chế độ `read_only`, Hub vẫn lưu bản nháp mới vào kho cục bộ, giữ nguyên tệp nguồn. Mỗi lượt tối đa 100 dòng và 128 KiB cho toàn bộ đối số đã mã hóa UTF-8. Tệp lớn hơn hoặc nhiều bảng dùng [bản kê](workbench-manifest.md).

1. Nêu dự án `project`, ngày chốt `as_of` theo YYYY-MM-DD, lần sửa `revision`, tên nhãn `source_name` kết thúc bằng .csv hoặc .json và xác nhận `authorized` đúng với quyền đã được giao. Không gửi đường dẫn.
2. Chọn `tool` và `table` trong bảng dưới. Dán `template_json` là chuỗi JSON hồ sơ `commercial-v1` của cùng dự án và ngày chốt, bảng định nhập để trống `[]`. Dùng bản trích đầy đủ từ hồ sơ được phép. Không để lại giá trị ví dụ trong hồ sơ công trình.
3. Dán chuỗi CSV có tiêu đề hoặc mảng JSON vào `data`. Ghép từng cột bằng `columns` gồm `source`, `target`, `type`, `nullable`. Mỗi quy tắc `units` nêu tên cột đơn vị nguồn `column`, các trường số đích `fields`, `from`, `to` và `rule`. Khối lượng dùng `decimal` hoặc `integer`. Tiền dùng `integer` và `identity` từ VND sang VND. Giữ nguyên đơn vị cơ sở báo giá.
4. Kiểm lại số dòng, lần sửa, mã băm nguồn, bảng ghép và bản nháp. Dán lại đúng cùng bộ đối số sẽ nhận cùng `source_id`. Đổi nhãn nguồn, lần sửa hoặc cách ghép sẽ tạo biên nhận riêng. Mỗi kho dự án có 256 suất cho bản dán đang xử lý. Khi chạm trần, [giải phóng một suất](#release-draft) hoặc dùng [bản kê ngoại tuyến](workbench-manifest.md). Chuyển `source_id` nhận được cho lệnh đối chiếu đã chọn. Bảng nhập hợp lệ vẫn có thể thiếu chứng cứ nghiệp vụ.

| Lệnh đối chiếu | Bảng có thể nhập từng lượt |
|---|---|
| `qs_period_review` | `records` |
| `procurement_delivery_review` | `stock`, `deliveries`, `quotes` |
| `contract_period_review` | `events`, `adjustments`, `receipts` |
| `site_advance_review` | `vouchers` |

Ví dụ khi chốt QS, đề nghị trợ lý ghép “Khối lượng” với `quantity`, “Đơn vị” với `unit`, giữ nguyên m3 và đối chiếu với hai mốc lũy kế. [Ca thử qua MCP](../tests/test_hub.py) có 20 biên bản giả định, mỗi biên bản 0,8 m³, chênh lệch giữa 56 m³ và 40 m³ bằng tổng 16 m³. Nếu sai đơn vị, sửa cột gốc hoặc bảng ghép rồi tạo bản nháp mới.

## Thử nhật ký tuần 30

Dùng [bảng ghép cột](../examples/workbench/column-map.json) và [năm phiếu giả định](../examples/workbench/shift-rows.csv). Các lệnh sau dành cho PowerShell tại thư mục gốc. Dùng tên thư mục và tệp mới cho mỗi lượt.

```powershell
$py = '.\.venv\Scripts\python.exe'
& $py -B -X utf8 -m examples.workbench.trial --case progress_quantity_track --output .qa/nhat-ky-a
$nguon = @('--packet', '.qa/nhat-ky-a/packet.json',
           '--map', 'examples/workbench/column-map.json',
           '--source', 'examples/workbench/shift-rows.csv')
& $py -B -X utf8 -m servers.workbench_input @nguon
```

Kiểm `tool`, `asset`, `path`, dự án, ngày chốt, danh sách cột và đơn vị. Mẫu thay 5 dòng ở `assets["pc-diary"]["rows"]`. Trong `first`, so dòng 2 của CSV với dòng đầu sắp nhập. Mã việc `001` phải còn nguyên. Phiếu T20 có 120 m², làm lại 0 m². Khi `valid` bằng `false`, xem `errors`, sửa trên bản trích được phép hoặc hỏi người lập về dòng còn thiếu. Mã thoát 2 báo lỗi. Chỉ xuất khi người kiểm đã đối chiếu đúng gói, tệp nguồn và phạm vi.

```powershell
& $py -B -X utf8 -m servers.workbench_input @nguon --output .qa/nhat-ky-b.json
```

Hai tệp mới cần được giữ cùng nhau. Nếu một trong hai đã tồn tại, lệnh từ chối ghi.

| Tệp | Dùng để kiểm |
|---|---|
| `nhat-ky-b.json` | Gói mới cho lần đối chiếu tiếp theo. Các bảng khác giữ dữ liệu cũ |
| `nhat-ky-b.json.sources.json` | Cấu hình ghép, tên nguồn, trang tính, lần sửa, ngày chốt, thứ tự cột, đơn vị gốc, phép đổi và giá trị gốc từng dòng. Có SHA-256 của bảng ghép, nguồn, mẫu gói và gói mới |

Sau khi rà **bản mẫu giả định**, chạy riêng bước nghiệp vụ để so kết quả.

```powershell
& $py -B -X utf8 -m examples.workbench.trial --packet .qa/nhat-ky-b.json --output .qa/nhat-ky-b
& $py -B -X utf8 -m unittest tests.test_workbench_input -v
```

Trong `result.json`, bốn ca đầu báo 120 m² mỗi ca. T24 bản B báo 145 m², làm lại 5 m². Sản lượng mới bằng 4 × 120 + 145 − 5 = **620 m²**. So kế hoạch 650 m² còn thiếu 30 m², so nghiệm thu 540 m² còn chờ 80 m². Xem [quy ước chốt tuần](pc-inputs.md) và [bài kiểm](../tests/test_workbench_input.py).

## Chuẩn bị bảng ghép của dự án

Chỉ dùng bản trích đã được phép đọc và sao chép. Để gói, nguồn và tệp chứng cứ trong khu vực lưu hồ sơ được phép, tách khỏi bộ mẫu công khai. Cả dòng xem trước và tệp chứng cứ đều chứa dữ liệu nguồn. Thay toàn bộ các nguồn giả định của gói trước khi đối chiếu công trình. Lệnh này thay đúng một bảng mỗi lần, giữ nguyên các tài sản khác và không tự thêm dữ liệu mẫu để bù dòng thiếu.

1. Sao chép bảng ghép. Giữ `profile` bằng `workbench-input-v1`. Đặt `tool` đúng lệnh đã đăng ký, `asset` đúng mã tài sản được đối số trong `args` tham chiếu trực tiếp. Khai `project`, `as_of` theo ngày chốt. Nếu tài sản có khai hai thông tin đó thì chúng phải khớp.
2. Chọn `path` từ bên trong tài sản. Ví dụ `["rows"]` hoặc `["tables", 0, "rows"]`. Mảng đích phải có sẵn, chứa các đối tượng JSON hoặc đang rỗng. Số thứ tự mảng bắt đầu từ 0. Không dùng biểu thức, đường dẫn tệp hay ký tự đại diện.
3. Khai `source.name` là tên tệp có đuôi, `source.revision` là lần sửa bản trích. Đặt `sheet` bằng tên trang tính của XLSX hoặc `null` với CSV và JSON. Chỉ ghi `authorized: true` khi đã có quyền. Cờ này ghi nhận khai báo của người cung cấp, không tự cấp hay kiểm chứng quyền. Để khóa đúng nội dung đã xem trước, sao chép `source.sha256` gồm 64 ký tự hex thường vào mục `source` trong bảng ghép. Nếu tệp đổi, xem lại và lập lượt mới.
4. Mỗi mục trong `columns` ghép đúng một tên cột `source` vào một khóa `target`, có `type` tường minh. Chỉ cho trống khi đặt `nullable: true`, khi đó ô trống thành `null`. Cột đơn vị phải có giá trị. Không cho tên trùng, kể cả khác chữ hoa thường. Tên cột nguồn cần khớp đủ danh sách. Nếu bảng đích đang có dòng, tập khóa đích phải khớp các khóa của bảng đó.
5. Trong `units`, mỗi cột số đích xuất hiện đúng một lần trong `fields`. Đặt `column` bằng tên cột nguồn có kiểu `unit`. Khi đơn vị đã được xác nhận cố định ở tiêu đề hoặc thuyết minh và không có cột riêng, dùng `column: null` cùng `from`, `to` và `rule` tường minh. Bảng không có cột số dùng `units: []`.

| Kiểu | Điều kiện |
|---|---|
| `text` | Chuỗi tối đa 512 ký tự. Mã như `001` phải lưu dạng văn bản. Ô số Excel chỉ được định dạng hiển thị ba chữ số sẽ bị trả lại |
| `date` | Ngày ISO `YYYY-MM-DD` hoặc ô ngày Excel không kèm giờ khác 00 giờ |
| `integer` | Số nguyên ở nguồn và sau quy đổi. Ghi tiền VND theo đồng, không có dấu tách |
| `decimal` | Số thập phân xuất thành chuỗi chính xác, dùng khi lệnh đích nhận dạng này |
| `number` | Số JSON. Nếu chuyển sang số thực làm thay đổi chữ số khi đọc lại, dùng `decimal` khi lệnh đích cho phép |
| `boolean` | Chỉ nhận `true`, `false` |
| `unit` | Nhãn gốc phải bằng `from`, nhãn sau ghép là `to` |

Số có tối đa 18 chữ số nguyên và 12 chữ số thập phân, không dùng số mũ. Với số dài từ 16 chữ số nguyên, dùng chuỗi nguồn để bảo toàn độ chính xác. Phép đổi giữ nguyên `identity` cần hai đơn vị giống nhau. Các phép còn lại gồm `mm_to_m`, `cm_to_m`, `cm2_to_m2` (cm² → m²), `mm2_to_m2` (mm² → m²), `kg_to_t`, `t_to_kg`. Công cụ không làm tròn. Với cách đo khác, cần người phụ trách xác nhận và chuẩn bị bảng đúng đơn vị.

### Khai dấu phân cách cho số dạng văn bản

Khi dùng các bảng thương mại ở trên, khai khối lượng bằng `decimal` hoặc `integer`, kể cả khi ô nguồn là văn bản. Chẳng hạn, ghép cột “Khối lượng” với `quantity` của `records` bằng kiểu `decimal`, rồi chỉ rõ cột đơn vị. Khai kiểu `text` cho khối lượng sẽ dừng ngay khi xem trước qua CLI, bản kê hoặc bảng dán. Nếu gặp `EXPECTED_TABLE_QUANTITIES_AND_AMOUNTS`, kiểm lại kiểu các cột đích và danh sách trường trong quy tắc đơn vị.

Khi gặp `AMBIGUOUS_DECIMAL_SEPARATOR`, đối chiếu cách ghi với người lập. Đặt `number_format` cạnh `columns` và `units` trong bảng ghép, từng bảng của bản kê hoặc đối số của `review_table_import`. Cùng một khai báo áp dụng cho tất cả cột số của bảng trước khi quy đổi.

| `number_format` | Chuỗi `1.500` | Chuỗi `12,5` | Ô số XLSX hoặc số JSON `12.125` |
|---|---|---|---|
| Không khai | Dừng | Dừng | 12,125 |
| `{"decimal":".","thousands":null}` | 1,5 | Dừng | 12,125 |
| `{"decimal":",","thousands":"."}` | 1500 | 12,5 | 12,125 |

Với `decimal` và `number`, mặc định dùng dấu chấm thập phân và dừng nếu văn bản có đúng ba chữ số sau dấu chấm. Số JSON nằm ngoài dấu nháy và ô số XLSX có giá trị xác định. Luôn kiểm giá trị gốc vì Excel có thể hiển thị khác. Số âm bằng không được ghi thành `0`.

Nếu khai, cần cả hai khóa. Dùng `null` cho `thousands` khi nguồn không tách hàng nghìn. Nếu có, dấu này khác dấu thập phân và mỗi nhóm sau dấu tách phải đủ ba chữ số. Trong CSV, đặt ô chứa dấu phẩy trong nháy kép như `"12,5"`. Dấu phân cột luôn là dấu phẩy. Lỗi `INVALID_NUMBER_GROUPING` yêu cầu kiểm cách phân nhóm trên dòng và cột được nêu.

Trong cột `decimal` hoặc `number`, ô CSV `1.234.567` khi chưa khai dấu sẽ báo `UNDECLARED_NUMBER_GROUPING`. Nếu xác nhận dấu chấm ngăn nghìn, khai `"number_format":{"decimal":",","thousands":"."}` hoặc ghi `1234567`.

Cột `integer` và tiền `*_vnd` mặc định chỉ nhận số nguyên liền chữ số. Nếu chứng từ ghi ba mươi nghìn đồng, nhập `30000`. Chỉ dùng `30.000` nếu đã khai dấu chấm ngăn nghìn. Phần thập phân như `30000.00` vẫn bị từ chối với `INTEGER_SEPARATOR_NOT_ALLOWED`. Chỉ dùng `identity` từ VND sang VND cho cột tiền ở cả lệnh dán, CLI và bản kê.

Nếu ô số XLSX hoặc số JSON có phần lẻ thực sự, chẳng hạn 300000,5 đồng, lệnh trả `FRACTIONAL_INTEGER`. Cần đối chiếu chứng từ trước khi nhập lại. Số dạng mũ như `2e5` trả `EXPECTED_PLAIN_DECIMAL`, hãy ghi `200000` nếu đúng với nguồn. Thông báo lỗi tính phần tử JSON đầu tiên là dòng 1, còn bảng CSV và XLSX có dòng tiêu đề nên dữ liệu bắt đầu từ dòng 2.

## Nhập tay một dòng

Lưu một đối tượng như dưới đây vào tệp JSON UTF-8, sau đó đổi tên nguồn trong bảng ghép và trong `--source`. Dùng mảng các đối tượng cùng cột nếu có nhiều dòng. Một dòng sẽ thay cả mảng nên cần đưa đủ các ca khi tổng hợp tuần.

```json
{
  "Mã việc": "001", "Mã BOQ": "W01", "Khu": "B", "Đơn vị": "m²",
  "Ngày": "2026-07-24", "Ca": "S1", "Số phiếu": "T24", "Lần sửa": "B",
  "Kiểu ghi": "delta", "Tổ báo": 145, "Làm lại": 5
}
```

## Giới hạn và cách trả lại lỗi

- Chỉ nhập tệp cục bộ thông thường. Dùng CSV UTF-8 phân cách dấu phẩy hoặc XLSX một trang hiện với hàng đầu là tiêu đề. Xuất bảng giá trị riêng nếu có công thức, liên kết ngoài, macro, ô gộp, hàng hoặc cột ẩn. Thiếu bộ đọc XLSX thì dùng JSON hoặc CSV đã được phép xuất.
- Bảng ghép tối đa 128 KiB, tệp nguồn 8 MiB, 32 cột, 3.000 dòng dữ liệu. Mỗi gói JSON và tệp chứng cứ tối đa 32 MiB. Từng lệnh nghiệp vụ có thể giới hạn chặt hơn. Bộ nhập không xác nhận nghiệp vụ, chưa kiểm phép cộng trùng giữa chứng từ, không thay kiểm tra của người nhận.
- Xem tối đa 20 lỗi trong `errors`. Với `SOURCE_UNIT_MISMATCH`, so cột gốc với `from`. Với `TARGET_COLUMN_MISMATCH`, rà các khóa đích trước khi thay mảng. Với `SOURCE_CHANGED`, đối chiếu lần sửa và mã SHA-256. Với lỗi ô, xem `row`, `column`, `target`. Dòng dữ liệu bắt đầu từ 2 với CSV/XLSX hoặc 1 với JSON. Trong tệp chứng cứ, `target_index` bắt đầu từ 0.

<a id="release-draft"></a>
## Giải phóng hạn mức bản dán

Chế độ đọc và chế độ lập kế hoạch dùng chung hồ sơ trong một kho dự án. Khi đã đối chiếu xong một bảng, người quản lý kho có thể giải phóng riêng suất đó. Dùng lệnh cục bộ trên đúng kho và dự án. Đối chiếu `source_id` và `sha256` của bản nháp với biên nhận, phân biệt với `source_sha256` của dữ liệu đầu vào và `mapping_sha256` của cách ghép cột.

```powershell
& $py -B -m servers.local --root $kho --project $duAn list-drafts
& $py -B -m servers.local --root $kho --project $duAn release-draft $sourceId --sha256 $sha256
```

Gán các biến PowerShell theo môi trường và biên nhận trước khi chạy. Kiểm `released=true` rồi chạy lại `list-drafts`. Bản đã giải phóng vẫn đọc được theo mã cũ để kiểm tra về sau. Dán lại nguyên yêu cầu vẫn nhận cùng mã và không tốn thêm suất. Dung lượng tệp kho không giảm. Hub không tự giải phóng, không cung cấp thao tác này cho máy khách MCP.
