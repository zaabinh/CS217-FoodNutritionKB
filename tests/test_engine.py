"""Kiểm thử bộ máy suy diễn trên fixture (tests/fixture_kb.py): luật chính và các trường hợp biên.

Trọng tâm an toàn: thực phẩm chứa tác nhân dị ứng của người dùng, cùng mọi
món/bữa/thực đơn chứa nó, LUÔN bị loại, bất kể sở thích hay mục tiêu.
"""
import unittest

from case_runner import add_edge, base_raw, engine_for, find_edge, set_user_goal, user

from engine import ELIGIBLE, KBValidationError, REJECTED, REVIEW, Engine
from kb_loader import KnowledgeBase

CANDIDATES = ("food", "dish", "meal", "menu")


class AllergyAlwaysExcluded(unittest.TestCase):
    def _assert_allergens_excluded(self, eng, uid):
        res = eng.infer(uid)
        kb = eng.kb
        allergens = [e["object_id"] for e in kb.objects("allergic_to", uid)]
        foods = {e["subject_id"] for a in allergens for e in kb.subjects("contains_allergen", a)}
        for concept in CANDIDATES:
            for item in kb.items(concept):
                if foods & set(eng.foods_of(item["id"])):
                    self.assertEqual(res.status(item["id"]), REJECTED, f"{uid}: {item['id']} chứa dị nguyên")
                    self.assertIn("R01", {o["rule_id"] for o in res.origins(item["id"])})
                    self.assertNotIn(item["id"], eng.rank(res, concept=concept)["order"])
        return foods

    def test_every_declared_allergy_in_kb(self):
        eng = engine_for(base_raw())
        checked = set()
        for u in eng.kb.items("user_profile"):
            checked |= self._assert_allergens_excluded(eng, u["id"])
        self.assertTrue(checked, "fixture phải có ít nhất một dị ứng để kiểm tra")

    def test_each_allergen_even_when_liked_and_goal_favours_it(self):
        kb = engine_for(base_raw()).kb
        for allergen in kb.items("allergen"):
            raw = base_raw()
            add_edge(raw, "allergic_to", "u_ord", allergen["id"])
            set_user_goal(raw, "u_ord", "prefer_protein")
            for e in kb.subjects("contains_allergen", allergen["id"]):
                add_edge(raw, "prefers_food", "u_ord", e["subject_id"], {"preference": "like"})
            with self.subTest(allergen=allergen["id"]):
                foods = self._assert_allergens_excluded(engine_for(raw), "u_ord")
                self.assertTrue(foods, f"không có thực phẩm nào chứa {allergen['id']}")

    def test_unknown_allergy_status_blocks_every_candidate(self):
        eng = engine_for(base_raw())
        res = eng.infer("u_unknown")
        for concept in CANDIDATES:
            for item in eng.kb.items(concept):
                self.assertNotEqual(res.status(item["id"]), ELIGIBLE, item["id"])


class MissingDataAndNegation(unittest.TestCase):
    def test_unknown_allergen_status_matters_only_for_allergic_users(self):
        # 12002 (bánh quy) là mã hỗn hợp: allergen_status=unknown.
        self.assertEqual(engine_for(base_raw()).infer("u_peanut").status("food_12002"), REVIEW)
        raw = base_raw()
        raw["facts"]["edges"].remove(find_edge(raw, "allergic_to", "u_peanut"))
        self.assertEqual(engine_for(raw).infer("u_peanut").status("food_12002"), ELIGIBLE)

    def test_complete_list_and_unknown_are_distinguished(self):
        eng = engine_for(base_raw())
        vegan = eng.infer("u_vegan")         # diet_status=complete, không có cạnh -> false -> loại
        self.assertEqual(vegan.status("food_10001"), REJECTED)
        self.assertIn("diet_mismatch", vegan.reasons("food_10001"))
        self.assertEqual(vegan.status("food_12002"), REVIEW)   # diet_status=unknown -> chưa biết
        self.assertIn("food_diet_unknown", vegan.details("food_12002"))
        veg = eng.infer("u_veg")
        self.assertEqual(veg.status("food_10001"), ELIGIBLE)
        self.assertEqual(veg.status("food_7017"), REJECTED)
        self.assertEqual(eng.infer("u_ord").status("food_10001"), ELIGIBLE)

    def test_null_is_never_replaced_by_zero(self):
        res = engine_for(base_raw()).infer("u_ord")
        for item in ("food_8059", "fx_shrimp_floss", "fx_m_l4", "fx_menu_floss"):
            self.assertIsNone(res.nutrients[item]["nutrient_calcium"], item)
            self.assertEqual(res.missing[item]["nutrient_calcium"], ["nc_8059_ca"])
        self.assertIsNotNone(res.nutrients["fx_menu_floss"]["nutrient_protein"])

    def test_missing_goal_nutrient_requires_review(self):
        raw = base_raw()
        set_user_goal(raw, "u_ord", "prefer_calcium")
        res = engine_for(raw).infer("u_ord")
        self.assertEqual(res.status("fx_shrimp_floss"), REVIEW)
        self.assertIn("goal_nutrient_unknown", res.details("fx_shrimp_floss"))
        self.assertEqual(res.status("fx_rice"), ELIGIBLE)

    def test_unknown_recipe_requires_review(self):
        raw = base_raw()
        next(d for d in raw["facts"]["entities"]["dish"] if d["id"] == "fx_banana")["recipe_status"] = "unknown"
        res = engine_for(raw).infer("u_ord")
        self.assertEqual(res.status("fx_banana"), REVIEW)
        self.assertEqual(res.status("fx_menu_ord"), REVIEW)

    def test_rejected_wins_over_requires_review(self):
        raw = base_raw()
        user(raw, "u_vegan")["allergy_status"] = "unknown"
        res = engine_for(raw).infer("u_vegan")
        self.assertEqual(res.status("food_10001"), REJECTED)
        self.assertEqual(res.status("food_5007"), REVIEW)
        self.assertEqual(res.status("fx_milk"), REJECTED)


class ConflictsAndRanking(unittest.TestCase):
    def test_avoid_beats_like_and_conflict_is_recorded(self):
        res = engine_for(base_raw()).infer("u_avoid")
        self.assertEqual(res.status("food_7017"), REJECTED)
        self.assertIn("explicit_avoid", res.reasons("food_7017"))
        self.assertTrue(any(n["item"] == "food_7017" and "avoid_overrides_like" in n["note"] for n in res.notes))

    def test_ranking_only_same_concept(self):
        eng = engine_for(base_raw())
        res = eng.infer("u_ord")
        with self.assertRaises(ValueError):
            eng.rank(res, ["fx_rice", "fx_menu_ord"])

    def test_ranking_empty_candidates(self):
        # CSTT BLOCKED chưa có Menu: xếp hạng rỗng, không lỗi; thiếu cả concept thì vẫn báo lỗi.
        eng = engine_for(base_raw())
        res = eng.infer("u_ord")
        ranking = eng.rank(res, [], concept="menu")
        self.assertEqual((ranking["concept"], ranking["order"], ranking["excluded"]), ("menu", [], []))
        with self.assertRaises(ValueError):
            eng.rank(res, [])

    def test_ranking_keeps_excluded_out_with_reasons(self):
        eng = engine_for(base_raw())
        ranking = eng.rank(eng.infer("u_milk"), concept="menu")
        excluded = {e["id"]: e for e in ranking["excluded"]}
        self.assertEqual(set(excluded), {"fx_menu_ord", "fx_menu_mixed", "fx_menu_vegan", "fx_menu_floss"})
        self.assertEqual(excluded["fx_menu_ord"]["reasons"], ["allergen_match"])
        self.assertEqual(ranking["order"], ["fx_menu_plain"])

    def test_ties_broken_by_id(self):
        eng = engine_for(base_raw())
        ranking = eng.rank(eng.infer("u_ord"), ["fx_salad", "fx_egg", "fx_banana"])
        self.assertTrue([d for d in ranking["decisions"] if d.get("tie")])
        self.assertEqual(ranking["order"], sorted(ranking["order"]))

    def test_food_level_ranking_uses_per_100g(self):
        eng = engine_for(base_raw())
        ranking = eng.rank(eng.infer("u_peanut"), ["food_1004", "food_8051", "food_3025"])
        self.assertEqual(ranking["order"], ["food_8051", "food_3025", "food_1004"])
        self.assertEqual(ranking["basis"], "per_100g")


class EnergyAndWeightGoal(unittest.TestCase):
    """R11–R15: năng lượng, giảm cân an toàn, cân bằng nhóm."""

    def _values(self, uid="u_ord", **profile):
        raw = base_raw()
        user(raw, uid)["profile"].update(profile)
        return engine_for(raw).infer(uid).user_values

    def test_energy_table_boundaries(self):
        self.assertEqual(self._values(age=20, activity="low")["energy_requirement"]["value"], 2600)
        self.assertEqual(self._values(age=21, activity="low")["energy_requirement"]["value"], 2400)
        self.assertEqual(self._values(age=90, activity="high")["energy_requirement"]["value"], 2400)
        self.assertEqual(self._values(age=90, sex="female", activity="low")["energy_requirement"]["value"], 1600)

    def test_every_adult_age_sex_activity_has_a_value(self):
        rule = next(r for r in base_raw()["rules"]["rules"] if r["id"] == "R11")
        rows = rule["exec"]["then"]["dga_table"]["rows"]
        for sex in ("male", "female"):
            for age in range(18, 101):
                hits = [r for r in rows if r[0] == sex and r[1] <= age and (r[2] is None or age <= r[2])]
                self.assertEqual(len(hits), 1, f"{sex} {age} tuổi khớp {len(hits)} hàng")

    def test_unspecified_sex_gives_null_not_a_guess(self):
        values = self._values(sex="unspecified")
        self.assertIsNone(values["energy_requirement"]["value"])
        self.assertIsNone(values["energy_target"]["value"])

    def test_legacy_weight_loss_target_never_below_floor(self):
        raw = base_raw()
        user(raw, "u_lose")["profile"].update(age=100, height_cm=150, weight_kg=40)
        values = Engine(KnowledgeBase(raw), mode="legacy_demo").infer("u_lose").user_values
        self.assertLess(values["energy_requirement"]["value"] - 500, 1200)
        self.assertEqual(values["energy_target"]["value"], 1200)

    def test_weight_loss_blocked_without_bmi_or_with_unspecified_sex(self):
        eng = engine_for(base_raw())
        res = eng.infer("u_lose_nobmi")
        for concept in CANDIDATES:
            for item in eng.kb.items(concept):
                self.assertNotEqual(res.status(item["id"]), ELIGIBLE, item["id"])
        self.assertIn("bmi_unknown", res.details("fx_menu_ord"))
        raw = base_raw()
        user(raw, "u_lose")["profile"]["sex"] = "unspecified"
        self.assertIn("sex_unspecified", engine_for(raw).infer("u_lose").details("fx_menu_ord"))

    def test_other_goals_do_not_need_weight(self):
        raw = base_raw()
        for field in ("weight_kg", "height_cm"):
            del user(raw, "u_ord")["profile"][field]
        self.assertEqual(engine_for(raw).infer("u_ord").status("fx_menu_plain"), ELIGIBLE)

    def test_allergy_still_wins_over_weight_loss_goal(self):
        raw = base_raw()
        add_edge(raw, "allergic_to", "u_lose", "allergen_milk")
        targets = {"u_lose": {"weight_goal": "lose_weight", "kcal": 1800, "source": "fixture", "label": "test"}}
        eng = engine_for(raw, approved_targets=targets)
        res = eng.infer("u_lose")
        self.assertEqual(res.status("fx_menu_ord"), REJECTED)
        self.assertNotIn("fx_menu_ord", eng.rank(res, concept="menu")["order"])

    def test_dairy_not_required_for_milk_allergy(self):
        eng = engine_for(base_raw())
        ranking = eng.rank(eng.infer("u_milk"), concept="menu")
        self.assertTrue(ranking["scores"])
        for scores in ranking["scores"].values():
            self.assertEqual(scores["R15"]["required"], 5)
            self.assertEqual(scores["R15"]["excluded"][0]["group"], "group_dairy")

    def test_group_coverage_only_for_menus(self):
        eng = engine_for(base_raw())
        self.assertNotIn("R15", eng.rank(eng.infer("u_ord"), concept="dish")["criteria"])


class Extensibility(unittest.TestCase):
    """Thêm luật bằng JSON, không sửa engine."""

    NEW_RULE = {
        "id": "R99", "name": "Thử nghiệm: loại thực phẩm nhóm chất béo", "phase": "hard_constraints",
        "priority": 100, "kind": "hard", "concept_ids": ["food", "food_group"],
        "relation_names": ["belongs_to_group"], "source_ids": ["source_design"],
        "exec": {"when": [{"rel": "belongs_to_group", "args": ["?f", "group_fats_oils"]}],
                 "then": {"action": "set_status", "target": "?f", "value": "rejected", "reason": "test_group"}},
    }

    def test_new_rule_from_json_only(self):
        raw = base_raw()
        raw["rules"]["rules"].append(self.NEW_RULE)
        res = engine_for(raw).infer("u_ord")
        self.assertEqual(res.status("food_6002"), REJECTED)
        self.assertEqual(res.status("fx_pork"), REJECTED)   # lan truyền qua R02
        self.assertEqual(res.path("fx_pork"), ["food_6002", "fx_pork"])
        self.assertEqual(res.status("fx_banana"), ELIGIBLE)

    def test_rule_using_derived_status_reaches_fixed_point(self):
        raw = base_raw()
        raw["rules"]["rules"].append({
            "id": "R98", "name": "Thử nghiệm: xem xét food cùng nhóm với food bị loại", "phase": "hard_constraints",
            "priority": 200, "kind": "hard", "concept_ids": ["food"], "relation_names": ["belongs_to_group"],
            "source_ids": ["source_design"],
            "exec": {"when": [{"each": "food", "var": "?x"}, {"status": "?x", "value": "rejected"},
                              {"rel": "belongs_to_group", "args": ["?x", "?g"]},
                              {"rel": "belongs_to_group", "args": ["?f", "?g"]}],
                     "then": {"action": "set_status_unless_rejected", "target": "?f",
                              "value": "requires_review", "reason": "test_same_group"}}})
        res = engine_for(raw).infer("u_peanut")    # R01 loại lạc (group_protein) ở vòng 1
        self.assertEqual(res.status("food_7017"), REVIEW)
        self.assertEqual(res.status("food_3017"), REJECTED)
        self.assertEqual(res.status("food_1004"), ELIGIBLE)

    def test_invalid_rule_blocks_inference(self):
        raw = base_raw()
        bad = dict(self.NEW_RULE, exec={"when": [{"rel": "khong_co", "args": ["?f", "?g"]}],
                                         "then": {"action": "set_status", "target": "?f", "value": "rejected",
                                                  "reason": "x"}})
        raw["rules"]["rules"].append(bad)
        with self.assertRaises(KBValidationError):
            Engine(KnowledgeBase(raw))


if __name__ == "__main__":
    unittest.main()
