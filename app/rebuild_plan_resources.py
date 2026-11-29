import hashlib
from collections import defaultdict
from email.message import Message
from urllib.parse import urldefrag, urlsplit

from app.build_artifact_records import artifact_records
from app.source_function_inventory import inventory_digest
from app.source_scripts import script_text


def rebuild_resource_texts(review, build_id, catalogue):
    digest = inventory_digest(review["source"])
    pages = defaultdict(set)
    views = artifact_records("views", build_id, source_sha256=digest)
    for view in views:
        for entry in view.proof["view"]["requests"]:
            pages[urldefrag(entry["url"])[0]].add(view.page_index)
    for index, page in enumerate(review["source"]["pages"]):
        for entry in page["media"]:
            pages[urldefrag(entry["url"])[0]].add(index)
    rows = artifact_records("resources", build_id, source_sha256=digest)
    result = []
    archived = {item["source"]["resource_key"]: item["source"] for item in catalogue["items"] if item["kind"] == "ARCHIVED_RESPONSE"}
    for row in rows:
        kind = urlsplit(row.final_url).path.casefold()
        if not kind.endswith((".css", ".htc")) and not row.content_type.casefold().startswith("text/css"):
            continue
        expected = archived.get(row.resource_key)
        if not expected or any(expected[key] != getattr(row, key) for key in ["url", "final_url", "sha256", "size", "content_type"]):
            raise ValueError("Originalstil gehört nicht zum gesicherten Originalpositionsbestand")
        if row.size != len(row.content) or hashlib.sha256(row.content).hexdigest() != row.sha256:
            raise ValueError("Originalstil des Nachbauplans wurde nach seiner Sicherung verändert")
        message = Message()
        message["Content-Type"] = row.content_type
        result.append(
            {
                "url": row.url,
                "final_url": row.final_url,
                "sha256": row.sha256,
                "content_type": row.content_type,
                "text": script_text(row.content, message),
                "pages": sorted(pages[row.url] | pages[row.final_url]),
            }
        )
    return result
