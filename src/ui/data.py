"""Cầu nối từ giao diện tới lớp dịch vụ, có nhớ đệm để mỗi lần bấm không phải suy diễn lại."""
from __future__ import annotations

import json

import streamlit as st

from services.advisor import Advisor, Consultation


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


def goal_nutrient(consultation: Consultation) -> str | None:
    """Chất mà mục tiêu của người dùng muốn tăng, theo R07; None nếu không có."""
    goal = consultation.profile.entity["nutrition_goal"]
    for _, goals in consultation.engine.goal_specs():
        spec = goals.get(goal, {})
        if spec.get("direction") == "desc":
            return spec["nutrient"].removeprefix("nutrient_")
    return None
