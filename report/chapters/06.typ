#import "../core/khoi.typ": *

= GIẢI THÍCH VÀ KẾT HỢP MÔ HÌNH NGÔN NGỮ

== Ba mức giải thích

Không phải ai cũng cần cùng một kiểu giải thích. Người dùng muốn biết món này cho mình cái gì; người kiểm tra muốn thấy luật và sự kiện. Hệ thống vì vậy có ba mức, cùng sinh ra từ một vết suy diễn.

#bang((2.8cm, 1fr, 1.3fr), (left, left, left), ([Mức], [Dành cho], [Ví dụ với hồ sơ của Nam]),
  [Vết suy diễn], [Người kiểm tra, giảng viên, nhóm phát triển], [R01; `allergic_to(…, allergen_milk)`; `contains_allergen(food_hat_nem, allergen_milk)` \[`dataset_04368`\]; hạt nêm → canh bí ngòi quấn tôm],
  [Câu theo khuôn], [Người dùng, luôn có sẵn], [Món có chứa sữa, chất bạn dị ứng (Hạt nêm). Cùng là canh, bạn ăn được: Canh chua măng; Canh cua khổ qua.],
  [Lời kể bằng LLM], [Người dùng, khi bấm nút yêu cầu], [Tôm là nguồn đạm chính, thêm thịt heo góp đạm giúp xây dựng và tái tạo mô như cơ bắp…],
  cap: [Ba mức giải thích], size: 9.5pt) <tab:ba-muc>

== Vai trò của mô hình ngôn ngữ

Nguyên tắc: *LLM đứng ngoài suy diễn*. Mô hình không chọn món, không xét dị ứng, không tính toán. Nó nhận các kết luận đã có và kể lại thành đoạn văn dễ đọc. Bản đầu tiên của phần này cho mô hình đọc lại số kcal và phần trăm; khi dùng thử, nhóm thấy lời văn chỉ lặp lại những gì màn hình đã hiện. Từ đó nhóm đổi yêu cầu: lời kể phải nói điều mà con số không nói, tức là *thực phẩm nào cho chất gì, chất đó giúp gì, rau và trái cây bổ sung thêm gì*.

#khung(16.6, 5.6, {
  o(0, 1.2, 2.8, 1.4, [Bộ suy diễn], phu: [kết luận, vết], nen: nen-xanh)
  o(3.9, 1.2, 3.0, 1.4, [Dữ kiện có mã], phu: [không có con số], nen: nen-vang)
  o(8.0, 1.2, 2.7, 1.4, [LLM], phu: [viết từng câu, dẫn mã], nen: white, net: "dashed")
  o(11.8, 1.2, 2.6, 1.4, [Đối chiếu], phu: [từng mệnh đề], nen: nen-xanh)
  o(14.0, 4.0, 2.6, 1.3, [Người dùng], nen: nen-la)
  o(8.0, 4.0, 2.7, 1.3, [Lời theo khuôn], phu: [dự phòng], nen: nen-vang)
  ten(((2.8, 1.9), (3.9, 1.9)))
  ten(((6.9, 1.9), (8.0, 1.9)))
  ten(((10.7, 1.9), (11.8, 1.9)))
  ten(((13.1, 1.2), (13.1, 0.5), (9.35, 0.5), (9.35, 1.2)), mau: rgb("#b91c1c")); chu(9.6, 0.0, [sai lần 1: trả lại kèm danh sách lỗi], w: 5.6, al: left)
  ten(((13.9, 2.6), (13.9, 3.3), (15.3, 3.3), (15.3, 4.0))); chu(14.5, 2.75, [đạt], w: 1.2)
  ten(((12.4, 2.6), (12.4, 4.65), (10.7, 4.65)), mau: rgb("#b91c1c")); chu(9.6, 2.95, [sai lần 2, mất mạng, \ hết hạn mức], w: 2.7, al: right)
  ten(((9.35, 5.3), (9.35, 5.5), (14.9, 5.5), (14.9, 5.3)))
  ten(((5.4, 2.6), (5.4, 4.65), (8.0, 4.65)))
}, cap: [Quy trình diễn giải bằng LLM với ba lớp kiểm soát]) <fig:llm>

== Lớp 1: Giới hạn đầu vào

Mô hình chỉ nhận một danh sách dữ kiện ngắn, mỗi dữ kiện có mã và mã luật. *Không dữ kiện nào chứa con số*. @tab:du-kien là dữ kiện của thực đơn đứng đầu của Nam (trích).

#bang((3.6cm, 1fr, 1.7cm), (left, left, center), ([Mã], [Nội dung], [Luật]),
  [`source_protein`], [Đạm chủ yếu đến từ tôm, thêm từ thịt heo.], [R06],
  [`goal`], [Mục tiêu tăng cơ; lượng đạm trong ngày đã đủ.], [R07],
  [`source_carbohydrate`], [Bột đường nhiều nhất từ củ dong, cơm, bánh tráng.], [R06],
  [`energy`], [Năng lượng cả ngày vừa đủ.], [R15],
  [`vegetables`], [Rau củ có bông cải xanh, xà lách, dưa leo.], [R14],
  [`likes`], [Có thứ bạn thích: Tôm.], [R08],
  [`allergy`], [Các món không chứa sữa, chất bạn dị ứng.], [R01, R02],
  cap: [Trích dữ kiện gửi cho mô hình (rút gọn)], size: 10pt) <tab:du-kien>

*Tính "thực phẩm nào cho chất nào".* Đóng góp của thực phẩm $f$ vào chất $n$ là $g_f dot p dot v(f, n)$ chia cho tổng của cả thực đơn. Thực phẩm góp từ 10% trở lên mới được nêu, tối đa ba; đứng đầu với từ một nửa trở lên thì viết "chủ yếu đến từ", ít hơn thì viết "đến nhiều nhất từ". Nếu có thực phẩm chưa rõ số liệu về chất đó thì chỉ viết "có nhiều trong", vì chưa chắc ai đứng đầu.

*Công dụng của chất* lấy từ thuộc tính `purpose` của khái niệm `nutrient`, dẫn từ tài liệu của Bộ Y tế @byt2016rda. Mô hình không được thêm công dụng khác.

*Tin không vui là bắt buộc.* Thiếu năng lượng, chưa đạt mục tiêu, thiếu nhóm thực phẩm, có thứ người dùng không thích: mô hình phải nhắc tới, bỏ sót thì cả đoạn bị trả lại.

== Lớp 2: Đối chiếu đầu ra

Mô hình phải trả về từng câu kèm mã các dữ kiện đã dùng, theo khuôn JSON định sẵn. Bộ đối chiếu tách câu thành mệnh đề và kiểm từng mệnh đề với đúng dữ kiện được dẫn.

#bang((1fr, 1fr), (left, left), ([Lỗi bị bắt], [Ví dụ]),
  [Có con số], ["khoảng 2.600 kcal"],
  [Gán thực phẩm cho nhầm chất], ["cơm cho bạn nhiều đạm" khi đạm đến từ tôm],
  [Lấy tên món làm bằng chứng về chất], ["cà rốt cho nhiều đạm" chỉ vì món tên là "Đậu lăng, khoai tây và cà rốt"],
  [Nêu tên không có trong dữ kiện], ["bữa trưa có thịt bò"],
  [Đổi hướng so sánh], ["đạm cao hơn mức cần" khi đang vừa đủ],
  [Nói ngược về dị ứng hoặc sự phù hợp], ["món này không chứa sữa" khi có chứa],
  [Công dụng ngoài CSTT, nói về bệnh, thuốc, hứa an toàn], ["tốt cho tim mạch"],
  [Bỏ sót dữ kiện bắt buộc], [Không nhắc rằng thực đơn thiếu năng lượng],
  cap: [Các lỗi được bộ đối chiếu phát hiện], size: 10pt) <tab:loi-llm>

#hop([Ví dụ bản nháp bị trả lại.], [
Với thực đơn thứ ba của Nam, mô hình viết: _"Tôm trong các món gỏi cuốn, trộn bông cải, salad cam và xào mắm ruốc cung cấp đạm…"_ Cụm _mắm ruốc_ không có trong dữ kiện mà câu này dẫn, nên câu bị trả lại. Lần viết thứ hai đạt.
], mau: nen-do)

== Lớp 3: Phương án dự phòng

Sai hai lần, mất mạng, hết hạn mức, khóa API không đúng hoặc không có khóa: hệ thống dùng câu theo khuôn sinh từ cùng danh sách dữ kiện. Người dùng luôn có lời giải thích; LLM là phần tùy chọn, tắt đi thì mọi chức năng khác vẫn chạy.

#hop([Lời kể cho thực đơn đứng đầu của Nam, đạt ngay lần đầu.], [
_Tôm là nguồn đạm chính, thêm thịt heo góp đạm giúp xây dựng và tái tạo mô như cơ bắp; lượng đạm trong ngày đã đủ cho mục tiêu tăng cơ. Củ dong, cơm và bánh tráng cung cấp phần lớn bột đường, nguồn năng lượng chính, còn năng lượng cả ngày vừa đủ so với mức khuyến nghị._

_Củ dong còn có nhiều chất xơ hỗ trợ tiêu hóa; bông cải xanh, xà lách và dưa leo góp phần rau củ, còn thanh long, cam và nhãn bổ sung trái cây. Bạn cũng có tôm mình thích, và các món không chứa sữa mà bạn dị ứng._
], mau: nen-la)

== Kết quả chạy thử

Ngày 20/12/2026, nhóm chạy thật với mô hình `gpt-6-luna` trên 20 lời giải thích của 5 hồ sơ mẫu: *17 lời đạt ngay lần đầu, 3 lời đạt sau khi viết lại, không lời nào phải dùng phương án dự phòng*; trung bình 2,0 giây mỗi lời. Cỡ mẫu 20 đủ để thấy quy trình hoạt động, chưa đủ để ước lượng tỷ lệ lỗi.

== Quyền riêng tư

Chỉ khi người dùng bấm nút, hệ thống mới gửi dữ liệu ra ngoài. Nội dung gửi gồm dị ứng, thứ cần tránh, kiểu ăn, mục tiêu, sở thích và tên món, kèm yêu cầu không lưu lại. *Tên, tuổi, cân nặng và chiều cao không được gửi*. Khóa API đặt trong tệp `.env` không đưa lên Git và không bao giờ được in ra.

== Giới hạn

Bộ đối chiếu so chữ, không hiểu nghĩa. Nó có thể trả lại oan một câu đúng nhưng diễn đạt lạ; khi đó người dùng thấy câu theo khuôn, vẫn đúng nhưng khô hơn. Ngược lại, một câu không có tên riêng, con số hay từ so sánh, như "bữa tối khá nhẹ nhàng", sẽ lọt qua. Vì các kết luận quan trọng (loại món, mức năng lượng) luôn hiển thị riêng từ bộ suy diễn, lỗi loại này chỉ ảnh hưởng tới lời văn.
