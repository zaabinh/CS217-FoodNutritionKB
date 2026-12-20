"""THUẬT TOÁN 1: TỐI ƯU TẬP LUẬT DẪN (theo slide BTTH3)
Từ BTTH3, Nguyễn Thái Bảo cài đặt.

  Bước 1. Rút gọn vế phải: loại khỏi VP(r) các sự kiện đã có ở VT(r); VP rỗng -> loại r.
  Bước 2. Phân rã luật: X1 v X2 v ... v Xn -> Y  thành  Xi -> Y (i = 1..n);
          đồng thời tách vế phải dạng hội X -> Y1, ..., Ym thành các luật X -> Yj
          (dạng chuẩn một kết luận, để Bước 3 xét được "VP(r) ∈ BaoĐóng").
  Bước 3. Loại luật thừa: nếu VP(r) ⊆ (VT(r))+ trên R \\ {r} thì R := R \\ {r}.
  Bước 4. Rút gọn vế trái: với r: X -> Y và mỗi Ai ∈ X, đặt r1: X - Ai -> Y,
          S = (R \\ {r}) ∪ {r1}.
            - criterion="slide" (mặc định, đúng như slide):
                  nếu (X - Ai)+_S = (X)+_R  thì loại Ai khỏi X.
            - criterion="strict" (tiêu chí chuẩn, bảo toàn tương đương R ≡ R'):
                  nếu Y ⊆ (X - Ai)+_R      thì loại Ai khỏi X.
  Bước 5 (bổ sung, tùy chọn). Sau khi rút gọn vế trái có thể phát sinh luật thừa mới
          -> chạy lại Bước 3 một lần.
"""
from __future__ import annotations

from rulebase.logic import Rule, closure, fmt_set, without


def equivalent(R1, R2):
    """Kiểm tra R1 ≡ R2: mọi luật của R2 suy diễn được từ R1 và ngược lại.
    Trả về (True/False, luật của R2 không suy được từ R1, luật của R1 không suy được từ R2)."""
    def missing(A, B):          # các luật của B không suy được từ A
        out = []
        for r in B:
            if not all(set(r.rhs) <= closure(alt, A).set for alt in r.alternatives()):
                out.append(r.id)
        return out
    m12, m21 = missing(R1, R2), missing(R2, R1)
    return (not m12 and not m21), m12, m21


def _ev(log, step, rule_id, action, msg, **extra):
    e = {"step": step, "rule": rule_id, "action": action, "msg": msg}
    e.update(extra)
    log.append(e)


# ----------------------------------------------------------------------------
def step1_reduce_rhs(rules, log):
    out = []
    for r in rules:
        # với luật tuyển, A chỉ chắc chắn đúng khi A có mặt trong MỌI nhánh vế trái
        lhs_all = set.intersection(*(set(a) for a in r.alternatives())) if r.alternatives() else set()
        dropped = [a for a in r.rhs if a in lhs_all]
        if dropped:
            new_rhs = tuple(a for a in r.rhs if a not in lhs_all)
            if not new_rhs:
                _ev(log, 1, r.id, "remove_rule",
                    f"{r}: mọi sự kiện vế phải đều thuộc vế trái → VP rỗng → loại {r.id}",
                    dropped=dropped)
                continue
            nr = r.copy(rhs=new_rhs)
            _ev(log, 1, r.id, "reduce_rhs",
                f"{r}: {', '.join(dropped)} ∈ VT({r.id}) → loại khỏi vế phải ⇒ {nr}",
                dropped=dropped)
            r = nr
        out.append(r)
    if not any(e["step"] == 1 for e in log):
        _ev(log, 1, None, "none", "Không có luật nào có sự kiện ở vế phải trùng với vế trái.")
    return out


def step2_decompose(rules, log, split_rhs=True):
    out = []
    for r in rules:
        parts = []
        if r.is_disjunctive:
            n = len(r.disj)
            for i, alt in enumerate(r.disj):
                rhs = tuple(a for a in r.rhs if a not in alt)   # chuẩn hóa lại như Bước 1
                if rhs:
                    parts.append(Rule(f"{r.id}{chr(ord('a') + i)}" if n <= 26 else f"{r.id}_{i + 1}", alt, rhs))
            _ev(log, 2, r.id, "split_disj",
                f"{r}: vế trái dạng tuyển → phân rã thành " + "; ".join(str(p) for p in parts),
                into=[p.id for p in parts])
        else:
            parts = [r]
        for p in parts:
            if split_rhs and len(p.rhs) > 1:
                subs = [Rule(f"{p.id}.{j + 1}", p.lhs, (y,)) for j, y in enumerate(p.rhs)]
                _ev(log, 2, p.id, "split_rhs",
                    f"{p}: vế phải có {len(p.rhs)} sự kiện → tách thành " + "; ".join(str(s) for s in subs),
                    into=[s.id for s in subs])
                out.extend(subs)
            else:
                out.append(p)
    if not any(e["step"] == 2 for e in log):
        _ev(log, 2, None, "none", "Không cần phân rã (không có luật tuyển ở vế trái hay luật nhiều kết luận).")
    return out


def step3_remove_redundant(rules, log, step=3):
    R = list(rules)
    removed = []
    for r in list(R):
        others = without(R, r)
        cl = closure(r.lhs, others)
        if set(r.rhs) <= cl.set:
            R = others
            removed.append(r.id)
            _ev(log, step, r.id, "remove_redundant",
                f"Xét {r}: ({', '.join(r.lhs)})+ trên R\\{{{r.id}}} = {cl} chứa {', '.join(r.rhs)} "
                f"→ {r.id} là luật thừa ⇒ loại {r.id}",
                closure=cl.facts, trace=cl.steps)
        else:
            _ev(log, step, r.id, "keep",
                f"Xét {r}: ({', '.join(r.lhs)})+ trên R\\{{{r.id}}} = {cl} không chứa "
                f"{', '.join(y for y in r.rhs if y not in cl)} → không thừa",
                closure=cl.facts)
    return R, removed


def step4_reduce_lhs(rules, log, criterion="slide"):
    R = list(rules)
    changed = []
    for idx in range(len(R)):
        r = R[idx]
        if len(r.lhs) <= 1:
            continue
        for ai in list(r.lhs):
            if len(r.lhs) <= 1:
                break
            x_minus = tuple(a for a in r.lhs if a != ai)
            r1 = r.copy(lhs=x_minus)
            S = R[:idx] + [r1] + R[idx + 1:]
            if criterion == "slide":
                left = closure(x_minus, S)
                right = closure(r.lhs, R)
                ok = left == right
                detail = (f"đặt {r1}: ({', '.join(x_minus)})+_S = {left} "
                          f"{'=' if ok else '≠'} ({', '.join(r.lhs)})+_R = {right}")
            else:  # strict
                left = closure(x_minus, R)
                ok = set(r.rhs) <= left.set
                detail = (f"({', '.join(x_minus)})+_R = {left} "
                          f"{'chứa' if ok else 'không chứa'} {', '.join(r.rhs)}")
            if ok:
                _ev(log, 4, r.id, "drop_lhs", f"Xét {r}: {detail} → loại {ai} khỏi vế trái ⇒ {r1}",
                    dropped=ai)
                changed.append((r.id, ai))
                R[idx] = r1
                r = r1
            else:
                _ev(log, 4, r.id, "keep_lhs", f"Xét {r}: {detail} → giữ {ai}")
    if not any(e["step"] == 4 for e in log):
        _ev(log, 4, None, "none", "Mọi luật đều có vế trái 1 sự kiện → không cần rút gọn vế trái.")
    return R, changed


# ----------------------------------------------------------------------------
def optimize(rules, criterion="slide", split_rhs=True, recheck=True):
    """Chạy đủ 4 bước (+ bước 5 tùy chọn). Trả về (tập luật tối ưu, nhật ký, thống kê)."""
    log = []
    R = [r.copy() for r in rules]
    n0 = len(R)
    R = step1_reduce_rhs(R, log)
    R = step2_decompose(R, log, split_rhs=split_rhs)
    n_after2 = len(R)
    R, removed3 = step3_remove_redundant(R, log, step=3)
    R, changed4 = step4_reduce_lhs(R, log, criterion=criterion)
    removed5 = []
    if recheck and changed4:
        sub = []
        R, removed5 = step3_remove_redundant(R, sub, step=5)
        log.extend(e for e in sub if e["action"] == "remove_redundant")
        if not removed5:
            _ev(log, 5, None, "none", "Kiểm tra lại sau Bước 4: không phát sinh luật thừa mới.")
    stats = {
        "n_input": n0,
        "n_after_step2": n_after2,
        "removed_redundant": removed3 + removed5,
        "lhs_reduced": [f"{rid}(-{a})" for rid, a in changed4],
        "n_output": len(R),
        "criterion": criterion,
    }
    return R, log, stats
