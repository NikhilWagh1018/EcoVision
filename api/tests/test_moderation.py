"""Needs Postgres with PostGIS and db/init.sql plus migrations 002 to 006. Skipped when TEST_DATABASE_URL is not set."""
import os

import pytest

URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not URL, reason="TEST_DATABASE_URL not set")

if URL:
    os.environ["DATABASE_URL"] = URL
    from fastapi.testclient import TestClient
    from sqlalchemy import text

    from app.db import SessionLocal
    from app.main import app

AUTH = {"Authorization": "Bearer test-secret-token"}


def run(sql, **p):
    db = SessionLocal()
    try:
        r = db.execute(text(sql), p)
        out = r.all() if r.returns_rows else None
        db.commit()
        return out
    finally:
        db.close()


@pytest.fixture()
def client(monkeypatch, tmp_path):
    monkeypatch.setattr("app.config.settings.moderator_token", "test-secret-token")
    monkeypatch.setattr("app.config.settings.storage_dir", str(tmp_path))
    run("TRUNCATE audit_log, predictions, cleanups, confirmations, reports, spot_signals, photos, spots, wards, users RESTART IDENTITY CASCADE")
    run("INSERT INTO users (phone, name, role) VALUES ('+910000000000', 'Dev', 'warrior')")
    run("INSERT INTO spots (id, location, status) VALUES (1, ST_SetSRID(ST_MakePoint(73.84, 18.52), 4326), 'open'), "
        "(2, ST_SetSRID(ST_MakePoint(73.85, 18.52), 4326), 'disputed')")
    run("INSERT INTO reports (id, spot_id, kind, photo_path, phash, location, captured_at) VALUES "
        f"(1, 1, 'before', '{tmp_path}/reports/b.jpg', 'a', ST_SetSRID(ST_MakePoint(73.84, 18.52), 4326), now()), "
        f"(2, 1, 'after', '{tmp_path}/cleanups/a.jpg', 'b', ST_SetSRID(ST_MakePoint(73.84, 18.52), 4326), now()), "
        f"(3, 2, 'before', '{tmp_path}/reports/c.jpg', 'c', ST_SetSRID(ST_MakePoint(73.85, 18.52), 4326), now())")
    run("INSERT INTO cleanups (id, spot_id, before_report_id, after_report_id, verdict) VALUES (1, 1, 1, 2, 'pending_review')")
    run("INSERT INTO spot_signals (spot_id, kind, device_hash, reason) VALUES (2, 'not_garbage', 'h1', 'not_waste'), (2, 'not_garbage', 'h2', 'wrong_place')")
    return TestClient(app)


def test_needs_the_token(client):
    assert client.get("/api/v1/mod/queue").status_code == 401
    assert client.get("/api/v1/mod/queue", headers={"Authorization": "Bearer nope"}).status_code == 401
    assert client.get("/api/v1/mod/check", headers=AUTH).status_code == 200


def test_off_without_a_token(client, monkeypatch):
    monkeypatch.setattr("app.config.settings.moderator_token", "")
    assert client.get("/api/v1/mod/queue", headers=AUTH).status_code == 503


def test_queue_lists_both_kinds(client):
    q = client.get("/api/v1/mod/queue", headers=AUTH).json()
    assert [c["id"] for c in q["cleanups"]] == [1] and q["cleanups"][0]["after_url"].endswith("cleanups/a.jpg")
    d = q["disputed"][0]
    assert d["id"] == 2 and d["not_garbage_count"] == 2 and sorted(d["reasons"]) == ["not_waste", "wrong_place"]


def test_approve_cleanup_turns_spot_green_once(client):
    assert client.post("/api/v1/mod/cleanups/1/decide", headers=AUTH, json={"decision": "approve", "note": "clear"}).json()["verdict"] == "clean"
    assert run("SELECT status, last_cleaned_at IS NOT NULL FROM spots WHERE id = 1")[0] == ("cleaned", True)
    assert client.post("/api/v1/mod/cleanups/1/decide", headers=AUTH, json={"decision": "reject"}).status_code == 409


def test_reject_cleanup_leaves_spot_open(client):
    client.post("/api/v1/mod/cleanups/1/decide", headers=AUTH, json={"decision": "reject"})
    assert run("SELECT status FROM spots WHERE id = 1")[0][0] == "open"
    assert run("SELECT verdict FROM cleanups WHERE id = 1")[0][0] == "rejected"


def test_keep_open_resets_votes(client):
    assert client.post("/api/v1/mod/spots/2/decide", headers=AUTH, json={"decision": "keep_open"}).json()["status"] == "open"
    assert run("SELECT count(*) FROM spot_signals WHERE spot_id = 2")[0][0] == 0


def test_removed_spot_disappears_from_public_views(client):
    client.post("/api/v1/mod/spots/2/decide", headers=AUTH, json={"decision": "remove"})
    assert [s["id"] for s in client.get("/api/v1/public/spots").json()] == [1]
    assert client.get("/api/v1/public/stats").json()["total_spots"] == 1
    assert client.get("/api/v1/public/analytics").json()["totals"]["total"] == 1
    assert "2,removed" not in client.get("/api/v1/public/export/spots.csv").text
    assert client.post("/api/v1/mod/spots/1/decide", headers=AUTH, json={"decision": "remove"}).status_code == 409  # not disputed


def test_not_garbage_stores_reason(client):
    dev = {"device": "device-reason-0001", "reason": "already_cleaned"}
    assert client.post("/api/v1/public/spots/1/not-garbage", json=dev).status_code == 200
    assert run("SELECT reason FROM spot_signals WHERE spot_id = 1 AND kind = 'not_garbage'")[0][0] == "already_cleaned"
    assert client.post("/api/v1/public/spots/1/not-garbage", json={"device": "device-reason-0002", "reason": "bogus"}).status_code == 422
    client.post("/api/v1/public/spots/1/seen", json={"device": "device-reason-0003", "reason": "other"})
    assert run("SELECT reason FROM spot_signals WHERE kind = 'seen'")[0][0] is None
