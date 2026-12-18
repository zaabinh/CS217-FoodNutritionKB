# Test cases

Các ca dưới đây bao phủ truy vấn, R01–R20, thiếu dữ liệu, bối cảnh ăn và ngoại lệ. Mã TC01–TC14 giữ nguyên mục đích của bộ cũ, chỉ đổi sang ID và số liệu của lần xây lại theo `data/pipeline.md`; TC15–TC24 bổ sung theo mục 9.2. `input` là đầu vào; `expected` là kết quả cần đạt; `rules` là các luật liên quan; `actual_result` do chương trình ghi.

**Trạng thái chung: đã thực thi ngày 2026-12-19 — 18/18 PASS.** `actual_result` do `python tests/update_case_results.py` ghi tự động từ kết quả chương trình, không chép tay; `python -m unittest discover -s tests` chạy lại cùng các ca này.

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
