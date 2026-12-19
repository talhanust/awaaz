"""The two AI agents (Classifier and Matcher) on the free Google Gemini API.

Every output is JSON, validated with Pydantic. An invalid output is retried once;
a second failure raises AIError so the page can switch to its manual fallback.
"""
from __future__ import annotations

import json

import streamlit as st

from core.config import secret
from core.schemas import Classification, MatchResult

DEFAULT_MODELS = ["gemini-flash-latest", "gemini-3.5-flash", "gemini-2.5-flash", "gemini-flash-lite-latest"]


class AIError(Exception):
    """The AI could not produce a valid answer (no key, limit reached, bad output, network)."""


@st.cache_resource(show_spinner=False)
def _client(api_key: str):
    from google import genai

    return genai.Client(api_key=api_key)


def ai_configured() -> bool:
    return bool(secret("GEMINI_API_KEY"))


def _models() -> list[str]:
    chosen = secret("GEMINI_MODEL")
    working = st.session_state.get("_gemini_model")
    order = [m for m in [working, chosen] if m] + DEFAULT_MODELS
    return list(dict.fromkeys(order))


def _generate(system: str, prompt: str, schema) -> str:
    key = secret("GEMINI_API_KEY")
    if not key:
        raise AIError("GEMINI_API_KEY is not set")
    from google.genai import types

    client = _client(key)
    config = types.GenerateContentConfig(
        system_instruction=system,
        temperature=0,
        response_mime_type="application/json",
        response_schema=schema,
    )
    last_error: Exception | None = None
    for model in _models():
        try:
            response = client.models.generate_content(model=model, contents=prompt, config=config)
            st.session_state["_gemini_model"] = model
            return response.text or ""
        except Exception as e:  # try the next model only when this one doesn't exist
            msg = str(e)
            last_error = e
            if "404" in msg or "NOT_FOUND" in msg or "not found" in msg.lower():
                continue
            if "429" in msg or "RESOURCE_EXHAUSTED" in msg:
                raise AIError("Free-tier limit reached. Try again in a minute.") from e
            raise AIError(msg[:200]) from e
    raise AIError(f"No Gemini model available: {last_error}")


def _call(system: str, prompt: str, schema):
    error: Exception | None = None
    for _ in range(2):  # one retry
        try:
            text = _generate(system, prompt, schema)
            return schema.model_validate_json(text)
        except AIError as e:
            # Limits and missing keys won't fix themselves on an immediate retry.
            if "limit" in str(e).lower() or "not set" in str(e):
                raise
            error = e
        except Exception as e:  # invalid JSON or schema mismatch
            error = e
    raise AIError(str(error)[:200])


# ---------------------------------------------------------------- Classifier
CLASSIFIER_SYSTEM = """You classify civic complaints from Lahore, Pakistan.
Input may be English, Roman Urdu, Urdu script or a mix.
Pick exactly one category and one severity.

Categories: roads (potholes, broken roads, encroachment), water (no supply, dirty water, leaking pipes),
sewage (overflowing gutters, blocked drains, standing sewage), electricity (outages, wires, transformers),
streetlights (lights not working), waste (garbage not collected, dumping), other.

Severity: urgent = immediate danger to life (live wire, open manhole, gas smell, sewage or flood entering homes);
high = serious disruption or injury risk; medium = ongoing inconvenience; low = cosmetic or minor.

summary_en: one neutral English sentence, max 120 characters, no personal names, no accusations.
language: en, ur (Urdu script), ur-Latn (Roman Urdu) or mixed.
confidence: 0 to 1, how sure you are of the category.
Return JSON only.

Examples:
"gali mein gutter ubal raha hai, bachay school nahi ja sakte" -> sewage, high, ur-Latn
"bijli ki taar sarak par giri hui hai" -> electricity, urgent, ur-Latn
"Huge pothole on the main boulevard near the park, two bikes fell yesterday" -> roads, high, en
"3 din se pani nahi aa raha" -> water, high, ur-Latn
"Street light outside house 45 not working for a week" -> streetlights, medium, en
"kachra 10 din se nahi uthaya, smell bohat hai" -> waste, medium, ur-Latn
"""


def classify(description: str, area: str) -> Classification:
    prompt = f"Area: {area or 'unknown'}, Lahore\nComplaint: {description}"
    return _call(CLASSIFIER_SYSTEM, prompt, Classification)


# ---------------------------------------------------------------- Matcher
MATCHER_SYSTEM = """You decide whether a new civic complaint describes the SAME physical problem
as one of the candidate Issues already reported nearby.
Same category and nearby is not enough: the description must point to the same object or spot
(the same pothole, the same blocked drain, the same broken light).
If you are unsure, return null for match_issue_id.
reason: one short sentence, max 160 characters.
Return JSON only."""


def match(description: str, summary_en: str, candidates: list[dict]) -> MatchResult:
    rows = [
        {
            "issue_id": c["issue_id"],
            "summary_en": c["summary_en"],
            "distance_m": round(float(c["dist"])),
            "first_reported_at": str(c["first_reported_at"])[:10],
        }
        for c in candidates
    ]
    prompt = (
        f"New report: {description}\nNew report summary: {summary_en}\n"
        f"Candidates: {json.dumps(rows, ensure_ascii=False)}"
    )
    result = _call(MATCHER_SYSTEM, prompt, MatchResult)
    valid_ids = {c["issue_id"] for c in candidates}
    if result.match_issue_id and result.match_issue_id not in valid_ids:
        result.match_issue_id = None
    return result
