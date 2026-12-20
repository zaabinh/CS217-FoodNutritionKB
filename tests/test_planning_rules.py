"""Kiểm thử phần tri thức phục vụ lập thực đơn: mức ngang nhau (R07/R13), R15–R18, R05 mở rộng."""
import copy
import random
import unittest

from case_runner import base_raw, engine_for

from engine import ELIGIBLE, REVIEW, Engine, InferenceResult
from kb_loader import KnowledgeBase, load_raw
from services.advisor import Advisor
from validate_kb import errors_only, validate
from working_memory import extend

ADVISOR = Advisor()
FEW = Advisor(KnowledgeBase(base_raw()))         # chỉ các món soạn tay: kết quả không đổi khi bộ món nhập thêm thay đổi
BASIC = {"age": 20, "sex": "male", "activity": "high", "diet": "ordinary", "allergies": [], "avoid": []}
GOALS = {"prefer_protein": "protein", "prefer_fiber": "fiber", "prefer_calcium": "calcium"}


def consult(**changes):
    return ADVISOR.consult({**BASIC, **changes})


def order(consultation, level="dish"):
    return [x["id"] for x in consultation.recommend(level, top=None)["items"]]


def scaled_menus(kb, menu, factors):
    """Nhân khẩu phần của một thực đơn có sẵn; trả về KB mới và id các thực đơn."""
    entities, edges, ids = {"meal": [], "menu": []}, [], []
    source = {"source_ids": ["source_design"]}
    for factor in factors:
        mid = f"menu_x{str(factor).replace('.', '_')}"
        ids.append(mid)
        entities["menu"].append({"id": mid, "name": mid, "scope": "one_day", "_meta": source})
        for e in kb.objects("contains_meal", menu):
            meal = kb.entity(e["object_id"])
            new = f"{meal['id']}__{mid}"
            entities["meal"].append({**meal, "id": new})
            edges.append({"id": f"t_{new}", "relation": "contains_meal", "subject_id": mid, "object_id": new,
                          "attributes": {}, "_meta": source})
            for d in kb.objects("contains_dish", meal["id"]):
                edges.append({**d, "id": f"t_{new}_{d['object_id']}", "subject_id": new,
                              "attributes": {"servings": d["attributes"]["servings"] * factor}})
    return extend(kb, entities, edges), ids


class Tolerance(unittest.TestCase):
    """Chênh trong mức cho phép thì sở thích quyết định; ngoài mức thì mục tiêu quyết định."""

    def test_groups_are_measured_from_the_best_item(self):
        def tiers(values, tolerance, **info):
            return list(Engine._tiers({f"i{k}": (v, dict(info)) for k, v in enumerate(values)}, tolerance).values())

        self.assertEqual(tiers([100, 91, 90, 89, 81], 0.1), [0, 0, 0, 1, 1])        # 89 so với 100, không phải 90
        self.assertEqual(tiers([-100, -110, -111], 0.1), [0, 0, 1])                # càng thấp càng tốt
        self.assertEqual(tiers([-5, -60, -70], 0.05, target=1200), [0, 0, 1])      # tính trên mục tiêu
        self.assertEqual(tiers([0, 0, float("-inf"), float("-inf")], 0.1), [0, 0, 1, 1])

    def test_liked_dish_moves_up_within_tolerance_and_the_price_is_stated(self):
        c = FEW.consult({**BASIC, "goal": "prefer_protein", "likes": ["beef_cooked"]})
        top = c.recommend("dish")["items"]
        self.assertEqual([x["id"] for x in top[:2]], ["dish_beef_rice", "dish_rice_chicken"])
        self.assertEqual(top[0]["trade_off"]["compared_to"], "dish_rice_chicken")
        self.assertAlmostEqual(top[0]["trade_off"]["gap"], 37.435 - 34.235, places=1)
        self.assertIsNone(top[1]["trade_off"])

    def test_strict_priority_ignores_preferences(self):
        for goal in GOALS:
            plain = FEW.consult({**BASIC, "goal": goal, "goal_priority": "strict"})
            for liked in ("beef_cooked", "tofu_firm", "banana_raw"):
                self.assertEqual(order(FEW.consult({**BASIC, "goal": goal, "goal_priority": "strict", "likes": [liked]})), order(plain))

    def test_without_preferences_dishes_follow_the_goal_exactly(self):
        for goal, nutrient in GOALS.items():
            items = consult(goal=goal).recommend("dish", top=None)["items"]
            values = [x["nutrients"][nutrient]["value"] for x in items]
            self.assertEqual(values, sorted(values, reverse=True), goal)
            self.assertTrue(all(x["trade_off"] is None for x in items))

    def test_preference_never_costs_more_than_the_tolerance(self):
        rng = random.Random(10)
        foods = [f["id"] for f in ADVISOR.options()["foods"]]
        changed = 0
        for _ in range(60):
            goal = rng.choice(list(GOALS))
            picks = rng.sample(foods, 6)
            items = consult(goal=goal, likes=picks[:3], dislikes=picks[3:]).recommend("dish", top=None)["items"]
            values = [x["nutrients"][GOALS[goal]]["value"] for x in items]
            changed += values != sorted(values, reverse=True)
            for i, high in enumerate(values):
                for low in values[i + 1:]:
                    self.assertGreaterEqual(high, 0.9 * low - 0.02)
        self.assertGreater(changed, 20, "sở thích phải thực sự có tác dụng")

    def test_tolerance_comes_from_the_kb(self):
        raw = base_raw()
        rule = next(r for r in raw["rules"]["rules"] if r["id"] == "R07")
        self.assertEqual(rule["exec"]["then"]["tolerance"], {"food": 0.1, "dish": 0.1, "meal": 0.1, "menu": 0.05})
        rule["exec"]["then"]["tolerance"]["dish"] = 0.02
        c = Advisor(KnowledgeBase(raw)).consult({**BASIC, "goal": "prefer_protein", "likes": ["beef_cooked"]})
        self.assertEqual(order(c)[0], "dish_rice_chicken")


class EnergyLevel(unittest.TestCase):
    def test_band_boundaries(self):
        eng = engine_for(base_raw())
        rule = eng.kb.rule_by_id["R15"]
        for ratio, label in ((0.0, "low"), (0.899, "low"), (0.9, "adequate"), (1.1, "adequate"), (1.101, "high"),
                             (None, None)):
            res = InferenceResult(eng.kb, "user_minh")
            for menu in eng.kb.items("menu"):
                res.item_values[menu["id"]]["energy_ratio"] = ratio
            eng._fire_classify(rule, res)
            self.assertEqual(res.item_values["menu_vegan"]["energy_level"], label, ratio)

    def test_enough_energy_comes_before_more_protein(self):
        """Thực đơn nhiều đạm hơn nhưng thừa năng lượng phải đứng sau thực đơn vừa đủ."""
        kb, (enough, excess, short) = scaled_menus(KnowledgeBase(base_raw()), "menu_milk_free", (2, 4, 1.2))
        eng = Engine(kb)
        res = eng.infer("user_minh")
        self.assertEqual([res.item_values[m]["energy_level"] for m in (enough, excess, short)],
                         ["adequate", "high", "low"])
        self.assertGreater(res.nutrients[excess]["nutrient_protein"], res.nutrients[enough]["nutrient_protein"])
        ranking = eng.rank(res, [excess, short, enough])
        self.assertEqual(ranking["order"][0], enough)
        self.assertEqual(ranking["decisions"][0]["rule_id"], "R16")

    def test_energy_level_does_not_change_eligibility(self):
        res = engine_for(base_raw()).infer("user_minh")
        self.assertEqual(res.item_values["menu_milk_free"]["energy_level"], "low")
        self.assertEqual(res.status("menu_milk_free"), ELIGIBLE)


class MacroBalance(unittest.TestCase):
    def test_shares_match_hand_calculation(self):
        eng = engine_for(base_raw())
        res = eng.infer("user_huy")
        info = eng.rank(res, concept="menu")["scores"]["menu_vegetarian"]["R17"]
        n = res.nutrients["menu_vegetarian"]
        p, f, c = 4 * n["nutrient_protein"], 9 * n["nutrient_lipid"], 4 * n["nutrient_carbohydrate"]
        self.assertAlmostEqual(sum(info["shares"].values()), 1, places=2)
        self.assertAlmostEqual(info["shares"]["nutrient_lipid"], f / (p + f + c), places=3)
        self.assertEqual(info["balanced"], 1)                       # chỉ đạm nằm trong khoảng
        self.assertEqual(info["outside"], ["nutrient_lipid", "nutrient_carbohydrate"])

    def test_only_used_for_menus_and_after_group_coverage(self):
        eng = engine_for(base_raw())
        res = eng.infer("user_huy")
        self.assertNotIn("R17", eng.rank(res, concept="dish")["criteria"])
        self.assertEqual(eng.rank(res, concept="menu")["criteria"], ["R16", "R18", "R08", "R14", "R17"])


class AcceptableRange(unittest.TestCase):
    def test_checked_after_energy_and_before_the_goal(self):
        """Siết trần béo của R18 xuống 25%: thực đơn nhiều đạm hơn nhưng quá béo phải tụt xuống."""
        raw = base_raw()
        rule = next(r for r in raw["rules"]["rules"] if r["id"] == "R18")
        rule["exec"]["then"]["ranges"]["nutrient_lipid"] = [0.15, 0.25]
        consultation = Advisor(KnowledgeBase(raw)).consult({**BASIC, "activity": "moderate", "goal": "prefer_protein"})
        ranking = consultation.engine.rank(consultation.result, concept="menu")
        facts = []
        for menu in ranking["order"]:
            n = consultation.result.nutrients[menu]
            p, f, c = 4 * n["nutrient_protein"], 9 * n["nutrient_lipid"], 4 * n["nutrient_carbohydrate"]
            adequate = consultation.result.item_values[menu]["energy_level"] == "adequate"
            facts.append((not adequate, f / (p + f + c) > 0.25, -n["nutrient_protein"]))
        self.assertEqual([x[:2] for x in facts], sorted(x[:2] for x in facts))
        self.assertTrue(any(a[0] == b[0] and a[2] > b[2] for a, b in zip(facts, facts[1:])), facts)

    def test_acceptable_range_contains_the_recommended_one(self):
        rules = {r["id"]: r["exec"]["then"]["ranges"] for r in load_raw()["rules"]["rules"] if r["id"] in ("R17", "R18")}
        for nutrient, (low, high) in rules["R17"].items():
            wide_low, wide_high = rules["R18"][nutrient]
            self.assertTrue(wide_low <= low < high <= wide_high, nutrient)


class KnowledgeChecks(unittest.TestCase):
    def test_three_main_meals_can_add_up_to_a_day(self):
        slots = KnowledgeBase(load_raw()).items("meal_slot")
        self.assertEqual({s["meal_type"] for s in slots}, {"breakfast", "lunch", "dinner"})
        self.assertLessEqual(sum(s["energy_share_min"] for s in slots), 1)
        self.assertGreaterEqual(sum(s["energy_share_max"] for s in slots), 1)

    def test_existing_meals_only_use_suitable_dishes(self):
        kb = KnowledgeBase(load_raw())
        for meal in kb.items("meal"):
            for e in kb.objects("contains_dish", meal["id"]):
                self.assertIsNotNone(kb.edge("suitable_for", e["object_id"], f"slot_{meal['meal_type']}"),
                                     f"{meal['id']} dùng {e['object_id']}")

    def test_allergy_outside_catalog_blocks_with_its_own_reason(self):
        c = consult(other_allergies="kiwi")
        self.assertEqual(c.result.status("dish_rice_chicken"), REVIEW)
        self.assertEqual(c.result.details("dish_rice_chicken"), ["allergy_outside_catalog"])

    def test_declared_new_allergen_is_rejected(self):
        c = consult(allergies=["wheat"])
        self.assertIn("allergen_match", c.result.reasons("food_whole_wheat_bread"))

    def test_bad_parameters_are_reported(self):
        def broken(rule_id, change):
            raw = copy.deepcopy(load_raw())
            change(next(r for r in raw["rules"]["rules"] if r["id"] == rule_id)["exec"]["then"])
            return [i.code for i in errors_only(validate(raw))]

        for rule_id, change in (
            ("R07", lambda t: t["tolerance"].update(dish=1.5)), ("R07", lambda t: t["tolerance"].update(mon=0.1)),
            ("R15", lambda t: t["bands"][0].pop("below")), ("R16", lambda t: t.update(preferred="enough")),
            ("R17", lambda t: t["factors"].pop("nutrient_lipid")),
            ("R17", lambda t: t["ranges"].update(nutrient_protein=[0.2, 0.1])),
            ("R18", lambda t: t.update(meaning="tot")),
        ):
            with self.subTest(rule_id):
                self.assertIn("rule_invalid", broken(rule_id, change))


if __name__ == "__main__":
    unittest.main()
