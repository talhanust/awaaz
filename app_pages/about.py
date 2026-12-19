"""About and status: how Awaaz works, live system status, AI connection test, honest limits."""
import streamlit as st

from core import agents, db
from core.config import TAGLINE, secret

st.title("About Awaaz")
st.markdown(f"*{TAGLINE}*")

st.markdown(
    """<div class="awz-flow">
    <div class="awz-node end">Resident<br><span style="font-weight:400;font-size:0.8rem">web, phone or laptop</span></div>
    <span class="awz-arrow">➜</span><div class="awz-node">1 · Classifier</div>
    <span class="awz-arrow">➜</span><div class="awz-node ai">Routing table</div>
    <span class="awz-arrow">➜</span><div class="awz-node">2 · Matcher</div>
    <span class="awz-arrow">➜</span><div class="awz-node ai">Issue record</div>
    <span class="awz-arrow">➜</span><div class="awz-node end">Authority queue<br><span style="font-weight:400;font-size:0.8rem">and status tracking</span></div>
    </div>""",
    unsafe_allow_html=True,
)

st.header("Live system status")


@st.cache_data(ttl=30, show_spinner=False)
def db_status() -> str:
    try:
        with db.connect() as c:
            row = c.execute("select (select count(*) from issues) as i, (select count(*) from reports) as r").fetchone()
        return f"connected · {row['i']} issues · {row['r']} reports"
    except Exception as e:
        msg = str(e).splitlines()[0][:90]
        if "does not exist" in msg:
            return "connected, but tables are missing · run db/schema.sql and db/seed.sql in Supabase"
        return f"not connected · {msg}"


model = agents.current_model() or "auto (latest Flash model)"
photos = "Supabase Storage" if (secret("SUPABASE_URL") and secret("SUPABASE_KEY")) else "saved in the database"
rows = [
    ("Database (Postgres on Supabase)", db_status() if db.db_configured() else "off · add DATABASE_URL"),
    ("AI agents", f"on · Gemini · {model}" if agents.ai_configured() else "off · fallback rules (add GEMINI_API_KEY)"),
    ("Fallback rules", "on · used automatically when Gemini is busy or unavailable"),
    ("Photo storage", f"on · {photos}"),
    ("Authority dashboard", "on · password protected" if secret("DASHBOARD_PASSWORD") else "off · add DASHBOARD_PASSWORD"),
]
table = "| Component | Status |\n|---|---|\n" + "\n".join(f"| {a} | {b} |" for a, b in rows)
st.markdown(table)

if st.button("Test AI connection"):
    if not agents.ai_configured():
        st.error("GEMINI_API_KEY is not set in the app's secrets.")
    else:
        with st.spinner("Calling Gemini…"):
            ok, msg = agents.test_connection()
        (st.success if ok else st.error)(msg)
        try:
            models = agents.available_models()
            if models:
                st.info("Models your key can use: " + ", ".join(models)
                        + '. To force one, add a line like GEMINI_MODEL = "gemini-flash-latest" to Secrets.')
        except Exception as e:
            st.caption(f"Couldn't list models: {str(e)[:120]}")

st.header("How it works")
st.markdown("""
1. **Report.** Describe the problem in English or Roman Urdu, add a photo and set the location.
2. **Classify.** The Classifier agent picks the category and severity, and Awaaz routes it to the right authority:
   roads → LDA, electricity and streetlights → LESCO, water and sewage → WASA, garbage → LWMC.
3. **Match.** The Matcher agent checks open issues within 150 m. If neighbours already reported it, you add your
   voice instead of creating a duplicate.
4. **Track.** Your reference ID and QR code show the status: Filed → Acknowledged → In progress → Resolved.
5. **Act.** Officers work one queue ranked by residents affected × severity.
""")

st.header("Honest limits")
st.markdown("""
- Lahore only, with four authorities: **LDA, LESCO, WASA-LHR and LWMC**.
- Department contacts and routing rules are **demo placeholders**, to be verified with departments before a pilot.
- Text and photos only; voice notes and WhatsApp are not supported.
- The AI runs on the **Gemini free tier**. When it's busy, Awaaz switches model or uses fallback rules, so reports are never lost.
- No names, phone numbers or emails are collected, and public pages show locations to about 100 m only.
""")

github = secret("GITHUB_URL")
if github:
    st.link_button("Source code and README on GitHub", github)
