# Giao ban tuần W30 và W31 trên dữ liệu giả định

Chạy từ thư mục gốc bằng Python của repo. Mỗi lần có `--output` cần một thư mục mới. Bỏ tùy chọn này để chỉ xem số và kiểm chuỗi trong bộ nhớ.

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py -B -m examples.workbench.period_chain --case base --output W31-A
& $py -B -m examples.workbench.period_chain --case revised --output W31-C
& $py -B -m unittest tests.test_period_chain
```

[Chương trình mẫu](../examples/workbench/period_chain.py) nhận `run(practice.case("R18", "base"), output=...)` hoặc bản `revised`. Bộ dữ liệu giả định mô tả các bảng xuất và lịch thử trong [quy trình hai kỳ](project-controls-plan.md#period-audit). Chưa mở hoặc ghi tệp MPP, chạy MS Project hay kiểm bằng Excel desktop.

## Đối chiếu trước khi họp

Bản R03 chốt 24/07/2026 và R04 chốt 27/07/2026 cùng dự án DEMO, đường cơ sở BL01, TaskUID dạng chữ `001`, WBS 1.1, BOQ W01, khu B, khối lượng giao 1.000 m². Ngày rà gói 31/07 tách riêng với ngày chốt dữ liệu. Số W31 chỉ tính đến hết 27/07.

| Chỉ tiêu (m²) | W30 đã chốt | Phát sinh W31 | Cuối W31 bản A | Điều chỉnh hồi tố bản C | Cuối W31 bản C |
|---|---:|---:|---:|---:|---:|
| Kế hoạch | 650 | 130 | 780 | 0 | 780 |
| Làm mới | 600 | 100 | 700 | −5 | 695 |
| Nghiệm thu | 540 | 90 | 630 | 0 | 630 |
| Chờ nghiệm thu | 60 | 10 | 70 | −5 | 65 |
| Còn thi công | 400 | −100 | 300 | +5 | 305 |

Phiếu T24 phiên bản B thay 120 bằng 115 m² theo BB-DC24. Lũy kế 24/07 dựng lại là 595 m² trên đường cong bản C. Bảng so kỳ giữ 600 m² đã chốt. BB27 vẫn ghi 90 m² nghiệm thu, tách khỏi T27 ghi 100 m² thi công. Gói thử `invalid` thiếu căn cứ thay thế và dừng ở `PERIOD_SOURCE_ON_HOLD`.

Phân công A27 của N1 ghi 12 người trong ca 08–16 giờ, kế hoạch 96 giờ công, thực tế 80 giờ công. Năng suất dùng cho dự báo là 100 / 80 = 1,25 m²/giờ công. Còn 300 hoặc 305 m² tương ứng 240 hoặc 244 giờ công. Lịch gốc vẫn giữ RemainingMin 2.400 phút làm việc, ngày kết thúc 31/07 và mốc cơ sở 30/07. Nhóm A giả định 8 người, mỗi ca cấp 64 giờ công, cần 4 ca trọn. Nhóm B giả định 10 người, mỗi ca cấp 80 giờ công, cần 3 ca bản A hoặc 4 ca bản C. Cả hai nhóm chỉ còn 2 ca tới hạn cơ sở.

## Lựa chọn cần PM xem xét

Lịch nguồn CAL01 được đối chiếu với lịch thử DAY, UTC+07, một ca 480 phút mỗi ngày từ thứ Hai tới thứ Sáu. Bỏ 29/07 và cuối tuần. Năm ca thử rơi vào 28, 30, 31/07 và 03, 04/08. Mũi phụ 002 khu C dùng 2 người một ca. Mốc 003 đợi cả 001 và 002 kết thúc. Chi phí mẫu là khoản cố định 8.000.000 đồng cho A hoặc 8.800.000 đồng cho B, cộng 500.000 đồng cho mũi phụ.

| Gói và mục tiêu | Người theo 5 ngày làm việc | Đỉnh | Xong lúc 16 giờ | Tổng đồng |
|---|---|---:|---|---:|
| A · sớm nhất | 12, 10, 10, 0, 0 | 12 | 31/07 | 9.300.000 |
| C · sớm nhất | 10, 8, 8, 8, 0 | 10 | 03/08 | 8.500.000 |
| A hoặc C · giảm đỉnh | 8, 8, 8, 8, 2 | 8 | 04/08 | 8.500.000 |

Giảm đỉnh bằng cách dời mũi 002 sang ca thứ năm. Trần 7 người không bố trí được 001 vì cách làm ít người nhất cần 8 người. Phương án chỉ được so trên lưới 5 ca, giới hạn tổng 12 người, khu B tối đa 10, khu C tối đa 2. Bài thử nhiều ca mỗi ngày, lịch khác nhau giữa các việc và liên kết bắt đầu – bắt đầu đều ghi “Chưa tính”. [Tuyến 4](professional-acceptance.md) dùng bộ số khác.

Mô phỏng rủi ro so với mốc CPM **03/08 lúc 16 giờ** của phương án A trước khi cân bằng người. Mũi 001 có thời lượng tam giác 1.440, 1.920, 2.400 phút. Mũi phụ và mốc có thời lượng cố định. Hai lần chạy cùng hạt giống 42 cho 489 trong 1.000 lượt muộn, P50 ngày 03/08 lúc 15 giờ 56, P80 ngày 04/08 lúc 10 giờ 47. Hai phân vị này là kết quả thử theo giả định, không cam kết ngày bàn giao.

## Lần lại chứng từ

- `period.json` có nguồn, phiên bản, vị trí từng dòng và bảng trước/sau của `project_controls_reconcile_periods`. Kết quả được nạp thành các bảng riêng vào cùng kho thử. Mỗi tuần chạy `project_schedule_import` rồi `progress_quantity_track`. W31 tính tiếp `labor_capacity_review`, `schedule_update_review` và `project_controls_report` bằng mã kết quả vừa tạo. Mở `controls.json` để kiểm số chi tiết.
- `chain.json` ghi đối số, kết quả và dấu SHA-256 để đối chiếu 16 lượt gọi với `demo-roles.sqlite3`. `schedule_import` nhận mạng CSV chuẩn hóa cho `schedule_cpm`. `planning_lookahead` dùng riêng việc dở dang 001. Nguồn cho hai lượt `schedule_risk` và ba lượt `schedule_optimize` tham chiếu báo cáo W31 bằng `controls_report_id`. Mạng dùng `from_report` để lấy số ca theo từng cách làm.
- `weekly.xlsx` có khi cài sẵn openpyxl. Đối chiếu các trang Chốt hai tuần, Lũy kế, Nhân lực, Nhân lực ngày, So lịch hai mũi, Căn cứ kỳ và Chuỗi lệnh. Bài kiểm mở lại sổ và kiểm vùng dữ liệu của từng chuỗi biểu đồ. Khi thiếu thư viện, kết quả JSON, CSV và kho nguồn vẫn có.
- `decisions.csv` và trang Cần quyết định ghi hồ sơ cần QA/QC, QS, chỉ huy trưởng, kỹ sư tiến độ và PM kiểm. Mọi phương án ở trạng thái dự thảo. Không chuyển nhân lực, thay lịch hoặc phát hành hồ sơ.
