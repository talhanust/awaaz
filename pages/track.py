"""Track a complaint by reference ID (F5)."""
import folium
import streamlit as st
from streamlit_folium import st_folium

from core import db
from core.routing import CATEGORY_LABELS
from core.ui import badge, page_header, rounded, setup_notice, timeline

page_header("Track an issue", "Enter the reference ID from your receipt, for example AWZ-LHR-00231.")

if not setup_notice():
    st.stop()

incoming = st.session_state.pop("track_id", None)
if incoming or "track_input" not in st.session_state:
    st.session_state["track_input"] = incoming or st.query_params.get("ref", "") or st.query_params.get("id", "")
with st.form("track"):
    st.text_input("Reference ID", key="track_input", placeholder="AWZ-LHR-00231")
    st.form_submit_button("Track", type="primary", width="stretch")

issue_id = (st.session_state.get("track_input") or "").strip().upper()
if issue_id:
    try:
        issue = db.get_issue(issue_id)
    except db.DBError as e:
        st.error(str(e))
        st.stop()
    if not issue:
        st.warning("No complaint found with this ID. Check it and try again.")
        st.stop()

    st.query_params["ref"] = issue["issue_id"]
    st.markdown(
        f'<div class="awz-card"><div class="awz-big">{issue["issue_id"]}</div>'
        f'<div style="margin:6px 0">{badge(issue["status"])}</div>'
        f'<div>{issue["summary_en"]}</div>'
        f'<div class="awz-muted">{CATEGORY_LABELS[issue["category"]]} · {issue["severity"].capitalize()} · '
        f'{issue["authority_name"]} · {issue["area"] or ""}</div>'
        f'<div style="margin-top:6px"><b>{issue["report_count"]}</b> resident(s) backing it</div></div>',
        unsafe_allow_html=True,
    )

    left, right = st.columns([1, 1.3])
    with left:
        st.subheader("Status")
        timeline(issue["status"], db.get_events(issue["issue_id"]))
        photo = db.first_photo(issue["issue_id"])
        if photo:
            st.image(photo["photo_url"] or bytes(photo["photo_data"]), caption="Reported photo", width="stretch")
    with right:
        st.subheader("Location")
        lat, lng = rounded(issue["lat"], issue["lng"])
        fmap = folium.Map(location=(lat, lng), zoom_start=16)
        folium.Circle((lat, lng), radius=100, color="#2563eb", fill=True, fill_opacity=0.15,
                      tooltip="Approximate area (about 100 m)").add_to(fmap)
        st_folium(fmap, height=320, use_container_width=True, key="track_map", returned_objects=[])
        st.caption("Shown to about 100 m for privacy. Reporters are never shown.")

    if st.button("Refresh status", width="stretch"):
        st.rerun()
