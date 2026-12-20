"""Trang kết quả: thực đơn trong ngày, danh sách món, và phần xem suy luận."""
from __future__ import annotations

from collections.abc import Callable

import streamlit as st

from engine import ELIGIBLE
from explain import rule_name
from llm.narrate import AI
from services.advisor import NOTICE
from services.brief import dish_brief, menu_brief, why_menu
from services.profile import ProfileError
from ui import ask, blocks, data, state
from wording import NUTRIENT, esc, num, percent, plain, sentence, short

PAGE = 24          # số món hiện mỗi lần ở danh sách món


FIX = {"R12": (2, "Chọn mục tiêu khác"), "R21": (2, "Chọn mục tiêu khác"), "R05": (1, "Bổ sung dị ứng và món cần tránh")}


def edit(step: int = 0) -> None:
    st.session_state.step, st.session_state.nudge = step, []


def stop_avoiding(food: str) -> None:
    answers = st.session_state.answers
    answers["avoid"] = [f for f in answers["avoid"] if f != food]
    answers["avoid_mode"] = "some" if answers["avoid"] else "none"


def about(answers: dict, options: dict) -> str:
    """Một câu tóm tắt hồ sơ, để người xem biết kết quả này dành cho ai."""
    def name(key, value):
        return next((x["name"] for x in options[key] if x["id"] == value), "")

    parts = [f"{answers['age']} tuổi"]
    if answers["goal"] != "none":
        parts.append(name("goal", answers["goal"]).lower())
    parts.append(name("diet", answers["diet"]).lower())
    allergies = [name("allergies", a).lower() for a in answers["allergy"] if a.startswith("allergen_")]
    if answers["other_allergies"] and state.OTHER in answers["allergy"]:
        allergies.append(answers["other_allergies"])
    parts.append("chưa rõ dị ứng" if state.UNSURE in answers["allergy"] else
                 f"dị ứng {', '.join(allergies)}" if allergies else "không dị ứng")
    if answers["avoid"]:
        parts.append(f"tránh {len(answers['avoid'])} thực phẩm")
    return ", ".join(parts) + "."


# ----- lời giải thích của AI ---------------------------------------------------------------
def explain(brief, key: str, show) -> Callable[[], None]:
    """Hiện lời giải thích có sẵn bằng ``show(story)``, trả về hàm gọi AI để chạy sau khi trang đã vẽ xong.

    AI chỉ được gọi sau khi người dùng đồng ý một lần; từ đó các thực đơn và món sau tự có lời AI.
    Trong lúc chờ, và khi AI hỏng, phần liệt kê của hệ thống vẫn nằm nguyên.
    """
    place, controls = st.empty(), st.container(key=f"ask_ai_{key}")
    on, known = st.session_state.get("ai", False), data.told(brief)

    def draw(narration):
        good = on and narration and narration.source == AI
        place.html(show(blocks.told(narration, brief, st.session_state.logic) if good else ""))

    def call():
        if not on:
            controls.button("Nhờ AI giải thích", key=f"ai_{key}", icon=":material/chat:", on_click=switch_ai, args=(True,))
            controls.html("<small>Dị ứng, kiểu ăn, mục tiêu, sở thích và tên món sẽ được gửi tới OpenAI. Tên và số đo của bạn thì không.</small>")
            return
        if known is None:
            with controls, st.spinner("AI đang viết lời giải thích"):
                draw(narration := data.tell(brief))
        else:
            narration = known
        if narration.source == AI:
            controls.button("Tắt AI", key=f"off_{key}", type="tertiary", on_click=switch_ai, args=(False,))
        else:
            controls.html(f"<small>Chưa dùng được AI: {esc(narration.reason)}. Trên đây là lời giải thích của hệ thống.</small>")
            controls.button("Thử lại với AI", key=f"retry_{key}", type="tertiary", on_click=data.forget, args=(brief,))

    draw(known)
    return call


def switch_ai(on: bool) -> None:
    st.session_state.ai = on


# ----- chi tiết một món --------------------------------------------------------------------
def open_dish(consultation, dish: str) -> None:
    st.dialog(consultation.kb.name(dish), width="large")(dish_detail)(consultation, dish)


def dish_detail(consultation, dish: str) -> None:
    detail, kb = consultation.explain(dish), consultation.kb
    condition = consultation.condition(dish)
    kind = "wait" if condition else "no" if detail["reasons"] else "ok"
    blamed = set(condition["foods"]) if condition else {step["path"][0]["id"] for step in detail["trace"] if len(step["path"]) > 1}
    left, right = st.columns([2, 3], gap="medium")
    left.html(f'<div class="hero-plate {kind}">{blocks.dish_plate(kb, dish)}</div>')
    brief = dish_brief(consultation, dish)
    with right:
        call_ai = explain(brief, "dish", lambda story: blocks.verdict(brief.facts, kind, story))
        st.html(blocks.ingredients(kb, dish, blamed))
    st.html(blocks.nutrients(detail["nutrients"]) + blocks.recipe(kb, dish))
    if st.session_state.logic:
        st.html(blocks.trace(detail))
    call_ai()


# ----- thực đơn ------------------------------------------------------------------------------
def day_strip(plan: dict, consultation) -> None:
    """Ba khối màu, bề ngang theo phần năng lượng của từng bữa."""
    energies = [max(m["energy"], 1) for m in plan["meals"]]
    floor = sum(energies) * .24                       # bữa rất nhỏ vẫn đủ chỗ cho tên món
    with st.container(key="day"):
        for column, meal in zip(st.columns([max(e, floor) for e in energies], gap=None), plan["meals"]):
            with column, st.container(key=f"meal_{blocks.SLOTS[meal['slot']]}", height="stretch"):
                st.html(blocks.meal_head(meal, consultation.kb))
                for dish in meal["dishes"]:
                    if st.button(dish["name"], key=f"{plan['id']}_{meal['slot']}_{dish['id']}", type="tertiary"):
                        open_dish(consultation, dish["id"])
                    st.html(blocks.dish_line(dish))


def basis_strip(basis: dict) -> None:
    """Nói rõ kết quả tính theo số đo của người dùng hay theo người mẫu."""
    own = basis["kind"] == "own"
    with st.container(key=f"basis_{'own' if own else 'model'}", horizontal=True, vertical_alignment="center"):
        st.html(f"<p>{esc(plain(basis['text']))}</p>")
        if basis["kind"] == "reference":
            names = {"weight_kg": "cân nặng", "height_cm": "chiều cao"}
            st.button(f"Nhập {' và '.join(names[k] for k in basis['missing'])} để tính riêng", on_click=edit, type="tertiary")


def usable_counts(consultation) -> tuple[int, int]:
    dishes = consultation.kb.items("dish")
    return sum(consultation.result.status(d["id"]) == ELIGIBLE for d in dishes), len(dishes)


def ranking_rules(consultation, plans: list[dict]) -> list[tuple[str, str]]:
    """Luật xếp hạng thực đơn theo đúng thứ tự áp dụng, kèm tên trong CSTT."""
    criteria = consultation.engine.rank(consultation.result, [p["id"] for p in plans])["criteria"]
    return [(rule, rule_name(consultation.kb, rule)) for rule in criteria]


def warn(consultation) -> None:
    for warning in consultation.summary()["warnings"]:
        st.html(f'<p class="warnline">{esc(warning)}</p>')


def menu_view(profile: dict, consultation, goal_name: str) -> None:
    with st.spinner("Đang ghép thực đơn"):
        result, planned = data.plan(profile)
    if result["questions"]:
        ask.panel(result["questions"], data.advisor().options())
        return
    warn(consultation)
    basis = consultation.basis()
    basis_strip(basis)
    if result["diagnosis"]:
        st.html(blocks.diagnosis(result))
        if result["diagnosis"]["common_cause"] in FIX:
            step, label = FIX[result["diagnosis"]["common_cause"]]
            st.button(label, type="primary", on_click=edit, args=(step,))
        for tip in result["diagnosis"]["suggestions"]:
            with st.container(key=f"tip_{tip['food']}", horizontal=True, vertical_alignment="center"):
                st.html(f"<p>{esc(tip['text'])}</p>")
                st.button("Bỏ khỏi danh sách tránh", key=f"allow_{tip['food']}", on_click=stop_avoiding, args=(tip["food"],))
    plans = result["plans"]
    if not plans:
        return
    labels = {p["id"]: f"**{p['name']}**" + (f" đạt {percent(p['energy_ratio'])}" if p["energy_ratio"] else "") for p in plans}
    picked = st.pills("Chọn thực đơn", list(labels), format_func=labels.get, default=plans[0]["id"], required=True,
                      key=f"plan_{abs(hash(str(profile)))}", label_visibility="collapsed")
    plan = next((p for p in plans if p["id"] == picked), plans[0])
    day_strip(plan, planned)
    st.html(blocks.energy_scale(plan, basis["kind"] == "own"))
    left, right = st.columns(2, gap="large")
    with left:
        brief = menu_brief(consultation, plan)
        call_ai = explain(brief, "menu", lambda story: blocks.fact_list("Thực đơn này cho bạn gì", brief.gives(), story))
    right.html(blocks.macro_bars(plan["macros"], plan["nutrients"]) + blocks.fact_list("Vì sao hệ thống chọn", why_menu(plan, goal_name)))
    if st.session_state.logic:
        st.html(blocks.logic_panel(result, plans, ranking_rules(planned, plans), usable_counts(consultation),
                                   consultation.result.user_values))
    call_ai()


# ----- danh sách món --------------------------------------------------------------------------
def dishes_view(consultation, nutrient: str | None) -> None:
    ranking = consultation.recommend("dish", top=None)
    waiting = {x["id"]: c for x in ranking["excluded"] if (c := consultation.condition(x["id"]))}
    groups = {"good": ranking["items"], "wait": [x for x in ranking["excluded"] if x["id"] in waiting],
              "bad": [x for x in ranking["excluded"] if x["id"] not in waiting]}
    names = {"good": "Dùng được", "wait": "Chờ khai dị ứng", "bad": "Bị loại"}
    tabs = {k: f"{names[k]} ({len(v)})" for k, v in groups.items() if v or k != "wait"}
    with st.container(key="filters", horizontal=True, vertical_alignment="bottom"):
        picked = st.pills("Nhóm món", list(tabs), format_func=tabs.get, default=next((k for k in tabs if groups[k]), "bad"), required=True, key="dish_group")
        word = st.text_input("Tìm món", placeholder="Tên món", key="dish_search", width=260)
    items = [x for x in groups[picked] if word.strip().lower() in x["name"].lower()]
    if not items:
        st.html('<p class="empty">Không có món nào ở mục này.</p>')
        return
    shown = st.session_state.get("dish_limit", PAGE)
    for start in range(0, min(len(items), shown), 4):
        for column, item in zip(st.columns(4), items[start:start + 4]):
            with column, st.container(key=f"tile_{picked}_{item['id']}"):
                st.html(blocks.dish_plate(consultation.kb, item["id"], .7))
                if st.button(item["name"], key=f"open_{item['id']}", type="tertiary"):
                    open_dish(consultation, item["id"])
                st.html(f'<p class="line">{esc(inside(waiting[item["id"]]) if picked == "wait" else figure(item, nutrient))}</p>')
    if len(items) > shown:
        st.button(f"Xem thêm {min(PAGE, len(items) - shown)} món", on_click=lambda: st.session_state.update(dish_limit=shown + PAGE))


def inside(condition: dict) -> str:
    """Món chờ khai dị ứng: nói luôn món có những chất nào."""
    contains = ", ".join(condition["contains"]).lower()
    unclear = f"chưa rõ {', '.join(map(short, condition['unclear'])).lower()}" if condition["unclear"] else ""
    return sentence("; ".join(filter(None, (contains and f"có {contains}", unclear))) or "không ghi nhận dị nguyên thường gặp")


def figure(item: dict, nutrient: str | None) -> str:
    if "status" in item:
        return sentence("; ".join(dict.fromkeys(plain(r["summary"]) for r in item["reasons"])))
    cells = item["nutrients"]
    text = f"{num(cells['energy']['value'])} kcal"
    return text + (f", {num(cells[nutrient]['value'])} {cells[nutrient]['unit']} {NUTRIENT[nutrient].lower()}" if nutrient not in (None, "energy") else "")


# ----- khung chung ------------------------------------------------------------------------------
def render() -> None:
    answers, options = st.session_state.answers, data.advisor().options()
    with st.container(key="topbar", horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"):
        st.html(blocks.logo())
        with st.container(key="tools", horizontal=True, horizontal_alignment="right", vertical_alignment="center"):
            st.toggle("Xem suy luận", key="logic")
            st.button("Sửa hồ sơ", icon=":material/edit:", on_click=edit)
    profile = state.to_profile(answers)
    try:
        consultation = data.consult(profile)
    except ProfileError as exc:
        st.error("Hồ sơ chưa hợp lệ: " + "; ".join(f"{e['field']} {e['message']}" for e in exc.errors))
        return
    who = consultation.profile.entity["name"]
    views = {"menu": "Thực đơn", "dishes": "Tất cả món"}
    with st.container(key="headline", horizontal=True, horizontal_alignment="distribute", vertical_alignment="bottom"):
        st.html(f'<div class="title"><h1>Hôm nay {esc(who) if answers["name"].strip() else "bạn"} ăn gì?</h1>'
                f"<p>Theo hồ sơ: {esc(about(answers, options))}</p></div>")
        view = st.segmented_control("Xem", list(views), format_func=views.get, default="menu", required=True, key="view",
                                    label_visibility="collapsed", width="content")
    if view == "dishes":
        warn(consultation)
        dishes_view(consultation, data.goal_spec(consultation)[0])
    else:
        menu_view(profile, consultation, next(x["name"].lower() for x in options["goal"] if x["id"] == answers["goal"]))
    st.html(f'<p class="foot">{esc(NOTICE)}</p>')
