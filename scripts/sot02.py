"""SOT02: Bảng thành phần thực phẩm Việt Nam 2007, trên 100 g phần ăn được.

Đọc duy nhất data/nutrition_raw.csv được chuẩn hóa từ PDF. Mã đọc dạng chuỗi.
Danh mục 16 chỉ số (pipeline mục 2) nằm ở `NUTRIENTS`; ID nội bộ `nutrient_<...>` giữ nghĩa
tương đương với KB cũ để giảm sửa luật.

Không lấp giá trị thiếu; xem nutrient_mapping.csv cho các định nghĩa chưa xác minh.
"""
import csv
import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSV_CANDIDATES = [ROOT / "data" / "nutrition_raw.csv"]

# (id nội bộ, tagname, English, Tiếng Việt, đơn vị, cột nguồn)
NUTRIENTS = [
    ("nutrient_energy", "ENERC", "Energy", "Năng lượng", "kcal", "ENERC"),
    ("nutrient_protein", "PROTCNT", "Protein", "Chất đạm", "g", "PROTCNT"),
    ("nutrient_lipid", "FAT", "Fat", "Chất béo", "g", "FAT"),
    ("nutrient_carbohydrate", "CHOCDF", "Carbohydrate", "Carbohydrate", "g", "CHOCDF"),
    ("nutrient_crude_fibre", "FIBC", "Crude fibre", "Chất xơ thô", "g", "FIBC"),
    ("nutrient_calcium", "CA", "Calcium", "Canxi", "mg", "CA"),
    ("nutrient_iron", "FE", "Iron", "Sắt", "mg", "FE"),
    ("nutrient_zinc", "ZN", "Zinc", "Kẽm", "mg", "ZN"),
    ("nutrient_vitamin_a", "VITA_RAE", "Vitamin A", "Vitamin A", "µg RAE", "VITA_RAE"),
    ("nutrient_vitamin_b1", "THIA", "Vitamin B1", "Vitamin B1", "mg", "THIA"),
    ("nutrient_vitamin_b2", "RIBF", "Vitamin B2", "Vitamin B2", "mg", "RIBF"),
    ("nutrient_vitamin_b3", "NIA", "Vitamin B3", "Vitamin B3", "mg", "NIA"),
    ("nutrient_vitamin_b6", "VITB6A", "Vitamin B6", "Vitamin B6", "mg", "VITB6A"),
    ("nutrient_folate", "DFE", "Folate", "Vitamin B9", "µg DFE", "DFE"),
    ("nutrient_vitamin_b12", "VITB12", "Vitamin B12", "Vitamin B12", "µg", "VITB12"),
    ("nutrient_vitamin_c", "VITC", "Vitamin C", "Vitamin C", "mg", "VITC"),
]
SOURCE_META = {
    "title": "Bảng thành phần thực phẩm Việt Nam 2007",
    "publisher": "Viện Dinh dưỡng, Bộ Y tế; NXB Y học",
    "date": "2007",
    "pdf": "data/raw/BangTPthucphamVN.pdf",
    "basis": "100 g edible portion",
    "energy_unit": "kcal, dòng KCal trong PDF (không ghi đè sai lệch Atwater)",
}
# Ánh xạ 14 nhóm nguồn vào catalog sẵn có; giữ tên nhóm gốc trong mỗi entry.
GROUPS = {1: "Grains & grain products", 2: "Starchy roots & other starchy plant foods",
          3: "Legumes,nuts & seeds", 4: "Vegetables", 5: "Fruits", 6: "Added fats",
          7: "Meat,fish & eggs", 8: "Meat,fish & eggs", 9: "Meat,fish & eggs", 10: "Dairy products",
          11: "Canned foods", 12: "Sweetened snacks & desserts", 13: "Condiments", 14: "Beverages"}


def find_csv():
    """Đường dẫn CSV SOT02 đầu tiên tồn tại, hoặc None (`missing_sot02`)."""
    return next((p for p in CSV_CANDIDATES if p.exists()), None)


def parse_value(s):
    """Chuỗi ô -> float, ô trống -> None (thiếu). Số 0 có trong bảng vẫn là 0.0."""
    s = (s or "").strip()
    if s == "":
        return None
    value = float(s)
    if not math.isfinite(value) or value < 0:
        raise ValueError(f"Hàm lượng không hợp lệ: {s}")
    return value


def load_index(path):
    """Đọc CSV -> {'meta', 'nutrients', 'foods': {code: {...}}}.

    Ném ValueError nếu mã trùng, metadata/schema sai. Số liệu cũ không được dùng dự phòng.
    """
    raw = Path(path).read_bytes()
    rows = list(csv.DictReader(raw.decode("utf-8-sig").splitlines()))
    foods = {}
    for r in rows:
        code = r["food_code"].strip()
        if code in foods:
            raise ValueError(f"Mã SOT02 trùng: {code}")
        if not (r["food_name_vi"].strip() and r["food_group"].strip()) or r["source_id"] != "source_sot02":
            raise ValueError(f"Mã {code} thiếu tên hoặc nhóm")
        values = {tag: parse_value(r[col]) for _, tag, _, _, _, col in NUTRIENTS}
        group_number = int(r["food_group"].split(" - ")[0])
        foods[code] = {
            "code": code,
            "name_vi": r["food_name_vi"].strip(),
            "name_en": r["food_name_en"].strip(),
            "group": GROUPS[group_number],
            "sub_group": r["food_group"],
            "source_group": group_number,
            "food_state": r["food_state"],
            "refuse_percent": parse_value(r["refuse_percent"]),
            "edible_portion_ratio": parse_value(r["edible_portion_ratio"]),
            "source_page": int(r["source_page"]),
            "source_edition": "vietnam_fct_2007",
            "values": values,
            "raw_extra": {"file": "data/nutrition_extra.csv"},
        }
    coverage = {tag: sum(1 for x in foods.values() if x["values"][tag] is not None) for _, tag, *_ in NUTRIENTS}
    validation_path = ROOT / "build/nutrition_validation.json"
    validation = json.loads(validation_path.read_text(encoding="utf-8")) if validation_path.exists() else {}
    outliers = [w["code"] for w in validation.get("warnings", []) if w["kind"] == "atwater"] \
        if validation.get("csv_sha256") == hashlib.sha256(raw).hexdigest() else []
    meta = dict(SOURCE_META, csv=str(Path(path).relative_to(ROOT)).replace("\\", "/"),
                sha256=hashlib.sha256(raw).hexdigest(), rows=len(foods), coverage=coverage,
                atwater_outliers=outliers, indexed_at=datetime.now(timezone.utc).date().isoformat())
    return {"meta": meta, "nutrients": [dict(zip(("id", "tagname", "name_en", "name_vi", "unit", "column"), n))
                                        for n in NUTRIENTS], "foods": foods}
