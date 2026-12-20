"""Cấu trúc dữ liệu cho hệ luật dẫn và thủ tục tính bao đóng (từ BTTH3, Đoàn Hữu Gia Bình).

- Sự kiện (literal): chuỗi ký tự. Sự kiện phủ định được chuẩn hóa về dạng "¬X"
  (chấp nhận các cách viết "Not X", "not X", "~X", "!X", "¬X").
- Luật (Rule): X -> Y, X là hội các sự kiện (vế trái), Y là hội các sự kiện (vế phải).
  Luật có vế trái dạng tuyển  X1 v X2 v ... v Xn -> Y  được lưu trong thuộc tính `disj`.
- Bao đóng (closure): (X)+_R = tập mọi sự kiện suy diễn được từ X dựa trên tập luật R
  (suy diễn tiến, cài đặt bằng bộ đếm tiền đề -> độ phức tạp tuyến tính theo kích thước R).
"""
from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass

NEG = "¬"
_NEG_PREFIXES = ("¬", "~", "!", "not ", "Not ", "NOT ")


# ----------------------------------------------------------------------------
# Sự kiện & phủ định
# ----------------------------------------------------------------------------
def normalize(lit: str) -> str:
    """Chuẩn hóa một sự kiện: bỏ khoảng trắng thừa, quy mọi dạng phủ định về '¬X'.
    Phủ định kép được rút gọn: '¬¬X' -> 'X'."""
    s = " ".join(str(lit).split())
    neg = False
    changed = True
    while changed:
        changed = False
        for p in _NEG_PREFIXES:
            if s.startswith(p) and len(s) > len(p):
                s = s[len(p):].strip()
                neg = not neg
                changed = True
                break
    return NEG + s if neg else s


def negate(lit: str) -> str:
    """Trả về phủ định của sự kiện đã chuẩn hóa: X -> ¬X, ¬X -> X."""
    return lit[1:] if lit.startswith(NEG) else NEG + lit


def _uniq(seq):
    """Loại phần tử trùng nhưng giữ nguyên thứ tự xuất hiện."""
    seen, out = set(), []
    for x in seq:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return tuple(out)


# ----------------------------------------------------------------------------
# Luật dẫn
# ----------------------------------------------------------------------------
@dataclass
class Rule:
    id: str
    lhs: tuple = ()                 # vế trái (hội); rỗng nếu luật có vế trái dạng tuyển
    rhs: tuple = ()                 # vế phải (hội)
    disj: tuple | None = None       # vế trái dạng tuyển: (X1, X2, ..., Xn), mỗi Xi là một hội

    def __post_init__(self):
        self.lhs = _uniq(normalize(x) for x in self.lhs)
        self.rhs = _uniq(normalize(x) for x in self.rhs)
        if self.disj is not None:
            self.disj = tuple(_uniq(normalize(x) for x in alt) for alt in self.disj)
            if len(self.disj) == 1:        # tuyển một nhánh = luật thường
                self.lhs, self.disj = self.disj[0], None

    @property
    def is_disjunctive(self) -> bool:
        return self.disj is not None

    def alternatives(self):
        """Các nhánh vế trái (luật thường có đúng 1 nhánh)."""
        return self.disj if self.is_disjunctive else (self.lhs,)

    def copy(self, **kw) -> "Rule":
        d = dict(id=self.id, lhs=self.lhs, rhs=self.rhs, disj=self.disj)
        d.update(kw)
        return Rule(**d)

    # --- hiển thị ---
    def lhs_str(self) -> str:
        if self.is_disjunctive:
            return " ∨ ".join("(" + ", ".join(a) + ")" for a in self.disj)
        return ", ".join(self.lhs) if self.lhs else "∅"

    def __str__(self) -> str:
        return f"{self.id}: {self.lhs_str()} → {', '.join(self.rhs) if self.rhs else '∅'}"


# ----------------------------------------------------------------------------
# Bao đóng
# ----------------------------------------------------------------------------
@dataclass
class Closure:
    facts: list        # các sự kiện theo thứ tự được thêm vào (sự kiện ban đầu trước)
    steps: list        # vết suy diễn: (id luật, nhánh vế trái, các sự kiện mới)

    def __contains__(self, x):
        return x in self._set

    def __post_init__(self):
        self._set = set(self.facts)

    @property
    def set(self):
        return self._set

    def __eq__(self, other):
        return isinstance(other, Closure) and self._set == other._set

    def __str__(self):
        return "{" + ", ".join(self.facts) + "}"


def closure(facts, rules) -> Closure:
    """Tính bao đóng (X)+_R bằng suy diễn tiến với bộ đếm tiền đề.
    Mỗi nhánh vế trái của mỗi luật giữ một bộ đếm số tiền đề chưa thỏa;
    khi bộ đếm về 0, luật được kích hoạt và vế phải được thêm vào tập sự kiện.
    Độ phức tạp O(|X| + tổng kích thước các luật)."""
    start = _uniq(normalize(x) for x in facts)
    known = set(start)
    order = list(start)
    steps = []

    items = []                       # (luật, nhánh vế trái)
    for r in rules:
        for alt in r.alternatives():
            items.append((r, alt))
    count = [len(alt) for _, alt in items]
    watch = defaultdict(list)        # sự kiện -> các nhánh có chứa sự kiện đó
    for i, (_, alt) in enumerate(items):
        for a in alt:
            watch[a].append(i)

    fired = set()
    queue = deque()

    def fire(i):
        r, alt = items[i]
        if id(r) in fired:               # luật tuyển chỉ cần kích hoạt một lần
            return
        fired.add(id(r))
        new = [b for b in r.rhs if b not in known]
        steps.append((r.id, alt, new))
        for b in new:
            known.add(b)
            order.append(b)
            queue.append(b)

    for i, c in enumerate(count):        # luật có vế trái rỗng (tiên đề)
        if c == 0:
            fire(i)
    for a in start:
        queue.append(a)
    while queue:
        a = queue.popleft()
        for i in watch.get(a, ()):
            count[i] -= 1
            if count[i] == 0:
                fire(i)
    return Closure(order, steps)


def fmt_set(xs) -> str:
    return "{" + ", ".join(xs) + "}"


def without(rules, rule):
    """R \\ {r} (so sánh theo đối tượng để không nhầm hai luật trùng nội dung)."""
    return [x for x in rules if x is not rule]
