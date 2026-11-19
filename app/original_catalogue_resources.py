import hashlib

from sqlalchemy import select
from sqlalchemy.orm import defer

from app.database import database
from app.models import WebsiteOriginalView, WebsiteSourceResource
from app.original_archive_evidence import ArchiveEvidence
from app.source_capture_archive import capture_count_limit, capture_limit
from app.source_umap_archive import umap_snapshot_records


def catalogue_archived_responses(catalogue, review, build_id, digest):
    evidence = ArchiveEvidence(catalogue, review)
    evidence.observe(
        database.session.scalars(
            select(WebsiteOriginalView)
            .where(WebsiteOriginalView.build_id == build_id, WebsiteOriginalView.source_sha256 == digest)
            .options(defer(WebsiteOriginalView.screenshot))
        )
    )
    rows = database.session.scalars(
        select(WebsiteSourceResource)
        .where(WebsiteSourceResource.build_id == build_id, WebsiteSourceResource.source_sha256 == digest)
        .order_by(WebsiteSourceResource.resource_key)
        .execution_options(yield_per=16)
    )
    hashes, count, total = set(), 0, 0
    for row in rows:
        if row.size != len(row.content) or not 0 <= row.size <= 20 * 1024 * 1024 or hashlib.sha256(row.content).hexdigest() != row.sha256:
            raise ValueError("Originalpositionsbestand enthält veränderte ursprüngliche Antwortbytes")
        hashes.add(row.sha256)
        count, total = count + 1, total + row.size
        if count > capture_count_limit or total > capture_limit:
            raise ValueError("Originalpositionsbestand überschreitet die gesicherte Antwortmenge")
        value = {key: getattr(row, key) for key in ["resource_key", "url", "final_url", "sha256", "size", "content_type"]}
        identifier = catalogue.add("ARCHIVED_RESPONSE", value, {"page": None, "collection": "archive", "resource_key": row.resource_key})
        evidence.record(identifier, row)
    expected = {page["document_sha256"] for page in review["source"]["pages"]}
    expected.update(state["response_sha256"] for page in review["source"]["pages"] for state in page.get("catalog_states", []))
    expected.update(digest for _, digest in umap_snapshot_records(review["source"]))
    if not expected <= hashes or count < review["original_snapshot"]["resources"] or total < review["original_snapshot"]["bytes"]:
        raise ValueError("Originalpositionsbestand enthält nicht mehr sämtliche ursprünglich gesicherten Dokumentantworten")
    catalogue.add("SNAPSHOT", review["original_snapshot"], {"page": None, "collection": "archive", "field": "snapshot"})
    evidence.finish()
