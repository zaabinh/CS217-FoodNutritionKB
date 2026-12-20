<!-- Sinh tự động bởi scripts/gen_docs.py từ schema/*.json; sửa JSON rồi chạy lại, không sửa tay. -->

# Rules IF–THEN

Nguồn: [schema/rules.json](../../schema/rules.json). `hard` = ràng buộc, `soft` = tiêu chí xếp hạng, `calculation` = tính toán. THEN tóm tắt từ `exec.then` (hành động, giá trị, lý do).

## Thứ tự xử lý

- "validate_structure"
- "hard_constraints + propagation until fixed point"
- "aggregation"
- "goal_checks + propagation until fixed point"
- "eligibility"
- "reporting"
- "ranking"

## Bảng luật

| Mã | Tên | Pha / loại / ưu tiên | IF | THEN | Nguồn |
|---|---|---|---|---|---|
| R01 | Loại food chứa tác nhân người dùng dị ứng | hard_constraints / hard / 100 | allergic_to(u,a) VÀ contains_allergen(f,a) HOẶC gia vị bỏ qua của dish chứa a | set_status, value=rejected, reason=allergen_match | source_fda, source_design |
| R02 | Lan truyền trạng thái qua nguyên liệu, món, bữa và thực đơn | propagation / hard / 95 | children(x) xác định bởi uses_ingredient / contains_dish / contains_meal VÀ Có ít nhất một child rejected hoặc requires_review | propagate_status | source_th2, source_design |
| R03 | Loại food không phù hợp chế độ ăn | hard_constraints / hard / 100 | follows_diet(u,d) VÀ Not(compatible_with_diet(f,d)) đã biết tường minh hoặc theo danh mục complete | set_status, value=rejected, reason=diet_mismatch | source_vegetarian, source_vegan, source_design |
| R04 | Loại food người dùng cần tránh | hard_constraints / hard / 100 | avoids_food(u,f) | set_status, value=rejected, reason=explicit_avoid | source_th2, source_design |
| R05 | Chặn kết luận khi thiếu dữ liệu cần thiết | hard_constraints / hard / 90 | Thiếu khai báo dị ứng/tránh của user hoặc thiếu hồ sơ chế độ HOẶC HOẶC food allergen_status=unknown, kết quả chế độ đang chọn unknown, recipe_status=unknown HOẶC HOẶC hàm lượng cần cho mục tiêu hoặc định lượng thành phần chưa biết HOẶC HOẶC nutrition_goal=prefer_fiber: SOT02 chỉ có FIBC (xơ thô), không có FIBTG -> unsupported_goal HOẶC HOẶC gia vị bỏ qua chưa đủ bằng chứng dị ứng/chế độ ăn cho hạn chế người dùng đang có (thiếu lượng đơn thuần không kích hoạt) | set_status_unless_rejected, value=requires_review, reason=missing_required_data | source_th2, source_design |
| R06 | Tổng hợp hàm lượng theo định lượng | aggregation / calculation / 70 | Mỗi giá trị cần dùng có status=known, basis_g=100, cùng đúng trạng thái Food VÀ Định lượng và servings hợp lệ | aggregate_nutrients | source_fao_checking, source_sot02, source_design |
| R07 | Ưu tiên protein theo mục tiêu | ranking / soft / 20 | u.nutrition_goal=prefer_protein VÀ Ứng viên eligible cùng concept VÀ Food/Dish/Meal: protein cùng cơ sở so sánh lớn hơn; Menu: min(protein/RDA, 1) lớn hơn (RDA từ R19) | goal_metric | source_hc_macro, source_design |
| R08 | Ưu tiên canxi theo mục tiêu (prefer_fiber: unsupported_goal) | ranking / soft / 20 | u.nutrition_goal=prefer_calcium VÀ Ứng viên eligible cùng concept VÀ Food/Dish/Meal: canxi lớn hơn; Menu: min(canxi/RDA, 1) lớn hơn | goal_metric | source_hc_elements, source_design |
| R09 | Xếp hạng theo sở thích food và dish sau mục tiêu | ranking / soft / 10 | Ứng viên đã eligible theo R10 VÀ ±1 cho mỗi Food (REL12) và mỗi Dish (REL17) thích/không thích, đếm mỗi ID một lần | preference_score | source_th2, source_design |
| R10 | Xác nhận eligible trong phạm vi mô hình | eligibility / hard / 80 | Validation cấu trúc không có lỗi VÀ Các kiểm tra bắt buộc cho user và mọi thành phần đều đủ dữ liệu VÀ Pha hard_constraints và propagation đã đạt điểm cố định; không có rejected/requires_review | set_eligible, value=eligible_in_model, reason=all_required_checks_passed | source_th2, source_design |
| R11 | Năng lượng duy trì: bảng DGA (thang cũ) hoặc phương trình EER (thang PAL mới) | aggregation / calculation / 65 | u.profile có age, sex thuộc {female, male} và activity VÀ activity thuộc {low, moderate, high}: tra bảng DGA (method=dga_table) VÀ HOẶC activity thuộc {inactive, low_active, active, very_active}, tuổi ≥ 19, có height_cm và weight_kg: phương trình EER (method=eer) | energy_requirement, output=energy_requirement | source_dga_energy, source_hc_eer, source_design |
| R12 | Mục tiêu năng lượng/ngày theo weight_goal và tỷ lệ đáp ứng của thực đơn | aggregation / calculation / 60 | R11 đã cho energy_requirement(u) VÀ maintain_weight: energy_target = energy_requirement VÀ lose/gain: chỉ dùng mục tiêu kcal đã duyệt, đúng chiều so với duy trì; chưa có thì energy_target=null (R12R review) VÀ legacy_demo: lose_weight dùng max(nhu cầu − 500, sàn theo giới) | energy_target, output=energy_target | source_nhlbi, source_aha_2013, source_design |
| R12R | Chặn yêu cầu đổi cân nặng khi chưa có mục tiêu kcal đã duyệt | goal_checks / hard / 85 | u.weight_goal ∈ {lose_weight, gain_weight} VÀ energy_target chưa xác định (null) | set_status_unless_rejected, value=requires_review, reason=weight_goal_needs_review | source_design |
| R13 | Chặn mục tiêu giảm cân khi chưa xác nhận thừa cân | hard_constraints / hard / 90 | u.weight_goal = lose_weight | set_status_unless_rejected, value=requires_review, reason=weight_loss_not_supported | source_who_bmi, source_design |
| R14 | Ưu tiên năng lượng gần mục tiêu ngày ở cấp Menu | ranking / soft / 20 | Ứng viên Menu eligible VÀ Năng lượng menu known và energy_target known VÀ Ưu tiên \|kcal_menu − energy_target\| nhỏ nhất; cấp Dish chỉ dùng nhánh ít kcal hơn trong legacy_demo | goal_metric | source_nhlbi, source_design |
| R15 | Ưu tiên thực đơn cân bằng nhóm thực phẩm | ranking / soft / 5 | Menu eligible VÀ Đồng hạng theo mục tiêu (R07/R08/R14) và sở thích (R09) | group_coverage | source_dga_food_groups, source_design |
| R16 | Kiểm tra cấu trúc bữa theo template | hard_constraints / hard / 100 | Meal có đúng một template (REL16) VÀ Mỗi role bắt buộc đúng 1 món, role tùy chọn tối đa 1, không role ngoài template VÀ assigned_role của mỗi món là một role của món (REL13); một món một slot | check_meal_template, value=rejected, reason=template_structure_invalid | source_design |
| R17 | Kiểm tra thời điểm bữa theo template | hard_constraints / hard / 100 | meal.meal_type thuộc meal_template.meal_times | check_meal_template, value=rejected, reason=template_time_invalid | source_design |
| R18 | So phân bổ năng lượng giữa các bữa với cấu hình có nguồn | ranking / soft / 4 | Có cấu hình phân bổ năng lượng giữa bữa có nguồn; nếu không có thì bỏ qua | meal_energy_split | source_design |
| R19 | Nhu cầu chất theo hồ sơ và độ phủ của thực đơn | reporting / calculation / 50 | R06 đã tính tổng Menu; nhu cầu từ derive_nutrition_needs(profile, energy_target) VÀ Báo độ phủ và phần thiếu so với tham chiếu; không chấm lại tiêu chí R07/R08/R14/R15 | needs_coverage | source_hc_macro, source_hc_elements, source_design |
| R20 | Ưu tiên ít lặp món giữa ba bữa | ranking / soft / 3 | Menu eligible VÀ Ít Dish lặp giữa ba bữa hơn thì xếp trước | dish_repetition | source_design |
