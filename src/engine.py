"""Bộ máy suy diễn tiến (forward chaining) cho CSTT dinh dưỡng.

Engine không chứa tri thức miền: mọi luật được đọc từ ``kb/rules.json`` (trường
``exec``). Engine chỉ hiện thực các loại điều kiện và hành động khai báo trong
``rule_dsl.py``; thêm luật cùng loại không cần sửa mã nguồn.

Thứ tự xử lý đọc từ ``rules.json#evaluation_plan``:
  validate_structure -> hard_constraints + propagation (lặp tới điểm cố định)
  -> aggregation (R06, R11, R12) -> goal_checks + propagation (R12R) -> eligibility (R10)
  -> reporting (R19) -> ranking (khi truy vấn so sánh ứng viên).
Bối cảnh ăn (meal_type, available_ingredients, people_count) truyền qua ``infer(..., context)``;
kết quả bối cảnh lưu riêng ở ``context_checks``, tách khỏi lỗi an toàn thực phẩm.
Trong một pha, luật priority lớn được xét trước; cùng priority thì theo mã luật.
Mỗi kết luận lưu một Justification: mã luật, lý do, tiền đề (ID Facts) và
thành phần con (nếu được lan truyền) để giải thích.
"""
from __future__ import annotations

import math
import re
from collections import defaultdict
from dataclasses import dataclass

from kb_loader import FALSE, TRUE, UNKNOWN, KnowledgeBase
from meal_templates import roles_for_time, structure_problems, time_problems
from nutrition_needs import derive_nutrition_needs
from rule_dsl import MATCHING_ACTIONS, CompiledExpr, compare, is_var
from validate_kb import errors_only, validate

REJECTED, REVIEW, ELIGIBLE = "rejected", "requires_review", "eligible_in_model"
SEVERITY = {REJECTED: 2, REVIEW: 1, ELIGIBLE: 0}
QUERY_PHASES = {"ranking"}
MODES = ("default", "legacy_demo")
CONTEXT_KEYS = ("meal_type", "available_ingredients", "people_count")
MEAL_TYPES = ("breakfast", "lunch", "dinner")


def validate_context(kb: KnowledgeBase, context: dict | None) -> dict | None:
    """Chuẩn hóa bối cảnh ăn; None giữ truy vấn cũ. Ném ValueError khi sai dạng.

    Yêu cầu đúng ba trường. available_ingredients: ID Food (khử trùng, ID lạ báo lỗi, rỗng = không có gì).
    people_count: số nguyên dương, không nhận bool.
    """
    if context is None:
        return None
    if not isinstance(context, dict) or set(context) != set(CONTEXT_KEYS):
        raise ValueError(f"context cần đúng ba trường {CONTEXT_KEYS}, nhận {sorted(context) if isinstance(context, dict) else context!r}")
    if context["meal_type"] not in MEAL_TYPES:
        raise ValueError(f"meal_type phải thuộc {MEAL_TYPES}")
    n = context["people_count"]
    if isinstance(n, bool) or not isinstance(n, int) or n <= 0:
        raise ValueError("people_count phải là số nguyên dương")
    available = context["available_ingredients"]
    if not isinstance(available, list):
        raise ValueError("available_ingredients phải là danh sách ID Food")
    unknown = [f for f in available if kb.concept_of.get(f) != "food"]
    if unknown:
        raise ValueError(f"ID Food không tồn tại: {unknown}")
    return {"meal_type": context["meal_type"], "available_ingredients": sorted(set(available)), "people_count": n}


class KBValidationError(Exception):
    """CSTT có lỗi cấu trúc nên không bắt đầu suy diễn."""

    def __init__(self, issues):
        self.issues = issues
        shown = "; ".join(f"{i.code} @ {i.where}" for i in issues[:5])
        super().__init__(f"CSTT có {len(issues)} lỗi, không chạy suy diễn: {shown}")


@dataclass(frozen=True)
class Justification:
    rule_id: str
    value: str
    reason: str
    detail: str | None = None
    premises: tuple = ()
    via: str | None = None
    relation: str | None = None
    notes: tuple = ()

    def key(self):
        return (self.rule_id, self.value, self.reason, self.detail, self.premises, self.via)


class InferenceResult:
    """Kết luận suy ra cho một người dùng."""

    def __init__(self, kb: KnowledgeBase, user_id: str):
        self.kb = kb
        self.user_id = user_id
        self.justifications: dict[str, list[Justification]] = defaultdict(list)
        self._keys: dict[str, set] = defaultdict(set)
        self.nutrients: dict[str, dict] = {}
        self.missing: dict[str, dict] = {}
        self.nutrient_basis: dict[str, str] = {}
        self.nutrient_inputs: dict[str, list] = {}
        self.user_values: dict[str, dict] = {}
        self.item_values: dict[str, dict] = defaultdict(dict)
        self.uncounted: dict[str, list] = {}
        self.estimate_label: str | None = None
        self.coverage: dict[str, dict] = {}
        self.context: dict | None = None
        self.context_checks: dict[str, dict] = {}
        self.firings: list[dict] = []
        self.notes: list[dict] = []

    def add(self, item: str, just: Justification) -> bool:
        key = just.key()
        if key in self._keys[item]:
            return False
        self._keys[item].add(key)
        self.justifications[item].append(just)
        return True

    def status(self, item: str) -> str | None:
        values = [j.value for j in self.justifications.get(item, [])]
        if not values:
            return None
        return max(values, key=lambda v: SEVERITY[v])

    def by_value(self, item: str, value: str | None = None) -> list[Justification]:
        value = value or self.status(item)
        return [j for j in self.justifications.get(item, []) if j.value == value]

    def reasons(self, item: str, value: str | None = None) -> list[str]:
        out = []
        for j in self.by_value(item, value):
            if j.reason not in out:
                out.append(j.reason)
        return out

    def details(self, item: str, value: str | None = None) -> list[str]:
        out = []
        for j in self.by_value(item, value):
            if j.detail and j.detail not in out:
                out.append(j.detail)
        return out

    def origin(self, item: str, just: Justification) -> tuple[list[str], Justification]:
        """Đi theo chuỗi R02 xuống thành phần gốc; trả về (đường dẫn gốc->item, luật gốc)."""
        path = [item]
        seen = {item}
        while just.via is not None and just.via not in seen:
            child = just.via
            path.append(child)
            seen.add(child)
            nxt = next((j for j in self.justifications.get(child, [])
                        if j.value == just.value and j.reason == just.reason and j.detail == just.detail), None)
            if nxt is None:
                break
            just = nxt
        return list(reversed(path)), just

    def path(self, item: str, value: str | None = None) -> list[str]:
        firsts = self.by_value(item, value)
        return self.origin(item, firsts[0])[0] if firsts else [item]

    def origins(self, item: str, value: str | None = None) -> list[dict]:
        """Các luật gốc (không phải lan truyền) dẫn tới trạng thái của item."""
        out, seen = [], set()
        for j in self.by_value(item, value):
            path, root = self.origin(item, j)
            key = (root.rule_id, root.reason, root.detail, path[0])
            if key in seen:
                continue
            seen.add(key)
            out.append({"rule_id": root.rule_id, "reason": root.reason, "detail": root.detail,
                        "origin": path[0], "path": path, "premises": list(root.premises), "notes": list(root.notes)})
        return out

    def rules_fired(self, item: str) -> list[str]:
        ids = set()
        for j in self.justifications.get(item, []):
            ids.add(j.rule_id)
            if j.via:
                ids.update(o["rule_id"] for o in self.origins(item, j.value))
        return sorted(ids)


class Engine:
    """Bộ máy suy diễn.

    mode: "default" hoặc "legacy_demo" (R12 max(nhu cầu − 500, sàn), R14 cấp Dish ít kcal hơn).
    approved_targets: {user_id: {"weight_goal", "kcal", "source", "label"}} — bảng mục tiêu kcal đã duyệt
    cho thử nghiệm, tách khỏi hồ sơ; mặc định không dùng (None).
    """

    def __init__(self, kb: KnowledgeBase, validate_first: bool = True, mode: str = "default",
                 approved_targets: dict | None = None):
        if mode not in MODES:
            raise ValueError(f"mode phải thuộc {MODES}")
        self.mode = mode
        self.approved_targets = approved_targets or {}
        if validate_first:
            errors = errors_only(validate(kb.raw))
            if errors:
                raise KBValidationError(errors)
        self.kb = kb
        self.rules = kb.rules
        self._exprs: dict[str, CompiledExpr] = {}
        known = {r["phase"] for r in self.rules}
        self.plan = []
        for step in kb.evaluation_plan:
            phases = [p for p in re.findall(r"[a-z_]+", step) if p in known]
            if phases:
                self.plan.append((tuple(phases), "fixed point" in step))

    # ----- tiện ích -------------------------------------------------------
    def _rules_in(self, phases) -> list[dict]:
        return sorted((r for r in self.rules if r["phase"] in phases), key=lambda r: (-r["priority"], r["id"]))

    def _action(self, rule) -> str:
        return rule["exec"]["then"]["action"]

    def _compiled(self, text: str) -> CompiledExpr:
        if text not in self._exprs:
            self._exprs[text] = CompiledExpr(text)
        return self._exprs[text]

    @staticmethod
    def _val(term, bindings):
        return bindings.get(term) if is_var(term) else term

    def _resolve_path(self, ref: str, bindings):
        var, _, rest = ref.partition(".")
        entity = bindings.get(var)
        return self.kb.attr(entity, rest) if entity else None

    def children_relations(self) -> list[str]:
        """Quan hệ cha -> con lấy từ luật lan truyền (R02), không mã hóa cứng."""
        rels = []
        for rule in self.rules:
            if self._action(rule) == "propagate_status":
                rels.extend(r for r in rule["exec"]["then"]["via"] if r not in rels)
        return rels

    def foods_of(self, item: str) -> list[str]:
        """Các food (không trùng) cấu thành item; food trả về chính nó."""
        if self.kb.concept_of.get(item) == "food":
            return [item]
        rels = self.children_relations()
        out, stack, seen = [], [item], set()
        while stack:
            current = stack.pop()
            for rel in rels:
                for e in self.kb.objects(rel, current):
                    child = e["object_id"]
                    if child in seen:
                        continue
                    seen.add(child)
                    if self.kb.concept_of.get(child) == "food":
                        out.append(child)
                    else:
                        stack.append(child)
        return sorted(out)

    def dishes_of(self, item: str) -> list[str]:
        """Các dish (không trùng) trong item; dish trả về chính nó, food trả rỗng."""
        concept = self.kb.concept_of.get(item)
        if concept == "dish":
            return [item]
        meals = [item] if concept == "meal" else [e["object_id"] for e in self.kb.objects("contains_meal", item)]
        return sorted({e["object_id"] for m in meals for e in self.kb.objects("contains_dish", m)})

    def goal_specs(self) -> list[tuple[str, dict]]:
        return [(r["id"], r["exec"]["then"]["goals"]) for r in self._rules_in(QUERY_PHASES)
                if self._action(r) == "goal_metric"]

    # ----- khớp điều kiện -------------------------------------------------
    def _match(self, conds, bindings, res):
        if not conds:
            yield bindings, []
            return
        for b2, p in self._eval(conds[0], bindings, res):
            for b3, p2 in self._match(conds[1:], b2, res):
                yield b3, p + p2

    def _eval(self, cond, b, res):
        kb = self.kb
        if "rel" in cond:
            rel, (s_t, o_t) = cond["rel"], cond["args"]
            truth, where = cond.get("truth", TRUE), cond.get("where", {})
            s, o = self._val(s_t, b), self._val(o_t, b)
            if truth == TRUE:
                if s is not None and o is not None:
                    edge = kb.edge(rel, s, o)
                    edges = [edge] if edge else []
                elif s is not None:
                    edges = kb.objects(rel, s)
                elif o is not None:
                    edges = kb.subjects(rel, o)
                else:
                    edges = kb.edges_of(rel)
                for e in edges:
                    if any(e.get("attributes", {}).get(k) != v for k, v in where.items()):
                        continue
                    nb = dict(b)
                    if is_var(s_t):
                        nb[s_t] = e["subject_id"]
                    if is_var(o_t):
                        nb[o_t] = e["object_id"]
                    yield nb, [e["id"]]
            else:
                spec = kb.relations[rel]
                subjects = [s] if s is not None else [x["id"] for x in kb.items(spec["domain"])]
                objects = [o] if o is not None else [x["id"] for x in kb.items(spec["range"])]
                for si in subjects:
                    for oi in objects:
                        value, premise = kb.holds(rel, si, oi)
                        if value == truth:
                            nb = dict(b)
                            if is_var(s_t):
                                nb[s_t] = si
                            if is_var(o_t):
                                nb[o_t] = oi
                            yield nb, [premise]
        elif "each" in cond:
            var, concept = cond["var"], cond["each"]
            if var in b:
                if kb.concept_of.get(b[var]) == concept:
                    yield b, []
            else:
                for item in kb.items(concept):
                    yield {**b, var: item["id"]}, []
        elif "attr" in cond:
            var, _, path = cond["attr"].partition(".")
            entity = b.get(var)
            if entity is None:
                return
            value = kb.attr(entity, path)
            if compare(cond["op"], value, cond.get("value")):
                yield b, [f"{entity}.{path}={'null' if value is None else value}"]
        elif "expr" in cond:
            expr = self._compiled(cond["expr"])
            value = expr.evaluate(lambda ref: self._resolve_path(ref, b))
            if compare(cond["op"], value, cond.get("value")):
                shown = cond["expr"]
                for ref in expr.refs:
                    v = self._resolve_path(ref, b)
                    shown = shown.replace(ref, "null" if v is None else str(v))
                yield b, [f"{shown} = {'null' if value is None else round(value, 2)}"]
        elif "goal_nutrient" in cond:
            u_t, n_t = cond["goal_nutrient"]
            user = b.get(u_t)
            goal = kb.attr(user, "nutrition_goal")
            for rule_id, goals in self.goal_specs():
                if goal in goals:
                    nutrient = goals[goal]["nutrient"]
                    if is_var(n_t) and n_t in b and b[n_t] != nutrient:
                        continue
                    yield {**b, n_t: nutrient}, [f"{user}.nutrition_goal={goal} cần {nutrient} ({rule_id})"]
        elif "nutrient_value" in cond:
            f_t, n_t = cond["nutrient_value"]
            want_known = cond.get("truth", "known") == "known"
            f, n = self._val(f_t, b), self._val(n_t, b)
            foods = [f] if f is not None else [x["id"] for x in kb.items("food")]
            nutrients = [n] if n is not None else [x["id"] for x in kb.items("nutrient")]
            for fid in foods:
                for nid in nutrients:
                    record = kb.nutrient_content(fid, nid)
                    known = record is not None and record.get("status") == "known"
                    if known == want_known:
                        nb = dict(b)
                        if is_var(f_t):
                            nb[f_t] = fid
                        if is_var(n_t):
                            nb[n_t] = nid
                        yield nb, [record["id"] if record else f"thiếu bản ghi {fid}/{nid}"]
        elif "skipped_seasoning" in cond:
            x_t, v_t = cond["skipped_seasoning"]
            truth, lst, status_key = cond.get("truth", TRUE), cond["list"], cond["status_key"]
            dishes = [self._val(x_t, b)] if self._val(x_t, b) is not None else [d["id"] for d in kb.items("dish")]
            v = self._val(v_t, b)
            for did in dishes:
                for s in (kb.attr(did, "_meta.skipped_seasonings") or []):
                    values = s.get(lst) or []
                    if v is None:
                        candidates = values if truth == TRUE else []
                    else:
                        known = s.get(status_key) == "complete"
                        hit = (v in values) if truth == TRUE else (v not in values and known == (truth == FALSE))
                        candidates = [v] if hit else []
                    for value in candidates:
                        nb = dict(b)
                        if is_var(x_t):
                            nb[x_t] = did
                        if is_var(v_t):
                            nb[v_t] = value
                        yield nb, [f"{did}._meta.skipped_seasonings[{s.get('dom_pos')}]={s.get('name')}"
                                   f" {lst}={values} {status_key}={s.get(status_key)}"]
        elif "user_value" in cond:
            value = res.user_values.get(cond["user_value"], {}).get("value")
            if compare(cond["op"], value, cond.get("value")):
                yield b, [f"{cond['user_value']}={'null' if value is None else value}"]
        elif "status" in cond:
            x_t = cond["status"]
            x = self._val(x_t, b)
            items = [x] if x is not None else list(res.justifications)
            for item in items:
                if res.status(item) == cond["value"]:
                    yield ({**b, x_t: item} if is_var(x_t) else b), [f"status({item})={cond['value']}"]

    # ----- hành động --------------------------------------------------------
    def _fire(self, rule, res) -> bool:
        action = self._action(rule)
        if action in MATCHING_ACTIONS:
            return self._fire_matching(rule, res)
        handler = {
            "propagate_status": self._fire_propagate,
            "aggregate_nutrients": self._fire_aggregate,
            "energy_requirement": self._fire_energy_requirement,
            "energy_target": self._fire_energy_target,
            "set_eligible": self._fire_eligible,
            "check_meal_template": self._fire_check_meal_template,
            "needs_coverage": self._fire_needs_coverage,
        }.get(action)
        return handler(rule, res) if handler else False

    def _log(self, res, rule, item, summary):
        res.firings.append({"rule_id": rule["id"], "phase": rule["phase"], "item": item, "summary": summary})

    def _fire_matching(self, rule, res) -> bool:
        ex, then = rule["exec"], rule["exec"]["then"]
        changed = False
        for branch in ex.get("when_any") or [{}]:
            conds = ex.get("when", []) + branch.get("when", [])
            target_term = branch.get("target", then.get("target"))
            for b, premises in self._match(conds, {"?u": res.user_id}, res):
                target = self._val(target_term, b)
                notes = ()
                note_if = then.get("note_if")
                if note_if:
                    hit = next(self._match(note_if["when"], b, res), None)
                    if hit is not None:
                        notes = (f"{note_if['note']} [{', '.join(hit[1])}]",)
                just = Justification(rule["id"], then["value"], then["reason"], branch.get("detail"),
                                     tuple(premises), notes=notes)
                if res.add(target, just):
                    changed = True
                    self._log(res, rule, target, f"{then['value']}: {then['reason']}"
                              + (f"/{branch['detail']}" if branch.get("detail") else ""))
                    if notes:
                        res.notes.append({"rule_id": rule["id"], "item": target, "note": notes[0]})
        return changed

    def _fire_propagate(self, rule, res) -> bool:
        then = rule["exec"]["then"]
        order = then.get("order", [REJECTED, REVIEW])
        changed = False
        for rel in then["via"]:
            for e in self.kb.edges_of(rel):
                parent, child = e["subject_id"], e["object_id"]
                for j in list(res.justifications.get(child, [])):
                    if j.value not in order:
                        continue
                    nj = Justification(rule["id"], j.value, j.reason, j.detail, (e["id"],), via=child, relation=rel)
                    if res.add(parent, nj):
                        changed = True
                        self._log(res, rule, parent, f"{j.value} từ {child} ({rel})")
        return changed

    def _fire_aggregate(self, rule, res) -> bool:
        if res.nutrients:
            return False
        kb = self.kb
        nutrients = [n["id"] for n in kb.items("nutrient")]
        basis = kb.comparison_basis
        for food in kb.items("food"):
            fid = food["id"]
            res.nutrients[fid] = {n: kb.nutrient_value(fid, n) for n in nutrients}
            res.missing[fid] = {}
            for n in nutrients:
                if res.nutrients[fid][n] is None:
                    record = kb.nutrient_content(fid, n)
                    res.missing[fid][n] = [record["id"] if record else f"{fid}/{n}"]
            res.nutrient_basis[fid] = basis.get("food", "per_100g")
        for step in rule["exec"]["then"]["steps"]:
            for parent in kb.items(step["concept"]):
                pid = parent["id"]
                totals = {n: 0.0 for n in nutrients}
                missing = defaultdict(list)
                inputs = []
                for e in kb.objects(step["via"], pid):
                    child = e["object_id"]
                    weight = e.get("attributes", {}).get(step["weight_attr"], 1) if step.get("weight_attr") else 1
                    inputs.append({"child": child, "weight": weight, "edge": e["id"]})
                    for n in nutrients:
                        value = res.nutrients.get(child, {}).get(n)
                        if value is None:
                            for m in res.missing.get(child, {}).get(n, [child]):
                                if m not in missing[n]:
                                    missing[n].append(m)
                            totals[n] = None
                            continue
                        if totals[n] is None:
                            continue
                        factor = weight
                        if step.get("per_basis_g"):
                            factor = weight / kb.nutrient_content(child, n)["basis_g"]
                        totals[n] += factor * value
                if step.get("divide_by_attr"):
                    divisor = parent[step["divide_by_attr"]]
                    totals = {n: (t / divisor if t is not None else None) for n, t in totals.items()}
                res.nutrients[pid] = totals
                res.missing[pid] = dict(missing)
                carry = rule["exec"]["then"].get("carry_meta")
                if carry:
                    # Gia vị bỏ qua: không gán 0, chỉ ghi "chưa bao gồm" và lan lên Meal/Menu.
                    names = [s["name"] for s in (parent.get("_meta", {}).get(carry["list"]) or [])]
                    for i in inputs:
                        names.extend(res.uncounted.get(i["child"], []))
                    res.uncounted[pid] = sorted(set(names))
                res.nutrient_basis[pid] = step.get("basis", basis.get(step["concept"]))
                res.nutrient_inputs[pid] = inputs
        res.estimate_label = rule["exec"]["then"].get("estimate_label")
        self._log(res, rule, None, "tổng hợp dinh dưỡng cho dish/meal/menu")
        return True

    def _fire_energy_requirement(self, rule, res) -> bool:
        """R11: chọn phương pháp theo thang activity. DGA (low/moderate/high) tra bảng; EER (PAL) tính phương trình.

        Không tự quy đổi giữa hai thang; thiếu biến bắt buộc của phương pháp đã chọn thì value=None kèm lý do.
        """
        then = rule["exec"]["then"]
        if then["output"] in res.user_values:
            return False
        uid, b = res.user_id, {"?u": res.user_id}
        activity = self.kb.attr(uid, "profile.activity")
        dga, eer = then["dga_table"], then["eer"]
        if activity in dga["activity_values"]:
            out = self._dga_lookup(dga, b)
            out.update(method="dga_table", source_id=dga["source_id"])
        elif activity in eer["activity_values"]:
            v = {k: self._resolve_path(ref, b) for k, ref in eer["inputs"].items()}
            row = next((dict(zip(eer["columns"], r)) for r in eer["rows"]
                        if r[0] == v["sex"] and r[1] == activity), None)
            missing = [k for k in ("age", "height_cm", "weight_kg") if v.get(k) is None]
            premises = [f"{uid}.profile.{k}={v.get(k)}" for k in eer["inputs"]]
            if row is None:
                value, detail = None, f"không có hệ số EER cho giới {v['sex']!r}"
            elif missing:
                value, detail = None, f"EER thiếu {', '.join(missing)}"
            elif v["age"] < eer["min_age"]:
                value, detail = None, f"EER chỉ áp dụng tuổi ≥ {eer['min_age']}"
            else:
                value = row["a"] + row["b"] * v["age"] + row["c"] * v["height_cm"] + row["d"] * v["weight_kg"]
                detail = (f"{row['a']} + ({row['b']})×{v['age']} + {row['c']}×{v['height_cm']} + "
                          f"{row['d']}×{v['weight_kg']} ({v['sex']}, {activity})")
            out = {"value": value, "premises": premises, "detail": detail, "method": "eer", "source_id": eer["source_id"]}
        else:
            out = {"value": None, "premises": [f"{uid}.profile.activity={activity}"], "method": None, "source_id": None,
                   "detail": f"activity {activity!r} không thuộc thang DGA hoặc EER"}
        res.user_values[then["output"]] = dict(out, unit=then.get("unit"), rule_id=rule["id"])
        self._log(res, rule, uid, f"{then['output']}={out['value']} ({out['method']})")
        return True

    def _dga_lookup(self, spec, b) -> dict:
        values = {name: self._resolve_path(ref, b) for name, ref in spec["inputs"].items()}
        premises = [f"{b['?u']}.{ref.partition('.')[2]}={values[name]}" for name, ref in spec["inputs"].items()]
        row_found = None
        for row in spec["rows"]:
            r = dict(zip(spec["columns"], row))
            ok = True
            for m in spec["match"]:
                v = values.get(m["input"])
                if "column" in m:
                    ok = ok and v == r[m["column"]]
                else:
                    low, high = r[m["min_column"]], r[m["max_column"]]
                    ok = ok and v is not None and (low is None or v >= low) and (high is None or v <= high)
            if ok:
                row_found = r
                break
        column = spec["select"]["map"].get(values.get(spec["select"]["input"]))
        value = row_found[column] if row_found and column else None
        if value is None:
            detail = "không có hàng phù hợp trong bảng (ví dụ giới tính chưa xác định)"
        else:
            span = "+" if row_found.get("age_max") is None else f"–{row_found['age_max']}"
            detail = f"hàng {row_found.get('sex')} {row_found.get('age_min')}{span} tuổi, cột {column}"
        return {"value": value, "premises": premises, "detail": detail}

    def _fire_energy_target(self, rule, res) -> bool:
        """R12: giữ cân -> bằng nhu cầu. Giảm/tăng -> chỉ mục tiêu đã duyệt đúng chiều; không có thì null.

        legacy_demo: lose_weight dùng max(nhu cầu − 500, sàn theo giới) như bản cũ (chỉ để hồi quy).
        """
        then = rule["exec"]["then"]
        if then["output"] in res.user_values:
            return False
        kb, uid = self.kb, res.user_id
        requirement = res.user_values.get(then["requirement"], {}).get("value")
        goal = kb.attr(uid, then["goal_attr"])
        sex = kb.attr(uid, "profile.sex")
        premises = [f"{uid}.{then['goal_attr']}={goal}", f"{then['requirement']}={requirement}"]
        legacy = then.get("legacy_demo", {}).get(goal) if self.mode == "legacy_demo" else None
        approved = self.approved_targets.get(uid)
        method = None
        if requirement is None:
            value, detail = None, f"chưa có {then['requirement']}"
        elif goal == then["maintain_value"]:
            value, detail, method = requirement, f"giữ cân: bằng {then['requirement']}", "maintain"
        elif legacy:
            floor = legacy["floor_kcal_by_sex"].get(sex)
            if floor is None:
                value, detail = None, f"không có sàn năng lượng cho giới tính {sex!r}"
            else:
                value = max(requirement - legacy["deficit_kcal"], floor)
                detail, method = f"legacy_demo: max({requirement} − {legacy['deficit_kcal']}, sàn {floor})", "legacy_demo"
        elif approved and approved.get("weight_goal") == goal:
            kcal, want = approved.get("kcal"), then["direction"].get(goal)
            right_way = kcal is not None and ((want == "below" and kcal < requirement) or
                                              (want == "above" and kcal > requirement))
            if right_way:
                value, method = kcal, "approved_target"
                detail = f"mục tiêu đã duyệt {kcal} ({approved.get('label')}; nguồn {approved.get('source')})"
                premises.append(f"approved_targets[{uid}]")
            else:
                value, detail = None, f"mục tiêu đã duyệt {kcal} không đúng chiều {want} so với {requirement}"
        else:
            value, detail = None, f"{goal}: chưa có mục tiêu kcal đã duyệt; giữ {then['requirement']} để tham khảo"
        res.user_values[then["output"]] = {"value": value, "unit": then.get("unit"), "rule_id": rule["id"],
                                           "premises": premises, "detail": detail, "method": method,
                                           "reference_requirement": requirement}
        ratio = then.get("ratio")
        if ratio:
            for item in kb.items(ratio["concept"]):
                energy = res.nutrients.get(item["id"], {}).get(ratio["nutrient"])
                res.item_values[item["id"]][ratio["output"]] = (
                    energy / value if energy is not None and value else None)
        self._log(res, rule, uid, f"{then['output']}={value}")
        return True

    def _fire_check_meal_template(self, rule, res) -> bool:
        then = rule["exec"]["then"]
        check = structure_problems if then["check"] == "structure" else time_problems
        changed = False
        for meal in self.kb.items("meal"):
            for problem in check(self.kb, meal["id"]):
                just = Justification(rule["id"], then["value"], then["reason"], problem, (meal["id"],))
                if res.add(meal["id"], just):
                    changed = True
                    self._log(res, rule, meal["id"], f"{then['value']}: {problem}")
        return changed

    def _fire_needs_coverage(self, rule, res) -> bool:
        """R19: nhu cầu theo hồ sơ (derive_nutrition_needs) và độ phủ của từng Menu; chỉ báo cáo, không chấm."""
        then = rule["exec"]["then"]
        if "needs" in res.user_values:
            return False
        profile = self.kb.attr(res.user_id, "profile") or {}
        target = res.user_values.get("energy_target", {}).get("value")
        needs = derive_nutrition_needs(profile, target)
        res.user_values["needs"] = {"value": needs, "rule_id": rule["id"], "unit": "theo từng chỉ số",
                                    "premises": [f"{res.user_id}.profile", f"energy_target={target}"],
                                    "detail": "derive_nutrition_needs(profile, energy_target)"}
        for item in self.kb.items(then["concept"]):
            cov = {}
            for code, nutrient in then["references"].items():
                ref, actual = needs[code]["value"], res.nutrients.get(item["id"], {}).get(nutrient)
                cov[code] = {"actual": actual, "reference": ref,
                             "fraction": (actual / ref) if actual is not None and ref else None,
                             "shortfall": (max(ref - actual, 0) if actual is not None and ref else None)}
            energy = res.nutrients.get(item["id"], {}).get("nutrient_energy")
            for code, nutrient, kcal in (("protein_amdr_g", "nutrient_protein", 4),
                                         ("carbohydrate_amdr_g", "nutrient_carbohydrate", 4),
                                         ("lipid_amdr_g", "nutrient_lipid", 9)):
                grams = res.nutrients.get(item["id"], {}).get(nutrient)
                cov[code] = {"energy_share": (grams * kcal / energy) if grams is not None and energy else None,
                             "range": [needs[code]["low"], needs[code]["high"]]}
            res.coverage[item["id"]] = cov
        self._log(res, rule, res.user_id, "nhu cầu và độ phủ menu")
        return True

    def _fire_eligible(self, rule, res) -> bool:
        then = rule["exec"]["then"]
        changed = False
        for concept in then["concepts"]:
            for item in self.kb.items(concept):
                if res.status(item["id"]) is None:
                    just = Justification(rule["id"], then["value"], then["reason"],
                                         premises=("không có rejected/requires_review sau điểm cố định",))
                    changed |= res.add(item["id"], just)
        self._log(res, rule, None, "xác nhận eligible_in_model cho ứng viên còn lại")
        return changed

    # ----- suy diễn -------------------------------------------------------
    def infer(self, user_id: str, context: dict | None = None) -> InferenceResult:
        """Suy diễn cho một người dùng; context (tùy chọn) đúng ba trường của pipeline mục 5.2."""
        if self.kb.concept_of.get(user_id) != "user_profile":
            raise KeyError(f"{user_id!r} không phải user_profile trong CSTT")
        res = InferenceResult(self.kb, user_id)
        res.context = validate_context(self.kb, context)
        for phases, fixed_point in self.plan:
            if QUERY_PHASES.intersection(phases):
                continue
            rules = self._rules_in(phases)
            for _ in range(100):
                changed = False
                for rule in rules:
                    changed |= self._fire(rule, res)
                if not fixed_point or not changed:
                    break
        if res.context is not None:
            self._apply_context(res)
        return res

    # ----- bối cảnh ăn ----------------------------------------------------
    def _prepare(self, meal_id: str, people: int) -> dict:
        """Lượng cần nấu theo Food: amount_g × servings_in_meal × people / dish.servings, cộng theo Food."""
        need = defaultdict(float)
        for cd in self.kb.objects("contains_dish", meal_id):
            self._add_dish(need, cd["object_id"], cd["attributes"]["servings"], people)
        return dict(need)

    def _add_dish(self, need, dish_id, servings_in_meal, people):
        dish = self.kb.entity(dish_id)
        for e in self.kb.objects("uses_ingredient", dish_id):
            need[e["object_id"]] += e["attributes"]["amount_g"] * servings_in_meal * people / dish["servings"]

    def _apply_context(self, res):
        """Ghi context_checks cho dish/meal/menu: khớp thời điểm, nguyên liệu thiếu, lượng chuẩn bị.

        Không đổi trạng thái an toàn; chỉ kiểm tra required_ids ⊆ available_ids (không kết luận đủ gram).
        """
        ctx, kb = res.context, self.kb
        available, people, meal_type = set(ctx["available_ingredients"]), ctx["people_count"], ctx["meal_type"]
        roles = roles_for_time(kb, meal_type)
        for concept in ("dish", "meal", "menu"):
            for item in kb.items(concept):
                iid = item["id"]
                need = defaultdict(float)
                if concept == "dish":
                    time_ok = bool(roles & {e["object_id"] for e in kb.objects("has_meal_role", iid)})
                    self._add_dish(need, iid, 1, people)
                    selected = None
                elif concept == "meal":
                    time_ok, selected = item["meal_type"] == meal_type, iid
                    need.update(self._prepare(iid, people))
                else:
                    selected = next((e["object_id"] for e in kb.objects("contains_meal", iid)
                                     if kb.attr(e["object_id"], "meal_type") == meal_type), None)
                    time_ok = selected is not None
                    if selected:
                        need.update(self._prepare(selected, people))
                required = sorted(need)
                missing = sorted(set(required) - available)
                res.context_checks[iid] = {
                    "meal_type_ok": time_ok, "selected_meal": selected, "required_ingredients": required,
                    "missing_ingredients": missing, "ingredients_ok": not missing,
                    "prepare_g": {f: round(g, 3) for f, g in sorted(need.items())}, "people_count": people,
                    "matches": time_ok and not missing}

    # ----- xếp hạng --------------------------------------------------------
    def _scorer(self, rule, res, concept):
        kb, uid = self.kb, res.user_id
        then = rule["exec"]["then"]
        action = then["action"]
        if action == "goal_metric":
            spec = then["goals"].get(kb.attr(uid, then.get("goal_attr", "nutrition_goal")))
            if spec is None:
                return None
            nutrient, mode = spec["nutrient"], spec.get("by_concept", {}).get(concept)
            if "legacy_concepts" in spec and mode is None:
                # Mục tiêu cả ngày không dùng cho một món; nhánh ít kcal ở Dish chỉ để hồi quy.
                if not (self.mode == "legacy_demo" and concept in spec["legacy_concepts"]):
                    return None
            unit = kb.nutrient_unit(nutrient)

            def score(item):
                value = res.nutrients.get(item, {}).get(nutrient)
                if value is None:
                    return -math.inf, {"value": None, "nutrient": nutrient}
                if mode and mode["mode"] == "reference_fraction":
                    ref = res.user_values.get("needs", {}).get("value", {}).get(mode["reference"], {}).get("value")
                    if not ref:
                        return -math.inf, {"value": value, "reference": None, "nutrient": nutrient}
                    frac = min(value / ref, 1.0)  # chặn ở 1 để không thưởng vô hạn
                    return frac, {"value": round(value, 3), "unit": unit, "nutrient": nutrient, "reference": ref,
                                  "fraction": round(frac, 4)}
                if mode:
                    target = res.user_values.get(mode["target"], {}).get("value")
                    if target is None:
                        return -math.inf, {"value": value, "target": None, "nutrient": nutrient}
                    return -abs(value - target), {"value": round(value, 3), "unit": unit, "nutrient": nutrient,
                                                  "target": target, "distance": round(abs(value - target), 3)}
                s = value if spec["direction"] == "desc" else -value
                return s, {"value": round(value, 3), "unit": unit, "nutrient": nutrient,
                           "direction": spec["direction"], "basis": res.nutrient_basis.get(item)}
            return score
        if action == "preference_score":
            weights, default = then["weights"], then.get("default", 0)

            def score(item):
                total, likes, dislikes = 0, [], []
                # Mỗi Food và mỗi Dish đếm một lần (foods_of/dishes_of đã khử trùng).
                pairs = [(f, then["relation"]) for f in self.foods_of(item)]
                if then.get("dish_relation"):
                    pairs += [(d, then["dish_relation"]) for d in self.dishes_of(item)]
                for target, relation in pairs:
                    edge = kb.edge(relation, uid, target)
                    pref = edge["attributes"].get(then["attribute"]) if edge else None
                    total += weights.get(pref, default)
                    if pref == "like":
                        likes.append(target)
                    elif pref == "dislike":
                        dislikes.append(target)
                return total, {"value": total, "likes": likes, "dislikes": dislikes}
            return score
        if action == "dish_repetition":
            if concept not in then["applies_to"]:
                return None

            def score(item):
                dishes = [e["object_id"] for m in kb.objects("contains_meal", item)
                          for e in kb.objects("contains_dish", m["object_id"])]
                repeats = len(dishes) - len(set(dishes))
                return -repeats, {"value": repeats, "repeated": sorted({d for d in dishes if dishes.count(d) > 1})}
            return score
        if action == "meal_energy_split":
            return None  # chưa có cấu hình phân bổ có nguồn: R18 bỏ qua
        if action == "group_coverage":
            if concept not in then["applies_to"]:
                return None
            excluded = []
            for spec in then.get("exclude_groups", []):
                for conds in spec.get("when_any", []):
                    hit = next(self._match(conds, {"?u": uid}, res), None)
                    if hit is not None:
                        excluded.append({"group": spec["group"], "because": hit[1]})
                        break
            required = [g for g in then["groups"] if g not in {x["group"] for x in excluded}]
            membership = then["membership_relation"]

            def score(item):
                present = {e["object_id"] for f in self.foods_of(item) for e in kb.objects(membership, f)}
                covered = [g for g in required if g in present]
                return len(covered), {"value": len(covered), "required": len(required), "covered": covered,
                                      "missing": [g for g in required if g not in present], "excluded": excluded}
            return score
        return None

    def rank(self, res: InferenceResult, item_ids=None, concept: str | None = None) -> dict:
        """Xếp hạng ứng viên eligible cùng concept theo các luật pha ranking."""
        kb = self.kb
        if item_ids is None:
            item_ids = [x["id"] for x in kb.items(concept)]
        # Danh sách rỗng (CSTT chưa có ứng viên) vẫn hợp lệ nếu đã nêu concept: trả xếp hạng rỗng.
        concepts = {kb.concept_of.get(i) for i in item_ids} or {concept}
        if len(concepts) != 1 or None in concepts:
            raise ValueError(f"chỉ so sánh ứng viên cùng một concept đã khai báo, nhận {sorted(map(str, concepts))}")
        concept = concepts.pop()
        eligible = [i for i in item_ids if res.status(i) == ELIGIBLE]
        context_excluded = []
        if res.context is not None:
            context_excluded = [{"id": i, "context": res.context_checks[i]} for i in eligible
                                if i in res.context_checks and not res.context_checks[i]["matches"]]
            eligible = [i for i in eligible if i not in {x["id"] for x in context_excluded}]
        criteria = []
        for rule in self._rules_in(QUERY_PHASES):
            scorer = self._scorer(rule, res, concept)
            if scorer is not None:
                criteria.append((rule["id"], scorer))
        scores = {i: [(rid, *scorer(i)) for rid, scorer in criteria] for i in eligible}
        order = sorted(eligible, key=lambda i: (tuple(-s for _, s, _ in scores[i]), i))
        decisions = []
        for a, b in zip(order, order[1:]):
            decided = next(((rid, sa, sb) for (rid, sa, da), (_, sb, db) in zip(scores[a], scores[b]) if sa != sb), None)
            if decided:
                rid = decided[0]
                da = next(d for r, _, d in scores[a] if r == rid)
                db = next(d for r, _, d in scores[b] if r == rid)
                decisions.append({"higher": a, "lower": b, "rule_id": rid, "higher_info": da, "lower_info": db})
            else:
                decisions.append({"higher": a, "lower": b, "rule_id": self._tie_break_rule(),
                                  "higher_info": {}, "lower_info": {}, "tie": True})
        return {
            "user_id": res.user_id,
            "concept": concept,
            "basis": kb.comparison_basis.get(concept),
            "criteria": [rid for rid, _ in criteria],
            "order": order,
            "scores": {i: {rid: info for rid, _, info in scores[i]} for i in eligible},
            "decisions": decisions,
            "excluded": [{"id": i, "status": res.status(i), "reasons": res.reasons(i)}
                         for i in item_ids if res.status(i) != ELIGIBLE],
            "context_excluded": context_excluded,
        }

    def _tie_break_rule(self) -> str:
        for rule in self.rules:
            if self._action(rule) == "set_eligible":
                return rule["id"]
        return "id_asc"

    def recommend(self, user_id: str, concept: str = "menu", context: dict | None = None) -> tuple[InferenceResult, dict]:
        res = self.infer(user_id, context)
        return res, self.rank(res, concept=concept)


def load_engine(kb_dir=None) -> Engine:
    kb = KnowledgeBase.from_dir(kb_dir) if kb_dir else KnowledgeBase.from_dir()
    return Engine(kb)
