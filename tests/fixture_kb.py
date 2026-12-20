"""Fixture CSTT nhỏ, xác định, cho kiểm thử logic (pipeline mục 9.1–9.2). KHÔNG nhập vào bản giao.

Food dùng snapshot hồi quy SMILING đã đóng băng (tests/fixtures/archive/smiling_regression.json),
không phải SOT02 hiện hành. Dùng cùng FactsBuilder của build
thật. Món/bữa/thực đơn/hồ sơ là dữ liệu tự viết để tái hiện ca biên; ID mang tiền tố `fx_`/`u_`.
Kỳ vọng trong test được tính độc lập từ số SOT02, không lấy từ kết quả engine.
"""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))

from kb_facts import FactsBuilder, load_schema  # noqa: E402

SUBSET = json.loads((ROOT / "tests" / "fixtures" / "archive" / "smiling_regression.json").read_text(encoding="utf-8"))["foods"]

FISH_SAUCE = {"name": "Nước mắm", "reason": "no_amount", "dom_pos": 7, "allergen_ids": [], "allergen_status": "complete",
              "diet_compatible": ["diet_ordinary"], "diet_status": "complete",
              "evidence": "nước mắm làm từ cá (nguồn gốc động vật)"}
SALT = {"name": "Muối", "reason": "not_in_sot02", "dom_pos": 8, "allergen_ids": [], "allergen_status": "complete",
        "diet_compatible": ["diet_ordinary", "diet_vegetarian", "diet_vegan"], "diet_status": "complete",
        "evidence": "khoáng chất"}
SOY_SAUCE = {"name": "Nước tương", "reason": "no_amount", "dom_pos": 5, "allergen_ids": ["allergen_soy"],
             "allergen_status": "complete", "diet_compatible": ["diet_ordinary", "diet_vegetarian", "diet_vegan"],
             "diet_status": "complete", "evidence": "lên men từ đậu nành"}
STOCK_POWDER = {"name": "Hạt nêm", "reason": "brand_product", "dom_pos": 4, "allergen_ids": [], "allergen_status": "unknown",
                "diet_compatible": ["diet_ordinary"], "diet_status": "unknown", "evidence": "sản phẩm hỗn hợp, chưa rõ thành phần"}

# id, tên, servings, [(mã, gram cả công thức)], [role chính, role phụ...], gia vị bỏ qua
DISHES = [
    ("fx_rice", "Cơm trắng", 1, [("1004", 100)], ["staple"], []),
    ("fx_tofu_tomato", "Đậu phụ sốt cà chua", 2, [("3025", 200), ("4005", 100)], ["main_dish"], [SALT]),
    ("fx_pork", "Thịt lợn rim", 3, [("7017", 300), ("6002", 10)], ["main_dish"], [FISH_SAUCE, SALT]),
    ("fx_shrimp", "Tôm rang", 2, [("8051", 200)], ["main_dish"], []),
    ("fx_egg", "Trứng chiên", 1, [("9001", 100), ("6002", 5)], ["side_dish", "main_dish"], []),
    ("fx_spinach", "Rau muống xào", 2, [("4083", 200), ("6002", 10)], ["vegetable_dish"], [SOY_SAUCE]),
    ("fx_tomato_soup", "Canh cà chua", 2, [("4005", 150)], ["soup"], [STOCK_POWDER]),
    ("fx_soymilk", "Sữa đậu nành", 1, [("3032", 250)], ["beverage"], []),
    ("fx_milk", "Sữa tươi", 1, [("10001", 200)], ["beverage"], []),
    ("fx_banana", "Chuối tráng miệng", 1, [("5007", 100)], ["dessert"], []),
    ("fx_noodle", "Bún đậu phụ", 1, [("1020", 150), ("3025", 100)], ["noodle_dish"], []),
    ("fx_peanut", "Lạc rang", 1, [("3017", 50)], ["side_dish"], []),
    ("fx_porridge", "Cháo trứng", 1, [("1004", 50), ("9001", 50)], ["porridge"], []),
    ("fx_salad", "Salad cà chua đậu phụ", 1, [("4005", 100), ("3025", 100)], ["salad"], [FISH_SAUCE]),
    ("fx_biscuit_milk", "Bánh quy và sữa", 1, [("12002", 50), ("10001", 100)], ["light_dish"], []),
    ("fx_rice_plate", "Cơm tôm", 1, [("1004", 100), ("8051", 100)], ["rice_plate"], []),
    ("fx_shrimp_floss", "Cơm ruốc tôm", 1, [("1004", 100), ("8059", 20)], ["rice_plate"], []),
    ("fx_gac_sticky", "Xôi gấc đường", 2, [("4034", 50), ("12014", 20), ("1004", 100)], ["light_dish"], []),
]
# id, meal_type, template, [(dish, role, servings cho 1 người)]
MEALS = [
    ("fx_m_b1", "breakfast", "mt03", [("fx_noodle", "role_noodle_dish", 1), ("fx_soymilk", "role_beverage", 1)]),
    ("fx_m_b2", "breakfast", "mt04", [("fx_biscuit_milk", "role_light_dish", 1), ("fx_milk", "role_beverage", 1)]),
    ("fx_m_b3", "breakfast", "mt05", [("fx_porridge", "role_porridge", 1), ("fx_milk", "role_beverage", 1)]),
    ("fx_m_l1", "lunch", "mt01", [("fx_rice", "role_staple", 2), ("fx_tofu_tomato", "role_main_dish", 1),
                                  ("fx_spinach", "role_vegetable_dish", 1), ("fx_tomato_soup", "role_soup", 1)]),
    ("fx_m_l2", "lunch", "mt01", [("fx_rice", "role_staple", 2), ("fx_pork", "role_main_dish", 1),
                                  ("fx_spinach", "role_vegetable_dish", 1), ("fx_banana", "role_dessert", 1)]),
    ("fx_m_l3", "lunch", "mt02", [("fx_rice_plate", "role_rice_plate", 1), ("fx_tomato_soup", "role_soup", 1)]),
    ("fx_m_l4", "lunch", "mt02", [("fx_shrimp_floss", "role_rice_plate", 1)]),
    ("fx_m_l5", "lunch", "mt01", [("fx_rice", "role_staple", 2), ("fx_tofu_tomato", "role_main_dish", 1),
                                  ("fx_spinach", "role_vegetable_dish", 1)]),
    ("fx_m_d1", "dinner", "mt01", [("fx_rice", "role_staple", 2), ("fx_shrimp", "role_main_dish", 1),
                                   ("fx_spinach", "role_vegetable_dish", 1)]),
    ("fx_m_d2", "dinner", "mt06", [("fx_salad", "role_salad", 1), ("fx_peanut", "role_side_dish", 1)]),
    ("fx_m_d3", "dinner", "mt01", [("fx_rice", "role_staple", 2), ("fx_egg", "role_main_dish", 1),
                                   ("fx_tomato_soup", "role_soup", 1)]),
]
MENUS = [
    ("fx_menu_vegan", ["fx_m_b1", "fx_m_l1", "fx_m_d2"]),
    ("fx_menu_ord", ["fx_m_b3", "fx_m_l2", "fx_m_d1"]),
    ("fx_menu_mixed", ["fx_m_b2", "fx_m_l3", "fx_m_d3"]),
    ("fx_menu_floss", ["fx_m_b1", "fx_m_l4", "fx_m_d2"]),
    ("fx_menu_plain", ["fx_m_b1", "fx_m_l5", "fx_m_d1"]),
]
# id, diet, weight_goal, nutrition_goal, profile, allergy_status, avoid_status, allergens, avoids, likes(food), dish prefs
USERS = [
    ("u_ord", "diet_ordinary", "maintain_weight", "none",
     {"age": 30, "sex": "male", "activity": "moderate", "height_cm": 172, "weight_kg": 68}, "complete", "complete",
     [], [], [], []),
    ("u_peanut", "diet_ordinary", "maintain_weight", "prefer_protein",
     {"age": 25, "sex": "male", "activity": "moderate", "height_cm": 170, "weight_kg": 65}, "complete", "complete",
     ["allergen_peanut"], [], ["food_3017"], [("fx_peanut", "like")]),
    ("u_milk", "diet_ordinary", "maintain_weight", "prefer_calcium",
     {"age": 40, "sex": "female", "activity": "low", "height_cm": 160, "weight_kg": 55}, "complete", "complete",
     ["allergen_milk"], [], [], []),
    ("u_vegan", "diet_vegan", "maintain_weight", "none",
     {"age": 28, "sex": "female", "activity": "moderate", "height_cm": 158, "weight_kg": 50}, "complete", "complete",
     [], [], [], []),
    ("u_veg", "diet_vegetarian", "maintain_weight", "prefer_protein",
     {"age": 45, "sex": "male", "activity": "high", "height_cm": 168, "weight_kg": 70}, "complete", "complete",
     [], [], [], []),
    ("u_lose", "diet_ordinary", "lose_weight", "none",
     {"age": 35, "sex": "female", "activity": "inactive", "height_cm": 158, "weight_kg": 72}, "complete", "complete",
     [], [], [], []),
    ("u_lose_nobmi", "diet_ordinary", "lose_weight", "none",
     {"age": 50, "sex": "male", "activity": "moderate", "weight_kg": 90}, "complete", "complete", [], [], [], []),
    ("u_unknown", "diet_ordinary", "maintain_weight", "none",
     {"age": 60, "sex": "female", "activity": "low"}, "unknown", "complete", [], [], [], []),
    ("u_soy", "diet_ordinary", "maintain_weight", "none",
     {"age": 33, "sex": "male", "activity": "active", "height_cm": 180, "weight_kg": 80}, "complete", "complete",
     ["allergen_soy"], [], [], []),
    ("u_avoid", "diet_ordinary", "maintain_weight", "none",
     {"age": 27, "sex": "female", "activity": "low_active", "height_cm": 162, "weight_kg": 54}, "complete", "complete",
     [], ["food_7017"], ["food_7017"], [("fx_pork", "like")]),
    ("u_fiber", "diet_ordinary", "maintain_weight", "prefer_fiber",
     {"age": 31, "sex": "male", "activity": "moderate", "height_cm": 175, "weight_kg": 72}, "complete", "complete",
     [], [], [], []),
    ("u_gain", "diet_ordinary", "gain_weight", "prefer_protein",
     {"age": 22, "sex": "male", "activity": "very_active", "height_cm": 178, "weight_kg": 60}, "complete", "complete",
     [], [], [], []),
    ("u_shellfish", "diet_ordinary", "maintain_weight", "none",
     {"age": 38, "sex": "female", "activity": "moderate", "height_cm": 160, "weight_kg": 58}, "complete", "complete",
     ["allergen_shellfish"], [], [], [("fx_shrimp", "like"), ("fx_rice", "dislike")]),
]


def build_fixture_raw() -> dict:
    """Trả raw dict {concepts, relations, rules, facts} của fixture (mỗi lần gọi là bản mới)."""
    fb = FactsBuilder()
    next(s for s in fb.sources if s["id"] == "source_sot02").update(
        title="Snapshot hồi quy SMILING 2013, chỉ dùng test, không phải SOT02 hiện hành",
        locator="tests/fixtures/archive/smiling_regression.json")
    fb.add_catalogs()
    for did, name, servings, ingredients, roles, skipped in DISHES:
        for code, _ in ingredients:
            fb.add_food(code, SUBSET[code])
        fb.add_entity("dish", {"id": did, "name": name, "servings": servings, "recipe_status": "complete",
                               "source_url": f"fixture://{did}",
                               "_meta": {"source_ids": ["source_synthetic"], "skipped_seasonings": copy.deepcopy(skipped)}})
        for code, grams in ingredients:
            fb.add_edge("uses_ingredient", did, f"food_{code}",
                        {"amount_g": grams, "unit": "g", "quantity_basis": "recipe_total"}, ("source_synthetic",))
        for i, role in enumerate(roles):
            fb.add_edge("has_meal_role", did, f"role_{role}", {"is_primary": i == 0}, ("source_synthetic",))
    for mid, meal_type, template, dishes in MEALS:
        fb.add_entity("meal", {"id": mid, "name": f"Bữa {mid}", "meal_type": meal_type,
                               "_meta": {"source_ids": ["source_synthetic"]}})
        fb.add_edge("instantiates_template", mid, template, sources=("source_synthetic",))
        for did, role, servings in dishes:
            fb.add_edge("contains_dish", mid, did, {"servings": servings, "assigned_role": role}, ("source_synthetic",))
    for menu_id, meals in MENUS:
        fb.add_entity("menu", {"id": menu_id, "name": f"Thực đơn {menu_id}", "scope": "one_day",
                               "_meta": {"source_ids": ["source_synthetic"]}})
        for m in meals:
            fb.add_edge("contains_meal", menu_id, m, sources=("source_synthetic",))
    for uid, diet, wgoal, ngoal, profile, a_status, v_status, allergens, avoids, likes, dish_prefs in USERS:
        fb.add_entity("user_profile", {"id": uid, "name": f"Hồ sơ {uid}", "profile": dict(profile), "weight_goal": wgoal,
                                       "nutrition_goal": ngoal, "allergy_status": a_status, "avoid_status": v_status,
                                       "_meta": {"source_ids": ["source_synthetic"]}})
        fb.add_edge("follows_diet", uid, diet, sources=("source_synthetic",))
        for a in allergens:
            fb.add_edge("allergic_to", uid, a, sources=("source_synthetic",))
        for f in avoids:
            fb.add_edge("avoids_food", uid, f, sources=("source_synthetic",))
        for f in likes:
            fb.add_edge("prefers_food", uid, f, {"preference": "like"}, ("source_synthetic",))
        for d, pref in dish_prefs:
            fb.add_edge("prefers_dish", uid, d, {"preference": pref}, ("source_synthetic",))
    facts = fb.facts(["Fixture kiểm thử, không phải dữ liệu giao."])
    return {"concepts": load_schema("concepts.json"), "relations": load_schema("relations.json"),
            "rules": load_schema("rules.json"), "facts": facts}


_CACHE = None


def fixture_raw() -> dict:
    global _CACHE
    if _CACHE is None:
        _CACHE = build_fixture_raw()
    return copy.deepcopy(_CACHE)
