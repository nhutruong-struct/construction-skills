# Chạy thử theo nghề trong bản mã nguồn

Từ thư mục gốc của repo, chọn một mã nghề trong [danh sách vị trí](../skills/vn-role-start/SKILL.md). Dùng thư mục đích mới cho mỗi lần thử. Ví dụ dưới đây chạy bằng Python đã cài trong môi trường dự án và dùng dữ liệu giả định.

```powershell
$py = '.\.venv\Scripts\python.exe'
$role = 'vn-quantity-surveyor'
& $py -B -m examples.workbench.trial --role $role --output ".qa/$role-mau"
& $py -B -m examples.workbench.proof --role $role --output ".qa/$role-kiem"
```

Mở `review.csv`, `result.json` và `review.xlsx` nếu có trong thư mục mẫu. Đối chiếu `checks.json` và `return.json` trong thư mục kiểm theo [sáu tình huống](professional-acceptance.md). Giữ riêng đầu ra từng lần. Không đưa kết quả giả định vào hồ sơ thật.

Để phát lại [mẫu thống kê cốt thép](revit-bbs.md), chạy `& $py -B -m examples.lots.bbs_review`. Khi so hai bản trích được phép dùng, thêm `--pair A.json B.json` sau khi kiểm nguồn và phạm vi từng bản.
