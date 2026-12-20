# Công việc của 12 vị trí quản lý, kinh tế và hỗ trợ

<!-- AUDIT26-START -->
**Rà soát v0.26.0** · [Bảng 36 hồ sơ](../ROADMAP.md#role-audit) · [Lệnh dùng chung](../ROADMAP.md#role-commands)

[11 Thủ kho công trường](#audit-11) · [12 Kỹ sư đấu thầu](#audit-12) · [13 Mua hàng và cung ứng](#audit-13) · [14 Kỹ sư QS](#audit-14) · [15 Hợp đồng và thanh quyết toán](#audit-15) · [16 Kế toán công trường](#audit-16) · [17 Chỉ huy trưởng](#audit-17) · [18 Kỹ sư tiến độ và kiểm soát dự án](#audit-18) · [19 Điều phối dự án](#audit-19) · [20 Giám đốc dự án](#audit-20) · [32 Chuyên viên hồ sơ giấy phép](#audit-32) · [33 Quản lý vận hành và bảo trì](#audit-33)

Mỗi mục dưới đây có quy trình mẫu và bảng kiểm kê riêng. Bảng phân biệt lệnh trong hồ sơ nghề với lệnh được gợi ý theo bước. Các thao tác thủ công trong phần hướng dẫn chưa mặc nhiên có lệnh tự động. Hai câu thử ghi kết quả định tuyến hiện tại, trước khi bổ sung chức năng. [Đọc cách kiểm](../ROADMAP.md#role-routing). Phần đề xuất sau bảng dùng số liệu giả định, ngưỡng do bài thử đặt ra và chưa có trong bản đang chạy.
<!-- /AUDIT26-START -->

[Trở về lộ trình](../ROADMAP.md)

**Cách dùng bản ngoại tuyến.** Chạy `examples.workbench.prepare` **một lần** cho cả năm phụ lục. Dùng lại thư mục thử cho các lệnh bên dưới. Đọc các tệp `requests` và `manifest.json` để biết mã nguồn cụ thể. Với hồ sơ thay đổi, tạo mã nguồn riêng, chạy lại các bước liên quan và đổi mã đầu vào theo kết quả mới. Không gán nguồn mẫu cho hồ sơ thực.

Mỗi lệnh kiểm theo nghề cấp mã báo cáo và mã tệp kết quả. [Xem cách xuất JSON, CSV và Excel](workbench.md). Tên tệp, biểu mẫu của đơn vị và tình huống mở rộng trong từng mục là gợi ý bàn giao. [Bộ nghiệm thu](professional-acceptance.md) ghi đúng dữ liệu và những phép kiểm đã chạy.

## Cách đọc các lệnh

Chạy PowerShell từ thư mục gốc. Dùng kho thử riêng vì Hub vẫn lưu bản sao dữ liệu và báo cáo trong SQLite khi ở chế độ chỉ đọc.

```powershell
$py='.\.venv\Scripts\python.exe'
& $py -B -m examples.workbench.prepare
$hub=@('--root','.qa/roles-demo','--project','demo-roles','--mode','read_only')
```

**Đã có trong Hub.** Dùng `onboarding_start` với lời giới thiệu, sau đó `work_route` với câu giao việc, mã nghề đã xác định và tên công cụ kết nối thực có. Khi làm ngoại tuyến, danh sách kết nối để trống. Ví dụ dùng PowerShell 7.3 trở lên.

```powershell
& $py -B -m servers.local @hub call onboarding_start '{"statement":"Tôi là thủ kho công trường."}'
& $py -B -m servers.local @hub call work_route '{"role_id":"vn-site-storekeeper","statement":"Đối chiếu thẻ kho với phiếu kiểm đếm cuối ca.","client_tools":[]}'
```

**Câu trong ngoặc kép ở mỗi mục là câu giao việc sau khi đã nhận diện nghề.** Thay `statement` của `work_route` bằng câu đó và dùng đúng `role_id` đã xác nhận. Có thể xem hướng dẫn lập bản nháp bằng `& $py -B -m servers.start vn-site-storekeeper --step draft` với mã nghề tương ứng.

**Phân biệt hai chức danh.** Thử riêng từng lời giới thiệu bằng `onboarding_start`.

```powershell
& $py -B -m servers.local @hub call onboarding_start '{"statement":"Tôi là kỹ sư quản lý dự án."}'
& $py -B -m servers.local @hub call onboarding_start '{"statement":"Tôi là giám đốc dự án."}'
```

Với [kỹ sư quản lý dự án](project-controls-plan.md), Hub hỏi cần theo dõi tiến độ, khối lượng và nhân lực hay điều phối hồ sơ và phản hồi. Với [giám đốc dự án](#r20), Hub chọn `vn-project-manager`. Khi có nhiệm vụ kiểm soát dự án, dùng `project-controls` với câu giao việc “Theo dõi tiến độ, khối lượng và nhân lực trên Excel cho cuộc họp tuần.”

Với sổ CSV, giữ đúng tiêu đề trong `templates/ledger.csv` của nghề. Ví dụ sau kiểm một bản sao thẻ kho giả định do người thử chuẩn bị tại `.qa/the-kho.csv`. Với nghề khác, thay đường dẫn, mã sổ, mã nghề và ngày chốt tương ứng. Mỗi bản sửa cần mã sổ mới.

```powershell
& $py -B -m servers.local @hub add kho-ca-01 .qa/the-kho.csv
& $py -B -m servers.local @hub call records_check '{"ledger_id":"kho-ca-01","role_id":"vn-site-storekeeper","as_of":"2026-12-18"}'
```

`records_check` phát hiện trường trống, mã trùng, quá hạn và việc chờ. Dùng `read_report` với `report_id`, `cursor` và `limit` để đọc các trang kết quả. Các phép kiểm nghiệp vụ dưới đây cần đối chiếu riêng.

Các tệp đối số được tạo từ [dữ liệu thử](workbench.md). Mở `manifest.json` để xem lệnh và mã nguồn có trong bản đang dùng. Các tên đầu ra dưới đây là gợi ý khi xuất bản nháp.

Mỗi bản nháp cần có mã nguồn, phiên bản, ngày chốt, đơn vị, người kiểm và hạn xử lý. Giữ riêng dòng chờ xác minh, không thay dữ liệu thiếu bằng số 0. Các bước dừng ở việc đối chiếu và trình người có thẩm quyền.

<a id="r11"></a>

## 11. [Thủ kho công trường](../skills/vn-site-storekeeper/SKILL.md)

“Đối chiếu thẻ kho với phiếu kiểm đếm xi măng cuối ca sáng tại kho A.”

1. Theo [quy ước chuyển kho](roles-field-plan.md#chuyển-số-liệu-giữa-các-bên), ghép hai đầu trong `transfers` theo `transfer_id`, `line_id`, mã hàng, lô hoặc mã dụng cụ, nơi giao, nơi nhận và đơn vị. Giữ `ticket_id` riêng mỗi đầu. Kiểm số lượng, ngày và người nhận.
2. Với kho có điều chuyển, trong gói `site-stock-v1` đặt `transfer_state` là `recorded`. Dẫn `transfer_review_id` tới `result_id` của lần đối chiếu và để `transfer_source_id` bằng `null`, hoặc chỉ dẫn gói nguồn và để mã kết quả bằng `null`. Mẫu xi măng có `transfer_state` là `none`. Mẫu điều chuyển ống DN100 là ca riêng, không ghép hai mẫu. Xem [các cột kho](trade-shift-inputs.md). Thiếu biên nhận hoặc lệch lượng thì giữ `CHO`. Tính giao dịch khớp một lần, trừ kho giao, cộng kho nhận.
3. Loại hàng chờ kiểm, bị giữ hoặc đã dành khỏi tồn khả dụng. Lệch kiểm kê thì đếm lại.

**Đã có** `records_check` kiểm sổ. Dùng thêm `material-transfer`.

```powershell
& $py -B -m servers.local @hub call site_transfer_reconcile '@.qa/roles-demo/requests/vn-site-storekeeper-transfer.json'
& $py -B -m servers.local @hub call stock_movement_review '@.qa/roles-demo/requests/vn-site-storekeeper.json'
```

**Bàn giao** `the-kho.xlsx` ghi lô, phiếu, tồn sổ, thực đếm, chênh lệch và tồn khả dụng. Không điều chuyển, đầu ca 120, nhập 80, hoàn 5, xuất 65, còn 140 bao. Đếm 138, lệch −2. Kế toán vật tư kiểm số lượng, QA/QC xác nhận lô.

**Kiểm hàng giao thiếu.** Trong Excel, ghép phiếu giao hàng với danh sách phiếu nhập trích từ phần mềm kho theo mã đơn, lô và đơn vị. Nếu thiếu phiếu cân, hỏi người nhận tại cổng. Chuyển bảng chênh lệch từng lần giao cho bộ phận mua hàng.

<!-- AUDIT26-11 -->
<a id="audit-11"></a>
### R11 · Thủ kho công trường · Đối chiếu từng đợt giao với phiếu nhập

<!-- completed-R11 -->
**Đã có trong v0.32.0** · [Mẫu và hợp đồng](supply-dates.md) · [Cách xem bốn ca](assignments.md). Dùng `stock_movement_review` với hồ sơ `review-r11-v1`. Các mô tả ở mốc v0.26.0 phía dưới được giữ để đối chiếu.

```powershell
& $py -B -X utf8 -m examples.workbench.assignments --role R11 --output .qa/R11-kiem
```


[Quy trình và mẫu](#r11) · [Cách đọc danh mục và chạy lệnh](../ROADMAP.md#role-commands) · [Kế hoạch 0.32.0](history/implementation-027-035.md#v0-32)

| Đã có ở v0.26.0 | Ngoài [phần dùng chung](../ROADMAP.md#role-commands) |
|---|---|
| Skill theo nghề và nghiệp vụ | [`vn-site-storekeeper`](../skills/vn-site-storekeeper/SKILL.md) · [`material-transfer`](../skills/material-transfer/SKILL.md) · [`rebar-bbs`](../skills/rebar-bbs/SKILL.md) |
| Tool trong [hồ sơ nghề](../skills/vn-site-storekeeper/skill.json) | Đọc · `qto_map_boq`, `site_transfer_reconcile`, `stock_movement_review` |
| Gợi ý bổ sung | Đọc · `bbs_stock_review` |
| Chạy bài chính | `& $py -B -m examples.workbench.trial --role vn-site-storekeeper` |
| Lệnh Hub ← tên tệp đối số | `stock_movement_review` ← `vn-site-storekeeper` · `site_transfer_reconcile` ← `vn-site-storekeeper-transfer` |

<!-- ROUTE-TRIAL -->
- **Câu khác cho việc đã có** · “Tính tồn xi măng theo các phiếu nhập xuất rồi so với số đếm cuối ca.” → về bước nhận việc `onboarding_step`.
- **Câu giao việc bổ sung** · “Kiểm hàng giao tại cổng với từng phiếu nhập của đơn hàng, đợt nào còn thiếu?” → chọn `stock_movement_review` với `source_id` của hồ sơ `review-r11-v1`.
<!-- /ROUTE-TRIAL -->

Đã tính tồn sổ 140 bao và lệch kiểm đếm −2 bao, có tách phần bị giữ. Chưa ghép xuyên suốt đơn mua, biên bản giao ở cổng và phiếu nhập kho.

Đã kiểm trên dữ liệu mẫu với [`material-transfer`](../skills/material-transfer/SKILL.md) và `stock_movement_review`. [Đối chứng ngoại tuyến và điều kiện thử tại đơn vị](acceptance-35.md).

- **Đầu vào và cách làm** · Nhập mã đơn mua, dòng hàng, đợt, địa điểm, quy cách, lô, đơn vị, phiếu giao, phiếu cân khi hồ sơ yêu cầu và phiếu nhập. Phân biệt đã đến cổng với đã nhập và khả dụng.
- **Tình huống cần đối chiếu** · Đợt 1 giao 80 bao, nhập 76 bao, còn 4 bao cần giải trình. Nhập lại phiếu 76 bao vẫn chỉ tính 76 bao. Đợt 2 bù 4 bao phải nối được với đợt thiếu. Thiếu chứng từ bắt buộc thì giữ riêng dòng đó.
- **Bàn giao** · Giao bảng hàng đến, đã nhập, còn thiếu và đang bị giữ cho mua hàng và kế toán vật tư. Giữ riêng số đếm thực tế.
- **Thử tại đơn vị** · Chọn hai đợt giao cùng mã hàng, một đợt thiếu. So phiếu cổng với bản xuất phần mềm kho và biên bản hàng bị giữ. Chứng minh có hàng đã nhập nhưng chưa khả dụng.
<!-- /AUDIT26 -->

<a id="r12"></a>

## 12. [Kỹ sư đấu thầu xây lắp](../skills/vn-tender-engineer/SKILL.md)

“Rà dòng ống DN100 của gói XL-03 theo phụ lục mới trước khi trình ký.”

1. Nhận hồ sơ mời thầu, phụ lục, bảng giá và đơn dự thầu. Ghi mã gói, mục yêu cầu, phiên bản, mã hàng, đơn vị và thời điểm đóng thầu kèm múi giờ.
2. Trong Excel, ghép từng yêu cầu với tệp chứng minh. So số lượng mới với số đã chào, nhân chênh lệch với đơn giá cùng cơ sở rồi đối chiếu tổng trên đơn.
3. Thiếu phụ lục thì để mở yêu cầu. Nếu đơn và bảng tổng hợp khác nhau, đánh dấu cả hai vị trí để trưởng phòng kiểm tra.

**Đã có** `cost_estimate` tính giá khi có đủ bảng khối lượng, đơn giá và quy tắc áp dụng. Dùng thêm `tender-addendum-review`.

```powershell
& $py -B -m servers.local @hub call tender_addendum_review '@.qa/roles-demo/requests/vn-tender-engineer.json'
```

**Bàn giao** `doi-chieu-phu-luc.xlsx` ghi mục, nguồn, lượng cũ, lượng mới, đơn giá, phần tăng và biểu mẫu cần sửa. Từ 240 lên 265 m, giá 380.000 đồng/m, tăng 9.500.000 đồng, tổng mới 100.700.000 đồng. Trưởng phòng đấu thầu rà trước khi trình.

**Rà hồ sơ năng lực.** So yêu cầu về kinh nghiệm trong bản PDF mời thầu với danh sách hợp đồng tương tự trong Excel. Hỏi bộ phận hồ sơ về biên bản còn thiếu rồi giao trưởng nhóm bảng đối chiếu có số trang dẫn chứng.

<!-- AUDIT26-12 -->
<a id="audit-12"></a>
### R12 · Kỹ sư đấu thầu · Theo chuỗi phụ lục thay thế nhau

<!-- completed-R12 -->
**Đã có trong v0.32.0** · [Mẫu và hợp đồng](quantity-revisions.md) · [Cách xem bốn ca](assignments.md). Dùng `tender_addendum_review` với hồ sơ `review-r12-v1`. Các mô tả ở mốc v0.26.0 phía dưới được giữ để đối chiếu.

```powershell
& $py -B -X utf8 -m examples.workbench.assignments --role R12 --output .qa/R12-kiem
```


[Quy trình và mẫu](#r12) · [Cách đọc danh mục và chạy lệnh](../ROADMAP.md#role-commands) · [Kế hoạch 0.32.0](history/implementation-027-035.md#v0-32)

| Đã có ở v0.26.0 | Ngoài [phần dùng chung](../ROADMAP.md#role-commands) |
|---|---|
| Skill theo nghề và nghiệp vụ | [`vn-tender-engineer`](../skills/vn-tender-engineer/SKILL.md) · [`tender-addendum-review`](../skills/tender-addendum-review/SKILL.md) · [`qs-wall-boq`](../skills/qs-wall-boq/SKILL.md) |
| Tool trong [hồ sơ nghề](../skills/vn-tender-engineer/skill.json) | Đọc · `cost_estimate`, `cost_sensitivity`, `qto_map_boq`, `tender_addendum_review` |
| Gợi ý bổ sung | Đọc · `qs_wall_boq` |
| Chạy bài chính | `& $py -B -m examples.workbench.trial --role vn-tender-engineer` |
| Lệnh Hub ← tên tệp đối số | `tender_addendum_review` ← `vn-tender-engineer` |

<!-- ROUTE-TRIAL -->
- **Câu khác cho việc đã có** · “Đợt bổ sung hồ sơ mời thầu này tăng bao nhiêu mét ống và thay đổi giá bao nhiêu?” → về bước nhận việc `onboarding_step`.
- **Câu giao việc bổ sung** · “So phụ lục mời thầu số 3 với cả bản gốc và bản liền trước.” → chọn `tender_addendum_review` với `source_id` của hồ sơ `review-r12-v1`.
<!-- /ROUTE-TRIAL -->

Đã so thay đổi từ 240 lên 265 m theo một phụ lục. Chưa giải thích đồng thời chênh lệch từng lần và chênh lệch từ hồ sơ mời thầu ban đầu khi có nhiều lần sửa.

Đã kiểm trên dữ liệu mẫu với [`tender-addendum-review`](../skills/tender-addendum-review/SKILL.md) và `tender_addendum_review`. [Đối chứng ngoại tuyến và điều kiện thử tại đơn vị](acceptance-35.md).

- **Đầu vào và cách làm** · Nhập BOQ gốc, số phụ lục, lần sửa bị thay thế, mã dòng, quy cách, đơn vị, đơn giá và biểu dự thầu. Dựng chuỗi thay thế theo căn cứ phát hành, không theo thứ tự tên tệp.
- **Tình huống cần đối chiếu** · 240 → 265 → 270 m, giá mẫu 380.000 đồng/m. Tăng từ gốc 11,4 triệu đồng, riêng lần cuối 1,9 triệu đồng. Hai phụ lục cùng thay một bản mà chưa rõ ưu tiên thì chưa chọn số cuối.
- **Bàn giao** · Giao bảng so từng phụ lục, dòng ảnh hưởng, căn cứ giá và yêu cầu làm rõ cho trưởng phòng đấu thầu. Giữ chào giá của nhà cung cấp ở đúng lần sửa.
- **Thử tại đơn vị** · Lấy bảng khối lượng mời thầu gốc, hai phụ lục và bảng giá đã che thông tin thương mại. Người dự toán lập bảng so riêng bằng Excel, kể cả dòng bị đổi quy cách mà mã không đổi.
<!-- /AUDIT26 -->

<a id="r13"></a>

## 13. [Chuyên viên mua hàng và cung ứng vật tư](../skills/vn-procurement/SKILL.md)

“Tính lượng ống cần mua cho tầng 8 và so hai báo giá giao đến công trường.”

1. Đối chiếu phiếu yêu cầu, thẻ kho và đơn chưa giao theo mã, quy cách, đơn vị, vị trí và ngày cần. Ghi riêng dự trữ đã duyệt.
2. Trừ tồn khả dụng và phần chắc chắn về kịp đã dành cho tầng 8. Kiểm bội số đóng gói. Trong Excel, so giá cùng cơ sở thuế, cộng cước chưa bao gồm.
3. Hàng về muộn không trừ khỏi nhu cầu đúng hạn. Thiếu cước thì yêu cầu bổ sung trước khi so tổng.

**Đã có** `records_check` rà sổ. Dùng thêm `procurement-delivery-review`.

```powershell
& $py -B -m servers.local @hub call procurement_delivery_review '@.qa/roles-demo/requests/vn-procurement.json'
```

**Bàn giao** `ke-hoach-mua.xlsx` ghi lượng mua, nhà cung cấp, giá giao đến, hạn đặt và ngày cần. Cần 1.000 m, tồn 180 m, về kịp 220 m, không dự trữ thêm nên mua 600 m. Trước thuế, A báo 42.000 đồng/m cộng 900.000 đồng cước, tổng 26,1 triệu đồng. B báo 43.000 đồng/m gồm cước, tổng 25,8 triệu đồng, thấp hơn 300.000 đồng. Thủ kho xác nhận tồn, QS kiểm chi phí.

**Theo dõi đơn giao nhiều đợt.** Dùng Power Query trong Excel ghép danh sách đơn mua xuất từ hệ thống quản lý doanh nghiệp (ERP) với phiếu nhập theo mã đơn và dòng hàng. Cộng lượng thực nhận từng đợt. Nếu thiếu ngày giao bù, hỏi nhà cung cấp rồi chuyển lịch giao phần hàng còn thiếu cho kỹ sư tiến độ.

<!-- AUDIT26-13 -->
<a id="audit-13"></a>
### R13 · Mua hàng và cung ứng · Phân bổ một nguồn hàng cho nhiều mũi

<!-- completed-R13 -->
**Đã có trong v0.32.0** · [Mẫu và hợp đồng](supply-dates.md) · [Cách xem bốn ca](assignments.md). Dùng `procurement_delivery_review` với hồ sơ `review-r13-v1`. Các mô tả ở mốc v0.26.0 phía dưới được giữ để đối chiếu.

```powershell
& $py -B -X utf8 -m examples.workbench.assignments --role R13 --output .qa/R13-kiem
```


[Quy trình và mẫu](#r13) · [Cách đọc danh mục và chạy lệnh](../ROADMAP.md#role-commands) · [Kế hoạch 0.32.0](history/implementation-027-035.md#v0-32)

| Đã có ở v0.26.0 | Ngoài [phần dùng chung](../ROADMAP.md#role-commands) |
|---|---|
| Skill theo nghề và nghiệp vụ | [`vn-procurement`](../skills/vn-procurement/SKILL.md) · [`procurement-delivery-review`](../skills/procurement-delivery-review/SKILL.md) |
| Tool trong [hồ sơ nghề](../skills/vn-procurement/skill.json) | Đọc · `cost_sensitivity`, `procurement_delivery_review`, `qto_map_boq` |
| Chạy bài chính | `& $py -B -m examples.workbench.trial --role vn-procurement` |
| Lệnh Hub ← tên tệp đối số | `procurement_delivery_review` ← `vn-procurement` |

<!-- ROUTE-TRIAL -->
- **Câu khác cho việc đã có** · “Đến ngày cần lắp còn phải mua bao nhiêu mét ống sau khi trừ hàng dùng được?” → về bước nhận việc `onboarding_step`.
- **Câu giao việc bổ sung** · “Chia lượng ống về kho cho hai mũi theo ngày cần, tính phần phải mua mà không trừ tồn hai lần.” → chọn `procurement_delivery_review` với `source_id` của hồ sơ `review-r13-v1`.
<!-- /ROUTE-TRIAL -->

Đã loại hàng về trễ, đối chiếu tồn khả dụng và làm tròn theo kiện. Nhu cầu nhiều mũi có thể cùng dựa vào một lượng tồn hoặc một đợt giao.

Đã kiểm trên dữ liệu mẫu với [`procurement-delivery-review`](../skills/procurement-delivery-review/SKILL.md) và `procurement_delivery_review`. [Đối chứng ngoại tuyến và điều kiện thử tại đơn vị](acceptance-35.md).

- **Đầu vào và cách làm** · Ghép nhu cầu theo mã hàng, quy cách, mũi, ngày cần, kho, đợt giao và phần đã dành. Giữ lịch ưu tiên có nguồn. Nếu chưa có ưu tiên, chỉ tính thiếu tổng, chưa gán cho mũi.
- **Tình huống cần đối chiếu** · Hai mũi cần 100 và 80 m. Tồn chung 60 m, về kịp 50 m, muộn cả hai mốc 30 m. Thiếu 70 m trước làm tròn. Nếu đợt 30 m về kịp và đủ điều kiện thì còn thiếu 40 m.
- **Bàn giao** · Giao bảng nguồn hàng đã dùng một lần, nhu cầu còn thiếu theo ngày và phương án giao cho thủ kho, kế hoạch và trưởng mua hàng. Không lập đơn mua.
- **Thử tại đơn vị** · Dùng đơn mua và lịch giao đã sửa của một nhà cung cấp. So bảng tính tay của mua hàng với số khả dụng thủ kho xác nhận tại hai ngày cần khác nhau. Giữ cả phần đã dành cho gói khác.
<!-- /AUDIT26 -->

<a id="r14"></a>

## 14. [Kỹ sư QS](../skills/vn-quantity-surveyor/SKILL.md)

“Tách khối lượng bê tông thiết kế và khối lượng đã nghiệm thu kỳ này cho sàn tầng 4 khu A.”

1. Nhận bảng khối lượng hợp đồng (BOQ), bản vẽ, quy tắc trừ lỗ, biên bản và số lũy kế kỳ trước. Ghép theo mã BOQ, tầng, trục, phiên bản và số biên bản.
2. Trong Excel, trừ toàn bộ 20 m² lỗ mở khỏi sàn mẫu rộng 420 m². Đổi chiều dày 150 mm sang m. Tính riêng hiệu hai kỳ lũy kế nghiệm thu.
3. Biên bản trùng cùng vị trí chỉ tính một lần. Nếu lũy kế giảm mà thiếu xác nhận điều chỉnh, giữ dòng chờ kiểm tra.

**Đã có** `qto_map_boq` ghép số đo với BOQ theo bảng ánh xạ. Dùng thêm `qs-period-review`.

```powershell
& $py -B -m servers.local @hub call qs_period_review '@.qa/roles-demo/requests/vn-quantity-surveyor.json'
```

**Bàn giao** `khoi-luong-ky.xlsx` ghi mã, biên bản, thiết kế, lũy kế, kỳ này và chênh lệch. Mẫu (420 − 20) × 0,15 = 60 m³, kỳ này 56 − 40 = 16 m³, còn 4 m³ cần xác minh. QA/QC kiểm biên bản, trưởng QS rà trước khi chuyển hợp đồng.

**Rà thay đổi bản vẽ.** Dùng Power Query ghép hai bảng khối lượng theo mã BOQ, vị trí, mã cấu kiện và đơn vị, giữ cả dòng chỉ xuất hiện ở một bản. Nếu mã cấu kiện đổi, hỏi nhóm thiết kế về bảng mã tương ứng. Giao trưởng QS danh sách phần thêm, bớt và phần chưa ghép được.

<!-- AUDIT26-14 -->
<a id="audit-14"></a>
### R14 · Kỹ sư QS · Giữ khối lượng khi cấu kiện tách hoặc gộp

<!-- completed-R14 -->
**Đã có trong v0.32.0** · [Mẫu và hợp đồng](quantity-revisions.md) · [Cách xem bốn ca](assignments.md). Dùng `qs_period_review` với hồ sơ `review-r14-v1`. Các mô tả ở mốc v0.26.0 phía dưới được giữ để đối chiếu.

```powershell
& $py -B -X utf8 -m examples.workbench.assignments --role R14 --output .qa/R14-kiem
```


[Quy trình và mẫu](#r14) · [Cách đọc danh mục và chạy lệnh](../ROADMAP.md#role-commands) · [Kế hoạch 0.32.0](history/implementation-027-035.md#v0-32)

| Đã có ở v0.26.0 | Ngoài [phần dùng chung](../ROADMAP.md#role-commands) |
|---|---|
| Skill theo nghề và nghiệp vụ | [`vn-quantity-surveyor`](../skills/vn-quantity-surveyor/SKILL.md) · [`qs-period-review`](../skills/qs-period-review/SKILL.md) · [`concrete-review`](../skills/concrete-review/SKILL.md) · [`project-controls`](../skills/project-controls/SKILL.md) · [`qs-wall-boq`](../skills/qs-wall-boq/SKILL.md) · [`rebar-bbs`](../skills/rebar-bbs/SKILL.md) · [`wall-lot-review`](../skills/wall-lot-review/SKILL.md) · [`live-autocad`](../skills/live-autocad/SKILL.md) · [`live-navisworks`](../skills/live-navisworks/SKILL.md) · [`live-revit`](../skills/live-revit/SKILL.md) |
| Tool trong [hồ sơ nghề](../skills/vn-quantity-surveyor/skill.json) | Đọc · `bim_link_4d5d`, `cost_estimate`, `progress_quantity_track`, `qs_period_review`, `qto_diff`, `qto_extract`, `qto_map_boq` |
| Gợi ý bổ sung | Đọc · `bbs_stock_review`, `qs_wall_boq`, `revit_bbs_review`, `revit_concrete_review`, `revit_opening_lot_review`, `revit_wall_lot_review`, `wall_lot_review`<br>Cần kết nối · `cad_read`, `native_status`, `navis_read`, `revit_read` |
| Chạy bài chính | `& $py -B -m examples.workbench.trial --role vn-quantity-surveyor` |
| Lệnh Hub ← tên tệp đối số | `qs_period_review` ← `vn-quantity-surveyor` · `progress_quantity_track` ← `pc-progress` |

<!-- ROUTE-TRIAL -->
- **Câu khác cho việc đã có** · “Tính khối lượng kỳ này từ biên bản nghiệm thu và số đã tính kỳ trước.” → chọn `qs_period_review`.
- **Câu giao việc bổ sung** · “Cấu kiện 12 m³ đổi thành hai GUID, tách phần đổi mã khỏi khối lượng phát sinh.” → chọn `qs_period_review` với `source_id` của hồ sơ `review-r14-v1`.
<!-- /ROUTE-TRIAL -->

Đã đối chiếu khối lượng kỳ và tách phần chờ biên bản. So theo mã đối tượng đơn lẻ chưa giải thích được phần nào chuyển mã, phần nào thực sự phát sinh.

Đã kiểm trên dữ liệu mẫu với [`qs-period-review`](../skills/qs-period-review/SKILL.md) và `qs_period_review`. [Đối chứng ngoại tuyến và điều kiện thử tại đơn vị](acceptance-35.md).

- **Đầu vào và cách làm** · Nhận BOQ, vị trí, hai lần trích, GUID cũ và mới, bảng chuyển mã do thiết kế xác nhận, đơn vị và lũy kế kỳ trước. Dùng `qto_diff` để tìm phần thay đổi rồi đối chiếu bảo toàn khối lượng từng nhóm.
- **Tình huống cần đối chiếu** · 12 m³ tách thành 5 và 7 m³ thì tăng 0. Thêm 2 m³ độc lập thì tăng 2 m³. Thiếu ánh xạ cho hai phần tách thì giữ nhóm 12 m³ chờ, không cộng lại với kỳ trước và không chặn 2 m³ độc lập.
- **Bàn giao** · Giao bảng chuyển mã và bảng giải trình chênh lệch cho chủ trì thiết kế, trưởng QS và hợp đồng. Tách khối lượng thiết kế, nghiệm thu và đề nghị thanh toán.
- **Thử tại đơn vị** · Lấy hai lần xuất khối lượng từ mô hình hoặc bảng đo bóc, kèm trích bản vẽ và lũy kế QS đã kiểm riêng. So một nhóm gộp, một nhóm tách và một cấu kiện chỉ đổi mã.
<!-- /AUDIT26 -->

<a id="r15"></a>

## 15. [Chuyên viên hợp đồng và thanh quyết toán](../skills/vn-contract-claims/SKILL.md)

“Đối chiếu số liệu kỳ 5 với kỳ 4 và tách các phát sinh chưa duyệt.”

1. Nhận hợp đồng, phụ lục, xác nhận khối lượng, sổ tạm ứng và chứng từ thực nhận. Ghép theo mã hợp đồng, kỳ, mã sự kiện và phiên bản điều khoản.
2. Trên bảng tính, lấy chênh lệch hai kỳ lũy kế đã xác nhận. Ghi riêng thu hồi, giữ lại, điều chỉnh có căn cứ và số thực nhận, cùng đơn vị VND.
3. Phát sinh chưa duyệt để ở sổ riêng. Thiếu căn cứ về thời hạn thì để trống hạn và chuyển pháp chế kiểm tra.

**Đã có** `records_check` kiểm sổ. Dùng thêm `contract-period-review`.

```powershell
& $py -B -m servers.local @hub call contract_period_review '@.qa/roles-demo/requests/vn-contract-claims.json'
```

**Bàn giao** `doi-chieu-hop-dong.xlsx` ghi kỳ, giá trị tăng, giảm trừ, số đề nghị, thực nhận và khoản chờ. Lũy kế 2.400 − 1.900 = 500 triệu đồng. Trừ thu hồi tạm ứng 60 triệu và giữ lại 25 triệu còn 415 triệu trước thuế. Tách 80 triệu chờ ngoài lũy kế. Trưởng QS và kế toán kiểm trước khi chuyển bộ phận hợp đồng.

**Lập hồ sơ sự kiện.** Dùng Excel sắp xếp chỉ thị, nhật ký và thư phản hồi theo ngày, dẫn tới từng trang PDF liên quan. Nếu thiếu ngày nhận chỉ thị, hỏi điều phối viên về phiếu chuyển. Giao bảng diễn biến cho kỹ sư tiến độ và trưởng bộ phận hợp đồng.

<!-- AUDIT26-15 -->
<a id="audit-15"></a>
### R15 · Hợp đồng và thanh quyết toán · Truy sự kiện, thông báo và phản hồi hợp đồng

<!-- completed-R15 -->
**Đã có trong v0.32.0** · [Mẫu và hợp đồng](payment-evidence.md) · [Cách xem bốn ca](assignments.md). Dùng `contract_event_trace` với hồ sơ `review-r15-v1`. Các mô tả ở mốc v0.26.0 phía dưới được giữ để đối chiếu.

```powershell
& $py -B -X utf8 -m examples.workbench.assignments --role R15 --output .qa/R15-kiem
& $py -B -m servers.local @hub call contract_event_trace '@.qa/roles-demo/requests/more-r15.json'
```


[Quy trình và mẫu](#r15) · [Cách đọc danh mục và chạy lệnh](../ROADMAP.md#role-commands) · [Kế hoạch 0.32.0](history/implementation-027-035.md#v0-32)

| Đã có ở v0.26.0 | Ngoài [phần dùng chung](../ROADMAP.md#role-commands) |
|---|---|
| Skill theo nghề và nghiệp vụ | [`vn-contract-claims`](../skills/vn-contract-claims/SKILL.md) · [`contract-period-review`](../skills/contract-period-review/SKILL.md) |
| Tool trong [hồ sơ nghề](../skills/vn-contract-claims/skill.json) | Đọc · `contract_period_review`, `cost_report`, `qto_diff`, `schedule_cpm` |
| Chạy bài chính | `& $py -B -m examples.workbench.trial --role vn-contract-claims` |
| Lệnh Hub ← tên tệp đối số | `contract_period_review` ← `vn-contract-claims` · `schedule_cpm` ← `vn-planning-engineer-cpm` |

<!-- ROUTE-TRIAL -->
- **Câu khác cho việc đã có** · “Tính số tiền đề nghị đợt này sau thu hồi tạm ứng và tách số thực nhận.” → chọn `contract_period_review`.
- **Câu giao việc bổ sung** · “Lập dòng thời gian thông báo thay đổi từ chỉ thị và biên nhận của từng sự kiện.” → chọn `contract_event_trace` với `source_id` của hồ sơ `review-r15-v1`.
<!-- /ROUTE-TRIAL -->

Đã tách đề nghị 415 triệu đồng khỏi chứng từ 200 triệu đồng. Còn thiếu dòng thời gian độc lập cho chỉ thị thay đổi, thông báo và hồ sơ ảnh hưởng tiến độ.

Đã kiểm trên dữ liệu mẫu với [`contract-event-trace`](../skills/contract-event-trace/SKILL.md) và `contract_event_trace`. [Đối chứng ngoại tuyến và điều kiện thử tại đơn vị](acceptance-35.md).

- **Đầu vào và cách làm** · Nối mã sự kiện với chỉ thị, trang nguồn, biên nhận, nhật ký, phản hồi, lịch và quy tắc thời gian do người quản lý hợp đồng cấp. Phân biệt ngày phát hành, ngày nhận và ngày ghi sổ.
- **Tình huống cần đối chiếu** · Ba chỉ thị có ngày phát hành, chỉ hai có biên nhận. Chỉ hai được tính khoảng thời gian. Theo quy ước mẫu dùng chênh ngày lịch, nhận 02/07, phản hồi 05/07 là 3 ngày. Chưa có ngày nhận thì để trống.
- **Bàn giao** · Giao bảng sự kiện và danh sách thiếu chứng từ cho trưởng hợp đồng, điều phối và tiến độ. Không tự xác lập quyền bồi hoàn, kết luận thời hạn pháp lý hay cộng vào giá trị được duyệt.
- **Thử tại đơn vị** · Chọn bộ hồ sơ đã ẩn thông tin nhạy cảm có chỉ thị, phiếu chuyển và phản hồi bằng hai kênh. Người phụ trách hợp đồng đánh dấu trước chứng cứ xác nhận ngày nhận và lịch áp dụng.
<!-- /AUDIT26 -->

<a id="r16"></a>

## 16. [Kế toán công trường](../skills/vn-site-accountant/SKILL.md)

“Rà số dư tạm ứng TU-08 cuối kỳ và liệt kê chứng từ còn thiếu.”

1. Nhận sổ ứng, phiếu chi, chứng từ đã duyệt, bảng kê đang chờ và phiếu nộp lại. Chốt kỳ, mã công trình, mã chi phí, mã ứng và đối tượng nhận.
2. Trong Excel, lọc trùng hóa đơn theo mã số thuế bên bán, ký hiệu và số hóa đơn. Tính dư đầu cộng ứng mới, trừ số đã duyệt và tiền nộp lại có chứng từ.
3. Gặp chứng từ trùng thì tách ra kiểm. Chứng từ thiếu xác nhận vẫn ở nhóm chờ, chưa giảm số dư.

**Đã có** `records_check` kiểm sổ. Dùng thêm `site-advance-review`.

```powershell
& $py -B -m servers.local @hub call site_advance_review '@.qa/roles-demo/requests/vn-site-accountant.json'
```

**Bàn giao** `doi-chieu-tam-ung.xlsx` ghi mã ứng, số chứng từ, đã duyệt, nộp lại, số dư, chờ và chưa giải trình. Mẫu 0 + 30 − 21 − 4 = 5 triệu đồng, gồm 3 triệu chờ và 2 triệu chưa giải trình. Thủ quỹ đối chiếu phiếu, kế toán trưởng kiểm kết quả.

**Đối chiếu chi phí vật tư.** Dùng Power Query ghép các bảng xuất từ phần mềm kế toán và kho theo đơn mua, dòng hàng và phiếu nhập. Nếu hóa đơn gộp nhiều lần giao mà thiếu bảng kê, hỏi bộ phận mua hàng. Giao kế toán tổng hợp danh sách chênh lệch và hàng đã nhận chưa có hóa đơn.

<!-- AUDIT26-16 -->
<a id="audit-16"></a>
### R16 · Kế toán công trường · Đối chiếu hóa đơn gộp với đơn mua và phiếu nhập

<!-- completed-R16 -->
**Đã có trong v0.32.0** · [Mẫu và hợp đồng](payment-evidence.md) · [Cách xem bốn ca](assignments.md). Dùng `material_invoice_reconcile` với hồ sơ `review-r16-v1`. Các mô tả ở mốc v0.26.0 phía dưới được giữ để đối chiếu.

```powershell
& $py -B -X utf8 -m examples.workbench.assignments --role R16 --output .qa/R16-kiem
& $py -B -m servers.local @hub call material_invoice_reconcile '@.qa/roles-demo/requests/more-r16.json'
```


[Quy trình và mẫu](#r16) · [Cách đọc danh mục và chạy lệnh](../ROADMAP.md#role-commands) · [Kế hoạch 0.32.0](history/implementation-027-035.md#v0-32)

| Đã có ở v0.26.0 | Ngoài [phần dùng chung](../ROADMAP.md#role-commands) |
|---|---|
| Skill theo nghề và nghiệp vụ | [`vn-site-accountant`](../skills/vn-site-accountant/SKILL.md) · [`site-advance-review`](../skills/site-advance-review/SKILL.md) |
| Tool trong [hồ sơ nghề](../skills/vn-site-accountant/skill.json) | Đọc · `cost_report`, `site_advance_review` |
| Chạy bài chính | `& $py -B -m examples.workbench.trial --role vn-site-accountant` |
| Lệnh Hub ← tên tệp đối số | `site_advance_review` ← `vn-site-accountant` |

<!-- ROUTE-TRIAL -->
- **Câu khác cho việc đã có** · “Đối chiếu số còn phải hoàn của khoản tạm ứng TU-08.” → chọn `site_advance_review`.
- **Câu giao việc bổ sung** · “Ghép hóa đơn gộp hai phiếu nhập với từng dòng đơn mua, còn bao nhiêu chưa phân bổ?” → chọn `material_invoice_reconcile` với `source_id` của hồ sơ `review-r16-v1`.
<!-- /ROUTE-TRIAL -->

Đã so tạm ứng, hoàn ứng và số dư. Chưa kiểm phân bổ một dòng hóa đơn cho nhiều lần nhập hoặc một phiếu nhập cho nhiều hóa đơn.

Đã kiểm trên dữ liệu mẫu với [`invoice-allocation-review`](../skills/invoice-allocation-review/SKILL.md) và `material_invoice_reconcile`. [Đối chứng ngoại tuyến và điều kiện thử tại đơn vị](acceptance-35.md).

- **Đầu vào và cách làm** · Nhận số đơn mua, mã dòng, phiếu nhập, quy cách, đơn vị, dòng hóa đơn và bảng phân bổ. Tách số tiền, khối lượng, chứng từ điều chỉnh và bằng chứng chi. Không suy đã trả từ hóa đơn.
- **Tình huống cần đối chiếu** · Hai phiếu 60 + 40 m, hóa đơn 90 m. Có 10 m chưa ghép. Không có bảng phân bổ thì không tự chọn phiếu thiếu. Có phân bổ 60 + 30 thì còn 10 m ở phiếu thứ hai. Hóa đơn lặp không làm tăng tổng.
- **Bàn giao** · Giao bảng ghép ba bên và dòng chờ cho mua hàng, thủ kho và kế toán tổng hợp. Không hạch toán hoặc lập lệnh chi.
- **Thử tại đơn vị** · Dùng bản trích chỉ đọc từ phần mềm kế toán và kho, ẩn thông tin ngân hàng. Kế toán tổng hợp đối chiếu độc lập một hóa đơn gộp và một chứng từ điều chỉnh giảm ở kỳ sau.
<!-- /AUDIT26 -->

<a id="r17"></a>

## 17. [Chỉ huy trưởng công trường](../skills/vn-site-manager/SKILL.md)

“Lập phiếu giao ban ca sáng cho hai tổ cùng đăng ký khu B tầng 5. Tổ 1 báo xong nhưng chưa có xác nhận bàn giao.”

1. Chốt tầng, trục, ca, tổ phụ trách và công tác. Đối chiếu lịch tuần với bản vẽ đúng phiên bản, phiếu giao mặt bằng, nhật ký và hồ sơ kiểm tra.
2. Lập bảng theo khung giờ, đánh dấu tổ dùng chung mặt bằng hoặc thiết bị. Cuối ca, ghi sản lượng báo làm theo đơn vị từng công tác và mã nghiệm thu tương ứng.
3. Thiếu phiếu bàn giao thì giữ khu vực ở trạng thái chờ. Thiếu mã nghiệm thu thì giữ riêng sản lượng tổ báo.

**Đã có** `planning_lookahead` kiểm lịch và `qa_inspection_dossier` rà hồ sơ nghiệm thu. Dùng thêm `crew-shift-handover`.

```powershell
& $py -B -m servers.local @hub call site_shift_review '@.qa/roles-demo/requests/vn-site-manager.json'
```

**Bàn giao** `giao-ban-ca.xlsx` ghi ca, khu, tổ, công tác, điều kiện thiếu, sản lượng và người nhận. Mẫu phải báo đúng một xung đột và một xác nhận còn thiếu. Đội trưởng, kỹ sư hiện trường và QA/QC kiểm trước khi chỉ huy trưởng xem xét. Phiếu không cấp phép thi công.

**Rà năng suất tuần.** Trong Excel, tổng hợp khối lượng làm mới và giờ công theo tổ, công tác và đơn vị, tách phần làm lại. Thiếu giờ công thì hỏi đội trưởng để bổ sung bảng chấm công trước khi tính năng suất. Giao kỹ sư tiến độ bảng thực hiện và các mũi cần rà lại kế hoạch.

<!-- AUDIT26-17 -->
<a id="audit-17"></a>
### R17 · Chỉ huy trưởng · Phân bổ một biên bản cho nhiều mũi

<!-- completed-R17 -->
**Đã có trong v0.29.0** · [Mẫu và hợp đồng](period-management.md) · [Cách xem bốn ca](assignments.md). Dùng `site_shift_review` với hồ sơ `review-r17-v1`. Các mô tả ở mốc v0.26.0 phía dưới được giữ để đối chiếu.

```powershell
& $py -B -X utf8 -m examples.workbench.assignments --role R17 --output .qa/R17-kiem
```


[Quy trình và mẫu](#r17) · [Cách đọc danh mục và chạy lệnh](../ROADMAP.md#role-commands) · [Kế hoạch 0.29.0](history/implementation-027-035.md#v0-29)

| Đã có ở v0.26.0 | Ngoài [phần dùng chung](../ROADMAP.md#role-commands) |
|---|---|
| Skill theo nghề và nghiệp vụ | [`vn-site-manager`](../skills/vn-site-manager/SKILL.md) · [`crew-shift-handover`](../skills/crew-shift-handover/SKILL.md) · [`planning-lookahead`](../skills/planning-lookahead/SKILL.md) · [`project-controls`](../skills/project-controls/SKILL.md) · [`qa-inspection-dossier`](../skills/qa-inspection-dossier/SKILL.md) · [`wall-lot-review`](../skills/wall-lot-review/SKILL.md) |
| Tool trong [hồ sơ nghề](../skills/vn-site-manager/skill.json) | Đọc · `docs_preflight`, `labor_capacity_review`, `schedule_cpm`, `site_shift_review` |
| Gợi ý bổ sung | Đọc · `planning_lookahead`, `qa_inspection_dossier`, `revit_opening_lot_review`, `revit_wall_lot_review`, `wall_lot_review` |
| Chạy bài chính | `& $py -B -m examples.workbench.trial --role vn-site-manager` |
| Lệnh Hub ← tên tệp đối số | `site_shift_review` ← `vn-site-manager` · `labor_capacity_review` ← `pc-labor` · `planning_lookahead` ← `vn-planning-engineer` · `schedule_cpm` ← `vn-planning-engineer-cpm` |

<!-- ROUTE-TRIAL -->
- **Câu khác cho việc đã có** · “Kiểm tra giao ban đầu ca xem hai tổ dùng cùng khu vực có trùng giờ không.” → chọn `site_shift_review`.
- **Câu giao việc bổ sung** · “Đối chiếu biên bản 50 m² phân cho hai mũi trước khi chốt giao ban.” → chọn `site_shift_review` với `source_id` của hồ sơ `review-r17-v1`.
<!-- /ROUTE-TRIAL -->

Đã so giờ giao ca và các điểm vướng giữa nhiều sổ. Một biên bản phủ nhiều mũi còn cần kiểm tổng phân bổ và phần chưa có căn cứ theo từng khu.

Đã kiểm trên dữ liệu mẫu với [`crew-shift-handover`](../skills/crew-shift-handover/SKILL.md) và `site_shift_review`. [Đối chứng ngoại tuyến và điều kiện thử tại đơn vị](acceptance-35.md).

- **Đầu vào và cách làm** · Nối ca, khu, mã việc, phiếu của tổ, số và dòng biên bản, lần sửa, đơn vị cùng bảng phân bổ đã xác nhận. So cả tổng biên bản và sản lượng từng mũi trước khi lập giao ban.
- **Tình huống cần đối chiếu** · Hai mũi làm 30 và 25 m². Biên bản 50 m² chia 28 + 22 thì còn 2 + 3 = 5 m² chờ. Chia 28 + 23 thì vượt 1 m², giữ toàn nhóm đó. Không lấy số bình quân để sửa.
- **Bàn giao** · Giao bảng theo mũi, phần chờ và yêu cầu xác minh cho kỹ sư thi công, QA/QC và kế hoạch. Chỉ dùng phần có căn cứ khi cập nhật tuần.
- **Thử tại đơn vị** · Lấy sổ giao ban, hai bảng sản lượng và một biên bản có phụ lục theo khu. Chỉ huy trưởng cùng QA/QC tính lại phân bổ trên giấy hoặc Excel trước khi xem kết quả của Hub.
<!-- /AUDIT26 -->

<a id="r18"></a>

## 18. [Kỹ sư quản lý tiến độ](../skills/vn-planning-engineer/SKILL.md)

“Kiểm tra đường găng và lập kế hoạch thi công ngắn hạn.”

1. [Mẫu](../templates/schedule.csv) dùng 480 phút/ngày. A mất 480 phút. Sau A có B (960 phút) và C (480 phút). D (480 phút) sau cả B và C. Quan hệ kết thúc – bắt đầu (FS), độ trễ 0.
2. [Nhập CSV và lịch](project-controls-plan.md#3-lệnh-và-mức-hỗ-trợ). Ghép `schedule_id` với `calendar_id`, `data_date`. Rà vòng lặp, dừng tính nếu thiếu lịch.
3. Đọc `float_min` trong `rows[].detail` và dòng `rule=critical_link`. Chuẩn bị riêng bản cơ sở, lịch, thực tế, ngày chốt và thời lượng còn lại theo ngày làm việc nguyên cho `planning_lookahead`.

Dùng [kiểm tiến độ ngắn hạn](../skills/planning-lookahead/SKILL.md) và [kiểm soát dự án](../skills/project-controls/SKILL.md) để chọn phép tính phù hợp. `schedule_risk` và `schedule_optimize` dùng dữ liệu thử riêng.

```powershell
& $py -B -m servers.local @hub call schedule_import '@.qa/roles-demo/requests/vn-planning-engineer-import.json'
$result = & $py -B -m servers.local @hub call schedule_cpm '@.qa/roles-demo/requests/vn-planning-engineer-cpm.json' | ConvertFrom-Json
$query = @{report_id=$result.report_id; cursor=$null; limit=20} | ConvertTo-Json -Compress
& $py -B -m servers.local @hub call read_report $query
& $py -B -m servers.local @hub call planning_lookahead '@.qa/roles-demo/requests/vn-planning-engineer.json'
```

**Bàn giao** `duong-gang.xlsx` ghi mã việc, WBS, mốc gốc, dự báo và dự trữ. Đường A–B–D dài 1.920 phút, C dự trữ 480 phút, D tính một lần. Hiện trường xác nhận thực tế, PM xem xét.

**Rà phân công tuần tới.** Trong tệp Excel xuất từ MS Project, cộng giờ công theo tổ và ngày rồi so với lịch huy động. Nếu thiếu phân công theo ca, hỏi chỉ huy trưởng về khung giờ của từng tổ. Giao kỹ sư quản lý dự án danh sách ngày thiếu nhân lực kèm mã công việc.

**Lệnh từ đợt 0.22.** Hai công cụ đã được đăng ký để kiểm tra ngoại tuyến. Dùng ở bước 5 của [chuỗi lệnh ngoại tuyến từ nhập tiến độ đến lập báo cáo](project-controls-plan.md#cần-phát-triển), sau khi kiểm bản cập nhật và trước khi lập báo cáo tuần.

```powershell
& $py -B -m servers.local @hub call schedule_risk '@.qa/roles-demo/requests/pc-risk.json'
& $py -B -m servers.local @hub call schedule_optimize '@.qa/roles-demo/requests/pc-options.json'
```

`schedule_id` phải khớp đúng lần sửa mà mô hình rủi ro hoặc bộ ràng buộc tham chiếu. Mẫu rủi ro dùng `net-w30` và mẫu phương án dùng `pkg-w30`. Với `pc-risk.json`, ghi mô hình rủi ro (`risk_model_id`), mốc đích (`milestone_id`), số lần mô phỏng (`trials`) và hạt giống (`seed`) để kiểm tra khả năng tái lập. Thiếu mô hình thì chưa tính xác suất. Với `pc-options.json`, ghi bộ ràng buộc (`constraints_id`) và mục tiêu (`objective`). Nếu không có phương án khả thi, báo rõ cho PM, giữ nguyên lịch gốc.

<!-- AUDIT26-18 -->
<a id="audit-18"></a>
### R18 · Kỹ sư tiến độ và kiểm soát dự án · Chốt hai tuần liên tiếp từ MS Project và Excel

<!-- completed-R18 -->
**Đã có trong v0.29.0** · [Mẫu và hợp đồng](period-controls.md) · [Cách xem bốn ca](assignments.md). Dùng `project_controls_reconcile_periods` với hồ sơ `review-r18-v1`. Các mô tả ở mốc v0.26.0 phía dưới được giữ để đối chiếu.

```powershell
& $py -B -X utf8 -m examples.workbench.assignments --role R18 --output .qa/R18-kiem
& $py -B -m servers.local @hub call project_controls_reconcile_periods '@.qa/roles-demo/requests/more-r18.json'
```


[Quy trình và mẫu](#r18) · [Cách đọc danh mục và chạy lệnh](../ROADMAP.md#role-commands) · [Kế hoạch 0.29.0](history/implementation-027-035.md#v0-29)

| Đã có ở v0.26.0 | Ngoài [phần dùng chung](../ROADMAP.md#role-commands) |
|---|---|
| Skill theo nghề và nghiệp vụ | [`vn-planning-engineer`](../skills/vn-planning-engineer/SKILL.md) · [`project-controls`](../skills/project-controls/SKILL.md) · [`concrete-review`](../skills/concrete-review/SKILL.md) · [`planning-lookahead`](../skills/planning-lookahead/SKILL.md) · [`wall-lot-review`](../skills/wall-lot-review/SKILL.md) · [`live-navisworks`](../skills/live-navisworks/SKILL.md) |
| Tool trong [hồ sơ nghề](../skills/vn-planning-engineer/skill.json) | Đọc · `bim_link_4d5d`, `labor_capacity_review`, `progress_quantity_track`, `project_controls_report`, `project_schedule_import`, `schedule_cpm`, `schedule_import`, `schedule_optimize`, `schedule_risk`, `schedule_update_review` |
| Gợi ý bổ sung | Đọc · `planning_lookahead`, `revit_concrete_review`, `revit_opening_lot_review`, `revit_wall_lot_review`, `wall_lot_review`<br>Cần kết nối · `native_status`, `navis_read` |
| Chạy bài chính | `& $py -B -m examples.workbench.trial --role vn-planning-engineer` |
| Lệnh Hub ← tên tệp đối số | `progress_quantity_track` ← `pc-progress` · `labor_capacity_review` ← `pc-labor` · `planning_lookahead` ← `vn-planning-engineer` · `project_controls_report` ← `pc-report` · `project_schedule_import` ← `pc-import` · `schedule_cpm` ← `vn-planning-engineer-cpm` · `schedule_import` ← `vn-planning-engineer-import` · `schedule_optimize` ← `pc-options` · `schedule_risk` ← `pc-risk` · `schedule_update_review` ← `pc-forecast` |

<!-- ROUTE-TRIAL -->
- **Câu khác cho việc đã có** · “So tiến độ tuần theo từng mũi giữa kế hoạch, thực hiện và nghiệm thu.” → hỏi hồ sơ cho sổ chung `records`.
- **Câu giao việc bổ sung** · “So hai lần chốt tiến độ W30 W31 theo TaskUID, UID thay đổi.” → chọn `project_controls_reconcile_periods` với `source_id` của hồ sơ `review-r18-v1`.
<!-- /ROUTE-TRIAL -->

Đã tách kế hoạch 650, đã làm 600 và nghiệm thu 540 m². Năm lệnh theo tuần cần dữ liệu từ đầu công việc. Chưa tự nối phần phát sinh với bản chốt trước hoặc giải thích đổi TaskUID.

Đã kiểm trên dữ liệu mẫu với [`project-period-review`](../skills/project-period-review/SKILL.md) và `project_controls_reconcile_periods`. [Đối chứng ngoại tuyến và điều kiện thử tại đơn vị](acceptance-35.md).

- **Đầu vào và cách làm** · Nhận hai bản chốt, BaselineID, TaskUID, WBS, BOQ, lịch, bảng chuyển mã, sản lượng, biên bản và giờ công. Khai rõ đầu vào là toàn lịch sử hay phần phát sinh. Tách sửa hồi tố khỏi việc mới. Xem [quy trình nhiều kỳ](project-controls-plan.md#period-audit).
- **Tình huống cần đối chiếu** · Phạm vi 1.000 m². W30 đã làm 600, nghiệm thu 540. W31 thêm 100 và 90 thì lũy kế 700 và 630 m², còn 300, chờ nghiệm thu 70. Nhập lại phiếu không tăng tổng. Đổi UID thiếu bảng nối thì giữ dòng liên quan.
- **Bàn giao** · Giao bảng đối chiếu hai kỳ, biểu đồ nhân lực và phương án có căn cứ cho kỹ sư QLDA và PM. Ghi cả công việc trễ hơn và đỉnh nhân lực thấp hơn nếu có đánh đổi.
- **Thử tại đơn vị** · So bản xuất từ bản sao MS Project với hai sổ tuần Excel đã chốt. Người lập tiến độ chỉ trước các dòng đổi lịch, UID và ngày hoàn thành. So thêm năng suất từ bảng công và sản lượng thực đã xác nhận.
<!-- /AUDIT26 -->

<a id="r19"></a>

## 19. [Điều phối dự án](../skills/vn-project-coordinator/SKILL.md)

“Kiểm tra phản hồi cho phiếu yêu cầu làm rõ RFI-17 trước khi chốt báo cáo tuần.”

1. Nhận sổ RFI, phiếu chuyển, phản hồi và biên bản họp. Ghép theo mã hồ sơ, lần phát hành, bộ môn và mã phiếu chuyển. Ghi ngày nhận, người trả lời và mốc ảnh hưởng.
2. Trong Excel, giữ từng phiên bản thành một dòng. Đối chiếu nội dung thay đổi với phản hồi cùng phiên bản. Tách ý kiến thảo luận khỏi quyết định đã xác nhận.
3. Nếu phản hồi thuộc phiên bản cũ, giữ bản mới mở. Thiếu quy tắc tính hạn thì để trống hạn hợp đồng.

**Đã có** `docs_build_register` lập danh mục bản vẽ liên quan. Dùng thêm `rfi-revision-review`.

```powershell
& $py -B -m servers.local @hub call rfi_revision_review '@.qa/roles-demo/requests/vn-project-coordinator.json'
```

**Bàn giao** `theo-doi-rfi.xlsx` ghi mã, phiên bản, phản hồi, trạng thái, đầu mối và mốc bị ảnh hưởng. Mẫu RFI-17 giữ phản hồi R02 và đúng một dòng mở R03 do đổi cao độ. Chủ trì thiết kế kiểm nội dung, trưởng nhóm kiểm luồng chuyển, kế hoạch nhận mốc ảnh hưởng.

**Theo dõi quyết định sau họp.** Lọc các việc chưa đóng trong Excel, so từng mã việc với biên bản họp PDF và tài liệu xác nhận kết quả. Nếu chưa rõ ai nhận việc, hỏi chủ trì cuộc họp. Giao trưởng nhóm danh sách quyết định còn chờ kèm hạn và người phụ trách.

<!-- AUDIT26-19 -->
<a id="audit-19"></a>
### R19 · Điều phối dự án · Theo việc sau họp độc lập với phản hồi RFI

<!-- completed-R19 -->
**Đã có trong v0.29.0** · [Mẫu và hợp đồng](period-management.md) · [Cách xem bốn ca](assignments.md). Dùng `rfi_revision_review` với hồ sơ `review-r19-v1`. Các mô tả ở mốc v0.26.0 phía dưới được giữ để đối chiếu.

```powershell
& $py -B -X utf8 -m examples.workbench.assignments --role R19 --output .qa/R19-kiem
```


[Quy trình và mẫu](#r19) · [Cách đọc danh mục và chạy lệnh](../ROADMAP.md#role-commands) · [Kế hoạch 0.29.0](history/implementation-027-035.md#v0-29)

| Đã có ở v0.26.0 | Ngoài [phần dùng chung](../ROADMAP.md#role-commands) |
|---|---|
| Skill theo nghề và nghiệp vụ | [`vn-project-coordinator`](../skills/vn-project-coordinator/SKILL.md) · [`rfi-revision-review`](../skills/rfi-revision-review/SKILL.md) · [`planning-lookahead`](../skills/planning-lookahead/SKILL.md) · [`project-controls`](../skills/project-controls/SKILL.md) |
| Tool trong [hồ sơ nghề](../skills/vn-project-coordinator/skill.json) | Đọc · `cde_check_delivery`, `cde_reconcile_delivery`, `docs_build_register`, `labor_capacity_review`, `progress_quantity_track`, `project_controls_report`, `project_schedule_import`, `rfi_revision_review`, `schedule_optimize`, `schedule_risk`, `schedule_update_review`<br>Lập và duyệt · `bcf_propose_topics` |
| Gợi ý bổ sung | Đọc · `planning_lookahead` |
| Chạy bài chính | `& $py -B -m examples.workbench.trial --role vn-project-coordinator` |
| Lệnh Hub ← tên tệp đối số | `rfi_revision_review` ← `vn-project-coordinator` · `cde_check_delivery` ← `vn-bim-manager` · `labor_capacity_review` ← `pc-labor` · `planning_lookahead` ← `vn-planning-engineer` · `progress_quantity_track` ← `pc-progress` · `project_controls_report` ← `pc-report` · `project_schedule_import` ← `pc-import` · `schedule_optimize` ← `pc-options` · `schedule_risk` ← `pc-risk` · `schedule_update_review` ← `pc-forecast` |

<!-- ROUTE-TRIAL -->
- **Câu khác cho việc đã có** · “Rà các yêu cầu làm rõ còn mở theo lần phát hành bản vẽ.” → về bước nhận việc `onboarding_step`.
- **Câu giao việc bổ sung** · “RFI đã trả lời nhưng còn việc nào của cuộc họp tuần trước chưa hoàn thành?” → chọn `rfi_revision_review` với `source_id` của hồ sơ `review-r19-v1`.
<!-- /ROUTE-TRIAL -->

Đã gắn RFI với đúng lần sửa và nhận ra phản hồi dành cho bản cũ. Một phản hồi chưa chứng minh tất cả đầu việc sau họp đã hoàn thành.

Đã kiểm trên dữ liệu mẫu với [`rfi-revision-review`](../skills/rfi-revision-review/SKILL.md) và `rfi_revision_review`. [Đối chứng ngoại tuyến và điều kiện thử tại đơn vị](acceptance-35.md).

- **Đầu vào và cách làm** · Nhập biên bản họp, dòng quyết định, mã RFI, phiên bản bản vẽ, việc phụ thuộc, người nhận, hạn và bằng chứng hoàn thành. Liên kết nhiều việc với một phản hồi. Giữ dấu vết khi đổi người nhận.
- **Tình huống cần đối chiếu** · Ba việc cùng một RFI đã phản hồi. Một việc đủ chứng cứ, một quá hạn và một thiếu người nhận. Còn 2 việc mở. Đổi bản vẽ chỉ báo lại việc thực sự chịu ảnh hưởng.
- **Bàn giao** · Giao sổ hành động và danh sách cần quyết định cho chủ trì họp, trưởng điều phối và từng người nhận. Không tự đóng RFI hoặc gửi nhắc ra ngoài.
- **Thử tại đơn vị** · Lấy hai biên bản họp liên tiếp, sổ RFI và phiếu chuyển hồ sơ. Đầu mối cuộc họp lập trước danh sách việc còn mở, kể cả việc đã đổi người phụ trách hoặc đổi hạn.
<!-- /AUDIT26 -->

<a id="r20"></a>

## 20. [Giám đốc dự án](../skills/vn-project-manager/SKILL.md)

“Cập nhật dự báo chi phí gói A cho cuộc họp tuần và tách các khoản đang chờ.”

1. Chốt ngày báo cáo. Ghép ngân sách đã duyệt, thực tế, ước tính phần còn lại, phát sinh và tiến độ theo gói, WBS, mã chi phí và cơ sở giá.
2. Lập hai cột trong Excel. Cột cơ sở cộng thực tế với chi phí còn lại. Cột kịch bản cộng thêm phần chờ chưa tính. Gắn từng việc cần quyết định với người phụ trách và hạn.
3. Khác ngày chốt thì chưa gộp gói. Khoản chờ trùng cam kết đã tính thì đánh dấu để kiểm, không cộng lần nữa.

**Đã có** `bim_link_4d5d` đối chiếu liên kết tiến độ và BOQ. Dùng thêm `project-forecast-review`.

```powershell
& $py -B -m servers.local @hub call project_forecast_review '@.qa/roles-demo/requests/vn-project-manager.json'
```

**Bàn giao** `du-bao-goi-thau.xlsx` ghi ngân sách, dự báo, chênh lệch, phát sinh chờ và hạn quyết định. Mẫu có ngân sách 10 tỷ đồng. Dự báo 6 + 4,5 = 10,5 tỷ đồng, vượt 0,5 tỷ. Thêm 0,3 tỷ chưa duyệt thành 10,8 tỷ. QS, kế toán và kế hoạch xác minh trước khi PM trình.

**Chuẩn bị họp điều hành.** Trong Excel, ghép các mốc trễ từ bản xuất MS Project với sổ vướng mắc theo mã công việc và khu vực, sắp xếp theo hạn cần quyết định. Nếu thiếu ngày bàn giao mặt bằng, hỏi chỉ huy trưởng. Trình người có thẩm quyền bảng phương án, mốc chịu ảnh hưởng và việc cần quyết định.

<!-- AUDIT26-20 -->
<a id="audit-20"></a>
### R20 · Giám đốc dự án · Giải trình biến động dự báo giữa hai kỳ

<!-- completed-R20 -->
**Đã có trong v0.29.0** · [Mẫu và hợp đồng](period-management.md) · [Cách xem bốn ca](assignments.md). Dùng `project_forecast_review` với hồ sơ `review-r20-v1`. Các mô tả ở mốc v0.26.0 phía dưới được giữ để đối chiếu.

```powershell
& $py -B -X utf8 -m examples.workbench.assignments --role R20 --output .qa/R20-kiem
```


[Quy trình và mẫu](#r20) · [Cách đọc danh mục và chạy lệnh](../ROADMAP.md#role-commands) · [Kế hoạch 0.29.0](history/implementation-027-035.md#v0-29)

| Đã có ở v0.26.0 | Ngoài [phần dùng chung](../ROADMAP.md#role-commands) |
|---|---|
| Skill theo nghề và nghiệp vụ | [`vn-project-manager`](../skills/vn-project-manager/SKILL.md) · [`project-forecast-review`](../skills/project-forecast-review/SKILL.md) · [`planning-lookahead`](../skills/planning-lookahead/SKILL.md) · [`project-controls`](../skills/project-controls/SKILL.md) · [`wall-lot-review`](../skills/wall-lot-review/SKILL.md) |
| Tool trong [hồ sơ nghề](../skills/vn-project-manager/skill.json) | Đọc · `bim_link_4d5d`, `cde_check_delivery`, `cde_reconcile_delivery`, `cost_estimate`, `labor_capacity_review`, `progress_quantity_track`, `project_controls_report`, `project_forecast_review`, `project_schedule_import`, `schedule_cpm`, `schedule_optimize`, `schedule_risk`, `schedule_update_review` |
| Gợi ý bổ sung | Đọc · `planning_lookahead`, `revit_opening_lot_review`, `revit_wall_lot_review`, `wall_lot_review` |
| Chạy bài chính | `& $py -B -m examples.workbench.trial --role vn-project-manager` |
| Lệnh Hub ← tên tệp đối số | `project_forecast_review` ← `vn-project-manager` · `cde_check_delivery` ← `vn-bim-manager` · `labor_capacity_review` ← `pc-labor` · `planning_lookahead` ← `vn-planning-engineer` · `progress_quantity_track` ← `pc-progress` · `project_controls_report` ← `pc-report` · `project_schedule_import` ← `pc-import` · `schedule_cpm` ← `vn-planning-engineer-cpm` · `schedule_optimize` ← `pc-options` · `schedule_risk` ← `pc-risk` · `schedule_update_review` ← `pc-forecast` |

<!-- ROUTE-TRIAL -->
- **Câu khác cho việc đã có** · “Tính dự báo chi phí cuối dự án và so với phương án có phát sinh.” → chọn `project_forecast_review`.
- **Câu giao việc bổ sung** · “Giải trình thay đổi dự báo chi phí từ K5 sang K6, tách khoản chuyển nhóm.” → chọn `project_forecast_review` với `source_id` của hồ sơ `review-r20-v1`.
<!-- /ROUTE-TRIAL -->

Đã tách dự báo cơ sở 10,5 tỷ khỏi kịch bản 10,8 tỷ đồng. Cần chỉ ra phần tăng thực, phần chuyển nhóm và số chưa giải trình giữa hai lần họp.

Đã kiểm trên dữ liệu mẫu với [`project-forecast-review`](../skills/project-forecast-review/SKILL.md) và `project_forecast_review`. [Đối chứng ngoại tuyến và điều kiện thử tại đơn vị](acceptance-35.md).

- **Đầu vào và cách làm** · Nối hai bảng chốt cùng gói, WBS, mã chi phí, cam kết, chi phí thực tế và dự tính còn lại. Giữ đồng tiền, cơ sở giá và thời điểm. Dẫn chứng từ cho từng khoản chuyển nhóm, so riêng các kịch bản.
- **Tình huống cần đối chiếu** · K5 thực tế 6 + còn lại 4,5 = 10,5 tỷ đồng. K6 chuyển 0,5 sang thực tế thì 6,5 + 4 vẫn bằng 10,5. Nếu sau đó phát sinh thêm 0,2 ở phần còn lại, chỉ báo tăng 0,2 tỷ đồng.
- **Bàn giao** · Giao bảng biến động, dòng chưa giải trình và phương án cần quyết định cho PM sau khi QS và kế toán trưởng đối chiếu. Không đồng nhất chi phí với số đã chi.
- **Thử tại đơn vị** · Chọn hai bản dự báo tháng và sổ cam kết đã ẩn giá nhạy cảm hoặc dùng giá thay thế nhất quán. PM và QS giải trình riêng từng dòng chuyển nhóm trước khi so với báo cáo.
<!-- /AUDIT26 -->

<a id="r32"></a>

## 32. [Chuyên viên pháp lý dự án và hồ sơ giấy phép xây dựng](../skills/vn-permit-specialist/SKILL.md)

“Đối chiếu diện tích sàn khối A trên đơn và bản vẽ KT-01 theo phiếu yêu cầu bổ sung.”

1. Nhận danh mục thủ tục kèm nguồn và ngày tra cứu, đơn, bảng chỉ tiêu, phiếu tiếp nhận và yêu cầu bổ sung.
2. Lập bảng theo mã thủ tục, khối nhà, thành phần, số văn bản và phiên bản. So cùng phạm vi và đơn vị. Ghi cả hai giá trị, số trang và người phụ trách.
3. Nếu nguồn chưa rõ hiệu lực, chuyển pháp chế xác minh. Nếu diện tích lệch, giữ yêu cầu mở đến khi có tài liệu giải trình.

**Đã có** `docs_build_register` kiểm danh mục bản vẽ. Dùng thêm `permit-dossier-review`.

```powershell
& $py -B -m servers.local @hub call permit_dossier_review '@.qa/roles-demo/requests/vn-permit-specialist.json'
```

**Bàn giao** `ho-so-bo-sung.xlsx` ghi mã biên nhận, lần sửa, chỉ tiêu, sai lệch, hạn và bằng chứng xử lý. Đơn 4.820 m² so với KT-01 lần 3 ghi 4.880 m² phải báo một sai lệch 60 m². Thiết kế kiểm phép cộng, pháp chế rà căn cứ. Không tự kết luận đủ điều kiện cấp phép.

**Theo dõi đợt nộp bổ sung.** Lọc theo mã biên nhận trong Excel, so từng mục yêu cầu với danh sách tệp trên phiếu tiếp nhận PDF. Nếu thiếu bản xác nhận nộp lại, hỏi người phụ trách nộp hồ sơ. Giao trưởng nhóm pháp lý danh sách mục còn mở và ngày hẹn ghi trên phiếu.

<!-- AUDIT26-32 -->
<a id="audit-32"></a>
### R32 · Chuyên viên hồ sơ giấy phép · Theo từng vòng bổ sung hồ sơ cùng chỉ tiêu

<!-- completed-R32 -->
**Đã có trong v0.34.0** · [Mẫu và hợp đồng](permit-operations.md) · [Cách xem bốn ca](assignments.md). Dùng `permit_dossier_review` với hồ sơ `review-r32-v1`. Các mô tả ở mốc v0.26.0 phía dưới được giữ để đối chiếu.

```powershell
& $py -B -X utf8 -m examples.workbench.assignments --role R32 --output .qa/R32-kiem
```


[Quy trình và mẫu](#r32) · [Cách đọc danh mục và chạy lệnh](../ROADMAP.md#role-commands) · [Kế hoạch 0.34.0](history/implementation-027-035.md#v0-34)

| Đã có ở v0.26.0 | Ngoài [phần dùng chung](../ROADMAP.md#role-commands) |
|---|---|
| Skill theo nghề và nghiệp vụ | [`vn-permit-specialist`](../skills/vn-permit-specialist/SKILL.md) · [`permit-dossier-review`](../skills/permit-dossier-review/SKILL.md) |
| Tool trong [hồ sơ nghề](../skills/vn-permit-specialist/skill.json) | Đọc · `cde_check_delivery`, `docs_build_register`, `permit_dossier_review` |
| Chạy bài chính | `& $py -B -m examples.workbench.trial --role vn-permit-specialist` |
| Lệnh Hub ← tên tệp đối số | `permit_dossier_review` ← `vn-permit-specialist` · `cde_check_delivery` ← `vn-bim-manager` |

<!-- ROUTE-TRIAL -->
- **Câu khác cho việc đã có** · “Diện tích trên đơn xin phép có khớp bản vẽ KT-01 lần sửa R03 không?” → chọn `permit_dossier_review`.
- **Câu giao việc bổ sung** · “Vòng bổ sung thứ hai đã có biên nhận đúng tờ KT-01 R04 chưa?” → chọn `permit_dossier_review` với `source_id` của hồ sơ `review-r32-v1`.
<!-- /ROUTE-TRIAL -->

Đã so số liệu trên đơn, bảng chỉ tiêu và bản vẽ. Hết chênh diện tích chưa chứng minh phản hồi đã đến đúng vòng yêu cầu bổ sung.

Đã kiểm trên dữ liệu mẫu với [`permit-dossier-review`](../skills/permit-dossier-review/SKILL.md) và `permit_dossier_review`. [Đối chứng ngoại tuyến và điều kiện thử tại đơn vị](acceptance-35.md).

- **Đầu vào và cách làm** · Nối mã hồ sơ, địa điểm, khối, chỉ tiêu, yêu cầu, vòng, lần sửa tờ, phản hồi và biên nhận. Dùng danh mục và căn cứ do người phụ trách xác minh theo thời điểm. Không tự suy thời hạn.
- **Tình huống cần đối chiếu** · KT-01 R03 đã có biên nhận. R04 khớp 4.820 m² nhưng chưa có biên nhận của vòng hai. Chênh diện tích bằng 0, vẫn còn một vòng chờ. Nộp lại cùng bản trích R03 không được xóa việc của R04.
- **Bàn giao** · Giao bảng lịch sử bổ sung, tờ cần xác nhận và danh sách câu hỏi cho người phụ trách hồ sơ, pháp chế và chủ trì kiến trúc. Không tự nộp đơn hay kết luận đủ điều kiện pháp lý.
- **Thử tại đơn vị** · Chọn hai vòng yêu cầu bổ sung của một hồ sơ đã che thông tin nhận diện. Pháp chế lập bảng yêu cầu còn mở theo biên nhận thực và xác nhận bộ căn cứ dùng cho đúng thời điểm.
<!-- /AUDIT26 -->

<a id="r33"></a>

## 33. [Quản lý vận hành và bảo trì tòa nhà](../skills/vn-facility-manager/SKILL.md)

“Tổng hợp phiếu bảo trì quạt thông gió đến hạn tháng này và lập danh sách chuyển ca.”

1. Nhận sổ tài sản, quy trình bảo trì đã duyệt, phiếu công việc và bằng chứng thực hiện. Ghép mã tài sản, số sê-ri, phòng, hệ thống và mã phiếu.
2. Trong Excel, lọc theo ngày đến hạn trong tháng. So ngày hoàn tất với hạn, tách đúng hạn, hoàn tất trễ và còn mở. Ghi riêng mốc theo giờ chạy nếu có.
3. Mã thiết bị không khớp thì tra lại hồ sơ bàn giao. Thiếu ngày hoàn tất thì chưa tính vào số đã xong.

**Đã có** `bim_handover` kiểm danh mục tài sản theo mẫu CS-FM-1. Dùng thêm `fm-workorder-review`.

```powershell
& $py -B -m servers.local @hub call fm_workorder_review '@.qa/roles-demo/requests/vn-facility-manager.json'
```

**Bàn giao** `bao-tri-thang.xlsx` ghi tài sản, mã phiếu, hạn, ngày hoàn tất, trạng thái và người xử lý. Mẫu có 9/12 phiếu đúng hạn (75%), 1 hoàn tất trễ và 2 quá hạn còn mở. Chuyển đúng 2 phiếu cho trưởng ca kiểm tra, không tự đóng phiếu hay điều khiển thiết bị.

**Tìm lỗi tái diễn.** Trong bảng Excel xuất từ hệ thống quản lý bảo trì, nhóm phiếu sửa chữa theo mã thiết bị và loại lỗi, tách các lần cập nhật cùng một phiếu. Nếu thiếu mã lỗi, hỏi kỹ thuật viên trực ca. Giao trưởng kỹ thuật danh sách thiết bị có nhiều lần báo cùng lỗi kèm lịch sử phiếu.

<!-- AUDIT26-33 -->
<a id="audit-33"></a>
### R33 · Quản lý vận hành và bảo trì · Chuyển tiếp phiếu quá hạn ngoài kỳ báo cáo

<!-- completed-R33 -->
**Đã có trong v0.34.0** · [Mẫu và hợp đồng](permit-operations.md) · [Cách xem bốn ca](assignments.md). Dùng `fm_workorder_review` với hồ sơ `review-r33-v1`. Các mô tả ở mốc v0.26.0 phía dưới được giữ để đối chiếu.

```powershell
& $py -B -X utf8 -m examples.workbench.assignments --role R33 --output .qa/R33-kiem
```


[Quy trình và mẫu](#r33) · [Cách đọc danh mục và chạy lệnh](../ROADMAP.md#role-commands) · [Kế hoạch 0.34.0](history/implementation-027-035.md#v0-34)

| Đã có ở v0.26.0 | Ngoài [phần dùng chung](../ROADMAP.md#role-commands) |
|---|---|
| Skill theo nghề và nghiệp vụ | [`vn-facility-manager`](../skills/vn-facility-manager/SKILL.md) · [`fm-workorder-review`](../skills/fm-workorder-review/SKILL.md) |
| Tool trong [hồ sơ nghề](../skills/vn-facility-manager/skill.json) | Đọc · `bim_handover`, `fm_workorder_review`, `ifc_validate_ids` |
| Chạy bài chính | `& $py -B -m examples.workbench.trial --role vn-facility-manager` |
| Lệnh Hub ← tên tệp đối số | `fm_workorder_review` ← `vn-facility-manager` |

<!-- ROUTE-TRIAL -->
- **Câu khác cho việc đã có** · “Tổng hợp tỷ lệ phiếu bảo trì đúng hạn tháng này và việc phải chuyển ca.” → chọn `fm_workorder_review`.
- **Câu giao việc bổ sung** · “Kiểm các phiếu quá hạn từ tháng trước chưa đóng.” → chọn `fm_workorder_review` với `source_id` của hồ sơ `review-r33-v1`.
<!-- /ROUTE-TRIAL -->

Đã phân loại phiếu đúng hạn, trễ và lỗi lặp. Phiếu còn mở có hạn trước kỳ có thể vắng trong sổ giao ca. Từ 0.27 cần tách ngay phần tồn khỏi tỷ lệ trong kỳ.

Đã kiểm trên dữ liệu mẫu với [`fm-workorder-review`](../skills/fm-workorder-review/SKILL.md) và `fm_workorder_review`. [Đối chứng ngoại tuyến và điều kiện thử tại đơn vị](acceptance-35.md).

- **Đầu vào và cách làm** · Nhận phiếu mở đầu kỳ, thay đổi trạng thái, tài sản, số sê-ri, hạn ngày hoặc giờ máy, phiếu đóng và người nhận ca. Nối bằng mã phiếu, nhóm theo căn cứ đến hạn và giữ cả lịch sử mở lại.
- **Tình huống cần đối chiếu** · Tháng 7 có 11 phiếu đến hạn, 9 đúng hạn = 81,82%. WO-11 trễ trong tháng và WO-12 tồn tháng 6 phải cùng chuyển ca. Khi WO-12 có căn cứ hoàn tất thì còn một phiếu chuyển, mẫu số tháng 7 vẫn 11.
- **Bàn giao** · Giao hai bảng riêng cho trưởng ca và trưởng kỹ thuật, một bảng tỷ lệ trong kỳ và một sổ tồn cần theo tiếp. Không tự đóng phiếu hoặc chỉ đạo vận hành.
- **Thử tại đơn vị** · Lấy hai bản xuất liên tiếp từ phần mềm quản lý bảo trì, sổ trực và phiếu đóng việc. Trưởng ca đếm độc lập phiếu tồn theo mã và tính lại tỷ lệ đúng hạn theo mẫu số từng tháng.
<!-- /AUDIT26 -->
