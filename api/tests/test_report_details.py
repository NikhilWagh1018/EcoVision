"""Needs Postgres with PostGIS and db/init.sql plus migrations 002 to 005 applied.
Run with TEST_DATABASE_URL=postgresql+psycopg2://user:pass@host:port/db pytest tests/test_report_details.py
Skipped when TEST_DATABASE_URL is not set."""
import io
import os

import pytest

URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not URL, reason="TEST_DATABASE_URL not set")

if URL:
    os.environ["DATABASE_URL"] = URL
    from fastapi.testclient import TestClient
    from PIL import Image
    from sqlalchemy import text

    from app.db import SessionLocal
    from app.main import app

IN = (18.52, 73.84)
OUT = (19.10, 72.88)
DEVICE = "device-aaaaaaaaaaaaaaaa"


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr("app.config.settings.storage_dir", str(tmp_path))
    monkeypatch.setattr("app.config.settings.daily_report_limit", 2)
    db = SessionLocal()
    db.execute(text("TRUNCATE audit_log, predictions, cleanups, confirmations, reports, spot_signals, photos, "
                    "ward_representatives, spots, wards, users RESTART IDENTITY CASCADE"))
    db.execute(text("INSERT INTO users (phone, name, role) VALUES ('+910000000000', 'Dev', 'warrior')"))
    db.execute(text("INSERT INTO wards (name, geom) VALUES ('Test Ward', ST_Multi(ST_GeomFromText("
                    "'POLYGON((73.83 18.51, 73.85 18.51, 73.85 18.53, 73.83 18.53, 73.83 18.51))', 4326)))"))
    db.commit()
    db.close()
    return TestClient(app)


def q(sql):
    """Run one query on its own short session. Open sessions would hold locks and block the next TRUNCATE."""
    db = SessionLocal()
    try:
        return db.execute(text(sql)).all()
    finally:
        db.close()


def jpg(seed=0):
    buf = io.BytesIO()
    Image.effect_noise((64, 64), 40 + seed).convert("RGB").save(buf, "JPEG")
    return buf.getvalue()


def post(client, where=IN, seed=0, **extra):
    data = {"lat": where[0] + seed * 0.001, "lon": where[1], "captured_at": "2026-12-09T10:00:00+00:00", **extra}
    return client.post("/api/v1/reports", data=data, files={"photo": ("a.jpg", jpg(seed), "image/jpeg")})


def test_old_client_still_works(client):
    r = post(client)
    assert r.status_code == 200 and r.json()["remaining_today"] is None


def test_guided_report_stores_answers(client):
    r = post(client, severity_user="large", waste_type="construction", complaint_type="empty_plot",
             landmark="  Near the bus stop ", device=DEVICE)
    assert r.status_code == 200 and r.json()["remaining_today"] == 1
    row = q("SELECT severity_user, waste_type, complaint_type, landmark, device_hash FROM reports")[0]
    assert row[:4] == ("large", "construction", "empty_plot", "Near the bus stop")
    assert row[4] and DEVICE not in row[4]  # only a hash is stored


def test_bad_answer_is_rejected_and_nothing_saved(client):
    assert post(client, severity_user="huge", device=DEVICE).status_code == 422
    assert q("SELECT count(*) FROM reports")[0][0] == 0


def test_outside_city_is_refused(client):
    assert post(client, where=OUT, device=DEVICE).status_code == 422
    assert q("SELECT count(*) FROM spots")[0][0] == 0


def test_daily_limit(client):
    assert post(client, seed=1, device=DEVICE).status_code == 200
    assert post(client, seed=5, device=DEVICE).status_code == 200
    assert post(client, seed=9, device=DEVICE).status_code == 429
    assert post(client, seed=9, device="device-bbbbbbbbbbbbbbbb").status_code == 200  # another phone is unaffected


def test_locate_and_options(client):
    assert client.get("/api/v1/locate", params={"lat": IN[0], "lon": IN[1]}).json() == {"ward": "Test Ward", "covered": True}
    assert client.get("/api/v1/locate", params={"lat": OUT[0], "lon": OUT[1]}).json()["ward"] is None
    assert set(client.get("/api/v1/report-options").json()["severity"]) == {"small", "medium", "large", "massive"}


def test_analytics_and_exports(client):
    post(client, seed=1, severity_user="small", waste_type="mixed", complaint_type="public_place", device=DEVICE)
    db = SessionLocal()
    db.execute(text("INSERT INTO spots (location, ward_id, status, first_reported_at, last_cleaned_at) VALUES "
                    "(ST_SetSRID(ST_MakePoint(73.84, 18.52), 4326), 1, 'cleaned', now() - interval '5 days', now() - interval '1 day')"))
    db.commit()
    a = client.get("/api/v1/public/analytics").json()
    assert a["totals"]["total"] == 2 and a["totals"]["open"] == 1 and a["totals"]["cleared"] == 1
    assert float(a["totals"]["avg_days_to_clear"]) == 4.0
    assert len(a["weekly"]) == 12 and a["city_streak_days"] == 1
    assert a["types"]["waste_type"] == [{"key": "mixed", "n": 1}]
    assert a["worst_wards"][0]["name"] == "Test Ward"
    w = client.get("/api/v1/public/export/wards.csv")
    assert w.headers["content-type"].startswith("text/csv") and "Test Ward,1,1,2" in w.text
    s = client.get("/api/v1/public/export/spots.csv").text
    assert "waste_type" in s.splitlines()[0] and "mixed" in s
    assert "photo" not in s and "device" not in s
