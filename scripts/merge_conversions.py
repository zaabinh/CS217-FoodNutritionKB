"""Duyệt đề xuất quy đổi đơn vị của model con -> `curation/conversions.json` (hệ số cho build_dishes.grams()).

Nguồn duy nhất được nhận:
- củ/quả/trái: USDA FoodData Central SR Legacy 2018-04, `food_portion.csv` (gram_weight là phần ăn được, ví dụ
  chuối 1 medium 118 g đã bóc vỏ, trứng 1 large 50 g không vỏ); khẩu phần đếm theo quả nguyên, chia cho amount
  (vd "10 grapes" 49 g -> 4,9 g/quả; người duyệt chấp nhận 19/12/2026).
- ml/l: FAO/INFOODS Density Database v2.0 (g/mL); l = 1000 mL.
- `key_regex` (tùy chọn): hệ số chỉ cho tên nguyên liệu khớp regex, khóa "<mã>|<đơn vị>|<regex>", thắng hệ số chung của mã
  (vd ớt sừng 45 g/trái, khác ớt hiểm cùng mã 4061; người duyệt 19/12/2026).
- M/m (muỗng canh/muỗng cà phê): suy từ hệ số ml đã duyệt, 1 M = 15 mL, 1 m = 5 mL (quyết định người duyệt 19/12/2026).
Đề xuất đọc từ mọi `curation/proposals/conversions*.json` theo tên file; đề xuất nhận được ở file sau thắng file trước.
Kiểm bằng code: mã có trong SOT02, đơn vị hợp lệ, fdc_id/portion_id/amount/modifier/gram_weight khớp đúng dòng CSV,
mật độ khớp đúng dòng xlsx, confidence >= 0.8. Đề xuất sai hoặc `source: null` không tạo hệ số (dòng công thức vẫn
`missing_conversion`). Không ước lượng số.

Ví dụ:
    python scripts/merge_conversions.py
Đầu vào: curation/proposals/conversions*.json, build/sot02_index.json, data/raw/usda_sr_legacy/…, data/raw/fao_density/density_DB_v2_0_final-1__1_.xlsx
Đầu ra: curation/conversions.json, build/conversion_rejects.json. Mã thoát: 0; 3 thiếu đầu vào.
Cần openpyxl (requirements-data.txt) để đọc xlsx.
"""
import csv
import datetime
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SR = ROOT / "data" / "raw" / "usda_sr_legacy" / "FoodData_Central_sr_legacy_food_csv_2018-04"
DENSITY = ROOT / "data" / "raw" / "fao_density" / "density_DB_v2_0_final-1__1_.xlsx"
COUNT_UNITS, VOLUME_UNITS = {"củ", "quả", "trái"}, {"ml": 1.0, "l": 1000.0}
SPOON_ML = {"M": 15.0, "m": 5.0}
MIN_CONFIDENCE = 0.8


def load_sources():
    """Trả (portions {portion_id: dòng CSV}, foods {fdc_id: description}, densities {tên: [g/mL]})."""
    import openpyxl
    with (SR / "food_portion.csv").open(encoding="utf-8") as f:
        portions = {r["id"]: r for r in csv.DictReader(f)}
    with (SR / "food.csv").open(encoding="utf-8") as f:
        foods = {r["fdc_id"]: r["description"] for r in csv.DictReader(f)}
    sheet = openpyxl.load_workbook(DENSITY, read_only=True, data_only=True)["Density DB"]
    densities = {}   # một tên có thể có nhiều dòng (nhiều nguồn): giữ mọi giá trị
    for r in sheet.iter_rows(min_row=2, values_only=True):
        if r[0] and isinstance(r[1], (int, float)):
            densities.setdefault(str(r[0]).strip(), []).append(r[1])
    return portions, foods, densities


def check(p, codes, portions, foods, densities):
    """Đề xuất -> (khóa "<mã>|<đơn vị>", hệ số) hoặc (None, lý do)."""
    code, unit = str(p.get("code")), p.get("unit")
    if code not in codes or unit not in COUNT_UNITS | set(VOLUME_UNITS):
        return None, f"mã/đơn vị không hợp lệ: {code}|{unit}"
    if p.get("source") is None:
        return None, "không có bằng chứng: " + str(p.get("reason"))
    if not isinstance(p.get("confidence"), (int, float)) or p["confidence"] < MIN_CONFIDENCE:
        return None, f"độ tin cậy {p.get('confidence')} < {MIN_CONFIDENCE}"
    if unit in COUNT_UNITS:
        row = portions.get(str(p.get("portion_id")))
        if p.get("source") != "usda_sr_legacy" or row is None or row["fdc_id"] != str(p.get("fdc_id")):
            return None, "portion_id/fdc_id không có trong food_portion.csv"
        amount = float(row["amount"])
        if amount < 1 or amount != float(p.get("amount", -1)) or float(row["gram_weight"]) != float(p.get("gram_weight", -1)) \
                or row["modifier"] != p.get("modifier"):
            return None, f"khác dòng CSV: {row['amount']} {row['modifier']} {row['gram_weight']} g"
        return f"{code}|{unit}" + (f"|{p['key_regex']}" if p.get("key_regex") else ""), {
            "g_per_unit": round(float(row["gram_weight"]) / amount, 6), "basis": "edible_portion",
            "source_id": "source_usda_sr_legacy",
            "locator": f"FDC {row['fdc_id']} '{foods[row['fdc_id']]}', food_portion {row['id']}: "
                       f"{row['amount']} {row['modifier']} = {row['gram_weight']} g",
            "size_assumption": p.get("size_assumption"), "evidence": p.get("evidence")}
    rows = densities.get(str(p.get("density_food_name", "")).strip(), [])
    density = next((d for d in rows if abs(d - float(p.get("density_g_ml", -1))) <= 1e-9), None)
    if p.get("source") != "fao_density_v2" or density is None:
        return None, "density_food_name/density_g_ml không khớp Density DB"
    return f"{code}|{unit}", {
        "g_per_unit": round(density * VOLUME_UNITS[unit], 6), "basis": "edible_portion", "source_id": "source_fao_density",
        "locator": f"Density DB v2.0: '{p['density_food_name']}' {density} g/mL" + (" × 1000 mL" if unit == "l" else ""),
        "evidence": p.get("evidence")}


def spoons(conversions):
    """Từ mỗi hệ số "<mã>|ml" đã duyệt suy ra "<mã>|M" (15 mL) và "<mã>|m" (5 mL), giữ nguồn mật độ."""
    out = {}
    for key, entry in conversions.items():
        code, unit, *named = key.split("|")
        if unit != "ml" or named:
            continue
        for spoon, ml in SPOON_ML.items():
            out[f"{code}|{spoon}"] = {**entry, "g_per_unit": round(entry["g_per_unit"] * ml, 6),
                                      "locator": f"{entry['locator']} × {ml:g} mL/muỗng ({spoon})"}
    return out


def main():
    proposal_files = sorted((ROOT / "curation" / "proposals").glob("conversions*.json"))
    index_path = ROOT / "build" / "sot02_index.json"
    if not (proposal_files and index_path.exists() and SR.exists() and DENSITY.exists()):
        print("thiếu đề xuất, build/sot02_index.json, SR Legacy hoặc Density DB", file=sys.stderr)
        return 3
    codes = set(json.loads(index_path.read_text(encoding="utf-8"))["foods"])
    portions, foods, densities = load_sources()
    conversions, rejects = {}, []
    for path in proposal_files:
        for p in json.loads(path.read_text(encoding="utf-8")):
            key, entry = check(p, codes, portions, foods, densities)
            if key is None:
                rejects.append({"code": p.get("code"), "unit": p.get("unit"), "key_regex": p.get("key_regex"),
                                "file": path.name, "reason": entry})
                continue
            entry.update(status="approved", reviewed=datetime.date.today().isoformat())
            conversions[key] = entry
    conversions = {**spoons(conversions), **conversions}
    out = ROOT / "curation" / "conversions.json"
    previous = json.loads(out.read_text(encoding="utf-8"))["conversions"] if out.exists() else {}
    for k, entry in conversions.items():   # hệ số không đổi giữ ngày duyệt cũ: chạy lại không tạo diff
        prev = previous.get(k)
        if prev and {**prev, "reviewed": entry["reviewed"]} == json.loads(json.dumps(entry, ensure_ascii=False)):
            entry["reviewed"] = prev["reviewed"]
    rejects = [r for r in rejects if f"{r['code']}|{r['unit']}" + (f"|{r['key_regex']}" if r.get("key_regex") else "")
               not in conversions]
    doc = {"_meta": {"description": "Hệ số đổi đơn vị đã duyệt, khóa '<mã SOT02>|<đơn vị>', g_per_unit là gram phần ăn "
                                    "được trên một đơn vị. Model con đề xuất, scripts/merge_conversions.py đối chiếu nguồn.",
                     "entries": len(conversions)},
           "conversions": dict(sorted(conversions.items()))}
    out.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (ROOT / "build" / "conversion_rejects.json").write_text(json.dumps(rejects, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"nhận {len(conversions)}, từ chối/không có bằng chứng {len(rejects)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
