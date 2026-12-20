"""Tư vấn bằng dòng lệnh cho một hồ sơ nhập từ tệp JSON, không cần thêm hồ sơ vào kb/.

  python src/consult.py examples/profiles/milk_allergy.json
  python src/consult.py examples/profiles/vegan_active.json --level menu --top 3
  python src/consult.py examples/profiles/gym.json --plan       # tự lập thực đơn ba bữa
  python src/consult.py examples/profiles/milk_allergy.json --explain dish_oat_milk
  python src/consult.py examples/profiles/gym.json --plan --ai  # nhờ AI viết lời giải thích
  python src/consult.py --options                # các giá trị được phép nhập
Thêm --json để in kết quả máy đọc được. Cách ghi hồ sơ: docs/services.md.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from llm.narrate import AI, narrate  # noqa: E402
from services.advisor import LEVELS, NOTICE, Advisor  # noqa: E402
from services.brief import dish_brief, menu_brief  # noqa: E402
from services.profile import ProfileError  # noqa: E402


def print_options(options: dict) -> None:
    print(f"age: từ {options['age_min']}")
    for key in ("sex", "activity", "goal", "goal_priority", "diet", "allergies"):
        print(f"{key}: " + ", ".join(f"{x['id']} ({x['name']})" for x in options[key]))
    print("avoid, likes, dislikes: " + ", ".join(f"{x['id']} ({x['name']})" for x in options["foods"]))


def print_summary(summary: dict) -> None:
    print(f"Hồ sơ: {summary['name']}")
    target = summary["energy"].get("energy_target", {})
    value = "chưa xác định" if target.get("value") is None else f"{target['value']} {target['unit']}"
    print(f"Mục tiêu năng lượng ước tính: {value}")
    print(summary["basis"]["text"])
    for warning in summary["warnings"]:
        print(f"Lưu ý: {warning}")


def print_menu(menu: dict) -> None:
    ratio = f", {menu['energy_ratio'] * 100:.0f}% mục tiêu" if menu["energy_ratio"] else ""
    print(f"\n{menu['name']}: {menu['nutrients']['energy']['value']:.0f} kcal{ratio}")
    for meal in menu["meals"]:
        dishes = [d["name"] + ("" if d["portion"] == 1 else f" (x{d['portion']:g})") for d in meal["dishes"]]
        print(f"  {meal['name']:<9} {meal['energy']:>5} kcal  {' + '.join(dishes)}")
    for reason in filter(None, [*menu["reasons"], menu["trade_off"]]):
        print(f"      {reason['rule_id']}: {reason['text']}")
    for note in menu["notes"]:
        print(f"      Lưu ý: {note}")


def print_plan(result: dict) -> None:
    if result["message"]:
        print(f"\n{result['message']}")
    for menu in result["plans"]:
        print_menu(menu)
    if result["diagnosis"]:
        print_diagnosis(result["diagnosis"])


def print_diagnosis(diagnosis: dict) -> None:
    print("\nVì sao chưa lập được thực đơn như mong muốn:")
    for slot in diagnosis["slots"]:
        print(f"  {slot['name']}: còn {slot['usable']}/{slot['total']} món dùng được")
        for group in slot["blocked"]:
            print(f"      {len(group['dishes'])} món: {group['cause']} ({group['rule_id']})")
    for suggestion in diagnosis["suggestions"]:
        print(f"  Gợi ý: {suggestion['text']}")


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


def print_story(story: dict) -> None:
    print(f"\nLời giải thích ({story['about']}):\n  {story['text']}")
    if story["source"] == AI:
        print(f"  Do AI viết, lần {story['attempts']}, {story['seconds']:.1f} giây; đã đối chiếu {story['names']} tên.")
    else:
        print(f"  Lời mẫu của hệ thống, vì {story['reason']}.")
    for problem in story["rejected"]:
        print(f"  Bản nháp bị trả lại: {problem}")


class InputError(Exception):
    """Lỗi do dữ liệu người dùng nhập, in ra thành lời thay vì traceback."""


def load_consultation(advisor: Advisor, path: str):
    try:
        return advisor.consult(json.loads(Path(path).read_text(encoding="utf-8-sig")))
    except FileNotFoundError:
        raise InputError(f"Không tìm thấy tệp {path}") from None
    except json.JSONDecodeError as exc:
        raise InputError(f"{path}: JSON sai cú pháp ở dòng {exc.lineno}, cột {exc.colno}") from None
    except ProfileError as exc:
        lines = [f"  - {e['field']}: {e['message']}" for e in exc.errors]
        raise InputError("\n".join(["Hồ sơ chưa hợp lệ:", *lines])) from None


def answer(consultation, args) -> tuple:
    """Kết quả theo tùy chọn dòng lệnh: (tên khóa trong JSON, dữ liệu, hàm in)."""
    if args.explain:
        try:
            return "explanation", consultation.explain(args.explain), print_explanation
        except KeyError as exc:
            raise InputError(f"Lỗi: {exc.args[0]}") from None
    if args.plan:
        return "plan", consultation.plan(args.top or 3), print_plan
    return "recommendation", consultation.recommend(args.level, args.top or 5), print_recommendation


def tell(consultation, args, result) -> dict | None:
    """Nhờ AI kể lại thực đơn đầu tiên, hoặc món đang hỏi."""
    if args.plan and not result["plans"]:
        return None
    subject = result["plans"][0] if args.plan else result
    brief = menu_brief(consultation, subject) if args.plan else dish_brief(consultation, subject["id"])
    told = narrate(brief)
    return {"about": subject["name"], "text": told.text, "source": told.source, "reason": told.reason, "attempts": told.attempts,
            "seconds": round(told.seconds, 2), "names": told.report.names, "rejected": list(told.rejected)}


def parse_args(argv):
    parser = argparse.ArgumentParser(description="Tư vấn cho một hồ sơ nhập từ tệp JSON.")
    parser.add_argument("profile", nargs="?", help="tệp JSON chứa hồ sơ")
    parser.add_argument("--options", action="store_true", help="in các giá trị được phép nhập")
    parser.add_argument("--level", choices=LEVELS, default="dish")
    parser.add_argument("--plan", action="store_true", help="tự lập thực đơn ba bữa trong ngày")
    parser.add_argument("--top", type=positive, help="số kết quả (mặc định 5, với --plan là 3)")
    parser.add_argument("--explain", metavar="ID", help="giải thích chi tiết một món, bữa hoặc thực đơn")
    parser.add_argument("--ai", action="store_true", help="nhờ AI viết lời giải thích, dùng với --plan hoặc --explain")
    parser.add_argument("--json", action="store_true", help="in kết quả dạng JSON")
    args = parser.parse_args(argv)
    if not args.options and not args.profile:
        parser.error("cần tệp hồ sơ, hoặc dùng --options")
    if args.ai and not (args.plan or args.explain):
        parser.error("--ai cần đi với --plan hoặc --explain")
    return args


def positive(text: str) -> int:
    value = int(text)
    if value < 1:
        raise argparse.ArgumentTypeError("phải từ 1 trở lên")
    return value


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    args, advisor = parse_args(argv), Advisor()
    if args.options:
        options = advisor.options()
        print(json.dumps(options, ensure_ascii=False, indent=2)) if args.json else print_options(options)
        return 0
    try:
        consultation = load_consultation(advisor, args.profile)
        key, result, show = answer(consultation, args)
    except InputError as exc:
        print(exc)
        return 1
    summary, story = consultation.summary(), tell(consultation, args, result) if args.ai else None
    if args.json:
        print(json.dumps({"summary": summary, key: result, **({"story": story} if story else {})}, ensure_ascii=False, indent=2))
        return 0
    print_summary(summary)
    show(result)
    if story:
        print_story(story)
    print(f"\n{NOTICE}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
