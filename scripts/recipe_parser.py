"""Đọc một trang công thức Món Ngon Mỗi Ngày (HTML) thành bản ghi dữ kiện (pipeline mục 3.2).

Chỉ dùng thư viện chuẩn (`html.parser`). DOM là nguồn chính cho danh sách nguyên
liệu; JSON-LD `Recipe` chỉ để đối chiếu tên, số suất và nguyên liệu. Không đọc
toàn trang vì trang có thực đơn gợi ý và năng lượng cả ngày.

Hàm chính: `parse_recipe(html, url) -> dict` và `parse_line(text) -> dict`.
Không dùng `eval`. JSON-LD hỏng thì bỏ qua và ghi `jsonld_error`.
"""
import json
import re
import unicodedata
from html import unescape
from html.parser import HTMLParser

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


class Node:
    """Phần tử DOM tối giản: tag, attrs (dict), children (Node hoặc str)."""

    def __init__(self, tag, attrs, parent=None):
        self.tag, self.attrs, self.parent, self.children = tag, attrs, parent, []

    def text(self):
        out = []
        for c in self.children:
            out.append(c if isinstance(c, str) else c.text())
        return "".join(out)

    def classes(self):
        return (self.attrs.get("class") or "").split()

    def iter(self):
        yield self
        for c in self.children:
            if isinstance(c, Node):
                yield from c.iter()

    def find_id(self, id_):
        return next((n for n in self.iter() if n.attrs.get("id") == id_), None)

    def child_elems(self, tag=None):
        return [c for c in self.children if isinstance(c, Node) and (tag is None or c.tag == tag)]


class _Builder(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("#root", {})
        self.cur = self.root

    def handle_starttag(self, tag, attrs):
        node = Node(tag, {k: (v or "") for k, v in attrs}, self.cur)
        self.cur.children.append(node)
        if tag not in VOID:
            self.cur = node

    def handle_startendtag(self, tag, attrs):
        self.cur.children.append(Node(tag, {k: (v or "") for k, v in attrs}, self.cur))

    def handle_endtag(self, tag):
        n = self.cur
        while n is not self.root and n.tag != tag:
            n = n.parent
        if n is not self.root:  # thẻ đóng lạc thì bỏ qua
            self.cur = n.parent

    def handle_data(self, data):
        self.cur.children.append(data)


def build_dom(html):
    b = _Builder()
    b.feed(html)
    b.close()
    return b.root


def norm_space(s):
    """NFC + gộp khoảng trắng (kể cả tab, NBSP)."""
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", unescape(s)).replace("\xa0", " ")).strip()


# --- Dòng nguyên liệu -------------------------------------------------------

FRACTIONS = {"½": "1/2", "¼": "1/4", "¾": "3/4", "⅓": "1/3", "⅔": "2/3"}
# Đơn vị: giữ nguyên hoa/thường vì M (muỗng canh) khác m (muỗng cà phê).
UNIT_ALIASES = {
    "g": "g", "gr": "g", "gram": "g", "gam": "g", "kg": "kg", "mg": "mg",
    "ml": "ml", "l": "l", "lít": "l", "lit": "l",
    "M": "M", "m": "m", "muỗng canh": "M", "muỗng cà phê": "m", "muỗng cafe": "m",
}
NUM = r"\d+(?:[.,]\d+)?(?:/\d+)?"
QTY_RE = re.compile(
    rf"(?P<num>{NUM})(?:\s*[-–]\s*(?P<num2>{NUM}))?\s*"
    r"(?P<unit>kg|mg|ml|gram|gam|gr|g|lít|lit|l|muỗng canh|muỗng cà phê|muỗng cafe|M|m"
    r"|quả|trái|củ|cây|nhánh|tép|lá|bó|miếng|lát|con|ổ|gói|hộp|chén|bát|cái|cọng|khúc|tai|búp|thanh|viên|ly|tô|lon|chai|hũ|bịch|túi|nắm)?"
    r"(?![A-Za-zÀ-ỹ])"
)


def to_number(s):
    """'1,5' -> 1.5, '1/2' -> 0.5. Trả None nếu không phải số hữu hạn dương."""
    s = s.replace(",", ".")
    try:
        if "/" in s:
            a, b = s.split("/")
            v = float(a) / float(b)
        else:
            v = float(s)
    except (ValueError, ZeroDivisionError):
        return None
    return v if v > 0 and v != float("inf") else None


def parse_quantity(qtext):
    """Tách các phần lượng nối bằng '+', ví dụ '1M + 1m' -> 2 phần, không tự cộng khác đơn vị.

    Trả list {value, unit, range} hoặc [] nếu không có số. Khoảng '2-3' giữ cả hai cận,
    người dùng phía sau quyết định (khoảng = không xác định).
    """
    parts = []
    for chunk in re.split(r"\s*\+\s*", qtext):
        m = QTY_RE.fullmatch(chunk.strip())
        if not m:
            return []
        v = to_number(m.group("num"))
        if v is None:
            return []
        unit = m.group("unit")
        parts.append({"value": v, "value_max": to_number(m.group("num2")) if m.group("num2") else None,
                      "unit": UNIT_ALIASES.get(unit, unit) if unit else None})
    return parts


def parse_line(raw):
    """Tách một dòng `li` thành tên, chú thích, lượng. Giữ chữ hoa/thường của đơn vị.

    Ví dụ 'Hành tây băm 3M' -> name 'Hành tây băm', amounts [{3, 'M'}].
    Dòng 'Gia vị: Dầu ăn, muối' -> group='seasoning_list', items tách theo dấu phẩy.
    """
    text = norm_space(raw)
    for k, v in FRACTIONS.items():
        text = text.replace(k, v)
    # Dạng chuẩn "<tên> <lượng>": bỏ gạch đầu dòng và dấu câu thừa cuối dòng ("- Tôm sú: 100g." -> "Tôm sú: 100g").
    text = re.sub(r"^[-–•*+]\s*", "", text).rstrip(" .;,")
    out = {"raw": text, "name": text, "note": None, "amounts": [], "size": None, "group": None, "items": []}
    # Nhãn nhóm: "Gia vị:", "ĂN KÈM:", "RAU NÊM:", "DỤNG CỤ:" và tiêu đề viết hoa như "NHÂN", "VỎ BÁNH".
    m = re.match(r"^(?P<label>[^:\d]{2,25}?)\s*:\s*(?P<rest>.*)$", text)
    label = m.group("label").strip().lower() if m else None
    if label in GROUP_LABELS:
        out["group"] = GROUP_LABELS[label]
        out["name"] = m.group("label").strip()
        out["items"] = split_items(m.group("rest"))
        return out
    if text.isupper() and not re.search(r"\d", text):
        out["group"] = "header"
        return out
    notes = re.findall(r"\(([^)]*)\)", text)
    body = norm_space(re.sub(r"\([^)]*\)", " ", text))
    if notes:
        out["note"] = "; ".join(norm_space(n) for n in notes)
    # Lượng đứng cuối dòng: "<tên> <số><đơn vị> [cỡ]". Tên giữ nguyên hoa/thường.
    qm = re.match(rf"^(?P<name>.*?)\s+(?P<q>{NUM}.*)$", body) or re.match(rf"^(?P<q>{NUM}\S*)\s+(?P<name>.+)$", body)
    if qm:
        # "1/2 trái, ép lấy 1 chén": phần sau dấu phẩy là chú thích; "1,5 lít" là dấu phẩy thập phân, giữ nguyên.
        qtext, tail = (re.split(r",(?!\d)", qm.group("q"), maxsplit=1) + [""])[:2]
        if tail.strip():
            out["note"] = "; ".join(x for x in (out["note"], tail.strip()) if x)
        size = re.search(r"\s+(trung bình|nhỏ|lớn|to|vừa)$", qtext)
        if size:
            qtext = qtext[: size.start()]
        amounts = parse_quantity(qtext.strip())
        if amounts:
            out["amounts"], out["size"], body = amounts, size.group(1) if size else None, qm.group("name")
    out["name"] = body.rstrip(":").strip()
    if not out["amounts"] and re.search(LIST_COMMA, out["name"]):
        out["group"] = "list"  # "Muối, nước mắm": nhiều thành phần, không lượng; không chia đều lượng chung
        out["items"] = split_items(out["name"])
    return out


GROUP_LABELS = {"gia vị": "seasoning_list", "ăn kèm": "accompaniment", "rau nêm": "garnish", "rau ăn kèm": "accompaniment",
                "dụng cụ": "tool", "cần dụng cụ": "tool"}


LIST_COMMA = r"(?<!\d),|,(?!\d)"   # dấu phẩy phân cách; "1,5" là dấu phẩy thập phân


def split_items(text):
    """Tách danh sách 'A, B và C' thành tên riêng; bỏ dấu chấm cuối. Không tách dấu phẩy thập phân ("1,5 kg")."""
    return [x for x in (norm_space(t).strip(".").strip() for t in re.split(LIST_COMMA + r"|;|\bvà\b", text)) if x]


# --- Trang công thức --------------------------------------------------------

def _recipe_jsonld(dom):
    """Tìm object @type=Recipe trong mọi script JSON-LD (kể cả mảng, @graph). Trả (obj, lỗi)."""
    errors = []
    for n in dom.iter():
        if n.tag == "script" and n.attrs.get("type") == "application/ld+json":
            raw = n.text()
            try:
                data = json.loads(raw, strict=False)  # strict=False: chấp nhận tab thô trong chuỗi
            except json.JSONDecodeError as e:
                errors.append(str(e))
                continue
            stack = [data]
            while stack:
                x = stack.pop()
                if isinstance(x, list):
                    stack.extend(x)
                elif isinstance(x, dict):
                    t = x.get("@type")
                    if t == "Recipe" or (isinstance(t, list) and "Recipe" in t):
                        return x, errors
                    stack.extend(x.get("@graph", []))
    return None, errors


def parse_servings(text):
    """'4 người' -> (4, 'người'). Chỉ nhận số nguyên dương với đơn vị người/suất/phần."""
    t = norm_space(text or "").lower()
    m = re.fullmatch(r"(\d+)\s*(người|suất|phần|nguoi)", t)
    if m and int(m.group(1)) > 0:
        return int(m.group(1)), m.group(2)
    return None, t or None


def _dom_servings(dom):
    for n in dom.iter():
        if n.tag == "span" and norm_space(n.text()).lower().rstrip(":") == "khẩu phần":
            strong = n.parent.child_elems("strong")
            if strong:
                return norm_space(strong[0].text())
    return None


def _tab_lines(section, tab_id):
    tab = section.find_id(tab_id) if section else None
    if tab is None:
        return None
    ul = tab.child_elems("ul")
    if not ul:
        return []
    lines = []
    for pos, li in enumerate(ul[0].child_elems("li")):
        if "giavi" in li.classes():
            # Sản phẩm gia vị liên kết (ví dụ bột ngọt). Không có lượng trong danh sách.
            lines.append({"pos": pos, "kind": "product", "raw": norm_space(li.text()), "name": norm_space(li.text()),
                          "amounts": [], "note": None, "size": None, "group": None, "items": []})
        else:
            lines.append({"pos": pos, "kind": "line", **parse_line(li.text())})
    return lines


def merge_tabs(gram, muong):
    """Ghép tab gram và tab muỗng theo (tên chuẩn hóa, lần xuất hiện); ưu tiên lượng gram thật.

    Không nối hai danh sách rồi cộng (chống đếm đôi khi hai tab trùng nhau).
    """
    base = gram if gram else (muong or [])
    other = muong if gram else []
    seen, index = {}, {}
    for ln in other or []:
        key = ln["name"].lower()
        seen[key] = seen.get(key, 0) + 1
        index[(key, seen[key])] = ln
    out, seen = [], {}
    for ln in base:
        key = ln["name"].lower()
        seen[key] = seen.get(key, 0) + 1
        alt = index.get((key, seen[key]))
        rec = dict(ln, tab="gram" if gram else "muong")
        if alt is not None and alt["raw"] != ln["raw"]:
            rec["alt_tab"] = {"raw": alt["raw"], "amounts": alt["amounts"]}
            if not has_mass(ln["amounts"]) and has_mass(alt["amounts"]):
                rec.update(amounts=alt["amounts"], raw=alt["raw"], tab="muong")
        out.append(rec)
    return out


def has_mass(amounts):
    return bool(amounts) and all(a["unit"] in ("g", "kg", "mg") for a in amounts)


def _section_text(dom, sid):
    n = dom.find_id(sid)
    if n is None:
        return []
    items = [norm_space(x.text()) for x in n.iter() if x.tag in ("li", "p") or "ewa-rteLine" in x.classes()]
    return [t for t in items if t]


def parse_recipe(html, url):
    """Trả dict dữ kiện của trang. Trường `problems` liệt kê thay đổi HTML/xung đột cần review."""
    dom = build_dom(html)
    problems = []
    canonical = next((n.attrs.get("href") for n in dom.iter()
                      if n.tag == "link" and n.attrs.get("rel") == "canonical"), None)
    h1 = next((n for n in dom.iter() if n.tag == "h1"), None)
    name = norm_space(h1.text()) if h1 else None
    section = dom.find_id("section-nguyenlieu")
    if not name or section is None:
        problems.append("html_changed")
    ld, ld_errors = _recipe_jsonld(dom)
    gram, muong = _tab_lines(section, "tab-gram"), _tab_lines(section, "tab-muong")
    if section is not None and gram is None and muong is None:
        # Trang cũ không có hai tab: đọc ul trực tiếp trong khối nguyên liệu
        ul = [n for n in section.iter() if n.tag == "ul" and "tabs" not in n.classes()]
        gram = [{"pos": i, "kind": "line", **parse_line(li.text())} for i, li in enumerate(ul[0].child_elems("li"))] \
            if ul else None
    ingredients = merge_tabs(gram, muong) if (gram or muong) else []
    if section is not None and not ingredients:
        problems.append("html_changed")

    dom_yield = _dom_servings(dom)
    ld_yield = ld.get("recipeYield") if ld else None
    if isinstance(ld_yield, list):
        ld_yield = ld_yield[0] if ld_yield else None
    s_dom, _ = parse_servings(dom_yield)
    s_ld, _ = parse_servings(str(ld_yield) if ld_yield is not None else None)
    servings = s_dom or s_ld
    if s_dom and s_ld and s_dom != s_ld:
        problems.append("servings_conflict")
        servings = None
    if not servings:
        problems.append("unknown_servings")

    ld_ingredients = [norm_space(x) for x in (ld.get("recipeIngredient") or [])] if ld else []
    return {
        "url": url,
        "canonical": canonical,
        "name": name,
        "jsonld_name": norm_space(ld["name"]) if ld and ld.get("name") else None,
        "servings": servings,
        "servings_evidence": {"dom": dom_yield, "jsonld": ld_yield},
        "ingredients": ingredients,
        "jsonld_ingredients": ld_ingredients,
        "jsonld_error": ld_errors[0] if (ld_errors and not ld) else None,
        "steps": {"soche": _section_text(dom, "section-soche"), "thuchien": _section_text(dom, "section-thuchien"),
                  "howtouse": _section_text(dom, "section-howtouse")},
        "problems": problems,
    }
