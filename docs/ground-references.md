# R23 và R26 · Đối chiếu cao độ nước và khoảng cách ngang

[Mẫu ngoại tuyến](../examples/workbench/ground_references.py) · [Bài kiểm](../tests/test_ground_references.py) · [Địa kỹ thuật](roles-design-plan.md#audit-23) · [Cảnh quan](roles-design-plan.md#audit-26)

Mỗi lệnh nhận `source_id` trỏ đến bản kê các bảng cùng dự án, phạm vi, lần sửa và ngày chốt. Mỗi dòng có `id` riêng trong bảng. Bảng `epochs` ghi mã đợt đo, ngày, khu vực, nguồn, hệ quy chiếu và xác nhận. Mẫu có E1 ngày 10/07 và E2 ngày 20/07/2026 ở khu B. Chỉ đối chiếu số đã xác nhận, ghi rõ đơn vị m hoặc mm. Kết quả tính bằng m. Dùng `links` để tìm các dòng được đối chiếu.

## R23 · Quan trắc theo hố và đầu ống

Gọi `geo_water_level_review` với hồ sơ `review-r23-v1`.

| Bảng | Dữ kiện ghép |
|---|---|
| `benchmarks` | Một cao độ theo mã mốc và đợt, nguồn, hệ cao độ, lần sửa |
| `heads` | Hố, ống, đợt, đầu ống, lần thay, dòng mốc và lần sửa, độ lệch dương hướng lên `up` hoặc bằng 0 |
| `observations` | Dòng đầu ống, thời điểm đủ giây và múi giờ +07:00, lần phát hành, độ sâu không âm đo xuống `down` |
| `foundation` | Mã và lần phát hành số đọc, các khóa hố, ống, đầu ống, đợt, thời điểm, hệ cao độ, trị số đã nhận, mã bản tính, lần sửa và trang |

Ở hệ LOCAL-H, BM1 +100,000 m cộng 0,200 m được đầu ống +100,200 m. Đọc xuống 1,400 m lúc 08 giờ được +98,800 m. Bản FND-01 M02 ghi +98,400 m, chênh +0,400 m. M03 dùng đúng số đọc và chênh bằng 0. Nếu thiếu mốc hoặc nhầm chiều thì cao độ để trống. Nếu bảng nhận không dẫn đúng lần đọc thì chênh lệch để trống.

Đồ thị theo thời điểm đọc BH01, ống P01, đầu H1 lần A và BM1 R01 trong mẫu gốc

```text
Cao độ (m)     10/07 08h    20/07 08h    20/07 14h
+98,800                         ●
+98,700                                     ●
+98,600             ●
```

`data.series` giữ các điểm theo thứ tự thời gian, tách chuỗi khi khác hố, ống, đầu ống, hệ cao độ, mốc hoặc lần sửa tương ứng. `changed_benchmark()` thay BM1 riêng đợt E2 bằng +100,010 m ở R02 có xác nhận. Hai số đọc thành +98,810 và +98,710 m. Trong `data.affected_calculations` chỉ có FND-01 và FND-02. Lần đo E1 và hố BH02 dùng BM2 giữ nguyên. Giao `data.observations` cùng danh sách bản tính cần rà cho chủ trì địa kỹ thuật và nhóm móng. Không chọn mực nước thiết kế.

## R26 · Từ cây đến đoạn tuyến ngầm

Gọi `landscape_interface_review` với hồ sơ `review-r26-v1`. Mỗi cây dẫn một tuyến cụ thể. Các điểm và tuyến phải cùng đợt, hệ tọa độ phẳng, thứ tự trục XY, đơn vị và lần sửa tuyến. Không tự đổi hệ.

- `trees` ghi tâm, mã tuyến, mã quy tắc, nguồn và bán kính khi đo từ biên tròn. `rules` ghi căn cứ được cấp, cách đo ngang `horizontal`, gốc `center` hoặc `boundary` và khoảng cách tối thiểu dương.
- `routes` khai trạng thái, nguồn, lần sửa, số đỉnh và hai đầu. `vertices` ghi tọa độ và thứ tự từ 1 đến hết số đỉnh, từ 2 đến 495. Tuyến dự kiến, chưa xác minh, thiếu đỉnh, ngược thứ tự với hai đầu đã khai hoặc có đoạn dài bằng 0 đều cần kiểm lại.
- Với tuyến đã xác nhận, tìm điểm gần nhất trên từng đoạn, kể cả đầu mút. Khi đo từ biên bảo vệ tròn, trừ bán kính khỏi khoảng cách từ tâm và lấy tối thiểu bằng 0. So với trị số trong phiếu trước khi làm tròn.

Mẫu LOCAL-XY đo từ tâm theo phiếu 1,00 m. T07 tại (5, 0,85) chiếu xuống (5, 0) trên B–C, thiếu 0,15 m. Trích đo đính chính T07-3 cho 1,10 m. T08 tại (11,2, 0) nằm ngoài đoạn, cách đầu C đúng 1,20 m. Giao `data.clearances` gồm đoạn, điểm gần nhất và độ thiếu cho chủ trì cảnh quan và hạ tầng. Không dời cây hoặc tuyến.

```powershell
& .\.venv\Scripts\python.exe -B -m unittest tests.test_ground_references
```
