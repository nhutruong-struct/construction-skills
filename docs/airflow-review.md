# R28 · Đối chiếu phiếu đo gió tại từng đầu cuối

Chuyển cho chủ trì thông gió và QA/QC cơ điện danh sách điểm vượt dung sai hoặc thiếu căn cứ. Mẫu chỉ kiểm dữ liệu trích xuất, không đo trực tiếp, hiệu chỉnh thiết bị, xác nhận chạy thử hay ký nghiệm thu.

## Chạy lại bộ thử

Từ thư mục repo dùng Python của dự án.

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py -B -m unittest tests.test_airflow_review
& $py -B -c "from examples.workbench.airflow_review import run; print(run('invalid')['airflow']['summary'])"
& $py -B -c "from examples.workbench.airflow_review import run; print(run(offset=True)['airflow']['data']['branches'])"
```

[Ví dụ R28](../examples/workbench/airflow_review.py) gọi `mep_connection_reconcile` trước, trong kho SQLite thử chỉ đọc. `run()` lấy đúng các dòng của kết quả vừa lưu, gắn mã kết quả và SHA-256, lập lại dấu của bảng `connections`, gọi tiếp `mep_airflow_reconcile` và đối chiếu mã nguồn của cả hai lượt. Kho thử nằm trong bộ nhớ và đóng sau khi trả tài liệu. Các mã kết quả chỉ dùng đối chiếu trong lần chạy đó.

[Hàm kiểm R28](../servers/airflow_review.py) nhận gói `review-r28-v1` theo vai trò `vn-mep-engineer`, đối số Hub là `source_id`. Khi nhận gói độc lập, Hub kiểm các bảng có quyền, dấu nội dung, dự án, phạm vi, lần sửa và vị trí dòng. Riêng bảng đầu nối là bản trích. Bộ kiểm so các trường trên bản trích, không tự mở lại hồ sơ gốc, mô hình hoặc kho khác để xác thực mã kết quả do người nộp khai.

## Bốn bảng của gói

Mỗi dòng có `id` dạng chữ duy nhất trong bảng. Khóa đo gồm `system, equipment, level, branch, direction, issue, mode, point`. Giữ đúng mã như SA1, EQ-01, L1, B-SA1, supply, B, NORMAL, D01. Chiều gió nhận `supply` hoặc `return`. Mốc `issue` là lần sửa thiết kế của điểm. Phiên bản vỏ gói và từng bảng được quản lý riêng.

| Bảng | Trường cần bổ sung | Đối chiếu |
|---|---|---|
| `design` | Khóa đo, `date, sheet, element, tolerance_id, flow, unit` | Thiết kế từng điểm theo chế độ. Nếu thông số danh định khác lưu lượng chế độ, khai đủ `rated_flow` và `rated_unit` để so đầu nối |
| `readings` | Khóa đo, `design_id, ticket, line, instrument, date, flow, unit` | Một dòng hiện hành cho mỗi dòng thiết kế. Mã phiếu và dòng là cặp duy nhất, kể cả khi dùng lại ở điểm khác |
| `tolerances` | `system, equipment, level, issue, mode, ref, date, confirmed, limit, unit` | Căn cứ dung sai đúng phạm vi, `confirmed` đúng bằng `true`. Trị số là giới hạn tuyệt đối cho mỗi phía |
| `connections` | Dòng `mep_connection` của kết quả đầu nối kèm `id` | Tìm theo `system, equipment, subject, location` với `subject` là điểm, `location` là tầng trong mẫu. Kiểm `parameter=flow`, trạng thái đạt, chiều, tờ, phần tử, căn cứ quy đổi, ba dòng nguồn riêng, ba lần sửa và ba giá trị tương ứng sơ đồ, bảng thiết bị và mô hình |

Ngày dùng dạng YYYY-MM-DD. Ngày đo từ khi có cả thiết kế lẫn dung sai đến ngày rà gói. Chỉ nhận số JSON hữu hạn từ 0 đến 10¹² với đơn vị `L/s` hoặc `m³/h`. Chuyển từ m³/h sang L/s bằng cách nhân 5/18. So sánh dưới dạng phân số trước khi xuất JSON. Ở ngưỡng ±5 L/s, dòng 378 m³/h so với 100 L/s lệch +5 L/s và vẫn nằm trong ngưỡng. Dung sai này chỉ áp dụng cho mẫu.

## Đọc kết quả

- `rows` ghi điểm, số gốc, đơn vị, chênh lệch có dấu `delta_lps` bằng đo trừ thiết kế, ngưỡng, nguồn, người nhận và kết luận. `unknown` cần trả lại căn cứ. `fail` có phép đo so được nhưng vượt ngưỡng.
- `data.branches` tách nhánh theo hệ, thiết bị, tầng, chiều gió, phiên bản và chế độ. Khi thiếu một dòng, tổng nhánh để trống. Cột `subtotal_measured_lps` chỉ cộng các điểm có chứng từ đủ để so, kể cả điểm lệch. Dòng lặp hoặc không có thiết kế tương ứng không được cộng. `data.rechecks` chỉ rõ dòng cần đối chiếu lại.
- `summary.held` đếm các đầu cuối còn thiếu căn cứ. `outside` đếm đầu cuối vượt dung sai. `unlinked` đếm dòng đo hoặc kết quả đầu nối chưa ghép được. Gói thiếu bảng bị chặn bằng `AIRFLOW_TABLES`, trùng mã dòng bằng `AIRFLOW_DUPLICATE_ID` hoặc lỗi trùng của lớp kiểm gói.

| Bản thử | D01 | D02 | Kết quả EQ-01 tầng L1 |
|---|---:|---:|---|
| `run("base")`, tờ M-101 lần A | 95 L/s | 342 m³/h | 190 L/s |
| `run("invalid")`, lần B | Thiếu chế độ | 360 m³/h | Có căn cứ 100 L/s, tổng còn chờ |
| `run("revised")`, lần B | 100 L/s | 360 m³/h | 200 L/s |
| `run(offset=True)`, lần B | 94 L/s | 381,6 m³/h | Tổng 200 L/s, riêng D01 lệch −6 và D02 lệch +6 L/s, cả hai phải kiểm lại |

Tại tầng L2, EQ-02 giữ nguyên tờ M-201 lần A, D03 là 50 L/s trong cả bốn lượt. Bài thử hai chế độ cùng một điểm tách NORMAL và LOW, danh định 100 L/s, chế độ LOW yêu cầu 60 L/s và đo 59 L/s.
