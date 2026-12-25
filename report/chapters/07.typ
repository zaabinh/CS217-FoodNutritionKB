#import "../core/khoi.typ": *

= CÀI ĐẶT VÀ SẢN PHẨM

== Công nghệ và quy mô

Phần lõi viết bằng Python 3.10 trở lên và *chỉ dùng thư viện chuẩn*, nên chạy được trên máy sạch không cần cài thêm gì. Giao diện web dùng Streamlit. Toàn bộ mã nguồn Python, gồm lõi, giao diện, đánh giá, công cụ và kiểm thử, khoảng 13.000 dòng.

== Kiến trúc phần mềm <sec:kien-truc>

#khung(16.6, 9.3, {
  let lop(y, h, ten_lop, mau) = {
    place(top + left, dx: 0cm, dy: y * 1cm, rect(width: 16.6cm, height: h * 1cm, fill: mau, stroke: 0.5pt + luma(180), radius: 4pt))
    place(top + left, dx: 0.15cm, dy: (y + 0.1) * 1cm, block(width: 2.5cm, height: (h - 0.2) * 1cm, align(horizon, text(size: 9.5pt, weight: "bold", ten_lop))))
  }
  lop(0, 1.6, [Giao diện], nen-la)
  lop(1.9, 1.6, [Dịch vụ], nen-xanh)
  lop(3.8, 1.6, [Suy diễn], nen-xanh)
  lop(5.7, 1.6, [Tri thức], nen-vang)
  lop(7.6, 1.6, [Thu nạp, kiểm tra], nen-xam)
  let hang(y, ..ten-khoi) = for (i, t) in ten-khoi.pos().enumerate() { o(2.8 + i * 3.45, y + 0.25, 3.2, 1.1, t.at(0), phu: t.at(1), co: 9.5pt) }
  hang(0, ([Web], [`streamlit_app.py`, `ui/`]), ([Dòng lệnh], [`consult.py`]), ([Vẽ đĩa ăn], [`ui/plate.py`]), ([Diễn giải], [`llm/` (tùy chọn)]))
  hang(1.9, ([Tư vấn], [`advisor.py`]), ([Hồ sơ], [`profile.py`]), ([Lập thực đơn], [`menu_planning.py`]), ([Dữ kiện], [`brief.py`]))
  hang(3.8, ([Suy diễn tiến], [`engine.py`]), ([Suy diễn lùi], [`backward.py`]), ([Tìm kiếm chùm], [`search.py`]), ([Giải thích], [`explain.py`]))
  hang(5.7, ([Khái niệm], [`concepts.json`]), ([Quan hệ], [`relations.json`]), ([Sự kiện], [`facts*.json`]), ([Luật], [`rules.json`]))
  hang(7.6, ([Nạp dữ liệu], [`import_dataset.py`]), ([Kiểm tra CSTT], [`validate_kb.py`]), ([Kiểm tra luật], [`rulebase/`]), ([Ngôn ngữ luật], [`rule_dsl.py`]))
}, cap: [Kiến trúc phân lớp của hệ thống; lớp trên chỉ gọi xuống lớp dưới]) <fig:kien-truc>

Bốn nguyên tắc thiết kế:

+ *Tách tri thức khỏi chương trình.* Mã nguồn không chứa tên thực phẩm, dị nguyên, ngưỡng hay công thức dinh dưỡng.
+ *Tìm kiếm đề xuất, luật quyết định.* Mọi thực đơn đều qua bộ suy diễn trước khi hiển thị.
+ *Cơ sở tri thức chỉ đọc khi chạy.* Hai phiên không ảnh hưởng lẫn nhau; hồ sơ người dùng không được ghi xuống đĩa.
+ *Giao diện không chứa lô-gíc.* Web và dòng lệnh cùng gọi một lớp dịch vụ, nên luôn cho cùng kết quả.

Một điểm nhỏ nhưng quan trọng ở lớp hồ sơ là phân biệt `"allergies": []` (xác nhận không dị ứng) với `"allergies": null` (chưa khai báo). Nếu giao diện tự điền danh sách rỗng khi người dùng bỏ qua câu hỏi, toàn bộ cơ chế ba giá trị phía dưới sẽ mất tác dụng.

== Giao diện web <sec:giao-dien>

Ứng dụng mang tên *Cơm ngày 3 bữa*. Người dùng đi qua ba bước nhập hồ sơ rồi tới trang kết quả. Ở mỗi bước, bảng bên phải cho thấy *ngay lập tức* câu trả lời ảnh hưởng thế nào tới kết quả.

=== Ba bước nhập hồ sơ

#hinh("ui_buoc1.png", width: 88%, vien: true, cap: [Bước 1: thông tin cơ bản; nhu cầu năng lượng cập nhật theo mức vận động]) <fig:ui1>

Ở bước 1 (@fig:ui1), cân nặng và chiều cao không bắt buộc. Khi bỏ trống, màn hình ghi rõ con số đang tính theo người mẫu của Bộ Y tế.

#hinh("ui_buoc2.png", width: 88%, vien: true, cap: [Bước 2: kiểu ăn, dị ứng, món cần tránh; món bị loại mờ đi trên "bàn ăn" 421 món]) <fig:ui2>

Ở bước 2 (@fig:ui2), chọn dị ứng sữa thì số món còn dùng được giảm từ 421 xuống 152. Câu dị ứng có riêng lựa chọn *Mình chưa chắc*, khác với *Không dị ứng*.

#hinh("ui_buoc3.png", width: 78%, vien: true, cap: [Bước 3: mục tiêu, sở thích; ba món đứng đầu theo mục tiêu đang chọn]) <fig:ui3>

=== Trang kết quả

#hinh("ui_thuc_don.png", width: 64%, vien: true, cap: [Trang kết quả của Nam: ba bữa, năng lượng, cân đối chất và lý do chọn]) <fig:ui-ket-qua>

Trang kết quả (@fig:ui-ket-qua) hiển thị ba thực đơn để chọn. Mỗi bữa là một khối màu có bề ngang tỷ lệ với năng lượng của bữa. Phía dưới là ba phần không lặp nhau: *Thực đơn này cho bạn gì* (thực phẩm nào cho chất nào), *Cân đối chất* (gam và tỷ lệ so với khoảng khuyến nghị) và *Vì sao hệ thống chọn*. Hình đĩa ăn được vẽ từ chính nguyên liệu và số gam trong công thức, vì bộ dữ liệu không có ảnh.

#hinh("ui_suy_luan.png", width: 92%, vien: true, cap: [Công tắc "Xem suy luận": luật tính nhu cầu, số món qua từng bước và bảng so các thực đơn]) <fig:ui-suy-luan>

=== Xem chi tiết và hỏi lại

#hinh("ui_chi_tiet_mon.png", width: 74%, vien: true, cap: [Chi tiết một món bị loại: lý do, món thay thế, nguyên liệu gây ra và chuỗi suy luận]) <fig:ui-chi-tiet>

Trong cửa sổ chi tiết (@fig:ui-chi-tiet), nguyên liệu khiến món bị loại được tô đỏ, kèm món thay thế cùng loại mà người dùng ăn được. Trang *Tất cả món* (@fig:ui-tat-ca) cho xem cả món bị loại, vì biết *vì sao không* cũng quan trọng như biết *nên ăn gì*.

#hinh("ui_tat_ca_mon.png", width: 84%, vien: true, cap: [Trang Tất cả món, nhóm bị loại, kèm lý do dưới từng món]) <fig:ui-tat-ca>

#hinh("ui_hoi_lai.png", width: 72%, vien: true, cap: [Câu hỏi lại do suy diễn lùi chọn, khi người dùng chưa khai dị ứng]) <fig:ui-hoi>

== Giao diện dòng lệnh

Mọi chức năng đều có ở dòng lệnh, tiện cho kiểm thử và trình bày. Kết quả thật với hồ sơ thuần chay, mục tiêu đủ chất xơ:

#ma[```text
$ python src/consult.py examples/profiles/vegan_active.json --plan

Hồ sơ: Hà
Mục tiêu năng lượng ước tính: 2340 kcal/ngày
Tính theo người mẫu của Bộ Y tế: nữ 20–29 tuổi, 53 kg, 158.8 cm.

Thực đơn 1: 2501 kcal, 107% mục tiêu
  Bữa sáng    902 kcal  Xôi xéo (x2) + Xoài
  Bữa trưa    926 kcal  Đậu lăng, khoai tây và cà rốt (x2) + Giá đỗ luộc + Trái bơ
  Bữa tối     672 kcal  Salad đậu gà, dưa leo, cà chua (x2) + Quýt
      R16: đủ năng lượng
      R07: Chất xơ tổng 86.6 g, đủ mức cần 25 g
      R14: có 5/5 nhóm thực phẩm
      R17: tỷ lệ năng lượng: Protein 15.4%, Lipid tổng 20.1%, Carbohydrate 64.6%
```]

Kết quả này cũng cho thấy một hạn chế: 86,6 g chất xơ vượt xa mức cần 25 g. Nguồn của Bộ Y tế không nêu giới hạn tối đa cho chất xơ nên luật R22 để trống cận trên. Đây là chỗ tri thức còn thiếu, được nêu lại ở @sec:han-che.

== Kiểm thử và tích hợp liên tục <sec:kiem-thu>

Bộ kiểm thử có *313 ca*, chạy tự động trên mọi pull request với Python 3.10 và 3.12. Lần chạy ngày 25/12/2026 trên bản cuối: 313/313 đạt, trong 445,5 giây.

#bang((3.9cm, 1fr), (left, left), ([Nhóm], [Nội dung kiểm thử]),
  [Cơ sở tri thức], [Từng loại lỗi của bộ kiểm tra; quy trình nhập dữ liệu; dữ liệu trong `kb/` đúng là kết quả sinh từ `data/`],
  [Suy diễn tiến], [Từng luật và trường hợp biên; 14 ca đặc tả TC01–TC14 (@sec:pl-tc); thêm luật bằng JSON không sửa mã],
  [Suy diễn lùi], [So với suy diễn tiến trên 30 hồ sơ bị xóa bớt thông tin, mỗi hồ sơ 421 món],
  [Lập thực đơn], [So với vét cạn trên 50 bài toán nhỏ; 120 hồ sơ ngẫu nhiên: không vi phạm, không lặp món, đúng bữa],
  [Tập luật], [So bao đóng với bộ suy diễn trên 60 hồ sơ; luật sinh ngẫu nhiên bị báo thừa thì đúng là không đổi kết quả],
  [LLM], [Dùng máy chủ giả: 12 kiểu trục trặc của API; số đo không bị gửi đi; khóa không lộ trong thông báo],
  [Đánh giá, giao diện], [Bộ chấm độc lập; các màn hình và luồng nhập liệu],
  cap: [Nội dung của bộ kiểm thử], size: 10pt) <tab:kiem-thu>

Cách kiểm thử chủ đạo là *đối chiếu hai cách tính độc lập*: tìm kiếm so với vét cạn, suy diễn lùi so với suy diễn tiến, bao đóng so với bộ suy diễn, bộ chấm so với hệ thống. Cách này bắt được lỗi mà kiểm thử từng ca đơn lẻ dễ bỏ qua, vì người viết ca kiểm thử không phải đoán trước lỗi nằm ở đâu.

== Mở rộng cơ sở tri thức

- *Thêm món:* đưa món vào `data/`, chạy lệnh dựng. Công cụ chỉ rõ dòng nào thiếu gì và cách sửa; còn lỗi thì không ghi.
- *Thêm luật:* viết luật ra tệp JSON, chạy `check_rules.py --rule` để biết luật có mâu thuẫn, tạo vòng lặp hay thừa, và làm đổi trạng thái bao nhiêu ứng viên trên các hồ sơ mẫu, rồi mới đưa vào `rules.json`.
- *Đổi ngưỡng:* sửa một con số trong JSON, ví dụ ngưỡng BMI của R12 hoặc bảng năng lượng của R10.
- *Thêm loại hành động mới:* trường hợp duy nhất cần sửa mã, gồm một hàm xử lý và một dòng khai báo.
