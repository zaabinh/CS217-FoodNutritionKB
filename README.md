# Hệ thống tư vấn dinh dưỡng và gợi ý thực đơn

Bài thực hành 2 — Nhóm 1, môn Các hệ cơ sở tri thức (CS217.R11).

## Thành viên và phân công

| Thành viên | MSSV | Phần phụ trách |
|---|---|---|
| Đoàn Hữu Gia Bình | 24520192 | Concepts, Attributes, Facts và nguồn dữ liệu |
| Nguyễn Thái Bảo | 24520173 | Relations, ràng buộc, sơ đồ và tích hợp báo cáo |
| Võ Hoài Chiều | 24520220 | Mô hình biểu diễn và Rules IF–THEN |
| Bùi Huy Chương (Karry) | 24520230 | Python nạp/kiểm tra/truy vấn, kiểm thử và đóng gói |

## Mô hình và các tệp

Mô hình **Concepts–Attributes–Relations–Facts–Rules**. Repo đang ở giai đoạn **dựng lại CSTT theo `data/pipeline.md`**: Food lấy từ Bảng thành phần thực phẩm Việt Nam 2007 (SOT02, 526 thực phẩm, trích từ PDF; 16 chỉ số), món ăn từ công thức monngonmoingay.com (SOT01), 30 hồ sơ mới do model con sinh. Trạng thái từng phase, quyết định và số liệu: [CHECKPOINT.md](CHECKPOINT.md); kết quả cuối: [FINAL_REPORT.md](FINAL_REPORT.md).

| Tệp | Nội dung |
|---|---|
| [schema/](schema) | Schema mới: 12 Concepts, 17 Relations (REL01–REL17), 21 luật (R01–R20, R12R), 21 nguồn, danh mục (nhóm, dị nguyên, diet, 12 meal role, 6 meal template) |
| `build/kb/` (không commit) | Bốn JSON của bản dựng mới do `scripts/build_kb.py` ghép; báo cáo `build/build_report.json` (PASS/BLOCKED) |
| [kb/](kb) | CSTT **cũ** (TH2, USDA, 7 hồ sơ). Chỉ được thay bằng `build/kb` khi bản dựng PASS; không tương thích schema/engine mới |
| [curation/](curation) | Đầu vào đã duyệt: hướng dẫn phân loại, đề xuất của model con, `ingredient_aliases.json` (2.053 tên), quyết định duyệt |
| [scripts/](scripts) | Pipeline: crawl, parse, SOT02, `build_dishes`, `merge_aliases`, `generate_meals_menus`, `generate_users`, `build_kb`, `gen_docs` |
| [src/](src) | `kb_loader.py`, `validate_kb.py`, `engine.py` (suy diễn tiến, bối cảnh ăn, EER, R16–R20), `nutrition_needs.py`, `meal_templates.py`, `explain.py`, `demo_queries.py`, `package_kb.py` |
| [docs/](docs) | [pipeline.md](docs/pipeline.md) (quy trình, quyết định), bảng sinh tự động [concepts](docs/concepts.md), [relations](docs/relations.md), [rules](docs/rules.md), [sources](docs/sources.md); [model.md](docs/model.md), [kb_organization.md](docs/kb_organization.md) |
| [tests/](tests) | [test_cases.md](tests/test_cases.md) TC01–TC24 (mỗi ca một hàm chạy, chạy trên fixture SOT02), unit test engine/validator/parser, tích hợp `build/kb` |

## Quy ước sử dụng

- ID: `food_<mã SOT02>`, `nc_<mã>_<tagname>`, `dish_<slug URL>`, `meal_<thời điểm>_<nnn>`, `menu_<diet>_<nn>`, `user_001`–`user_030`; luật `R01`–`R20`.
- Dinh dưỡng theo 100 g phần ăn được; ô trống SOT02 là `null`, không bao giờ thành 0. `uses_ingredient.amount_g` là gram cả công thức, `dish.servings` là số suất gốc.
- Dị ứng, cần tránh, chế độ ăn (kể cả gia vị bị bỏ qua khi tính lượng) được xét trước mục tiêu và sở thích. Bối cảnh ăn `{meal_type, available_ingredients, people_count}` chỉ là tham số truy vấn.
- Hồ sơ là giả lập; `eligible_in_model` nghĩa là đạt các điều kiện đã mô hình hóa.

## Trạng thái triển khai (bản dựng lại)

- [x] Engine/schema/validator theo đặc tả mới, 24 ca kiểm thử trên fixture — PASS
- [x] Crawler lịch sự có cache/resume, parser HTML + JSON-LD, chỉ mục SOT02
- [x] Phân loại thành phần bằng model con + kiểm tra bằng code; `build_dishes.py`, `build/review.jsonl`
- [x] Crawl đủ 2490/2490 URL SOT01, parse 2490 trang; 2085 alias nguyên liệu (2083 tên do 9 lượt model con đề xuất, đã kiểm bằng code, + 2 override có lý do)
- [x] 30 hồ sơ mới (27 tổ hợp + 3 ca biên) do model con sinh, đạt kiểm tra bằng code ngay lượt đầu
- [x] `build/kb`: validator 0 lỗi, 0 cảnh báo; dựng lại cho kết quả giống hệt từng byte
- [ ] **Quota Dish/Meal/Menu: BLOCKED** — 0/2490 công thức hợp lệ: sau khi đổi SOT02 sang BTP 2007 vẫn 0: alias chưa được phân loại lại theo mã 2007 (1300 tên còn `not_in_sot02` từ bảng 2013), thiếu lượng hoặc thiếu hệ số quy đổi có nguồn, nên 0 Dish, 0 Meal, 0 Menu (chi tiết trong FINAL_REPORT.md)
- [ ] Thay `kb/` bằng bản dựng mới và đóng gói — chưa làm vì bản dựng chưa PASS

## Cách chạy

Cần Python 3.10 trở lên; không cần cài thêm thư viện. Chạy tại thư mục gốc của repo:

```bash
python -m unittest discover -s tests              # toàn bộ test (fixture, không gọi web/model)
python tests/update_case_results.py               # chạy TC01–TC24, ghi actual_result vào tests/test_cases.md
python scripts/build_kb.py                        # ghép build/kb từ các bước đã chạy (xem docs/pipeline.md)
python src/validate_kb.py --kb build/kb
python src/demo_queries.py --kb build/kb users
python src/demo_queries.py --kb build/kb demo
python src/demo_queries.py --kb build/kb recommend user_001 --level meal --meal-type lunch --people 3 --available food_1004
```

Toàn bộ pipeline (crawl → món → bữa/thực đơn → hồ sơ → KB) và cách thêm dữ liệu: [docs/pipeline.md](docs/pipeline.md). Thêm `--json` vào các lệnh `demo_queries.py` để nhận kết quả JSON.

> Kết quả chỉ mang tính tham khảo trong phạm vi tri thức đã mô hình hóa, không thay thế tư vấn của bác sĩ hoặc chuyên gia dinh dưỡng.
