"""Giao diện web của hệ thống tư vấn dinh dưỡng.

  pip install -r requirements-ui.txt
  streamlit run streamlit_app.py
"""
import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from ui import results, state, wizard  # noqa: E402

st.set_page_config("Cơm ngày 3 bữa", page_icon=str(ROOT / "static" / "icon.svg"), layout="wide")
st.html(ROOT / "src" / "ui" / "theme.css")

if "answers" not in st.session_state:
    st.session_state.update(answers=dict(state.EMPTY), step=0, nudge=[], logic=False)
st.session_state.logic = st.session_state.logic      # giữ công tắc khi người dùng quay lại sửa hồ sơ

if st.session_state.step < len(state.STEPS):
    wizard.render()
else:
    results.render()
