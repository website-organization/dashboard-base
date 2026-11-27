import hashlib

from sqlalchemy import select

from app.database import database
from app.download_filename import response_download_filename
from app.download_formats import verified_download
from app.models import WebsiteSourceResource
from app.source_function_inventory import inventory_digest


def archived_original_response(progress, url):
    digest = inventory_digest(progress.state["source"])
    rows = database.session.scalars(
        select(WebsiteSourceResource).where(
            WebsiteSourceResource.build_id == progress.build_id,
            WebsiteSourceResource.source_sha256 == digest,
            WebsiteSourceResource.url == url,
        )
    ).all()
    if not rows:
        return None
    if len({(row.sha256, row.final_url, row.content_type) for row in rows}) != 1:
        raise ValueError("Originaldownload besitzt mehrere nicht eindeutig zugeordnete Archivversionen")
    row = rows[0]
    if row.size != len(row.content) or hashlib.sha256(row.content).hexdigest() != row.sha256:
        raise ValueError("Gesicherte Originaldownloadbytes wurden verändert")
    return row


def archived_source_download(progress, url):
    row = archived_original_response(progress, url)
    if row is None:
        return None
    extension, content_type, content = verified_download(row.content_type, row.content, row.final_url)
    if hashlib.sha256(content).hexdigest() != row.sha256:
        raise ValueError("Originaldownload darf bei der Übernahme nicht verändert werden")
    response = progress.state.get("original_resources", {}).get("responses", {}).get(url, {})
    disposition = progress.state.get("original_snapshot", {}).get("content_dispositions", {}).get(row.resource_key, "")
    if response.get("sha256") == row.sha256:
        disposition = response.get("content_disposition") or disposition
    return {
        "extension": extension,
        "content_type": content_type,
        "source_sha256": row.sha256,
        "sha256": row.sha256,
        "final_url": row.final_url,
        "filename": response_download_filename(disposition),
    }, content
