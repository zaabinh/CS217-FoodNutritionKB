"""Sinh lại hàng đợi duyệt (P2) từ dữ liệu hiện tại; giữ quyết định người duyệt đã điền theo khóa.

Ví dụ:
    python scripts/review_queue.py

Đầu vào: build/estimate/dishes.jsonl (estimate_dishes.py), build/dishes.json (build_dishes.py, cột strict_p3),
         build/sot02_index.json, curation/ingredient_aliases.json, bản cũ của chính các CSV dưới đây (giữ quyết định).
Đầu ra (UTF-8 BOM, cột đầu `decision (accept/reject)`, khóa giữ quyết định ghi trong ngoặc):
         build/review/unresolved_names.csv          (key) tên chưa ghép được nguồn nào đang chặn dòng chính
                                                    (vai trò required/unknown, không mã BTP/Viện/USDA, bỏ dòng vì
                                                    unresolved_food, unknown_unit hoặc uncertain_amount)
         build/review/ingredient_aliases_audited.csv (key) toàn bộ curation/ingredient_aliases.json
         build/review/passed_dishes.csv             (url) món main_complete, sắp theo tên
         build/review/unit_blockers.csv             (key = "<mã>|<đơn vị>", như khóa curation/conversions.json)
                                                    cặp mã-đơn vị thiếu hệ số trên dòng chính; mã usda_<NDB> nếu chỉ ghép USDA
Quyết định của khóa không còn trong hàng đợi bị bỏ (đã xử lý xong) và được đếm trong dòng in ra.
Không sinh lại ambiguous_single.csv / vdd_candidates.csv: đã duyệt xong, quyết định nằm ở curation/.
Mã thoát: 0; 3 thiếu đầu vào.
"""
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_dishes import BUILD, CURATION, MASS, key  # noqa: E402

DECISION = "decision (accept/reject)"
OUT = BUILD / "review"
MAIN_ROLES = ("required", "unknown")
UNRESOLVED_SKIPS = ("unresolved_food", "unknown_unit", "uncertain_amount")


def merge_decisions(rows, old_rows, key_col):
    """Gán lại quyết định đã điền theo khóa. Trả (rows có cột DECISION, số quyết định bị bỏ vì khóa không còn)."""
    old = {r[key_col]: r[DECISION] for r in old_rows if (r.get(DECISION) or "").strip()}
    keys = set()
    for r in rows:
        r[DECISION] = old.get(r[key_col], "")
        keys.add(r[key_col])
    return rows, sum(k not in keys for k in old)


def read_csv(path):
    """Các dòng của CSV (UTF-8, có hoặc không BOM); thiếu file thì rỗng."""
    if not path.exists():
        return []
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_queue(name, cols, rows, key_col):
    """Ghi build/review/<name> giữ quyết định của bản cũ. Trả số quyết định bị bỏ."""
    path = OUT / name
    rows, dropped = merge_decisions(rows, read_csv(path), key_col)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, [DECISION] + cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    return dropped


def unresolved_names(dishes, aliases):
    groups = defaultdict(lambda: {"lines": 0, "urls": set(), "raw": None})
    for d in dishes:
        for r in d["ingredients"]:
            if r["role"] in MAIN_ROLES and r.get("skip") in UNRESOLVED_SKIPS and not (r["sot02"] or r["ndb_no"]):
                g = groups[key(r["name"])]
                g["lines"] += 1
                g["urls"].add(d["url"])
                g["raw"] = g["raw"] or r["raw"]
    rows = [{"key": k, "main_lines": g["lines"], "dishes": len(g["urls"]), "example_raw": g["raw"],
             "alias_match": aliases.get(k, {}).get("match", ""),
             "alias_candidates": " ".join(aliases.get(k, {}).get("candidates") or [])} for k, g in groups.items()]
    return sorted(rows, key=lambda r: (-r["main_lines"], r["key"]))


def audited_aliases(aliases, foods):
    return [{"key": k, "role": a["role"], "match": a["match"], "code": a.get("code") or "",
             "name_vi": foods.get(a.get("code"), {}).get("name_vi", ""),
             "candidates": " ".join(a.get("candidates") or []),
             "source": a.get("proposal_file", ""), "review_notes": " | ".join(a.get("review_notes") or [])}
            for k, a in sorted(aliases.items())]


def passed_dishes(dishes, strict):
    rows = []
    for d in dishes:
        if not d["main_complete"]:
            continue
        t = d["totals"]
        rnd = lambda tag: round(t[tag], 1) if t.get(tag) is not None else None  # noqa: E731
        rows.append({"name": d["name"], "url": d["url"], "strict_p3": d["canonical"] in strict,
                     "counted": d["counted"], "listed": d["listed"], "counted_grams": round(d["counted_grams"]),
                     "kcal": rnd("ENERC"), "protein_g": rnd("PROTCNT"), "fat_g": rnd("FAT"), "carb_g": rnd("CHOCDF"),
                     "counted_lines": " | ".join(f"{r['name']} {round(r['grams'])} g [{r['sot02'] or ('USDA ' + r['ndb_no'] if r['ndb_no'] else 'món ' + r.get('component_dish', ''))}]"
                                                 for r in d["ingredients"] if "grams" in r),
                     "skipped_lines": " | ".join(f"{r['name']}: {r.get('missing_amount_category') or r['skip']}"
                                                 for r in d["ingredients"] if "grams" not in r and r["role"] != "discard")})
    return sorted(rows, key=lambda r: (r["name"] or "", r["url"]))


def unit_blockers(dishes, foods):
    groups = {}
    for d in dishes:
        for r in d["ingredients"]:
            if r["role"] not in MAIN_ROLES or r.get("skip") != "unknown_unit" or not (r["sot02"] or r["ndb_no"]):
                continue
            code = r["sot02"] or f"usda_{r['ndb_no']}"
            for unit in dict.fromkeys(u for u in r.get("units", []) if u not in MASS and u not in ("ml", "l")):
                g = groups.setdefault(f"{code}|{unit}", {"key": f"{code}|{unit}", "code": code, "unit": unit,
                                                         "name_vi": foods.get(r["sot02"], {}).get("name_vi")
                                                         or r.get("usda_name"), "lines": 0, "urls": set(),
                                                         "example_raw": r["raw"]})
                g["lines"] += 1
                g["urls"].add(d["url"])
    rows = [{**g, "dishes": len(g.pop("urls"))} for g in groups.values()]
    return sorted(rows, key=lambda r: (-r["lines"], r["key"]))


def main():
    paths = [BUILD / "estimate" / "dishes.jsonl", BUILD / "dishes.json", BUILD / "sot02_index.json",
             CURATION / "ingredient_aliases.json"]
    if not all(p.exists() for p in paths):
        print("thiếu đầu vào: " + ", ".join(str(p) for p in paths if not p.exists()), file=sys.stderr)
        return 3
    read = lambda p: json.loads(p.read_text(encoding="utf-8"))  # noqa: E731
    dishes = [json.loads(line) for line in paths[0].read_text(encoding="utf-8").splitlines() if line]
    strict = {d["canonical"] for d in read(paths[1])["dishes"]}
    foods = read(paths[2])["foods"]
    aliases = read(paths[3])["aliases"]
    OUT.mkdir(parents=True, exist_ok=True)
    queues = {
        "unresolved_names.csv": (["key", "main_lines", "dishes", "example_raw", "alias_match", "alias_candidates"],
                                 unresolved_names(dishes, aliases), "key"),
        "ingredient_aliases_audited.csv": (["key", "role", "match", "code", "name_vi", "candidates", "source",
                                            "review_notes"], audited_aliases(aliases, foods), "key"),
        "passed_dishes.csv": (["name", "url", "strict_p3", "counted", "listed", "counted_grams", "kcal", "protein_g",
                               "fat_g", "carb_g", "counted_lines", "skipped_lines"], passed_dishes(dishes, strict), "url"),
        "unit_blockers.csv": (["key", "code", "unit", "name_vi", "lines", "dishes", "example_raw"],
                              unit_blockers(dishes, foods), "key"),
    }
    for name, (cols, rows, key_col) in queues.items():
        dropped = write_queue(name, cols, rows, key_col)
        decided = sum(bool(r[DECISION]) for r in rows)
        print(f"{OUT / name}: {len(rows)} dòng, {decided} đã có quyết định"
              + (f", bỏ {dropped} quyết định của khóa không còn" if dropped else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
