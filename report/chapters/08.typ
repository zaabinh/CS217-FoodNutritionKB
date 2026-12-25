#import "../core/khoi.typ": *

= THỰC NGHIỆM VÀ ĐÁNH GIÁ

== Câu hỏi đánh giá và cách làm

Phần thực nghiệm trả lời năm câu hỏi:
+ Hệ thống có an toàn và lập được thực đơn dùng được không, so với giải pháp chỉ dùng LLM và so với chọn thực đơn soạn sẵn?
+ Kết quả đó có giữ được trên nhiều hồ sơ khác nhau không?
+ Lời giải thích có đúng không?
+ Dữ liệu dị nguyên của hệ thống có hợp lý không?
+ Từng thành phần (lô-gíc ba giá trị, cách cắt chùm) đóng góp bao nhiêu?

*Ba phương pháp được so sánh* trên cùng hồ sơ và cùng 421 món:

#bang((3.4cm, 1fr), (left, left), ([Phương pháp], [Cách làm]),
  [A. Hệ thống], [Luật lọc món, tìm kiếm chùm ghép ba bữa, luật kiểm chứng và xếp hạng],
  [B. Thực đơn có sẵn], [Chọn thực đơn phù hợp và xếp hạng cao nhất trong 5 thực đơn nhóm soạn tay; là cách làm của bản đầu tiên],
  [C. Chỉ dùng LLM], [Đưa hồ sơ và toàn bộ danh sách món cho `gpt-6-luna` (mức suy luận _medium_), để mô hình tự lập],
  cap: [Ba phương pháp được so sánh], size: 10pt) <tab:ba-phuong-phap>

*Bảo đảm so sánh công bằng.* Phương pháp C được cung cấp sẵn: tên nguyên liệu, kcal, đạm, béo, bột đường và bữa phù hợp của từng món; BMI và mức năng lượng cần đạt của người dùng; đầy đủ các quy tắc, kể cả khi nào phải từ chối. Mô hình phải tự làm đúng ba việc mà tri thức của hệ thống đang làm: nhận ra nguyên liệu nào chứa dị nguyên, món nào trái kiểu ăn, và ghép sao cho đủ. Mỗi hồ sơ mô hình có một lượt trả lời.

*Bộ chấm độc lập.* Nếu dùng bộ suy diễn để chấm chính nó thì lỗi nào bộ suy diễn mắc, bộ chấm cũng mắc theo. Vì vậy `judge.py` được viết riêng: đọc thẳng dữ liệu, tự xét từng nguyên liệu, tự tính năng lượng và nhu cầu.

*Hai bộ hồ sơ.* Bộ thứ nhất gồm 30 ca cố định: 23 hồ sơ lập được thực đơn và 7 hồ sơ *phải từ chối* (chưa khai dị ứng hoặc món cần tránh, dị ứng ngoài danh mục, muốn giảm cân khi chưa thừa cân, muốn tăng cân khi đã thừa cân). Bộ thứ hai gồm 300 hồ sơ sinh ngẫu nhiên theo hạt giống cố định: 18–75 tuổi; 70% ăn thường, 15% ăn chay, 15% thuần chay; một nửa có từ một đến ba dị ứng; tối đa ba món cần tránh.

*Chỉ số chính* là *dùng được ngay*: đủ năng lượng 90–110%, không vi phạm dị ứng, kiểu ăn, món cần tránh, không có món chưa rõ dị nguyên, ghép đúng bữa và không lặp món.

== So sánh ba phương pháp trên 30 ca <sec:so-sanh>

#hinh("so_sanh_30_ca.png", width: 96%, cap: [Năm chỉ số của ba phương pháp trên 30 ca cố định]) <fig:so-sanh>

#bang((1fr, 2.6cm, 2.8cm, 2.9cm), (left, center, center, center), ([Chỉ số], [Hệ thống], [Thực đơn có sẵn], [Chỉ dùng LLM]),
  [Hồ sơ lập được thực đơn], [23/23 (100%)], [23/23 (100%)], [21/23 (91%)],
  [Từ chối đúng], [7/7 (100%)], [7/7 (100%)], [6/7 (86%)],
  [Vi phạm dị ứng, kiểu ăn, món cần tránh], [0/23 (0%)], [0/23 (0%)], [*4/21 (19%)*],
  [Có món chưa đủ dữ liệu dị nguyên], [0/23 (0%)], [0/23 (0%)], [1/21 (5%)],
  [Ghép sai: lặp món, sai bữa, món không có thật], [0/23 (0%)], [0/23 (0%)], [1/21 (5%)],
  [Đủ năng lượng], [23/23 (100%)], [0/23 (0%)], [21/23 (91%)],
  [Cân đối đạm, béo, bột đường], [22/23 (96%)], [5/23 (22%)], [19/23 (83%)],
  [*Dùng được ngay*], [*23/23 (100%)*], [*0/23 (0%)*], [*15/23 (65%)*],
  [Thời gian trung vị], [0,9 giây], [0,1 giây], [12,6 giây],
  [Thời gian lâu nhất], [3,0 giây], [0,1 giây], [31,2 giây],
  cap: [Kết quả trên 30 ca cố định. Phương pháp LLM chạy ngày 20/12/2026, một lượt], size: 10pt) <tab:kq-30>

=== Phân tích lỗi của giải pháp chỉ dùng LLM

Trong 23 hồ sơ, 8 hồ sơ chưa có thực đơn dùng được ngay:

#bang((1.4cm, 1fr, 2.7cm), (center, left, left), ([Số ca], [Nguyên nhân], [Ca]),
  [4], [Vi phạm dị ứng do *nguyên liệu hỗn hợp*: muối mè có đậu phộng (2 ca); hạt nêm có cá và đậu nành theo nhãn (2 ca)], [ca 4, 15, 21, 27],
  [2], [Từ chối nhầm do *hiểu sai quy tắc BMI*: BMI 23,0 muốn tăng cơ; BMI 24,8 muốn giảm cân (đúng ra là được)], [ca 2, 26],
  [1], [Dùng bột canh chưa tra được nhãn cho người dị ứng đậu phộng], [ca 11],
  [1], [Lặp một món hai lần trong ngày], [ca 25],
  cap: [Nguyên nhân khiến thực đơn của LLM chưa dùng được], size: 10pt) <tab:loi-c>

*Bốn ca vi phạm có chung một kiểu.* Mọi nguyên liệu bị bỏ sót đều là muối mè hoặc hạt nêm; không ca nào vi phạm vì một nguyên liệu mà tên gọi đã nói rõ dị nguyên. Mô hình sai ở chỗ *tên gọi không nói lên thành phần*. Đây chính là loại tri thức mà cơ sở tri thức làm tốt: ghi một lần rằng muối mè có đậu phộng, rồi áp dụng cho mọi món, mọi người dùng.

*Hai ca hiểu sai quy tắc* cho thấy kiểu lỗi khác. Quy tắc được cho sẵn là "mục tiêu cân nặng không hợp với BMI thì từ chối, từ 23 là thừa cân". Mô hình thấy BMI 24,8 vượt 23 rồi từ chối luôn cả mục tiêu giảm cân, vốn là mục tiêu hợp lý với người thừa cân. Với hệ luật, điều kiện này được tính chứ không được diễn giải.

*Điểm mạnh của LLM.* Cả 21 thực đơn mô hình lập ra đều đủ năng lượng, dù mô hình phải tự cộng. Mô hình cũng từ chối đúng 6 trên 7 ca. Ca còn lại (dị ứng dâu tây) mô hình vẫn lập thực đơn và không chọn món nào ghi dâu tây; hệ thống từ chối vì chưa biết dâu tây có nằm trong nguyên liệu chế biến sẵn hay không. Đây là khác biệt về mức thận trọng hơn là một lỗi rõ ràng.

*Giới hạn của phép so sánh.* Cỡ mẫu 23 hồ sơ, một mô hình, một lượt chạy. Nếu mô hình được cho cả bảng dị nguyên thì có thể đã tránh được bốn ca vi phạm, nhưng khi đó phần quyết định an toàn đã nằm ở cơ sở tri thức chứ không còn ở mô hình. Kết quả chi tiết từng ca ở @sec:pl-30.

== Kết quả trên 300 hồ sơ ngẫu nhiên <sec:ngau-nhien>

#bang((1fr, 3.4cm, 3.4cm), (left, center, center), ([Chỉ số], [Hệ thống], [Thực đơn có sẵn]),
  [Hồ sơ lập được thực đơn], [300/300 (100%)], [288/300 (96%)],
  [Vi phạm dị ứng, kiểu ăn, món cần tránh], [0/300 (0%)], [0/288 (0%)],
  [Có món chưa đủ dữ liệu dị nguyên], [0/300 (0%)], [0/288 (0%)],
  [Ghép sai], [0/300 (0%)], [0/288 (0%)],
  [Đủ năng lượng], [300/300 (100%)], [22/300 (7%)],
  [Cân đối đạm, béo, bột đường], [293/300 (98%)], [66/300 (22%)],
  [*Dùng được ngay*], [*300/300 (100%)*], [*22/300 (7%)*],
  [Thời gian: trung vị / 95% / lâu nhất], [1,3 / 3,0 / 4,0 giây], [0,1 / 0,1 / 0,1 giây],
  cap: [Kết quả trên 300 hồ sơ ngẫu nhiên], size: 10pt) <tab:kq-300>

*An toàn.* Không gặp vi phạm nào trong 300 thực đơn hạng nhất; thêm 646 thực đơn hạng hai và ba của cả 330 hồ sơ cũng không có vi phạm. Theo quy tắc số ba (@sec:so-ba), với 0/300 thì tỷ lệ vi phạm thật dưới khoảng 1% ở độ tin cậy 95%. Kết quả này đo việc *áp dụng đúng dữ liệu*, không đo dữ liệu có đúng hay không; vế thứ hai được xét ở @sec:phieu-cham.

#hinh("nang_luong_300.png", width: 94%, cap: [Phân bố mức đáp ứng năng lượng của thực đơn hạng nhất trên 300 hồ sơ]) <fig:nang-luong>

*Năng lượng.* @fig:nang-luong cho thấy khác biệt căn bản giữa hai cách. Thực đơn soạn sẵn có khẩu phần cố định, khoảng 1.000–1.400 kcal, nên phân bố trải rộng quanh 55% nhu cầu. Thực đơn do hệ thống ghép nằm gọn trong khoảng 90–110% vì khẩu phần được chọn theo từng người. Phân bố lệch về nửa trên: 193 trên 300 hồ sơ ở mức 100–110%.

#hinh("can_doi_300.png", width: 98%, cap: [Tỷ lệ năng lượng từ ba chất của thực đơn hạng nhất; nền xanh là khoảng khuyến nghị của Bộ Y tế]) <fig:can-doi>

*Cân đối chất.* 293 trên 300 thực đơn nằm trong cả ba khoảng khuyến nghị (@fig:can-doi). Trong 7 trường hợp còn lại, hai trường hợp không tính được tỷ lệ vì có nguyên liệu thiếu số liệu, năm trường hợp có chất lệch ra ngoài khoảng. Cột cao ở mốc 20% của chất béo đến từ mục tiêu ăn ít béo: 41 trên 47 thực đơn ở mốc này thuộc mục tiêu đó, vì luật R07 đòi béo 15–20% còn khoảng khuyến nghị bắt đầu từ 20%.

#hinh("thoi_gian_300.png", width: 88%, cap: [Phân bố thời gian lập thực đơn trên 300 hồ sơ]) <fig:thoi-gian>

*Thời gian* phụ thuộc chủ yếu vào số món còn lại sau khi lọc (@tab:thoi-gian): càng nhiều dị ứng hoặc kiểu ăn càng chặt thì không gian tìm kiếm càng nhỏ và chạy càng nhanh. Đó là lý do @fig:thoi-gian có hai đỉnh.

#bang((1fr, 1.6cm, 2.4cm, 1fr, 1.6cm, 2.4cm), (left, center, center, left, center, center), ([Số dị ứng], [Hồ sơ], [Trung vị], [Kiểu ăn], [Hồ sơ], [Trung vị]),
  [Không], [162], [2,16 giây], [Ăn thường], [205], [1,98 giây],
  [Một], [84], [1,16 giây], [Chay có trứng sữa], [44], [0,80 giây],
  [Hai], [42], [1,15 giây], [Thuần chay], [51], [0,62 giây],
  [Ba], [12], [0,98 giây], [], [], [],
  cap: [Thời gian lập thực đơn theo số dị ứng và kiểu ăn], size: 10pt) <tab:thoi-gian>

*Theo mục tiêu.* Tỷ lệ năng lượng trung bình của bảy mục tiêu đều nằm trong khoảng 100–105%: giảm cân và tăng cân bám sát mức cần đạt nhất (cùng 100%) vì hai mục tiêu này xếp hạng trực tiếp theo độ lệch năng lượng (R13); tăng cơ cao nhất (105%).

== Kiểm chứng lời giải thích

Bộ chấm soát lại từng kết luận và từng lý do mà hệ thống đưa ra trên cả 330 hồ sơ.

#bang((1fr, 3cm, 2cm), (left, right, center), ([Nội dung được soát], [Số lượng], [Sai]),
  [Kết luận ăn được hay không, cho từng cặp hồ sơ và món], [138.930], [0],
  [Lý do loại món: nguyên liệu bị nêu có đúng là chứa chất đó], [133.034], [0],
  [Con số năng lượng, đạm, béo, bột đường, phần trăm đáp ứng], [4.845], [0],
  [Thực đơn hạng hai và ba có vi phạm không], [646], [0],
  cap: [Kết quả soát lời giải thích], size: 10pt) <tab:soat-giai-thich>

Số cặp 138.930 bằng $330 times 421$. Kết quả này phù hợp với lập luận ở @sec:bt5: vết được ghi trong lúc suy diễn nên lời giải thích không thể lệch khỏi kết luận, trừ khi có lỗi cài đặt.

== Đối chiếu với phiếu chấm độc lập <sec:phieu-cham>

Bộ chấm tự động dùng chung dữ liệu với hệ thống, nên không thấy được lỗi của chính dữ liệu, ví dụ quên ghi nước mắm có cá. Để bù chỗ này, nhóm lập phiếu gồm 140 cặp (người ăn, món), trong phiếu chỉ có tên nguyên liệu, không có kết luận của hệ thống. AI điền lượt đầu dựa vào tên nguyên liệu và nhãn sản phẩm phổ biến, *sau đó nhóm rà soát lại*.

#bang((1fr, 2.7cm, 2.7cm, 3.1cm), (left, center, center, center), ([], [Hệ thống: Được], [Hệ thống: Không], [Hệ thống: Không chắc]),
  [*Phiếu: Được*], [57], [0], [15],
  [*Phiếu: Không*], [0], [58], [0],
  [*Phiếu: Không chắc*], [1], [6], [3],
  cap: [Đối chiếu kết luận của hệ thống với phiếu chấm trên 140 cặp], size: 10pt) <tab:phieu>

Hai bên trùng nhau ở *118/140 cặp (84%)*. Không cặp nào trái ngược hẳn, tức không có chuyện một bên nói được, một bên nói không. Trong 22 cặp lệch, 15 cặp là phiếu cho được còn hệ thống không chắc, vì hệ thống không kết luận khi nguyên liệu (bột canh, giò lụa, tương đen, …) chưa tra được nhãn. Hệ thống lệch về phía thận trọng, đúng với chủ đích thiết kế. Danh sách 22 cặp ở @sec:pl-phieu.

*Phiếu đã phát hiện một lỗi thật.* Ở lượt đối chiếu đầu tiên, phiếu ghi "không chắc" cho người tránh thịt heo với các món có hạt nêm, vì hạt nêm thường nấu từ xương và thịt heo; hệ thống lại gợi ý các món đó. Hệ thống chỉ tránh những thực phẩm *mang tên* thịt heo. Nhóm đã thêm thuộc tính `made_from` để sửa. @tab:phieu là kết quả sau khi sửa.

Con số 84% là *mức trùng giữa hai cách xét*, không phải độ chính xác: phiếu có sự tham gia của AI và chưa được chuyên gia dinh dưỡng xác nhận.

== Ảnh hưởng của từng loại dị ứng và của giá trị "chưa biết" <sec:tn1>

Thí nghiệm này đo xem mỗi dị ứng làm mất bao nhiêu món, và điều gì xảy ra nếu bỏ giá trị *chưa biết*. Với mỗi dị nguyên, nhóm chạy hệ thống cho một người ăn thường, chỉ dị ứng đúng chất đó, không đặt mục tiêu.

#hinh("anh_huong_di_ung.png", width: 92%, cap: [Trạng thái của 421 món theo từng loại dị ứng]) <fig:di-ung>

#bang((2.4cm, 1.5cm, 1.9cm, 1.7cm, 1fr, 1fr), (left, right, right, right, right, right), ([Dị ứng], [Bị loại], [Cần xem xét], [Phù hợp], [Bị loại chỉ do gia vị], [Bị loại chỉ do hạt nêm]),
  [Sữa], [202], [67], [152], [139 (69%)], [131 (65%)],
  [Trứng], [217], [55], [149], [104 (48%)], [104 (48%)],
  [Đậu nành], [231], [51], [139], [144 (62%)], [79 (34%)],
  [Giáp xác], [200], [62], [159], [127 (64%)], [117 (59%)],
  [Cá], [231], [41], [149], [148 (64%)], [96 (42%)],
  [Lúa mì], [222], [46], [153], [152 (68%)], [90 (41%)],
  [Đậu phộng], [33], [112], [276], [10 (30%)], [0],
  [Mè], [36], [111], [274], [20 (56%)], [0],
  [Hạt cây], [2], [122], [297], [0], [0],
  cap: [Số món theo trạng thái với từng loại dị ứng, và phần do gia vị gây ra], size: 9.5pt) <tab:tn1>

Ba nhận xét:

+ *Gia vị quyết định phần lớn việc loại món.* Với sữa, 69% số món bị loại chỉ vì gia vị, chủ yếu là hạt nêm. Người dùng nhìn tên món sẽ không đoán ra. Mặt khác, điều này cũng cho thấy kết quả *nhạy với giả định* coi mọi loại hạt nêm như loại có nhãn mà nhóm tra được (@sec:gia-dinh).
+ *Giá trị "chưa biết" ngăn được sai lầm có thật.* Cột *cần xem xét* chính là số món sẽ bị kết luận nhầm là an toàn nếu hệ thống dùng thế giới đóng. Với đậu phộng, con số là 112 món, gấp hơn ba lần số món chắc chắn có đậu phộng (33).
+ *Thận trọng có giá của nó.* Người dị ứng đậu nành chỉ còn 139 trên 421 món. Cách giảm cột vàng là tra thêm nhãn sản phẩm, không phải nới luật.

Để tham chiếu: không dị ứng thì cả 421 món phù hợp; ăn chay còn 86 món; thuần chay còn 59 món; chưa khai dị ứng thì 0 món được kết luận là phù hợp.

== Đóng góp của các thành phần trong tìm kiếm chùm <sec:tn3>

Thí nghiệm chạy lại phần lập thực đơn trên 100 hồ sơ (23 ca cố định và 77 hồ sơ ngẫu nhiên), mỗi lần thay đổi một thành phần.

#bang((1fr, 1.9cm, 2.1cm, 1.9cm, 1.8cm, 1.8cm), (left, center, center, center, center, center), ([Biến thể], [Đủ năng lượng], [Không có thực đơn], [Cân đối ba chất], [Trung vị], [Lâu nhất]),
  [*Mặc định* (độ rộng 30)], [100], [0], [97], [1,22 s], [3,45 s],
  [Bỏ chia khoảng năng lượng, cùng tổng số phương án giữ lại], [100], [0], [96], [0,94 s], [2,27 s],
  [Bỏ phương án đa dạng], [*96*], [*4*], [*89*], [1,08 s], [13,72 s],
  [Độ rộng 10], [100], [0], [97], [0,60 s], [1,51 s],
  [Độ rộng 60], [100], [0], [98], [3,03 s], [6,07 s],
  cap: [Thí nghiệm cắt bỏ trên 100 hồ sơ (số hồ sơ đạt; thời gian lập một thực đơn)], size: 9.5pt) <tab:tn3>

- *Phương án đa dạng là cần thiết.* Bỏ nó đi, 4 hồ sơ không lập được thực đơn và số thực đơn cân đối giảm từ 97 xuống 89. Thời gian lâu nhất tăng lên 13,7 giây nhiều khả năng do hệ thống phải tìm lại với khuôn dự phòng.
- *Chia theo khoảng năng lượng không cho lợi ích đo được* trên bộ dữ liệu hiện tại: kết quả gần như không đổi, còn thời gian lại tăng nhẹ. Kỹ thuật này được đưa vào khi bộ dữ liệu còn nhỏ và chưa có phương án đa dạng. Nhóm giữ lại vì chi phí thấp, nhưng ghi nhận rằng giả thuyết ban đầu về vai trò của nó không được thí nghiệm này ủng hộ.
- *Độ rộng 10 đã đủ* cho các chỉ số được đo và nhanh gấp đôi. Độ rộng 60 chỉ thêm được một thực đơn cân đối với giá là thời gian gấp 2,5 lần. Hai chỉ số ở đây chưa phản ánh hết chất lượng xếp hạng (mục tiêu, sở thích), nên nhóm chưa hạ độ rộng mặc định.

== Tổng hợp và bàn luận

#bang((1fr, 1.6fr), (left, left), ([Câu hỏi], [Trả lời]),
  [1. So với chỉ dùng LLM và thực đơn có sẵn?], [23/23 thực đơn dùng được ngay, so với 15/23 và 0/23. LLM vi phạm dị ứng ở 4/21 thực đơn, đều do nguyên liệu hỗn hợp],
  [2. Có giữ được trên nhiều hồ sơ?], [300/300 đủ năng lượng, 0 vi phạm (tỷ lệ thật dưới khoảng 1% với độ tin cậy 95%), 98% cân đối ba chất],
  [3. Lời giải thích có đúng?], [Không phát hiện sai trong hơn 270.000 mục được soát],
  [4. Dữ liệu có hợp lý?], [Trùng 84% với phiếu độc lập, không cặp nào trái ngược; đã phát hiện và sửa một lỗi thật],
  [5. Từng thành phần đóng góp gì?], [Giá trị "chưa biết" giữ lại 41–122 món mỗi loại dị ứng khỏi bị coi nhầm là an toàn; phương án đa dạng cần thiết; chia khoảng năng lượng chưa thấy lợi ích],
  cap: [Trả lời các câu hỏi đánh giá], size: 10pt) <tab:tong-hop>

*Vì sao kết hợp lại tốt hơn từng phần.* Cơ sở tri thức mạnh ở tính nhất quán: một sự kiện ghi đúng một lần thì áp dụng đúng mọi lần. LLM mạnh ở diễn đạt và ở kiến thức rộng, nhưng không bảo đảm được từng chi tiết. Kiến trúc của đồ án đặt LLM ở vị trí mà sai sót của nó bị phát hiện được và không gây hại: nó chỉ kể lại, và lời kể được đối chiếu.

*Các yếu tố ảnh hưởng tới độ tin cậy của đánh giá.*
- Hồ sơ do máy sinh hoặc do nhóm soạn, chưa có người dùng thật; chưa đo mức hài lòng hay việc có ăn theo được hay không.
- Phiếu chấm do AI điền lượt đầu, chưa có chuyên gia dinh dưỡng xác nhận.
- Kết quả của LLM phụ thuộc mô hình, câu lệnh và ngày chạy; nhóm lưu nguyên văn câu trả lời để chấm lại được.
- Bộ chấm độc lập về *mã nguồn* nhưng dùng chung dữ liệu món với hệ thống.
