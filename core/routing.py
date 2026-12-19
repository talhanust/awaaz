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
    "open manhole", "manhole khula", "gutter khula", "gas leak", "gas ki boo", "gas smell",
    "ghar mein pani", "ghar mein gutter", "flood", "aag",
]


def authority_for(category: str) -> str:
    return ROUTING.get(category, "LDA")


def looks_urgent(text: str) -> bool:
    t = (text or "").lower()
    return any(k in t for k in URGENT_KEYWORDS)
