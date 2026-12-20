# Rà quy tắc BIM, yêu cầu của bên thuê và gói Shopdrawing

Dùng các lệnh 0.18.0 trên tệp đã đăng ký trong cùng kho dự án. Công cụ trả dòng kiểm, chỉ số và hồ sơ nháp để người có thẩm quyền xem xét. Dùng `read_report` với `report_id` để đọc theo trang và xuất `result_id` để lấy đầy đủ nguồn, giá trị và thay đổi. Một kết quả có thể dẫn sang tệp bản vẽ, bản trích hoặc báo cáo trong kho.

## Chuẩn bị tệp

Mỗi đối số `*_id` hoặc phần tử `*_ids` là mã đăng ký cục bộ, ví dụ `wall-qa-r02`. Dùng ký tự ASCII gồm chữ, số, dấu chấm, gạch ngang và gạch dưới. Ký tự đầu là chữ hoặc số. Dùng mã mới khi nội dung tệp thay đổi. Kho có thể chứa IFC, IDS và báo cáo của những lệnh khác. Hồ sơ đầu vào có cấu trúc ở trang này dùng JSON UTF-8.

Các tệp JSON dùng trường `profile` trong bảng dưới. Những cấu trúc này khai báo toàn bộ khóa, kể cả các khóa có giá trị `null`. Dùng `[]` với danh sách chưa có mục. Mã phiên bản và mã định danh phải so khớp nguyên văn. Ngày theo `YYYY-MM-DD`.

Khai báo đủ bốn khóa trong mỗi trích dẫn `source`.

| Khóa | Giá trị |
|---|---|
| `asset_id` | Mã của chính tệp làm căn cứ, đã đăng ký trong kho |
| `revision` | Lần sửa nghiệp vụ của tài liệu, ví dụ `R03` |
| `locator` | Vị trí đủ cụ thể để người kiểm tìm lại, ví dụ `§ W01`, số hàng, số tờ, chi tiết hoặc GlobalId |
| `digest` | `revision` do `inspect_asset` trả về cho tệp đó, cũng là SHA-256 của nội dung đã đăng ký |

Công cụ đọc tệp đã đăng ký để đối chiếu dấu kiểm. Tệp đã đọc được ghi trong `trace.sources` và trang **Nguồn** của bảng tính.

Khi dùng kết quả từ báo cáo hiện có, đặt `report` theo `{ "report_id": "rep_…", "subject": "mã dòng", "rule": "mã phép kiểm" }`. Cần chọn đúng một dòng thực tế bằng cặp `subject` và `rule`. Một con số tổng, một mã báo cáo chung hoặc một báo cáo chỉ có dòng lỗi chưa đủ để suy ra kết quả cho mọi đối tượng. Mã `report_id` cần thuộc kho đang dùng. Khi `report` là `null`, bản trích có trách nhiệm chứng minh quan sát hoặc phép kiểm qua đúng tệp, vị trí và người xác nhận theo nghiệp vụ.

## `bim_rule_pack_review`

```json
{"rules_id":"demo-wall-rules","scope_id":"demo-wall-scope","current_report_ids":["demo-wall-qa-m02"],"previous_report_ids":["demo-wall-qa-m01"],"library_version":"L02"}
```

| Tệp | Profile | Nội dung |
|---|---|---|
| `rules_id` | `bim-rules-v1` | `revision`, `scope`, danh sách `rules` và `exceptions` |
| `scope_id` | `bim-rule-scope-v1` | `scope`, `model_id`, `model_revision`, `schema`, `as_of`, `complete`, `objects`, `changed_families`, `previous` |
| Các phần tử trong `current_report_ids` và `previous_report_ids` | `bim-rule-observations-v1` | `scope`, `model_id`, `schema`, `model_revision`, `rule_pack_revision`, `library_version`, `checks` |

- Quy tắc có `id`, `version`, `category`, `property`, `guid`, `data_type`, `unit`, `binding`, `test`, `allowed`, `severity`, `source`, `owner` và `due`. Kiểu gồm `text`, `number`, `integer`, `boolean`. Cấp gán gồm `instance`, `type`, `property-set`. Dùng `unit: "none"` cho văn bản hoặc giá trị vô thứ nguyên. Quy tắc `present` kiểm hiện diện. `nonblank` kiểm có nội dung. `allowed` so danh mục giá trị đúng kiểu, có phân biệt chữ hoa và chữ thường. `forbidden` yêu cầu thuộc tính vắng mặt. `severity` nhận `error` hoặc `warning` và cho biết mức độ của quy tắc dự án.
- Phạm vi liệt kê `objects` có `id`, `category`, `family`. IFC nhận `IFC2X3`, `IFC4` và `IFC4X3_ADD2`, mã đối tượng dùng GlobalId IFC. Bản trích Revit dùng `REVIT` và mã ổn định. Khi danh sách chưa đầy đủ, đặt `complete: false`. Ghi tên Family đã đổi đã đối chiếu trong `changed_families`. Báo cáo liệt kê đối tượng của những Family đã biết, cùng phiên bản thư viện cần kiểm. Nếu có lượt trước, `previous` có `model_revision`, `rule_pack_revision`, `library_version`. Nếu chưa có, đặt `previous: null` và `previous_report_ids: []`.
- Quan sát có `rule_id`, `rule_version`, `object_id`, `property`, `state`, `metadata`, `value`, `source`, `report`. `state` nhận `observed`, `missing`, `unread`. `metadata` là `null` khi chưa thấy thuộc tính, hoặc là bộ `guid`, `data_type`, `unit`, `binding`. Dùng `value: null` khi thiếu và `value: ""` khi có mặt nhưng rỗng. Tệp nguồn của một quan sát ghi lần sửa mô hình ghi trong bản quan sát. Công cụ giữ nguyên đơn vị được khai báo và báo khi khác quy tắc.
- Ngoại lệ có `rule_id`, `rule_version`, `object_id`, `reason`, `owner`, `expires` và `source`. Ngoại lệ có căn cứ và còn hạn chuyển lỗi thành cảnh báo riêng, giữ kết quả gốc. `checked` gồm dòng đạt, lỗi và lỗi có ngoại lệ. `unknown` chưa được tính đã kiểm.

Mỗi dòng kết quả có mã quy tắc, lần sửa bộ quy tắc, mã đối tượng, giá trị thực, kỳ vọng, nguồn và người xử lý. Khác schema, phiên bản thư viện, GUID hoặc cấp gán đều có dòng cần xác minh hoặc dòng lỗi. Nếu hai lượt kiểm cùng cặp quy tắc và đối tượng có căn cứ, báo cáo chỉ ra lỗi mới, còn tồn hoặc đã khắc phục. Đối tượng rời danh sách hiện tại được liệt kê riêng. Mẫu có 12 tường, 10 đạt, 1 thiếu FireRating và 1 rỗng. `W01` kiểm nội dung thuộc tính. Xác nhận tính năng chịu lửa vẫn do người kiểm hồ sơ thực hiện.

## `bim_requirements_trace`

```json
{"requirements_id":"demo-eir","scope_id":"demo-eir-scope","evidence_id":"demo-eir-evidence"}
```

| Tệp | Profile | Nội dung |
|---|---|---|
| `requirements_id` | `bim-requirements-v1` | `scope`, `milestone`, `revision`, `requirements` |
| `scope_id` | `bim-requirements-scope-v1` | Cùng `scope`, `milestone` và `requirements_revision`, người quyết định `client_decision_owner`, phạm vi và điều kiện thí điểm trong `pilot` |
| `evidence_id` | `bim-requirement-evidence-v1` | `links` gắn bằng chứng với từng mã yêu cầu |
| Tệp xác nhận trong `links[].source.asset_id` | `bim-requirement-confirmations-v1` | `scope`, `milestone`, `revision`, danh sách `records` |

- Mỗi yêu cầu có `id`, `priority`, `basis`, `objective`, `user`, `deliverable`, `format`, `target_revision`, `objects`, `criterion`, `check_method`, `reviewer`, `owner`, `due` và `source`. `priority` nhận `mandatory` hoặc `advisory`. `basis` nhận `contract`, `client_requirement`, `recommendation` hoặc `current_state` để truy tính chất của yêu cầu. Nếu chưa có tiêu chí xác minh, đặt `criterion: null` để chuyển câu hỏi cho người phụ trách.
- Mỗi liên kết có `id`, `requirement_id`, `scope`, `milestone`, `format`, `confirmer`, `source`, `report`, `outcome`. Dùng `pass`, `fail` hoặc `unknown`. Trong tệp xác nhận, mỗi dòng có `locator`, `requirement_id`, `format`, `confirmer`, `outcome`, `basis` và `report`. Dùng đúng `locator` của dòng trong `link.source`. `basis` dẫn đến tệp gốc hoặc nhận `null` khi người kiểm ghi nhận trực tiếp tại dòng xác nhận.
- Dùng cùng tham chiếu `report` trong dòng xác nhận và liên kết khi đối chiếu báo cáo `bim_handover`, IFC/IDS hoặc giao nộp CDE. Dòng đạt trong báo cáo cần đi kèm xác nhận đúng mã yêu cầu, phạm vi, mốc và lần sửa. Hồ sơ cũ dẫn thẳng đến báo cáo hoặc tệp gốc cần bổ sung tệp xác nhận và chuyển trích dẫn gốc vào `basis`. Người ghi trong `confirmer` vẫn chịu trách nhiệm về nội dung xác nhận.
- `pilot` có `area`, `readiness_condition`, `recipients`, `alternatives`. Mỗi phương án có `id`, `resources`, `gaps`, `owner`, `milestone`, `cost_basis`. Dùng trích dẫn hoặc `null` cho căn cứ chi phí.

Một tệp có thể hỗ trợ nhiều yêu cầu. Dẫn từng yêu cầu đến một vị trí xác nhận riêng. Kết quả mẫu giữ cả tám yêu cầu bắt buộc, gồm năm đủ bằng chứng, hai thiếu và một sai lần sửa. Ba dòng chờ có `next_owner`, người xác nhận, hạn và người ra quyết định. Xem `data.pilot` để lập kế hoạch thí điểm theo hồ sơ đã giao.

## `shopdrawing_package_review`

```json
{"scope":"T05-B","discipline":"MEP","drawing_register_id":"demo-shop-register-r03","references_id":"demo-shop-references","details_id":"demo-shop-details","issue_log_id":"demo-shop-rfi","evidence_ids":["demo-shop-checks"],"previous_register_id":"demo-shop-register-r02","as_of":"2026-07-24"}
```

Các tệp dưới có `scope`, `discipline` và `package_revision`. Phiên bản gói có thể khác lần sửa riêng của một tờ. Bản trước dùng cùng phạm vi và bộ môn, khác lần sửa gói. Nếu chỉ có một bản, đặt `previous_register_id: null`.

| Tệp | Profile | Nội dung |
|---|---|---|
| `drawing_register_id`, `previous_register_id` | `shop-register-v1` | `sheets` gồm `id`, `number`, `revision`, `title`, `owner`, `reviewer`, `due`, `source`, `references`, `detail_ids`, `chain_ids`, `required_checks`, `dimension_exempt_reason`, `layout` |
| `references_id` | `shop-references-v1` | `references` gồm `id`, `kind`, `status`, `source`, `basis_checked` |
| `details_id` | `shop-details-v1` | `details` gồm `id`, `sheet`, `sheet_revision`, `object_id`, `source`, `required_sheets`, `state` |
| `issue_log_id` | `shop-issues-v1` | `issues` gồm `id`, `status`, `affected`, `question`, `object_id`, `location`, `owner`, `due`, `references`, `resolution` |
| Các phần tử trong `evidence_ids` | `shop-checks-v1` | `dimensions` có chuỗi kích thước và `checks` có kết quả bổ sung đã đối chiếu |

- Trong danh mục tờ, `references` và `required_sheets` trong sổ chi tiết dùng cặp `id`, `revision`. `layout` ghi `title_block`, `scale`, `viewport`, `print` bằng `true`, `false` hoặc `null`. Tờ cần tối thiểu một bản thiết kế hợp lệ, có căn cứ và đã kiểm nền. Căn cứ có `kind` là `design`, `change`, `survey`, `method`, `material` hoặc `xref`, `status` là `allowed`, `superseded` hoặc `unverified`. `basis_checked` truy về phép kiểm lưới trục, cao độ, tham chiếu ngoài hoặc đơn vị theo nguồn đã cấp. Tờ sơ đồ chưa có chuỗi kích thước cần nêu `dimension_exempt_reason` rõ ràng.
- Chỉ đưa tờ bắt buộc vào `required_sheets`. Nếu tờ bắt buộc còn chờ sửa hoặc làm rõ, các tờ phụ thuộc cũng chờ theo chuỗi dẫn chiếu. Dòng `SHOP_CROSS_REFERENCE` cho biết tờ cần xử lý.
- Một chuỗi có `id`, `sheet`, `sheet_revision`, `object_id`, `unit`, `tolerance`, `total_tolerance`, `source` và `segments`. Mỗi đoạn có `id`, `expected`, `actual`. Giá trị và dung sai dùng cùng đơn vị `mm` hoặc `m`. Chênh lệch bằng thực đo trừ kỳ vọng. Cả đoạn và tổng dùng ngưỡng so tuyệt đối, chấp nhận trường hợp bằng đúng dung sai. Nếu chưa đo, đặt `actual: null`. Nếu chưa có quy định dung sai, đặt `tolerance` hoặc `total_tolerance` bằng `null`.
- Mỗi dòng `checks` có `id`, `sheet`, `sheet_revision`, `object_id`, `source`, `outcome`, `report`. Gắn mã trong `required_checks` để truy phép kiểm theo hồ sơ bộ môn. Nếu dùng kết quả từ CAD, Revit, BBS hoặc BCF, ghi vị trí trong bản trích hoặc tham chiếu dòng báo cáo khớp lần sửa.
- `affected` trong RFI là danh sách cặp `sheet`, `revision`. `status` nhận `open`, `answered`, `resolved`. Khi đã xử lý, `resolution` có `source`, `checked_by`, `covered_sheets` và `retest`. `covered_sheets` dùng cặp `sheet`, `revision`. `retest` là tham chiếu dòng kiểm đạt hoặc `null` nếu người kiểm ghi nhận trực tiếp tại nguồn. Với tờ qua lần sửa mới, cần đối chiếu lại phiên bản chịu ảnh hưởng. Giữ mã RFI, câu hỏi, vị trí, đối tượng, người trả lời, hạn và trạng thái quá hạn.

Ca mẫu có hai đoạn kỳ vọng 1.200 và 1.800 mm, thực đo 1.202 và 1.798 mm. Với dung sai 1 mm, tổng 3.000 mm đạt và hai đoạn đều vượt dung sai. Tờ S-05 chờ sửa và làm rõ RFI-17. Tờ S-06 có đủ căn cứ để chuyển trình kiểm. Sổ đối chiếu danh mục ghi các tờ thêm, bỏ hoặc đổi giữa hai lần sửa. Kết quả mang trạng thái `review_draft` và trường `issued: false`.

## Kiểm trên mẫu ngoại tuyến

Các tệp JSON và đối số đầy đủ của ba ca nằm trong mô-đun mẫu. Chạy lệnh kiểm từ thư mục gốc. [Mô-đun mẫu](../examples/workbench/packages.py)

```powershell
$env:PYTHONUTF8 = '1'
& .\.venv\Scripts\python.exe -B -m unittest -v tests.test_package_reviews
```

Bộ kiểm dùng kho trong bộ nhớ. Bài phát lại lấy GlobalId và FireRating từ [tệp IFC mẫu](../examples/openbim/walls.ifc), chạy [IDS mẫu](../examples/openbim/walls.ids) bằng thư viện rồi nối đúng hai dòng lỗi. Các bài còn lại dùng bằng chứng giả định, kiểm thiếu dữ kiện, sai nguồn và phiên bản, ngoại lệ, trùng mã, xác nhận RFI và phép cộng theo từng đoạn. Dữ liệu công trình thật, bản in, quy trình duyệt, CDE và các ứng dụng Autodesk cần xác minh riêng khi có phạm vi thử phù hợp.
