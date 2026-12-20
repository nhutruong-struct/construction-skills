# Chỉ mục ban đầu để xin căn cứ

[Tải danh mục JSON cho standard_lookup](standards-starter.json). **Phải xác minh hiệu lực trước khi dùng từng dòng.** Codex (AI) tra thông tin thư mục ngày 20/12/2026, giờ Việt Nam. Chưa có người phụ trách dự án xác minh. Chỉ mục giúp xác định tài liệu cần xin, không cung cấp nội dung điều khoản, ngưỡng kiểm hay kết luận tuân thủ.

| Số hiệu và nguồn | Phạm vi tra (`discipline`) | Thông tin cần kiểm tiếp |
|---|---|---|
| [TCVN 2737:2023](https://tieuchuan.vsqi.gov.vn/tieuchuan/view?sohieu=TCVN+2737%3A2023) | Kết cấu | Tải trọng và tác động. Đối chiếu phần thay thế liên quan đến tiêu chuẩn bê tông. |
| [TCVN 5574:2018](https://tieuchuan.vsqi.gov.vn/tieuchuan/view?sohieu=TCVN+5574%3A2018) | Kết cấu | Thiết kế bê tông và bê tông cốt thép. Kiểm riêng phần Phụ lục M được danh mục TCVN 2737:2023 ghi là đã thay thế. |
| [TCVN 4055:2012](https://tieuchuan.vsqi.gov.vn/tieuchuan/view?sohieu=TCVN+4055%3A2012) | Thi công | Tổ chức thi công. Rà phạm vi của gói và hồ sơ tổ chức công trường. |
| [TCVN 3105:2022](https://tieuchuan.vsqi.gov.vn/tieuchuan/view?sohieu=TCVN+3105%3A2022) | Vật liệu | Mẫu bê tông. Kiểm phạm vi vật liệu và hồ sơ lấy mẫu. |
| [TCVN 13581:2023](https://tieuchuan.vsqi.gov.vn/tieuchuan/view?sohieu=TCVN+13581%3A2023) | Cơ điện | Đường ống và nghiệm thu hệ thống thông gió, điều hòa. Kiểm đúng hệ và phạm vi bàn giao. |
| [QCVN 06:2022/BXD](https://vanban.chinhphu.vn/?classid=1&docid=207059&pageid=27160) | An toàn cháy | Nhà và công trình. [Sửa đổi 1:2023 theo Thông tư 09/2023/TT-BXD](https://congbao.chinhphu.vn/van-ban/thong-tu-so-09-2023-tt-bxd-40285.htm) ngày 16/10/2023, hiệu lực 01/12/2023. Tra thêm [văn bản hợp nhất của Bộ Xây dựng](https://vanban.chinhphu.vn/?docid=219958&pageid=27160) và kiểm sửa đổi, điều kiện chuyển tiếp theo thời điểm dự án. |
| [QCVN 18:2021/BXD](https://vanban.chinhphu.vn/?docid=204974&pageid=27160) | An toàn thi công | An toàn trong thi công xây dựng. Kiểm phạm vi công việc và văn bản sửa đổi tại ngày chốt. |

Năm mục TCVN dựa trên thông tin thư mục do công cụ tìm kiếm trích từ Viện Tiêu chuẩn Chất lượng Việt Nam. Hai mục QCVN lấy ngày ban hành của thông tư trên Cổng Thông tin điện tử Chính phủ. `issued` là ngày công bố hoặc ban hành. `effective` để trống vì chưa xác nhận ngày áp dụng cho dự án. Mọi giá trị `null` chỉ thông tin chưa xác minh, kể cả thay thế và sửa đổi.

## Chọn nguồn theo vị trí

- Tư vấn giám sát, cán bộ Ban quản lý dự án và kỹ sư hồ sơ hoàn công tra TCVN 4055:2012 cho phần tổ chức thi công. Kiểm thêm hợp đồng và phân công khi rà quyền ký, thanh toán hay quyết toán.
- Kỹ sư cơ điện hiện trường và kỹ sư chạy thử tra TCVN 13581:2023 cho phần thông gió và điều hòa. Với hệ khác, xin chỉ dẫn kỹ thuật riêng.
- Kỹ sư phòng cháy chữa cháy tra QCVN 06:2022/BXD cùng bản sửa đổi khi đối chiếu danh mục hồ sơ. Thí nghiệm viên vật liệu tra TCVN 3105:2022 cho phần mẫu bê tông.
- Kỹ sư dự toán chưa có dòng chung vì còn phải xác định loại công tác, địa bàn và kỳ lập. Xin định mức và công bố giá được giao, ghi nguồn và lần sửa trước khi tính.

## Thử một lượt tra

Tại thư mục gốc repo, dùng kho thử riêng mới và lưu khối JSON bên dưới vào `.qa/lookup.json` sau khi đăng ký chỉ mục. Khi dùng bản sao riêng, thay `catalog_id` minh họa bằng mã đã đăng ký. Với ngày chốt khác, thay `as_of` và kiểm nguồn đúng thời điểm đó.

```powershell
$py = '.\.venv\Scripts\python.exe'
$hub = @('--root', '.qa/standards', '--project', 'demo-std', '--mode', 'read_only')
& $py -B -m servers.local @hub add standards-starter docs/standards-starter.json
```

```json
{
  "catalog_id": "standards-starter",
  "query": "TCVN 2737",
  "discipline": "Kết cấu",
  "jurisdiction": "Việt Nam",
  "edition": null,
  "as_of": "2026-12-20"
}
```

```powershell
& $py -B -m servers.local @hub call standard_lookup '@.qa/lookup.json'
```

Kết quả có mã ứng viên `tcvn-2737-2023` và dòng xem trước ở trạng thái `unknown`. Mỗi dòng đều có `transition` bằng `review` và `access` bằng `metadata` để buộc xác minh. Không dùng kết quả tra làm bằng chứng đủ điều kiện áp dụng. Đối chiếu danh mục được giao, tài liệu có quyền đọc và ý kiến người kiểm trước khi lập [ma trận căn cứ](standards-matrix.md).
