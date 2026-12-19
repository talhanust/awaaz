"""Authority dashboard: ranked queue, map, Issue detail and status updates (F6)."""
import hmac

import folium
import streamlit as st
from streamlit_folium import st_folium

from core import db
from core.config import CENTER, secret
from core.routing import (AUTHORITIES, AUTHORITY_NAMES, CATEGORIES, CATEGORY_LABELS, SEVERITY_COLOR, STATUS_LABELS,
                          STATUSES)
from core.ui import badge, fmt_time, page_header, setup_notice, timeline

page_header("Authority dashboard", "One de-duplicated queue per department, ranked by how many residents are affected and how serious it is.")

if not setup_notice():
    st.stop()

# ------------------------------------------------------------------ password gate (FR-6.1)
password = secret("DASHBOARD_PASSWORD")
if not password:
    st.error("DASHBOARD_PASSWORD is not set in the app's secrets.")
    st.stop()
if not st.session_state.get("dash_ok"):
    with st.form("login"):
        entered = st.text_input("Dashboard password", type="password")
        if st.form_submit_button("Sign in", type="primary", width="stretch"):
            if hmac.compare_digest(entered, password):
                st.session_state.dash_ok = True
                st.rerun()
            st.error("Wrong password.")
    st.stop()

# ------------------------------------------------------------------ filters (FR-6.2)
f1, f2, f3 = st.columns(3)
authority = f1.selectbox("Authority", ["All"] + AUTHORITIES,
                         format_func=lambda a: "All authorities" if a == "All" else f"{a} – {AUTHORITY_NAMES[a]}")
status = f2.selectbox("Status", ["All"] + STATUSES, format_func=lambda s: "All statuses" if s == "All" else STATUS_LABELS[s])
category = f3.selectbox("Category", ["All"] + CATEGORIES,
                        format_func=lambda c: "All categories" if c == "All" else CATEGORY_LABELS[c])
auth = None if authority == "All" else authority

try:
    counts = db.counters(auth)
    issues = db.list_issues(auth, None if status == "All" else status, None if category == "All" else category)
except db.DBError as e:
    st.error(str(e))
    st.stop()

# ------------------------------------------------------------------ counters (FR-6.3)
m1, m2, m3, m4 = st.columns(4)
m1.metric("Open", counts["open"])
m2.metric("In progress", counts["in_progress"])
m3.metric("Resolved (7 days)", counts["resolved_7d"])
m4.metric("Reports per Issue", counts["dedup_ratio"])

if not issues:
    st.info("No Issues match these filters.")
    st.stop()

# ------------------------------------------------------------------ ranked queue (FR-6.4)
st.subheader("Priority queue")
st.caption("Priority = number of reports × severity weight (low 1, medium 2, high 3, urgent 5). Ties: oldest first.")
import html as _html

rows_html = []
for i, r in enumerate(issues):
    e = _html.escape
    rows_html.append(
        f'<tr class="{"resolved" if r["status"] == "resolved" else ""}">'
        f'<td class="num">{i + 1}</td><td class="id">{e(r["issue_id"])}</td><td>{e(r["summary_en"])}</td>'
        f'<td>{e(r["area"] or "")}</td><td>{CATEGORY_LABELS[r["category"]]}</td><td>{r["severity"].capitalize()}</td>'
        f'<td class="num">{r["report_count"]}</td><td class="num"><b>{r["priority"]}</b></td>'
        f'<td>{badge(r["status"])}</td><td class="num">{r["age_days"]}</td></tr>'
    )
st.markdown(
    '<div class="awz-tablewrap"><table class="awz-table"><thead><tr><th class="num">Rank</th><th>Issue ID</th>'
    '<th>Summary</th><th>Area</th><th>Category</th><th>Severity</th><th class="num">Reports</th>'
    '<th class="num">Priority</th><th>Status</th><th class="num">Age (days)</th></tr></thead><tbody>'
    + "".join(rows_html) + "</tbody></table></div>",
    unsafe_allow_html=True,
)

# ------------------------------------------------------------------ map (FR-6.5)
st.subheader("Map")
fmap = folium.Map(location=CENTER, zoom_start=12, control_scale=True)
for r in issues:
    folium.CircleMarker(
        (float(r["lat"]), float(r["lng"])),
        radius=6 + min(int(r["report_count"]), 20) * 0.6,
        color=SEVERITY_COLOR[r["severity"]],
        fill=True,
        fill_opacity=0.6 if r["status"] != "resolved" else 0.2,
        tooltip=r["issue_id"],
        popup=f"{r['issue_id']}: {r['summary_en']}",
    ).add_to(fmap)
out = st_folium(fmap, height=420, use_container_width=True, key="dash_map", returned_objects=["last_object_clicked_tooltip"])
clicked = (out or {}).get("last_object_clicked_tooltip")
st.caption("Marker colour: grey low · blue medium · orange high · red urgent. Larger markers have more reports. Click one to open it.")

# ------------------------------------------------------------------ detail (FR-6.6)
st.subheader("Issue detail")
ids = [r["issue_id"] for r in issues]
if clicked in ids and clicked != st.session_state.get("dash_last_click"):
    st.session_state["dash_last_click"] = clicked
    st.session_state["dash_sel"] = clicked
if st.session_state.get("dash_sel") not in ids:
    st.session_state.pop("dash_sel", None)
sel = st.selectbox("Select an Issue", ids, key="dash_sel")
issue = db.get_issue(sel)
reports = db.get_reports(sel)

st.markdown(
    f'<div class="awz-card"><div class="awz-id">{issue["issue_id"]}</div>'
    f'<div style="margin:6px 0">{badge(issue["status"])}</div><div>{issue["summary_en"]}</div>'
    f'<div class="awz-muted">{CATEGORY_LABELS[issue["category"]]} · {issue["severity"].capitalize()} · '
    f'{issue["authority_id"]} · {issue["area"] or ""} · {issue["report_count"]} report(s) · '
    f'first reported {fmt_time(issue["first_reported_at"])}</div></div>',
    unsafe_allow_html=True,
)

c1, c2 = st.columns([1, 1.4])
with c1:
    st.markdown("**Status**")
    timeline(issue["status"], db.get_events(sel))
    idx = STATUSES.index(issue["status"])
    nxt = STATUSES[idx + 1:]
    if nxt:
        officer = st.text_input("Your name (optional)", value=st.session_state.get("officer", ""), key="officer")
        for s in nxt:
            if st.button(f"Mark as {STATUS_LABELS[s]}", key=f"set_{s}", width="stretch",
                         type="primary" if s == nxt[0] else "secondary"):
                db.set_status(sel, s, (officer or "officer").strip()[:60])
                st.toast(f"{sel} marked as {STATUS_LABELS[s]}")
                st.rerun()
    else:
        st.success("This Issue is resolved.")
with c2:
    st.markdown(f"**Reports ({len(reports)})**")
    for r in reports:
        with st.container(border=True):
            st.write(r["description"])
            st.caption(f"{fmt_time(r['created_at'])} · language: {r['language'] or 'unknown'} · "
                       f"{float(r['lat']):.5f}, {float(r['lng']):.5f}")
            if r["photo_url"] or r["photo_data"]:
                st.image(r["photo_url"] or bytes(r["photo_data"]), width=240)

if st.button("Sign out"):
    st.session_state.dash_ok = False
    st.rerun()
