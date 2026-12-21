# ZiQuiKaAt FujiOS · SD → 7 bank · host checkpoint

Bridge mới, không phải công cụ kiểm thẻ hay trình khôi phục USB. Code chuyển đúng dữ liệu từ hai tệp ZQF1 do packer của dự án tạo thành một bộ C1–C7 có kiểu rõ ràng. Chỉ hỗ trợ bộ nhận mô phỏng.

- Hợp đồng lưu trữ: thư mục dữ liệu độc lập với DCIM, hai tệp recipe-a.zqf / recipe-b.zqf; đọc đúng snapshot đã kiểm CRC và chọn thế hệ cùng lượt, không đọc lại theo tên sau kiểm tra. Không đụng vào dữ liệu ảnh. CRC không phải chứng thực. Dùng duy nhất vùng đã được tin cậy, không để tiến trình khác sửa thư mục đang đọc.
- Map 7 ID riêng sang C1–C7; ID không cần liền nhau. Tự chọn bank tương ứng khi store có desired ID hợp lệ; nếu không có, giữ bank hiện tại. Không áp một phần khi thiếu ID/stale format/conflict.
- Mỗi bank giữ mode, Kelvin và R/B riêng. Với hai bank cùng AUTO và R/B khác, bộ nhận khai báo chỉ WB dùng chung bị chặn trước đọc/ghi; nếu khai có hỗ trợ nhưng gom hai bank, đọc lại cả bộ phải phát hiện sai và hoàn trạng thái cũ.
- Hợp đồng bộ nhận: khóa cả phiên, đọc đủ 7 bank + bank hoạt động, kiểm tra trạng thái kỳ vọng trong lần ghi, ghi không chạm phần ngoài phạm vi, xác minh lại tất cả. Nếu chưa biết trạng thái, không ghi đè để đoán; một phiên không chắc chắn bị khóa. Chưa có bền vững native hay khóa giữa các tiến trình được nghiệm thu.
- Không có camera adapter, giao thức USB, trình nạp, executable firmware, hoặc code can thiệp ảnh/thẻ. Work checkout và dữ liệu người dùng không bị ghi.

Kiểm trên JUNSU: `python -B -m unittest discover -s tests -p test_sd_bank_bridge.py -v` (20 ca). Fixtures dùng packer thật: điều kiện hai AUTO khác R/B, Kelvin 5000K, ID rời, mất WB giả lập sau restart, giữ DCIM, bản SD mới ghi dở, lỗi atomic apply, rollback và lock. Tất cả backup/thẻ/ảnh ở đây là dữ liệu giả lập.

## Mốc nghiệm thu phần cứng còn thiếu

Chỉ khi có cơ chế được hỗ trợ cho đúng X100F 2.12 để chạy phần ứng dụng, đọc dữ liệu ZQF1 trên thẻ và điều khiển/đọc đủ 7 bank, kể cả WB riêng trong cùng một mode. Khi đó cần đo cùng một phiên: bật stock bình thường, chụp thật để chứng minh DCIM vẫn dùng được trên cùng thẻ, dùng C1/C2 cùng AUTO nhưng R/B khác, khởi động lại có xác nhận, đọc hết 7 bank, đối chiếu ảnh mới và chứng minh quay lại stock không thay đổi firmware. Không chạy thử các bước đó với checkpoint này.
