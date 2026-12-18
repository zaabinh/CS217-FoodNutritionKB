"""Tư vấn bằng dòng lệnh cho một hồ sơ nhập từ tệp JSON, không cần thêm hồ sơ vào kb/.

  python src/consult.py examples/profiles/milk_allergy.json
  python src/consult.py examples/profiles/vegan_active.json --level menu --top 3
  python src/consult.py examples/profiles/milk_allergy.json --explain dish_oat_milk
  python src/consult.py --options                # các giá trị được phép nhập
Thêm --json để in kết quả máy đọc được. Cách ghi hồ sơ: docs/services.md.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from services.advisor import LEVELS, NOTICE, Advisor  # noqa: E402
from services.profile import ProfileError  # noqa: E402


def print_options(options: dict) -> None:
    print(f"age: từ {options['age_min']}")
    for key in ("sex", "activity", "goal", "goal_priority", "diet", "allergies"):
        print(f"{key}: " + ", ".join(f"{x['id']} ({x['name']})" for x in options[key]))
    print("avoid, likes, dislikes: " + ", ".join(x["id"] for x in options["foods"]))


def print_summary(summary: dict) -> None:
    print(f"Hồ sơ: {summary['name']}")
    target = summary["energy"].get("energy_target", {})
    value = "chưa xác định" if target.get("value") is None else f"{target['value']} {target['unit']}"
    print(f"Mục tiêu năng lượng ước tính: {value}")
    for warning in summary["warnings"]:
        print(f"Lưu ý: {warning}")


def print_recommendation(result: dict) -> None:
    print(f"\nGợi ý ({result['total_eligible']} lựa chọn phù hợp, số liệu {result['basis']}):")
    if result["message"]:
        print(f"  {result['message']}")
    for item in result["items"]:
        energy = item["nutrients"]["energy"]
        ratio = f", {item['energy_ratio'] * 100:.0f}% mục tiêu" if item["energy_ratio"] else ""
        print(f"  {item['rank']}. {item['name']} [{item['id']}]: {energy['value']:.0f} {energy['unit']}{ratio}")
        for reason in item["reasons"]:
            print(f"       {reason['rule_id']}: {reason['text']}")
        if item["trade_off"]:
            print(f"       {item['trade_off']['rule_id']}: {item['trade_off']['text']}")
    groups: dict[str, list[str]] = {}
    for item in result["excluded"]:
        why = f"{item['status_text']}: " + "; ".join(f"{r['text']} ({r['rule_id']})" for r in item["reasons"])
        groups.setdefault(why, []).append(f"{item['name']} [{item['id']}]")
    if groups:
        print("\nKhông được gợi ý:")
    for why, names in groups.items():
        shown = ", ".join(names[:3]) + (f" và {len(names) - 3} lựa chọn khác" if len(names) > 3 else "")
        print(f"  - {shown}\n      {why}")


def print_explanation(data: dict) -> None:
    print(f"\n{data['name']} [{data['id']}]: {data['status_text']}")
    for step in data["trace"]:
        print(f"  {step['rule_id']} ({step['rule_name']}): {step['text']}")
        for premise in step["premises"]:
            print(f"      dữ kiện: {premise}")
        if len(step["path"]) > 1:
            print("      lan truyền: " + " -> ".join(x["name"] for x in step["path"]))
    for cell in data["nutrients"].values():
        value = "chưa biết" if cell["value"] is None else f"{cell['value']} {cell['unit']}"
        missing = f" (thiếu số liệu của {', '.join(cell['missing_from'])})" if cell["missing_from"] else ""
        print(f"  {cell['name']}: {value}{missing}")


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Tư vấn cho một hồ sơ nhập từ tệp JSON.")
    parser.add_argument("profile", nargs="?", help="tệp JSON chứa hồ sơ")
    parser.add_argument("--options", action="store_true", help="in các giá trị được phép nhập")
    parser.add_argument("--level", choices=LEVELS, default="dish")
    parser.add_argument("--top", type=int, default=5)
    parser.add_argument("--explain", metavar="ID", help="giải thích chi tiết một món, bữa hoặc thực đơn")
    parser.add_argument("--json", action="store_true", help="in kết quả dạng JSON")
    args = parser.parse_args(argv)

    advisor = Advisor()
    if args.options:
        options = advisor.options()
        print(json.dumps(options, ensure_ascii=False, indent=2)) if args.json else print_options(options)
        return 0
    if not args.profile:
        parser.error("cần tệp hồ sơ, hoặc dùng --options")
    try:
        data = json.loads(Path(args.profile).read_text(encoding="utf-8-sig"))
        consultation = advisor.consult(data)
        detail = consultation.explain(args.explain) if args.explain else None
    except FileNotFoundError:
        print(f"Không tìm thấy tệp {args.profile}")
        return 1
    except json.JSONDecodeError as exc:
        print(f"{args.profile}: JSON sai cú pháp ở dòng {exc.lineno}, cột {exc.colno}")
        return 1
    except ProfileError as exc:
        print("Hồ sơ chưa hợp lệ:")
        for e in exc.errors:
            print(f"  - {e['field']}: {e['message']}")
        return 1
    except KeyError as exc:
        print(f"Lỗi: {exc.args[0]}")
        return 1

    summary = consultation.summary()
    result = detail or consultation.recommend(args.level, args.top)
    if args.json:
        print(json.dumps({"summary": summary, "explanation" if detail else "recommendation": result},
                         ensure_ascii=False, indent=2))
        return 0
    print_summary(summary)
    print_explanation(result) if detail else print_recommendation(result)
    print(f"\n{NOTICE}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
