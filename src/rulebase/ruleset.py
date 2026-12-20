"""Thể hiện các nhánh luật trên một bộ hằng và sinh tri thức nền giữa các điều kiện.

Muốn biết ``X ⊢ Y`` với luật còn biến, ta thay mỗi biến của X bằng một hằng đại diện mới
(``food``, ``allergen``, ...), thể hiện mọi luật khác trên các hằng đó rồi tính bao đóng.

Tri thức nền là những điều đúng theo nghĩa của điều kiện chứ không phải do luật nào kết luận:
``BMI < 18`` kéo theo ``BMI < 23``, ``nutrition_goal = lose_weight`` loại trừ ``= gain_weight``.
"""
from __future__ import annotations

import re
from collections import defaultdict
from itertools import product

from rulebase.logic import NEG, Rule
from rulebase.translate import CANDIDATES, ELIGIBLE, NUMERIC_OPS, REJECTED, REVIEW, Clause, Test, translate_all

BACKGROUND = "nền"
REFERENCE = re.compile(r"\?\w+(?:\.\w+)+")
OTHER = "<giá trị khác>"
TRUTH = {"rel": ("true", "false", "unknown"), "goal": ("true", "false"), "nutrient": ("known", "unknown")}


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _values(tests) -> list:
    """Mọi giá trị được nhắc tới trong các phép so sánh."""
    return [v for t in tests if t.value is not None for v in (t.value if isinstance(t.value, tuple) else (t.value,))]


class RuleSet:
    def __init__(self, raw: dict, clauses: list[Clause] | None = None):
        self.clauses = translate_all(raw) if clauses is None else clauses
        self.entities = {item["id"]: concept for concept, items in raw["facts"]["entities"].items() for item in items}
        self.attributes = {c["id"]: {a["name"]: a for a in c.get("attributes", [])} for c in raw["concepts"]["concepts"]}
        self.relations = {r["name"]: r for r in raw["relations"]["relations"]}

    # ----- thể hiện --------------------------------------------------------
    @staticmethod
    def representative(clause: Clause) -> dict:
        """Gán mỗi biến cho một hằng đại diện mang tên concept của nó."""
        count, binding = defaultdict(int), {}
        for var, concept in clause.types:
            count[concept] += 1
            name = "u" if concept == "user_profile" else concept
            binding[var] = name if count[concept] == 1 else f"{name}_{count[concept]}"
        return binding

    def constants(self, *clauses: Clause) -> dict:
        """Hằng → concept: các hằng đại diện và các thực thể được gọi đích danh trong luật."""
        out = {}
        for clause in clauses:
            types, binding = dict(clause.types), self.representative(clause)
            out.update({constant: types[var] for var, constant in binding.items()})
            for test in clause.given:
                if test.kind in ("rel", "edge", "goal", "nutrient"):
                    out.update({a: self.entities[a] for a in test.args if a in self.entities})
        return out

    @staticmethod
    def instances(clauses, constants: dict) -> list[Clause]:
        """Mọi cách thay biến bằng hằng cùng concept."""
        by_concept = defaultdict(list)
        for constant, concept in constants.items():
            by_concept[concept].append(constant)
        out = []
        for clause in clauses:
            names = [v for v, _ in clause.types]
            for values in product(*(by_concept[c] for _, c in clause.types)):
                out.append(clause.bind(dict(zip(names, values))))
        return out

    def undeclared(self, clause: Clause) -> list[str]:
        """Thuộc tính mà điều kiện đọc nhưng concept không khai báo (thường do gõ sai tên)."""
        types, out = dict(clause.types), []
        for ref in (r for t in clause.given if t.kind in ("attr", "expr") for r in REFERENCE.findall(t.args[0])):
            var, name, *rest = ref.split(".")
            spec = self.attributes.get(types.get(var), {}).get(name)
            if spec is None or (rest and rest[0] not in spec.get("properties", {})):
                out.append(ref)
        return list(dict.fromkeys(out))

    # ----- miền giá trị ----------------------------------------------------
    def _spec(self, test: Test, constants: dict) -> dict:
        """Khai báo kiểu của thuộc tính mà điều kiện đọc; không có thì trả về rỗng."""
        if test.kind == "edge":
            return self.relations[test.args[0]]["edge_attributes"].get(test.args[3], {})
        if test.kind != "attr":
            return {}
        constant, _, path = test.args[0].partition(".")
        name, _, rest = path.partition(".")
        spec = self.attributes.get(constants.get(constant), {}).get(name, {})
        if not rest:
            return spec
        return {**spec.get("properties", {}).get(rest, {}), "required": rest in spec.get("required_fields", [])}

    def points(self, tests, constants: dict) -> list:
        """Các giá trị đủ để phân biệt mọi điều kiện trên cùng một đại lượng."""
        first = tests[0]
        if first.kind in TRUTH:
            return list(TRUTH[first.kind])
        spec = self._spec(first, constants)
        absent = [] if spec.get("required") else [None]
        if enum := spec.get("enum") or spec.get("values"):
            return [*enum, *absent]
        values = _values(tests)
        if spec.get("type") in ("number", "integer") or any(t.op in NUMERIC_OPS for t in tests):
            marks = sorted({v for v in values if _is_number(v)}) or [0]
            between = [] if spec.get("type") == "integer" else [(a + b) / 2 for a, b in zip(marks, marks[1:])]
            return [marks[0] - 1, *marks, *between, *(m + 1 for m in marks), *absent]
        return [*dict.fromkeys(values), OTHER, *absent]

    @staticmethod
    def by_term(tests) -> dict:
        out = defaultdict(list)
        for test in tests:
            out[test.term].append(test)
        return out

    def impossible(self, tests, constants: dict) -> list | None:
        """Các điều kiện không thể cùng đúng, hoặc None nếu thỏa được."""
        for group in self.by_term(tests).values():
            if not any(all(t.holds(p) for t in group) for p in self.points(group, constants)):
                return group
        return None

    # ----- tri thức nền ----------------------------------------------------
    def comparisons(self, ground: list[Clause], constants: dict) -> list[Rule]:
        """Luật nền kéo theo / loại trừ giữa các điều kiện trên cùng một đại lượng."""
        tests = dict.fromkeys(t for c in ground for t in c.given)
        groups = {term: {frozenset([t]) for t in found} for term, found in self.by_term(tests).items()}
        for clause in ground:
            for term, found in self.by_term(clause.given).items():
                groups[term].add(frozenset(found))
        out = []
        for term, found in self.by_term(tests).items():
            points = self.points(found, constants)
            for group in sorted(groups[term], key=lambda g: sorted(map(str, g))):
                region = [p for p in points if all(t.holds(p) for t in group)]
                implied = [str(t) if t.holds(region[0]) else NEG + str(t) for t in found
                           if t not in group and len({t.holds(p) for p in region}) == 1] if region else []
                if implied:
                    out.append(Rule(BACKGROUND, sorted(map(str, group)), implied))
        return out

    @staticmethod
    def values(ground: list[Clause]) -> list[Rule]:
        """``x[own](u)`` và ``x[reference](u)`` đều là một cách tính của ``x(u)``."""
        heads = dict.fromkeys(h for c in ground for h in c.head if "[" in h)
        return [Rule(BACKGROUND, (h,), (h[:h.index("[")] + h[h.index("]") + 1:],)) for h in heads]

    @staticmethod
    def statuses(constants: dict) -> list[Rule]:
        """Đủ điều kiện loại trừ bị loại và cần xem lại."""
        out = []
        for x in (c for c, concept in constants.items() if concept in CANDIDATES):
            bad, good = (f"{REJECTED}({x})", f"{REVIEW}({x})"), f"{ELIGIBLE}({x})"
            out += [Rule(BACKGROUND, (b,), (NEG + good,)) for b in bad]
            out.append(Rule(BACKGROUND, (good,), tuple(NEG + b for b in bad)))
        return out
