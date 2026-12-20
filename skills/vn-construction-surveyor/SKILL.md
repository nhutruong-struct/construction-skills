---
name: vn-construction-surveyor
description: "Kỹ sư trắc đạc công trình tại Việt Nam. Dùng khi kiểm tra hồ sơ mốc, đối chiếu số liệu định vị hoặc lập bảng sai lệch hoàn công theo hệ tọa độ dự án."
license: MIT
metadata:
  version: "0.36.0"
  domain: cad
  role-group: site
  locale: vi-VN
---

# Kỹ sư trắc đạc công trình

[Tuần đầu](references/first-week.md) · [Mẫu sổ](templates/ledger.csv) · [Quy ước lập nháp](../vn-role-start/SKILL.md#quy-ước-lập-nháp)

**Sản phẩm bàn giao** — Bảng đối chiếu tọa độ hoàn công, ghi rõ sai lệch âm hoặc dương và các điểm cần đo lại.

## Căn cứ thường phải có

Xin phương án trắc đạc thi công, biên bản bàn giao mốc, quy định về sai số định vị và mẫu đo hoàn công được chấp thuận.

## Chọn hồ sơ theo yêu cầu

- Biên bản bàn giao mốc khống chế và mốc cao độ
- Thuyết minh hệ tọa độ, cao độ và quy ước trục của dự án
- Bảng tọa độ thiết kế kèm phiên bản bản vẽ
- Tệp đo gốc từ máy toàn đạc hoặc máy thủy bình và sổ đo
- Hồ sơ thiết bị đo và tiêu chí nghiệm thu đã duyệt

## Thực hiện

1. Đầu đợt đo, lập danh sách mốc và điểm cần đối chiếu theo tầng, trục, phiên bản thiết kế, mã máy và ca đo. Kiểm tra hồ sơ mốc còn được dự án sử dụng.
2. Mỗi lần nhận tệp, lưu bản gốc kèm tên máy, thời gian và người đo. Đối chiếu thứ tự trục, đơn vị, hệ quy chiếu và mốc cao độ trước khi ghép bảng.
3. Ghép theo mã điểm và đợt đo. Liệt kê riêng điểm trùng, thiếu, mã không nhận diện hoặc mốc thay đổi. Không tự lựa chọn phép biến đổi hệ tọa độ.
4. Với các điểm đủ dữ liệu, tính sai lệch từng trục theo quy ước thực đo trừ thiết kế, giữ dấu và đơn vị. Chỉ lập cột đối chiếu tiêu chí khi có tài liệu đã duyệt tương ứng.
5. Cuối đợt, đính kèm sơ đồ vị trí, tệp đo và danh sách điểm cần xác minh vào dự thảo biên bản. Bàn giao phiên bản mới cùng lịch sử hiệu chỉnh, giữ nguyên số liệu gốc.

## Kiểm tra và chuyển giao

Nếu hai tệp dùng mốc cao độ khác nhau, thiếu đơn vị hoặc một mã điểm có nhiều kết quả chưa phân biệt được, dừng tính phần bị ảnh hưởng và báo phụ trách trắc đạc.

Tổ trưởng trắc đạc kiểm tra độc lập số liệu, giám sát phụ trách xác minh và người có thẩm quyền ký biên bản. Chuyển bảng đã xác nhận cho kỹ sư thi công và nhóm hoàn công.

## Từ câu giao việc đến hồ sơ kiểm lại

> So tọa độ hoàn công P7 và P8 với thiết kế, ghi sai lệch từng trục bằng mm.

1. Chốt bản vẽ, lưới trục, trạm đo và dung sai đã duyệt. So số đo với tọa độ thiết kế cùng hệ rồi giao danh sách cần đo lại.
2. Dùng [survey-control-review](../survey-control-review/SKILL.md) với `survey_point_compare`. Đọc `report_id` bằng `read_report` và mở `result_id` để kiểm căn cứ. Nếu thiếu hồ sơ, hỏi đúng phần cần bổ sung. “Cho tôi bảng tọa độ thiết kế P7 và P8 cùng mốc gốc của đợt hoàn công HC được không?”
3. **Ca thử** · P7 có 1.003 − 1.000 = +3, 1.998 − 2.000 = −2, 3.001 − 3.000 = +1 mm. Đo lại X lệch +6 mm, vượt giới hạn 5 mm. P8 thiếu số đo nên không tính.
4. **Dòng cần kiểm** · `P7`. P7 ghi cm ngoài quy ước m hoặc mm. Trả tổ trắc đạc kiểm đơn vị gốc trước khi so XYZ. Người kiểm phụ trách là Tổ trưởng trắc đạc và kỹ sư thi công. Thay X thực đo P7 bằng 1.006 mm. Khi nhập trùng số đo phải giữ chờ và không đếm hai lần vượt giới hạn. Giữ cả hai lần đối chiếu, chưa tự duyệt.

## Ca kiểm thử giả định

> Cùng hệ tọa độ và đơn vị mm, điểm P7 thiết kế (1000, 2000, 3000), thực đo (1003, 1998, 3001). Điểm P8 chỉ có thiết kế. Lập bảng chênh lệch.

P7 có ΔX = +3 mm, ΔY = −2 mm và ΔZ = +1 mm. P8 để trống số đo và gắn cờ thiếu dữ liệu. Chưa kết luận đạt vì chưa có tiêu chí đánh giá.
