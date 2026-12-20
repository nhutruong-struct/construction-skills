---
name: planning-lookahead
description: "Dùng khi cần rà tiến độ cập nhật theo WBS, tính đường găng và dự trữ, so sánh ngày dự báo với kế hoạch gốc, tìm việc có nguy cơ trượt khỏi kỳ nhìn trước."
license: MIT
metadata:
  version: "0.36.0"
  domain: schedule
  locale: vi-VN
---

# Kiểm tra tiến độ và cảnh báo chậm tiến độ

**Sản phẩm bàn giao** — Dự thảo dự báo ngày hoàn thành của phạm vi đã chọn, bảng đường găng và danh sách việc cần xác minh trong kỳ tới. Ghi rõ nguồn, lần sửa, kế hoạch gốc và ngày chốt.

## Chuẩn bị bản trích

1. Lấy bảng công việc từ bản xuất P6, MS Project hoặc Excel được phép dùng. Đối chiếu mã bản trích `source`, lần sửa `revision` và mã phiên bản kế hoạch gốc đã duyệt `baseline_id`. Ghép hai bảng theo mã việc, kiểm tra dòng thiếu hoặc trùng. Không đưa đường dẫn tệp vào dữ liệu.
2. Chọn tối đa 64 công việc chi tiết, gồm cả tiền nhiệm đã hoàn tất. Loại dòng tổng hợp. Giữ `activity_id` duy nhất, mã phân cấp công việc `wbs_id` (WBS) và các số 0 đầu mã. Mỗi mã dài 1–48 ký tự, bắt đầu bằng chữ Latin không dấu hoặc chữ số, có thể dùng `-`, `_` và dấu chấm phân đoạn. Phân biệt hoa thường.
3. Chốt số liệu đến **hết ngày** `data_date`. Lấy ngày thực tế từ nhật ký, biên bản bàn giao và số ngày còn lại từ người phụ trách. Không suy ngày còn lại chỉ từ phần trăm hoàn thành. Nhập ngày theo YYYY-MM-DD.
4. Xác nhận một lịch chung `calendar`. Trong `weekdays`, thứ Hai là 1, Chủ nhật là 7. Khai báo tối đa 128 ngày nghỉ trong `holidays`, kể cả những ngày ảnh hưởng đến so sánh quá khứ. Chọn `lookahead_days` từ 1 đến 42 ngày làm việc. Ngày chốt có thể là ngày nghỉ.

Mỗi dòng `activities` cần ngày bắt đầu và kết thúc gốc (`baseline_start`, `baseline_finish`), trạng thái cùng các trường dưới đây. Dùng `null` cho ngày thực tế chưa phát sinh.

| Trạng thái `status` | `actual_start` | `actual_finish` | `remaining_days` |
|---|---|---|---|
| `not_started` | null | null | 1–365 |
| `in_progress` | Ngày bắt đầu | null | 1–365 |
| `completed` | Ngày bắt đầu | Ngày kết thúc | 0 |

Trong `predecessors`, ghi tối đa 12 quan hệ kết thúc → bắt đầu (`relation` bằng `FS`) với mã tiền nhiệm `activity_id` và thời gian chờ `lag_days` từ 0 đến 365 ngày làm việc nguyên. Dùng `[]` cho việc đầu mạng. Ngày kết thúc được tính vào thời lượng. Nếu không có thời gian chờ, việc sau sớm nhất bắt đầu vào ngày làm việc kế tiếp.

## Tính và đọc kết quả

1. Kiểm tra mạng có đủ tiền nhiệm, không có vòng lặp. Gọi `planning_lookahead` với dữ liệu đã chuẩn hóa theo [ví dụ giả định](examples/case.json). Khi gặp `CYCLE`, `MISSING_PREDECESSOR`, `ACTUAL_FS_CONFLICT` hoặc `STATUS_CONFLICT`, đối chiếu lại mã việc, quan hệ, nhật ký và ngày chốt trước khi chạy lại. Không tự bỏ liên kết hoặc dịch ngày thực tế để khớp.
2. So `forecast_finish` với `baseline_finish` ở đầu báo cáo. Mỗi mốc là ngày kết thúc muộn nhất trên toàn bộ các dòng tương ứng. `finish_variance_days` dương là trễ, âm là sớm, tính theo ngày làm việc. `late_count` đếm cả việc đã xong trễ. Không cộng số ngày trễ của các việc để suy ra độ trễ toàn phạm vi.
3. Đọc `activities` theo phương pháp đường găng (CPM). Tính tiến từ ngày làm việc kế tiếp sau chốt và ngày đủ điều kiện muộn nhất do các tiền nhiệm quy định. `forecast_start` giữ ngày khởi công thực tế nếu đã bắt đầu. `early_start` là ngày sớm nhất làm **phần còn lại**. Tính lùi từ mốc cuối dự báo để tìm ngày bắt đầu và kết thúc muộn nhất (`late_start`, `late_finish`) không làm trượt mốc này.
4. Dự trữ toàn phần `float_days` bằng chênh lệch giữa ngày bắt đầu muộn và sớm. Dòng có dự trữ 0 nằm trên đường găng. `critical_path` trả một đường đại diện, chọn mã nhỏ nhất khi truy ngược gặp nhiều nhánh bằng nhau. Xem `critical_predecessors` để truy các nhánh găng còn lại. Việc đã xong giữ ngày thực tế, không tính dự trữ. Khi mọi việc hoàn tất, đường găng và danh sách công tác trong kỳ kế hoạch ngắn hạn đều rỗng.
5. Rà `lookahead` từ `window_start` đến hết `window_end`. Danh sách gồm việc còn lại có thể làm trong kỳ và việc lẽ ra đã đến lượt theo kế hoạch gốc nhưng bị đẩy ra sau kỳ. Tín hiệu `signal` ưu tiên lần lượt việc chuyển kỳ (`pushed_out`), trễ kết thúc (`finish_late`), trễ bắt đầu (`start_late`), găng (`critical`), rồi đúng hoặc sớm hạn (`on_track`).
6. Với từng việc, kiểm các tiền nhiệm chưa xong (`unfinished`) hoặc còn thời gian chờ (`lag`) trong `blockers`. Dòng đầu có ngày mở việc `release_date` muộn nhất. Kiểm cả các dòng cùng ngày. Dùng `recommendation` để soạn câu hỏi cho hiện trường, ghi người kiểm và hạn phản hồi trước khi đề nghị phương án bù. Một tiền nhiệm đang mở có thể vẫn đúng kế hoạch.

## Kiểm chứng và giới hạn

Trong ví dụ, chốt 30/07/2026, nghỉ giả định 31/07 và cuối tuần. Hai ngày trong kỳ kế hoạch ngắn hạn là 03–04/08. Thép `THEP-01` còn hai ngày, xong 04/08. Chờ trọn 05/08 nên nghiệm thu `NT-01` sớm nhất 06/08, chậm hai ngày làm việc so với 04/08. Nhánh cơ điện `MEP-01` cũng trễ hai ngày nhưng còn hai ngày dự trữ. Đối chiếu mốc này với bảng nguồn và xác nhận điều kiện bàn giao với người phụ trách.

Ngày gốc và ngày thực tế phải là ngày làm việc. Mọi ngày công việc phải nằm trong khoảng 3.660 ngày dương lịch trước hoặc sau ngày chốt. Công cụ dùng quan hệ hiện tại cho phần còn lại, dùng kế hoạch gốc để so sánh. Việc độc lập có thể được dự báo sớm hơn ngày gốc. Chưa xét mốc không thời lượng, nhiều lịch, ca lẻ, lag âm, quan hệ khác FS, ràng buộc cứng, giới hạn nguồn lực hoặc thi công vượt trình tự.

Khi hồ sơ vượt các giới hạn trên, chuyển cho kỹ sư tiến độ kiểm tra trên lịch đầy đủ. Kết quả chỉ áp dụng cho mạng đã cung cấp. Không quy trách nhiệm, kết luận quyền gia hạn, thay đổi baseline, sửa tệp P6/MS Project hay tự phát hành báo cáo.

## Từ lịch gốc đến kịch bản

Gói này kiểm tiến độ ngắn hạn bằng `planning_lookahead`. Khi cần nhập lịch, xem rủi ro hay so phương án tiến độ, chuyển sang [quy trình kiểm soát dự án](../project-controls/SKILL.md).

1. Dùng `schedule_import` cho bảng quan hệ FS đã chuẩn hóa. Xử lý cảnh báo trước khi chạy `schedule_cpm` theo lịch và ngày chốt. Với 480 phút/ngày, A–B–D dài 1.920 phút, C dự trữ 480 phút. D có hai quan hệ vào nhưng chỉ có một thời lượng. Dừng khi có vòng, thiếu lịch hoặc liên kết chưa hỗ trợ.
2. Với `planning_lookahead`, so phần việc còn lại và kỳ gần hạn. Không lấy lịch kế hoạch thay cho thực tế. Với MS Project, dùng `project_schedule_import` trên bản trích có lịch và mã công việc. Mã kết quả hai bộ nhập thuộc hai cấu trúc khác nhau.
3. Khi có phân bố, thử `schedule_risk` với mốc đích và hạt giống cố định. Cân nhắc `schedule_optimize` theo nhân lực, mặt bằng và chi phí. Đọc giới hạn tìm kiếm trước khi so phương án. Chuyển PM bản nháp và giữ lịch gốc.
