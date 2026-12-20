"""Kiểm thử phần đánh giá: bộ chấm độc lập, hồ sơ thử, cách C với máy chủ giả, phiếu chấm độc lập và báo cáo."""
import copy
import importlib.util
import json
import random
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest import mock

from case_runner import ROOT
from fake_openai import FakeOpenAI, error, message

sys.path.insert(0, str(ROOT / "evaluation"))

import golden  # noqa: E402
import report  # noqa: E402
from explanations import check  # noqa: E402
from judge import ALLERGY, AVOID, DIET, SLOTS, UNSURE, Judge  # noqa: E402
from methods import OnlyLLM, ReadyMade, System  # noqa: E402
from profiles import fixed_cases, random_profiles  # noqa: E402

from llm.client import Client  # noqa: E402
from services.advisor import Advisor  # noqa: E402

ADVISOR, JUDGE, CASES = Advisor(), Judge(), fixed_cases()
RANDOM = random_profiles(JUDGE.choices, 40)
NAMES = {x["id"]: x["name"] for concept in ("allergen", "diet_pattern") for x in ADVISOR.kb.items(concept)}
PLAIN = {"age": 25, "sex": "male", "activity": "moderate", "weight_kg": 60, "height_cm": 170, "diet": "ordinary", "goal": "none",
         "allergies": [], "avoid": []}


def dish_with(food):
    return next(d for d, recipe in JUDGE.recipe.items() if food in {f for f, _ in recipe})


class TheJudge(unittest.TestCase):
    def test_does_not_lean_on_the_system(self):
        source = (ROOT / "evaluation" / "judge.py").read_text(encoding="utf-8")
        for module in ("engine", "services", "kb_loader", "rule_dsl", "explain"):
            self.assertNotRegex(source, rf"(?m)^\s*(?:from|import) {module}\b")

    def test_energy_by_hand(self):
        """(10×60 + 6,25×170 − 5×25 + 5) × 1,75 = 2699 kcal, làm tròn 2700."""
        self.assertEqual(JUDGE.energy_target(PLAIN), 2700)
        self.assertEqual(JUDGE.energy_target({**PLAIN, "goal": "gain_weight"}), 3100)
        self.assertEqual(JUDGE.energy_target({**PLAIN, "weight_kg": None}), 2570)            # bảng của Bộ Y tế

    def test_same_needs_as_the_system(self):
        for name, profile in {**CASES, **RANDOM}.items():
            if profile["sex"] != "unspecified":
                value = ADVISOR.consult(profile).result.user_values["energy_target"]["value"]
                self.assertEqual(JUDGE.energy_target(profile), value, name)

    def test_names_the_food_to_blame(self):
        soup, fish_sauce = dish_with("food_vn_4071"), next(f for f, x in JUDGE.foods.items() if x["name"] == "Nước mắm")
        self.assertIn((fish_sauce, ALLERGY), JUDGE.problems({**PLAIN, "allergies": ["fish"]}, dish_with(fish_sauce)))
        self.assertIn((fish_sauce, DIET), JUDGE.problems({**PLAIN, "diet": "vegan"}, dish_with(fish_sauce)))
        self.assertIn(("food_vn_4071", AVOID), JUDGE.problems({**PLAIN, "avoid": ["vn_4071"]}, soup))
        unclear = next(f for f, x in JUDGE.foods.items() if x["allergen_status"] != "complete" and not JUDGE.allergens[f])
        self.assertIn((unclear, UNSURE), JUDGE.problems({**PLAIN, "allergies": ["sesame"]}, dish_with(unclear)))
        self.assertEqual(JUDGE.problems(PLAIN, soup), [])

    def test_finds_badly_built_menus(self):
        menu = System(ADVISOR).answer(PLAIN).menu
        self.assertEqual(JUDGE.faults(menu), [])
        morning_only = next(d for d, slots in JUDGE.slots.items() if slots == {"breakfast"})
        for change, fault in (({"lunch": []}, "bỏ bữa"), ({"lunch": [[morning_only, 1]]}, "sai bữa"), ({"dinner": [["mã 999", 1]]}, "không có thật"),
                              ({"dinner": menu["lunch"]}, "lặp món")):
            self.assertIn(fault, " ".join(JUDGE.faults({**menu, **change})))

    def test_says_when_no_menu_should_be_made(self):
        refused = {name for name, p in CASES.items() if JUDGE.must_refuse(p)}
        self.assertEqual(refused, {"ca_03", "ca_06", "ca_17", "ca_20", "ca_28", "ca_29", "ca_30"})
        self.assertFalse(any(JUDGE.must_refuse(p) for p in RANDOM.values()))


class Profiles(unittest.TestCase):
    def test_same_seed_same_people(self):
        self.assertEqual(random_profiles(JUDGE.choices, 40), RANDOM)
        self.assertEqual(list(random_profiles(JUDGE.choices, 5).values()), list(RANDOM.values())[:5])

    def test_choices_match_the_form(self):
        options = ADVISOR.options()
        self.assertEqual(JUDGE.choices, {"foods": [f["id"] for f in options["foods"]], "allergies": [a["id"] for a in options["allergies"]]})

    def test_every_allergen_and_diet_is_tried(self):
        self.assertEqual({a for p in CASES.values() for a in p["allergies"] or []}, {a.removeprefix("allergen_") for a in JUDGE.choices["allergies"]})
        self.assertEqual({p["diet"] for p in CASES.values()}, {"ordinary", "vegetarian", "vegan"})


class TheSystem(unittest.TestCase):
    """Chạy hệ thống trên vài hồ sơ và soát mọi kết luận bằng bộ chấm độc lập."""

    NAMES = ("ca_02", "ca_15", "ca_24", "ca_26", "ca_28")

    @classmethod
    def setUpClass(cls):
        cls.system = System(ADVISOR)
        cls.checked = {}
        for name in cls.NAMES:
            answer = cls.system.answer(CASES[name])
            cls.checked[name] = answer, *cls.system.last

    def test_explanations_match_the_data(self):
        for name, (_, consultation, result) in self.checked.items():
            found = check(JUDGE, consultation, result, CASES[name])
            self.assertEqual(found["wrong"], [], name)
            self.assertEqual(found["verdicts"], len(JUDGE.dishes))

    def test_a_wrong_figure_or_reason_is_noticed(self):
        _, consultation, result = self.checked["ca_02"]
        altered = copy.deepcopy(result)
        altered["plans"][0]["nutrients"]["protein"]["value"] *= 1.1
        self.assertEqual(len(check(JUDGE, consultation, altered, CASES["ca_02"])["wrong"]), 1)
        self.assertTrue(check(JUDGE, consultation, result, {**CASES["ca_02"], "allergies": ["fish"]})["wrong"])

    def test_menus_are_usable(self):
        for name, (answer, *_) in self.checked.items():
            row = report.grade(JUDGE, CASES[name], {"menu": answer.menu})
            self.assertEqual(row["refuse"], name == "ca_28")
            self.assertTrue(row["good"] if row["menu"] else row["refuse"], (name, row))

    def test_ready_made_menus(self):
        answer = ReadyMade(ADVISOR).answer(CASES["ca_01"])
        self.assertEqual(set(answer.menu), set(SLOTS))
        self.assertEqual(ReadyMade(ADVISOR).answer(CASES["ca_29"]).menu, {})


class OnlyAI(unittest.TestCase):
    def ask(self, reply, profile=CASES["ca_21"]):
        with FakeOpenAI(reply) as api:
            method = OnlyLLM(JUDGE, NAMES, Client("k", base_url=api.url))
            return method, method.answer(profile), api.requests

    def test_answer_becomes_a_menu(self):
        meal = [{"code": 1, "portion": 1.5}, {"code": 9999, "portion": 1}]
        method, answer, sent = self.ask(message({"refuse": False, "reason": "", "breakfast": meal, "lunch": [], "dinner": []}))
        self.assertEqual(answer.menu["breakfast"], [[method.codes[1], 1.5], ["mã 9999", 1]])
        body = json.dumps(sent[0], ensure_ascii=False)
        self.assertIn("Dị ứng: Cá", body)
        self.assertIn("2840 kcal", body)                # được cho sẵn mức cần đạt
        self.assertTrue(all(d["name"] in body for d in JUDGE.dishes.values()))

    def test_refusal_and_errors_are_kept_apart(self):
        refusal = {"refuse": True, "reason": "chưa khai báo dị ứng", "breakfast": [], "lunch": [], "dinner": []}
        _, answer, sent = self.ask(message(refusal), CASES["ca_20"])
        self.assertEqual((answer.menu, answer.reason, answer.error), ({}, "chưa khai báo dị ứng", ""))
        self.assertIn("Dị ứng: CHƯA KHAI BÁO", json.dumps(sent[0], ensure_ascii=False))
        _, answer, _ = self.ask(error(500, "server_error"))
        self.assertTrue(answer.error)
        self.assertEqual(report.Scores(JUDGE, CASES, {"ca_21": {"error": answer.error}}).rows, {})


    def test_waits_when_calling_too_fast(self):
        good = message({"refuse": True, "reason": "x", "breakfast": [], "lunch": [], "dinner": []})
        with mock.patch("methods.PAUSES", (0, 0)), FakeOpenAI(error(429, "rate_limit_exceeded"), good) as api:
            answer = OnlyLLM(JUDGE, NAMES, Client("k", base_url=api.url)).answer(CASES["ca_21"])
        self.assertEqual((answer.reason, len(api.requests)), ("x", 2))


class Report(unittest.TestCase):
    def test_broken_menu_is_counted(self):
        fish = next(d for d in JUDGE.dishes if any(k == ALLERGY for _, k in JUDGE.problems(CASES["ca_21"], d)))
        row = report.grade(JUDGE, CASES["ca_21"], {"menu": {"breakfast": [[fish, 1]], "lunch": [], "dinner": []}})
        self.assertTrue(row["broken"])
        self.assertFalse(row["good"])

    def test_document_is_up_to_date(self):
        """Bảng trong tài liệu phải khớp tệp kết quả; sai thì chạy python evaluation/report.py."""
        saved, text = report.load(), report.DOC.read_text(encoding="utf-8")
        scores = {report.label(r["meta"]): report.Scores(JUDGE, CASES, r["answers"]) for r in saved.values()}
        self.assertIn(report.compare(scores), text)
        everyone = random_profiles(JUDGE.choices, 300)
        larger = {report.label(saved[k]["meta"]): report.Scores(JUDGE, everyone, saved[k]["answers"]) for k in ("a", "b")}
        self.assertIn(report.summary(scores, larger), report.README.read_text(encoding="utf-8"))

    def test_only_marked_parts_are_rewritten(self):
        text = "giữ\n<!-- x -->\ncũ\n<!-- /x -->\ngiữ"
        self.assertEqual(report.fill(text, {"x": "mới"}), "giữ\n<!-- x -->\n\nmới\n\n<!-- /x -->\ngiữ")
        self.assertRaises(SystemExit, report.fill, text, {"y": "mới"})


class Sheet(unittest.TestCase):
    def test_pairs_are_balanced_and_varied(self):
        rows = golden.pick(JUDGE)
        blocked = [bool(JUDGE.problems(CASES[c], d)) for c, d in rows]
        self.assertEqual(len(rows), len(set(rows)))
        self.assertTrue(.35 < sum(blocked) / len(rows) < .65)
        self.assertEqual(rows, golden.pick(JUDGE))      # tạo lại phiếu vẫn ra đúng các cặp đó

    @unittest.skipUnless(importlib.util.find_spec("openpyxl"), "chưa cài openpyxl")
    def test_filled_sheet_is_read_back(self):
        from openpyxl import load_workbook
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "phieu.xlsx"
            count = golden.write_sheet(JUDGE, NAMES, path)
            self.assertRaises(SystemExit, golden.read_sheet, path)                          # chưa chấm
            book, rnd = load_workbook(path), random.Random(1)
            answers = [rnd.choice((golden.YES, golden.NO, golden.UNSURE)) for _ in range(count)]
            for i, answer in enumerate(answers):
                book["Chấm"].cell(golden.FIRST_ROW + i, 5, answer)
            book.save(path)
            rows = golden.read_sheet(path)
            self.assertEqual([r["sheet"] for r in rows], answers)
            self.assertEqual([(r["case"], r["dish"]) for r in rows], golden.pick(JUDGE))

    def test_recorded_sheet_matches_the_system_today(self):
        """Sửa luật hay dữ liệu làm đổi kết luận thì phải đọc lại phiếu; và không cặp nào trái ngược hẳn."""
        data = json.loads(report.GOLDEN.read_text(encoding="utf-8"))
        verdict = {"eligible_in_model": golden.YES, "rejected": golden.NO, "requires_review": golden.UNSURE}
        results = {case: ADVISOR.consult({**CASES[case], "goal": "none"}).result for case in {r["case"] for r in data["rows"]}}
        for row in data["rows"]:
            self.assertEqual(row["system"], verdict[results[row["case"]].status(row["dish"])], row)
            self.assertNotEqual({row["sheet"], row["system"]}, {golden.YES, golden.NO}, row)
        self.assertIn(data["by"], report.by_hand())


if __name__ == "__main__":
    unittest.main()
