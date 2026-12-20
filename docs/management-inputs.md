# Giao ban ca, theo dõi phản hồi và dự báo chi phí

Ba lệnh dùng [bản trích giả định](../examples/workbench/management.py) để kiểm quy trình bàn giao. Giữ người nhận và vị trí dòng nguồn khi trả lại hồ sơ. Kết quả không phân công tổ đội, cho phép thi công, xác nhận đóng việc, duyệt chi phí hay nộp hồ sơ.

Chỉ tiêu RFI (`issues.baseline`, `issues.value`), lượng báo ca và nghiệm thu (`logs.reported`, `logs.accepted`) và số lượng QS trong dự báo chi phí dùng [quy ước số thập phân trong JSON](commercial-inputs.md). `"1.234"` và `"300.125"` được đọc là số thập phân mà không cảnh báo về dấu phân cách. Khi gặp `"1.250"`, lệnh dừng để kiểm cách ghi số của cả bảng. Đối chiếu với người lập để chọn `1250` hay `"1.25"`.

## Lấy mẫu và kiểm lại

Trong PowerShell tại thư mục gốc, chọn một thư mục mới cho mỗi lần xuất.

```powershell
$py = '.\.venv\Scripts\python.exe'
& $py -B -X utf8 -m unittest tests.test_controls_management -v
& $py -B -X utf8 -m examples.workbench.trial --case project_forecast_review --output .qa/pm-a
& $py -B -X utf8 -m examples.workbench.trial --packet .qa/pm-a/packet.json --output .qa/pm-b
```

Đối số `source_id` trỏ đến một tài sản JSON trong `assets` của gói. Đầu tài sản chính có `profile` bằng `management-v1` và `as_of` là thời điểm chốt kèm múi giờ. Ghi trên từng nguồn và đầu tài sản các trường `project`, `ref`, `revision`, `date`, `locator` cho công trình, số hiệu, lần sửa, ngày và vị trí dòng hoặc trang. Áp dụng cùng [quy ước về số và chứng từ lặp](commercial-inputs.md). Ngày ghi theo `YYYY-MM-DD`. Chỉ dùng bảng rỗng `[]` sau khi đã xác nhận không có dòng.

Trong `result.json`, xem chỉ tiêu tại `summary`, chi tiết tại `rows`, bảng bàn giao tại `data` và mã SHA-256 của các nguồn đã đọc tại `trace.sources`. Tìm việc chờ qua các dòng `fail`, `unknown`, `warning` trong `review.csv` và trang **Đối chiếu** của `review.xlsx` nếu có thư viện Excel. Bản trích phục vụ kiểm số liệu khai báo, chưa kiểm chứng hồ sơ gốc tại công trường.

## 17 · Chỉ huy trưởng công trường

`site_shift_review` nhận `work_day`, `shift`, `start`, `end`, `emergency_active` và đầu mối `emergency_contact`. Dùng ngày giờ ISO có múi giờ cho cả hai đầu ca. Khi nguồn báo tình huống khẩn cấp đang diễn ra, dừng tổng hợp giao ban và hiện đầu mối theo quy trình dự án. Công cụ không tự gửi thông báo.

Ba bảng dưới đây ghi cùng `work_day`, `shift`, `slot_id`, `task_id`, `crew_id`, `area` gồm tầng và trục, `unit`, `drawing_id` và `drawing_revision`.

| Bảng | Thông tin và phép kiểm |
|---|---|
| `slots` | Tối đa 128 đăng ký. Ghi `start`, `end`, `owner`, `machine_id` hoặc `null` nếu không dùng máy. Hai khoảng chạm đầu cuối không trùng. Trùng khu, tổ hay máy trong cùng khoảng chỉ tính một xung đột cho mỗi cặp |
| `handovers` | Mỗi đăng ký có phiếu bàn giao, `confirmed` và `receiver`. Thiếu xác nhận, khác vị trí hay sai lần sửa thì giữ chờ |
| `logs` | Tách tổ báo `reported` và nghiệm thu `accepted` theo `record_id`. Không gán lượng đã nghiệm thu nếu biên bản còn thiếu, trùng nhiều dòng chưa phân bổ hoặc lượng vượt số báo |

Mẫu tầng 5 có hai tổ đăng ký khu B trùng từ 9 đến 10 giờ. Tổ 1 thiếu xác nhận bàn giao. Khu C còn một việc độc lập để trình xem xét. Đọc `data.conflicts` theo cặp, `data.slots` theo dòng. Đội trưởng, kỹ sư hiện trường và QA/QC đối chiếu trước khi trình chỉ huy trưởng.

**Bàn giao liên ca.** Mẫu `linked_shift()` dùng tầng 4 khu B. Bảng `links` có tối đa 32 dòng. Mỗi dòng dẫn `source_id` đến bản trích gốc trong gói, kèm `scope`, `area`, `work_day`, `shift` và `kind`. Dùng một khu cho mỗi sổ, cùng ngày chốt. Phải giữ đủ tài sản đối chứng mà sổ dẫn đến. Chương trình tính lại theo [nghiệp vụ ca](shift-inputs.md), ghi `data.linked` và chuyển các việc chờ cùng mã nguồn. Sổ thiếu hoặc lệch ca thì rà lại trước khi xem xét việc độc lập.

| `kind` | Kết quả mẫu |
|---|---|
| `production` | Tổ báo 32 m² gồm 4 m² làm lại. Sổ kỹ sư có 15 m² chưa làm, 15 m² cần biên bản. Không cộng hai sổ với nhau |
| `tools` | Dụng cụ MC-6 chưa đủ phiếu bàn giao |
| `hse` | H02, H03 chờ phụ trách an toàn kiểm lại |
| `machine` | Ca máy 8 giờ gồm 5 giờ làm, 2 giờ chờ và 1 giờ bảo trì. Ghi 18 chuyến, chưa suy ra thể tích |

## 19 · Điều phối dự án

`rfi_revision_review` ghép `issue_id` mã phiếu, `issue_revision` lần phát hành, `discipline` bộ môn và `transmittal` mã phiếu chuyển. Dùng một bản ghi cho từng lần phát hành của một yêu cầu trong một bộ môn. Hai phiếu chuyển khác nhau cho cùng lần phát hành cần được làm rõ.

- `issues` ghi `kind` bằng `rfi` cho yêu cầu làm rõ hoặc `submittal` cho hồ sơ trình duyệt, `change` nội dung thay đổi, `owner` người phụ trách và `milestone` mốc chịu ảnh hưởng.
- `transfers` ghi `received_on` ngày nhận từ ngày chuyển đến ngày chốt. Chỉ tính hạn khi có căn cứ `basis` và số ngày lịch `calendar_days` từ 0 đến 3.660. Hạn bằng ngày nhận cộng số ngày đã cho. Lịch làm việc hoặc điều kiện khác cần người phụ trách kiểm riêng.
- `responses` ghi `responder`, `answer`, `confirmed`. Phản hồi phải khớp bốn khóa và không trước ngày nhận. `minutes` có `text`, `confirmed` để phân biệt ý kiến với quyết định. Biên bản họp không tự thay phản hồi.

Mẫu RFI-17 giữ phản hồi R02. Bản R03 đổi cao độ, còn mở và chưa đủ căn cứ tính hạn. Đối chiếu từng lần phát hành trong `data.register` và chuyển `data.open_items` cho chủ trì, điều phối và kế hoạch. Nếu sửa mã phiếu chuyển trên phản hồi, bản đó cũng trở về nhóm chờ.

**Đối chiếu chỉ tiêu hồ sơ.** Dùng `rfi_case(permit=True)` để thử dòng có `indicator`, `basis_ref`, `baseline`, `value`, `unit`. Khi có bản trích phù hợp từ `permit_dossier_review`, đối chiếu `data.rfi_inputs` trước khi đưa dòng vào `issues`. Tờ KT-01 R03 có 4.880 m² so với 4.820 m² trong đơn, lệch +60 m². Bằng số sau chỉnh sửa vẫn cần phản hồi xác nhận đúng lần phát hành.

## 20 · Giám đốc dự án

`project_forecast_review` dùng một gói `package`, mã công việc `wbs`, mã chi phí `cost_code` và kỳ `period`. Các nguồn phải khớp bốn khóa này và ngày `cutoff` theo ngày chốt. Các bảng tiền dùng `currency` bằng `VND` và `tax_basis` bằng `before_tax`. Mỗi dòng chi phí dùng một `cost_id` đại diện cho cùng một khoản trên các bảng. Không trộn nguồn lệch kỳ, giá đã có thuế hoặc gói khác.

| Bảng | Căn cứ |
|---|---|
| `budget` | `amount_vnd` có `approved`. Thiếu xác nhận thì giữ trống chênh với ngân sách |
| `actuals` | Dòng `kind=booked` có `amount_vnd`. Loại `contract_change` hoặc `advance_expense` ghi `source_ref` thay cho tiền nhập tay, hợp đồng thêm `contract`. Mọi dòng cần `confirmed` từ kế toán về phạm vi độc lập |
| `remaining` | `amount_vnd` ước tính còn lại. Trùng mã chi phí đã ghi thực tế thì giữ chờ |
| `commitments` | `amount_vnd`, `confirmed`, `included`. Nếu đã tính thì phải khớp đúng mã và số tiền cơ sở. Nếu chưa tính và khác mã thì cộng vào phần còn lại |
| `changes` | `amount_vnd` và `approved=false` cho khoản chờ. Khoản đã có mã trong cơ sở chỉ đánh dấu kiểm lại. Thiếu bảng thì chưa tính kịch bản |
| `milestones`, `decisions` | Mỗi `milestone` so `forecast` với `planned` theo ngày lịch. Mỗi việc cần quyết định ghi `task`, `milestone`, `owner`, `due`. Tùy chọn `rfi_id` dẫn sổ RFI để bổ sung việc mở cùng mốc |

Mẫu `forecast_case()` dẫn `contract_id` và `advance_id` đến hai bản trích [kinh tế cuối kỳ](commercial-inputs.md). Giả định ba khoản độc lập đã có xác nhận kế toán. Nguồn ghi sổ 5.479 triệu đồng cộng giá trị công việc được chứng nhận 500 triệu và chi được duyệt 21 triệu bằng 6 tỷ. Cam kết 500 triệu đã nằm trong 4,5 tỷ còn lại. Dự báo cơ sở 10,5 tỷ, vượt ngân sách 0,5 tỷ. Cộng 0,3 tỷ chờ thành 10,8 tỷ. Tiền thực nhận và số đề nghị theo hợp đồng để riêng trong `data.contract_change.summary`.

**Thử trả lại.** Giảm biên bản QS từ 6 xuống 5 m³. Chờ nguồn tương ứng khi lũy kế chưa khớp. Sau khi xác minh lũy kế mới 55 m³ và chứng nhận 2.398 triệu đồng, cơ sở còn 10.498 triệu đồng. Nếu chỉ đổi tiền thực nhận, dự báo chi phí giữ nguyên. Dùng `forecast_case(permit=True)` để thấy thêm RFI-17 trong `data.decisions`, sắp theo hạn và giữ việc chưa có hạn ở cuối. QS, kế toán và kế hoạch rà trước khi PM trình người có thẩm quyền.
