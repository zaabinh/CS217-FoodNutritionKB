#import "../core/khoi.typ": *

= TẬP LUẬT

== Cấu trúc của một luật

Mỗi luật là một bản ghi gồm hai phần: phần *đặc tả* cho người đọc và phần *thực thi* `exec` cho máy.

#bang((3.2cm, 1fr), (left, left), ([Trường], [Ý nghĩa]),
  [`id`, `name`], [Mã và tên luật],
  [`phase`], [Pha suy diễn: `hard_constraints`, `propagation`, `aggregation`, `eligibility`, `ranking`],
  [`priority`], [Độ ưu tiên trong pha; số lớn xét trước],
  [`kind`], [`hard` (bắt buộc), `calculation` (tính toán), `soft` (ưu tiên)],
  [`if_all`, `if_any`, `then`], [Đặc tả NẾU – THÌ cho người đọc],
  [`exec`], [Điều kiện và hành động để bộ suy diễn thực thi],
  [`source_ids`], [Nguồn của tri thức trong luật],
  cap: [Các trường của một luật], size: 10pt) <tab:cau-truc-luat>

Hai mươi hai luật chia thành ba loại: tám luật bắt buộc (R01–R05, R09, R12, R21), bảy luật tính toán (R06, R10, R11, R15, R19, R20, R22) và bảy luật ưu tiên (R07, R08, R13, R14, R16, R17, R18). Đặc tả đầy đủ của từng luật ở @sec:pl-luat.

== Ngôn ngữ luật thực thi

Phần `exec` là một ngôn ngữ đặc tả nhỏ viết bằng JSON. Vế trái là hội các điều kiện (`when`) hoặc tuyển các nhánh (`when_any`); biến bắt đầu bằng dấu hỏi, trong đó `?u` luôn là người dùng đang xét. Ví dụ phần thực thi của luật R01:

#ma[```json
{"when": [{"rel": "allergic_to",       "args": ["?u", "?a"]},
          {"rel": "contains_allergen", "args": ["?f", "?a"], "truth": "true"}],
 "then": {"action": "set_status", "target": "?f",
          "value": "rejected", "reason": "allergen_match"}}
```]

Trường `truth` cho phép hỏi cả ba giá trị chân lý. Chỉ cần đổi `"true"` thành `"unknown"` và đổi kết luận là được một nhánh của R05. @tab:dieu-kien liệt kê các loại điều kiện.

#bang((3cm, 1fr, 1.1fr), (left, left, left), ([Loại điều kiện], [Ý nghĩa], [Ví dụ sử dụng]),
  [`rel`], [Quan hệ có giá trị đúng, sai hoặc chưa biết; lọc được theo thuộc tính cạnh], [R01, R03, R04, R05],
  [`attr`], [So sánh thuộc tính: bằng, khác, thuộc tập, nhỏ hơn, thiếu, …], [R05: `allergy_status = unknown`],
  [`expr`], [Biểu thức số học trên thuộc tính; thiếu dữ liệu thì cho giá trị rỗng], [R12, R21: tính BMI],
  [`each`], [Duyệt mọi thực thể của một khái niệm], [R05, R12: áp cho mọi thực phẩm],
  [`goal_nutrient`], [Chất gắn với mục tiêu của người dùng], [R05: thiếu số liệu chất cần so],
  [`nutrient_value`], [Hàm lượng đã biết hay chưa], [R05, R06],
  [`status`], [Trạng thái đã suy ra; cho phép luật phụ thuộc kết luận của luật khác], [Luật mở rộng],
  cap: [Các loại điều kiện trong ngôn ngữ luật], size: 10pt) <tab:dieu-kien>

Bộ suy diễn chỉ hiện thực các *loại* điều kiện và *loại* hành động. Tên dị nguyên, ngưỡng BMI, bảng năng lượng, công thức đều nằm trong JSON. Hệ quả là thêm một luật cùng loại không phải sửa chương trình. Bộ kiểm thử có một ca chứng minh điều này: thêm luật "loại mọi thực phẩm thuộc nhóm chất béo" chỉ bằng JSON, các món có dầu ô liu tự động bị loại theo nhờ luật lan truyền.

Biểu thức số học được tính bằng một bộ thông dịch riêng chỉ chấp nhận số, thuộc tính và bốn phép tính cùng lũy thừa, không dùng hàm `eval`, nên tệp luật không thể chạy mã tùy ý.

== Các luật ràng buộc

#bang((1.2cm, 1fr, 1.15fr), (center, left, left), ([Luật], [NẾU], [THÌ]),
  [R01], [Người dùng dị ứng chất $a$ và thực phẩm $f$ *được biết là* chứa $a$], [Loại $f$, lý do `allergen_match`],
  [R03], [Người dùng theo kiểu ăn $d$ và $f$ *được biết là* không hợp $d$], [Loại $f$, lý do `diet_mismatch`],
  [R04], [Người dùng khai $f$ là thực phẩm cần tránh], [Loại $f$, kể cả khi người dùng cũng khai là thích],
  [R05], [Thiếu một dữ kiện cần để kết luận (tám nhánh, @tab:r05)], [*Cần xem xét*, nếu chưa bị loại],
  [R12], [Muốn giảm cân mà BMI dưới 23, hoặc chưa tính được BMI, hoặc chưa rõ giới tính], [*Cần xem xét* mọi thực phẩm],
  [R21], [Muốn tăng cân mà BMI từ 23, hoặc chưa tính được BMI, hoặc chưa rõ giới tính], [*Cần xem xét* mọi thực phẩm],
  [R02], [Một thành phần trực tiếp của $x$ bị loại hoặc cần xem xét], [$x$ nhận trạng thái tương ứng, lan dần từ thực phẩm lên món, bữa, thực đơn],
  [R09], [Sau khi các luật trên đã ổn định, $x$ không bị loại và không cần xem xét], [$x$ *phù hợp*],
  cap: [Các luật ràng buộc, lan truyền và xác nhận], size: 10pt) <tab:luat-cung>

#bang((5.2cm, 1fr), (left, left), ([Nhánh của R05], [Điều kiện]),
  [`user_allergy_status_unknown`], [Người dùng chưa khai báo dị ứng],
  [`allergy_outside_catalog`], [Người dùng dị ứng chất ngoài danh mục chín nhóm],
  [`user_avoid_status_unknown`], [Người dùng chưa khai báo món cần tránh],
  [`diet_policy_unknown`], [Kiểu ăn chưa có định nghĩa],
  [`food_allergen_unknown`], [Thực phẩm chưa rõ có chứa chất người dùng dị ứng hay không],
  [`food_diet_unknown`], [Thực phẩm chưa rõ có hợp kiểu ăn hay không],
  [`recipe_unknown`], [Công thức món chưa đầy đủ],
  [`goal_nutrient_unknown`], [Thực phẩm thiếu số liệu của chất gắn với mục tiêu],
  cap: [Tám nhánh của luật R05], size: 10pt) <tab:r05>

R05 là luật thể hiện rõ nhất quan điểm của đồ án: *thiếu dữ liệu không bao giờ được diễn giải thành an toàn*. R01 hỏi "có biết là chứa không", R05 hỏi "có biết là không chứa không". Chỉ khi câu trả lời của cả hai đều thuận thì thực phẩm mới đi tiếp.

== Các luật tính toán <sec:luat-tinh-toan>

=== Tổng hợp dinh dưỡng (R06)

Với món $d$ có số phần $s_d$, bữa $B$ và thực đơn $M$, hàm lượng chất $n$ là
$ N(d, n) = 1/s_d sum_(f in "CT"(d)) g_f dot (v(f, n))/100 $
$ N(B, n) = sum_(d in B) p_d dot N(d, n), quad N(M, n) = sum_(B in M) N(B, n) $
trong đó $v(f, n)$ là hàm lượng trên 100 g và $p_d$ là khẩu phần. Nếu một $v(f, n)$ chưa biết thì kết quả của chất đó là rỗng kèm danh sách thực phẩm thiếu số liệu, không thay bằng 0. Ví dụ với món *Cơm, ức gà và bông cải* (một phần):

#bang((1fr, 1.7cm, 2.2cm, 2.3cm, 2cm, 2cm), (left, right, right, right, right, right), ([Nguyên liệu], [Lượng], [kcal/100 g], [Đạm/100 g], [kcal], [Đạm]),
  [Cơm trắng], [150 g], [130], [2,69 g], [195,0], [4,035 g],
  [Ức gà], [100 g], [165], [31,02 g], [165,0], [31,020 g],
  [Bông cải xanh luộc], [100 g], [35], [2,38 g], [35,0], [2,380 g],
  [Dầu ô liu], [5 g], [884], [0 g], [44,2], [0,000 g],
  table.cell(colspan: 4)[*Một phần*], [*439,2*], [*37,435 g*],
  cap: [Ví dụ tính dinh dưỡng của một món theo luật R06], size: 10pt) <tab:vd-r06>

=== Nhu cầu năng lượng (R19, R10, R11)

R19 áp dụng @eq:mifflin rồi nhân với PAL, làm tròn tới 10 kcal. Khi thiếu cân nặng hoặc chiều cao, R10 tra bảng năng lượng khuyến nghị của Bộ Y tế theo tuổi, giới và mức vận động. Hai luật này là một cặp *riêng – mặc định*: R19 có độ ưu tiên cao hơn, R10 chỉ chạy khi R19 không cho kết quả. Kết quả luôn kèm nhãn *theo số đo của bạn* hay *theo người mẫu* để giao diện nói rõ.

R11 đổi nhu cầu $E(u)$ thành mức cần đạt $T(u)$:
$ T(u) = cases(
  max(E(u) - 500, m) & "nếu giảm cân, " m = 1200 "với nữ, " 1500 "với nam",
  E(u) + 400 & "nếu tăng cân",
  E(u) & "các mục tiêu khác",
) $

#hop([Ví dụ xuyên suốt 1: chị An.], [
Nữ, 35 tuổi, 72 kg, 158 cm, vận động nhẹ, muốn giảm cân.
- R19: $10 times 72 + 6","25 times 158 - 5 times 35 - 161 = 1.371","5$; nhân 1,5 được 2.057,25, làm tròn thành *2.060 kcal*. Nếu không có số đo, R10 tra bảng cho 1.730 kcal.
- R12: BMI $= 72 \/ 1","58^2 = 28","8 >= 23$, nên không chặn.
- R11: $max(2.060 - 500, 1.200) =$ *1.560 kcal*.
], mau: nen-la)

=== Khoảng cần đạt của từng chất (R20, R22)

Với mục tiêu tăng cơ, R20 cho khoảng đạm $[1","4 w; 2","0 w]$ gam mỗi ngày; thiếu cân nặng thì dùng cân nặng của người mẫu. Với mục tiêu đủ chất xơ hoặc đủ canxi, R22 tra khoảng theo tuổi và giới, ví dụ nam 20–49 tuổi cần từ 38 g chất xơ, canxi từ 800 đến 2.500 mg. Người không nêu giới tính thì lấy khoảng thỏa cả hai giới.

Hai luật này ra đời từ một lỗi thực tế. Ban đầu mục tiêu canxi được hiểu là "càng nhiều càng tốt". Khi bộ món tăng lên 421, thực đơn đứng đầu có tới *7.934 mg* canxi, gấp ba lần giới hạn tối đa. Tương tự, mục tiêu nhiều đạm từng chọn thực đơn 184 g đạm cho người 71 kg, tức 2,6 g mỗi kg. Từ đó nhóm chuyển các mục tiêu này sang dạng *đạt khoảng*: đã nằm trong khoảng thì ăn thêm không được xếp cao hơn.

=== Phân loại mức năng lượng (R15)

R15 gán nhãn *thiếu* khi $E(M) \/ T(u) < 0","9$, *đủ* khi nằm trong đoạn từ 0,9 đến 1,1, và *thừa* khi lớn hơn 1,1. Nhãn này không làm thay đổi trạng thái phù hợp, chỉ dùng khi xếp hạng.

== Các luật xếp hạng <sec:xep-hang>

Ứng viên phù hợp được so theo thứ tự từ điển trên các luật ở @tab:luat-xep-hang, dừng ở luật đầu tiên phân định được.

#bang((0.8cm, 1.5cm, 1fr, 1.15fr), (center, center, left, left), ([], [Luật], [Tiêu chí], [Lý do đứng ở vị trí này]),
  [1], [R16], [Đủ năng lượng (90–110%)], [Thực đơn thiếu năng lượng thì các ưu điểm khác không còn nhiều ý nghĩa],
  [2], [R18], [Số chất trong mức *chấp nhận được*: đạm 10–35%, béo 15–35%, bột đường từ 45%], [Chặn thực đơn lệch quá mức trước khi xét mục tiêu],
  [3], [R07, R13], [Mục tiêu của người dùng, có mức ngang nhau], [Điều người dùng yêu cầu],
  [4], [R08], [Điểm sở thích: +1 mỗi thực phẩm thích, −1 mỗi thực phẩm không thích], [Chỉ xét khi mục tiêu đã ngang nhau],
  [5], [R14], [Số nhóm thực phẩm có mặt (bỏ nhóm sữa khi thuần chay hoặc dị ứng sữa)], [Đa dạng thực phẩm],
  [6], [R17], [Số chất trong khoảng *khuyến nghị*: đạm 13–20%, béo 20–25%, bột đường 55–65%], [Tinh chỉnh cân đối],
  [7], [], [Giá trị mục tiêu chính xác, rồi mã định danh], [Kết quả luôn xác định],
  cap: [Thứ tự các tiêu chí xếp hạng thực đơn], size: 9.5pt) <tab:luat-xep-hang>

*Vì sao có hai luật về cân đối chất.* Khi thử nghiệm không có R18, có trường hợp thực đơn đứng đầu lấy 36% năng lượng từ đạm và chỉ 39% từ bột đường vì mục tiêu tăng đạm lấn át mọi thứ. R18 đặt một hàng rào rộng *trước* mục tiêu; R17 là hàng rào hẹp *sau* sở thích.

*Mức ngang nhau.* Hai món hiếm khi có lượng đạm bằng hệt nhau, nên nếu so chính xác thì sở thích không bao giờ có tiếng nói. Hệ thống xếp ứng viên thành nhóm: lấy ứng viên tốt nhất còn lại làm đầu nhóm, mọi ứng viên kém nó không quá $epsilon$ vào cùng nhóm, với $epsilon = 5%$ ở cấp thực đơn và 10% ở các cấp khác. So với *đầu nhóm* chứ không so từng cặp là để giữ tính bắc cầu; nếu so từng cặp, có thể xảy ra $x approx y$, $y approx z$ nhưng $x succ z$, khi đó thứ tự không còn nhất quán.

#hop([Ví dụ.], [Người thích thịt bò, mục tiêu nhiều đạm: món bò có 34,2 g đạm, món gà có 37,4 g. Chênh lệch 8,5% nhỏ hơn 10% nên hai món ngang nhau về mục tiêu; R08 xếp món bò trước. Lời giải thích nói rõ cái giá: món bò ít hơn 3,2 g đạm.])

Hai ngưỡng 5% và 10% là lựa chọn thiết kế, không lấy từ nguồn nào. Căn cứ của nhóm: 4 g đạm tương đương khoảng 13 g ức gà, nhỏ hơn sai số khi chia khẩu phần tại nhà. Người dùng muốn bám đúng mục tiêu có thể chọn chế độ *ưu tiên tuyệt đối*, khi đó $epsilon = 0$.

== Giải quyết xung đột giữa các luật

Nhiều luật có thể cho kết luận khác nhau về cùng một thực phẩm. Đồ án giải quyết bằng ba cơ chế, theo thứ tự:

+ *Theo pha.* Ràng buộc chạy trước, tính toán chạy sau, xếp hạng chạy cuối. Luật xếp hạng chỉ nhìn thấy ứng viên đã qua ràng buộc, nên không thể gỡ kết luận loại.
+ *Theo mức nghiêm trọng.* Trạng thái được sắp $"bị loại" succ "cần xem xét" succ "phù hợp"$. Ứng viên nhận trạng thái nặng nhất; mọi lý do đều được giữ lại để giải thích.
+ *Theo độ ưu tiên.* Trong cùng pha, luật ưu tiên cao chạy trước. Cơ chế này chỉ ảnh hưởng tới kết quả ở cặp R19 – R10; với luật ràng buộc, thứ tự nào cũng cho cùng kết quả vì suy diễn là đơn điệu (@sec:suy-dien-tien-lt).

Khi người dùng vừa thích vừa khai cần tránh một thực phẩm, R04 thắng và xung đột được ghi vào lời giải thích.

== Kiểm tra tính nhất quán của tập luật <sec:kiem-tra-luat>

Hai luật viết đúng cú pháp vẫn có thể kết luận ngược nhau. Phần này áp dụng ba thuật toán mà bốn thành viên đã cài đặt trong bài thực hành về tập luật @cs217rule vào chính tập luật của đồ án; mã nguồn và phân tích thuật giải ở @sec:bt6.

*Đưa luật về dạng mệnh đề.* Ba thuật toán làm việc trên luật $X -> Y$, còn luật của hệ thống có biến, ngưỡng số và ba giá trị. Bước chuyển đổi gồm:
- mỗi nhánh của `when_any` thành một luật riêng, 22 luật thành *47 luật mệnh đề* (@sec:pl-47);
- mỗi biến được thay bằng một hằng đại diện cho khái niệm;
- giữa các ngưỡng số, sinh thêm luật nền, ví dụ $"BMI" < 18","5 -> "BMI" < 23$;
- ba giá trị *đúng, sai, chưa biết* loại trừ nhau; *bị loại* và *cần xem xét* đều kéo theo phủ định của *phù hợp*.

#bang((4.3cm, 3.6cm, 1fr), (left, left, left), ([Phát hiện], [Điều kiện], [Xử lý khi thử luật mới]),
  [Mâu thuẫn], [$not Y in X^+$], [Từ chối],
  [Vòng lặp], [$X subset.eq Y^+$], [Từ chối],
  [Không bao giờ kích hoạt], [Điều kiện trong $X$ loại trừ nhau], [Từ chối],
  [Sai thứ tự pha], [Đọc giá trị trước khi luật tính nó chạy], [Từ chối],
  [Không rõ luật nào thắng], [Hai luật cùng ưu tiên cùng tính một giá trị], [Từ chối],
  [Luật thừa], [$Y subset.eq X^+$], [Báo không cần thêm],
  cap: [Các phát hiện khi kiểm tra tập luật], size: 10pt) <tab:phat-hien>

*Kết quả trên tập luật hiện tại:* không có phát hiện nào. Để chắc rằng bản chuyển đổi trung thực với bộ suy diễn, nhóm so trạng thái tính bằng bao đóng với trạng thái do bộ suy diễn kết luận trên 7 hồ sơ mẫu và 795 ứng viên: hai bên trùng hoàn toàn. Bộ kiểm thử lặp lại phép so này trên 60 hồ sơ ngẫu nhiên.

*Thử luật mới.* @tab:thu-luat là kết quả thật khi đưa năm luật giả định vào công cụ.

#bang((1fr, 2.7cm, 1.25fr), (left, left, left), ([Luật giả định R23], [Kết luận], [Giải thích của công cụ]),
  [Đã thích thì vẫn cho ăn dù dị ứng], [Từ chối: mâu thuẫn], [Cùng vế trái, R01 đã suy ra điều ngược lại],
  [Món bị loại thì loại luôn mọi nguyên liệu], [Từ chối: vòng lặp], [R02 lan truyền từ nguyên liệu lên lại món, hai kết luận tự chứng minh cho nhau],
  [Loại món có nguyên liệu gây dị ứng], [Không cần thêm], [R01 rồi R02 đã suy ra],
  [BMI dưới 18,5 mà muốn giảm cân thì chặn], [Không cần thêm], [R12 đã chặn từ dưới 23],
  [Thực phẩm người dùng không thích thì cần xem lại], [Chấp nhận], [Kèm tác động: 6 ứng viên của hồ sơ Huy đổi trạng thái],
  cap: [Kết quả thử năm luật mới], size: 9.5pt) <tab:thu-luat>

Dòng thứ hai đáng chú ý. Luật đó nghe có lý, nhưng nếu được thêm vào thì một hộp sữa trong món yến mạch sẽ kéo yến mạch xuống trạng thái bị loại, rồi mọi món có yến mạch cũng bị loại theo. Đây là loại lỗi mà kiểm tra cú pháp không thấy được.

*Giới hạn.* Công cụ khẳng định được luật có lỗi về lô-gíc, không khẳng định được luật có đúng về dinh dưỡng. Việc đó vẫn cần nguồn và người có chuyên môn.
