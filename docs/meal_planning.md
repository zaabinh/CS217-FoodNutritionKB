# Lập thực đơn ba bữa

Đầu vào là hồ sơ người dùng, đầu ra là 3 thực đơn sáng–trưa–tối kèm khẩu phần, lý do và cảnh báo. Đây là bài toán BT3 trong [kế hoạch](final_plan.md).

```bash
python src/consult.py examples/profiles/gym.json --plan
python src/consult.py examples/profiles/vegan_active.json --plan      # không đủ món: có chẩn đoán và gợi ý
```

## Ý tưởng: tìm kiếm đề xuất, luật quyết định

```mermaid
flowchart LR
  H["Hồ sơ"] --> E1["Engine<br/>loại món vi phạm"]
  E1 --> S["search.py<br/>ghép món → bữa → ngày"]
  S -->|"tối đa 40 thực đơn"| F["Facts tạm thời<br/>menu, meal, contains_*"]
  F --> E2["Engine chạy lại R01–R22<br/>kiểm chứng, xếp hạng"]
  E2 --> D["Chọn 3 thực đơn khác nhau<br/>kèm giải thích"]
```

Thực đơn máy ghép ra được ghi thành Facts trong bộ nhớ làm việc rồi suy diễn lại như thực đơn có sẵn. Nhờ vậy:

- An toàn không phụ thuộc vào phần tìm kiếm: nếu tìm kiếm đề xuất nhầm món bị cấm, R01–R05 vẫn loại thực đơn đó.
- Mỗi thực đơn có giải thích theo mã luật.
- Không ghi gì vào `kb/`.

## Tri thức được dùng

Mọi con số nằm trong `kb/`, mã nguồn chỉ đọc ra.

| Tri thức | Vị trí |
|---|---|
| Món hợp bữa nào; mỗi bữa chính chiếm 25–40% năng lượng ngày | `suitable_for`, `meal_slot` |
| Khuôn bữa, xem bên dưới | `rules.json`, mục `planning.meal_patterns` |
| Khẩu phần món đủ bữa 1–2,5; cơm trắng 1–3 chén; khoai, bắp 1–2; món mặn 1–2; món kèm 1 | `planning.portions` |
| Trong ngày chỉ cơm trắng được lặp | `planning.repeatable_dishes` |
| Hết món chính thì ăn món kèm với cơm, khoai hoặc bắp | `planning.fallback_roles` |
| Hai thực đơn đề xuất khác nhau ít nhất 5 món (thiếu món thì nới dần còn 1) | `planning.min_different_dishes` |
| Đủ năng lượng là 90–110% mục tiêu | R15, R16 |
| Mức chấp nhận được: đạm 10–35%, béo 15–35%, bột đường từ 45% năng lượng | R18 |
| Năng lượng và lượng đạm cần đạt theo số đo của người dùng hoặc người mẫu | R19, R10, R11, R20 |
| Khoảng chất xơ, canxi cần đạt theo tuổi và giới | R22 |
| Mục tiêu, mức ngang nhau, sở thích, nhóm thực phẩm, khoảng khuyến nghị | R07/R13, R08, R14, R17 |

**Khuôn bữa.** Món mặn trong dataset chỉ khoảng 100–400 kcal một phần và vốn ăn với cơm, nên một bữa theo một trong hai khuôn:

| Khuôn | Bắt buộc | Thêm được | Tối đa |
|---|---|---|---|
| Một món đủ bữa (cháo, cơm chiên, gỏi cuốn) | `main` | món phụ, canh, tráng miệng, đồ uống | 3 món |
| Bữa cơm | `savory` (món mặn) + `staple` (cơm, khoai, bắp) | món phụ, canh, tráng miệng, đồ uống | 4 món |

Ý tưởng khuôn bữa lấy từ mẫu bữa MT01–MT06 trong bộ dữ liệu của Đoàn Hữu Gia Bình.

**Vì sao cần R18.** Thử trên KB giả 160 món với mục tiêu đạm được ưu tiên tuyệt đối: bỏ R18 thì có trường hợp thực đơn đứng đầu lấy 36% năng lượng từ đạm và chỉ 39% từ bột đường. R18 đứng trước mục tiêu nên thực đơn lệch quá mức bị xếp xuống; trong phạm vi chấp nhận được thì mục tiêu của người dùng vẫn quyết định.

## Thuật giải

1. Lấy các món engine kết luận `eligible_in_model` và đã biết năng lượng, chia theo bữa.
2. **Ghép bữa**: ghép phần bắt buộc của từng khuôn với từng khẩu phần, thêm dần món kèm, giữ bữa có năng lượng đúng phần của nó.
3. **Ghép ngày**: sáng, rồi trưa, rồi tối; bỏ cách ghép lặp món (trừ cơm trắng).
4. Sau mỗi bước chỉ giữ một số phương án tốt nhất (tìm kiếm chùm). Phương án được chia thành các khoảng năng lượng rộng 2,5% mục tiêu ngày, mỗi khoảng giữ 30, cộng 15 phương án đa dạng.
5. 40 thực đơn (một nửa tốt nhất, một nửa khác món) được engine kiểm chứng và xếp hạng, sau đó chọn 3 thực đơn khác nhau.

**Vì sao chia theo khoảng năng lượng.** Nếu chỉ giữ các phương án nhiều đạm nhất, chùm toàn bữa lớn và tới bữa tối không còn cách nào khớp tổng năng lượng. Giữ đại diện ở mọi mức năng lượng thì luôn còn đường về mục tiêu.

**Vì sao giữ thêm phương án đa dạng.** Khi thử với 93 món, 3 trong 8 hồ sơ báo "không lập được thực đơn" dù còn rất nhiều món: mọi bữa trưa và tối được giữ lại đều có chung một món canh ngon nhất, nên không ghép được ngày nào mà không lặp món. Mỗi khoảng năng lượng vì vậy giữ thêm 15 phương án, trong đó không món nào xuất hiện quá 3 lần.

**Khi quá ít món chính.** Món chính không được lặp trong ngày, nên nếu hồ sơ chỉ còn một hai món đủ bữa thì ba bữa đúng khuôn là không thể. Lúc đó máy tìm lại với khuôn chỉ gồm món kèm ăn cùng cơm, chọn kết quả gần mức năng lượng cần đạt hơn và ghi chú bữa nào không có món chính.

Tìm kiếm chùm không chứng minh được kết quả tối ưu. Bộ test vì vậy so với vét cạn trên 50 bài toán nhỏ sinh ngẫu nhiên, gồm cả bữa cơm.

## Khi không lập được

| `status` | Nghĩa | Hệ thống trả về |
|---|---|---|
| `ok` | Các thực đơn đủ năng lượng | Tối đa 3 thực đơn |
| `energy_not_met` | Có thực đơn hợp lệ nhưng không đủ năng lượng | Phương án gần nhất, ghi rõ đạt bao nhiêu phần trăm, kèm chẩn đoán |
| `no_menu` | Có bữa không còn món nào dùng được | Nguyên nhân theo từng bữa |

Chẩn đoán đếm số món bị loại theo từng nguyên nhân. Hệ thống còn thử bỏ từng thực phẩm trong danh sách *cần tránh* và báo nếu việc đó giúp ích. Dị ứng và chế độ ăn **không bao giờ** được đề nghị nới.

## Giới hạn

- Cả khẩu phần món được nhân, chưa chỉnh lượng từng nguyên liệu.
- Trong 421 món có 86 món ăn chay được và 59 món thuần chay, nhưng phần lớn là món kèm: chỉ 1 món mặn chay để ăn với cơm, nên bữa trưa và bữa tối chay hay lặp lại vài món đủ bữa.
- Người dị ứng sữa, trứng, đậu nành, cá, giáp xác hoặc lúa mì còn 139–159 món. 153 món có hạt nêm bị loại vì nhãn khuyến cáo cả sáu chất này.
- Món dùng gia vị trộn sẵn chưa tra được nhãn cũng không được gợi ý cho người có dị ứng.
- Chưa tính bữa phụ, giá tiền, thời gian nấu và thực đơn nhiều ngày.
