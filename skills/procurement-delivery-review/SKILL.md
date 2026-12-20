---
name: procurement-delivery-review
description: "Đối chiếu nhu cầu, tồn khả dụng, đơn mua và hàng về đúng hạn trước khi so báo giá, cước và điều kiện giao."
license: MIT
metadata:
  version: "0.36.0"
  domain: cost
  locale: vi-VN
---

# Lập nhu cầu mua và so giá giao đến

> Cần mua thêm bao nhiêu mét ống sau khi trừ tồn và hàng về đúng hạn? So giá giao đến công trường.

1. Xác định ngày cần theo tiến độ và vị trí. Ghép mã vật tư, quy cách, đơn vị và lô. Dùng lượng khả dụng sau khi trừ giữ chỗ, chờ kiểm và lượng đã phân bổ. Không trừ lần nữa số đã nhập kho.
2. Trong mẫu, 1.000 − 180 − 220 = 600 m cần mua. Lô 100 m về muộn không được trừ. Khi dời ngày giao, chạy lại cả dự trù và số lượng theo quy cách đóng gói.
3. So cùng tiền tệ và cơ sở thuế. Giá giao đến 26,1 và 25,8 triệu đồng chênh 300.000 đồng. Thiếu cước thì để trống xếp hạng. Không tự chọn nhà cung cấp.
4. Giao mua hàng bảng so sánh và kho bảng `data.delivery_check`. Nêu ngày cần, lô, lượng chưa có cam kết và người xử lý. Khi nhận phiếu mới, truy về mã đơn và dòng hàng gốc.

## Lệnh Hub

- `procurement_delivery_review` · Xác định nhu cầu theo ngày cần, quy cách và vị trí. Ghép tồn khả dụng, lượng đã đặt đủ điều kiện và báo giá cùng cơ sở thuế, cước.

Chỉ dùng nguồn đã được phép đọc trong cùng dự án. Đọc các dòng cần xử lý bằng `read_report` với `report_id`. Mở `result_id` để xem số liệu và nguồn đầy đủ, `csv_id` để đối chiếu từng dòng hoặc `workbook_id` nếu có Excel. Kết quả là bản nháp chờ người kiểm.

## R13 · Phân bổ một nguồn hàng cho nhiều mũi

Với `procurement_delivery_review`, dùng `source_id` trỏ bản kê `review-r13-v1` của `vn-procurement`. Kiểm quyền đọc, dự án, phạm vi và lần sửa của từng bảng. Ghép nhu cầu theo mã hàng, quy cách, mũi, ngày cần, kho, đợt giao và phần đã dành. Giữ lịch ưu tiên có nguồn. Nếu chưa có ưu tiên, chỉ tính thiếu tổng, chưa gán cho mũi.

Bộ nguồn mẫu gồm `stock`, `deliveries`, `demands`, `priorities`.

Hai mũi cần 100 và 80 m. Tồn chung 60 m, về kịp 50 m, muộn cả hai mốc 30 m. Thiếu 70 m trước làm tròn. Nếu đợt 30 m về kịp và đủ điều kiện thì còn thiếu 40 m.

Giao bảng nguồn hàng đã dùng một lần, nhu cầu còn thiếu theo ngày và phương án giao cho thủ kho, kế hoạch và trưởng mua hàng. Không lập đơn mua. Đọc `evidence_rows` để tìm mã và vị trí từng dòng đã dùng. Nếu có hồ sơ bị trả, giữ bản cũ để người nhận kiểm tra lại.
