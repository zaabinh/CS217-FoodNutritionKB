#import "lib.typ": *
#import "core/khoi.typ": *

// 1. Cấu hình giao diện và typography
#show: report.with(theme: "academic", draft: false)
#set heading(supplement: [Mục])
#set math.equation(numbering: "(1)", supplement: [công thức])
#show raw: set text(font: ("Consolas", "Courier New", "Liberation Mono", "DejaVu Sans Mono"))
#show figure.caption: set text(size: 11pt)
#show figure.caption: set par(justify: false, first-line-indent: 0pt)

// 2. Trang bìa
#report-cover(
  course-name: "Các hệ cơ sở tri thức",
  course-id: "CS217.R11",
  title: block(width: 92%, {
    set par(justify: false, first-line-indent: 0pt)
    set text(size: 15pt)
    align(center)[Hệ thống tư vấn dinh dưỡng \ và gợi ý thực đơn \ dựa trên tri thức]
  }),
  instructor: "PGS. TS. Nguyễn Đình Hiển",
  group-name: "Nhóm 1",
  members: (
    ("Đoàn Hữu Gia Bình", "24520192"),
    ("Nguyễn Thái Bảo", "24520173"),
    ("Võ Hoài Chiều", "24520220"),
    ("Bùi Huy Chương", "24520230"),
  ),
  date: "Thành phố Hồ Chí Minh, Tháng 12, năm 2026",
  logo: read("assets/LOGO_UIT.PNG", encoding: none),
)

// 3. Phần mở đầu
#pagebreak()
#outline(depth: 3)

#list-of-tables()
#list-of-figures()
#list-of-abbreviations((
  AI: ("Artificial Intelligence", "Trí tuệ nhân tạo; trong báo cáo chỉ mô hình ngôn ngữ"),
  BMI: ("Body Mass Index", "Chỉ số khối cơ thể, kg/m²"),
  CSDL: ("Database", "Cơ sở dữ liệu"),
  CSTT: ("Knowledge Base", "Cơ sở tri thức"),
  CWA: ("Closed World Assumption", "Giả thiết thế giới đóng"),
  DSL: ("Domain-Specific Language", "Ngôn ngữ đặc tả riêng cho một miền"),
  FDA: ("Food and Drug Administration", "Cục Quản lý Thực phẩm và Dược phẩm Hoa Kỳ"),
  LLM: ("Large Language Model", "Mô hình ngôn ngữ lớn"),
  NHS: ("National Health Service", "Dịch vụ Y tế Quốc gia Vương quốc Anh"),
  PAL: ("Physical Activity Level", "Hệ số hoạt động thể lực"),
  RDA: ("Recommended Dietary Allowance", "Nhu cầu dinh dưỡng khuyến nghị"),
  REE: ("Resting Energy Expenditure", "Năng lượng tiêu hao khi nghỉ"),
  UL: ("Tolerable Upper Intake Level", "Giới hạn tiêu thụ tối đa"),
  USDA: ("United States Department of Agriculture", "Bộ Nông nghiệp Hoa Kỳ"),
))

#pagebreak()
#include "chapters/00.typ"

// 4. Nội dung các chương
#pagebreak()
#set page(numbering: "1")
#counter(page).update(1)
#include "chapters/01.typ"
#pagebreak()
#include "chapters/02.typ"
#pagebreak()
#include "chapters/03.typ"
#pagebreak()
#include "chapters/04.typ"
#pagebreak()
#include "chapters/05.typ"
#pagebreak()
#include "chapters/06.typ"
#pagebreak()
#include "chapters/07.typ"
#pagebreak()
#include "chapters/08.typ"
#pagebreak()
#include "chapters/09.typ"

// 5. Tài liệu tham khảo và phụ lục
#pagebreak()
#bibliography("ref.bib", title: "TÀI LIỆU THAM KHẢO", style: "ieee", full: false)

#pagebreak()
#include "chapters/phu-luc.typ"
