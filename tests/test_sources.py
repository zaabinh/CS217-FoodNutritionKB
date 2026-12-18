"""Kiểm thử nguồn dữ liệu: chỉ mục SOT02 và parser SOT01 (không cần mạng, model hay khóa API)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import sot02  # noqa: E402
from crawl_sot01 import canonical_url, monan_sitemaps, recipe_urls_from_sitemap  # noqa: E402
from recipe_parser import parse_line, parse_recipe  # noqa: E402

HEADER = ("Code,FOOD_NAME_ENGLISH,FOOD_NAME_LOCAL,FOOD_GROUP,FOOD_SUB_GROUP,ENERGY,PROTCNT(g),WATER(g),FAT(g),CHOCDF(g),"
          "FIBC(g),Ash(g),CA(mg),FE(mg),ZN(mg),VITC(mg),THIA(mg),RIBF(mg),NIA(mg),VITB6A(mg),DFE(mcg),VITB12(mcg),"
          "VITA(mcg),VITA_RAE(mcg),VITD(mcg)")
ROW_TOFU = "3025,\"Tofu, raw\",Đậu phụ,\"Legumes,nuts & seeds\",x,95,10.9,83.8,5.4,0.7,0.4,1.3,24,2.2,0.8,0,0.04,0.02,0.2,0.07,15,0,0,0,"
ROW_GAP = "8059,Shrimp flour,Ruốc tôm,\"Meat,fish & eggs\",x,300,40,10,5,10,0,20,,,,0,,,,,,,0,0,"


def write_csv(rows):
    tmp = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8")
    tmp.write("\n".join([HEADER] + rows) + "\n")
    tmp.close()
    return Path(tmp.name)


class Sot02Index(unittest.TestCase):
    def load(self, rows):
        path = write_csv(rows)
        orig = sot02.ROOT
        sot02.ROOT = path.parent  # relative_to cần ROOT là thư mục cha của CSV tạm
        try:
            return sot02.load_index(path)
        finally:
            sot02.ROOT = orig

    def test_codes_are_strings_and_16_tagnames(self):
        idx = self.load([ROW_TOFU])
        self.assertEqual(list(idx["foods"]), ["3025"])
        self.assertEqual(len(idx["nutrients"]), 16)
        self.assertEqual(len({n["tagname"] for n in idx["nutrients"]}), 16)
        self.assertEqual(idx["foods"]["3025"]["values"]["PROTCNT"], 10.9)
        units = {n["tagname"]: n["unit"] for n in idx["nutrients"]}
        self.assertEqual((units["VITA_RAE"], units["DFE"], units["VITB12"]), ("µg RAE", "µg DFE", "µg"))

    def test_blank_is_null_and_zero_stays_zero(self):
        v = self.load([ROW_GAP])["foods"]["8059"]["values"]
        self.assertIsNone(v["CA"])
        self.assertEqual(v["VITC"], 0.0)

    def test_duplicate_code_rejected(self):
        with self.assertRaises(ValueError):
            self.load([ROW_TOFU, ROW_TOFU])

    def test_atwater_check_flags_without_overwriting(self):
        bad = ROW_TOFU.replace(",95,", ",150,")
        idx = self.load([bad])
        self.assertEqual(idx["meta"]["atwater_outliers"], ["3025"])
        self.assertEqual(idx["foods"]["3025"]["values"]["ENERC"], 150.0)

    def test_real_sot02_matches_reviewed_statistics(self):
        """Khi có CSV thật (data/ gitignore): 164 mã, Atwater đạt cả 164 dòng."""
        path = sot02.find_csv()
        if path is None:
            self.skipTest("missing_sot02: data/ không có trong bản sao này")
        idx = sot02.load_index(path)
        self.assertEqual(len(idx["foods"]), 164)
        self.assertEqual(idx["meta"]["atwater_outliers"], [])
        self.assertEqual(idx["meta"]["coverage"]["ENERC"], 164)


class Sitemap(unittest.TestCase):
    INDEX = ('<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
             '<sitemap><loc>https://monngonmoingay.com/post-sitemap.xml</loc></sitemap>'
             '<sitemap><loc>https://monngonmoingay.com/monan-sitemap.xml</loc></sitemap>'
             '<sitemap><loc>https://monngonmoingay.com/monan-sitemap12.xml</loc></sitemap></sitemapindex>')
    URLSET = ('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
              'xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">'
              '<url><loc>https://monngonmoingay.com/mon-an/</loc></url>'
              '<url><loc>https://monngonmoingay.com/banh-mi-xiu-mai-2/</loc>'
              '<image:image><image:loc>https://monngonmoingay.com/a.png</image:loc></image:image></url>'
              '<url><loc>https://other.example/x/</loc></url></urlset>')

    def test_dynamic_sitemap_filter(self):
        self.assertEqual([u.rsplit("/", 1)[1] for u in monan_sitemaps(self.INDEX)],
                         ["monan-sitemap.xml", "monan-sitemap12.xml"])

    def test_only_direct_url_loc_same_host_not_category(self):
        self.assertEqual(recipe_urls_from_sitemap(self.URLSET), ["https://monngonmoingay.com/banh-mi-xiu-mai-2/"])

    def test_canonical_keeps_suffix_drops_query(self):
        self.assertEqual(canonical_url("http://www.monngonmoingay.com/banh-mi-xiu-mai-2?utm=1#x"),
                         "https://monngonmoingay.com/banh-mi-xiu-mai-2/")
        self.assertIsNone(canonical_url("https://example.com/a/"))


class LineParser(unittest.TestCase):
    def test_case_of_spoon_units_is_kept(self):
        r = parse_line("Bột năng 1M + 1m")
        self.assertEqual([(a["value"], a["unit"]) for a in r["amounts"]], [(1.0, "M"), (1.0, "m")])

    def test_fraction_decimal_comma_range_and_size(self):
        self.assertEqual(parse_line("Muối ½m")["amounts"][0]["value"], 0.5)
        self.assertEqual(parse_line("Nước dừa 1,5 lít")["amounts"][0], {"value": 1.5, "value_max": None, "unit": "l"})
        self.assertEqual(parse_line("Cà chua 2-3 trái")["amounts"][0]["value_max"], 3.0)
        r = parse_line("Bánh mì 4 ổ trung bình")
        self.assertEqual((r["name"], r["size"]), ("Bánh mì", "trung bình"))

    def test_group_lines(self):
        self.assertEqual(parse_line("Gia vị: Dầu ăn, muối, đường")["items"], ["Dầu ăn", "muối", "đường"])
        self.assertEqual(parse_line("DỤNG CỤ: khuôn")["group"], "tool")
        self.assertEqual(parse_line("ĂN KÈM: Dưa leo")["group"], "accompaniment")
        self.assertEqual(parse_line("NHÂN")["group"], "header")
        self.assertEqual(parse_line("Muối, nước mắm")["group"], "list")

    def test_tool_note_is_separated(self):
        r = parse_line("Kem whipping (Cần dụng cụ: máy đánh trứng)")
        self.assertEqual((r["name"], r["note"], r["amounts"]), ("Kem whipping", "Cần dụng cụ: máy đánh trứng", []))


class RecipePageTC15(unittest.TestCase):
    """TC15: hai tab trùng, JSON-LD hỏng, sản phẩm ngoài JSON-LD, slug hậu tố; không đếm đôi, không bỏ gia vị."""

    @classmethod
    def setUpClass(cls):
        html = (ROOT / "tests" / "fixtures" / "recipe_min.html").read_text(encoding="utf-8")
        cls.r = parse_recipe(html, "https://monngonmoingay.com/mon-thu-nghiem-2/")

    def test_tabs_merged_not_doubled(self):
        names = [i["name"] for i in self.r["ingredients"]]
        self.assertEqual(names, ["Đậu phụ", "Cà chua", "Đường", "Gia vị", "Hạt nêm Thử Nghiệm®"])

    def test_gram_tab_preferred(self):
        tomato = self.r["ingredients"][1]
        self.assertEqual(tomato["amounts"][0]["unit"], "g")
        self.assertEqual(tomato["alt_tab"]["amounts"][0]["unit"], "quả")

    def test_seasonings_and_product_kept(self):
        self.assertEqual(self.r["ingredients"][3]["items"], ["Muối", "tiêu", "nước mắm"])
        self.assertEqual(self.r["ingredients"][4]["kind"], "product")

    def test_broken_jsonld_falls_back_to_dom(self):
        self.assertIsNotNone(self.r["jsonld_error"])
        self.assertEqual(self.r["servings"], 2)
        self.assertEqual(self.r["name"], "Món thử nghiệm")

    def test_canonical_suffix_and_steps(self):
        self.assertEqual(canonical_url(self.r["canonical"]), "https://monngonmoingay.com/mon-thu-nghiem-2/")
        self.assertIn("Nêm 1/2m muối và 5g đường.", self.r["steps"]["thuchien"])

    def test_record_is_json_serialisable(self):
        json.dumps(self.r, ensure_ascii=False)


if __name__ == "__main__":
    unittest.main()
