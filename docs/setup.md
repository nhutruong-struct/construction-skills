# Cài đặt và kiểm tra ngoại tuyến

Nếu chỉ cần học nghề và tải mẫu, mở `index.html` trong trình duyệt. Không cần Python, máy chủ mạng hoặc plugin. Giữ tệp thẻ tiếp tục ở nơi riêng vì có thể chứa nội dung đã nhập. Xem [kết quả và phạm vi](acceptance.md).

## Chuẩn bị mã nguồn

Kiểm tên phiên bản và từng dấu băm SHA-256 trước khi giải nén. Lấy bảng băm qua kênh tin cậy. Bảng băm cùng thư mục chỉ giúp phát hiện sai khác. Từ thư mục phát hành trong PowerShell, kiểm từng dòng và dừng nếu không khớp.

```powershell
Get-Content -LiteralPath .\SHA256SUMS.txt | ForEach-Object {
    if ($_ -notmatch '^([0-9a-f]{64})  ([A-Za-z0-9_.-]+)$') { throw 'Dòng SHA không hợp lệ' }
    $expected = $Matches[1]
    $name = $Matches[2]
    if ((Get-FileHash -LiteralPath $name -Algorithm SHA256).Hash -ne $expected) { throw $name }
}
```

Giải nén ZIP nguồn vào thư mục riêng. Vào thư mục `construction-skills` có README.md. Windows dùng Python 3.13 x64 và PowerShell. Các ví dụ sau dùng môi trường mới. Nếu đã có môi trường của repo, chỉ cần đặt `$py` đúng đường dẫn. Không dùng thư mục có hồ sơ thật làm thư mục thử.

## Cài bằng bộ wheel đã chuẩn bị

Gói nguồn không kèm bộ cài thư viện. Trỏ `$wheels` tới thư mục chứa các gói Python đã kiểm tra, được phép sử dụng và phù hợp nền tảng. [Danh sách 39 wheel máy thử](../examples/acceptance/wheels-win-py313.json) cung cấp tên tệp và SHA-256 đã quan sát. Dùng danh sách này để kiểm đúng bộ mẫu trên Windows x64, Python 3.13. Kiểm [bằng chứng giấy phép](dependencies.md) riêng.

```powershell
$wheels = (Resolve-Path -LiteralPath ..\wheels).Path
py -3.13 -m venv .venv
$py = ".\.venv\Scripts\python.exe"
$env:PYTHONUTF8 = "1"
& $py -m pip install --no-index --find-links "$wheels" --only-binary=:all: -r requirements-dev.txt
& $py -m pip check
& $py -B -m unittest tests.test_roles tests.test_page tests.test_contracts
& $py -m pip install --no-index --find-links "$wheels" --only-binary=:all: -r requirements-phase1.txt
& $py -m pip check
& $py -B -m servers.dependency_audit
```

Nhóm dev gồm sáu gói, đủ để dựng trang từ mẫu đóng gói sẵn và chạy phần cốt lõi của Hub. Nhóm phase1 gồm dev và các thư viện cần cho IFC, IDS, BCF, Excel, DXF. Nếu thiếu wheel, dừng bước cài tương ứng. Nếu dùng nguồn gói trực tuyến đã được phép, xem [lệnh trong README](../README.md). Lần kiểm này không xác nhận cài từ mạng.

Lệnh sau thử cài cả hai nhóm theo thứ tự trong một môi trường tạm độc lập. Chạy từ Python của repo. Nó chọn đúng 39 tệp theo bảng băm cục bộ, tắt tra cứu chỉ mục pip, chạy kiểm phụ thuộc, các bài Hub, trang và mẫu rồi thu hồi môi trường tạm. Lệnh sẽ từ chối wheel thiếu hoặc có byte khác. Một bản dựng cùng phiên bản trên máy khác cũng có thể có mã băm khác.

```powershell
& $py -B -m tests.install_smoke "$wheels"
```

## Chạy và kiểm lại

```powershell
& $py -B -m examples.acceptance.roles
& $py -B -m examples.acceptance.shifts
& $py -B -m examples.acceptance.ifc
& $py -B -m examples.acceptance.bcf_trial --check-client
& $py -B -m examples.handover.trial --roundtrip
& $py -B -m examples.cde.trial --loopback
& $py -B -m servers.hub --root .qa-sandbox --project demo-vn --mode read_only
```

Lệnh cuối chờ thông điệp MCP qua stdio. Trong máy khách, dùng đường dẫn tuyệt đối đến Python và thư mục làm việc của mã nguồn. Chọn nơi lưu riêng và không khai báo đích native khi thử ngoại tuyến. Dừng tiến trình thử trước khi dọn kho. Không dùng cổng máy chủ CDE mô phỏng như một đầu kết nối thật. Xem [đăng ký và kiểm hai nguồn mẫu](handover.md).

Để kiểm bản phát hành từ mã đã giải nén, xem [hướng dẫn đóng gói](release.md). Bộ kiểm giao thức đầy đủ còn cần ba schema đúng dấu băm trong [tệp khóa](../schemas/protocol.lock.json). Windows và các thư viện bổ sung cần cho một số bài .NET, Node, Chrome, Excel. Kết quả bỏ qua cần ghi tách riêng.

## Khi gặp lỗi và quay lại

- Nếu không có công cụ trong danh sách, kiểm nhóm thư viện, chế độ và phiên bản Python đang được máy khách sử dụng. Đọc `tools/list` trên tiến trình thực tế.
- Khi thiếu bằng chứng, kiểm dự án, mã tệp, lần sửa và mã băm. Một ID đã đăng ký không được dùng lại cho nội dung khác. Chưa xác định kết quả giao dịch thì giữ nguyên và đối soát.
- Giữ bản cũ và kho cũ tách riêng. Dừng Hub thử, trỏ máy khách về thư mục nguồn, môi trường và kho riêng đã kiểm của bản trước. Không dùng kho mới để thử hạ phiên bản. Kiểm lại danh mục và một mẫu ngoại tuyến trước khi dùng.
