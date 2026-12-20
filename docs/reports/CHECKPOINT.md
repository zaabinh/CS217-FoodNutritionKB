# CHECKPOINT — Rebuild FoodNutritionKB theo `data/pipeline.md`

- Vòng 20/12, Bước 5 — đã chạy `notebooks/audit_vdd_dishes.ipynb` và cập nhật README, tổng quan KB,
  mục 9 tổ chức KB và bảng nguồn sinh từ schema. Snapshot hiện có 252 món (165 SOT01 + 87 Viện),
  240 bữa, 60 thực đơn, 207 Food, 30 hồ sơ; 70 món hợp lacto-ovo, trong đó 47 vegan.
  Bản dựng BLOCKED chỉ ở rice_plate 11/12; validator đã lưu 0 lỗi/13 cảnh báo; không có ô quota bữa hết ứng viên.
  Số liệu hiện tại thay mốc bàn giao 243/67/46. Ghi nhận `meals.target` còn 120 trong thống kê,
  còn quota chi tiết và quota bản dựng là 240. Lần này chỉ chạy notebook, không chạy lại pipeline/test/validator.


Bản thử nghiệm tính theo gram với USDA SR28 đã chạy trên 2.490 công thức. Có 2.315 món tính được ít nhất một dòng và 13 món tính được đủ nguyên liệu bắt buộc. Kết quả ở `build/estimate/`. [Phương pháp, mức độ phủ và cách chạy lại](P3_USDA_ESTIMATE.md)

## Đổi SOT02 sang BTP Việt Nam 2007 — 19/12/2026

- Phase 1 PASSED: đọc PDF trang 1–20 và mẫu giữa/cuối, render kiểm tra; xem
  [SOT02_AUDIT.md](SOT02_AUDIT.md). PDF 567 trang, nhận diện 526 trang thực phẩm.
- Baseline trước thay đổi: 106/106 unittest đạt, commit `a47b068`; giữ nguyên
  `docs/CS217_KNOWLEDGE_BASE.md` và `kb/`.
- Nguồn đúng được sao chép từ `data/pdf/` sang `data/raw/BangTPthucphamVN.pdf`;
  SHA-256 `6c4838ba5623df6d62b2bf4ef1a82968bbfad8a10980247c32b7e60c0c9ca281`.
- Nguồn và kết quả cũ lưu ở `data/archive/smiling_2013/`, có manifest SHA-256.
- Phase 2 PASSED: pypdf 7.4.1 trích 526/526 thực phẩm, `validate_nutrition.py` PASS (0 lỗi, 31 cảnh báo, 9 Atwater);
  32 mẫu đối chiếu ảnh khớp đủ 16 chỉ số (`tests/fixtures/vietnam_fct_visual_checks.json`). Commit `305b441`.
- Refactor `31ae408`: `remap_sot02_aliases.py` gộp vào `merge_aliases.py` (dựng lại alias từ đề xuất -> chuyển tên
  trùng sang 2007 -> nhận đề xuất mã 2007 ở `curation/proposals/vn2007/`; kết quả giống hệt bản remap cũ);
  `render_nutrition_audit.py` -> `validate_nutrition.py --render`; bỏ `compare_sot02.py` (một lần, kết quả ở
  `docs/reports/P3_SOT02_COMPARISON.md`). Test PDF bỏ qua có lý do khi pypdf khác bản ghim.
- **P3 trên SOT02 2007: vẫn BLOCKED, 0/2490 công thức hợp lệ** (2413 loại, 77 review). Dòng chặn: `not_in_sot02` 8399,
  `unclassified` 5120, `missing_conversion` 3246 (1169 thiếu tỷ lệ ăn được), `ambiguous_match` 1643, `missing_amount` 1252,
  `state_mismatch` 765. Nguyên nhân chính: 1300 alias vẫn `not_in_sot02` mang từ bảng 2013 (chỉ chuyển tên trùng
  chính xác), trong khi bảng 2007 có hành tây 4039, gừng tươi 13003, tỏi 4103, ớt 4061–4063, cà rốt 4007, nấm, nước mắm, trứng gà 9001.
  Cận trên (lạc quan, chưa xác minh): giải quyết hết lỗi danh tính -> ≤ 390 công thức; thêm tỷ lệ ăn được từ thải bỏ -> ≤ 651.
  Cận trên chỉ bằng phân loại tên chưa phân loại vẫn là 0.
- Nutrient mapping 2007 (`data/nutrient_mapping.csv`): 12 direct, CHOCDF và VITA_RAE derived, FIBC và DFE
  `definition_unresolved` (0/526). Đối chiếu 156 mã trùng tên với SMILING 2013 (cùng Viện Dinh dưỡng biên soạn):
  FIBC 2013 = Celluloza 2007 ở 155/155, DFE 2013 = Folat 2007 ở 84/87, CHOCDF 2013 = Glucid (không cộng xơ) ở 145/156.
  Bằng chứng để người duyệt quyết định FIBC/DFE; chưa sửa mapping. Lệch CA (14 mã) là số 2013 đã sửa, đã đối chiếu ảnh 4018, 4040.
- Quyết định người duyệt 19/12: FIBC = Celluloza, DFE = Folat (`07efed9`; FIBC 506/526, DFE 210/526); không dùng
  `refuse_percent`; `-` trong PDF giữ null (trang 11: `-` = chưa có số liệu, `0` = không có thành phần).
- **Phân loại lại theo mã 2007**: 10 sub-agent, 2352 tên (1432 alias chưa exact + 921 tên mới trong công thức chỉ vướng
  lỗi danh tính), `curation/proposals/vn2007/`; code duyệt 0 từ chối. `curation/alias_overrides_2007.json` hạ 32 exact
  vào 5 mã tên Việt/Anh mâu thuẫn hoặc các lượt bất đồng (4061 ớt, 4037 hành củ, 4082 mùi tàu, 8048 sò, 3026 đậu phụ chúc).
  Alias: 3005 (exact 1071, ambiguous 629, state_mismatch 304, not_in_sot02 1001).
- **P3 vẫn BLOCKED: 0/2490** (1730 loại, 760 review). `not_in_sot02` giảm 8399 -> 3222; nay chặn chủ yếu là định lượng:
  `missing_conversion` 5016, `missing_amount` 3518 (dầu ăn không lượng 1525 công thức; hành tây/cà rốt/trứng/cà chua cần
  tỷ lệ ăn được hoặc gram/củ-quả), `ambiguous_match` 3459 (ớt sừng 372, hành tím 258, dầu điều 207). 15 công thức chỉ vướng
  định lượng, 61 chỉ vướng danh tính; 8 công thức còn 1 lỗi. Không còn đòn bẩy nào trong quyền tự làm theo spec.

- **Quy đổi đơn vị + dầu ăn (19/12, yêu cầu người duyệt)**: sub-agent đề xuất 96 cặp (mã, đơn vị) từ USDA FDC SR Legacy
  2018-04 (`food_portion.gram_weight`, phần ăn được, 1 đơn vị nguyên, chọn medium) và FAO/INFOODS Density DB v2.0;
  `merge_conversions.py` đối chiếu từng số với CSV/xlsx -> 58 hệ số nhận (54 SR, 4 mật độ: sữa bò, sữa đậu nành, vang trắng,
  dầu thực vật), 38 không có bằng chứng đúng thực phẩm (dưa leo, cà tím, chanh, gừng/tỏi nguyên củ, nước dừa...).
  Dòng dùng hệ số -> hạng B, `_meta.source_ids` món ghi nguồn. Dầu nấu thiếu lượng không còn chặn: ghi vào gia vị bỏ qua.
- **P3 vẫn BLOCKED: 0/2490** (1721 loại, 769 review). `missing_amount` 3518 -> 1715, `missing_conversion` 5016 -> 4488
  (1835 là gram ghi khi mua với alias `edible_as_listed=false`: cà rốt 281, tôm sú 101, hành tây 92; còn lại M/m/chén/cây/miếng/con).
  Thử trong bộ nhớ: coi mọi gram là phần ăn được chỉ cho 3 công thức -> chặn chính là danh tính (2125 công thức vướng
  cả hai loại, 280 chỉ danh tính, 15 chỉ định lượng).
- **Vòng 3 (19/12, người duyệt đồng ý muỗng 15/5 mL × mật độ, chanh xanh USDA cho 5003, khẩu phần "10 quả")**:
  `merge_conversions.py` đọc mọi `proposals/conversions*.json`, chia gram_weight cho amount, suy M/m từ hệ số ml; bộ kiểm
  nhận mọi dòng Density DB trùng tên (trước chỉ giữ dòng cuối). 116 hệ số (thêm 15 mật độ, 5 SR, 38 muỗng). Không có mật
  độ cùng thực phẩm cho tỏi, gừng, mè, mật ong, sữa đặc. 10 sub-agent phân loại 2631 tên chưa phân loại
  (`proposals/vn2007/ingredients_10..19.json`), `merge_aliases.py` từ chối 0; còn 29 dòng unclassified.
  Sửa `recipe_parser.split_items`: dấu phẩy thập phân ("1,5 kg") không còn bị tách thành mục "5 kg" có lượng sai.
- **P3 vẫn BLOCKED: 0/2490** (1882 loại, 608 review). Dòng chặn: ambiguous 3916, missing_conversion 3785, not_in_sot02 3713
  (hành tỏi băm 283, ớt hiểm 229, bột chiên giòn Aji-Quick 315, sả 278), missing_amount 1932, state_mismatch 1248.
  Thử trong bộ nhớ: gia vị thơm (tỏi/hành/sả/ớt/gừng...) thành seasoning -> 17; + nhận 521 tên mơ hồ một ứng viên -> 19;
  + coi mọi gram là phần ăn được -> 100. Quota 150: kể cả ba nới lỏng vẫn không đủ.
  Danh sách duyệt tên mơ hồ một ứng viên: `build/review/ambiguous_single.csv` (521 tên, 2519 dòng, 91 mã).

- Các mục phía dưới là **baseline lịch sử SMILING**, chưa phải kết quả SOT02 mới.

Đọc file này cùng `data/pipeline.md` để tiếp tục khi phiên bị gián đoạn. Cập nhật sau mỗi phase và mỗi batch crawl.

## Phase

| Phase | Nội dung | Trạng thái |
|---|---|---|
| P0 | Audit baseline, loại PDF, cất pipeline PDF cũ, khởi tạo `build/` | PASSED |
| P1 | SOT02: chỉ mục 164 mã, 16 nutrient tagname, kiểm tra Atwater | PASSED |
| P2 | SOT01: sitemap, crawler có cache/resume, parser DOM + JSON-LD, `build/recipes.jsonl` (TC15) | PASSED (2490/2490 URL, 0 lỗi; 2490 trang parse; 5 html_changed, 68 thiếu khẩu phần -> review) |
| P3 | Phân loại thành phần, alias/quy đổi đã duyệt, `build_dishes.py`, `build/review.jsonl` (TC16, TC17, TC23) | BLOCKED (code + test PASSED; dữ liệu: 0/2490 công thức hợp lệ, cận trên cũng là 0 — xem Vấn đề tồn đọng) |
| P4 | Schema + engine + luật + validator: 16 chất, profile, weight_goal, context, EER, nhu cầu, R16–R20, REL13–REL17 (TC01–TC14, TC18, TC19, TC22, TC24) | PASSED (engine/test); demo/package chuyển P7 |
| P5 | Role, template, `generate_meals_menus.py` (TC20) | BLOCKED (code + TC20 PASSED; chạy trên 0 món -> 0 bữa, 0 thực đơn, báo đủ ô quota thiếu) |
| P6 | 30 hồ sơ qua model con, `generate_users.py` (TC21) | PASSED (3 lượt × 10 hồ sơ, đạt kiểm tra code lượt đầu, 0 lần sinh lại; user_028/user_030 hoãn phần cạnh cần Dish/Food) |
| P7 | Lắp `build/kb`, validate, demo, package, tài liệu, FINAL_REPORT.md | PASSED phần khả thi (build/kb hợp lệ, lệnh mục 9.3 chạy trên bản cô lập, tái lập giống từng byte); BLOCKED: thay `kb/` + `package_kb.py` vì quota chưa đạt |

## Baseline (P0)

- Commit gốc: `b8cf145` (main). Validator: 0 lỗi, 0 cảnh báo. `python -m unittest discover -s tests`: 65 test OK (86 nếu tính các test pipeline PDF chưa commit).
- `docs/555_food_and_receipt.pdf`: không còn trong working tree, chưa từng được commit.
- Pipeline PDF/OCR chưa commit (`scripts/*`, 4 file `tests/test_*pipeline*`/`normalize`/`update_recipe_names`, `docs/kb_audit.md`, 2 dòng README) được **chuyển** (không xóa) sang `.tmp/legacy_pdf_pipeline/` vì spec cấm dùng PDF và yêu cầu dựng từ `build/kb/` rỗng.

## Quyết định

- `data/` bị gitignore (thay đổi chưa commit của người dùng, giữ nguyên). SOT02 đọc tại `data/csv/nutrition_raw.csv`; spec ghi `data/nutrition_raw.csv` — script nhận cả hai, ưu tiên file tồn tại.
- `build/` gitignore: HTML cache, recipes.jsonl chứa dòng nguyên liệu gốc (điều khoản website cấm sao chép). Dữ liệu duyệt tay/model con được commit trong `curation/`.
- **SOT02 khác số liệu trong spec**: CSV và workbook (sha256 workbook `1769e12f…`, CSV `a12d23e5…`) khớp nhau: CA 163/164 (thiếu 8059), ZN 162/164 (thiếu 4034, 8059), VITD 11/164, cà chua 4005 có ZN=0,74. Spec ghi CA 160/164, VITD 7/164 và "kẽm cà chua thiếu". Dùng số liệu thực tế, không sửa nguồn; ví dụ 6.1 vì vậy có kẽm known (1,17 mg/suất). Ca null kiểm bằng mã thật thiếu (8059, 4034).
- Atwater: 164/164 dòng lệch ≤ 0,5 kcal -> ENERGY dùng như kcal.
- Phần ăn được: SMILING không có cột tỷ lệ ăn được. Lượng gram trong công thức chỉ nhận là "phần ăn được" khi alias đã duyệt ghi `edible_as_listed=true` (thịt nạc, phi lê, đậu phụ, gạo, bún...); có xương/vỏ/nguyên con -> `missing_conversion` -> review.
- Quy đổi M/m, mL, quả/trái/củ: chưa có hệ số có nguồn đúng thực phẩm -> `missing_conversion` (không dùng 1 mL = 1 g). Thực tế chỉ có hạng A.
- Schema mới đặt ở `schema/` (concepts, relations, rules, sources, catalogs); build ghép với facts sinh ra thành `build/kb/`. `kb/` cũ giữ nguyên tới khi thay thế.
- Nhóm thực phẩm: thêm `group_sugars_snacks` cho Added sugars/snacks của SOT02 (không tính độ phủ R15).
- Kiểm thử engine dùng fixture `tests/fixture_kb.py`: Food lấy nguyên số SOT02 (`tests/fixtures/sot02_subset.json`), món/bữa/hồ sơ tự viết (`source_synthetic`); không nhập vào KB giao. Kỳ vọng số tính tay từ SOT02, không lấy từ engine.
- Mục tiêu giảm/tăng cân: mặc định không có mục tiêu kcal đã duyệt -> `energy_target=null` + R12R `requires_review`; `legacy_demo` = max(nhu cầu − 500, sàn theo giới); `approved_targets` truyền vào Engine (TC12/TC13 dùng giá trị fixture).
- Diet/dị ứng của Food: `*_status=complete` và thiếu cạnh = false (không sinh cạnh phủ định); mã hỗn hợp (bánh, ruốc, xúc xích...) -> unknown.
- Phân loại thành phần: 8 sub-agent (claude-opus-5-5) đề xuất theo `curation/CLASSIFY_INGREDIENTS.md`; `scripts/merge_aliases.py` kiểm tra enum/mã/dị ứng và hạ `exact` có độ tin cậy < 0,8 hoặc thương hiệu; `curation/alias_overrides.json` ghi 2 quyết định duyệt có lý do ("đường" -> 12014, "hành lá" -> 4038).
- Vai trò: hành/tỏi/gừng/sả/ớt dùng nấu, dầu chiên-xào, nước còn trong món là `required` (mục 4.1 cấm suy vai trò từ việc thiếu mã); rau nêm, đồ ăn kèm, nước chấm là `seasoning`. Đường: `sugar_context` -> required khi thắng nước màu/caramel hoặc món ngọt, ngược lại seasoning.
- Quy đổi: không có hệ số M/m/mL/quả có nguồn đúng thực phẩm (FAO [2–3] không cho hệ số dụng cụ cụ thể; không thêm nguồn thứ ba) -> `curation/conversions.json` không tồn tại, chỉ có hạng A. Logic hạng B kiểm bằng hệ số giả lập trong TC17.
- TC23: 5 g đường 12014 = 19,86 kcal (SOT02 thật 397,2 kcal/100 g); spec ghi 19,85.
- SOT02 có tên Việt/Anh lệch nhau: 8019 "Cá ngừ"/"Flying fish", 4082 "Rau mùi tàu"/"Parsley, curley", 4018 "Cần tây"/"Celery, Chinese", 4044 "Hoa lý"/"Daylily" -> model để ambiguous; không sửa nguồn.
- Bối cảnh ăn không đổi trạng thái an toàn; lưu ở `InferenceResult.context_checks`, `rank()` trả `context_excluded` riêng.

## File đã thay đổi

- P0: `.gitignore` (+`build/`), `CHECKPOINT.md`; chuyển pipeline PDF chưa commit sang `.tmp/legacy_pdf_pipeline/`.
- P3/P5/P6: `scripts/build_dishes.py`, `scripts/merge_aliases.py`, `scripts/generate_meals_menus.py`, `scripts/generate_users.py`, `scripts/kb_facts.py` (`assemble`, `dish_id`), `curation/` (hướng dẫn, 8 file đề xuất, alias đã duyệt 2053 tên, override), `tests/fixture_recipes.py`, TC15–TC17, TC20, TC21, TC23 trong `tests/test_cases.md`.
- P4: `schema/*` (mới, thay `kb/*.json` schema), `src/engine.py`, `src/rule_dsl.py`, `src/validate_kb.py`, `src/nutrition_needs.py`, `src/meal_templates.py`, `scripts/kb_facts.py`, `tests/fixture_kb.py`, `tests/fixtures/sot02_subset.json`, `tests/case_runner.py`, `tests/test_cases.md`, `tests/test_engine.py`, `tests/test_validate.py`.
- P1/P2: `scripts/sot02.py`, `scripts/crawl_sot01.py`, `scripts/recipe_parser.py`, `scripts/prepare_data.py`, `tests/test_sources.py`, `tests/fixtures/recipe_min.html`.

## Kết quả test thực tế

| Thời điểm | Lệnh | Kết quả |
|---|---|---|
| P0 baseline | `python -m unittest discover -s tests` | 65 OK |
| P1/P2 | `python -m unittest tests.test_sources` | 18 OK (gồm TC15 parser, SOT02 thật 164 mã) |
| P4 | `python -m unittest discover -s tests` | 94 OK (test_cases_md 19, test_engine 26, test_validate 31, test_sources 18) |
| P4 | `python tests/update_case_results.py` | 18/18 PASS (TC01–TC14, TC18, TC19, TC22, TC24) |
| P3/P5/P6 | `python -m unittest discover -s tests` | 100 OK |
| P3/P5/P6 | `python tests/update_case_results.py` | 24/24 PASS (TC01–TC24) |
| P7 | `python -m unittest discover -s tests -p "test_*.py"` | 105 OK (gồm test_build_kb trên build/kb) |
| P7 (sau sửa `rank()` rỗng) | `python -m unittest discover -s tests -p "test_*.py"` | 106 OK |
| P7 | `python tests/update_case_results.py` | 24/24 PASS; expected không đổi (diff rỗng) |
| P7 bản cô lập (`kb/` = build/kb) | 6 lệnh mục 9.3 | validate 0 lỗi; unittest 106 OK, 1 skip (bản sao không có `data/` CSV); 24/24 PASS; `users` 30 dòng; `demo` exit 0 |
| P7 | dựng lại cùng snapshot (build_dishes -> meals_menus -> users validate -> build_kb) | sha256 build/kb, dishes, meals_menus, users_approved giống hệt |

## Thống kê dữ liệu so với mục tiêu

| Hạng mục | Hiện tại (build) | Mục tiêu |
|---|---:|---:|
| Food | 0 (chỉ mã được món hợp lệ dùng) | theo món hợp lệ |
| Nutrient | 16 | 16 |
| Dish | 0 hợp lệ / 2490 công thức (2381 loại, 109 review) | 150 |
| Meal | 0 | 120 |
| Menu | 0 | 30 |
| UserProfile | 30 (27 tổ hợp + 3 biên) | 30 |

## Crawl

<!-- crawl-status -->
2026-12-18T19:18:55+00:00: 2490 trang OK / 2490 đã xét / 2490 URL sitemap; lỗi 0; trạng thái done
<!-- /crawl-status -->

## Vấn đề tồn đọng

- **BLOCKER dữ liệu P3 (2490/2490 URL)**: 0 công thức hợp lệ (2381 loại, 109 review). Dòng chặn: `not_in_sot02` 7822, `unclassified` 5120, `missing_amount` 2631, `missing_conversion` 2483, `ambiguous_match` 1643, `state_mismatch` 765, `unknown_servings` 68, `html_changed` 5, `no_required` 2. Nguyên liệu chặn nhiều nhất: dầu ăn 1538 (chủ yếu không ghi lượng), cà rốt 474, tỏi băm 469, hành tây 467, ớt sừng 374. **Cận trên = 0**: không công thức nào chỉ bị chặn bởi tên chưa phân loại (batch 8 đã phân loại đúng 32 tên của 8 công thức như vậy, cả 8 vẫn còn lỗi khác), nên phân loại nốt 5120 dòng không thể mở khóa món nào theo quy tắc hiện tại. Phân bố số lỗi chặn/công thức: 1 lỗi 7, 2 lỗi 20, 3 lỗi 28, 4 lỗi 131. Cách gỡ cần người quyết (ngoài quyền tự làm theo spec): bổ sung mã SOT02 hoặc nguồn tỷ lệ ăn được/hệ số dụng cụ có trích dẫn; hoặc người duyệt chấp nhận quy tắc lượng dầu chiên/xào.
- P5 phụ thuộc P3: 0 món -> 0 bữa/thực đơn. Không trộn dữ liệu cũ, không thêm nguồn thứ ba.
- P6: catalog chỉ có 5 Allergen (Food/Dish rỗng) nên không có cạnh sở thích/tránh; user_028 (thích món chứa dị nguyên) và user_030 (so ứng viên thiếu CA) ghi `deferred_edge_cases`, logic kiểm trên fixture (TC02/TC03, TC06/TC09). R12R/R13 duyệt theo từng Food nên chưa kích hoạt trên dữ liệu thật; kiểm bằng TC12/TC13. Khi có món, chạy lại `generate_users.py prompts` và sinh lại hồ sơ.
- `kb/` cũ không được thay, `package_kb.py` không chạy (spec: chỉ khi bản dựng PASS). CLI mặc định vẫn đọc `kb/`; dùng `--kb build/kb`.

- **Vòng 4 (19/12, quyết định người duyệt)**: 4061 cho ớt sừng/ớt băm và ớt hiểm/ớt xiêm tươi (không ớt chuông), 4037 cho
  hành tím, 6002 cho dầu điều (`alias_overrides_2007.json` `accept_single_candidate`); gram ghi khi mua với
  `edible_as_listed=false` nhân `edible_portion_ratio` SOT02 một lần (`build_dishes.edible_grams`; ước tính SR28 dùng
  FOOD_DES Refuse khi chỉ ghép USDA). **P3 chính thức: 9/2490 món đạt** (36 mã), BLOCKED theo quota 150.
  Ước tính theo gram: 2316 món, 2531 dòng dùng tỷ lệ ăn được (`docs/reports/P3_USDA_ESTIMATE.md`).

- **Vòng 5 (19/12, người duyệt)**: chọn món theo `estimate_dishes.main_complete`: đủ nguyên liệu chính, cho qua dòng thiếu
  lượng thuộc 4 nhóm (danh sách ghép, sản phẩm liên kết, danh sách "Gia vị", ăn kèm/rau nêm/dụng cụ) -> **89 món**.
  Chặn còn lại trên dòng chính: đơn vị không hệ số 4071 (ớt sừng/ớt hiểm theo trái, nước dừa, sả cây), chưa ghép thực phẩm
  2385 (giò sống 150), dòng có chữ số nhưng không đọc được lượng 895, lượng chung 527 (hành tỏi băm 283).
- **Vòng 6 (19/12, người duyệt)**: bỏ dấu câu cuối dòng khi tách; 37 alias chốt từng tên (`reviewer_aliases`) và 77 accept
  từ `curation/ambiguous_single_decisions.csv` (79 dòng đã duyệt / 521) -> **128 món** đủ nguyên liệu chính, P3 chặt 13.
  Chặn còn lại trên dòng chính: đơn vị không hệ số 4079 (4061|trái 438, sả cây 157, 4061|m 128, 4037|củ 114, dừa chén 94),
  chưa ghép 1843 (nước dùng, nấm đùi gà, chả lụa chay), có chữ số không đọc được 835, lượng chung 527. 398 món chỉ thiếu 1 dòng.
- **Vòng 7 (19/12, người duyệt)**: hệ số theo tên (`key_regex`, khóa `<mã>|<đơn vị>|<regex>`): ớt sừng 45 g/trái
  (SR Legacy FDC 170106, portion 86058); ớt hiểm và sả cây không có khẩu phần USDA phù hợp, vẫn chặn -> **148 món**, P3 chặt 15.
  Crawl API công khai viendinhduong.vn vào `data/raw/viendinhduong/` (853 thực phẩm, 327 mã không có trong bảng 2007; 1092 món
  chỉ có dinh dưỡng theo khẩu phần, không có nguyên liệu). Giá trị trên mã trùng khác bảng 2007 (năng lượng lệch 294/526):
  là phiên bản khác, không thay bảng 2007.
- **Vòng 8 (19/12, người duyệt)**: thứ tự nguồn SOT02 2007 -> mã mới của Viện -> USDA (chỉ đường ước lượng; P3 chặt giữ
  SOT02). Sub-agent ghép 95/1053 tên chặn với mã mới (`build/review/vdd_candidates.csv`); người duyệt nhận nước đá, loại 4 dòng
  sai trạng thái (nui luộc, mì Quảng, hành khô, xốt cà chua). Còn 82 dòng chờ duyệt (ước tính tối đa +16 món nếu nhận hết).
- **Vòng 9 (20/12, người duyệt)**: nhận cả 95 dòng `vdd_candidates` -> 164 món `main_complete`. Dựng **KB V1** từ cách tính
  ước lượng: `estimate_to_kb.py` -> `generate_meals_menus.py --work build/v1` -> `build_kb.py --work build/v1` (JSON + CSV ở
  `build/v1/kb/`). 157 món hợp lệ (6 thiếu số suất), chọn theo quota vai trò 87 món, 47 bữa, 20 thực đơn (đều ordinary),
  127 thực phẩm (SOT02 + CSDL Viện + USDA), validator 0 lỗi / 7 cảnh báo Atwater. BLOCKED: SOT01 không có công thức cơm
  trắng (staple = 0 nên không có bữa mt01), món sợi 0 (chặn bởi hành tỏi băm dùng chung lượng), tráng miệng 0, đồ uống 0.
- **Vòng 10 (20/12)**: chốt pipeline: một lệnh `scripts/run_pipeline.py` (stage fetch/prepare/curate/compute/kb/all,
  `--from`, `add <url>`); nguồn thô P0 gom về `data/raw/` (monngonmoingay/, viendinhduong/, usda_sr_legacy/, fao_density/,
  sr28asc.zip); script mới `review_queue.py` (hàng đợi `build/review/`), `export_references.py` (`build/reference/`),
  `crawl_vdd.py`; README là hướng dẫn chạy duy nhất, tài liệu chuyển vào `docs/kb/` và `docs/reports/`; dọn file nháp cũ.
- **Vòng 11 (20/12, người duyệt)**: KB V1 **PASS** lần đầu.
  - Nguồn công thức thứ hai: món Viện DD, thành phần và gram/khẩu phần chép từ ảnh (`crawl_vdd.py --images`) vào
    `curation/vdd_dishes.csv` (405 accept, 7 reject). Ảnh ghi gram phần ăn được nên không nhân tỷ lệ ăn được; năng lượng
    tính lại so với ảnh có trung vị ~1,00. `prepare_data.py --reuse-sot01` chỉ đọc lại bảng này.
  - Alias: `vdd_aliases.csv` 818 dòng (mã Viện hoặc mã 2007), `reviewer_aliases` 183 mục, gồm `mass_factor` cơm/xôi chín ->
    gạo sống 0,5236 (180,1/344 kcal, bảng Viện), nước dùng/nước canh = nước, gia vị. Thành phần đã nấu ghép về thực phẩm
    chính (cá nục kho -> cá nục). Không duyệt hủ tiếu, bánh canh, ghép gần đúng (tin cậy < 0,8), tên không có mã.
  - Thuộc tính thực phẩm: `food_attributes.csv` 204 thực phẩm (origin, dị nguyên). Luật chay: không thịt, trứng, sữa, gà,
    cá, hải sản; nguyên liệu chưa rõ nguồn gốc không chặn; gia vị bỏ qua chỉ chặn khi tên có thành phần động vật.
  - Quota phương án B: 240 bữa (55/95/90), 60 thực đơn (50/6/4); quota role là mức tối thiểu, mọi món đã pass vào KB.
  - Món ghép: dòng trùng tên một món đã tính đủ thì lấy nguyên liệu món con theo tỷ lệ gram, ưu tiên trước alias;
    ghi ở `dish._meta.component_dishes`. 39 món ghép.
  - Kết quả: 492 món (240 SOT01, 252 Viện), 343 thực phẩm, 5.488 bản ghi hàm lượng (1.218 null), 240 bữa, 60 thực đơn,
    30 hồ sơ. Món hợp chay trứng sữa 112, thuần chay 70. Validator 0 lỗi / 17 cảnh báo, 151 unit test OK.
    `kb/` chưa thay, `package_kb.py` chưa chạy (chờ người duyệt).

## Commit và bước tiếp theo

- Commit (local, không push): `5e43c41` P0–P2, `a24d17e` P4, `8a22043` P3/P5/P6 code, `2ad8c86` P7 build_kb/CLI, `1854b27` docs, `5549ef6` README, `c1c56f6` alias batch 8, `b0a95bf` sửa `rank()` rỗng, `7796453` 30 hồ sơ; commit cuối: xem `git log -1`.
- Tiếp theo: chỉ khi có quyết định gỡ blocker P3 (thêm mã/nguồn quy đổi được duyệt) -> `merge_aliases.py` -> `build_dishes.py` -> `generate_meals_menus.py` -> `generate_users.py prompts` + sinh lại -> `build_kb.py`; PASS thì thay `kb/` và chạy `package_kb.py`.
