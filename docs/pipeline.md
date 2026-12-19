# Pipeline dựng lại CSTT (SOT01 + SOT02)

Đặc tả gốc: `data/pipeline.md` (không commit vì `data/` bị gitignore). Tài liệu này mô tả cách repo hiện thực đặc tả, các quyết định đã chốt và cách chạy lại. Tiến độ từng phase và số liệu thực tế: [CHECKPOINT.md](../CHECKPOINT.md), [FINAL_REPORT.md](../FINAL_REPORT.md).

## Nguồn

| Loại dữ liệu | Nguồn | Công dụng |
|---|---|---|
| Household Measures | [USDA Food Portions, SR Legacy 2018-04](https://fdc.nal.usda.gov/download-datasets/) | Đổi muỗng canh, muỗng cà phê, cốc đong, tép tỏi và củ sang gram theo thực phẩm và kích cỡ trong bản ước tính. |

- **SOT02**: Bảng thành phần thực phẩm Việt Nam 2007 (Viện Dinh dưỡng; 526 thực phẩm, 14 nhóm), trích từ `data/raw/BangTPthucphamVN.pdf` bằng pypdf (không OCR) thành `data/nutrition_raw.csv`. Dùng 16 chỉ số theo tagname: ENERC, PROTCNT, FAT, CHOCDF, FIBC, CA, FE, ZN, VITA_RAE, THIA, RIBF, NIA, VITB6A, DFE, VITB12, VITC; công thức từng chỉ số trong `data/nutrient_mapping.csv` (FIBC, DFE đang `definition_unresolved` -> null). Ô `-` giữ `null`, không lấp 0. Kiểm tra và quy ước PDF: [SOT02_AUDIT.md](SOT02_AUDIT.md). SMILING 2013 (164 mã) chỉ còn là bản lưu trữ `data/archive/smiling_2013/` (để chuyển alias theo tên) và fixture hồi quy `tests/fixtures/archive/`.
- **SOT01**: monngonmoingay.com, URL lấy từ sitemap `monan` (2.490 URL). Crawler lịch sự: 1 luồng, nghỉ ≥ 2 giây, timeout 15 giây, thử lại 2 lần, tôn trọng `Retry-After`, dừng khi gặp 403 hoặc 3 lần 429. Điều khoản website cấm sao chép nội dung nên HTML cache và `build/recipes.jsonl` chỉ nằm trong `build/` (gitignore); KB chỉ lưu dữ kiện (tên món, URL, mã SOT02, gram), không lưu quy trình hay văn bản công thức.
- Nguồn chuyên môn (DGA 2020–2025, Health Canada EER/RDA/AMDR, WHO BMI, FDA, NHLBI, FAO/INFOODS): xem [sources.md](sources.md).

## Các bước và lệnh

```bash
pip install -r requirements-data.txt          # pypdf (ghim phiên bản) chỉ cho bước trích PDF
python scripts/extract_vietnam_fct.py         # PDF -> data/raw/BangTPthucphamVN.json (chữ, font, tọa độ, ô bảng)
python scripts/normalize_vietnam_fct.py       # -> data/nutrition_raw.csv, nutrient_mapping.csv, nutrition_extra.csv
python scripts/validate_nutrition.py          # -> build/nutrition_validation.json; --render thêm ảnh đối chiếu (PyMuPDF)
python scripts/crawl_sot01.py                 # cache + resume; --limit N để chạy thử
python scripts/prepare_data.py                # build/sot02_index.json (chỉ khi validation PASS), recipes.jsonl, source_stats.json
python scripts/build_dishes.py --export-unclassified build/unclassified.json
#   -> sub-agent phân loại theo curation/CLASSIFY_INGREDIENTS.md với mã 2007, ghi curation/proposals/vn2007/ingredients_<k>.json
python scripts/merge_aliases.py               # đề xuất 2013 -> chuyển tên trùng sang 2007 + đề xuất 2007 -> curation/ingredient_aliases.json
python scripts/merge_conversions.py           # đề xuất hệ số củ/quả/trái (USDA SR Legacy) và ml/l (FAO/INFOODS Density DB) -> curation/conversions.json
python scripts/build_dishes.py                # build/dishes.json, build/review.jsonl, build/dish_stats.json
python scripts/generate_meals_menus.py        # build/meals_menus.json (seed 217)
python scripts/generate_users.py prompts      # yêu cầu cho model con (3 lượt × 10 hồ sơ)
python scripts/generate_users.py validate     # kiểm tra -> curation/users_approved.json
python scripts/build_kb.py                    # build/kb/*.json + build/build_report.json (PASS/BLOCKED)
python src/validate_kb.py --kb build/kb
python src/demo_queries.py --kb build/kb demo
```

`kb/` chỉ được thay bằng `build/kb` khi báo cáo là PASS (đủ quota, validator sạch). Khi BLOCKED, `kb/` giữ nguyên bản cũ (không tương thích schema mới) và mọi lệnh dùng `--kb build/kb`.

## Từ công thức đến món (mục 4)

1. **Tách thành phần**: mỗi dòng `li` qua `recipe_parser.parse_line` (NFC, phân số, dấu phẩy thập phân, giữ `M` khác `m`); dòng nhóm "Gia vị: a, b", "ĂN KÈM", "RAU NÊM" tách thành từng mục không lượng. Hai tab gram/muỗng ghép theo tên + lần xuất hiện, ưu tiên gram, không cộng đôi.
2. **Vai trò** (theo tên đã duyệt trong `curation/ingredient_aliases.json`): `required`, `seasoning`, `sugar_context` (đường: bắt buộc khi thắng nước màu/caramel hoặc món ngọt), `discard` (nước rửa, lá gói, dụng cụ). Nhãn "Gia vị" và việc thiếu mã không quyết định vai trò.
3. **Đối chiếu SOT02**: `exact` (đúng một mã, đúng trạng thái), `state_mismatch`, `ambiguous`, `not_in_sot02`. Sản phẩm thương hiệu không bao giờ `exact`. Model con chỉ đề xuất; `merge_aliases.py` kiểm tra enum, mã, dị nguyên, diet và hạ `exact` có độ tin cậy < 0,8. `curation/alias_overrides.json` ghi quyết định duyệt có lý do.
4. **Định lượng**: chỉ g/kg/mg đổi trực tiếp; đơn vị khác cần hệ số đã duyệt `curation/conversions.json` (`<mã>|<đơn vị>`, có nguồn, trạng thái, ngày duyệt) → hạng B. Hiện không có hệ số nào có nguồn đúng thực phẩm nên chỉ có hạng A. Gram chỉ coi là phần ăn được khi alias ghi `edible_as_listed=true`. Lượng chung cho nhiều nguyên liệu không chia đều. Dầu chiên ngập không rõ lượng hấp thụ → review.
5. **Nhận/loại**: nguyên liệu bắt buộc ngoài SOT02 → `reject_recipe`; mơ hồ, sai trạng thái, thiếu lượng/quy đổi, thiếu số suất → `review_recipe`; gia vị không tính được → `skip_seasoning` và lưu vào `dish._meta.skipped_seasonings` (tên, lý do, vị trí, dị nguyên, diet, trạng thái bằng chứng). Gia vị bỏ qua vẫn được R01/R03/R05 xét và lan truyền qua R02.
6. **Trùng**: theo canonical URL và chữ ký (tên chuẩn hóa, mã, gram/suất). **Role bữa**: luật tên món (canh → soup, cháo → porridge, bún/phở/mì → noodle_dish...), thiếu khớp → main_dish; `curation/dish_roles.json` ghi đè sau duyệt. **Chọn theo quota**: ưu tiên vegan, lacto-ovo, hạng A, rồi URL.

## Bữa, thực đơn, hồ sơ (mục 7–8)

- Món hợp diet nào được suy diễn bằng chính engine (R03, R02, R05) với hồ sơ dò không dị ứng; món `requires_review` không dùng.
- Bữa: template × thời điểm (bảng 7.3) và diet × thời điểm (bảng 7.4), quay lui giới hạn 400 tổ hợp/bữa, mỗi món một slot, 1 suất/người, bỏ bữa trùng. Thực đơn (bảng 7.5): một sáng/trưa/tối hợp diet, ưu tiên ít lặp món (R20), phủ nhóm, bữa mới; tối đa 3.000 mẫu/thực đơn.
- Hồ sơ: `generate_users.py` sinh ma trận `user_001`–`user_027` (3 diet × 3 weight_goal × 3 nutrition_goal hỗ trợ) và 3 ca biên `user_028`–`user_030`; model con chỉ điền thông tin giả lập; code kiểm tra miền số, enum, ID tham chiếu, mâu thuẫn ngoài ý muốn, ca biên và trùng hồ sơ.

## Suy diễn bổ sung

- **R11**: thang DGA (`low/moderate/high`) tra bảng; thang PAL (`inactive..very_active`) dùng phương trình EER Health Canada (cần cân nặng, chiều cao). Không tự quy đổi giữa hai thang.
- **R12/R12R/R14**: giữ cân → mục tiêu = nhu cầu; giảm/tăng cân chỉ có mục tiêu khi được truyền `approved_targets` đúng chiều (Engine) hoặc chế độ `legacy_demo` (nhu cầu − 500, sàn 1200 nữ/1500 nam); ngược lại `null` + `requires_review`.
- **R13**: giảm cân cần BMI ≥ 25 (`weight_kg × 10000 / height_cm²`), đủ dữ kiện và giới xác định.
- **R16/R17**: cấu trúc và thời điểm template; **R18** bỏ qua (chưa có cấu hình có nguồn); **R19** báo nhu cầu (RDA protein 0,8 g/kg, canxi theo tuổi/giới, AMDR) và độ phủ, không chấm lại; **R20** ít lặp món.
- **Bối cảnh** `{meal_type, available_ingredients, people_count}` truyền vào `infer(user_id, context)` / `recommend(...)`: không ghi vào hồ sơ, không đổi trạng thái an toàn; trả `context_checks` (khớp thời điểm, nguyên liệu thiếu, gram cần chuẩn bị = amount_g × suất × người / servings).

## Kiểm thử

`tests/test_cases.md` (TC01–TC24, mỗi ca một hàm chạy trong `tests/case_runner.py`) chạy trên fixture `tests/fixture_kb.py` (Food lấy nguyên số SOT02 từ `tests/fixtures/sot02_subset.json`, món/hồ sơ tự viết) và công thức tự viết `tests/fixture_recipes.py`; kỳ vọng số tính tay từ SOT02. `tests/test_build_kb.py` kiểm tích hợp trên `build/kb` (bỏ qua nếu chưa dựng). Không test nào gọi website hay model.
