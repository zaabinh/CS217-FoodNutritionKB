"""Kiểm tra tập luật của CSTT và thử một luật mới, dùng ba thuật toán của BTTH3.

- ``audit(raw)``: rà toàn bộ luật đang có;
- ``try_rule(raw, rule)``: xét một luật mới (hoặc bản sửa của luật cùng mã) trước khi thêm.

Cả hai không đọc hồ sơ người dùng: kết luận đúng cho mọi hồ sơ có thể có.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from itertools import combinations

from rule_dsl import check_exec
from rulebase import contradiction, loop_detect, optimizer
from rulebase.logic import NEG, Closure, Rule, closure, negate
from rulebase.ruleset import BACKGROUND, RuleSet
from rulebase.translate import ELIGIBLE, REJECTED, REVIEW, Clause

# mã phát hiện -> (nhãn, có chặn luật không)
KINDS = {
    "invalid": ("Không hợp lệ", True),
    "dead": ("Không bao giờ kích hoạt", True),
    "contradiction": ("Mâu thuẫn", True),
    "loop": ("Vòng lặp", True),
    "order": ("Sai thứ tự pha", True),
    "ambiguous": ("Không rõ luật nào thắng", True),
    "redundant": ("Luật thừa", False),
    "reducible": ("Điều kiện thừa", False),
    "idle": ("Không đổi kết quả", False),
    "supersedes": ("Làm luật cũ thành thừa", False),
    "cycle": ("Chu trình phụ thuộc", False),
}
ACCEPTED, REDUNDANT, REFUSED = "accepted", "redundant", "refused"
VERDICTS = {ACCEPTED: "CHẤP NHẬN", REDUNDANT: "KHÔNG CẦN THÊM", REFUSED: "TỪ CHỐI"}
DEFAULTS = {"id": "R_moi", "priority": 50}           # dùng khi luật mới chưa ghi mã hoặc ưu tiên
_LITERAL = re.compile(rf"^({NEG}?)(\w+)(?:\[\w+\])?\((.+)\)$")


@dataclass(frozen=True)
class Finding:
    kind: str
    clause: str
    message: str
    steps: tuple = ()

    @property
    def label(self) -> str:
        return KINDS[self.kind][0]

    @property
    def blocking(self) -> bool:
        return KINDS[self.kind][1]


@dataclass
class Audit:
    rules: int
    clauses: list[Clause]
    findings: list[Finding]

    @property
    def ok(self) -> bool:
        return not self.findings


@dataclass
class Trial:
    rule_id: str
    verdict: str
    clauses: list[Clause] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)
    replaces: bool = False


# ---------------------------------------------------------------------------
# Dấu vết suy diễn
# ---------------------------------------------------------------------------
def chain(result: Closure, rules, goals) -> tuple:
    """Các luật thật sự dùng để suy ra ``goals``, theo thứ tự kích hoạt."""
    text = {(r.id, r.lhs): str(r) for r in rules}
    need, used = set(goals), []
    for rule_id, lhs, new in reversed(result.steps):
        if need & set(new):
            need |= set(lhs)
            if rule_id != BACKGROUND:
                used.append(text[rule_id, lhs])
    return tuple(dict.fromkeys(reversed(used)))


def _names(steps) -> str:
    return ", ".join(s.split(":")[0] for s in steps) or "chính các điều kiện của luật"


# ---------------------------------------------------------------------------
# Ba thuật toán trên từng nhánh luật
# ---------------------------------------------------------------------------
class ClauseCheck:
    """Một nhánh luật X → Y đặt cạnh các nhánh còn lại của tập luật."""

    def __init__(self, rules: RuleSet, clause: Clause, others: list[Clause]):
        self.clause, binding = clause, rules.representative(clause)
        bound = clause.bind(binding)
        constants = rules.constants(clause, *others)
        ground = rules.instances(others, constants)
        self.rule = bound.rule()
        self.given = [str(t) for t in bound.given]
        self.undeclared = rules.undeclared(clause)
        self.impossible = rules.impossible(bound.given, constants)
        facts = rules.comparisons([bound, *ground], constants) + rules.values([bound, *ground])
        self.derivations = [c.rule() for c in ground] + facts
        self.base = self.derivations + rules.statuses(constants)
        self.closure = closure(self.rule.lhs, self.base)

    def _finding(self, kind, message, steps=()) -> Finding:
        return Finding(kind, self.clause.id, message, tuple(steps))

    def dead(self) -> Finding | None:
        if self.undeclared:
            return self._finding("invalid", "Thuộc tính không có trong Concepts: " + ", ".join(self.undeclared) + ".")
        if self.clause.conflict:
            return self._finding("dead", f"Biến dùng cho hai khái niệm: {self.clause.conflict}.")
        if self.impossible:
            return self._finding("dead", "Các điều kiện không thể cùng đúng: " + "; ".join(map(str, self.impossible)) + ".")
        refuted = next((x for x in self.rule.lhs if negate(x) in self.closure), None)
        if refuted is None:
            return None
        steps = chain(self.closure, self.base, [negate(refuted)])
        return self._finding("dead", f"Khi các điều kiện khác đúng, {_names(steps)} suy ra {negate(refuted)} "
                             f"nên điều kiện {refuted} không thể đúng.", steps)

    def contradiction(self) -> Finding | None:
        conflicts, result = contradiction.check_rule(self.rule, self.base)
        if not conflicts:
            return None
        steps = chain(result, self.base, map(negate, conflicts))
        return self._finding("contradiction", f"Cùng vế trái này, {_names(steps)} đã suy ra {negate(conflicts[0])}, "
                             f"trái với kết luận {conflicts[0]}.", steps)

    def redundant(self) -> Finding | None:
        if not set(self.rule.rhs) <= self.closure.set:
            return None
        steps = chain(self.closure, self.base, self.rule.rhs)
        return self._finding("redundant", f"Từ vế trái, {_names(steps)} đã suy ra {', '.join(self.rule.rhs)}.", steps)

    def loop(self) -> Finding | None:
        """Vòng lặp: kết luận Y, cùng dữ kiện có sẵn, lại suy ra chính điều kiện cần luật khác kết luận."""
        if not self.clause.derived:
            return None
        base = [*self.derivations, Rule("dữ kiện", (), self.given)] if self.given else self.derivations
        found, result, lhs = loop_detect.check_rule(self.rule, base)
        if not found:
            return None
        steps = [s for s in chain(result, base, lhs) if not s.startswith("dữ kiện")]
        return self._finding("loop", f"{', '.join(self.rule.rhs)} lại suy ra {', '.join(x for x in lhs if x not in self.given)} "
                             f"qua {_names(steps)}, nên hai kết luận tự chứng minh cho nhau.", steps)

    def idle(self) -> Finding | None:
        """Luôn có luật khác kết luận nghiêm hơn cho cùng ứng viên."""
        for head in self.rule.rhs:
            stronger = head.replace(REVIEW, REJECTED, 1)
            if head.startswith(REVIEW) and stronger in self.closure:
                steps = chain(self.closure, self.base, [stronger])
                return self._finding("idle", f"Mỗi khi luật này kích hoạt, {_names(steps)} đã kết luận {stronger}, "
                                     "nên trạng thái cuối cùng không đổi.", steps)
        return None

    def run(self) -> list[Finding]:
        if found := self.dead():
            return [found]
        if found := self.contradiction():
            return [found]
        return [f for f in (self.loop(), self.redundant() or self.idle()) if f]


def reducible(rules: RuleSet, clauses: list[Clause], only: set | None = None) -> list[Finding]:
    """Tối ưu tập luật với tiêu chí bảo toàn tương đương; báo điều kiện bỏ được ở vế trái."""
    constants = rules.constants(*clauses)
    ground = rules.instances(clauses, constants)
    real = [c.rule() for c in ground]
    base = rules.comparisons(ground, constants) + rules.values(ground) + rules.statuses(constants)
    _, log, _ = optimizer.optimize(real + base, criterion="strict")
    dropped = dict.fromkeys((e["rule"], e["dropped"]) for e in log if e["action"] == "drop_lhs" and e["rule"] != BACKGROUND)
    return [Finding("reducible", name, f"Bỏ được điều kiện {literal}: phần còn lại đã đủ để kết luận.")
            for name, literal in dropped if only is None or name in only]


def cycles(clauses: list[Clause]) -> list[Finding]:
    """Chu trình trên đồ thị phụ thuộc, kể cả loại cần thêm dữ kiện khác mới khép kín."""
    graph = [Rule(c.id, [_symbol(x, dict(c.types))[1] for x in c.derived], [_symbol(x, dict(c.types))[1] for x in c.head])
             for c in clauses if c.derived]
    return [Finding("cycle", ", ".join(found["rules"]), f"{', '.join(found['facts'])} phụ thuộc vòng quanh nhau.")
            for found in loop_detect.dependency_cycles(graph)]


# ---------------------------------------------------------------------------
# Thứ tự pha và các luật cùng ưu tiên
# ---------------------------------------------------------------------------
def _symbol(literal: str, types: dict) -> tuple[bool, str]:
    """``¬rejected(?f)`` với ?f là food → (True, "rejected(food)")."""
    negative, name, term = _LITERAL.match(literal).groups()
    return bool(negative), f"{name}({types.get(term, term)})"


class Schedule:
    """Thứ tự chạy các luật, đọc từ ``evaluation_plan`` và ``priority`` như engine."""

    def __init__(self, raw: dict, clauses: list[Clause]):
        self.rules = {r["id"]: r for r in raw["rules"]["rules"]}
        self.plan = [(re.findall(r"[a-z_]+", step), "fixed point" in step) for step in raw["rules"]["evaluation_plan"]]
        self.clauses = clauses
        self.makers: dict[str, list[str]] = {}
        for clause in clauses:
            for head in clause.head:
                makers = self.makers.setdefault(_symbol(head, dict(clause.types))[1], [])
                if clause.rule_id not in makers:
                    makers.append(clause.rule_id)

    def step(self, rule_id: str) -> int:
        phase = self.rules[rule_id]["phase"]
        return next(i for i, (names, _) in enumerate(self.plan) if phase in names)

    def before(self, first: str, then: str, negative: bool) -> bool:
        a, b = self.step(first), self.step(then)
        if a != b:
            return a < b
        if negative:
            return False
        return self.plan[a][1] or self._order(first) < self._order(then)

    def _order(self, rule_id: str) -> tuple:
        return -self.rules[rule_id]["priority"], rule_id

    def problems(self) -> list[Finding]:
        """Giá trị dẫn xuất phải được tính xong trước khi có luật đọc tới."""
        out = []
        for clause in self.clauses:
            for literal in clause.derived:
                negative, symbol = _symbol(literal, dict(clause.types))
                makers = [m for m in self.makers.get(symbol, []) if m != clause.rule_id]
                late = [m for m in makers if not self.before(m, clause.rule_id, negative)]
                if late:
                    out.append(Finding("order", clause.id, f"Đọc {symbol} trước khi {', '.join(late)} chạy xong."))
                elif not self.makers.get(symbol):
                    out.append(Finding("order", clause.id, f"Không có luật nào kết luận {symbol}."))
        return out

    def ties(self, rules: RuleSet) -> list[Finding]:
        """Hai luật cùng pha, cùng ưu tiên mà cùng tính một giá trị hoặc cùng xếp hạng một mục tiêu."""
        out = []
        for a, b in combinations(self.clauses, 2):
            first, second = self.rules[a.rule_id], self.rules[b.rule_id]
            if a.rule_id == b.rule_id or (first["phase"], first["priority"]) != (second["phase"], second["priority"]):
                continue
            shared = {_symbol(h, dict(a.types))[1] for h in a.head} & {_symbol(h, dict(b.types))[1] for h in b.head}
            values = sorted(s for s in shared if not s.startswith((REJECTED, REVIEW, ELIGIBLE)))
            if values and together(rules, a, b):
                out.append(Finding("ambiguous", a.id, f"{a.rule_id} và {b.rule_id} cùng tính {values[0]} với cùng ưu tiên."))
            elif first["phase"] == "ranking" and not _disjoint_goals(first, second):
                out.append(Finding("ambiguous", a.id, f"{a.rule_id} và {b.rule_id} cùng ưu tiên {first['priority']} "
                                   "khi xếp hạng nên thứ tự áp dụng chỉ do mã luật quyết định."))
        return out


def _disjoint_goals(a: dict, b: dict) -> bool:
    goals = [r["exec"]["then"].get("goals") for r in (a, b)]
    return all(goals) and not set(goals[0]) & set(goals[1])


def together(rules: RuleSet, a: Clause, b: Clause) -> bool:
    """Hai nhánh luật có thể cùng kích hoạt trên cùng một đối tượng không?"""
    given = [*a.bind(rules.representative(a)).given, *b.bind(rules.representative(b)).given]
    return rules.impossible(given, rules.constants(a, b)) is None


def goal_conflicts(raw: dict) -> list[Finding]:
    """Một mục tiêu dinh dưỡng chỉ được một luật đặt hướng ưu tiên."""
    seen, out = {}, []
    for rule in raw["rules"]["rules"]:
        then = rule["exec"]["then"]
        for goal in then["goals"] if then["action"] == "goal_metric" else ():
            if goal in seen:
                out.append(Finding("ambiguous", rule["id"], f"{seen[goal]} và {rule['id']} cùng đặt hướng ưu tiên cho mục tiêu {goal}."))
            seen.setdefault(goal, rule["id"])
    return out


def _order(raw: dict, rules: RuleSet) -> list[Finding]:
    schedule = Schedule(raw, rules.clauses)
    return schedule.problems() + schedule.ties(rules) + goal_conflicts(raw)


# ---------------------------------------------------------------------------
# Hai cửa dùng chính
# ---------------------------------------------------------------------------
def audit(raw: dict) -> Audit:
    """Rà mọi luật đang có: mỗi nhánh được xét như luật mới so với phần còn lại."""
    rules = RuleSet(raw)
    findings = []
    for clause in rules.clauses:
        findings += ClauseCheck(rules, clause, [c for c in rules.clauses if c is not clause]).run()
    findings += _order(raw, rules) + cycles(rules.clauses)
    findings += [f for f in reducible(rules, rules.clauses) if f.clause not in {x.clause for x in findings}]
    return Audit(len(raw["rules"]["rules"]), rules.clauses, findings)


def _grants_nothing(rules: RuleSet, clause: Clause, others: list[Clause]) -> list[Finding]:
    """Luật kết luận đủ điều kiện: ứng viên sạch thì R09 đã cho, ứng viên bị loại thì kết luận nghiêm hơn thắng."""
    _, head = _symbol(clause.head[0], dict(clause.types))
    default = next((c for c in others if c.rule_id != clause.rule_id and _symbol(c.head[0], dict(c.types))[1] == head
                    and all(x.startswith(NEG) for x in c.derived) and not c.given), None)
    if not head.startswith(ELIGIBLE) or default is None:
        return []
    stricter = {head.replace(ELIGIBLE, status, 1) for status in (REJECTED, REVIEW)}
    hits = dict.fromkeys(c.rule_id for c in others if _symbol(c.head[0], dict(c.types))[1] in stricter and together(rules, clause, c))
    clash = f" Khi {', '.join(hits)} cùng kích hoạt thì kết luận nghiêm hơn thắng." if hits else ""
    return [Finding("idle", clause.id, f"{default.rule_id} đã cho đủ điều kiện mọi ứng viên không bị loại hay cần xem lại.{clash}")]


def try_rule(raw: dict, rule: dict) -> Trial:
    """Xét một luật mới. Trùng mã với luật đang có thì coi là bản sửa và thay luật cũ."""
    rule = {**DEFAULTS, **rule}
    kept = [r for r in raw["rules"]["rules"] if r["id"] != rule["id"]]
    trial = Trial(rule["id"], REFUSED, replaces=len(kept) < len(raw["rules"]["rules"]))
    trial.findings = _syntax(raw, rule)
    if trial.findings:
        return trial
    changed = {**raw, "rules": {**raw["rules"], "rules": [*kept, rule]}}
    rules = RuleSet(changed)
    trial.clauses = [c for c in rules.clauses if c.rule_id == rule["id"]]
    others = [c for c in rules.clauses if c.rule_id != rule["id"]]
    for check in (_alone, _effects, _new_problems, _advice):
        trial.findings += check(rules, trial.clauses, others, raw, changed)
        if any(f.blocking for f in trial.findings):
            trial.findings = [f for f in trial.findings if f.kind != "idle"]
            return trial
    useless = {f.clause for f in trial.findings if f.kind in ("redundant", "idle")}
    trial.verdict = REDUNDANT if {c.id for c in trial.clauses} <= useless else ACCEPTED
    if trial.verdict == REDUNDANT:           # hai luật tương đương thì giữ luật cũ
        trial.findings = [f for f in trial.findings if f.kind in ("redundant", "idle")]
    return trial


def _syntax(raw: dict, rule: dict) -> list[Finding]:
    phases = {p for step in raw["rules"]["evaluation_plan"] for p in re.findall(r"[a-z_]+", step)}
    problems = check_exec(rule, raw, phases)
    if type(rule["priority"]) is not int:
        problems.append("priority phải là số nguyên")
    return [Finding("invalid", str(rule["id"]), p) for p in problems]


def _alone(rules, new, others, *_) -> list[Finding]:
    """Đặt luật mới cạnh tập luật cũ: ba thuật toán của BTTH3."""
    out = []
    for clause in new:
        found = ClauseCheck(rules, clause, [c for c in rules.clauses if c is not clause]).run()
        out += found or _grants_nothing(rules, clause, others)
    return out


def _effects(rules, new, others, *_) -> list[Finding]:
    """Nhìn từ phía luật cũ: luật mới có luôn nói ngược lại, hoặc làm luật cũ thành thừa không."""
    out, rule_id = [], new[0].rule_id
    for old in others:
        check = ClauseCheck(rules, old, [c for c in rules.clauses if c is not old])
        if found := check.contradiction():
            out.append(Finding("contradiction", rule_id, f"Mỗi khi {old.id} kích hoạt, luật mới kết luận ngược lại.", found.steps))
        elif found := check.redundant():
            out.append(Finding("supersedes", rule_id, f"{old.id} không còn cần thiết: {found.message}", found.steps))
    return out


def _new_problems(rules, _new, _others, raw, changed) -> list[Finding]:
    """Lỗi thứ tự và trùng ưu tiên chỉ xuất hiện sau khi thêm luật."""
    before = {(f.clause, f.message) for f in _order(raw, RuleSet(raw))}
    return [f for f in _order(changed, rules) if (f.clause, f.message) not in before]


def _advice(rules, new, *_) -> list[Finding]:
    """Nhắc thêm, không chặn luật: chu trình yếu và điều kiện bỏ được."""
    names = {c.id for c in new}
    return [f for f in cycles(rules.clauses) if names & set(f.clause.split(", "))] + reducible(rules, rules.clauses, names)
