"""Chuyển hồ sơ người dùng nhập (dict/JSON) thành Facts tạm thời cho bộ nhớ làm việc.

Lựa chọn hợp lệ (dị nguyên, chế độ ăn, mục tiêu, tuổi tối thiểu...) đọc từ CSTT,
không ghi cứng ở đây. Phân biệt rõ hai trường hợp:

- ``"allergies": []``   -> người dùng xác nhận không dị ứng chất nào trong danh mục
- ``"allergies": null`` -> chưa khai báo; R05 sẽ không kết luận món nào là hợp lệ
"""
from __future__ import annotations

from dataclasses import dataclass, field

from kb_loader import KnowledgeBase

RUNTIME_USER = "user_runtime"
RUNTIME_SOURCE = {"id": "source_runtime", "title": "Hồ sơ do người dùng nhập lúc chạy", "kind": "runtime_input"}

REQUIRED = ("age", "sex", "activity", "diet")
OPTIONAL = ("name", "weight_kg", "height_cm", "goal", "goal_priority", "allergies", "other_allergies", "avoid", "likes", "dislikes")

# Khoảng hợp lý để bắt lỗi gõ nhầm (ví dụ nhập mét thay vì cm); không phải tri thức dinh dưỡng.
PLAUSIBLE = {"age": (None, 120, "tuổi"), "weight_kg": (25, 300, "kg"), "height_cm": (100, 250, "cm")}

LABELS = {
    "sex": {"female": "Nữ", "male": "Nam", "unspecified": "Không muốn nêu"},
    "activity": {"low": "Nhẹ (nhân viên văn phòng, giáo viên, bán hàng)",
                 "moderate": "Trung bình (sinh viên, công nhân, nông dân ngoài mùa vụ)",
                 "high": "Nặng (vận động viên, thợ mỏ, nông dân mùa thu hoạch)"},
    "goal": {"none": "Không có mục tiêu riêng", "prefer_protein": "Tăng đạm", "prefer_fiber": "Tăng chất xơ",
             "prefer_calcium": "Tăng canxi", "lose_weight": "Giảm cân"},
    "goal_priority": {"balanced": "Cân bằng với sở thích", "strict": "Ưu tiên tuyệt đối mục tiêu"},
}


class ProfileError(ValueError):
    """Hồ sơ nhập sai. ``errors`` là danh sách {"field", "message"} để giao diện hiện đúng ô nhập."""

    def __init__(self, errors: list[dict]):
        self.errors = errors
        super().__init__("; ".join(f"{e['field']}: {e['message']}" for e in errors))


@dataclass(frozen=True)
class Profile:
    entity: dict
    edges: list[dict]
    warnings: list[str] = field(default_factory=list)


def _attribute(kb: KnowledgeBase, name: str) -> dict:
    return next(a for a in kb.concepts["user_profile"]["attributes"] if a["name"] == name)


def form_options(kb: KnowledgeBase) -> dict:
    """Các lựa chọn cho form nhập, lấy từ CSTT."""
    context = _attribute(kb, "context")["properties"]

    def enum(name, values):
        return [{"id": v, "name": LABELS[name].get(v, v)} for v in values]

    def entities(concept):
        return [{"id": x["id"], "name": x["name"]} for x in kb.items(concept)]

    return {
        "age_min": context["age"]["minimum"],
        "sex": enum("sex", context["sex"]["enum"]),
        "activity": enum("activity", context["activity"]["enum"]),
        "goal": enum("goal", _attribute(kb, "nutrition_goal")["enum"]),
        "goal_priority": enum("goal_priority", context["goal_priority"]["enum"]),
        "diet": entities("diet_pattern"),
        "allergies": entities("allergen"),
        "foods": [{"id": f["id"], "name": f["name"], "group": kb.name(kb.group_of(f["id"]))} for f in kb.items("food")],
    }


def _number(errors, data, name, integer=False, minimum=None):
    """Đọc một số; trả về None nếu không nhập hoặc nhập sai."""
    value = data.get(name)
    if value is None:
        return None
    low, high, unit = PLAUSIBLE[name]
    low = minimum if minimum is not None else low
    kinds = (int,) if integer else (int, float)
    if isinstance(value, bool) or not isinstance(value, kinds):
        errors.append({"field": name, "message": f"phải là {'số nguyên' if integer else 'số'}, đang là {value!r}"})
        return None
    if not low <= value <= high:
        errors.append({"field": name, "message": f"{value} {unit} nằm ngoài khoảng {low}–{high} {unit}"})
        return None
    return value


def _choice(errors, data, name, allowed, prefix="", default=None):
    value = data.get(name, default)
    if isinstance(value, str) and prefix and not value.startswith(prefix):
        value = prefix + value
    if value not in allowed:
        errors.append({"field": name, "message": f"{data.get(name)!r} không hợp lệ; chọn trong {', '.join(allowed)}"})
        return None
    return value


def _ids(errors, data, name, allowed, prefix) -> list[str] | None:
    """Đọc danh sách ID; None giữ nguyên nghĩa 'chưa khai báo'."""
    values = data.get(name)
    if values is None:
        return None
    if not isinstance(values, (list, tuple)):
        errors.append({"field": name, "message": "phải là danh sách hoặc null"})
        return None
    full = [v if isinstance(v, str) and v.startswith(prefix) else f"{prefix}{v}" for v in values]
    bad = [v for v in full if v not in allowed]
    if bad:
        errors.append({"field": name, "message": f"không có trong CSTT: {', '.join(bad)}"})
    return list(dict.fromkeys(v for v in full if v in allowed))


def parse_profile(kb: KnowledgeBase, data: dict) -> Profile:
    """Kiểm tra hồ sơ nhập và sinh Facts. Ném ProfileError liệt kê mọi lỗi cùng lúc."""
    if not isinstance(data, dict):
        raise ProfileError([{"field": "profile", "message": "hồ sơ phải là một object JSON"}])
    errors: list[dict] = []
    for name in data:
        if name not in REQUIRED + OPTIONAL:
            errors.append({"field": name, "message": "trường không có trong định dạng hồ sơ"})
    for name in REQUIRED:
        if data.get(name) is None:
            errors.append({"field": name, "message": "bắt buộc phải nhập"})

    options = form_options(kb)
    ids = {key: [x["id"] for x in options[key]] for key in ("sex", "activity", "goal", "goal_priority", "diet", "allergies", "foods")}
    age = _number(errors, data, "age", integer=True, minimum=options["age_min"])
    weight, height = _number(errors, data, "weight_kg"), _number(errors, data, "height_cm")
    sex = _choice(errors, data, "sex", ids["sex"]) if data.get("sex") is not None else None
    activity = _choice(errors, data, "activity", ids["activity"]) if data.get("activity") is not None else None
    diet = _choice(errors, data, "diet", ids["diet"], "diet_") if data.get("diet") is not None else None
    goal = _choice(errors, data, "goal", ids["goal"], default="none")
    priority = _choice(errors, data, "goal_priority", ids["goal_priority"], default="balanced")
    allergies = _ids(errors, data, "allergies", ids["allergies"], "allergen_")
    avoid = _ids(errors, data, "avoid", ids["foods"], "food_")
    likes = _ids(errors, data, "likes", ids["foods"], "food_") or []
    dislikes = _ids(errors, data, "dislikes", ids["foods"], "food_") or []
    both = sorted(set(likes) & set(dislikes))
    if both:
        errors.append({"field": "dislikes", "message": f"vừa thích vừa không thích: {', '.join(map(kb.name, both))}"})
    other = data.get("other_allergies") or []
    if isinstance(other, str):
        other = [other]
    if not isinstance(other, (list, tuple)) or not all(isinstance(x, str) for x in other):
        errors.append({"field": "other_allergies", "message": "phải là chuỗi hoặc danh sách chuỗi"})
        other = []
    other = [x.strip() for x in other if x.strip()]
    if errors:
        raise ProfileError(errors)

    warnings = []
    if allergies is None:
        warnings.append("Chưa khai báo dị ứng nên hệ thống không kết luận món nào là phù hợp. "
                        "Nếu không dị ứng chất nào, hãy xác nhận điều đó.")
    if other:
        warnings.append(f"Hệ thống chưa có tri thức về dị ứng {', '.join(other)} nên không kết luận món nào là phù hợp. "
                        "Hãy hỏi bác sĩ hoặc chuyên gia dinh dưỡng.")
    if avoid is None:
        warnings.append("Chưa khai báo thực phẩm cần tránh nên hệ thống không kết luận món nào là phù hợp. "
                        "Nếu không cần tránh gì, hãy xác nhận điều đó.")
    clash = [f for f in likes if f in (avoid or [])]
    if clash:
        warnings.append(f"{', '.join(map(kb.name, clash))} vừa nằm trong mục thích vừa trong mục cần tránh; "
                        "hệ thống ưu tiên tránh.")
    if sex == "unspecified":
        warnings.append("Chưa có giới tính nên không ước tính được nhu cầu năng lượng.")
    if goal == "lose_weight" and (weight is None or height is None):
        warnings.append("Mục tiêu giảm cân cần cả cân nặng và chiều cao để tính BMI.")

    context = {"age": age, "sex": sex, "activity": activity, "goal_priority": priority}
    if other:
        context["other_allergies"] = ", ".join(other)
    context.update({k: v for k, v in (("weight_kg", weight), ("height_cm", height)) if v is not None})
    entity = {
        "id": RUNTIME_USER, "name": str(data.get("name") or "").strip() or "Bạn", "context": context,
        "nutrition_goal": goal,
        "allergy_status": "unknown" if allergies is None else "complete",
        "avoid_status": "unknown" if avoid is None else "complete",
        "_meta": {"source_ids": [RUNTIME_SOURCE["id"]]},
    }

    def edge(relation, target, **attributes):
        return {"id": f"runtime_{relation}__{target}", "relation": relation, "subject_id": RUNTIME_USER,
                "object_id": target, "attributes": attributes, "_meta": {"source_ids": [RUNTIME_SOURCE["id"]]}}

    edges = [edge("follows_diet", diet)]
    edges += [edge("allergic_to", a) for a in allergies or []]
    edges += [edge("avoids_food", f) for f in avoid or []]
    edges += [edge("prefers_food", f, preference="like") for f in likes]
    edges += [edge("prefers_food", f, preference="dislike") for f in dislikes]
    return Profile(entity, edges, warnings)
