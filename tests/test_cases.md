# Test cases

Các ca dưới đây bao phủ truy vấn, R01–R20, thiếu dữ liệu, bối cảnh ăn và ngoại lệ. Mã TC01–TC14 giữ nguyên mục đích của bộ cũ, chỉ đổi sang ID và số liệu của lần xây lại theo `data/pipeline.md`; TC15–TC24 bổ sung theo mục 9.2. `input` là đầu vào; `expected` là kết quả cần đạt; `rules` là các luật liên quan; `actual_result` do chương trình ghi.

**Trạng thái chung: đã thực thi ngày 2026-12-19 — 24/24 PASS.** `actual_result` do `python tests/update_case_results.py` ghi tự động từ kết quả chương trình, không chép tay; `python -m unittest discover -s tests` chạy lại cùng các ca này.

**Dữ liệu.** Các ca chạy trên fixture xác định `tests/fixture_kb.py` (không phải KB giao): Food lấy nguyên văn từ SOT02 (`tests/fixtures/sot02_subset.json`), món/bữa/thực đơn/hồ sơ tự viết để tái hiện ca biên. Kỳ vọng số được tính độc lập bằng tay từ số SOT02 (ví dụ đậu phụ 3025: 95 kcal, 10,9 g protein, 24 mg Ca/100 g; cà chua 4005: 20,2 kcal, 0,6 g, 12 mg), không lấy từ kết quả engine. Kiểm tra tích hợp trên KB thật nằm trong `tests/test_build_kb.py`.

Mỗi ca bắt đầu từ bản sao fixture. `mutation` chỉ đổi bản sao trong bộ nhớ; `override_goal`/`override_weight_goal` thay mục tiêu; `override_profile` gán và `remove_profile` xóa trường trong `profile` của bản sao hồ sơ; `mode`/`approved_targets` cấu hình engine.

## TC01 — Tra cứu nhóm và protein của đậu phụ (SOT02 3025)

```json
{
  "id": "TC01",
  "input": {"food_id": "food_3025", "query": ["belongs_to_group", "nutrient_protein"]},
  "expected": {"group_id": "group_protein", "protein_per_100g": 10.9, "unit": "g", "sot02_code": "3025",
               "nutrient_records": 16},
  "rules": [],
  "actual_result": {
    "status": "PASS",
    "run_on": "2026-12-19",
    "command": "python tests/update_case_results.py",
    "observed": {
      "group_id": "group_protein",
      "protein_per_100g": 10.9,
      "unit": "g",
      "sot02_code": "3025",
      "nutrient_records": 16
    }
  }
}
```

## TC02 — Dị ứng đậu phộng trực tiếp

```json
{
  "id": "TC02",
  "input": {"user_id": "u_peanut", "food_id": "food_3017"},
  "expected": {"status": "rejected", "reason": "allergen_match", "allergen_id": "allergen_peanut"},
  "rules": ["R01"],
  "actual_result": {
    "status": "PASS",
    "run_on": "2026-12-19",
    "command": "python tests/update_case_results.py",
    "observed": {
      "status": "rejected",
      "reasons": ["allergen_match"],
      "allergen_ids": ["allergen_peanut"],
      "rules_fired": ["R01"]
    }
  }
}
```

## TC03 — Lan truyền dị ứng sữa Food → Dish → Meal → Menu

```json
{
  "id": "TC03",
  "input": {"user_id": "u_milk", "dish_id": "fx_milk", "menu_id": "fx_menu_ord"},
  "expected": {"dish_status": "rejected", "menu_status": "rejected",
               "path": ["food_10001", "fx_milk", "fx_m_b3", "fx_menu_ord"], "origin_rule": "R01"},
  "rules": ["R01", "R02"],
  "actual_result": {
    "status": "PASS",
    "run_on": "2026-12-19",
    "command": "python tests/update_case_results.py",
    "observed": {
      "dish_status": "rejected",
      "menu_status": "rejected",
      "path": ["food_10001", "fx_milk", "fx_m_b3", "fx_menu_ord"],
      "origin_rules": ["R01"],
      "rules_fired": ["R01", "R02"]
    }
  }
}
```

## TC04 — Thuần chay gặp trứng và sữa

```json
{
  "id": "TC04",
  "input": {"user_id": "u_vegan", "dish_ids": ["fx_egg", "fx_milk"]},
  "expected": {"status": "rejected", "reason": "diet_mismatch", "origins": {"fx_egg": "food_9001", "fx_milk": "food_10001"}},
  "rules": ["R03", "R02"],
  "actual_result": {
    "status": "PASS",
    "run_on": "2026-12-19",
    "command": "python tests/update_case_results.py",
    "observed": {
      "fx_egg": {"status": "rejected", "reasons": ["diet_mismatch"], "origins": ["food_9001"]},
      "fx_milk": {"status": "rejected", "reasons": ["diet_mismatch"], "origins": ["food_10001"]}
    }
  }
}
```

## TC05 — Cần tránh thắng thích (Food và Dish)

```json
{
  "id": "TC05",
  "input": {"user_id": "u_avoid", "dish_id": "fx_pork"},
  "expected": {"status": "rejected", "reason_codes": ["explicit_avoid"], "note": "avoid_overrides_like",
               "liked_dish": true, "preference_cannot_restore": true},
  "rules": ["R04", "R02", "R09"],
  "actual_result": {
    "status": "PASS",
    "run_on": "2026-12-19",
    "command": "python tests/update_case_results.py",
    "observed": {
      "status": "rejected",
      "reason_codes": ["explicit_avoid"],
      "liked_foods": ["food_7017"],
      "liked_dish": true,
      "in_ranking": false,
      "notes": ["avoid_overrides_like [fact_00750]"],
      "rules_fired": ["R02", "R04"],
      "preference_cannot_restore": true
    }
  }
}
```

## TC06 — R06 theo suất: 200 g đậu phụ + 100 g cà chua, 2 suất (ví dụ mục 6.1)

Mỗi chỉ số = (2 × giá trị 3025 + 1 × giá trị 4005) / 2. Kẽm cà chua trong SOT02 thực tế là 0,74 mg (spec ghi "thiếu"), nên kẽm món là (1,6 + 0,74)/2 = 1,17. Trường hợp null dùng mã thật thiếu số liệu 8059 (ruốc tôm, không có CA/ZN): Ca và Zn của món chứa nó là null, không phải 0. Ba người mỗi người một suất: cần 300 g đậu phụ, 150 g cà chua, tổng 315,3 kcal; dinh dưỡng một người giữ nguyên.

```json
{
  "id": "TC06",
  "input": {"dish_id": "fx_tofu_tomato", "null_dish_id": "fx_shrimp_floss", "people_count": 3},
  "expected": {
    "servings": 2,
    "basis": "per_serving",
    "nutrients_per_serving": {"nutrient_energy": 105.1, "nutrient_protein": 11.2, "nutrient_lipid": 5.5,
      "nutrient_carbohydrate": 2.7, "nutrient_crude_fibre": 0.8, "nutrient_calcium": 30.0, "nutrient_iron": 2.65,
      "nutrient_zinc": 1.17, "nutrient_vitamin_a": 18.708333, "nutrient_vitamin_b1": 0.06, "nutrient_vitamin_b2": 0.04,
      "nutrient_vitamin_b3": 0.65, "nutrient_vitamin_b6": 0.087, "nutrient_folate": 22.5, "nutrient_vitamin_b12": 0.0,
      "nutrient_vitamin_c": 20.1},
    "tolerance": 0.0001,
    "null_nutrients": {"nutrient_calcium": ["nc_8059_ca"], "nutrient_zinc": ["nc_8059_zn"]},
    "prepare_g": {"food_3025": 300.0, "food_4005": 150.0},
    "group_energy_kcal": 315.3
  },
  "rules": ["R06"],
  "actual_result": {
    "status": "PASS",
    "run_on": "2026-12-19",
    "command": "python tests/update_case_results.py",
    "observed": {
      "servings": 2,
      "basis": "per_serving",
      "nutrients_per_serving": {
        "nutrient_energy": 105.1,
        "nutrient_protein": 11.2,
        "nutrient_lipid": 5.5,
        "nutrient_carbohydrate": 2.7,
        "nutrient_crude_fibre": 0.8,
        "nutrient_calcium": 30.0,
        "nutrient_iron": 2.65,
        "nutrient_zinc": 1.17,
        "nutrient_vitamin_a": 18.708333,
        "nutrient_vitamin_b1": 0.06,
        "nutrient_vitamin_b2": 0.04,
        "nutrient_vitamin_b3": 0.65,
        "nutrient_vitamin_b6": 0.087,
        "nutrient_folate": 22.5,
        "nutrient_vitamin_b12": 0.0,
        "nutrient_vitamin_c": 20.1
      },
      "nulls": {
        "nutrient_calcium": {"value": null, "missing": ["nc_8059_ca"]},
        "nutrient_zinc": {"value": null, "missing": ["nc_8059_zn"]}
      },
      "prepare_g": {"food_3025": 300.0, "food_4005": 150.0},
      "group_energy_kcal": 315.3
    }
  }
}
```

## TC07 — Ưu tiên protein cùng cơ sở (mỗi suất)

```json
{
  "id": "TC07",
  "input": {"user_id": "u_peanut", "dish_ids": ["fx_rice", "fx_tofu_tomato", "fx_shrimp"]},
  "expected": {"order": ["fx_shrimp", "fx_tofu_tomato", "fx_rice"],
               "protein_g": {"fx_shrimp": 17.6, "fx_tofu_tomato": 11.2, "fx_rice": 7.9}},
  "rules": ["R07", "R10"],
  "actual_result": {
    "status": "PASS",
    "run_on": "2026-12-19",
    "command": "python tests/update_case_results.py",
    "observed": {
      "order": ["fx_shrimp", "fx_tofu_tomato", "fx_rice"],
      "criteria": ["R07", "R09"],
      "protein_g": {"fx_rice": 7.9, "fx_tofu_tomato": 11.2, "fx_shrimp": 17.6},
      "decided_by": ["R07", "R07"]
    }
  }
}
```

## TC08 — Canxi, xơ không hỗ trợ (thiếu FIBTG) và sở thích món

Canxi mỗi suất: rau muống xào (100 × 2 + 0)/2 = 100 mg; cơm 30 mg; đậu phụ sốt cà chua 30 mg (hòa, phân theo ID). `prefer_fiber` không được tính bằng FIBC (xơ thô): mọi ứng viên `requires_review` với `unsupported_goal`.

```json
{
  "id": "TC08",
  "input": {"subcases": [
    {"metric": "calcium", "user_id": "u_milk", "dish_ids": ["fx_tofu_tomato", "fx_rice", "fx_spinach"]},
    {"metric": "fiber", "user_id": "u_fiber", "dish_ids": ["fx_rice", "fx_spinach"]},
    {"metric": "preference", "user_id": "u_shellfish", "dish_ids": ["fx_rice", "fx_tofu_tomato", "fx_egg", "fx_shrimp"]}
  ]},
  "expected": {"calcium_order": ["fx_spinach", "fx_rice", "fx_tofu_tomato"],
               "fiber_status": "requires_review", "fiber_detail": "unsupported_goal", "fiber_order": [],
               "preference_order": ["fx_egg", "fx_tofu_tomato", "fx_rice"],
               "preference_scores": {"fx_egg": 0, "fx_tofu_tomato": 0, "fx_rice": -1},
               "preference_excluded": ["fx_shrimp"]},
  "rules": ["R08", "R05", "R09", "R01"],
  "actual_result": {
    "status": "PASS",
    "run_on": "2026-12-19",
    "command": "python tests/update_case_results.py",
    "observed": {
      "calcium_order": ["fx_spinach", "fx_rice", "fx_tofu_tomato"],
      "calcium_decided_by": ["R08", "R10"],
      "fiber_order": [],
      "fiber_decided_by": [],
      "fiber_statuses": ["requires_review"],
      "fiber_details": ["unsupported_goal"],
      "preference_order": ["fx_egg", "fx_tofu_tomato", "fx_rice"],
      "preference_decided_by": ["R10", "R09"],
      "preference_scores": {"fx_egg": 0, "fx_tofu_tomato": 0, "fx_rice": -1},
      "preference_excluded": ["fx_shrimp"]
    }
  }
}
```

## TC09 — Thiếu dữ liệu: requires_review, null không thành 0

```json
{
  "id": "TC09",
  "input": {"subcases": [
    {"user_id": "u_unknown", "item_id": "fx_rice"},
    {"user_id": "u_peanut", "item_id": "fx_rice",
     "mutation": {"target": "nc_1004_protcnt", "set": {"value": null, "status": "unknown", "source_record_id": null}}},
    {"user_id": "u_peanut", "item_id": "fx_biscuit_milk"}
  ]},
  "expected": {"statuses": ["requires_review", "requires_review", "requires_review"],
               "details": [["user_allergy_status_unknown"], ["goal_nutrient_unknown"], ["food_allergen_unknown"]],
               "null_not_zero": true},
  "rules": ["R05", "R06", "R02"],
  "actual_result": {
    "status": "PASS",
    "run_on": "2026-12-19",
    "command": "python tests/update_case_results.py",
    "observed": {
      "statuses": ["requires_review", "requires_review", "requires_review"],
      "details": [["user_allergy_status_unknown"], ["goal_nutrient_unknown"], ["food_allergen_unknown"]],
      "null_not_zero": true
    }
  }
}
```

## TC10 — Dữ liệu sai bị validator chặn trước suy diễn

```json
{
  "id": "TC10",
  "input": {"mutations_separately": [
    {"operation": "replace_ingredient_object", "dish_id": "fx_rice", "new_food_id": "food_unknown_999"},
    {"operation": "set_amount_g", "dish_id": "fx_tofu_tomato", "food_id": "food_3025", "value": -5},
    {"operation": "set_amount_g", "dish_id": "fx_tofu_tomato", "food_id": "food_3025", "value": 0},
    {"operation": "add_negative_edge", "relation": "contains_allergen", "subject_id": "food_3025", "object_id": "allergen_soy"},
    {"operation": "set_entity_field", "concept": "nutrient_content", "id": "nc_3025_protcnt", "field": "status", "value": "estimated"},
    {"operation": "replace_ingredient_object", "dish_id": "fx_rice", "new_food_id": "food_rice_cooked"}
  ]},
  "expected": {"validation_errors": ["dangling_reference", "non_positive_amount", "non_positive_amount",
                                     "positive_negative_conflict", "enum_violation", "dangling_reference"],
               "inference_not_started": true},
  "rules": [],
  "actual_result": {
    "status": "PASS",
    "run_on": "2026-12-19",
    "command": "python tests/update_case_results.py",
    "observed": {
      "mutations": [
        "fact_00059: object_id food_1004 -> food_unknown_999",
        "fact_00134: amount_g -> -5",
        "fact_00134: amount_g -> 0",
        "thêm Not(contains_allergen(food_3025, allergen_soy))",
        "nc_3025_protcnt.status <- 'estimated'",
        "fact_00059: object_id food_1004 -> food_rice_cooked"
      ],
      "validation_errors": [
        ["cardinality_violation", "dangling_reference"],
        ["non_positive_amount"],
        ["non_positive_amount"],
        ["positive_negative_conflict"],
        ["enum_violation"],
        ["cardinality_violation", "dangling_reference"]
      ],
      "inference_not_started": true
    }
  }
}
```

## TC11 — R11: bảng DGA (thang cũ), EER đủ 8 dòng, tỷ lệ năng lượng

EER nữ/nam 35 tuổi, 158 cm, 72 kg: a + b×35 + c×158 + d×72 theo bảng mục 6.2 (ví dụ nữ inactive 584,90 − 245,35 + 903,76 + 843,12 = 2086,43). Tỷ lệ: thực đơn fx_menu_ord 2263,44 kcal / 2600 = 0,870554.

```json
{
  "id": "TC11",
  "input": {
    "dga_subcases": [
      {"user_id": "u_ord", "override_profile": {"age": 20, "activity": "low"}},
      {"user_id": "u_ord", "override_profile": {"age": 21, "activity": "low"}},
      {"user_id": "u_ord", "override_profile": {"age": 90, "sex": "female", "activity": "high"}},
      {"user_id": "u_ord", "override_profile": {"sex": "unspecified"}}
    ],
    "eer_person": {"age": 35, "height_cm": 158, "weight_kg": 72},
    "eer_rows": [["female", "inactive"], ["female", "low_active"], ["female", "active"], ["female", "very_active"],
                 ["male", "inactive"], ["male", "low_active"], ["male", "active"], ["male", "very_active"]],
    "eer_missing_height": {"user_id": "u_lose", "remove_profile": ["height_cm"]},
    "no_auto_mapping": {"user_id": "u_ord", "override_profile": {"activity": "low"}},
    "wrong_scale": {"user_id": "u_ord", "override_profile": {"activity": "sedentary"}},
    "ratio_check": {"user_id": "u_ord", "menu_id": "fx_menu_ord"}
  },
  "expected": {
    "dga": [2600, 2400, 2000, null],
    "dga_method": "dga_table",
    "eer": [2086.43, 2247.30, 2386.70, 2603.86, 2416.22, 2589.50, 2801.45, 2945.37],
    "eer_method": "eer",
    "eer_missing_height": null,
    "no_auto_mapping_method": "dga_table",
    "wrong_scale_error": "enum_violation",
    "unit": "kcal/ngày",
    "menu_energy_ratio": 0.870554,
    "tolerance": 0.01
  },
  "rules": ["R11", "R12"],
  "actual_result": {
    "status": "PASS",
    "run_on": "2026-12-19",
    "command": "python tests/update_case_results.py",
    "observed": {
      "dga": [2600, 2400, 2000, null],
      "dga_methods": ["dga_table"],
      "eer": [2086.43, 2247.3, 2386.7, 2603.86, 2416.22, 2589.5, 2801.45, 2945.37],
      "eer_missing_height": {"value": null, "detail": "EER thiếu height_cm"},
      "no_auto_mapping_method": "dga_table",
      "wrong_scale_errors": ["enum_violation"],
      "menu_energy_ratio": 0.870554,
      "unit": "kcal/ngày"
    }
  }
}
```

## TC12 — R13 theo weight_goal: BMI dưới 25, đúng 25, thiếu dữ kiện; ràng buộc cứng thắng

Dùng bảng mục tiêu đã duyệt (fixture, không dùng mặc định) để tách R13 khỏi R12R. u_lose: 72 kg, 158 cm → BMI 28,84; 60 kg → 24,03 (dưới ngưỡng); 160 cm, 64 kg → đúng 25,0 (không dưới ngưỡng). Xóa chiều cao thì cả BMI và EER đều thiếu nên R13 và R12R cùng yêu cầu xem xét.

```json
{
  "id": "TC12",
  "input": {
    "approved_targets": {"u_lose": {"weight_goal": "lose_weight", "kcal": 1800, "source": "fixture", "label": "test"}},
    "menu_id": "fx_menu_ord",
    "subcases": [
      {"user_id": "u_lose"},
      {"user_id": "u_lose", "override_profile": {"weight_kg": 60}},
      {"user_id": "u_lose", "override_profile": {"height_cm": 160, "weight_kg": 64}},
      {"user_id": "u_lose", "remove_profile": ["height_cm"]},
      {"user_id": "u_lose", "add_allergy": "allergen_milk"}
    ]
  },
  "expected": {"statuses": ["eligible_in_model", "requires_review", "eligible_in_model", "requires_review", "rejected"],
               "details": [[], ["bmi_below_threshold"], [], ["bmi_unknown", "weight_target_unapproved"], []],
               "bmi_premise_contains": "24.03"},
  "rules": ["R13", "R01", "R02"],
  "actual_result": {
    "status": "PASS",
    "run_on": "2026-12-19",
    "command": "python tests/update_case_results.py",
    "observed": {
      "statuses": ["eligible_in_model", "requires_review", "eligible_in_model", "requires_review", "rejected"],
      "details": [[], ["bmi_below_threshold"], [], ["bmi_unknown", "weight_target_unapproved"], []],
      "r13_premises": [
        "60 * 10000 / 158 ** 2 = 24.03",
        "72 * 10000 / null ** 2 = null",
        "u_lose.weight_goal=lose_weight"
      ]
    }
  }
}
```

## TC13 — R12/R14: legacy_demo, mặc định giữ/giảm/tăng, mục tiêu chưa duyệt, hai mục tiêu

Năng lượng thực đơn (tính độc lập): vegan 1608,165; ord 2263,44; mixed 1766,715; floss 1136,99 kcal. legacy_demo: max(2086,43 − 500, 1200) = 1586,43. EER u_gain (nam 22 tuổi, 178 cm, 60 kg, very_active) = 3169,04.

```json
{
  "id": "TC13",
  "input": {
    "menu_ids": ["fx_menu_vegan", "fx_menu_ord", "fx_menu_mixed", "fx_menu_floss"],
    "legacy": {"user_id": "u_lose", "mode": "legacy_demo", "dish_ids": ["fx_rice", "fx_tomato_soup", "fx_pork"]},
    "default_lose": {"user_id": "u_lose"},
    "approved_lose": {"user_id": "u_lose", "approved_targets": {"u_lose": {"weight_goal": "lose_weight", "kcal": 1800, "source": "fixture", "label": "test"}}},
    "wrong_direction": {"user_id": "u_lose", "approved_targets": {"u_lose": {"weight_goal": "lose_weight", "kcal": 2200, "source": "fixture", "label": "test"}}},
    "maintain": {"user_id": "u_ord"},
    "two_goals": {"user_id": "u_gain", "approved_targets": {"u_gain": {"weight_goal": "gain_weight", "kcal": 3400, "source": "fixture", "label": "test"}}}
  },
  "expected": {
    "legacy_target": 1586.43, "legacy_menu_order": ["fx_menu_vegan", "fx_menu_mixed", "fx_menu_floss", "fx_menu_ord"],
    "legacy_dish_order": ["fx_tomato_soup", "fx_pork", "fx_rice"],
    "default_lose_target": null, "default_lose_status": "requires_review", "default_lose_reason": "weight_goal_needs_review",
    "default_dish_criteria_has_R14": false,
    "approved_target": 1800, "approved_menu_order": ["fx_menu_mixed", "fx_menu_vegan", "fx_menu_ord", "fx_menu_floss"],
    "approved_distance": {"fx_menu_mixed": 33.285, "fx_menu_vegan": 191.835},
    "wrong_direction_target": null,
    "maintain_target": 2600,
    "two_goals_requirement": 3169.04, "two_goals_target": 3400,
    "two_goals_order": ["fx_menu_ord", "fx_menu_mixed", "fx_menu_vegan", "fx_menu_floss"],
    "two_goals_decided_by": ["R14", "R14", "R14"],
    "tolerance": 0.01
  },
  "rules": ["R12", "R12R", "R14", "R07"],
  "actual_result": {
    "status": "PASS",
    "run_on": "2026-12-19",
    "command": "python tests/update_case_results.py",
    "observed": {
      "legacy_target": 1586.43,
      "legacy_menu_order": ["fx_menu_vegan", "fx_menu_mixed", "fx_menu_floss", "fx_menu_ord"],
      "legacy_dish_order": ["fx_tomato_soup", "fx_pork", "fx_rice"],
      "default_lose_target": null,
      "default_lose_status": "requires_review",
      "default_lose_reasons": ["weight_goal_needs_review"],
      "default_dish_criteria": ["R09"],
      "approved_target": 1800,
      "approved_menu_order": ["fx_menu_mixed", "fx_menu_vegan", "fx_menu_ord", "fx_menu_floss"],
      "approved_distance": {
        "fx_menu_mixed": 33.285,
        "fx_menu_vegan": 191.835,
        "fx_menu_ord": 463.44,
        "fx_menu_floss": 663.01
      },
      "wrong_direction_target": null,
      "maintain_target": 2600,
      "two_goals_requirement": 3169.04,
      "two_goals_target": 3400,
      "two_goals_order": ["fx_menu_ord", "fx_menu_mixed", "fx_menu_vegan", "fx_menu_floss"],
      "two_goals_decided_by": ["R14", "R14", "R14"]
    }
  }
}
```

## TC14 — R15 độ phủ nhóm khi đồng hạng, ngoại lệ dị ứng sữa, thứ tự ID ổn định

Giới chưa rõ → không có nhu cầu năng lượng → R14 đồng hạng, R15 quyết định. Nhóm có mặt: ord 6/6; mixed 5/6 (thiếu trái cây); vegan 4/6; floss 3/6. Người dị ứng sữa: bỏ nhóm sữa khỏi yêu cầu; fx_menu_plain có tinh bột, protein, rau, dầu = 4/5 (fx_menu_ord chứa sữa bị loại).

```json
{
  "id": "TC14",
  "input": {"subcases": [
    {"user_id": "u_ord", "override_profile": {"sex": "unspecified"},
     "menu_ids": ["fx_menu_floss", "fx_menu_vegan", "fx_menu_mixed", "fx_menu_ord"]},
    {"user_id": "u_milk", "menu_ids": ["fx_menu_plain", "fx_menu_ord"]},
    {"user_id": "u_ord", "dish_ids": ["fx_salad", "fx_egg", "fx_banana"]}
  ]},
  "expected": {"order": ["fx_menu_ord", "fx_menu_mixed", "fx_menu_vegan", "fx_menu_floss"],
               "decided_by": ["R15", "R15", "R15"],
               "coverage": {"fx_menu_ord": "6/6", "fx_menu_mixed": "5/6", "fx_menu_vegan": "4/6", "fx_menu_floss": "3/6"},
               "milk_coverage": {"fx_menu_plain": "4/5"}, "milk_excluded_groups": ["group_dairy"],
               "id_order": ["fx_banana", "fx_egg", "fx_salad"]},
  "rules": ["R15", "R14", "R10"],
  "actual_result": {
    "status": "PASS",
    "run_on": "2026-12-19",
    "command": "python tests/update_case_results.py",
    "observed": {
      "order": ["fx_menu_ord", "fx_menu_mixed", "fx_menu_vegan", "fx_menu_floss"],
      "decided_by": ["R15", "R15", "R15"],
      "coverage": {"fx_menu_floss": "3/6", "fx_menu_vegan": "4/6", "fx_menu_mixed": "5/6", "fx_menu_ord": "6/6"},
      "milk_coverage": {"fx_menu_plain": "4/5"},
      "milk_excluded_groups": ["group_dairy"],
      "id_order": ["fx_banana", "fx_egg", "fx_salad"]
    }
  }
}
```

## TC15 — Trang công thức tự viết: hai tab trùng, JSON-LD hỏng, sản phẩm ngoài JSON-LD, slug có hậu tố

`tests/fixtures/recipe_min.html` tự viết theo cấu trúc HTML đã quan sát (mục 3.2). Hai tab gram/muỗng ghép theo tên, không cộng đôi; tab gram được ưu tiên; dòng "Gia vị" và sản phẩm `li.giavi` vẫn được giữ; JSON-LD hỏng thì số suất lấy từ DOM.

```json
{
  "id": "TC15",
  "input": {"html": "tests/fixtures/recipe_min.html", "url": "https://monngonmoingay.com/mon-thu-nghiem-2/"},
  "expected": {"names": ["Đậu phụ", "Cà chua", "Đường", "Gia vị", "Hạt nêm Thử Nghiệm®"],
               "tomato_unit": "g", "tomato_alt_unit": "quả", "seasoning_items": ["Muối", "tiêu", "nước mắm"],
               "product_kind": "product", "jsonld_broken": true, "servings": 2, "name": "Món thử nghiệm",
               "canonical": "https://monngonmoingay.com/mon-thu-nghiem-2/"},
  "rules": [],
  "actual_result": {
    "status": "PASS",
    "run_on": "2026-12-19",
    "command": "python tests/update_case_results.py",
    "observed": {
      "names": ["Đậu phụ", "Cà chua", "Đường", "Gia vị", "Hạt nêm Thử Nghiệm®"],
      "tomato_unit": "g",
      "tomato_alt_unit": "quả",
      "seasoning_items": ["Muối", "tiêu", "nước mắm"],
      "product_kind": "product",
      "jsonld_broken": true,
      "servings": 2,
      "name": "Món thử nghiệm",
      "canonical": "https://monngonmoingay.com/mon-thu-nghiem-2/"
    }
  }
}
```

## TC16 — Nguyên liệu bắt buộc ngoài SOT02 làm hỏng cả món; cùng lỗi ở gia vị chỉ bỏ dòng

Công thức tự viết (2 suất) đi qua `parse_line` thật và alias fixture (`tests/fixture_recipes.py`). Món bị loại hay review không để lại Food hay cạnh: tập mã dùng chỉ gồm mã của món được nhận.

```json
{
  "id": "TC16",
  "input": {
    "base": ["Đậu phụ 200g", "Cà chua 100g", "Muối 5g"], "servings": 2,
    "subcases": [
      {"name": "ok", "lines": []},
      {"name": "required_missing", "lines": ["Hành tím 20g"]},
      {"name": "seasoning_missing", "lines": ["Nước mắm 1M"]},
      {"name": "state", "replace": {"0": "Đậu hũ chiên 200g"}},
      {"name": "range", "replace": {"0": "Đậu phụ 200-300g"}},
      {"name": "servings", "servings": null}
    ]
  },
  "expected": {
    "status": {"ok": "accepted", "required_missing": "rejected", "seasoning_missing": "accepted", "state": "review",
               "range": "review", "servings": "review"},
    "blocking_codes": {"ok": [], "required_missing": ["not_in_sot02"], "seasoning_missing": [], "state": ["state_mismatch"],
                       "range": ["missing_amount"], "servings": ["unknown_servings"]},
    "ingredients_ok": {"3025": 200.0, "4005": 100.0},
    "skipped_seasoning_missing": [["Muối", "not_in_sot02"], ["Nước mắm", "not_in_sot02"]],
    "codes_used": ["3025", "4005"]
  },
  "rules": [],
  "actual_result": {
    "status": "PASS",
    "run_on": "2026-12-19",
    "command": "python tests/update_case_results.py",
    "observed": {
      "status": {
        "ok": "accepted",
        "required_missing": "rejected",
        "seasoning_missing": "accepted",
        "state": "review",
        "range": "review",
        "servings": "review"
      },
      "blocking_codes": {
        "ok": [],
        "required_missing": ["not_in_sot02"],
        "seasoning_missing": [],
        "state": ["state_mismatch"],
        "range": ["missing_amount"],
        "servings": ["unknown_servings"]
      },
      "ingredients_ok": {"3025": 200.0, "4005": 100.0},
      "skipped_seasoning_missing": [["Muối", "not_in_sot02"], ["Nước mắm", "not_in_sot02"]],
      "codes_used": ["3025", "4005"]
    }
  }
}
```

## TC17 — Đổi đơn vị: kg, mg, phân số, M khác m, mL có và thiếu hệ số; ba người nấu theo tỷ lệ

Hệ số `6002|m` = 4,5 g và `10001|ml` = 1,03 g là giá trị giả lập của fixture (không có trong dữ liệu giao) chỉ để kiểm logic hạng B; không có hệ số cho `M` nên "Dầu ăn 1M" vẫn thiếu quy đổi. Ba người ăn món 2 suất có 300 g thịt: nấu 450 g, mỗi người vẫn 150 g.

```json
{
  "id": "TC17",
  "input": {
    "servings": 2,
    "lines": [
      {"line": "Thịt lợn nạc 0,3kg"},
      {"line": "Gạo 1/2kg"},
      {"line": "Vừng 2500mg"},
      {"line": "Dầu ăn 1M", "conversions": true},
      {"line": "Dầu ăn 2m", "conversions": true},
      {"line": "Sữa tươi 200ml", "conversions": true},
      {"line": "Sữa tươi 200ml", "conversions": false}
    ],
    "people_count": 3
  },
  "expected": {
    "grams": [300.0, 500.0, 2.5, null, 9.0, 206.0, null],
    "grades": ["A", "A", "A", null, "B", "B", null],
    "issues": [[], [], [], ["missing_conversion"], [], [], ["missing_conversion"]],
    "units_kept": ["kg", "kg", "mg", "M", "m", "ml", "ml"],
    "prepare_g": 450.0, "per_person_g": 150.0,
    "tolerance": 1e-9
  },
  "rules": ["R06"],
  "actual_result": {
    "status": "PASS",
    "run_on": "2026-12-19",
    "command": "python tests/update_case_results.py",
    "observed": {
      "grams": [300.0, 500.0, 2.5, null, 9.0, 206.0, null],
      "grades": ["A", "A", "A", null, "B", "B", null],
      "issues": [[], [], [], ["missing_conversion"], [], [], ["missing_conversion"]],
      "units_kept": ["kg", "kg", "mg", "M", "m", "ml", "ml"],
      "prepare_g": 450.0,
      "per_person_g": 150.0
    }
  }
}
```

## TC18 — Bối cảnh ăn: thời điểm, kho nguyên liệu, số người

Bữa trưa fx_m_l1 cho 3 người: cơm 100 × 2 × 3 / 1 = 600 g; đậu phụ 200 × 3 / 2 = 300 g; cà chua 100 × 3 / 2 + 150 × 3 / 2 = 375 g; rau muống 200 × 3 / 2 = 300 g; dầu 10 × 3 / 2 = 15 g.

```json
{
  "id": "TC18",
  "input": {
    "user_id": "u_ord",
    "context": {"meal_type": "lunch", "people_count": 3,
                "available_ingredients": ["food_1004", "food_3025", "food_4005", "food_4083", "food_6002", "food_3025"]},
    "invalid_contexts": [
      {"meal_type": "lunch", "available_ingredients": [], "people_count": true},
      {"meal_type": "lunch", "available_ingredients": [], "people_count": 0},
      {"meal_type": "brunch", "available_ingredients": [], "people_count": 1},
      {"meal_type": "lunch", "available_ingredients": ["food_khong_co"], "people_count": 1},
      {"meal_type": "lunch", "available_ingredients": [], "people_count": 1, "budget": 100}
    ]
  },
  "expected": {
    "deduplicated": ["food_1004", "food_3025", "food_4005", "food_4083", "food_6002"],
    "meal_ok": {"fx_m_l1": true, "fx_m_l2": false, "fx_m_d1": false},
    "missing": {"fx_m_l2": ["food_5007", "food_7017"]},
    "prepare_g": {"food_1004": 600.0, "food_3025": 300.0, "food_4005": 375.0, "food_4083": 300.0, "food_6002": 15.0},
    "menu_selected_meal": {"fx_menu_vegan": "fx_m_l1"},
    "empty_store_missing": ["food_1004", "food_3025", "food_4005", "food_4083", "food_6002"],
    "dish_time_ok_breakfast": {"fx_rice": false, "fx_egg": true},
    "invalid_rejected": 5,
    "profile_unchanged": true,
    "nutrients_unchanged": true,
    "ranking_meal_order": ["fx_m_l1", "fx_m_l5"]
  },
  "rules": ["R16", "R17", "R06"],
  "actual_result": {
    "status": "PASS",
    "run_on": "2026-12-19",
    "command": "python tests/update_case_results.py",
    "observed": {
      "deduplicated": ["food_1004", "food_3025", "food_4005", "food_4083", "food_6002"],
      "meal_ok": {"fx_m_l1": true, "fx_m_l2": false, "fx_m_d1": false},
      "missing": {"fx_m_l2": ["food_5007", "food_7017"]},
      "prepare_g": {
        "food_1004": 600.0,
        "food_3025": 300.0,
        "food_4005": 375.0,
        "food_4083": 300.0,
        "food_6002": 15.0
      },
      "menu_selected_meal": {"fx_menu_vegan": "fx_m_l1"},
      "empty_store_missing": ["food_1004", "food_3025", "food_4005", "food_4083", "food_6002"],
      "dish_time_ok_breakfast": {"fx_rice": false, "fx_egg": true},
      "invalid_rejected": 5,
      "profile_unchanged": true,
      "nutrients_unchanged": true,
      "ranking_meal_order": ["fx_m_l1", "fx_m_l5"]
    }
  }
}
```

## TC19 — Đổi riêng từng mục tiêu; sở thích món đổi thứ hạng khi hòa nhưng không vượt ràng buộc

```json
{
  "id": "TC19",
  "input": {"user_id": "u_ord", "dish_ids": ["fx_shrimp", "fx_spinach", "fx_tofu_tomato"]},
  "expected": {"none": ["fx_shrimp", "fx_spinach", "fx_tofu_tomato"],
               "prefer_protein": ["fx_shrimp", "fx_tofu_tomato", "fx_spinach"],
               "prefer_calcium": ["fx_spinach", "fx_shrimp", "fx_tofu_tomato"],
               "liked_tofu_tomato": ["fx_tofu_tomato", "fx_shrimp", "fx_spinach"],
               "allergy_beats_like": {"user_id": "u_shellfish", "dish_id": "fx_shrimp", "status": "rejected"},
               "avoid_beats_like": {"user_id": "u_avoid", "dish_id": "fx_pork", "status": "rejected"}},
  "rules": ["R07", "R08", "R09", "R01", "R04"],
  "actual_result": {
    "status": "PASS",
    "run_on": "2026-12-19",
    "command": "python tests/update_case_results.py",
    "observed": {
      "none": ["fx_shrimp", "fx_spinach", "fx_tofu_tomato"],
      "prefer_protein": ["fx_shrimp", "fx_tofu_tomato", "fx_spinach"],
      "prefer_calcium": ["fx_spinach", "fx_shrimp", "fx_tofu_tomato"],
      "liked_tofu_tomato": ["fx_tofu_tomato", "fx_shrimp", "fx_spinach"],
      "allergy_beats_like": {"status": "rejected", "ranked": []},
      "avoid_beats_like": {"status": "rejected", "ranked": []}
    }
  }
}
```

## TC20 — R16–R20, slot thiếu, sai thời điểm, món nhiều role, trùng món, thiếu bữa; quota thiếu và điều kiện dừng

Phần luật chạy trên fixture (engine bỏ bước validator để thấy R16/R17 tự loại bữa; validator cũng phải bắt cùng lỗi). R20 đếm món lặp giữa ba bữa: fx_menu_ord lặp cơm và rau muống (2), fx_menu_mixed lặp canh cà chua (1), fx_menu_vegan và fx_menu_floss không lặp (0). R18 không có cấu hình có nguồn nên không chấm.

Phần sinh bữa dùng 4 món tự viết, chỉ hợp diet thông thường: 1 staple, 2 main_dish, 1 porridge, không có món cho role tùy chọn. Tổ hợp duy nhất tính tay: MT01 cho 2 bữa trưa + 2 bữa tối, MT05 cho 1 bữa mỗi thời điểm, nên 1 sáng + 3 trưa + 3 tối = 7 bữa; vegan/lacto-ovo 0. Thực đơn thông thường: 1 × 3 × 3 = 9 bộ ba rồi dừng (quota 20).

```json
{
  "id": "TC20",
  "input": {
    "user_id": "u_ord",
    "missing_slot": {"meal_id": "fx_m_l2", "remove_dish": "fx_rice", "menu_id": "fx_menu_ord"},
    "wrong_time": {"meal_id": "fx_m_l2", "meal_type": "breakfast"},
    "multi_role_meal": "fx_m_d3",
    "duplicate_dish": {"meal_id": "fx_m_l1", "dish_id": "fx_tofu_tomato", "role": "role_main_dish"},
    "missing_meal": {"menu_id": "fx_menu_vegan", "remove_meal": "fx_m_d2"},
    "generator": {"seed": 217, "dishes": [
      {"id": "g_rice", "primary_role": "staple", "ingredients": {"1004": 100}},
      {"id": "g_pork", "primary_role": "main_dish", "ingredients": {"7017": 300}},
      {"id": "g_shrimp", "primary_role": "main_dish", "ingredients": {"8051": 200}},
      {"id": "g_porridge", "primary_role": "porridge", "ingredients": {"1004": 50, "9001": 50}}
    ], "diet": "diet_ordinary"}
  },
  "expected": {
    "missing_slot": {"meal": "rejected", "reason": "template_structure_invalid", "menu": "rejected"},
    "missing_slot_validator": "template_structure",
    "wrong_time": {"meal": "rejected", "reason": "template_time_invalid"},
    "wrong_time_validator": "template_time",
    "multi_role_problems": [],
    "duplicate_dish_detected": true,
    "missing_meal_validator": "menu_meal_types",
    "r20": {"fx_menu_vegan": 0, "fx_menu_ord": 2, "fx_menu_mixed": 1, "fx_menu_floss": 0},
    "r18_in_criteria": false,
    "generator": {"meals": 7, "by_time": {"breakfast": 1, "lunch": 3, "dinner": 3},
                  "by_diet": {"diet_ordinary": 7}, "menus": 9, "repeatable": true, "unique_meals": true,
                  "exhausted_reported": true, "structure_valid": true}
  },
  "rules": ["R16", "R17", "R18", "R20", "R02"],
  "actual_result": {
    "status": "PASS",
    "run_on": "2026-12-19",
    "command": "python tests/update_case_results.py",
    "observed": {
      "missing_slot": {"meal": "rejected", "reason": "template_structure_invalid", "menu": "rejected"},
      "missing_slot_validator": ["template_structure"],
      "wrong_time": {"meal": "rejected", "reason": "template_time_invalid"},
      "wrong_time_validator": ["menu_meal_types", "template_time"],
      "multi_role_problems": [],
      "duplicate_dish_detected": true,
      "missing_meal_validator": ["cardinality_violation", "menu_meal_types"],
      "r20": {"fx_menu_vegan": 0, "fx_menu_ord": 2, "fx_menu_mixed": 1, "fx_menu_floss": 0},
      "r18_in_criteria": false,
      "generator": {
        "meals": 7,
        "by_time": {"breakfast": 1, "lunch": 3, "dinner": 3},
        "by_diet": {"diet_ordinary": 7},
        "menus": 9,
        "repeatable": true,
        "unique_meals": true,
        "exhausted_reported": true,
        "structure_valid": true
      }
    }
  }
}
```

## TC21 — 30 hồ sơ mới: 27 tổ hợp duy nhất, 3 ca biên, không ID cũ; kiểm tra bằng code; lặp lại được

Ma trận do agent chính sinh (`scripts/generate_users.py`). Phần kiểm tra chạy trên một lượt hồ sơ tự viết cho ba ca biên (không gọi model trong test) và danh mục ID nhỏ; mỗi đột biến phải bị chặn đúng dòng. Ghép hai lần cùng đầu vào cho facts giống hệt.

```json
{
  "id": "TC21",
  "input": {
    "old_ids": ["user_minh", "user_lan", "user_huy", "user_quang", "user_an", "user_tam", "user_vy"],
    "catalog": {"allergens": ["allergen_milk", "allergen_egg", "allergen_soy", "allergen_peanut", "allergen_shellfish"],
                "foods": [{"id": "food_8051", "allergens": ["allergen_shellfish"], "diets": ["diet_ordinary"]},
                          {"id": "food_4005", "allergens": [], "diets": ["diet_ordinary", "diet_vegetarian", "diet_vegan"]}],
                "dishes": [{"id": "dish_tom_rang", "allergens": ["allergen_shellfish"], "diets": ["diet_ordinary"]},
                           {"id": "dish_canh_ca_chua", "allergens": [], "diets": ["diet_ordinary", "diet_vegetarian", "diet_vegan"]}]},
    "batch": {
      "profiles": [
        {"id": "user_028", "name": "Lê Văn Biên", "profile": {"age": 41, "sex": "male", "activity": "active", "height_cm": 170, "weight_kg": 66},
         "weight_goal": "maintain_weight", "nutrition_goal": "none", "allergy_status": "complete", "avoid_status": "complete"},
        {"id": "user_029", "name": "Trần Thị Hai", "profile": {"age": 52, "sex": "female", "activity": "low", "weight_kg": 70},
         "weight_goal": "lose_weight", "nutrition_goal": "none", "allergy_status": "complete", "avoid_status": "complete"},
        {"id": "user_030", "name": "Phạm Ba", "profile": {"age": 63, "sex": "female", "activity": "inactive", "height_cm": 152, "weight_kg": 50},
         "weight_goal": "maintain_weight", "nutrition_goal": "prefer_calcium", "allergy_status": "complete", "avoid_status": "complete"}
      ],
      "edges": [
        {"relation": "follows_diet", "subject_id": "user_028", "object_id": "diet_ordinary"},
        {"relation": "allergic_to", "subject_id": "user_028", "object_id": "allergen_shellfish"},
        {"relation": "prefers_dish", "subject_id": "user_028", "object_id": "dish_tom_rang", "preference": "like"},
        {"relation": "follows_diet", "subject_id": "user_029", "object_id": "diet_ordinary"},
        {"relation": "follows_diet", "subject_id": "user_030", "object_id": "diet_ordinary"},
        {"relation": "prefers_food", "subject_id": "user_030", "object_id": "food_4005", "preference": "like"}
      ]
    },
    "mutations": [
      {"name": "goal_changed", "profile": "user_030", "set": {"nutrition_goal": "prefer_protein"}},
      {"name": "unknown_dish", "edge": 2, "set": {"object_id": "dish_khong_co"}},
      {"name": "context_in_profile", "profile": "user_029", "set_profile": {"meal_type": "lunch"}},
      {"name": "edge1_without_conflict", "edge": 2, "set": {"object_id": "dish_canh_ca_chua"}},
      {"name": "edge2_has_height", "profile": "user_029", "set_profile": {"height_cm": 160}},
      {"name": "age_out_of_range", "profile": "user_030", "set_profile": {"age": 17}}
    ]
  },
  "expected": {
    "rows": 30, "unique_matrix_combos": 27, "edge_cases": ["user_028", "user_029", "user_030"],
    "nutrition_goals": ["none", "prefer_calcium", "prefer_protein"], "old_ids_present": [],
    "valid_batch_errors": {},
    "mutation_flags": {"goal_changed": ["user_030"], "unknown_dish": ["user_028"], "context_in_profile": ["user_029"],
                       "edge1_without_conflict": ["user_028"], "edge2_has_height": ["user_029"], "age_out_of_range": ["user_030"]},
    "repeatable_facts": true
  },
  "rules": [],
  "actual_result": {
    "status": "PASS",
    "run_on": "2026-12-19",
    "command": "python tests/update_case_results.py",
    "observed": {
      "rows": 30,
      "unique_matrix_combos": 27,
      "edge_cases": ["user_028", "user_029", "user_030"],
      "nutrition_goals": ["none", "prefer_calcium", "prefer_protein"],
      "old_ids_present": [],
      "valid_batch_errors": {},
      "mutation_flags": {
        "goal_changed": ["user_030"],
        "unknown_dish": ["user_028"],
        "context_in_profile": ["user_029"],
        "edge1_without_conflict": ["user_028"],
        "edge2_has_height": ["user_029"],
        "age_out_of_range": ["user_030"]
      },
      "repeatable_facts": true
    }
  }
}
```

## TC22 — Nhu cầu chất (RDA, AMDR), null khác 0, không chấm lặp

```json
{
  "id": "TC22",
  "input": {
    "protein": {"age": 30, "sex": "female", "weight_kg": 60},
    "calcium_points": [[50, "female"], [51, "female"], [51, "male"], [70, "male"], [70, "female"], [71, "male"]],
    "amdr_energy": 2000,
    "missing_weight": {"age": 30, "sex": "female"},
    "coverage_user": "u_ord", "null_menu": "fx_menu_floss"
  },
  "expected": {"protein_rda_g": 48.0,
               "calcium": [1000, 1200, 1000, 1000, 1200, 1200],
               "carbohydrate_amdr_g": [225.0, 325.0], "protein_amdr_g": [50.0, 175.0], "lipid_amdr_g": [44.444, 77.778],
               "missing_weight_value": null, "missing_weight_reason": "thiếu weight_kg",
               "null_menu_calcium_fraction": null, "ranking_criteria_exclude": "R19",
               "sources": {"protein_rda_g": "source_hc_macro", "calcium_rda_mg": "source_hc_elements"}},
  "rules": ["R19", "R07", "R08"],
  "actual_result": {
    "status": "PASS",
    "run_on": "2026-12-19",
    "command": "python tests/update_case_results.py",
    "observed": {
      "protein_rda_g": 48.0,
      "calcium": [1000, 1200, 1000, 1000, 1200, 1200],
      "carbohydrate_amdr_g": [225.0, 325.0],
      "protein_amdr_g": [50.0, 175.0],
      "lipid_amdr_g": [44.444, 77.778],
      "missing_weight": {"value": null, "reason": "thiếu weight_kg", "status": "unknown"},
      "null_menu_calcium_fraction": null,
      "ranking_criteria": ["R14", "R09", "R15", "R20"],
      "sources": {"protein_rda_g": "source_hc_macro", "calcium_rda_mg": "source_hc_elements"}
    }
  }
}
```

## TC23 — Gia vị nêm: 5 g đường có mã, đường tùy khẩu vị, muối không mã, muỗng thiếu hệ số; đường caramel

Cùng công thức hợp lệ (đậu phụ 200 g, cà chua 100 g, 2 suất). Chỉ trường hợp đầu thêm cạnh 12014 với 5 g. Năng lượng tăng 5 × 397,2 / 100 = 19,86 kcal cho cả công thức (spec ghi 19,85; giá trị SOT02 thật của 12014 là 397,2 kcal/100 g). Đường thắng nước màu là nguyên liệu bắt buộc, thiếu lượng thì review.

```json
{
  "id": "TC23",
  "input": {
    "base": ["Đậu phụ 200g", "Cà chua 100g"], "servings": 2,
    "subcases": [
      {"name": "sugar_5g", "lines": ["Đường kính 5g"]},
      {"name": "sugar_to_taste", "lines": ["Đường (tùy khẩu vị)"]},
      {"name": "salt_5g", "lines": ["Muối 5g"]},
      {"name": "sugar_spoon", "lines": ["Đường kính 1m"]},
      {"name": "caramel", "lines": ["Đường kính"], "steps": ["Thắng đường thành nước màu rồi cho đậu phụ vào rim."]}
    ]
  },
  "expected": {
    "status": {"sugar_5g": "accepted", "sugar_to_taste": "accepted", "salt_5g": "accepted", "sugar_spoon": "accepted",
               "caramel": "review"},
    "added_edges": {"sugar_5g": {"12014": 5.0}, "sugar_to_taste": {}, "salt_5g": {}, "sugar_spoon": {}, "caramel": {}},
    "skipped": {"sugar_5g": [], "sugar_to_taste": [["Đường", "no_amount"]], "salt_5g": [["Muối", "not_in_sot02"]],
                "sugar_spoon": [["Đường kính", "missing_conversion"]], "caramel": []},
    "energy_delta_kcal": {"sugar_5g": 19.86, "sugar_to_taste": 0.0, "salt_5g": 0.0, "sugar_spoon": 0.0},
    "caramel_codes": ["missing_amount"],
    "tolerance": 1e-6
  },
  "rules": ["R06"],
  "actual_result": {
    "status": "PASS",
    "run_on": "2026-12-19",
    "command": "python tests/update_case_results.py",
    "observed": {
      "status": {
        "sugar_5g": "accepted",
        "sugar_to_taste": "accepted",
        "salt_5g": "accepted",
        "sugar_spoon": "accepted",
        "caramel": "review"
      },
      "added_edges": {
        "sugar_5g": {"12014": 5.0},
        "sugar_to_taste": {},
        "salt_5g": {},
        "sugar_spoon": {},
        "caramel": {}
      },
      "skipped": {
        "sugar_5g": [],
        "sugar_to_taste": [["Đường", "no_amount"]],
        "salt_5g": [["Muối", "not_in_sot02"]],
        "sugar_spoon": [["Đường kính", "missing_conversion"]],
        "caramel": []
      },
      "energy_delta_kcal": {"sugar_5g": 19.86, "sugar_to_taste": 0.0, "salt_5g": 0.0, "sugar_spoon": 0.0},
      "caramel_codes": ["missing_amount"]
    }
  }
}
```

## TC24 — Gia vị bỏ qua: không tạo Food/cạnh/lượng; vẫn xét dị ứng, chế độ ăn

fx_salad chỉ gồm Food thực vật nhưng có "Nước mắm" (cá) bị bỏ qua vì thiếu lượng; fx_spinach có "Nước tương" (đậu nành); fx_tomato_soup có "Hạt nêm" chưa rõ thành phần.

```json
{
  "id": "TC24",
  "input": {"vegan_user": "u_vegan", "soy_user": "u_soy", "allergic_user": "u_peanut", "plain_user": "u_ord"},
  "expected": {"vegan_salad": "rejected", "vegan_salad_detail": "skipped_seasoning",
               "soy_spinach": "rejected", "soy_spinach_reason": "allergen_match",
               "allergic_soup": "requires_review", "allergic_soup_detail": "seasoning_allergen_unknown",
               "plain_soup": "eligible_in_model",
               "uncounted": {"fx_tofu_tomato": ["Muối"], "fx_menu_ord": ["Muối", "Nước mắm", "Nước tương"]},
               "no_seasoning_food": true, "no_seasoning_in_prepare": true},
  "rules": ["R01", "R03", "R05", "R02", "R06"],
  "actual_result": {
    "status": "PASS",
    "run_on": "2026-12-19",
    "command": "python tests/update_case_results.py",
    "observed": {
      "vegan_salad": "rejected",
      "vegan_salad_details": ["skipped_seasoning"],
      "soy_spinach": "rejected",
      "soy_spinach_reasons": ["allergen_match"],
      "allergic_soup": "requires_review",
      "allergic_soup_details": ["seasoning_allergen_unknown"],
      "plain_soup": "eligible_in_model",
      "uncounted": {"fx_tofu_tomato": ["Muối"], "fx_menu_ord": ["Muối", "Nước mắm", "Nước tương"]},
      "no_seasoning_food": true,
      "no_seasoning_in_prepare": true
    }
  }
}
```
