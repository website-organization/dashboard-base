import hashlib

from app.build_artifact_records import artifact_records, save_artifact_record
from app.source_function_inventory import inventory_digest


def inherit_resource_baseline(progress, previous):
    digest = inventory_digest(previous.review["source"])
    known = {row.resource_key for row in artifact_records("resources", progress.build_id)}
    rows = artifact_records("resources", previous.id, source_sha256=digest)
    for row in rows:
        identity = {"url": row.url, "final_url": row.final_url, "sha256": row.sha256}
        if len(row.content) != row.size or hashlib.sha256(row.content).hexdigest() != row.sha256 or inventory_digest(identity) != row.resource_key:
            raise ValueError("Update-Ausgangsarchiv besitzt veränderte gesicherte Originalbytes")
        if row.resource_key in known:
            continue
        values = {
            key: getattr(row, key) for key in ("source_sha256", "resource_key", "url", "final_url", "content_type", "sha256", "size", "content")
        }
        save_artifact_record("resources", progress.build_id, **values)
        known.add(row.resource_key)
