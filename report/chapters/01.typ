#import "../core/khoi.typ": *

= TỔNG QUAN

== Đặt vấn đề <sec:van-de>

Lập thực đơn cho một ngày là bài toán có nhiều ràng buộc, và các ràng buộc này không ngang hàng với nhau. Dị ứng là điều kiện không được phép vi phạm dù chỉ một lần. Năng lượng và cân đối chất là điều kiện cần đạt trong một khoảng. Sở thích là điều nên có. Nếu xét bằng tay, người dùng thường gặp ba khó khăn.

*Thứ nhất, dị nguyên bị che khuất.* Trong bộ dữ liệu của đồ án, hạt nêm có mặt trong 153 trên 421 món. Nhãn của sản phẩm hạt nêm mà nhóm dùng làm căn cứ khuyến cáo người nhạy cảm với gluten, giáp xác, trứng, thủy sản, đậu nành và sữa @ajilabels. Vì vậy với người dị ứng sữa, 202 món bị loại, trong đó 139 món bị loại *chỉ do gia vị*: nguyên liệu chính của chúng không có gì liên quan đến sữa (@sec:tn1).

*Thứ hai, thiếu thông tin dễ bị hiểu thành an toàn.* Dầu hào, tương đen hay giò lụa không ghi rõ thành phần. Khi không thấy ghi chú "có đậu phộng", người dùng dễ kết luận là không có. Kết luận đó sai về mặt lô-gíc: *không biết là có* khác với *biết là không có*.

*Thứ ba, phải cân nhiều con số cùng lúc.* Một thực đơn đủ năng lượng có thể thừa béo; đổi món cho bớt béo thì lại thiếu năng lượng. Số cách ghép món rất lớn: với người dị ứng sữa trong ví dụ xuyên suốt của báo cáo, sau khi đã loại hết món không phù hợp vẫn còn khoảng $9 times 10^16$ cách chọn món và khẩu phần theo đúng khuôn ba bữa.

== Vì sao chọn hệ cơ sở tri thức

Bài toán hợp với hướng tiếp cận dựa trên tri thức vì bốn lý do.

+ *Tri thức có sẵn và phát biểu được.* Khuyến nghị dinh dưỡng, danh mục dị nguyên, định nghĩa kiểu ăn chay đều đã được các cơ quan chuyên môn công bố, và chuyển thành luật "NẾU … THÌ …" một cách tự nhiên.
+ *Kết luận phải giải thích được.* Người dùng cần biết vì sao một món bị loại. Hệ dựa trên luật lưu lại được luật và sự kiện đã dùng, nên lời giải thích chính là vết của quá trình suy luận, không phải lời biện hộ tạo ra sau.
+ *Tri thức thay đổi độc lập với chương trình.* Khi có bản khuyến nghị mới hoặc thêm món mới, chỉ cần sửa cơ sở tri thức.
+ *Yêu cầu an toàn cần bảo đảm bằng cấu trúc.* Với hệ luật, ràng buộc cứng được đặt trước mọi ưu tiên, nên không sở thích nào có thể đưa một món gây dị ứng trở lại thực đơn.

Mô hình ngôn ngữ lớn viết lời văn tự nhiên và có kiến thức rộng, nhưng có thể sinh ra nội dung nghe hợp lý mà không đúng, hiện tượng thường gọi là ảo giác @ji2023hallucination. Đồ án vì vậy không chọn một trong hai, mà *giao mỗi bên phần việc phù hợp*: tri thức và luật quyết định, mô hình ngôn ngữ diễn đạt. Chương 8 so sánh hệ thống với giải pháp giao toàn bộ công việc cho LLM.

== Phát biểu bài toán <sec:phat-bieu>

*Đầu vào* gồm hồ sơ người dùng $u$ và cơ sở tri thức $K$:
- $u$ gồm tuổi, giới tính, mức vận động, cân nặng và chiều cao (không bắt buộc), kiểu ăn, danh sách dị ứng, danh sách thực phẩm cần tránh, mục tiêu dinh dưỡng, thực phẩm thích và không thích;
- $K$ chứa tập món $D$ (421 món), mỗi món $d in D$ có công thức định lượng $"CT"(d) = {(f, g_f)}$ với $f$ là thực phẩm và $g_f$ là số gam.

*Đầu ra* là tối đa ba thực đơn $M = (B_1, B_2, B_3)$ ứng với bữa sáng, trưa, tối. Mỗi bữa là một tập cặp (món, khẩu phần): $B_i = {(d, p_d)}$. Kèm theo là lý do chọn, hoặc lý do không lập được.

*Ràng buộc và mục tiêu* xếp theo thứ tự ưu tiên giảm dần:

#bang((0.8cm, 3.1cm, 1fr, 2.9cm), (center, left, left, left), ([], [Nhóm], [Điều kiện], [Khi không đạt]),
  [1], [An toàn], [Với mọi món $d$ trong $M$ và mọi $f in "CT"(d)$: $f$ *được biết là* không chứa chất $u$ dị ứng, được biết là hợp kiểu ăn của $u$, và không nằm trong danh sách cần tránh], [Không bao giờ nới],
  [2], [Cấu trúc bữa], [Món hợp với bữa; bữa theo đúng khuôn; mỗi bữa chiếm 25–40% năng lượng ngày; không lặp món trong ngày trừ cơm trắng], [Nới khuôn khi hết món chính, có ghi chú],
  [3], [Năng lượng], [$0","9 <= E(M) \/ T(u) <= 1","1$ với $E(M)$ là năng lượng của thực đơn, $T(u)$ là mức cần đạt của $u$], [Trả phương án gần nhất, nói rõ đạt bao nhiêu],
  [4], [Chất lượng], [Đạt mục tiêu dinh dưỡng, hợp sở thích, đủ nhóm thực phẩm, cân đối đạm, béo, bột đường], [Dùng để xếp hạng],
  cap: [Các điều kiện của bài toán theo thứ tự ưu tiên], size: 10pt) <tab:rang-buoc>

Từ *được biết là* ở dòng thứ nhất là điểm mấu chốt. Nó đòi hỏi mô hình tri thức phải phân biệt được ba trạng thái *có*, *không* và *chưa biết*, dẫn tới lựa chọn lô-gíc ba giá trị ở @sec:ba-gia-tri.

Bài toán chính được tách thành sáu bài toán con ở @tab:bai-toan-con; mỗi bài toán có thuật giải riêng, trình bày ở Chương 5.

#bang((0.9cm, 1fr, 1fr, 3.7cm), (center, left, left, left), ([], [Bài toán con], [Thuật giải], [Mã nguồn]),
  [BT1], [Một món (thực phẩm, bữa, thực đơn) có phù hợp với người dùng không?], [Suy diễn tiến theo pha tới điểm cố định], [`engine.py`],
  [BT2], [Trong các ứng viên phù hợp, ứng viên nào tốt hơn?], [So sánh theo thứ tự từ điển, có mức ngang nhau], [`engine.py`],
  [BT3], [Lập thực đơn ba bữa], [Tìm kiếm chùm, rồi kiểm chứng lại bằng luật], [`search.py`, `menu_planning.py`],
  [BT4], [Hồ sơ còn thiếu, cần hỏi điều gì trước?], [Suy diễn lùi từ kết luận cần đạt], [`backward.py`],
  [BT5], [Vì sao có kết luận này?], [Truy vết suy diễn; diễn đạt bằng LLM có đối chiếu], [`explain.py`, `brief.py`, `llm/`],
  [BT6], [Tập luật có mâu thuẫn, vòng lặp, thừa luật không?], [Bao đóng trên luật mệnh đề], [`rulebase/`],
  cap: [Sáu bài toán con và thuật giải tương ứng], size: 10pt) <tab:bai-toan-con>

== Mục tiêu <sec:muc-tieu>

+ Thu thập tri thức dinh dưỡng và món ăn Việt Nam từ nguồn có dẫn chứng, đủ lớn để lập được thực đơn thật.
+ Xây dựng mô hình biểu diễn tri thức tách khỏi chương trình, phân biệt được dữ liệu phủ định với dữ liệu chưa biết.
+ Xây dựng tập luật và chứng tỏ tập luật nhất quán bằng thuật toán, không chỉ bằng mắt.
+ Giải bài toán lập thực đơn sao cho an toàn không phụ thuộc vào phần tìm kiếm.
+ Giải thích mọi kết luận, bằng mã luật cho người kiểm tra và bằng lời tự nhiên cho người dùng.
+ Có giao diện dùng được, và đánh giá định lượng so với giải pháp chỉ dùng LLM.

== Phạm vi

- Người dùng từ 18 tuổi, khỏe mạnh, không mang thai và không cho con bú. Hệ thống không tư vấn cho người đang điều trị bệnh.
- Thực đơn một ngày, ba bữa chính; chưa có bữa phụ, giá tiền, thời gian nấu và kế hoạch nhiều ngày.
- Chín nhóm dị nguyên theo danh mục của FDA @fda2026allergy: sữa, trứng, cá, giáp xác, hạt cây, đậu phộng, lúa mì, đậu nành, mè. Dị ứng ngoài danh mục được ghi nhận nhưng hệ thống không kết luận.
- Ba kiểu ăn: thông thường, chay có trứng sữa, thuần chay.
- Sáu chỉ số dinh dưỡng: năng lượng, đạm, chất béo, bột đường, chất xơ, canxi.

Hệ thống chỉ mang tính tham khảo, không thay thế tư vấn của bác sĩ hoặc chuyên gia dinh dưỡng. Mọi hồ sơ người dùng trong báo cáo đều là dữ liệu giả lập.

== Các hướng tiếp cận liên quan

*Quy hoạch toán học.* Bài toán khẩu phần được Stigler nêu từ năm 1945: tìm tổ hợp thực phẩm rẻ nhất đủ nhu cầu dinh dưỡng @stigler1945. Hướng này cho nghiệm tối ưu khi mục tiêu là một hàm số duy nhất, nhưng kết quả thường là danh sách nguyên liệu chứ không phải bữa ăn, và khó nói với người dùng vì sao một món bị loại.

*Hệ gợi ý.* Các hệ gợi ý món ăn học sở thích từ lịch sử lựa chọn của người dùng. Hai bài tổng quan @tran2018food @trattner2017food đều nêu rằng gợi ý theo sở thích và gợi ý lành mạnh thường kéo về hai hướng khác nhau, và việc giải thích gợi ý còn là thách thức. Hướng này cần dữ liệu người dùng, thứ đồ án không có, và không tự bảo đảm ràng buộc an toàn.

*Mô hình ngôn ngữ lớn.* LLM lập được thực đơn ngay từ mô tả bằng lời. Điểm yếu là không truy vết được và phụ thuộc vào kiến thức ngầm của mô hình. Chương 8 đo điểm yếu này trên chính bài toán của đồ án.

*Hệ dựa trên tri thức.* Mô hình tri thức gồm khái niệm, quan hệ và luật đã được nghiên cứu và ứng dụng trong các hệ giải bài toán thông minh, tiêu biểu là Rela-model @do2018rela và Rela-Ops model @nguyen2020relaops. Đồ án đi theo hướng này, bổ sung ngữ nghĩa ba giá trị cho quan hệ liên quan đến an toàn, và kết hợp với tìm kiếm heuristic cho phần ghép món.

#bang((3cm, 1fr, 1fr, 1fr, 1fr), (left, center, center, center, center), ([Tiêu chí], [Quy hoạch], [Hệ gợi ý], [Chỉ dùng LLM], [Đồ án]),
  [Bảo đảm ràng buộc cứng], [Có], [Không trực tiếp], [Không], [Có, trong phạm vi dữ liệu],
  [Giải thích từng kết luận], [Khó], [Khó], [Có lời, không có căn cứ kiểm chứng], [Có, theo luật và sự kiện],
  [Xử lý dữ liệu chưa biết], [Phải gán giá trị], [Ngầm định], [Tự suy đoán], [Tường minh],
  [Cần dữ liệu người dùng], [Không], [Có], [Không], [Không],
  [Chất lượng lời văn], [Không có], [Không có], [Tốt], [Tốt, nhờ LLM kể lại],
  cap: [So sánh định tính các hướng tiếp cận], size: 10pt) <tab:huong-tiep-can>

== Kết quả chính

- Cơ sở tri thức gồm 11 khái niệm, 53 thuộc tính, 13 quan hệ, 22 luật; 421 món ăn, 354 thực phẩm, 2.124 bản ghi hàm lượng và 9.126 cạnh quan hệ khẳng định.
- Trên 300 hồ sơ ngẫu nhiên, 0 thực đơn vi phạm ràng buộc an toàn, 300 thực đơn đều đạt 90–110% nhu cầu năng lượng, 293 thực đơn cân đối cả ba chất; trung vị 1,3 giây cho một hồ sơ.
- Trên 23 hồ sơ cố định lập được thực đơn, hệ thống có 23 thực đơn dùng được ngay; giải pháp chỉ dùng LLM có 15, trong đó 4 thực đơn vi phạm dị ứng.
- Tập luật được kiểm tra bằng ba thuật toán dựa trên bao đóng: không có mâu thuẫn, vòng lặp hay luật thừa.
- Ứng dụng web chạy được, có giải thích theo luật và bằng lời; 313 kiểm thử tự động đều đạt.
