# Audit SOT02 — Bảng thành phần thực phẩm Việt Nam 2007

Audit ngày 19/12/2026. Nguồn duy nhất của số liệu: Viện Dinh dưỡng, Bộ Y tế,
NXB Y học, 2007, `data/raw/BangTPthucphamVN.pdf` (bản sao nguyên vẹn từ
`data/pdf/BangTPthucphamVN.pdf`). SHA-256:
`6c4838ba5623df6d62b2bf4ef1a82968bbfad8a10980247c32b7e60c0c9ca281`.
PDF có **567 trang**. Phần mở đầu công bố **526 thực phẩm, 14 nhóm, 86 thành phần**.

## Những trang đã đọc

Đọc trực tiếp lớp chữ trang PDF 1–20: bìa, ban biên soạn, mục lục, lời nói đầu,
lịch sử, nguồn tham khảo, phương pháp, quy ước, danh sách nhóm 1 và 7 thực phẩm
đầu. Lấy thêm trang 50, 70, 100, 200, 280, 350, 450, 520, 550, 565, 567.
Đã render trang 8–11 và 14 để xác minh bố cục, phương pháp và số liệu; phần kiểm
30 thực phẩm phân tầng và các trang bất thường ghi riêng trong báo cáo validation.

## Bố cục và nhận diện

- Trang 8 (số in vii) nói mỗi thực phẩm có **một trang A4**, dữ liệu trên **100 g
  phần ăn được**, tên Việt/Anh, STT, mã BTP 2007 và thải bỏ (%).
- Trang bìa nhóm và danh sách tra cứu nằm xen giữa các trang thực phẩm.
  Không dùng công thức cộng cố định số trang. Nhận diện bằng nhãn STT, mã số,
  thải bỏ và lưới bảng; giữ cả trang PDF từ 1 và số trang in.
- Mã gồm nhóm ở phần nghìn và số thứ tự trong nhóm; mã vẫn là **chuỗi**.
  STT sách liên tục 1–526. Mã năm 2000 trong danh mục không thay mã năm 2007.
- Mỗi trang có hai nửa bảng độc lập, mỗi nửa gồm tên chất, đơn vị, giá trị, TLTK.
  Đọc theo **cột vật lý**, không coi cả hàng ngang là một chất. Năng lượng có
  hai dòng kcal/kJ nên 86 thành phần tạo **87 dòng số/trang**; một số nhãn acid béo xuống hai dòng.
- Nhóm 1–14 lần lượt công bố: 23, 26, 33, 126, 56, 14, 82, 59, 11, 9, 21,
  27, 23, 16 thực phẩm. Cộng đúng 526. Không tạo thêm dòng để bù số lượng.

## Trích chữ, font và số

`extract_text()` đọc được nội dung nhưng thứ tự dòng có thể đưa tên thực phẩm
vào giữa bảng. `extraction_mode="layout"` cải thiện vị trí, vẫn có lỗi dính
giá trị với TLTK, ví dụ trang 14: `Natri mg 31` thực tế là **3 mg, nguồn 1**;
`Vitamin C mg 01` là **0 mg, nguồn 1**. Không được đọc thành 31/1.

Font Unicode và TCVN3 trộn ngay trong một câu. Các font `Vn*` cho chuỗi
`G¹o nÕp c¸i`, `Th¶i bá`; đổi mã có điều kiện theo font, giữ chữ gốc và tên
font. Font `VnArialH*` dùng glyph hoa. Không áp dụng bảng chuyển mã lên Unicode.

Chiến lược chính là `pypdf` 7.4.1:

1. Lưu plain text, layout, span gốc, font và tọa độ từng trang.
2. Dùng visitor văn bản để phục hồi nhãn và tên, không dựa thứ tự nội bộ.
3. Đọc các đường kẻ dọc mảnh để xác định cột ĐV/giá trị/TLTK ở hai nửa bảng.
4. Đọc vị trí glyph số từ toán tử Tj/TJ, font Widths và trạng thái Tc/Tw/Tz.
   PDF dùng character spacing rất lớn để đặt `0` và `1` vào hai ô; tách
   glyph theo tọa độ, không đoán chữ số cuối là nguồn.
5. Ghép các ô theo cùng đường cơ sở, bảo toàn giá trị gốc, đơn vị và mã TLTK.

Không dùng OCR: lớp chữ đã đủ dữ kiện để khôi phục. PyMuPDF chỉ render ảnh
đối chiếu, không cung cấp hàm lượng thay cho pypdf. Không dùng model để sinh số.

## Quy ước nguồn

Trang 11: **`-` = chưa có dữ liệu**, **`0` = không có thành phần trong thực phẩm**.
Không đổi dấu gạch thành 0. Quy ước trace không được định nghĩa trong phần
hướng dẫn; nếu gặp ký hiệu khác thì giữ nguyên, chuyển null và báo kiểm tra.
TLTK là 1–7, giải thích ở trang 11; mã 3 chỉ số được sách tham khảo từ USDA SR18,
không phải dữ liệu mới do pipeline bổ sung. Giữ mã tham khảo của chính sách.

Thải bỏ `r%` cho tỷ lệ ăn được `1-r/100`. Không nhân lại tỷ lệ này vào hàm lượng
vốn đã trên 100 g ăn được. Chỉ áp dụng một lần cho khối lượng **mua vào** khi
công thức chứng minh lượng có vỏ/xương và đúng trạng thái; không dùng để đoán
khối lượng quả, củ, muỗng hoặc lượng dầu hấp thụ.

## Định nghĩa và mapping 16 chất

- Energy: lấy dòng **KCal**, không đổi từ dòng kJ. Trang 9 nêu 4 kcal/g protein,
  9 kcal/g lipid, 4 kcal/g glucid, 7 kcal/g cồn; 1 kcal = 4,184 kJ.
- Protein, Lipid, Ca, Fe, Zn, C, B1, B2, PP/niacin, B6, B12: đối chiếu tên và
  đơn vị trên trang; không lấy nhầm B5 thành B3 hoặc B9 thành B12.
- Trang 10: Glucid = 100 − (nước + protein + lipid + xơ + tro), trừ thêm cồn
  với đồ uống có cồn. Đây **không phải** CHOCDF. CHOCDF tổng theo sai phân gồm
  phần xơ đã trừ; có thể tính `Glucid + Celluloza` theo phép khử đại số từ
  công thức của sách, chỉ khi cả hai có số. Giữ glucid gốc riêng; kiểm Atwater
  bằng glucid gốc, không dùng CHOCDF sau cộng xơ.
- Celluloza (Fiber) chỉ mô tả phương pháp khối lượng, không nêu quy trình xơ thô acid/kiềm hay AOAC tổng xơ.
  **Quyết định 19/12/2026: FIBC = Celluloza** (người duyệt chấp nhận). Bằng chứng: SMILING 2013, cũng do Viện Dinh dưỡng
  biên soạn, ghi FIBC bằng đúng Celluloza 2007 ở 155/155 mã trùng tên. Vẫn là xơ thô, không đổi thành FIBTG hay dùng prefer_fiber.
- Dòng Vitamin A ghi **Retinol**, không phải RAE hoặc RE tổng. Sách mô tả
  HPLC và carotenoid riêng. Tính RAE = retinol + beta-caroten/12 + alpha-caroten/24
  + beta-cryptoxanthin/24 khi đủ bốn thành phần, cùng µg/100 g; thiếu một đầu vào
  thì null. Không dùng retinol đơn lẻ hoặc RE như RAE tổng.
- Có hai dòng **Folat (Folate)** và **Vitamin B9 (Folic acid)**. **Quyết định 19/12/2026: DFE = Folat**, lấy nguyên số
  (người duyệt chấp nhận). Bằng chứng: SMILING 2013 ghi DFE bằng Folat 2007 ở 84/87 mã trùng tên. Folic acid bằng 0 hoặc `-` ở
  cả 526 mã nên không cộng 1,7 × folic acid; không đếm đôi.

Nguồn kiểm chứng định nghĩa/công thức, không lấy số liệu thực phẩm từ các nguồn này:

- [FAO/INFOODS Food Matching v1.2, bảng carbohydrate](https://www.fao.org/fileadmin/templates/food_composition/documents/upload/INFOODSGuidelinesforFoodMatching_version_1_2.pdf):
  CHOCDF gồm xơ, CHOAVLDF trừ xơ.
- [Health Canada CNF, phần nutrients j và folate](https://www.canada.ca/en/health-canada/services/food-nutrition/healthy-eating/nutrient-data/canadian-nutrient-file-compilation-canadian-food-composition-data-users-guide.html):
  phân biệt RE/RAE và các phân đoạn folate.
- [NIH ODS, Vitamin A](https://ods.od.nih.gov/factsheets/vitamina-HealthProfessional/):
  hệ số carotenoid trong thực phẩm cho RAE.

Ngoài 16 chỉ số, cần báo riêng nước, tro, glucid gốc, celluloza, Mg, P, K, Na,
Cu, Se, B5, folate/folic acid, D/E/K, carotenoid, cholesterol, đường, acid béo,
acid amin, isoflavon, purin. Chưa thêm vào schema.
