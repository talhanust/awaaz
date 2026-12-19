"""Awaaz – civic complaints, tracked until fixed. Entry point for Streamlit Community Cloud."""
import streamlit as st

st.set_page_config(page_title="Awaaz", page_icon="📣", layout="wide")

pages = [
    st.Page("pages/report.py", title="Report a problem", icon="📝", default=True),
    st.Page("pages/track.py", title="Track my complaint", icon="🔎"),
    st.Page("pages/dashboard.py", title="Authority dashboard", icon="🏛️"),
    st.Page("pages/about.py", title="About", icon="ℹ️"),
]

with st.sidebar:
    st.markdown("## 📣 Awaaz")
    st.caption("Your complaint doesn't end when you file it. It ends when it's fixed.")

st.navigation(pages).run()
