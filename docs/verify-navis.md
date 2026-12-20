# Rà soát kết quả kiểm tra va chạm đã lưu trong Navisworks và lập bản nháp BCF

[Bộ chuyển đổi Python](../servers/verify_navis.py) nhận kết quả Clash Detective đã lưu, quy đổi khoảng cách sang mm và gọi [clash_bcf_review](../skills/clash-bcf-review/SKILL.md). BCF là định dạng trao đổi vấn đề phối hợp BIM. Mỗi nháp giữ mã kết quả và cặp `InstanceGuid` để tra ngược trong Navisworks.

**Phạm vi kiểm chứng 0.6.0** — Đã thử bằng dữ liệu giả lập. Khi rà registry, thư mục cài đặt thông dụng và tiến trình đang chạy, chưa thấy Navisworks Manage hoặc `Roamer.exe`. Các DLL tham chiếu và add-in đã biên dịch trong repo chỉ phục vụ phát triển. Chưa kiểm thử trên mô hình thật hoặc ứng dụng BCF của bên nhận.

## Đối chiếu ba báo cáo ở v0.14.0

[Ba ca thử và quy trình mở BCF](navis-trial.md) đã chạy ngoại tuyến. Chưa thử trên Manage với NWF thật hay ứng dụng nhận BCF. Có thể tải dữ liệu từ [trang mô phỏng](../index.html#navis).

Khi có quyền đọc đúng phiên, `servers.navis_capture.collect(call, pin, test_id, last_run, page_size=100)` nhận hàm gọi Hub dạng `call(name, args)` trả nội dung có cấu trúc, cùng toàn bộ phản hồi `native_status` đã xác minh. Hàm kiểm lại phiên đầu và cuối, đọc models, tests và results (limit 199) rồi lấy hết trang từng báo cáo. Chỉ ba lệnh native_status, navis_read, read_report được gọi. Không yêu cầu quyền ghi. Khi dừng do thay đổi hoặc thiếu trang, cần kiểm lại nguồn trước khi thu mới. Hub xác thực con trỏ lúc thu. Khi phát lại, chỉ kiểm được cấu trúc và tính nhất quán.

`navis_reconcile_saved` nhận các trường như `navis_check_saved_clashes`, thay cặp report và pages bằng hai trường sau.

- `capture` là kết quả thu ở trên, gồm pin và ba bộ report, pages. Pin chứa mã phiên và lần sửa kỹ thuật. Trường revision ngoài cùng là mã lần sửa hồ sơ. Giữ riêng dữ liệu thực.
- `reference` là [bảng kiểm độc lập](../examples/field/navis-reference.json), gồm test_id, last_run, model_ids và results. Mỗi kết quả có result_id, item_a, item_b, status và signed_distance_mm. Đối chiếu hai chiều của cặp, không dựa vào thứ tự dòng. Dung sai so số đo sau quy đổi là 0,001 mm trong bộ thử. Đây là dung sai so dữ liệu, độc lập với ngưỡng xử lý va chạm.

Tối đa 200 mô hình, 200 phép kiểm, 199 kết quả và 256 KiB toàn bộ đầu vào Hub. Không cắt trang để vừa giới hạn. Chỉ lập nháp khi hai bên khớp, không quá 100 kết quả, phép kiểm Complete thuộc Hard, HardConservative hoặc Clearance và mọi kết quả là New, Active hoặc Reviewed. Khi đủ điều kiện, cần đúng một nhãn cho mỗi kết quả. Nếu chỉ đối chiếu lô vượt 100, có thể dùng danh sách nhãn rỗng. Thiếu bằng chứng hay sai cấu trúc bị từ chối. Nếu lệch bảng kiểm hoặc có trạng thái cần giữ lại, đọc `issues`, không coi `review=null` là kết luận hết va chạm.

## Trích xuất dữ liệu khi có Navisworks Manage

Trong đợt này chỉ INT thao tác trên ứng dụng và ghi biên nhận. Hai hàm dưới đây chỉ xử lý dữ liệu trong bộ nhớ, không gọi Hub, mở mô hình, đọc tệp hay chạy lại phép kiểm.

1. Dùng [add-in Manage 2026](../native/Navisworks/README.md) ở chế độ chỉ đọc. Đối chiếu mã tiến trình (PID), tài liệu được phép dùng, `document_id` và `revision` của `native_status`. Giữ nguyên hai mã này cho các lần đọc. Dừng nếu đổi phiên, đổi tài liệu hoặc lần sửa.
2. Qua `navis_read`, kiểm tra `models` và `tests` với bảng kê mô hình và ma trận va chạm. Ghi đúng `test_id` và nguyên văn `last_run` của phép kiểm đã chọn. Xác minh thời điểm chạy có phù hợp các lần phát hành, mô hình liên kết, tọa độ, hai tập chọn và quy tắc bỏ qua. Không chọn theo tên hiển thị khi có nhiều phép kiểm trùng tên.
3. Dùng `query` dạng `{"action":"results","test_id":"12345678-1234-1234-1234-123456789abc","limit":100}`, thay GUID minh họa bằng mã đã xác minh. Giữ nguyên phản hồi `report` gồm `report_id` và `count`. Với cùng `report_id`, gọi `read_report` từ `cursor=null`, theo từng `next_cursor` đến `null`. Đưa nguyên từng trang `{rows, next_cursor}` vào danh sách `pages` theo thứ tự.
4. Chuẩn bị `context` theo bảng bên dưới rồi dùng `case = review(report, pages, context)` từ `servers.verify_navis`. Hàm ghép các mảnh `detail` theo `subject` liên tiếp, kể cả qua ranh giới trang. Giá trị `count` phải bằng `returned` và số kết quả riêng lẻ sau dòng tóm tắt. Một mục cấp đầu có thể là cả nhóm nên `top_level_items` có thể khác `returned`.

Các trang không kèm `report_id`, PID hay lần sửa. Bên thu thập phải bảo đảm chúng đến từ cùng báo cáo và lưu liên hệ giữa bản trích, phiên, phép kiểm và ngày chạy. Hàm không xác thực nguồn gốc hay độ mới của báo cáo.

## Dữ liệu cần đối chiếu

Tất cả các trường trong `context` đều bắt buộc. Dùng mã ngắn, không đưa đường dẫn, dữ liệu cá nhân hoặc tên hồ sơ thật vào ví dụ công khai.

| Trường | Cách xác định |
|---|---|
| `test_id`, `last_run` | Đối chiếu độc lập từ danh sách phép kiểm với dòng tóm tắt của `results`. Giữ cả phần giây lẻ và múi giờ nếu có. |
| `source`, `revision`, `scope` | Mã nguồn, lần sửa và mã phạm vi đã xác minh. Mỗi mã dài tối đa 64 ký tự. Đổi `scope` nếu đổi tập chọn, mô hình, vùng kiểm, ngưỡng hoặc quy tắc. |
| `distance_unit` | Đơn vị đã kiểm chứng riêng cho `distance_raw`. Hỗ trợ `mm`, `cm`, `m`, `in`, `ft` với hệ số đổi sang mm lần lượt là 1, 10, 1.000, 25,4 và 304,8. Không suy từ `document_units` hay đơn vị từng mô hình. |
| `sign_convention` | Dùng `negative_penetration` nếu số âm biểu thị xuyên khối, `positive_penetration` nếu số dương biểu thị xuyên khối và số âm biểu thị khe hở. Đối chiếu với số đo có dấu đã biết trên cùng nguồn. Nếu chỉ có độ lớn tuyệt đối hoặc chưa rõ nghĩa của số 0, dừng để xác minh. |
| `labels` | Mỗi `result_id` có đúng một nhãn gồm `storey` (tầng) và `system` (hệ). Tra bảng mã dự án, ví dụ `T02` và `KC+DHKK` cho kết cấu và điều hòa không khí. Cả hai chiều của cùng cặp phải có cùng nhãn. |
| `hard_tolerance_mm`, `clearance_mm` | Dung sai xuyên khối và khoảng hở yêu cầu theo ma trận đã thống nhất, từ 0 đến 1.000.000 mm. `tolerance_raw` của phép kiểm không thay thế được hai ngưỡng này. |
| `previous_issues` | Tối đa 100 vấn đề đang mở, mỗi dòng gồm `issue_id`, `scope`, `a`, `b` và `rechecked`. Dùng `InstanceGuid` cho cả hai phía. Chỉ ghi `true` khi có bằng chứng kiểm lại cặp. Chỉ dùng `[]` nếu đã xác nhận không có vấn đề cũ liên quan. |

Hàm Python nhận `labels` dưới dạng bảng tra theo `result_id`. Công cụ `navis_check_saved_clashes` nhận danh sách các dòng gồm `result_id`, `storey` và `system` như trong [mẫu mô phỏng](../examples/field/navis-simulated.json). Cả hai đều so khớp `test_id`, `result_id` và từng `InstanceGuid` của cặp mà không phân biệt chữ hoa, chữ thường. Quy tắc này chỉ áp dụng cho GUID Navisworks. IFC `GlobalId` vẫn phân biệt hoa thường.

Trong mẫu, đổi riêng đuôi mã của nhãn đầu tiên từ `…01a` thành `…01A` vẫn cho cùng kết quả. Danh sách `result_ids` giữ cách viết trong báo cáo đã lưu để tra ngược. Nếu gửi cả hai cách viết làm hai nhãn, công cụ báo `DUPLICATE_RESULT_LABEL`. Nếu thiếu nhãn cho một kết quả, công cụ báo `INVALID_LABEL_MAP` kể cả khi tổng số nhãn đúng.

## Ví dụ mô phỏng một cặp xuyên 12 mm

Khi đã có danh sách dòng gốc giải mã đúng cấu trúc [Plugin.cs](../native/Navisworks/Plugin.cs), dùng `run(args)` với các trường của `context` và thêm `rows`. Ví dụ giả định đã xác minh số đo gốc theo mét, trong khi tài liệu hiển thị mm.

```python
from servers.verify_navis import run

test = "11111111-2222-3333-4444-555555555555"
hit = "aaaaaaaa-2222-3333-4444-555555555555"
last = "2026-01-02T10:20:30.0000000+07:00"
context = dict(
    test_id=test, last_run=last, source="DEMO", revision="R02", scope="L2-KC",
    distance_unit="m", sign_convention="negative_penetration",
    labels={hit: {"storey": "T02", "system": "KC+DHKK"}},
    hard_tolerance_mm=3, clearance_mm=0, previous_issues=[],
)
rows = [
    dict(test_id=test, name="Mẫu", type="Hard", status="Complete", last_run=last,
         top_level_items=1, tolerance_raw=0.003, document_units="Millimeters",
         origin="saved", returned=1, truncated=False),
    dict(result_id=hit, name="Mẫu 01", status="New", test_status="Complete",
         item_a="bbbbbbbb-2222-3333-4444-555555555555",
         item_b="cccccccc-2222-3333-4444-555555555555",
         distance_raw=-0.012, document_units="Millimeters", origin="saved", truncated=False),
]
case = run(dict(context, rows=rows))
assert case["input"]["clashes"][0]["signed_distance_mm"] == -12
assert case["output"]["summary"]["hard"] == 1
assert case["output"]["summary"]["close_candidate"] == 0
```

## Đọc kết quả và xử lý sai lệch

- Cả hai hàm trả `{tool, input, output}`. `tool` là `clash_bcf_review`. Trong `input.clashes`, `item_a` và `item_b` trở thành `a` và `b`. `signed_distance_mm` âm khi các cấu kiện giao nhau, bằng 0 khi tiếp xúc và dương khi có khe hở. Mỗi độ xuyên vượt dung sai hoặc khe hở dưới yêu cầu tạo bằng chứng cho một nháp.
- Kiểm `output.summary`, `groups`, `draft_topics`, `within_tolerance` và `follow_up`. Cặp đảo chiều chỉ tạo một nháp. `navis_ids` chứa hai mã cùng dạng chữ thường, `ifc_guids` rỗng. Không dùng `InstanceGuid` làm IFC GlobalId. Dừng nếu cùng mã chỉ nhiều phần tử ở các mô hình khác nhau.
- Kết quả lưu luôn có `scope_complete=false`. Ngay cả báo cáo trống, đủ trang hoặc có `rechecked=true` cũng không phát sinh `close_candidate`. Giữ `not_checked` để người phụ trách kiểm lại. Chuyển nháp `create` hoặc `update` cùng nguồn, lần sửa, GUID phép kiểm, ngày chạy, quy ước đo và giới hạn cho điều phối viên.
- Hàm báo `ValueError` nếu thiếu trang, lệch số dòng, có `truncated=true`, khác phép kiểm hoặc ngày chạy, thiếu mã, trùng GUID kết quả hay thiếu bảng tra. Hub cho đọc đến 199 kết quả nhưng bộ rà chỉ nhận tối đa 100. Không cắt bớt dòng hay sửa cờ. Đọc thêm trang không phục hồi phần đã bị giới hạn tại nguồn.
- Chỉ nhận `origin=saved`, phép kiểm `Hard`, `HardConservative` hoặc `Clearance` có trạng thái `Complete` và kết quả `New`, `Active` hoặc `Reviewed`. Gặp `Approved`, `Resolved` hay trạng thái lạ thì dừng cả lô để người phụ trách đối chiếu sổ vấn đề, tránh mở lại mục đã xử lý.

## Kiểm thử ngoại tuyến

```powershell
.venv/Scripts/python.exe -B -m unittest tests.test_verify_navis tests.test_navis_check_tool
```

[Ca giả lập](../tests/test_verify_navis.py) dùng bốn dòng, trong đó một cặp đảo chiều, một cặp thiếu khoảng hở và một cặp vừa đạt ngưỡng. [Bộ xuất ví dụ](../examples/trades/export_bcf.py) tạo BCF 2.1 trong bộ nhớ với hai chủ đề `Open`, một đề xuất cập nhật và một đề xuất tạo mới. Kiểm tra XML và đọc lại bằng `bcf-client` khi có thư viện. Gói dùng nhãn `DEMO`, không có góc nhìn mô hình và không dùng để phát hành dự án.
