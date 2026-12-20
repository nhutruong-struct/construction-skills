---
name: material-transfer
description: "Ghép phiếu giao nhận cốp pha, thép và vật tư kho, kiểm chênh lệch sổ với thực đếm và tách phần khả dụng để mua hàng."
license: MIT
metadata:
  version: "0.36.0"
  domain: coordination
  locale: vi-VN
---

# Luân chuyển vật tư, kiểm kê và thẻ kho

> Chốt thẻ kho xi măng, so số sổ với số đếm và tách hàng giữ lại.

1. Chốt khu, ca, kho, mã lô hoặc bộ, quy cách, đơn vị và hai đầu phiếu chuyển. Không chuyển một chiều hoặc cộng phiếu lặp. Dùng `site_transfer_reconcile` cho tổ cốp pha, cốt thép hoặc phiếu điều chuyển của kho.
2. Bộ F2 gồm 40 tấm, 24 đang dùng, 10 đã chuyển, 4 còn tại khu và 2 chờ kiểm. Đối chiếu LC-7 với chữ ký bên nhận trước khi chốt. R12 có 8 + 32 − 30 − 2 = 8 thanh theo sổ, kiểm thấy 7. Thép đã gia công không bị trừ lần nữa khi lắp.
3. Với `stock_movement_review`, tính tồn từ đầu kỳ, nhập, xuất, trả và điều chuyển đã khớp. Mẫu 120 + 80 + 5 − 65 = 140 bao, đếm 138. Lập phiếu lệch −2 bao và giữ trống tồn khả dụng cho đến khi có căn cứ.
4. Khi đủ phiếu, gạt phần giữ chỗ và phần chờ kiểm khỏi lượng có thể cấp. Xuất `data.stock_check` theo đúng lô để đối chiếu nhu cầu. Giao đội trưởng, thủ kho và kế toán vật tư rà bản nháp. Không sửa sổ chính thức.

## Lệnh Hub

- `stock_movement_review` · Khớp phiếu nhập, xuất, trả và chuyển theo vị trí, quy cách, lô, đơn vị. Tách phần chờ kiểm, giữ chỗ và chênh lệch kiểm kê.
- `site_transfer_reconcile` · Đọc mã phiếu, kho đi, vị trí nhận, ngày giao, quy cách và số lượng. Ghép hai đầu trước khi ghi nhận biến động trong bản nháp.

Chỉ dùng nguồn đã được phép đọc trong cùng dự án. Đọc các dòng cần xử lý bằng `read_report` với `report_id`. Mở `result_id` để xem số liệu và nguồn đầy đủ, `csv_id` để đối chiếu từng dòng hoặc `workbook_id` nếu có Excel. Kết quả là bản nháp chờ người kiểm.

## Kiểm lại trước khi bàn giao

Khi số thanh khác phiếu gốc, giữ chênh theo phiếu đã phát hành. Đề nghị đếm lại và ghi nguồn thay thế. Không sửa ngược phiếu cũ.

## R06 · Quy đổi kiện phụ kiện theo đúng quy cách lô

Với `site_transfer_reconcile`, dùng `source_id` trỏ bản kê `review-r06-v1` với mã tổ `vn-formwork-worker`. Đội trưởng nhập thay theo [phụ lục tổ cốp pha](../vn-foreman/references/crews/vn-formwork-worker.md). Kiểm quyền đọc, dự án, phạm vi và lần sửa của từng bảng. Nhận nhãn kiện, mã phụ kiện, lô, phiếu giao nhận, quy cách cái/hộp có hiệu lực và số đếm lẻ. Giữ đơn vị gốc, xử lý riêng hộp đã mở và phiếu trả.

Bộ nguồn mẫu gồm `lots`, `labels`, `movements`, `counts`.

Ba hộp nguyên có nhãn 50 cái/hộp, thực đếm 148 cái. Báo thiếu 2 cái. Thiếu nhãn cả lô thì chỉ ghi 3 hộp và 148 cái, chưa tính chênh. Lô 40 cái/hộp không dùng tỷ lệ của lô trước.

Giao bảng đối chiếu theo kiện và vị trí cho đội trưởng cốp pha và thủ kho. Khi bổ sung nhãn, chỉ tính lại kiện liên quan. Đọc `evidence_rows` để tìm mã và vị trí từng dòng đã dùng. Nếu có hồ sơ bị trả, giữ bản cũ để người nhận kiểm tra lại.

## R09 · So thẻ bó với quy cách từng thanh trên bảng thống kê thép

Với `site_transfer_reconcile`, dùng `source_id` trỏ bản kê `review-r09-v1` với mã tổ `vn-rebar-worker`. Đội trưởng nhập thay theo [phụ lục tổ thợ sắt](../vn-foreman/references/crews/vn-rebar-worker.md). Kiểm quyền đọc, dự án, phạm vi và lần sửa của từng bảng. Đội kỹ thuật cung cấp bảng thống kê cắt uốn đã kiểm qua `rebar-bbs`. Ghép thẻ bó theo cấu kiện, ký hiệu thanh, lần sửa, mác, đường kính và chiều dài mm. Tách đếm thanh khỏi tính khối lượng.

Bộ nguồn mẫu gồm `shifts`, `bbs`, `cards`, `receipts`.

Hai bó cùng Ø12. Bảng ghi 6.000 mm/thanh, thẻ lần lượt 6.000 và 5.800 mm. Một bó khớp, một bó lệch −200 mm/thanh. Thiếu chiều dài thì giữ chờ, không suy từ số thanh.

Giao bảng lệch theo bó cho đội trưởng thép, kỹ sư kết cấu và thủ kho. Không phát lệnh cắt hoặc tự điều chỉnh sổ kho. Đọc `evidence_rows` để tìm mã và vị trí từng dòng đã dùng. Nếu có hồ sơ bị trả, giữ bản cũ để người nhận kiểm tra lại.

## R11 · Đối chiếu từng đợt giao với phiếu nhập

Với `stock_movement_review`, dùng `source_id` trỏ bản kê `review-r11-v1` của `vn-site-storekeeper`. Kiểm quyền đọc, dự án, phạm vi và lần sửa của từng bảng. Nhập mã đơn mua, dòng hàng, đợt, địa điểm, quy cách, lô, đơn vị, phiếu giao, phiếu cân khi hồ sơ yêu cầu và phiếu nhập. Phân biệt đã đến cổng với đã nhập và khả dụng.

Bộ nguồn mẫu gồm `orders`, `deliveries`, `receipts`, `returns`, `weighing`.

Đợt 1 giao 80 bao, nhập 76 bao, còn 4 bao cần giải trình. Nhập lặp phiếu 76 vẫn chỉ tính 76. Đợt 2 bù 4 bao phải nối được với đợt thiếu. Thiếu chứng từ bắt buộc thì giữ riêng dòng đó.

Giao bảng hàng đến, đã nhập, còn thiếu và đang bị giữ cho mua hàng và kế toán vật tư. Giữ riêng số đếm thực tế. Đọc `evidence_rows` để tìm mã và vị trí từng dòng đã dùng. Nếu có hồ sơ bị trả, giữ bản cũ để người nhận kiểm tra lại.
