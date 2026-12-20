"""Kiểm tra bữa theo mẫu MT01–MT06 (R16 cấu trúc, R17 thời điểm). Dùng chung cho engine,
validator và scripts/generate_meals_menus.py để ba nơi cùng một định nghĩa.

Quy tắc (pipeline mục 7.2):
- Mỗi Meal đúng một template (REL16).
- Role bắt buộc (REL14): đúng 1 món; role tùy chọn (REL15): 0..1 món; không role ngoài template.
- assigned_role của cạnh REL09 phải là một role của món theo REL13; một món chỉ chiếm một slot.
- R17: meal.meal_type thuộc template.meal_times.
"""
from __future__ import annotations

from collections import Counter


def template_spec(kb, template_id):
    """(required_roles, optional_roles, meal_times) của template từ REL14/REL15."""
    required = {e["object_id"] for e in kb.objects("requires_role", template_id)}
    optional = {e["object_id"] for e in kb.objects("allows_role", template_id)}
    times = (kb.entity(template_id) or {}).get("meal_times", [])
    return required, optional, times


def dish_roles(kb, dish_id):
    return {e["object_id"] for e in kb.objects("has_meal_role", dish_id)}


def structure_problems(kb, meal_id):
    """Danh sách lỗi cấu trúc (R16) của một Meal; rỗng nghĩa là hợp lệ."""
    templates = [e["object_id"] for e in kb.objects("instantiates_template", meal_id)]
    if len(templates) != 1:
        return [f"cần đúng 1 template, có {len(templates)}"]
    required, optional, _ = template_spec(kb, templates[0])
    problems = []
    slots = Counter()
    dishes = kb.objects("contains_dish", meal_id)
    if len({e["object_id"] for e in dishes}) != len(dishes):
        problems.append("một món xuất hiện hai lần trong bữa")
    for e in dishes:
        role = e.get("attributes", {}).get("assigned_role")
        if role not in dish_roles(kb, e["object_id"]):
            problems.append(f"{e['object_id']}: assigned_role {role!r} không phải role của món (REL13)")
        if role not in required | optional:
            problems.append(f"{e['object_id']}: role {role!r} không có trong {templates[0]}")
        slots[role] += 1
    for role in sorted(required):
        if slots[role] != 1:
            problems.append(f"role bắt buộc {role}: {slots[role]} món, cần 1")
    for role in sorted(optional):
        if slots[role] > 1:
            problems.append(f"role tùy chọn {role}: {slots[role]} món, tối đa 1")
    return problems


def time_problems(kb, meal_id):
    """Lỗi thời điểm (R17): meal_type phải thuộc meal_times của template."""
    templates = [e["object_id"] for e in kb.objects("instantiates_template", meal_id)]
    if len(templates) != 1:
        return [f"cần đúng 1 template, có {len(templates)}"]
    meal_type = (kb.entity(meal_id) or {}).get("meal_type")
    times = template_spec(kb, templates[0])[2]
    return [] if meal_type in times else [f"{meal_type} không thuộc {templates[0]}.meal_times {times}"]


def roles_for_time(kb, meal_type):
    """Tập role xuất hiện trong ít nhất một template hợp lệ ở thời điểm meal_type (dùng cho context Dish)."""
    roles = set()
    for t in kb.items("meal_template"):
        required, optional, times = template_spec(kb, t["id"])
        if meal_type in times:
            roles |= required | optional
    return roles
