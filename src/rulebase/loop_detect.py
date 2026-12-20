"""THUẬT TOÁN 3: PHÁT HIỆN VÒNG LẶP (dùng bao đóng, theo slide BTTH3)
Từ BTTH3, Bùi Huy Chương cài đặt.

  R: tập luật sẵn có, r: X -> Y là luật mới cần thêm vào.
  Bước 1. Tính (Y)+_R.
  Bước 2. Nếu X ⊆ (Y)+_R thì luật r gây ra vòng lặp suy diễn.

Mở rộng:
  - scan_kb(): áp dụng thuật toán cho từng luật có sẵn (xem r như luật mới thêm vào R \\ {r})
    để phát hiện vòng lặp ngay trong CSTT.
  - dependency_cycles(): đồ thị phụ thuộc (cạnh a -> b nếu có luật với a ∈ VT, b ∈ VP),
    tìm thành phần liên thông mạnh (Tarjan). Phát hiện cả các chu trình "yếu" cần thêm
    sự kiện khác mới khép kín - loại mà phép thử bao đóng không bắt được.
"""
from __future__ import annotations

import re
import sys
from collections import defaultdict

from rulebase.logic import closure, without


def check_rule(rule, base):
    """Trả về (gây vòng lặp?, bao đóng (Y)+_base, nhánh vế trái bị khép kín)."""
    cl = closure(rule.rhs, base)
    for alt in rule.alternatives():
        if set(alt) <= cl.set:
            return True, cl, alt
    return False, cl, None


def scan_kb(rules):
    log, loops = [], []
    for r in rules:
        is_loop, cl, alt = check_rule(r, without(rules, r))
        if is_loop:
            loops.append(r.id)
            log.append({"rule": r.id, "loop": True, "closure": cl.facts,
                        "msg": f"Xét {r}: ({', '.join(r.rhs)})+ trên R\\{{{r.id}}} = {cl} ⊇ VT = "
                               f"{{{', '.join(alt)}}} → {r.id} GÂY VÒNG LẶP"})
        else:
            log.append({"rule": r.id, "loop": False, "closure": cl.facts,
                        "msg": f"Xét {r}: ({', '.join(r.rhs)})+ trên R\\{{{r.id}}} = {cl} "
                               f"không chứa VT({r.id}) → không gây vòng lặp"})
    return loops, log


def dependency_cycles(rules):
    """Tarjan SCC trên đồ thị phụ thuộc sự kiện. Trả về danh sách chu trình:
    mỗi phần tử {"facts": [...], "rules": [...]} (các luật có cạnh nằm trong chu trình)."""
    adj = defaultdict(set)
    edge_rules = defaultdict(set)
    nodes = set()
    for r in rules:
        for alt in r.alternatives():
            for a in alt:
                for b in r.rhs:
                    if b in alt:            # b đã có sẵn ở vế trái: không phải phụ thuộc thật
                        continue
                    adj[a].add(b)
                    edge_rules[(a, b)].add(r.id)
                    nodes.update((a, b))

    index, low, onstack, stack, sccs = {}, {}, set(), [], []
    counter = [0]

    def strong(v):                      # Tarjan (đệ quy; CSTT cỡ vài nghìn luật vẫn ổn)
        index[v] = low[v] = counter[0]
        counter[0] += 1
        stack.append(v)
        onstack.add(v)
        for w in sorted(adj[v]):
            if w not in index:
                strong(w)
                low[v] = min(low[v], low[w])
            elif w in onstack:
                low[v] = min(low[v], index[w])
        if low[v] == index[v]:
            comp = []
            while True:
                w = stack.pop()
                onstack.discard(w)
                comp.append(w)
                if w == v:
                    break
            sccs.append(comp)

    sys.setrecursionlimit(max(10000, 4 * len(nodes) + 100))
    for v in sorted(nodes):
        if v not in index:
            strong(v)

    cycles = []
    for comp in sccs:
        cs = set(comp)
        if len(comp) == 1 and comp[0] not in adj[comp[0]]:
            continue
        rids = sorted({rid for (a, b), ids in edge_rules.items() if a in cs and b in cs for rid in ids},
                      key=_rule_key)
        cycles.append({"facts": sorted(comp), "rules": rids})
    return cycles


def _rule_key(rid):
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", rid)]
