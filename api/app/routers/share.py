"""Shareable spot link: /share/<spot_id>.

The map site is a single-page app, so WhatsApp, X and Facebook see an empty page when a link to it is pasted.
This page carries the preview (photo, title, days open) in its <head> and then sends people to the map.
"""
import html
import json
import os
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from ..config import settings
from ..db import get_db
from ..storage import public_urls

router = APIRouter(tags=["share"])


@router.get("/share/{spot_id}", response_class=HTMLResponse)
def share_page(spot_id: int, request: Request, db: Session = Depends(get_db)):
    spot = db.execute(text(
        """SELECT s.id, s.status, s.first_reported_at, w.name AS ward
           FROM spots s LEFT JOIN wards w ON w.id = s.ward_id WHERE s.id = :i"""), {"i": spot_id}).mappings().first()
    if not spot:
        raise HTTPException(404, "spot not found")
    photo = db.execute(text(
        "SELECT photo_path FROM reports WHERE spot_id = :i AND kind = 'before' ORDER BY captured_at DESC LIMIT 1"),
        {"i": spot_id}).scalar()
    image = ""
    if photo:
        image = public_urls(db, [photo]).get(photo) or (
            str(request.base_url).rstrip("/") + "/media/" + os.path.relpath(photo, settings.storage_dir).replace(os.sep, "/"))

    days = max(0, (datetime.now(timezone.utc) - spot["first_reported_at"]).days)
    where = f" in {spot['ward']}" if spot["ward"] else ""
    title = f"Garbage spot {spot['id']}{where}, Pune"
    if spot["status"] == "cleaned":
        desc = "This spot has been cleaned and verified. See the photos and who is responsible on EcoVision Pune."
    else:
        desc = f"Unresolved for {days} day{'s' if days != 1 else ''}. See who is responsible and how to raise it on EcoVision Pune."
    site = settings.public_site_url.rstrip("/")
    target = f"{site}/#/spot/{spot['id']}" if site else "/"
    e = html.escape
    redirect_js = json.dumps(target).replace("<", "\\u003c")  # computed here: Python 3.11 forbids backslashes inside f-strings
    tags = [("og:type", "article"), ("og:site_name", "EcoVision Pune"), ("og:title", title), ("og:description", desc),
            ("og:url", str(request.url)), ("twitter:card", "summary_large_image"), ("twitter:title", title),
            ("twitter:description", desc)]
    if image:
        tags += [("og:image", image), ("twitter:image", image)]
    meta = "\n".join(f'<meta property="{k}" content="{e(v, quote=True)}">' for k, v in tags)
    return HTMLResponse(f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>{e(title)}</title>
<meta name="description" content="{e(desc, quote=True)}">
{meta}
<meta http-equiv="refresh" content="0;url={e(target, quote=True)}">
<script>location.replace({redirect_js});</script>
</head><body><p><a href="{e(target, quote=True)}">Open {e(title)} on EcoVision Pune</a></p></body></html>""",
                        headers={"Cache-Control": "public, max-age=300"})
