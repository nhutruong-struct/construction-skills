# Đóng góp cho Construction Skills

## Chạy bộ kiểm thử

Dùng Python 3.13 và Node.js 24 để chạy cả hai client MCP. Tại thư mục gốc, tạo môi trường riêng bằng `python -m venv .venv`. Kích hoạt trên Windows bằng `.\.venv\Scripts\Activate.ps1`, trên Linux/macOS bằng `source .venv/bin/activate`.

```shell
python -m pip install --only-binary=:all: --no-binary=odfpy -r requirements-phase1.txt
python -m pip check
python -m servers.catalog
python -m servers.guide
python examples/openbim/check.py -v
python -m unittest discover -s tests -v
node examples/client.mjs python
```

Lệnh `servers.catalog` kiểm từng gói và in danh mục. `servers.guide` tạo lại [trang nhận việc](index.html) từ các gói, nên cần chạy lại sau khi sửa nội dung. [Client Python](tests/test_hub.py) và [client Node.js](examples/client.mjs) chạy Hub thật qua stdio trên kho SQLite tạm. Các bài thử [OpenBIM và DXF](tests/test_openbim.py) dùng thư viện native. `odfpy` là phụ thuộc có [bản phân phối mã nguồn](https://pypi.org/project/odfpy/1.4.1/).

[CI](.github/workflows/contracts.yml) tải ba schema vào `.venv/` và chạy `python -m tests.check_protocol .venv` trước bộ kiểm thử. Để lặp lại tại máy, dùng đúng URL trong [khóa schema](schemas/protocol.lock.json), lưu lần lượt là `mcp-core.json`, `mcp-skills.json` và `mcp-tasks.json` theo tên khóa. Trình kiểm xác minh SHA-256, ví dụ giao thức và kết quả danh sách. Khi có ba tệp này, `tests.test_hub` còn kiểm câu trả lời thực tế. Nếu hash khác, xác định thay đổi upstream và đánh giá tương thích trước khi cập nhật khóa. Trên PR chỉ dùng dữ liệu tổng hợp được phép chia sẻ.

## Kiểm thử cầu nối Phase 2

[Ca kiểm thử Python](tests/test_native.py) chạy trên kho SQLite tạm, thay riêng tầng truyền tin bằng phản hồi giả để thử ba host, xác nhận, đổi tài liệu và mất kết nối. Chạy riêng bằng `python -m unittest tests.test_native -v`.

Để lặp lại kiểm thử Windows của CI, dùng Windows x64 có .NET SDK 8 trở lên, .NET 8 Desktop Runtime và .NET Framework 4.8 Developer Pack.

```shell
python native/Smoke/check.py
python -m unittest tests.test_native_windows -v
```

[Bộ thử C#](native/Smoke/check.py) và [client stdio](tests/test_native_windows.py) dùng named pipe thật với tiến trình thử giữ dữ liệu trong bộ nhớ. Các phép thử này không mở Autodesk. Khi thay mã lệnh C#, cần đối chiếu thủ công trên bản sao tổng hợp có thể khôi phục trong từng ứng dụng theo [hướng dẫn Phase 2](docs/phase2.md). Ghi rõ phiên bản API, tình trạng nạp add-in, cách hủy, cách đối soát sau khi mất kết nối và những bước chưa thử.

Đồng bộ [schema công cụ](schemas/tools.json), [danh sách tham số](servers/native_schema.py), [bộ điều phối](servers/native.py), mã C# và ví dụ skill. Mỗi thao tác cần từ chối trường lạ, sai host và sai phiên bản tài liệu. Không đóng gói thư viện Autodesk, kho dữ liệu hay thông tin người dùng. Đừng dùng kết quả biên dịch hoặc kiểm thử mô phỏng làm bằng chứng đã chạy trên mô hình thật.

## Thêm một workflow bằng một thư mục

1. Chép [gói mẫu](skills/ifc-ids-check/) vào `skills/<tên-mới>/`. Với vị trí nghề nghiệp, dùng mẫu [QS](skills/vn-quantity-surveyor/), đổi cả `role_id` và bài thực hành. Thư mục nghề tiếng Việt đặt tên `vn-…` và có `references/first-week.md` để danh mục nhận diện. Chỉ thêm một thư mục là đủ để khám phá gói. Tên đầy đủ ở tiêu đề và mã thư mục được nhận diện tự động. Để nhận thêm các cách gọi tắt, bổ sung tên gọi và dấu hiệu công việc vào [từ điển nghề](schemas/roles.json), kèm ca phân biệt trong [kiểm thử định tuyến](tests/test_routing.py).
2. Sửa `SKILL.md`, giữ frontmatter gồm name, description, license MIT và metadata chuỗi chứa version, domain. Với nghề có thêm role-group và locale. Mô tả tình huống sử dụng, quy trình, giới hạn, tiêu chí đầu ra, người nhận, ca thử có đáp án. Tránh từ khóa khiến nhầm với vai trò gần nhất.
3. Điền `skill.json` theo [schema](schemas/skill.schema.json). Đặt tên prompt duy nhất. Tên biến trong mẫu phải trùng arguments. Chỉ tham chiếu tool đã có trong [catalog](schemas/tools.json). Khai báo mức tác động cao nhất theo thứ tự kiểm tĩnh `read → preview → plan → control → commit`. Đây là kiểm tra metadata. Runtime kiểm từng quyền độc lập.
4. Thêm `examples/case.json` với ba khóa `tool`, `input`, `output`. Các gói nghề kèm `templates/ledger.csv` có đúng năm cột điều khiển đầu tiên như [hướng dẫn](docs/vi-roles.md). Bộ thử chung mô phỏng ba dòng cho sổ nghề. Nếu muốn thay đổi kịch bản, giữ ví dụ mặc định và bổ sung ca riêng ở tệp khác.
5. Mỗi gói chỉ gồm tệp văn bản UTF-8 .md, .csv, .json, tên tệp ASCII an toàn, không liên kết hệ thống, tối đa 512 tệp và 16 MiB. Mọi tệp đều được liệt kê trong manifest tài nguyên. Quy ước này là giới hạn của repository.
6. Thử một yêu cầu điển hình bằng dữ liệu tổng hợp, một ca thiếu dữ liệu, một ca giao nhầm vai trò và một ca yêu cầu vượt quyền. Dựng lại trang và chạy bộ kiểm thử. Trong PR mô tả phạm vi, đầu vào, đầu ra mong đợi, nguồn dữ liệu và cách lặp lại. Hướng dẫn cần đọc được khi tải riêng thư mục.

## Khi cần thêm tool hoặc adapter

Tạo đề xuất nếu bổ sung quyền, định dạng thực thi, thư viện native hoặc thay đổi dữ liệu. Ghi rõ người dùng, nguồn, đơn vị, sai số, giới hạn kích thước, schema, mẫu dương và âm, quyền tối thiểu, hành vi mất kết nối, cách hủy và hoàn tác. Tách thay đổi thực thi khỏi PR nội dung skill. Cập nhật bảng trong [blueprint](docs/MASTER-BLUEPRINT.md) và thêm kiểm thử. Không đăng ký tool vào endpoint live khi chưa có triển khai đạt yêu cầu.

- Người làm nghề kiểm ý nghĩa, đơn vị, trường hợp thiếu dữ liệu và hồ sơ bàn giao. Maintainer kiểm kỹ thuật, phụ thuộc và khả năng tái lập.
- Với tool có thể ghi hoặc đưa dữ liệu ra ngoài, cần một reviewer bảo mật và một reviewer chuyên môn độc lập với tác giả. Áp dụng [checklist](SECURITY.md) trước merge.
- PR thay đổi định nghĩa nghiệp vụ cần ghi sự khác biệt và cách đối chiếu kết quả cũ. Người có xung đột lợi ích chuyển quyền duyệt cho người khác.
- Khi mở GitHub, cấu hình branch protection và CODEOWNERS theo tài khoản maintainer thực tế. Không đặt tên đội chưa tồn tại.

## Phiên bản và phát hành

Theo [SemVer](https://semver.org/). Patch sửa diễn đạt hoặc lỗi giữ nguyên contract. Minor thêm tính năng tương thích. Major thay đổi phá vỡ như đơn vị, trường bắt buộc hay ý nghĩa đầu ra. Khi còn 0.x, dùng minor cho thay đổi phá vỡ và công bố migration. Trước khi ngừng hỗ trợ phiên bản ổn định, giữ adapter cũ ít nhất một chu kỳ phát hành theo lịch đã công bố.

Mỗi bản phát hành dự kiến có changelog, bảng tương thích, khóa schema, SBOM, checksum, chữ ký, kết quả kiểm thử, hướng dẫn nâng và hạ phiên bản. Không tự phát hành từ PR. Công bố theo từng capability đã thử và ghi rõ host hoặc định dạng chưa thử.

## Đổi danh mục nghề và tổ thợ

Đối chiếu danh mục hiện hành với các mã R01–R36 trong sổ nghề. Giữ nguyên mã bảng dữ liệu cũ khi đổi người phụ trách. Kiểm thẻ đã lưu và mẫu CSV trước khi chuyển một nghề thành phụ lục. [Luật chọn nghề](docs/work-router.md) và ví dụ đúng, sai cần được kiểm cùng các tệp của nghề.

Chạy lần lượt `python -B -m examples.acceptance.coverage --refresh`, `python -B -m examples.acceptance.shifts --build`, `python -B -m examples.workbench.assurance --refresh` và `python -B -m servers.guide`. Đối chiếu ZIP, trang và kết quả CLI trước khi đóng gói. Chỉ làm mới hồ sơ giả định khi đã giải thích được sai khác.

## Phiên bản và đăng ký lệnh

Phiên bản phát hành dùng chung cho mọi skill. Đổi `VERSION` trong [nguồn phiên bản](servers/version.py) rồi chạy `python -B -m servers.version` trong môi trường đủ thư viện. Lệnh đồng bộ các tiêu đề hiện hành trong README, bàn giao, lộ trình và tài liệu, metadata từng skill, tái tạo kết quả đối chứng và dựng trang. Mốc kiểm trước đây trong nhật ký giữ nguyên. Khi chỉ chỉnh nội dung, dùng `python -B -m servers.guide`.

Khai lệnh đọc mới trong [schema](schemas/tools.json) và ánh xạ tên đến hàm nhận `ctx, name, args` trong đúng [nhóm nghiệp vụ](servers/operations/). Các nhóm có thể cung cấp đặc tả sinh từ mã qua `definitions()`. Giữ nguyên kiểm quyền theo chế độ của Hub, thêm bài kiểm và khai tệp mới trong [danh mục phát hành](servers/release-files.txt). Sửa cụm từ và thứ tự ưu tiên ở [luật định tuyến](schemas/route-rules.json). Luật chỉ chọn hướng dẫn, không tự gọi công cụ.

## Kiểm giao diện và lỗi tĩnh

Tại gốc repo, kích hoạt môi trường Python đủ thư viện. Dùng Node.js 24. Để chạy như CI trên Linux, đặt `CS_BROWSER=chromium` trong môi trường. Mặc định trên máy cá nhân dùng Chrome đã cài. Các bài mở trang cục bộ với hồ sơ trình duyệt tách biệt. Có thể đặt biến `PYTHON` trỏ đến tệp thực thi của môi trường dự án.

```shell
python -m pip install ruff==0.14.10
ruff check servers publish tests examples native
python -B -m servers.guide
npm ci --ignore-scripts
npx --no-install playwright install chromium
npm run test:pages
```

Bộ chạy tự tìm toàn bộ tệp `tests/*.cjs`. Job ngoại tuyến dùng `unittest discover` với thư viện nền. Job OpenBIM kiểm lại với đầy đủ thư viện. Ba schema MCP trong [tệp khóa](schemas/protocol.lock.json) ghim theo commit và được kiểm SHA-256 trước khi sử dụng.
