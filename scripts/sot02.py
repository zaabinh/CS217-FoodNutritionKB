"""SOT02: bảng thành phần thực phẩm SMILING D3.5-a (Việt Nam, 2013), trên 100 g phần ăn được.

Đọc CSV xuất từ sheet `WP3 FCT` của `data/xlsx/nutrition.xlsx`. Mã đọc dạng chuỗi.
Danh mục 16 chỉ số (pipeline mục 2) nằm ở `NUTRIENTS`; ID nội bộ `nutrient_<...>` giữ nghĩa
tương đương với KB cũ để giảm sửa luật.

Không lấp giá trị thiếu, không đổi FIBC (xơ thô) thành xơ tổng, không nhân ENERGY sang kJ.
"""
import csv
import hashlib
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSV_CANDIDATES = [ROOT / "data" / "nutrition_raw.csv", ROOT / "data" / "csv" / "nutrition_raw.csv"]

# (id nội bộ, tagname, English, Tiếng Việt, đơn vị, cột nguồn)
NUTRIENTS = [
    ("nutrient_energy", "ENERC", "Energy", "Năng lượng", "kcal", "ENERGY"),
    ("nutrient_protein", "PROTCNT", "Protein", "Chất đạm", "g", "PROTCNT(g)"),
    ("nutrient_lipid", "FAT", "Fat", "Chất béo", "g", "FAT(g)"),
    ("nutrient_carbohydrate", "CHOCDF", "Carbohydrate", "Carbohydrate", "g", "CHOCDF(g)"),
    ("nutrient_crude_fibre", "FIBC", "Crude fibre", "Chất xơ thô", "g", "FIBC(g)"),
    ("nutrient_calcium", "CA", "Calcium", "Canxi", "mg", "CA(mg)"),
    ("nutrient_iron", "FE", "Iron", "Sắt", "mg", "FE(mg)"),
    ("nutrient_zinc", "ZN", "Zinc", "Kẽm", "mg", "ZN(mg)"),
    ("nutrient_vitamin_a", "VITA_RAE", "Vitamin A", "Vitamin A", "µg RAE", "VITA_RAE(mcg)"),
    ("nutrient_vitamin_b1", "THIA", "Vitamin B1", "Vitamin B1", "mg", "THIA(mg)"),
    ("nutrient_vitamin_b2", "RIBF", "Vitamin B2", "Vitamin B2", "mg", "RIBF(mg)"),
    ("nutrient_vitamin_b3", "NIA", "Vitamin B3", "Vitamin B3", "mg", "NIA(mg)"),
    ("nutrient_vitamin_b6", "VITB6A", "Vitamin B6", "Vitamin B6", "mg", "VITB6A(mg)"),
    ("nutrient_folate", "DFE", "Folate", "Vitamin B9", "µg DFE", "DFE(mcg)"),
    ("nutrient_vitamin_b12", "VITB12", "Vitamin B12", "Vitamin B12", "µg", "VITB12(mcg)"),
    ("nutrient_vitamin_c", "VITC", "Vitamin C", "Vitamin C", "mg", "VITC(mg)"),
]
SOURCE_META = {
    "title": "SMILING D3.5-a, Food composition table for Vietnam",
    "publisher": "National Institute of Nutrition (Vietnam) & Wageningen University",
    "date": "2013-07-18",
    "workbook": "data/xlsx/nutrition.xlsx",
    "sheet": "WP3 FCT",
    "header_row": 2,
    "basis": "100 g edible portion",
    "energy_unit": "kcal (đối chiếu Atwater 4P+9F+4C, pipeline mục 2)",
}


def find_csv():
    """Đường dẫn CSV SOT02 đầu tiên tồn tại, hoặc None (`missing_sot02`)."""
    return next((p for p in CSV_CANDIDATES if p.exists()), None)


def parse_value(s):
    """Chuỗi ô -> float, ô trống -> None (thiếu). Số 0 có trong bảng vẫn là 0.0."""
    s = (s or "").strip()
    return None if s == "" else float(s)


def load_index(path):
    """Đọc CSV -> {'meta', 'nutrients', 'foods': {code: {...}}}.

    Ném ValueError nếu mã trùng hoặc thiếu tên/nhóm. Ghi lệch Atwater > 0.5 kcal vào meta.
    """
    raw = Path(path).read_bytes()
    rows = list(csv.DictReader(raw.decode("utf-8-sig").splitlines()))
    foods, outliers = {}, []
    for r in rows:
        code = r["Code"].strip()
        if code in foods:
            raise ValueError(f"Mã SOT02 trùng: {code}")
        if not (r["FOOD_NAME_LOCAL"].strip() and r["FOOD_NAME_ENGLISH"].strip() and r["FOOD_GROUP"].strip()):
            raise ValueError(f"Mã {code} thiếu tên hoặc nhóm")
        values = {tag: parse_value(r[col]) for _, tag, _, _, _, col in NUTRIENTS}
        p, f, c, e = values["PROTCNT"], values["FAT"], values["CHOCDF"], values["ENERC"]
        if None not in (p, f, c, e) and abs(e - (4 * p + 9 * f + 4 * c)) > 0.5 + 1e-9:
            outliers.append(code)
        foods[code] = {
            "code": code,
            "name_vi": r["FOOD_NAME_LOCAL"].strip(),
            "name_en": r["FOOD_NAME_ENGLISH"].strip(),
            "group": r["FOOD_GROUP"].strip(),
            "sub_group": r["FOOD_SUB_GROUP"].strip(),
            "values": values,
            "raw_extra": {"VITD": parse_value(r.get("VITD(mcg)"))},  # giữ để xem xét sau, không dùng
        }
    coverage = {tag: sum(1 for x in foods.values() if x["values"][tag] is not None) for _, tag, *_ in NUTRIENTS}
    meta = dict(SOURCE_META, csv=str(Path(path).relative_to(ROOT)).replace("\\", "/"),
                sha256=hashlib.sha256(raw).hexdigest(), rows=len(foods), coverage=coverage,
                atwater_outliers=outliers, indexed_at=datetime.now(timezone.utc).date().isoformat())
    return {"meta": meta, "nutrients": [dict(zip(("id", "tagname", "name_en", "name_vi", "unit", "column"), n))
                                        for n in NUTRIENTS], "foods": foods}
