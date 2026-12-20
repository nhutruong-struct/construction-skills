# Đối chiếu dòng nguồn của hồ sơ hiện trường

Áp dụng cho các gói [giao ca](shift-inputs.md) và [tổ nghề, kho](trade-shift-inputs.md). Dùng bản trích được phép đọc trong cùng kho dự án. Các lệnh chỉ lập kết quả đối chiếu. Người phụ trách vẫn kiểm tra hồ sơ gốc, phạm vi và thẩm quyền.

## Gửi phiếu và bảng làm việc

1. Đăng ký phiếu làm một tài sản riêng, lấy mã và SHA-256 của chính tệp đã lưu. Giữ nguyên số hiệu, lần sửa, mã dự án, phạm vi, ngày, ca và dòng gốc.
2. Trong gói làm việc, khai một bản hiện hành cho từng `source` trong `sources`. Các trường là `source`, `revision`, `asset_id`, `digest`. Đặt thêm `require_rows: true` cho nguồn bắt buộc phải kiểm đến từng dòng. Đối số gọi lệnh vẫn là `{"source_id":"ma-goi-lam-viec"}`.
3. Với phiếu JSON đã tách dòng, dùng `document` hoặc `ref` để ghi số hiệu. Mỗi phần tử `rows` ghi tên bảng tại `table` và nguyên dòng tại `record`. Ví dụ dưới đây là một phiếu giả định của `site_output_reconcile`. Gói làm việc cũng khai `project` là `DEMO-CS`.

```json
{
  "project": "DEMO-CS",
  "document": "CREW",
  "revision": "R01",
  "scope": "T04-B",
  "work_day": "2026-07-24",
  "shift": "S1",
  "rows": [{
    "table": "work",
    "record": {
      "row_id": "WK-B4", "source": "CREW", "revision": "R01",
      "task_id": "WALL-T04", "wbs": null, "TaskUID": null,
      "area": "T04-B", "crew_id": "TO-A", "scope_ids": ["B4-WALL-01"],
      "unit": "m2", "planned": null, "reported": 32, "rework": 4,
      "includes_rework": true, "recipient": "Kỹ sư thi công"
    }
  }]
}
```

Khi có `rows`, tệp phải nêu số hiệu, `revision`, `scope`, `work_day` và `shift`. Khi có `project` trên tệp, mã này phải khớp gói làm việc. Với các mẫu cũ thiếu mã dự án trên phiếu, kiểm được nguồn trong kho hiện hành và ghi `project_checked: false`. Hãy bổ sung mã dự án cho cả hai bên khi cần chứng minh cùng dự án.

Số 32 và 32.0 bằng nhau. Mã văn bản giữ nguyên cả số 0 đầu. Ở trường `unit` của phiếu gốc, m² và m³ khớp lần lượt với `m2` và `m3` trong bảng nhập. Lệnh không đổi độ lớn, không suy ra thể tích từ số chuyến. Bảng nhập dùng đúng bộ mã đơn vị của từng nghề. Cùng bảng và mã dòng mà hai giá trị nguồn khác nhau thì giữ chờ dòng đó. Nhập lại cùng dòng phiếu không tăng sản lượng. Nếu thay mã dòng nhập và mất dòng gốc, lệnh không nhận một dòng giống số liệu làm căn cứ thay thế.

## Đọc kết quả và xử lý sai lệch

Mở `result_id`, đọc `rows` cùng `data.source_checks`. Mảng `sources` chỉ liệt kê những nguồn đã dùng. Từng nguồn có mã tệp, lần sửa, mức đối chiếu `level` và `project_checked`. Xem SHA-256 thực tế của các tệp đã đọc tại `trace.sources`.

| Mức | Phần đã kiểm |
|---|---|
| `row` | Có bảng nguồn để so từng dòng được sử dụng. Xem thêm `conflicts` để biết dòng bị loại. |
| `metadata` | Khớp dấu tệp, số hiệu và lần sửa, chưa đối chiếu nội dung từng dòng. |
| `file` | Chỉ kiểm được dấu tệp. |
| `embedded` | Chỉ có bản trích trong gói. Cả mã tệp và dấu đều là `null`. |
| `unverified` | Nguồn thiếu, không khớp hoặc chưa đủ mức kiểm đã yêu cầu. |

Ở ba mức `metadata`, `file`, `embedded`, đọc trường `limit`. Số trên bảng làm việc vẫn dùng được để lập nháp nếu nguồn không yêu cầu `require_rows`. Số `matched_rows` chỉ đếm các khóa dòng đã đối chiếu thành công. Phép kiểm này không xác nhận đã trích toàn bộ sổ hoặc hiểu nội dung ảnh, PDF hay tệp bảng chưa tách dòng.

Khi `conflicts` có phần tử, xem `table`, `row_id`, `source`, `revision`, `issued_revision`, `asset_id` và `error`. Mỗi phần tử của `differences` có tên trường `field`, giá trị trên phiếu `issued` và giá trị nhập `working`. Trường hợp `missing_row` cần kiểm lại tên bảng và khóa. Với `row_mismatch` hoặc `ambiguous_row`, trả đúng dòng cho bên lập. Với `digest_mismatch`, `project_mismatch`, `revision_mismatch` hoặc `ambiguous_source`, xác minh lại tệp đang dùng. Với `missing_rows`, xin bảng dòng theo cấu trúc trên.

| Ca | Kết quả đối chiếu và nơi nhận |
|---|---|
| E01 · WK-B4 | Phiếu ghi 32 m² gồm 4 m² sửa, bình thường cho 28 m² mới. Bảng làm việc ghi 132 m² thì để trống lượng mới của dòng này. Vẫn giữ 8 giờ công độc lập. Đội trưởng và kỹ sư kiểm lại phiếu. |
| E02 · CV-18 | Phiếu có 18 chuyến, bảng ghi 118. Giữ chờ dòng chuyến. Giờ làm, chờ, bảo trì vẫn là 5, 2, 1. Nếu còn CV-20 có 2 chuyến, phần đã đối chiếu nằm ở `data.ticket_totals.trip`, tổng `summary.trips` vẫn trống. Chuyển điều phối cơ giới. |
| E03 · BO-11 | Sổ tính 8 + 32 − 30 − 2 = 8 thanh. Phiếu đếm 7 nhưng bảng ghi 8. Dòng kết quả giữ `issued_count=7`, `issued_difference=-1`. Để trống `count`, `difference` đến khi thủ kho và đội trưởng có phiếu đếm lại. |
| E04 · T01 | Phiếu đo LOT-9 không dùng cho LOT-1. Xem `excluded_sources` kèm lý do và dòng `SHIFT_QA_EXCLUDED_MEASUREMENT`. Nếu hồ sơ LOT-1 độc lập đã đủ thì giữ kết quả đó. Chuyển phần thiếu đến QA/QC và giám sát. |

Để yêu cầu phép đo trong ca QA/QC, ghi `"required_measurement": true` hoặc khai `"measurement_unit": "MPa"` trên dòng `cases` và bản gốc tương ứng. Khi đó cần chứng cứ `kind: "measurement"` cùng lô, vòng, lần sửa và đơn vị theo yêu cầu. Nếu chỉ có LOT-9 thì T01 chờ. Bổ sung phiếu LOT-1 ghi 29,8 MPa để đối chiếu lại. Đây là kiểm hồ sơ, không tự xác lập ngưỡng hoặc kết luận chất lượng.

## Giữ lịch sử khi có phiếu thay thế

Giữ tài sản cũ. Ghi phiếu mới với mã tài sản và lần sửa mới. Thêm đối tượng `supersedes` ở đầu phiếu mới, bên cạnh `rows`, gồm `asset_id`, `revision`, `digest` của phiếu cũ và `reason` nêu lý do. Ví dụ phiếu BO-11 R02 dẫn về R01 và ghi lý do “Đếm lại BO-11 có xác nhận của thủ kho”. Cập nhật bản hiện hành trong `sources` bằng dấu của phiếu mới cùng các dòng nhập đã sửa. Hai bản không cùng đứng tên bản hiện hành.

Lệnh đọc lại các phiếu trong chuỗi, tối đa 32 bản kể cả bản hiện hành. Bản cũ phải có bảng dòng cùng tài liệu, phạm vi và ca. Mã tệp, lần sửa không được lặp trong chuỗi. Thiếu lý do, sai dấu hoặc gặp vòng lặp thì giữ chờ. Đối chiếu `data.source_checks.history` và `trace.sources` để mở lại từng bản. Lệnh không sửa tệp và không tự suy ra lịch sử nếu không có liên kết thay thế.

## Kiểm lại ngoại tuyến

```powershell
& .\.venv\Scripts\python.exe -B -m unittest tests.test_evidence_field tests.test_shift_reviews tests.test_trade_shift_reviews tests.test_links_field tests.test_links_business tests.test_controls_management
```

[Ca kiểm theo dòng](../tests/test_evidence_field.py) dùng bản sao trong bộ nhớ của [bộ hồ sơ nghiệp vụ](../examples/workbench/proof.py). Các ví dụ là dữ liệu giả định.
