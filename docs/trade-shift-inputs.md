# Rà nhật trình máy, sản lượng tổ thợ và tồn kho theo ca

Các ca 0.20 dùng hồ sơ JSON đã đăng ký trong kho dự án. Kết quả phục vụ bàn giao và đối chiếu hồ sơ với người phụ trách. Xem dòng ngắn qua `report_id`. Xuất `result_id` để lấy các số liệu, chứng từ gốc đã trích và mã cần chuyển xử lý.

## Chuẩn bị gói

Mỗi lệnh nhận một mã tệp, ví dụ `{ "source_id": "demo-equipment-shift" }`. Mỗi gói có `profile`, `role_id`, `scope`, danh sách `areas`, ngày bắt đầu ca `work_day`, ngày chốt `as_of`, mã `shift` và `sources`. Mỗi dòng có `row_id`, mã nguồn `source`, lần sửa `revision`. Mỗi dòng trong `sources` có mã nguồn và lần sửa, cùng `asset_id` và `digest` khi đã đăng ký chứng từ gốc. Có thể dùng hai giá trị `null` cho bản trích đã đính trong gói. Dùng cú pháp ngày, múi giờ và mã theo hướng dẫn v0.19. [Quy ước nguồn theo ca](shift-inputs.md)

| Tổ hoặc vị trí | Lệnh | Profile |
|---|---|---|
| Vận hành máy | `equipment_shift_review` | `equipment-shift-v1` |
| Cốp pha | `site_transfer_reconcile` | `site-transfer-formwork-v1` |
| Thợ nề | `site_output_reconcile` | `masonry-shift-output-v1` |
| Điện nước | `site_evidence_review` | `mep-installation-handover-v1` |
| Thợ sắt | `site_transfer_reconcile` | `site-transfer-rebar-v1` |
| Thợ hàn | `weld_history_review` | `weld-history-v1` |
| Thủ kho | `site_transfer_reconcile`, sau đó `stock_movement_review` | `site-transfer-stock-v1`, `site-stock-v1` |

Ba lệnh tiếp nhận ca của v0.19 vẫn đọc các profile trước. Đội trưởng nhập thay cho tổ thợ theo [phụ lục](../skills/vn-foreman/SKILL.md#phụ-lục-tổ-thợ). Trong `role_id`, giữ mã tổ của từng gói mẫu hoặc mã vị trí đối với thủ kho. Nhập số lượng bằng số không âm hoặc `null` nếu chưa có. Với vật tư, mã `panel` là tấm, `bar` là thanh, `bag` là bao, `box` là hộp, `ea` là cái. Tách `m2` diện tích và `m3` thể tích. Các đơn vị khác gồm `m`, `kg`, `t`, `L`, `set`, `point`. Giữ nguyên đơn vị theo chứng từ và đưa thiếu quy đổi về người giao hồ sơ.

## Nhật trình máy

`equipment-shift-v1` dùng mã tổ `vn-equipment-operator`. Tại đầu gói, ghi `machine_id`, `area`, `start_at`, `end_at`, `machine_source`, `meter_start`, `meter_end`, `meter_unit`, `safety_alert`, `mechanic_contact`, `safety_contact`. Đơn vị chỉ số nhận `h`, `km`, `cycle`. Trong `machine_source`, ghi mã dòng và lần sửa phiếu ca.

- `intervals` có `machine_id`, `area`, `start_at`, `end_at`, `kind` cho từng đoạn làm, chờ hoặc bảo trì (`work`, `wait`, `maintenance`). Dùng ngày giờ có múi giờ ở cả hai đầu. Khoảng có giao nhau cần cơ giới xác minh, chỉ tính giờ đã phân loại được trên các dòng độc lập.
- `output` có `machine_id`, `area`, `ticket_id`, `line_id`, `occurred_at`, `quantity`, `unit` và `confirmed_by`. Dùng `trip`, `turn`, `m3`. Có khối lượng m³ chỉ khi có phiếu m³ được xác nhận. Một dòng phiếu cùng mã, số dòng và nội dung được tính một lần.

Mẫu ca qua đêm có 8 giờ, gồm 5 giờ làm, 2 giờ chờ và 1 giờ bảo trì. Phiếu ghi 18 chuyến, cột m³ để trống. Chỉ số giảm, thiếu ảnh đồng hồ hoặc ghi nhận bất thường được chuyển cơ giới và HSE theo người nhận trong gói. Trạng thái hồ sơ bàn giao dùng để theo dõi việc này. Việc quyết định vận hành thuộc người phụ trách.

## Phiếu chuyển cốp pha, bó thép và kho

Gói `site-transfer-formwork-v1`, `site-transfer-rebar-v1` và `site-transfer-stock-v1` khai báo thêm `project`, `warehouse_contact`, `foreman`, `transfers`. Một dòng `transfers` có `item_code`, `spec`, `lot_id`, `unit`, `holder_id`, `transfer_id`, `line_id`, `ticket_id`, `kind`, `side`, `from_area`, `to_area`, `quantity`, `date` và `confirmed_by`. Dùng `kind` là `transfer` hoặc `return`. Hai đầu dùng `side` là `out` và `in`. Cùng giao dịch và dòng, giữ đúng mã hàng, lô, nơi giao nhận, đơn vị và số lượng, dùng hai mã phiếu riêng. Mã `holder_id` là mã bộ hoặc mã bó cần truy, dùng `null` cho phiếu kho theo lô. `areas` liệt kê cả nơi giao và nơi nhận. Kiểm `data.transfers` để xem hai đầu, trạng thái và bản trích gốc.

**Cốp pha.** Dùng mã tổ `vn-formwork-worker`. `sets` có `set_id`, `element_id`, `area`, bộ trường hàng hóa `item_code`, `spec`, `lot_id`, `unit`, và `item_kind` là `panel` hoặc `accessory`. Chia `received` vào các nhóm `in_use`, `on_site`, `transferred`, `returned`, `pending_check`. Ghi `reported_area_m2` riêng theo bộ, cấu kiện và khu vực. Mẫu F2 nhận 40 tấm, đang dùng 24, chuyển 10 theo LC-7, còn tại khu 4 và giữ 2 chờ xác minh. Chứng từ nhận lặp chỉ tính một lượt chuyển. Giao bảng cho đội trưởng và kho. Thời điểm tháo phải có căn cứ riêng của kỹ sư.

**Thép.** Dùng mã tổ `vn-rebar-worker` và thêm `structure_contact`. `bundles` có `bundle_id`, `element_id`, `mark`, `bbs_revision`, `area`, các trường hàng hóa cùng `opening`, `counted`. `bbs` có `element_id`, `mark`, `bbs_revision`, `area` và trích dẫn tới bảng thống kê cốt thép đã xác nhận. Có thể lập dòng này từ bản trích `revit_bbs_review` đã đối chiếu. `movements` có cùng các khóa bó và hàng, thêm `ticket_id`, `line_id`, `event`, `quantity`, `date`, `confirmed_by`. Các sự kiện là `received`, `installed`, `returned`, `fabricated`. Lượng đã gia công được theo dõi riêng vì có thể nằm trong số đã lắp. Khi chuyển giữa hai khu dùng `transfers` chung, mỗi đầu ghép về đúng bó và đúng khu. Mẫu D5/R12 có 8 + 32 − 30 − 2 = 8 thanh tồn sổ, đếm 7, lệch −1. Giao chênh lệch cho đội trưởng và kho.

## Sản lượng xây trát

`masonry-shift-output-v1` dùng mã tổ `vn-mason` và trường `foreman`. Trong `work`, ghi `area`, `room`, `wall_id`, `face`, `activity`, `drawing_revision`, `work_kind`, `gross_m2`, `rework_m2`, `deduction_rule`, `openings_complete`, `material_ticket_id`. Dùng `build` hoặc `plaster` cho công tác. Tách các dòng `new` và `repair`. Ghi diện tích gộp cho dòng mới, diện tích làm lại cho dòng sửa.

- `rules` chứa `rule_id`, `activity`, `method`, `minimum_m2`. `method` là `all` nếu trừ mọi ô mở, `none` nếu quy ước giữ diện tích gộp, hoặc `at_least` nếu trừ từ ngưỡng `minimum_m2` đã giao. Nếu chưa có quy tắc, giữ diện tích gộp và chuyển đội trưởng xác minh. Đối chiếu hình học riêng với `qs_wall_boq` khi có bản vẽ, kích thước và quy tắc đo phù hợp.
- `openings` chứa `work_row_id`, `opening_id`, `area_m2` cùng các khóa phòng, mặt, tường, công tác và lần sửa bản vẽ của `work`. Đặt `openings_complete: true` sau khi đã đối chiếu danh sách ô mở. `material_tickets` chứa `ticket_id`, `area`, `room`, `wall_id`, `material_code`, `confirmed_by`.

Trong ca mẫu, mặt hành lang M12 trát mới 24 − 3 = 21 m² theo quy tắc trừ toàn bộ ô mở. M09 có 2 m² sửa. Nếu nguồn đo của M12 khác lần sửa hoặc sai mặt tường, công cụ giữ nguyên 24 m² gộp, để trống diện tích mới và tiếp tục giữ dòng M09.

## Hồ sơ lắp đặt điện nước

`mep-installation-handover-v1` dùng mã tổ `vn-mep-installer`, thêm `mep_contact` và `qa_contact`. Trong `cases`, ghi `case_id`, `area`, `level`, `room`, `system`, `route_id`, `start_point`, `end_point`, `drawing_id`, `drawing_revision`, `quantity`, `unit`, `material_codes`, `route_changed`. Đơn vị lắp đặt là `m`, `point` hoặc `ea`.

Trong `evidence`, giữ `case_id` được yêu cầu ghép và chép nguyên các khóa thấy trên chứng từ `area`, `level`, `room`, `system`, `route_id`, `start_point`, `end_point`, `drawing_revision`. Bổ sung `document_id`, `locator`, `kind`, `material_code`, `reviewed_at`, `reviewer`, `conclusion`. Các loại gồm `drawing`, `photo`, `material`, `test`, `acceptance`, `change_authorization`. Kết luận ghi theo nguồn với `recorded`, `pass`, `fail`, `accepted`, `rejected`. Tuyến đổi hướng cần hồ sơ xác nhận thay đổi. Biên bản nghiệm thu phải đúng lượt và có thời điểm từ lúc kiểm trở đi.

Mẫu N3 có 12 m đã lắp và phiếu thử đúng tuyến. Mạch E3 có 4 điểm, phiếu lại ghi E2 nên giữ chờ. Bảng giữ riêng lượng đã lắp, phiếu thử và biên bản đã xác nhận. Chuyển kỹ sư cơ điện và QA/QC xem xét trước khi thực hiện các bước có điều kiện kỹ thuật hoặc an toàn.

## Lịch sử hàn

`weld-history-v1` dùng mã tổ `vn-welder` với `welding_contact`, `qa_contact`. Trong `welds`, ghi `element_id`, `weld_id`, `repair_no`, `area`, `map_revision`, `welder_id`, `wps_id`, `material_lot`, `performed_on`, `reported_shift`. `repair_no: 0` là mối mới. Mỗi số lớn hơn 0 là lượt sửa được ghi dưới cùng mã mối.

Trong `inspections`, ghi cùng khóa mối và lần sửa sơ đồ, thêm `report_id`, `inspection_no`, `inspected_on`, `kind`, `reviewer`, `result`. Loại báo cáo là `ndt`, `visual`, `record` hoặc `photo`. Kết luận dùng `pass`, `fail`, `pending`. Lưu ảnh vào lịch sử bằng chứng. Kết quả kiểm cần báo cáo có kết luận và người kiểm đúng lượt sửa. Ca mẫu có hai mối mới W21 và W22, một lượt sửa W18. Chỉ W21 có kết quả đúng theo KT-5. Giao hai phần chờ cho kỹ sư hàn và QA/QC.

## Thẻ kho và chuyển số liệu cho mua hàng

`site-stock-v1` dùng vai trò `vn-site-storekeeper`. Ghi `project`, `warehouse_contact`, `accounting_contact`, `procurement_contact`, `transfer_state`, `transfer_source_id`, `transfer_review_id`. Với ca không có chuyển kho, đặt `transfer_state: "none"` và hai mã nguồn chuyển bằng `null`. Nếu có chuyển, đặt `transfer_state: "recorded"` và trỏ tới đúng một gói phiếu chuyển hoặc một `result_id` của `site_transfer_reconcile`. Khi dùng `result_id`, công cụ đọc lại gói gốc theo mã lưu trên kết quả. Khác dự án, phạm vi, ca hoặc ngày chốt thì giữ chờ. Đặt `transfer_state: "unknown"` khi chưa xác định có điều chuyển.

- `lots` chứa `item_code`, `spec`, `lot_id`, `area`, `unit`, `locator`, `opening`, `counted`, `counted_on`, `counted_by`, `hold`, `pending_check`, `reserved`, `qa_status`, `qa_confirmed_by`, `qa_confirmed_on`, `reservations_confirmed`. Dùng các nhóm giữ, chờ kiểm và đã dành rời nhau. `qa_status` là `cleared`, `partial`, `hold` hoặc `unknown`.
- `movements` chứa cùng khóa lô và vị trí, thêm `ticket_id`, `line_id`, `quantity`, `date`, `confirmed_by` và `event`. Các sự kiện là `receipt`, `issue`, `return_from_work`, `supplier_return`. Phiếu từ sổ điều chuyển không nhập lại vào danh sách này.

Chuyển kho khớp chỉ tính một lần, giảm ở nơi đi và tăng ở nơi đến. Ca xi măng 120 + 80 + 5 − 65 cho 140 bao theo sổ, đếm 138 và lệch −2. Giao kế toán vật tư kiểm đếm lại. Dòng còn chờ kiểm đếm hoặc chưa xác nhận phân loại hàng được giữ trong sổ nháp.

`data.stock_check` chứa các lô đủ căn cứ chuyển sang trường `stock` của gói `procurement_delivery_review`. Bản ghi có `project`, `ref`, `revision`, `date`, `locator`, `item_code`, `spec`, `area`, `unit`, `lot_id`, `quantity`, `held`, `reserved`, `available`. `held` gộp hàng giữ và hàng chờ kiểm, `reserved` là hàng đã dành. Số nguyên đi dưới dạng số, số lẻ dưới dạng chuỗi thập phân tối đa sáu chữ số sau dấu chấm. Mẫu bàn giao mua hàng dùng `DN100`, `T08`, `LO-11`. Từ 220 m tổng, trừ 10 m giữ hoặc chờ và 30 m đã dành, còn 180 m khả dụng.

## Tái hiện

Xem các gói đầy đủ và giá trị kỳ vọng trong mô-đun mẫu. [Ca mẫu chuyên ngành](../examples/workbench/trade_shift.py)

```powershell
$env:PYTHONUTF8 = '1'
& .\.venv\Scripts\python.exe -B -m unittest -v tests.test_trade_shift_reviews
```

Bài kiểm dùng bản trích giả định. Có ca quá nửa đêm, giờ chồng, phiếu trùng hoặc thiếu một đầu, sai vị trí và đơn vị, sai lần sửa, lệch kiểm đếm, hồ sơ chờ và bàn giao sang mua hàng. Các báo cáo cần người phụ trách đối chiếu với phiếu gốc và quy định của dự án trước khi áp dụng tại công trường.
