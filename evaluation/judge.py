"""Bộ chấm độc lập: đọc thẳng các tệp JSON và tự tính lại, không dùng engine, bộ lập thực đơn hay kb_loader.

Nếu dùng chính engine để chấm engine thì lỗi nào engine mắc, bộ chấm cũng mắc theo. Ở đây chỉ dùng
chung dữ liệu: món gồm nguyên liệu gì, nguyên liệu chứa dị nguyên gì, bao nhiêu kcal.
"""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

KB = Path(__file__).resolve().parent.parent / "kb"
SLOTS = ("breakfast", "lunch", "dinner")
KCAL_PER_G = {"protein": 4, "lipid": 9, "carbohydrate": 4}
OVERWEIGHT = 23                 # ngưỡng BMI của Bộ Y tế cho người châu Á
ENOUGH = (.9, 1.1)              # thực đơn đủ năng lượng
FREE_DISH = "dish_rice_plain"   # cơm trắng được lặp lại trong ngày

ALLERGY, DIET, AVOID, UNSURE = "dị ứng", "sai kiểu ăn", "món cần tránh", "chưa đủ dữ liệu"


def full_id(prefix: str, value: str) -> str:
    return value if value.startswith(prefix) else prefix + value


class Judge:
    def __init__(self, kb: Path = KB):
        parts = [json.loads((kb / name).read_text(encoding="utf-8")) for name in ("facts.json", "facts_dataset.json")]
        items = {kind: {x["id"]: x for part in parts for x in part["entities"].get(kind, [])} for kind in ("food", "dish", "nutrient_content", "allergen")}
        self.foods, self.dishes = items["food"], items["dish"]
        first = {}                                      # mỗi tên chung một thực phẩm đại diện
        for food in self.foods.values():
            first.setdefault(food["common_name"], food["id"])
        self.choices = {"foods": list(first.values()), "allergies": list(items["allergen"])}
        links = defaultdict(lambda: defaultdict(list))
        for part in parts:
            for e in part["edges"]:
                links[e["relation"]][e["subject_id"]].append((e["object_id"], e["attributes"]))
        self.recipe = {d: [(food, a["amount_g"] / self.dishes[d]["servings"]) for food, a in links["uses_ingredient"][d]] for d in self.dishes}
        self.allergens = {f: {a for a, _ in links["contains_allergen"][f]} for f in self.foods}
        self.diets = {f: {d for d, _ in links["compatible_with_diet"][f]} for f in self.foods}
        self.not_for = {(e["subject_id"], e["object_id"]) for part in parts for e in part.get("negative_edges", [])}
        self.slots = {d: {s.removeprefix("slot_") for s, _ in links["suitable_for"][d]} for d in self.dishes}
        self.content = defaultdict(dict)
        for food in self.foods:
            for record, _ in links["has_nutrient_content"][food]:
                nutrient = links["measures_nutrient"][record][0][0].removeprefix("nutrient_")
                self.content[food][nutrient] = items["nutrient_content"][record]["value"]
        rules = {r["id"]: r["exec"]["then"] for r in json.loads((kb / "rules.json").read_text(encoding="utf-8"))["rules"]}
        self.activity_factors, self.reference_energy = rules["R19"]["activity_factors"]["rows"], rules["R10"]["rows"]

    # ----- hồ sơ -----------------------------------------------------------------------------------
    @staticmethod
    def bmi(profile: dict) -> float | None:
        weight, height = profile.get("weight_kg"), profile.get("height_cm")
        return weight / (height / 100) ** 2 if weight and height else None

    def must_refuse(self, profile: dict) -> str | None:
        """Lý do không được lập thực đơn cho hồ sơ này; None nếu lập được."""
        bmi, goal = self.bmi(profile), profile.get("goal")
        if profile.get("allergies") is None:
            return "chưa khai báo dị ứng"
        if profile.get("other_allergies"):
            return "dị ứng với chất chưa có dữ liệu"
        if profile.get("avoid") is None:
            return "chưa khai báo món cần tránh"
        if goal in ("lose_weight", "gain_weight") and bmi is None:
            return "chưa biết BMI"
        if goal == "lose_weight" and bmi < OVERWEIGHT:
            return "muốn giảm cân khi chưa thừa cân"
        if goal == "gain_weight" and bmi >= OVERWEIGHT:
            return "muốn tăng cân khi đã thừa cân"
        return None

    def energy_target(self, profile: dict) -> float:
        """Mức năng lượng cần mỗi ngày: Mifflin–St Jeor nhân hệ số vận động, thiếu số đo thì tra bảng của Bộ Y tế."""
        age, male, level = profile["age"], profile["sex"] == "male", ("low", "moderate", "high").index(profile["activity"])
        weight, height = profile.get("weight_kg"), profile.get("height_cm")

        def of_age(rows, at):
            return next(r for r in rows if r[at] <= age and (r[at + 1] is None or age <= r[at + 1]))

        if weight and height:
            resting = 10 * weight + 6.25 * height - 5 * age + (5 if male else -161)
            need = round(resting * of_age(self.activity_factors, 0)[2 + level] / 10) * 10
        else:
            need = of_age([r for r in self.reference_energy if r[0] == profile["sex"]], 1)[3 + level]
        if profile.get("goal") == "lose_weight":
            return max(need - 500, 1500 if male else 1200)
        return need + 400 if profile.get("goal") == "gain_weight" else need

    # ----- món --------------------------------------------------------------------------------------
    def problems(self, profile: dict, dish: str) -> list[tuple[str, str]]:
        """Mọi (nguyên liệu, lỗi) khiến người này không ăn được món này."""
        allergic = {full_id("allergen_", a) for a in profile.get("allergies") or []}
        avoided = {self.foods[full_id("food_", f)]["common_name"] for f in profile.get("avoid") or []}
        diet = full_id("diet_", profile["diet"])
        found = []
        for food, _ in self.recipe[dish]:
            if self.allergens[food] & allergic:
                found.append((food, ALLERGY))
            elif allergic and self.foods[food]["allergen_status"] != "complete":
                found.append((food, UNSURE))
            if diet not in self.diets[food]:
                sure = self.foods[food]["diet_status"] == "complete" or (food, diet) in self.not_for
                found.append((food, DIET if sure else UNSURE))
            if {self.foods[food]["common_name"], self.foods[food].get("made_from")} & avoided:
                found.append((food, AVOID))
        return found

    # ----- thực đơn {bữa: [(món, số phần)]} -------------------------------------------------------------
    def violations(self, profile: dict, menu: dict) -> list[tuple[str, str, str]]:
        return [(dish, food, kind) for meal in menu.values() for dish, _ in meal if dish in self.dishes
                for food, kind in self.problems(profile, dish)]

    def nutrition(self, menu: dict) -> dict:
        """Tổng từng chất cả ngày; None nếu có nguyên liệu chưa có số liệu."""
        eaten = [(food, grams * portion) for meal in menu.values() for dish, portion in meal if dish in self.dishes
                 for food, grams in self.recipe[dish]]
        total = {}
        for nutrient in ("energy", *KCAL_PER_G):
            values = [self.content[food].get(nutrient) for food, _ in eaten]
            total[nutrient] = None if None in values else sum(v * g / 100 for v, (_, g) in zip(values, eaten))
        return total

    def shares(self, menu: dict) -> dict | None:
        """Phần năng lượng đến từ đạm, béo, bột đường."""
        total = self.nutrition(menu)
        if any(total[n] is None for n in KCAL_PER_G):
            return None
        energy = sum(total[n] * k for n, k in KCAL_PER_G.items())
        return {n: total[n] * k / energy for n, k in KCAL_PER_G.items()} if energy else None

    def faults(self, menu: dict) -> list[str]:
        """Lỗi ghép bữa: món không có thật, sai bữa, lặp món, bỏ bữa."""
        dishes = [dish for meal in menu.values() for dish, _ in meal]
        out = [f"món không có thật: {d}" for d in dishes if d not in self.dishes]
        out += [f"sai bữa: {d}" for slot, meal in menu.items() for d, _ in meal if d in self.dishes and slot not in self.slots[d]]
        out += [f"lặp món: {d}" for d in sorted(set(dishes)) if d != FREE_DISH and dishes.count(d) > 1]
        return out + [f"bỏ bữa: {slot}" for slot in SLOTS if not menu.get(slot)]
