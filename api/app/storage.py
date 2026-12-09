import logging
import io
import mimetypes
import os
import uuid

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
