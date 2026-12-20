"""Đưa luật của CSTT (trường ``exec``) về luật dẫn mệnh đề X → Y để áp dụng ba thuật toán BTTH3.

Mỗi nhánh của một luật thành một ``Clause`` còn biến; vế trái tách hai phần:

- ``given``: điều kiện kiểm tra thẳng trên dữ kiện (quan hệ, thuộc tính, ngưỡng số);
- ``derived``: điều kiện do luật khác kết luận, ví dụ ``rejected(?food)``.

Phủ định ``¬rejected(x)`` ở R09 hiểu theo giả thiết thế giới đóng: chỉ đúng khi các pha
trước đã chạy xong mà không kết luận ``rejected(x)``.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, replace
from itertools import product

from rule_dsl import MATCHING_ACTIONS, compare, is_var
from rulebase.logic import NEG, Rule

REJECTED, REVIEW, ELIGIBLE = "rejected", "requires_review", "eligible_in_model"
CANDIDATES = ("food", "dish", "meal", "menu")
SYMBOLS = {"eq": "=", "ne": "≠", "lt": "<", "le": "≤", "gt": ">", "ge": "≥", "in": "∈", "not_in": "∉"}
NUMERIC_OPS = ("lt", "le", "gt", "ge")
_VAR = re.compile(r"\?\w+")


def substitute(text: str, binding: dict) -> str:
    """Thay biến ``?x`` trong chuỗi bằng giá trị đã gán; biến chưa gán giữ nguyên."""
    return _VAR.sub(lambda m: binding.get(m.group(0), m.group(0)), text)


@dataclass(frozen=True)
class Test:
    """Một phép so sánh trên một đại lượng đọc được từ dữ kiện."""

    kind: str                  # rel | edge | attr | expr | goal | nutrient
    args: tuple
    op: str
    value: object = None

    @property
    def term(self) -> str:
        if self.kind == "rel":
            return f"{self.args[0]}({self.args[1]}, {self.args[2]})"
        if self.kind == "edge":
            return f"{self.args[0]}({self.args[1]}, {self.args[2]}).{self.args[3]}"
        if self.kind in ("goal", "nutrient"):
            return f"{'goal_nutrient' if self.kind == 'goal' else 'nutrient_value'}({self.args[0]}, {self.args[1]})"
        return self.args[0]

    def bind(self, binding: dict) -> "Test":
        return replace(self, args=tuple(substitute(a, binding) for a in self.args))

    def holds(self, value) -> bool:
        try:
            return compare(self.op, value, self.value)
        except TypeError:                    # so lớn nhỏ giữa số và chữ
            return False

    def __str__(self) -> str:
        term = self.term.replace(".context.", ".")
        if self.op in ("missing", "present"):
            return f"{term} {'chưa biết' if self.op == 'missing' else 'đã biết'}"
        if self.kind in ("rel", "goal") and (self.op, self.value) == ("eq", "true"):
            return term
        value = "{" + ", ".join(map(str, self.value)) + "}" if isinstance(self.value, tuple) else self.value
        return f"{term} {SYMBOLS[self.op]} {value}"


@dataclass(frozen=True)
class Clause:
    """Một nhánh luật, còn biến. ``types``: ((biến, concept), ...)."""

    id: str
    rule_id: str
    given: tuple = ()
    derived: tuple = ()
    head: tuple = ()
    types: tuple = ()
    conflict: str | None = None              # biến bị dùng cho hai concept khác nhau

    def bind(self, binding: dict) -> "Clause":
        return replace(self, given=tuple(t.bind(binding) for t in self.given),
                       derived=tuple(substitute(x, binding) for x in self.derived),
                       head=tuple(substitute(x, binding) for x in self.head), types=())

    def rule(self) -> Rule:
        return Rule(self.id, (*map(str, self.given), *self.derived), self.head)


# ---------------------------------------------------------------------------
# Điều kiện
# ---------------------------------------------------------------------------
class _Scope:
    """Gom điều kiện của một nhánh và suy ra concept của từng biến."""

    def __init__(self, relations: dict):
        self.relations = relations
        self.types: dict[str, str] = {"?u": "user_profile"}
        self.given: list[Test] = []
        self.derived: list[str] = []
        self.conflict: str | None = None

    def _type(self, term, concept):
        if is_var(term) and self.types.setdefault(term, concept) != concept:
            self.conflict = f"{term} vừa là {self.types[term]} vừa là {concept}"

    def add(self, cond: dict) -> None:
        kind = next(k for k in ("rel", "each", "attr", "expr", "goal_nutrient", "nutrient_value", "status") if k in cond)
        getattr(self, f"_{kind}")(cond)

    def _rel(self, cond):
        name, (s, o), spec = cond["rel"], cond["args"], self.relations[cond["rel"]]
        self._type(s, spec["domain"])
        self._type(o, spec["range"])
        self.given.append(Test("rel", (name, s, o), "eq", cond.get("truth", "true")))
        self.given += [Test("edge", (name, s, o, key), "eq", value) for key, value in cond.get("where", {}).items()]

    def _each(self, cond):
        self._type(cond["var"], cond["each"])

    def _compare(self, kind, cond):
        value = cond.get("value")
        self.given.append(Test(kind, (cond[kind],), cond["op"], tuple(value) if isinstance(value, list) else value))

    def _attr(self, cond):
        self._compare("attr", cond)

    def _expr(self, cond):
        self._compare("expr", cond)

    def _goal_nutrient(self, cond):
        user, nutrient = cond["goal_nutrient"]
        self._type(nutrient, "nutrient")
        self.given.append(Test("goal", (user, nutrient), "eq", "true"))

    def _nutrient_value(self, cond):
        food, nutrient = cond["nutrient_value"]
        self._type(food, "food")
        self._type(nutrient, "nutrient")
        self.given.append(Test("nutrient", (food, nutrient), "eq", cond.get("truth", "known")))

    def _status(self, cond):
        self.derived.append(f"{cond['value']}({cond['status']})")

    def clauses(self, name: str, rule_id: str, head: tuple) -> list[Clause]:
        """Biến chỉ xuất hiện trong ``status`` có thể là ứng viên ở cấp nào cũng được."""
        used = {v for text in (*self.derived, *head) for v in _VAR.findall(text)}
        free = sorted(used - set(self.types))
        out = []
        for concepts in product(CANDIDATES, repeat=len(free)):
            types = {**self.types, **dict(zip(free, concepts))}
            out.append(Clause("/".join((name, *concepts)), rule_id, tuple(dict.fromkeys(self.given)),
                              tuple(dict.fromkeys(self.derived)), head, tuple(sorted(types.items())), self.conflict))
        return out


# ---------------------------------------------------------------------------
# Từng loại hành động
# ---------------------------------------------------------------------------
def _status_rule(rule, relations) -> list[Clause]:
    ex, then = rule["exec"], rule["exec"]["then"]
    out = []
    for i, branch in enumerate(ex.get("when_any") or [{}]):
        scope = _Scope(relations)
        for cond in [*ex.get("when", []), *branch.get("when", [])]:
            scope.add(cond)
        name = rule["id"] if not ex.get("when_any") else f"{rule['id']}/{branch.get('detail', i + 1)}"
        out += scope.clauses(name, rule["id"], (f"{then['value']}({branch.get('target', then.get('target'))})",))
    return out


def _known(*paths) -> tuple:
    return tuple(Test("attr", (f"?u.context.{p}",), "present") for p in paths)


def _sex_in(values) -> Test:
    return Test("attr", ("?u.context.sex",), "in", tuple(dict.fromkeys(values)))


def _column(table: dict, name: str) -> list:
    return [row[table["columns"].index(name)] for row in table["rows"]]


def _value(name: str, basis=None) -> str:
    return f"{name}[{basis}](?u)" if basis else f"{name}(?u)"


def _calculation(rule, relations) -> list[tuple]:
    """Các nhánh (hậu tố, given, derived, head, types) của luật tính toán và xếp hạng."""
    then = rule["exec"]["then"]
    action, user, menu = then["action"], {"?u": "user_profile"}, {"?menu": "menu"}
    if action == "aggregate_nutrients":
        out = [("food", (Test("nutrient", ("?food", "?nutrient"), "eq", "known"),), (), "nutrients(?food)",
                {"?food": "food", "?nutrient": "nutrient"})]
        for step in then["steps"]:
            parent, child = step["concept"], relations[step["via"]]["range"]
            out.append((parent, (Test("rel", (step["via"], f"?{parent}", f"?{child}"), "eq", "true"),),
                        (f"nutrients(?{child})",), f"nutrients(?{parent})", {f"?{parent}": parent, f"?{child}": child}))
        return out
    if action == "lookup_table":
        listed = {m["input"]: m["column"] for m in then["match"] if "column" in m}
        given = tuple(Test("attr", (ref,), "in", tuple(dict.fromkeys(_column(then, listed[name])))) if name in listed
                      else Test("attr", (ref,), "present") for name, ref in then["inputs"].items())
        return [("", given, (), _value(then["output"], then.get("basis")), user)]
    if action == "energy_from_body":
        given = (*_known(*then["coefficients"], "activity"), _sex_in(then["constant_by_sex"]))
        return [("", given, (), _value(then["output"], then.get("basis")), user)]
    if action == "range_per_body_weight":
        goal = Test("attr", ("?u.nutrition_goal",), "in", tuple(then["goals"]))
        return [("own", (goal, *_known("weight_kg")), (), _value(then["output"], "own"), user),
                ("reference", (goal, _sex_in(_column(then["reference_body"], "sex")), *_known("age")), (), _value(then["output"], "reference"), user)]
    if action == "range_by_age_sex":
        return [(spec["output"], (Test("attr", ("?u.nutrition_goal",), "in", (goal,)), *_known("age")), (), _value(spec["output"]), user)
                for goal, spec in then["goals"].items()]
    if action == "energy_target":
        out = [(then["output"], (), (_value(then["requirement"]),), _value(then["output"]), user)]
        if ratio := then.get("ratio"):
            item = f"?{ratio['concept']}"
            out.append((ratio["output"], (), (_value(then["output"]), f"nutrients({item})"), f"{ratio['output']}({item})",
                        {**user, item: ratio["concept"]}))
        return out
    if action == "classify_ratio":
        item = f"?{then['concept']}"
        return [("", (), (f"{then['input']}({item})",), f"{then['output']}({item})", {item: then["concept"]})]
    if action == "set_eligible":
        return [(c, (), (f"{NEG}{REJECTED}(?{c})", f"{NEG}{REVIEW}(?{c})"), f"{then['value']}(?{c})", {f"?{c}": c})
                for c in then["concepts"]]
    return [("", (), _ranking_inputs(then), f"order_{rule['id']}(?menu)", {**user, **menu})]


def _ranking_inputs(then: dict) -> tuple:
    """Giá trị dẫn xuất mà một luật xếp hạng đọc, lấy thực đơn làm đại diện."""
    reads = [f"{ELIGIBLE}(?menu)"]
    if then["action"] in ("goal_metric", "macro_balance"):
        reads.append("nutrients(?menu)")
    if then["action"] == "prefer_level":
        reads.append(f"{then['input']}(?menu)")
    for spec in then.get("goals", {}).values() if then["action"] == "goal_metric" else ():
        reads += [_value(m["target"]) for m in spec.get("by_concept", {}).values() if m.get("target")]
    return tuple(dict.fromkeys(reads))


def _propagation(rule, relations) -> list[Clause]:
    then, out = rule["exec"]["then"], []
    for name in then["via"]:
        parent, child = relations[name]["domain"], relations[name]["range"]
        for status in then.get("order", [REJECTED, REVIEW]):
            out.append(Clause(f"{rule['id']}/{parent}/{status}", rule["id"],
                              (Test("rel", (name, f"?{parent}", f"?{child}"), "eq", "true"),),
                              (f"{status}(?{child})",), (f"{status}(?{parent})",),
                              ((f"?{parent}", parent), (f"?{child}", child))))
    return out


def translate(rule: dict, relations: dict) -> list[Clause]:
    """Một luật trong rules.json → các nhánh mệnh đề còn biến."""
    action = rule["exec"]["then"]["action"]
    if action in MATCHING_ACTIONS:
        return _status_rule(rule, relations)
    if action == "propagate_status":
        return _propagation(rule, relations)
    return [Clause("/".join(filter(None, (rule["id"], suffix))), rule["id"], given, derived, (head,),
                   tuple(sorted(types.items())))
            for suffix, given, derived, head, types in _calculation(rule, relations)]


def translate_all(raw: dict) -> list[Clause]:
    relations = {r["name"]: r for r in raw["relations"]["relations"]}
    return [c for rule in raw["rules"]["rules"] for c in translate(rule, relations)]
