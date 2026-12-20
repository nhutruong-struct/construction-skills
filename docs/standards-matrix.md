# Ma trận đối chiếu nhiều căn cứ theo yêu cầu

Công cụ `standard_clause_trace` đọc danh mục và chỉ mục vị trí đã đăng ký trong kho dự án. Kết quả cho biết vị trí đã truy được, nguồn đang thiếu hoặc căn cứ đang xung đột. Người được giao xác nhận việc áp dụng. Hồ sơ dùng siêu dữ liệu và vị trí dẫn chiếu, tránh đưa nội dung điều khoản, thông tin đăng nhập hoặc đường dẫn riêng vào kho.

## Cách gọi

Giữ bộ đối số hiện có. Để chạy ma trận, đặt `project_rules_id` là mã tệp JSON có profile `standards-matrix-v1`. Đặt `candidate_id` bằng `anchor_candidate_id` trong tệp và `licensed_asset_id: null`. Mã neo dùng để khớp cấu hình lời gọi. Mỗi dòng tự khai các căn cứ và chỉ mục được phép.

```json
{
  "candidate_id": "demo-basis-a",
  "scope": "B",
  "as_of": "2026-07-24",
  "project_rules_id": "demo-standards-matrix",
  "licensed_asset_id": null
}
```

Với hồ sơ tra một căn cứ, dùng [định dạng cũ](workbench.md#tra-tiêu-chuẩn-từ-danh-mục-được-cấp). `standard_lookup` vẫn dùng danh mục để tìm mã ứng viên và phiên bản.

## Hồ sơ và nguồn

| Tệp | Các khóa cần khai |
|---|---|
| Ma trận | `profile`, `scope`, `jurisdiction`, `discipline`, `as_of`, `revision`, `catalog_id`, `anchor_candidate_id`, `previous_matrix_id`, `requirements` |
| Yêu cầu | `id`, `revision`, `scope` khu áp dụng, `reviewer`, `unit`, `relationship`, `bases`, `confirmation_id` |
| Căn cứ | `candidate_id`, `code`, `edition`, `amendment`, `index_id` |
| Chỉ mục `standards-matrix-index-v1` | `profile`, phạm vi chung `scope`, `jurisdiction`, `discipline`, `candidate_id`, `code`, `edition`, `amendment`, `source`, `revision`, `as_of`, `read_authorized`, `authorized_by`, `locators` |
| Dòng chỉ mục | `requirement_id`, `requirement_revision`, phạm vi con `scope`, `unit`, `reviewer`, `confirmed_on`, `locator`, `page`, `exception_required` |
| Biên bản `standards-matrix-confirmation-v1` | `profile`, phạm vi chung `scope`, `jurisdiction`, `discipline`, `catalog_id`, `requirement_id`, `requirement_revision`, phạm vi con `requirement_scope`, `unit`, `revision`, `confirmed_by`, `confirmed_on`, `record`, `locator`, `bases`, `selected_candidate_id`, `exception_candidates` |

1. `catalog_id` dùng danh mục của `standard_lookup`. Giữ số hiệu, phiên bản và sửa đổi đúng nguồn. `source` dùng `register:<mã-bản-ghi>` hoặc URL HTTPS công khai không có tham số hay đoạn neo. Dùng `null` nếu không có sửa đổi.
2. Ghi cùng phạm vi chung, địa bàn, bộ môn và ngày chốt trong ma trận và chỉ mục. Phạm vi con, đơn vị, người kiểm và lần sửa trên dòng chỉ mục phải khớp đúng yêu cầu. `locator` và `page` ghi điều, bảng, hình hoặc vị trí đủ để tìm lại. Dùng ngày ISO `YYYY-MM-DD`. Ngày kiểm nguồn của danh mục phải khớp ngày chốt. Ngày xác nhận vị trí nằm từ ngày ban hành đến ngày chốt.
3. Chỉ trỏ `index_id` đến chỉ mục được cấp cho căn cứ đó. Có thông tin thư mục hoặc đang chờ quyền thì để `null`. Chỉ mục cần `read_authorized: true` và tên người quản lý quyền tại `authorized_by`. Công cụ chỉ kiểm quyền được ghi trong hồ sơ đã cấp.
4. Dùng `relationship: "all_required"` khi mọi căn cứ đã kê đều phải được truy. Dùng `relationship: "conflict"` khi cần người kiểm quyết định. Nếu chưa có biên bản, đặt `confirmation_id: null`. Ma trận giữ các căn cứ cùng lý do cần xác minh.
5. Để ghi nhận quyết định đã có, đăng ký biên bản riêng và trỏ `confirmation_id` vào mã đó. Biên bản cần cùng mã, lần sửa, đơn vị, phạm vi và danh sách căn cứ của yêu cầu. `confirmed_by` khớp `reviewer`, ngày xác nhận từ ngày ghi nhận vị trí được chọn đến ngày chốt. Với xung đột, `selected_candidate_id` chỉ ghi lựa chọn đã có trong biên bản. Với `all_required`, trường này là `null`. Khi dòng chỉ mục cần kiểm ngoại lệ, biên bản phải kê đúng ứng viên trong `exception_candidates`. Dùng `[]` khi biên bản không xác nhận ngoại lệ nào. Nếu đổi mã danh mục, biên bản vẫn dùng được khi toàn bộ các bản ghi căn cứ của yêu cầu giữ nguyên.

## Đọc và kiểm lại

- Mỗi dòng có trạng thái `traced`, `conflict`, `pending` hoặc `ambiguous`. Dòng `traced` cho biết đã truy tới vị trí theo nguồn được cấp. Xem `bases` để đọc từng căn cứ, quyền, ngày, vị trí, người xác nhận và lý do chờ. Các vị trí thiếu quyền hoặc sai phép ghép được giữ trống.
- Đăng ký bản mới dưới mã khác và đặt `previous_matrix_id` là mã bản trước. Hai bản dùng cùng phạm vi chung, địa bàn và bộ môn, khác lần sửa, theo thứ tự ngày chốt. `data.changes` giữ dòng trước và sau chỉ cho yêu cầu thêm, bỏ hoặc thay căn cứ hay trạng thái. `data.history_state` báo trường hợp thiếu hoặc lệch bản trước. Nguồn hiện tại vẫn được đối chiếu khi thiếu bản trước.
- Tải báo cáo theo `report_id` để đọc nhanh và xuất `result_id` để đọc căn cứ, lịch sử và dấu nguồn đầy đủ. CSV và bảng tính có cùng dòng hiện tại. Với nguồn rất lớn, chia ma trận theo phạm vi và giữ ID giữa các bảng.

Mẫu có ba yêu cầu. Y01 và Y02 truy được vị trí, Y03 giữ hai căn cứ xung đột. Khi có biên bản đúng người chọn căn cứ A cho Y03 và xác nhận ngoại lệ, cả ba yêu cầu truy được. Biên bản chỉ có lựa chọn thì Y03 vẫn chờ ngoại lệ. Y01 và Y02 giữ kết quả trong cả hai lần.

## Chạy mẫu ngoại tuyến

```powershell
$py = '.\.venv\Scripts\python.exe'
& $py -B -m unittest tests.test_standards_matrix -v
& $py -B -X utf8 -c "import json; from examples.workbench.standards_matrix import cases; from examples.workbench.trial import packet; name='standard_clause_trace'; print(json.dumps(packet(name, cases()[name]), ensure_ascii=False, indent=2))"
```

[Mô-đun mẫu](../examples/workbench/standards_matrix.py) có `revised_case()` cho biên bản bổ sung. Bộ kiểm sử dụng dữ liệu minh họa và kho trong bộ nhớ.
