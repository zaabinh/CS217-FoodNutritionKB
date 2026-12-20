"""Dựng facts.json theo schema mới: Food từ SOT02, danh mục, cạnh và nguồn.

Dùng chung cho build thật (scripts/build_dishes.py, generate_*.py) và fixture kiểm thử,
để hai nơi đi cùng một đường code. ID xác định: food_<mã>, nc_<mã>_<tagname>, cạnh đánh
số tuần tự theo thứ tự thêm (đầu vào sắp xếp ổn định -> facts lặp lại được).

Bằng chứng dị ứng/chế độ ăn của Food suy từ nhóm SOT02 và tên theo luật tường minh ở
`food_attributes`; sản phẩm hỗn hợp (bánh, giò, xúc xích...) để unknown vì không biết thành phần.
"""
from __future__ import annotations

import csv
import json
import re
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = ROOT / "schema"
FOOD_DECISIONS = ROOT / "curation" / "food_attributes.csv"

GROUP_MAP = {
    "Grains & grain products": "group_starch",
    "Starchy roots & other starchy plant foods": "group_starch",
    "Legumes,nuts & seeds": "group_protein",
    "Meat,fish & eggs": "group_protein",
    "Vegetables": "group_vegetables",
    "Fruits": "group_fruits",
    "Dairy products": "group_dairy",
    "Added fats": "group_fats_oils",
    "Added sugars": "group_sugars_snacks",
    "Sweetened snacks & desserts": "group_sugars_snacks",
    "Savory snacks": "group_sugars_snacks",
    "Condiments": "group_condiments",
    "Beverages": "group_beverages",
    "Canned foods": "group_other",
    "Traditional dishes": "group_other",
}
# Nguồn thực phẩm dùng số nhóm kiểu BTP 2007 (source_group) để suy origin/diet.
GROUP_NUMBER_SOURCES = ("vietnam_fct_2007", "viendinhduong", "usda_sr28")
ALL_DIETS = ["diet_ordinary", "diet_vegetarian", "diet_vegan"]
# Thực phẩm chế biến nhiều thành phần: không đủ bằng chứng để kết luận dị ứng/chế độ ăn.
MIXED_CODES = {"1009", "1011", "7063", "7064", "7069", "7070", "7071", "7074", "7077", "8055", "8059",
               "12002", "12006", "12011"}
SOY_CODES = {"3007", "3021", "3025", "3032"}
PEANUT_CODES = {"3017", "11004"}
SHELLFISH_CODES = {"8033", "8034", "8050", "8051", "8052", "8053"}
EGG_CODES = {"9001", "9002", "9004", "9005", "9007", "9010"}


def load_schema(name):
    return json.loads((SCHEMA / name).read_text(encoding="utf-8"))


def food_state(name_en):
    """Trạng thái theo tên Anh của SOT02 (raw, dried, cooked...). Không suy từ tên Việt."""
    n = name_en.lower()
    for key, state in (("oil fried", "fried"), ("fried", "fried"), ("grilled", "grilled"), ("steamed", "steamed"),
                       ("dried", "dried"), ("powder", "dried"), ("flour", "dried"), ("raw", "raw")):
        if key in n:
            return state
    return "as_sold"


# Luật người duyệt 20/12/2026: món chay = không có thịt, trứng, sữa, gà, cá, hải sản; chưa rõ nguồn gốc thì không chặn.
MEAT_WORDS = re.compile(r"\b(thịt|heo|lợn|gà|vịt|ngan|ngỗng|bò|bê|dê|cừu|cá|tôm|cua|ghẹ|mực|bạch tuộc|ốc|nghêu|sò|hến|hàu|"
                        r"mắm|ruốc|xương|giò|chả|lạp xưởng|xúc xích|mỡ|tiết|huyết)\b")
EGG_MILK_WORDS = re.compile(r"\b(trứng|sữa|bơ lạt|bơ thực vật|phô mai|kem sữa|mayonnaise|mayo)\b")
PLANT_WORDS = re.compile(r"\bchay\b|sữa (đậu|hạt|dừa|gạo|yến mạch)")


def diets_for(origin, allergens=()):
    """Chế độ ăn hợp với một Food theo origin (luật chay ở trên)."""
    if origin in ("meat", "seafood", "insect"):
        return ["diet_ordinary"]
    if origin in ("egg", "dairy") or {"allergen_egg", "allergen_milk"} & set(allergens):
        return ALL_DIETS[:2]
    return list(ALL_DIETS)


def seasoning_diets(name):
    """Gia vị bỏ qua chưa rõ chế độ ăn: chỉ chặn chay khi tên cho thấy thành phần động vật."""
    n = (name or "").lower()
    if PLANT_WORDS.search(n):
        return list(ALL_DIETS)
    if MEAT_WORDS.search(n):
        return ["diet_ordinary"]
    if EGG_MILK_WORDS.search(n):
        return ALL_DIETS[:2]
    return list(ALL_DIETS)


@lru_cache(maxsize=None)
def approved_attributes(path=FOOD_DECISIONS):
    """{mã: (origin, allergen_ids, diet_ids)} từ các dòng accept của curation/food_attributes.csv (người duyệt)."""
    if not Path(path).exists():
        return {}
    out = {}
    for row in csv.DictReader(Path(path).open(encoding="utf-8-sig")):
        if (row.get("decision") or row.get("decision (accept/reject)") or "").strip() == "accept":
            split = lambda v: [x.strip() for x in v.split(";") if x.strip()]
            allergens = split(row["allergen_ids"])
            out[row["code"]] = (row["origin"], allergens, diets_for(row["origin"], allergens))
    return out


def food_attributes(code, entry):
    """(origin, allergen_ids, allergen_status, diet_ids, diet_status) theo luật tường minh.

    origin: nhóm Meat,fish & eggs -> egg (mã trứng) / seafood (8xxx) / meat (7xxx); Dairy -> dairy; còn lại plant.
    Dị ứng trong danh mục 5 tác nhân: sữa (nhóm Dairy), trứng, đậu nành, đậu phộng, giáp xác theo danh sách mã.
    """
    if code in approved_attributes():   # người duyệt đã chốt origin/dị ứng/diet: trạng thái complete
        origin, allergens, diets = approved_attributes()[code]
        return origin, allergens, "complete", diets, "complete"
    if entry.get("source_edition") in GROUP_NUMBER_SOURCES:
        # Bảng dinh dưỡng không phải bằng chứng hoàn chỉnh dị ứng/diet; không tái dùng danh sách mã 2013.
        group_number = entry["source_group"]
        origin = {1: "plant", 2: "plant", 3: "plant", 4: "plant", 5: "plant",
                  7: "meat", 8: "seafood", 9: "egg", 10: "dairy"}.get(group_number, "unknown")
        diets = {"plant": ALL_DIETS, "egg": ALL_DIETS[:2], "dairy": ALL_DIETS[:2]}.get(origin, ["diet_ordinary"])
        return origin, [], "unknown", diets, "unknown"
    group = entry["group"]
    if code in MIXED_CODES:
        origin = "unknown"
    elif group == "Meat,fish & eggs":
        origin = "egg" if code in EGG_CODES else ("seafood" if code.startswith("8") else "meat")
    elif group == "Dairy products":
        origin = "dairy"
    else:
        origin = "plant"
    allergens = []
    if group == "Dairy products" and code != "10003":
        allergens.append("allergen_milk")
    if code in EGG_CODES:
        allergens.append("allergen_egg")
    if code in SOY_CODES:
        allergens.append("allergen_soy")
    if code in PEANUT_CODES:
        allergens.append("allergen_peanut")
    if code in SHELLFISH_CODES:
        allergens.append("allergen_shellfish")
    diets = {"plant": ALL_DIETS, "dairy": ["diet_ordinary", "diet_vegetarian"], "egg": ["diet_ordinary", "diet_vegetarian"],
             "meat": ["diet_ordinary"], "seafood": ["diet_ordinary"], "unknown": ["diet_ordinary"]}[origin]
    status = "unknown" if origin == "unknown" else "complete"
    return origin, allergens, status, diets, status


class FactsBuilder:
    """Bộ gom thực thể và cạnh; ID cạnh tuần tự theo thứ tự thêm."""

    def __init__(self):
        self.entities = {k: [] for k in ("food", "food_group", "nutrient", "nutrient_content", "allergen", "dish", "meal",
                                         "menu", "user_profile", "diet_pattern", "meal_role", "meal_template")}
        self.edges, self.negative_edges = [], []
        self._ids = set()
        self.sources = load_schema("sources.json")["sources"]

    def add_entity(self, concept, item):
        if item["id"] in self._ids:
            raise ValueError(f"ID trùng: {item['id']}")
        self._ids.add(item["id"])
        self.entities[concept].append(item)
        return item

    def has(self, eid):
        return eid in self._ids

    def add_edge(self, relation, s, o, attributes=None, sources=("source_design",), negative=False):
        target = self.negative_edges if negative else self.edges
        prefix = "negative_fact" if negative else "fact"
        e = {"id": f"{prefix}_{len(target) + 1:05d}", "relation": relation, "subject_id": s, "object_id": o,
             "attributes": attributes or {}, "_meta": {"source_ids": list(sources)}}
        target.append(e)
        return e

    def add_catalogs(self):
        """Nhóm, dị ứng, diet, role, template (+ REL14/REL15) và 16 nutrient."""
        cat = load_schema("catalogs.json")
        for concept in ("food_group", "allergen", "diet_pattern", "meal_role"):
            for item in cat[concept]:
                self.add_entity(concept, json.loads(json.dumps(item)))
        for t in cat["meal_template"]:
            item = {k: v for k, v in t.items() if k not in ("required_roles", "optional_roles")}
            self.add_entity("meal_template", item)
            for r in t["required_roles"]:
                self.add_edge("requires_role", t["id"], f"role_{r}", {"min": 1, "max": 1})
            for r in t["optional_roles"]:
                self.add_edge("allows_role", t["id"], f"role_{r}", {"min": 0, "max": 1})
        import sot02  # noqa: E402  (scripts/ đã có trong sys.path của người gọi)
        for nid, tag, en, vi, unit, col in sot02.NUTRIENTS:
            self.add_entity("nutrient", {"id": nid, "name": f"{vi} ({en})", "unit": unit, "tagname": tag,
                                         "_meta": {"source_ids": ["source_sot02"], "column": col}})

    def add_food(self, code, entry):
        """Food + 16 nutrient_content + nhóm + dị ứng + diet (status complete: thiếu cạnh = false). Trả food_id."""
        import sot02  # noqa: E402
        fid = f"food_{code}"
        if self.has(fid):
            return fid
        origin, allergens, a_status, diets, d_status = food_attributes(code, entry)
        main_source = entry.get("source_id", "source_sot02")   # SOT02, CSDL Viện (source_vdd) hoặc USDA SR28
        self.add_entity("food", {"id": fid, "name": entry["name_vi"], "sot02_code": code,
                                 "food_state": food_state(entry.get("name_en") or ""), "origin": origin,
                                 "allergen_status": a_status, "diet_status": d_status,
                                 "_meta": {"source_ids": [main_source, "source_design"], "name_en": entry.get("name_en"),
                                           "sot02_group": entry["group"]}})
        for nid, tag, _, _, _, col in sot02.NUTRIENTS:
            value = entry["values"].get(tag)
            # nc_sources: {tag: [nguồn, mã bản ghi]} khi chỉ số lấy từ nguồn khác nguồn chính (vd USDA bù chỗ thiếu)
            source, record = entry.get("nc_sources", {}).get(tag, (main_source, f"{code}:{col}"))
            nc_id = f"nc_{code}_{tag.lower()}"
            self.add_entity("nutrient_content", {
                "id": nc_id, "value": value, "basis_g": 100, "status": "known" if value is not None else "unknown",
                "source_id": source, "source_record_id": record if value is not None else None})
            self.add_edge("has_nutrient_content", fid, nc_id, sources=(source,))
            self.add_edge("measures_nutrient", nc_id, nid, sources=(source,))
        self.add_edge("belongs_to_group", fid, GROUP_MAP[entry["group"]], sources=(main_source, "source_design"))
        for a in allergens:
            self.add_edge("contains_allergen", fid, a, sources=("source_fda", "source_design"))
        for d in diets:
            self.add_edge("compatible_with_diet", fid, d, sources=("source_vegetarian", "source_vegan", "source_design"))
        return fid

    def facts(self, notes):
        used = {sid for coll in (self.edges, self.negative_edges) for e in coll for sid in e["_meta"]["source_ids"]}
        for items in self.entities.values():
            for it in items:
                used.update(it.get("_meta", {}).get("source_ids", []))
                if "source_id" in it:
                    used.add(it["source_id"])
        return {"entities": self.entities, "edges": self.edges, "negative_edges": self.negative_edges,
                "sources": self.sources, "notes": notes}


def write_kb(out_dir, facts):
    """Ghi bốn JSON (schema + facts) vào out_dir."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for name in ("concepts.json", "relations.json", "rules.json"):
        (out_dir / name).write_text((SCHEMA / name).read_text(encoding="utf-8"), encoding="utf-8")
    (out_dir / "facts.json").write_text(json.dumps(facts, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def write_csv(out_dir, facts):
    """Bản CSV của facts để audit: một tệp mỗi loại thực thể, edges.csv, negative_edges.csv, sources.csv.

    Giá trị lồng (dict/list, gồm _meta) ghi dạng JSON trong một ô.
    """
    import csv
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    def cell(v):
        return json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v

    def dump(name, rows):
        cols = list(dict.fromkeys(k for r in rows for k in r))
        with (out_dir / f"{name}.csv").open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, cols)
            w.writeheader()
            w.writerows({k: cell(v) for k, v in r.items()} for r in rows)

    for concept, items in facts["entities"].items():
        dump(concept, items)
    for name in ("edges", "negative_edges"):
        dump(name, [{"id": e["id"], "relation": e["relation"], "subject_id": e["subject_id"], "object_id": e["object_id"],
                     "attributes": e["attributes"], "source_ids": e["_meta"]["source_ids"]} for e in facts[name]])
    dump("sources", facts["sources"])


def slug(text):
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def dish_id(url):
    """ID món từ slug URL chuẩn: .../ba-chi-chien-gion/ -> dish_ba_chi_chien_gion."""
    return "dish_" + slug(url.rstrip("/").rsplit("/", 1)[-1])


def assemble(foods, dishes, meals=(), menus=(), users=(), notes=()):
    """facts.json của build thật từ các bước đã duyệt; chỉ thêm Food mà món nhận dùng (không Food mồ côi).

    foods: build/sot02_index.json["foods"]; dishes: build/dishes.json["dishes"] (amount_g cho cả công thức);
    meals/menus: build/meals_menus.json; users: curation/users_approved.json["profiles"] + ["edges"].
    """
    fb = FactsBuilder()
    fb.add_catalogs()
    for d in sorted(dishes, key=lambda x: x["id"]):
        for code in sorted(d["ingredients"]):
            fb.add_food(code, foods[code])
        fb.add_entity("dish", {"id": d["id"], "name": d["name"], "servings": d["servings"], "recipe_status": "complete",
                               "source_url": d["url"],
                               "_meta": {"source_ids": ["source_sot01", "source_curation", *d.get("conversion_sources", [])],
                                         "grade": d["grade"],
                                         "skipped_seasonings": d["skipped_seasonings"],
                                         "excluded_components": d["excluded_components"],
                                         "role_source": d["role_source"],
                                         "component_dishes": d.get("component_dishes", [])}})
        for code, g in sorted(d["ingredients"].items()):
            fb.add_edge("uses_ingredient", d["id"], f"food_{code}",
                        {"amount_g": round(g, 3), "unit": "g", "quantity_basis": "recipe_total"},
                        ("source_sot01", "source_curation"))
        roles = [d["primary_role"]] + [r for r in d.get("secondary_roles", []) if r != d["primary_role"]]
        for i, role in enumerate(roles):
            fb.add_edge("has_meal_role", d["id"], f"role_{role}", {"is_primary": i == 0}, ("source_design", "source_curation"))
    for m in meals:
        fb.add_entity("meal", {"id": m["id"], "name": m["name"], "meal_type": m["meal_type"],
                               "_meta": {"source_ids": ["source_design"], "diet_group": m["diet_group"]}})
        fb.add_edge("instantiates_template", m["id"], m["template"], sources=("source_design",))
        for x in m["dishes"]:
            fb.add_edge("contains_dish", m["id"], x["id"], {"servings": x["servings"], "assigned_role": x["role"]},
                        ("source_design",))
    for mn in menus:
        fb.add_entity("menu", {"id": mn["id"], "name": mn["name"], "scope": "one_day",
                               "_meta": {"source_ids": ["source_design"], "diet_group": mn["diet_group"]}})
        for mid in mn["meals"]:
            fb.add_edge("contains_meal", mn["id"], mid, sources=("source_design",))
    for u in users:
        fb.add_entity("user_profile", {k: u[k] for k in ("id", "name", "profile", "weight_goal", "nutrition_goal",
                                                          "allergy_status", "avoid_status")}
                      | {"_meta": {"source_ids": ["source_synthetic"], "case": u.get("case")}})
        fb.add_edge("follows_diet", u["id"], u["diet"], sources=("source_synthetic",))
        for a in u.get("allergies", []):
            fb.add_edge("allergic_to", u["id"], a, sources=("source_synthetic",))
        for f in u.get("avoids", []):
            fb.add_edge("avoids_food", u["id"], f, sources=("source_synthetic",))
        for f, pref in u.get("food_preferences", []):
            fb.add_edge("prefers_food", u["id"], f, {"preference": pref}, ("source_synthetic",))
        for d, pref in u.get("dish_preferences", []):
            fb.add_edge("prefers_dish", u["id"], d, {"preference": pref}, ("source_synthetic",))
    return fb.facts(list(notes))
