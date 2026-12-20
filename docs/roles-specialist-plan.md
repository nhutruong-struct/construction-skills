# Ba vị trí mới, kiểm tra kết cấu và tra cứu tiêu chuẩn

<!-- AUDIT26-START -->
**Rà soát v0.26.0** · [Bảng 36 hồ sơ](../ROADMAP.md#role-audit) · [Lệnh dùng chung](../ROADMAP.md#role-commands)

[34 BIM Specialist](#audit-34) · [35 BIM Consultant](#audit-35) · [36 Kỹ sư Shopdrawing](#audit-36)

Mỗi mục dưới đây có quy trình mẫu và bảng kiểm kê riêng. Bảng phân biệt lệnh trong hồ sơ nghề với lệnh được gợi ý theo bước. Các thao tác thủ công trong phần hướng dẫn chưa mặc nhiên có lệnh tự động. Hai câu thử ghi kết quả định tuyến hiện tại, trước khi bổ sung chức năng. [Đọc cách kiểm](../ROADMAP.md#role-routing). Phần đề xuất sau bảng dùng số liệu giả định, ngưỡng do bài thử đặt ra và chưa có trong bản đang chạy.
<!-- /AUDIT26-START -->

[Trở về lộ trình](history/roadmap-through-026.md#m18) · [BIM Specialist](#r34) · [BIM Consultant](#r35) · [Shopdrawing](#r36) · [Kết cấu và CSI](#csi) · [Tra cứu tiêu chuẩn](#standards)

Ba chức danh đã có trong Hub. [BIM và Shopdrawing](package-inputs.md), [bảng CSI](csi-inputs.md) và [tra cứu tiêu chuẩn](workbench.md) dùng bản trích có nguồn. Các bước thao tác trong phần mềm chuyên ngành là hướng dẫn cho người làm nghề, chưa thử trực tiếp.

**Cách dùng bản ngoại tuyến.** Chạy `examples.workbench.prepare` **một lần** cho cả năm phụ lục. Dùng lại thư mục thử cho các lệnh bên dưới. Đọc các tệp `requests` và `manifest.json` để biết mã nguồn cụ thể. Với hồ sơ thay đổi, tạo mã nguồn riêng, chạy lại các bước liên quan và đổi mã đầu vào theo kết quả mới. Không gán nguồn mẫu cho hồ sơ thực.

Mỗi lệnh kiểm theo nghề cấp mã báo cáo và mã tệp kết quả. [Xem cách xuất JSON, CSV và Excel](workbench.md). Tên tệp, biểu mẫu của đơn vị và tình huống mở rộng trong từng mục là gợi ý bàn giao. [Bộ nghiệm thu](professional-acceptance.md) ghi đúng dữ liệu và những phép kiểm đã chạy.

### Phân biệt vị trí bằng sản phẩm được giao

| Câu giao việc | Đầu mối chính | Việc chuyển cho bên khác |
|---|---|---|
| “Đổi tham số ba cửa theo phiếu, kiểm lại sau khi sửa” | [BIM Modeler](roles-design-plan.md#r29) | Phạm vi thuộc tính và quy tắc dùng lại chuyển Specialist |
| “Mô hình cơ điện bị thiếu trong lần kiểm, xử lý các va chạm tồn thế nào?” | [BIM Coordinator](roles-design-plan.md#r30) | Điều kiện giao nộp bộ môn chuyển Manager |
| “Chốt BEP, trách nhiệm, lịch nộp và người kiểm của từng gói” | [BIM Manager](roles-design-plan.md#r31) | Đánh giá độc lập theo nhiệm vụ tư vấn chuyển Consultant |
| “Chuẩn hóa bộ tham số, thư viện và phép kiểm để lần sau chạy lại được” | [BIM Specialist](#r34) | Người dựng hình xử lý từng lỗi, BIM Manager duyệt bộ quy tắc |
| “Bên chủ đầu tư cần xác định yêu cầu BIM và kiểm mức đáp ứng của bên giao” | [BIM Consultant](#r35) | Bên thuê quyết định lựa chọn và điều kiện chuyển mốc |
| “Triển khai bản vẽ lắp đặt tầng 5 để trình duyệt” | [Shopdrawing](#r36) | Chủ trì thiết kế xử lý thay đổi kỹ thuật, bộ phận hồ sơ phát hành |

**Cách thử trên máy.** Dùng PowerShell 7.3 trở lên với cách truyền đối số mặc định tại thư mục gốc. Các lệnh thử dùng bộ Python đã có trong dự án, tạo một kho SQLite thử riêng. Không khai báo đích Autodesk. `add` lưu bản sao mẫu. `call` trả kết quả JSON, có thể kèm mã báo cáo hoặc mã tệp. Lấy đúng mã do lệnh trả về trong cùng dự án. Chỉ dùng `read_report` khi có `report_id`, đọc tiếp bằng `next_cursor` tới khi giá trị này là `null`.

```powershell
$py = '.\.venv\Scripts\python.exe'
& $py -B -m examples.workbench.prepare
$hub = @('--root','.qa/roles-demo','--project','demo-roles','--mode','read_only')
```

<a id="r34"></a>
## 34 · Chuyên gia kỹ thuật BIM · BIM Specialist

**Mã nghề** `vn-bim-specialist` · Skill `bim-rule-authoring`, `ifc-ids-check`, `live-revit` khi được giao đúng đích.

“Trước khi trả mô hình cho bộ môn, tôi muốn biết tham số nào sai, có bao nhiêu đối tượng thực sự được kiểm và sau khi sửa có phát sinh lỗi mới không?”

1. Xin yêu cầu thông tin, quy ước mã, danh mục thuộc tính, mô hình và danh sách đối tượng dự kiến. Chốt phiên bản IFC, tệp IDS, bộ môn, nhóm đối tượng và người duyệt quy tắc. Với Revit, yêu cầu tên, GUID khi có, kiểu dữ liệu, đơn vị, cấp Type hoặc Instance và mẫu Family đại diện.
2. Lập `Rules.xlsx` theo các cột RuleID, phiên bản, nhóm áp dụng, thuộc tính, kiểu, đơn vị, miền giá trị, mức độ và căn cứ. Tách quy tắc về sự hiện diện khỏi kiểm tra nội dung. Kiểm xung đột giữa quy tắc bắt buộc, cấm và giá trị cho phép.
3. Thử một nhóm nhỏ có đối tượng đúng, thiếu, rỗng và ngoài phạm vi. So số lượng dự kiến với số thực kiểm, số bỏ qua và mã đối tượng. Dùng `revit_review_parameters` cho [bản trích chuỗi tham số](../skills/live-revit/references/parameter-review.md). Muốn kết luận đúng GUID, kiểu và cấp gán phải có nguồn xác nhận các trường đó.
4. Chuyển lỗi cá thể cho Modeler, sai cấu hình lặp lại cho người quản lý thư viện. Kiểm thử lại sau khi sửa trên tập cũ và tập mới. Ghi rõ lỗi mới, còn tồn, đã có căn cứ khắc phục và đối tượng biến mất khỏi phạm vi.

**Lệnh hiện có trên [mẫu IFC và IDS](../examples/openbim/README.md)**

```powershell
& $py -B -m servers.local @hub add walls examples/openbim/walls.ifc
& $py -B -m servers.local @hub add ids examples/openbim/walls.ids
& $py -B -m servers.local @hub call ifc_index '{"model_id":"walls"}'
$check = & $py -B -m servers.local @hub call ifc_validate_ids '{"model_id":"walls","ids_id":"ids"}' | ConvertFrom-Json
$read = @{report_id=$check.report_id; cursor=$null; limit=20} | ConvertTo-Json -Compress
& $py -B -m servers.local @hub call read_report $read
$check
```

Kết quả mẫu có 12 tường IFC4. Quy tắc W01 kiểm đủ 12 tường, trong đó 2 tường không đạt. Báo cáo chỉ ra một đối tượng thiếu FireRating và một đối tượng có giá trị rỗng. Điền giá trị thử có thể đạt kiểm tra hiện diện nhưng không xác nhận tính năng chịu lửa.

**Ca đổi thư viện Revit.** Trong Excel, ghép hai bảng tham số xuất trước và sau khi cập nhật Family theo mã thư viện, GUID và cấp gán. Hai tham số cùng tên nhưng khác GUID phải hiện thành hai dòng riêng. Nếu bản xuất chỉ có tên, hỏi người quản lý thư viện xin bản định nghĩa. Giao bảng đối tượng bị ảnh hưởng và đề nghị thử lại cho BIM Manager.

**Lệnh ngoại tuyến để đóng gói bộ kiểm lặp lại**

```powershell
& $py -B -m servers.local @hub call bim_rule_pack_review '@.qa/roles-demo/requests/vn-bim-specialist.json'
```

Nhận `rules_id`, `scope_id`, `current_report_ids`, `previous_report_ids` và phiên bản thư viện. Giao `RulePack.json`, `Model-QA.xlsx` và bộ ca kiểm lại. Một dòng lỗi phải dẫn được từ RuleID tới phiên bản, GlobalId, giá trị thực, kết quả mong đợi, người sửa và hạn. Sai schema, GlobalId trùng hoặc nguồn thiếu thì không ghi đạt. Thử đổi một Family dùng chung, kiểm số phần tử bị ảnh hưởng trước khi đề nghị áp dụng rộng.

<!-- AUDIT26-34 -->
<a id="audit-34"></a>
### R34 · BIM Specialist · Xác định đúng đối tượng phải áp dụng quy tắc

<!-- completed-R34 -->
**Đã có trong v0.34.0** · [Mẫu và hợp đồng](asset-requirements.md) · [Cách xem bốn ca](assignments.md). Dùng `bim_rule_pack_review` với hồ sơ `review-r34-v1`. Các mô tả ở mốc v0.26.0 phía dưới được giữ để đối chiếu.

```powershell
& $py -B -X utf8 -m examples.workbench.assignments --role R34 --output .qa/R34-kiem
```


[Quy trình và mẫu](#r34) · [Cách đọc danh mục và chạy lệnh](../ROADMAP.md#role-commands) · [Kế hoạch 0.34.0](history/implementation-027-035.md#v0-34)

| Đã có ở v0.26.0 | Ngoài [phần dùng chung](../ROADMAP.md#role-commands) |
|---|---|
| Skill theo nghề và nghiệp vụ | [`vn-bim-specialist`](../skills/vn-bim-specialist/SKILL.md) · [`bim-rule-authoring`](../skills/bim-rule-authoring/SKILL.md) · [`ifc-ids-check`](../skills/ifc-ids-check/SKILL.md) · [`live-autocad`](../skills/live-autocad/SKILL.md) · [`live-navisworks`](../skills/live-navisworks/SKILL.md) · [`live-revit`](../skills/live-revit/SKILL.md) |
| Tool trong [hồ sơ nghề](../skills/vn-bim-specialist/skill.json) | Đọc · `bim_rule_pack_review`, `ifc_index`, `ifc_validate_ids` |
| Gợi ý bổ sung | Cần kết nối · `cad_read`, `native_status`, `navis_read`, `revit_read` |
| Chạy bài chính | `& $py -B -m examples.workbench.trial --role vn-bim-specialist` |
| Lệnh Hub ← tên tệp đối số | `bim_rule_pack_review` ← `vn-bim-specialist` · `ifc_index` ← `vn-bim-coordinator-index` |

<!-- ROUTE-TRIAL -->
- **Câu khác cho việc đã có** · “Rà bộ quy tắc dữ liệu xem tường nào thiếu tham số và tường nào có giá trị rỗng.” → chọn `bim_rule_pack_review`.
- **Câu giao việc bổ sung** · “Chỉ tính lỗi trên tường thuộc khoang phải kiểm và liệt kê đối tượng thiếu phân loại.” → chọn `bim_rule_pack_review` với `source_id` của hồ sơ `review-r34-v1`.
<!-- /ROUTE-TRIAL -->

Đã kiểm tham số thiếu, rỗng, sai phiên bản và lỗi mới sau thay đổi. Cần xác định mẫu số từ điều kiện theo thuộc tính từng đối tượng, kể cả khi thiếu thông tin phân loại.

Đã kiểm trên dữ liệu mẫu với [`bim-rule-authoring`](../skills/bim-rule-authoring/SKILL.md) và `bim_rule_pack_review`. [Đối chứng ngoại tuyến và điều kiện thử tại đơn vị](acceptance-35.md).

- **Đầu vào và cách làm** · Nhận bộ quy tắc, danh mục đối tượng độc lập, phiên bản phân loại, mã đối tượng, thuộc tính, kiểu dữ liệu, cấp kiểu hay cá thể và ngoại lệ có căn cứ. Tách nhóm áp dụng, ngoài phạm vi và chưa xác định trước khi đánh giá.
- **Tình huống cần đối chiếu** · 12 tường có 7 thuộc phạm vi, 4 ngoài phạm vi, 1 chưa phân loại. Trong 7 có 5 đạt, 2 lỗi. Tỷ lệ đạt tính trên 7, phải hiện cả 1 đối tượng chưa xác định. Đổi phiên bản quy tắc phải giải thích thay đổi mẫu số.
- **Bàn giao** · Giao bảng phạm vi, danh sách lỗi theo mã đối tượng và bộ ca kiểm lại cho quản lý thư viện, nhóm dựng hình và BIM Manager. Không sửa Family hoặc tiêu chuẩn dự án.
- **Thử tại đơn vị** · Dùng danh mục đối tượng do bộ môn xuất riêng, hai phiên bản quy tắc và tệp IFC hoặc bảng tham số. Người kiểm chọn trước đối tượng áp dụng, ngoại lệ, thiếu dữ liệu và trường hợp sai kiểu.
<!-- /AUDIT26 -->

<a id="r35"></a>
## 35 · Tư vấn BIM · BIM Consultant

**Mã nghề** `vn-bim-consultant` · Skill `bim-requirements-trace`, `bim-delivery-readiness` và `standards-trace`.

“Chủ đầu tư cần dùng mô hình vào việc gì ở từng mốc, ai sẽ nhận và bằng chứng nào chứng minh dữ liệu dùng được?”

1. Nhận nhiệm vụ tư vấn, yêu cầu trao đổi thông tin (EIR), hồ sơ mời thầu, BEP, ma trận trách nhiệm, kế hoạch giao nộp, dữ liệu vận hành đích và kết quả phỏng vấn. Ghi người ra quyết định. Phân biệt hiện trạng, mục tiêu, yêu cầu hợp đồng và khuyến nghị.
2. Lập ma trận mục tiêu → người sử dụng → sản phẩm → định dạng/phiên bản → đối tượng và thông tin cần có → thời điểm → phép kiểm → bằng chứng → người xác nhận. Thiếu tiêu chí đo được thì soạn câu hỏi làm rõ, chưa tự đặt ngưỡng.
3. Chọn một khu vực thí điểm. Với phối hợp, yêu cầu mô hình đủ bộ môn và bằng chứng kiểm lại. Với tài sản, thử một nhóm thiết bị trong [phạm vi mẫu FM](handover.md). Với số lượng, truy một dòng BOQ về đúng đối tượng và quy tắc đo. Không áp cùng một bộ kiểm cho mọi mục tiêu.
4. So hai cách triển khai về nguồn lực, dữ liệu còn thiếu, trách nhiệm, mốc, điều kiện thành công và chi phí có nguồn. Ghi nhận ý kiến trái chiều. Trả kế hoạch thí điểm, danh sách vấn đề và kiến nghị cho bên thuê.

**Lệnh hiện có kiểm bảng kê giao nộp mẫu**

```powershell
& $py -B -m servers.local @hub add delivered examples/tables/delivery.csv
& $py -B -m servers.local @hub add bep examples/tables/bep.json
& $py -B -m servers.local @hub add matrix examples/tables/matrix.csv
& $py -B -m servers.local @hub call cde_check_delivery '{"manifest_id":"delivered","bep_id":"bep","matrix_id":"matrix"}'
```

Kết quả mẫu có một vi phạm và một mục chưa phân công. Phép kiểm này chưa bao quát mọi yêu cầu của bên thuê. Bước sau phải xét cả yêu cầu không có tệp nộp.

**Ca chủ đầu tư nhận dữ liệu vận hành.** Lấy mẫu nhập tài sản của đơn vị vận hành làm bảng gốc trong Excel hoặc Power Query, ghép bảng xuất từ IFC theo mã tài sản. Lập riêng danh sách thiết bị không ghép được, trường bắt buộc còn trống và mã dùng cho nhiều thiết bị. Nếu thiếu quy ước mã, yêu cầu bên vận hành xác nhận. Giao bên thuê biên bản thí điểm và các yêu cầu cần làm rõ trước khi đưa vào hồ sơ mời thầu.

**Lệnh ngoại tuyến**

```powershell
& $py -B -m servers.local @hub call bim_requirements_trace '@.qa/roles-demo/requests/vn-bim-consultant.json'
```

Nhận `requirements_id`, `scope_id`, `evidence_id`. Mỗi dòng bằng chứng có mã yêu cầu, mã nguồn, lần sửa, mốc, người xác nhận và mã báo cáo nếu có. Giao `BIM-Requirements.xlsx`, `Pilot-plan.xlsx` và `Decision-note.md`. Với 8 yêu cầu bắt buộc, 5 có bằng chứng phù hợp, 2 thiếu, 1 khác lần sửa, cần trả đủ 8 dòng và chỉ ra 3 việc chưa giải quyết. Một tệp dùng cho nhiều yêu cầu phải có căn cứ riêng cho từng dòng. Khi bổ sung đủ, đưa ra đề nghị để người có thẩm quyền xem xét.

<!-- AUDIT26-35 -->
<a id="audit-35"></a>
### R35 · BIM Consultant · Đo mức đáp ứng yêu cầu theo danh mục tài sản độc lập

<!-- completed-R35 -->
**Đã có trong v0.34.0** · [Mẫu và hợp đồng](asset-requirements.md) · [Cách xem bốn ca](assignments.md). Dùng `bim_requirements_trace` với hồ sơ `review-r35-v1`. Các mô tả ở mốc v0.26.0 phía dưới được giữ để đối chiếu.

```powershell
& $py -B -X utf8 -m examples.workbench.assignments --role R35 --output .qa/R35-kiem
```


[Quy trình và mẫu](#r35) · [Cách đọc danh mục và chạy lệnh](../ROADMAP.md#role-commands) · [Kế hoạch 0.34.0](history/implementation-027-035.md#v0-34)

| Đã có ở v0.26.0 | Ngoài [phần dùng chung](../ROADMAP.md#role-commands) |
|---|---|
| Skill theo nghề và nghiệp vụ | [`vn-bim-consultant`](../skills/vn-bim-consultant/SKILL.md) · [`bim-requirements-trace`](../skills/bim-requirements-trace/SKILL.md) |
| Tool trong [hồ sơ nghề](../skills/vn-bim-consultant/skill.json) | Đọc · `bim_requirements_trace`, `cde_check_delivery` |
| Chạy bài chính | `& $py -B -m examples.workbench.trial --role vn-bim-consultant` |
| Lệnh Hub ← tên tệp đối số | `bim_requirements_trace` ← `vn-bim-consultant` · `cde_check_delivery` ← `vn-bim-manager` |

<!-- ROUTE-TRIAL -->
- **Câu khác cho việc đã có** · “Lập bảng yêu cầu thông tin BIM có bằng chứng và yêu cầu nào còn thiếu hoặc sai phiên bản.” → chọn `bim_requirements_trace`.
- **Câu giao việc bổ sung** · “Đo tỷ lệ thiết bị đáp ứng yêu cầu dữ liệu so với danh mục độc lập của chủ đầu tư.” → chọn `bim_requirements_trace` với `source_id` của hồ sơ `review-r35-v1`.
<!-- /ROUTE-TRIAL -->

Đã truy 8 yêu cầu tới chứng cứ, phân biệt thiếu và sai lần sửa. Có một tệp làm bằng chứng chưa cho biết trong đó đủ bao nhiêu tài sản bên thuê yêu cầu.

Đã kiểm trên dữ liệu mẫu với [`bim-requirements-trace`](../skills/bim-requirements-trace/SKILL.md) và `bim_requirements_trace`. [Đối chứng ngoại tuyến và điều kiện thử tại đơn vị](acceptance-35.md).

- **Đầu vào và cách làm** · Nối mục tiêu, mã yêu cầu, mốc, danh mục tài sản do bên thuê cấp, phiên bản dữ liệu bàn giao, trường bắt buộc và ngưỡng thí điểm. Đối chiếu từng mã kể cả tài sản vắng khỏi tệp nhận.
- **Tình huống cần đối chiếu** · Danh mục độc lập 50 thiết bị. Có 47 hợp lệ là 94%, chưa đạt mức mẫu 95%. Đủ 48 là 96%. Dòng trùng không tăng tử số. Không có danh mục độc lập thì chưa công bố tỷ lệ.
- **Bàn giao** · Giao ma trận yêu cầu, danh sách tài sản còn thiếu và phương án thí điểm cho đại diện chủ đầu tư và bộ phận vận hành. Ghi rõ ai xác nhận tiêu chí.
- **Thử tại đơn vị** · Xin danh mục tài sản phía chủ đầu tư, tiêu chí thí điểm và bằng chứng do đơn vị thực hiện nộp. Chọn một yêu cầu có ngoại lệ được xác nhận. Bên nhận tự tính tỷ lệ từ danh mục gốc.
<!-- /AUDIT26 -->

<a id="r36"></a>
## 36 · Kỹ sư triển khai bản vẽ thi công · Shopdrawing

**Mã nghề** `vn-shopdrawing-engineer` · Skill chính `shopdrawing-package-review`. Kết hợp [CAD](../skills/cad-shopdrawing/SKILL.md), [Revit](../skills/revit-model-package/SKILL.md), [BCF](../skills/clash-bcf-review/SKILL.md) và [BBS](../skills/rebar-bbs/SKILL.md) theo bộ môn.

“Tuần sau cần thi công khu B tầng 5. Tôi phải triển khai tờ nào trước, đang thiếu căn cứ gì, vị trí nào phải hỏi thiết kế và hồ sơ nào đủ để trình kiểm tra?”

### Từ hồ sơ đầu vào đến tờ đầu tiên

| Bước | Thao tác của kỹ sư | Sản phẩm và điều kiện đi tiếp |
|---|---|---|
| 1. Nhận phạm vi | Hỏi bộ môn, tầng, trục, khu vực, hạn, định dạng phải nộp, người kiểm và mã gói. Xin bản thiết kế được phép dùng để thi công, bản thay đổi, chỉ dẫn kỹ thuật, biện pháp đã duyệt, số đo hiện trường và phiếu duyệt vật tư | `Drawing-register.xlsx` có số tờ, tên, phân khu, bộ môn, lần sửa, nguồn, hạn và người kiểm. Thiếu bản hợp lệ thì chỉ lập danh mục và yêu cầu bổ sung |
| 2. Kiểm nền | Trên bản sao, đối chiếu lưới trục, cao độ, tọa độ, đơn vị, tham chiếu ngoài, ranh khu vực, bản kiến trúc/kết cấu/MEP và kích thước đối chứng | `Base-check.csv` có tệp nền, lần sửa, điểm kiểm, số đo, đơn vị, chênh lệch. Thiếu tham chiếu hoặc chưa rõ phép đổi hệ thì giữ chờ khu vực ảnh hưởng |
| 3. Xếp thứ tự tờ | Liên kết tờ với mã công việc, ngày cần ngoài công trường và các chi tiết phụ thuộc. Chọn một tờ điển hình cần trước, kiểm khung tên và tỷ lệ, thống nhất cách ghi chú | Sơ đồ chia tờ và danh sách mặt bằng, mặt cắt, chi tiết phóng to, bảng thống kê. Ưu tiên phần chờ phối hợp trước khi nhân rộng |
| 4. Triển khai | Ghi vị trí định vị, chuỗi kích thước, cao độ, ký hiệu, vật liệu, chi tiết và tham chiếu chéo. Tách kích thước thiết kế khỏi số đo hiện trường | Bản nháp một tờ có số hiệu, lần sửa, nguồn đo, chi tiết và danh sách thông tin còn thiếu. Không tự sửa thiết kế để khớp công trường |
| 5. Phối hợp | So mặt bằng với mặt cắt, vị trí xuyên qua kết cấu, lối tiếp cận và khoảng trống theo hồ sơ dự án. Đánh dấu vấn đề theo trục, tầng, chi tiết và tờ bị ảnh hưởng | `RFI-register.xlsx` hoặc dự thảo BCF. Mỗi việc có hình dẫn chiếu được phép dùng, hai nguồn xung đột, câu hỏi, bên trả lời, hạn và mốc ảnh hưởng |
| 6. Tự kiểm và trình | Kiểm từng đoạn và tổng kích thước, số tờ trùng, chi tiết thất lạc, tỷ lệ, lề, chữ, nét, khung tên và phiên bản. Mở lại bản in thử đúng khổ | `Shop-check.xlsx` tách đạt, thiếu dữ kiện và lỗi cần sửa. Chuyển chủ trì bộ môn kiểm tra, chưa phát hành |
| 7. Nhận phản hồi | Lập bảng nhận xét theo số tờ và lần sửa. Cập nhật bản sao sau khi có chỉ dẫn được phép, ghi vùng thay đổi, liên kết phản hồi với RFI, kiểm lại các tờ liên quan | Gói trình lại gồm danh mục, bản nháp, bảng đối chiếu thay đổi và phiếu chuyển. Lưu bản trước. Hồ sơ hoàn công sau thi công cần nguồn đo và xác nhận riêng |

### Chọn lệnh theo công việc

- **AutoCAD.** Trên bản thử tách biệt, xem `XREF` để kiểm tham chiếu, `UNITS` cùng `DIST` để đối chứng kích thước, `LAYER` và `DIMSTYLE` để kiểm cách trình bày. Khi được giao triển khai trên bản sao, dùng `DIM`, `MLEADER`, `MVIEW` và xem trước trong `PLOT`. Kiểm khung nhìn và tỷ lệ từng tờ. Đây là [lệnh AutoCAD](https://www.autodesk.com/shortcuts/autocad), không phải lệnh Hub. [Cách quản lý tham chiếu ngoài](https://help.autodesk.com/cloudhelp/2025/ENU/AutoCAD-Core/files/GUID-A987D2FF-45BD-474E-99C1-E6316A42F667.htm) cần được đối chiếu với thư mục dự án.
- **Bản trích AutoCAD hoặc DXF.** `cad_review_layers` so bảng lớp với quy tắc, `cad_audit` kiểm DXF đã đăng ký, `cad_check_rectangle` cho đường bao chữ nhật đủ điều kiện. `cad_shopdrawing` nhận 1–6 chi tiết gồm các đoạn LINE tạo một vòng ngoài. Tách riêng cung, lỗ, mặt cắt hoặc chi tiết ngoài phạm vi. Không dùng tọa độ dàn trang của mẫu DXF để định vị thi công.
- **Revit.** Chọn đúng mặt bằng, mặt cắt và chi tiết, kiểm phạm vi hiển thị, mẫu khung nhìn, tỷ lệ, tham số và khung tên. Với bản trích, dùng `revit_review_parameters` rồi `revit_model_package` cho Family đặt theo điểm và bố trí tờ trong phạm vi hỗ trợ. Báo ảnh hưởng tới phần tử dùng chung Type. Không suy rằng phần mềm đã tạo tờ hoặc chỉnh RVT.
- **Kiến trúc và hoàn thiện.** Đối chiếu kích thước thông thủy, cao độ trần, cấu tạo, mã cửa và vật liệu theo phòng. Ví dụ VL07 khác VL09 thì đưa vách liên quan vào RFI và giữ các phần khác độc lập.
- **Kết cấu.** Chỉ sử dụng bản tính, bản vẽ và thay đổi đã được xác nhận. Dùng `revit_bbs_review` để so ký hiệu thanh, đường tim, móc, nối và số lượng. Trình kỹ sư kết cấu mọi lỗ mở chưa có căn cứ. Dự trù cắt bằng `bbs_stock_review` không phải lệnh gia công.
- **Cơ điện.** Kiểm mặt bằng phối hợp, cao độ, kích thước tuyến, chi tiết giá đỡ theo hồ sơ cấp, lỗ chờ và khoảng bảo trì. Đối chiếu báo cáo đã lưu bằng `navis_reconcile_saved` khi có cả hai nguồn hoặc `clash_bcf_review` cho sổ vấn đề. Nhận xét chưa được kiểm lại vẫn mở.

### Thử ngoại tuyến trên ba bộ dữ liệu hiện có

```powershell
foreach ($skill in 'cad-shopdrawing','revit-model-package','clash-bcf-review') {
    $case = Get-Content -LiteralPath "skills/$skill/examples/case.json" -Raw -Encoding UTF8 | ConvertFrom-Json
    $payload = $case.input | ConvertTo-Json -Depth 50 -Compress
    & $py -B -m servers.local @hub call $case.tool $payload
}
```

| Kết quả đã quan sát | Bài kiểm tiếp theo khi triển khai |
|---|---|
| [A · DXF mẫu](../examples/trades/samples/A-cad-shopdrawing.dxf) · CT-01 R03, 12,24 m², chu vi 15.600 mm. Trạng thái `review_required` | Đổi hai đoạn X thành 1.202 và 1.798 mm, tổng vẫn đúng. Phải chỉ ra sai từng đoạn và giữ chờ |
| [B · Excel mẫu](../examples/trades/samples/B-revit-model-package.xlsx) · `hold`, lỗi `SHARED_TYPE` khi đổi Finish ảnh hưởng ba cửa hiện hữu và một cửa dự kiến | Chỉ bỏ đề xuất sai phạm vi, đối chiếu lại từng cửa và khung nhìn. Kiểm tờ trùng số, chồng khung nhìn và vượt khung tên |
| [C · BCF mẫu](../examples/trades/samples/C-clash-bcf-review.bcfzip) · 4 kết quả, 1 trùng, 1 vấn đề mới, 1 đề xuất cập nhật. Có mục cần xem xét đóng và mục chưa kiểm lại | Bỏ một mô hình khỏi lần kiểm sau. Phải chỉ rõ phạm vi chưa được kiểm, không tự đóng BCF |

Ba tệp liên kết là mẫu tĩnh của repo. Lệnh trên chỉ lấy phần `input` trong từng ca và trả JSON. Không chạy bộ sinh lại mẫu để xuất hồ sơ công trình.

### Đối số kiểm bộ hồ sơ Shopdrawing

```powershell
& $py -B -m servers.local @hub call shopdrawing_package_review '@.qa/roles-demo/requests/vn-shopdrawing-engineer.json'
```

```json
{"scope":"T05-B","discipline":"MEP","drawing_register_id":"demo-shop-register-r03","references_id":"demo-shop-references","details_id":"demo-shop-details","issue_log_id":"demo-shop-rfi","evidence_ids":["demo-shop-checks"],"previous_register_id":"demo-shop-register-r02","as_of":"2026-07-24"}
```

Từng dòng kết quả có số tờ, phiên bản, chi tiết, mã đối tượng, nguồn, kiểm tra, giá trị kỳ vọng/thực đo, đơn vị, lý do chờ, người xử lý, hạn và mã lần kiểm lại. Nếu có RFI chưa trả lời ảnh hưởng tờ S-05 thì giữ riêng S-05. Trả danh sách tờ khác đủ căn cứ trình kiểm. Dự kiến gói xuất có bản nháp DXF/PDF theo khả năng bộ xuất, bảng Excel và JSON. DWG hoặc RVT chỉ ghi nhận khi có tệp gốc thực sự được tạo, mở lại và kiểm trên phần mềm phù hợp.

<!-- AUDIT26-36 -->
<a id="audit-36"></a>
### R36 · Kỹ sư Shopdrawing · Kiểm bản in thử theo từng tờ và khung nhìn

<!-- completed-R36 -->
**Đã có trong v0.30.0** · [Mẫu và hợp đồng](print-coordination.md) · [Cách xem bốn ca](assignments.md). Dùng `shopdrawing_print_check` với hồ sơ `review-r36-v1`. Các mô tả ở mốc v0.26.0 phía dưới được giữ để đối chiếu.

```powershell
& $py -B -X utf8 -m examples.workbench.assignments --role R36 --output .qa/R36-kiem
& $py -B -m servers.local @hub call shopdrawing_print_check '@.qa/roles-demo/requests/more-r36.json'
```


[Quy trình và mẫu](#r36) · [Cách đọc danh mục và chạy lệnh](../ROADMAP.md#role-commands) · [Kế hoạch 0.30.0](history/implementation-027-035.md#v0-30)

| Đã có ở v0.26.0 | Ngoài [phần dùng chung](../ROADMAP.md#role-commands) |
|---|---|
| Skill theo nghề và nghiệp vụ | [`vn-shopdrawing-engineer`](../skills/vn-shopdrawing-engineer/SKILL.md) · [`shopdrawing-package-review`](../skills/shopdrawing-package-review/SKILL.md) · [`live-autocad`](../skills/live-autocad/SKILL.md) · [`live-navisworks`](../skills/live-navisworks/SKILL.md) · [`live-revit`](../skills/live-revit/SKILL.md) |
| Tool trong [hồ sơ nghề](../skills/vn-shopdrawing-engineer/skill.json) | Đọc · `cad_shopdrawing`, `clash_bcf_review`, `revit_bbs_review`, `revit_model_package`, `shopdrawing_package_review`<br>Lập và duyệt · `docs_propose_batch` |
| Gợi ý bổ sung | Cần kết nối · `cad_read`, `native_status`, `navis_read`, `revit_read` |
| Chạy bài chính | `& $py -B -m examples.workbench.trial --role vn-shopdrawing-engineer` |
| Lệnh Hub ← tên tệp đối số | `shopdrawing_package_review` ← `vn-shopdrawing-engineer` · `docs_propose_batch` ← `sheet-preview` |

<!-- ROUTE-TRIAL -->
- **Câu khác cho việc đã có** · “Kiểm từng đoạn kích thước trên bản vẽ thi công S-05 và RFI còn treo trước khi trình.” → về bước nhận việc `onboarding_step`.
- **Câu giao việc bổ sung** · “Kiểm bản in thử PDF tờ S-05 theo tỷ lệ từng khung nhìn, chỉ ra đoạn đối chứng sai.” → chọn `shopdrawing_print_check` với `source_id` của hồ sơ `review-r36-v1`.
<!-- /ROUTE-TRIAL -->

Đã bắt hai đoạn lệch +2 và −2 mm dù tổng đúng. Cờ đã kiểm in và bản xem trước xuất tờ chưa thay được phép đo trên PDF ứng viên. Xem [trình tự nhận bộ shop](#r36).

Đã kiểm trên dữ liệu mẫu với [`shopdrawing-print-review`](../skills/shopdrawing-print-review/SKILL.md) và `shopdrawing_print_check`. [Đối chứng ngoại tuyến và điều kiện thử tại đơn vị](acceptance-35.md).

- **Đầu vào và cách làm** · Chốt tờ, trục, tầng, bản nền và RFI. Dùng kết quả `shopdrawing_package_review` rồi ghép PDF, SHA-256, trang, khổ, khung nhìn, tỷ lệ, đoạn đối chứng và phiếu đo. Tách tỷ lệ từng khung trên cùng tờ, ghi rõ trang không theo tỷ lệ.
- **Tình huống cần đối chiếu** · Đoạn 3.000 mm ở tỷ lệ 1:50 phải dài 60 mm trên trang. Phiếu đo 57 mm cho lệch −3 mm, vượt ngưỡng mẫu ±0,5 mm. Giữ tờ đó và tờ phụ thuộc. Tờ khác đủ căn cứ vẫn trình kiểm. Không suy kích thước thi công từ ảnh quét.
- **Bàn giao** · Giao danh mục tờ, bảng đo, đánh dấu vị trí sai và danh sách RFI còn ảnh hưởng cho trưởng nhóm Shopdrawing, chủ trì bộ môn và kiểm soát tài liệu. Không tự xuất hoặc phát hành.
- **Thử tại đơn vị** · Lấy một tờ có hai tỷ lệ, bản PDF xuất và bảng đo kiểm độc lập của chủ trì. Khi có bản in giấy, lưu khổ, thiết lập in và kết quả đo riêng. Không dùng kết quả PDF để xác nhận bản in giấy.
<!-- /AUDIT26 -->

<a id="csi"></a>
## Kỹ sư kết cấu · Đối chiếu mô hình CSI, bản tính và bản vẽ

[Phiếu nghề 27](roles-design-plan.md#r27) · Dùng `csi-analysis-review`, `structural-revision-review` và [`standards-trace`](#standards). CSI ở đây là Computers and Structures, Inc.

“Bản vẽ K05 có lỗ mở mới trên dầm D3. Kết quả tính đang dùng có phản ánh thay đổi này chưa? Tải chuyển xuống móng có khớp với bảng nhóm móng đang nhận không?”

### Nhận và kiểm nguồn trước khi so kết quả

1. Xin danh mục mô hình và bản tính, danh mục bản vẽ, cơ sở thiết kế, ghi chú lần sửa, bảng tải trọng và tổ hợp, bảng ánh xạ cấu kiện với BIM, ngày chạy phân tích và nhật ký cảnh báo. Xác định đang kiểm dữ liệu đầu vào, so hai lần tính hay bàn giao phản lực. Nếu chỉ có bản vẽ, lập danh sách cần đối chiếu, chỉ rõ phần chưa có kết quả phân tích.
2. Với ETABS, trên bản sao do đơn vị cung cấp, người lập mô hình có thể dùng [Display → Show Tables](https://docs.csiamerica.com/help-files/etabs/Menus/Display/Show_Tables.htm) để xem bảng, rồi [File → Export → ETABS Tables to Excel](https://docs.csiamerica.com/help-files/etabs/Menus/File/Export/Export.htm). Ghi phiên bản, đơn vị, các trường hợp và tổ hợp đã chọn, phạm vi đối tượng, bộ lọc, số dòng và thời điểm xuất. Một bảng chỉ gồm đối tượng đã chọn không đại diện cho toàn mô hình.
3. Đợt 0.18 ưu tiên bản xuất ETABS và bảng nhận tải dạng Excel hoặc CSV. Lưu tên bảng, tiêu đề cột gốc, đơn vị từng cột, số dòng và dấu kiểm tệp. Ghép tầng, trục, ID bền vững của đối tượng và phần tử phân tích, nút đầu/cuối, trục cục bộ và vị trí lấy kết quả. Khi chia một dầm thành nhiều phần tử, cần bảng ghép có xác nhận. Không dựa vào nhãn D3 duy nhất.
4. So nguồn tính với bản vẽ, BIM và thay đổi liên quan. Ghi riêng thiếu dữ liệu, khác giả thiết, sai khác số và mục cần kỹ sư kiểm lại. Không chuyển kết quả tính cũ thành căn cứ triển khai một thay đổi mới.

| Phần mềm và công việc | Dữ liệu dự kiến đọc theo từng phiên bản | Kiểm tra và bàn giao |
|---|---|---|
| ETABS · nhà nhiều tầng | Tầng, trục, vật liệu, tiết diện, liên kết, tải, nguồn khối lượng, trường hợp phân tích, tổ hợp, độ lệch tầng, chuyển vị, nội lực và phản lực | Kiểm trùng/thiếu mã, khác tầng hoặc tiết diện, trường hợp thiếu kết quả, nguồn khối lượng thay đổi, cảnh báo chưa giải quyết. Giao danh sách tầng, cấu kiện và tờ có liên quan |
| SAFE · sàn và móng | Mặt bằng, tọa độ, cao độ, cột/vách, tải nhận, chiều dày, lỗ mở, dải thiết kế và bảng kết quả chọc thủng nếu có | Đối chiếu điểm đặt, hệ trục, dấu, đơn vị và tổ hợp với bảng chuyển tải. Truy kết quả về đúng vị trí và mô hình, giữ chờ khi thiếu căn cứ |
| SAP2000 · hệ thanh và tấm | Nút, phần tử, trục địa phương, giải phóng liên kết, gối, tải, nội lực tại vị trí dọc phần tử | Rà chiều phần tử, đầu I/J và thay đổi sơ đồ giữa hai lần sửa. Chuyển các mục cần giải trình cho kỹ sư tính toán |
| CSiBridge · khi có hồ sơ cầu | Tuyến, lý trình, nhịp, mặt cắt, gối, giai đoạn và trường hợp tải theo hồ sơ đã giao | Đối chiếu cùng lý trình, hệ trục và giai đoạn. Dùng bộ bảng thử riêng trước khi nhận hỗ trợ |

Tên bảng, cột và các nhóm kết quả phải kiểm lại trên bộ mẫu từng sản phẩm. Giai đoạn sau mới đánh giá [API của CSI](https://www.csiamerica.com/developer) khi có phần mềm, giấy phép và bản thử riêng. Xác nhận sản phẩm, phiên bản, đường dẫn, mã mô hình, lần phân tích và quyền đọc. Không tự kết nối phiên đang mở, chạy phân tích, thay đổi mô hình hay ghi lại tệp.

### Lệnh ngoại tuyến và dữ liệu chuyển bước

Dùng cấu hình thử ở đầu trang. Mỗi yêu cầu trỏ đến nguồn đã đăng ký, ví dụ `requests/csi-import.json` dưới đây. Tất cả mã và dữ liệu trong ví dụ là giả định.

```json
{"product":"ETABS","version":"demo-01","source_id":"etabs-k04","mapping_id":"columns-01","units_id":"units-01","analysis_revision":"K04","scope_id":"block-b"}
```

```powershell
& $py -B -m servers.local @hub call csi_tables_import '@.qa/roles-demo/requests/csi-import.json'
& $py -B -m servers.local @hub call csi_model_audit '@.qa/roles-demo/requests/csi-audit.json'
& $py -B -m servers.local @hub call csi_results_compare '@.qa/roles-demo/requests/csi-compare.json'
& $py -B -m servers.local @hub call structural_revision_reconcile '@.qa/roles-demo/requests/vn-structural-engineer.json'
```

| Bước | Yêu cầu và kết quả dự kiến |
|---|---|
| Nhập bảng | `csi_tables_import` kiểm cấu hình sản phẩm, phiên bản, tiêu đề, đơn vị và phạm vi. Dùng `result_id` làm `analysis_export_id` cho bước sau. Giữ riêng bảng chưa đọc được và tách lỗi theo nguồn |
| Kiểm mô hình | `csi_model_audit` nhận `analysis_export_id`, `drawing_register_id`, `member_map_id`, `design_basis_id`. Xuất `model-review.xlsx` cùng `report_id`, ghi dòng nguồn và cấu kiện liên quan cho từng sai khác |
| So hai lần phân tích | `csi_results_compare` nhận `before_id`, `after_id`, `member_map_id`, `comparison_id`. So cùng trường hợp/tổ hợp, bước, thành phần và vị trí. Xuất `result-delta.csv`. Nếu chỉ có một lần tính, bỏ qua bước này |
| Đối chiếu bảng giao nhận | `structural_revision_reconcile` nhận `analysis_export_id`, `receiving_table_id`, `member_map_id`, `comparison_id` như [ca C01–C04](roles-design-plan.md#r27). Xuất `reaction-transfer-review.csv` cho hai bên kiểm trước khi dùng |

`comparison_id` xác định ánh xạ hệ tọa độ, quy ước dấu phản lực và tải truyền, đơn vị, tổ hợp và dung sai có nguồn. Ghi riêng lực kN, mô men kN·m, kích thước m hoặc mm. Không ghép các cực trị của bao nội lực thành một bộ lực đồng thời. Không tự đổi dấu theo tên bảng. Nếu thiếu quy ước hoặc không ghép được, trả nguyên giá trị mỗi bên và nêu phần chưa thể so.

**Ca nghiệm thu.** Kích thước 0,35 m và 350 mm của cùng tiết diện phải khớp. Dầm D3 có lỗ mở ở K05 trong khi lần tính cuối ghi K04 phải xuất hiện trong danh sách cần kiểm lại, kèm tờ bị ảnh hưởng. Với cùng tổ hợp U01 và quy ước dấu, nguồn 435.000 N so với bảng nhận 450 kN ở C04 phải báo chênh +15 kN theo chiều nhận trừ nguồn. Thử lại với sai tổ hợp, đảo trục chưa xác nhận và kết quả chỉ có giá trị bao. Cả ba phải ghi rõ vì sao chưa thể đối chiếu.

Giao danh sách tồn tại và bằng chứng cho người tính và người kiểm độc lập. Chỉ chuyển phần đã được xác nhận cho Shopdrawing. Để so phương án theo lưới trục, cơ sở và tải do kỹ sư cung cấp, dùng lệnh sau. Bộ đối chiếu không xác nhận khả năng chịu lực hoặc thay thế thẩm tra.

```powershell
& $py -B -m servers.local @hub call design_structural_options '@.qa/roles-demo/requests/structural-options.json'
```

<a id="standards"></a>
## Tra cứu tiêu chuẩn, quy chuẩn và chỉ dẫn kỹ thuật

Dùng chung `standards-trace` cho 38 vị trí. Bắt đầu từ câu hỏi cụ thể, ví dụ “Hồ sơ yêu cầu kiểm nội dung nào cho cấu kiện này? Bản tiêu chuẩn trong thuyết minh có đúng với danh mục áp dụng đã chốt cho dự án không?”. Với QS, tra căn cứ đo bóc của hạng mục. Với QA/QC, tra căn cứ của chỉ tiêu trên phiếu thử. Với tổ đội, trả đúng hướng dẫn đã được xác nhận, kèm người tiếp nhận khi có vướng mắc.

1. **Chốt phạm vi.** Ghi địa điểm, bộ môn, loại công trình, giai đoạn, ngày cần tra, nội dung cần kiểm, danh mục áp dụng và lần sửa của hồ sơ. Tách quy chuẩn (QCVN), tiêu chuẩn (TCVN và các bộ khác), chỉ dẫn kỹ thuật, hợp đồng, yêu cầu của chủ đầu tư và quy tắc nội bộ thành các nguồn riêng.
2. **Tìm đúng tài liệu.** Tra trước trong danh mục cục bộ. Khi được phép truy cập nguồn ngoài, chỉ gửi thông tin tra cứu công khai. Ví dụ tra số hiệu [TCVN 5574:2018 tại VSQI](https://tieuchuan.vsqi.gov.vn/tieuchuan/view?sohieu=TCVN+5574%3A2018) và tra văn bản ban hành, sửa đổi trên [Cổng văn bản Chính phủ](https://vanban.chinhphu.vn/). Ví dụ này dùng để thử tìm kiếm, chưa xác định tiêu chuẩn áp dụng cho công trình nào.
3. **Đối chiếu phiên bản.** Ghi cơ quan ban hành, số hiệu, tên, năm, bản sửa đổi, thay thế, ngày ban hành, ngày hiệu lực nếu có, điều khoản chuyển tiếp, nguồn và ngày tra. Kiểm riêng mốc hợp đồng và căn cứ của dự án. Nếu nhiều nguồn khác nhau, trình từng căn cứ và chuyển người có thẩm quyền xác nhận. Không mặc định bản mới nhất phù hợp.
4. **Truy đến điều, bảng hoặc hình.** Chỉ dùng nội dung được phép đọc. Ghi vị trí, điều kiện áp dụng, ngoại lệ, đơn vị, đầu vào và người kiểm. Nếu chỉ có danh mục, trả thông tin thư mục và yêu cầu cung cấp bản được phép dùng. Không tự đặt số điều, ngưỡng hay trích lại tài liệu hạn chế vào repo, website hoặc gói phát hành.
5. **Áp dụng có kiểm soát.** Quy tắc số đã được người phụ trách xác nhận mới chuyển sang bộ kiểm. Tách điều cần nhận định chuyên môn và các điều kiện ngoài khả năng kiểm. Khi đổi phiên bản, đánh dấu quy tắc, báo cáo và tờ bị ảnh hưởng để rà lại.

### Lệnh tra cứu theo danh mục được phép dùng

```powershell
& $py -B -m servers.local @hub call standard_lookup '@.qa/roles-demo/requests/std-search.json'
& $py -B -m servers.local @hub call standard_clause_trace '@.qa/roles-demo/requests/std-trace.json'
```

- `standard_lookup` nhận `query`, `discipline`, `jurisdiction`, `edition`, `as_of`, `catalog_id`. Mở tệp JSON theo `result_id` để đọc `data.candidate_ids` cùng số hiệu, lịch sử, nguồn, thời điểm kiểm và mức quyền đọc. Nếu thiếu năm, liệt kê các bản ứng viên.
- `standard_clause_trace` nhận `candidate_id`, `scope`, `project_rules_id`, `as_of`, `licensed_asset_id` khi có. Xuất `standards-register.xlsx` và `clause-trace.csv` theo từng yêu cầu, vị trí trong tài liệu, bằng chứng, giới hạn sử dụng, người kiểm và việc đang chờ. Chỉ cho liên kết đến bản nội bộ với người có quyền.

### Lệnh kiểm số đã có

Khi đã đăng ký dữ liệu và bộ quy tắc phù hợp, dùng [`design_check_rules`](../servers/extras.py). Hai ID dưới đây là ví dụ, người triển khai cần chuẩn bị dữ liệu thử tương ứng.

```powershell
& $py -B -m servers.local @hub call design_check_rules '{"model_id":"facts-demo","rulepack_id":"rules-demo","jurisdiction":"DEMO","edition":"R01"}'
```

Công cụ hiện hỗ trợ `min`, `max`, `equal` cho số có cùng đơn vị, trả `report_id`, `passed`, `failed`, `unknown`. Đây là phép so dữ liệu theo bộ quy tắc được cung cấp. Việc duyệt căn cứ thuộc quy trình bên ngoài Hub.

**Ca nghiệm thu tra cứu.** Hai bản cùng số hiệu khác năm phải được tách. Bản chưa hiệu lực ở ngày chốt, văn bản có chuyển tiếp chưa rõ, nguồn trái chỉ dẫn dự án hoặc bản chỉ có thông tin thư mục đều phải nêu rõ vướng mắc.

**Ca kiểm số đã chạy trong bộ nhớ.** Với quy tắc giả định `h` tối thiểu 350 mm, ba dòng 350 mm, 340 mm và 350 thiếu đơn vị lần lượt trả về đạt, không đạt và chưa xác định. Đổi `edition` từ R01 sang R02 trong lời gọi, giữ bộ quy tắc R01, nhận `RULE_SCOPE_MISMATCH`. Ngưỡng này chỉ để thử mã, không lấy từ tiêu chuẩn.
