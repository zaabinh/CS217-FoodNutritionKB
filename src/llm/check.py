"""Đối chiếu lời AI viết với dữ kiện của engine trước khi cho người dùng thấy.

Mỗi câu phải ghi nó dựa trên dữ kiện nào. Một câu bị loại khi có tên món, thực phẩm, chất, con số
hoặc so sánh không có trong các dữ kiện đó, khi gán thực phẩm cho nhầm chất, khi nói ngược về chất
gây hại, hoặc khi nói chuyện sức khỏe ngoài phạm vi. Cả bài bị loại khi bỏ sót một dữ kiện bắt buộc.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from functools import lru_cache
from unicodedata import normalize

from services.brief import Brief, Fact

# cụm từ thường ngày trùng với tên thực phẩm
_EVERYDAY = re.compile(r"cơ bắp|cá nhân|cam kết|mục tiêu|chỉ tiêu|tiêu (?:chí|chuẩn|thụ|hao)|(?:nguyên|quy) tắc"
                       r"|con (?:trai|đường)|nhãn (?:mác|hiệu|sản phẩm)")


def _words(pattern: str) -> re.Pattern:
    return re.compile(rf"(?<!\w)(?:{pattern})(?!\w)")


# các hướng so sánh loại trừ nhau; câu viết lại không được nêu hướng mà dữ kiện không nói
_NOT_LACKING = _words(r"không (?:bị |hề )?(?:thiếu|vượt|thừa|dư)")
_OTHER_SENSES = _words(r"đu đủ|(?:hỗn|kết|tổng|trường|phối) hợp")
_DIRECTION = {
    "cao hơn": _words(r"cao hơn|nhiều hơn|vượt|dư|thừa"),
    "thấp hơn": _words(r"thấp hơn|ít hơn|thiếu|(?:chưa|không) (?:đầy )?đủ|chưa đạt|chưa tới"),
    "nằm trong, đủ": _words(r"nằm trong|trong (?:khoảng|mức|ngưỡng)|(?<!chưa )(?<!không )(?<!đầy )đủ|đúng mức|vừa đúng"),
}
_SUITS = _words(r"(?<!không )(?<!chưa )phù hợp|(?<!không )(?<!chưa )(?<!phù )hợp|ăn được|dùng được")
_UNSUITED = _words(r"(?:không|chưa) (?:phù )?hợp|cần xem lại")
_OUTSIDE = _words(
    r"bệnh|thuốc|chữa|điều trị|vitamin|khoáng chất|omega|cholesterol|tim mạch|huyết áp|tiểu đường|đường huyết|miễn dịch|đề kháng"
    r"|tiêu hóa|ung thư|chuyển hóa|đốt mỡ|giải độc|thải độc|bác sĩ|sức khỏe|khỏe mạnh|lành mạnh|bổ dưỡng|tốt cho|hiệu quả"
    r"|an toàn|(?:đảm bảo|bảo đảm)(?= không)|cam đoan|chắc chắn|tuyệt đối|gấp (?:đôi|ba|rưỡi)|một nửa|phân nửa|mươi|trăm|nghìn|ngàn")
_LEAK = re.compile(r"\b(?:R\d\d|[a-z]+_[a-z_\d]+)\b|https?:|[*#`]|dữ kiện", re.IGNORECASE)
_PLANTS = re.compile(r"\b(rau(?: củ)?)(?:,| và| cùng(?: với)?| với| lẫn) (trái cây)\b", re.IGNORECASE)
_HOLDS = _words(r"(?:món(?: này| ăn)?|thực đơn|bữa ăn)(?: \w+){0,2} có")          # chỉ nói "có", không gán cho chất nào
_DENY = r"(?:không|chẳng|tránh|loại|bỏ|né|vắng|khỏi)"


@dataclass(frozen=True)
class Line:
    """Một câu của lời giải thích và mã các dữ kiện nó dựa vào."""

    text: str
    facts: tuple


@dataclass
class Report:
    problems: dict = field(default_factory=dict)        # số thứ tự câu -> các lỗi
    missing: list = field(default_factory=list)         # dữ kiện bắt buộc bị bỏ sót
    names: int = 0                                      # số tên món, thực phẩm, chất đã đối chiếu

    @property
    def ok(self) -> bool:
        return not self.problems and not self.missing

    def messages(self) -> list[str]:
        return [f"Câu {i + 1}: {p}" for i, found in sorted(self.problems.items()) for p in found] + [
            f"Chưa nhắc tới: {text}" for text in self.missing]


# ----- đọc chữ ---------------------------------------------------------------------------
def tidy(text: str) -> str:
    return " ".join(normalize("NFC", text).split())


@lru_cache(maxsize=8)
def _names_pattern(vocabulary: tuple) -> re.Pattern:
    longest_first = sorted((re.escape(tidy(v).lower()) for v in vocabulary), key=len, reverse=True)
    return re.compile(r"(?<!\w)(?:" + "|".join(longest_first) + r")(?!\w)")


def names(text: str, vocabulary: tuple) -> list[str]:
    """Tên món, thực phẩm, dị nguyên, chất dinh dưỡng xuất hiện trong câu; ưu tiên tên dài."""
    return _names_pattern(vocabulary).findall(_EVERYDAY.sub(" ", tidy(text).lower()))


def _directions(text: str) -> set[str]:
    text = _OTHER_SENSES.sub(" ", _NOT_LACKING.sub("nằm trong", text.lower()))
    return {name for name, pattern in _DIRECTION.items() if pattern.search(text)}


def _suits(text: str) -> set[bool]:
    text = _OTHER_SENSES.sub(" ", text.lower())
    return {value for value, pattern in ((True, _SUITS), (False, _UNSUITED)) if pattern.search(text)}


# ----- từng câu ----------------------------------------------------------------------------
def _says(text: str, owner: str) -> bool:
    return bool(_words(owner).search(text))


@dataclass(frozen=True)
class _Piece:
    """Một mệnh đề và phần dữ kiện được phép dùng cho nó."""

    text: str
    source: str                     # gồm cả tên món
    foods: str                      # nơi tên thực phẩm được phép lấy từ đó
    dishes: tuple                   # tên món nhắc tới trong mệnh đề


def _hide_dishes(text: str, dishes: list[str]) -> str:
    """Thay tên món bằng ký hiệu: món 'Đậu lăng, khoai tây và cà rốt' không có nghĩa là cà rốt cho nhiều đạm."""
    for i, dish in enumerate(dishes):
        text = re.sub(rf"(?<!\w){re.escape(dish)}(?!\w)", f"⟦{i}⟧", text, flags=re.IGNORECASE)
    return text


def _pieces(line: str, cited: list[Fact], dishes: tuple) -> list[_Piece]:
    """Tách câu thành các mệnh đề, mỗi mệnh đề chỉ được so với dữ kiện về đúng chất hoặc bữa nó nói tới.

    'Tôm cho bạn đạm, cơm cho bột đường' nói về hai chất; nếu chỉ so cả câu với cả dữ kiện thì tráo
    tôm với cơm vẫn lọt. Mệnh đề chưa nêu chất hay bữa nào, như 'tôm' trong 'tôm và cá cho bạn đạm',
    được so với chất đứng ngay trước và ngay sau nó.
    """
    every = " ".join(f.full for f in cited).lower()
    known = sorted((d.lower() for d in dishes if d.lower() in every), key=len, reverse=True)
    owned, shared = [f for f in cited if f.owner], [f for f in cited if not f.owner]
    text = _PLANTS.sub(r"\1 \2", _hide_dishes(line, known))               # 'rau củ và trái cây' là một cụm, không tách
    pieces = [p for p in re.split(r"[,;:]|[.!?]\s|\s(?:và|còn|trong khi)\s", text) if p.strip()]
    found = [[f for f in owned if _says(p.lower().replace("buổi ", "bữa "), f.owner)] for p in pieces]
    out = []
    for i, piece in enumerate(pieces):
        before, after = next((x for x in reversed(found[:i]) if x), []), next((x for x in found[i + 1:] if x), [])
        about = found[i] or ([] if _HOLDS.search(piece.lower()) else [*before, *after]) or owned
        source = " ".join(f.full for f in [*shared, *about])
        strict = bool(about) and all(f.dishes for f in about)
        foods = " ".join([_hide_dishes(" ".join(f.text for f in shared), known), *(f.text for f in about)]) if strict else source
        out.append(_Piece(piece, source, foods, tuple(known[int(n)] for n in re.findall(r"⟦(\d+)⟧", piece))))
    return out


def _wrong_figures(line: str, source: str) -> list[str]:
    known = re.findall(r"\d+", source)
    return [f"con số {x} không có trong dữ kiện đã dẫn" for x in dict.fromkeys(re.findall(r"\d+", line)) if x not in known]


def _wrong_names(piece: _Piece, vocabulary: tuple) -> list[str]:
    said = [(dish, piece.source) for dish in piece.dishes] + [(name, piece.foods) for name in names(piece.text, vocabulary)]
    return [f"“{name}” không có trong dữ kiện đã dẫn" for name, source in dict.fromkeys(said)
            if not re.search(rf"(?<!\w){re.escape(name)}(?!\w)", tidy(source).lower())]


def _flipped(line: str, cited: list[Fact]) -> list[str]:
    """Nói 'có' thành 'không' hoặc ngược lại về chất gây hại là lỗi nguy hiểm nhất."""
    out, text = [], line.lower()
    for name in {n.lower() for f in cited for n in f.absent}:
        word = rf"(?<!\w){re.escape(name)}(?!\w)"
        if re.search(word, text) and not re.search(rf"{_DENY}[^.;]{{0,80}}?{word}|{word}[^.,;]{{0,20}}(?:bị|được) (?:bỏ|loại)", text):
            out.append(f"dữ kiện nói không có {name}, câu này không nói rõ là không có")
    for name in {n.lower() for f in cited for n in f.present}:
        if re.search(rf"(?:không|chẳng)(?: hề)? (?:có|chứa|dùng)[^,.;]*?(?<!\w){re.escape(name)}(?!\w)", text):
            out.append(f"dữ kiện nói có {name}, câu này lại nói không có")
    return out


def line_problems(line: Line, brief: Brief) -> list[str]:
    known = {f.id: f for f in brief.facts}
    if unknown := [x for x in line.facts if x not in known]:
        return [f"dẫn mã dữ kiện không tồn tại: {', '.join(unknown)}"]
    if not line.facts:
        return ["không ghi dựa trên dữ kiện nào"]
    cited = [known[x] for x in line.facts]
    out = []
    for piece in _pieces(line.text, cited, brief.dishes):
        out += _wrong_figures(re.sub(r"⟦\d+⟧", "", piece.text), piece.source) + _wrong_names(piece, brief.vocabulary)
        if extra := _directions(piece.text) - _directions(piece.source):
            out.append(f"so sánh “{'; '.join(sorted(extra))}” không có trong dữ kiện đã dẫn")
    source = " ".join(f.full for f in cited)
    if (claim := _suits(line.text)) and (fact := _suits(source)) and not claim & fact:
        out.append("nói ngược về việc món có hợp với người dùng hay không")
    if found := {m.group(0) for m in _OUTSIDE.finditer(line.text.lower())} - {m.group(0) for m in _OUTSIDE.finditer(source.lower())}:
        out.append(f"nói ngoài phạm vi: {', '.join(sorted(found))}")
    if _LEAK.search(line.text):
        out.append("lộ mã nội bộ hoặc ký hiệu định dạng")
    return list(dict.fromkeys(out + _flipped(line.text, cited)))


def check(lines: list[Line], brief: Brief) -> Report:
    report = Report()
    for i, line in enumerate(lines):
        if found := line_problems(line, brief):
            report.problems[i] = found
        report.names += len(names(line.text, brief.vocabulary))
    said = {x for line in lines for x in line.facts}
    report.missing = [f.text for f in brief.facts if f.must and f.id not in said]
    return report
