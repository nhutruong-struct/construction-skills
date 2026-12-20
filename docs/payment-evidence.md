# R15 và R16 · Kiểm mốc nhận hồ sơ và phân bổ hóa đơn

[Mẫu ngoại tuyến](../examples/workbench/payment_evidence.py) · [Bài kiểm](../tests/test_payment_evidence.py) · [Hồ sơ hợp đồng](roles-management-plan.md#audit-15) · [Kế toán công trường](roles-management-plan.md#audit-16)

Mỗi lệnh nhận `source_id` là mã bản kê từng nguồn được phép đọc trong dự án. Ghi dự án, phạm vi, lần sửa và ngày chốt `as_of`. Ngày theo dạng `YYYY-MM-DD`. Từng bảng có mã tài sản riêng và từng dòng có `id` duy nhất trong bảng. Giữ cả mã chứng từ nghiệp vụ và mã dòng để truy lại khi nạp thêm một bản sao.

## R15 · Đo khoảng thời gian từ ngày nhận

Gọi `contract_event_trace` với hồ sơ `review-r15-v1`. Đọc `data.timeline` theo `event_id`. Dùng `links` trên dòng kết quả để quay về chỉ thị, biên nhận, nhật ký, thông báo, phản hồi và lịch.

| Bảng | Căn cứ |
|---|---|
| `events` | Mã sự kiện, hợp đồng, chỉ thị, lần phát hành, trang, ngày phát hành, ngày ghi sổ và mã quy tắc |
| `receipts` | Một chứng cứ nhận đã xác nhận, kênh nhận, ngày nhận và ngày ghi sổ riêng |
| `diary` | Ngày, mã công việc, lần sửa tiến độ và vị trí nguồn |
| `notices`, `responses` | Mã thông báo, lần sửa, trang, nguồn, ngày gửi, ngày phản hồi và ngày ghi sổ phản hồi |
| `rules`, `calendar` | Quy ước do người quản lý hợp đồng cấp, mã và lần sửa lịch, từng ngày cùng cờ làm việc đã xác nhận |

Tất cả chứng từ cùng sự kiện phải khớp hợp đồng, chỉ thị và lần phát hành. EV-01 phát hành 01/07, nhận 02/07, ghi sổ chỉ thị 04/07 và phản hồi 05/07/2026. Theo quy ước mẫu `calendar_days`, chênh lệch là 3 ngày. Nếu biên nhận được ghi sổ ngày 06/07, sau khi nhận đủ chứng cứ thì khoảng thời gian vẫn là 3 ngày. Với `working_days`, chỉ đếm ngày được đánh dấu làm việc sau ngày nhận đến hết ngày phản hồi.

Thiếu biên nhận EV-01 thì `elapsed_days` trống, vẫn tính được EV-02 và EV-03. Khi có nhiều chứng cứ nhận qua các kênh, chuyển trưởng hợp đồng chọn căn cứ đã xác minh. Điều phối và kỹ sư tiến độ đối chiếu riêng ảnh hưởng đến lịch. Số ngày này không xác định thời hạn pháp lý, quyền bồi hoàn hoặc giá trị được duyệt.

## R16 · Phân bổ hóa đơn cho từng phiếu nhập

Gọi `material_invoice_reconcile` với hồ sơ `review-r16-v1`. Ghép theo `order_id`, `line_id`, `order_issue`, `item`, `spec`, `unit` và `store`. Tiền mẫu là số nguyên đồng, `currency=VND`, giá tính trên một đơn vị đã khai. Không gộp số mét ống với số van.

- `orders` ghi đơn mua, số lượng và đơn giá. `receipts` ghi lần giao, phiếu nhập, dòng, lần sửa và ngày thực nhận. `returns` dẫn đúng phiếu và dòng đã nhận. Không trả vượt số lượng có trên phiếu.
- `invoices` có mã hóa đơn, dòng, lần sửa, số lượng, đơn giá và số tiền. `adjustments` dẫn về hóa đơn đó. Ghi số dương và dùng `credit` để giảm hoặc `debit` để tăng. Phiếu trả hàng không tự thay số tiền hóa đơn.
- `allocations` là bảng phân bổ hiện hành, một dòng cho mỗi cặp dòng phiếu nhập và dòng hóa đơn. Ghi mã, lần sửa hai đầu, ngày xác nhận và lượng ghép. Có thể dùng một phiếu cho nhiều hóa đơn hoặc một hóa đơn cho nhiều phiếu. Kiểm giới hạn cả hai đầu sau điều chỉnh.
- `payments` ghi chứng từ chi, dòng, ngày, mã đơn, dòng hóa đơn, lần sửa và số tiền đã có bằng chứng. Không có chứng từ thì `paid_vnd` để trống. Dùng `data.payments` khi cần đối chiếu độc lập với người nhận.

PO-03/L01 mua PIPE-A DN100 tại K1. GR-01 nhận 60 m đợt D1 ngày 12/07, GR-02 nhận 40 m đợt D2 ngày 14/07. Đơn giá 380.000 đồng/m. Dòng L02 dùng đơn vị riêng và vẫn được kiểm khi L01 có vướng mắc.

| Tình huống | Nhập sau trả, m | Hóa đơn, m | Nhập trừ hóa đơn, m | Tiền hóa đơn, đồng | PAY-01, đồng |
|---|---:|---:|---:|---:|---:|
| Hóa đơn gộp | 100 | 90 | +10 | 34.200.000 | 20.000.000 |
| Trả cả GR-02 | 60 | 90 | −30 | 34.200.000 | 20.000.000 |
| Có CR-01 giảm 30 m và phân bổ lại | 60 | 60 | 0 | 22.800.000 | 20.000.000 |

Kiểm riêng tiền đã chi cho từng dòng hóa đơn sau khi trừ chứng từ điều chỉnh giảm. Nếu một dòng đã chi vượt dù tổng đơn còn đủ, mở `payment_overages` để tìm mã hóa đơn, dòng và lần sửa. Giữ số đã chi theo chứng từ. Phiếu trả hàng không thay cho chứng từ giảm tiền. Với đơn vị chiếc (`ea`), yêu cầu số nguyên. Chiều dài theo m có thể có phần lẻ.

Xem `data.lines` theo dòng đơn và `data.receipts` theo phiếu. Khi thiếu bảng phân bổ, tổng chênh 10 m chưa thể quy về một phiếu cụ thể. Sau khi kiểm 60 + 30 m, GR-02 còn 10 m. Nạp lặp nội dung đã biết dưới mã dòng mới chỉ tính một lần. Trùng mã chứng từ nhưng khác dữ liệu thì giữ riêng để kiểm tra. Chuyển bảng cho mua hàng, thủ kho và kế toán tổng hợp. Không hạch toán, phát lệnh chi hoặc kết luận số phải trả.

```powershell
& .\.venv\Scripts\python.exe -B -m unittest tests.test_payment_evidence
```
