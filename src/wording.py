"""Cách viết số và tên cho người dùng phổ thông."""
from __future__ import annotations

import re
from html import escape as esc
from unicodedata import combining, normalize

NUTRIENT = {"energy": "Năng lượng", "protein": "Đạm", "lipid": "Chất béo", "carbohydrate": "Bột đường",
            "fiber": "Chất xơ", "calcium": "Canxi"}
# tên theo bảng USDA trong CSTT -> tên thường dùng
_PLAIN = (("Carbohydrate (by difference)", "bột đường"), ("Lipid tổng", "chất béo"), ("Chất xơ tổng", "chất xơ"),
          ("Protein", "đạm"), ("Canxi", "canxi"), ("Năng lượng", "năng lượng"))


def num(value: float | None, digits: int = 0) -> str:
    """2876.8 -> '2.877'; 184.07 với digits=1 -> '184,1'."""
    if value is None:
        return "chưa có số liệu"
    text = f"{value:,.{digits}f}"
    return text.translate(str.maketrans(",.", ".,"))


def percent(ratio: float) -> str:
    return f"{ratio * 100:.0f}%"


def portion(value: float, dish: str = "") -> str:
    return f"{str(value).replace('.', ',')} {'chén' if dish == 'Cơm trắng' else 'phần'}"


def short(name: str) -> str:
    """Bỏ phần mô tả sau dấu phẩy: 'Ức gà, bỏ da, nướng' -> 'Ức gà'. Giữ dấu phẩy thập phân."""
    return name.split(", ")[0]


def eaten(common_name: str) -> str:
    """Tên thực phẩm khi nói về bữa ăn: 'Gạo trắng, cơm' -> 'cơm', 'Tôm' -> 'tôm'."""
    name = common_name.split(", ")[-1]
    return name[:1].lower() + name[1:]


def joined(names) -> str:
    """['tôm', 'cua', 'cá'] -> 'tôm, cua và cá'."""
    *first, last = names
    return f"{', '.join(first)} và {last}" if first else last


def plain_letters(text: str) -> str:
    """Bỏ dấu để xếp theo bảng chữ cái: 'Ớt' -> 'ot'."""
    return "".join(c for c in normalize("NFD", text.lower().replace("đ", "dz")) if not combining(c))


def plain(text: str) -> str:
    """Đổi tên chất và dấu thập phân trong câu do lớp dịch vụ sinh ra."""
    for old, new in _PLAIN:
        text = text.replace(old, new)
    return re.sub(r"(\d)\.(\d)", r"\1,\2", text)


_DETAIL = ((r"hàng male và female", "bảng Bộ Y tế, cả nam và nữ"), (r"hàng male", "bảng Bộ Y tế, nam"), (r"hàng female", "bảng Bộ Y tế, nữ"), (r"cột light", "hoạt động nhẹ"),
           (r"cột moderate", "hoạt động vừa"), (r"cột heavy", "hoạt động nặng"), (r"energy_requirement", "nhu cầu ở trên"),
           (r" (cho|\()? ?mục tiêu [a-z_]+\)?", ""))


def derivation(detail: str) -> str:
    """Cách tính do engine ghi lại, đổi mã trong CSTT thành lời."""
    for pattern, text in _DETAIL:
        detail = re.sub(pattern, text, detail)
    return plain(detail)


def sentence(text: str) -> str:
    text = text.strip().rstrip(".")
    return text[:1].upper() + text[1:] + "." if text else ""


def listing(names, limit: int = 3) -> str:
    names = list(names)
    more = f" và {len(names) - limit} món khác" if len(names) > limit else ""
    return ", ".join(names[:limit]) + more


__all__ = ["NUTRIENT", "derivation", "eaten", "esc", "joined", "listing", "num", "percent", "plain", "plain_letters", "portion", "sentence", "short"]
