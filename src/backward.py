"""Suy diễn lùi: muốn kết luận một món là phù hợp thì còn phải biết điều gì?

Suy diễn tiến (``engine.py``) đi từ dữ kiện tới kết luận, nên hồ sơ thiếu một dữ kiện thì chỉ nói được "cần xem
xét". Ở đây đi ngược từ đích ``eligible_in_model(x)``:

1. R09: x phù hợp khi không luật nào kết luận ``rejected`` hay ``requires_review`` cho x.
2. R02: trạng thái truyền từ nguyên liệu lên, nên đích con là chính x và từng nguyên liệu của x.
3. Với mỗi nhánh luật kết luận hai trạng thái đó, tìm một điều kiện sai để bác bỏ nhánh. Điều kiện phụ thuộc câu
   người dùng chưa trả lời thì để ngỏ, và câu đó trở thành câu cần hỏi.

Đích chứng minh được, bị bác bỏ, hoặc còn để ngỏ. Món đã bị bác bỏ thì không hỏi gì cho món đó nữa, nên chỉ những
câu còn ảnh hưởng tới kết quả mới được hỏi. Luật và câu hỏi đều đọc từ ``kb/rules.json``.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from itertools import product

from rule_dsl import compare
from rulebase.compare import Facts
from rulebase.translate import REJECTED, REVIEW, translate_all

PROVED, REFUTED, OPEN = "proved", "refuted", "open"


@dataclass(frozen=True)
class Need:
    """Một nhánh luật chưa bác bỏ được vì thiếu câu trả lời ``field``."""

    field: str
    rule_id: str
    branch: str                     # ví dụ R05/food_allergen_unknown
    subject: str                    # nguyên liệu hoặc món mà nhánh luật xét
    about: str | None = None        # dị nguyên hoặc thực phẩm cụ thể mà câu trả lời phải nhắc tới


@dataclass(frozen=True)
class Proof:
    item: str
    status: str
    blockers: tuple = ()            # (nhánh luật, nguyên liệu) chắc chắn chặn món, dù trả lời thế nào
    needs: tuple = ()


class Prover:
    """Chứng minh cho một người dùng trên bộ nhớ làm việc của ``engine``."""

    def __init__(self, engine, user: str):
        self.engine, self.kb, self.user = engine, engine.kb, user
        self.facts = Facts(self.kb)
        self.unanswered = [q for q in self.kb.raw["rules"]["questions"]["items"]
                           if compare(q["unanswered"]["op"], self.kb.attr(user, q["attr"]), q["unanswered"].get("value"))]
        self.branches = [(c, re.search(r"\((\?\w+)\)", c.head[0])[1]) for c in translate_all(self.kb.raw)
                         if c.head[0].startswith((REJECTED, REVIEW)) and not c.derived]
        self._checked: dict[str, tuple] = {}

    def prove(self, item: str) -> Proof:
        parts = [self._check(x) for x in dict.fromkeys([item, *self.engine.foods_of(item)])]
        blockers, needs = (tuple(x for part in parts for x in part[i]) for i in (0, 1))
        return Proof(item, REFUTED if blockers else OPEN if needs else PROVED, blockers, needs)

    def questions(self, items) -> list[dict]:
        """Các câu cần hỏi, theo thứ tự trong CSTT, kèm luật đang chờ và số món phụ thuộc câu đó."""
        waiting: dict[str, dict] = {}
        for proof in map(self.prove, items):
            if proof.status == OPEN:
                for need in proof.needs:
                    waiting.setdefault(need.field, {}).setdefault(need.rule_id, set()).add(proof.item)
        return [{"field": q["field"], "text": q["text"], "rules": sorted(waiting[q["field"]]),
                 "items": len(set().union(*waiting[q["field"]].values()))}
                for q in self.unanswered if q["field"] in waiting]

    # ----- một đích con -----------------------------------------------------------------------
    def _check(self, subject: str) -> tuple[list, list]:
        if subject not in self._checked:
            concept, blockers, needs = self.kb.concept_of[subject], [], []
            for clause, target in self.branches:
                types = dict(clause.types)
                if types[target] != concept:
                    continue
                free = [v for v in types if v not in ("?u", target)]
                for values in product(*([x["id"] for x in self.kb.items(types[v])] for v in free)):
                    missing = self._open_conditions(clause, {"?u": self.user, target: subject, **dict(zip(free, values))})
                    if missing is None:
                        continue
                    if not missing:
                        blockers.append((clause.id, subject))
                    needs += [Need(field, clause.rule_id, clause.id, subject, about) for field, about in missing]
            self._checked[subject] = blockers, list(dict.fromkeys(needs))
        return self._checked[subject]

    def _open_conditions(self, clause, binding: dict) -> list | None:
        """None nếu có điều kiện sai (nhánh bị bác bỏ); ngược lại là các câu còn thiếu, rỗng nghĩa là luật kích hoạt."""
        missing = []
        for test in (t.bind(binding) for t in clause.given):
            fields = [q["field"] for q in self.unanswered if self._depends(test, q)]
            if fields:
                missing += [(f, test.args[2] if test.kind == "rel" else None) for f in fields]
            elif not self.facts.holds(test):
                return None
        return missing

    def _depends(self, test, question: dict) -> bool:
        if test.kind == "rel":
            return test.args[0] == question.get("relation")
        return test.kind in ("attr", "expr") and f"{self.user}.{question['attr']}" in test.args[0]
