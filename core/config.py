"""Settings. Values come from Streamlit secrets (Streamlit Cloud) or environment variables (local runs)."""
import os

import streamlit as st


def secret(name: str, default: str | None = None) -> str | None:
    try:
        if name in st.secrets:
            value = str(st.secrets[name]).strip()
            return value or default
    except Exception:  # no secrets file locally
        pass
    value = os.environ.get(name, "").strip()
    return value or default


APP_NAME = "Awaaz"
TAGLINE = "Your complaint doesn't end when you file it. It ends when it's fixed."
CITY = "Lahore"
CITY_CODE = "LHR"
CENTER = (31.4900, 74.3100)

# Matching rules (FR-3.1)
MATCH_RADIUS_M = 150
MATCH_WINDOW_DAYS = 30
MATCH_MAX_CANDIDATES = 3
FALLBACK_RADIUS_M = 50

# Report rules (FR-1.1, NFR-4)
DESC_MIN, DESC_MAX = 10, 1000
PHOTO_MAX_MB = 5
RATE_LIMIT_PER_HOUR = 5

# Area centres used to auto-fill the area name (FR-1.4)
AREAS = {
    "Johar Town": (31.4697, 74.2728),
    "Model Town": (31.4835, 74.3260),
    "Gulberg": (31.5120, 74.3480),
    "Garden Town": (31.5010, 74.3220),
    "Iqbal Town": (31.5070, 74.2880),
    "DHA": (31.4740, 74.4050),
    "Shadman": (31.5400, 74.3350),
    "Township": (31.4500, 74.3050),
}
