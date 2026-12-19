"""Trích toàn bộ PDF BTP Việt Nam 2007 bằng pypdf, không OCR hoặc đoán số liệu.

Chạy: python scripts/extract_vietnam_fct.py
Input: data/raw/BangTPthucphamVN.pdf; output: data/raw/BangTPthucphamVN.json.
Cần pypdf==7.4.1. Lưu plain/layout, tọa độ, font, ô bảng và SHA-256 nguồn.
"""
import argparse
import hashlib
import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# TCVN3 chỉ áp dụng cho font Vn*, không làm hỏng các đoạn Unicode bên cạnh.
TCVN = "µ¸¶·¹¨»¾¼½Æ©ÇÊÈÉË®ÌÐÎÏÑªÒÕÓÔÖ×ÝØÜÞßãáâä«åèæçé¬êíëìîïóñòô\u00adõøö÷ùúýûüþ¡¢§£¤¥¦"
UNICODE = "àáảãạăằắẳẵặâầấẩẫậđèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵĂÂĐÊÔƠƯ"
TRANSLATION = str.maketrans(TCVN + "μ−", UNICODE + "àư")


def decode_font(text, font):
    """Đổi text của font TCVN3 sang Unicode; trả chuỗi, giữ font khác nguyên vẹn."""
    if "Vn" not in font:
        return text
    text = text.translate(TRANSLATION)
    return text.upper() if "ArialH" in font else text


def extract_page(page, number):
    """Nhận pypdf.PageObject và trang PDF từ 1; trả bản ghi thô có tọa độ/ô bảng."""
    spans, glyphs, runs = [], [], {}
    fonts = page.get("/Resources", {}).get("/Font", {})
    state = {"font": None, "size": 1, "tc": 0, "tw": 0, "scale": 1}

    def text_visitor(text, cm, tm, font, size):
        """Ghi text/font/toạ độ pypdf; không sửa nội dung raw."""
        if text.strip():
            font_name = str(font.get("/BaseFont", "")) if font else ""
            spans.append({"text": text, "decoded": decode_font(text, font_name),
                          "x": round(tm[4] * cm[0] + tm[5] * cm[2] + cm[4], 3),
                          "y": round(tm[4] * cm[1] + tm[5] * cm[3] + cm[5], 3), "font": font_name})

    def operand_visitor(op, args, cm, tm):
        """Tách glyph số theo Widths/Tc/Tw/Tz/TJ; tránh dính giá trị với cột TLTK."""
        if op == b"Tf":
            state.update(font=fonts[args[0]].get_object(), size=float(args[1]))
        elif op in (b"Tc", b"Tw", b"Tz"):
            state[{b"Tc": "tc", b"Tw": "tw", b"Tz": "scale"}[op]] = float(args[0]) / (100 if op == b"Tz" else 1)
        elif op in (b"Tj", b"TJ") and state["font"]:
            parts = args if op == b"Tj" else args[0]
            strings = [bytes(p) for p in parts if isinstance(p, (bytes, bytearray))]
            if not strings or not re.search(rb"[0-9-]", b"".join(strings)):
                return
            font, offset = state["font"], 0.0
            run_glyphs = []
            widths, first = font.get("/Widths", []), int(font.get("/FirstChar", 0))
            for part in parts:
                if not isinstance(part, (bytes, bytearray)):
                    offset -= float(part) * state["size"] * state["scale"] / 1000
                    continue
                for char in part:
                    x, y = tm[4] + offset * tm[0], tm[5] + offset * tm[1]
                    if chr(char) in "0123456789.,+-":
                        run_glyphs.append({"text": chr(char), "x": round(x * cm[0] + y * cm[2] + cm[4], 3),
                                           "y": round(x * cm[1] + y * cm[3] + cm[5], 3)})
                    width = float(widths[char - first]) if 0 <= char - first < len(widths) else 0
                    offset += (width * state["size"] / 1000 + state["tc"] + (state["tw"] if char == 32 else 0)) * state["scale"]
            glyphs.extend(run_glyphs)
            # Có các lần in đè trùng nội dung/toạ độ; lượt vẽ sau có spacing đúng.
            runs[(b"".join(strings), round(tm[4], 1), round(tm[5], 1))] = run_glyphs

    plain = page.extract_text(visitor_text=text_visitor, visitor_operand_before=operand_visitor)
    layout = page.extract_text(extraction_mode="layout")
    visible_spans = list({(s["text"].strip(), round(s["x"], 1), round(s["y"], 1)): s for s in spans}.values())
    visible_glyphs = [g for run in runs.values() for g in run]
    # Các đường kẻ dọc mảnh cho ba cột ĐV/Value/Source của mỗi nửa bảng.
    borders = sorted({round(float(a[0]), 2) for a, op in page.get_contents().operations
                      if op == b"re" and 0 < float(a[2]) < 0.3 and float(a[3]) > 10})
    table = []
    if re.search(r"STT:\s*\d+", plain):
        if len(borders) != 6:
            raise ValueError(f"Trang {number}: cần 6 biên cột, có {borders}")
        for side, (unit_x, value_x, source_x) in enumerate((borders[:3], borders[3:])):
            label_x = 0 if side == 0 else (float(page.mediabox.width) / 2 - 10)
            for unit in visible_spans:
                if not re.match(r"^(?:KCal|Kcal|KJ|kJ|mg|[μµ]?g)(?:\s|$)", unit["text"].strip()) or not unit_x <= unit["x"] < value_x or unit["y"] > 675:
                    continue
                y = unit["y"]
                label = "".join(s["decoded"].strip("\n") for s in sorted(visible_spans, key=lambda s: s["x"])
                                if label_x <= s["x"] < unit_x and abs(s["y"] - y) < 1.5).strip()
                cells = []
                for left, right in ((value_x, source_x), (source_x, source_x + 35)):
                    cells.append("".join(g["text"] for g in sorted(visible_glyphs, key=lambda g: g["x"])
                                         if left <= g["x"] < right and abs(g["y"] - y) < 1.5))
                unit_text = "".join(s["decoded"].strip() for s in sorted(visible_spans, key=lambda s: s["x"])
                                    if unit_x <= s["x"] < value_x and abs(s["y"] - y) < 1.5)
                unit_text = re.match(r"KCal|Kcal|KJ|kJ|mg|[μµ]?g", unit_text)[0]
                table.append({"label": label, "unit": unit_text, "value_text": cells[0],
                              "reference": cells[1], "x": unit["x"], "y": y, "side": side})
    return {"source_page": number, "text": plain, "layout": layout,
            "text_decoded": "\n".join(s["decoded"] for s in sorted(spans, key=lambda s: (-round(s["y"]), s["x"]))),
            "spans": spans, "numeric_glyphs": glyphs, "table": table}


def inside_repo(user_path, flag):
    """Path tuyệt đối của user_path nếu nằm trong repo; ngoài repo thì thoát (chặn path traversal)."""
    base = os.path.realpath(ROOT)
    path = os.path.realpath(user_path)
    try:
        inside = os.path.commonpath((base, path)) == base
    except ValueError:   # khác ổ đĩa trên Windows
        inside = False
    if not inside:
        raise SystemExit(f"{flag} phải nằm trong {base}")
    return Path(path)


def main():
    """Đọc đường dẫn CLI, trích toàn bộ trang và ghi JSON ổn định; lỗi thì không ghi đích."""
    from pypdf import PdfReader, __version__
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=ROOT / "data/raw/BangTPthucphamVN.pdf")
    parser.add_argument("--output", type=Path, default=ROOT / "data/raw/BangTPthucphamVN.json")
    args = parser.parse_args()
    input_path = inside_repo(args.input, "--input")
    output_path = inside_repo(args.output, "--output")
    reader = PdfReader(input_path)
    pages = []
    for i, page in enumerate(reader.pages, 1):
        pages.append(extract_page(page, i))
        if i % 50 == 0:
            print(f"{i}/{len(reader.pages)}", flush=True)
    result = {"source_id": "source_sot02", "source_file": input_path.name,
              "sha256": hashlib.sha256(input_path.read_bytes()).hexdigest(),
              "pypdf_version": __version__, "pages": pages}
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = output_path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(result, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    temporary.replace(output_path)
    print(f"{len(pages)} trang -> {output_path}")


if __name__ == "__main__":
    main()
