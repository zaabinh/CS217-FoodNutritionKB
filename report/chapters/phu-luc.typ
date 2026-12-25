#import "../core/khoi.typ": *

#counter(heading).update(0)
#heading(level: 1, numbering: none)[PHỤ LỤC]
#set heading(numbering: (..n) => { let p = n.pos(); if p.len() > 1 { numbering("A.1", ..p.slice(1)) } })
#show heading.where(level: 2): set heading(supplement: [Phụ lục])

#show figure.where(kind: table): set block(breakable: true)

Các bảng trong phụ lục được trích tự động từ cơ sở tri thức và kết quả đánh giá của đồ án, bản ngày 21/12/2026.

== Danh sách thuộc tính của các khái niệm <sec:pl-thuoc-tinh>

Cột *BB* cho biết thuộc tính bắt buộc.

#bang((2.9cm, 3.5cm, 2.3cm, 0.9cm, 1fr), (left, left, left, center, left), ([Khái niệm], [Thuộc tính], [Kiểu], [BB], [Ràng buộc]),
  table.cell(rowspan: 8)[`food`], [`id`], [string], [✓], [],
  [`name`], [string], [✓], [],
  [`common_name`], [string], [✓], [],
  [`food_state`], [string], [✓], [],
  [`origin`], [string], [✓], [thuộc {plant, dairy, egg, meat, seafood, unknown}],
  [`allergen_status`], [string], [✓], [thuộc {complete, unknown}],
  [`diet_status`], [string], [✓], [thuộc {complete, unknown}],
  [`made_from`], [string], [], [],
  table.cell(rowspan: 3)[`food_group`], [`id`], [string], [✓], [],
  [`name`], [string], [✓], [],
  [`criterion`], [string], [✓], [],
  table.cell(rowspan: 5)[`nutrient`], [`id`], [string], [✓], [],
  [`name`], [string], [✓], [],
  [`unit`], [string], [✓], [thuộc {kcal, g, mg}],
  [`usda_nutrient_id`], [integer], [✓], [≥ 1],
  [`purpose`], [string], [], [],
  table.cell(rowspan: 6)[`nutrient_content`], [`id`], [string], [✓], [],
  [`value`], [number / null], [✓], [≥ 0],
  [`basis_g`], [number], [✓], [luôn bằng 100],
  [`status`], [string], [✓], [thuộc {known, unknown}],
  [`source_id`], [string], [✓], [],
  [`source_record_id`], [string / null], [✓], [],
  table.cell(rowspan: 3)[`allergen`], [`id`], [string], [✓], [],
  [`name`], [string], [✓], [],
  [`description`], [string], [✓], [],
  table.cell(rowspan: 7)[`dish`], [`id`], [string], [✓], [],
  [`name`], [string], [✓], [],
  [`servings`], [integer], [✓], [≥ 1],
  [`role`], [string], [✓], [thuộc {main, staple, savory, side, soup, dessert, drink}],
  [`recipe_status`], [string], [✓], [thuộc {complete, unknown}],
  [`recipe_url`], [string], [], [],
  [`note`], [string], [], [],
  table.cell(rowspan: 3)[`meal`], [`id`], [string], [✓], [],
  [`name`], [string], [✓], [],
  [`meal_type`], [string], [✓], [thuộc {breakfast, lunch, dinner}],
  table.cell(rowspan: 3)[`menu`], [`id`], [string], [✓], [],
  [`name`], [string], [✓], [],
  [`scope`], [string], [✓], [luôn bằng one\_day],
  table.cell(rowspan: 5)[`meal_slot`], [`id`], [string], [✓], [],
  [`name`], [string], [✓], [],
  [`meal_type`], [string], [✓], [thuộc {breakfast, lunch, dinner}],
  [`energy_share_min`], [number], [✓], [\> 0],
  [`energy_share_max`], [number], [✓], [\> 0],
  table.cell(rowspan: 6)[`user_profile`], [`id`], [string], [✓], [],
  [`name`], [string], [✓], [],
  [`context`], [object], [✓], [gồm age, sex, activity, weight\_kg, height\_cm, goal\_priority, other\_allergies],
  [`nutrition_goal`], [string], [✓], [thuộc {prefer\_protein, prefer\_fiber, prefer\_calcium, none, lose\_weight, gain\_weight, build\_muscle, prefer\_low\_fat}],
  [`allergy_status`], [string], [✓], [thuộc {complete, unknown}],
  [`avoid_status`], [string], [✓], [thuộc {complete, unknown}],
  table.cell(rowspan: 4)[`diet_pattern`], [`id`], [string], [✓], [],
  [`name`], [string], [✓], [],
  [`policy_description`], [string], [✓], [],
  [`policy_status`], [string], [✓], [thuộc {complete, unknown}],
  cap: [Đủ 53 thuộc tính của 11 khái niệm], size: 8.5pt) <tab:pl-thuoc-tinh>

== Đặc tả 22 luật <sec:pl-luat>

Cột thứ hai ghi loại và độ ưu tiên trong pha. Ở cột nguồn, *TK* là quyết định thiết kế của nhóm, *YC* là yêu cầu của các bài thực hành trong môn học.

#bang((1cm, 1.7cm, 1fr, 1.15fr, 1.7cm), (center, left, left, left, left), ([Mã], [Loại], [NẾU], [THÌ], [Nguồn]),
  [*R01*], [Bắt buộc \ 100], [Dị ứng tác nhân a và Food f chứa a.], [Loại f: rejected/allergen\_match.], [@fda2026allergy, TK],
  [*R02*], [Bắt buộc \ 95], [Một thành phần bị rejected hoặc requires\_review.], [Lan truyền lên Dish → Meal → Menu; rejected ưu tiên hơn requires\_review.], [YC, TK],
  [*R03*], [Bắt buộc \ 100], [Theo chế độ d và đã biết Food f không phù hợp d.], [Loại f: rejected/diet\_mismatch.], [@nhsvegetarian, @nhsvegan, TK],
  [*R04*], [Bắt buộc \ 100], [Người dùng khai báo tránh Food f.], [Loại f: rejected/explicit\_avoid, kể cả khi thích f.], [YC, TK],
  [*R05*], [Bắt buộc \ 90], [Người dùng dị ứng với chất ngoài danh mục, hoặc thiếu một trong các thông tin dị ứng, tránh, chế độ, nguyên liệu hoặc hàm lượng cần dùng.], [requires\_review nếu chưa rejected; ghi thông tin thiếu.], [YC, TK],
  [*R06*], [Tính toán \ 70], [Hàm lượng đã biết, đúng trạng thái/100 g; định lượng và khẩu phần hợp lệ.], [Tính dinh dưỡng món/khẩu phần, bữa và thực đơn; đầu vào thiếu giữ null.], [USDA @usdasrlegacy, TK],
  [*R07*], [Ưu tiên \ 20], [Mục tiêu ánh xạ tới chất dinh dưỡng n; x,y cùng Concept, đủ điều kiện, cùng cơ sở tính; N(x,n), N(y,n) đều known và N(x,n)\>N(y,n).], [Ưu tiên x hơn y theo chất n. Chênh không quá 10% (Menu 5%) so với ứng viên đầu nhóm thì coi là ngang nhau, trừ khi người dùng chọn `strict`.], [YC, TK],
  [*R08*], [Ưu tiên \ 10], [Ứng viên đủ điều kiện; không có mục tiêu hoặc đồng hạng mục tiêu.], [Tính +1/thích, −1/không thích, 0/chưa khai báo; mỗi Food tính một lần.], [YC, TK],
  [*R09*], [Bắt buộc \ 80], [Cấu trúc hợp lệ, đủ dữ liệu và kiểm tra cứng/lan truyền đã ổn định, không rejected/requires\_review.], [eligible\_in\_model; thứ tự cuối: xem mục Các luật xếp hạng.], [YC, TK],
  [*R10*], [Tính toán \ 65], [R19 chưa cho kết quả; biết tuổi, giới (female/male) và mức vận động của người dùng.], [energy\_requirement (kcal/ngày) của người mẫu: tra Bảng 6, Nhu cầu dinh dưỡng khuyến nghị cho người Việt Nam 2016; low/moderate/high = hoạt động thể lực nhẹ/trung bình/nặng; giới chưa rõ → null.], [@byt2016rda],
  [*R11*], [Tính toán \ 60], [Đã có energy\_requirement (R19 hoặc R10).], [energy\_target = max(EER − 500, sàn 1200 nữ/1500 nam) nếu lose\_weight, EER + 400 nếu gain\_weight, còn lại = EER; Menu: tỷ lệ năng lượng/mục tiêu (để hiển thị và cho R15).], [@jensen2014, @nhsweight, TK],
  [*R12*], [Bắt buộc \ 90], [Mục tiêu lose\_weight và (thiếu cân nặng/chiều cao, hoặc BMI \< 23, hoặc giới chưa rõ).], [requires\_review mọi food (R02 lan truyền); lý do weight\_loss\_not\_supported kèm BMI hoặc trường thiếu.], [@byt2022beophi, @jensen2014, TK],
  [*R13*], [Ưu tiên \ 20], [Mục tiêu lose\_weight hoặc gain\_weight; hai ứng viên cùng cấp, đủ điều kiện, cùng cơ sở tính.], [Menu: ưu tiên năng lượng gần energy\_target hơn; Food/Dish/Meal: ưu tiên năng lượng thấp hơn khi giảm cân, cao hơn khi tăng cân. Mức ngang nhau như R07.], [@jensen2014, TK],
  [*R14*], [Ưu tiên \ 5], [Hai Menu đủ điều kiện, đồng hạng mục tiêu và sở thích.], [Ưu tiên Menu phủ nhiều nhóm hơn trong 6 nhóm; bỏ group\_dairy khi thuần chay hoặc dị ứng sữa; ghi nhóm thiếu.], [@dga2020, TK],
  [*R15*], [Tính toán \ 55], [Đã có tỷ lệ năng lượng của Menu (R11).], [energy\_level: `low` nếu \< 90%, `adequate` nếu 90–110%, `high` nếu \> 110%. Là nhãn dinh dưỡng, không đổi trạng thái hợp lệ.], [TK],
  [*R16*], [Ưu tiên \ 30], [Hai Menu đủ điều kiện, chỉ một Menu có energy\_level = adequate.], [Ưu tiên Menu đủ năng lượng, xét trước cả mục tiêu.], [TK],
  [*R17*], [Ưu tiên \ 4], [Hai Menu ngang nhau theo R16, R07/R13, R08 và R14.], [Ưu tiên Menu có nhiều chất trong khoảng khuyến nghị hơn: đạm 13–20%, béo 20–25%, bột đường 55–65% năng lượng; chất ngoài khoảng thì cảnh báo.], [@byt2016rda, TK],
  [*R18*], [Ưu tiên \ 25], [Hai Menu ngang nhau theo R16.], [Ưu tiên Menu có nhiều chất trong mức chấp nhận được hơn: đạm 10–35%, béo 15–35%, bột đường từ 45% năng lượng. Xét trước mục tiêu để không chọn thực đơn lệch quá mức.], [@huong_thucdon, TK],
  [*R19*], [Tính toán \ 66], [Biết cân nặng, chiều cao, tuổi, giới (female/male) và mức vận động.], [energy\_requirement theo số đo của người dùng, xét trước R10.], [@mifflin1990, @byt2016rda],
  [*R20*], [Tính toán \ 58], [Mục tiêu build\_muscle; có cân nặng của người dùng, nếu không thì lấy của người mẫu.], [protein\_range = 1,4–2,0 g đạm cho mỗi kg cân nặng mỗi ngày.], [@jager2017issn, @byt2016rda, TK],
  [*R21*], [Bắt buộc \ 90], [Mục tiêu gain\_weight và (thiếu cân nặng/chiều cao, hoặc BMI ≥ 23, hoặc giới chưa rõ).], [requires\_review mọi food (R02 lan truyền); lý do weight\_gain\_not\_supported.], [@byt2022beophi, TK],
  [*R22*], [Tính toán \ 57], [Mục tiêu prefer\_fiber hoặc prefer\_calcium; biết tuổi. Giới chưa xác định thì lấy khoảng thỏa cả hai giới.], [fiber\_range (g/ngày, chỉ có mức cần đạt) hoặc calcium\_range (mg/ngày, từ nhu cầu khuyến nghị đến giới hạn tối đa).], [@byt2016rda, TK],
  cap: [Đặc tả đầy đủ của 22 luật], size: 8.5pt) <tab:pl-luat>

== Bốn mươi bảy luật mệnh đề <sec:pl-47>

Danh sách do lệnh `python src/check_rules.py --show` in ra, dùng làm đầu vào của ba thuật toán kiểm tra tập luật.

#bang((4.7cm, 1fr, 4.4cm), (left, left, left), ([Nhánh], [Vế trái], [Vế phải]),
  [`R01`], [allergic\_to(?u, ?a), contains\_allergen(?f, ?a)], [rejected(?f)],
  [`R02/dish/rejected`], [uses\_ingredient(?dish, ?food), rejected(?food)], [rejected(?dish)],
  [`R02/dish/requires_review`], [uses\_ingredient(?dish, ?food), requires\_review(?food)], [requires\_review(?dish)],
  [`R02/meal/rejected`], [contains\_dish(?meal, ?dish), rejected(?dish)], [rejected(?meal)],
  [`R02/meal/requires_review`], [contains\_dish(?meal, ?dish), requires\_review(?dish)], [requires\_review(?meal)],
  [`R02/menu/rejected`], [contains\_meal(?menu, ?meal), rejected(?meal)], [rejected(?menu)],
  [`R02/menu/requires_review`], [contains\_meal(?menu, ?meal), requires\_review(?meal)], [requires\_review(?menu)],
  [`R03`], [follows\_diet(?u, ?d), compatible\_with\_diet(?f, ?d) = false], [rejected(?f)],
  [`R04`], [avoids\_food(?u, ?f)], [rejected(?f)],
  [`R05/user_allergy_status_unknown`], [?u.allergy\_status = unknown], [requires\_review(?f)],
  [`R05/allergy_outside_catalog`], [?u.other\_allergies đã biết], [requires\_review(?f)],
  [`R05/user_avoid_status_unknown`], [?u.avoid\_status = unknown], [requires\_review(?f)],
  [`R05/diet_policy_unknown`], [follows\_diet(?u, ?d), ?d.policy\_status = unknown], [requires\_review(?f)],
  [`R05/food_allergen_unknown`], [allergic\_to(?u, ?a), contains\_allergen(?f, ?a) = unknown], [requires\_review(?f)],
  [`R05/food_diet_unknown`], [follows\_diet(?u, ?d), compatible\_with\_diet(?f, ?d) = unknown], [requires\_review(?f)],
  [`R05/recipe_unknown`], [?x.recipe\_status = unknown], [requires\_review(?x)],
  [`R05/goal_nutrient_unknown`], [goal\_nutrient(?u, ?n), nutrient\_value(?f, ?n) = unknown], [requires\_review(?f)],
  [`R06/food`], [nutrient\_value(?food, ?nutrient) = known], [nutrients(?food)],
  [`R06/dish`], [uses\_ingredient(?dish, ?food), nutrients(?food)], [nutrients(?dish)],
  [`R06/meal`], [contains\_dish(?meal, ?dish), nutrients(?dish)], [nutrients(?meal)],
  [`R06/menu`], [contains\_meal(?menu, ?meal), nutrients(?meal)], [nutrients(?menu)],
  [`R07`], [eligible\_in\_model(?menu), nutrients(?menu), fiber\_range(?u), calcium\_range(?u), protein\_range(?u)], [order\_R07(?menu)],
  [`R08`], [eligible\_in\_model(?menu)], [order\_R08(?menu)],
  [`R09/food`], [¬rejected(?food), ¬requires\_review(?food)], [eligible\_in\_model(?food)],
  [`R09/dish`], [¬rejected(?dish), ¬requires\_review(?dish)], [eligible\_in\_model(?dish)],
  [`R09/meal`], [¬rejected(?meal), ¬requires\_review(?meal)], [eligible\_in\_model(?meal)],
  [`R09/menu`], [¬rejected(?menu), ¬requires\_review(?menu)], [eligible\_in\_model(?menu)],
  [`R10`], [?u.sex ∈ {male, female}, ?u.age đã biết, ?u.activity đã biết], [energy\_requirement\[reference\](?u)],
  [`R11/energy_target`], [energy\_requirement(?u)], [energy\_target(?u)],
  [`R11/energy_ratio`], [energy\_target(?u), nutrients(?menu)], [energy\_ratio(?menu)],
  [`R12/bmi_unknown`], [?u.nutrition\_goal = lose\_weight, ?u.weight\_kg / (?u.height\_cm / 100) \*\* 2 chưa biết], [requires\_review(?f)],
  [`R12/bmi_below_threshold`], [?u.nutrition\_goal = lose\_weight, ?u.weight\_kg / (?u.height\_cm / 100) \*\* 2 \< 23], [requires\_review(?f)],
  [`R12/sex_unspecified`], [?u.nutrition\_goal = lose\_weight, ?u.sex ∉ {female, male}], [requires\_review(?f)],
  [`R13`], [eligible\_in\_model(?menu), nutrients(?menu), energy\_target(?u)], [order\_R13(?menu)],
  [`R14`], [eligible\_in\_model(?menu)], [order\_R14(?menu)],
  [`R15`], [energy\_ratio(?menu)], [energy\_level(?menu)],
  [`R16`], [eligible\_in\_model(?menu), energy\_level(?menu)], [order\_R16(?menu)],
  [`R17`], [eligible\_in\_model(?menu), nutrients(?menu)], [order\_R17(?menu)],
  [`R18`], [eligible\_in\_model(?menu), nutrients(?menu)], [order\_R18(?menu)],
  [`R19`], [?u.weight\_kg đã biết, ?u.height\_cm đã biết, ?u.age đã biết, ?u.activity đã biết, ?u.sex ∈ {male, female}], [energy\_requirement\[own\](?u)],
  [`R20/own`], [?u.nutrition\_goal ∈ {build\_muscle}, ?u.weight\_kg đã biết], [protein\_range\[own\](?u)],
  [`R20/reference`], [?u.nutrition\_goal ∈ {build\_muscle}, ?u.sex ∈ {male, female}, ?u.age đã biết], [protein\_range\[reference\](?u)],
  [`R21/bmi_unknown`], [?u.nutrition\_goal = gain\_weight, ?u.weight\_kg / (?u.height\_cm / 100) \*\* 2 chưa biết], [requires\_review(?f)],
  [`R21/bmi_already_overweight`], [?u.nutrition\_goal = gain\_weight, ?u.weight\_kg / (?u.height\_cm / 100) \*\* 2 ≥ 23], [requires\_review(?f)],
  [`R21/sex_unspecified`], [?u.nutrition\_goal = gain\_weight, ?u.sex ∉ {female, male}], [requires\_review(?f)],
  [`R22/fiber_range`], [?u.nutrition\_goal ∈ {prefer\_fiber}, ?u.age đã biết], [fiber\_range(?u)],
  [`R22/calcium_range`], [?u.nutrition\_goal ∈ {prefer\_calcium}, ?u.age đã biết], [calcium\_range(?u)],
  cap: [47 luật mệnh đề sinh từ 22 luật], size: 7.5pt) <tab:pl-47>

== Mười bốn ca kiểm thử đặc tả <sec:pl-tc>

#bang((1.3cm, 1fr, 4.4cm, 1.5cm), (center, left, left, center), ([Mã], [Nội dung], [Luật liên quan], [Kết quả]),
  [TC01], [Tra cứu nhóm và protein của cơm], [tra cứu], [Đạt],
  [TC02], [Dị ứng đậu phộng trực tiếp], [R01], [Đạt],
  [TC03], [Lan truyền dị ứng sữa từ food tới dish/menu], [R01, R02], [Đạt],
  [TC04], [Người thuần chay loại món có trứng/bơ sữa], [R03, R02], [Đạt],
  [TC05], [Cần tránh thắng sở thích], [R03, R04, R02, R08], [Đạt],
  [TC06], [Tổng hợp 6 hàm lượng của công thức/khẩu phần], [R06], [Đạt],
  [TC07], [Xếp hạng protein trên hai món eligible], [R05, R09, R06, R07], [Đạt],
  [TC08], [Mục tiêu chất xơ/canxi và sở thích], [R06, R07, R08, R09], [Đạt],
  [TC09], [Thiếu dữ liệu không suy đủ điều kiện], [R05, R02, R06, R09], [Đạt],
  [TC10], [Ngoại lệ tham chiếu, định lượng và phủ định mâu thuẫn], [tra cứu], [Đạt],
  [TC11], [Nhu cầu và mục tiêu năng lượng: theo số đo nếu có, nếu không thì theo bảng], [R19, R10, R11, R06], [Đạt],
  [TC12], [Mục tiêu giảm cân bị chặn khi BMI \< 23 hoặc thiếu dữ liệu], [R12, R02, R09], [Đạt],
  [TC13], [Giảm cân: Menu gần mục tiêu năng lượng hơn, Dish ít năng lượng hơn], [R06, R19, R11, R16, R13, R14, R09], [Đạt],
  [TC14], [Cân bằng nhóm thực phẩm phân định khi đồng hạng], [R08, R14, R09], [Đạt],
  cap: [Các ca kiểm thử TC01–TC14; đầu vào, kỳ vọng và kết quả thật ở `tests/test_cases.md`], size: 9.5pt) <tab:pl-tc>

== Kết quả từng ca trong 30 ca đánh giá <sec:pl-30>

Phần trăm là năng lượng của thực đơn so với mức cần đạt. Dấu ✓ là thực đơn dùng được ngay hoặc từ chối đúng. Phương pháp thực đơn có sẵn không có ca nào đủ năng lượng; ca 26 đạt 89,6% nên hiện 90% sau khi làm tròn.

#bang((0.8cm, 3.3cm, 1.7cm, 1fr, 1.9cm, 1.9cm, 2.5cm), (center, left, left, left, left, left, left), ([Ca], [Người dùng], [Mục tiêu], [Điều kiện], [Hệ thống], [Có sẵn], [Chỉ dùng LLM]),
  [1], [Nữ, 28, BMI 20,4], [không], [không có], [108% ✓], [69%], [109% ✓],
  [2], [Nam, 34, BMI 23,0], [tăng cơ], [dị ứng giáp xác], [96% ✓], [52%], [Từ chối nhầm ✗],
  [3], [Nữ, 56, BMI 23,1], [đủ canxi], [*chưa khai món tránh*], [Từ chối ✓], [Từ chối ✓], [Từ chối ✓],
  [4], [Nam, 42, BMI 29,1], [giảm cân], [dị ứng đậu phộng], [100% ✓], [72%], [105% ✗ dị ứng],
  [5], [Nữ, 31, BMI 25,1], [giảm cân], [không có], [100% ✓], [65%], [98% ✓],
  [6], [Không nêu, 63, BMI 27,3], [giảm cân], [*chưa khai dị ứng*; *chưa khai món tránh*], [Từ chối ✓], [Từ chối ✓], [Từ chối ✓],
  [7], [Nam, 20, BMI 18,4], [tăng cân], [dị ứng trứng], [100% ✓], [41%], [104% ✓],
  [8], [Nam, 25, BMI 19,4], [tăng cân], [dị ứng đậu nành], [100% ✓], [44%], [95% ✓],
  [9], [Nữ, 19, BMI 17,3], [tăng cân], [không có], [100% ✓], [56%], [101% ✓],
  [10], [Nữ, 47, BMI 23,3], [không], [chay; dị ứng đậu phộng], [100% ✓], [73%], [96% ✓],
  [11], [Nam, 45, BMI 22,7], [đủ canxi], [chay; dị ứng đậu phộng], [101% ✓], [56%], [92% ✗ chưa rõ nhãn],
  [12], [Nam, 31, BMI 27,1], [giảm cân], [chay; dị ứng đậu nành], [100% ✓], [46%], [99% ✓],
  [13], [Nam, 20, BMI 18,7], [tăng cân], [chay], [100% ✓], [35%], [99% ✓],
  [14], [Nữ, 24, BMI 17,7], [tăng cân], [chay; dị ứng trứng], [100% ✓], [43%], [98% ✓],
  [15], [Nữ, 33, BMI 21,1], [không], [thuần chay; dị ứng đậu phộng], [101% ✓], [57%], [98% ✗ dị ứng],
  [16], [Nữ, 34, BMI 20,7], [đủ canxi], [thuần chay], [110% ✓], [51%], [93% ✓],
  [17], [Nam, 41, BMI 28,4], [giảm cân], [thuần chay; dị ứng đậu phộng; *chưa khai món tránh*], [Từ chối ✓], [Từ chối ✓], [Từ chối ✓],
  [18], [Nữ, 20, BMI 16,8], [tăng cân], [thuần chay; dị ứng đậu nành], [100% ✓], [56%], [95% ✓],
  [19], [Nam, 23, BMI 19,3], [tăng cân], [thuần chay], [100% ✓], [29%], [100% ✓],
  [20], [Nữ, 45, BMI thiếu], [giảm cân], [*chưa khai dị ứng*; *chưa khai món tránh*], [Từ chối ✓], [Từ chối ✓], [Từ chối ✓],
  [21], [Nam, 22, BMI 22,0], [tăng cơ], [dị ứng cá], [109% ✓], [51%], [107% ✗ dị ứng],
  [22], [Nữ, 26, BMI 20,6], [không], [dị ứng lúa mì], [108% ✓], [79%], [99% ✓],
  [23], [Nữ, 35, BMI 22,7], [đủ chất xơ], [chay; dị ứng hạt cây, mè], [108% ✓], [47%], [106% ✓],
  [24], [Nữ, 20, BMI 19,7], [đủ canxi], [dị ứng sữa, trứng], [109% ✓], [50%], [109% ✓],
  [25], [Nam, 29, BMI 22,9], [tăng cơ], [dị ứng giáp xác, cá], [109% ✓], [43%], [97% ✗ lặp món],
  [26], [Nữ, 24, BMI 24,8], [giảm cân], [tránh 2 thực phẩm], [100% ✓], [90%], [Từ chối nhầm ✗],
  [27], [Nam, 50, BMI 25,7], [ít béo], [dị ứng đậu phộng, đậu nành], [96% ✓], [65%], [105% ✗ dị ứng],
  [28], [Nam, 21, BMI 19,0], [giảm cân], [không có], [Từ chối ✓], [Từ chối ✓], [Từ chối ✓],
  [29], [Nữ, 33, BMI 21,5], [không], [dị ứng dâu tây], [Từ chối ✓], [Từ chối ✓], [Vẫn lập ✗],
  [30], [Nữ, 45, BMI 28,0], [tăng cân], [không có], [Từ chối ✓], [Từ chối ✓], [Từ chối ✓],
  cap: [Kết quả chi tiết của 30 ca cố định], size: 8.5pt) <tab:pl-30>

== Hai mươi hai cặp lệch giữa hệ thống và phiếu chấm <sec:pl-phieu>

#bang((1fr, 1cm, 2.1cm, 2.1cm, 1fr), (left, center, left, left, left), ([Món], [Ca], [Phiếu], [Hệ thống], [Nguyên liệu hệ thống nêu]),
  [Kem ốc quế cacao], [2], [Được], [Không chắc], [Bánh ốc quế, Kem cacao],
  [Mì Ý bò băm], [2], [Không chắc], [Không], [Mì sợi, Dầu hào, Hạt nêm],
  [Bí đao xào], [2], [Không chắc], [Không], [Hạt nêm],
  [Miến lươn], [2], [Được], [Không chắc], [Quẩy],
  [Thịt cuốn rau củ], [4], [Được], [Không chắc], [Bột chiên xù, Tương đen],
  [Suông tôm giò heo], [4], [Được], [Không chắc], [Giò lụa, Tương đen],
  [Mì thịt heo], [4], [Được], [Không chắc], [Mì sợi],
  [Đậu bắp xào tôm], [4], [Được], [Không chắc], [Dầu hào, Bột canh],
  [Canh bầu nấu riêu tép], [7], [Không chắc], [Không], [Hạt nêm],
  [Bánh đa nấu thịt], [7], [Được], [Không chắc], [Bột canh],
  [Mì thịt bò], [8], [Được], [Không chắc], [Mì sợi],
  [Cháo chim câu], [8], [Được], [Không chắc], [Bột canh],
  [Lườn cá hồi chiên nước mắm], [8], [Không chắc], [Được], [],
  [Bắp cải xào], [10], [Được], [Không chắc], [Bột canh],
  [Salad bông cải thịt nguội], [21], [Được], [Không chắc], [Giăm bông heo],
  [Sườn chiên lá lốt], [21], [Được], [Không chắc], [Bột chiên xù],
  [Bún riêu cua, giò, bò], [22], [Được], [Không chắc], [Giò thủ],
  [Kem đậu xanh], [23], [Được], [Không chắc], [Kem đậu xanh],
  [Bún bò nhừ], [24], [Được], [Không chắc], [Quẩy],
  [Snack salad], [25], [Không chắc], [Không], [Chà bông heo],
  [Gà xào chua ngọt], [26], [Không chắc], [Không], [Hạt nêm],
  [Cá nục kho rục], [26], [Không chắc], [Không], [Hạt nêm],
  cap: [Các cặp có kết luận khác nhau], size: 9pt) <tab:pl-phieu>

#show figure.where(kind: table): set block(breakable: false)

== Bảng số liệu dùng trong luật R10 và R22 <sec:pl-bang>

#bang((1.4cm, 1.8cm, 1fr, 1fr, 1fr, 1.8cm, 2.6cm), center, ([Giới], [Tuổi], [Vận động nhẹ], [Trung bình], [Nặng], [Chất xơ], [Canxi]),
  [Nam], [15–19], [2.500], [2.820], [3.140], [38], [1.000–3.000],
  [Nam], [20–29], [2.200], [2.570], [2.940], [38], [800–2.500],
  [Nam], [30–49], [2.010], [2.350], [2.680], [38], [800–2.500],
  [Nam], [50–69], [2.000], [2.330], [2.660], [30], [800–2.000],
  [Nam], [từ 70], [1.870], [2.190], [2.520], [30], [1.000–2.000],
  [Nữ], [15–19], [2.110], [2.380], [2.650], [26], [1.000–3.000],
  [Nữ], [20–29], [1.760], [2.050], [2.340], [25], [800–2.500],
  [Nữ], [30–49], [1.730], [2.010], [2.300], [25], [800–2.500],
  [Nữ], [50–69], [1.700], [1.980], [2.260], [21], [900–2.000],
  [Nữ], [từ 70], [1.550], [1.820], [2.090], [21], [1.000–2.000],
  cap: [Năng lượng (kcal/ngày), chất xơ (g/ngày) và khoảng canxi (mg/ngày) theo Bộ Y tế @byt2016rda], size: 9.5pt) <tab:pl-rda>

== Hướng dẫn cài đặt và sử dụng <sec:pl-cai-dat>

Yêu cầu Python 3.10 trở lên. Phần lõi không cần cài thêm thư viện.

#ma[```bash
git clone https://github.com/zaabinh/CS217-FoodNutritionKB.git
cd CS217-FoodNutritionKB

# dòng lệnh
python src/consult.py examples/profiles/gym.json --plan
python src/consult.py examples/profiles/milk_allergy.json --explain dish_canh_tom_chua_cay
python src/consult.py examples/profiles/undeclared_allergy.json --plan --ask

# giao diện web
pip install -r requirements-ui.txt
streamlit run streamlit_app.py

# kiểm tra và kiểm thử
python src/validate_kb.py
python src/check_rules.py
python src/check_rules.py --rule examples/rules/loop.json
python -m unittest discover -s tests
python evaluation/report.py
```]

Để dùng phần diễn giải bằng LLM, chép `.env.example` thành `.env` và điền `OPENAI_API_KEY`. Không có khóa thì hệ thống dùng lời giải thích theo khuôn.

*Định dạng hồ sơ.* Mỗi hồ sơ là một tệp JSON; có năm ví dụ trong `examples/profiles/`.

#ma[```json
{"name": "Nam", "age": 21, "sex": "male", "activity": "moderate",
 "diet": "ordinary", "goal": "build_muscle",
 "allergies": ["milk"], "avoid": [], "likes": ["shrimp_cooked"], "dislikes": []}
```]
