"""Lập thực đơn ba bữa cho một hồ sơ: chuẩn bị số liệu -> tìm kiếm -> engine kiểm chứng -> diễn đạt.

Thực đơn máy ghép ra được đưa vào bộ nhớ làm việc như Facts tạm thời rồi chạy lại
qua đúng các luật trong kb/rules.json. Luật quyết định thực đơn nào hợp lệ và xếp
trước; phần tìm kiếm chỉ đề xuất. Nhờ vậy thực đơn sinh ra có giải thích như mọi
kết luận khác.

Không có phương án đủ năng lượng thì trả về phương án gần nhất kèm nguyên nhân.
Dị ứng và chế độ ăn không bao giờ được nới.
"""
from __future__ import annotations

from functools import reduce
from itertools import product

from engine import ELIGIBLE
from services.profile import food_family
from services.search import EMPTY, Combo, Outcome, Pattern, Slot, Wishes, off_band, plan_day

SOURCE = {"source_ids": ["source_design"]}
# thứ tự này cũng là thứ tự bày món trong một bữa
ROLE_TEXT = {"main": "món chính", "savory": "món mặn", "staple": "món ăn với món mặn", "side": "món phụ", "soup": "canh",
             "dessert": "tráng miệng", "drink": "đồ uống"}
ROLES = list(ROLE_TEXT)
STATUS = {"ok": "ok", "energy": "energy_not_met", "none": "no_menu"}


# ----- đọc tri thức -------------------------------------------------------------
def _rule_action(kb, action: str) -> dict:
    """Tham số của luật đầu tiên dùng hành động này; {} nếu KB không có."""
    return next((r["exec"]["then"] for r in kb.rules if r["exec"]["then"]["action"] == action), {})


def _macro_bounds(kb, meaning: str) -> tuple:
    """Khoảng tỷ lệ đạm, béo, bột đường theo ý nghĩa: recommended (khuyến nghị) hoặc acceptable (chấp nhận)."""
    for rule in kb.rules:
        then = rule["exec"]["then"]
        if then["action"] == "macro_balance" and then.get("meaning") == meaning:
            return tuple(tuple(then["ranges"][n]) for n in then["factors"])
    return ()


def adequate_band(kb) -> tuple[float, float]:
    """Khoảng được coi là đủ năng lượng, theo luật phân loại và nhãn mà luật xếp hạng ưu tiên."""
    preferred = _rule_action(kb, "prefer_level").get("preferred")
    low = 0.0
    for band in _rule_action(kb, "classify_ratio").get("bands", []):
        high = band.get("below", band.get("up_to", float("inf")))
        if band["label"] == preferred:
            return low, high
        low = high
    return 0.0, float("inf")


def _goal_spec(consultation) -> dict:
    """Chất dinh dưỡng, cách so sánh và mức ngang nhau của mục tiêu người dùng, theo R07/R13."""
    goal, engine = consultation.profile.entity["nutrition_goal"], consultation.engine
    rules = {r["id"]: r for r in consultation.kb.rules}
    for rule_id, goals in engine.goal_specs():
        if goal in goals:
            return {**goals[goal], "tolerance": engine.tolerance(rules[rule_id], consultation.result, "menu")}
    return {}


def _aim(consultation, goal: dict) -> dict:
    """Cách so mục tiêu ở cấp thực đơn (closest_to, within, share_within) đổi sang tham số tìm kiếm."""
    mode = goal.get("by_concept", {}).get("menu", {})
    if mode.get("mode") == "closest_to":
        return {"aim": "energy"}
    if mode.get("mode") == "share_within":
        return {"aim": "share", "goal_range": (mode["low"], mode["high"]), "goal_macro": list(mode["factors"]).index(goal["nutrient"])}
    if mode.get("mode") == "within":
        wanted = consultation.result.user_values.get(mode["target"], {}).get("value") or {"low": 0.0, "high": 0.0}
        return {"aim": "range", "goal_range": (wanted["low"], float("inf") if wanted["high"] is None else wanted["high"])}
    return {"aim": "more"}


def _wishes(consultation) -> Wishes:
    kb, goal = consultation.kb, _goal_spec(consultation)
    return Wishes(
        target=consultation.result.user_values.get("energy_target", {}).get("value"),
        band=adequate_band(kb),
        tolerance=goal.get("tolerance", 0.0),
        macro_ranges=_macro_bounds(kb, "recommended"), macro_limits=_macro_bounds(kb, "acceptable"),
        **_aim(consultation, goal))


class _Encoder:
    """Đổi món trong CSTT thành Combo: mỗi món, thực phẩm được thích, nhóm thực phẩm là một bit."""

    def __init__(self, consultation):
        self.c = consultation
        kb = consultation.kb
        self.dish_bit = {d["id"]: 1 << i for i, d in enumerate(kb.items("dish"))}
        self.food_bit = {f["id"]: 1 << i for i, f in enumerate(kb.items("food"))}
        coverage = _rule_action(kb, "group_coverage")
        self.group_bit = {g: 1 << i for i, g in enumerate(coverage.get("groups", []))}
        self.goal = _goal_spec(consultation).get("nutrient")
        self.factors = _rule_action(kb, "macro_balance").get("factors", {})
        likes = {"like": set(), "dislike": set()}
        for e in kb.objects("prefers_food", consultation.profile.entity["id"]):
            likes[e["attributes"]["preference"]].add(e["object_id"])
        self.liked, self.disliked = likes["like"], likes["dislike"]

    def combo(self, dish: str, portion: float) -> Combo:
        kb, nutrients = self.c.kb, self.c.result.nutrients[dish]
        foods = self.c.engine.foods_of(dish)
        return Combo(
            items=((dish, portion),), dishes=self.dish_bit[dish], roles=frozenset([kb.attr(dish, "role")]),
            energy=nutrients["nutrient_energy"] * portion,
            goal=(nutrients[self.goal] or 0) * portion if self.goal else 0.0,
            macros=tuple((nutrients[n] or 0) * k * portion for n, k in self.factors.items()) or EMPTY.macros,
            likes=sum(self.food_bit[f] for f in foods if f in self.liked),
            dislikes=sum(self.food_bit[f] for f in foods if f in self.disliked),
            groups=sum({self.group_bit.get(kb.group_of(f), 0) for f in foods}))


def _usable_dishes(consultation) -> dict[str, list[str]]:
    """Món engine kết luận hợp lệ và biết năng lượng, theo khung bữa."""
    kb, res = consultation.kb, consultation.result
    out = {}
    for slot in kb.items("meal_slot"):
        dishes = [e["subject_id"] for e in kb.subjects("suitable_for", slot["id"])]
        out[slot["id"]] = [d for d in dishes if res.status(d) == ELIGIBLE
                           and res.nutrients[d]["nutrient_energy"] is not None]
    return out


def _patterns(planning: dict, options: dict[str, list[Combo]], loose: bool = False) -> list[Pattern]:
    """Các khuôn bữa ghép được từ món còn lại; ``options``: vai trò -> món kèm từng mức khẩu phần.

    Không khuôn nào đủ món bắt buộc, hoặc ``loose``, thì thêm khuôn chỉ có món kèm, ăn với cơm nếu có.
    """
    def pick(roles):
        return [c for role in roles for c in options.get(role, [])]

    out = []
    for pattern in planning["meal_patterns"]:
        parts = [options.get(role, []) for role in pattern["required_roles"]]
        if all(parts):
            bases = [reduce(Combo.join, combination) for combination in product(*parts)]
            out.append(Pattern(bases, pick(pattern["optional_roles"]), pattern["max_dishes"]))
    if out and not loose:
        return out
    optional = {role: None for p in planning["meal_patterns"] for role in p["optional_roles"]}
    largest = max(p["max_dishes"] for p in planning["meal_patterns"])
    return [*out, Pattern(pick(planning.get("fallback_roles", [])) or pick(optional), pick(optional), largest - 1)]


def _search(consultation, limit: int) -> Outcome:
    kb, encoder, wishes = consultation.kb, _Encoder(consultation), _wishes(consultation)
    planning = kb.raw["rules"]["planning"]
    sizes, by_slot = planning["portions"], {}
    wishes.repeatable = {d: bit for d, bit in encoder.dish_bit.items() if d in planning.get("repeatable_dishes", [])}
    for slot_id, dishes in _usable_dishes(consultation).items():
        options = by_slot[slot_id] = {}
        for dish in dishes:
            role = kb.attr(dish, "role")
            portions = sizes.get(dish) or sizes.get(role, sizes["other"]) if wishes.target else [1]
            options.setdefault(role, []).extend(encoder.combo(dish, p) for p in portions)

    def day(loose):
        shares = {s: (kb.attr(s, "energy_share_min"), kb.attr(s, "energy_share_max")) for s in by_slot}
        return plan_day([Slot(s, _patterns(planning, options, loose), shares[s]) for s, options in by_slot.items()], wishes, limit)

    def gap(outcome):
        return min((off_band(sum(m.energy for m in plan), wishes) for plan in outcome.plans), default=float("inf"))

    # quá ít món chính để ba bữa vừa không lặp món vừa đủ năng lượng thì cho phép bữa chỉ có món kèm
    strict = day(loose=False)
    return min(strict, day(loose=True), key=gap) if gap(strict) else strict


# ----- kiểm chứng bằng engine -----------------------------------------------------
def _as_facts(kb, plans) -> tuple[dict, list[dict]]:
    """Ghi các thực đơn đề xuất thành thực thể và cạnh giống thực đơn có sẵn trong KB."""
    slots = kb.items("meal_slot")
    entities, edges = {"meal": [], "menu": []}, []

    def edge(relation, subject, target, **attributes):
        edges.append({"id": f"plan_{subject}__{target}", "relation": relation, "subject_id": subject,
                      "object_id": target, "attributes": attributes, "_meta": SOURCE})

    for number, meals in enumerate(plans, 1):
        menu = f"menu_plan_{number}"
        entities["menu"].append({"id": menu, "name": f"Thực đơn {number}", "scope": "one_day", "_meta": SOURCE})
        for slot, meal in zip(slots, meals):
            meal_id = f"meal_plan_{number}_{slot['meal_type']}"
            entities["meal"].append({"id": meal_id, "name": slot["name"], "meal_type": slot["meal_type"], "_meta": SOURCE})
            edge("contains_meal", menu, meal_id)
            for dish, portion in meal.items:
                edge("contains_dish", meal_id, dish, servings=portion)
    return entities, edges


def _pick_different(checked, ranked: list[str], top: int, minimum: int) -> list[str]:
    """Chọn lần lượt theo thứ hạng, bỏ thực đơn quá giống cái đã chọn; thiếu thì nới dần mức khác nhau."""
    dishes = {m: {e["object_id"] for meal in checked.kb.objects("contains_meal", m)
                  for e in checked.kb.objects("contains_dish", meal["object_id"])} for m in ranked}
    chosen: list[str] = []
    for needed in range(minimum, 0, -1):
        for menu in ranked:
            if len(chosen) == top:
                return chosen
            if menu not in chosen and all(len(dishes[menu] - dishes[c]) >= needed for c in chosen):
                chosen.append(menu)
    return chosen


# ----- diễn đạt ---------------------------------------------------------------------
def _describe_dish(checked, edge: dict) -> dict:
    kb, dish, portion = checked.kb, edge["object_id"], edge["attributes"]["servings"]
    role = kb.attr(dish, "role")
    return {"id": dish, "name": kb.name(dish), "role": role, "role_text": ROLE_TEXT.get(role, role), "portion": portion,
            "energy": round(checked.result.nutrients[dish]["nutrient_energy"] * portion)}


def _meal_notes(slot: dict, dishes: list[dict], share: float | None, patterns: list[dict]) -> list[str]:
    """Những điểm bữa ăn chưa đúng khuôn mẫu, để người dùng biết."""
    notes, roles = [], {d["role"] for d in dishes}
    if not any(set(p["required_roles"]) <= roles for p in patterns):
        notes.append(f"{slot['name']} không có món chính vì không còn món đủ bữa hay món mặn nào phù hợp với hồ sơ.")
    low, high = slot["energy_share_min"], slot["energy_share_max"]
    if share is not None and not low <= round(share, 3) <= high:
        notes.append(f"{slot['name']} chiếm {share * 100:.0f}% năng lượng ngày, ngoài khoảng {low * 100:.0f}–{high * 100:.0f}%.")
    return notes


def _describe_menu(checked, item: dict) -> dict:
    kb, res = checked.kb, checked.result
    patterns = kb.raw["rules"]["planning"]["meal_patterns"]
    target = res.user_values.get("energy_target", {}).get("value")
    slots = {s["meal_type"]: s for s in kb.items("meal_slot")}
    meals, notes = [], []
    for contains in kb.objects("contains_meal", item["id"]):
        meal = contains["object_id"]
        slot = slots[kb.attr(meal, "meal_type")]
        energy = res.nutrients[meal]["nutrient_energy"]
        share = energy / target if target else None
        dishes = sorted((_describe_dish(checked, e) for e in kb.objects("contains_dish", meal)), key=lambda d: ROLES.index(d["role"]))
        notes += _meal_notes(slot, dishes, share, patterns)
        meals.append({"id": meal, "slot": slot["meal_type"], "name": slot["name"], "energy": round(energy),
                      "share": None if share is None else round(share, 3), "dishes": dishes})
    return {**item, "energy_target": target, "meals": meals, "notes": notes}


def _blocked_dishes(consultation, slot_id: str) -> list[dict]:
    """Vì sao món của một bữa bị loại, gộp theo nguyên nhân. can_change = người dùng có thể tự đổi."""
    kb, res = consultation.kb, consultation.result
    groups: dict[str, dict] = {}
    for e in kb.subjects("suitable_for", slot_id):
        dish = e["subject_id"]
        if res.status(dish) == ELIGIBLE:
            continue
        for reason in consultation.reasons(dish):
            group = groups.setdefault(reason["summary"], {"cause": reason["summary"], "rule_id": reason["rule_id"],
                                                          "can_change": reason["reason"] == "explicit_avoid", "dishes": []})
            group["dishes"].append(kb.name(dish))
    return sorted(groups.values(), key=lambda g: -len(g["dishes"]))


def _suggestions(consultation, best_ratio: float | None) -> list[dict]:
    """Thử bỏ từng thực phẩm người dùng tự tránh xem có giúp không. Không thử với dị ứng và chế độ ăn."""
    out = []
    avoided = [e["object_id"] for e in consultation.kb.objects("avoids_food", consultation.profile.entity["id"])]
    for food in dict.fromkeys(food_family(consultation.kb, f)[0] for f in avoided):
        relaxed = consultation.without_avoiding(food)
        gained = sum(map(len, _usable_dishes(relaxed).values())) - sum(map(len, _usable_dishes(consultation).values()))
        if gained <= 0:
            continue
        ratio = _best_ratio(relaxed)
        if ratio is not None and (best_ratio is None or ratio > best_ratio + 0.01):
            out.append({"food": food, "energy_ratio": round(ratio, 3),
                        "text": f"Nếu chấp nhận {consultation.kb.attr(food, 'common_name')}, thực đơn có thể đạt khoảng "
                                f"{ratio * 100:.0f}% mục tiêu năng lượng."})
    return out


def _best_ratio(consultation) -> float | None:
    """Tỷ lệ năng lượng gần khoảng đủ nhất có thể đạt; None nếu không lập được thực đơn."""
    wishes = _wishes(consultation)
    if not wishes.target:
        return None
    return _nearest_ratio((sum(m.energy for m in plan) / wishes.target for plan in _search(consultation, 40).plans), wishes)


def _nearest_ratio(ratios, wishes: Wishes) -> float | None:
    return min(ratios, key=lambda r: off_band(r * wishes.target, wishes), default=None)


def _diagnosis(consultation, best_ratio: float | None) -> dict:
    usable = _usable_dishes(consultation)
    slots = []
    for slot in consultation.kb.items("meal_slot"):
        total = len(consultation.kb.subjects("suitable_for", slot["id"]))
        slots.append({"slot": slot["meal_type"], "name": slot["name"], "usable": len(usable[slot["id"]]), "total": total,
                      "blocked": _blocked_dishes(consultation, slot["id"])})
    # mọi món của mọi bữa bị chặn bởi đúng một nguyên nhân: lỗi nằm ở hồ sơ, không phải ở món
    rules = {b["rule_id"] for s in slots for b in s["blocked"]}
    causes = {b["cause"] for s in slots for b in s["blocked"]}
    common = rules.pop() if len(causes) == 1 and not any(s["usable"] for s in slots) else None
    return {"slots": slots, "common_cause": common, "best_energy_ratio": None if best_ratio is None else round(best_ratio, 3),
            "suggestions": _suggestions(consultation, best_ratio)}


def _message(status: str, diagnosis: dict | None) -> str | None:
    if status == STATUS["ok"]:
        return None
    if status == STATUS["energy"]:
        return (f"Không có cách ghép nào đủ năng lượng với các món phù hợp hiện có. Dưới đây là phương án gần nhất, "
                f"đạt {diagnosis['best_energy_ratio'] * 100:.0f}% mục tiêu.")
    empty = [s for s in diagnosis["slots"] if not s["usable"]]
    if empty:
        causes = list(dict.fromkeys(b["cause"] for s in empty for b in s["blocked"]))[:3]
        if diagnosis["common_cause"]:
            return f"Chưa lập được thực đơn: {causes[0]}."
        return (f"Không lập được thực đơn vì không còn món nào phù hợp cho {', '.join(s['name'].lower() for s in empty)}. "
                f"Nguyên nhân: {'; '.join(causes)}.")
    return "Không lập được thực đơn ba bữa mà không lặp món với các món phù hợp hiện có."


def _verify(consultation, plans: list[tuple]) -> tuple:
    """Đưa thực đơn vào bộ nhớ làm việc, cho engine suy diễn và xếp hạng."""
    checked = consultation.with_facts(*_as_facts(consultation.kb, plans))
    return checked, checked.rank_items([f"menu_plan_{i}" for i in range(1, len(plans) + 1)])


def plan_menus(consultation, top: int = 3, candidates: int = 40) -> dict:
    """Lập ``top`` thực đơn khác nhau. Trả về dict chuyển được sang JSON, trừ khóa ``checked``."""
    outcome, wishes = _search(consultation, candidates), _wishes(consultation)
    checked, ranked = _verify(consultation, outcome.plans)
    accepted = [x["id"] for x in ranked["items"]]
    minimum = consultation.kb.raw["rules"]["planning"]["min_different_dishes"]
    picked = checked.rank_items(_pick_different(checked, accepted, top, minimum))["items"]
    # đánh số lại theo thứ hạng để người dùng chỉ thấy Thực đơn 1, 2, 3
    chosen = [outcome.plans[int(x["id"].rsplit("_", 1)[1]) - 1] for x in picked]
    final, ranked = _verify(consultation, chosen)
    plans = [_describe_menu(final, x) for x in ranked["items"]]

    ratio = _nearest_ratio((p["energy_ratio"] for p in plans), wishes) if wishes.target else None
    enough = not wishes.target or (ratio is not None and off_band(ratio * wishes.target, wishes) == 0)
    status = STATUS["none"] if not plans else STATUS["ok"] if enough else STATUS["energy"]
    diagnosis = None if status == STATUS["ok"] else _diagnosis(consultation, ratio)
    meal_type = {s["id"]: s["meal_type"] for s in consultation.kb.items("meal_slot")}
    return {"status": status, "message": _message(status, diagnosis), "plans": plans, "diagnosis": diagnosis,
            "search": {"meal_candidates": {meal_type[k]: v for k, v in outcome.meals.items()},
                       "combinations_checked": outcome.checked, "verified_by_engine": len(outcome.plans),
                       "rejected_by_engine": len(outcome.plans) - len(accepted)},
            "checked": final}
