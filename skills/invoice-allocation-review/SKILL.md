---
name: invoice-allocation-review
description: "Dùng để ghép dòng hóa đơn với nhiều lần nhập hàng, đơn mua, phiếu trả và chứng từ chi tại công trường mà không hạch toán."
license: MIT
metadata:
  version: "0.36.0"
  domain: cost
  locale: vi-VN
---

# Đối chiếu hóa đơn gộp với đơn mua và phiếu nhập

> Ghép hóa đơn gộp hai phiếu nhập với từng dòng đơn mua, còn bao nhiêu chưa phân bổ?

Nhận số đơn mua, mã dòng, phiếu nhập, quy cách, đơn vị, dòng hóa đơn và bảng phân bổ. Tách số tiền, khối lượng, chứng từ điều chỉnh và bằng chứng chi. Không suy đã trả từ hóa đơn.

Gọi `material_invoice_reconcile` với `source_id` trỏ bản kê `review-r16-v1` trong kho dự án được phép đọc. Mỗi bảng có mã nguồn riêng, lần sửa và SHA-256. Xem [bộ dữ liệu giả định](examples/packet.json) và [đầu vào, biên nhận](examples/case.json).

## Khi nhận hồ sơ và trả kết quả

Bộ nguồn mẫu gồm `orders`, `receipts`, `returns`, `invoices`, `adjustments`, `allocations`, `payments`.

Hai phiếu 60 + 40 m, hóa đơn 90 m. Có 10 m chưa ghép. Không có bảng phân bổ thì không tự chọn phiếu thiếu. Có phân bổ 60 + 30 thì còn 10 m ở phiếu thứ hai. Hóa đơn lặp không làm tăng tổng.

Giao bảng ghép ba bên và dòng chờ cho mua hàng, thủ kho và kế toán tổng hợp. Không hạch toán hoặc lập lệnh chi. Đọc `evidence_rows` và các dòng đang chờ. Không ghi đè bản đã phát hành.
