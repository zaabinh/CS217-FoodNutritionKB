"""THUẬT TOÁN 2: LOẠI BỎ LUẬT MÂU THUẪN (theo slide BTTH3)
Từ BTTH3, Võ Hoài Chiều cài đặt.

  1. Kiểm tra luật r: X -> Y có mâu thuẫn với R \\ {r} không?
       1.1 R' = R \\ {r}
       1.2 Tính (X)+_R'
       1.3 Nếu ¬Y ∈ (X)+_R'  thì r mâu thuẫn với R'; ngược lại không mâu thuẫn.
  2. Loại bỏ luật mâu thuẫn: xét lần lượt từng r ∈ R; nếu r mâu thuẫn với R \\ {r}
     thì R := R \\ {r}  (R được cập nhật ngay, nên các luật xét sau dùng R mới).

Bổ sung: hidden_conflicts() tìm các cặp {p, ¬p} cùng xuất hiện trong bao đóng vế trái
của một luật - dạng mâu thuẫn "gián tiếp" mà phép kiểm tra từng luật ở trên không bắt được.
"""
from __future__ import annotations

from rulebase.logic import closure, negate, without


def check_rule(rule, base):
    """Kiểm tra r có mâu thuẫn với tập luật `base` không.
    Trả về (danh sách sự kiện y ∈ Y mà ¬y ∈ (X)+, bao đóng đã tính)."""
    conflicts, cls = [], []
    for alt in rule.alternatives():
        cl = closure(alt, base)
        cls.append(cl)
        for y in rule.rhs:
            if negate(y) in cl and y not in conflicts:
                conflicts.append(y)
    return conflicts, cls[0] if len(cls) == 1 else cls


def remove_contradictions(rules):
    R = list(rules)
    log, removed = [], []
    for r in list(rules):
        if not any(x is r for x in R):
            continue
        others = without(R, r)
        conflicts, cl = check_rule(r, others)
        cl_str = str(cl) if not isinstance(cl, list) else " | ".join(map(str, cl))
        if conflicts:
            R = others
            removed.append(r.id)
            neg = ", ".join(negate(y) for y in conflicts)
            log.append({"rule": r.id, "contradictory": True, "closure": cl_str,
                        "msg": f"Xét {r}: ({r.lhs_str()})+ trên R\\{{{r.id}}} = {cl_str} chứa {neg} "
                               f"→ {r.id} MÂU THUẪN ⇒ loại {r.id}"})
        else:
            log.append({"rule": r.id, "contradictory": False, "closure": cl_str,
                        "msg": f"Xét {r}: ({r.lhs_str()})+ trên R\\{{{r.id}}} = {cl_str} "
                               f"không chứa {', '.join(negate(y) for y in r.rhs)} → không mâu thuẫn"})
    return R, removed, log


def hidden_conflicts(rules):
    """Với mỗi luật, nếu bao đóng vế trái (trên toàn bộ R) chứa cả p và ¬p thì báo cáo."""
    found = []
    seen = set()
    for r in rules:
        for alt in r.alternatives():
            cl = closure(alt, rules)
            pairs = sorted({p for p in cl.set if not p.startswith("¬") and negate(p) in cl})
            key = (tuple(sorted(alt)), tuple(pairs))
            if pairs and key not in seen:
                seen.add(key)
                found.append({"from": list(alt), "pairs": pairs, "closure": cl.facts})
    return found
