# FINAL REPORT — Dựng lại FoodNutritionKB theo `data/pipeline.md`

**Thử nghiệm SOT02 + USDA SR28.** Khi bỏ chặn theo dòng, 2.369/2.490 món có ước tính theo gram; **148 món đủ nguyên liệu chính** (`main_complete`). Sau khi nhân tỷ lệ ăn được cho gram ghi khi mua, áp các alias người duyệt và hệ số ớt sừng 45 g/trái (19/12), P3 chính thức có **15 món đạt** (49 mã SOT02), còn xa quota 150. [Báo cáo thử nghiệm](P3_USDA_ESTIMATE.md)

**Cập nhật 20/12/2026: KB V1 `PASS`.** `build/v1/kb` (cách tính ước lượng, thêm món Viện Dinh dưỡng chép từ ảnh) đạt mọi quota: 492 món (240 SOT01, 252 Viện; 39 món ghép), 240 bữa, 60 thực đơn (50/6/4), 30 hồ sơ, 343 thực phẩm, 5.488 bản ghi hàm lượng (1.218 null). Validator 0 lỗi, 17 cảnh báo; 151 unit test OK. Báo cáo máy: `build/v1/build_report.json`. `kb/` chưa được thay và `package_kb.py` chưa chạy, chờ người duyệt. Phần dưới giữ lịch sử bản dựng chặt `build/kb`.

| Hạng mục | KB V1 (`build/v1/kb`) | Đích | Chênh |
|---|---:|---:|---:|
| Food | 343 | mã được món hợp lệ dùng | — |
| Nutrient / NutrientContent | 16 / 5488 | 16 / 16 × Food | 0 |
| Dish | 492 | 150, đủ mức tối thiểu 12 vai trò | 0 |
| Meal | 240 | 240 (phương án B) | 0 |
| Menu | 60 | 60 (50/6/4) | 0 |
| UserProfile | 30 | 30 | 0 |
| Kiểm thử | 151 unit test OK | — | — |

**Trạng thái bản dựng chặt `build/kb` (lịch sử): `BLOCKED`** (dish, meal, menu). Engine, luật, validator, pipeline và 30 hồ sơ đã xong và đạt kiểm thử. Quota món không đạt được từ hai nguồn được phép, nên `kb/` cũ **không** bị thay và `package_kb.py` **không** chạy (mục 9.3). Bản dựng riêng: `build/kb/`, báo cáo máy: `build/build_report.json`. Chi tiết từng phase: [CHECKPOINT.md](CHECKPOINT.md).

## Cập nhật 19/12/2026: SOT02 đổi sang BTP Việt Nam 2007

Bảng mới có 526 thực phẩm và tỷ lệ thải bỏ, nhưng P3 **vẫn BLOCKED với 0/2490 công thức hợp lệ**. Alias mới chỉ chuyển các tên trùng chính xác; còn 1300 tên giữ trạng thái `not_in_sot02` từ bảng 2013, dù bảng 2007 đã có nhiều nguyên liệu chặn hàng đầu.

Nếu giải quyết được, cận trên lạc quan là:

| Trường hợp | Số công thức tối đa |
|---|---:|
| Hết lỗi danh tính | ≤ 390 |
| Thêm tỷ lệ phần ăn được | ≤ 651 |

Hai mức này chưa được xác minh. Chi tiết, nutrient mapping và bước tiếp theo: [CHECKPOINT.md](CHECKPOINT.md).

Sau khi phân loại lại 2352 tên theo mã 2007 và thêm việc quy đổi đơn vị, P3 vẫn ở **0/2490**. Phần quy đổi gồm 58 hệ số được kiểm bằng code:

- 54 hệ số gram mỗi củ/quả/trái lấy từ USDA SR Legacy.
- 4 hệ số mật độ cho mL/L lấy từ FAO/INFOODS.

Dầu nấu thiếu lượng không còn làm loại công thức. Thử nghiệm cho thấy ngay cả khi coi mọi lượng gram là phần ăn được, cũng chỉ có 3 công thức hợp lệ. Vì vậy chặn chính vẫn là danh tính nguyên liệu: `ambiguous_match`, `not_in_sot02` và `unclassified`.

Phần dưới là kết quả trên SMILING 2013.

**Vòng 3 (19/12):** 116 hệ số quy đổi đã duyệt (muỗng M/m = 15/5 mL × mật độ FAO, chanh xanh, khẩu phần 10 quả chia
đều), 2631 tên mới được phân loại, sửa lỗi tách dấu phẩy thập phân. P3 vẫn **0/2490**. Ngay cả khi coi gia vị thơm là
seasoning, nhận mọi tên mơ hồ một ứng viên và coi mọi gram là phần ăn được, chỉ có 100 công thức đạt (< quota 150):
SOT02 2007 thiếu nhiều nguyên liệu phổ biến (sả, ớt hiểm, nấm kim châm, bột chiên giòn) và TC16 loại cả món khi thiếu một.

## 1. Kết quả so với đích (mục 1)

| Hạng mục | Thực tế (`build/kb`) | Đích | Chênh |
|---|---:|---:|---:|
| Food | 0 | mã SOT02 được món hợp lệ dùng | — |
| Nutrient | 16 | 16 | 0 |
| Dish | 0 | 150 (12 vai trò) | −150 (mọi vai trò thiếu đủ quota) |
| Meal | 0 | 120 | −120 (45 ô template × thời điểm × diet đều trống) |
| Menu | 0 | 30 (20/6/4) | −30 |
| UserProfile | 30 (27 tổ hợp + 3 biên) | 30 | 0 |
| Kiểm thử | 137 unit test OK; 24/24 ca đặc tả PASS | giữ suite cũ, mở rộng | — |

Validator trên `build/kb`: **0 lỗi, 0 cảnh báo** (79 thực thể, 66 cạnh). Dựng lại từ cùng snapshot cho `build/kb`, `dishes.json`, `meals_menus.json` và `users_approved.json` **giống hệt từng byte**.

## 2. Số liệu BLOCKED (mục 9.3)

- **URL đã xét:** 2490/2490 URL sitemap đã tải (0 lỗi) và 2490 trang đã parse. Có 2485 trang có nguyên liệu, 2422 có khẩu phần, 5 trang HTML lệch cấu trúc và 68 trang thiếu khẩu phần (cả hai loại đều chuyển review).
- **Công thức hợp lệ:** 0/2490 (2381 bị loại, 109 chờ review). **Mã SOT02 đã dùng:** 0.
- **Số dòng chặn theo loại:**

  | Loại | Số dòng |
  |---|---:|
  | `not_in_sot02` | 7822 |
  | `unclassified` | 5120 |
  | `missing_amount` | 2631 |
  | `missing_conversion` | 2483 |
  | `ambiguous_match` | 1643 |
  | `state_mismatch` | 765 |
  | `unknown_servings` | 68 |
  | `html_changed` | 5 |
  | `no_required` | 2 |
  | `oil_absorption` | 1 |

  Thêm 14 959 dòng gia vị được bỏ qua đúng quy tắc 4.1, có ghi lý do.
- **Nguyên liệu gây loại nhiều nhất:**

  | Nguyên liệu | Số công thức |
  |---|---:|
  | dầu ăn (phần lớn không ghi lượng) | 1538 |
  | cà rốt (thiếu tỷ lệ phần ăn được) | 474 |
  | tỏi băm | 469 |
  | hành tây | 467 |
  | ớt sừng | 374 |
  | hành tỏi băm | 283 |
  | cà chua | 262 |
  | hành tím băm | 260 |
  | bột năng | 252 |
  | trứng gà | 239 |
- **Cận trên là 0 món:** không công thức nào chỉ bị chặn bởi tên chưa phân loại. Lượt 8 đã phân loại đúng 32 tên của 8 công thức kiểu này, và cả 8 vẫn còn lỗi khác. Vì vậy phân loại nốt 5120 dòng còn lại không mở được món nào. Số lỗi chặn trên mỗi công thức:

  | Số lỗi chặn | Số công thức |
  |---:|---:|
  | 1 | 7 |
  | 2 | 20 |
  | 3 | 28 |
  | 4 | 131 |
  | 5–8 | phần lớn còn lại |

  Các ca 1 lỗi đã kiểm tay và đều hợp lệ. Ví dụ: trứng gà thiếu tỷ lệ phần ăn được, cá hú và hàu không có trong SOT02, một trang chỉ liệt kê sản phẩm gia vị.
- **Tỷ lệ thiếu theo chất:**
  - Trong Food đã dùng: không áp dụng, vì có 0 Food.
  - Trên toàn SOT02:

    | Chất | Số mã thiếu / 164 |
    |---|---:|
    | ENERC, PROTCNT, FAT, CHOCDF, FIBC, VITA_RAE, VITC | 0 |
    | CA, FE | 1 |
    | ZN, THIA, RIBF, NIA, VITB6A, DFE, VITB12 | 2 |
- **Model con:**
  - Phân loại thành phần: 9 lượt sub-agent (claude-opus-5-5) đề xuất 2083 tên. Code đã duyệt và nhận cả 2083 (0 bị từ chối), trong đó 1 tên bị hạ mức. Cộng 2 quyết định override có ghi lý do, tổng cộng 2085 alias.
  - Hồ sơ người dùng: 3 lượt × 10 hồ sơ, dùng nguyên văn prompt mục 8. Tất cả đạt kiểm tra code ngay lượt đầu, không phải sinh lại lần nào. Bản ghi đã duyệt cache tại `curation/users_approved.json`, kèm model, phiên bản prompt và sha256 của yêu cầu và phản hồi.
- **Kiểm thử:**
  - `python -m unittest discover -s tests -p "test_*.py"`: 106 chạy, 106 đạt, 0 lỗi.
  - `tests/update_case_results.py`: 24/24 PASS, và expected không bị ghi đè (diff rỗng).
  - Trên bản làm việc cô lập với `kb/` = `build/kb`, đủ 6 lệnh mục 9.3: validator 0 lỗi; unittest 106 OK với 1 skip (bản sao không có CSV SOT02 trong `data/`); 24/24 PASS; `users` liệt kê 30 hồ sơ; `demo` exit 0.
- **Bước chưa xác minh được trên dữ liệu thật:**
  - Lan truyền Dish → Meal → Menu, R06 trên suất/bữa/ngày, xếp hạng R07/R09/R14/R15/R20 và lọc bối cảnh (R16–R18).
  - R12R/R13 trên ứng viên thật, vì hai luật này duyệt theo từng Food.
  - Ca biên user_028 (thích món chứa dị nguyên) và user_030 (so ứng viên thiếu CA).

  Toàn bộ các phần trên đã kiểm bằng fixture biệt lập (TC02–TC14, TC18–TC24), nhưng chưa có ứng viên thật để chạy.

## 3. Mức đáp ứng đặc tả

| Mục | Đáp ứng |
|---|---|
| 1 / Trước khi sửa | Đã ghi baseline (65 test OK); PDF đã loại khỏi pipeline; `build/kb` dựng từ rỗng, không nối facts cũ |
| 2 SOT02 | Chỉ mục 164 mã, 16 tagname, kiểm tra Atwater 164/164. Số liệu thật lệch spec (CA 163/164, ZN 162/164) được giữ nguyên, không sửa nguồn |
| 3 SOT01 | Crawler lịch sự, có cache/resume và checkpoint theo batch. Parser DOM + JSON-LD, chống đếm đôi (TC15). Không commit HTML hay công thức nguyên văn (`build/` gitignore) |
| 4 Món | Đủ vai trò required/seasoning/sugar_context/discard, match exact/ambiguous/state_mismatch, chỉ quy đổi g/kg/mg khi không có hệ số đã duyệt. Gia vị bỏ qua vẫn được R01/R03/R05 kiểm (TC16, TC17, TC23, TC24). **Quota: BLOCKED** |
| 5 Cá nhân/bối cảnh | Profile, weight_goal, nutrition_goal và context 3 trường tách riêng; context không đổi trạng thái an toàn (TC18) |
| 6 Luật | R06, R11 (DGA + EER), R12/R12R/R13/R14, R19 nhu cầu, R20, đã đối chiếu số tay với nguồn (TC11–TC13, TC22). Ví dụ đối chiếu trên dữ liệu thật: user_002 có EER 2839,92 kcal, khớp phương trình DRI 2023 cho nam mức active |
| 7 Bữa/thực đơn | Generator có quota bảng 7.3/7.4/7.5, seed 217 và điều kiện dừng (TC20). **Không có món để sinh: BLOCKED** |
| 8 Hồ sơ | Đạt: 30 hồ sơ mới, 27 tổ hợp duy nhất, 3 ca biên (user_029 thiếu chiều cao), 3 giới, 7 mức vận động, tuổi 19–68, 14 người có dị ứng, có trạng thái unknown. Hai ca biên cần Dish/Food được hoãn có ghi lý do, không bịa ID |
| 9 Test | Giữ TC01–TC14, thêm TC15–TC24, mỗi mã một runner; expected tính độc lập; test không gọi model hay mạng |
| 9.3 Hoàn tất | **Chưa đủ điều kiện**: thiếu quota, nên không thay `kb/` và không đóng gói |

## 4. Hạn chế

- SOT02 chỉ có 164 mã. Bảng thiếu muối, nước mắm, hành tím, hành tây, gừng, sả, ớt, nấm, bột năng và nhiều loại cá, trong khi đây là nguyên liệu bắt buộc phổ biến của món Việt. Với quy tắc mục 4, một nguyên liệu bắt buộc thiếu mã sẽ làm hỏng cả món.
- Không có hệ số đổi muỗng, quả hay củ, cũng không có tỷ lệ phần ăn được có nguồn đúng thực phẩm (SMILING không có cột này). Vì vậy cà rốt, trứng và khoai còn vỏ đều bị review.
- Dầu chiên/xào thường được ghi trong mục "Gia vị" mà không có lượng, nên dầu ăn là tác nhân chặn số 1.
- Một số mã SOT02 có tên tiếng Việt và tiếng Anh lệch nhau (8019, 4082, 4018, 4044). Các mã này được để `ambiguous` thay vì đoán.
- TC23 tính được 19,86 kcal (397,2 kcal/100 g × 5 g), còn spec ghi 19,85. Chúng tôi giữ số tính từ nguồn.
- CLI mặc định vẫn đọc `kb/` cũ, vốn không hợp với schema mới. Khi chạy cần thêm `--kb build/kb`.

## 5. Việc còn lại

Các bước dưới đây cần nhóm quyết định trước, vì nằm ngoài quyền tự làm theo spec:

1. Gỡ blocker P3, chọn một trong các cách: (a) bổ sung mã hoặc phiên bản SOT02 phủ các nguyên liệu trên; (b) duyệt nguồn tỷ lệ phần ăn được và hệ số dụng cụ có trích dẫn, ghi vào `curation/conversions.json`; (c) người duyệt quyết định cách tính dầu chiên/xào không ghi lượng. Spec cấm tự thêm nguồn thứ ba hoặc nới quy tắc.
2. Sau đó chạy lần lượt: `merge_aliases.py` → `build_dishes.py` → `generate_meals_menus.py` → `generate_users.py prompts` → sinh lại hồ sơ có sở thích Food/Dish (hoàn tất user_028 và user_030) → `generate_users.py validate` → `build_kb.py`.
3. Khi bản dựng PASS: thay `kb/` bằng `build/kb`, chạy 6 lệnh mục 9.3 và `python src/package_kb.py`, rồi kiểm tra gói không kèm cache, PDF hay fixture.

Cách chạy lại toàn bộ pipeline: [README.md](../../README.md).
