"""Ba bước hỏi. Bên trái là câu hỏi, bên phải là kết quả suy diễn thay đổi theo từng câu trả lời."""
from __future__ import annotations

import json
from pathlib import Path

import streamlit as st

from engine import ELIGIBLE
from services.profile import NEEDS_BMI, PLAUSIBLE
from ui import blocks, data, state
from ui.fmt import NUTRIENT, num, plain_letters

SAMPLES = Path(__file__).resolve().parents[2] / "examples" / "profiles"
SAMPLE_NOTE = {"gym": "vận động nhiều, tăng cơ", "milk_allergy": "dị ứng sữa", "vegan_active": "thuần chay, ít món",
               "weight_loss": "giảm cân", "undeclared_allergy": "chưa khai dị ứng"}
ACTIVITY = {"low": ("Nhẹ", "Ngồi gần như cả ngày", "văn phòng, giáo viên, bán hàng"),
            "moderate": ("Vừa", "Đi lại nhiều hoặc tập đều trong tuần", "sinh viên, phục vụ, thợ xây"),
            "high": ("Nặng", "Dùng sức nhiều gần như mỗi ngày", "lao động chân tay nặng nhọc, vận động viên")}
DIET = {"diet_ordinary": ("Bình thường", "không kiêng nhóm nào"),
        "diet_vegetarian": ("Ăn chay", "có trứng và sữa"), "diet_vegan": ("Thuần chay", "chỉ món từ thực vật")}
GOAL = {"none": ("Ăn cân bằng", "không cần tăng hay giảm gì"), "lose_weight": ("Giảm cân", "ăn ít hơn nhu cầu 500 kcal"),
        "gain_weight": ("Tăng cân", "ăn nhiều hơn nhu cầu 400 kcal"), "build_muscle": ("Tăng cơ", "đạm vừa đủ theo cân nặng"),
        "prefer_low_fat": ("Ăn ít béo", "béo chiếm 15–20% năng lượng"), "prefer_fiber": ("Tăng chất xơ", "nhiều rau, đậu, trái cây"),
        "prefer_calcium": ("Tăng canxi", "cho xương và răng")}


def field(name: str) -> str:
    """Khóa của ô nhập; nạp lại câu trả lời cũ nếu ô vừa xuất hiện."""
    key = f"w_{name}"
    if key not in st.session_state:
        st.session_state[key] = st.session_state.answers[name]
    return key


def save(name: str) -> None:
    st.session_state.answers[name] = st.session_state[f"w_{name}"]
    st.session_state.nudge = []


def save_allergy() -> None:
    answers = st.session_state.answers
    answers["allergy"] = state.exclusive(answers["allergy"], list(st.session_state.w_allergy))
    st.session_state.w_allergy = answers["allergy"]
    st.session_state.nudge = []


def go(step: int) -> None:
    st.session_state.step, st.session_state.nudge = step, []


def advance() -> None:
    s = st.session_state
    s.nudge = state.missing(s.answers, s.step)
    if not s.nudge:
        s.step += 1


def load_sample(path: str) -> None:
    st.session_state.answers = state.from_profile(json.loads(Path(path).read_text(encoding="utf-8")))
    for key in [k for k in st.session_state if k.startswith("w_")]:
        del st.session_state[key]
    go(len(state.STEPS))


def choices(label: str, name: str, options: dict, **kwargs):
    """Nhóm nút chọn một. Mỗi nút là một tên, hoặc bộ (tên, giải thích, ví dụ)."""
    def text(key):
        if isinstance(options[key], str):
            return options[key]
        title, hint, *example = options[key]
        # dấu cách không ngắt giữ tên nghề ngắn nằm trọn một dòng
        jobs = [job.replace(" ", "\u00a0") if len(job) <= 12 else job for x in example for job in x.split(", ")]
        return f"**{title}** {hint}" + (f" *{', '.join(jobs)}*" if jobs else "")

    st.pills(label, list(options), key=field(name), on_change=save, args=(name,), format_func=text, **kwargs)


# ----- từng bước ------------------------------------------------------------------------
def about_you(options: dict) -> None:
    st.header("Bạn là ai?", anchor=False)
    st.text_input("Tên của bạn", key=field("name"), on_change=save, args=("name",), placeholder="Không bắt buộc", max_chars=40)
    left, right = st.columns([1, 2])
    with left:
        st.number_input("Tuổi", options["age_min"], PLAUSIBLE["age"][1], value=None, key=field("age"), on_change=save, args=("age",),
                        placeholder=f"Từ {options['age_min']}")
    with right:
        choices("Giới tính", "sex", {x["id"]: x["name"] for x in options["sex"]})
    choices("Mức vận động", "activity", ACTIVITY)
    body_size(required=False)


def body_size(required: bool) -> None:
    hint = "Cần để tính BMI" if required else "Nhập để tính riêng cho bạn"
    for column, name, label, step in zip(st.columns(2), ("weight_kg", "height_cm"), ("Cân nặng", "Chiều cao"), (0.5, 1.0)):
        low, high, unit = PLAUSIBLE[name]
        column.number_input(f"{label} ({unit})", float(low), float(high), value=None, step=step, format="%g", key=field(name),
                            on_change=save, args=(name,), placeholder=hint)


def restrictions(options: dict) -> None:
    st.header("Có gì bạn không ăn được?", anchor=False)
    choices("Kiểu ăn", "diet", DIET)
    names = {state.NONE: "Không dị ứng", **{x["id"]: x["name"] for x in options["allergies"]},
             state.OTHER: "Chất khác", state.UNSURE: "Mình chưa chắc"}
    st.pills("Dị ứng", list(names), selection_mode="multi", key=field("allergy"), on_change=save_allergy, format_func=names.get)
    answers = st.session_state.answers
    if state.OTHER in answers["allergy"]:
        st.text_input("Bạn dị ứng chất nào khác?", key=field("other_allergies"), on_change=save, args=("other_allergies",),
                      placeholder="Ví dụ: kiwi", max_chars=80)
    if state.UNSURE in answers["allergy"] or state.OTHER in answers["allergy"]:
        st.caption("Khi chưa rõ dị ứng, hệ thống sẽ không khẳng định món nào an toàn. Nên hỏi bác sĩ trước.")
    choices("Món cần tránh vì lý do khác", "avoid_mode", {"none": "Không có", "some": "Có, để mình chọn"})
    if answers["avoid_mode"] == "some":
        foods("Thực phẩm cần tránh", "avoid", options)


def foods(label: str, name: str, options: dict) -> None:
    names = {x["id"]: x["name"] for x in sorted(options["foods"], key=lambda x: plain_letters(x["name"]))}
    st.multiselect(label, list(names), key=field(name), on_change=save, args=(name,), format_func=names.get,
                   placeholder="Gõ để tìm thực phẩm")


def goals(options: dict) -> None:
    answers = st.session_state.answers
    st.header("Bạn muốn ăn để làm gì?", anchor=False)
    names = {x["id"]: x["name"] for x in options["goal"] if x["id"] not in state.REPLACED}
    choices("Mục tiêu", "goal", {k: GOAL.get(k, names[k]) for k in sorted(names, key=lambda k: [*GOAL, k].index(k))}, required=True)
    if answers["goal"] in NEEDS_BMI or answers["goal"] == "build_muscle":
        body_size(required=answers["goal"] in NEEDS_BMI)
    foods("Thích ăn", "likes", options)
    foods("Không thích lắm", "dislikes", options)
    both = set(answers["likes"]) & set(answers["dislikes"])
    if both:
        st.warning("Có thực phẩm nằm ở cả hai ô thích và không thích. Bỏ bớt một bên để tiếp tục.")
    if answers["goal"] != "none":
        st.toggle("Ưu tiên tuyệt đối mục tiêu, kể cả khi trúng món không thích", key=field("strict"), on_change=save, args=("strict",))


# ----- bảng bên phải ----------------------------------------------------------------------
def energy_side(answers: dict) -> str:
    if answers["age"] is None or answers["sex"] in (None, "unspecified"):
        return blocks.energy_panel([], None, undisclosed=answers["sex"] == "unspecified")
    levels, basis = [], None
    for level, (name, *_) in ACTIVITY.items():
        summary = data.consult(state.draft_profile({**answers, "activity": level, "goal": "none"})).summary()
        levels.append({"id": level, "name": name, "value": summary["energy"]["energy_target"]["value"]})
        basis = summary["basis"]
    return blocks.energy_panel(levels, answers["activity"], basis=basis["text"], own=basis["kind"] == "own")


def table_side(answers: dict) -> str:
    consultation = data.consult(state.draft_profile({**answers, "goal": "none", "dislikes": [], "likes": []}))
    dishes, causes = [], {}
    for dish in consultation.kb.items("dish"):
        ok = consultation.result.status(dish["id"]) == ELIGIBLE
        dishes.append({"name": dish["name"], "ok": ok, "svg": blocks.dish_plate(consultation.kb, dish["id"], .5, title=False)})
        for reason in consultation.reasons(dish["id"]):
            causes[reason["summary"]] = causes.get(reason["summary"], 0) + 1
    return blocks.table_panel(dishes, dict(sorted(causes.items(), key=lambda x: -x[1])[:4]))


def goal_side(answers: dict) -> str:
    likes = [f for f in answers["likes"] if f not in answers["dislikes"]]
    ready = {**answers, "likes": likes, "goal": "none" if state.missing(answers, 2) else answers["goal"]}
    consultation = data.consult(state.draft_profile(ready))
    wanted, direction = data.goal_spec(consultation)
    nutrient = wanted or "energy"
    ranking = consultation.recommend("dish", top=3)
    items = [{"name": x["name"], "svg": blocks.dish_plate(consultation.kb, x["id"], .7, title=False),
              "figure": f"{num(x['nutrients'][nutrient]['value'])} {x['nutrients'][nutrient]['unit']} "
                        f"{NUTRIENT[nutrient].lower()} mỗi phần" + (", có món bạn thích" if x["likes"] else "")}
             for x in ranking["items"]]
    title = f"{'Nhiều' if direction == 'desc' else 'Ít'} {NUTRIENT[nutrient].lower()} nhất" if wanted else "Vài món hợp với bạn"
    return blocks.goal_panel(title, items, ranking["message"])


# ----- khung chung --------------------------------------------------------------------------
def stepper(current: int) -> None:
    with st.container(key="steps", horizontal=True, gap="small"):
        for i, name in enumerate(state.STEPS):
            reachable = all(not state.missing(st.session_state.answers, j) for j in range(i))
            st.button(f"**{i + 1}** {name}", key=f"step_{i}{'_now' if i == current else ''}", on_click=go, args=(i,), disabled=not reachable)


def samples() -> None:
    with st.popover("Dùng hồ sơ mẫu", icon=":material/person_search:"):
        for stem, note in SAMPLE_NOTE.items():
            path = SAMPLES / f"{stem}.json"
            if path.exists():
                name = json.loads(path.read_text(encoding="utf-8"))["name"]
                st.button(f"**{name}** {note}", key=f"sample_{stem}", on_click=load_sample, args=(str(path),), width="stretch", type="tertiary")


def render() -> None:
    step, answers, options = st.session_state.step, st.session_state.answers, data.advisor().options()
    with st.container(key="topbar", horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"):
        st.html(blocks.logo())
        samples()
    stepper(step)
    ask, show = st.columns([6, 5], gap="large")
    with ask, st.container(key="ask"):
        (about_you, restrictions, goals)[step](options)
        conflict = step == 2 and set(answers["likes"]) & set(answers["dislikes"])
        with st.container(key="actions", horizontal=True, vertical_alignment="center"):
            if step:
                st.button("Quay lại", on_click=go, args=(step - 1,))
            st.button("Lập thực đơn" if step == 2 else "Tiếp tục", type="primary", on_click=advance, disabled=bool(conflict))
            if st.session_state.nudge:
                st.html(f'<p class="nudge">Còn thiếu: {", ".join(st.session_state.nudge)}</p>')
    with show:
        st.html((energy_side, table_side, goal_side)[step](answers))
