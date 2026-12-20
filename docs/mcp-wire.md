# MCP 2026-07-28 qua stdio và ví dụ kiểm tra IFC theo IDS

## Kết nối Hub Python v0.9.0

Trong danh mục phiên hiện tại, kiểm tra `work_route`, `bim_modeler_step`, `project_resume` và `project_checkpoint`. Lệnh lưu chỉ có trong `plan_and_approve` và `mock_mode`. Xem [ví dụ giao ca](project-memory.md) và [định tuyến theo nhiệm vụ](work-router.md). Hai lệnh `cad_review_layers`, `revit_review_parameters` kiểm bản trích ở chế độ thật, trả mã báo cáo để đọc qua `read_report`. So sánh `received`, `reviewed` và `skipped` trước khi đánh giá kết quả.

Sau khi [cài các phụ thuộc Phase 1](../CONTRIBUTING.md), cấu hình ứng dụng AI mở một tiến trình stdio. Dùng đường dẫn tuyệt đối trên máy của bạn.

| Trường cấu hình phía ứng dụng | Giá trị |
|---|---|
| Chương trình | Python của môi trường dự án, ví dụ `.venv/Scripts/python.exe` trên Windows hoặc `.venv/bin/python` trên Linux/macOS |
| Thư mục làm việc | Thư mục gốc repository, nơi chứa `servers/` |
| Tham số theo thứ tự | `-m`, `servers.hub`, `--root`, đường dẫn thư mục dữ liệu riêng, `--project`, `demo`, `--mode`, `read_only` |
| Chế độ tương thích | Chỉ thêm `--legacy` khi host dùng quy trình `initialize` theo phiên bản 2025-11-25. Chế độ này dùng Tools, Prompts và Resources. Dùng cặp tool nộp và lấy kết quả cho công việc chạy nền |

Giữ `--root` và `--project` giống nhau giữa CLI đăng ký tệp và Hub. Khi bỏ `--root`, hai lệnh đều dùng `data/` tại gốc repository. Để thử, gửi lời giới thiệu “Tôi là QS” tới ứng dụng đã kết nối. Prompt `nhan-viec` nhận chuỗi `statement`. Tool `onboarding_start` trả `role_id=vn-quantity-surveyor` và bước `handover`. Sau phản hồi, host gọi `onboarding_step` với cùng `role_id` và bước phù hợp, chẳng hạn `audit`. [Hai schema nhận việc](../servers/onboarding_schema.py) được dùng chung cho trang giới thiệu và Hub.

## Gắn một ứng dụng Autodesk đang mở

Ưu tiên RevitBridge và AutoCADBridge khi đã cấu hình ở ứng dụng AI. Các skill hướng dẫn ứng dụng AI chọn máy chủ. `tools/list` trên Hub chỉ liệt kê công cụ của Hub. Lệnh gọi trực tiếp cầu nối khác không đi qua `plan_actions` hoặc `approve` của Hub. Các bước dưới đây chỉ áp dụng với add-in của Construction Skills.

Làm theo [hướng dẫn Phase 2](phase2.md) để nạp add-in, bật kết nối và xem `python -m servers.local targets`. Truyền thêm `--native` rồi đến giá trị `revit:PID`, `autocad:PID` hoặc `navisworks:PID` cho tiến trình Hub, thay PID bằng số vừa kiểm tra. Lặp đối số để gắn từng ứng dụng, tối đa một tiến trình cho mỗi loại. `mock_mode` từ chối gắn PID. Không đưa đường dẫn, tên DLL hoặc PID tùy ý vào đối số tool.

1. Đọc `tools/list` của phiên hiện tại. Gọi `native_status` với tên ứng dụng để lấy `document_id` và `revision`. Không ghép mã bằng tay.
2. Chuyển nguyên hai giá trị đó vào `revit_read`, `cad_read` hoặc `navis_read` cùng trường `query`. Ví dụ, `{"action":"view"}` yêu cầu thông tin view Revit. Dùng `read_report` để xem dữ liệu trả về.
3. Khi cần thay đổi, dùng `plan_and_approve` và một `native_propose` có trường `change` đúng schema. Sau khi đọc báo cáo, chuyển mã đề xuất vào `plan_actions` với `target_id` bằng `document_id` và đúng `revision`. Người kiểm duyệt tại CLI. `execute_plan` vẫn yêu cầu xác nhận trực tiếp trong ứng dụng.
4. Khi kết quả chưa xác định, đối chiếu biên nhận và ứng dụng. Không tự gửi lại thao tác. Các yêu cầu native hiện chạy trực tiếp, tách khỏi hàng đợi Tasks của bộ xử lý tệp.

## Kiểm thử

Chạy độc lập hai client tại thư mục gốc, trong môi trường Python đã kích hoạt.

```shell
python -m unittest tests.test_hub -v
node examples/client.mjs python
```

[Client Python](../tests/test_hub.py) thử Tasks thật, phương án tương thích và adapter cũ. [Client Node.js](../examples/client.mjs) xác minh mã băm skill, nhận việc, đọc sổ CSV qua hai trang và kiểm tra từ chối ghi. Hai client tạo kho tạm riêng. Cần kiểm thử từng ứng dụng AI đích trước khi tuyên bố hỗ trợ ứng dụng đó.

## Đọc ví dụ giao thức

Ví dụ mô phỏng một host đã có quyền đọc hai tệp và biết schema của `ifc_validate_ids`. Kỹ sư cần biết bao nhiêu phép kiểm tra không đạt trước khi mở báo cáo. Sáu khối JSON dưới đây tạo thành ba cặp yêu cầu và phản hồi độc lập. Thời gian, mã định danh và khoảng chờ đều là dữ liệu thử. Thông tin về Streamable HTTP mô tả thiết kế mở rộng. Hub v0.9.0 chỉ dùng stdio.

## Quy ước truyền dữ liệu

Theo [MCP cơ sở](https://modelcontextprotocol.io/specification/2026-07-28/basic/index), mỗi yêu cầu tự khai báo phiên bản và năng lực trong `params._meta`. Hub không suy ra quyền hoặc năng lực từ kết nối trước. `clientInfo` và `serverInfo` là thông tin tự khai nên dùng để chẩn đoán. Danh tính truy cập lấy từ lớp xác thực. Bản này bỏ `initialize` và `Mcp-Session-Id`.

Với [Streamable HTTP](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http), gửi từng thông điệp bằng một `POST /mcp` riêng qua TLS. Ví dụ dùng `Content-Type: application/json`, `Accept: application/json, text/event-stream` và `MCP-Protocol-Version: 2026-07-28`. Host phải đọc được cả hai kiểu phản hồi. Hub kiểm tra `Origin`, trả HTTP 403 nếu giá trị có mặt và không hợp lệ. Với [stdio](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/stdio), bỏ header HTTP, gửi mỗi thông điệp JSON UTF-8 trên một dòng và ghi log ở stderr.

| `Mcp-Method` khớp trường `method` | `Mcp-Name` trên HTTP |
| --- | --- |
| `server/discover`, `tools/list`, `resources/list`, `prompts/list`, `skills/list`, `skills/get` | Không bắt buộc |
| `tools/call`, `prompts/get` | `params.name` |
| `resources/read` | `params.uri` |
| `tasks/get`, `tasks/update`, `tasks/cancel` | `params.taskId` |

`Mcp-Method` bắt buộc trên mọi yêu cầu. Nếu giá trị `Mcp-Name` chứa ký tự không an toàn cho header ASCII hoặc trùng mẫu đánh dấu, mã hóa UTF-8 theo dạng `=?base64?{Base64EncodedValue}?=`. Hub giải mã trước khi đối chiếu với body. Ví dụ không khai báo `x-mcp-header`.

## 1. Khám phá năng lực

Hub phải hỗ trợ `server/discover`. Host có thể gọi để biết extension nào dùng được. Lần này host khai báo cả hai extension và Hub trả danh mục riêng theo quyền truy cập.

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "server/discover",
  "params": {
    "_meta": {
      "io.modelcontextprotocol/protocolVersion": "2026-07-28",
      "io.modelcontextprotocol/clientInfo": {"name": "aec-host", "version": "0.1.0"},
      "io.modelcontextprotocol/clientCapabilities": {
        "extensions": {
          "io.modelcontextprotocol/skills": {},
          "io.modelcontextprotocol/tasks": {}
        }
      }
    }
  }
}
```

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "resultType": "complete",
    "_meta": {
      "io.modelcontextprotocol/serverInfo": {"name": "construction-skills", "version": "0.9.0"}
    },
    "supportedVersions": ["2026-07-28"],
    "capabilities": {
      "tools": {},
      "resources": {},
      "prompts": {},
      "extensions": {
        "io.modelcontextprotocol/skills": {},
        "io.modelcontextprotocol/tasks": {}
      }
    },
    "ttlMs": 60000,
    "cacheScope": "private"
  }
}
```

### Cách host mới tìm quy trình

1. Theo [Skills over MCP, bản Beta](https://github.com/modelcontextprotocol/ext-skills/blob/main/specification/beta/skills.mdx), host đọc `skills/list` theo `cursor` và `nextCursor`. Mỗi phần tử `skills[]` đã có `uri`, `frontmatter` đầy đủ và `resources`. Nếu chỉ biết URI hoặc cần làm mới, gọi `skills/get` với `params.uri` bằng `skill://ifc-ids-check/SKILL.md`. Kết quả `result.skill` có cùng cấu trúc. Host không cần gọi cả hai phương thức cho cùng một mục.
2. Dự án chọn skill tĩnh. Mọi tệp kể cả `SKILL.md` xuất hiện đúng một lần trong `resources`, mỗi tệp có `uri`, `size` tính bằng byte và `digest` dạng `sha256:` nối 64 ký tự hex thường. Khi lấy tệp qua `resources/read`, host xác minh kích thước, SHA-256 trên byte gốc và frontmatter của `SKILL.md`. Nếu lưu phê duyệt, gắn nó với nguồn do host định danh, URI và toàn bộ tập URI/digest. Thay đổi tập này buộc duyệt lại. Đọc tài liệu không tự cấp quyền chạy mã hay sửa mô hình. Chỉ gọi `resources/directory/read` khi server khai báo `directoryRead: true`.
3. Host dùng [`tools/list`](https://modelcontextprotocol.io/specification/2026-07-28/server/tools) để lấy `inputSchema` và `outputSchema`. Hub kiểm tra JSON Schema 2020-12 ở hai chiều, chặn tự tải `$ref` qua mạng. `strict: true` là tùy chọn của dự án hoặc adapter hỗ trợ nó, nằm ngoài đối tượng MCP Tool. Kỹ sư có thể chọn mẫu qua [`prompts/list` và `prompts/get`](https://modelcontextprotocol.io/specification/2026-07-28/server/prompts). Giá trị trong `params.arguments` của prompt là chuỗi. Kết quả là `messages[]`.

[Schema chính thức](https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/schema/2026-07-28/schema.ts) yêu cầu `ttlMs` và `cacheScope` cho `server/discover`, các danh sách trên và [`resources/read`](https://modelcontextprotocol.io/specification/2026-07-28/server/resources). `skills/get` cũng yêu cầu cả hai. Dữ liệu dự án dùng `private`, không dùng chung cache giữa các ngữ cảnh ủy quyền. Với `ttlMs: 0`, host nên coi bản lưu tạm đã hết hạn ngay khi nhận. Chỉ dùng `public` cho dữ liệu độc lập với người dùng.

## 2. Gửi yêu cầu kiểm tra

Trong [Tasks 2026-07-28](https://github.com/modelcontextprotocol/ext-tasks/blob/main/specification/2026-07-28/tasks.md), chỉ `tools/call` có thể trả về tác vụ. Khi yêu cầu hiện tại khai báo extension, Hub có thể trả kết quả ngay hoặc lưu bền tác vụ và trả mã tra cứu. Trước khi trả mã, Hub phải bảo đảm `tasks/get` đã tìm được tác vụ.

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/call",
  "params": {
    "name": "ifc_validate_ids",
    "arguments": {"model_id": "ifc_01", "ids_id": "ids_01"},
    "_meta": {
      "io.modelcontextprotocol/protocolVersion": "2026-07-28",
      "io.modelcontextprotocol/clientInfo": {"name": "aec-host", "version": "0.1.0"},
      "io.modelcontextprotocol/clientCapabilities": {
        "extensions": {"io.modelcontextprotocol/tasks": {}}
      }
    }
  }
}
```

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "result": {
    "resultType": "task",
    "_meta": {
      "io.modelcontextprotocol/serverInfo": {"name": "construction-skills", "version": "0.9.0"}
    },
    "taskId": "1c736394-47b3-4c32-a891-f6ccdd512797",
    "status": "working",
    "createdAt": "2026-10-01T03:00:00Z",
    "lastUpdatedAt": "2026-10-01T03:00:00Z",
    "ttlMs": 86400000,
    "pollIntervalMs": 5000
  }
}
```

## 3. Lấy kết quả sau năm giây

Host lưu `taskId`, đợi theo `pollIntervalMs` rồi gửi yêu cầu mới. Trong một tác vụ, `ttlMs` tính từ `createdAt`. Hub kiểm tra lại quyền trên từng tác vụ và từng báo cáo. Mất kết nối sau khi đã nhận mã thì tiếp tục tra cứu bằng chính mã đó.

```json
{
  "jsonrpc": "2.0",
  "id": 3,
  "method": "tasks/get",
  "params": {
    "taskId": "1c736394-47b3-4c32-a891-f6ccdd512797",
    "_meta": {
      "io.modelcontextprotocol/protocolVersion": "2026-07-28",
      "io.modelcontextprotocol/clientInfo": {"name": "aec-host", "version": "0.1.0"},
      "io.modelcontextprotocol/clientCapabilities": {
        "extensions": {"io.modelcontextprotocol/tasks": {}}
      }
    }
  }
}
```

```json
{
  "jsonrpc": "2.0",
  "id": 3,
  "result": {
    "resultType": "complete",
    "_meta": {
      "io.modelcontextprotocol/serverInfo": {"name": "construction-skills", "version": "0.9.0"}
    },
    "taskId": "1c736394-47b3-4c32-a891-f6ccdd512797",
    "status": "completed",
    "createdAt": "2026-10-01T03:00:00Z",
    "lastUpdatedAt": "2026-10-01T03:00:04Z",
    "ttlMs": 86400000,
    "result": {
      "resultType": "complete",
      "content": [
        {
          "type": "text",
          "text": "{\"report_id\":\"rep_01\",\"checked\":12,\"failed\":2,\"skipped\":0,\"verdict\":\"fail\"}"
        }
      ],
      "structuredContent": {"report_id": "rep_01", "checked": 12, "failed": 2, "skipped": 0, "verdict": "fail"},
      "isError": false
    }
  }
}
```

**Hai trong 12 phép kiểm tra không đạt.** Công cụ đã chạy thành công. Kết quả công cụ nằm ở `result.result`, còn `result.resultType` bên ngoài mô tả việc trả lời `tasks/get`. Dùng `report_id` để lấy chi tiết theo trang. Bản này bỏ `tasks/list` và `tasks/result`.

| Trạng thái hoặc tình huống | Xử lý |
| --- | --- |
| `working` | Tiếp tục hỏi theo khoảng gợi ý mới nhất. Đọc `statusMessage` nếu có. Không dùng `notifications/progress` cho tác vụ. |
| `input_required` | Đọc `inputRequests`. Gửi `tasks/update` với `taskId` và `inputResponses` khớp từng khóa. Duyệt thay đổi mô hình vẫn phải qua chính sách của Hub. |
| Yêu cầu hủy | Gọi `tasks/cancel` với `taskId`. Cả cập nhật và hủy trả xác nhận `resultType: "complete"`. Kiểm tra trạng thái cuối vì tác vụ có thể hoàn thành trước khi hủy có hiệu lực. |
| `cancelled` hoặc `failed` | Dừng hỏi. `failed` kèm `error` dành cho lỗi JSON-RPC. Lỗi nghiệp vụ của công cụ có thể trả `completed` với `result.isError: true` bên trong tác vụ. |

## Tương thích và kiểm thử lỗi

- Thiếu extension Skills, host có thể đọc hướng dẫn như tài nguyên thông thường hoặc dùng gói cục bộ. Host chỉ hỗ trợ Tools vẫn có thể dùng schema và mô tả công cụ. Kiểm thử theo từng bản host trong [ma trận hỗ trợ](https://modelcontextprotocol.io/extensions/client-matrix).
- Với `ifc_index`, `ifc_validate_ids`, `bim_detect_clashes` và `qto_diff`, Hub trả lỗi `-32021` nếu yêu cầu thiếu Tasks. Trường `error.data.requiredCapabilities.extensions["io.modelcontextprotocol/tasks"]` có giá trị `{}`. Host có thể dùng `submit_ifc_validate_ids` với đầu vào gốc, gọi `job_status` bằng `job_id`, sau đó gọi `result_ifc_validate_ids` bằng `result_id` lúc trạng thái là `done`. Các tool còn lại cũng có cặp tương thích theo cùng quy ước tên. Dùng `job_cancel` để yêu cầu hủy. Worker đọc hiện tại không phát sinh `input_required`.
- Thiếu trường bắt buộc trong `params._meta` trả HTTP 400 và `-32602`. Header bắt buộc thiếu hoặc lệch body trả 400 và `-32020`. Phiên bản không hỗ trợ trả 400 và `-32022` kèm `error.data.supported` và `requested`. Phương thức không tồn tại trả 404 và `-32601`. Tên tool hoặc URI skill không tồn tại dùng `-32602`.
- Dùng [quy tắc thương lượng phiên bản](https://modelcontextprotocol.io/specification/2026-07-28/basic/versioning) nếu cần adapter cho host cũ. Không tự hạ phiên bản khi gặp lỗi header hoặc thiếu năng lực. Chỉ công bố extension sau khi kiểm thử theo schema đã ghim và hành vi thực tế.
