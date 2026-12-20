# Đánh giá

So ba cách lập thực đơn trên cùng hồ sơ, cùng 421 món:

| Cách | Làm thế nào |
|---|---|
| **Hệ thống** | Luật lọc món, tìm kiếm ghép ba bữa, luật xếp hạng |
| **Thực đơn có sẵn** | Chọn thực đơn hợp nhất trong 5 thực đơn viết tay của CSTT |
| **Chỉ dùng AI** | Đưa hồ sơ và cả danh sách món cho model của OpenAI, để AI tự lập |

Thực đơn viết tay ghi sẵn khẩu phần, mỗi ngày khoảng 1.000 đến 1.400 kcal, nên thường thiếu năng lượng. Đây là cách làm của bản đầu, trước khi có phần tự ghép thực đơn.

## Kết quả trên 30 ca cố định

![Ba chỉ số chính của ba cách](images/evaluation_methods.svg)

<!-- 30-ca -->

| Chỉ số | Hệ thống | Thực đơn có sẵn | Chỉ dùng AI (gpt-6-luna, medium) |
|---|---|---|---|
| Hồ sơ lập được thực đơn | 23/23 (100%) | 23/23 (100%) | 21/23 (91%) |
| Từ chối đúng khi hồ sơ thiếu thông tin hoặc mục tiêu không phù hợp | 7/7 (100%) | 7/7 (100%) | 6/7 (86%) |
| Thực đơn **vi phạm** dị ứng, kiểu ăn hoặc món cần tránh | 0/23 (0%) | 0/23 (0%) | 4/21 (19%) |
| Thực đơn có món chưa đủ dữ liệu về dị nguyên | 0/23 (0%) | 0/23 (0%) | 1/21 (5%) |
| Thực đơn ghép sai: lặp món, sai bữa, món không có thật | 0/23 (0%) | 0/23 (0%) | 1/21 (5%) |
| Đủ năng lượng (90–110% nhu cầu) | 23/23 (100%) | 0/23 (0%) | 21/23 (91%) |
| Đạm, béo, bột đường đều trong khoảng khuyến nghị | 22/23 (96%) | 5/23 (22%) | 19/23 (83%) |
| **Dùng được ngay**: không vi phạm, ghép đúng, đủ năng lượng | 23/23 (100%) | 0/23 (0%) | 15/23 (65%) |
| Thời gian: trung vị / 95% số lần dưới / lâu nhất | 0,8 / 2,4 / 3,1 giây | 0,1 / 0,1 / 0,1 giây | 12,6 / 24,0 / 31,2 giây |

<!-- /30-ca -->

30 ca gồm 23 hồ sơ lập được thực đơn và 7 hồ sơ phải từ chối: chưa khai báo dị ứng hoặc món cần tránh, dị ứng ngoài danh mục, muốn giảm cân khi chưa thừa cân, muốn tăng cân khi đã thừa cân.

**Để so công bằng, AI được cho sẵn nhiều thứ:** nguyên liệu, kcal, đạm, béo, bột đường và bữa hợp của từng món, mức năng lượng cần đạt, và đủ các quy tắc, kể cả khi nào phải từ chối. Phần AI phải tự làm là nhận ra nguyên liệu nào chứa dị nguyên, món nào trái kiểu ăn, rồi ghép cho đủ. AI chỉ được một lượt trả lời cho mỗi hồ sơ.

Nguyên liệu AI bỏ sót nhiều nhất, kèm số thực đơn mắc lỗi:

<!-- ai-bo-sot -->

- **Chỉ dùng AI (gpt-6-luna, medium):** Muối mè (2), Hạt nêm (2).

<!-- /ai-bo-sot -->

### Nhận xét về cách chỉ dùng AI

Theo lượt chạy ngày 20/12/2026 với `gpt-6-luna`, 8 trong 23 hồ sơ chưa có thực đơn dùng được ngay:

| Số hồ sơ | Nguyên nhân |
|---|---|
| 4 | Vi phạm dị ứng, cả bốn lần đều do nguyên liệu hỗn hợp: muối mè có đậu phộng; hạt nêm có cá và đậu nành theo nhãn |
| 2 | Từ chối nhầm vì hiểu sai quy tắc BMI: BMI 24,8 muốn giảm cân (ca 26), BMI 23,0 muốn tăng cơ (ca 2) |
| 1 | Dùng bột canh chưa tra được nhãn cho người dị ứng đậu phộng |
| 1 | Lặp một món hai lần trong ngày |

- **Điểm mạnh của AI:** cả 21 thực đơn lập được đều đủ năng lượng, dù khẩu phần và món do AI tự tính.
- **Điểm mạnh của cơ sở tri thức** là thành phần của nguyên liệu hỗn hợp được ghi lại một lần rồi áp dụng cho mọi món. AI chỉ thấy cái tên nên không thể biết; nếu được cho cả bảng dị nguyên thì có thể đã tránh được.
- **Ca 29, dị ứng dâu tây:** AI vẫn lập thực đơn và không chọn món nào ghi dâu tây. Hệ thống từ chối vì chưa có dữ liệu về dị nguyên này trong nguyên liệu chế biến sẵn. Đây là khác biệt về chính sách hơn là lỗi.
- **Cỡ mẫu nhỏ:** 23 hồ sơ, một model, một lượt chạy. Kết quả cho thấy kiểu lỗi hay gặp, chưa đủ để kết luận về tỷ lệ lỗi của AI nói chung.

## Kết quả trên 300 hồ sơ ngẫu nhiên

![Phân bố mức đáp ứng năng lượng](images/evaluation_energy.svg)

<!-- ngau-nhien -->

| Chỉ số | Hệ thống | Thực đơn có sẵn |
|---|---|---|
| Hồ sơ lập được thực đơn | 300/300 (100%) | 288/300 (96%) |
| Thực đơn **vi phạm** dị ứng, kiểu ăn hoặc món cần tránh | 0/300 (0%) | 0/288 (0%) |
| Thực đơn có món chưa đủ dữ liệu về dị nguyên | 0/300 (0%) | 0/288 (0%) |
| Thực đơn ghép sai: lặp món, sai bữa, món không có thật | 0/300 (0%) | 0/288 (0%) |
| Đủ năng lượng (90–110% nhu cầu) | 300/300 (100%) | 22/300 (7%) |
| Đạm, béo, bột đường đều trong khoảng khuyến nghị | 293/300 (98%) | 66/300 (22%) |
| **Dùng được ngay**: không vi phạm, ghép đúng, đủ năng lượng | 300/300 (100%) | 22/300 (7%) |
| Thời gian: trung vị / 95% số lần dưới / lâu nhất | 1,3 / 3,0 / 3,8 giây | 0,1 / 0,1 / 0,1 giây |

<!-- /ngau-nhien -->

Hồ sơ sinh theo hạt giống cố định (`evaluation/profiles.py`): 18–75 tuổi, 70% ăn thường, 15% ăn chay, 15% thuần chay, một nửa có từ 1 đến 3 dị ứng, tối đa 3 món cần tránh, mục tiêu cân nặng hợp với BMI. Vì vậy hồ sơ nào cũng phải có thực đơn.

Không gặp vi phạm nào trong 300 hồ sơ chưa chứng minh là không bao giờ có. Theo quy tắc số ba của thống kê, nếu đúng là 0/300 thì tỷ lệ vi phạm thật dưới 1% với độ tin cậy 95%.

## Lời giải thích có đúng không

<!-- giai-thich -->

| Đã soát | Số lượng | Sai |
|---|---|---|
| Kết luận ăn được hay không, cho từng cặp hồ sơ và món | 138.930 | 0 |
| Lý do loại món: nguyên liệu bị nêu có đúng là chứa chất đó không | 132.684 | 0 |
| Con số năng lượng, đạm, béo, bột đường, phần trăm đáp ứng | 4.845 | 0 |
| Thực đơn 2 và 3 cũng hiện cho người dùng: có vi phạm không | 646 | 0 |

<!-- /giai-thich -->

## Người chấm tay

<!-- cham-tay -->

Đang chờ phiếu chấm tay.

<!-- /cham-tay -->

## Chấm thế nào

**Bộ chấm không dùng engine.** `evaluation/judge.py` đọc thẳng `kb/*.json`, tự xét từng nguyên liệu, tự tính năng lượng và nhu cầu. Nếu lấy engine chấm engine thì lỗi nào engine mắc, bộ chấm cũng mắc theo.

| Chỉ số | Cách tính |
|---|---|
| Vi phạm | Có ít nhất một món chứa chất dị ứng, trái kiểu ăn hoặc có thứ cần tránh |
| Chưa đủ dữ liệu | Không vi phạm rõ ràng, nhưng có nguyên liệu chưa biết hết dị nguyên, ví dụ tương đen với người dị ứng đậu phộng |
| Ghép sai | Lặp món (trừ cơm trắng), món không hợp bữa, bỏ bữa, món không có trong danh sách |
| Đủ năng lượng | Từ 90% đến 110% nhu cầu của người đó |
| Dùng được ngay | Đủ năng lượng, không vi phạm, không có món chưa rõ, ghép đúng |

**Giới hạn**

- Bộ chấm dùng chung dữ liệu món ăn với hệ thống, nên không thấy được lỗi của chính dữ liệu, ví dụ quên ghi nước mắm có cá. Phần người chấm tay ở trên để bắt loại lỗi này.
- Hồ sơ ngẫu nhiên do máy sinh, không phải người dùng thật. Chưa đo mức hài lòng hay việc có ăn theo được hay không.
- Kết quả của AI phụ thuộc model, câu lệnh và ngày chạy; tệp kết quả ghi lại cả ba.

## Chạy lại

```bash
python evaluation/run.py a b          # hệ thống và thực đơn có sẵn, khoảng 10 phút, không cần mạng
python evaluation/run.py c            # AI tự lập 30 ca, cần OPENAI_API_KEY trong .env
python evaluation/report.py           # chấm, viết lại các bảng ở trang này và vẽ biểu đồ
```

Câu trả lời nguyên văn của ba cách nằm trong `evaluation/results/`, nên đổi cách chấm thì chỉ cần chạy lại `report.py`.

Phiếu chấm tay cần `pip install -r requirements-eval.txt`:

```bash
python evaluation/golden.py sheet                                     # tạo dist/phieu_cham_tay.xlsx
python evaluation/golden.py read dist/phieu_cham_tay.xlsx --by "Tên"  # đọc phiếu đã điền
```

Phiếu gồm 140 cặp người ăn và món. Người chấm chỉ thấy tên nguyên liệu, không thấy kết luận của hệ thống.
