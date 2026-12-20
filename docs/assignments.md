# Đối chiếu hồ sơ qua các lần sửa

[Chọn nghề trên trang](../index.html#reviews) · [Nhập bảng](workbench-manifest.md) · [Tra tiêu chuẩn](standards-matrix.md) · [Sáu phép kiểm ban đầu](professional-acceptance.md)

Từ mục **Theo nghề**, chọn **Xem hồ sơ qua các lần sửa**. Mỗi vị trí có một đầu việc cụ thể. Đối chứng bằng dữ liệu giả định trước, sau đó mở đúng sản phẩm bị trả và kiểm bản thay thế. Một lần sửa có thể chỉ tác động đến một phần hồ sơ.

## Chạy lại R18

```powershell
$py = '.\.venv\Scripts\python.exe'
& $py -B -X utf8 -m examples.workbench.assignments --role R18 --output .qa/kiem-r18
& $py -B -X utf8 -m examples.workbench.trial --packet .qa/kiem-r18/R18/revised/packet.json --output .qa/doc-r18
& $py -B -X utf8 -m examples.workbench.assignments --verify
```

Thay R18 bằng mã trong bảng dưới. Tên thư mục đầu ra phải mới. Lệnh đầu tạo ba bộ `base`, `invalid` và `revised`. Mở `packet.json`, so `result.json`, `review.csv` và `review.xlsx` khi có thư viện. `return.json` ghi kết quả kiểm bước thứ tư. Dùng `summary.json` để so mục tiêu và dấu của từng kết quả. Lệnh cuối kiểm lại toàn bộ [biên nhận](../examples/workbench/assignment-results.json).

## Chọn đầu việc

| Mã | Vai trò | Quy trình và lệnh chỉ đọc | Mẫu đầu vào và điều cần kiểm |
|---|---|---|---|
| R01 | [Đội trưởng thi công](../skills/vn-foreman/SKILL.md) | [crew-shift-handover](../skills/crew-shift-handover/SKILL.md) · `site_output_reconcile` | [Chuyển người giữa hai tổ trong một ca](field-records.md) · `review-r01-v1` |
| R02 | [Kỹ sư thi công](../skills/vn-site-engineer/SKILL.md) | [site-diary-review](../skills/site-diary-review/SKILL.md) · `site_output_reconcile` | [Nhật ký theo bản vẽ có hiệu lực tại giờ thi công](field-records.md) · `review-r02-v1` |
| R03 | [Giám sát và QA/QC](../skills/vn-site-qa-qc/SKILL.md) | [inspection-sample-trace](../skills/inspection-sample-trace/SKILL.md) · `qa_test_trace` | [Truy mẫu thử đến các biên bản cần kiểm lại](field-records.md) · `review-r03-v1` |
| R04 | [Kỹ sư an toàn lao động](../skills/vn-hse-engineer/SKILL.md) | [hse-shift-coverage](../skills/hse-shift-coverage/SKILL.md) · `hse_roster_reconcile` | [Đối chiếu người dự phổ biến đầu ca và người có mặt](field-records.md) · `review-r04-v1` |
| R05 | [Nhân viên vận hành máy](../skills/vn-foreman/references/crews/vn-equipment-operator.md) | [equipment-shift-log](../skills/equipment-shift-log/SKILL.md) · `equipment_shift_review` | [Ghép phiếu nhiên liệu đúng máy và ca qua đêm](trade-quantities.md) · `review-r05-v1` |
| R06 | [Thợ cốp pha](../skills/vn-foreman/references/crews/vn-formwork-worker.md) | [material-transfer](../skills/material-transfer/SKILL.md) · `site_transfer_reconcile` | [Quy đổi kiện phụ kiện theo đúng quy cách lô](trade-quantities.md) · `review-r06-v1` |
| R07 | [Thợ nề](../skills/vn-foreman/references/crews/vn-mason.md) | [masonry-shift-output](../skills/masonry-shift-output/SKILL.md) · `site_output_reconcile` | [Tách đoạn tường xây khỏi hai mặt trát](trade-quantities.md) · `review-r07-v1` |
| R08 | [Thợ điện nước](../skills/vn-foreman/references/crews/vn-mep-installer.md) | [mep-installation-handover](../skills/mep-installation-handover/SKILL.md) · `site_evidence_review` | [Theo dõi thiết bị chuyển phòng theo số sê-ri](trade-trace.md) · `review-r08-v1` |
| R09 | [Thợ sắt](../skills/vn-foreman/references/crews/vn-rebar-worker.md) | [material-transfer](../skills/material-transfer/SKILL.md) · `site_transfer_reconcile` | [So thẻ bó với quy cách từng thanh trên bảng thống kê thép](trade-trace.md) · `review-r09-v1` |
| R10 | [Thợ hàn](../skills/vn-foreman/references/crews/vn-welder.md) | [weld-traceability](../skills/weld-traceability/SKILL.md) · `weld_history_review` | [Truy vật liệu hàn theo mối và lượt sửa](trade-trace.md) · `review-r10-v1` |
| R11 | [Thủ kho công trường](../skills/vn-site-storekeeper/SKILL.md) | [material-transfer](../skills/material-transfer/SKILL.md) · `stock_movement_review` | [Đối chiếu từng đợt giao với phiếu nhập](supply-dates.md) · `review-r11-v1` |
| R12 | [Kỹ sư đấu thầu](../skills/vn-tender-engineer/SKILL.md) | [tender-addendum-review](../skills/tender-addendum-review/SKILL.md) · `tender_addendum_review` | [Theo chuỗi phụ lục thay thế nhau](quantity-revisions.md) · `review-r12-v1` |
| R13 | [Mua hàng và cung ứng](../skills/vn-procurement/SKILL.md) | [procurement-delivery-review](../skills/procurement-delivery-review/SKILL.md) · `procurement_delivery_review` | [Phân bổ một nguồn hàng cho nhiều mũi](supply-dates.md) · `review-r13-v1` |
| R14 | [Kỹ sư QS](../skills/vn-quantity-surveyor/SKILL.md) | [qs-period-review](../skills/qs-period-review/SKILL.md) · `qs_period_review` | [Giữ khối lượng khi cấu kiện tách hoặc gộp](quantity-revisions.md) · `review-r14-v1` |
| R15 | [Hợp đồng và thanh quyết toán](../skills/vn-contract-claims/SKILL.md) | [contract-event-trace](../skills/contract-event-trace/SKILL.md) · `contract_event_trace` | [Truy sự kiện, thông báo và phản hồi hợp đồng](payment-evidence.md) · `review-r15-v1` |
| R16 | [Kế toán công trường](../skills/vn-site-accountant/SKILL.md) | [invoice-allocation-review](../skills/invoice-allocation-review/SKILL.md) · `material_invoice_reconcile` | [Đối chiếu hóa đơn gộp với đơn mua và phiếu nhập](payment-evidence.md) · `review-r16-v1` |
| R17 | [Chỉ huy trưởng](../skills/vn-site-manager/SKILL.md) | [crew-shift-handover](../skills/crew-shift-handover/SKILL.md) · `site_shift_review` | [Phân bổ một biên bản cho nhiều mũi](period-management.md) · `review-r17-v1` |
| R18 | [Kỹ sư tiến độ và kiểm soát dự án](../skills/vn-planning-engineer/SKILL.md) | [project-period-review](../skills/project-period-review/SKILL.md) · `project_controls_reconcile_periods` | [Chốt hai tuần liên tiếp từ MS Project và Excel](period-controls.md) · `review-r18-v1` |
| R19 | [Điều phối dự án](../skills/vn-project-coordinator/SKILL.md) | [rfi-revision-review](../skills/rfi-revision-review/SKILL.md) · `rfi_revision_review` | [Theo việc sau họp độc lập với phản hồi RFI](period-management.md) · `review-r19-v1` |
| R20 | [Giám đốc dự án](../skills/vn-project-manager/SKILL.md) | [project-forecast-review](../skills/project-forecast-review/SKILL.md) · `project_forecast_review` | [Giải trình biến động dự báo giữa hai kỳ](period-management.md) · `review-r20-v1` |
| R21 | [Kỹ sư khảo sát trắc địa](../skills/vn-survey-engineer/SKILL.md) | [survey-control-review](../skills/survey-control-review/SKILL.md) · `survey_point_compare` | [Kiểm khép tuyến thủy chuẩn từ sổ đo](survey-epochs.md) · `review-r21-v1` |
| R22 | [Kỹ sư trắc đạc công trình](../skills/vn-construction-surveyor/SKILL.md) | [survey-control-review](../skills/survey-control-review/SKILL.md) · `survey_point_compare` | [Truy điểm hoàn công theo trạm và đợt đo](survey-epochs.md) · `review-r22-v1` |
| R23 | [Kỹ sư địa kỹ thuật](../skills/vn-geotechnical-engineer/SKILL.md) | [geotech-water-observations](../skills/geotech-water-observations/SKILL.md) · `geo_water_level_review` | [Đối chiếu chuỗi quan trắc nước theo hố](ground-references.md) · `review-r23-v1` |
| R24 | [Kiến trúc sư](../skills/vn-architect/SKILL.md) | [door-schedule-review](../skills/door-schedule-review/SKILL.md) · `design_door_reconcile` | [Đồng bộ cửa giữa mặt bằng, mặt đứng và bảng thống kê](room-openings.md) · `review-r24-v1` |
| R25 | [Thiết kế nội thất](../skills/vn-interior-designer/SKILL.md) | [room-finish-review](../skills/room-finish-review/SKILL.md) · `design_finish_reconcile` | [Kiểm kích thước đồ đóng theo ô chờ thực đo](room-openings.md) · `review-r25-v1` |
| R26 | [Kiến trúc sư cảnh quan](../skills/vn-landscape-architect/SKILL.md) | [landscape-interface-review](../skills/landscape-interface-review/SKILL.md) · `landscape_interface_review` | [Đối chiếu vùng bảo vệ cây và tuyến ngầm](ground-references.md) · `review-r26-v1` |
| R27 | [Kỹ sư kết cấu](../skills/vn-structural-engineer/SKILL.md) | [csi-analysis-review](../skills/csi-analysis-review/SKILL.md) · `csi_model_audit` | [Truy tải thiết bị từ hồ sơ cơ điện tới bảng gán tải CSI](equipment-loads.md) · `review-r27-v1` |
| R28 | [Kỹ sư cơ điện](../skills/vn-mep-engineer/SKILL.md) | [mep-test-balance](../skills/mep-test-balance/SKILL.md) · `mep_airflow_reconcile` | [Đối chiếu phiếu đo cân bằng gió với thiết kế](airflow-review.md) · `review-r28-v1` |
| R29 | [Kỹ thuật viên dựng hình BIM](../skills/vn-bim-modeler/SKILL.md) | [revit-change-reconcile](../skills/revit-change-reconcile/SKILL.md) · `revit_change_reconcile` | [Truy thay đổi mô hình đến khung nhìn và tờ PDF](print-coordination.md) · `review-r29-v1` |
| R30 | [Điều phối viên BIM](../skills/vn-bim-coordinator/SKILL.md) | [clash-bcf-review](../skills/clash-bcf-review/SKILL.md) · `clash_bcf_review` | [Theo vấn đề phối hợp khi đối tượng đổi GUID](print-coordination.md) · `review-r30-v1` |
| R31 | [Quản lý BIM](../skills/vn-bim-manager/SKILL.md) | [bim-delivery-readiness](../skills/bim-delivery-readiness/SKILL.md) · `cde_check_delivery` | [Xác nhận đúng tệp nhận, tệp đã kiểm và tệp chuyển tiếp](delivery-versions.md) · `review-r31-v1` |
| R32 | [Chuyên viên hồ sơ giấy phép](../skills/vn-permit-specialist/SKILL.md) | [permit-dossier-review](../skills/permit-dossier-review/SKILL.md) · `permit_dossier_review` | [Theo từng vòng bổ sung hồ sơ cùng chỉ tiêu](permit-operations.md) · `review-r32-v1` |
| R33 | [Quản lý vận hành và bảo trì](../skills/vn-facility-manager/SKILL.md) | [fm-workorder-review](../skills/fm-workorder-review/SKILL.md) · `fm_workorder_review` | [Chuyển tiếp phiếu quá hạn ngoài kỳ báo cáo](permit-operations.md) · `review-r33-v1` |
| R34 | [BIM Specialist](../skills/vn-bim-specialist/SKILL.md) | [bim-rule-authoring](../skills/bim-rule-authoring/SKILL.md) · `bim_rule_pack_review` | [Xác định đúng đối tượng phải áp dụng quy tắc](asset-requirements.md) · `review-r34-v1` |
| R35 | [BIM Consultant](../skills/vn-bim-consultant/SKILL.md) | [bim-requirements-trace](../skills/bim-requirements-trace/SKILL.md) · `bim_requirements_trace` | [Đo mức đáp ứng yêu cầu theo danh mục tài sản độc lập](asset-requirements.md) · `review-r35-v1` |
| R36 | [Kỹ sư Shopdrawing](../skills/vn-shopdrawing-engineer/SKILL.md) | [shopdrawing-print-review](../skills/shopdrawing-print-review/SKILL.md) · `shopdrawing_print_check` | [Kiểm bản in thử theo từng tờ và khung nhìn](print-coordination.md) · `review-r36-v1` |
<!-- TASK-ROWS -->

## Khi nhận bộ hồ sơ đã được phép đọc

1. Xác nhận dự án, vai trò, sản phẩm, ngày chốt và hai lần sửa. Dùng `work_route` theo [hướng dẫn nhận việc](assignment-routing.md). Mỗi nhiệm vụ ở đây dùng một bản kê JSON được đăng ký trong kho cục bộ. Đối số lệnh là `source_id`. Khi tên lệnh trùng với bài cũ, giá trị `profile` trong bản kê phân biệt đúng nghiệp vụ.
2. Tách mỗi bảng thành một tệp JSON riêng. Dùng `project`, `scope`, `revision`, `table`, `rows`. Mỗi dòng có `id` riêng, gồm chữ số, chữ Latin, dấu chấm, gạch nối hoặc gạch dưới và bắt đầu bằng chữ hoặc số. Mã dòng dùng để truy nguồn. Mã phiếu, công việc, thiết bị hoặc chứng từ là khóa nghiệp vụ riêng. Giữ đơn vị và giá trị nguồn. Xem tên trường và tình huống cụ thể trong hướng dẫn của từng nghề bên trên.
3. Trong bản kê ghi `mode` là `project` cho hồ sơ công việc, `sample` cho mẫu. Giữ `profile`, `role_id`, `project`, `scope`, `revision`, `as_of` dạng YYYY-MM-DD. Với mỗi bảng trong `sources`, ghi `asset_id`, `revision`, `sha256` và `authorized`. Mã băm phải lấy theo chính tệp đã đăng ký. Chỉ khai quyền khi có căn cứ. Cờ này không cấp quyền. Không đổi cờ mẫu để biến dữ liệu thử thành hồ sơ công trình.
4. Dùng [lệnh cục bộ](workbench.md) hoặc MCP trong cùng kho. Đối chiếu `report_id`, `result_id`, `csv_id` và `workbook_id`. Từ mỗi dòng kết quả, mở `evidence_rows` để tìm bảng, mã nguồn, lần sửa và vị trí dòng tính từ 1. Đọc `trace.sources` để đối chiếu dấu. Khi bản kê sai quyền, sai dự án hoặc trỏ sai bảng, dừng trước khi tính. Khi chỉ một dòng nghiệp vụ có vấn đề, giữ kết quả độc lập có căn cứ.
5. Tách công việc có sai lệch, người nhận và điểm cần xử lý. Giữ cả nguồn trước và sau bằng các mã khác nhau. Chỉ khi được giao mới dùng `project_checkpoint` để lưu. Dùng `project_resume` đúng dự án và vai trò, xem mã nguồn còn hiện hành trước khi tiếp tục. Các phép thử trả lại chạy trong kho tạm riêng, không gửi thông báo, không cấp quyền hay xác nhận hồ sơ thay cho người duyệt.

Có hai cách nhận bảng phẳng từ CSV, JSON và Excel. Dùng [ghép một bảng hoặc nhập theo nhóm](workbench-manifest.md#nhập-vào-hồ-sơ-nghề-qua-source_id) qua bản kê có đúng mã nghề. Xem mẫu quan trắc R23 để đối chiếu lần sửa và dấu của gói sau khi nhập. Với dữ liệu lồng nhau, giữ nguyên JSON theo cấu trúc đã mô tả. Trong kết quả đối chiếu, kiểm `review_mode` và các cột dự án, phạm vi, ngày chốt, lần sửa trước khi dùng số liệu.

## Phạm vi nghiệm thu

[Kiểm 360 ca, 108 câu và 12 tuyến](acceptance-35.md) · [Tải sổ đối chứng](../examples/workbench/assurance-results.xlsx).

Mỗi nhóm kiểm ba bộ dữ liệu, rồi lưu lại đúng dòng bị trả, đối chiếu phản hồi và mở lại phiên bản đã sửa trong dự án giả định. Kiểm riêng vai trò người nhận và một dự án khác. Chỉ tính một lần trả nhận trong tổng bốn ca, không cộng thêm số lần đọc tệp. Số liệu tính tay là tình huống giả định. Cần [người có thẩm quyền và dữ liệu tại đơn vị](../ROADMAP.md#điều-kiện-còn-chờ-trước-khi-kết-luận-tại-đơn-vị) trước khi áp dụng.
