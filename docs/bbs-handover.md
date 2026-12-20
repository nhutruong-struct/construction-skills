# Hướng dẫn QS đối chiếu và bàn giao hai bảng thống kê cốt thép (BBS)

QS (người bóc khối lượng) dùng bảng thống kê cốt thép (BBS) để đối chiếu từng mã thanh (Mark). Tạo bản sao [sổ theo dõi sai lệch CSV](../templates/bbs-handover.csv) trong thư mục dự án. Giữ nguyên hai nguồn.

## Thực hành nhận việc

1. Nhập “Tôi là QS” trên [trang ngoại tuyến](../index.html), vào **Thực hành QS**. Tải sổ trống. Bản A làm mốc, B là bản đang kiểm. Cả hai cùng cột C01, tầng tham chiếu 339.
2. Chọn D01 rồi đổi A và B. Lặp lại với T01. Ghi chênh số đai, chiều dài mỗi thanh T01 và khối lượng toàn lô. Bấm **Kiểm câu trả lời** sau khi tự tính.
3. Điền sổ cho một vấn đề, sau đó so với [hai dòng mẫu](../examples/lots/samples/bbs-review.csv). Mã việc, người kiểm và hạn phản hồi chỉ dùng cho bài tập. Tải báo cáo JSON, tra `rows` theo Mark. Mỗi bên có số dòng `row` tính từ 1 trong danh sách `capture` gốc. Không dùng số thứ tự của bảng đã sắp lại để truy nguồn.
4. Đối chiếu `checks` với hai bảng Excel và kiểm lại phép cộng theo mã. Thiếu phản hồi hoặc bản vẽ thì giữ việc mở. Bài tập chỉ kiểm số đo trong bản trích.

## Kiểm cặp bản trích khác bằng Python

Dùng hai bản sao JSON đầu vào của `revit_bbs_review`. Thêm ở cấp ngoài cùng của **mỗi** bản hai chuỗi `source` (tên nguồn và vị trí trích riêng của bản đó) và `scope` (cùng tầng, mã chủ, bộ lọc và phạm vi đã kiểm). Ví dụ bản A dùng `"source": "C01-A.json"`, bản B dùng `"source": "C01-B.json"`, cả hai dùng `"scope": "339 / C01 / toàn bộ thép"`. Hai trường bổ sung chỉ dành cho lệnh dưới đây. Giữ đầu vào riêng ngoài mã nguồn và trang công khai.

```powershell
python -X utf8 -m examples.lots.bbs_review --pair C01-A.json C01-B.json
```

Mỗi bản cần `document`, `revision`, `bars`, `laps`, `stock_mm` và `kerf_mm` theo hợp đồng Hub. Dùng cùng giả định cắt. Có thể bỏ cả hai trường mốc để lệnh tự tính lại từ A. Nếu gửi kèm bảng mốc trong B, lần sửa và toàn bộ dòng phải khớp A, cho phép đảo thứ tự.

- Mã thoát 0 trả chênh theo từng Mark, nhóm và lô. Vẫn cần kỹ sư kiểm. Mã 1 trả danh sách `issues` khi nhận diện nguồn có vấn đề, chưa tính chênh. Mã 2 báo lỗi đọc hoặc kiểm dữ liệu.
- Mark thiếu, trùng, khác chủ hoặc khác tầng đều cần làm rõ. Chương trình chỉ gợi ý khả năng đổi mã theo quy cách và một đầu thanh trùng tọa độ. Thay quy cách hoặc di chuyển cả hai đầu có thể là chỉnh sửa hợp lệ. Cần người kiểm xác nhận trước khi nối mã.
- Hai chuỗi phạm vi giống nhau không chứng minh đã trích đủ cấu kiện. Nếu hai bản cùng thiếu một Mark, cần kiểm danh mục cấu kiện bên ngoài. Xác minh hệ tọa độ và từng vị trí trước khi trích. Phép dựng hình độc lập trong `checks` chỉ dùng cho hai mẫu CS11-BBS có dữ liệu đo gốc.

## 1. Chốt nguồn và phạm vi

> Bản nào làm mốc, bản nào cần kiểm, hai bản bao gồm những tầng và cấu kiện nào? Cho mình xin mã tài liệu, lần sửa, ngày chốt, bộ lọc khi trích và bản vẽ chi tiết tương ứng.

- [ ] Ghi riêng nguồn của mỗi bản RVT (mô hình Revit) hoặc bảng trích. Đối chiếu mã tài liệu `document`, lần sửa mốc `baseline_revision` và lần sửa đang kiểm `revision`. Nếu chỉ có bảng trích, ghi rõ phần chưa kiểm trên mô hình.
- [ ] So danh sách ID cấu kiện trong phạm vi với các dòng thép ở từng bản. Ghi riêng cấu kiện thiếu dữ liệu, phần loại trừ và bộ lọc khác nhau. Chưa thấy dòng thép thì chưa thể kết luận khối lượng bằng 0.

## 2. Kiểm từng Mark ở cả hai bản

- [ ] Một Mark duy nhất ứng với một phần tử thép (`element_id`), là thanh đơn hoặc bộ thanh giống nhau. Đối chiếu số thanh thực có (`quantity`), ID cấu kiện chủ (`host_id`), mã chủ (`host_mark`) và tầng (`level`). Giữ ID dạng văn bản khi nhập CSV.
- [ ] So với chi tiết để phân biệt thép chủ (`main`), đai (`stirrup`) và thép phân bố/cấu tạo (`distribution`). Kiểm mác thép, đường kính danh nghĩa, mã hình, thứ tự cạnh và cung (`profile`), số chỗ uốn và số móc.
- [ ] Cộng các đoạn thẳng và cung theo đường tim từ đầu đến cuối một thanh để kiểm `unit_mm`. Phần uốn và móc đã nằm trong số đo. Với từng cặp Mark thanh thẳng đã khai báo trong `laps`, so chiều dài chồng theo phương dọc (`overlap_mm`) với chi tiết. Giữ nguyên chiều dài cả hai thanh, không cộng thêm hay trừ phần chồng.
- [ ] Tính tổng chiều dài dòng `L = quantity × unit_mm`. Với đường kính `d` và `L` cùng tính bằng mm, khối lượng lý thuyết là `π × (d / 1000)² × (L / 1000) × 7850 / 4` kg. Bảng dùng giả định 7.850 kg/m³. Làm tròn một lần đến 0,001 kg cho cả Mark rồi cộng các dòng.

## 3. So bản đang kiểm với bản mốc

- [ ] Đối chiếu tổng số thanh, mm và kg từ các dòng với từng nhóm theo tầng, mã chủ, mác, đường kính và mã hình, rồi đối chiếu tổng lô.
- [ ] Ghép bằng Mark ổn định. `added` chỉ có ở bản đang kiểm, `removed` chỉ có ở bản mốc, `changed` có thuộc tính khác và `unchanged` giữ nguyên các thuộc tính so sánh. Đổi ID riêng lẻ không làm đổi mã trạng thái. Rà cả dòng có cùng kg nhưng khác mã hình hoặc mác thép.
- [ ] Lấy bản đang kiểm trừ bản mốc. Tổng chênh số thanh, mm và kg theo Mark phải khớp chênh tổng lô tương ứng. Nếu thiếu bản mốc, ghi “chưa so được”. Nếu Mark trùng, đổi tên hoặc tái sử dụng, xin bảng đối chiếu mã trước khi kết luận tăng giảm.

## 4. Kiểm cây nguyên, đoạn dư và hao

- [ ] Ghi nguồn chiều dài cây (`stock_mm`) và hao đường cắt giả định (`kerf_mm`). Trong `patterns`, so từng cặp Mark và chiều dài cùng vị trí, đếm đủ số thanh theo Mark và kiểm từng cây chỉ có một mác và một đường kính.
- [ ] Riêng phép tính cây nguyên dùng `cut_mm` là chiều dài một thanh làm tròn lên mm nguyên. Mỗi cây phải thỏa `stock_mm = tổng cuts_mm + loss_mm + offcut_mm`. Hao tính theo số nhát. Bỏ nhát cuối nếu vừa khít [theo quy tắc hao](bbs-stock.md). Đối chiếu số cây, tổng hao và tổng đoạn dư với toàn bảng.
- [ ] Đối chiếu thanh tồn với sổ kho theo mác, đường kính, chiều dài và số lượng thực có. Tách đoạn dư dự tính khỏi tồn kho đã xác minh. Số cây trong bảng chưa trừ tồn kho. Khi `optimal = false`, chưa xác nhận được số cây ít nhất.

## 5. Bàn giao để kỹ sư kiểm

Ghi một dòng CSV cho mỗi vấn đề, kèm vị trí tra lại, giá trị hai bản, đơn vị, câu hỏi, người kiểm và hạn phản hồi. Để trống giá trị chưa biết. Chuyển kỹ sư kiểm khi chưa rõ phạm vi hoặc ID, bộ thanh có chiều dài khác nhau, chi tiết uốn, móc hay nối chưa khớp, tổng không cân hoặc chiều dài thanh cộng hao vượt chiều dài cây.

Bàn giao hai nguồn tham chiếu, bảng theo Mark, tổng nhóm, bảng chênh và sổ việc mở. Khi có phản hồi, ghi căn cứ, kiểm lại dòng và tổng liên quan rồi cập nhật trạng thái. Kết quả `revit_bbs_review` vẫn cần người kiểm (`review_required`, `write_allowed = false`). Bảng chỉ phục vụ đối chiếu khối lượng, không cấp phép sửa mô hình hay gia công.
