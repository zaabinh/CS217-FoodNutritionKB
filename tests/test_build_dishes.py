"""Luật build_dishes thêm ngày 19/12/2026: dầu nấu thiếu lượng, hệ số đổi đơn vị đã duyệt, và bộ duyệt merge_conversions."""
import unittest

from fixture_recipes import ALIASES, _alias, make_recipe, sot02_foods
import build_dishes
import merge_aliases
import merge_conversions


class OilWithoutAmount(unittest.TestCase):
    def test_oil_without_amount_is_skipped_not_blocking(self):
        r = make_recipe("oil", 2, ["Đậu phụ 200g", "Dầu ăn"])
        res = build_dishes.evaluate(r, ALIASES, sot02_foods())
        self.assertEqual([i["code"] for i in res["issues"]], [])
        self.assertEqual(res["ingredients"], {"3025": 200.0})
        self.assertEqual([s["name"].lower() for s in res["skipped"]], ["dầu ăn"])

    def test_oil_with_amount_still_counted(self):
        res = build_dishes.evaluate(make_recipe("oil g", 2, ["Đậu phụ 200g", "Dầu ăn 10g"]), ALIASES, sot02_foods())
        self.assertEqual(res["ingredients"], {"3025": 200.0, "6002": 10.0})

    def test_other_required_without_amount_still_blocks(self):
        res = build_dishes.evaluate(make_recipe("tofu", 2, ["Đậu phụ", "Cà chua 100g"]), ALIASES, sot02_foods())
        self.assertIn("missing_amount", [i["code"] for i in res["issues"]])


class ApprovedConversion(unittest.TestCase):
    CONV = {"4005|quả": {"g_per_unit": 123.0, "source_id": "source_usda_sr_legacy"}}
    ALIASES = {**ALIASES, "cà chua": _alias("required", "exact", "4005", edible=False)}

    def test_unit_conversion_counts_as_edible(self):
        res = build_dishes.evaluate(make_recipe("q", 2, ["Cà chua 2 quả"]), self.ALIASES, sot02_foods(), self.CONV)
        self.assertEqual((res["ingredients"], res["grade"]), ({"4005": 246.0}, "B"))
        self.assertEqual(res["conversion_sources"], ["source_usda_sr_legacy"])

    def test_listed_grams_not_overridden(self):
        res = build_dishes.evaluate(make_recipe("g", 2, ["Cà chua 200g"]), self.ALIASES, sot02_foods(), self.CONV)
        self.assertIn("missing_conversion", [i["code"] for i in res["issues"]])

    def test_purchased_grams_times_edible_ratio(self):
        foods = sot02_foods()
        foods["4005"] = {**foods["4005"], "edible_portion_ratio": 0.95}
        res = build_dishes.evaluate(make_recipe("g", 2, ["Cà chua 200g"]), self.ALIASES, foods, self.CONV)
        self.assertEqual((res["issues"], res["ingredients"]), ([], {"4005": 190.0}))
        # đơn vị đếm đã là phần ăn được: không nhân tỷ lệ lần hai
        res = build_dishes.evaluate(make_recipe("q", 2, ["Cà chua 2 quả"]), self.ALIASES, foods, self.CONV)
        self.assertEqual(res["ingredients"], {"4005": 246.0})

    def test_name_specific_conversion_only_for_matching_names(self):
        conv = {"4061|trái|^ớt sừng": {"g_per_unit": 45.0, "source_id": "s"}}
        self.assertEqual(build_dishes.grams([{"value": 2, "unit": "trái"}], "4061", conv, "ớt sừng cắt sợi")[0], 90.0)
        self.assertEqual(build_dishes.grams([{"value": 2, "unit": "trái"}], "4061", conv, "ớt hiểm")[1], "missing_conversion")
        conv["4061|trái"] = {"g_per_unit": 9.0, "source_id": "s"}
        self.assertEqual(build_dishes.grams([{"value": 1, "unit": "trái"}], "4061", conv, "ớt sừng")[0], 45.0)
        self.assertEqual(build_dishes.grams([{"value": 1, "unit": "trái"}], "4061", conv, "ớt hiểm")[0], 9.0)


class MergeConversionsCheck(unittest.TestCase):
    PORTIONS = {"9": {"id": "9", "fdc_id": "1", "amount": "1.0", "modifier": "medium", "gram_weight": "118.0"},
                "8": {"id": "8", "fdc_id": "1", "amount": "0.5", "modifier": "cup", "gram_weight": "75.0"},
                "7": {"id": "7", "fdc_id": "1", "amount": "10.0", "modifier": "grapes", "gram_weight": "49.0"}}
    FOODS, DENS = {"1": "Bananas, raw"}, {"Milk, whole": [1.06, 1.03]}

    def check(self, **p):
        return merge_conversions.check(p, {"5007", "10001"}, self.PORTIONS, self.FOODS, self.DENS)

    def sr(self, **kw):
        return self.check(**{"code": "5007", "unit": "quả", "source": "usda_sr_legacy", "fdc_id": "1", "portion_id": "9",
                             "amount": 1, "modifier": "medium", "gram_weight": 118.0, "confidence": 0.9, **kw})

    def test_sr_portion_accepted(self):
        key, e = self.sr()
        self.assertEqual((key, e["g_per_unit"], e["source_id"]), ("5007|quả", 118.0, "source_usda_sr_legacy"))

    def test_sr_mismatches_rejected(self):
        for kw in ({"gram_weight": 120.0}, {"fdc_id": "2"}, {"portion_id": "8", "modifier": "cup", "gram_weight": 75.0},
                   {"confidence": 0.5}, {"code": "9999"}, {"unit": "cây"}, {"source": None, "reason": "x"}):
            self.assertIsNone(self.sr(**kw)[0], kw)

    def test_sr_multi_item_portion_divided(self):
        key, e = self.sr(portion_id="7", amount=10, modifier="grapes", gram_weight=49.0)
        self.assertEqual((key, e["g_per_unit"]), ("5007|quả", 4.9))
        self.assertIsNone(self.sr(portion_id="7", amount=1, modifier="grapes", gram_weight=49.0)[0])

    def test_key_regex_makes_name_specific_key(self):
        self.assertEqual(self.sr(key_regex="^chuối tiêu")[0], "5007|quả|^chuối tiêu")
        out = merge_conversions.spoons({"10001|ml|^sữa tươi": {"g_per_unit": 1.03, "source_id": "s", "locator": "x"}})
        self.assertEqual(out, {})

    def test_spoons_derived_from_ml(self):
        out = merge_conversions.spoons({"10001|ml": {"g_per_unit": 1.03, "source_id": "s", "locator": "x"},
                                        "5007|quả": {"g_per_unit": 118.0, "source_id": "s", "locator": "y"}})
        self.assertEqual({k: v["g_per_unit"] for k, v in out.items()}, {"10001|M": 15.45, "10001|m": 5.15})

    def test_density(self):
        base = {"code": "10001", "source": "fao_density_v2", "density_food_name": "Milk, whole", "density_g_ml": 1.03,
                "confidence": 0.9}
        self.assertEqual(self.check(unit="ml", **base)[1]["g_per_unit"], 1.03)
        self.assertEqual(self.check(unit="l", **base)[1]["g_per_unit"], 1030.0)
        self.assertIsNone(self.check(unit="ml", **{**base, "density_g_ml": 1.0})[0])


class ReviewerAccept(unittest.TestCase):
    RULES = {"4061": [{"key_regex": "^ớt(?!.*(chuông|hiểm))", "reason": "r"},
                      {"key_regex": "^ớt hiểm(?!.*khô)", "also_from": ["not_in_sot02"], "reason": "r"}]}

    def run_rule(self, k, cands, match="ambiguous", multi=False):
        e = {"match": match, "code": None, "candidates": cands, "multi": multi}
        merge_aliases.accept_reviewed(k, e, self.RULES)
        return e["match"], e["code"]

    def test_accepted_name_becomes_exact(self):
        self.assertEqual(self.run_rule("ớt sừng băm", ["4061"]), ("exact", "4061"))

    def test_also_from_not_in_sot02(self):
        self.assertEqual(self.run_rule("ớt hiểm băm", [], match="not_in_sot02"), ("exact", "4061"))
        self.assertEqual(self.run_rule("ớt sừng", [], match="not_in_sot02"), ("not_in_sot02", None))

    def test_excluded_or_multi_candidate_unchanged(self):
        self.assertEqual(self.run_rule("ớt chuông đỏ", ["4061"]), ("ambiguous", None))
        self.assertEqual(self.run_rule("ớt hiểm khô", ["4061"]), ("ambiguous", None))
        self.assertEqual(self.run_rule("ớt hiểm khô", [], match="not_in_sot02"), ("not_in_sot02", None))
        self.assertEqual(self.run_rule("ớt hiểm băm", [], match="not_in_sot02", multi=True), ("not_in_sot02", None))
        self.assertEqual(self.run_rule("ớt sừng", ["4061", "4062"]), ("ambiguous", None))
        self.assertEqual(self.run_rule("ớt sừng", ["4061"], match="state_mismatch"), ("state_mismatch", None))


class ExportPathGuard(unittest.TestCase):
    def test_export_outside_repo_is_refused(self):
        import tempfile
        from contextlib import redirect_stderr
        from io import StringIO
        outside = tempfile.gettempdir() + "/unclassified.json"
        with redirect_stderr(StringIO()), self.assertRaises(SystemExit) as cm:
            build_dishes.main(["--export-unclassified", outside])
        self.assertIn("--export-unclassified", str(cm.exception.code))


if __name__ == "__main__":
    unittest.main()
