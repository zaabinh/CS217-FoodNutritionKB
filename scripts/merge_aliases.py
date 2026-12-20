"""Duyệt đề xuất phân loại thành phần của model con -> `curation/ingredient_aliases.json` theo SOT02 hiện hành.

Model chỉ đề xuất (pipeline.md 4.2.2); file này là bước duyệt bằng code. Dựng lại toàn bộ từ đề xuất, xác định:
1. `curation/proposals/ingredients_*.json` (mã SMILING 2013): `check()` với chỉ mục 2013 lưu trữ
   `data/archive/smiling_2013/build/sot02_index.json`, rồi áp `curation/alias_overrides.json`.
   Trùng tên giữa các file: file đứng trước (theo tên) thắng.
2. `remap()` sang BTP Việt Nam 2007: chỉ ghép tên Việt trùng chính xác và duy nhất; không fuzzy, không bỏ trạng thái
   (khô/chiên), không đổi vai trò; thương hiệu/nhiều thành phần không tự lấy mã. Chỉ đọc TÊN từ chỉ mục 2013.
3. `curation/proposals/vn2007/ingredients_*.json` (mã 2007, cùng hướng dẫn CLASSIFY_INGREDIENTS.md): `check()` với
   chỉ mục hiện hành, thắng kết quả bước 1–2; rồi `curation/alias_overrides_2007.json` hạ exact vào mã đang tranh chấp, rồi nâng các tên người duyệt đã nhận (`accept_single_candidate`, rồi từng dòng `curation/ambiguous_single_decisions.csv`) và áp alias người duyệt chốt từng tên (`reviewer_aliases`).
`check()`: enum vai trò/khớp/trạng thái, mã phải tồn tại, `exact` có đúng một mã; dị ứng/diet chỉ dùng ID catalog;
hạ `exact` độ tin cậy < 0,8 -> ambiguous, thương hiệu -> not_in_sot02. Đề xuất sai bị từ chối (tên đó vẫn chưa phân loại).

Ví dụ:
    python scripts/merge_aliases.py
Đầu vào: các file trên + build/sot02_index.json (prepare_data.py).
Đầu ra: curation/ingredient_aliases.json (`_meta.source_sha256` = SHA-256 CSV SOT02, build_dishes.py kiểm),
        build/alias_rejects.json, build/sot02_alias_migration.json (log bước 2).
Mã thoát: 0; 1 nếu không có đề xuất; 3 nếu thiếu chỉ mục.
"""
from __future__ import annotations

import copy
import csv
import datetime
import hashlib
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CURATION = ROOT / "curation"
sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_dishes import MATCHES, ROLES, key  # noqa: E402
from kb_facts import food_state  # noqa: E402

ARCHIVE_INDEX = ROOT / "data" / "archive" / "smiling_2013" / "build" / "sot02_index.json"

ALLERGENS = {a["id"] for a in json.loads((ROOT / "schema" / "catalogs.json").read_text(encoding="utf-8"))["allergen"]}
DIETS = {"diet_ordinary", "diet_vegetarian", "diet_vegan"}
STATUS = {"complete", "unknown"}
MIN_CONFIDENCE = 0.8
FIELDS = ("role", "match", "code", "candidates", "edible_as_listed", "multi", "brand_product", "allergen_ids",
          "allergen_status", "diet_compatible", "diet_status", "evidence", "confidence")


def check(p: dict, codes: set) -> tuple[dict | None, list[str]]:
    """Trả (mục đã duyệt, ghi chú) hoặc (None, lỗi). Không sửa ý nghĩa ngoài các phép hạ mức an toàn."""
    errors = [f"thiếu {f}" for f in FIELDS if f not in p]
    if errors:
        return None, errors
    if p["role"] not in ROLES:
        errors.append(f"role {p['role']!r}")
    if p["match"] not in MATCHES:
        errors.append(f"match {p['match']!r}")
    cands = [str(c) for c in (p["candidates"] or [])]
    if any(c not in codes for c in cands):
        errors.append(f"ứng viên không có trong SOT02: {[c for c in cands if c not in codes]}")
    if not set(p["allergen_ids"]) <= ALLERGENS:
        errors.append(f"allergen lạ {set(p['allergen_ids']) - ALLERGENS}")
    if not set(p["diet_compatible"]) <= DIETS or not p["diet_compatible"]:
        errors.append(f"diet {p['diet_compatible']}")
    if p["allergen_status"] not in STATUS or p["diet_status"] not in STATUS:
        errors.append("status")
    if not isinstance(p["confidence"], (int, float)) or not 0 <= p["confidence"] <= 1:
        errors.append("confidence")
    code = str(p["code"]) if p["code"] is not None else None
    if p["match"] == "exact" and code not in codes:
        errors.append(f"exact cần mã SOT02 hợp lệ, có {code!r}")
    if errors:
        return None, errors
    entry = {f: p[f] for f in FIELDS}
    entry.update(code=code, candidates=cands)
    notes = []
    if entry["match"] != "exact":
        entry["code"] = None
    elif entry["brand_product"]:
        entry.update(match="not_in_sot02", code=None)
        notes.append("sản phẩm thương hiệu không khớp mã đơn -> not_in_sot02")
    elif entry["confidence"] < MIN_CONFIDENCE:
        entry.update(match="ambiguous", candidates=sorted(set(cands) | {code}), code=None)
        notes.append(f"độ tin cậy {entry['confidence']} < {MIN_CONFIDENCE} -> ambiguous")
    entry["review_notes"] = notes
    return entry, notes


def remap(old_aliases, old_foods, new_foods):
    """Alias/mã cũ + thực phẩm mới -> (aliases mới, log); chỉ ghép tên Việt chính xác duy nhất."""
    names = defaultdict(list)
    for code, food in new_foods.items():
        names[key(food["name_vi"])].append(code)
    crosswalk = {code: names.get(key(food["name_vi"]), []) for code, food in old_foods.items()}
    out, log = {}, []
    for name, previous in old_aliases.items():
        entry = copy.deepcopy(previous)
        candidates = crosswalk.get(previous.get("code"), []) if previous["match"] == "exact" else names.get(name, [])
        allowed = previous["match"] in ("exact", "not_in_sot02") and not previous.get("multi") and not previous.get("brand_product")
        old_code = previous.get("code")
        entry.update(code=None, candidates=sorted({c for old in previous.get("candidates", []) for c in crosswalk.get(old, [])}))
        if allowed and len(candidates) == 1:
            code = candidates[0]
            old_state = food_state(old_foods[old_code]["name_en"]) if old_code in old_foods else "as_sold"
            new_state = new_foods[code]["food_state"]
            if old_state != new_state and "as_sold" not in (old_state, new_state):
                entry.update(match="state_mismatch", candidates=[code])
            else:
                entry.update(match="exact", code=code, candidates=[])
        elif previous["match"] == "exact":
            entry["match"] = "ambiguous" if candidates else "not_in_sot02"
            entry["candidates"] = candidates
        entry["source_edition"] = "vietnam_fct_2007"
        entry["evidence"] = previous.get("evidence", "") + f" | SOT02 2007: đối chiếu tên Việt chính xác; {old_code} -> {entry['code']}"
        out[name] = entry
        log.append({"name": name, "old_match": previous["match"], "old_code": old_code,
                    "new_match": entry["match"], "new_code": entry["code"], "candidates": entry["candidates"]})
    return out, log


def merge_files(files, codes, aliases, rejects):
    """Duyệt từng đề xuất trong files với tập mã codes, ghi vào aliases (file trước thắng); trả (số nhận, số hạ mức)."""
    added = downgraded = 0
    for f in files:
        for p in json.loads(f.read_text(encoding="utf-8")):
            k = key(p.get("key", ""))
            if not k or (k in aliases and aliases[k].get("proposal_file") != f.name):
                continue
            entry, notes = check(p, codes)
            if entry is None:
                rejects.append({"key": k, "file": f.name, "errors": notes})
                continue
            entry["proposal_file"] = f.name
            aliases[k] = entry
            added += 1
            downgraded += bool(notes)
    return added, downgraded


def accept_reviewed(k: str, entry: dict, accept: dict) -> None:
    """Nâng thành exact theo quyết định người duyệt: mỗi mã có một hoặc nhiều luật {key_regex, reason, also_from}.

    Mặc định chỉ áp cho ambiguous có đúng một ứng viên là mã đó; `also_from` (vd ["not_in_sot02"]) mở rộng sang match
    khác, nhưng không bao giờ cho tên gộp nhiều nguyên liệu hoặc sản phẩm thương hiệu.
    """
    cands = entry.get("candidates") or []
    for code, rules in accept.items():
        for rule in rules if isinstance(rules, list) else [rules]:
            single = entry["match"] == "ambiguous" and cands == [code]
            other = entry["match"] in rule.get("also_from", []) and not entry.get("multi") \
                and not entry.get("brand_product")
            if (single or other) and re.search(rule["key_regex"], k):
                entry.update(match="exact", code=code, candidates=[])
                entry.setdefault("review_notes", []).append("alias_overrides_2007 accept: " + rule["reason"])
                return


def main():
    index_path = ROOT / "build" / "sot02_index.json"
    if not index_path.exists() or not ARCHIVE_INDEX.exists():
        print("thiếu build/sot02_index.json (prepare_data.py) hoặc chỉ mục 2013 lưu trữ", file=sys.stderr)
        return 3
    index = json.loads(index_path.read_text(encoding="utf-8"))
    old_foods = json.loads(ARCHIVE_INDEX.read_text(encoding="utf-8"))["foods"]
    files = sorted((CURATION / "proposals").glob("ingredients_*.json"))
    files_2007 = sorted((CURATION / "proposals" / "vn2007").glob("ingredients_*.json"))
    if not files and not files_2007:
        print("không có đề xuất trong curation/proposals/", file=sys.stderr)
        return 1
    aliases, rejects = {}, []
    added, downgraded = merge_files(files, set(old_foods), aliases, rejects)
    # Quyết định duyệt của agent chính cho tên tần suất cao (có lý do), áp sau đề xuất, qua cùng bước check().
    overrides = json.loads((CURATION / "alias_overrides.json").read_text(encoding="utf-8"))["overrides"] \
        if (CURATION / "alias_overrides.json").exists() else {}
    for k, ov in overrides.items():
        entry, notes = check({**aliases.get(key(k), {}), **ov, "key": k}, set(old_foods))
        if entry is None:
            rejects.append({"key": k, "file": "alias_overrides.json", "errors": notes})
            continue
        entry["proposal_file"] = "alias_overrides.json"
        aliases[key(k)] = entry
    aliases, log = remap(aliases, old_foods, index["foods"])
    fresh = {}  # đề xuất theo mã 2007 thắng alias chuyển từ 2013
    added_2007, down_2007 = merge_files(files_2007, set(index["foods"]), fresh, rejects)
    demote_path = CURATION / "alias_overrides_2007.json"
    decisions = json.loads(demote_path.read_text(encoding="utf-8")) if demote_path.exists() else {}
    demote = decisions.get("demote_exact_codes", {})
    for entry in fresh.values():
        entry.update(source_edition="vietnam_fct_2007", proposal_file="vn2007/" + entry["proposal_file"])
        if entry["match"] == "exact" and entry["code"] in demote:
            entry.update(match="ambiguous", candidates=[entry["code"]], code=None)
            entry["review_notes"].append("alias_overrides_2007: " + demote[entry["candidates"][0]])
    aliases.update(fresh)
    for k, entry in aliases.items():
        accept_reviewed(k, entry, decisions.get("accept_single_candidate", {}))
    # Người duyệt chốt từng dòng của build/review/ambiguous_single.csv; reject thì giữ ambiguous (không tính).
    review_csv = CURATION / "ambiguous_single_decisions.csv"
    for row in csv.DictReader(review_csv.open(encoding="utf-8")) if review_csv.exists() else []:
        entry = aliases.get(key(row["key"]))
        if row["decision"] == "accept" and entry and entry["match"] == "ambiguous" \
                and (entry.get("candidates") or []) == [row["code"]]:
            entry.update(match="exact", code=row["code"], candidates=[])
            entry.setdefault("review_notes", []).append("ambiguous_single_decisions.csv accept: " + row["evidence"])
    for p in decisions.get("reviewer_aliases", []):   # alias người duyệt chốt cho từng tên: thắng mọi đề xuất
        entry, notes = check(p, set(index["foods"]))
        if entry is None:
            rejects.append({"key": p.get("key"), "file": "alias_overrides_2007.json", "errors": notes})
            continue
        if "mass_factor" in p:   # gram ghi ở trạng thái khác của mã (cơm chín -> gạo sống); nguồn ghi trong evidence
            factor = p["mass_factor"]
            if not isinstance(factor, (int, float)) or not 0 < factor <= 10:
                rejects.append({"key": p.get("key"), "file": "alias_overrides_2007.json", "errors": ["mass_factor"]})
                continue
            entry["mass_factor"] = factor
        entry.update(proposal_file="alias_overrides_2007.json", source_edition="vietnam_fct_2007")
        aliases[key(p["key"])] = entry
    guide = (CURATION / "CLASSIFY_INGREDIENTS.md").read_bytes()
    doc = {"_meta": {
        "description": "Vai trò và alias SOT02 của tên thành phần SOT01. Model con đề xuất theo "
                       "curation/CLASSIFY_INGREDIENTS.md; scripts/merge_aliases.py kiểm tra, hạ mức khi chưa chắc "
                       "và chuyển mã 2013 sang BTP 2007 bằng tên trùng chính xác.",
        "proposed_by": "sub-agent claude-opus-5-5", "guide_sha256": hashlib.sha256(guide).hexdigest(),
        "merged_at": datetime.date.today().isoformat(), "entries": len(aliases),
        "source_edition": "vietnam_fct_2007", "source_sha256": index["meta"]["sha256"],
        "migration": "Tên trùng chính xác; chưa phân loại thêm tên còn thiếu; không tái dùng hàm lượng 2013"},
        "aliases": aliases}
    out = CURATION / "ingredient_aliases.json"
    prev = json.loads(out.read_text(encoding="utf-8")) if out.exists() else None
    if prev and prev["_meta"] | {"merged_at": None} == doc["_meta"] | {"merged_at": None} \
            and prev["aliases"] == json.loads(json.dumps(aliases, ensure_ascii=False)):
        doc["_meta"]["merged_at"] = prev["_meta"]["merged_at"]   # không đổi thì giữ ngày: chạy lại không tạo diff
    out.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (ROOT / "build" / "alias_rejects.json").write_text(json.dumps(rejects, ensure_ascii=False, indent=1), encoding="utf-8")
    (ROOT / "build" / "sot02_alias_migration.json").write_text(json.dumps(log, ensure_ascii=False, indent=1) + "\n",
                                                                encoding="utf-8")
    exact = sum(a["match"] == "exact" for a in aliases.values())
    print(f"2013: nhận {added} (hạ mức {downgraded}); 2007: nhận {added_2007} (hạ mức {down_2007}); "
          f"từ chối {len(rejects)}; tổng {len(aliases)}, exact theo 2007: {exact}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
