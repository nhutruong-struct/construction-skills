# Đối chiếu khối lượng, tiến độ và chi phí công tác xây tường (4D/5D)

Mở [các tình huống trên trang giới thiệu](../index.html#lot). Thử nói với AI “Tôi là QS mới nhận việc. Đối chiếu công tác xây tường 4D/5D từ bản trích. Hãy tạm tính chi phí cho các công tác đã có đơn giá, chỉ ra công việc chậm tiến độ và người cần bổ sung hồ sơ.”

## 1. Nhận đúng dữ liệu

Trước hết, xác nhận phạm vi nghiệm thu và ngày chốt số liệu. Ví dụ này dùng mã L1-W01 để xác định phần tường xây cần đối chiếu. Ghi bốn dòng `records`. Mỗi dòng có `discipline`, `source`, `revision`, `scope`, `data_date`. Hai trường ở cấp ngoài cùng `source` và `revision` nhận diện bản tổng hợp. Mỗi tài liệu thành phần có mã phiên bản riêng.

| Người bàn giao | Tên trong JSON | Thông tin cần kiểm tra |
|---|---|---|
| QS | `qs` | Đo theo mm, quy tắc khấu trừ lỗ mở, mã BOQ và đơn vị. Một dòng gộp chỉ dùng cho các tường cùng công việc. |
| QA/QC | `qa` | Phiếu yêu cầu nghiệm thu, kế hoạch kiểm tra và nghiệm thu (ITP), mã lô, hồ sơ minh chứng, điểm dừng nghiệm thu và báo cáo không phù hợp (NCR). |
| Kỹ sư tiến độ | `planning` | Lịch làm việc, tiến độ cơ sở, ngày chốt số liệu, mã WBS và mã công tác. |
| Phụ trách giá | `prices` | Bảng đơn giá đúng kỳ, phân biệt m² và m³. Dùng mã đơn vị m2 hoặc m3 và VND nguyên dương dạng chuỗi. |

Đối chiếu từng nguồn với bản gốc. Bảng số đo và bảng đơn giá không có trường mã lô hoặc ngày chốt số liệu. Công cụ kiểm tra thông tin khai báo và tính nhất quán của dữ liệu. Tính xác thực và hiệu lực của chứng từ cần được xác minh riêng. Nếu dữ liệu trích xuất sai ngày hoặc sai phiên bản, yêu cầu người bàn giao xác nhận lại.

## 2. Liên kết từng dòng khối lượng tường với công tác trong tiến độ

Mỗi dòng `links` gồm `wall_id`, `activity_id`, `wbs_id`. Mỗi dòng khối lượng tường chỉ được liên kết với tối đa một công tác. Nhiều dòng có thể cùng công việc. Không tự chia khối lượng cho nhiều mã. Nếu chưa có liên kết, bỏ dòng đó trong `links`. Nếu thiếu giá, giữ mã BOQ và bỏ dòng đơn giá tương ứng. Mã BOQ chưa xác định dùng `boq=null`.

Gọi `wall_lot_review` bằng bốn bản trích gốc theo [hướng dẫn skill](../skills/wall-lot-review/SKILL.md). Hub tính lại khối lượng, đối chiếu hồ sơ nghiệm thu và tiến độ, rồi tính chi phí theo mã BOQ. Công cụ nhận một lô nhỏ, tối đa 64 dòng tường và 256 KiB. Chạy ở chế độ chỉ đọc. Không gộp sẵn các kết quả do AI viết.

## 3. Kiểm tra thủ công và phân công xử lý

Lô mẫu L1-W01 dùng lại số đo của hai tường thử Revit đã hoàn tác. Tất cả mã BOQ, phân công, đơn giá, hồ sơ và tiến độ đều là giả định. Ba tình huống độc lập cùng chốt ngày 30/07/2026. Đây không phải lịch sử chỉnh sửa hồ sơ thật.

| Tình huống | Chi phí tạm tính theo đơn giá đã có | Điều cần báo |
|---|---:|---|
| Thiếu đơn giá và mã WBS | 3.600.000 đ | Tường 301588 thiếu đơn giá và liên kết với công việc. Chưa tính được tổng chi phí. Còn năm việc cần xử lý. |
| Đủ đơn giá, còn vướng hồ sơ và tiến độ | 7.920.000 đ | XAY-02 dự kiến hoàn thành ngày 04/08, chậm hai ngày làm việc. Còn ba việc hồ sơ và một việc tiến độ. |
| Đủ hồ sơ để kiểm tra | 7.920.000 đ | Dữ liệu mô phỏng khác có chứng từ, hoàn tất đúng mốc. Có thể trình người phụ trách kiểm tra. Hồ sơ chưa được duyệt. |

Kiểm lại 14,4 m² × 250.000 đ/m² và 2,88 m³ × 1.500.000 đ/m³. Áp đơn giá cho khối lượng sau khi trừ lỗ mở và nhân với số tường tương ứng. Làm tròn từng dòng đến đồng, từ nửa đồng làm tròn lên. `cost.subtotal_vnd` chỉ cộng dòng có giá. `cost.total_vnd` bằng null khi chưa định giá đủ. Tổng tạm tính không phải giá trị nghiệm thu hay thanh toán. Chưa tính thuế, phụ phí, tạm ứng và khấu trừ.

Thử tình huống thứ hai. Giao QA/QC bổ sung XN-04 bản B và kiểm tra điểm dừng M2. DOI-01 theo dõi việc kiểm tra lại sau khắc phục NCR-08. Kỹ sư tiến độ kiểm tra XAY-02 theo lịch nghỉ 31/07 và cuối tuần. Khi đủ căn cứ, chuyển người phụ trách kiểm tra theo hồ sơ gốc. Công cụ không sửa lịch, ký duyệt, đóng NCR hay gửi ra CDE.

## 4. Tính lại ngoại tuyến

Cài Hub theo [README](../README.md). Mở tình huống thứ hai, tải đầu vào và kết quả JSON. Trong thư mục repo, thay đường dẫn nếu tệp nằm ở nơi khác.

```powershell
python -m servers.local --mode read_only --root .test-lot --project demo call wall_lot_review "@lot-priced-input.json"
```

So kết quả với JSON tải từ trang. Ba bảng Excel là bản tĩnh của từng ví dụ. Khi đổi dữ liệu đầu vào, dùng kết quả mới của Hub. Để xây lại các tệp mẫu công khai, cài phụ thuộc Phase 1, chạy `python -m examples.lots.generate` rồi `python -m servers.guide`. Không đưa hồ sơ thật vào thư mục ví dụ.
