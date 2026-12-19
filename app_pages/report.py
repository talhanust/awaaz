"""Report a problem: Describe -> Review -> Similar reports -> Receipt (F1-F4)."""
import folium
import streamlit as st
from streamlit_folium import st_folium

from core import agents, db
from core.config import AREAS, CENTER, DESC_MAX, DESC_MIN, FALLBACK_RADIUS_M, PHOTO_MAX_MB
from core.routing import (AUTHORITY_NAMES, CATEGORIES, CATEGORY_LABELS, SEVERITIES, authority_for, looks_urgent)
from core.ui import (badge, nearest_area, note_report, page_header, qr_png, rate_limited, session_hash,
                     setup_notice, stamp, track_url)

CATEGORY_COLOR = {"roads": "#8b5a2b", "sewage": "#7b52ab", "waste": "#3f7d4f", "electricity": "#d4a017",
                  "streetlights": "#f59e0b", "water": "#2b7bba", "other": "#6b7280"}
EXAMPLES = [
    ("Pothole in Johar Town", "Johar Town block G mein bara gaddha hai, bike wale gir rahe hain", (31.46905, 74.27805)),
    ("Live wire on the road", "bijli ki taar sarak par giri hui hai, bachay paas khel rahe hain", (31.5125, 74.3470)),
    ("Garbage not collected", "kachra 10 din se nahi uthaya, container bhar gaya hai", (31.4840, 74.3265)),
]
STEPS = ["Describe", "Review", "Similar reports", "Receipt"]

ss = st.session_state
ss.setdefault("rp_step", "Describe")
ss.setdefault("rp_draft", {})
d = ss.rp_draft


def go(step: str) -> None:
    ss.rp_step = step
    st.rerun()


def reset() -> None:
    for k in [k for k in ss.keys() if k.startswith("rp_")]:
        del ss[k]
    st.rerun()


def urgent_banner() -> None:
    st.markdown(
        '<div class="awz-urgent">⚠️ This sounds dangerous. If anyone is at risk, call '
        '<a href="tel:1122">Rescue 1122</a> now. Then continue to report it here.</div>',
        unsafe_allow_html=True,
    )


@st.cache_data(ttl=30, show_spinner=False)
def open_issues():
    return [r for r in db.list_issues() if r["status"] != "resolved"]


page_header("Report a problem",
            "Drop a pin, say what's wrong in Roman Urdu or English, and Awaaz takes it from there.")

if not setup_notice():
    st.stop()

if ss.rp_step != "Describe":
    st.caption(f"Step {STEPS.index(ss.rp_step) + 1} of 4 · {ss.rp_step}")

# ------------------------------------------------------------------ Step 1: Describe
if ss.rp_step == "Describe":
    with st.expander("Trying it out? Load an example"):
        cols = st.columns(len(EXAMPLES))
        for col, (label, text, pin) in zip(cols, EXAMPLES):
            if col.button(label, width="stretch"):
                ss.rp_desc = text
                ss.rp_pin = pin
                ss.rp_area = nearest_area(*pin)
                st.rerun()

    st.subheader("Where is it?")
    t_map, t_gps, t_place = st.tabs(["Pick on map", "Use my current location", "Choose a place"])
    with t_map:
        st.caption("Click the spot on the map. Circles are problems already reported (bigger = more residents).")
        pin = ss.get("rp_pin")
        fmap = folium.Map(location=pin or CENTER, zoom_start=16 if pin else 13, control_scale=True)
        try:
            for r in open_issues():
                folium.CircleMarker(
                    (float(r["lat"]), float(r["lng"])),
                    radius=5 + min(int(r["report_count"]), 25) * 0.7,
                    color=CATEGORY_COLOR.get(r["category"], "#6b7280"), weight=1,
                    fill=True, fill_opacity=0.75,
                    tooltip=f"{CATEGORY_LABELS[r['category']]} · {r['report_count']} resident(s)",
                ).add_to(fmap)
        except db.DBError:
            pass
        if pin:
            folium.Marker(pin, tooltip="Your problem", icon=folium.Icon(color="red", icon="map-marker",
                                                                     prefix="fa")).add_to(fmap)
        out = st_folium(fmap, height=420, use_container_width=True, key="rp_map", returned_objects=["last_clicked"])
        click = (out or {}).get("last_clicked")
        if click:
            new_pin = (click["lat"], click["lng"])
            if new_pin != ss.get("rp_last_click"):
                ss.rp_last_click = new_pin
                ss.rp_pin = new_pin
                ss.rp_area = nearest_area(*new_pin)
                st.rerun()
    with t_gps:
        st.caption("Your browser will ask for permission to share your location.")
        if st.toggle("Share my location", key="rp_use_gps"):
            from streamlit_js_eval import get_geolocation

            loc = get_geolocation()
            if loc and "coords" in loc:
                gps = (loc["coords"]["latitude"], loc["coords"]["longitude"])
                if gps != ss.get("rp_pin"):
                    ss.rp_pin = gps
                    ss.rp_area = nearest_area(*gps)
                    st.rerun()
                st.success("Location set.")
            elif loc is None:
                st.caption("Waiting for your browser…")
            else:
                st.warning("Your browser didn't share a location. Pick on the map instead.")
    with t_place:
        place = st.selectbox("Area", list(AREAS), index=None, placeholder="Choose an area of Lahore")
        if place and st.button("Use this area", width="stretch"):
            ss.rp_pin = AREAS[place]
            ss.rp_area = place
            st.rerun()

    pin = ss.get("rp_pin")
    if pin:
        st.caption(f"📍 Pin set at {pin[0]:.5f}, {pin[1]:.5f}")

    st.subheader("What's wrong?")
    ss.setdefault("rp_desc", d.get("description", ""))
    desc = st.text_area("Describe the problem", key="rp_desc", max_chars=DESC_MAX, height=120,
                        placeholder="e.g. Johar Town block G mein bara gaddha hai, bike wale gir rahe hain")
    c1, c2 = st.columns([1, 1])
    with c1:
        ss.setdefault("rp_area", d.get("area", ""))
        area = st.text_input("Area", key="rp_area", placeholder="Auto-filled from the pin")
    with c2:
        photo = st.file_uploader(f"Photo (optional, max {PHOTO_MAX_MB} MB)", type=["jpg", "jpeg", "png"])
    if photo is not None:
        if photo.size > PHOTO_MAX_MB * 1024 * 1024:
            st.error(f"That photo is larger than {PHOTO_MAX_MB} MB. Please choose a smaller one.")
            photo = None
        else:
            st.image(photo, width=240)

    if st.button("Continue", type="primary", width="stretch"):
        text = (desc or "").strip()
        if len(text) < DESC_MIN:
            st.error(f"Please describe the problem in at least {DESC_MIN} characters.")
        elif not pin:
            st.error("Please set the location: pick on the map, share your location or choose an area.")
        elif rate_limited():
            st.error("You've sent 5 reports in the last hour. Please try again later.")
        else:
            d.update(description=text, area=(area or "").strip() or nearest_area(*pin), lat=pin[0], lng=pin[1])
            if photo is not None:
                d["photo_bytes"], d["photo_mime"] = photo.getvalue(), photo.type or "image/jpeg"
            with st.spinner("Understanding your complaint… (up to 30 seconds when Gemini is busy)"):
                c, source, warning = agents.classify(text, d["area"])
            d.update(category=c.category, severity=c.severity, summary_en=c.summary_en, language=c.language,
                     confidence=c.confidence, cls_source=source, warnings=[f"Classifier: {warning}; used fallback rules."]
                     if warning else [])
            go("Review")

# ------------------------------------------------------------------ Step 2: Review
elif ss.rp_step == "Review":
    for w in d.get("warnings", []):
        st.warning(w, icon="⚠️")
    if d.get("severity") == "urgent" or looks_urgent(d["description"]):
        urgent_banner()
    if d.get("confidence", 1) < 0.6:
        st.info("Please confirm the category, or change it if it's wrong.")

    st.markdown(f'<div class="awz-card"><div class="awz-muted">Your complaint · {d["area"]}</div>'
                f'<div style="font-size:1.08rem;margin-top:4px">{d["description"]}</div></div>',
                unsafe_allow_html=True)

    c1, c2 = st.columns(2)
    cat = c1.selectbox("Category", CATEGORIES, index=CATEGORIES.index(d["category"]),
                       format_func=lambda c: CATEGORY_LABELS[c])
    sev = c2.selectbox("Severity", SEVERITIES, index=SEVERITIES.index(d["severity"]), format_func=str.capitalize)
    auth = authority_for(cat)
    st.markdown(f'<div class="awz-card"><div class="awz-muted">Goes to</div>'
                f'<div style="font-size:1.35rem;font-weight:700">{auth}</div>'
                f'<div>{AUTHORITY_NAMES[auth]}</div>'
                f'<div class="awz-muted" style="margin-top:6px">Summary: {d["summary_en"]}</div></div>',
                unsafe_allow_html=True)

    b1, b2 = st.columns(2)
    if b1.button("Back", width="stretch"):
        go("Describe")
    if b2.button("Continue", type="primary", width="stretch"):
        d.update(category=cat, severity=sev, authority_id=auth)
        with st.spinner("Checking if neighbours already reported this… (up to 30 seconds when Gemini is busy)"):
            try:
                cands = db.find_candidates(cat, d["lat"], d["lng"])
            except db.DBError as e:
                st.error(str(e))
                st.stop()
            d["match"], d["match_note"] = None, f"{len(cands)} nearby open issue(s) checked; this is a new problem."
            d["match_source"] = "rules"
            if cands:
                try:
                    m = agents.match(d["description"], d["summary_en"], cands)
                    d["match_source"] = agents.current_model() or "Gemini"
                    if m.match_issue_id:
                        d["match"] = next(c for c in cands if c["issue_id"] == m.match_issue_id)
                        d["match_note"] = m.reason
                    else:
                        d["match_note"] = f"{len(cands)} nearby open issue(s) checked: {m.reason}"
                except agents.AIError as e:
                    d["warnings"] = d.get("warnings", []) + [f"Matcher: Gemini unavailable ({e}); used fallback rules."]
                    d["match_source"] = "fallback rules"
                    near = [c for c in cands if float(c["dist"]) <= FALLBACK_RADIUS_M]
                    if near:
                        d["match"] = near[0]
                        d["match_note"] = f"Same category, about {round(float(near[0]['dist']))} m from your pin."
        go("Similar reports" if d.get("match") else "Receipt")

# ------------------------------------------------------------------ Step 3: Similar reports
elif ss.rp_step == "Similar reports":
    m = d["match"]
    n = int(m["report_count"])
    people = "neighbour has" if n == 1 else "neighbours have"
    st.markdown(
        f'<div class="awz-voice"><div style="font-size:1.4rem;font-weight:800">{n} {people} already reported this.</div>'
        f'<div style="font-size:1.1rem;margin:2px 0 12px">Add your voice instead of filing a duplicate?</div>'
        f'<div class="awz-id">{m["issue_id"]}</div><div>{m["summary_en"]}</div>'
        f'<div class="awz-muted">{m["area"] or ""} · about {round(float(m["dist"]))} m from your pin · '
        f'first reported {m["first_reported_at"]:%d %b %Y}</div>'
        f'<div style="margin-top:8px">{badge(m["status"])}</div></div>',
        unsafe_allow_html=True,
    )
    st.caption(f"Why we think it's the same: {d.get('match_note', '')}")
    y, n_ = st.columns(2)
    if y.button("Yes, add my voice", type="primary", width="stretch"):
        d["join"] = True
        go("Receipt")
    if n_.button("No, it's a different problem", width="stretch"):
        d["join"] = False
        d["match_note"] = "You said it's a different problem; filed as a new issue."
        go("Receipt")

# ------------------------------------------------------------------ Step 4: Receipt (submit once)
elif ss.rp_step == "Receipt":
    if not d.get("issue_id"):
        photo_url, photo_data = (None, None)
        if d.get("photo_bytes"):
            photo_url, photo_data = db.save_photo(d["photo_bytes"], d["photo_mime"])
        report = dict(description=d["description"], language=d.get("language"), lat=d["lat"], lng=d["lng"],
                      photo_url=photo_url, photo_data=photo_data,
                      photo_mime=d.get("photo_mime") if (photo_url or photo_data) else None,
                      session_hash=session_hash())
        try:
            if d.get("match") and d.get("join"):
                db.add_report(d["match"]["issue_id"], report)
                d["issue_id"] = d["match"]["issue_id"]
            else:
                issue = dict(category=d["category"], severity=d["severity"], authority_id=d["authority_id"],
                             summary_en=d["summary_en"], area=d["area"])
                d["issue_id"] = db.create_issue(issue, report)
            note_report()
            open_issues.clear()
        except db.DBError as e:
            st.error(f"{e}. Please try again.")
            st.stop()

    for w in d.get("warnings", []):
        st.warning(w, icon="⚠️")

    issue = db.get_issue(d["issue_id"])
    joined = bool(d.get("join"))
    stamp("VOICE ADDED" if joined else "FILED", added=joined)
    st.subheader(f"{'Added to' if joined else 'Filed with'} {issue['authority_id']}")
    if joined:
        st.write(f"Your report joined {issue['issue_id']}. {issue['report_count']} residents are now backing it, "
                 f"which moves it up {issue['authority_id']}'s queue.")
    else:
        st.write(f"Filed as {issue['issue_id']} with {issue['authority_id']}. Track it any time with this reference.")

    url = track_url(issue["issue_id"])
    left, right = st.columns([4, 1])
    with left:
        st.markdown(
            f'<div class="awz-receipt"><div class="awz-id">{issue["issue_id"]}</div>'
            f'<div style="margin:4px 0 8px">{issue["summary_en"]} · {issue["report_count"]} resident(s) backing it · '
            f'{issue["authority_id"]}</div><div style="margin-bottom:8px">{badge(issue["status"])}</div>'
            f'<div class="awz-muted">{CATEGORY_LABELS[issue["category"]]} · {issue["severity"].capitalize()} · '
            f'{issue["area"] or ""} · filed {issue["first_reported_at"]:%d %b %Y}</div>'
            f'<div class="awz-muted" style="margin-top:8px">Scan the code, or open <b>{url}</b>, to follow it.</div></div>',
            unsafe_allow_html=True,
        )
    with right:
        st.image(qr_png(url), width=150)
    st.code(issue["issue_id"], language=None)

    with st.expander("How the agents handled this"):
        st.markdown(
            f"**Location:** {d['area']}, Lahore ({d['lat']:.5f}, {d['lng']:.5f})\n\n"
            f"**1 · Classifier** · {d.get('cls_source', 'Gemini')}: {d['category']} · {d['severity']} · "
            f"language {d.get('language') or 'unknown'} · confidence {d.get('confidence', 0):.2f}\n\n"
            f"**Routing** · {d['category']} → **{d['authority_id']}** ({AUTHORITY_NAMES[d['authority_id']]})\n\n"
            f"**2 · Matcher** · {d.get('match_source', 'rules')}: {d.get('match_note', '')}"
        )

    a, b = st.columns(2)
    if a.button("Track this issue", type="primary", width="stretch"):
        ss["track_id"] = issue["issue_id"]
        st.switch_page("app_pages/track.py")
    if b.button("Report another problem", width="stretch"):
        reset()
