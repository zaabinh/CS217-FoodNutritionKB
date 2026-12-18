# CHECKPOINT — Rebuild FoodNutritionKB theo `data/pipeline.md`

Đọc file này cùng `data/pipeline.md` để tiếp tục khi phiên bị gián đoạn. Cập nhật sau mỗi phase và mỗi batch crawl.

## Phase

| Phase | Nội dung | Trạng thái |
|---|---|---|
| P0 | Audit baseline, loại PDF, cất pipeline PDF cũ, khởi tạo `build/` | PASSED |
| P1 | SOT02: chỉ mục 164 mã, 16 nutrient tagname, kiểm tra Atwater | PASSED |
| P2 | SOT01: sitemap, crawler có cache/resume, parser DOM + JSON-LD, `build/recipes.jsonl` (TC15) | IN_PROGRESS (parser PASSED, crawl nền) |
| P3 | Phân loại thành phần, alias/quy đổi đã duyệt, `build_dishes.py`, `build/review.jsonl` (TC16, TC17, TC23) | BLOCKED (code + test PASSED; dữ liệu: 0/633 công thức hợp lệ, xem Vấn đề tồn đọng) |
| P4 | Schema + engine + luật + validator: 16 chất, profile, weight_goal, context, EER, nhu cầu, R16–R20, REL13–REL17 (TC01–TC14, TC18, TC19, TC22, TC24) | PASSED (engine/test); demo/package chuyển P7 |
| P5 | Role, template, `generate_meals_menus.py` (TC20) | IN_PROGRESS (code + TC20 PASSED; chưa có món để sinh bữa) |
| P6 | 30 hồ sơ qua model con, `generate_users.py` (TC21) | IN_PROGRESS (code + TC21 PASSED; chưa gọi model: user_generation_pending) |
| P7 | Lắp `build/kb`, validate, demo, package, tài liệu, FINAL_REPORT.md | TODO |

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

## Thống kê dữ liệu so với mục tiêu

| Hạng mục | Hiện tại (build) | Mục tiêu |
|---|---:|---:|
| Food | 0 | theo món hợp lệ |
| Nutrient | 16 (chỉ mục SOT02) | 16 |
| Dish | 0 hợp lệ / 633 công thức đã xét (615 loại, 18 review) | 150 |
| Meal | 0 | 120 |
| Menu | 0 | 30 |
| UserProfile | 0 | 30 |

## Crawl

<!-- crawl-status -->
2026-12-18T18:36:53+00:00: 1230 trang OK / 1230 đã xét / 2490 URL sitemap; lỗi 0; trạng thái running
<!-- /crawl-status -->

## Vấn đề tồn đọng

- **BLOCKER dữ liệu P3 (633/2490 URL đã parse)**: 0 công thức hợp lệ. Mỗi công thức có trung vị ≥ 6 nguyên liệu bắt buộc bị chặn: `not_in_sot02` 2403 dòng (hành tây, hành tím, gừng, sả, ớt, bột năng, bột mì, cá ngoài bảng...), `missing_amount` 716 (dầu ăn chỉ ghi trong "Gia vị" không lượng: 406 công thức), `missing_conversion` 695 (muỗng/quả/củ; trứng, cà rốt, khoai còn vỏ không có tỷ lệ ăn được), `ambiguous_match` 618, `state_mismatch` 253. Chỉ 4 công thức có 1 lỗi chặn. Nguyên nhân là phạm vi SOT02 (164 mã) và quy tắc định lượng nghiêm ngặt của spec, không phải lỗi parser. Cách gỡ (ngoài phạm vi được phép tự làm): bổ sung mã SOT02/nguồn tỷ lệ ăn được và hệ số dụng cụ có nguồn, hoặc người duyệt nới quy tắc vai trò. Tiếp tục: xử lý đủ 2490 URL khi crawl xong (phân loại tên mới), báo BLOCKED kèm số liệu nếu vẫn thiếu.
- `src/demo_queries.py`, `src/explain.py`, `src/package_kb.py`, `src/kb_loader.py` (KB_DIR=`kb/`) còn theo KB cũ; cập nhật ở P7 khi có `build/kb`.
- SOT02 chỉ có 164 mã, không có muối, nước mắm, hành tím, hành tây, nấm, gừng, sả, ớt, nước. Dự kiến nhiều công thức bị loại vì nguyên liệu bắt buộc ngoài SOT02.

## Commit và bước tiếp theo

- Commit: `5e43c41` (P0–P2); P4: xem `git log`
- Tiếp theo: crawl nền xong -> `prepare_data.py` -> `build_dishes.py --export-unclassified` -> sub-agent phân loại tên mới -> `merge_aliases.py` -> `build_dishes.py`; song song P7 (loader/demo/package theo schema mới, `build_kb.py`, tài liệu).
