# Hướng dẫn phân loại thành phần công thức (đề xuất bởi model, duyệt bằng code)

Tài liệu này là prompt cố định cho sub-agent phân loại tên thành phần SOT01 (`build/unclassified*.json`).
Phiên bản hiện hành đối chiếu **BTP Việt Nam 2007** (526 mã); đề xuất ghi vào `curation/proposals/vn2007/`.
Đề xuất cũ `curation/proposals/ingredients_*.json` dùng bản hướng dẫn cho SMILING 2013 (xem lịch sử git).
Model **chỉ đề xuất** vai trò và alias SOT02; `scripts/merge_aliases.py` kiểm tra từng đề xuất trước khi ghi vào
`curation/ingredient_aliases.json`. Không đặt lượng mặc định, không tự tạo mã, không coi hỗn hợp là một nguyên liệu đơn.

## Đầu vào

- Danh sách tên: `key` (tên đã chuẩn hóa chữ thường), `count`, tối đa 3 `examples` (dòng gốc, nhóm dòng, tên món).
- Bảng SOT02 526 mã (BTP Việt Nam 2007): `build/sot02_index.json` (`foods[code].name_vi`, `name_en`, `group`,
  `sub_group`, `food_state`). Giá trị trên 100 g phần ăn được. Tên trong bảng dùng từ miền Bắc: lạc = đậu phộng,
  lợn = heo, vừng = mè, đậu phụ = đậu hũ, dứa = thơm, ngô = bắp, mỳ/mì; đối chiếu theo nghĩa, không theo chữ.

## Đầu ra: một đối tượng JSON cho mỗi `key`

```json
{"key": "đậu hũ non", "role": "required", "match": "state_mismatch", "code": null, "candidates": ["3025"],
 "edible_as_listed": false, "multi": false, "brand_product": false,
 "allergen_ids": ["allergen_soy"], "allergen_status": "complete",
 "diet_compatible": ["diet_ordinary", "diet_vegetarian", "diet_vegan"], "diet_status": "complete",
 "evidence": "đậu hũ non (silken) khác đậu phụ 3025", "confidence": 0.8}
```

### role — vai trò trong công thức (pipeline.md 4.1), không suy từ việc thiếu mã hay nằm dưới nhãn "Gia vị"

- `required`: nguyên liệu chính, phụ, và thành phần cần để tạo cấu trúc hoặc chế biến: thịt, cá, rau củ, tinh bột,
  dầu/mỡ dùng chiên-xào-phi, nước/nước dùng/nước cốt còn lại trong món, hành tím/tỏi/gừng/sả/ớt dùng làm nguyên liệu
  nấu, bột làm vỏ bánh, nước cốt dừa, sữa trong món...
- `seasoning`: thành phần điều chỉnh vị theo người ăn hoặc ăn kèm tùy ý: muối, tiêu, nước mắm, nước tương, bột ngọt,
  hạt nêm, giấm, nước cốt chanh để nêm, tương ớt, tương cà, xốt chấm, dầu hào, ngũ vị hương, rau thơm/hành lá rắc lên,
  rau sống và đồ ăn kèm dọn riêng.
- `sugar_context`: đường ăn thông thường (đường, đường cát, đường kính trắng...). Code tự quyết định: đường thắng
  caramel/nước màu hoặc món ngọt -> required; ngược lại -> seasoning.
- `discard`: phần chắc chắn bỏ đi hoặc không ăn: nước/muối để rửa, ngâm, chần rồi bỏ; đá lạnh để ngâm; lá gói, que
  xiên, giấy bạc, dụng cụ. Ghi lý do ở `evidence`.

### match, code, candidates — đối chiếu SOT02 cùng loại **và cùng trạng thái**

- `exact`: đúng **một** mã cùng thực phẩm, cùng trạng thái chế biến (sống/khô/tươi) như dòng công thức; `code` là mã đó.
  Ví dụ "đậu hũ"/"đậu phụ" -> 3025; "cà chua" -> 4005; "tỏi băm" -> 4103 (băm/cắt không đổi trạng thái);
  "hành tây" -> 4039; "gừng" -> 13003 (tươi), "bột gừng" -> 13002; "muối" -> 13005; "đậu phộng" -> 3017 (lạc hạt khô).
- `state_mismatch`: có mã cùng thực phẩm nhưng khác trạng thái: cơm chín vs gạo tẻ máy 1004, đậu phộng rang vs 3017
  (lạc hạt), đậu hũ chiên vs 3025, tôm khô 8053 vs tôm tươi 8051/8052. `code` null, `candidates` các mã gần nhất.
- `ambiguous`: hợp với nhiều mã mà không chọn chắc được (ví dụ "cá" chung chung, "thịt heo" không rõ nạc/mỡ 7016/7017/7018,
  "gạo nếp" 1001/1002, "nước mắm" 13014–13018 khi không rõ loại), `code` null, `candidates` đủ các mã.
- `not_in_sot02`: SOT02 không có thực phẩm này (ví dụ sả, nước lọc, nhiều loại cá/hải sản không có trong bảng).
  Luôn tra đủ 526 tên trước khi kết luận; không suy từ phiên bản SMILING cũ.
  `code` null. Không chọn mã "gần giống" khác loại.
- Sản phẩm thương hiệu, hỗn hợp, xốt, gia vị pha sẵn: không bao giờ `exact` (thường `not_in_sot02`), `brand_product: true`
  nếu là sản phẩm có thương hiệu/đóng gói pha sẵn.
- Nếu `confidence` < 0.8 cho một khớp, dùng `ambiguous`.

### edible_as_listed

`true` chỉ khi lượng gram ghi cho tên này chắc chắn là phần ăn được như SOT02: đậu phụ, gạo, bột, bún/phở/mì, thịt
nạc/xay/phi lê, tôm đã bóc vỏ, dầu, đường, rau củ đã ghi rõ sơ chế (gọt, nhặt) hoặc ăn được toàn bộ như cà chua.
`false` khi tên chỉ hàng nguyên con/còn xương/vỏ/hạt/gốc (gà nguyên con, cá nguyên con, tôm còn vỏ, trứng còn vỏ, trái
cây còn vỏ, rau chưa nhặt) hoặc không chắc.

### multi

`true` khi tên gộp nhiều nguyên liệu khác nhau dùng chung một lượng ("sả, hành, tỏi xay", "hành tỏi băm").

### Dị ứng và chế độ ăn (cho mọi tên, kể cả seasoning)

- `allergen_ids` ⊆ {allergen_milk, allergen_egg, allergen_soy, allergen_peanut, allergen_shellfish} (shellfish = giáp
  xác: tôm, cua, tép; không gồm nhuyễn thể).
- `allergen_status`: `complete` khi bản chất tên đã xác định đủ (muối, đường, tiêu, dầu thực vật, rau tươi, nước mắm cá,
  nước tương = đậu nành, mayonnaise có trứng, bơ = sữa); `unknown` với sản phẩm hỗn hợp/thương hiệu mà thành phần không
  suy ra chắc chắn từ tên (hạt nêm, bột chiên giòn, tương ớt, dầu hào, xốt pha sẵn).
- `diet_compatible` ⊆ {diet_ordinary, diet_vegetarian, diet_vegan}: vegetarian = lacto-ovo (có sữa, trứng; không thịt,
  cá, hải sản, mỡ/nước dùng động vật). Nước mắm, dầu hào, hạt nêm heo/gà -> chỉ diet_ordinary.
- `diet_status`: `complete` khi chắc chắn, `unknown` khi không suy ra chắc chắn từ tên.

`evidence`: một câu ngắn tiếng Việt giải thích khớp mã hoặc lý do.
