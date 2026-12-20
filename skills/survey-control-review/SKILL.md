---
name: survey-control-review
description: "So tọa độ khảo sát hoặc hoàn công với mốc thiết kế cùng hệ. Truy bản sửa, đơn vị, độ lệch từng trục và các điểm cần đo lại."
license: MIT
metadata:
  version: "0.36.0"
  domain: design
  locale: vi-VN
---

# Mốc khảo sát và trắc đạc hoàn công

> Rà mốc khống chế qua hai đợt đo, đợt hai thiếu hệ cao độ ở sân đông.

1. Nếu giao nền khảo sát, lấy sổ mốc, đợt đo và phạm vi mặt bằng. Nếu giao hoàn công, lấy tọa độ thiết kế và số đo thực tế cùng vị trí. Không dùng mốc khống chế thay cho điểm kiểm độc lập.
2. Kiểm thứ tự trục, hệ tọa độ, hệ cao độ, đơn vị, trạm, ngày và phiên bản. Hai hệ chưa có quan hệ chuyển đổi đã kiểm thì giữ chờ phần bị ảnh hưởng. Đợt hai thiếu hệ cao độ ở sân đông không được dùng để ghép bề mặt.
3. Với P7, lấy thực đo trừ thiết kế theo từng trục, được +3, −2, +1 mm. P8 thiếu số đo thì để trống. Không kết luận trong dung sai khi chưa có giới hạn do dự án xác nhận.
4. Giao bảng mốc cho chủ nhiệm khảo sát hoặc danh sách đo lại cho trắc đạc. Nêu rõ phạm vi chưa xác nhận trước khi người nhận dùng nền hoặc ký hoàn công.

## Lệnh Hub

- `survey_point_compare` · Chốt bảng mốc, hệ tọa độ, hệ cao độ, đơn vị và đợt đo. Đối chiếu các mốc độc lập trước khi giao nền khảo sát cho thiết kế.

Chỉ dùng nguồn đã được phép đọc trong cùng dự án. Đọc các dòng cần xử lý bằng `read_report` với `report_id`. Mở `result_id` để xem số liệu và nguồn đầy đủ, `csv_id` để đối chiếu từng dòng hoặc `workbook_id` nếu có Excel. Kết quả là bản nháp chờ người kiểm.

## Xem trước liên kết

Khi có bản trích mô hình đích và mốc độc lập, `revit_propose_links` so hệ, phiên bản và sai lệch lớn nhất theo mm. Thiếu mốc hoặc vượt tiêu chí thì dừng. Chỉ có ở chế độ lập và duyệt. Mã bản xem lưu riêng, không thể dùng để sửa mô hình.

## Kiểm lại trước khi bàn giao

Để bàn giao điểm hoàn công, kiểm trạm và ngày trên sổ đợt đo. Đọc riêng kết quả chênh tọa độ và trạng thái đủ căn cứ bàn giao.

## R21 · Kiểm khép tuyến thủy chuẩn từ sổ đo

Với `survey_point_compare`, dùng `source_id` trỏ bản kê `review-r21-v1` của `vn-survey-engineer`. Kiểm quyền đọc, dự án, phạm vi và lần sửa của từng bảng. Thêm cách kiểm tuyến từ mốc đầu, mốc cuối, sổ đọc mia sau và trước, mã trạm, thứ tự điểm, ngày đo và dung sai được cấp. Giữ cao độ m, sai số khép mm. Kiểm liên tục và lặp trạm trước khi cộng.

Bộ nguồn mẫu gồm `epochs`, `benchmarks`, `stations`, `logs`, `dossiers`, `routes`, `readings`.

Chênh cao đo +1,006 m, chênh mốc +1,000 m. Sai số +6 mm vượt ngưỡng mẫu 4 mm, tuyến khác +3 mm vẫn đủ căn cứ. Thiếu một trạm thì không tính sai số cuối tuyến đó.

Giao sổ tính khép, vị trí đứt chuỗi và tuyến cần rà cho chủ nhiệm khảo sát, nhóm san nền và BIM. Không tự phân bổ sai số vào mốc. Đọc `evidence_rows` để tìm mã và vị trí từng dòng đã dùng. Nếu có hồ sơ bị trả, giữ bản cũ để người nhận kiểm tra lại.

## R22 · Truy điểm hoàn công theo trạm và đợt đo

Với `survey_point_compare`, dùng `source_id` trỏ bản kê `review-r22-v1` của `vn-construction-surveyor`. Kiểm quyền đọc, dự án, phạm vi và lần sửa của từng bảng. Nhập danh mục trạm, nhật ký thiết bị, đợt đo, mốc, vị trí, ngày giờ, mã điểm dạng chữ và bản thiết kế đối chứng. Khi thay mốc, xác định tập điểm và biên bản bị ảnh hưởng.

Bộ nguồn mẫu gồm `epochs`, `benchmarks`, `stations`, `logs`, `dossiers`, `design`, `observations`.

P7 đúng trạm cho ΔX +3, ΔY −2, ΔZ +1 mm. Chuyển sang trạm T99 ngoài danh mục hoặc ngày ngoài đợt thì P7 chờ, P8 vẫn thiếu. Điểm 007 khác điểm 7 nếu chưa có bảng nối.

Giao bảng so trước và sau đo lại, sơ đồ điểm cần xử lý và mã biên bản liên quan cho tổ trưởng trắc đạc và kỹ sư thi công. Đọc `evidence_rows` để tìm mã và vị trí từng dòng đã dùng. Nếu có hồ sơ bị trả, giữ bản cũ để người nhận kiểm tra lại.
