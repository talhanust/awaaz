"""Database access (Supabase Postgres, or any Postgres). Uses the schema in db/schema.sql."""
from __future__ import annotations

import uuid
from contextlib import contextmanager

import psycopg
import requests
from psycopg.rows import dict_row

from core.config import CITY_CODE, MATCH_MAX_CANDIDATES, MATCH_RADIUS_M, MATCH_WINDOW_DAYS, secret


class DBError(Exception):
    pass


def db_configured() -> bool:
    return bool(secret("DATABASE_URL"))


@contextmanager
def connect():
    url = secret("DATABASE_URL")
    if not url:
        raise DBError("DATABASE_URL is not set")
    try:
        # prepare_threshold=None keeps this working with Supabase's connection pooler.
        conn = psycopg.connect(url, row_factory=dict_row, prepare_threshold=None, connect_timeout=10)
    except Exception as e:
        raise DBError(f"Could not connect to the database: {e}") from e
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


# Great-circle distance in metres, so the app needs no database extensions.
DIST_SQL = """6371000 * 2 * asin(sqrt(
    power(sin(radians(i.lat - %(lat)s) / 2), 2) +
    cos(radians(%(lat)s)) * cos(radians(i.lat)) * power(sin(radians(i.lng - %(lng)s) / 2), 2)))"""

PRIORITY_SQL = """i.report_count * (case i.severity when 'urgent' then 5 when 'high' then 3
    when 'medium' then 2 else 1 end)"""


# ---------------------------------------------------------------- photos
def save_photo(data: bytes, mime: str) -> tuple[str | None, bytes | None]:
    """Upload to Supabase Storage when configured; otherwise keep the bytes in the database."""
    url, key = secret("SUPABASE_URL"), secret("SUPABASE_KEY")
    if url and key:
        ext = "png" if "png" in mime else "jpg"
        path = f"reports/{uuid.uuid4().hex}.{ext}"
        try:
            r = requests.post(
                f"{url.rstrip('/')}/storage/v1/object/photos/{path}",
                headers={"Authorization": f"Bearer {key}", "apikey": key, "Content-Type": mime, "x-upsert": "true"},
                data=data,
                timeout=20,
            )
            if r.ok:
                return f"{url.rstrip('/')}/storage/v1/object/public/photos/{path}", None
        except requests.RequestException:
            pass
    return None, data


# ---------------------------------------------------------------- matching
def find_candidates(category: str, lat: float, lng: float, radius_m: float = MATCH_RADIUS_M) -> list[dict]:
    sql = f"""
        select * from (
            select i.issue_id, i.summary_en, i.report_count, i.first_reported_at, i.area, i.status,
                   {DIST_SQL} as dist
            from issues i
            where i.status <> 'resolved' and i.category = %(cat)s
              and i.first_reported_at > now() - make_interval(days => %(days)s)
        ) t where dist <= %(r)s order by dist limit %(n)s"""
    with connect() as c:
        return c.execute(sql, {"cat": category, "lat": lat, "lng": lng, "r": radius_m,
                               "days": MATCH_WINDOW_DAYS, "n": MATCH_MAX_CANDIDATES}).fetchall()


# ---------------------------------------------------------------- writes
def _insert_report(c, issue_id: str, r: dict) -> str:
    report_id = str(uuid.uuid4())
    c.execute(
        """insert into reports (report_id, issue_id, description, language, photo_url, photo_data, photo_mime,
                                lat, lng, session_hash)
           values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
        (report_id, issue_id, r["description"], r.get("language"), r.get("photo_url"), r.get("photo_data"),
         r.get("photo_mime"), r["lat"], r["lng"], r.get("session_hash")),
    )
    return report_id


def create_issue(issue: dict, report: dict) -> str:
    with connect() as c:
        n = c.execute("select nextval('issue_seq') as n").fetchone()["n"]
        issue_id = f"AWZ-{CITY_CODE}-{int(n):05d}"
        c.execute(
            """insert into issues (issue_id, category, severity, authority_id, status, summary_en, area, lat, lng,
                                   report_count, first_reported_at, updated_at)
               values (%s, %s, %s, %s, 'filed', %s, %s, %s, %s, 1, now(), now())""",
            (issue_id, issue["category"], issue["severity"], issue["authority_id"], issue["summary_en"],
             issue["area"], report["lat"], report["lng"]),
        )
        _insert_report(c, issue_id, report)
        c.execute(
            "insert into status_events (issue_id, from_status, to_status, changed_by) values (%s, null, 'filed', 'citizen')",
            (issue_id,),
        )
    return issue_id


def add_report(issue_id: str, report: dict) -> int:
    """Attach a report and bump report_count in one transaction (atomic join)."""
    with connect() as c:
        _insert_report(c, issue_id, report)
        row = c.execute(
            "update issues set report_count = report_count + 1, updated_at = now() where issue_id = %s returning report_count",
            (issue_id,),
        ).fetchone()
    return int(row["report_count"])


def set_status(issue_id: str, new_status: str, changed_by: str = "officer") -> None:
    with connect() as c:
        row = c.execute("select status from issues where issue_id = %s for update", (issue_id,)).fetchone()
        if not row or row["status"] == new_status:
            return
        c.execute("update issues set status = %s, updated_at = now() where issue_id = %s", (new_status, issue_id))
        c.execute(
            "insert into status_events (issue_id, from_status, to_status, changed_by) values (%s, %s, %s, %s)",
            (issue_id, row["status"], new_status, changed_by),
        )


# ---------------------------------------------------------------- reads
def get_issue(issue_id: str) -> dict | None:
    with connect() as c:
        return c.execute(
            """select i.*, a.name as authority_name from issues i
               join authorities a on a.authority_id = i.authority_id where upper(i.issue_id) = upper(%s)""",
            (issue_id.strip(),),
        ).fetchone()


def get_events(issue_id: str) -> list[dict]:
    with connect() as c:
        return c.execute(
            "select * from status_events where issue_id = %s order by changed_at, event_id", (issue_id,)
        ).fetchall()


def get_reports(issue_id: str) -> list[dict]:
    with connect() as c:
        return c.execute("select * from reports where issue_id = %s order by created_at desc", (issue_id,)).fetchall()


def first_photo(issue_id: str) -> dict | None:
    with connect() as c:
        return c.execute(
            """select photo_url, photo_data from reports where issue_id = %s
               and (photo_url is not null or photo_data is not null) order by created_at limit 1""",
            (issue_id,),
        ).fetchone()


def list_issues(authority: str | None = None, status: str | None = None, category: str | None = None) -> list[dict]:
    where, params = [], {}
    if authority:
        where.append("i.authority_id = %(a)s")
        params["a"] = authority
    if status:
        where.append("i.status = %(s)s")
        params["s"] = status
    if category:
        where.append("i.category = %(c)s")
        params["c"] = category
    clause = ("where " + " and ".join(where)) if where else ""
    sql = f"""select i.*, {PRIORITY_SQL} as priority,
                     extract(day from now() - i.first_reported_at)::int as age_days
              from issues i {clause}
              order by (i.status = 'resolved'), priority desc, i.first_reported_at asc"""
    with connect() as c:
        return c.execute(sql, params).fetchall()


def counters(authority: str | None = None) -> dict:
    clause = "where authority_id = %(a)s" if authority else ""
    with connect() as c:
        return c.execute(
            f"""select
                  count(*) filter (where status in ('filed', 'acknowledged')) as open,
                  count(*) filter (where status = 'in_progress') as in_progress,
                  count(*) filter (where status = 'resolved' and updated_at > now() - interval '7 days') as resolved_7d,
                  coalesce(round(avg(report_count)::numeric, 2), 0) as dedup_ratio
                from issues {clause}""",
            {"a": authority},
        ).fetchone()
