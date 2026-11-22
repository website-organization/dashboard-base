import hashlib
from io import BytesIO

from PIL import Image
from sqlalchemy import select

from app.database import database
from app.image_quality_cache import selected_image
from app.models import WebsiteAsset


def prepared_image_selection(asset, record, receipts):
    retained = receipts.get(asset.source_url) if record is None or record.assessment["decision"] == "AUTHENTIC_REQUIRED" else None
    extension, content, size = selected_image(None if retained else record, asset.content)
    decision = "ORIGINAL_SIZE" if retained else record.assessment["decision"] if record else "NATIVE_SIZE"
    return extension, content, size, decision, retained


def prepared_image_entry(asset, path, content, size, decision, aliases, original_display):
    return {
        "path": path,
        "url": asset.source_url,
        "source_urls": aliases.get(asset.source_url, []),
        "width": size[0],
        "height": size[1],
        "quality": decision,
        "sha256": hashlib.sha256(content).hexdigest(),
        **({"original_display": original_display} if original_display else {}),
    }


def save_prepared_image(progress, original, path, content):
    restored = database.session.scalar(select(WebsiteAsset).where(WebsiteAsset.build_id == progress.build_id, WebsiteAsset.path == path))
    if restored is None:
        restored = WebsiteAsset(build_id=progress.build_id, path=path, source_url=original.source_url)
        database.session.add(restored)
    restored.content_type, restored.content = "image/png", content
    restored.source_sha256, restored.sha256 = original.source_sha256, hashlib.sha256(content).hexdigest()
    database.session.flush()


def assessable_original_images(assets):
    images = []
    for asset in assets:
        content = asset.content
        if asset.content_type not in {"image/png", "image/jpeg", "image/webp", "image/avif"}:
            continue
        with Image.open(BytesIO(content)) as image:
            if getattr(image, "n_frames", 1) == 1:
                images.append({"source_url": asset.source_url, "source_sha256": asset.source_sha256, "content": content, "size": image.size})
    return images
