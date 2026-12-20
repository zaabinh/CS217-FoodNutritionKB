"""Tóm tắt kết luận của engine thành các câu ngắn, mỗi câu có mã luật.

Có hai loại câu, và chúng không lặp nhau:

- ``why_menu``: vì sao thực đơn được chọn, có con số. Giao diện luôn hiện.
- ``menu_brief``, ``dish_brief``: món ăn cho người dùng những gì, **không có con số** vì màn hình
  đã hiện đủ. Đây là toàn bộ những gì AI (``src/llm``) được biết và được kể lại.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

from engine import ELIGIBLE, REVIEW
from services.menu_planning import ROLE_TEXT, adequate_band
from services.profile import avoided_by_choice, form_options
from wording import NUTRIENT, eaten, joined, listing, num, plain, sentence, short

SOURCE_MIN, SOURCE_MAX = .1, 3  # một thực phẩm được nêu khi góp từ 10% lượng chất; nêu tối đa ba
PLANT_MIN = 30                  # gam; rau nêm ít hơn mức này thì không kể là có rau
STORY = ("protein", "carbohydrate", "fiber")
# 10% giá trị tham chiếu hằng ngày của FDA: từ mức này một phần ăn mới được coi là có đóng góp về chất đó
WORTH_TELLING = {"protein": 5, "carbohydrate": 27.5, "fiber": 2.8, "calcium": 130}
LIGHT = 40                      # kcal mỗi phần, mức "ít năng lượng" của FDA
# cách gọi khác của từng chất, để biết một mệnh đề đang nói về chất nào
OWNER = {"protein": "đạm|protein|cơ bắp", "carbohydrate": "bột đường|tinh bột|năng lượng", "fiber": "chất xơ|tiêu hóa",
         "lipid": "chất béo", "calcium": "canxi|xương"}
ROLE_NOTE = {"main": "món đủ bữa", "savory": "món mặn, ăn với cơm", "staple": "món tinh bột, ăn với món mặn", "side": "món phụ",
             "soup": "món canh", "dessert": "món tráng miệng", "drink": "đồ uống"}


@dataclass(frozen=True)
class Fact:
    id: str
    text: str
    rules: tuple = ()
    must: bool = False              # tin người dùng cần biết, lời kể không được bỏ qua
    warn: bool = False              # điểm chưa ổn
    present: tuple = ()             # chất hoặc thực phẩm gây hại mà câu này nói là CÓ
    absent: tuple = ()              # ... mà câu này nói là KHÔNG có
    owner: str = ""                 # câu nói riêng về bữa hoặc chất nào; các cách gọi ngăn bởi |
    dishes: tuple = ()              # món chứa các thực phẩm vừa nêu

    @property
    def full(self) -> str:
        """Câu kèm tên món, là bản gửi cho AI và dùng để đối chiếu."""
        return self.text + (f" Có trong: {'; '.join(self.dishes)}." if self.dishes else "")


@dataclass(frozen=True)
class Brief:
    subject: str                    # đang giải thích điều gì
    facts: tuple
    vocabulary: tuple               # mọi tên riêng của hệ thống; lời kể chỉ được nhắc tên có trong dữ kiện
    dishes: tuple                   # riêng tên các món
    short: tuple                    # mã các dữ kiện đủ làm lời giải thích mẫu

    def plain_text(self) -> list[Fact]:
        return [f for f in self.facts if f.must or f.id in self.short]

    def gives(self) -> list[Fact]:
        """Phần nói thực phẩm nào cho chất nào, để giao diện liệt kê khi chưa dùng AI."""
        return [f for f in self.facts if f.dishes]


# ----- vì sao thực đơn được chọn, có con số -----------------------------------------------------
def _lower(name: str) -> str:
    return name[:1].lower() + name[1:]


def goal_name(consultation) -> str:
    goal = consultation.profile.entity["nutrition_goal"]
    return next((_lower(g["name"]) for g in form_options(consultation.kb)["goal"] if g["id"] == goal), "")


def _goal_sentence(goal: dict | None, name: str) -> str | None:
    """Mức đạt mục tiêu của thực đơn, theo đúng cách luật so sánh mục tiêu đó."""
    if not goal or goal["value"] is None:
        return None
    what = NUTRIENT[goal["nutrient"]]
    if "low" in goal:
        by_share = "share" in goal
        value, scale, unit = (goal["share"], 100, "% năng lượng") if by_share else (goal["value"], 1, f" {goal['unit']}")
        if goal["high"] is None:
            place = "chưa tới" if goal["distance"] else "đủ"
            return f"{what} {num(value * scale)}{unit}, {place} mức {num(goal['low'] * scale)}{unit} cần cho mục tiêu {name}."
        place = "nằm trong" if not goal["distance"] else "thấp hơn" if value < goal["low"] else "cao hơn"
        wanted = f"{num(goal['low'] * scale)}–{num(goal['high'] * scale)}{unit}"
        return f"{what} {num(value * scale)}{unit}, {place} khoảng {wanted} cần cho mục tiêu {name}."
    if goal.get("target"):
        gap, wanted = num(goal["distance"]), f"mức {num(goal['target'])} kcal cho mục tiêu {name}"
        return f"Đúng {wanted}." if gap == "0" else f"Lệch {gap} kcal so với {wanted}."
    return f"Cả ngày có {num(goal['value'])} {goal['unit']} {what.lower()}, chất bạn muốn tăng." if "direction" in goal else None


def _taste(plan: dict) -> list[Fact]:
    facts = []
    if plan["likes"]:
        facts.append(Fact("likes", f"Có thứ bạn thích: {listing(map(short, plan['likes']))}.", ("R08",)))
    if plan["dislikes"]:
        facts.append(Fact("dislikes", f"Có thứ bạn không thích lắm: {listing(map(short, plan['dislikes']))}.", ("R08",), must=True))
    return facts


def why_menu(plan: dict, goal: str) -> list[Fact]:
    """Vì sao thực đơn này được chọn, và những điểm còn phải đổi lại."""
    by_rule = {r["rule_id"] for r in plan["reasons"]}
    facts = []
    if text := _goal_sentence(plan["goal"], goal):
        facts.append(Fact("goal", text, tuple(r for r in ("R07", "R13") if r in by_rule)))
    facts += _taste(plan)
    if groups := plan["groups"]:
        text = (f"Có {groups['covered']} trong {groups['required']} nhóm thực phẩm, thiếu {', '.join(groups['missing']).lower()}."
                if groups["missing"] else f"Đủ cả {groups['required']} nhóm thực phẩm.")
        facts.append(Fact("groups", text, ("R14",)))
    if trade := plan["trade_off"]:
        facts.append(Fact("trade_off", "Đổi lại, " + plain(trade["text"]).split(";")[0] + ".", (trade["rule_id"], "R08")))
    return facts + [Fact(f"note_{i}", note, warn=True) for i, note in enumerate(plan["notes"], 1)]


# ----- thực phẩm nào cho chất nào ---------------------------------------------------------------
def _eaten(kb, servings) -> list[tuple[str, str, float]]:
    """(thực phẩm, món, gam ăn vào) của các món kèm khẩu phần."""
    return [(e["object_id"], dish, e["attributes"]["amount_g"] / kb.attr(dish, "servings") * portion)
            for dish, portion in servings for e in kb.objects("uses_ingredient", dish)]


def _source(kb, key: str, foods: list) -> Fact | None:
    """Một chất đến từ đâu: 'Đạm giúp xây dựng các mô, chủ yếu đến từ tôm, thêm từ thịt heo.'"""
    amount, dishes, complete = defaultdict(float), defaultdict(list), True
    for food, dish, grams in foods:
        name, value = eaten(kb.attr(food, "common_name")), kb.nutrient_value(food, f"nutrient_{key}")
        complete = complete and value is not None
        amount[name] += (value or 0) * grams / 100
        dishes[name].append(kb.name(dish))
    total = sum(amount.values())
    top = [n for n in sorted(amount, key=lambda n: (-amount[n], n)) if total and amount[n] / total >= SOURCE_MIN][:SOURCE_MAX]
    if not top:
        return None
    lead, *rest = top
    where = (f"có nhiều trong {joined(top)}" if not complete             # thiếu số liệu thì chưa biết ai đứng đầu
             else f"chủ yếu đến từ {lead}" + (f", thêm từ {joined(rest)}" if rest else "") if amount[lead] / total >= .5
             else f"đến nhiều nhất từ {joined(top)}")
    text = f"{NUTRIENT[key]} {kb.attr(f'nutrient_{key}', 'purpose')}, {where}."
    return Fact(f"source_{key}", text, ("R06",), owner=OWNER[key], dishes=tuple(dict.fromkeys(d for n in top for d in dishes[n])))


def _plants(kb, foods: list) -> list[Fact]:
    """Rau và trái cây có trong thực đơn, xếp theo lượng ăn."""
    facts = []
    for group, title, owner in (("group_vegetables", "Rau củ", "rau|rau củ"), ("group_fruits", "Trái cây", "trái cây")):
        grams, dishes = defaultdict(float), defaultdict(list)
        for food, dish, g in foods:
            if kb.group_of(food) == group:
                name = eaten(kb.attr(food, "common_name"))
                grams[name] += g
                dishes[name].append(kb.name(dish))
        top = [n for n in sorted(grams, key=lambda n: (-grams[n], n)) if grams[n] >= PLANT_MIN][:SOURCE_MAX]
        if top:
            facts.append(Fact(group.removeprefix("group_"), f"{title} có {joined(top)}.", ("R14",), owner=owner,
                              dishes=tuple(dict.fromkeys(d for n in top for d in dishes[n]))))
    return facts


# ----- thực đơn ------------------------------------------------------------------------------------
def _energy(consultation, plan: dict) -> Fact:
    if not plan["energy_target"]:
        return Fact("energy", "Hồ sơ chưa có đủ thông tin để biết bạn cần bao nhiêu năng lượng.", must=True)
    low, high = adequate_band(consultation.kb)
    ratio, level = plan["energy_ratio"], "mức bạn cần" if consultation.basis()["kind"] == "own" else "mức khuyến nghị"
    inside = low <= ratio <= high
    place = "vừa đủ so với" if inside else "thấp hơn" if ratio < low else "cao hơn"
    return Fact("energy", f"Năng lượng cả ngày {place} {level}.", ("R15", "R16"), must=not inside, warn=not inside)


def _goal(plan: dict, name: str) -> Fact | None:
    goal = plan["goal"]
    if not goal or goal["value"] is None:
        return None
    what, off = NUTRIENT[goal["nutrient"]].lower(), False
    if "low" in goal:
        off, value = bool(goal["distance"]), goal["share"] if "share" in goal else goal["value"]
        state = "đã đủ" if not off else "còn thấp hơn mức cần" if value < goal["low"] else "cao hơn mức cần"
        if "share" in goal and not off:
            state = "nằm trong khoảng cần"
        text = f"{'tỷ lệ' if 'share' in goal else 'lượng'} {what} trong ngày {state} cho mục tiêu này"
    elif goal.get("target"):
        off = goal["distance"] > goal["target"] * .05
        state = "sát mức cần" if not off else "thấp hơn mức cần" if goal["value"] < goal["target"] else "cao hơn mức cần"
        text = f"năng lượng cả ngày {state} cho mục tiêu này"
    elif "direction" in goal:
        text = f"hệ thống ưu tiên thực đơn nhiều {what}"
    else:
        return None
    used = {r["rule_id"] for r in plan["reasons"]}
    return Fact("goal", f"Mục tiêu của bạn là {name}; {text}.", tuple(r for r in ("R07", "R13") if r in used), must=off, warn=off)


def _safety(consultation, where: str) -> list[Fact]:
    """Những gì người dùng không ăn được và đã được loại. Chỉ gọi khi ứng viên đã đủ điều kiện."""
    kb, user = consultation.kb, consultation.profile.entity["id"]
    facts = []
    if allergens := tuple(kb.name(e["object_id"]) for e in kb.objects("allergic_to", user)):
        facts.append(Fact("allergy", f"Theo dữ liệu của hệ thống, {where} không chứa {', '.join(map(_lower, allergens))}, chất bạn dị ứng.",
                          ("R01", "R02"), absent=allergens))
    if avoided := tuple(dict.fromkeys(kb.attr(f, "common_name") for f in avoided_by_choice(kb, user))):
        facts.append(Fact("avoid", f"{where.capitalize()} không dùng {', '.join(map(_lower, avoided))}, thứ bạn muốn tránh.",
                          ("R04", "R02"), absent=avoided))
    diet = next((e["object_id"] for e in kb.objects("follows_diet", user)), None)
    if diet and diet != "diet_ordinary":
        facts.append(Fact("diet", f"{where.capitalize()} hợp kiểu ăn {_lower(kb.name(diet))} của bạn.", ("R03", "R02")))
    return facts


def _balance(plan: dict) -> list[Fact]:
    """Chỉ nói khi tỷ lệ đạm, béo, bột đường nằm ngoài khoảng khuyến nghị."""
    far = any(r["rule_id"] == "R18" for r in plan["reasons"])
    return [Fact(f"balance_{m['id']}", f"Tỷ lệ {NUTRIENT[m['id']].lower()} {'cao hơn' if m['share'] > m['high'] else 'thấp hơn'} khuyến nghị.",
                 ("R17", "R18") if far else ("R17",), must=far, warn=True) for m in plan["macros"] if not m["inside"]]


def menu_brief(consultation, plan: dict) -> Brief:
    """Dữ kiện về một thực đơn trong ``consultation.plan()['plans']``."""
    kb = consultation.kb
    foods = _eaten(kb, [(d["id"], d["portion"]) for m in plan["meals"] for d in m["dishes"]])
    wanted = [plan["goal"]["nutrient"]] if plan["goal"] and plan["goal"]["nutrient"] in OWNER else []
    facts = [_energy(consultation, plan), _goal(plan, goal_name(consultation))]
    facts += [_source(kb, key, foods) for key in dict.fromkeys([*wanted, *STORY])] + _plants(kb, foods)
    missing = plan["groups"]["missing"] if plan["groups"] else None
    if missing is not None:
        facts.append(Fact("groups", f"Thực đơn còn thiếu {', '.join(missing).lower()}." if missing else "Thực đơn có đủ các nhóm thực phẩm.",
                          ("R14",), must=bool(missing), warn=bool(missing)))
    facts += _taste(plan) + _balance(plan) + _safety(consultation, "các món trong thực đơn")
    facts += [Fact(f"note_{i}", note, must=True, warn=True) for i, note in enumerate(plan["notes"], 1) if not any(c.isdigit() for c in note)]
    facts += [Fact(m["slot"], f"{m['name']} có {'; '.join(d['name'] for d in m['dishes'])}.", owner=f"{m['name'].lower()}|{m['name'].split()[-1]}(?=:| có| là| gồm)") for m in plan["meals"]]
    return Brief("thực đơn này cho người dùng những gì", tuple(f for f in facts if f), vocabulary(kb), dish_names(kb),
                 ("energy", "goal", *(f"source_{k}" for k in OWNER), "vegetables", "fruits", "likes", "allergy", "avoid", "diet"))


# ----- một món -----------------------------------------------------------------------------------------
def alternatives(consultation, dish: str, top: int = 2) -> list[str]:
    """Món hợp lệ xếp cao nhất, cùng vai trò và cùng ăn được ở một bữa với món bị loại."""
    kb = consultation.kb
    slots = {e["object_id"] for e in kb.objects("suitable_for", dish)}
    same = [d["id"] for d in kb.items("dish") if d["role"] == kb.attr(dish, "role") and consultation.result.status(d["id"]) == ELIGIBLE
            and slots & {e["object_id"] for e in kb.objects("suitable_for", d["id"])}]
    return [x["id"] for x in consultation.rank_items(same, top)["items"]]


def _label(kb, food: str) -> str:
    """Tên gọn của một thực phẩm: 'Sữa nguyên kem 3.25%, bổ sung vitamin D' -> 'Sữa tươi', nhưng 'Giò lụa' giữ nguyên."""
    name = short(kb.name(food))
    return kb.attr(food, "common_name") if len(name) > 25 or any(c.isdigit() for c in name) else name


def _condition(condition: dict) -> Fact:
    """Người chưa khai dị ứng vẫn cần biết món có những chất gì để tự xét."""
    contains, unclear = condition["contains"], condition["unclear"]
    text = "không ghi nhận chất nào trong các nhóm dị ứng thường gặp ở món này."
    if contains:
        which = "một trong các chất đó" if len(contains) > 1 else "chất đó"
        text = f"món này có {joined([_lower(a) for a in contains])}; dị ứng {which} thì không ăn được."
    if unclear:
        text += f" Chưa rõ hết thành phần của {', '.join(map(short, unclear))}."
    return Fact("condition", f"Theo dữ liệu của hệ thống, {text}", ("R01", "R05"), present=tuple(contains))


def _blocked(consultation, detail: dict) -> list[Fact]:
    kb, dish = consultation.kb, detail["id"]
    verdict = "cần xem lại trước khi gợi ý cho bạn" if detail["status"] == REVIEW else "không hợp với bạn"
    facts = [Fact("verdict", f"{detail['name']} {verdict}.", must=True)]
    allergens = [kb.name(e["object_id"]) for e in kb.objects("allergic_to", consultation.profile.entity["id"])]
    avoided = [kb.attr(step["path"][0]["id"], "common_name") for step in detail["trace"] if step["rule_id"] == "R04"]
    for i, reason in enumerate(detail["reasons"], 1):
        about_dish = reason["summary"].startswith(("có ", "không hợp"))      # còn lại là chuyện của hồ sơ
        text = reason["text"]
        for e in kb.objects("uses_ingredient", dish):
            text = text.replace(kb.name(e["object_id"]), _label(kb, e["object_id"]))
        text = plain(text)
        for allergen in allergens:
            text = text.replace(f"chứa {allergen}", f"chứa {_lower(allergen)}")
        harmful = {"allergen_match": [a for a in allergens if a in reason["summary"]], "explicit_avoid": avoided}
        facts.append(Fact(f"reason_{i}", sentence(("món " if about_dish else "") + text), (reason["rule_id"],),
                          must=True, present=tuple(dict.fromkeys(harmful.get(reason["reason"], ())))))
    if condition := consultation.condition(dish):
        facts.append(_condition(condition))
    if others := alternatives(consultation, dish):
        role = ROLE_TEXT.get(kb.attr(dish, "role"), "món")
        facts.append(Fact("instead", f"Cùng là {role}, bạn ăn được: {'; '.join(map(kb.name, others))}.", ("R09",)))
    return facts


def _allowed(consultation, detail: dict) -> list[Fact]:
    kb, dish, cells = consultation.kb, detail["id"], detail["nutrients"]
    foods = _eaten(kb, [(dish, 1)])
    facts = [Fact("verdict", f"{detail['name']} hợp với bạn.", ("R09",), must=True), Fact("role", f"Đây là {ROLE_NOTE[kb.attr(dish, 'role')]}.")]
    facts += [_source(kb, key, foods) for key, enough in WORTH_TELLING.items() if (cells[key]["value"] or 0) >= enough]
    facts += _plants(kb, foods)
    if cells["energy"]["value"] is not None and cells["energy"]["value"] <= LIGHT:
        facts.append(Fact("light", "Món này ít năng lượng.", ("R06",)))
    scores = consultation.rank_items([dish])["items"][0]
    if scores["likes"]:
        facts.append(Fact("likes", f"Món có thứ bạn thích: {listing(scores['likes'])}.", ("R08",)))
    if scores["dislikes"]:
        facts.append(Fact("dislikes", f"Món có thứ bạn không thích lắm: {listing(scores['dislikes'])}.", ("R08",), must=True))
    return [f for f in facts if f] + _safety(consultation, "món này")


def dish_brief(consultation, dish: str) -> Brief:
    """Dữ kiện về một món: món cho bạn gì, hoặc vì sao bị loại và có thể đổi sang món nào."""
    detail = consultation.explain(dish)
    blocked = bool(detail["reasons"])
    facts = _blocked(consultation, detail) if blocked else _allowed(consultation, detail)
    subject = "vì sao món này không được gợi ý cho người dùng" if blocked else "món này cho người dùng những gì"
    return Brief(subject, tuple(facts), vocabulary(consultation.kb), dish_names(consultation.kb),
                 ("condition", "instead", "allergy", "avoid", "diet", "light", "likes", "source_protein", "vegetables", "fruits"))


def dish_names(kb) -> tuple:
    return tuple(d["name"] for d in kb.items("dish"))


def vocabulary(kb) -> tuple:
    """Tên món, thực phẩm, dị nguyên, nhóm thực phẩm và chất dinh dưỡng có trong CSTT."""
    names = {name for key, name in NUTRIENT.items() if key != "energy"}
    for food in kb.items("food"):
        names |= {food["common_name"], eaten(food["common_name"])}
    names |= {x["name"] for concept in ("dish", "allergen", "food_group") for x in kb.items(concept)}
    return tuple(sorted(names))
