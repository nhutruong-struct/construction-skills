---
name: rfi-revision-review
description: "Đối chiếu yêu cầu làm rõ RFI và hồ sơ trình duyệt với phiếu chuyển, biên bản họp, lần phát hành và mốc cần quyết định."
license: MIT
metadata:
  version: "0.36.0"
  domain: docs
  locale: vi-VN
---

# Theo dõi yêu cầu làm rõ và phản hồi

> Rà RFI-17 đã trả lời ở R02 khi R03 đổi cao độ.

1. Chốt mã RFI, hồ sơ trình duyệt, người nhận, tờ, lần sửa, mốc ảnh hưởng và ngày chốt. Ghép phản hồi đúng vấn đề và lần phát hành. Chỉ tính hạn hợp đồng khi có quy tắc và mốc bắt đầu hợp lệ.
2. RFI-17 đã được trả lời ở R02. R03 đổi cao độ phải mở lại đúng dòng, giữ phản hồi cũ riêng. Tách việc đã phản hồi, việc đã có quyết định và việc cần xác nhận bằng văn bản.
3. Giao dự thảo biên bản với câu hỏi, hai căn cứ, người xử lý và hạn cho chủ trì bộ môn. Báo kế hoạch mốc có thể trễ, chuyển PM danh sách quyết định. Không tự chốt thay đổi hoặc phát hành hồ sơ.

## Lệnh Hub

- `rfi_revision_review` · Ghép mã yêu cầu, tờ, lần phát hành, phiếu chuyển và phản hồi. Giữ các ý kiến theo từng bản, tách hạn hợp đồng khỏi ngày hẹn nội bộ.

Chỉ dùng nguồn đã được phép đọc trong cùng dự án. Đọc các dòng cần xử lý bằng `read_report` với `report_id`. Mở `result_id` để xem số liệu và nguồn đầy đủ, `csv_id` để đối chiếu từng dòng hoặc `workbook_id` nếu có Excel. Kết quả là bản nháp chờ người kiểm.

## R19 · Theo việc sau họp độc lập với phản hồi RFI

Với `rfi_revision_review`, dùng `source_id` trỏ bản kê `review-r19-v1` của `vn-project-coordinator`. Kiểm quyền đọc, dự án, phạm vi và lần sửa của từng bảng. Nhập biên bản họp, dòng quyết định, mã RFI, phiên bản bản vẽ, việc phụ thuộc, người nhận, hạn và bằng chứng hoàn thành. Liên kết nhiều việc với một phản hồi. Giữ dấu vết khi đổi người nhận.

Bộ nguồn mẫu gồm `meetings`, `rfis`, `actions`, `handoffs`, `completions`.

Ba việc cùng một RFI đã phản hồi. Một việc đủ chứng cứ, một quá hạn và một thiếu người nhận. Còn 2 việc mở. Đổi bản vẽ chỉ báo lại việc thực sự chịu ảnh hưởng.

Giao sổ hành động và danh sách cần quyết định cho chủ trì họp, trưởng điều phối và từng người nhận. Không tự đóng RFI hoặc gửi nhắc ra ngoài. Đọc `evidence_rows` để tìm mã và vị trí từng dòng đã dùng. Nếu có hồ sơ bị trả, giữ bản cũ để người nhận kiểm tra lại.
