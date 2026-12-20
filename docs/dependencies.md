# Kiểm kê thư viện và bằng chứng giấy phép

[Biên bản máy thử](../examples/acceptance/dependencies.json) ghi nhận **39 gói Python** trên Windows 64 bit, Python 3.13.17. Sáu gói trong [requirements-dev.txt](../requirements-dev.txt) và bảy gói bổ sung trong [requirements-phase1.txt](../requirements-phase1.txt) khớp phiên bản đã khóa. Có thêm 26 gói bắc cầu do các gói trên yêu cầu. Các ràng buộc phiên bản đang áp dụng đều khớp. Những phiên bản bắc cầu quan sát được có thể đổi khi cài lại.

## Bốn gói cần tìm thêm văn bản giấy phép

Trong thư mục `.dist-info` của 35 gói, công cụ ghi được 60 tệp liên quan đến giấy phép, tác giả hoặc thông báo. Với bốn gói dưới đây, chỉ thấy phân loại giấy phép trong `METADATA`, chưa thấy tệp tương ứng tại đó. Cần kiểm riêng bản phân phối và mã nguồn đúng phiên bản.

| Gói đã cài | Phân loại do gói khai báo | Nội dung cần đối chiếu |
|---|---|---|
| bcf-client 0.9.0 | GPLv3 | Một số tệp Python trong bản 0.9.0 ghi LGPL ở đầu tệp. Cần làm rõ phạm vi từng thông báo trước quyết định phân phối |
| ifcopenshell 0.8.5 | LGPLv3+ | Văn bản áp dụng cho gói và thành phần nhị phân đi kèm |
| ifctester 0.8.5 | LGPLv3+ | Văn bản của gói và các phụ thuộc, gồm bcf-client và odfpy |
| odfpy 1.4.1 | Apache, GPL và LGPL | Chưa xác minh phiên bản, phạm vi hay cách kết hợp các điều khoản |

Nhiều tệp trong một gói có thể mang thông báo khác nhau. Ví dụ, bản NumPy trên máy thử ghi biểu thức gồm năm thành phần và Shapely kèm `LICENSE_GEOS` cùng `LICENSE_win32`. Việc tìm thấy tệp chỉ xác nhận có tài liệu để đọc tiếp. Biên bản kỹ thuật này không xác nhận quyền phân phối.

## Đối chiếu với wheel cục bộ

Tại đợt v0.17.0, đã đối chiếu dấu băm SHA-256 của các tệp được liệt kê kèm mã băm trong RECORD trong 39 wheel cục bộ với nội dung đã cài. Riêng các script của odfpy so phần thân sau dòng chỉ đường dẫn Python do pip tạo lại. Mục tài liệu ttx.1 của fonttools được đối chiếu ở nơi pip đặt sau khi cài. [Danh sách wheel và dấu băm](../examples/acceptance/wheels-win-py313.json) chỉ dùng để nhận diện đúng các byte đã thử. Nguồn gốc bản tải và chữ ký nhà phát hành chưa xác minh.

Đã kiểm thêm tên tệp trong bốn wheel ở bảng trên. Không tìm thấy tệp riêng mang tên LICENSE, LICENCE, COPYING, NOTICE, COPYRIGHT hoặc AUTHORS và các biến thể có phần mở rộng. Phần đầu `bcf/__init__.py` trong bcf-client nhắc GNU Lesser General Public License trong khi trường Classifier của gói ghi GPLv3. Phần đầu các tệp của odfpy cũng có nhiều thông báo. Riêng odfpy, mã băm nguồn ghi trong bộ nhớ đệm của trình dựng wheel khớp tệp nguồn cục bộ SHA-256 `db766a6e59c5103212f3cc92ec8dd50a0f3a02790233ed0b52148b70d3c438ec`. Trong 372 mục của gói nguồn cũng chưa thấy tệp giấy phép riêng theo các tên trên. Chưa có gói nguồn được đối chiếu tương tự cho ba thư viện còn lại.

Chưa có căn cứ gộp các điều khoản hoặc kết luận thư viện có thể phát hành kèm dự án. Các ZIP không kèm wheel hoặc thư viện đã cài.

## Chạy lại ngoại tuyến

Từ thư mục gốc, chọn đúng Python của môi trường cần kiểm. [Công cụ](../servers/dependency_audit.py) chỉ đọc khi không dùng `--output`. Công cụ dùng `packaging` đã có hoặc bản đi kèm pip để đọc điều kiện phụ thuộc. Không tải, cài hay nhập mã của các bộ xử lý IFC, BCF, DXF hoặc Excel.

```powershell
$env:PYTHONUTF8 = "1"
$py = ".\.venv\Scripts\python.exe"
& $py -B -m servers.dependency_audit --help
& $py -B -m servers.dependency_audit --dev-only
& $py -B -m servers.dependency_audit
& $py -B -m servers.dependency_audit --compare examples/acceptance/dependencies.json
& $py -B -m unittest tests.test_dependency_audit
```

Mặc định lệnh in JSON cho cả hai danh sách. Chọn `--dev-only` nếu chỉ cài nhóm dev. Muốn lưu một biên bản riêng, dùng `--output dependencies-local.json` với tên tệp chưa tồn tại. Rà lại trước khi chia sẻ, nhất là tên gói và tên tệp nội bộ. Giữ kết quả riêng của máy ngoài [danh sách đóng gói](../servers/release-files.txt).

| Mã thoát | Cách đọc |
|---|---|
| 0 | Kiểm kỹ thuật đạt cho phạm vi đã chọn. Vẫn cần đọc `summary.without_license_files` và `summary.missing_declared` |
| 1 | Xem `issues` trong JSON nếu thiếu gói, trùng bản cài, thiếu metadata, lệch phiên bản hoặc gặp điều kiện chưa hỗ trợ. Khi `--compare` báo khác, chạy lại không có cờ này để xem bản hiện tại |
| 2 | Không thể xử lý đầu vào, thiếu bộ đọc điều kiện, hoặc không thể đọc hay tạo tệp |

`--compare` so dữ liệu JSON, gồm cả phiên bản Python, nền tảng và mã băm. Dùng cho cùng môi trường. Trên máy khác, đối chiếu trước danh sách gói, `pin`, `version` và `requires`. Khác nền tảng, bản cài, phiên bản Python hoặc công cụ cài đặt có thể làm đổi phụ thuộc và `RECORD`. Không yêu cầu Linux tái tạo biên bản Windows. [Bài kiểm](../tests/test_dependency_audit.py) dùng dữ liệu giả lập và kiểm tính nhất quán của biên bản với hai tệp yêu cầu.

## Phạm vi bằng chứng

- Mỗi khóa trong `packages` là tên chuẩn hóa. `pin` nêu nguồn và phiên bản cố định, hoặc `null` với gói chỉ được kéo vào qua phụ thuộc. `requires` ghi các điều kiện `Requires-Dist` đang áp dụng, chuỗi rỗng nghĩa là không hạn chế phiên bản. Chỉ xét thư mục `.dist-info` thuộc `purelib` và `platlib` của Python đã chọn. Không kích hoạt nhóm tùy chọn. Phụ thuộc đang áp dụng mà yêu cầu URL trực tiếp hoặc nhóm bổ sung sẽ được đánh dấu để rà.
- `metadata_sha256` và `record_sha256` băm các byte thực của hai tệp đã cài. `license` ghi `License-Expression`, nhãn `License` ngắn, phân loại, tên `License-File` khai báo và mã băm tệp tìm được. Bỏ qua phần văn bản dài trong `License`. Tìm trong `.dist-info/licenses/`, các tên đã khai báo và tên chứa LICENSE, LICENCE, COPYING hoặc NOTICE trong `.dist-info`. Cần kiểm riêng các thông báo nằm trong mã và thư mục dữ liệu.
- Chưa băm từng tệp theo các dòng trong `RECORD`, chưa xác minh nguồn tải, wheel, gói mã nguồn hay thư viện nhị phân lồng bên trong. Trước khi phân phối kèm thư viện, cần khóa và kiểm mã băm từng gói gốc cho từng nền tảng, đọc điều khoản và thông báo của đúng bản, lập danh mục thành phần phần mềm (SBOM) và xác định nội dung cần kèm. Giữ các thành phần chưa rõ điều kiện ngoài gói mặc định.

## Tách phạm vi khi bàn giao

| Thành phần | Cách xử lý |
|---|---|
| Mã dự án | Xem [LICENSE](../LICENSE) của Construction Skills và giữ thông báo MIT cùng mã dự án trong [gói nguồn](release.md). Các thư viện bên thứ ba có điều khoản riêng |
| Autodesk và ứng dụng desktop | Rà riêng SDK, DLL, bộ cài, plugin, quyền sử dụng và tệp RVT, DWG, NWF của từng bên. Không đưa chúng hoặc bộ cài Excel vào gói nguồn |
| Schema và tiêu chuẩn | [Khóa giao thức](../schemas/protocol.lock.json) ghi URL và mã băm ba schema MCP. Kiểm riêng điều kiện sao chép schema, XSD, tiêu chuẩn và bảng phân loại của từng nguồn |
| Dữ liệu | Phân biệt mẫu tổng hợp, bản trích thử và dữ liệu dự án. Chỉ đưa mẫu được phép vào danh sách phát hành. Kiểm quyền chia sẻ cả mô hình, bảng tính, ảnh, biên nhận và thông tin nhận dạng |
| Công cụ thử tùy chọn | Node.js chạy máy khách thử. Playwright và trình duyệt dùng để kiểm trang. Rà riêng phiên bản, nguồn và giấy phép nếu phân phối kèm các công cụ này. Kiểm kê Python không bao gồm chúng, môi trường Python, pip hay công cụ biên dịch .NET |
