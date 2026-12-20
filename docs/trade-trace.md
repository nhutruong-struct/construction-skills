# Truy hồ sơ thiết bị, bó thép và vật liệu hàn qua ca

[Mẫu ba nghề](../examples/workbench/trade_trace.py) · [Kiểm thử](../tests/test_trade_trace.py) · [Lộ trình giao ca](history/implementation-027-035.md#v0-31)

Ba lệnh nhận `source_id` của bản kê theo nghề. Mỗi bảng trong bản kê có nguồn, lần sửa và dấu nội dung. Giữ `id` duy nhất cho mỗi dòng. Dùng mã thợ ẩn danh và mã tham chiếu của ảnh nhãn đã được xác nhận. Không đưa ảnh riêng vào hồ sơ mẫu.

## Đọc ca và thời điểm

Bảng `shifts` khai `scope`, các khu `zones` phân cách bằng dấu cách, thời điểm `start` và `end`. Ca S1 ngày 24/07/2026 từ 07 giờ đến 16 giờ. S2 từ 20 giờ hôm đó đến 04 giờ ngày 25/07. Hai ca đều thuộc B, áp dụng tại B4 và B5. Ghi đủ ngày địa phương và múi giờ, ví dụ `2026-07-25T00:15:00+07:00`. Thời điểm làm việc thuộc ca từ lúc bắt đầu đến trước lúc kết thúc. Phiếu hoàn có thể đóng đúng cuối ca.

Kiểm từng sự kiện theo `shift` của phiếu. Ngày nhận báo cáo có thể muộn hơn ngày kiểm. Chỉ dùng chứng từ đã nhận đến hết ngày rà `as_of`. Khi thay thẻ, phiếu nhận hoặc báo cáo, cấp mã dòng mới, ghi `replaces` trỏ đúng mã cũ và giữ cả hai dòng. Hai bản trùng chỉ khác giờ ghi vẫn phải đối chiếu. Mỗi dòng kết quả có `links` để truy chứng từ và `recipient` cho người kiểm.

## R08 · Thiết bị chuyển phòng

Gọi `site_evidence_review` với hồ sơ `review-r08-v1`.

- `stock` ghi mỗi sê-ri một thiết bị, `quantity=1`, `unit=ea`, phiếu xuất, lần sửa, thiết bị và ảnh nhãn đã kiểm.
- `placements` có từng lần lắp, mã phiếu xuất, lần sửa, nhãn, khu, phòng và giờ lắp. `transfers` nối hai lần lắp có cùng máy, ghi mã và lần sửa cả hai đầu, khu và phòng đi, đến, giờ tháo và giờ giao.
- `tests` ghi lần lắp được thử, sê-ri, phòng, giờ thử, giờ nhận và xác nhận. Kỹ sư cơ điện, QA/QC và vận hành kiểm riêng phiếu của phòng hiện tại.

SN01 cùng xuất hiện tại R41 và R51. Thiếu MOVE-01 thì hai dòng vị trí cùng chờ cho một sê-ri. Khi đối chiếu tháo lúc 23 giờ 30, giao lúc 00 giờ 05 và lắp lại 00 giờ 15, lịch sử R41 đóng và chỉ còn R51 hiện tại. TEST-P11 vẫn thuộc R41. Phải có TEST-P12 mới tính được phiếu thử tại R51. SN02 tại R42 độc lập. `current_positions` đếm vị trí hiện tại, `tested_current` đếm vị trí có phiếu phù hợp. Cả hai số đều chưa chứng minh nghiệm thu.

## R09 · Quy cách từng thanh

Gọi `site_transfer_reconcile` với hồ sơ `review-r09-v1`. `bbs` là bảng cắt uốn do đội kỹ thuật cung cấp và xác nhận. Ghép `cards` theo nguồn bảng, mã dòng, cấu kiện, ký hiệu, lần sửa rồi so mác, đường kính và chiều dài bằng mm. Đối chiếu `receipts` theo mã bó, thẻ, lần sửa, khu và giờ nhận. Số thanh là số nguyên dương, `count_unit=bar`.

R12 xuất hiện ở D5 và D6. BO-11 có 7 thanh khớp, BO-12 có 8 thanh với chiều dài 5.800 − 6.000 = −200 mm/thanh. `counted_bars` vẫn là 15 khi hai phiếu nhận khớp số đếm. Thiếu chiều dài thì `delta_mm` để trống. Sau khi thẻ C12B và phiếu REC-12B thay đúng cặp cũ, vẫn có 15 thanh. Chuyển sai lệch cho đội trưởng thép, kỹ sư kết cấu và thủ kho. Không tính khối lượng thép, phát lệnh cắt hay sửa tồn kho.

## R10 · Lô vật liệu theo từng lượt hàn

Gọi `weld_history_review` với hồ sơ `review-r10-v1`. `passes` có mã mối, `repair=0` cho lượt đầu, các lượt sửa 1, 2 tiếp nối theo giờ. Mỗi `report` trong bảng `reports` phải đúng mối, lượt, lần sửa, thợ, tổ, khu và vật liệu. `issues` và `returns` xác định khoảng từ lúc cấp đến trước lúc hoàn. Nếu hai lô đều có thể dùng trong khoảng này, cần dòng `allocations` xác nhận đúng lượt, phiếu cấp, lần sửa và lô.

W18 có hai lượt đầu dùng L1. Lượt sửa 2 lúc 00 giờ 30 có thể thuộc L2 hoặc L3. W19 và W21 đã có phiếu chỉ đích danh. Khi thiếu dòng của W18, truy được 2/3 mối và 4/5 lượt. FIX-W18-2 nối tới I3 cho L3, giữ nguyên hai lượt L1. Kỹ sư hàn và QA/QC kiểm lại lịch sử từng lượt trong `data.history`. Kết quả xác nhận quan hệ chứng từ, không hướng dẫn thao tác hàn hoặc kết luận chất lượng mối.

```powershell
& .\.venv\Scripts\python.exe -B -m unittest tests.test_trade_trace
```
