"""Cầu nối từ giao diện tới lớp dịch vụ, có nhớ đệm để mỗi lần bấm không phải suy diễn lại."""
from __future__ import annotations

import json

import streamlit as st

from llm.narrate import AI, Narration, narrate
from services.advisor import Advisor, Consultation
from services.brief import Brief


@st.cache_resource(show_spinner=False)
def advisor() -> Advisor:
    return Advisor()


@st.cache_resource(show_spinner=False, max_entries=128)
def _consult(profile: str) -> Consultation:
    return advisor().consult(json.loads(profile))


def consult(profile: dict) -> Consultation:
    return _consult(json.dumps(profile, sort_keys=True))


@st.cache_resource(show_spinner=False, max_entries=32)
def _plan(profile: str) -> tuple[dict, Consultation]:
    consultation = _consult(profile)
    return consultation.plan(), consultation.planned


def plan(profile: dict) -> tuple[dict, Consultation]:
    """Kết quả lập thực đơn và phiên đã chứa các thực đơn đó, để giải thích sâu."""
    return _plan(json.dumps(profile, sort_keys=True))


def goal_spec(consultation: Consultation) -> tuple[str | None, str | None]:
    """(chất, desc hoặc asc) mà mục tiêu của người dùng nhắm tới, theo R07 và R13; (None, None) nếu không có."""
    goal = consultation.profile.entity["nutrition_goal"]
    for _, goals in consultation.engine.goal_specs():
        if goal in goals:
            return goals[goal]["nutrient"].removeprefix("nutrient_"), goals[goal]["direction"]
    return None, None


class _Unwritten(Exception):
    """AI chưa viết được; ném ra để Streamlit không nhớ đệm kết quả hỏng."""


@st.cache_resource(show_spinner=False, max_entries=256)
def _written(key: str, _brief: Brief) -> Narration:
    narration = narrate(_brief)
    if narration.source != AI:
        raise _Unwritten(narration)
    return narration


def _key(brief: Brief) -> str:
    return repr((brief.subject, brief.facts))


def told(brief: Brief) -> Narration | None:
    """Lời giải thích đã có trong phiên này, kể cả lần hỏng; None nếu chưa gọi AI."""
    return st.session_state.get("told", {}).get(_key(brief))


def tell(brief: Brief) -> Narration:
    """Gọi AI một lần cho mỗi bộ dữ kiện. Lần hỏng cũng được nhớ để mỗi cú bấm không phải chờ mạng lại."""
    known = st.session_state.setdefault("told", {})
    if _key(brief) not in known:
        try:
            known[_key(brief)] = _written(_key(brief), brief)
        except _Unwritten as exc:
            known[_key(brief)] = exc.args[0]
    return known[_key(brief)]


def forget(brief: Brief) -> None:
    st.session_state.told.pop(_key(brief), None)
