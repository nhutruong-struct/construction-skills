---
name: shopdrawing-print-review
description: "Dùng khi rà PDF bản in thử Shopdrawing theo tờ, khung nhìn, tỷ lệ, đoạn kích thước đối chứng, gói bản vẽ và phiếu đo có cùng lần sửa."
license: MIT
metadata:
  version: "0.36.0"
  domain: docs
  locale: vi-VN
---

# Kiểm bản in thử theo từng tờ và khung nhìn

> Kiểm bản in thử PDF tờ S-05 theo tỷ lệ từng khung nhìn, chỉ ra đoạn đối chứng sai.

Chốt tờ, trục, tầng, bản nền và RFI. Dùng kết quả `shopdrawing_package_review` rồi ghép PDF, SHA-256, trang, khổ, khung nhìn, tỷ lệ, đoạn đối chứng và phiếu đo. Tách tỷ lệ từng khung trên cùng tờ, ghi rõ trang không theo tỷ lệ.

Gọi `shopdrawing_print_check` với `source_id` trỏ bản kê `review-r36-v1` trong kho dự án được phép đọc. Mỗi bảng có mã nguồn riêng, lần sửa và SHA-256. Xem [bộ dữ liệu giả định](examples/packet.json) và [đầu vào, biên nhận](examples/case.json).

## Khi nhận hồ sơ và trả kết quả

Bộ nguồn mẫu gồm `sheets`, `views`, `pdfs`, `measurements`, `receipts`.

Đoạn 3.000 mm ở tỷ lệ 1:50 phải dài 60 mm trên trang. Phiếu đo 57 mm cho lệch −3 mm, vượt ngưỡng mẫu ±0,5 mm. Giữ tờ đó và tờ phụ thuộc. Tờ khác đủ căn cứ vẫn trình kiểm. Không suy kích thước thi công từ ảnh quét.

Giao danh mục tờ, bảng đo, đánh dấu vị trí sai và danh sách RFI còn ảnh hưởng cho trưởng nhóm Shopdrawing, chủ trì bộ môn và kiểm soát tài liệu. Không tự xuất hoặc phát hành. Đọc `evidence_rows` và các dòng đang chờ. Không ghi đè bản đã phát hành.
