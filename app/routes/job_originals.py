from io import BytesIO

from flask import Blueprint, jsonify, send_file

from app.access import require_role
from app.original_evidence import original_evidence_detail, original_evidence_image, original_evidence_page
from app.pagination import requested_page
from app.presentation_evidence import presentation_evidence_image, presentation_evidence_page

job_originals = Blueprint("job_originals", __name__, url_prefix="/api/jobs")


@job_originals.get("/<int:job_id>/originals")
@require_role("ADMIN")
def original_pages(job_id):
    page, size = requested_page()
    return jsonify(original_evidence_page(job_id, page, size))


@job_originals.get("/<int:job_id>/originals/<int:page_index>")
@require_role("ADMIN")
def original_page(job_id, page_index):
    return jsonify(original_evidence_detail(job_id, page_index))


@job_originals.get("/<int:job_id>/originals/<int:page_index>/<int:width>.jpg")
@require_role("ADMIN")
def original_image(job_id, page_index, width):
    return send_file(BytesIO(original_evidence_image(job_id, page_index, width)), mimetype="image/jpeg", etag=False)


@job_originals.get("/<int:job_id>/originals/<int:page_index>/presentations")
@require_role("ADMIN")
def presentation_pages(job_id, page_index):
    page, size = requested_page()
    return jsonify(presentation_evidence_page(job_id, page_index, page, size))


@job_originals.get("/<int:job_id>/originals/<int:page_index>/presentations/<capture_sha256>.jpg")
@require_role("ADMIN")
def presentation_image(job_id, page_index, capture_sha256):
    return send_file(BytesIO(presentation_evidence_image(job_id, page_index, capture_sha256)), mimetype="image/jpeg", etag=False)
