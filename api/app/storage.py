import logging
import io
import mimetypes
import os
import uuid

import httpx

from fastapi import UploadFile
from PIL import Image, ImageOps
from sqlalchemy import text

from .config import settings

log = logging.getLogger("storage")

BACKUP_MAX_EDGE = 1600   # px, long edge of the database copy
BACKUP_QUALITY = 82      # JPEG quality of the database copy


def compress_for_backup(data: bytes) -> tuple[bytes, str | None]:
    """Shrink a photo for the database copy (phone photos are 2-6 MB; this gives ~200-400 KB).

    The original on disk is left untouched because the verification checks read it. Returns (bytes, content_type);
    content_type is None when the data could not be read as an image, and the original bytes are kept as is.
    """
    try:
        img = ImageOps.exif_transpose(Image.open(io.BytesIO(data)))
        img.thumbnail((BACKUP_MAX_EDGE, BACKUP_MAX_EDGE))
        out = io.BytesIO()
        img.convert("RGB").save(out, "JPEG", quality=BACKUP_QUALITY, optimize=True)
        return out.getvalue(), "image/jpeg"
    except Exception:  # noqa: BLE001 - keep the original rather than lose the photo
        return data, None


def save_upload(file: UploadFile, subdir: str) -> str:
    """Save an uploaded photo; originals are evidence, never overwritten.

    The file goes on disk (fast, used by the image checks) and a copy goes in the database, because the
    free Render plan wipes its disk on every restart. The copy is best effort: if migration 003 has not
    been run, the upload still works.
    """
    ext = os.path.splitext(file.filename or "")[1].lower() or ".jpg"
    folder = os.path.join(settings.storage_dir, subdir)
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, f"{uuid.uuid4().hex}{ext}")
    data = file.file.read()
    with open(path, "wb") as f:
        f.write(data)
    backup_photo(path, data)
    return path


def supabase_enabled() -> bool:
    return bool(settings.supabase_url and settings.supabase_service_key)


def upload_public(path: str, data: bytes, ctype: str) -> str | None:
    """Put a photo in the public Supabase bucket and return its public URL (None if not configured or it failed)."""
    if not supabase_enabled():
        return None
    base = settings.supabase_url.rstrip("/")
    key = settings.supabase_service_key
    rel = os.path.relpath(path, settings.storage_dir).replace(os.sep, "/")  # e.g. reports/<id>.jpg
    if ctype == "image/jpeg" and not rel.lower().endswith((".jpg", ".jpeg")):
        rel = os.path.splitext(rel)[0] + ".jpg"
    headers = {"apikey": key, "Content-Type": ctype, "x-upsert": "true", "Cache-Control": "max-age=31536000"}
    if key.startswith("eyJ"):  # legacy JWT keys also go in Authorization; new sb_secret_ keys must not
        headers["Authorization"] = f"Bearer {key}"
    try:
        r = httpx.post(f"{base}/storage/v1/object/{settings.supabase_bucket}/{rel}", content=data, headers=headers, timeout=20)
        r.raise_for_status()
    except Exception as e:  # noqa: BLE001 - the photo is still safe on disk and in the database
        log.warning("supabase upload failed for %s: %s", rel, e)
        return None
    return f"{base}/storage/v1/object/public/{settings.supabase_bucket}/{rel}"


def public_urls(db, paths: list[str]) -> dict[str, str]:
    """Map photo paths to their public URLs, for the ones that have one. Empty if migration 004 is not applied."""
    real = {p: os.path.realpath(p) for p in paths}
    try:
        rows = db.execute(text("SELECT path, public_url FROM photos WHERE path = ANY(:ps) AND public_url IS NOT NULL"),
                          {"ps": list(real.values())}).all()
    except Exception as e:  # noqa: BLE001
        db.rollback()
        log.info("public photo urls unavailable: %s", e)
        return {}
    by_real = {r[0]: r[1] for r in rows}
    return {p: by_real[rp] for p, rp in real.items() if rp in by_real}


def backup_photo(path: str, data: bytes) -> None:
    from .db import SessionLocal  # local import: db.py reads settings at import time

    db = SessionLocal()
    try:
        data, ctype = compress_for_backup(data)
        ctype = ctype or mimetypes.guess_type(path)[0] or "image/jpeg"
        db.execute(text("INSERT INTO photos (path, content_type, data) VALUES (:p, :c, :d) ON CONFLICT (path) DO NOTHING"),
                   {"p": os.path.realpath(path), "c": ctype, "d": data})
        db.commit()
    except Exception as e:  # noqa: BLE001 - never fail an upload because the backup failed
        db.rollback()
        log.warning("photo backup skipped for %s: %s", path, e)
        data = None
    finally:
        db.close()
    if data is None:
        return
    url = upload_public(path, data, ctype)
    if not url:
        return
    db = SessionLocal()
    try:
        db.execute(text("UPDATE photos SET public_url = :u WHERE path = :p"), {"u": url, "p": os.path.realpath(path)})
        db.commit()
    except Exception as e:  # noqa: BLE001 - column missing until migration 004 is run
        db.rollback()
        log.warning("could not record public url for %s: %s", path, e)
    finally:
        db.close()


def restore_photo(path: str) -> bool:
    """Put a photo back on disk from its database copy. True when the file is on disk afterwards."""
    if os.path.exists(path):
        return True
    from .db import SessionLocal

    db = SessionLocal()
    try:
        row = db.execute(text("SELECT data FROM photos WHERE path = :p"), {"p": os.path.realpath(path)}).first()
    except Exception as e:  # noqa: BLE001
        log.warning("photo restore failed for %s: %s", path, e)
        return False
    finally:
        db.close()
    if not row:
        return False
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(bytes(row[0]))
    return True
