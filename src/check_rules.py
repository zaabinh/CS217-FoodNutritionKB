"""Kiểm tra tính nhất quán của tập luật bằng ba thuật toán của BTTH3.

Chạy:  python src/check_rules.py                          rà các luật đang có và đối chiếu với engine
       python src/check_rules.py --rule TEP.json          thử một luật mới trước khi thêm vào kb/rules.json
       python src/check_rules.py --show                   in thêm mọi luật dạng X → Y
Mã thoát 1 khi tập luật có vấn đề hoặc luật mới bị từ chối.
"""
from __future__ import annotations

import argparse
import json
import sys

from engine import Engine
from kb_loader import KnowledgeBase
from rulebase.checks import ACCEPTED, DEFAULTS, REFUSED, VERDICTS, audit, try_rule
from rulebase.compare import impact, mismatches

SHOWN = 4                      # số ứng viên đổi trạng thái được kể tên cho mỗi hồ sơ


def print_findings(findings) -> None:
    for f in findings:
        print(f"  {f.label} ({f.clause}): {f.message}")
        for step in f.steps:
            print(f"      {step}")


def print_clauses(clauses) -> None:
    for clause in clauses:
        print(f"  {clause.rule()}")


def check_existing(engine: Engine, show: bool) -> int:
    result = audit(engine.kb.raw)
    print(f"Tập luật: {result.rules} luật, {len(result.clauses)} nhánh dạng X → Y.")
    if show:
        print_clauses(result.clauses)
    if result.ok:
        print("Không có mâu thuẫn, vòng lặp, luật thừa, điều kiện thừa hay luật đọc giá trị chưa được tính.")
    else:
        print(f"Có {len(result.findings)} vấn đề:")
        print_findings(result.findings)
    users = [u["id"] for u in engine.kb.items("user_profile")]
    wrong = {u: found for u in users if (found := mismatches(engine, u))}
    if wrong:
        print("Bao đóng và engine cho trạng thái khác nhau:")
        for user, found in wrong.items():
            print(f"  {user}: " + "; ".join(f"{item} ({a} / {b})" for item, a, b in found[:SHOWN]))
    else:
        print(f"Đối chiếu engine: bao đóng cho cùng trạng thái ở mọi ứng viên của {len(users)} hồ sơ mẫu.")
    return 0 if result.ok and not wrong else 1


def check_new(engine: Engine, rule: dict) -> int:
    rule = {**DEFAULTS, **rule}
    trial = try_rule(engine.kb.raw, rule)
    print(f"{trial.rule_id}: {rule.get('name', 'luật mới')}" + (" (thay luật cùng mã)" if trial.replaces else ""))
    print_clauses(trial.clauses)
    print(f"Kết luận: {VERDICTS[trial.verdict]}")
    print_findings(trial.findings)
    if trial.verdict == ACCEPTED:
        print_impact(engine, rule)
    return 1 if trial.verdict == REFUSED else 0


def print_impact(engine: Engine, rule: dict) -> None:
    users = {u["id"]: u["name"] for u in engine.kb.items("user_profile")}
    print("Tác động lên các hồ sơ mẫu nếu thêm luật:")
    for user, changes in impact(engine, rule, list(users)).items():
        names = ", ".join(engine.kb.name(item) for item, _, _ in changes[:SHOWN])
        more = f" và {len(changes) - SHOWN} ứng viên khác" if len(changes) > SHOWN else ""
        print(f"  {users[user]}: " + (f"{len(changes)} ứng viên đổi trạng thái ({names}{more})" if changes else "không đổi"))


def read_rule(path: str) -> dict:
    """Đọc tệp luật; báo lỗi dễ hiểu thay vì vết lỗi Python."""
    try:
        with open(path, encoding="utf-8-sig") as f:
            rule = json.load(f)
    except OSError as exc:
        raise SystemExit(f"Không đọc được tệp luật: {exc}") from None
    except ValueError as exc:
        raise SystemExit(f"Tệp luật không phải JSON hợp lệ: {exc}") from None
    if not isinstance(rule, dict):
        raise SystemExit("Tệp luật phải chứa đúng một object, giống một phần tử trong kb/rules.json.")
    return rule


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Kiểm tra tính nhất quán của tập luật.")
    parser.add_argument("--rule", metavar="TEP.json", help="thử một luật mới")
    parser.add_argument("--show", action="store_true", help="in mọi luật dạng X → Y")
    args = parser.parse_args(argv)
    rule = read_rule(args.rule) if args.rule else None
    engine = Engine(KnowledgeBase.from_dir())
    return check_existing(engine, args.show) if rule is None else check_new(engine, rule)


if __name__ == "__main__":
    sys.exit(main())
