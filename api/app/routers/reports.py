from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import text
from sqlalchemy.orm import Session

from ..config import settings
from ..db import get_db
from ..services import inference, report_rules as rules
from ..services.verification import compute_phash
from ..storage import save_upload

router = APIRouter(prefix="/api/v1", tags=["reports"])
DEV_USER_ID = 1  # TODO: replace with the authenticated user (OTP login)


def audit(db: Session, entity: str, entity_id: int, action: str, details: dict | None = None):
    db.execute(
        text("INSERT INTO audit_log (entity, entity_id, action, actor_id, details) "
             "VALUES (:e, :i, :a, :u, CAST(:d AS jsonb))"),
        {"e": entity, "i": entity_id, "a": action, "u": DEV_USER_ID,
         "d": __import__("json").dumps(details or {})},
    )


def store_prediction(db: Session, report_id: int, pred: inference.Prediction) -> int:
    needs_review = pred.needs_review or (pred.confidence or 0) < settings.confidence_threshold
    return db.execute(
        text("""INSERT INTO predictions (report_id, model_version, severity, confidence, tags,
                coverage_pct, needs_review)
                VALUES (:r, :m, :s, :c, :t, :cov, :nr) RETURNING id"""),
        {"r": report_id, "m": pred.model_version, "s": pred.severity, "c": pred.confidence,
         "t": pred.tags, "cov": pred.coverage_pct, "nr": needs_review},
    ).scalar_one()


_details_ready = False


def has_details_columns(db: Session) -> bool:
    """True once migration 005 has been run. A deploy can reach the server before the migration does,
    so the report endpoint must keep working without the new columns."""
    global _details_ready
    if _details_ready:
        return True
    _details_ready = bool(db.execute(text(
        "SELECT 1 FROM information_schema.columns WHERE table_name = 'reports' AND column_name = 'device_hash'")).first())
    return _details_ready


def ward_at(db: Session, lat: float, lon: float) -> str | None:
    return db.execute(text(
        "SELECT name FROM wards WHERE ST_Contains(geom, ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)) LIMIT 1"),
        {"lat": lat, "lon": lon}).scalar()


def sent_today(db: Session, digest: str) -> int:
    return db.execute(text(
        "SELECT count(*) FROM reports WHERE device_hash = :d AND received_at > now() - interval '24 hours'"),
        {"d": digest}).scalar_one()


@router.get("/locate")
def locate(lat: float, lon: float, db: Session = Depends(get_db)):
    """Which ward is this point in? Lets the form show the ward before sending, and warn when it is outside the city."""
    covered = bool(db.execute(text("SELECT 1 FROM wards LIMIT 1")).first())
    return {"ward": ward_at(db, lat, lon) if covered else None, "covered": covered}


@router.get("/report-options")
def report_options():
    return {"severity": rules.SEVERITY_USER, "waste_type": rules.WASTE_TYPES,
            "complaint_type": rules.COMPLAINT_TYPES, "landmark_max": rules.LANDMARK_MAX,
            "daily_limit": settings.daily_report_limit}


@router.post("/reports")
def create_report(
    photo: UploadFile = File(...),
    lat: float = Form(...),
    lon: float = Form(...),
    captured_at: datetime = Form(...),
    gps_accuracy_m: float | None = Form(None),
    # Guided form answers. All optional: older clients send only the photo and location.
    severity_user: str | None = Form(None),
    waste_type: str | None = Form(None),
    complaint_type: str | None = Form(None),
    landmark: str | None = Form(None),
    device: str | None = Form(None, min_length=16, max_length=64, pattern=r"^[A-Za-z0-9_-]+$"),
    db: Session = Depends(get_db),
):
    try:
        severity_user = rules.clean_choice(severity_user, rules.SEVERITY_USER)
        waste_type = rules.clean_choice(waste_type, rules.WASTE_TYPES)
        complaint_type = rules.clean_choice(complaint_type, rules.COMPLAINT_TYPES)
    except ValueError as bad:
        raise HTTPException(422, f"not an allowed answer: {bad}")
    landmark = (landmark or "").strip()[: rules.LANDMARK_MAX] or None

    guided = device is not None
    details_ok = has_details_columns(db)
    digest = rules.device_digest(device) if guided else None
    remaining = None
    if guided:
        covered = bool(db.execute(text("SELECT 1 FROM wards LIMIT 1")).first())
        if covered and ward_at(db, lat, lon) is None:
            raise HTTPException(422, "this location is outside the area EcoVision covers")
        if details_ok and settings.daily_report_limit:
            used = sent_today(db, digest)
            if used >= settings.daily_report_limit:
                raise HTTPException(429, f"daily limit of {settings.daily_report_limit} reports reached; try again tomorrow")
            remaining = settings.daily_report_limit - used - 1

    path = save_upload(photo, "reports")
    phash = compute_phash(path)

    # Triage: merge into an existing open spot within the merge radius
    spot = db.execute(
        text("""SELECT id FROM spots
                WHERE status <> 'cleaned'
                  AND ST_DWithin(location::geography,
                                 ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)::geography, :r)
                ORDER BY ST_Distance(location::geography,
                                     ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)::geography)
                LIMIT 1"""),
        {"lat": lat, "lon": lon, "r": settings.spot_merge_radius_m},
    ).first()
    merged = spot is not None
    if spot:
        spot_id = spot[0]
    else:
        spot_id = db.execute(
            text("""INSERT INTO spots (location, ward_id)
                    VALUES (ST_SetSRID(ST_MakePoint(:lon, :lat), 4326),
                      (SELECT id FROM wards
                       WHERE ST_Contains(geom, ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)) LIMIT 1))
                    RETURNING id"""),
            {"lat": lat, "lon": lon},
        ).scalar_one()

    cols = "spot_id, user_id, kind, photo_path, phash, location, gps_accuracy_m, captured_at"
    vals = ":s, :u, 'before', :p, :h, ST_SetSRID(ST_MakePoint(:lon, :lat), 4326), :acc, :cap"
    args = {"s": spot_id, "u": DEV_USER_ID, "p": path, "h": phash, "lon": lon, "lat": lat,
            "acc": gps_accuracy_m, "cap": captured_at}
    if details_ok:
        cols += ", severity_user, waste_type, complaint_type, landmark, device_hash"
        vals += ", :su, :wt, :ct, :lm, :dh"
        args.update(su=severity_user, wt=waste_type, ct=complaint_type, lm=landmark, dh=digest)
    report_id = db.execute(text(f"INSERT INTO reports ({cols}) VALUES ({vals}) RETURNING id"), args).scalar_one()

    pred = inference.predict(path)
    store_prediction(db, report_id, pred)
    audit(db, "report", report_id, "created", {"spot_id": spot_id, "merged_into_existing": merged})
    db.commit()
    return {"report_id": report_id, "spot_id": spot_id, "merged_into_existing_spot": merged,
            "severity": pred.severity, "coverage_pct": pred.coverage_pct,
            "needs_review": pred.needs_review, "remaining_today": remaining}


@router.get("/queue/review")
def review_queue(db: Session = Depends(get_db)):
    rows = db.execute(text(
        """SELECT p.id, p.report_id, r.spot_id, p.severity, p.confidence, p.created_at
           FROM predictions p JOIN reports r ON r.id = p.report_id
           WHERE p.needs_review AND p.reviewed_by IS NULL
           ORDER BY p.created_at LIMIT 100"""
    )).mappings().all()
    return [dict(r) for r in rows]


@router.patch("/predictions/{prediction_id}")
def correct_prediction(prediction_id: int, severity: str, db: Session = Depends(get_db)):
    """Officer correction. Corrected rows are exported as new training labels."""
    if severity not in inference.SEVERITY:
        return {"error": f"severity must be one of {inference.SEVERITY}"}
    db.execute(text("""UPDATE predictions SET corrected_severity=:s, reviewed_by=:u,
                       needs_review=false WHERE id=:i"""),
               {"s": severity, "u": DEV_USER_ID, "i": prediction_id})
    audit(db, "prediction", prediction_id, "corrected", {"severity": severity})
    db.commit()
    return {"ok": True}
