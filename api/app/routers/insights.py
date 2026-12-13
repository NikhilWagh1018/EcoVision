"""Public analytics and open-data downloads. Read-only, no login. Never exposes photos, reporters or exact times."""
import csv
import io
import logging
from datetime import date, timedelta

from fastapi import APIRouter, Depends
from fastapi.responses import Response
from sqlalchemy import text
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.orm import Session

from ..db import get_db

log = logging.getLogger("insights")
router = APIRouter(prefix="/api/v1/public", tags=["insights"])

DAYS_OPEN = "EXTRACT(EPOCH FROM (COALESCE(s.last_cleaned_at, now()) - s.first_reported_at)) / 86400"


def rows(db: Session, sql: str, **p):
    return [dict(r) for r in db.execute(text(sql), p).mappings().all()]


def _type_breakdown(db: Session):
    try:
        return {
            "waste_type": rows(db, "SELECT waste_type AS key, count(*) AS n FROM reports "
                                   "WHERE kind = 'before' AND waste_type IS NOT NULL GROUP BY 1 ORDER BY n DESC"),
            "complaint_type": rows(db, "SELECT complaint_type AS key, count(*) AS n FROM reports "
                                       "WHERE kind = 'before' AND complaint_type IS NOT NULL GROUP BY 1 ORDER BY n DESC"),
        }
    except ProgrammingError:  # migration 005 not run yet
        db.rollback()
        return {"waste_type": [], "complaint_type": []}


def _streak(days: set[date], today: date) -> int:
    """Days in a row, up to today (or yesterday if nothing is cleared yet today), with at least one verified cleanup."""
    d = today if today in days else today - timedelta(days=1)
    n = 0
    while d in days:
        n += 1
        d -= timedelta(days=1)
    return n


DAILY_DAYS = 365


def _daily(db: Session):
    """One row per day (India time) for the last year: spots reported, spots cleared, and how many were open at the end of that day.

    Open-at-the-end-of-day is rebuilt from first_reported_at and last_cleaned_at, so a spot that was cleaned and then reopened
    counts as open from its first report. Good enough for a trend line; the totals above come from live statuses.
    """
    day = "(({col}) AT TIME ZONE 'Asia/Kolkata')::date"
    first, last = day.format(col="s.first_reported_at"), day.format(col="s.last_cleaned_at")
    return rows(db, f"""
        WITH today AS (SELECT (now() AT TIME ZONE 'Asia/Kolkata')::date AS t),
             days AS (SELECT generate_series(t - {DAILY_DAYS - 1}, t, interval '1 day')::date AS d FROM today),
             live AS (SELECT * FROM spots WHERE status <> 'removed')
        SELECT days.d AS day,
               (SELECT count(*) FROM live s WHERE {first} = days.d) AS filed,
               (SELECT count(*) FROM live s WHERE s.last_cleaned_at IS NOT NULL AND {last} = days.d) AS cleared,
               (SELECT count(*) FROM live s WHERE {first} <= days.d
                   AND (s.status <> 'cleaned' OR s.last_cleaned_at IS NULL OR {last} > days.d)) AS open
        FROM days ORDER BY days.d""")


@router.get("/analytics")
def analytics(db: Session = Depends(get_db)):
    totals = rows(db, f"""
        SELECT count(*) AS total,
               count(*) FILTER (WHERE s.status <> 'cleaned') AS open,
               count(*) FILTER (WHERE s.status = 'cleaned') AS cleared,
               round(avg({DAYS_OPEN}) FILTER (WHERE s.status <> 'cleaned')::numeric, 1) AS avg_days_open,
               round(avg({DAYS_OPEN}) FILTER (WHERE s.status = 'cleaned' AND s.last_cleaned_at IS NOT NULL)::numeric, 1) AS avg_days_to_clear,
               max({DAYS_OPEN}) FILTER (WHERE s.status <> 'cleaned')::int AS oldest_open_days
        FROM (SELECT * FROM spots WHERE status <> 'removed') s""")[0]

    compare = rows(db, """
        SELECT
          count(*) FILTER (WHERE first_reported_at >= now() - interval '30 days') AS new_30,
          count(*) FILTER (WHERE first_reported_at >= now() - interval '60 days' AND first_reported_at < now() - interval '30 days') AS new_prev_30,
          count(*) FILTER (WHERE last_cleaned_at >= now() - interval '30 days') AS cleared_30,
          count(*) FILTER (WHERE last_cleaned_at >= now() - interval '60 days' AND last_cleaned_at < now() - interval '30 days') AS cleared_prev_30
        FROM (SELECT * FROM spots WHERE status <> 'removed') live""")[0]

    weekly = rows(db, """
        WITH w AS (SELECT generate_series(date_trunc('week', now()) - interval '11 weeks', date_trunc('week', now()), '1 week') AS wk)
        SELECT w.wk::date AS week,
               (SELECT count(*) FROM (SELECT * FROM spots WHERE status <> 'removed') s WHERE date_trunc('week', s.first_reported_at) = w.wk) AS reported,
               (SELECT count(*) FROM (SELECT * FROM spots WHERE status <> 'removed') s WHERE date_trunc('week', s.last_cleaned_at) = w.wk) AS cleared
        FROM w ORDER BY w.wk""")

    ageing = rows(db, """
        SELECT count(*) FILTER (WHERE age < 7) AS under_week,
               count(*) FILTER (WHERE age >= 7 AND age < 30) AS one_to_four_weeks,
               count(*) FILTER (WHERE age >= 30 AND age < 90) AS one_to_three_months,
               count(*) FILTER (WHERE age >= 90) AS over_three_months
        FROM (SELECT EXTRACT(EPOCH FROM (now() - first_reported_at)) / 86400 AS age FROM spots WHERE status NOT IN ('cleaned', 'removed')) a""")[0]

    ward_sql = f"""
        SELECT w.id, w.name,
               count(s.id) FILTER (WHERE s.status <> 'cleaned') AS open,
               count(s.id) FILTER (WHERE s.status = 'cleaned') AS cleared,
               round(avg({DAYS_OPEN}) FILTER (WHERE s.status <> 'cleaned')::numeric, 1) AS avg_days_open
        FROM wards w JOIN (SELECT * FROM spots WHERE status <> 'removed') s ON s.ward_id = w.id GROUP BY w.id, w.name"""
    worst = rows(db, f"SELECT * FROM ({ward_sql}) x WHERE open > 0 ORDER BY open DESC, avg_days_open DESC NULLS LAST LIMIT 10")
    cleanest = rows(db, f"""SELECT *, round(100.0 * cleared / NULLIF(open + cleared, 0), 0) AS cleared_pct
                            FROM ({ward_sql}) x WHERE open + cleared > 0
                            ORDER BY cleared_pct DESC, open ASC, cleared DESC LIMIT 10""")

    stale = rows(db, f"""
        SELECT s.id, w.name AS ward, ({DAYS_OPEN})::int AS days_open
        FROM (SELECT * FROM spots WHERE status <> 'removed') s LEFT JOIN wards w ON w.id = s.ward_id
        WHERE s.status <> 'cleaned' ORDER BY s.first_reported_at LIMIT 10""")

    repeat = rows(db, f"""
        SELECT s.id, w.name AS ward, count(r.id) AS times_reported, ({DAYS_OPEN})::int AS days_since_first
        FROM (SELECT * FROM spots WHERE status <> 'removed') s JOIN reports r ON r.spot_id = s.id AND r.kind = 'before'
        LEFT JOIN wards w ON w.id = s.ward_id
        GROUP BY s.id, w.name, s.first_reported_at, s.last_cleaned_at HAVING count(r.id) >= 2
        ORDER BY times_reported DESC, s.id LIMIT 10""")

    fastest = rows(db, f"""
        SELECT s.id, w.name AS ward, round(({DAYS_OPEN})::numeric, 1) AS days_to_clear
        FROM (SELECT * FROM spots WHERE status <> 'removed') s LEFT JOIN wards w ON w.id = s.ward_id
        WHERE s.status = 'cleaned' AND s.last_cleaned_at >= now() - interval '30 days'
        ORDER BY s.last_cleaned_at - s.first_reported_at LIMIT 5""")

    clean_days = {r["d"] for r in rows(db, "SELECT DISTINCT (last_cleaned_at AT TIME ZONE 'Asia/Kolkata')::date AS d FROM spots WHERE last_cleaned_at IS NOT NULL AND status <> 'removed'")}
    today_ist = db.execute(text("SELECT (now() AT TIME ZONE 'Asia/Kolkata')::date")).scalar_one()
    latest = db.execute(text("SELECT max(received_at) FROM reports")).scalar_one()

    return {
        "totals": totals, "period_compare": compare, "weekly": weekly, "ageing": ageing,
        "worst_wards": worst, "cleanest_wards": cleanest, "stale_backlog": stale,
        "repeat_hotspots": repeat, "fastest_fixes": fastest, "types": _type_breakdown(db),
        "city_streak_days": _streak(clean_days, today_ist),
        "daily": _daily(db),
        "latest_report_at": latest.isoformat() if latest else None,
    }


def _csv(name: str, header: list[str], data: list[list]) -> Response:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(header)
    w.writerows(data)
    return Response(buf.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{name}"', "Cache-Control": "public, max-age=300"})


@router.get("/export/wards.csv")
def export_wards(db: Session = Depends(get_db)):
    data = rows(db, f"""
        SELECT w.id, w.name, count(s.id) FILTER (WHERE s.status <> 'cleaned') AS open,
               count(s.id) FILTER (WHERE s.status = 'cleaned') AS cleared, count(s.id) AS total,
               round(avg({DAYS_OPEN}) FILTER (WHERE s.status <> 'cleaned')::numeric, 1) AS avg_days_open
        FROM wards w LEFT JOIN (SELECT * FROM spots WHERE status <> 'removed') s ON s.ward_id = w.id GROUP BY w.id, w.name ORDER BY w.id""")
    return _csv("ecovision-pune-wards.csv", ["ward_id", "ward", "open", "cleared", "total", "avg_days_open"],
                [[d["id"], d["name"], d["open"], d["cleared"], d["total"], d["avg_days_open"]] for d in data])


@router.get("/export/spots.csv")
def export_spots(db: Session = Depends(get_db)):
    """One row per spot. Location rounded to about 11 m, dates without times. No photos, no reporter."""
    base = f"""
        SELECT s.id, round(ST_Y(s.location)::numeric, 4) AS lat, round(ST_X(s.location)::numeric, 4) AS lon,
               w.name AS ward, s.status, s.first_reported_at::date AS reported_on, s.last_cleaned_at::date AS cleared_on,
               round(({DAYS_OPEN})::numeric, 0) AS days_open,
               (SELECT COALESCE(p.corrected_severity, p.severity) FROM reports r JOIN predictions p ON p.report_id = r.id
                 WHERE r.spot_id = s.id AND r.kind = 'before' ORDER BY r.captured_at DESC LIMIT 1) AS severity_ai
               {{extra}}
        FROM (SELECT * FROM spots WHERE status <> 'removed') s LEFT JOIN wards w ON w.id = s.ward_id ORDER BY s.id"""
    extra = """, (SELECT r.severity_user FROM reports r WHERE r.spot_id = s.id AND r.severity_user IS NOT NULL ORDER BY r.captured_at DESC LIMIT 1) AS severity_reported,
               (SELECT r.waste_type FROM reports r WHERE r.spot_id = s.id AND r.waste_type IS NOT NULL ORDER BY r.captured_at DESC LIMIT 1) AS waste_type,
               (SELECT r.complaint_type FROM reports r WHERE r.spot_id = s.id AND r.complaint_type IS NOT NULL ORDER BY r.captured_at DESC LIMIT 1) AS complaint_type"""
    try:
        data, cols = rows(db, base.format(extra=extra)), ["severity_reported", "waste_type", "complaint_type"]
    except ProgrammingError:
        db.rollback()
        data, cols = rows(db, base.format(extra="")), []
    header = ["spot_id", "lat", "lon", "ward", "status", "reported_on", "cleared_on", "days_open", "severity_ai"] + cols
    keys = ["id", "lat", "lon", "ward", "status", "reported_on", "cleared_on", "days_open", "severity_ai"] + cols
    return _csv("ecovision-pune-spots.csv", header, [[d[k] for k in keys] for d in data])
