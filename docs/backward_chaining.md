# Suy diễn lùi và hỏi lại thông tin thiếu

Khi hồ sơ thiếu một dữ kiện, suy diễn tiến chỉ nói được "cần xem xét". `src/backward.py` trả lời câu tiếp theo: **còn phải biết điều gì để kết luận được, và hỏi câu nào trước?**

```bash
python src/consult.py examples/profiles/undeclared_allergy.json --plan --ask      # hỏi rồi mới lập thực đơn
python src/consult.py examples/profiles/undeclared_allergy.json --explain dish_canh_tom_chua_cay --ask
```

Trên web, câu hỏi hiện ngay ở trang kết quả, trả lời xong thì hệ thống suy diễn lại.

## Đi ngược từ đích

Đích là `eligible_in_model(x)` với một món x.

1. Theo R09, x phù hợp khi không luật nào kết luận `rejected` hay `requires_review` cho x.
2. Theo R02, trạng thái truyền từ nguyên liệu lên món. Đích con vì vậy là chính x và từng nguyên liệu của x.
3. Với mỗi nhánh luật kết luận hai trạng thái trên, tìm một điều kiện sai để bác bỏ nhánh đó.

Mỗi điều kiện có ba khả năng: đúng, sai, hoặc **để ngỏ** vì phụ thuộc câu người dùng chưa trả lời.

| Nhánh luật | Kết quả |
|---|---|
| Có ít nhất một điều kiện sai | Bị bác bỏ, không cản món x |
| Mọi điều kiện đều đúng | Cản món x chắc chắn |
| Còn lại | Để ngỏ; các câu chưa trả lời trong nhánh là câu cần hỏi |

Gộp các nhánh lại, món x thuộc một trong ba loại:

| Loại | Nghĩa | Có hỏi không |
|---|---|---|
| Chứng minh được | Mọi nhánh bị bác bỏ | Không |
| Bị bác bỏ | Có nhánh chắc chắn cản, dù trả lời thế nào | Không, hỏi cũng vô ích |
| Để ngỏ | Còn lại | Có |

Ví dụ, người thuần chay chưa khai dị ứng: 362 trong 421 món đã bị bác bỏ vì kiểu ăn, nên câu hỏi dị ứng chỉ phục vụ 59 món còn lại.

## Hỏi gì và theo thứ tự nào

Những điều được phép hỏi là tri thức, nằm ở mục `questions` của `kb/rules.json`:

```json
{"field": "allergies", "attr": "allergy_status", "unanswered": {"op": "eq", "value": "unknown"},
 "relation": "allergic_to", "text": "Bạn có dị ứng chất nào không?"}
```

`attr` là thuộc tính của hồ sơ, `unanswered` cho biết khi nào coi là chưa trả lời, `relation` là quan hệ mà câu trả lời sẽ bổ sung. Bộ suy diễn lùi không biết trước luật nào cần câu nào; thêm một luật mới dùng các thuộc tính này thì câu hỏi tự xuất hiện.

**Mỗi lần chỉ hỏi một câu, trả lời xong thì suy diễn lại.** Câu có thể khép lại cả bài toán đứng trước. Người muốn giảm cân được hỏi chiều cao trước: nếu BMI dưới 23 thì R12 cản mọi món, và các câu về dị ứng không còn cần nữa.

| Hồ sơ | Câu được hỏi |
|---|---|
| Không có mục tiêu cân nặng, chưa nhập số đo | Không hỏi gì, dùng người mẫu của Bộ Y tế |
| Giảm cân, thiếu chiều cao, dị ứng và món cần tránh | Chiều cao; BMI dưới 23 thì dừng, từ 23 thì hỏi tiếp hai câu |
| Dị ứng chất ngoài danh mục | Không hỏi, vì không câu trả lời nào giúp kết luận được |

Trong 7 ca phải từ chối của [phần đánh giá](evaluation.md), 4 ca có thể tiếp tục sau khi hỏi từ 1 đến 3 câu. Ba ca còn lại không hỏi, vì nguyên nhân là BMI hoặc dị ứng chưa có dữ liệu.

## Khi người dùng thật sự chưa chắc

Hỏi lại cùng một câu không giúp gì cho người chưa biết mình dị ứng chất nào. Với họ, trang *Tất cả món* và cửa sổ chi tiết nêu điều kiện rút ra từ các nhánh còn để ngỏ: *món này có sữa và cá; dị ứng một trong các chất đó thì không ăn được.* Hệ thống vẫn không kết luận món đó phù hợp.

## Kiểm thử

`tests/test_backward.py` đối chiếu với suy diễn tiến trên 30 hồ sơ ngẫu nhiên bị xóa bớt thông tin, mỗi hồ sơ xét cả 421 món:

- Chứng minh được khi và chỉ khi suy diễn tiến kết luận `eligible_in_model`.
- Món đã chứng minh được hoặc bị bác bỏ thì điền đủ hồ sơ cũng không đổi kết luận. Nghĩa là câu không hỏi đúng là câu không cần hỏi.
- Trả lời hết các câu thì không còn món nào để ngỏ.
- Dị ứng chất có trong điều kiện thì món bị loại; dị ứng mọi chất còn lại thì món vẫn ăn được.

## Giới hạn

- Chỉ hỏi những gì cần để kết luận món có phù hợp không. Câu chỉ giúp xếp hạng tốt hơn, ví dụ cân nặng khi không có mục tiêu cân nặng, thì giao diện gợi ý chứ không bắt buộc.
- Câu trả lời về dị ứng phải đủ cả danh sách; chưa nhận câu trả lời cho riêng một chất.
