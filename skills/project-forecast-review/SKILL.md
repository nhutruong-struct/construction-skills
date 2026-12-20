---
name: project-forecast-review
description: "Rà ngân sách, chi phí thực tế, cam kết và chi phí còn lại tại cùng ngày chốt, tách riêng kịch bản thay đổi chưa duyệt."
license: MIT
metadata:
  version: "0.36.0"
  domain: cost
  locale: vi-VN
---

# Dự báo chi phí hoàn thành theo gói

> So dự báo chi phí hoàn thành với ngân sách và các phát sinh chưa duyệt.

1. Chốt ngân sách gốc, kỳ, gói, WBS, tiền tệ và cơ sở thuế. Đối chiếu báo cáo QS, hợp đồng và kế toán. Không cộng lặp một khoản cam kết đã nằm trong dự toán phần còn lại.
2. Trong mẫu, 6 tỷ đã phát sinh cộng 4,5 tỷ còn lại thành 10,5 tỷ đồng, cao hơn ngân sách 0,5 tỷ. Tách 0,3 tỷ chưa duyệt thành kịch bản 10,8 tỷ. Giữ riêng số đã chi có chứng từ.
3. Đánh dấu nguồn khác kỳ và phần thiếu xác nhận. Đưa vướng mắc về phạm vi, tiến độ, phát sinh và nguồn dự phòng vào sổ quyết định. Chuyển QS, kế hoạch và kế toán kiểm từng gói rồi trình PM. Không tự phê duyệt ngân sách.

## Lệnh Hub

- `project_forecast_review` · Chốt gói, phiên bản và ngày báo cáo. Ghép thực tế, cam kết, chi phí còn lại và điều chỉnh theo cùng cơ sở. Để riêng số chưa được xác nhận.

Chỉ dùng nguồn đã được phép đọc trong cùng dự án. Đọc các dòng cần xử lý bằng `read_report` với `report_id`. Mở `result_id` để xem số liệu và nguồn đầy đủ, `csv_id` để đối chiếu từng dòng hoặc `workbook_id` nếu có Excel. Kết quả là bản nháp chờ người kiểm.

## R20 · Giải trình biến động dự báo giữa hai kỳ

Với `project_forecast_review`, dùng `source_id` trỏ bản kê `review-r20-v1` của `vn-project-manager`. Kiểm quyền đọc, dự án, phạm vi và lần sửa của từng bảng. Nối hai bảng chốt cùng gói, WBS, mã chi phí, cam kết, chi phí thực tế và dự tính còn lại. Giữ đồng tiền, cơ sở giá và thời điểm. Dẫn chứng từ cho từng khoản chuyển nhóm, so riêng các kịch bản.

Bộ nguồn mẫu gồm `comparisons`, `forecasts`, `events`, `payments`.

K5 thực tế 6 + còn lại 4,5 = 10,5 tỷ đồng. K6 chuyển 0,5 sang thực tế thì 6,5 + 4 vẫn bằng 10,5. Nếu sau đó phát sinh thêm 0,2 ở phần còn lại, chỉ báo tăng 0,2 tỷ đồng.

Giao bảng biến động, dòng chưa giải trình và phương án cần quyết định cho PM sau khi QS và kế toán trưởng đối chiếu. Không đồng nhất chi phí với số đã chi. Đọc `evidence_rows` để tìm mã và vị trí từng dòng đã dùng. Nếu có hồ sơ bị trả, giữ bản cũ để người nhận kiểm tra lại.
