# Đối chiếu thép tồn kho, phương án cắt và chi phí

Dùng `bbs_stock_review` để trả lời hai câu hỏi của QS và thủ kho. Cần dự trù bao nhiêu cây mới nếu được dùng các lô đang khả dụng? Tiền mua mới và phí cắt thay đổi ra sao? Mọi phương án đều chờ kiểm. Không giữ chỗ, xuất kho, nhập phần dư, tạo đơn mua hay duyệt gia công.

## Làm thử

Trên trang ngoại tuyến, vào **Cây thép tồn và chi phí cắt**. Chọn B, đổi giữa **Mua toàn bộ**, **Dùng tồn** và **Thiếu giá**. Mở sổ tồn, tra lô K09-02. Bản A dùng cây này cho hai đai D01. Bản B cần bảy đai, dùng một cây tồn 7.500 mm cho ba đai và một cây mới cho bốn đai. Cây 4.900 mm được giữ nguyên. A và B là hai phương án thay thế, cùng dùng lại số dư ban đầu.

| Bản | Cây tồn dùng | Cây mới | Đầu vào (mm) | Cắt + hao + dư (mm) | Mua mới và cắt (VND) | Nếu mua toàn bộ (VND) |
|---|---:|---:|---:|---|---:|---:|
| A | 4 | 1 | 33.450 | 31.291 + 33 + 2.126 | 346.500 | 1.134.500 |
| B | 3 | 2 | 40.250 | 36.279 + 39 + 3.932 | 471.500 | 1.137.500 |

Hai bản trích CS11-BBS lấy từ mô hình thử. Sổ kho, giá và ngày chốt là giả định. Cây mới dài 11.700 mm. Giá theo Ø 9,5 / 12,7 / 15,9 mm lần lượt là 122.000 / 214.000 / 330.000 VND mỗi cây. Phí cắt 1.500 VND mỗi thanh, kể cả thanh cuối. Ở B, tiền mua là 452.000 VND và tiền cắt là 19.500 VND. Mức giảm 666.000 VND chỉ phản ánh tiền mua trong ví dụ. Chưa tính giá vốn tồn kho, giá trị phần dư, vận chuyển, thuế, công uốn hoặc chi phí cố định.

## Kiểm trước khi tính

- Xác minh cùng phạm vi, mã tài liệu, lần sửa, Mark và ngày chốt. Đối chiếu lượng thực tế, phần đã giữ chỗ, chiều dài sử dụng được và hiệu lực báo giá. Người lập xác nhận nguồn, chương trình chỉ kiểm dữ liệu khai báo.
- `bbs` là đầu vào đầy đủ của `revit_bbs_review`. Hub tính lại từ đường tim. Dùng thanh phẳng, bộ đồng nhất, cắt mỗi thanh làm tròn lên mm nguyên. Không cộng lại đoạn nối chồng. Mỗi thanh phải lấy được từ một cây mới theo quy tắc hao bên dưới. Giữ nguyên `stock_mm` và `kerf_mm` trong bản trích.
- `inventory_source` và `price_source` là mã nguồn do người lập cung cấp. `as_of` là ngày chốt YYYY-MM-DD. `inventory` có tối đa 64 dòng và 256 cây. Mỗi dòng có mã lô `lot_id` duy nhất, `grade`, `diameter_mm` dạng chuỗi như `"9.5"`, `length_mm` nguyên, `quantity` nguyên dương và `status`. Nếu cùng lô có nhiều chiều dài hoặc trạng thái, đặt mã lô con riêng để truy ngược.
- Chỉ dùng `available`. Giữ nguyên `reserved` (đã giữ) và `blocked` (bị khóa). Mác và đường kính phải khớp chính xác. Mỗi cây cắt lấy từ một lô hoặc mua mới. Không nối các đoạn dư để thay một thanh. Danh sách rỗng mô phỏng mua toàn bộ.
- `rates` có tối đa 64 dòng gồm `grade`, `diameter_mm`, `stock_mm` và `bar_vnd` nguyên dương theo cây mới. Mỗi quy cách có một giá. `cut_vnd` là phí cắt nguyên không âm theo thanh. Khi thiếu giá mua cần thiết, `complete=false`, tiền mua và tổng lô trả `null`. Phí cắt và dòng đủ giá vẫn hiện. Ô trống trong CSV hoặc Excel không được quy thành 0 khi cộng.
- Xem `balance.lots` để kiểm `used` và `remaining` theo số cây. Đối chiếu `patterns` theo từng cặp Mark và chiều dài cắt cùng vị trí. Mỗi cây phải cân đầu vào bằng tổng cắt cộng hao và dư. Thanh không được tính hai lần. Với CSV, nhập mã lô và Mark dưới dạng văn bản.

## Hao theo nhát cắt và phí theo thanh

Gọi `n` là số thanh lấy từ một cây, `L` là chiều dài cây mới hoặc cây tồn và `k` là hao mỗi nhát theo mm. Nếu tổng chiều dài các thanh cộng `(n − 1) × k` bằng `L`, thanh cuối vừa khít và không cần nhát tách cuối. Các trường hợp khác phải đủ chỗ cho cả `n × k` mm hao. Không nhận khe dư nhỏ hơn bề rộng một nhát nếu vẫn cần cắt. Tổng hao có thể khác giữa phương án dùng tồn và phương án mua toàn bộ.

| Chiều dài nguồn | Thanh cần lấy | Hao mỗi nhát | Số nhát | Dư |
|---|---|---|---|---|
| Mới 11.700 mm | 11.700 mm | 5 mm | 0 | 0 mm |
| Mới 11.700 mm | 5.850 mm và 5.845 mm | 5 mm | 1 | 0 mm |
| Tồn 2.150 mm | 2.150 mm | 3 mm | 0 | 0 mm |

Phí `cut_vnd` trong sổ mẫu tính theo **thanh thành phẩm**, kể cả thanh vừa khít. Ví dụ thứ hai tính phí cho hai thanh dù chỉ hao một nhát. Nếu báo giá thực tính theo nhát, cần đối chiếu lại riêng trước khi chốt chi phí.

## Giới hạn tối ưu

Tách riêng từng mác và đường kính. Ưu tiên ít cây mới nhất, sau đó ít tổng chiều dài cây đưa vào cắt nhất. Với giá cố định cho từng quy cách và phí cố định theo thanh, cách này giảm tiền mua mới. Không đánh giá chính sách xuất kho theo tuổi lô hoặc phương án mua nhiều chiều dài khác nhau.

So các cách xếp từ thanh dài đến ngắn với phương án mua toàn bộ. Tìm tiếp bằng cách thử các vị trí còn trống, bỏ nhánh tương đương hoặc không thể tốt hơn kết quả đang có. Giới hạn 100.000 lượt xét vị trí cho bài toán tồn, ngoài giới hạn của phương án mua toàn bộ. Khi chưa chứng minh được, `optimal=false` và `explanation` nêu giới hạn. Bộ kiểm riêng đếm lại từng Mark, từng lô và cân chiều dài trước khi tính tiền.

## Chạy tại thư mục mã nguồn

```powershell
python -X utf8 -m examples.lots.bbs_stock --revision B --mode stock
python -X utf8 -m examples.lots.bbs_stock --revision A --mode missing --export input
python -X utf8 -m servers.local --root .qa/stock --project demo --mode read_only call bbs_stock_review "@bbs-stock-B-stock-input.json"
```

Lệnh cuối dùng tệp đầu vào đã tải về. Với dữ liệu riêng, thay bằng đường dẫn bản sao được phép và giữ ngoài mã nguồn. Có thể chọn `stock`, `empty`, `missing` và xuất `input`, `output` hoặc `csv`. Hai bảng Excel mỗi bảng gồm bốn trang tính. Trang tổng hợp so cả ba tình huống. Các trang còn lại trình bày lô tồn, từng cây và chi phí theo quy cách của tình huống dùng tồn đủ giá.

Khi bảo trì mẫu, dùng `python -B -X utf8 -m examples.lots.bbs_stock --build` để tạo lại hai sổ A/B và tệp đối chiếu mã băm.
