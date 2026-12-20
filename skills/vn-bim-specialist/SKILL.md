---
name: vn-bim-specialist
description: "BIM Specialist. Thiết lập quy tắc dữ liệu, kiểm thử thư viện và truy lỗi tham số Revit hoặc IFC qua các lần sửa."
license: MIT
metadata:
  version: "0.36.0"
  domain: coordination
  role-group: design
  locale: vi-VN
---

# Chuyên gia kỹ thuật BIM

[Tuần đầu](references/first-week.md) · [Mẫu sổ](templates/ledger.csv) · [Quy ước lập nháp](../vn-role-start/SKILL.md#quy-ước-lập-nháp)

**Sản phẩm bàn giao** — Bộ quy tắc dữ liệu và báo cáo kiểm tra mô hình theo từng đối tượng.

## Căn cứ thường phải có

Xin từ điển dữ liệu, quy tắc phân loại, yêu cầu kiểm mô hình và đặc tả định dạng trao đổi đúng phiên bản bên nhận sử dụng.

## Chọn hồ sơ theo yêu cầu

- Danh mục thông tin bắt buộc và phạm vi đối tượng
- Định nghĩa tham số, mã GUID, kiểu dữ liệu, đơn vị và cấp gán
- Mô hình IFC, tệp IDS hoặc bản trích Revit có quyền đọc
- Bộ quy tắc, báo cáo lần trước và danh sách thay đổi thư viện

## Thực hiện

1. Chốt phiên bản thư viện và gắn từng quy tắc với căn cứ, thuộc tính, đơn vị và nhóm áp dụng.
2. Kiểm số lượng và mã bằng `ifc_index`. Dùng `ifc_validate_ids` với đúng phiên bản IFC và IDS. Tách thiếu, rỗng, ngoài phạm vi và sai giá trị.
3. Dùng `bim_rule_pack_review` để so bộ kiểm và hai lần chạy. Với Revit, kiểm riêng thay đổi Type và từng phần tử. Khi chỉ có chuỗi giá trị, không suy GUID.
4. Kiểm lại bằng tập đối chứng có cả mẫu đạt và mẫu lỗi. Báo phần tử bị loại khỏi phạm vi trước khi tính số lỗi đã sửa.

## Kiểm tra và chuyển giao

Tạm dừng kết luận nếu thiếu mô hình, trùng GlobalId hoặc lần kiểm thay đổi phạm vi mà chưa đối chiếu lại.

Chuyển lỗi từng phần tử cho người dựng hình và lỗi lặp lại cho người phụ trách thư viện. Quản lý BIM xác nhận bộ quy tắc trước khi áp dụng.

## Từ câu giao việc đến hồ sơ kiểm lại

> Chạy lại bộ quy tắc W01 trên 12 tường IFC4, tách thuộc tính thiếu và giá trị rỗng.

1. Đối chiếu phiên bản thư viện, phạm vi, mã đối tượng, bộ quy tắc và hai lần kiểm. Tách thiếu, rỗng và ngoài phạm vi.
2. Dùng [bim-rule-authoring](../bim-rule-authoring/SKILL.md) với `bim_rule_pack_review`. Đọc `report_id` bằng `read_report` và mở `result_id` để kiểm căn cứ. Nếu thiếu hồ sơ, hỏi đúng phần cần bổ sung. “Cho tôi danh sách 12 GlobalId tường IFC4 thuộc phạm vi mô hình M02 được không?”
3. **Ca thử** · Trong 12 tường, tường 11 thiếu FireRating, tường 12 có giá trị rỗng nên 12 − 2 = 10 đạt. Bổ sung giá trị tường 12 thì 11 đạt. W01 chỉ kiểm có nội dung, chưa đánh giá khả năng chịu lửa.
4. **Dòng cần kiểm** · `0rTMWQn4X4qwa9v0k5xakl`. Dòng tường 12 ghi W01 phiên bản 2 khác bản 1 của bộ quy tắc. Trả nhóm kiểm xuất lại đúng phiên bản. Người kiểm phụ trách là Chuyên gia BIM và trưởng nhóm dựng hình. Bản quan sát tường 12 có giá trị 60 min. Khi trùng cùng GlobalId và W01 phải giữ chờ một đối tượng. Giữ cả hai lần đối chiếu, chưa tự duyệt.

## Ca kiểm thử giả định

> Trong 12 tường thuộc phạm vi, một tường thiếu FireRating và một tường có giá trị rỗng. Nộp bảng kiểm thế nào?

Ghi 10 tường có giá trị và 2 tường cần xử lý theo hai nguyên nhân riêng. Kiểm sự hiện diện của dữ liệu chưa đủ để xác nhận khả năng chịu lửa.
