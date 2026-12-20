"""Kiểm thử phần nhập bộ món: tệp sinh ra đúng với dữ liệu gốc, không sót dị nguyên, và báo lỗi khi dữ liệu thiếu.

Kỳ vọng tính thẳng từ data/*.json, không dùng lại kết quả của tools/import_dataset.py.
"""
import copy
import json
import re
import statistics
import sys
import unittest

from case_runner import ROOT

sys.path.insert(0, str(ROOT / "tools"))

import import_dataset as tool  # noqa: E402
from kb_loader import KnowledgeBase, load_raw  # noqa: E402
from services.advisor import Advisor  # noqa: E402

DATA = tool.load_data()
HAND = load_raw(with_dataset=False)
KB = KnowledgeBase(load_raw())
FACTS = json.loads((ROOT / "kb" / tool.DATASET_FILE).read_text(encoding="utf-8"))
ORIGINAL = {d["id"]: d for d in DATA["dishes"]}

# Dị nguyên chắc chắn có trong một dòng nguyên liệu của trang gốc, viết riêng ở đây để đối chiếu với foods.json.
# Hạt nêm có sáu chất theo khuyến cáo trên nhãn Aji-ngon.
SURE = {"egg": r"mayonn?aise|\btrứng (?!cá)|hạt nêm", "soy": r"nước tương|đậu hũ|mayonnaise|hạt nêm",
        "wheat": r"nước tương|bột xù|bột mì|bột chiên|bột tẩm|hạt nêm", "fish": r"nước mắm|\bcá (?!chua|rốt|tím)|\blươn\b|hạt nêm",
        "shellfish": r"\btôm\b|\bcua\b|mắm ruốc|mắm tôm|bánh phồng tôm|hạt nêm", "milk": r"phô mai|bơ lạt|sữa (đặc|bột|chua)|hạt nêm",
        "peanut": r"đậu phộng|\blạc\b", "sesame": r"\bmè\b|\bvừng\b"}


# Gợi ý món ăn cùng ghi lẫn trong dòng gia vị của trang gốc, không phải nguyên liệu.
SERVED_WITH = r"tráng miệng|^canh |^bữa trưa|^mướp xào đậu phộng|^cà pháo mắm tôm|^dùng kèm|^bánh mì$"


def convert(**changes):
    """Chạy công cụ trên dữ liệu đã sửa; trả về (facts, report)."""
    data, report = copy.deepcopy(DATA), tool.Report()
    for key, edit in changes.items():
        edit(data[key])
    return tool.convert(data, HAND, report), report


def find(dishes, dish_id):
    return next(d for d in dishes if d["id"] == dish_id)


def allergens_of(dish):
    return {a["object_id"].removeprefix("allergen_") for e in KB.objects("uses_ingredient", dish)
            for a in KB.objects("contains_allergen", e["object_id"])}


def cell(food, nutrient):
    return next(KB.entities[e["object_id"]] for e in KB.objects("has_nutrient_content", food)
                if KB.objects("measures_nutrient", e["object_id"])[0]["object_id"] == f"nutrient_{nutrient}")


class Generated(unittest.TestCase):
    def test_file_matches_its_inputs(self):
        """Sửa data/*.json mà quên chạy build thì test này báo."""
        facts, report = convert()
        self.assertEqual(report.errors, [])
        self.assertEqual(tool.dump(facts), (ROOT / "kb" / tool.DATASET_FILE).read_text(encoding="utf-8"),
                         "chạy: python tools/import_dataset.py build")

    def test_every_dish_is_kept_or_dropped_with_a_reason(self):
        kept = {d["id"] for d in FACTS["entities"]["dish"]}
        self.assertEqual(kept | set(DATA["drop"]), set(ORIGINAL))
        self.assertFalse(kept & set(DATA["drop"]))
        self.assertTrue(all(DATA["drop"].values()))

    def test_measured_amounts_are_copied_unchanged(self):
        for dish_id in {d["id"] for d in FACTS["entities"]["dish"]} - set(DATA["changes"]):
            grams = {e["object_id"]: e["attributes"]["amount_g"] for e in KB.objects("uses_ingredient", dish_id)}
            for code, g in ORIGINAL[dish_id]["ingredients"].items():
                code = DATA["same_food"].get(code, code)
                self.assertAlmostEqual(grams[tool.food_id(code)], g, places=3, msg=f"{dish_id} {code}")

    def test_assumed_amounts_are_marked_as_design(self):
        """Lượng do nhóm giả định không được ghi nguồn là trang công thức."""
        for dish in FACTS["entities"]["dish"]:
            measured = {tool.food_id(c) for c in ORIGINAL[dish["id"]]["ingredients"]}
            for e in KB.objects("uses_ingredient", dish["id"]):
                if e["_meta"]["source_ids"] == ["source_design"]:
                    self.assertNotIn(e["object_id"], measured)
                    self.assertIn(KB.name(e["object_id"]), dish["note"])

    def test_every_dish_links_to_its_recipe(self):
        pages = {"source_monngonmoingay": "https://monngonmoingay.com/", "source_nin_dishes": "https://viendinhduong.vn/"}
        used = set()
        for dish in FACTS["entities"]["dish"]:
            source = dish["_meta"]["source_ids"][0]
            used.add(source)
            self.assertTrue(dish["recipe_url"].startswith(pages[source]), dish["id"])
        self.assertEqual(used, set(pages))

    def test_names_are_unique_and_written_the_same_way(self):
        names = [d["name"] for d in KB.items("dish")]
        self.assertEqual(len({n.lower() for n in names}), len(names))
        for name in names:
            self.assertTrue(name[0].isupper() and not name.isupper(), name)
            self.assertIsNone(re.search(r"\b(lợn|mỳ|lạc|vừng|ngô|đậu phụ|dưa chuột)\b", name, re.I), name)
        self.assertIn("Tôm thịt xào mắm ruốc", names)                          # ruốc ở đây là mắm, không đổi thành chà bông

    def test_energy_agrees_with_the_printed_table(self):
        """Món của Viện Dinh dưỡng có in sẵn năng lượng một suất: số hệ thống tính không được lệch quá mức cho phép."""
        ratios = []
        for dish in tool.build_dishes(DATA, tool.Report()):
            if dish["printed_kcal"]:
                served = KB.attr(dish["id"], "servings")
                energy = sum(e["attributes"]["amount_g"] / served * cell(e["object_id"], "energy")["value"] / 100
                             for e in KB.objects("uses_ingredient", dish["id"]))
                ratios.append(energy / dish["printed_kcal"])
                self.assertTrue(tool.PRINTED_RATIO[0] <= ratios[-1] <= tool.PRINTED_RATIO[1], dish["name"])
        self.assertGreater(len(ratios), 150)
        self.assertAlmostEqual(statistics.median(ratios), 1, delta=0.03)


class AllergenSafety(unittest.TestCase):
    def test_no_allergen_of_the_recipe_is_lost(self):
        """Mọi dòng của trang gốc, kể cả dòng không ghi lượng, đều để lại dị nguyên của nó trong món."""
        checked = 0
        for dish in FACTS["entities"]["dish"]:
            lines = [x["name"] for x in ORIGINAL[dish["id"]]["skipped_seasonings"]]
            replaced = DATA["changes"].get(dish["id"], {}).get("replace", {})
            codes = [DATA["same_food"].get(c, c) for c in ORIGINAL[dish["id"]]["ingredients"]]
            lines += [DATA["foods"][c]["name"] for c in codes if c not in replaced]
            for line in lines:
                if re.search(SERVED_WITH, line, re.I):
                    continue
                for allergen, pattern in SURE.items():
                    if re.search(pattern, line, re.I):
                        checked += 1
                        self.assertIn(allergen, allergens_of(dish["id"]), f"{dish['name']}: {line}")
        self.assertGreater(checked, 400)

    def test_original_labels_agree_with_ours(self):
        """Dị nguyên bạn làm dữ liệu gán cho từng dòng phải nằm trong dị nguyên của món."""
        for dish in FACTS["entities"]["dish"]:
            for line in ORIGINAL[dish["id"]]["skipped_seasonings"]:
                if line["allergen_status"] == "complete" and not re.search(SERVED_WITH, line["name"], re.I):
                    given = {a.removeprefix("allergen_") for a in line["allergen_ids"]}
                    self.assertLessEqual(given, allergens_of(dish["id"]), f"{dish['name']}: {line['name']}")

    def test_allergic_users_still_get_three_menus(self):
        """Chặn chặt theo nhãn nhưng mỗi dị ứng đơn lẻ vẫn lập được thực đơn."""
        advisor = Advisor(KB)
        for allergen in KB.items("allergen"):
            result = advisor.consult({"age": 21, "sex": "male", "activity": "moderate", "diet": "ordinary", "avoid": [],
                                      "allergies": [allergen["id"]]}).plan()
            self.assertEqual((result["status"], len(result["plans"])), ("ok", 3), allergen["name"])

    def test_seafood_and_meat_are_never_vegetarian(self):
        for food in KB.items("food"):
            diets = {e["object_id"] for e in KB.objects("compatible_with_diet", food["id"])}
            if food["origin"] in ("meat", "seafood"):
                self.assertFalse(diets & {"diet_vegetarian", "diet_vegan"}, food["name"])
            if food["origin"] in ("egg", "dairy"):
                self.assertNotIn("diet_vegan", diets, food["name"])

    def test_labelled_products_match_their_labels(self):
        """Chép tay từ ảnh nhãn. Gluten được xếp vào lúa mì; sulfit không nằm trong 9 nhóm của CSTT."""
        labels = {"Hạt nêm": {"wheat", "shellfish", "egg", "fish", "soy", "milk"}, "Bột tẩm khô chiên giòn": {"wheat"},
                  "Bột chiên giòn": {"wheat", "milk"}, "Gia vị lẩu Thái": {"shellfish", "milk", "fish", "soy", "peanut"}}
        for name, expected in labels.items():
            food = next(f for f in KB.items("food") if f["name"] == name)
            found = KB.objects("contains_allergen", food["id"])
            self.assertEqual(food["allergen_status"], "complete", name)
            self.assertEqual({e["object_id"].removeprefix("allergen_") for e in found}, expected, name)
            self.assertTrue(all(e["_meta"]["source_ids"][0].startswith("source_label_") for e in found), name)

    def test_packaged_mixes_without_a_label_are_not_declared_safe(self):
        for name in ("Dầu hào", "Sa tế", "Bột canh", "Tương đen", "Gia vị nêm sẵn", "Xúc xích", "Pa tê"):
            food = next(f for f in KB.items("food") if f["name"] == name)
            self.assertEqual(food["allergen_status"], "unknown", name)


class Nutrition(unittest.TestCase):
    def test_values_come_from_the_source_tables(self):
        for code, nutrient, tag in (("4007", "energy", "ENERC"), ("7013", "protein", "PROTCNT"), ("1004", "carbohydrate", "CHOCDF")):
            self.assertEqual(cell(tool.food_id(code), nutrient)["value"], DATA["values"][code]["values"][tag])
        carrot = cell("food_vn_4007", "fiber")
        self.assertEqual((carrot["value"], carrot["source_id"], carrot["source_record_id"]), (2.8, "source_usda_sr28", "11124:291"))

    def test_crude_fiber_is_not_used_as_total_fiber(self):
        for code, food in DATA["foods"].items():
            fid = tool.food_id(code)
            if fid in KB.entities and food["origin"] == "plant" and food.get("sr28") and code in DATA["values"]:
                self.assertEqual(cell(fid, "fiber")["value"], DATA["sr28"][food["sr28"]]["fiber"], food["name"])

    def test_missing_value_stays_unknown(self):
        missing = cell("food_vn_4079", "fiber")                              # rau má không có trong USDA
        self.assertEqual((missing["value"], missing["status"], missing["source_record_id"]), (None, "unknown", None))

    def test_blank_fat_of_vegetables_is_consistent_with_energy(self):
        values = DATA["values"]["1020"]["values"]                              # bún: bảng 2007 để trống chất béo
        self.assertIsNone(values["FAT"])
        self.assertLess(cell("food_vn_1020", "lipid")["value"], 0.5)


class Detects(unittest.TestCase):
    def assertReports(self, text, report):
        self.assertTrue(any(text in e for e in report.errors), report.errors)

    def test_unknown_ingredient_gets_a_line_to_fill_in(self):
        _, report = convert(foods=lambda foods: foods.pop("8011"))
        self.assertReports('"8011": {"name": "Cá hồi"', report)
        self.assertReports('"allergens": ["fish"]', report)

    def test_unmeasured_line_without_a_decision(self):
        def add(dishes):
            find(dishes, "dish_ga_ram_gung")["skipped_seasonings"].append({"name": "Nước cốt dừa"})
        _, report = convert(dishes=add)
        self.assertReports("'Nước cốt dừa' không có lượng và chưa có quyết định", report)

    def test_ignoring_a_line_that_may_hold_an_allergen(self):
        def add(dishes):
            find(dishes, "dish_ga_ram_gung")["skipped_seasonings"].append({"name": "Hạnh nhân rim đường"})       # khớp dòng bỏ qua "đường"
        _, report = convert(dishes=add)
        self.assertReports("đang bị bỏ qua nhưng có thể chứa tree_nut", report)

    def test_energy_far_from_the_printed_table(self):
        """Lỗi thật của dữ liệu: cháo trắng bị đổi ra gạo theo hệ số của cơm."""
        _, report = convert(changes=lambda changes: changes["dish_gia_tri_dinh_duong_mon_an_sff_211023"].pop("set_g"))
        self.assertReports("Cháo ếch: tính ra 1325 kcal nhưng bảng của Viện Dinh dưỡng in 572 kcal", report)

    def test_two_dishes_with_one_name(self):
        _, report = convert(changes=lambda changes: changes["dish_com_tom_trung_muoi"].update(name="Phở gà"))
        self.assertReports("phở gà: có 2 món cùng tên", report)

    def test_dish_name_mentions_an_ingredient_that_is_missing(self):
        _, report = convert(changes=lambda changes: changes["dish_khoai_tay_nuong_pho_mai_2"].pop("add"))
        self.assertReports("tên món gợi ý milk nhưng nguyên liệu không có", report)

    def test_ingredient_name_contradicts_its_allergens(self):
        _, report = convert(foods=lambda foods: foods["8051"].update(allergens=[]))
        self.assertReports("tên gợi ý shellfish nhưng chưa khai trong allergens", report)

    def test_misspelled_decision(self):
        _, report = convert(changes=lambda changes: changes["dish_banh_he"].update(roles="side"))
        self.assertReports("dish_banh_he có mục lạ ['roles']", report)

    def test_unknown_role(self):
        _, report = convert(dishes=lambda dishes: find(dishes, "dish_ga_ram_gung").update(primary_role="snack"))
        self.assertReports("vai trò 'snack' chưa có trong decisions.roles", report)

    def test_suspicious_amounts_are_only_reminders(self):
        def pour(dishes):
            find(dishes, "dish_ga_ram_gung")["ingredients"]["6002"] = 300
        _, report = convert(dishes=pour)
        self.assertEqual(report.errors, [])
        self.assertTrue(any("Gà ram gừng: nhiều dầu" in r for r in report.reviews), report.reviews)

    def test_new_dish_from_known_ingredients_needs_no_other_change(self):
        def add(dishes):
            dishes.append({**copy.deepcopy(ORIGINAL["dish_ga_ram_gung"]), "id": "dish_moi", "name": "Đĩa rau muống",
                           "ingredients": {"4083": 400}, "skipped_seasonings": [{"name": "Muối"}], "primary_role": "vegetable_dish"})
        facts, report = convert(dishes=add)
        self.assertEqual(report.errors, [])
        self.assertIn("Đĩa rau muống", {d["name"] for d in facts["entities"]["dish"]})


if __name__ == "__main__":
    unittest.main()
