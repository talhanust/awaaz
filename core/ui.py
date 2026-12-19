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

CSS = """
<style>
/* layout */
.block-container { padding-top: 2.2rem; max-width: 1180px; }
h1 { font-weight: 800 !important; letter-spacing: -0.5px; }
h2, h3 { font-weight: 700 !important; }
.awz-lead { font-size: 1.12rem; opacity: 0.8; max-width: 760px; margin: -0.4rem 0 1.2rem; line-height: 1.6; }

/* sidebar */
section[data-testid="stSidebar"] { min-width: 300px; background-color: #0b4a1c !important; }
section[data-testid="stSidebar"] > div { background-color: #0b4a1c !important; }
section[data-testid="stSidebar"] [data-testid="stSidebarCollapseButton"] svg,
section[data-testid="stSidebar"] [data-testid="stIconMaterial"] { color: #ffffff !important; }
section[data-testid="stSidebar"] a[data-testid="stPageLink-NavLink"] span { color: #ffffff !important; }
section[data-testid="stSidebar"] .awz-tag { color: #e8f3ea; font-size: 1.02rem; line-height: 1.5; margin: 2px 0 18px; }
section[data-testid="stSidebar"] a[data-testid="stPageLink-NavLink"] { padding: 6px 10px; border-radius: 8px; }
section[data-testid="stSidebar"] a[data-testid="stPageLink-NavLink"] p { color: #ffffff !important; font-size: 1.02rem; }
section[data-testid="stSidebar"] a[data-testid="stPageLink-NavLink"]:hover { background: #14612a; }
section[data-testid="stSidebar"] .awz-foot { color: #b9d8bf; font-size: 0.82rem; margin-top: 28px; }

/* buttons */
.stButton > button, .stDownloadButton > button, .stFormSubmitButton > button, .stLinkButton > a {
  min-height: 46px; font-weight: 600; border-radius: 8px; }
.stButton > button[kind="primary"], .stFormSubmitButton > button[kind="primaryFormSubmit"] {
  background-color: #0d6b38 !important; border-color: #0d6b38 !important; color: #ffffff !important; }
.stApp { background-color: #f5f7f4; }

/* cards, badges, banners */
.awz-badge { display:inline-block; padding:3px 11px; border-radius:999px; color:#fff; font-size:0.85rem; font-weight:600; }
.awz-card { background:#ffffff; border:1px solid #d9e0d6; border-radius:12px; padding:18px 22px; margin:8px 0 16px; }
.awz-receipt { background:#ffffff; border:1.5px dashed #b7c3b3; border-radius:12px; padding:20px 24px; margin:6px 0 10px; }
.awz-id { font-size:1.75rem; font-weight:800; letter-spacing:0.5px; }
.awz-muted { opacity:0.68; font-size:0.93rem; }
.awz-urgent { background:#b91c1c; color:#fff; padding:14px 18px; border-radius:10px; font-size:1.05rem; margin:4px 0 14px; }
.awz-urgent a { color:#fff; text-decoration:underline; font-weight:700; }
.awz-voice { background:#fff7e6; border:1px solid #f3c77a; border-radius:12px; padding:18px 22px; margin:6px 0 14px; }

/* FILED stamp */
.awz-stamp { display:inline-block; border:4px double #1b2420; padding:4px 18px; font-family:'Courier New', monospace;
  font-weight:900; font-size:1.7rem; letter-spacing:3px; transform:rotate(-4deg); margin:6px 0 14px; color:#1b2420; }
.awz-stamp.added { border-color:#0d6b38; color:#0d6b38; }

/* status timeline */
.awz-step { display:flex; align-items:flex-start; gap:12px; margin:0 0 4px; }
.awz-dot { width:16px; height:16px; border-radius:50%; margin-top:4px; flex:0 0 16px; }
.awz-line { border-left:2px solid #cfd8cc; height:18px; margin:0 0 4px 7px; }

/* agent flow diagram on About */
.awz-flow { display:flex; flex-wrap:wrap; align-items:center; gap:8px; margin:6px 0 24px; }
.awz-node { background:#0f1f33; color:#fff; border-radius:10px; padding:9px 14px; font-size:0.86rem; font-weight:600; }
.awz-node.ai { background:#d98a0b; color:#1b2420; }
.awz-node.end { background:#fff; color:#1b2420; border:1.5px solid #0f1f33; font-weight:500; }
.awz-arrow { color:#7b8794; font-size:1.1rem; }
/* ---- Always light, even when the phone is in dark mode or config.toml is missing ---- */
:root { color-scheme: light; }
.stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] { background-color: #f5f7f4 !important; color: #1b2420 !important; }
header[data-testid="stHeader"] { background-color: #f5f7f4 !important; }
header[data-testid="stHeader"] * { color: #1b2420 !important; }
[data-testid="stMain"] h1, [data-testid="stMain"] h2, [data-testid="stMain"] h3, [data-testid="stMain"] h4,
[data-testid="stMain"] p, [data-testid="stMain"] li, [data-testid="stMain"] label, [data-testid="stMain"] span,
[data-testid="stMain"] td, [data-testid="stMain"] th, [data-testid="stMain"] summary,
[data-testid="stMain"] [data-testid="stMarkdownContainer"], [data-testid="stMain"] [data-testid="stCaptionContainer"],
[data-testid="stMain"] [data-testid="stWidgetLabel"] { color: #1b2420 !important; }
[data-testid="stMain"] [data-testid="stCaptionContainer"] p, [data-testid="stMain"] .awz-muted,
[data-testid="stMain"] .awz-lead { color: #4b5a52 !important; }
/* inputs */
[data-testid="stMain"] textarea, [data-testid="stMain"] input,
[data-testid="stMain"] [data-baseweb="textarea"], [data-testid="stMain"] [data-baseweb="input"],
[data-testid="stMain"] [data-baseweb="base-input"], [data-testid="stMain"] [data-baseweb="select"] > div {
  background-color: #ffffff !important; color: #1b2420 !important; border-color: #c9d3c5 !important; }
[data-testid="stMain"] textarea::placeholder, [data-testid="stMain"] input::placeholder { color: #7d8a82 !important; opacity: 1; }
[data-baseweb="popover"] ul, [data-baseweb="popover"] li, [data-baseweb="menu"] { background-color: #ffffff !important; color: #1b2420 !important; }
[data-testid="stMain"] [data-testid="stFileUploaderDropzone"] { background-color: #ffffff !important; }
[data-testid="stMain"] [data-testid="stFileUploaderDropzone"] * { color: #1b2420 !important; }
/* buttons, expanders, tabs, code */
[data-testid="stMain"] .stButton > button[kind="secondary"], [data-testid="stMain"] .stLinkButton > a,
[data-testid="stMain"] [data-testid="stFileUploaderDropzone"] button {
  background-color: #ffffff !important; color: #1b2420 !important; border: 1px solid #c9d3c5 !important; }
[data-testid="stMain"] .stButton > button[kind="primary"] *, [data-testid="stMain"] .stFormSubmitButton > button * { color: #ffffff !important; }
[data-testid="stMain"] [data-testid="stExpander"] details { background-color: #ffffff !important; border-color: #d9e0d6 !important; }
[data-testid="stMain"] [data-testid="stExpander"] summary:hover * { color: #0d6b38 !important; }
[data-testid="stMain"] button[data-baseweb="tab"] p { color: #4b5a52 !important; }
[data-testid="stMain"] button[data-baseweb="tab"][aria-selected="true"] p { color: #0d6b38 !important; font-weight: 700; }
[data-testid="stMain"] [data-baseweb="tab-highlight"] { background-color: #0d6b38 !important; }
[data-testid="stMain"] [data-testid="stCode"] pre, [data-testid="stMain"] [data-testid="stCode"] code {
  background-color: #eef2ec !important; color: #1b2420 !important; }
[data-testid="stMain"] [data-testid="stForm"] { background-color: #ffffff !important; border-color: #d9e0d6 !important; }
[data-testid="stMain"] [data-testid="stMetricValue"] div { color: #1b2420 !important; }
[data-testid="stMain"] [data-testid="stVerticalBlockBorderWrapper"] { background-color: transparent; }
/* keep coloured banners readable */
[data-testid="stMain"] .awz-urgent, [data-testid="stMain"] .awz-urgent * { color: #ffffff !important; }
[data-testid="stMain"] .awz-badge { color: #ffffff !important; }
[data-testid="stMain"] .awz-node, [data-testid="stMain"] .awz-node span { color: #ffffff !important; }
[data-testid="stMain"] .awz-node.ai, [data-testid="stMain"] .awz-node.ai span,
[data-testid="stMain"] .awz-node.end, [data-testid="stMain"] .awz-node.end span { color: #1b2420 !important; }
[data-testid="stMain"] .awz-stamp { color: #1b2420 !important; }
[data-testid="stMain"] .awz-stamp.added { color: #0d6b38 !important; }

/* alerts */
[data-testid="stMain"] [data-testid="stAlertContainer"] { background-color: #e8f1fb !important; }
[data-testid="stMain"] [data-testid="stAlertContainer"]:has([data-testid="stAlertContentWarning"]) { background-color: #fff4d6 !important; }
[data-testid="stMain"] [data-testid="stAlertContainer"]:has([data-testid="stAlertContentError"]) { background-color: #fde8e8 !important; }
[data-testid="stMain"] [data-testid="stAlertContainer"]:has([data-testid="stAlertContentSuccess"]) { background-color: #e5f4e9 !important; }
[data-testid="stMain"] [data-testid="stAlertContainer"] * { color: #1b2420 !important; }
/* priority queue table */
.awz-tablewrap { overflow-x: auto; border: 1px solid #d9e0d6; border-radius: 10px; background: #ffffff; margin: 6px 0 18px; max-height: 460px; overflow-y: auto; }
.awz-table { border-collapse: collapse; width: 100%; font-size: 0.92rem; }
.awz-table th { position: sticky; top: 0; background: #eef2ec; text-align: left; padding: 9px 10px; white-space: nowrap; font-weight: 700; }
.awz-table td { padding: 8px 10px; border-top: 1px solid #edf1eb; vertical-align: top; }
.awz-table td.num, .awz-table th.num { text-align: right; white-space: nowrap; }
.awz-table td.id { white-space: nowrap; font-weight: 600; }
.awz-table tr.resolved td { opacity: 0.55; }
.awz-table td:nth-child(3) { min-width: 240px; }

/* ---- Phones ---- */
@media (max-width: 640px) {
  .block-container { padding: 1.2rem 1rem 3rem !important; }
  h1 { font-size: 2.05rem !important; line-height: 1.15 !important; }
  h2 { font-size: 1.45rem !important; }
  h3 { font-size: 1.25rem !important; }
  .awz-lead { font-size: 1rem; margin-bottom: 0.8rem; }
  .awz-id { font-size: 1.35rem; }
  .awz-card, .awz-receipt, .awz-voice { padding: 14px 16px; }
  .awz-stamp { font-size: 1.35rem; }
  .awz-flow { gap: 6px; }
  .awz-arrow { display: none; }
  section[data-testid="stSidebar"] { min-width: 0; }
  [data-testid="stMain"] button[data-baseweb="tab"] p { font-size: 0.92rem; }
}
</style>

"""


def inject_css() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


@st.cache_data(show_spinner=False)
def _logo_data_uri() -> str:
    svg = (ROOT / "assets" / "logo.svg").read_bytes()
    return "data:image/svg+xml;base64," + base64.b64encode(svg).decode()


def sidebar() -> None:
    with st.sidebar:
        st.markdown(f'<img src="{_logo_data_uri()}" alt="Awaaz" style="width:240px;margin:6px 0 4px -4px">',
                    unsafe_allow_html=True)
        st.markdown('<div class="awz-tag">Report it once. Follow it until it\'s fixed.</div>', unsafe_allow_html=True)
        st.page_link("app_pages/report.py", label="Report a problem", icon=":material/campaign:")
        st.page_link("app_pages/track.py", label="Track an issue", icon=":material/package_2:")
        st.page_link("app_pages/dashboard.py", label="Authority dashboard", icon=":material/account_balance:")
        st.page_link("app_pages/about.py", label="About and status", icon=":material/info:")
        st.markdown('<div class="awz-foot">Lahore · LDA · LESCO · WASA · LWMC</div>', unsafe_allow_html=True)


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
        color = STATUS_COLOR[s] if done else "#cfd8cc"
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
