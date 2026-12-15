import hashlib
from functools import partial

from app.build_artifact_records import artifact_records
from app.media_formats import verified_media
from app.media_missing_image import missing_image_response
from app.source_archive_image_inputs import archived_image_input
from app.source_archived_image_map import ArchivedImageMap
from app.source_function_inventory import inventory_digest


def archived_source_images(progress, urls, tolerant=False, images_only=True, lazy=False):
    identity = inventory_digest(progress.state["source"])
    rows = artifact_records("resources", progress.build_id, source_sha256=identity, url=list(urls))
    decode = partial(decode_archived_images, tolerant=tolerant, images_only=images_only)
    return ArchivedImageMap(rows, decode) if lazy else decode(rows)


def decode_archived_images(rows, tolerant, images_only):
    archived, identities = {}, {}
    for row in rows:
        try:
            if hashlib.sha256(row.content).hexdigest() != row.sha256 or len(row.content) != row.size:
                raise ValueError("Archiviertes Originalbild wurde verändert")
            identity = (row.sha256, row.final_url, row.content_type)
            if row.url in identities and identities[row.url] != identity:
                raise ValueError("Originalbild besitzt mehrere nicht eindeutig zugeordnete Archivversionen")
            identities[row.url] = identity
            if missing := missing_image_response(row.final_url, row.content_type, row.content):
                archived[row.url] = ({"source_unavailable": missing}, b"")
                continue
            if images_only and not row.content_type.startswith("image/"):
                continue
            extension, kind, content = verified_media(row.content_type, row.content)
            metadata = {
                "extension": extension,
                "content_type": kind,
                "source_sha256": row.sha256,
                "sha256": hashlib.sha256(content).hexdigest(),
                "final_url": row.final_url,
            }
            archived[row.url] = metadata, content
        except (ValueError, OSError) as error:
            if not tolerant:
                raise
            archived[row.url] = error
    return archived


def collect_archived_image(archived, responses, request):
    return archived_image_input(archived, responses, request)


def archived_image_collector(progress, urls, archived=None):
    return partial(
        collect_archived_image,
        archived_source_images(progress, urls) if archived is None else archived,
        dict(progress.state.get("original_resources", {}).get("responses", {})),
    )
