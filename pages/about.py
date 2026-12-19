"""About: what Awaaz does, how it works, privacy and current limits."""
import streamlit as st

from core.config import TAGLINE
from core.ui import inject_css

inject_css()
st.title("About Awaaz")
st.markdown(f"*{TAGLINE}*")

st.markdown("""
Awaaz turns scattered civic complaints into tracked, de-duplicated Issues. Citizens report a problem in their
own words, AI sorts and routes it, and the responsible authority works one prioritised queue.

### How it works
1. **Report.** Describe the problem in English or Roman Urdu, add a photo and drop a pin.
2. **Classify.** The Classifier agent picks the category and severity; Awaaz routes it to the right authority
   (roads → LDA, electricity and streetlights → LESCO, water and sewage → WASA, garbage → LWMC).
3. **Match.** The Matcher agent checks open Issues within 150 m. If neighbours already reported it, you can add
   your voice instead of creating a duplicate.
4. **Track.** Your reference ID shows the status: Filed → Acknowledged → In progress → Resolved.
5. **Act.** Officers see one queue ranked by how many people are affected and how serious it is.

### Privacy
- No names, phone numbers or emails are collected.
- Public pages show locations rounded to about 100 m, and never show who reported.
- Nothing is emailed, posted or filed on anyone's behalf.
- No personal data is sent to the AI.

### Current limits
- Lahore only, with four authorities: LDA, LESCO, WASA-LHR and LWMC.
- Text input only; voice and WhatsApp are not supported.
- The AI runs on the Google Gemini API free tier. If the limit is reached, you choose the category yourself
  and your report is still saved.
""")
