---
name: csi-analysis-review
description: "Dùng khi nhập bảng ETABS, SAFE, SAP2000 hoặc CSiBridge, kiểm lần tính và so kết quả theo tổ hợp."
license: MIT
metadata:
  version: "0.36.0"
  domain: design
  locale: vi-VN
---

# Rà bản trích mô hình tính CSI

> Nhập bảng xuất ETABS theo cấu hình cột và đơn vị đã kiểm tra.

Xin bản xuất và bảng ghép cột đúng sản phẩm, phiên bản, nguồn đơn vị và phạm vi. Với ETABS kiểm tầng, trục và sơ đồ. Với SAFE kiểm điểm đặt và hệ tọa độ. Với SAP2000 kiểm trục địa phương và chiều thanh. Với CSiBridge giữ lý trình và giai đoạn. Chỉ đối chiếu bảng đã ánh xạ.

Dùng `analysis_export_id` của lần nhập để kiểm bản vẽ và làm `before_id` hoặc `after_id` khi có hai lần tính. Rà cả trường hợp tải, bước, vị trí lấy nội lực và thành phần. Không ghép các cực trị khác bước thành một bộ lực.

Giao chênh lệch cùng bảng nguồn và cấu kiện chịu ảnh hưởng cho người tính và người kiểm độc lập. Nếu lỗ mở hoặc sơ đồ thay đổi, yêu cầu bản tính cùng lần sửa trước khi giao nhóm triển khai. Không kết luận khả năng chịu lực.

## Tình trạng thử

| Ứng dụng | Phiên bản | Ngày | Phạm vi | Loại kết quả |
|---|---|---|---|---|
| ETABS | Nhãn giả `demo-01` | 20/12/2026 | Bảng [Joint Reactions và Frame Sections](../../examples/workbench/csi.py) cùng [Sections](../../examples/workbench/csi_chain.py), so K04 với K05 theo cột và đơn vị đã ánh xạ. | Mô phỏng |

Chưa xác nhận bản xuất từ phiên bản ETABS thực tế nào. Chỉ rà bảng do người dùng cung cấp. Repo chưa có cầu nối ETABS trực tiếp.

## Lệnh Hub

- `csi_tables_import` · Xác minh phần mềm, phiên bản, lần tính, phạm vi, cột gốc và đơn vị của từng bảng đã xuất. Không chạy phân tích.
- `csi_model_audit` · Ghép cấu kiện, trục, tầng và lần sửa. Chuyển thay đổi chưa được tính lại cho người lập mô hình và người kiểm.
- `csi_results_compare` · Ghép trường hợp, bước tải, vị trí và thành phần cùng hệ trục. Không cộng các cực trị của bao tải.

Chỉ dùng nguồn đã được phép đọc trong cùng dự án. Đọc các dòng cần xử lý bằng `read_report` với `report_id`. Mở `result_id` để xem số liệu và nguồn đầy đủ, `csv_id` để đối chiếu từng dòng hoặc `workbook_id` nếu có Excel. Kết quả là bản nháp chờ người kiểm.

## R27 · Truy tải thiết bị từ hồ sơ cơ điện tới bảng gán tải CSI

Với `csi_model_audit`, dùng `source_id` trỏ bản kê `review-r27-v1` của `vn-structural-engineer`. Kiểm quyền đọc, dự án, phạm vi và lần sửa của từng bảng. Ghép mã máy, khối lượng hoặc lực theo trường đã khai, sơ đồ gối, hệ trục, quy ước dấu, trường hợp tải, kN và mã lần chạy. Tách bảng xuất theo sản phẩm và phiên bản. Tỷ lệ phân bổ phải do kỹ sư cung cấp.

Bộ nguồn mẫu gồm `model`, `equipment`, `supports`, `assignments`, `runs`.

Phiếu mẫu 13,2 kN chia 60% và 40% cho 7,92 và 5,28 kN. Bảng gán K04 ghi 6 và 4 kN. Phiếu trừ bảng cho +1,92 và +1,28 kN. Gối không có ánh xạ, khác trục hay thiếu lần chạy phải chờ.

Giao ma trận thiết bị → gối → dòng tải và bảng thay đổi cho kỹ sư tính toán, chủ trì cơ điện và người kiểm độc lập. Không chạy phân tích hoặc kết luận sức chịu tải. Đọc `evidence_rows` để tìm mã và vị trí từng dòng đã dùng. Nếu có hồ sơ bị trả, giữ bản cũ để người nhận kiểm tra lại.
