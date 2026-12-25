#import "../core/khoi.typ": *

= THU THẬP VÀ BIỂU DIỄN TRI THỨC

== Thu thập tri thức <sec:thu-thap>

=== Nguồn tri thức

Tri thức của hệ thống chia làm ba loại, lấy từ ba nhóm nguồn khác nhau: *tri thức chuyên môn* (nhu cầu, ngưỡng, định nghĩa) từ tài liệu của cơ quan y tế và bài báo khoa học; *dữ liệu* (món ăn, hàm lượng) từ các bộ dữ liệu; và *tri thức thiết kế* do nhóm quyết định khi không có nguồn nào nêu. Loại thứ ba luôn được ghi rõ là `source_design` để không lẫn với tri thức có căn cứ. @tab:nguon liệt kê các nguồn chính trong tổng số 30 nguồn được khai báo ở `facts.json` và `facts_dataset.json`.

#bang((1fr, 1.25fr, 2.6cm), (left, left, left), ([Nguồn], [Tri thức lấy ra], [Dùng ở]),
  [Nhu cầu dinh dưỡng khuyến nghị cho người Việt Nam, Bộ Y tế 2016 @byt2016rda], [Năng lượng theo tuổi, giới, vận động; hệ số PAL; cân nặng, chiều cao tham chiếu; tỷ lệ đạm, béo, bột đường; chất xơ, canxi; vai trò của từng chất], [R10, R17, R19, R20, R22],
  [Hướng dẫn chẩn đoán và điều trị béo phì, Bộ Y tế 2022 @byt2022beophi], [Ngưỡng thừa cân BMI 23], [R12, R21],
  [Mifflin và cộng sự 1990 @mifflin1990], [Công thức năng lượng khi nghỉ], [R19],
  [AHA/ACC/TOS 2013 @jensen2014], [Mức thâm hụt và mức ăn tối thiểu khi giảm cân], [R11, R12, R13],
  [NHS @nhsweight @nhsvegetarian @nhsvegan], [Mức ăn thêm khi tăng cân; định nghĩa ăn chay, thuần chay], [R03, R11],
  [ISSN 2017 @jager2017issn], [Lượng đạm khi tăng cơ], [R20],
  [FDA @fda2026allergy], [Chín nhóm dị nguyên], [R01, R05],
  [Dietary Guidelines for Americans @dga2020], [Các nhóm thực phẩm cốt lõi], [R14],
  [Trung tâm Dinh dưỡng TP.HCM @huong_thucdon], [Phần năng lượng của mỗi bữa; mức chấp nhận được của ba chất], [R18, khung bữa],
  [Món Ngon Mỗi Ngày @monngon2026], [218 món: nguyên liệu, định lượng, số người ăn], [Sự kiện],
  [Viện Dinh dưỡng, giá trị dinh dưỡng món ăn @nin2026dish], [190 món: thành phần và số gam cho một suất], [Sự kiện],
  [Bảng thành phần thực phẩm Việt Nam 2007 @fct2007; CSDL Viện Dinh dưỡng @nin2026food], [Năng lượng, đạm, béo, bột đường, canxi trên 100 g], [Sự kiện],
  [USDA SR28, SR Legacy @usdasr28 @usdasrlegacy], [Tổng chất xơ; thực phẩm không có trong bảng Việt Nam], [Sự kiện],
  [Nhãn sản phẩm @ajilabels], [Dị nguyên của hạt nêm, bột chiên, gia vị lẩu], [Sự kiện],
  cap: [Các nguồn tri thức chính], size: 9.5pt) <tab:nguon>

=== Quy trình thu thập và làm sạch

@fig:quy-trinh-du-lieu tóm tắt đường đi của dữ liệu từ nguồn vào cơ sở tri thức.

#khung(16.6, 6.5, {
  o(0, 0.2, 3.5, 1.35, [Món Ngon Mỗi Ngày], phu: [trang công thức], nen: nen-vang)
  o(0, 1.95, 3.5, 1.35, [Viện Dinh dưỡng], phu: [bảng món, dạng ảnh], nen: nen-vang)
  o(0, 3.7, 3.5, 1.35, [Bảng 2007, USDA], phu: [hàm lượng trên 100 g], nen: nen-vang)
  o(4.6, 0.9, 3.4, 1.7, [Thu thập, tách], phu: [tên, lượng, đơn vị; chuẩn hóa tên, quy đổi ra gam], nen: nen-xanh)
  o(9, 0.9, 3, 1.7, [492 món gốc], phu: [`data/dishes.json`], nen: white)
  o(9, 3.6, 3, 1.5, [Biên tập], phu: [`foods.json`, `decisions.json`], nen: nen-xanh)
  o(13.1, 0.9, 3.4, 1.7, [Kiểm tra, dựng], phu: [`import_dataset.py`; có lỗi thì không ghi], nen: nen-xanh)
  o(13.1, 3.6, 3.4, 1.5, [408 món vào CSTT], phu: [`facts_dataset.json`], nen: nen-la)
  ten(((3.5, 0.87), (4.05, 0.87), (4.05, 1.45), (4.6, 1.45)))
  ten(((3.5, 2.62), (4.05, 2.62), (4.05, 2.05), (4.6, 2.05)))
  ten(((8, 1.75), (9, 1.75)))
  ten(((12, 1.75), (13.1, 1.75)))
  ten(((12, 4.0), (12.55, 4.0), (12.55, 2.3), (13.1, 2.3)))
  ten(((3.5, 4.37), (9, 4.37)))
  ten(((14.8, 2.6), (14.8, 3.6)))
  chu(9, 5.35, [quyết định của người biên tập, ghi kèm lý do], w: 7.5, al: left)
}, cap: [Quy trình đưa dữ liệu món ăn vào cơ sở tri thức]) <fig:quy-trinh-du-lieu>

Dữ liệu gốc gồm 492 món do nhóm thu thập và chuẩn hóa. Khi đưa vào hệ thống, chương trình nhập kiểm tra từng món theo các tiêu chí dưới đây; dòng nào không đạt thì *không ghi gì cả* cho tới khi được sửa, tránh để dữ liệu nửa vời lọt vào.

- Mọi nguyên liệu phải có mã thực phẩm, nhóm, thông tin dị nguyên và kiểu ăn. Chưa biết thì phải ghi rõ là *chưa biết*.
- Nguyên liệu không ghi lượng phải có quyết định tường minh: tính bao nhiêu gam, hoặc bỏ qua kèm lý do. Nguyên liệu có dị nguyên thì không được bỏ qua.
- Tên món gợi ý một dị nguyên mà công thức không có thì phải xem lại.
- Với món của Viện Dinh dưỡng, năng lượng hệ thống tính được phải khớp với số in trên bảng trong khoảng 0,7–1,4 lần. Trên 190 món đã nhập, tỷ số này có trung vị 1,00.

Từ 492 món còn 408 món. @tab:lam-sach nêu các vấn đề tiêu biểu. Cộng với 13 món nhóm tự soạn từ đầu đồ án, hệ thống có 421 món.

#bang((1fr, 1fr), (left, left), ([Vấn đề trong dữ liệu gốc], [Cách xử lý]),
  [Cháo trắng quy đổi ra gạo theo hệ số của cơm nên dư gạo 3–4 lần (7 món)], [Sửa 2 món, bỏ 5 món đã có món cùng loại],
  [Nhiều bản gần giống nhau của một món (phở bò chín, phở bò chín 24h, …)], [Giữ một bản],
  [Thiếu nguyên liệu chính: bánh pancake không có bột, cá rim không có cá], [Bỏ; cơm chiên thiếu cơm thì thêm một chén và ghi chú],
  [Tên chỉ là giá tiền, tên quán hoặc nhãn hiệu], [Bỏ hoặc đổi tên],
  [Tính cả đĩa rau 250–400 g, trái cây cả vỏ], [Chia hai người, hoặc đặt lại phần ăn được],
  [Bánh đa cua, bún riêu cua không ghi lượng cua], [Thêm 20 g cua, để người dị ứng giáp xác không bị gợi ý nhầm],
  cap: [Các vấn đề tiêu biểu khi làm sạch dữ liệu], size: 10pt) <tab:lam-sach>

=== Các giả định <sec:gia-dinh>

Công thức nấu ăn hiếm khi ghi đủ lượng gia vị, nên nhóm phải đặt một số giả định. Các giả định này đều được ghi nguồn `source_design` và hiện trong ghi chú của món trên giao diện.

- Dầu ăn, nước mắm, nước tương, mayonnaise không ghi lượng: 5 g mỗi phần. Bột chiên giòn, bột chiên xù: 15 g; bột tẩm khô: 7 g theo hướng dẫn trên nhãn.
- Hạt nêm: 3 g mỗi phần, bằng một khẩu phần trên nhãn. Mọi loại hạt nêm trong công thức được coi như loại có nhãn mà nhóm tra được.
- Câu "không dành cho người nhạy cảm với…" trên nhãn được hiểu là *có chứa*. Gluten được xếp vào nhóm lúa mì.
- Chất xơ lấy theo tổng chất xơ của USDA, vì bảng Việt Nam 2007 chỉ có xơ thô, thấp hơn tổng chất xơ.
- Khối lượng tính theo lúc chưa nấu; chưa tính hao hụt khi chế biến.
- Dầu hào, sa tế, bột canh, tương đen, giò chả, xúc xích… chưa tra được nhãn thì dị nguyên để *chưa biết*.

Giả định về hạt nêm có ảnh hưởng lớn nhất tới kết quả: @sec:tn1 cho thấy riêng nó khiến hàng trăm lượt món bị loại. Nhóm chấp nhận đánh đổi này vì sai theo hướng loại nhầm thì mất một lựa chọn, còn sai theo hướng bỏ sót có thể gây hại.

== Mô hình biểu diễn tri thức <sec:mo-hinh>

Cơ sở tri thức là bộ năm
$ K = (C, A, "Rel", F, R) $

#bang((1.5cm, 1fr, 3.4cm), (center, left, left), ([Ký hiệu], [Định nghĩa], [Quy mô]),
  [$C$], [Tập khái niệm], [11],
  [$A$], [$A(c) = {(a, tau, kappa)}$: tên thuộc tính $a$, kiểu $tau$, ràng buộc $kappa$ (bắt buộc, tập giá trị, giá trị nhỏ nhất, …)], [53 thuộc tính],
  [$"Rel"$], [$r = ("tên", "dom", "ran", "card", E_"attr", "neg")$: miền, miền giá trị, bội số hai chiều, thuộc tính trên cạnh, chính sách phủ định], [13 quan hệ],
  [$F$], [$F = (E, F^+, F^-, S)$: thực thể, cạnh khẳng định, cạnh phủ định tường minh, nguồn], [9.126 cạnh $F^+$, 11 cạnh $F^-$, 30 nguồn],
  [$R$], [$rho = ("id", "pha", "ưu tiên", "loại", "VT", "VP", "nguồn")$], [22 luật],
  cap: [Năm thành phần của mô hình tri thức], size: 10pt) <tab:nam-thanh-phan>

=== Khái niệm và thuộc tính

@tab:khai-niem liệt kê mười một khái niệm; danh sách đủ 53 thuộc tính ở @sec:pl-thuoc-tinh. Ba lựa chọn đáng chú ý khi thiết kế khái niệm:

- *Hàm lượng là một khái niệm riêng* chứ không phải thuộc tính số của thực phẩm. Nhờ vậy mỗi con số mang theo được nguồn, mã bản ghi và trạng thái *đã biết* hay *chưa biết*. Có 2.074 bản ghi đã biết và 50 bản ghi chưa biết; giá trị chưa biết được ghi là `null`, không bao giờ ghi 0.
- *Thực phẩm tách theo trạng thái.* Gạo sống và cơm chín là hai thực thể, vì 100 g của chúng khác nhau gần ba lần về năng lượng.
- *Thuộc tính `made_from`* ghi nguyên liệu gốc khi tên gọi không nói ra, ví dụ hạt nêm nấu từ thịt heo. Thuộc tính này được thêm sau khi phiếu chấm độc lập phát hiện người tránh thịt heo vẫn được gợi ý món có hạt nêm (@sec:phieu-cham).

#bang((3cm, 1fr, 5cm, 1.5cm), (left, left, left, right), ([Khái niệm], [Ý nghĩa], [Thuộc tính tiêu biểu], [Thực thể]),
  [`food`], [Thực phẩm, tách theo trạng thái sống, chín, khô], [`common_name`, `food_state`, `origin`, `allergen_status`, `diet_status`, `made_from`], [354],
  [`food_group`], [Nhóm thực phẩm], [`criterion`], [7],
  [`nutrient`], [Chất dinh dưỡng, gồm cả năng lượng], [`unit`, `purpose`], [6],
  [`nutrient_content`], [Hàm lượng một chất trong 100 g thực phẩm], [`value`, `basis_g`, `status`, `source_id`, `source_record_id`], [2.124],
  [`allergen`], [Nhóm chất gây dị ứng], [`description`], [9],
  [`dish`], [Món ăn có công thức định lượng], [`servings`, `role`, `recipe_status`, `recipe_url`], [421],
  [`meal`], [Một bữa ăn cụ thể], [`meal_type`], [15],
  [`menu`], [Thực đơn một ngày], [`scope`], [5],
  [`meal_slot`], [Khung bữa sáng, trưa, tối], [`energy_share_min`, `energy_share_max`], [3],
  [`user_profile`], [Hồ sơ người dùng], [`context`, `nutrition_goal`, `allergy_status`, `avoid_status`], [7 mẫu],
  [`diet_pattern`], [Kiểu ăn], [`policy_description`, `policy_status`], [3],
  cap: [Mười một khái niệm của mô hình], size: 9.5pt) <tab:khai-niem>

=== Quan hệ

#khung(16.8, 9.6, {
  o(0.1, 0.4, 2.7, 1, [`menu`], nen: nen-vang)
  o(4.3, 0.4, 2.7, 1, [`meal`], nen: nen-vang)
  o(8.5, 0.4, 2.7, 1, [`dish`], nen: nen-vang)
  o(13.8, 0.4, 2.9, 1, [`meal_slot`], nen: nen-xam)
  o(8.5, 4.3, 2.7, 1.1, [`food`], nen: nen-vang)
  o(13.8, 2.6, 2.9, 1, [`food_group`], nen: nen-xam)
  o(13.3, 5.0, 3.4, 1, [`nutrient_content`], nen: nen-xanh)
  o(13.8, 8.2, 2.9, 1, [`nutrient`], nen: nen-xanh)
  o(0.1, 4.3, 2.9, 1.1, [`user_profile`], nen: nen-la)
  o(8.5, 8.2, 2.7, 1, [`allergen`], nen: nen-do)
  o(3.6, 8.2, 2.9, 1, [`diet_pattern`], nen: nen-do)
  ten(((2.8, 0.9), (4.3, 0.9))); chu(2.55, 0.0, [`contains_meal`], w: 2.1, co: 7.5pt)
  ten(((7.0, 0.9), (8.5, 0.9))); chu(6.7, 0.0, [`contains_dish`], w: 2.1, co: 7.5pt)
  ten(((11.2, 0.9), (13.8, 0.9))); chu(11.3, 0.45, [`suitable_for`], w: 2.4, co: 7.5pt)
  ten(((9.85, 1.4), (9.85, 4.3))); chu(6.9, 2.5, [`uses_ingredient` \ (số gam)], w: 2.8, co: 7.5pt, al: right)
  ten(((11.2, 4.55), (12.2, 4.55), (12.2, 3.1), (13.8, 3.1))); chu(12.35, 3.85, [`belongs_to_group`], w: 3.4, co: 7.5pt, al: left)
  ten(((11.2, 5.15), (12.2, 5.15), (12.2, 5.5), (13.3, 5.5))); chu(10.75, 5.75, [`has_nutrient_` \ `content`], w: 2.3, co: 7.5pt, al: right)
  ten(((15.2, 6.0), (15.2, 8.2))); chu(12.2, 6.9, [`measures_nutrient`], w: 2.9, co: 7.5pt, al: right)
  ten(((3.0, 4.6), (8.5, 4.6))); chu(3.3, 4.12, [`avoids_food`, `prefers_food`], w: 4.8, co: 7.5pt)
  ten(((0.9, 5.4), (0.9, 9.5), (8.9, 9.5), (8.9, 9.2)), mau: rgb("#b91c1c")); chu(1.0, 7.4, [`allergic_to`], w: 2.2, co: 7.5pt, al: left)
  ten(((2.4, 5.4), (2.4, 6.9), (4.4, 6.9), (4.4, 8.2)), mau: rgb("#b91c1c")); chu(2.5, 6.45, [`follows_diet`], w: 2.1, co: 7.5pt, al: left)
  ten(((9.85, 5.4), (9.85, 8.2)), mau: rgb("#b91c1c")); chu(9.95, 7.3, [`contains_` \ `allergen` (±)], w: 2.1, co: 7.5pt, al: left)
  ten(((8.9, 5.4), (8.9, 6.9), (5.6, 6.9), (5.6, 8.2)), mau: rgb("#b91c1c")); chu(5.3, 6.45, [`compatible_with_diet` (±)], w: 3.7, co: 7.5pt)
}, cap: [Mạng khái niệm và 13 quan hệ. Dấu (±) là quan hệ có ba giá trị chân lý; mũi tên đỏ là quan hệ liên quan đến an toàn]) <fig:khai-niem>

#bang((1.35cm, 3.9cm, 3.6cm, 1.9cm, 1fr), (left, left, left, center, left), ([Mã], [Quan hệ], [Miền → miền giá trị], [Bội số], [Ghi chú]),
  [REL01], [`belongs_to_group`], [`food` → `food_group`], [1..1], [Mỗi thực phẩm một nhóm chính],
  [REL02], [`has_nutrient_content`], [`food` → `nutrient_content`], [0..6], [Duy nhất theo cặp (thực phẩm, chất)],
  [REL03], [`measures_nutrient`], [`nutrient_content` → `nutrient`], [1..1], [Đơn vị lấy từ chất],
  [REL04], [`uses_ingredient`], [`dish` → `food`], [1..\*], [Cạnh mang `amount_g` > 0],
  [REL05], [`contains_allergen`], [`food` → `allergen`], [0..9], [Ba giá trị, theo `allergen_status`],
  [REL06], [`allergic_to`], [`user_profile` → `allergen`], [0..9], [Kèm `allergy_status` của hồ sơ],
  [REL07], [`follows_diet`], [`user_profile` → `diet_pattern`], [1..1], [Mỗi người một kiểu ăn],
  [REL08], [`compatible_with_diet`], [`food` → `diet_pattern`], [0..3], [Ba giá trị, theo `diet_status`],
  [REL09], [`contains_dish`], [`meal` → `dish`], [1..\*], [Cạnh mang `servings` > 0],
  [REL10], [`contains_meal`], [`menu` → `meal`], [3..3], [Đúng một bữa sáng, trưa, tối],
  [REL11], [`avoids_food`], [`user_profile` → `food`], [0..\*], [Ràng buộc cứng],
  [REL12], [`prefers_food`], [`user_profile` → `food`], [0..\*], [Cạnh mang `preference`: thích, không thích],
  [REL13], [`suitable_for`], [`dish` → `meal_slot`], [1..3], [Món hợp bữa nào],
  cap: [Mười ba quan hệ hai ngôi; cột bội số là số đối tượng đích cho mỗi đối tượng nguồn], size: 9pt) <tab:quan-he>

Quan hệ thành phần tạo thành cây `menu` → `meal` → `dish` → `food`. Từ ba quan hệ REL04, REL09, REL10 hệ thống dẫn xuất ra quan hệ $"children"(x)$ và bao đóng bắc cầu $"foods"(x)$, tức mọi thực phẩm có trong $x$. Hai quan hệ này được tính khi cần, không lưu trữ, để khỏi có hai nơi cùng ghi một sự thật.

=== Ngữ nghĩa ba giá trị của quan hệ <sec:ba-gia-tri>

Với quan hệ $r$ có khai báo chính sách phủ định, giá trị chân lý của $r(x, y)$ là:
$ [| r(x, y) |] = cases(
  "đúng" & "nếu" (r, x, y) in F^+,
  "sai" & "nếu" (r, x, y) in F^-,
  "sai" & "nếu" x.s = "complete với" s = "status_attribute"(r),
  "chưa biết" & "trong các trường hợp còn lại",
) $ <eq:ba-gia-tri>

Nhánh thứ ba là thế giới đóng *cục bộ*: chỉ khi một thực phẩm đã được đánh dấu là đã xét đủ chín nhóm dị nguyên thì việc thiếu cạnh mới có nghĩa là không chứa. Trong 354 thực phẩm, 316 thực phẩm đã xét đủ dị nguyên và 38 chưa; 345 thực phẩm đã xét đủ kiểu ăn và 9 chưa. Với các khai báo của người dùng, hệ thống dùng thế giới đóng nhưng có thêm thuộc tính `allergy_status`: *chưa khai* khác với *khai là không có*.

#hop([Ví dụ với phô mai Cheddar.], [
Xét quan hệ `compatible_with_diet` của `food_cheddar`:
- với kiểu ăn thông thường: có cạnh khẳng định, giá trị *đúng*;
- với thuần chay: có cạnh phủ định tường minh, giá trị *sai*, nên luật R03 loại;
- với chay có trứng sữa: chưa rõ men đông (rennet) lấy từ động vật hay vi sinh, giá trị *chưa biết*, nên luật R05 đưa về *cần xem xét* chứ không kết luận là phù hợp.
])

=== Sự kiện

@fig:thong-ke cho thấy phân bố của thực phẩm và món ăn. Phần lớn thực phẩm thuộc nhóm đạm và rau củ. Món ăn được gán một trong bảy vai trò; vai trò quyết định món được ghép vào bữa như thế nào.

#hinh("thong_ke_du_lieu.png", cap: [Phân bố thực phẩm theo nhóm và món ăn theo vai trò]) <fig:thong-ke>

#bang((1fr, 2cm, 1fr, 2cm), (left, right, left, right), ([Quan hệ], [Số cạnh], [Quan hệ], [Số cạnh]),
  [`uses_ingredient`], [2.571], [`contains_allergen`], [118],
  [`has_nutrient_content`], [2.124], [`contains_dish`], [19],
  [`measures_nutrient`], [2.124], [`contains_meal`], [15],
  [`suitable_for`], [978], [`prefers_food`], [8],
  [`compatible_with_diet`], [802], [`follows_diet`], [7],
  [`belongs_to_group`], [354], [`allergic_to`, `avoids_food`], [3 + 3],
  table.cell(colspan: 3)[*Tổng số cạnh khẳng định*], [*9.126*],
  cap: [Số cạnh khẳng định theo quan hệ. Ngoài ra có 11 cạnh phủ định, đều của `compatible_with_diet`], size: 10pt) <tab:so-canh>

Trong 118 cạnh dị nguyên, nhiều nhất là cá (28), sữa (20), lúa mì (17), giáp xác (16), trứng (12) và đậu nành (12). Mỗi món trung bình dùng khoảng sáu nguyên liệu (2.571 cạnh trên 421 món). 202 món hợp bữa sáng, 388 món hợp bữa trưa và 388 món hợp bữa tối.

=== Ví dụ: biểu diễn một món <sec:vi-du-mon>

Món *Canh bí ngòi quấn tôm* được lưu gồm một thực thể `dish` với `servings = 4`, `role = soup`, và bốn cạnh `uses_ingredient` lấy từ công thức:

#bang((1fr, 2.2cm, 2.4cm, 1fr), (left, right, right, left), ([Nguyên liệu], [Cả nồi], [Mỗi phần], [Nguồn định lượng]),
  [Bí ngòi], [300 g], [75 g], [Món Ngon Mỗi Ngày],
  [Tôm biển], [69 g], [17,25 g], [Món Ngon Mỗi Ngày],
  [Cà rốt], [15,25 g], [3,8 g], [Món Ngon Mỗi Ngày],
  [Hạt nêm], [12 g], [3 g], [Giả định của nhóm (`source_design`)],
  cap: [Công thức của Canh bí ngòi quấn tôm trong cơ sở tri thức], size: 10pt) <tab:canh-bi>

Từ hàm lượng trên 100 g, luật R06 tính ra một phần canh có 36,63 kcal và 4,4 g đạm. Hạt nêm có cạnh `contains_allergen` tới sữa, mã sự kiện `dataset_04368`. Bốn cạnh công thức cùng cạnh này là đủ để hệ thống kết luận món canh không hợp với người dị ứng sữa, và chỉ ra đúng thủ phạm là 3 g hạt nêm.

== Tổ chức cơ sở tri thức trên máy <sec:luu-tru>

#bang((4cm, 1fr), (left, left), ([Tệp], [Nội dung]),
  [`kb/concepts.json`], [11 khái niệm, thuộc tính, kiểu và ràng buộc],
  [`kb/relations.json`], [13 quan hệ: miền, miền giá trị, bội số, thuộc tính cạnh, chính sách phủ định],
  [`kb/facts.json`], [Phần nhóm soạn tay: thực thể, cạnh, cạnh phủ định, nguồn],
  [`kb/facts_dataset.json`], [408 món nhập thêm, sinh tự động từ thư mục `data/`],
  [`kb/rules.json`], [22 luật, thứ tự các pha, thứ tự trạng thái, tri thức ghép bữa, danh mục câu hỏi],
  cap: [Các tệp của cơ sở tri thức], size: 10pt) <tab:tep-kb>

Định dạng JSON được chọn vì đọc được bằng mắt, so sánh được từng dòng trên Git và nạp được bằng thư viện chuẩn. Khi chạy, năm tệp được nạp một lần, đánh chỉ mục theo quan hệ, chủ thể và đối tượng. Cơ sở tri thức *chỉ đọc*: hồ sơ người dùng và thực đơn do máy ghép chỉ nằm trong bộ nhớ làm việc của phiên.

*Kiểm tra tính hợp lệ.* Trước khi suy diễn, `validate_kb.py` kiểm tra toàn bộ cơ sở tri thức; còn lỗi thì hệ thống từ chối chạy. @tab:kiem-tra-kb nêu các nhóm lỗi được bắt.

#bang((3.7cm, 1fr), (left, left), ([Nhóm kiểm tra], [Nội dung]),
  [Định danh], [Trùng ID thực thể, trùng cạnh, trùng cặp thực phẩm – chất],
  [Tham chiếu], [Cạnh trỏ tới thực thể không tồn tại; khái niệm, quan hệ, nguồn, luật chưa khai báo],
  [Kiểu và giá trị], [Thiếu thuộc tính bắt buộc, sai kiểu, ngoài tập giá trị, ngoài giới hạn],
  [Quan hệ], [Sai miền, sai miền giá trị, sai bội số; thực đơn không đủ ba bữa sáng, trưa, tối],
  [Phủ định], [Một cặp vừa khẳng định vừa phủ định; phủ định cho quan hệ không cho phép],
  [Dữ liệu thiếu], [Bản ghi *đã biết* mà không có giá trị hoặc nguồn; bản ghi *chưa biết* mà lại có giá trị, kể cả 0],
  [Luật], [Sai pha, sai độ ưu tiên, phần thực thi sai cấu trúc hoặc nhắc tới đối tượng không có thật],
  [Số liệu (cảnh báo)], [Năng lượng lệch quá xa $4 dot "đạm" + 9 dot "béo" + 4 dot "bột đường"$],
  cap: [Các nhóm kiểm tra tính hợp lệ của cơ sở tri thức], size: 10pt) <tab:kiem-tra-kb>

Lần chạy ngày 25/12/2026 trên bản cuối cho kết quả 0 lỗi, 0 cảnh báo.
