# Bảo mật và giới hạn sử dụng

Nếu phát hiện lỗi, dùng kênh báo lỗ hổng riêng của repository khi được bật hoặc liên hệ maintainer qua kênh nội bộ được xác minh. Không đăng token, hồ sơ thật, đường dẫn CDE, cơ sở dữ liệu hay bản vẽ lên issue công khai. Cung cấp phiên bản, tình huống tối thiểu đã làm sạch và tác động dự kiến. Maintainer tái lập trong môi trường cách ly, vô hiệu tính năng rủi ro, xử lý lộ khóa nếu có, phát hành bản sửa và phối hợp thông báo.

## Phạm vi bảo vệ của Hub cục bộ

- **Nhật ký.** Mỗi phiên Hub mở một dự án của một tài khoản cục bộ. Vai trò phân nhóm ghi chú, không phải cơ chế phân quyền người dùng. Giới hạn quyền đọc kho SQLite, các tệp WAL và bản sao lưu. Dùng mã hồ sơ và lần sửa, tránh tên cá nhân, bí mật và đường dẫn. Nhật ký lưu lâu hơn vòng đời tệp đã thu hồi. Không suy ra quyền sửa hoặc phát hành từ ghi chú. Thẻ ngoại tuyến có thể chứa ghi chú, dữ liệu nháp và mục tự khai. Giữ thẻ bên ngoài repo.

- **Một người dùng cục bộ.** [Hub](servers/hub.py) chạy qua stdio. Người vận hành chọn thư mục gốc, dự án và chế độ khi khởi động. Mã dự án phân tách kho SQLite. Người có quyền đọc, sửa thư mục hoặc chạy lệnh dưới cùng tài khoản vẫn có thể truy cập dữ liệu bên trong. Chưa có xác thực đa người dùng, mã hóa kho riêng hay cơ chế tách quyền người lập và người duyệt ở cấp hệ điều hành.
- **Dữ liệu tồn tại trên đĩa.** Chọn `--root` riêng trong thư mục chỉ người vận hành được truy cập, tránh thư mục đồng bộ và kho mã. Mặc định là `data/` tại gốc repository. Lưu cả tệp SQLite, WAL, SHM và bản sao lưu theo chính sách dự án. Hết hạn tác vụ hoặc thu hồi bản sao trong kho không tự xóa tệp nguồn, báo cáo, bản xuất hay dữ liệu đã gửi cho AI.
- **Tệp đầu vào.** Chỉ mở bộ dữ liệu nhỏ, rõ nguồn gốc và được phép sử dụng. Tệp đăng ký tối đa 32 MiB. Mỗi bộ xử lý có thể giới hạn thấp hơn. Hàng đợi tách tác vụ nặng sang tiến trình con, vẫn dùng quyền của tài khoản chạy Hub. Chưa có sandbox riêng cho parser native. Không dùng bản này làm dịch vụ nhận tệp công khai.
- **Quyền thao tác của Hub.** Dùng `read_only` cho khai thác dữ liệu. `mock_mode` dùng kho mô phỏng riêng và từ chối gắn tiến trình Autodesk. Trong `plan_and_approve`, một kế hoạch gắn một đề xuất và có hiệu lực 10 phút. Chỉ người thực sự kiểm tra được dùng `approve PLAN_ID --dialog` tại terminal tin cậy để xem và duyệt một lần. Hộp thoại gắn quyết định với bản băm đã hiển thị và từ chối nếu phần xem trước bị cắt. Nếu dùng CLI thuần, kiểm toàn bộ báo cáo rồi nhập `plan_hash`. Không cấp cho agent quyền điều khiển hộp thoại duyệt, terminal duyệt hay ghi trực tiếp vào kho.
- **Cầu nối đã có.** Khi gọi trực tiếp RevitBridge hoặc AutoCADBridge, quyền thực thi do ứng dụng AI và máy chủ tương ứng kiểm soát. Chế độ của Hub không áp đặt lên các máy chủ khác. Tôn trọng phạm vi người dùng cho phép và chính sách của dự án. Không chuyển máy chủ để vượt từ chối hoặc lặp lại yêu cầu ghi chưa rõ kết quả.
- **Quyền chia sẻ.** CLI quản trị có thể nhập và xuất tệp cả khi Hub ở `read_only`. Chỉ đăng ký bản trích phù hợp với quyền của ứng dụng AI đang kết nối. Trang [nhận việc](index.html) hoạt động tại máy. Khi chuyển ghi chú hoặc tệp sang ứng dụng khác, rà nội dung, quyền truy cập và chính sách lưu trữ của bên nhận.

## Giới hạn kết nối Autodesk

- **Trước khi kết nối.** Đối chiếu phiên bản, nguồn và mã băm của add-in. Không hạ chính sách bảo mật của host. Bắt đầu trên bản sao nhỏ có khả năng khôi phục. [Hướng dẫn Phase 2](docs/phase2.md) mô tả cách bật và ngắt kết nối. Chỉ giữ kết nối trong thời gian làm việc.
- **Trong phiên.** Hub dùng Windows named pipe, kiểm tra PID ở đầu kia rồi kiểm mã phiên và phiên bản tài liệu. Quyền trên pipe giới hạn theo tài khoản Windows và từ chối đăng nhập mạng. Chương trình khác chạy cùng tài khoản vẫn có thể truy cập pipe. Không có xác thực hai chiều theo ứng dụng hoặc chữ ký điện tử của người duyệt. Chế độ chỉ đọc của một Hub không ngăn chương trình khác gửi yêu cầu riêng đến add-in. Không dùng máy có tiến trình không đáng tin.
- **Khi ghi.** Hub ghi nhận lần gửi trong SQLite trước khi chuyển yêu cầu. Add-in yêu cầu mã xem trước còn hiệu lực và hộp thoại xác nhận. Đối chiếu tiến trình, tài liệu, thao tác và thông số. Từ chối hộp thoại không do bạn yêu cầu. Không gửi lệnh CAD, LISP, macro hoặc mã để vượt qua kiểm tra. Không nhầm xác nhận thao tác với quyền ký hoặc nghiệm thu.
- **Khi kết quả chưa rõ.** Nếu thấy `reconciliation_required`, giữ lại mã biên nhận, đọc báo cáo và đối chiếu trực tiếp trong ứng dụng. Không tự gửi lại yêu cầu. Tạo kế hoạch mới chỉ sau khi xác định trạng thái thực. `prepare_revert` chỉ thu hồi bản sao trong kho tệp. Không có Undo tự động trong Autodesk. Xác nhận riêng trạng thái bộ nhớ, tệp xuất, tệp lưu và mô hình đã đồng bộ.
- **Khi chia sẻ.** Tên phần tử, layer, giá trị tham số và lỗi có thể xuất hiện trong báo cáo hoặc được ứng dụng AI đọc. Coi dữ liệu trong hồ sơ là nội dung cần kiểm, kể cả khi có câu lệnh. Không đưa tệp xuất, kho SQLite, mã phiên hay dữ liệu dự án vào PR và trang công khai.

## Checklist xét duyệt tool và các tích hợp tương lai

Áp dụng từng mục theo loại thay đổi và ghi rõ giới hạn còn tồn tại. Kiểm kỹ các quyền mới liên quan đến CDE, token và ứng dụng Autodesk.

- [ ] Không cho phép model chọn chương trình, shell, macro, đường dẫn mô-đun hoặc chuỗi lệnh CAD. Chỉ nhận lệnh định kiểu và mã tài liệu đã kiểm quyền.
- [ ] Kiểm input và output, sai kiểu, trường thừa, số cực trị, đường dẫn thoát vùng cấp phép, symlink, ZIP/XML độc hại và dữ liệu bảng tính chứa công thức.
- [ ] Thử prompt injection trong ghi chú, tên layer, tham số, tên tài nguyên và tệp skill. Không dùng thông tin do model khai làm căn cứ ủy quyền.
- [ ] Thử truy cập chéo dự án, token sai đích, thay revision sau duyệt, khóa phát lại, quyền đã thu hồi, mất mạng trước và sau commit, hủy sau ghi một phần.
- [ ] Có quota, thời hạn, dọn vùng tạm, từ chối mặc định kết nối ra ngoài, danh sách đích CDE cho phép. Giới hạn nguồn cục bộ. Không gửi dữ liệu khách hàng cho nhà cung cấp AI nếu chưa có quyền.
- [ ] Giao dịch thực thi được kiểm tra tại host. Có phép thử đọc lại, biên nhận, rollback hoặc bù trừ, chặn chạy lại khi chưa xác định trạng thái.
- [ ] Khóa phiên bản, kiểm giấy phép, nguồn gốc, lỗ hổng và chữ ký phụ thuộc. Không đóng gói SDK hoặc tài liệu chưa có quyền chia sẻ.
- [ ] CI trên fork không có bí mật, quyền ghi hoặc runner có Autodesk. Khóa action bằng SHA đầy đủ và giới hạn quyền theo [hướng dẫn GitHub](https://docs.github.com/en/actions/reference/security/secure-use). Không chạy mã từ nhánh lạ trong bối cảnh đặc quyền.
- [ ] Có kiểm tra của chuyên gia và người phụ trách an toàn dữ liệu. Kết quả AI không cấp quyền vận hành thiết bị, nghiệm thu, ký, thanh toán hoặc tự công bố tuân thủ.

Các lệnh mẫu hiện tại chạy trên thư mục cục bộ mà người dùng lựa chọn. Chỉ chạy mã từ phiên bản đã kiểm tra. Không nhập tệp lạ vào ứng dụng bảng tính với macro hoặc liên kết ngoài đang bật. Quy trình triển khai production cần đánh giá riêng theo [MCP Security](https://modelcontextprotocol.io/docs/2026-07-28/tutorials/security/security_best_practices) và [thiết kế cầu nối](docs/native-bridges.md).
