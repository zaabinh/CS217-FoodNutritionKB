"""Bước 3 của pipeline: sinh Meal theo template/thời điểm/diet và ghép Menu (pipeline.md mục 7).

Ví dụ:
    python scripts/generate_meals_menus.py            # seed mặc định 217
    python scripts/generate_meals_menus.py --seed 1

Đầu vào: build/dishes.json (build_dishes.py), build/sot02_index.json, schema/catalogs.json (template).
Đầu ra:  build/meals_menus.json {meals, menus, stats}. Mã thoát 0 (kể cả khi thiếu quota: thiếu được ghi trong stats).

Cách làm:
- Món hợp với diet nào được suy diễn bằng chính engine (R03, R02, R05) trên KB tạm với một hồ sơ dò không dị ứng
  cho mỗi diet; món `requires_review` không được dùng.
- Mỗi bữa: chọn template còn chỗ ở cả bảng 7.3 (template × thời điểm) và 7.4 (diet × thời điểm); quay lui có giới hạn
  trên danh sách món đã xáo trộn theo seed; mỗi món một slot, servings = 1 suất/người (không đổi vi lượng để nhân bản).
  Bữa trùng (cùng thời điểm + cùng tập món) bị bỏ. Ưu tiên vegan -> lacto-ovo -> ordinary.
- Thực đơn: một bữa sáng, trưa, tối hợp diet; chọn bộ ít lặp món (R20), phủ nhiều nhóm thực phẩm, dùng bữa mới;
  bỏ thực đơn trùng; dừng khi đủ quota hoặc hết ứng viên.
"""
from __future__ import annotations

import argparse
import itertools
import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "build"
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine import ELIGIBLE, Engine  # noqa: E402
from kb_facts import GROUP_MAP, assemble, load_schema  # noqa: E402
from kb_loader import KnowledgeBase  # noqa: E402

TIMES = ("breakfast", "lunch", "dinner")
DIETS = ("diet_vegan", "diet_vegetarian", "diet_ordinary")   # thứ tự ưu tiên mục 7.2
TEMPLATE_QUOTA = {  # phương án B (người duyệt 20/12): 200 bữa thường + 40 bữa chay (MT01, MT04, MT02 sáng)
    "mt01": {"lunch": 55, "dinner": 55}, "mt02": {"breakfast": 7, "lunch": 7, "dinner": 8},
    "mt03": {"breakfast": 12, "lunch": 8, "dinner": 8}, "mt04": {"breakfast": 28, "lunch": 6},
    "mt05": {"breakfast": 8, "lunch": 3, "dinner": 3}, "mt06": {"lunch": 16, "dinner": 16},
}
DIET_QUOTA = {"diet_ordinary": {"breakfast": 45, "lunch": 80, "dinner": 75},   # 240 bữa: sáng 55, trưa 95, tối 90
              "diet_vegetarian": {"breakfast": 6, "lunch": 9, "dinner": 9},
              "diet_vegan": {"breakfast": 4, "lunch": 6, "dinner": 6}}
MENU_QUOTA = {"diet_ordinary": 50, "diet_vegetarian": 6, "diet_vegan": 4}      # 60 thực đơn
COVERAGE_GROUPS = ("group_starch", "group_protein", "group_vegetables", "group_fruits", "group_dairy", "group_fats_oils")
MAX_TRIES = 400        # số tổ hợp tối đa thử cho một bữa
MENU_SAMPLES = 3000    # số bộ ba thử cho một thực đơn
PROBE_PROFILE = {"age": 30, "sex": "male", "activity": "moderate", "height_cm": 170, "weight_kg": 65}


def dish_diets(foods, dishes):
    """{dish_id: set(diet)} theo engine: món eligible với hồ sơ dò (không dị ứng, không tránh) của diet đó."""
    probes = [{"id": f"probe_{d}", "name": d, "profile": PROBE_PROFILE, "weight_goal": "maintain_weight",
               "nutrition_goal": "none", "allergy_status": "complete", "avoid_status": "complete", "diet": d}
              for d in DIETS]
    eng = Engine(KnowledgeBase({**{k: load_schema(f"{k}.json") for k in ("concepts", "relations", "rules")},
                                "facts": assemble(foods, dishes, users=probes)}))
    out = defaultdict(set)
    for p in probes:
        res = eng.infer(p["id"])
        for d in dishes:
            if res.status(d["id"]) == ELIGIBLE:
                out[d["id"]].add(p["diet"])
    return out


def templates():
    cat = load_schema("catalogs.json")
    return {t["id"]: t for t in cat["meal_template"]}


def make_meal(template, time, pool, seen, rng):
    """Quay lui có giới hạn: trả [(dish_id, role)] chưa trùng hoặc None, kèm số tổ hợp đã thử."""
    req = [f"role_{r}" for r in template["required_roles"]]
    opt = [f"role_{r}" for r in template["optional_roles"]]
    choices = []
    for role in req:
        c = sorted(pool.get(role, []))
        if not c:
            return None, 0
        rng.shuffle(c)
        choices.append(c)
    for role in opt:
        c = [None] + sorted(pool.get(role, []))
        rng.shuffle(c)
        choices.append(c)
    tries = 0
    for combo in itertools.product(*choices):
        tries += 1
        if tries > MAX_TRIES:
            break
        picked = [(d, role) for d, role in zip(combo, req + opt) if d is not None]
        ids = [d for d, _ in picked]
        if len(ids) != len(set(ids)):
            continue   # một món chỉ chiếm một slot
        sig = (time, tuple(sorted(ids)))
        if sig in seen:
            continue
        seen.add(sig)
        return picked, tries
    return None, tries


def generate_meals(dishes, diets_of, rng):
    """Sinh bữa theo hai bảng quota. Trả (meals, stats)."""
    tpl = templates()
    roles_of = {d["id"]: [d["primary_role"]] + d.get("secondary_roles", []) for d in dishes}
    left_t = {t: dict(v) for t, v in TEMPLATE_QUOTA.items()}
    meals, seen, tries_total, exhausted = [], set(), 0, []
    for diet in DIETS:
        pool = defaultdict(list)
        for d in dishes:
            if diet in diets_of[d["id"]]:
                for r in roles_of[d["id"]]:
                    pool[f"role_{r}"].append(d["id"])
        for time in TIMES:
            need = DIET_QUOTA[diet][time]
            dead = set()
            while need > 0:
                options = sorted((t for t in left_t if left_t[t].get(time, 0) > 0 and t not in dead),
                                 key=lambda t: (-left_t[t][time], t))
                if not options:
                    break
                t = options[0]
                picked, tries = make_meal(tpl[t], time, pool, seen, rng)
                tries_total += tries
                if picked is None:
                    dead.add(t)
                    exhausted.append({"diet": diet, "time": time, "template": t})
                    continue
                n = sum(1 for m in meals if m["meal_type"] == time) + 1
                meals.append({"id": f"meal_{time}_{n:03d}", "name": f"Bữa {time} {n:03d} ({t.upper()})",
                              "meal_type": time, "template": t, "diet_group": diet,
                              "dishes": [{"id": d, "role": r, "servings": 1} for d, r in picked]})
                left_t[t][time] -= 1
                need -= 1
    by_tt = Counter((m["template"], m["meal_type"]) for m in meals)
    by_dt = Counter((m["diet_group"], m["meal_type"]) for m in meals)
    stats = {
        "meals": len(meals), "target": sum(v for t in TEMPLATE_QUOTA.values() for v in t.values()), "tries": tries_total, "exhausted_cells": exhausted,
        "template_time": {t: {time: {"actual": by_tt[(t, time)], "target": q} for time, q in v.items()}
                          for t, v in TEMPLATE_QUOTA.items()},
        "diet_time": {d: {time: {"actual": by_dt[(d, time)], "target": q} for time, q in v.items()}
                      for d, v in DIET_QUOTA.items()},
    }
    return meals, stats


def generate_menus(meals, dishes, foods, diets_of, rng):
    """Ghép thực đơn theo bảng 7.5. Trả (menus, stats)."""
    groups_of = {d["id"]: {GROUP_MAP[foods[c]["group"]] for c in d["ingredients"]} for d in dishes}
    meal_diets = {m["id"]: set.intersection(*[diets_of[x["id"]] for x in m["dishes"]]) for m in meals}
    menus, seen, used = [], set(), Counter()
    stats = {"target": MENU_QUOTA, "actual": {}, "samples": 0}
    for diet in DIETS:
        pools = [[m for m in meals if m["meal_type"] == t and diet in meal_diets[m["id"]]] for t in TIMES]
        made = 0
        while made < MENU_QUOTA[diet] and all(pools):
            best = None
            for _ in range(MENU_SAMPLES):
                trio = [rng.choice(p) for p in pools]
                key = tuple(m["id"] for m in trio)
                if key in seen:
                    continue
                stats["samples"] += 1
                dish_ids = [x["id"] for m in trio for x in m["dishes"]]
                repeats = len(dish_ids) - len(set(dish_ids))
                cover = len(set().union(*[groups_of[d] for d in dish_ids]) & set(COVERAGE_GROUPS))
                own = sum(m["diet_group"] == diet for m in trio)
                score = (repeats, -cover, -own, sum(used[k] for k in key), key)
                if best is None or score < best[0]:
                    best = (score, trio)
            if best is None:
                break   # hết bộ ba chưa dùng
            trio = best[1]
            key = tuple(m["id"] for m in trio)
            seen.add(key)
            used.update(key)
            made += 1
            menus.append({"id": f"menu_{diet.split('_', 1)[1]}_{made:02d}", "name": f"Thực đơn {diet} {made:02d}",
                          "diet_group": diet, "meals": list(key)})
        stats["actual"][diet] = made
    return menus, stats


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--seed", type=int, default=217)
    ap.add_argument("--work", type=Path, default=BUILD, help="thư mục chứa dishes.json; ghi meals_menus.json vào đây")
    args = ap.parse_args(argv)
    if not (args.work / "dishes.json").exists():
        print(f"thiếu {args.work / 'dishes.json'}: chạy build_dishes.py hoặc estimate_to_kb.py trước", file=sys.stderr)
        return 3
    doc = json.loads((args.work / "dishes.json").read_text(encoding="utf-8"))
    dishes = doc["dishes"]
    # dishes.json của KB V1 mang sẵn thực phẩm (SOT02 + CSDL Viện + USDA); bản P3 chặt dùng chỉ mục SOT02.
    foods = doc.get("foods") or json.loads((BUILD / "sot02_index.json").read_text(encoding="utf-8"))["foods"]
    rng = random.Random(args.seed)
    diets_of = dish_diets(foods, dishes)
    meals, meal_stats = generate_meals(dishes, diets_of, rng)
    menus, menu_stats = generate_menus(meals, dishes, foods, diets_of, rng)
    stats = {"seed": args.seed, "dishes": len(dishes),
             "dish_diets": {d: sum(d in v for v in diets_of.values()) for d in DIETS},
             "meals": meal_stats, "menus": menu_stats}
    (args.work / "meals_menus.json").write_text(json.dumps({"meals": meals, "menus": menus, "stats": stats},
                                                       ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"seed": args.seed, "dishes": len(dishes), "meals": len(meals), "menus": len(menus),
                      "menus_by_diet": menu_stats["actual"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
