"""Kiểm tra PDF → dữ liệu thô → 16 chất, với số kỳ vọng đối chiếu từ trang gốc."""
import sys
import csv
import json
import importlib.util
import copy
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from extract_vietnam_fct import extract_page
from normalize_vietnam_fct import nutrient_values, parse_number
from validate_nutrition import validate
from merge_aliases import remap


def skip_unless_pinned_pypdf(test):
    """Bố cục glyph phụ thuộc phiên bản pypdf: chỉ kiểm PDF trực tiếp với bản ghim trong requirements-data.txt."""
    pinned = (ROOT / "requirements-data.txt").read_text(encoding="utf-8").split("pypdf==")[1].split()[0]
    if importlib.util.find_spec("pypdf") is None:
        test.skipTest("Cài requirements-data.txt để kiểm PDF")
    import pypdf
    if pypdf.__version__ != pinned:
        test.skipTest(f"pypdf {pypdf.__version__} khác bản ghim {pinned}: cài requirements-data.txt")


class ExtractionTests(unittest.TestCase):
    def test_alias_migration_uses_identity_instead_of_reusing_the_same_code(self):
        old = {"1": {"name_vi": "Đậu phụ", "name_en": "Tofu, raw"}}
        new = {"1": {"name_vi": "Cà rốt", "food_state": "raw"},
               "2": {"name_vi": "Đậu phụ", "food_state": "as_sold"}}
        aliases = {"đậu hũ": {"match": "exact", "code": "1", "candidates": [], "role": "required", "edible_as_listed": True},
                   "đậu chiên": {"match": "state_mismatch", "code": None, "candidates": ["1"], "role": "required"}}
        actual, _ = remap(aliases, old, new)
        self.assertEqual(actual["đậu hũ"]["code"], "2")
        self.assertEqual(actual["đậu hũ"]["role"], "required")
        self.assertEqual(actual["đậu chiên"]["match"], "state_mismatch")
        self.assertEqual(aliases["đậu hũ"]["code"], "1")
        new["3"] = {"name_vi": "Đậu phụ", "food_state": "as_sold"}
        self.assertEqual(remap(aliases, old, new)[0]["đậu hũ"]["match"], "ambiguous")

    def test_validation_rejects_duplicate_code_wrong_unit_and_invalid_refuse(self):
        if not (ROOT / "data/nutrition_raw.csv").exists():
            self.skipTest("Chưa có CSV")
        with (ROOT / "data/nutrition_raw.csv").open(encoding="utf-8-sig", newline="") as stream:
            rows = list(csv.DictReader(stream))
        with (ROOT / "data/nutrient_mapping.csv").open(encoding="utf-8-sig", newline="") as stream:
            mapping = list(csv.DictReader(stream))
        raw = json.loads((ROOT / "data/raw/BangTPthucphamVN.json").read_text(encoding="utf-8"))
        self.assertEqual(validate(rows, mapping, raw)["status"], "PASS")
        changed = copy.deepcopy(rows)
        changed[0]["food_code"] = changed[1]["food_code"]
        changed[2]["refuse_percent"] = "120"
        changed[3]["PROTCNT"] = "NaN"
        changed[4]["food_name_vi"] = ""
        bad_mapping = copy.deepcopy(mapping)
        bad_mapping[0]["target_unit"] = "kJ"
        report = validate(changed, bad_mapping, raw)
        self.assertEqual(report["status"], "FAIL")
        self.assertGreaterEqual(len(report["errors"]), 5)

    def test_definitions_and_missing_values_are_not_silently_equated(self):
        def row(label, value, unit="g"):
            return {"label": label, "value_text": value, "unit": unit, "side": 0, "reference": "1"}
        rows = [row("Glucid (Carbohydrate)", "74.5"), row("Celluloza (Fiber)", "0.6"),
                row("Vitamin A (Retinol)", "12", "μg"), row("Beta-caroten", "120", "μg"),
                row("Alpha-caroten", "24", "μg"), row("Beta-cryptoxanthin", "48", "μg"),
                row("Folat (Folate)", "20", "μg"), row("Vitamin B9 (Folic acid)", "0", "μg")]
        values, _ = nutrient_values(rows)
        self.assertAlmostEqual(values["CHOCDF"], 75.1)
        self.assertEqual(values["VITA_RAE"], 25)
        # Tương đương đã duyệt: FIBC = Celluloza, DFE = Folat (nguyên số, không cộng folic acid).
        self.assertEqual((values["FIBC"], values["DFE"]), (0.6, 20))
        self.assertIsNone(nutrient_values(rows[:-4])[0]["VITA_RAE"])
        self.assertEqual(parse_number("0"), 0)
        self.assertIsNone(parse_number("-"))
        self.assertIsNone(parse_number("Tr"))
        with self.assertRaises(ValueError):
            parse_number("NaN")

    def test_duplicate_overprinted_text_is_not_a_second_nutrient(self):
        skip_unless_pinned_pypdf(self)
        from pypdf import PdfReader
        path = ROOT / "data/raw/BangTPthucphamVN.pdf"
        if not path.exists():
            self.skipTest("PDF nguồn không nằm trong repo")
        page = extract_page(PdfReader(path).pages[14], 15)
        rows = [r for r in page["table"] if "Magnesium" in r["label"]]
        self.assertEqual(len(rows), 1)
        self.assertEqual((rows[0]["value_text"], rows[0]["reference"]), ("17", "2"))

    def test_first_food_keeps_value_separate_from_reference(self):
        skip_unless_pinned_pypdf(self)
        from pypdf import PdfReader
        path = ROOT / "data/raw/BangTPthucphamVN.pdf"
        if not path.exists():
            self.skipTest("PDF nguồn không nằm trong repo")
        page = extract_page(PdfReader(path).pages[13], 14)
        self.assertIn("GẠO NẾP CÁI", page["text_decoded"])
        rows = {r["label"]: r for r in page["table"]}
        vitamin_c = next(r for k, r in rows.items() if "Ascorbic" in k)
        sodium = next(r for k, r in rows.items() if "Sodium" in k)
        self.assertEqual((vitamin_c["value_text"], vitamin_c["reference"]), ("0", "1"))
        self.assertEqual((sodium["value_text"], sodium["reference"]), ("3", "1"))
        b12 = next(r for k, r in rows.items() if "Cyanocobalamine" in k)
        self.assertEqual(b12["unit"], "μg")

    def test_32_visually_checked_foods_match_all_16_nutrients(self):
        path = ROOT / "data/nutrition_raw.csv"
        if not path.exists():
            self.skipTest("Chưa có CSV trích từ PDF")
        with path.open(encoding="utf-8-sig", newline="") as stream:
            rows = {r["food_code"]: r for r in csv.DictReader(stream)}
        checks = json.loads((ROOT / "tests/fixtures/vietnam_fct_visual_checks.json").read_text(encoding="utf-8"))
        for code, page, numbers in checks["rows"]:
            with self.subTest(code=code):
                actual = rows[code]
                self.assertEqual(int(actual["source_page"]), page)
                for tag, number in zip(checks["tags"], numbers):
                    if number is None:
                        self.assertEqual(actual[tag], "", (code, tag))
                    else:
                        self.assertAlmostEqual(float(actual[tag]), number, places=7, msg=f"{code}:{tag}")

    def test_combined_unit_and_number_still_keeps_kilojoules(self):
        skip_unless_pinned_pypdf(self)
        from pypdf import PdfReader
        path = ROOT / "data/raw/BangTPthucphamVN.pdf"
        if not path.exists():
            self.skipTest("Không có PDF nguồn")
        page = extract_page(PdfReader(path).pages[289], 290)
        kj = [r for r in page["table"] if r["unit"] == "KJ"]
        self.assertEqual(len(kj), 1)
        self.assertEqual(kj[0]["value_text"], "3754")


if __name__ == "__main__":
    unittest.main()
