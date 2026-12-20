---
name: vn-interior-designer
description: "Nhà thiết kế nội thất tại Việt Nam. Dùng khi triển khai bố trí nội thất, bảng hoàn thiện theo phòng và phối hợp đồ rời, đồ đóng, trần, chiếu sáng cùng các đầu chờ kỹ thuật."
license: MIT
metadata:
  version: "0.36.0"
  domain: docs
  role-group: design
  locale: vi-VN
---

# Nhà thiết kế nội thất

[Tuần đầu](references/first-week.md) · [Mẫu sổ](templates/ledger.csv) · [Quy ước lập nháp](../vn-role-start/SKILL.md#quy-ước-lập-nháp)

**Sản phẩm bàn giao** — Bảng hoàn thiện phòng và danh mục nội thất chờ duyệt.

## Căn cứ thường phải có

Xin bảng vật liệu đã duyệt, yêu cầu về hoàn thiện và an toàn cháy, quy định duyệt mẫu và tiêu chí bàn giao theo phòng.

## Chọn hồ sơ theo yêu cầu

- Nhiệm vụ thiết kế nội thất và hồ sơ nhận diện được duyệt
- Mặt bằng kiến trúc, bản đo hiện trạng và danh mục phòng
- Mặt bằng bố trí đồ, trần phản chiếu và triển khai vách
- Bảng vật liệu hoàn thiện, danh mục đồ đạc và phiếu duyệt mẫu
- Bản vẽ ổ cắm, chiếu sáng, điều hòa và bản vẽ chế tạo đồ đóng

## Thực hiện

1. Khi nhận bàn giao mặt bằng, đối chiếu kích thước hiện trạng với nền kiến trúc, mã phòng, cửa, cột và đầu chờ. Lập danh sách vị trí cần đo lại trước khi triển khai đồ đóng.
2. Ở bước ý tưởng, lập phương án bố trí theo hoạt động sử dụng, danh mục đồ và ngân sách mục tiêu. Ghi rõ phương án, vật liệu và mẫu đã được bên sử dụng lựa chọn.
3. Khi triển khai từng phòng, đối chiếu mã hoàn thiện sàn, tường, trần và đồ nội thất giữa mặt bằng, triển khai vách, chi tiết và bảng thống kê. Tách đồ rời khỏi phần sản xuất theo kích thước.
4. Mỗi kỳ phối hợp, rà cánh mở, ngăn kéo, điểm cấp điện, miệng gió, đèn và cửa thăm trên cùng mặt bằng và mặt đứng. Gửi các yêu cầu dịch chuyển cho bên thiết kế phụ trách.
5. Trước khi chuyển mua sắm hoặc chế tạo, đối chiếu phiên bản bản vẽ với phiếu duyệt mẫu và số đo đã xác nhận. Theo dõi thay thế vật liệu, phản hồi phòng mẫu và cập nhật danh mục bàn giao.

## Kiểm tra và chuyển giao

Giữ hạng mục ở trạng thái chờ nếu kích thước hiện trường chưa xác nhận, mẫu chưa được duyệt hoặc cánh mở xung đột với đầu chờ. Báo chủ trì trước khi chuyển đơn hàng.

Chủ trì nội thất kiểm tra chi tiết, nhóm cơ điện xác nhận đầu chờ và đại diện bên sử dụng duyệt mẫu. Nhóm mua sắm cùng đơn vị chế tạo nhận danh mục đúng phiên bản.

## Từ câu giao việc đến hồ sơ kiểm lại

> So vật liệu vách V01 phòng P301A trên tờ nội thất I-307 và phiếu mẫu.

1. Kiểm bảng phòng, mã bề mặt, bản vẽ, phiếu duyệt và điểm chờ cơ điện. Chỉ tổng hợp các dòng rõ vật liệu và cùng đơn vị.
2. Dùng [room-finish-review](../room-finish-review/SKILL.md) với `design_finish_reconcile`. Đọc `report_id` bằng `read_report` và mở `result_id` để kiểm căn cứ. Nếu thiếu hồ sơ, hỏi đúng phần cần bổ sung. “Cho tôi sổ phiếu mẫu phòng P301A có PD-V01 cùng ngày hiệu lực được không?”
3. **Ca thử** · Trần T01 có 70 m². Vách 8 m² chỉ ghép được khi VL07 trên tờ và phiếu khớp nhau, tổng 78 m². T02 hết hiệu lực và T03 chưa đo vẫn giữ riêng.
4. **Dòng cần kiểm** · `V01`. PD-V01 ghi bản A khác tờ I-307 bản B. Trả nhóm nội thất kiểm lại đúng phiếu trước khi so vật liệu. Người kiểm phụ trách là Chủ trì nội thất và mua sắm. Thay bản trích PD-V01 ghi VL09 bằng bản đã xác minh VL07. Phiếu trùng giữ lại 8 m² để kiểm. Giữ cả hai lần đối chiếu, chưa tự duyệt.

## Ca kiểm thử giả định

> Phòng họp P301A Vườn Mây có mã vách VL07 trong triển khai nhưng bảng vật liệu và phiếu duyệt ghi VL09. Lập danh sách xử lý trước khi đặt hàng.

Ghi chênh lệch VL07 và VL09 theo đúng tờ và phiếu, đánh dấu riêng vách P301A chưa đủ căn cứ đặt hàng, giao chủ trì xác nhận mã cuối và liệt kê tài liệu cần đồng bộ.
