"""Categories, routing table, severity weights and status labels (FR-2.2, FR-6.4)."""

CATEGORIES = ["roads", "water", "sewage", "electricity", "streetlights", "waste", "other"]

CATEGORY_LABELS = {
    "roads": "Roads",
    "water": "Water supply",
    "sewage": "Sewage / drainage",
    "electricity": "Electricity",
    "streetlights": "Streetlights",
    "waste": "Garbage / waste",
    "other": "Other",
}

ROUTING = {
    "roads": "LDA",
    "other": "LDA",
    "electricity": "LESCO",
    "streetlights": "LESCO",
    "water": "WASA-LHR",
    "sewage": "WASA-LHR",
    "waste": "LWMC",
}

AUTHORITY_NAMES = {
    "LDA": "Lahore Development Authority",
    "LESCO": "Lahore Electric Supply Company",
    "WASA-LHR": "Water and Sanitation Agency, Lahore",
    "LWMC": "Lahore Waste Management Company",
}
AUTHORITIES = list(AUTHORITY_NAMES)

SEVERITIES = ["low", "medium", "high", "urgent"]
SEVERITY_WEIGHT = {"low": 1, "medium": 2, "high": 3, "urgent": 5}
SEVERITY_COLOR = {"low": "gray", "medium": "blue", "high": "orange", "urgent": "red"}

STATUSES = ["filed", "acknowledged", "in_progress", "resolved"]
STATUS_LABELS = {
    "filed": "Filed",
    "acknowledged": "Acknowledged",
    "in_progress": "In progress",
    "resolved": "Resolved",
}
STATUS_COLOR = {  # Filed grey, Acknowledged blue, In progress amber, Resolved green
    "filed": "#6b7280",
    "acknowledged": "#2563eb",
    "in_progress": "#d97706",
    "resolved": "#16a34a",
}

URGENT_KEYWORDS = [
    "live wire", "naked wire", "taar", "current lag", "karant", "electrocut",
    "open manhole", "manhole khula", "gutter khula", "gas leak", "gas ki boo", "gas smell", "smell of gas", " gas ", "gas ka",
    "ghar mein pani", "ghar mein gutter", "flood", "aag",
]


def authority_for(category: str) -> str:
    return ROUTING.get(category, "LDA")


def looks_urgent(text: str) -> bool:
    t = (text or "").lower()
    return any(k in t for k in URGENT_KEYWORDS)


# ---------------------------------------------------------------- fallback rules (used when the AI is unavailable)
# Checked in this order; the first category with a matching keyword wins.
KEYWORD_RULES = [
    ("streetlights", ["street light", "streetlight", "batti", "khamba", "light pole", "lamp post"]),
    ("sewage", ["gutter", "sewer", "sewage", "nala", "naala", "drain", "naali", "ubal", "manhole"]),
    ("electricity", ["bijli", "transformer", "wire", "taar", "electric", "power", "load shedding", "loadshedding",
                     "current", "light nahi", "lights off", "outage"]),
    ("water", ["pani nahi", "pani", "water", "pipe", "tap", "nalka", "supply"]),
    ("waste", ["kachra", "kachra", "garbage", "waste", "trash", "koora", "kooda", "container", "dump", "rubbish"]),
    ("roads", ["gaddha", "gadha", "pothole", "road", "sarak", "sadak", "toot", "broken street", "speed breaker"]),
]
HIGH_WORDS = ["accident", "gir ", "girr", "injur", "khatarnak", "dangerous", "bachay", "children", "3 din", "4 din",
              "5 din", "week", "hafta", "hafte", "bimar", "sick", "school"]
ROMAN_URDU_WORDS = [" hai", " nahi", " mein", " ka ", " ki ", " ke ", " raha", " rahi", " gaya", " gayi", " bohat",
                    " se ", " ko "]


def fallback_classify(text: str) -> dict:
    t = " " + (text or "").lower() + " "
    category = next((cat for cat, words in KEYWORD_RULES if any(w in t for w in words)), "other")
    if looks_urgent(t):
        severity = "urgent"
    elif any(w in t for w in HIGH_WORDS):
        severity = "high"
    else:
        severity = "medium"
    if any("\u0600" <= ch <= "\u06ff" for ch in text):
        language = "ur"
    elif sum(w in t for w in ROMAN_URDU_WORDS) >= 1:
        language = "ur-Latn" if not any(w in t for w in [" the ", " is ", " and ", " not "]) else "mixed"
    else:
        language = "en"
    clean = " ".join((text or "").split())
    summary = clean if len(clean) <= 120 else clean[:117].rstrip() + "..."
    return dict(category=category, severity=severity, summary_en=summary, language=language,
                confidence=0.5 if category != "other" else 0.3)
