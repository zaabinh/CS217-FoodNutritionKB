# Ngữ cảnh để sửa báo cáo CS217

File này dành cho thành viên nhóm và cho công cụ AI (Claude Code, …) khi sửa báo cáo. Đọc hết file này trước khi sửa. Cập nhật lần cuối: 25/12/2026.

## 1. Thông tin chung

- Môn: Các hệ cơ sở tri thức, CS217.R11, HK1 2026–2027. GVHD: PGS. TS. Nguyễn Đình Hiển.
- Đề tài: Hệ thống tư vấn dinh dưỡng và gợi ý thực đơn dựa trên tri thức.
- Nhóm 1: Đoàn Hữu Gia Bình, Nguyễn Thái Bảo, Võ Hoài Chiều, Bùi Huy Chương.
- Mã nguồn: https://github.com/zaabinh/CS217-FoodNutritionKB. Bài kiểm tra tập luật: https://github.com/KarryChuong/CS217-RuleBase-Consistency
- Báo cáo mô tả hệ thống ở nhánh `main`, commit `6d750bc`.

**Các mục đề tài bắt buộc** (Bảng 1 trong báo cáo chỉ vị trí từng mục, không được xóa mất mục nào): mục tiêu; thu thập tri thức; mô hình biểu diễn tri thức; các luật suy luận; bài toán và thuật giải; kết hợp LLM; sản phẩm gồm giao diện, CSDL tri thức, giải thích bằng văn bản tự nhiên; so sánh với giải pháp chỉ dùng LLM.

## 2. Hệ thống trong một đoạn

Người dùng nhập hồ sơ (tuổi, giới, vận động, dị ứng, kiểu ăn, món tránh, mục tiêu). Luật loại món không an toàn, tính nhu cầu năng lượng; tìm kiếm chùm ghép thực đơn ba bữa; thực đơn được đưa lại cho luật kiểm chứng và xếp hạng. LLM chỉ kể lại kết quả bằng lời, và lời kể được đối chiếu với dữ kiện.

Bốn ý cốt lõi, sửa câu chữ thì giữ đúng nghĩa:

1. **"Chưa biết" khác "không có".** Thiếu dữ liệu dị nguyên thì món là *cần xem xét*, không bao giờ là an toàn (luật R05).
2. **Tìm kiếm đề xuất, luật quyết định.**
3. **LLM đứng ngoài suy diễn.** Không chọn món, không xét dị ứng, không tính toán.
4. **Ràng buộc cứng trước, ưu tiên sau.** Sở thích không gỡ được kết luận loại món.

## 3. Cấu trúc báo cáo

Viết bằng Typst. `main.pdf` là bản đã biên dịch.

| Tệp | Nội dung |
| --- | --- |
| `main.typ` | Trang bìa, danh mục từ viết tắt, thứ tự các chương |
| `chapters/00.typ` | Mở đầu, bảng đối chiếu yêu cầu, bảng phân công, khai báo dùng AI |
| `chapters/01.typ` | Tổng quan: đặt vấn đề, phát biểu bài toán, mục tiêu, phạm vi |
| `chapters/02.typ` | Cơ sở lý thuyết |
| `chapters/03.typ` | Thu thập và biểu diễn tri thức |
| `chapters/04.typ` | Tập luật, xếp hạng, kiểm tra tập luật |
| `chapters/05.typ` | Sáu bài toán và thuật giải |
| `chapters/06.typ` | Giải thích và kết hợp LLM |
| `chapters/07.typ` | Cài đặt, giao diện, kiểm thử |
| `chapters/08.typ` | Thực nghiệm và đánh giá |
| `chapters/09.typ` | Kết luận, hạn chế, hướng phát triển |
| `chapters/phu-luc.typ` | Phụ lục A–H, trích từ dữ liệu; hạn chế sửa tay |
| `core/khoi.typ` | Hàm vẽ bảng, hình, thuật toán, sơ đồ |
| `ref.bib` | Tài liệu tham khảo |
| `assets/figures/` | Biểu đồ và ảnh giao diện |

## 4. Cách biên dịch

- VS Code: cài extension **Tinymist Typst**, mở thư mục chứa `main.typ`, mở `main.typ`, chọn xuất PDF.
- Hoặc dòng lệnh, đứng tại thư mục chứa `main.typ`: `typst compile main.typ`

Sửa xong phải biên dịch lại, xem trang vừa sửa có tràn bảng hay lỗi tham chiếu không.

## 5. Quy ước khi viết

- Tiếng Việt, câu ngắn, xưng "nhóm". Số kiểu Việt Nam: `2.124`, `0,9`.
- Bảng: `#bang((độ rộng cột), (căn lề), ([Tiêu đề], …), [ô], …, cap: [Chú thích]) <tab:ten>`
- Hình: `#hinh("ten.png", width: 90%, cap: [Chú thích]) <fig:ten>`
- Nhắc tới bằng `@tab:ten`, `@fig:ten`, `@sec:ten`; trích tài liệu bằng khóa trong `ref.bib`, ví dụ `@byt2016rda`. Không gõ tay số bảng, số hình.
- Không đổi hoặc xóa nhãn `<…>` nếu chưa tìm hết chỗ đang nhắc tới nó.
- Tài liệu tham khảo mới phải có thật và đã mở ra kiểm tra.

## 6. Số liệu chuẩn

Các con số này lặp lại ở nhiều chương. Sửa một chỗ thì tìm và sửa hết. **Không tự đổi số nếu chưa chạy lại để có kết quả mới.**

**Cơ sở tri thức:** 11 khái niệm, 53 thuộc tính, 13 quan hệ, 22 luật (8 bắt buộc, 7 tính toán, 7 ưu tiên), 47 luật mệnh đề; 421 món (218 Món Ngon Mỗi Ngày, 190 Viện Dinh dưỡng, 13 nhóm soạn); 354 thực phẩm; 2.124 bản ghi hàm lượng; 9.126 cạnh khẳng định, 11 cạnh phủ định; 30 nguồn.

**So sánh trên 30 ca** (23 ca lập thực đơn, 7 ca phải từ chối):

| | Hệ thống | Thực đơn có sẵn | Chỉ dùng LLM |
| --- | --- | --- | --- |
| Vi phạm an toàn | 0/23 | 0/23 | 4/21 |
| Đủ năng lượng | 23/23 | 0/23 | 21/23 |
| Cân đối ba chất | 22/23 | 5/23 | 19/23 |
| Dùng được ngay | 23/23 | 0/23 | 15/23 |
| Từ chối đúng | 7/7 | 7/7 | 6/7 |

**300 hồ sơ ngẫu nhiên:** 0 vi phạm, 300/300 đủ năng lượng, 293/300 cân đối, trung vị 1,3 giây.

**Khác:** phiếu chấm trùng 118/140 (84%); 20 lời kể của LLM: 17 đạt lần đầu, 3 đạt sau khi viết lại; 313 kiểm thử đều đạt.

**Nguồn của số liệu:** đa số nằm trong `docs/evaluation.md`, `docs/` và `kb/` của kho mã nguồn. Riêng mục 8.6 (ảnh hưởng từng loại dị ứng), mục 8.7 (thử bỏ từng phần của tìm kiếm chùm) và bảng mức khác nhau giữa ba thực đơn ở mục 5.4.4 được chạy thêm khi viết báo cáo, mã chạy chưa có trong kho.

## 7. Những chỗ dễ viết sai

- Ba thực đơn **không** luôn khác nhau ít nhất 5 món. Đó là ngưỡng ban đầu, được nới dần; 121/300 hồ sơ đạt từ 5 món, thấp nhất là 2 món.
- 84% là **mức trùng** với phiếu chấm, không phải độ chính xác. Phiếu do AI điền lượt đầu, nhóm rà lại, chưa có chuyên gia xác nhận.
- "0 vi phạm" đo việc áp dụng đúng dữ liệu. Viết là "tỷ lệ thật dưới khoảng 1% với độ tin cậy 95%", không viết "an toàn tuyệt đối".
- Tìm kiếm chùm **không** bảo đảm tối ưu.
- Chia theo khoảng năng lượng chưa cho lợi ích đo được; phương án đa dạng thì có.
- So sánh với LLM chỉ có một mô hình (`gpt-6-luna`), một lượt chạy. Giữ câu nêu giới hạn này.
- Hệ thống chỉ để tham khảo, cho người từ 18 tuổi khỏe mạnh.

## 8. Việc cần nhóm rà lại

- [ ] Mỗi người đọc và sửa dòng của mình trong bảng phân công (`chapters/00.typ`).
- [ ] Cả nhóm thống nhất đoạn khai báo sử dụng AI (`chapters/00.typ`).
- [ ] Đọc lại các chương gắn với phần mình làm.
- [ ] Biên dịch lại và đọc PDF lần cuối trước khi nộp.

## 9. Khi nhờ AI sửa

Câu lệnh mẫu: *"Đọc NGU_CANH.md, sau đó sửa [mục nào] trong [tệp nào] để [muốn gì]. Chỉ sửa đúng phần đó, giữ nguyên số liệu và nhãn, biên dịch lại để kiểm tra."*

Không đưa khóa API hay tệp `.env` vào kho. Đọc lại phần AI viết trước khi commit.
