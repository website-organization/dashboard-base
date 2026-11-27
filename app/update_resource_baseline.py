import hashlib

from sqlalchemy import select

from app.database import database
from app.models import WebsiteSourceResource
from app.source_function_inventory import inventory_digest


def inherit_resource_baseline(progress, previous):
    digest = inventory_digest(previous.review["source"])
    known = set(database.session.scalars(select(WebsiteSourceResource.resource_key).where(WebsiteSourceResource.build_id == progress.build_id)))
    rows = database.session.scalars(
        select(WebsiteSourceResource).where(WebsiteSourceResource.build_id == previous.id, WebsiteSourceResource.source_sha256 == digest)
    )
    for row in rows:
        identity = {"url": row.url, "final_url": row.final_url, "sha256": row.sha256}
        if len(row.content) != row.size or hashlib.sha256(row.content).hexdigest() != row.sha256 or inventory_digest(identity) != row.resource_key:
            raise ValueError("Update-Ausgangsarchiv besitzt veränderte gesicherte Originalbytes")
        if row.resource_key in known:
            continue
        values = {
            key: getattr(row, key) for key in ("source_sha256", "resource_key", "url", "final_url", "content_type", "sha256", "size", "content")
        }
        database.session.add(WebsiteSourceResource(build_id=progress.build_id, **values))
        known.add(row.resource_key)
    database.session.flush()
