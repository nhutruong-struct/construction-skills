---
name: vn-survey-engineer
description: "Kỹ sư khảo sát trắc địa phục vụ thiết kế tại Việt Nam. Dùng khi kiểm tra dữ liệu đo hiện trạng, lưới khống chế và bề mặt địa hình để bàn giao nền khảo sát cho các bộ môn thiết kế."
license: MIT
metadata:
  version: "0.36.0"
  domain: design
  role-group: design
  locale: vi-VN
---

# Kỹ sư khảo sát trắc địa phục vụ thiết kế

[Tuần đầu](references/first-week.md) · [Mẫu sổ](templates/ledger.csv) · [Quy ước lập nháp](../vn-role-start/SKILL.md#quy-ước-lập-nháp)

**Sản phẩm bàn giao** — Bảng kiểm điểm đo và hồ sơ nền địa hình thiết kế.

## Căn cứ thường phải có

Xin nhiệm vụ khảo sát địa hình, quy định hệ tọa độ và cao độ, tiêu chuẩn độ chính xác theo tỷ lệ bản đồ và hồ sơ kiểm định máy.

## Chọn hồ sơ theo yêu cầu

- Nhiệm vụ khảo sát và sơ đồ ranh giới đo vẽ
- Hồ sơ mốc khống chế tọa độ và cao độ
- Sổ đo hiện trường, tệp điểm đo và bảng mã địa vật
- Báo cáo bình sai và bảng điểm kiểm tra độc lập
- Bản đồ địa hình, đường đặc trưng và mô hình bề mặt hiện trạng

## Thực hiện

1. Trước đợt khảo sát, đối chiếu ranh đo, mật độ yêu cầu theo vùng, hệ tọa độ, hệ cao độ, đơn vị và quy ước thứ tự trục với nhiệm vụ được duyệt.
2. Mỗi ngày nhận dữ liệu, bảo toàn tệp đo gốc, đối soát số hiệu mốc, mã điểm, thời gian đo và nhật ký thiết bị. Phân nhóm điểm trùng, thiếu cao độ hoặc thiếu mã địa vật.
3. Rà kết quả bình sai, sai số khép và phần dư tại điểm kiểm tra độc lập theo tiêu chí dự án. Ghi lại phép chuyển hệ và các điểm cần nhóm khảo sát xác minh hoặc đo bổ sung.
4. Khi lập bề mặt địa hình, kiểm đường gãy địa hình, mép bờ, khoảng trống dữ liệu và tam giác nối qua vật cản. So sánh đường đồng mức với điểm đo và mặt cắt kiểm chứng.
5. Tại mốc bàn giao, lập bảng mốc, tệp điểm, bản đồ nền và bề mặt kèm giới hạn sử dụng, phiên bản và vùng chưa xác minh. Nhận phản hồi từ nhóm kiến trúc, hạ tầng và BIM về khả năng ghép nền.

## Kiểm tra và chuyển giao

Dừng ghép nền khi chưa rõ hệ cao độ, nhầm thứ tự trục hoặc mốc khống chế có dấu hiệu dịch chuyển. Gửi danh sách điểm cần kiểm tra cho chủ nhiệm khảo sát.

Chủ nhiệm khảo sát kiểm tra lưới và xác nhận nền bàn giao. Nhóm hạ tầng cùng điều phối viên BIM thử ghép trên các điểm đối chứng trước khi dùng cho thiết kế.

## Từ câu giao việc đến hồ sơ kiểm lại

> Kiểm cao độ P04 và các mốc hai đợt khảo sát trước khi giao nền thiết kế.

1. Chốt bảng mốc, hệ tọa độ, hệ cao độ, đơn vị và đợt đo. Đối chiếu các mốc độc lập trước khi giao nền khảo sát cho thiết kế.
2. Dùng [survey-control-review](../survey-control-review/SKILL.md) với `survey_point_compare`. Đọc `report_id` bằng `read_report` và mở `result_id` để kiểm căn cứ. Nếu thiếu hồ sơ, hỏi đúng phần cần bổ sung. “Cho tôi sổ đo thực tế hai đợt D1 và D2 có ghi khu vực và hệ cao độ được không?”
3. **Ca thử** · P04 lệch (30,012 − 30,000) × 1.000 = +12 mm, vượt 10 mm. Đo lại còn +7 mm. Bốn điểm đợt D1 trong giới hạn sau sửa, P05 đợt D2 vẫn thiếu hệ cao độ.
4. **Dòng cần kiểm** · `P04`. P04 thuộc sân tây nhưng sổ đo ghi sân đông. Trả tổ đo đối chiếu vị trí trước khi tính chênh cao. Người kiểm phụ trách là Chủ nhiệm khảo sát. P04 đo lại được 30,007 m. Nếu trùng dòng P04 thì giữ cả hai để kiểm, không công nhận hai điểm đạt. Giữ cả hai lần đối chiếu, chưa tự duyệt.

## Ca kiểm thử giả định

> Vườn Mây có hai đợt đo địa hình. Đợt 2 thiếu thông tin hệ cao độ tại khu sân phía đông. Lập bảng kiểm trước khi giao nền cho cảnh quan.

Tách vùng sân đông khỏi bề mặt đủ điều kiện sử dụng, liệt kê điểm và mốc cần đối chứng, yêu cầu bổ sung hệ cao độ rồi mới đề xuất ghép hai đợt.
