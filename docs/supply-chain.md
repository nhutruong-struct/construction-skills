# Kiểm từ phụ lục mời thầu đến số đề nghị và thực chi

```powershell
python -B -m examples.workbench.supply_chain --output .qa/cung-ung-01
```

Chọn thư mục mới. Đọc `report.json`, sáu bảng CSV hoặc các trang tương ứng trong `review.xlsx` khi có thư viện Excel. Bài mẫu nối các nghiệp vụ thông qua từng mã hồ sơ. Mỗi đơn mua, hợp đồng và gói chi phí có phạm vi riêng.

| Nơi nhận | Thay đổi và phép tính độc lập | Điều phải giữ nguyên |
|---|---|---|
| Mua hàng | [R12](quantity-revisions.md) đối chiếu PIPE-A 240 → 265 → 270 m với 380.000 đồng/m. Từ gốc tăng 11,4 triệu, lần cuối tăng 1,9 triệu. PH-XL03-01 chỉ chuyển 180 m cho PO-01 | 90 m ngoài phạm vi phân bổ này |
| Kế hoạch | [R13](supply-dates.md) có 85 m trong sổ, giữ 5 m và dành 20 m, dùng được 60 m. Thêm 50 m trước 15/07. Lùi 30 m từ 18/07 sang 21/07 làm phần thiếu tại B5 tăng 40 → 70 m | B4 đủ 100 m. C1 thuộc PO-09 không đổi |
| Kho | R11 nhận PO-02. Đến cổng 80 bao, nhập 76, giữ 6, khả dụng 70. Đợt bù 4 ghi riêng | Phiếu nhập lặp vẫn chỉ có 76 bao |
| Kế toán vật tư | [R16](payment-evidence.md) đối chiếu PO-03 với GR-01 và GR-02 từ R11. Nhập 100 m, hóa đơn 90 m. Trả 40 m còn 60 m, phải chờ chứng từ giảm 30 m. Khi có CR-01, hóa đơn 34,2 → 22,8 triệu | PAY-01 vẫn 20 triệu đồng |
| QS và PM | R14 xác nhận 12 m³ tách 5 + 7 m³. Phần ADD-02 thêm 2 m³ × 2 triệu. R20 đối chiếu bản dự báo độc lập ở B4, biến động 200 → 204 triệu | Đã chi giữa hai kỳ 50 triệu đồng. Chưa đưa phần thiết kế tăng vào đề nghị |
| Hợp đồng | R15 tính từ lúc nhận EV-01 ngày 02/07 tới phản hồi ngày 05/07 theo quy ước mẫu. Thiếu biên nhận thì để trống. Nối W01 bản R03 tới UID 001 bản R04 của R18 | Tiến độ 695 m² đã làm, 630 m² nghiệm thu, 65 m² chờ. Không tự cộng tiền từ sự kiện |
| Bên kiểm đề nghị | [R17](shift-chain.md) chuyển riêng 5 m² B5 theo 100.000 đồng/m². Cộng 467,5 triệu đồng các khoản khác thành 468 triệu. Trong hợp đồng HD-15, BB-14B sửa 6 → 5 m³. Phần QS giảm 32 → 30 triệu. Trừ 60 triệu thu hồi và 25 triệu giữ lại, đề nghị 415 → 413 triệu | 200 triệu đã nhận, 80 triệu phát sinh chưa duyệt. Hai dòng B4 chờ QA/QC chưa dùng ở đây |

Không cộng số tiền giữa các hồ sơ độc lập. Chỉ dùng phép quy đổi, ngày, tỷ lệ và chứng từ mẫu của từng hồ sơ. Không đặt hàng, hạch toán, gửi yêu cầu, quyết định quyền lợi hoặc tự chốt thanh toán.
