"""Kiểm thử phần thuần của điều phối pipeline, hàng đợi duyệt và crawler (không cần mạng)."""
import csv
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import review_queue  # noqa: E402
from crawl_sot01 import add_urls  # noqa: E402
from crawl_vdd import fetch_all  # noqa: E402
from export_references import dish_rows  # noqa: E402
from review_queue import DECISION, merge_decisions, unit_blockers, unresolved_names  # noqa: E402
from run_pipeline import ORDER, STEPS, expand  # noqa: E402

D = DECISION


class RunPipelineTests(unittest.TestCase):
    def test_stage_expansion(self):
        self.assertEqual(expand("all"), ["prepare", "curate", "compute", "kb"])
        self.assertEqual(expand("fetch"), ["fetch"])
        self.assertEqual(expand("all", "compute"), ["compute", "kb"])
        self.assertEqual(expand("all", "fetch"), ORDER)
        self.assertEqual(set(STEPS), set(ORDER))
        for steps in STEPS.values():
            for argv in steps:
                self.assertTrue((Path(review_queue.__file__).parent / argv[0]).exists(), argv)

    def test_estimate_runs_after_strict_dishes(self):
        names = [argv[0] for argv in STEPS["compute"]]
        self.assertLess(names.index("build_dishes.py"), names.index("estimate_dishes.py"))


class CrawlTests(unittest.TestCase):
    def test_add_urls_normalizes_and_merges(self):
        urls, given = add_urls(["https://monngonmoingay.com/b/"],
                               ["http://www.monngonmoingay.com/a?x=1#y", "https://monngonmoingay.com/a/",
                                "https://monngonmoingay.com/b"])
        self.assertEqual(given, ["https://monngonmoingay.com/a/", "https://monngonmoingay.com/b/"])
        self.assertEqual(urls, ["https://monngonmoingay.com/a/", "https://monngonmoingay.com/b/"])

    def test_add_urls_rejects_other_pages(self):
        for bad in ["https://example.com/a/", "https://monngonmoingay.com/", "https://monngonmoingay.com/mon-an/canh/"]:
            with self.assertRaises(ValueError):
                add_urls([], [bad])

    def test_vdd_pages_until_total(self):
        calls = []

        def get(url):
            calls.append(url)
            page = int(url.split("page=")[1].split("&")[0])
            return {"total": 250, "data": list(range(100 if page < 3 else 50))}

        total, data = fetch_all("u", get)
        self.assertEqual((total, len(data), len(calls)), (250, 250, 3))
        self.assertIn("pageSize=100", calls[0])


class ReviewQueueTests(unittest.TestCase):
    def test_decisions_kept_by_key_and_stale_counted(self):
        old = [{D: "accept", "key": "a"}, {D: "", "key": "b"}, {D: "reject", "key": "gone"}]
        rows, dropped = merge_decisions([{"key": "a"}, {"key": "b"}, {"key": "c"}], old, "key")
        self.assertEqual([r[D] for r in rows], ["accept", "", ""])
        self.assertEqual(dropped, 1)

    def test_write_queue_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            orig, review_queue.OUT = review_queue.OUT, Path(tmp)
            try:
                review_queue.write_queue("q.csv", ["url", "n"], [{"url": "u1", "n": 1}, {"url": "u2", "n": 2}], "url")
                path = Path(tmp) / "q.csv"
                rows = review_queue.read_csv(path)
                rows[1][D] = "accept"
                with path.open("w", encoding="utf-8-sig", newline="") as f:
                    w = csv.DictWriter(f, [D, "url", "n"])
                    w.writeheader()
                    w.writerows(rows)
                review_queue.write_queue("q.csv", ["url", "n"], [{"url": "u2", "n": 3}, {"url": "u3", "n": 4}], "url")
                rows = review_queue.read_csv(path)
            finally:
                review_queue.OUT = orig
        self.assertEqual(list(rows[0]), [D, "url", "n"])
        self.assertEqual([(r["url"], r[D], r["n"]) for r in rows], [("u2", "accept", "3"), ("u3", "", "4")])

    def test_blockers_from_estimate_rows(self):
        def line(name, skip, sot02=None, ndb=None, units=None, role="required"):
            r = {"name": name, "raw": name + " 1", "role": role, "skip": skip, "sot02": sot02, "ndb_no": ndb,
                 "usda_name": "Lemon grass" if ndb else None}
            return {**r, "units": units} if units else r

        dishes = [{"url": "u1", "ingredients": [line("Ớt", "unknown_unit", "4061", units=["trái"]),
                                                line("Sả", "unknown_unit", ndb="11972", units=["g", "cây"]),
                                                line("Nấm lạ", "unresolved_food"), line("Lá lạ", "unknown_unit", units=["lá"]),
                                                line("Gia vị lạ", "unresolved_food", role="seasoning")]},
                  {"url": "u2", "ingredients": [line("ớt", "unknown_unit", "4061", units=["trái"])]}]
        blockers = unit_blockers(dishes, {"4061": {"name_vi": "ỚT ĐỎ TO"}})
        self.assertEqual([(b["key"], b["lines"], b["dishes"], b["name_vi"]) for b in blockers],
                         [("4061|trái", 2, 2, "ỚT ĐỎ TO"), ("usda_11972|cây", 1, 1, "Lemon grass")])
        names = unresolved_names(dishes, {"nấm lạ": {"match": "ambiguous", "candidates": ["1", "2"]}})
        self.assertEqual([(n["key"], n["alias_match"], n["alias_candidates"]) for n in names],
                         [("lá lạ", "", ""), ("nấm lạ", "ambiguous", "1 2")])


class ReferenceTests(unittest.TestCase):
    def test_dish_columns_keep_units_apart(self):
        dishes = [{"code": "V1", "name_vi": "Món", "category_id": "c",
                   "nutritional_components": [{"key": "xo", "unit_name": "g", "amount": 1},
                                              {"key": "xo", "unit_name": "mg", "amount": 2}]}]
        cols, rows = dish_rows(dishes, [{"_id": "c", "name": "Nhóm"}])
        self.assertEqual(cols, ["xo (g)", "xo (mg)"])
        self.assertEqual((rows[0]["category_name"], rows[0]["xo (g)"], rows[0]["xo (mg)"]), ("Nhóm", 1, 2))


if __name__ == "__main__":
    unittest.main()
