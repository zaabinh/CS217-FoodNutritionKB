"""Tư vấn cho một hồ sơ nhập lúc chạy: hồ sơ -> bộ nhớ làm việc -> suy diễn -> kết quả dạng JSON.

    advisor = Advisor()                       # nạp và kiểm tra CSTT một lần
    consultation = advisor.consult(profile)   # suy diễn cho một hồ sơ
    consultation.recommend("dish", top=5)
    consultation.explain("dish_rice_chicken")

Mọi kết luận lấy từ engine; lớp này chỉ chọn và diễn đạt lại cho người dùng.
"""
from __future__ import annotations

from engine import ELIGIBLE, REJECTED, REVIEW, Engine
from explain import DETAIL_VI, LEVEL_VI, REASON_VI, describe_premise, label, rule_name
from kb_loader import KnowledgeBase
from services.profile import RUNTIME_SOURCE, RUNTIME_USER, Profile, form_options, parse_profile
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
        profile = parse_profile(self.kb, data)
        kb = extend(self.kb, {"user_profile": [profile.entity]}, profile.edges, [RUNTIME_SOURCE])
        return Consultation(kb, profile)


class Consultation:
    """Kết quả suy diễn cho một hồ sơ; tồn tại trong bộ nhớ, không ghi ra tệp."""

    def __init__(self, kb: KnowledgeBase, profile: Profile):
        self.kb, self.profile = kb, profile
        self.engine = Engine(kb)
        self.result = self.engine.infer(RUNTIME_USER)

    # ----- tổng quan --------------------------------------------------------
    def summary(self) -> dict:
        energy = {}
        for name, info in self.result.user_values.items():
            energy[name] = {"value": info["value"], "unit": info.get("unit"), "rule_id": info["rule_id"],
                            "detail": info["detail"]}
        counts = {}
        for level in LEVELS:
            statuses = [self.result.status(x["id"]) for x in self.kb.items(level)]
            counts[level] = {s: statuses.count(s) for s in (ELIGIBLE, REVIEW, REJECTED)}
        return {"name": self.profile.entity["name"], "energy": energy, "counts": counts,
                "warnings": list(self.profile.warnings), "notice": NOTICE}

    # ----- gợi ý ------------------------------------------------------------
    def recommend(self, level: str = "dish", top: int | None = 5) -> dict:
        if level not in LEVELS:
            raise ValueError(f"level phải thuộc {LEVELS}")
        ranking = self.engine.rank(self.result, concept=level)
        items = []
        for rank, item in enumerate(ranking["order"][:top], 1):
            scores = ranking["scores"][item]
            values = self.result.item_values.get(item, {})
            items.append({"rank": rank, "id": item, "name": self.kb.name(item), "nutrients": self.nutrients(item),
                          "energy_ratio": values.get("energy_ratio"), "energy_level": values.get("energy_level"),
                          "reasons": [{"rule_id": rid, "text": text} for rid, info in scores.items()
                                      if (text := self._criterion(info))],
                          "trade_off": self._trade_off(ranking, item)})
        excluded = [{"id": e["id"], "name": self.kb.name(e["id"]), "status": e["status"],
                     "status_text": STATUS_TEXT[e["status"]], "reasons": self.reasons(e["id"])}
                    for e in ranking["excluded"]]
        return {"level": level, "basis": BASIS_TEXT[level], "total_eligible": len(ranking["order"]), "items": items,
                "excluded": excluded, "message": None if items else self._why_empty(excluded), "notice": NOTICE}

    def _trade_off(self, ranking, item) -> dict | None:
        """Nói rõ cái giá khi món được xếp trên một món tốt hơn chút ít về mục tiêu."""
        order = ranking["order"]
        for rid, info in ranking["scores"][item].items():
            if "tier" not in info or info["value"] is None:
                continue
            key = "distance" if "distance" in info else "value"
            sign = 1 if info.get("direction") == "desc" else -1      # giá trị lớn hơn hay nhỏ hơn là tốt
            below = [(sign * (other[key] - info[key]), x) for x in order[order.index(item) + 1:]
                     if (other := ranking["scores"][x][rid])["tier"] == info["tier"]]
            gap, better = max(below, default=(0, None))
            if gap >= 0.05:                                           # dưới mức hiển thị một chữ số lẻ
                text = (f"{'lệch mục tiêu nhiều hơn' if key == 'distance' else 'ít hơn' if sign > 0 else 'nhiều hơn'} "
                        f"{gap:.1f} {info['unit']} {self.kb.name(info['nutrient'])} so với {self.kb.name(better)}; "
                        f"chênh trong mức {info['tolerance'] * 100:.0f}% nên được coi là ngang nhau")
                return {"rule_id": rid, "text": text, "compared_to": better, "gap": round(gap, 2)}
        return None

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
            names = [self.kb.name(f) for f in foods]
            out.append({"rule_id": rule_id, "summary": summary, "foods": names,
                        "text": summary + (f" ({', '.join(names)})" if names else "")})
        return out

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
            text = f"{self.kb.name(info['nutrient'])} {info['value']:.1f} {info.get('unit', '')}".strip()
            return text + (f", lệch {info['distance']:.0f} so với mục tiêu {info['target']:g}" if "distance" in info else "")
        if "likes" in info:
            parts = [("có thực phẩm bạn thích: ", info["likes"]), ("có thực phẩm bạn không thích: ", info["dislikes"])]
            return "; ".join(t + ", ".join(map(self.kb.name, f)) for t, f in parts if f) or None
        if "level" in info:
            return LEVEL_VI[info["level"]]
        if "balanced" in info:
            if info["shares"] is None:
                return None
            parts = []
            for n, share in info["shares"].items():
                low, high = info["ranges"][n]
                parts.append(f"{self.kb.name(n)} {share * 100:.1f}%" + (
                    f" (khuyến nghị {low * 100:.0f}–{high * 100:.0f}%)" if n in info["outside"] else ""))
            return "tỷ lệ năng lượng: " + ", ".join(parts)
        if "covered" in info:
            missing = ", ".join(self.kb.name(g) for g in info["missing"])
            return f"có {info['value']}/{info['required']} nhóm thực phẩm" + (f", thiếu {missing}" if missing else "")
        return None
