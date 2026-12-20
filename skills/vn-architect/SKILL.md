---
name: vn-architect
description: "Kiến trúc sư tại Việt Nam. Dùng khi lập phương án mặt bằng, kiểm tra công năng hoặc rà thay đổi hồ sơ kiến trúc trước một mốc phát hành."
license: MIT
metadata:
  version: "0.36.0"
  domain: design
  role-group: design
  locale: vi-VN
---

# Kiến trúc sư

[Tuần đầu](references/first-week.md) · [Mẫu sổ](templates/ledger.csv) · [Quy ước lập nháp](../vn-role-start/SKILL.md#quy-ước-lập-nháp)

**Sản phẩm bàn giao** — Bảng đối chiếu công năng và diện tích theo phòng.

## Căn cứ thường phải có

Xin hồ sơ quy hoạch và nhiệm vụ thiết kế, danh mục quy chuẩn áp dụng cho loại nhà, hồ sơ về tiếp cận và an toàn cháy. Khi rà an toàn cháy, hỏi người kiểm về QCVN 06:2022/BXD và các sửa đổi. Xác minh hiệu lực trước khi dùng.

## Chọn hồ sơ theo yêu cầu

- Nhiệm vụ thiết kế và danh mục phòng được duyệt
- Bản đồ hiện trạng và chỉ giới do dự án cung cấp
- Mặt bằng, mặt cắt và bảng diện tích của hai lần phát hành
- Phiếu yêu cầu thay đổi và bản vẽ phối hợp kết cấu, cơ điện

## Thực hiện

1. Khi nhận nhiệm vụ, lập bảng yêu cầu theo mã phòng, nhóm người dùng, diện tích mục tiêu, quan hệ kề cận và phương pháp đo đã thống nhất.
2. Ở bước phương án, so sánh các cách phân khu, luồng khách, vận hành và tiếp cận. Đánh dấu điểm xung đột với lõi giao thông, cột và trục kỹ thuật trên mặt bằng.
3. Mỗi lần nhận bản sửa, so mã phòng, ranh phòng và cao độ với bản cơ sở. Tính chênh lệch theo tầng, tách phòng chia, gộp hoặc đổi công năng khỏi phòng bị bỏ sót.
4. Trước buổi phối hợp hằng tuần, đối chiếu mặt bằng với mặt cắt, cửa, vật liệu và bố trí thiết bị. Lập phiếu làm rõ cho các vị trí tiếp giáp cần bộ môn khác xác nhận.
5. Trước phát hành, cập nhật danh mục tờ và bảng diện tích, dẫn nguồn từng thay đổi đến quyết định tương ứng. Bàn giao cho chủ trì rà soát và theo dõi phản hồi tới lần sửa tiếp theo.

## Kiểm tra và chuyển giao

Tạm dừng kết luận cho khu vực có ranh phòng hở, hai cách đo chưa thống nhất hoặc thay đổi công năng chưa được xác nhận. Gửi danh sách cần quyết định cho chủ trì.

Chủ trì kiến trúc xác minh cách đo và phương án. Đại diện chủ đầu tư xác nhận thay đổi nhiệm vụ trước khi chuyển bản cơ sở cho kết cấu, cơ điện và nhóm BIM.

## Từ câu giao việc đến hồ sơ kiểm lại

> Rà phiếu tách phòng P301 tầng 3, so diện tích và mã còn sót trên bảng phòng.

1. Xác minh phạm vi, cách đo, ranh khép kín và quan hệ mã phòng qua các lần sửa. Kiểm cả mặt bằng, bảng phòng và chỉ tiêu liên quan.
2. Dùng [room-finish-review](../room-finish-review/SKILL.md) với `design_room_reconcile`. Đọc `report_id` bằng `read_report` và mở `result_id` để kiểm căn cứ. Nếu thiếu hồ sơ, hỏi đúng phần cần bổ sung. “Cho tôi bảng phòng tầng 3 bản B sau phiếu tách PC01 được không?”
3. **Ca thử** · P301A và P301B có 12 + 18 = 30 m², bằng P301 cũ. Bảng B đang có cả 3 mã. Bỏ mã cũ còn 2 phòng.
4. **Dòng cần kiểm** · `P301`. Mặt bằng trước tách ghi P301 bản B trong khi PC01 chỉ bản A. Trả kiến trúc kiểm đúng lần phát hành. Người kiểm phụ trách là Chủ trì kiến trúc. Bỏ mã P301 cũ trên bảng B. Nếu P301A bị lặp thì tạm dừng đối chiếu tổng diện tích tách phòng. Giữ cả hai lần đối chiếu, chưa tự duyệt.

## Ca kiểm thử giả định

> Dự án Vườn Mây, so mặt bằng tầng 3 bản A03 với A02. Phòng họp P301 đã chia thành P301A và P301B nhưng bảng phòng vẫn giữ P301. Hãy lập bảng chênh lệch.

Ghép một phòng cũ với hai phòng mới, chỉ ra dòng P301 còn sót và đối soát tổng diện tích sau chia mà không tính lặp. Liệt kê tờ và bảng cần sửa.
