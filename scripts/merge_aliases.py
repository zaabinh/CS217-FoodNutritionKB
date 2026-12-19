"""Kiểm tra đề xuất phân loại thành phần của model con rồi gộp vào `curation/ingredient_aliases.json`.

Model chỉ đề xuất (pipeline.md 4.2.2); file này là bước duyệt bằng code:
- enum vai trò/khớp/trạng thái, mã SOT02 phải tồn tại, `exact` phải có đúng một mã, mã ứng viên tồn tại;
- dị ứng/diet chỉ dùng ID trong catalogs.json;
- hạ `exact` có độ tin cậy < 0,8 hoặc là sản phẩm thương hiệu xuống `ambiguous`/`not_in_sot02` (ghi lý do);
- đề xuất sai cấu trúc bị từ chối, ghi vào build/alias_rejects.json; tên đó vẫn chưa phân loại -> công thức review.

Ví dụ:
    python scripts/merge_aliases.py                     # gộp curation/proposals/ingredients_*.json
Đầu ra: curation/ingredient_aliases.json (giữ mục đã có, thêm mục mới), build/alias_rejects.json.
Mã thoát: 0; 1 nếu không có đề xuất nào.
"""
from __future__ import annotations

import datetime
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CURATION = ROOT / "curation"
sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_dishes import MATCHES, ROLES, key  # noqa: E402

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


def main():
    index = json.loads((ROOT / "build" / "sot02_index.json").read_text(encoding="utf-8"))
    if index["meta"].get("date") == "2007":
        print("Các proposals hiện có thuộc SOT02 2013; dùng remap_sot02_aliases.py và duyệt theo bảng 2007.", file=sys.stderr)
        return 3
    codes = set(index["foods"])
    files = sorted((CURATION / "proposals").glob("ingredients_*.json"))
    if not files:
        print("không có đề xuất trong curation/proposals/", file=sys.stderr)
        return 1
    out_path = CURATION / "ingredient_aliases.json"
    doc = json.loads(out_path.read_text(encoding="utf-8")) if out_path.exists() else {"_meta": {}, "aliases": {}}
    guide = (CURATION / "CLASSIFY_INGREDIENTS.md").read_bytes()
    rejects, added, downgraded = [], 0, 0
    for f in files:
        for p in json.loads(f.read_text(encoding="utf-8")):
            k = key(p.get("key", ""))
            if not k or (k in doc["aliases"] and doc["aliases"][k].get("proposal_file") != f.name):
                continue
            entry, notes = check(p, codes)
            if entry is None:
                rejects.append({"key": k, "file": f.name, "errors": notes})
                continue
            entry["proposal_file"] = f.name
            doc["aliases"][k] = entry
            added += 1
            downgraded += bool(notes)
    # Quyết định duyệt của agent chính cho tên tần suất cao (có lý do), áp sau đề xuất, qua cùng bước check().
    overrides = json.loads((CURATION / "alias_overrides.json").read_text(encoding="utf-8"))["overrides"] \
        if (CURATION / "alias_overrides.json").exists() else {}
    for k, ov in overrides.items():
        base = doc["aliases"].get(key(k), {})
        entry, notes = check({**base, **ov, "key": k}, codes)
        if entry is None:
            rejects.append({"key": k, "file": "alias_overrides.json", "errors": notes})
            continue
        entry["proposal_file"] = "alias_overrides.json"
        doc["aliases"][key(k)] = entry
    doc["_meta"] = {
        "description": "Vai trò và alias SOT02 của tên thành phần SOT01. Model con đề xuất theo "
                       "curation/CLASSIFY_INGREDIENTS.md; scripts/merge_aliases.py kiểm tra và hạ mức khi chưa chắc.",
        "proposed_by": "sub-agent claude-opus-5-5", "guide_sha256": hashlib.sha256(guide).hexdigest(),
        "merged_at": datetime.date.today().isoformat(), "entries": len(doc["aliases"]),
    }
    out_path.write_text(json.dumps(doc, ensure_ascii=False, indent=1, sort_keys=False), encoding="utf-8")
    (ROOT / "build" / "alias_rejects.json").write_text(json.dumps(rejects, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"thêm {added} (hạ mức {downgraded}), từ chối {len(rejects)}, tổng {len(doc['aliases'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
