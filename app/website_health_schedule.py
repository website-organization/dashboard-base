import hashlib
import json
import re
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.build_progress import check_job_lease
from app.database import database
from app.models import WebsiteHealth
from app.queue import enqueue
from app.website_health import perform_health
from app.website_health_candidates import website_health_candidates


def schedule_website_health():
    now = datetime.now(UTC)
    records = {(record.slug, record.mode): record for record in database.session.scalars(select(WebsiteHealth))}
    count = 0
    for slug, mode, publication in website_health_candidates():
        record = records.get((slug, mode))
        same = record and (record.commit_sha, record.release_sequence) == (publication["commit"], publication["sequence"])
        if same and now - timedelta(hours=3) < record.checked_at <= now:
            continue
        payload = {"slug": slug, "mode": mode, "commit": publication["commit"], "sequence": publication["sequence"]}
        digest = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()[:16]
        bucket = int(now.timestamp()) // (3 * 3600)
        enqueue("WEBSITE_HEALTH", f"website-health:{slug}:{mode}:{digest}:{bucket}", payload)
        count += 1
    database.session.commit()
    return count


def scheduled_website_health(payload):
    if not isinstance(payload, dict) or set(payload) != {"slug", "mode", "commit", "sequence"}:
        raise ValueError("Versionsgebundener Website-Prüfauftrag erforderlich")
    if (
        not isinstance(payload["slug"], str)
        or len(payload["slug"]) > 80
        or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", payload["slug"])
        or not isinstance(payload["mode"], str)
        or payload["mode"] not in {"preview", "production"}
        or not isinstance(payload["commit"], str)
        or not re.fullmatch(r"[0-9a-f]{40}", payload["commit"])
        or type(payload["sequence"]) is not int
        or not 0 <= payload["sequence"] <= 999999999999
    ):
        raise ValueError("Ungültiger Website-Prüfauftrag")
    check_job_lease()
    candidates = website_health_candidates()
    for slug, mode, publication in candidates:
        if (slug, mode, publication["commit"], publication["sequence"]) == tuple(payload[key] for key in ["slug", "mode", "commit", "sequence"]):
            database.session.rollback()
            return perform_health(slug, mode)
    database.session.rollback()
    return None
