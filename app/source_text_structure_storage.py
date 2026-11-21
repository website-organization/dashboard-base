import hashlib
import re
from email.message import Message

from sqlalchemy import select

from app.database import database
from app.models import WebsiteSourceResource
from app.source_function_inventory import inventory_digest
from app.source_text_structure import StructuredSourceDocument


def original_text_structure(page, content_type, content):
    if hashlib.sha256(content).hexdigest() != page.get("document_sha256"):
        raise ValueError("Textgliederung benötigt ihre unveränderte ursprüngliche HTML-Antwort")
    message = Message()
    message["Content-Type"] = content_type
    declared = re.search(rb"<meta[^>]+charset\s*=\s*[\x22\x27]?([A-Za-z0-9_-]+)", content[:8192], re.I)
    encoding = message.get_content_charset() or (declared[1].decode("ascii") if declared else "utf-8")
    parser = StructuredSourceDocument(page["url"])
    parser.feed(content.decode(encoding))
    parser.close()
    aligned = parser.text == page["text"]
    return {
        "policy": 1,
        "document_sha256": page["document_sha256"],
        "text_sha256": inventory_digest(page["text"]),
        "status": "EXACT_TEXT_POSITIONS" if aligned else "SOURCE_AUGMENTATION_REQUIRES_SEPARATE_GROUPING",
        "groups": parser.coherent_groups() if aligned else [],
    }


def prepare_original_text_structure(progress):
    if progress.state.get("text_section_policy") != 3 or not progress.state.get("original_snapshot"):
        return
    source = progress.state["source"]
    rows = database.session.scalars(
        select(WebsiteSourceResource).where(
            WebsiteSourceResource.build_id == progress.build_id, WebsiteSourceResource.source_sha256 == inventory_digest(source)
        )
    )
    documents = {row.sha256: row for row in rows if row.content_type.casefold().startswith("text/html")}
    structure = {}
    for page in source["pages"]:
        row = documents.get(page.get("document_sha256"))
        if row is None:
            raise ValueError("Textgliederung benötigt jede eigene archivierte ursprüngliche HTML-Antwort")
        structure[page["url"]] = original_text_structure(page, row.content_type, row.content)
    if progress.state.get("source_text_structure") != structure:
        progress.save(progress.state["stage"], source_text_structure=structure)


def source_text_groups(review, page):
    record = review.get("source_text_structure", {}).get(page["url"])
    if record is None:
        return []
    if record.get("policy") != 1 or record.get("document_sha256") != page.get("document_sha256"):
        raise ValueError("Textgliederung gehört zu einer anderen ursprünglichen HTML-Antwort")
    texts = page["text"]
    if record.get("text_sha256") != inventory_digest(texts):
        original = next((entry for entry in review.get("source", {}).get("pages", []) if entry["url"] == page["url"]), None)
        if original is None or original.get("document_sha256") != record["document_sha256"]:
            return []
        prefix = original["text"]
        if texts[: len(prefix)] != prefix or inventory_digest(prefix) != record["text_sha256"]:
            return []
        texts = prefix
    groups = record.get("groups")
    if not isinstance(groups, list) or any(
        not isinstance(group, list) or len(group) != 2 or any(type(value) is not int for value in group) or not 0 <= group[0] < group[1] <= len(texts)
        for group in groups
    ):
        raise ValueError("Textgliederung besitzt keine begrenzten vollständigen ursprünglichen Textpositionen")
    return groups
