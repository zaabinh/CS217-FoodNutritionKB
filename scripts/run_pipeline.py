"""Lệnh điều phối duy nhất của pipeline: chạy các bước theo stage, dừng ở bước lỗi đầu tiên.

Ví dụ:
    python scripts/run_pipeline.py all                 # prepare -> curate -> compute -> kb (không mạng)
    python scripts/run_pipeline.py --from compute      # compute -> kb
    python scripts/run_pipeline.py fetch               # crawl lại nguồn (cần mạng, lâu)
    python scripts/run_pipeline.py add https://monngonmoingay.com/canh-chua-ca-loc/   # thêm món mới

Stage (theo thứ tự):
    fetch   crawl_sot01.py, crawl_vdd.py                                    (P0, cần mạng; không nằm trong `all`)
    prepare prepare_data.py                                                 (P1 công thức + chỉ mục SOT02)
    curate  merge_aliases.py, merge_conversions.py                          (P2 áp quyết định duyệt ở curation/)
    compute build_dishes.py, estimate_dishes.py, export_references.py, review_queue.py   (P3 + tham chiếu + hàng đợi)
    kb      estimate_to_kb.py, generate_meals_menus.py --work build/v1, build_kb.py --work build/v1   (P4)
`add <url>...` = crawl_sot01.py --url <url>... -> prepare -> compute, rồi in số tên/đơn vị món mới cần duyệt và đường
dẫn CSV hàng đợi. Duyệt xong (curation/) thì chạy `all`.

Đầu ra: như từng script; log đầy đủ của mỗi bước ở build/logs/<script>.log (ghi đè mỗi lần chạy).
Mã thoát: 0 xong; mã thoát của bước lỗi đầu tiên; 2 tham số sai.
"""
import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
ROOT = SCRIPTS.parent
LOGS = ROOT / "build" / "logs"
sys.path.insert(0, str(SCRIPTS))

ORDER = ["fetch", "prepare", "curate", "compute", "kb"]
STEPS = {
    "fetch": [["crawl_sot01.py"], ["crawl_vdd.py"]],
    "prepare": [["prepare_data.py"]],
    "curate": [["merge_aliases.py"], ["merge_conversions.py"]],
    # build_dishes trước: estimate_dishes đọc build/dish_stats.json cho thống kê.
    "compute": [["build_dishes.py"], ["estimate_dishes.py"], ["export_references.py"], ["review_queue.py"]],
    "kb": [["estimate_to_kb.py"], ["generate_meals_menus.py", "--work", "build/v1"],
           ["build_kb.py", "--work", "build/v1"]],
}


def expand(stage, start=None):
    """Danh sách stage cần chạy. `all` bỏ fetch; `--from X` chạy X tới kb."""
    if start:
        return ORDER[ORDER.index(start):]
    return ORDER[1:] if stage == "all" else [stage]


def run_step(stage, argv):
    """Chạy một script bằng trình thông dịch hiện tại; in một dòng trạng thái. Trả mã thoát."""
    env = {**os.environ, "PYTHONIOENCODING": "utf-8",
           "PYTHONPATH": os.pathsep.join([str(ROOT / ".tmp" / "pdf_libs")] + [p for p in [os.environ.get("PYTHONPATH")] if p])}
    LOGS.mkdir(parents=True, exist_ok=True)
    log = LOGS / (Path(argv[0]).stem + ".log")
    t = time.time()
    with log.open("w", encoding="utf-8") as f:
        code = subprocess.run([sys.executable, str(SCRIPTS / argv[0]), *argv[1:]], cwd=ROOT, env=env,
                              stdout=f, stderr=subprocess.STDOUT).returncode
    lines = [ln for ln in log.read_text(encoding="utf-8", errors="replace").splitlines() if ln.strip()]
    last = lines[-1][:160] if lines else ""
    print(f"[{stage}] {' '.join(argv)}: {'OK' if code == 0 else f'LỖI {code}'} ({time.time() - t:.0f}s) {last}", flush=True)
    if code:
        print("\n".join(lines[-20:]) + f"\n(log: {log})", file=sys.stderr)
    return code


def run_stages(stages):
    for stage in stages:
        for argv in STEPS[stage]:
            code = run_step(stage, argv)
            if code:
                return code
    return 0


def report_new(urls):
    """In tình trạng các món vừa thêm và số dòng hàng đợi duyệt."""
    from build_dishes import BUILD, CURATION  # noqa: E402
    from review_queue import OUT, read_csv, unit_blockers, unresolved_names  # noqa: E402
    aliases = json.loads((CURATION / "ingredient_aliases.json").read_text(encoding="utf-8"))["aliases"]
    foods = json.loads((BUILD / "sot02_index.json").read_text(encoding="utf-8"))["foods"]
    dishes = [json.loads(line) for line in (BUILD / "estimate" / "dishes.jsonl").read_text(encoding="utf-8").splitlines()
              if line]
    new = [d for d in dishes if d["url"] in set(urls)]
    for url in urls:
        d = next((d for d in new if d["url"] == url), None)
        print(f"  {url}: " + ("không parse được (xem build/recipes.jsonl)" if d is None else
                              f"{d['name']}: {'đủ nguyên liệu chính' if d['main_complete'] else 'chưa đủ nguyên liệu chính'}, "
                              f"tính {d['counted']}/{d['listed']} dòng"))
    names, units = unresolved_names(new, aliases), unit_blockers(new, foods)
    print(f"Món mới: {len(names)} tên nguyên liệu chưa ghép nguồn, {len(units)} cặp (mã, đơn vị) thiếu hệ số.")
    for label, rows in (("tên", names), ("đơn vị", units)):
        if rows:
            print(f"  {label}: " + "; ".join(r["key"] for r in rows))
    for name in ("unresolved_names.csv", "unit_blockers.csv", "passed_dishes.csv"):
        path = OUT / name
        print(f"  {path} ({len(read_csv(path))} dòng)")
    print("Duyệt xong (cập nhật curation/) thì chạy: python scripts/run_pipeline.py all")


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):   # console Windows mặc định cp1252, không in được tiếng Việt
        stream.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("stage", nargs="?", default="all", choices=ORDER + ["all", "add"])
    ap.add_argument("urls", nargs="*", help="chỉ dùng với `add`: URL công thức monngonmoingay.com")
    ap.add_argument("--from", dest="start", choices=ORDER, help="chạy từ stage này tới kb (dùng với `all`)")
    args = ap.parse_args(argv)
    if (args.stage == "add") != bool(args.urls) or (args.start and args.stage != "all"):
        ap.error("`add` cần ít nhất một URL; URL chỉ dùng với `add`; --from chỉ dùng với `all`")
    if args.stage != "add":
        return run_stages(expand(args.stage, args.start))
    from crawl_sot01 import add_urls  # noqa: E402
    try:
        urls = add_urls([], args.urls)[1]
    except ValueError as e:
        ap.error(str(e))
    code = run_step("fetch", ["crawl_sot01.py"] + [x for u in urls for x in ("--url", u)]) \
        or run_stages(["prepare", "compute"])
    if code == 0:
        report_new(urls)
    return code


if __name__ == "__main__":
    sys.exit(main())
