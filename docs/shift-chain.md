# Giao ban công trường sau hai ca

Chỉ huy trưởng nhận bảng chênh theo từng mũi và hồ sơ cần người phụ trách trả lời. Trong ví dụ khu B, S1 từ 07 giờ đến 16 giờ ngày 24/07/2026, S2 từ 20 giờ đến 04 giờ hôm sau, cùng múi giờ Việt Nam. Phiếu đúng 04 giờ thuộc S3. Ngoài hai ca chính có một phép thử chấm công giao nhau từ 15 giờ 30.

```powershell
python -B -m examples.workbench.shift_chain --output .qa/giao-ban-01
```

Mở `review.xlsx` hoặc bốn tệp CSV. Xem mã nguồn và hai lần đối chiếu trong `report.json`. Chạy lại ở thư mục mới. Khi thiếu thư viện Excel, chương trình vẫn xuất JSON và CSV.

## Chỉ huy trưởng kiểm số liệu

| Mã việc | Làm mới | Sửa lại | Có biên bản | Đã nghiệm thu trước → sau | Còn chờ nghiệm thu |
|---|---:|---:|---:|---:|---:|
| WK-B4-1 | 18 | 2 | 15 | 15 → 15 | 3 |
| WK-B4-2 | 10 | 2 | 10 | 8 → 9 | 1 |
| WK-B5-3 | 5 | 0 | 5 | 5 → 5 | 0 |
| **Tổng m²** | **33** | **4** | **30** | **28 → 29** | **4** |

Bản thay thế BB-12-B nhận lúc 17 giờ 30 ghi 10 m² đã lập biên bản, 9 m² đã nghiệm thu. R17 dựng lại bảng phân bổ từ các dòng còn hiệu lực và kiểm tổng từng biên bản. Trong 4 m² còn chờ có 3 m² chưa có biên bản và 1 m² đã lập nhưng chưa nghiệm thu. TN2 của mẫu M01 làm BB-11 và BB-12 cần QA/QC rà lại. Số đã ghi trên biên bản được trình bày riêng, chưa dùng để tự xác nhận chất lượng hoặc thanh toán.

## Khi cần truy lại

- [Bảng công, nhật ký, QA/QC và HSE](field-records.md) · Tổ A và B ghi cho P2 tổng 8 giờ, P9 thêm 2 giờ độc lập. Khi S1B chồng lên S1 của P2 thì hai dòng P2 chờ, chỉ còn 2 giờ của P9 đủ căn cứ. Hai danh sách đầu ca cùng có 15 người phải so từng mã. Phạm vi hai người trong bài chấm công chỉ là phần trích.
- [Ca máy, phụ kiện và xây trát](trade-quantities.md) · MX06 có số giờ máy tăng 5 giờ, cấp 40 L và trả 5 L. Chưa có căn cứ suy tiêu hao. Kiểm lại LOT50 thiếu hai cái, tách xây M18 khỏi trát hai mặt và việc sửa. Các nhóm độc lập này không cộng vào 33 m².
- [Lắp đặt, cốt thép và hàn](trade-trace.md) · Kiểm vị trí hiện tại và phiếu thử của SN01, chiều dài từng thanh BO-12, lô cấp cho đúng lần sửa W18. Giữ riêng số đã lắp, đã thử, đã nghiệm thu và số cần trả lại.

Bảng chứng từ cần kiểm thể hiện tình huống ban đầu của cả mười vị trí. Cột `initial` và `corrected` trong JSON dùng để so trước và sau. Các tình huống là giả định, chỉ dùng kiểm hồ sơ và bàn giao nội bộ.
