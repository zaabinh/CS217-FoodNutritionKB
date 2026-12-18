"""Bộ nhớ làm việc: thêm Facts tạm thời lên CSTT gốc mà không sửa CSTT gốc.

Hồ sơ người dùng nhập lúc chạy (và thực đơn do máy đề xuất) chỉ tồn tại trong
KnowledgeBase mới do ``extend`` trả về. Tệp trong kb/ và đối tượng gốc giữ nguyên,
nên nhiều người dùng có thể dùng chung một CSTT gốc.
"""
from __future__ import annotations

from kb_loader import KnowledgeBase


def extend(kb: KnowledgeBase, entities: dict[str, list[dict]] | None = None,
           edges: list[dict] | None = None, sources: list[dict] | None = None) -> KnowledgeBase:
    """Trả về KnowledgeBase mới = CSTT gốc + các thực thể, cạnh và nguồn tạm thời."""
    facts = dict(kb.raw["facts"])
    facts["entities"] = dict(facts["entities"])
    for concept, items in (entities or {}).items():
        facts["entities"][concept] = [*facts["entities"].get(concept, []), *items]
    facts["edges"] = [*facts["edges"], *(edges or [])]
    known = {s["id"] for s in facts["sources"]}
    facts["sources"] = [*facts["sources"], *(s for s in sources or [] if s["id"] not in known)]
    return KnowledgeBase({**kb.raw, "facts": facts})
