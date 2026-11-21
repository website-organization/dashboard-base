import hashlib
from pathlib import Path

from sqlalchemy import func, select

from app.database import database
from app.media_process import MediaUnavailable, collect_public_media
from app.models import WebsiteAsset


def original_candidate_asset(progress, original, address, expected=None):
    candidate = database.session.scalar(
        select(WebsiteAsset).where(
            WebsiteAsset.build_id == progress.build_id,
            WebsiteAsset.source_url == address,
            WebsiteAsset.path.like("assets/original-%"),
            ~WebsiteAsset.path.like("%-sharp.%"),
        )
    )
    if candidate is None:
        metadata, content = collect_public_media(address)
    else:
        content = candidate.content
        metadata = {
            "final_url": address,
            "content_type": candidate.content_type,
            "sha256": candidate.sha256,
            "source_sha256": candidate.source_sha256,
            "extension": Path(candidate.path).suffix,
        }
    if metadata["final_url"] != address or metadata["content_type"] not in {"image/png", "image/jpeg", "image/webp", "image/avif"}:
        raise MediaUnavailable("Originalvarianten-Suche benötigt eine unverändert gebundene unterstützte Bildantwort")
    if hashlib.sha256(content).hexdigest() != metadata["sha256"] or metadata["sha256"] == original.sha256:
        raise MediaUnavailable("Originalvarianten-Suche lieferte keine neue authentische Bilddatei")
    if expected is not None and expected != metadata["sha256"]:
        raise MediaUnavailable("Originalvariante wurde während der unterbrochenen Vorbereitung verändert")
    total = database.session.scalar(
        select(func.coalesce(func.sum(func.octet_length(WebsiteAsset.content)), 0)).where(
            WebsiteAsset.build_id == progress.build_id, WebsiteAsset.path.like("assets/original-%")
        )
    )
    if total + (len(content) if candidate is None else 0) > 50 * 1024 * 1024:
        raise MediaUnavailable("Originalvarianten-Suche überschreitet die gemeinsame Originalbildgrenze")
    if candidate is None:
        candidate = WebsiteAsset(
            build_id=progress.build_id,
            source_url=address,
            path="assets/original-" + hashlib.sha256(address.encode()).hexdigest()[:20] + metadata["extension"],
            content=content,
            content_type=metadata["content_type"],
            source_sha256=metadata["source_sha256"],
            sha256=metadata["sha256"],
        )
        database.session.add(candidate)
        database.session.commit()
    return candidate
