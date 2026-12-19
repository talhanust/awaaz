# Awaaz

*Your complaint doesn't end when you file it. It ends when it's fixed.*

Awaaz turns scattered civic complaints into tracked, de-duplicated Issues. Citizens report a problem in English
or Roman Urdu, AI classifies and routes it to the right Lahore authority, duplicate reports are merged into one
Issue, and officers work a single prioritised queue.

**Built with:** Streamlit · Google Gemini API (free tier) · Supabase Postgres · Folium / OpenStreetMap

## Features

| | Feature |
|---|---|
| F1 | Report a problem with text, an optional photo and a map pin (or current location) |
| F2 | Classifier agent: category, severity, authority, English summary; Rescue 1122 banner for urgent cases |
| F3 | Matcher agent: finds the same problem within 150 m and asks "Add your voice?" |
| F4 | Reference ID receipt (AWZ-LHR-#####) |
| F5 | Track a complaint: status timeline, report count, approximate location |
| F6 | Authority dashboard: password, filters, counters, priority queue, map, status updates |

If Gemini is busy (503) or a model is missing, Awaaz automatically tries the next Flash model. If every model fails or
the free-tier limit is reached, keyword **fallback rules** classify the report and the citizen confirms the category,
so a report is never lost. **About and status → Test AI connection** shows which model answered and which models your key can use.

## Project structure

```
streamlit_app.py          # entry point and navigation
app_pages/report.py           # F1–F4
app_pages/track.py            # F5
app_pages/dashboard.py        # F6
app_pages/about.py
core/agents.py            # Gemini Classifier + Matcher, retries, fallbacks
core/schemas.py           # Pydantic schemas for AI output
core/db.py                # all database queries
core/routing.py           # categories, category -> authority table, severity weights
core/config.py            # settings and secrets
core/ui.py                # sidebar, phone tab bar, receipt stamp, QR code
assets/style.css          # design system: Inter type scale, spacing, colours, motion
assets/logo.svg           # Awaaz logo
db/schema.sql             # tables
db/seed.sql               # demo data (40 Issues, 120 Reports)
db/make_seed.py           # regenerates seed.sql
requirements.txt
.streamlit/config.toml
.streamlit/secrets.toml.example
```

---

## Deploy in 4 steps (about 20 minutes, all free)

### 1. Get a free Gemini API key
1. Go to <https://aistudio.google.com> and sign in with a Google account.
2. Click **Get API key → Create API key** and copy it. No credit card needed.

### 2. Create the database on Supabase
1. Sign up at <https://supabase.com> and click **New project**. Save the database password you choose.
2. Open **SQL Editor → New query**, paste all of `db/schema.sql` and click **Run**.
3. New query again, paste all of `db/seed.sql` and click **Run**.
4. Click **Connect** (top of the project page) and copy the **Session pooler** connection string (URI).
   Replace `[YOUR-PASSWORD]` with your database password. Use the pooler string, because the direct
   connection may need IPv6, which Streamlit Cloud doesn't provide.
5. Optional, for photos in Storage: **Storage → New bucket**, name it `photos`, make it **public**.
   Then copy the Project URL and the service-role (secret) key from **Project Settings → API**.

### 3. Put the code on GitHub
1. Create a new repository on <https://github.com/new> (public or private).
2. Click **uploading an existing file**, drag in **everything inside this folder**
   (including the `.streamlit` folder), and click **Commit changes**.
   Tip: on Windows/Mac, hidden folders like `.streamlit` may not show; enable "show hidden files" first.
   Never upload a real `secrets.toml`.

### 4. Deploy on Streamlit Community Cloud
1. Go to <https://share.streamlit.io>, sign in with GitHub, click **Create app → Deploy a public app from GitHub**.
2. Choose your repository, branch `main`, main file `streamlit_app.py`.
3. Click **Advanced settings**, pick Python 3.12, and paste your secrets:
   ```toml
   GEMINI_API_KEY = "your-gemini-key"
   DATABASE_URL = "postgresql://postgres.xxxx:YOUR-PASSWORD@aws-0-xx.pooler.supabase.com:5432/postgres"
   DASHBOARD_PASSWORD = "choose-a-password"
   # optional:
   APP_URL = "https://your-app.streamlit.app"         # used in the receipt QR code
   GITHUB_URL = "https://github.com/your-username/awaaz"  # button on the About page
   # SUPABASE_URL = "https://xxxx.supabase.co"
   # SUPABASE_KEY = "service-role-key"
   ```
4. Click **Deploy**. Your app gets a public link like `https://your-app.streamlit.app` to share with judges.

To change secrets later: app menu (⋮) → **Settings → Secrets**. The app restarts automatically.

---

## Run locally (optional)

```bash
pip install -r requirements.txt
cp .streamlit/secrets.toml.example .streamlit/secrets.toml   # then fill in the values
streamlit run streamlit_app.py
```

## Demo walkthrough (3 minutes)

1. **Report:** type `Johar Town block G mein bara gaddha hai, bike wale gir rahe hain`, add a photo,
   tap the map near Johar Town Block G (the seeded pothole is at 31.4690, 74.2780).
2. **Classify:** Roads · High · LDA with an English summary.
3. **Match:** "12 neighbours have already reported this. Add your voice?" → Yes. The count becomes 13.
4. **Receipt:** copy the ID, tap **Track this**.
5. **Dashboard:** sign in, filter LDA. AWZ-LHR-00231 has moved from rank 3 to rank 1. Mark it Acknowledged.
6. **Track:** refresh. Acknowledged now shows with its time.
7. **Urgent:** report `bijli ki taar sarak par giri hui hai` → Rescue 1122 banner, routed to LESCO.

**Reset the demo:** run `db/schema.sql` and then `db/seed.sql` again in the Supabase SQL Editor.

## Troubleshooting

| Problem | Fix |
|---|---|
| "The database is not connected yet" | Add `DATABASE_URL` in Secrets |
| "Could not connect to the database" | Use the **Session pooler** URI and check the password has no `[ ]` brackets left |
| "Gemini unavailable … used fallback rules" | Open **About and status → Test AI connection**. Check `GEMINI_API_KEY`; if it says 503 or 429, wait a minute |
| "Use my current location" does nothing | Allow location in the browser, or tap the map instead |
| Dashboard says password not set | Add `DASHBOARD_PASSWORD` in Secrets |

## Privacy

No names, phone numbers or emails are collected. Public pages show locations rounded to about 100 m and never
show who reported. Nothing is sent or posted on anyone's behalf. No personal data is sent to the AI.
