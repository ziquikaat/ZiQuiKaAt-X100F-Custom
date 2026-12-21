# X100F 2.12: cổng nghiệm thu trên thân máy, 18/12/2026

**Tạm dừng đưa lên máy: chưa có ứng viên chứng minh đủ hai việc trên cùng X100F 2.12: SD boot không flash và Recipe Library đọc thẻ, áp màu để chụp.** Không chạy thêm QA máy ảo để thay thế hai bằng chứng này.

| Nguồn | Đã có | Lý do chưa chọn |
| --- | --- | --- |
| [FujiMod X100F](https://www.fujimod.com/bodies/x100f/) | Có bằng chứng thân máy đọc thẻ trong quá trình khởi động | Recipes build và bản phát hành SD trên máy chưa được xác minh tại mốc kiểm |
| [X100F XPan v2.1](https://github.com/LUJUNRU123456/x100f-xpan-mod/blob/main/README.md) | Tác giả báo RAM boot đúng 2.12; có mẫu JPEG XPan | Tính năng LUT/cấu hình C1–C7 không phải thư viện chọn động từ SD. C1–C7/WB của v2.1 còn thay đổi cài đặt lưu trong máy |
| [X100F RecipeOS](https://github.com/diamond-one/x100f-recipeos/blob/main/README.md) | Thư viện và mô phỏng menu | Không có firmware để chạy trên thân máy |
| [X-E3 Custom](https://github.com/nstarinsky/fuji-xe3-custom/blob/main/README.md) | Tác giả báo có thư viện trên X-E3 1.32 | Sai model/firmware; không dùng chéo |

Ứng viên mới phải có revision và đúng model/firmware, bằng chứng thao tác tối thiểu có thể đối chiếu và đường trở về stock. Những bản đòi sửa firmware gốc hoặc ghi flash không đạt yêu cầu. Báo cáo XPan chỉ chứng minh tính năng của XPan, không chuyển thành bằng chứng cho FujiOS. Câu hỏi về bản phù hợp đã đăng tại [FujiMod #998](https://github.com/justjake/fujimod/issues/998#issuecomment-7819685720).

Khi có ứng viên đủ điều kiện, đề nghị anh Tú duyệt lần thử đầu: dùng thẻ thử riêng, không dùng thẻ ảnh, mở thư viện trên thân máy; xem trước và chụp JPEG gốc với hai màu trên cùng cảnh, thử preset thứ 8 mà không ghi C1–C7; kiểm tra ảnh lưu được và bật nguồn thường quay về stock. Đối chiếu thêm với `X100F-APPLY-NOW-ACCEPTANCE.md`. Không chạm camera/thẻ trước khi đủ điều kiện và được duyệt.
