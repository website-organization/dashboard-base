import hashlib

from sqlalchemy import select

from app.database import database
from app.models import WebsiteAsset


def save_prepared_image(progress, original, path, content):
    restored = database.session.scalar(select(WebsiteAsset).where(WebsiteAsset.build_id == progress.build_id, WebsiteAsset.path == path))
    if restored is None:
        restored = WebsiteAsset(build_id=progress.build_id, path=path, source_url=original.source_url)
        database.session.add(restored)
    restored.content_type, restored.content = "image/png", content
    restored.source_sha256, restored.sha256 = original.source_sha256, hashlib.sha256(content).hexdigest()
    database.session.flush()
