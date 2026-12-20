"""Hỏi lại ngay trên trang kết quả: mỗi lần một câu, chọn bằng suy diễn lùi, trả lời xong thì suy diễn lại."""
from __future__ import annotations

import streamlit as st

from services.profile import LABELS, PLAUSIBLE
from ui import blocks, state
from wording import plain_letters

WHY = {
    "height_cm": "Mục tiêu cân nặng của bạn cần chỉ số BMI, tính từ cân nặng và chiều cao.",
    "weight_kg": "Mục tiêu cân nặng của bạn cần chỉ số BMI, tính từ cân nặng và chiều cao.",
    "sex": "Mục tiêu cân nặng của bạn cần mức năng lượng mỗi ngày, mà công thức tính khác nhau giữa nam và nữ.",
    "allergies": "Chưa biết điều này thì hệ thống chưa thể nói món nào an toàn cho bạn.",
    "avoid": "Chưa biết điều này thì hệ thống có thể gợi ý nhầm món bạn không ăn được.",
}


def panel(questions: list[dict], options: dict) -> None:
    """``questions`` lấy từ ``Consultation.questions``; chỉ hiện câu đầu, các câu sau có thể không còn cần nữa."""
    question, field = questions[0], questions[0]["field"]
    with st.container(key="ask_back"):
        st.html(blocks.question(question, WHY[field], len(questions) - 1, st.session_state.logic))
        (_number if field in PLAUSIBLE else {"sex": _sex, "allergies": _allergies, "avoid": _avoid}[field])(field, options)
        st.button("Trả lời", type="primary", key="reply", on_click=reply, args=(field,), disabled=not answered(field))
        if field == "allergies":
            st.caption("Vẫn chưa chắc? Mục Tất cả món ghi sẵn mỗi món có những chất nào. Bạn cũng nên hỏi bác sĩ.")


def _number(field: str, _options: dict) -> None:
    low, high, unit = PLAUSIBLE[field]
    st.number_input(unit, float(low), float(high), value=None, step=1.0, format="%g", key=f"q_{field}", width=200,
                    label_visibility="collapsed", placeholder=unit)


def _sex(field: str, _options: dict) -> None:
    st.pills("Giới tính", ["female", "male"], format_func=LABELS["sex"].get, key=f"q_{field}", label_visibility="collapsed")


def _allergies(field: str, options: dict) -> None:
    names = {state.NONE: "Không dị ứng", **{x["id"]: x["name"] for x in options["allergies"]}, state.OTHER: "Chất khác"}
    st.pills("Dị ứng", list(names), selection_mode="multi", key=f"q_{field}", format_func=names.get, label_visibility="collapsed",
             on_change=_one_side_only)
    if state.OTHER in st.session_state.get("q_allergies", []):
        st.text_input("Bạn dị ứng chất nào khác?", key="q_other", max_chars=80, placeholder="Ví dụ: kiwi")


def _one_side_only() -> None:
    """'Không dị ứng' không đi cùng chất nào khác; lựa chọn bấm sau cùng được giữ."""
    st.session_state.q_allergies = st.session_state.q_before = state.exclusive(
        st.session_state.get("q_before", []), list(st.session_state.q_allergies))


def _avoid(field: str, options: dict) -> None:
    names = {x["id"]: x["name"] for x in sorted(options["foods"], key=lambda x: plain_letters(x["name"]))}
    st.multiselect("Cần tránh", list(names), format_func=names.get, key=f"q_{field}", label_visibility="collapsed",
                   placeholder="Gõ để tìm, hoặc để trống nếu không có")


def answered(field: str) -> bool:
    """Đã đủ để gửi chưa. Riêng món cần tránh, để trống nghĩa là không có."""
    value = st.session_state.get(f"q_{field}")
    if field == "allergies" and state.OTHER in (value or []):
        return bool(st.session_state.get("q_other", "").strip())
    return field == "avoid" or bool(value)


def reply(field: str) -> None:
    answers, value = st.session_state.answers, st.session_state.get(f"q_{field}")
    if field == "allergies":
        answers["allergy"], answers["other_allergies"] = list(value), st.session_state.get("q_other", "")
    elif field == "avoid":
        answers["avoid"], answers["avoid_mode"] = list(value or []), "some" if value else "none"
    else:
        answers[field] = value
    for key in [k for k in st.session_state if k.startswith("q_")]:
        del st.session_state[key]
