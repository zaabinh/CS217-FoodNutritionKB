"""Hồ sơ dùng để đánh giá: 30 ca cố định (cases.json) và các hồ sơ ngẫu nhiên sinh theo hạt giống."""
from __future__ import annotations

import json
import random
from pathlib import Path

from judge import OVERWEIGHT

CASES = Path(__file__).resolve().parent / "cases.json"
SEED, RANDOM_PROFILES = 2026, 300
HEIGHT = {"male": (168, 6), "female": (156, 5.5)}       # cm: trung bình, độ lệch chuẩn
GOALS = ("none", "build_muscle", "prefer_fiber", "prefer_calcium", "prefer_low_fat")


def fixed_cases() -> dict[str, dict]:
    return {c["id"]: c["profile"] for c in json.loads(CASES.read_text(encoding="utf-8"))["cases"]}


def _pick(rnd: random.Random, weights: dict):
    return rnd.choices(list(weights), list(weights.values()))[0]


def random_profile(rnd: random.Random, choices: dict) -> dict:
    """Một người trưởng thành đã khai báo đủ. Mục tiêu cân nặng luôn hợp với BMI, nên hồ sơ nào cũng phải có thực đơn."""
    sex = rnd.choice(["male", "female"])
    height = round(rnd.gauss(*HEIGHT[sex]))
    bmi = min(max(rnd.gauss(22.5, 3), 16.5), 33)
    weight = round(bmi * (height / 100) ** 2, 1)
    foods = rnd.sample(choices["foods"], 7)
    avoid = rnd.randint(0, 3)
    profile = {"age": rnd.randint(18, 75), "sex": sex, "activity": _pick(rnd, {"low": 45, "moderate": 35, "high": 20}),
               "diet": _pick(rnd, {"ordinary": 70, "vegetarian": 15, "vegan": 15}),
               "allergies": rnd.sample(choices["allergies"], _pick(rnd, {0: 50, 1: 30, 2: 15, 3: 5})),
               "avoid": foods[:avoid], "likes": foods[3:5], "dislikes": foods[5:]}
    if rnd.random() < .2:                               # không nhập số đo thì không đặt mục tiêu cân nặng
        return {**profile, "goal": rnd.choice(GOALS)}
    by_weight = "lose_weight" if weight / (height / 100) ** 2 >= OVERWEIGHT else "gain_weight"
    return {**profile, "weight_kg": weight, "height_cm": height, "goal": rnd.choice((*GOALS, by_weight, by_weight))}


def random_profiles(choices: dict, count: int = RANDOM_PROFILES, seed: int = SEED) -> dict[str, dict]:
    """``choices``: thực phẩm và dị nguyên để bốc, xem ``Judge.choices``."""
    rnd = random.Random(seed)
    return {f"ngau_nhien_{i:03d}": random_profile(rnd, choices) for i in range(1, count + 1)}
