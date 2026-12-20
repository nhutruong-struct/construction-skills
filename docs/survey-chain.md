# Khi thay mốc đo hoặc mã phòng

Mở hai đợt đo E1 ngày 10/07 và E2 ngày 20/07/2026. Cùng ngày có thể có nhiều lần đọc tại một hố. Mã trạm T01 và mã tủ T01 thuộc hai bảng riêng. Dùng đầy đủ loại đối tượng, mã, vị trí, đợt và căn cứ thay thế.

```powershell
python -B -m examples.workbench.survey_chain --output .qa/khao-sat-01
```

Mở `scope.svg` để xem sơ đồ liên kết hồ sơ. Năm tệp CSV hoặc các trang tương ứng trong `review.xlsx` cho biết ai cần kiểm lại. `report.json` giữ cả kết quả sau sửa. Chọn thư mục mới cho lần chạy sau.

| Thay đổi giả định | Trước và sau | Phần giữ riêng và người nhận |
|---|---|---|
| [BM1 ở E2](survey-epochs.md) nâng 10 mm, LOCAL-H | L1 có chênh cao đo 1,002 m. Chênh theo mốc từ 1,000 xuống 0,990 m, sai số khép +2 → +12 mm. Xin chủ trì khảo sát rà T01 và HS-L1 | L2 vẫn +3 mm. Mức 4 mm chỉ là ngưỡng của bài thử |
| Điểm P7 trên MB-01 | ΔZ +1 → +11 mm. Đánh dấu BB-P7 cho trắc đạc kiểm lại | ΔX +3, ΔY −2 mm. 007 và 7 độc lập. P8 chưa có số đo |
| [Đầu ống BH01](ground-references.md) ở E2 | Lúc 08 giờ là 98,800 → 98,810 m. Lúc 14 giờ là 98,700 → 98,710 m. Gửi câu hỏi về FND-01 và FND-02 cho chủ trì địa kỹ thuật | BH01 ở E1 vẫn 98,600 m, BH02 vẫn 99,000 m. Tách bài thử khác dùng thông số móng 98,400 m |
| [P101 đổi mã P201](room-openings.md) theo PT-P101 | Chiều mở D01 khác mặt đứng. D02 ghi 850 thay cho 900 mm. Ô T01 rộng 1.192 mm tại đỉnh, cần 1.206 mm. Đề nghị kiến trúc và nội thất rà A-01 ở AV-01 và EV-01 | P102, D03, T02 và A-02 không đổi. Sau khi nhận trích đo sửa, ô tủ rộng 1.208 mm, dư 2 mm |
| Cây T07 và tuyến UT-1 | Chân chiếu trên đoạn B-C cách 0,85 m. Hỏi chủ trì cảnh quan về 0,15 m còn thiếu so với quy tắc mẫu | T08 cách đầu mút C 1,20 m. Cùng hệ LOCAL-XY, chỉ tính khoảng cách ngang |

Chuyển đúng số đo và nguồn tới [bước rà Shopdrawing](design-chain.md). Lệnh `shopdrawing_package_review` giữ A-01 vì một đoạn lệch và hai RFI. A-02 vẫn đủ để trình kiểm. Sau khi nhận số liệu nhất quán, cả hai tờ đủ căn cứ chuyển người kiểm. Chưa xác nhận mốc ngoài hiện trường, phê duyệt thiết kế, gửi câu hỏi hay phát hành bản vẽ.
