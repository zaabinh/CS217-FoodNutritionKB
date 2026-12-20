# Tổ chức cơ sở tri thức trên máy (Bước 4)

Tài liệu này mô tả CSTT của đề tài trên máy:

- cách dựng, lưu, nạp, kiểm tra, suy diễn và giải thích;
- cách mở rộng;
- cách chạy demo, kiểm thử và đóng gói.

Tài liệu liên quan:

| Nội dung | Tài liệu |
|---|---|
| Mô hình biểu diễn (Bước 3) | [model.md](model.md) |
| Bảng Concepts, Relations, Rules, Nguồn (sinh từ `schema/`) | [concepts.md](concepts.md), [relations.md](relations.md), [rules.md](rules.md), [sources.md](sources.md) |
| Tổng quan KB | [../KNOWLEDGE_BASE_DESCRIPTION.md](../KNOWLEDGE_BASE_DESCRIPTION.md) |
| Hướng dẫn chạy duy nhất (có ưu tiên khi lệch với tài liệu này) | [../../README.md](../../README.md) |

> Hệ thống chỉ mang tính tham khảo trong phạm vi tri thức đã mô hình hóa, không thay thế tư vấn của bác sĩ hoặc chuyên gia dinh dưỡng. Hồ sơ người dùng là dữ liệu giả lập.

## 1. Nguyên tắc tổ chức

- **Tri thức tách khỏi chương trình.** CSTT gồm 4 tệp JSON: `concepts`, `relations`, `rules`, `facts`.
  - Phần khai báo (Concepts, Relations, Rules, nguồn, danh mục) viết tay ở `schema/`.
  - Facts do pipeline sinh từ nguồn dữ liệu và các quyết định đã duyệt ở `curation/`.
  - Bộ máy suy diễn (`src/*.py`) không chứa tên thực phẩm, tác nhân dị ứng, ngưỡng hay công thức nào của miền. Mọi thứ đó được đọc từ JSON.
- **Mỗi luật có hai phần trong cùng một bản ghi** của `rules.json`: phần đặc tả cho người đọc (`if_all`/`if_any`, nguồn) và phần thực thi `exec` cho máy. Thêm luật cùng loại chỉ cần thêm JSON.
- **Quyết định của người duyệt nằm trong `curation/`** (được commit). Hàng đợi duyệt và mọi kết quả trung gian nằm ở `build/`, sinh lại được.
- **Dữ liệu crawl không phát hành.** `data/` và `build/` bị gitignore. KB chỉ lưu dữ kiện (tên món, URL, mã thực phẩm, gram), không lưu văn bản công thức.
- Engine và validator chỉ dùng thư viện chuẩn Python (≥ 3.10). Pipeline cần thêm `pypdf` và `openpyxl` (`requirements-data.txt`), cách cài xem README.

## 2. Cấu trúc thư mục

```text
CS217-FoodNutritionKB/
├── schema/                     KHAI BÁO VIẾT TAY (nguồn chuẩn của mô hình)
│   ├── concepts.json           12 Concepts và Attributes (kiểu, enum, ràng buộc, meta_schema)
│   ├── relations.json          17 Relations REL01–REL17: domain/range, bội số, thuộc tính cạnh, phủ định
│   ├── rules.json              21 luật R01–R20 + R12R (đặc tả + exec), evaluation_plan, modes, comparison_basis
│   ├── sources.json            25 nguồn
│   └── catalogs.json           danh mục: 5 allergen, 3 diet_pattern, 10 food_group, 12 meal_role, 6 meal_template
├── curation/                   QUYẾT ĐỊNH ĐÃ DUYỆT (tracked)
│   ├── alias_overrides_2007.json, ambiguous_single_decisions.csv, proposals/   alias tên → mã BTP 2007
│   │                           (reviewer_aliases: 183 mục, có mass_factor, vd cơm/xôi chín → gạo sống 0,5236)
│   ├── vdd_aliases.csv         818 dòng: tên → mã Viện DD hoặc mã 2007 (đọc utf-8-sig)
│   ├── vdd_dishes.csv          món Viện DD chép từ ảnh: 405 accept, 7 reject (nguồn công thức thứ hai)
│   ├── food_attributes.csv     204 thực phẩm đã duyệt origin, dị nguyên (dùng cho luật chay)
│   ├── usda_sr28_estimate.csv  tên → bản ghi USDA SR28
│   ├── proposals/conversions*.json   hệ số đơn vị → gram có nguồn
│   ├── ingredient_aliases.json, conversions.json   do script sinh, không sửa tay
│   └── users_approved.json     30 hồ sơ đã duyệt
├── data/                       (gitignore) raw/ nguồn P0, bảng BTP 2007 đã trích, pipeline.md (đặc tả gốc)
├── build/                      (gitignore) mọi thứ sinh lại được
│   ├── reference/, review/, estimate/, logs/
│   └── v1/
│       ├── kb/                 KB V1: concepts.json, relations.json, rules.json, facts.json + csv/
│       ├── dishes.json, meals_menus.json, dish_stats.json
│       └── build_report.json   PASS/BLOCKED, quota, validator
├── kb/                         KB CŨ (TH2); chỉ được thay bằng build/v1/kb khi build PASS
├── scripts/                    pipeline; run_pipeline.py là lệnh điều phối
├── src/                        BỘ MÁY SUY DIỄN VÀ CÔNG CỤ
│   ├── kb_loader.py            nạp 4 JSON, đánh chỉ mục, truy vấn quan hệ 3 giá trị
│   ├── rule_dsl.py             ngôn ngữ exec, bộ tính biểu thức an toàn, kiểm tra cấu trúc luật
│   ├── validate_kb.py          kiểm tra tính hợp lệ của CSTT (CLI)
│   ├── engine.py               suy diễn tiến theo evaluation_plan, bối cảnh bữa, xếp hạng
│   ├── meal_templates.py       kiểm tra R16/R17, dùng chung cho engine, validator, generate_meals_menus.py
│   ├── nutrition_needs.py      nhu cầu chất theo người (R19): RDA protein, canxi, AMDR
│   ├── explain.py              cơ chế giải thích bằng tiếng Việt
│   ├── demo_queries.py         CLI truy vấn và kịch bản demo
│   └── package_kb.py           đóng gói ZIP nộp bài kèm bằng chứng chạy thử
├── tests/                      unit test, 24 ca TC01–TC24 (test_cases.md), fixture_kb.py, fixtures/
└── docs/
    ├── KNOWLEDGE_BASE_DESCRIPTION.md   tổng quan KB
    ├── kb/                     concepts/relations/rules/sources.md (gen_docs.py sinh), model.md, kb_organization.md
    └── reports/                lịch sử tiến độ và báo cáo
```

Thứ tự ưu tiên khi đọc mô hình:

1. `schema/*.json` là bản chuẩn.
2. `build/v1/kb/{concepts,relations,rules}.json` là bản sao của schema do `build_kb.py` ghép vào cùng `facts.json`.
3. `docs/kb/{concepts,relations,rules,sources}.md` do `scripts/gen_docs.py` sinh từ schema.

## 3. Định dạng từng tệp

### 3.1. `concepts.json`

```json
{"concepts": [{"id": "nutrient_content", "display_name": "NutrientContent", "description": "...",
  "syntax": "nutrient_content(id)", "notation": "nutrient_content(nc_3025_protcnt)",
  "attributes": [{"name": "value", "type": ["number", "null"], "required": true, "minimum": 0},
                 {"name": "basis_g", "type": "number", "required": true, "const": 100, "unit": "g"},
                 {"name": "status", "type": "string", "required": true, "enum": ["known", "unknown"]}],
  "example_id": "nc_3025_protcnt", "related_rule_ids": ["R05", "R06", "R07", "R08"],
  "_meta": {"source_ids": ["..."]}}]}
```

**Thuộc tính hỗ trợ.**

| Nhóm | Khóa |
|---|---|
| kiểu (`type`) | `string`, `integer`, `number`, `object`, `list`, `null` hoặc danh sách các kiểu |
| ràng buộc chung | `required`, `enum`, `const`, `minimum`, `maximum`, `exclusive_minimum` |
| với `object` | `properties` và `required_fields` (ví dụ `user_profile.profile`) |
| với `list` | `items_enum` (ví dụ `meal_template.meal_times`) |

**`meta_schema` của `dish`.** Khóa này đặc tả `_meta.skipped_seasonings`. Mỗi gia vị bỏ qua có:

- `name`, `dom_pos`;
- `reason`, thuộc một trong `no_amount`, `range_amount`, `missing_conversion`, `not_in_sot02`, `ambiguous_match`, `state_mismatch`, `brand_product`;
- `allergen_ids` + `allergen_status`;
- `diet_compatible` + `diet_status`.

Khóa `component_dishes` ghi món ghép: danh sách `{url, name, grams}` các món con mà dòng thành phần trùng tên
(ví dụ cơm phần = cơm + cá thu kho + canh). Nguyên liệu của món con được cộng vào REL04 theo tỷ lệ gram dòng /
tổng gram món con, nên R01–R06 xét như nguyên liệu thường. Luật này xét trước alias. Bản dựng có 39 món ghép.

Validator kiểm tra mọi thực thể trong `facts.entities` theo đúng các khai báo này.

### 3.2. `relations.json`

Mỗi quan hệ có các khóa sau:

| Khóa | Nội dung |
|---|---|
| `name`, `domain`, `range` | tên và ID concept hai đầu |
| `cardinality` | `objects_per_subject` / `subjects_per_object`, dạng `0..*`, `1..1`, `3..3`, `16..16`... |
| `edge_attributes` | thuộc tính trên cạnh, như `amount_g`, `servings`, `assigned_role`, `is_primary`, `min`/`max`, `preference` |
| `negative_rules` | quy tắc phủ định của quan hệ |

Trường `status_attribute` trong `negative_rules` cho máy biết thuộc tính trạng thái nào dùng để suy phủ định theo danh mục đã đánh giá đầy đủ: `contains_allergen` dùng `food.allergen_status`, `compatible_with_diet` dùng `food.diet_status`.

### 3.3. `facts.json` và `csv/`

| Mục | Nội dung |
|---|---|
| `entities.<concept>` | danh sách thực thể của từng concept; mỗi bản ghi có `id` duy nhất toàn CSTT |
| `edges` | cạnh khẳng định `{id, relation, subject_id, object_id, attributes, _meta.source_ids}` |
| `negative_edges` | phủ định tường minh, cùng cấu trúc; chỉ cho quan hệ có `negative_rules` |
| `sources` | danh mục nguồn (chép từ `schema/sources.json`); mọi `source_ids` trong CSTT phải trỏ tới đây |
| `notes` | ghi chú bản dựng |

Quy ước ID:

| Loại | Dạng ID | Ví dụ |
|---|---|---|
| Food (mã BTP 2007 hoặc mã mới của Viện Dinh dưỡng) | `food_<mã>` | `food_3025` |
| Food từ USDA SR28 | `food_usda_<ndb_no>` | `food_usda_15149` |
| hàm lượng | `nc_<mã>_<tagname thường>` | `nc_3025_ca` |
| Dish | `dish_<slug>` | `dish_canh_khoai_mi_nau_tom` |
| Meal | `meal_<thời điểm>_<nnn>` | `meal_lunch_001` |
| Menu | `menu_<diet>_<nn>` | `menu_ordinary_01` |
| hồ sơ | `user_<nnn>` | `user_001` … `user_030` |
| vai trò món | `role_<code>` | `role_soup` |
| mẫu bữa | `mt01` … `mt06` | |
| cạnh | `fact_<nnnnn>` | `fact_02716` |

**Hàm lượng dinh dưỡng.**

- Hàm lượng là thực thể `nutrient_content`, ghi giá trị trên `basis_g = 100` g phần ăn được.
- Mỗi thực thể nối với food qua `has_nutrient_content` và với chất qua `measures_nutrient`. Mỗi Food có đủ 16 bản ghi, mỗi bản ghi có `source_id` riêng (`source_sot02`, `source_vdd` hoặc `source_usda_sr28`).
- Giá trị chưa biết giữ `status = unknown`, `value = null`, `source_record_id = null`, không bao giờ ghi 0. Số 0 có trong nguồn là `known, 0`.

`build_kb.py` ghi thêm mỗi concept một CSV ở `build/v1/kb/csv/` (`food.csv`, `nutrient_content.csv`, `dish.csv`, `meal.csv`, `menu.csv`, `user_profile.csv`...), cùng `edges.csv`, `negative_edges.csv` và `sources.csv`. Ô `value` của bản ghi `unknown` để trống (pandas đọc ra NaN), ví dụ:

```text
nc_3025_vita_rae,,100,unknown,source_sot02,
nc_3025_vitb12,0.0,100,known,source_sot02,3025:VITB12
```

Thuộc tính object/list (`attributes` của cạnh, `_meta` của Dish) được ghi dạng chuỗi JSON trong CSV.

### 3.4. `rules.json` và ngôn ngữ `exec`

```json
{"id": "R01", "name": "...", "phase": "hard_constraints", "priority": 100, "kind": "hard",
 "if_all": ["allergic_to(u,a)", "contains_allergen(f,a) HOẶC gia vị bỏ qua của dish chứa a"],
 "concept_ids": ["..."], "relation_names": ["..."], "source_ids": ["source_fda", "source_design"],
 "exec": {
   "when_any": [
     {"detail": "food", "target": "?f",
      "when": [{"rel": "allergic_to", "args": ["?u", "?a"]},
               {"rel": "contains_allergen", "args": ["?f", "?a"], "truth": "true"}]},
     {"detail": "skipped_seasoning", "target": "?x",
      "when": [{"rel": "allergic_to", "args": ["?u", "?a"]},
               {"skipped_seasoning": ["?x", "?a"], "list": "allergen_ids", "status_key": "allergen_status", "truth": "true"}]}],
   "then": {"action": "set_status", "value": "rejected", "reason": "allergen_match"}}}
```

Ngoài `rules`, tệp còn có các khóa cấp trên:

| Khóa | Nội dung |
|---|---|
| `evaluation_plan` | thứ tự pha (mục 4.2) |
| `status_order` | `rejected`, `requires_review`, `eligible_in_model` |
| `comparison_basis` | Food `per_100g`, Dish `per_serving`, Meal `per_person`, Menu `per_person_day` |
| `modes` | `default`, `legacy_demo` |
| `derived_terms` | các khái niệm dẫn xuất |
| `conflict_policy` | chính sách khi các luật mâu thuẫn |

Cú pháp `exec`:

- `exec.when` là hội (AND) các điều kiện.
- `exec.when_any` là tuyển (OR) các nhánh. Mỗi nhánh có `when`, `detail` và có thể có `target` riêng.
- Biến bắt đầu bằng `?`; `?u` luôn là người dùng đang xét.

| Điều kiện | Ý nghĩa |
|---|---|
| `{"rel": R, "args": [s, o], "truth": "true\|false\|unknown", "where": {...}}` | quan hệ R với giá trị chân lý 3 giá trị; `where` lọc thuộc tính cạnh |
| `{"each": concept, "var": "?x"}` | duyệt mọi thực thể của concept |
| `{"attr": "?x.a.b", "op": OP, "value": V}` | so sánh thuộc tính; OP ∈ eq, ne, in, not_in, lt, le, gt, ge, missing, present |
| `{"expr": "biểu thức", "op": OP, "value": V}` | biểu thức số học trên thuộc tính (ví dụ BMI ở R13); thiếu dữ liệu thì giá trị là null |
| `{"goal_nutrient": ["?u", "?n"]}` | chất dinh dưỡng mục tiêu của u, lấy từ các luật xếp hạng `goal_metric` |
| `{"nutrient_value": ["?f", "?n"], "truth": "known\|unknown"}` | hàm lượng đã biết hay chưa |
| `{"skipped_seasoning": ["?x", "?v"], "list": "allergen_ids\|diet_compatible", "status_key": "...", "truth": ...}` | gia vị bỏ qua của Dish chứa / không chứa / chưa rõ giá trị `?v` |
| `{"user_value": "energy_target", "op": OP, "value": V}` | giá trị dẫn xuất theo người (R11/R12/R19) |
| `{"status": "?x", "value": S}` | trạng thái đã suy ra; engine lặp tới điểm cố định |

| Hành động (`then.action`) | Pha | Dùng ở |
|---|---|---|
| `set_status`, `set_status_unless_rejected` | hard_constraints, goal_checks | R01, R03, R04, R05, R13, R12R |
| `check_meal_template` | hard_constraints | R16, R17 |
| `propagate_status` | propagation | R02 |
| `aggregate_nutrients`, `energy_requirement`, `energy_target` | aggregation | R06, R11, R12 |
| `set_eligible` | eligibility | R10 |
| `needs_coverage` | reporting | R19 |
| `goal_metric`, `preference_score`, `group_coverage`, `meal_energy_split`, `dish_repetition` | ranking | R07, R08, R14, R09, R15, R18, R20 |

`rule_dsl.check_exec` kiểm tra cấu trúc này như một phần của `validate_kb`. Nó xác nhận:

- quan hệ, concept và hằng là ID có thật;
- biến đích đã được gán;
- hành động đúng pha;
- `then` có đủ tham số bắt buộc.

## 4. Quy trình dựng, nạp và suy diễn

### 4.1. Dựng KB bằng pipeline

Một lệnh điều phối: `python scripts/run_pipeline.py <stage>` (chi tiết, đầu vào cần tải tay: [README](../../README.md)).

| Stage | Script | Đầu ra chính |
|---|---|---|
| `fetch` (P0) | `crawl_sot01.py`, `crawl_vdd.py` | `data/raw/monngonmoingay/`, `data/raw/viendinhduong/` (cần mạng, chậm) |
| `prepare` (P1) | `prepare_data.py` | `build/recipes.jsonl`, `build/sot02_index.json`, `build/source_stats.json` |
| `curate` (P2) | `merge_aliases.py`, `merge_conversions.py` | `curation/ingredient_aliases.json`, `curation/conversions.json`, `build/*_rejects.json` |
| `compute` (P3) | `build_dishes.py`, `estimate_dishes.py`, `export_references.py`, `review_queue.py` | `build/estimate/`, `build/reference/`, `build/review/` |
| `kb` (P4) | `estimate_to_kb.py`, `generate_meals_menus.py --work build/v1`, `build_kb.py --work build/v1` | `build/v1/kb/*.json`, `build/v1/kb/csv/`, `build/v1/build_report.json` |

Cách gọi:

- `all` chạy `prepare → curate → compute → kb`, không gồm `fetch`.
- `--from compute` chạy từ một stage tới `kb`.
- `add <url> [<url>...]` crawl đúng các URL đó, chạy `prepare` và `compute`, rồi in các tên nguyên liệu chưa ghép nguồn, các đơn vị thiếu hệ số và các hàng đợi `build/review/*.csv` cần duyệt.
- Pipeline dừng ở bước lỗi đầu tiên. Log từng script nằm ở `build/logs/<script>.log`.

Ở stage `kb`:

- `generate_meals_menus.py` (seed 217) ghép món theo MT01–MT06 × thời điểm × chế độ ăn. Món hợp chế độ ăn nào do chính engine suy ra (R02, R03, R05); món `requires_review` không được dùng.
- `build_kb.py` ghép `schema/` với facts, chạy validator rồi ghi `build_report.json`:
  - `status = PASS` khi đủ quota và validator không có lỗi;
  - ngược lại `BLOCKED`, kèm `blocked_on` và `quota`.

### 4.2. Nạp và suy diễn

```mermaid
flowchart LR
  A["build/v1/kb/*.json<br/>(hoặc kb/ cũ)"] --> B["kb_loader: nạp + chỉ mục"]
  B --> C{"validate_kb"}
  C -- "có lỗi" --> X["Dừng: KBValidationError, không suy diễn"]
  C -- "hợp lệ" --> D["hard_constraints + propagation<br/>R01 R03 R04 R05 R13 R16 R17 + R02<br/>lặp tới điểm cố định"]
  D --> E["aggregation<br/>R06 R11 R12"]
  E --> G1["goal_checks + propagation<br/>R12R"]
  G1 --> F["eligibility<br/>R10"]
  F --> RP["reporting<br/>R19"]
  RP --> CT["bối cảnh (nếu có)<br/>meal_type, available_ingredients, people_count"]
  CT --> G["ranking khi truy vấn<br/>R07 R08 R14 → R09 → R15 → R18 → R20 → ID"]
  G --> H["explain: luật + Facts + đường lan truyền"]
```

**Thứ tự luật.** Thứ tự pha đọc từ `rules.json#evaluation_plan`. Trong một pha, luật priority cao chạy trước; cùng priority thì theo mã luật.

**Quan hệ 3 giá trị** (`KnowledgeBase.holds`):

| Điều kiện | Kết quả |
|---|---|
| có cạnh khẳng định | `true` |
| có cạnh phủ định | `false` |
| không có cạnh, thuộc tính `status_attribute` của subject là `complete` | `false` |
| còn lại | `unknown` |

Quan hệ không khai báo `negative_rules` (khai báo của người dùng) dùng thế giới đóng. Trạng thái `unknown` của hồ sơ do R05 xử lý.

**Trạng thái.** Thứ tự là `rejected` > `requires_review` > `eligible_in_model`. Mọi lý do đều được giữ; trạng thái cuối là lý do nặng nhất, nên sở thích không bao giờ gỡ được lệnh loại.

**Chế độ.** `Engine(kb, mode="default" | "legacy_demo")`. `legacy_demo` chỉ để hồi quy với bản cũ (R12 trừ 500 kcal có sàn, R14 cấp Dish), dùng trong test. `demo_queries.py` luôn chạy `default`.

**Bối cảnh bữa ăn.**

- Bối cảnh truyền qua `Engine.infer(user_id, context)` hoặc `recommend(...)`. `context` phải có đúng ba trường:
  - `meal_type` thuộc breakfast/lunch/dinner;
  - `available_ingredients` là danh sách ID Food có thật;
  - `people_count` là số nguyên dương.
- Bối cảnh không lưu trong hồ sơ. Kết quả ghi ở `context_checks` (hợp thời điểm hay không, nguyên liệu còn thiếu, số gram cần chuẩn bị theo số người).
- Ứng viên không khớp bối cảnh nằm trong `context_excluded` và không được xếp hạng. Trạng thái an toàn của nó không đổi.

**Xếp hạng.** Chỉ so các ứng viên eligible cùng concept và cùng cơ sở `comparison_basis`, theo priority của các luật pha `ranking`, cuối cùng theo ID tăng dần (R10).

## 5. Cơ chế giải thích

Mỗi kết luận là một `Justification(rule_id, value, reason, detail, premises, via, relation, notes)`:

| Trường | Nội dung |
|---|---|
| `premises` | ID Facts tiền đề (`fact_05127`), thuộc tính (`food_2004.allergen_status=unknown`, `user_029.allergy_status=unknown`), phần tử gia vị bỏ qua, hoặc biểu thức đã tính (`72 * 10000 / null ** 2 = null`) |
| `via` | thành phần con khi kết luận được R02 lan truyền, đủ để dựng đường `dish_rau_muong_xao_mam_ruoc -> meal_dinner_002 -> menu_ordinary_15` |
| `notes` | xung đột được ghi nhận, ví dụ tránh thắng thích (R04) |

Ví dụ thật: `python src/demo_queries.py --kb build/v1/kb check user_030 dish_canh_khoai_mi_nau_tom`

```text
dish_canh_khoai_mi_nau_tom — Canh khoai mì nấu tôm [dish] với user_030: CẦN XEM XÉT
  • R05 (Chặn kết luận khi thiếu dữ liệu cần thiết): thiếu dữ liệu cần thiết — chưa biết hàm lượng chất cần cho mục tiêu
      tiền đề: user_030.nutrition_goal=prefer_calcium cần nutrient_calcium (R08)
      tiền đề: nc_7069_ca: status=unknown, value=null
      lan truyền R02: food_7069 -> dish_canh_khoai_mi_nau_tom
  Luật đã kích hoạt cho dish_canh_khoai_mi_nau_tom: R02, R05
```

Kết quả xếp hạng nêu tiêu chí của từng ứng viên. Ví dụ với `compare user_001 menu_ordinary_01 menu_ordinary_02 menu_ordinary_03`:

```text
R14: Năng lượng (Energy) 1035.0 kcal, lệch 965.0 so với mục tiêu 2000; R09: điểm sở thích +0; R15: phủ 5/6 nhóm, thiếu group_dairy; R20: lặp 0 món
```

`nutrients` ghi rõ chỉ số nào `null` và thiếu ở bản ghi nào. Thêm `--json` để lấy toàn bộ cấu trúc giải thích dạng máy đọc được.

## 6. Kiểm tra tính hợp lệ (`validate_kb.py`)

| Mã lỗi | Ý nghĩa |
|---|---|
| `json_error`, `missing_section` | tệp không đọc được hoặc thiếu mục bắt buộc |
| `duplicate_id`, `duplicate_edge`, `duplicate_nutrient_content`, `duplicate_tagname` | trùng ID / trùng bộ (relation, subject, object) / trùng cặp food–nutrient / trùng tagname |
| `unknown_concept`, `unknown_relation`, `unknown_source`, `unknown_rule`, `unknown_attribute` | tham chiếu tới khai báo không tồn tại |
| `dangling_reference`, `domain_mismatch`, `range_mismatch` | đầu mút cạnh không tồn tại hoặc sai concept |
| `missing_attribute`, `type_mismatch`, `enum_violation`, `const_violation`, `value_out_of_bounds` | thực thể sai đặc tả trong concepts.json |
| `edge_attribute_missing`, `non_positive_amount` | thuộc tính cạnh thiếu hoặc ≤ 0 (`amount_g`, `servings`) |
| `cardinality_violation`, `menu_meal_types` | sai bội số (ví dụ Food không đủ 16 `nutrient_content`); Menu không đủ đúng một bữa sáng/trưa/tối |
| `positive_negative_conflict`, `negative_not_allowed` | vừa khẳng định vừa phủ định; phủ định cho quan hệ không cho phép |
| `nutrient_status_mismatch` | `known` thiếu giá trị/nguồn, hoặc `unknown` nhưng có giá trị (kể cả 0) |
| `primary_role` | Dish không có đúng một cạnh `has_meal_role` với `is_primary = true` |
| `orphan_food` | Food không được món nào dùng (REL04) |
| `skipped_seasoning_invalid` | phần tử `_meta.skipped_seasonings` thiếu trường, `reason` ngoài danh sách, hoặc `allergen_status`/`diet_status` khác complete/unknown (dị nguyên/chế độ không tồn tại báo `dangling_reference`) |
| `template_structure`, `template_time` | Meal sai cấu trúc template hoặc sai thời điểm (cùng định nghĩa với R16/R17 trong `meal_templates.py`) |
| `rule_invalid` | luật sai kind/priority/pha hoặc `exec` sai cấu trúc |
| `atwater_mismatch` (cảnh báo) | năng lượng lệch quá xa 4P + 9L + 4C; cần kiểm chứng số liệu |
| `unexpected_attribute` (cảnh báo) | thuộc tính hoặc thuộc tính cạnh không khai báo |

Engine gọi validator trước khi suy diễn và từ chối chạy nếu còn lỗi (TC10). `--strict` coi cảnh báo là lỗi.

## 7. Mở rộng CSTT

**Thêm món.** Không sửa `facts.json` bằng tay. Cách đúng:

1. Chạy `python scripts/run_pipeline.py add https://monngonmoingay.com/<slug>/`.
2. Duyệt tên nguyên liệu chưa ghép và đơn vị thiếu hệ số. Ghi quyết định vào đúng tệp trong `curation/` theo bảng của README:
   - alias BTP 2007;
   - `vdd_aliases.csv`;
   - `food_attributes.csv` (origin, dị nguyên của thực phẩm mới);
   - `usda_sr28_estimate.csv`;
   - `proposals/conversions_<n>.json` (có `fdc_id` + `portion_id` của SR Legacy hoặc dòng FAO Density).
3. Chạy `python scripts/run_pipeline.py all`.

**Thêm món Viện Dinh dưỡng.** `python scripts/crawl_vdd.py --images` tải ảnh món vào
`data/raw/viendinhduong/images` (gitignore). Thành phần và gram/khẩu phần chép từ ảnh vào `curation/vdd_dishes.csv`.
Ảnh ghi gram phần ăn được nên không nhân tỷ lệ ăn được. Sau đó `python scripts/prepare_data.py --reuse-sot01`
chỉ đọc lại bảng này, không parse lại 2.490 trang SOT01.

Món được nhận khi nó là `main_complete`. Các thuộc tính của món:

- vai trò (`has_meal_role`, đúng một vai trò chính);
- gia vị bỏ qua (`_meta.skipped_seasonings`, kèm bằng chứng dị ứng/chế độ ăn);
- 16 chỉ số của mỗi Food mới.

Các trường này do pipeline điền. Chỉ số không có nguồn để `unknown`/`null`, không tự điền.

**Thêm thực phẩm.** Food chỉ vào KB khi có món dùng tới (validator báo `orphan_food`). Nguồn lấy theo thứ tự:

1. BTP 2007;
2. mã mới của Viện Dinh dưỡng (tên đã duyệt);
3. USDA SR28 cho chỉ số còn thiếu.

Muốn khẳng định dị ứng/chế độ ăn (`contains_allergen`, `compatible_with_diet`, `negative_edges`) và đặt `allergen_status`/`diet_status = complete` thì cần bằng chứng có nguồn. Bảng thành phần không phải bằng chứng như vậy.

**Thêm hồ sơ người dùng.** Thêm vào `curation/users_approved.json`, rồi chạy lại stage `kb`. Muốn sinh lại cả bộ thì dùng `python scripts/generate_users.py prompts` rồi `validate`. Mỗi hồ sơ cần:

- `profile` (age, sex, activity; thêm `height_cm`, `weight_kg` nếu dùng thang PAL hoặc `lose_weight`);
- `weight_goal`, `nutrition_goal`;
- đúng một `follows_diet`.

Các cạnh `allergic_to`, `avoids_food`, `prefers_food`, `prefers_dish` là tùy chọn. Chưa hỏi đủ dị ứng thì để `allergy_status: unknown`; khi đó hệ thống sẽ không kết luận đủ điều kiện (R05).

**Thêm luật mới bằng JSON** (không sửa engine). Ví dụ trong `tests/test_engine.py` (`Extensibility`):

```json
{"id": "R99", "name": "Thử nghiệm: loại thực phẩm nhóm chất béo", "phase": "hard_constraints", "priority": 100,
 "kind": "hard", "concept_ids": ["food", "food_group"], "relation_names": ["belongs_to_group"],
 "source_ids": ["source_design"],
 "exec": {"when": [{"rel": "belongs_to_group", "args": ["?f", "group_fats_oils"]}],
          "then": {"action": "set_status", "target": "?f", "value": "rejected", "reason": "test_group"}}}
```

Luật này được thêm vào fixture, và R02 tự lan truyền `rejected` lên các món dùng thực phẩm đó mà không cần sửa mã. Đổi tham số cũng chỉ cần sửa JSON:

- ngưỡng BMI của R13 (`"value": 25`);
- bảng DGA và hệ số EER của R11;
- mức thâm hụt/sàn của R12 trong `legacy_demo`;
- nhóm cần phủ của R15;
- vai trò bắt buộc/tùy chọn và thời điểm của các mẫu bữa (`catalogs.json#meal_template`: `required_roles`, `optional_roles`, `meal_times`).

Chỉ khi cần **loại hành động mới** (khác các hành động ở mục 3.4) mới phải thêm hàm xử lý trong `engine.py` và khai báo nó trong `rule_dsl.ACTIONS`. Sau khi sửa `schema/*.json`, chạy `python scripts/gen_docs.py` để sinh lại `docs/kb/{concepts,relations,rules,sources}.md`.

## 8. Cách chạy

Từ thư mục gốc của repo (Python ≥ 3.10). `demo_queries.py` và `validate_kb.py` mặc định đọc `kb/` (KB cũ); thêm `--kb build/v1/kb` để dùng KB V1.

```bash
python scripts/run_pipeline.py all                         # dựng lại KB V1 (không cần mạng)
python src/validate_kb.py --kb build/v1/kb                 # kiểm tra CSTT (thêm --json, --strict)
python src/demo_queries.py --kb build/v1/kb demo           # kịch bản minh họa
python src/demo_queries.py --kb build/v1/kb users          # danh sách hồ sơ
python src/demo_queries.py --kb build/v1/kb lookup food_3025
python src/demo_queries.py --kb build/v1/kb profile user_001
python src/demo_queries.py --kb build/v1/kb check user_002 menu_ordinary_15        # --all: mọi lý do gốc
python src/demo_queries.py --kb build/v1/kb nutrients dish_canh_khoai_mi_nau_tom --user user_001
python src/demo_queries.py --kb build/v1/kb recommend user_001 --level menu --top 3
#   --level food|dish|meal|menu, --top N, --available <ID Food...> (bối cảnh)
python src/demo_queries.py --kb build/v1/kb compare user_001 menu_ordinary_01 menu_ordinary_02
python src/demo_queries.py --kb build/v1/kb rules
cd tests && PYTHONIOENCODING=utf-8 PYTHONPATH=../.tmp/pdf_libs python -m unittest discover -s .   # 151 test
python tests/update_case_results.py                        # chạy TC01–TC24, ghi actual_result (--check: không ghi)
python scripts/gen_docs.py                                 # sinh lại docs/kb/{concepts,relations,rules,sources}.md
python src/package_kb.py                                   # chỉ khi build_report.json PASS (xem dưới)
```

Test chạy trên fixture (`tests/fixture_kb.py`, `tests/fixtures/`), không gọi website hay model. `tests/test_build_kb.py` kiểm bản dựng chặt `build/kb` (`python scripts/build_kb.py`) và tự bỏ qua khi bản đó chưa có.

`package_kb.py` tạo `dist/CS217_TH2_Nhom1_KnowledgeBase.zip`. Trước khi nén, nó chạy `validate_kb.py`, toàn bộ test và `demo` trên `kb/`, rồi lưu kết quả vào `bang_chung/`. Theo README, chỉ đóng gói sau khi `build/v1/kb` đã PASS và đã thay vào `kb/`.

Nếu `recommend` có `--meal-type` mà không có `--available`, kho nguyên liệu được coi là rỗng. Khi đó mọi bữa đều bị đưa vào `context_excluded` vì thiếu nguyên liệu.

## 9. Hiện trạng KB V1 và giới hạn (20/12/2026)

Số liệu đọc từ `build/v1/build_report.json`. Bản dựng **PASS** (lần đầu): validator 0 lỗi, 17 cảnh báo
(Atwater, dữ liệu nguồn), 151 unit test OK.

| Concept | Đã có | Đích | Concept | Đã có |
|---|---:|---:|---|---:|
| dish | 492 | Tối thiểu 150 và quota role | food | 343 |
| meal | 240 | 240 | food_group | 10 |
| menu | 60 | 60 | nutrient | 16 |
| user_profile | 30 | 30 | nutrient_content | 5488 |
| | | | allergen | 5 |
| | | | diet_pattern | 3 |
| | | | meal_role | 12 |
| | | | meal_template | 6 |

Đầu vào có 2.490 công thức SOT01 và 405 món Viện Dinh dưỡng (`curation/vdd_dishes.csv`: 412 dòng, 405 accept,
7 reject). Mọi món đã pass đều vào KB: 492 món (240 SOT01, 252 Viện), trong đó 39 món ghép. Quota role là mức
tối thiểu; `build_kb.py` chặn `dish_roles` nếu role nào dưới mức.

| Quan hệ | Số cạnh | Quan hệ | Số cạnh |
|---|---:|---|---:|
| has_nutrient_content | 5488 | has_meal_role | 492 |
| measures_nutrient | 5488 | contains_meal | 180 |
| uses_ingredient | 2204 | instantiates_template | 240 |
| compatible_with_diet (trên Food) | 745 | follows_diet | 30 |
| belongs_to_group | 343 | allows_role | 15 |
| contains_dish | 952 | allergic_to | 14 |
| contains_allergen | 26 | requires_role | 7 |

Chưa có cạnh `avoids_food`, `prefers_food`, `prefers_dish`; số cạnh phủ định bằng 0.

**Dinh dưỡng.** 5.488 bản ghi = 343 Food × 16, gồm 3.795 giá trị dương, 475 giá trị 0 và 1.218 null.
Nguồn bản ghi: SOT02 3.687, Viện 1.200, USDA SR28 601. Trong 343 Food có 34 Food USDA; 203 Food được duyệt
complete về dị ứng/diet, 140 Food còn unknown.

| Vai trò | Có / tối thiểu | ordinary / lacto-ovo / vegan | Vai trò | Có / tối thiểu | ordinary / lacto-ovo / vegan |
|---|---|---|---|---|---|
| staple | 13/10 | 13/13/13 | noodle_dish | 94/14 | 94/0/0 |
| main_dish | 122/35 | 122/10/2 | light_dish | 41/10 | 41/11/7 |
| vegetable_dish | 30/22 | 30/18/17 | porridge | 31/7 | 31/4/4 |
| soup | 37/20 | 37/1/0 | salad | 25/6 | 25/2/0 |
| rice_plate | 31/12 | 31/1/1 | side_dish | 14/5 | 14/7/1 |
| dessert | 36/6 | 36/28/18 | beverage | 18/3 | 18/17/7 |

Tổng: 492 món ordinary, 112 lacto-ovo (gồm cả vegan), 70 vegan.

**Bữa theo mẫu (sáng/trưa/tối), phương án B.**

| Mẫu | Sáng | Trưa | Tối | Tổng |
|---|---:|---:|---:|---:|
| MT01 | 0 | 55 | 55 | 110 |
| MT02 | 7 | 7 | 8 | 22 |
| MT03 | 12 | 8 | 8 | 28 |
| MT04 | 28 | 6 | 0 | 34 |
| MT05 | 8 | 3 | 3 | 14 |
| MT06 | 0 | 16 | 16 | 32 |
| **Tổng** | **55** | **95** | **90** | **240** |

200 bữa ordinary (45/80/75), 24 lacto-ovo (6/9/9), 16 vegan (4/6/6); không có ô quota hết ứng viên.
60 thực đơn gồm 50 ordinary, 6 lacto-ovo và 4 vegan. Quy tắc chay và gia vị được mô tả ở
[mục 7 của tổng quan KB](../KNOWLEDGE_BASE_DESCRIPTION.md#7-rules-21).

Các giới hạn đang còn:

1. Chưa có bún/phở/mì chay, canh chay; món chính chay ít (10 lacto-ovo, 2 vegan) nên bữa chay lặp món chính.
2. Nguyên liệu chưa rõ nguồn gốc không chặn chay; gia vị bỏ qua chỉ chặn khi tên có thành phần động vật.
   Món hợp chay phụ thuộc quy ước này và quyết định duyệt origin/dị nguyên.
3. Hồ sơ còn thiếu cạnh sở thích và cần tránh, bao gồm cạnh thích món chứa dị nguyên của `user_028`.
4. 1.218/5.488 giá trị dinh dưỡng chưa biết. Hệ số cơm tẻ dùng chung cho xôi và cơm gạo lứt; nước dùng tính như
   nước nên món có canh hơi thấp năng lượng; còn thiếu RF/YF.
6. `kb/` vẫn là KB cũ; KB V1 ở `build/v1/kb`, chưa thay vào `kb/` và chưa chạy `package_kb.py` (chờ người duyệt).
