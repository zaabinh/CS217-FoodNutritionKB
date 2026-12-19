# Ước tính dinh dưỡng theo gram trên 2.490 công thức

**2.369 món có ít nhất một nguyên liệu tính được (95,1%).** Trong đó 2.354 món có ít nhất một nguyên liệu mang vai trò bắt buộc. Chỉ 22 món tính được mọi nguyên liệu bắt buộc và mọi dòng chưa phân loại. Cả 22 còn thiếu ít nhất một dòng khác.

| Điều kiện | Công thức |
|---|---:|
| Đạt P3 chính thức | 15 |
| Bỏ chặn theo dòng, gram ghi trên công thức, mL:g = 1:1, dùng SOT02 và hệ số đã duyệt sẵn | 2.267 |
| Cùng chính sách, thêm danh tính, khẩu lượng và dinh dưỡng USDA SR28 | 2.369 |
| Đủ nguyên liệu chính: mọi dòng vai trò bắt buộc hoặc chưa phân loại đều tính được, trừ dòng không ghi lượng thuộc 4 nhóm được cho qua (danh sách ghép, sản phẩm liên kết, danh sách "Gia vị", ăn kèm/rau nêm/dụng cụ) | 148 |
| Tính được mọi dòng có ghi định lượng, có thể thiếu dòng không ghi lượng | 144 |
| Tính được mọi dòng nguyên liệu ăn được đã liệt kê | 0 |
| Chưa tính được dòng nào | 121 |

Các mức trên có giao nhau. Mỗi công thức có kết quả có URL canonical riêng. 334 món chỉ tính được một dòng. Trung vị là 3 dòng cho mỗi món có kết quả. Ví dụ *Hành tỏi ngâm giấm* ghi 300 g hành tím và 200 g tỏi khi mua. Sau khi nhân tỷ lệ ăn được của SOT02 còn 388 g, tổng 253 kcal. Công thức còn có đường, muối, giấm và bột ngọt, cả bốn đều thiếu lượng.

## Cách tính

- Thứ tự nguồn (người duyệt 19/12/2026): SOT02 2007 → mã mới của CSDL Viện Dinh dưỡng (`data/raw/viendinhduong/foods.json`, crawl API công khai viendinhduong.vn 19/12/2026; 327 mã không có trong bảng 2007, chỉ tên được nhận trong `curation/vdd_aliases.csv`) → USDA SR28 cho chỉ số còn thiếu. Trên 526 mã trùng, CSDL Viện là phiên bản khác (năng lượng lệch 294/526) nên không thay bảng 2007. Ô năng lượng 0/1 kcal kèm đạm+béo+bột đường > 1 g coi là thiếu. Hệ số đơn vị theo tên (`key_regex`): ớt sừng 45 g/trái (SR Legacy FDC 170106).
- Dùng cache SOT01 và SOT02 Việt Nam 2007. Tra theo alias đã duyệt hoặc tên Việt trùng duy nhất. Bảng đối chiếu bổ sung 89 mã thực phẩm USDA SR28 theo tên và trạng thái. Một số mục dùng đại diện cùng loại, ví dụ tôm tươi dùng bản ghi tôm sống hỗn hợp loài. Số món phụ thuộc phạm vi bảng đối chiếu này.
- Gram ghi khi mua (alias `edible_as_listed=false`) nhân tỷ lệ ăn được đúng một lần: `edible_portion_ratio` của mã SOT02, hoặc `1 − Refuse/100` của FOOD_DES SR28 khi nguyên liệu chỉ ghép USDA (quyết định người duyệt 19/12/2026; 2.696 dòng). Khẩu lượng theo quả/muỗng đã là phần ăn được nên không nhân. Thiếu tỷ lệ hoặc chưa có alias thì giữ giả định gram là lượng ăn được. Chưa tính dầu hấp thụ. Đổi 1 mL = 1 g và 1 L = 1.000 g. Với đơn vị gia dụng, dùng gram/khẩu lượng đúng thực phẩm trong SR28, sau đó đến hệ số hiện có. Muỗng canh bằng ba muỗng cà phê khi cần suy từ đơn vị kia. Sữa đặc dùng 306 g/cup chia 16. Hành lá dùng khẩu lượng hành đã cắt nhỏ.
- Mỗi chỉ số bằng tổng `gram × hàm lượng trên 100 g / 100` của các dòng tính được. Chia tổng đó cho tổng gram được tính để xuất trên 1 g. Mẫu số chỉ gồm nguyên liệu đầu vào có đóng góp. Khối lượng thành phẩm sau nấu chưa được đo.
- Dùng giá trị SOT02 trước, kể cả số 0 có sẵn. Với nguyên liệu đã ghép USDA, lấy chỉ số còn thiếu từ `NUT_DATA`, rồi gán 0 nếu USDA cũng thiếu. FIBC là xơ thô, USDA 291 là tổng chất xơ. Các ô 0 theo giả định đều có cờ. Với nguyên liệu chỉ ghép được SOT02 còn khuyết chỉ số, CSV tổng để trống chỉ số đó. CSV theo gram cung cấp thêm trường hợp gán mọi ô còn thiếu bằng 0 và ghi rõ chỉ số bị ảnh hưởng.
- Chọn món (người duyệt 19/12/2026): `main_complete` khi có ít nhất một nguyên liệu chính tính được và mọi dòng chính còn lại hoặc tính được, hoặc thiếu lượng thuộc một trong 4 nhóm `SKIPPABLE_MISSING`. Dòng gia vị nêm không chặn. Nhóm thiếu lượng ghi ở `missing_amount_category`, cùng cách phân loại với `missing_amount_causes.csv`.
- Alias người duyệt: luật `accept_single_candidate`, từng dòng `curation/ambiguous_single_decisions.csv` (duyệt từ `build/review/ambiguous_single.csv`) và `reviewer_aliases` trong `curation/alias_overrides_2007.json`. Bộ tách dòng bỏ gạch đầu dòng và dấu chấm cuối dòng trước khi đọc lượng ("Tôm sú: 100g.").
- Không chia lượng ghi chung, tự chọn mã khi danh tính còn mâu thuẫn hoặc cấp khối lượng mặc định cho nguyên liệu thiếu lượng. Dòng bỏ qua có lý do trong JSONL. Tính cả công thức khi thiếu số suất vì phép tính dùng khối lượng nguyên liệu.

## Độ phủ

Tính được 7.918/35.909 dòng sau khi loại vai trò `discard`. Trong đó 808 dòng dùng USDA làm nguồn thực phẩm chính, 773 dòng dùng khối lượng khẩu phần SR28 và 102 dòng dùng quy ước mL:g. Có 835 dòng dùng ít nhất một số 0 do USDA thiếu chỉ số. **839 món có đủ 16 kết quả trên phần đã tính** khi chỉ cho phép gán 0 trên bản ghi USDA. Nếu gán cả những ô SOT02 còn khuyết sau tra cứu thành 0, cả 2.369 món có đủ 16 số.

| Lý do bỏ dòng (mỗi dòng ghi một lý do) | Dòng |
|---|---:|
| Thiếu lượng | 19.682 |
| Thiếu hệ số cho đơn vị | 5.326 |
| Có thể đổi ra gram nhưng chưa ghép được thực phẩm | 2.102 |
| Nhiều nguyên liệu chung một dòng/lượng | 875 |
| Lượng không xác định duy nhất | 6 |

## Chạy lại và xem dữ liệu

Tải `sr28asc.zip` vào `data/raw/` rồi chạy `python scripts/estimate_dishes.py`. Script kiểm SHA-256 bản SR28 trước khi đọc. Bản thử nghiệm xuất ở `build/estimate/`. [Bộ dữ liệu USDA SR28](https://www.ars.usda.gov/ARSUserFiles/80400535/DATA/SR/sr28/dnload/sr28asc.zip)

| Tệp | Nội dung |
|---|---|
| `per_gram.csv` | 2.369 món, 16 giá trị trên 1 g đã tính và các chỉ số có dùng giả định 0. Đơn vị theo SOT02 (kcal, g, mg, µg). |
| `dishes.csv` | 2.490 công thức với số dòng, khối lượng và tổng từng chất trên phần đã tính. |
| `dishes.jsonl` | Từng dòng nguyên liệu, mã nguồn, gram, cách đổi, nutrient USDA bổ sung, cờ gán 0, lý do bỏ dòng. |
| `stats.json` | Thống kê lần chạy và SHA-256 của cache công thức, USDA. |
