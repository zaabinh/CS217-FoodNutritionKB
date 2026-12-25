#import "../core/khoi.typ": *

= CÁC BÀI TOÁN VÀ THUẬT GIẢI

Chương này trình bày sáu bài toán con ở @tab:bai-toan-con. Hai ví dụ được dùng xuyên suốt: *chị An* (muốn giảm cân, @sec:luat-tinh-toan) và *Nam*, 21 tuổi, vận động vừa, dị ứng sữa, muốn tăng cơ, thích tôm, chưa nhập cân nặng và chiều cao.

== Kiến trúc suy luận chung

#khung(16.6, 8.6, {
  o(0, 0.2, 3.3, 1.2, [Hồ sơ người dùng], nen: nen-la)
  o(0, 3.0, 3.3, 1.4, [Cơ sở tri thức], phu: [`kb/*.json`, chỉ đọc], nen: nen-vang)
  o(4.6, 1.5, 3.2, 1.5, [Bộ nhớ làm việc], phu: [sự kiện của phiên], nen: white)
  o(9.0, 1.5, 3.2, 1.5, [Suy diễn tiến], phu: [BT1, BT2], nen: nen-xanh)
  o(13.4, 1.5, 3.2, 1.5, [Giải thích], phu: [BT5], nen: nen-xanh)
  o(9.0, 4.6, 3.2, 1.4, [Tìm kiếm chùm], phu: [BT3], nen: nen-xanh)
  o(13.4, 4.6, 3.2, 1.4, [Suy diễn lùi], phu: [BT4], nen: nen-xanh)
  o(0, 6.2, 3.3, 1.4, [Kiểm tra tập luật], phu: [BT6], nen: nen-xanh)
  o(13.4, 7.2, 3.2, 1.2, [Người dùng], nen: nen-la)
  ten(((3.3, 0.8), (6.2, 0.8), (6.2, 1.5)))
  ten(((3.3, 3.7), (5.6, 3.7), (5.6, 3.0)))
  ten(((7.8, 2.25), (9, 2.25)))
  ten(((12.2, 2.25), (13.4, 2.25)))
  ten(((10.2, 3.0), (10.2, 4.6))); chu(8.0, 3.5, [món phù hợp], w: 2.1, al: right)
  ten(((9, 5.3), (6.9, 5.3), (6.9, 3.0))); chu(4.0, 5.45, [40 thực đơn đề xuất, \ ghi thành sự kiện tạm], w: 4.8)
  ten(((11.6, 3.0), (11.6, 3.8), (15.0, 3.8), (15.0, 4.6))); chu(12.0, 3.3, [thiếu dữ kiện], w: 2.8)
  ten(((15.0, 6.0), (15.0, 7.2))); chu(12.6, 6.35, [câu cần hỏi], w: 2.2, al: right)
  ten(((16.6, 2.25), (16.9, 2.25), (16.9, 7.8), (16.6, 7.8)))
  ten(((1.65, 6.2), (1.65, 4.4)))
}, cap: [Quan hệ giữa các bài toán: tìm kiếm chỉ đề xuất, bộ suy diễn quyết định]) <fig:kien-truc-suy-luan>

Nguyên tắc quan trọng nhất trong @fig:kien-truc-suy-luan là mũi tên đi từ tìm kiếm *quay lại* bộ nhớ làm việc. Thực đơn do máy ghép không được đưa thẳng cho người dùng, mà được ghi thành sự kiện tạm thời rồi suy diễn lại như một thực đơn có sẵn. Nếu phần tìm kiếm có lỗi và chọn nhầm món bị cấm, luật R01–R05 vẫn loại thực đơn đó. Tính an toàn vì vậy chỉ phụ thuộc vào luật và dữ liệu.

== Bài toán 1: Kiểm tra sự phù hợp <sec:bt1>

*Phát biểu.* Cho người dùng $u$ và tập ứng viên $X$ gồm thực phẩm, món, bữa, thực đơn. Xác định $"status"(u, x) in {"bị loại", "cần xem xét", "phù hợp"}$ cho mọi $x in X$, kèm lý do.

#thuat-toan([Suy diễn tiến theo pha], [cơ sở tri thức $K$, người dùng $u$], [trạng thái và lý do của mọi ứng viên, các giá trị tính được],
  (0, [kiểm tra tính hợp lệ của $K$; nếu có lỗi thì *dừng*]),
  (0, [$J <- emptyset$ #h(1em) _\/\/ tập kết luận kèm lý do_]),
  (0, [*lặp*]),
  (1, [*với mỗi* luật $r$ thuộc pha ràng buộc và lan truyền, độ ưu tiên giảm dần *làm*]),
  (2, [*với mỗi* cách gán biến $theta$ thỏa vế trái của $r$ trên $K union J$ *làm*]),
  (3, [thêm (kết luận $r theta$, mã luật, sự kiện tiền đề, thành phần truyền lên) vào $J$]),
  (0, [*đến khi* $J$ không đổi #h(1em) _\/\/ điểm cố định_]),
  (0, [*với mỗi* luật tính toán $r$ theo độ ưu tiên giảm dần *làm* tính giá trị và ghi lại phép tính]),
  (0, [*với mỗi* $x$ không có kết luận *bị loại* hay *cần xem xét* trong $J$ *làm* $"status"(u, x) <- "phù hợp"$]),
  (0, [các $x$ còn lại nhận trạng thái nặng nhất trong $J$]),
) <alg:tien>

*Tính dừng và tính đúng.* $J$ chỉ được thêm, không bớt. Số bộ (ứng viên, luật, sự kiện tiền đề, thành phần) là hữu hạn, nên vòng lặp dừng. Cây thành phần `food` → `dish` → `meal` → `menu` có độ sâu 3, nên trạng thái lan tới đỉnh sau nhiều nhất vài vòng. Dòng 9 chứa phủ định nhưng chỉ chạy sau khi $J$ đã ổn định, nên không phá vỡ tính đơn điệu của phần trước.

*Độ phức tạp.* Mỗi vòng lặp duyệt các luật ràng buộc trên tập thực phẩm và các cạnh thành phần, nên chi phí tỷ lệ với $|E_"dị ứng"(u)| dot |"food"| + |"cạnh thành phần"|$. Trên cơ sở tri thức hiện tại, tư vấn cho một hồ sơ mất khoảng 0,1 giây.

#hop([Ví dụ: Nam và món Canh bí ngòi quấn tôm.], [
+ Sự kiện: `allergic_to(Nam, sữa)`; `contains_allergen(hạt nêm, sữa)`, mã `dataset_04368`.
+ R01 kết luận: hạt nêm *bị loại*.
+ Sự kiện: `uses_ingredient(canh bí ngòi quấn tôm, hạt nêm)`. R02 lan truyền: món canh *bị loại*.
+ Các nguyên liệu còn lại (bí ngòi, tôm, cà rốt) không bị luật nào chặn, nhưng trạng thái của món vẫn là trạng thái nặng nhất.
], mau: nen-la)

Xét trên cả 421 món, với hồ sơ của Nam: 202 món bị loại, 68 món cần xem xét, 151 món phù hợp. Các luật được kích hoạt 468 lần: R02 407 lần, R05 35 lần, R01 20 lần, sáu luật R06, R09, R10, R11, R15, R20 mỗi luật một lần. Chỉ 20 lần áp dụng R01 (ứng với 20 thực phẩm có sữa) đã đủ loại 202 món, vì phần còn lại do R02 lan truyền.

== Bài toán 2: Xếp hạng <sec:bt2>

*Phát biểu.* Cho tập ứng viên phù hợp $X'$ cùng một khái niệm. Sắp thứ tự $X'$ theo các luật ở @tab:luat-xep-hang và nêu được luật phân định giữa hai ứng viên liền kề.

#thuat-toan([Xếp hạng theo thứ tự từ điển có mức ngang nhau], [tập $X'$, danh sách luật xếp hạng, ngưỡng $epsilon$], [dãy ứng viên đã sắp, luật phân định từng cặp liền kề],
  (0, [*với mỗi* luật $r$ và ứng viên $x$ *làm* tính điểm $c_r (x)$]),
  (0, [*với* luật mục tiêu (R07, R13): sắp ứng viên theo điểm giảm dần; $k <- 0$]),
  (1, [*khi* còn ứng viên chưa có bậc *làm*]),
  (2, [$h <-$ ứng viên tốt nhất còn lại; $k <- k + 1$]),
  (2, [mọi $x$ kém $h$ không quá $epsilon$ nhận bậc $k$]),
  (0, [khóa của $x$ là bộ (R16, R18, bậc mục tiêu, R08, R14, R17, điểm mục tiêu chính xác, mã)]),
  (0, [sắp $X'$ theo khóa]),
  (0, [*với mỗi* cặp liền kề $(x, y)$ *làm* ghi lại thành phần đầu tiên của khóa làm $x$ khác $y$]),
) <alg:xep-hang>

Độ phức tạp là $O(m log m)$ với $m = |X'|$. Khóa là một bộ giá trị có thứ tự toàn phần, nên kết quả luôn xác định.

#hop([Ví dụ: xếp hạng năm thực đơn soạn sẵn cho chị An], [(mức cần đạt 1.560 kcal).], mau: nen-la)

#bang((0.8cm, 1fr, 1.7cm, 1.5cm, 1.8cm, 1.6cm, 2.6cm), (center, left, right, right, right, center, left), ([], [Thực đơn], [kcal], [Đạt], [Lệch], [Nhóm], [Hơn dòng dưới nhờ]),
  [1], [Thông thường], [1.438,7], [92%], [121,3], [6/6], [R16: đủ năng lượng],
  [2], [Không dùng sữa], [1.334,3], [86%], [225,7], [5/6], [R13: gần mức hơn],
  [3], [Chay có trứng sữa], [1.233,5], [79%], [326,4], [6/6], [R14: nhiều nhóm hơn],
  [4], [Thuần chay có đậu phộng], [1.199,5], [77%], [360,5], [5/6], [R13: gần mức hơn],
  [5], [Thuần chay không đậu phộng], [1.035,0], [66%], [525,0], [5/6], [],
  cap: [Xếp hạng thực đơn soạn sẵn cho chị An], size: 10pt) <tab:xep-hang-an>

Dòng 3 và 4 minh họa mức ngang nhau: hai thực đơn lệch 326 và 360 kcal, chênh nhau 34 kcal, nhỏ hơn 5% của 1.560, nên coi là bằng nhau về mục tiêu và R14 quyết định.

== Bài toán 3: Lập thực đơn ba bữa <sec:tim-kiem>

*Phát biểu.* Cho tập món phù hợp $D'$, mức năng lượng $T$, tìm $M = (B_1, B_2, B_3)$ thỏa các điều kiện nhóm 1–3 ở @tab:rang-buoc và tốt nhất theo thứ tự xếp hạng.

*Vì sao không vét cạn.* Sau khi lọc cho Nam còn 151 món. Tính theo đúng khuôn bữa và các mức khẩu phần, có 41.808 cách cho bữa sáng và 1.464.606 cách cho mỗi bữa trưa, tối; tích của chúng khoảng $9 times 10^16$. Ngay cả khi loại các cách lặp món và sai năng lượng, số còn lại vẫn quá lớn.

*Vì sao không dùng quy hoạch nguyên.* Các tiêu chí của bài toán là thứ tự từ điển có mức ngang nhau, trong đó có tỷ lệ phần trăm năng lượng (hàm phân thức). Đưa về quy hoạch nguyên được nhưng cần thư viện ngoài và nhiều lần giải liên tiếp; nhóm chọn tìm kiếm chùm vì đơn giản, chạy được bằng thư viện chuẩn, và dễ trả nhiều phương án khác nhau.

=== Tri thức ghép bữa

Tri thức này nằm ở mục `planning` của `rules.json`.

#bang((3.2cm, 1fr, 1fr, 1.8cm), (left, left, left, center), ([Khuôn bữa], [Bắt buộc], [Thêm được], [Tối đa]),
  [Một món đủ bữa], [Món đủ bữa (cháo, bún, cơm chiên, …)], [Món phụ, canh, tráng miệng, đồ uống], [3 món],
  [Bữa cơm], [Món mặn và món tinh bột (cơm, khoai, bắp)], [Món phụ, canh, tráng miệng, đồ uống], [4 món],
  cap: [Hai khuôn bữa ăn], size: 10pt) <tab:khuon>

- Khẩu phần: món đủ bữa 1; 1,5; 2 hoặc 2,5. Cơm trắng từ 1 đến 3 chén, bước nửa chén. Món mặn và món tinh bột khác 1; 1,5 hoặc 2. Món kèm luôn là 1.
- Mỗi bữa chiếm 25–40% năng lượng của ngày. Trong một bữa, mỗi vai trò có tối đa một món. Trong ngày, chỉ cơm trắng được lặp.

=== Thuật giải

#thuat-toan([Lập thực đơn bằng tìm kiếm chùm], [món phù hợp $D'$, mức cần đạt $T$, tri thức ghép bữa], [tối đa ba thực đơn đã kiểm chứng],
  (0, [*với mỗi* bữa $s in {"sáng, trưa, tối"}$ *làm* #h(1em) _\/\/ ghép bữa_]),
  (1, [$L <-$ phần bắt buộc của từng khuôn với mọi mức khẩu phần]),
  (1, [*lặp* cho tới số món tối đa: $L <-$ #smallcaps[Cắt]$(L)$; thêm một món kèm khác vai trò vào từng phần tử của $L$]),
  (1, [$cal(B)_s <-$ các bữa có năng lượng trong $[0","25 T; 0","4 T]$, rồi #smallcaps[Cắt]]),
  (0, [$S <- cal(B)_"sáng"$]),
  (0, [*với* $s in {"trưa, tối"}$ *làm* #h(1em) _\/\/ ghép ngày_]),
  (1, [$S <- {m union b | m in S, b in cal(B)_s, m "và" b "không trùng món (trừ cơm trắng)"}$]),
  (1, [*nếu* $s$ là trưa *thì* $S <-$ #smallcaps[Cắt]$(S)$]),
  (0, [$P <-$ 40 thực đơn trong khoảng $[0","9 T; 1","1 T]$: một nửa tốt nhất, một nửa ưu tiên món chưa xuất hiện]),
  (0, [ghi $P$ vào bộ nhớ làm việc; suy diễn lại (@alg:tien); xếp hạng (@alg:xep-hang)]),
  (0, [*trả về* thực đơn hạng nhất và các thực đơn kế tiếp đủ khác nó]),
) <alg:chum>

#thuat-toan([#smallcaps[Cắt]: cắt tỉa theo khoảng năng lượng], [tập phương án $L$, mức cần đạt $T$, độ rộng $w = 30$], [tập phương án giữ lại],
  (0, [chia $L$ thành các khoảng năng lượng rộng $0","025 T$]),
  (0, [*với mỗi* khoảng *làm*]),
  (1, [sắp theo khóa (R18, bậc mục tiêu, sở thích, số nhóm, R17, độ sát mục tiêu)]),
  (1, [giữ $w$ phương án đầu; khi ghép bữa, mỗi món chính có mặt trong tối đa 6 phương án]),
  (1, [khi ghép bữa, giữ thêm 15 phương án *đa dạng*: không món nào xuất hiện quá 3 lần]),
) <alg:cat>

#block(sticky: true)[*Ba quyết định thiết kế.*]

+ *Hàm đánh giá dùng chung thứ tự với luật xếp hạng.* Khóa ở dòng 3 của @alg:cat có cùng thứ tự ưu tiên với @tab:luat-xep-hang, nên phương án bị cắt là phương án mà luật cũng sẽ xếp thấp.
+ *Chia theo khoảng năng lượng.* Nếu chỉ giữ phương án tốt nhất về mục tiêu, chùm có thể dồn vào các bữa lớn và tới bữa tối không còn cách khớp tổng năng lượng.
+ *Giữ thêm phương án đa dạng.* Khi thử với 93 món, 3 trong 8 hồ sơ báo không lập được thực đơn dù còn rất nhiều món. Nguyên nhân: mọi bữa trưa và tối được giữ lại đều có chung một món canh tốt nhất, nên không ghép được ngày nào mà không lặp món.

@sec:tn3 kiểm chứng lại quyết định 2 và 3 bằng thí nghiệm cắt bỏ trên bộ dữ liệu cuối cùng.

*Độ phức tạp.* Khoảng cho phép của một bữa rộng $0","15 T$, tức khoảng 6–7 khoảng năng lượng, mỗi khoảng giữ tối đa 45 phương án, nên mỗi bữa có không quá vài trăm ứng viên. Bước ghép ngày xét tích của số trạng thái và số bữa. Với Nam, số bữa ứng viên là 184, 209 và 209; tổng cộng *213.017* cách ghép được xét, ít hơn khoảng $4 times 10^11$ lần so với không gian ban đầu.

*Không bảo đảm tối ưu.* Đây là cái giá của tìm kiếm chùm. Bộ kiểm thử so kết quả với vét cạn trên 50 bài toán nhỏ sinh ngẫu nhiên, đủ nhỏ để vét cạn được, nhằm phát hiện sai sót khi cài đặt; kết quả này không chứng minh tính tối ưu trên bài toán thật.

=== Ví dụ: thực đơn của Nam

#hop([Bước tính nhu cầu.], [Nam chưa nhập cân nặng và chiều cao, nên R10 tra bảng: nam 20–29 tuổi, vận động trung bình, 2.570 kcal. R20 dùng người mẫu 61,1 kg: đạm từ $1","4 times 61","1 = 86$ đến $2 times 61","1 = 122$ g.], mau: nen-la)

#bang((1.5cm, 1fr, 1.6cm), (left, left, right), ([Bữa], [Món và khẩu phần], [kcal]),
  [Sáng], [Gỏi cuốn tôm (2,5 phần, 618 kcal); sinh tố thanh long (1 phần, 76 kcal)], [694],
  [Trưa], [Tôm trộn bông cải (2 phần, 213 kcal); củ dong luộc (2 phần, 574 kcal); salad cam tôm sú (1 phần, 168 kcal)], [955],
  [Tối], [Tôm thịt xào mắm ruốc (1,5 phần, 340 kcal); cơm trắng (2,5 chén, 488 kcal); chè hạt sen long nhãn (1 phần, 106 kcal); nước rau má (1 phần, 46 kcal)], [980],
  table.cell(colspan: 2)[*Cả ngày: 102% mức cần đạt*], [*2.628*],
  cap: [Thực đơn đứng đầu của Nam], size: 10pt) <tab:thuc-don-nam>

#bang((1.6cm, 1fr, 1fr), (center, left, left), ([Luật], [Kiểm chứng], [Kết quả]),
  [R01–R05], [Mọi nguyên liệu của 9 món], [Không có sữa, không có nguyên liệu chưa rõ],
  [R16], [2.628 / 2.570 = 102%], [Đủ năng lượng],
  [R18], [Đạm 16,8%, béo 22,9%, bột đường 60,3%], [3/3 chất trong mức chấp nhận được],
  [R07], [Đạm 112,8 g, khoảng cần đạt 86–122 g], [Đạt mục tiêu tăng cơ],
  [R08], [Có tôm], [Hợp sở thích],
  [R14], [5/5 nhóm, không tính nhóm sữa], [Đủ nhóm],
  [R17], [So với khoảng khuyến nghị], [3/3 chất trong khoảng],
  cap: [Kiểm chứng thực đơn của Nam bằng luật], size: 10pt) <tab:kiem-chung-nam>

=== Chọn các thực đơn khác nhau

Người dùng cần lựa chọn, nên hệ thống đưa ra tối đa ba thực đơn. Ban đầu thuật giải đòi hai thực đơn khác nhau ít nhất 5 món; nếu trong 40 thực đơn đã kiểm chứng không có, ngưỡng giảm dần tới 1. Trên thực tế ngưỡng thường phải giảm: ba thực đơn của Nam có cùng bữa sáng và bữa trưa, chỉ khác bữa tối (2.628, 2.339 và 2.499 kcal). Trên 300 hồ sơ ngẫu nhiên, mức khác nhau nhỏ nhất giữa ba thực đơn phân bố như @tab:khac-nhau; *121 hồ sơ (40%)* đạt từ 5 món trở lên, và không hồ sơ nào dưới 2 món.

#bang((3.4cm, 1fr, 1fr, 1fr, 1fr, 1fr, 1fr), center, ([Số món khác nhau], [2], [3], [4], [5], [6], [7]),
  [Số hồ sơ], [19], [80], [80], [91], [26], [4],
  cap: [Mức khác nhau nhỏ nhất giữa ba thực đơn trên 300 hồ sơ ngẫu nhiên], size: 10pt) <tab:khac-nhau>

=== Khi không lập được thực đơn

Trạng thái trả về có ba mức: *đạt*; *không đủ năng lượng*, trả phương án gần nhất và nói rõ đạt bao nhiêu phần trăm; *không có thực đơn*, trả nguyên nhân theo từng bữa. Hệ thống đếm số món bị loại theo từng lý do, rồi thử bỏ lần lượt từng thực phẩm trong danh sách *cần tránh* xem có giúp ích không. *Dị ứng và kiểu ăn không bao giờ được đề nghị nới.* Khi hồ sơ còn quá ít món đủ bữa để ghép ba bữa không lặp, hệ thống tìm lại với khuôn chỉ gồm món kèm ăn cùng cơm và ghi chú cho người dùng.

== Bài toán 4: Hỏi lại thông tin còn thiếu <sec:suy-dien-lui>

*Phát biểu.* Cho hồ sơ $u$ thiếu một số trường và đích "$x$ phù hợp với $u$". Xác định đích đã chứng minh được, bị bác bỏ, hay còn để ngỏ; nếu để ngỏ thì những câu nào cần hỏi, và hỏi câu nào trước.

Suy diễn tiến gặp hồ sơ chưa khai dị ứng chỉ kết luận được "cả 421 món cần xem xét". Kết luận đó đúng nhưng vô ích. Suy diễn lùi đi từ đích để tìm ra điều còn thiếu.

#thuat-toan([Suy diễn lùi cho đích "$x$ phù hợp"], [ứng viên $x$, hồ sơ $u$, tập câu hỏi được phép $Q$], [_chứng minh được_, _bị bác bỏ_, hoặc _để ngỏ_ kèm các câu cần hỏi],
  (0, [$G <- {x} union "foods"(x)$ #h(1em) _\/\/ theo R02, trạng thái truyền từ nguyên liệu lên_]),
  (0, [$"cản" <- emptyset$; $"hỏi" <- emptyset$]),
  (0, [*với mỗi* $y in G$ và mỗi nhánh luật $r$ kết luận *bị loại* hoặc *cần xem xét* cho $y$ *làm*]),
  (1, [*nếu* $r$ có một điều kiện *sai* *thì* bỏ qua #h(1em) _\/\/ nhánh bị bác bỏ_]),
  (1, [*nếu không*, nếu mọi điều kiện của $r$ đều *đúng* *thì* $"cản" <- "cản" union {(r, y)}$]),
  (1, [*nếu không* $"hỏi" <- "hỏi" union {q in Q | q "ứng với điều kiện chưa có câu trả lời trong" r}$]),
  (0, [*nếu* $"cản" != emptyset$ *thì trả về* bị bác bỏ]),
  (0, [*nếu* $"hỏi" != emptyset$ *thì trả về* để ngỏ, $"hỏi"$; *nếu không* trả về chứng minh được]),
) <alg:lui>

*Chọn câu hỏi.* Danh mục câu hỏi và thứ tự hỏi là tri thức, nằm ở mục `questions` của `rules.json`: chiều cao, cân nặng, giới tính, dị ứng, món cần tránh. Câu có thể khép lại cả bài toán được đặt trước. Mỗi lần chỉ hỏi một câu, trả lời xong thì suy diễn lại. Món đã bị bác bỏ thì *không hỏi gì thêm cho món đó*, vì câu trả lời không thay đổi được kết luận.

#hop([Ví dụ: chị An khi quên khai chiều cao và dị ứng.], [
+ Câu đầu tiên là chiều cao. Nếu chị trả lời 180 cm, BMI $= 72 \/ 1","8^2 = 22","2 < 23$, R12 chặn: cả 421 món bị bác bỏ. Hệ thống dừng và giải thích, *không hỏi dị ứng nữa*.
+ Nếu chị trả lời 158 cm, BMI là 28,8, R12 bị bác bỏ. Hệ thống hỏi tiếp về dị ứng.
+ Chị khai dị ứng đậu phộng: 145 món bị bác bỏ, còn 276 món chứng minh được là phù hợp.
], mau: nen-la)

*Kiểm chứng.* Trên 30 hồ sơ ngẫu nhiên bị xóa bớt thông tin, mỗi hồ sơ xét 421 món, bộ kiểm thử xác nhận: (1) một món được chứng minh khi và chỉ khi suy diễn tiến kết luận *phù hợp*; (2) món đã chứng minh hoặc bị bác bỏ thì điền đủ hồ sơ cũng không đổi kết luận; (3) trả lời hết các câu thì không còn món nào để ngỏ. Tính chất (2) bảo đảm câu nào *không* được hỏi thì đúng là không cần hỏi.

== Bài toán 5: Giải thích kết luận <sec:bt5>

*Phát biểu.* Cho kết luận về $x$, đưa ra chuỗi luật và sự kiện dẫn tới kết luận đó.

Mỗi kết luận trong $J$ là một bản ghi gồm mã luật, giá trị, lý do, sự kiện tiền đề, thành phần truyền lên và ghi chú. Giải thích là việc lần ngược các bản ghi này: từ $x$, theo trường *thành phần truyền lên* đi xuống tới thực phẩm gốc, thu được đường lan truyền và sự kiện ban đầu. Vì vết được ghi *trong lúc* suy diễn, lời giải thích luôn khớp với cách hệ thống thực sự đi đến kết luận.

Kết quả của lệnh giải thích trên dòng lệnh, với hồ sơ thuần chay và món cơm ức gà:

#ma[```text
dish_rice_chicken — Cơm, ức gà và bông cải [dish] với user_quang: BỊ LOẠI
  • R03 (Loại food không phù hợp chế độ ăn): không phù hợp chế độ ăn
      tiền đề: follows_diet(user_quang, diet_vegan) [fact_0558]
      tiền đề: Not(compatible_with_diet(food_chicken_roasted, diet_vegan))
               [negative_fact_0002]
      lan truyền R02: food_chicken_roasted -> dish_rice_chicken
  • R04 (Loại food người dùng cần tránh): người dùng khai báo cần tránh
      tiền đề: avoids_food(user_quang, food_chicken_roasted) [fact_0560]
      ghi chú: người dùng vừa thích vừa cần tránh; ràng buộc tránh thắng sở thích
      lan truyền R02: food_chicken_roasted -> dish_rice_chicken
```]

Cách chuyển vết này thành lời tự nhiên được trình bày ở Chương 6.

== Bài toán 6: Kiểm tra tập luật <sec:bt6>

*Phát biểu.* Cho tập luật $R$ và luật $r: X -> Y$. Xác định $r$ có mâu thuẫn, gây vòng lặp hoặc thừa so với $R' = R without {r}$ hay không.

#thuat-toan([Tính bao đóng bằng bộ đếm tiền đề], [tập sự kiện $X$, tập luật $R$], [bao đóng $X^+_R$],
  (0, [*với mỗi* luật $r$ *làm* $"đếm"[r] <-$ số sự kiện ở vế trái; ghi $r$ vào danh sách chờ của từng sự kiện đó]),
  (0, [$C <- X$; hàng đợi $q <- X$]),
  (0, [*khi* $q$ khác rỗng *làm*]),
  (1, [lấy $a$ khỏi $q$]),
  (1, [*với mỗi* luật $r$ đang chờ $a$ *làm* $"đếm"[r] <- "đếm"[r] - 1$]),
  (2, [*nếu* $"đếm"[r] = 0$ *thì* thêm các sự kiện mới của vế phải $r$ vào $C$ và $q$]),
  (0, [*trả về* $C$]),
) <alg:bao-dong>

#thuat-toan([Kiểm tra một luật mới], [luật $r: X -> Y$, tập luật $R'$], [kết luận và lý do],
  (0, [$C_X <- X^+_(R')$; $C_Y <- (Y union "dữ kiện có sẵn trong" X)^+_(R')$ #h(1em) _\/\/ @alg:bao-dong _]),
  (0, [*nếu* $not Y in C_X$ *thì trả về* mâu thuẫn, kèm luật đã suy ra $not Y$]),
  (0, [*nếu* $X subset.eq C_Y$ *thì trả về* vòng lặp, kèm chuỗi luật khép kín]),
  (0, [*nếu* $Y subset.eq C_X$ *thì trả về* luật thừa, kèm chuỗi luật thay thế]),
  (0, [*trả về* chấp nhận, kèm số ứng viên đổi trạng thái trên các hồ sơ mẫu]),
) <alg:kiem-tra>

Mỗi sự kiện vào hàng đợi đúng một lần và mỗi lần xuất hiện ở vế trái được trừ đúng một lần, nên @alg:bao-dong chạy trong thời gian tuyến tính theo tổng kích thước tập luật. Rà toàn bộ 47 luật mệnh đề cần 47 lần tính bao đóng, gần như tức thời.

*Phân công thuật toán.* Tính bao đóng do Bình cài đặt; phát hiện mâu thuẫn do Chiều; phát hiện vòng lặp do Chương; tối ưu tập luật (rút gọn vế phải, phân rã luật, loại luật thừa, rút gọn vế trái) do Bảo.

*Hai chỗ khác với bài thực hành.* Thứ nhất, bước rút gọn vế trái dùng tiêu chí $Y subset.eq (X without {A})^+_R$ để tập luật mới luôn tương đương tập cũ; tiêu chí trong bài thực hành có thể rút $A, C -> B$ thành $A -> B$ làm mất tương đương, và ở đây mất tương đương nghĩa là có thể loại nhầm hoặc bỏ lọt một món. Thứ hai, khi xét vòng lặp, các dữ kiện như "món dùng nguyên liệu nào" được coi là có sẵn, vì chúng không mất đi trong lúc suy diễn.
