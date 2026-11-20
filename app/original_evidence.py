import hashlib

from flask import abort
from sqlalchemy import select
from sqlalchemy.orm import defer

from app.database import database
from app.job_context import job_query
from app.models import Job, WebsiteOriginalView
from app.original_catalogue_evidence import original_catalogue_evidence
from app.rebuild_plan_evidence import rebuild_plan_evidence
from app.source_function_inventory import inventory_digest


def job_original_scope(job_id):
    row = database.session.execute(job_query().where(Job.id == job_id)).one_or_none() if job_id <= 2147483647 else None
    if row is None:
        abort(404, "Auftrag fehlt")
    build = row[-1]
    review = (build.review or {}) if build else {}
    audit, source = review.get("original_audit", {}), review.get("source", {})
    digest = inventory_digest(source) if source else None
    if audit and audit.get("source_sha256") != digest:
        abort(409, "Originalansichten gehören nicht zum aktuellen gesicherten Originalbestand")
    return build, source, audit, digest


def original_evidence_page(job_id, page, size):
    build, source, audit, digest = job_original_scope(job_id)
    pages = source.get("pages", [])
    known = {}
    if build and audit:
        query = select(WebsiteOriginalView.page_index, WebsiteOriginalView.width).where(
            WebsiteOriginalView.build_id == build.id, WebsiteOriginalView.source_sha256 == digest
        )
        for index, width in database.session.execute(query):
            known.setdefault(index, set()).add(width)
    items = []
    for index in range((page - 1) * size, min(page * size, len(pages))):
        record, summary = pages[index], audit.get("pages", {}).get(str(index), {})
        captured = bool(summary and known.get(index) == {1440, 390})
        items.append(
            {
                "index": index,
                "url": record["url"],
                "title": record["title"],
                "language": record.get("language", ""),
                "captured": captured,
                "finding_count": len(summary.get("findings", [])),
            }
        )
    return {
        "items": items,
        "total": len(pages),
        "captured_pages": sum(bool(audit.get("pages", {}).get(str(index))) and widths == {1440, 390} for index, widths in known.items()),
        "capture_complete": audit.get("complete") is True,
        "inventory_approved": audit.get("original_inventory_approved") is True,
        "limitations": audit.get("limitations", []),
    }


def original_evidence_detail(job_id, page_index):
    build, source, audit, digest = job_original_scope(job_id)
    pages = source.get("pages", [])
    summary = audit.get("pages", {}).get(str(page_index))
    if not build or not 0 <= page_index < len(pages) or not summary:
        abort(404, "Für diese Originalseite wurden noch keine Browseransichten gesichert")
    rows = database.session.scalars(
        select(WebsiteOriginalView)
        .where(
            WebsiteOriginalView.build_id == build.id,
            WebsiteOriginalView.source_sha256 == digest,
            WebsiteOriginalView.page_index == page_index,
        )
        .options(defer(WebsiteOriginalView.screenshot))
        .order_by(WebsiteOriginalView.width.desc())
    ).all()
    if [row.width for row in rows] != [1440, 390] or inventory_digest([row.proof for row in rows]) != summary.get("evidence_sha256"):
        abort(409, "Originalbrowser-Nachweis ist unvollständig oder seit seiner Erfassung verändert")
    return {
        "index": page_index,
        "source_sha256": digest,
        "document_sha256": pages[page_index]["document_sha256"],
        "source": pages[page_index],
        "findings": summary["findings"],
        "views": [{"width": row.width, "evidence": row.proof["view"], "screenshot_sha256": row.screenshot_sha256} for row in rows],
        **original_catalogue_evidence(build, page_index),
        "rebuild_plan": rebuild_plan_evidence(build, page_index),
        "panorama_quality": original_panorama_quality(build, pages[page_index], digest),
    }


def original_panorama_quality(build, page, digest):
    review = build.review or {}
    quality = review.get("panorama_quality", {})
    if quality.get("source_sha256") != digest:
        return None
    faces = {url for tour in page.get("panoramas", []) for scene in tour["scenes"] for url in scene["faces"]}
    items = [item for item in quality.get("items", []) if item["url"] in faces]
    if not items:
        return None
    variants = [value for value in review.get("panorama_authentic_variants", []) if faces & set(value.get("source", {}).get("faces", []))]
    comparison = review.get("panorama_variant_assessment", {})
    scenes = {scene.get("url") for tour in page.get("panoramas", []) for scene in tour["scenes"]}
    return {
        "policy": quality["policy"],
        "items": items,
        "total": len(items),
        "ready": sum(item["status"] == "PASSED" for item in items),
        **({"authentic_variants": variants} if variants else {}),
        **({"authentic_comparison": comparison} if comparison.get("source_scene") and comparison["source_scene"] in scenes else {}),
    }


def original_evidence_image(job_id, page_index, width):
    build, _, audit, digest = job_original_scope(job_id)
    if not build or width not in {1440, 390} or str(page_index) not in audit.get("pages", {}):
        abort(404, "Originalansicht fehlt")
    row = database.session.scalar(
        select(WebsiteOriginalView).where(
            WebsiteOriginalView.build_id == build.id,
            WebsiteOriginalView.source_sha256 == digest,
            WebsiteOriginalView.page_index == page_index,
            WebsiteOriginalView.width == width,
        )
    )
    if row is None:
        abort(404, "Originalansicht fehlt")
    summary = audit["pages"][str(page_index)]
    if row.proof.get("audit_id") != summary.get("capture_id") or row.screenshot_sha256 != row.proof.get("view", {}).get("screenshot", {}).get(
        "sha256"
    ):
        abort(409, "Originalansicht besitzt keinen passenden aktuellen Browsernachweis")
    if not 0 < len(row.screenshot) <= 1048576 or hashlib.sha256(row.screenshot).hexdigest() != row.screenshot_sha256:
        abort(409, "Gesicherte Originalansicht wurde seit ihrer Aufnahme verändert")
    return row.screenshot
