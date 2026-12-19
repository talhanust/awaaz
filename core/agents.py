"""The two AI agents (Classifier and Matcher) on the free Google Gemini API.

Every output is JSON, validated with Pydantic. If a model is missing or overloaded (404 / 503),
the next model is tried. An invalid output is retried once. If everything fails, AIError is raised
and the page uses fallback rules, so a report is never lost.
"""
from __future__ import annotations

import json
import time

import streamlit as st

from core.config import secret
from core.routing import fallback_classify
from core.schemas import Classification, MatchResult

DEFAULT_MODELS = [
    "gemini-flash-latest",
    "gemini-3.8-flash",
    "gemini-3.7-flash",
    "gemini-3.6-flash",
    "gemini-3.5-flash",
    "gemini-3-flash-preview",
    "gemini-2.5-flash",
    "gemini-flash-lite-latest",
    "gemini-3.1-flash-lite",
    "gemini-2.5-flash-lite",
]
REQUEST_TIMEOUT_MS = 12_000   # one Gemini call
TOTAL_BUDGET_S = 18           # all models together, per agent call
SKIP_TO_NEXT = ("timed out", "timeout", "Timeout", "ReadTimeout", "ConnectTimeout", "404", "NOT_FOUND", "not found", "503", "UNAVAILABLE", "overloaded", "high demand", "500", "INTERNAL")


class AIError(Exception):
    """The AI could not produce a valid answer (no key, limit reached, bad output, network)."""


@st.cache_resource(show_spinner=False)
def _client(api_key: str):
    from google import genai
    from google.genai import types

    return genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=REQUEST_TIMEOUT_MS))


def ai_configured() -> bool:
    return bool(secret("GEMINI_API_KEY"))


def current_model() -> str | None:
    return st.session_state.get("_gemini_model") or secret("GEMINI_MODEL")


def _models() -> list[str]:
    order = [st.session_state.get("_gemini_model"), secret("GEMINI_MODEL")] + DEFAULT_MODELS
    return list(dict.fromkeys(m for m in order if m))


def _short(e: Exception) -> str:
    msg = str(e)
    for marker in ("'message': '", '"message": "'):
        if marker in msg:
            msg = msg.split(marker, 1)[1].split("'" if marker.startswith("'") else '"', 1)[0]
            break
    code = next((c for c in ("429", "503", "500", "404", "403", "400") if c in str(e)), "")
    return f"Gemini {code}: {msg}".strip()[:220] if code else msg[:220]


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
    started = time.monotonic()
    for model in _models():
        if time.monotonic() - started > TOTAL_BUDGET_S:
            raise AIError("Gemini is busy right now (no model answered in time)")
        try:
            response = client.models.generate_content(model=model, contents=prompt, config=config)
            st.session_state["_gemini_model"] = model
            return response.text or ""
        except Exception as e:
            msg = str(e)
            last_error = e
            if any(s in msg for s in SKIP_TO_NEXT):  # missing or overloaded: try the next model
                if st.session_state.get("_gemini_model") == model:
                    st.session_state.pop("_gemini_model", None)
                continue
            if "429" in msg or "RESOURCE_EXHAUSTED" in msg:
                raise AIError("Gemini 429: free-tier limit reached. Try again in a minute.") from e
            raise AIError(_short(e)) from e
    raise AIError(_short(last_error) if last_error else "No Gemini model available")


def _call(system: str, prompt: str, schema):
    """One retry, but only for an invalid answer. Busy, missing or limited models go straight to the fallback."""
    error: Exception | None = None
    for _ in range(2):
        text = _generate(system, prompt, schema)  # raises AIError when no model answers
        try:
            return schema.model_validate_json(text)
        except Exception as e:  # invalid JSON or schema mismatch: ask once more
            error = e
    raise AIError(f"Gemini returned an invalid answer ({str(error)[:120]})")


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


def classify(description: str, area: str) -> tuple[Classification, str, str | None]:
    """Returns (classification, source, warning). source is the Gemini model name or 'fallback rules'."""
    prompt = f"Area: {area or 'unknown'}, Lahore\nComplaint: {description}"
    try:
        result = _call(CLASSIFIER_SYSTEM, prompt, Classification)
        return result, current_model() or "Gemini", None
    except AIError as e:
        return Classification(**fallback_classify(description)), "fallback rules", f"Gemini unavailable ({e})"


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


# ---------------------------------------------------------------- connection test (About page)
def available_models() -> list[str]:
    """Flash text models this key can call."""
    key = secret("GEMINI_API_KEY")
    if not key:
        return []
    names = []
    for m in _client(key).models.list():
        name = (getattr(m, "name", "") or "").replace("models/", "")
        actions = getattr(m, "supported_actions", None) or []
        if "flash" in name and (not actions or "generateContent" in actions):
            names.append(name)
    return sorted(set(names))


def test_connection() -> tuple[bool, str]:
    try:
        _call("Reply with JSON only.", "Return {\"match_issue_id\": null, \"reason\": \"ok\"}", MatchResult)
        return True, f"Gemini answered using {current_model()}"
    except AIError as e:
        return False, str(e)
