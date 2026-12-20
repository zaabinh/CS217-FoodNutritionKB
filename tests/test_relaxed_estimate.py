import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from estimate_dishes import CURATION, ROOT, amount_grams, estimate, load_usda, load_vdd, nutrient_profile


class EstimateTests(unittest.TestCase):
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

    def test_main_complete_lets_listed_seasonings_through(self):
        def line(pos, name, raw, amounts=(), group=None, kind="line"):
            return {"name": name, "pos": pos, "raw": raw, "amounts": list(amounts), "group": group, "kind": kind}
        tofu = line(0, "Đậu phụ", "Đậu phụ 200g", [{"value": 200, "unit": "g"}])
        local = {"3025": {"values": {"ENERC": 95}}}
        aliases = {"đậu phụ": {"role": "required", "match": "exact", "code": "3025", "edible_as_listed": True},
                   "dầu ăn": {"role": "required", "match": "exact", "code": "6002"},
                   "cà chua": {"role": "required", "match": "exact", "code": "4005"}}
        listed = {"url": "a", "ingredients": [tofu, {**line(1, "Gia vị", "Gia vị: Dầu ăn", group="seasoning_list"),
                                                    "items": ["Dầu ăn"]}]}
        self.assertTrue(estimate(listed, aliases, local, {}, {}, {}, {})["main_complete"])
        single = {"url": "b", "ingredients": [tofu, line(1, "Cà chua", "Cà chua")]}
        dish = estimate(single, aliases, local, {}, {}, {}, {})
        self.assertFalse(dish["main_complete"])
        self.assertEqual(dish["ingredients"][1]["missing_amount_category"], "Dòng đơn khác, không ghi số")

    def test_purchased_grams_use_edible_ratio_once(self):
        recipe = {"url": "e", "ingredients": [{"name": "Cà rốt", "pos": 0, "raw": "Cà rốt 200g",
                                               "amounts": [{"value": 200, "unit": "g"}]}]}
        local = {"4007": {"values": {"ENERC": 39}, "edible_portion_ratio": 0.895}}
        alias = {"cà rốt": {"role": "required", "match": "exact", "code": "4007", "edible_as_listed": False}}
        line = estimate(recipe, alias, local, {}, {}, {}, {})["ingredients"][0]
        self.assertEqual((line["grams"], line["method"]), (179.0, "mass_edible_ratio"))
        alias["cà rốt"]["edible_as_listed"] = True
        self.assertEqual(estimate(recipe, alias, local, {}, {}, {}, {})["ingredients"][0]["grams"], 200)
        alias["cà rốt"]["edible_as_listed"] = False
        recipe["source"] = "vdd_dish"   # ảnh Viện DD ghi gram phần ăn được
        self.assertEqual(estimate(recipe, alias, local, {}, {}, {}, {})["ingredients"][0]["grams"], 200)
        alias["cà rốt"]["mass_factor"] = 0.5   # gram ghi ở trạng thái khác của mã
        line = estimate(recipe, alias, local, {}, {}, {}, {})["ingredients"][0]
        self.assertEqual((line["grams"], line["method"]), (100.0, "mass_factor"))

    def test_vdd_food_second_then_usda_fills_gaps(self):
        import json, tempfile
        raw = {"data": [{"code": "4005", "name_vi": "Cà chua", "energy": 20, "nutrition": []},
                        {"code": "12079", "name_vi": "Kem tươi", "energy": 1, "nutrition": [
                            {"key": "total-lipid-fat", "value": 35.5}, {"key": "calcium", "value": 27}]},
                        {"code": "14057", "name_vi": "Nước đá", "energy": 1, "nutrition": [{"key": "protein", "value": 0}]}]}
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "foods.json"
            path.write_text(json.dumps(raw), encoding="utf-8")
            foods = load_vdd(path, {"4005"})
        self.assertEqual(set(foods), {"12079", "14057"})          # mã trùng bảng 2007 không lấy từ Viện
        self.assertNotIn("ENERC", foods["12079"]["values"])       # 1 kcal với 35,5 g béo = ô trống
        self.assertEqual(foods["14057"]["values"]["ENERC"], 1.0)
        recipe = {"url": "k", "ingredients": [{"name": "Kem tươi", "pos": 0, "raw": "Kem tươi 100g",
                                               "amounts": [{"value": 100, "unit": "g"}]}]}
        sr = {"01053": {"values": {"ENERC": 340, "FAT": 36.0}, "name": "Cream"}}
        line = estimate(recipe, {}, foods, {}, {"kem tươi": "01053"}, sr, {}, {"kem tươi": "12079"})["ingredients"][0]
        self.assertEqual((line["sot02"], line["local_source"], line["usda_nutrients"][:1]), ("12079", "viendinhduong", ["ENERC"]))
        only_vdd = estimate(recipe, {}, foods, {}, {}, {}, {}, {"kem tươi": "12079"})
        self.assertEqual(only_vdd["totals"]["FAT"], 35.5)
        self.assertEqual((only_vdd["ingredients"][0]["role"], only_vdd["main_complete"]), ("required", True))

    def test_component_dish_line_uses_the_dish_ingredients(self):
        local = {"8026": {"values": {"ENERC": 166}}, "6002": {"values": {"ENERC": 897}}}
        alias = {"cá thu": {"role": "required", "match": "exact", "code": "8026", "edible_as_listed": True},
                 "dầu": {"role": "required", "match": "exact", "code": "6002", "edible_as_listed": True}}
        line = lambda name, g: {"name": name, "pos": 0, "raw": f"{name} {g}g", "amounts": [{"value": g, "unit": "g"}]}
        child = estimate({"url": "c", "name": "Cá thu kho", "ingredients": [line("Cá thu", 90), line("Dầu", 10)]},
                         alias, local, {}, {}, {}, {})
        plate = {"url": "p", "name": "Cơm phần", "ingredients": [line("Cá thu kho", 50)]}
        self.assertFalse(estimate(plate, alias, local, {}, {}, {}, {})["main_complete"])
        got = estimate(plate, alias, local, {}, {}, {}, {}, dish_index={"cá thu kho": child})
        row = got["ingredients"][0]
        self.assertTrue(got["main_complete"])
        self.assertEqual((row["method"], row["components"]), ("component_dish", {"8026": 45.0, "6002": 5.0}))
        self.assertAlmostEqual(got["totals"]["ENERC"], 45 * 1.66 + 5 * 8.97)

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


class EstimateToKbTests(unittest.TestCase):
    def test_to_dish_sums_codes_and_maps_skipped_reasons(self):
        from collections import Counter
        from estimate_to_kb import fill_from_usda, to_dish
        x = {"name": "Canh bí", "url": "u", "canonical": "https://x/canh-bi/", "ingredients": [
            {"name": "Bí", "pos": 0, "role": "required", "sot02": "4001", "ndb_no": "11422", "grams": 100.0, "method": "mass"},
            {"name": "Bí", "pos": 1, "role": "required", "sot02": "4001", "ndb_no": None, "grams": 50.0, "method": "mass"},
            {"name": "Sả", "pos": 2, "role": "required", "sot02": None, "ndb_no": "11972", "grams": 10.0,
             "method": "sr28_portion"},
            {"name": "Tỏi băm", "pos": 3, "role": "required", "skip": "shared_ingredients"},
            {"name": "Nấm lạ", "pos": 4, "role": "unknown", "skip": "unresolved_food"}]}
        aliases = {"nấm lạ": {"match": "ambiguous", "allergen_ids": [], "allergen_status": "complete",
                              "diet_compatible": ["diet_vegan"], "diet_status": "complete"}}
        codes = {}
        d = to_dish(x, 2, aliases, codes)
        self.assertEqual(d["ingredients"], {"4001": 150.0, "usda_11972": 10.0})
        self.assertEqual((d["grade"], d["conversion_sources"], d["primary_role"]), ("B", ["source_usda_sr28"], "soup"))
        self.assertEqual([s["reason"] for s in d["skipped_seasonings"]], ["no_amount", "ambiguous_match"])
        self.assertEqual(codes["4001"], Counter({"11422": 1}))
        entry = fill_from_usda({"values": {"ENERC": 12, "VITC": None}, "nc_sources": {}}, "11422",
                               {"11422": {"values": {"ENERC": 20, "VITC": 9}}})
        self.assertEqual((entry["values"], entry["nc_sources"]), ({"ENERC": 12, "VITC": 9},
                                                                  {"VITC": ["source_usda_sr28", "11422:VITC"]}))
