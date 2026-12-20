"""Tư vấn cho một hồ sơ nhập lúc chạy: hồ sơ -> bộ nhớ làm việc -> suy diễn -> kết quả dạng JSON.

    advisor = Advisor()                       # nạp và kiểm tra CSTT một lần
    consultation = advisor.consult(profile)   # suy diễn cho một hồ sơ
    consultation.recommend("dish", top=5)
    consultation.explain("dish_rice_chicken")

Mọi kết luận lấy từ engine; lớp này chỉ chọn và diễn đạt lại cho người dùng.
"""
from __future__ import annotations

from functools import cached_property

from backward import OPEN, REFUTED, Prover
from engine import ELIGIBLE, REJECTED, REVIEW, Engine
from explain import DETAIL_VI, LEVEL_VI, REASON_VI, describe_premise, goal_range_text, label, rule_name
from kb_loader import TRUE, KnowledgeBase
from services.menu_planning import plan_menus
from services.profile import RUNTIME_SOURCE, RUNTIME_USER, Profile, avoided_by_choice, avoided_family, form_options, parse_profile
from working_memory import extend

LEVELS = ("food", "dish", "meal", "menu")
STATUS_TEXT = {ELIGIBLE: "Phù hợp", REVIEW: "Cần xem xét", REJECTED: "Không phù hợp"}
BASIS_TEXT = {"food": "trên 100 g", "dish": "mỗi khẩu phần", "meal": "cả bữa", "menu": "cả ngày"}
NOTICE = ("Kết quả chỉ là gợi ý trong phạm vi tri thức của hệ thống, "
          "không thay thế tư vấn của bác sĩ hoặc chuyên gia dinh dưỡng.")


class Advisor:
    """Giữ CSTT gốc (chỉ đọc) và mở phiên tư vấn cho từng hồ sơ."""

    def __init__(self, kb: KnowledgeBase | None = None):
        self.kb = kb or KnowledgeBase.from_dir()
        Engine(self.kb)                       # CSTT gốc có lỗi thì báo ngay khi khởi động

    def options(self) -> dict:
        return form_options(self.kb)

    def consult(self, data: dict) -> "Consultation":
        """Ném ProfileError nếu hồ sơ nhập sai."""
        return Consultation(self.kb, parse_profile(self.kb, data))


class Consultation:
    """Kết quả suy diễn cho một hồ sơ; tồn tại trong bộ nhớ, không ghi ra tệp."""

    def __init__(self, base: KnowledgeBase, profile: Profile, entities: dict | None = None,
                 edges: list[dict] | None = None):
        self.base, self.profile = base, profile
        self.kb = extend(base, {"user_profile": [profile.entity], **(entities or {})},
                         [*profile.edges, *(edges or [])], [RUNTIME_SOURCE])
        self.engine = Engine(self.kb)
        self.result = self.engine.infer(RUNTIME_USER)

    def with_facts(self, entities: dict, edges: list[dict]) -> "Consultation":
        """Cùng hồ sơ, thêm bữa và thực đơn tạm thời (ví dụ do máy đề xuất)."""
        return Consultation(self.base, self.profile, entities, edges)

    def without_avoiding(self, food: str) -> "Consultation":
        """Cùng hồ sơ nhưng bỏ một thực phẩm (cùng các dạng và sản phẩm làm từ nó) khỏi danh sách cần tránh, để trả lời câu hỏi 'nếu như'."""
        family = avoided_family(self.kb, food)
        edges = [e for e in self.profile.edges if e["relation"] != "avoids_food" or e["object_id"] not in family]
        return Consultation(self.base, Profile(self.profile.entity, edges, self.profile.warnings))

    # ----- tổng quan --------------------------------------------------------
    def summary(self) -> dict:
        energy = {}
        for name, info in self.result.user_values.items():
            energy[name] = {"value": info["value"], "unit": info.get("unit"), "rule_id": info["rule_id"],
                            "detail": info["detail"], "basis": info.get("basis")}
        counts = {}
        for level in LEVELS:
            statuses = [self.result.status(x["id"]) for x in self.kb.items(level)]
            counts[level] = {s: statuses.count(s) for s in (ELIGIBLE, REVIEW, REJECTED)}
        return {"name": self.profile.entity["name"], "energy": energy, "basis": self.basis(), "counts": counts,
                "warnings": list(self.profile.warnings), "notice": NOTICE}

    def basis(self) -> dict:
        """Kết quả tính theo số đo của người dùng (own), theo người mẫu (reference), hay chưa tính được (None)."""
        context, values = self.profile.entity["context"], self.result.user_values
        body = {k: context.get(k) for k in ("weight_kg", "height_cm")}
        energy, model = values.get("energy_requirement", {}), self.engine.reference_body(self.profile.entity["id"])
        kind = energy.get("basis") if energy.get("value") is not None else None
        if kind == "own":
            text = f"Tính theo số đo của bạn: {body['weight_kg']:g} kg, {body['height_cm']:g} cm."
        elif kind == "reference":
            ages = f"{model['age_min']}–{model['age_max']}" if model["age_max"] else f"từ {model['age_min']}"
            text = (f"Tính theo người mẫu của Bộ Y tế: {'nam' if model['sex'] == 'male' else 'nữ'} {ages} tuổi, "
                    f"{model['weight_kg']:g} kg, {model['height_cm']:g} cm.")
            if values.get("protein_range", {}).get("basis") == "own":
                text += f" Riêng lượng đạm tính theo {body['weight_kg']:g} kg bạn nhập."
        else:
            text = "Chưa có giới tính nên chưa ước tính được nhu cầu năng lượng."
        return {"kind": kind, "text": text, "missing": [k for k, v in body.items() if v is None]}

    # ----- gợi ý ------------------------------------------------------------
    def recommend(self, level: str = "dish", top: int | None = 5) -> dict:
        if level not in LEVELS:
            raise ValueError(f"level phải thuộc {LEVELS}")
        return self._present(self.engine.rank(self.result, concept=level), top)

    def rank_items(self, items: list[str], top: int | None = None) -> dict:
        """Như recommend nhưng chỉ xét các ứng viên cho trước (cùng một cấp)."""
        if not items:
            return {"items": [], "excluded": []}
        return self._present(self.engine.rank(self.result, items), top)

    def plan(self, top: int = 3) -> dict:
        """Tự ghép món thành thực đơn ba bữa; xem services/menu_planning.py."""
        result = plan_menus(self, top)
        self.planned = result.pop("checked")
        return {**result, "questions": [] if result["plans"] else self.questions(), "notice": NOTICE}

    # ----- hỏi lại --------------------------------------------------------------
    @cached_property
    def prover(self) -> Prover:
        return Prover(self.engine, self.profile.entity["id"])

    def questions(self, item: str | None = None) -> list[dict]:
        """Những điều cần biết thêm để kết luận về một món, hoặc về mọi món. Rỗng: có hỏi thêm cũng không đổi gì."""
        items = [item] if item else [d["id"] for d in self.kb.items("dish")]
        return [{**q, "rules": [{"rule_id": r, "name": rule_name(self.kb, r)} for r in q["rules"]]} for q in self.prover.questions(items)]

    def decisive_reasons(self, item: str) -> list[dict]:
        """Như ``reasons``, bỏ những lý do mà người dùng trả lời thêm cũng không cứu được món này."""
        proof = self.prover.prove(item)
        waiting = {n.branch for n in proof.needs} if proof.status == REFUTED else set()
        return [r for r in self.reasons(item) if f"{r['rule_id']}/{r['detail']}" not in waiting]

    def condition(self, dish: str) -> dict | None:
        """Món đang chờ khai báo dị ứng thì ăn được với điều kiện gì: những chất món có, nguyên liệu chưa rõ thành phần.

        ``foods``: mã các nguyên liệu cần để ý, để giao diện đánh dấu."""
        proof = self.prover.prove(dish)
        needs = [n for n in proof.needs if n.field == "allergies" and n.about]
        if proof.status != OPEN or not any(n.field == "allergies" for n in proof.needs):
            return None
        contains: dict[str, list[str]] = {}
        for need in needs:
            if self.kb.holds("contains_allergen", need.subject, need.about)[0] == TRUE:
                contains.setdefault(self.kb.name(need.about), []).append(self.kb.name(need.subject))
        unclear = [self.kb.name(n.subject) for n in needs if self.kb.holds("contains_allergen", n.subject, n.about)[0] != TRUE]
        return {"contains": contains, "unclear": list(dict.fromkeys(unclear)), "foods": list(dict.fromkeys(n.subject for n in needs))}

    def _present(self, ranking: dict, top: int | None) -> dict:
        level, items = ranking["concept"], []
        for rank, item in enumerate(ranking["order"][:top], 1):
            scores = ranking["scores"][item]
            values = self.result.item_values.get(item, {})
            items.append({"rank": rank, "id": item, "name": self.kb.name(item), "nutrients": self.nutrients(item),
                          "energy_ratio": values.get("energy_ratio"), "energy_level": values.get("energy_level"),
                          "reasons": [{"rule_id": rid, "text": text} for rid, info in scores.items()
                                      if (text := self._criterion(info))],
                          "trade_off": self._trade_off(ranking, item), **self._highlights(scores)})
        excluded = [{"id": e["id"], "name": self.kb.name(e["id"]), "status": e["status"],
                     "status_text": STATUS_TEXT[e["status"]], "reasons": self.reasons(e["id"])}
                    for e in ranking["excluded"]]
        return {"level": level, "basis": BASIS_TEXT[level], "total_eligible": len(ranking["order"]), "items": items,
                "excluded": excluded, "message": None if items else self._why_empty(excluded), "notice": NOTICE}

    def _trade_off(self, ranking, item) -> dict | None:
        """Nói rõ cái giá khi món được xếp trên một món tốt hơn chút ít về mục tiêu."""
        for rid, info in ranking["scores"][item].items():
            if "tier" not in info or info["value"] is None or info.get("target", 0) is None:
                continue
            gap, better = self._best_below(ranking, item, rid)
            if gap >= 0.05:                                           # dưới mức hiển thị một chữ số lẻ
                worse = "lệch mục tiêu nhiều hơn" if "distance" in info else \
                        "ít hơn" if info.get("direction") == "desc" else "nhiều hơn"
                text = (f"{worse} {gap:.1f} {info['unit']} {self.kb.name(info['nutrient'])} so với {self.kb.name(better)}; "
                        f"chênh trong mức {info['tolerance'] * 100:.0f}% nên được coi là ngang nhau")
                return {"rule_id": rid, "text": text, "compared_to": better, "gap": round(gap, 2)}
        return None

    @staticmethod
    def _best_below(ranking, item, rid) -> tuple:
        """Ứng viên xếp dưới, cùng nhóm ngang nhau, nhưng hơn ``item`` nhiều nhất về mục tiêu."""
        order, info = ranking["order"], ranking["scores"][item][rid]
        key = "distance" if "distance" in info else "value"
        sign = 1 if info.get("direction") == "desc" else -1          # giá trị lớn hơn hay nhỏ hơn là tốt
        others = ((x, ranking["scores"][x][rid]) for x in order[order.index(item) + 1:])
        return max(((sign * (o[key] - info[key]), x) for x, o in others if o["tier"] == info["tier"]), default=(0, None))

    def _why_empty(self, excluded) -> str:
        common: dict[str, int] = {}
        for e in excluded:
            for r in e["reasons"]:
                common[r["summary"]] = common.get(r["summary"], 0) + 1
        causes = sorted(common, key=lambda s: -common[s])[:3]
        return "Chưa có lựa chọn phù hợp. Nguyên nhân chính: " + "; ".join(causes) + "."

    # ----- giải thích ---------------------------------------------------------
    def explain(self, item: str) -> dict:
        """Giải thích đầy đủ cho một món: lý do, đường lan truyền và dữ kiện đã dùng."""
        if self.kb.concept_of.get(item) not in LEVELS:
            raise KeyError(f"{item!r} không có trong CSTT")
        status = self.result.status(item)
        trace = []
        for o in self.result.origins(item):
            trace.append({"rule_id": o["rule_id"], "rule_name": rule_name(self.kb, o["rule_id"]),
                          "text": label(o["detail"], DETAIL_VI) or label(o["reason"], REASON_VI),
                          "path": [{"id": x, "name": self.kb.name(x)} for x in o["path"]],
                          "premises": [describe_premise(self.kb, p) for p in o["premises"]]})
        return {"id": item, "name": self.kb.name(item), "level": self.kb.concept_of[item], "status": status,
                "status_text": STATUS_TEXT[status], "reasons": self.reasons(item), "trace": trace,
                "rules_fired": self.result.rules_fired(item), "nutrients": self.nutrients(item)}

    def nutrients(self, item: str) -> dict:
        """Giá trị chưa biết giữ None kèm thành phần gây thiếu, không thay bằng 0."""
        out = {}
        for nid, value in self.result.nutrients[item].items():
            missing = self.result.missing.get(item, {}).get(nid, [])
            foods = [e["subject_id"] for m in missing for e in self.kb.subjects("has_nutrient_content", m)]
            out[nid.removeprefix("nutrient_")] = {
                "name": self.kb.name(nid), "value": None if value is None else round(value, 2),
                "unit": self.kb.nutrient_unit(nid), "missing_from": [self.kb.name(f) for f in foods]}
        return out

    def reasons(self, item: str) -> list[dict]:
        """Lý do gốc của trạng thái, gộp các thành phần có cùng nguyên nhân."""
        if self.result.status(item) == ELIGIBLE:
            return []
        groups: dict[tuple, list[str]] = {}
        for o in self.result.origins(item):
            cause = self._cause(o)
            foods = groups.setdefault((o["rule_id"], o["reason"], o["detail"], cause), [])
            if o["origin"] not in foods and self._about_food(o):
                foods.append(o["origin"])
        out = []
        for (rule_id, reason, detail, cause), foods in groups.items():
            summary = {
                "allergen_match": f"có chứa {self.kb.name(cause)}, chất bạn dị ứng" if cause else None,
                "diet_mismatch": f"không hợp chế độ {self.kb.name(cause)}" if cause else None,
                "explicit_avoid": "có thực phẩm bạn cần tránh",
            }.get(reason) or label(detail, DETAIL_VI) or label(reason, REASON_VI)
            names = [self.kb.name(f) + (self._made_from(f) if reason == "explicit_avoid" else "") for f in foods]
            out.append({"rule_id": rule_id, "reason": reason, "detail": detail, "summary": summary, "foods": names,
                        "text": summary + (f" ({', '.join(names)})" if names else "")})
        return out

    def _made_from(self, food: str) -> str:
        """' làm từ thịt heo' khi người dùng tránh nguyên liệu của sản phẩm mà cái tên không nói ra điều đó."""
        source = (self.kb.attr(food, "made_from") or "").lower()
        if not source or source.split()[-1] in self.kb.name(food).lower() or food in avoided_by_choice(self.kb, self.profile.entity["id"]):
            return ""
        return f" làm từ {source}"

    def _cause(self, origin) -> str | None:
        """Dị nguyên hoặc chế độ ăn của người dùng đã khiến luật kích hoạt."""
        for premise in origin["premises"]:
            edge = self.kb.edge_by_id.get(premise)
            if edge and edge["relation"] in ("allergic_to", "follows_diet"):
                return edge["object_id"]
        return None

    def _about_food(self, origin) -> bool:
        """False khi nguyên nhân nằm ở hồ sơ (ví dụ chưa khai dị ứng), không phải ở thực phẩm."""
        food = origin["origin"]
        for premise in origin["premises"]:
            edge = self.kb.edge_by_id.get(premise) or self.kb.negative_by_id.get(premise)
            if edge and food in (edge["subject_id"], edge["object_id"]):
                return True
            if premise.startswith(f"{food}.") or any(e["subject_id"] == food for e in
                                                     self.kb.subjects("has_nutrient_content", premise)):
                return True
        return False

    def _criterion(self, info) -> str | None:
        """Diễn đạt một tiêu chí xếp hạng; None nếu tiêu chí không ảnh hưởng tới món này."""
        if "nutrient" in info:
            if info["value"] is None or info.get("target", 0) is None:
                return None
            if "low" in info:
                return goal_range_text(self.kb, info)
            text = f"{self.kb.name(info['nutrient'])} {info['value']:.1f} {info.get('unit', '')}".strip()
            return text + (f", lệch {info['distance']:.0f} so với mục tiêu {info['target']:g}" if "distance" in info else "")
        if "likes" in info:
            parts = [("có thực phẩm bạn thích: ", info["likes"]), ("có thực phẩm bạn không thích: ", info["dislikes"])]
            return "; ".join(t + ", ".join(self._common_names(f)) for t, f in parts if f) or None
        if "level" in info:
            return LEVEL_VI[info["level"]]
        if "balanced" in info:
            return self._macro_text(info)
        if "covered" in info:
            missing = ", ".join(self.kb.name(g) for g in info["missing"])
            return f"có {info['value']}/{info['required']} nhóm thực phẩm" + (f", thiếu {missing}" if missing else "")
        return None

    def _common_names(self, foods) -> list[str]:
        return list(dict.fromkeys(self.kb.attr(f, "common_name") for f in foods))

    def _highlights(self, scores) -> dict:
        """Số liệu đứng sau các lý do, để giao diện tự trình bày thay vì tách chữ."""
        infos = list(scores.values())
        taste = next((s for s in infos if "likes" in s), {"likes": [], "dislikes": []})
        groups = next((s for s in infos if "covered" in s), None)
        macro = next((s for s in infos if s.get("meaning") == "recommended" and s["shares"]), None)
        goal = next((s for s in infos if "nutrient" in s), None)
        return {
            "goal": goal and {**goal, "nutrient": goal["nutrient"].removeprefix("nutrient_")},
            "likes": self._common_names(taste["likes"]), "dislikes": self._common_names(taste["dislikes"]),
            "groups": groups and {"covered": groups["value"], "required": groups["required"],
                                  "missing": [self.kb.name(g) for g in groups["missing"]]},
            "macros": [{"id": n.removeprefix("nutrient_"), "share": share, "low": macro["ranges"][n][0],
                        "high": macro["ranges"][n][1], "inside": n not in macro["outside"]}
                       for n, share in macro["shares"].items()] if macro else []}

    def _macro_text(self, info) -> str | None:
        """Tỷ lệ đạm, béo, bột đường; mức chấp nhận được chỉ nêu khi bị vượt."""
        acceptable = info["meaning"] == "acceptable"
        if info["shares"] is None or (acceptable and not info["outside"]):
            return None
        title, bounds = ("lệch quá mức", "mức chấp nhận") if acceptable else ("tỷ lệ năng lượng", "khuyến nghị")
        parts = []
        for nutrient in info["outside"] if acceptable else info["shares"]:
            low, high = (f"{bound * 100:.0f}" for bound in info["ranges"][nutrient])
            note = f" ({bounds} {low}–{high}%)" if nutrient in info["outside"] else ""
            parts.append(f"{self.kb.name(nutrient)} {info['shares'][nutrient] * 100:.1f}%{note}")
        return f"{title}: " + ", ".join(parts)
