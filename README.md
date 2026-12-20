# Hệ thống tư vấn dinh dưỡng và gợi ý thực đơn (CS217)

Bài thực hành Nhóm 1, môn Các hệ cơ sở tri thức (CS217.R11). Repo dựng một cơ sở tri thức (KB) theo mô hình
Concepts–Attributes–Relations–Facts–Rules: món ăn lấy từ công thức monngonmoingay.com (SOT01), dinh dưỡng thực phẩm
lấy từ Bảng thành phần thực phẩm Việt Nam 2007 (SOT02), CSDL Viện Dinh dưỡng và USDA. Từ đó sinh bữa, thực đơn và hồ sơ
giả lập, rồi engine suy diễn (luật R01–R20) gợi ý món theo dị ứng, chế độ ăn và mục tiêu. **File này là hướng dẫn chạy
duy nhất.** Đặc tả gốc nằm ở `data/pipeline.md` (không commit). Tổng quan KB (mô hình, luật, quy mô, hiện trạng):
[docs/KNOWLEDGE_BASE_DESCRIPTION.md](docs/KNOWLEDGE_BASE_DESCRIPTION.md).

```mermaid
flowchart LR
  subgraph P0[P0 Nguồn: data/raw/]
    A[monngonmoingay.com<br/>công thức]
    B[Viện Dinh dưỡng<br/>thực phẩm + món ăn]
    C[BTP Việt Nam 2007<br/>PDF]
    D[USDA SR28, SR Legacy,<br/>FAO Density]
  end
  subgraph P1[P1 Tham chiếu]
    R[Recipe Dataset]
    F[Food Nutrition Reference]
    N[Dish Nutrition Reference]
  end
  A --> R
  B --> F
  B --> N
  C --> F
  D --> F
  R --> P2[P2 Duyệt<br/>curation/ + build/review/]
  F --> P2
  P2 --> P3[P3 Recipe Nutrition Calculation<br/>build/estimate/]
  F --> P3
  P3 --> P4[P4 Unified Dish KB<br/>món + bữa + thực đơn + hồ sơ<br/>build/v1/kb/]
  N --> P2
```

## Cài đặt

- Python 3.10 trở lên (đã chạy với 3.13). Engine và pipeline chỉ dùng thư viện chuẩn, trừ hai gói của
  `requirements-data.txt` (pypdf để trích PDF, openpyxl để đọc xlsx FAO). Cài vào thư mục riêng:
  `pip install --target .tmp/pdf_libs -r requirements-data.txt`. `run_pipeline.py` tự thêm `.tmp/pdf_libs` vào `PYTHONPATH`.
- `data/`, `build/`, `notebooks/` bị gitignore (dữ liệu crawl không được phát hành). Người mới cần có các tệp sau:

| Tệp | Lấy ở đâu | Đặt vào |
|---|---|---|
| USDA SR28 ASCII | tải tay: https://www.ars.usda.gov/ARSUserFiles/80400535/DATA/SR/sr28/dnload/sr28asc.zip (`estimate_dishes.py` kiểm SHA-256 `8308fd1d224ef1e5331093748007180da01a7ac713cbac6a1f5bc2a03e1ee70a`) | `data/raw/sr28asc.zip` |
| USDA SR Legacy CSV (April 2018) | tải tay: https://fdc.nal.usda.gov/download-datasets (`FoodData_Central_sr_legacy_food_csv_2018-04.zip`), giải nén | `data/raw/usda_sr_legacy/FoodData_Central_sr_legacy_food_csv_2018-04/` |
| FAO/INFOODS Density DB v2.0 | tải tay: https://www.fao.org/infoods/infoods/tables-and-databases/faoinfoods-databases/en/ | `data/raw/fao_density/density_DB_v2_0_final-1__1_.xlsx` |
| BTP Việt Nam 2007 (PDF, Viện Dinh dưỡng, NXB Y học) | bản PDF của nhóm | `data/raw/BangTPthucphamVN.pdf` |
| Bảng SMILING 2013 lưu trữ (`merge_aliases.py` cần để chuyển alias cũ) | xin bản sao từ thành viên nhóm | `data/archive/smiling_2013/` |
| Công thức monngonmoingay, CSDL Viện Dinh dưỡng | `run_pipeline.py fetch` (crawl) | `data/raw/monngonmoingay/`, `data/raw/viendinhduong/` |

Trích BTP 2007 một lần (ra `data/nutrition_raw.csv`, `nutrient_mapping.csv`, `nutrition_extra.csv`):

```bash
python scripts/extract_vietnam_fct.py      # PDF -> data/raw/BangTPthucphamVN.json
python scripts/normalize_vietnam_fct.py    # -> data/nutrition_raw.csv, nutrient_mapping.csv, nutrition_extra.csv
python scripts/validate_nutrition.py       # -> build/nutrition_validation.json; prepare chỉ chạy khi PASS
```

Nếu xóa `build/` thì chạy lại `validate_nutrition.py` trước `prepare`.

## Chạy pipeline

Một lệnh điều phối: `python scripts/run_pipeline.py <stage>`. Mỗi bước in một dòng tóm tắt, log đầy đủ ở
`build/logs/<script>.log` (ghi đè mỗi lần chạy). Pipeline dừng ở bước lỗi đầu tiên và trả mã thoát của bước đó.

```bash
python scripts/run_pipeline.py all             # prepare -> curate -> compute -> kb (không cần mạng)
python scripts/run_pipeline.py --from compute  # chạy từ compute tới kb
python scripts/run_pipeline.py curate          # chỉ một stage
python scripts/run_pipeline.py fetch           # crawl lại nguồn: cần mạng, chậm (nhiều giờ cho 2.490 món)
python scripts/run_pipeline.py add <url> [<url>...]   # thêm món mới, xem mục dưới
python scripts/prepare_data.py --reuse-sot01   # giữ SOT01 đã parse, đọc lại món Viện DD đã duyệt
python scripts/crawl_vdd.py --images           # chỉ tải ảnh món Viện DD vào data/raw/viendinhduong/images (gitignore)
```

| Stage | Script (theo thứ tự) | Đầu ra |
|---|---|---|
| `fetch` (P0) | `crawl_sot01.py`, `crawl_vdd.py` | `data/raw/monngonmoingay/{urls.json, index.jsonl, crawl_state.json, html/}`, `data/raw/viendinhduong/{foods,dishes,food_categories,regions}.json` |
| `prepare` (P1) | `prepare_data.py` | `build/recipes.jsonl`, `build/sot02_index.json`, `build/source_stats.json` |
| `curate` (P2) | `merge_aliases.py`, `merge_conversions.py` | `curation/ingredient_aliases.json`, `curation/conversions.json`, `build/alias_rejects.json`, `build/conversion_rejects.json` |
| `compute` (P3) | `build_dishes.py`, `estimate_dishes.py`, `export_references.py`, `review_queue.py` | `build/dishes.json` (P3 chặt), `build/estimate/`, `build/reference/`, `build/review/` |
| `kb` (P4) | `estimate_to_kb.py`, `generate_meals_menus.py --work build/v1`, `build_kb.py --work build/v1` | `build/v1/dishes.json`, `build/v1/meals_menus.json`, `build/v1/kb/*.json`, `build/v1/kb/csv/*.csv`, `build/v1/build_report.json` |

`all` không gồm `fetch`. Crawler lịch sự: một luồng; monngonmoingay nghỉ ≥ 2 giây giữa hai lần gọi, timeout 15 giây,
thử lại 2 lần, tôn trọng `Retry-After`, dừng khi gặp 403 hoặc 429 liên tiếp; có cache và resume, dừng giữa chừng rồi
chạy lại được. Điều khoản monngonmoingay cấm sao chép nội dung, nên HTML và `recipes.jsonl` chỉ nằm trong `data/raw/`
và `build/`. KB chỉ lưu dữ kiện (tên món, URL, mã thực phẩm, gram), không lưu văn bản công thức.

Bữa và thực đơn (`generate_meals_menus.py`, seed 217) ghép món theo 6 mẫu bữa MT01–MT06 × thời điểm × chế độ ăn. Món hợp
chế độ ăn nào do chính engine suy ra (R02, R03, R05), món `requires_review` không dùng. Hồ sơ người dùng (`curation/users_approved.json`) đã duyệt và không nằm trong `all`. Chỉ chạy
`python scripts/generate_users.py prompts` rồi `validate` khi cần sinh lại hồ sơ.

## Thêm món mới

1. `python scripts/run_pipeline.py add https://monngonmoingay.com/<slug>/`. Lệnh crawl đúng các URL đó, chạy
   `prepare` và `compute`, rồi in từng món (đủ hay chưa đủ nguyên liệu chính, tính được bao nhiêu dòng), các tên
   nguyên liệu chưa ghép nguồn, các cặp (mã, đơn vị) thiếu hệ số, và đường dẫn ba hàng đợi
   `build/review/{unresolved_names,unit_blockers,passed_dishes}.csv`.
2. Với tên chưa ghép, chọn một trong hai cách:
   - Cho sub-agent đề xuất theo `curation/CLASSIFY_INGREDIENTS.md`. Danh sách đầu vào lấy bằng
     `python scripts/build_dishes.py --export-unclassified` (ghi `build/unclassified.json`). Đề xuất ghi vào
     `curation/proposals/vn2007/ingredients_<k>.json`. Model chỉ đề xuất, còn `merge_aliases.py` kiểm từng đề xuất.
   - Hoặc ghi quyết định thẳng vào tệp `curation/` theo bảng dưới.
3. Với đơn vị thiếu hệ số, thêm đề xuất `curation/proposals/conversions_<n>.json` có nguồn (SR Legacy `fdc_id` +
   `portion_id`, hoặc dòng FAO Density). Hệ số chỉ đúng cho một số tên trong cùng mã thì thêm `key_regex`. Ví dụ ớt sừng
   45 g/trái dùng `"key_regex": "^(trái )?ớt sừng"` trên mã 4061, vì ớt hiểm cùng mã nhỏ hơn nhiều.
4. `python scripts/run_pipeline.py all`.
5. Kiểm tra món có trong `build/review/passed_dishes.csv` (món `main_complete`). Xem `build/v1/build_report.json`
   (`status`, `quota`, `role_quota`, `validator`). Cột `decision (accept/reject)` của các hàng đợi được giữ qua các lần
   chạy theo khóa, để ghi chú khi duyệt. Quyết định chỉ có hiệu lực khi được ghi vào `curation/`.

| Loại quyết định | Tệp trong `curation/` | Đọc bởi |
|---|---|---|
| Alias một tên → mã BTP 2007 (vai trò, dị nguyên, diet, `edible_as_listed`, `mass_factor`, ví dụ cơm/xôi chín → gạo sống 0,5236); 183 mục | `alias_overrides_2007.json` → `reviewer_aliases` | `merge_aliases.py`, `estimate_dishes.py` |
| Nhận/loại ứng viên duy nhất của tên `ambiguous` | `ambiguous_single_decisions.csv` (`key, decision, code, name_vi, evidence`) | `merge_aliases.py` |
| Luật theo mã: hạ `exact` (`demote_exact_codes`), nhận ứng viên duy nhất theo regex (`accept_single_candidate`) | `alias_overrides_2007.json` | `merge_aliases.py` |
| Đề xuất phân loại của sub-agent | `proposals/vn2007/ingredients_<k>.json` | `merge_aliases.py` |
| Tên → mã Viện Dinh dưỡng hoặc mã 2007; 818 dòng, đọc utf-8-sig | `vdd_aliases.csv` (`key, decision, vdd_code, vdd_name_vi, evidence`) | `estimate_dishes.py` |
| Origin, dị nguyên của thực phẩm (dùng cho luật chay); 204 thực phẩm | `food_attributes.csv` | `kb_facts.py`, `build_dishes.py` |
| Tên → bản ghi USDA SR28 (khi không có ở hai nguồn Việt Nam) | `usda_sr28_estimate.csv` (`ndb_no, ingredient_keys` nối bằng `\|`) | `estimate_dishes.py`, `export_references.py`, `estimate_to_kb.py` |
| Hệ số đơn vị → gram (khóa `<mã>\|<đơn vị>` hoặc `<mã>\|<đơn vị>\|<regex>`) | `proposals/conversions*.json` → sinh `conversions.json` | `merge_conversions.py` |
| Hồ sơ người dùng đã duyệt | `users_approved.json` | `build_kb.py` |
| Nguồn công thức thứ hai: món Viện Dinh dưỡng, thành phần và gram/khẩu phần chép từ ảnh | `vdd_dishes.csv` (quyết định, mã món, role, năng lượng ảnh, nguyên liệu, bằng chứng); 405 accept, 7 reject | `prepare_data.py`, `estimate_to_kb.py` |

`ingredient_aliases.json` và `conversions.json` do script sinh ra, không sửa tay. Tham chiếu để tra mã khi duyệt:
`build/reference/foods.csv` (942 thực phẩm của cả ba nguồn, 16 chỉ số, cột `source`) và `build/reference/vdd_dishes.csv`
(1.092 món của Viện, dinh dưỡng theo khẩu phần, chỉ để đối chiếu).

## Đầu ra

| Đường dẫn | Nội dung |
|---|---|
| `build/v1/kb/{concepts,relations,rules,facts}.json` | KB V1 (JSON). Truy vấn: `python src/demo_queries.py --kb build/v1/kb demo` |
| `build/v1/kb/csv/*.csv` | KB V1 dạng bảng: `food`, `nutrient_content`, `dish`, `meal`, `menu`, `user_profile`, `edges`... |
| `build/v1/build_report.json`, `build/v1/dish_stats.json` | Trạng thái PASS/BLOCKED, quota, lỗi validator, nguồn thực phẩm |
| `build/reference/` | Food Nutrition Reference (`foods.csv`), Dish Nutrition Reference (`vdd_dishes.csv`) |
| `build/review/` | Hàng đợi duyệt. `ambiguous_single.csv` và `vdd_candidates.csv` đã duyệt xong, không sinh lại |
| `build/estimate/` | Kết quả tính: `per_gram.csv`, `dishes.csv`, `dishes.jsonl` (từng dòng nguyên liệu, nguồn, lý do bỏ), `stats.json` |
| `build/dishes.json`, `build/dish_stats.json` | Chỉ số P3 chặt theo đặc tả, để đối chiếu |
| `build/logs/` | Log từng script của lần chạy gần nhất |

`kb/` là KB cũ (TH2). Nó chỉ được thay bằng `build/v1/kb` và `src/package_kb.py` chỉ được chạy khi `build_report.json`
có `status: PASS`. CSV của KB do `build_kb.py` sinh ở `build/v1/kb/csv/`. `notebooks/` chỉ để audit tùy ý: ô ghi
`data/audit_csv/` trong `notebooks/audit.ipynb` là cách cũ, pipeline không dùng.

## Chính sách tính dinh dưỡng

- Thứ tự nguồn: SOT02 BTP 2007 → mã mới của CSDL Viện Dinh dưỡng (chỉ tên được nhận trong `vdd_aliases.csv`) →
  USDA SR28 cho chỉ số còn thiếu. Trên 526 mã trùng, CSDL Viện là phiên bản khác (năng lượng lệch 294/526), nên không
  thay bảng 2007.
- Đổi 1 mL = 1 g, 1 L = 1.000 g. Đơn vị gia dụng dùng khẩu lượng đúng thực phẩm trong SR28 rồi đến hệ số đã duyệt.
- Gram ghi khi mua (alias `edible_as_listed=false`) nhân tỷ lệ ăn được đúng một lần: `edible_portion_ratio` của SOT02,
  hoặc `1 − Refuse/100` của SR28 khi chỉ ghép USDA. Khẩu lượng theo quả/muỗng đã là phần ăn được nên không nhân.
- Chọn món `main_complete`: có ít nhất một nguyên liệu chính tính được. Mọi dòng chính còn lại phải tính được, hoặc
  thiếu lượng thuộc một trong 4 nhóm được cho qua: danh sách ghép, sản phẩm liên kết, danh sách "Gia vị",
  ăn kèm/rau nêm/dụng cụ. Dòng gia vị nêm không chặn.
- Không chia lượng ghi chung, không tự cấp lượng mặc định, không tự chọn mã khi danh tính còn mâu thuẫn.
- Chỉ số thiếu: trong KB là `null` (status `unknown`), không gán 0. Trong `build/estimate/per_gram.csv`, ô thiếu của bản ghi
  USDA gán 0 kèm cờ ghi rõ chỉ số bị ảnh hưởng.
- Chi tiết và số liệu độ phủ: [docs/reports/P3_USDA_ESTIMATE.md](docs/reports/P3_USDA_ESTIMATE.md). Luật suy diễn
  R01–R20: [docs/kb/rules.md](docs/kb/rules.md). Mô hình: [docs/kb/model.md](docs/kb/model.md).

## Trạng thái hiện tại (20/12/2026)

KB V1: **PASS** (lần đầu). `build/v1/kb` có 492 món, 240 bữa, 60 thực đơn, 30 hồ sơ, 343 thực phẩm và
5.488 bản ghi hàm lượng. Validator 0 lỗi, 17 cảnh báo; 151 unit test OK.

- Đầu vào gồm 2.490 công thức SOT01 và 405 món Viện Dinh dưỡng được nhận trong `curation/vdd_dishes.csv`.
  Mọi món đã pass đều vào KB: 240 món SOT01 và 252 món Viện, trong đó 39 món ghép (`_meta.component_dishes`).
- Quota role là mức tối thiểu (tổng 150) và đều đạt, ví dụ rice_plate 31/12, main_dish 122/35, noodle_dish 94/14.
- Engine xác định 112 món hợp chay trứng sữa và 70 món hợp thuần chay (tập thuần chay nằm trong tập trứng sữa).
- Quota phương án B đạt 240 bữa (55 sáng, 95 trưa, 90 tối) và 60 thực đơn (50 thường, 6 chay trứng sữa, 4 thuần chay).
  Không còn ô quota bữa thiếu ứng viên.
- `kb/` vẫn là KB cũ; chưa thay bằng `build/v1/kb` và chưa chạy `package_kb.py` (chờ người duyệt).

**Món ghép:** dòng thành phần trùng tên một món đã tính đủ (ví dụ cơm phần = cơm + cá thu kho + canh) thì lấy
nguyên liệu của món con theo tỷ lệ gram dòng / tổng gram món con. Luật này được xét trước alias.

Luật chay áp dụng quyết định người duyệt ngày 20/12: Food đã duyệt origin/dị nguyên trong
`curation/food_attributes.csv` có trạng thái complete. Thịt, hải sản và côn trùng chỉ hợp ăn thường;
trứng/sữa hoặc dị nguyên trứng/sữa chỉ hợp ăn thường và chay trứng sữa. Với gia vị bỏ qua chưa rõ diet,
tên có dấu hiệu động vật chặn chay tương ứng; tên có “chay” hoặc sữa thực vật được nhận, tên còn chưa rõ được cho qua.
Món chay là món không có thịt, trứng, sữa, gà, cá, hải sản; nguyên liệu chưa rõ nguồn gốc không chặn.
Đây là quy ước của bản dựng.

Lịch sử từng vòng và các quyết định: [docs/reports/](docs/reports/) ([CHECKPOINT.md](docs/reports/CHECKPOINT.md),
[FINAL_REPORT.md](docs/reports/FINAL_REPORT.md)).

## Kiểm thử và truy vấn

```bash
cd tests && PYTHONIOENCODING=utf-8 PYTHONPATH=../.tmp/pdf_libs python -m unittest discover -s .   # 151 test
python tests/update_case_results.py            # chạy TC01–TC24, ghi actual_result vào tests/test_cases.md
python src/validate_kb.py --kb build/v1/kb
python src/demo_queries.py --kb build/v1/kb recommend user_001 --level menu --top 3
# bối cảnh bữa: thêm --meal-type lunch --people 3 --available <food_id>...; thiếu --available nghĩa là kho rỗng
```

Test chạy trên fixture (`tests/fixture_kb.py`, `tests/fixtures/`) và không gọi website hay model.
`tests/test_build_kb.py` kiểm bản dựng chặt `build/kb` (`python scripts/build_kb.py`), tự bỏ qua khi chưa có.
Sau khi sửa `schema/*.json`, chạy `python scripts/gen_docs.py` để sinh lại
`docs/kb/{concepts,relations,rules,sources}.md`.

## Cấu trúc thư mục

```
scripts/      pipeline; run_pipeline.py là lệnh điều phối
src/          engine suy diễn, validator, truy vấn demo, đóng gói (package_kb.py)
schema/       12 Concepts, 17 Relations, luật R01–R20 + R12R, nguồn, danh mục
curation/     mọi quyết định duyệt (tracked): alias, hệ số, nguồn phụ, hồ sơ, đề xuất của sub-agent
tests/        unit test, TC01–TC24 (test_cases.md), fixture
docs/KNOWLEDGE_BASE_DESCRIPTION.md  tổng quan KB cho người mới đọc
docs/kb/      tài liệu KB: concepts/relations/rules/sources (gen_docs.py sinh), model.md, kb_organization.md
docs/reports/ lịch sử tiến độ và báo cáo: CHECKPOINT, FINAL_REPORT, P3_USDA_ESTIMATE, P3_SOT02_COMPARISON, SOT02_AUDIT
kb/           KB cũ (TH2), chỉ thay khi build PASS
data/         (gitignore) raw/ nguồn P0, bảng BTP 2007 đã trích, archive/smiling_2013, pipeline.md (đặc tả gốc)
build/        (gitignore) mọi thứ sinh lại được: reference/, review/, estimate/, v1/, logs/
notebooks/    (gitignore) notebook audit tùy ý
```

## Thành viên

| Thành viên | MSSV | Phần phụ trách |
|---|---|---|
| Đoàn Hữu Gia Bình | 24520192 | Concepts, Attributes, Facts và nguồn dữ liệu |
| Nguyễn Thái Bảo | 24520173 | Relations, ràng buộc, sơ đồ và tích hợp báo cáo |
| Võ Hoài Chiều | 24520220 | Mô hình biểu diễn và Rules IF–THEN |
| Bùi Huy Chương (Karry) | 24520230 | Python nạp/kiểm tra/truy vấn, kiểm thử và đóng gói |

> Kết quả chỉ mang tính tham khảo trong phạm vi tri thức đã mô hình hóa, không thay thế tư vấn của bác sĩ hoặc chuyên gia dinh dưỡng.
