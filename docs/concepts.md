# Concepts, Attributes và Facts

Định nghĩa nằm trong [concepts.json](../kb/concepts.json); đối tượng cụ thể nằm trong [facts.json](../kb/facts.json).
Concept `food` là loại đối tượng; `food_rice_cooked` là một đối tượng thuộc loại đó.

## Bảng Concepts

Nguồn chung của bảng: `source_th1`, `source_th2`, `source_design`; tra mục `sources` trong Facts. Cột Facts là ID ví dụ có thật.

| Concept | Ý nghĩa | Cú pháp | Ký hiệu ví dụ | Facts | Rules |
| --- | --- | --- | --- | --- | --- |
| `food` | Thực phẩm hoặc nguyên liệu, phân biệt theo trạng thái bản ghi. | `food(id)` | `food(food_rice_cooked)` | `food_rice_cooked` | R01, R02, R03, R04, R05, R06, R07, R08, R09, R12, R13, R14, R21 |
| `food_group` | Nhóm phân loại chính do bài thiết kế; không phải ngưỡng giàu chất. | `food_group(id)` | `food_group(group_starch)` | `group_starch` | R14 |
| `nutrient` | Đại lượng dinh dưỡng; năng lượng được đưa chung vào danh mục theo yêu cầu. | `nutrient(id)` | `nutrient(nutrient_protein)` | `nutrient_protein` | R06, R07, R11, R13, R17, R18, R20, R22 |
| `nutrient_content` | Bản ghi hàm lượng của một food và một nutrient. | `nutrient_content(id)` | `nutrient_content(nc_rice_cooked_protein)` | `nc_rice_cooked_protein` | R05, R06, R07 |
| `allergen` | Tác nhân dị ứng trong danh mục 9 nhóm chính của FDA. | `allergen(id)` | `allergen(allergen_milk)` | `allergen_milk` | R01, R14 |
| `dish` | Công thức phối hợp các nguyên liệu đã ở đúng trạng thái trong Food. | `dish(id)` | `dish(dish_rice_chicken)` | `dish_rice_chicken` | R02, R05, R06, R07, R08, R09, R12, R13 |
| `meal` | Bữa ăn cụ thể; breakfast/lunch/dinner là loại, không phải ID bữa. | `meal(id)` | `meal(meal_ordinary_breakfast)` | `meal_ordinary_breakfast` | R02, R06, R07, R08, R09, R12, R13 |
| `menu` | Thực đơn một ngày trong phạm vi thiết kế này. | `menu(id)` | `menu(menu_ordinary)` | `menu_ordinary` | R02, R06, R07, R08, R09, R11, R12, R13, R14, R15, R16, R17, R18 |
| `meal_slot` | Khung bữa trong ngày mà một món phù hợp để dùng. | `meal_slot(id)` | `meal_slot(slot_breakfast)` | `slot_breakfast` | Dùng khi lập thực đơn |
| `user_profile` | Hồ sơ đầu vào giả lập; các khai báo không phải tri thức chuyên môn. | `user_profile(id)` | `user_profile(user_minh)` | `user_minh` | R01, R03, R04, R05, R07, R08, R09, R10, R11, R12, R13, R14, R15, R19, R20, R21, R22 |
| `diet_pattern` | Định nghĩa chế độ ăn được chọn cho bài. | `diet_pattern(id)` | `diet_pattern(diet_vegan)` | `diet_vegan` | R03, R05, R14 |

## Attributes và kiểu dữ liệu

Mỗi Concept có từ 3 đến 8 thuộc tính; trừ các thuộc tính ghi "không bắt buộc", thuộc tính nào cũng phải có khóa. `_meta` lưu thông tin nguồn dùng chung, không tính vào số thuộc tính.

| Concept | Thuộc tính: kiểu và điều kiện |
| --- | --- |
| `food` | `id`: string<br>`name`: string<br>`common_name`: string<br>`food_state`: string<br>`origin`: string {plant, dairy, egg, meat, seafood, unknown}<br>`allergen_status`: string {complete, unknown}<br>`diet_status`: string {complete, unknown}<br>`made_from`: string, không bắt buộc, tên chung của nguyên liệu gốc; tránh nguyên liệu đó là tránh cả sản phẩm này |
| `food_group` | `id`: string<br>`name`: string<br>`criterion`: string |
| `nutrient` | `id`: string<br>`name`: string<br>`unit`: string {kcal, g, mg}<br>`usda_nutrient_id`: integer ≥1<br>`purpose`: string, không bắt buộc, công dụng theo Bộ Y tế 2016 |
| `nutrient_content` | `id`: string<br>`value`: number/null ≥0<br>`basis_g`: number = 100 g<br>`status`: string {known, unknown}<br>`source_id`: string<br>`source_record_id`: string/null |
| `allergen` | `id`: string<br>`name`: string<br>`description`: string |
| `dish` | `id`: string<br>`name`: string<br>`servings`: integer ≥1<br>`role`: string {main, staple, savory, side, soup, dessert, drink}<br>`recipe_status`: string {complete, unknown}<br>`recipe_url`: string, không bắt buộc<br>`note`: string, không bắt buộc |
| `meal` | `id`: string<br>`name`: string<br>`meal_type`: string {breakfast, lunch, dinner} |
| `menu` | `id`: string<br>`name`: string<br>`scope`: string = one_day |
| `meal_slot` | `id`: string<br>`name`: string<br>`meal_type`: string {breakfast, lunch, dinner}<br>`energy_share_min`, `energy_share_max`: number >0, tỷ lệ năng lượng của bữa trong ngày |
| `user_profile` | `id`: string<br>`name`: string<br>`context`: object (age:integer≥18; sex:string{female,male,unspecified}; activity:string{low,moderate,high}; đủ các trường; tùy chọn weight_kg:number>0 kg, height_cm:number>0 cm cho R12, R19–R21; goal_priority:string{balanced,strict} cho R07/R13; other_allergies:string cho R05)<br>`nutrition_goal`: string {prefer_protein, prefer_fiber, prefer_calcium, prefer_low_fat, build_muscle, lose_weight, gain_weight, none}<br>`allergy_status`: string {complete, unknown}<br>`avoid_status`: string {complete, unknown} |
| `diet_pattern` | `id`: string<br>`name`: string<br>`policy_description`: string<br>`policy_status`: string {complete, unknown} |

## Facts và nguồn

| Vị trí trong facts.entities | Soạn tay | Cả bộ món nhập thêm |
| --- | --- | --- |
| `food` | 30 | 354 |
| `food_group` | 7 | 7 |
| `nutrient` | 6 | 6 |
| `nutrient_content` | 180 | 2124 |
| `allergen` | 9 | 9 |
| `dish` | 13 | 421 |
| `meal` | 15 | 15 |
| `menu` | 5 | 5 |
| `meal_slot` | 3 | 3 |
| `user_profile` | 7 | 7 |
| `diet_pattern` | 3 | 3 |

`food.common_name` là tên chung để người dùng chọn thứ mình thích hoặc cần tránh: chọn "Tôm" là gồm cả tôm biển, tôm chín, tôm khô. `dish.role`: `main` món đủ bữa, `savory` món mặn ăn với cơm, `staple` cơm, còn lại là món kèm.

`edges` lưu quan hệ khẳng định; `negative_edges` lưu phủ định tường minh. Mỗi cạnh có `id`, `relation`, `subject_id`, `object_id`, `attributes` và `_meta.source_ids`. ID phải duy nhất, đầu mút đúng Concept và bội số trong Relations.

Ví dụ một sự kiện thuộc nhóm:

```json
{
  "id": "fact_0001",
  "relation": "belongs_to_group",
  "subject_id": "food_rice_cooked",
  "object_id": "group_starch",
  "attributes": {},
  "_meta": {
    "source_ids": [
      "source_design"
    ]
  }
}
```

NutrientContent liên kết với Food qua `has_nutrient_content` và Nutrient qua `measures_nutrient`, duy nhất theo cặp Food–Nutrient. 30 Food × 6 Nutrient tạo 180 bản ghi.

- `value` tính trên `basis_g=100` g phần ăn được, đúng trạng thái `food_state`. Đơn vị: năng lượng kcal; protein/lipid/carbohydrate/chất xơ g; canxi mg.
- `status=known` cần giá trị không âm và `source_record_id`. `status=unknown` giữ `value=null`; không đổi thành 0. Hiện chất xơ của `food_shrimp_cooked` chưa có giá trị.
- Nguồn dinh dưỡng: USDA SR Legacy 2018. `Food._meta.fdc_id` là mã thực phẩm, `source_description` là mô tả gốc; `Nutrient.usda_nutrient_id` là mã chất, `NutrientContent.source_record_id` là mã dòng giá trị.
- Dị ứng/chế độ ăn dẫn nguồn FDA/NHS; nhóm thực phẩm, công thức và bội số là thiết kế của nhóm. Hồ sơ người dùng là dữ liệu giả lập. Năng lượng và tỷ lệ đạm–béo–bột đường (R10, R17) dẫn nguồn Bộ Y tế 2016 (`source_vn_rda_2016`); tỷ lệ năng lượng mỗi bữa dẫn `source_meal_share`; nhóm thực phẩm (R14) dẫn DGA 2020–2025 (`source_dga_food_groups`). Bảng năng lượng của Mỹ (`source_dga_energy`) không còn được luật nào dùng, giữ lại để đối chiếu. Giảm cân và BMI dẫn AHA/ACC/TOS 2013 (`source_aha_2013`) và WHO (`source_who_bmi`).
- `complete` chỉ xác nhận đã đánh giá hết danh mục trong bài (9 tác nhân, 3 chế độ); `unknown` giữ trạng thái chưa biết. Các chế độ: thông thường, chay lacto-ovo (có trứng/sữa), thuần chay.

Công thức sử dụng khối lượng nguyên liệu ở đúng trạng thái bản ghi; không tự tính biến đổi khi nấu. 15 Meal là các bữa cụ thể thuộc 3 loại `breakfast/lunch/dinner`; Menu mẫu có phạm vi `one_day`.

Khi danh mục dị ứng tăng từ 5 lên 9 chất (thêm cá, lúa mì, hạt cây, mè), 30 thực phẩm cũ đã được rà lại: `food_whole_wheat_bread` có lúa mì; 29 thực phẩm còn lại là nguyên liệu đơn không chứa 4 chất mới nên giữ `allergen_status = complete`. Nhóm `group_condiments` chỉ để phân loại gia vị, không tính vào độ phủ nhóm của R14.
