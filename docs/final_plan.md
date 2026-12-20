# Kế hoạch hoàn thiện đồ án

**Hệ thống tư vấn dinh dưỡng và gợi ý thực đơn** — Nhóm 1, CS217. Báo cáo ngày **25/12/2026**.

Bản này thay cho bản phân công 16/11–05/12. Bùi Huy Chương phụ trách phát triển, một thành viên phụ trách dataset, các thành viên còn lại review PR.

## 1. Sản phẩm cuối cùng

Người dùng nhập hồ sơ trên web và nhận 3 thực đơn một ngày phù hợp nhất. Mỗi thực đơn có số liệu dinh dưỡng, lý do chọn hoặc loại từng món và luật đã dùng. Nếu thiếu dữ liệu hoặc không có thực đơn phù hợp, hệ thống nói rõ nguyên nhân.

Kết quả chỉ là gợi ý trong phạm vi tri thức đã mô hình hóa, không phải chỉ định y khoa.

## 2. Kỳ vọng của môn học

Nhóm làm đề tài ngoài danh sách nên không có yêu cầu riêng. Bảng dưới là **suy luận của nhóm** từ 7 đề tài thầy cho, không phải rubric chính thức. Gần nhất là Project 5 (tư vấn bất động sản): nhập tiêu chí, hiện top 3, giải thích, so sánh với phương pháp khác.

| Điểm chung | Số đề tài | Nhóm đang có | Cần làm |
|---|---|---|---|
| Mô hình biểu diễn tri thức | 7/7 | Đủ 5 thành phần C–A–R–F–Rules | Thêm tri thức cho việc lập thực đơn |
| Nêu bài toán và thuật giải | 7/7 | Có suy diễn tiến, chưa phát biểu thành bài toán | Mục 6 |
| Có dùng LLM | 7/7 | Chưa có | PR 7 |
| Giao diện hoặc demo nhập liệu | 7/7 | Chỉ có dòng lệnh | PR 5 |
| Đánh giá kết quả | 7/7, trong đó 5 đề tài yêu cầu so sánh với LLM hoặc phương pháp khác | Chỉ có unit test | PR 8 |
| Quy mô dữ liệu cụ thể | 6/7, thường 100–300 mẫu | 30 thực phẩm + 12 món | Thêm 150 món |

## 3. Nền tảng đã có

- **BTTH2 (repo này):** 10 concept, 12 quan hệ, 14 luật sau khi gộp nhánh `tbao`; validator, suy diễn tiến, xếp hạng, giải thích; 68 unit test.
- **BTTH3 ([CS217-RuleBase-Consistency](https://github.com/KarryChuong/CS217-RuleBase-Consistency)):** ba thuật toán loại luật mâu thuẫn, phát hiện vòng lặp, tối ưu tập luật.
- **Thử ghép hai bài:** khi đưa luật dinh dưỡng về dạng mệnh đề (278–308 luật mỗi hồ sơ), bao đóng của BTTH3 cho trạng thái trùng với engine ở cả 7 hồ sơ × 62 ứng viên. Vì vậy BTTH3 dùng được làm mô-đun kiểm tra tri thức của đồ án.

## 4. Phạm vi

| Mức | Nội dung |
|---|---|
| **Bắt buộc** | Hồ sơ nhập lúc chạy; gợi ý món; lập thực đơn 3 bữa; giải thích và báo không có nghiệm; kiểm tra nhất quán luật (BTTH3); giao diện web; LLM diễn giải; đánh giá có so sánh |
| **Nên có** | Suy diễn lùi và hỏi lại thông tin thiếu; nhập hồ sơ bằng câu tự nhiên; trang thử thêm luật mới |
| **Không làm** | Đăng nhập, ứng dụng di động, thực đơn tuần, tư vấn bệnh lý, FastAPI |

FastAPI được bỏ nhưng phần xử lý nằm riêng trong `src/services/`, nhận và trả dữ liệu dạng JSON. Sau này muốn có API chỉ cần thêm một lớp gọi vào đó.

### Thay đổi so với kế hoạch cũ

| Kế hoạch cũ | Bản này | Lý do |
|---|---|---|
| Ghép món với khẩu phần cố định | Khẩu phần 1 / 1,5 / 2 / 2,5 do máy chọn | Với 1 phần mỗi món và tối đa 6 món, 3 trong 5 hồ sơ có món hợp lệ không tổ hợp nào đạt 90–110% năng lượng |
| Xếp hạng theo protein, chất xơ, canxi | Xét đủ năng lượng trước, rồi mới tới mục tiêu | Chỉ tối đa protein thì `user_minh` nhận 4.754 kcal, mục tiêu là 2.800 |
| Chuẩn năng lượng của Mỹ (DGA) | Chuẩn khuyến nghị của Việt Nam | Đúng đối tượng; nam 25 tuổi vận động vừa: 2.570 so với 2.800 kcal |
| Thêm tối đa 8 món, sửa `facts.json` bằng tay | 150 món, nhập bằng JSON gọn, script sinh Facts | 150 món và khoảng 100 nguyên liệu thành hơn 3.000 bản ghi, sửa tay dễ sai |
| 5 dị nguyên | 9 dị nguyên theo FDA | Món Việt có nước mắm (cá), bánh mì (lúa mì), mè |
| FastAPI + Streamlit | Streamlit gọi thẳng `services` | Một người phát triển, demo chỉ chạy một chương trình |
| Không nhắc LLM và BTTH3 | Có cả hai | Xem mục 2 và mục 3 |

## 5. Kiến trúc

```mermaid
flowchart TB
  UI["Giao diện Streamlit (app/)"] --> SV["Dịch vụ xử lý (src/services/)"]
  SV --> WM["Bộ nhớ làm việc: hồ sơ và thực đơn tạm"]
  WM --> EN["Máy suy diễn (engine.py)"]
  KB[("Cơ sở tri thức (kb/*.json)")] --> EN
  EN --> EX["Giải thích (explain.py)"]
  EX --> LLM["LLM diễn giải (src/llm/)"]
  EX --> OUT["Kết quả trên giao diện"]
  LLM --> OUT
  DATA["Dữ liệu nhập (data/*.json)"] --> IM["Script import (tools/)"]
  IM --> KB
  RC["Kiểm tra nhất quán, từ BTTH3 (src/rulebase/)"] --> KB
```

Ba nguyên tắc giữ nguyên trong mọi PR:

1. **Không sửa `kb/` lúc chạy.** Hồ sơ người dùng và thực đơn sinh ra chỉ nằm trong bộ nhớ làm việc.
2. **Thực đơn nào cũng phải qua engine.** Phần lập thực đơn chỉ đề xuất; kết luận hợp lệ hay không do luật trong KB quyết định.
3. **LLM không quyết định.** LLM chỉ viết lại lời giải thích hoặc đọc câu nhập. Khi không có mạng hoặc API key, hệ thống dùng lời giải thích mẫu và vẫn chạy đủ chức năng.

## 6. Bài toán và thuật giải

| Bài toán | Đầu vào → đầu ra | Thuật giải |
|---|---|---|
| BT1. Kiểm tra món | Hồ sơ, món → hợp lệ / cần xem xét / bị loại, kèm lý do | Suy diễn tiến tới điểm cố định (đã có) |
| BT2. Gợi ý món | Hồ sơ → top-k món | Lọc bằng BT1, xếp hạng theo thứ tự ưu tiên luật (đã có) |
| BT3. Lập thực đơn | Hồ sơ → 3 thực đơn sáng–trưa–tối | Sinh ứng viên từng bữa, tìm kiếm chùm (beam search), kiểm chứng lại bằng BT1 |
| BT4. Giải thích và hỏi lại | "Vì sao không được món X?" → chuỗi luật hoặc câu hỏi bổ sung | Truy vết suy diễn; suy diễn lùi (nên có) |
| BT5. Kiểm tra tập luật | Tập luật, luật mới → mâu thuẫn / vòng lặp / thừa | Ba thuật toán của BTTH3 |

Kết quả tách hai nhãn: **hợp lệ** (không vi phạm ràng buộc an toàn) và **đủ năng lượng** (đạt 90–110% mục tiêu). Tỷ lệ đạm–béo–bột đường dùng để xếp hạng và cảnh báo, không dùng để loại. Nếu không có thực đơn đủ năng lượng, hệ thống đưa phương án hợp lệ gần nhất và ghi rõ còn thiếu gì. Dị ứng, chế độ ăn và danh sách tránh không bao giờ được nới.

### Tri thức thêm ở PR 3

| Tri thức | Cách biểu diễn |
|---|---|
| Món hợp bữa nào | Concept `meal_slot` (kèm tỷ lệ năng lượng 25–40% mỗi bữa chính) và quan hệ `suitable_for(dish, meal_slot)` |
| Vai trò món | Thuộc tính `role` của `dish`: món chính, món phụ, canh, tráng miệng, đồ uống |
| 4 dị nguyên mới | Cá, lúa mì, hạt cây, mè; 30 thực phẩm cũ đã được rà lại |
| Dị ứng ngoài danh mục | R05 chặn kết luận, với lý do riêng |
| Nhu cầu năng lượng | R10 dùng bảng của Bộ Y tế 2016 thay bảng của Mỹ |
| Mức ngang nhau | R07, R13: chênh không quá 10% (thực đơn 5%) thì sở thích được xét; người dùng có thể tắt |
| R15, R16. Đủ năng lượng | Phân loại 90–110% mục tiêu; thực đơn đủ năng lượng xếp trước |
| R17. Cân đối chất | Ưu tiên thực đơn trong khoảng đạm 13–20%, béo 20–25%, bột đường 55–65% năng lượng |

PR 4 thêm luật R18 (hạ hạng thực đơn lệch quá mức chấp nhận được về đạm–béo–bột đường) và mục `planning` (khuôn bữa ăn, khẩu phần, không lặp món trong ngày). Chi tiết: [meal_planning.md](meal_planning.md).

PR 5 thêm ba luật và ba mục tiêu sau khi dùng thử giao diện:

| Tri thức | Cách biểu diễn |
|---|---|
| R19. Năng lượng theo số đo | Công thức Mifflin–St Jeor nhân hệ số vận động của Bộ Y tế; thiếu cân nặng hoặc chiều cao thì R10 tra bảng như cũ |
| R20. Đạm khi tăng cơ | 1,4–2,0 g cho mỗi kg cân nặng, thay cho "càng nhiều càng tốt" |
| R12, R21. Cổng BMI | Ngưỡng 23 của Bộ Y tế: dưới 23 không giảm cân, từ 23 không tăng cân |
| Mục tiêu mới | Tăng cân, tăng cơ, ăn ít béo |

PR 6 kiểm tra được cả hai chiều: các luật đang có, và một luật mới trước khi thêm. Chi tiết: [rule_consistency.md](rule_consistency.md). Trang thử luật mới trên giao diện vẫn ở mức nên có.

Đợt nhập dataset cuối thêm luật R22: khoảng chất xơ và canxi cần đạt theo tuổi và giới (Bộ Y tế 2016), thay cho "càng nhiều càng tốt". Bản cuối có 11 concept, 13 quan hệ và 22 luật.

PR 7 thêm AI viết lời giải thích. AI chỉ viết lại dữ kiện của engine và bị đối chiếu từng câu; sai hoặc mất mạng thì dùng lời mẫu. Chi tiết: [llm_explanations.md](llm_explanations.md).

PR 9 thêm suy diễn lùi: đi ngược từ đích "món này phù hợp" để biết còn thiếu điều gì, rồi chỉ hỏi những câu còn ảnh hưởng tới kết luận. Chi tiết: [backward_chaining.md](backward_chaining.md).

## 7. Lộ trình

| PR | Nhánh | Nội dung | Xong khi | Hạn |
|---|---|---|---|---|
| 0 | `tbao`, `docs/final-plan` | Gộp luật R07–R08, tạo `develop`, đưa kế hoạch vào repo | `develop` có 14 luật, 68 test đạt | 18/12 |
| 1 | `feature/dataset-v1` | Nhập dataset vào KB, khuôn bữa cơm; thay cho nhánh `feature/data-import` | Dataset vào được KB, 0 lỗi | đợt đầu 20/12, chốt món 22/12 |
| 2 | `feature/runtime-profile` | Hồ sơ nhập lúc chạy, `src/services/` | Hồ sơ mới chạy được, `facts.json` không đổi | xong 18/12 |
| 3 | `feature/planning-knowledge` | 9 dị nguyên, món hợp bữa nào, chuẩn năng lượng Việt Nam, mức ngang nhau 10%/5%, luật R15–R17, CI | Validator 0 lỗi; luật mới có test và nguồn | xong 19/12 |
| 4 | `feature/meal-planner` | Lập thực đơn 3 bữa, báo không có nghiệm | 0 vi phạm ràng buộc trên hồ sơ ngẫu nhiên | xong 19/12 |
| 5 | `feature/ui` | Web: hồ sơ, gợi ý món, thực đơn, giải thích; nhu cầu theo số đo, ba mục tiêu mới | Demo trọn luồng trên trình duyệt | xong 20/12 |
| 6 | `feature/rule-consistency` | Ghép BTTH3, kiểm tra luật trong CI | Không mâu thuẫn, không vòng lặp; trùng kết quả engine | xong 20/12 |
| 6b | `feature/dataset-final` | Nhập bộ món KB V1 của nhánh `knowledge-base` (PR #9): 408 món, hai nguồn; luật R22 | 0 lỗi khi nhập; năng lượng khớp bảng của Viện Dinh dưỡng | xong 20/12 |
| 7 | `feature/llm-explain` | LLM diễn giải (OpenAI API), có phương án khi mất mạng | Lời văn khớp kết quả engine; AI thật trả lời 20/20 hồ sơ mẫu | xong 20/12 |
| 8 | `feature/evaluation` | 30 ca cố định, so sánh ba phương pháp, phiếu chấm độc lập, README mới | Bảng và biểu đồ kết quả | xong 20/12 |
| 9 | `feature/backward-chaining` | Suy diễn lùi, hỏi lại thông tin thiếu (nên có) | Hồ sơ chưa khai dị ứng được hỏi lại đúng điều còn thiếu | xong 21/12 |
| 10 | `docs/final-report` | Báo cáo, slide, kịch bản demo | Chạy được trên máy sạch; gộp `develop` vào `main`, tag `v1.0` | 24/12 |

**Khóa tính năng tối 23/12.** Ngày 24/12 chỉ sửa lỗi, hoàn tất tài liệu và diễn tập.

**Nếu trễ, cắt theo thứ tự:** PR 9 → trang thử thêm luật → nhập hồ sơ bằng câu tự nhiên → số món (giữ tối thiểu 40). Không cắt PR 4, 5, 8.

## 8. Phần dataset

Người làm dataset gửi JSON theo định dạng của mình, đủ các thông tin: món (tên, bữa, số phần, nguyên liệu kèm gram), nguyên liệu (sống hay chín, số liệu kèm nguồn hoặc mã FDC, dị nguyên, chế độ ăn). PR 1 chuyển dữ liệu đó vào KB.

| Mục tiêu | Số lượng |
|---|---|
| Món mới | 150 |
| Trong đó món thuần chay | Từ 30 |
| Trong đó món hợp bữa sáng | Từ 35 |
| Món phụ, canh, tráng miệng, đồ uống | Từ 50 |
| Nguyên liệu | Theo nhu cầu của món |

- **Đợt 1, hạn 20/12:** 20 món kèm nguyên liệu, để chạy thử và sửa lỗi nhập sớm.
- **Đợt 2, hạn 22/12:** phần còn lại. Món chưa kiểm tra xong thì để lại, không đưa vào KB cho đủ số.
- Số liệu dinh dưỡng: có mã FDC thì lấy tự động từ USDA; không có thì phải ghi nguồn.
- Trước khi gộp, một người khác kiểm tra ngẫu nhiên ít nhất 15 món: định lượng, dị nguyên, chế độ ăn.

## 9. Đánh giá

So sánh ba phương pháp trên cùng hồ sơ và cùng danh sách món:

| Phương pháp | Mô tả |
|---|---|
| A. Hệ thống | Lập thực đơn bằng luật và tìm kiếm |
| B. Thực đơn có sẵn | Chọn trong 5 thực đơn viết tay của CSTT |
| C. Chỉ dùng LLM | Đưa hồ sơ và danh sách món, yêu cầu LLM tự lập thực đơn |

Dữ liệu gồm 30 ca cố định dùng cho cả ba phương pháp và 300 hồ sơ ngẫu nhiên dùng cho A và B. Cách làm và kết quả: [evaluation.md](evaluation.md).

| Chỉ số | Ý nghĩa | Mục tiêu của A |
|---|---|---|
| Vi phạm ràng buộc | Tỷ lệ thực đơn có món dị ứng, sai chế độ ăn hoặc cần tránh | 0% |
| Có kết quả | Tỷ lệ hồ sơ hợp lệ nhận được thực đơn | Đo và báo cáo |
| Đạt năng lượng | Tỷ lệ thực đơn trong khoảng 90–110% | Cao hơn B |
| Giải thích đúng | Mọi luật và dữ kiện được nêu đều có thật và khớp kết luận | 100% |
| Thời gian | Từ lúc gửi hồ sơ tới lúc có thực đơn, không tính LLM | Dưới 3 giây |

Phiếu chấm do AI điền, nhóm rà soát lại; trong phiếu không có kết luận của hệ thống, để phép thử độc lập. Kết quả được báo cáo đúng như đo được, kể cả khi không đạt mục tiêu.

## 10. Quy ước Git

- Nhánh tách từ `develop`, đặt tên theo bảng lộ trình. Mỗi PR vào `develop` cần một người khác review.
- Commit theo dạng đang dùng: `feat(kb): ...`, `fix(engine): ...`, `test: ...`, `docs: ...`.
- Mô tả PR gồm: đã làm gì, cách chạy thử, kết quả kiểm thử, điểm cần người review chú ý.
- Chỉ gộp khi validator 0 lỗi và mọi test đạt.
- Không commit API key. Key đặt trong `.env`, tệp này được chặn bằng `.gitignore`.

## 11. Rủi ro

| Rủi ro | Cách xử lý |
|---|---|
| Dataset chậm hoặc ít món | Chức năng chạy được với 12 món có sẵn; khẩu phần linh hoạt bù một phần |
| Hồ sơ thuần chay, nhu cầu năng lượng cao không có thực đơn đủ năng lượng | Ưu tiên món chay trong đợt 1; nếu vẫn thiếu thì báo rõ |
| LLM bịa số liệu hoặc mất mạng khi demo | Đối chiếu số với kết quả engine, sai thì dùng lời giải thích mẫu |
| Dồn việc vào hai ngày cuối | Khóa tính năng 23/12, cắt theo thứ tự ở mục 7 |

## 12. Nguồn chính của phần lập thực đơn

- Năng lượng và tỷ lệ đạm–béo–bột đường: Bộ Y tế, Viện Dinh dưỡng, *Nhu cầu dinh dưỡng khuyến nghị cho người Việt Nam*, 2016, ban hành kèm Quyết định 2615/QĐ-BYT ([bản PDF](https://tranbinhduong.com/wp-content/uploads/2024/09/NIN_Vietamese-RDAs-2016.pdf)).
- Tỷ lệ năng lượng mỗi bữa: Trung tâm Dinh dưỡng TP.HCM, [Xây dựng thực đơn cho người trưởng thành khỏe mạnh](https://viendinhduongtphcm.org/Media/Tai_lieu_chuyen_mon/Xay_dung_khau_phan_cho_nguoi_truong_thanh_khoe_manh.pdf).
- Ngưỡng 90–110% và mức ngang nhau 10%/5% là lựa chọn thiết kế của nhóm.
