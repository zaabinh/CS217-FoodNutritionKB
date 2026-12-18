"""Bước cuối của pipeline: ghép các bước đã duyệt thành bốn JSON trong build/kb/, kiểm tra và ghi báo cáo.

Ví dụ:
    python scripts/build_kb.py            # ghi build/kb/*.json và build/build_report.json

Đầu vào: build/sot02_index.json, build/dishes.json, build/meals_menus.json, curation/users_approved.json (nếu có),
         build/dish_stats.json, build/source_stats.json, build/crawl_state.json.
Đầu ra:  build/kb/{concepts,relations,rules,facts}.json; build/build_report.json gồm trạng thái PASS/BLOCKED và
         các số liệu mục 9.3 (URL đã xét, công thức hợp lệ, mã dùng, nguyên liệu gây loại, tỷ lệ thiếu theo chất,
         chênh lệch quota, tình trạng model con).
Mã thoát: 0 khi build/kb hợp lệ (kể cả BLOCKED vì quota); 1 khi validator báo lỗi; 3 thiếu đầu vào.
Không ghi vào kb/: chỉ thay kb/ khi báo cáo PASS (pipeline.md 9.3).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "build"
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from kb_facts import assemble, write_kb  # noqa: E402
from kb_loader import load_raw  # noqa: E402
from validate_kb import errors_only, summary, validate  # noqa: E402

TARGETS = {"dish": 150, "meal": 120, "menu": 30, "user_profile": 30}


def read(path, default=None):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def main():
    foods = read(BUILD / "sot02_index.json")
    dishes_doc = read(BUILD / "dishes.json")
    if foods is None or dishes_doc is None:
        print("thiếu build/sot02_index.json hoặc build/dishes.json", file=sys.stderr)
        return 3
    mm = read(BUILD / "meals_menus.json", {"meals": [], "menus": [], "stats": {}})
    users_doc = read(ROOT / "curation" / "users_approved.json")
    users = users_doc["users"] if users_doc else []
    facts = assemble(foods["foods"], dishes_doc["dishes"], mm["meals"], mm["menus"], users,
                     notes=["Dựng từ SOT01 (monngonmoingay.com) + SOT02 (SMILING Vietnam FCT) theo data/pipeline.md."])
    write_kb(BUILD / "kb", facts)
    raw = load_raw(BUILD / "kb")
    issues = validate(raw)
    errors = errors_only(issues)
    counts = summary(raw)["entities"]
    nc = raw["facts"]["entities"]["nutrient_content"]
    missing = {}
    for n in raw["facts"]["entities"]["nutrient"]:
        tag = n["tagname"].lower()
        rows = [x for x in nc if x["id"].endswith("_" + tag)]
        missing[n["tagname"]] = f"{sum(x['value'] is None for x in rows)}/{len(rows)}"
    dish_stats = read(BUILD / "dish_stats.json", {})
    quota_gap = {k: {"actual": counts.get(k, 0), "target": t, "missing": max(t - counts.get(k, 0), 0)}
                 for k, t in TARGETS.items()}
    blocked = [k for k, v in quota_gap.items() if v["missing"]]
    report = {
        "status": "BLOCKED" if blocked or errors else "PASS",
        "blocked_on": blocked,
        "validator": {"errors": len(errors), "warnings": len(issues) - len(errors),
                      "first_errors": [str(i) for i in errors[:10]]},
        "entities": counts,
        "quota": quota_gap,
        "role_quota": dish_stats.get("quota"),
        "crawl": read(BUILD / "crawl_state.json"),
        "sources": read(BUILD / "source_stats.json"),
        "recipes": {k: dish_stats.get(k) for k in ("recipes", "valid", "selected", "status", "issues")},
        "top_blocking_ingredients": dish_stats.get("top_blocking_ingredients"),
        "sot02_codes_used": len(raw["facts"]["entities"]["food"]),
        "nutrient_missing_in_used_foods": missing,
        "meals_menus": mm.get("stats"),
        "users": "approved" if users_doc else "user_generation_pending",
    }
    (BUILD / "build_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("status", "blocked_on", "validator", "entities", "users")},
                     ensure_ascii=False))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
