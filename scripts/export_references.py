"""Xuất hai bảng tham chiếu dinh dưỡng (P1) ra CSV để tra cứu và đối chiếu; không phải đầu vào của bước tính.

Ví dụ:
    python scripts/export_references.py

Đầu vào: build/sot02_index.json (prepare_data.py), data/raw/viendinhduong/{foods,dishes,food_categories}.json
         (crawl_vdd.py), data/raw/sr28asc.zip + curation/usda_sr28_estimate.csv.
Đầu ra:  build/reference/foods.csv     một dòng/thực phẩm trên 100 g phần ăn được: mọi mã BTP 2007
                                       (source vietnam_fct_2007), mã mới của CSDL Viện không có trong bảng 2007
                                       (viendinhduong), mọi bản ghi USDA SR28 trong bảng đối chiếu (usda_sr28,
                                       code usda_<NDB>); cột code, source, name_vi, name_en và 16 chỉ số; ô trống = thiếu.
         build/reference/vdd_dishes.csv 1092 món của Viện, dinh dưỡng theo khẩu phần như API ghi; mỗi chỉ số một
                                       cột "<key> (<đơn vị>)". Chỉ để đối chiếu, không dùng tính món.
Mã thoát: 0; 3 thiếu build/sot02_index.json.
"""
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_dishes import BUILD, CURATION, ROOT  # noqa: E402
from estimate_dishes import TAGS, VDD_FOODS, load_usda, load_vdd  # noqa: E402

VDD = ROOT / "data" / "raw" / "viendinhduong"
OUT = BUILD / "reference"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def food_rows(index, vdd_raw, vdd, sr_names, sr):
    """Dòng của foods.csv theo thứ tự nguồn: BTP 2007 -> mã mới của Viện -> USDA."""
    rows = [{"code": c, "source": "vietnam_fct_2007", "name_vi": f["name_vi"], "name_en": f.get("name_en"), **f["values"]}
            for c, f in index.items()]
    name_en = {x["code"]: x.get("name_en") for x in vdd_raw}
    rows += [{"code": c, "source": "viendinhduong", "name_vi": f["name_vi"], "name_en": name_en.get(c), **f["values"]}
             for c, f in vdd.items()]
    first_vi = {}
    for name, ndb in sr_names.items():
        first_vi.setdefault(ndb, name.capitalize())   # tên Việt đầu tiên của bảng đối chiếu, như estimate_to_kb.py
    rows += [{"code": f"usda_{ndb}", "source": "usda_sr28", "name_vi": first_vi[ndb], "name_en": f["name"], **f["values"]}
             for ndb, f in sorted(sr.items())]
    return rows


def dish_rows(dishes, categories):
    """(cột chỉ số, dòng) của vdd_dishes.csv; cột theo thứ tự xuất hiện, khóa (key, đơn vị) để không trộn đơn vị."""
    cat = {c["_id"]: c["name"] for c in categories}
    cols, rows = {}, []
    for d in dishes:
        row = {"code": d["code"], "name_vi": d["name_vi"], "name_en": d.get("name_en"),
               "category_name": cat.get(d.get("category_id"))}
        for n in d.get("nutritional_components") or []:
            col = cols.setdefault((n["key"], n.get("unit_name")), f"{n['key']} ({n.get('unit_name')})")
            row[col] = n.get("amount")
        rows.append(row)
    return list(cols.values()), rows


def write(path, cols, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def main():
    if not (BUILD / "sot02_index.json").exists():
        print("thiếu build/sot02_index.json: chạy prepare_data.py", file=sys.stderr)
        return 3
    index = read(BUILD / "sot02_index.json")["foods"]
    vdd_raw = read(VDD_FOODS)["data"] if VDD_FOODS.exists() else []
    sr_names, sr = load_usda(ROOT / "data/raw/sr28asc.zip", CURATION / "usda_sr28_estimate.csv")
    OUT.mkdir(parents=True, exist_ok=True)
    foods = food_rows(index, vdd_raw, load_vdd(VDD_FOODS, set(index)), sr_names, sr)
    write(OUT / "foods.csv", ["code", "source", "name_vi", "name_en"] + TAGS, foods)
    dishes = read(VDD / "dishes.json")["data"] if (VDD / "dishes.json").exists() else []
    categories = read(VDD / "food_categories.json") if (VDD / "food_categories.json").exists() else []
    cols, rows = dish_rows(dishes, categories)
    write(OUT / "vdd_dishes.csv", ["code", "name_vi", "name_en", "category_name"] + cols, rows)
    print(f"foods.csv: {len(foods)} dòng ({sum(r['source'] == 'vietnam_fct_2007' for r in foods)} BTP 2007, "
          f"{sum(r['source'] == 'viendinhduong' for r in foods)} Viện, {sum(r['source'] == 'usda_sr28' for r in foods)} USDA); "
          f"vdd_dishes.csv: {len(rows)} món, {len(cols)} chỉ số")
    return 0


if __name__ == "__main__":
    sys.exit(main())
