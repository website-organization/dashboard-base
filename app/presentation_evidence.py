import hashlib
import re

from flask import abort
from sqlalchemy import func, select
from sqlalchemy.orm import defer

from app.database import database
from app.models import WebsitePresentationView
from app.original_evidence import job_original_scope
from app.source_function_inventory import inventory_digest


def presentation_scope(job_id, page_index):
    build, source, _, digest = job_original_scope(job_id)
    if not build or not 0 <= page_index < len(source.get("pages", [])):
        abort(404, "Originalseite des Darstellungsnachweises fehlt")
    query = select(WebsitePresentationView).where(
        WebsitePresentationView.build_id == build.id,
        WebsitePresentationView.proof["source_sha256"].as_string() == digest,
        WebsitePresentationView.proof["source_page"].as_integer() == page_index,
    )
    return build, query


def presentation_record(row):
    if inventory_digest(row.proof) != row.capture_sha256:
        abort(409, "Gesicherter Darstellungsnachweis wurde verändert")
    proof = row.proof
    return {
        "capture_sha256": row.capture_sha256,
        "screenshot_sha256": row.screenshot_sha256,
        "path": proof["path"],
        "width": proof["width"],
        "top": proof["top"],
        "commit": proof["publication"]["commit"],
        "sequence": proof["publication"]["sequence"],
        "created_at": row.created_at.isoformat(),
    }


def presentation_evidence_page(job_id, page_index, page, size):
    build, query = presentation_scope(job_id, page_index)
    total = database.session.scalar(select(func.count()).select_from(query.subquery()))
    rows = database.session.scalars(
        query.options(defer(WebsitePresentationView.screenshot)).order_by(WebsitePresentationView.id.desc()).offset((page - 1) * size).limit(size)
    ).all()
    current = (build.review or {}).get("function_execution", {}).get("identity")
    return {"items": [{**presentation_record(row), "current_version": row.proof["publication"] == current} for row in rows], "total": total}


def presentation_evidence_image(job_id, page_index, capture_sha256):
    _, query = presentation_scope(job_id, page_index)
    if not re.fullmatch(r"[a-f0-9]{64}", capture_sha256):
        abort(404, "Darstellungsbild fehlt")
    row = database.session.scalar(query.where(WebsitePresentationView.capture_sha256 == capture_sha256))
    if row is None:
        abort(404, "Darstellungsbild fehlt")
    presentation_record(row)
    if (
        not 0 < len(row.screenshot) <= 1048576
        or hashlib.sha256(row.screenshot).hexdigest() != row.screenshot_sha256
        or row.proof["image"]["sha256"] != row.screenshot_sha256
        or row.proof["image"]["bytes"] != len(row.screenshot)
    ):
        abort(409, "Gesichertes Darstellungsbild wurde verändert")
    return row.screenshot
