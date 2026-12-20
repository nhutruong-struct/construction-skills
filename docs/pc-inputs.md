# Chốt khối lượng và dự báo nhân lực theo tuần

[Bài toán nghiệp vụ](project-controls-plan.md) · [Dữ liệu mẫu và thứ tự gọi](../examples/workbench/pc.py) · [Kiểm thử](../tests/test_pc_review.py)

Chốt cuối ngày theo giờ địa phương. Trước khi ghép, kỹ sư tiến độ xác nhận dự án, mã công việc ổn định, phiên bản, kỳ báo cáo và bản cơ sở. QS xác nhận khối lượng và đơn vị. QA/QC xác nhận biên bản. Chỉ huy trưởng kiểm tra quân số, mặt bằng và điều kiện thi công. Báo cáo là bản nháp để người có thẩm quyền xem xét.

## Chạy một ca

Trong [mẫu giả định](../examples/workbench/pc.py), hàm `sources()` trả tám gói JSON để đăng ký vào kho dự án cục bộ. Hàm `requests()` cho biết các đối số mẫu. `cases()` còn có kết quả trung gian giả định để chạy độc lập từng lệnh. Khi làm thành chuỗi, thay từng mã mẫu bằng `result_id` trả về từ chính lần chạy đó.

| Lệnh | Nguồn JSON cần đăng ký | Kết quả bước trước cần ghép |
|---|---|---|
| `project_schedule_import` | `source_id` cho Tasks | Không |
| `progress_quantity_track` | `boq_links_id` cho Quantities, `plan_by_day_id` cho PlanByDay, `daily_id` cho Progress, `accepted_id` cho Accepted | `schedule_id` |
| `labor_capacity_review` | `resources_id` cho Resources, `assignments_id` cho Assignments | `schedule_id`, `progress_id` |
| `schedule_update_review` | `options_id` cho Options có lịch Shifts | `schedule_id`, `progress_id`, `labor_id` |
| `project_controls_report` | Dùng bốn kết quả cùng kỳ | `schedule_id`, `progress_id`, `labor_id`, `forecast_id` |

Ví dụ dưới đây là một gói nhật ký có một phiếu. Giữ toàn bộ `scope` giống nhau cho các gói trong lần chốt, kể cả lịch. Trường `period_start` mở đầu kỳ phân tích. Các bảng khối lượng phải gồm cả số phát sinh từ đầu công việc đến `as_of` để tính lũy kế. `revision` nhận diện bộ hồ sơ chốt. `Revision` ở từng dòng nhận diện lần sửa của chứng từ.

```json
{
  "scope": {
    "project": "DEMO", "revision": "R03", "baseline_id": "BL01",
    "period_start": "2026-07-20", "as_of": "2026-07-24", "utc_offset": "+07:00"
  },
  "table": "Progress",
  "history_mode": "period",
  "rows": [
    {
      "TaskUID": "001", "BOQ": "W01", "Area": "B", "Unit": "m²",
      "Day": "2026-07-20", "Shift": "S1", "Ticket": "T20", "Revision": "A",
      "Mode": "delta", "Gross": 32, "Rework": 4
    }
  ]
}
```

Phiếu trên đóng góp 28 m² mới trong kỳ. Mã hồ sơ dùng chuỗi văn bản, giữ cả số 0 đầu. Ngày dùng `YYYY-MM-DD`. Giờ dùng văn bản `HH:MM` cùng ngày, cuối ca sau đầu ca. Số không âm dùng dấu chấm thập phân, tối đa 12 chữ số nguyên và 6 chữ số sau dấu chấm. Cờ nhận `true` và `false` hoặc `1` và `0`. Dùng `rows: []` cho bảng chưa có phiếu. Khi thiếu đường cơ sở, để `baseline_id` là `null` trong tất cả gói và giữ trống ngày cơ sở.

### Phạm vi từng bảng khối lượng

Khai `history_mode` cạnh `table` ở mỗi gói `PlanByDay`, `Progress` và `Accepted`, kể cả khi dùng `table_id` trỏ đến CSV hoặc XLSX. Giữ `Mode: "delta"` trên từng phiếu sản lượng và biên bản. Trường này cho biết lượng phát sinh của một dòng. `history_mode` cho biết các dòng trong **bảng** bao phủ khoảng nào.

- `period` chỉ tính phát sinh từ `period_start` đến hết `as_of`. Dùng `period_planned`, `period_actual`, `period_rework`, `period_accepted` để xem từng phần. Các dòng `period_quantity` chưa được đưa lên biểu đồ lũy kế. Khi nhật ký chỉ có phát sinh, chưa tính được lượng còn lại và số giờ cần để hoàn thành.
- `full` khai đã cung cấp toàn bộ lịch sử từ đầu công việc. Khi việc đã bắt đầu trước kỳ, đối chiếu chứng từ trước kỳ và ngày bắt đầu thực tế của nhật ký. Thiếu phiếu ca theo kế hoạch cũng phải kiểm lại. Nếu chưa đủ căn cứ, xem `history_gap` hoặc `missing_shift` và mã nguồn trên dòng tương ứng. Dòng còn đủ căn cứ ở bảng khác hoặc công việc khác vẫn được kiểm riêng.
- Với gói cũ chưa khai, công cụ đối chiếu ngày bắt đầu và các phiếu có trong hồ sơ. Thiếu cả mốc bắt đầu lẫn khai báo thì giữ lũy kế chờ xác minh. Khai giá trị ngoài hai lựa chọn trên bị từ chối với mã `PC_BAD_HISTORY_MODE`.

Kỹ sư tiến độ và QS cần kiểm tính đầy đủ của lịch sử tại nguồn. Phép kiểm ngày không phát hiện được mọi chứng từ bị bỏ sót nếu cả kế hoạch và nhật ký đều mất cùng một ca. Xem [ca chuyển kỳ W30 → W31](evidence-period.md). Bản hiện tại chưa tự nối bản chốt trước với bảng phát sinh.

### Chọn nguồn bảng

- **JSON** dùng `rows` như mẫu. Có thể thêm `expected_rows` để kiểm số dòng đầu vào, kể cả dòng tổng hợp.
- **CSV hoặc XLSX** đăng ký tệp riêng rồi thay `rows` bằng `"table_id":"tasks-r03"` trong gói JSON của bảng. Có thể thêm `"columns":{"TaskUID":"Unique ID","Name":"Task Name"}` để ghép tên chuẩn với tiêu đề thực tế. Dùng CSV UTF-8 phân cách bằng dấu phẩy hoặc tệp Excel một trang tính hiện, chỉ có giá trị, một hàng tiêu đề. Tách mỗi bảng thành một tệp. Loại công thức trên bản xuất, không dùng ô gộp, hàng hoặc cột ẩn hay liên kết ngoài. Giữ giờ ca dưới dạng văn bản.
- **Project XML** chỉ dùng cho Tasks. Đăng ký bản xuất XML UTF-8 làm `table_id`. Dùng vùng tên `http://schemas.microsoft.com/project`. Nếu có cơ sở, thêm `"baseline_index":0` hoặc số tương ứng từ 0 đến 10 đã kiểm tra. Đối chiếu `StatusDate` khi có. Bộ đọc chặn DTD, chỉ lấy mã và thuộc tính cơ bản của công việc cùng phần ngày của các mốc. Phải kiểm riêng ngày nghỉ, phân công, quan hệ và trường tùy biến. Không nhận MPP, không ghi lại tệp Project.

Giới hạn mỗi bảng là 3.000 dòng. Nguồn Excel và CSV có giới hạn 8 MiB, XML có giới hạn 4 MiB. Chia báo cáo theo khu vực khi vượt giới hạn xuất. `source_row` đếm dòng dữ liệu có nội dung từ 1, bỏ qua tiêu đề. Giữ bản xuất gốc để truy vết.

## Các cột

Khóa công việc chi tiết **K** gồm đủ `TaskUID`, `BOQ`, `Area` và `Unit`. Mỗi bảng có thể thêm `Project` trùng mã dự án trong `scope`. Chuẩn hóa một dòng BOQ tại một vị trí về đúng một việc trước khi nhập. Phiếu phân bổ nhiều việc cần xác nhận riêng tổng phân bổ và mã từng phần. Không cộng khác đơn vị hoặc gộp tỷ lệ của nhiều công việc.

| Bảng | Cột cần chuẩn bị |
|---|---|
| Tasks | `TaskUID` duy nhất, `Summary` cho việc tổng hợp, `Milestone` cho mốc. Có thể thêm `WBS`, `Name`, `Area`, `CalendarUID`, `BaselineID`, `BLStart`, `BLFinish`, `Start`, `Finish`, `ActualStart`, `ActualFinish`, `RemainingMin`, `Manual`, `Constraint`. Cần ngày bắt đầu tương ứng cho mỗi ngày kết thúc. `RemainingMin` là phút thời lượng còn lại. |
| Quantities | K và `Approved` là khối lượng được duyệt cùng phạm vi. Giữ trống nếu chưa có. |
| PlanByDay | K, `Day`, `Shift` và `Planned` là kế hoạch riêng của ca. Mỗi ca trong bảng cần một phiếu thực tế, kể cả khi sản lượng bằng 0. |
| Progress | K, `Day`, `Shift`, `Ticket`, `Revision`, `Mode` bằng `delta`, `Gross` gồm cả phần làm lại và `Rework`. Một phiếu tổng hợp cho mỗi K và ca. |
| Accepted | K, `Day`, `Record` là mã biên bản, `Revision`, `Mode` bằng `delta`, `Accepted` là khối lượng nghiệm thu phát sinh. |
| Resources | `ResourceUID` là mã tổ duy nhất, `Capacity` là số người tối đa cùng lúc trong kỳ. Dùng một người cho nguồn lực cá nhân. |
| Assignments | K, `Day`, `Shift`, `AssignmentUID` duy nhất, `ResourceUID`, `Start`, `End`, `People` và `ActualHours`. Có thể thêm `PlannedHours`. Giờ công là tổng của tổ. Một phân công cho mỗi K và ca. |
| Options | K, `OptionUID`, `People` và `Base`. Mỗi K có đúng một phương án gốc. Đặt thêm `calendar` trong gói Options, là gói Shifts có `scope`, `table` và `rows` hoặc `table_id` riêng. |
| Shifts | K, `Day` sau ngày chốt, `Shift`, `Start`, `End`, `Available` là số người còn khả dụng sau khi trừ phân công khác, `SiteLimit` là sức chứa mặt bằng, `Ready` xác nhận điều kiện thi công và `Skilled` xác nhận tay nghề. Liệt kê từng ca có thể làm đến khi đủ dự báo, kể cả sau hạn. |

## Kiểm lại và bàn giao

1. Đối chiếu dòng trùng, ca thiếu và ngày thực tế. Phiếu giống hệt chỉ tính một lần. Cùng mã nhưng khác phiên bản phải tách ra để xác minh. Phiếu lũy kế cần chuyển thành số phát sinh có căn cứ. Ca thiếu phiếu làm trống tổng thực hiện của việc đó. Số 0 có phiếu vẫn là 0. Biên bản trước `ActualStart` làm trống tổng nghiệm thu của công việc liên quan và được chuyển QA/QC rà lại.
2. So lũy kế với khối lượng duyệt. Tỷ lệ phần trăm làm tròn đến sáu chữ số thập phân. `period_actual` là sản lượng mới trong kỳ. `actual` là sản lượng mới lũy kế. Mẫu tuần có kế hoạch 650 m², thực hiện 600 m² và nghiệm thu 540 m² trên 1.000 m². Chậm 50 m², còn 60 m² chờ nghiệm thu và 400 m² chưa thi công.
3. Rà `overload` theo tổ và khoảng giờ. Ca kết thúc đúng lúc ca sau bắt đầu không chồng nhau. Khi thiếu giờ, lẫn làm lại hoặc ca không khớp thì chưa suy năng suất. Trong mẫu, 600 m² chia cho 480 giờ công được 1,25 m²/giờ công. Cần 320 giờ công cho 400 m² còn lại. Khi mở lại kết quả đã lưu, công cụ kiểm số còn lại bằng khối lượng phê duyệt trừ thực hiện và đối chiếu số giờ cần từ năng suất cùng kỳ. Dòng lệch được giữ chờ ở phần nhân lực, dự báo và báo cáo tuần. Các công việc độc lập vẫn được tính.
4. So phương án theo từng mũi, giả định năng suất không đổi. Mẫu có bốn ca tám giờ đến hạn 30/07 và một ca dự phòng ngày 31/07. Đội 8 người cần 5 ca. Đội 10 người cần 4 ca, tăng 64 giờ công trong 4 ca đầu. Bất kỳ ca cần thiết nào thiếu người, thiếu tay nghề hoặc vướng mặt bằng đều chặn phương án. Khi hết lịch mà chưa đủ giờ công, bổ sung lịch rồi chạy lại. Chưa kết luận đường găng, chi phí hoặc ảnh hưởng tổ dùng chung chỉ từ phép so này.
5. Trong Excel, đối chiếu **Lũy kế**, **Nhân lực**, **Phương án**, **Việc mở** và **Dự thảo điều chỉnh** với bảng **Đối chiếu**. Ngày thiếu số liệu để trống. Chỉ vẽ đường lũy kế khi có một phạm vi từ 2 đến 366 ngày có số liệu. Báo cáo chỉ đưa mốc có ngày trước và sau khác nhau vào dự thảo. Giữ trạng thái `CHO` đến khi người phụ trách xử lý. Khi nguồn đổi, đăng ký mã mới rồi chạy lại từ bước bị ảnh hưởng.

Bài kiểm `.venv\Scripts\python.exe -B -m unittest tests.test_pc_review` sử dụng nguồn tổng hợp, kho tạm và thư viện đọc tệp. Cần đối chiếu riêng trên MS Project và Excel desktop tại đơn vị.
