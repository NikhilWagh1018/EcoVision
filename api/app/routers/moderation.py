"""Moderator console API. Everything here needs the secret in MODERATOR_TOKEN, sent as 'Authorization: Bearer <token>'.
It decides two things a machine should not: cleanups the checks could not settle, and spots the public says are not garbage."""
import hmac
import os
from typing import Literal

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.orm import Session

from ..config import settings
from ..db import get_db
from ..storage import public_urls
from .reports import DEV_USER_ID, audit


def require_moderator(authorization: str | None = Header(None)) -> None:
    if not settings.moderator_token:
        raise HTTPException(503, "moderation is switched off (set MODERATOR_TOKEN)")
    given = (authorization or "").removeprefix("Bearer ").strip()
    if not hmac.compare_digest(given.encode(), settings.moderator_token.encode()):
        raise HTTPException(401, "wrong or missing moderator token")


router = APIRouter(prefix="/api/v1/mod", tags=["moderation"], dependencies=[Depends(require_moderator)])


def _urls(db: Session, paths: list[str]) -> dict[str, str]:
    hosted = public_urls(db, paths)
    return {p: hosted.get(p) or "/media/" + os.path.relpath(p, settings.storage_dir).replace(os.sep, "/") for p in paths}


@router.get("/check")
def check():
    """Lets the console test a token without loading anything."""
    return {"ok": True}


@router.get("/queue")
def queue(db: Session = Depends(get_db)):
    cleanups = [dict(r) for r in db.execute(text(
        """SELECT c.id, c.spot_id, c.created_at, c.gps_ok, c.time_ok, c.hash_ok, c.orb_ok, c.distance_m, c.orb_inliers,
                  w.name AS ward, rb.photo_path AS before_path, ra.photo_path AS after_path
           FROM cleanups c JOIN spots s ON s.id = c.spot_id LEFT JOIN wards w ON w.id = s.ward_id
           JOIN reports rb ON rb.id = c.before_report_id JOIN reports ra ON ra.id = c.after_report_id
           WHERE c.verdict = 'pending_review' ORDER BY c.created_at LIMIT 50""")).mappings().all()]
    try:
        disputed = [dict(r) for r in db.execute(text(
            """SELECT s.id, w.name AS ward, s.first_reported_at,
                      count(g.*) FILTER (WHERE g.kind = 'not_garbage') AS not_garbage_count,
                      COALESCE(json_agg(g.reason) FILTER (WHERE g.reason IS NOT NULL), '[]'::json) AS reasons,
                      (SELECT r.photo_path FROM reports r WHERE r.spot_id = s.id AND r.kind = 'before' ORDER BY r.captured_at DESC LIMIT 1) AS photo_path
               FROM spots s LEFT JOIN wards w ON w.id = s.ward_id LEFT JOIN spot_signals g ON g.spot_id = s.id
               WHERE s.status = 'disputed' GROUP BY s.id, w.name ORDER BY s.first_reported_at LIMIT 50""")).mappings().all()]
    except ProgrammingError:  # migration 006 not run: the reason column is missing
        db.rollback()
        disputed = [dict(r) | {"reasons": []} for r in db.execute(text(
            """SELECT s.id, w.name AS ward, s.first_reported_at,
                      (SELECT count(*) FROM spot_signals g WHERE g.spot_id = s.id AND g.kind = 'not_garbage') AS not_garbage_count,
                      (SELECT r.photo_path FROM reports r WHERE r.spot_id = s.id AND r.kind = 'before' ORDER BY r.captured_at DESC LIMIT 1) AS photo_path
               FROM spots s LEFT JOIN wards w ON w.id = s.ward_id WHERE s.status = 'disputed' ORDER BY s.first_reported_at LIMIT 50""")).mappings().all()]
    paths = [p for c in cleanups for p in (c["before_path"], c["after_path"])] + [d["photo_path"] for d in disputed if d["photo_path"]]
    urls = _urls(db, paths)
    for c in cleanups:
        c["before_url"], c["after_url"] = urls[c.pop("before_path")], urls[c.pop("after_path")]
    for d in disputed:
        d["photo_url"] = urls.get(d.pop("photo_path"))
    return {"cleanups": cleanups, "disputed": disputed}


class Decision(BaseModel):
    decision: Literal["approve", "reject"]
    note: str | None = Field(None, max_length=300)


@router.post("/cleanups/{cleanup_id}/decide")
def decide_cleanup(cleanup_id: int, body: Decision, db: Session = Depends(get_db)):
    row = db.execute(text("SELECT spot_id, verdict FROM cleanups WHERE id = :i FOR UPDATE"), {"i": cleanup_id}).mappings().first()
    if not row:
        raise HTTPException(404, "cleanup not found")
    if row["verdict"] != "pending_review":
        raise HTTPException(409, f"already decided ({row['verdict']})")
    verdict = "clean" if body.decision == "approve" else "rejected"
    note = (body.note or "").strip() or None
    try:
        db.execute(text("UPDATE cleanups SET verdict = :v, reviewed_at = now(), reviewer_note = :n WHERE id = :i"),
                   {"v": verdict, "n": note, "i": cleanup_id})
    except ProgrammingError:
        db.rollback()
        raise HTTPException(503, "run db/migrations/006_moderation.sql first")
    if verdict == "clean":
        db.execute(text("UPDATE spots SET status = 'cleaned', last_cleaned_at = now() WHERE id = :s"), {"s": row["spot_id"]})
    audit(db, "cleanup", cleanup_id, f"moderator_{body.decision}d", {"note": note})
    db.commit()
    return {"verdict": verdict, "spot_id": row["spot_id"]}


class SpotDecision(BaseModel):
    decision: Literal["keep_open", "remove"]


@router.post("/spots/{spot_id}/decide")
def decide_spot(spot_id: int, body: SpotDecision, db: Session = Depends(get_db)):
    row = db.execute(text("SELECT status FROM spots WHERE id = :i FOR UPDATE"), {"i": spot_id}).mappings().first()
    if not row:
        raise HTTPException(404, "spot not found")
    if row["status"] != "disputed":
        raise HTTPException(409, f"spot is {row['status']}, not disputed")
    if body.decision == "keep_open":
        # Forget the 'not garbage' votes, so a new dispute needs fresh votes rather than flipping straight back.
        db.execute(text("DELETE FROM spot_signals WHERE spot_id = :s AND kind = 'not_garbage'"), {"s": spot_id})
        db.execute(text("UPDATE spots SET status = 'open' WHERE id = :s"), {"s": spot_id})
    else:
        try:
            db.execute(text("UPDATE spots SET status = 'removed' WHERE id = :s"), {"s": spot_id})
        except Exception:
            db.rollback()
            raise HTTPException(503, "run db/migrations/006_moderation.sql first")
    audit(db, "spot", spot_id, f"moderator_{body.decision}")
    db.commit()
    return {"status": "open" if body.decision == "keep_open" else "removed"}
