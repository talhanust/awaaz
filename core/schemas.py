"""Schemas every AI output is validated against (FR-2.1, Matcher contract)."""
from typing import Literal, Optional

from pydantic import BaseModel, field_validator


class Classification(BaseModel):
    category: Literal["roads", "water", "sewage", "electricity", "streetlights", "waste", "other"]
    severity: Literal["low", "medium", "high", "urgent"]
    summary_en: str
    language: Literal["en", "ur", "ur-Latn", "mixed"]
    confidence: float

    @field_validator("summary_en")
    @classmethod
    def _short_summary(cls, v: str) -> str:
        v = " ".join(v.split())
        return v if len(v) <= 120 else v[:117].rstrip() + "..."

    @field_validator("confidence")
    @classmethod
    def _clamp(cls, v: float) -> float:
        return max(0.0, min(1.0, float(v)))


class MatchResult(BaseModel):
    match_issue_id: Optional[str] = None
    reason: str

    @field_validator("match_issue_id")
    @classmethod
    def _blank_is_none(cls, v):
        if v is None:
            return None
        v = v.strip()
        return None if v.lower() in ("", "null", "none") else v.upper()

    @field_validator("reason")
    @classmethod
    def _short_reason(cls, v: str) -> str:
        return v[:160]
