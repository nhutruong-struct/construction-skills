---
name: permit-dossier-review
description: "Rà hồ sơ theo danh mục thủ tục đã được đơn vị xác minh, phát hiện sai số giữa đơn, chỉ tiêu và tờ bản vẽ, theo dõi yêu cầu bổ sung."
license: MIT
metadata:
  version: "0.36.0"
  domain: docs
  locale: vi-VN
---

# Đối chiếu hồ sơ giấy phép

> Rà hồ sơ giấy phép, so diện tích trên đơn với chỉ tiêu và tờ KT-01.

1. Chốt cơ quan, địa bàn, thời điểm, phạm vi và danh mục thủ tục có căn cứ do người phụ trách cung cấp. Xác minh người đại diện và ủy quyền. Nếu thiếu nguồn, chỉ lập danh sách cần xác minh, không kết luận pháp lý.
2. Ghép đơn DON-01, bảng chỉ tiêu và tờ KT-01 theo cùng phạm vi. Đơn ghi 4.820 m², bản vẽ R03 ghi 4.880 m², chênh +60 m². Giữ cả hai số và cách tính. Không tự chọn diện tích thay cho thiết kế.
3. So phiếu chuyển, biên nhận và phản hồi đúng lần phát hành. Giao người thiết kế kiểm cơ sở đo và pháp chế kiểm nguồn. Dùng `data.rfi_inputs` làm bản nháp chuyển điều phối, theo dõi đến khi phản hồi cùng phiên bản. Không nộp hồ sơ.

## Lệnh Hub

- `permit_dossier_review` · Xác minh thủ tục do đơn vị cung cấp theo địa bàn và ngày chốt. Kiểm đơn, chỉ tiêu, bản vẽ, ủy quyền, biên nhận và các yêu cầu bổ sung theo lần phát hành.

Chỉ dùng nguồn đã được phép đọc trong cùng dự án. Đọc các dòng cần xử lý bằng `read_report` với `report_id`. Mở `result_id` để xem số liệu và nguồn đầy đủ, `csv_id` để đối chiếu từng dòng hoặc `workbook_id` nếu có Excel. Kết quả là bản nháp chờ người kiểm.

## R32 · Theo từng vòng bổ sung hồ sơ cùng chỉ tiêu

Với `permit_dossier_review`, dùng `source_id` trỏ bản kê `review-r32-v1` của `vn-permit-specialist`. Kiểm quyền đọc, dự án, phạm vi và lần sửa của từng bảng. Nối mã hồ sơ, địa điểm, khối, chỉ tiêu, yêu cầu, vòng, lần sửa tờ, phản hồi và biên nhận. Dùng danh mục và căn cứ do người phụ trách xác minh theo thời điểm. Không tự suy thời hạn.

Bộ nguồn mẫu gồm `basis`, `requests`, `sheets`, `responses`, `receipts`.

KT-01 R03 đã có biên nhận. R04 khớp 4.820 m² nhưng chưa có biên nhận của vòng hai. Chênh diện tích bằng 0, vẫn còn một vòng chờ. Nộp lại cùng bản trích R03 không được xóa việc của R04.

Giao bảng lịch sử bổ sung, tờ cần xác nhận và danh sách câu hỏi cho người phụ trách hồ sơ, pháp chế và chủ trì kiến trúc. Không tự nộp đơn hay kết luận đủ điều kiện pháp lý. Đọc `evidence_rows` để tìm mã và vị trí từng dòng đã dùng. Nếu có hồ sơ bị trả, giữ bản cũ để người nhận kiểm tra lại.
