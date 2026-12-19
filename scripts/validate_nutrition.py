"""Kiểm tra CSV BTP Việt Nam 2007 và xuất thống kê, không sửa số liệu nguồn.

Chạy: python scripts/validate_nutrition.py
Input: data/nutrition_raw.csv, nutrient_mapping.csv, raw/BangTPthucphamVN.json.
Output: build/nutrition_validation.json; mã thoát 0 nếu cấu trúc đúng, 1 nếu lỗi.
Atwater và outlier chỉ là cảnh báo; việc đối chiếu ảnh ghi trong báo cáo riêng.
"""
import argparse
import csv
import hashlib
import json
import math
import re
import statistics
from collections import Counter
from pathlib import Path

from normalize_vietnam_fct import DIRECT, METADATA, TAGS, parse_number, source_row

ROOT = Path(__file__).resolve().parents[1]
GROUP_COUNTS = [23, 26, 33, 126, 56, 14, 82, 59, 11, 9, 21, 27, 23, 16]
UNITS = {**{tag: unit for tag, _, unit in DIRECT}, "CHOCDF": "g", "FIBC": "g",
         "VITA_RAE": "µg RAE", "DFE": "µg DFE"}


def validate(rows, mapping, raw):
    """CSV rows/mapping và raw JSON -> dict lỗi, cảnh báo, thống kê và truy nguyên."""
    errors, warnings = [], []
    groups = Counter(r["food_group"].split(" - ")[0] for r in rows)
    if len(rows) != 526:
        errors.append(f"Số thực phẩm: {len(rows)}, công bố 526")
    if groups != Counter({f"{i:02d}": n for i, n in enumerate(GROUP_COUNTS, 1)}):
        errors.append(f"Nhóm thực phẩm khác số công bố: {dict(groups)}")
    codes = Counter(r["food_code"] for r in rows)
    errors.extend(f"Mã trùng {c}" for c, count in codes.items() if count > 1)
    if len(mapping) != 16 or {m["tagname"] for m in mapping} != set(TAGS):
        errors.append("Mapping phải có đúng 16 tagname duy nhất")
    for m in mapping:
        if m["target_unit"] != UNITS.get(m["tagname"]):
            errors.append(f"Đơn vị sai: {m['tagname']}")
    pages = {p["source_page"]: p for p in raw["pages"] if p["table"]}
    stats = {}
    for row in rows:
        code = row["food_code"]
        if not re.fullmatch(r"\d{4,5}", code) or not row["food_name_vi"]:
            errors.append(f"Mã/tên không hợp lệ: {code}")
        if not row["food_name_en"]:
            warnings.append({"code": code, "page": row["source_page"], "kind": "missing_english_name"})
        try:
            refuse, ratio = parse_number(row["refuse_percent"]), parse_number(row["edible_portion_ratio"])
            if refuse is None and ratio is None:
                warnings.append({"code": code, "page": row["source_page"], "kind": "missing_refuse"})
            elif refuse is None or ratio is None or not 0 <= refuse <= 100 or abs(ratio - (1 - refuse / 100)) > 1e-7:
                errors.append(f"Tỷ lệ ăn được sai: {code}")
            page = pages[int(row["source_page"])]
            if row["source_id"] != "source_sot02":
                errors.append(f"Nguồn lạ: {code}")
            for tag in TAGS:
                parse_number(row[tag])
        except (ValueError, KeyError):
            errors.append(f"Sai kiểu dữ liệu hoặc trang nguồn: {code}")
            continue
        cells = page["table"]
        # 86 thành phần; năng lượng xuất hiện hai lần (kcal/kJ), tổng 87 dòng số.
        if len(cells) != 87:
            warnings.append({"code": code, "page": page["source_page"], "kind": "table_rows", "rows": len(cells)})
        for cell in cells:
            try:
                parse_number(cell["value_text"])
            except ValueError:
                warnings.append({"code": code, "page": page["source_page"], "kind": "raw_symbol", "cell": cell})
        p, f, e = (parse_number(row[t]) for t in ("PROTCNT", "FAT", "ENERC"))
        glucid = source_row(cells, "Carbohydrate", "g")
        c = parse_number(glucid["value_text"]) if glucid else None
        if None not in (p, f, c, e):
            # Cồn có định lượng rõ ngay trong tên thực phẩm; không tự coi tên rượu là một lượng cồn.
            alcohol = re.search(r"cồn\s*[:\s]*([\d.,]+)\s*g", row["food_name_vi"], re.I)
            a = float(alcohol[1].replace(",", ".")) if alcohol else 0
            expected = 4 * p + 9 * f + 4 * c + 7 * a
            if abs(e - expected) > max(2, expected * 0.05):
                warnings.append({"code": code, "page": page["source_page"], "kind": "atwater",
                                 "published": e, "calculated": round(expected, 4), "alcohol_g": a})
    for tag in TAGS:
        values = []
        for r in rows:
            try:
                values.append((r["food_code"], parse_number(r[tag]), r["source_page"]))
            except ValueError:
                continue  # lỗi kiểu dữ liệu đã được ghi ở lượt kiểm tra bản ghi
        known = [(code, value, page) for code, value, page in values if value is not None]
        numbers = sorted(v for _, v, _ in known)
        outliers = []
        if len(numbers) >= 4:
            q1, _, q3 = statistics.quantiles(numbers, n=4, method="inclusive")
            # Outer fence 3 IQR: chỉ đánh dấu xem lại, không xóa số cao hợp lệ như gan/cá khô.
            fence = q3 + 3 * (q3 - q1)
            outliers = [{"code": c, "value": v, "page": page} for c, v, page in known if v > fence]
        stats[tag] = {"unit": UNITS[tag], "known": len(numbers), "null": len(rows) - len(numbers),
                      "min": min(numbers) if numbers else None, "max": max(numbers) if numbers else None,
                      "outliers": outliers}
    return {"status": "PASS" if not errors else "FAIL", "errors": errors, "warnings": warnings,
            "rows": len(rows), "groups": dict(sorted(groups.items())), "statistics": stats,
            "definition_unresolved": [m["tagname"] for m in mapping if m["status"] == "definition_unresolved"],
            "source_sha256": raw["sha256"], "visual_audit": "Xem docs/SOT02_VALIDATION_REPORT.md; PASS cấu trúc không có nghĩa đã duyệt ảnh"}


def main():
    """Đọc CLI/CSV/raw, ghi JSON report và trả 0/1 theo lỗi validation."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data")
    parser.add_argument("--output", type=Path, default=ROOT / "build/nutrition_validation.json")
    args = parser.parse_args()
    path = args.data_dir / "nutrition_raw.csv"
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != METADATA + TAGS:
            raise ValueError("CSV sai schema metadata + đúng 16 chỉ số")
        rows = list(reader)
    with (args.data_dir / "nutrient_mapping.csv").open(encoding="utf-8-sig", newline="") as stream:
        mapping = list(csv.DictReader(stream))
    raw = json.loads((args.data_dir / "raw/BangTPthucphamVN.json").read_text(encoding="utf-8"))
    result = validate(rows, mapping, raw)
    result["csv_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{result['status']}: {len(rows)} thực phẩm, {len(result['groups'])} nhóm, "
          f"{len(result['errors'])} lỗi, {len(result['warnings'])} cảnh báo")
    return bool(result["errors"])


if __name__ == "__main__":
    raise SystemExit(main())
