# Đặc tả dữ liệu trích xuất ở chế độ chỉ đọc từ CDE

V0.16 dùng giao diện trung gian nội bộ để thử với một kho dữ liệu chung (CDE) giả lập trong môi trường riêng. Chỉ trao đổi hồ sơ tổng hợp của cùng một dự án thử. Không nhận URL, token, mật khẩu, đường dẫn hay tham số lệnh. Không có thao tác ghi, cấp quyền hoặc phê duyệt. Cần bộ chuyển đổi của bên cung cấp nếu áp dụng cho hệ khác.

## Các kiểu dữ liệu dùng chung

Mọi đối tượng bên dưới có đủ đúng các trường liệt kê. Mã ngắn là chuỗi ASCII khớp `[A-Za-z0-9][A-Za-z0-9_.-]{0,63}`, phân biệt hoa thường, không chứa hai dấu chấm liên tiếp. Dấu băm SHA-256 gồm 64 chữ số hex thường. GUID là UUID chữ thường, giữ dấu gạch nối, khác số không. Mốc giờ UTC có dạng YYYY-MM-DDTHH:MM:SSZ. ETag là mã phiên bản nội bộ do bộ chuyển đổi ánh xạ ổn định, dùng kiểu mã ngắn, chỉ so bằng tuyệt đối.

Quyền là danh sách không trùng gồm một số giá trị trong read, share, publish, archive, sync_bcf. Chỉ tính giao quyền của dự án với quyền trên tài liệu. Đọc là điều kiện để nhận dữ liệu. Các quyền khác chỉ là bằng chứng phạm vi cần rà, không phải lệnh.

## Bản chụp và phân trang

- `pin` chứa environment (chỉ sandbox), endpoint_id, project_id, principal_id, snapshot_id, observed_at (UTC), permissions. Mỗi chuỗi trừ thời điểm và environment là mã ngắn.
- `capture` chứa pin, containers, topics, receipts. Mỗi tập là danh sách trang theo thứ tự. Mỗi trang có resource (tên tập), snapshot_id, total (tổng số dòng trong tập), rows (tối đa 100) và next_cursor (mã ngắn hoặc null cuối tập). Tập rỗng có một trang rỗng. Mỗi tập tối đa 500 dòng, mỗi khóa duy nhất trong tập. Không nối trang từ bản chụp khác.
- Hàm đọc nhận `get(resource, params)`. Gọi status với đối tượng rỗng trước và sau, đối chiếu đủ pin. Đọc lần lượt containers, topics và receipts với snapshot_id, cursor bắt đầu null và limit từ 1 đến 100. Dừng khi lỗi, từ chối, con trỏ lặp, sai phiên hoặc mất phản hồi. Không tự thử lại.

Mỗi dòng trong containers gồm container_id, filename, revision, etag, state, suitability, sha256, permissions. Khóa chính là container_id. Tên tệp là mã ngắn có phần mở rộng. Trạng thái gồm WIP, Shared, Published hoặc Archived.

Mỗi dòng trong topics gồm topic_guid, topic_id, container_id, revision, etag, payload_sha256. Khóa duy nhất là topic_guid và topic_id. Mỗi dòng trong receipts gồm receipt_id, operation_id, principal_id, action, container_id, revision, base_etag, result_etag, topic_guid, payload_sha256, recorded_at (UTC). Khóa chính là receipt_id. Giữ các dòng trùng operation_id để phát hiện biên nhận xung đột. Biên nhận ở đây chỉ ghi thao tác được báo thành công trong lịch sử giả định. Thời điểm ghi nhận không muộn hơn observed_at. Chỉ gắn topic_guid cho sync_bcf, để null cho các thao tác khác.

## Dữ liệu cần có để đối chiếu một thao tác

`intent` gồm endpoint_id, project_id, principal_id, operation_id, action, container_id, revision, base_etag, document_sha256, payload_sha256, topic_guid, target_suitability, attempt. Tất cả trường dùng mã ngắn, trừ hai dấu băm, topic_guid, action và attempt. Action là share, publish, archive hoặc sync_bcf. Attempt là none (chưa gửi) hoặc unknown (chưa biết kết quả và cần đối soát). Không cho phép đổi mã để vượt qua lần gửi chưa rõ.

| Action | Trạng thái trước | Trạng thái cần đối chiếu |
|---|---|---|
| share | WIP | Shared |
| publish | Shared | Published |
| archive | Published | Archived |
| sync_bcf | Shared hoặc Published | Giữ trạng thái và mục đích của tài liệu. Chỉ đối chiếu tạo mới một chủ đề theo GUID |

Với chuyển trạng thái, payload_sha256 phải bằng document_sha256. Với sync_bcf, payload là JSON chuẩn hóa của một nháp chủ đề, không phải toàn bộ gói ZIP. Tệp và chủ đề phải khớp yêu cầu. Các bản trích không chứng minh quyền thật hoặc nguồn gốc biên nhận. Mọi thao tác bên ngoài đều cần một bước xác minh và ủy quyền riêng ngoài bộ thử.

## Dùng thử ngoại tuyến

Trên [trang thử](../index.html#cde), hai tệp đầu vào và kết quả đi theo tình huống đang chọn. Dùng Python 3.13 của repo để kiểm mã nguồn hoặc thư mục đã giải nén. Lệnh cuối cần giải nén gói CDE cạnh mã nguồn, đặt tên thư mục là `cde`.

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py -B -m examples.cde.trial
& $py -B -m examples.cde.trial --loopback
& $py -B -m unittest discover -s tests -p "test_cde*.py"
& $py -B -m examples.cde.trial --input ../cde/cde-recorded-input.json
```

Lệnh mặc định dùng bộ nhớ. `--loopback` chỉ mở máy chủ HTTP tạm thời ở 127.0.0.1 với dữ liệu giả tích hợp sẵn. Mỗi lượt đọc status, hai trang tài liệu, một trang chủ đề, một trang biên nhận rồi status lần nữa. Kiểm đủ 48 GET cho tám lượt và so dữ liệu giải mã với mẫu. Con trỏ mỗi máy chủ khác nhau nên dấu băm bản chụp thô có thể thay đổi. Máy chủ dừng sau mỗi lượt. `--input` chỉ đọc gói JSON cục bộ tối đa 2 MiB, không dùng được cùng `--loopback`. Dùng `--project` để chọn mã dự án mong đợi, mặc định demo-vn.

| Ca | Bằng chứng giả định | Kết quả cần đọc |
|---|---|---|
| review | Tệp IFC còn ở WIP, đủ hồ sơ cho Shared | review_only, chuyển người phụ trách rà |
| denied | Dự án có quyền chia sẻ, tài liệu chỉ cho đọc | denied |
| stale | ETag e11 đã thành e12 | conflict |
| hold | Thiếu người phụ trách trên bảng giao nộp | hold |
| recorded | Mất phản hồi nhưng RC-21 khớp chủ đề BCF và OP-21 | recorded |
| duplicate | Cùng nội dung, đổi sang OP-22 | duplicate, tìm lại OP-21 |
| unknown | Mất phản hồi, không thấy chủ đề và biên nhận | uncertain, giữ lại để đối soát |
| conflict | Biên nhận ghi issue-v1, đọc lại issue-v2 | conflict |

Bốn ca cuối dùng đúng tệp BCF 2.1 của [bộ thử Navisworks](navis-trial.md). Chỉ chủ đề `create` trong hai nháp được chọn. Công cụ so mã, trường và dấu băm đã trích, không giải nén tài liệu cho người dùng. Trình đọc BCF kiểm độc lập tại bước chuẩn bị mẫu. Tệp IFC là mẫu tường tổng hợp. Các bảng và người phụ trách đều giả định.

## Hợp đồng Hub

`cde_reconcile_delivery` hoạt động ở chế độ đọc hoặc lập kế hoạch, chỉ nhận mã tài liệu đã đăng ký trong dự án. Mã dự án cục bộ phải trùng project_id trên pin và intent. endpoint_id và principal_id phải khớp. Chọn bảy trường bên dưới, không dùng chung mã. Với gói tải trên trang, bỏ đuôi `_id` để tìm nội dung tương ứng.

| Trường | Nội dung |
|---|---|
| capture_id, intent_id | Hai JSON đúng hợp đồng ở trên. Không cho phép khóa JSON lặp |
| document_id | Tệp nguồn, kiểm phần mở rộng và SHA-256 trên byte gốc. Gói JSON thử chứa document ở dạng base64 và document_kind là ifc hoặc bcfzip |
| payload_id | null khi chuyển trạng thái. Khi sync_bcf cần JSON gồm project_id, container_id, revision, document_sha256, topic_guid, title, description, type=Issue, priority=low/normal/high, status=Open, action=create |
| manifest_id | CSV đúng một dòng trạng thái dự kiến, gồm filename, revision, state, suitability, discipline, loin, owner. Với BCF giữ nguyên trạng thái và mục đích |
| bep_id | JSON quy định thực hiện BIM gồm prefix, states và revisions như [ví dụ](../examples/tables/bep.json) |
| matrix_id | CSV gồm discipline, loin và owner. Kiểm bộ môn, mức cần thông tin và người phụ trách cùng quy tắc với cde_check_delivery |

Dấu băm JSON dùng UTF-8 sắp xếp khóa, không chèn khoảng trắng, không chuyển tiếng Việt sang dãy escape. CSV và tài liệu dùng byte gốc. `review_id` trỏ tới kết quả chi tiết trong kho cục bộ. `report_id` cho phép đọc từng trang bằng read_report. Trạng thái ưu tiên khi nhiều lỗi là denied, conflict, uncertain, hold. Dữ liệu sai cấu trúc, thiếu quyền đọc hoặc sai phạm vi bị từ chối trước khi trả kết quả. Mọi kết quả có sent và write_allowed bằng false. Không có proposal_id.

Trong một lần sửa, các lần chuyển trạng thái giữ nguyên nội dung, ETag nối được qua các bước có bằng chứng và thời gian không lùi. Mã thao tác dùng lại với dữ liệu khác, nhiều biên nhận cho một yêu cầu, chủ đề có trước tài liệu hoặc kết quả đọc lại lệch đều phải dừng. Không dùng tài khoản, mã gửi mới hay chức năng khác để tránh đối soát. Công cụ không lưu khóa chống trùng phía nhà cung cấp và không thể phát hiện một lần gửi bị bỏ khỏi mọi bằng chứng.

## Hạng mục còn chờ kiểm tra trên hệ thống thực tế

Cần đích CDE thử được phép đọc, phạm vi tài liệu công khai cho phép thử, tài khoản thử có quyền khác nhau, quy tắc ánh xạ ETag và biên nhận của nhà cung cấp. Khi đó kiểm lại đúng danh tính và dự án, so đủ trang với giao diện gốc và đối chiếu trạng thái sau sự cố đã có trong lịch sử. Chưa kiểm xác thực, API BCF của bên nhận, tính nguyên vẹn từ xa, cơ chế chống ghi trùng của nhà cung cấp hay giao dịch thật. `cde_propose_sync` vẫn tắt.
