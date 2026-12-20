# Nhận việc thiết kế và tư vấn

<!-- AUDIT26-START -->
**Rà soát v0.26.0** · [Bảng 36 hồ sơ](../ROADMAP.md#role-audit) · [Lệnh dùng chung](../ROADMAP.md#role-commands)

[21 Kỹ sư khảo sát trắc địa](#audit-21) · [23 Kỹ sư địa kỹ thuật](#audit-23) · [24 Kiến trúc sư](#audit-24) · [25 Thiết kế nội thất](#audit-25) · [26 Kiến trúc sư cảnh quan](#audit-26) · [27 Kỹ sư kết cấu](#audit-27) · [28 Kỹ sư cơ điện](#audit-28) · [29 Kỹ thuật viên dựng hình BIM](#audit-29) · [30 Điều phối viên BIM](#audit-30) · [31 Quản lý BIM](#audit-31)

Mỗi mục dưới đây có quy trình mẫu và bảng kiểm kê riêng. Bảng phân biệt lệnh trong hồ sơ nghề với lệnh được gợi ý theo bước. Các thao tác thủ công trong phần hướng dẫn chưa mặc nhiên có lệnh tự động. Hai câu thử ghi kết quả định tuyến hiện tại, trước khi bổ sung chức năng. [Đọc cách kiểm](../ROADMAP.md#role-routing). Phần đề xuất sau bảng dùng số liệu giả định, ngưỡng do bài thử đặt ra và chưa có trong bản đang chạy.
<!-- /AUDIT26-START -->

Phụ lục của [lộ trình mở rộng nghiệp vụ](../ROADMAP.md), gồm 10 vị trí hiện có. Mỗi câu trích dẫn là lời giao việc sau khi đã xác định vai trò. Các ca giả định dưới đây bổ sung cho các ca thử trong bảng chính của lộ trình. Chạy từ thư mục gốc trên bản sao được phép dùng.

**Cách dùng bản ngoại tuyến.** Chạy `examples.workbench.prepare` **một lần** cho cả năm phụ lục. Dùng lại thư mục thử cho các lệnh bên dưới. Đọc các tệp `requests` và `manifest.json` để biết mã nguồn cụ thể. Với hồ sơ thay đổi, tạo mã nguồn riêng, chạy lại các bước liên quan và đổi mã đầu vào theo kết quả mới. Không gán nguồn mẫu cho hồ sơ thực.

Mỗi lệnh kiểm theo nghề cấp mã báo cáo và mã tệp kết quả. [Xem cách xuất JSON, CSV và Excel](workbench.md). Tên tệp, biểu mẫu của đơn vị và tình huống mở rộng trong từng mục là gợi ý bàn giao. [Bộ nghiệm thu](professional-acceptance.md) ghi đúng dữ liệu và những phép kiểm đã chạy.

```powershell
$py = '.\.venv\Scripts\python.exe'
& $py -B -m examples.workbench.prepare
$hub = @('--root','.qa/roles-demo','--project','demo-roles','--mode','read_only')
```

Các tệp đối số được tạo từ [dữ liệu thử](workbench.md). Mở `manifest.json` để xem lệnh và mã nguồn có trong bản đang dùng. Các tên đầu ra dưới đây là gợi ý khi xuất bản nháp.

<a id="r21"></a>

## 21. Kỹ sư khảo sát trắc địa phục vụ thiết kế

[Skill hiện có](../skills/vn-survey-engineer/SKILL.md) · Skill nghiệp vụ `survey-control-review`.

“Hãy kiểm bốn điểm độc lập trước khi giao nền địa hình.” Nhận sổ đo, bảng điểm kiểm tra, báo cáo bình sai và bản nền. Khóa `survey_id`, `point_id`, phiên bản, thứ tự trục, hệ tọa độ, hệ cao độ và đơn vị m.

1. Đối chiếu mã điểm và phép chuyển hệ đã xác nhận. Chọn điểm kiểm tra ngoài tập xác lập phép chuyển. `cad_audit` hiện có rà lớp bản DXF theo `drawing_id`, `standard_id`. Tính phần dư từ các điểm đối chứng.
2. `& $py -B -m servers.local @hub call survey_point_compare '@.qa/roles-demo/requests/vn-survey-engineer.json'` với `observed_id`, `control_id`, `transform_id`, `tolerance_id` và `mode: "control"`. [Mục 22](roles-field-plan.md#r22) dùng cùng bốn ID và `mode: "as_built"`. Tệp dung sai ghi nguồn, phiên bản, đại lượng so, đơn vị, ngưỡng và cách xử lý trường hợp đúng ngưỡng. Trả `survey-point-review.csv` gồm điểm, ΔX/ΔY/ΔZ có dấu, trạng thái, nguồn và người xử lý.

Ca P01–P04 khớp X/Y, có Z đối chứng 30,000 m và Z đo lần lượt 30,000/30,005/29,990/30,012 m. Nguồn giả định `DEMO-TOL-R1` dùng |ΔZ| ≤ 10 mm, với ΔZ bằng số đo trừ đối chứng. P01–P03 đạt, P04 chờ chủ nhiệm khảo sát. Nếu đảo trục, dừng ghép dữ liệu đợt đo. Nếu trùng mã, giữ cả hai dòng. Cảnh quan và điều phối BIM nhận nền đã kiểm.

**Giao nền sau một đợt đo bổ sung.** Đối chiếu CSV điểm đo xuất từ Civil 3D với lớp ranh đo và lớp đường gãy địa hình trong QGIS, đánh dấu chỗ ranh phủ thiếu hoặc đường gãy chưa nối. Giữ chờ vùng thiếu mã địa vật hoặc không rõ hệ quy chiếu, rồi giao bản đồ vùng đủ dữ liệu kèm danh sách điểm cần đo lại cho chủ nhiệm khảo sát và nhóm san nền.

<!-- AUDIT26-21 -->
<a id="audit-21"></a>
### R21 · Kỹ sư khảo sát trắc địa · Kiểm khép tuyến thủy chuẩn từ sổ đo

<!-- completed-R21 -->
**Đã có trong v0.33.0** · [Mẫu và hợp đồng](survey-epochs.md) · [Cách xem bốn ca](assignments.md). Dùng `survey_point_compare` với hồ sơ `review-r21-v1`. Các mô tả ở mốc v0.26.0 phía dưới được giữ để đối chiếu.

```powershell
& $py -B -X utf8 -m examples.workbench.assignments --role R21 --output .qa/R21-kiem
```


[Quy trình và mẫu](#r21) · [Cách đọc danh mục và chạy lệnh](../ROADMAP.md#role-commands) · [Kế hoạch 0.33.0](history/implementation-027-035.md#v0-33)

| Đã có ở v0.26.0 | Ngoài [phần dùng chung](../ROADMAP.md#role-commands) |
|---|---|
| Skill theo nghề và nghiệp vụ | [`vn-survey-engineer`](../skills/vn-survey-engineer/SKILL.md) · [`survey-control-review`](../skills/survey-control-review/SKILL.md) · [`live-autocad`](../skills/live-autocad/SKILL.md) |
| Tool trong [hồ sơ nghề](../skills/vn-survey-engineer/skill.json) | Đọc · `cad_audit`, `survey_point_compare`<br>Lập và duyệt · `revit_propose_links` |
| Gợi ý bổ sung | Cần kết nối · `cad_read`, `native_status` |
| Chạy bài chính | `& $py -B -m examples.workbench.trial --role vn-survey-engineer` |
| Lệnh Hub ← tên tệp đối số | `survey_point_compare` ← `vn-survey-engineer` · `revit_propose_links` ← `link-preview` |

<!-- ROUTE-TRIAL -->
- **Câu khác cho việc đã có** · “So bốn điểm khống chế với kết quả đo trước khi bàn giao nền khảo sát.” → chọn `survey_point_compare`.
- **Câu giao việc bổ sung** · “Kiểm sai số khép tuyến thủy chuẩn qua từng trạm theo sổ mia.” → chọn `survey_point_compare` với `source_id` của hồ sơ `review-r21-v1`.
<!-- /ROUTE-TRIAL -->

Đã so từng điểm với mốc và bộ chuyển hệ. Cần lần ngược từ chênh cao cuối tuyến đến từng trạm đo thay vì chỉ thấy tọa độ cuối.

Đã kiểm trên dữ liệu mẫu với [`survey-control-review`](../skills/survey-control-review/SKILL.md) và `survey_point_compare`. [Đối chứng ngoại tuyến và điều kiện thử tại đơn vị](acceptance-35.md).

- **Đầu vào và cách làm** · Thêm cách kiểm tuyến từ mốc đầu, mốc cuối, sổ ghi số đọc mia sau và mia trước, mã trạm, thứ tự điểm, ngày đo và dung sai được cấp. Giữ cao độ m, sai số khép mm. Kiểm liên tục và lặp trạm trước khi cộng.
- **Tình huống cần đối chiếu** · Chênh cao đo +1,006 m, chênh mốc +1,000 m. Sai số +6 mm vượt ngưỡng mẫu 4 mm, tuyến khác +3 mm vẫn đủ căn cứ. Thiếu một trạm thì không tính sai số cuối tuyến đó.
- **Bàn giao** · Giao sổ tính khép, vị trí đứt chuỗi và tuyến cần rà cho chủ nhiệm khảo sát, nhóm san nền và BIM. Không tự phân bổ sai số vào mốc.
- **Thử tại đơn vị** · Dùng bản xuất sổ đo, bảng mốc và báo cáo tính khép của đơn vị khảo sát. Tính tay một tuyến độc lập. Giữ điểm kiểm tra ngoài nhóm điểm dùng để xác lập phép chuyển hệ.
<!-- /AUDIT26 -->

<a id="r23"></a>

## 23. Kỹ sư địa kỹ thuật và địa chất công trình

[Skill hiện có](../skills/vn-geotechnical-engineer/SKILL.md) · Skill nghiệp vụ `geotech-sample-trace`.

“Hãy đối chiếu độ ẩm của các mẫu sau khi phòng thí nghiệm phát hành phiếu thay thế.” Nhận nhật ký khoan, sổ mẫu, phiếu thử cũ/mới và danh mục bảng chỉ tiêu. Khóa hố, mẫu, khoảng sâu m, chỉ tiêu, phương pháp, đơn vị và phiên bản phiếu.

1. Kiểm mã mẫu và khoảng sâu theo nhật ký. `docs_build_register` hiện có đọc `manifest_id`, `template_id`. Xuất JSON theo `register_id` để khoanh các tờ liên quan, rồi nối từng mẫu với phiếu thử.
2. Đối chiếu bản thay thế theo cùng phương pháp và đơn vị. `& $py -B -m servers.local @hub call geo_sample_trace '@.qa/roles-demo/requests/vn-geotechnical-engineer.json'` với `boreholes_id`, `samples_id`, `lab_reports_id`, `usage_id`. Giao `sample-trace.csv` gồm hố, khoảng sâu, mẫu, phiếu cũ/mới, giá trị, đơn vị, bảng bị ảnh hưởng và trạng thái.

Ca HK-01 có M01–M04 ở các khoảng sâu 1–2, 2–3, 3–4 và 4–5 m. Độ ẩm gốc lần lượt 16/18/20/22%. Phiếu thay thế chỉ đổi M02 lên 19,5%, bảng B01 và B03 còn dùng 18%. Phải truy đủ hai bảng. Nếu khác phương pháp, giữ hai kết quả riêng. Nếu sai khoảng sâu, cô lập mẫu. Phòng thí nghiệm xác minh phiếu, chủ trì địa kỹ thuật kiểm trước khi giao nhóm móng.

**Soạn bảng quan trắc mực nước.** Đọc phiếu quan trắc PDF và bảng Excel theo mã hố, ngày giờ, độ sâu đến mặt nước và cao độ điểm đo, rồi ghi rõ những lần có thể so sánh cùng mốc. Giữ chờ khi thiếu ngày đo hoặc không rõ độ sâu tính từ miệng hố hay đầu ống, giao bảng quan trắc kèm nguồn cho chủ trì địa kỹ thuật trước khi nhóm móng sử dụng.

<!-- AUDIT26-23 -->
<a id="audit-23"></a>
### R23 · Kỹ sư địa kỹ thuật · Đối chiếu chuỗi quan trắc nước theo hố

<!-- completed-R23 -->
**Đã có trong v0.33.0** · [Mẫu và hợp đồng](ground-references.md) · [Cách xem bốn ca](assignments.md). Dùng `geo_water_level_review` với hồ sơ `review-r23-v1`. Các mô tả ở mốc v0.26.0 phía dưới được giữ để đối chiếu.

```powershell
& $py -B -X utf8 -m examples.workbench.assignments --role R23 --output .qa/R23-kiem
& $py -B -m servers.local @hub call geo_water_level_review '@.qa/roles-demo/requests/more-r23.json'
```


[Quy trình và mẫu](#r23) · [Cách đọc danh mục và chạy lệnh](../ROADMAP.md#role-commands) · [Kế hoạch 0.33.0](history/implementation-027-035.md#v0-33)

| Đã có ở v0.26.0 | Ngoài [phần dùng chung](../ROADMAP.md#role-commands) |
|---|---|
| Skill theo nghề và nghiệp vụ | [`vn-geotechnical-engineer`](../skills/vn-geotechnical-engineer/SKILL.md) · [`geotech-sample-trace`](../skills/geotech-sample-trace/SKILL.md) |
| Tool trong [hồ sơ nghề](../skills/vn-geotechnical-engineer/skill.json) | Đọc · `design_check_rules`, `docs_build_register`, `geo_sample_trace` |
| Chạy bài chính | `& $py -B -m examples.workbench.trial --role vn-geotechnical-engineer` |
| Lệnh Hub ← tên tệp đối số | `geo_sample_trace` ← `vn-geotechnical-engineer` |

<!-- ROUTE-TRIAL -->
- **Câu khác cho việc đã có** · “Tìm mẫu trùng giữa các hố khoan và kiểm phiếu thí nghiệm đi kèm.” → chọn `geo_sample_trace`.
- **Câu giao việc bổ sung** · “Ghép mực nước đo theo ngày với cao độ đầu ống tại từng hố và so bảng bên móng.” → chọn `geo_water_level_review` với `source_id` của hồ sơ `review-r23-v1`.
<!-- /ROUTE-TRIAL -->

Đã truy mẫu từ hố khoan, khoảng sâu đến phiếu thí nghiệm và bảng nhận. Chưa ghép cao độ đầu ống với chuỗi số đọc nước cùng hệ cao độ.

Đã kiểm trên dữ liệu mẫu với [`geotech-water-observations`](../skills/geotech-water-observations/SKILL.md) và `geo_water_level_review`. [Đối chứng ngoại tuyến và điều kiện thử tại đơn vị](acceptance-35.md).

- **Đầu vào và cách làm** · Nhận mã hố và ống, cao độ điểm đọc, độ sâu đo xuống, thời điểm, đơn vị, hệ cao độ và bản thông số mà nhóm móng đang dùng. Tách khi thay đầu ống hoặc chưa có liên hệ giữa hai mốc.
- **Tình huống cần đối chiếu** · Cao độ đầu ống +100,200 m trừ độ sâu 1,400 m được +98,800 m. So bản nhận +98,400 m, chênh +0,400 m. Dòng thiếu mốc phải chờ. Hai lần đọc cùng ngày khác giờ phải giữ riêng.
- **Bàn giao** · Giao đồ thị theo hố, bảng chênh và danh sách bản tính đang dùng số cũ cho chủ trì địa kỹ thuật và nhóm móng. Không tự chọn mực nước thiết kế.
- **Thử tại đơn vị** · Lấy nhật ký quan trắc, sơ đồ hố và bảng cao độ đầu ống trước và sau một đợt thay mốc. Chủ trì địa kỹ thuật tính độc lập một chuỗi quan trắc và đánh dấu khoảng không so được.
<!-- /AUDIT26 -->

<a id="r24"></a>

## 24. Kiến trúc sư

[Skill hiện có](../skills/vn-architect/SKILL.md) · Skill nghiệp vụ `room-finish-review`.

“Hãy rà công năng và diện tích phòng tầng 2 sau khi cập nhật nhiệm vụ thiết kế.” Nhận nhiệm vụ, mặt bằng, bảng phòng hai lần phát hành và phiếu thay đổi. Khóa tầng, mã phòng, phiên bản, mã phiếu và cách đo m².

1. Nối nhiệm vụ thiết kế, mặt bằng và bảng phòng theo tầng và mã phòng. Tách thay đổi công năng khỏi chênh diện tích. `docs_preflight` hiện có rà thông tin tờ theo `manifest_id`, `checklist_id`.
2. Tính chênh theo cùng cách đo, gắn tờ cần cập nhật. `& $py -B -m servers.local @hub call design_room_reconcile '@.qa/roles-demo/requests/vn-architect.json'` với `brief_id`, `plans_id`, `room_schedule_id`, `changes_id`. Giao `room-reconcile.csv` gồm tầng, phòng, công năng cũ/mới, diện tích yêu cầu/đo, chênh, tờ, phiếu và người xử lý.

Ca P201–P206 có diện tích gốc 12/20/16/18/10/14 m². Bản mới đổi P201 từ kho thành phòng in theo phiếu PC01, P202 thành 23 m², bốn phòng sau giữ nguyên. Báo đúng hai thay đổi. Nếu phiếu chưa xác nhận, giữ chờ công năng. Nếu lệch cách đo thông thủy/phủ bì, giữ nguồn và để trống chênh. Chủ trì kiến trúc kiểm, chuyển danh mục đã xác nhận cho nội thất và cơ điện.

**Rà thay đổi cửa trước khi phát hành mặt bằng.** Đối chiếu bảng thống kê cửa xuất từ Revit với mặt bằng và mặt đứng PDF, tra mã cửa, mã phòng, chiều mở và mã chi tiết theo cùng lần phát hành. Cửa đổi mã nhưng thiếu bảng nối mã hoặc phiếu thay đổi thì giữ chờ, giao danh sách tờ và dòng thống kê cần cập nhật cho chủ trì kiến trúc.

**So phương án mặt bằng.** Rà yêu cầu công năng, diện tích và điều kiện bắt buộc. Loại phương án vi phạm trước khi chấm theo trọng số. Mở báo cáo để xem điểm bằng nhau và phần thiếu dữ liệu trước khi chuyển chủ trì.

```powershell
& $py -B -m servers.local @hub call design_rank_layouts '@.qa/roles-demo/requests/layout-options.json'
```

<!-- AUDIT26-24 -->
<a id="audit-24"></a>
### R24 · Kiến trúc sư · Đồng bộ cửa giữa mặt bằng, mặt đứng và bảng thống kê

<!-- completed-R24 -->
**Đã có trong v0.33.0** · [Mẫu và hợp đồng](room-openings.md) · [Cách xem bốn ca](assignments.md). Dùng `design_door_reconcile` với hồ sơ `review-r24-v1`. Các mô tả ở mốc v0.26.0 phía dưới được giữ để đối chiếu.

```powershell
& $py -B -X utf8 -m examples.workbench.assignments --role R24 --output .qa/R24-kiem
& $py -B -m servers.local @hub call design_door_reconcile '@.qa/roles-demo/requests/more-r24.json'
```


[Quy trình và mẫu](#r24) · [Cách đọc danh mục và chạy lệnh](../ROADMAP.md#role-commands) · [Kế hoạch 0.33.0](history/implementation-027-035.md#v0-33)

| Đã có ở v0.26.0 | Ngoài [phần dùng chung](../ROADMAP.md#role-commands) |
|---|---|
| Skill theo nghề và nghiệp vụ | [`vn-architect`](../skills/vn-architect/SKILL.md) · [`room-finish-review`](../skills/room-finish-review/SKILL.md) · [`cad-shopdrawing`](../skills/cad-shopdrawing/SKILL.md) · [`revit-model-package`](../skills/revit-model-package/SKILL.md) · [`live-autocad`](../skills/live-autocad/SKILL.md) · [`live-navisworks`](../skills/live-navisworks/SKILL.md) · [`live-revit`](../skills/live-revit/SKILL.md) |
| Tool trong [hồ sơ nghề](../skills/vn-architect/skill.json) | Đọc · `cad_audit`, `design_check_rules`, `design_rank_layouts`, `design_room_reconcile`, `docs_preflight`<br>Cần kết nối · `revit_query` |
| Gợi ý bổ sung | Đọc · `cad_shopdrawing`, `revit_model_package`<br>Cần kết nối · `cad_read`, `native_status`, `navis_read`, `revit_read` |
| Chạy bài chính | `& $py -B -m examples.workbench.trial --role vn-architect` |
| Lệnh Hub ← tên tệp đối số | `design_room_reconcile` ← `vn-architect` · `design_rank_layouts` ← `layout-options` |

<!-- ROUTE-TRIAL -->
- **Câu khác cho việc đã có** · “Sau khi chia phòng P301, kiểm bảng diện tích xem còn tính phòng cũ không.” → chọn `design_room_reconcile`.
- **Câu giao việc bổ sung** · “So chiều mở và kích thước cửa giữa bảng thống kê, mặt đứng và mặt bằng.” → chọn `design_door_reconcile` với `source_id` của hồ sơ `review-r24-v1`.
<!-- /ROUTE-TRIAL -->

Đã so diện tích khi tách phòng và sàng lọc phương án. Cần kiểm lại cửa theo từng ô mở khi phòng đổi mã, đổi chiều mở hoặc thay quy cách.

Đã kiểm trên dữ liệu mẫu với [`door-schedule-review`](../skills/door-schedule-review/SKILL.md) và `design_door_reconcile`. [Đối chứng ngoại tuyến và điều kiện thử tại đơn vị](acceptance-35.md).

- **Đầu vào và cách làm** · Nhận danh mục cửa, trích mặt bằng, mặt đứng, bảng nối mã phòng, quy ước hướng nhìn, tầng, số tờ, lần sửa, loại kích thước và mm. So cùng loại kích thước, không trộn kích thước thông thủy với ô chờ.
- **Tình huống cần đối chiếu** · Ba cửa, một cửa đổi chiều chưa đồng bộ, một cửa ghi 850 thay cho 900 mm, một cửa khớp. Báo riêng hai cửa, chênh kích thước −50 mm. Thiếu hướng nhìn thì chưa kết luận cửa mở ngược.
- **Bàn giao** · Giao bảng sai khác và danh mục tờ, phòng phải rà cho chủ trì kiến trúc, nội thất, cơ điện và nhóm triển khai.
- **Thử tại đơn vị** · Chọn bộ bảng thống kê cửa, mặt bằng và mặt đứng từ hai lần xuất Revit hoặc CAD đã được cấp. Người kiểm đánh dấu các cửa đổi chiều trên PDF và so lại sau khi phòng đổi số.
<!-- /AUDIT26 -->

<a id="r25"></a>

## 25. Nhà thiết kế nội thất

[Skill hiện có](../skills/vn-interior-designer/SKILL.md) · Skill nghiệp vụ `room-finish-review`.

“Hãy rà vật liệu trần trước khi chuyển danh mục sang mua sắm.” Nhận mặt bằng trần, chi tiết, bảng vật liệu, phiếu duyệt mẫu và dữ liệu đo. Khóa phòng–bề mặt–hạng mục, mã vật liệu/mẫu, phiên bản, chiều dày mm và diện tích m².

1. Khớp vùng trần với tờ chi tiết và phiếu duyệt mẫu. `qto_extract` hiện có lọc bảng đã đo theo `snapshot_id`, `measurement_id`, `scope_id`. Xuất `takeoff_id` dưới dạng JSON để lấy các dòng đã kiểm đơn vị.
2. Tách vùng đủ căn cứ khỏi vùng cần xác nhận, giữ từng mẫu và phiên bản. `& $py -B -m servers.local @hub call design_finish_reconcile '@.qa/roles-demo/requests/vn-interior-designer.json'` với `finishes_id`, `drawings_id`, `approvals_id`, `measurements_id`. Giao `ceiling-finish-review.csv` gồm phòng, vùng trần, mã theo tờ/bảng/phiếu, chiều dày, diện tích, nguồn và tình trạng.

Ca T01 đo 70 m², phiếu còn hiệu lực. T02 đo 18 m², phiếu hết hiệu lực. T03 có 12 m² theo bảng kế hoạch, số đo để trống. Chỉ 70 m² đủ hồ sơ trình. Nếu phiếu hết hiệu lực, yêu cầu xác nhận mẫu. Nếu thiếu số đo, giữ chờ đo lại. Chủ trì nội thất kiểm, cơ điện xác nhận vùng có thiết bị, mua sắm nhận phần đã duyệt.

**Đối chiếu đồ đóng trước khi giao xưởng.** So bản triển khai vách xuất PDF từ AutoCAD với bảng kích thước hiện trạng và danh mục đồ Excel theo mã phòng, mã tủ, bề rộng ô chờ và vị trí ổ cắm. Khi thiếu số đo hiện trạng hoặc xác nhận đầu chờ điện, giữ chờ riêng tủ bị ảnh hưởng và giao phiếu sai khác cho chủ trì nội thất trước khi đơn vị chế tạo nhận kích thước.

<!-- AUDIT26-25 -->
<a id="audit-25"></a>
### R25 · Thiết kế nội thất · Kiểm kích thước đồ đóng theo ô chờ thực đo

<!-- completed-R25 -->
**Đã có trong v0.33.0** · [Mẫu và hợp đồng](room-openings.md) · [Cách xem bốn ca](assignments.md). Dùng `design_finish_reconcile` với hồ sơ `review-r25-v1`. Các mô tả ở mốc v0.26.0 phía dưới được giữ để đối chiếu.

```powershell
& $py -B -X utf8 -m examples.workbench.assignments --role R25 --output .qa/R25-kiem
```


[Quy trình và mẫu](#r25) · [Cách đọc danh mục và chạy lệnh](../ROADMAP.md#role-commands) · [Kế hoạch 0.33.0](history/implementation-027-035.md#v0-33)

| Đã có ở v0.26.0 | Ngoài [phần dùng chung](../ROADMAP.md#role-commands) |
|---|---|
| Skill theo nghề và nghiệp vụ | [`vn-interior-designer`](../skills/vn-interior-designer/SKILL.md) · [`room-finish-review`](../skills/room-finish-review/SKILL.md) · [`cad-shopdrawing`](../skills/cad-shopdrawing/SKILL.md) · [`live-autocad`](../skills/live-autocad/SKILL.md) · [`live-navisworks`](../skills/live-navisworks/SKILL.md) · [`live-revit`](../skills/live-revit/SKILL.md) |
| Tool trong [hồ sơ nghề](../skills/vn-interior-designer/skill.json) | Đọc · `cad_audit`, `design_finish_reconcile`, `docs_preflight`, `qto_extract`<br>Cần kết nối · `docs_propose_sheets` |
| Gợi ý bổ sung | Đọc · `cad_shopdrawing`<br>Cần kết nối · `cad_read`, `native_status`, `navis_read`, `revit_read` |
| Chạy bài chính | `& $py -B -m examples.workbench.trial --role vn-interior-designer` |
| Lệnh Hub ← tên tệp đối số | `design_finish_reconcile` ← `vn-interior-designer` |

<!-- ROUTE-TRIAL -->
- **Câu khác cho việc đã có** · “Đối chiếu vật liệu hoàn thiện trần và vách trên bản vẽ với phiếu duyệt.” → chọn `design_finish_reconcile`.
- **Câu giao việc bổ sung** · “Tủ T01 có vừa ô chờ thực đo nếu tính cả khe hai bên theo phiếu không?” → chọn `design_finish_reconcile` với `source_id` của hồ sơ `review-r25-v1`.
<!-- /ROUTE-TRIAL -->

Đã so vật liệu, chiều dày, diện tích và số lượng. Bước so hình học tủ với ô chờ trong kế hoạch cũ còn phải làm thủ công.

Đã kiểm trên dữ liệu mẫu với [`room-finish-review`](../skills/room-finish-review/SKILL.md) và `design_finish_reconcile`. [Đối chứng ngoại tuyến và điều kiện thử tại đơn vị](acceptance-35.md).

- **Đầu vào và cách làm** · Nhận bản triển khai tủ, kích thước lọt lòng đã đo ở nhiều cao độ, lớp hoàn thiện, khe theo phiếu, đầu chờ điện và lần sửa. Giữ vị trí từng số đo và thống nhất mm. Không trừ lớp hoàn thiện hai lần.
- **Tình huống cần đối chiếu** · Ô hẹp nhất 1.192 mm. Tủ 1.200 mm và hai khe 3 mm theo phiếu cần 1.206 mm, thiếu 14 mm. Thiếu số đo trên thì giữ riêng ô đó. Tủ khác đủ số đo vẫn đối chiếu được.
- **Bàn giao** · Giao bảng theo mã đồ, điểm đo khống chế và đầu chờ xung đột cho chủ trì nội thất và cơ điện trước khi chuyển xưởng xem xét.
- **Thử tại đơn vị** · Dùng bản triển khai của xưởng, phiếu đo hoàn thiện và bản phối hợp điện của một cụm tủ. Người đo kiểm cho biết vị trí hẹp nhất và chỗ đầu chờ ảnh hưởng, độc lập với bản tính của xưởng.
<!-- /AUDIT26 -->

<a id="r26"></a>

## 26. Kiến trúc sư cảnh quan

[Skill hiện có](../skills/vn-landscape-architect/SKILL.md) · Skill nghiệp vụ `landscape-interface-review`.

“Hãy đối chiếu cao độ bốn điểm tiếp giáp sân lát, cửa và hạ tầng.” Nhận nền khảo sát, mặt bằng san nền, chi tiết đã thống nhất và danh mục điểm. Khóa điểm, khu, hệ cao độ, mốc, phiên bản và đơn vị m.

1. Nối các nguồn cùng hệ quy chiếu theo mã điểm, vị trí và tờ. `cad_audit` hiện có rà lớp DXF theo `drawing_id`, `standard_id`. Lấy cao độ từ bảng điểm và mặt cắt.
2. So cao độ cửa, mép lát và điểm thu với trị số trong chi tiết đã xác nhận. `& $py -B -m servers.local @hub call landscape_interface_review '@.qa/roles-demo/requests/vn-landscape-architect.json'` với `survey_id`, `grading_id`, `details_id`, `tolerance_id`. Giao `landscape-interfaces.csv` gồm khu, mã điểm, cao độ hai nguồn, chênh mm, phiên bản, tờ và bộ môn nhận.

Ca C01–C04 có cao độ chi tiết 5,000/5,100/5,200/5,300 m và cao độ san nền 5,000/5,105/5,212/5,320 m. Với ngưỡng mẫu |ΔZ| ≤ 15 mm, chỉ C04 vượt ngưỡng. Nếu khác mốc, giữ chờ cả nhóm. Nếu thiếu mặt cắt ở một cửa, giữ chờ cửa đó. Kiến trúc và hạ tầng xác nhận trước khi cảnh quan cập nhật.

**Rà cây giữ lại sát hành lang hạ tầng.** Chồng lớp danh mục cây hiện trạng trong QGIS với ranh công tác và tuyến ngầm trích từ AutoCAD, rồi nối mã cây với ảnh khảo sát để đánh dấu khu vực cần xem lại. Nếu thiếu tọa độ cây hoặc chỉ có tuyến ngầm dự kiến, để vị trí ở trạng thái chờ và giao bản đồ đánh dấu cùng bảng mã cây cho chủ trì cảnh quan và kỹ sư hạ tầng.

<!-- AUDIT26-26 -->
<a id="audit-26"></a>
### R26 · Kiến trúc sư cảnh quan · Đối chiếu vùng bảo vệ cây và tuyến ngầm

<!-- completed-R26 -->
**Đã có trong v0.33.0** · [Mẫu và hợp đồng](ground-references.md) · [Cách xem bốn ca](assignments.md). Dùng `landscape_interface_review` với hồ sơ `review-r26-v1`. Các mô tả ở mốc v0.26.0 phía dưới được giữ để đối chiếu.

```powershell
& $py -B -X utf8 -m examples.workbench.assignments --role R26 --output .qa/R26-kiem
```


[Quy trình và mẫu](#r26) · [Cách đọc danh mục và chạy lệnh](../ROADMAP.md#role-commands) · [Kế hoạch 0.33.0](history/implementation-027-035.md#v0-33)

| Đã có ở v0.26.0 | Ngoài [phần dùng chung](../ROADMAP.md#role-commands) |
|---|---|
| Skill theo nghề và nghiệp vụ | [`vn-landscape-architect`](../skills/vn-landscape-architect/SKILL.md) · [`landscape-interface-review`](../skills/landscape-interface-review/SKILL.md) · [`live-autocad`](../skills/live-autocad/SKILL.md) · [`live-navisworks`](../skills/live-navisworks/SKILL.md) · [`live-revit`](../skills/live-revit/SKILL.md) |
| Tool trong [hồ sơ nghề](../skills/vn-landscape-architect/skill.json) | Đọc · `cad_audit`, `docs_preflight`, `landscape_interface_review`, `qto_extract`<br>Lập và duyệt · `cad_propose_entities` |
| Gợi ý bổ sung | Cần kết nối · `cad_read`, `native_status`, `navis_read`, `revit_read` |
| Chạy bài chính | `& $py -B -m examples.workbench.trial --role vn-landscape-architect` |
| Lệnh Hub ← tên tệp đối số | `landscape_interface_review` ← `vn-landscape-architect` |

<!-- ROUTE-TRIAL -->
- **Câu khác cho việc đã có** · “Đối chiếu vị trí hố trồng cây với mặt bằng hạ tầng, hố nào còn vướng?” → chọn `landscape_interface_review`.
- **Câu giao việc bổ sung** · “Kiểm khoảng cách từ cây T07 tới đoạn tuyến ngầm đã đo.” → chọn `landscape_interface_review` với `source_id` của hồ sơ `review-r26-v1`.
<!-- /ROUTE-TRIAL -->

Đã rà 16 hố cây theo điểm và điều kiện đã khai. Chưa tự tính khoảng cách từ cây hiện trạng tới đoạn tuyến ngầm có số đo xác nhận.

Đã kiểm trên dữ liệu mẫu với [`landscape-interface-review`](../skills/landscape-interface-review/SKILL.md) và `landscape_interface_review`. [Đối chứng ngoại tuyến và điều kiện thử tại đơn vị](acceptance-35.md).

- **Đầu vào và cách làm** · Nhận mã cây, tâm hoặc ranh bảo vệ, đường gấp khúc tuyến, lần đo, hệ tọa độ, đơn vị và cách đo khoảng cách trong hồ sơ. Tách tuyến dự kiến, chưa đo và đã xác nhận. Kiểm cả hình chiếu lên đoạn lẫn đầu mút.
- **Tình huống cần đối chiếu** · Với quy tắc mẫu đo ngang từ tâm 1,00 m, T07 cách tuyến 0,85 m thì thiếu 0,15 m. T08 cách 1,20 m đủ số đo. Tuyến chưa xác minh hoặc khác hệ tọa độ không được dùng để kết luận.
- **Bàn giao** · Giao bảng cây và đoạn tuyến gần nhất, điểm cần khảo sát lại cho chủ trì cảnh quan và hạ tầng. Không tự dời cây hoặc tuyến.
- **Thử tại đơn vị** · Lấy bản trích tuyến đã đo và danh sách cây cùng hệ tọa độ, đơn vị và lần cập nhật. Kỹ sư hạ tầng đối chiếu bằng Civil 3D hoặc QGIS trên bản sao, gồm một trường hợp điểm gần nhất nằm ở đầu đoạn.
<!-- /AUDIT26 -->

<a id="r27"></a>

## 27. Kỹ sư kết cấu

[Skill hiện có](../skills/vn-structural-engineer/SKILL.md) · Skill nghiệp vụ `structural-revision-review` · [Phạm vi CSI](roles-specialist-plan.md#csi).

“Hãy đối chiếu bảng phản lực cột đã xuất và bảng dữ liệu chuyển nhóm móng.” Nhận bản xuất từ CSI ETABS hoặc SAP2000, mặt bằng kết cấu và bảng chuyển nhóm dùng SAFE nếu có. Khóa ứng dụng/build, phiên bản, bảng gốc, nút/cấu kiện, tầng/trục, tổ hợp, hệ trục và đơn vị kN.

1. Kiểm ánh xạ mã và quy ước dấu. `inspect_asset` hiện có đọc phiên bản và mã băm tệp theo `asset_id`. So từng tổ hợp và thành phần phản lực.
2. `& $py -B -m servers.local @hub call structural_revision_reconcile '@.qa/roles-demo/requests/vn-structural-engineer.json'` với `analysis_export_id`, `receiving_table_id`, `member_map_id`, `comparison_id`. Giao `reaction-transfer-review.csv` gồm cấu kiện, tổ hợp, thành phần, hai giá trị, đơn vị, chênh, nguồn và trạng thái.

Ca C01–C04 có phản lực Fz tổ hợp U01 cùng quy ước dấu. Bảng nguồn ghi 300/350/400/435 kN, bảng nhận ghi 300/350/400/450 kN. Chênh nhận trừ nguồn chỉ ở C04, +15 kN. Nếu thiếu quy ước dấu, dừng so thành phần. Nếu chưa ánh xạ tổ hợp, giữ chờ dòng đó. Kỹ sư tính toán và nhóm móng đối chiếu trước khi dùng số liệu.

**Rà dữ liệu tải thiết bị mái sau khi đổi máy.** So bảng tải gán xuất từ ETABS hoặc SAP2000 với bảng thiết bị Excel và mặt bằng PDF, ghép mã thiết bị, vị trí đỡ, trường hợp tải, đơn vị và lần sửa. Nếu bảng máy thiếu khối lượng ở trạng thái vận hành hoặc chưa xác nhận vị trí đỡ, giữ chờ dòng tương ứng và giao bảng đối chiếu cho kỹ sư tính toán cùng chủ trì cơ điện.

<!-- AUDIT26-27 -->
<a id="audit-27"></a>
### R27 · Kỹ sư kết cấu · Truy tải thiết bị từ hồ sơ cơ điện tới bảng gán tải CSI

<!-- completed-R27 -->
**Đã có trong v0.30.0** · [Mẫu và hợp đồng](equipment-loads.md) · [Cách xem bốn ca](assignments.md). Dùng `csi_model_audit` với hồ sơ `review-r27-v1`. Các mô tả ở mốc v0.26.0 phía dưới được giữ để đối chiếu.

```powershell
& $py -B -X utf8 -m examples.workbench.assignments --role R27 --output .qa/R27-kiem
```


[Quy trình và mẫu](#r27) · [Cách đọc danh mục và chạy lệnh](../ROADMAP.md#role-commands) · [Kế hoạch 0.30.0](history/implementation-027-035.md#v0-30)

| Đã có ở v0.26.0 | Ngoài [phần dùng chung](../ROADMAP.md#role-commands) |
|---|---|
| Skill theo nghề và nghiệp vụ | [`vn-structural-engineer`](../skills/vn-structural-engineer/SKILL.md) · [`structural-revision-review`](../skills/structural-revision-review/SKILL.md) · [`cad-shopdrawing`](../skills/cad-shopdrawing/SKILL.md) · [`concrete-review`](../skills/concrete-review/SKILL.md) · [`csi-analysis-review`](../skills/csi-analysis-review/SKILL.md) · [`rebar-bbs`](../skills/rebar-bbs/SKILL.md) · [`revit-model-package`](../skills/revit-model-package/SKILL.md) · [`live-autocad`](../skills/live-autocad/SKILL.md) · [`live-navisworks`](../skills/live-navisworks/SKILL.md) · [`live-revit`](../skills/live-revit/SKILL.md) |
| Tool trong [hồ sơ nghề](../skills/vn-structural-engineer/skill.json) | Đọc · `csi_model_audit`, `csi_results_compare`, `csi_tables_import`, `design_check_rules`, `design_structural_options`, `qto_diff`, `structural_revision_reconcile`<br>Cần kết nối · `revit_query` |
| Gợi ý bổ sung | Đọc · `cad_shopdrawing`, `revit_bbs_review`, `revit_concrete_review`, `revit_model_package`<br>Cần kết nối · `cad_read`, `native_status`, `navis_read`, `revit_read` |
| Chạy bài chính | `& $py -B -m examples.workbench.trial --role vn-structural-engineer` |
| Lệnh Hub ← tên tệp đối số | `structural_revision_reconcile` ← `vn-structural-engineer` · `csi_model_audit` ← `csi-audit` · `csi_results_compare` ← `csi-compare` · `csi_tables_import` ← `csi-import` · `design_structural_options` ← `structural-options` |

<!-- ROUTE-TRIAL -->
- **Câu khác cho việc đã có** · “Kiểm tra chênh phản lực cột C04 giữa bản trích kết cấu và bảng bên móng.” → chọn `structural_revision_reconcile`.
- **Câu giao việc bổ sung** · “Kiểm tải gán trong ETABS theo sơ đồ gối máy và bảng thiết bị của cơ điện.” → chọn `csi_model_audit` với `source_id` của hồ sơ `review-r27-v1`.
<!-- /ROUTE-TRIAL -->

Đã nhập và so bảng CSI chuẩn hóa, giữ D3 chờ tính lại và truy C04 lệch 15 kN. Cần đối chiếu từng điểm đặt tải với bảng thiết bị do cơ điện giao. Xem [nhánh CSI](roles-specialist-plan.md#csi).

Đã kiểm trên dữ liệu mẫu với [`csi-analysis-review`](../skills/csi-analysis-review/SKILL.md) và `csi_model_audit`. [Đối chứng ngoại tuyến và điều kiện thử tại đơn vị](acceptance-35.md).

- **Đầu vào và cách làm** · Ghép mã máy, khối lượng hoặc lực theo trường đã khai, sơ đồ gối, hệ trục, quy ước dấu, trường hợp tải, kN và mã lần chạy. Tách bảng xuất theo sản phẩm và phiên bản. Tỷ lệ phân bổ phải do kỹ sư cung cấp.
- **Tình huống cần đối chiếu** · Phiếu mẫu 13,2 kN chia 60% và 40% cho 7,92 và 5,28 kN. Bảng gán K04 ghi 6 và 4 kN. Phiếu trừ bảng cho +1,92 và +1,28 kN. Gối không có ánh xạ, khác trục hay thiếu lần chạy phải chờ.
- **Bàn giao** · Giao ma trận thiết bị → gối → dòng tải và bảng thay đổi cho kỹ sư tính toán, chủ trì cơ điện và người kiểm độc lập. Không chạy phân tích hoặc kết luận sức chịu tải.
- **Thử tại đơn vị** · Xin hai lần xuất từ cùng phiên bản CSI và bảng kiểm tải độc lập của kỹ sư. Đối chiếu từng gối, tổng, dấu và hệ trục trên một trường hợp tải. Lập biên bản riêng cho mỗi sản phẩm đã thử.
<!-- /AUDIT26 -->

<a id="r28"></a>

## 28. Kỹ sư cơ điện công trình

[Skill hiện có](../skills/vn-mep-engineer/SKILL.md) · Skill nghiệp vụ `mep-connection-review`.

“Hãy đối chiếu lưu lượng bốn miệng gió giữa sơ đồ, bảng đầu cuối và dữ liệu trích từ mô hình.” Nhận ba nguồn cùng phạm vi. Khóa hệ thống, thiết bị, đầu cuối, chiều cấp/hồi, phiên bản và đơn vị L/s hoặc m³/h.

1. Nối ba nguồn theo mã hệ và đầu cuối. Xác nhận quy đổi đơn vị trên bản sao. `ifc_validate_ids` hiện có rà thuộc tính theo `model_id`, `ids_id`.
2. So lưu lượng từng miệng trước khi cộng theo hệ. `& $py -B -m servers.local @hub call mep_connection_reconcile '@.qa/roles-demo/requests/vn-mep-engineer.json'` với `schematic_id`, `schedule_id`, `model_extract_id`, `unit_rules_id`. Giao `air-terminal-review.csv` gồm hệ, đầu cuối, chiều gió, giá trị và đơn vị mỗi nguồn, chênh, tờ và người kiểm.

Ca gió cấp D01–D04 có sơ đồ 50/50/60/70 L/s, bảng đầu cuối 180/180/216/252 m³/h và bản trích 180/216/216/252 m³/h. Chênh bản trích trừ sơ đồ chỉ ở D02, +10 L/s. Nếu mã đầu cuối lặp mà thiếu mã hệ, yêu cầu làm rõ. Nếu nhầm cấp/hồi, giữ chờ. Chủ trì thông gió kiểm, chuyển vướng bố trí trần cho kiến trúc.

**Đối chiếu điểm cấp điện cho thiết bị.** Nối bảng thiết bị xuất từ Revit với danh mục mạch Excel và sơ đồ một sợi PDF, đọc mã thiết bị, tủ, số mạch và nguồn điện yêu cầu. Chưa có tài liệu nhà cung cấp hoặc chưa khớp mã tủ thì giữ chờ điểm đấu nối, giao danh mục sai khác cho chủ trì điện và bộ môn đặt thiết bị.

<!-- AUDIT26-28 -->
<a id="audit-28"></a>
### R28 · Kỹ sư cơ điện · Đối chiếu phiếu đo cân bằng gió với thiết kế

<!-- completed-R28 -->
**Đã có trong v0.30.0** · [Mẫu và hợp đồng](airflow-review.md) · [Cách xem bốn ca](assignments.md). Dùng `mep_airflow_reconcile` với hồ sơ `review-r28-v1`. Các mô tả ở mốc v0.26.0 phía dưới được giữ để đối chiếu.

```powershell
& $py -B -X utf8 -m examples.workbench.assignments --role R28 --output .qa/R28-kiem
& $py -B -m servers.local @hub call mep_airflow_reconcile '@.qa/roles-demo/requests/more-r28.json'
```


[Quy trình và mẫu](#r28) · [Cách đọc danh mục và chạy lệnh](../ROADMAP.md#role-commands) · [Kế hoạch 0.30.0](history/implementation-027-035.md#v0-30)

| Đã có ở v0.26.0 | Ngoài [phần dùng chung](../ROADMAP.md#role-commands) |
|---|---|
| Skill theo nghề và nghiệp vụ | [`vn-mep-engineer`](../skills/vn-mep-engineer/SKILL.md) · [`mep-connection-review`](../skills/mep-connection-review/SKILL.md) · [`clash-bcf-review`](../skills/clash-bcf-review/SKILL.md) · [`revit-model-package`](../skills/revit-model-package/SKILL.md) · [`live-autocad`](../skills/live-autocad/SKILL.md) · [`live-navisworks`](../skills/live-navisworks/SKILL.md) · [`live-revit`](../skills/live-revit/SKILL.md) |
| Tool trong [hồ sơ nghề](../skills/vn-mep-engineer/skill.json) | Đọc · `bim_detect_clashes`, `ifc_validate_ids`, `mep_connection_reconcile`<br>Cần kết nối · `revit_propose_elements`, `revit_query` |
| Gợi ý bổ sung | Đọc · `clash_bcf_review`, `revit_model_package`<br>Cần kết nối · `cad_read`, `native_status`, `navis_read`, `revit_read` |
| Chạy bài chính | `& $py -B -m examples.workbench.trial --role vn-mep-engineer` |
| Lệnh Hub ← tên tệp đối số | `mep_connection_reconcile` ← `vn-mep-engineer` |

<!-- ROUTE-TRIAL -->
- **Câu khác cho việc đã có** · “Rà đầu nối AHU-03 giữa mô hình, sơ đồ và bảng thiết bị.” → về bước nhận việc `onboarding_step`.
- **Câu giao việc bổ sung** · “So phiếu đo cân bằng gió với từng cửa theo chế độ vận hành.” → chọn `mep_airflow_reconcile` với `source_id` của hồ sơ `review-r28-v1`.
<!-- /ROUTE-TRIAL -->

Đã rà đầu nối, sơ đồ và bảng thông số, gồm điện và đường ống. Thiếu bước kiểm kết quả đo tại từng cửa gió theo đúng chế độ vận hành đã ghi.

Đã kiểm trên dữ liệu mẫu với [`mep-test-balance`](../skills/mep-test-balance/SKILL.md) và `mep_airflow_reconcile`. [Đối chứng ngoại tuyến và điều kiện thử tại đơn vị](acceptance-35.md).

- **Đầu vào và cách làm** · Nhận bảng thiết kế, mã hệ và đầu cuối, phiếu đo, chế độ, mã thiết bị đo, ngày, căn cứ dung sai và đơn vị L/s hoặc m³/h. Nối với kết quả `mep_connection_reconcile` cùng phiên bản.
- **Tình huống cần đối chiếu** · Hai điểm yêu cầu 100 L/s mỗi điểm, đo 94 và 106 L/s. Tổng 200 L/s khớp nhưng cả hai lệch 6 L/s so với ngưỡng mẫu ±5 L/s. Phiếu thiếu chế độ phải tách riêng, không lấy trung bình.
- **Bàn giao** · Giao bảng đo từng điểm, tổng từng nhánh và danh sách cần kiểm lại cho chủ trì thông gió và QA/QC cơ điện. Đây là rà phiếu, không điều chỉnh thiết bị.
- **Thử tại đơn vị** · Dùng bảng cửa gió và phiếu đo của hai chế độ khác nhau. Kỹ sư chạy thử đối chiếu thủ công một nhánh, xác nhận đơn vị, thời điểm và mã thiết bị đo trước khi so.
<!-- /AUDIT26 -->

<a id="r29"></a>

## 29. Kỹ thuật viên dựng hình BIM

[Skill hiện có](../skills/vn-bim-modeler/SKILL.md) · Skill nghiệp vụ `revit-change-reconcile`.

“Hãy so thay đổi sáu vị trí đèn giữa hai bản trích theo phiếu chỉnh sửa trần.” Nhận phiếu, danh sách đích, hai bản trích và danh mục Family/Type. Khóa `document_id`, cặp revision, ID phần tử và host, tầng, tọa độ mm cùng hệ trục.

1. Dùng `bim_modeler_step` kiểm nguồn và phạm vi. `revit_model_package` hiện có lập đề xuất nháp từ `source`, `revision`, `scope`, `model`, `layout` cho phần tử đặt theo điểm trong ca này.
2. Đọc hai bản trích sau khi đã đối chiếu tài liệu. `& $py -B -m servers.local @hub call revit_change_reconcile '@.qa/roles-demo/requests/vn-bim-modeler.json'` với `ticket_id`, `before_id`, `after_id`, `scope_id`. Xuất `model-change-review.csv` gồm ID, tầng, host, giá trị trước/sau, kết quả, nguồn và kiến nghị.

Phiếu yêu cầu L01–L04 dời +150 mm theo X và L05–L06 giữ nguyên. Hai bản trích cho ΔX 150/150/150/130/0/0 mm, Y/Z và host giữ nguyên. Báo L04 lệch −20 mm so phiếu. Nếu host đổi ngoài phiếu, giữ chờ phần tử. Nếu bản trích thiếu nhóm đã giao, chặn kết luận cả gói. Trưởng nhóm dựng hình kiểm, chuyển điều phối BIM.

**Soát bộ tờ sau khi đổi mã bản vẽ.** Đọc danh mục tờ và danh sách khung nhìn xuất từ Revit, so mã tờ, lần sửa và khung nhìn đặt trên tờ với danh mục phát hành Excel và bản PDF. Nếu thiếu ánh xạ mã cũ–mới hoặc một tờ chưa có bản xuất cùng lần sửa, giữ chờ tờ đó và giao danh sách cần sửa cho trưởng nhóm dựng hình.

<!-- AUDIT26-29 -->
<a id="audit-29"></a>
### R29 · Kỹ thuật viên dựng hình BIM · Truy thay đổi mô hình đến khung nhìn và tờ PDF

<!-- completed-R29 -->
**Đã có trong v0.30.0** · [Mẫu và hợp đồng](print-coordination.md) · [Cách xem bốn ca](assignments.md). Dùng `revit_change_reconcile` với hồ sơ `review-r29-v1`. Các mô tả ở mốc v0.26.0 phía dưới được giữ để đối chiếu.

```powershell
& $py -B -X utf8 -m examples.workbench.assignments --role R29 --output .qa/R29-kiem
```


[Quy trình và mẫu](#r29) · [Cách đọc danh mục và chạy lệnh](../ROADMAP.md#role-commands) · [Kế hoạch 0.30.0](history/implementation-027-035.md#v0-30)

| Đã có ở v0.26.0 | Ngoài [phần dùng chung](../ROADMAP.md#role-commands) |
|---|---|
| Skill theo nghề và nghiệp vụ | [`vn-bim-modeler`](../skills/vn-bim-modeler/SKILL.md) · [`revit-change-reconcile`](../skills/revit-change-reconcile/SKILL.md) · [`concrete-review`](../skills/concrete-review/SKILL.md) · [`ifc-ids-check`](../skills/ifc-ids-check/SKILL.md) · [`rebar-bbs`](../skills/rebar-bbs/SKILL.md) · [`revit-model-package`](../skills/revit-model-package/SKILL.md) · [`live-autocad`](../skills/live-autocad/SKILL.md) · [`live-navisworks`](../skills/live-navisworks/SKILL.md) · [`live-revit`](../skills/live-revit/SKILL.md) |
| Tool trong [hồ sơ nghề](../skills/vn-bim-modeler/skill.json) | Đọc · `ifc_validate_ids`, `revit_change_reconcile`<br>Lập và duyệt · `cad_propose_layers`<br>Cần kết nối · `revit_propose_elements`, `revit_propose_parameters`, `revit_query` |
| Gợi ý bổ sung | Đọc · `bim_modeler_step`, `revit_bbs_review`, `revit_concrete_review`, `revit_model_package`<br>Cần kết nối · `cad_read`, `native_status`, `navis_read`, `revit_read` |
| Chạy bài chính | `& $py -B -m examples.workbench.trial --role vn-bim-modeler` |
| Lệnh Hub ← tên tệp đối số | `revit_change_reconcile` ← `vn-bim-modeler` |

<!-- ROUTE-TRIAL -->
- **Câu khác cho việc đã có** · “So mô hình trước và sau khi sửa ba cửa, có cửa nào ngoài phiếu bị đổi không?” → về bước nhận việc `bim_modeler_step`.
- **Câu giao việc bổ sung** · “Sau khi đổi số tờ, rà danh mục PDF và khung nhìn bị thiếu theo tờ.” → chọn `revit_change_reconcile` với `source_id` của hồ sơ `review-r29-v1`.
<!-- /ROUTE-TRIAL -->

Đã so 3 cửa mục tiêu và 15 cửa ngoài phạm vi. Cần biết các tờ và bảng thống kê phụ thuộc đã được cập nhật đúng sau khi đối tượng đổi hay chưa.

Đã kiểm trên dữ liệu mẫu với [`revit-change-reconcile`](../skills/revit-change-reconcile/SKILL.md) và `revit_change_reconcile`. [Đối chứng ngoại tuyến và điều kiện thử tại đơn vị](acceptance-35.md).

- **Đầu vào và cách làm** · Nhập phiếu thay đổi, mã ổn định của phần tử, quan hệ với khung nhìn hoặc bảng thống kê, danh mục tờ trước và sau, bảng đổi số tờ, PDF và phiếu chuyển. So mã tài liệu, trang, lần sửa và dấu tệp.
- **Tình huống cần đối chiếu** · Đổi 2 trong 10 tờ. Một PDF còn số cũ, một tờ mất khung nhìn. Trả đúng hai tờ và xác nhận tám tờ không đổi. Không nối hai khung chỉ vì trùng tên.
- **Bàn giao** · Giao bảng phần tử → khung nhìn → tờ → PDF cho trưởng nhóm dựng hình và điều phối tài liệu. Bản sửa tờ chỉ là đề nghị, không mở hoặc sửa RVT.
- **Thử tại đơn vị** · Dùng hai bản xuất danh mục tờ và khung nhìn cùng bộ PDF tương ứng. Trưởng nhóm lập trước danh sách tờ bị ảnh hưởng từ phiếu thay đổi. Chưa cần mở mô hình gốc để so danh mục.
<!-- /AUDIT26 -->

<a id="r30"></a>

## 30. Điều phối viên BIM

[Skill hiện có](../skills/vn-bim-coordinator/SKILL.md) · Skill nghiệp vụ `bim-federation-preflight`.

“Hãy kiểm điểm đối chứng và phạm vi phép kiểm trước khi tổng hợp mô hình tuần này.” Nhận danh mục liên kết, IFC, mốc độc lập, ma trận kiểm và biên bản kỳ trước. Khóa `model_id`, revision, hệ tọa độ/cao độ, mã điểm, đơn vị và cặp bộ môn.

1. `ifc_index` hiện có nhận `model_id`, trả `index_id` chứa `units` và `elements`. Xuất JSON để so đơn vị, GlobalId và thông tin chứa phần tử với danh mục. Đọc ngoại lệ theo `report_id`. Kiểm mốc từ bảng điểm độc lập.

   ```powershell
   $index = & $py -B -m servers.local @hub call ifc_index '@.qa/roles-demo/requests/vn-bim-coordinator-index.json' | ConvertFrom-Json
   & $py -B -m servers.local @hub export $index.index_id '.qa/roles-demo/index-walls.json'
   ```

   Ví dụ này dùng mô hình tường nhỏ `examples/openbim/walls.ifc` khi đã có IfcOpenShell. Kết quả dùng để học cách đọc chỉ mục. Ca phối hợp bên dưới có bộ nguồn, mã đối tượng và lần sửa riêng, có thể chạy độc lập khi chưa có bộ đọc IFC.

2. `& $py -B -m servers.local @hub call bim_federation_preflight '@.qa/roles-demo/requests/vn-bim-coordinator.json'` với `manifest_id`, `control_id`, `clash_matrix_id`, `previous_scope_id`. Giao `federation-preflight.csv` gồm bộ môn, mô hình, revision, mã mốc, chênh mm, phạm vi phép kiểm, kết quả và bên xử lý.

Ca ba mô hình cùng dùng M01–M03, tất cả tọa độ khớp trừ X tại M03 cơ điện 140,030 m so với 140,000 m. Ngưỡng mẫu |ΔX| ≤ 10 mm cho hai mô hình đạt, cơ điện chờ. Nếu thiếu mã mốc, dừng ghép mô hình liên quan. Nếu ma trận đổi phạm vi, giữ BCF cũ chưa kiểm lại. Chủ trì bộ môn xử lý, quản lý BIM nhận báo cáo.

**Gom vấn đề phối hợp cho buổi họp.** Đọc báo cáo va chạm đã lưu từ Navisworks và sổ BCF, ghép mã phép kiểm, tầng, cặp đối tượng và lần chạy để nhận ra hai dòng trùng do đảo thứ tự đối tượng. Nếu báo cáo thiếu trang hoặc mất mã phần tử, giữ trạng thái chưa kiểm lại và giao bảng nhóm vấn đề có dẫn nguồn cho chủ trì các bộ môn xác nhận.

<!-- AUDIT26-30 -->
<a id="audit-30"></a>
### R30 · Điều phối viên BIM · Theo vấn đề phối hợp khi đối tượng đổi GUID

<!-- completed-R30 -->
**Đã có trong v0.30.0** · [Mẫu và hợp đồng](print-coordination.md) · [Cách xem bốn ca](assignments.md). Dùng `clash_bcf_review` với hồ sơ `review-r30-v1`. Các mô tả ở mốc v0.26.0 phía dưới được giữ để đối chiếu.

```powershell
& $py -B -X utf8 -m examples.workbench.assignments --role R30 --output .qa/R30-kiem
```


[Quy trình và mẫu](#r30) · [Cách đọc danh mục và chạy lệnh](../ROADMAP.md#role-commands) · [Kế hoạch 0.30.0](history/implementation-027-035.md#v0-30)

| Đã có ở v0.26.0 | Ngoài [phần dùng chung](../ROADMAP.md#role-commands) |
|---|---|
| Skill theo nghề và nghiệp vụ | [`vn-bim-coordinator`](../skills/vn-bim-coordinator/SKILL.md) · [`bim-federation-preflight`](../skills/bim-federation-preflight/SKILL.md) · [`clash-bcf-review`](../skills/clash-bcf-review/SKILL.md) · [`concrete-review`](../skills/concrete-review/SKILL.md) · [`ifc-ids-check`](../skills/ifc-ids-check/SKILL.md) · [`rebar-bbs`](../skills/rebar-bbs/SKILL.md) · [`survey-control-review`](../skills/survey-control-review/SKILL.md) · [`wall-lot-review`](../skills/wall-lot-review/SKILL.md) · [`live-autocad`](../skills/live-autocad/SKILL.md) · [`live-navisworks`](../skills/live-navisworks/SKILL.md) · [`live-revit`](../skills/live-revit/SKILL.md) |
| Tool trong [hồ sơ nghề](../skills/vn-bim-coordinator/skill.json) | Đọc · `bim_detect_clashes`, `bim_federation_preflight`, `bim_group_clashes`, `bim_link_4d5d`, `ifc_index`<br>Lập và duyệt · `bcf_propose_topics`, `revit_propose_links`<br>Cần kết nối · `navis_propose_test` |
| Gợi ý bổ sung | Đọc · `clash_bcf_review`, `ifc_validate_ids`, `revit_bbs_review`, `revit_concrete_review`, `revit_opening_lot_review`, `revit_wall_lot_review`, `wall_lot_review`<br>Cần kết nối · `cad_read`, `native_status`, `navis_read`, `revit_read` |
| Chạy bài chính | `& $py -B -m examples.workbench.trial --role vn-bim-coordinator` |
| Lệnh Hub ← tên tệp đối số | `bim_federation_preflight` ← `vn-bim-coordinator` · `ifc_index` ← `vn-bim-coordinator-index` · `revit_propose_links` ← `link-preview` |

<!-- ROUTE-TRIAL -->
- **Câu khác cho việc đã có** · “Rà các mô hình bộ môn trước khi ghép để biết cặp nào còn thiếu căn cứ.” → về bước nhận việc `onboarding_step`.
- **Câu giao việc bổ sung** · “Giữ liên kết vấn đề BCF qua hai bản có GUID thay đổi theo bảng chuyển mã.” → chọn `clash_bcf_review` với `source_id` của hồ sơ `review-r30-v1`.
<!-- /ROUTE-TRIAL -->

Đã kiểm bộ mô hình đầu vào và đọc vấn đề từ phép kiểm đã lưu. Khi đổi GUID, cần phân biệt vấn đề cũ chưa xử lý với vấn đề mới và trường hợp chưa thể ghép.

Đã kiểm trên dữ liệu mẫu với [`clash-bcf-review`](../skills/clash-bcf-review/SKILL.md) và `clash_bcf_review`. [Đối chứng ngoại tuyến và điều kiện thử tại đơn vị](acceptance-35.md).

- **Đầu vào và cách làm** · Nhận hai bản trích vấn đề, cặp bộ môn, tầng, mã lần kiểm, GUID, vị trí mm và bảng đổi mã có xác nhận. Chỉ nối sau khi `bim_federation_preflight` xác nhận phạm vi có thể so. Giữ mã chủ đề BCF.
- **Tình huống cần đối chiếu** · 8 vấn đề gồm 5 giữ GUID, 2 có ánh xạ một đối một và 1 tách thành hai đối tượng. Nối được 7, giữ 1 chờ. Đảo thứ tự cặp không tăng số lượng. Thiếu lượt kiểm mới không tự đóng vấn đề cũ.
- **Bàn giao** · Giao bảng kế thừa chủ đề và danh sách phải kiểm lại cho điều phối BIM cùng hai chủ trì bộ môn. Chưa chạy lại clash hay gửi BCF ra ngoài.
- **Thử tại đơn vị** · Lấy hai bộ kết quả xung đột đã lưu và BCF đã xuất. Khi có máy thử riêng, đối chiếu GUID, góc nhìn, cặp đối tượng và trạng thái trên ứng dụng nhận. Ghi riêng phần chưa kiểm được.
<!-- /AUDIT26 -->

<a id="r31"></a>

## 31. Quản lý BIM

[Skill hiện có](../skills/vn-bim-manager/SKILL.md) · Skill nghiệp vụ `bim-delivery-readiness`.

“Hãy đối chiếu danh mục giao nộp đợt phối hợp với tệp thực nhận và biên bản kiểm đúng phiên bản.” Nhận BEP, kế hoạch giao nộp, ma trận trách nhiệm, manifest và hồ sơ kiểm. Khóa mốc, gói, định dạng, revision, hạn `YYYY-MM-DD` và đầu mối lập/kiểm/duyệt.

1. `cde_check_delivery` hiện có rà tên, phiên bản, trạng thái, mức phù hợp và trách nhiệm theo `manifest_id`, `bep_id`, `matrix_id` trên các dòng đã nộp. Giữ kết quả để kiểm hồi quy.
2. `& $py -B -m servers.local @hub call cde_check_delivery '@.qa/roles-demo/requests/vn-bim-manager.json'`. Bổ sung tùy chọn `expected_id` và `review_evidence_id` để nối hồ sơ yêu cầu với thực nhận và minh chứng. Khi bỏ tùy chọn, giữ hợp đồng đầu vào và kết quả cũ. Giao `delivery-readiness.csv` gồm mốc, gói, tệp yêu cầu/nhận, hạn, revision, người kiểm, bằng chứng và trạng thái.

Ca P01–P05 yêu cầu IFC4 bản R2. P01–P03 đúng tệp và biên bản. P04 nhận RVT. P05 nhận IFC4 bản R2 nhưng biên bản ghi R1. Báo 3/5 đủ căn cứ và chờ bổ sung hồ sơ trước khi đề nghị chuyển mốc. Nếu thiếu đầu mối duyệt, chuyển PM xác nhận. Quản lý BIM kiểm bảng, người phê duyệt xử lý chuyển mốc.

**Rà đầu mối khi đổi phạm vi gói.** So ma trận trách nhiệm trong Excel, kế hoạch thực hiện BIM (BEP) bản PDF và bản xuất danh mục giao nộp từ môi trường dữ liệu chung (CDE), ghép theo mốc, gói, bên lập và bên kiểm. Nếu phụ lục đổi phạm vi chưa được xác nhận, ghi riêng trách nhiệm chưa phân công và giao bảng tác động đến mốc bàn giao cho quản lý dự án cùng đầu mối bộ môn.

<!-- AUDIT26-31 -->
<a id="audit-31"></a>
### R31 · Quản lý BIM · Xác nhận đúng tệp nhận, tệp đã kiểm và tệp chuyển tiếp

<!-- completed-R31 -->
**Đã có trong v0.34.0** · [Mẫu và hợp đồng](delivery-versions.md) · [Cách xem bốn ca](assignments.md). Dùng `cde_check_delivery` với hồ sơ `review-r31-v1`. Các mô tả ở mốc v0.26.0 phía dưới được giữ để đối chiếu.

```powershell
& $py -B -X utf8 -m examples.workbench.assignments --role R31 --output .qa/R31-kiem
```


[Quy trình và mẫu](#r31) · [Cách đọc danh mục và chạy lệnh](../ROADMAP.md#role-commands) · [Kế hoạch 0.34.0](history/implementation-027-035.md#v0-34)

| Đã có ở v0.26.0 | Ngoài [phần dùng chung](../ROADMAP.md#role-commands) |
|---|---|
| Skill theo nghề và nghiệp vụ | [`vn-bim-manager`](../skills/vn-bim-manager/SKILL.md) · [`bim-delivery-readiness`](../skills/bim-delivery-readiness/SKILL.md) · [`bim-requirements-trace`](../skills/bim-requirements-trace/SKILL.md) · [`bim-rule-authoring`](../skills/bim-rule-authoring/SKILL.md) · [`clash-bcf-review`](../skills/clash-bcf-review/SKILL.md) · [`ifc-ids-check`](../skills/ifc-ids-check/SKILL.md) · [`shopdrawing-package-review`](../skills/shopdrawing-package-review/SKILL.md) · [`live-autocad`](../skills/live-autocad/SKILL.md) · [`live-navisworks`](../skills/live-navisworks/SKILL.md) · [`live-revit`](../skills/live-revit/SKILL.md) |
| Tool trong [hồ sơ nghề](../skills/vn-bim-manager/skill.json) | Đọc · `bim_check_classification`, `bim_handover`, `bim_requirements_trace`, `bim_rule_pack_review`, `cde_check_delivery`, `cde_reconcile_delivery`, `ifc_validate_ids`<br>Lập và duyệt · `cde_propose_sync`, `docs_propose_batch` |
| Gợi ý bổ sung | Đọc · `clash_bcf_review`<br>Cần kết nối · `cad_read`, `native_status`, `navis_read`, `revit_read` |
| Chạy bài chính | `& $py -B -m examples.workbench.trial --role vn-bim-manager` |
| Lệnh Hub ← tên tệp đối số | `cde_check_delivery` ← `vn-bim-manager` · `bim_requirements_trace` ← `vn-bim-consultant` · `bim_rule_pack_review` ← `vn-bim-specialist` · `cde_propose_sync` ← `cde-preview` · `docs_propose_batch` ← `sheet-preview` |

<!-- ROUTE-TRIAL -->
- **Câu khác cho việc đã có** · “Kiểm các gói giao nộp so với kế hoạch tổng và kế hoạch của từng nhóm.” → chọn `cde_check_delivery`.
- **Câu giao việc bổ sung** · “Hai tệp IFC cùng tên R2 nhưng khác mã băm, đối chiếu với biên bản kiểm giao nộp.” → chọn `cde_check_delivery` với `source_id` của hồ sơ `review-r31-v1`.
<!-- /ROUTE-TRIAL -->

Đã đối chiếu kế hoạch giao nộp tổng và nhóm, người kiểm và chứng từ. Tên tệp cùng lần sửa chưa đủ phân biệt hai nội dung. Phải chặn nhầm tệp từ 0.27.

Đã kiểm trên dữ liệu mẫu với [`bim-delivery-readiness`](../skills/bim-delivery-readiness/SKILL.md) và `cde_check_delivery`. [Đối chứng ngoại tuyến và điều kiện thử tại đơn vị](acceptance-35.md).

- **Đầu vào và cách làm** · Nhận ID tệp, mã phiên bản của nơi lưu, gói, mốc, tệp được phép đọc, biên nhận và biên bản kiểm. Đối chiếu SHA-256 tính từ tệp với cả hai bản ghi. Nối các gói chuyển tiếp theo đúng phiên bản. Không dùng ETag thay cho SHA-256.
- **Tình huống cần đối chiếu** · P01 cùng tên và R2 nhưng dấu tệp nhận khác tệp đã kiểm thì giữ P01, P02 độc lập vẫn đạt. P03 thiếu kế hoạch nhóm vẫn chờ. Khi thay biên bản P01, chỉ mở lại các gói phụ thuộc. Thiếu tệp thì ghi rõ chỉ so được danh mục.
- **Bàn giao** · Giao bảng đối chiếu tệp, người kiểm, căn cứ cần thay và phạm vi phải kiểm lại cho quản lý BIM, kiểm soát tài liệu và PM. Không đồng bộ CDE.
- **Thử tại đơn vị** · Dùng danh mục giao nộp và các bản sao tệp đã được cấp cùng biên nhận chỉ đọc. Người nhận tính dấu từng tệp độc lập và đối chiếu với sổ giao nộp. Không tải lên hoặc thay tệp ở CDE.
<!-- /AUDIT26 -->
