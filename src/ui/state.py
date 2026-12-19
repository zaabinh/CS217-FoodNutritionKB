"""Câu trả lời của người dùng qua các bước, và cách đổi chúng thành hồ sơ cho lớp dịch vụ.

Streamlit bỏ giá trị của ô nhập khi ô đó không còn trên màn hình, nên câu trả lời được
giữ riêng trong ``answers`` và nạp lại khi người dùng quay về bước trước.
"""
from __future__ import annotations

from services.profile import NEEDS_BMI

EMPTY = {"name": "", "age": None, "sex": None, "activity": None, "weight_kg": None, "height_cm": None,
         "diet": None, "allergy": [], "other_allergies": "", "avoid_mode": None, "avoid": [],
         "goal": "none", "strict": False, "likes": [], "dislikes": []}
NONE, OTHER, UNSURE = "none", "other", "unsure"
REPLACED = {"prefer_protein": "build_muscle"}      # mục tiêu cũ còn trong CSTT; form chỉ đưa mục tiêu thay thế
STEPS = ("Về bạn", "Dị ứng", "Mục tiêu")


def exclusive(before: list[str], now: list[str]) -> list[str]:
    """'Không dị ứng' và 'Chưa chắc' loại trừ mọi lựa chọn khác; lựa chọn bấm sau cùng được giữ."""
    added = [x for x in now if x not in before]
    if added and added[-1] in (NONE, UNSURE):
        return [added[-1]]
    return [x for x in now if x not in (NONE, UNSURE)] if added else now


def missing(answers: dict, step: int) -> list[str]:
    """Những câu chưa trả lời ở một bước; rỗng nghĩa là đi tiếp được."""
    a, gaps = answers, []
    if step == 0:
        gaps = [label for key, label in (("age", "tuổi"), ("sex", "giới tính"), ("activity", "mức vận động")) if a[key] is None]
    elif step == 1:
        if a["diet"] is None:
            gaps.append("kiểu ăn")
        if not a["allergy"]:
            gaps.append("dị ứng")
        if OTHER in a["allergy"] and not a["other_allergies"].strip():
            gaps.append("tên chất dị ứng khác")
        if a["avoid_mode"] is None or (a["avoid_mode"] == "some" and not a["avoid"]):
            gaps.append("món cần tránh")
    elif a["goal"] in NEEDS_BMI:
        gaps = [label for key, label in (("weight_kg", "cân nặng"), ("height_cm", "chiều cao")) if a[key] is None]
    return gaps


def to_profile(answers: dict) -> dict:
    """Hồ sơ đúng định dạng của services.profile. 'Chưa chắc' thành null, khác với [] là đã xác nhận không có."""
    a, picked = answers, answers["allergy"]
    data = {key: a[key] for key in ("age", "sex", "activity", "diet", "goal", "likes", "dislikes")}
    data.update({key: a[key] for key in ("weight_kg", "height_cm") if a[key] is not None})
    data["name"] = a["name"].strip()
    data["goal_priority"] = "strict" if a["strict"] else "balanced"
    data["allergies"] = None if not picked or UNSURE in picked else [x for x in picked if x not in (NONE, OTHER)]
    if OTHER in picked and a["other_allergies"].strip():
        data["other_allergies"] = a["other_allergies"].strip()
    data["avoid"] = {"some": a["avoid"], "none": []}.get(a["avoid_mode"])
    return data


def draft_profile(answers: dict) -> dict:
    """Hồ sơ tạm để xem trước khi chưa trả lời hết; câu còn trống được coi là không hạn chế."""
    defaults = {"age": 25, "sex": "unspecified", "activity": "moderate", "diet": "diet_ordinary"}
    filled = {**answers, **{k: v for k, v in defaults.items() if answers[k] is None}}
    filled["allergy"] = answers["allergy"] or [NONE]
    filled["avoid_mode"] = "some"
    return to_profile(filled)


def from_profile(data: dict) -> dict:
    """Nạp một hồ sơ mẫu dạng JSON vào các câu trả lời."""
    def full(prefix, ids):
        return [x if x.startswith(prefix) else prefix + x for x in ids or []]

    a = {**EMPTY, **{k: data[k] for k in ("name", "age", "sex", "activity", "weight_kg", "height_cm") if k in data}}
    a["diet"] = full("diet_", [data["diet"]])[0]
    a["allergy"] = [UNSURE] if data.get("allergies") is None else full("allergen_", data["allergies"]) or [NONE]
    if data.get("other_allergies"):
        a["allergy"] = [x for x in a["allergy"] if x != NONE] + [OTHER]
        a["other_allergies"] = data["other_allergies"]
    a["avoid"] = full("food_", data.get("avoid"))
    a["avoid_mode"] = None if data.get("avoid") is None else "some" if a["avoid"] else "none"
    goal = data.get("goal", "none")
    a["goal"], a["strict"] = REPLACED.get(goal, goal), data.get("goal_priority") == "strict"
    a["likes"], a["dislikes"] = full("food_", data.get("likes")), full("food_", data.get("dislikes"))
    return a
