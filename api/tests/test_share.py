"""Share page and Supabase upload helpers. No database needed: pure functions and a mocked HTTP call."""
import io

from PIL import Image

from app import storage
from app.config import settings


def _jpeg() -> bytes:
    b = io.BytesIO()
    Image.new("RGB", (40, 30), "green").save(b, "JPEG")
    return b.getvalue()


def test_upload_public_is_off_without_config(monkeypatch):
    monkeypatch.setattr(settings, "supabase_url", "")
    assert storage.upload_public("/tmp/storage/reports/a.jpg", _jpeg(), "image/jpeg") is None


def test_upload_public_returns_public_url(monkeypatch):
    sent = {}

    class R:
        def raise_for_status(self): pass

    def fake_post(url, content, headers, timeout):
        sent.update(url=url, headers=headers, n=len(content))
        return R()

    monkeypatch.setattr(settings, "supabase_url", "https://x.supabase.co/")
    monkeypatch.setattr(settings, "supabase_service_key", "sb_secret_abc")
    monkeypatch.setattr(settings, "storage_dir", "/tmp/storage")
    monkeypatch.setattr(storage.httpx, "post", fake_post)
    url = storage.upload_public("/tmp/storage/reports/a.png", _jpeg(), "image/jpeg")
    assert url == "https://x.supabase.co/storage/v1/object/public/garbage-photos/reports/a.jpg"
    assert sent["url"] == "https://x.supabase.co/storage/v1/object/garbage-photos/reports/a.jpg"
    assert "Authorization" not in sent["headers"]  # new-style secret keys go in apikey only


def test_upload_failure_never_raises(monkeypatch):
    def boom(*a, **k): raise RuntimeError("network down")

    monkeypatch.setattr(settings, "supabase_url", "https://x.supabase.co")
    monkeypatch.setattr(settings, "supabase_service_key", "k")
    monkeypatch.setattr(storage.httpx, "post", boom)
    assert storage.upload_public("/tmp/storage/reports/a.jpg", _jpeg(), "image/jpeg") is None


def test_share_page_has_preview_tags_and_redirect(monkeypatch):
    from datetime import datetime, timedelta, timezone

    from fastapi.testclient import TestClient

    from app.db import get_db
    from app.main import app

    class Res:
        def __init__(self, row): self.row = row
        def mappings(self): return self
        def first(self): return self.row
        def scalar(self): return self.row

    class FakeDb:
        def __init__(self): self.n = 0
        def execute(self, q, params=None):
            self.n += 1
            sql = str(q)
            if "FROM spots" in sql:
                return Res({"id": 7, "status": "open", "ward": 'Wadgaon <b>"x"</b>',
                            "first_reported_at": datetime.now(timezone.utc) - timedelta(days=12)})
            if "photo_path" in sql and "FROM reports" in sql:
                return Res("/tmp/storage/reports/a.jpg")
            return self  # photos lookup
        def all(self): return [("/tmp/storage/reports/a.jpg", "https://cdn.example/a.jpg")]
        def rollback(self): pass

    monkeypatch.setattr(settings, "storage_dir", "/tmp/storage")
    monkeypatch.setattr(settings, "public_site_url", "https://site.example/")
    app.dependency_overrides[get_db] = lambda: FakeDb()
    try:
        r = TestClient(app).get("/share/7")
    finally:
        app.dependency_overrides.clear()
    assert r.status_code == 200
    body = r.text
    assert 'property="og:image" content="https://cdn.example/a.jpg"' in body
    assert "Unresolved for 12 days" in body
    assert "https://site.example/#/spot/7" in body
    assert "<b>" not in body  # ward name is escaped
