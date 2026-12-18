"""Kiểm thử tools/import_dataset.py bằng tệp USDA giả cùng định dạng cột với USDA SR Legacy."""
import contextlib
import copy
import csv
import io
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from case_runner import ROOT

sys.path.insert(0, str(ROOT / "tools"))

import import_dataset as tool  # noqa: E402
from engine import ELIGIBLE, REJECTED, REVIEW, Engine  # noqa: E402
from kb_loader import KnowledgeBase, load_raw, merge_facts  # noqa: E402

NUTRIENTS = {"energy": 1008, "protein": 1003, "lipid": 1004, "carbohydrate": 1005, "fiber": 1079, "calcium": 1087}
USDA_FOODS = {
    900001: ("Sauce, fish, ready-to-serve", (35, 5.06, 0.01, 3.64, 0, 43)),
    900002: ("Rice noodles, cooked", (108, 1.79, 0.2, 24.01, 1, 4)),
    900003: ("Rice noodles, dry", (364, 5.95, 0.56, 80.18, 1.6, 18)),
    900004: ("Beef, round, cooked, dry heat", (180, 29, 6, 0, None, 6)),
}


def base():
    return copy.deepcopy(load_raw(with_dataset=False))


def write_usda(path: Path, foods: dict):
    """foods: {fdc_id: (mô tả, (năng lượng, đạm, béo, bột đường, xơ, canxi))}; None = không có dòng.
    Giá trị có thể là cặp (lượng, mã dòng) khi cần giữ mã dòng cho trước."""
    food_csv, nutrient_csv = io.StringIO(), io.StringIO()
    fw = csv.writer(food_csv, quoting=csv.QUOTE_ALL)
    nw = csv.writer(nutrient_csv, quoting=csv.QUOTE_ALL)
    fw.writerow(["fdc_id", "data_type", "description", "food_category_id", "publication_date"])
    nw.writerow(["id", "fdc_id", "nutrient_id", "amount", "data_points", "derivation_id", "min", "max", "median",
                 "footnote", "min_year_acquired"])
    row = 1
    for fdc, (description, values) in foods.items():
        fw.writerow([fdc, "sr_legacy_food", description, 1, "2019-04-01"])
        for nutrient, value in zip(NUTRIENTS.values(), values):
            record, value = (value[1], value[0]) if isinstance(value, tuple) else (row, value)
            if value is not None:
                nw.writerow([record, fdc, nutrient, value, 1, 1, "", "", "", "", ""])
            row += 1
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("FoodData_Central_sr_legacy_food_csv_2018-04/food.csv", food_csv.getvalue())
        zf.writestr("FoodData_Central_sr_legacy_food_csv_2018-04/food_nutrient.csv", nutrient_csv.getvalue())


def food(**changes):
    item = {"id": "food_fish_sauce", "name": "Nước mắm", "food_state": "ready_to_use", "origin": "seafood",
            "group": "condiments", "fdc_id": 900001, "allergens": ["fish"], "diets": ["ordinary"]}
    item.update(changes)
    return {k: v for k, v in item.items() if v is not ...}


def noodles(**changes):
    return food(**{"id": "food_rice_noodle_cooked", "name": "Bánh phở", "food_state": "cooked", "origin": "plant",
                   "group": "starch", "fdc_id": 900002, "allergens": [],
                   "diets": ["ordinary", "vegetarian", "vegan"], **changes})


def dish(**changes):
    item = {"id": "dish_pho_test", "name": "Phở thử", "servings": 2, "role": "main", "meals": ["breakfast", "lunch"],
            "recipe_url": "https://example.com", "ingredients": [{"food": "food_rice_noodle_cooked", "amount_g": 400},
                                                                 {"food": "food_fish_sauce", "amount_g": 20}]}
    item.update(changes)
    return item


class ImportCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.usda = tool.Usda(Path(cls.tmp.name) / "usda.zip")
        write_usda(cls.usda.path, USDA_FOODS)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_tool(self, foods=None, dishes=None, sources=None):
        raw = base()
        data = {"sources": sources or [], "foods": [noodles(), food()] if foods is None else foods,
                "dishes": [dish()] if dishes is None else dishes, "extract": {}}
        tool.fill_extract(data, KnowledgeBase(raw), self.usda)
        return tool.run_checks(data, raw)

    def assertError(self, text, **kwargs):
        rep, facts, _ = self.run_tool(**kwargs)
        self.assertIsNone(facts)
        self.assertTrue(any(text in e for e in rep.errors), rep.errors)

    def assertReview(self, text, **kwargs):
        rep, facts, _ = self.run_tool(**kwargs)
        self.assertIsNotNone(facts, rep.errors)
        self.assertTrue(any(text in r for r in rep.reviews), rep.reviews)


class ValidData(ImportCase):
    def test_imported_dish_is_reasoned_over_by_existing_rules(self):
        rep, facts, kb = self.run_tool()
        self.assertEqual(rep.errors, [])
        eng = Engine(kb)
        # R03: người thuần chay bị loại vì nước mắm; R06: dinh dưỡng chia theo số khẩu phần
        quang = eng.infer("user_quang")
        self.assertEqual(quang.status("dish_pho_test"), REJECTED)
        self.assertEqual(quang.path("dish_pho_test"), ["food_fish_sauce", "dish_pho_test"])
        minh = eng.infer("user_minh")
        self.assertEqual(minh.status("dish_pho_test"), ELIGIBLE)
        self.assertAlmostEqual(minh.nutrients["dish_pho_test"]["nutrient_energy"], (400 * 1.08 + 20 * 0.35) / 2)

    def test_new_allergen_is_enforced(self):
        _, facts, _ = self.run_tool()
        raw = base()
        raw["facts"] = merge_facts(raw["facts"], facts)
        raw["facts"]["edges"].append({"id": "fact_t", "relation": "allergic_to", "subject_id": "user_minh",
                                      "object_id": "allergen_fish", "attributes": {},
                                      "_meta": {"source_ids": ["source_synthetic"]}})
        res = Engine(KnowledgeBase(raw)).infer("user_minh")
        self.assertEqual(res.status("dish_pho_test"), REJECTED)
        self.assertIn("allergen_match", res.reasons("dish_pho_test"))

    def test_null_allergens_mean_unknown_not_safe(self):
        _, facts, kb = self.run_tool(foods=[noodles(allergens=None), food()])
        self.assertEqual(kb.entity("food_rice_noodle_cooked")["allergen_status"], "unknown")
        self.assertEqual(Engine(kb).infer("user_minh").status("dish_pho_test"), REVIEW)

    def test_missing_usda_value_stays_null(self):
        beef = food(id="food_beef_round", name="Bò", food_state="cooked", origin="meat", group="protein",
                    fdc_id=900004, allergens=[])
        rep, facts, _ = self.run_tool(foods=[beef], dishes=[])
        self.assertEqual(rep.errors, [])          # "dry heat" không bị hiểu là đồ khô
        fiber = next(n for n in facts["entities"]["nutrient_content"] if n["id"] == "nc_beef_round_fiber")
        self.assertEqual((fiber["value"], fiber["status"], fiber["source_record_id"]), (None, "unknown", None))

    def test_other_source_needs_declaration_and_record(self):
        own = food(fdc_id=..., nutrients={"energy": 35, "protein": 5}, source_id="source_vn", source_record="tr. 12")
        self.assertError("source_id", foods=[noodles(), own])
        source = {"id": "source_vn", "title": "Bảng thành phần thực phẩm Việt Nam", "kind": "professional_dataset"}
        _, facts, _ = self.run_tool(foods=[noodles(), own], sources=[source])
        self.assertEqual(facts["sources"], [source])

    def test_output_is_stable_and_round_trips(self):
        first, second = tool.dump_facts(self.run_tool()[1]), tool.dump_facts(self.run_tool()[1])
        self.assertEqual(first, second)
        self.assertEqual(json.loads(first), self.run_tool()[1])

    def test_search_matches_every_word(self):
        self.assertEqual(self.usda.search(["rice", "DRY"]), [(900003, "Rice noodles, dry")])


class DetectsMistakes(ImportCase):
    def test_food_mistakes(self):
        for text, changes in (
            ("bản sống/khô", {"fdc_id": 900003}),
            ("chưa có số liệu cho mã FDC", {"fdc_id": 123}),
            ("đã dùng cho food_rice_cooked", {"fdc_id": 168878}),
            ("trường lạ", {"alergens": []}),
            ("thiếu trường", {"diets": ...}),
            ("allergens có giá trị không hợp lệ", {"allergens": ["gluten"]}),
            ("không thể hợp chế độ chay", {"origin": "seafood"}),
            ("id phải có dạng", {"id": "food_Phở"}),
            ("id đã được dùng", {"id": "food_rice_cooked"}),
            ("cần đúng một trong hai", {"nutrients": {"energy": 1}}),
        ):
            with self.subTest(text):
                self.assertError(text, foods=[noodles(**changes), food()], dishes=[])

    def test_dish_mistakes(self):
        rice = {"food": "food_rice_cooked", "amount_g": 100}
        for text, changes in (
            ("không có trong KB", {"ingredients": [{"food": "food_ghost", "amount_g": 1}]}),
            ("phải là số lớn hơn 0", {"ingredients": [{"food": "food_rice_cooked", "amount_g": 0}]}),
            ("bị ghi hai lần", {"ingredients": [rice, rice]}),
            ("meals có giá trị không hợp lệ", {"meals": ["brunch"]}),
            ("role=", {"role": "chính"}),
            ("servings phải là số nguyên", {"servings": 1.5}),
        ):
            with self.subTest(text):
                self.assertError(text, dishes=[dish(**changes)])

    def test_suspicious_values_are_flagged_not_blocked(self):
        self.assertReview("allergens không có allergen_fish", foods=[noodles(), food(allergens=[])])
        self.assertReview("kcal, ngoài khoảng", dishes=[dish(ingredients=[{"food": "food_rice_cooked", "amount_g": 5000}])])
        self.assertReview("dùng đúng các nguyên liệu như", dishes=[dish(), dish(id="dish_pho_two", name="Phở hai")])
        self.assertReview("chưa dùng trong món nào", dishes=[dish(ingredients=[{"food": "food_fish_sauce", "amount_g": 250}])])


class RepositoryData(unittest.TestCase):
    def test_comparison_with_existing_foods(self):
        """Tệp USDA giả dựng từ số liệu có sẵn trong KB phải khớp toàn bộ; đổi một số thì phải phát hiện."""
        kb = KnowledgeBase(base())
        foods = {f["_meta"]["fdc_id"]: (f["name"], tuple(
            (c["value"], c["source_record_id"]) for c in (kb.nutrient_content(f["id"], f"nutrient_{n}")
                                                          for n in NUTRIENTS))) for f in kb.items("food")}
        with tempfile.TemporaryDirectory() as tmp:
            usda = tool.Usda(Path(tmp) / "usda.zip")
            write_usda(usda.path, foods)
            self.assertEqual(tool.compare_base(kb, usda), (180, 180, []))
            kb.nutrient_content("food_rice_cooked", "nutrient_energy")["value"] = 131
            self.assertEqual(tool.compare_base(kb, usda)[0], 179)

    def test_dataset_file_is_generated_from_data(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            code = tool.main(["check", "--sync"])
        self.assertEqual(code, 0, out.getvalue())

    def test_existing_meals_only_use_suitable_dishes(self):
        kb = KnowledgeBase(load_raw())
        for meal in kb.items("meal"):
            for e in kb.objects("contains_dish", meal["id"]):
                self.assertIsNotNone(kb.edge("suitable_for", e["object_id"], f"slot_{meal['meal_type']}"),
                                     f"{meal['id']} dùng {e['object_id']}")


if __name__ == "__main__":
    unittest.main()
