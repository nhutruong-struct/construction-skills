---
name: qs-wall-boq
description: Đo bóc diện tích và thể tích tường từ số đo mm, trừ lỗ mở theo quy tắc dự án và đối soát bảng khối lượng BOQ kỳ trước. Dùng khi QS đã có số đo, cần truy lại từng dòng, tách mã chưa xác định và kiểm tra chênh lệch.
license: MIT
metadata:
  version: "0.36.0"
  domain: qto
---

# Đo bóc khối lượng xây tường và đối chiếu với BOQ

Kỹ sư khối lượng (QS) dùng `qs_wall_boq` để lập bảng nháp theo bảng khối lượng công việc (BOQ). Công cụ chỉ tính trên dữ liệu được cung cấp. Giữ bản trích đầu vào cùng kết quả để đối chiếu.

## Chuẩn bị một lô

1. Lấy chiều dài từ mặt bằng, chiều cao từ mặt cắt, chiều dày từ cấu tạo và kích thước lỗ từ bảng cửa hoặc chi tiết đã được phép dùng. Kiểm tra cùng tầng, trục, lần sửa và cách tính chiều dài tại giao tường. Ghi mã bản trích `source` và lần sửa `revision`. Nếu các nguồn mâu thuẫn, ghi lại điểm cần làm rõ trước khi tính.
2. Tạo một dòng `walls` cho mỗi `wall_id` truy được về vị trí đo. Ghi `length_mm` và `height_mm` bằng mm nguyên dương. Ghi `thickness_mm` bằng số JSON có độ chính xác đến 0,001 mm, ví dụ `138.5`. Giữ nguyên bề dày đọc được từ cấu tạo hoặc thuộc tính Type trong Revit. Nếu số đo cần hơn ba chữ số thập phân, hỏi người phụ trách cách xử lý trước khi nhập. Chỉ gộp bằng `count` khi các tường giống nhau cả về lỗ mở và mã công việc. Kiểm tra một tường không xuất hiện ở hai nhóm.
3. Khai `openings` cho **một** tường. Mỗi lỗ có `opening_id`, `width_mm`, `height_mm` và `position`. Ghi kích thước và tọa độ bằng mm nguyên. Đo góc dưới trái của lỗ từ góc dưới trái mặt tường, `x_mm` sang phải và `y_mm` lên trên. Ghi `position` bằng `null` nếu thiếu tọa độ. Dùng mảng rỗng khi đã xác nhận tường kín.
4. Lấy `deduction` từ quy tắc đo của dự án cho cả lô. Nếu chưa rõ có trừ lỗ bằng ngưỡng hay không, hỏi người phụ trách. So từng lỗ với `threshold_m2` trước khi nhân số tường. Viết ngưỡng bằng chuỗi thập phân không phân nhóm, ví dụ `"1.25"` m². Không thêm số 0 thành `"1.250"`.

| `mode` | Lỗ được trừ toàn bộ diện tích | `threshold_m2` |
|---|---|---|
| `all` | Mọi lỗ | `null` |
| `none` | Không trừ lỗ nào | `null` |
| `above` | Diện tích lớn hơn ngưỡng | Chuỗi m², ví dụ `"0.25"` |
| `at_least` | Diện tích bằng hoặc lớn hơn ngưỡng | Chuỗi m², ví dụ `"0.25"` |

5. Chép `item_code` và `unit` (`m2` hoặc `m3`) vào `boq` theo bảng ánh xạ được giao. Đặt `boq` bằng `null` nếu còn thiếu căn cứ, kể cả khi chiều dày có vẻ khớp với một mã.
6. Chọn BOQ kỳ trước cùng phạm vi và cách đo. Khai `previous_boq` gồm `source`, `revision`, `items` đã tổng hợp thành một dòng cho mỗi cặp mã và đơn vị. Mỗi dòng có `item_code`, `unit`, `quantity` là lượng không âm dạng chuỗi. Nhập liền chữ số, chỉ dùng dấu chấm cho phần lẻ. Dùng `previous_boq` bằng `null` khi chưa có bảng. Mảng `items` rỗng biểu thị bảng đã xác nhận không có dòng nào.

Với `threshold_m2` và `previous_boq.items[].quantity`, phần nguyên chỉ được bắt đầu bằng 0 khi chính nó là `0`. `"0.250"` và `"1234.560"` hợp lệ. Chuỗi như `"01.250"` sẽ dừng lệnh với `LEADING_ZERO_QUANTITY`. Kiểm lại cả số gốc và dấu phân cách trước khi nhập lại. `"1.234"` và `"300.125"` được đọc là số thập phân mà không cảnh báo về dấu phân cách. Lệnh dừng để kiểm cách ghi số của cả nguồn nếu phần nguyên từ 1 đến 999 và phần lẻ có đúng ba chữ số, tận cùng bằng 0. Nếu gặp `"1.250"`, kiểm lại bảng gốc để chọn `"1250"` hay `"1.25"`.

## Đọc và kiểm tra sản phẩm

Gọi `qs_wall_boq` theo [ví dụ giả định](examples/case.json). Kiểm lại một dòng tính tay trước khi chuyển bảng cho QS phụ trách.

- Trong `lines`, đối chiếu `source`, `revision`, `wall_id` với bản trích. Diện tích một mặt trước khi trừ bằng dài × cao × số tường ÷ 1 000 000. `openings_m2` gồm mọi lỗ. `deducted_m2` chỉ gồm lỗ trong `deducted_ids`. Cả hai đã nhân số tường. Diện tích tính BOQ bằng `gross_m2` trừ `deducted_m2`. Nhân diện tích với dày ÷ 1 000 để kiểm thể tích tương ứng. Kết quả là chuỗi thập phân, không làm tròn giữa các bước.
- Rà từng lỗ trong `unlocated_ids`. Công cụ đã tính diện tích nhưng chưa thể xác nhận vị trí và chồng lấn của các lỗ này. Lỗ có tọa độ được phép chạm cạnh. Lỗ chồng, vượt biên hoặc tổng diện tích lỗ chiếm hết tường làm dừng lô, kể cả khi không trừ lỗ.
- Đối chiếu `unmapped` với các dòng có `boq` bằng `null`. Các dòng này vẫn có số đo, được tách khỏi `totals`. Bổ sung ánh xạ từ nguồn được xác nhận rồi tính lại trước khi kết luận về phát sinh.
- Cộng `boq.quantity` theo đúng mã và đơn vị. Trong `totals`, `delta` bằng `current` trừ `previous`. `both` có mặt ở cả hai kỳ. `current_only` và `previous_only` dùng 0 cho bên thiếu. Kiểm tra khả năng đổi mã, đổi đơn vị hoặc thiếu phạm vi trước khi diễn giải tăng giảm. Với `no_baseline`, lượng kỳ trước và chênh lệch đều là `null`.

Trong mẫu, hai tường T01 có tổng diện tích 30 m². Lỗ V01 đúng 0,25 m² nên được giữ lại theo `above`. Hai lỗ D01 trừ 3,78 m², còn 26,22 m² hay 5,244 m³. Cộng T02 được 7,044 m³ cho XAY.200, tăng 0,144 m³ so với kỳ trước. Cần xác minh vị trí C01 của T03 và mã của T04.

Ví dụ, một tường kín trong Revit dài 4 800 mm, cao 3 000 mm, dày 138,5 mm có diện tích 14,4 m² và thể tích 14,4 × 0,1385 = 1,9944 m³. Nếu nhập 138 mm theo tên loại tường thì khối lượng thiếu 0,0072 m³.

## Giới hạn

- Một lô có 1–64 dòng tường, tối đa 32 lỗ mỗi dòng, 1–1 000 tường mỗi nhóm và tối đa 64 dòng BOQ kỳ trước. Khi chia lô, tách cả số kỳ trước theo cùng phạm vi để không trừ lặp.
- Mã dài 1–48 ký tự, bắt đầu bằng chữ Latin không dấu hoặc chữ số, có thể dùng thêm dấu gạch ngang, gạch dưới và dấu chấm phân đoạn. Mã tường duy nhất trong lô, mã lỗ duy nhất trong từng tường, kể cả khi chỉ khác hoa thường. Giữ cách viết mã BOQ nhất quán. Số thập phân dùng dấu chấm, ngưỡng tối đa 6 chữ số mỗi bên. Khối lượng và chênh lệch giữ tối đa 12 chữ số nguyên và 12 chữ số lẻ để dùng lại kết quả cho kỳ sau.
- Chỉ tính tường chữ nhật dày đều và lỗ chữ nhật xuyên tường. Chiều dài tối đa 1 000 000 mm, cao tối đa 100 000 mm, dày từ 1 đến 5 000 mm và không vượt chiều dài hoặc chiều cao. Các giới hạn này phục vụ kiểm tra dữ liệu. Tách riêng trường hợp cong, vát, hốc nông, giao nhau hoặc có quy tắc trừ khác.
- Bảng nháp không xác nhận định mức pháp lý, đơn giá, nghiệm thu hoặc thanh toán. Không sửa hồ sơ gốc hay gửi bảng ra ngoài.
