---
name: contract-event-trace
description: "Dùng để truy chỉ thị, thông báo và biên nhận theo từng sự kiện hợp đồng. Ghi riêng ngày phát hành, ngày nhận và ngày ghi sổ."
license: MIT
metadata:
  version: "0.36.0"
  domain: cost
  locale: vi-VN
---

# Truy sự kiện, thông báo và phản hồi hợp đồng

> Lập dòng thời gian thông báo thay đổi từ chỉ thị và biên nhận của từng sự kiện.

Nối mã sự kiện với chỉ thị, trang nguồn, biên nhận, nhật ký, phản hồi, lịch và quy tắc thời gian do người quản lý hợp đồng cấp. Phân biệt ngày phát hành, ngày nhận và ngày ghi sổ.

Gọi `contract_event_trace` với `source_id` trỏ bản kê `review-r15-v1` trong kho dự án được phép đọc. Mỗi bảng có mã nguồn riêng, lần sửa và SHA-256. Xem [bộ dữ liệu giả định](examples/packet.json) và [đầu vào, biên nhận](examples/case.json).

## Khi nhận hồ sơ và trả kết quả

Bộ nguồn mẫu gồm `rules`, `calendar`, `events`, `receipts`, `diary`, `notices`, `responses`.

Ba chỉ thị có ngày phát hành, chỉ hai có biên nhận. Chỉ hai được tính khoảng thời gian. Theo quy ước mẫu dùng chênh ngày lịch, nhận 02/07, phản hồi 05/07 là 3 ngày. Chưa có ngày nhận thì để trống.

Giao bảng sự kiện và danh sách thiếu chứng từ cho trưởng hợp đồng, điều phối và tiến độ. Không tự xác lập quyền bồi hoàn, kết luận thời hạn pháp lý hay cộng vào giá trị được duyệt. Đọc `evidence_rows` và các dòng đang chờ. Không ghi đè bản đã phát hành.
