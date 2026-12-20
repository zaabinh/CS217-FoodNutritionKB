# Kiểm tra tính nhất quán của tập luật

`src/rulebase/` dùng ba thuật toán của BTTH3 để trả lời hai câu hỏi về `kb/rules.json`:

1. 22 luật đang có mâu thuẫn, vòng lặp hay thừa luật nào không?
2. Một luật mới có nên thêm vào không, và vì sao?

`validate_kb.py` chỉ biết luật viết đúng cú pháp. Phần này xét ý nghĩa: hai luật đúng cú pháp vẫn có thể kết luận ngược nhau.

## Chạy thử

```bash
python src/check_rules.py                                       # rà tập luật hiện tại, đối chiếu với engine
python src/check_rules.py --show                                # in thêm mọi luật dạng X → Y
python src/check_rules.py --rule examples/rules/loop.json       # thử một luật mới
```

Tệp luật mới là một object giống một phần tử trong `kb/rules.json`; chỉ bắt buộc có `phase` và `exec`. Trùng mã với luật đang có thì được hiểu là bản sửa của luật đó. Lệnh không ghi gì vào `kb/`.

| Ví dụ trong `examples/rules/` | Kết luận | Vì sao |
|---|---|---|
| `contradiction.json`: đã thích thì vẫn cho ăn dù dị ứng | Từ chối, mâu thuẫn | Cùng vế trái, R01 đã loại thực phẩm đó |
| `loop.json`: món bị loại thì loại luôn nguyên liệu | Từ chối, vòng lặp | R02 lan truyền ngược lại từ nguyên liệu lên món |
| `redundant.json`: loại món có nguyên liệu gây dị ứng | Không cần thêm | R01 rồi R02 đã suy ra điều này |
| `redundant_threshold.json`: BMI dưới 18,5 mà muốn giảm cân | Không cần thêm | R12 đã chặn từ dưới 23 |
| `accepted.json`: thực phẩm không thích thì cần xem lại | Chấp nhận | Kèm danh sách ứng viên đổi trạng thái ở 7 hồ sơ mẫu |

Các luật này chỉ để minh họa, không phải tri thức dinh dưỡng.

## Từ luật JSON sang X → Y

Ba thuật toán làm việc trên luật mệnh đề, còn luật của hệ thống có biến, ngưỡng số và ba giá trị chân lý. `translate.py` và `ruleset.py` nối hai bên:

| Trong `rules.json` | Trong bản X → Y |
|---|---|
| Mỗi nhánh của `when_any` | Một luật riêng, mã dạng `R05/recipe_unknown`. 22 luật thành 47 nhánh |
| Biến `?f`, `?a` | Một hằng đại diện mỗi concept: `food`, `allergen`. Suy ra được với hằng đại diện thì đúng với mọi thực phẩm |
| `BMI < 18,5` và `BMI < 23` | Sinh luật nền: điều kiện trước kéo theo điều kiện sau; `BMI ≥ 23` loại trừ cả hai |
| `true` / `false` / `unknown` của quan hệ | Ba giá trị loại trừ nhau |
| Trạng thái ứng viên | `rejected` và `requires_review` đều kéo theo `¬eligible_in_model` |
| R09 "không bị loại thì đủ điều kiện" | `¬rejected(x), ¬requires_review(x) → eligible_in_model(x)`, chỉ xét sau khi các luật ràng buộc đã chạy xong |
| Luật tính toán và xếp hạng | Giá trị đọc vào → giá trị tính ra, ví dụ `energy_requirement(u) → energy_target(u)` |

## Những gì được kiểm tra

Với mỗi nhánh luật r: X → Y, đặt R là các nhánh còn lại và (X)⁺ là bao đóng của X trên R.

| Phát hiện | Điều kiện | Chặn luật |
|---|---|---|
| Mâu thuẫn | ¬Y ∈ (X)⁺, xét cả từ phía luật mới lẫn từ phía luật cũ | Có |
| Vòng lặp | X ⊆ (Y)⁺, coi các dữ kiện trong X là đã có sẵn | Có |
| Không bao giờ kích hoạt | Các điều kiện trong X không thể cùng đúng | Có |
| Sai thứ tự pha | Luật đọc một giá trị trước khi luật tính ra nó chạy xong | Có |
| Không rõ luật nào thắng | Hai luật cùng ưu tiên cùng tính một giá trị, hoặc cùng xếp hạng một mục tiêu | Có |
| Luật thừa | Y ⊆ (X)⁺ | Không cần thêm |
| Không đổi kết quả | Luôn có luật khác kết luận nghiêm hơn | Không cần thêm |
| Điều kiện thừa, chu trình phụ thuộc, làm luật cũ thành thừa | Bước 4 của thuật toán tối ưu; đồ thị phụ thuộc | Chỉ nhắc |

Hai chỗ khác với BTTH3:

- **Tối ưu dùng tiêu chí `strict`**, không dùng tiêu chí trên slide. Với ví dụ slide 8, tiêu chí trên slide rút `A, C → B` thành `A → B`, nên bộ luật mới không còn tương đương bộ luật cũ. Ở đây mất tương đương nghĩa là có thể loại nhầm hoặc bỏ lọt một món.
- **Vòng lặp coi dữ kiện là có sẵn.** Luật "món bị loại thì loại nguyên liệu" cần thêm dữ kiện món dùng nguyên liệu nào. Dữ kiện đó không mất đi trong lúc suy diễn, nên hai kết luận thật sự tự chứng minh cho nhau.

## Kết quả trên tập luật hiện tại

- 22 luật, 47 nhánh: không có phát hiện nào.
- Bản X → Y cho cùng trạng thái với engine ở cả 7 hồ sơ mẫu × 795 ứng viên, mỗi hồ sơ 5.210–5.573 luật sau khi thay biến bằng dữ liệu thật. Test lặp lại việc này với 60 hồ sơ ngẫu nhiên, trong đó mọi nhánh luật ràng buộc đều kích hoạt ít nhất một lần.
- Thử với luật sinh ngẫu nhiên rồi chạy engine có và không có luật đó: luật bị báo thừa không đổi trạng thái nào, luật bị báo không bao giờ kích hoạt thì không kích hoạt lần nào.

`tests/test_rulebase.py` chạy trong CI, nên sửa `rules.json` mà gây ra một trong các lỗi trên thì PR sẽ đỏ.

## Giới hạn

- **Báo lỗi thì chắc, chấp nhận thì chưa hẳn có ích.** Một luật được chấp nhận vẫn có thể không đổi gì với dữ liệu hiện có. Vì vậy lệnh in thêm tác động lên 7 hồ sơ mẫu.
- Luật xếp hạng chỉ được kiểm tra về thứ tự và trùng mục tiêu, không kiểm tra nội dung so sánh.
- Không kiểm tra tri thức có đúng về dinh dưỡng hay không. Việc đó vẫn cần nguồn và người duyệt.

## Mã nguồn

| Tệp | Nội dung |
|---|---|
| `logic.py`, `contradiction.py`, `loop_detect.py`, `optimizer.py` | Lấy từ [CS217-RuleBase-Consistency](https://github.com/KarryChuong/CS217-RuleBase-Consistency), lần lượt do Bình, Chiều, Chương và Bảo cài đặt. Chỉ bỏ phần đọc tệp và sửa dòng import |
| `translate.py` | Đưa luật JSON về X → Y |
| `ruleset.py` | Thay biến bằng hằng đại diện, sinh luật nền giữa các ngưỡng và trạng thái |
| `checks.py` | `audit(raw)` rà tập luật, `try_rule(raw, rule)` xét luật mới |
| `compare.py` | Đối chiếu với engine, đo tác động của luật mới |
