# Đối chiếu 4D/5D cho tường có cửa đi và lỗ mở

Ngày 18/12/2026, nhóm thử trên Revit 2024.3 qua RevitBridge 2.5.2 trong tài liệu thử riêng. [Mở sơ đồ và ba quy tắc trừ lỗ mở](../index.html#lot). Bản ghi có hai tường, một cửa đi và ba lỗ mở chữ nhật. Chọn cách trừ để thay đổi số liệu BOQ và tệp mẫu tải xuống.

## 1. Nhận lô

Nói “Tôi là QS, đối chiếu công tác xây tường có cửa và lỗ mở 4D/5D từ bản trích Revit”. Nếu cần đọc mô hình, nói rõ “trên Revit đang mở”. Xác nhận lô, tài liệu, lần sửa, ngày chốt, quy tắc trừ lỗ và nguồn giá. Ưu tiên RevitBridge để đọc sau khi ghim đúng phiên. Không thay đổi phần tử của dự án để tạo dữ liệu kiểm tra.

Trong bài thử, lịch chốt ngày 30/07/2026, phiếu QA/QC, mã liên kết và đơn giá là giả định. Dữ liệu thực đọc từ Revit gồm số đo và mã của các phần tử thử. Kích thước của hai tường giữ theo [lần thử tường không có lỗ mở](revit-lot.md), nhưng ID lần này khác vì các phần tử trước đã được hoàn tác.

## 2. Đo kích thước và vị trí các ô cửa, lỗ mở

| Tường | ID phần tử chèn | Loại | Rộng × cao (mm) | X, Y (mm) | Diện tích (m²) |
|---|---|---|---|---|---:|
| 301591 | 301593 | Cửa đi | 864 × 2.134 | 1.168, 0 | 1,843776 |
| 301591 | 301594 | Lỗ mở | 500 × 500 | 3.600, 1.200 | 0,25 |
| 301592 | 301595 | Lỗ mở | 1.200 × 1.000 | 600, 900 | 1,20 |
| 301592 | 301596 | Lỗ mở | 400 × 400 | 2.900, 1.400 | 0,16 |

X tính dọc trục tường từ đầu trục. Y là khoảng cách theo phương đứng từ chân tường đến đáy lỗ mở. Đối chiếu ID tường chủ với danh sách FindInserts. Trên hai mặt đứng thử, đo ô cửa theo phần khuyết trên đường bao ngoài ở chân tường, kiểm tâm cửa tại X = 1.600 mm. Đối chiếu ba đường bao kín bên trong với BoundaryRect của từng lỗ. Không lấy hộp giới hạn của toàn bộ khuôn cửa hoặc kích thước danh nghĩa của cánh để đo lỗ mở.

Trình đọc của ví dụ `examples/lots/read_openings.py` chỉ xử lý hình học mặt đứng trong bài thử. Công cụ Hub nhận bản trích chuẩn hóa cho lô khác. Chỉ dùng khi đã xác nhận tường thẳng đứng, trục ngang ở chân tường và các lỗ mở hình chữ nhật xuyên hết chiều dày tường, kích thước và vị trí theo mm nguyên. Chuyển người kiểm nếu có lỗ nghiêng, ô bất quy tắc, tường cong, phần giao phức tạp hoặc thiếu dữ liệu gốc.

## 3. Phân biệt khối lượng theo hình học và khối lượng tính theo BOQ

Khối lượng theo hình học được tính sau khi trừ toàn bộ ô cửa và lỗ mở. Tường 301591 còn 13,506224 m² và 1,870612024 m³. Tường 301592 còn 12,08 m² và 2,416 m³. Hub kiểm lại các giá trị này với Area và Volume lấy từ Revit, sai lệch tối đa 0,000001 theo từng đơn vị. Ngưỡng sai lệch này chỉ dùng để đối chiếu số đo giữa các nguồn dữ liệu.

Bảng dưới dùng 250.000 đ/m² cho vách 301591 và 1.500.000 đ/m³ cho tường 301592. So diện tích của **từng ô cửa hoặc lỗ mở** với ngưỡng trừ lỗ. Lấy quy tắc từ hợp đồng và hướng dẫn đo của dự án. Mốc 0,25 m² là ví dụ.

| Quy tắc | Vách (m²) | Tường (m³) | Tạm tính |
|---|---:|---:|---:|
| `above` lớn hơn 0,25 m² | 13,756224 | 2,448 | 7.111.056 đ |
| `at_least` từ 0,25 m² | 13,506224 | 2,448 | 7.048.556 đ |
| `all` trừ mọi ô | 13,506224 | 2,416 | 7.000.556 đ |

Lỗ 301594 đúng ngưỡng, chênh 62.500 đ giữa hai cách đầu. Trừ thêm lỗ 301596 làm giảm 0,032 m³, tương ứng 48.000 đ. Đổi quy tắc giữ nguyên lịch WBS. XAY-02 vẫn trễ hai ngày làm việc. Còn ba việc về chứng từ XN-04, điểm dừng M2 và NCR-08. Không dùng số liệu này để nghiệm thu hoặc thanh toán.

## 4. Chạy qua Hub

Dùng `revit_opening_lot_review` với dữ liệu trong cùng tài liệu và lần sửa. Mở [hướng dẫn lô](wall-lot.md) để chuẩn bị bốn nguồn.

- `snapshots` gồm trục, hộp bao, tầng, Type và kích thước đối chiếu độc lập của từng tường.
- `hosts` ghi từng `wall_id`, danh sách `door_ids` và `opening_ids` kiểm từ tường chủ. Dùng mảng rỗng nếu một loại không xuất hiện.
- `inserts` có `host_id`, `insert_id`, `kind` (door hoặc opening), `width_mm`, `height_mm`, `x_mm`, `y_mm`. Mỗi insert xuất hiện đúng một lần.
- `measurements` có số ô cửa và lỗ mở trên từng tường và số đo Area, Volume gốc dạng chuỗi thập phân. `bindings` giữ mã WBS, công việc và BOQ đã đọc lại.
- `lot` chứa số đo QS độc lập, vị trí từng ô, quy tắc trừ, đơn giá, lịch, QA và bảng nguồn. Mỗi tường một dòng, count bằng 1. Không điền ngược dữ liệu kiểm tra từ kết quả mong đợi.

Phạm vi tối đa 64 tường, 256 ô, 256 KiB cho một lần gọi. Kiểm `reconciliation` để so `physical_m2`, `physical_m3` với `boq_m2`, `boq_m3`. Trường `quantities` thể hiện số lượng theo quy tắc BOQ. Chi phí tạm tính chỉ gồm các dòng đã có đơn giá. Tệp Excel tải từ trang có sáu trang tính, gồm danh mục ô cửa, lỗ mở và bảng chênh lệch khối lượng.

Sau khi cài theo [README](../README.md), có thể thử lại ngoại tuyến mà không mở Revit.

```powershell
python -m examples.lots.opening_trial
python -m servers.local --root .test-opening --project demo --mode read_only call revit_opening_lot_review "@lot-openings-above-input.json"
```

Lệnh thứ hai dùng đầu vào tải từ trang. Để tạo lại các tệp Excel mẫu, chạy `python -m examples.lots.opening_trial --build` khi có openpyxl rồi `python -m servers.guide`.

## 5. Kiểm tra hoàn tác

Phiên điều phối gọi `revit_send_code_to_revit` trong mô hình thử, dựng hai tường, kích hoạt Type cửa tạm thời, đặt cửa và ba lỗ, tái tạo mô hình và đọc hình học trước khi RollBack. Gateway ghi execution completed và outcome unknown cho mã động. Sau giao dịch, `revit_get_element_details` trả về 0/6 phần tử. Một lượt đọc Revit API riêng xác nhận không còn tường, cửa hay lỗ, Type cửa trở lại trạng thái ban đầu, tài liệu chưa sửa. Không lưu mô hình. Các ID ở trên chỉ có ý nghĩa trong bản ghi thử nghiệm.
