#import "../core/khoi.typ": *

#heading(level: 1, numbering: none)[MỞ ĐẦU]

"Hôm nay ăn gì?" là câu hỏi lặp lại mỗi ngày, nhưng trả lời cho đúng thì không đơn giản. Một thực đơn tốt phải thỏa cùng lúc nhiều điều kiện: không có chất gây dị ứng, đúng kiểu ăn, đủ năng lượng, cân đối giữa đạm, béo và bột đường, phù hợp mục tiêu sức khỏe, và người ăn phải thấy ngon miệng. Điều kiện khó nhất lại là điều kiện dễ bị bỏ sót nhất: chất gây dị ứng thường không nằm ở nguyên liệu chính mà nằm trong gia vị. Một bát canh bí ngòi quấn tôm trông không liên quan gì đến sữa, nhưng nhãn của loại hạt nêm dùng để nêm canh lại khuyến cáo người nhạy cảm với sữa.

Đồ án xây dựng một *hệ cơ sở tri thức* giải bài toán trên. Tri thức về món ăn, nguyên liệu, dị nguyên và nhu cầu dinh dưỡng được biểu diễn tường minh bằng khái niệm, quan hệ, sự kiện và luật, mỗi đơn vị tri thức đều có nguồn. Bộ suy diễn dùng tri thức đó để loại món không an toàn, tính nhu cầu của từng người, lập thực đơn ba bữa, xếp hạng và *giải thích được vì sao*. Mô hình ngôn ngữ lớn (LLM) chỉ đóng vai trò người kể lại kết luận bằng lời tự nhiên, và lời kể phải qua kiểm chứng trước khi đến người dùng.

*Các nội dung bắt buộc của đề tài và vị trí trình bày.* @tab:content-map đối chiếu từng yêu cầu của đồ án với chương, mục tương ứng để tiện theo dõi.

#bang((4.3cm, 1fr, 3.6cm), (left, left, left), ([Yêu cầu], [Nội dung trình bày], [Vị trí]),
  [Mục tiêu], [Đặt vấn đề, phát biểu bài toán, mục tiêu, phạm vi], [@sec:van-de, @sec:phat-bieu, @sec:muc-tieu],
  [Thu thập tri thức], [Nguồn tri thức, quy trình thu thập và làm sạch 492 món, các giả định, 30 nguồn có dẫn chứng], [@sec:thu-thap],
  [Mô hình biểu diễn tri thức], [Bộ năm $K = (C, A, "Rel", F, R)$: 11 khái niệm, 53 thuộc tính, 13 quan hệ, ngữ nghĩa ba giá trị], [@sec:mo-hinh],
  [Các luật suy luận], [22 luật chia thành ràng buộc, tính toán, xếp hạng; ngôn ngữ luật; kiểm tra tính nhất quán], [Chương 4],
  [Bài toán và các thuật giải], [Sáu bài toán: kiểm tra món, xếp hạng, lập thực đơn, hỏi lại, giải thích, kiểm tra tập luật; mỗi bài toán có phát biểu, thuật giải, ví dụ và phân tích], [Chương 5],
  [Kết hợp LLM], [Quy trình ba lớp kiểm soát: giới hạn đầu vào, đối chiếu đầu ra, phương án dự phòng], [Chương 6],
  [Sản phẩm: giao diện, CSDL tri thức, giải thích bằng văn bản tự nhiên], [Ứng dụng web, dòng lệnh; tổ chức cơ sở tri thức trên máy; giải thích theo mã luật và bằng lời], [Chương 6, Chương 7],
  [So sánh với giải pháp chỉ dùng LLM], [So sánh ba phương pháp trên 30 ca cố định, 300 hồ sơ ngẫu nhiên, cùng bốn phép kiểm chứng bổ sung], [Chương 8],
  cap: [Các yêu cầu của đề tài và vị trí trình bày trong báo cáo], size: 9.5pt) <tab:content-map>

*Cấu trúc báo cáo.* Chương 1 phát biểu bài toán và mục tiêu. Chương 2 trình bày cơ sở lý thuyết. Chương 3 mô tả việc thu thập tri thức và mô hình biểu diễn. Chương 4 trình bày tập luật và cách kiểm tra tính nhất quán của nó. Chương 5 trình bày các bài toán và thuật giải. Chương 6 nói về giải thích và kết hợp LLM. Chương 7 mô tả cài đặt và giao diện. Chương 8 là thực nghiệm và đánh giá. Chương 9 kết luận. Phần phụ lục ghi đầy đủ thuộc tính, đặc tả luật, các ca kiểm thử, kết quả từng ca đánh giá và hướng dẫn cài đặt.

Toàn bộ mã nguồn, cơ sở tri thức, kết quả đánh giá và tài liệu kỹ thuật được công bố tại GitHub `zaabinh/CS217-FoodNutritionKB` @cs217repo.

#pagebreak()
#heading(level: 1, numbering: none)[THÀNH VIÊN VÀ PHÂN CÔNG]

Đồ án được thực hiện từ ngày 13/10/2026 đến ngày 25/12/2026. @tab:phan-cong ghi phần phụ trách của từng thành viên theo phân công của nhóm, đối chiếu với lịch sử mã nguồn trên hai kho GitHub của đồ án.

#bang((2.7cm, 1.75cm, 3.2cm, 1fr), (left, center, left, left), ([Họ và tên], [MSSV], [Phụ trách], [Công việc]),
  [Đoàn Hữu Gia Bình], [24520192], [Thu thập tri thức và dữ liệu món ăn],
  [Khởi tạo kho mã nguồn. Xây dựng quy trình thu thập công thức từ Món Ngon Mỗi Ngày; chép 409 món của Viện Dinh dưỡng từ ảnh; trích Bảng thành phần thực phẩm Việt Nam 2007, đối chiếu với USDA và CSDL trực tuyến của Viện Dinh dưỡng. Chuẩn hóa tên nguyên liệu, quy đổi đơn vị. Tạo bộ 492 món làm dữ liệu gốc của hệ thống và 30 hồ sơ mẫu, trong đó 20 hồ sơ dùng cho đánh giá. Cung cấp ảnh nhãn sản phẩm. Cài đặt thuật toán tính bao đóng.],
  [Nguyễn Thái Bảo], [24520173], [Khái niệm, quan hệ, ràng buộc ban đầu],
  [Soạn bản đầu của cơ sở tri thức: khái niệm, quan hệ, sự kiện, tập luật nền và 10 ca kiểm thử đầu tiên cùng tài liệu. Xác định miền, miền giá trị, bội số và ràng buộc của quan hệ. Điều chỉnh luật R07, R08; cập nhật mô tả mô hình. Cài đặt thuật toán tối ưu tập luật.],
  [Võ Hoài Chiều], [24520220], [Mô hình biểu diễn, luật IF–THEN],
  [Tham gia xây dựng mô hình biểu diễn tri thức và đặc tả luật IF–THEN. Cài đặt thuật toán phát hiện luật mâu thuẫn, dùng trong phần kiểm tra tập luật.],
  [Bùi Huy Chương], [24520230], [Suy diễn, lập thực đơn, giao diện, đánh giá],
  [Ngôn ngữ luật thực thi, bộ kiểm tra cơ sở tri thức, suy diễn tiến, suy diễn lùi, cơ chế giải thích. Bổ sung luật R11–R22. Thuật giải lập thực đơn bằng tìm kiếm chùm. Nhập và rà soát 408 món vào hệ thống. Tích hợp phần kiểm tra tập luật, cài đặt thuật toán phát hiện vòng lặp. Giao diện web, diễn giải bằng LLM. So sánh ba phương pháp, chương trình chấm độc lập, kiểm thử tự động. Tài liệu kỹ thuật, slide, tổng hợp báo cáo.],
  cap: [Thành viên và phân công công việc], size: 9.5pt) <tab:phan-cong>

*Khai báo sử dụng AI.* Nhóm có dùng công cụ AI hỗ trợ trong các việc: phân loại nguyên liệu theo nhóm và dị nguyên, điền lượt đầu của phiếu chấm độc lập ở @sec:phieu-cham, viết mã nguồn, soạn tài liệu và báo cáo. Các kết quả do AI tạo ra được nhóm rà soát lại; mức độ tin cậy của từng phần được nói rõ tại nơi sử dụng.
