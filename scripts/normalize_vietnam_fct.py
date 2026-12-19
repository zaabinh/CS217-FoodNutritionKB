"""Chuẩn hóa raw pypdf của BTP Việt Nam 2007 thành 16 chỉ số/100 g phần ăn được.

Chạy: python scripts/normalize_vietnam_fct.py
Input: data/raw/BangTPthucphamVN.json. Output: data/nutrition_raw.csv (UTF-8-SIG),
nutrient_mapping.csv, nutrition_extra.csv, nutrition_provenance.json.
Không lấy số liệu nguồn khác; chất chưa rõ định nghĩa giữ null và ghi mapping.
"""
import argparse
import csv
import json
import math
import os
import re
from pathlib import Path

from kb_facts import food_state

ROOT = Path(__file__).resolve().parents[1]
FAO = "https://www.fao.org/fileadmin/templates/food_composition/documents/upload/INFOODSGuidelinesforFoodMatching_version_1_2.pdf"
HC = "https://www.canada.ca/en/health-canada/services/food-nutrition/healthy-eating/nutrient-data/canadian-nutrient-file-compilation-canadian-food-composition-data-users-guide.html"
# tag, chuỗi nhận diện nhãn nguồn bên trái, đơn vị nguồn/đích.
DIRECT = [("ENERC", "Energy", "kcal"), ("PROTCNT", "Protein", "g"), ("FAT", "Fat", "g"),
          ("CA", "Calcium", "mg"), ("FE", "Iron", "mg"), ("ZN", "Zinc", "mg"),
          ("THIA", "Thiamine", "mg"), ("RIBF", "Riboflavin", "mg"), ("NIA", "Niacin", "mg"),
          ("VITB6A", "Pyridoxine", "mg"), ("VITB12", "Cyanocobalamine", "µg"),
          ("VITC", "Ascorbic acid", "mg")]
TAGS = ["ENERC", "PROTCNT", "FAT", "CHOCDF", "FIBC", "CA", "FE", "ZN", "VITA_RAE",
        "THIA", "RIBF", "NIA", "VITB6A", "DFE", "VITB12", "VITC"]
# Người duyệt chấp nhận 19/12/2026, dựa trên SMILING 2013 (cùng Viện Dinh dưỡng) ghi FIBC = Celluloza ở 155/155 và
# DFE = Folat ở 84/87 mã trùng tên. Vitamin B9 (folic acid) bằng 0 hoặc "-" ở cả 526 mã nên không cộng 1,7 × folic acid.
EQUIVALENT = [("FIBC", "Celluloza", "g", "Celluloza (Fiber) = xơ thô, như SMILING 2013 ghi FIBC (155/155 mã trùng)"),
              ("DFE", "Folat", "µg", "Folat (Folate) = DFE, như SMILING 2013 (84/87 mã trùng); folic acid = 0/'-' ở 526 mã")]
METADATA = ["food_code", "food_name_vi", "food_name_en", "food_group", "food_state",
            "refuse_percent", "edible_portion_ratio", "source_page", "source_id"]


def parse_number(text):
    """Ô gốc -> float/None; '-' hoặc trace chưa định lượng -> None, ký hiệu lạ -> ValueError."""
    text = text.strip()
    if text.lower() in ("", "-", "tr", "trace", "t"):
        return None
    if not re.fullmatch(r"\d+(?:[.,]\d+)?", text):
        raise ValueError(f"Số liệu không đọc được: {text!r}")
    value = float(text.replace(",", "."))
    if not math.isfinite(value):
        raise ValueError(text)
    return value


def source_row(rows, marker, unit=None):
    """Tìm duy nhất nhãn marker ở nửa trái; trả row/None, sai đơn vị hoặc trùng -> ValueError."""
    found = [r for r in rows if r["side"] == 0 and marker.casefold() in r["label"].casefold()
             and (unit != "kcal" or r["unit"].lower() == "kcal")]
    if len(found) > 1:
        raise ValueError(f"Nhãn trùng: {marker}")
    if not found:
        return None
    row = found[0]
    if unit and row["unit"].replace("μ", "µ").lower() != unit.lower():
        raise ValueError(f"Sai đơn vị {marker}: {row['unit']} != {unit}")
    return row


def nutrient_values(rows):
    """Danh sách ô nguồn -> (dict 16 giá trị, bằng chứng từng chất); thiếu đầu vào thì null."""
    values, provenance = dict.fromkeys(TAGS), {}
    for tag, marker, unit in DIRECT:
        row = source_row(rows, marker, unit)
        values[tag] = parse_number(row["value_text"]) if row else None
        provenance[tag] = {"status": "direct" if row else "missing_row", "inputs": [row] if row else []}
    for tag, markers, unit in (("CHOCDF", ["Carbohydrate", "Celluloza"], "g"),
                               ("VITA_RAE", ["Retinol", "Beta-caroten", "Alpha-caroten", "Beta-cryptoxanthin"], "µg")):
        inputs = [source_row(rows, m, unit) for m in markers]
        numbers = [parse_number(r["value_text"]) if r else None for r in inputs]
        if all(n is not None for n in numbers):
            values[tag] = round(sum(numbers), 8) if tag == "CHOCDF" else round(
                numbers[0] + numbers[1] / 12 + numbers[2] / 24 + numbers[3] / 24, 8)
        provenance[tag] = {"status": "derived" if values[tag] is not None else "missing_input", "inputs": inputs}
    # Tương đương đã duyệt (xem EQUIVALENT): lấy nguyên số của dòng nguồn, không quy đổi.
    for tag, marker, unit, _ in EQUIVALENT:
        row = source_row(rows, marker, unit)
        values[tag] = parse_number(row["value_text"]) if row else None
        provenance[tag] = {"status": "accepted_equivalence" if row else "missing_row", "inputs": [row] if row else []}
    return values, provenance


def header_text(page, y, left, right):
    """Ghép span thuộc một ô header theo x trong băng y ±4 pt; trả text Unicode."""
    spans = {(s["decoded"], round(s["x"], 1), round(s["y"], 1)): s for s in page["spans"]
             if left <= s["x"] < right and abs(s["y"] - y) < 4}
    return " ".join("".join(s["decoded"].strip("\n") for s in sorted(spans.values(), key=lambda s: s["x"])).split())


def normalize(raw):
    """Raw toàn PDF -> (rows CSV, provenance, rows ngoài schema); lỗi metadata thì dừng."""
    group_text = next(p["text"] for p in raw["pages"] if "BỐ CỤC, TRÌNH BÀY" in p["text"])
    groups = {int(n): " ".join(name.split()) for n, name in re.findall(r"Nhóm\s+(\d+)\.\s*(.*?):", group_text, re.S)}
    result, details, extras = [], {}, []
    for page in raw["pages"]:
        if not page["table"]:
            continue
        anchors = {label: next(s["y"] for s in page["spans"] if label in s["decoded"])
                   for label in ("Vietnamese", "English", "Mã số:", "Thải bỏ")}
        code = header_text(page, anchors["Mã số:"], 510, 560)
        if not re.fullmatch(r"\d{4,5}", code) or code in details:
            raise ValueError(f"Trang {page['source_page']}: mã sai/trùng {code!r}")
        refuse = parse_number(header_text(page, anchors["Thải bỏ"], 510, 560))
        if refuse is not None and not 0 <= refuse <= 100:
            raise ValueError(f"Trang {page['source_page']}: tỷ lệ thải bỏ sai")
        en = header_text(page, anchors["English"], 220, 467)
        inline = next(s["decoded"].split("English):", 1)[-1].strip()
                      for s in page["spans"] if "English" in s["decoded"])
        en = inline or en
        if en == "-":
            en = ""
        values, proof = nutrient_values(page["table"])
        row = dict(zip(METADATA, [code, header_text(page, anchors["Vietnamese"], 220, 467), en,
                                 f"{int(code) // 1000:02d} - {groups[int(code) // 1000]}", food_state(en),
                                 refuse, round(1 - refuse / 100, 8) if refuse is not None else None,
                                 page["source_page"], raw["source_id"]]))
        row.update(values)
        result.append(row)
        details[code] = {"source_page": page["source_page"], "nutrients": proof}
        for cell in page["table"]:
            extras.append({"food_code": code, "source_page": page["source_page"], **cell})
    return result, {"source_sha256": raw["sha256"], "foods": details}, extras


def write_csv(path, fields, rows):
    """Ghi rows theo fields thành CSV UTF-8-SIG, None thành ô trống; trả None."""
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def mapping_rows():
    """Trả bảng nguồn/đích, đơn vị, công thức, trạng thái và tài liệu định nghĩa."""
    rows = [{"source_column": marker, "tagname": tag, "source_unit": unit, "target_unit": unit,
             "formula": "identity", "source": "PDF trang 8–11 và từng trang thực phẩm", "status": "direct"}
            for tag, marker, unit in DIRECT]
    rows.extend([
        {"source_column": "Glucid (Carbohydrate); Celluloza (Fiber)", "tagname": "CHOCDF", "source_unit": "g",
         "target_unit": "g", "formula": "Glucid + Celluloza; null nếu thiếu một đầu vào",
         "source": f"PDF trang 10, Glucid=100-(W+P+L+xơ+tro+cồn); {FAO}", "status": "derived"},
        {"source_column": "Retinol; Beta-caroten; Alpha-caroten; Beta-cryptoxanthin", "tagname": "VITA_RAE",
         "source_unit": "µg", "target_unit": "µg RAE", "formula": "retinol + beta/12 + alpha/24 + crypto/24; cần đủ 4",
         "source": f"PDF trang 10; {HC} (nutrients j)", "status": "derived"},
    ])
    rows.extend({"source_column": f"{marker} ({'Fiber' if tag == 'FIBC' else 'Folate'})", "tagname": tag,
                 "source_unit": unit, "target_unit": "µg DFE" if tag == "DFE" else unit, "formula": "identity",
                 "source": f"PDF trang 10; {note}", "status": "accepted_equivalence"}
                for tag, marker, unit, note in EQUIVALENT)
    return sorted(rows, key=lambda r: TAGS.index(r["tagname"]))


def inside_repo(user_path, flag):
    """Path tuyệt đối của user_path nếu nằm trong repo; ngoài repo thì thoát (chặn path traversal)."""
    base = os.path.realpath(ROOT)
    path = os.path.realpath(user_path)
    try:
        inside = os.path.commonpath((base, path)) == base
    except ValueError:   # khác ổ đĩa trên Windows
        inside = False
    if not inside:
        raise SystemExit(f"{flag} phải nằm trong {base}")
    return Path(path)


def main():
    """Đọc raw JSON theo CLI, ghi CSV/provenance/mapping; mã thoát khác 0 khi nguồn sai."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=ROOT / "data/raw/BangTPthucphamVN.json")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "data")
    args = parser.parse_args()
    input_path = inside_repo(args.input, "--input")
    output_dir_path = inside_repo(args.output_dir, "--output-dir")
    rows, proof, extras = normalize(json.loads(input_path.read_text(encoding="utf-8")))
    output_dir_path.mkdir(parents=True, exist_ok=True)
    write_csv(output_dir_path / "nutrition_raw.csv", METADATA + TAGS, rows)
    mapping = mapping_rows()
    write_csv(output_dir_path / "nutrient_mapping.csv", list(mapping[0]), mapping)
    write_csv(output_dir_path / "nutrition_extra.csv", list(extras[0]), extras)
    (output_dir_path / "nutrition_provenance.json").write_text(json.dumps(proof, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(rows)} thực phẩm, {len(TAGS)} chỉ số, {len(extras)} ô nguồn lưu riêng.")


if __name__ == "__main__":
    main()
