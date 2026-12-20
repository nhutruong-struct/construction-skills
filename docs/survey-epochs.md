# R21 và R22 · Kiểm trạm, đợt đo và thay đổi mốc

[Ví dụ](../examples/workbench/survey_epochs.py) · [Bộ kiểm](../servers/survey_epochs.py) · [Kiểm hồi quy](../tests/test_survey_epochs.py)

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py -B -m unittest tests.test_survey_epochs
& $py -B -m examples.workbench.assignments --role R21
& $py -B -m examples.workbench.assignments --role R22
```

Cả hai gói dùng `survey_point_compare` với đối số `source_id`. Chọn `review-r21-v1` cho sổ khép tuyến, `review-r22-v1` cho điểm hoàn công. Giữ mã điểm dạng chữ. `007` và `7` là hai điểm riêng. Nguồn mô phỏng sổ đo và bảng xuất, chưa kiểm thiết bị ngoài hiện trường.

## Bảng chung

Mỗi dòng có `id` duy nhất trong bảng và `ref` để tra chứng từ. Bản kê giữ quyền, phiên bản bảng, dự án, khu vực và dấu tệp. Dùng `date` dạng YYYY-MM-DD, giờ dạng `2026-07-20T10:00:00+07:00`. Cửa sổ đo gồm thời điểm đầu, dừng ngay trước thời điểm cuối. Số liệu m và mm ghi dạng số JSON tối đa 9 chữ số thập phân. Chỉ so dữ liệu trong cùng hệ ngang `horizontal` và hệ cao độ `vertical`. Bài mẫu dùng LOCAL-XY và LOCAL-H, các trục XYZ.

| Bảng | Trường chính và điều kiện nối |
|---|---|
| `epochs` | `id, date, start, end, horizontal, vertical, confirmed`. E1 ngày 10/07 và E2 ngày 20/07/2026, mỗi đợt trong một ngày |
| `benchmarks` | `benchmark, epoch, date, height_m, unit, revision, confirmed` cùng hai mã hệ. Từ đợt sau dẫn `previous_id` tới dòng mốc trước. Mốc đổi cần lần sửa mới, `change_ref, confirmed_at` trước giờ bắt đầu đợt |
| `stations` | `station, epoch, date, instrument, zone, benchmark, benchmark_id, benchmark_revision, confirmed` và hệ. Một trạm có một dòng trong đợt |
| `logs` | Các trường của trạm, `start, end, entries`. Mỗi dòng sổ có `row_id, subject, ref, at` khớp dòng đo. Một máy ghi ở hai trạm trùng giờ thì giữ chờ |
| `dossiers` | `epoch, subject, document, revision`. Xác định biên bản hoặc hồ sơ dẫn tuyến hay điểm trong đợt đó |

Dòng đo khai các mã trạm, máy, khu, ngày, hệ, mốc và lần sửa tương ứng. Thêm `log_id, at, subject, revision, unit` và trị số gốc. Bản thay khai `replaces, authorization`. Mốc đã đổi cần `change_ref` đồng nhất tại trạm, sổ và dòng đo. Sổ ở đây đối chứng mã và thời điểm. Số đọc do bảng đo cung cấp.

## R21 · Sổ tính khép

Trong `routes` khai hai mốc `start_benchmark, end_benchmark`, danh sách trạm theo thứ tự, `check_point` độc lập với `fit_points` dùng xác lập hệ, đợt, ngày, hai mã hệ, `tolerance, tolerance_unit, tolerance_ref, confirmed`. Bảng `readings` ghi thứ tự `order`, điểm đầu và cuối `start_point, end_point`, mia sau `back` và mia trước `fore` bằng m. Giữ hai mốc đầu cuối đúng liên hệ trạm tương ứng.

Tại L1 bản cần trả, T01 đo 1,600 − 1,100 = +0,500 m. T02 đo 1,506 − 1,000 = +0,506 m. Tổng đo +1,006 m. Mốc BM2 cao 101,000 m, BM1 cao 100,000 m. Sai số khép bằng 1.000 × (1,006 − 1,000) = +6 mm. Vượt ngưỡng mẫu 4 mm nên chuyển chủ nhiệm khảo sát, nhóm san nền và BIM. L2 ở E1 vẫn +3 mm. Dòng đo lại T02 theo DS-L1-02 đưa L1 về +2 mm.

Xem `data.routes[].station_rows`, `break_at` và `closure_mm`. Trạm thiếu, lặp, sai thứ tự, đứt điểm hoặc thiếu căn cứ thì để trống sai số cuối tuyến. Phân biệt tuyến đã tính và vượt ngưỡng với tuyến thiếu số liệu. Bộ kiểm không tự phân bổ sai số vào mốc.

## R22 · Điểm hoàn công

Bảng `design` ghi mã điểm, `epoch, previous_epoch, drawing, revision, zone, axes, unit, x, y, z, confirmed` và hai hệ. Bảng `observations` dẫn điểm trong `subject`, kèm `drawing, design_revision, axes, x, y, height_difference`. Giá trị cuối là chênh cao thô có dấu so với mốc đã xác nhận, tính bằng m. Cộng với cao độ mốc để có Z đo. Lấy tọa độ đo trừ tọa độ thiết kế rồi nhân 1.000 để ra mm.

P7 có X 10,003 m, Y 19,998 m, Z 102,001 m so với (10, 20, 102) m. Ba chênh lệch là +3, −2, +1 mm. Trạm T99 hoặc giờ đo ngoài đợt sẽ giữ điểm đó. P8 thiếu dòng đo và luôn chờ. `data.points` ghi lần trước ở `previous` và lần mới, mã trạm cùng hồ sơ. Chuyển tổ trưởng trắc đạc và kỹ sư thi công xác nhận. Kết quả khớp nguồn không kết luận điểm đạt dung sai thi công.

## Thử thay mốc

Hàm `changed_benchmark()` trả hai bộ bảng R21 và R22 từ bản đã sửa. Đổi riêng BM1-E2 thành 100,010 m theo DC-BM1, có liên kết trạm, nhật ký và dòng đo. Không thay trị số mia, X, Y hoặc chênh cao thô.

| Phạm vi | Trước | Sau | Hồ sơ cần rà |
|---|---:|---:|---|
| L1 ở E2, sai số khép | +2 mm | +12 mm | HS-L1 |
| P7 ở E2, chênh Z | +1 mm | +11 mm | BB-P7 |
| L2 ở E1 | +3 mm | +3 mm | Giữ nguyên |
| 007 và 7 theo BM2 | +1 mm | +1 mm | Giữ nguyên |

`data.impact` liệt kê trạm, tuyến, điểm và hồ sơ liên quan. Nếu chỉ sửa mốc và liên kết trạm còn cũ, vẫn phải rà hồ sơ nhưng chưa tính trị số mới. `data.benchmarks` chỉ chuyển các mốc đã kiểm kèm `change_mm`. Khi ghép quan trắc khác, cần khớp cả mã mốc, đợt, ngày, hệ, đơn vị và lần sửa.
