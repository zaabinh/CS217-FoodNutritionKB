"""Bước 4 của pipeline: 30 hồ sơ người dùng mới do model con sinh, agent chính kiểm tra bằng code (pipeline.md mục 8).

Ba lệnh, chạy theo thứ tự:
    python scripts/generate_users.py prompts     # ghi ma trận + 3 yêu cầu (10 dòng/lượt) vào build/users/request_<k>.json
    (model con đọc request_<k>.json, trả JSON thuần vào curation/users_raw/batch_<k>.json)
    python scripts/generate_users.py validate    # kiểm tra 3 lượt; đạt -> curation/users_approved.json
    python scripts/generate_users.py status      # in user_generation_pending nếu chưa có bản duyệt

Ma trận user_001..user_027 = 3 diet × 3 weight_goal × 3 nutrition_goal (none, prefer_protein, prefer_calcium);
user_028..030 là ba ca biên (mục 8). Model không được đổi ID, diet, hai mục tiêu; không tự đặt kcal, không
tham chiếu ID ngoài danh sách cấp. Unit test không gọi model: test dùng bản đã duyệt hoặc dữ liệu tự viết.
Mã thoát: 0 đạt; 1 có lỗi (danh sách dòng cần sinh lại in ra); 2 user_generation_pending.
"""
from __future__ import annotations

import hashlib
import itertools
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "build"
CURATION = ROOT / "curation"
sys.path.insert(0, str(Path(__file__).resolve().parent))
from kb_facts import food_attributes, load_schema  # noqa: E402

DIETS = ("diet_ordinary", "diet_vegetarian", "diet_vegan")
WEIGHT_GOALS = ("maintain_weight", "lose_weight", "gain_weight")
NUTRITION_GOALS = ("none", "prefer_protein", "prefer_calcium")   # prefer_fiber không hỗ trợ (thiếu FIBTG)
SEXES = ("female", "male", "unspecified")
ACTIVITIES = ("low", "moderate", "high", "inactive", "low_active", "active", "very_active")
RELATIONS = ("follows_diet", "allergic_to", "avoids_food", "prefers_food", "prefers_dish")
PROMPT_VERSION = "pipeline.md#8 v1"
PROMPT = ("Tạo đúng 10 hồ sơ giả lập bằng tiếng Việt theo 10 dòng ma trận và schema được cấp. Giữ nguyên ID, diet, "
          "weight_goal và nutrition_goal. Đa dạng tuổi trưởng thành, giới, chiều cao, cân nặng, mức hoạt động và sở "
          "thích. Tạo tình huống hợp lý cho người ăn thường, chay có trứng sữa và thuần chay. Chỉ tham chiếu Food, Dish "
          "và Allergen trong danh sách được cấp. Với hồ sơ thông thường, ưu tiên sở thích phù hợp diet. Chỉ tạo mâu "
          "thuẫn có chủ đích khi ma trận yêu cầu. Mỗi hồ sơ có tên giả, thông tin cá nhân, khai báo dị ứng và cần tránh "
          "rõ ràng, cùng sở thích món và nguyên liệu khi có đủ ứng viên. Không đưa bối cảnh ăn vào hồ sơ. Không tự tính "
          "chỉ tiêu dinh dưỡng, đề xuất mức kcal điều trị, tạo công thức hay khẳng định tính an toàn. Trả JSON thuần "
          "gồm profiles và edges, không có văn bản ngoài JSON.")
SCHEMA_HINT = {
    "profiles": [{"id": "user_0xx", "name": "tên giả", "profile": {
        "age": "số nguyên 18-100", "sex": list(SEXES), "activity": list(ACTIVITIES),
        "height_cm": "số > 0 (có thể bỏ khi ma trận yêu cầu thiếu dữ kiện)", "weight_kg": "số > 0 (có thể bỏ)"},
        "weight_goal": "giữ nguyên", "nutrition_goal": "giữ nguyên", "allergy_status": ["complete", "unknown"],
        "avoid_status": ["complete", "unknown"]}],
    "edges": [{"relation": list(RELATIONS), "subject_id": "user_0xx", "object_id": "ID trong danh sách cấp",
               "preference": "like|dislike (chỉ với prefers_food/prefers_dish)"}],
    "activity_note": "low/moderate/high là thang bảng DGA; inactive/low_active/active/very_active là thang EER. "
                     "EER cần height_cm và weight_kg.",
}
EDGE_CASES = [
    ("user_028", "diet_ordinary", "maintain_weight", "none",
     "Biên 1: có một dị ứng trong danh sách Allergen và THÍCH (prefers_dish like) một món chứa đúng tác nhân đó."),
    ("user_029", "diet_ordinary", "lose_weight", "none",
     "Biên 2: muốn giảm cân nhưng KHÔNG khai chiều cao (bỏ height_cm) để không tính được BMI."),
    ("user_030", "diet_ordinary", "maintain_weight", "prefer_calcium",
     "Biên 3: mục tiêu canxi; không dị ứng; dùng để so ứng viên thiếu CA với người không đặt mục tiêu CA."),
]


def matrix():
    """30 dòng {id, diet, weight_goal, nutrition_goal, case}; thứ tự cố định."""
    rows = [{"id": f"user_{i + 1:03d}", "diet": d, "weight_goal": w, "nutrition_goal": n, "case": "matrix"}
            for i, (d, w, n) in enumerate(itertools.product(DIETS, WEIGHT_GOALS, NUTRITION_GOALS))]
    rows += [{"id": i, "diet": d, "weight_goal": w, "nutrition_goal": n, "case": c} for i, d, w, n, c in EDGE_CASES]
    return rows


def catalog():
    """Danh sách ID hợp lệ cấp cho model: Allergen, Food, Dish (kèm dị nguyên và diet để chọn sở thích hợp lý)."""
    foods = json.loads((BUILD / "sot02_index.json").read_text(encoding="utf-8"))["foods"]
    dishes = json.loads((BUILD / "dishes.json").read_text(encoding="utf-8"))["dishes"]
    allergens = [{"id": a["id"], "name": a["name"]} for a in load_schema("catalogs.json")["allergen"]]
    used = sorted({c for d in dishes for c in d["ingredients"]})
    food_list = []
    for c in used:
        _, al, _, diets, _ = food_attributes(c, foods[c])
        food_list.append({"id": f"food_{c}", "name": foods[c]["name_vi"], "allergens": al, "diets": diets})
    fa = {f["id"]: f for f in food_list}
    dish_list = []
    for d in dishes:
        al = sorted({a for c in d["ingredients"] for a in fa[f"food_{c}"]["allergens"]}
                    | {a for s in d["skipped_seasonings"] for a in s["allergen_ids"]})
        diets = set(DIETS)
        for c in d["ingredients"]:
            diets &= set(fa[f"food_{c}"]["diets"])
        for s in d["skipped_seasonings"]:
            diets &= set(s["diet_compatible"]) if s["diet_status"] == "complete" else {"diet_ordinary"}
        dish_list.append({"id": d["id"], "name": d["name"], "allergens": al, "diets": sorted(diets)})
    return {"allergens": allergens, "foods": food_list, "dishes": dish_list}


def write_prompts():
    (BUILD / "users").mkdir(parents=True, exist_ok=True)
    cat = catalog()
    rows = matrix()
    for k in range(3):
        req = {"prompt": PROMPT, "prompt_version": PROMPT_VERSION, "matrix": rows[k * 10:(k + 1) * 10],
               "schema": SCHEMA_HINT, "valid_ids": cat}
        (BUILD / "users" / f"request_{k}.json").write_text(json.dumps(req, ensure_ascii=False, indent=1), encoding="utf-8")
    print("đã ghi build/users/request_0..2.json")


def check_batch(batch, rows, cat):
    """Lỗi theo từng user_id (dict id -> [lỗi]); rỗng nghĩa là đạt."""
    errors = {r["id"]: [] for r in rows}
    want = {r["id"]: r for r in rows}
    profiles = {p.get("id"): p for p in batch.get("profiles", [])}
    allergens = {a["id"] for a in cat["allergens"]}
    foods = {f["id"]: f for f in cat["foods"]}
    dishes = {d["id"]: d for d in cat["dishes"]}
    for uid, row in want.items():
        p = profiles.get(uid)
        if p is None:
            errors[uid].append("thiếu hồ sơ")
            continue
        for f in ("weight_goal", "nutrition_goal"):   # diet kiểm ở cạnh follows_diet
            if p.get(f) != row[f]:
                errors[uid].append(f"{f} bị đổi: {p.get(f)!r}")
        prof = p.get("profile", {})
        if not isinstance(prof.get("age"), int) or not 18 <= prof["age"] <= 100:
            errors[uid].append(f"age {prof.get('age')!r}")
        if prof.get("sex") not in SEXES or prof.get("activity") not in ACTIVITIES:
            errors[uid].append("sex/activity ngoài enum")
        for f, hi in (("height_cm", 250), ("weight_kg", 300)):
            if f in prof and not (isinstance(prof[f], (int, float)) and 0 < prof[f] <= hi):
                errors[uid].append(f"{f} {prof[f]!r}")
        if not {"context", "meal_type", "people_count"}.isdisjoint(prof) or "context" in p:
            errors[uid].append("không được đưa bối cảnh ăn vào hồ sơ")
        if p.get("allergy_status") not in ("complete", "unknown") or p.get("avoid_status") not in ("complete", "unknown"):
            errors[uid].append("status")
        if not isinstance(p.get("name"), str) or not p["name"].strip():
            errors[uid].append("thiếu tên")
    seen_pairs = set()
    for e in batch.get("edges", []):
        uid, rel, obj = e.get("subject_id"), e.get("relation"), e.get("object_id")
        if uid not in want:
            errors.setdefault(uid, []).append("cạnh của user ngoài lượt")
            continue
        if rel not in RELATIONS:
            errors[uid].append(f"relation {rel!r}")
            continue
        if (uid, rel, obj) in seen_pairs:
            errors[uid].append(f"cạnh trùng {rel} {obj}")
        seen_pairs.add((uid, rel, obj))
        ok = {"follows_diet": obj == want[uid]["diet"], "allergic_to": obj in allergens,
              "avoids_food": obj in foods, "prefers_food": obj in foods, "prefers_dish": obj in dishes}[rel]
        if not ok:
            errors[uid].append(f"{rel} -> {obj!r} không hợp lệ")
        if rel in ("prefers_food", "prefers_dish") and e.get("preference") not in ("like", "dislike"):
            errors[uid].append(f"preference {e.get('preference')!r}")
    for uid, row in want.items():
        mine = [e for e in batch.get("edges", []) if e.get("subject_id") == uid]
        if sum(e["relation"] == "follows_diet" for e in mine) != 1:
            errors[uid].append("cần đúng một follows_diet")
        allergies = {e["object_id"] for e in mine if e["relation"] == "allergic_to"}
        likes = {e["object_id"] for e in mine if e["relation"] == "prefers_dish" and e.get("preference") == "like"}
        conflict = [d for d in likes if d in dishes and allergies & set(dishes[d]["allergens"])]
        if row["id"] == "user_028":
            # Chỉ đòi xung đột khi danh mục có món chứa dị nguyên; không có thì ghi "deferred", không bịa ID (mục 8).
            if not conflict and any(d["allergens"] for d in cat["dishes"]):
                errors[uid].append("biên 1 cần thích một món chứa tác nhân dị ứng của mình")
        elif conflict:
            errors[uid].append(f"mâu thuẫn ngoài ý muốn: thích {conflict} chứa dị nguyên")
        if row["id"] == "user_029" and "height_cm" in profiles.get(uid, {}).get("profile", {}):
            errors[uid].append("biên 2 phải thiếu height_cm")
        if row["case"] == "matrix" and row["diet"] != "diet_ordinary":
            bad = [d for d in likes if d in dishes and row["diet"] not in dishes[d]["diets"]]
            if bad:
                errors[uid].append(f"thích món không hợp diet: {bad}")
    return {k: v for k, v in errors.items() if v}


def to_users(batch, rows):
    """Chuyển JSON model sang dạng kb_facts.assemble()."""
    out = []
    by_id = {p["id"]: p for p in batch["profiles"]}
    for row in rows:
        p = by_id[row["id"]]
        mine = [e for e in batch["edges"] if e["subject_id"] == row["id"]]
        out.append({"id": row["id"], "name": p["name"], "profile": p["profile"], "weight_goal": row["weight_goal"],
                    "nutrition_goal": row["nutrition_goal"], "allergy_status": p["allergy_status"],
                    "avoid_status": p["avoid_status"], "diet": row["diet"], "case": row["case"],
                    "allergies": sorted(e["object_id"] for e in mine if e["relation"] == "allergic_to"),
                    "avoids": sorted(e["object_id"] for e in mine if e["relation"] == "avoids_food"),
                    "food_preferences": sorted((e["object_id"], e["preference"]) for e in mine
                                               if e["relation"] == "prefers_food"),
                    "dish_preferences": sorted((e["object_id"], e["preference"]) for e in mine
                                               if e["relation"] == "prefers_dish")})
    return out


def validate():
    rows, cat = matrix(), catalog()
    users, all_errors, hashes = [], {}, []
    for k in range(3):
        path = CURATION / "users_raw" / f"batch_{k}.json"
        if not path.exists():
            print(f"user_generation_pending: thiếu {path.relative_to(ROOT)}")
            return 2
        raw = path.read_bytes()
        hashes.append(hashlib.sha256(raw).hexdigest())
        batch = json.loads(raw.decode("utf-8"))
        part = rows[k * 10:(k + 1) * 10]
        errs = check_batch(batch, part, cat)
        all_errors.update(errs)
        if not errs:
            users += to_users(batch, part)
    profiles = [json.dumps(u["profile"], sort_keys=True) for u in users]
    if len(set(profiles)) != len(profiles):
        all_errors["_all"] = ["có hồ sơ trùng thông tin cá nhân"]
    if users and len({u["profile"]["sex"] for u in users}) < 2:
        all_errors.setdefault("_all", []).append("thiếu đa dạng giới")
    if all_errors:
        print(json.dumps(all_errors, ensure_ascii=False, indent=1))
        return 1
    deferred = []
    if not any(d["allergens"] for d in cat["dishes"]):
        deferred.append("user_028: danh mục chưa có Dish chứa dị nguyên -> chưa tạo được cạnh thích món xung đột")
    if not any(f["id"] in ("food_8059", "food_4034") for f in cat["foods"]):
        deferred.append("user_030: danh mục chưa có Food thiếu CA -> so sánh null kiểm trên fixture TC06/TC09")
    request = (BUILD / "users").glob("request_*.json")
    doc = {"_meta": {"model": "sub-agent claude-opus-5-5", "prompt_version": PROMPT_VERSION,
                     "prompt_sha256": hashlib.sha256(PROMPT.encode("utf-8")).hexdigest(),
                     "request_sha256": sorted(hashlib.sha256(p.read_bytes()).hexdigest() for p in request),
                     "response_sha256": hashes, "seed": None, "regenerations": "xem CHECKPOINT.md",
                     "deferred_edge_cases": deferred, "catalog_sizes": {k: len(v) for k, v in cat.items()}},
           "users": users}
    (CURATION / "users_approved.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"đạt: {len(users)} hồ sơ -> curation/users_approved.json")
    return 0


def main(argv=None):
    cmd = (argv or sys.argv[1:] or ["status"])[0]
    if cmd == "prompts":
        write_prompts()
        return 0
    if cmd == "validate":
        return validate()
    if (CURATION / "users_approved.json").exists():
        print("users_approved.json có sẵn")
        return 0
    print("user_generation_pending")
    return 2


if __name__ == "__main__":
    sys.exit(main())
