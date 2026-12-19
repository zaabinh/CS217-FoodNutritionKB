"""Công thức và alias tự viết cho TC16, TC17, TC23 (kiểm thử bước build_dishes, không phụ thuộc website/model).

Dòng nguyên liệu đi qua `recipe_parser.parse_line` thật; alias ở đây do người viết test đặt, không lấy từ
curation/ (dữ liệu giao) và không được nhập vào KB giao.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from recipe_parser import parse_line  # noqa: E402

_PLANT = ["diet_ordinary", "diet_vegetarian", "diet_vegan"]


def _alias(role, match, code=None, edible=True, allergens=(), diets=_PLANT, candidates=(), brand=False):
    return {"role": role, "match": match, "code": code, "candidates": list(candidates), "edible_as_listed": edible,
            "multi": False, "brand_product": brand, "allergen_ids": list(allergens), "allergen_status": "complete",
            "diet_compatible": list(diets), "diet_status": "complete", "evidence": "fixture", "confidence": 1.0}


ALIASES = {
    "đậu phụ": _alias("required", "exact", "3025", allergens=["allergen_soy"]),
    "cà chua": _alias("required", "exact", "4005"),
    "hành tím": _alias("required", "not_in_sot02"),
    "đậu hũ chiên": _alias("required", "state_mismatch", candidates=["3025"], allergens=["allergen_soy"]),
    "thịt lợn nạc": _alias("required", "exact", "7017", diets=["diet_ordinary"]),
    "gạo": _alias("required", "exact", "1004"),
    "vừng": _alias("required", "exact", "3020"),
    "dầu ăn": _alias("required", "exact", "6002"),
    "sữa tươi": _alias("required", "exact", "10001", allergens=["allergen_milk"],
                       diets=["diet_ordinary", "diet_vegetarian"]),
    "muối": _alias("seasoning", "not_in_sot02"),
    "nước mắm": _alias("seasoning", "not_in_sot02", diets=["diet_ordinary"]),
    "đường kính": _alias("sugar_context", "exact", "12014"),
    "đường": _alias("sugar_context", "exact", "12014"),
}
# Hệ số giả lập (nguồn source_synthetic) chỉ để kiểm logic hạng B; dữ liệu giao không có hệ số nào.
CONVERSIONS = {
    "6002|m": {"g_per_unit": 4.5, "source_id": "source_synthetic", "state": "liquid", "approved": "fixture"},
    "10001|ml": {"g_per_unit": 1.03, "source_id": "source_synthetic", "state": "fresh", "approved": "fixture"},
}


def make_recipe(name, servings, lines, steps=(), url=None):
    """Bản ghi giống build/recipes.jsonl từ các dòng nguyên liệu thô."""
    return {"url": url or f"fixture://{name}", "canonical": url or f"fixture://{name}", "name": name,
            "servings": servings, "problems": [] if servings else ["unknown_servings"],
            "ingredients": [{"pos": i, "kind": "line", **parse_line(t)} for i, t in enumerate(lines)],
            "steps": {"thuchien": list(steps)}}


def sot02_foods():
    """Các mã SOT02 thật trong tests/fixtures/sot02_subset.json (thêm mã cần cho TC17)."""
    return json.loads((ROOT / "tests" / "fixtures" / "archive" / "smiling_regression.json").read_text(encoding="utf-8"))["foods"]
