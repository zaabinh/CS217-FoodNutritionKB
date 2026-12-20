"""Thử chính sách tính dinh dưỡng theo gram trên cache SOT01. Kết quả ở build/estimate/.

Thứ tự nguồn (người duyệt 19/12/2026): SOT02 2007 -> mã mới của CSDL Viện Dinh dưỡng (viendinhduong.vn, chỉ các mã
không có trong bảng 2007, chỉ tên người duyệt nhận trong curation/vdd_aliases.csv) -> USDA SR28 cho chỉ số còn thiếu.
"""
import argparse
import csv
import hashlib
import io
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from zipfile import ZipFile

from build_dishes import BUILD, CURATION, MASS, ROOT, components, key, resolve_role, unit_conversion
from sot02 import NUTRIENTS

USDA_URL = "https://www.ars.usda.gov/ARSUserFiles/80400535/DATA/SR/sr28/dnload/sr28asc.zip"
SR28_SHA = "8308fd1d224ef1e5331093748007180da01a7ac713cbac6a1f5bc2a03e1ee70a"
TAGS = [n[1] for n in NUTRIENTS]
# SR28 has total dietary fibre (291), not crude fibre (FIBC).
SR_TAGS = dict(zip("208 203 204 205 301 303 309 320 404 405 406 415 435 418 401".split(),
                   [t for t in TAGS if t != "FIBC"], strict=True))
# Dòng thiếu lượng được cho qua khi chọn món (quyết định người duyệt 19/12/2026); món vẫn cần đủ nguyên liệu chính.
SKIPPABLE_MISSING = {"Danh sách ghép nhiều mục, không ghi số", "Dòng sản phẩm liên kết, không ghi số",
                     "Danh sách có nhãn Gia vị, không ghi số", "Nhóm ăn kèm, rau nêm hoặc dụng cụ, không ghi số"}


def missing_amount_category(c):
    """Nhóm nguyên nhân của dòng không ghi lượng; thứ tự kiểm tra khớp missing_amount_causes.csv."""
    if re.search(r"\d", c["raw"]):
        return "Dòng gốc có chữ số hoặc phân số"
    if c["kind"] == "product":
        return "Dòng sản phẩm liên kết, không ghi số"
    if c["group"] == "seasoning_list":
        return "Danh sách có nhãn Gia vị, không ghi số"
    if c["group"] in ("accompaniment", "garnish", "tool"):
        return "Nhóm ăn kèm, rau nêm hoặc dụng cụ, không ghi số"
    if c["group"] == "list":
        return "Danh sách ghép nhiều mục, không ghi số"
    return "Dòng đơn khác, không ghi số"


def main_line_ok(row):
    """Nguyên liệu chính tính được, hoặc thiếu lượng thuộc nhóm được cho qua."""
    return "grams" in row or row.get("missing_amount_category") in SKIPPABLE_MISSING


# Khóa chỉ số của API viendinhduong.vn -> thẻ SOT02; FIBC và DFE khớp giá trị bảng 2007 trên mã trùng (272/291, 195/202).
VDD_KEYS = {"energy": "ENERC", "protein": "PROTCNT", "total-lipid-fat": "FAT", "carbohydrate-by-difference": "CHOCDF",
            "fibre-total-dietary": "FIBC", "ca": "CA", "calcium": "CA", "fe": "FE", "zn": "ZN", "vit-a-rae": "VITA_RAE",
            "thiamin": "THIA", "riboflavin": "RIBF", "niacin": "NIA", "vit-b6": "VITB6A", "folate-total": "DFE",
            "vit-b12": "VITB12", "vit-c": "VITC"}
VDD_FOODS = ROOT / "data/raw/viendinhduong/foods.json"


def load_vdd(path, known_codes):
    """Mã mới (không có trong bảng 2007) của CSDL Viện -> {mã: {"values", "name_vi", "source"}}; thiếu file thì rỗng."""
    if not path.exists():
        return {}
    foods = {}
    for x in json.loads(path.read_text(encoding="utf-8"))["data"]:
        if x["code"] in known_codes:
            continue
        values = {VDD_KEYS[n["key"]]: float(n["value"]) for n in x["nutrition"]
                  if n["key"] in VDD_KEYS and n.get("value") is not None}
        # Carbohydrate tính theo hiệu số có thể âm vài phần trăm gam do làm tròn (vd thịt ngan luộc -0,03 g): coi là 0.
        values = {t: (0.0 if -0.5 < v < 0 else v) for t, v in values.items()}
        energy = x.get("energy")
        macros = sum(values.get(t, 0) for t in ("PROTCNT", "FAT", "CHOCDF"))
        # API ghi 0/1 kcal khi ô năng lượng trống (vd kem tươi 35,5 g béo): coi là thiếu, không tự tính lại.
        if energy is not None and not (energy <= 1 and macros > 1):
            values["ENERC"] = float(energy)
        foods[x["code"]] = {"values": values, "name_vi": x["name_vi"], "source": "viendinhduong", "edible_portion_ratio": None}
    return foods


def read_vdd_aliases(path, foods):
    """Tên người duyệt nhận (decision=accept) -> mã mới của Viện."""
    if not path.exists():
        return {}
    rows = [r for r in csv.DictReader(path.open(encoding="utf-8-sig")) if r["decision"] == "accept"]
    unknown = [r["vdd_code"] for r in rows if r["vdd_code"] not in foods]
    if unknown:
        raise ValueError(f"vdd_aliases.csv có mã không thuộc mã mới của Viện: {unknown}")
    return {key(r["key"]): r["vdd_code"] for r in rows}


PREP = re.compile(r" (?:băm(?: nhỏ| nhuyễn)?|cắt (?:nhỏ|lát|khúc|hạt lựu|sợi)|thái (?:nhỏ|lát|sợi)|đập dập)$")


def load_usda(path, crosswalk):
    if hashlib.sha256(path.read_bytes()).hexdigest() != SR28_SHA:
        raise ValueError("Sai phiên bản SR28. Nguồn: " + USDA_URL)
    aliases = {}
    with crosswalk.open(encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            for alias in row["ingredient_keys"].split("|"):
                if alias in aliases:
                    raise ValueError(alias)
                aliases[alias] = row["ndb_no"]
    foods = {code: {"values": {}, "portions": {}} for code in aliases.values()}
    with ZipFile(path) as archive:
        def rows(table):
            with archive.open(table + ".txt") as file:
                yield from csv.reader(io.TextIOWrapper(file, encoding="latin1"), delimiter="^", quotechar="~")

        for code, group, name, *rest in rows("FOOD_DES"):
            if code in foods:
                foods[code].update(name=name, group_code=group)
                refuse = rest[5]   # trường Refuse (%) của FOOD_DES
                foods[code]["edible_portion_ratio"] = (100 - float(refuse)) / 100 if refuse else None
        for code, nutrient, value, *_ in rows("NUT_DATA"):
            if code in foods and nutrient in SR_TAGS:
                foods[code]["values"][SR_TAGS[nutrient]] = float(value)
        for code, _, number, description, weight, *_ in rows("WEIGHT"):
            if code not in foods:
                continue
            portions = foods[code]["portions"]
            factor = float(weight) / float(number)
            if description in ("tbsp", "tablespoon", "tbsp chopped", "tbsp, chopped"):
                portions["M"] = factor
            elif description == "tsp":
                portions["m"] = factor
            elif description == "fruit":
                portions.update({"quả": factor, "trái": factor})
            elif code == "11215" and description == "clove":
                portions["tép"] = factor
            elif code == "01095" and description == "cup":
                portions["M"] = factor / 16
    for food in foods.values():
        if not food.get("name") or "ENERC" not in food["values"]:
            raise ValueError(food)
        p = food["portions"]
        if "M" in p:
            p.setdefault("m", p["M"] / 3)
        elif "m" in p:
            p["M"] = 3 * p["m"]
    return aliases, foods


def amount_grams(amounts, approved, portions):
    """Đổi cả dòng. Thiếu một hệ số thì bỏ dòng để tránh lấy một phần lượng."""
    if not amounts:
        return None, "missing_amount"
    total, methods = 0, set()
    for a in amounts:
        unit = a.get("unit")
        if a.get("value_max") is not None or not a.get("value") or a["value"] <= 0:
            return None, "uncertain_amount"
        if unit in MASS:
            factor, method = MASS[unit], "mass"
        elif unit in ("ml", "l"):
            factor, method = (1 if unit == "ml" else 1000), "ml_1_to_1"
        elif unit in portions:
            factor, method = portions[unit], "sr28_portion"
        elif unit in approved:
            factor, method = approved[unit], "approved_portion"
        else:
            return None, "unknown_unit"
        total += a["value"] * factor
        methods.add(method)
    return total, "+".join(sorted(methods))


def nutrient_profile(local, usda):
    values, zeroed, supplemented = {}, [], []
    for tag in TAGS:
        value = local.get(tag)
        if value is None and usda is not None:
            value = usda.get(tag)
            if value is None:
                zeroed.append(tag)
                value = 0
            else:
                supplemented.append(tag)
        values[tag] = value
    return values, zeroed, supplemented


def estimate(recipe, aliases, local, local_names, sr_names, sr, conversions, vdd_aliases=None, dish_index=None):
    lines, totals, missing = [], dict.fromkeys(TAGS, 0.0), set()
    for c in components(recipe):
        name = c["key"]
        a = aliases.get(name, {})
        role = resolve_role(a, recipe) if a else "unknown"
        if role == "discard":
            continue
        row = {"name": c["name"], "raw": c["raw"], "pos": c["pos"], "role": role}
        lines.append(row)
        code = a.get("code") if a.get("match") == "exact" else None
        if not code and len(local_names.get(name, [])) == 1:
            code = local_names[name][0]
        if not code:
            code = (vdd_aliases or {}).get(name)
            if code and role == "unknown":
                role = row["role"] = "required"   # tên người duyệt ghép mã Viện DD là nguyên liệu chính
        ndb = sr_names.get(name) or sr_names.get(PREP.sub("", name))
        food = sr.get(ndb, {})
        row.update(sot02=code, local_source=local.get(code, {}).get("source", "vietnam_fct_2007") if code else None,
                   ndb_no=ndb, usda_name=food.get("name"), has_amount=bool(c["amounts"]))
        convs = {a.get("unit"): unit_conversion(conversions, code, a.get("unit"), name) for a in c["amounts"]} if code else {}
        approved = {unit: conv["g_per_unit"] for unit, conv in convs.items() if conv}
        g, method = amount_grams(c["amounts"], approved, food.get("portions", {}))
        if g is not None and method == "mass" and a.get("mass_factor"):
            # Alias người duyệt: gram ghi ở trạng thái khác của mã (vd cơm tẻ chín -> gạo tẻ sống, hệ số từ bảng Viện DD).
            g, method = g * a["mass_factor"], "mass_factor"
            row["mass_factor"] = a["mass_factor"]
        if g is not None and method == "mass" and a and not a.get("edible_as_listed") and recipe.get("source") != "vdd_dish":
            # Gram ghi khi mua nhân tỷ lệ ăn được của nguồn dinh dưỡng chính (người duyệt 19/12/2026); thiếu tỷ lệ thì giữ giả định.
            # Món Viện DD ghi sẵn gram phần ăn được (năng lượng tính lại khớp ảnh), không nhân lần nữa.
            ratio = local.get(code, {}).get("edible_portion_ratio") if code else food.get("edible_portion_ratio")
            if ratio is not None:
                g, method = g * ratio, "mass_edible_ratio"
                row["edible_portion_ratio"] = ratio
        if a.get("multi"):
            row["skip"] = "shared_ingredients"
        elif g is None:
            row["skip"] = method
            if method == "missing_amount":
                row["missing_amount_category"] = missing_amount_category(c)
            elif method == "unknown_unit":   # cho review_queue.py gom cặp (mã, đơn vị) thiếu hệ số
                row["units"] = [a.get("unit") for a in c["amounts"]]
        elif g is not None and key(c["name"]) in (dish_index or {}) \
                and dish_index[key(c["name"])]["url"] != recipe["url"]:
            # Món ghép (người duyệt 20/12): dòng là một món đã tính đủ (vd "Cá thu kho 67g" trong cơm phần); ưu tiên trước alias
            # -> nguyên liệu của món con nhân theo gram dòng / tổng gram món con.
            comp = dish_index[key(c["name"])]
            scale = g / comp["counted_grams"]
            parts = defaultdict(float)
            for x in comp["ingredients"]:
                if "grams" in x:
                    parts[x.get("component_code") or x["sot02"] or f"usda_{x['ndb_no']}"] += x["grams"] * scale
            if role == "unknown":
                role = row["role"] = "required"
            row.update(grams=g, method="component_dish", component_dish=comp["url"], components=dict(parts),
                       zero_filled=[], usda_nutrients=[], conversion_sources=[])
            for tag, value in comp["per_100g_counted"].items():
                if value is None:
                    missing.add(tag)
                else:
                    totals[tag] += value * g / 100
        elif not code and not ndb:
            row["skip"] = "unresolved_food"
        else:
            values, zeros, supplied = nutrient_profile(local.get(code, {}).get("values", {}), food.get("values"))
            row.update(grams=g, method=method, zero_filled=zeros, usda_nutrients=supplied,
                       conversion_sources=sorted({conv["source_id"] for conv in convs.values() if conv})
                       if "approved_portion" in method else [])
            for tag, value in values.items():
                if value is None:
                    missing.add(tag)
                else:
                    totals[tag] += value * g / 100
    used = [r for r in lines if "grams" in r]
    mass = sum(r["grams"] for r in used)
    zero_scenario = {t: round(v, 8) if mass else None for t, v in totals.items()}
    totals = {t: None if t in missing else v for t, v in zero_scenario.items()}
    return {"name": recipe.get("name"), "url": recipe["url"], "canonical": recipe.get("canonical") or recipe["url"],
            "problems": recipe.get("problems", []), "counted_grams": mass, "counted": len(used), "listed": len(lines),
            "all_listed": bool(used) and len(used) == len(lines),
            "all_quantified": bool(used) and all("grams" in r for r in lines if r["has_amount"]),
            "has_required": any(r["role"] == "required" for r in used),
            "main_complete": any(r["role"] == "required" for r in used) and
                             all(main_line_ok(r) for r in lines if r["role"] in ("required", "unknown")),
            "all_required": any(r["role"] == "required" for r in used) and
                            all("grams" in r for r in lines if r["role"] in ("required", "unknown")),
            "totals": totals, "unresolved_tags": sorted(missing), "totals_if_all_missing_zero": zero_scenario,
            "per_100g_counted": {t: round(v * 100 / mass, 8) if v is not None else None
                                                   for t, v in totals.items()}, "ingredients": lines}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--usda", type=Path, default=ROOT / "data/raw/sr28asc.zip", help=USDA_URL)
    args = ap.parse_args()
    sr_names, sr = load_usda(args.usda, CURATION / "usda_sr28_estimate.csv")
    index = read(BUILD / "sot02_index.json")
    alias_doc = read(CURATION / "ingredient_aliases.json")
    if alias_doc["_meta"]["source_sha256"] != index["meta"]["sha256"]:
        raise ValueError("Alias và SOT02 khác phiên bản")
    local = {**load_vdd(VDD_FOODS, set(index["foods"])), **index["foods"]}
    vdd_aliases = read_vdd_aliases(CURATION / "vdd_aliases.csv", local)
    local_names = defaultdict(list)
    for code, food in index["foods"].items():
        local_names[key(food["name_vi"])].append(code)
    conversions = read(CURATION / "conversions.json")["conversions"]
    cache = BUILD / "recipes.jsonl"
    recipes = [json.loads(line) for line in cache.read_text(encoding="utf-8").splitlines() if line]
    out = BUILD / "estimate"
    out.mkdir(parents=True, exist_ok=True)
    dishes = [estimate(r, alias_doc["aliases"], local, local_names, sr_names, sr, conversions, vdd_aliases) for r in recipes]
    # Lượt 2: dòng chưa ghép mã nhưng trùng tên một món đã tính đủ -> dùng thành phần của món đó (món ghép).
    dish_index = {}
    for d in dishes:
        if d["main_complete"] and d["counted_grams"] and not any("components" in x for x in d["ingredients"]):
            dish_index.setdefault(key(d["name"] or ""), d)
    dishes = [estimate(r, alias_doc["aliases"], local, local_names, sr_names, sr, conversions, vdd_aliases, dish_index)
              for r in recipes]
    with (out / "dishes.jsonl").open("w", encoding="utf-8") as f:
        for d in dishes:
            f.write(json.dumps(d, ensure_ascii=False) + "\n")
    with (out / "dishes.csv").open("w", encoding="utf-8-sig", newline="") as f:
        cols = ["name", "url", "counted_grams", "counted", "listed", "has_required", "main_complete", "all_required",
                "all_listed"]
        w = csv.DictWriter(f, cols + TAGS)
        w.writeheader()
        for d in dishes:
            w.writerow({**{k: d[k] for k in cols}, **d["totals"]})
    with (out / "per_gram.csv").open("w", encoding="utf-8-sig", newline="") as f:
        cols = ["name", "url", "counted_grams", "counted", "listed", "assumed_zero_tags"]
        w = csv.DictWriter(f, cols + TAGS)
        w.writeheader()
        for d in dishes:
            if not d["counted"]:
                continue
            zero_tags = set(d["unresolved_tags"])
            for line in d["ingredients"]:
                zero_tags.update(line.get("zero_filled", []))
            row = {k: d[k] for k in cols[:-1]}
            row["assumed_zero_tags"] = "|".join(sorted(zero_tags))
            row.update({t: round(v / d["counted_grams"], 10) for t, v in d["totals_if_all_missing_zero"].items()})
            w.writerow(row)
    counted = [d for d in dishes if d["counted"]]
    lines = [r for d in counted for r in d["ingredients"] if "grams" in r]
    without_usda = sum(bool(estimate(r, alias_doc["aliases"], index["foods"], local_names, {}, {}, conversions)["counted"])
                       for r in recipes)
    stats = {"recipes": len(recipes), "strict": read(BUILD / "dish_stats.json")["valid"], "any": len(counted),
             "relaxed_without_new_sr28_lookup": without_usda,
             "unique_canonical_counted": len({d["canonical"] for d in counted}),
             **{k: sum(d[k] for d in counted) for k in ("all_listed", "has_required", "main_complete", "all_required",
                                                       "all_quantified")},
             "all_16_on_counted_part": sum(None not in d["totals"].values() for d in counted),
             "usda_only_food_lines": sum(not r["sot02"] for r in lines),
             "vdd_food_lines": sum(r["local_source"] == "viendinhduong" for r in lines), "vdd_aliases": len(vdd_aliases),
             "usda_portion_lines": sum("sr28_portion" in r["method"] for r in lines),
             "ml_1_to_1_lines": sum("ml_1_to_1" in r["method"] for r in lines),
             "edible_ratio_lines": sum(r["method"] == "mass_edible_ratio" for r in lines),
             "zero_filled_lines": sum(bool(r["zero_filled"]) for r in lines),
             "food_lines_counted": len(lines), "food_lines_listed": sum(d["listed"] for d in dishes),
             "skip_reasons": Counter(r["skip"] for d in dishes for r in d["ingredients"] if "skip" in r),
             "sr28_foods_in_crosswalk": len(sr), "usda_sha256": SR28_SHA,
             "recipe_sha256": hashlib.sha256(cache.read_bytes()).hexdigest()}
    print(json.dumps(stats, ensure_ascii=False))
    (out / "stats.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
