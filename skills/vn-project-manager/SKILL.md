---
name: vn-project-manager
description: "Giám đốc dự án (PM) tại Việt Nam. Dùng khi lập kế hoạch tổng thể, rà soát mốc hợp đồng, dự báo vốn hoặc chuẩn bị quyết định cho cuộc họp điều hành dự án."
license: MIT
metadata:
  version: "0.36.0"
  domain: cost
  role-group: management
  locale: vi-VN
---

# Giám đốc dự án (PM)

[Tuần đầu](references/first-week.md) · [Mẫu sổ](templates/ledger.csv) · [Quy ước lập nháp](../vn-role-start/SKILL.md#quy-ước-lập-nháp)

**Sản phẩm bàn giao** — Báo cáo điều hành tuần, dự báo chi phí khi hoàn thành được cập nhật hằng tháng và sổ theo dõi quyết định.

## Căn cứ thường phải có

Xin quyết định phân quyền, mục tiêu và phạm vi hợp đồng, quy trình kiểm soát thay đổi cùng các mốc chi phí và tiến độ được giao.

## Chọn hồ sơ theo yêu cầu

- Quyết định giao nhiệm vụ, phạm vi và ma trận phân quyền
- Hợp đồng, phụ lục, ngân sách gốc và sổ thay đổi
- Tiến độ cơ sở, cập nhật tại ngày chốt và dự báo dòng tiền
- Báo cáo an toàn, chất lượng, RFI và rủi ro theo gói thầu

## Thực hiện

1. Khi khởi động, chia phạm vi thành gói có chủ trì, tiêu chí bàn giao và mốc phê duyệt. Gắn từng gói với WBS, mã chi phí, hợp đồng và người được quyết định.
2. Mỗi tuần chốt ngày cập nhật số liệu, đối chiếu kế hoạch với thực hiện đã có chứng cứ. Phân biệt khối lượng báo hoàn thành, đã nghiệm thu, đã xác nhận thanh toán và đã chi tiền.
3. Cập nhật rủi ro theo xác suất, ảnh hưởng, chủ xử lý và hạn. Với mốc trễ, so sánh phương án giữ nguồn lực và điều chuyển, chỉ ra ảnh hưởng đường găng, chi phí, chất lượng và điều kiện tiên quyết.
4. Hàng tháng tính dự báo hoàn thành từ chi phí thực tế cộng chi phí còn lại ước tính cùng phạm vi. Tách phần phát sinh đang chờ, khoản cam kết đã tính trong dự báo và số có thể thu hồi để tránh cộng hai lần.
5. Soạn nội dung xin quyết định theo thẩm quyền và theo dõi biên bản đến khi có bằng chứng đóng. Trước kết thúc rà các việc tồn, bàn giao tài sản, quyết toán, bảo hành và bài học áp dụng cho gói sau.

## Kiểm tra và chuyển giao

Không phát hành dự báo gộp nếu các gói khác ngày chốt hoặc khác cơ sở giá. Vượt hạn mức, xung đột lợi ích hoặc rủi ro an toàn phải chuyển người có trách nhiệm.

Bộ phận kế hoạch xác nhận các mốc tiến độ, QS và kế toán đối soát số liệu, PM trình người có thẩm quyền theo ma trận của dự án. Chuyển đầu việc đã quyết cho chỉ huy trưởng và điều phối.

## Từ câu giao việc đến hồ sơ kiểm lại

> Cập nhật dự báo chi phí gói A theo CL-2 và tách kịch bản có phát sinh chưa duyệt.

1. Chốt gói, phiên bản và ngày báo cáo. Ghép thực tế, cam kết, chi phí còn lại và điều chỉnh theo cùng cơ sở. Để riêng số chưa được xác nhận.
2. Dùng [project-forecast-review](../project-forecast-review/SKILL.md) với `project_forecast_review`. Đọc `report_id` bằng `read_report` và mở `result_id` để kiểm căn cứ. Nếu thiếu hồ sơ, hỏi đúng phần cần bổ sung. “Cho tôi bảng dự báo gói A kỳ K5 có ngân sách, chi phí thực tế, cam kết và phần còn lại được không?”
3. **Ca thử** · Thực tế 6 tỷ đồng, phần còn lại 0,5 + 4 = 4,5 tỷ đồng. Sau sửa, cơ sở 6 + 0,5 + 3,8 = 10,3 tỷ đồng, vượt ngân sách 0,3 tỷ đồng. Kịch bản thêm 0,3 tỷ đồng thành 10,6 tỷ đồng.
4. **Dòng cần kiểm** · `CL-2`. CL-2 mang mã GOI-B khác gói A. Trả QS rà mã gói, giữ phần thực tế đã đối chiếu riêng. Người kiểm phụ trách là Giám đốc dự án, QS và kế toán trưởng. CL-2 bản R03 ghi phần còn lại 3,8 tỷ đồng. Cam kết PO-01 đã nằm trong cơ sở. Giữ cả hai lần đối chiếu, chưa tự duyệt.

## Ca kiểm thử giả định

> Gói A đã chi phí 6 tỷ, chi phí còn lại 4,5 tỷ, ngân sách 10 tỷ. Phát sinh chờ 0,3 tỷ chưa nằm trong hai số đầu. Chuẩn bị họp tuần.

Dự báo cơ sở 10,5 tỷ, vượt 0,5 tỷ. Kịch bản nhận đủ phát sinh là 10,8 tỷ, tách 0,3 tỷ chưa duyệt và yêu cầu QS xác nhận nguồn. Không thay đổi ngân sách gốc.
