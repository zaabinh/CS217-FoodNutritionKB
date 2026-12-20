# Rules IF–THEN

[rules.json](../kb/rules.json) chứa 22 đặc tả khai báo (R10–R14 cho năng lượng, giảm cân và cân bằng nhóm; R15–R18 cho việc lập thực đơn; R19–R21 cho số đo của từng người và mục tiêu tăng cơ, tăng cân). `if_all` nghĩa là thỏa tất cả điều kiện; `if_any` nghĩa là thỏa ít nhất một; `then` mô tả kết luận/hành động. Mỗi luật có thêm trường `exec` để [src/engine.py](../src/engine.py) thực thi; cú pháp `exec` xem [kb_organization.md](kb_organization.md).

## Bảng Rules

`hard` = ràng buộc bắt buộc; `soft` = ưu tiên xếp hạng; `calculation` = tính toán. Nguồn tra trong `facts.sources`; mã REL tra [bảng Relations](relations.md).

| Mã | Loại / ưu tiên | IF | THEN | Concepts (Obj) | Quan hệ | Nguồn |
| --- | --- | --- | --- | --- | --- | --- |
| R01 | hard / 100 | Dị ứng tác nhân a và Food f chứa a. | Loại f: rejected/allergen_match. | user_profile, food, allergen | REL06, REL05 | source_fda, source_design |
| R02 | hard / 95 | Một thành phần bị rejected hoặc requires_review. | Lan truyền lên Dish → Meal → Menu; rejected ưu tiên hơn requires_review. | food, dish, meal, menu | REL04, REL09, REL10 | source_th2, source_design |
| R03 | hard / 100 | Theo chế độ d và đã biết Food f không phù hợp d. | Loại f: rejected/diet_mismatch. | user_profile, diet_pattern, food | REL07, REL08 | source_vegetarian, source_vegan, source_design |
| R04 | hard / 100 | Người dùng khai báo tránh Food f. | Loại f: rejected/explicit_avoid, kể cả khi thích f. | user_profile, food | REL11 | source_th2, source_design |
| R05 | hard / 90 | Người dùng dị ứng với chất ngoài danh mục, hoặc thiếu một trong các thông tin dị ứng, tránh, chế độ, nguyên liệu hoặc hàm lượng cần dùng. | requires_review nếu chưa rejected; ghi thông tin thiếu. | user_profile, food, dish, nutrient_content, diet_pattern | REL07, REL08, REL02, REL03, REL04 | source_th2, source_design |
| R06 | calculation / 70 | Hàm lượng đã biết, đúng trạng thái/100 g; định lượng và khẩu phần hợp lệ. | Tính dinh dưỡng món/khẩu phần, bữa và thực đơn; đầu vào thiếu giữ null. | food, nutrient, nutrient_content, dish, meal, menu | REL02, REL03, REL04, REL09, REL10 | source_usda_dictionary, source_design |
| R07 | soft / 20 | Mục tiêu ánh xạ tới chất dinh dưỡng n; x,y cùng Concept, đủ điều kiện, cùng cơ sở tính; N(x,n), N(y,n) đều known và N(x,n)>N(y,n). | Ưu tiên x hơn y theo chất n. Chênh không quá 10% (Menu 5%) so với ứng viên đầu nhóm thì coi là ngang nhau, trừ khi người dùng chọn `strict`. | user_profile, food, dish, meal, menu, nutrient, nutrient_content | REL02, REL03, REL04, REL09, REL10 | source_th1, source_design |
| R08 | soft / 10 | Ứng viên đủ điều kiện; không có mục tiêu hoặc đồng hạng mục tiêu. | Tính +1/thích, −1/không thích, 0/chưa khai báo; mỗi Food tính một lần. | user_profile, food, dish, meal, menu | REL12, REL04, REL09, REL10 | source_th2, source_design |
| R09 | hard / 80 | Cấu trúc hợp lệ, đủ dữ liệu và kiểm tra cứng/lan truyền đã ổn định, không rejected/requires_review. | eligible_in_model; thứ tự cuối: xem "Xếp hạng" bên dưới. | user_profile, food, dish, meal, menu | REL04, REL09, REL10, REL07, REL08 | source_th2, source_design |
| R10 | calculation / 65 | R19 chưa cho kết quả; biết tuổi, giới (female/male) và mức vận động của người dùng. | energy_requirement (kcal/ngày) của người mẫu: tra Bảng 6, Nhu cầu dinh dưỡng khuyến nghị cho người Việt Nam 2016; low/moderate/high = hoạt động thể lực nhẹ/trung bình/nặng; giới chưa rõ → null. | user_profile | — | source_vn_rda_2016 |
| R11 | calculation / 60 | Đã có energy_requirement (R19 hoặc R10). | energy_target = max(EER − 500, sàn 1200 nữ/1500 nam) nếu lose_weight, EER + 400 nếu gain_weight, còn lại = EER; Menu: tỷ lệ năng lượng/mục tiêu (để hiển thị và cho R15). | user_profile, menu, nutrient | REL02, REL03, REL04, REL09, REL10 | source_aha_2013, source_nhs_weight_gain, source_design |
| R12 | hard / 90 | Mục tiêu lose_weight và (thiếu cân nặng/chiều cao, hoặc BMI < 23, hoặc giới chưa rõ). | requires_review mọi food (R02 lan truyền); lý do weight_loss_not_supported kèm BMI hoặc trường thiếu. | user_profile, food | — | source_byt_obesity_2022, source_aha_2013, source_design |
| R13 | soft / 20 | Mục tiêu lose_weight hoặc gain_weight; hai ứng viên cùng cấp, đủ điều kiện, cùng cơ sở tính. | Menu: ưu tiên năng lượng gần energy_target hơn; Food/Dish/Meal: ưu tiên năng lượng thấp hơn khi giảm cân, cao hơn khi tăng cân. Mức ngang nhau như R07. | user_profile, food, dish, meal, menu, nutrient, nutrient_content | REL02, REL03, REL04, REL09, REL10 | source_aha_2013, source_design |
| R14 | soft / 5 | Hai Menu đủ điều kiện, đồng hạng mục tiêu và sở thích. | Ưu tiên Menu phủ nhiều nhóm hơn trong 6 nhóm; bỏ group_dairy khi thuần chay hoặc dị ứng sữa; ghi nhóm thiếu. | user_profile, menu, food, food_group, diet_pattern, allergen | REL01, REL04, REL09, REL10, REL07, REL06 | source_dga_food_groups, source_design |
| R15 | calculation / 55 | Đã có tỷ lệ năng lượng của Menu (R11). | energy_level: `low` nếu < 90%, `adequate` nếu 90–110%, `high` nếu > 110%. Là nhãn dinh dưỡng, không đổi trạng thái hợp lệ. | user_profile, menu | — | source_design |
| R16 | soft / 30 | Hai Menu đủ điều kiện, chỉ một Menu có energy_level = adequate. | Ưu tiên Menu đủ năng lượng, xét trước cả mục tiêu. | menu | — | source_design |
| R17 | soft / 4 | Hai Menu ngang nhau theo R16, R07/R13, R08 và R14. | Ưu tiên Menu có nhiều chất trong khoảng khuyến nghị hơn: đạm 13–20%, béo 20–25%, bột đường 55–65% năng lượng; chất ngoài khoảng thì cảnh báo. | menu, nutrient | REL02, REL03, REL04, REL09, REL10 | source_vn_rda_2016, source_design |
| R18 | soft / 25 | Hai Menu ngang nhau theo R16. | Ưu tiên Menu có nhiều chất trong mức chấp nhận được hơn: đạm 10–35%, béo 15–35%, bột đường từ 45% năng lượng. Xét trước mục tiêu để không chọn thực đơn lệch quá mức. | menu, nutrient | REL02, REL03, REL04, REL09, REL10 | source_meal_share, source_design |
| R19 | calculation / 66 | Biết cân nặng, chiều cao, tuổi, giới (female/male) và mức vận động. | energy_requirement theo số đo của người dùng, xét trước R10. | user_profile | — | source_mifflin_1990, source_vn_rda_2016 |
| R20 | calculation / 58 | Mục tiêu build_muscle; có cân nặng của người dùng, nếu không thì lấy của người mẫu. | protein_range = 1,4–2,0 g đạm cho mỗi kg cân nặng mỗi ngày. | user_profile, nutrient | — | source_issn_2017, source_vn_rda_2016, source_design |
| R21 | hard / 90 | Mục tiêu gain_weight và (thiếu cân nặng/chiều cao, hoặc BMI ≥ 23, hoặc giới chưa rõ). | requires_review mọi food (R02 lan truyền); lý do weight_gain_not_supported. | user_profile, food | — | source_byt_obesity_2022, source_design |
| R22 | calculation / 57 | Mục tiêu prefer_fiber hoặc prefer_calcium; biết tuổi. Giới chưa xác định thì lấy khoảng thỏa cả hai giới. | fiber_range (g/ngày, chỉ có mức cần đạt) hoặc calcium_range (mg/ngày, từ nhu cầu khuyến nghị đến giới hạn tối đa). | user_profile, nutrient | — | source_vn_rda_2016, source_design |


## Luật ưu tiên dinh dưỡng tổng quát R07

Repo có 22 luật đánh số liên tục từ R01 đến R22. nutrient_of_goal là phép tra cấu hình trong `exec.then.goals`.

| nutrition_goal | Chất dinh dưỡng n | Hướng so sánh |
|---|---|---|
| prefer_protein | nutrient_protein | desc: hàm lượng cao hơn |
| prefer_fiber | nutrient_fiber | Menu: đạt mức cần trong fiber_range (R22); cấp khác: hàm lượng cao hơn |
| prefer_calcium | nutrient_calcium | Menu: nằm trong calcium_range (R22); cấp khác: hàm lượng cao hơn |
| build_muscle | nutrient_protein | Menu: nằm trong protein_range (R20); cấp khác: hàm lượng cao hơn |
| prefer_low_fat | nutrient_lipid | Menu: chất béo chiếm 15–20% năng lượng; cấp khác: hàm lượng thấp hơn |

`build_muscle` thay `prefer_protein` trên giao diện. "Càng nhiều đạm càng tốt" khiến thực đơn đứng đầu của hồ sơ 71 kg có 184 g đạm, tức 2,6 g/kg, vượt khoảng 1,4–2,0 g/kg. `prefer_protein` được giữ cho các hồ sơ mẫu và ca kiểm thử cũ.

Chất xơ và canxi từng có cùng vấn đề. Khi bộ món tăng lên 421 món, mục tiêu canxi chọn thực đơn có 7.934 mg canxi một ngày, trong khi giới hạn tối đa cho người 20–49 tuổi là 2.500 mg. Từ R22, thực đơn chỉ cần nằm trong khoảng; đã đạt thì ăn thêm không được xếp trước.

IF mục tiêu của người dùng ánh xạ tới n; hai ứng viên cùng Concept, đủ điều kiện, cùng cơ sở tính; cả hai giá trị đã biết và N(x,n)>N(y,n), THEN ưu tiên x hơn y. R05 vẫn chặn khi thiếu chất cần so; luật cứng vẫn được xét trước.

Thêm mục tiêu ưu tiên chất khác bằng cách khai báo giá trị mục tiêu hợp lệ trong Concepts và ánh xạ `nutrition_goal → nutrient/direction` trong R07; không phải viết thêm luật cùng cấu trúc hay sửa engine.

## Thứ tự xử lý và xung đột

Theo `evaluation_plan`: kiểm tra cấu trúc → ràng buộc cứng và lan truyền tới khi trạng thái không đổi → tổng hợp dinh dưỡng → xác nhận đủ điều kiện → xếp hạng.

Không chạy đơn thuần theo số mã hoặc priority toàn cục: R09 xác nhận đủ điều kiện trước R07 và R08. Trong cùng pha, priority lớn được xét trước. Thứ tự trạng thái: `rejected` > `requires_review` > `eligible_in_model`; ràng buộc cứng luôn thắng ưu tiên mềm.

Chỉ so ứng viên cùng Concept: Food/100 g, Dish/khẩu phần, Meal/toàn bữa, Menu/toàn ngày. R07 là so sánh tương đối theo mục tiêu đã chọn.

R19, R10, R11, R20, R22, R15 chạy ở pha aggregation sau R06 (priority 66, 65, 60, 58, 57, 55); R12 và R21 thuộc pha ràng buộc cứng như R05.

### Xếp hạng

Ứng viên đủ điều kiện được so lần lượt theo priority, dừng ở tiêu chí đầu tiên phân định được:

1. **R16**, rồi **R18** (chỉ Menu): đủ năng lượng, rồi đạm–béo–bột đường không lệch quá mức chấp nhận được.
2. **R07 hoặc R13**: khác *nhóm ngang nhau* về mục tiêu thì nhóm tốt hơn xếp trước.
3. **R08**: sở thích.
4. **R14**, rồi **R17** (chỉ Menu): độ phủ nhóm thực phẩm, rồi cân đối đạm–béo–bột đường.
5. Giá trị mục tiêu chính xác, rồi ID tăng dần.

**Nhóm ngang nhau.** Lấy ứng viên tốt nhất còn lại làm đầu nhóm; mọi ứng viên kém nó không quá 10% (Menu 5%) vào cùng nhóm. So với ứng viên đầu nhóm chứ không so từng cặp, nên thứ tự luôn nhất quán. Trước đây sở thích chỉ được xét khi hai món có lượng chất mục tiêu bằng hệt nhau, tức gần như không bao giờ.

Ví dụ người thích thịt bò, mục tiêu tăng đạm: món bò 34,2 g và món gà 37,4 g chênh 8,5% nên ngang nhau, món bò xếp trước nhờ sở thích. Lời giải thích nêu rõ món bò ít hơn 3,2 g đạm. Không khai sở thích thì món ăn vẫn xếp thuần theo đạm. Người dùng chọn `goal_priority = strict` thì mức chênh về 0.

Mức 10% và 5% là **lựa chọn thiết kế**, khai báo ở `exec.then.tolerance`. Căn cứ: 4 g đạm tương đương khoảng 13 g ức gà, nhỏ hơn sai số khi cân và chia khẩu phần; cả ngày dùng mức hẹp hơn vì 10% của cả ngày đã là khoảng 10 g đạm.

## Công thức R06

- Tổng món: `Σ amount_g × value_per_100g / 100`.
- Một khẩu phần món: tổng món chia `dish.servings`.
- Bữa ăn: `Σ servings_trên_cạnh_contains_dish × dinh_dưỡng_mỗi_khẩu_phần`.
- Thực đơn: tổng các bữa.

Giá trị cần dùng chưa biết thì kết quả chất đó là `null` kèm danh sách đầu vào thiếu. Không thay `null` bằng 0.

## Công thức R10–R22

- R19: `REE = 10 × weight_kg + 6,25 × height_cm − 5 × age + 5 (nam) | − 161 (nữ)`; `energy_requirement = REE × hệ số hoạt động` (Bảng 4 của nguồn Bộ Y tế: 1,5/1,75/2,0 ở tuổi 20–69), làm tròn tới 10. Ví dụ `user_an` (nữ, 35 tuổi, 72 kg, 158 cm, low): 1371,5 × 1,5 → 2060.
- R19 và R10 là cặp luật ưu tiên – mặc định: có số đo thì tính riêng, thiếu thì dùng người mẫu. Kết quả luôn kèm `basis` là `own` hoặc `reference` để giao diện nói rõ.
- R10: `energy_requirement(u)` = ô của Bảng 6, Nhu cầu dinh dưỡng khuyến nghị cho người Việt Nam 2016 ứng với giới, nhóm tuổi và mức vận động của `u`. Ví dụ `user_minh` (nam, 25 tuổi, moderate, không có số đo) → hàng nam 20–29, hoạt động trung bình → 2570 kcal/ngày.
- R11: `lose_weight` → `energy_target = max(energy_requirement − 500, 1200 nữ | 1500 nam)`; `gain_weight` → `energy_requirement + 400`; mục tiêu khác → `energy_target = energy_requirement`. `energy_ratio(menu) = năng lượng menu / energy_target`. Ví dụ `user_an`: max(2060 − 500, 1200) = 1560.
- R12: `BMI = weight_kg / (height_cm / 100)²`; ngưỡng 23 là mức thừa cân cho người châu Á trong hướng dẫn của Bộ Y tế (Quyết định 2892/QĐ-BYT, 2022), khai báo trong `exec`. R21 dùng cùng ngưỡng theo chiều ngược lại. BMI không phân biệt cơ và mỡ nên chỉ dùng làm cổng an toàn.
- R13: điểm Menu = `−|năng lượng − energy_target|`; điểm Food/Dish/Meal = `−năng lượng`; điểm lớn hơn xếp trước.
- R14: điểm = số nhóm cần phủ có mặt trong các food của Menu.
- R15: `energy_level(menu)` theo `energy_ratio`: < 0,9 → low; 0,9–1,1 → adequate; > 1,1 → high.
- R17: `share(n) = factor(n) × N(menu, n) / Σ factor × N` với factor đạm 4, béo 9, bột đường 4 kcal/g; điểm = số chất nằm trong khoảng. R18 dùng cùng công thức với khoảng chấp nhận được.
- R22: tra Bảng 15 và 16 của Nhu cầu dinh dưỡng khuyến nghị cho người Việt Nam 2016. Ví dụ nam 20–49 tuổi: chất xơ từ 38 g, canxi 800–2500 mg; nữ 50–69 tuổi: chất xơ từ 21 g, canxi 900–2000 mg. Nguồn không nêu giới hạn tối đa cho chất xơ nên để `null`. Viện Dinh dưỡng đã giới thiệu bản 2026 nhưng chưa công bố đủ bảng số, nên hệ thống vẫn dùng bản 2016.

## Mục `planning`

Tri thức về cách ghép món (khuôn bữa ăn, khẩu phần, mức khác nhau giữa các thực đơn) nằm ở mục `planning` của `rules.json`, không phải luật IF–THEN. Cách dùng: [meal_planning.md](meal_planning.md).

## Giải thích kết luận và kiểm thử

Mỗi kết luận cần lưu mã luật, ID Facts/đối tượng tiền đề, lý do và đường dẫn thành phần. Ví dụ: `user_minh` dị ứng sữa; `food_milk_whole` chứa sữa → R01 loại thực phẩm → R02 truyền qua `dish_oat_milk`, `meal_ordinary_breakfast`, `menu_ordinary`.

`children` là các thành phần lấy qua REL04/REL09/REL10; trạng thái và tổng dinh dưỡng là kết quả suy luận, không thêm Concept hay Relation lưu trữ mới.

Xem [14 ca kiểm thử](../tests/test_cases.md) để có đầu vào và kỳ vọng; `actual_result` do chương trình ghi (14/14 PASS ngày 2026-10-16). Phạm vi `eligible_in_model` giới hạn ở tri thức đã khai báo; Menu mẫu chưa được kiểm chứng đáp ứng nhu cầu dinh dưỡng hằng ngày.
