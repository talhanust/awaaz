"""Shared UI: theme CSS, sidebar with logo, badges, stamp, timeline, QR code, helpers."""
from __future__ import annotations

import base64
import hashlib
import io
import math
import time
import uuid
from datetime import datetime
from pathlib import Path

import streamlit as st

from core.config import AREAS, RATE_LIMIT_PER_HOUR, secret
from core.routing import STATUS_COLOR, STATUS_LABELS, STATUSES

ROOT = Path(__file__).resolve().parent.parent




@st.cache_data(show_spinner=False)
def _stylesheet() -> str:
    return (ROOT / "assets" / "style.css").read_text(encoding="utf-8")


def inject_css() -> None:
    st.markdown(f"<style>{_stylesheet()}</style>", unsafe_allow_html=True)


@st.cache_data(show_spinner=False)
def _logo_data_uri() -> str:
    svg = (ROOT / "assets" / "logo.svg").read_bytes()
    return "data:image/svg+xml;base64," + base64.b64encode(svg).decode()


NAV = [
    ("For residents", [("report", "app_pages/report.py", "Report a problem", ":material/campaign:"),
                       ("track", "app_pages/track.py", "Track an issue", ":material/package_2:")]),
    ("For departments", [("dashboard", "app_pages/dashboard.py", "Authority dashboard", ":material/account_balance:")]),
    ("System", [("about", "app_pages/about.py", "About and status", ":material/info:")]),
]


def sidebar(current: str = "report") -> None:
    with st.sidebar:
        st.markdown(f'<div class="awz-brand"><img src="{_logo_data_uri()}" alt="Awaaz"></div>', unsafe_allow_html=True)
        st.markdown('<div class="awz-tag">Report it once. Follow it until it\'s fixed.</div>', unsafe_allow_html=True)
        for section, items in NAV:
            st.markdown(f'<div class="awz-section">{section}</div>', unsafe_allow_html=True)
            for slug, path, label, icon in items:
                state = "active" if slug == current else "idle"
                with st.container(key=f"awznav_{state}_{slug}"):
                    st.page_link(path, label=label, icon=icon)
        st.markdown(
            '<div class="awz-foot"><span class="awz-live"></span>Live · Lahore'
            '<div class="awz-foot-sub">LDA · LESCO · WASA · LWMC</div></div>',
            unsafe_allow_html=True,
        )


MOBILE_TABS = [("report", "app_pages/report.py", "Report", ":material/campaign:"),
               ("track", "app_pages/track.py", "Track", ":material/package_2:"),
               ("dashboard", "app_pages/dashboard.py", "Dashboard", ":material/account_balance:"),
               ("about", "app_pages/about.py", "About", ":material/info:")]


def mobile_nav(current: str = "report") -> None:
    """Phone layout: a top app bar with the logo and a fixed bottom tab bar (hidden on desktop by CSS)."""
    with st.container(key="awz_mtop"):
        st.markdown(f'<div class="awz-mbrand"><img src="{_logo_data_uri()}" alt="Awaaz"></div>', unsafe_allow_html=True)
    with st.container(key="awz_mbar"):
        cols = st.columns(len(MOBILE_TABS), gap="small")
        for col, (slug, path, label, icon) in zip(cols, MOBILE_TABS):
            with col:
                with st.container(key=f"awzbar_{'active' if slug == current else 'idle'}_{slug}"):
                    st.page_link(path, label=label, icon=icon)


def page_header(title: str, lead: str) -> None:
    st.title(title)
    st.markdown(f'<div class="awz-lead">{lead}</div>', unsafe_allow_html=True)


def badge(status: str) -> str:
    color = STATUS_COLOR.get(status, "#6b7280")
    return f'<span class="awz-badge" style="background:{color}">{STATUS_LABELS.get(status, status)}</span>'


def stamp(text: str = "FILED", added: bool = False) -> None:
    st.markdown(f'<div class="awz-stamp{" added" if added else ""}">{text}</div>', unsafe_allow_html=True)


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
        color = STATUS_COLOR[s] if done else "#d3dccf"
        when = fmt_time(reached.get(s)) if done else "pending"
        weight = "650" if i == current_idx else "500"
        html.append(
            f'<div class="awz-step"><div class="awz-dot" style="background:{color}"></div>'
            f'<div><div class="awz-step-title" style="font-weight:{weight}">{STATUS_LABELS[s]}</div>'
            f'<div class="awz-step-time">{when or "done"}</div></div></div>'
        )
        if i < len(STATUSES) - 1:
            html.append('<div class="awz-line"></div>')
    st.markdown("".join(html), unsafe_allow_html=True)


def app_url() -> str:
    url = secret("APP_URL")
    if url:
        return url.rstrip("/")
    try:
        full = str(st.context.url or "")
        if full.startswith("http"):
            parts = full.split("/")
            return "/".join(parts[:3])
    except Exception:
        pass
    return ""


def track_url(issue_id: str) -> str:
    base = app_url()
    return f"{base}/track?ref={issue_id}" if base else f"/track?ref={issue_id}"


def qr_png(text: str) -> bytes:
    import qrcode

    img = qrcode.make(text, box_size=6, border=2)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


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
        from core.db import connect
        try:
            with connect() as c:
                c.execute("select 1 from issues limit 1")
        except Exception as e:
            if "does not exist" in str(e):
                st.error("The database is connected, but its tables are missing. In Supabase, open SQL Editor and run "
                         "db/schema.sql, then db/seed.sql (see README).")
                return False
            st.error(f"Could not reach the database: {str(e).splitlines()[0][:150]}")
            return False
        return True
    st.error("The database is not connected yet. Add DATABASE_URL to the app's secrets (see README).")
    return False
