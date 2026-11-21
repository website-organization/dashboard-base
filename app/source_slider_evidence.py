from sqlalchemy import select

from app.database import database
from app.models import WebsiteOriginalView
from app.source_function_inventory import inventory_digest
from app.source_slider_observations import slider_observation_policy


def original_slider_evidence(review, build_id, page_index):
    source_sha256 = inventory_digest(review["source"])
    summary = review.get("original_audit", {}).get("pages", {}).get(str(page_index), {})
    rows = database.session.scalars(
        select(WebsiteOriginalView)
        .where(
            WebsiteOriginalView.build_id == build_id, WebsiteOriginalView.source_sha256 == source_sha256, WebsiteOriginalView.page_index == page_index
        )
        .order_by(WebsiteOriginalView.width.desc())
    ).all()
    if summary.get("slider_policy") != slider_observation_policy or [row.width for row in rows] != [1440, 390]:
        raise ValueError("Vorbereitete Bilderfolge benötigt ihre eigenen vollständigen Desktop- und Mobilaufnahmen")
    if inventory_digest([row.proof for row in rows]) != summary.get("evidence_sha256"):
        raise ValueError("Original-Bilderfolgen wurden nach ihrer Erfassung verändert")
    if any(row.proof["audit_id"] != summary.get("capture_id") or row.proof["view"]["width"] != row.width for row in rows):
        raise ValueError("Original-Bilderfolgen gehören zu einer anderen eigenen Aufnahme")
    return [row.proof["view"]["slider"] for row in rows]
