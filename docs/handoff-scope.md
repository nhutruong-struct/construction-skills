# Kiểm bàn giao khi lùi đợt hàng và đổi mốc đo

Chạy hai tuyến giả lập qua Hub, dùng các bảng JSON nguồn và dự án SQLite trong bộ nhớ. Kết quả giữ SHA-256 của bảng đã mở lại và xác nhận riêng ở phía nhận.

```powershell
.\.venv\Scripts\python.exe -B -m unittest tests.test_handoff_scope
.\.venv\Scripts\python.exe -B -X utf8 -c "from examples.workbench.handoff_scope import run; import json; print(json.dumps(run(), ensure_ascii=False, indent=2))"
```

## L02 · Đợt D2 qua ngày cần

R13 chạy `procurement_delivery_review` cho PO-01, dòng L01, ống PIPE-A DN100, kho K1, đơn vị m. Tồn khả dụng 60 m và D1 50 m đến trước hạn B4 ngày 15/07/2026. B4 dùng 100 m, để lại 10 m cho B5 cần 80 m ngày 20/07. Kế hoạch giữ ngày cần và thứ tự hai mũi. Chỉ D2 chuyển từ ngày 18 sang ngày 21.

R11 chạy `stock_movement_review` đọc phiếu cổng G-02 và phiếu nhập GR-02/01 cùng lô LOT-D2. Sổ kho chốt ngày 20 và mở lại ngày 24. Ngày cổng và ngày nhập chứng minh hai sự kiện riêng. GR-02 có 30 m nhập, 2 m bị giữ, 1 m đã dành nên khả dụng 27 m. Đổi mã lô ở GR-02 làm R11 giữ riêng chứng từ D2 và từ chối dùng cho đối chiếu kế hoạch. Dòng GR-09 của PO-09 vẫn đủ 10 m.

| Chỉ số | D2 đúng hạn | D2 lùi lịch |
|---|---:|---:|
| Ngày qua cổng | 18/07 | 21/07 |
| Ngày nhập GR-02 | 19/07 | 22/07 |
| D2 nhập đến ngày cần của B5 | 30 m | 0 m |
| D2 khả dụng đến ngày cần của B5 | 27 m | 0 m |
| B5 thiếu theo kế hoạch | 40 m | 70 m |
| B5 thiếu theo phiếu đã xác nhận | 43 m | 70 m |
| D2 khả dụng ngày 24/07 | 27 m | 27 m |

## L03 · BM1 đổi cao độ ở E2

R21 và R22 chạy `survey_point_compare` từ sổ đo và nhật ký trạm. Mốc BM1-E2 đổi từ 100,000 lên 100,010 m theo DC-BM1 trước đợt E2 ngày 20/07/2026. Giữ mốc E1 ngày 10/07 và các số đọc gốc. Hai chênh mia L1 là 0,500 và 0,502 m, cộng được 1,002 m. Do điểm đầu tăng 10 mm, chênh cao hai mốc giảm từ 1,000 xuống 0,990 m, sai số khép tăng từ +2 lên +12 mm. Ngưỡng của phiếu là 4 mm. P7 cùng số đọc, chênh Z từ +1 lên +11 mm. Chỉ BB-P7 cần rà theo đợt E2, hai trục X/Y vẫn +3/−2 mm và điểm `007` độc lập vẫn +1 mm theo Z.

R23 mở lại `geo_water_level_review` với đối chiếu mốc `BM1-E2` sang `B1-E2`, cùng ngày, mã BM1, hệ LOCAL-H và đơn vị m. Lần sửa A/B của khảo sát ghép R01/R02 của sổ địa kỹ thuật theo bảng đối chiếu của mẫu. R23 tính cao độ đầu ống và trừ độ sâu từng lần đọc. Giữ riêng BH01 lúc 08 giờ và 14 giờ. Nếu đầu ống vẫn viện dẫn R01 khi mốc đã là R02, chỉ hai lần đọc dùng mốc đó chờ xử lý. Sổ E1 và BH02 vẫn tính được.

| Lần đọc | Trước đổi mốc | Sau đổi mốc | Hồ sơ nhóm móng nhận |
|---|---:|---:|---|
| BH01 E2 lúc 08:00, sâu 1,400 m | 98,800 m | 98,810 m | FND-01 |
| BH01 E2 lúc 14:00, sâu 1,500 m | 98,700 m | 98,710 m | FND-02 |
| BH01 E1 lúc 08:00 | 98,600 m | 98,600 m | FND-03 |
| BH02 E2 lúc 08:00 | 99,000 m | 99,000 m | FND-04 |

Hai hồ sơ đầu tiên lệch +0,010 m khi bản M01 còn dùng số cũ. R23 kiểm lại bản M02 của nhóm móng và khớp bốn dòng. Kết quả là đối chiếu nguồn và đề nghị rà hồ sơ, không điều chỉnh mốc đo trực tiếp hay chọn cao độ thiết kế.
