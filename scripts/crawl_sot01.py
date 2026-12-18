"""Crawl lịch sự các trang công thức Món Ngon Mỗi Ngày (SOT01) vào cache cục bộ.

Chỉ tải HTML về `build/cache/html/` (gitignore, không phát hành). Việc đọc
dữ kiện nằm ở `recipe_parser.py`. Chạy lại sẽ bỏ qua URL đã có trong cache,
nên có thể dừng/tiếp tục bất cứ lúc nào.

Ví dụ:
    python scripts/crawl_sot01.py --limit 30        # chạy thử 30 URL
    python scripts/crawl_sot01.py                    # duyệt toàn bộ sitemap món

Đầu vào: https://monngonmoingay.com/sitemap_index.xml (lọc monan-sitemapN.xml).
Đầu ra: build/urls.json, build/cache/html/<sha1(url)>.html, build/cache/index.jsonl,
        build/crawl_state.json và khối crawl-status trong CHECKPOINT.md.
Mã thoát: 0 xong/hết giới hạn, 2 bị từ chối (403 hoặc 429 liên tiếp).

Quy tắc (pipeline mục 3.1): một worker, cách nhau >= 2 s, timeout 15 s, thử lại
tối đa 2 lần với lỗi tạm thời, tôn trọng Retry-After.
"""
import argparse
import hashlib
import json
import re
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build"
CACHE = BUILD / "cache" / "html"
INDEX = BUILD / "cache" / "index.jsonl"
HOST = "monngonmoingay.com"
SITEMAP_INDEX = f"https://{HOST}/sitemap_index.xml"
SM_NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
UA = "CS217-FoodNutritionKB-course-crawler (+educational, 1 req/2s)"
DELAY_S, TIMEOUT_S, RETRIES = 2.0, 15, 2


class Refused(Exception):
    """Máy chủ từ chối (403) hoặc liên tục 429: phải dừng crawl."""


def canonical_url(url):
    """Chuẩn hóa URL cùng host: https, bỏ query/fragment, giữ slug thật (kể cả `-2/`).

    Trả None nếu URL ngoài host.
    """
    p = urlsplit(url.strip())
    if p.netloc.lower().removeprefix("www.") != HOST:
        return None
    path = p.path if p.path.endswith("/") else p.path + "/"
    return urlunsplit(("https", HOST, path, "", ""))


def recipe_urls_from_sitemap(xml_text):
    """Lấy `url/loc` trực tiếp (bỏ image:loc), lọc ngoài host và trang danh mục /mon-an/."""
    out = []
    for url in ET.fromstring(xml_text).findall(f"{SM_NS}url"):
        loc = url.find(f"{SM_NS}loc")
        c = canonical_url(loc.text) if loc is not None and loc.text else None
        if c and not urlsplit(c).path.startswith("/mon-an/") and urlsplit(c).path != "/":
            out.append(c)
    return out


def monan_sitemaps(index_xml):
    """Danh sách sitemap món từ sitemap_index, lọc tên `^monan-sitemap[0-9]*\\.xml$`, không hard-code số trang."""
    locs = [e.text.strip() for e in ET.fromstring(index_xml).iter(f"{SM_NS}loc")]
    return [u for u in locs if re.fullmatch(r"monan-sitemap[0-9]*\.xml", u.rsplit("/", 1)[-1])]


def fetch(url, state):
    """GET có retry. Trả (status, text). Ném Refused khi bị chặn."""
    for attempt in range(RETRIES + 1):
        wait = max(0.0, state["next_ok"] - time.time())
        time.sleep(wait)
        state["next_ok"] = time.time() + DELAY_S
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=TIMEOUT_S) as r:
                state["n429"] = 0
                return r.status, r.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as e:
            if e.code == 403:
                raise Refused(f"403 tại {url}")
            if e.code == 429:
                state["n429"] += 1
                if state["n429"] >= 3:
                    raise Refused("429 liên tiếp")
                state["next_ok"] = time.time() + float(e.headers.get("Retry-After") or 30)
                continue
            if e.code >= 500 and attempt < RETRIES:
                continue
            return e.code, ""
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if attempt < RETRIES:
                continue
            return None, ""
    return None, ""


def cache_path(url):
    return CACHE / (hashlib.sha1(url.encode()).hexdigest() + ".html")


def load_index():
    """Đọc index cache: url -> bản ghi gần nhất."""
    done = {}
    if INDEX.exists():
        for line in INDEX.read_text(encoding="utf-8").splitlines():
            rec = json.loads(line)
            done[rec["url"]] = rec
    return done


def write_status(summary):
    """Lưu checkpoint crawl ra build/crawl_state.json và khối crawl-status trong CHECKPOINT.md."""
    (BUILD / "crawl_state.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    cp = ROOT / "CHECKPOINT.md"
    if cp.exists():
        text = cp.read_text(encoding="utf-8")
        line = (f"{summary['updated']}: {summary['fetched_ok']} trang OK / {summary['seen']} đã xét / "
                f"{summary['total_urls']} URL sitemap; lỗi {summary['errors']}; trạng thái {summary['status']}")
        text = re.sub(r"(<!-- crawl-status -->\n).*?(\n<!-- /crawl-status -->)", lambda m: m.group(1) + line + m.group(2),
                      text, flags=re.S)
        cp.write_text(text, encoding="utf-8")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--limit", type=int, default=None, help="Số URL tối đa xét trong lần chạy (mặc định: tất cả)")
    ap.add_argument("--batch", type=int, default=25, help="Lưu checkpoint sau mỗi N URL")
    args = ap.parse_args(argv)
    CACHE.mkdir(parents=True, exist_ok=True)
    state = {"next_ok": 0.0, "n429": 0}

    urls_file = BUILD / "urls.json"
    if urls_file.exists():
        urls = json.loads(urls_file.read_text(encoding="utf-8"))["urls"]
    else:
        _, idx = fetch(SITEMAP_INDEX, state)
        sitemaps = monan_sitemaps(idx)
        urls = set()
        for sm in sitemaps:
            status, text = fetch(sm, state)
            if status == 200:
                urls.update(recipe_urls_from_sitemap(text))
        urls = sorted(urls)  # thứ tự ổn định để resume và chọn món theo URL
        urls_file.write_text(json.dumps({"sitemaps": sitemaps, "fetched_at": now(), "urls": urls},
                                        ensure_ascii=False, indent=1), encoding="utf-8")

    done = load_index()
    todo = [u for u in urls if u not in done]
    if args.limit is not None:
        todo = todo[: args.limit]
    summary = {"total_urls": len(urls), "seen": len(done), "errors": sum(1 for r in done.values() if r["status"] != 200),
               "fetched_ok": sum(1 for r in done.values() if r["status"] == 200), "status": "running", "updated": now()}
    code = 0
    with INDEX.open("a", encoding="utf-8") as idx_out:
        try:
            for i, url in enumerate(todo, 1):
                status, html = fetch(url, state)
                rec = {"url": url, "status": status, "fetched_at": now()}
                if status == 200 and html:
                    cache_path(url).write_text(html, encoding="utf-8")
                    rec["sha256"] = hashlib.sha256(html.encode("utf-8")).hexdigest()
                    summary["fetched_ok"] += 1
                else:
                    summary["errors"] += 1
                idx_out.write(json.dumps(rec, ensure_ascii=False) + "\n")
                idx_out.flush()
                summary["seen"] += 1
                if i % args.batch == 0:
                    summary["updated"] = now()
                    write_status(summary)
                    print(f"[crawl] {summary['seen']}/{len(urls)} ok={summary['fetched_ok']} err={summary['errors']}", flush=True)
        except Refused as e:
            summary["status"] = f"refused: {e}"
            code = 2
    if code == 0:
        summary["status"] = "done" if summary["seen"] >= len(urls) else "partial (limit)"
    summary["updated"] = now()
    write_status(summary)
    print(json.dumps(summary, ensure_ascii=False))
    return code


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


if __name__ == "__main__":
    sys.exit(main())
