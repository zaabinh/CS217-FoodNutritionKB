"""Thử chính sách tính dinh dưỡng theo gram trên cache SOT01. Kết quả ở build/estimate/."""
import argparse
import csv
import hashlib
import io
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from zipfile import ZipFile

from build_dishes import BUILD, CURATION, MASS, ROOT, components, key, resolve_role
from sot02 import NUTRIENTS

USDA_URL = "https://www.ars.usda.gov/ARSUserFiles/80400535/DATA/SR/sr28/dnload/sr28asc.zip"
SR28_SHA = "8308fd1d224ef1e5331093748007180da01a7ac713cbac6a1f5bc2a03e1ee70a"
FDC_ARCHIVE = ROOT / "data/raw/usda_sr_legacy/sr_legacy.zip"
FDC_SHA = "b80817294b8850530aaedf2e515c02593b1824f763a0ff356e5c2081643e6fd0"
TAGS = [n[1] for n in NUTRIENTS]
# SR28 has total dietary fibre (291), not crude fibre (FIBC).
SR_TAGS = dict(zip("208 203 204 205 301 303 309 320 404 405 406 415 435 418 401".split(),
                   [t for t in TAGS if t != "FIBC"], strict=True))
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

        for code, _, name, *_ in rows("FOOD_DES"):
            if code in foods:
                foods[code]["name"] = name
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


def load_household(path, codes):
    """Nối mã NDB với đúng fdc_id trong cùng bản SR Legacy 2018-04."""
    if hashlib.sha256(path.read_bytes()).hexdigest() != FDC_SHA:
        raise ValueError("Cần USDA FoodData Central SR Legacy CSV 2018-04")
    portions = defaultdict(list)
    with ZipFile(path) as archive:
        def rows(table):
            member = next(n for n in archive.namelist() if n.endswith("/" + table + ".csv"))
            with archive.open(member) as f:
                yield from csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig"))

        ids = {r["fdc_id"]: r["NDB_number"].zfill(5) for r in rows("sr_legacy_food")}
        for r in rows("food_portion"):
            code = ids.get(r["fdc_id"])
            if code in codes:
                portions[code].append(r)
    return portions


def household_measures(rows, code, name, size):
    """Chọn dòng USDA đúng dạng nguyên liệu. Với củ thiếu cỡ, dùng cỡ vừa."""
    units = {"tablespoon": "M", "tbsp": "M", "teaspoon": "m", "tsp": "m", "cup": "cup"}
    if code == "11215":
        units.update(clove="tép", cloves="tép")
    if "băm" in name or "cắt nhỏ" in name:
        units.update({"cup chopped": "cup", "tbsp chopped": "M"})
    if "cắt lát" in name or "thái lát" in name:
        units["cup sliced"] = "cup"
    target_size = {"nhỏ": "small", "to": "large", "lớn": "large"}.get(size, "medium")
    choices = defaultdict(list)
    for r in rows:
        desc = r["modifier"].lower().replace(",", "")
        unit = units.get(desc)
        if code in {"11282", "11124", "11430", "11507", "11518"} and desc.split(" (")[0] == target_size:
            unit = "củ"
        if unit and float(r["amount"]) > 0 and float(r["gram_weight"]) > 0:
            proof = {"fdc_id": r["fdc_id"], "portion_id": r["id"], "modifier": r["modifier"],
                     "amount": float(r["amount"]), "gram_weight": float(r["gram_weight"])}
            choices[unit].append((proof["gram_weight"] / proof["amount"], proof))
    return {unit: options[0] for unit, options in choices.items() if len({g for g, _ in options}) == 1}


def amount_grams(amounts, approved, portions, household=None):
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
        elif household and unit in household:
            factor, method = household[unit][0], "fdc_food_portion"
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


def estimate(recipe, aliases, local, local_names, sr_names, sr, conversions):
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
        ndb = sr_names.get(name) or sr_names.get(PREP.sub("", name))
        food = sr.get(ndb, {})
        row.update(sot02=code, ndb_no=ndb, usda_name=food.get("name"), has_amount=bool(c["amounts"]))
        household = household_measures(food.get("household", []), ndb, name, c.get("size")) if c["amounts"] else {}
        g, method = amount_grams(c["amounts"], conversions.get(code, {}), food.get("portions", {}), household)
        if a.get("multi"):
            row["skip"] = "shared_ingredients"
        elif g is None:
            row["skip"] = method
        elif not code and not ndb:
            row["skip"] = "unresolved_food"
        else:
            values, zeros, supplied = nutrient_profile(local.get(code, {}).get("values", {}), food.get("values"))
            row.update(grams=g, method=method, zero_filled=zeros, usda_nutrients=supplied)
            if "fdc_food_portion" in method:
                row["food_portions"] = {v["unit"]: household[v["unit"]][1] for v in c["amounts"] if v["unit"] in household}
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
    ap.add_argument("--food-portions", type=Path, default=FDC_ARCHIVE, help="USDA SR Legacy CSV 2018-04 (zip)")
    args = ap.parse_args()
    sr_names, sr = load_usda(args.usda, CURATION / "usda_sr28_estimate.csv")
    for code, rows in load_household(args.food_portions, sr).items():
        sr[code]["household"] = rows
    index = read(BUILD / "sot02_index.json")
    alias_doc = read(CURATION / "ingredient_aliases.json")
    if alias_doc["_meta"]["source_sha256"] != index["meta"]["sha256"]:
        raise ValueError("Alias và SOT02 khác phiên bản")
    local_names, conversions = defaultdict(list), defaultdict(dict)
    for code, food in index["foods"].items():
        local_names[key(food["name_vi"])].append(code)
    for pair, conv in read(CURATION / "conversions.json")["conversions"].items():
        code, unit = pair.split("|")
        conversions[code][unit] = conv["g_per_unit"]
    cache = BUILD / "recipes.jsonl"
    recipes = [json.loads(line) for line in cache.read_text(encoding="utf-8").splitlines() if line]
    out = BUILD / "estimate"
    out.mkdir(parents=True, exist_ok=True)
    dishes = [estimate(r, alias_doc["aliases"], index["foods"], local_names, sr_names, sr, conversions) for r in recipes]
    with (out / "dishes.jsonl").open("w", encoding="utf-8") as f:
        for d in dishes:
            f.write(json.dumps(d, ensure_ascii=False) + "\n")
    with (out / "dishes.csv").open("w", encoding="utf-8-sig", newline="") as f:
        cols = ["name", "url", "counted_grams", "counted", "listed", "has_required", "all_required", "all_listed"]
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
             **{k: sum(d[k] for d in counted) for k in ("all_listed", "has_required", "all_required", "all_quantified")},
             "all_16_on_counted_part": sum(None not in d["totals"].values() for d in counted),
             "usda_only_food_lines": sum(not r["sot02"] for r in lines),
             "usda_portion_lines": sum("sr28_portion" in r["method"] for r in lines),
             "fdc_food_portion_lines": sum("fdc_food_portion" in r["method"] for r in lines),
             "food_portion_source_sha256": FDC_SHA,
             "ml_1_to_1_lines": sum("ml_1_to_1" in r["method"] for r in lines),
             "zero_filled_lines": sum(bool(r["zero_filled"]) for r in lines),
             "food_lines_counted": len(lines), "food_lines_listed": sum(d["listed"] for d in dishes),
             "skip_reasons": Counter(r["skip"] for d in dishes for r in d["ingredients"] if "skip" in r),
             "sr28_foods_in_crosswalk": len(sr), "usda_sha256": SR28_SHA,
             "recipe_sha256": hashlib.sha256(cache.read_bytes()).hexdigest()}
    print(json.dumps(stats, indent=2))
    (out / "stats.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
