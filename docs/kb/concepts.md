<!-- Sinh tự động bởi scripts/gen_docs.py từ schema/*.json; sửa JSON rồi chạy lại, không sửa tay. -->

# Concepts và Attributes

`*` = bắt buộc. Cú pháp và ví dụ lấy nguyên từ [schema/concepts.json](../../schema/concepts.json).

| Concept | Ý nghĩa | Thuộc tính | Luật liên quan |
|---|---|---|---|
| `food` (Food) | Thực phẩm SOT02 (một mã SMILING) được ít nhất một món hợp lệ sử dụng; trạng thái theo bản ghi SOT02. | `id`*: string<br>`name`*: string<br>`sot02_code`*: string<br>`food_state`*: string<br>`origin`*: string {plant, dairy, egg, meat, seafood, insect, unknown}<br>`allergen_status`*: string {complete, unknown}<br>`diet_status`*: string {complete, unknown} | R01, R02, R03, R04, R05, R06, R07, R08, R09, R10, R13, R14, R15 |
| `food_group` (FoodGroup) | Nhóm phân loại chính do bài thiết kế, ánh xạ từ FOOD_GROUP của SOT02; không phải ngưỡng giàu chất. | `id`*: string<br>`name`*: string<br>`criterion`*: string | R15 |
| `nutrient` (Nutrient) | Chỉ số dinh dưỡng trong danh mục 16 tagname INFOODS của SOT02 (pipeline mục 2). | `id`*: string<br>`name`*: string<br>`unit`*: string {kcal, g, mg, µg, µg RAE, µg DFE}<br>`tagname`*: string | R05, R06, R07, R08, R12, R14, R19 |
| `nutrient_content` (NutrientContent) | Bản ghi hàm lượng của một food và một nutrient trên 100 g phần ăn được; mỗi cặp đúng một bản ghi. | `id`*: string<br>`value`*: number\|null minimum=0<br>`basis_g`*: number unit=g<br>`status`*: string {known, unknown}<br>`source_id`*: string<br>`source_record_id`*: string\|null | R05, R06, R07, R08 |
| `allergen` (Allergen) | Tác nhân dị ứng trong danh mục 5 của bài. | `id`*: string<br>`name`*: string<br>`description`*: string | R01, R15 |
| `dish` (Dish) | Công thức từ SOT01 (Món Ngon Mỗi Ngày) đã đạt điều kiện nhận món: số suất rõ ràng, mọi nguyên liệu bắt buộc khớp SOT02 và có định lượng gram. Gia vị bỏ qua ghi ở _meta.skipped_seasonings. | `id`*: string<br>`name`*: string<br>`servings`*: integer minimum=1<br>`recipe_status`*: string {complete, unknown}<br>`source_url`*: string | R02, R05, R06, R07, R08, R09, R10, R13, R14 |
| `meal` (Meal) | Bữa ăn cụ thể; breakfast/lunch/dinner là loại, không phải ID bữa. | `id`*: string<br>`name`*: string<br>`meal_type`*: string {breakfast, lunch, dinner} | R02, R06, R07, R08, R09, R10, R16, R17 |
| `menu` (Menu) | Thực đơn một ngày trong phạm vi thiết kế này. | `id`*: string<br>`name`*: string<br>`scope`*: string | R02, R06, R07, R08, R09, R10, R12, R14, R15, R18, R19, R20 |
| `user_profile` (UserProfile) | Hồ sơ giả lập (model con sinh, agent chính kiểm tra). Đặc điểm cá nhân trong profile; mục tiêu cân nặng và mục tiêu dinh dưỡng là hai trường riêng; bối cảnh ăn KHÔNG lưu ở đây. | `id`*: string<br>`name`*: string<br>`profile`*: object gồm age, sex, activity, weight_kg, height_cm<br>`weight_goal`*: string {maintain_weight, lose_weight, gain_weight}<br>`nutrition_goal`*: string {none, prefer_protein, prefer_calcium, prefer_fiber}<br>`allergy_status`*: string {complete, unknown}<br>`avoid_status`*: string {complete, unknown} | R01, R03, R04, R05, R07, R08, R09, R10, R11, R12, R13, R14, R15, R19 |
| `diet_pattern` (DietPattern) | Định nghĩa chế độ ăn được chọn cho bài. | `id`*: string<br>`name`*: string<br>`policy_description`*: string<br>`policy_status`*: string {complete, unknown} | R03, R05, R15 |
| `meal_role` (MealRole) | Vai trò của món trong một bữa (12 vai trò của pipeline mục 7.1). | `id`*: string<br>`name`*: string<br>`code`*: string {staple, main_dish, vegetable_dish, soup, rice_plate, noodle_dish, light_dish, porridge, salad, side_dish, dessert, beverage}<br>`description`*: string | R16, R17 |
| `meal_template` (MealTemplate) | Mẫu cấu trúc bữa MT01–MT06: vai trò bắt buộc/tùy chọn và thời điểm hợp lệ. | `id`*: string<br>`name`*: string<br>`meal_times`*: list | R16, R17 |
