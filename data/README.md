# Hướng dẫn thêm nguyên liệu và món

Bạn chỉ sửa hai tệp: [`foods.json`](foods.json) (nguyên liệu) và [`dishes.json`](dishes.json) (món). **Không sửa `kb/facts.json`**; chương trình tự chuyển hai tệp này sang định dạng của KB. Một món trong `dishes.json` được đổi thành khoảng 8 bản ghi, một nguyên liệu thành hơn 20 bản ghi, nên làm tay rất dễ sai.

Số liệu dinh dưỡng cũng **không nhập tay**. Bạn ghi mã FDC, chương trình tự lấy từ USDA.

## Thứ tự làm

1. Chọn món, ghi vào `dishes.json`.
2. Nguyên liệu nào chưa có trong [danh sách cuối trang](#nguyên-liệu-đã-có-sẵn) thì tìm mã FDC và thêm vào `foods.json`.
3. Chạy kiểm tra, sửa hết phần **LỖI** và đọc qua phần **CẦN XEM LẠI**.

```bash
python tools/import_dataset.py usda                # tải số liệu USDA, chỉ cần một lần
python tools/import_dataset.py find "fish sauce"   # tìm mã FDC
python tools/import_dataset.py check               # kiểm tra, không ghi gì
```

Cần Python 3.10 trở lên, không phải cài thêm thư viện. Mở terminal ở thư mục gốc của repo.

## Món: `dishes.json`

```json
{
  "id": "dish_rice_tofu_tomato",
  "name": "Cơm đậu hũ sốt cà chua",
  "servings": 1,
  "role": "main",
  "meals": ["lunch", "dinner"],
  "recipe_url": "link công thức tham khảo",
  "ingredients": [
    {"food": "food_rice_cooked", "amount_g": 200},
    {"food": "food_tofu_firm", "amount_g": 150}
  ]
}
```

| Trường | Cách ghi |
|---|---|
| `id` | `dish_` + tên tiếng Anh hoặc tên món không dấu, chữ thường, nối bằng `_`. Ví dụ `dish_pho_bo` |
| `name` | Tên tiếng Việt |
| `servings` | Công thức này cho mấy phần ăn |
| `role` | `main` (món chính), `side` (món phụ), `soup` (canh), `dessert` (tráng miệng), `drink` (đồ uống) |
| `meals` | Một hoặc nhiều bữa hợp: `breakfast`, `lunch`, `dinner` |
| `recipe_url` | Link công thức đã tham khảo để lấy định lượng |
| `ingredients` | `food` là id nguyên liệu, `amount_g` là số gram **của cả công thức**, không phải của một phần |

Món chính nên gồm cả phần tinh bột đi kèm (cơm, bún, bánh mì) nếu bình thường ăn chung.

## Nguyên liệu: `foods.json`

Ví dụ dưới đây đã có sẵn trong KB, chỉ để xem mẫu:

```json
{
  "id": "food_rice_cooked",
  "name": "Cơm trắng",
  "food_state": "cooked",
  "origin": "plant",
  "group": "starch",
  "fdc_id": 168878,
  "allergens": [],
  "diets": ["ordinary", "vegetarian", "vegan"]
}
```

| Trường | Cách ghi |
|---|---|
| `id` | `food_` + tên tiếng Anh, chữ thường, nối bằng `_` |
| `food_state` | Trạng thái khi cân: `raw`, `cooked`, `boiled`, `steamed`, `fried`, `roasted`, `grilled`, `dry`, `ready_to_use`... |
| `origin` | `plant`, `dairy`, `egg`, `meat`, `seafood`; không rõ thì `unknown` |
| `group` | `starch`, `protein`, `vegetables`, `fruits`, `dairy`, `fats_oils`, `condiments` (gia vị, nước mắm, đường, nước dùng) |
| `fdc_id` | Mã tìm bằng lệnh `find` |
| `allergens` | Các chất có chứa: `milk`, `egg`, `soy`, `peanut`, `shellfish`, `fish`, `wheat`, `tree_nut`, `sesame` |
| `diets` | Các chế độ ăn dùng được: `ordinary` (thông thường), `vegetarian` (chay có trứng, sữa), `vegan` (thuần chay) |

`[]` và `null` khác nhau, đừng dùng lẫn:

- `"allergens": []` nghĩa là **đã xét cả 9 chất và không có chất nào**.
- `"allergens": null` nghĩa là **chưa biết**. Hệ thống sẽ không gợi ý cho người có khai báo dị ứng.

Nếu biết chắc có lúa mì nhưng chưa rõ các chất khác (bánh, đồ chế biến sẵn), ghi `"allergens": ["wheat"], "allergens_complete": false`.

### Nguyên liệu không có trong USDA

Thay `fdc_id` bằng số liệu trên 100 g phần ăn được, kèm nguồn. Chất nào không có số liệu thì bỏ ra, không ghi 0.

```json
"nutrients": {"energy": 35, "protein": 5.1, "lipid": 0, "carbohydrate": 3.6, "fiber": 0, "calcium": 43},
"source_id": "source_vn_fct", "source_record": "tr. 12"
```

Nguồn được khai báo một lần trong mục `sources` ở đầu `foods.json`:

```json
{"id": "source_vn_fct", "title": "Bảng thành phần thực phẩm Việt Nam, Viện Dinh dưỡng, 2007", "kind": "professional_dataset"}
```

## Lỗi hay gặp

1. **Lẫn gram sống và chín.** 100 g gạo và 100 g cơm chênh nhau gần 3 lần năng lượng. Mã FDC của bản chín thì số gram trong món cũng phải là gram đã chín.
2. **Quên dị nguyên trong gia vị.** Nước mắm là cá, nước tương là đậu nành và thường có cả lúa mì, dầu mè là mè.
3. **Coi món có nước mắm là món chay.** Nước mắm có `origin` là `seafood`, chỉ hợp `ordinary`.
4. **Thêm trùng nguyên liệu đã có.** Xem danh sách cuối trang trước.
5. **Đoán số liệu.** Không biết thì để `null`, hệ thống xử lý được dữ liệu thiếu nhưng không phát hiện được số bịa.

Dừa và nước cốt dừa không ghi `tree_nut`: FDA đã bỏ dừa khỏi danh sách hạt cây trong [hướng dẫn tháng 1/2025](https://www.fda.gov/food/food-allergensgluten-free-guidance-documents-regulatory-information/frequently-asked-questions-food-allergen-labeling-guidance-industry).

## Từ khóa tìm trên USDA

Vài nguyên liệu có tên khó đoán. Đọc lại mô tả trước khi chọn mã.

| Nguyên liệu | Từ khóa cho lệnh `find` |
|---|---|
| Bún, bánh phở, hủ tiếu | `rice noodles` |
| Rau muống | `swamp cabbage` |
| Cải thìa, cải ngọt | `pak-choi` |
| Khổ qua | `balsam-pear` |
| Bí đao | `waxgourd` |
| Mướp | `gourd dishcloth` |
| Giá đỗ | `mung beans sprouted` |
| Khoai mì | `cassava` |
| Nước cốt dừa | `coconut milk` |
| Nước mắm | `fish sauce` |

## Nguyên liệu đã có sẵn

| Nhóm | Nguyên liệu |
|---|---|
| Tinh bột/ngũ cốc | `food_rice_cooked` (Cơm gạo trắng hạt dài), `food_oatmeal_cooked` (Yến mạch nấu nước), `food_whole_wheat_bread` (Bánh mì nguyên cám thương mại), `food_potato_boiled` (Khoai tây luộc bỏ vỏ) |
| Thực phẩm protein | `food_chicken_roasted` (Ức gà bỏ da nướng), `food_beef_cooked` (Bò xay 95% nạc), `food_egg_boiled` (Trứng luộc chín), `food_tofu_firm` (Đậu hũ cứng), `food_lentil_boiled` (Đậu lăng luộc), `food_chickpea_boiled` (Đậu gà luộc), `food_peanut_roasted` (Đậu phộng rang khô), `food_shrimp_cooked` (Tôm chín) |
| Rau củ | `food_broccoli_boiled` (Bông cải xanh luộc), `food_carrot_boiled` (Cà rốt luộc), `food_spinach_boiled` (Rau bina luộc), `food_tomato_raw` (Cà chua đỏ chín), `food_cucumber_raw` (Dưa leo còn vỏ), `food_cabbage_raw` (Bắp cải) |
| Trái cây | `food_apple_raw` (Táo còn vỏ), `food_banana_raw` (Chuối), `food_orange_raw` (Cam), `food_mango_raw` (Xoài), `food_papaya_raw` (Đu đủ), `food_avocado_raw` (Bơ quả) |
| Sữa và sản phẩm sữa | `food_milk_whole` (Sữa nguyên kem 3), `food_yogurt_plain` (Sữa chua nguyên kem không thêm hương), `food_cheddar` (Phô mai cheddar) |
| Chất béo và dầu | `food_olive_oil` (Dầu ô liu), `food_sunflower_oil` (Dầu hướng dương khoảng 65% linoleic), `food_butter_unsalted` (Bơ sữa không muối) |
| Gia vị | chưa có |

## Dành cho người gộp dữ liệu

```bash
python tools/import_dataset.py build        # kiểm tra rồi sinh kb/facts_dataset.json
python -m unittest discover -s tests
```

Commit cả bốn tệp `data/foods.json`, `data/dishes.json`, `data/usda_extract.json` và `kb/facts_dataset.json`. CI báo lỗi nếu `kb/` chưa được sinh lại từ `data/`. Không commit `data/raw/`.
