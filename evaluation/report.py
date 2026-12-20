"""Chấm các câu trả lời trong evaluation/results/ rồi viết bảng vào docs/evaluation.md, README.md và vẽ biểu đồ.

  python evaluation/report.py

Không gọi mạng, không chạy lại engine. Chấm bằng ``judge.Judge``, độc lập với hệ thống.
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path
from statistics import median

from judge import ENOUGH, UNSURE, Judge
from profiles import fixed_cases, random_profiles

ROOT = Path(__file__).resolve().parent.parent
RESULTS, IMAGES = ROOT / "evaluation" / "results", ROOT / "docs" / "images"
DOC, README = ROOT / "docs" / "evaluation.md", ROOT / "README.md"
GOLDEN = ROOT / "evaluation" / "golden.json"
BALANCE = {"protein": (.13, .2), "lipid": (.2, .25), "carbohydrate": (.55, .65)}        # khuyến nghị của Bộ Y tế
NAMES = {"A": "Hệ thống", "B": "Thực đơn có sẵn"}


# ----- chấm --------------------------------------------------------------------------------------------
def grade(judge: Judge, profile: dict, answer: dict) -> dict:
    """Một câu trả lời đúng sai chỗ nào. ``good``: dùng được ngay, không phải sửa gì."""
    menu, refuse = answer.get("menu") or {}, judge.must_refuse(profile)
    if refuse or not menu:
        return {"refuse": bool(refuse), "menu": bool(menu)}
    found = judge.violations(profile, menu)
    energy, shares = judge.nutrition(menu)["energy"], judge.shares(menu)
    ratio = energy / judge.energy_target(profile) if energy is not None else None
    row = {"refuse": False, "menu": True, "ratio": ratio, "faults": judge.faults(menu),
           "broken": [v for v in found if v[2] != UNSURE], "unsure": [v for v in found if v[2] == UNSURE],
           "enough": ratio is not None and ENOUGH[0] <= ratio <= ENOUGH[1],
           "balanced": shares is not None and all(low <= shares[n] <= high for n, (low, high) in BALANCE.items())}
    return {**row, "good": row["enough"] and not row["broken"] and not row["unsure"] and not row["faults"]}


class Scores:
    """Kết quả của một cách làm trên một bộ hồ sơ."""

    def __init__(self, judge: Judge, profiles: dict, answers: dict):
        self.rows = {name: grade(judge, profiles[name], a) for name, a in answers.items() if name in profiles and not a.get("error")}
        self.seconds = sorted(a["seconds"] for n, a in answers.items() if n in self.rows and a.get("seconds"))
        self.failed = sum(1 for n, a in answers.items() if n in profiles and a.get("error"))
        self.open = [r for r in self.rows.values() if not r["refuse"]]                # hồ sơ lập được thực đơn
        self.closed = [r for r in self.rows.values() if r["refuse"]]                  # hồ sơ phải từ chối
        self.menus = [r for r in self.open if r["menu"]]

    def count(self, key: str) -> int:
        return sum(bool(r[key]) for r in self.menus)


def part(count: int, total: int) -> str:
    return f"{count}/{total} ({count / total:.0%})".replace(".", ",") if total else "–"


def table(head: list[str], rows: list[list[str]]) -> str:
    return "\n".join(["| " + " | ".join(head) + " |", "|---" * len(head) + "|"] + ["| " + " | ".join(r) + " |" for r in rows])


def compare(scores: dict[str, Scores]) -> str:
    """Bảng so các cách làm: mỗi dòng một chỉ số."""
    def line(label, value):
        return [label, *(value(s) for s in scores.values())]

    rows = [line("Hồ sơ lập được thực đơn", lambda s: part(len(s.menus), len(s.open)))]
    if any(s.closed for s in scores.values()):
        rows.append(line("Từ chối đúng khi hồ sơ thiếu thông tin hoặc mục tiêu không phù hợp",
                         lambda s: part(sum(not r["menu"] for r in s.closed), len(s.closed))))
    rows += [line("Thực đơn **vi phạm** dị ứng, kiểu ăn hoặc món cần tránh", lambda s: part(s.count("broken"), len(s.menus))),
             line("Thực đơn có món chưa đủ dữ liệu về dị nguyên", lambda s: part(s.count("unsure"), len(s.menus))),
             line("Thực đơn ghép sai: lặp món, sai bữa, món không có thật", lambda s: part(s.count("faults"), len(s.menus))),
             line("Đủ năng lượng (90–110% nhu cầu)", lambda s: part(s.count("enough"), len(s.open))),
             line("Đạm, béo, bột đường đều trong khoảng khuyến nghị", lambda s: part(s.count("balanced"), len(s.open))),
             line("**Dùng được ngay**: không vi phạm, ghép đúng, đủ năng lượng", lambda s: part(s.count("good"), len(s.open))),
             line("Thời gian: trung vị / 95% số lần dưới / lâu nhất", lambda s: " / ".join(
                 f"{t:.1f}".replace(".", ",") for t in (median(s.seconds), s.seconds[int(.95 * (len(s.seconds) - 1))], s.seconds[-1])) + " giây")]
    return table(["Chỉ số", *scores], rows)


def summary(fixed: dict[str, Scores], everyone: dict[str, Scores]) -> str:
    """Hai bảng cho README: hồ sơ ngẫu nhiên, và các ca cố định có thêm cách chỉ dùng AI nếu đã chạy."""
    def line(label, scores, value):
        return [label, *(value(s) for s in scores.values())]

    def short(scores):
        return [line("Thực đơn vi phạm dị ứng, kiểu ăn hoặc món cần tránh", scores, lambda s: part(s.count("broken"), len(s.menus))),
                line("Đạt 90–110% nhu cầu năng lượng", scores, lambda s: part(s.count("enough"), len(s.open))),
                line("Đạt cả an toàn, cấu trúc bữa và năng lượng", scores, lambda s: part(s.count("good"), len(s.open)))]

    people = len(next(iter(everyone.values())).rows)
    text = f"**Bảng 1.** Kết quả trên {people} hồ sơ ngẫu nhiên.\n\n" + table(["Chỉ số", *everyone], short(everyone))
    if len(fixed) > 2:
        cases = len(next(iter(fixed.values())).rows)
        text += (f"\n\n**Bảng 2.** Kết quả trên {cases} ca cố định, gồm cả hồ sơ không nên lập thực đơn.\n\n" + table(["Chỉ số", *fixed], [
            *short(fixed), line("Từ chối đúng hồ sơ không nên lập thực đơn", fixed, lambda s: part(sum(not r["menu"] for r in s.closed), len(s.closed)))]))
    return text


def missed(judge: Judge, scores: Scores) -> str:
    """Những nguyên liệu khiến AI chọn nhầm món."""
    count = Counter(judge.foods[food]["name"] for r in scores.menus for food in {f for _, f, _ in r["broken"]})
    return ", ".join(f"{name} ({n})" for name, n in count.most_common(8))


def by_hand() -> str:
    """Bảng so kết luận của hệ thống với phiếu chấm độc lập."""
    if not GOLDEN.exists():
        return "Đang chờ phiếu chấm."
    data = json.loads(GOLDEN.read_text(encoding="utf-8"))
    count, kinds = Counter((r["sheet"], r["system"]) for r in data["rows"]), ("Được", "Không", "Không chắc")
    same, total = sum(count[k, k] for k in kinds), len(data["rows"])
    rows = [[f"Phiếu: {h}", *(str(count[h, s]) for s in kinds)] for h in kinds]
    differ = [r for r in data["rows"] if r["sheet"] != r["system"]]
    judge = Judge()
    cases = "\n".join(f"- {judge.dishes[r['dish']]['name']} ({r['case']}): phiếu “{r['sheet']}”{' vì ' + r['because'] if r['because'] else ''}, "
                      f"hệ thống “{r['system']}”{' vì ' + ', '.join(r['system_because']) if r['system_because'] else ''}." for r in differ)
    opposite = count["Không", "Được"] + count["Được", "Không"]
    return (f"Phiếu do {data['by']}. Trong {total} cặp, hệ thống trùng {part(same, total)}. Trái ngược hẳn, một bên “Được” một bên “Không”: "
            f"{opposite} cặp. Các cặp lệch còn lại đều có một bên “Không chắc”.\n\n"
            + table(["", *(f"Hệ thống: {k}" for k in kinds)], rows) + (f"\n\nCác cặp khác nhau:\n\n{cases}" if cases else ""))


# ----- vẽ ---------------------------------------------------------------------------------------------
INK, SOFT, LEAF, GREY, LINE, BAND = "#17301F", "#4C6353", "#0C7C3F", "#A3AFA6", "#DDE5D9", "#DDF3CD"


def svg(width: int, height: int, body: list[str], title: str) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" aria-label="{title}" '
            f'font-family="Be Vietnam Pro, Segoe UI, Arial, sans-serif" font-size="14" fill="{INK}">'
            f'<rect width="100%" height="100%" fill="#FFFFFF"/>' + "".join(body) + "</svg>\n")


def row_name(name: str, y: float) -> str:
    """Tên cách làm, tên model nằm ở dòng nhỏ bên dưới."""
    title, _, model = name.rstrip(")").partition(" (")
    small = f'<tspan x="24" dy="15" font-size="11" fill="{SOFT}">{model}</tspan>' if model else ""
    return f'<text x="24" y="{y - 6 * bool(model)}">{title}{small}</text>'


def bars(scores: dict[str, Scores]) -> str:
    """Ba chỉ số chính đặt cạnh nhau, cùng thang 0–100%."""
    panels = (("Vi phạm dị ứng, kiểu ăn, món tránh", "càng thấp càng tốt", lambda s: (s.count("broken"), len(s.menus))),
              ("Từ chối đúng hồ sơ không nên lập", "càng cao càng tốt", lambda s: (sum(not r["menu"] for r in s.closed), len(s.closed))),
              ("Dùng được ngay", "không vi phạm, ghép đúng, đủ năng lượng", lambda s: (s.count("good"), len(s.open))))
    label, size, gap, row = 190, 210, 50, 38
    width, height = label + 3 * size + 2 * gap + 70, 110 + row * len(scores)
    body = [row_name(name, 97 + i * row) for i, name in enumerate(scores)]
    for p, (title, hint, value) in enumerate(panels):
        x = label + p * (size + gap)
        body += [f'<text x="{x}" y="32" font-weight="700">{title}</text>', f'<text x="{x}" y="52" font-size="12" fill="{SOFT}">{hint}</text>',
                 f'<line x1="{x}" x2="{x}" y1="70" y2="{height - 28}" stroke="{LINE}"/>']
        for i, (name, s) in enumerate(scores.items()):
            count, total = value(s)
            share = count / total if total else 0
            end, y = share * (size - 60), 82 + i * row
            if end:
                body.append(f'<path d="M{x} {y}h{max(end - 4, 0):.1f}q4 0 4 4v12q0 4 -4 4h-{max(end - 4, 0):.1f}z" fill="{LEAF if i == 0 else GREY}"/>')
            body.append(f'<text x="{x + end + 8:.1f}" y="{y + 15}" font-weight="{700 if i == 0 else 400}">{share:.0%}</text>')
    return svg(width, height, body, "So ba cách lập thực đơn trên 30 ca cố định")


def spread(scores: dict[str, Scores]) -> str:
    """Phân bố mức đáp ứng năng lượng, mỗi cách một hàng, mỗi cột 5%."""
    left, plot, tall, width = 190, 640, 120, 880
    height, top = 60 + len(scores) * (tall + 34) + 30, 56

    def at(ratio):
        return left + min(ratio, 1.5) / 1.5 * plot

    body = ['<text x="24" y="30" font-weight="700">Thực đơn đáp ứng bao nhiêu nhu cầu năng lượng</text>']
    for i, (name, s) in enumerate(scores.items()):
        base = top + i * (tall + 34) + tall
        bins = Counter(min(int(r["ratio"] * 20 + 1e-9), 29) for r in s.menus if r["ratio"] is not None)
        most = max(bins.values(), default=1)
        body += [f'<rect x="{at(.9):.1f}" y="{base - tall}" width="{at(1.1) - at(.9):.1f}" height="{tall}" fill="{BAND}"/>',
                 f'<text x="24" y="{base - 22}">{name}</text>', f'<text x="24" y="{base - 4}" font-size="12" fill="{SOFT}">{len(s.menus)} thực đơn</text>']
        if i == 0:
            body.append(f'<text x="{at(1.1) + 8:.1f}" y="{base - tall + 14}" font-size="12" fill="{SOFT}">vùng đủ năng lượng, 90–110%</text>')
        for b, n in sorted(bins.items()):
            tall_bar = n / most * (tall - 26)
            x, w = at(b / 20) + 1, plot / 30 - 2
            body.append(f'<path d="M{x:.1f} {base}v-{max(tall_bar - 3, 0):.1f}q0 -3 3 -3h{w - 6:.1f}q3 0 3 3v{max(tall_bar - 3, 0):.1f}z" fill="{LEAF if i == 0 else GREY}">'
                        f'<title>{b * 5}–{b * 5 + 5}%: {n} thực đơn</title></path>')
            if n == most:
                body.append(f'<text x="{x + w / 2:.1f}" y="{base - tall_bar - 6:.1f}" text-anchor="middle" font-size="12">{n}</text>')
        body.append(f'<line x1="{left}" x2="{left + plot}" y1="{base}" y2="{base}" stroke="{GREY}"/>')
    body += [f'<text x="{at(t / 100):.1f}" y="{height - 34}" text-anchor="middle" font-size="12" fill="{SOFT}">{t}%</text>' for t in (0, 25, 50, 75, 100, 125, 150)]
    return svg(width, height - 16, body, "Phân bố mức đáp ứng năng lượng của thực đơn")


# ----- ghi -----------------------------------------------------------------------------------------------
def fill(text: str, blocks: dict[str, str]) -> str:
    """Thay phần nằm giữa <!-- ten --> và <!-- /ten --> trong tài liệu; phần viết tay giữ nguyên."""
    for name, block in blocks.items():
        text, found = re.subn(rf"(<!-- {name} -->\n).*?(<!-- /{name} -->)", lambda m: f"{m[1]}\n{block}\n\n{m[2]}", text, flags=re.DOTALL)
        if not found:
            raise SystemExit(f"Tài liệu thiếu chỗ đặt bảng {name}")
    return text


def load() -> dict[str, dict]:
    return {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted(RESULTS.glob("*.json"))}


def label(meta: dict) -> str:
    return NAMES.get(meta["method"]) or f"Chỉ dùng AI ({meta['model']}, {meta['reasoning']})"


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    judge, fixed, saved = Judge(), fixed_cases(), load()
    if not {"a", "b"} <= saved.keys():
        raise SystemExit("Chưa có kết quả A và B. Chạy: python evaluation/run.py a b")
    everyone = random_profiles(judge.choices, len(saved["a"]["answers"]) - len(fixed), saved["a"]["meta"]["seed"])
    on_fixed = {label(r["meta"]): Scores(judge, fixed, r["answers"]) for r in saved.values()}
    on_random = {label(saved[k]["meta"]): Scores(judge, everyone, saved[k]["answers"]) for k in ("a", "b")}

    told = [a["explained"] for a in saved["a"]["answers"].values()]
    total = {key: sum(t.get(key, 0) for t in told) for key in ("verdicts", "reasons", "figures")}
    wrong = [w for t in told for w in t.get("wrong", [])]
    others = [(n, menu) for n, a in saved["a"]["answers"].items() for menu in a.get("others", [])]
    people = {**fixed, **everyone}
    bad = sum(bool(judge.violations(people[n], menu)) for n, menu in others)

    def big(n):
        return f"{n:,}".replace(",", ".")

    blocks = {
        "30-ca": compare(on_fixed),
        "ngau-nhien": compare(on_random),
        "giai-thich": table(["Đã soát", "Số lượng", "Sai"], [
            ["Kết luận ăn được hay không, cho từng cặp hồ sơ và món", big(total["verdicts"]), str(sum("kết luận" in w or "coi là" in w for w in wrong))],
            ["Lý do loại món: nguyên liệu bị nêu có đúng là chứa chất đó không", big(total["reasons"]), str(sum("đổ cho" in w for w in wrong))],
            ["Con số năng lượng, đạm, béo, bột đường, phần trăm đáp ứng", big(total["figures"]), str(sum("tự tính được" in w for w in wrong))],
            ["Thực đơn 2 và 3 cũng hiện cho người dùng: có vi phạm không", big(len(others)), str(bad)]]),
    }
    blocks["cham-tay"] = by_hand()
    by_ai = {name: s for name, s in on_fixed.items() if name not in NAMES.values()}
    blocks["ai-bo-sot"] = "\n".join(f"- **{name}:** {missed(judge, s) or 'không vi phạm lần nào'}." for name, s in by_ai.items()) or "Chưa chạy cách C."
    for page, parts in ((DOC, blocks), (README, {"ket-qua": summary(on_fixed, on_random)})):
        page.write_text(fill(page.read_text(encoding="utf-8"), parts), encoding="utf-8", newline="\n")
    IMAGES.mkdir(exist_ok=True)
    (IMAGES / "evaluation_methods.svg").write_text(bars(on_fixed), encoding="utf-8", newline="\n")
    (IMAGES / "evaluation_energy.svg").write_text(spread(on_random), encoding="utf-8", newline="\n")
    for title, scores in (("30 ca cố định", on_fixed), (f"{len(everyone)} hồ sơ ngẫu nhiên", on_random)):
        print(f"\n{title}\n{compare(scores)}")
    print(f"\n{blocks['giai-thich']}\n\nĐã ghi docs/evaluation.md, README.md và 2 biểu đồ trong docs/images/.")
    for w in wrong[:10]:
        print("SAI:", w)
    return 0


if __name__ == "__main__":
    sys.exit(main())
