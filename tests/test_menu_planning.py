"""Kiểm thử phần máy tự lập thực đơn: an toàn, đúng khuôn bữa, đủ năng lượng, tối ưu, chẩn đoán.

Kỳ vọng được tính lại từ dữ liệu thô của KB hoặc bằng vét cạn, không dùng lại kết quả
của bộ tìm kiếm.
"""
import itertools
import json
import random
import subprocess
import sys
import time
import unittest

from case_runner import ROOT, base_raw

from kb_loader import KnowledgeBase
from services.advisor import Advisor
from services.menu_planning import _patterns
from services.search import Combo, Pattern, Slot, Wishes, plan_day
from validate_kb import errors_only, validate
from working_memory import extend

ADVISOR = Advisor()
KB = ADVISOR.kb
FEW = Advisor(KnowledgeBase(base_raw()))         # chỉ các món soạn tay, đủ ít để có hồ sơ không lập nổi thực đơn
BASIC = {"age": 25, "sex": "male", "activity": "moderate", "diet": "ordinary", "allergies": [], "avoid": []}
PLANNING = KB.raw["rules"]["planning"]
PROFILES = 45
VEGAN = {"age": 24, "sex": "female", "activity": "high", "diet": "vegan", "goal": "prefer_fiber"}


def profile(**changes):
    return {**BASIC, **changes}


def linked(relation, subject, kb=KB):
    """Đích của một quan hệ, đọc thẳng từ dữ liệu thô."""
    return {e["object_id"] for e in kb.raw["facts"]["edges"] if e["relation"] == relation and e["subject_id"] == subject}


def dishes_of(plan):
    return [d for meal in plan["meals"] for d in meal["dishes"]]


def random_profile(rnd, foods, allergens):
    avoid = rnd.sample(foods, rnd.randint(0, 3))
    tastes = rnd.sample([f for f in foods if f not in avoid], 4)
    return {"age": rnd.randint(18, 85), "sex": rnd.choice(["male", "female"]),
            "activity": rnd.choice(["low", "moderate", "high"]), "weight_kg": rnd.randint(45, 95), "height_cm": 165,
            "diet": rnd.choice(["ordinary", "vegetarian", "vegan"]),
            "goal": rnd.choice(["none", "prefer_protein", "prefer_fiber", "prefer_calcium", "lose_weight", "gain_weight",
                                "build_muscle", "prefer_low_fat"]),
            "allergies": rnd.sample(allergens, rnd.randint(0, 2)), "avoid": avoid,
            "likes": tastes[:2], "dislikes": tastes[2:]}


class EveryPlan(unittest.TestCase):
    """Mọi thực đơn sinh ra cho các hồ sơ ngẫu nhiên."""

    @classmethod
    def setUpClass(cls):
        rnd = random.Random(2026)
        foods, allergens = [f["id"] for f in ADVISOR.options()["foods"]], [a["id"] for a in KB.items("allergen")]
        cls.cases = [(data, ADVISOR.consult(data).plan())
                     for data in (random_profile(rnd, foods, allergens) for _ in range(PROFILES))]
        cls.plans = [(data, result, plan) for data, result in cls.cases for plan in result["plans"]]

    def test_sample_covers_all_outcomes(self):
        self.assertLessEqual({"ok", "no_menu"}, {r["status"] for _, r in self.cases})         # energy_not_met: xem lớp NoSolution
        self.assertGreater(len(self.plans), PROFILES)

    def test_never_violates_allergy_avoid_or_diet(self):
        for data, _, plan in self.plans:
            avoided = {KB.attr(f, "common_name") for f in data["avoid"]}
            for dish in dishes_of(plan):
                for food in linked("uses_ingredient", dish["id"]):
                    self.assertFalse(linked("contains_allergen", food) & set(data["allergies"]), (data, food))
                    self.assertTrue(not data["allergies"] or KB.attr(food, "allergen_status") == "complete", (data, food))
                    self.assertNotIn(KB.attr(food, "common_name"), avoided)
                    self.assertIn(f"diet_{data['diet']}", linked("compatible_with_diet", food))

    def test_engine_accepts_everything_the_search_proposes(self):
        self.assertTrue(all(r["search"]["rejected_by_engine"] == 0 for _, r in self.cases))

    def test_three_meals_follow_a_pattern(self):
        for _, _, plan in self.plans:
            self.assertEqual([m["slot"] for m in plan["meals"]], ["breakfast", "lunch", "dinner"])
            for meal in plan["meals"]:
                roles = [d["role"] for d in meal["dishes"]]
                self.assertEqual(len(set(roles)), len(roles), roles)
                for dish in meal["dishes"]:
                    self.assertIn(f"slot_{meal['slot']}", linked("suitable_for", dish["id"]))
                    sizes = PLANNING["portions"]
                    self.assertIn(dish["portion"], sizes.get(dish["id"]) or sizes.get(dish["role"], sizes["other"]))
                follows = [p for p in PLANNING["meal_patterns"] if set(p["required_roles"]) <= set(roles)
                           and set(roles) <= {*p["required_roles"], *p["optional_roles"]} and len(roles) <= p["max_dishes"]]
                if not follows:
                    self.assertTrue(any(note.startswith(f"{meal['name']} không có món chính") for note in plan["notes"]), roles)

    def test_savory_dish_always_comes_with_rice(self):
        meals = [{d["role"] for d in meal["dishes"]} for _, _, plan in self.plans for meal in plan["meals"]]
        self.assertGreater(sum("savory" in roles for roles in meals), 20)
        self.assertTrue(all("staple" in roles for roles in meals if "savory" in roles))

    def test_only_rice_is_eaten_twice_or_in_big_portions(self):
        for _, _, plan in self.plans:
            for dish in dishes_of(plan):
                if dish["role"] == "staple" and dish["id"] != "dish_rice_plain":
                    self.assertLessEqual(dish["portion"], 2, dish["name"])

    def test_only_rice_is_repeated_in_a_day(self):
        for _, _, plan in self.plans:
            ids = [d["id"] for d in dishes_of(plan) if d["id"] not in PLANNING["repeatable_dishes"]]
            self.assertEqual(len(ids), len(set(ids)))

    def test_no_menu_only_when_a_meal_has_nothing_left(self):
        """Còn từ 10 món mỗi bữa thì luôn ghép được; từng có lỗi các bữa giữ lại trùng món nhau nên báo hết cách."""
        for data, result in self.cases:
            if not result["plans"]:
                self.assertLess(min(s["usable"] for s in result["diagnosis"]["slots"]), 10, data)

    def test_status_matches_the_energy_of_every_plan(self):
        for data, result, plan in self.plans:
            enough = 0.9 <= plan["energy_ratio"] <= 1.1
            self.assertEqual(result["status"] == "ok", enough, (data, plan["energy_ratio"]))

    def test_message_quotes_a_plan_that_is_shown(self):
        for _, result in self.cases:
            if result["status"] == "energy_not_met":
                self.assertIn(result["diagnosis"]["best_energy_ratio"], [round(p["energy_ratio"], 3) for p in result["plans"]])

    def test_energy_is_the_sum_of_raw_data(self):
        energy = {}
        content = {x["id"]: x["value"] for x in KB.items("nutrient_content")}
        for food in KB.items("food"):
            energy[food["id"]] = next(content[c] for c in linked("has_nutrient_content", food["id"])
                                      if "nutrient_energy" in linked("measures_nutrient", c))
        for _, _, plan in self.plans[:40]:
            total = 0
            for dish in dishes_of(plan):
                grams = {e["object_id"]: e["attributes"]["amount_g"] for e in KB.raw["facts"]["edges"]
                         if e["relation"] == "uses_ingredient" and e["subject_id"] == dish["id"]}
                whole = sum(energy[f] * g / 100 for f, g in grams.items())
                total += whole / KB.attr(dish["id"], "servings") * dish["portion"]
            self.assertAlmostEqual(plan["nutrients"]["energy"]["value"], total, delta=0.02)

    def test_plans_are_numbered_by_rank_and_differ(self):
        for _, result in self.cases:
            names = [p["name"] for p in result["plans"]]
            self.assertEqual(names, [f"Thực đơn {i}" for i in range(1, len(names) + 1)])
            for a, b in itertools.combinations(result["plans"], 2):
                self.assertNotEqual({d["id"] for d in dishes_of(a)}, {d["id"] for d in dishes_of(b)})

    def test_trade_off_only_mentions_plans_that_are_shown(self):
        for _, result in self.cases:
            shown = {p["id"] for p in result["plans"]}
            for plan in result["plans"]:
                if plan["trade_off"]:
                    self.assertIn(plan["trade_off"]["compared_to"], shown)


class Optimality(unittest.TestCase):
    """So với vét cạn mọi cách ghép trên bài toán nhỏ sinh ngẫu nhiên."""

    LIMITS = ((0.1, 0.35), (0.15, 0.35), (0.45, 1.0))

    @staticmethod
    def problem(rnd):
        def combo(i, role, portion=1.0):
            kcal = tuple(x * portion for x in macros[i])
            return Combo(((f"d{i:02}", portion),), 1 << i, frozenset([role]), sum(kcal), kcal[0] / 4, kcal, 0, 0, 0)

        macros = [(rnd.uniform(20, 170), rnd.uniform(20, 170), rnd.uniform(80, 350)) for _ in range(12)]
        extras = [(10, "side"), (11, "dessert")]
        return [Slot(key, [Pattern([combo(i, "main", p) for i in mains for p in (1, 1.5, 2)], [combo(i, r) for i, r in extras], 3)],
                     (0.25, 0.4)) for key, mains in (("a", range(4)), ("b", range(3, 8)), ("c", range(5, 10)))]

    @staticmethod
    def rice_problem(rnd):
        """Bữa trưa và tối là cơm với món mặn, được lặp cơm; bữa sáng là một món đủ bữa."""
        def combo(i, role, portion=1.0):
            kcal = tuple(x * portion for x in macros[i])
            return Combo(((f"d{i:02}", portion),), 1 << i, frozenset([role]), sum(kcal), kcal[0] / 4, kcal, 0, 0, 0)

        macros = [(rnd.uniform(20, 120), rnd.uniform(20, 120), rnd.uniform(40, 200)) for _ in range(12)]
        macros[0] = (16.0, 4.0, 170.0)                                        # cơm trắng
        rice = [combo(0, "staple", p) for p in (1, 2)]
        extras = [combo(10, "side"), combo(11, "soup")]
        slots = [Slot("a", [Pattern([combo(i, "main", p) for i in (1, 2, 3) for p in (1.5, 2.5)], extras, 3)], (0.25, 0.4))]
        for key, savory in (("b", (4, 5, 6)), ("c", (5, 6, 7))):
            bases = [combo(i, "savory", p).join(r) for i in savory for p in (1, 1.5) for r in rice]
            slots.append(Slot(key, [Pattern(bases, extras, 4)], (0.25, 0.4)))
        return slots

    @staticmethod
    def all_meals(slot, target):
        for pattern in slot.patterns:
            for base in pattern.bases:
                for size in range(pattern.max_dishes - len(base.items) + 1):
                    for extras in itertools.combinations(pattern.extras, size):
                        meal = base
                        for extra in extras:
                            meal = meal.join(extra)
                        if slot.share[0] * target <= meal.energy <= slot.share[1] * target:
                            yield meal

    def score(self, plan):
        total = plan[0].join(plan[1]).join(plan[2])
        shares = [m / sum(total.macros) for m in total.macros]
        return sum(lo <= s <= hi for s, (lo, hi) in zip(shares, self.LIMITS)), round(total.goal, 6)

    def compare(self, build, target, **wishes):
        """Số bài có lời giải; mỗi bài, kết quả tìm kiếm phải bằng phương án tốt nhất trong mọi phương án hợp lệ."""
        solved, once = 0, ~sum(wishes.get("repeatable", {}).values())
        for seed in range(25):
            slots = build(random.Random(seed))
            valid = [p for p in itertools.product(*(list(self.all_meals(s, target)) for s in slots))
                     if not (p[0].dishes & p[1].dishes & once or (p[0].dishes | p[1].dishes) & p[2].dishes & once)
                     and 0.9 * target <= sum(m.energy for m in p) <= 1.1 * target]
            found = plan_day(slots, Wishes(target=target, macro_limits=self.LIMITS, **wishes)).plans
            if valid:
                solved += 1
                self.assertEqual(self.score(found[0]), max(map(self.score, valid)), f"seed {seed}")
        return solved

    def test_finds_the_best_menu(self):
        self.assertGreater(self.compare(self.problem, 2000), 15)

    def test_finds_the_best_menu_of_rice_meals(self):
        self.assertGreater(self.compare(self.rice_problem, 1500, repeatable={"d00": 1}), 15)

    def test_real_kb_goal_is_not_beaten_by_stored_menus(self):
        """Thực đơn máy lập không kém thực đơn viết tay đủ năng lượng và có cùng số chất ở mức chấp nhận."""
        for goal in ("prefer_protein", "prefer_fiber", "prefer_calcium"):
            consultation = ADVISOR.consult(profile(goal=goal, goal_priority="strict"))

            def merit(menu):
                return menu["goal"]["value"] if goal == "prefer_protein" else -menu["goal"]["distance"]

            best = merit(consultation.plan()["plans"][0])
            for menu in consultation.recommend("menu", top=None)["items"]:
                if menu["energy_level"] == "adequate":
                    self.assertGreaterEqual(best, merit(menu), (goal, menu["id"]))


class Wanted(unittest.TestCase):
    def test_liked_food_is_used_when_the_cost_is_small(self):
        data = profile(goal="prefer_protein", likes=["beef_cooked"])
        self.assertTrue(any("bạn thích" in r["text"] for r in ADVISOR.consult(data).plan()["plans"][0]["reasons"]))

    def test_strict_goal_is_never_lower_than_balanced(self):
        for likes in (["lentil_boiled"], ["tofu_firm"], ["egg_boiled"]):
            data = profile(goal="prefer_protein", likes=likes)
            balanced, strict = (ADVISOR.consult({**data, "goal_priority": p}).plan()["plans"][0]["nutrients"]["protein"]["value"]
                                for p in ("balanced", "strict"))
            self.assertGreaterEqual(strict, balanced)

    def test_weight_loss_stays_near_the_target(self):
        result = ADVISOR.consult(profile(goal="lose_weight", weight_kg=85, height_cm=165)).plan()
        self.assertEqual(result["status"], "ok")
        self.assertAlmostEqual(result["plans"][0]["energy_ratio"], 1, delta=0.05)

    def test_without_energy_target_portions_are_not_scaled(self):
        result = ADVISOR.consult(profile(sex="unspecified")).plan()
        self.assertTrue(result["plans"])
        for plan in result["plans"]:
            self.assertIsNone(plan["energy_ratio"])
            self.assertEqual({d["portion"] for d in dishes_of(plan)}, {1})

    def test_unbalanced_menu_is_ranked_below_an_acceptable_one(self):
        """R18 xét trước mục tiêu: đạm vượt 35% năng lượng thì không được xếp trên."""
        def meal(i, protein, fat, carb):
            return Combo(((f"d{i}", 1),), 1 << i, frozenset(["main"]), protein + fat + carb, protein / 4, (protein, fat, carb), 0, 0, 0)
        slots = [Slot(k, [Pattern([meal(2 * i, 350, 100, 200), meal(2 * i + 1, 130, 150, 370)], [], 1)], (0.25, 0.4)) for i, k in enumerate("abc")]
        wishes = Wishes(target=2000, macro_limits=((0.1, 0.35), (0.15, 0.35), (0.45, 1)))
        best = plan_day(slots, wishes).plans[0]
        total = best[0].join(best[1]).join(best[2])
        self.assertLessEqual(total.macros[0] / sum(total.macros), 0.35)
        self.assertGreaterEqual(total.macros[2] / sum(total.macros), 0.45)


class SmallCases(unittest.TestCase):
    @staticmethod
    def dish(i, role, energy, groups=0):
        return Combo(((f"d{i:02}", 1),), 1 << i, frozenset([role]), energy, 0.0, (energy * .15, energy * .25, energy * .6), 0, 0, groups)

    def test_one_outstanding_soup_does_not_block_the_day(self):
        """Mọi bữa tốt nhất đều có cùng một món canh; vẫn phải giữ bữa dùng canh khác để tối không hết cách."""
        savory = [self.dish(i, "savory", 450) for i in range(50)]
        soups = [self.dish(50, "soup", 150, groups=0b111), self.dish(51, "soup", 150)]
        slots = [Slot("a", [Pattern([self.dish(60, "main", 600)], [], 1)], (0.25, 0.4)),
                 *(Slot(key, [Pattern(savory, soups, 2)], (0.28, 0.4)) for key in "bc")]
        plans = plan_day(slots, Wishes(target=2000)).plans
        self.assertTrue(plans)
        self.assertEqual({p[1].items[1][0] for p in plans} | {p[2].items[1][0] for p in plans}, {"d50", "d51"})

    def test_rice_is_eaten_with_side_dishes_when_no_savory_is_left(self):
        rice, side, soup = self.dish(0, "staple", 200), self.dish(1, "side", 80), self.dish(2, "soup", 90)
        pattern, = _patterns(PLANNING, {"staple": [rice], "side": [side], "soup": [soup]})
        self.assertEqual((pattern.bases, pattern.extras), ([rice], [side, soup]))
        without_rice, = _patterns(PLANNING, {"side": [side], "soup": [soup]})
        self.assertEqual(without_rice.bases, [side, soup])


class NoSolution(unittest.TestCase):
    def test_undeclared_allergy_names_the_real_cause(self):
        result = ADVISOR.consult(profile(allergies=None)).plan()
        self.assertEqual((result["status"], result["plans"]), ("no_menu", []))
        self.assertIn("chưa khai báo", result["message"])
        self.assertEqual(result["diagnosis"]["suggestions"], [])

    def test_suggests_only_what_the_user_can_change(self):
        result = FEW.consult({**VEGAN, "allergies": ["sesame"], "avoid": ["peanut_roasted"]}).plan()
        self.assertEqual(result["status"], "energy_not_met")
        self.assertEqual(len(result["diagnosis"]["suggestions"]), 1)
        suggestion = result["diagnosis"]["suggestions"][0]
        self.assertEqual(suggestion["food"], "food_peanut_roasted")
        self.assertGreater(suggestion["energy_ratio"], result["diagnosis"]["best_energy_ratio"])

    def test_allergy_is_never_suggested_to_be_relaxed(self):
        allergic = FEW.consult({**VEGAN, "allergies": ["peanut"], "avoid": ["peanut_roasted"]}).plan()
        self.assertNotEqual(allergic["status"], "ok")
        self.assertEqual(allergic["diagnosis"]["suggestions"], [])
        changeable = {b["rule_id"] for s in allergic["diagnosis"]["slots"] for b in s["blocked"] if b["can_change"]}
        self.assertLessEqual(changeable, {"R04"})

    def test_blocked_dishes_add_up(self):
        result = FEW.consult({**VEGAN, "allergies": [], "avoid": ["peanut_roasted"]}).plan()
        for slot in result["diagnosis"]["slots"]:
            blocked = {d for group in slot["blocked"] for d in group["dishes"]}
            self.assertEqual(slot["usable"] + len(blocked), slot["total"])

    def test_losing_a_dish_never_helps(self):
        """Từng có lỗi: còn đúng một món chính thì không lập được thực đơn, hết món chính lại lập được."""
        avoid, best = ["vn_1001", "lentil_boiled", "chickpea_boiled", "tofu_firm"], []
        for n in range(len(avoid) + 1):
            result = ADVISOR.consult({**VEGAN, "allergies": [], "avoid": avoid[:n]}).plan()
            self.assertEqual((result["status"], len(result["plans"])), ("ok", 3), avoid[:n])
            best.append(sum("không có món chính" in note for note in result["plans"][0]["notes"]))
        self.assertEqual(best[0], 0)
        self.assertEqual(best, sorted(best), "càng ít món chính thì càng nhiều bữa phải bỏ món chính")


class Interface(unittest.TestCase):
    def test_same_input_gives_same_result_and_kb_is_unchanged(self):
        files = {p: p.read_bytes() for p in (ROOT / "kb").glob("*.json")}
        before = json.dumps(KB.raw, sort_keys=True)
        first, second = (json.dumps(ADVISOR.consult(profile(goal="prefer_fiber")).plan(), ensure_ascii=False) for _ in range(2))
        self.assertEqual(first, second)
        self.assertEqual(json.dumps(KB.raw, sort_keys=True), before)
        self.assertEqual({p: p.read_bytes() for p in files}, files)

    def test_plan_can_be_explained_afterwards(self):
        consultation = ADVISOR.consult(profile())
        plan = consultation.plan()["plans"][0]
        detail = consultation.planned.explain(plan["id"])
        self.assertIn("R09", detail["rules_fired"])
        self.assertEqual(detail["nutrients"]["energy"], plan["nutrients"]["energy"])

    def test_command_line(self):
        for name, code, text in (("gym", 0, "Thực đơn 1:"), ("vegan_active", 0, "R16: đủ năng lượng"),
                                 ("khong_co", 1, "Không tìm thấy tệp")):
            run = subprocess.run([sys.executable, str(ROOT / "src/consult.py"), f"examples/profiles/{name}.json", "--plan"],
                                 cwd=ROOT, capture_output=True, encoding="utf-8")
            self.assertEqual(run.returncode, code, run.stderr)
            self.assertIn(text, run.stdout)

    def test_planning_knowledge_is_checked(self):
        def edit(path, value):
            raw = base_raw()
            *parents, last = path
            node = raw["rules"]["planning"]
            for key in parents:
                node = node[key]
            node[last] = value
            return raw

        self.assertEqual(errors_only(validate(base_raw())), [])
        for path, value in ((("meal_patterns",), []), (("meal_patterns", 0, "required_roles"), []),
                            (("meal_patterns", 0, "required_roles"), ["khong_co"]), (("meal_patterns", 1, "optional_roles"), ["khong_co"]),
                            (("meal_patterns", 1, "max_dishes"), 1), (("repeatable_dishes",), ["khong_co"]), (("fallback_roles",), ["khong_co"]),
                            (("portions", "main"), []), (("portions", "other"), [-1]), (("portions", "khong_co"), [1])):
            with self.subTest(path=path, value=value):
                self.assertIn("planning_invalid", {i.code for i in errors_only(validate(edit(path, value)))})


class Scale(unittest.TestCase):
    """Thêm 150 món giả vào KB, gấp đôi cỡ hiện tại."""

    MACROS = {"starch": (3, 1, 28), "protein": (20, 8, 4), "vegetables": (2, 0.3, 6), "fruits": (1, 0.3, 14), "dairy": (4, 3, 6)}
    RECIPES = {"main": (("starch", 200), ("protein", 100), ("vegetables", 80)), "savory": (("protein", 100), ("vegetables", 40)), "side": (("vegetables", 150),),
               "soup": (("vegetables", 120), ("protein", 30)), "dessert": (("fruits", 150),), "drink": (("dairy", 200),)}

    @classmethod
    def big_kb(cls):
        rnd, meta = random.Random(5), {"source_ids": ["source_design"]}
        entities, edges = {"food": [], "nutrient_content": [], "dish": []}, []

        def edge(relation, subject, target, **attributes):
            edges.append({"id": f"big_{relation}_{subject}__{target}", "relation": relation, "subject_id": subject,
                          "object_id": target, "attributes": attributes, "_meta": meta})

        foods = {f"food_big_{g}_{i}": g for g in cls.MACROS for i in range(20)}
        for food, group in foods.items():
            entities["food"].append({"id": food, "name": food, "common_name": food, "food_state": "cooked", "allergen_status": "complete",
                                     "origin": "dairy" if group == "dairy" else "plant", "diet_status": "complete", "_meta": meta})
            edge("belongs_to_group", food, f"group_{group}")
            edge("compatible_with_diet", food, "diet_ordinary")
            p, f, c = (x * rnd.uniform(0.6, 1.4) for x in cls.MACROS[group])
            values = {"energy": 4 * p + 9 * f + 4 * c, "protein": p, "lipid": f, "carbohydrate": c, "fiber": 2, "calcium": 30}
            for nutrient, value in values.items():
                content = f"nc_big_{food}_{nutrient}"
                entities["nutrient_content"].append({"id": content, "value": round(value, 2), "basis_g": 100, "status": "known",
                                                     "source_id": "source_design", "source_record_id": "gia"})
                edge("has_nutrient_content", food, content)
                edge("measures_nutrient", content, f"nutrient_{nutrient}")
        for i in range(150):
            dish, role = f"dish_big_{i}", rnd.choice(["main", "savory"] * 2 + ["side", "soup", "dessert", "drink"])
            entities["dish"].append({"id": dish, "name": dish, "servings": 1, "role": role, "recipe_status": "complete", "_meta": meta})
            for group, grams in cls.RECIPES[role]:
                edge("uses_ingredient", dish, rnd.choice([f for f in foods if foods[f] == group]),
                     amount_g=round(grams * rnd.uniform(0.7, 1.3)), unit="g", quantity_basis="recipe_total")
            for slot in rnd.sample(["breakfast", "lunch", "dinner"], rnd.choice([1, 2, 2, 3])):
                edge("suitable_for", dish, f"slot_{slot}")
        return extend(KnowledgeBase.from_dir(), entities, edges)

    def test_about_240_dishes(self):
        kb = self.big_kb()
        self.assertEqual(errors_only(validate(kb.raw)), [])
        advisor = Advisor(kb)
        for goal in ("prefer_protein", "lose_weight"):
            start = time.perf_counter()
            result = advisor.consult(profile(goal=goal, weight_kg=85, height_cm=165)).plan()
            self.assertEqual((result["status"], len(result["plans"])), ("ok", 3))
            self.assertLess(time.perf_counter() - start, 15)          # máy thường khoảng 1 giây; để rộng cho máy CI chậm


if __name__ == "__main__":
    unittest.main()
