---
name: bim-requirements-trace
description: "Dùng khi bên thuê cần đánh giá yêu cầu trao đổi thông tin, tiêu chí thí điểm và bằng chứng theo mốc."
license: MIT
metadata:
  version: "0.36.0"
  domain: coordination
  locale: vi-VN
---

# Ma trận yêu cầu BIM và bằng chứng giao nộp

> Đối chiếu ma trận yêu cầu BIM với bằng chứng giao nộp đúng phiên bản.

Lập một dòng cho từng yêu cầu của bên thuê, kể cả dòng chưa nhận được sản phẩm. Chốt người sử dụng cuối, mục tiêu, mốc, phạm vi, định dạng, phiên bản và bằng chứng cần có. Một biên bản cho nhiều yêu cầu phải chỉ ra phần đáp ứng của từng dòng.

Chọn một khu vực để thử nhập bảng tài sản, truy dòng BOQ hoặc kiểm mô hình liên bộ môn theo mục đích thực tế. Tách sai phiên bản, thiếu kiểm chứng và tiêu chí chưa rõ. Giao chủ đầu tư ma trận còn thiếu, phương án thí điểm và danh sách quyết định có đầu mối và hạn. Không suy việc nhận tệp đồng nghĩa chấp thuận nội dung.

## Lệnh Hub

- `bim_requirements_trace` · Lấy yêu cầu của bên thuê làm gốc, ghép theo mốc và lần sửa. Trình cả yêu cầu không có tệp.

Chỉ dùng nguồn đã được phép đọc trong cùng dự án. Đọc các dòng cần xử lý bằng `read_report` với `report_id`. Mở `result_id` để xem số liệu và nguồn đầy đủ, `csv_id` để đối chiếu từng dòng hoặc `workbook_id` nếu có Excel. Kết quả là bản nháp chờ người kiểm.

## R35 · Đo mức đáp ứng yêu cầu theo danh mục tài sản độc lập

Với `bim_requirements_trace`, dùng `source_id` trỏ bản kê `review-r35-v1` của `vn-bim-consultant`. Kiểm quyền đọc, dự án, phạm vi và lần sửa của từng bảng. Nối mục tiêu, mã yêu cầu, mốc, danh mục tài sản do bên thuê cấp, phiên bản dữ liệu bàn giao, trường bắt buộc và ngưỡng thí điểm. Đối chiếu từng mã kể cả tài sản vắng khỏi tệp nhận.

Bộ nguồn mẫu gồm `requirements`, `register`, `delivery`, `exceptions`, `rule_evidence`.

Danh mục độc lập 50 thiết bị. Có 47 hợp lệ là 94%, chưa đạt mức mẫu 95%. Đủ 48 là 96%. Dòng trùng không tăng tử số. Không có danh mục độc lập thì chưa công bố tỷ lệ.

Giao ma trận yêu cầu, danh sách tài sản còn thiếu và phương án thí điểm cho đại diện chủ đầu tư và bộ phận vận hành. Ghi rõ ai xác nhận tiêu chí. Đọc `evidence_rows` để tìm mã và vị trí từng dòng đã dùng. Nếu có hồ sơ bị trả, giữ bản cũ để người nhận kiểm tra lại.
