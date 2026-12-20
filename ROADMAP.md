# Lộ trình Construction Skills

[Điểm bàn giao](HANDOFF.md) · [Kết quả theo đợt](COORDINATION.md) · [Kiến trúc và phạm vi dài hạn](docs/MASTER-BLUEPRINT.md)

<!-- VERSIONS -->
**v0.36.0 · Sau rà soát vòng 6** · 20/12/2026. [Chuyển đổi](docs/release.md#migrate-036) và [kiểm ngoại tuyến](COORDINATION.md#review-6). Đã dừng rà mã theo quyết định chủ repo. Chưa phát hành. [Trang thực hành](index.html#reviews) và Hub có 38 vị trí, 97 skill và 124 đặc tả. 101 lệnh chỉ đọc nguồn ngoại tuyến, 11 lệnh bổ sung khi bật chế độ lập và duyệt, 12 lệnh phụ thuộc kết nối và 0 đặc tả chưa đăng ký. Không tính tám lệnh tương thích tác vụ nền.

Phát lại 36 hồ sơ và 12 tuyến bằng `python -B -m examples.workbench.assurance --verify`. Dùng bản sao [sổ đối chứng](examples/workbench/assurance-results.xlsx). Mỗi nghề cần hồ sơ được phép dùng gồm hai lần sửa, một lỗi, đối chứng độc lập và xác nhận của người nhận. Chờ [nghiệm thu tại đơn vị](#điều-kiện-còn-chờ-trước-khi-kết-luận-tại-đơn-vị) trên hồ sơ và ứng dụng thật.
<!-- /VERSIONS -->

[Trang ngoại tuyến](COORDINATION.md#ui-pro) nhận chức danh tiếng Việt và tiếng Anh.

[Vòng 2](COORDINATION.md#review-2) · [38 vị trí, 11 phụ lục tổ thợ](docs/vi-roles.md). Các bảng R01–R36 dưới đây giữ mã hồ sơ cũ. Chờ thử tại đơn vị.

<!-- NEXT36 -->
<a id="next36"></a>
## Từ bài mẫu đến hồ sơ công việc · v0.27.0–v0.35.0

**Mốc đối chiếu ban đầu là v0.26.0.** Bảng kiểm kê ban đầu và các nhận xét có ghi v0.26.0 lưu lại tình trạng khi lập kế hoạch. [Bảng 36 hồ sơ](#role-audit), mã hồ sơ và số lệnh ở phần sau đã cập nhật theo v0.35.0. Xem [sổ đối chứng](docs/acceptance-35.md) và [nhật ký](COORDINATION.md). Ưu tiên đầu tiên là phát hiện số liệu không khớp chứng từ và không làm mất công việc còn mở khi chuyển kỳ. Với hồ sơ thật, một dòng tính đúng phép cộng vẫn có thể dùng nhầm lô, lần sửa hoặc kỳ chốt.

[Tra 36 hồ sơ](#role-audit) · [Chạy lệnh đã có](#role-commands) · [8 tình huống đã kiểm lại](docs/history/implementation-027-035.md#v0-27) · [Thứ tự triển khai](#next-waves) · [Tiêu chí nghiệm thu](docs/history/implementation-027-035.md#v0-35) · [Kết quả 0.18–0.26](docs/history/roadmap-through-026.md#checked-26)

| Câu hỏi khi nhận việc | Kết quả đối chiếu trên v0.26.0 |
|---|---|
| Vị trí nào đã chạy được bài mẫu? | Cả **36/36** có skill nghề, bài thực hành, lệnh Hub chính và sáu ca kiểm. Có **30 lệnh chính khác nhau** vì các vị trí dùng chung một số bộ xử lý với dữ liệu riêng. |
| Có thể dùng những gì? | **86 skill** gồm 36 hồ sơ nghề, 5 hướng dẫn nhận và giao việc, 42 quy trình nghiệp vụ và 3 hướng dẫn kết nối ứng dụng. **113 tên công cụ** trong danh mục. Danh mục đầy đủ còn phụ thuộc thư viện, chế độ và ứng dụng đích. |
| Đã thử đến đâu? | Đã chạy lại 36 lệnh theo nghề, 58 tệp đối số dùng 187 nguồn mẫu, 216 ca và 6 tuyến bàn giao. Đã kiểm thêm các biến thể ngoài bộ nghiệm thu. Tất cả số liệu dưới đây là giả định. |
| Cần bổ sung gì? | 36 đầu việc chính. **27** mở rộng quy trình đã có, **9** đề xuất cặp skill và lệnh mới vì cần tập dữ liệu và đầu ra riêng. Việc kiểm nguồn, nhập bảng và tra cứu tiêu chuẩn dùng chung được tách khỏi 36 đầu việc này. |
| Điều gì còn chờ? | Chưa có xác nhận của người làm nghề trên hồ sơ thật. Chưa kiểm trực tiếp phần mềm đích, quyền, phiên bản hoặc quy định áp dụng tại đơn vị. Xem [điều kiện còn thiếu](#điều-kiện-còn-chờ-trước-khi-kết-luận-tại-đơn-vị). |

<a id="role-audit"></a>
### Tra theo vị trí việc làm

**Bấm tên nghề** để xem toàn bộ skill, tool, lệnh chạy và tên tệp đối số của nghề đó, cùng dữ liệu cần bổ sung, phép kiểm, người nhận và bộ hồ sơ cần xin để thử tại đơn vị. Cột thứ hai là bài chính có thể chạy ngay. Cột cuối ghi việc đã kiểm trên mẫu, lệnh và mã hồ sơ đã đăng ký. [Tra skill và đầu vào cho từng việc](docs/assignments.md). Kỹ sư quản lý dự án theo dõi tiến độ, khối lượng và nhân lực xem [R18](docs/roles-management-plan.md#audit-18) và [quy trình MS Project, Excel](docs/project-controls-plan.md#period-audit).

**Đọc / tổng** đếm các công cụ khác nhau được gợi ý qua 8 bước của từng nghề, gồm [phần chung](#role-commands). Số đầu dùng chế độ `read_only` trên máy kiểm. Số sau là khi xét cả chế độ lập và duyệt cùng khai báo kết nối, chỉ dùng để lập danh mục. Các số này không phải số công cụ đã chạy trên hồ sơ thật hoặc thước đo mức sẵn sàng.

| Vị trí và danh sách đầy đủ | Skill chính và lệnh hiện có | Đọc / tổng | Đầu việc đã kiểm ngoại tuyến · Lệnh và hồ sơ |
|---|---|---:|---|
| [R01 · Đội trưởng thi công](docs/roles-field-plan.md#audit-01) | [`crew-shift-handover`](skills/crew-shift-handover/SKILL.md)<br>`site_output_reconcile` | 10 / 11 | [0.31](docs/history/implementation-027-035.md#v0-31) · Chuyển người giữa hai tổ trong một ca<br>`site_output_reconcile` · `review-r01-v1` |
| [R02 · Kỹ sư thi công](docs/roles-field-plan.md#audit-02) | [`site-diary-review`](skills/site-diary-review/SKILL.md)<br>`site_output_reconcile` | 21 / 24 | [0.31](docs/history/implementation-027-035.md#v0-31) · Nhật ký theo bản vẽ có hiệu lực tại giờ thi công<br>`site_output_reconcile` · `review-r02-v1` |
| [R03 · Giám sát và QA/QC](docs/roles-field-plan.md#audit-03) | [`reinspection-register`](skills/reinspection-register/SKILL.md)<br>`site_evidence_review` | 17 / 21 | [0.31](docs/history/implementation-027-035.md#v0-31) · Truy mẫu thử đến các biên bản cần kiểm lại<br>`qa_test_trace` · `review-r03-v1` |
| [R04 · Kỹ sư an toàn lao động](docs/roles-field-plan.md#audit-04) | [`reinspection-register`](skills/reinspection-register/SKILL.md)<br>`site_evidence_review` | 10 / 11 | [0.31](docs/history/implementation-027-035.md#v0-31) · Đối chiếu người dự phổ biến đầu ca và người có mặt<br>`hse_roster_reconcile` · `review-r04-v1` |
| [R05 · Nhân viên vận hành máy](docs/roles-field-plan.md#audit-05) | [`equipment-shift-log`](skills/equipment-shift-log/SKILL.md)<br>`equipment_shift_review` | 9 / 10 | [0.31](docs/history/implementation-027-035.md#v0-31) · Ghép phiếu nhiên liệu đúng máy và ca qua đêm<br>`equipment_shift_review` · `review-r05-v1` |
| [R06 · Thợ cốp pha](docs/roles-field-plan.md#audit-06) | [`material-transfer`](skills/material-transfer/SKILL.md)<br>`site_transfer_reconcile` | 9 / 10 | [0.31](docs/history/implementation-027-035.md#v0-31) · Quy đổi kiện phụ kiện theo đúng quy cách lô<br>`site_transfer_reconcile` · `review-r06-v1` |
| [R07 · Thợ nề](docs/roles-field-plan.md#audit-07) | [`masonry-shift-output`](skills/masonry-shift-output/SKILL.md)<br>`site_output_reconcile` | 9 / 10 | [0.31](docs/history/implementation-027-035.md#v0-31) · Tách đoạn tường xây khỏi hai mặt trát<br>`site_output_reconcile` · `review-r07-v1` |
| [R08 · Thợ điện nước](docs/roles-field-plan.md#audit-08) | [`mep-installation-handover`](skills/mep-installation-handover/SKILL.md)<br>`site_evidence_review` | 9 / 10 | [0.31](docs/history/implementation-027-035.md#v0-31) · Theo dõi thiết bị chuyển phòng theo số sê-ri<br>`site_evidence_review` · `review-r08-v1` |
| [R09 · Thợ sắt](docs/roles-field-plan.md#audit-09) | [`material-transfer`](skills/material-transfer/SKILL.md)<br>`site_transfer_reconcile` | 9 / 10 | [0.31](docs/history/implementation-027-035.md#v0-31) · So thẻ bó với quy cách từng thanh trên bảng thống kê thép<br>`site_transfer_reconcile` · `review-r09-v1` |
| [R10 · Thợ hàn](docs/roles-field-plan.md#audit-10) | [`weld-traceability`](skills/weld-traceability/SKILL.md)<br>`weld_history_review` | 9 / 10 | [0.31](docs/history/implementation-027-035.md#v0-31) · Truy vật liệu hàn theo mối và lượt sửa<br>`weld_history_review` · `review-r10-v1` |
| [R11 · Thủ kho công trường](docs/roles-management-plan.md#audit-11) | [`material-transfer`](skills/material-transfer/SKILL.md)<br>`stock_movement_review` | 11 / 12 | [0.32](docs/history/implementation-027-035.md#v0-32) · Đối chiếu từng đợt giao với phiếu nhập<br>`stock_movement_review` · `review-r11-v1` |
| [R12 · Kỹ sư đấu thầu](docs/roles-management-plan.md#audit-12) | [`tender-addendum-review`](skills/tender-addendum-review/SKILL.md)<br>`tender_addendum_review` | 12 / 13 | [0.32](docs/history/implementation-027-035.md#v0-32) · Theo chuỗi phụ lục thay thế nhau<br>`tender_addendum_review` · `review-r12-v1` |
| [R13 · Mua hàng và cung ứng](docs/roles-management-plan.md#audit-13) | [`procurement-delivery-review`](skills/procurement-delivery-review/SKILL.md)<br>`procurement_delivery_review` | 10 / 11 | [0.32](docs/history/implementation-027-035.md#v0-32) · Phân bổ một nguồn hàng cho nhiều mũi<br>`procurement_delivery_review` · `review-r13-v1` |
| [R14 · Kỹ sư QS](docs/roles-management-plan.md#audit-14) | [`qs-period-review`](skills/qs-period-review/SKILL.md)<br>`qs_period_review` | 21 / 26 | [0.32](docs/history/implementation-027-035.md#v0-32) · Giữ khối lượng khi cấu kiện tách hoặc gộp<br>`qs_period_review` · `review-r14-v1` |
| [R15 · Hợp đồng và thanh quyết toán](docs/roles-management-plan.md#audit-15) | [`contract-period-review`](skills/contract-period-review/SKILL.md)<br>`contract_period_review` | 12 / 13 | [0.32](docs/history/implementation-027-035.md#v0-32) · Truy sự kiện, thông báo và phản hồi hợp đồng<br>`contract_event_trace` · `review-r15-v1` |
| [R16 · Kế toán công trường](docs/roles-management-plan.md#audit-16) | [`site-advance-review`](skills/site-advance-review/SKILL.md)<br>`site_advance_review` | 10 / 11 | [0.32](docs/history/implementation-027-035.md#v0-32) · Đối chiếu hóa đơn gộp với đơn mua và phiếu nhập<br>`material_invoice_reconcile` · `review-r16-v1` |
| [R17 · Chỉ huy trưởng](docs/roles-management-plan.md#audit-17) | [`crew-shift-handover`](skills/crew-shift-handover/SKILL.md)<br>`site_shift_review` | 16 / 17 | [0.29](docs/history/implementation-027-035.md#v0-29) · Phân bổ một biên bản cho nhiều mũi<br>`site_shift_review` · `review-r17-v1` |
| [R18 · Kỹ sư tiến độ và kiểm soát dự án](docs/roles-management-plan.md#audit-18) | [`project-controls`](skills/project-controls/SKILL.md)<br>`progress_quantity_track` | 23 / 26 | [0.29](docs/history/implementation-027-035.md#v0-29) · Chốt hai tuần liên tiếp từ MS Project và Excel<br>`project_controls_reconcile_periods` · `review-r18-v1` |
| [R19 · Điều phối dự án](docs/roles-management-plan.md#audit-19) | [`rfi-revision-review`](skills/rfi-revision-review/SKILL.md)<br>`rfi_revision_review` | 19 / 21 | [0.29](docs/history/implementation-027-035.md#v0-29) · Theo việc sau họp độc lập với phản hồi RFI<br>`rfi_revision_review` · `review-r19-v1` |
| [R20 · Giám đốc dự án](docs/roles-management-plan.md#audit-20) | [`project-forecast-review`](skills/project-forecast-review/SKILL.md)<br>`project_forecast_review` | 24 / 25 | [0.29](docs/history/implementation-027-035.md#v0-29) · Giải trình biến động dự báo giữa hai kỳ<br>`project_forecast_review` · `review-r20-v1` |
| [R21 · Kỹ sư khảo sát trắc địa](docs/roles-design-plan.md#audit-21) | [`survey-control-review`](skills/survey-control-review/SKILL.md)<br>`survey_point_compare` | 9 / 13 | [0.33](docs/history/implementation-027-035.md#v0-33) · Kiểm khép tuyến thủy chuẩn từ sổ đo<br>`survey_point_compare` · `review-r21-v1` |
| [R22 · Kỹ sư trắc đạc công trình](docs/roles-field-plan.md#audit-22) | [`survey-control-review`](skills/survey-control-review/SKILL.md)<br>`survey_point_compare` | 10 / 13 | [0.33](docs/history/implementation-027-035.md#v0-33) · Truy điểm hoàn công theo trạm và đợt đo<br>`survey_point_compare` · `review-r22-v1` |
| [R23 · Kỹ sư địa kỹ thuật](docs/roles-design-plan.md#audit-23) | [`geotech-sample-trace`](skills/geotech-sample-trace/SKILL.md)<br>`geo_sample_trace` | 11 / 12 | [0.33](docs/history/implementation-027-035.md#v0-33) · Đối chiếu chuỗi quan trắc nước theo hố<br>`geo_water_level_review` · `review-r23-v1` |
| [R24 · Kiến trúc sư](docs/roles-design-plan.md#audit-24) | [`room-finish-review`](skills/room-finish-review/SKILL.md)<br>`design_room_reconcile` | 15 / 21 | [0.33](docs/history/implementation-027-035.md#v0-33) · Đồng bộ cửa giữa mặt bằng, mặt đứng và bảng thống kê<br>`design_door_reconcile` · `review-r24-v1` |
| [R25 · Thiết kế nội thất](docs/roles-design-plan.md#audit-25) | [`room-finish-review`](skills/room-finish-review/SKILL.md)<br>`design_finish_reconcile` | 12 / 18 | [0.33](docs/history/implementation-027-035.md#v0-33) · Kiểm kích thước đồ đóng theo ô chờ thực đo<br>`design_finish_reconcile` · `review-r25-v1` |
| [R26 · Kiến trúc sư cảnh quan](docs/roles-design-plan.md#audit-26) | [`landscape-interface-review`](skills/landscape-interface-review/SKILL.md)<br>`landscape_interface_review` | 11 / 17 | [0.33](docs/history/implementation-027-035.md#v0-33) · Đối chiếu vùng bảo vệ cây và tuyến ngầm<br>`landscape_interface_review` · `review-r26-v1` |
| [R27 · Kỹ sư kết cấu](docs/roles-design-plan.md#audit-27) | [`structural-revision-review`](skills/structural-revision-review/SKILL.md)<br>`structural_revision_reconcile` | 18 / 24 | [0.30](docs/history/implementation-027-035.md#v0-30) · Truy tải thiết bị từ hồ sơ cơ điện tới bảng gán tải CSI<br>`csi_model_audit` · `review-r27-v1` |
| [R28 · Kỹ sư cơ điện](docs/roles-design-plan.md#audit-28) | [`mep-connection-review`](skills/mep-connection-review/SKILL.md)<br>`mep_connection_reconcile` | 13 / 20 | [0.30](docs/history/implementation-027-035.md#v0-30) · Đối chiếu phiếu đo cân bằng gió với thiết kế<br>`mep_airflow_reconcile` · `review-r28-v1` |
| [R29 · Kỹ thuật viên dựng hình BIM](docs/roles-design-plan.md#audit-29) | [`revit-change-reconcile`](skills/revit-change-reconcile/SKILL.md)<br>`revit_change_reconcile` | 13 / 22 | [0.30](docs/history/implementation-027-035.md#v0-30) · Truy thay đổi mô hình đến khung nhìn và tờ PDF<br>`revit_change_reconcile` · `review-r29-v1` |
| [R30 · Điều phối viên BIM](docs/roles-design-plan.md#audit-30) | [`bim-federation-preflight`](skills/bim-federation-preflight/SKILL.md)<br>`bim_federation_preflight` | 19 / 27 | [0.30](docs/history/implementation-027-035.md#v0-30) · Theo vấn đề phối hợp khi đối tượng đổi GUID<br>`clash_bcf_review` · `review-r30-v1` |
| [R31 · Quản lý BIM](docs/roles-design-plan.md#audit-31) | [`bim-delivery-readiness`](skills/bim-delivery-readiness/SKILL.md)<br>`cde_check_delivery` | 15 / 22 | [0.34](docs/history/implementation-027-035.md#v0-34) · Xác nhận đúng tệp nhận, tệp đã kiểm và tệp chuyển tiếp<br>`cde_check_delivery` · `review-r31-v1` |
| [R32 · Chuyên viên hồ sơ giấy phép](docs/roles-management-plan.md#audit-32) | [`permit-dossier-review`](skills/permit-dossier-review/SKILL.md)<br>`permit_dossier_review` | 10 / 11 | [0.34](docs/history/implementation-027-035.md#v0-34) · Theo từng vòng bổ sung hồ sơ cùng chỉ tiêu<br>`permit_dossier_review` · `review-r32-v1` |
| [R33 · Quản lý vận hành và bảo trì](docs/roles-management-plan.md#audit-33) | [`fm-workorder-review`](skills/fm-workorder-review/SKILL.md)<br>`fm_workorder_review` | 10 / 11 | [0.34](docs/history/implementation-027-035.md#v0-34) · Chuyển tiếp phiếu quá hạn ngoài kỳ báo cáo<br>`fm_workorder_review` · `review-r33-v1` |
| [R34 · BIM Specialist](docs/roles-specialist-plan.md#audit-34) | [`bim-rule-authoring`](skills/bim-rule-authoring/SKILL.md)<br>`bim_rule_pack_review` | 10 / 15 | [0.34](docs/history/implementation-027-035.md#v0-34) · Xác định đúng đối tượng phải áp dụng quy tắc<br>`bim_rule_pack_review` · `review-r34-v1` |
| [R35 · BIM Consultant](docs/roles-specialist-plan.md#audit-35) | [`bim-requirements-trace`](skills/bim-requirements-trace/SKILL.md)<br>`bim_requirements_trace` | 9 / 10 | [0.34](docs/history/implementation-027-035.md#v0-34) · Đo mức đáp ứng yêu cầu theo danh mục tài sản độc lập<br>`bim_requirements_trace` · `review-r35-v1` |
| [R36 · Kỹ sư Shopdrawing](docs/roles-specialist-plan.md#audit-36) | [`shopdrawing-package-review`](skills/shopdrawing-package-review/SKILL.md)<br>`shopdrawing_package_review` | 13 / 19 | [0.30](docs/history/implementation-027-035.md#v0-30) · Kiểm bản in thử theo từng tờ và khung nhìn<br>`shopdrawing_print_check` · `review-r36-v1` |

<a id="role-commands"></a>
### Đọc danh mục và chạy thử

**Skill** là quy trình hướng dẫn. **Tool** là công cụ gọi theo tên trong Hub. **Command** là câu lệnh gọi công cụ hoặc bài thực hành với một bộ dữ liệu cụ thể. Một tool có thể phục vụ nhiều nghề. Cùng tên lệnh không có nghĩa là dùng chung chứng từ.

- **Khai báo trực tiếp** · Đã đọc `skill.json` của 36 vị trí, tổng cộng 356 lượt gắn với **90 tên khác nhau**. Cả 36 đều có `inspect_asset`, `records_check`, `read_report`, `standard_lookup` và `standard_clause_trace`. Hai lệnh tiêu chuẩn dùng [danh mục và chỉ mục được cấp](docs/roles-specialist-plan.md#standards), không tự tải nội dung hoặc quyết định căn cứ áp dụng.
- **Gợi ý theo bước** · Lấy hợp của 8 bước [hướng dẫn nhận việc](servers/coach.py) cho từng nghề. Ngoài 5 tên chung, mọi nghề có `work_route`, `project_resume` và, khi được giao lưu, `project_checkpoint` ở chế độ lập và duyệt. Khi đọc từng bảng nghề, cộng thêm 8 tên dùng chung này. Riêng chế độ đọc chỉ có 7, do không có `project_checkpoint`. Tính cả phần chung và các công cụ trong hồ sơ nghề, có **106 tên khác nhau** giữa 36 vị trí. Gồm 90 trong chế độ đọc, 7 bổ sung theo chế độ và 9 cần kết nối. Đây là kết quả đối chiếu khai báo, không phải phiên kết nối thật.
- **Skill dùng chung** · [Nhận nghề](skills/vn-role-start/SKILL.md), [rà bàn giao](skills/vn-handover-audit/SKILL.md), [việc đầu tiên](skills/vn-first-assignment/SKILL.md), [đổi ca](skills/vn-shift-review/SKILL.md), [đánh giá mức sẵn sàng](skills/vn-role-readiness/SKILL.md) và [truy căn cứ](skills/standards-trace/SKILL.md). Các bảng nghề ghi mã skill nghề trước, tiếp đến skill của bài chính và các hướng dẫn liên quan. Skill `live-*` chỉ hướng dẫn khi được phép làm việc trên đúng ứng dụng và tài liệu.
- **Phần còn lại của Hub** · 16 tên ngoài tập gợi ý gồm nhận việc (`onboarding_start`, `onboarding_step`), tác vụ nền (`job_status`, `job_cancel`), kế hoạch và bản xem (`plan_actions`, `execute_plan`, `prepare_revert`, `ifc_propose_conversion`, `native_propose`, `revit_propose_export`) và kiểm chuyên biệt (`cad_check_rectangle`, `cad_review_layers`, `revit_check_wall`, `revit_review_parameters`, `navis_check_saved_clashes`, `navis_reconcile_saved`). Sáu công cụ kiểm này có thể được chọn theo [nội dung yêu cầu](servers/work_router.py) dù không xuất hiện trong tám bước. Ví dụ R21, R22, R24 và R36 có thể dùng hai lệnh CAD cho bản trích phù hợp. R27, R29 và R34 có thể dùng hai lệnh Revit. R28 và R30 có thể so phép kiểm Navisworks đã lưu. Xem [phạm vi từng phép kiểm](docs/field.md) trước khi áp dụng.
- **Quyền thực tế** · Kiểm `tools/list` tại phiên đang dùng. [Danh sách đăng ký theo chế độ](servers/runtime.py) và [khai báo kết nối](servers/native_schema.py) cho biết tên nào có thể xuất hiện. Chế độ `read_only` vẫn có thể tạo báo cáo trong kho thử. Chế độ `plan_and_approve` không tự cấp quyền thực thi. `revit_propose_links`, `docs_propose_batch`, `cde_propose_sync` chỉ tạo bản xem cục bộ. Tám lệnh tương thích tác vụ nền không cộng vào 124 tên. Với tác vụ nặng, xem [cách gọi qua MCP](docs/mcp-wire.md).

#### Lệnh dùng ngay với dữ liệu mẫu

Chạy một trong [36 đầu việc bổ sung](docs/assignments.md) theo mã bên trái, ví dụ `python -B -m examples.workbench.assignments --role R18 --output .qa/kiem-r18`. Thay R18 và đường dẫn cho từng nghề. Kiểm cả bộ bằng `python -B -m examples.workbench.assurance --verify`. Nhóm 27 đầu việc mở rộng dùng lại tên lệnh, dạng đối số riêng chỉ gồm `source_id`. Chín lệnh mới có bài mẫu trong kho thử với khóa `more-rXX`, ví dụ `more-r18`.

Chạy PowerShell tại thư mục gốc bằng [môi trường của repo](docs/setup.md). Hai lệnh đầu sau phần khai báo chạy một bài và sáu tình huống của nghề. Thay mã nghề bằng mã trên dòng **Chạy bài chính** của từng bảng. Đầu ra là thư mục mới, dữ liệu giả định được tách khỏi hồ sơ thật.

```powershell
$py = '.\.venv\Scripts\python.exe'
$role = 'vn-shopdrawing-engineer'
$demo = Join-Path '.qa' ('doi-chieu-' + [guid]::NewGuid().ToString('N'))
& $py -B -m examples.workbench.trial --role $role --output "$demo/mau"
& $py -B -m examples.workbench.proof --role $role --output "$demo/kiem"
& $py -B -m examples.workbench.prepare --output "$demo/hub"
```

Mở `mau/review.csv`, `mau/result.json` và `mau/review.xlsx` nếu có openpyxl. Đọc `kiem/<mã nghề>/checks.json` cùng `return.json` để xem căn cứ trả lại. Trong bảng nghề, `tool ← tên` chỉ tệp `hub/requests/tên.json`. Sau khi chuẩn bị một lần, có thể dùng lại kho mẫu để thử nhiều lệnh. Tệp `hub/manifest.json` cho biết tên lệnh và nguồn của từng yêu cầu.

```powershell
$hub = @('--root', "$demo/hub", '--project', 'demo-roles', '--mode', 'read_only')
$key = 'pc-progress'
$tool = 'progress_quantity_track'
$r = & $py -B -X utf8 -m servers.local @hub call $tool "@$demo/hub/requests/$key.json" | ConvertFrom-Json
if ($LASTEXITCODE -ne 0 -or !$r.report_id) { throw 'Không có mã báo cáo' }
$q = @{report_id=$r.report_id; cursor=$null; limit=25} | ConvertTo-Json -Compress
& $py -B -X utf8 -m servers.local @hub call read_report $q
```

- Thay cả `$tool` và `$key` theo cặp trong bảng. Hai mẫu chung là `standard_lookup ← std-search` và `standard_clause_trace ← std-trace`. Với ba bản xem trước, dùng đúng chế độ và [lệnh riêng](docs/advisory-inputs.md). Tên tệp là tên bộ thử, không phải mã phân quyền.
- Có **64 bộ đối số trên trang** và 3 bộ bổ trợ. Riêng R18, `--role vn-planning-engineer` dùng `pc-progress`. Tệp `vn-planning-engineer.json` dùng cho `planning_lookahead`. Hai bộ bổ trợ khác là `vn-planning-engineer-import` cho `schedule_import` và `vn-bim-coordinator-index` cho `ifc_index`. Tổng cộng **67 tệp cho 59 lệnh khác nhau**, dùng 246 nguồn thử. Công cụ chưa có mẫu tương ứng cần đầu vào riêng theo lược đồ. Không lấy tệp của lệnh khác.
- **Chỉ có sổ CSV** · Mỗi nghề có `skills/<mã nghề>/templates/ledger.csv`. Dùng bản sao đã điền với `& $py -B -m servers.ledger $role $so --as-of $ngay`, trong đó `$so` là đường dẫn CSV và `$ngay` là ngày chốt dạng `YYYY-MM-DD`. Lệnh kiểm mã dòng, trường còn thiếu, việc quá hạn và vướng mắc. Khi sổ đã được đăng ký trong Hub, dùng `records_check`. Kiểm sổ chưa thay thế kiểm nghiệp vụ. Xem [76 mẫu đạt và chờ](docs/acceptance.md).
- Khi dùng dữ liệu được phép, làm trên bản sao. Xem [ghép cột CSV, JSON và Excel](docs/workbench-input.md), [cấu trúc gói nghiệp vụ](docs/workbench.md) và [định dạng chuyên ngành](docs/file-workers.md). Không để nguồn mẫu trong hồ sơ thật. Đầu vào của một số lệnh mẫu đã có kết quả trung gian giả định. Khi chạy chuỗi thật, phải dùng đúng mã kết quả vừa tạo.

<a id="role-routing"></a>
### Kiểm cách người làm nghề giao việc

**Kết quả v0.35.0** · Cả 36 câu gốc, 36 cách nói khác và 36 câu cho đầu việc bổ sung đều chọn đúng lệnh. Khi chèn điều kiện thiếu nguồn, chưa xác nhận quyền hoặc thiếu phiên đích, cả 324 trường hợp dừng trước khi gọi công cụ. [Cách phát lại và giới hạn](docs/assignment-routing.md). Đây là các câu mẫu đã công bố, chưa đo tỷ lệ chính xác trên câu hỏi ngoài bộ thử.

**Kết quả ban đầu tại v0.26.0**

Thử `work_route` bằng `role_id` đã biết, `client_tools=[]` và `read_only`. So công cụ đầu tiên với lệnh cần cho sản phẩm, chưa cung cấp hồ sơ thật. Các câu bổ sung là mẫu kiểm thăm dò, không phải tỷ lệ chính xác trong sử dụng thực tế.

| Bộ câu | Kết quả quan sát | Cách dùng khi phát triển |
|---|---|---|
| 36 câu gốc của [hồ sơ nghiệm thu](examples/workbench/professional-results.json) | 36/36 chọn đúng lệnh chính | Giữ làm kiểm hồi quy |
| 36 câu diễn đạt lại việc đã có | 22 đúng lệnh chính, 13 về nhận việc, R18 hỏi về sổ chung | Sửa chọn tác vụ trước khi thêm lệnh tương tự. Ví dụ R36 cần đến `shopdrawing_package_review` khi đã biết người dùng muốn rà tờ và kích thước |
| 36 câu cho công việc còn thiếu | 27 về nhận việc, 6 chọn công cụ gần đúng, R27 chọn nhập CSI, R31 chọn lập chỉ mục IFC, R09 hỏi số đo Revit | Tách rõ cần nhập tệp, cần đối chiếu hay thiếu chức năng. Đã chọn được lệnh gần đúng chưa chứng minh làm được phép kiểm mới |

Các phụ lục giữ nguyên hai câu bổ sung cho mỗi nghề và ghi lệnh hiện tại. Kiểm cả câu thiếu hồ sơ, phủ định, không có quyền, hai vai trò và cách gọi không dấu. Kết quả `ready` với `intent=handover` chỉ có nghĩa là có thể bắt đầu hướng dẫn.

**Hai bộ dữ liệu cần phân biệt.** So bài `trial --role` với ca `base` của `proof --role` trên cả 36 nghề cho cùng các số tổng hợp. Có 22 nghề trùng cả JSON, CSV và Excel. R01–R11, R30 và R32 khác thông tin nguồn. Riêng R31, ca nghiệm thu có chứng từ nhận và kiểm P03 nhưng vẫn thiếu kế hoạch nhóm, còn bài thực hành thiếu cả chứng từ đó. Không yêu cầu hai đầu ra khớp từng byte khi nguồn khác nhau. Chỉ so tuyệt đối sau khi đã đối chiếu gói đầu vào.

<a id="next-waves"></a>
### Thứ tự triển khai

Hai mốc đầu xử lý rủi ro chung. Sau đó ưu tiên điều hành dự án, CSI và Shopdrawing vì cần nối nhiều nguồn trước khi quyết định. Các nhóm sau có thể soạn bộ mẫu độc lập ngay khi thống nhất cách ghi nguồn. Mỗi nghề có một mốc chịu trách nhiệm chính, dù các lỗi chặn sử dụng có thể được xử lý sớm hơn.

| Mốc | Phạm vi chính | Phụ thuộc và bằng chứng để chuyển bước |
|---|---|---|
| [0.27.0](docs/history/implementation-027-035.md#v0-27) | Đúng dòng, đúng hồ sơ, đúng kỳ | Tái hiện 8 tình huống dưới đây. Kiểm cả dòng lỗi và dòng độc lập. Không để dữ liệu thiếu thành kết quả đủ căn cứ |
| [0.28.0](docs/history/implementation-027-035.md#v0-28) | Nhận việc, nhập nhiều bảng và tra căn cứ | Sau 0.27, thử 36 cách diễn đạt lại, nhận dữ liệu khác mẫu, xuất bảng chênh và đọc lại lịch sử nguồn |
| [0.29.0](docs/history/implementation-027-035.md#v0-29) | R17–R20 · Điều hành, tiến độ, điều phối, PM | Sau 0.28, nối hai kỳ và kiểm lại báo cáo tuần bằng tính tay độc lập |
| [0.30.0](docs/history/implementation-027-035.md#v0-30) | R27–R30, R36 · CSI, cơ điện, mô hình, phối hợp và Shopdrawing | Sau 0.28, theo một thay đổi từ thiết bị, bảng tính đến bản in thử |
| [0.31.0](docs/history/implementation-027-035.md#v0-31) | R01–R10 · Tổ đội, hiện trường, QA/QC và HSE | Sau 0.28, thử hai ca liên tiếp rồi ghép giao ban R17 |
| [0.32.0](docs/history/implementation-027-035.md#v0-32) | R11–R16 · Kho, đấu thầu, mua hàng, QS, hợp đồng và kế toán | Nối số liệu 0.31 với kế hoạch 0.29. Tách giao nhận, quyền sử dụng, nghiệm thu, đề nghị và thực trả |
| [0.33.0](docs/history/implementation-027-035.md#v0-33) | R21–R26 · Khảo sát, địa kỹ thuật và thiết kế | Sau 0.28, đối chiếu hai đợt đo. Chuyển đúng phạm vi sang 0.30 |
| [0.34.0](docs/history/implementation-027-035.md#v0-34) | R31–R35 · Quản lý BIM, pháp lý, vận hành, BIM Specialist và BIM Consultant | Dùng danh mục đã kiểm ở 0.30 và 0.33. Kiểm cùng một thay đổi qua yêu cầu, tài sản, hồ sơ và ca trực |
| [0.35.0](docs/history/implementation-027-035.md#v0-35) | Kiểm độc lập cả 36 vị trí | Tổng hợp sau khi sáu nhóm nghiệp vụ có kết quả, dữ liệu và người nhận cụ thể. Tách nghiệm thu phần mềm khỏi xác nhận tại đơn vị |

[Chi tiết từng mốc v0.27.0 đến v0.35.0](docs/history/implementation-027-035.md)

<!-- /NEXT36 -->

## Kết quả tích hợp theo đợt

<!-- PROGRESS -->

<a id="checked-35"></a>
**v0.35.0 · Đối chứng 36 hồ sơ và 12 tuyến bàn giao** · Hoàn thành các mốc v0.27.0–v0.35.0 trong phạm vi ngoại tuyến. [Đối chứng](docs/acceptance-35.md) gồm 216 ca gốc và 144 ca bổ sung, 108 câu giao việc, 324 tình huống dừng, sáu tuyến gốc và sáu tuyến biến đổi. Người nhận kiểm lại 23 chỉ tiêu thay đổi và 30 chỉ tiêu giữ nguyên. [Sổ sáu trang](examples/workbench/assurance-results.xlsx) để trống bằng chứng thực tế của cả 36 hồ sơ. [Đối chiếu và giới hạn](COORDINATION.md#check-35).
<!-- end-check -->

<a id="checked-34"></a>
**v0.34.0 · Từ yêu cầu BIM đến hồ sơ giao nhận và chuyển ca** · Đã ghép [R31–R35](docs/delivery-chain.md) và đủ 36 vị trí với 144 ca mới. Kiểm riêng phạm vi 7 trong 12 tường. Mức đầy đủ dữ liệu thiết bị 47/50 → 48/50. Phiên bản P01 V03 làm đổi phòng EQ-01, chỉ mở lại P04, P05. Biên nhận giấy phép tách khỏi BIM và theo từng lần gửi. Tháng 7 giữ 9/11 dù chuyển thêm WO-12 từ tháng 6. [Đối chiếu và giới hạn](COORDINATION.md#check-34).
<!-- end-check -->

<a id="checked-33"></a>
**v0.33.0 · Hai đợt đo, thiết kế và phạm vi hoàn công** · Đã nối [R21–R26 và tờ triển khai](docs/survey-chain.md). Tổng 340 ca theo nghề gồm 124 ca mới cho 31 vị trí. BM1 đổi 10 mm tại E2 làm L1 khép +2 → +12 mm, P7 đổi ΔZ +1 → +11 mm và ảnh hưởng hai bản tính móng. Rà lại A-01 với hai RFI và một đoạn lệch, giữ A-02. [Đối chiếu và giới hạn](COORDINATION.md#check-33).
<!-- end-check -->

<a id="checked-32"></a>
**v0.32.0 · Từ phụ lục mời thầu đến số đề nghị và chứng từ chi** · Đã ghép [R11–R16 với hiện trường, tiến độ và PM](docs/supply-chain.md). 25 vị trí có thêm 100 ca, tổng 316 ca theo nghề. Phụ lục 240 → 265 → 270 m. Đợt giao dời 18 → 21/07, B5 thiếu 40 → 70 m. Sau khi trả hàng, số đã chi giữ 20 triệu đồng. Sửa BB-14 làm đề nghị giảm 415 → 413 triệu, số đã nhận giữ 200 triệu. [Đối chiếu và giới hạn](COORDINATION.md#check-32).
<!-- end-check -->

<a id="checked-31"></a>
**v0.31.0 · Giao ban và đối chiếu chứng từ hiện trường** · Đã ghép [R01–R10 với R17](docs/shift-chain.md). Có 19 vị trí được bổ sung 76 ca, tổng 292 ca theo nghề. Nhật ký 33 m² mới và 4 m² sửa lại. BB-12-B đưa số có biên bản lên 30 m², nghiệm thu lên 29 m². R17 giữ riêng 4 m² chờ nghiệm thu. Thử ca chồng giờ, ca qua đêm và phiếu đúng 04 giờ. [Đối chiếu và giới hạn](COORDINATION.md#check-31).
<!-- end-check -->

<a id="checked-30"></a>
**v0.30.0 · Từ thay đổi thiết bị đến bản in thử** · Đã nối [R27–R30 và R36](docs/design-chain.md) qua bản trích, kết quả kiểm và PDF. Tải EQ-01 đổi 10 → 13,2 kN, hai cửa gió lệch −6 và +6 L/s. Tìm đúng hai tờ cần xem lại và tám tờ giữ nguyên. BCF-08 tách nhánh vẫn chờ. Chín vị trí đã thêm 36 ca, tổng 252 ca theo nghề. [Đối chiếu và giới hạn](COORDINATION.md#check-30).
<!-- end-check -->

<a id="checked-29"></a>
**v0.29.0 · Điều hành dự án qua hai kỳ chốt** · Đã ghép [R17–R20](docs/assignments.md). Bốn đầu việc có thêm 16 ca, tổng cộng 232 ca theo nghề. [Chuỗi tiến độ](docs/period-chain.md) chạy 16 lệnh cho mỗi bản. W30 làm 600, W31 thêm 100 m². Sửa T24 giảm 5 m² thì lũy kế còn 695, nghiệm thu 630, còn thi công 305 và cần 244 giờ công. Chi phí dự báo tách khỏi chuyển nhóm và chứng từ chi. [Đối chiếu và giới hạn](COORDINATION.md#check-29).
<!-- end-check -->

<a id="checked-28"></a>
**v0.28.0 · Nhận việc, nhập nhiều bảng và truy căn cứ** · Ba bộ mẫu [CSV, JSON và Excel bốn trang](docs/workbench-manifest.md) cho cùng số khi nhập hai lần. Trong 16 dòng, T24 đổi từ 120 thành 145 m² gồm 5 m² sửa. Chỉ BB24 phải kiểm lại theo. Kết quả tuần là 620 m² mới và 540 m² nghiệm thu. [Ma trận ba yêu cầu](docs/standards-matrix.md) giữ cả hai căn cứ của Y03 cho đến khi người kiểm xác nhận lựa chọn và ngoại lệ. [Đối chiếu và giới hạn](COORDINATION.md#check-28).
<!-- end-check -->

<a id="checked-27"></a>
**v0.27.0 · Kiểm đến dòng chứng từ và việc chuyển kỳ** · Đã tái hiện [8 tình huống](docs/evidence.md) từ gói v0.26.0 rồi kiểm lại qua Hub. WK-B4 giữ 8 giờ công và chờ xác minh sản lượng. BO-11 còn thấy chênh −1 thanh. P7 giữ +3/−2/+1 mm, chưa đủ sổ đo. P01 trùng tên nhưng khác nội dung bị giữ riêng. W31 báo 100 m² trong kỳ, chưa tính lũy kế. WO-11 và WO-12 cùng chuyển ca, tỷ lệ tháng vẫn là 9/11. [Đối chiếu và giới hạn](COORDINATION.md#check-27).
<!-- end-check -->

[Lộ trình và kết quả đến v0.26.0](docs/history/roadmap-through-026.md)

## Điều kiện còn chờ trước khi kết luận tại đơn vị

| Hạng mục | Phần cần thêm để kiểm trực tiếp |
|---|---|
| Nghề, QS và Planning | Hồ sơ đã được phép dùng, hai lần sửa, lịch, dự toán, báo cáo độc lập và người phụ trách xác minh. So cả ca đạt và ca chờ theo [quy trình nghề](docs/vi-roles.md). Mẫu giá, sổ kho và khối lượng không thay xác nhận hiện trường |
| MS Project, Excel và CSI | Bản MPP, bảng xuất và lịch công việc thực đã cấp, đối chiếu ngày chốt và phương án trên bản sao. Với ETABS, SAFE, SAP2000 và CSiBridge, cần bảng xuất theo đúng sản phẩm, phiên bản, hệ trục, đơn vị và lần chạy. Chưa thử API hoặc thực hiện phân tích thiết kế |
| Tiêu chuẩn, giấy phép và hồ sơ nghề | Danh mục, điều khoản được phép đọc, chỉ dẫn áp dụng, quy định địa phương theo thời điểm và dữ liệu bảo trì cùng người kiểm. Không xác nhận pháp lý, an toàn hay khả năng chịu lực bằng dữ liệu tổng hợp |
| Manage và BCF | Bản NWF thử riêng, phép kiểm đã lưu, Manage tương thích, XSD BCF đúng phiên bản và ứng dụng nhận BCF. So kết quả, GUID, camera và trạng thái. Không tự chạy lại clash |
| CDE | Đích thử của nhà cung cấp, tài khoản chỉ đọc đã cấp, tài liệu và lịch sử giao dịch thử đã có sẵn. So quyền, phiên bản, xung đột, lặp yêu cầu và biên nhận. Ghi, phát hành hay đồng bộ cần ủy quyền riêng |
| IFC/IDS và COBie/FM | Mô hình, yêu cầu thông tin, phiên bản COBie, danh mục, đơn vị và bảng ánh xạ bên nhận đã thống nhất. Cần hệ FM thử và bản xuất lại được phép dùng. Chưa có kết luận tuân thủ toàn bộ tiêu chuẩn |
| Cài đặt và phát hành | Cần đối chiếu thông báo còn thiếu hoặc khác nhau của bcf-client, IfcOpenShell, IfcTester và odfpy bằng nguồn đúng phiên bản trước quyết định phân phối. Chưa kiểm máy nhận hoặc bản in giấy |

Khi có nguồn và quyền phù hợp, kiểm phần tương ứng theo [quy ước điều phối](AGENTS.md). Giữ nguyên phiên Revit khác và hồ sơ thật. Không mở mốc mới chỉ vì các bài ngoại tuyến đã đạt.

## Điều kiện kết thúc một đợt

- Ghi rõ dữ liệu đã quan sát, giả định, ngưỡng kiểm, giới hạn còn lại và tình trạng lưu của tài liệu thử.
- Chạy lại các ca bị ảnh hưởng và bộ tích hợp trong [HANDOFF](HANDOFF.md). So kết quả tải trên trang với đầu ra bằng CLI.
- Cập nhật trang khi có nội dung mới, kiểm bố cục nhỏ và lớn, so mã băm tệp phát hành và chạy lại từ bản giải nén.
- Cập nhật nhật ký, phiên bản và việc còn chờ. Kiểm tình trạng các phiên trước khi lưu trữ.
