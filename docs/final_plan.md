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
| Quy mô dữ liệu cụ thể | 6/7, thường 100–300 mẫu | 30 thực phẩm + 12 món | Tối thiểu 60 thực phẩm + 40 món |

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
| Ghép món với khẩu phần cố định | Khẩu phần 1 / 1,5 / 2 do máy chọn | Với 1 phần mỗi món và tối đa 6 món, 3 trong 5 hồ sơ có món hợp lệ không tổ hợp nào đạt 90–110% năng lượng |
| Xếp hạng theo protein, chất xơ, canxi | Xét đủ năng lượng trước, rồi mới tới mục tiêu | Chỉ tối đa protein thì `user_minh` nhận 4.754 kcal, mục tiêu là 2.800 |
| Chuẩn năng lượng của Mỹ (DGA) | Chuẩn khuyến nghị của Việt Nam | Đúng đối tượng; nam 25 tuổi vận động vừa: 2.570 so với 2.800 kcal |
| Thêm tối đa 8 món, sửa JSON bằng tay | Nhập CSV, script sinh JSON | Một thực phẩm cần hơn 20 bản ghi, sửa tay dễ sai |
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
  CSV["Dữ liệu CSV (data/)"] --> IM["Script import (tools/)"]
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

### Tri thức cần thêm (PR 3)

| Tri thức | Cách biểu diễn |
|---|---|
| Món hợp bữa nào | Concept `meal_slot` (sáng, trưa, tối, kèm tỷ lệ năng lượng mỗi bữa) và quan hệ `suitable_for(dish, meal_slot)` |
| Vai trò món | Thuộc tính `role` của `dish`: món chính, món phụ, canh, tráng miệng |
| R15. Đủ năng lượng | Thực đơn đạt 90–110% mục tiêu năng lượng |
| R16. Cân đối chất | Ưu tiên thực đơn gần khoảng đạm 13–20%, béo 20–25%, bột đường 55–65% năng lượng; lệch thì cảnh báo |
| R17. Đa dạng | Ưu tiên thực đơn không lặp món trong ngày |
| R18. Dị ứng ngoài danh mục | Người dùng khai dị ứng hệ thống chưa biết → "cần xem xét" |
| 4 dị nguyên mới | Cá, lúa mì, hạt cây, mè |

**Phải rà lại 30 thực phẩm cũ trước khi thêm dị nguyên.** 29 trong số đó có `allergen_status = complete` theo danh mục 5 chất, nên nếu chỉ thêm 4 chất mới, engine sẽ hiểu nhầm là "không chứa".

Mã luật và con số được chốt trong PR 3 sau khi kiểm tra nguồn. Ngưỡng 90–110% và tỷ lệ mỗi bữa là lựa chọn thiết kế nếu không tìm được nguồn, khi đó ghi `source_design`.

## 7. Lộ trình

| PR | Nhánh | Nội dung | Xong khi | Hạn |
|---|---|---|---|---|
| 0 | `tbao`, `docs/final-plan` | Gộp luật R07–R08, tạo `develop`, đưa kế hoạch vào repo | `develop` có 14 luật, 68 test đạt | 18/12 |
| 1 | `feature/data-import` | Mẫu CSV, script import, CI, `.gitattributes` | Từ CSV mẫu sinh ra KB 0 lỗi; CI chạy trên PR | 19/12 |
| 2 | `feature/runtime-profile` | Hồ sơ nhập lúc chạy, `src/services/` | Hồ sơ mới chạy được, `facts.json` không đổi | 19/12 |
| 3 | `feature/planning-knowledge` | Tri thức ở mục 6, chuẩn Việt Nam | Validator 0 lỗi; luật mới có test và nguồn | 20/12 |
| 4 | `feature/meal-planner` | Lập thực đơn 3 bữa, báo không có nghiệm | 0 vi phạm ràng buộc trên hồ sơ ngẫu nhiên | 21/12 |
| 5 | `feature/ui` | Web: hồ sơ, gợi ý món, thực đơn, giải thích | Demo trọn luồng trên trình duyệt | 22/12 |
| 6 | `feature/rule-consistency` | Ghép BTTH3, kiểm tra luật trong CI | Không mâu thuẫn, không vòng lặp; trùng kết quả engine | 22/12 |
| 7 | `feature/llm-explain` | LLM diễn giải, có phương án khi mất mạng | Số liệu trong lời văn khớp kết quả engine | 23/12 |
| 8 | `feature/evaluation` | Golden cases, so sánh ba phương pháp | Bảng và biểu đồ kết quả | 23/12 |
| 9 | `feature/backward-chaining` | Suy diễn lùi, hỏi lại thông tin thiếu (nên có) | `user_vy` được hỏi về dị ứng thay vì chỉ báo thiếu | 23/12 |
| 10 | `docs/final-report` | README mới, báo cáo, slide, kịch bản demo | Chạy được trên máy sạch; gộp `develop` vào `main`, tag `v1.0` | 24/12 |

**Khóa tính năng tối 23/12.** Ngày 24/12 chỉ sửa lỗi, hoàn tất tài liệu và diễn tập.

**Nếu trễ, cắt theo thứ tự:** PR 9 → trang thử thêm luật → nhập hồ sơ bằng câu tự nhiên → số món (giữ tối thiểu 25). Không cắt PR 4, 5, 8.

## 8. Phần dataset

Người làm dataset chỉ điền CSV, không sửa `facts.json`. Mẫu và hướng dẫn có trong PR 1. Trong lúc chờ có thể lập danh sách món và định lượng nguyên liệu.

| Mục tiêu | Tối thiểu | Tốt |
|---|---|---|
| Thực phẩm (tính cả 30 có sẵn) | 60 | 80 |
| Món (tính cả 12 có sẵn) | 40 | 60 |
| Trong đó món thuần chay | 10 | 15 |
| Trong đó món hợp bữa sáng | 10 | 15 |

- **Đợt 1, hạn 20/12:** khoảng 15 món Việt quen thuộc, ưu tiên món thuần chay nhiều năng lượng vì nhóm này đang thiếu nhất.
- **Đợt 2, hạn 22/12:** phần còn lại.
- Thực phẩm ghi mã FDC của USDA để script tự lấy số liệu dinh dưỡng. Nếu dùng nguồn khác phải ghi tên nguồn và trang.
- Không biết thì để trống, không điền 0 và không đoán.
- Dị nguyên xét đủ 9 chất, kể cả trong gia vị: nước mắm là cá, nước tương là đậu nành và thường có lúa mì.

## 9. Đánh giá

So sánh ba phương pháp trên cùng hồ sơ và cùng danh sách món:

| Phương pháp | Mô tả |
|---|---|
| A. Hệ thống | Lập thực đơn bằng luật và tìm kiếm |
| B. Thực đơn có sẵn | Chọn trong 5 thực đơn của BTTH2 |
| C. Chỉ dùng LLM | Đưa hồ sơ và danh sách món, yêu cầu LLM tự lập thực đơn |

Dữ liệu gồm 30 golden cases dùng cho cả ba phương pháp và 300 hồ sơ ngẫu nhiên dùng cho A và B.

| Chỉ số | Ý nghĩa | Mục tiêu của A |
|---|---|---|
| Vi phạm ràng buộc | Tỷ lệ thực đơn có món dị ứng, sai chế độ ăn hoặc cần tránh | 0% |
| Có kết quả | Tỷ lệ hồ sơ hợp lệ nhận được thực đơn | Đo và báo cáo |
| Đạt năng lượng | Tỷ lệ thực đơn trong khoảng 90–110% | Cao hơn B |
| Giải thích đúng | Mọi luật và dữ kiện được nêu đều có thật và khớp kết luận | 100% |
| Thời gian | Từ lúc gửi hồ sơ tới lúc có thực đơn, không tính LLM | Dưới 3 giây |

Đáp án golden do người làm dataset viết **trước khi** chạy hệ thống, để phép thử độc lập với người viết mã. Kết quả được báo cáo đúng như đo được, kể cả khi không đạt mục tiêu.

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

## 12. Nguồn cần đối chiếu ở PR 3

- Nhu cầu năng lượng người Việt Nam, đủ các nhóm tuổi từ 15 trở lên: [bảng dẫn lại từ Viện Dinh dưỡng](https://tamanhhospital.vn/1-ngay-can-bao-nhieu-calo/).
- Năng lượng nhóm 20–60 tuổi và tỷ lệ đạm–béo–bột đường: [phụ lục Công văn 1354/ATTP-NĐTT, 14/7/2021](https://bk.laodongcongdoan.vn/apiservice@/fileclick&i=222460).
- Hai tài liệu lệch nhau ở nữ 30–49 tuổi vận động vừa (2.010 và 2.021 kcal), nên phải tìm bản gốc "Nhu cầu dinh dưỡng khuyến nghị cho người Việt Nam" trước khi đưa vào KB.
