# R11 và R13 · Giao đến cổng, nhập kho và phân nguồn theo ngày

[Ví dụ](../examples/workbench/supply_dates.py) · [Bộ kiểm](../servers/supply_dates.py) · [Bài hồi quy](../tests/test_supply_dates.py)

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py -B -m unittest tests.test_supply_dates
& $py -B -m examples.workbench.assignments --role R11
& $py -B -m examples.workbench.assignments --role R13
```

Dùng `stock_movement_review` với hồ sơ `review-r11-v1` hoặc `procurement_delivery_review` với `review-r13-v1`. Đối số `source_id` dẫn tới bản kê có dự án, khu vực, hạn rà, quyền đọc, lần sửa và dấu tệp của từng bảng. Các gói chỉ tạo bản đối chiếu cho thủ kho, mua hàng, kế hoạch và kế toán vật tư.

Mỗi dòng cần mã chữ `id` duy nhất trong bảng, `ref` là mã chứng từ kèm dòng, `po, line, item_code, spec, unit, warehouse` lần lượt là đơn mua, dòng hàng, mã vật tư, quy cách, đơn vị, kho. Ngày địa phương dạng YYYY-MM-DD. Giá trị nhận số JSON không âm tối đa 10¹² và 9 chữ số sau dấu thập phân. Dùng số nguyên cho bao và ea. Không tự đổi quy cách hoặc đơn vị. Chứng từ lặp giống hệt chỉ tính một lần. Giữ vị trí từng bản nhập trong `links` và `evidence_rows`.

## R11 · Đối chiếu từng đợt

Các chứng từ có `date` và `confirmed=true`. Phiếu cân, nhập và trả phải dẫn `delivery_id` tới `id` phiếu giao, trùng `batch, gate, lot_id` và khóa hàng.

| Bảng | Nội dung dùng đối chiếu |
|---|---|
| `orders` | `quantity, require_weighing`. Khi cần cân, thêm `kg_per_unit` |
| `deliveries` | `batch, gate, lot_id, quantity`. Đợt bù khai mã đợt thiếu trong `compensates` và căn cứ `authorization` |
| `weighing` | `mass_unit` bằng kg, `gross_kg, tare_kg` cùng ngày giao. Khối lượng trừ bì phải khớp lượng giao nhân kg trên mỗi đơn vị |
| `receipts` | `receipt, receipt_line, quantity, held, reserved`. Trường tùy chọn `counted` giữ số thực đếm trong phiếu, tách khỏi số nhập |
| `returns` | `quantity, reason, stage`. Trả ngay cổng ghi `gate`. Trả sau nhập ghi `warehouse`, kèm `receipt, receipt_line` gốc |

Phiếu nhập không được trước ngày giao, phiếu trả kho không được trước ngày nhập. Chỉ tính chứng từ trong hạn rà. Đợt bù phải muộn hơn đợt gốc, đúng đơn, dòng, lô, có xác nhận và không vượt lượng thiếu. Chưa có chứng từ bắt buộc thì đợt đó chờ, giữ kết quả của dòng độc lập.

**PO-02/L02, MAT-B, PCB40, kho K1.** Đợt D1 giao 80 bao ngày 14/07. Phiếu cân 7.000 − 3.000 = 4.000 kg, tương ứng 80 bao theo hệ số mẫu 50 kg/bao. GR-01 xuất hiện hai lần, mỗi bản ghi 76 bao. Tổng nhập D1 vẫn 76, trong đó 6 bao đang giữ và 70 bao khả dụng. RT-01 giải thích 4 bao trả ngay cổng, các bao này chưa nhập nên không trừ thêm. D2 ngày 18/07 bù 4 bao theo BU-04. D1 giữ chênh lệch cổng ban đầu `unentered=4`, phần đã bù `compensated=4`, thiếu sau bù `missing=0`. Tổng đơn nhập 80 bao, khả dụng 74 bao. Đợt DX ở kho K2 kiểm riêng.

Xem `data.batches` theo đợt, `data.orders` theo dòng mua và `data.receipts` theo phiếu nhập. `verified` cho biết đã đủ chứng từ tính số của đợt. Đợt vẫn có thể thiếu hàng. Với hàng trả sau nhập, `net = quantity − returned`, `available = net − held − reserved`. Đối chiếu số thực đếm và các lần xuất kho ngoài phạm vi bài này bằng sổ kho.

**Nối hóa đơn.** Hàm `invoice_deliveries()` trả bộ bảng riêng cho PO-03/L01. GR-01 ngày 12/07 nhập 60 m, GR-02 ngày 14/07 nhập 40 m. Dùng `data.receipts` của R11 để nối theo đơn, dòng, đợt, lô, số phiếu, dòng phiếu và đơn vị. Nếu GR-02 có phiếu trả kho 10 m, giữ lượng nhập ban đầu 40 m và lượng ròng 30 m. Lượng ròng cả hai phiếu còn 90 m. Bộ kiểm không suy diễn số tiền đã chi.

## R13 · Phân nguồn theo ngày cần

Mỗi nhóm trong gói được xác định theo một đơn và dòng hàng. Một lô tồn ở cùng kho không được đưa vào hai nhóm. Kiểm riêng các nhóm khác quy cách. Ngày cần được xét từ sớm đến muộn.

- `demands` ghi `front, need_date, quantity, pack`. Một dòng cho mỗi mũi và ngày cần trong nhóm.
- `stock` ghi `lot_id, date, quantity, held, reserved, available, confirmed`. Tất cả lô cùng ngày chốt trước hoặc bằng hạn cần đầu tiên. Lượng khả dụng phải khớp tổng trừ hàng giữ và hàng đã dành. Hết tồn vẫn cần dòng xác nhận số không.
- `deliveries` ghi `batch, lot_id, date, quantity, held, reserved, confirmed`. Chỉ nhận lịch giao đã xác nhận sau ngày chốt tồn. Hàng về đúng ngày cần được tính. Hàng về muộn không xóa phần thiếu đã phát sinh tại hạn trước.
- `priorities` ghi `demand_id, front, need_date, rank, date, confirmed` với thứ tự nguyên dương riêng, có nguồn chốt trước hoặc đúng hạn đầu tiên, không đảo thứ tự ngày cần. Thiếu lịch ưu tiên thì chỉ có tổng theo ngày của nhóm, không tự gán cho mũi.

**PO-01/L01, PIPE-A, DN100, kho K1.** Ngày 10/07 có 85 − 5 − 20 = 60 m khả dụng. Đợt D1 ngày 14/07 về 50 m. B4 cần 100 m ngày 15/07 nên dùng 60 m tồn và 40 m D1. B5 cần 80 m ngày 20/07, còn 10 m D1. Đợt D2 về 30 m ngày 21/07 thì B5 thiếu 70 m. Chuyển D2 sang 18/07 thì B5 thiếu 40 m, B4 giữ nguyên. Cỡ kiện thử 12 m nên hai mức thiếu tương ứng 72 và 48 m sau làm tròn lên theo ngày.

Mở `data.sources` để kiểm từng nguồn, `data.by_date` để tra phần thiếu trước và sau làm tròn, `data.allocations` để xem mũi nào đã sử dụng nguồn nào. Khi khác đơn vị hoặc còn nhóm thiếu căn cứ định lượng, `summary.shortage` để trống. Phân bổ chỉ là phương án đối chiếu, không lập đơn hoặc điều chuyển hàng.
