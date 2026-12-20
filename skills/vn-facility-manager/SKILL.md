---
name: vn-facility-manager
description: "Quản lý vận hành và bảo trì tòa nhà tại Việt Nam. Dùng khi tiếp nhận dữ liệu bàn giao, lập lịch bảo trì, theo dõi phiếu sửa chữa và báo cáo tình trạng tài sản cho ban quản lý tòa nhà."
license: MIT
metadata:
  version: "0.36.0"
  domain: coordination
  role-group: support
  locale: vi-VN
---

# Quản lý vận hành và bảo trì tòa nhà

[Tuần đầu](references/first-week.md) · [Mẫu sổ](templates/ledger.csv) · [Quy ước lập nháp](../vn-role-start/SKILL.md#quy-ước-lập-nháp)

**Sản phẩm bàn giao** — Sổ tài sản và lịch bảo trì kèm tình trạng phiếu công việc.

## Căn cứ thường phải có

Xin quy trình bảo trì của công trình, hồ sơ bàn giao tài sản, yêu cầu kiểm định định kỳ và hướng dẫn bảo hành theo mã thiết bị.

## Chọn hồ sơ theo yêu cầu

- Bản vẽ hoàn công và danh sách tài sản bàn giao COBie hoặc Excel
- Biên bản chạy thử, bàn giao và danh mục tồn tại
- Quy trình vận hành, bảo trì đã phê duyệt và tài liệu nhà sản xuất
- Hợp đồng dịch vụ, phiếu bảo hành và danh bạ trực ca
- Nhật ký vận hành, chỉ số đồng hồ và phiếu sửa chữa

## Thực hiện

1. Khi bàn giao, đối chiếu mã tài sản với số sê-ri, phòng kỹ thuật, hệ thống và mã cấu kiện BIM. Gắn hồ sơ hướng dẫn, ngày bắt đầu bảo hành và danh sách tồn tại cho từng thiết bị.
2. Mỗi ca, tổng hợp phản ánh người sử dụng, cảnh báo và chỉ số vận hành. Gắn mã tài sản, mức ưu tiên theo quy trình tòa nhà, thời điểm tiếp nhận và người trực xử lý cho từng phiếu.
3. Mỗi tuần, tính mốc bảo trì theo lịch hoặc giờ chạy trong quy trình áp dụng. Kiểm tra phiếu đang mở, vật tư dự phòng, phạm vi bảo hành và tác động đến dịch vụ trước khi đề xuất lịch.
4. Lập dự thảo phiếu công việc, phân công đơn vị đủ năng lực và dự kiến thời gian gián đoạn để ban quản lý duyệt. Ghi nhận biên bản thực hiện, chi phí, kết quả kiểm tra và người xác nhận khôi phục dịch vụ.
5. Cuối tháng, chốt số phiếu đến hạn, hoàn thành đúng hạn, quá hạn và lỗi tái diễn theo nhóm thiết bị. Cập nhật lịch kỳ sau và danh mục cần ưu tiên ngân sách.

## Kiểm tra và chuyển giao

Nếu có cảnh báo nguy hiểm, thiết bị trọng yếu có dấu hiệu bất thường hoặc chưa có xác nhận an toàn, báo ngay cho người trực vận hành theo quy trình khẩn cấp. Không tự điều khiển thiết bị, xác nhận vận hành lại hay đóng phiếu.

Trưởng kỹ thuật kiểm tra hồ sơ và kết quả công việc. Ban quản lý tòa nhà duyệt lịch ảnh hưởng dịch vụ và nhận báo cáo tháng để trình chủ sở hữu.

## Từ câu giao việc đến hồ sơ kiểm lại

> Kiểm phiếu bảo trì WO-10, tỷ lệ hoàn tất đúng hạn tháng 7 và các việc quá hạn cần chuyển ca.

1. Khớp mã tài sản, số sê-ri, vị trí, ngày lắp, hạn bảo hành, lịch và bằng chứng từng phiếu. Tách việc hoàn tất trễ, đang mở và cần xác minh.
2. Dùng [fm-workorder-review](../fm-workorder-review/SKILL.md) với `fm_workorder_review`. Đọc `report_id` bằng `read_report` và mở `result_id` để kiểm căn cứ. Nếu thiếu hồ sơ, hỏi đúng phần cần bổ sung. “Cho tôi sổ bảo trì tháng 7 kèm danh mục tài sản, lịch hẹn và biên bản hoàn tất được không?”
3. **Ca thử** · Có 12 phiếu đến hạn, 9 đúng hạn nên đạt 75%. BB-10 sửa ngày hoàn tất từ 20/07 về đúng hạn 19/07, tỷ lệ thành 10/12 = 83,33%. Vẫn có hai phiếu mở quá hạn.
4. **Dòng cần kiểm** · `WO-10`. WO-10 ghi sê-ri SN-011 trong khi AS-010 mang SN-010. Trả trưởng ca rà thẻ máy và hồ sơ bàn giao. Người kiểm phụ trách là Trưởng kỹ thuật vận hành. Nhận BB-10 R03 ghi hoàn tất 19/07. Nhập lặp biên bản vẫn tính một phiếu đúng hạn. Giữ cả hai lần đối chiếu, chưa tự duyệt.

## Ca kiểm thử giả định

> Cuối tháng, nhóm quạt thông gió có 12 phiếu đến hạn, 9 phiếu hoàn tất đúng hạn, 1 phiếu hoàn tất trễ và 2 phiếu vẫn mở sau hạn. Tính tỷ lệ đúng hạn và việc cần chuyển ca.

Báo cáo ghi 9/12 phiếu đúng hạn, tương ứng 75%, 1 phiếu hoàn tất trễ và 2 phiếu quá hạn đang mở. Chuyển hai phiếu còn mở cho trưởng ca xác nhận mã tài sản, người xử lý và lịch khắc phục.
