import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from estimate_dishes import CURATION, ROOT, amount_grams, estimate, load_usda, nutrient_profile
from estimate_dishes import FDC_ARCHIVE, load_household, household_measures
from recipe_parser import parse_line


class EstimateTests(unittest.TestCase):
    @unittest.skipUnless(FDC_ARCHIVE.exists(), "cần USDA Food Portions")
    def test_household_measures_by_food_form_and_size(self):
        portions = load_household(FDC_ARCHIVE, {"19335", "11215", "11282"})
        for name, ndb, qty, unit, grams in [
                ("Đường", "19335", "0,5 cốc", "cup", 100),
                ("Tỏi", "11215", "2 tép", "tép", 6),
                ("Đường", "19335", "2 muỗng cà phê", "m", 8.4),
                ("Hành tây", "11282", "1 củ nhỏ", "củ", 70),
                ("Hành tây cắt lát", "11282", "1 cup", "cup", 115)]:
            line = parse_line(f"{name} {qty}")
            measures = household_measures(portions[ndb], ndb, line["name"].lower(), line["size"])
            factor, proof = measures[line["amounts"][0]["unit"]]
            self.assertEqual(line["amounts"][0]["unit"], unit)
            self.assertEqual(factor * line["amounts"][0]["value"], grams)
            self.assertTrue(proof["portion_id"])
        self.assertNotIn("cup", household_measures(portions["11282"], "11282", "hành tây", None))

    def test_mass_volume_and_food_specific_portion(self):
        def amount(value, unit):
            return {"value": value, "unit": unit}

        portions = {"m": 4.2, "M": 12.6}
        self.assertEqual(amount_grams([amount(2, "M")], {}, portions)[0], 25.2)
        self.assertEqual(amount_grams([amount(2, "m")], {}, portions)[0], 8.4)
        self.assertEqual(amount_grams([amount(0.5, "l"), amount(2, "ml")], {}, {})[0], 502)
        for a in [[], [amount(1, "gói")], [dict(amount(1, "g"), value_max=2)]]:
            self.assertIsNone(amount_grams(a, {}, {})[0])

    def test_source_priority_and_missing_values(self):
        local = {"CA": 0, "THIA": None, "DFE": None}
        values, zeroed, supplemented = nutrient_profile(local, {"CA": 10, "THIA": 2})
        self.assertEqual((values["CA"], values["THIA"], values["DFE"]), (0, 2, 0))
        self.assertIn("DFE", zeroed)
        self.assertEqual(supplemented, ["THIA"])
        self.assertIsNone(nutrient_profile(local, None)[0]["DFE"])

    def test_recipe_with_unmatched_food_keeps_only_counted_mass(self):
        recipe = {"url": "example", "ingredients": [
            {"name": name, "pos": n, "raw": name, "amounts": [{"value": 20, "unit": "g"}]}
            for n, name in enumerate(["tỏi", "hỗn hợp"])
        ]}
        dish = estimate(recipe, {}, {}, {}, {"tỏi": "11215"},
                        {"11215": {"values": {"ENERC": 149}, "name": "Garlic, raw"}}, {})
        self.assertEqual((dish["counted"], dish["listed"], dish["counted_grams"]), (1, 2, 20))
        self.assertEqual(dish["totals"]["ENERC"], 29.8)
        self.assertEqual(dish["per_100g_counted"]["ENERC"], 149)
        self.assertEqual(dish["ingredients"][1]["skip"], "unresolved_food")
        self.assertFalse(dish["all_quantified"])

    @unittest.skipUnless((ROOT / "data/raw/sr28asc.zip").exists(), "cần USDA SR28")
    def test_seven_reference_foods(self):
        names, foods = load_usda(ROOT / "data/raw/sr28asc.zip", CURATION / "usda_sr28_estimate.csv")
        for name, unit, weight in [("đường", "m", 4.2), ("tỏi", "tép", 3), ("gừng", "m", 2),
                                   ("mè", "M", 9), ("mật ong", "M", 21), ("sữa đặc", "M", 306/16),
                                   ("hành lá", "M", 6)]:
            self.assertEqual(foods[names[name]]["portions"][unit], weight)
