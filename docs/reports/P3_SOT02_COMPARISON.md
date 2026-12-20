# P3 sau đổi SOT02

Cùng cache 2.490 công thức, không crawl lại. SHA-256 recipes.jsonl: `9c43152763f4cc166215cb1aaf5495488dbd8cecd88644c4d29ff35dce4c97bd`.

| Chỉ tiêu | SMILING 2013 (archive) | Việt Nam 2007 |
|---|---:|---:|
| Thực phẩm tham chiếu | 164 | 526 |
| Công thức hợp lệ | 0 | 0 |
| Món được chọn | 0 | 0 |
| Mã dùng trong món hợp lệ | 0 | 0 |
| Dòng thành phần khớp exact | 7867 | 8593 |
| Dòng bắt buộc khớp exact | 5717 | 5140 |

Exact chỉ là khớp danh tính, chưa có nghĩa đủ định lượng/phần ăn được. Vai trò đã duyệt giữ nguyên; không phân loại tự động các tên còn thiếu. Mã giữa hai phiên bản không được coi tương đương. Chỉ chuyển alias khi tên Việt trùng duy nhất, giữ state_mismatch/ambiguous và sản phẩm thương hiệu ở mức cũ. Vì vậy bảng lớn hơn không bảo đảm nhiều alias exact hơn.

| Blocker/hành động | Trước | Sau |
|---|---:|---:|
| `reject_recipe:no_required` | 2 | 2 |
| `reject_recipe:not_in_sot02` | 7822 | 8399 |
| `review_recipe:ambiguous_match` | 1643 | 1643 |
| `review_recipe:html_changed` | 5 | 5 |
| `review_recipe:missing_amount` | 2631 | 1252 |
| `review_recipe:missing_conversion` | 2483 | 3246 |
| `review_recipe:oil_absorption` | 1 | 1 |
| `review_recipe:state_mismatch` | 765 | 765 |
| `review_recipe:unclassified` | 5120 | 5120 |
| `review_recipe:unknown_servings` | 68 | 68 |
| `skip_seasoning:ambiguous_match` | 275 | 275 |
| `skip_seasoning:brand_product` | 5262 | 5262 |
| `skip_seasoning:missing_conversion` | 338 | 430 |
| `skip_seasoning:no_amount` | 1751 | 2943 |
| `skip_seasoning:not_in_sot02` | 6907 | 5604 |
| `skip_seasoning:state_mismatch` | 426 | 426 |

## Nguyên liệu chặn nhiều nhất sau đổi nguồn

| Tên | Số dòng chặn |
|---|---:|
| dầu ăn | 1572 |
| cà rốt | 474 |
| tỏi băm | 469 |
| hành tây | 467 |
| ớt sừng | 374 |
| hành tỏi băm | 283 |
| cà chua | 262 |
| hành tím băm | 260 |
| bột năng | 252 |
| trứng gà | 239 |
| ớt hiểm | 230 |
| dầu điều | 207 |
| ớt băm | 176 |
| dầu mè | 169 |
| aji-quick® bột tẩm khô chiên giòn | 167 |

## Kết luận và giới hạn

P3 vẫn BLOCKED; cải thiện số công thức hợp lệ là 0. Không nới ràng buộc để đạt quota. Tỷ lệ thải bỏ mới được lưu nhưng không tự coi mọi gram trong công thức là khối lượng mua vào; quả/củ/muỗng/mL và dầu hấp thụ vẫn cần bằng chứng riêng. Tên đồng nghĩa chưa trùng chính xác cần duyệt với mã 2007; không chạy lại các đề xuất mã 2013. FCT không cung cấp bằng chứng đầy đủ về dị ứng/diet, nên không tái dùng danh sách mã 2013 cho Food mới.

Không chạy sinh bữa/menu hay thay KB giao trong nhiệm vụ này; 0 món chưa thể đạt quota 150/120/30. Dữ liệu engine hồi quy cũ nằm trong tests/fixtures/archive, không đưa vào pipeline mới.
