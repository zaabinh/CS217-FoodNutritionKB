"""Chạy các ca kiểm thử đặc tả trong tests/test_cases.md.

``input`` và ``expected`` được đọc trực tiếp từ các khối JSON trong test_cases.md; mỗi TC có
đúng một hàm chạy trong ``RUNNERS``. Mỗi ca bắt đầu từ bản sao fixture (tests/fixture_kb.py):
``mutation``, ``override_*`` chỉ đổi bản sao trong bộ nhớ, không sửa kb/ hay fixture.
"""
from __future__ import annotations

import copy
import json
import random
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

from engine import Engine, KBValidationError  # noqa: E402
from fixture_kb import fixture_raw  # noqa: E402
from kb_loader import KnowledgeBase  # noqa: E402
from nutrition_needs import derive_nutrition_needs  # noqa: E402
from validate_kb import errors_only, validate  # noqa: E402
import build_dishes  # noqa: E402
import generate_meals_menus  # noqa: E402
import generate_users  # noqa: E402
import kb_facts  # noqa: E402
from meal_templates import structure_problems  # noqa: E402
from crawl_sot01 import canonical_url  # noqa: E402
from recipe_parser import parse_recipe  # noqa: E402
from fixture_recipes import ALIASES, CONVERSIONS, make_recipe, sot02_foods  # noqa: E402

CASES_MD = ROOT / "tests" / "test_cases.md"
BLOCK = re.compile(r"```json\s*\n(.*?)\n```", re.S)


def parse_cases(path: Path = CASES_MD) -> list[dict]:
    text = path.read_text(encoding="utf-8")
    return [json.loads(m.group(1)) for m in BLOCK.finditer(text)]


def base_raw() -> dict:
    """Bản sao mới của fixture (không phải kb/)."""
    return fixture_raw()


def engine_for(raw: dict, **kw) -> Engine:
    return Engine(KnowledgeBase(raw), **kw)


def user(raw: dict, uid: str) -> dict:
    return next(u for u in raw["facts"]["entities"]["user_profile"] if u["id"] == uid)


def set_user_goal(raw: dict, user_id: str, goal: str, field: str = "nutrition_goal") -> None:
    """Đổi mục tiêu trên bản sao: nutrition_goal (mặc định) hoặc weight_goal; không trộn hai trường."""
    user(raw, user_id)[field] = goal


def find_edge(raw: dict, relation: str, subject_id: str, object_id: str | None = None) -> dict:
    for e in raw["facts"]["edges"]:
        if e["relation"] == relation and e["subject_id"] == subject_id and object_id in (None, e["object_id"]):
            return e
    raise KeyError((relation, subject_id, object_id))


def add_edge(raw, relation, s, o, attributes=None, eid=None):
    raw["facts"]["edges"].append({"id": eid or f"fact_t_{len(raw['facts']['edges'])}", "relation": relation,
                                  "subject_id": s, "object_id": o, "attributes": attributes or {},
                                  "_meta": {"source_ids": ["source_synthetic"]}})


def apply_mutation(raw: dict, mutation: dict) -> str:
    """Áp một thay đổi lên bản sao dữ liệu; trả về mô tả để ghi vào kết quả."""
    op = mutation.get("operation")
    if op is None and "target" in mutation:
        for item in raw["facts"]["entities"]["nutrient_content"]:
            if item["id"] == mutation["target"]:
                item.update(mutation["set"])
                return f"{mutation['target']} <- {mutation['set']}"
        raise KeyError(mutation["target"])
    if op == "replace_ingredient_object":
        edge = find_edge(raw, "uses_ingredient", mutation["dish_id"])
        old, edge["object_id"] = edge["object_id"], mutation["new_food_id"]
        return f"{edge['id']}: object_id {old} -> {mutation['new_food_id']}"
    if op == "set_amount_g":
        edge = find_edge(raw, "uses_ingredient", mutation["dish_id"], mutation["food_id"])
        edge["attributes"]["amount_g"] = mutation["value"]
        return f"{edge['id']}: amount_g -> {mutation['value']}"
    if op == "add_negative_edge":
        raw["facts"]["negative_edges"].append({
            "id": "negative_fact_test", "relation": mutation["relation"], "subject_id": mutation["subject_id"],
            "object_id": mutation["object_id"], "attributes": {}, "_meta": {"source_ids": ["source_synthetic"]}})
        return f"thêm Not({mutation['relation']}({mutation['subject_id']}, {mutation['object_id']}))"
    if op == "set_entity_field":
        item = next(x for x in raw["facts"]["entities"][mutation["concept"]] if x["id"] == mutation["id"])
        item[mutation["field"]] = mutation["value"]
        return f"{mutation['id']}.{mutation['field']} <- {mutation['value']!r}"
    raise ValueError(f"mutation không hỗ trợ: {mutation}")


def raw_for_subcase(sub: dict) -> dict:
    """Bản sao fixture với các thay đổi của một subcase (profile, mục tiêu, dị ứng thêm)."""
    raw = base_raw()
    uid = sub.get("user_id")
    if "override_goal" in sub:
        set_user_goal(raw, uid, sub["override_goal"])
    if "override_weight_goal" in sub:
        set_user_goal(raw, uid, sub["override_weight_goal"], "weight_goal")
    if uid:
        profile = user(raw, uid)["profile"]
        profile.update(sub.get("override_profile", {}))
        for field in sub.get("remove_profile", []):
            profile.pop(field, None)
    if "add_allergy" in sub:
        add_edge(raw, "allergic_to", uid, sub["add_allergy"])
    if "mutation" in sub:
        apply_mutation(raw, sub["mutation"])
    return raw


def r6(v):
    """round(v, 6) an toàn với None (null không đi qua hàm so số)."""
    return None if v is None else round(v, 6)


def close(a, b, tol) -> bool:
    return a is not None and b is not None and abs(a - b) <= tol


def check_equal(problems, name, actual, expected):
    if actual != expected:
        problems.append(f"{name}: thực tế {actual!r} ≠ kỳ vọng {expected!r}")


def check_close(problems, name, actual, expected, tol):
    """So số với dung sai; null chỉ bằng null."""
    if expected is None or actual is None:
        if actual is not expected:
            problems.append(f"{name}: thực tế {actual!r} ≠ kỳ vọng {expected!r}")
    elif abs(actual - expected) > tol:
        problems.append(f"{name}: {actual} ≠ {expected} ± {tol}")


RUNNERS = {}


def runner(case_id):
    def deco(fn):
        RUNNERS[case_id] = fn
        return fn
    return deco


@runner("TC01")
def tc01(case):
    kb = KnowledgeBase(base_raw())
    food = case["input"]["food_id"]
    actual = {"group_id": kb.group_of(food), "protein_per_100g": kb.nutrient_value(food, "nutrient_protein"),
              "unit": kb.nutrient_unit("nutrient_protein"), "sot02_code": kb.attr(food, "sot02_code"),
              "nutrient_records": len(kb.objects("has_nutrient_content", food))}
    problems = []
    for key, value in case["expected"].items():
        check_equal(problems, key, actual[key], value)
    return actual, problems


@runner("TC02")
def tc02(case):
    eng = engine_for(base_raw())
    inp, exp = case["input"], case["expected"]
    res = eng.infer(inp["user_id"])
    allergens = sorted({eng.kb.edge_by_id[p]["object_id"] for o in res.origins(inp["food_id"])
                        for p in o["premises"] if eng.kb.edge_by_id.get(p, {}).get("relation") == "contains_allergen"})
    actual = {"status": res.status(inp["food_id"]), "reasons": res.reasons(inp["food_id"]),
              "allergen_ids": allergens, "rules_fired": res.rules_fired(inp["food_id"])}
    problems = []
    check_equal(problems, "status", actual["status"], exp["status"])
    if exp["reason"] not in actual["reasons"]:
        problems.append(f"thiếu lý do {exp['reason']}")
    if exp["allergen_id"] not in allergens:
        problems.append(f"thiếu tác nhân {exp['allergen_id']}")
    return actual, problems


@runner("TC03")
def tc03(case):
    eng = engine_for(base_raw())
    inp, exp = case["input"], case["expected"]
    res = eng.infer(inp["user_id"])
    actual = {"dish_status": res.status(inp["dish_id"]), "menu_status": res.status(inp["menu_id"]),
              "path": res.path(inp["menu_id"]), "origin_rules": sorted({o["rule_id"] for o in res.origins(inp["menu_id"])}),
              "rules_fired": res.rules_fired(inp["menu_id"])}
    problems = []
    for key in ("dish_status", "menu_status", "path"):
        check_equal(problems, key, actual[key], exp[key])
    check_equal(problems, "origin_rules", actual["origin_rules"], [exp["origin_rule"]])
    return actual, problems


@runner("TC04")
def tc04(case):
    eng = engine_for(base_raw())
    inp, exp = case["input"], case["expected"]
    res = eng.infer(inp["user_id"])
    actual, problems = {}, []
    for dish in inp["dish_ids"]:
        origins = sorted({o["origin"] for o in res.origins(dish)})
        actual[dish] = {"status": res.status(dish), "reasons": res.reasons(dish), "origins": origins}
        check_equal(problems, f"{dish}.status", res.status(dish), exp["status"])
        if exp["reason"] not in res.reasons(dish):
            problems.append(f"{dish}: thiếu lý do {exp['reason']}")
        check_equal(problems, f"{dish}.origins", origins, [exp["origins"][dish]])
    return actual, problems


@runner("TC05")
def tc05(case):
    eng = engine_for(base_raw())
    inp, exp = case["input"], case["expected"]
    uid, dish = inp["user_id"], inp["dish_id"]
    res = eng.infer(uid)
    liked = [f for f in eng.foods_of(dish)
             if (e := eng.kb.edge("prefers_food", uid, f)) and e["attributes"]["preference"] == "like"]
    liked_dish = bool((e := eng.kb.edge("prefers_dish", uid, dish)) and e["attributes"]["preference"] == "like")
    ranking = eng.rank(res, [dish])
    actual = {"status": res.status(dish), "reason_codes": sorted(res.reasons(dish)), "liked_foods": liked,
              "liked_dish": liked_dish, "in_ranking": dish in ranking["order"],
              "notes": [n["note"] for n in res.notes], "rules_fired": res.rules_fired(dish)}
    actual["preference_cannot_restore"] = (bool(liked) or liked_dish) and actual["status"] == "rejected" \
        and not actual["in_ranking"]
    problems = []
    check_equal(problems, "status", actual["status"], exp["status"])
    check_equal(problems, "reason_codes (tập hợp)", actual["reason_codes"], sorted(exp["reason_codes"]))
    check_equal(problems, "liked_dish", liked_dish, exp["liked_dish"])
    check_equal(problems, "preference_cannot_restore", actual["preference_cannot_restore"],
                exp["preference_cannot_restore"])
    if not any(exp["note"] in n for n in actual["notes"]):
        problems.append(f"thiếu ghi chú {exp['note']}")
    return actual, problems


@runner("TC06")
def tc06(case):
    inp, exp = case["input"], case["expected"]
    eng = engine_for(base_raw())
    uid = eng.kb.items("user_profile")[0]["id"]
    res = eng.infer(uid)
    dish = inp["dish_id"]
    values = res.nutrients[dish]
    actual = {"servings": eng.kb.entity(dish)["servings"], "basis": res.nutrient_basis[dish],
              "nutrients_per_serving": {k: r6(v) for k, v in values.items()}}
    problems = []
    check_equal(problems, "servings", actual["servings"], exp["servings"])
    check_equal(problems, "basis", actual["basis"], exp["basis"])
    check_equal(problems, "số chỉ số", len(values), 16)
    for nid, value in exp["nutrients_per_serving"].items():
        check_close(problems, nid, values.get(nid), value, exp["tolerance"])
    nulls = {}
    for nid, missing in exp["null_nutrients"].items():
        v = res.nutrients[inp["null_dish_id"]][nid]
        nulls[nid] = {"value": v, "missing": res.missing[inp["null_dish_id"]].get(nid)}
        if v is not None:  # null so bằng `is None`, không qua hàm so số
            problems.append(f"{nid}: phải null, có {v}")
        check_equal(problems, f"{nid}.missing", nulls[nid]["missing"], missing)
    actual["nulls"] = nulls
    # Ba người, mỗi người một suất: lượng cần nấu và tổng năng lượng cả nhóm; dinh dưỡng một người không đổi.
    people = inp["people_count"]
    prepare = {e["object_id"]: e["attributes"]["amount_g"] * people / eng.kb.entity(dish)["servings"]
               for e in eng.kb.objects("uses_ingredient", dish)}
    actual["prepare_g"] = prepare
    actual["group_energy_kcal"] = r6(values["nutrient_energy"] * people)
    check_equal(problems, "prepare_g", prepare, exp["prepare_g"])
    check_close(problems, "group_energy_kcal", actual["group_energy_kcal"], exp["group_energy_kcal"], exp["tolerance"])
    return actual, problems


@runner("TC07")
def tc07(case):
    eng = engine_for(base_raw())
    inp, exp = case["input"], case["expected"]
    res = eng.infer(inp["user_id"])
    ranking = eng.rank(res, inp["dish_ids"])
    actual = {"order": ranking["order"], "criteria": ranking["criteria"],
              "protein_g": {d: r6(res.nutrients[d]["nutrient_protein"]) for d in inp["dish_ids"]},
              "decided_by": [d["rule_id"] for d in ranking["decisions"]]}
    problems = []
    check_equal(problems, "order", actual["order"], exp["order"])
    for d, value in exp["protein_g"].items():
        check_close(problems, f"protein {d}", actual["protein_g"][d], value, 1e-4)
    return actual, problems


@runner("TC08")
def tc08(case):
    exp = case["expected"]
    actual, problems = {}, []
    for sub in case["input"]["subcases"]:
        eng = engine_for(raw_for_subcase(sub))
        res = eng.infer(sub["user_id"])
        ranking = eng.rank(res, sub["dish_ids"])
        key = sub["metric"]
        actual[f"{key}_order"] = ranking["order"]
        actual[f"{key}_decided_by"] = [d["rule_id"] for d in ranking["decisions"]]
        check_equal(problems, f"{key}_order", ranking["order"], exp[f"{key}_order"])
        if key == "fiber":
            statuses = sorted({res.status(d) for d in sub["dish_ids"]})
            details = sorted({x for d in sub["dish_ids"] for x in res.details(d)})
            actual.update(fiber_statuses=statuses, fiber_details=details)
            check_equal(problems, "fiber_status", statuses, [exp["fiber_status"]])
            if exp["fiber_detail"] not in details:
                problems.append(f"thiếu {exp['fiber_detail']}")
        if key == "preference":
            scores = {d: ranking["scores"][d]["R09"]["value"] for d in ranking["order"]}
            actual["preference_scores"] = scores
            actual["preference_excluded"] = [x["id"] for x in ranking["excluded"]]
            check_equal(problems, "preference_scores", scores, exp["preference_scores"])
            check_equal(problems, "preference_excluded", actual["preference_excluded"], exp["preference_excluded"])
    return actual, problems


@runner("TC09")
def tc09(case):
    exp = case["expected"]
    statuses, details, problems = [], [], []
    null_not_zero = True
    for sub in case["input"]["subcases"]:
        raw = raw_for_subcase(sub)
        eng = engine_for(raw)
        res = eng.infer(sub["user_id"])
        item = sub["item_id"]
        statuses.append(res.status(item))
        details.append(res.details(item))
        if "mutation" in sub:
            target = sub["mutation"]["target"]
            nc = eng.kb.entity(target)
            nutrient = eng.kb.objects("measures_nutrient", target)[0]["object_id"]
            total = res.nutrients[item][nutrient]
            null_not_zero = null_not_zero and nc["value"] is None and total is None \
                and target in res.missing[item].get(nutrient, [])
    actual = {"statuses": statuses, "details": details, "null_not_zero": null_not_zero}
    check_equal(problems, "statuses", statuses, exp["statuses"])
    check_equal(problems, "details", details, exp["details"])
    check_equal(problems, "null_not_zero", null_not_zero, exp["null_not_zero"])
    return actual, problems


@runner("TC10")
def tc10(case):
    exp = case["expected"]
    codes, changes, not_started, problems = [], [], [], []
    for mutation, want in zip(case["input"]["mutations_separately"], exp["validation_errors"]):
        raw = base_raw()
        changes.append(apply_mutation(raw, mutation))
        found = sorted({i.code for i in errors_only(validate(raw))})
        codes.append(found)
        if want not in found:
            problems.append(f"{mutation['operation']}: không thấy lỗi {want}, có {found}")
        try:
            Engine(KnowledgeBase(raw))
            not_started.append(False)
        except KBValidationError:
            not_started.append(True)
    actual = {"mutations": changes, "validation_errors": codes, "inference_not_started": all(not_started)}
    check_equal(problems, "inference_not_started", actual["inference_not_started"], exp["inference_not_started"])
    return actual, problems


@runner("TC11")
def tc11(case):
    exp, inp = case["expected"], case["input"]
    problems, actual = [], {}
    dga, methods = [], set()
    for sub in inp["dga_subcases"]:
        v = engine_for(raw_for_subcase(sub)).infer(sub["user_id"]).user_values["energy_requirement"]
        dga.append(v["value"])
        methods.add(v["method"])
    actual.update(dga=dga, dga_methods=sorted(methods))
    check_equal(problems, "dga", dga, exp["dga"])
    check_equal(problems, "dga_method", sorted(methods), [exp["dga_method"]])
    eer = []
    for sex, activity in inp["eer_rows"]:
        sub = {"user_id": "u_ord", "override_profile": dict(inp["eer_person"], sex=sex, activity=activity)}
        v = engine_for(raw_for_subcase(sub)).infer("u_ord").user_values["energy_requirement"]
        eer.append(r6(v["value"]))
        check_equal(problems, f"eer method {sex}/{activity}", v["method"], exp["eer_method"])
    actual["eer"] = eer
    for i, (a, b) in enumerate(zip(eer, exp["eer"])):
        check_close(problems, f"eer[{i}]", a, b, exp["tolerance"])
    sub = inp["eer_missing_height"]
    v = engine_for(raw_for_subcase(sub)).infer(sub["user_id"]).user_values["energy_requirement"]
    actual["eer_missing_height"] = {"value": v["value"], "detail": v["detail"]}
    check_equal(problems, "eer_missing_height", v["value"], exp["eer_missing_height"])
    sub = inp["no_auto_mapping"]
    v = engine_for(raw_for_subcase(sub)).infer(sub["user_id"]).user_values["energy_requirement"]
    actual["no_auto_mapping_method"] = v["method"]
    check_equal(problems, "no_auto_mapping_method", v["method"], exp["no_auto_mapping_method"])
    sub = inp["wrong_scale"]
    found = sorted({i.code for i in errors_only(validate(raw_for_subcase(sub)))})
    actual["wrong_scale_errors"] = found
    if exp["wrong_scale_error"] not in found:
        problems.append(f"thang vận động sai không bị chặn: {found}")
    check = inp["ratio_check"]
    res = engine_for(base_raw()).infer(check["user_id"])
    ratio = res.item_values[check["menu_id"]]["energy_ratio"]
    actual.update(menu_energy_ratio=r6(ratio), unit=res.user_values["energy_target"]["unit"])
    check_equal(problems, "unit", actual["unit"], exp["unit"])
    check_close(problems, "menu_energy_ratio", ratio, exp["menu_energy_ratio"], 1e-5)
    return actual, problems


@runner("TC12")
def tc12(case):
    exp, inp = case["expected"], case["input"]
    statuses, details, premises, problems = [], [], [], []
    for sub in inp["subcases"]:
        res = engine_for(raw_for_subcase(sub), approved_targets=inp["approved_targets"]).infer(sub["user_id"])
        item = inp["menu_id"]
        statuses.append(res.status(item))
        details.append(res.details(item, "requires_review") if res.status(item) == "requires_review" else [])
        premises.extend(p for o in res.origins(item) if o["rule_id"] == "R13" for p in o["premises"])
    actual = {"statuses": statuses, "details": details, "r13_premises": sorted(set(premises))}
    check_equal(problems, "statuses", statuses, exp["statuses"])
    check_equal(problems, "details", details, exp["details"])
    if not any(exp["bmi_premise_contains"] in p for p in premises):
        problems.append(f"không thấy BMI {exp['bmi_premise_contains']} trong tiền đề R13")
    return actual, problems


@runner("TC13")
def tc13(case):
    exp, inp = case["expected"], case["input"]
    menus, tol, problems, actual = inp["menu_ids"], exp["tolerance"], [], {}

    def run(spec, mode="default"):
        eng = engine_for(base_raw(), mode=spec.get("mode", mode), approved_targets=spec.get("approved_targets"))
        return eng, eng.infer(spec["user_id"])

    eng, res = run(inp["legacy"])
    actual["legacy_target"] = r6(res.user_values["energy_target"]["value"])
    actual["legacy_menu_order"] = eng.rank(res, menus)["order"]
    actual["legacy_dish_order"] = eng.rank(res, inp["legacy"]["dish_ids"])["order"]
    check_close(problems, "legacy_target", actual["legacy_target"], exp["legacy_target"], tol)
    check_equal(problems, "legacy_menu_order", actual["legacy_menu_order"], exp["legacy_menu_order"])
    check_equal(problems, "legacy_dish_order", actual["legacy_dish_order"], exp["legacy_dish_order"])

    eng, res = run(inp["default_lose"])
    actual["default_lose_target"] = res.user_values["energy_target"]["value"]
    actual["default_lose_status"] = res.status(menus[0])
    actual["default_lose_reasons"] = res.reasons(menus[0])
    actual["default_dish_criteria"] = eng.rank(res, inp["legacy"]["dish_ids"])["criteria"]
    check_equal(problems, "default_lose_target", actual["default_lose_target"], exp["default_lose_target"])
    check_equal(problems, "default_lose_status", actual["default_lose_status"], exp["default_lose_status"])
    if exp["default_lose_reason"] not in actual["default_lose_reasons"]:
        problems.append(f"thiếu lý do {exp['default_lose_reason']}")
    check_equal(problems, "default_dish_criteria_has_R14", "R14" in actual["default_dish_criteria"],
                exp["default_dish_criteria_has_R14"])

    eng, res = run(inp["approved_lose"])
    ranking = eng.rank(res, menus)
    actual["approved_target"] = res.user_values["energy_target"]["value"]
    actual["approved_menu_order"] = ranking["order"]
    actual["approved_distance"] = {m: ranking["scores"][m]["R14"]["distance"] for m in ranking["order"]}
    check_equal(problems, "approved_target", actual["approved_target"], exp["approved_target"])
    check_equal(problems, "approved_menu_order", ranking["order"], exp["approved_menu_order"])
    for m, d in exp["approved_distance"].items():
        check_close(problems, f"distance {m}", actual["approved_distance"][m], d, tol)

    _, res = run(inp["wrong_direction"])
    actual["wrong_direction_target"] = res.user_values["energy_target"]["value"]
    check_equal(problems, "wrong_direction_target", actual["wrong_direction_target"], exp["wrong_direction_target"])
    _, res = run(inp["maintain"])
    actual["maintain_target"] = res.user_values["energy_target"]["value"]
    check_equal(problems, "maintain_target", actual["maintain_target"], exp["maintain_target"])

    eng, res = run(inp["two_goals"])
    ranking = eng.rank(res, menus)
    actual["two_goals_requirement"] = r6(res.user_values["energy_requirement"]["value"])
    actual["two_goals_target"] = res.user_values["energy_target"]["value"]
    actual["two_goals_order"] = ranking["order"]
    actual["two_goals_decided_by"] = [d["rule_id"] for d in ranking["decisions"]]
    check_close(problems, "two_goals_requirement", actual["two_goals_requirement"], exp["two_goals_requirement"], tol)
    check_equal(problems, "two_goals_target", actual["two_goals_target"], exp["two_goals_target"])
    check_equal(problems, "two_goals_order", ranking["order"], exp["two_goals_order"])
    check_equal(problems, "two_goals_decided_by", actual["two_goals_decided_by"], exp["two_goals_decided_by"])
    return actual, problems


@runner("TC14")
def tc14(case):
    exp = case["expected"]
    first, second, third = case["input"]["subcases"]
    eng = engine_for(raw_for_subcase(first))
    ranking = eng.rank(eng.infer(first["user_id"]), first["menu_ids"])
    coverage = {m: f"{s['R15']['value']}/{s['R15']['required']}" for m, s in ranking["scores"].items()}
    eng2 = engine_for(base_raw())
    milk = eng2.rank(eng2.infer(second["user_id"]), second["menu_ids"])
    milk_cov = {m: f"{s['R15']['value']}/{s['R15']['required']}" for m, s in milk["scores"].items()}
    excluded = sorted({x["group"] for s in milk["scores"].values() for x in s["R15"]["excluded"]})
    ids = eng2.rank(eng2.infer(third["user_id"]), third["dish_ids"])
    actual = {"order": ranking["order"], "decided_by": [d["rule_id"] for d in ranking["decisions"]],
              "coverage": coverage, "milk_coverage": milk_cov, "milk_excluded_groups": excluded,
              "id_order": ids["order"]}
    problems = []
    for key in ("order", "decided_by", "coverage", "milk_coverage", "milk_excluded_groups", "id_order"):
        check_equal(problems, key, actual[key], exp[key])
    return actual, problems


@runner("TC18")
def tc18(case):
    inp, exp = case["input"], case["expected"]
    raw = base_raw()
    eng = engine_for(raw)
    uid = inp["user_id"]
    before_profile = copy.deepcopy(eng.kb.entity(uid))
    plain = eng.infer(uid)
    res = eng.infer(uid, inp["context"])
    checks = res.context_checks
    actual = {"deduplicated": res.context["available_ingredients"],
              "meal_ok": {m: checks[m]["matches"] for m in exp["meal_ok"]},
              "missing": {m: checks[m]["missing_ingredients"] for m in exp["missing"]},
              "prepare_g": checks["fx_m_l1"]["prepare_g"],
              "menu_selected_meal": {m: checks[m]["selected_meal"] for m in exp["menu_selected_meal"]}}
    empty = eng.infer(uid, dict(inp["context"], available_ingredients=[]))
    actual["empty_store_missing"] = empty.context_checks["fx_m_l1"]["missing_ingredients"]
    breakfast = eng.infer(uid, dict(inp["context"], meal_type="breakfast"))
    actual["dish_time_ok_breakfast"] = {d: breakfast.context_checks[d]["meal_type_ok"]
                                        for d in exp["dish_time_ok_breakfast"]}
    rejected = 0
    for bad in inp["invalid_contexts"]:
        try:
            eng.infer(uid, bad)
        except ValueError:
            rejected += 1
    actual["invalid_rejected"] = rejected
    actual["profile_unchanged"] = eng.kb.entity(uid) == before_profile and "context" not in eng.kb.entity(uid)
    actual["nutrients_unchanged"] = plain.nutrients == res.nutrients and plain.context_checks == {}
    actual["ranking_meal_order"] = eng.rank(res, concept="meal")["order"]
    problems = []
    for key in exp:
        check_equal(problems, key, actual[key], exp[key])
    return actual, problems


@runner("TC19")
def tc19(case):
    inp, exp = case["input"], case["expected"]
    actual, problems = {}, []
    for goal in ("none", "prefer_protein", "prefer_calcium"):
        eng = engine_for(raw_for_subcase({"user_id": inp["user_id"], "override_goal": goal}))
        actual[goal] = eng.rank(eng.infer(inp["user_id"]), inp["dish_ids"])["order"]
    raw = base_raw()
    add_edge(raw, "prefers_dish", inp["user_id"], "fx_tofu_tomato", {"preference": "like"})
    eng = engine_for(raw)
    actual["liked_tofu_tomato"] = eng.rank(eng.infer(inp["user_id"]), inp["dish_ids"])["order"]
    for key in ("none", "prefer_protein", "prefer_calcium", "liked_tofu_tomato"):
        check_equal(problems, key, actual[key], exp[key])
    eng = engine_for(base_raw())
    for key in ("allergy_beats_like", "avoid_beats_like"):
        spec = exp[key]
        res = eng.infer(spec["user_id"])
        ranked = eng.rank(res, [spec["dish_id"]])["order"]
        actual[key] = {"status": res.status(spec["dish_id"]), "ranked": ranked}
        check_equal(problems, key, actual[key], {"status": spec["status"], "ranked": []})
    return actual, problems


@runner("TC22")
def tc22(case):
    inp, exp = case["input"], case["expected"]
    problems, actual = [], {}
    n = derive_nutrition_needs(inp["protein"], 2000)
    actual["protein_rda_g"] = n["protein_rda_g"]["value"]
    check_close(problems, "protein_rda_g", actual["protein_rda_g"], exp["protein_rda_g"], 1e-9)
    actual["calcium"] = [derive_nutrition_needs({"age": a, "sex": s, "weight_kg": 60}, None)["calcium_rda_mg"]["value"]
                         for a, s in inp["calcium_points"]]
    check_equal(problems, "calcium", actual["calcium"], exp["calcium"])
    amdr = derive_nutrition_needs(inp["protein"], inp["amdr_energy"])
    for code in ("carbohydrate_amdr_g", "protein_amdr_g", "lipid_amdr_g"):
        actual[code] = [round(amdr[code]["low"], 3), round(amdr[code]["high"], 3)]
        check_equal(problems, code, actual[code], exp[code])
    miss = derive_nutrition_needs(inp["missing_weight"], 2000)["protein_rda_g"]
    actual["missing_weight"] = {"value": miss["value"], "reason": miss["reason"], "status": miss["status"]}
    check_equal(problems, "missing_weight_value", miss["value"], exp["missing_weight_value"])
    check_equal(problems, "missing_weight_reason", miss["reason"], exp["missing_weight_reason"])
    eng = engine_for(base_raw())
    res = eng.infer(inp["coverage_user"])
    frac = res.coverage[inp["null_menu"]]["calcium_rda_mg"]["fraction"]
    actual["null_menu_calcium_fraction"] = frac
    check_equal(problems, "null_menu_calcium_fraction", frac, exp["null_menu_calcium_fraction"])
    criteria = eng.rank(res, concept="menu")["criteria"]
    actual["ranking_criteria"] = criteria
    if exp["ranking_criteria_exclude"] in criteria:
        problems.append("R19 không được chấm lại trong xếp hạng")
    actual["sources"] = {k: n[k]["source_id"] for k in exp["sources"]}
    check_equal(problems, "sources", actual["sources"], exp["sources"])
    return actual, problems


@runner("TC24")
def tc24(case):
    inp, exp = case["input"], case["expected"]
    eng = engine_for(base_raw())
    vegan = eng.infer(inp["vegan_user"])
    soy = eng.infer(inp["soy_user"])
    allergic = eng.infer(inp["allergic_user"])
    plain = eng.infer(inp["plain_user"], {"meal_type": "lunch", "available_ingredients": [], "people_count": 2})
    seasoning_names = {s["name"].lower() for d in eng.kb.items("dish")
                       for s in d.get("_meta", {}).get("skipped_seasonings", [])}
    actual = {
        "vegan_salad": vegan.status("fx_salad"), "vegan_salad_details": vegan.details("fx_salad"),
        "soy_spinach": soy.status("fx_spinach"), "soy_spinach_reasons": soy.reasons("fx_spinach"),
        "allergic_soup": allergic.status("fx_tomato_soup"), "allergic_soup_details": allergic.details("fx_tomato_soup"),
        "plain_soup": plain.status("fx_tomato_soup"),
        "uncounted": {k: plain.uncounted.get(k) for k in exp["uncounted"]},
        "no_seasoning_food": not any(f["name"].lower() in seasoning_names for f in eng.kb.items("food")),
        "no_seasoning_in_prepare": all(eng.kb.concept_of.get(f) == "food"
                                       for c in plain.context_checks.values() for f in c["prepare_g"]),
    }
    problems = []
    for key in ("vegan_salad", "soy_spinach", "allergic_soup", "plain_soup", "uncounted", "no_seasoning_food",
                "no_seasoning_in_prepare"):
        check_equal(problems, key, actual[key], exp[key])
    if exp["vegan_salad_detail"] not in actual["vegan_salad_details"]:
        problems.append("R03 phải chỉ ra gia vị bỏ qua")
    if exp["soy_spinach_reason"] not in actual["soy_spinach_reasons"]:
        problems.append("thiếu allergen_match")
    if exp["allergic_soup_detail"] not in actual["allergic_soup_details"]:
        problems.append("thiếu seasoning_allergen_unknown")
    return actual, problems


@runner("TC15")
def tc15(case):
    inp, exp = case["input"], case["expected"]
    r = parse_recipe((ROOT / inp["html"]).read_text(encoding="utf-8"), inp["url"])
    ing = r["ingredients"]
    actual = {"names": [i["name"] for i in ing], "tomato_unit": ing[1]["amounts"][0]["unit"],
              "tomato_alt_unit": ing[1].get("alt_tab", {}).get("amounts", [{}])[0].get("unit"),
              "seasoning_items": ing[3]["items"], "product_kind": ing[4]["kind"],
              "jsonld_broken": r["jsonld_error"] is not None, "servings": r["servings"], "name": r["name"],
              "canonical": canonical_url(r["canonical"])}
    problems = []
    for k in exp:
        check_equal(problems, k, actual[k], exp[k])
    return actual, problems


def _recipe_variant(inp, sub):
    """Công thức TC16/TC23: dòng gốc, thay dòng theo chỉ số, thêm dòng, đổi số suất/bước làm."""
    lines = list(inp["base"])
    for i, line in sub.get("replace", {}).items():
        lines[int(i)] = line
    lines += sub.get("lines", [])
    servings = sub.get("servings", inp["servings"])
    return make_recipe(f"{inp.get('prefix', 'TC')} {sub['name']}", servings, lines, sub.get("steps", ()))


def _build_status(recipes, conversions=None):
    """Chạy build_dishes.build trên công thức fixture; trả {tên: (status, mã chặn, món nhận|None)}."""
    accepted, review = build_dishes.build(recipes, ALIASES, sot02_foods(), {}, conversions)
    by_url = {d["url"]: d for d in accepted}
    rows = {r["url"]: r for r in review}
    out = {}
    for r in recipes:
        row = rows.get(r["url"])
        status = row["status"] if row else "accepted"
        codes = sorted({i["code"] for i in (row["issues"] if row else []) if i["action"] != "skip_seasoning"})
        out[r["name"].split(" ", 1)[1]] = (status, codes, by_url.get(r["url"]))
    return out, accepted


@runner("TC16")
def tc16(case):
    inp, exp = dict(case["input"], prefix="TC16"), case["expected"]
    recipes = [_recipe_variant(inp, sub) for sub in inp["subcases"]]
    result, accepted = _build_status(recipes)
    actual = {"status": {k: v[0] for k, v in result.items()}, "blocking_codes": {k: v[1] for k, v in result.items()},
              "ingredients_ok": result["ok"][2]["ingredients"] if result["ok"][2] else None,
              "skipped_seasoning_missing": [[s["name"], s["reason"]] for s in
                                            (result["seasoning_missing"][2] or {}).get("skipped_seasonings", [])],
              "codes_used": sorted({c for d in accepted for c in d["ingredients"]})}
    problems = []
    for k in exp:
        check_equal(problems, k, actual[k], exp[k])
    return actual, problems


@runner("TC17")
def tc17(case):
    inp, exp = case["input"], case["expected"]
    foods = sot02_foods()
    actual = {"grams": [], "grades": [], "issues": [], "units_kept": []}
    for i, spec in enumerate(inp["lines"]):
        r = make_recipe(f"TC17 {i}", inp["servings"], [spec["line"]])
        res = build_dishes.evaluate(r, ALIASES, foods, CONVERSIONS if spec.get("conversions") else None)
        actual["grams"].append(r6(next(iter(res["ingredients"].values()), None)))
        actual["grades"].append(res["grade"])
        actual["issues"].append(sorted({x["code"] for x in res["issues"]}))
        actual["units_kept"].append(r["ingredients"][0]["amounts"][0]["unit"])
    first = build_dishes.evaluate(make_recipe("TC17 people", inp["servings"], [inp["lines"][0]["line"]]), ALIASES, foods)
    amount = first["ingredients"]["7017"]
    actual["prepare_g"] = amount * inp["people_count"] / inp["servings"]
    actual["per_person_g"] = amount / inp["servings"]
    problems = []
    for k in ("grades", "issues", "units_kept"):
        check_equal(problems, k, actual[k], exp[k])
    for i, (a, b) in enumerate(zip(actual["grams"], exp["grams"])):
        check_close(problems, f"grams[{i}]", a, b, exp["tolerance"])
    check_close(problems, "prepare_g", actual["prepare_g"], exp["prepare_g"], exp["tolerance"])
    check_close(problems, "per_person_g", actual["per_person_g"], exp["per_person_g"], exp["tolerance"])
    return actual, problems


@runner("TC23")
def tc23(case):
    inp, exp = dict(case["input"], prefix="TC23"), case["expected"]
    foods = sot02_foods()
    base = build_dishes.evaluate(_recipe_variant(inp, {"name": "base"}), ALIASES, foods)

    def kcal(ingredients):
        return sum(g * foods[c]["values"]["ENERC"] / 100 for c, g in ingredients.items())

    actual = {"status": {}, "added_edges": {}, "skipped": {}, "energy_delta_kcal": {}}
    for sub in inp["subcases"]:
        r = _recipe_variant(inp, sub)
        res = build_dishes.evaluate(r, ALIASES, foods)
        blocking = sorted({i["code"] for i in res["issues"]})
        name = sub["name"]
        actual["status"][name] = "accepted" if not blocking else "review"
        actual["added_edges"][name] = {c: g for c, g in res["ingredients"].items() if c not in base["ingredients"]}
        actual["skipped"][name] = [[s["name"], s["reason"]] for s in res["skipped"]]
        if not blocking:
            actual["energy_delta_kcal"][name] = r6(kcal(res["ingredients"]) - kcal(base["ingredients"]))
        else:
            actual["caramel_codes"] = blocking
    problems = []
    for k in ("status", "added_edges", "skipped", "caramel_codes"):
        check_equal(problems, k, actual.get(k), exp[k])
    for name, v in exp["energy_delta_kcal"].items():
        check_close(problems, f"energy_delta {name}", actual["energy_delta_kcal"].get(name), v, exp["tolerance"])
    return actual, problems


@runner("TC20")
def tc20(case):
    inp, exp = case["input"], case["expected"]
    uid, actual, problems = inp["user_id"], {}, []

    def entity(raw, concept, eid):
        return next(x for x in raw["facts"]["entities"][concept] if x["id"] == eid)

    # R16: bỏ slot bắt buộc (staple) của bữa trưa MT01
    spec = inp["missing_slot"]
    raw = base_raw()
    raw["facts"]["edges"].remove(find_edge(raw, "contains_dish", spec["meal_id"], spec["remove_dish"]))
    res = Engine(KnowledgeBase(raw), validate_first=False).infer(uid)
    actual["missing_slot"] = {"meal": res.status(spec["meal_id"]),
                              "reason": (res.reasons(spec["meal_id"]) or [None])[0], "menu": res.status(spec["menu_id"])}
    actual["missing_slot_validator"] = sorted({i.code for i in errors_only(validate(raw))})
    # R17: bữa MT01 đặt vào bữa sáng
    spec = inp["wrong_time"]
    raw = base_raw()
    entity(raw, "meal", spec["meal_id"])["meal_type"] = spec["meal_type"]
    res = Engine(KnowledgeBase(raw), validate_first=False).infer(uid)
    actual["wrong_time"] = {"meal": res.status(spec["meal_id"]), "reason": (res.reasons(spec["meal_id"]) or [None])[0]}
    actual["wrong_time_validator"] = sorted({i.code for i in errors_only(validate(raw))})
    # Món nhiều role (trứng: side_dish chính, main_dish phụ) giữ một slot hợp lệ; một món hai slot bị bắt
    kb = KnowledgeBase(base_raw())
    actual["multi_role_problems"] = structure_problems(kb, inp["multi_role_meal"])
    spec = inp["duplicate_dish"]
    raw = base_raw()
    add_edge(raw, "contains_dish", spec["meal_id"], spec["dish_id"], {"servings": 1, "assigned_role": spec["role"]})
    actual["duplicate_dish_detected"] = any("hai lần" in p for p in structure_problems(KnowledgeBase(raw), spec["meal_id"]))
    spec = inp["missing_meal"]
    raw = base_raw()
    raw["facts"]["edges"].remove(find_edge(raw, "contains_meal", spec["menu_id"], spec["remove_meal"]))
    actual["missing_meal_validator"] = sorted({i.code for i in errors_only(validate(raw))})
    # R20 và R18 trong xếp hạng thực đơn
    eng = engine_for(base_raw())
    ranking = eng.rank(eng.infer(uid), list(exp["r20"]))
    actual["r20"] = {m: ranking["scores"][m]["R20"]["value"] for m in exp["r20"] if m in ranking["scores"]}
    actual["r18_in_criteria"] = "R18" in ranking["criteria"]
    # Bộ sinh: quota thiếu và điều kiện dừng trên 4 món tự viết
    g = inp["generator"]
    dishes = [dict(d, secondary_roles=[]) for d in g["dishes"]]
    diets_of = {d["id"]: {g["diet"]} for d in dishes}

    def run():
        rng = random.Random(g["seed"])
        meals, mstats = generate_meals_menus.generate_meals(dishes, diets_of, rng)
        menus, _ = generate_meals_menus.generate_menus(meals, dishes, sot02_foods(), diets_of, rng)
        return meals, menus, mstats

    meals, menus, mstats = run()
    again = run()
    tpl = generate_meals_menus.templates()
    structure_ok = all(
        {x["role"] for x in m["dishes"]} >= {f"role_{r}" for r in tpl[m["template"]]["required_roles"]}
        and m["meal_type"] in tpl[m["template"]]["meal_times"] for m in meals)
    actual["generator"] = {
        "meals": len(meals), "by_time": dict(Counter(m["meal_type"] for m in meals)),
        "by_diet": dict(Counter(m["diet_group"] for m in meals)), "menus": len(menus),
        "repeatable": (meals, menus) == again[:2],
        "unique_meals": len({(m["meal_type"], tuple(sorted(x["id"] for x in m["dishes"]))) for m in meals}) == len(meals),
        "exhausted_reported": bool(mstats["exhausted_cells"]), "structure_valid": structure_ok}
    for key in ("missing_slot", "wrong_time", "multi_role_problems", "duplicate_dish_detected", "r20", "r18_in_criteria",
                "generator"):
        check_equal(problems, key, actual[key], exp[key])
    for key in ("missing_slot_validator", "wrong_time_validator", "missing_meal_validator"):
        if exp[key] not in actual[key]:
            problems.append(f"{key}: không thấy {exp[key]} trong {actual[key]}")
    return actual, problems


@runner("TC21")
def tc21(case):
    inp, exp = case["input"], case["expected"]
    rows = generate_users.matrix()
    combos = {(r["diet"], r["weight_goal"], r["nutrition_goal"]) for r in rows if r["case"] == "matrix"}
    cat = {"allergens": [{"id": a} for a in inp["catalog"]["allergens"]], "foods": inp["catalog"]["foods"],
           "dishes": inp["catalog"]["dishes"]}
    edge_rows = rows[27:]
    actual = {"rows": len(rows), "unique_matrix_combos": len(combos),
              "edge_cases": [r["id"] for r in edge_rows],
              "nutrition_goals": sorted({r["nutrition_goal"] for r in rows}),
              "old_ids_present": sorted({r["id"] for r in rows} & set(inp["old_ids"])),
              "valid_batch_errors": generate_users.check_batch(inp["batch"], edge_rows, cat),
              "mutation_flags": {}}
    for m in inp["mutations"]:
        batch = copy.deepcopy(inp["batch"])
        if "edge" in m:
            batch["edges"][m["edge"]].update(m["set"])
        else:
            p = next(x for x in batch["profiles"] if x["id"] == m["profile"])
            p.update(m.get("set", {}))
            p["profile"].update(m.get("set_profile", {}))
        actual["mutation_flags"][m["name"]] = sorted(generate_users.check_batch(batch, edge_rows, cat))
    users = generate_users.to_users(inp["batch"], edge_rows)
    foods = sot02_foods()
    dish = {"id": "dish_tom_rang", "name": "Tôm rang", "url": "fixture://tom", "servings": 2, "grade": "A",
            "ingredients": {"8051": 200.0}, "skipped_seasonings": [], "excluded_components": [],
            "primary_role": "main_dish", "secondary_roles": [], "role_source": "fixture"}
    dish2 = dict(dish, id="dish_canh_ca_chua", ingredients={"4005": 150.0}, primary_role="soup")
    facts = [kb_facts.assemble(foods, [dish, dish2], users=users) for _ in range(2)]
    actual["repeatable_facts"] = json.dumps(facts[0], sort_keys=True) == json.dumps(facts[1], sort_keys=True)
    problems = []
    for k in exp:
        check_equal(problems, k, actual[k], exp[k])
    return actual, problems


def run_case(case: dict) -> tuple[dict, list[str]]:
    fn = RUNNERS.get(case["id"])
    if fn is None:
        return {}, [f"chưa có hàm chạy cho {case['id']}"]
    return fn(case)
