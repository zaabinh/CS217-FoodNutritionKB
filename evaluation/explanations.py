"""Soát lời giải thích của hệ thống: mọi lý do và con số đưa ra có đúng với dữ liệu gốc không."""
from __future__ import annotations

from judge import ALLERGY, AVOID, DIET, UNSURE, Judge

CLAIMS = {"R01": ALLERGY, "R03": DIET, "R04": AVOID}
OUTSIDE = {"R12", "R21"}        # lý do thuộc về hồ sơ, không phải về món


def check(judge: Judge, consultation, result: dict, profile: dict) -> dict:
    """Đếm lý do, con số và trạng thái đã soát, kèm danh sách chỗ sai (phải rỗng)."""
    wrong, reasons, verdicts = [], 0, 0
    refuse = judge.must_refuse(profile)
    for dish in judge.dishes:
        real = judge.problems(profile, dish)
        status = consultation.result.status(dish)
        verdicts += 1
        if not refuse and (status == "rejected") != any(kind != UNSURE for _, kind in real):
            wrong.append(f"{dish}: hệ thống kết luận {status}, tự tính thì {real or 'không có vấn đề'}")
        if status == "eligible_in_model" and (real or refuse):
            wrong.append(f"{dish}: được coi là ăn được dù {refuse or real}")
        if status != "rejected":
            continue
        for step in consultation.explain(dish)["trace"]:
            if step["rule_id"] not in CLAIMS:
                continue
            reasons += 1
            food = step["path"][0]["id"]
            if (food, CLAIMS[step["rule_id"]]) not in real:
                wrong.append(f"{dish}: {step['rule_id']} đổ cho {food}, dữ liệu không có")
    figures = 0
    for plan in result["plans"]:
        menu = {m["slot"]: [(d["id"], d["portion"]) for d in m["dishes"]] for m in plan["meals"]}
        total = judge.nutrition(menu)
        shown = {key: plan["nutrients"][key]["value"] for key in total}
        if profile["sex"] != "unspecified":
            shown["ratio"], total["ratio"] = plan["energy_ratio"], total["energy"] / judge.energy_target(profile)
        for key, value in shown.items():
            figures += 1
            if (value is None) != (total[key] is None) or value is not None and abs(value - total[key]) > .01 * max(1, total[key]):
                wrong.append(f"{plan['name']}: {key} ghi {value}, tự tính được {total[key]}")
    return {"verdicts": verdicts, "reasons": reasons, "figures": figures, "wrong": wrong}
