# Mô hình biểu diễn tri thức (Bước 3)

> **Ghi chú phân công:** theo README, "Mô hình biểu diễn và Rules IF–THEN" là phần của Võ Hoài Chiều. Tài liệu này do Bùi Huy Chương (Karry) viết để hỗ trợ, tổng hợp từ các tệp đã có ([concepts.md](concepts.md), [relations.md](relations.md), [rules.md](rules.md), `schema/*.json`), **cần Chiều duyệt**. Luật R01–R10 do Chiều đặc tả; R11–R15 do Karry bổ sung trong TH2. R16–R20 và R12R được thêm trong lần dựng lại theo `data/pipeline.md` (cùng các thay đổi ở R08, R09, R11, R12, R14), **cần nhóm duyệt**.

> Hệ thống chỉ mang tính tham khảo trong phạm vi tri thức đã mô hình hóa, không thay thế tư vấn của bác sĩ hoặc chuyên gia dinh dưỡng. Hồ sơ người dùng là dữ liệu giả lập.

Tổng quan toàn bộ KB (nguồn, quy mô, hiện trạng): [../KNOWLEDGE_BASE_DESCRIPTION.md](../KNOWLEDGE_BASE_DESCRIPTION.md). Cách chạy: [../../README.md](../../README.md). Mọi ID ví dụ dưới đây lấy từ KB V1 (`build/v1/kb/`).

## 1. Mô hình lựa chọn và lý do

Nhóm chọn mô hình **Concepts – Attributes – Relations – Facts – Rules** (README). Mô hình này phù hợp với bài toán tư vấn dinh dưỡng vì:

- **Đối tượng có cấu trúc thuộc tính rõ ràng**: thực phẩm có mã SOT02, trạng thái chế biến, nguồn gốc, hàm lượng trên 100 g; người dùng có tuổi, giới, mức vận động, mục tiêu cân nặng, mục tiêu dinh dưỡng. Concept + Attribute (giống frame) mô tả được kiểu và ràng buộc của từng trường.
- **Quan hệ nhiều–nhiều có thuộc tính trên cạnh**: món dùng nhiều nguyên liệu với `amount_g`; bữa gồm nhiều món với `servings` và `assigned_role`; món có vai trò với `is_primary`. Relations có domain/range, bội số và `edge_attributes`.
- **An toàn đòi hỏi phân biệt "không" với "chưa biết"**: thiếu cạnh "chứa dị nguyên" không có nghĩa là an toàn; thiếu số liệu dinh dưỡng không có nghĩa là bằng 0. Quan hệ dùng ngữ nghĩa 3 giá trị, hàm lượng dùng `known`/`unknown`.
- **Suy luận gồm loại trừ, tính toán và ưu tiên**: Rules IF–THEN chia theo pha giúp ràng buộc cứng luôn được xét trước ưu tiên mềm, và mỗi kết luận truy vết được.
- **Lưu trữ khớp ví dụ JSON/Python trong slide** (trang 13–14), tách tri thức (JSON) khỏi chương trình.

## 2. Mô tả hình thức

Cơ sở tri thức là bộ năm

$$K = (C,\ A,\ Rel,\ F,\ R)$$

| Thành phần | Định nghĩa | Lưu ở |
|---|---|---|
| `C` | Tập 12 concept: food, food_group, nutrient, nutrient_content, allergen, dish, meal, menu, user_profile, diet_pattern, meal_role, meal_template | `concepts.json#concepts` |
| `A` | `A(c) = {(a, τ, κ)}`: tên thuộc tính `a`, kiểu/miền giá trị `τ` (string, integer, number, object, list, enum, null), ràng buộc `κ` (required, const, minimum, maximum, exclusive_minimum, required_fields, items_enum) | `concepts.json#concepts[].attributes`, `meta_schema` |
| `Rel` | `r = (name, dom, ran, card, E_attr, neg)`: miền và miền giá trị thuộc `C`, bội số `card = (objects_per_subject, subjects_per_object)`, thuộc tính cạnh `E_attr`, chính sách phủ định `neg` | `relations.json#relations` (17 quan hệ) |
| `F` | `F = (E, F⁺, F⁻, S)`: thực thể `e = (id, c, val)` với `val` thỏa `A(c)`; cạnh khẳng định `F⁺`; cạnh phủ định tường minh `F⁻`; nguồn `S` | `facts.json#entities, edges, negative_edges, sources` |
| `R` | `ρ = (id, phase, priority, kind, LHS, RHS, sources)`, `kind ∈ {hard, soft, calculation}`, `phase` theo `evaluation_plan` (mục 2.2) | `rules.json#rules` (21 luật, đặc tả + `exec`) |

Các **hàm tính toán** (tổng dinh dưỡng, nhu cầu năng lượng, BMI, nhu cầu chất, điểm sở thích, độ phủ nhóm) không là thành phần riêng; chúng là vế phải của luật loại `calculation` (R06, R11, R12, R19) hoặc nằm trong điều kiện/điểm xếp hạng (R07–R09, R13–R15, R18, R20), được khai báo dạng dữ liệu trong `exec`. Giá trị theo người (nhu cầu, mục tiêu năng lượng, nhu cầu chất) tính lại mỗi lần suy diễn, không lưu thành Fact.

**Ký hiệu.** `r(x, y)` là quan hệ khẳng định; `Not(r(x, y))` là phủ định; `x.a` là thuộc tính; `status(u, x) ∈ {rejected, requires_review, eligible_in_model}` là kết luận cho người dùng `u` và ứng viên `x`; `N(x, n)` là hàm lượng chất `n` của `x` theo cơ sở so sánh của concept; `ctx` là bối cảnh bữa ăn của truy vấn.

### 2.1. Ngữ nghĩa 3 giá trị của quan hệ

$$
⟦r(x,y)⟧ =
\begin{cases}
\text{true} & (r,x,y) \in F^+\\
\text{false} & (r,x,y) \in F^-\\
\text{false} & neg(r) \text{ có } status\_attribute\ s \text{ và } x.s = complete\\
\text{unknown} & \text{còn lại}
\end{cases}
$$

Áp dụng cho `contains_allergen` (`s = allergen_status`) và `compatible_with_diet` (`s = diet_status`). Các quan hệ khai báo của người dùng (`allergic_to`, `avoids_food`, `prefers_food`, `prefers_dish`) dùng thế giới đóng; độ đầy đủ của khai báo do thuộc tính `allergy_status`/`avoid_status` và R05 xử lý. Ràng buộc nhất quán: `F⁺ ∩ F⁻ = ∅`.

Gia vị bị bỏ qua khi tính dinh dưỡng (`dish._meta.skipped_seasonings`) vẫn có ngữ nghĩa 3 giá trị riêng cho dị ứng và chế độ ăn: thuộc danh sách `allergen_ids`/`diet_compatible` → `true`; trạng thái `complete` mà không thuộc → `false`; trạng thái `unknown` mà không thuộc → `unknown`. R01, R03, R05 xét các gia vị này độc lập với định lượng.

### 2.2. Trạng thái, xung đột và suy diễn

- Thứ tự trạng thái: `rejected ≻ requires_review ≻ eligible_in_model`; `status(u, x)` là trạng thái nặng nhất trong mọi kết luận về `x`, nên luật ưu tiên mềm không bao giờ gỡ được kết luận của luật cứng.
- Suy diễn tiến theo `rules.json#evaluation_plan`:
  1. `validate_structure`;
  2. `hard_constraints + propagation` lặp tới **điểm cố định**;
  3. `aggregation`;
  4. `goal_checks + propagation` lặp tới điểm cố định;
  5. `eligibility`;
  6. `reporting`;
  7. `ranking`.
  
  Trong một pha, priority lớn hơn xét trước, cùng priority thì theo mã luật.
- Xếp hạng là thứ tự từ điển trên các luật pha `ranking` theo priority, cuối cùng theo ID tăng dần. Chỉ so các ứng viên `eligible_in_model` cùng concept và cùng cơ sở `comparison_basis`: Food `per_100g`, Dish `per_serving`, Meal `per_person`, Menu `per_person_day`.
- Hai chế độ (`rules.json#modes`): `default` (khuyến nghị) và `legacy_demo` (hồi quy với bản cũ: R12 dùng `max(nhu cầu − 500, sàn theo giới)` cho `lose_weight`, R14 có nhánh "ít kcal hơn" ở cấp Dish).
- Mỗi kết luận lưu `(mã luật, lý do, Facts tiền đề, thành phần con)`. Đây là cơ sở của cơ chế giải thích.

### 2.3. Dữ liệu dinh dưỡng thiếu và số 0

- Có 16 nutrient, mỗi nutrient là một tagname INFOODS của SOT02:

  | Tagname | Đơn vị | Tagname | Đơn vị |
  |---|---|---|---|
  | `ENERC` | kcal | `THIA` (B1) | mg |
  | `PROTCNT` | g | `RIBF` (B2) | mg |
  | `FAT` | g | `NIA` (B3) | mg |
  | `CHOCDF` | g | `VITB6A` | mg |
  | `FIBC` (xơ thô) | g | `DFE` (folate) | µg DFE |
  | `CA` | mg | `VITB12` | µg |
  | `FE` | mg | `VITC` | mg |
  | `ZN` | mg | | |
  | `VITA_RAE` | µg RAE | | |

  Mỗi Food có đúng 16 bản ghi `nutrient_content` (REL02 `16..16`), trên `basis_g = 100` g phần ăn được.
- **Một Food không bắt buộc có đủ 16 giá trị.**
  - Chỉ số thiếu ghi `status = unknown`, `value = null`; trong CSV, ô này để trống nên pandas đọc ra NaN.
  - Số 0 có trong nguồn ghi `status = known`, `value = 0`. Đó là số 0 thật.
  - Hai trường hợp này khác nhau. Không bao giờ đổi `null` thành 0.
  - Ví dụ: `food_3025` (đậu phụ) có `nc_3025_vita_rae` = `unknown, null` và `nc_3025_vitb12` = `known, 0.0`.
- Mỗi chỉ số lấy lần lượt theo thứ tự nguồn:
  1. SOT02, Bảng thành phần thực phẩm Việt Nam 2007 (`source_sot02`);
  2. mã mới của CSDL Viện Dinh dưỡng (`source_vdd`), chỉ dùng tên đã duyệt trong `curation/vdd_aliases.csv`;
  3. USDA SR28 (`source_usda_sr28`), để bù chỉ số còn thiếu.
  
  Mỗi bản ghi ghi `source_id` riêng. Với VDD, năng lượng 0/1 kcal mà macro > 1 g được coi là thiếu.
- **R06 lan truyền null theo từng chỉ số.** Nếu chỉ số `n` thiếu ở một thành phần đã định lượng, thì `n` là `null` ở Dish/Meal/Menu, còn các chỉ số khác vẫn được tính. Vì vậy món vẫn được nhận dù nguyên liệu thiếu vài chỉ số.
- **R05 chỉ chặn khi chỉ số thiếu là chỉ số mà mục tiêu của người dùng cần.** Ví dụ người dùng có `prefer_calcium` mà `CA` của ứng viên là `null` thì ứng viên thành `requires_review`. Người không đặt mục tiêu canxi thì không bị chặn vì `CA` thiếu.

### 2.4. Hồ sơ người dùng và bối cảnh bữa ăn

- `user_profile.profile` gồm:
  - `age` (18–100) và `sex`;
  - `activity`, theo một trong hai thang: thang DGA `low/moderate/high` hoặc thang PAL `inactive/low_active/active/very_active`. Hai thang không tự quy đổi sang nhau;
  - `height_cm`, `weight_kg`.
- Ngoài `profile` có hai trường mục tiêu tách riêng:
  - `weight_goal ∈ {maintain_weight, lose_weight, gain_weight}`;
  - `nutrition_goal ∈ {none, prefer_protein, prefer_calcium}`. Giá trị cũ `prefer_fiber` vẫn hợp lệ về kiểu, nhưng R05 trả `unsupported_goal` vì SOT02 chỉ có `FIBC` (xơ thô), không có `FIBTG`.
- **Bối cảnh bữa ăn không lưu trong hồ sơ.** Nó là tham số của truy vấn, gồm đúng ba trường `ctx = {meal_type, available_ingredients, people_count}`:
  - `meal_type`: thời điểm ăn;
  - `available_ingredients`: danh sách ID Food đang có;
  - `people_count`: số nguyên dương.
  
  Engine kiểm tra bối cảnh riêng (`context_checks`), tách khỏi kết luận an toàn. Ứng viên không hợp bối cảnh bị đưa ra ngoài danh sách xếp hạng (`context_excluded`), nhưng trạng thái của nó không đổi.

## 3. Ánh xạ thành phần tri thức (Bước 1) vào mô hình

| Concept (C) | Thuộc tính chính (A) | Ví dụ Facts (F) | Vai trò trong luật (R) |
|---|---|---|---|
| `food` | sot02_code, food_state, origin, allergen_status, diet_status | `food_3025` (ĐẬU PHỤ, raw, plant); `food_usda_15149` (Tôm, USDA) | đối tượng chính của R01, R03–R05, R13; ứng viên cấp 1 |
| `food_group` | name, criterion | `group_protein` (10 nhóm, ánh xạ từ FOOD_GROUP của SOT02) | phân loại; R15 đếm 6 nhóm có mặt |
| `nutrient` | unit, tagname | `nutrient_calcium` (CA, mg) | 16 chỉ số; chất mục tiêu (R07, R08, R12, R14, R19) |
| `nutrient_content` | value, basis_g = 100, status, source_id, source_record_id | `nc_3025_vitb12` (known, 0); `nc_7069_ca` (unknown, null) | đầu vào R06; `unknown` kích hoạt R05 khi là chất mục tiêu |
| `allergen` | name, description | `allergen_shellfish` | vế trái R01; loại nhóm sữa trong R15 |
| `dish` | servings, recipe_status, source_url, `_meta.skipped_seasonings`, `_meta.grade` | `dish_canh_khoai_mi_nau_tom` (4 suất, grade B) | ứng viên cấp 2; R02 lan truyền, R06 tổng hợp |
| `meal` | meal_type ∈ {breakfast, lunch, dinner} | `meal_lunch_001` (theo mt02) | ứng viên cấp 3; R16, R17 |
| `menu` | scope = one_day | `menu_ordinary_01` | ứng viên cấp 4; R12, R14, R15, R18–R20 |
| `user_profile` | profile (age, sex, activity, height_cm, weight_kg), weight_goal, nutrition_goal, allergy_status, avoid_status | `user_001` … `user_030` | chủ thể suy luận `?u` của mọi luật |
| `diet_pattern` | policy_description, policy_status | `diet_vegan` | vế trái R03; `policy_status = unknown` kích hoạt R05 |
| `meal_role` | code (12 vai trò), description | `role_soup`, `role_rice_plate` | vai trò món trong bữa; R16 |
| `meal_template` | meal_times | `mt01` … `mt06` (`mt02` Rice Plate: breakfast/lunch/dinner) | khuôn cấu trúc bữa; R16, R17 |

12 mã `meal_role`:

| Mã | Mã | Mã |
|---|---|---|
| staple | rice_plate | salad |
| main_dish | noodle_dish | side_dish |
| vegetable_dish | light_dish | dessert |
| soup | porridge | beverage |

Các loại tri thức của TH1 được biểu diễn như sau:

| Loại tri thức | Biểu diễn bằng |
|---|---|
| khái niệm | `C` |
| thuộc tính | `A` |
| quan hệ | `Rel` |
| sự kiện (thực phẩm, hàm lượng, công thức, mẫu bữa, hồ sơ) | `F` |
| luật (loại trừ, tính toán, ưu tiên) | `R` |
| ràng buộc dữ liệu (kiểu, enum, bội số, đúng một vai trò chính, cấu trúc gia vị bỏ qua, `F⁺ ∩ F⁻ = ∅`) | `A`, `card`, `neg`, do `validate_kb` kiểm tra |
| kinh nghiệm/heuristic (ưu tiên mục tiêu, sở thích, cân bằng nhóm, ít lặp món) | luật `soft` |

## 4. Ánh xạ quan hệ (Bước 2) vào mô hình

| Mã | Quan hệ | Lưu trong F | Thuộc tính cạnh | Phủ định | Luật dùng |
|---|---|---|---|---|---|
| REL01 | `belongs_to_group(food, food_group)` 1..1 | `edges` | — | — | R15 |
| REL02 | `has_nutrient_content(food, nutrient_content)` 16..16 | `edges` | — | — | R05, R06 |
| REL03 | `measures_nutrient(nutrient_content, nutrient)` 1..1 | `edges` | — | — | R05, R06 |
| REL04 | `uses_ingredient(dish, food)` 1..* | `edges` | amount_g > 0, unit = g, quantity_basis = recipe_total | — | R02, R06, R09, R15 |
| REL05 | `contains_allergen(food, allergen)` 0..5 | `edges` + `negative_edges` | — | 3 giá trị theo `allergen_status` | R01, R05 |
| REL06 | `allergic_to(user_profile, allergen)` 0..5 | `edges` | — | thế giới đóng + `allergy_status` | R01, R05, R15 |
| REL07 | `follows_diet(user_profile, diet_pattern)` 1..1 | `edges` | — | — | R03, R05, R15 |
| REL08 | `compatible_with_diet(food, diet_pattern)` 0..3 | `edges` + `negative_edges` | — | 3 giá trị theo `diet_status` | R03, R05 |
| REL09 | `contains_dish(meal, dish)` 1..* | `edges` | servings > 0 (một người), assigned_role | — | R02, R06, R16 |
| REL10 | `contains_meal(menu, meal)` 3..3 | `edges` | — | — | R02, R06, R20 |
| REL11 | `avoids_food(user_profile, food)` 0..* | `edges` | — | thế giới đóng + `avoid_status` | R04, R05 |
| REL12 | `prefers_food(user_profile, food)` 0..* | `edges` | preference ∈ {like, dislike} | — | R04 (ghi xung đột), R09 |
| REL13 | `has_meal_role(dish, meal_role)` 1..* | `edges` | is_primary (đúng một cạnh `true`) | — | R16; đếm quota theo vai trò chính |
| REL14 | `requires_role(meal_template, meal_role)` 1..* | `edges` | min = max = 1 | — | R16 |
| REL15 | `allows_role(meal_template, meal_role)` 0..* | `edges` | min = 0, max = 1 | — | R16 |
| REL16 | `instantiates_template(meal, meal_template)` 1..1 | `edges` | — | — | R16, R17 |
| REL17 | `prefers_dish(user_profile, dish)` 0..* | `edges` | preference ∈ {like, dislike} | — | R09 |

Quy ước của `contains_dish`:

- `servings` là số suất chuẩn cho **một** người. Số người ăn lấy từ `ctx.people_count` khi truy vấn, không lưu trên cạnh.
- `assigned_role` là slot mà món chiếm trong template của bữa. Nó phải là một trong các role của món theo REL13, và mỗi món chỉ chiếm một slot.

**Quan hệ dẫn xuất (không lưu, không thêm Relation):**

| Ký hiệu | Ý nghĩa |
|---|---|
| `children(x)` | các con của `x` qua REL04 ∪ REL09 ∪ REL10 (lấy từ `exec.via` của R02) |
| `foods(x)` | bao đóng bắc cầu của `children` xuống food |
| `status(u, x)` | kết luận cho người dùng `u` và ứng viên `x` |
| `N(x, n)` | hàm lượng tổng hợp (R06) |
| `uncounted_seasonings(x)` | gia vị chưa tính, gom từ các Dish con (R06) |
| `energy_requirement(u)`, `energy_target(u)`, `energy_ratio(u, menu)` | năng lượng theo người (R11, R12) |
| `needs(u)` | nhu cầu chất theo người (R19) |

## 5. Sơ đồ

### 5.1. Cấu trúc khái niệm và quan hệ

```mermaid
classDiagram
  direction LR
  class food {
    sot02_code
    food_state
    origin
    allergen_status
    diet_status
  }
  class food_group {
    criterion
  }
  class nutrient {
    unit
    tagname
  }
  class nutrient_content {
    value
    basis_g
    status
    source_id
  }
  class allergen {
    description
  }
  class dish {
    servings
    recipe_status
    source_url
    _meta.skipped_seasonings
  }
  class meal {
    meal_type
  }
  class menu {
    scope
  }
  class user_profile {
    profile
    weight_goal
    nutrition_goal
    allergy_status
    avoid_status
  }
  class diet_pattern {
    policy_status
  }
  class meal_role {
    code
  }
  class meal_template {
    meal_times
  }
  food "0..*" --> "1" food_group : belongs_to_group
  food "1" --> "16" nutrient_content : has_nutrient_content
  nutrient_content "0..*" --> "1" nutrient : measures_nutrient
  dish "0..*" --> "1..*" food : uses_ingredient(amount_g)
  food "0..*" --> "0..5" allergen : contains_allergen (±)
  user_profile "0..*" --> "0..5" allergen : allergic_to
  user_profile "0..*" --> "1" diet_pattern : follows_diet
  food "0..*" --> "0..3" diet_pattern : compatible_with_diet (±)
  meal "0..*" --> "1..*" dish : contains_dish(servings, assigned_role)
  menu "0..*" --> "3" meal : contains_meal
  user_profile "0..*" --> "0..*" food : avoids_food
  user_profile "0..*" --> "0..*" food : prefers_food(preference)
  dish "0..*" --> "1..*" meal_role : has_meal_role(is_primary)
  meal_template "0..*" --> "1..*" meal_role : requires_role(min, max)
  meal_template "0..*" --> "0..*" meal_role : allows_role(min, max)
  meal "0..*" --> "1" meal_template : instantiates_template
  user_profile "0..*" --> "0..*" dish : prefers_dish(preference)
```

`(±)` đánh dấu quan hệ có cả cạnh khẳng định và phủ định (ngữ nghĩa 3 giá trị).

### 5.2. Các pha suy luận

```mermaid
flowchart TB
  V["validate_structure<br/>validate_kb: schema, tham chiếu, bội số, phủ định, template"] --> H
  subgraph H["hard_constraints + propagation, lặp tới điểm cố định"]
    direction LR
    R01["R01 dị ứng<br/>(cả gia vị bỏ qua)"] --> RJ(("rejected"))
    R03["R03 chế độ ăn"] --> RJ
    R04["R04 cần tránh"] --> RJ
    R16["R16 cấu trúc bữa"] --> RJ
    R17["R17 thời điểm bữa"] --> RJ
    R05["R05 thiếu dữ liệu"] --> RV(("requires_review"))
    R13["R13 giảm cân chưa xác nhận"] --> RV
    RJ --> R02["R02 lan truyền food → dish → meal → menu"]
    RV --> R02
  end
  H --> AG["aggregation: R06 tổng dinh dưỡng → R11 nhu cầu → R12 mục tiêu kcal"]
  AG --> GC["goal_checks + propagation: R12R"]
  GC --> EL["eligibility: R10 eligible_in_model"]
  EL --> RP["reporting: R19 nhu cầu chất và độ phủ"]
  RP --> RK["ranking: R07/R08/R14 → R09 → R15 → R18 → R20 → ID"]
```

### 5.3. Một chuỗi suy luận thật trong KB V1

`user_002` dị ứng giáp xác. Món `dish_rau_muong_xao_mam_ruoc` có gia vị bỏ qua "mắm ruốc" (`reason = no_amount`, `allergen_ids = [allergen_shellfish]`, `allergen_status = complete`). Gia vị này không có lượng nên không vào REL04 và R06, nhưng R01 vẫn xét nó:

```mermaid
flowchart LR
  F1["allergic_to(user_002, allergen_shellfish)<br/>fact_05127"] --> R1{R01}
  F2["dish_rau_muong_xao_mam_ruoc._meta.skipped_seasonings<br/>mắm ruốc: allergen_shellfish"] --> R1
  R1 --> S1["dish_rau_muong_xao_mam_ruoc: rejected"]
  S1 -->|"R02 qua fact_05023 contains_dish"| S2["meal_dinner_002: rejected"]
  S2 -->|"R02 qua fact_05109 contains_meal"| S3["menu_ordinary_15: rejected"]
```

## 6. Danh sách luật và phân loại

| Mã | Phân loại | Biểu diễn hình thức | Nguồn / lý do |
|---|---|---|---|
| R01 | Ràng buộc – loại bỏ | `allergic_to(u,a) ∧ (⟦contains_allergen(f,a)⟧ = true ∨ a ∈ skipped(x).allergen_ids) → status(u,·) = rejected` [allergen_match] | FDA; thiết kế nhóm |
| R02 | Ràng buộc – lan truyền | `y ∈ children(x) ∧ status(u,y) = s, s ∈ {rejected, requires_review} → status(u,x) ⪰ s` | Món/bữa/thực đơn không an toàn nếu một thành phần không an toàn |
| R03 | Ràng buộc – loại bỏ | `follows_diet(u,d) ∧ ⟦compatible_with_diet(f,d)⟧ = false → rejected` [diet_mismatch] | NHS: chế độ chay, thuần chay |
| R04 | Ràng buộc – loại bỏ | `avoids_food(u,f) → rejected` [explicit_avoid]; nếu đồng thời `prefers_food(u,f) = like` thì ghi xung đột | Khai báo của người dùng là ràng buộc cứng (TH2) |
| R05 | Ràng buộc – chặn khi thiếu dữ liệu | Kết luận `requires_review` [missing_required_data] khi có một trong các điều kiện: (1) `u.allergy_status` hoặc `u.avoid_status` = unknown; (2) `d.policy_status` = unknown; (3) dị ứng hoặc chế độ ăn cho kết quả unknown, kể cả ở gia vị bỏ qua; (4) `x.recipe_status` = unknown; (5) `goal_nutrient(u,n) ∧ N(f,n) = null`; (6) `u.nutrition_goal = prefer_fiber` [unsupported_goal] | Không suy "an toàn" từ dữ liệu thiếu; thiếu giá trị ≠ 0 |
| R06 | Tính toán | `N(dish,n) = Σ amount_g · v(f,n)/100 ÷ servings`; `N(meal,n) = Σ servings · N(dish,n)`; `N(menu,n) = Σ N(meal,n)`; có đầu vào null ở chỉ số n thì n = null; gom `uncounted_seasonings` | FAO/INFOODS (tính công thức); SOT02 |
| R07 | Ưu tiên | `nutrition_goal = prefer_protein`: Food/Dish/Meal `x ≻ y` nếu `N(x,protein) > N(y,protein)`; Menu so `min(protein/RDA, 1)` | Health Canada (RDA protein) |
| R08 | Ưu tiên | như R07 với canxi (`prefer_calcium`); `prefer_fiber` → unsupported_goal (R05) | Health Canada (canxi) |
| R09 | Ưu tiên | `pref(u,x) = Σ w(f) + Σ w(d)` trên Food (REL12) và Dish (REL17) của `x`, mỗi ID đếm một lần; `w(like) = +1`, `w(dislike) = −1` | Sở thích là ưu tiên mềm (TH2) |
| R10 | Xác nhận | sau điểm cố định, không còn `rejected`/`requires_review` → `eligible_in_model`; hòa cuối cùng theo ID | Thiết kế nhóm |
| R11 | Tính toán | thang `low/moderate/high` → tra bảng DGA (`low→sedentary, moderate→moderately_active, high→active`); thang PAL, tuổi ≥ 19, có cao/nặng → `EER = a + b·tuổi + c·cao_cm + d·nặng_kg` (8 dòng giới × mức) | DGA 2020–2025 Table A2-2; Health Canada EER |
| R12 | Tính toán | `maintain_weight`: `target = EER`; `lose/gain_weight`: chỉ dùng mục tiêu kcal đã duyệt, đúng chiều, chưa có thì `target = null`; `legacy_demo`: `lose_weight` → `max(EER − 500, 1200♀ / 1500♂)`; `ratio(u,m) = N(m,energy)/target` | NHLBI; AHA/ACC/TOS 2013 |
| R12R | Ràng buộc – chặn (goal_checks) | `weight_goal ∈ {lose_weight, gain_weight} ∧ target(u) = null → requires_review` [weight_goal_needs_review] | Thiết kế nhóm |
| R13 | Ràng buộc – chặn (an toàn) | `weight_goal = lose_weight ∧ (BMI(u) = null ∨ BMI(u) < 25 ∨ sex ∉ {female, male}) → requires_review` mọi food; `BMI = kg / m²` | WHO: thừa cân khi BMI ≥ 25 |
| R14 | Ưu tiên | Menu `x ≻ y` nếu `|N(x,E) − target| < |N(y,E) − target|`; nhánh "ít kcal hơn" ở cấp Dish chỉ trong `legacy_demo` | NHLBI; thiết kế nhóm |
| R15 | Ưu tiên | khi đồng hạng theo R07/R08/R14 và R09: `cov(u,m) = |{g ∈ G(u) : ∃f ∈ foods(m), belongs_to_group(f,g)}|`, `G(u)` = 6 nhóm (starch, protein, vegetables, fruits, dairy, fats_oils), bỏ `group_dairy` nếu thuần chay hoặc dị ứng sữa | DGA 2020–2025 |
| R16 | Ràng buộc – loại bỏ | Meal có đúng một template; mỗi role bắt buộc đúng 1 món, role tùy chọn ≤ 1, không role ngoài template; `assigned_role` là role của món (REL13); một món một slot → nếu sai thì `rejected` [template_structure_invalid] | Thiết kế nhóm (pipeline mục 7.2) |
| R17 | Ràng buộc – loại bỏ | `meal.meal_type ∉ template.meal_times → rejected` [template_time_invalid] | Thiết kế nhóm |
| R18 | Ưu tiên | so phân bổ năng lượng giữa bữa với cấu hình có nguồn; hiện `config = null` nên bỏ qua, không chấm | Thiết kế nhóm |
| R19 | Tính toán (reporting) | `needs(u)`: RDA protein 0,8 g/kg; canxi 1000/1200 mg theo tuổi/giới; AMDR protein 10–35 %, carbohydrate 45–65 %, lipid 20–35 % của `target`; báo độ phủ của Menu, không chấm lại tiêu chí xếp hạng | Health Canada (macro, elements) |
| R20 | Ưu tiên | Menu ít Dish lặp giữa ba bữa hơn thì xếp trước | Thiết kế nhóm |

Tóm tắt phân loại:

| Loại | Luật |
|---|---|
| ràng buộc loại bỏ | R01, R03, R04, R16, R17 (lan truyền bởi R02) |
| ràng buộc chặn kết luận | R05, R13, R12R |
| xác nhận | R10 |
| tính toán | R06, R11, R12, R19 |
| ưu tiên/heuristic | R07, R08, R09, R14, R15, R18, R20 |

## 7. Ví dụ minh họa bằng dữ liệu thật (KB V1)

**7.1. Dị ứng qua gia vị bỏ qua (R01 + R02).** Chuỗi ở mục 5.3: `python src/demo_queries.py --kb build/v1/kb check user_002 menu_ordinary_15` in

```text
menu_ordinary_15 — Thực đơn diet_ordinary 15 [menu] với user_002: BỊ LOẠI
  • R01 (Loại food chứa tác nhân người dùng dị ứng): chứa tác nhân người dùng dị ứng — skipped_seasoning
      tiền đề: allergic_to(user_002, allergen_shellfish) [fact_05127]
      tiền đề: dish_rau_muong_xao_mam_ruoc._meta.skipped_seasonings[3]=mắm ruốc allergen_ids=['allergen_shellfish'] allergen_status=complete
      lan truyền R02: dish_rau_muong_xao_mam_ruoc -> meal_dinner_002 -> menu_ordinary_15
  Luật đã kích hoạt cho menu_ordinary_15: R01, R02, R05
```

**7.2. Thiếu dữ liệu dị ứng (R05).** Ví dụ này lấy từ bản dựng trước, khi cả 127 Food đều có `allergen_status = unknown`; bản dựng 20/12 đã có 203/343 Food complete (xem mục 8). Vì vậy với `user_002`, `dish_canh_khoai_mi_nau_tom` là `requires_review` vì:

- `food_2004`, `food_4037`, `food_7069`, `food_usda_15149` có `allergen_status = unknown` (lý do `food_allergen_unknown`);
- gia vị bỏ qua "Hạt nêm Aji-ngon® Heo" có `allergen_status = unknown` (lý do `seasoning_allergen_unknown`).

Hệ thống không kết luận món "an toàn".

**7.3. Tổng hợp dinh dưỡng và null theo từng chỉ số (R06).** `dish_canh_khoai_mi_nau_tom` có 4 suất. Gia vị bỏ qua (hành lá, ngò rí, cơm nóng, muối, đường, bột ngọt, hạt nêm) không được tính.

| Nguyên liệu (cạnh) | amount_g | kcal/100 g | Nguồn | Đóng góp kcal/suất | CA |
|---|---:|---:|---|---:|---|
| food_2004 CỦ SẮN (`fact_02714`) | 262.5 | 152 | source_sot02 | 99.75 | known |
| food_4037 HÀNH CỦ TƯƠI (`fact_02715`) | 3.333 | 26 | source_sot02 | 0.22 | known |
| food_7069 GIÒ LỤA (`fact_02716`) | 100 | 136 | source_sot02 | 34.00 | **unknown** |
| food_usda_15149 Tôm (`fact_02717`) | 200 | 71 | source_usda_sr28 | 35.50 | known |
| **Tổng / suất** | | | | **169.47** | **null** |

Kết quả của `demo_queries.py nutrients`:

- Năng lượng 169.47 kcal, protein 12.91 g, lipid 2.01 g, carbohydrate 25.37 g, vitamin C 22.40 mg/suất.
- Canxi là `null` (thiếu `nc_7069_ca`), xơ thô là `null` (thiếu `nc_usda_15149_fibc`). Chương trình ghi rõ "không thay bằng 0".

**7.4. Mục tiêu dinh dưỡng cần chỉ số bị thiếu (R05).** `user_030` (`prefer_calcium`) với cùng món: `CẦN XEM XÉT`, tiền đề `user_030.nutrition_goal=prefer_calcium cần nutrient_calcium (R08)` và `nc_7069_ca: status=unknown, value=null`, lan truyền R02 `food_7069 -> dish_canh_khoai_mi_nau_tom`.

`user_001` (`nutrition_goal = none`, không dị ứng, `allergy_status = complete`) không bị chặn vì CA thiếu: cả 87 Dish của bản dựng trước đều `eligible_in_model` với người này.

**7.5. Năng lượng và mục tiêu cân nặng (R11–R13, R19).**

| Hồ sơ | Dữ kiện | Kết quả |
|---|---|---|
| `user_001` | nữ, 28 tuổi, `moderate`, 51 kg, 158 cm | R11 tra hàng nữ 26–30, cột moderately_active → 2000 kcal/ngày. R12 `maintain_weight` → mục tiêu 2000. R19: protein RDA 40.8 g, canxi 1000 mg, AMDR protein 50–175 g, carbohydrate 225–325 g, lipid 44.4–77.8 g |
| `user_004` | nam, 42 tuổi, `low`, 82 kg, 168 cm, `lose_weight` | R11 → 2200 kcal. R12: chưa có mục tiêu kcal đã duyệt nên `energy_target` chưa xác định, và R12R chuyển ứng viên sang `requires_review` |
| `user_029` | `lose_weight`, thiếu `height_cm` | R13 `bmi_unknown` (`72 * 10000 / null ** 2 = null`) → `requires_review`. R05 cũng chặn vì `allergy_status`/`avoid_status` = unknown |

## 8. Đối chiếu mô hình với lưu trữ thực tế

| Thành phần mô hình | Tệp / khóa | Kiểm tra / thực thi |
|---|---|---|
| `C`, `A` | `schema/concepts.json` → `build/v1/kb/concepts.json` | `validate_kb`: kiểu, enum, const, minimum/maximum, required, `meta_schema` của `skipped_seasonings` |
| `Rel`, `card`, `E_attr`, `neg` | `schema/relations.json` → `relations.json` | `validate_kb`: domain/range, bội số, thuộc tính cạnh, phủ định hợp lệ, đúng một vai trò chính; `kb_loader.holds` (3 giá trị) |
| `F = (E, F⁺, F⁻, S)` | `build/v1/kb/facts.json` (+ `csv/`) | `validate_kb`: trùng ID, tham chiếu treo, `F⁺ ∩ F⁻ = ∅`, nguồn, cấu trúc template (R16/R17) |
| `S` | `schema/sources.json` (25 nguồn) | mọi `source_ids`/`source_id` phải trỏ tới đây |
| `R` | `schema/rules.json` (`if_all`/`if_any`/`then` + `exec`, `evaluation_plan`, `modes`) | `rule_dsl.check_exec`; `engine.py` thực thi theo `evaluation_plan` |
| Giải thích | kết quả suy luận | `explain.py`: mã luật, Facts tiền đề, đường lan truyền |

KB V1 (20/12/2026, PASS) có 343 Food, 492 Dish, 240 Meal, 60 Menu, 30 hồ sơ. Đã có 745 cạnh `compatible_with_diet` và 26 cạnh `contains_allergen` từ origin/dị nguyên được duyệt trong `curation/food_attributes.csv`: 203 Food complete, 140 Food còn unknown. Luật chay: món chay là món không có thịt, trứng, sữa, gà, cá, hải sản (lacto-ovo cho phép trứng, sữa); nguyên liệu chưa rõ nguồn gốc không chặn; gia vị bỏ qua chỉ chặn khi tên có thành phần động vật. Chưa có cạnh `avoids_food`, `prefers_food`, `prefers_dish`, và chưa có cạnh phủ định nào.

**Món ghép.** Một Dish có thể gồm Dish khác, ví dụ cơm phần = cơm trắng + cá thu kho + canh cải. Mô hình không thêm quan hệ mới: nguyên liệu của món con được cộng thẳng vào REL04 của món ghép theo tỷ lệ gram dòng / tổng gram món con, nên R01–R06 xét như nguyên liệu thường. Danh sách món con chỉ để truy vết, ghi ở `dish._meta.component_dishes` (`{url, name, grams}`, khai báo trong `meta_schema` của `schema/concepts.json`). Bản dựng có 39 món ghép. Hiện trạng đầy đủ và các hạn chế đã biết xem [kb_organization.md](kb_organization.md) mục 9 và [../KNOWLEDGE_BASE_DESCRIPTION.md](../KNOWLEDGE_BASE_DESCRIPTION.md).

Chi tiết định dạng, cách chạy và cách mở rộng xem [kb_organization.md](kb_organization.md).
