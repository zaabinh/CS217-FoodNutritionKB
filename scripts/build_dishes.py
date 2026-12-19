"""Bước 2 của pipeline: từ công thức SOT01 đã parse sang món ăn (Dish) có định lượng SOT02.

Thứ tự (pipeline.md mục 4): tách thành phần -> phân loại vai trò (alias đã duyệt) -> đối chiếu SOT02
và đổi lượng ra gram -> nhận/loại/review công thức -> loại trùng -> gán role bữa -> chọn theo quota.

Ví dụ:
    python scripts/build_dishes.py                     # dùng curation/*.json, ghi build/dishes.json
    python scripts/build_dishes.py --export-unclassified build/unclassified.json

Đầu vào: build/recipes.jsonl, build/sot02_index.json (prepare_data.py),
         curation/ingredient_aliases.json (vai trò + mã SOT02 đã duyệt),
         curation/conversions.json (hệ số đã duyệt bởi merge_conversions.py: củ/quả/trái từ USDA SR Legacy,
                                    ml/l từ FAO/INFOODS Density DB; dùng hệ số -> hạng B),
         curation/dish_roles.json (role bữa đã duyệt, tùy chọn; thiếu thì dùng luật tên món).
Đầu ra:  build/dishes.json    (món nhận: nguyên liệu gram cả công thức, gia vị bỏ qua, role, hạng)
         build/review.jsonl   (mỗi công thức có vấn đề: mã, hành động, dòng nguồn)
         build/dish_stats.json
Mã thoát: 0; 3 nếu thiếu đầu vào.

Quy ước quan trọng:
- Đơn vị không có hệ số đã duyệt cho đúng mã (M/m, cây, chén...) -> `missing_conversion` (không dùng 1 mL = 1 g).
- Lượng gram chỉ được coi là phần ăn được khi alias ghi `edible_as_listed=true` hoặc lượng đến từ hệ số đã duyệt;
  ngược lại gram ghi khi mua nhân `edible_portion_ratio` của đúng mã SOT02 một lần (quyết định người duyệt 19/12/2026).
- Dầu nấu thiếu lượng (quyết định người duyệt 19/12/2026): không loại công thức, ghi vào gia vị bỏ qua.
- Một lượng chung cho nhiều nguyên liệu ("Sả, hành, tỏi 30g") không bao giờ được chia đều.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "build"
CURATION = ROOT / "curation"
sys.path.insert(0, str(Path(__file__).resolve().parent))
from kb_facts import dish_id, food_attributes  # noqa: E402

MASS = {"g": 1.0, "kg": 1000.0, "mg": 0.001}
ROLES = ("required", "seasoning", "sugar_context", "discard")
MATCHES = ("exact", "not_in_sot02", "ambiguous", "state_mismatch")
# Đường là nguyên liệu tạo cấu trúc (bắt buộc) khi thắng caramel/nước màu hoặc món ngọt lấy đường làm nền.
SUGAR_STRUCTURAL_STEPS = ("thắng đường", "thắng nước màu", "nước màu", "caramel", "sên ", "rim đường")
SWEET_DISH_PREFIX = ("chè", "bánh flan", "mứt", "kem ", "rau câu", "thạch", "sữa chua", "sinh tố", "siro")
DEEP_FRY = ("ngập dầu", "chiên ngập", "rán ngập")
QUOTA = {"staple": 10, "main_dish": 35, "vegetable_dish": 22, "soup": 20, "rice_plate": 12, "noodle_dish": 14,
         "light_dish": 10, "porridge": 7, "salad": 6, "side_dish": 5, "dessert": 6, "beverage": 3}
# Hành động review theo mã (pipeline.md 4.2); `duplicate` bị loại khỏi danh sách nhận.
ACTION = {"not_in_sot02": "reject_recipe", "duplicate": "reject_recipe", "no_required": "reject_recipe",
          "ambiguous_match": "review_recipe", "state_mismatch": "review_recipe", "missing_amount": "review_recipe",
          "missing_conversion": "review_recipe", "unknown_servings": "review_recipe", "html_changed": "review_recipe",
          "unclassified": "review_recipe", "oil_absorption": "review_recipe", "servings_conflict": "review_recipe"}


def key(name: str) -> str:
    """Khóa alias: NFC, chữ thường, bỏ ngoặc kép, gộp khoảng trắng, bỏ dấu câu cuối."""
    s = unicodedata.normalize("NFC", name).lower()
    s = re.sub(r"[\"“”‘’']", "", s)
    s = re.sub(r"\s+", " ", s).strip(" .:;-")
    return s


def components(recipe: dict):
    """Tách các dòng nguyên liệu thành thành phần (một tên = một thành phần).

    Dòng nhóm ("Gia vị: a, b", "ĂN KÈM: ...", "a, b" không lượng) được tách thành từng mục, không có lượng.
    Nhãn nhóm chỉ ghi lại làm ngữ cảnh, không quyết định vai trò (pipeline.md 4.1).
    """
    for ln in recipe.get("ingredients", []):
        group = ln.get("group")
        if group == "header":
            continue
        if ln.get("items"):
            for item in ln["items"]:
                yield {"name": item, "key": key(item), "amounts": [], "group": group, "pos": ln["pos"],
                       "raw": ln["raw"], "kind": ln.get("kind", "line"), "note": ln.get("note")}
        else:
            yield {"name": ln["name"], "key": key(ln["name"]), "amounts": ln.get("amounts", []), "group": group,
                   "pos": ln["pos"], "raw": ln["raw"], "kind": ln.get("kind", "line"), "note": ln.get("note")}


def unit_conversion(conversions: dict | None, code, unit, name: str = ""):
    """Hệ số theo tên ("<mã>|<đơn vị>|<regex tên>") thắng hệ số chung "<mã>|<đơn vị>"."""
    conversions = conversions or {}
    prefix = f"{code}|{unit}|"
    named = [c for k, c in conversions.items() if k.startswith(prefix) and re.search(k[len(prefix):], name)]
    return named[0] if named else conversions.get(f"{code}|{unit}")


def grams(amounts: list, code: str | None = None, conversions: dict | None = None, name: str = ""):
    """Đổi lượng ra gram phần ăn được.

    Trả (gram, None, nguồn_hệ_số) hoặc (None, lý do, set()); lý do: no_amount | range_amount | missing_conversion.
    nguồn_hệ_số là tập source_id của các hệ số đã dùng (rỗng = chỉ đơn vị khối lượng, hạng A).
    g/kg/mg đổi trực tiếp. Đơn vị khác chỉ đổi khi `conversions["<mã>|<đơn vị>"]` đã duyệt có `g_per_unit`;
    khóa phân biệt "M" (muỗng canh) với "m" (muỗng cà phê). Không bao giờ coi 1 mL = 1 g.
    """
    if not amounts:
        return None, "no_amount", set()
    total, used = 0.0, set()
    for a in amounts:
        if a.get("value_max") is not None:
            return None, "range_amount", set()
        factor = MASS.get(a.get("unit"))
        if factor is None:
            conv = unit_conversion(conversions, code, a.get("unit"), name)
            if conv is None:   # M/m, mL, trái, củ...: chưa có hệ số có nguồn đúng thực phẩm
                return None, "missing_conversion", set()
            factor = conv["g_per_unit"]
            used.add(conv["source_id"])
        total += a["value"] * factor
    return (total, None, used) if total > 0 else (None, "no_amount", set())


def edible_grams(g, amounts: list, alias: dict, food: dict | None):
    """Gram ghi khi mua -> gram ăn được: nhân `edible_portion_ratio` (1 − thải bỏ %) của đúng mã SOT02 đúng một lần.

    Chỉ khi cả dòng là đơn vị khối lượng; hệ số củ/quả/muỗng đã là phần ăn được. Trả None khi thiếu tỷ lệ.
    """
    if alias.get("edible_as_listed"):
        return g
    if g is None or not amounts or any(a.get("unit") not in MASS for a in amounts):
        return None
    ratio = (food or {}).get("edible_portion_ratio")
    return None if ratio is None else g * ratio


def is_cooking_oil(key: str, alias: dict, foods: dict) -> bool:
    """Dầu nấu: tên bắt đầu "dầu", hoặc mọi mã/ứng viên thuộc nhóm Added fats (vd "màu điều dầu"; không gồm "cá ngừ ngâm dầu")."""
    codes = [alias["code"]] if alias.get("code") else alias.get("candidates") or []
    return key.startswith("dầu") or (bool(codes) and all(foods.get(c, {}).get("group") == "Added fats" for c in codes))


def steps_text(recipe: dict) -> str:
    return " ".join(" ".join(v) for v in recipe.get("steps", {}).values()).lower()


def resolve_role(alias: dict, recipe: dict) -> str:
    """Vai trò trong công thức: `sugar_context` thành required khi đường tạo cấu trúc, ngược lại seasoning."""
    role = alias["role"]
    if role != "sugar_context":
        return role
    name = (recipe.get("name") or "").lower()
    if any(s in steps_text(recipe) for s in SUGAR_STRUCTURAL_STEPS) or name.startswith(SWEET_DISH_PREFIX):
        return "required"
    return "seasoning"


def restrictions(alias: dict, foods: dict) -> dict:
    """Bằng chứng dị ứng/diet của một gia vị: theo mã SOT02 nếu có (luật kb_facts), ngược lại theo alias đã duyệt."""
    if alias.get("match") == "exact" and alias.get("code"):
        _, allergens, a_status, diets, d_status = food_attributes(alias["code"], foods[alias["code"]])
        return {"allergen_ids": allergens, "allergen_status": a_status, "diet_compatible": diets,
                "diet_status": d_status, "evidence": f"SOT02 {alias['code']}"}
    return {k: alias[k] for k in ("allergen_ids", "allergen_status", "diet_compatible", "diet_status", "evidence")}


def evaluate(recipe: dict, aliases: dict, foods: dict, conversions: dict | None = None) -> dict:
    """Đánh giá một công thức. Trả {issues, ingredients{code: gram}, skipped, excluded, grade}.

    issues: list {code, action, pos, name, detail}. Món được nhận khi không có issue review/reject.
    """
    issues, skipped, excluded = [], [], []
    amounts = defaultdict(float)
    converted = set()

    def issue(code, comp=None, detail=None):
        issues.append({"code": code, "action": ACTION[code], "pos": comp["pos"] if comp else None,
                       "name": comp["name"] if comp else None, "detail": detail})

    for p in recipe.get("problems", []):
        if p in ACTION:
            issue(p)
    if not recipe.get("servings"):
        if "unknown_servings" not in recipe.get("problems", []):
            issue("unknown_servings")
    deep_fry = any(s in steps_text(recipe) for s in DEEP_FRY)
    for comp in components(recipe):
        alias = aliases.get(comp["key"])
        if alias is None:
            issue("unclassified", comp)
            continue
        role = resolve_role(alias, recipe)
        if role == "discard":
            excluded.append({"name": comp["name"], "reason": alias.get("evidence") or "discard", "dom_pos": comp["pos"]})
            continue
        g, why, used = grams(comp["amounts"], alias.get("code"), conversions, comp["key"])
        if alias.get("multi") and g is not None:
            g, why = None, "no_amount"   # lượng chung của nhiều nguyên liệu: không chia đều
        if role == "required" and why in ("no_amount", "range_amount") and is_cooking_oil(comp["key"], alias, foods):
            # Quyết định người duyệt 19/12/2026: lượng dầu nấu theo thói quen -> không loại công thức, bỏ qua như gia vị.
            role = "seasoning"
        match = alias["match"]
        # Hệ số đã duyệt cho gram phần ăn được (SR: gram/đơn vị ăn được; chất lỏng: ăn được toàn bộ), chỉ khi không lẫn gram ghi sẵn.
        edible_ok = alias.get("edible_as_listed", False) or bool(used and all(a.get("unit") not in MASS for a in comp["amounts"]))
        if not edible_ok and why is None and match == "exact":
            edible = edible_grams(g, comp["amounts"], alias, foods.get(alias["code"]))
            if edible is not None:
                g, edible_ok = edible, True
        if role == "required":
            if match == "not_in_sot02":
                issue("not_in_sot02", comp)
            elif match == "ambiguous":
                issue("ambiguous_match", comp, alias.get("candidates"))
            elif match == "state_mismatch":
                issue("state_mismatch", comp, alias.get("evidence"))
            elif why in ("no_amount", "range_amount"):
                issue("missing_amount", comp, why)
            elif why == "missing_conversion" or not edible_ok:
                issue("missing_conversion", comp, "edible_portion" if why is None else comp["amounts"])
            elif foods[alias["code"]]["group"] == "Added fats" and deep_fry:
                issue("oil_absorption", comp, "chiên ngập dầu: không rõ lượng dầu hấp thụ")
            else:
                amounts[alias["code"]] += g
                converted |= used
            continue
        # Gia vị nêm (bảng 4.1): chỉ tính khi có lượng gram, khớp đúng một mã đúng trạng thái.
        if match == "exact" and g is not None and edible_ok:
            amounts[alias["code"]] += g
            continue
        if comp["kind"] == "product" or alias.get("brand_product"):
            reason = "brand_product"
        elif match != "exact":
            reason = {"not_in_sot02": "not_in_sot02", "ambiguous": "ambiguous_match",
                      "state_mismatch": "state_mismatch"}[match]
        else:
            reason = why or "missing_conversion"
        skipped.append({"name": comp["name"], "reason": reason, "dom_pos": comp["pos"], **restrictions(alias, foods)})
    if not amounts and not any(i["action"] != "skip_seasoning" for i in issues):
        issue("no_required")
    return {"issues": issues, "ingredients": dict(amounts), "skipped": skipped, "excluded": excluded,
            "grade": ("B" if converted else "A") if amounts else None, "conversion_sources": sorted(converted)}


ROLE_RULES = [  # (tiền tố tên món, role chính). Luật tên món có trước; model chỉ duyệt các ca không khớp.
    (("cơm trắng", "cơm gạo lứt", "xôi trắng"), "staple"),
    (("canh", "súp", "lẩu"), "soup"),
    (("cháo",), "porridge"),
    (("bún", "phở", "mì", "mỳ", "hủ tiếu", "hủ tíu", "miến", "bánh canh", "nui", "mì ý", "spaghetti"), "noodle_dish"),
    (("cơm",), "rice_plate"),
    (("salad", "gỏi", "nộm"), "salad"),
    (("chè", "bánh flan", "rau câu", "thạch", "kem", "sữa chua"), "dessert"),
    (("sinh tố", "nước ép", "trà", "sữa đậu", "nước "), "beverage"),
    (("xôi", "bánh mì", "bánh", "khoai"), "light_dish"),
    (("rau", "cải", "bông", "giá", "bắp cải", "đậu que", "đậu cô ve", "bí", "mướp", "su su", "cà tím", "măng"),
     "vegetable_dish"),
    (("trứng", "dưa", "đồ chua", "kho quẹt", "mắm"), "side_dish"),
]


def rule_role(name: str) -> str:
    n = (name or "").lower()
    for prefixes, role in ROLE_RULES:
        if n.startswith(prefixes):
            return role
    return "main_dish"


def signature(name: str, ingredients: dict, servings: int) -> tuple:
    """Chữ ký trùng: tên chuẩn hóa + (mã, gram/suất)."""
    return (key(name), tuple(sorted((c, round(g / servings, 1)) for c, g in ingredients.items())))


def load_json(path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def build(recipes, aliases, foods, roles_override, conversions=None):
    """Đánh giá mọi công thức; trả (dishes, review_rows, stats)."""
    accepted, review = [], []
    seen_canonical, seen_sig = {}, {}
    for r in recipes:
        if "fetch_failed" in r.get("problems", []):
            continue
        res = evaluate(r, aliases, foods, conversions)
        canonical = r.get("canonical") or r["url"]
        blocking = [i for i in res["issues"] if i["action"] != "skip_seasoning"]
        if not blocking:
            sig = signature(r["name"], res["ingredients"], r["servings"])
            dup_of = seen_canonical.get(canonical) or seen_sig.get(sig)
            if dup_of:
                res["issues"].append({"code": "duplicate", "action": "reject_recipe", "pos": None, "name": None,
                                      "detail": dup_of})
                blocking = res["issues"]
            else:
                seen_canonical[canonical] = seen_sig[sig] = r["url"]
        rows = res["issues"] + [{"code": s["reason"], "action": "skip_seasoning", "pos": s["dom_pos"], "name": s["name"],
                                 "detail": None} for s in res["skipped"]]
        if rows:
            review.append({"url": r["url"], "name": r.get("name"), "issues": rows,
                           "status": "accepted" if not blocking else
                           ("rejected" if any(i["action"] == "reject_recipe" for i in blocking) else "review")})
        if blocking:
            continue
        override = roles_override.get(canonical)
        primary = override["primary"] if override else rule_role(r["name"])
        accepted.append({"id": dish_id(canonical), "url": r["url"], "canonical": canonical, "name": r["name"], "servings": r["servings"],
                         "ingredients": res["ingredients"], "skipped_seasonings": res["skipped"],
                         "excluded_components": res["excluded"], "grade": res["grade"],
                         "conversion_sources": res["conversion_sources"],
                         "primary_role": primary, "secondary_roles": override.get("secondary", []) if override else [],
                         "role_source": "curation" if override else "name_rule"})
    return accepted, review


def diet_rank(dish, foods):
    """0 = mọi Food và gia vị bỏ qua đều hợp vegan, 1 = vegetarian, 2 = còn lại (ưu tiên mục 4.2.7)."""
    diets = set.intersection(*[set(food_attributes(c, foods[c])[3]) for c in dish["ingredients"]],
                             *[set(s["diet_compatible"]) for s in dish["skipped_seasonings"]])
    return 0 if "diet_vegan" in diets else (1 if "diet_vegetarian" in diets else 2)


def select(dishes, foods):
    """Chọn theo quota từng role: ưu tiên vegan/vegetarian, hạng A trước B, rồi URL."""
    by_role = defaultdict(list)
    for d in dishes:
        by_role[d["primary_role"]].append(d)
    chosen = []
    for role, quota in QUOTA.items():
        pool = sorted(by_role.get(role, []), key=lambda d: (diet_rank(d, foods), d["grade"], d["url"]))
        chosen += pool[:quota]
    return chosen


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--export-unclassified", metavar="PATH", help="ghi tên thành phần chưa có alias kèm ngữ cảnh")
    args = ap.parse_args(argv)
    if args.export_unclassified:
        base = os.path.realpath(ROOT)   # chặn path traversal: chỉ ghi trong repo
        export = os.path.realpath(args.export_unclassified)
        try:
            inside = os.path.commonpath((base, export)) == base
        except ValueError:   # khác ổ đĩa trên Windows
            inside = False
        if not inside:
            raise SystemExit(f"--export-unclassified phải nằm trong {base}")
    else:
        export = None
    if not (BUILD / "recipes.jsonl").exists() or not (BUILD / "sot02_index.json").exists():
        print("thiếu build/recipes.jsonl hoặc build/sot02_index.json: chạy prepare_data.py trước", file=sys.stderr)
        return 3
    recipes = [json.loads(x) for x in (BUILD / "recipes.jsonl").read_text(encoding="utf-8").splitlines() if x]
    index = json.loads((BUILD / "sot02_index.json").read_text(encoding="utf-8"))
    foods = index["foods"]
    alias_doc = load_json(CURATION / "ingredient_aliases.json", {"aliases": {}})
    if index["meta"].get("date") == "2007" and alias_doc.get("_meta", {}).get("source_sha256") != index["meta"]["sha256"]:
        print("Alias chưa đối chiếu đúng phiên bản SOT02 hiện hành; chạy merge_aliases.py", file=sys.stderr)
        return 3
    aliases = alias_doc["aliases"]
    roles_override = load_json(CURATION / "dish_roles.json", {"dishes": {}})["dishes"]
    conversions = load_json(CURATION / "conversions.json", {"conversions": {}})["conversions"]
    if export:
        todo = defaultdict(lambda: {"count": 0, "examples": []})
        for r in recipes:
            for c in components(r):
                if c["key"] in aliases:
                    continue
                t = todo[c["key"]]
                t["count"] += 1
                if len(t["examples"]) < 3:
                    t["examples"].append({"raw": c["raw"], "group": c["group"], "kind": c["kind"], "dish": r.get("name")})
        out = [{"key": k, **v} for k, v in sorted(todo.items(), key=lambda kv: (-kv[1]["count"], kv[0]))]
        Path(export).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{len(out)} tên chưa phân loại -> {export}")
        return 0
    accepted, review = build(recipes, aliases, foods, roles_override, conversions)
    chosen = select(accepted, foods)
    (BUILD / "dishes.json").write_text(json.dumps({"dishes": chosen, "valid_total": len(accepted)}, ensure_ascii=False,
                                                  indent=1), encoding="utf-8")
    with (BUILD / "review.jsonl").open("w", encoding="utf-8") as f:
        for row in review:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    codes = Counter((i["action"], i["code"]) for row in review for i in row["issues"])
    blockers = Counter(i["name"] and key(i["name"]) for row in review if row["status"] != "accepted"
                       for i in row["issues"] if i["action"] != "skip_seasoning")
    roles = Counter(d["primary_role"] for d in accepted)
    chosen_roles = Counter(d["primary_role"] for d in chosen)
    stats = {
        "recipes": len(recipes), "valid": len(accepted), "selected": len(chosen),
        "status": dict(Counter(row["status"] for row in review)),
        "issues": {f"{a}:{c}": n for (a, c), n in sorted(codes.items())},
        "top_blocking_ingredients": blockers.most_common(25),
        "roles_valid": dict(roles), "quota": {r: {"selected": chosen_roles.get(r, 0), "target": q,
                                                   "missing": max(q - chosen_roles.get(r, 0), 0)}
                                              for r, q in QUOTA.items()},
        "codes_used": len({c for d in chosen for c in d["ingredients"]}),
    }
    (BUILD / "dish_stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: stats[k] for k in ("recipes", "valid", "selected", "status", "codes_used")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
