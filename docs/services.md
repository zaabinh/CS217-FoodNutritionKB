# Lớp dịch vụ và hồ sơ nhập lúc chạy

Người dùng nhập hồ sơ, hệ thống tư vấn ngay mà không ghi gì vào `kb/`. Giao diện web và dòng lệnh cùng gọi lớp `src/services/`; muốn thêm REST API sau này chỉ cần một lớp gọi vào đây.

```mermaid
flowchart LR
  IN["Hồ sơ JSON"] --> P["services/profile.py<br/>kiểm tra, đổi thành Facts"]
  P -- "nhập sai" --> E["ProfileError<br/>lỗi theo từng trường"]
  P --> W["working_memory.py<br/>CSTT gốc + Facts tạm thời"]
  KB[("kb/*.json<br/>chỉ đọc")] --> W
  W --> EN["engine.py<br/>suy diễn"]
  EN --> A["services/advisor.py<br/>gợi ý và giải thích"]
  A --> MP["services/menu_planning.py<br/>lập thực đơn ba bữa"]
  MP -- "thực đơn đề xuất" --> W
```

## Chạy thử

```bash
python src/consult.py examples/profiles/milk_allergy.json
python src/consult.py examples/profiles/vegan_active.json --level menu --top 3
python src/consult.py examples/profiles/gym.json --plan
python src/consult.py examples/profiles/milk_allergy.json --explain dish_oat_milk
python src/consult.py --options
```

Để thử hồ sơ của mình, chép một tệp trong `examples/profiles/` rồi sửa. Thêm `--json` để xem đúng dữ liệu mà giao diện nhận được.

## Định dạng hồ sơ

```json
{
  "name": "Nam", "age": 21, "sex": "male", "activity": "moderate",
  "weight_kg": 60, "height_cm": 170,
  "diet": "ordinary", "goal": "build_muscle",
  "allergies": ["milk"], "avoid": [], "likes": ["shrimp_cooked"], "dislikes": []
}
```

| Trường | Bắt buộc | Giá trị |
|---|---|---|
| `age` | có | Số nguyên từ 18 |
| `sex` | có | `female`, `male`, `unspecified` (khi đó không ước tính được năng lượng) |
| `activity` | có | `low` (nhẹ: ngồi gần như cả ngày), `moderate` (trung bình: đi lại nhiều hoặc tập đều), `high` (nặng: dùng sức nhiều gần như mỗi ngày). Ba mức theo Bộ Y tế 2016; lời mô tả và ví dụ trên giao diện do nhóm viết lại |
| `diet` | có | `ordinary`, `vegetarian`, `vegan` |
| `goal` | | `none` (mặc định), `lose_weight`, `gain_weight`, `build_muscle`, `prefer_low_fat`, `prefer_fiber`, `prefer_calcium`; `prefer_protein` còn dùng được nhưng giao diện thay bằng `build_muscle` |
| `goal_priority` | | `balanced` (mặc định): món kém không quá 10% về mục tiêu (thực đơn 5%) được coi là ngang nhau, khi đó sở thích quyết định; `strict`: xếp đúng theo mục tiêu |
| `weight_kg`, `height_cm` | | Có cả hai thì năng lượng tính theo số đo của người dùng (R19), thiếu thì theo người mẫu của Bộ Y tế (R10). Bắt buộc với `lose_weight`, `gain_weight` |
| `allergies` | | Danh sách dị nguyên, `[]` hoặc `null` |
| `other_allergies` | | Dị ứng ngoài danh mục, ghi bằng chữ |
| `avoid` | | Danh sách thực phẩm cần tránh, `[]` hoặc `null`. Hiểu theo tên chung, kể cả sản phẩm làm từ nó: tránh `shrimp_cooked` là tránh mọi dạng tôm và mắm tôm |
| `likes`, `dislikes` | | Danh sách thực phẩm, cũng hiểu theo tên chung, dùng để xếp hạng |

ID được viết đầy đủ (`allergen_milk`) hoặc bỏ tiền tố (`milk`). Lựa chọn đọc từ CSTT, nên thêm dị nguyên vào `kb/` thì form tự có, không phải sửa mã.

**`[]` khác `null`.** `"allergies": []` là người dùng xác nhận không dị ứng chất nào. `null` hoặc bỏ trống là chưa khai báo, khi đó luật R05 không cho kết luận món nào là phù hợp. Dị ứng ngoài danh mục cũng bị R05 chặn, với lý do riêng. Giao diện phải hỏi rõ điều này, không được tự điền `[]`.

## Gọi từ mã

```python
from services.advisor import Advisor
from services.profile import ProfileError

advisor = Advisor()                          # nạp và kiểm tra CSTT, chỉ cần một lần
try:
    consultation = advisor.consult(data)     # suy diễn cho một hồ sơ
except ProfileError as exc:
    exc.errors                               # [{"field": "age", "message": "..."}]
```

| Lời gọi | Trả về |
|---|---|
| `advisor.options()` | Các lựa chọn cho form nhập |
| `consultation.summary()` | Mục tiêu năng lượng, `basis` (tính theo số đo của ai, kèm một câu để hiển thị), số lượng theo trạng thái, cảnh báo |
| `consultation.recommend("dish", top=5)` | `items` (đã xếp hạng, kèm lý do; `trade_off` nói rõ cái giá khi món được xếp nhờ sở thích), `excluded` (bị loại, kèm lý do), `message` khi không có gì phù hợp |
| `consultation.plan(top=3)` | Thực đơn ba bữa do máy lập: `status`, `message`, `plans` (bữa, món, khẩu phần, lý do, `notes`, các số liệu `likes`, `dislikes`, `groups`, `macros`), `diagnosis` khi không đạt. Xem [meal_planning.md](meal_planning.md) |
| `consultation.questions()`, `questions("dish_oat_milk")` | Các câu cần hỏi lại để kết luận được, kèm luật đang chờ; rỗng là không cần hỏi. Xem [backward_chaining.md](backward_chaining.md) |
| `consultation.explain("dish_oat_milk")` | Trạng thái, lý do, đường lan truyền, dữ kiện đã dùng, dinh dưỡng |

Thực đơn máy lập chỉ tồn tại trong phiên đó; muốn giải thích sâu thì gọi `consultation.planned.explain("menu_plan_1")` sau `plan()`.

Mọi kết quả đều chuyển được sang JSON. Cấp gợi ý gồm `food`, `dish`, `meal`, `menu`. Giá trị dinh dưỡng chưa biết là `null` kèm tên thực phẩm thiếu số liệu, không thay bằng 0.

## Bảo đảm bằng kiểm thử

- 7 hồ sơ mẫu trong KB, khi nhập lại qua lớp này, cho đúng trạng thái, thứ hạng và mục tiêu năng lượng như cũ.
- CSTT gốc trong bộ nhớ và các tệp `kb/*.json` không thay đổi sau khi tư vấn; hai phiên không ảnh hưởng nhau.
- 150 hồ sơ ngẫu nhiên: không gợi ý nào chứa chất dị ứng, thực phẩm cần tránh hoặc sai chế độ ăn, đối chiếu trực tiếp với dữ liệu thô.
- Thực đơn máy lập cho 120 hồ sơ ngẫu nhiên: 0 vi phạm, không lặp món trong ngày, đúng món cho từng bữa; trạng thái khớp với năng lượng thật của thực đơn.
