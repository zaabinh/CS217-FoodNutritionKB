# CHECKPOINT — Rebuild FoodNutritionKB theo `data/pipeline.md`

Đọc file này cùng `data/pipeline.md` để tiếp tục khi phiên bị gián đoạn. Cập nhật sau mỗi phase và mỗi batch crawl.

## Phase

| Phase | Nội dung | Trạng thái |
|---|---|---|
| P0 | Audit baseline, loại PDF, cất pipeline PDF cũ, khởi tạo `build/` | PASSED |
| P1 | SOT02: chỉ mục 164 mã, 16 nutrient tagname, kiểm tra Atwater | PASSED |
| P2 | SOT01: sitemap, crawler có cache/resume, parser DOM + JSON-LD, `build/recipes.jsonl` (TC15) | IN_PROGRESS (parser PASSED, crawl nền) |
| P3 | Phân loại thành phần, alias/quy đổi đã duyệt, `build_dishes.py`, `build/review.jsonl` (TC16, TC17, TC23) | TODO |
| P4 | Schema + engine + luật + validator: 16 chất, profile, weight_goal, context, EER, nhu cầu, R16–R20, REL13–REL17 (TC01–TC14, TC18, TC19, TC22, TC24) | PASSED (engine/test); demo/package chuyển P7 |
| P5 | Role, template, `generate_meals_menus.py` (TC20) | TODO |
| P6 | 30 hồ sơ qua model con, `generate_users.py` (TC21) | TODO |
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
- Bối cảnh ăn không đổi trạng thái an toàn; lưu ở `InferenceResult.context_checks`, `rank()` trả `context_excluded` riêng.

## File đã thay đổi

- P0: `.gitignore` (+`build/`), `CHECKPOINT.md`; chuyển pipeline PDF chưa commit sang `.tmp/legacy_pdf_pipeline/`.
- P4: `schema/*` (mới, thay `kb/*.json` schema), `src/engine.py`, `src/rule_dsl.py`, `src/validate_kb.py`, `src/nutrition_needs.py`, `src/meal_templates.py`, `scripts/kb_facts.py`, `tests/fixture_kb.py`, `tests/fixtures/sot02_subset.json`, `tests/case_runner.py`, `tests/test_cases.md`, `tests/test_engine.py`, `tests/test_validate.py`.
- P1/P2: `scripts/sot02.py`, `scripts/crawl_sot01.py`, `scripts/recipe_parser.py`, `scripts/prepare_data.py`, `tests/test_sources.py`, `tests/fixtures/recipe_min.html`.

## Kết quả test thực tế

| Thời điểm | Lệnh | Kết quả |
|---|---|---|
| P0 baseline | `python -m unittest discover -s tests` | 65 OK |
| P1/P2 | `python -m unittest tests.test_sources` | 18 OK (gồm TC15 parser, SOT02 thật 164 mã) |
| P4 | `python -m unittest discover -s tests` | 94 OK (test_cases_md 19, test_engine 26, test_validate 31, test_sources 18) |
| P4 | `python tests/update_case_results.py` | 18/18 PASS (TC01–TC14, TC18, TC19, TC22, TC24) |

## Thống kê dữ liệu so với mục tiêu

| Hạng mục | Hiện tại (build) | Mục tiêu |
|---|---:|---:|
| Food | 0 | theo món hợp lệ |
| Nutrient | 16 (chỉ mục SOT02) | 16 |
| Dish | 0 | 150 |
| Meal | 0 | 120 |
| Menu | 0 | 30 |
| UserProfile | 0 | 30 |

## Crawl

<!-- crawl-status -->
2026-12-18T18:15:12+00:00: 580 trang OK / 580 đã xét / 2490 URL sitemap; lỗi 0; trạng thái running
<!-- /crawl-status -->

## Vấn đề tồn đọng

- `src/demo_queries.py`, `src/explain.py`, `src/package_kb.py`, `src/kb_loader.py` (KB_DIR=`kb/`) còn theo KB cũ; cập nhật ở P7 khi có `build/kb`.
- SOT02 chỉ có 164 mã, không có muối, nước mắm, hành tím, hành tây, nấm, gừng, sả, ớt, nước. Dự kiến nhiều công thức bị loại vì nguyên liệu bắt buộc ngoài SOT02.

## Commit và bước tiếp theo

- Commit: `5e43c41` (P0–P2); P4: xem `git log`
- Tiếp theo: P3 (phân loại nguyên liệu bằng sub-agent, `build_dishes.py`, TC16/17/23) trên trang đã cache; crawl nền tiếp tục (resume: `python scripts/crawl_sot01.py`).
