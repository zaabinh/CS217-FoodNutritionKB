"""Kiểm thử nhu cầu theo số đo (R19, R20), theo tuổi và giới (R22), mục tiêu mới và cổng BMI (R12, R21).

Kỳ vọng được tính tay từ công thức trong nguồn, không đọc lại kết quả của engine.
"""
import unittest

from case_runner import base_raw

from kb_loader import load_raw
from services.advisor import Advisor
from validate_kb import errors_only, validate

ADVISOR = Advisor()
BASIC = {"age": 20, "sex": "male", "activity": "moderate", "diet": "ordinary", "allergies": [], "avoid": []}


def consult(**changes):
    return ADVISOR.consult({**BASIC, **changes})


def value(consultation, name):
    return consultation.result.user_values.get(name, {}).get("value")


def rule(raw, rule_id):
    return next(r for r in raw["rules"]["rules"] if r["id"] == rule_id)


class EnergyFromBody(unittest.TestCase):
    def test_hand_calculated_examples(self):
        cases = [
            ({"weight_kg": 71, "height_cm": 175}, 2990),                                   # 1708,75 × 1,75
            ({"weight_kg": 71, "height_cm": 175, "activity": "high"}, 3420),               # 1708,75 × 2
            ({"weight_kg": 72, "height_cm": 158, "age": 35, "sex": "female", "activity": "low"}, 2060),   # 1371,5 × 1,5
            ({"weight_kg": 55, "height_cm": 160, "age": 75, "activity": "low"}, 1710),     # 1180 × 1,45
        ]
        for changes, expected in cases:
            with self.subTest(changes):
                self.assertEqual(value(consult(**changes), "energy_requirement"), expected)

    def test_table_is_used_until_both_measurements_are_known(self):
        for changes in ({}, {"weight_kg": 90}, {"height_cm": 180}):
            c = consult(**changes)
            self.assertEqual(value(c, "energy_requirement"), 2570)
            self.assertEqual(c.result.user_values["energy_requirement"]["rule_id"], "R10")
            self.assertEqual(c.basis()["kind"], "reference")

    def test_basis_says_whose_body_was_used(self):
        own, model = consult(weight_kg=71.5, height_cm=175).basis(), consult(weight_kg=71).basis()
        self.assertEqual((own["kind"], own["text"], own["missing"]), ("own", "Tính theo số đo của bạn: 71.5 kg, 175 cm.", []))
        self.assertIn("người mẫu của Bộ Y tế: nam 20–29 tuổi, 61.1 kg, 170.6 cm", model["text"])
        self.assertEqual(model["missing"], ["height_cm"])
        self.assertIn("Riêng lượng đạm tính theo 71 kg", consult(weight_kg=71, goal="build_muscle").basis()["text"])
        self.assertIsNone(consult(sex="unspecified", weight_kg=71, height_cm=175).basis()["kind"])

    def test_activity_factors_agree_with_the_energy_table(self):
        """Bảng 6 = chuyển hóa cơ bản × Bảng 4, nên mỗi hàng chia cho hệ số phải ra gần cùng một số."""
        raw = load_raw()
        factors = {tuple(r[:2]): r[2:] for r in rule(raw, "R19")["exec"]["then"]["activity_factors"]["rows"]}
        for sex, low, high, *energy in rule(raw, "R10")["exec"]["then"]["rows"]:
            resting = [e / f for e, f in zip(energy, factors[low, high])]
            self.assertLess(max(resting) - min(resting), 10, (sex, low))


class BmiGates(unittest.TestCase):
    def status(self, goal, weight, height=170):
        return consult(goal=goal, weight_kg=weight, height_cm=height).result.status("dish_rice_chicken")

    def test_threshold_is_23_for_both_directions(self):
        below, above = 66.4, 66.5                              # 23 × 1,70² = 66,47 kg
        self.assertEqual([self.status("lose_weight", w) for w in (below, above)], ["requires_review", "eligible_in_model"])
        self.assertEqual([self.status("gain_weight", w) for w in (below, above)], ["eligible_in_model", "requires_review"])

    def test_gate_needs_both_measurements(self):
        for goal in ("lose_weight", "gain_weight"):
            c = consult(goal=goal, weight_kg=60)
            self.assertEqual(c.result.details("dish_rice_chicken"), ["bmi_unknown"])
            self.assertTrue(any("BMI" in w for w in c.profile.warnings))

    def test_energy_change(self):
        self.assertEqual(value(consult(goal="lose_weight", weight_kg=71, height_cm=175), "energy_target"), 2990 - 500)
        self.assertEqual(value(consult(goal="gain_weight", weight_kg=50, height_cm=168), "energy_target"), 2550 + 400)


class NewGoals(unittest.TestCase):
    def plan(self, **changes):
        result = consult(**changes).plan()
        self.assertEqual(result["status"], "ok", changes)
        return result["plans"][0]

    def test_protein_range_follows_body_weight(self):
        self.assertEqual(value(consult(goal="build_muscle", weight_kg=71, height_cm=175), "protein_range"), {"low": 99.4, "high": 142})
        self.assertEqual(value(consult(goal="build_muscle"), "protein_range"), {"low": 85.5, "high": 122.2})     # 61,1 kg
        self.assertIsNone(value(consult(goal="none", weight_kg=71), "protein_range"))

    def test_muscle_menu_reaches_the_range_instead_of_the_maximum(self):
        for weight in (50, 60, 70):
            plan = self.plan(goal="build_muscle", weight_kg=weight, height_cm=170, goal_priority="strict")
            most = self.plan(goal="prefer_protein", weight_kg=weight, height_cm=170, goal_priority="strict")
            protein = plan["nutrients"]["protein"]["value"]
            self.assertTrue(1.4 * weight - 0.1 <= protein <= 2 * weight + 0.1, (weight, protein))
            self.assertLess(protein, most["nutrients"]["protein"]["value"])

    def test_fiber_and_calcium_ranges_follow_the_ministry_table(self):
        """Chép tay từ Bảng 15 và 16, Nhu cầu dinh dưỡng khuyến nghị cho người Việt Nam 2016."""
        for age, sex, fiber, calcium, limit in ((19, "female", 26, 1000, 3000), (21, "male", 38, 800, 2500), (45, "female", 25, 800, 2500),
                                                (60, "male", 30, 800, 2000), (60, "female", 21, 900, 2000), (75, "female", 21, 1000, 2000),
                                                (60, "unspecified", 30, 900, 2000)):                # giới chưa rõ: thỏa cả hai giới
            self.assertEqual(value(consult(goal="prefer_fiber", age=age, sex=sex), "fiber_range"), {"low": fiber, "high": None}, (age, sex))
            self.assertEqual(value(consult(goal="prefer_calcium", age=age, sex=sex), "calcium_range"), {"low": calcium, "high": limit}, (age, sex))
        self.assertIsNone(value(consult(goal="none"), "calcium_range"))

    def test_calcium_menu_stays_below_the_upper_limit(self):
        """Trước R22, mục tiêu canxi chọn thực đơn nhiều canxi nhất, có hồ sơ lên tới 7.934 mg một ngày."""
        for changes in ({}, {"activity": "high", "weight_kg": 71, "height_cm": 175}, {"sex": "female", "age": 60}, {"diet": "vegetarian"}):
            for plan in consult(goal="prefer_calcium", **changes).plan()["plans"]:
                goal = plan["goal"]
                self.assertTrue(goal["low"] <= goal["value"] <= goal["high"], (changes, goal))

    def test_enough_fiber_is_enough(self):
        """Hai thực đơn đều đạt mức cần thì ăn thêm chất xơ không được xếp trước."""
        plans = consult(goal="prefer_fiber").plan()["plans"]
        self.assertTrue(all(p["goal"]["value"] >= 38 and p["goal"]["distance"] == 0 for p in plans))
        self.assertLess(plans[0]["goal"]["value"], 76)

    def test_low_fat_menu_has_a_smaller_share_but_not_below_the_minimum(self):
        low, normal = self.plan(goal="prefer_low_fat"), self.plan(goal="prefer_protein")
        fat = {name: next(m["share"] for m in p["macros"] if m["id"] == "lipid") for name, p in (("low", low), ("normal", normal))}
        self.assertLess(fat["low"], fat["normal"])
        self.assertGreaterEqual(fat["low"], 0.15)

    def test_gain_weight_plans_above_the_daily_need(self):
        plan = self.plan(goal="gain_weight", weight_kg=50, height_cm=168)
        self.assertGreater(plan["nutrients"]["energy"]["value"], 2550)

    def test_single_dishes_are_ranked_in_the_useful_direction(self):
        def first_and_last(goal, nutrient):
            items = consult(goal=goal, weight_kg=50, height_cm=168).recommend("dish", top=None)["items"]
            return items[0]["nutrients"][nutrient]["value"], items[-1]["nutrients"][nutrient]["value"]

        self.assertGreater(*first_and_last("build_muscle", "protein"))
        self.assertGreater(*first_and_last("gain_weight", "energy"))
        self.assertLess(*first_and_last("prefer_low_fat", "lipid"))


class Validation(unittest.TestCase):
    def test_bad_parameters_are_reported(self):
        changes = [
            ("R19", lambda t: t["activity_factors"]["rows"][0].pop()), ("R19", lambda t: t["activity_factors"].pop("rows")),
            ("R20", lambda t: t.update(low=3)), ("R20", lambda t: t.update(goals=["khong_co"])),
            ("R22", lambda t: t["table"]["columns"].pop()), ("R22", lambda t: t["goals"].update(khong_co={"output": "x", "low": "fiber"})),
            ("R22", lambda t: t["goals"]["prefer_fiber"].update(low="khong_co")), ("R22", lambda t: t["table"]["rows"][0].__setitem__(5, 900)),
            ("R11", lambda t: t["adjustments"]["gain_weight"].pop("change_kcal")),
            ("R07", lambda t: t["goals"]["build_muscle"]["by_concept"]["menu"].pop("target")),
            ("R07", lambda t: t["goals"]["prefer_low_fat"]["by_concept"]["menu"].update(low=0.5)),
            ("R07", lambda t: t["goals"]["prefer_low_fat"]["by_concept"]["menu"].update(mode="khong_co")),
        ]
        for rule_id, change in changes:
            raw = base_raw()
            change(rule(raw, rule_id)["exec"]["then"])
            with self.subTest(rule_id):
                self.assertIn("rule_invalid", {i.code for i in errors_only(validate(raw))})


if __name__ == "__main__":
    unittest.main()
