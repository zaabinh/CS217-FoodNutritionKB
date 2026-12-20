"""Nhu cầu dinh dưỡng theo người/ngày cho người trưởng thành khỏe mạnh (pipeline mục 6.4).

Hàm thuần, không đọc CSTT. Tham chiếu DRI Mỹ/Canada (Health Canada), chưa hiệu chỉnh
cho dân số Việt Nam; không dùng cho thai kỳ, cho con bú hay điều trị.

- Protein RDA: 0,80 g/kg/ngày × cân nặng (≥ 19 tuổi)           [source_hc_macro]
- Canxi RDA: 1000 mg (19–50 tuổi; nam 51–70), 1200 mg (nữ 51–70; mọi người ≥ 71)  [source_hc_elements]
- AMDR: protein 10–35 %, carbohydrate 45–65 %, lipid 20–35 % năng lượng; g/ngày = tỷ lệ × kcal / (4, 4, 9)

Mỗi chỉ số trả về độc lập: thiếu dữ liệu thì value=None kèm lý do, không đoán.
"""
from __future__ import annotations

MIN_AGE = 19
AMDR = {  # mã -> (nutrient_id, cận dưới, cận trên, kcal/g)
    "protein_amdr_g": ("nutrient_protein", 0.10, 0.35, 4),
    "carbohydrate_amdr_g": ("nutrient_carbohydrate", 0.45, 0.65, 4),
    "lipid_amdr_g": ("nutrient_lipid", 0.20, 0.35, 9),
}


def _result(code, nutrient, unit, source, method, value=None, low=None, high=None, reason=None):
    status = "known" if (value is not None or (low is not None and high is not None)) else "unknown"
    return {"code": code, "nutrient": nutrient, "unit": unit, "value": value, "low": low, "high": high,
            "source_id": source, "method": method, "status": status, "reason": reason}


def calcium_rda_mg(age, sex):
    """Canxi RDA (mg/ngày) theo tuổi và giới; None nếu ngoài phạm vi hoặc giới chưa rõ ở nhóm 51–70."""
    if age is None or age < MIN_AGE:
        return None
    if age <= 50:
        return 1000
    if age <= 70:
        return {"male": 1000, "female": 1200}.get(sex)
    return 1200


def derive_nutrition_needs(profile: dict, energy_target: float | None) -> dict:
    """Trả {mã: kết quả} cho protein RDA, canxi RDA và ba khoảng AMDR.

    profile: dict có age (năm), sex, weight_kg (kg). energy_target: kcal/ngày hoặc None.
    """
    age, sex, weight = profile.get("age"), profile.get("sex"), profile.get("weight_kg")
    adult = age is not None and age >= MIN_AGE
    out = {}
    if not adult:
        reason = "ngoài phạm vi: cần tuổi ≥ 19"
        out["protein_rda_g"] = _result("protein_rda_g", "nutrient_protein", "g/ngày", "source_hc_macro", "rda_per_kg",
                                       reason=reason)
    elif weight is None:
        out["protein_rda_g"] = _result("protein_rda_g", "nutrient_protein", "g/ngày", "source_hc_macro", "rda_per_kg",
                                       reason="thiếu weight_kg")
    else:
        out["protein_rda_g"] = _result("protein_rda_g", "nutrient_protein", "g/ngày", "source_hc_macro", "rda_per_kg",
                                       value=0.80 * weight)
    ca = calcium_rda_mg(age, sex)
    out["calcium_rda_mg"] = _result("calcium_rda_mg", "nutrient_calcium", "mg/ngày", "source_hc_elements", "rda_table",
                                    value=ca, reason=None if ca is not None else
                                    ("ngoài phạm vi: cần tuổi ≥ 19" if not adult else "giới chưa rõ cho nhóm 51–70 tuổi"))
    for code, (nutrient, lo, hi, kcal_per_g) in AMDR.items():
        if not adult or not energy_target:
            out[code] = _result(code, nutrient, "g/ngày", "source_hc_macro", "amdr",
                                reason="ngoài phạm vi: cần tuổi ≥ 19" if not adult else "thiếu energy_target")
        else:
            out[code] = _result(code, nutrient, "g/ngày", "source_hc_macro", "amdr",
                                low=lo * energy_target / kcal_per_g, high=hi * energy_target / kcal_per_g)
    return out
