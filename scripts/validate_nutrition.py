"""Kiểm tra CSV BTP Việt Nam 2007 và xuất thống kê, không sửa số liệu nguồn.

Chạy: python scripts/validate_nutrition.py
Input: data/nutrition_raw.csv, nutrient_mapping.csv, raw/BangTPthucphamVN.json.
Output: build/nutrition_validation.json; mã thoát 0 nếu cấu trúc đúng, 1 nếu lỗi.
`--render` (cần PyMuPDF): thêm ảnh đối chiếu build/nutrition_audit/ cho mẫu, outlier và cảnh báo.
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
            "source_sha256": raw["sha256"], "visual_audit": "Đối chiếu ảnh 32 mẫu: tests/fixtures/vietnam_fct_visual_checks.json; PASS cấu trúc không có nghĩa đã duyệt ảnh"}


def sheets(pdf, tiles, prefix, output, columns, tile_width, tile_height, per_sheet):
    """Ghép tiles {page,code,clip,label} của PDF thành PNG và lưu đường dẫn; trả list file."""
    import pymupdf
    files = []
    for start in range(0, len(tiles), per_sheet):
        batch = tiles[start:start + per_sheet]
        sheet = pymupdf.open()
        page = sheet.new_page(width=columns * tile_width, height=((len(batch) + columns - 1) // columns) * tile_height)
        for i, tile in enumerate(batch):
            x, y = i % columns * tile_width, i // columns * tile_height
            page.insert_text((x + 5, y + 12), f"{tile['code']} | PDF {tile['page']} | {tile['label']}", fontsize=8)
            rect = pymupdf.Rect(x + 2, y + 17, x + tile_width - 2, y + tile_height - 2)
            page.show_pdf_page(rect, pdf, tile["page"] - 1, clip=pymupdf.Rect(tile["clip"]), keep_proportion=True)
        path = output / f"{prefix}_{start // per_sheet + 1:02d}.png"
        page.get_pixmap(matrix=pymupdf.Matrix(1.7, 1.7)).save(path)
        files.append(str(path.relative_to(ROOT)))
    return files


def render(report):
    """Render bằng chứng ảnh (cần PyMuPDF): 32 mẫu/14 nhóm, mọi ô outlier và trang cảnh báo của report.

    Chỉ đọc ảnh PDF, không lấy số liệu; ghi build/nutrition_audit/*.png + manifest.json. Render không có nghĩa đã duyệt.
    """
    import pymupdf
    output = ROOT / "build/nutrition_audit"
    output.mkdir(parents=True, exist_ok=True)
    with (ROOT / "data/nutrition_raw.csv").open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    bycode = {r["food_code"]: r for r in rows}
    raw = json.loads((ROOT / "data/raw/BangTPthucphamVN.json").read_text(encoding="utf-8"))
    pages = {p["source_page"]: p for p in raw["pages"]}
    pdf = pymupdf.open(ROOT / "data/raw/BangTPthucphamVN.pdf")
    samples = []
    for group in range(1, 15):
        group_rows = [r for r in rows if r["food_group"].startswith(f"{group:02d} - ")]
        samples.extend([group_rows[0], group_rows[-1]])
        if group in (4, 7, 8, 13):
            samples.append(group_rows[len(group_rows) // 2])
    tiles = [{"page": int(r["source_page"]), "code": r["food_code"], "clip": [70, 40, 300, 755], "label": "sample"}
             for r in samples]
    files = sheets(pdf, tiles, "sample", output, 4, 240, 740, 4)
    outlier_tiles = []
    markers = {tag: [marker] for tag, marker, _ in DIRECT}
    markers.update(CHOCDF=["Carbohydrate", "Celluloza"], VITA_RAE=["Retinol", "Beta-caroten", "Alpha-caroten", "Beta-cryptoxanthin"],
                   FIBC=["Celluloza"], DFE=["Folat"])
    for tag, stats in report["statistics"].items():
        for outlier in stats["outliers"]:
            number = int(outlier["page"])
            for marker in markers[tag]:
                cell = next(c for c in pages[number]["table"] if marker.casefold() in c["label"].casefold() and c["side"] == 0)
                y = pdf[number - 1].rect.height - cell["y"]
                outlier_tiles.append({"page": number, "code": outlier["code"], "clip": [74, y - 9, 297, y + 5], "label": tag + ":" + marker})
    files += sheets(pdf, outlier_tiles, "outlier", output, 3, 270, 48, 60)
    warning_tiles = [{"page": int(w["page"]), "code": w["code"], "clip": [70, 38, 551, 151], "label": w["kind"]}
                     for w in report["warnings"]]
    files += sheets(pdf, warning_tiles, "warning", output, 2, 490, 144, 16)
    doc = {"source_sha256": raw["sha256"], "samples": samples, "outlier_cells": len(outlier_tiles), "files": files,
           "note": "Ảnh nguồn; việc render không đồng nghĩa đã duyệt. Kết quả đọc ảnh: tests/fixtures/vietnam_fct_visual_checks.json."}
    (output / "manifest.json").write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(samples)} mẫu, {len(outlier_tiles)} ô outlier, {len(warning_tiles)} cảnh báo, {len(files)} ảnh")



def main():
    """Đọc CLI/CSV/raw, ghi JSON report và trả 0/1 theo lỗi validation."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data")
    parser.add_argument("--output", type=Path, default=ROOT / "build/nutrition_validation.json")
    parser.add_argument("--render", action="store_true", help="render ảnh đối chiếu (cần PyMuPDF)")
    args = parser.parse_args()
    for name in ("data_dir", "output"):
        path = getattr(args, name).resolve()   # chặn path traversal: chỉ đọc/ghi trong repo
        if not path.is_relative_to(ROOT):
            parser.error(f"--{name.replace('_', '-')} phải nằm trong {ROOT}")
        setattr(args, name, path)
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
    if args.render:
        render(result)
    return bool(result["errors"])


if __name__ == "__main__":
    raise SystemExit(main())
