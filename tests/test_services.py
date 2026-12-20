"""Kiểm thử lớp dịch vụ: hồ sơ nhập lúc chạy, gợi ý và giải thích.

Trọng tâm: không sửa CSTT gốc; hồ sơ nhập cho cùng kết quả với hồ sơ ghi sẵn trong
KB; không bao giờ gợi ý món vi phạm khai báo của người dùng.
"""
import copy
import json
import random
import subprocess
import sys
import unittest

from case_runner import ROOT

from engine import ELIGIBLE, Engine
from kb_loader import KnowledgeBase, load_raw
from services.advisor import LEVELS, Advisor
from services.profile import RUNTIME_USER, ProfileError

ADVISOR = Advisor()
BASIC = {"age": 25, "sex": "male", "activity": "moderate", "diet": "ordinary", "allergies": [], "avoid": []}


def profile(**changes):
    return {k: v for k, v in {**BASIC, **changes}.items() if v is not ...}


def as_input(kb, user):
    """Viết lại một hồ sơ mẫu trong KB thành dạng người dùng nhập."""
    uid = user["id"]
    prefs = kb.objects("prefers_food", uid)
    return {
        "name": user["name"], **user["context"], "goal": user["nutrition_goal"],
        "diet": kb.objects("follows_diet", uid)[0]["object_id"],
        "allergies": [e["object_id"] for e in kb.objects("allergic_to", uid)]
        if user["allergy_status"] == "complete" else None,
        "avoid": [e["object_id"] for e in kb.objects("avoids_food", uid)] if user["avoid_status"] == "complete" else None,
        "likes": [e["object_id"] for e in prefs if e["attributes"]["preference"] == "like"],
        "dislikes": [e["object_id"] for e in prefs if e["attributes"]["preference"] == "dislike"],
    }


class RuntimeProfile(unittest.TestCase):
    def test_same_conclusions_as_profiles_stored_in_kb(self):
        # chỉ dùng CSTT soạn tay: ở đó mỗi tên chung có đúng một thực phẩm, nên "tránh tôm" không mở rộng thêm gì
        advisor = Advisor(KnowledgeBase(load_raw(with_dataset=False)))
        kb = advisor.kb
        stored = Engine(kb)
        for user in kb.items("user_profile"):
            expected = stored.infer(user["id"])
            got = advisor.consult(as_input(kb, user))
            with self.subTest(user["id"]):
                for level in LEVELS:
                    for item in kb.items(level):
                        self.assertEqual(got.result.status(item["id"]), expected.status(item["id"]), item["id"])
                    self.assertEqual([x["id"] for x in got.recommend(level, top=None)["items"]],
                                     stored.rank(expected, concept=level)["order"])
                self.assertEqual({k: v["value"] for k, v in got.result.user_values.items()},
                                 {k: v["value"] for k, v in expected.user_values.items()})

    def test_choosing_a_food_covers_every_form_of_it(self):
        """Tránh "Tôm" thì không còn món nào có tôm tươi, tôm chín, tôm khô hay mắm tôm; chọn dạng nào cũng cho cùng kết quả."""
        kb = ADVISOR.kb
        shrimp = [f["id"] for f in kb.items("food") if f["common_name"] == "Tôm"]
        products = [f["id"] for f in kb.items("food") if f.get("made_from") == "Tôm"]           # mắm tôm
        self.assertGreater(len(shrimp), 3)
        with_shrimp = {e["subject_id"] for f in shrimp + products for e in kb.subjects("uses_ingredient", f)}
        results = [ADVISOR.consult(profile(avoid=[f])).result for f in (shrimp[0], shrimp[-1])]
        for dish in kb.items("dish"):
            allowed = {r.status(dish["id"]) == ELIGIBLE for r in results}
            self.assertEqual(allowed, {dish["id"] not in with_shrimp}, dish["name"])

    def test_each_common_name_is_offered_once(self):
        names = [x["name"] for x in ADVISOR.options()["foods"]]
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual(set(names), {f["common_name"] for f in ADVISOR.kb.items("food")})

    def test_liking_and_disliking_two_forms_of_one_food_is_a_conflict(self):
        with self.assertRaises(ProfileError) as caught:
            ADVISOR.consult(profile(likes=["shrimp_cooked"], dislikes=["vn_8051"]))
        self.assertIn("Tôm", str(caught.exception))

    def test_base_kb_is_never_modified(self):
        files = {p: p.read_bytes() for p in (ROOT / "kb").glob("*.json")}
        before = copy.deepcopy(ADVISOR.kb.raw)
        for goal in ("none", "lose_weight", "prefer_fiber"):
            ADVISOR.consult(profile(goal=goal, allergies=["milk"], likes=["banana_raw"])).recommend("menu")
        self.assertEqual(ADVISOR.kb.raw, before)
        self.assertNotIn(RUNTIME_USER, ADVISOR.kb.entities)
        self.assertEqual({p: p.read_bytes() for p in files}, files)

    def test_consultations_do_not_affect_each_other(self):
        first = ADVISOR.consult(profile(allergies=["milk"]))
        second = ADVISOR.consult(profile())
        self.assertNotEqual(first.result.status("dish_oat_milk"), ELIGIBLE)
        self.assertEqual(second.result.status("dish_oat_milk"), ELIGIBLE)
        self.assertNotIn("dish_oat_milk", [x["id"] for x in first.recommend(top=None)["items"]])

    def test_undeclared_or_unsupported_allergy_gives_no_recommendation(self):
        for changes in ({"allergies": None}, {"allergies": ...}, {"other_allergies": "kiwi"},
                        {"allergies": ["milk"], "other_allergies": ["kiwi"]}, {"avoid": None}):
            with self.subTest(changes):
                c = ADVISOR.consult(profile(**changes))
                self.assertTrue(c.summary()["warnings"])
                for level in LEVELS:
                    result = c.recommend(level)
                    self.assertEqual(result["items"], [])
                    self.assertIn("Nguyên nhân chính", result["message"])


class InputErrors(unittest.TestCase):
    def assertField(self, name, **changes):
        with self.assertRaises(ProfileError) as ctx:
            ADVISOR.consult(profile(**changes))
        self.assertIn(name, [e["field"] for e in ctx.exception.errors])

    def test_each_wrong_field_is_reported(self):
        for name, changes in (
            ("age", {"age": 15}), ("age", {"age": "25"}), ("age", {"age": True}), ("age", {"age": ...}),
            ("age", {"age": 25.5}), ("sex", {"sex": "nam"}), ("activity", {"activity": None}),
            ("diet", {"diet": "keto"}), ("diet", {"diet": ...}), ("goal", {"goal": "bulk"}),
            ("height_cm", {"height_cm": 1.7}), ("weight_kg", {"weight_kg": -5}), ("weight_kg", {"weight_kg": float("nan")}),
            ("allergies", {"allergies": ["kiwi"]}), ("allergies", {"allergies": "milk"}), ("avoid", {"avoid": ["ghost"]}),
            ("dislikes", {"likes": ["banana_raw"], "dislikes": ["banana_raw"]}), ("alergies", {"alergies": []}),
        ):
            with self.subTest(changes):
                self.assertField(name, **changes)

    def test_all_errors_are_reported_together(self):
        with self.assertRaises(ProfileError) as ctx:
            ADVISOR.consult({"age": 5, "sex": "x", "diet": "y"})
        self.assertEqual({e["field"] for e in ctx.exception.errors}, {"age", "sex", "diet", "activity"})

    def test_avoid_beats_like_with_a_warning(self):
        c = ADVISOR.consult(profile(avoid=["chicken_roasted"], likes=["chicken_roasted"]))
        self.assertTrue(any("ưu tiên tránh" in w for w in c.summary()["warnings"]))
        self.assertNotIn("dish_rice_chicken", [x["id"] for x in c.recommend(top=None)["items"]])


class SafetyOnRandomProfiles(unittest.TestCase):
    """Đối chiếu trực tiếp với dữ liệu thô, không dùng lại kết luận của engine."""

    def test_no_recommendation_violates_the_profile(self):
        rng = random.Random(217)
        raw, options = load_raw(), ADVISOR.options()
        edges = raw["facts"]["edges"]
        contains, allowed, children = {}, set(), {}
        for e in edges:
            if e["relation"] == "contains_allergen":
                contains.setdefault(e["subject_id"], set()).add(e["object_id"])
            elif e["relation"] == "compatible_with_diet":
                allowed.add((e["subject_id"], e["object_id"]))
            elif e["relation"] in ("uses_ingredient", "contains_dish", "contains_meal"):
                children.setdefault(e["subject_id"], []).append(e["object_id"])

        def foods(item):
            return {item} if item.startswith("food_") else set().union(*(foods(c) for c in children[item]))

        all_foods = [f["id"] for f in options["foods"]]
        recommended = 0
        for _ in range(150):
            data = {"age": rng.randint(18, 90), "sex": rng.choice(options["sex"])["id"],
                    "activity": rng.choice(options["activity"])["id"], "goal": rng.choice(options["goal"])["id"],
                    "diet": rng.choice(options["diet"])["id"], "weight_kg": rng.randint(40, 110),
                    "height_cm": rng.randint(145, 190),
                    "allergies": rng.sample([a["id"] for a in options["allergies"]], rng.randint(0, 2)),
                    "avoid": rng.sample(all_foods, rng.randint(0, 3)), "likes": rng.sample(all_foods, 2)}
            c = ADVISOR.consult(data)
            for level in LEVELS:
                for item in c.recommend(level, top=None)["items"]:
                    recommended += 1
                    used = foods(item["id"])
                    self.assertFalse(used & set(data["avoid"]), (data, item["id"]))
                    for f in used:
                        self.assertFalse(contains.get(f, set()) & set(data["allergies"]), (data, item["id"], f))
                        self.assertIn((f, data["diet"]), allowed, (data, item["id"]))
        self.assertGreater(recommended, 1000, "phép thử phải có đủ gợi ý để kiểm tra")


class Output(unittest.TestCase):
    def test_everything_is_json(self):
        c = ADVISOR.consult(profile(allergies=["milk"], goal="prefer_fiber"))
        for data in (ADVISOR.options(), c.summary(), c.explain("menu_ordinary"), *(c.recommend(x) for x in LEVELS)):
            self.assertEqual(json.loads(json.dumps(data, ensure_ascii=False, allow_nan=False)), data)

    def test_reasons_name_the_cause(self):
        c = ADVISOR.consult(profile(diet="vegan", allergies=["peanut"]))
        self.assertIn("Đậu phộng", c.explain("dish_peanut_banana")["reasons"][0]["text"])
        self.assertIn("Thuần chay", c.explain("dish_rice_chicken")["reasons"][0]["text"])
        trace = c.explain("menu_vegan")["trace"][0]
        self.assertEqual([x["id"] for x in trace["path"]],
                         ["food_peanut_roasted", "dish_peanut_banana", "meal_vegan_breakfast", "menu_vegan"])

    def test_profile_level_cause_does_not_blame_a_food(self):
        reasons = ADVISOR.consult(profile(allergies=None)).explain("dish_fruit_plate")["reasons"]
        self.assertEqual([r["foods"] for r in reasons], [[]])

    def test_unknown_nutrient_stays_null_and_names_the_food(self):
        fiber = ADVISOR.consult(profile()).explain("dish_shrimp_rice")["nutrients"]["fiber"]
        self.assertIsNone(fiber["value"])
        self.assertEqual(fiber["missing_from"], ["Tôm chín"])

    def test_unknown_item(self):
        with self.assertRaises(KeyError):
            ADVISOR.consult(profile()).explain("user_minh")

    def test_command_line_on_every_example(self):
        for path in sorted((ROOT / "examples" / "profiles").glob("*.json")):
            proc = subprocess.run([sys.executable, str(ROOT / "src" / "consult.py"), str(path), "--json"],
                                  capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("recommendation", json.loads(proc.stdout))


if __name__ == "__main__":
    unittest.main()
