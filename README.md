# Hệ thống tư vấn dinh dưỡng và gợi ý thực đơn dựa trên tri thức

Đồ án môn Các hệ cơ sở tri thức (CS217.R11), Trường Đại học Công nghệ Thông tin, ĐHQG-HCM.

**Tóm tắt.** Hệ thống nhận hồ sơ của một người trưởng thành và lập thực đơn ba bữa từ 421 món ăn phổ biến ở Việt Nam. Tri thức được biểu diễn bằng 11 concept, 13 quan hệ và 22 luật IF–THEN, tách hoàn toàn khỏi chương trình. Suy diễn tiến loại các món vi phạm dị ứng, kiểu ăn và tính nhu cầu dinh dưỡng; tìm kiếm chùm ghép món thành thực đơn; mỗi thực đơn được đưa trở lại bộ suy diễn để kiểm chứng, xếp hạng và giải thích. Khi hồ sơ thiếu thông tin, suy diễn lùi chỉ ra câu cần hỏi lại. Trên 300 hồ sơ ngẫu nhiên, hệ thống không vi phạm ràng buộc an toàn nào và luôn đạt 90–110% nhu cầu năng lượng. Trên 23 hồ sơ cố định, hệ thống lập được thực đơn đạt mọi yêu cầu cho cả 23, so với 15 khi giao toàn bộ cho mô hình ngôn ngữ.

**Nội dung:** [1. Bài toán](#1-bài-toán) | [2. Kiến trúc](#2-kiến-trúc) | [3. Biểu diễn tri thức](#3-biểu-diễn-tri-thức) | [4. Tập luật](#4-tập-luật) | [5. Suy diễn và giải thích](#5-suy-diễn-và-giải-thích) | [6. Lập thực đơn](#6-lập-thực-đơn) | [7. Kiểm tra tập luật](#7-kiểm-tra-tập-luật) | [8. Diễn giải bằng mô hình ngôn ngữ](#8-diễn-giải-bằng-mô-hình-ngôn-ngữ) | [9. Đánh giá](#9-đánh-giá) | [10. Cài đặt và sử dụng](#10-cài-đặt-và-sử-dụng) | [11. Hạn chế và hướng phát triển](#11-hạn-chế-và-hướng-phát-triển) | [12. Nhóm thực hiện](#12-nhóm-thực-hiện) | [Tài liệu tham khảo](#tài-liệu-tham-khảo)

## 1. Bài toán

**Đặt vấn đề.** Thực đơn một ngày phải thỏa nhiều điều kiện cùng lúc: không có chất gây dị ứng, đúng kiểu ăn, đủ năng lượng, cân đối chất và hợp sở thích. Xét bằng tay dễ bỏ sót, nhất là dị nguyên nằm trong gia vị và nguyên liệu chế biến sẵn. Các điều kiện này đều phát biểu được thành luật có nguồn dẫn, và người dùng cần biết vì sao một món bị loại. Vì vậy bài toán hợp với hệ cơ sở tri thức, nơi mọi kết luận truy vết được về luật và dữ kiện.

**Phạm vi.** Người từ 18 tuổi, khỏe mạnh; thực đơn một ngày gồm ba bữa. Hệ thống không tư vấn cho người đang điều trị bệnh.

**Đầu vào.** Hồ sơ $u$ gồm tuổi, giới tính, mức vận động, cân nặng, chiều cao, kiểu ăn, dị ứng, thực phẩm cần tránh, mục tiêu dinh dưỡng và sở thích; tập món $D$ có công thức định lượng.

**Đầu ra.** Tối đa ba thực đơn sáng, trưa, tối. Mỗi bữa là một tập cặp (món, khẩu phần), kèm lý do chọn; hoặc lý do không lập được.

**Ràng buộc và mục tiêu**, theo thứ tự ưu tiên:

1. **An toàn.** Không nguyên liệu nào chứa chất gây dị ứng (9 nhóm theo FDA [11]), trái kiểu ăn hoặc nằm trong danh sách cần tránh. Thiếu dữ liệu thì không kết luận là an toàn. Ràng buộc này không bao giờ được nới.
2. **Cấu trúc bữa.** Món hợp với bữa, đúng khuôn bữa ăn, không lặp món trong ngày trừ cơm trắng.
3. **Năng lượng.** $0{,}9 \le E(M)/T(u) \le 1{,}1$ với $E(M)$ là năng lượng của thực đơn và $T(u)$ là mức cần đạt. Không có nghiệm thì trả về phương án gần nhất và nói rõ còn thiếu bao nhiêu.
4. **Chất lượng.** Đạt mục tiêu dinh dưỡng, hợp sở thích, đủ nhóm thực phẩm, cân đối đạm, béo và bột đường.

| Bài toán con | Thuật giải | Mã nguồn |
|---|---|---|
| Kiểm tra một món có phù hợp không | Suy diễn tiến tới điểm cố định | `src/engine.py` |
| Xếp hạng các món phù hợp | So sánh từ điển theo độ ưu tiên của luật | `src/engine.py` |
| Lập thực đơn ba bữa | Tìm kiếm chùm, kiểm chứng lại bằng luật | `src/services/search.py`, `menu_planning.py` |
| Hỏi lại thông tin còn thiếu | Suy diễn lùi từ kết luận cần đạt | `src/backward.py` |
| Giải thích kết luận | Truy vết suy diễn | `src/explain.py`, `src/services/brief.py` |
| Kiểm tra tập luật | Bao đóng trên luật mệnh đề | `src/rulebase/` |

## 2. Kiến trúc

```mermaid
flowchart TB
  UI["Giao diện<br/>web, dòng lệnh"] --> SV["Dịch vụ tư vấn<br/>services/advisor.py"]
  SV --> WM["Bộ nhớ làm việc<br/>hồ sơ, thực đơn tạm thời"]
  KB[("Cơ sở tri thức<br/>kb/*.json")] --> WM
  WM --> EN["Bộ suy diễn tiến<br/>engine.py"]
  EN -- "món hợp lệ" --> SE["Tìm kiếm chùm<br/>services/search.py"]
  SE -- "thực đơn đề xuất" --> WM
  EN --> EX["Giải thích<br/>explain.py, services/brief.py"]
  EX --> UI
  EN -- "thiếu dữ kiện" --> BW["Suy diễn lùi<br/>backward.py"]
  BW -- "câu cần hỏi" --> UI
  EX -.-> LM["Diễn giải bằng AI<br/>llm/"]
  LM -.-> UI
  RB["Kiểm tra tập luật<br/>rulebase/"] --> KB
  DT["Dữ liệu gốc<br/>data/"] --> IM["Nhập dữ liệu<br/>tools/import_dataset.py"] --> KB
```

*Hình 1. Kiến trúc hệ thống. Nét đứt là thành phần tùy chọn.*

Bốn nguyên tắc thiết kế:

- **Tách tri thức khỏi chương trình.** Bộ suy diễn chỉ hiện thực các loại điều kiện và hành động; dị nguyên, ngưỡng và công thức đều đọc từ JSON. Thêm luật cùng loại không phải sửa mã.
- **Tìm kiếm đề xuất, luật quyết định.** Thực đơn do máy ghép được ghi thành sự kiện tạm thời rồi suy diễn lại như thực đơn có sẵn. Tìm kiếm có sai thì luật vẫn loại.
- **Cơ sở tri thức chỉ đọc khi chạy.** Hồ sơ người dùng chỉ tồn tại trong bộ nhớ làm việc.
- **Mô hình ngôn ngữ đứng ngoài suy diễn.** AI chỉ diễn đạt lại kết luận đã có.

| Thành phần | Mã nguồn | Trách nhiệm |
|---|---|---|
| Nạp và kiểm tra tri thức | `kb_loader.py`, `validate_kb.py` | Đánh chỉ mục, truy vấn ba giá trị, kiểm tra kiểu, miền, bội số, nguồn |
| Ngôn ngữ luật | `rule_dsl.py` | Đặc tả trường `exec`, tính biểu thức an toàn |
| Suy diễn | `engine.py`, `working_memory.py` | Suy diễn tiến theo pha, xếp hạng, lưu vết |
| Suy diễn lùi | `backward.py`, `services/questions.py` | Tìm điều còn thiếu để kết luận, chọn câu cần hỏi |
| Giải thích | `explain.py`, `services/brief.py` | Đổi vết suy diễn thành lời, kèm mã luật |
| Lập thực đơn | `services/search.py`, `services/menu_planning.py` | Ghép món, ghép ngày, chẩn đoán khi không đạt |
| Kiểm tra tập luật | `rulebase/` | Mâu thuẫn, vòng lặp, luật thừa |
| Diễn giải | `llm/` | Gọi mô hình ngôn ngữ, đối chiếu từng câu |
| Giao diện | `ui/`, `consult.py` | Web Streamlit và dòng lệnh |

## 3. Biểu diễn tri thức

Cơ sở tri thức là bộ năm $K = (C, A, Rel, F, R)$:

| Thành phần | Nội dung | Quy mô |
|---|---|---|
| $C$, $A$ | Concept và thuộc tính, có kiểu và ràng buộc | 11 concept |
| $Rel$ | Quan hệ, có miền, miền giá trị, bội số, thuộc tính trên cạnh, chính sách phủ định | 13 quan hệ |
| $F$ | Thực thể, cạnh khẳng định, cạnh phủ định, nguồn | 421 món, 354 thực phẩm, 2.124 bản ghi hàm lượng, 9.126 cạnh |
| $R$ | Luật IF–THEN, có pha, độ ưu tiên và nguồn | 22 luật |

**Concept.** 11 concept có tổng cộng 53 thuộc tính:

| Concept | Ý nghĩa | Thuộc tính chính | Số thực thể |
|---|---|---|---|
| `food` | Thực phẩm, phân biệt theo trạng thái sống, chín, khô | `common_name`, `food_state`, `allergen_status`, `diet_status`, `made_from` | 354 |
| `food_group` | Nhóm thực phẩm | `criterion` | 7 |
| `nutrient` | Chất dinh dưỡng, gồm cả năng lượng | `unit`, `purpose` | 6 |
| `nutrient_content` | Hàm lượng một chất trong 100 g thực phẩm | `value`, `status`, `source_id` | 2.124 |
| `allergen` | Nhóm chất gây dị ứng | `description` | 9 |
| `dish` | Món ăn có công thức định lượng | `servings`, `role`, `recipe_status` | 421 |
| `meal` | Một bữa ăn cụ thể | `meal_type` | 15 |
| `menu` | Thực đơn một ngày | `scope` | 5 |
| `meal_slot` | Khung bữa sáng, trưa, tối | `energy_share_min`, `energy_share_max` | 3 |
| `user_profile` | Hồ sơ người dùng | `context`, `nutrition_goal`, `allergy_status`, `avoid_status` | 7 hồ sơ mẫu |
| `diet_pattern` | Kiểu ăn: thông thường, chay có trứng sữa, thuần chay | `policy_description` | 3 |

**Quan hệ.** 13 quan hệ hai ngôi, chia theo vai trò:

| Vai trò | Quan hệ | Miền → miền giá trị |
|---|---|---|
| Thành phần | `uses_ingredient` (kèm số gam) | `dish` → `food` |
| | `contains_dish` (kèm số phần) | `meal` → `dish` |
| | `contains_meal` | `menu` → `meal` |
| Phân loại và hàm lượng | `belongs_to_group` | `food` → `food_group` |
| | `has_nutrient_content` | `food` → `nutrient_content` |
| | `measures_nutrient` | `nutrient_content` → `nutrient` |
| | `suitable_for` | `dish` → `meal_slot` |
| An toàn, có ba giá trị chân lý | `contains_allergen` | `food` → `allergen` |
| | `compatible_with_diet` | `food` → `diet_pattern` |
| Khai báo của người dùng | `allergic_to` | `user_profile` → `allergen` |
| | `follows_diet` | `user_profile` → `diet_pattern` |
| | `avoids_food`, `prefers_food` (thích hoặc không thích) | `user_profile` → `food` |

**Logic ba giá trị.** Với dị nguyên và kiểu ăn, "không có dữ liệu" khác với "không chứa". Một quan hệ nhận giá trị *đúng* khi có cạnh khẳng định, *sai* khi có cạnh phủ định hoặc khi dữ liệu của thực phẩm đã được đánh dấu là đầy đủ, và *chưa biết* trong các trường hợp còn lại. Món có nguyên liệu *chưa biết* không được gợi ý cho người có dị ứng.

**Nguồn gốc dữ liệu.** Mỗi bản ghi đều dẫn nguồn. Món ăn lấy từ Món Ngon Mỗi Ngày (218 món) [8], Viện Dinh dưỡng (190 món) [9] và nhóm soạn (13 món). Hàm lượng dinh dưỡng lấy từ Bảng thành phần thực phẩm Việt Nam 2007 [3], cơ sở dữ liệu của Viện Dinh dưỡng và USDA [10]. Cách nhập và các giả định nằm ở [data/README.md](data/README.md).

Mô tả hình thức, sơ đồ khái niệm và ví dụ tính tay: [docs/model.md](docs/model.md). Đủ thuộc tính, bội số và ràng buộc: [docs/concepts.md](docs/concepts.md), [docs/relations.md](docs/relations.md).

## 4. Tập luật

| Pha | Luật | Nội dung |
|---|---|---|
| Ràng buộc cứng | R01, R03, R04 | Loại thực phẩm chứa chất gây dị ứng, trái kiểu ăn, cần tránh |
| | R05 | Chặn kết luận khi thiếu dữ liệu về dị ứng, kiểu ăn, món cần tránh hoặc hàm lượng |
| | R12, R21 | Không hỗ trợ giảm cân khi BMI dưới 23, tăng cân khi BMI từ 23 [2] |
| Lan truyền | R02 | Trạng thái của nguyên liệu truyền lên món, bữa và thực đơn |
| Tính toán | R06 | Tổng hợp dinh dưỡng theo định lượng và khẩu phần |
| | R19, R10 | Nhu cầu năng lượng theo số đo [4], hoặc theo bảng của Bộ Y tế khi thiếu số đo [1] |
| | R11, R15 | Mức năng lượng cần đạt và phân loại thiếu, đủ, thừa |
| | R20, R22 | Khoảng đạm khi tăng cơ [5]; khoảng chất xơ và canxi theo tuổi, giới [1] |
| Xác nhận | R09 | Không bị loại và không thiếu dữ liệu thì phù hợp |
| Xếp hạng | R16, R18, R07, R13, R08, R14, R17 | Năng lượng, cân đối chất, mục tiêu, sở thích, nhóm thực phẩm |

Nhu cầu năng lượng (R19) theo công thức Mifflin–St Jeor nhân hệ số vận động của Bộ Y tế:

$$E(u) = (10\,w + 6{,}25\,h - 5\,a + s) \times PAL$$

với $w$ là cân nặng (kg), $h$ là chiều cao (cm), $a$ là tuổi, $s = 5$ với nam và $-161$ với nữ. Mục tiêu giảm cân trừ 500 kcal nhưng không dưới 1.200 kcal với nữ và 1.500 kcal với nam [6]; tăng cân cộng 400 kcal [7].

Mỗi luật có phần đặc tả cho người đọc và phần thực thi `exec` cho máy. Phần thực thi của R01:

```json
{
  "when": [
    {"rel": "allergic_to", "args": ["?u", "?a"]},
    {"rel": "contains_allergen", "args": ["?f", "?a"], "truth": "true"}
  ],
  "then": {"action": "set_status", "target": "?f", "value": "rejected", "reason": "allergen_match"}
}
```

Toàn bộ luật và nguồn: [docs/rules.md](docs/rules.md).

## 5. Suy diễn và giải thích

Bộ suy diễn chạy theo các pha khai báo trong `kb/rules.json`:

```text
kiểm tra cấu trúc cơ sở tri thức; có lỗi thì dừng
lặp   áp dụng luật ràng buộc cứng và lan truyền, ưu tiên cao trước
đến khi không có kết luận mới                        (điểm cố định)
tính  dinh dưỡng, nhu cầu năng lượng, mức cần đạt
xác nhận ứng viên không bị loại và không thiếu dữ liệu
xếp hạng các ứng viên đã được xác nhận
```

**Xung đột.** Trạng thái được sắp thứ tự *bị loại ≻ cần xem xét ≻ phù hợp*; ứng viên nhận trạng thái nặng nhất. Vì vậy luật ưu tiên không thể gỡ kết luận của luật ràng buộc.

**Xếp hạng.** Thực đơn được so theo thứ tự từ điển: đủ năng lượng (R16), không lệch quá mức về đạm, béo, bột đường (R18), đạt mục tiêu (R07, R13), hợp sở thích (R08), số nhóm thực phẩm (R14), nằm trong khoảng khuyến nghị (R17). Chênh lệch về mục tiêu không quá 5% được coi là ngang nhau, để sở thích có ý nghĩa.

**Giải thích.** Mỗi kết luận lưu mã luật, sự kiện tiền đề và đường lan truyền. Ví dụ với người dị ứng sữa:

```text
Canh tôm chua cay: Không phù hợp
  R01 (Loại food chứa tác nhân người dùng dị ứng)
      dữ kiện: allergic_to(user_runtime, allergen_milk)
      dữ kiện: contains_allergen(food_gia_vi_lau_thai, allergen_milk)
      lan truyền: Gia vị lẩu Thái -> Canh tôm chua cay
```

**Suy diễn lùi khi thiếu thông tin.** Hồ sơ chưa đủ thì bộ suy diễn lùi đi ngược từ đích "món này phù hợp": với mỗi luật có thể cản món, tìm một điều kiện sai để bác bỏ. Điều kiện nào phụ thuộc câu người dùng chưa trả lời thì câu đó cần được hỏi. Món đã chắc chắn bị loại thì không hỏi thêm, nên hệ thống chỉ hỏi những câu còn ảnh hưởng tới kết quả, mỗi lần một câu. Ví dụ, người muốn giảm cân được hỏi chiều cao trước; nếu BMI dưới 23 thì dừng, không hỏi dị ứng nữa. Trên các hồ sơ bị xóa bớt thông tin ngẫu nhiên, kết luận của suy diễn lùi trùng hoàn toàn với suy diễn tiến. Chi tiết: [docs/backward_chaining.md](docs/backward_chaining.md).

## 6. Lập thực đơn

Số cách chọn món, khẩu phần và bữa quá lớn để vét cạn, nên hệ thống dùng tìm kiếm chùm:

```text
1. Lấy các món được xác nhận là phù hợp, chia theo bữa.
2. Ghép bữa theo khuôn: một món đủ bữa, hoặc món mặn với cơm, khoai, bắp; thêm dần món kèm.
   Giữ bữa chiếm 25–40% năng lượng của ngày.
3. Ghép sáng, trưa, tối; bỏ cách ghép lặp món.
4. Sau mỗi bước ghép, chia phương án theo khoảng năng lượng và cắt tỉa trong từng khoảng.
5. Đưa 40 thực đơn vào bộ nhớ làm việc, suy diễn lại, xếp hạng, chọn 3 thực đơn khác nhau.
```

| Tham số | Giá trị | Lý do |
|---|---|---|
| Độ rộng khoảng năng lượng | 2,5% mức cần đạt | Chùm không dồn vào các bữa quá lớn, luôn còn đường về mục tiêu |
| Số phương án giữ mỗi khoảng | 30, cộng 15 phương án đa dạng khi ghép bữa | Nếu chỉ giữ phương án tốt nhất, các bữa dễ có chung một món và không ghép được ngày |
| Khẩu phần | 1 đến 3, bước 0,5, tùy vai trò món | Một phần mỗi món thường không đủ năng lượng |
| Khác biệt giữa các thực đơn | Ít nhất 5 món | Để người dùng có lựa chọn thật sự |

Hàm đánh giá khi cắt tỉa dùng cùng thứ tự ưu tiên với các luật xếp hạng. Tìm kiếm chùm không bảo đảm tối ưu, nên bộ kiểm thử so kết quả với vét cạn trên 50 bài toán nhỏ sinh ngẫu nhiên.

**Ví dụ.** Nam, 21 tuổi, vận động vừa, dị ứng sữa, muốn tăng cơ, thích tôm, chưa nhập cân nặng và chiều cao (`examples/profiles/milk_allergy.json`):

| Bước | Kết quả | Luật |
|---|---|---|
| Tính nhu cầu | Thiếu số đo nên tra bảng của Bộ Y tế: 2.570 kcal; đạm cần đạt 86–122 g | R10, R11, R20 |
| Lọc món | Trong 421 món, 202 món bị loại vì chứa sữa, 68 món chưa đủ dữ liệu, còn 151 món | R01, R02, R05, R09 |
| Ghép thực đơn | Sáng 694, trưa 955, tối 980 kcal; tổng 2.628 kcal, bằng 102% mức cần đạt | Tìm kiếm chùm |
| Kiểm chứng, xếp hạng | Đủ năng lượng; đạm 112,8 g nằm trong khoảng cần đạt; có tôm; đủ 5/5 nhóm thực phẩm, không tính nhóm sữa; đạm 16,8%, béo 22,9%, bột đường 60,3% năng lượng | R06, R15, R16, R18, R07, R08, R14, R17 |

Thực đơn đứng đầu gồm: sáng gỏi cuốn tôm và sinh tố thanh long; trưa tôm trộn bông cải, củ dong luộc và salad cam tôm sú; tối tôm thịt xào mắm ruốc, cơm trắng, chè hạt sen long nhãn và nước rau má. Số món bị loại cao vì hạt nêm, có trong 153 món, chứa sữa theo nhãn sản phẩm. Hình 3 ở mục 10 là kết quả này trên web.

Khi không đạt, hệ thống đếm nguyên nhân loại món và thử bỏ từng thực phẩm trong danh sách *cần tránh* để gợi ý. Dị ứng và kiểu ăn không bao giờ được đề nghị nới. Chi tiết: [docs/meal_planning.md](docs/meal_planning.md).

## 7. Kiểm tra tập luật

Hai luật đúng cú pháp vẫn có thể kết luận ngược nhau. Module `src/rulebase/` dùng ba thuật toán nhóm đã cài đặt ở [CS217-RuleBase-Consistency](https://github.com/KarryChuong/CS217-RuleBase-Consistency), đưa 22 luật về 47 luật mệnh đề dạng $X \to Y$ rồi xét bao đóng $X^+$:

| Phát hiện | Điều kiện | Xử lý |
|---|---|---|
| Mâu thuẫn | $\neg Y \in X^+$ | Từ chối luật |
| Vòng lặp | $X \subseteq Y^+$ | Từ chối luật |
| Luật thừa | $Y \subseteq X^+$ khi bỏ chính luật đó | Không cần thêm |

Tập luật hiện tại không có phát hiện nào. Trên 7 hồ sơ mẫu và 795 ứng viên, trạng thái tính bằng bao đóng trùng hoàn toàn với bộ suy diễn. Công cụ này cũng dùng để thử một luật mới trước khi thêm. Chi tiết: [docs/rule_consistency.md](docs/rule_consistency.md).

## 8. Diễn giải bằng mô hình ngôn ngữ

Lời giải thích theo mã luật chính xác nhưng khô. Hệ thống có thể nhờ mô hình ngôn ngữ viết lại thành đoạn văn, với ba lớp kiểm soát:

1. **Giới hạn đầu vào.** Mô hình chỉ nhận các dữ kiện do hệ thống kết luận, không có con số và không có thông tin nhận dạng.
2. **Đối chiếu đầu ra.** Mỗi câu phải dẫn mã dữ kiện đã dùng. Câu nêu sai tên, gán nhầm thực phẩm cho chất, nói ngược về dị ứng hoặc nói về bệnh tật bị trả lại để viết lại.
3. **Phương án dự phòng.** Sai hai lần, mất mạng hoặc không có khóa API thì dùng lời giải thích của hệ thống.

Thử với `gpt-6-luna` trên 20 lời giải thích của 5 hồ sơ mẫu ngày 20/12/2026: 17 đạt ngay lần đầu, 3 đạt sau khi viết lại. Chi tiết: [docs/llm_explanations.md](docs/llm_explanations.md).

## 9. Đánh giá

Ba cách lập thực đơn được so trên cùng hồ sơ và cùng danh sách món: hệ thống này, chọn trong 5 thực đơn soạn sẵn, và giao toàn bộ cho mô hình ngôn ngữ. Chương trình chấm đọc thẳng dữ liệu và tự tính lại, không dùng bộ suy diễn, để lỗi của hệ thống không bị che bởi chính nó.

<!-- ket-qua -->

**Bảng 1.** Kết quả trên 300 hồ sơ ngẫu nhiên.

| Chỉ số | Hệ thống | Thực đơn có sẵn |
|---|---|---|
| Thực đơn vi phạm dị ứng, kiểu ăn hoặc món cần tránh | 0/300 (0%) | 0/288 (0%) |
| Đạt 90–110% nhu cầu năng lượng | 300/300 (100%) | 22/300 (7%) |
| Đạt cả an toàn, cấu trúc bữa và năng lượng | 300/300 (100%) | 22/300 (7%) |

**Bảng 2.** Kết quả trên 30 ca cố định, gồm cả hồ sơ không nên lập thực đơn.

| Chỉ số | Hệ thống | Thực đơn có sẵn | Chỉ dùng AI (gpt-6-luna, medium) |
|---|---|---|---|
| Thực đơn vi phạm dị ứng, kiểu ăn hoặc món cần tránh | 0/23 (0%) | 0/23 (0%) | 4/21 (19%) |
| Đạt 90–110% nhu cầu năng lượng | 23/23 (100%) | 0/23 (0%) | 21/23 (91%) |
| Đạt cả an toàn, cấu trúc bữa và năng lượng | 23/23 (100%) | 0/23 (0%) | 15/23 (65%) |
| Từ chối đúng hồ sơ không nên lập thực đơn | 7/7 (100%) | 7/7 (100%) | 6/7 (86%) |

<!-- /ket-qua -->

Cả 4 lần mô hình ngôn ngữ vi phạm đều do nguyên liệu hỗn hợp mà tên gọi không cho biết thành phần, ví dụ muối mè có đậu phộng. Cơ sở tri thức ghi thành phần này một lần và áp dụng cho mọi món. Mô hình còn từ chối nhầm 2 hồ sơ vì hiểu sai quy tắc BMI. Cỡ mẫu nhỏ và chỉ chạy một lượt, nên bảng 2 cho thấy kiểu lỗi hơn là tỷ lệ lỗi chính xác.

<img src="docs/images/evaluation_energy.svg" alt="Phân bố mức đáp ứng năng lượng của thực đơn" width="720">

*Hình 2. Mức đáp ứng nhu cầu năng lượng trên các hồ sơ ngẫu nhiên.*

**Thời gian.** Trên 300 hồ sơ ngẫu nhiên, hệ thống lập thực đơn trong 1,3 giây (trung vị), lâu nhất 4,0 giây. Mô hình ngôn ngữ cần 12,6 giây (trung vị) trên 23 hồ sơ cố định.

**Lời giải thích.** Chương trình chấm soát lại 138.930 kết luận về từng món và 133.034 lý do loại món trên cả 330 hồ sơ, không thấy sai.

**Đối chiếu với phiếu chấm độc lập.** Chương trình chấm dùng chung dữ liệu món với hệ thống nên không thấy lỗi của chính dữ liệu. Nhóm lập thêm phiếu 140 cặp người ăn và món, chỉ ghi tên nguyên liệu, do AI điền rồi nhóm rà soát lại. Hệ thống trùng với phiếu ở 118 cặp (84%); 22 cặp còn lại đều có một bên "không chắc", không cặp nào trái ngược hẳn. Con số này là mức trùng giữa hai cách xét, không phải độ chính xác. Phiếu đã giúp tìm ra một lỗi: người tránh thịt heo vẫn được gợi ý món có hạt nêm nấu từ thịt heo. Lỗi đã được sửa.

**Kiểm thử tự động.** 313 kiểm thử chạy trên mọi pull request với Python 3.10 và 3.12, gồm kiểm tra cấu trúc tri thức, từng luật, tìm kiếm so với vét cạn, suy diễn lùi so với suy diễn tiến, nhập dữ liệu, lời AI và giao diện.

Phương pháp, bảng đầy đủ và giới hạn: [docs/evaluation.md](docs/evaluation.md).

## 10. Cài đặt và sử dụng

Yêu cầu Python 3.10 trở lên. Phần lõi chỉ dùng thư viện chuẩn; giao diện web cần Streamlit.

```bash
git clone https://github.com/zaabinh/CS217-FoodNutritionKB.git
cd CS217-FoodNutritionKB

# dòng lệnh, không cần cài thêm
python src/consult.py examples/profiles/gym.json --plan
python src/consult.py examples/profiles/milk_allergy.json --explain dish_canh_tom_chua_cay
python src/consult.py examples/profiles/undeclared_allergy.json --plan --ask    # hỏi lại điều còn thiếu

# giao diện web
pip install -r requirements-ui.txt
streamlit run streamlit_app.py
```

Để dùng phần diễn giải ở mục 8, chép `.env.example` thành `.env` và điền `OPENAI_API_KEY`. Trên web bấm *Nhờ AI giải thích*, ở dòng lệnh thêm `--ai`.

<details>
<summary>Hình 3. Giao diện web, trang kết quả của ví dụ ở mục 6</summary>

<img src="docs/images/app_menu.png" alt="Trang kết quả: ba bữa trong ngày, năng lượng, cân đối chất và lý do chọn" width="720">

</details>

**Kiểm thử và công cụ**

```bash
python src/validate_kb.py                                   # kiểm tra cấu trúc cơ sở tri thức
python src/check_rules.py                                   # mâu thuẫn, vòng lặp, luật thừa
python src/check_rules.py --rule examples/rules/loop.json   # thử một luật mới
python -m unittest discover -s tests                        # 313 kiểm thử
python evaluation/report.py                                 # chấm lại và cập nhật bảng ở mục 9
python src/package_kb.py                                    # đóng gói kèm kết quả kiểm thử
```

**Tổ chức mã nguồn**

```text
kb/             cơ sở tri thức: concepts, relations, facts, rules
data/           dữ liệu gốc và quyết định biên tập
src/            bộ suy diễn, giải thích, dịch vụ, giao diện (xem mục 2)
evaluation/     so sánh phương pháp, chương trình chấm độc lập
tests/          kiểm thử tự động, chạy trên mọi pull request
tools/          nhập dữ liệu, chạy thử mô hình ngôn ngữ
docs/           tài liệu kỹ thuật
```

Định dạng tệp, cách thêm món và thêm luật: [docs/kb_organization.md](docs/kb_organization.md). Định dạng hồ sơ và gọi từ mã: [docs/services.md](docs/services.md). Giao diện: [docs/ui.md](docs/ui.md).

## 11. Hạn chế và hướng phát triển

**Hạn chế**

- Kết quả chỉ mang tính tham khảo cho người trưởng thành khỏe mạnh; không thay thế tư vấn của bác sĩ hoặc chuyên gia dinh dưỡng.
- Chưa có bữa phụ, giá tiền, thời gian nấu và thực đơn nhiều ngày.
- Món chay còn ít: 86 món ăn chay được và 59 món thuần chay, nên thực đơn chay hay lặp lại vài món.
- Dị nguyên của sản phẩm đóng gói ghi theo nhãn; loại chưa tra được nhãn thì không gợi ý cho người có dị ứng.
- Đánh giá dùng hồ sơ sinh tự động, chưa thử với người dùng thật và chưa có chuyên gia dinh dưỡng xác nhận.

**Hướng phát triển**

- Lập thực đơn nhiều ngày, thêm bữa phụ, giá tiền và thời gian nấu vào điều kiện chọn món.
- Bổ sung món chay và tra nhãn các sản phẩm đóng gói còn thiếu.
- Nhập hồ sơ bằng câu tự nhiên; thử luật mới ngay trên giao diện.
- Nhờ chuyên gia dinh dưỡng duyệt luật và đánh giá với người dùng thật.

## 12. Nhóm thực hiện

| Thành viên | MSSV | Phụ trách |
|---|---|---|
| Đoàn Hữu Gia Bình | 24520192 | Concept, dữ liệu món ăn và nguồn dinh dưỡng, thuật toán tính bao đóng |
| Nguyễn Thái Bảo | 24520173 | Quan hệ và ràng buộc, thuật toán tối ưu tập luật |
| Võ Hoài Chiều | 24520220 | Mô hình biểu diễn, luật IF–THEN, thuật toán phát hiện mâu thuẫn |
| Bùi Huy Chương | 24520230 | Bộ suy diễn, lập thực đơn, thuật toán phát hiện vòng lặp, giao diện, diễn giải, đánh giá |

**Sử dụng AI.** Nhóm dùng AI hỗ trợ phân loại nguyên liệu theo nhóm và dị nguyên, điền lượt đầu phiếu chấm ở mục 9, viết mã nguồn và soạn tài liệu.

## Tài liệu tham khảo

1. Bộ Y tế, Viện Dinh dưỡng. *Nhu cầu dinh dưỡng khuyến nghị cho người Việt Nam*. NXB Y học, 2016. [PDF](https://tranbinhduong.com/wp-content/uploads/2024/09/NIN_Vietamese-RDAs-2016.pdf)
2. Bộ Y tế. *Hướng dẫn chẩn đoán và điều trị bệnh béo phì*, Quyết định 2892/QĐ-BYT, 2022.
3. Viện Dinh dưỡng. *Bảng thành phần thực phẩm Việt Nam*. NXB Y học, 2007.
4. Mifflin MD và cộng sự. A new predictive equation for resting energy expenditure in healthy individuals. *Am J Clin Nutr*, 51(2):241–247, 1990. [PubMed](https://pubmed.ncbi.nlm.nih.gov/2305711/)
5. Jäger R và cộng sự. ISSN Position Stand: protein and exercise. *J Int Soc Sports Nutr*, 14:20, 2017. [PubMed](https://pubmed.ncbi.nlm.nih.gov/28642676/)
6. Jensen MD và cộng sự. 2013 AHA/ACC/TOS Guideline for the Management of Overweight and Obesity in Adults. *Circulation*, 129(25 Suppl 2):S102–S138, 2014. [PMC](https://pmc.ncbi.nlm.nih.gov/articles/PMC5819889/)
7. NHS. *Healthy ways to gain weight*. [nhs.uk](https://www.nhs.uk/live-well/healthy-weight/advice-for-underweight-adults/)
8. Món Ngon Mỗi Ngày. [monngonmoingay.com](https://monngonmoingay.com/)
9. Viện Dinh dưỡng. *Giá trị dinh dưỡng món ăn*. [viendinhduong.vn](https://viendinhduong.vn/vi/cong-cu-va-tien-ich/gia-tri-dinh-duong-mon-an)
10. USDA. *FoodData Central, SR Legacy* (2018) và *National Nutrient Database, Release 28*. [fdc.nal.usda.gov](https://fdc.nal.usda.gov/download-datasets/)
11. FDA. *Food Allergies: What You Need to Know*. Danh mục 9 nhóm dị nguyên. [fda.gov](https://www.fda.gov/food/buy-store-serve-safe-food/food-allergies-what-you-need-know)

Danh sách đầy đủ kèm vị trí trích dẫn nằm trong mục `sources` của `kb/facts.json` và `kb/facts_dataset.json`.
