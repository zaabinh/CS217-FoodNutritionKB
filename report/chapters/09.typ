#import "../core/khoi.typ": *

= KẾT LUẬN VÀ HƯỚNG PHÁT TRIỂN

== Kết quả đạt được

Đồ án đã xây dựng một hệ cơ sở tri thức hoàn chỉnh cho bài toán tư vấn dinh dưỡng và gợi ý thực đơn, từ thu thập tri thức tới sản phẩm dùng được. @tab:doi-chieu đối chiếu với các mục tiêu ở @sec:muc-tieu.

#bang((1fr, 1.5fr), (left, left), ([Mục tiêu], [Kết quả]),
  [Thu thập tri thức có nguồn, đủ lớn], [421 món, 354 thực phẩm, 2.124 bản ghi hàm lượng, 30 nguồn; mọi giả định đều được khai báo],
  [Mô hình biểu diễn tách khỏi chương trình], [Bộ năm $K = (C, A, "Rel", F, R)$, ngữ nghĩa ba giá trị; thêm luật cùng loại không phải sửa mã],
  [Tập luật nhất quán], [22 luật, 47 nhánh; kiểm tra bằng bao đóng không có phát hiện nào; có công cụ thử luật mới],
  [Lập thực đơn an toàn], [Tìm kiếm đề xuất, luật quyết định; 0 vi phạm trên 300 hồ sơ; trung vị 1,3 giây],
  [Giải thích được mọi kết luận], [Ba mức giải thích; LLM kể lại có đối chiếu, 20/20 lời đạt trong tối đa hai lượt],
  [Có giao diện và đánh giá định lượng], [Ứng dụng web và dòng lệnh; 23/23 thực đơn dùng được ngay so với 15/23 của giải pháp chỉ dùng LLM],
  cap: [Đối chiếu kết quả với mục tiêu], size: 10pt) <tab:doi-chieu>

== Bài học rút ra

- *"Không biết" phải là một giá trị trong mô hình.* Đây là quyết định sớm nhất và có ảnh hưởng nhất. Nó đi xuyên suốt từ thuộc tính `allergen_status`, qua luật R05, tới nút *Mình chưa chắc* trên giao diện.
- *"Càng nhiều càng tốt" hiếm khi đúng trong dinh dưỡng.* Thực đơn 7.934 mg canxi là kết quả đúng của một luật sai. Lỗi chỉ lộ ra khi dữ liệu đủ lớn, nên cần chạy thử trên dữ liệu thật chứ không chỉ trên ca mẫu.
- *Đánh giá độc lập tìm ra lỗi mà kiểm thử không thấy.* Lỗi hạt nêm nấu từ thịt heo nằm ở dữ liệu; toàn bộ kiểm thử lúc đó đều đạt mà vẫn không phát hiện được.
- *Nên kiểm chứng cả những thiết kế mình tin là đúng.* Thí nghiệm cắt bỏ cho thấy một trong hai kỹ thuật cắt chùm không đóng góp như nhóm nghĩ.
- *LLM dùng tốt nhất khi có ranh giới rõ.* Cho mô hình ít thông tin hơn, và kiểm tra những gì nó viết, tốt hơn là tin vào câu lệnh.

== Hạn chế <sec:han-che>

#block(sticky: true)[*Về tri thức*]
- Món chay còn ít: 86 món chay, 59 món thuần chay, trong đó chỉ một món mặn chay ăn với cơm, nên thực đơn chay hay lặp lại vài món.
- 38 thực phẩm chưa rõ dị nguyên, chủ yếu là gia vị và đồ chế biến sẵn chưa tra được nhãn.
- Kết quả phụ thuộc vào giả định coi mọi loại hạt nêm như một nhãn cụ thể.
- Chưa có cận trên cho chất xơ; chưa xét natri, đường và vi chất.
- Nguồn dùng bản khuyến nghị 2016 của Bộ Y tế; công thức Mifflin–St Jeor không lập riêng cho người Việt Nam.

#block(sticky: true)[*Về thuật giải*]
- Tìm kiếm chùm không bảo đảm tối ưu.
- Khẩu phần nhân nguyên cả món, chưa chỉnh từng nguyên liệu, nên đôi khi cho khẩu phần lớn như 2,5 phần gỏi cuốn.
- Ba thực đơn đề xuất nhiều khi khá giống nhau: 60% hồ sơ có hai thực đơn chỉ khác nhau từ 2 đến 4 món.
- Chưa có bữa phụ, giá tiền, thời gian nấu và thực đơn nhiều ngày.

#block(sticky: true)[*Về đánh giá*]
- Chưa có chuyên gia dinh dưỡng duyệt luật và dữ liệu; chưa thử với người dùng thật.
- So sánh với LLM có cỡ mẫu nhỏ, một mô hình, một lượt chạy.

== Hướng phát triển

+ *Mở rộng tri thức:* bổ sung món chay, tra nhãn các sản phẩm còn thiếu, tách hạt nêm theo từng nhãn hàng, thêm natri và giới hạn trên cho chất xơ; cập nhật khi Bộ Y tế công bố đủ bản khuyến nghị mới.
+ *Thực đơn nhiều ngày:* thêm bữa phụ, giá tiền, thời gian nấu và tận dụng nguyên liệu giữa các ngày; ràng buộc cân đối theo tuần thay vì theo ngày.
+ *Đa dạng hóa đề xuất:* đưa mức khác nhau giữa các thực đơn vào bước chọn 40 thực đơn cuối, thay vì chỉ lọc sau.
+ *Dùng LLM để thu nạp tri thức:* cho mô hình đọc nhãn sản phẩm và đề xuất sự kiện, người duyệt xác nhận, rồi mới vào cơ sở tri thức. Đây là chiều ngược lại của vai trò hiện tại, và vẫn giữ nguyên tắc mô hình không tự quyết định.
+ *Nhập hồ sơ bằng câu tự nhiên* và thử luật mới ngay trên giao diện.
+ *Đánh giá với chuyên gia và người dùng thật*, đo cả mức hài lòng lẫn khả năng ăn theo thực đơn.
