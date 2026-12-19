"""Report a problem: Describe -> Review -> Similar reports -> Receipt (F1-F4)."""
import folium
import streamlit as st
from streamlit_folium import st_folium

from core import agents, db
from core.config import CENTER, DESC_MAX, DESC_MIN, FALLBACK_RADIUS_M, PHOTO_MAX_MB
from core.routing import (AUTHORITY_NAMES, CATEGORIES, CATEGORY_LABELS, SEVERITIES, authority_for, looks_urgent)
from core.ui import (badge, inject_css, nearest_area, note_report, rate_limited, session_hash, setup_notice)

inject_css()
STEPS = ["Describe", "Review", "Similar reports", "Receipt"]
ss = st.session_state
ss.setdefault("rp_step", "Describe")
ss.setdefault("rp_draft", {})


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


st.title("Report a problem")
st.caption("Tell us what's wrong in your own words, in English or Roman Urdu. We'll find the right department.")
st.progress((STEPS.index(ss.rp_step) + 1) / len(STEPS), text=f"Step {STEPS.index(ss.rp_step) + 1} of 4: {ss.rp_step}")

if not setup_notice():
    st.stop()

d = ss.rp_draft

# ------------------------------------------------------------------ Step 1: Describe
if ss.rp_step == "Describe":
    desc = st.text_area(
        "What's the problem?",
        value=d.get("description", ""),
        max_chars=DESC_MAX,
        height=120,
        placeholder="e.g. Johar Town block G mein bara gaddha hai, bike wale gir rahe hain",
    )
    photo = st.file_uploader(f"Add a photo (optional, JPG or PNG, max {PHOTO_MAX_MB} MB)", type=["jpg", "jpeg", "png"])
    if photo is not None:
        if photo.size > PHOTO_MAX_MB * 1024 * 1024:
            st.error(f"That photo is larger than {PHOTO_MAX_MB} MB. Please choose a smaller one.")
            photo = None
        else:
            st.image(photo, width=260)

    st.markdown("**Where is it?** Tap the map to drop a pin, or use your current location.")
    if st.toggle("Use my current location", key="rp_use_gps"):
        from streamlit_js_eval import get_geolocation

        loc = get_geolocation()
        if loc and "coords" in loc:
            ss.rp_pin = (loc["coords"]["latitude"], loc["coords"]["longitude"])
        elif loc is None:
            st.caption("Waiting for your browser to share your location…")
        else:
            st.warning("Your browser didn't share a location. Please tap the map instead.")

    pin = ss.get("rp_pin")
    fmap = folium.Map(location=pin or CENTER, zoom_start=16 if pin else 12, control_scale=True)
    if pin:
        folium.Marker(pin, tooltip="Problem location", icon=folium.Icon(color="red")).add_to(fmap)
    out = st_folium(fmap, height=360, use_container_width=True, key="rp_map", returned_objects=["last_clicked"])
    click = (out or {}).get("last_clicked")
    if click:
        new_pin = (click["lat"], click["lng"])
        if new_pin != ss.get("rp_last_click"):
            ss.rp_last_click = new_pin
            ss.rp_pin = new_pin
            st.rerun()

    pin = ss.get("rp_pin")
    if pin:
        st.caption(f"Pin set at {pin[0]:.5f}, {pin[1]:.5f}")
    area = st.text_input("Area", value=d.get("area") or (nearest_area(*pin) if pin else ""),
                         placeholder="Auto-filled from the pin")

    if st.button("Continue", type="primary", width="stretch"):
        text = (desc or "").strip()
        if len(text) < DESC_MIN:
            st.error(f"Please describe the problem in at least {DESC_MIN} characters.")
        elif not pin:
            st.error("Please drop a pin on the map (or use your location) so the department can find it.")
        elif rate_limited():
            st.error("You've sent 5 reports in the last hour. Please try again later.")
        else:
            d.update(description=text, area=area.strip() or nearest_area(*pin), lat=pin[0], lng=pin[1])
            if photo is not None:
                d["photo_bytes"], d["photo_mime"] = photo.getvalue(), photo.type or "image/jpeg"
            with st.spinner("Understanding your complaint…"):
                try:
                    c = agents.classify(text, d["area"])
                    d.update(ai_ok=True, category=c.category, severity=c.severity, summary_en=c.summary_en,
                             language=c.language, confidence=c.confidence, ai_category=c.category)
                except agents.AIError as e:
                    d.update(ai_ok=False, ai_error=str(e), category=None, severity="medium",
                             summary_en=text[:117] + ("..." if len(text) > 117 else ""),
                             language=None, confidence=0.0)
            go("Review")

# ------------------------------------------------------------------ Step 2: Review
elif ss.rp_step == "Review":
    if d.get("severity") == "urgent" or looks_urgent(d["description"]):
        urgent_banner()

    if not d.get("ai_ok"):
        st.info("We couldn't analyse your complaint automatically right now. Please choose the category yourself.")
    elif d.get("confidence", 1) < 0.6:
        st.warning("We're not fully sure about the category. Please confirm or change it.")

    st.markdown(f'<div class="awz-card"><b>Your complaint</b><br>{d["description"]}</div>', unsafe_allow_html=True)

    options = CATEGORIES
    default = options.index(d["category"]) if d.get("category") in options else None
    cat = st.selectbox("Category", options, index=default, format_func=lambda c: CATEGORY_LABELS[c],
                       placeholder="Choose a category")
    if not d.get("ai_ok"):
        sev = st.selectbox("How serious is it?", SEVERITIES, index=SEVERITIES.index(d.get("severity", "medium")),
                           format_func=str.capitalize)
    else:
        sev = d["severity"]

    if cat:
        auth = authority_for(cat)
        c1, c2, c3 = st.columns(3)
        c1.metric("Category", CATEGORY_LABELS[cat])
        c2.metric("Severity", sev.capitalize())
        c3.metric("Goes to", auth)
        st.caption(f"{AUTHORITY_NAMES[auth]} · Summary: {d['summary_en']}")

    b1, b2 = st.columns(2)
    if b1.button("Back", width="stretch"):
        go("Describe")
    if b2.button("Continue", type="primary", width="stretch", disabled=not cat):
        d.update(category=cat, severity=sev, authority_id=authority_for(cat))
        with st.spinner("Checking if neighbours already reported this…"):
            try:
                cands = db.find_candidates(cat, d["lat"], d["lng"])
            except db.DBError as e:
                st.error(str(e))
                st.stop()
            d["match"] = None
            if cands:
                try:
                    if not d.get("ai_ok"):
                        raise agents.AIError("AI unavailable")
                    m = agents.match(d["description"], d["summary_en"], cands)
                    if m.match_issue_id:
                        d["match"] = next(c for c in cands if c["issue_id"] == m.match_issue_id)
                        d["match_reason"] = m.reason
                except agents.AIError:
                    near = [c for c in cands if float(c["dist"]) <= FALLBACK_RADIUS_M]
                    if near:  # Matcher fallback: offer the nearest one, the citizen decides
                        d["match"], d["match_reason"] = near[0], "Very close to your pin with the same category."
        go("Similar reports" if d.get("match") else "Receipt")

# ------------------------------------------------------------------ Step 3: Similar reports
elif ss.rp_step == "Similar reports":
    m = d["match"]
    n = int(m["report_count"])
    people = "neighbour has" if n == 1 else "neighbours have"
    st.subheader(f"{n} {people} already reported this. Add your voice?")
    st.markdown(
        f'<div class="awz-card"><div class="awz-big">{m["issue_id"]}</div>'
        f'<div>{m["summary_en"]}</div>'
        f'<div class="awz-muted">{m["area"] or ""} · about {round(float(m["dist"]))} m from your pin · '
        f'first reported {m["first_reported_at"]:%d %b %Y}</div>'
        f'<div style="margin-top:6px">{badge(m["status"])}</div></div>',
        unsafe_allow_html=True,
    )
    if d.get("match_reason"):
        st.caption(f"Why we think it's the same: {d['match_reason']}")
    y, n_ = st.columns(2)
    if y.button("Yes, add my voice", type="primary", width="stretch"):
        d["join"] = True
        go("Receipt")
    if n_.button("No, it's a different problem", width="stretch"):
        d["join"] = False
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
                d["report_count"] = db.add_report(d["match"]["issue_id"], report)
                d["issue_id"] = d["match"]["issue_id"]
            else:
                issue = dict(category=d["category"], severity=d["severity"], authority_id=d["authority_id"],
                             summary_en=d["summary_en"], area=d["area"])
                d["issue_id"] = db.create_issue(issue, report)
                d["report_count"] = 1
            note_report()
        except db.DBError as e:
            st.error(f"{e}. Please try again.")
            st.stop()

    issue = db.get_issue(d["issue_id"])
    st.success("Your complaint is filed.")
    if d.get("join"):
        st.markdown(f"Your report was added. **{issue['report_count']} people** have now reported this problem.")
    st.markdown(
        f'<div class="awz-card"><div class="awz-muted">Reference ID</div><div class="awz-big">{issue["issue_id"]}</div>'
        f'<div style="margin:6px 0">{badge(issue["status"])}</div>'
        f'<div>{CATEGORY_LABELS[issue["category"]]} · {issue["severity"].capitalize()} · {issue["authority_name"]}</div>'
        f'<div class="awz-muted">Filed {issue["first_reported_at"]:%d %b %Y} · {issue["report_count"]} report(s)</div></div>',
        unsafe_allow_html=True,
    )
    st.caption("Copy your reference ID:")
    st.code(issue["issue_id"], language=None)
    a, b = st.columns(2)
    if a.button("Track this", type="primary", width="stretch"):
        ss["track_id"] = issue["issue_id"]
        st.switch_page("pages/track.py")
    if b.button("Report another problem", width="stretch"):
        reset()
