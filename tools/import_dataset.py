"""Nhập nguyên liệu và món từ data/*.json vào CSTT.

  python tools/import_dataset.py usda                 # tải số liệu USDA, chỉ cần một lần
  python tools/import_dataset.py find "fish sauce"    # tìm mã FDC theo tên tiếng Anh
  python tools/import_dataset.py check                # kiểm tra dữ liệu, không ghi gì
  python tools/import_dataset.py build                # kiểm tra rồi ghi kb/facts_dataset.json

Người làm dữ liệu chỉ sửa data/foods.json và data/dishes.json (xem data/README.md).
Số liệu dinh dưỡng không nhập tay mà lấy từ USDA SR Legacy theo mã FDC. Số liệu đã
dùng được lưu lại ở data/usda_extract.json để người khác chạy được mà không cần tải USDA.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from kb_loader import DATASET_FILE, KBLoadError, KnowledgeBase, load_raw, merge_facts  # noqa: E402
from validate_kb import errors_only, validate  # noqa: E402

DATA_DIR = ROOT / "data"
KB_DIR = ROOT / "kb"
USDA_ZIP = DATA_DIR / "raw" / "usda_sr_legacy.zip"
USDA_URL = "https://fdc.nal.usda.gov/fdc-datasets/FoodData_Central_sr_legacy_food_csv_2018-04.zip"

FOOD_REQUIRED = ("id", "name", "food_state", "origin", "group", "allergens", "diets")
FOOD_OPTIONAL = ("fdc_id", "nutrients", "source_id", "source_record", "allergens_complete", "note")
DISH_REQUIRED = ("id", "name", "servings", "role", "meals", "ingredients")
DISH_OPTIONAL = ("recipe_url", "note")

RAW_STATES = {"raw", "dry", "uncooked"}
COOKED_STATES = {"cooked", "boiled", "hard_boiled", "steamed", "roasted", "dry_roasted", "fried", "grilled",
                 "baked", "stewed", "braised", "pan_browned"}
RAW_TEXT = re.compile(r"\b(raw|uncooked|unprepared)\b|\bdry\b(?!\s*(?:heat|roasted|-roasted))", re.I)
COOKED_TEXT = re.compile(r"\b(cooked|boiled|roasted|fried|baked|grilled|steamed|stewed|braised|broiled|simmered|"
                         r"pan-browned)\b", re.I)

# Gợi ý dị nguyên từ tên tiếng Anh của USDA và tên tiếng Việt. Chỉ để nhắc xem lại, không tự kết luận.
NOT_ALLERGEN = re.compile(r"coconut (?:milk|cream|water)|soy ?milk|almond milk|peanut butter|butternut|"
                          r"sữa đậu nành|sữa dừa|cà chua|cà rốt|cà tím", re.I)
ALLERGEN_HINTS = {
    "allergen_shellfish": r"shrimp|prawn|\bcrabs?\b|lobster|crayfish|crustacean|\btôm\b|\bcua\b|\bghẹ\b|\bruốc\b",
    "allergen_fish": r"\bfish\b|anchov|\btuna\b|salmon|\bcod\b|catfish|mackerel|tilapia|sardine|herring|trout|"
                     r"snapper|\bcá\b|nước mắm",
    "allergen_wheat": r"\bwheat\b|\bbread\b|spaghetti|\bpasta\b|macaroni|semolina|\bbánh mì\b|\bmì sợi\b|\bbột mì\b",
    "allergen_soy": r"\bsoy|tofu|\bmiso\b|tempeh|edamame|đậu nành|đậu hũ|đậu phụ|nước tương|xì dầu|tàu hũ",
    "allergen_peanut": r"peanut|đậu phộng|\blạc\b",
    "allergen_tree_nut": r"almond|cashew|walnut|pecan|pistachio|hazelnut|macadamia|brazilnut|pine nut|hạt điều|"
                         r"hạnh nhân|óc chó",
    "allergen_sesame": r"sesame|tahini|\bmè\b|\bvừng\b",
    "allergen_milk": r"\bmilk\b|cheese|\bbutter\b|yogurt|\bcream\b|\bwhey\b|phô mai|sữa",
    "allergen_egg": r"\beggs?\b|\btrứng\b",
}

# Ngưỡng nhắc xem lại, tính trên một khẩu phần. Chọn theo kinh nghiệm để bắt lỗi nhập, không phải chuẩn dinh dưỡng.
KCAL_RANGE = (30, 1200)
MAX_DISH_G = 1200
MAX_INGREDIENT_G = 600
MAX_FAT_G = 40
DENSE_STARCH_KCAL, MAX_DENSE_STARCH_G = 300, 120


class Report:
    def __init__(self):
        self.errors: list[str] = []
        self.reviews: list[str] = []

    def error(self, where, message):
        self.errors.append(f"{where}: {message}")

    def review(self, where, message):
        self.reviews.append(f"{where}: {message}")


# ----- đọc dữ liệu ------------------------------------------------------------
def read_json(path: Path, default=None):
    if not path.exists() and default is not None:
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as exc:
        raise KBLoadError(f"{path.name}: JSON sai cú pháp ở dòng {exc.lineno}, cột {exc.colno} ({exc.msg}). "
                          "Thường do thiếu hoặc thừa dấu phẩy ngay trước vị trí này.") from exc


def load_data(data_dir: Path = DATA_DIR) -> dict:
    foods = read_json(data_dir / "foods.json")
    dishes = read_json(data_dir / "dishes.json")
    return {"sources": foods.get("sources", []), "foods": foods.get("foods", []),
            "dishes": dishes.get("dishes", []), "extract": read_json(data_dir / "usda_extract.json", {})}


class Usda:
    """Đọc food.csv và food_nutrient.csv trong tệp ZIP USDA SR Legacy."""

    def __init__(self, path: Path = USDA_ZIP):
        self.path = path

    def _rows(self, zf, name):
        member = next((n for n in zf.namelist() if n.rsplit("/", 1)[-1] == name), None)
        if member is None:
            raise KBLoadError(f"{self.path.name} không có {name}; hãy tải lại bằng lệnh usda")
        with zf.open(member) as fh:
            yield from csv.DictReader(io.TextIOWrapper(fh, encoding="utf-8-sig", newline=""))

    def search(self, words: list[str]) -> list[tuple[int, str]]:
        with zipfile.ZipFile(self.path) as zf:
            return [(int(r["fdc_id"]), r["description"]) for r in self._rows(zf, "food.csv")
                    if all(w.lower() in r["description"].lower() for w in words)]

    def extract(self, fdc_ids: set[int], nutrient_ids: set[int]) -> dict:
        out = {}
        with zipfile.ZipFile(self.path) as zf:
            for r in self._rows(zf, "food.csv"):
                if int(r["fdc_id"]) in fdc_ids:
                    out[r["fdc_id"]] = {"description": r["description"], "nutrients": {}}
            for r in self._rows(zf, "food_nutrient.csv"):
                if r["fdc_id"] in out and int(r["nutrient_id"]) in nutrient_ids and r["amount"] != "":
                    out[r["fdc_id"]]["nutrients"][r["nutrient_id"]] = {"amount": float(r["amount"]), "record": r["id"]}
        return out


def nutrient_ids(kb: KnowledgeBase) -> dict[str, int]:
    return {n["id"]: n["usda_nutrient_id"] for n in kb.items("nutrient")}


def fill_extract(data: dict, kb: KnowledgeBase, usda: Usda) -> bool:
    """Bổ sung số liệu USDA cho các mã FDC chưa có; trả về True nếu có thay đổi."""
    wanted = {f["fdc_id"] for f in data["foods"] if isinstance(f.get("fdc_id"), int)}
    missing = {i for i in wanted if str(i) not in data["extract"]}
    if not missing or not usda.path.exists():
        return False
    found = usda.extract(missing, set(nutrient_ids(kb).values()))
    data["extract"].update(found)
    return bool(found)


# ----- kiểm tra ---------------------------------------------------------------
def _enum(raw, concept, attribute):
    spec = next(c for c in raw["concepts"]["concepts"] if c["id"] == concept)
    return next(a for a in spec["attributes"] if a["name"] == attribute)["enum"]


def _full(prefix: str, value):
    return value if not isinstance(value, str) or value.startswith(prefix) else prefix + value


def _check_keys(rep, where, item, required, optional) -> bool:
    missing = [k for k in required if k not in item]
    if missing:
        rep.error(where, f"thiếu trường {', '.join(missing)}")
    unknown = [k for k in item if k not in required + optional]
    if unknown:
        rep.error(where, f"trường lạ {', '.join(unknown)}; kiểm tra lại chính tả")
    return not missing


def _check_id(rep, where, value, prefix, taken) -> bool:
    if not isinstance(value, str) or not re.fullmatch(prefix + r"[a-z0-9]+(_[a-z0-9]+)*", value):
        rep.error(where, f"id phải có dạng {prefix}ten_tieng_anh, chỉ gồm chữ thường không dấu, số và dấu _")
        return False
    if value in taken:
        rep.error(where, "id đã được dùng, hãy chọn id khác hoặc dùng lại mục đã có")
        return False
    taken.add(value)
    return True


def _check_list(rep, where, name, values, allowed) -> list[str]:
    if not isinstance(values, list):
        rep.error(where, f"{name} phải là danh sách, ví dụ [] hoặc [\"{allowed[0]}\"]")
        return []
    bad = [v for v in values if v not in allowed]
    if bad:
        rep.error(where, f"{name} có giá trị không hợp lệ {bad}; chọn trong {', '.join(allowed)}")
    if len(set(map(str, values))) != len(values):
        rep.error(where, f"{name} bị lặp giá trị")
    return [v for v in values if v in allowed]


def food_nutrients(food: dict, data: dict, kb: KnowledgeBase) -> dict[str, dict]:
    """{nutrient_id: {"value", "record"}}; chất chưa biết có value None."""
    out = {}
    if "fdc_id" in food:
        found = data["extract"].get(str(food["fdc_id"]), {}).get("nutrients", {})
        for nid, usda_id in nutrient_ids(kb).items():
            cell = found.get(str(usda_id))
            out[nid] = {"value": cell["amount"] if cell else None, "record": cell["record"] if cell else None}
    else:
        given = food.get("nutrients") or {}
        for nid in nutrient_ids(kb):
            value = given.get(nid.removeprefix("nutrient_"))
            out[nid] = {"value": value, "record": food.get("source_record") if value is not None else None}
    return out


def check_foods(data, raw, kb, rep) -> dict[str, dict]:
    """Kiểm tra nguyên liệu; trả về các nguyên liệu dùng được theo id."""
    groups = [g["id"] for g in kb.items("food_group")]
    allergens = [a["id"] for a in kb.items("allergen")]
    diets = [d["id"] for d in kb.items("diet_pattern")]
    origins = _enum(raw, "food", "origin")
    short = [n.removeprefix("nutrient_") for n in nutrient_ids(kb)]
    sources = set(kb.sources) | {s.get("id") for s in data["sources"]}
    taken = set(kb.entities)
    fdc_owner = {f["_meta"]["fdc_id"]: f["id"] for f in kb.items("food") if f.get("_meta", {}).get("fdc_id")}
    good = {}
    for i, food in enumerate(data["foods"], 1):
        where = food.get("id") or f"foods.json mục thứ {i}"
        if not _check_keys(rep, where, food, FOOD_REQUIRED, FOOD_OPTIONAL):
            continue
        if not _check_id(rep, where, food["id"], "food_", taken):
            continue
        good[food["id"]] = food
        if food["origin"] not in origins:
            rep.error(where, f"origin={food['origin']!r} không hợp lệ; chọn trong {', '.join(origins)}")
        food["group"] = _full("group_", food["group"])
        if food["group"] not in groups:
            rep.error(where, f"group={food['group']!r} không hợp lệ; chọn trong {', '.join(groups)}")

        # dị nguyên và chế độ ăn: null = chưa biết
        if food["allergens"] is not None:
            food["allergens"] = _check_list(rep, where, "allergens", [_full("allergen_", a) for a in food["allergens"]]
                                            if isinstance(food["allergens"], list) else food["allergens"], allergens)
        if food["diets"] is not None:
            food["diets"] = _check_list(rep, where, "diets", [_full("diet_", d) for d in food["diets"]]
                                        if isinstance(food["diets"], list) else food["diets"], diets)
        declared, allowed = food["allergens"] or [], food["diets"] or []
        for origin, needed in (("dairy", "allergen_milk"), ("egg", "allergen_egg")):
            if food["origin"] == origin and food["allergens"] is not None and needed not in declared:
                rep.error(where, f"origin={origin} nhưng allergens thiếu {needed}")
        if food["origin"] in ("meat", "seafood") and {"diet_vegetarian", "diet_vegan"} & set(allowed):
            rep.error(where, f"origin={food['origin']} không thể hợp chế độ chay hoặc thuần chay")
        if food["origin"] in ("dairy", "egg") and "diet_vegan" in allowed:
            rep.error(where, f"origin={food['origin']} không thể hợp chế độ thuần chay")
        if "diet_vegan" in allowed and not {"diet_vegetarian", "diet_ordinary"} <= set(allowed):
            rep.error(where, "đã hợp thuần chay thì phải hợp cả vegetarian và ordinary")
        if food["origin"] == "plant" and food["diets"] is not None and "diet_vegan" not in allowed:
            rep.review(where, "nguồn gốc thực vật nhưng không hợp thuần chay, có đúng không?")

        # nguồn số liệu dinh dưỡng
        description = ""
        if ("fdc_id" in food) == ("nutrients" in food):
            rep.error(where, "cần đúng một trong hai: fdc_id (lấy từ USDA) hoặc nutrients (nguồn khác)")
        elif "fdc_id" in food:
            fdc = food["fdc_id"]
            if not isinstance(fdc, int) or isinstance(fdc, bool):
                rep.error(where, f"fdc_id phải là số, đang là {fdc!r}")
            elif fdc in fdc_owner:
                rep.error(where, f"mã FDC {fdc} đã dùng cho {fdc_owner[fdc]}, hãy dùng lại nguyên liệu đó")
            else:
                fdc_owner[fdc] = food["id"]
                record = data["extract"].get(str(fdc))
                if record is None:
                    rep.error(where, f"chưa có số liệu cho mã FDC {fdc}: mã không thuộc USDA SR Legacy, "
                                     "hoặc chưa chạy lệnh usda")
                else:
                    description = record["description"]
        else:
            if food.get("source_id") not in sources:
                rep.error(where, "nutrients cần source_id đã khai báo trong mục sources của foods.json")
            if not food.get("source_record"):
                rep.error(where, "nutrients cần source_record (số trang hoặc mã dòng trong nguồn)")
            given = food["nutrients"] if isinstance(food["nutrients"], dict) else {}
            for name, value in given.items():
                if name not in short:
                    rep.error(where, f"nutrients có chất lạ {name!r}; chọn trong {', '.join(short)}")
                elif value is not None and (isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0):
                    rep.error(where, f"nutrients.{name}={value!r} phải là số không âm hoặc null")
            if "energy" not in given:
                rep.error(where, "nutrients thiếu energy")

        state = food["food_state"]
        if description:
            is_raw, is_cooked = bool(RAW_TEXT.search(description)), bool(COOKED_TEXT.search(description))
            if state in COOKED_STATES and is_raw and not is_cooked:
                rep.error(where, f"ghi food_state={state} nhưng mã FDC là bản sống/khô: \"{description}\"")
            if state in RAW_STATES and is_cooked and not is_raw:
                rep.error(where, f"ghi food_state={state} nhưng mã FDC là bản đã chín: \"{description}\"")
            unknown = [n for n, c in food_nutrients(food, data, kb).items() if c["value"] is None]
            if unknown:
                rep.review(where, f"USDA không có số liệu {', '.join(unknown)}; KB sẽ ghi là chưa biết")
        if food["allergens"] is not None:
            text = NOT_ALLERGEN.sub(" ", f"{food['name']} | {description}")
            for allergen, pattern in ALLERGEN_HINTS.items():
                hit = re.search(pattern, text, re.I)
                if hit and allergen not in declared:
                    rep.review(where, f"tên có \"{hit.group(0)}\" nhưng allergens không có {allergen}")
    return good


def dish_energy(dish, energy) -> float | None:
    values = [(energy.get(i["food"]), i["amount_g"]) for i in dish["ingredients"]]
    if any(v is None for v, _ in values):
        return None
    return sum(v * g / 100 for v, g in values) / dish["servings"]


def check_dishes(data, raw, kb, foods, rep) -> dict[str, dict]:
    roles = _enum(raw, "dish", "role")
    meals = [s["meal_type"] for s in kb.items("meal_slot")]
    energy = {f["id"]: kb.nutrient_value(f["id"], "nutrient_energy") for f in kb.items("food")}
    energy.update({fid: food_nutrients(f, data, kb)["nutrient_energy"]["value"] for fid, f in foods.items()})
    group = {f["id"]: kb.group_of(f["id"]) for f in kb.items("food")}
    group.update({fid: f["group"] for fid, f in foods.items()})
    declared = {f.get("id") for f in data["foods"]}
    taken = set(kb.entities) | set(foods)
    names = {d["name"].strip().lower(): d["id"] for d in kb.items("dish")}
    recipes = {}
    for d in kb.items("dish"):
        recipes[frozenset(e["object_id"] for e in kb.objects("uses_ingredient", d["id"]))] = d["id"]
    good = {}
    for i, dish in enumerate(data["dishes"], 1):
        where = dish.get("id") or f"dishes.json mục thứ {i}"
        if not _check_keys(rep, where, dish, DISH_REQUIRED, DISH_OPTIONAL):
            continue
        if not _check_id(rep, where, dish["id"], "dish_", taken):
            continue
        ok = True
        if dish["role"] not in roles:
            rep.error(where, f"role={dish['role']!r} không hợp lệ; chọn trong {', '.join(roles)}")
        if not _check_list(rep, where, "meals", dish["meals"], meals):
            rep.error(where, "meals cần ít nhất một bữa")
        if not isinstance(dish["servings"], int) or isinstance(dish["servings"], bool) or dish["servings"] < 1:
            rep.error(where, "servings phải là số nguyên từ 1")
            ok = False
        items = dish["ingredients"]
        if not isinstance(items, list) or not items:
            rep.error(where, "ingredients phải có ít nhất một nguyên liệu")
            continue
        seen = set()
        for item in items:
            fid = item.get("food") if isinstance(item, dict) else None
            grams = item.get("amount_g") if isinstance(item, dict) else None
            if fid is None or grams is None or len(item) != 2:
                rep.error(where, f"mỗi nguyên liệu có dạng {{\"food\": ..., \"amount_g\": ...}}, đang là {item}")
                ok = False
                continue
            if fid not in energy:
                rep.error(where, f"nguyên liệu {fid!r} " + ("đang có lỗi trong foods.json" if fid in declared
                                                           else "không có trong KB lẫn foods.json"))
                ok = False
            if isinstance(grams, bool) or not isinstance(grams, (int, float)) or grams <= 0:
                rep.error(where, f"{fid}: amount_g={grams!r} phải là số lớn hơn 0")
                ok = False
            if fid in seen:
                rep.error(where, f"{fid} bị ghi hai lần, hãy cộng dồn số gram")
            seen.add(fid)
        if not ok:
            continue
        good[dish["id"]] = dish

        name = dish["name"].strip().lower()
        if name in names:
            rep.review(where, f"trùng tên với {names[name]}")
        names.setdefault(name, dish["id"])
        key = frozenset(seen)
        if key in recipes:
            rep.review(where, f"dùng đúng các nguyên liệu như {recipes[key]}, có phải một món không?")
        recipes.setdefault(key, dish["id"])

        n = dish["servings"]
        kcal = dish_energy(dish, energy)
        if kcal is not None and not KCAL_RANGE[0] <= kcal <= KCAL_RANGE[1]:
            rep.review(where, f"một khẩu phần có {kcal:.0f} kcal, ngoài khoảng {KCAL_RANGE[0]}–{KCAL_RANGE[1]}; "
                              "kiểm tra số gram và servings")
        total = sum(i["amount_g"] for i in items) / n
        if total > MAX_DISH_G:
            rep.review(where, f"một khẩu phần nặng {total:.0f} g")
        for item in items:
            fid, grams = item["food"], item["amount_g"] / n
            if grams > MAX_INGREDIENT_G:
                rep.review(where, f"{fid}: {grams:.0f} g mỗi khẩu phần")
            elif group.get(fid) == "group_fats_oils" and grams > MAX_FAT_G:
                rep.review(where, f"{fid}: {grams:.0f} g chất béo mỗi khẩu phần")
            elif (group.get(fid) == "group_starch" and (energy.get(fid) or 0) > DENSE_STARCH_KCAL
                  and grams > MAX_DENSE_STARCH_G):
                rep.review(where, f"{fid}: {grams:.0f} g tinh bột khô mỗi khẩu phần; có phải số gram lúc đã chín?")
    no_url = [did for did, d in good.items() if not d.get("recipe_url")]
    if no_url:
        shown = ", ".join(no_url[:5]) + (", ..." if len(no_url) > 5 else "")
        rep.review("dishes.json", f"{len(no_url)} món chưa có recipe_url (link công thức tham khảo): {shown}")
    used = {i["food"] for d in good.values() for i in d["ingredients"]}
    unused = [fid for fid in foods if fid not in used]
    if unused and data["dishes"]:
        rep.review("foods.json", f"{len(unused)} nguyên liệu chưa dùng trong món nào: {', '.join(unused)}")
    return good


# ----- sinh Facts ----------------------------------------------------------------
def build_facts(data, kb, foods, dishes) -> dict:
    """Sinh khối Facts cho kb/facts_dataset.json. ID cạnh suy từ hai đầu mút nên chạy lại vẫn giữ nguyên."""
    out = {"generated_by": "tools/import_dataset.py; không sửa tay, hãy sửa data/*.json rồi chạy lại",
           "entities": {"food": [], "nutrient_content": [], "dish": []}, "edges": [], "negative_edges": [],
           "sources": [s for s in data["sources"] if s["id"] not in kb.sources]}
    slots = {s["meal_type"]: s["id"] for s in kb.items("meal_slot")}

    def edge(relation, s, o, sources, attributes=None):
        out["edges"].append({"id": f"fact_{s}__{o}", "relation": relation, "subject_id": s, "object_id": o,
                             "attributes": attributes or {}, "_meta": {"source_ids": sources}})

    for fid, food in foods.items():
        from_usda = "fdc_id" in food
        source = "source_usda" if from_usda else food["source_id"]
        meta = {"source_ids": [source, "source_design"], "imported_from": "data/foods.json"}
        if from_usda:
            meta.update(fdc_id=food["fdc_id"],
                        source_description=data["extract"][str(food["fdc_id"])]["description"])
        complete = food["allergens"] is not None and food.get("allergens_complete", True)
        out["entities"]["food"].append({
            "id": fid, "name": food["name"], "food_state": food["food_state"], "origin": food["origin"],
            "allergen_status": "complete" if complete else "unknown",
            "diet_status": "complete" if food["diets"] is not None else "unknown", "_meta": meta})
        edge("belongs_to_group", fid, food["group"], ["source_design"])
        for nid, cell in food_nutrients(food, data, kb).items():
            nc = f"nc_{fid.removeprefix('food_')}_{nid.removeprefix('nutrient_')}"
            known = cell["value"] is not None
            out["entities"]["nutrient_content"].append({
                "id": nc, "value": cell["value"], "basis_g": 100, "status": "known" if known else "unknown",
                "source_id": source, "source_record_id": str(cell["record"]) if known else None})
            edge("has_nutrient_content", fid, nc, [source])
            edge("measures_nutrient", nc, nid, [source])
        for allergen in food["allergens"] or []:
            edge("contains_allergen", fid, allergen, ["source_fda", source, "source_design"])
        for diet in food["diets"] or []:
            named = {"diet_vegetarian": ["source_vegetarian"], "diet_vegan": ["source_vegan"]}.get(diet, [])
            edge("compatible_with_diet", fid, diet, named + ["source_design"])
    for did, dish in dishes.items():
        meta = {"source_ids": ["source_design"], "imported_from": "data/dishes.json"}
        if dish.get("recipe_url"):
            meta["recipe_url"] = dish["recipe_url"]
        out["entities"]["dish"].append({"id": did, "name": dish["name"], "servings": dish["servings"],
                                        "role": dish["role"], "recipe_status": "complete", "_meta": meta})
        for meal in dish["meals"]:
            edge("suitable_for", did, slots[meal], ["source_design"])
        for item in dish["ingredients"]:
            edge("uses_ingredient", did, item["food"], ["source_design"],
                 {"amount_g": item["amount_g"], "unit": "g", "quantity_basis": "recipe_total"})
    return out


def dump_facts(facts: dict) -> str:
    """Mỗi bản ghi một dòng để xem diff trên GitHub dễ hơn."""
    def rows(items, pad):
        return ",\n".join(pad + json.dumps(x, ensure_ascii=False) for x in items)

    def block(name, items, pad):
        return f'{pad}"{name}": [\n{rows(items, pad + "  ")}\n{pad}]' if items else f'{pad}"{name}": []'

    entities = ",\n".join(block(k, v, "    ") for k, v in facts["entities"].items())
    parts = [f'  "generated_by": {json.dumps(facts["generated_by"], ensure_ascii=False)}',
             f'  "entities": {{\n{entities}\n  }}']
    parts += [block(k, facts[k], "  ") for k in ("edges", "negative_edges", "sources")]
    return "{\n" + ",\n".join(parts) + "\n}\n"


def statistics(kb: KnowledgeBase) -> list[str]:
    """Thống kê trên KB đã gộp, để biết còn thiếu loại món nào."""
    dishes = [d["id"] for d in kb.items("dish")]

    def foods(d):
        return [e["object_id"] for e in kb.objects("uses_ingredient", d)]

    vegan = [d for d in dishes if all(kb.edge("compatible_with_diet", f, "diet_vegan") for f in foods(d))]
    lines = [f"nguyên liệu: {len(kb.items('food'))}; món: {len(dishes)}; món thuần chay: {len(vegan)}"]
    per_slot = [f"{s['name'].lower()} {len(kb.subjects('suitable_for', s['id']))}" for s in kb.items("meal_slot")]
    lines.append("món theo bữa: " + ", ".join(per_slot))
    roles: dict[str, int] = {}
    for d in kb.items("dish"):
        roles[d["role"]] = roles.get(d["role"], 0) + 1
    lines.append("món theo vai trò: " + ", ".join(f"{k} {v}" for k, v in sorted(roles.items())))
    counts = []
    for a in kb.items("allergen"):
        having = {e["subject_id"] for e in kb.subjects("contains_allergen", a["id"])}
        counts.append(f"{a['name'].lower()} {sum(1 for d in dishes if having & set(foods(d)))}")
    lines.append("món có dị nguyên: " + ", ".join(counts))
    return lines


def run_checks(data: dict, raw: dict) -> tuple[Report, dict | None, KnowledgeBase]:
    """Kiểm tra dữ liệu trên KB gốc; trả về (báo cáo, Facts sinh ra hoặc None nếu có lỗi, KB đã gộp)."""
    kb, rep = KnowledgeBase(raw), Report()
    foods = check_foods(data, raw, kb, rep)
    dishes = check_dishes(data, raw, kb, foods, rep)
    if rep.errors:
        return rep, None, kb
    facts = build_facts(data, kb, foods, dishes)
    merged = dict(raw, facts=merge_facts(raw["facts"], facts))
    for issue in validate(merged):
        (rep.errors if issue.severity == "error" else rep.reviews).append(f"{issue.where}: {issue.message}")
    return rep, (None if rep.errors else facts), KnowledgeBase(merged)


# ----- dòng lệnh -----------------------------------------------------------------
def compare_base(kb: KnowledgeBase, usda: Usda) -> tuple[int, int, list[str]]:
    """Đối chiếu số liệu USDA vừa tải với các thực phẩm đã có trong KB."""
    ids = nutrient_ids(kb)
    foods = [f for f in kb.items("food") if f.get("_meta", {}).get("fdc_id")]
    found = usda.extract({f["_meta"]["fdc_id"] for f in foods}, set(ids.values()))
    same, total, diffs = 0, 0, []
    for f in foods:
        cells = found.get(str(f["_meta"]["fdc_id"]), {}).get("nutrients", {})
        for nid, usda_id in ids.items():
            total += 1
            record = kb.nutrient_content(f["id"], nid) or {}
            cell = cells.get(str(usda_id), {})
            old = (record.get("value"), record.get("source_record_id"))
            new = (cell.get("amount"), cell.get("record"))
            if old == new:
                same += 1
            else:
                diffs.append(f"{f['id']}/{nid}: KB {old}, USDA {new}")
    return same, total, diffs


def cmd_usda(_args) -> int:
    if not USDA_ZIP.exists():
        USDA_ZIP.parent.mkdir(parents=True, exist_ok=True)
        print(f"Đang tải {USDA_URL}")
        partial = USDA_ZIP.with_suffix(".part")
        request = urllib.request.Request(USDA_URL, headers={"User-Agent": "Mozilla/5.0"})
        try:
            with urllib.request.urlopen(request, timeout=120) as response, partial.open("wb") as fh:
                while chunk := response.read(1 << 16):
                    fh.write(chunk)
        except OSError as exc:
            print(f"Không tải được ({exc}). Hãy mở link trên bằng trình duyệt rồi lưu tệp thành {USDA_ZIP}")
            return 1
        partial.replace(USDA_ZIP)
    same, total, diffs = compare_base(KnowledgeBase(load_raw(KB_DIR, with_dataset=False)), Usda())
    print(f"Đã có {USDA_ZIP.relative_to(ROOT)}. Đối chiếu với thực phẩm có sẵn trong KB: {same}/{total} số liệu khớp.")
    for d in diffs[:10]:
        print(f"  lệch {d}")
    return 1 if diffs else 0


def cmd_find(args) -> int:
    if not USDA_ZIP.exists():
        print("Chưa có dữ liệu USDA. Chạy trước: python tools/import_dataset.py usda")
        return 1
    hits = Usda().search(args.words.split())
    for fdc, description in hits[:args.top]:
        print(f"{fdc:>8}  {description}")
    print(f"{len(hits)} kết quả" + (f", đang hiện {args.top}" if len(hits) > args.top else ""))
    return 0 if hits else 1


def cmd_check(args) -> int:
    raw = load_raw(KB_DIR, with_dataset=False)
    data = load_data()
    extract_changed = fill_extract(data, KnowledgeBase(raw), Usda())
    rep, facts, merged = run_checks(data, raw)
    print(f"Kiểm tra {len(data['foods'])} nguyên liệu và {len(data['dishes'])} món trong data/")
    if rep.errors:
        print(f"\nLỖI ({len(rep.errors)}), phải sửa:")
        print("\n".join(f"  - {e}" for e in rep.errors))
    if rep.reviews:
        print(f"\nCẦN XEM LẠI ({len(rep.reviews)}), có thể vẫn đúng:")
        print("\n".join(f"  - {r}" for r in rep.reviews))
    if facts is None:
        print("\nKết quả: CHƯA ĐẠT, chưa ghi gì vào KB")
        return 1
    print("\nThống kê KB sau khi nhập (tính cả dữ liệu có sẵn):")
    print("\n".join(f"  {line}" for line in statistics(merged)))

    target, text = KB_DIR / DATASET_FILE, dump_facts(facts)
    in_sync = target.exists() and target.read_text(encoding="utf-8") == text
    if args.command == "build":
        if extract_changed:
            used = {str(f["fdc_id"]) for f in data["foods"] if "fdc_id" in f}
            kept = {k: data["extract"][k] for k in sorted(used, key=int)}
            (DATA_DIR / "usda_extract.json").write_text(
                json.dumps(kept, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
        target.write_text(text, encoding="utf-8", newline="\n")
        print(f"\nKết quả: ĐẠT, đã ghi kb/{DATASET_FILE}")
    elif args.sync and not in_sync:
        print(f"\nKết quả: kb/{DATASET_FILE} chưa khớp với data/. Chạy: python tools/import_dataset.py build")
        return 1
    else:
        print("\nKết quả: ĐẠT" + ("" if in_sync else f". Chạy lệnh build để ghi kb/{DATASET_FILE}"))
    return 0


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Nhập nguyên liệu và món từ data/*.json vào CSTT.")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("usda", help="tải số liệu USDA SR Legacy và đối chiếu với KB").set_defaults(run=cmd_usda)
    p = sub.add_parser("find", help="tìm mã FDC theo tên tiếng Anh")
    p.add_argument("words", help='ví dụ "fish sauce"')
    p.add_argument("--top", type=int, default=20)
    p.set_defaults(run=cmd_find)
    p = sub.add_parser("check", help="kiểm tra dữ liệu, không ghi")
    p.add_argument("--sync", action="store_true", help="báo lỗi nếu kb/ chưa được sinh lại từ data/ (dùng trong CI)")
    p.set_defaults(run=cmd_check)
    sub.add_parser("build", help="kiểm tra rồi ghi vào kb/").set_defaults(run=cmd_check)
    args = parser.parse_args(argv)
    try:
        return args.run(args)
    except KBLoadError as exc:
        print(f"LỖI: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
