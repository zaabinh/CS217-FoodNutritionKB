"""Bước 1 của pipeline: chỉ mục SOT02 và `build/recipes.jsonl` từ cache crawl SOT01.

Ví dụ:
    python scripts/prepare_data.py            # đọc SOT02 + mọi trang đã cache
    python scripts/prepare_data.py --sot02-only

Đầu vào: data/nutrition_raw.csv hoặc data/csv/nutrition_raw.csv (SOT02),
         build/urls.json + build/cache/ (do crawl_sot01.py tạo).
Đầu ra:  build/sot02_index.json  (164 mã, metadata nguồn, kiểm tra Atwater)
         build/recipes.jsonl     (một dòng/URL: dữ kiện, không lưu quy trình làm tri thức KB)
         build/source_stats.json (thống kê nguồn)
Mã thoát: 0 thành công; 3 thiếu SOT02 (`missing_sot02`).
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sot02  # noqa: E402
from crawl_sot01 import BUILD, cache_path, load_index  # noqa: E402
from recipe_parser import parse_recipe  # noqa: E402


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


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sot02-only", action="store_true")
    args = ap.parse_args(argv)
    BUILD.mkdir(exist_ok=True)
    path = sot02.find_csv()
    if path is None:
        print("missing_sot02: không thấy data/nutrition_raw.csv hoặc data/csv/nutrition_raw.csv", file=sys.stderr)
        return 3
    index = sot02.load_index(path)
    (BUILD / "sot02_index.json").write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"SOT02: {len(index['foods'])} mã, sha256={index['meta']['sha256'][:12]}…, "
          f"Atwater lệch >0.5: {len(index['meta']['atwater_outliers'])}")
    if args.sot02_only:
        return 0
    recipes = build_recipes()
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
