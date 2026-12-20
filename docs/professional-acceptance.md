# Nghiệm thu theo nghề và bàn giao liên bộ phận

[Kết quả v0.36.0](acceptance-35.md) · 360 ca theo nghề, 108 câu giao việc, 324 tình huống phải dừng và 12 tuyến bàn giao. Cả 38 vị trí còn chờ thử tại đơn vị.

[Thực hành trên trang](../index.html#reviews) · [Tất cả lệnh theo nghề](vi-roles.md) · [Bộ nguồn và cách nhập](workbench.md) · [Kết quả máy đọc](../examples/workbench/professional-results.json)

**Bộ gốc gồm 36 hồ sơ, 216 ca nghiệp vụ, 6 tuyến bàn giao.** Các ca dùng dữ liệu giả định để kiểm phần mềm. Một ca đạt khi máy trả đúng kết quả mong đợi, kể cả khi phải giữ hồ sơ chờ xử lý. Chưa có xác nhận của người làm nghề trên hồ sơ thực.

## Chạy lại từ thư mục gốc

```powershell
$py = '.\.venv\Scripts\python.exe'
& $py -B -m examples.workbench.trial --role vn-shopdrawing-engineer --output .qa/shop-mau
& $py -B -m examples.workbench.proof --role vn-shopdrawing-engineer --output .qa/shop-kiem
& $py -B -m examples.workbench.proof --verify --output .qa/nghiem-thu-36
```

Chọn thư mục đầu ra mới mỗi lần. Lệnh đầu xuất một hồ sơ thực hành. Lệnh thứ hai chạy sáu tình huống. Thay mã nghề sau `--role` theo bảng dưới. Lệnh cuối chạy đủ bộ, đối chiếu từng byte của báo cáo chung với bản đóng gói. Bỏ `--output` nếu không cần giữ các tệp thử. Mỗi ca dùng kho tạm độc lập. Cần openpyxl khi muốn tạo thêm tệp Excel.

| Tình huống | Căn cứ được kiểm | Mở trong thư mục của nghề |
|---|---|---|
| Đủ dữ liệu | Hỏi đúng nghề, chọn đúng lệnh, kiểm số liệu, đọc lại báo cáo theo trang và so SHA-256 của từng nguồn | `base/packet.json`, `base/result.json`, `base/review.csv` |
| Thiếu hồ sơ | Rút đúng một nguồn. Tách phần làm được hoặc dừng và nêu mã tài liệu cần xin. Không tự điền số 0 | `missing/packet.json` và mục `missing` trong `checks.json` |
| Sai mã, đơn vị hoặc phạm vi | Tìm dòng bị ảnh hưởng và đối chiếu riêng số còn tin cậy | `invalid/result.json` |
| Bản sửa và dữ liệu trùng | So với số gốc, chạy lại bằng đầu vào lặp và kiểm việc không cộng hai lần hoặc chuyển chờ | `revised/result.json`, `duplicate/result.json` |
| Thiếu công cụ hoặc quyền | Định tuyến từ chối, không trả đầu mối khác. Thử gọi lệnh đã tắt ở chế độ mô phỏng phải bị từ chối | `checks.json`, mục `denied` |
| Bàn giao và trả lại | Bên nhận trả đúng dòng, người lập bổ sung và mở lại lịch sử theo đúng vai trò và dự án. Hai phiên bản của người lập, một phản hồi bên nhận, không có quyết định duyệt | `return.json`, `checks.json` |

Trong 36 ca thiếu nguồn, 11 ca vẫn có báo cáo một phần và 25 ca dừng ở tài liệu bắt buộc. Chỉ các sổ thử được ghi vào dự án SQLite tạm. Khi làm việc thật, chỉ ghi `project_checkpoint` nếu đã được giao lưu. Đối chiếu lại nguồn khi gọi `project_resume`. Hồ sơ mẫu không thay thế quyền truy cập hay thẩm quyền phê duyệt.

## Tra theo vị trí

Chọn tên nghề để xem cách nhận việc. Liên kết skill mở hướng dẫn nghiệp vụ. Mã dòng là điểm bắt đầu khi trả hồ sơ cho người lập. Một số nghề dùng chung lệnh với bảng và cách kiểm riêng.

| Số và vị trí | Skill và lệnh chính | Đối chiếu trên mẫu | Mã dòng và người kiểm |
|---|---|---|---|
| [01 · Đội trưởng thi công và giám sát tổ thợ](roles-field-plan.md#r01) · `vn-foreman` | [crew-shift-handover](../skills/crew-shift-handover/SKILL.md) · `site_output_reconcile` | Phiếu tổ ghi 32 m² gồm 4 m² sửa, nên 32 − 4 = 28 m² mới. Bản R02 báo 36, còn 32 m² mới. | `WK-B4` · Kỹ sư thi công |
| [02 · Kỹ sư thi công](roles-field-plan.md#r02) · `vn-site-engineer` | [site-diary-review](../skills/site-diary-review/SKILL.md) · `site_output_reconcile` | 80 − 65 = 15 m² chưa làm. 65 − 50 = 15 m² chờ biên bản. Nếu biên bản có 55 m² thì chờ 10 m². | `WK-B4` · Chỉ huy trưởng và QA/QC |
| [03 · Kỹ sư QA/QC nhà thầu](roles-field-plan.md#r03) · `vn-site-qa-qc` | [reinspection-register](../skills/reinspection-register/SKILL.md) · `site_evidence_review` | Ba vị trí. Ban đầu chỉ T01 đủ, T02 thiếu phiếu LOT-2, T03 còn NCR-08. Bổ sung phiếu đúng lô cho T02 cho hai vị trí đủ. | `T01` · Trưởng QA/QC và tư vấn giám sát |
| [04 · Kỹ sư an toàn lao động (HSE)](roles-field-plan.md#r04) · `vn-hse-engineer` | [reinspection-register](../skills/reinspection-register/SKILL.md) · `site_evidence_review` | H01 đủ kiểm lại và đóng, H02 chỉ có ảnh, H03 thiếu người nhận. Bổ sung đủ hai xác nhận H02 tăng từ một lên hai việc đóng. | `H02` · Phụ trách HSE |
| [05 · Nhân viên vận hành máy xây dựng (cẩu tháp, máy xúc)](roles-field-plan.md#r05) · `vn-equipment-operator` | [equipment-shift-log](../skills/equipment-shift-log/SKILL.md) · `equipment_shift_review` | Ca 20h–04h có 8 giờ. 5 làm + 2 chờ + 1 bảo trì. Hai chuyến có phiếu bổ sung nâng 18 lên 20 chuyến. | `I-1` · Điều phối cơ giới |
| [06 · Thợ cốp pha](roles-field-plan.md#r06) · `vn-formwork-worker` | [material-transfer](../skills/material-transfer/SKILL.md) · `site_transfer_reconcile` | 40 = 24 tấm đang dùng + 10 chuyển + 4 lưu tại khu + 2 chờ. Kiểm thêm một tấm tại khu thì còn 1 chờ và 5 tại khu. | `LC-7` · Đội trưởng cốp pha và thủ kho |
| [07 · Thợ nề](roles-field-plan.md#r07) · `vn-mason` | [masonry-shift-output](../skills/masonry-shift-output/SKILL.md) · `site_output_reconcile` | Theo quy tắc trừ toàn bộ, 24 − 3 = 21 m². Đo lại ô cửa 4 m² thì còn 20 m², phần sửa M09 vẫn 2 m². | `MA-12` · Đội trưởng xây trát |
| [08 · Thợ điện nước](roles-field-plan.md#r08) · `vn-mep-installer` | [mep-installation-handover](../skills/mep-installation-handover/SKILL.md) · `site_evidence_review` | N3 đã lắp 12 m, có phiếu thử đúng. E3 có 4 điểm nhưng phiếu E2 nên chưa ghép. BB-N3 làm N3 đủ biên bản. | `N3` · Kỹ sư cơ điện và QA/QC |
| [09 · Thợ sắt](roles-field-plan.md#r09) · `vn-rebar-worker` | [material-transfer](../skills/material-transfer/SKILL.md) · `site_transfer_reconcile` | 8 tồn đầu + 32 nhận − 30 lắp − 2 trả = 8 thanh. Thực đếm 7 cho lệch −1. Đếm lại 8 thì chênh 0. | `BO-11` · Đội trưởng thép và thủ kho |
| [10 · Thợ hàn](roles-field-plan.md#r10) · `vn-welder` | [weld-traceability](../skills/weld-traceability/SKILL.md) · `weld_history_review` | Hai mối mới W21/W22 và một lượt sửa W18. KT-5 chỉ khớp W21. Có thêm KT-6 cho W22 thì hai mối có báo cáo, còn W18 chờ. | `W21` · Kỹ sư hàn và QA/QC |
| [11 · Thủ kho công trường](roles-management-plan.md#r11) · `vn-site-storekeeper` | [material-transfer](../skills/material-transfer/SKILL.md) · `stock_movement_review` | 120 + 80 + 5 − 65 = 140 bao. Đếm 138 cho lệch −2. Đếm lại 140, không có hàng bị giữ hoặc đã dành nên có 140 bao khả dụng. | `LO-06` · Kế toán vật tư và thủ kho |
| [12 · Kỹ sư đấu thầu xây lắp](roles-management-plan.md#r12) · `vn-tender-engineer` | [tender-addendum-review](../skills/tender-addendum-review/SKILL.md) · `tender_addendum_review` | Giá 380.000 đồng/m. Tăng từ 240 lên 265 m cho 25 × 380.000 = 9.500.000 đồng. Bản sửa tăng 30 m, tổng 270 × 380.000 = 102.600.000 đồng. Đơn vẫn ghi 240 m. | `PL-02` · Trưởng phòng đấu thầu |
| [13 · Chuyên viên mua hàng và cung ứng vật tư công trường](roles-management-plan.md#r13) · `vn-procurement` | [procurement-delivery-review](../skills/procurement-delivery-review/SKILL.md) · `procurement_delivery_review` | 1.000 − 180 − (250 − 30) = 600 m. Sau đổi ngày, cần 820 m. Lấy tròn 137 kiện × 6 = 822 m. B gồm cước, 822 × 43.000 = 35.346.000 đồng. | `PO-77/D1` · Thủ kho và trưởng mua hàng |
| [14 · Kỹ sư QS – Bóc tách và kiểm soát khối lượng](roles-management-plan.md#r14) · `vn-quantity-surveyor` | [qs-period-review](../skills/qs-period-review/SKILL.md) · `qs_period_review` | Thiết kế (420 − 20) × 0,15 = 60 m³. K5 có 56 − 40 = 16 m³. Sau sửa, BB-11 và BB-14 có 10 + 5 = 15 m³, còn 60 − 55 = 5 m³ cần xác minh. | `BB-14` · Trưởng QS và QA/QC |
| [15 · Chuyên viên hợp đồng, thanh quyết toán và yêu cầu bồi hoàn](roles-management-plan.md#r15) · `vn-contract-claims` | [contract-period-review](../skills/contract-period-review/SKILL.md) · `contract_period_review` | Đề nghị trước thuế bằng 2.400 − 1.900 − 60 − 25 = 415 triệu đồng. PT-05 ghi thực nhận 200 rồi 230 triệu đồng. Phát sinh chờ 80 triệu đồng vẫn nằm ngoài lũy kế. | `PT-05` · Trưởng bộ phận hợp đồng và kế toán trưởng |
| [16 · Kế toán công trường](roles-management-plan.md#r16) · `vn-site-accountant` | [site-advance-review](../skills/site-advance-review/SKILL.md) · `site_advance_review` | Dư ban đầu 30 − 21 − 4 = 5 triệu đồng. Sửa khoản đã duyệt còn 20 triệu đồng thì dư 6 triệu, trong đó 3 triệu chờ và 3 triệu chưa giải trình. | `HD-08` · Thủ quỹ và kế toán trưởng |
| [17 · Chỉ huy trưởng công trường](roles-management-plan.md#r17) · `vn-site-manager` | [crew-shift-handover](../skills/crew-shift-handover/SKILL.md) · `site_shift_review` | Hai khoảng 7–10 giờ và 9–11 giờ trùng 1 giờ. Khi tổ 2 bắt đầu lúc 10 giờ, hai khoảng chỉ tiếp giáp. Tổ 1 vẫn thiếu xác nhận, tổ 2 và tổ 3 có thể trình xem xét riêng. | `CA-2` · Chỉ huy trưởng và kỹ sư hiện trường |
| [18 · Kỹ sư quản lý tiến độ](roles-management-plan.md#r18) · `vn-planning-engineer` | [project-controls](../skills/project-controls/SKILL.md) · `progress_quantity_track` | Năm ca kế hoạch 5 × 130 = 650 m², báo 5 × 120 = 600 m², nghiệm thu 5 × 108 = 540 m². T24 tăng 20 m² thì thực hiện 620, thiếu 30 và chờ nghiệm thu 80 m². | `T24` · Kỹ sư tiến độ và kỹ sư hiện trường |
| [19 · Trưởng nhóm và nhân viên điều phối dự án](roles-management-plan.md#r19) · `vn-project-coordinator` | [rfi-revision-review](../skills/rfi-revision-review/SKILL.md) · `rfi_revision_review` | Hai lần phát hành, ban đầu chỉ R02 có phản hồi cùng mã. Bổ sung PH-03 đúng PC-03 thì cả hai bản có phản hồi. Hạn bản R03 vẫn chưa có căn cứ. | `RFI-17` · Chủ trì thiết kế và trưởng nhóm điều phối |
| [20 · Giám đốc dự án (PM)](roles-management-plan.md#r20) · `vn-project-manager` | [project-forecast-review](../skills/project-forecast-review/SKILL.md) · `project_forecast_review` | Thực tế 6 tỷ đồng, phần còn lại 0,5 + 4 = 4,5 tỷ đồng. Sau sửa, cơ sở 6 + 0,5 + 3,8 = 10,3 tỷ đồng, vượt ngân sách 0,3 tỷ đồng. Kịch bản thêm 0,3 tỷ đồng thành 10,6 tỷ đồng. | `CL-2` · Giám đốc dự án, QS và kế toán trưởng |
| [21 · Kỹ sư khảo sát trắc địa phục vụ thiết kế](roles-design-plan.md#r21) · `vn-survey-engineer` | [survey-control-review](../skills/survey-control-review/SKILL.md) · `survey_point_compare` | P04 lệch (30,012 − 30,000) × 1.000 = +12 mm, vượt 10 mm. Đo lại còn +7 mm. Bốn điểm đợt D1 trong giới hạn sau sửa, P05 đợt D2 vẫn thiếu hệ cao độ. | `P04` · Chủ nhiệm khảo sát |
| [22 · Kỹ sư trắc đạc công trình](roles-field-plan.md#r22) · `vn-construction-surveyor` | [survey-control-review](../skills/survey-control-review/SKILL.md) · `survey_point_compare` | P7 có 1.003 − 1.000 = +3, 1.998 − 2.000 = −2, 3.001 − 3.000 = +1 mm. Đo lại X lệch +6 mm, vượt giới hạn 5 mm. P8 thiếu số đo nên không tính. | `P7` · Tổ trưởng trắc đạc và kỹ sư thi công |
| [23 · Kỹ sư địa kỹ thuật và địa chất công trình](roles-design-plan.md#r23) · `vn-geotechnical-engineer` | [geotech-sample-trace](../skills/geotech-sample-trace/SKILL.md) · `geo_sample_trace` | M02 tại HK-01 sâu 2–3 m có w tăng 19,5 − 18 = 1,5 điểm phần trăm. Cập nhật B01 và B03 thì 4 bảng chờ giảm còn 2 do M07 vẫn trùng ở HK-02 và HK-03. | `M02` · Phòng thí nghiệm và chủ trì địa kỹ thuật |
| [24 · Kiến trúc sư](roles-design-plan.md#r24) · `vn-architect` | [room-finish-review](../skills/room-finish-review/SKILL.md) · `design_room_reconcile` | P301A và P301B có 12 + 18 = 30 m², bằng P301 cũ. Bảng B đang có cả 3 mã. Bỏ mã cũ còn 2 phòng. | `P301` · Chủ trì kiến trúc |
| [25 · Nhà thiết kế nội thất](roles-design-plan.md#r25) · `vn-interior-designer` | [room-finish-review](../skills/room-finish-review/SKILL.md) · `design_finish_reconcile` | Trần T01 có 70 m². Vách 8 m² chỉ ghép được khi VL07 trên tờ và phiếu khớp nhau, tổng 78 m². T02 hết hiệu lực và T03 chưa đo vẫn giữ riêng. | `V01` · Chủ trì nội thất và mua sắm |
| [26 · Kiến trúc sư cảnh quan](roles-design-plan.md#r26) · `vn-landscape-architect` | [landscape-interface-review](../skills/landscape-interface-review/SKILL.md) · `landscape_interface_review` | 16 hố mỗi hố 1 cây, giữ CT05 và CT06 còn 14 cây. Xác minh CT05 thì 14 + 1 = 15 cây. | `CT05` · Chủ trì cảnh quan và hạ tầng |
| [27 · Kỹ sư kết cấu](roles-design-plan.md#r27) · `vn-structural-engineer` | [structural-revision-review](../skills/structural-revision-review/SKILL.md) · `structural_revision_reconcile` | 435.000 N chia 1.000 = 435 kN trên trục Global, cùng dấu Fz. Bảng nhận ghi 450 − 435 = +15 kN. Sửa C04 về 435 kN thì cả 4 dòng khớp. Phép đối chiếu chưa xác nhận an toàn kết cấu. | `C04` · Chủ trì kết cấu và người kiểm độc lập |
| [28 · Kỹ sư cơ điện công trình](roles-design-plan.md#r28) · `vn-mep-engineer` | [mep-connection-review](../skills/mep-connection-review/SKILL.md) · `mep_connection_reconcile` | Hai tờ cũ gồm E-01 ghi 9 thay vì 11 kW và P-01 ghi 25 thay vì 32 mm. Sửa điện xong còn 1 trong 5 điểm chờ, riêng P01 có 11 − 11 = 0 kW. | `P01` · Chủ trì điện và chủ trì cơ điện |
| [29 · Kỹ thuật viên dựng hình BIM](roles-design-plan.md#r29) · `vn-bim-modeler` | [revit-change-reconcile](../skills/revit-change-reconcile/SKILL.md) · `revit_change_reconcile` | 18 cửa trừ 3 đích còn 15 cửa giữ nguyên. D01 từ 900 lên 950 mm đúng phiếu đầu. Phiếu sửa lên 980 mm thì bản trích còn thiếu 980 − 950 = 30 mm, riêng 17 cửa còn lại khớp. | `D01` · Trưởng nhóm dựng hình BIM |
| [30 · Điều phối viên BIM](roles-design-plan.md#r30) · `vn-bim-coordinator` | [bim-federation-preflight](../skills/bim-federation-preflight/SKILL.md) · `bim_federation_preflight` | Thiếu MEP nên chỉ 2 trong 3 mô hình đủ căn cứ. Khi đủ bản B, 3 mô hình × 3 mốc = 9 điểm khớp. Một cặp đủ nguồn để rà lại 8 vấn đề, số va chạm 0 chưa phải xác nhận đóng. | `MEP` · Điều phối BIM và chủ trì cơ điện |
| [31 · Quản lý BIM](roles-design-plan.md#r31) · `vn-bim-manager` | [bim-delivery-readiness](../skills/bim-delivery-readiness/SKILL.md) · `cde_check_delivery` | Có 3 biên nhận nhưng chỉ 2 gói có kế hoạch nhóm. P03 thiếu người duyệt và dòng nhóm. Bổ sung cả hai thì 3 gói đủ căn cứ trình kiểm, chưa phát hành. | `P03` · Quản lý BIM và PM |
| [32 · Chuyên viên pháp lý dự án và hồ sơ giấy phép xây dựng](roles-management-plan.md#r32) · `vn-permit-specialist` | [permit-dossier-review](../skills/permit-dossier-review/SKILL.md) · `permit_dossier_review` | KT-01 R03 ghi 4.880 m², đơn và bảng chỉ tiêu cùng 4.820 m², lệch 60 m². KT-01 R04 còn 4.820 m², chênh bằng 0. Vẫn chờ phản hồi đúng bản. | `KT-01` · Phụ trách pháp chế và chủ trì kiến trúc |
| [33 · Quản lý vận hành và bảo trì tòa nhà](roles-management-plan.md#r33) · `vn-facility-manager` | [fm-workorder-review](../skills/fm-workorder-review/SKILL.md) · `fm_workorder_review` | Có 12 phiếu đến hạn, 9 đúng hạn nên đạt 75%. BB-10 sửa ngày hoàn tất từ 20/07 về đúng hạn 19/07, tỷ lệ thành 10/12 = 83,33%. Vẫn có hai phiếu mở quá hạn. | `WO-10` · Trưởng kỹ thuật vận hành |
| [34 · Chuyên gia kỹ thuật BIM](roles-specialist-plan.md#r34) · `vn-bim-specialist` | [bim-rule-authoring](../skills/bim-rule-authoring/SKILL.md) · `bim_rule_pack_review` | Trong 12 tường, tường 11 thiếu FireRating, tường 12 có giá trị rỗng nên 12 − 2 = 10 đạt. Bổ sung giá trị tường 12 thì 11 đạt. W01 chỉ kiểm có nội dung, chưa đánh giá khả năng chịu lửa. | `0rTMWQn4X4qwa9v0k5xakl` · Chuyên gia BIM và trưởng nhóm dựng hình |
| [35 · Tư vấn BIM](roles-specialist-plan.md#r35) · `vn-bim-consultant` | [bim-requirements-trace](../skills/bim-requirements-trace/SKILL.md) · `bim_requirements_trace` | 8 yêu cầu trừ EIR-06, EIR-07 thiếu chứng cứ và EIR-08 sai lần sửa còn 5 đủ nguồn. Thay biên bản EIR-08 đúng R02 thì có 6 đủ nguồn và 2 việc còn chờ. | `EIR-08` · Tư vấn BIM và đại diện bên thuê |
| [36 · Kỹ sư triển khai bản vẽ thi công](roles-specialist-plan.md#r36) · `vn-shopdrawing-engineer` | [shopdrawing-package-review](../skills/shopdrawing-package-review/SKILL.md) · `shopdrawing_package_review` | 1.202 + 1.798 = 3.000 mm đúng tổng nhưng X1 và X2 lệch +2 và −2 mm, đều vượt 1 mm. Sau sửa hai đoạn khớp. RFI-17 vẫn mở nên chỉ tờ S-06 đủ căn cứ trình kiểm. | `S-05` · Chủ trì MEP và trưởng nhóm Shopdrawing |

## Sáu tuyến bàn giao

Mỗi tuyến chạy lại sau một thay đổi, kiểm các mắt xích phụ thuộc và số phải giữ nguyên. Trong `links/paths.json`, `receipts` chỉ tới thư mục từng lần gọi. Mở `packet.json` và `result.json` của từng bước để xem phép tính. Riêng `schedule_optimize` trả `scenario.json`. Tổng cộng 37 bước giao nhận và 76 lượt gọi, gồm các bước dùng lại nguồn và ca đối chứng.

### 1. Từ sản lượng tổ đội đến dự báo chi phí

Biên bản BB-14 giảm từ 6 xuống 5 m³ tại sàn S04. Phiếu chi PC-05 giữ nguyên. Đề nghị giảm 2 triệu đồng, dự báo giảm cùng mức. Tiền đã chi theo phiếu vẫn là 200 triệu đồng.

[Đội trưởng thi công và giám sát tổ thợ](../skills/vn-foreman/SKILL.md) → [Kỹ sư thi công](../skills/vn-site-engineer/SKILL.md) → [Kỹ sư QA/QC nhà thầu](../skills/vn-site-qa-qc/SKILL.md) → [Kỹ sư QS – Bóc tách và kiểm soát khối lượng](../skills/vn-quantity-surveyor/SKILL.md) → [Chuyên viên hợp đồng, thanh quyết toán và yêu cầu bồi hoàn](../skills/vn-contract-claims/SKILL.md) → [Kế toán công trường](../skills/vn-site-accountant/SKILL.md) → [Giám đốc dự án (PM)](../skills/vn-project-manager/SKILL.md)

| Chỉ tiêu | Trước | Sau |
|---|---:|---:|
| Sản lượng mới của tổ (m³) | 7 | 7 |
| Chi phí dự báo (đồng) | 10.500.000.000 | 10.498.000.000 |
| Biên bản BB-14 (m³) | 6 | 5 |
| Đã chi theo chứng từ (đồng) | 200.000.000 | 200.000.000 |
| Khối lượng trong kỳ (m³) | 16 | 15 |
| Giá trị đề nghị (đồng) | 415.000.000 | 413.000.000 |

### 2. Từ phụ lục DN100 đến phiếu cấp cho đội lắp đặt

Dời 22 m còn lại của PO-77 đợt D1 từ 27/07 sang 31/07, qua ngày cần 30/07. Nhu cầu mua tăng 22 m. Số kiện quy đổi từ 66 lên 90 m. Tuyến N3 còn chờ biên bản nghiệm thu.

[Kỹ sư đấu thầu xây lắp](../skills/vn-tender-engineer/SKILL.md) → [Chuyên viên mua hàng và cung ứng vật tư công trường](../skills/vn-procurement/SKILL.md) → [Thủ kho công trường](../skills/vn-site-storekeeper/SKILL.md) → [Thợ điện nước](../skills/vn-foreman/references/crews/vn-mep-installer.md)

| Chỉ tiêu | Trước | Sau |
|---|---:|---:|
| Tồn khả dụng sau cấp (m) | 168 | 168 |
| Nhu cầu ống (m) | 265 | 265 |
| Đã lắp (m) | 12 | 12 |
| Đã cấp cho đội (m) | 12 | 12 |
| Vật tư về kịp (m) | 22 | 0 |
| Sau làm tròn theo quy cách (m) | 66 | 90 |
| Cần mua (m) | 63 | 85 |

### 3. Từ mốc khảo sát đến hồ sơ hoàn công lỗ mở

Cập nhật mép phải P-R từ 1,500 m lên 1,520 m trong khu T05-B. Tờ S-05 lần R02 theo lỗ D5 rộng 520 mm. Thực đo mép phải lệch −19 mm, chuyển trắc đạc kiểm lại. Ca sai hệ cao độ, sửa ngoài phạm vi và dẫn bản tờ cũ đều bị giữ.

[Kỹ sư khảo sát trắc địa phục vụ thiết kế](../skills/vn-survey-engineer/SKILL.md) → [Kỹ sư địa kỹ thuật và địa chất công trình](../skills/vn-geotechnical-engineer/SKILL.md) → [Kỹ sư cơ điện công trình](../skills/vn-mep-engineer/SKILL.md) → [Kỹ thuật viên dựng hình BIM](../skills/vn-bim-modeler/SKILL.md) → [Kỹ sư triển khai bản vẽ thi công](../skills/vn-shopdrawing-engineer/SKILL.md) → [Kỹ sư trắc đạc công trình](../skills/vn-construction-surveyor/SKILL.md)

| Chỉ tiêu | Trước | Sau |
|---|---:|---:|
| Chênh tọa độ X hoàn công (mm) | 1 | -19 |
| Điểm vượt dung sai | 0 | 1 |
| Tờ cần cập nhật | 0 | 1 |
| Chiều rộng lỗ mở (mm) | 500 | 520 |
| Cấu kiện ngoài phạm vi giữ nguyên | 1 | 1 |
| Tờ đủ căn cứ trình kiểm | 2 | 2 |
| Mép đã đo | 2 | 2 |
| Mẫu đã đối chiếu | 1 | 1 |

### 4. Từ giao ban ca đến lịch dời mũi và biểu nhân lực

Mặt bằng T04-B chưa bàn giao ca S1 ngày 27/07/2026. Dời mũi T04-B sang ca ngày 28/07. Công việc hoàn thành ngày 29/07, muộn một ca so với mốc gốc. Đỉnh nhân lực giảm từ 6 xuống 4 người. Sổ HSE sai khu và tình huống khẩn cấp đều bị giữ trước khi xếp lịch.

[Đội trưởng thi công và giám sát tổ thợ](../skills/vn-foreman/SKILL.md) → [Nhân viên vận hành máy xây dựng (cẩu tháp, máy xúc)](../skills/vn-foreman/references/crews/vn-equipment-operator.md) → [Kỹ sư an toàn lao động (HSE)](../skills/vn-hse-engineer/SKILL.md) → [Chỉ huy trưởng công trường](../skills/vn-site-manager/SKILL.md) → [Kỹ sư quản lý tiến độ](../skills/vn-planning-engineer/SKILL.md)

| Chỉ tiêu | Trước | Sau |
|---|---:|---:|
| Đã làm (m²) | 28 | 28 |
| Giờ công thực tế | 28 | 28 |
| Mốc hết ca | 2 | 3 |
| Ca bắt đầu (từ 0) | 0 | 1 |
| Ngày dự báo xong trong tháng | 28 | 29 |
| Công việc trễ | 0 | 1 |
| Mặt bằng chưa bàn giao | 0 | 1 |
| Nhân lực thứ Hai | 6 | 2 |
| Số người cao nhất | 6 | 4 |
| Còn lại (m²) | 56 | 56 |
| Giờ công còn cần | 56 | 56 |
| Nhân lực thứ Ba | 4 | 4 |
| Nhân lực thứ Tư | 0 | 4 |

### 5. Từ yêu cầu thông tin BIM đến phiếu bảo trì quạt

EIR-04 chuyển từ R02 sang R03, yêu cầu thêm mã tem TAG-001 cho quạt AS-001. Giữ WO-01 cho đến khi kiểm lại mô hình và sổ AS-001 có mã tem đúng bản R03. Còn 8 vấn đề phối hợp cần kiểm lại. WO-02 của AS-002 vẫn chuyển ca.

[Tư vấn BIM](../skills/vn-bim-consultant/SKILL.md) → [Quản lý BIM](../skills/vn-bim-manager/SKILL.md) → [Chuyên gia kỹ thuật BIM](../skills/vn-bim-specialist/SKILL.md) → [Kỹ thuật viên dựng hình BIM](../skills/vn-bim-modeler/SKILL.md) → [Điều phối viên BIM](../skills/vn-bim-coordinator/SKILL.md) → [Quản lý vận hành và bảo trì tòa nhà](../skills/vn-facility-manager/SKILL.md)

| Chỉ tiêu | Trước | Sau |
|---|---:|---:|
| Tài sản bị ảnh hưởng | 0 | 1 |
| Phiếu bảo trì chờ xác minh | 0 | 1 |
| Vấn đề chờ kiểm lại | 0 | 8 |
| Thuộc tính còn thiếu | 0 | 1 |
| Gói sẵn sàng | 3 | 2 |
| Cặp bộ môn đủ điều kiện | 1 | 0 |
| Phiếu chuyển ca | 2 | 1 |
| Yêu cầu đủ căn cứ | 2 | 1 |
| Mô hình đủ căn cứ | 1 | 0 |

### 6. Từ chỉ tiêu trên đơn đến việc PM cần xem xét

KT-01 đổi R03 sang R04. Diện tích sảnh P301 giảm 60 m², phần còn lại 4.200 m². R04 khớp 4.820 m². R03 và R04 vẫn chờ phản hồi. Dự báo chi phí không đổi.

[Chuyên viên pháp lý dự án và hồ sơ giấy phép xây dựng](../skills/vn-permit-specialist/SKILL.md) → [Kiến trúc sư](../skills/vn-architect/SKILL.md) → [Trưởng nhóm và nhân viên điều phối dự án](../skills/vn-project-coordinator/SKILL.md) → [Giám đốc dự án (PM)](../skills/vn-project-manager/SKILL.md)

| Chỉ tiêu | Trước | Sau |
|---|---:|---:|
| Diện tích trên đơn (m²) | 4.820 | 4.820 |
| Chênh diện tích (m²) | 60 | 0 |
| Diện tích trên bản vẽ (m²) | 4.880 | 4.820 |
| Chi phí dự báo (đồng) | 10.500.000.000 | 10.500.000.000 |
| Hồ sơ chờ phản hồi | 1 | 2 |
| Lần sửa bản vẽ | 3 | 4 |

Các chỉ tiêu giữ đơn vị của nguồn. Số tiền trong mẫu là đồng Việt Nam. Mốc ca bắt đầu từ 0, mốc kết thúc là ranh giới sau ca cuối. Mọi kịch bản chỉ để đối chiếu, không điều động nhân lực hoặc thay đổi tiến độ gốc.
