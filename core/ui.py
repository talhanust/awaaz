"""Shared UI helpers: styling, badges, status timeline, area lookup, rounding."""
from __future__ import annotations

import hashlib
import math
import time
import uuid
from datetime import datetime

import streamlit as st

from core.config import AREAS, RATE_LIMIT_PER_HOUR
from core.routing import STATUS_COLOR, STATUS_LABELS, STATUSES

CSS = """
<style>
.stButton > button, .stDownloadButton > button, .stFormSubmitButton > button { min-height: 44px; font-weight: 600; }
.awz-badge { display:inline-block; padding:2px 10px; border-radius:999px; color:#fff; font-size:0.85rem; font-weight:600; }
.awz-urgent { background:#dc2626; color:#fff; padding:14px 18px; border-radius:10px; font-size:1.05rem; margin-bottom:12px; }
.awz-urgent a { color:#fff; text-decoration:underline; font-weight:700; }
.awz-card { border:1px solid rgba(128,128,128,0.35); border-radius:12px; padding:16px 18px; margin:6px 0 14px; }
.awz-big { font-size:1.6rem; font-weight:700; letter-spacing:0.5px; }
.awz-step { display:flex; align-items:flex-start; gap:12px; margin:0 0 4px; }
.awz-dot { width:16px; height:16px; border-radius:50%; margin-top:4px; flex:0 0 16px; }
.awz-line { border-left:2px solid rgba(128,128,128,0.35); height:18px; margin:0 0 4px 7px; }
.awz-muted { opacity:0.7; font-size:0.9rem; }
</style>
"""


def inject_css() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def badge(status: str) -> str:
    color = STATUS_COLOR.get(status, "#6b7280")
    return f'<span class="awz-badge" style="background:{color}">{STATUS_LABELS.get(status, status)}</span>'


def fmt_time(ts) -> str:
    if not ts:
        return ""
    if isinstance(ts, datetime):
        return ts.strftime("%d %b %Y, %I:%M %p")
    return str(ts)


def timeline(current: str, events: list[dict]) -> None:
    """Filed -> Acknowledged -> In progress -> Resolved, each with its timestamp or 'pending' (FR-5.2)."""
    reached = {}
    for e in events:
        reached.setdefault(e["to_status"], e["changed_at"])
    current_idx = STATUSES.index(current) if current in STATUSES else 0
    html = []
    for i, s in enumerate(STATUSES):
        done = i <= current_idx
        color = STATUS_COLOR[s] if done else "rgba(128,128,128,0.35)"
        when = fmt_time(reached.get(s)) if done else "pending"
        weight = "700" if i == current_idx else "500"
        html.append(
            f'<div class="awz-step"><div class="awz-dot" style="background:{color}"></div>'
            f'<div><div style="font-weight:{weight}">{STATUS_LABELS[s]}</div>'
            f'<div class="awz-muted">{when or "done"}</div></div></div>'
        )
        if i < len(STATUSES) - 1:
            html.append('<div class="awz-line"></div>')
    st.markdown("".join(html), unsafe_allow_html=True)


def distance_m(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat1, lng1, lat2, lng2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lng2 - lng1) / 2) ** 2
    return 6371000 * 2 * math.asin(math.sqrt(h))


def nearest_area(lat: float, lng: float) -> str:
    return min(AREAS, key=lambda name: distance_m((lat, lng), AREAS[name]))


def rounded(lat: float, lng: float) -> tuple[float, float]:
    """About 100 m precision for public views (FR-5.3)."""
    return round(float(lat), 3), round(float(lng), 3)


def session_hash() -> str:
    if "_sid" not in st.session_state:
        st.session_state["_sid"] = uuid.uuid4().hex
    return hashlib.sha256(st.session_state["_sid"].encode()).hexdigest()[:32]


def rate_limited() -> bool:
    now = time.time()
    stamps = [t for t in st.session_state.get("_report_times", []) if now - t < 3600]
    st.session_state["_report_times"] = stamps
    return len(stamps) >= RATE_LIMIT_PER_HOUR


def note_report() -> None:
    st.session_state.setdefault("_report_times", []).append(time.time())


def setup_notice() -> bool:
    """Show a friendly message if the database isn't configured. Returns True when ready."""
    from core.db import db_configured

    if db_configured():
        return True
    st.error("The database is not connected yet. Add DATABASE_URL to the app's secrets (see README).")
    return False
