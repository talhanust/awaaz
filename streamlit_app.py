"""Awaaz – civic complaints, tracked until fixed. Entry point for Streamlit Community Cloud."""
import streamlit as st

st.set_page_config(page_title="Awaaz", page_icon="assets/logo.svg", layout="wide", initial_sidebar_state="auto")

from core.ui import inject_css, mobile_nav, sidebar  # noqa: E402

pages = [
    st.Page("app_pages/report.py", title="Report a problem", icon=":material/campaign:", url_path="report", default=True),
    st.Page("app_pages/track.py", title="Track an issue", icon=":material/package_2:", url_path="track"),
    st.Page("app_pages/dashboard.py", title="Authority dashboard", icon=":material/account_balance:", url_path="dashboard"),
    st.Page("app_pages/about.py", title="About and status", icon=":material/info:", url_path="about"),
]

nav = st.navigation(pages, position="hidden")
inject_css()
current = nav.url_path or "report"
sidebar(current)
mobile_nav(current)
nav.run()
