from functools import partial
from sqlalchemy import select
import hashlib

from app.database import database
from app.media_formats import verified_media
from app.models import WebsiteSourceResource
from app.source_function_inventory import inventory_digest
from app.source_image_recovery import collect_source_image


def archived_source_images(progress, urls):
    identity = inventory_digest(progress.state["source"])
    rows = database.session.scalars(
        select(WebsiteSourceResource).where(
            WebsiteSourceResource.build_id == progress.build_id,
            WebsiteSourceResource.source_sha256 == identity,
            WebsiteSourceResource.url.in_(list(urls)),
        )
    ).all()
    archived = {}
    for row in rows:
        if not row.content_type.startswith("image/"):
            continue
        if hashlib.sha256(row.content).hexdigest() != row.sha256 or len(row.content) != row.size:
            raise ValueError("Archiviertes Originalbild wurde verändert")
        if row.url in archived and archived[row.url][0]["source_sha256"] != row.sha256:
            raise ValueError("Originalbild besitzt mehrere nicht eindeutig zugeordnete Archivversionen")
        extension, kind, content = verified_media(row.content_type, row.content)
        metadata = {
            "extension": extension,
            "content_type": kind,
            "source_sha256": row.sha256,
            "sha256": hashlib.sha256(content).hexdigest(),
            "final_url": row.final_url,
        }
        archived[row.url] = metadata, content
    return archived


def collect_archived_image(archived, request):
    if request[0] in archived:
        return request[0], archived[request[0]]
    return collect_source_image(request)


def archived_image_collector(progress, urls):
    return partial(collect_archived_image, archived_source_images(progress, urls))
