# AI viết lời giải thích

Màn hình đã hiện đủ kcal, gam và phần trăm, nên AI không đọc lại các con số đó. Phần này kể điều con số không nói: món ăn cho bạn chất gì, chất đó giúp gì, và rau, trái cây bổ sung thêm gì. **AI không quyết định gì:** thực phẩm nào cho chất nào do hệ thống tính từ công thức, kết luận do luật đưa ra, và lời AI phải qua bộ đối chiếu rồi mới được hiện.

```mermaid
flowchart LR
  EN["engine.py<br/>kết luận"] --> BR["services/brief.py<br/>dữ kiện có mã"]
  BR --> AI["llm/client.py<br/>OpenAI"]
  AI --> CK["llm/check.py<br/>đối chiếu"]
  BR --> CK
  CK -- "đạt" --> UI["Giao diện"]
  CK -- "sai lần 1: trả lại kèm lỗi" --> AI
  CK -- "sai lần 2, mất mạng, hết hạn mức" --> TP["Lời mẫu từ dữ kiện"]
  TP --> UI
```

## Cài đặt

Chép `.env.example` thành `.env` ở thư mục gốc và điền `OPENAI_API_KEY`. Không cần cài thêm thư viện. Không có key thì hệ thống vẫn chạy đủ chức năng, chỉ là dùng lời giải thích mẫu.

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `OPENAI_API_KEY` | | Bắt buộc nếu muốn dùng AI. Không in ra, không ghi vào log |
| `OPENAI_MODEL` | `gpt-6-luna` | Model nhỏ, rẻ và nhanh; việc viết lại vài câu không cần model lớn |
| `OPENAI_REASONING` | `none` | Mức suy nghĩ của model. Model nào không nhận `none` thì đặt `low` |

```bash
python src/consult.py examples/profiles/gym.json --plan --ai
python src/consult.py examples/profiles/milk_allergy.json --explain dish_canh_tom_chua_cay --ai
python tools/try_llm.py            # gọi AI thật cho các hồ sơ mẫu, ghi dist/llm_report.md
```

Trên web, bấm **Nhờ AI giải thích** dưới mục "Thực đơn này cho bạn gì" hoặc trong cửa sổ chi tiết món. Bật "Xem suy luận" để thấy mã luật sau từng câu và lý do bản nháp bị trả lại.

## Dữ kiện

`services/brief.py` đổi kết luận của engine thành các câu ngắn, mỗi câu có mã và mã luật. Đây là toàn bộ những gì AI được biết, và **không câu nào có con số**:

| Mã | Câu | Luật |
|---|---|---|
| `source_protein` | Đạm giúp xây dựng và tái tạo các mô như cơ bắp, chủ yếu đến từ tôm, thêm từ thịt heo. | R06 |
| `goal` | Mục tiêu của bạn là tăng cơ; lượng đạm trong ngày đã đủ cho mục tiêu này. | R07 |
| `vegetables` | Rau củ có bông cải xanh, xà lách và dưa leo. | R14 |
| `allergy` | Theo dữ liệu của hệ thống, các món trong thực đơn không chứa sữa, chất bạn dị ứng. | R01, R02 |

**Thực phẩm nào cho chất nào.** Với mỗi chất, cộng `gam trong công thức × số phần × hàm lượng` theo từng thực phẩm rồi chia cho tổng:

- Thực phẩm góp từ 10% trở lên thì được nêu, tối đa ba.
- Thực phẩm đứng đầu góp từ một nửa trở lên thì viết "chủ yếu đến từ", không thì "đến nhiều nhất từ".
- Có thực phẩm chưa có số liệu về chất đó thì chỉ viết "có nhiều trong", vì chưa biết chắc ai đứng đầu.
- Rau và trái cây được nêu khi ăn từ 30 g.
- Với một món, chỉ nói về chất mà một phần ăn có từ 10% giá trị tham chiếu hằng ngày của FDA.

**Chất đó giúp gì** là thuộc tính `purpose` của concept `nutrient` trong `kb/facts.json`, lấy từ *Nhu cầu dinh dưỡng khuyến nghị cho người Việt Nam*, Bộ Y tế 2016. AI không được thêm công dụng nào khác.

Tin không vui là dữ kiện bắt buộc: thiếu năng lượng, chưa đạt mục tiêu, thiếu nhóm thực phẩm, có thứ người dùng không thích. AI không được giấu.

## Đối chiếu

AI phải trả về từng câu kèm mã các dữ kiện đã dùng. Một câu bị loại khi:

| Lỗi | Ví dụ bị bắt |
|---|---|
| Có con số, vì dữ kiện không có số nào | "khoảng 2.600 kcal" |
| Gán thực phẩm cho nhầm chất | "cơm cho bạn nhiều đạm" khi đạm đến từ tôm |
| Lấy tên món làm bằng chứng về chất | "cà rốt cho nhiều đạm" chỉ vì món tên "Đậu lăng, khoai tây và cà rốt" |
| Tên món, thực phẩm, chất không có trong dữ kiện | "bữa trưa có thịt bò" |
| Đổi hướng so sánh | "đạm cao hơn mức cần" khi đang vừa đủ |
| Nói ngược về chất gây dị ứng, hoặc về việc món có hợp hay không | "món này không chứa sữa" |
| Công dụng ngoài CSTT, bệnh, thuốc, hứa an toàn | "tốt cho tim mạch" |

Cả đoạn bị loại nếu bỏ sót dữ kiện bắt buộc. Sai lần đầu thì AI nhận lại danh sách lỗi và viết lại; sai lần hai thì dùng lời mẫu.

Đối chiếu theo từng mệnh đề: "tôm cho đạm, cơm cho bột đường" được tách làm hai, mỗi phần chỉ so với dữ kiện về đúng chất đó.

**Giới hạn:** bộ đối chiếu so chữ, không hiểu nghĩa, nên đôi khi trả lại oan một câu đúng; khi đó người dùng thấy lời mẫu, vẫn đúng nhưng khô hơn. Ngược lại, câu không có tên riêng, con số hay từ so sánh, ví dụ "bữa tối khá nhẹ nhàng", sẽ lọt qua.

## Quyền riêng tư

Khi người dùng bấm nút, hệ thống gửi tới OpenAI: dị ứng, thứ muốn tránh, kiểu ăn, mục tiêu, sở thích và tên món, kèm yêu cầu không lưu lại (`store: false`). Tên, tuổi, cân nặng và chiều cao không được gửi. Chưa bấm thì không có gì rời khỏi máy.

## Kiểm thử

`tests/test_llm.py` dùng máy chủ giả trả lời theo khuôn của OpenAI, nên CI không cần key và không tốn tiền. Các phép thử gồm: không dữ kiện nào có con số; phần "thực phẩm nào cho chất nào" khớp với phép tính lại từ công thức; mọi dữ kiện của các hồ sơ mẫu qua được bộ đối chiếu; gán nhầm thực phẩm cho chất thì bị bắt; số đo không nằm trong nội dung gửi đi; 12 kiểu trục trặc của API đều cho ra lời mẫu kèm lý do; key không xuất hiện trong thông báo nào.
