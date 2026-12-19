# Ước tính dinh dưỡng theo gram trên 2.490 công thức

**2.315 món có ít nhất một nguyên liệu tính được (93,0%).** Trong đó 2.293 món có ít nhất một nguyên liệu mang vai trò bắt buộc. Chỉ 13 món tính được mọi nguyên liệu bắt buộc và mọi dòng chưa phân loại. Cả 13 còn thiếu ít nhất một dòng khác.

| Điều kiện | Công thức |
|---|---:|
| Đạt P3 chính thức | 0 |
| Bỏ chặn theo dòng, gram ghi trên công thức, mL:g = 1:1, dùng SOT02 và hệ số đã duyệt sẵn | 2.165 |
| Cùng chính sách, thêm danh tính, khẩu lượng và dinh dưỡng USDA SR28 | 2.315 |
| Tính được mọi dòng có ghi định lượng, có thể thiếu dòng không ghi lượng | 86 |
| Tính được mọi dòng nguyên liệu ăn được đã liệt kê | 0 |
| Chưa tính được dòng nào | 175 |

Các mức trên có giao nhau. Mỗi công thức có kết quả có URL canonical riêng. 410 món chỉ tính được một dòng. Trung vị là 3 dòng cho mỗi món có kết quả. Ví dụ *Hành tỏi ngâm giấm* có 300 g hành tím và 200 g tỏi, tổng 320 kcal trên 500 g được tính. Công thức còn có đường, muối, giấm và bột ngọt, cả bốn đều thiếu lượng.

## Cách tính

- Dùng cache SOT01 và SOT02 Việt Nam 2007. Tra theo alias đã duyệt hoặc tên Việt trùng duy nhất. Bảng đối chiếu bổ sung 87 mã thực phẩm USDA SR28 theo tên và trạng thái. Một số mục dùng đại diện cùng loại, ví dụ tôm tươi dùng bản ghi tôm sống hỗn hợp loài. Số món phụ thuộc phạm vi bảng đối chiếu này.
- Giả định số gram ghi trên công thức là lượng ăn được, kể cả khi chưa rõ phần thải bỏ hoặc dầu hấp thụ. Đổi 1 mL = 1 g và 1 L = 1.000 g. Với đơn vị gia dụng, ưu tiên khẩu phần trực tiếp từ USDA Food Portions 2018, tiếp đến SR28 và hệ số đã duyệt. Muỗng canh bằng ba muỗng cà phê khi cần suy từ đơn vị kia. Sữa đặc dùng 306 g/cup chia 16.
- USDA Food Portions dùng `gram_weight / amount`. Mỗi dòng đã dùng ghi `fdc_id`, `portion_id`, mô tả và lượng gốc trong JSONL. Quy ước cốc là cốc đong US cup. Chén, bát, ly chưa rõ dung tích được giữ riêng. Với củ chưa ghi cỡ, dùng khẩu phần cỡ vừa nếu có. Ví dụ 1 củ hành tây nhỏ là 70 g, cỡ vừa là 110 g, còn 1 cup hành tây thái lát là 115 g.
- Mỗi chỉ số bằng tổng `gram × hàm lượng trên 100 g / 100` của các dòng tính được. Chia tổng đó cho tổng gram được tính để xuất trên 1 g. Mẫu số chỉ gồm nguyên liệu đầu vào có đóng góp. Khối lượng thành phẩm sau nấu chưa được đo.
- Dùng giá trị SOT02 trước, kể cả số 0 có sẵn. Với nguyên liệu đã ghép USDA, lấy chỉ số còn thiếu từ `NUT_DATA`, rồi gán 0 nếu USDA cũng thiếu. FIBC là xơ thô, USDA 291 là tổng chất xơ. Các ô 0 theo giả định đều có cờ. Với nguyên liệu chỉ ghép được SOT02 còn khuyết chỉ số, CSV tổng để trống chỉ số đó. CSV theo gram cung cấp thêm trường hợp gán mọi ô còn thiếu bằng 0 và ghi rõ chỉ số bị ảnh hưởng.
- Không chia lượng ghi chung, tự chọn mã khi danh tính còn mâu thuẫn hoặc cấp khối lượng mặc định cho nguyên liệu thiếu lượng. Dòng bỏ qua có lý do trong JSONL. Tính cả công thức khi thiếu số suất vì phép tính dùng khối lượng nguyên liệu.

## Độ phủ

Tính được 7.035/35.911 dòng sau khi loại vai trò `discard`. Trong đó 926 dòng dùng USDA làm nguồn thực phẩm chính, 424 dòng dùng khối lượng khẩu phần SR28 và 102 dòng dùng quy ước mL:g. USDA Food Portions 2018 được dùng trực tiếp cho 880 dòng thuộc 761 món (530 dòng củ, 226 muỗng canh, 72 muỗng cà phê và 52 tép tỏi). Cache chưa có dòng định lượng theo cốc đong. So với trước khi thêm nguồn, số dòng và số món tính được đều giữ nguyên. Có 953 dòng dùng ít nhất một số 0 do USDA thiếu chỉ số. **1.058 món có đủ 16 kết quả trên phần đã tính** khi chỉ cho phép gán 0 trên bản ghi USDA. Nếu gán cả những ô SOT02 còn khuyết sau tra cứu thành 0, cả 2.315 món có đủ 16 số.

| Lý do bỏ dòng (mỗi dòng ghi một lý do) | Dòng |
|---|---:|
| Thiếu lượng | 19.744 |
| Thiếu hệ số cho đơn vị | 5.596 |
| Có thể đổi ra gram nhưng chưa ghép được thực phẩm | 2.655 |
| Nhiều nguyên liệu chung một dòng/lượng | 875 |
| Lượng không xác định duy nhất | 6 |

## Chạy lại và xem dữ liệu

Tải SR28 vào `data/raw/sr28asc.zip` và SR Legacy CSV 2018-04 vào `data/raw/usda_sr_legacy/sr_legacy.zip`, rồi chạy `python scripts/estimate_dishes.py`. Script kiểm SHA-256 của cả hai bản và ghi kết quả vào `build/estimate/`. [USDA SR28](https://www.ars.usda.gov/ARSUserFiles/80400535/DATA/SR/sr28/dnload/sr28asc.zip) · [USDA Food Portions trong SR Legacy CSV 2018-04](https://fdc.nal.usda.gov/fdc-datasets/FoodData_Central_sr_legacy_food_csv_2018-04.zip)

| Tệp | Nội dung |
|---|---|
| `per_gram.csv` | 2.315 món, 16 giá trị trên 1 g đã tính và các chỉ số có dùng giả định 0. Đơn vị theo SOT02 (kcal, g, mg, µg). |
| `dishes.csv` | 2.490 công thức với số dòng, khối lượng và tổng từng chất trên phần đã tính. |
| `dishes.jsonl` | Từng dòng nguyên liệu, mã nguồn, gram, cách đổi, nutrient USDA bổ sung, cờ gán 0, lý do bỏ dòng. |
| `stats.json` | Thống kê lần chạy và SHA-256 của cache công thức, USDA. |
