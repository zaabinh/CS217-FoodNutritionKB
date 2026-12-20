"""Kiểm thử phần kiểm tra tính nhất quán của tập luật (ba thuật toán của BTTH3)."""
import copy
import json
import random
import subprocess
import sys
import unittest

from case_runner import ROOT, base_raw

from engine import ELIGIBLE, REJECTED, REVIEW, Engine
from kb_loader import KnowledgeBase, load_raw
from rulebase import contradiction, loop_detect, optimizer
from rulebase.checks import ACCEPTED, REDUNDANT, REFUSED, audit, try_rule
from rulebase.compare import ground, impact, mismatches
from rulebase.logic import Rule, closure, negate, normalize
from rulebase.translate import translate_all

RAW = load_raw()
BMI = "?u.context.weight_kg / (?u.context.height_cm / 100) ** 2"
ALLERGIC = [{"rel": "allergic_to", "args": ["?u", "?a"]}, {"rel": "contains_allergen", "args": ["?f", "?a"]}]
LIKES = {"rel": "prefers_food", "args": ["?u", "?f"], "where": {"preference": "like"}}
DISLIKES = {**LIKES, "where": {"preference": "dislike"}}
EVERY_FOOD = {"each": "food", "var": "?f"}
USES = {"rel": "uses_ingredient", "args": ["?m", "?f"]}


def goal(name):
    return {"attr": "?u.nutrition_goal", "op": "eq", "value": name}


def bmi(op, value=None):
    return {"expr": BMI, "op": op, "value": value}


def new_rule(*when, target="?f", value=REJECTED, **changes):
    return {"id": "R23", "phase": "hard_constraints", "priority": 90, "kind": "hard",
            "exec": {"when": list(when), "then": {"action": "set_status", "target": target, "value": value, "reason": "thu"}},
            **changes}


def ranking(priority, **then):
    return {"id": "R23", "phase": "ranking", "priority": priority, "exec": {"then": then}}


def with_changes(**changes):
    """Bản sao tập luật, đổi vài trường của các luật được nêu."""
    raw = {**RAW, "rules": copy.deepcopy(RAW["rules"])}
    for rule in raw["rules"]["rules"]:
        rule.update(changes.get(rule["id"], {}))
    return raw


class Algorithms(unittest.TestCase):
    """Ba thuật toán trên ký hiệu trừu tượng, gồm ví dụ có lời giải ở slide 8 của BTTH3."""

    SLIDE = [Rule("r1", "AC", "B"), Rule("r2", "BD", "ED"), Rule("r3", "GH", "K"), Rule("r4", "FH", "E"),
             Rule("r5", "F", "H"), Rule("r6", "B", "F"), Rule("r7", "F", "C"), Rule("r8", "F", "C")]

    def test_negation_and_closure(self):
        self.assertEqual((normalize("Not A"), normalize("¬¬A"), negate("¬A")), ("¬A", "A", "A"))
        rules = [Rule("r1", "A", "B"), Rule("r2", "BC", "D"), Rule("r3", "D", "E")]
        self.assertEqual(closure("A", rules).set, set("AB"))
        self.assertEqual(closure("AC", rules).set, set("ABCDE"))
        self.assertIn("Z", closure("C", [Rule("r1", rhs="Z", disj=("AB", "C"))]))

    def test_slide_example(self):
        reduced, _, stats = optimizer.optimize(self.SLIDE, criterion="slide")
        self.assertEqual(stats["removed_redundant"], ["r2", "r7"])
        self.assertEqual({str(r) for r in reduced},
                         {"r1: A → B", "r3: G, H → K", "r4: F → E", "r5: F → H", "r6: B → F", "r8: F → C"})

    def test_only_the_strict_criterion_keeps_the_rules_equivalent(self):
        for criterion, same in (("strict", True), ("slide", False)):
            reduced, _, _ = optimizer.optimize(self.SLIDE, criterion=criterion)
            self.assertEqual(optimizer.equivalent(self.SLIDE, reduced)[0], same, criterion)

    def test_contradiction_and_loop(self):
        rules = [Rule("r1", "A", "B"), Rule("r2", "B", "C")]
        self.assertEqual(contradiction.check_rule(Rule("x", "A", ["¬C"]), rules)[0], ["¬C"])
        self.assertEqual(contradiction.check_rule(Rule("x", "A", "D"), rules)[0], [])
        self.assertTrue(loop_detect.check_rule(Rule("x", "C", "A"), rules)[0])
        self.assertFalse(loop_detect.check_rule(Rule("x", "A", "C"), rules)[0])
        self.assertEqual(loop_detect.dependency_cycles([*rules, Rule("x", "CD", "A")])[0]["rules"], ["r1", "r2", "x"])


class CurrentRules(unittest.TestCase):
    """Tập luật đang dùng. CI chạy lớp này nên sửa rules.json mà gây mâu thuẫn là biết ngay."""

    def test_rules_are_consistent(self):
        result = audit(RAW)
        self.assertEqual(result.rules, len(RAW["rules"]["rules"]))
        self.assertTrue(result.ok, [(f.label, f.clause, f.message) for f in result.findings])

    def test_every_rule_is_translated(self):
        self.assertEqual({c.rule_id for c in translate_all(RAW)}, {r["id"] for r in RAW["rules"]["rules"]})


def add_user(raw, rnd, uid):
    """Thêm một người dùng ngẫu nhiên, kể cả hồ sơ thiếu thông tin, thẳng vào dữ liệu thô."""
    entities, edges = raw["facts"]["entities"], raw["facts"]["edges"]
    context = {"age": rnd.randint(18, 85), "sex": rnd.choice(["female", "male", "unspecified"]),
               "activity": rnd.choice(["low", "moderate", "high"])}
    context.update({k: rnd.randint(*r) for k, r in (("weight_kg", (40, 95)), ("height_cm", (150, 185))) if rnd.random() < 0.85})
    if rnd.random() < 0.1:
        context["other_allergies"] = "dâu tây"
    status = {k: "unknown" if rnd.random() < 0.1 else "complete" for k in ("allergy_status", "avoid_status")}
    entities["user_profile"].append({**entities["user_profile"][0], "id": uid, "context": context, **status,
                                     "nutrition_goal": rnd.choice(["none", "prefer_fiber", "lose_weight", "gain_weight"])})

    def link(relation, target, **attributes):
        edges.append({"id": f"{relation}_{uid}_{target}", "relation": relation, "subject_id": uid, "object_id": target,
                      "attributes": attributes, "_meta": {"source_ids": ["source_design"]}})

    link("follows_diet", rnd.choice(entities["diet_pattern"])["id"])
    for allergen in entities["allergen"]:
        if status["allergy_status"] == "complete" and rnd.random() < 0.15:
            link("allergic_to", allergen["id"])
    for food in entities["food"]:
        if status["avoid_status"] == "complete" and rnd.random() < 0.06:
            link("avoids_food", food["id"])
        if rnd.random() < 0.15:
            link("prefers_food", food["id"], preference=rnd.choice(["like", "dislike"]))


def random_world(rnd, users):
    """CSTT soạn tay với người dùng ngẫu nhiên và vài chỗ chưa biết, để mọi nhánh luật đều có dịp chạy."""
    raw = base_raw()
    entities = raw["facts"]["entities"]
    names = [f"user_random_{i}" for i in range(users)]
    for name in names:
        add_user(raw, rnd, name)
    entities["dish"][0]["recipe_status"] = "unknown"
    entities["diet_pattern"][-1]["policy_status"] = "unknown"
    for record in rnd.sample(entities["nutrient_content"], 12):
        record.update(status="unknown", value=None)
    return raw, names


class AgreesWithEngine(unittest.TestCase):
    """Bao đóng trên các luật X → Y phải cho đúng trạng thái mà engine kết luận."""

    def test_sample_profiles_on_the_full_kb(self):
        engine = Engine(KnowledgeBase(RAW))
        for user in engine.kb.items("user_profile"):
            self.assertEqual(mismatches(engine, user["id"]), [], user["id"])

    def test_random_profiles_reach_every_status_rule(self):
        raw, users = random_world(random.Random(6), 60)
        raw["rules"] = {**raw["rules"], "rules": [*raw["rules"]["rules"], new_rule(DISLIKES, value=REVIEW)]}
        engine = Engine(KnowledgeBase(raw), validate_first=False)
        clauses = [c for c in translate_all(raw) if c.head[0].startswith((REJECTED, REVIEW))]
        reached = set()
        for user in users:
            self.assertEqual(mismatches(engine, user), [], user)
            reached |= {c.id for c in ground(engine.kb, clauses, user)}
        self.assertEqual(reached, {c.id for c in clauses})


class NewRule(unittest.TestCase):
    def check(self, rule, verdict, *kinds, says=""):
        trial = try_rule(RAW, rule)
        self.assertEqual((trial.verdict, {f.kind for f in trial.findings}), (verdict, set(kinds)),
                         [(f.label, f.message) for f in trial.findings])
        self.assertIn(says, " ".join(f.message for f in trial.findings))
        return trial

    def test_examples(self):
        for name, verdict, kinds in (("accepted", ACCEPTED, []), ("contradiction", REFUSED, ["contradiction"]),
                                     ("loop", REFUSED, ["loop"]), ("redundant", REDUNDANT, ["redundant"]),
                                     ("redundant_threshold", REDUNDANT, ["redundant"])):
            with self.subTest(name):
                rule = json.loads((ROOT / "examples" / "rules" / f"{name}.json").read_text(encoding="utf-8"))
                self.check(rule, verdict, *kinds)

    def test_steps_name_the_rules_that_already_reach_the_conclusion(self):
        trial = self.check(new_rule(*ALLERGIC, USES, target="?m"), REDUNDANT, "redundant", says="R01, R02/dish/rejected")
        self.assertEqual([s.split(":")[0] for s in trial.findings[0].steps], ["R01", "R02/dish/rejected"])

    def test_numeric_thresholds_are_compared(self):
        review = {"value": REVIEW}
        self.check(new_rule(goal("lose_weight"), bmi("lt", 18.5), EVERY_FOOD, **review), REDUNDANT, "redundant", says="R12")
        self.check(new_rule(goal("gain_weight"), bmi("gt", 30), EVERY_FOOD, **review), REDUNDANT, "redundant", says="R21")
        self.check(new_rule(goal("gain_weight"), bmi("lt", 23), EVERY_FOOD, **review), ACCEPTED)
        self.check(new_rule(goal("lose_weight"), bmi("lt", 25), EVERY_FOOD, **review), ACCEPTED, "supersedes", says="R12")

    def test_conditions_that_cannot_hold_together(self):
        self.check(new_rule(goal("lose_weight"), goal("gain_weight"), EVERY_FOOD), REFUSED, "dead")
        self.check(new_rule(bmi("lt", 18), bmi("ge", 23), EVERY_FOOD), REFUSED, "dead")
        self.check(new_rule(bmi("missing"), bmi("lt", 23), EVERY_FOOD), REFUSED, "dead")
        self.check(new_rule(LIKES, DISLIKES), REFUSED, "dead")
        self.check(new_rule({"rel": "avoids_food", "args": ["?u", "?f"]}, {"status": "?f", "value": ELIGIBLE},
                            value=REVIEW), REFUSED, "dead", says="R04")

    def test_extra_condition_is_reported(self):
        self.check(new_rule(goal("lose_weight"), bmi("lt", 18), bmi("lt", 25), EVERY_FOOD), ACCEPTED, "reducible", says="< 25")

    def test_contradiction_seen_from_the_old_rule(self):
        self.check(new_rule({"rel": "follows_diet", "args": ["?u", "?d"]}, EVERY_FOOD, value=ELIGIBLE),
                   REFUSED, "contradiction", says="Mỗi khi R03")

    def test_rule_that_never_changes_the_result(self):
        self.check(new_rule({"rel": "avoids_food", "args": ["?u", "?f"]}, value=REVIEW), REDUNDANT, "idle", says="R04")
        self.check(new_rule(LIKES, value=ELIGIBLE), REDUNDANT, "idle", says="R09")

    def test_cycle_that_needs_more_facts_is_only_a_note(self):
        fats = {"rel": "belongs_to_group", "args": ["?f", "group_fats_oils"]}
        self.check(new_rule({"status": "?m", "value": REJECTED}, {"rel": "suitable_for", "args": ["?m", "?s"]}, fats),
                   ACCEPTED, "cycle", says="rejected(dish), rejected(food)")

    def test_reading_a_status_before_it_exists(self):
        self.check(new_rule({"status": "?m", "value": ELIGIBLE}, USES, value=REVIEW), REFUSED, "order", says="R09")

    def test_typos(self):
        self.check(new_rule({"rel": "eats", "args": ["?u", "?f"]}), REFUSED, "invalid", says="eats")
        self.check(new_rule({"attr": "?u.context.agee", "op": "ge", "value": 70}, EVERY_FOOD), REFUSED, "invalid", says="agee")
        self.check(new_rule(EVERY_FOOD, priority="cao"), REFUSED, "invalid", says="priority")
        self.check({}, REFUSED, "invalid")

    def test_ranking_rules_must_not_compete(self):
        self.check(ranking(25, action="prefer_level", applies_to=["menu"], input="energy_level", preferred="low"),
                   REFUSED, "ambiguous", says="R18 và R23")
        self.check(ranking(12, action="goal_metric", goals={"prefer_fiber": {"nutrient": "nutrient_fiber", "direction": "asc"}}),
                   REFUSED, "ambiguous", says="prefer_fiber")

    def test_same_id_means_editing_that_rule(self):
        current = next(r for r in RAW["rules"]["rules"] if r["id"] == "R12")
        self.assertTrue(self.check(current, ACCEPTED).replaces)
        self.assertFalse(self.check(new_rule(goal("none"), EVERY_FOOD), ACCEPTED).replaces)


class BrokenRuleSets(unittest.TestCase):
    """Những cách sửa rules.json khiến engine tính sai mà không báo lỗi."""

    def assertFinds(self, raw, kind, says):
        found = audit(raw).findings
        self.assertTrue(any(f.kind == kind and says in f.message for f in found), [(f.kind, f.message) for f in found])

    def test_value_read_before_it_is_computed(self):
        self.assertFinds(with_changes(R11={"priority": 67}), "order", "Đọc energy_requirement(user_profile) trước khi R10, R19")
        self.assertFinds(with_changes(R06={"priority": 50}), "order", "Đọc nutrients(menu) trước khi R06")
        self.assertFinds(with_changes(R09={"phase": "hard_constraints"}), "order", "Đọc rejected(food) trước khi R01")

    def test_two_rules_compute_the_same_value_with_the_same_priority(self):
        self.assertFinds(with_changes(R19={"priority": 65}), "ambiguous", "R10 và R19 cùng tính energy_requirement")

    def test_missing_producer(self):
        raw = with_changes()
        raw["rules"]["rules"] = [r for r in raw["rules"]["rules"] if r["id"] != "R15"]
        self.assertFinds(raw, "order", "Không có luật nào kết luận energy_level(menu)")

    def test_duplicated_rule(self):
        raw = with_changes()
        raw["rules"]["rules"].append({**next(r for r in raw["rules"]["rules"] if r["id"] == "R04"), "id": "R23"})
        self.assertFinds(raw, "redundant", "R23 đã suy ra rejected(food)")


class VerdictsHoldInTheEngine(unittest.TestCase):
    """Sinh luật ngẫu nhiên rồi chạy engine thật có và không có luật đó để kiểm chứng kết luận."""

    PARTS = [ALLERGIC, ALLERGIC[:1], [{"rel": "avoids_food", "args": ["?u", "?f"]}], [USES], [LIKES],
             [{"rel": "follows_diet", "args": ["?u", "?d"]}, {"rel": "compatible_with_diet", "args": ["?f", "?d"], "truth": "false"}],
             [{"rel": "follows_diet", "args": ["?u", "diet_vegan"]}], [goal("lose_weight")], [goal("gain_weight")],
             [bmi("lt", 18.5)], [bmi("lt", 25)], [bmi("ge", 23)], [bmi("missing")],
             [{"attr": "?u.context.sex", "op": "ne", "value": "male"}],
             [USES, {"status": "?m", "value": REJECTED}], [EVERY_FOOD, {"status": "?f", "value": REJECTED}]]

    @classmethod
    def setUpClass(cls):
        cls.rnd = random.Random(217)
        cls.raw, cls.users = random_world(cls.rnd, 12)
        cls.before, _ = cls.run_engine(cls.raw)

    @classmethod
    def run_engine(cls, raw):
        engine = Engine(KnowledgeBase(raw), validate_first=False)
        results = {u: engine.infer(u) for u in cls.users}
        fired = [(u, i) for u, r in results.items() for i, js in r.justifications.items() if any(j.rule_id == "R23" for j in js)]
        return {(u, i): r.status(i) for u, r in results.items() for i in r.justifications}, fired

    def random_rule(self):
        target, concept = self.rnd.choice([("?f", "food"), ("?f", "food"), ("?m", "dish")])
        when = [{"each": concept, "var": target}, *(c for part in self.rnd.sample(self.PARTS, self.rnd.randint(1, 3)) for c in part)]
        return new_rule(*when, target=target, value=self.rnd.choice([REJECTED, REVIEW, ELIGIBLE]))

    def test_random_rules(self):
        seen = {}
        for _ in range(60):
            rule = self.random_rule()
            trial = try_rule(self.raw, rule)
            kinds = {f.kind for f in trial.findings}
            after, fired = self.run_engine({**self.raw, "rules": {**self.raw["rules"], "rules": [*self.raw["rules"]["rules"], rule]}})
            with self.subTest(trial.clauses[0].rule()):
                if trial.verdict == REDUNDANT:
                    self.assertEqual(after, self.before)
                if "dead" in kinds:
                    self.assertEqual(fired, [])
                if "contradiction" in kinds and "Mỗi khi" not in trial.findings[0].message:
                    self.assertNotIn(ELIGIBLE, {after[x] for x in fired})
            for kind in kinds | {trial.verdict}:
                seen[kind] = seen.get(kind, 0) + 1
        self.assertLessEqual({ACCEPTED, REDUNDANT, REFUSED, "dead", "contradiction", "loop", "idle"}, set(seen), seen)


class Impact(unittest.TestCase):
    def test_lists_candidates_whose_status_changes(self):
        engine = Engine(KnowledgeBase(base_raw()))
        rule = new_rule(DISLIKES, value=REVIEW)
        changes = impact(engine, rule, ["user_huy", "user_an"])
        self.assertEqual(changes["user_an"], [])
        disliked = {e["object_id"] for e in engine.kb.objects("prefers_food", "user_huy") if e["attributes"]["preference"] == "dislike"}
        self.assertEqual({item for item, _, _ in changes["user_huy"] if item.startswith("food_")}, disliked)
        self.assertEqual({(old, new) for _, old, new in changes["user_huy"]}, {(ELIGIBLE, REVIEW)})


class CommandLine(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, "src/check_rules.py", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")

    def test_current_rules_pass(self):
        done = self.run_cli()
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertIn("Không có mâu thuẫn, vòng lặp, luật thừa", done.stdout)
        self.assertIn("bao đóng cho cùng trạng thái", done.stdout)

    def test_trying_rules(self):
        for name, code, says in (("loop", 1, "Vòng lặp"), ("redundant", 0, "KHÔNG CẦN THÊM"), ("accepted", 0, "Hồ sơ Huy: 6 ứng viên")):
            done = self.run_cli("--rule", f"examples/rules/{name}.json")
            self.assertEqual((done.returncode, says in done.stdout), (code, True), done.stdout + done.stderr)

    def test_unreadable_file(self):
        for path, says in (("khong_co.json", "Không đọc được"), ("README.md", "không phải JSON"), ):
            done = self.run_cli("--rule", path)
            self.assertEqual((done.returncode, says in done.stderr, "Traceback" in done.stderr), (1, True, False), done.stderr)


if __name__ == "__main__":
    unittest.main()
