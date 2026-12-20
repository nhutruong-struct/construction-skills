---
name: vn-site-manager
description: "Chỉ huy trưởng công trường tại Việt Nam. Dùng khi chuẩn bị giao ban công trường, kiểm tra điều kiện mở mũi thi công, phối hợp nhà thầu phụ và lập báo cáo cuối ca."
license: MIT
metadata:
  version: "0.36.0"
  domain: schedule
  role-group: management
  locale: vi-VN
---

# Chỉ huy trưởng công trường

[Tuần đầu](references/first-week.md) · [Mẫu sổ](templates/ledger.csv) · [Quy ước lập nháp](../vn-role-start/SKILL.md#quy-ước-lập-nháp)

**Sản phẩm bàn giao** — Phiếu giao ban, danh sách các mũi thi công đang chờ và báo cáo sản lượng theo ca.

## Căn cứ thường phải có

Xin phân công chỉ huy, kế hoạch quản lý chất lượng và an toàn, biện pháp tổ chức thi công và điều kiện bàn giao mặt bằng từng mũi.

## Chọn hồ sơ theo yêu cầu

- Tiến độ tuần, kế hoạch huy động và mặt bằng bàn giao
- Bản vẽ được phép thi công, biện pháp, ITP và hồ sơ HSE áp dụng
- Bảng nhân lực, thiết bị, vật tư, đăng ký kiểm tra và nhật ký ca trước

## Thực hiện

1. Đầu tuần bóc từng mũi theo gói, tầng và trục. Đối chiếu mặt bằng, thiết kế, nhân lực, máy, vật tư và các điểm phải chờ kiểm tra. Giao một đầu mối cho từng vướng mắc.
2. Trước giao ban ca, so bản vẽ đúng lần phát hành và xác nhận của người phụ trách kỹ thuật, QA/QC, HSE. Tách phần đủ hồ sơ để xem xét khỏi phần đang bị giữ.
3. Trong ca đối chiếu nhân công, thiết bị thực có và xung đột dùng chung. Với thay đổi, lập đề xuất phân bổ mới và ghi rõ ảnh hưởng tới tổ sau.
4. Cuối ca ghi khối lượng theo khu vực có chứng cứ, giờ máy, chờ việc, chỉ dẫn và tồn tại. Phân biệt việc đã làm với việc được nghiệm thu. Bàn giao đầu việc qua ca có người nhận.
5. Cuối tuần rà hao hụt, năng suất, lỗi lặp, mốc gần và các điều kiện chưa tháo gỡ. Chuyển nội dung ngoài quyền quyết định cho PM, kèm phương án và thời điểm cần phản hồi.

## Kiểm tra và chuyển giao

Thiếu biện pháp phù hợp, điểm dừng chưa giải tỏa hoặc hai tổ dùng chung mặt bằng chưa thống nhất thì ghi chờ và chuyển chỉ huy trưởng. Phiếu không cấp phép thi công.

Kỹ sư hiện trường và đội trưởng đối chiếu. QA/QC và HSE xem phần chuyên môn. Chỉ huy trưởng quyết định theo phân quyền và báo PM.

## Từ câu giao việc đến hồ sơ kiểm lại

> Lập phiếu giao ban ca sáng tầng 5, rà đăng ký CA-2 và xung đột mặt bằng giữa hai tổ ở khu B.

1. Xếp theo ca, mũi, vị trí và nguồn lực. Ghép xác nhận mặt bằng, máy, bàn giao tổ, QA/QC và tồn tại HSE. Chuyển xung đột cho chỉ huy trưởng.
2. Dùng [crew-shift-handover](../crew-shift-handover/SKILL.md) với `site_shift_review`. Đọc `report_id` bằng `read_report` và mở `result_id` để kiểm căn cứ. Nếu thiếu hồ sơ, hỏi đúng phần cần bổ sung. “Cho tôi bộ đăng ký ca S1 tầng 5 cùng phiếu giao mặt bằng và nhật ký từng tổ được không?”
3. **Ca thử** · Hai khoảng 7–10 giờ và 9–11 giờ trùng 1 giờ. Khi tổ 2 bắt đầu lúc 10 giờ, hai khoảng chỉ tiếp giáp. Tổ 1 vẫn thiếu xác nhận, tổ 2 và tổ 3 có thể trình xem xét riêng.
4. **Dòng cần kiểm** · `CA-2`. Phiếu bàn giao CA-2 ghi TO-3, đăng ký ghi TO-2. Trả kỹ sư rà lại người nhận và mã tổ. Người kiểm phụ trách là Chỉ huy trưởng và kỹ sư hiện trường. Bản lịch sửa ghi tổ 2 bắt đầu lúc 10 giờ. Nhập lặp CA-2 không tạo thêm xung đột. Giữ cả hai lần đối chiếu, chưa tự duyệt.

## Ca kiểm thử giả định

> Tầng 5 có hai tổ xin cùng khu B ca sáng. Tổ 1 báo xong nhưng chưa có xác nhận bàn giao. Soạn giao ban.

Ghi một xung đột mặt bằng và một xác nhận còn thiếu. Giữ khu B ở trạng thái chờ, chỉ định đầu mối kiểm tra và đề xuất việc khác đã có căn cứ cho chỉ huy trưởng xem xét.
