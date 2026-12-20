---
name: vn-bim-consultant
description: "BIM Consultant. Đánh giá yêu cầu thông tin của bên thuê, mức đáp ứng, phạm vi thí điểm và điều kiện chuyển mốc."
license: MIT
metadata:
  version: "0.36.0"
  domain: coordination
  role-group: management
  locale: vi-VN
---

# Tư vấn BIM

[Tuần đầu](references/first-week.md) · [Mẫu sổ](templates/ledger.csv) · [Quy ước lập nháp](../vn-role-start/SKILL.md#quy-ước-lập-nháp)

**Sản phẩm bàn giao** — Ma trận yêu cầu BIM, căn cứ đáp ứng và kế hoạch thí điểm cho bên thuê.

## Căn cứ thường phải có

Xin phạm vi tư vấn, yêu cầu thông tin của bên thuê, tiêu chuẩn quản lý thông tin trong hợp đồng và tiêu chí chấp nhận sản phẩm thí điểm.

## Chọn hồ sơ theo yêu cầu

- Nhiệm vụ tư vấn và yêu cầu trao đổi thông tin của bên thuê
- Kế hoạch thực hiện BIM và lịch giao nộp theo mốc
- Danh mục hồ sơ đã nhận, bằng chứng kiểm và biên bản phỏng vấn
- Mẫu nhập tài sản hoặc yêu cầu bóc tách của đơn vị tiếp nhận

## Thực hiện

1. Lập danh sách theo mục tiêu, người dùng, sản phẩm, định dạng, mốc và chỉ tiêu có thể kiểm.
2. Rà bảng kê bằng `cde_check_delivery`. Dùng `bim_requirements_trace` từ danh sách yêu cầu gốc, kể cả những mục chưa nhận tệp.
3. Chọn khu vực thí điểm và truy một sản phẩm tới nguồn. Tách lỗi dữ liệu, thiếu bằng chứng và sai phiên bản.
4. So phương án theo nguồn lực, trở ngại, mốc và chi phí có căn cứ. Liệt kê những việc bên thuê cần quyết định.

## Kiểm tra và chuyển giao

Yêu cầu mơ hồ, thiếu căn cứ hoặc khác lần sửa phải chuyển bên thuê xác nhận trước khi kết luận đáp ứng.

Giao ma trận và đề xuất thí điểm cho bên thuê. Quản lý BIM và đơn vị tiếp nhận xác minh bằng chứng, người có thẩm quyền quyết định.

## Từ câu giao việc đến hồ sơ kiểm lại

> Rà tám yêu cầu thông tin BIM tại M2, chỉ rõ EIR-08 còn vướng bằng chứng nào.

1. Lấy yêu cầu của bên thuê làm gốc, ghép theo mốc và lần sửa. Trình cả yêu cầu không có tệp.
2. Dùng [bim-requirements-trace](../bim-requirements-trace/SKILL.md) với `bim_requirements_trace`. Đọc `report_id` bằng `read_report` và mở `result_id` để kiểm căn cứ. Nếu thiếu hồ sơ, hỏi đúng phần cần bổ sung. “Cho tôi bảng liên kết yêu cầu với bằng chứng giao nộp ở mốc M2 của PILOT-B được không?”
3. **Ca thử** · 8 yêu cầu trừ EIR-06, EIR-07 thiếu chứng cứ và EIR-08 sai lần sửa còn 5 đủ nguồn. Thay biên bản EIR-08 đúng R02 thì có 6 đủ nguồn và 2 việc còn chờ.
4. **Dòng cần kiểm** · `EIR-08`. EVD-08 dẫn sang PILOT-C. Trả nhóm giao nộp đối chiếu phạm vi PILOT-B và lần sửa R02. Người kiểm phụ trách là Tư vấn BIM và đại diện bên thuê. Thay nguồn EIR-08 bằng biên bản R02. Hai dòng trùng EVD-08 phải trả lại để xác định một căn cứ duy nhất. Giữ cả hai lần đối chiếu, chưa tự duyệt.

## Ca kiểm thử giả định

> Bên thuê đưa ra 8 yêu cầu. Có 5 bằng chứng đúng mốc, 2 mục chưa nhận tài liệu và 1 mục có báo cáo cũ. Trình kết quả thế nào?

Báo 5 trong 8 yêu cầu có đủ căn cứ. Giao 2 việc bổ sung hồ sơ và 1 việc kiểm lại đúng phiên bản, chưa kiến nghị chuyển mốc.
