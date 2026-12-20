"""Bước 1 của pipeline: chỉ mục SOT02 và `build/recipes.jsonl` từ cache crawl SOT01.

Ví dụ:
    python scripts/prepare_data.py            # đọc SOT02 + mọi trang đã cache
    python scripts/prepare_data.py --sot02-only
    python scripts/prepare_data.py --reuse-sot01   # chỉ đọc lại curation/vdd_dishes.csv (món Viện DD), nhanh

Đầu vào: data/nutrition_raw.csv (BTP Việt Nam 2007, đã validate),
         data/raw/monngonmoingay/{index.jsonl, html/} (do crawl_sot01.py tạo),
         curation/vdd_dishes.csv (món Viện Dinh dưỡng chép từ ảnh, nguồn công thức thứ hai).
Đầu ra:  build/sot02_index.json  (526 mã, metadata nguồn, kiểm tra Atwater)
         build/recipes.jsonl     (một dòng/URL: dữ kiện, không lưu quy trình làm tri thức KB)
         build/source_stats.json (thống kê nguồn)
Mã thoát: 0 thành công; 3 thiếu SOT02 (`missing_sot02`).
"""
import argparse
import csv
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sot02  # noqa: E402
from crawl_sot01 import ROOT, cache_path, load_index  # noqa: E402
from recipe_parser import parse_line, parse_recipe  # noqa: E402

BUILD = ROOT / "build"
VDD_DISHES = ROOT / "curation" / "vdd_dishes.csv"
VDD_DISH_URL = "https://viendinhduong.vn/vi/cong-cu-va-tien-ich/gia-tri-dinh-duong-mon-an#"


def build_recipes():
    """Parse mọi trang đã cache (status 200) theo thứ tự URL. Trả list bản ghi."""
    index = load_index()
    out = []
    for url in sorted(index):
        rec = index[url]
        if rec.get("status") != 200 or not cache_path(url).exists():
            out.append({"url": url, "fetched_at": rec.get("fetched_at"), "problems": ["fetch_failed"],
                        "http_status": rec.get("status")})
            continue
        html = cache_path(url).read_text(encoding="utf-8")
        r = parse_recipe(html, url)
        r["fetched_at"] = rec["fetched_at"]
        r["sha256"] = hashlib.sha256(html.encode("utf-8")).hexdigest()
        out.append(r)
    return out


def vdd_recipes(path=VDD_DISHES):
    """Món của Viện Dinh dưỡng (thành phần + gram/khẩu phần chép từ ảnh minh họa) thành công thức 1 suất.

    Đọc mọi dòng chưa bị reject (dòng chờ duyệt vẫn được tính để so năng lượng với ảnh); chỉ dòng accept vào KB
    (estimate_to_kb). Cột ingredients: "Xoài: 100 | Sữa đặc: 10" (số trần = gram như ảnh ghi; "Nước: 200ml", "Trứng: 1 quả", "Gia vị" giữ nguyên).
    """
    if not path.exists():
        return []
    out = []
    for row in csv.DictReader(path.open(encoding="utf-8-sig")):
        decision = (row.get("decision") or row.get("decision (accept/reject)") or "").strip()   # file duyệt hoặc bản chép
        if decision == "reject":
            continue
        lines = []
        for pos, part in enumerate(x for x in row["ingredients"].split("|") if x.strip()):
            name, _, amount = part.rpartition(":") if ":" in part else (part, "", "")
            amount = amount.strip()
            # số trần = gram như ảnh ghi; "200ml", "1 quả" giữ đơn vị; dòng không lượng ("Gia vị") giữ tên
            text = f"{name.strip()} {amount}g" if re.fullmatch(r"\d+(\.\d+)?", amount) else f"{name.strip()} {amount}"
            lines.append({"pos": pos, "kind": "line", "tab": "gram", **parse_line(text.strip())})
        out.append({"url": VDD_DISH_URL + row["code"], "canonical": VDD_DISH_URL + row["code"], "name": row["name_vi"],
                    "servings": 1, "ingredients": lines, "problems": [], "source": "vdd_dish",
                    "primary_role": row["primary_role"], "image_kcal": float(row["image_kcal"] or 0) or None,
                    "vdd_decision": decision})
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sot02-only", action="store_true")
    ap.add_argument("--reuse-sot01", action="store_true",
                    help="giữ công thức SOT01 đã parse trong build/recipes.jsonl, chỉ đọc lại curation/vdd_dishes.csv")
    args = ap.parse_args(argv)
    BUILD.mkdir(exist_ok=True)
    path = sot02.find_csv()
    if path is None:
        print("missing_sot02: chạy extract_vietnam_fct.py, normalize_vietnam_fct.py và validate_nutrition.py", file=sys.stderr)
        return 3
    report_path = BUILD / "nutrition_validation.json"
    report = json.loads(report_path.read_text(encoding="utf-8")) if report_path.exists() else {}
    if report.get("status") != "PASS" or report.get("csv_sha256") != hashlib.sha256(path.read_bytes()).hexdigest():
        print("SOT02 chưa vượt validation cho đúng bản CSV; chạy validate_nutrition.py trước", file=sys.stderr)
        return 3
    index = sot02.load_index(path)
    (BUILD / "sot02_index.json").write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"SOT02: {len(index['foods'])} mã, sha256={index['meta']['sha256'][:12]}…, "
          f"Atwater cảnh báo: {len(index['meta']['atwater_outliers'])}")
    if args.sot02_only:
        return 0
    old = BUILD / "recipes.jsonl"
    if args.reuse_sot01 and old.exists():   # parse lại 2490 trang mất hàng chục phút; món Viện DD đổi thường xuyên hơn
        sot01 = [r for r in map(json.loads, old.read_text(encoding="utf-8").splitlines()) if r.get("source") != "vdd_dish"]
    else:
        sot01 = build_recipes()
    recipes = sot01 + vdd_recipes()
    with (BUILD / "recipes.jsonl").open("w", encoding="utf-8") as f:
        for r in recipes:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    stats = {
        "pages": len(recipes),
        "parsed": sum(1 for r in recipes if "fetch_failed" not in r["problems"]),
        "with_servings": sum(1 for r in recipes if r.get("servings")),
        "with_ingredients": sum(1 for r in recipes if r.get("ingredients")),
        "problems": {p: sum(1 for r in recipes if p in r["problems"])
                     for p in sorted({p for r in recipes for p in r["problems"]})},
    }
    (BUILD / "source_stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(stats, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
