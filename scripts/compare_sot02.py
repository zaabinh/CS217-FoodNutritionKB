"""So sánh P3 trước/sau đổi SOT02 trên cùng 2490 công thức cache, không gọi mạng.

Chạy sau remap_sot02_aliases.py và build_dishes.py: python scripts/compare_sot02.py
Input: build/{recipes.jsonl,dish_stats.json}, curation/ingredient_aliases.json,
       data/archive/smiling_2013/{build/dish_stats.json,curation/ingredient_aliases.json}.
Output: build/p3_sot02_comparison.json, docs/P3_SOT02_COMPARISON.md.
"""
import hashlib
import json
from pathlib import Path

from build_dishes import components, resolve_role

ROOT = Path(__file__).resolve().parents[1]


def mapping_counts(recipes, aliases):
    """Recipes và aliases -> số thành phần exact (tất cả/bắt buộc), không suy ra đã đủ gram."""
    total, required, mapped, mapped_required = 0, 0, 0, 0
    for recipe in recipes:
        for comp in components(recipe):
            alias = aliases.get(comp["key"])
            if alias and alias["role"] == "discard":
                continue
            total += 1
            is_required = alias is not None and resolve_role(alias, recipe) == "required"
            exact = alias is not None and alias["match"] == "exact"
            required += is_required
            mapped += exact
            mapped_required += exact and is_required
    return {"components": total, "required_classified": required, "mapped": mapped, "required_mapped": mapped_required}


def main():
    """Đọc snapshot và kết quả hiện tại, ghi so sánh số liệu/thay đổi blocker, trả None."""
    archive = ROOT / "data/archive/smiling_2013"
    recipe_path = ROOT / "build/recipes.jsonl"
    recipes = [json.loads(line) for line in recipe_path.read_text(encoding="utf-8").splitlines() if line]
    old_stats = json.loads((archive / "build/dish_stats.json").read_text(encoding="utf-8"))
    new_stats = json.loads((ROOT / "build/dish_stats.json").read_text(encoding="utf-8"))
    old_aliases = json.loads((archive / "curation/ingredient_aliases.json").read_text(encoding="utf-8"))["aliases"]
    new_aliases = json.loads((ROOT / "curation/ingredient_aliases.json").read_text(encoding="utf-8"))["aliases"]
    before, after = mapping_counts(recipes, old_aliases), mapping_counts(recipes, new_aliases)
    result = {"recipes_sha256": hashlib.sha256(recipe_path.read_bytes()).hexdigest(), "recipes": len(recipes),
              "before": {"foods_in_reference": 164, "mapping": before, "p3": old_stats},
              "after": {"foods_in_reference": 526, "mapping": after, "p3": new_stats},
              "delta": {k: after[k] - before[k] for k in before}, "crawl_again": False,
              "scope": "Giữ vai trò/định lượng/quota; alias đổi bằng tên Việt trùng chính xác. Không suy hệ số từ tỷ lệ thải bỏ."}
    (ROOT / "build/p3_sot02_comparison.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    lines = ["# P3 sau đổi SOT02\n\nCùng cache 2.490 công thức, không crawl lại. SHA-256 recipes.jsonl: "
             f"`{result['recipes_sha256']}`.\n\n",
             "| Chỉ tiêu | SMILING 2013 (archive) | Việt Nam 2007 |\n|---|---:|---:|\n",
             "| Thực phẩm tham chiếu | 164 | 526 |\n"]
    for field, label in (("valid", "Công thức hợp lệ"), ("selected", "Món được chọn"), ("codes_used", "Mã dùng trong món hợp lệ")):
        lines.append(f"| {label} | {old_stats[field]} | {new_stats[field]} |\n")
    for field, label in (("mapped", "Dòng thành phần khớp exact"), ("required_mapped", "Dòng bắt buộc khớp exact")):
        lines.append(f"| {label} | {before[field]} | {after[field]} |\n")
    lines.append("\nExact chỉ là khớp danh tính, chưa có nghĩa đủ định lượng/phần ăn được. "
                 "Vai trò đã duyệt giữ nguyên; không phân loại tự động các tên còn thiếu. "
                 "Mã giữa hai phiên bản không được coi tương đương. Chỉ chuyển alias khi tên Việt trùng duy nhất, "
                 "giữ state_mismatch/ambiguous và sản phẩm thương hiệu ở mức cũ. "
                 "Vì vậy bảng lớn hơn không bảo đảm nhiều alias exact hơn.\n\n"
                 "| Blocker/hành động | Trước | Sau |\n|---|---:|---:|\n")
    for issue in sorted(set(old_stats["issues"]) | set(new_stats["issues"])):
        lines.append(f"| `{issue}` | {old_stats['issues'].get(issue, 0)} | {new_stats['issues'].get(issue, 0)} |\n")
    lines.append("\n## Nguyên liệu chặn nhiều nhất sau đổi nguồn\n\n| Tên | Số dòng chặn |\n|---|---:|\n")
    for name, count in new_stats["top_blocking_ingredients"][:15]:
        lines.append(f"| {name} | {count} |\n")
    lines.append("\n## Kết luận và giới hạn\n\n"
                 "P3 vẫn BLOCKED; cải thiện số công thức hợp lệ là 0. Không nới ràng buộc để đạt quota. "
                 "Tỷ lệ thải bỏ mới được lưu nhưng không tự coi mọi gram trong công thức là khối lượng mua vào; "
                 "quả/củ/muỗng/mL và dầu hấp thụ vẫn cần bằng chứng riêng. Tên đồng nghĩa chưa trùng chính xác "
                 "cần duyệt với mã 2007; không chạy lại các đề xuất mã 2013. "
                 "FCT không cung cấp bằng chứng đầy đủ về dị ứng/diet, nên không tái dùng danh sách mã 2013 cho Food mới.\n\n"
                 "Không chạy sinh bữa/menu hay thay KB giao trong nhiệm vụ này; 0 món chưa thể đạt quota 150/120/30. "
                 "Dữ liệu engine hồi quy cũ nằm trong tests/fixtures/archive, không đưa vào pipeline mới.\n")
    (ROOT / "docs/P3_SOT02_COMPARISON.md").write_text("".join(lines), encoding="utf-8")
    print(json.dumps({"before": before, "after": after, "valid_before": old_stats["valid"], "valid_after": new_stats["valid"]}))


if __name__ == "__main__":
    main()
