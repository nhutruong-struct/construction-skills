# Kiểm tra 12 tường IFC4 bằng IDS 1.0

[Mô hình tổng hợp](walls.ifc) chứa 12 tường trên một tầng. [Quy tắc W01](walls.ids) yêu cầu `Pset_WallCommon.FireRating` có giá trị kiểu `IfcLabel` và khác chuỗi rỗng. Mười tường có nhãn thử `DEMO`, tường 11 thiếu thuộc tính, tường 12 có chuỗi rỗng.

### Chạy từ thư mục gốc

Trong môi trường Python ảo riêng, dùng các phiên bản đã thử trên Python 3.13.

```shell
python -m pip install ifcopenshell==0.8.5 ifctester==0.8.5 xmlschema==4.3.2
python examples/openbim/check.py -v
```

**Kỳ vọng** — Kiểm thử trả `OK` khi IfcTester phát hiện đúng hai lỗi. Kết quả của mô hình là `checked=12`, `failed=2`, `skipped=0`, `verdict=fail`. Script đối chiếu từng GlobalId và nguyên nhân với [trang báo cáo](../ids-page.json), sau đó so sánh tổng với [kết quả mẫu của skill](../../skills/ifc-ids-check/examples/case.json).

Script dùng IfcOpenShell kiểm tra cấu trúc IFC cơ bản và đọc XSD cục bộ đi kèm IfcTester. Bản 0.8.5 bỏ qua `identifier` khi tạo đối tượng specification nên script lấy mã W01 trực tiếp từ dữ liệu XML đã thẩm định. Mô hình chỉ có dữ liệu thuộc tính, không có hình học. Ca này không kiểm tra toàn bộ quy tắc EXPRESS, kết nối MCP hay khả năng chịu lửa thực tế.

### Thử thêm trên mô hình có hình học

[Hướng dẫn kiểm thử tệp](../../docs/file-workers.md) có lệnh đăng ký mẫu, kiểm mã phân loại, đo va chạm, đối chiếu khối lượng, tạo BCF có duyệt và sửa lớp DXF trên bản sao. Các tệp `legacy.ifc`, `geometry.ifc`, `revised.ifc` và `infra.ifc` là những biến thể tổng hợp của cùng một dự án. Dùng riêng từng bản hoặc so sánh hai lần sửa. Chúng chia sẻ mã định danh, nên không ghép tất cả thành các bộ môn độc lập.
