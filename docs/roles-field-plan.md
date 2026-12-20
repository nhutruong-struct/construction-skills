# Nhận việc tại công trường

<!-- AUDIT26-START -->
**Rà soát v0.26.0** · [Bảng 36 hồ sơ](../ROADMAP.md#role-audit) · [Lệnh dùng chung](../ROADMAP.md#role-commands)

[01 Đội trưởng thi công](#audit-01) · [02 Kỹ sư thi công](#audit-02) · [03 Giám sát và QA/QC](#audit-03) · [04 Kỹ sư an toàn lao động](#audit-04) · [05 Nhân viên vận hành máy](#audit-05) · [06 Thợ cốp pha](#audit-06) · [07 Thợ nề](#audit-07) · [08 Thợ điện nước](#audit-08) · [09 Thợ sắt](#audit-09) · [10 Thợ hàn](#audit-10) · [22 Kỹ sư trắc đạc công trình](#audit-22)

Mỗi mục dưới đây có quy trình mẫu và bảng kiểm kê riêng. Bảng phân biệt lệnh trong hồ sơ nghề với lệnh được gợi ý theo bước. Các thao tác thủ công trong phần hướng dẫn chưa mặc nhiên có lệnh tự động. Hai câu thử ghi kết quả định tuyến hiện tại, trước khi bổ sung chức năng. [Đọc cách kiểm](../ROADMAP.md#role-routing). Phần đề xuất sau bảng dùng số liệu giả định, ngưỡng do bài thử đặt ra và chưa có trong bản đang chạy.
<!-- /AUDIT26-START -->

[Trở về lộ trình](../ROADMAP.md) · 11 vị trí thuộc nhóm Thi công và hiện trường. Số mục theo bảng chung. Tất cả số liệu dưới đây là ví dụ giả định.

## Khi nhận việc

Mỗi mục có hai câu mẫu. Nếu đây là lần đầu giới thiệu nghề, dùng câu đầu với `onboarding_start`. Khi đã biết nghề, dùng ngay câu giao việc với `work_route`, kèm `role_id` trong tiêu đề và `client_tools` thực có. Hai câu có thể nói liền nhau. Nếu người dùng chỉ nêu đầu việc, giữ nguyên lời họ và dùng `role_id` rỗng khi chưa rõ nghề.

Khi còn nhiều khả năng, hỏi một câu về sản phẩm cần giao. Chẳng hạn, với câu hỏi về phiếu vật tư ở mục 03, hỏi “Anh/chị cần rà hồ sơ nghiệm thu, kiểm thẻ kho hay đối chiếu đơn mua?”. Khi đã rõ nghề nhưng thiếu chứng từ, chỉ hỏi về chứng từ còn thiếu.

## Dùng được với phiên bản hiện tại

Mở PowerShell tại thư mục gốc của kho mã. Hai biến dưới đây chỉ khai báo đường dẫn và cấu hình dự án thử.

```powershell
$py='.\.venv\Scripts\python.exe'
& $py -B -m examples.workbench.prepare
$hub=@('--root','.qa/roles-demo','--project','demo-roles','--mode','read_only')
```

Lấy mã nghề trong tiêu đề từng mục thay cho `vn-site-qa-qc`. Lệnh đầu hiển thị hướng dẫn lập nháp, lệnh thứ hai hiển thị mẫu sổ trống. Lệnh cuối chỉ dùng với [sổ QA/QC giả định](../examples/site-handover.csv). Với nghề khác, thay cả mã nghề và tệp CSV theo đúng mẫu của nghề đó.

```powershell
$role='vn-site-qa-qc'
& $py -B -m servers.start $role --step draft
Get-Content -Encoding UTF8 -LiteralPath "skills/$role/templates/ledger.csv"
& $py -B -m servers.ledger $role examples/site-handover.csv --as-of 2026-12-18
```

Sổ mẫu có 3 dòng, 1 dòng thiếu thông tin, 1 quá hạn và 2 đang chờ. Một dòng có thể xuất hiện trong nhiều nhóm. Lệnh kiểm sổ chỉ rà dữ liệu đã nhập. Muốn nhận xét chuyên môn cần đối chiếu phiếu gốc và người phụ trách.

## Thực hành với hồ sơ công trường khi chưa có Hub

Dùng bản sao để ghi chú. Chọn nghề ở cột đầu để xem thêm ví dụ và mẫu dữ liệu thử.

| Vị trí | Tình huống và cách đối chiếu | Câu hỏi cần làm rõ và sản phẩm bàn giao |
|---|---|---|
| [01 · Đội trưởng](#r01) | Một thợ chuyển tổ giữa ca. Lọc bảng chấm công Excel theo ngày và mã thợ, so giờ vào và ra của từng tổ với phiếu điều người. | Nếu hai tổ cùng ghi cả ca, hỏi hai tổ trưởng về giờ chuyển thực tế. Giao bảng giờ công theo tổ, đánh dấu khoảng trùng để kỹ sư phụ trách kiểm. |
| [02 · Kỹ sư thi công](#r02) | Đội thi công và văn phòng giữ hai bản vẽ bố trí ô chờ khác nhau. Mở hai tệp PDF, so số tờ, lần sửa và kích thước tại cùng giao điểm trục, khoanh vị trí khác nhau. | Nếu sổ phát hành chưa ghi bản thay thế, hỏi người quản lý hồ sơ bản nào áp dụng. Giao kỹ sư phụ trách thiết kế dự thảo phiếu yêu cầu làm rõ kèm hai hình trích và danh sách công việc bị ảnh hưởng. |
| [03 · Giám sát và QA/QC](#r03) | Phòng thí nghiệm gửi lại kết quả nén mẫu bê tông. Lọc sổ mẫu Excel theo mã mẫu, ngày lấy và tuổi mẫu, đối chiếu số phiếu và kết quả tính bằng MPa trên hai bản PDF. | Nếu phiếu mới chưa ghi rõ thay thế phiếu nào, hỏi phòng thí nghiệm. Giữ cả hai giá trị và giao trưởng QA/QC danh sách biên bản đã dẫn phiếu cũ. |
| [04 · Kỹ sư HSE](#r04) | Danh sách dự buổi phổ biến đầu ca có 16 dòng nhưng bảng chấm công ghi 15 người. Đối chiếu mã nhân sự trên phiếu giấy với danh sách Excel cùng ca, đánh dấu mã trùng và mã chỉ có ở một bên. | Nếu có người đổi ca, hỏi tổ trưởng thời điểm thay đổi. Giao phụ trách HSE bảng chênh lệch theo mã, chỉ kèm thông tin cần thiết để kiểm tra. |
| [05 · Nhân viên vận hành máy](#r05) | Phiếu cấp nhiên liệu ghi máy MX08 nhưng sổ ca ghi MX06. So số phiếu, ngày giờ, mã máy và số lít trên ảnh phiếu gốc với sổ cấp phát Excel. | Nếu ảnh mờ phần mã máy, hỏi người cấp phát để đối chiếu liên lưu. Giao điều phối cơ giới danh sách phiếu chưa phân bổ, giữ riêng số lít chưa xác minh. |
| [06 · Thợ cốp pha](#r06) | Phiếu cấp phụ kiện ghi 3 hộp chốt, bảng kê lại tính theo cái. So mã phụ kiện trên nhãn hộp với phiếu giấy và ghi riêng quy cách đóng gói của từng mã. | Nếu nhãn không ghi số cái mỗi hộp, hỏi thủ kho và giữ nguyên đơn vị hộp. Giao đội trưởng bảng kê phụ kiện còn thiếu thông tin quy đổi. |
| [07 · Thợ nề](#r07) | Hai phòng liền kề cùng ghi tường M18. Trên mặt bằng PDF, đánh dấu từng mặt tường theo phòng rồi ghép với ảnh và phiếu đo để phân biệt xây tường với trát từng mặt. | Nếu phiếu chỉ ghi M18 mà thiếu tên công tác, hỏi người giao việc trước khi cộng. Giao đội trưởng bảng tách khối lượng xây và diện tích trát theo mặt. |
| [08 · Thợ điện nước](#r08) | Hai bơm cùng loại được giao cho hai phòng kỹ thuật. So số sê-ri trên ảnh nhãn máy với phiếu xuất kho và bảng thiết bị Excel, ghép từng máy với mã phòng trên bản vẽ. | Nếu một số sê-ri xuất hiện ở cả hai phòng, hỏi tổ trưởng về phiếu điều chuyển. Giao kỹ sư cơ điện bảng thiết bị theo phòng, kèm ảnh và dòng cần xác minh. |
| [09 · Thợ sắt](#r09) | Hai bó thép cùng đường kính được giao cho hai cột khác nhau. Lọc bảng thống kê cắt uốn trên Excel theo mã cột, so chiều dài từng thanh bằng mm và mã lô với ảnh thẻ bó, phiếu giao. | Nếu nhãn chỉ còn đọc được đường kính, hỏi người giao bó về mã truy xuất. Giao đội trưởng thép danh sách bó chưa xác định được cấu kiện, kèm số phiếu. |
| [10 · Thợ hàn](#r10) | Trong ca có hai lần cấp vật liệu hàn thuộc hai lô khác nhau. Đối chiếu thời điểm trên phiếu cấp với nhật ký giấy, đánh dấu các mã mối chưa ghi lô trên bản sao sơ đồ PDF. | Nếu hai lô cùng được sử dụng trong một khoảng giờ, hỏi tổ trưởng về chứng từ gắn lô với từng mối. Giao người kiểm tra hàn bảng truy xuất, để trống mã lô chưa xác nhận. |
| [22 · Kỹ sư trắc đạc](#r22) | Tệp CSV xuất từ máy toàn đạc có mã điểm 007, bảng Excel lại hiển thị 7. Nhập lại cột mã ở dạng văn bản, so với sổ đo và danh mục điểm theo đợt trước khi ghép tọa độ. | Nếu danh mục có cả 7 và 007, hỏi tổ trưởng trắc đạc về sơ đồ đánh số. Giao nhóm hoàn công bảng mã đã đối chiếu và danh sách điểm chưa thể ghép. |

## Quy ước cho các lệnh ngoại tuyến

**Cách dùng bản ngoại tuyến.** Chạy `examples.workbench.prepare` **một lần** cho cả năm phụ lục. Dùng lại thư mục thử cho các lệnh bên dưới. Đọc các tệp `requests` và `manifest.json` để biết mã nguồn cụ thể. Với hồ sơ thay đổi, tạo mã nguồn riêng, chạy lại các bước liên quan và đổi mã đầu vào theo kết quả mới. Không gán nguồn mẫu cho hồ sơ thực.

Mỗi lệnh kiểm theo nghề cấp mã báo cáo và mã tệp kết quả. [Xem cách xuất JSON, CSV và Excel](workbench.md). Tên tệp, biểu mẫu của đơn vị và tình huống mở rộng trong từng mục là gợi ý bàn giao. [Bộ nghiệm thu](professional-acceptance.md) ghi đúng dữ liệu và những phép kiểm đã chạy.

- Với các mục 01–10, tệp đối số trỏ đến gói JSON bằng `source_id`. Mở gói tương ứng trong `assets` để kiểm `role_id`, `scope`, ngày chốt, ca và danh sách nguồn. Đối chiếu `row_id`, `source` và `revision` theo [mẫu giao ca](shift-inputs.md) hoặc [mẫu tổ nghề](trade-shift-inputs.md).
- Mục 22 dùng mã nguồn đã đăng ký trong cùng dự án theo hợp đồng chung với mục 21. Các mảng ở mục 01–10 chứa bản trích đã được phép sử dụng. Ghi số lượng bằng số, tách `unit` khỏi giá trị. Dùng `null` khi chưa biết. Giữ nguyên mã và đơn vị trên phiếu. Cùng mã nhưng khác lần sửa phải xác minh trước khi ghép.
- Mở `result_id` để đọc `rows`, `summary`, `data` và `trace`. Mỗi dòng nháp giữ mã dòng nguồn, lần sửa, trạng thái đối chiếu, việc chờ và người nhận bên cạnh các cột nghiệp vụ. `DA_DOI_CHIEU` chỉ xác nhận đã đối chiếu hồ sơ. Ghi `CHO` ở phần chưa đủ căn cứ. Việc nghiệm thu, ký và cho phép thi công thuộc người có thẩm quyền.

### Chuyển số liệu giữa các bên

**Từ đội trưởng sang kỹ sư thi công (01 → 02).** Dùng bảng `task_map` đã đối chiếu với kế hoạch. Mỗi dòng nối `task_id` trên phiếu giao việc với `wbs` và `TaskUID` (mã công việc trong MS Project nếu có), kèm khu vực, đơn vị, bản kế hoạch và ngày hiệu lực. Đối chiếu theo ca, tổ, khu vực và mã dòng gốc. Nếu một phiếu khớp nhiều công việc mà chưa có căn cứ chia khối lượng, giữ chờ và hỏi phụ trách kế hoạch. Không nhân toàn bộ sản lượng cho từng mã.

**Khi chuyển kho (01, 06, 09 → [11](roles-management-plan.md#r11)).** `site_transfer_reconcile` ghép phiếu xuất chuyển và phiếu nhận theo `transfer_id`, `line_id`, mã hàng, lô hoặc mã dụng cụ, nơi giao, nơi nhận và đơn vị. Giữ `ticket_id` riêng ở mỗi đầu. Kiểm số lượng, ngày giao nhận và người xác nhận. Giao dịch khớp chỉ tính một lần dù nhập lại phiếu. Nếu thiếu biên nhận hoặc lệch số lượng, giữ `CHO`, ghi riêng phần chưa đối chiếu, chưa cộng vào tồn khả dụng.

Chuyển kết quả đã đối chiếu cho `stock_movement_review` tính tồn theo từng kho. Với riêng giao dịch LC-7 chuyển 10 tấm từ A sang C, giảm 10 ở A, tăng 10 ở C, tổng hai kho không đổi. Nếu C có sẵn 4 tấm và không phát sinh giao dịch khác thì tồn sổ là 14 tấm. Khi thiếu tồn đầu, chỉ ghi số nhận, để trống tồn cuối. Tách số bị giữ và số đã dành cho việc khác trước khi báo khả dụng.

<a id="r01"></a>
## 01 · [Đội trưởng thi công và giám sát tổ thợ](../skills/vn-foreman/SKILL.md) · `vn-foreman`

> “Tôi là đội trưởng thi công và giám sát tổ thợ.”
>
> “Tổ A báo 32 m², có 4 m² sửa lại. Cuối ca còn thiếu dụng cụ nào?”

**Skill nghiệp vụ** `crew-shift-handover`. Nhận phiếu giao việc, nhật ký tổ, phiếu mượn, trả kho và biên nhận ca sau.

1. Trong `work`, ghi `crew_id`, `area`, `task_id`, `reported`, `rework`, `includes_rework`, `unit`. Nếu tổng đã gồm sửa lại, lấy `new_quantity = reported − rework`. Nếu đã báo riêng phần mới, giữ nguyên `reported` làm `new_quantity`.
2. Trong `movements`, ghi `tool_id`, `ticket_id`, `event` (nhận, trả hoặc chuyển), `from_location`, `to_location`, `receiver`. Ghép từng dụng cụ với phiếu cuối ca.

```powershell
& $py -B -m servers.local @hub call site_output_reconcile '@.qa/roles-demo/requests/vn-foreman.json'
& $py -B -m servers.local @hub call site_transfer_reconcile '@.qa/roles-demo/requests/vn-foreman-tools.json'
```

Giao `crew-output.csv` gồm tổ, vị trí, tổng 32 m², sửa lại 4 m², mới 28 m². Ghi vào `crew-tools.csv` mã dụng cụ, phiếu, người nhận, chênh lệch. Nhận 6 máy, trả 4, chuyển 1 thì thiếu 1. Hai tổ báo trùng vị trí thì hỏi kỹ sư. Máy vừa trả vừa chuyển thì hỏi thủ kho.

<!-- AUDIT26-01 -->
<a id="audit-01"></a>
### R01 · Đội trưởng thi công · Chuyển người giữa hai tổ trong một ca

<!-- completed-R01 -->
**Đã có trong v0.31.0** · [Mẫu và hợp đồng](field-records.md) · [Cách xem bốn ca](assignments.md). Dùng `site_output_reconcile` với hồ sơ `review-r01-v1`. Các mô tả ở mốc v0.26.0 phía dưới được giữ để đối chiếu.

```powershell
& $py -B -X utf8 -m examples.workbench.assignments --role R01 --output .qa/R01-kiem
```


[Quy trình và mẫu](#r01) · [Cách đọc danh mục và chạy lệnh](../ROADMAP.md#role-commands) · [Kế hoạch 0.31.0](history/implementation-027-035.md#v0-31)

| Đã có ở v0.26.0 | Ngoài [phần dùng chung](../ROADMAP.md#role-commands) |
|---|---|
| Skill theo nghề và nghiệp vụ | [`vn-foreman`](../skills/vn-foreman/SKILL.md) · [`crew-shift-handover`](../skills/crew-shift-handover/SKILL.md) |
| Tool trong [hồ sơ nghề](../skills/vn-foreman/skill.json) | Đọc · `docs_build_register`, `site_output_reconcile`, `site_transfer_reconcile` |
| Chạy bài chính | `& $py -B -m examples.workbench.trial --role vn-foreman` |
| Lệnh Hub ← tên tệp đối số | `site_output_reconcile` ← `vn-foreman` · `site_transfer_reconcile` ← `vn-foreman-tools` |

<!-- ROUTE-TRIAL -->
- **Câu khác cho việc đã có** · “Chốt giúp tổ A xây mới được bao nhiêu nếu 32 m² báo trong ca có 4 m² làm lại.” → chọn `site_output_reconcile`.
- **Câu giao việc bổ sung** · “Đối chiếu bảng công tổ A và tổ B với phiếu chuyển anh P2 lúc 11 giờ, còn thiếu khoảng nào?” → chọn `site_output_reconcile` với `source_id` của hồ sơ `review-r01-v1`.
<!-- /ROUTE-TRIAL -->

Đã tách 32 m² thành 28 m² mới và 4 m² làm lại, có kiểm giờ chồng nhau. Hai bảng công không trùng giờ vẫn có thể thiếu căn cứ điều chuyển.

Đã kiểm trên dữ liệu mẫu với [`crew-shift-handover`](../skills/crew-shift-handover/SKILL.md) và `site_output_reconcile`. [Đối chứng ngoại tuyến và điều kiện thử tại đơn vị](acceptance-35.md).

- **Đầu vào và cách làm** · Nhận bảng công hai tổ, mã người đã ẩn danh, mũi, thời điểm và phiếu điều chuyển. Đối chiếu từng khoảng theo giờ địa phương với phiếu. Tách thời gian nghỉ đã ghi khỏi khoảng chưa rõ, không tự phân bổ giờ.
- **Tình huống cần đối chiếu** · Tổ A ghi 07:00–11:00, B ghi 12:00–16:00. Phiếu chuyển lúc 11:00. Tổng là 8 giờ công, khoảng 1 giờ cần giải trình. Thêm phiếu nghỉ phù hợp thì hết vướng, tổng vẫn 8 giờ. Phiếu chuyển lặp không tăng giờ.
- **Bàn giao** · Giao bảng công theo người và danh sách khoảng chưa giải trình cho hai đội trưởng và kỹ sư thi công. Khi sửa phiếu, tính lại cả tổ giao và tổ nhận.
- **Thử tại đơn vị** · Chọn hai bảng công đã ẩn tên từ hai tổ và một phiếu điều chuyển có giờ ký nhận. Người chấm công tính riêng giờ từng người trên Excel, rồi so cả khoảng thiếu và giờ bị tính trùng.
<!-- /AUDIT26 -->

<a id="r02"></a>
## 02 · [Kỹ sư thi công](../skills/vn-site-engineer/SKILL.md) · `vn-site-engineer`

> “Tôi là kỹ sư thi công.”
>
> “Cuối ca khu B, tách giúp tôi phần đội đã làm, phần có biên bản và phần còn lại theo kế hoạch.”

**Skill nghiệp vụ** `site-diary-review`. Nhận kế hoạch ca, nhật ký tổ và sổ kiểm tra chất lượng.

1. Tra `task_map` theo `task_id`. Lập `work` với `wbs`, `TaskUID` nếu có, `area`, `crew_id`, `unit`, `planned`, `reported`. Khi nhận dòng 01, lấy `new_quantity` là 28 m² làm `reported` để tính tiến độ. Giữ tổng 32 m² và 4 m² sửa trong nhật ký gốc.
2. Nối `inspections` theo `work_row_id`, kèm `qa_row_id`, `record_id`, `documented`, `accepted`. Loại biên bản trùng. Chỉ ghi nghiệm thu theo kết luận trên biên bản.

```powershell
& $py -B -m servers.local @hub call site_output_reconcile '@.qa/roles-demo/requests/vn-site-engineer.json'
```

Trong `site-diary.csv`, ghi WBS, khu vực, kế hoạch, đội báo, có biên bản, đã nghiệm thu, chờ đối chiếu, còn lại. Ca khác có 80 m² kế hoạch, 65 m² mới và 50 m² có biên bản. Tách 15 m² chưa làm và 15 m² chờ đối chiếu. Thiếu kế hoạch thì để trống phần còn lại, hỏi chỉ huy. Lệch phạm vi biên bản thì chuyển QA/QC kiểm lại.

<!-- AUDIT26-02 -->
<a id="audit-02"></a>
### R02 · Kỹ sư thi công · Nhật ký theo bản vẽ có hiệu lực tại giờ thi công

<!-- completed-R02 -->
**Đã có trong v0.31.0** · [Mẫu và hợp đồng](field-records.md) · [Cách xem bốn ca](assignments.md). Dùng `site_output_reconcile` với hồ sơ `review-r02-v1`. Các mô tả ở mốc v0.26.0 phía dưới được giữ để đối chiếu.

```powershell
& $py -B -X utf8 -m examples.workbench.assignments --role R02 --output .qa/R02-kiem
```


[Quy trình và mẫu](#r02) · [Cách đọc danh mục và chạy lệnh](../ROADMAP.md#role-commands) · [Kế hoạch 0.31.0](history/implementation-027-035.md#v0-31)

| Đã có ở v0.26.0 | Ngoài [phần dùng chung](../ROADMAP.md#role-commands) |
|---|---|
| Skill theo nghề và nghiệp vụ | [`vn-site-engineer`](../skills/vn-site-engineer/SKILL.md) · [`site-diary-review`](../skills/site-diary-review/SKILL.md) · [`cad-shopdrawing`](../skills/cad-shopdrawing/SKILL.md) · [`concrete-review`](../skills/concrete-review/SKILL.md) · [`project-controls`](../skills/project-controls/SKILL.md) · [`qa-inspection-dossier`](../skills/qa-inspection-dossier/SKILL.md) · [`qs-wall-boq`](../skills/qs-wall-boq/SKILL.md) · [`rebar-bbs`](../skills/rebar-bbs/SKILL.md) · [`wall-lot-review`](../skills/wall-lot-review/SKILL.md) · [`live-autocad`](../skills/live-autocad/SKILL.md) |
| Tool trong [hồ sơ nghề](../skills/vn-site-engineer/skill.json) | Đọc · `docs_build_register`, `progress_quantity_track`, `qto_extract`, `schedule_cpm`, `site_output_reconcile` |
| Gợi ý bổ sung | Đọc · `bbs_stock_review`, `cad_shopdrawing`, `qa_inspection_dossier`, `qs_wall_boq`, `revit_bbs_review`, `revit_concrete_review`, `revit_opening_lot_review`, `revit_wall_lot_review`, `wall_lot_review`<br>Cần kết nối · `cad_read`, `native_status` |
| Chạy bài chính | `& $py -B -m examples.workbench.trial --role vn-site-engineer` |
| Lệnh Hub ← tên tệp đối số | `site_output_reconcile` ← `vn-site-engineer` · `progress_quantity_track` ← `pc-progress` · `schedule_cpm` ← `vn-planning-engineer-cpm` |

<!-- ROUTE-TRIAL -->
- **Câu khác cho việc đã có** · “Khu B giao 80 m², đã làm 65, có biên bản 50. Còn bao nhiêu chưa làm và bao nhiêu đang chờ?” → về bước nhận việc `onboarding_step`.
- **Câu giao việc bổ sung** · “Ô chờ B4 làm theo tờ cũ, kiểm nhật ký với giờ có hiệu lực của tờ R03 giúp tôi.” → chọn `site_output_reconcile` với `source_id` của hồ sơ `review-r02-v1`.
<!-- /ROUTE-TRIAL -->

Đã tách 15 m² chưa làm khỏi 15 m² chờ biên bản. Nhật ký chưa tự xác định phần việc nào chịu ảnh hưởng khi nhận bản thay thế giữa ca.

Đã kiểm trên dữ liệu mẫu với [`site-diary-review`](../skills/site-diary-review/SKILL.md) và `site_output_reconcile`. [Đối chứng ngoại tuyến và điều kiện thử tại đơn vị](acceptance-35.md).

- **Đầu vào và cách làm** · Nối dòng nhật ký với WBS, tầng, trục, ô chờ, số tờ, lần sửa và giờ nhận theo sổ phát hành. So thời điểm làm với căn cứ thay thế. Không lấy tên tệp mới nhất làm bản có hiệu lực.
- **Tình huống cần đối chiếu** · B4 ghi 500 mm ở R02 và 520 mm ở R03. Chênh +20 mm. Chưa xác nhận giờ áp dụng thì đánh dấu hai việc phụ thuộc B4, giữ nguyên việc độc lập ở B5. Có xác nhận sau ca thì giữ lịch sử R02 của ca đó.
- **Bàn giao** · Giao trích nhật ký, danh sách công việc và yêu cầu làm rõ cho quản lý hồ sơ, chủ trì thiết kế và chỉ huy trưởng. Trả đúng dòng cho tổ ghi nhật ký.
- **Thử tại đơn vị** · Xin nhật ký ngày, sổ chuyển bản vẽ và bản đánh dấu do hiện trường giữ. Chọn một công việc làm trước và một công việc làm sau khi nhận tờ sửa. Người quản lý hồ sơ xác định độc lập bản nào áp dụng.
<!-- /AUDIT26 -->

<a id="r03"></a>
## 03 · [Kỹ sư QA/QC nhà thầu](../skills/vn-site-qa-qc/SKILL.md) · `vn-site-qa-qc`

> “Tôi là kỹ sư giám sát và QA/QC.”
>
> “Tường tầng 4 còn vị trí nào thiếu phiếu vật tư hoặc phải kiểm tra lại?”

**Skill nghiệp vụ** `reinspection-register`. Nhận kế hoạch kiểm tra và nghiệm thu (ITP), phiếu vật tư, biên bản và sổ báo cáo không phù hợp (NCR).

1. Rà từng phạm vi bằng [quy trình hiện có](../skills/qa-inspection-dossier/SKILL.md). Giữ mã mục ITP, lần sửa, số đo và đơn vị gốc.
2. Lập `cases` gồm `inspection_id`, `itp_item`, `ncr_id`, `ncr_status`, `hold_status`, `due`. Ghép `evidence` theo `inspection_id`, `itp_item`, `document_id`, `kind`, `reviewed_at` để theo dõi qua nhiều ca.

```powershell
& $py -B -m servers.local @hub call site_evidence_review '@.qa/roles-demo/requests/vn-site-qa-qc.json'
```

Giao `qa-reinspection.csv` gồm vị trí, mục ITP, biên bản, trạng thái NCR, căn cứ còn thiếu, lịch kiểm lại và bên kiểm. Thử 3 vị trí. T01 dẫn BB-11, T02 chờ phiếu vật tư, T03 có ảnh nhưng NCR-08 vẫn mở. Thiếu xác nhận tại điểm dừng hoặc kết quả thử ghi sai mã lô vật tư thì chuyển trưởng QA/QC, giữ nguyên kết luận gốc.

<!-- AUDIT26-03 -->
<a id="audit-03"></a>
### R03 · Giám sát và QA/QC · Truy mẫu thử đến các biên bản cần kiểm lại

<!-- completed-R03 -->
**Đã có trong v0.31.0** · [Mẫu và hợp đồng](field-records.md) · [Cách xem bốn ca](assignments.md). Dùng `qa_test_trace` với hồ sơ `review-r03-v1`. Các mô tả ở mốc v0.26.0 phía dưới được giữ để đối chiếu.

```powershell
& $py -B -X utf8 -m examples.workbench.assignments --role R03 --output .qa/R03-kiem
& $py -B -m servers.local @hub call qa_test_trace '@.qa/roles-demo/requests/more-r03.json'
```


[Quy trình và mẫu](#r03) · [Cách đọc danh mục và chạy lệnh](../ROADMAP.md#role-commands) · [Kế hoạch 0.31.0](history/implementation-027-035.md#v0-31)

| Đã có ở v0.26.0 | Ngoài [phần dùng chung](../ROADMAP.md#role-commands) |
|---|---|
| Skill theo nghề và nghiệp vụ | [`vn-site-qa-qc`](../skills/vn-site-qa-qc/SKILL.md) · [`reinspection-register`](../skills/reinspection-register/SKILL.md) · [`ifc-ids-check`](../skills/ifc-ids-check/SKILL.md) · [`qa-inspection-dossier`](../skills/qa-inspection-dossier/SKILL.md) · [`rebar-bbs`](../skills/rebar-bbs/SKILL.md) · [`wall-lot-review`](../skills/wall-lot-review/SKILL.md) · [`live-autocad`](../skills/live-autocad/SKILL.md) · [`live-navisworks`](../skills/live-navisworks/SKILL.md) |
| Tool trong [hồ sơ nghề](../skills/vn-site-qa-qc/skill.json) | Đọc · `cde_check_delivery`, `docs_preflight`, `ifc_validate_ids`, `site_evidence_review` |
| Gợi ý bổ sung | Đọc · `qa_inspection_dossier`, `revit_bbs_review`, `revit_opening_lot_review`, `revit_wall_lot_review`, `wall_lot_review`<br>Cần kết nối · `cad_read`, `native_status`, `navis_read` |
| Chạy bài chính | `& $py -B -m examples.workbench.trial --role vn-site-qa-qc` |
| Lệnh Hub ← tên tệp đối số | `site_evidence_review` ← `vn-site-qa-qc` · `cde_check_delivery` ← `vn-bim-manager` |

<!-- ROUTE-TRIAL -->
- **Câu khác cho việc đã có** · “Rà lần kiểm tra lại T02 xem đã có phiếu vật tư đúng lô và còn vướng NCR nào không.” → chọn `site_evidence_review`.
- **Câu giao việc bổ sung** · “Phiếu thí nghiệm TN2 thay TN1 thì biên bản nào của mẫu M01 cần xem lại?” → chọn `qa_test_trace` với `source_id` của hồ sơ `review-r03-v1`.
<!-- /ROUTE-TRIAL -->

Đã kiểm bộ hồ sơ theo ITP và tách vòng kiểm lại. Thiếu chuỗi mẫu → phiếu thí nghiệm thay thế → biên bản đã viện dẫn. Cần chặn lẫn lô ngay từ 0.27.

Đã kiểm trên dữ liệu mẫu với [`inspection-sample-trace`](../skills/inspection-sample-trace/SKILL.md) và `qa_test_trace`. [Đối chứng ngoại tuyến và điều kiện thử tại đơn vị](acceptance-35.md).

- **Đầu vào và cách làm** · Nhập mã mẫu, mã lô vật liệu, vị trí, tuổi mẫu theo ngày, chỉ tiêu, đơn vị, số phiếu và quan hệ thay thế. Nối với kết quả `qa_inspection_dossier` và `site_evidence_review`. Kiểm quyền dùng bản thay thế trước khi cập nhật danh sách tham chiếu.
- **Tình huống cần đối chiếu** · M01 ở tuổi 28 ngày có TN1 29,8 MPa, TN2 30,4 MPa. Báo chênh +0,6 MPa và đúng hai biên bản dẫn TN1. Phiếu khác lô, khác tuổi hoặc thiếu xác nhận thay thế phải tách riêng. Không kết luận chất lượng từ chênh lệch.
- **Bàn giao** · Giao sổ mẫu, lịch sử phiếu và danh sách biên bản cần xem lại cho phòng thí nghiệm, trưởng QA/QC và tư vấn giám sát.
- **Thử tại đơn vị** · Dùng bản xuất của phòng thí nghiệm, sổ mẫu và hai phiếu đã ẩn tên người ký. Trưởng QA/QC lập trước danh sách biên bản dùng phiếu cũ. Kiểm riêng trường hợp mã mẫu trùng giữa hai đợt.
<!-- /AUDIT26 -->

<a id="r04"></a>
## 04 · [Kỹ sư an toàn lao động (HSE)](../skills/vn-hse-engineer/SKILL.md) · `vn-hse-engineer`

> “Tôi là kỹ sư an toàn lao động (HSE).”
>
> “Tôi nhận ca chiều. Kiến nghị nào đã có xác nhận đóng, mục nào chưa có người tiếp nhận?”

**Skill nghiệp vụ** `reinspection-register`. Dùng phiếu ghi nhận, sổ khắc phục, ảnh và biên bản kiểm tra lại. Nếu nhận tin sự cố hoặc nguy hiểm đang diễn ra, dừng quy trình tổng hợp định kỳ và chuyển ngay cho đầu mối khẩn cấp của dự án.

1. Ghi `cases` theo `observation_id`, `area`, `crew_id`, `owner`, `due` và `status` trên sổ.
2. Đối chiếu từng dòng `evidence` theo `observation_id`, `kind`, `document_id`, `reviewer`, `reviewed_at`. Phân biệt ảnh khắc phục với xác nhận đóng của người phụ trách.

```powershell
& $py -B -m servers.local @hub call site_evidence_review '@.qa/roles-demo/requests/vn-hse-engineer.json'
```

Giao `hse-open-actions.csv` gồm mã ghi nhận, khu vực, bằng chứng, việc còn chờ, người nhận và hạn. Thử H01 có biên bản đóng, H02 mới có ảnh, H03 chưa có người nhận. Bảng bàn giao còn 2 mục. H02 chờ cán bộ HSE kiểm lại, H03 chuyển phụ trách HSE phân công. Sổ không cấp phép làm việc.

<!-- AUDIT26-04 -->
<a id="audit-04"></a>
### R04 · Kỹ sư an toàn lao động · Đối chiếu người dự phổ biến đầu ca và người có mặt

<!-- completed-R04 -->
**Đã có trong v0.31.0** · [Mẫu và hợp đồng](field-records.md) · [Cách xem bốn ca](assignments.md). Dùng `hse_roster_reconcile` với hồ sơ `review-r04-v1`. Các mô tả ở mốc v0.26.0 phía dưới được giữ để đối chiếu.

```powershell
& $py -B -X utf8 -m examples.workbench.assignments --role R04 --output .qa/R04-kiem
& $py -B -m servers.local @hub call hse_roster_reconcile '@.qa/roles-demo/requests/more-r04.json'
```


[Quy trình và mẫu](#r04) · [Cách đọc danh mục và chạy lệnh](../ROADMAP.md#role-commands) · [Kế hoạch 0.31.0](history/implementation-027-035.md#v0-31)

| Đã có ở v0.26.0 | Ngoài [phần dùng chung](../ROADMAP.md#role-commands) |
|---|---|
| Skill theo nghề và nghiệp vụ | [`vn-hse-engineer`](../skills/vn-hse-engineer/SKILL.md) · [`reinspection-register`](../skills/reinspection-register/SKILL.md) |
| Tool trong [hồ sơ nghề](../skills/vn-hse-engineer/skill.json) | Đọc · `docs_build_register`, `site_evidence_review` |
| Chạy bài chính | `& $py -B -m examples.workbench.trial --role vn-hse-engineer` |
| Lệnh Hub ← tên tệp đối số | `site_evidence_review` ← `vn-hse-engineer` |

<!-- ROUTE-TRIAL -->
- **Câu khác cho việc đã có** · “Kiểm tra các ghi nhận an toàn H01 đến H03, việc nào đã đủ bằng chứng khắc phục?” → về bước nhận việc `onboarding_step`.
- **Câu giao việc bổ sung** · “So danh sách phổ biến đầu ca với người có mặt tại khu B, chỉ ra mã chênh hai bên.” → chọn `hse_roster_reconcile` với `source_id` của hồ sơ `review-r04-v1`.
<!-- /ROUTE-TRIAL -->

Đã theo dõi việc khắc phục và bằng chứng đóng. Chưa so được danh sách tham dự với nhân sự có mặt hoặc mới chuyển tổ trong ca.

Đã kiểm trên dữ liệu mẫu với [`hse-shift-coverage`](../skills/hse-shift-coverage/SKILL.md) và `hse_roster_reconcile`. [Đối chứng ngoại tuyến và điều kiện thử tại đơn vị](acceptance-35.md).

- **Đầu vào và cách làm** · Nhận danh sách phổ biến, bảng công, phiếu chuyển, chủ đề, ca, khu vực, thời điểm và mã người ẩn danh. Đối chiếu hai chiều, loại dòng lặp có cùng căn cứ. Không suy từ trùng họ tên hoặc ảnh điểm danh.
- **Tình huống cần đối chiếu** · 16 dòng có 1 dòng lặp còn 15 người. Bảng công có 15 người, hai bên chung 14. Phải liệt kê 1 mã chỉ có ở mỗi bên. Người chuyển tổ sau giờ phổ biến cần kiểm căn cứ theo thời điểm.
- **Bàn giao** · Giao bảng chênh lệch và phiếu cần bổ sung cho cán bộ HSE và đội trưởng. Kết quả chỉ phục vụ rà hồ sơ, không cấp phép làm việc.
- **Thử tại đơn vị** · Lấy một ca có nhà thầu phụ đổi tổ. Cán bộ HSE đối chiếu độc lập danh sách dự, bảng công và thời điểm ra vào. Dùng mã thay thế nhất quán, không nhập thông tin sinh trắc học.
<!-- /AUDIT26 -->

<a id="r05"></a>
## 05 · [Nhân viên vận hành máy xây dựng](../skills/vn-foreman/references/crews/vn-equipment-operator.md) · `vn-equipment-operator`

> “Tôi là nhân viên vận hành máy xây dựng.”
>
> “Ca máy MX03 ghi 18 chuyến xe. Tôi cần đối chiếu giờ máy và bàn giao phiếu còn thiếu.”

**Skill nghiệp vụ** `equipment-shift-log`. Lấy giờ bắt đầu và kết thúc ca từ phiếu xác nhận, các khoảng thời gian từ nhật trình, chỉ số đồng hồ từ ảnh và sản lượng từ phiếu giao nhận.

1. Khai `machine_id`, `start_at`, `end_at`, `meter_start`, `meter_end`. Mảng `intervals` ghi `start_at`, `end_at`, `kind` (làm việc, chờ, bảo trì). Ghi đủ ngày giờ và múi giờ để nhận ra ca qua đêm.
2. So tổng thời gian với độ dài ca. Tách `output` theo `ticket_id`, `quantity`, `unit` (lượt, chuyến hoặc m³).

```powershell
& $py -B -m servers.local @hub call equipment_shift_review '@.qa/roles-demo/requests/vn-equipment-operator.json'
```

Trong `equipment-shift.csv`, ghi máy, ba nhóm giờ, chỉ số, sản lượng và phiếu thiếu. Thử 5 + 2 + 1 = 8 giờ. Chỉ có 18 chuyến thì để trống m³. Khoảng giờ trùng chuyển điều phối cơ giới. Báo cáo bất thường chưa xác minh chuyển cơ giới và HSE, không kết luận máy đủ điều kiện hoạt động.

<!-- AUDIT26-05 -->
<a id="audit-05"></a>
### R05 · Nhân viên vận hành máy · Ghép phiếu nhiên liệu đúng máy và ca qua đêm

<!-- completed-R05 -->
**Đã có trong v0.31.0** · [Mẫu và hợp đồng](trade-quantities.md) · [Cách xem bốn ca](assignments.md). Dùng `equipment_shift_review` với hồ sơ `review-r05-v1`. Các mô tả ở mốc v0.26.0 phía dưới được giữ để đối chiếu.

```powershell
& $py -B -X utf8 -m examples.workbench.assignments --role R05 --output .qa/R05-kiem
```


[Quy trình và mẫu](#r05) · [Cách đọc danh mục và chạy lệnh](../ROADMAP.md#role-commands) · [Kế hoạch 0.31.0](history/implementation-027-035.md#v0-31)

| Đã có ở v0.26.0 | Ngoài [phần dùng chung](../ROADMAP.md#role-commands) |
|---|---|
| Skill theo nghề và nghiệp vụ | [`vn-equipment-operator`](../skills/vn-foreman/references/crews/vn-equipment-operator.md) · [`equipment-shift-log`](../skills/equipment-shift-log/SKILL.md) |
| Tool trong [hồ sơ nghề](../skills/vn-foreman/skill.json) | Đọc · `docs_build_register`, `equipment_shift_review` |
| Chạy bài chính | `& $py -B -m examples.workbench.trial --role vn-equipment-operator` |
| Lệnh Hub ← tên tệp đối số | `equipment_shift_review` ← `vn-equipment-operator` |

<!-- ROUTE-TRIAL -->
- **Câu khác cho việc đã có** · “Máy MX03 làm ca đêm, tính riêng giờ làm, giờ chờ và số chuyến theo phiếu.” → về bước nhận việc `onboarding_step`.
- **Câu giao việc bổ sung** · “Ghép phiếu cấp nhiên liệu cho MX06 theo ca đêm qua, loại phiếu khác máy.” → chọn `equipment_shift_review` với `source_id` của hồ sơ `review-r05-v1`.
<!-- /ROUTE-TRIAL -->

Ca 8 giờ đã tách 5 giờ làm, 2 giờ chờ và 1 giờ bảo trì. Số chuyến và đồng hồ máy chưa đủ để giải trình các lần cấp nhiên liệu.

Đã kiểm trên dữ liệu mẫu với [`equipment-shift-log`](../skills/equipment-shift-log/SKILL.md) và `equipment_shift_review`. [Đối chứng ngoại tuyến và điều kiện thử tại đơn vị](acceptance-35.md).

- **Đầu vào và cách làm** · Ghép mã máy, đầu và cuối ca, múi giờ, số phiếu, dòng cấp, số lít, chứng từ trả và nơi nhận. Chốt cách tính phiếu đúng thời điểm giao ca. Không suy mức tiêu hao từ lượng cấp.
- **Tình huống cần đối chiếu** · Ca MX06 từ 20:00 đến 04:00 có phiếu 40 L đúng máy và 20 L ghi MX08. Chỉ ghi nhận 40 L cho MX06. Phiếu 40 L nhập lặp vẫn là 40 L. Phiếu lúc 04:00 chỉ được xếp một ca theo quy ước đã khai.
- **Bàn giao** · Giao bảng cấp trả đối chiếu nhật trình và danh sách phiếu sai máy cho điều phối cơ giới và kế toán vật tư.
- **Thử tại đơn vị** · Chọn một ca đêm có phiếu cấp bù sau nửa đêm. So kết quả với sổ giao ca và sổ cấp phát của kho. Nếu dùng bảng theo dõi máy, giữ đồng hồ đầu, cuối và thời điểm ghi.
<!-- /AUDIT26 -->

<a id="r06"></a>
## 06 · [Thợ cốp pha](../skills/vn-foreman/references/crews/vn-formwork-worker.md) · `vn-formwork-worker`

> “Tôi là thợ cốp pha.”
>
> “Bộ F2 đã chuyển một phần sang khu C. Cuối ca phải bàn giao bao nhiêu tấm ở từng khu?”

**Skill nghiệp vụ** `material-transfer`. Nhận bảng kê bộ cốp pha, phiếu giao khu vực, sổ điều chuyển và biên nhận. Tách tấm, phụ kiện và diện tích đã báo theo từng cấu kiện.

1. Ghi `sets` gồm `set_id`, `element_id`, `item_code`, `received`, `unit`. Trong `transfers`, ghép `holder_id` với `set_id`. So `item_code`, `ticket_id`, `from_area`, `to_area`, `side`, `quantity` và `confirmed_by` theo [mẫu điều chuyển](trade-shift-inputs.md).
2. Ghi số lượng cuối ca vào từng dòng `sets` theo `in_use`, `on_site`, `transferred`, `returned`, `pending_check`. Mỗi tấm chỉ thuộc một nhóm. Dùng phiếu điều chuyển để kiểm tra, tránh cộng lại số đã chuyển. Tách riêng `reported_area_m2`.

```powershell
& $py -B -m servers.local @hub call site_transfer_reconcile '@.qa/roles-demo/requests/vn-formwork-worker.json'
```

Giao `formwork-transfer.csv` gồm mã bộ, cấu kiện, khu vực, số tấm từng nhóm, phiếu và người nhận. Thử 40 tấm gồm 24 đang dùng, 10 chuyển theo LC-7, 4 còn tại khu, 2 chờ kiểm. Thiếu biên nhận chuyển đội trưởng và thủ kho đối chiếu. Yêu cầu suy ra ngày tháo cốp pha từ nhật ký phải chuyển kỹ sư phụ trách.

<!-- AUDIT26-06 -->
<a id="audit-06"></a>
### R06 · Thợ cốp pha · Quy đổi kiện phụ kiện theo đúng quy cách lô

<!-- completed-R06 -->
**Đã có trong v0.31.0** · [Mẫu và hợp đồng](trade-quantities.md) · [Cách xem bốn ca](assignments.md). Dùng `site_transfer_reconcile` với hồ sơ `review-r06-v1`. Các mô tả ở mốc v0.26.0 phía dưới được giữ để đối chiếu.

```powershell
& $py -B -X utf8 -m examples.workbench.assignments --role R06 --output .qa/R06-kiem
```


[Quy trình và mẫu](#r06) · [Cách đọc danh mục và chạy lệnh](../ROADMAP.md#role-commands) · [Kế hoạch 0.31.0](history/implementation-027-035.md#v0-31)

| Đã có ở v0.26.0 | Ngoài [phần dùng chung](../ROADMAP.md#role-commands) |
|---|---|
| Skill theo nghề và nghiệp vụ | [`vn-formwork-worker`](../skills/vn-foreman/references/crews/vn-formwork-worker.md) · [`material-transfer`](../skills/material-transfer/SKILL.md) |
| Tool trong [hồ sơ nghề](../skills/vn-foreman/skill.json) | Đọc · `docs_build_register`, `site_transfer_reconcile` |
| Chạy bài chính | `& $py -B -m examples.workbench.trial --role vn-formwork-worker` |
| Lệnh Hub ← tên tệp đối số | `site_transfer_reconcile` ← `vn-formwork-worker` |

<!-- ROUTE-TRIAL -->
- **Câu khác cho việc đã có** · “Đối chiếu 40 tấm cốp pha F2, bao nhiêu đã chuyển và bao nhiêu chưa có người nhận?” → chọn `site_transfer_reconcile`.
- **Câu giao việc bổ sung** · “Quy đổi ba hộp phụ kiện cốp pha theo nhãn từng lô để so số đếm lẻ.” → chọn `site_transfer_reconcile` với `source_id` của hồ sơ `review-r06-v1`.
<!-- /ROUTE-TRIAL -->

Đã cân đối 40 tấm cốp pha theo trạng thái và vị trí. Phụ kiện nhận theo hộp nhưng kiểm đếm theo cái cần căn cứ quy đổi từng lô.

Đã kiểm trên dữ liệu mẫu với [`material-transfer`](../skills/material-transfer/SKILL.md) và `site_transfer_reconcile`. [Đối chứng ngoại tuyến và điều kiện thử tại đơn vị](acceptance-35.md).

- **Đầu vào và cách làm** · Nhận nhãn kiện, mã phụ kiện, lô, phiếu giao nhận, quy cách cái/hộp có hiệu lực và số đếm lẻ. Giữ đơn vị gốc, xử lý riêng hộp đã mở và phiếu trả.
- **Tình huống cần đối chiếu** · Ba hộp nguyên có nhãn 50 cái/hộp, thực đếm 148 cái. Báo thiếu 2 cái. Thiếu nhãn cả lô thì chỉ ghi 3 hộp và 148 cái, chưa tính chênh. Lô 40 cái/hộp không dùng tỷ lệ của lô trước.
- **Bàn giao** · Giao bảng đối chiếu theo kiện và vị trí cho đội trưởng cốp pha và thủ kho. Khi bổ sung nhãn, chỉ tính lại kiện liên quan.
- **Thử tại đơn vị** · Chọn một lượt xuất, trả và chuyển tầng có hộp đã mở. Thủ kho kiểm số chiếc theo biên bản đếm, đối chiếu với bảng Excel của tổ và xác nhận quy cách đã thay đổi theo lô nào.
<!-- /AUDIT26 -->

<a id="r07"></a>
## 07 · [Thợ nề](../skills/vn-foreman/references/crews/vn-mason.md) · `vn-mason`

> “Tôi là thợ nề.”
>
> “Mặt hành lang M12 có một ô cửa. Phần trát sửa hôm nay thuộc mảng M09. Ghi sản lượng thế nào?”

**Skill nghiệp vụ** `masonry-shift-output`. Đọc phiếu giao việc, phiếu đo, bản vẽ vị trí ô cửa và quy tắc khấu trừ. Gắn ảnh với đúng phòng, mã tường và mặt tường.

1. Mỗi dòng `work` có `wall_id`, `face`, `activity` (xây hoặc trát), `gross_m2`, `rework_m2`, `deduction_rule`. Ghi từng ô trong `openings` với `work_row_id`, `opening_id`, `area_m2`.
2. Tính phần mới theo quy tắc được giao. Khi đủ kích thước bằng mm và hình học phù hợp, có thể [đối chiếu phép trừ lỗ mở](../skills/qs-wall-boq/SKILL.md) bằng `qs_wall_boq`.

```powershell
& $py -B -m servers.local @hub call site_output_reconcile '@.qa/roles-demo/requests/vn-mason.json'
```

Giao `masonry-output.csv` gồm tường, mặt, công tác, diện tích gộp, phần trừ, mới, làm lại và nguồn đo. Thử M12 trừ toàn bộ ô cửa, 24 − 3 = 21 m² mới. M09 ghi riêng 2 m² sửa. Ô cửa khác bản vẽ hoặc thiếu quy tắc trừ thì để trống kết quả liên quan, chuyển đội trưởng.

<!-- AUDIT26-07 -->
<a id="audit-07"></a>
### R07 · Thợ nề · Tách đoạn tường xây khỏi hai mặt trát

<!-- completed-R07 -->
**Đã có trong v0.31.0** · [Mẫu và hợp đồng](trade-quantities.md) · [Cách xem bốn ca](assignments.md). Dùng `site_output_reconcile` với hồ sơ `review-r07-v1`. Các mô tả ở mốc v0.26.0 phía dưới được giữ để đối chiếu.

```powershell
& $py -B -X utf8 -m examples.workbench.assignments --role R07 --output .qa/R07-kiem
```


[Quy trình và mẫu](#r07) · [Cách đọc danh mục và chạy lệnh](../ROADMAP.md#role-commands) · [Kế hoạch 0.31.0](history/implementation-027-035.md#v0-31)

| Đã có ở v0.26.0 | Ngoài [phần dùng chung](../ROADMAP.md#role-commands) |
|---|---|
| Skill theo nghề và nghiệp vụ | [`vn-mason`](../skills/vn-foreman/references/crews/vn-mason.md) · [`masonry-shift-output`](../skills/masonry-shift-output/SKILL.md) |
| Tool trong [hồ sơ nghề](../skills/vn-foreman/skill.json) | Đọc · `docs_build_register`, `site_output_reconcile` |
| Chạy bài chính | `& $py -B -m examples.workbench.trial --role vn-mason` |
| Lệnh Hub ← tên tệp đối số | `site_output_reconcile` ← `vn-mason` |

<!-- ROUTE-TRIAL -->
- **Câu khác cho việc đã có** · “Tính diện tích xây mới của M12 sau khi trừ ô cửa, để riêng phần sửa hôm qua.” → về bước nhận việc `onboarding_step`.
- **Câu giao việc bổ sung** · “Hai phòng đều khai đoạn M18, bóc riêng phần xây và hai mặt trát giúp tôi.” → chọn `site_output_reconcile` với `source_id` của hồ sơ `review-r07-v1`.
<!-- /ROUTE-TRIAL -->

Đã trừ diện tích ô cửa và tách sửa lại. Hai phòng có thể cùng báo một đoạn xây, trong khi từng mặt trát lại là một khối lượng riêng.

Đã kiểm trên dữ liệu mẫu với [`masonry-shift-output`](../skills/masonry-shift-output/SKILL.md) và `site_output_reconcile`. [Đối chứng ngoại tuyến và điều kiện thử tại đơn vị](acceptance-35.md).

- **Đầu vào và cách làm** · Nối mã đoạn tường vật lý, tầng, trục, phòng hai phía, mặt, công tác, quy tắc trừ ô và lần sửa. Chỉ gộp khi có bản đối chiếu xác nhận đó là cùng một đoạn.
- **Tình huống cần đối chiếu** · Hai phòng cùng báo đoạn M18 10 m². Mỗi phía có 10 m² trát. Kết quả xây 10 m² và trát 20 m², tách hai công tác. Thiếu liên kết đoạn thì giữ phần xây chờ, vẫn kiểm riêng hai mặt trát có căn cứ.
- **Bàn giao** · Giao bảng theo đoạn xây và từng mặt hoàn thiện cho đội trưởng xây trát, kỹ sư thi công và QS. Bản sửa ô cửa phải chỉ rõ mặt bị ảnh hưởng.
- **Thử tại đơn vị** · Lấy mặt bằng đánh dấu thực tế, bảng đo bóc và hai phiếu tổ ở hai phía một vách. QS tính tay diện tích xây, trát và lỗ trừ theo quy ước dự án, che kết quả khi chạy thử.
<!-- /AUDIT26 -->

<a id="r08"></a>
## 08 · [Thợ điện nước](../skills/vn-foreman/references/crews/vn-mep-installer.md) · `vn-mep-installer`

> “Tôi là thợ điện nước.”
>
> “Phòng 302 đã lắp tuyến N3 và mạch E3. Phiếu nào khớp để đưa vào hồ sơ bàn giao?”

**Skill nghiệp vụ** `mep-installation-handover`. Nhận bản vẽ tuyến đã phát hành, nhật ký lắp đặt, ảnh có mã vị trí, phiếu thử và biên bản nghiệm thu.

1. Tạo `cases` theo `level`, `room`, `system`, `route_id`, `start_point`, `end_point`, `quantity`, `unit`. Tách chiều dài (m), số điểm và số thiết bị.
2. Chép nguyên mã ghi trên từng dòng `evidence` gồm `level`, `room`, `system`, `route_id`, `kind`, `document_id`. So từng khóa trước khi ghép với phần đã lắp.

```powershell
& $py -B -m servers.local @hub call site_evidence_review '@.qa/roles-demo/requests/vn-mep-installer.json'
```

Giao `mep-handover.csv` gồm tuyến hoặc mạch, sản lượng, đơn vị, ảnh, phiếu thử, biên bản và phần thiếu. Thử N3 có 12 m kèm ảnh và phiếu đúng mã. E3 có 4 điểm nhưng phiếu E2, giữ chờ. Tuyến đổi hướng chưa có phản hồi cũng chuyển kỹ sư bộ môn và QA/QC. Bảng này không cấp quyền đóng điện, thử áp hoặc che khuất.

<!-- AUDIT26-08 -->
<a id="audit-08"></a>
### R08 · Thợ điện nước · Theo dõi thiết bị chuyển phòng theo số sê-ri

<!-- completed-R08 -->
**Đã có trong v0.31.0** · [Mẫu và hợp đồng](trade-trace.md) · [Cách xem bốn ca](assignments.md). Dùng `site_evidence_review` với hồ sơ `review-r08-v1`. Các mô tả ở mốc v0.26.0 phía dưới được giữ để đối chiếu.

```powershell
& $py -B -X utf8 -m examples.workbench.assignments --role R08 --output .qa/R08-kiem
```


[Quy trình và mẫu](#r08) · [Cách đọc danh mục và chạy lệnh](../ROADMAP.md#role-commands) · [Kế hoạch 0.31.0](history/implementation-027-035.md#v0-31)

| Đã có ở v0.26.0 | Ngoài [phần dùng chung](../ROADMAP.md#role-commands) |
|---|---|
| Skill theo nghề và nghiệp vụ | [`vn-mep-installer`](../skills/vn-foreman/references/crews/vn-mep-installer.md) · [`mep-installation-handover`](../skills/mep-installation-handover/SKILL.md) |
| Tool trong [hồ sơ nghề](../skills/vn-foreman/skill.json) | Đọc · `docs_build_register`, `site_evidence_review` |
| Chạy bài chính | `& $py -B -m examples.workbench.trial --role vn-mep-installer` |
| Lệnh Hub ← tên tệp đối số | `site_evidence_review` ← `vn-mep-installer` |

<!-- ROUTE-TRIAL -->
- **Câu khác cho việc đã có** · “Rà tuyến N3 và E3 xem phiếu thử có đúng tuyến đã lắp chưa.” → chọn `site_evidence_review`.
- **Câu giao việc bổ sung** · “Thiết bị SN01 đang được ghi ở hai phòng, kiểm giúp phiếu chuyển và phiếu thử.” → chọn `site_evidence_review` với `source_id` của hồ sơ `review-r08-v1`.
<!-- /ROUTE-TRIAL -->

Đã ghép tuyến lắp đặt với phiếu thử và phát hiện E2 khác E3. Chưa truy được một thiết bị có số sê-ri riêng khi tháo chuyển sang vị trí khác.

Đã kiểm trên dữ liệu mẫu với [`mep-installation-handover`](../skills/mep-installation-handover/SKILL.md) và `site_evidence_review`. [Đối chứng ngoại tuyến và điều kiện thử tại đơn vị](acceptance-35.md).

- **Đầu vào và cách làm** · Kết nối phiếu xuất kho, mã thiết bị, sê-ri, ảnh nhãn đã được xác nhận, phòng, thời điểm lắp hoặc chuyển và phiếu thử tương ứng. Giữ lịch sử từng vị trí.
- **Tình huống cần đối chiếu** · Hai phòng cùng ghi SN01, chưa có phiếu chuyển. Báo 2 dòng chờ cho 1 sê-ri. Có phiếu chuyển hợp lệ thì chỉ còn 1 vị trí hiện tại. Phiếu thử ở phòng cũ không tự có hiệu lực tại phòng mới.
- **Bàn giao** · Giao danh sách thiết bị, vị trí và phiếu thử cần đối chiếu cho kỹ sư cơ điện, QA/QC và bộ phận vận hành.
- **Thử tại đơn vị** · Chọn một thiết bị có phiếu tháo và lắp lại. Đối chiếu ảnh nhãn đã duyệt, bảng theo dõi thiết bị và biên bản thử tại cả hai phòng. Người kiểm xác định trước vị trí cuối và phiếu còn dùng được.
<!-- /AUDIT26 -->

<a id="r09"></a>
## 09 · [Thợ sắt](../skills/vn-foreman/references/crews/vn-rebar-worker.md) · `vn-rebar-worker`

> “Tôi là thợ sắt.”
>
> “Đối chiếu số thanh R12 còn lại của dầm D5 với thẻ bó và phiếu giao trả cuối ca.”

**Skill nghiệp vụ** `material-transfer`. Nhận bảng thống kê cắt uốn thép (BBS), bản vẽ cùng lần phát hành, thẻ bó và phiếu kho. Có thể tra [bảng đối chiếu BBS](../skills/rebar-bbs/SKILL.md) theo mã thanh khi có bản trích tương ứng.

1. Ghi `bundles` theo `element_id`, `mark`, `bbs_revision`, `lot_id`, `bundle_id`, `opening`, `counted`. Đơn vị là thanh.
2. Nối `movements` bằng `bundle_id`, `ticket_id`, `event` và `quantity`. Lấy tồn đầu cộng nhận, trừ đã lắp và trả kho. Theo dõi số thanh đã gia công riêng để tránh trừ hai lần.

```powershell
& $py -B -m servers.local @hub call site_transfer_reconcile '@.qa/roles-demo/requests/vn-rebar-worker.json'
```

Giao `rebar-balance.csv` gồm cấu kiện, mã thanh, bó, lần sửa, tồn sổ, thực đếm và chênh lệch. Thử 8 + 32 − 30 − 2 = 8 thanh, đếm 7 thì ghi −1 và nhờ thủ kho kiểm phiếu. Sai mã trên thẻ hoặc lệch phiên bản BBS thì giữ dòng chờ, báo đội trưởng và kỹ sư kết cấu.

<!-- AUDIT26-09 -->
<a id="audit-09"></a>
### R09 · Thợ sắt · So thẻ bó với quy cách từng thanh trên bảng thống kê thép

<!-- completed-R09 -->
**Đã có trong v0.31.0** · [Mẫu và hợp đồng](trade-trace.md) · [Cách xem bốn ca](assignments.md). Dùng `site_transfer_reconcile` với hồ sơ `review-r09-v1`. Các mô tả ở mốc v0.26.0 phía dưới được giữ để đối chiếu.

```powershell
& $py -B -X utf8 -m examples.workbench.assignments --role R09 --output .qa/R09-kiem
```


[Quy trình và mẫu](#r09) · [Cách đọc danh mục và chạy lệnh](../ROADMAP.md#role-commands) · [Kế hoạch 0.31.0](history/implementation-027-035.md#v0-31)

| Đã có ở v0.26.0 | Ngoài [phần dùng chung](../ROADMAP.md#role-commands) |
|---|---|
| Skill theo nghề và nghiệp vụ | [`vn-rebar-worker`](../skills/vn-foreman/references/crews/vn-rebar-worker.md) · [`material-transfer`](../skills/material-transfer/SKILL.md) |
| Tool trong [hồ sơ nghề](../skills/vn-foreman/skill.json) | Đọc · `qto_extract`, `site_transfer_reconcile` |
| Chạy bài chính | `& $py -B -m examples.workbench.trial --role vn-rebar-worker` |
| Lệnh Hub ← tên tệp đối số | `site_transfer_reconcile` ← `vn-rebar-worker` |

<!-- ROUTE-TRIAL -->
- **Câu khác cho việc đã có** · “Sổ bó thép R12 còn tám thanh nhưng đếm có bảy, tìm phần lệch giúp tôi.” → chọn `site_transfer_reconcile`.
- **Câu giao việc bổ sung** · “So thẻ bó R12 với bảng cắt uốn, có thanh nào sai chiều dài không?” → chọn `site_transfer_reconcile` với `source_id` của hồ sơ `review-r09-v1`.
<!-- /ROUTE-TRIAL -->

Đã so số thanh nhận, lắp, trả và đếm. Mã cấu kiện, ký hiệu thanh và lần sửa đúng vẫn chưa chứng minh đúng đường kính và chiều dài cắt.

Đã kiểm trên dữ liệu mẫu với [`material-transfer`](../skills/material-transfer/SKILL.md) và `site_transfer_reconcile`. [Đối chứng ngoại tuyến và điều kiện thử tại đơn vị](acceptance-35.md).

- **Đầu vào và cách làm** · Đội kỹ thuật cung cấp bảng thống kê cắt uốn đã kiểm qua `rebar-bbs`. Ghép thẻ bó theo cấu kiện, ký hiệu thanh, lần sửa, mác, đường kính và chiều dài mm. Tách đếm thanh khỏi tính khối lượng.
- **Tình huống cần đối chiếu** · Hai bó cùng Ø12. Bảng ghi 6.000 mm/thanh, thẻ lần lượt 6.000 và 5.800 mm. Một bó khớp, một bó lệch −200 mm/thanh. Thiếu chiều dài thì giữ chờ, không suy từ số thanh.
- **Bàn giao** · Giao bảng lệch theo bó cho đội trưởng thép, kỹ sư kết cấu và thủ kho. Không phát lệnh cắt hoặc tự điều chỉnh sổ kho.
- **Thử tại đơn vị** · Lấy một bảng cắt uốn do kỹ thuật phát hành, thẻ bó tại bãi và phiếu chuyển tầng. So thủ công theo ký hiệu thanh, kể cả trường hợp một ký hiệu xuất hiện ở hai cấu kiện khác nhau.
<!-- /AUDIT26 -->

<a id="r10"></a>
## 10 · [Thợ hàn](../skills/vn-foreman/references/crews/vn-welder.md) · `vn-welder`

> “Tôi là thợ hàn.”
>
> “Ca này có hai mối mới và một mối sửa. Báo cáo KT-5 áp dụng cho lần kiểm nào?”

**Skill nghiệp vụ** `weld-traceability`. Nhận sơ đồ mối hàn, phiếu giao việc, mã quy trình hàn (WPS), nhật ký thợ và báo cáo kiểm tra.

1. Trong `welds`, ghi `element_id`, `weld_id`, `welder_id`, `wps_id`, `material_lot`, `repair_no`. Quy ước 0 cho mối mới, 1 cho lần sửa đầu tiên. Giữ nguyên mã mối gốc.
2. Ghép `inspections` theo cấu kiện, mối và lần sửa. Giữ `report_id`, `inspection_no`, `result` như báo cáo. Đếm số mối mới và lượt sửa riêng.

```powershell
& $py -B -m servers.local @hub call weld_history_review '@.qa/roles-demo/requests/vn-welder.json'
```

Giao `weld-history.csv` gồm mã mối, lần sửa, lượt kiểm, báo cáo, kết quả ghi nhận và việc tiếp theo. Thử W21, W22 là 2 mối mới, W18 sửa 1 lần. KT-5 chỉ ghi W21 đạt. W22 chờ kết quả, W18 chờ kiểm lại. Trùng mã mối gốc hoặc báo cáo kiểm tra không phá hủy (NDT) lệch lần sửa thì chuyển kỹ sư hàn và QA/QC.

<!-- AUDIT26-10 -->
<a id="audit-10"></a>
### R10 · Thợ hàn · Truy vật liệu hàn theo mối và lượt sửa

<!-- completed-R10 -->
**Đã có trong v0.31.0** · [Mẫu và hợp đồng](trade-trace.md) · [Cách xem bốn ca](assignments.md). Dùng `weld_history_review` với hồ sơ `review-r10-v1`. Các mô tả ở mốc v0.26.0 phía dưới được giữ để đối chiếu.

```powershell
& $py -B -X utf8 -m examples.workbench.assignments --role R10 --output .qa/R10-kiem
```


[Quy trình và mẫu](#r10) · [Cách đọc danh mục và chạy lệnh](../ROADMAP.md#role-commands) · [Kế hoạch 0.31.0](history/implementation-027-035.md#v0-31)

| Đã có ở v0.26.0 | Ngoài [phần dùng chung](../ROADMAP.md#role-commands) |
|---|---|
| Skill theo nghề và nghiệp vụ | [`vn-welder`](../skills/vn-foreman/references/crews/vn-welder.md) · [`weld-traceability`](../skills/weld-traceability/SKILL.md) |
| Tool trong [hồ sơ nghề](../skills/vn-foreman/skill.json) | Đọc · `docs_build_register`, `weld_history_review` |
| Chạy bài chính | `& $py -B -m examples.workbench.trial --role vn-welder` |
| Lệnh Hub ← tên tệp đối số | `weld_history_review` ← `vn-welder` |

<!-- ROUTE-TRIAL -->
- **Câu khác cho việc đã có** · “Đối chiếu mối hàn W18 sau sửa và W21 với báo cáo kiểm tra.” → chọn `weld_history_review`.
- **Câu giao việc bổ sung** · “Truy mối W18 lần sửa thứ hai về đúng lô vật liệu được cấp theo giờ.” → chọn `weld_history_review` với `source_id` của hồ sơ `review-r10-v1`.
<!-- /ROUTE-TRIAL -->

Đã phân biệt W18 sửa lại với hai mối mới, có kiểm lượt trên báo cáo. Chưa đủ dữ liệu khi hai lô vật liệu được cấp trong cùng ngày.

Đã kiểm trên dữ liệu mẫu với [`weld-traceability`](../skills/weld-traceability/SKILL.md) và `weld_history_review`. [Đối chứng ngoại tuyến và điều kiện thử tại đơn vị](acceptance-35.md).

- **Đầu vào và cách làm** · Ghép phiếu cấp và hoàn, giờ, mã thợ, tổ, mối, vật liệu, mã lô, số lượt sửa và báo cáo tương ứng. Cho phép chứng từ chỉ đích danh mối, không tự chọn lô gần giờ nhất.
- **Tình huống cần đối chiếu** · Ba mối, hai lô cùng khung giờ. Có phiếu chỉ đích danh cho hai mối thì 2 mối truy được, 1 mối chờ. Phiếu của lượt sửa không đổi lô đã ghi của lượt đầu.
- **Bàn giao** · Giao danh mục mối, lượt và lô còn thiếu bằng chứng cho kỹ sư hàn và QA/QC. Chỉ xác nhận quan hệ hồ sơ.
- **Thử tại đơn vị** · Lấy sơ đồ vị trí mối hàn, nhật ký, phiếu cấp vật liệu và báo cáo kiểm tra không phá hủy của hai lượt. Người phụ trách truy độc lập một mối bị sửa nhiều lần.
<!-- /AUDIT26 -->

<a id="r22"></a>
## 22 · [Kỹ sư trắc đạc công trình](../skills/vn-construction-surveyor/SKILL.md) · `vn-construction-surveyor`

> “Tôi là kỹ sư trắc đạc công trình.”
>
> “Tôi cần bảng sai lệch hoàn công theo từng trục và danh sách điểm còn thiếu số đo.”

**Skill nghiệp vụ** `survey-control-review`. Dùng [cấu trúc mục 21](roles-design-plan.md#r21) với `"mode":"as_built"`.

1. Khai `observed_id` (thực đo), `control_id` (thiết kế), `transform_id` (quy ước trục và phép chuyển hệ đã xác nhận), `tolerance_id` (dung sai dự án).
2. Ghép `survey_id`, `point_id`. Kiểm hệ tọa độ, hệ cao độ, mốc, thứ tự trục và đơn vị (m, mm). Lấy thực đo trừ thiết kế, giữ dấu theo mm.
3. Tra dung sai theo `source`, `revision`, `scope`, `axis`, `unit`. Dùng cận và điều kiện so sánh trong hồ sơ. Thiếu dung sai thì chưa kết luận đạt.

```powershell
& $py -B -m servers.local @hub call survey_point_compare '@.qa/roles-demo/requests/vn-construction-surveyor.json'
```

Giao `asbuilt-offsets.csv` gồm đợt, điểm, mốc, tọa độ gốc, ΔX/ΔY/ΔZ, đơn vị và nguồn dung sai. P7 từ (1000, 2000, 3000) đến (1003, 1998, 3001) cho (+3, −2, +1) mm. P8 thiếu số đo thì để trống sai lệch. Khác mốc hoặc trùng điểm chưa rõ thì dừng phần liên quan, chuyển tổ trưởng trắc đạc.

<!-- AUDIT26-22 -->
<a id="audit-22"></a>
### R22 · Kỹ sư trắc đạc công trình · Truy điểm hoàn công theo trạm và đợt đo

<!-- completed-R22 -->
**Đã có trong v0.33.0** · [Mẫu và hợp đồng](survey-epochs.md) · [Cách xem bốn ca](assignments.md). Dùng `survey_point_compare` với hồ sơ `review-r22-v1`. Các mô tả ở mốc v0.26.0 phía dưới được giữ để đối chiếu.

```powershell
& $py -B -X utf8 -m examples.workbench.assignments --role R22 --output .qa/R22-kiem
```


[Quy trình và mẫu](#r22) · [Cách đọc danh mục và chạy lệnh](../ROADMAP.md#role-commands) · [Kế hoạch 0.33.0](history/implementation-027-035.md#v0-33)

| Đã có ở v0.26.0 | Ngoài [phần dùng chung](../ROADMAP.md#role-commands) |
|---|---|
| Skill theo nghề và nghiệp vụ | [`vn-construction-surveyor`](../skills/vn-construction-surveyor/SKILL.md) · [`survey-control-review`](../skills/survey-control-review/SKILL.md) · [`live-autocad`](../skills/live-autocad/SKILL.md) |
| Tool trong [hồ sơ nghề](../skills/vn-construction-surveyor/skill.json) | Đọc · `cad_audit`, `qto_diff`, `survey_point_compare` |
| Gợi ý bổ sung | Cần kết nối · `cad_read`, `native_status` |
| Chạy bài chính | `& $py -B -m examples.workbench.trial --role vn-construction-surveyor` |
| Lệnh Hub ← tên tệp đối số | `survey_point_compare` ← `vn-construction-surveyor` |

<!-- ROUTE-TRIAL -->
- **Câu khác cho việc đã có** · “P7 đo hoàn công lệch thiết kế bao nhiêu milimét theo từng trục?” → về bước nhận việc `onboarding_step`.
- **Câu giao việc bổ sung** · “Rà P7 theo trạm và ngày trong sổ đo hoàn công, điểm nào ngoài đợt?” → chọn `survey_point_compare` với `source_id` của hồ sơ `review-r22-v1`.
<!-- /ROUTE-TRIAL -->

Đã tính chênh từng trục và tách P8 thiếu số đo. Chưa đối chiếu nhật ký trạm và cửa sổ thời gian với từng điểm. 0.27 cần cảnh báo khi chưa kiểm được hai thông tin này.

Đã kiểm trên dữ liệu mẫu với [`survey-control-review`](../skills/survey-control-review/SKILL.md) và `survey_point_compare`. [Đối chứng ngoại tuyến và điều kiện thử tại đơn vị](acceptance-35.md).

- **Đầu vào và cách làm** · Nhập danh mục trạm, nhật ký thiết bị, đợt đo, mốc, vị trí, ngày giờ, mã điểm dạng chữ và bản thiết kế đối chứng. Khi thay mốc, xác định tập điểm và biên bản bị ảnh hưởng.
- **Tình huống cần đối chiếu** · P7 đúng trạm cho ΔX +3, ΔY −2, ΔZ +1 mm. Chuyển sang trạm T99 ngoài danh mục hoặc ngày ngoài đợt thì P7 chờ, P8 vẫn thiếu. Điểm 007 khác điểm 7 nếu chưa có bảng nối.
- **Bàn giao** · Giao bảng so trước và sau đo lại, sơ đồ điểm cần xử lý và mã biên bản liên quan cho tổ trưởng trắc đạc và kỹ sư thi công.
- **Thử tại đơn vị** · Dùng CSV xuất từ máy đo, nhật ký trạm và biên bản hoàn công có bản đo lại. Tổ trắc đạc kiểm riêng dấu của ba tọa độ, mã điểm có số 0 đầu và thời điểm đổi mốc.
<!-- /AUDIT26 -->
