# Mô tả cơ sở tri thức FoodNutritionKB

Tài liệu tổng quan cho người mới đọc dự án: KB chứa gì, dữ liệu đến từ đâu, luật nào suy diễn trên đó, quy mô dự kiến và hiện trạng bản dựng. Chi tiết từng phần nằm ở các tệp trong [docs/kb/](kb/); cách chạy pipeline ở [README.md](../README.md).

Số liệu chốt ngày 20/12/2026 trên nhánh `knowledge-base`. Đặc tả gốc là `data/pipeline.md` (không đưa lên repo).

> Hệ thống chỉ để tham khảo trong phạm vi tri thức đã mô hình hóa. Nó không thay thế bác sĩ hay chuyên gia dinh dưỡng và không dùng cho thai kỳ, cho con bú, điều trị bệnh hoặc kê chế độ giảm cân. Hồ sơ người dùng là dữ liệu giả lập.

## 1. Đọc gì, ở đâu

| Muốn biết | Đọc |
|---|---|
| Tổng quan (tài liệu này) | `docs/KNOWLEDGE_BASE_DESCRIPTION.md` |
| Lý do chọn mô hình, các tầng tri thức, thứ tự suy diễn | [kb/model.md](kb/model.md) |
| Cách lưu, nạp, kiểm tra, mở rộng KB trên máy | [kb/kb_organization.md](kb/kb_organization.md) |
| Bảng Concepts, Relations, Rules, Nguồn (sinh tự động từ `schema/`) | [kb/concepts.md](kb/concepts.md), [kb/relations.md](kb/relations.md), [kb/rules.md](kb/rules.md), [kb/sources.md](kb/sources.md) |
| Cách chạy pipeline, thêm món mới | [README.md](../README.md) |
| Nhật ký từng vòng, báo cáo cuối | [reports/CHECKPOINT.md](reports/CHECKPOINT.md), [reports/FINAL_REPORT.md](reports/FINAL_REPORT.md) |

## 2. Mô hình và nguồn dữ liệu

KB dùng mô hình **Concepts – Attributes – Relations – Facts – Rules**, lưu thành bốn JSON (`concepts.json`, `relations.json`, `rules.json`, `facts.json`). Bộ máy suy diễn trong `src/` không chứa tri thức miền: tên thực phẩm, ngưỡng và công thức đều đọc từ JSON.

```mermaid
flowchart LR
    A["Món Ngon Mỗi Ngày (SOT01)<br/>2490 công thức"] --> R["Recipe Dataset"]
    B["BTP Việt Nam 2007 (SOT02)"] --> F["Food Nutrition Reference"]
    C["CSDL Viện Dinh dưỡng"] --> F
    D["USDA SR28"] --> F
    R --> N["Tính dinh dưỡng công thức"]
    F --> N
    N --> K["KB: Dish, Meal, Menu, UserProfile"]
    V["Viện DD: 1092 món (chỉ tham chiếu)"] -.-> K
```

| Nguồn | Vai trò trong KB | `source_id` |
|---|---|---|
| monngonmoingay.com (SOT01) | Công thức, số suất, định lượng nguyên liệu. Không lưu HTML hay nguyên văn công thức | `source_sot01` |
| Bảng thành phần thực phẩm Việt Nam 2007 (SOT02) | Nguồn chính cho hàm lượng dinh dưỡng, 526 mã | `source_sot02` |
| CSDL trực tuyến Viện Dinh dưỡng (viendinhduong.vn) | Nguồn thứ hai: chỉ các mã mới (không có trong bảng 2007) và chỉ những tên đã được duyệt | `source_vdd` |
| USDA SR Legacy 28 | Bù các chỉ số còn thiếu; cung cấp khẩu phần để đổi đơn vị | `source_usda_sr28` |
| DGA 2020–2025, Health Canada (EER, RDA, AMDR), WHO, NHLBI, FAO/INFOODS | Căn cứ cho các luật năng lượng, nhu cầu chất, BMI, kiểm tra dữ liệu | xem [kb/sources.md](kb/sources.md) |

## 3. Concepts (12)

| Concept | Ý nghĩa | Thuộc tính chính |
|---|---|---|
| `food` | Thực phẩm theo mã nguồn (`food_<mã>`), chỉ gồm mã được món hợp lệ dùng | `sot02_code`, `food_state`, `origin`, `allergen_status`, `diet_status` |
| `food_group` | 10 nhóm: tinh bột, protein, rau củ, trái cây, sữa, dầu mỡ, đường/bánh kẹo, gia vị, đồ uống, khác | `criterion` |
| `nutrient` | 16 chỉ số theo tagname INFOODS (mục 5) | `tagname`, `unit` |
| `nutrient_content` | Hàm lượng của một Food cho một Nutrient trên 100 g phần ăn được | `value` (số hoặc null), `status`, `source_id`, `source_record_id` |
| `allergen` | 5 tác nhân: sữa, trứng, đậu nành, đậu phộng, giáp xác | — |
| `diet_pattern` | ordinary, vegetarian (lacto-ovo), vegan | — |
| `dish` | Món từ một công thức SOT01 | `servings`, `recipe_status`, `source_url`, `_meta.grade`, `_meta.skipped_seasonings` |
| `meal` | Bữa ăn theo một template và một thời điểm | `meal_type` ∈ breakfast/lunch/dinner |
| `menu` | Thực đơn một ngày, đúng 3 bữa | — |
| `user_profile` | Hồ sơ người dùng giả lập | `profile`, `weight_goal`, `nutrition_goal`, `allergy_status`, `avoid_status` |
| `meal_role` | **Mới.** Vai trò của món trong bữa, 12 mã | `code` |
| `meal_template` | **Mới.** Mẫu bữa MT01–MT06 | `meal_times` |

### Vai trò món (`meal_role`) và mẫu bữa (`meal_template`)

| Role | Ý nghĩa | Ví dụ |
|---|---|---|
| staple | Tinh bột | Cơm trắng |
| main_dish | Món chính | Cá kho |
| vegetable_dish | Món rau | Rau luộc |
| soup | Món canh | Canh bí |
| rice_plate | Cơm hoàn chỉnh | Cơm gà |
| noodle_dish | Bún, phở, mì | Phở bò |
| light_dish | Món nhẹ | Bánh mì, xôi |
| porridge | Cháo | Cháo gà |
| salad | Salad món chính | Salad gà |
| side_dish | Món kèm | Trứng luộc |
| dessert | Tráng miệng | Trái cây |
| beverage | Đồ uống | Sữa đậu nành |

Mỗi món có đúng một role chính (dùng để đếm quota) và có thể có role phụ. Role được gán bằng luật theo tên món.

| ID | Template | Thời điểm | Bắt buộc | Tùy chọn (0..1) |
|---|---|---|---|---|
| MT01 | Vietnamese Rice Meal | trưa, tối | staple, main_dish | vegetable_dish, soup, dessert |
| MT02 | Rice Plate Meal | sáng, trưa, tối | rice_plate | soup, vegetable_dish, beverage |
| MT03 | Noodle Meal | sáng, trưa, tối | noodle_dish | side_dish, beverage |
| MT04 | Light Meal | sáng, trưa | light_dish | dessert, beverage |
| MT05 | Porridge Meal | sáng, trưa, tối | porridge | side_dish, beverage |
| MT06 | Salad Meal | trưa, tối | salad | staple, side_dish, dessert |

## 4. Relations (17)

| Mã | Chữ ký | Ghi chú |
|---|---|---|
| REL01 | `belongs_to_group(food, food_group)` | Đúng một nhóm |
| REL02 | `has_nutrient_content(food, nutrient_content)` | Đúng 16 bản ghi mỗi Food, kể cả giá trị chưa biết |
| REL03 | `measures_nutrient(nutrient_content, nutrient)` | |
| REL04 | `uses_ingredient(dish, food)` | `amount_g` cho cả công thức, `quantity_basis=recipe_total` |
| REL05 | `contains_allergen(food, allergen)` | |
| REL06 | `allergic_to(user_profile, allergen)` | |
| REL07 | `follows_diet(user_profile, diet_pattern)` | Đúng một diet chính |
| REL08 | `compatible_with_diet(food, diet_pattern)` | |
| REL09 | `contains_dish(meal, dish)` | Thêm `assigned_role`; `servings` cho một người |
| REL10 | `contains_meal(menu, meal)` | Sáng, trưa, tối, mỗi loại đúng một lần |
| REL11 | `avoids_food(user_profile, food)` | |
| REL12 | `prefers_food(user_profile, food)` | `like` hoặc `dislike` |
| REL13 | `has_meal_role(dish, meal_role)` | **Mới.** Đúng một cạnh `is_primary=true` |
| REL14 | `requires_role(meal_template, meal_role)` | **Mới.** min = max = 1 |
| REL15 | `allows_role(meal_template, meal_role)` | **Mới.** min 0, max 1 |
| REL16 | `instantiates_template(meal, meal_template)` | **Mới.** Mỗi Meal đúng một template |
| REL17 | `prefers_dish(user_profile, dish)` | **Mới.** `like` hoặc `dislike`, mỗi cặp tối đa một cạnh |

## 5. Dinh dưỡng

### 16 chỉ số

| Tagname | Chỉ số | Đơn vị | Tagname | Chỉ số | Đơn vị |
|---|---|---|---|---|---|
| ENERC | Năng lượng | kcal | VITA_RAE | Vitamin A | µg RAE |
| PROTCNT | Chất đạm | g | THIA | Vitamin B1 | mg |
| FAT | Chất béo | g | RIBF | Vitamin B2 | mg |
| CHOCDF | Carbohydrate | g | NIA | Vitamin B3 | mg |
| FIBC | Chất xơ thô | g | VITB6A | Vitamin B6 | mg |
| CA | Canxi | mg | DFE | Folate (B9) | µg DFE |
| FE | Sắt | mg | VITB12 | Vitamin B12 | µg |
| ZN | Kẽm | mg | VITC | Vitamin C | mg |

FIBC là xơ thô, không phải tổng chất xơ (FIBTG). Vì vậy mục tiêu `prefer_fiber` trả `unsupported_goal`.

### Luật về giá trị thiếu và giá trị 0

- **Không bắt buộc Food có đủ 16 giá trị.** Mỗi Food vẫn có đủ 16 bản ghi `nutrient_content`, nhưng bản ghi có thể chưa biết.
- **Thiếu** nghĩa là `status=unknown, value=null`. Trong CSV, ô này để trống nên pandas đọc thành `NaN`.
- **Bằng 0** nghĩa là nguồn ghi 0: `status=known, value=0`. Đây là số đo thật.
- Không bao giờ đổi null thành 0 hay ngược lại.
- Món vẫn được nhận dù nguyên liệu thiếu vài chỉ số.
- R06 tính riêng từng chỉ số. Nếu chỉ số n thiếu ở một nguyên liệu đã định lượng, n là null ở Dish, Meal và Menu chứa nó. Các chỉ số khác vẫn tính.
- R05 chỉ chặn kết luận (`requires_review`) khi chỉ số bị thiếu là chỉ số mà mục tiêu của người dùng cần, ví dụ `prefer_calcium` mà CA là null. Chỉ số không liên quan bị thiếu thì không loại menu.

### Thứ tự nguồn cho từng chỉ số

```text
mỗi nguyên liệu
  mã:      SOT02 2007 → mã mới của CSDL Viện Dinh dưỡng (chỉ tên đã duyệt) → USDA SR28
  chỉ số:  lấy từ nguồn của mã; còn thiếu thì bù từ USDA SR28 nếu đã ghép mã USDA
           vẫn thiếu → null (unknown)
  ngoại lệ: năng lượng VDD 0 hoặc 1 kcal trong khi macro > 1 g được coi là thiếu
```

Mỗi bản ghi ghi rõ `source_id` riêng, nên có thể truy từng con số về đúng nguồn và cột.

## 6. Người dùng và bối cảnh

| Thông tin | Nơi lưu | Giá trị |
|---|---|---|
| Đặc điểm cá nhân | `user_profile.profile` | `age` 18–100, `sex`, `height_cm`, `weight_kg`, `activity` |
| Mức vận động | `profile.activity` | Thang DGA `low/moderate/high` (R11 tra bảng) hoặc thang EER `inactive/low_active/active/very_active` (R11 dùng phương trình). Không tự quy đổi giữa hai thang |
| Mục tiêu cân nặng | `weight_goal` | `maintain_weight`, `lose_weight`, `gain_weight` |
| Mục tiêu dinh dưỡng | `nutrition_goal` | `none`, `prefer_protein`, `prefer_calcium` |
| Diet, dị ứng, cần tránh | REL07, REL06, REL11 | |
| Sở thích | REL12 (Food), REL17 (Dish) | |
| Nhu cầu dinh dưỡng | Tính lúc chạy, không lưu | |

Bối cảnh bữa ăn là tham số của truy vấn, không lưu vào hồ sơ. Bối cảnh có đúng ba trường:

```json
{"meal_type": "lunch", "available_ingredients": ["food_3025", "food_4005"], "people_count": 3}
```

**30 hồ sơ mới** (`user_001`–`user_030`), sinh lại từ đầu, không giữ hồ sơ cũ nào:

| Nhóm | Số hồ sơ | Nội dung |
|---|---:|---|
| Tổ hợp đầy đủ | 27 | 3 diet × 3 weight_goal × 3 nutrition_goal, mỗi tổ hợp đúng một hồ sơ |
| Biên 1 (`user_028`) | 1 | Dị ứng giáp xác và thích một món chứa tác nhân đó. Kỳ vọng `rejected` ở món và các cấp cha |
| Biên 2 (`user_029`) | 1 | Muốn giảm cân nhưng không khai chiều cao nên không tính được BMI. Kỳ vọng `requires_review` |
| Biên 3 (`user_030`) | 1 | `prefer_calcium`, có ứng viên thiếu CA. Kiểm tra null và R05 |

Phân bố: 12 ordinary, 9 vegetarian, 9 vegan. 14 hồ sơ có dị ứng. Mức vận động trải đều trên cả hai thang.

## 7. Rules (21)

Thứ tự ưu tiên trạng thái là `rejected > requires_review > eligible_in_model`. Luật mềm không vượt được ràng buộc cứng. Hai chế độ chạy: `default` và `legacy_demo` (giữ công thức cũ của R12/R14 để chạy test hồi quy).

| Luật | Loại | Nội dung |
|---|---|---|
| R01 | hard | Loại food chứa tác nhân người dùng dị ứng |
| R02 | hard | Lan truyền trạng thái Food → Dish → Meal → Menu |
| R03 | hard | Loại food không hợp chế độ ăn |
| R04 | hard | Loại food người dùng cần tránh |
| R05 | hard | Chặn kết luận khi thiếu dữ liệu cần thiết, kể cả gia vị bỏ qua chưa đủ bằng chứng |
| R06 | calculation | Tổng hợp hàm lượng theo suất, bữa, ngày; null lan truyền theo từng chỉ số |
| R07 | soft | Ưu tiên protein theo mục tiêu |
| R08 | soft | **Đổi.** Chỉ còn ưu tiên canxi; `prefer_fiber` trả `unsupported_goal` |
| R09 | soft | **Đổi.** Sở thích ±1 theo Food và theo Dish |
| R10 | hard | Xác nhận `eligible_in_model` |
| R11 | calculation | **Đổi.** Năng lượng duy trì theo bảng DGA hoặc phương trình EER |
| R12 | calculation | **Đổi.** Mục tiêu năng lượng theo `weight_goal`. Mặc định: giữ cân bằng mức duy trì |
| R12R | hard | **Mới.** Chặn yêu cầu đổi cân nặng khi chưa có mục tiêu kcal đã duyệt |
| R13 | hard | Chặn mục tiêu giảm cân khi BMI < 25 hoặc thiếu dữ kiện |
| R14 | soft | **Đổi.** Ưu tiên menu có năng lượng gần mục tiêu ngày nhất |
| R15 | soft | Ưu tiên thực đơn phủ nhiều nhóm thực phẩm |
| R16 | hard | **Mới.** Cấu trúc bữa đúng template (role bắt buộc và tùy chọn) |
| R17 | hard | **Mới.** Thời điểm bữa đúng template |
| R18 | soft | **Mới.** So phân bổ năng lượng giữa các bữa với cấu hình có nguồn; bỏ qua nếu chưa có cấu hình |
| R19 | calculation | **Mới.** Nhu cầu chất (RDA protein 0,8 g/kg, canxi theo tuổi và giới, AMDR) và độ phủ của thực đơn |
| R20 | soft | **Mới.** Ưu tiên ít lặp món giữa ba bữa |

Chi tiết IF–THEN của từng luật ở [kb/rules.md](kb/rules.md).

## 8. Quy mô dữ liệu dự kiến

| Hạng mục | KB gốc (`main`) | Đích |
|---|---:|---:|
| Food | 30 | Số mã thực tế được món hợp lệ dùng (không đặt mốc) |
| Nutrient | 6 | 16 |
| Dish | 12 | 150, theo 12 role |
| Meal | 15 | 120, theo 6 template và 3 thời điểm |
| Menu | 5 | 30, mỗi thực đơn 3 bữa |
| UserProfile | 7 | 30 hồ sơ mới |
| Test | 14 ca đặc tả, 65 unit test | 24 ca đặc tả TC01–TC24 cùng unit test |

**150 món theo role chính:** staple 10, main_dish 35, vegetable_dish 22, soup 20, rice_plate 12, noodle_dish 14, light_dish 10, porridge 7, salad 6, side_dish 5, dessert 6, beverage 3.

**120 bữa theo template và thời điểm:**

| Template | Sáng | Trưa | Tối | Tổng |
|---|---:|---:|---:|---:|
| MT01 | 0 | 22 | 23 | 45 |
| MT02 | 3 | 8 | 9 | 20 |
| MT03 | 10 | 7 | 8 | 25 |
| MT04 | 12 | 3 | 0 | 15 |
| MT05 | 5 | 1 | 1 | 7 |
| MT06 | 0 | 4 | 4 | 8 |
| **Tổng** | **30** | **45** | **45** | **120** |

**Cùng 120 bữa theo chế độ ăn:** ordinary 80 (20/30/30), lacto-ovo 24 (6/9/9), vegan 16 (4/6/6).

**30 thực đơn:** ordinary 20, lacto-ovo 6, vegan 4.

**Bộ test:** giữ TC01–TC14 với ID mới và thêm TC15–TC24:

| Ca | Kiểm tra |
|---|---|
| TC15 | Parser HTML: hai tab trùng, JSON-LD hỏng, sản phẩm ngoài JSON-LD, slug có hậu tố |
| TC16 | Nguyên liệu bắt buộc ngoài nguồn làm hỏng cả món; cùng lỗi ở gia vị chỉ bỏ dòng đó |
| TC17 | Đổi đơn vị kg, mg, phân số, muỗng M/m, mL; nấu cho ba người theo tỷ lệ |
| TC18 | Bối cảnh: thời điểm, kho nguyên liệu, số người |
| TC19 | Đổi riêng từng mục tiêu; sở thích món không vượt ràng buộc |
| TC20 | R16–R20, slot thiếu, sai thời điểm, món nhiều role, trùng món, thiếu bữa |
| TC21 | 30 hồ sơ, 27 tổ hợp duy nhất, 3 ca biên, chạy lại cho cùng kết quả |
| TC22 | RDA protein, canxi ở mốc tuổi 50/51 và 70/71, AMDR, null khác 0 |
| TC23 | Gia vị nêm có mã, tùy khẩu vị, không mã, thiếu hệ số; đường làm caramel |
| TC24 | Gia vị bỏ qua không tạo Food hay cạnh, nhưng vẫn được xét dị ứng và chế độ ăn |

## 9. Hiện trạng KB V1

Bản dựng ở `build/v1/kb/` gồm bốn JSON và thư mục `csv/` (một CSV cho mỗi loại thực thể, cùng `edges.csv`, `negative_edges.csv`, `sources.csv`). Thư mục `kb/` vẫn là KB gốc và chỉ được thay khi bản dựng đạt.

**Trạng thái: BLOCKED ở Dish, Meal, Menu.** Validator báo 0 lỗi và 7 cảnh báo Atwater (do dữ liệu nguồn). Toàn bộ 147 unit test đạt.

| Hạng mục | Hiện có | Đích | Thiếu |
|---|---:|---:|---:|
| Food | 127 | — | — |
| Nutrient / NutrientContent | 16 / 2032 | 16 / 16 × Food | 0 |
| Dish | 87 | 150 | 63 |
| Meal | 47 | 120 | 73 |
| Menu | 20 | 30 | 10 |
| UserProfile | 30 | 30 | 0 |
| MealRole / MealTemplate | 12 / 6 | 12 / 6 | 0 |

**Từ crawl đến món:** đọc được 2490/2490 trang, không lỗi; 2422 trang có số suất. Có 157 công thức hợp lệ theo cách tính ước lượng (mọi nguyên liệu chính đều tính được); chọn 87 món theo quota role.

| Role | Chọn / đích | Role | Chọn / đích |
|---|---:|---|---:|
| staple | 0 / 10 | noodle_dish | 0 / 14 |
| main_dish | 35 / 35 | light_dish | 9 / 10 |
| vegetable_dish | 7 / 22 | porridge | 4 / 7 |
| soup | 20 / 20 | salad | 6 / 6 |
| rice_plate | 3 / 12 | side_dish | 3 / 5 |
| dessert | 0 / 6 | beverage | 0 / 3 |

**Bữa theo template** (sáng/trưa/tối): MT01 = 0, vì không có món staple (SOT01 không có công thức cơm trắng); MT02 = 3/8/9, đủ; MT03 = 0, vì không có noodle_dish; MT04 = 9/3/0; MT05 = 5/1/1, đủ; MT06 = 0/4/4, đủ. Cả 47 bữa và 20 thực đơn đều thuộc ordinary.

**Dinh dưỡng:** trong 2032 bản ghi có 1563 giá trị dương, 186 giá trị 0 và 283 giá trị chưa biết. Theo nguồn: SOT02 1558, USDA SR28 362, Viện Dinh dưỡng 112. Chỉ số thiếu nhiều nhất trong 127 Food là VITB12 (42), VITA_RAE (41), DFE (36), VITB6A (35), ZN (28), FIBC (23). Năng lượng, đạm và carbohydrate không thiếu.

**Hạn chế đã biết:**

1. Cả 127 Food đều có `allergen_status` và `diet_status` là `unknown`. Bảng dinh dưỡng 2007, CSDL Viện và USDA không phải bằng chứng về dị ứng hay chế độ ăn, và danh sách mã dị ứng của bảng 2013 không được dùng lại. Hệ quả:
   - chưa có cạnh `contains_allergen`;
   - R05 trả `requires_review` cho người có dị ứng;
   - mới có 1 món vegan và 1 món lacto-ovo, nên chưa sinh được bữa hay thực đơn chay.
2. 30 hồ sơ được sinh khi danh mục Food và Dish còn rỗng, nên chưa có cạnh sở thích (REL12, REL17) và cần tránh (REL11). Cạnh "thích món chứa dị nguyên" của `user_028` đang hoãn.
3. Chưa có món cho các role staple, noodle_dish, dessert, beverage. Phần thiếu ở noodle_dish chủ yếu do lượng dùng chung ("hành tỏi băm"), đơn vị của đậu hũ chiên và sả cây chưa quy đổi được.
4. Năng lượng thực đơn thấp: 356–1093 kcal mỗi người mỗi ngày (trung vị 682), trong khi `user_001` cần 2000 kcal. Lý do: không có món staple (cơm), mỗi bữa thường chỉ 1–3 món, và dầu ăn không ghi lượng thì không được tính. R14 vẫn xếp hạng theo độ lệch, nhưng chưa thực đơn nào đạt mục tiêu.

## 10. Thay đổi so với KB gốc (tóm tắt)

| Phần | KB gốc (`main`) | Hiện tại |
|---|---|---|
| Concept | 10 | 12 (+`meal_role`, `meal_template`) |
| Relation | 12 | 17 (+REL13–REL17; REL09 thêm `assigned_role`) |
| Rule | 15 | 21 (+R12R, R16–R20; R08, R09, R11, R12, R14 đổi) |
| Nutrient | 6, theo `usda_nutrient_id` | 16, theo tagname INFOODS |
| Nguồn dinh dưỡng | USDA | SOT02 2007 → Viện Dinh dưỡng → USDA SR28 |
| Giá trị thiếu | — | null (unknown), khác 0; không bắt buộc đủ 16 giá trị |
| Hồ sơ | 7, `context` lẫn mục tiêu | 30 mới, `profile` + `weight_goal` + `nutrition_goal` |
| Bối cảnh bữa | lưu trong hồ sơ | tham số truy vấn 3 trường |
| Dish | 12, nhập tay | từ công thức SOT01, có `source_url`, `skipped_seasonings`, hạng A/B |
| Test | TC01–TC14, 65 unit test | TC01–TC24, 147 unit test |
