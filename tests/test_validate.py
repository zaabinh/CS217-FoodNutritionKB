"""Kiểm thử validate_kb: mỗi loại lỗi được phát hiện trên bản sao fixture bị làm hỏng (tests/fixture_kb.py)."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from case_runner import ROOT, base_raw, find_edge

from kb_loader import KBLoadError, load_raw
from validate_kb import errors_only, validate


def codes(raw):
    return {i.code for i in errors_only(validate(raw))}


def entity(raw, concept, eid):
    return next(x for x in raw["facts"]["entities"][concept] if x["id"] == eid)


class CleanKB(unittest.TestCase):
    def test_fixture_has_no_errors_or_warnings(self):
        issues = validate(base_raw())
        self.assertEqual(issues, [], [str(i) for i in issues])


class ValidatorDetects(unittest.TestCase):
    def assertDetects(self, raw, code):
        found = codes(raw)
        self.assertIn(code, found, f"không phát hiện {code}; có {found}")

    def test_duplicate_entity_id(self):
        raw = base_raw()
        raw["facts"]["entities"]["food"].append(dict(entity(raw, "food", "food_1004")))
        self.assertDetects(raw, "duplicate_id")

    def test_duplicate_rule_id(self):
        raw = base_raw()
        raw["rules"]["rules"].append(dict(raw["rules"]["rules"][0]))
        self.assertDetects(raw, "duplicate_id")

    def test_dangling_reference(self):
        raw = base_raw()
        find_edge(raw, "contains_dish", "fx_m_l2")["object_id"] = "dish_khong_ton_tai"
        self.assertDetects(raw, "dangling_reference")

    def test_domain_mismatch(self):
        raw = base_raw()
        find_edge(raw, "belongs_to_group", "food_1004")["subject_id"] = "fx_rice"
        self.assertDetects(raw, "domain_mismatch")

    def test_cardinality_food_with_two_groups(self):
        raw = base_raw()
        edge = dict(find_edge(raw, "belongs_to_group", "food_1004"), id="fact_x", object_id="group_fruits")
        raw["facts"]["edges"].append(edge)
        self.assertDetects(raw, "cardinality_violation")

    def test_cardinality_user_without_diet(self):
        raw = base_raw()
        raw["facts"]["edges"].remove(find_edge(raw, "follows_diet", "u_ord"))
        self.assertDetects(raw, "cardinality_violation")

    def test_menu_needs_one_meal_of_each_type(self):
        raw = base_raw()
        find_edge(raw, "contains_meal", "fx_menu_ord", "fx_m_l2")["object_id"] = "fx_m_b1"
        self.assertDetects(raw, "menu_meal_types")

    def test_enum_and_type_and_missing_attribute(self):
        raw = base_raw()
        entity(raw, "food", "food_1004")["origin"] = "alien"
        entity(raw, "dish", "fx_rice")["servings"] = "1"
        del entity(raw, "food", "food_5007")["name"]
        found = codes(raw)
        self.assertTrue({"enum_violation", "type_mismatch", "missing_attribute"} <= found, found)

    def test_user_age_below_minimum(self):
        raw = base_raw()
        entity(raw, "user_profile", "u_ord")["profile"]["age"] = 15
        self.assertDetects(raw, "value_out_of_bounds")

    def test_unknown_nutrient_must_stay_null(self):
        raw = base_raw()
        entity(raw, "nutrient_content", "nc_8059_ca")["value"] = 0
        self.assertDetects(raw, "nutrient_status_mismatch")

    def test_known_nutrient_needs_value(self):
        raw = base_raw()
        entity(raw, "nutrient_content", "nc_1004_protcnt")["value"] = None
        self.assertDetects(raw, "nutrient_status_mismatch")

    def test_unknown_source(self):
        raw = base_raw()
        find_edge(raw, "allergic_to", "u_peanut")["_meta"]["source_ids"] = ["source_bia"]
        self.assertDetects(raw, "unknown_source")

    def test_positive_negative_conflict(self):
        raw = base_raw()
        raw["facts"]["negative_edges"].append({"id": "neg_x", "relation": "contains_allergen",
                                               "subject_id": "food_3025", "object_id": "allergen_soy",
                                               "attributes": {}, "_meta": {"source_ids": ["source_design"]}})
        self.assertDetects(raw, "positive_negative_conflict")

    def test_negative_edge_not_allowed_for_relation(self):
        raw = base_raw()
        raw["facts"]["negative_edges"].append({"id": "neg_y", "relation": "allergic_to", "subject_id": "u_ord",
                                               "object_id": "allergen_egg", "attributes": {},
                                               "_meta": {"source_ids": ["source_synthetic"]}})
        self.assertDetects(raw, "negative_not_allowed")

    def test_non_positive_servings(self):
        raw = base_raw()
        find_edge(raw, "contains_dish", "fx_m_l2")["attributes"]["servings"] = 0
        self.assertDetects(raw, "non_positive_amount")

    def test_duplicate_edge(self):
        raw = base_raw()
        raw["facts"]["edges"].append(dict(find_edge(raw, "allergic_to", "u_peanut"), id="fact_dup"))
        self.assertDetects(raw, "duplicate_edge")

    def test_preference_enum(self):
        raw = base_raw()
        find_edge(raw, "prefers_food", "u_avoid")["attributes"]["preference"] = "love"
        self.assertDetects(raw, "enum_violation")

    def test_user_age_above_maximum(self):
        raw = base_raw()
        entity(raw, "user_profile", "u_ord")["profile"]["age"] = 101
        self.assertDetects(raw, "value_out_of_bounds")

    def test_duplicate_tagname(self):
        raw = base_raw()
        entity(raw, "nutrient", "nutrient_zinc")["tagname"] = "CA"
        self.assertDetects(raw, "duplicate_tagname")

    def test_dish_needs_exactly_one_primary_role(self):
        raw = base_raw()
        find_edge(raw, "has_meal_role", "fx_egg", "role_main_dish")["attributes"]["is_primary"] = True
        self.assertDetects(raw, "primary_role")
        raw = base_raw()
        find_edge(raw, "has_meal_role", "fx_rice")["attributes"]["is_primary"] = False
        self.assertDetects(raw, "primary_role")

    def test_assigned_role_must_be_meal_role(self):
        raw = base_raw()
        find_edge(raw, "contains_dish", "fx_m_l2")["attributes"]["assigned_role"] = "group_fruits"
        self.assertDetects(raw, "dangling_reference")

    def test_orphan_food(self):
        raw = base_raw()
        for e in [e for e in raw["facts"]["edges"] if e["relation"] == "uses_ingredient" and e["object_id"] == "food_3017"]:
            raw["facts"]["edges"].remove(e)
        self.assertDetects(raw, "orphan_food")

    def test_skipped_seasoning_must_be_complete(self):
        raw = base_raw()
        item = entity(raw, "dish", "fx_pork")["_meta"]["skipped_seasonings"][0]
        item["reason"] = "too_salty"
        self.assertDetects(raw, "skipped_seasoning_invalid")
        raw = base_raw()
        del entity(raw, "dish", "fx_pork")["_meta"]["skipped_seasonings"][0]["diet_status"]
        self.assertDetects(raw, "skipped_seasoning_invalid")
        raw = base_raw()
        entity(raw, "dish", "fx_spinach")["_meta"]["skipped_seasonings"][0]["allergen_ids"] = ["allergen_gluten"]
        self.assertDetects(raw, "dangling_reference")

    def test_meal_template_structure_and_time(self):
        raw = base_raw()
        raw["facts"]["edges"].remove(find_edge(raw, "contains_dish", "fx_m_l2", "fx_rice"))
        self.assertDetects(raw, "template_structure")
        raw = base_raw()
        entity(raw, "meal", "fx_m_l2")["meal_type"] = "breakfast"
        self.assertDetects(raw, "template_time")

    def test_rule_with_unknown_action(self):
        raw = base_raw()
        raw["rules"]["rules"][0]["exec"]["then"]["action"] = "delete_food"
        self.assertDetects(raw, "rule_invalid")

    def test_rule_with_unknown_relation_or_constant(self):
        raw = base_raw()
        when = raw["rules"]["rules"][0]["exec"]["when_any"][0]["when"]
        when[0]["rel"] = "is_allergic"
        self.assertDetects(raw, "rule_invalid")
        raw = base_raw()
        raw["rules"]["rules"][0]["exec"]["when_any"][0]["when"][1]["args"][1] = "allergen_gluten"
        self.assertDetects(raw, "rule_invalid")

    def test_rule_in_wrong_phase(self):
        raw = base_raw()
        raw["rules"]["rules"][0]["phase"] = "ranking"
        self.assertDetects(raw, "rule_invalid")

    def test_rule_without_exec(self):
        raw = base_raw()
        del raw["rules"]["rules"][0]["exec"]
        self.assertDetects(raw, "rule_invalid")


class BrokenFiles(unittest.TestCase):
    @staticmethod
    def write_fixture(tmp):
        for name, doc in base_raw().items():
            (Path(tmp) / f"{name}.json").write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")

    def test_invalid_json_file_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.write_fixture(tmp)
            (Path(tmp) / "rules.json").write_text('{"rules": [', encoding="utf-8")
            with self.assertRaises(KBLoadError):
                load_raw(tmp)
            proc = subprocess.run([sys.executable, str(ROOT / "src" / "validate_kb.py"), "--kb", tmp, "--json"],
                                  capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(proc.returncode, 1)
            self.assertEqual(json.loads(proc.stdout)[0]["code"], "json_error")

    def test_cli_on_valid_kb_succeeds(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.write_fixture(tmp)
            proc = subprocess.run([sys.executable, str(ROOT / "src" / "validate_kb.py"), "--kb", tmp, "--json"],
                                  capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertTrue(json.loads(proc.stdout)["valid"])


if __name__ == "__main__":
    unittest.main()
