# Sổ tay tra cứu kỹ năng theo vị trí xây dựng tại Việt Nam

Phạm vi chính là công trình dân dụng có kết cấu bê tông cốt thép. Các quy trình mẫu chưa bao quát cầu đường, hạ tầng kỹ thuật hay công trình công nghiệp.

Gói `vn-nhan-viec.zip` gồm 38 hướng dẫn nghề, 11 phụ lục tổ thợ, 54 hướng dẫn nghiệp vụ và nội dung chung của 5 skill nhận việc. Bảng nguồn pháp lý cần đối chiếu nằm trong `references/legal-sources.md` của gói. Xem [chỉ mục căn cứ cần xác minh](standards-starter.md) và [cách nhập bảng ngay trong hội thoại](workbench-input.md#nhập-bảng-qua-hội-thoại).

[Kết quả v0.36.0](acceptance-35.md) · 360 ca theo nghề, 108 câu giao việc, 324 tình huống phải dừng và 12 tuyến bàn giao. Các vị trí hiện vẫn chờ thử tại đơn vị.

[Hồ sơ bổ sung theo nghề](assignments.md) · [Bảng lệnh của 36 hồ sơ đối chứng](professional-acceptance.md) · [Làm thử và xuất tệp](workbench.md)

**38 gói nghề nghiệp, 5 nhóm.** Có thể [tra nghề bằng lời giới thiệu](../index.html) hoặc chọn theo người chịu trách nhiệm về đầu ra. Bấm tên nghề để xem quy trình và ca kiểm thử, hoặc bấm cột biểu mẫu để lấy sổ CSV. Cột công cụ là danh sách theo thiết kế. Với Hub Python cục bộ, kiểm tra `tools/list` để biết công cụ nào dùng được ở chế độ hiện tại. [Xử lý tệp OpenBIM và DXF](file-workers.md) cùng [dữ liệu bảng](tables.md) đã có bản chạy tại máy. Xem [kết quả thực dùng theo ứng dụng](acceptance.md) và [phạm vi CDE chỉ đọc mô phỏng](cde-snapshot.md).

[Thực hành theo nghề](../index.html#reviews) gồm tệp đầu vào, bảng kiểm và tệp đầu ra. Mọi vị trí có thể tra căn cứ bằng `standard_lookup` và `standard_clause_trace` với danh mục được cấp.

Ví dụ, khi một sàn thay đổi khối lượng, kỹ sư thi công báo sản lượng, QA/QC đối chiếu biên bản, QS xác định khối lượng kỳ này, hợp đồng tính giá trị đề nghị, kế toán đối soát chứng từ. Các số này có thể khác nhau một cách hợp lệ. Đừng cộng chúng lại.

## Quản lý và điều hành dự án

| Vị trí và quy trình | Sổ CSV theo vị trí | Công cụ dự kiến ngoài kiểm tra sổ |
|---|---|---|
| [Giám đốc dự án (PM)](../skills/vn-project-manager/SKILL.md) | [Báo cáo điều hành tuần, dự báo chi phí khi hoàn thành được cập nhật hằng tháng và sổ theo dõi quyết định](../skills/vn-project-manager/templates/ledger.csv) | `cost_estimate`, `schedule_cpm`, `cde_check_delivery`, `cde_reconcile_delivery`, `bim_link_4d5d`, `project_schedule_import`, `progress_quantity_track`, `labor_capacity_review`, `schedule_update_review`, `project_controls_report`, `project_forecast_review`, `schedule_risk`, `schedule_optimize` |
| [Tư vấn BIM](../skills/vn-bim-consultant/SKILL.md) | [Ma trận yêu cầu BIM, căn cứ đáp ứng và kế hoạch thí điểm cho bên thuê](../skills/vn-bim-consultant/templates/ledger.csv) | `cde_check_delivery`, `bim_requirements_trace` |
| [Chỉ huy trưởng công trường](../skills/vn-site-manager/SKILL.md) | [Phiếu giao ban, danh sách các mũi thi công đang chờ và báo cáo sản lượng theo ca](../skills/vn-site-manager/templates/ledger.csv) | `schedule_cpm`, `docs_preflight`, `labor_capacity_review`, `site_shift_review` |
| [Kỹ sư quản lý tiến độ](../skills/vn-planning-engineer/SKILL.md) | [Báo cáo đường găng, kế hoạch thi công ngắn hạn và danh sách vướng mắc](../skills/vn-planning-engineer/templates/ledger.csv) | `schedule_import`, `schedule_cpm`, `schedule_risk`, `schedule_optimize`, `bim_link_4d5d`, `project_schedule_import`, `progress_quantity_track`, `labor_capacity_review`, `schedule_update_review`, `project_controls_report` |
| [Trưởng nhóm và nhân viên điều phối dự án](../skills/vn-project-coordinator/SKILL.md) | [Sổ theo dõi RFI và hồ sơ trình duyệt, dự thảo biên bản họp và bảng theo dõi quyết định](../skills/vn-project-coordinator/templates/ledger.csv) | `docs_build_register`, `cde_check_delivery`, `cde_reconcile_delivery`, `bcf_propose_topics`, `project_schedule_import`, `progress_quantity_track`, `labor_capacity_review`, `schedule_update_review`, `project_controls_report`, `rfi_revision_review`, `schedule_risk`, `schedule_optimize` |
| [Cán bộ Ban quản lý dự án](../skills/vn-owner-pmu/SKILL.md) | [Sổ hồ sơ trình, mốc tiến độ, thanh toán theo hợp đồng và việc chờ chủ đầu tư quyết định](../skills/vn-owner-pmu/templates/ledger.csv) | `project_forecast_review`, `cde_check_delivery`, `contract_period_review`, `project_controls_report` |

## Thiết kế và tư vấn

| Vị trí và quy trình | Sổ CSV theo vị trí | Công cụ dự kiến ngoài kiểm tra sổ |
|---|---|---|
| [Kiến trúc sư](../skills/vn-architect/SKILL.md) | [Bảng đối chiếu công năng và diện tích theo phòng](../skills/vn-architect/templates/ledger.csv) | `design_check_rules`, `design_rank_layouts`, `revit_query`, `docs_preflight`, `cad_audit`, `design_room_reconcile` |
| [Kỹ sư kết cấu](../skills/vn-structural-engineer/SKILL.md) | [Sổ đối soát cấu kiện giữa bản tính và hồ sơ kết cấu](../skills/vn-structural-engineer/templates/ledger.csv) | `design_check_rules`, `design_structural_options`, `revit_query`, `qto_diff`, `csi_tables_import`, `csi_model_audit`, `csi_results_compare`, `structural_revision_reconcile` |
| [Kỹ sư cơ điện công trình](../skills/vn-mep-engineer/SKILL.md) | [Ma trận đấu nối và phối hợp thiết bị cơ điện](../skills/vn-mep-engineer/templates/ledger.csv) | `revit_query`, `revit_propose_elements`, `bim_detect_clashes`, `ifc_validate_ids`, `mep_connection_reconcile` |
| [Kỹ thuật viên dựng hình BIM](../skills/vn-bim-modeler/SKILL.md) | [Nhật ký cập nhật và tự kiểm mô hình bộ môn](../skills/vn-bim-modeler/templates/ledger.csv) | `revit_query`, `revit_propose_elements`, `revit_propose_parameters`, `cad_propose_layers`, `ifc_validate_ids`, `revit_change_reconcile` |
| [Điều phối viên BIM](../skills/vn-bim-coordinator/SKILL.md) | [Sổ theo dõi các vấn đề phối hợp qua BCF và kết quả kiểm tra liên bộ môn](../skills/vn-bim-coordinator/templates/ledger.csv) | `ifc_index`, `bim_detect_clashes`, `bim_group_clashes`, `bcf_propose_topics`, `navis_propose_test`, `revit_propose_links`, `bim_link_4d5d`, `bim_federation_preflight` |
| [Kỹ sư triển khai bản vẽ thi công](../skills/vn-shopdrawing-engineer/SKILL.md) | [Danh mục tờ bản vẽ thi công, bảng tự kiểm và sổ yêu cầu làm rõ](../skills/vn-shopdrawing-engineer/templates/ledger.csv) | `cad_shopdrawing`, `revit_model_package`, `clash_bcf_review`, `revit_bbs_review`, `shopdrawing_package_review`, `docs_propose_batch` |
| [Quản lý BIM](../skills/vn-bim-manager/SKILL.md) | [Ma trận trách nhiệm và sổ kiểm soát giao nộp BIM](../skills/vn-bim-manager/templates/ledger.csv) | `cde_check_delivery`, `cde_reconcile_delivery`, `bim_check_classification`, `ifc_validate_ids`, `bim_handover`, `cde_propose_sync`, `bim_rule_pack_review`, `bim_requirements_trace`, `docs_propose_batch` |
| [Chuyên gia kỹ thuật BIM](../skills/vn-bim-specialist/SKILL.md) | [Bộ quy tắc dữ liệu và báo cáo kiểm tra mô hình theo từng đối tượng](../skills/vn-bim-specialist/templates/ledger.csv) | `ifc_index`, `ifc_validate_ids`, `bim_rule_pack_review` |
| [Kỹ sư khảo sát trắc địa phục vụ thiết kế](../skills/vn-survey-engineer/SKILL.md) | [Bảng kiểm điểm đo và hồ sơ nền địa hình thiết kế](../skills/vn-survey-engineer/templates/ledger.csv) | `cad_audit`, `revit_propose_links`, `survey_point_compare` |
| [Kỹ sư địa kỹ thuật và địa chất công trình](../skills/vn-geotechnical-engineer/SKILL.md) | [Bảng truy xuất mẫu và kiểm tra đầu vào địa kỹ thuật](../skills/vn-geotechnical-engineer/templates/ledger.csv) | `design_check_rules`, `docs_build_register`, `geo_sample_trace` |
| [Kiến trúc sư cảnh quan](../skills/vn-landscape-architect/SKILL.md) | [Bảng thống kê cảnh quan và sổ phối hợp điểm tiếp giáp](../skills/vn-landscape-architect/templates/ledger.csv) | `cad_audit`, `cad_propose_entities`, `qto_extract`, `docs_preflight`, `landscape_interface_review` |
| [Nhà thiết kế nội thất](../skills/vn-interior-designer/SKILL.md) | [Bảng hoàn thiện phòng và danh mục nội thất chờ duyệt](../skills/vn-interior-designer/templates/ledger.csv) | `cad_audit`, `docs_propose_sheets`, `qto_extract`, `docs_preflight`, `design_finish_reconcile` |
| [Kỹ sư phòng cháy chữa cháy](../skills/vn-fire-protection-engineer/SKILL.md) | [Bảng đối chiếu hồ sơ thẩm duyệt, thay đổi thiết kế và hồ sơ nghiệm thu phòng cháy chữa cháy](../skills/vn-fire-protection-engineer/templates/ledger.csv) | `standard_clause_trace`, `docs_build_register` |

## Thi công và kỹ thuật hiện trường

| Vị trí và quy trình | Sổ CSV theo vị trí | Công cụ dự kiến ngoài kiểm tra sổ |
|---|---|---|
| [Kỹ sư QA/QC nhà thầu](../skills/vn-site-qa-qc/SKILL.md) | [Hồ sơ tự kiểm, phiếu yêu cầu nghiệm thu và sổ theo dõi phiếu không phù hợp (NCR)](../skills/vn-site-qa-qc/templates/ledger.csv) | `docs_preflight`, `cde_check_delivery`, `ifc_validate_ids`, `site_evidence_review`, `qa_test_trace` |
| [Kỹ sư thi công](../skills/vn-site-engineer/SKILL.md) | [Nhật ký thi công ngày và bảng điều chỉnh kế hoạch ca tiếp theo](../skills/vn-site-engineer/templates/ledger.csv) | `docs_build_register`, `qto_extract`, `schedule_cpm`, `progress_quantity_track`, `site_output_reconcile` |
| [Kỹ sư trắc đạc công trình](../skills/vn-construction-surveyor/SKILL.md) | [Bảng đối chiếu tọa độ hoàn công, ghi rõ sai lệch âm hoặc dương và các điểm cần đo lại](../skills/vn-construction-surveyor/templates/ledger.csv) | `cad_audit`, `qto_diff`, `survey_point_compare` |
| [Đội trưởng thi công và giám sát tổ thợ](../skills/vn-foreman/SKILL.md) | [Phiếu phân công và sổ bàn giao ca của đội kèm đối chiếu dụng cụ](../skills/vn-foreman/templates/ledger.csv) | `docs_build_register`, `site_output_reconcile`, `site_transfer_reconcile`, `site_evidence_review`, `weld_history_review`, `equipment_shift_review` |
| [Kỹ sư an toàn lao động (HSE)](../skills/vn-hse-engineer/SKILL.md) | [Sổ theo dõi kiến nghị HSE và bảng bàn giao các mục chưa đóng theo ca](../skills/vn-hse-engineer/templates/ledger.csv) | `docs_build_register`, `site_evidence_review` |
| [Kỹ sư chạy thử và nghiệm thu vận hành hệ thống](../skills/vn-commissioning-engineer/SKILL.md) | [Bảng đối chiếu phiếu chạy thử theo hệ, chế độ và từng điểm đo, kèm danh sách đo lại](../skills/vn-commissioning-engineer/templates/ledger.csv) | `mep_airflow_reconcile`, `mep_connection_reconcile` |
| [Thí nghiệm viên vật liệu](../skills/vn-materials-technician/SKILL.md) | [Sổ truy xuất mẫu, lịch sử phiếu thí nghiệm và danh sách biên bản cần rà lại](../skills/vn-materials-technician/templates/ledger.csv) | `qa_test_trace` |
| [Kỹ sư thi công cơ điện hiện trường](../skills/vn-mep-site-engineer/SKILL.md) | [Kế hoạch lắp đặt, bảng theo dõi phiếu thử áp, thử kín và bàn giao từng hệ cơ điện](../skills/vn-mep-site-engineer/templates/ledger.csv) | `mep_connection_reconcile`, `site_evidence_review` |
| [Kỹ sư tư vấn giám sát](../skills/vn-supervision-consultant/SKILL.md) | [Nhật ký giám sát, dự thảo ý kiến trên phiếu yêu cầu nghiệm thu và báo cáo tồn tại](../skills/vn-supervision-consultant/templates/ledger.csv) | `qa_test_trace`, `site_evidence_review`, `qa_inspection_dossier` |

## Kinh tế, đấu thầu và quản lý chi phí

| Vị trí và quy trình | Sổ CSV theo vị trí | Công cụ dự kiến ngoài kiểm tra sổ |
|---|---|---|
| [Kỹ sư QS – Bóc tách và kiểm soát khối lượng](../skills/vn-quantity-surveyor/SKILL.md) | [Bảng đối chiếu khối lượng nghiệm thu và phát sinh theo mã BOQ](../skills/vn-quantity-surveyor/templates/ledger.csv) | `qto_extract`, `qto_map_boq`, `qto_diff`, `cost_estimate`, `bim_link_4d5d`, `progress_quantity_track`, `qs_period_review` |
| [Kỹ sư đấu thầu xây lắp](../skills/vn-tender-engineer/SKILL.md) | [Ma trận đáp ứng hồ sơ mời thầu và bảng rà soát giá dự thầu](../skills/vn-tender-engineer/templates/ledger.csv) | `qto_map_boq`, `cost_estimate`, `cost_sensitivity`, `tender_addendum_review` |
| [Chuyên viên hợp đồng, thanh quyết toán và yêu cầu bồi hoàn](../skills/vn-contract-claims/SKILL.md) | [Bảng thanh quyết toán và sổ theo dõi yêu cầu phát sinh](../skills/vn-contract-claims/templates/ledger.csv) | `qto_diff`, `schedule_cpm`, `cost_report`, `contract_period_review` |
| [Chuyên viên mua hàng và cung ứng vật tư công trường](../skills/vn-procurement/SKILL.md) | [Bảng tính lượng vật tư cần mua thêm, bảng so sánh báo giá và lịch giao hàng](../skills/vn-procurement/templates/ledger.csv) | `cost_sensitivity`, `qto_map_boq`, `procurement_delivery_review` |
| [Kỹ sư dự toán](../skills/vn-estimator/SKILL.md) | [Bảng dự toán theo định mức và đơn giá địa bàn kèm phân tích vật tư](../skills/vn-estimator/templates/ledger.csv) | `qs_period_review`, `cost_estimate`, `cost_sensitivity`, `qto_map_boq` |

## Vận hành, pháp lý và hỗ trợ

| Vị trí và quy trình | Sổ CSV theo vị trí | Công cụ dự kiến ngoài kiểm tra sổ |
|---|---|---|
| [Quản lý vận hành và bảo trì tòa nhà](../skills/vn-facility-manager/SKILL.md) | [Sổ tài sản và lịch bảo trì kèm tình trạng phiếu công việc](../skills/vn-facility-manager/templates/ledger.csv) | `bim_handover`, `ifc_validate_ids`, `fm_workorder_review` |
| [Chuyên viên pháp lý dự án và hồ sơ giấy phép xây dựng](../skills/vn-permit-specialist/SKILL.md) | [Danh mục hồ sơ cấp phép và sổ theo dõi yêu cầu bổ sung](../skills/vn-permit-specialist/templates/ledger.csv) | `docs_build_register`, `cde_check_delivery`, `permit_dossier_review` |
| [Thủ kho công trường](../skills/vn-site-storekeeper/SKILL.md) | [Thẻ kho theo lô và biên bản đối chiếu số lượng nhập, xuất, tồn cuối ca](../skills/vn-site-storekeeper/templates/ledger.csv) | `qto_map_boq`, `site_transfer_reconcile`, `stock_movement_review` |
| [Kế toán công trường](../skills/vn-site-accountant/SKILL.md) | [Bảng đối chiếu tạm ứng, công nợ và chi phí công trường cuối kỳ](../skills/vn-site-accountant/templates/ledger.csv) | `cost_report`, `site_advance_review` |
| [Kỹ sư hồ sơ hoàn công và thanh quyết toán](../skills/vn-closeout-engineer/SKILL.md) | [Danh mục hoàn công, sổ phát hành và thu hồi bản vẽ, bảng nối hồ sơ quyết toán](../skills/vn-closeout-engineer/templates/ledger.csv) | `cde_check_delivery`, `docs_build_register`, `docs_preflight` |


## Báo cáo của tổ thợ

Đội trưởng nhập thay theo [11 phụ lục và sổ riêng của từng tổ](../skills/vn-foreman/SKILL.md#phụ-lục-tổ-thợ). Người phụ trách thầu phụ nhỏ dùng cùng quy trình. Với giàn giáo và xi nhan cẩu, chỉ rà hồ sơ và điều kiện dừng việc.

## Áp dụng cho một dự án tại Việt Nam

**Thiết lập một lần cho từng bên tham gia.** Tách chủ đầu tư, ban quản lý, tư vấn thiết kế, tư vấn giám sát, tổng thầu và thầu phụ. Khai báo ai lập, ai kiểm, ai chấp thuận, ai nhận từng loại hồ sơ. Dùng danh sách ủy quyền cụ thể cho hợp đồng và giai đoạn. Tên chức danh giúp chọn quy trình. Quyền sửa, ký, chuyển tiền và phát hành lấy từ danh tính đã xác thực cùng ma trận phân quyền.

1. Khóa mã dự án, gói, WBS, BOQ, tầng, trục, bộ môn, nhà thầu, lần sửa và mục đích phát hành. Tách bản được dùng ở hiện trường khỏi bản để tham khảo hoặc lấy ý kiến.
2. Dùng ngày chốt theo `Asia/Ho_Chi_Minh`, lưu sự kiện theo thời gian ISO 8601 có múi giờ. Lịch làm việc, ngày nghỉ, cách đếm thời hạn lấy theo dự án. CSV dùng UTF-8, dấu phẩy phân cột và dấu chấm thập phân trong trường số máy đọc. Khi mở trong Excel, nhập qua trình nhập CSV và giữ mã như `0012` dưới dạng văn bản. Không đoán đơn vị, dấu phân cách hàng nghìn hay cơ sở VAT.
3. Chọn sổ theo nghề. Một bản dùng cho một dự án, gói và kỳ. Năm cột đầu là mã dòng duy nhất, người chịu trách nhiệm theo dõi, hạn, trạng thái xử lý và mã chứng cứ. Các cột sau giữ thông tin nghiệp vụ. Hạn nội bộ khác với hạn hợp đồng. Không tự đặt hạn pháp lý. `DA_DOI_CHIEU` chỉ ghi nhận việc kiểm tra hồ sơ.
4. Với tổ thợ, nhận báo cáo ngắn qua văn bản, ví dụ “T4, trục B, M12, 21 m² mới, 2 m² sửa M09, ảnh A03”. Chép nguyên số báo, tách việc làm lại, ghi nguồn và chuyển đội trưởng xác nhận. Nếu mất mạng, giữ mã dòng cục bộ và đối chiếu trước khi nhập lại. Không dùng ảnh thay kết quả đo, chữ ký hay xác nhận hiện trường.
5. Đóng gói bàn giao theo từng người nhận. Đính kèm số dòng đủ chứng cứ, số còn vướng, số chưa đối chiếu, người xử lý và hạn. Chỉ chia sẻ thông tin cần thiết. Hồ sơ nhân sự, danh tính, đơn giá và tài khoản không đi vào báo cáo chung.

### Chạy thử khi kết ca

```shell
python -m servers.ledger vn-site-qa-qc examples/site-handover.csv --as-of 2026-12-18
```

Lệnh chỉ cần Python 3.13 và thư viện chuẩn. [Sổ mẫu](../examples/site-handover.csv) có ba lô. T01 có BB-11. T02 thiếu phiếu vật tư và đã quá hạn. T03 có ảnh sửa nhưng NCR-08 còn chờ kiểm lại. Kỳ vọng ba dòng, một thiếu thông tin, không trùng mã, một quá hạn, hai đang chờ. Một dòng có thể thuộc nhiều nhóm. Xem số dòng trong `first_50_issues`. Mỗi lỗi được tham chiếu theo dòng kết thúc bản ghi CSV, kể cả khi ô chứa xuống dòng.

CLI kiểm cấu trúc, ô trống, hạn dạng YYYY-MM-DD, trạng thái, mã trùng không phân biệt hoa thường. Chỉ tính quá hạn sau ngày hẹn với hồ sơ còn mở hoặc thiếu dữ liệu. Mã trùng tính theo số mã khác nhau bị lặp. Giới hạn 8 MiB và 20.000 dòng. CLI đọc tại chỗ, không tải chứng cứ, không xác nhận tính xác thực hay tự tạo biên bản. Định danh `local_…` dùng đối chiếu lần chạy, không phải mã có thể truy cập trên server. Tệp đầu vào sai cấu trúc làm lệnh trả lỗi. Có phát hiện nghiệp vụ vẫn là một lần chạy thành công.

### Luồng kiểm chứng từ hiện trường đến thanh toán

Giả sử một hạng mục có kế hoạch 80 m², tổ báo mới 65 m² và biên bản mới xác nhận 50 m² ở đúng kỳ. Hai chênh lệch cùng bằng 15 m² nhưng cần người xử lý khác nhau.

| Người nhận | Hành động | Không được suy diễn |
|---|---|---|
| Đội trưởng → kỹ sư thi công | Ghi 65 m² mới, 15 m² còn lại theo kế hoạch. Gắn khu vực và ca | 15 m² chưa làm không phải lỗi nghiệm thu |
| QA/QC nhà thầu → tư vấn giám sát | Tách 50 m² có biên bản và 15 m² đã báo nhưng chưa đối soát. Dẫn BB, phiếu vật tư và NCR theo từng lô | Không tự chia 15 m² vào T02, T03 khi chưa có bảng phân bổ |
| QS → hợp đồng | Kiểm phép đo, đơn vị, lũy kế kỳ trước, phụ lục và trùng chứng từ. Chỉ chuyển 50 m² làm cơ sở xem xét nếu không trùng | Có biên bản chưa đồng nghĩa đủ điều kiện trả tiền |
| Hợp đồng → kế toán → PM | Tách giá trị đề nghị, giá trị được chấp thuận, giữ lại, ứng trước và số đã trả. Lập bảng chênh có chủ xử lý | Không tự áp thuế, chuyển khoản, hạch toán hay kết luận trách nhiệm |

### Gói quy định và nguồn cần đối chiếu

Dưới đây là điểm bắt đầu cho người quản lý hồ sơ. Kiểm tra hiệu lực tại ngày công việc, sửa đổi, điều khoản chuyển tiếp, loại công trình, địa phương, nguồn vốn, hợp đồng và thẩm quyền. Không biến bảng này thành bộ quy tắc tự động áp dụng cho mọi công trình.

| Phạm vi | Nguồn chính thức cần đối chiếu | Dữ liệu cần khóa |
|---|---|---|
| Pháp lý, thủ tục | [Luật Xây dựng 135/2025/QH15](https://vanban.chinhphu.vn/?classid=1&docid=216514&pageid=27160&typegroupid=3), [Nghị định 217/2026/NĐ-CP](https://vanban.chinhphu.vn/?docid=218509&pageid=27160) | Ngày nộp, loại dự án, cơ quan, bộ hồ sơ, văn bản phản hồi |
| Thi công, nghiệm thu, bảo trì | [Nghị định 207/2026/NĐ-CP](https://vanban.chinhphu.vn/?classid=1&docid=218450&pageid=27160&typegroupid=3), [QCVN 18:2021/BXD và văn bản ban hành](https://chinhphu.vn/?docid=204974&pageid=27160) | ITP, biện pháp, người được giao kiểm tra, dấu vết phê duyệt, nhật ký, điều kiện dừng |
| Dự toán, thanh quyết toán | [Nghị định 206/2026/NĐ-CP](https://vanban.chinhphu.vn/?docid=218454&pageid=27160), [Nghị định 210/2026/NĐ-CP](https://chinhphu.vn/?classid=0&docid=218451&pageid=27160) | Định mức, công bố giá đúng địa bàn và kỳ, điều khoản đo bóc, thanh toán, phát sinh |
| Đấu thầu, kế toán | [Văn bản hợp nhất về lựa chọn nhà thầu](https://vanban.chinhphu.vn/?docid=219604&pageid=27160), [Thông tư 99/2025/TT-BTC](https://congbao.chinhphu.vn/van-ban/thong-tu-so-99-2025-tt-btc-46529/59637.htm) | Phạm vi áp dụng, hồ sơ mời thầu và làm rõ cuối, chế độ kế toán đơn vị thực sự áp dụng |

Mỗi quy tắc dự án cần mã nguồn, điều khoản, phạm vi, ngày hiệu lực và hết hiệu lực nếu có, người kiểm và ca thử đúng, sai, thiếu. Nếu chưa xác minh, trả “chờ kiểm tra”. Mẫu sổ nội bộ cần được ánh xạ sang biểu mẫu chính thức của dự án trước phát hành. Với an toàn, thiết kế chịu lực và vận hành máy, chỉ hỗ trợ hồ sơ và cảnh báo. Quyết định chuyên môn, cấp phép công việc và thao tác thực địa thuộc người có trách nhiệm.

### Khi nào một gói được coi là đủ dùng cho vị trí

[Bộ thử 38 nghề](../index.html#acceptance) giữ hai dòng sổ riêng cho từng vị trí và [biên bản giao ca](../examples/acceptance/shift-results.json). Ca đủ trường dùng để đối chiếu với ca chờ quá hạn, thiếu một trường nghiệp vụ. Ba phép thử tiếp theo kiểm thiếu minh chứng, sai lần sửa và mở lại ghi chú đúng dự án. Tất cả đều dùng thông tin giả định.

Trước triển khai, lấy danh sách công việc thực tế của đơn vị và ánh xạ mỗi việc sang đầu vào, bước nghiệp vụ, biểu mẫu, người chịu trách nhiệm, hạn và ngoại lệ. Thử một chu kỳ bình thường, một ca sai revision, một ca thiếu minh chứng và một ca giao ca hoặc chốt sổ. Đối chiếu cùng người đang làm nghề và người nhận đầu ra. Ghi khác biệt, cập nhật quy trình, chạy lại trước khi mở quyền mới. Một gói chỉ được đánh dấu đã nghiệm thu tại đơn vị khi không bỏ sót việc bắt buộc, số liệu truy ngược được và người nhận xác nhận dùng được đầu ra. Các gói hiện là bản đầu để thử tại dự án.
