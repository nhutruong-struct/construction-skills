# Đối chiếu hồ sơ kinh tế công trường

Năm ca trong [bộ mẫu](../examples/workbench/commercial.py) dùng dữ liệu giả định. Mỗi lần chạy kiểm một yêu cầu, một dòng mua, một dòng khối lượng, một kỳ hợp đồng hoặc một mã ứng. Các kết quả là bản nháp để người phụ trách đối chiếu. Công cụ không xác thực chữ ký, phê duyệt, đặt hàng, lập chứng từ chi, diễn giải điều khoản hay gửi hồ sơ.

## Chạy thử và đọc nguồn

Trong PowerShell tại thư mục gốc, chạy [bài kiểm](../tests/test_commercial_review.py) và xem ví dụ hợp đồng. Dùng thư mục kết quả mới cho mỗi lần xuất.

```powershell
$py = '.\.venv\Scripts\python.exe'
& $py -B -X utf8 -m unittest tests.test_commercial_review -v
& $py -B -X utf8 -m examples.workbench.trial --case contract_period_review --output .qa/ky-5-a
& $py -B -X utf8 -m examples.workbench.trial --packet .qa/ky-5-a/packet.json --output .qa/ky-5-b
```

Gói `packet.json` gồm `tool`, `args` và `assets`. Đối số duy nhất `source_id` trỏ đến một tài sản JSON trong `assets`. Muốn đổi dữ liệu thử, sao chép gói, sửa tài sản bên trong bản sao rồi chạy lại bằng `--packet`. Dùng bản trích đã được phép và giữ hồ sơ dự án ngoài thư mục mã nguồn.

| Trường | Cách ghi |
|---|---|
| Đầu tài sản | `profile` bằng `commercial-v1`, `as_of` là thời điểm chốt kèm múi giờ như `2026-07-24T17:00:00+07:00`. Ghi các khóa nghiệp vụ bên dưới |
| Đầu tài sản và mỗi nguồn | `project` mã công trình, `ref` số hiệu, `revision` lần sửa, `date` ngày theo `YYYY-MM-DD`, `locator` vị trí dòng hoặc trang. Ngày chứng từ không muộn hơn ngày chốt. Mã và nhãn là chuỗi dài 1–180 ký tự |
| Số lượng | Số nguyên không âm hoặc chuỗi thập phân như `"12.375"`. Tối đa 12 chữ số phần nguyên và 6 chữ số thập phân. Kết quả lẻ giữ dưới dạng chuỗi |
| Tiền | Các trường `*_vnd` nhận số nguyên không âm dưới 10¹⁸. Bảng giá và phạm vi hợp đồng ghi `currency` bằng `VND`, `tax_basis` bằng `before_tax`. Nếu tích ra lẻ đồng thì chờ xác nhận cách làm tròn |
| Xác nhận và bảng | Dùng `true` hoặc `false` theo tài liệu. Mỗi bảng tối đa 1.000 dòng. Chỉ ghi `[]` khi đã kiểm và thực sự không có dòng. Thiếu bảng cần thiết sẽ để trống kết quả phụ thuộc |

**Trước khi nhập khối lượng**, xác nhận đơn vị và cách ghi số trên bản gốc. Khai kiểu số cho cột khối lượng, kiểu số nguyên cho tiền VND. Dùng [bảng ghép cột](workbench-input.md) nếu nguồn có dấu ngăn nghìn. Với JSON nhập tay, không dùng bất kỳ dấu ngăn nghìn nào. Chẳng hạn mười hai phẩy ba bảy năm ghi `"12.375"`, còn mười hai nghìn ba trăm bảy mươi lăm ghi `12375`.

Với JSON, `"1.234"` và `"300.125"` được đọc lần lượt là 1 phẩy 234 và 300 phẩy 125 **mà không cảnh báo về dấu phân cách**. Các chuỗi `"0.250"`, `"0.500"` và `"1234.560"` cũng được đọc theo dấu chấm thập phân vì phần nguyên không thể là nhóm đầu của một số phân cách hàng nghìn.

Lệnh dừng với `AMBIGUOUS_DECIMAL_SEPARATOR` khi phần nguyên từ 1 đến 999, có đúng ba chữ số sau dấu chấm và chữ số cuối là 0. Với `"300.000"`, đối chiếu để nhập `300000` hay `300`. Với `"1.250"`, chọn `1250` hay `"1.25"` theo nguồn. Một dòng sai kiểu có thể được tách riêng. Dấu phân cách đáng ngờ có thể do cách định dạng của cả bảng, nên lệnh dừng trước khi lập báo cáo để người lập kiểm lại toàn bộ nguồn, kể cả QS trong hồ sơ hợp đồng hoặc dự báo chi phí.

Trong `result.json`, đọc `summary` để xem chỉ tiêu, `rows` để tìm sai lệch, `data.source_rows` để truy dòng qua bước kiểm định dạng và phạm vi. Đối chiếu mã SHA-256 của bản trích trong `trace.sources`. Các bản lặp giống hệt theo khóa của bảng chỉ tính một lần. Khi cùng khóa nhưng khác nội dung, tách cả nhóm và rà lần sửa trước khi chạy lại. Lọc `fail`, `unknown`, `warning` trong `review.csv` hoặc trang **Đối chiếu** của `review.xlsx` nếu đã có thư viện Excel. Trạng thái `hold` có thể đi cùng một phần số liệu đã khớp.

## 12 · Đấu thầu

`tender_addendum_review` ghép theo `package`, `requirement`, `item_code`, `spec`, `area`, `unit`. Đầu tài sản ghi lần sửa đích. `invitation` và `addendum` ghi `quantity`. Phụ lục ghi số và lần sửa hồ sơ bị thay qua `replaces`, `previous_revision` cùng hạn đóng thầu `deadline` có múi giờ. `proof` và `rate` ghi `applies_to` trỏ đến lần sửa đích. `rate` có `unit_price_vnd`. `boq` và `bid` có `quantity`, `amount_vnd` riêng cho dòng tương ứng.

DN100 tăng 240 lên 265 m với giá 380.000 đồng/m, tăng 9.500.000 đồng, giá trị mới 100.700.000 đồng. Đơn còn 240 m nên báo cả vị trí đơn và bảng tổng hợp. Thiếu phụ lục thì để trống giá trị mới. Trưởng đấu thầu rà phạm vi, minh chứng và hạn. Sau khi người nhận đối chiếu, có thể dùng `data.requirement` làm cơ sở cho `demand` và bổ sung ngày cần theo phiếu yêu cầu.

## 13 · Mua hàng

`procurement_delivery_review` dùng cùng `item_code`, `spec`, `area`, `unit`. `demand` có `quantity` và ngày `need_by`. `reserve` ghi `quantity` dự trữ thêm và `approved`.

| Bảng | Cách đối chiếu |
|---|---|
| `stock` | Mỗi `lot_id` ghi `quantity`, `held` bị giữ, `reserved` đã dành cho nhu cầu khác và `available` khả dụng tại ngày chốt. Kiểm tổng trừ hai khoản loại trừ. Chỉ chuyển dòng kho đã đối chiếu |
| `deliveries` | Khóa `po`, `line_id`, `batch_id` theo đơn, dòng và đợt. Phần còn về bằng `quantity` trừ `received`. Phải có `confirmed`, `allocated` đúng, `on_hold` sai, ngày `arrival` từ ngày chốt đến ngày cần |
| `quotes` | Mỗi `vendor` có `unit_price_vnd`, bội `pack` dương, hạn đặt `order_by`, ngày giao `arrival`, cờ `freight_included`. Nếu giá chưa gồm cước cần `freight_vnd`. Mua tròn lên theo kiện của từng bên |

Mẫu cần 1.000 m, dự trữ 0, tồn 220 − 10 − 30 = 180 m, hàng về kịp 250 − 30 = 220 m. Còn mua 600 m, loại 100 m về muộn. A báo 26.100.000 đồng, B báo 25.800.000 đồng. Thiếu cước A thì giữ số B và để trống xếp hạng. Đồng giá giữ các mã cùng thấp nhất trong dòng `comparison`. Kho và QS kiểm lại `data.stock_check`, `data.delivery_check` và `data.offers_vnd` trước khi trình trưởng mua hàng.

## 14 · Khối lượng

`qs_period_review` dùng `contract`, `boq`, `area` gồm tầng và trục, `unit`, `drawing_id`, `previous_period`, `period`. Lần sửa ở đầu tài sản phải khớp `drawing_revision` trên các nguồn. Xác nhận quy tắc bằng `measurement.confirmed`.

- Với `measurement.method` bằng `slab_less_openings` và đơn vị `m3`, dùng `drawing.gross_m2`, `openings_m2`, `thickness_mm`. Mẫu (420 − 20) × 150 / 1.000 = 60 m³. Với `measured`, nhận `drawing.quantity` đã đo theo đơn vị khai báo.
- `previous` và `current` ghi `period` và `cumulative` từng kỳ. Bảng `records` ghi `period`, `quantity`, `accepted`. Mỗi biên bản có một `ref` trong phạm vi. Chỉ cộng bản đã xác nhận sau mốc trước và đến hết mốc hiện tại.
- Nếu giảm lũy kế, bổ sung `correction` có `previous_ref`, `period`, `decrease`, `confirmed`. Khi hiệu hai kỳ chưa khớp biên bản trừ điều chỉnh, giữ `change` để rà và để trống `accepted`.

Mẫu 56 − 40 = 16 m³ khớp biên bản 10 + 6. Phần 4 m³ giữa thiết kế và lũy kế cần xác minh. QA/QC kiểm chứng từ, trưởng QS rà `data.qs_line` và chuyển cả bản trích đã kiểm.

## 15 · Hợp đồng

`contract_period_review` dùng cùng các khóa công việc và kỳ của QS, thêm `drawing_revision`. Đầu tài sản ghi lần sửa điều khoản, khớp `clause_revision` trên nguồn tiền. Đặt nguyên tài sản đầu vào QS vào `qs` để tính lại đúng dự án, mốc chốt, mã việc và lần sửa. Đọc chi tiết tại `data.qs_review`.

1. `rate.unit_price_vnd` áp cho dòng QS. Hai mốc `previous`, `current` có `certified_vnd`. `current.qs_ref` trỏ về bảng QS, `other_work_vnd` là giá trị công việc khác trong kỳ theo chứng nhận. Mẫu 16 × 2 triệu cộng 468 triệu phải khớp 2,4 tỷ trừ 1,9 tỷ.
2. `deductions` có `recovery_vnd` và `retention_vnd`. Bảng `adjustments` ghi `amount_vnd`, `basis`, `confirmed`, `direction` bằng `add` hoặc `subtract` cho khoản ngoài lũy kế. Đề nghị trước thuế 500 − 60 − 25 = 415 triệu đồng. Bảng `receipts` cùng kỳ chỉ tính `amount_vnd` có `confirmed`, mẫu thực nhận 200 triệu đồng.
3. Bảng `events` ghi `event_id`, `instruction`, `amount_vnd`, `approved`, `included`, `notice_basis`, `notice_due`. Giữ riêng 80 triệu đồng chưa duyệt. Nếu khoản này đã nằm trong lũy kế thì dừng tính đề nghị. Thiếu căn cứ thì để trống hạn, chuyển pháp chế kiểm tra.

**Kiểm ngày ghi nhận.** Hai chứng nhận lũy kế phải khác số hiệu và tăng theo ngày. Phiếu thực nhận, bảng giảm trừ và điều chỉnh phải đúng mã kỳ, có ngày sau `previous.date` và đến hết `current.date`. Ngày chốt hồ sơ `as_of` muộn hơn cũng không kéo dài kỳ. Với K5, ngày 30/06 thuộc kỳ trước, còn từ 01/07 đến hết 24/07 thuộc kỳ này.

Ngày lập bảng đối chiếu hợp đồng phải từ ngày xác nhận kỳ này trở đi. Lũy kế QS kỳ trước phải có khi xác nhận hợp đồng kỳ trước. Khi lập lũy kế QS kỳ này đã phải có bản vẽ và quy tắc đo. Ngày lập bảng QS phải bằng hoặc sau ngày lập lũy kế. Bảng QS, đơn giá và chứng từ phát sinh đã tính vào lũy kế phải có khi xác nhận giá trị hợp đồng. Từng biên bản được tính và từng khoản điều chỉnh khối lượng phải thuộc cả kỳ QS lẫn kỳ hợp đồng. Chẳng hạn, chứng nhận ngày 01/07 không thể dùng biên bản ngày 11/07 và 22/07 hay bảng QS ngày 24/07. Trả lại người lập và tạm để trống phần QS quy tiền cùng đề nghị.

Phiếu PT-05 lặp nguyên dòng chỉ tính một lần. Nếu hai bản cùng mã khác ngày hoặc khác kỳ, hay một phiếu ghi ngày 29/06 nhưng gắn K5, đối chiếu lại chứng từ và để trống `received_vnd`. Đề nghị 415 triệu vẫn tính độc lập. Khi hai mốc không xác định được kỳ, chỉ giữ từng số lũy kế đọc được, để trống chênh lệch, đề nghị và thực nhận.

**Thử trả lại hồ sơ.** Giảm `qs.records[1].quantity` từ 6 còn 5. Khi nguồn còn lệch, `proposal_vnd` để trống. Sau khi QS xác minh, cập nhật `qs.current.cumulative` thành 55 và chứng nhận tương ứng `current.certified_vnd` thành 2.398.000.000. Đề nghị còn 413 triệu đồng, thực nhận giữ nguyên. Trưởng QS và kế toán rà trước khi chuyển hợp đồng.

## 16 · Tạm ứng công trường

`site_advance_review` đối chiếu `advance_id`, `party`, `cost_code`, `period` và tiền tệ VND. `opening.balance_vnd` là dư đầu. Từng dòng `vouchers` có `ref`, `amount_vnd`, `confirmed` và `kind` bằng `issued` ứng mới, `returned` nộp lại hoặc `expense` chi. Chi cần đủ `seller_tax_id`, `invoice_series`, `invoice_no`. Giữ số hóa đơn dạng chữ để bảo toàn số 0 đầu. Hai phiếu khác nhau trùng bộ khóa hóa đơn thì tách cả hai. Nếu có sổ công nợ, thêm `receivable.balance_vnd` để so số cuối kỳ.

TU-08 còn 0 + 30 − 21 − 4 = 5 triệu đồng. Chi chờ 3 triệu đồng chưa giảm số dư, còn 2 triệu đồng cần giải trình. Nếu thiếu xác nhận của khoản 21 triệu đồng, dư theo chứng từ thành 26 triệu đồng, chờ 24 triệu đồng. Thủ quỹ rà phiếu và kế toán trưởng kiểm chênh với sổ công nợ.
