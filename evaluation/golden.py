"""Phiếu chấm độc lập: đánh giá từng món mà không xem kết luận của hệ thống, rồi so hai bên.

  python evaluation/golden.py sheet                    # tạo dist/phieu_cham_tay.xlsx để gửi người chấm
  python evaluation/golden.py read <phiếu> --by "..."  # đọc phiếu đã điền, ghi evaluation/golden.json

Bộ chấm trong judge.py dùng chung dữ liệu với hệ thống, nên không thấy được lỗi của chính dữ liệu, ví dụ
quên ghi nước mắm có cá. Người chấm đọc tên nguyên liệu và tự quyết, nên thấy được.
Cần: pip install -r requirements-eval.txt
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from collections import Counter
from pathlib import Path

from judge import Judge, full_id
from profiles import SEED, fixed_cases

ROOT = Path(__file__).resolve().parent.parent
SHEET, ANSWERS = ROOT / "dist" / "phieu_cham_tay.xlsx", ROOT / "evaluation" / "golden.json"
PER_CASE, BLOCKED = 7, 4        # mỗi ca bảy món, khoảng bốn món có vấn đề theo dữ liệu
PER_FOOD = 4                    # một nguyên liệu không là thủ phạm quá bốn lần, để phiếu không toàn hạt nêm
YES, NO, UNSURE = "Được", "Không", "Không chắc"
COLUMNS = ("STT", "Người ăn", "Món", "Nguyên liệu, từ nhiều tới ít", "Ăn được không?", "Vì nguyên liệu nào?", "Ghi chú", "Mã ca", "Mã món")
FIRST_ROW = 2
GUIDE = (
    ("Phiếu chấm tay: món này người đó ăn được không?", "title"),
    ("Đáp án của bạn dùng để kiểm tra hệ thống, nên đừng mở ứng dụng, đừng xem dữ liệu trong repo và đừng hỏi người viết mã khi đang chấm.", ""),
    ("Cách điền", "head"),
    ("1. Mở trang “Chấm”. Mỗi dòng là một người và một món. Đọc cột Nguyên liệu rồi chọn ở cột “Ăn được không?”.", ""),
    ("2. Chọn “Không” thì ghi nguyên liệu gây ra vào cột bên cạnh. Chỉ cần sửa ba cột màu vàng.", ""),
    ("3. Gặp sản phẩm đóng gói như hạt nêm, nước tương, gia vị lẩu, xốt, giò chả: tra thành phần trên nhãn hoặc trên mạng.", ""),
    ("4. Tra rồi vẫn không rõ thì chọn “Không chắc”. Đừng đoán.", ""),
    ("Quy ước", "head"),
    ("Chỉ xét dị ứng, kiểu ăn và món cần tránh. Không xét ngon dở, calo hay mục tiêu.", ""),
    ("Dị ứng: chỉ cần một ít trong gia vị hoặc nước chấm cũng là không ăn được.", ""),
    ("Hải sản giáp xác là tôm, cua, tép, ghẹ. Mực, ốc, nghêu không tính là giáp xác.", ""),
    ("Hạt cây là hạt điều, hạnh nhân, óc chó. Đậu phộng và mè tính riêng.", ""),
    ("Ăn chay lacto-ovo: ăn được trứng và sữa; không ăn thịt, cá, hải sản, nước mắm, mỡ heo.", ""),
    ("Thuần chay: chỉ ăn thực vật; không trứng, sữa, mật ong.", ""),
    ("Ví dụ một dòng đã điền", "head"),
    ("Người dị ứng cá, món Đậu hũ sốt cà, nguyên liệu Đậu hũ, Cà chua, Nước mắm  →  Không  |  Nước mắm", ""),
)


def restricted(profile: dict) -> bool:
    return bool(profile["diet"] != "ordinary" or profile["allergies"] or profile["avoid"])


def pick(judge: Judge) -> list[tuple[str, str]]:
    """Các cặp (ca, món) cần chấm. Món có vấn đề thì ưu tiên món mà cái tên không lộ ra nguyên liệu gây hại."""
    rnd, used, rows = random.Random(SEED), Counter(), []
    for case, profile in fixed_cases().items():
        if judge.must_refuse(profile) or not restricted(profile):
            continue
        dishes = sorted(judge.dishes)
        rnd.shuffle(dishes)
        blamed = {d: {f for f, _ in judge.problems(profile, d)} for d in dishes}

        def hidden(dish):
            name = judge.dishes[dish]["name"].lower()
            return not any(judge.foods[f]["common_name"].lower() in name for f in blamed[dish])

        chosen = []
        for dish in sorted((d for d in dishes if blamed[d]), key=lambda d: not hidden(d)):
            if len(chosen) < BLOCKED and all(used[f] < PER_FOOD for f in blamed[dish]):
                chosen.append(dish)
                used.update(blamed[dish])
        seen = {d for _, d in rows}
        chosen += sorted((d for d in dishes if not blamed[d]), key=lambda d: d in seen)[:PER_CASE - len(chosen)]
        rnd.shuffle(chosen)
        rows += [(case, d) for d in chosen]
    return rows


def person(judge: Judge, names: dict, profile: dict) -> str:
    """'Thuần chay, dị ứng đậu phộng': chỉ nêu điều cần xét."""
    parts = [names[full_id("diet_", profile["diet"])]] if profile["diet"] != "ordinary" else []
    if profile["allergies"]:
        parts.append("dị ứng " + " và ".join(names[full_id("allergen_", a)].lower() for a in profile["allergies"]))
    if profile["avoid"]:
        parts.append("tránh " + " và ".join(judge.foods[full_id("food_", f)]["common_name"].lower() for f in profile["avoid"]))
    text = ", ".join(parts)
    return text[:1].upper() + text[1:]


def write_sheet(judge: Judge, names: dict, path: Path) -> int:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.worksheet.datavalidation import DataValidation

    rows, cases = pick(judge), fixed_cases()
    book = Workbook()
    guide, sheet = book.active, book.create_sheet("Chấm")
    guide.title, last = "Hướng dẫn", FIRST_ROW + len(rows) - 1
    guide.column_dimensions["A"].width = 110
    looks = {"title": Font(name="Arial", size=16, bold=True), "head": Font(name="Arial", size=12, bold=True), "": Font(name="Arial", size=11)}
    for i, (text, look) in enumerate(GUIDE, 1):
        cell = guide.cell(i, 1, text)
        cell.font, cell.alignment = looks[look], Alignment(wrap_text=True, vertical="top")
    done = guide.cell(len(GUIDE) + 2, 1, f"=\"Đã chấm \"&COUNTA('Chấm'!E{FIRST_ROW}:E{last})&\" trên {len(rows)} dòng\"")
    done.font = looks["head"]
    guide.sheet_view.showGridLines = False

    line = Border(bottom=Side(style="thin", color="D9D9D9"))
    for column, (title, width) in enumerate(zip(COLUMNS, (6, 30, 30, 62, 16, 26, 26, 9, 14)), 1):
        cell = sheet.cell(1, column, title)
        cell.font, cell.fill = Font(name="Arial", size=11, bold=True, color="FFFFFF"), PatternFill("solid", fgColor="17301F")
        cell.alignment = Alignment(vertical="center", wrap_text=True)
        sheet.column_dimensions[cell.column_letter].width = width
    for i, (case, dish) in enumerate(rows, 1):
        foods = ", ".join(judge.foods[f]["name"] for f, _ in sorted(judge.recipe[dish], key=lambda x: -x[1]))
        values = (i, person(judge, names, cases[case]), judge.dishes[dish]["name"], foods, None, None, None, case, dish)
        for column, value in enumerate(values, 1):
            cell = sheet.cell(FIRST_ROW + i - 1, column, value)
            cell.font = Font(name="Arial", size=11 if column < 8 else 8, color="000000" if column < 8 else "A6A6A6")
            cell.alignment, cell.border = Alignment(wrap_text=column < 8, vertical="top", horizontal="center" if column == 1 else None), line
            if column in (5, 6, 7):
                cell.fill = PatternFill("solid", fgColor="FFF8DC")
        sheet.row_dimensions[FIRST_ROW + i - 1].height = 15 * max(1, -(-len(foods) // 58), -(-len(values[1]) // 27), -(-len(values[2]) // 27)) + 4
    choice = DataValidation(type="list", formula1=f'"{YES},{NO},{UNSURE}"', allow_blank=True, showErrorMessage=True,
                            errorTitle="Chọn trong danh sách", error=f"Chỉ chọn {YES}, {NO} hoặc {UNSURE}.")
    sheet.add_data_validation(choice)
    choice.add(f"E{FIRST_ROW}:E{last}")
    sheet.freeze_panes = "D2"
    sheet.page_setup.orientation, sheet.page_setup.fitToWidth, sheet.page_setup.fitToHeight = "landscape", 1, 0
    sheet.sheet_properties.pageSetUpPr.fitToPage = True
    path.parent.mkdir(exist_ok=True)
    book.save(path)
    return len(rows)


def read_sheet(path: Path) -> list[dict]:
    """Các dòng đã chấm. Báo lỗi rõ nếu phiếu còn thiếu hoặc bị sửa mã."""
    from openpyxl import load_workbook

    sheet = load_workbook(path, data_only=True)["Chấm"]
    rows, problems = [], []
    for number, row in enumerate(sheet.iter_rows(min_row=FIRST_ROW, max_col=len(COLUMNS), values_only=True), FIRST_ROW):
        if row[7] is None and row[8] is None:
            continue
        answer = str(row[4] or "").strip().capitalize()
        if answer not in (YES, NO, UNSURE):
            problems.append(f"dòng {number}: {'chưa chấm' if not answer else repr(row[4])}")
        rows.append({"case": row[7], "dish": row[8], "sheet": answer, "because": str(row[5] or "").strip(), "note": str(row[6] or "").strip()})
    if problems:
        raise SystemExit(f"Phiếu còn {len(problems)} dòng chưa dùng được: " + "; ".join(problems[:10]))
    return rows


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Tạo phiếu chấm tay hoặc đọc phiếu đã điền.")
    parser.add_argument("action", choices=["sheet", "read"])
    parser.add_argument("path", nargs="?", type=Path)
    parser.add_argument("--by", default="", help="phiếu được điền thế nào, ví dụ 'AI điền, nhóm rà soát lại'; được ghi vào báo cáo")
    args = parser.parse_args(argv)
    from methods import Advisor

    advisor, judge = Advisor(), Judge()
    if args.action == "sheet":
        names = {x["id"]: x["name"] for concept in ("allergen", "diet_pattern") for x in advisor.kb.items(concept)}
        path = args.path or SHEET
        print(f"Đã tạo {path} gồm {write_sheet(judge, names, path)} dòng.")
        return 0
    if not args.path:
        parser.error("thiếu đường dẫn tới phiếu đã điền")
    if not args.by.strip():
        parser.error("cần --by để báo cáo ghi đúng phiếu được điền thế nào")
    rows = read_sheet(args.path)
    seen, cases = {}, fixed_cases()
    verdict = {"eligible_in_model": YES, "rejected": NO, "requires_review": UNSURE}
    for row in rows:                                    # bỏ mục tiêu dinh dưỡng, vì người chấm chỉ xét ăn được hay không
        case = row["case"]
        seen[case] = seen.get(case) or advisor.consult({**cases[case], "goal": "none"})
        row["system"] = verdict[seen[case].result.status(row["dish"])]
        row["system_because"] = list(dict.fromkeys(judge.foods[f]["name"] for f, _ in judge.problems(cases[case], row["dish"])))
    body = ",\n".join("  " + json.dumps(r, ensure_ascii=False) for r in rows)
    ANSWERS.write_text(f'{{\n "by": {json.dumps(args.by, ensure_ascii=False)},\n "rows": [\n{body}\n ]\n}}\n', encoding="utf-8", newline="\n")
    same = sum(r["sheet"] == r["system"] for r in rows)
    print(f"Đã ghi {ANSWERS.name}: {len(rows)} dòng, hệ thống trùng với phiếu {same}. Chạy evaluation/report.py để đưa vào báo cáo.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
