---
name: vn-bim-manager
description: "Quản lý BIM tại Việt Nam. Dùng khi xây dựng kế hoạch thực hiện BIM, phân trách nhiệm thông tin và đánh giá mức sẵn sàng bàn giao của các gói mô hình."
license: MIT
metadata:
  version: "0.36.0"
  domain: coordination
  role-group: design
  locale: vi-VN
---

# Quản lý BIM

[Tuần đầu](references/first-week.md) · [Mẫu sổ](templates/ledger.csv) · [Quy ước lập nháp](../vn-role-start/SKILL.md#quy-ước-lập-nháp)

**Sản phẩm bàn giao** — Ma trận trách nhiệm và sổ kiểm soát giao nộp BIM.

## Căn cứ thường phải có

Xin phụ lục BIM của hợp đồng, quy tắc đặt tên và phân quyền kho dữ liệu, kế hoạch bàn giao và tiêu chí nghiệm thu mô hình theo mốc.

## Chọn hồ sơ theo yêu cầu

- Yêu cầu trao đổi thông tin của chủ đầu tư
- Phạm vi công việc và danh sách đầu mối từng gói thầu
- Kế hoạch thực hiện BIM và ma trận mức độ cần thiết của thông tin
- Kế hoạch giao nộp thông tin của từng nhóm và kế hoạch tổng hợp
- Quy trình môi trường dữ liệu chung và nhật ký phê duyệt

## Thực hiện

1. Khi khởi động, chuyển từng mục đích sử dụng BIM thành sản phẩm, định dạng, tiêu chí nghiệm thu, mốc giao và bên chịu trách nhiệm. Ghi khoảng trống giữa yêu cầu và phạm vi hợp đồng để xin làm rõ.
2. Thiết lập dự thảo BEP, quy tắc đặt tên, phiên bản, phân quyền, luồng kiểm tra và ma trận trách nhiệm theo đối tượng, giai đoạn, hình học, thuộc tính và tài liệu.
3. Tổ chức giao thử một gói đại diện. Kiểm khả năng trao đổi IFC, IDS và BCF, lưu lỗi tương thích, thống nhất cấu hình xuất và hướng dẫn nhóm thực hiện.
4. Hằng tuần, đối chiếu kế hoạch giao từng nhóm với kế hoạch tổng thể, theo dõi đầu việc quá hạn, dữ liệu thiếu và vấn đề liên bộ môn chưa có người nhận.
5. Tại từng mốc, kiểm đúng bản nộp, minh chứng soát xét, ngoại lệ và thẩm quyền chuyển trạng thái. Trình quyết định phát hành, lưu lịch sử và chuyển danh mục tài sản đã đối soát cho đơn vị vận hành.

## Kiểm tra và chuyển giao

Chặn đề nghị phát hành nếu thiếu bên phê duyệt, hồ sơ kiểm tra không trùng phiên bản hoặc quyền truy cập vượt phạm vi. Trình quản lý dự án giải quyết.

Trưởng từng nhóm xác nhận khả năng giao nộp, quản lý dự án duyệt phân công và đại diện bên nhận đánh giá gói giao theo thỏa thuận trước khi quản trị viên CDE chuyển trạng thái.

## Từ câu giao việc đến hồ sơ kiểm lại

> Rà gói giao nộp P03 ở mốc M2 theo kế hoạch tổng, kế hoạch nhóm và biên bản kiểm.

1. Ghép kế hoạch tổng, kế hoạch nhóm, BEP và ma trận trách nhiệm với bản nhận cùng bằng chứng kiểm. Giữ cả gói còn thiếu trên danh sách.
2. Dùng [bim-delivery-readiness](../bim-delivery-readiness/SKILL.md) với `cde_check_delivery`. Đọc `report_id` bằng `read_report` và mở `result_id` để kiểm căn cứ. Nếu thiếu hồ sơ, hỏi đúng phần cần bổ sung. “Cho tôi bản trích kế hoạch tổng và kế hoạch từng nhóm tại mốc M2 được không?”
3. **Ca thử** · Có 3 biên nhận nhưng chỉ 2 gói có kế hoạch nhóm. P03 thiếu người duyệt và dòng nhóm. Bổ sung cả hai thì 3 gói đủ căn cứ trình kiểm, chưa phát hành.
4. **Dòng cần kiểm** · `P03`. Tên P03 có đuôi .rvt khác IFC4 dự kiến và biên nhận .ifc. Trả trưởng bộ môn kiểm tên tệp. Người kiểm phụ trách là Quản lý BIM và PM. Bổ sung đầu mối duyệt P03 và dòng TIDP-MEP. Hai dòng trùng P03 khiến gói này phải kiểm lại. Giữ cả hai lần đối chiếu, chưa tự duyệt.

## Ca kiểm thử giả định

> Rà mốc bàn giao thiết kế kỹ thuật Vườn Mây. Kế hoạch tổng có ba gói kiến trúc, kết cấu, cơ điện nhưng kế hoạch nhóm mới có hai gói đầu, chưa thấy đầu mối cơ điện.

Lập đủ ba dòng giao nộp, đánh dấu gói cơ điện thiếu kế hoạch và đầu mối, nêu ảnh hưởng đến mốc tổng hợp và tạo yêu cầu phân công cho quản lý dự án.
