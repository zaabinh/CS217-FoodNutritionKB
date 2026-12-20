"""Các khối HTML của giao diện. Hàm ở đây nhận dữ liệu và trả về chuỗi, không gọi Streamlit."""
from __future__ import annotations

from ui.fmt import NUTRIENT, derivation, esc, listing, num, percent, plain, portion, sentence, short
from ui.plate import glass_svg, image, plate_svg

SLOTS = {"breakfast": "sun", "lunch": "tomato", "dinner": "taro"}
NOTHING = {"R18": "Không lệch quá mức", "R08": "Không có món thích hay không thích"}      # luật không có gì để nói
LAYOUT = {0: "", 1: "", 2: " three"}      # bày đĩa theo số món đi kèm
SCALE_MAX = 1.25          # thước năng lượng kéo tới 125% mục tiêu


BROTH, PORRIDGE = "#F9DFA0", "#FAF3DF"


def dish_plate(kb, dish: str, detail: float = 1.0, title: bool = True) -> str:
    role = kb.attr(dish, "role")
    liquid = BROTH if role == "soup" else PORRIDGE if kb.name(dish).startswith("Cháo") else None
    items = [(kb.name(e["object_id"]), kb.group_of(e["object_id"]), e["attributes"]["amount_g"])
             for e in kb.objects("uses_ingredient", dish)]
    drawing = glass_svg(items) if role == "drink" else plate_svg(items, dish, detail, liquid)
    return image(drawing, esc(kb.name(dish)) if title else "")


def logo() -> str:
    return '<div class="brand"><img src="app/static/icon.svg" alt="">Cơm ngày 3 bữa</div>'


# ----- các bước hỏi --------------------------------------------------------------------
def energy_panel(levels: list[dict], chosen: str | None, undisclosed: bool = False, basis: str = "", own: bool = False) -> str:
    """Nhu cầu năng lượng theo ba mức vận động; levels: [{id, name, value}]."""
    if not levels:
        text = ("Không có giới tính thì chưa ước tính được năng lượng. Bạn vẫn nhận được thực đơn, chỉ là không biết đã đủ hay chưa."
                if undisclosed else "Cho biết tuổi và giới tính, nhu cầu năng lượng sẽ hiện ở đây.")
        return f'<div class="side sun"><h3>Mỗi ngày bạn cần bao nhiêu?</h3><p>{text}</p><div class="empty-plate"></div></div>'
    top = max(x["value"] for x in levels)
    picked = next((x for x in levels if x["id"] == chosen), None)
    head = (f'<h3>Bạn cần khoảng</h3><p class="big">{num(picked["value"])} <small>kcal mỗi ngày</small></p>' if picked else
            '<h3>Vận động nhiều hay ít?</h3><p>Cùng tuổi và giới tính, nhu cầu thay đổi theo mức vận động.</p>')
    bars = "".join(f'<li class="{"on" if x["id"] == chosen else ""}"><span>{esc(x["name"])}</span>'
                   f'<i style="width:{x["value"] / top * 100:.0f}%"></i><b>{num(x["value"])}</b></li>' for x in levels)
    note = esc(plain(basis)) + ("" if own else " Nhập cân nặng và chiều cao để tính riêng cho bạn.")
    return f'<div class="side sun">{head}<ul class="bars">{bars}</ul><p class="note">{note}</p></div>'


def table_panel(dishes: list[dict], causes: dict[str, int]) -> str:
    """Bàn ăn: món nào không dùng được thì mờ đi. dishes: [{name, ok, svg}]."""
    left = sum(d["ok"] for d in dishes)
    plates = "".join(f'<span class="{"" if d["ok"] else "off"}" title="{esc(d["name"])}">{d["svg"]}</span>' for d in dishes)
    size = "few" if len(dishes) <= 16 else "some" if len(dishes) <= 48 else "many"
    why = "".join(f"<li><b>{n} món</b> {esc(cause)}</li>" for cause, n in causes.items())
    head = "Mọi món đều dùng được" if left == len(dishes) else f"Còn {left} trong {len(dishes)} món"
    return (f'<div class="side tomato"><h3>{head}</h3><div class="table {size}">{plates}</div>'
            + (f'<ul class="why">{why}</ul>' if why else '<p class="note">Món không hợp sẽ mờ đi khi bạn trả lời.</p>') + "</div>")


def goal_panel(title: str, items: list[dict], message: str | None = None) -> str:
    """Ba món đứng đầu theo mục tiêu; items: [{name, svg, figure}]. message nói vì sao không có món nào."""
    if not items:
        return f'<div class="side taro"><h3>Chưa có món nào phù hợp</h3><p>{esc((message or "").removeprefix("Chưa có lựa chọn phù hợp. "))}</p></div>'
    rows = "".join(f'<li>{x["svg"]}<div><b>{esc(x["name"])}</b><span>{esc(x["figure"])}</span></div></li>' for x in items)
    return f'<div class="side taro"><h3>{esc(title)}</h3><ol class="top3">{rows}</ol></div>'


# ----- thực đơn -----------------------------------------------------------------------
def meal_head(meal: dict, kb) -> str:
    main, *others = meal["dishes"]
    plates = f'<div class="plates{LAYOUT.get(len(others), " four")}"><div class="lead">{dish_plate(kb, main["id"])}</div>'
    plates += "".join(f'<div class="extra">{dish_plate(kb, d["id"], .6)}</div>' for d in others) + "</div>"
    return f'<div class="meal-top"><h3>{esc(meal["name"])}</h3><p>{num(meal["energy"])} kcal</p></div>{plates}'


def dish_line(dish: dict) -> str:
    return f'<p class="line">{portion(dish["portion"], dish["name"])}, {num(dish["energy"])} kcal</p>'


def energy_scale(plan: dict, own: bool, band=(0.9, 1.1)) -> str:
    """Ba bữa cộng lại so với nhu cầu; vùng sáng là 90–110%."""
    target, total = plan["energy_target"], plan["nutrients"]["energy"]["value"]
    if not target:
        return f'<div class="scale"><p><b>{num(total)} kcal</b> cả ngày. Chưa đủ thông tin để biết bạn cần bao nhiêu.</p></div>'
    top = max(SCALE_MAX, plan["energy_ratio"] + .05)
    parts = "".join(f'<i class="{SLOTS[m["slot"]]}" style="width:{m["energy"] / target / top * 100:.2f}%"></i>' for m in plan["meals"])
    low, high = (b / top * 100 for b in band)
    inside = band[0] <= plan["energy_ratio"] <= band[1]
    verdict = "nằm trong mức đủ" if inside else "thấp hơn mức đủ" if plan["energy_ratio"] < band[0] else "cao hơn mức đủ"
    return (f'<div class="scale"><p><b>{num(total)}</b> trong {num(target)} kcal {"bạn" if own else "người mẫu"} cần, {verdict} '
            f'({percent(band[0])} đến {percent(band[1])})</p><div class="track">'
            f'<u style="left:{low:.2f}%;width:{high - low:.2f}%"></u>{parts}<s style="left:{100 / top:.2f}%"></s></div></div>')


def macro_bars(macros: list[dict]) -> str:
    """Tỷ lệ đạm, béo, bột đường; dải đậm là khoảng khuyến nghị."""
    rows = []
    for m in macros:
        note = "trong khoảng" if m["inside"] else "cao hơn" if m["share"] > m["high"] else "thấp hơn"
        rows.append(f'<li class="{"ok" if m["inside"] else "out"}"><span>{NUTRIENT[m["id"]]}</span><div class="range">'
                    f'<u style="left:{m["low"] * 125:.1f}%;width:{(m["high"] - m["low"]) * 125:.1f}%"></u>'
                    f'<s style="left:{min(m["share"] * 125, 100):.1f}%"></s></div>'
                    f'<b>{percent(m["share"])}</b><em>{note} {percent(m["low"]).rstrip("%")}–{percent(m["high"])}</em></li>')
    return f'<div class="facts"><h3>Cân đối chất</h3><ul class="macros">{"".join(rows)}</ul></div>'


def goal_line(goal: dict | None, name: str) -> str | None:
    """Một câu về mức đạt mục tiêu của thực đơn, theo cách luật so sánh mục tiêu đó."""
    if not goal or goal["value"] is None:
        return None
    what = NUTRIENT[goal["nutrient"]]
    if "low" in goal:
        by_share = "share" in goal
        value, scale, unit = (goal["share"], 100, "% năng lượng") if by_share else (goal["value"], 1, f" {goal['unit']}")
        if goal["high"] is None:
            place = "chưa tới" if goal["distance"] else "đủ"
            return f"{what} {num(value * scale)}{unit}, {place} mức {num(goal['low'] * scale)}{unit} cần cho mục tiêu {name}."
        place = "nằm trong" if not goal["distance"] else "thấp hơn" if value < goal["low"] else "cao hơn"
        wanted = f"{num(goal['low'] * scale)}–{num(goal['high'] * scale)}{unit}"
        return f"{what} {num(value * scale)}{unit}, {place} khoảng {wanted} cần cho mục tiêu {name}."
    if goal.get("target"):
        return f"Lệch {num(goal['distance'])} kcal so với mức {num(goal['target'])} kcal cho mục tiêu {name}."
    return f"Cả ngày có {num(goal['value'])} {goal['unit']} {what.lower()}, chất bạn muốn tăng." if "direction" in goal else None


def why_plan(plan: dict, goal_name: str) -> str:
    lines = [x for x in [goal_line(plan["goal"], goal_name)] if x]
    if plan["likes"]:
        lines.append(f"Có thứ bạn thích: {listing(map(short, plan['likes']))}.")
    if plan["dislikes"]:
        lines.append(f"Có thứ bạn không thích lắm: {listing(map(short, plan['dislikes']))}.")
    groups = plan["groups"]
    if groups:
        full = not groups["missing"]
        lines.append(f"Đủ cả {groups['required']} nhóm thực phẩm." if full else
                     f"Có {groups['covered']} trong {groups['required']} nhóm thực phẩm, thiếu {', '.join(groups['missing']).lower()}.")
    if plan["trade_off"]:
        lines.append("Đổi lại, " + plain(plan["trade_off"]["text"]).split(";")[0] + ".")
    notes = "".join(f'<li class="warn">{esc(n)}</li>' for n in plan["notes"])
    return f'<div class="facts"><h3>Vì sao là thực đơn này</h3><ul class="reasons">{"".join(f"<li>{esc(x)}</li>" for x in lines)}{notes}</ul></div>'


def needs(values: dict) -> str:
    """Từng bước tính nhu cầu: mã luật, kết quả và phép tính."""
    names = {"energy_requirement": "Nhu cầu năng lượng", "energy_target": "Mức cần đạt", "protein_range": "Đạm cần đạt",
             "fiber_range": "Chất xơ cần đạt", "calcium_range": "Canxi cần đạt"}
    rows = ""
    for key, name in names.items():
        info = values.get(key)
        if info and info["value"] is not None:
            value = info["value"]
            shown = num(value) if not isinstance(value, dict) else (
                f"từ {num(value['low'])}" if value["high"] is None else f"{num(value['low'])}–{num(value['high'])}")
            rows += (f'<li><code>{info["rule_id"]}</code><b>{name}: {shown} {esc(info["unit"])}</b>'
                     f'<span>{esc(derivation(info["detail"]))}</span></li>')
    return f'<ul class="needs">{rows}</ul>' if rows else ""


def logic_panel(result: dict, plans: list[dict], rules: list[tuple[str, str]], counts: tuple[int, int], values: dict) -> str:
    """Phần dành cho người muốn xem suy luận: số liệu tìm kiếm và bảng so ba thực đơn theo từng luật."""
    search, (usable, total) = result["search"], counts
    steps = [(f"{total} món", "trong cơ sở tri thức"), (f"{usable} món", "qua các luật R01–R05, R12, R21"),
             (f"{num(search['combinations_checked'])} cách ghép", "được xét khi tìm kiếm"),
             (f"{search['verified_by_engine']} thực đơn", "chạy lại qua bộ luật"), (f"{len(plans)} thực đơn", "khác nhau, đưa cho bạn")]
    flow = "".join(f"<li><b>{a}</b>{b}</li>" for a, b in steps)
    head = "".join(f"<th>{esc(p['name'])}</th>" for p in plans)
    body = ""
    for rule, name in rules:
        cells = [next((plain(r["text"]) for r in p["reasons"] if r["rule_id"] == rule), None) for p in plans]
        body += (f'<tr><th><code>{rule}</code>{esc(name)}</th>'
                 + "".join(f"<td>{esc(sentence(c).rstrip('.')) if c else NOTHING.get(rule, 'Không ảnh hưởng')}</td>" for c in cells) + "</tr>")
    ties = "".join(f" {esc(p['name'])} {esc(plain(p['trade_off']['text']))}." for p in plans if p["trade_off"])
    return (f'<div class="logic"><h3>Hệ thống đã suy luận thế nào</h3>{needs(values)}<ol class="flow">{flow}</ol>'
            f'<p>Các thực đơn được so lần lượt từ luật trên xuống, dừng ở luật đầu tiên phân định được.{ties}</p>'
            f'<div class="scroll"><table><thead><tr><th>Luật xếp hạng</th>{head}</tr></thead><tbody>{body}</tbody></table></div></div>')


# ----- món ăn -------------------------------------------------------------------------
def ingredients(kb, dish: str, blamed: set[str]) -> str:
    servings = kb.attr(dish, "servings")
    amounts = sorted(((e["object_id"], e["attributes"]["amount_g"] / servings) for e in kb.objects("uses_ingredient", dish)), key=lambda x: -x[1])
    top = amounts[0][1]
    rows = "".join(f'<li class="{"bad" if food in blamed else ""}"><span>{esc(short(kb.name(food)))}</span>'
                   f'<i style="width:{grams / top * 100:.0f}%"></i><b>{num(grams)} g</b></li>' for food, grams in amounts)
    return f'<div class="facts"><h3>Nguyên liệu một phần</h3><ul class="bars thin">{rows}</ul></div>'


def recipe(kb, dish: str) -> str:
    """Đường dẫn tới công thức gốc, kèm chỗ hệ thống tự ước lượng."""
    url, note = kb.attr(dish, "recipe_url"), kb.attr(dish, "note")
    if not url:
        return ""
    link = "Xem bảng thành phần ở Viện Dinh dưỡng" if "viendinhduong.vn" in url else "Xem cách nấu ở Món Ngon Mỗi Ngày"
    return (f'<p class="recipe"><a href="{esc(url)}" target="_blank" rel="noopener">{link}</a>'
            f'{esc(note or "")}</p>')


def nutrients(cells: dict) -> str:
    rows = "".join(f"<div><dt>{NUTRIENT[k]}</dt><dd>{num(c['value'], 0 if k in ('energy', 'calcium') else 1)}"
                   f"{' ' + c['unit'] if c['value'] is not None else ''}</dd></div>" for k, c in cells.items())
    return f'<div class="facts"><h3>Dinh dưỡng một phần</h3><dl class="nutri">{rows}</dl></div>'


def verdict(detail: dict) -> str:
    if not detail["reasons"]:
        return '<p class="verdict ok">Món này hợp với bạn: không chạm vào dị ứng, kiểu ăn hay thứ bạn tránh.</p>'
    text = " ".join(sentence(plain(r["text"])) for r in detail["reasons"])
    return f'<p class="verdict no">{esc(text)}</p>'


def trace(detail: dict) -> str:
    """Chuỗi suy luận của một món: luật, đường lan truyền, dữ kiện."""
    out = []
    for step in detail["trace"]:
        path = "".join(f"<span>{esc(short(x['name']) if x['id'].startswith('food_') else x['name'])}</span>" for x in step["path"])
        facts = "".join(f"<li>{esc(p)}</li>" for p in step["premises"])
        out.append(f'<li><p><code>{step["rule_id"]}</code>{esc(step["rule_name"])}</p>' + (f'<div class="path">{path}</div>' if len(step["path"]) > 1 else "") +
                   f'<ul class="premises">{facts}</ul></li>')
    return f'<div class="logic small"><h3>Chuỗi suy luận</h3><ol class="trace">{"".join(out)}</ol></div>'


def diagnosis(result: dict) -> str:
    if result["diagnosis"]["common_cause"]:
        return f'<div class="alert"><p>{esc(result["message"])}</p></div>'
    rows = "".join(f"<li><b>{esc(s['name'])}</b> còn {s['usable']} trong {s['total']} món"
                   + "".join(f"<span>{len(b['dishes'])} món {esc(b['cause'])}</span>" for b in s["blocked"]) + "</li>"
                   for s in result["diagnosis"]["slots"])
    return f'<div class="alert"><p>{esc(result["message"])}</p><ul>{rows}</ul></div>'
