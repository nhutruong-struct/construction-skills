# Construction Skills · Kiến trúc và kế hoạch triển khai

> **Đối chiếu triển khai v0.36.0.** [Rà trước 1.0](acceptance.md) gồm 38 nghề và [bàn giao vận hành](handover.md) trên mẫu tổng hợp. [Kiểm bản chụp CDE](cde-snapshot.md) hỗ trợ rà quyền, lịch sử và biên nhận giả định. Không đồng bộ hoặc cấp quyền. [Liên kết hai kỳ 4D/5D](link-4d5d.md) đã chạy trên bốn tệp mẫu. [Đối chiếu Navisworks và BCF](navis-trial.md) đã thử ngoại tuyến. [Kiểm cặp bản trích BBS](bbs-handover.md) hỗ trợ QS đối chiếu theo Mark trước khi bàn giao. [Đối chiếu công tác xây tường](wall-lot.md) triển khai một phần P3-02 trên bốn nguồn đã trích, chưa có đồng bộ CDE. [Sáu quy trình chuyên môn](trades.md) chạy trên bản trích từ dự án. Các skill ưu tiên RevitBridge và AutoCADBridge có sẵn trong ứng dụng AI. Với add-in của Hub, người kiểm có thể duyệt bằng nút trong hộp thoại. Xem [hướng dẫn Phase 2](phase2.md). Sáu phần dưới đây giữ kiến trúc đích và lộ trình của v0.1.0. Các đoạn ghi v0.2.0 mô tả Phase 1. Các đoạn ghi v0.3.0 xác định phạm vi kết nối Phase 2 đã có mã. Chỉ coi một thao tác trong Autodesk là đã nghiệm thu sau khi kiểm tra đúng bản dựng trên mô hình thử.

> [Đối chứng theo nghề](acceptance-35.md) gồm 360 ca trên 36 hồ sơ và 12 tuyến bàn giao. Bộ mới bổ sung 144 ca vào [216 ca gốc](professional-acceptance.md). Trong 124 đặc tả có 101 lệnh chỉ đọc nguồn ngoại tuyến, 11 lệnh bổ sung ở chế độ lập và duyệt, 12 lệnh cần kết nối. Ba bản xem `revit_propose_links`, `docs_propose_batch` và `cde_propose_sync` chỉ so dữ liệu cục bộ, không thể chuyển thành kế hoạch thực thi.

**Đích đầu tiên** là một kỹ sư mới nhận gói thầu có thể mở bàn giao, phát hiện sai phiên bản, kiểm mô hình theo IDS và nộp bản nháp có bằng chứng cho người hướng dẫn. Để đạt đích này, bản đầu chạy được trên tệp do dự án cung cấp, có thể thử trong nhóm chưa mua phần mềm Autodesk.

| Lớp | Đơn vị người dùng nhìn thấy | Giá trị và giới hạn |
|---|---|---|
| Nhận việc | [5 skill huấn luyện](onboarding.md) | Từ nhận vai trò đến làm thử, kiểm lại và bàn giao. Không tự cấp quyền |
| Vị trí | [38 gói theo 5 nhóm nghề tại Việt Nam](vi-roles.md) | Hướng dẫn, biểu mẫu, dữ liệu cần có, đầu ra, ngoại lệ và người kiểm |
| Nghiệp vụ | 110 hợp đồng trong danh mục, 12 công cụ tiếp nhận và hỗ trợ quy trình | Đã bổ sung 47 lệnh và mở rộng `cde_check_delivery`. [Xem 48 mẫu chính, 8 biến thể và 8 công cụ bổ sung](workbench.md) |
| Thực thi | Hub, worker tệp mở, adapter và add-in | Tách đọc, lập kế hoạch và ghi. Chỉ quảng bá tính năng đã chạy qua kiểm thử |

**v0.2.0** có [trang nhận việc](../index.html), 39 skill, [Hub stdio Python](../servers/hub.py), kho SQLite, hàng đợi tác vụ, duyệt kế hoạch qua terminal và bộ xử lý tệp nhỏ. Xem [kiểm thử giao thức](mcp-wire.md), [OpenBIM và DXF](file-workers.md), [bảng tính](tables.md) và [giới hạn bảo mật](../SECURITY.md).

**v0.3.0** có 42 skill. Ba skill mới hỗ trợ truy vấn Revit, AutoCAD và Navisworks trên Windows, kèm quy trình đề xuất, duyệt và xác nhận trong ứng dụng. [Hướng dẫn Phase 2](phase2.md) ghi cách ghép nối, giới hạn và kiểm thử. Bản này phục vụ một tài khoản cục bộ. HTTP, đa người dùng, CDE trực tuyến và Undo tự động trên ứng dụng nằm ngoài phạm vi phát hành.

## 1. Monorepo và đóng gói skill

### Cấu trúc GitHub và phần dự kiến mở rộng

```text
construction-skills/
├── README.md · LICENSE · CONTRIBUTING.md · SECURITY.md
├── index.html                     # tạo bằng python -m servers.guide
├── .github/workflows/contracts.yml
├── skills/
│   ├── vn-role-start/              # bắt đầu nhận việc
│   ├── vn-quantity-surveyor/       # ví dụ gói nghề
│   │   ├── SKILL.md
│   │   ├── skill.json
│   │   ├── references/first-week.md
│   │   ├── templates/ledger.csv
│   │   └── examples/case.json
│   ├── live-revit/ · live-autocad/ · live-navisworks/
│   └── ifc-ids-check/              # quy trình kỹ thuật tái sử dụng
├── servers/
│   ├── catalog.py · ledger.py · guide.py · coach.py · routing.py
│   ├── hub.py · local.py · runtime.py · storage.py · jobs.py · plans.py
│   ├── openbim.py · drafting.py · tables.py · extras.py
│   ├── native.py · native_pipe.py · native_schema.py
│   └── adapters/cde/              # dự kiến
├── native/{Shared,Revit,AutoCAD,Navisworks,Smoke}/
├── schemas/
│   ├── skill.schema.json · tools.json · protocol.lock.json · roles.json
│   └── artifacts/                 # sẽ thêm theo từng loại dữ liệu
├── templates/                     # schedule, BOQ, đơn giá
├── examples/                      # ca bàn giao, thông điệp, IFC + IDS
├── tests/                         # xác minh catalog, schema, ví dụ và sổ
└── docs/                          # blueprint, hướng dẫn theo nghề, phụ lục
```

### Quy ước một thư mục, một PR

Mỗi thư mục con trực tiếp của `skills/` là một gói. Tên, mô tả, giấy phép và phiên bản nằm trong frontmatter. Theo [Agent Skills](https://agentskills.io/specification), tên dài 1–64 ký tự, dùng chữ thường ASCII, số và dấu nối đơn, trùng tên thư mục. Mô tả dài 1–1.024 ký tự, nêu công việc và tình huống kích hoạt. Dùng chuỗi cho các giá trị trong `metadata`. Phần thân chỉ dẫn cách chọn hồ sơ, làm việc, kiểm chứng, dừng và bàn giao.

```yaml
---
name: ifc-ids-check
description: Validate IFC properties against IDS. Dùng khi kiểm tra yêu cầu thông tin IFC theo tệp IDS.
license: MIT
metadata:
  version: "0.1.0"
  domain: coordination
---
```

`skill.json` là cấu hình của dự án theo [schema v1](../schemas/skill.schema.json). Dùng nó để khai báo phụ thuộc tool, mẫu URI, mức tác động và prompt, giữ `SKILL.md` đọc được trên coding agent độc lập. Xem [manifest đầy đủ](../skills/ifc-ids-check/skill.json). Lệnh `python -m servers.catalog` đọc an toàn metadata, kiểm ví dụ với schema, từ chối trùng tên prompt, tính digest cho từng tệp rồi in phần kết quả `skills/list`. Không cần chỉnh registry. Các tệp phát hành phải nằm trong thư mục skill, không chèn bí mật hoặc hồ sơ công trình.

- **Gói mới dùng tool có sẵn** chỉ cần thêm thư mục cùng ca thử. Tài liệu nghề và tệp mẫu đi cùng gói. CI không import mã trong skill. Hub lọc các tool theo chế độ và thư viện hiện có. Chỉ dẫn có thể dùng thủ công vẫn đọc được khi thiếu adapter. Muốn nhận dạng thêm tên nghề từ lời giới thiệu, bổ sung từ khóa vào [từ điển nghề](../schemas/roles.json).
- **Năng lực thực thi mới** cần PR riêng cho hợp đồng, implementation và bộ kiểm quyền. Cấm dùng manifest để tự nạp thư viện, mở socket, thêm đường dẫn hoặc chạy script. Bản phát hành đóng băng tệp và hash. Không cho phép ghi vào thư mục đang phục vụ.
- **Phân phối v0.3.0** qua mã nguồn, trang hướng dẫn ngoại tuyến và gói học việc. Hub stdio chạy trực tiếp từ repository. Gói cài đặt qua trình quản lý gói, image OCI và trình cài add-in ký số là mục tiêu về sau.

### Khả năng liên thông MCP

Cơ sở là [MCP 2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28/basic/index), dùng stateless JSON-RPC. [Skills over MCP](https://github.com/modelcontextprotocol/ext-skills) hiện ở Beta, [Tasks](https://github.com/modelcontextprotocol/ext-tasks) có bản Stable cho revision này. Hai extension có vòng đời độc lập với lõi. [Khóa ba schema](../schemas/protocol.lock.json) bằng SHA-256 để phát hiện thay đổi upstream. [Phụ lục giao thức](mcp-wire.md) có sáu thông điệp đã kiểm tra kiểu, mã lỗi và header.

1. Hub hỗ trợ `server/discover`. Mỗi request mang `params._meta` với phiên bản và client capabilities, ví dụ cũng gửi clientInfo. Không dùng phiên khởi tạo cũ cho endpoint này. Bản v0.2.0 có chế độ `--legacy` riêng cho host dùng `initialize` của revision 2025-11-25. Xem [quy tắc versioning](https://modelcontextprotocol.io/specification/2026-07-28/basic/versioning).
2. Hỗ trợ `tools/list` và `tools/call`, `resources/list`, `resources/templates/list`, `resources/read`, `prompts/list` và `prompts/get`. Host có Skills dùng `skills/list` hoặc `skills/get` theo URI, tải nội dung qua `resources/read`. Ví dụ `skill://vn-planning-engineer/SKILL.md`. Mỗi skill tĩnh có frontmatter nguyên vẹn và tập file chứa URI, size theo byte, SHA-256. Host đối chiếu digest và metadata trước khi sử dụng. Không chia một skill qua nhiều trang.
3. Host thiếu Skills có thể đọc tài nguyên hướng dẫn, cài thư mục cục bộ hoặc dựa vào mô tả tool. Host thiếu Prompts dùng quy trình trong `SKILL.md`. Thiếu Resources, giao diện cho phép người dùng chọn tài liệu đã đăng ký và tool trả bản tóm tắt. Thiếu Tasks áp dụng mục 4. Client chỉ có API gọi hàm cần host/adapter thực hiện MCP, phân quyền và ánh xạ kết quả.
4. Với Gemini, Codex/GPT, Claude, Grok, DeepSeek, lưu riêng tên và bản ứng dụng, model, transport, revision, extension hỗ trợ, ca thử và bằng chứng. Mặc định “chưa kiểm chứng” cho cả năm. Không tự nhận tương thích vì tên model. Đối chiếu [ma trận extension](https://modelcontextprotocol.io/extensions/client-matrix), kiểm lại khi cập nhật host.

## 2. Cầu nối và bảo vệ dữ liệu

```mermaid
flowchart LR
    U["Kỹ sư và AI host"] -->|stdio, HTTP dự kiến| H["MCP Hub · Python"]
    H --> P["Kiểm danh tính, chính sách, schema"]
    P --> A["Kho bản chụp và báo cáo"]
    P --> J["Sổ job, kế hoạch và biên nhận"]
    J --> O["Worker Python · IFC, IDS, BCF, DXF, CSV, Excel"]
    J --> M["Mock · dữ liệu tổng hợp"]
    J --> B["Bộ điều phối Python · Windows named pipe"]
    B --> N["Add-in C# · Revit, AutoCAD, Navisworks"]
    J -.-> C["Dự kiến · Adapter CDE và BCF API"]
    O --> A
    V["Terminal duyệt kế hoạch"] --> J
```

### Ranh giới thực thi

| Thành phần | Trách nhiệm | Giới hạn |
|---|---|---|
| Hub Python | Lọc danh mục, định tuyến theo schema, kiểm quyền, chuyển JSON-RPC sang lệnh nội bộ, lưu dấu vết | Bản thiết kế ban đầu dự kiến TypeScript. Bản v0.2.0 dùng Python để chạy Hub và các worker trong cùng môi trường cài đặt. Tác vụ nặng chạy ở tiến trình con |
| OpenBIM Engine Python | Worker cô lập theo tiến trình dùng IfcOpenShell, IfcTester, bộ đọc/ghi BCF, ezdxf và bộ đọc bảng tính. Chạy headless không cần cài Autodesk | Không nhận token CDE. Tệp nguồn chỉ đọc. Tạo tệp dẫn xuất riêng. [Quy trình, giới hạn và giấy phép phụ thuộc](openbim.md) |
| Native C#/.NET | Add-in chạy trong ứng dụng. Xác minh phiên và phiên bản tài liệu, chuyển lệnh về ngữ cảnh API. Yêu cầu xác nhận riêng khi ghi | Không chuyển đối tượng API ra ngoài luồng ứng dụng. Xem [cách hoạt động và thiết kế mở rộng](native-bridges.md) |
| Kho dữ liệu | Bản cục bộ dùng SQLite WAL và thư mục dự án riêng. Bản nhiều người dùng dùng PostgreSQL, object store mã hóa, hàng đợi có lease và transactional outbox | Hệ tệp người dùng nằm ngoài vùng tạm. Không đặt SQLite dùng chung trên ổ mạng |
| CDE dự kiến | Adapter theo nhà cung cấp, quyền đọc và phát hành tách biệt. Lưu remote ID, revision, biên nhận, điểm khôi phục | Gửi ra ngoài cần đích được chấp thuận và quyền trên đúng dự án. Không tự chuyển dữ liệu sang cloud |

**Kiến trúc đích.** Kỹ sư đăng ký tệp qua giao diện cục bộ hoặc uploader đã xác thực bên ngoài MCP. Kiểm dung lượng, định dạng và hash trước khi cấp ID. Hub phân giải ID trong phạm vi tổ chức, dự án và người dùng. Mỗi yêu cầu nội bộ giữ `request_id, principal_id, project_id, mode, operation, adapter_version, input_digests, deadline, trace_id`. Hub tự đặt trường bảo mật. Add-in chỉ nhận tập lệnh đã định kiểu cùng tài liệu và revision xác định. Không có tool thực thi chuỗi lệnh tùy ý.

**Ngữ cảnh native.** Revit dùng hàng đợi và `ExternalEvent.Raise()`, xử lý trong `IExternalEventHandler.Execute`. Chỉ mở transaction lúc ghi, kết thúc trước khi trả callback. AutoCAD điều phối trong ngữ cảnh lệnh, dùng `DocumentLock` khi cần và database transaction. Navisworks tuần tự hóa trên luồng giao diện, tách truy vấn kết quả đã lưu với chạy lại test làm đổi trạng thái. Hub mở named pipe tới PID người vận hành đã chọn. Add-in giới hạn truy cập theo tài khoản Windows. Chưa có xác thực ứng dụng hai chiều.

### Ba chế độ và vòng đời một lần ghi

**v0.2.0** mặc định `read_only` và vẫn lưu kết quả trong kho SQLite. `mock_mode` dùng kho tách biệt, chỉ bật hai công cụ nhận việc, `read_report` và `mock_native_check`. Trong `plan_and_approve`, [bộ xử lý kế hoạch](../servers/plans.py) nhận đúng một đề xuất, tạo bản sao ở mã đích chưa tồn tại hoặc thu hồi bản sao. Người dùng soát báo cáo và nhập đủ hash tại terminal. Hệ thống dùng SHA-256 trên JSON tuần tự hóa nhất quán trong Python. Chữ ký người duyệt, giao diện tách biệt, chuẩn hóa liên ngôn ngữ, hoàn tác trên ứng dụng native và các quyền độc lập là yêu cầu của thiết kế đích dưới đây.

**v0.3.0** bổ sung đường ghi trực tiếp vào phiên Autodesk trong `plan_and_approve`. Người dùng chủ động bật add-in, ghim PID rồi gọi `native_status`. Hub gắn kế hoạch với `document_id`, `revision`, một thao tác và báo cáo xem trước. Sau duyệt tại CLI, Hub ghi biên nhận tạm trước khi gửi. Add-in kiểm mã xem trước dùng một lần, yêu cầu xác nhận tại máy và kiểm lại phiên bản. Mất phản hồi thì tra `native_receipt` theo mã biên nhận, đọc `report_id`, kiểm trực tiếp trong ứng dụng và giữ trạng thái `reconciliation_required`. Không tự gửi lại lệnh. `prepare_revert` chỉ áp dụng cho bản sao đã tạo trong kho tệp. Bảng và vòng đời dưới đây mô tả thiết kế đích.

| Chế độ phía server | Hành vi được phép | Bắt buộc chặn |
|---|---|---|
| `read_only` mặc định | Đọc snapshot, tính, trả báo cáo và tệp dẫn xuất riêng có TTL. Hủy tác vụ phân tích của chính mình nếu có quyền | Chỉnh nguồn, checkout, tạo file ngoài vùng tạm, export native, gửi CDE và thực thi kế hoạch |
| `plan_and_approve` | Tạo đề xuất, so trước/sau, kỹ sư duyệt độc lập, kiểm lại rồi mới thực hiện | Ghi không có phê duyệt, tự mở rộng phạm vi, phát lại, đổi đích hoặc thay revision |
| `mock_mode` | Chạy cùng schema với dữ liệu tổng hợp, đồng hồ cố định, CDE giả và lỗi mô phỏng | Mạng, IPC thật, tệp thật, chìa khóa thật, dùng biên nhận mock cho phiên live |

1. Tool `*_propose_*` trả `proposal_id` chỉ tham chiếu thay đổi. Khi tạo BCF mới, người dùng đăng ký trước một đích trong UI. UI trả `target_id=slot_bcf_01` và `revision=absent` cho host. `bcf_propose_topics` với `bcf_id=null` chỉ dựng nội dung đề xuất. `plan_actions` ràng buộc nội dung với đích tạo mới nếu chưa tồn tại. Đề xuất không chạy code người dùng.
2. [plan_actions](../examples/plan.json) nhận một đích, revision và danh sách đề xuất. Phân giải tập phần tử cụ thể, phụ thuộc, thao tác, dung sai, tác động lên type/instance, tệp, CDE, khối lượng, ảnh trước, cách xác minh và phục hồi. Từ chối danh sách khác đích hoặc xung đột. Chuẩn hóa theo [RFC 8785](https://www.rfc-editor.org/rfc/rfc8785.html) rồi băm SHA-256 cả người đề nghị, phạm vi quyền, phiên bản policy, adapter, TTL và các hash đầu vào.
3. Giao diện tin cậy hiển thị bản so sánh cho đúng người duyệt. Ghi bằng chứng duyệt có chữ ký ràng buộc `plan_id, plan_hash, approver, project, expires_at`. Mặc định thử 10 phút, có nút từ chối. Không truyền credential duyệt cho model. Chat “đồng ý”, annotation hay trường `approved:true` đều không cấp quyền.
4. [execute_plan](../examples/commit.json) chỉ nhận ID, hash và khóa chống lặp. Kiểm lại trước khi ghi, khóa theo đích, đánh dấu nguyên tử quyền duyệt đã dùng và giữ biên nhận theo khóa. Cùng khóa, cùng nội dung trả lần chạy cũ. Khác nội dung báo xung đột. Khi tài liệu thay đổi trả `STALE_REVISION` và lập lại. Ghi xong đọc lại, so với kỳ vọng. Biên nhận liệt kê từng lô, revision mới, ID sản phẩm và băm tệp. Hash trong ví dụ là giá trị mô phỏng.
5. Lỗi khi transaction còn mở thì rollback nếu được phép. Sau commit, `prepare_revert` tạo đề xuất bù chỉ khi khớp ảnh sau. Chạy lại bước duyệt. CDE dùng phiên bản đính chính hoặc mở lại issue. Nếu mất kết nối ngay sau ghi, gắn `reconciliation_required`, khóa lần chạy và đối chiếu trước khi thử lại. Không hứa giao dịch nguyên tử giữa Revit, tệp và CDE.

### Kiểm soát truy cập và bảo mật

- Theo [MCP Authorization](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization) và [security guidance](https://modelcontextprotocol.io/docs/2026-07-28/tutorials/security/security_best_practices), dùng TLS, xác thực token đúng issuer, audience, hạn và scope. Tách credential cho CDE. HTTP kiểm Origin và header, local bind loopback. stdio dùng tài khoản hệ điều hành, chỉ cấp root dự án đã chọn. Kiểm quyền trên từng lần đọc, poll, hủy, xem artifact và execute.
- Phân tách `project.read`, `plan.create`, `plan.approve`, `native.write`, `cde.publish`. Vai trò nghề chỉ gợi ý workflow. Manifest, prompt, dữ liệu BIM, ghi chú CAD và nội dung Excel không thể thay chính sách. Giảm tối đa dữ liệu gửi model ngoài tổ chức. Mặc định chỉ gửi số liệu tóm tắt và ID đã lọc.
- Chặn thoát thư mục, symlink, ZIP bomb, XML external entity, macro, liên kết ngoài, công thức CSV/XLSX nguy hiểm và tự tải schema từ mạng. Cô lập parser, đặt hạn ngạch RAM/CPU/thời gian. Log có trace, tác nhân, thời điểm, hash, quyết định, số lượng, lỗi. Không ghi token, nội dung mô hình hay dữ liệu nhân sự vào log chung.

## 3. Công cụ, tài nguyên và quy trình của tám nhóm

**v0.2.0** triển khai giới hạn 30 trong 45 hợp đồng thuộc lộ trình. Khi cài đủ thư viện, `plan_and_approve` công bố 40 tool gồm 30 hợp đồng Phase 1, hai tool nhận việc và tám tool hỗ trợ host thiếu Tasks. `read_only` công bố 33 tool. Host nên lấy `tools/list` của chính phiên đang chạy. Các prompt ví dụ và URI nghiệp vụ trong tám nhóm là mẫu thiết kế. Hub hiện phục vụ prompt của từng skill, `nhan-viec`, tài nguyên gói cùng metadata tệp, báo cáo và biên nhận theo chế độ.

**v0.3.0** thêm 5 hợp đồng kết nối trực tiếp và triển khai có giới hạn 6 hợp đồng Phase 2 đã thiết kế trước. Khi ghim cả ba ứng dụng, có tối đa 12 tool native gồm 6 tool đọc và 6 tool xem trước. Các thao tác ghi dùng chung `plan_actions` và `execute_plan` của Phase 1. Công cụ hiển thị theo PID và quyền khi khởi động. Luôn kiểm tra kết nối bằng `native_status` trước khi dùng.

[Catalog 50 hợp đồng](../schemas/tools.json) là bản máy đọc. Trong mỗi bản ghi, `domain`, `phase`, `effect`, `strict:true` là chính sách nội bộ. Chỉ chiếu `name`, `description`, `inputSchema`, `outputSchema` và trường MCP hợp lệ khác khi đã triển khai. Theo [MCP Tools](https://modelcontextprotocol.io/specification/2026-07-28/server/tools), không giả định `strict` là trường chuẩn. Với adapter có [chế độ strict riêng](https://developers.openai.com/api/docs/guides/function-calling), bật khi schema đích tương thích. Hub luôn kiểm [JSON Schema 2020-12](https://json-schema.org/draft/2020-12) hai chiều. Mọi object đóng, mọi khóa bắt buộc, dùng nhánh `null` khi cho phép thiếu giá trị.

```json
{
  "name": "ifc_validate_ids",
  "strict": true,
  "inputSchema": {
    "type": "object",
    "additionalProperties": false,
    "properties": {
      "model_id": {
        "type": "string",
        "pattern": "^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,127}$"
      },
      "ids_id": {
        "type": "string",
        "pattern": "^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,127}$"
      }
    },
    "required": [
      "model_id",
      "ids_id"
    ]
  },
  "outputSchema": {
    "type": "object",
    "oneOf": [
      {
        "type": "object",
        "additionalProperties": false,
        "properties": {
          "report_id": {
            "type": "string",
            "pattern": "^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,127}$"
          },
          "checked": {
            "type": "integer",
            "minimum": 0,
            "maximum": 9007199254740991
          },
          "failed": {
            "type": "integer",
            "minimum": 0,
            "maximum": 9007199254740991
          },
          "skipped": {
            "type": "integer",
            "minimum": 0,
            "maximum": 9007199254740991
          },
          "verdict": {
            "type": "string",
            "enum": [
              "pass",
              "fail",
              "incomplete"
            ]
          }
        },
        "required": [
          "report_id",
          "checked",
          "failed",
          "skipped",
          "verdict"
        ]
      },
      {
        "type": "object",
        "additionalProperties": false,
        "properties": {
          "report_id": {
            "type": "string",
            "pattern": "^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,127}$"
          },
          "checked": {
            "type": "integer",
            "minimum": 0,
            "maximum": 9007199254740991
          },
          "failed": {
            "type": "integer",
            "minimum": 0,
            "maximum": 9007199254740991
          },
          "skipped": {
            "type": "integer",
            "minimum": 0,
            "maximum": 9007199254740991
          },
          "verdict": {
            "type": "string",
            "enum": [
              "pass",
              "fail",
              "incomplete"
            ]
          },
          "truncated": {
            "type": "boolean",
            "const": true
          },
          "report_count": {
            "type": "integer",
            "minimum": 0
          },
          "stored_count": {
            "type": "integer",
            "minimum": 0,
            "maximum": 25000
          },
          "scope_hint": {
            "type": "string",
            "minLength": 1,
            "maxLength": 512
          }
        },
        "required": [
          "report_id",
          "checked",
          "failed",
          "skipped",
          "verdict",
          "truncated",
          "report_count",
          "stored_count",
          "scope_hint"
        ]
      }
    ],
    "unevaluatedProperties": false
  }
}
```

**Cách đọc các bảng.** Mỗi ô là danh sách thuộc tính JSON của một object. Mặc định là ID chuỗi bất biến trong registry, không nhận path, URL hay GUID IFC trực tiếp. `n` là số nguyên không âm, `int` nguyên có dấu, `dec` chuỗi thập phân, `mm` số milimét, `str` chuỗi, `ids` mảng ID, `maybe` ID hoặc null, `maybeDec` thập phân hoặc null. `time` có múi giờ, `date` là YYYY-MM-DD, `cur` cursor hoặc null. Các lựa chọn cách nhau bằng `/` là enum. `limit` 1–100, `pct` phần trăm thay đổi, `currency` mã ba chữ hoa, `trials` số lượt mô phỏng, `seed` hạt giống tái lập. P là giai đoạn sớm nhất có thể triển khai một phần chức năng.

**Quy tắc dữ liệu.** Dùng URI mẫu `aec://projects/{project}/{loại}/{revision}` thay `{loại}` bằng từng tên tài nguyên bên dưới. Mỗi tài nguyên quy định MIME, schema, nguồn, revision, hash, scope đọc và người quản lý. Tập chọn, bảng ánh xạ, bảng giá, file hoặc batch được đăng ký trước qua UI/CLI hoặc từ kết quả tool. ID trỏ tới bản bất biến, không tự chuyển sang latest. Phân biệt ID bản chụp đưa vào tool và mã mô hình ổn định trong lịch sử đối soát. Hub kiểm loại tài nguyên, đúng dự án và quyền ngay cả khi JSON hợp lệ.

**Chọn đúng công cụ.** Viết mô tả độc lập theo ý định, điều kiện, đơn vị, tác động và kiểu kết quả. Ví dụ `ifc_validate_ids` kiểm yêu cầu thông tin, `bim_detect_clashes` kiểm hình học. Không đặt tên mơ hồ kiểu `run_script`. Khi host chỉ muốn lập báo cáo, không tự gọi lệnh ghi. Prompt là mẫu do người dùng chọn. Trả `messages[]` từ `prompts/get` với đối số chuỗi đã kiểm. Không phụ thuộc prompt riêng hãng hay ép `tool_choice`. Không thể bảo đảm model luôn chọn đúng nên bắt buộc kiểm tham số và quyền ở server.

### Hợp đồng dùng chung

| Tool | Input | Output | P |
|---|---|---|---|
| `inspect_asset` | `asset_id` | `kind:str`, `revision`, `sha256:sha` | 1 |
| `read_report` | `report_id`, `cursor:cur`, `limit:limit` | `rows:rows`, `next_cursor:cur` | 1 |
| `plan_actions` | `target_id`, `revision`, `proposal_ids:ids` | `plan_id`, `plan_hash:sha`, `diff_id`, `expires_at:time`, `reversible:bool` | 1 |
| `execute_plan` | `plan_id`, `plan_hash:sha`, `idempotency_key` | `receipt_id`, `state:committed/partial/not_executed/reconciliation_required`, `revision:maybe`, `report_id` | 1 |
| `prepare_revert` | `receipt_id`, `current_revision` | `proposal_id`, `conflicts:n`, `report_id` | 1 |
| `job_status` | `job_id` | `state:queued/running/done/error/cancelled`, `result_id:maybe`, `report_id:maybe` | 1 |
| `job_cancel` | `job_id` | `accepted:bool` | 1 |
| `review_table_import` | `tool`, `project`, `as_of`, `source_name`, `revision`, `authorized`, `template_json`, `table`, `data`, `columns`, `units` | `source_id`, `tool`, `revision`, `rows`, `sha256`, `source_sha256`, `mapping_sha256` | 1 |
| `records_check` | `ledger_id`, `role_id`, `as_of:date` | `report_id`, `records:n`, `incomplete:n`, `duplicate_ids:n`, `overdue:n`, `blocked:n` | 1 |

**Hợp đồng điều khiển.** `records_check` nhận sổ theo nghề, ngay cả khi không có CAD. `read_report` trả `rows[]` gồm subject, rule, outcome, detail và `next_cursor` ở cấp kết quả. Xem [trang ví dụ](../examples/ids-page.json). URI `aec://projects/{project}/reports/{report_id}` cung cấp trang đầu. Lấy phần còn lại bằng `read_report`. Mục con `/evidence/{evidence_id}` là đề xuất mở rộng. `subject` có thể là IFC GlobalId chứa ký tự đặc biệt. `aec://projects/{project}/receipts/{receipt_id}` trỏ các ID sản phẩm đã xác minh. `job_status` và `job_cancel` chỉ phục vụ host dùng phương án tương thích.

### Kết nối trực tiếp trong Phase 2

| Tool | Input | Output | P |
|---|---|---|---|
| `native_receipt` | `receipt_id` | `receipt_id`, `state`, `revision`, `report_id`, `reason`. Chỉ đọc lại kết quả từ đúng phiên đã ghim | 2 |
| `native_status` | `host:revit/autocad/navisworks` | `host`, `pid:int`, `protocol_version:2`, `document_id`, `revision:sha` | 2 |
| `revit_read` | `document_id`, `revision:sha`, `query:object` | `report_id`, `count:n` | 2 |
| `cad_read` | `document_id`, `revision:sha`, `query:object` | `report_id`, `count:n` | 2 |
| `navis_read` | `document_id`, `revision:sha`, `query:object` | `report_id`, `count:n` | 2 |
| `native_propose` | `document_id`, `revision:sha`, `change:object` | `proposal_id`, `report_id` | 2 |

Đối tượng `query` hoặc `change` có trường `action` và tập trường riêng theo [schema của ứng dụng](../servers/native_schema.py). Tập dữ liệu lớn được thu hẹp theo thao tác. Với truy vấn hỗ trợ `limit`, dùng 1–199. Sau đó phân trang báo cáo bằng `read_report`, tối đa 100 dòng mỗi trang. Kiểm dấu hiệu cắt bớt kết quả trước khi kết luận về toàn mô hình.

Sáu công cụ khác dùng cùng kênh kết nối. `revit_query` đọc theo bộ lọc JSON đã đăng ký. `revit_propose_elements` chỉ tạo một tường thẳng Basic. `revit_propose_parameters` chỉ cập nhật một giá trị Text chia sẻ trên instance. `revit_propose_export` chỉ xuất một view. `docs_propose_sheets` chỉ tạo một tờ với một viewport. `navis_propose_test` đề xuất chạy lại một phép kiểm đã lưu. Đổi liên kết bằng `revit_propose_links` và xuất theo lô bằng `docs_propose_batch` chưa được bật.

### Kiểm chứng qua cầu nối trong v0.6.0 và v0.6.1

Lệnh `navis_reconcile_saved` kiểm ba báo cáo với bảng đối chiếu độc lập trước khi lập nháp. Ba lệnh chỉ đọc `cad_check_rectangle`, `revit_check_wall` và `navis_check_saved_clashes` kiểm bản trích giới hạn trong Hub. [Kết quả trực tiếp và mô phỏng](field.md) phân biệt dữ liệu từ hai phiên AutoCAD, giao dịch thử Revit và dữ liệu Navisworks giả định. Tệp nguồn mẫu nằm trong `examples/field`.

### Công cụ nhận bản trích từ v0.5.0 đến v0.14.0

Hàm `read_tools()` hợp nhất 51 khai báo tĩnh, một lệnh [nhập bảng qua hội thoại](workbench-input.md), sáu hợp đồng qua [bộ đăng ký](../servers/trades.py), một hợp đồng [đối soát CDE](cde-snapshot.md) và sáu hợp đồng cho [lô liên ngành](../servers/wall_lot_review.py), [tường đặc](../servers/revit_wall_lot_review.py), [tường có ô cắt](../servers/revit_opening_lot_review.py), [kết cấu bê tông](../servers/revit_concrete_review.py) cùng [BBS](../servers/revit_bbs_review.py) và [tồn kho thép](bbs-stock.md). Trang tra cứu thêm hai công cụ nhận việc, mười công cụ hỗ trợ quy trình và 47 lệnh [theo nghề](workbench.md), tổng cộng 124 đặc tả. Tính cả `cde_check_delivery` được dùng lại, mục Theo nghề có 48 lệnh chính. Danh sách thực thi phụ thuộc chế độ, thư viện và các cầu nối đang bật. Gói A–F thuộc lớp xử lý ngoại tuyến, cùng chính sách chỉ đọc của Phase 1. Dữ liệu từ ứng dụng đang mở đi qua cầu nối trước.

Sáu ca A–F giữ `source` và `revision` để truy ngược bản trích. Bộ kiểm kho thép giữ mã tài liệu, lần sửa, nguồn kho, nguồn giá và ngày chốt. [Sáu ca thực hành](trades.md) mô tả cách kiểm từng sản phẩm.

| Công cụ | Đầu vào chính | Đầu ra chính | Việc cần người kiểm |
|---|---|---|---|
| `cad_shopdrawing` | `paper`, `details`, `tolerance_mm` | Đường bao, chuỗi kích thước, tỷ lệ và lỗi bố trí | Đối chiếu kích thước độc lập |
| `revit_model_package` | Phạm vi, mô hình, đề xuất, tờ và view | `changes`, `sheets`, `stops`, `post_checks` | Xác minh tác động đổi Type và mã phần tử |
| `clash_bcf_review` | `clashes`, `previous_issues`, phạm vi và dung sai | `groups`, `draft_topics`, `follow_up` | Kiểm tra lại cặp trước khi đóng |
| `qs_wall_boq` | `walls`, `deduction`, `previous_boq` | `lines`, `totals`, `unmapped` | Chốt quy tắc trừ lỗ và mã BOQ |
| `qa_inspection_dossier` | Checklist, chứng từ, kết quả, NCR và điểm dừng | `draft`, `findings`, `status` | Rà điều kiện trình và thẩm quyền ký |
| `planning_lookahead` | `activities`, `calendar`, `data_date`, `lookahead_days` | `critical_path`, `forecast_finish`, `lookahead` | Rà lịch, quan hệ và mốc gốc |
| `wall_lot_review` | `scope`, `data_date`, `records`, `qs`, `qa`, `planning`, `prices`, `links` | `quantities`, `schedule`, `cost`, `actions`, `status` | Xác nhận phạm vi, hiệu lực giá, lịch và bằng chứng theo [phạm vi xây tường](wall-lot.md) |
| `revit_wall_lot_review` | `snapshots`, `measurements`, `bindings`, `lot` | Kết quả lô cùng `revit.checked_ids` và số đo gốc | [Rà liên kết và hình học](revit-lot.md), xác minh tường đặc và phạm vi nguồn |
| `bbs_stock_review` | `bbs`, `inventory`, `rates`, `cut_vnd`, `inventory_source`, `price_source`, `as_of` | `patterns`, `balance`, `cost`, `optimal`, `explanation` | [Kiểm cây tồn](bbs-stock.md), tình trạng lô, hao và dư, giá cây mới và phí cắt. Không ghi kho hoặc tạo đơn mua |
| `revit_bbs_review` | `document`, `revision`, `bars`, `laps`, `stock_mm`, `kerf_mm`, `baseline_revision`, `baseline` | `rows`, `groups`, `changes`, `patterns`, `reconciliation`, `total_mass_kg` | [Bảng thống kê thép](revit-bbs.md) theo đường tim, đối chiếu làm tròn Revit và thay đổi theo Mark |
| `revit_concrete_review` | `document`, `revision`, `as_of`, `members`, `plan`, `bars`, `baseline_revision`, `baseline` | `rows`, `contacts`, `bars`, `items`, `changes`, `total_vnd` | [Bê tông, cốp pha và thanh thẳng](revit-concrete.md) từ sáu mặt và thể tích vật liệu |
| `revit_opening_lot_review` | `snapshots`, `measurements`, `bindings`, `lot`, `hosts`, `inserts` | `reconciliation`, `deduction`, `cost`, `schedule`, `actions` | [Đối chiếu cửa và lỗ mở](revit-openings.md) theo từng tường chủ và quy tắc BOQ |

### 3.1 · Thiết kế và tiêu chuẩn

| Tool | Input | Output | P |
|---|---|---|---|
| `design_check_rules` | `model_id`, `rulepack_id`, `jurisdiction`, `edition` | `report_id`, `passed:n`, `failed:n`, `unknown:n` | 1 |
| `design_rank_layouts` | `spaces_id`, `brief_id`, `constraints_id` | `options_id`, `feasible:n`, `rejected:n`, `report_id` | 1 |
| `design_structural_options` | `grid_id`, `basis_id`, `loads_id` | `options_id`, `assumptions_id`, `report_id` | 1 |

**Resources** gồm `brief`, `codes`, `design-basis`, `loads`, `survey`. Mỗi rule có ID, điều khoản, bản, vùng áp dụng, điều kiện tiên quyết, phép so, đơn vị và người kiểm duyệt. Phân biệt QCVN và TCVN, khóa hồ sơ áp dụng theo dự án. Tra [ví dụ danh mục VSQI](https://tieuchuan.vsqi.gov.vn/tieuchuan/view?sohieu=TCVN+2737%3A2023), [phụ lục quốc gia Eurocode](https://eurocodes.jrc.ec.europa.eu/en-eurocodes-implementation/national-standards) và [ấn bản IBC](https://www.iccsafe.org/products-and-services/i-codes/ibc/). Không đóng gói toàn văn có bản quyền.

**Prompt `review-design(model_id,rulepack_id)`** — “Rà công năng tầng 3, nêu phòng thiếu diện tích, giả định và tiêu chí chưa kiểm được.” Lọc điều kiện áp dụng trước. Tối ưu theo ràng buộc cứng rồi chấm điểm liền kề, giao thông và diện tích. Kết cấu chỉ so sánh phương án sơ bộ trên đầu vào đã xác nhận. Thiếu tải, địa chất hoặc căn cứ thì đánh dấu chưa xác định và chuyển chủ trì.

### 3.2 · AutoCAD và DXF

| Tool | Input | Output | P |
|---|---|---|---|
| `cad_audit` | `drawing_id`, `standard_id` | `report_id`, `deviations:n`, `unsupported:n` | 1 |
| `cad_propose_layers` | `drawing_id`, `revision`, `layer_table_id` | `proposal_id`, `affected:n`, `report_id` | 1 |
| `cad_propose_entities` | `drawing_id`, `revision`, `batch_id`, `space:model/paper` | `proposal_id`, `affected:n`, `report_id` | 1 |

**Resources** gồm `cad-standard`, `blocks`, `dimstyles`, `layouts`. Bảng layer chứa tên, màu, nét, bề dày, trạng thái in. Batch đã kiểm kiểu dùng opcode cố định cho insert/update block, dim, hatch và layout, kèm ID đối tượng, hệ tọa độ, đơn vị, thông số và style. Áp dụng [ezdxf](https://ezdxf.readthedocs.io/en/stable/introduction.html) cho DXF độc lập. DWG thật dùng adapter native riêng.

**Prompt `prepare-cad(drawing_id,standard_id)`** — “Đối chiếu layer và hatch, lập bản so sánh cho bản sao DXF.” Chạy audit → kiểm đơn vị, block, biên kín và paper space → đề xuất → duyệt → xuất tệp mới → mở lại, so số đối tượng, extents và tham chiếu. Không đổi đuôi DWG thành DXF.

### 3.3 · Revit và BIM tham biến

| Tool | Input | Output | P |
|---|---|---|---|
| `revit_query` | `document_id`, `revision`, `filter_id` | `snapshot_id`, `count:n`, `report_id` | 2 |
| `revit_propose_elements` | `document_id`, `revision`, `batch_id` | `proposal_id`, `affected:n`, `conflicts:n`, `report_id` | 2 |
| `revit_propose_parameters` | `document_id`, `revision`, `family_map_id`, `bindings_id` | `proposal_id`, `affected:n`, `report_id` | 2 |
| `revit_propose_links` | `document_id`, `revision`, `links_id`, `control_points_id` | `proposal_id`, `max_error_mm:mm`, `report_id` | 1 |
| `revit_propose_export` | `document_id`, `revision`, `views_id`, `profile_id`, `format:ifc/dwg/pdf` | `proposal_id`, `files:n`, `report_id` | 2 |

**Resources** gồm `families`, `parameters`, `levels`, `grids`, `worksets`, `links` và `export-profiles`. Batch phân biệt create/update, loại, mã phần tử, Level, Workset, Grid, host, trục hoặc biên dạng, connector, thông số và đơn vị. Ví dụ sửa tham số cần GUID, kiểu lưu trữ, phạm vi instance/type, giá trị cũ và mới. Kiểm type dùng chung trước khi đếm tác động.

**Prompt `prepare-revit(document_id,scope_id)`** — “Đối chiếu 12 cửa với bảng thông số, trình số instance bị ảnh hưởng.” Truy vấn → kiểm GUID và scope → lập đề xuất → kế hoạch duyệt → ghi và đọc lại. Link và thay đổi tọa độ có kế hoạch riêng. Chỉ xuất IFC/DWG/PDF sau khi khóa view, thiết lập và đích xuất.

### 3.4 · Điều phối, QA/QC và bàn giao

| Tool | Input | Output | P |
|---|---|---|---|
| `ifc_index` | `model_id` | `index_id`, `schema:str`, `elements:n`, `report_id` | 1 |
| `ifc_validate_ids` | `model_id`, `ids_id` | `report_id`, `checked:n`, `failed:n`, `skipped:n`, `verdict:pass/fail/incomplete` | 1 |
| `ifc_propose_conversion` | `model_id`, `mapping_id`, `schema:IFC2X3/IFC4/IFC4X3_ADD2` | `proposal_id`, `losses:n`, `report_id` | 1 |
| `bim_check_classification` | `model_id`, `dictionary_id`, `system:OmniClass/Uniclass` | `missing:n`, `invalid:n`, `report_id` | 1 |
| `bim_detect_clashes` | `federation_id`, `set_a_id`, `set_b_id`, `kind:hard/clearance/soft`, `threshold_mm:mm`, `tolerance_mm:mm` | `pairs_id`, `hits:n`, `unresolved:n`, `report_id` | 1 |
| `bim_group_clashes` | `pairs_id`, `grouping:storey/system/storey_system`, `radius_mm:mm` | `groups_id`, `groups:n`, `report_id` | 1 |
| `navis_propose_test` | `document_id`, `revision`, `test_id` | `proposal_id`, `report_id` | 2 |
| `bcf_propose_topics` | `bcf_id:null`, `findings_id`, `action:create` | `proposal_id`, `topics:n`, `report_id` | 1 |
| `cde_check_delivery` | `manifest_id`, `bep_id`, `matrix_id` | `report_id`, `violations:n`, `unassigned:n` | 1 |
| `cde_reconcile_delivery` | `capture_id`, `intent_id`, `document_id`, `payload_id` hoặc null, `manifest_id`, `bep_id`, `matrix_id` | `review_id`, `report_id`, `status`, `receipt_id` hoặc null, `issues:n`, `sent:false`, `write_allowed:false` | 1 |
| `cde_propose_sync` | `connector_id`, `payload_id`, `remote_revision`, `action:sync_bcf/share/publish/archive` | `proposal_id`, `conflicts:n`, `report_id` | 1 |
| `bim_link_4d5d` | `model_id`, `schedule_id`, `boq_id`, `mapping_id` | `links_id`, `unmatched:n`, `ambiguous:n`, `report_id`, `complete`, `issues:n`, `delta_vnd:maybe` | 1 |
| `bim_handover` | `model_id`, `requirements_id`, `profile:cobie/fm` | `package_id:maybe`, `invalid:n`, `report_id` | 1 |

**Resources** gồm `bep`, `ids`, `classification`, `federation`, `clash-matrix`, `bcf`, `responsibility`, `loin`, `wbs`, `boq`, `handover`. Federation chứa ID và băm từng snapshot, transform, đơn vị, CRS và bộ quy tắc vùng bảo trì. `findings_id` có thể tham chiếu `report_id` hay `groups_id` đúng loại và phạm vi. Chọn `bcf_id=null` để tạo mới, cập nhật/đóng cần gói có thật.

**Prompt `coordinate-release(federation_id,ids_id)`** — “Kiểm yêu cầu giao nộp, gom xung đột ống với dầm theo tầng và lập gói BCF nháp.” Kiểm schema → IDS → kiểm phân loại → xác nhận tọa độ → hard/clearance/soft → phân nhóm → xem bằng chứng → kế hoạch tạo BCF. Quyết định `fail` nếu phát hiện vi phạm kể cả thiếu tập bắt buộc, `incomplete` nếu không có lỗi đã biết nhưng chưa kiểm đủ, `pass` nếu các điều kiện đều đạt. `failed` đếm cặp yêu cầu–đối tượng đã kiểm không đạt. Hiển thị phần bỏ qua cả khi đã có vi phạm. Đồng bộ CDE cần duyệt riêng.

Đối chiếu IFC2x3, IFC4, IFC4.3 theo mã release. Kiểm cả GUID và mất dữ liệu sau chuyển. Phân biệt WIP, Shared, Published và lịch sử Archived theo BEP. Gắn trách nhiệm LOD/LOIN với đối tượng, mốc và người nhận. Đối soát phân bổ WBS–BOQ trước xuất COBie/FM/Digital Twin. Xem [phụ lục có ma trận nghiệm thu](openbim.md).

### 3.5 · Tiến độ và rủi ro

| Tool | Input | Output | P |
|---|---|---|---|
| `schedule_import` | `source_id`, `format:csv/xlsx`, `mapping_id` | `schedule_id`, `activities:n`, `warnings:n`, `report_id` | 1 |
| `schedule_cpm` | `schedule_id`, `calendar_id`, `data_date:date` | `report_id`, `finish:time`, `critical_count:n`, `min_float_min:int` | 1 |
| `schedule_risk` | `schedule_id`, `risk_model_id`, `milestone_id`, `trials:trials`, `seed:seed` | `report_id`, `p50:time`, `p80:time`, `late_trials:n` | 1 |
| `schedule_optimize` | `schedule_id`, `constraints_id`, `objective:finish/cost/peak` | `scenario_id`, `report_id`, `feasible:bool` | 1 |

**Resources** gồm `calendar`, `baseline`, `progress`, `constraints` và `risk-model`. Bắt đầu với CSV/XLSX. Thêm adapter [MPXJ](https://www.mpxj.org/supported-formats/) cho MS Project XML/MPP và P6 XER/PMXML sau khi đối chiếu trên bộ lịch thật. Không ghi ngược MPP. Mốc chốt, múi giờ, ngoại lệ, lịch lag, ràng buộc, tiến độ vượt trình tự và phương pháp tính float phải được lưu cùng kết quả.

**Prompt `recover-milestone(schedule_id,data_date)`** — “Xác định nguyên nhân trễ và hai kịch bản giữ mốc bàn giao.” Gom ID duy nhất, kiểm chu trình và logic hở, tính sớm theo thứ tự tô pô, tính muộn theo thứ tự ngược trên lịch làm việc, lần theo quan hệ chi phối. Đầu tiên chỉ nhận FS không lag trên lịch chung. Từ chối quan hệ chưa hỗ trợ. Sau đó bổ sung SS/FF/SF, ngoại lệ và so kết quả với phần mềm nguồn. Mô phỏng có seed, tương quan và phân phối do dự án xác nhận. Báo P50, P80 và tỷ lệ trễ, giữ baseline.

[CSV mẫu](../templates/schedule.csv) lặp D để thể hiện hai quan hệ. Một ngày 480 phút, A–B–D mất 1.920 phút, C có dự trữ 480 phút.

### 3.6 · Bóc tách và BOQ

| Tool | Input | Output | P |
|---|---|---|---|
| `qto_extract` | `snapshot_id`, `measurement_id`, `scope_id` | `takeoff_id`, `measured:n`, `unresolved:n`, `report_id` | 1 |
| `qto_map_boq` | `takeoff_id`, `mapping_id` | `boq_id`, `items:n`, `unmapped:n`, `report_id` | 1 |
| `qto_diff` | `before_id`, `after_id`, `measurement_id`, `tolerance_id` | `delta_id`, `added:n`, `removed:n`, `changed:n`, `ambiguous:n`, `report_id` | 1 |

**Resources** gồm `measurement`, `mapping`, `boq`, `tolerances`. Xác định cơ sở đo và phép trừ trước. DXF dùng layer/block/đường kín có đơn vị, IFC ưu tiên Qto đã kiểm, Revit dùng snapshot đã quy đổi. Mỗi dòng lưu source, element, phép đo, đơn vị, hệ số, gross/net, quy tắc và revision. Không cộng cả cấu kiện cha và thành phần cho cùng phép đo.

**Prompt `explain-quantity-delta(before_id,after_id)`** — “Giải thích chênh khối lượng vách theo tầng và mã BOQ.” Ghép theo định danh ổn định, tách phần ghép mơ hồ, đo hai bên với cùng quy tắc. Kiểm `Qmới − Qcũ = thêm − bỏ + biến động của phần ghép` trong phạm vi đối soát được. Tách thay đổi quy tắc khỏi thay đổi hình học.

### 3.7 · Dự toán và chi phí

| Tool | Input | Output | P |
|---|---|---|---|
| `cost_estimate` | `boq_id`, `rates_id`, `norms_id`, `policy_id`, `currency:currency`, `as_of:date` | `estimate_id`, `total:maybeDec`, `currency:currency`, `unpriced:n`, `report_id` | 1 |
| `cost_sensitivity` | `estimate_id`, `material_id`, `delta_pct:pct` | `scenario_id`, `delta:dec`, `currency:currency`, `report_id` | 1 |
| `cost_report` | `estimate_id`, `format:csv`, `template_id` | `artifact_id`, `report_id` | 1 |

**Resources** gồm `rates`, `norms`, `region`, `tax-policy` và `investment-policy`. Gắn vùng, kỳ, VND, nguồn và điều kiện giao hàng. Khi tính từ định mức, đơn giá trực tiếp là tổng hao phí nhân giá nguồn lực. Khi có giá trọn gói không cộng trùng cấu phần. Cấu hình chi phí xây dựng, thiết bị, bồi thường, quản lý, tư vấn, khoản khác và dự phòng theo phạm vi đã kiểm chứng. Xác định cơ sở thuế và làm tròn riêng. Thiếu giá, trả `total:null` cùng các dòng chưa tính.

**Prompt `review-cost(boq_id,rates_id)`** — “Lập dự toán theo kỳ, đánh dấu thiếu giá và mô phỏng vật tư tăng 10%.” Tính bằng Decimal. Kiểm [BOQ](../templates/boq.csv) × [giá giả định](../templates/rates.csv) cho 20 m² × 300.000 = 6.000.000 VND trước khoản khác. Nếu phần vật tư chịu tác động là 2.000.000 VND thì riêng phần này tăng 200.000 VND. Không áp tỷ lệ cho toàn giá trị gói.

### 3.8 · Hồ sơ bản vẽ

| Tool | Input | Output | P |
|---|---|---|---|
| `docs_propose_sheets` | `document_id`, `revision`, `views_id`, `sheet_template_id`, `tag_rules_id` | `proposal_id`, `sheets:n`, `unplaced:n`, `report_id` | 2 |
| `docs_build_register` | `manifest_id`, `template_id` | `register_id`, `sheets:n`, `duplicates:n`, `report_id` | 1 |
| `docs_preflight` | `manifest_id`, `checklist_id` | `report_id`, `blockers:n`, `warnings:n`, `skipped:n` | 1 |
| `docs_propose_batch` | `document_id`, `revision`, `set_id`, `preflight_id`, `format:pdf/dwg/png`, `destination_id` | `proposal_id`, `files:n`, `report_id` | 1 |

**Resources** gồm `titleblocks`, `sheet-templates`, `tag-rules`, `views`, `issue-checklist`. Manifest lưu số tờ, lần sửa, khổ giấy, vùng khả dụng, tỷ lệ, khung nhìn, phạm vi annotation và mã người kiểm. Sắp viewport theo diện tích giảm dần, tránh vùng đóng dấu, kiểm chồng lấn ở tọa độ giấy. Ghi riêng view không đặt được, tag mồ côi, thiếu liên kết và mục chưa kiểm do thiếu hình học.

**Prompt `preflight-issue(manifest_id,checklist_id)`** — “Tạo danh mục, phát hiện tờ trùng số, sai revision và viewport vượt khung.” Tạo register → preflight → sửa bằng kế hoạch riêng → chạy lại → khóa hash sheet set → duyệt lô render/export → đối chiếu trang, khổ, revision và tệp. Dừng phát hành khi còn lỗi chặn hoặc mục bắt buộc chưa kiểm.

## 4. Tác vụ dài và dữ liệu lớn

**v0.2.0** đưa `ifc_index`, `ifc_validate_ids`, `bim_detect_clashes` và `qto_diff` vào [hàng đợi cục bộ](../servers/jobs.py) khi gọi qua MCP. Tối đa 16 việc chờ hoặc đang chạy trong kho dự án, một tiến trình con hoạt động mỗi Hub, giới hạn 300 giây mỗi lượt. Tác vụ có TTL 24 giờ. Các worker này chỉ đọc và không yêu cầu tương tác giữa chừng. CLI quản trị chạy trực tiếp đồng bộ. Giới hạn mỗi tệp là 32 MiB, mỗi báo cáo 20.000 dòng. Thiết kế cho dữ liệu hàng GB ở cuối phần này là mục tiêu mở rộng.

### Vòng đời và khả năng khôi phục

Tuân theo [Tasks 2026-07-28](https://github.com/modelcontextprotocol/ext-tasks/blob/main/specification/2026-07-28/tasks.md). Client khai `io.modelcontextprotocol/tasks` trong capabilities của từng yêu cầu. Hub công bố extension qua discovery và quyết định từng lần `tools/call` có tạo task không. Trả ngay `complete` cho phép tính ngắn. Với việc dài, ghi job và sự kiện xếp hàng trong cùng giao dịch trước khi trả `resultType:"task"`, `taskId` cùng trạng thái và thời gian ở dạng phẳng.

| Trạng thái | Quy tắc xử lý |
|---|---|
| `working` | Poll `tasks/get` theo `pollIntervalMs`, tăng khoảng cách khi dịch vụ quá tải. Đọc `statusMessage`, không giả định có thông báo tiến độ |
| `input_required` | Lưu câu hỏi và trạng thái. Host trả `inputResponses` cho các khóa trong `inputRequests` qua `tasks/update`. Xác thực lại đầu vào. Duyệt ghi luôn qua giao diện độc lập |
| `completed` | `tasks/get` trả `resultType:"complete"` và `result` chứa CallToolResult. `isError:true` cho lỗi nghiệp vụ khi thực thi tool. Vi phạm IDS là kết quả kiểm tra thành công có `verdict:fail` |
| `failed` | Lỗi JSON-RPC nằm ở `error`. Không đọc báo cáo tạm như báo cáo cuối |
| `cancelled` | Hủy hợp tác bằng `tasks/cancel`. Sau xác nhận vẫn poll đến trạng thái cuối, không giả định đã rollback. Có thể đã hoàn thành trước khi nhận yêu cầu hủy |

Không gọi `tasks/result`, `tasks/list` hay truyền cờ `task` kiểu cũ. Client mất kết nối sau khi nhận handle tiếp tục poll. Nếu mất phản hồi trước khi biết ID, yêu cầu mới dùng ID JSON-RPC mới. Thao tác ghi phải giữ khóa chống lặp. Chọn TTL ban đầu 24 giờ từ `createdAt`, hiển thị thời điểm hết hạn, giữ biên nhận và bằng chứng theo chính sách riêng. Mỗi lần truy cập đều kiểm chủ sở hữu và ACL. Không dùng task ID như mật khẩu.

**Host thiếu Tasks.** Với việc ngắn trả kết quả bình thường. Nếu công cụ yêu cầu Tasks mà host thiếu thì trả lỗi thiếu capability theo [ví dụ wire](mcp-wire.md). Đối với worker đọc trong danh sách cho phép, sinh cặp tool tương thích ngoài 50 hợp đồng trong catalog. `submit_<tool>` giữ inputSchema gốc và trả `{job_id}` theo schema đóng. `job_status` trả trạng thái và mã kết quả, `job_cancel` yêu cầu hủy. Khi trạng thái là `done`, gọi `result_<tool>` với `{result_id}`, kiểm quyền và loại kết quả, trả outputSchema gốc. Ví dụ `submit_ifc_validate_ids → job_status → result_ifc_validate_ids`. Không tạo dispatcher nhận tên lệnh hay code tự do. Việc ghi dài trên host thiếu Tasks phải qua đường thực thi đã được thử chống lặp và duyệt riêng, nếu chưa có thì chặn.

### Lưu trữ, phân lô và kiểm soát tải

- Bảng `job` lưu owner, project, input hashes, phiên bản thuật toán, trạng thái, số lần thử, hạn lease, checkpoint, ID kết quả, lịch sử chuyển trạng thái. Worker giành lease có số thế hệ, gia hạn định kỳ, tiến trình hết lease không được công bố kết quả. Chỉ retry có giới hạn với bước đọc xác định có thể lặp. Chia sẻ cache trong cùng phạm vi quyền và digest, không dùng chung giữa tenant.
- Local dùng một worker hình học mặc định. Server ước lượng RAM từ mẫu và metadata, dành trước ngân sách trước khi nhận việc, xếp hàng công bằng theo dự án. Khi hết RAM, tách phần hình học, chọn worker lớn hơn hoặc trả giới hạn rõ ràng. Không cắt tệp STEP theo dòng. Giữ bản nguồn và checkpoint hợp lệ.
- IFC/IDS hàng GB lập chỉ mục thuộc tính trước. Chỉ chia kiểm theo specification nếu giữ toàn bộ quan hệ và cardinality. Clash dùng BVH, vùng biên chồng đủ khoảng hở, khử cặp lặp và kiểm chi tiết. Model diff phân vùng theo định danh bền vững. Liên kết 4D/5D đối soát trọng số và tổng khối lượng trước khi gộp. Xuất bản vẽ chia theo tờ và host, kiểm checksum từng thành phẩm, chỉ công bố bộ đầy đủ hoặc nêu rõ tờ lỗi.
- Kho kết quả giữ JSONL/Parquet nén cho dữ liệu lớn, CSV/XLSX/BCF/PDF khi người dùng yêu cầu. `structuredContent` chỉ có số tổng, ID, cảnh báo và liên kết. Bản text ngắn cho host không đọc dữ liệu có cấu trúc. File lớn tải qua kênh được kiểm quyền, tránh base64 trong phiên AI.
- Phân trang MCP dùng `cursor` và `nextCursor`. Tool `read_report` có contract riêng `cursor:null` ở trang đầu và `next_cursor:null` khi hết. Mặc định yêu cầu 20, tối đa 100, mục tiêu payload 32 KiB. Trang có thể ngắn hơn nếu đạt trần byte. Cố định snapshot và thứ tự theo mức độ, mã rule, subject, ID dòng. Cursor mờ gắn owner, bộ lọc, revision, vị trí, hạn và xác thực toàn vẹn. Từ chối cursor khác dự án hay hết hạn. Tách tổng số phát hiện khỏi tổng số dòng đang hiển thị.
- Chỉ tiêu đo thử trên máy 8 vCPU, 32 GiB RAM, SSD với dữ liệu tổng hợp 10 MB, 100 MB và 1 GB. Mục tiêu p95 nhận handle dưới 2 giây sau đăng ký file, trang đầu có sẵn dưới 500 ms, không lặp/thiếu dòng qua phân trang. Đo riêng thời gian tính, bộ nhớ cao nhất, độ phủ và độ trễ hủy tại checkpoint. Chưa có kết quả benchmark.

## 5. Đóng góp, kiểm thử và quản trị

[Hướng dẫn đóng góp](../CONTRIBUTING.md) quy định cách tạo gói, kiểm trước PR và phiên bản. [Chính sách bảo mật](../SECURITY.md) mô tả báo lỗi riêng và ranh giới quyền. Dự án dùng [MIT](../LICENSE) cho mã và hướng dẫn gốc. SDK thương mại, tiêu chuẩn, thư viện, font, mẫu hợp đồng và dữ liệu phải kiểm quyền phân phối riêng.

| Cửa kiểm tra | Bằng chứng cần có |
|---|---|
| PR công khai | Parse frontmatter, kiểm schema đầu vào/đầu ra, giới hạn đường dẫn, digest, prompt duy nhất, fixture dương/âm, liên kết tài liệu và kiểm sổ CSV. Không cấp secret hoặc runner nội bộ |
| Chuyên môn | Một người làm nghề và người nhận hồ sơ xác minh đầu vào, phép tính, ngoại lệ, ca sai phiên bản và quyền bàn giao. Lưu ca giả lập có kết quả tham chiếu |
| Worker và mock | IFC/IDS đúng/sai, đơn vị m↔mm, GUID trùng, BCF đọc lại, DXF hỏng, XLSX chứa liên kết ngoài, CPM có vòng, BOQ trùng, giá thiếu. Giả lập CAD bận, sai host, từ chối duyệt, mất kết nối sau ghi và hủy giữa lô |
| Protocol | Đối chiếu schema đã ghim, sau đó chạy client độc lập qua stdio/HTTP. Kiểm thiếu extension, header lệch, scope bị thu hồi, TTL, replay, lỗi tool và phân trang. Tách xác nhận cấu trúc khỏi tương thích thực thi |
| Native và phát hành | Chỉ chạy mã đã duyệt trên Windows có giấy phép và dự án thử. Kiểm undo, xung đột revision, hiệu năng UI. Lập SBOM, ký gói, ghi checksum và hướng dẫn quay về bản trước |

Đánh giá chọn tool trên từng host và model bằng cùng bộ câu hỏi tự nhiên tiếng Việt/Anh, lẫn câu phủ định, thiếu dữ liệu và câu chỉ yêu cầu giải thích. Ví dụ “tìm cửa không có thông số” khác “kiểm vùng mở cửa”. Đo chọn đúng nhóm, đúng tham số, hỏi lại đúng chỗ, không gọi khi không cần. Mục tiêu pilot tối thiểu 20 ca mỗi nhóm, đúng ý định từ 90%, không có thao tác vượt quyền. Báo mẫu số và số lần chạy. Chưa có số liệu thực nghiệm cho năm họ model.

Dùng SemVer riêng cho skill, tool contract và adapter. Cố định protocol bằng ngày. Thay đổi đơn vị, định nghĩa đại lượng, thêm trường bắt buộc, đổi quyền hoặc phá cấu trúc kết quả phải có migration và phiên bản tương thích riêng. Không âm thầm thay công thức của báo cáo đã phát hành. Xử lý thay đổi lớn bằng đề xuất thiết kế, thử migration, thời gian ngừng hỗ trợ được công bố và biên bản quyết định của maintainer.

## 6. Lộ trình MVP ba giai đoạn

Giả định một kỹ sư nền tảng, một kỹ sư dữ liệu/BIM, một kỹ sư .NET từ Phase 2 và chuyên gia nghiệp vụ tham gia theo đợt. Các tuần dưới đây là ước lượng để chia backlog. Ưu tiên bằng chứng nghiệm thu hơn ngày phát hành.

### Phase 1 · Tệp mở và nhận việc, tuần 1–8

**Đối chiếu v0.2.0.** [Client Python](../tests/test_hub.py) và [client Node.js](../examples/client.mjs) làm việc với Hub qua stdio. Đã có [ca kiểm mô hình và bản vẽ](../tests/test_openbim.py), [bảng tính](../tests/test_tables.py), [đề xuất thay đổi](../tests/test_extras.py) và [điều khiển quyền](../tests/test_controls.py). Việc đọc lại BCF bằng thư viện độc lập đã có kiểm thử. Nghiệm thu trong ứng dụng đồ họa, đo tải lớn, kiểm tra môi trường triển khai thực và đánh giá với người mới tại dự án vẫn cần thực hiện.

| Mốc | Đầu việc có thể mở thành issue | Người chịu trách nhiệm và điều kiện kết thúc |
|---|---|---|
| 1–2 | P1-01 Hub stdio, phân quyền read_only, registry tài liệu. P1-02 đóng gói skill, Resources, Prompts và công cụ mock | Nền tảng. Hai client độc lập khám phá, đọc gói, tra CSV, nhận lỗi quyền đúng. Người đóng góp thêm gói bằng một PR thư mục |
| 3–4 | P1-03 IFC4 → IDS → trang lỗi → BCF mới có duyệt. P1-04 mở rộng fixture IFC2x3 và IFC4.3, kiểm schema và classification | BIM. Chạy [mẫu 12 tường](../examples/openbim/README.md) đúng hai lỗi, mở lại BCF trong viewer thứ hai, giữ nguồn nguyên vẹn |
| 5–6 | P1-05 DXF audit và sửa trên bản sao. P1-06 CSV/XLSX → CPM cơ bản, BOQ, dự toán cơ sở, danh mục bản vẽ. P1-07 lập mock cho native | Dữ liệu. Đối soát được số mẫu, phát hiện lịch không hỗ trợ, giá thiếu, mã trùng, phân biệt tệp và thao tác live |
| 7–8 | P1-08 Tasks, hủy, retry, clash nhỏ và diff, gói chạy offline. P1-09 thử nhận việc với QA/QC, QS, BIM Coordinator và đội trưởng | Nền tảng và chuyên gia. Cài trên máy sạch không Autodesk. Người mới từ hồ sơ giả đến bản nháp và chuyển ca, chỉ ra nguồn sai khi đổi revision |

**Giới hạn MVP.** Chỉ công bố định dạng và thao tác qua kiểm thử. Các nhánh chuyên sâu như chuyển IFC có mất mát, đầy đủ quan hệ P6, tối ưu kết cấu và điều phối quy mô lớn tiếp tục sau bản đầu. Không để thư viện thương mại chặn đường dùng tệp mở.

### Phase 2 · Native có kiểm soát, tuần 9–16

**Đối chiếu v0.3.0.** Đã có [đường truyền Windows](../servers/native_pipe.py), [mã add-in dùng chung](../native/Shared/Bridge.cs), [kiểm thử quyền và chống phát lại](../tests/test_native.py) và [kiểm thử stdio qua pipe](../tests/test_native_windows.py) trên tiến trình mô phỏng. Cần nghiệm thu trong từng ứng dụng thật. Các mục tiêu còn lại gồm mở rộng phần tử và bản vẽ, điều chỉnh liên kết, xuất theo lô và phục hồi có kiểm soát.

1. P2-01 ghép nối, IPC, cô lập tài liệu, hàng đợi, UI duyệt, biên nhận và mock lỗi. P2-02 bật Revit query trước, tiếp đến một tham số instance, một loại phần tử và xuất có kiểm. Mở rộng walls/columns/beams/floors/MEP theo bộ thử.
2. P2-03 AutoCAD layer, block, dim, hatch, layout, kiểm DXF và DWG. P2-04 Navisworks Manage đọc kết quả, chạy lại test chỉ sau phê duyệt và đối chiếu BCF. P2-05 sheet, viewport, tag và preflight. P2-06 thêm adapter đọc P6/MS Project và so lịch.
3. Điều kiện ra là thử trên máy có quyền dùng từng host, có bảng hỗ trợ theo build, chặn tài liệu cũ, xử lý mất kết nối sau commit, hoàn tác có kiểm và không cho mock tác động live. Thử bài nhận việc trên bản sao mô hình, giữ vai trò học việc chỉ đọc.

### Phase 3 · CDE, 4D/5D và vận hành, tuần 17–26

1. P3-01 tích hợp một CDE sandbox. Bắt đầu bằng đọc, rồi BCF API, quy trình Shared/Published và lưu vết. Đầu ra có xác nhận từ xa và xử lý xung đột.
2. P3-02 liên kết WBS–BOQ, dự báo chi phí, so lịch và rủi ro có seed. P3-03 COBie/FM/Digital Twin và nhập thử vào hệ vận hành. P3-04 mở rộng gói quy tắc đã thẩm định và thử các biến thể theo chủ đầu tư, tư vấn, tổng thầu, thầu phụ.
3. Điều kiện ra là chạy trọn chu kỳ thay đổi thiết kế → clash → BCF → cập nhật tiến độ và chi phí → phát hành có duyệt → bàn giao tài sản. Đối soát tổng lượng, tiền, khóa tài sản, không gửi trùng. Người quản lý xác nhận riêng từng quy trình và vị trí đã thử. Chưa đạt thì giữ ở mức thử nghiệm.

**Ưu tiên sau v0.3.0** là kiểm tra tại máy triển khai trên bản sao dự án, gồm chọn sai phiên, đổi view, hủy duyệt và mất phản hồi sau khi ghi. Lặp lại ca IFC/IDS và buổi nhận việc với người hướng dẫn để đảm bảo đường dùng tệp mở vẫn hoạt động độc lập.

<!-- WORKBENCH-SPECS -->
## Kiểm tra nghiệp vụ trên bản trích

[Chạy thử và mở báo cáo](workbench.md). Tệp JSON giữ nguồn và dữ liệu chuyển bước. Cột kết quả chỉ liệt kê mã để mở lại.

| Lệnh | Đối số | Kết quả chính | Phạm vi |
|---|---|---|---|
| `bim_rule_pack_review` | `rules_id`, `scope_id`, `current_report_ids`, `previous_report_ids`, `library_version` | `result_id`, `report_id`, `csv_id`, `workbook_id` | Kiểm bộ quy tắc BIM |
| `bim_requirements_trace` | `requirements_id`, `scope_id`, `evidence_id` | `result_id`, `report_id`, `csv_id`, `workbook_id` | Truy căn cứ đáp ứng yêu cầu BIM |
| `shopdrawing_package_review` | `scope`, `discipline`, `drawing_register_id`, `references_id`, `details_id`, `issue_log_id`, `evidence_ids`, `previous_register_id`, `as_of` | `result_id`, `report_id`, `csv_id`, `workbook_id` | Kiểm bộ bản vẽ thi công |
| `csi_tables_import` | `product`, `version`, `source_id`, `mapping_id`, `units_id`, `analysis_revision`, `scope_id` | `result_id`, `report_id`, `csv_id`, `workbook_id`, `analysis_export_id` | Đọc bảng xuất CSI |
| `csi_model_audit` | `analysis_export_id`, `drawing_register_id`, `member_map_id`, `design_basis_id` | `result_id`, `report_id`, `csv_id`, `workbook_id` | Đối chiếu mô hình tính và bản vẽ |
| `csi_results_compare` | `before_id`, `after_id`, `member_map_id`, `comparison_id` | `result_id`, `report_id`, `csv_id`, `workbook_id` | So hai lần phân tích |
| `structural_revision_reconcile` | `analysis_export_id`, `receiving_table_id`, `member_map_id`, `comparison_id` | `result_id`, `report_id`, `csv_id`, `workbook_id` | Đối chiếu phản lực chuyển xuống móng |
| `project_schedule_import` | `source_id` | `result_id`, `report_id`, `csv_id`, `workbook_id`, `schedule_id` | Nhập bản xuất MS Project |
| `project_controls_reconcile_periods` | `source_id` | `result_id`, `report_id`, `csv_id`, `workbook_id` | Chốt hai tuần liên tiếp từ MS Project và Excel |
| `mep_airflow_reconcile` | `source_id` | `result_id`, `report_id`, `csv_id`, `workbook_id` | Đối chiếu phiếu đo cân bằng gió với thiết kế |
| `shopdrawing_print_check` | `source_id` | `result_id`, `report_id`, `csv_id`, `workbook_id` | Kiểm bản in thử theo từng tờ và khung nhìn |
| `qa_test_trace` | `source_id` | `result_id`, `report_id`, `csv_id`, `workbook_id` | Truy mẫu thử đến các biên bản cần kiểm lại |
| `hse_roster_reconcile` | `source_id` | `result_id`, `report_id`, `csv_id`, `workbook_id` | Đối chiếu người dự phổ biến đầu ca và người có mặt |
| `contract_event_trace` | `source_id` | `result_id`, `report_id`, `csv_id`, `workbook_id` | Truy sự kiện, thông báo và phản hồi hợp đồng |
| `material_invoice_reconcile` | `source_id` | `result_id`, `report_id`, `csv_id`, `workbook_id` | Đối chiếu hóa đơn gộp với đơn mua và phiếu nhập |
| `geo_water_level_review` | `source_id` | `result_id`, `report_id`, `csv_id`, `workbook_id` | Đối chiếu chuỗi quan trắc nước theo hố |
| `design_door_reconcile` | `source_id` | `result_id`, `report_id`, `csv_id`, `workbook_id` | Đồng bộ cửa giữa mặt bằng, mặt đứng và bảng thống kê |
| `progress_quantity_track` | `schedule_id`, `boq_links_id`, `plan_by_day_id`, `daily_id`, `accepted_id` | `result_id`, `report_id`, `csv_id`, `workbook_id`, `progress_id` | Theo dõi khối lượng theo kỳ |
| `labor_capacity_review` | `schedule_id`, `progress_id`, `resources_id`, `assignments_id` | `result_id`, `report_id`, `csv_id`, `workbook_id`, `labor_id` | Kiểm nhân lực và năng suất |
| `schedule_update_review` | `schedule_id`, `progress_id`, `labor_id`, `options_id` | `result_id`, `report_id`, `csv_id`, `workbook_id`, `forecast_id` | So phương án bù tiến độ |
| `project_controls_report` | `schedule_id`, `progress_id`, `labor_id`, `forecast_id` | `result_id`, `report_id`, `csv_id`, `workbook_id` | Lập báo cáo điều hành tuần |
| `standard_lookup` | `catalog_id`, `query`, `discipline`, `jurisdiction`, `edition`, `as_of` | `result_id`, `report_id`, `csv_id`, `workbook_id`, `lookup_id` | Tra danh mục tiêu chuẩn |
| `standard_clause_trace` | `candidate_id`, `scope`, `project_rules_id`, `licensed_asset_id`, `as_of` | `result_id`, `report_id`, `csv_id`, `workbook_id` | Truy vị trí điều khoản |
| `site_output_reconcile` | `source_id` | `result_id`, `report_id`, `csv_id`, `workbook_id` | Đối chiếu sản lượng trong ca |
| `site_transfer_reconcile` | `source_id` | `result_id`, `report_id`, `csv_id`, `workbook_id` | Chốt dụng cụ cuối ca |
| `site_evidence_review` | `source_id` | `result_id`, `report_id`, `csv_id`, `workbook_id` | Lập sổ hẹn kiểm tra lại |
| `equipment_shift_review` | `source_id` | `result_id`, `report_id`, `csv_id`, `workbook_id` | Kiểm nhật trình ca máy |
| `weld_history_review` | `source_id` | `result_id`, `report_id`, `csv_id`, `workbook_id` | Truy hồ sơ mối hàn |
| `stock_movement_review` | `source_id` | `result_id`, `report_id`, `csv_id`, `workbook_id` | Đối chiếu thẻ kho và tồn khả dụng |
| `tender_addendum_review` | `source_id` | `result_id`, `report_id`, `csv_id`, `workbook_id` | So phụ lục hồ sơ mời thầu |
| `procurement_delivery_review` | `source_id` | `result_id`, `report_id`, `csv_id`, `workbook_id` | Xác định lượng cần mua và so báo giá |
| `qs_period_review` | `source_id` | `result_id`, `report_id`, `csv_id`, `workbook_id` | Chốt khối lượng trong kỳ |
| `contract_period_review` | `source_id` | `result_id`, `report_id`, `csv_id`, `workbook_id` | Đối chiếu đề nghị thanh toán |
| `site_advance_review` | `source_id` | `result_id`, `report_id`, `csv_id`, `workbook_id` | Chốt tạm ứng công trường |
| `site_shift_review` | `source_id` | `result_id`, `report_id`, `csv_id`, `workbook_id` | Chuẩn bị giao ban đầu ca |
| `rfi_revision_review` | `source_id` | `result_id`, `report_id`, `csv_id`, `workbook_id` | Theo dõi RFI và hồ sơ trình duyệt |
| `project_forecast_review` | `source_id` | `result_id`, `report_id`, `csv_id`, `workbook_id` | Dự báo chi phí hoàn thành |
| `survey_point_compare` | `observed_id`, `control_id`, `transform_id`, `tolerance_id`, `mode` | `result_id`, `report_id`, `csv_id`, `workbook_id` | Đối chiếu mốc và nền khảo sát |
| `geo_sample_trace` | `boreholes_id`, `samples_id`, `lab_reports_id`, `usage_id` | `result_id`, `report_id`, `csv_id`, `workbook_id` | Truy mẫu địa chất và kết quả thí nghiệm |
| `design_room_reconcile` | `brief_id`, `plans_id`, `room_schedule_id`, `changes_id` | `result_id`, `report_id`, `csv_id`, `workbook_id` | So mặt bằng và bảng diện tích |
| `design_finish_reconcile` | `finishes_id`, `drawings_id`, `approvals_id`, `measurements_id` | `result_id`, `report_id`, `csv_id`, `workbook_id` | Đối chiếu vật liệu hoàn thiện |
| `landscape_interface_review` | `survey_id`, `grading_id`, `details_id`, `tolerance_id` | `result_id`, `report_id`, `csv_id`, `workbook_id` | Rà vị trí cây và hạ tầng |
| `mep_connection_reconcile` | `schematic_id`, `schedule_id`, `model_extract_id`, `unit_rules_id` | `result_id`, `report_id`, `csv_id`, `workbook_id` | Đối chiếu đầu nối thiết bị cơ điện |
| `revit_change_reconcile` | `ticket_id`, `before_id`, `after_id`, `scope_id` | `result_id`, `report_id`, `csv_id`, `workbook_id` | So thay đổi mô hình trước và sau |
| `bim_federation_preflight` | `manifest_id`, `control_id`, `clash_matrix_id`, `previous_scope_id` | `result_id`, `report_id`, `csv_id`, `workbook_id` | Kiểm nguồn trước khi phối hợp mô hình |
| `cde_check_delivery` | `manifest_id`, `bep_id`, `matrix_id`, `expected_id`, `review_evidence_id` | `result_id`, `report_id`, `csv_id`, `workbook_id` | Kiểm đủ gói giao nộp theo kế hoạch |
| `permit_dossier_review` | `source_id` | `result_id`, `report_id`, `csv_id`, `workbook_id` | Rà hồ sơ giấy phép và yêu cầu bổ sung |
| `fm_workorder_review` | `source_id` | `result_id`, `report_id`, `csv_id`, `workbook_id` | Chốt phiếu bảo trì và công việc chuyển ca |
