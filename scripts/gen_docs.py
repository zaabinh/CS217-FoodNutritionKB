"""Sinh bảng tài liệu docs/kb/{concepts,relations,rules,sources}.md từ schema/*.json để tài liệu không lệch JSON.

Ví dụ:  python scripts/gen_docs.py          # ghi đè 4 tệp docs/kb/; không có tham số; mã thoát 0
Phần mô tả tay (mô hình, cách tổ chức) nằm ở docs/kb/model.md, docs/kb/kb_organization.md; cách chạy pipeline ở README.md.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCHEMA, DOCS = ROOT / "schema", ROOT / "docs" / "kb"
HEADER = "<!-- Sinh tự động bởi scripts/gen_docs.py từ schema/*.json; sửa JSON rồi chạy lại, không sửa tay. -->\n\n"


def load(name):
    return json.loads((SCHEMA / name).read_text(encoding="utf-8"))


def cell(text):
    return str(text).replace("|", "\\|").replace("\n", " ")


def attr_text(a):
    bits = ["|".join(a["type"]) if isinstance(a["type"], list) else a["type"]]
    if "enum" in a:
        bits.append("{" + ", ".join(map(str, a["enum"])) + "}")
    for k in ("minimum", "maximum", "unit"):
        if k in a:
            bits.append(f"{k}={a[k]}")
    if a.get("properties"):
        bits.append("gồm " + ", ".join(a["properties"]))
    return f"`{a['name']}`{'*' if a.get('required') else ''}: " + " ".join(bits)


def concepts():
    doc = load("concepts.json")
    lines = [HEADER, "# Concepts và Attributes\n\n`*` = bắt buộc. Cú pháp và ví dụ lấy nguyên từ "
             "[schema/concepts.json](../../schema/concepts.json).\n\n| Concept | Ý nghĩa | Thuộc tính | Luật liên quan |\n|---|---|---|---|\n"]
    for c in doc["concepts"]:
        attrs = "<br>".join(cell(attr_text(a)) for a in c["attributes"])
        lines.append(f"| `{c['id']}` ({cell(c['display_name'])}) | {cell(c['description'])} | {attrs} | "
                     f"{', '.join(c.get('related_rule_ids', []))} |\n")
    return "".join(lines)


def relations():
    doc = load("relations.json")
    lines = [HEADER, "# Relations\n\nNguồn: [schema/relations.json](../../schema/relations.json). Bội số đọc theo "
             "`objects_per_subject` / `subjects_per_object`.\n\n| Mã | Chữ ký | Bội số | Thuộc tính cạnh | Ý nghĩa và ràng buộc |\n|---|---|---|---|---|\n"]
    for r in doc["relations"]:
        card = r.get("cardinality", {})
        edge = ", ".join(r.get("edge_attributes", {})) or "—"
        text = cell(r["meaning"]) + ("<br>" + "<br>".join(cell(x) for x in r.get("constraints", [])) if r.get("constraints") else "")
        lines.append(f"| {r['id'].upper()} | `{r['signature']}` | {card.get('objects_per_subject', '')} / "
                     f"{card.get('subjects_per_object', '')} | {edge} | {text} |\n")
    return "".join(lines)


def rules():
    doc = load("rules.json")
    lines = [HEADER, "# Rules IF–THEN\n\nNguồn: [schema/rules.json](../../schema/rules.json). `hard` = ràng buộc, "
             "`soft` = tiêu chí xếp hạng, `calculation` = tính toán. THEN tóm tắt từ `exec.then` (hành động, giá trị, lý do).\n\n"
             "## Thứ tự xử lý\n\n"]
    for step in doc["evaluation_plan"]:
        lines.append(f"- {cell(json.dumps(step, ensure_ascii=False))}\n")
    lines.append("\n## Bảng luật\n\n| Mã | Tên | Pha / loại / ưu tiên | IF | THEN | Nguồn |\n|---|---|---|---|---|---|\n")
    for r in doc["rules"]:
        cond = r.get("if_all") or r.get("if_any") or []
        joiner = " VÀ " if "if_all" in r else " HOẶC "
        then = r["exec"]["then"]
        summary = then["action"] + "".join(f", {k}={then[k]}" for k in ("value", "reason", "output") if k in then)
        lines.append(f"| {r['id']} | {cell(r['name'])} | {r['phase']} / {r['kind']} / {r['priority']} | "
                     f"{cell(joiner.join(cond))} | {cell(summary)} | {', '.join(r['source_ids'])} |\n")
    return "".join(lines)


def sources():
    doc = load("sources.json")
    lines = [HEADER, "# Nguồn\n\nNguồn: [schema/sources.json](../../schema/sources.json). Mỗi Fact/Rule ghi `source_ids`.\n\n"
             "| ID | Tiêu đề | Loại | Vị trí / phạm vi | URL | Ngày truy xuất |\n|---|---|---|---|---|---|\n"]
    for s in doc["sources"]:
        lines.append(f"| `{s['id']}` | {cell(s.get('title', ''))} | {s.get('kind', '')} | {cell(s.get('locator', ''))} | "
                     f"{s.get('url', '') or '—'} | {s.get('retrieved_on', '') or '—'} |\n")
    return "".join(lines)


def main():
    for name, fn in (("concepts.md", concepts), ("relations.md", relations), ("rules.md", rules), ("sources.md", sources)):
        (DOCS / name).write_text(fn(), encoding="utf-8")
        print(f"đã ghi docs/kb/{name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
