"""Đối chiếu bản mệnh đề của tập luật với engine trên một người dùng cụ thể.

``statuses`` tính trạng thái của mọi ứng viên chỉ bằng thủ tục bao đóng của BTTH3 và các
nhánh luật từ ``translate``; không gọi engine. Hai bên trùng nhau thì kết luận của
``checks`` trên bản mệnh đề cũng đúng cho tập luật đang chạy thật.
"""
from __future__ import annotations

import re
from itertools import product

from kb_loader import KnowledgeBase
from rule_dsl import CompiledExpr
from rulebase.logic import closure
from rulebase.translate import CANDIDATES, ELIGIBLE, REJECTED, REVIEW, Clause, Test, translate_all

_REFERENCE = re.compile(r"(?<![\w.?])([A-Za-z_]\w*)(?=\.[A-Za-z_])")


class Facts:
    """Đọc giá trị thật của từng đại lượng trong CSTT."""

    def __init__(self, kb: KnowledgeBase):
        self.kb = kb
        self._known: dict[Test, bool] = {}
        self._goals = {goal: spec["nutrient"] for rule in kb.rules if rule["exec"]["then"]["action"] == "goal_metric"
                       for goal, spec in rule["exec"]["then"]["goals"].items()}

    def value(self, test: Test):
        kb, args = self.kb, test.args
        if test.kind == "rel":
            return kb.holds(*args)[0]
        if test.kind == "edge":
            return ((kb.edge(*args[:3]) or {}).get("attributes") or {}).get(args[3])
        if test.kind == "goal":
            return "true" if self._goals.get(kb.attr(args[0], "nutrition_goal")) == args[1] else "false"
        if test.kind == "nutrient":
            return "unknown" if kb.nutrient_value(*args) is None else "known"
        if test.kind == "expr":
            return CompiledExpr(_REFERENCE.sub(r"?\1", args[0])).evaluate(self._attribute)
        return self._attribute(args[0])

    def _attribute(self, ref: str):
        entity, _, path = ref.lstrip("?").partition(".")
        return self.kb.attr(entity, path)

    def holds(self, test: Test) -> bool:
        if test not in self._known:
            self._known[test] = test.holds(self.value(test))
        return self._known[test]


def ground(kb: KnowledgeBase, clauses: list[Clause], user_id: str) -> list[Clause]:
    """Các thể hiện có mọi điều kiện dữ kiện đúng với người dùng này."""
    facts, out = Facts(kb), []
    for clause in clauses:
        names = [v for v, _ in clause.types]
        pools = [[user_id] if v == "?u" else [x["id"] for x in kb.items(c)] for v, c in clause.types]
        for values in product(*pools):
            binding = dict(zip(names, values))
            if all(facts.holds(t.bind(binding)) for t in clause.given):
                out.append(clause.bind(binding))
    return out


def statuses(kb: KnowledgeBase, user_id: str) -> tuple[dict, int]:
    """Trạng thái mọi ứng viên theo bao đóng, và số luật mệnh đề đã dùng."""
    clauses = [c for c in translate_all(kb.raw) if c.head[0].startswith((REJECTED, REVIEW))]
    rules = ground(kb, clauses, user_id)
    result = closure([str(t) for c in rules for t in c.given], [c.rule() for c in rules])
    out = {}
    for item in (x["id"] for concept in CANDIDATES for x in kb.items(concept)):
        out[item] = next((s for s in (REJECTED, REVIEW) if f"{s}({item})" in result), ELIGIBLE)
    return out, len(rules)


def mismatches(engine, user_id: str) -> list[tuple[str, str, str]]:
    """(ứng viên, trạng thái theo bao đóng, trạng thái theo engine) ở những chỗ khác nhau."""
    expected, _ = statuses(engine.kb, user_id)
    result = engine.infer(user_id)
    return [(item, value, result.status(item)) for item, value in expected.items() if value != result.status(item)]


def impact(engine, rule: dict, users: list[str]) -> dict[str, list[tuple[str, str, str]]]:
    """Chạy engine trước và sau khi thêm luật: ứng viên nào đổi trạng thái, ở người dùng nào."""
    raw = engine.kb.raw
    rules = [r for r in raw["rules"]["rules"] if r["id"] != rule["id"]] + [rule]
    changed = type(engine)(KnowledgeBase({**raw, "rules": {**raw["rules"], "rules": rules}}), validate_first=False)
    out = {}
    for user in users:
        before, after = engine.infer(user), changed.infer(user)
        out[user] = [(item, before.status(item), after.status(item)) for item in before.justifications
                     if before.status(item) != after.status(item)]
    return out
