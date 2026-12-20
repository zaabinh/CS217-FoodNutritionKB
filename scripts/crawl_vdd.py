"""Tải CSDL thực phẩm và món ăn của Viện Dinh dưỡng (viendinhduong.vn) qua API JSON công khai (robots.txt cho phép /).

Ví dụ:
    python scripts/crawl_vdd.py                       # ghi data/raw/viendinhduong/
    python scripts/crawl_vdd.py --out build/vdd_test  # thử vào thư mục khác, không ghi đè bản đang dùng
    python scripts/crawl_vdd.py --images              # chỉ tải ảnh món (có bảng thành phần + gram) vào <out>/images/

Đầu vào: https://viendinhduong.vn/api/fe/foodNatunal/getPageFoodData (thực phẩm, ~853 mã, theo 100 g),
         https://viendinhduong.vn/api/fe/tool/getPageFoodData (món ăn, ~1092 món, theo khẩu phần),
         /api/fe/tool/apiGetListFoodCategory (nhóm món), /api/fe/food/regions (vùng).
Đầu ra:  <out>/foods.json, <out>/dishes.json {"source", "retrieved" (YYYY-MM-DD), "total", "data"};
         <out>/food_categories.json, <out>/regions.json (nguyên như API trả).
Mã thoát: 0 xong; 1 lỗi mạng/HTTP (không ghi file dở).
Ảnh: <out>/images/<code>.<đuôi>, bỏ qua ảnh đã có; robots.txt cho phép /storage/app/uploads/public/.

Lịch sự: một luồng, cách nhau 1 s, trang 100 bản ghi, dừng khi đã đủ `total`.
"""
import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "raw" / "viendinhduong"
API = "https://viendinhduong.vn/api/fe"
PAGED = {"foods": f"{API}/foodNatunal/getPageFoodData", "dishes": f"{API}/tool/getPageFoodData"}
PLAIN = {"food_categories": f"{API}/tool/apiGetListFoodCategory", "regions": f"{API}/food/regions"}
HEADERS = {"User-Agent": "Mozilla/5.0 (academic research crawler)", "Accept": "application/json"}
DELAY_S, TIMEOUT_S, PAGE_SIZE = 1.0, 30, 100


def get_json(url):
    time.sleep(DELAY_S)
    with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=TIMEOUT_S) as r:
        return json.loads(r.read().decode("utf-8"))


def fetch_all(url, get=get_json):
    """Đọc lần lượt các trang tới khi số bản ghi >= total (hoặc trang rỗng). Trả (total, data)."""
    data, page, total = [], 1, None
    while total is None or len(data) < total:
        doc = get(f"{url}?page={page}&pageSize={PAGE_SIZE}")
        total = doc["total"]
        if not doc["data"]:
            break
        data += doc["data"]
        page += 1
    return total, data


def download_images(dishes, out_dir, get=None):
    """Tải ảnh minh họa của từng món (ảnh ghi "Thành phần" kèm gram/khẩu phần). Bỏ qua ảnh đã có. Trả số ảnh mới."""
    def fetch(url):
        time.sleep(DELAY_S)
        with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=TIMEOUT_S) as r:
            return r.read()
    get = get or fetch
    out_dir.mkdir(parents=True, exist_ok=True)
    new = 0
    for d in dishes:
        image = d.get("image") or ""
        if not image.startswith("/storage/app/uploads/public/"):
            continue
        target = out_dir / f"{d['code']}{Path(image).suffix}"
        if target.exists():
            continue
        target.write_bytes(get("https://viendinhduong.vn" + image))
        new += 1
    return new


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=OUT, help="thư mục ghi (mặc định data/raw/viendinhduong)")
    ap.add_argument("--images", action="store_true", help="chỉ tải ảnh món từ <out>/dishes.json đã có")
    args = ap.parse_args(argv)
    out = args.out
    if args.images:
        dishes = json.loads((out / "dishes.json").read_text(encoding="utf-8"))["data"]
        try:
            print(f"[vdd] ảnh mới: {download_images(dishes, out / 'images')}")
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            print(f"lỗi tải ảnh: {e}", file=sys.stderr)
            return 1
        return 0
    docs = {}
    try:
        for name, url in PAGED.items():
            total, data = fetch_all(url)
            docs[name] = {"source": url, "retrieved": date.today().isoformat(), "total": total, "data": data}
            print(f"[vdd] {name}: {len(data)}/{total}", flush=True)
        for name, url in PLAIN.items():
            docs[name] = get_json(url)
    except (urllib.error.URLError, TimeoutError, ConnectionError, json.JSONDecodeError, KeyError) as e:
        print(f"lỗi tải viendinhduong.vn: {e}", file=sys.stderr)
        return 1
    out.mkdir(parents=True, exist_ok=True)
    for name, doc in docs.items():
        (out / f"{name}.json").write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
