"""Generates db/seed.sql: 4 authorities, 40 Issues, 120 Reports, status events.

Run:  python db/make_seed.py
All dates are relative to now(), so the seed stays inside the 30-day matching window whenever you load it.
"""
import random
import uuid
from pathlib import Path

random.seed(42)

AREAS = {
    "Johar Town": (31.4697, 74.2728),
    "Model Town": (31.4835, 74.3260),
    "Gulberg": (31.5120, 74.3480),
}
ROUTING = {"roads": "LDA", "other": "LDA", "electricity": "LESCO", "streetlights": "LESCO",
           "water": "WASA-LHR", "sewage": "WASA-LHR", "waste": "LWMC"}

TEXTS = {
    "roads": [("Road is broken with deep cracks, cars getting damaged", "en"),
              ("sarak toot gayi hai, gaariyon ka nuqsan ho raha hai", "ur-Latn"),
              ("Pothole near the mosque, dangerous at night", "en")],
    "water": [("3 din se pani nahi aa raha", "ur-Latn"),
              ("Dirty water coming from taps since Monday", "en"),
              ("pipe leak ho raha hai, gali mein pani khara hai", "ur-Latn")],
    "sewage": [("gali mein gutter ubal raha hai", "ur-Latn"),
               ("Blocked drain, sewage standing on the street", "en"),
               ("nala band hai, badboo bohat hai", "ur-Latn")],
    "electricity": [("Transformer sparking near the park", "en"),
                    ("roz 6 ghante bijli band rehti hai", "ur-Latn"),
                    ("Loose wires hanging from the pole", "en")],
    "streetlights": [("Street lights not working for a week", "en"),
                     ("gali ki batti band hai, raat ko andhera hota hai", "ur-Latn")],
    "waste": [("kachra 10 din se nahi uthaya", "ur-Latn"),
              ("Garbage dumped in the empty plot, smell is very bad", "en"),
              ("container bhar gaya hai, kachra sarak par hai", "ur-Latn")],
    "other": [("Stray dogs near the school gate", "en"),
              ("park ki deewar gir gayi hai", "ur-Latn")],
}
SUMMARIES = {
    "roads": "Broken road with deep cracks in {a}",
    "water": "No or dirty water supply reported in {a}",
    "sewage": "Overflowing sewage and blocked drain in {a}",
    "electricity": "Electrical fault or long outages in {a}",
    "streetlights": "Streetlights not working in {a}",
    "waste": "Garbage not collected in {a}",
    "other": "Public facility problem reported in {a}",
}


def q(s):
    return "null" if s is None else "'" + str(s).replace("'", "''") + "'"


def ago(hours):
    return f"now() - interval '{round(hours, 2)} hours'"


issues, reports, events = [], [], []


def add_issue(num, category, severity, status, area, lat, lng, count, age_h, summary, texts=None):
    iid = f"AWZ-LHR-{num:05d}"
    issues.append((iid, category, severity, ROUTING[category], status, summary, area, lat, lng, count, age_h))
    # status history spread over the issue's life
    steps = ["filed", "acknowledged", "in_progress", "resolved"]
    upto = steps.index(status)
    times = sorted([age_h] + [random.uniform(1, age_h * 0.9) for _ in range(upto)], reverse=True)
    prev = None
    for s, t in zip(steps[: upto + 1], times):
        events.append((iid, prev, s, t, "citizen" if s == "filed" else "officer"))
        prev = s
    for k in range(count):
        if texts:
            text, lang = texts[k % len(texts)]
        else:
            text, lang = random.choice(TEXTS[category])
        h = age_h if k == 0 else random.uniform(0.5, age_h)
        reports.append((iid, text, lang, lat + random.uniform(-0.0004, 0.0004), lng + random.uniform(-0.0004, 0.0004), h))
    return iid


# --- Demo Issue: rank 3 in the LDA queue before the live report (priority 12 x 3 = 36)
demo_texts = [
    ("Big pothole on the main road in Block G, bikes keep falling", "en"),
    ("block G mein bara gaddha hai, bike wale gir rahe hain", "ur-Latn"),
    ("Johar Town G block road par khatarnak gaddha", "ur-Latn"),
    ("Deep pothole near Block G roundabout, two accidents this week", "en"),
]
add_issue(231, "roads", "high", "filed", "Johar Town", 31.4690, 74.2780, 12, 6 * 24,
          "Large pothole on the main road in Johar Town Block G causing bike accidents", demo_texts)
# --- Two LDA Issues ranked above it (38 and 37), below it once it reaches 13 reports (39)
add_issue(205, "roads", "medium", "acknowledged", "Model Town", 31.4850, 74.3255, 19, 12 * 24,
          "Broken road surface along the Model Town link road")
add_issue(212, "other", "low", "filed", "Gulberg", 31.5135, 74.3470, 37, 20 * 24,
          "Stalls blocking the footpath on Gulberg main market road")

# --- 37 more Issues: 15 with 2 reports, 22 with 1 report (52 reports) -> 120 reports in total
counts = [2] * 15 + [1] * 22
random.shuffle(counts)
nums = [n for n in range(201, 241) if n not in (205, 212, 231)]
cats = ["water", "sewage", "electricity", "streetlights", "waste", "roads", "other"]
demo = (31.4690, 74.2780)
for num, count in zip(nums, counts):
    cat = random.choice(cats)
    area = random.choice(list(AREAS))
    while True:
        lat = AREAS[area][0] + random.uniform(-0.012, 0.012)
        lng = AREAS[area][1] + random.uniform(-0.012, 0.012)
        far = abs(lat - demo[0]) > 0.004 or abs(lng - demo[1]) > 0.004  # keep clear of the demo spot
        if far:
            break
    sev = random.choices(["low", "medium", "high", "urgent"], [3, 5, 3, 1])[0]
    status = random.choices(["filed", "acknowledged", "in_progress", "resolved"], [4, 3, 2, 3])[0]
    age = random.uniform(1, 28) * 24
    add_issue(num, cat, sev, status, area, round(lat, 6), round(lng, 6), count, age, SUMMARIES[cat].format(a=area))

out = ["-- Generated by db/make_seed.py. Run after db/schema.sql.", "begin;"]
out.append("""insert into authorities (authority_id, name, categories) values
  ('LDA', 'Lahore Development Authority', array['roads','other']),
  ('LESCO', 'Lahore Electric Supply Company', array['electricity','streetlights']),
  ('WASA-LHR', 'Water and Sanitation Agency, Lahore', array['water','sewage']),
  ('LWMC', 'Lahore Waste Management Company', array['waste']);""")
for (iid, cat, sev, auth, status, summ, area, lat, lng, count, age) in issues:
    last = min([t for (i, _, _, t, _) in events if i == iid])
    out.append(
        f"insert into issues (issue_id, category, severity, authority_id, status, summary_en, area, lat, lng, report_count, "
        f"first_reported_at, updated_at) values ({q(iid)}, {q(cat)}, {q(sev)}, {q(auth)}, {q(status)}, {q(summ)}, {q(area)}, "
        f"{lat}, {lng}, {count}, {ago(age)}, {ago(last)});"
    )
for (iid, text, lang, lat, lng, h) in reports:
    out.append(
        f"insert into reports (report_id, issue_id, description, language, lat, lng, created_at, session_hash) values "
        f"({q(uuid.UUID(int=random.getrandbits(128)))}, {q(iid)}, {q(text)}, {q(lang)}, {lat:.6f}, {lng:.6f}, {ago(h)}, 'seed');"
    )
for (iid, frm, to, t, by) in events:
    out.append(
        f"insert into status_events (issue_id, from_status, to_status, changed_at, changed_by) values "
        f"({q(iid)}, {q(frm)}, {q(to)}, {ago(t)}, {q(by)});"
    )
out.append("commit;")
Path(__file__).with_name("seed.sql").write_text("\n".join(out) + "\n", encoding="utf-8")
print(f"Wrote seed.sql: {len(issues)} issues, {len(reports)} reports, {len(events)} status events")
