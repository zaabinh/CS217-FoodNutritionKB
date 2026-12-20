"""Gọi AI thật cho các hồ sơ mẫu và ghi lại mọi lời giải thích để đọc và chấm.

  python tools/try_llm.py               # khoảng 20 lượt gọi, ghi dist/llm_report.md
  python tools/try_llm.py --only gym    # chỉ một hồ sơ

Unit test không gọi mạng; tệp này dùng để xem AI viết thế nào sau khi đổi model hoặc câu lệnh.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from llm.client import Client, LLMError  # noqa: E402
from llm.narrate import AI, narrate  # noqa: E402
from services.advisor import Advisor  # noqa: E402
from services.brief import dish_brief, menu_brief  # noqa: E402

REPORT = ROOT / "dist" / "llm_report.md"


def cases(advisor: Advisor, only: str | None):
    """(tên ca, dữ kiện): mọi thực đơn, món đứng đầu và món bị loại đầu tiên của từng hồ sơ mẫu."""
    for path in sorted((ROOT / "examples" / "profiles").glob("*.json")):
        if only and path.stem != only:
            continue
        consultation = advisor.consult(json.loads(path.read_text(encoding="utf-8")))
        for plan in consultation.plan()["plans"]:
            yield f"{path.stem}, {plan['name']}", menu_brief(consultation, plan)
        dishes = consultation.recommend("dish", top=1)
        for item in [*dishes["items"], *dishes["excluded"][:1]]:
            yield f"{path.stem}, {item['name']}", dish_brief(consultation, item["id"])


def section(name: str, brief, told) -> str:
    who = f"AI, lần {told.attempts}" if told.source == AI else f"lời mẫu, vì {told.reason}"
    lines = [f"## {name}", "", told.text, "", f"*{who}; {told.seconds:.1f} giây; {told.tokens[0]} + {told.tokens[1]} token*", ""]
    lines += [f"> Bản nháp: {draft}\n" for draft in told.drafts] + [f"- Bị trả lại: {p}" for p in told.rejected]
    facts = "\n".join(f"- `{f.id}`{' (bắt buộc)' if f.must else ''} {f.full}" for f in brief.facts)
    cited = "\n".join(f"{i}. {', '.join(line.facts)}" for i, line in enumerate(told.lines, 1))
    return "\n".join(lines) + f"\n\n<details><summary>Dữ kiện, và từng câu dẫn dữ kiện nào</summary>\n\n{facts}\n\n{cited}\n\n</details>\n"


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Gọi AI thật cho các hồ sơ mẫu.")
    parser.add_argument("--only", metavar="HO_SO", help="tên một tệp trong examples/profiles, không có .json")
    args = parser.parse_args(argv)
    try:
        client = Client.from_env()
    except LLMError as exc:
        print(f"Chưa gọi được AI: {exc}.")
        return 1
    results, parts = [], []
    for name, brief in cases(Advisor(), args.only):
        told = narrate(brief, client)
        if not results and not told.tokens[0]:            # lượt đầu đã không gọi được thì các lượt sau cũng vậy
            print(f"Chưa gọi được AI: {told.reason}.")
            return 1
        results.append(told)
        parts.append(section(name, brief, told))
        print(f"{'đạt lần ' + str(told.attempts) if told.source == AI else 'dùng lời mẫu':<13} {told.seconds:5.1f} giây  {name}")
    if not results:
        print(f"Không có hồ sơ {args.only} trong examples/profiles.")
        return 1
    first = sum(r.source == AI and r.attempts == 1 for r in results)
    second = sum(r.source == AI and r.attempts > 1 for r in results)
    total = (f"Model {client.model}, {len(results)} lời giải thích: {first} đạt ngay lần đầu, {second} đạt sau khi viết lại, "
             f"{len(results) - first - second} dùng lời mẫu. Trung bình {sum(r.seconds for r in results) / len(results):.1f} giây, "
             f"tổng {sum(r.tokens[0] for r in results)} token vào và {sum(r.tokens[1] for r in results)} token ra.")
    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text(f"# Thử AI viết lời giải thích\n\n{total}\n\n" + "\n".join(parts), encoding="utf-8", newline="\n")
    print(f"\n{total}\nĐọc từng lời giải thích ở {REPORT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
