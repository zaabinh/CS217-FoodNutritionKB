"""Chuyển món đủ nguyên liệu chính của cách tính ước lượng thành đầu vào dựng KB (KB V1).

Ví dụ:
    python scripts/estimate_to_kb.py                 # ghi build/v1/dishes.json và build/v1/dish_stats.json
    python scripts/generate_meals_menus.py --work build/v1
    python scripts/build_kb.py --work build/v1       # build/v1/kb/*.json + build/v1/kb/csv/*.csv

Đầu vào: build/estimate/dishes.jsonl (estimate_dishes.py), build/recipes.jsonl (số suất), build/sot02_index.json,
         curation/ingredient_aliases.json (dị ứng/chế độ ăn của dòng không tính), data/raw/viendinhduong/foods.json,
         data/raw/sr28asc.zip + curation/usda_sr28_estimate.csv.
Đầu ra:  build/v1/dishes.json {dishes (đã chọn theo quota vai trò), valid_total, foods}; build/v1/dish_stats.json.

Quyết định người duyệt 19/12/2026: dựng KB từ cách tính ước lượng (`main_complete`), thứ tự nguồn SOT02 2007 -> mã mới
của CSDL Viện Dinh dưỡng -> USDA SR28. Thực phẩm của KB:
- mã SOT02 hoặc mã mới của Viện: chỉ số của nguồn đó, chỗ thiếu bù bằng bản ghi USDA đã ghép với mã (nhiều nhất trong
  các dòng đã tính); vẫn thiếu thì để null (status unknown), không gán 0 trong KB.
- mã `usda_<NDB>`: nguyên liệu chỉ ghép được USDA.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_dishes import BUILD, CURATION, QUOTA, ROOT, key, rule_role, select, signature  # noqa: E402
from kb_facts import seasoning_diets  # noqa: E402
from estimate_dishes import TAGS, VDD_FOODS, load_usda, load_vdd  # noqa: E402

# Nhóm thực phẩm USDA (FdGrp_Cd) -> (số nhóm, tên nhóm) kiểu BTP 2007 để dùng chung luật origin/diet và nhóm KB.
USDA_GROUPS = {
    "0100": (10, "Dairy products"), "0200": (13, "Condiments"), "0400": (6, "Added fats"),
    "0500": (7, "Meat,fish & eggs"), "0600": (13, "Condiments"), "0700": (7, "Meat,fish & eggs"),
    "0900": (5, "Fruits"), "1000": (7, "Meat,fish & eggs"), "1100": (4, "Vegetables"),
    "1200": (3, "Legumes,nuts & seeds"), "1300": (7, "Meat,fish & eggs"), "1400": (14, "Beverages"),
    "1500": (8, "Meat,fish & eggs"), "1600": (3, "Legumes,nuts & seeds"), "1700": (7, "Meat,fish & eggs"),
    "1800": (1, "Grains & grain products"), "1900": (12, "Sweetened snacks & desserts"),
    "2000": (1, "Grains & grain products"), "2500": (12, "Sweetened snacks & desserts"),
}
VDD_TRADITIONAL = "Thức ăn truyền thống"   # nhóm 15 của CSDL Viện, không có trong BTP 2007
REASON = {"missing_amount": "no_amount", "shared_ingredients": "no_amount", "uncertain_amount": "range_amount",
          "unknown_unit": "missing_conversion"}
UNRESOLVED_REASON = {"ambiguous": "ambiguous_match", "state_mismatch": "state_mismatch"}
METHOD_SOURCE = {"sr28_portion": "source_usda_sr28", "ml_1_to_1": "source_design", "mass_factor": "source_vdd"}
MASS_METHODS = {"mass", "mass_edible_ratio"}


def vdd_groups(vdd_raw, index):
    """Nhóm CSDL Viện -> (số nhóm, tên nhóm) 2007, suy từ đa số mã trùng bảng 2007 trong cùng nhóm."""
    votes = defaultdict(Counter)
    for x in vdd_raw:
        if x["code"] in index:
            votes[x["category"]][(index[x["code"]]["source_group"], index[x["code"]]["group"])] += 1
    groups = {cat: c.most_common(1)[0][0] for cat, c in votes.items()}
    groups[VDD_TRADITIONAL] = (15, "Traditional dishes")
    return groups


def fill_from_usda(entry, ndb, sr):
    """Bù chỉ số null bằng USDA SR28 của bản ghi đã ghép; ghi nguồn từng chỉ số vào nc_sources."""
    usda = sr.get(ndb, {}).get("values", {}) if ndb else {}
    for tag in TAGS:
        if entry["values"].get(tag) is None and usda.get(tag) is not None:
            entry["values"][tag] = usda[tag]
            entry["nc_sources"][tag] = ["source_usda_sr28", f"{ndb}:{tag}"]
    return entry


def food_entries(codes_ndb, index, vdd, vdd_cat, sr, usda_names):
    """{mã KB: bản ghi thực phẩm} cho mọi mã các món dùng; codes_ndb = {mã: Counter(NDB đã ghép)}."""
    foods = {}
    for code, ndbs in sorted(codes_ndb.items()):
        ndb = ndbs.most_common(1)[0][0] if ndbs else None
        if code.startswith("usda_"):
            ndb = code[5:]
            f = sr[ndb]
            number, group = USDA_GROUPS[f["group_code"]]
            foods[code] = {"name_vi": usda_names[ndb], "name_en": f["name"], "group": group, "source_group": number,
                           "source_edition": "usda_sr28", "source_id": "source_usda_sr28",
                           "values": {t: f["values"].get(t) for t in TAGS},
                           "nc_sources": {t: ["source_usda_sr28", f"{ndb}:{t}"] for t in TAGS}}
        elif code in index:
            e = index[code]
            foods[code] = fill_from_usda({**e, "values": dict(e["values"]), "nc_sources": {}}, ndb, sr)
        else:
            number, group = vdd_cat[vdd[code]["category"]]
            foods[code] = fill_from_usda({"name_vi": vdd[code]["name_vi"], "name_en": vdd[code].get("name_en"),
                                          "group": group, "source_group": number, "source_edition": "viendinhduong",
                                          "source_id": "source_vdd", "values": dict(vdd[code]["values"]),
                                          "nc_sources": {}}, ndb, sr)
    return foods


def skipped_item(row, aliases):
    """Dòng không tính -> mục _meta.skipped_seasonings (vẫn xét dị ứng/chế độ ăn theo alias)."""
    a = aliases.get(key(row["name"]), {})
    if row["skip"] == "unresolved_food":
        reason = "brand_product" if a.get("brand_product") else UNRESOLVED_REASON.get(a.get("match"), "not_in_sot02")
    else:
        reason = REASON[row["skip"]]
    diets, diet_status = a.get("diet_compatible", []), a.get("diet_status", "unknown")
    if diet_status != "complete":   # luật người duyệt 20/12: chưa rõ thì chỉ chặn chay khi tên có thành phần động vật
        diets, diet_status = seasoning_diets(row["name"]), "complete"
    return {"name": row["name"], "reason": reason, "dom_pos": row["pos"],
            "allergen_ids": a.get("allergen_ids", []), "allergen_status": a.get("allergen_status", "unknown"),
            "diet_compatible": diets, "diet_status": diet_status}


def to_dish(x, servings, aliases, codes_ndb, role=None):
    """Món ước lượng -> định dạng build/dishes.json; cộng dồn gram theo mã KB."""
    ingredients, conv_sources, methods = defaultdict(float), set(), set()
    component_dishes = []
    for r in x["ingredients"]:
        if "grams" not in r:
            continue
        if r.get("components"):   # món ghép: cộng nguyên liệu của món con theo tỷ lệ gram
            for code, grams in r["components"].items():
                ingredients[code] += grams
                codes_ndb.setdefault(code, Counter())
            component_dishes.append({"url": r["component_dish"], "name": r["name"], "grams": round(r["grams"], 3)})
            methods.add("component_dish")
            continue
        code = r["sot02"] or f"usda_{r['ndb_no']}"
        ingredients[code] += r["grams"]
        codes_ndb.setdefault(code, Counter())
        if r["sot02"] and r["ndb_no"]:
            codes_ndb[code][r["ndb_no"]] += 1
        parts = set(r["method"].split("+"))
        methods |= parts
        conv_sources |= set(r.get("conversion_sources", [])) | {METHOD_SOURCE[m] for m in parts if m in METHOD_SOURCE}
    from kb_facts import dish_id  # noqa: E402
    return {"id": dish_id(x["canonical"]), "url": x["url"], "canonical": x["canonical"], "name": x["name"],
            "servings": servings, "ingredients": {c: round(g, 3) for c, g in ingredients.items()},
            "skipped_seasonings": [skipped_item(r, aliases) for r in x["ingredients"] if "grams" not in r],
            "excluded_components": [], "grade": "A" if methods <= MASS_METHODS else "B",
            "conversion_sources": sorted(conv_sources), "primary_role": role or rule_role(x["name"]), "secondary_roles": [],
            "role_source": "name_rule", "component_dishes": component_dishes}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--usda", type=Path, default=ROOT / "data/raw/sr28asc.zip")
    ap.add_argument("--out", type=Path, default=BUILD / "v1")
    args = ap.parse_args(argv)
    read = lambda p: json.loads(p.read_text(encoding="utf-8"))  # noqa: E731
    index = read(BUILD / "sot02_index.json")["foods"]
    aliases = read(CURATION / "ingredient_aliases.json")["aliases"]
    recipes = {r["url"]: r for r in map(json.loads, (BUILD / "recipes.jsonl").read_text(encoding="utf-8").splitlines())}
    estimated = [json.loads(line) for line in (BUILD / "estimate" / "dishes.jsonl").read_text(encoding="utf-8").splitlines()]
    sr_names, sr = load_usda(args.usda, CURATION / "usda_sr28_estimate.csv")
    usda_names = {}
    for name, ndb in sr_names.items():
        usda_names.setdefault(ndb, name.capitalize())   # tên Việt đầu tiên của bảng đối chiếu
    vdd_raw = read(VDD_FOODS)["data"]
    vdd = {**{x["code"]: x for x in vdd_raw}}
    for code, food in load_vdd(VDD_FOODS, set(index)).items():
        vdd[code] = {**vdd[code], "values": food["values"]}

    codes_ndb, dishes, no_servings, seen = {}, [], [], set()
    for x in estimated:
        if not x["main_complete"]:
            continue
        if recipes[x["url"]].get("source") == "vdd_dish" and recipes[x["url"]].get("vdd_decision") != "accept":
            continue   # món Viện DD chỉ vào KB khi người duyệt accept trong curation/vdd_dishes.csv
        servings = recipes[x["url"]].get("servings")
        if not servings:
            no_servings.append(x["url"])
            continue
        d = to_dish(x, servings, aliases, codes_ndb, recipes[x["url"]].get("primary_role"))
        sig = signature(d["name"], d["ingredients"], servings)
        if d["canonical"] in seen or sig in seen:
            continue
        seen |= {d["canonical"], sig}
        dishes.append(d)
    foods = food_entries(codes_ndb, index, vdd, vdd_groups(vdd_raw, index), sr, usda_names)
    chosen = select(dishes, foods, limit=False)   # người duyệt 20/12: mọi món đã pass vào KB; quota role là mức tối thiểu
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "dishes.json").write_text(json.dumps({"dishes": chosen, "valid_total": len(dishes), "foods": foods},
                                                     ensure_ascii=False, indent=1), encoding="utf-8")
    roles, chosen_roles = Counter(d["primary_role"] for d in dishes), Counter(d["primary_role"] for d in chosen)
    stats = {"recipes": len(recipes), "valid": len(dishes), "selected": len(chosen), "no_servings": len(no_servings),
             "roles_valid": dict(roles),
             "quota": {r: {"selected": chosen_roles.get(r, 0), "target": q, "missing": max(q - chosen_roles.get(r, 0), 0)}
                       for r, q in QUOTA.items()},
             "food_sources": dict(Counter(f.get("source_edition", "vietnam_fct_2007") for f in foods.values()))}
    (args.out / "dish_stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: stats[k] for k in ("valid", "selected", "no_servings", "food_sources")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
