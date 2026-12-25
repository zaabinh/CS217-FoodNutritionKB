#import "../core/khoi.typ": *

= CƠ SỞ LÝ THUYẾT

Chương này nêu các khái niệm lý thuyết mà đồ án dùng tới. Mỗi mục đều nói rõ khái niệm đó xuất hiện ở đâu trong hệ thống.

== Hệ cơ sở tri thức

Hệ cơ sở tri thức là hệ thống giải quyết vấn đề bằng cách lập luận trên một kho tri thức được biểu diễn tường minh @russell2021aima. Khác với chương trình thông thường, nơi tri thức nằm lẫn trong mã lệnh, hệ cơ sở tri thức tách riêng *cái biết* và *cách dùng cái biết*. Các thành phần thường có và phần tương ứng trong đồ án:

#bang((3.7cm, 1fr, 4.6cm), (left, left, left), ([Thành phần], [Vai trò], [Trong đồ án]),
  [Cơ sở tri thức], [Khái niệm, quan hệ, sự kiện, luật của miền ứng dụng], [Thư mục `kb/`, năm tệp JSON],
  [Bộ nhớ làm việc], [Sự kiện của phiên hiện tại và kết luận vừa suy ra], [`working_memory.py`],
  [Bộ suy diễn], [Áp dụng luật lên sự kiện để rút ra kết luận mới], [`engine.py`, `backward.py`],
  [Bộ giải thích], [Trả lời "vì sao" dựa trên vết suy diễn], [`explain.py`, `services/brief.py`],
  [Bộ thu nạp tri thức], [Đưa tri thức mới vào và kiểm tra tính hợp lệ], [`import_dataset.py`, `validate_kb.py`, `check_rules.py`],
  [Giao diện], [Trao đổi với người dùng], [`ui/`, `consult.py`],
  cap: [Thành phần của hệ cơ sở tri thức và phần tương ứng trong đồ án], size: 10pt) <tab:thanh-phan>

== Các phương pháp biểu diễn tri thức <sec:bieu-dien-lt>

*Lô-gíc vị từ* biểu diễn chặt chẽ nhưng khó đọc và khó bảo trì khi có hàng nghìn sự kiện. *Mạng ngữ nghĩa* biểu diễn quan hệ giữa các đối tượng bằng đồ thị, trực quan nhưng thiếu ràng buộc về kiểu. *Khung (frame)* gom thuộc tính của một đối tượng lại một chỗ, có kiểu và giá trị mặc định, nhưng yếu ở quan hệ nhiều–nhiều. *Luật dẫn* diễn đạt tự nhiên tri thức dạng điều kiện – kết luận nhưng không mô tả được cấu trúc của đối tượng.

Các mô hình tri thức kết hợp khắc phục hạn chế của từng phương pháp riêng lẻ. Rela-model gồm các khái niệm, quan hệ giữa các khái niệm và luật suy diễn, trong đó khái niệm có thuộc tính, sự kiện và luật nội tại @do2018rela. Rela-Ops model mở rộng thêm toán tử @nguyen2020relaops. Mô hình ontology gồm khái niệm, quan hệ và luật cũng được dùng làm nhân để tích hợp tri thức từ nhiều miền @do2019ontology.

Đồ án chọn mô hình *khái niệm – thuộc tính – quan hệ – sự kiện – luật* theo tinh thần đó, vì miền dinh dưỡng có đủ cả ba đặc điểm: đối tượng có cấu trúc (thực phẩm, món), quan hệ nhiều–nhiều mang thuộc tính (món dùng nguyên liệu với số gam), và tri thức điều kiện – kết luận (dị ứng thì loại). Đồ án chưa cần thành phần toán tử: các phép tính dinh dưỡng được khai báo như vế phải của luật tính toán.

== Giả thiết thế giới đóng và lô-gíc ba giá trị <sec:ba-gia-tri-lt>

Giả thiết thế giới đóng (CWA) quy ước rằng điều gì không chứng minh được thì coi là sai @reiter1978cwa. Quy ước này hợp với danh sách đầy đủ, ví dụ danh sách chuyến bay trong ngày, nhưng nguy hiểm với dị nguyên: cơ sở dữ liệu không ghi "dầu hào chứa lúa mì" có thể chỉ vì chưa ai tra nhãn.

Lô-gíc ba giá trị của Kleene @kleene1952 thêm giá trị *chưa biết* (U) bên cạnh đúng (T) và sai (F). Phép hội và tuyển được định nghĩa ở @tab:kleene. Có thể nhớ bằng thứ tự $"F" < "U" < "T"$: hội là giá trị nhỏ nhất, tuyển là giá trị lớn nhất, phủ định của U vẫn là U.

#bang((1fr, 1fr, 1fr, 1fr, 1fr), center, ([$p$], [$q$], [$p and q$], [$p or q$], [$not p$]),
  [T], [T], [T], [T], [F],
  [T], [U], [U], [T], [F],
  [T], [F], [F], [T], [F],
  [U], [U], [U], [U], [U],
  [U], [F], [F], [U], [U],
  [F], [F], [F], [F], [T],
  cap: [Bảng chân trị của lô-gíc ba giá trị Kleene (các trường hợp đối xứng được lược bỏ)], size: 10.5pt) <tab:kleene>

Áp dụng vào bài toán: mệnh đề "món $d$ có chất $a$" là tuyển của các mệnh đề "nguyên liệu $f$ có chất $a$". Một nguyên liệu *có* thì món *có*; không nguyên liệu nào *có* nhưng còn nguyên liệu *chưa biết* thì món *chưa biết*; chỉ khi mọi nguyên liệu *không có* thì món mới *không có*. Cách lan truyền trạng thái của luật R02 đúng theo phép tuyển này, với mã hóa: T ứng với *bị loại*, U ứng với *cần xem xét*, F ứng với *phù hợp*.

== Luật dẫn và suy diễn tiến <sec:suy-dien-tien-lt>

Luật dẫn có dạng $r: X -> Y$, trong đó $X$ là hội các điều kiện và $Y$ là kết luận. Với tập sự kiện $F$ và tập luật $R$, toán tử hệ quả trực tiếp là
$ T_R (F) = F union {y | (X -> y) in R, X subset.eq F}. $

*Suy diễn tiến* bắt đầu từ $F_0 = F$ và lặp $F_(i+1) = T_R (F_i)$ cho tới khi $F_(n+1) = F_n$. Tập $F_n$ gọi là *điểm cố định*. Vì $F subset.eq T_R (F)$ (chỉ thêm, không bớt) và số sự kiện có thể suy ra là hữu hạn, dãy $F_0 subset.eq F_1 subset.eq dots$ tăng và bị chặn, nên quá trình luôn dừng. Vì $T_R$ đơn điệu, điểm cố định tìm được không phụ thuộc thứ tự áp dụng luật.

Luật có phủ định, như "không bị loại và không thiếu dữ liệu thì phù hợp", phá vỡ tính đơn điệu: thêm một sự kiện có thể làm mất kết luận. Cách xử lý chuẩn là *phân tầng*: tính xong toàn bộ các tầng dưới rồi mới xét luật chứa phủ định ở tầng trên. Trong đồ án, việc này được thực hiện bằng các *pha* suy diễn: luật R09 chỉ chạy sau khi pha ràng buộc đã đạt điểm cố định.

== Suy diễn lùi

Suy diễn lùi đi theo chiều ngược: từ kết luận muốn đạt (đích), tìm luật có vế phải khớp với đích, rồi coi các điều kiện vế trái là đích con. Ưu điểm là chỉ xét phần tri thức liên quan tới đích, và khi một đích con không chứng minh được vì thiếu dữ kiện thì đó chính là *điều cần hỏi người dùng*. Hệ thống dùng suy diễn tiến để kết luận cho cả 421 món cùng lúc, và dùng suy diễn lùi khi hồ sơ còn thiếu thông tin (@sec:suy-dien-lui).

== Bao đóng và tính nhất quán của tập luật <sec:bao-dong-lt>

Cho tập luật mệnh đề $R$ và tập sự kiện $X$. *Bao đóng* $X^+_R$ là tập mọi sự kiện suy ra được từ $X$ bằng $R$. Với luật có vế trái là hội (luật Horn), bao đóng tính được trong thời gian tuyến tính theo tổng kích thước tập luật, bằng cách giữ cho mỗi luật một bộ đếm số điều kiện chưa thỏa @dowling1984horn.

Ba tính chất của tập luật được kiểm tra bằng bao đóng. Với luật $r: X -> Y$ và $R' = R without {r}$:

- *Mâu thuẫn:* $not Y in X^+_(R')$. Cùng vế trái, các luật khác đã suy ra điều ngược lại.
- *Vòng lặp:* $X subset.eq Y^+_(R')$. Từ kết luận của $r$ lại suy ra được vế trái của $r$, hai bên tự chứng minh cho nhau.
- *Luật thừa:* $Y subset.eq X^+_(R')$. Bỏ $r$ đi thì vẫn suy ra được như cũ.

Ngoài ra, đồ thị phụ thuộc giữa các sự kiện được xét bằng thuật toán tìm thành phần liên thông mạnh của Tarjan @tarjan1972, để phát hiện các chu trình mà phép thử bao đóng từng luật không bắt được.

== Tìm kiếm chùm <sec:chum-lt>

Tìm kiếm chùm (beam search) là tìm kiếm theo từng tầng, sau mỗi tầng chỉ giữ lại một số phương án tốt nhất gọi là *độ rộng chùm*; phương pháp này được biết tới từ hệ nhận dạng tiếng nói HARPY @lowerre1976. Với bài toán có $n$ tầng, mỗi tầng có $b$ lựa chọn và độ rộng chùm $w$, số phương án phải xét là $O(n dot w dot b)$ thay vì $O(b^n)$. Đổi lại, thuật toán không bảo đảm tìm được nghiệm tối ưu: phương án tốt nhất có thể bị cắt sớm vì ở tầng giữa nó trông kém.

Điểm yếu này lộ rõ khi ràng buộc chỉ kiểm tra được ở cuối. Trong bài toán của đồ án, tổng năng lượng ba bữa phải nằm trong một khoảng, và hai bữa không được trùng món. Đồ án vì vậy sửa cách cắt chùm: chia phương án theo khoảng năng lượng và giữ thêm phương án đa dạng (@sec:tim-kiem). @sec:tn3 đo xem hai thay đổi đó đóng góp bao nhiêu.

== Thứ tự từ điển

Khi có nhiều tiêu chí $c_1, c_2, dots, c_k$ theo độ quan trọng giảm dần, $x$ được xếp trước $y$ theo *thứ tự từ điển* nếu tồn tại $i$ sao cho $c_j (x) = c_j (y)$ với mọi $j < i$ và $c_i (x) > c_i (y)$. So với cách cộng điểm có trọng số, thứ tự từ điển không cần chọn trọng số và dễ giải thích: chỉ cần nêu tiêu chí đầu tiên phân định được hai bên. Nhược điểm là tiêu chí sau gần như không bao giờ có tiếng nói nếu tiêu chí trước là số thực, vì hai số thực hiếm khi bằng nhau. Đồ án khắc phục bằng *mức ngang nhau*: chênh lệch nhỏ hơn ngưỡng thì coi là bằng (@sec:xep-hang).

== Kiến thức dinh dưỡng được dùng <sec:dinh-duong-lt>

*Nhu cầu năng lượng.* Năng lượng tiêu hao khi nghỉ (REE) ước tính theo công thức Mifflin–St Jeor @mifflin1990:
$ "REE" = 10 w + 6","25 h - 5 a + s, quad s = cases(+5 & "nếu là nam", -161 & "nếu là nữ") $ <eq:mifflin>
với $w$ là cân nặng (kg), $h$ là chiều cao (cm), $a$ là tuổi. Nhu cầu cả ngày bằng REE nhân với hệ số hoạt động thể lực PAL. Bộ Y tế quy định PAL bằng 1,5, 1,75 và 2,0 cho mức vận động nhẹ, trung bình và nặng ở tuổi 20–69 @byt2016rda. Khi không biết cân nặng và chiều cao, nhu cầu được tra ở bảng năng lượng khuyến nghị theo tuổi, giới và mức vận động của cùng tài liệu.

*Cân đối các chất sinh năng lượng.* Một gam đạm và bột đường cho khoảng 4 kcal, một gam chất béo cho khoảng 9 kcal. Tỷ lệ năng lượng của chất $n$ trong thực đơn $M$ là
$ "share"(M, n) = (k_n dot N(M, n)) / (sum_m k_m dot N(M, m)), quad k = (4, 9, 4). $ <eq:share>
Bộ Y tế khuyến nghị đạm 13–20%, chất béo 20–25%, bột đường 55–65% tổng năng lượng @byt2016rda.

*Chỉ số khối cơ thể* $"BMI" = w \/ (h \/ 100)^2$. Theo hướng dẫn của Bộ Y tế, người Việt Nam trưởng thành được coi là thừa cân khi BMI từ 23 @byt2022beophi. BMI không phân biệt cơ và mỡ, nên hệ thống chỉ dùng nó làm cổng an toàn: không lập thực đơn giảm cân cho người chưa thừa cân và không lập thực đơn tăng cân cho người đã thừa cân.

*Giảm cân và tăng cân.* Hướng dẫn AHA/ACC/TOS nêu mức thâm hụt 500 kcal mỗi ngày, và mức ăn 1.200–1.500 kcal cho nữ, 1.500–1.800 kcal cho nam @jensen2014. NHS khuyên người thiếu cân thêm khoảng 300–500 kcal mỗi ngày @nhsweight.

*Đạm khi tăng cơ.* Lượng 1,4–2,0 g đạm cho mỗi kg cân nặng mỗi ngày là đủ cho phần lớn người tập luyện @jager2017issn.

== Mô hình ngôn ngữ và ảo giác

Mô hình ngôn ngữ lớn sinh văn bản bằng cách dự đoán từ tiếp theo, nên văn bản trôi chảy không đồng nghĩa với đúng. Khảo sát của Ji và cộng sự phân biệt nội dung *mâu thuẫn* với nguồn đầu vào và nội dung *không kiểm chứng được* từ nguồn @ji2023hallucination. Hai loại này tương ứng với hai phép kiểm trong Chương 6: câu nói ngược dữ kiện bị trả lại, và câu nêu tên thực phẩm, con số hay công dụng không có trong dữ kiện cũng bị trả lại.

== Quy tắc số ba <sec:so-ba>

Khi quan sát $n$ trường hợp độc lập mà không gặp sự cố nào, cận trên của khoảng tin cậy 95% cho xác suất sự cố xấp xỉ $3\/n$ @hanley1983. Quy tắc này dùng ở Chương 8 để nói đúng mức về kết quả "0 vi phạm": 0 trên 300 nghĩa là tỷ lệ vi phạm thật nhiều khả năng dưới 1%, không phải bằng 0.
