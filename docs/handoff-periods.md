# Chuyển số phân bổ và giờ công sau chốt sang kế hoạch

Hai tuyến dùng dữ liệu giả của dự án DEMO, khu B, đường cơ sở BL01. Kỹ sư kế hoạch R18 đối chiếu độc lập cả giờ công và khối lượng qua `project_controls_reconcile_periods`. Ngày rà hồ sơ 2026-07-31 khác ngày chốt từng bảng. Mỗi lượt chạy vào một kho riêng trong bộ nhớ theo quyền `read_only`.

## Chạy lại từ thư mục dự án

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py -B -c "from examples.workbench.handoff_periods import run; print(run())"
& $py -B -m unittest tests.test_handoff_periods
```

[Hàm chạy](../examples/workbench/handoff_periods.py) dùng [bộ phát lại](../examples/workbench/replay.py) để gọi lệnh Hub cho từng gói. Mỗi tuyến trả cặp giá trị trước và sau trong `changed`, các số giữ nguyên trong `unchanged` và các phép đối chiếu trong `checks`. Hai SHA-256 đầu trong `sources` tính trên hai bộ bảng nguồn bên giao. Hai SHA-256 sau tính trên hai báo cáo đã đọc lại của R18. Mỗi lượt còn so mã, SHA-256 của từng tài sản, đối số và phạm vi nghề trong kết quả với gói dự kiến. Dấu băm chỉ xác minh nội dung mẫu. Việc xác nhận thẩm quyền của người ký cần chứng từ tại đơn vị.

## L01 · Chỉ huy trưởng R17 phân bổ lại biên bản BB-50

`site_shift_review` đối chiếu nhật ký ngày 2026-07-29 và biên bản ngày 2026-07-30. Tổng nghiệm thu BB-50 dòng 01 vẫn là 50 m². Phiếu PB-02 thay hai dòng PB-01. M03 dùng BB-10 và giữ nguyên PB-01 dòng 4. Đơn vị nguồn `m2` sang R18 là `m²`, hệ số 1. Trường BOQ trong mẫu dùng mã mũi, mỗi mũi gắn một TaskUID dạng chữ.

| Mũi · TaskUID | Đã làm đến chốt (m²) | Phân bổ cũ → mới (m²) | Thực hiện lũy kế (m²) | Nghiệm thu lũy kế cũ → mới (m²) | Còn chờ cũ → mới (m²) |
|---|---:|---:|---:|---:|---:|
| M01 · 001 | 30 | 28 → 29 | 35 | 32 → 33 | 3 → 2 |
| M02 · 002 | 25 | 22 → 21 | 30 | 26 → 25 | 4 → 5 |
| M03 · 003 | 10 | 10 → 10 | 15 | 14 → 14 | 1 → 1 |
| Cộng | 65 | 60 → 60 | 80 | 72 → 72 | 8 → 8 |

R18 giữ bản chốt R03 ngày 2026-07-30. Ngày 2026-07-31, mỗi mũi làm thêm 5 m² và nghiệm thu 4 m². Bản R04 có hai dòng sửa trỏ đúng khóa chứng từ cũ `BB-50-01-M01@PB-01` và `BB-50-01-M02@PB-01`. Phần điều chỉnh +1 và −1 m² tách khỏi 12 m² nghiệm thu mới. Xem `detail.corrections` để kiểm số cũ, số mới, phiếu xác nhận và dòng gốc.

Nếu hai mũi nhận 51 m², R17 giữ BB-50 và chỉ ghi nhận 10 m² của BB-10. Nếu dòng sửa M01 dẫn nhầm khóa M02, R18 để trống nghiệm thu M01. M02 vẫn là 25 m² và M03 vẫn là 14 m².

## L04 · Tổ trưởng R01 sửa chấm công sau chốt

`site_output_reconcile` kiểm P2 chuyển từ B4 sang B5 ngày 2026-07-24, kèm phiếu điều chuyển MOVE-2 và nghỉ 11–12 giờ. Chốt lúc 18 giờ theo UTC+07:00. Phiếu sửa DC-H24 nhận lúc 08 giờ ngày 2026-07-25, dẫn về mã và SHA-256 dòng CLOCK-H-P2-B5. `detail.previous` và `detail.replacement` giữ cả hai dòng. Tên người trong bảng là mã giả.

| Mũi · TaskUID | Tổ · ca | Thời gian đối chứng | Giờ công cũ → mới | Khối lượng trong ca |
|---|---|---|---:|---:|
| B4 · 004 | TO-A · S1 | P2 làm 07–11 giờ, P9 làm 07–09 giờ | 6 → 6 | 18 m² |
| B5 · 005 | TO-B · S1 | P2 sửa 12–16 giờ thành 12–15 giờ | 4 → 3 | 12 m² |
| B6 · 006 | TO-C · S2 | P9 làm 16–18 giờ | 2 → 2 | 4 m² |

R18 nhận tổng phút theo tổ chia cho 60 sau khi kiểm từng dòng theo giờ bắt đầu và kết thúc. Tổng công P2 giảm từ 8 xuống 7 giờ. Tổng của ba mũi giảm từ 12 xuống 11 giờ. R18 lưu giờ của kỳ hiện tại trong mỗi bản trích. Vì vậy bài kiểm dùng hai lần tính cho cùng ngày 2026-07-24, bản R04 và R05, cùng số mở đầu R03 ngày 2026-07-23. Mỗi bản có đúng một dòng phân công hiệu lực cho B5.

Tại B5, đã làm 40 + 12 = 52 m², nghiệm thu 38 + 10 = 48 m². Còn 100 − 52 = 48 m² phải làm. Năng suất 12/4 = 3 tăng lên 12/3 = 4 m²/giờ công. Số giờ công ước tính cho phần còn lại giảm từ 48/3 = 16 xuống 48/4 = 12. Nếu đơn vị giờ bị đổi thành `min`, R18 giữ chờ giờ B5, vẫn trả 52 m² đã làm và giữ nguyên B4 cùng ca kế bên B6.

[Bài hồi quy](../tests/test_handoff_periods.py) thử thêm phiếu thiếu căn cứ, đổi ca bên cạnh, đổi mã phân công rồi tính lại dấu băm và sửa riêng kết quả đã nhận. Các số trên chỉ phục vụ đối chiếu mẫu ngoại tuyến. Việc điều phối nhân lực và xác nhận nghiệm thu thuộc người có thẩm quyền.
