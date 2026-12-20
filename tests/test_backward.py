"""Kiểm thử suy diễn lùi: khớp với suy diễn tiến, chỉ hỏi câu cần hỏi, và phần hỏi lại trên dòng lệnh."""
import copy
import io
import json
import random
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from case_runner import ROOT

sys.path.insert(0, str(ROOT / "evaluation"))

import consult  # noqa: E402
from backward import OPEN, PROVED, REFUTED, Prover  # noqa: E402
from engine import ELIGIBLE, REJECTED  # noqa: E402
from judge import Judge  # noqa: E402
from kb_loader import KnowledgeBase  # noqa: E402
from profiles import random_profiles  # noqa: E402
from services.advisor import Advisor  # noqa: E402
from services.brief import dish_brief  # noqa: E402
from services.questions import read_answer  # noqa: E402
from validate_kb import errors_only, validate  # noqa: E402

ADVISOR = Advisor()
KB, OPTIONS = ADVISOR.kb, ADVISOR.options()
DISHES = [d["id"] for d in KB.items("dish")]
BASIC = {"age": 25, "sex": "male", "activity": "moderate", "diet": "ordinary", "allergies": [], "avoid": []}
BODY = {"weight_kg": 60.0, "height_cm": 165}
SOUP = "dish_canh_tom_chua_cay"                 # có gia vị lẩu Thái, tôm, nước mắm


def fields(consultation, dish=None):
    return [q["field"] for q in consultation.questions(dish)]


def hide(rnd, profile):
    """Xóa ngẫu nhiên vài điều trong hồ sơ, như người dùng chưa trả lời."""
    hidden = {k: v for k, v in profile.items() if k not in ("allergies", "avoid", "weight_kg", "height_cm") or rnd.random() > .4}
    return {**hidden, **({"sex": "unspecified"} if rnd.random() < .15 else {})}


class AgreesWithForwardReasoning(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rnd = random.Random(7)
        cls.cases = [(hide(rnd, p), {**BODY, **p}) for p in random_profiles(Judge().choices, 30).values()]

    def test_proved_means_eligible(self):
        for hidden, full in self.cases:
            for profile in (hidden, full):
                c = ADVISOR.consult(profile)
                for dish in DISHES:
                    self.assertEqual(c.prover.prove(dish).status == PROVED, c.result.status(dish) == ELIGIBLE, (profile, dish))

    def test_settled_dishes_do_not_depend_on_the_answers(self):
        """Món đã chứng minh được hay bị bác bỏ thì trả lời thêm cũng không đổi, nên không hỏi là đúng."""
        asked = settled = 0
        for hidden, full in self.cases:
            before, after = ADVISOR.consult(hidden), ADVISOR.consult(full)
            asked += bool(before.questions())
            for dish in DISHES:
                status = before.prover.prove(dish).status
                if status != OPEN:
                    settled += 1
                    self.assertEqual(status == PROVED, after.result.status(dish) == ELIGIBLE, (hidden, dish))
        self.assertGreater(asked, 10)
        self.assertGreater(settled, 1000)

    def test_answering_every_question_settles_everything(self):
        for hidden, full in self.cases:
            profile, c = dict(hidden), ADVISOR.consult(hidden)
            for _ in range(6):
                if not c.questions():
                    break
                profile[fields(c)[0]] = full[fields(c)[0]]
                c = ADVISOR.consult(profile)
            self.assertFalse(any(c.prover.prove(d).status == OPEN for d in DISHES), hidden)


class AsksOnlyWhatMatters(unittest.TestCase):
    def ask(self, **changes):
        return fields(ADVISOR.consult({**BASIC, **changes}))

    def test_complete_profile(self):
        self.assertEqual(self.ask(), [])                                        # thiếu số đo nhưng không luật nào cần

    def test_only_weight_goals_need_the_body(self):
        self.assertEqual(self.ask(goal="lose_weight"), ["height_cm", "weight_kg"])
        self.assertEqual(self.ask(goal="lose_weight", weight_kg=70), ["height_cm"])
        self.assertEqual(self.ask(goal="gain_weight", sex="unspecified", **BODY), ["sex"])
        self.assertEqual(self.ask(goal="prefer_fiber", sex="unspecified"), [])

    def test_stops_as_soon_as_the_answer_is_no(self):
        """BMI 19 thì không giảm cân được, hỏi dị ứng nữa cũng vô ích."""
        unknown = {"goal": "lose_weight", "allergies": None, "avoid": None, "weight_kg": 55}
        self.assertEqual(self.ask(**unknown), ["height_cm", "allergies", "avoid"])
        c = ADVISOR.consult({**BASIC, **unknown, "height_cm": 170})
        self.assertEqual(c.questions(), [])
        plan = c.plan()
        self.assertEqual((plan["questions"], plan["diagnosis"]["common_cause"]), ([], "R12"))
        self.assertIn("BMI chưa tới mức thừa cân", plan["message"])

    def test_unknown_allergen_cannot_be_asked_away(self):
        self.assertEqual(self.ask(other_allergies="kiwi"), [])

    def test_dish_refuted_by_diet_needs_no_question(self):
        c = ADVISOR.consult({**BASIC, "diet": "vegan", "allergies": None})
        self.assertEqual((c.prover.prove(SOUP).status, fields(c, SOUP)), (REFUTED, []))
        self.assertEqual(fields(c), ["allergies"])
        self.assertLess(c.questions()[0]["items"], 100)                         # chỉ các món thuần chay đang chờ

    def test_reason_names_the_waiting_rules(self):
        question, = ADVISOR.consult({**BASIC, "allergies": None}).questions()
        self.assertEqual([r["rule_id"] for r in question["rules"]], ["R01", "R05"])
        self.assertEqual(question["items"], len(DISHES))

    def test_new_rule_is_followed_without_new_code(self):
        raw = copy.deepcopy(KB.raw)
        raw["rules"]["rules"].append({**next(r for r in raw["rules"]["rules"] if r["id"] == "R12"), "id": "R99", "exec": {
            "when": [{"attr": "?u.context.sex", "op": "eq", "value": "unspecified"}, {"each": "food", "var": "?f"}],
            "then": {"action": "set_status_unless_rejected", "target": "?f", "value": "requires_review", "reason": "weight_loss_not_supported"}}})
        question, = Advisor(KnowledgeBase(raw)).consult({**BASIC, "sex": "unspecified"}).questions()
        self.assertEqual((question["field"], [r["rule_id"] for r in question["rules"]]), ("sex", ["R99"]))


class Conditions(unittest.TestCase):
    """Người chưa khai dị ứng vẫn biết được món có chất gì."""

    def test_open_dish_lists_what_it_contains(self):
        c = ADVISOR.consult({**BASIC, "allergies": None})
        condition = c.condition(SOUP)
        self.assertEqual(set(condition["contains"]), {"Sữa", "Đậu nành", "Đậu phộng", "Hải sản giáp xác", "Cá"})
        self.assertEqual({KB.name(f) for f in condition["foods"]}, {"Gia vị lẩu Thái", "Tôm biển", "Nước mắm"})
        self.assertIn("dị ứng một trong các chất đó thì không ăn được", " ".join(f.text for f in dish_brief(c, SOUP).facts))

    def test_condition_is_exactly_what_decides(self):
        """Dị ứng chất có trong điều kiện thì món bị loại; dị ứng mọi chất còn lại thì món vẫn ăn được."""
        unknown = ADVISOR.consult({**BASIC, "allergies": None})
        ids = {x["name"]: x["id"] for x in KB.items("allergen")}
        for dish in (SOUP, "dish_rice_plain", "dish_oat_milk"):
            condition = unknown.condition(dish)
            self.assertEqual(condition["unclear"], [])
            for name in condition["contains"]:
                self.assertEqual(ADVISOR.consult({**BASIC, "allergies": [ids[name]]}).result.status(dish), REJECTED, (dish, name))
            rest = [i for name, i in ids.items() if name not in condition["contains"]]
            self.assertEqual(ADVISOR.consult({**BASIC, "allergies": rest}).result.status(dish), ELIGIBLE, dish)

    def test_nothing_to_say_once_declared_or_refuted(self):
        self.assertIsNone(ADVISOR.consult(BASIC).condition(SOUP))
        self.assertIsNone(ADVISOR.consult({**BASIC, "allergies": None, "diet": "vegan"}).condition(SOUP))


class AvoidingAnIngredient(unittest.TestCase):
    """Tránh thịt heo thì tránh cả hạt nêm nấu từ xương heo, dù cái tên không nói ra."""

    def test_products_are_avoided_too(self):
        c = ADVISOR.consult({**BASIC, "avoid": ["vn_15043"]})
        dish = next(d for d in DISHES if [r["foods"] for r in c.reasons(d)] == [["Hạt nêm làm từ thịt heo"]])
        self.assertEqual(c.result.status(dish), REJECTED)
        self.assertEqual(ADVISOR.consult(BASIC).result.status(dish), ELIGIBLE)
        self.assertEqual(c.without_avoiding("food_vn_15043").result.status(dish), ELIGIBLE)
        self.assertIn("không dùng thịt heo, thứ bạn muốn tránh", " ".join(f.text for f in dish_brief(c, "dish_rice_plain").facts))

    def test_not_the_other_way_round(self):
        c = ADVISOR.consult({**BASIC, "avoid": ["hat_nem"]})
        self.assertNotIn("làm từ", json.dumps([c.reasons(d) for d in DISHES], ensure_ascii=False))
        pork = next(d for d in DISHES if {KB.attr(f, "common_name") for f in c.engine.foods_of(d)} & {"Thịt heo"} and c.result.status(d) == ELIGIBLE)
        self.assertTrue(pork)


class Answers(unittest.TestCase):
    def read(self, field, text):
        return read_answer(OPTIONS, field, text)

    def test_numbers(self):
        for text, value in (("165", 165), ("1,65", 165), ("1m65", 165), ("165 cm", 165), ("162,5", 162.5)):
            self.assertEqual(self.read("height_cm", text), {"height_cm": value}, text)
        self.assertEqual(self.read("weight_kg", "58,5 kg"), {"weight_kg": 58.5})
        for text in ("", "cao", "1m8"):
            self.assertRaises(ValueError, self.read, "height_cm", text)

    def test_lists(self):
        self.assertEqual(self.read("allergies", "Sữa, ca"), {"allergies": ["allergen_milk", "allergen_fish"]})
        self.assertEqual(self.read("allergies", "milk, kiwi"), {"allergies": ["allergen_milk"], "other_allergies": ["kiwi"]})
        self.assertEqual(self.read("avoid", "Không"), {"avoid": []})
        self.assertEqual(self.read("avoid", "thịt heo"), {"avoid": ["food_vn_15043"]})
        self.assertRaises(ValueError, self.read, "avoid", "thịt voi")

    def test_sex_and_not_sure(self):
        self.assertEqual(self.read("sex", "Nữ"), {"sex": "female"})
        self.assertRaises(ValueError, self.read, "sex", "x")
        self.assertIsNone(self.read("allergies", "?"))


class CommandLine(unittest.TestCase):
    LACKING = {**BASIC, "goal": "lose_weight", "weight_kg": 72, "allergies": None, "avoid": None}

    def run_with(self, profile, answers, *options):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "ho_so.json"
            path.write_text(json.dumps(profile), encoding="utf-8")
            shown = io.StringIO()
            with mock.patch("builtins.input", side_effect=[*answers, EOFError]), redirect_stdout(shown):
                code = consult.main([str(path), *options])
        return code, shown.getvalue()

    def test_asks_then_plans(self):
        code, text = self.run_with(self.LACKING, ["1,70", "sữa", ""], "--plan", "--ask")
        self.assertEqual(code, 0)
        self.assertIn("Thực đơn 1", text)

    def test_bad_answers_are_asked_again(self):
        code, text = self.run_with(self.LACKING, ["cao", "20", "170", "", "thịt voi", ""], "--plan", "--ask")
        self.assertEqual((code, text.count("Bạn cao bao nhiêu cm?"), text.count("cần tránh vì lý do khác")), (0, 3, 2))
        self.assertIn("Thực đơn 1", text)

    def test_not_sure_ends_the_questions(self):
        code, text = self.run_with(self.LACKING, ["?"], "--plan", "--ask")
        self.assertEqual(code, 0)
        self.assertNotIn("Thực đơn 1", text)

    def test_one_dish_asks_only_for_that_dish(self):
        vegan = {**BASIC, "diet": "vegan", "allergies": None}
        self.assertNotIn("Bạn có dị ứng", self.run_with(vegan, [], "--explain", SOUP, "--ask")[1])
        self.assertIn("Phù hợp", self.run_with({**BASIC, "allergies": None}, [""], "--explain", SOUP, "--ask")[1])

    def test_without_ask_the_questions_are_listed(self):
        _, text = self.run_with(self.LACKING, [], "--plan")
        self.assertIn("Cần biết thêm", text)
        self.assertEqual(self.run_with(self.LACKING, [], "--plan", "--ask")[0], 1)         # hết dữ liệu nhập giữa chừng


class Knowledge(unittest.TestCase):
    def test_bad_questions_are_reported(self):
        for change in ({"attr": "context.shoe_size"}, {"text": ""}, {"unanswered": {"op": "gần bằng"}}, {"relation": "uses_ingredient"}, {"field": "sex"}):
            raw = copy.deepcopy(KB.raw)
            raw["rules"]["questions"]["items"][0].update(change)
            self.assertIn("question_invalid", {i.code for i in errors_only(validate(raw))}, change)

    def test_every_question_can_be_proved_useful(self):
        """Không có câu hỏi thừa: mỗi câu trong CSTT có ít nhất một hồ sơ cần tới nó."""
        unknown = {**BASIC, "sex": "unspecified", "goal": "lose_weight", "allergies": None, "avoid": None}
        self.assertEqual(fields(ADVISOR.consult(unknown)), [q["field"] for q in KB.raw["rules"]["questions"]["items"]])
        self.assertIsInstance(ADVISOR.consult(unknown).prover, Prover)


if __name__ == "__main__":
    unittest.main()
