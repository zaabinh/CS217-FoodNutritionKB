"""Chuyển alias đã duyệt sang SOT02 2007 bằng tên trùng chính xác, giữ vai trò/định lượng.

Chạy: python scripts/remap_sot02_aliases.py
Input: data/archive/smiling_2013/{build/sot02_index.json,curation/ingredient_aliases.json},
       build/sot02_index.json mới. Chỉ đọc TÊN từ chỉ mục cũ, không lấy hàm lượng cũ.
Output: curation/ingredient_aliases.json; build/sot02_alias_migration.json.
Không fuzzy, không bỏ trạng thái như khô/chiên, không đổi vai trò hoặc hệ số dụng cụ.
"""
import copy
import json
from collections import defaultdict
from pathlib import Path

from build_dishes import key
from kb_facts import food_state

ROOT = Path(__file__).resolve().parents[1]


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


def main():
    """Đọc snapshot cũ/mới, tái tạo alias ổn định và ghi báo cáo; không đọc cache web hay crawl."""
    archive = ROOT / "data/archive/smiling_2013"
    old = json.loads((archive / "curation/ingredient_aliases.json").read_text(encoding="utf-8"))
    old_foods = json.loads((archive / "build/sot02_index.json").read_text(encoding="utf-8"))["foods"]
    new = json.loads((ROOT / "build/sot02_index.json").read_text(encoding="utf-8"))
    aliases, log = remap(old["aliases"], old_foods, new["foods"])
    doc = {"_meta": {**old["_meta"], "source_edition": "vietnam_fct_2007", "source_sha256": new["meta"]["sha256"],
                     "migration": "Tên trùng chính xác; chưa phân loại thêm tên còn thiếu; không tái dùng hàm lượng 2013"},
           "aliases": aliases}
    (ROOT / "curation/ingredient_aliases.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (ROOT / "build/sot02_alias_migration.json").write_text(json.dumps(log, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(aliases)} alias, {sum(a['match'] == 'exact' for a in aliases.values())} exact theo SOT02 2007")


if __name__ == "__main__":
    main()
