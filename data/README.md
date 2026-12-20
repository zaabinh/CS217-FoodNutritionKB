# Bộ món ăn nhập thêm

Công cụ `tools/import_dataset.py` đọc thư mục này và sinh ra `kb/facts_dataset.json`. CSTT khi nạp gồm `kb/facts.json` (nhóm soạn tay) cộng với tệp đó.

```bash
git fetch origin
python tools/import_dataset.py pull      # lấy bộ món từ nhánh knowledge-base, ghi data/dishes.json
python tools/import_dataset.py check     # kiểm tra, không ghi gì
python tools/import_dataset.py build     # kiểm tra rồi ghi kb/facts_dataset.json
```

| Tệp | Nội dung | Ai sửa |
|---|---|---|
| `dishes.json` | 492 món và số liệu dinh dưỡng, rút từ `kb/facts.json` và `curation/vdd_dishes.csv` của nhánh `knowledge-base` | Lệnh `pull` sinh ra, không sửa tay |
| `foods.json` | Mỗi nguyên liệu: tên dễ đọc, tên chung, nhóm, dị nguyên, kiểu ăn, mã USDA; `made_from` là nguyên liệu gốc khi tên không nói ra, ví dụ hạt nêm nấu từ thịt heo | Sửa tay |
| `decisions.json` | Món bỏ qua, món chỉnh lại, cách tính dòng không ghi lượng | Sửa tay |
| `usda_sr28.json` | Số liệu trích từ USDA SR28 cho các mã dùng trong `foods.json` | Lệnh `usda` sinh ra |

## Thêm món mới

1. Đưa món mới lên nhánh `knowledge-base`, rồi chạy `python tools/import_dataset.py pull`.
2. Chạy `python tools/import_dataset.py build`.
3. Nếu có dòng `[LỖI]`, công cụ chưa ghi gì. Sửa theo hướng dẫn trong thông báo rồi chạy lại:

| Thông báo | Cách sửa |
|---|---|
| `foods.json: thiếu mã 4013` | Dán dòng mẫu trong thông báo vào `foods.json`, điền chỗ `?` và **tự kiểm tra dị nguyên** |
| `'Nước cốt dừa' không có lượng và chưa có quyết định` | Thêm một dòng vào `unmeasured` của `decisions.json`: `use` để tính, `ignore` để bỏ qua kèm lý do |
| `'...' đang bị bỏ qua nhưng có thể chứa milk` | Dòng có dị nguyên thì phải dùng `use` |
| `tên món gợi ý milk nhưng nguyên liệu không có` | Dữ liệu thiếu hoặc ghép nhầm nguyên liệu; mở trang công thức để kiểm tra, rồi sửa ở `changes` hoặc cho vào `drop` |
| `tính ra 1325 kcal nhưng bảng của Viện Dinh dưỡng in 572 kcal` | Lượng nguyên liệu sai, hoặc ghép sợi khô với sợi tươi. Sửa bằng `set_g` hay `replace`; không rõ nguyên nhân thì cho vào `drop` |
| `có 2 món cùng tên` | Đổi `name` ở `changes`, hoặc cho một món vào `drop` |
| `mã sr28 ... chưa có trong usda_sr28.json` | Chạy lệnh `usda`, xem bên dưới |

4. Dòng `[XEM LẠI]` chỉ là lời nhắc, không chặn: món quá nhiều dầu, quá ít năng lượng, trùng nhau.
5. Chạy `python -m unittest discover -s tests`. Test báo lỗi nếu quên chạy `build`.

## Từ 492 món còn 408 món

`decisions.json` ghi lý do của từng món bị bỏ hoặc sửa. Các nhóm chính:

| Vấn đề trong dữ liệu gốc | Cách xử lý |
|---|---|
| Cháo trắng đổi ra gạo theo hệ số của cơm nên dư gạo 3–4 lần (7 món) | Sửa 2 món, bỏ 5 món đã có món cùng loại |
| Một món có nhiều bản gần giống nhau (phở bò chín, phở bò chín 24h, phở bò chín bình dân) | Giữ một bản |
| Thiếu nguyên liệu chính: bánh pancake không có bột, cá rim không có cá | Bỏ; cơm chiên thiếu cơm thì thêm 1 chén và ghi chú |
| Tên chỉ là giá tiền, tên quán hoặc nhãn hiệu | Bỏ hoặc đổi tên |
| Viện Dinh dưỡng tính cả đĩa rau 250–400 g, trái cây cả vỏ | Chia 2 người (`share`), hoặc đặt lại phần ăn được (`set_g`) |
| Bánh đa cua, bún riêu cua không ghi lượng cua | Thêm 20 g cua để người dị ứng giáp xác không bị gợi ý nhầm |

Với 190 món của Viện Dinh dưỡng, năng lượng hệ thống tính được so với số in trên bảng có trung vị 1,00; món nào lệch ngoài 0,7–1,4 lần thì công cụ báo lỗi.

## Số liệu lấy từ đâu

| Số liệu | Nguồn |
|---|---|
| Năng lượng, đạm, béo, bột đường, canxi | Bảng thành phần thực phẩm Việt Nam 2007; thiếu thì CSDL Viện Dinh dưỡng, rồi USDA SR28 |
| Chất xơ | Tổng chất xơ của USDA SR28. Bảng Việt Nam chỉ có xơ thô, thấp hơn tổng chất xơ nên không dùng |
| Chất béo để trống trong bảng 2007 (rau, bún) | Suy từ năng lượng của chính bảng đó |
| Món ăn | Công thức của Món Ngon Mỗi Ngày, lượng nguyên liệu cả nồi; bảng món ăn của Viện Dinh dưỡng, lượng một suất |
| Không có ở nguồn nào | Để `null`, món đó không được kết luận khi mục tiêu cần chất này |

## Giả định của nhóm

- Trang công thức không ghi lượng dầu ăn, nước mắm, nước tương, mayonnaise... thì tính **5 g mỗi phần**; bột chiên giòn (pha ướt) và bột chiên xù 15 g; bột tẩm khô 7 g, theo hướng dẫn trên nhãn là 14 g cho 200 g nguyên liệu. Các lượng này có nguồn `source_design` trong CSTT và hiện trong ghi chú của món.
- Đường, muối, tiêu, rau thơm không ghi lượng thì bỏ qua.
- Hạt nêm tính **3 g mỗi phần** (một khẩu phần trên nhãn). Nhãn Aji-ngon khuyến cáo người nhạy cảm với gluten, giáp xác, trứng, thủy sản, đậu nành, sữa, sulfit, nên món có hạt nêm bị loại với người dị ứng lúa mì, hải sản giáp xác, trứng, cá, đậu nành hoặc sữa. Các loại hạt nêm khác trong công thức được coi như Aji-ngon.
- Bột tẩm khô, bột chiên giòn và gia vị lẩu Thái Aji-Quick cũng ghi dị nguyên theo nhãn. Dòng "không dành cho người nhạy cảm với..." được hiểu là **có chứa**. Gluten xếp vào lúa mì.
- Nước chấm, nước sốt không ghi thành phần thì tính nước mắm 10 g và đường 5 g, thêm nước tương 5 g với nước sốt; muối mè 12 g; mắm tôm 10 g.
- "Dầu ăn" trong công thức được coi là dầu đậu nành hoặc hướng dương tinh luyện, không ghi dị nguyên. Người dị ứng đậu phộng hoặc mè cần tự xem nhãn chai dầu.
- Ốc, hến, trai, mực, nghêu là nhuyễn thể, không nằm trong nhóm *hải sản giáp xác* của danh mục FDA nên không bị loại khi dị ứng giáp xác.
- Dầu hào, sa tế, bột canh, tương đen, bánh phồng tôm, giò chả, pa tê, xúc xích, lạp xưởng, kem, bánh mì chưa có nhãn rõ ràng nên để dị nguyên là *chưa rõ*; luật R05 không gợi ý các món đó cho người có dị ứng.
- Khối lượng là lúc còn sống. Chưa tính hao hụt khi nấu.

## Lệnh `usda`

Chỉ cần khi thêm mã `sr28` mới. Tải `sr28asc.zip` (USDA SR28, bản ASCII), giải nén `FOOD_DES.txt` và `NUT_DATA.txt` vào `data/raw/sr28/` rồi chạy `python tools/import_dataset.py usda`. Thư mục `data/raw/` không đưa lên Git.
