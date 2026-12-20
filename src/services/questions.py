"""Đọc câu trả lời bằng chữ cho các câu hỏi lại của ``Consultation.questions``."""
from __future__ import annotations

import re

from wording import plain_letters

NO = ("", "khong", "khong co", "none", "no")
SEX = {"nam": "male", "male": "male", "nu": "female", "female": "female"}


def read_answer(options: dict, field: str, text: str) -> dict | None:
    """Phần hồ sơ cần cập nhật; None nếu người dùng chưa chắc. Ném ValueError kèm lời hướng dẫn khi không hiểu."""
    text = text.strip()
    if text == "?":
        return None
    if field in ("height_cm", "weight_kg"):
        return {field: _number(field, text)}
    if field == "sex":
        if plain_letters(text) not in SEX:
            raise ValueError("Hãy trả lời nam hoặc nữ.")
        return {"sex": SEX[plain_letters(text)]}
    if plain_letters(text) in NO:
        return {field: []}
    choices = options["allergies" if field == "allergies" else "foods"]
    known = {name: x["id"] for x in choices for name in (x["id"], x["id"].split("_", 1)[1], plain_letters(x["name"]))}
    words = [w.strip() for w in text.split(",") if w.strip()]
    found = [known.get(w) or known.get(plain_letters(w)) for w in words]
    other = [w for w, hit in zip(words, found) if hit is None]
    if other and field == "avoid":
        raise ValueError(f"Không có thực phẩm {', '.join(other)} trong dữ liệu. Xem danh sách bằng python src/consult.py --options.")
    return {field: list(dict.fromkeys(x for x in found if x)), **({"other_allergies": other} if other else {})}


def _number(field: str, text: str) -> float:
    if metres := re.fullmatch(r"(\d)\s*m\s*(\d\d)", text.lower()):        # 1m65
        return int(metres[1]) * 100 + int(metres[2])
    match = re.fullmatch(r"(\d+(?:[.,]\d+)?)\s*(?:cm|kg|m)?", text.lower())
    if not match:
        raise ValueError("Hãy nhập một con số, ví dụ " + ("165." if field == "height_cm" else "58,5."))
    value = float(match[1].replace(",", "."))
    if field == "height_cm" and value < 3:              # nhập theo mét
        value = round(value * 100, 1)
    return int(value) if value.is_integer() else value
