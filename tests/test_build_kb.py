"""Kiểm thử tích hợp trên bản dựng thật build/kb (chạy scripts/build_kb.py trước; bỏ qua nếu chưa có).

Không thay cho test logic trên fixture: số lượng thực tế có thể thiếu quota (BLOCKED) mà test vẫn phải chạy.
"""
import json
import re
import unittest
from pathlib import Path

from case_runner import ROOT

from kb_loader import load_raw
from validate_kb import errors_only, summary, validate

BUILD_KB = ROOT / "build" / "kb"
REPORT = ROOT / "build" / "build_report.json"
OLD_IDS = re.compile(r"\b(user_(minh|lan|huy|quang|an|tam|vy)|food_rice_cooked|dish_rice_chicken|menu_ordinary)\b")


@unittest.skipUnless((BUILD_KB / "facts.json").exists(), "chưa có build/kb (chạy scripts/build_kb.py)")
class BuiltKB(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = load_raw(BUILD_KB)
        cls.text = (BUILD_KB / "facts.json").read_text(encoding="utf-8")

    def test_validator_clean(self):
        errors = errors_only(validate(self.raw))
        self.assertEqual(errors, [], [str(e) for e in errors[:10]])

    def test_no_fixture_or_old_ids(self):
        self.assertNotRegex(self.text, r'"(fx_|u_)[a-z_0-9]+"')
        self.assertIsNone(OLD_IDS.search(self.text))
        self.assertNotIn("source_synthetic", json.dumps(self.raw["facts"]["entities"]["dish"]))

    def test_no_recipe_text_or_html(self):
        for d in self.raw["facts"]["entities"]["dish"]:
            self.assertFalse({"steps", "html", "ingredients_raw"} & set(d), d["id"])
        self.assertNotIn("<li", self.text)

    def test_every_counted_amount_is_positive_grams(self):
        for e in self.raw["facts"]["edges"]:
            if e["relation"] == "uses_ingredient":
                self.assertEqual(e["attributes"]["unit"], "g")
                self.assertGreater(e["attributes"]["amount_g"], 0)

    def test_report_matches_kb(self):
        report = json.loads(REPORT.read_text(encoding="utf-8"))
        self.assertEqual(report["entities"], summary(self.raw)["entities"])
        complete = all(v["missing"] == 0 for v in report["quota"].values())
        self.assertEqual(report["status"] == "PASS", complete and report["validator"]["errors"] == 0)


if __name__ == "__main__":
    unittest.main()
