# Kiểm căn cứ chuyển kỳ trong tiến độ và bảo trì

[Lộ trình 0.27](history/implementation-027-035.md#v0-27) · [Đầu vào tiến độ](pc-inputs.md) · [Đầu vào vận hành](operations-inputs.md) · [Bài kiểm qua Hub](../tests/test_evidence_period.py)

Hai bài dùng dữ liệu giả định. Chạy từ thư mục dự án bằng Python của repo. Mỗi lần gọi dùng kho SQLite riêng trong bộ nhớ, đọc lại kết quả JSON, báo cáo phân trang, CSV và dấu nguồn. Không cần mở MS Project, Excel hay hệ thống bảo trì.

```powershell
& .\.venv\Scripts\python.exe -B -m unittest tests.test_evidence_period
```

## E07 · Đọc phát sinh trước khi lập lũy kế

Việc `001`, BOQ `W01`, khu B có khối lượng duyệt 1.000 m². Bắt đầu thực tế ngày 20/07/2026. Tuần W30 có 5 phiếu × 120 m² và 5 biên bản × 108 m². Ngày 27/07 bắt đầu W31, phiếu T27 ghi 100 m² mới và BB27 ghi nghiệm thu 90 m².

| Nguồn đưa vào `progress_quantity_track` | Đã làm trong kỳ | Đã làm lũy kế | Đã nghiệm thu lũy kế | Chờ nghiệm thu | Còn thi công |
|---|---:|---:|---:|---:|---:|
| W30 đủ phiếu | 600 | 600 | 540 | 60 | 400 |
| W31 chỉ có T27 và BB27, thiếu lịch sử | 100 | Chờ | Chờ | Chờ | Chờ |
| W31 bổ sung toàn bộ phiếu W30, khai `full` | 100 | 700 | 630 | 70 | 300 |

1. Nhập cùng lần sửa và ngày chốt. Đối chiếu `TaskUID`, `BOQ`, `Area`, `Unit` trên từng nguồn. Khai `history_mode` riêng ở từng bảng. Khi có lịch sử đầy đủ, lưu lại mã nguồn cũ và đăng ký gói thay thế dưới mã mới. Không cộng số chốt W30 vào một gói đã chứa các phiếu W30.
2. Chỉ đổi nhãn sang `full` trong khi thiếu phiếu trước kỳ vẫn cho dòng `history_gap`. Với 80 giờ công đã kiểm của T27, năng suất kỳ là 100 / 80 = 1,25 m²/giờ công. Giữ trống `remaining` và `required_hours` cho đến khi đủ lịch sử. Không đề xuất mốc hoàn thành từ số 900 m² suy ra khi thiếu kỳ trước.
3. Sau bổ sung, 300 / 1,25 = 240 giờ công. Kiểm lại `project_controls_report` và biểu đồ lũy kế. Khi thêm một công việc bắt đầu ngày 27/07 có đủ chứng từ, kiểm riêng công việc đó. Chuyển dòng còn thiếu cho kỹ sư tiến độ và QS.

Bản 0.27 kiểm các phiếu đã cấp và lịch sử hiện có trong cùng lần chốt. Phần nối hai kết quả đã chốt, ánh xạ UID và điều chỉnh hồi tố thuộc [đề xuất 0.29](project-controls-plan.md#period-audit).

## E08 · Tách tồn quá hạn khỏi tỷ lệ tháng

Trong `fm_workorder_review`, dùng `period_start` ngày 01/07/2026, `period_end` ngày 31/07 và ngày chốt 24/07. Giữ nguyên 11 phiếu đầu trong mẫu. Đặt ngày lập WO-12 là 20/06 và hạn là 30/06. Tỷ lệ theo hạn ngày trong tháng là 9/11 = 81,82%. Một phiếu tháng 7 hoàn tất trễ, một phiếu còn mở quá hạn.

| Phiếu và nguồn | Trạng thái trong `data.register` | Việc bàn giao |
|---|---|---|
| WO-11 quá hạn trong tháng | `overdue` | Chuyển ca, tính vào `open_overdue` |
| WO-12 còn mở từ tháng trước | `carryover_overdue` | Chuyển ca, tính riêng vào `carryover_overdue` |
| WO-12 khai đã xong, thiếu biên bản hoặc sai lần sửa | `hold` | Trưởng kỹ thuật kiểm lại bằng chứng, chưa xác nhận đã hoàn tất |
| WO-12 có biên bản đúng tài sản và lần sửa, xong 02/07 | `carryover_completed` | Còn WO-11 trong danh sách chuyển ca |

Xem `data.shift_handover` để tìm phiếu cần giao ca và `held_orders` để rà phiếu còn nghi vấn. Mẫu số tháng 7 giữ nguyên khi đã rõ hạn của WO-12 nằm trong tháng 6. Phiếu theo giờ máy dùng `unit="h"` và số đo đúng tài sản tại ngày chốt. Ví dụ ngưỡng 500 h, số đo 520 h thì thêm một phiếu vào `hourly_due` và danh sách chuyển ca, giữ tỷ lệ ngày 9/11. Công cụ không đóng phiếu, điều khiển thiết bị hoặc tự gửi hồ sơ.
