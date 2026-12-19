"""Render bằng chứng trực quan, không lấy số liệu bằng PyMuPDF.

Chạy: python scripts/render_nutrition_audit.py (cần PyMuPDF cho render).
Input: PDF/raw/CSV SOT02 và build/nutrition_validation.json.
Output: build/nutrition_audit/: 32 mẫu/14 nhóm, các ô outlier và trang cảnh báo.
Ảnh chỉ là bằng chứng để đọc; không tự đánh dấu đã được người kiểm tra duyệt.
"""
import csv
import json
from pathlib import Path

from normalize_vietnam_fct import DIRECT

ROOT = Path(__file__).resolve().parents[1]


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


def main():
    """Lấy mẫu ổn định từ từng nhóm, render mọi ô outlier/cảnh báo và ghi manifest JSON."""
    import pymupdf
    output = ROOT / "build/nutrition_audit"
    output.mkdir(parents=True, exist_ok=True)
    with (ROOT / "data/nutrition_raw.csv").open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    bycode = {r["food_code"]: r for r in rows}
    raw = json.loads((ROOT / "data/raw/BangTPthucphamVN.json").read_text(encoding="utf-8"))
    pages = {p["source_page"]: p for p in raw["pages"]}
    report = json.loads((ROOT / "build/nutrition_validation.json").read_text(encoding="utf-8"))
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
    markers.update(CHOCDF=["Carbohydrate", "Celluloza"], VITA_RAE=["Retinol", "Beta-caroten", "Alpha-caroten", "Beta-cryptoxanthin"])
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
           "note": "Ảnh nguồn; việc render không đồng nghĩa đã duyệt. Kết quả đọc nằm trong docs/SOT02_VALIDATION_REPORT.md."}
    (output / "manifest.json").write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(samples)} mẫu, {len(outlier_tiles)} ô outlier, {len(warning_tiles)} cảnh báo, {len(files)} ảnh")


if __name__ == "__main__":
    main()
