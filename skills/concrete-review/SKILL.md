---
name: concrete-review
description: "Dùng khi QS, BIM hoặc kỹ sư kết cấu cần bóc bê tông và cốp pha móng, cột, dầm, sàn Revit, thống kê thanh thẳng đã đo, so khối lượng hai bản và đối chiếu WBS, BOQ. Áp dụng cho khối hộp bê tông một vật liệu. Không thiết kế cốt thép."
license: MIT
metadata:
  version: "0.36.0"
  domain: qto
  locale: vi-VN
---

# Đo bóc khối lượng bê tông, cốp pha và cốt thép

## Giới hạn và cách chia lô

`revit_concrete_review` nhận tối đa 64 cấu kiện (`members`), 64 dòng kế hoạch (`plan`), 64 dòng mốc (`baseline`) và 256 thanh thẳng (`bars`). Chỉ đo khối hộp chữ nhật một vật liệu, cùng hệ trục.

Chia theo tầng hay nhóm cấu kiện độc lập. Giữ các khối tiếp xúc và thanh thuộc cùng cấu kiện trong một lượt. Khi gộp cùng tài liệu và lần sửa, đối chiếu Mark, ID thanh và mặt tiếp giáp ở ranh lô. Nếu chưa kiểm được mặt tiếp xúc liên lô thì để riêng phần cốp pha đó. Chỉ cộng m³ và m² theo từng loại sau khi loại trùng.

## Trình tự kiểm

1. Nhận ranh giới lô, tài liệu, lần sửa, ngày chốt và quy tắc đo. Với Revit đang mở, dùng RevitBridge để ghim đúng PID và tài liệu, chỉ đọc các ID đã giao. Với bản trích đã có, làm việc ngoại tuyến. Khi chưa xác định nguồn, hỏi người giao việc về bản chốt.
2. Thu từng Mark, ID, Type, Category và ID tầng tham chiếu. Với dầm, đọc Reference Level nếu LevelId không hợp lệ. Cao độ hình học lấy từ đỉnh thực. Mỗi khối đặc phải có sáu mặt phẳng, mỗi mặt một vòng bốn cạnh thẳng theo thứ tự, chung hệ trục XYZ và mm nguyên. Cần đủ Volume, thể tích khối và thể tích vật liệu bê tông cùng độ chính xác. Dừng ở dòng thiếu dữ liệu hoặc sàn nhiều lớp. Không suy thể tích từ hộp bao.
3. Gọi `revit_concrete_review` cho lô đã trích. Đối chiếu mặt tiếp xúc với phạm vi cốp pha theo hợp đồng. Bộ tính lấy bốn mặt bên cho cột và móng, hai bên dài cùng đáy cho dầm, đáy cùng bốn cạnh cho sàn. Trừ mặt áp sát trong phạm vi đó. Nếu biện pháp đổ, trình tự thi công hoặc quy tắc hợp đồng khác, chuyển QS rà riêng.
4. Chỉ nhập từng thanh thẳng đã kiểm ID chủ, đường kính danh nghĩa, chiều dài và hai đầu đường tim. Khi thiếu dữ liệu thép, `bars=[]` có nghĩa là chưa thống kê. Khối lượng lý thuyết dùng 7.850 kg/m³, làm tròn 0,001 kg từng thanh. Không suy ra số thanh, neo, nối hoặc hao hụt.
5. Ghép một dòng WBS và BOQ theo mỗi Mark. Tạm tính bê tông và cốp pha, để riêng tiền thép. Cảnh báo trễ dùng ngày lịch và giả thiết công việc còn mở. So bản chốt cùng tài liệu bằng Mark ổn định, cùng đơn vị và quy tắc đo. Dừng khi đổi mã không có bảng nối.
6. Bàn giao số đo, khoản chênh, nguồn giá, dữ liệu còn thiếu và người cần kiểm. Giữ `review_required`. Không ghi vào mô hình hoặc phát hành hồ sơ.

[Ví dụ đầu vào và kết quả](examples/case.json) dùng hình học thử, đơn giá và tiến độ giả định.
