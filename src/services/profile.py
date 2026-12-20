"""Chuyển hồ sơ người dùng nhập (dict/JSON) thành Facts tạm thời cho bộ nhớ làm việc.

Lựa chọn hợp lệ (dị nguyên, chế độ ăn, mục tiêu, tuổi tối thiểu...) đọc từ CSTT,
không ghi cứng ở đây. Phân biệt rõ hai trường hợp:

- ``"allergies": []``   -> người dùng xác nhận không dị ứng chất nào trong danh mục
- ``"allergies": null`` -> chưa khai báo; R05 sẽ không kết luận món nào là hợp lệ

Thích, không thích và cần tránh được hiểu theo tên chung (food.common_name): chọn "Tôm" là
tính cả tôm tươi, tôm chín và tôm khô. Riêng cần tránh còn tính cả sản phẩm làm từ nó (food.made_from).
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

NEEDS_BMI = ("lose_weight", "gain_weight")            # mục tiêu bị chặn nếu chưa biết BMI (R12, R21)
LABELS = {
    "sex": {"female": "Nữ", "male": "Nam", "unspecified": "Không muốn nêu"},
    "activity": {"low": "Nhẹ (nhân viên văn phòng, giáo viên, bán hàng)",
                 "moderate": "Vừa (sinh viên, phục vụ, thợ xây)",
                 "high": "Nặng (lao động chân tay nặng nhọc, vận động viên)"},
    "goal": {"none": "Không có mục tiêu riêng", "prefer_protein": "Tăng đạm", "prefer_fiber": "Đủ chất xơ",
             "prefer_calcium": "Đủ canxi", "lose_weight": "Giảm cân", "gain_weight": "Tăng cân",
             "build_muscle": "Tăng cơ", "prefer_low_fat": "Ăn ít béo"},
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


def food_family(kb: KnowledgeBase, food: str) -> list[str]:
    """Mọi thực phẩm cùng tên chung, ví dụ tôm biển, tôm chín, tôm khô. Phần tử đầu đại diện cho cả nhóm."""
    name = kb.attr(food, "common_name")
    return [f["id"] for f in kb.items("food") if f["common_name"] == name]


def avoided_family(kb: KnowledgeBase, food: str) -> list[str]:
    """Như ``food_family``, thêm các sản phẩm làm từ nó: tránh thịt heo là tránh cả hạt nêm nấu từ xương heo."""
    name = kb.attr(food, "common_name")
    return food_family(kb, food) + [f["id"] for f in kb.items("food") if f.get("made_from") == name and f["common_name"] != name]


def avoided_by_choice(kb: KnowledgeBase, user: str) -> list[str]:
    """Thực phẩm người dùng tự chọn tránh, không kể sản phẩm bị tránh theo."""
    avoided = [e["object_id"] for e in kb.objects("avoids_food", user)]
    names = {kb.attr(f, "common_name") for f in avoided}
    return [f for f in avoided if kb.attr(f, "made_from") not in names]


def _food_options(kb: KnowledgeBase) -> list[dict]:
    """Mỗi tên chung một lựa chọn."""
    first = {}
    for f in kb.items("food"):
        first.setdefault(f["common_name"], f["id"])
    return [{"id": food, "name": name, "group": kb.name(kb.group_of(food))} for name, food in first.items()]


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
        "foods": _food_options(kb),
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


def _other_allergies(errors, data) -> list[str]:
    """Dị ứng ngoài danh mục: nhận một chuỗi hoặc danh sách chuỗi."""
    other = data.get("other_allergies") or []
    if isinstance(other, str):
        other = [other]
    if not isinstance(other, (list, tuple)) or not all(isinstance(x, str) for x in other):
        errors.append({"field": "other_allergies", "message": "phải là chuỗi hoặc danh sách chuỗi"})
        return []
    return [x.strip() for x in other if x.strip()]


def _check_fields(errors, data) -> None:
    errors += [{"field": name, "message": "trường không có trong định dạng hồ sơ"}
               for name in data if name not in REQUIRED + OPTIONAL]
    errors += [{"field": name, "message": "bắt buộc phải nhập"} for name in REQUIRED if data.get(name) is None]


def _read_fields(kb: KnowledgeBase, data: dict) -> dict:
    """Đọc và kiểm tra từng trường. Ném ProfileError liệt kê mọi lỗi cùng lúc."""
    errors: list[dict] = []
    _check_fields(errors, data)
    options = form_options(kb)
    ids = {key: [x["id"] for x in values] for key, values in options.items() if isinstance(values, list)}
    all_foods = [f["id"] for f in kb.items("food")]

    def foods(name):
        chosen = _ids(errors, data, name, all_foods, "food_")
        return chosen and list(dict.fromkeys(food_family(kb, f)[0] for f in chosen))

    def required_choice(name, prefix=""):
        # thiếu trường đã được báo ở _check_fields, không báo lần hai
        return None if data.get(name) is None else _choice(errors, data, name, ids[name], prefix)

    values = {
        "age": _number(errors, data, "age", integer=True, minimum=options["age_min"]),
        "weight_kg": _number(errors, data, "weight_kg"),
        "height_cm": _number(errors, data, "height_cm"),
        "sex": required_choice("sex"),
        "activity": required_choice("activity"),
        "diet": required_choice("diet", "diet_"),
        "goal": _choice(errors, data, "goal", ids["goal"], default="none"),
        "goal_priority": _choice(errors, data, "goal_priority", ids["goal_priority"], default="balanced"),
        "allergies": _ids(errors, data, "allergies", ids["allergies"], "allergen_"),
        "avoid": foods("avoid"),
        "likes": foods("likes") or [],
        "dislikes": foods("dislikes") or [],
    }
    both = sorted(set(values["likes"]) & set(values["dislikes"]))
    if both:
        errors.append({"field": "dislikes", "message": f"vừa thích vừa không thích: {', '.join(kb.attr(f, 'common_name') for f in both)}"})
    values["other_allergies"] = _other_allergies(errors, data)
    if errors:
        raise ProfileError(errors)
    return values


def _warnings(kb: KnowledgeBase, v: dict) -> list[str]:
    """Những điều người dùng nên biết dù hồ sơ hợp lệ."""
    clash = [f for f in v["likes"] if f in (v["avoid"] or [])]
    no_bmi = v["goal"] in NEEDS_BMI and (v["weight_kg"] is None or v["height_cm"] is None)
    notes = [
        (v["allergies"] is None, "Chưa khai báo dị ứng nên hệ thống không kết luận món nào là phù hợp. "
                                 "Nếu không dị ứng chất nào, hãy xác nhận điều đó."),
        (v["other_allergies"], f"Hệ thống chưa có tri thức về dị ứng {', '.join(v['other_allergies'])} nên không kết luận "
                               "món nào là phù hợp. Hãy hỏi bác sĩ hoặc chuyên gia dinh dưỡng."),
        (v["avoid"] is None, "Chưa khai báo thực phẩm cần tránh nên hệ thống không kết luận món nào là phù hợp. "
                             "Nếu không cần tránh gì, hãy xác nhận điều đó."),
        (clash, f"{', '.join(kb.attr(f, 'common_name') for f in clash)} vừa nằm trong mục thích vừa trong mục cần tránh; hệ thống ưu tiên tránh."),
        (v["sex"] == "unspecified", "Chưa có giới tính nên không ước tính được nhu cầu năng lượng."),
        (no_bmi, "Mục tiêu giảm cân và tăng cân cần cả cân nặng và chiều cao để tính BMI."),
    ]
    return [text for applies, text in notes if applies]


def _as_edges(kb: KnowledgeBase, v: dict) -> list[dict]:
    """Các quan hệ của người dùng với chế độ ăn, dị nguyên và thực phẩm."""
    def each(foods, family=food_family):
        return list(dict.fromkeys(f for chosen in foods or [] for f in family(kb, chosen)))

    def edge(relation, target, **attributes):
        return {"id": f"runtime_{relation}__{target}", "relation": relation, "subject_id": RUNTIME_USER,
                "object_id": target, "attributes": attributes, "_meta": {"source_ids": [RUNTIME_SOURCE["id"]]}}

    return [edge("follows_diet", v["diet"]),
            *(edge("allergic_to", a) for a in v["allergies"] or []),
            *(edge("avoids_food", f) for f in each(v["avoid"], avoided_family)),
            *(edge("prefers_food", f, preference="like") for f in each(v["likes"])),
            *(edge("prefers_food", f, preference="dislike") for f in each(v["dislikes"]))]


def parse_profile(kb: KnowledgeBase, data: dict) -> Profile:
    """Kiểm tra hồ sơ nhập và sinh Facts. Ném ProfileError liệt kê mọi lỗi cùng lúc."""
    if not isinstance(data, dict):
        raise ProfileError([{"field": "profile", "message": "hồ sơ phải là một object JSON"}])
    v = _read_fields(kb, data)
    context = {key: v[key] for key in ("age", "sex", "activity", "goal_priority")}
    if v["other_allergies"]:
        context["other_allergies"] = ", ".join(v["other_allergies"])
    context.update({key: v[key] for key in ("weight_kg", "height_cm") if v[key] is not None})
    entity = {
        "id": RUNTIME_USER, "name": str(data.get("name") or "").strip() or "Bạn", "context": context,
        "nutrition_goal": v["goal"],
        "allergy_status": "unknown" if v["allergies"] is None else "complete",
        "avoid_status": "unknown" if v["avoid"] is None else "complete",
        "_meta": {"source_ids": [RUNTIME_SOURCE["id"]]},
    }
    return Profile(entity, _as_edges(kb, v), _warnings(kb, v))
