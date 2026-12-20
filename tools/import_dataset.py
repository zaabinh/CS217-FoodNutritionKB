"""Nhập bộ món ăn data/dishes.json vào CSTT, sinh ra kb/facts_dataset.json.

  python tools/import_dataset.py pull      # lấy bộ món mới nhất từ nhánh knowledge-base
  python tools/import_dataset.py check     # kiểm tra dữ liệu, không ghi gì
  python tools/import_dataset.py build     # kiểm tra rồi ghi kb/facts_dataset.json
  python tools/import_dataset.py usda      # lấy lại số liệu USDA khi thêm mã sr28 mới

Khi có món mới: chạy pull rồi build. Công cụ dừng lại và nói rõ
thiếu gì nếu gặp nguyên liệu lạ, dòng gia vị chưa có quyết định, hoặc tên món nhắc tới
một dị nguyên mà nguyên liệu không có.

Bốn tệp vào: data/dishes.json (bộ món, không sửa tay), data/foods.json (bảng nguyên liệu),
data/decisions.json (quyết định của nhóm), data/usda_sr28.json (trích từ USDA SR28).
Cách dùng từng tệp: data/README.md.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from kb_loader import DATASET_FILE, KBLoadError, load_raw, merge_facts  # noqa: E402
from validate_kb import errors_only, validate  # noqa: E402

DATA_DIR = ROOT / "data"
KB_DIR = ROOT / "kb"
SR28_DIR = DATA_DIR / "raw" / "sr28"       # FOOD_DES.txt và NUT_DATA.txt, không đưa lên git
SR28_EXTRACT = "usda_sr28.json"

# chất trong CSTT -> (mã INFOODS trong dishes.json, mã chất của USDA SR28)
NUTRIENTS = {"energy": ("ENERC", "208"), "protein": ("PROTCNT", "203"), "lipid": ("FAT", "204"),
             "carbohydrate": ("CHOCDF", "205"), "fiber": (None, "291"), "calcium": ("CA", "301")}
EDITION = {"vietnam_fct_2007": "source_vn_fct_2007", "viendinhduong": "source_nin_online", "usda_sr28": "source_usda_sr28"}
SOURCES = [
    {"id": "source_monngonmoingay", "title": "Món Ngon Mỗi Ngày (Ajinomoto Việt Nam), trang công thức nấu ăn", "kind": "recipe_website",
     "url": "https://monngonmoingay.com/", "locator": "Tên món, số người ăn, định lượng nguyên liệu; địa chỉ từng món ở dish.recipe_url.",
     "retrieved_on": "2026-12-19"},
    {"id": "source_nin_dishes", "title": "Giá trị dinh dưỡng món ăn, Viện Dinh dưỡng", "kind": "professional_dataset",
     "url": "https://viendinhduong.vn/vi/cong-cu-va-tien-ich/gia-tri-dinh-duong-mon-an",
     "locator": "Tên món và số gam từng thành phần cho một suất, chép từ ảnh của trang; mã món nằm sau dấu # trong dish.recipe_url.",
     "retrieved_on": "2026-12-20"},
    {"id": "source_vn_fct_2007", "title": "Bảng thành phần thực phẩm Việt Nam 2007, Viện Dinh dưỡng, Bộ Y tế, NXB Y học",
     "kind": "professional_dataset", "locator": "Bản PDF 567 trang, 526 thực phẩm, số liệu trên 100 g phần ăn được; mã bản ghi là mã thực phẩm.",
     "retrieved_on": "2026-12-19"},
    {"id": "source_nin_online", "title": "Cơ sở dữ liệu thành phần thực phẩm trực tuyến, Viện Dinh dưỡng", "kind": "professional_dataset",
     "url": "https://viendinhduong.vn/vi/cong-cu-va-tien-ich/gia-tri-dinh-duong-thuc-pham", "locator": "Thực phẩm chưa có trong bảng 2007.",
     "retrieved_on": "2026-12-19"},
    {"id": "source_usda_sr28", "title": "USDA National Nutrient Database for Standard Reference, Release 28", "kind": "professional_dataset",
     "url": "https://www.ars.usda.gov/northeast-area/beltsville-md-bhnrc/beltsville-human-nutrition-research-center/methods-and-application-of-food-composition-laboratory/mafcl-site-pages/sr11-sr28/",
     "locator": "Mã bản ghi là NDB_No:Nutr_No. Dùng cho tổng chất xơ, thực phẩm không có trong bảng Việt Nam và số liệu còn thiếu.",
     "retrieved_on": "2026-12-20"},
    {"id": "source_label_aji_ngon", "title": "Nhãn sản phẩm hạt nêm Aji-ngon, Công ty Ajinomoto Việt Nam", "kind": "product_label",
     "locator": "Ảnh chụp nhãn: khuyến cáo người nhạy cảm với gluten, giáp xác, trứng, thủy sản, đậu nành, sữa, sulfit; khẩu phần 3 g.",
     "retrieved_on": "2026-12-20"},
    {"id": "source_label_bot_tam_kho", "title": "Nhãn sản phẩm bột tẩm khô chiên giòn Aji-Quick, Công ty Ajinomoto Việt Nam", "kind": "product_label",
     "locator": "Ảnh chụp nhãn: có chứa sulfite, gluten; dùng 14 g bột cho 200 g nguyên liệu.", "retrieved_on": "2026-12-20"},
    {"id": "source_label_bot_chien_gion", "title": "Nhãn sản phẩm bột chiên giòn Aji-Quick, Công ty Ajinomoto Việt Nam", "kind": "product_label",
     "locator": "Ảnh chụp phần thành phần: khuyến cáo người nhạy cảm với sữa, gluten, sulfit.", "retrieved_on": "2026-12-20"},
    {"id": "source_label_lau_thai", "title": "Nhãn sản phẩm gia vị nêm sẵn lẩu Thái Aji-Quick, Công ty Ajinomoto Việt Nam", "kind": "product_label",
     "locator": "Ảnh chụp nhãn: khuyến cáo người nhạy cảm với sulfit, giáp xác, sữa, thủy sản, đậu nành, đậu phộng.", "retrieved_on": "2026-12-20"},
]

# Từ trong tên gợi ý một dị nguyên. Dùng để bắt lỗi ghép dữ liệu, không dùng để kết luận.
HINTS = {
    "shellfish": r"\btôm\b|\bcua\b|\bghẹ\b|\bruốc\b|\btép\b", "fish": r"\bcá\b|nước mắm|\blươn\b",
    "wheat": r"bánh mì|\bmì (sợi|gói|trứng)\b|bột mì|hoành thánh|bột xù|chiên xù", "soy": r"đậu nành|đậu hũ|đậu phụ|nước tương|xì dầu|tàu hũ",
    "peanut": r"đậu phộng|\blạc\b", "tree_nut": r"hạt điều|hạnh nhân|óc chó|mắc ca|hạt dẻ", "sesame": r"\bmè\b|\bvừng\b",
    "milk": r"phô mai|\bsữa\b|bơ lạt|\bkem\b", "egg": r"\btrứng\b|mayonnaise",
}
NOT_HINT = re.compile(r"sữa đậu nành|sữa dừa|sữa hạt|diếp cá|giấp cá|cà chua|cà rốt|cà tím|hạt nêm[^,]*|\btrứng(?= cá\b)")

# Ngưỡng nhắc xem lại, tính trên một phần ăn. Chọn theo kinh nghiệm để bắt lỗi nhập, không phải chuẩn dinh dưỡng.
KCAL_RANGE, MAX_DISH_G, MAX_FAT_G, MAX_OIL_G = (10, 1000), 900, 40, 20
FULL_MEAL_KCAL = 100
PRINTED_RATIO = (0.7, 1.4)              # năng lượng tính được so với số in trên bảng của Viện Dinh dưỡng
BRANCH = "origin/knowledge-base"
PULL_EDITION = {"source_sot02": "vietnam_fct_2007", "source_vdd": "viendinhduong", "source_usda_sr28": "usda_sr28"}
FACT_PREFIX = "dataset"
CHANGE_KEYS = {"name", "role", "meals", "replace", "add", "set_g", "share", "note", "why"}


class Report:
    def __init__(self):
        self.errors: list[str] = []
        self.reviews: list[str] = []

    def error(self, where, message):
        self.errors.append(f"{where}: {message}")

    def review(self, where, message):
        self.reviews.append(f"{where}: {message}")


def hinted(text: str) -> set[str]:
    """Dị nguyên mà một cái tên gợi ra: 'Cơm chiên trứng' -> {'egg'}."""
    text = NOT_HINT.sub(" ", text.lower())
    return {allergen for allergen, pattern in HINTS.items() if re.search(pattern, text)}


# ----- đọc dữ liệu ------------------------------------------------------------------------
def read_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError as exc:
        raise KBLoadError(f"Thiếu tệp {path.name}") from exc
    except json.JSONDecodeError as exc:
        raise KBLoadError(f"{path.name}: JSON sai cú pháp ở dòng {exc.lineno}, cột {exc.colno} ({exc.msg}). "
                          "Thường do thiếu hoặc thừa dấu phẩy ngay trước vị trí này.") from exc


def load_data(data_dir: Path = DATA_DIR) -> dict:
    dataset, decisions = read_json(data_dir / "dishes.json"), read_json(data_dir / "decisions.json")
    return {"dishes": dataset["dishes"], "values": dataset["foods"], "foods": read_json(data_dir / "foods.json")["foods"],
            "sr28": read_json(data_dir / SR28_EXTRACT)["foods"], **{k: decisions[k] for k in ("drop", "roles", "changes", "unmeasured", "same_food", "wording")}}


# ----- món: áp các quyết định của nhóm ------------------------------------------------------
class DishBuilder:
    """Từ một món trong dishes.json và decisions.json tính ra món sẽ đưa vào CSTT."""

    def __init__(self, data: dict, report: Report):
        self.data, self.report = data, report
        self.rules = [(re.compile(r["match"], re.I), r) for r in data["unmeasured"]]
        self.wording = [(re.compile(old, re.I), new) for old, new in data["wording"].items()]

    def decide(self, name: str) -> dict | None:
        return next((rule for pattern, rule in self.rules if pattern.search(name.lower())), None)

    def unmeasured(self, dish: dict, grams: dict) -> dict[str, float]:
        """Nguyên liệu trang gốc không ghi lượng -> gam mỗi phần theo giả định của nhóm."""
        added, ignored = {}, []
        for line in dish["skipped_seasonings"]:
            rule = self.decide(line["name"])
            if rule is None:
                self.report.error(dish["name"], f"'{line['name']}' không có lượng và chưa có quyết định; thêm một dòng vào unmeasured")
            elif "use" in rule:
                added.update({food: g for food, g in rule["use"].items() if food not in grams})
            elif not rule.get("not_ingredient"):
                ignored.append(line["name"])
        declared = {a for code in [*grams, *added] for a in self.data["foods"].get(code, {}).get("allergens", [])}
        for name in ignored:
            if hidden := hinted(name) - declared:
                self.report.error(dish["name"], f"'{name}' đang bị bỏ qua nhưng có thể chứa {', '.join(sorted(hidden))}")
        return added

    def rename(self, name: str) -> str:
        """Thống nhất cách gọi trong tên món: 'Xôi lạc' -> 'Xôi đậu phộng'."""
        for pattern, new in self.wording:
            name = pattern.sub(new, name)
        return name[:1].upper() + name[1:]

    def describe(self, assumed: dict[str, float]) -> list[str]:
        """'Công thức không ghi lượng Dầu ăn, Nước mắm. Ở đây tính 5 g mỗi phần.'"""
        by_amount = defaultdict(list)
        for code, g in sorted(assumed.items(), key=lambda x: -x[1]):
            by_amount[g].append(self.data["foods"].get(code, {}).get("name", code))
        listed = ", ".join(f"{', '.join(names)} ({g:g} g mỗi phần)" for g, names in by_amount.items())
        return [f"Công thức không ghi lượng, hệ thống tự ước lượng: {listed}."] if listed else []

    def build(self, dish: dict) -> dict | None:
        """Trả về món với nguyên liệu tính theo cả công thức; None nếu thiếu vai trò."""
        change = self.data["changes"].get(dish["id"], {})
        share = change.get("share", 1)                   # trang gốc tính cả đĩa, ở đây chia cho nhiều người
        servings = dish["servings"] * share
        default = self.data["roles"].get(dish["primary_role"])
        if default is None and not {"role", "meals"} <= set(change):
            self.report.error(dish["name"], f"vai trò '{dish['primary_role']}' chưa có trong decisions.roles")
            return None
        grams = defaultdict(float)
        for code, g in dish["ingredients"].items():
            code = self.data["same_food"].get(code, code)
            grams[change.get("replace", {}).get(code, code)] += g
        for code, g in {**change.get("set_g", {}), **change.get("add", {})}.items():
            grams[code] = g * servings
        assumed = self.unmeasured(dish, grams)
        notes = [*filter(None, [change.get("note")]), *self.describe(assumed)]
        grams.update({code: g * servings for code, g in assumed.items()})
        merged = {**(default or {}), **change}
        return {"id": dish["id"], "name": change.get("name") or self.rename(dish["name"]), "servings": servings, "url": dish["url"],
                "role": merged["role"], "meals": merged["meals"], "note": " ".join(notes),
                "printed_kcal": dish["printed_kcal"] / share if dish.get("printed_kcal") else None,
                "source": "source_nin_dishes" if "viendinhduong.vn" in dish["url"] else "source_monngonmoingay",
                "grams": {c: round(g, 3) for c, g in grams.items()}, "assumed": sorted(assumed)}


def build_dishes(data: dict, report: Report) -> list[dict]:
    known = {d["id"] for d in data["dishes"]}
    for dish_id in [*data["drop"], *data["changes"]]:
        if dish_id not in known:
            report.review("decisions.json", f"{dish_id} không còn trong dishes.json, có thể xóa dòng này")
    for dish_id, change in data["changes"].items():
        if set(change) - CHANGE_KEYS:
            report.error("decisions.json", f"{dish_id} có mục lạ {sorted(set(change) - CHANGE_KEYS)}; chỉ nhận {sorted(CHANGE_KEYS)}")
    builder = DishBuilder(data, report)
    return [d for d in (builder.build(x) for x in data["dishes"] if x["id"] not in data["drop"]) if d]


# ----- thực phẩm và số liệu dinh dưỡng ------------------------------------------------------
def food_id(code: str) -> str:
    """4007 -> food_vn_4007, usda_15149 -> food_sr_15149; mã đã có tiền tố food_ là thực phẩm soạn tay trong facts.json."""
    if code.startswith("food_"):
        return code
    if code.startswith("usda_"):
        return f"food_sr_{code[5:]}"
    return f"food_vn_{code}" if code.isdigit() else f"food_{code}"


def nutrient_cell(code: str, nutrient: str, data: dict) -> tuple[float | None, str, str]:
    """(giá trị trên 100 g, nguồn, mã bản ghi). Không có số liệu thì giá trị là None, không thay bằng 0."""
    tag, usda_id = NUTRIENTS[nutrient]
    food, own = data["foods"][code], data["values"].get(code)
    ndb = food.get("sr28")
    from_usda = data["sr28"].get(ndb, {}).get(nutrient)
    label = food.get("label", {})
    if nutrient in label:
        return label[nutrient], label["source"], f"nhãn:{nutrient}"
    if own is None:
        return from_usda, "source_usda_sr28", f"{ndb}:{usda_id}"
    value = own["values"].get(tag) if tag else None
    if value is not None:
        source, record = own.get("nc_sources", {}).get(tag, (EDITION[own["source_edition"]], f"{code}:{tag}"))
        return value, source, record
    animal = food["origin"] in ("meat", "seafood", "egg", "dairy")
    if nutrient == "lipid" or (nutrient == "carbohydrate" and animal):
        rest = _from_energy(own["values"], nutrient) if own["source_edition"] != "usda_sr28" else None
        if rest is not None:
            return rest, EDITION[own["source_edition"]], f"{code}:suy từ năng lượng"
    if nutrient == "fiber" and animal and not food.get("mixed"):
        return 0.0, "source_design", "thực phẩm động vật không có chất xơ"
    return from_usda, "source_usda_sr28", f"{ndb}:{usda_id}"


def _from_energy(values: dict, nutrient: str) -> float | None:
    """Bảng Việt Nam để trống chất béo của rau và bột đường của thịt, nhưng vẫn tính năng lượng = 4 đạm + 9 béo + 4 (bột đường − xơ)."""
    fields = {"lipid": ("CHOCDF", 4, 9), "carbohydrate": ("FAT", 9, 4)}
    other, per_gram, divisor = fields[nutrient]
    if any(values.get(tag) is None for tag in ("ENERC", "PROTCNT", other)):
        return None
    amount = values[other] - ((values.get("FIBC") or 0) if other == "CHOCDF" else 0)
    return round(max(0.0, (values["ENERC"] - 4 * values["PROTCNT"] - per_gram * amount) / divisor), 2)


# ----- kiểm tra ---------------------------------------------------------------------------
def check_foods(codes, data: dict, allergens: set[str], report: Report) -> set[str]:
    """Trả về các mã dùng được; mã lạ được báo kèm dòng mẫu để điền."""
    good = set()
    for code in sorted(codes):
        food = data["foods"].get(code)
        if food is None:
            name = data["values"].get(code, {}).get("name_vi", "?").capitalize()
            guess = {"name": name, "group": "?", "origin": "?", "state": "raw", "allergens": sorted(hinted(name)), "diets": ["?"], "sr28": "?"}
            report.error("foods.json", f"thiếu mã {code} ({name}). Thêm dòng: \"{code}\": {json.dumps(guess, ensure_ascii=False)}")
            continue
        missing = hinted(food["name"]) - set(food["allergens"]) if food.get("allergens_complete", True) else set()
        if missing:
            report.error("foods.json", f"{code} {food['name']}: tên gợi ý {', '.join(sorted(missing))} nhưng chưa khai trong allergens")
        for allergen in set(food["allergens"]) - allergens:
            report.error("foods.json", f"{code} {food['name']}: dị nguyên '{allergen}' không có trong CSTT")
        if food.get("sr28") and food["sr28"] not in data["sr28"]:
            report.error("foods.json", f"{code} {food['name']}: mã sr28 {food['sr28']} chưa có trong {SR28_EXTRACT}; chạy lệnh usda")
        good.add(code)
    return good


def check_dish(dish: dict, per_serving: dict, allergens: set[str], complete: bool, report: Report) -> None:
    """``allergens``: dị nguyên của mọi nguyên liệu; ``complete``: mọi nguyên liệu đã rõ dị nguyên."""
    where = dish["name"]
    missing = hinted(where) - allergens
    if missing:
        report.error(where, f"tên món gợi ý {', '.join(sorted(missing))} nhưng nguyên liệu không có; dữ liệu có thể thiếu hoặc ghép nhầm")
    total = sum(dish["grams"].values()) / dish["servings"]
    if total > MAX_DISH_G:
        report.review(where, f"nặng {total:.0f} g mỗi phần")
    if dish["grams"].get("6002", 0) / dish["servings"] > MAX_OIL_G:
        report.review(where, "nhiều dầu, có thể đã tính cả dầu chiên ngập")
    energy, fat = per_serving["energy"], per_serving["lipid"]
    if energy is None:
        report.error(where, "không tính được năng lượng")
        return
    if not KCAL_RANGE[0] <= energy <= KCAL_RANGE[1]:
        report.review(where, f"{energy:.0f} kcal mỗi phần")
    if fat is not None and fat > MAX_FAT_G:
        report.review(where, f"{fat:.0f} g béo mỗi phần")
    printed = dish.get("printed_kcal")
    if printed and not PRINTED_RATIO[0] <= energy / printed <= PRINTED_RATIO[1]:
        report.error(where, f"tính ra {energy:.0f} kcal nhưng bảng của Viện Dinh dưỡng in {printed:.0f} kcal; kiểm tra lượng nguyên liệu")
    if dish["role"] == "main" and energy < FULL_MEAL_KCAL:
        report.review(where, f"xếp là món đủ bữa nhưng chỉ có {energy:.0f} kcal, có thể thiếu nguyên liệu")


def check_duplicates(dishes: list[dict], report: Report) -> None:
    seen = defaultdict(list)
    for d in dishes:
        seen[tuple(sorted((c, round(g / d["servings"])) for c, g in d["grams"].items()))].append(d["name"])
    for names in seen.values():
        if len(names) > 1:
            report.review(" và ".join(names), "trùng nguyên liệu và định lượng")
    for name, times in Counter(d["name"].lower() for d in dishes).items():
        if times > 1:
            report.error(name, f"có {times} món cùng tên; đổi tên hoặc bỏ bớt")


# ----- sinh Facts ---------------------------------------------------------------------------
class FactWriter:
    """Gom thực thể và cạnh; ID đánh số theo thứ tự nên cùng dữ liệu luôn cho cùng tệp."""

    def __init__(self):
        self.entities = {"food": [], "nutrient_content": [], "dish": []}
        self.edges: list[dict] = []

    def edge(self, relation, subject, target, sources, **attributes):
        self.edges.append({"id": f"{FACT_PREFIX}_{len(self.edges) + 1:05}", "relation": relation, "subject_id": subject,
                           "object_id": target, "attributes": attributes, "_meta": {"source_ids": sources}})

    def food(self, code: str, data: dict) -> dict[str, float | None]:
        """Ghi một thực phẩm, trả về số liệu trên 100 g."""
        food, fid = data["foods"][code], food_id(code)
        own = data["values"].get(code)
        label = food.get("label", {}).get("source")
        origin = label or (EDITION[own["source_edition"]] if own else "source_usda_sr28")
        meta = {"source_ids": [origin, "source_design"], "record": own["code"] if own and "code" in own else food.get("sr28", code)}
        if food.get("note"):
            meta["note"] = food["note"]
        self.entities["food"].append({
            "id": fid, "name": food["name"], "common_name": food.get("common_name", food["name"]), "food_state": food["state"],
            "origin": food["origin"], "allergen_status": "complete" if food.get("allergens_complete", True) else "unknown",
            "diet_status": "complete" if food.get("diets_complete", True) else "unknown",
            **({"made_from": food["made_from"]} if "made_from" in food else {}), "_meta": meta})
        self.edge("belongs_to_group", fid, food["group"], ["source_design"])
        for allergen in food["allergens"]:
            self.edge("contains_allergen", fid, f"allergen_{allergen}", [label or "source_fda", "source_design"])
        for diet in food["diets"]:
            self.edge("compatible_with_diet", fid, f"diet_{diet}", ["source_design"])
        values = {}
        for nutrient in NUTRIENTS:
            value, source, record = nutrient_cell(code, nutrient, data)
            values[nutrient], nc = value, f"nc_{fid.removeprefix('food_')}_{nutrient}"
            self.entities["nutrient_content"].append({
                "id": nc, "value": value, "basis_g": 100, "status": "unknown" if value is None else "known",
                "source_id": source, "source_record_id": None if value is None else record})
            self.edge("has_nutrient_content", fid, nc, [source])
            self.edge("measures_nutrient", nc, f"nutrient_{nutrient}", [source])
        return values

    def dish(self, dish: dict) -> None:
        item = {"id": dish["id"], "name": dish["name"], "servings": dish["servings"], "role": dish["role"], "recipe_status": "complete",
                "recipe_url": dish["url"]}
        if dish["note"]:
            item["note"] = dish["note"]
        self.entities["dish"].append({**item, "_meta": {"source_ids": [dish["source"], "source_design"]}})
        for code, grams in dish["grams"].items():
            source = "source_design" if code in dish["assumed"] else dish["source"]
            self.edge("uses_ingredient", dish["id"], food_id(code), [source], amount_g=grams, unit="g", quantity_basis="recipe_total")
        for meal in dish["meals"]:
            self.edge("suitable_for", dish["id"], f"slot_{meal}", ["source_design"])


def hand_written(raw: dict) -> dict[str, dict]:
    """Số liệu trên 100 g và dị nguyên của thực phẩm soạn tay trong facts.json, để món mới dùng lại được."""
    facts = raw["facts"]
    content = {x["id"]: x["value"] for x in facts["entities"]["nutrient_content"]}
    measured = {e["subject_id"]: e["object_id"].removeprefix("nutrient_") for e in facts["edges"] if e["relation"] == "measures_nutrient"}
    out = {f["id"]: {"values": {}, "allergens": set(), "complete": f["allergen_status"] == "complete"} for f in facts["entities"]["food"]}
    for e in facts["edges"]:
        if e["relation"] == "has_nutrient_content":
            out[e["subject_id"]]["values"][measured[e["object_id"]]] = content[e["object_id"]]
        elif e["relation"] == "contains_allergen":
            out[e["subject_id"]]["allergens"].add(e["object_id"].removeprefix("allergen_"))
    return out


def convert(data: dict, raw: dict, report: Report) -> dict:
    """Kiểm tra dữ liệu và sinh khối Facts. ``raw`` là CSTT soạn tay, chưa gồm dataset."""
    dishes, known, writer = build_dishes(data, report), hand_written(raw), FactWriter()
    allergens = {a["id"].removeprefix("allergen_") for a in raw["facts"]["entities"]["allergen"]}
    codes = {code for d in dishes for code in d["grams"]}
    for code in sorted(c for c in codes if c.startswith("food_") and c not in known):
        report.error("decisions.json", f"{code} không có trong kb/facts.json")
    good = check_foods([c for c in codes if not c.startswith("food_")], data, allergens, report)
    table = dict(known)
    for code in sorted(good):
        food = data["foods"][code]
        table[code] = {"values": writer.food(code, data), "allergens": set(food["allergens"]), "complete": food.get("allergens_complete", True)}
    for dish in dishes:
        if not set(dish["grams"]) <= set(table):
            continue                                     # đã báo lỗi thiếu nguyên liệu ở trên
        parts = [(table[c], g / dish["servings"]) for c, g in dish["grams"].items()]
        totals = {n: None if any(f["values"][n] is None for f, _ in parts) else sum(f["values"][n] * g / 100 for f, g in parts)
                  for n in NUTRIENTS}
        check_dish(dish, totals, set().union(*(f["allergens"] for f, _ in parts)), all(f["complete"] for f, _ in parts), report)
        writer.dish(dish)
    check_duplicates(dishes, report)
    facts = {"_note": "Tệp do tools/import_dataset.py sinh ra từ data/*.json. Không sửa tay.",
             "entities": writer.entities, "edges": writer.edges, "negative_edges": [], "sources": SOURCES}
    if not report.errors:
        for issue in errors_only(validate({**raw, "facts": merge_facts(raw["facts"], facts)})):
            report.error("CSTT sau khi gộp", str(issue))
    return facts


def dump(facts: dict) -> str:
    """JSON mỗi thực thể, mỗi cạnh một dòng để dễ xem khác biệt trên Git."""
    def lines(items, pad):
        return ",\n".join(pad + json.dumps(x, ensure_ascii=False) for x in items)

    entities = ",\n".join(f'    "{k}": [\n{lines(v, " " * 6)}\n    ]' for k, v in facts["entities"].items())
    return (f'{{\n  "_note": {json.dumps(facts["_note"], ensure_ascii=False)},\n  "entities": {{\n{entities}\n  }},\n'
            f'  "edges": [\n{lines(facts["edges"], " " * 4)}\n  ],\n  "negative_edges": [],\n'
            f'  "sources": [\n{lines(facts["sources"], " " * 4)}\n  ]\n}}\n')


# ----- lấy bộ món từ nhánh knowledge-base ----------------------------------------------------
def from_branch(path: str, ref: str) -> str:
    done = subprocess.run(["git", "show", f"{ref}:{path}"], cwd=ROOT, capture_output=True)
    if done.returncode:
        raise KBLoadError(f"Không đọc được {path} ở {ref}. Chạy git fetch origin rồi thử lại.")
    return done.stdout.decode("utf-8-sig")


def simplify(facts: dict, printed: dict[str, float]) -> dict:
    """Rút từ facts.json của nhánh knowledge-base những gì việc nhập món cần: món, nguyên liệu, số liệu trên 100 g."""
    links = defaultdict(list)
    for e in facts["edges"]:
        links[e["relation"]].append(e)
    tags = {"nutrient_" + name: tag for name, (tag, _) in NUTRIENTS.items() if tag} | {"nutrient_crude_fibre": "FIBC"}
    measured = {e["subject_id"]: tags.get(e["object_id"]) for e in links["measures_nutrient"]}
    cells = {x["id"]: x for x in facts["entities"]["nutrient_content"]}
    foods = {x["id"].removeprefix("food_"): {"code": x["sot02_code"].removeprefix("usda_"), "name_vi": x["name"], "values": {}, "nc_sources": {}}
             for x in facts["entities"]["food"]}
    for e in links["has_nutrient_content"]:
        cell, tag = cells[e["object_id"]], measured[e["object_id"]]
        if tag:
            food = foods[e["subject_id"].removeprefix("food_")]
            food["values"][tag] = cell["value"]
            food["nc_sources"][tag] = (PULL_EDITION[cell["source_id"]], cell.get("source_record_id"))
    for food in foods.values():                       # chỉ giữ nguồn riêng của ô nào khác nguồn chung của thực phẩm
        food["source_edition"] = food["nc_sources"]["PROTCNT"][0]
        food["nc_sources"] = {t: [EDITION[edition], record] for t, (edition, record) in food["nc_sources"].items()
                              if edition != food["source_edition"] and record}
        if not food["nc_sources"]:
            del food["nc_sources"]
    role = {e["subject_id"]: e["object_id"].removeprefix("role_") for e in links["has_meal_role"] if e["attributes"]["is_primary"]}
    grams = defaultdict(dict)
    for e in links["uses_ingredient"]:
        grams[e["subject_id"]][e["object_id"].removeprefix("food_")] = e["attributes"]["amount_g"]
    dishes = []
    for d in facts["entities"]["dish"]:
        item = {"id": d["id"], "url": d["source_url"], "name": d["name"], "servings": d["servings"], "primary_role": role[d["id"]],
                "ingredients": grams[d["id"]], "skipped_seasonings": [{"name": x["name"], "reason": x["reason"], "allergen_ids": x["allergen_ids"],
                                                                       "allergen_status": x["allergen_status"]}
                                                                      for x in d["_meta"]["skipped_seasonings"]]}
        if (code := d["source_url"].partition("#")[2]) in printed:
            item["printed_kcal"] = printed[code]
        dishes.append(item)
    return {"dishes": dishes, "foods": foods}


def pull(ref: str = BRANCH) -> int:
    rows = csv.DictReader(io.StringIO(from_branch("curation/vdd_dishes.csv", ref)))
    printed = {r["code"]: float(r["image_kcal"]) for r in rows if r["image_kcal"].strip()}
    data = simplify(json.loads(from_branch("kb/facts.json", ref)), printed)

    def lines(items):
        return ",\n".join(f"    {x}" for x in items)

    dishes = lines(json.dumps(d, ensure_ascii=False) for d in data["dishes"])
    foods = lines(f'"{code}": {json.dumps(f, ensure_ascii=False)}' for code, f in sorted(data["foods"].items()))
    (DATA_DIR / "dishes.json").write_text(f'{{\n  "dishes": [\n{dishes}\n  ],\n  "foods": {{\n{foods}\n  }}\n}}\n', encoding="utf-8", newline="\n")
    print(f"Đã ghi {len(data['dishes'])} món và {len(data['foods'])} nguyên liệu vào data/dishes.json. Bước tiếp theo: chạy build.")
    return 0


# ----- USDA SR28 ----------------------------------------------------------------------------
def extract_sr28(wanted: set[str], folder: Path = SR28_DIR) -> dict:
    """Đọc FOOD_DES.txt và NUT_DATA.txt (các cột ngăn bằng ^, chữ đặt trong ~)."""
    def rows(name):
        path = folder / name
        if not path.exists():
            raise KBLoadError(f"Thiếu {name}. Tải sr28asc.zip của USDA SR28 rồi giải nén vào data/raw/sr28/")
        with path.open(encoding="latin-1") as fh:
            for line in fh:
                yield [cell.strip("~") for cell in line.rstrip("\r\n").split("^")]

    by_id = {usda: name for name, (_, usda) in NUTRIENTS.items()}
    foods = {r[0]: {"description": r[2], **dict.fromkeys(NUTRIENTS)} for r in rows("FOOD_DES.txt") if r[0] in wanted}
    for r in rows("NUT_DATA.txt"):
        if r[0] in foods and r[1] in by_id:
            foods[r[0]][by_id[r[1]]] = float(r[2])
    return foods


def update_usda() -> int:
    wanted = {f["sr28"] for f in read_json(DATA_DIR / "foods.json")["foods"].values() if f.get("sr28")}
    foods = extract_sr28(wanted)
    for code in sorted(wanted - set(foods)):
        print(f"Không có mã {code} trong USDA SR28")
    body = ",\n".join(f'    "{k}": {json.dumps(foods[k], ensure_ascii=False)}' for k in sorted(foods))
    note = "Trích từ USDA SR28 bằng lệnh usda của tools/import_dataset.py, trên 100 g. null là SR28 không có số liệu."
    (DATA_DIR / SR28_EXTRACT).write_text(f'{{\n  "_note": {json.dumps(note, ensure_ascii=False)},\n  "foods": {{\n{body}\n  }}\n}}\n',
                                         encoding="utf-8", newline="\n")
    print(f"Đã ghi {len(foods)} thực phẩm vào data/{SR28_EXTRACT}")
    return 0 if wanted == set(foods) else 1


# ----- dòng lệnh ------------------------------------------------------------------------------
def print_summary(facts: dict, data: dict) -> None:
    dishes = facts["entities"]["dish"]
    roles = Counter(d["role"] for d in dishes)
    unknown = sum(x["value"] is None for x in facts["entities"]["nutrient_content"])
    print(f"{len(dishes)} món ({', '.join(f'{k} {v}' for k, v in sorted(roles.items()))}), bỏ {len(data['drop'])} món")
    print(f"{len(facts['entities']['food'])} nguyên liệu, {len(facts['entities']['nutrient_content'])} số liệu ({unknown} chưa biết), "
          f"{len(facts['edges'])} cạnh")


def run(command: str) -> int:
    if command in ("usda", "pull"):
        return update_usda() if command == "usda" else pull()
    data, report = load_data(), Report()
    facts = convert(data, load_raw(KB_DIR, with_dataset=False), report)
    for text in report.reviews:
        print(f"[XEM LẠI] {text}")
    for text in report.errors:
        print(f"[LỖI]     {text}")
    print_summary(facts, data)
    if report.errors:
        print(f"{len(report.errors)} lỗi, chưa ghi gì.")
        return 1
    if command == "build":
        (KB_DIR / DATASET_FILE).write_text(dump(facts), encoding="utf-8", newline="\n")
        print(f"Đã ghi kb/{DATASET_FILE}")
    return 0


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Nhập data/dishes.json vào CSTT.")
    parser.add_argument("command", choices=("pull", "check", "build", "usda"))
    try:
        return run(parser.parse_args(argv).command)
    except KBLoadError as exc:
        print(f"Lỗi: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
