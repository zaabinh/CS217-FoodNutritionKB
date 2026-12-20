"""Vẽ đĩa ăn từ chính nguyên liệu và số gam của món.

Dataset không có ảnh nên mỗi món được minh họa bằng SVG: phần của từng nguyên liệu trên
đĩa tỷ lệ với khối lượng, hình dạng và màu chọn theo tên (cà rốt là khoanh cam, tôm là
hình cong hồng...). Nguyên liệu lạ dùng hình chung của nhóm, nên món mới tự có hình.
Món canh và cháo vẽ thành tô: nguyên liệu nổi trên mặt nước thay vì chia phần. Đồ uống vẽ thành ly.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass
from urllib.parse import quote

CENTER, WELL = 100, 76
MOST_PIECES, MOST_DROPS = 6, 2          # món nhiều nguyên liệu chỉ vẽ những thứ nhiều nhất cho dễ nhìn


@dataclass(frozen=True)
class Look:
    form: str
    main: str
    light: str
    dark: str


# Từ khóa trong tên (chữ thường) -> hình. Dòng đứng trước được ưu tiên, nên tên dài đặt trước tên ngắn nằm trong nó.
BY_NAME = [
    (("bánh flan",), Look("cube", "#F4C95D", "#FFE6A3", "#9A5A1E")),
    (("bánh ốc quế",), Look("wedge", "#D9A05B", "#F0C995", "#A87135")),
    (("kem cacao",), Look("coin", "#8A5A3C", "#B5835F", "#633C25")),
    (("kem đậu xanh",), Look("coin", "#DDE3A0", "#F2F5CC", "#B4BC6C")),
    (("kem vani",), Look("coin", "#FFF1C9", "#FFFBEC", "#E2CE98")),
    (("xôi gấc",), Look("grain", "#F0623A", "#FF8E66", "#C8441F")),
    (("xôi nếp cẩm",), Look("grain", "#6B3F63", "#93628A", "#472541")),
    (("quẩy",), Look("slice", "#E0A752", "#F7D494", "#B27C2E")),
    (("trân châu",), Look("bean", "#4B332B", "#80604F", "#2C1C17")),
    (("chả quế", "chả heo", "giò ", "mọc heo"), Look("coin", "#F3D3B8", "#FBE8D8", "#D8AC88")),
    (("pa tê",), Look("cube", "#B57A5C", "#D6A184", "#8C5840")),
    (("xúc xích", "lạp xưởng", "xá xíu", "dồi heo"), Look("coin", "#C9483B", "#EE8A78", "#982E25")),
    (("nem rán", "chả lá lốt"), Look("slice", "#C98A3E", "#E9B872", "#975F22")),
    (("huyết",), Look("cube", "#7A2E2A", "#A2534C", "#561C1A")),
    (("ốc ", "hến", "trai", "sò điệp"), Look("coin", "#E9D9C6", "#FBF3E8", "#BFA88C")),
    (("mộc nhĩ", "rong biển"), Look("leaf", "#4A3B35", "#75625A", "#2E2420")),
    (("dưa cải", "dưa bắp cải"), Look("leaf", "#C9C455", "#E6E291", "#98932F")),
    (("diếp cá", "cải bó xôi", "cải ngồng", "rau "), Look("leaf", "#4FA64B", "#8DD07F", "#2E7A33")),
    (("bắp chuối",), Look("leaf", "#C9799A", "#E9B3C8", "#97496B")),
    (("đậu bắp", "khổ qua", "mướp", "bí ngòi", "bầu", "su hào"), Look("coin", "#7DBB57", "#D6EDB8", "#4C8A34")),
    (("đậu cô ve", "đậu đũa", "măng tây"), Look("leaf", "#6DB04F", "#A9DB86", "#437E2E")),
    (("bột mì", "bột chiên", "bột tẩm", "bột bắp", "bột năng"), Look("crumb", "#E7B765", "#F6D79B", "#C08F3C")),
    (("đậu phộng", "lạc rang", "hạt điều", "hạnh nhân", "óc chó"), Look("bean", "#C98A4B", "#E2AE73", "#9A6230")),
    (("đậu hũ", "đậu phụ"), Look("cube", "#FBF1D6", "#FFFBEF", "#E3CF9F")),
    (("đậu lăng",), Look("bean", "#B5652F", "#D08A52", "#8A4720")),
    (("đậu gà",), Look("bean", "#E8C27A", "#F6DCA6", "#C49A4E")),
    (("đậu đen",), Look("bean", "#4A3440", "#6E5362", "#2E1F28")),
    (("đậu",), Look("bean", "#8DBB54", "#B4D884", "#668F34")),
    (("trứng",), Look("egg", "#FFFFFF", "#FFC629", "#E8E2D2")),
    (("tôm", "tép"), Look("shrimp", "#FF8B6A", "#FFC3AE", "#E5603D")),
    (("cua", "ghẹ"), Look("crumb", "#F27A45", "#FFB08A", "#CF5722")),
    (("mực", "nghêu"), Look("coin", "#FFF3EA", "#F1D3C6", "#DDB3A2")),
    (("lươn",), Look("slice", "#8C6A4A", "#C39A72", "#5F452D")),
    (("giò lụa",), Look("coin", "#F3D3B8", "#FBE8D8", "#D8AC88")),
    (("cá",), Look("slice", "#F7A58B", "#FFD0BF", "#DB7C60")),
    (("bò xay", "thịt xay", "heo xay"), Look("crumb", "#8A4B32", "#AD6B4C", "#653220")),
    (("bò",), Look("slice", "#9A5238", "#BF7556", "#713621")),
    (("heo", "ba rọi"), Look("slice", "#D98E76", "#F2BBA8", "#B4654D")),
    (("gà", "vịt"), Look("slice", "#E9B06F", "#F8D5A2", "#B97B3B")),
    (("khoai lang",), Look("cube", "#F08A3C", "#FFB273", "#C96A22")),
    (("khoai mỡ", "khoai môn"), Look("cube", "#B79AD1", "#DCC8EC", "#8E6DAE")),
    (("khoai", "sa kê", "củ dong", "củ từ"), Look("cube", "#F2D479", "#FBE9AE", "#D1AC45")),
    (("bánh mì",), Look("cube", "#C98E50", "#E8BC87", "#9A6530")),
    (("bún", "phở", "mì", "miến", "bánh đa", "giá đỗ", "nui"), Look("noodle", "#F8F0DC", "#FFFFFF", "#DCCFA9")),
    (("bánh tráng", "hoành thánh"), Look("slice", "#FBF2DA", "#FFFDF3", "#E0CC9C")),
    (("hạt sen",), Look("bean", "#F6E7C1", "#FFF6DE", "#D9C086")),
    (("yến mạch", "cháo"), Look("grain", "#E9D5AE", "#F7EACB", "#CBB07A")),
    (("gạo lứt",), Look("grain", "#C99C74", "#DFBB98", "#A37750")),
    (("cơm", "gạo", "xôi"), Look("grain", "#FBF7EA", "#FFFFFF", "#DDD5BC")),
    (("bông cải trắng",), Look("floret", "#F7F0DC", "#FFFFFF", "#D9CDA8")),
    (("bông cải", "súp lơ"), Look("floret", "#3E9B45", "#6CC36B", "#24702F")),
    (("cà rốt",), Look("coin", "#FF8A2B", "#FFB168", "#DB6A10")),
    (("cà chua",), Look("wedge", "#EF4136", "#FF8A78", "#C12A22")),
    (("ớt chuông vàng",), Look("wedge", "#FFC227", "#FFE08A", "#D99A0B")),
    (("ớt chuông xanh",), Look("wedge", "#58A945", "#A4DA8C", "#357E26")),
    (("ớt chuông",), Look("wedge", "#E23B2E", "#FF8B7B", "#B12218")),
    (("bí đỏ",), Look("cube", "#FF9B2F", "#FFC57D", "#DB7712")),
    (("cà tím",), Look("coin", "#6B3F8C", "#E9DDC4", "#472561")),
    (("củ cải", "củ sen", "măng", "củ kiệu"), Look("coin", "#FBF6E6", "#EFE3C2", "#D8C898")),
    (("hành tây",), Look("coin", "#F4E4F1", "#FFFFFF", "#CDA6C6")),
    (("khế",), Look("citrus", "#C5D645", "#E9F1A5", "#97A820")),
    (("thanh long",), Look("coin", "#FFFFFF", "#F3F1F4", "#E0417E")),
    (("kiwi",), Look("citrus", "#8CB83A", "#D3E79A", "#6A5230")),
    (("dâu tây",), Look("wedge", "#E8384A", "#FF8F99", "#B81F33")),
    (("chôm chôm", "vải", "nhãn", "măng cụt"), Look("bean", "#F8EEE6", "#FFFFFF", "#C2453F")),
    (("mít",), Look("bean", "#F7C32E", "#FFE187", "#CF9A0C")),
    (("lê",), Look("wedge", "#D5DE7A", "#F7F8DC", "#A4AE45")),
    (("thơm (dứa)", "dứa ta"), Look("wedge", "#FFD23B", "#FFEB9C", "#E0AC10")),
    (("nho",), Look("bean", "#7B4B8F", "#B085C2", "#532C66")),
    (("bắp tươi", "bắp nếp", "bắp non"), Look("bean", "#FFCF3A", "#FFE88F", "#E0A90F")),
    (("dưa leo", "dưa chuột", "bí xanh", "bí đao"), Look("coin", "#CBEBA0", "#EAF8D3", "#4E9A3E")),
    (("bắp cải", "cải thảo", "xà lách"), Look("leaf", "#B6DC84", "#DDF1BF", "#7FB04A")),
    (("nấm",), Look("coin", "#D9BFA0", "#F0E0CC", "#A98863")),
    (("táo",), Look("wedge", "#E2453F", "#FFF3D0", "#B32B2B")),
    (("chuối",), Look("coin", "#FFE48A", "#FFF4C6", "#E5BE46")),
    (("cam", "quýt", "bưởi"), Look("citrus", "#FF9E1F", "#FFC871", "#E07F00")),
    (("xoài",), Look("cube", "#FFB81F", "#FFD774", "#E0950A")),
    (("đu đủ",), Look("cube", "#FF7A45", "#FFA981", "#DC5520")),
    (("bơ quả", "trái bơ"), Look("wedge", "#4F8A3A", "#DDEB9A", "#35652A")),
    (("dưa hấu",), Look("wedge", "#2F8F4E", "#FF6B6B", "#1F6A38")),
    (("sữa chua",), Look("pool", "#FFFFFF", "#FFFFFF", "#DCE6EC")),
    (("phô mai",), Look("cube", "#FFC23D", "#FFDE8E", "#E09F14")),
    (("sữa",), Look("milk", "#FFFFFF", "#FFFFFF", "#DCE6EC")),
]
BY_GROUP = {
    "group_starch": Look("grain", "#F5E9C8", "#FFF9E6", "#D6C48F"),
    "group_protein": Look("slice", "#C77E55", "#E5AC88", "#96552F"),
    "group_vegetables": Look("leaf", "#4FA64B", "#8DD07F", "#2E7A33"),
    "group_fruits": Look("coin", "#FFA63D", "#FFD08F", "#DD7E12"),
    "group_dairy": Look("pool", "#FFFFFF", "#FFFFFF", "#DCE6EC"),
    "group_fats_oils": Look("drop", "#F3C53A", "#FFE89A", "#CE9B12"),
    "group_condiments": Look("drop", "#7A4A2A", "#A9744E", "#55311A"),
}
DEFAULT = Look("coin", "#C9D6B8", "#E6EEDB", "#97A97F")


def look_of(name: str, group: str) -> Look:
    if group in ("group_fats_oils", "group_condiments"):
        return BY_GROUP[group]
    text = name.lower()
    for words, look in BY_NAME:
        if any(w in text for w in words):
            return look
    return BY_GROUP.get(group, DEFAULT)


# ----- từng loại hình, vẽ quanh gốc (0, 0) -------------------------------------------
def _grain(k, r):
    return f'<ellipse rx="5.2" ry="2.1" fill="{r.choice((k.light, k.light, k.dark))}"/>'


def _bean(k, r):
    return f'<ellipse rx="6.4" ry="5.2" fill="{k.main}"/><ellipse cx="-1.6" cy="-1.6" rx="2.6" ry="1.7" fill="{k.light}"/>'


def _crumb(k, r):
    s = r.uniform(4.5, 7.5)
    return f'<ellipse rx="{s:.1f}" ry="{s * .78:.1f}" fill="{r.choice((k.main, k.dark, k.light))}"/>'


def _cube(k, r):
    return (f'<rect x="-11" y="-10" width="22" height="22" rx="5" fill="{k.dark}"/>'
            f'<rect x="-11" y="-12" width="22" height="20" rx="5" fill="{k.main}"/>'
            f'<rect x="-7.500" y="-9" width="11" height="4.500" rx="2.200" fill="{k.light}"/>')


def _slice(k, r):
    return (f'<rect x="-24" y="-8" width="48" height="19" rx="9.500" fill="{k.dark}"/>'
            f'<rect x="-24" y="-10" width="48" height="18" rx="9" fill="{k.main}"/>'
            f'<path d="M-15-5 l5 9 M-4-5 l5 9 M7-5 l5 9" stroke="{k.dark}" stroke-width="2.600" stroke-linecap="round" opacity=".55"/>')


def _shrimp(k, r):
    return (f'<path d="M-11 7 A13 13 0 1 1 11 8" fill="none" stroke="{k.main}" stroke-width="10" stroke-linecap="round"/>'
            f'<path d="M-9.500-4 l6 4 M-1-11 l.500 7 M8-7 l-5 5" stroke="{k.light}" stroke-width="2.400" stroke-linecap="round"/>'
            f'<path d="M11 8 l7 4 -7 4 z" fill="{k.dark}"/>')


def _egg(k, r):
    return (f'<ellipse rx="19" ry="15.500" cy="1.500" fill="{k.dark}"/><ellipse rx="19" ry="15" fill="{k.main}"/>'
            f'<circle r="8" fill="{k.light}"/><circle cx="-2.500" cy="-2.500" r="2.200" fill="#FFE38F"/>')


def _floret(k, r):
    return (f'<rect x="-3.500" y="2" width="7" height="13" rx="3" fill="#A8D67C"/>'
            f'<circle cx="-8" cy="0" r="8" fill="{k.dark}"/><circle cx="8" cy="0" r="8" fill="{k.dark}"/>'
            f'<circle cx="0" cy="-6" r="10" fill="{k.main}"/><circle cx="-4" cy="-9" r="3" fill="{k.light}"/>'
            f'<circle cx="4" cy="-5" r="2.400" fill="{k.light}"/>')


def _coin(k, r):
    return (f'<circle r="12" cy="1.500" fill="{k.dark}"/><circle r="11.500" fill="{k.main}" stroke="{k.dark}" stroke-width="1.400"/>'
            f'<circle r="6" fill="{k.light}"/>')


def _citrus(k, r):
    spokes = "".join(f'<path d="M0 0 L{12 * math.cos(a):.1f} {12 * math.sin(a):.1f}" stroke="#FFF1D6" stroke-width="1.600"/>'
                     for a in (i * math.pi / 4 for i in range(8)))
    return f'<circle r="15" fill="{k.dark}"/><circle r="12.500" fill="{k.main}" stroke="#FFF1D6" stroke-width="1.800"/>{spokes}'


def _wedge(k, r):
    return (f'<path d="M-16-3 A16 16 0 0 0 16-3 Z" fill="{k.main}" stroke="{k.main}" stroke-width="4" stroke-linejoin="round"/>'
            f'<path d="M-11-2 A11 10 0 0 0 11-2 Z" fill="{k.light}"/>')


def _leaf(k, r):
    return (f'<path d="M-17 0 C-9-14 9-14 17 0 C9 12 -9 12 -17 0Z" fill="{k.main}"/>'
            f'<path d="M-13 0 H12 M-4 0 l5-6 M-4 0 l5 5 M3 0 l4-5" stroke="{k.light}" stroke-width="1.500" stroke-linecap="round" fill="none"/>')


def _noodle(k, r):
    return (f'<path d="M-20 4 q7-14 14 0 t14 0 t12-2" fill="none" stroke="{k.dark}" stroke-width="5" stroke-linecap="round"/>'
            f'<path d="M-20 3 q7-14 14 0 t14 0 t12-2" fill="none" stroke="{k.main}" stroke-width="3.400" stroke-linecap="round"/>')


def _drop(k, r):
    return f'<circle r="{r.uniform(2, 4):.1f}" fill="{k.main}" opacity=".9"/>'


# hình: (hàm vẽ, số mảnh khi phủ kín đĩa, có lớp nền bên dưới, xoay tự do)
FORMS = {
    "grain": (_grain, 150, True, True), "bean": (_bean, 120, True, True), "crumb": (_crumb, 90, True, True),
    "cube": (_cube, 28, False, True), "slice": (_slice, 15, False, False), "shrimp": (_shrimp, 13, False, True),
    "egg": (_egg, 12, False, True), "floret": (_floret, 24, False, False), "coin": (_coin, 34, False, True),
    "citrus": (_citrus, 18, False, True), "wedge": (_wedge, 22, False, True), "leaf": (_leaf, 26, False, True),
    "noodle": (_noodle, 30, True, True),
}


def _spread(r, n, a0, a1, reach) -> list[tuple[float, float]]:
    """n điểm rải đều trong một phần hình quạt (chọn điểm xa các điểm đã có nhất)."""
    points: list[tuple[float, float]] = []
    for _ in range(n):
        tries = []
        for _ in range(10):
            a, d = r.uniform(a0, a1), reach * math.sqrt(r.random())
            tries.append((CENTER + d * math.cos(a), CENTER + d * math.sin(a)))
        points.append(max(tries, key=lambda p: min((math.dist(p, q) for q in points), default=0)))
    return points


def _sector(a0, a1, reach, color) -> str:
    if a1 - a0 > 6.2:
        return f'<circle cx="{CENTER}" cy="{CENTER}" r="{reach}" fill="{color}"/>'
    mid, push = (a0 + a1) / 2, 6
    cx, cy = CENTER + push * math.cos(mid), CENTER + push * math.sin(mid)
    x0, y0 = CENTER + reach * math.cos(a0), CENTER + reach * math.sin(a0)
    x1, y1 = CENTER + reach * math.cos(a1), CENTER + reach * math.sin(a1)
    return (f'<path d="M{cx:.1f} {cy:.1f} L{x0:.1f} {y0:.1f} A{reach} {reach} 0 {int(a1 - a0 > math.pi)} 1 {x1:.1f} {y1:.1f}Z" '
            f'fill="{color}" stroke="{color}" stroke-width="12" stroke-linejoin="round"/>')


def _pieces(r, look: Look, a0, a1, detail) -> str:
    """Một nguyên liệu trong phần đĩa của nó."""
    part = (a1 - a0) / (2 * math.pi)
    if look.form in ("pool", "milk"):
        mid = (a0 + a1) / 2
        x, y = CENTER + 34 * math.cos(mid) * (part < .9), CENTER + 34 * math.sin(mid) * (part < .9)
        return (_sector(a0, a1, 61, look.dark) + _sector(a0, a1, 57, look.main)
                + f'<path d="M{x - 15:.1f} {y:.1f} q8-13 18-3 t13 1" fill="none" stroke="{look.dark}" stroke-width="3.500" stroke-linecap="round"/>')
    draw, full, has_base, free = FORMS[look.form]
    n = max(2, round(full * part * detail))
    reach = 66 if has_base else 60
    margin = min(.16, (a1 - a0) / 6) if a1 - a0 < 6.2 else 0
    out = [_sector(a0, a1, 62, look.dark if look.form == "bean" else look.main) if has_base else _sector(a0, a1, 42, look.dark)]
    tilt = r.uniform(0, 360)
    for x, y in sorted(_spread(r, n, a0 + margin, a1 - margin, reach), key=lambda p: p[1]):
        turn = r.uniform(0, 360) if free else (tilt + r.uniform(-14, 14) if look.form == "slice" else r.uniform(-25, 25))
        out.append(f'<g transform="translate({x:.1f} {y:.1f}) rotate({turn:.0f})">{draw(look, r)}</g>')
    return "".join(out)


def image(svg: str, alt: str = "") -> str:
    """Nhúng SVG dưới dạng ảnh, vì Streamlit lọc bỏ thẻ svg trong HTML. ``alt`` phải được escape từ trước."""
    return f'<img src="data:image/svg+xml,{quote(svg, safe=" =:/,;()")}" alt="{alt}">'


def _floating(r, looks: list[tuple[Look, float]], detail: float) -> str:
    """Tô canh: mỗi nguyên liệu rải khắp mặt nước, số mảnh theo khối lượng."""
    total = sum(g ** .75 for _, g in looks) or 1
    pieces = []
    for look, grams in looks:
        draw, full, _, free = FORMS[look.form]
        for x, y in _spread(r, max(2, round(full * (.25 if look.form == "grain" else .8) * detail * grams ** .75 / total)), 0, 2 * math.pi, 58):
            pieces.append((y, f'<g transform="translate({x:.1f} {y:.1f}) rotate({r.uniform(0, 360) if free else r.uniform(-25, 25):.0f})">{draw(look, r)}</g>'))
    return "".join(svg for _, svg in sorted(pieces, key=lambda p: p[0]))


def glass_svg(ingredients) -> str:
    """Đồ uống vẽ thành ly, màu lấy theo nguyên liệu nhiều nhất có màu riêng."""
    def color(name):
        return next((look.light for words, look in BY_NAME if any(w in name.lower() for w in words)), None)

    ranked = [color(name) for name, _, _ in sorted(ingredients, key=lambda x: -x[2])]
    juice = next((c for c in ranked if c), "#E3DD8F")
    return ('<svg viewBox="0 0 200 200" width="200" height="200" xmlns="http://www.w3.org/2000/svg">'
            f'<circle cx="{CENTER}" cy="{CENTER}" r="97" fill="#FFFFFF"/><circle cx="{CENTER}" cy="{CENTER}" r="{WELL + 3}" fill="#E4F3EC"/>'
            '<ellipse cx="100" cy="156" rx="42" ry="7" fill="#14321E" opacity=".10"/>'
            '<path d="M112 98 L130 34 L146 34" fill="none" stroke="#FF8A2B" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/>'
            '<path d="M64 54 H136 L126 148 Q125 155 118 155 H82 Q75 155 74 148 Z" fill="#FFFFFF" opacity=".85"/>'
            f'<path d="M67 74 H133 L125.500 146 Q125 151 119 151 H81 Q75 151 74.500 146 Z" fill="{juice}"/>'
            '<g fill="#FFFFFF" opacity=".5"><rect x="78" y="80" width="18" height="18" rx="4" transform="rotate(-12 87 89)"/>'
            '<rect x="102" y="86" width="17" height="17" rx="4" transform="rotate(14 110 94)"/></g>'
            '<path d="M64 54 H136 L126 148 Q125 155 118 155 H82 Q75 155 74 148 Z" fill="none" stroke="#14321E" stroke-opacity=".22" stroke-width="3"/>'
            '<path d="M76 66 L82 138" stroke="#FFFFFF" stroke-width="5" stroke-linecap="round" opacity=".7"/></svg>')


def plate_svg(ingredients, seed: str, detail: float = 1.0, liquid: str | None = None) -> str:
    """``ingredients``: danh sách (tên, nhóm, số gam). Cùng ``seed`` luôn cho cùng một hình.

    ``liquid`` là màu nước dùng khi món đựng trong tô (canh, cháo); None là món bày trên đĩa.
    """
    r = random.Random(seed)
    looks = [(look_of(name, group), grams) for name, group, grams in ingredients if grams]
    solid = sorted(((k, g) for k, g in looks if k.form not in ("drop", "milk")), key=lambda x: -x[1])[:MOST_PIECES]
    drops = [k for k, _ in looks if k.form == "drop"][:MOST_DROPS]
    milk = next((k for k, _ in looks if k.form == "milk"), None)
    well, body = "#F3F8F6" if milk is None else milk.main, []
    if liquid:
        well = liquid
        body.append(_floating(r, [(k, g) for k, g in solid if k.form != "pool"], detail))
    else:
        if milk and not solid:
            body.append(_pieces(r, milk, 0, 2 * math.pi, detail))
        total = sum(g ** .75 for _, g in solid) or 1
        angle = r.uniform(0, 2 * math.pi)
        for k, g in sorted(solid, key=lambda x: x[0].form not in ("grain", "noodle", "pool")):
            width = 2 * math.pi * g ** .75 / total
            body.append(_pieces(r, k, angle, angle + width, detail))
            angle += width
    for k in drops:
        for x, y in _spread(r, round(9 * detail) + 1, 0, 2 * math.pi, 68):
            body.append(f'<g transform="translate({x:.1f} {y:.1f})">{_drop(k, r)}</g>')
    return ('<svg viewBox="0 0 200 200" width="200" height="200" xmlns="http://www.w3.org/2000/svg">'
            f'<clipPath id="well"><circle cx="{CENTER}" cy="{CENTER}" r="{WELL}"/></clipPath>'
            f'<circle cx="{CENTER}" cy="{CENTER}" r="97" fill="#FFFFFF"/>'
            f'<circle cx="{CENTER}" cy="{CENTER}" r="{WELL + 3}" fill="{well}" stroke="#14321E" stroke-opacity=".14" stroke-width="{5 if liquid else 2}"/>'
            f'<g clip-path="url(#well)">{"".join(body)}</g></svg>')
